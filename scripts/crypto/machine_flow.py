"""Check secret flow in the emitted machine code of every crypto kernel.

The IR audits (`hash_flow.py`, `aead_flow.py`, `curve_flow.py`) read the
code the backend receives. This reads what the backend emits: assembly on
the eleven native targets, the module on the three WebAssembly targets, at
every CPU level `refine targets` lists and the four fixture profiles. Each
kernel of the three inventories, and the public wrappers `seal`, `open`,
signing and the exchange, must keep secrets out of conditional branches,
addresses, division, variable shift counts, calls outside their contracts
and multiplies the level lists as variable-latency. A wrapper may disclose
one status, after its whole result is folded.

    python3 scripts/crypto/machine_flow.py REFINE [--target T] [--level L]
        [--profile P] [--inventory hash|aead|curve] [--jobs N]
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
import hashlib
from pathlib import Path
import re
import subprocess
import sys
import tempfile

if __package__:
    from . import machine as M
    from .aead_flow import KERNELS as AEAD_KERNELS, NARROW as NARROW_KERNELS, BLOCK, BLOCK_KERNELS, PROFILES, GCM_TARGETS, WIDE_GCM
    from .curve_flow import ALL_KERNELS as CURVE_KERNELS, FREESTANDING, NARROW, RV32
    from .hash_flow import SCALAR_SECRETS
else:
    import machine as M
    from aead_flow import KERNELS as AEAD_KERNELS, NARROW as NARROW_KERNELS, BLOCK, BLOCK_KERNELS, PROFILES, GCM_TARGETS, WIDE_GCM
    from curve_flow import ALL_KERNELS as CURVE_KERNELS, FREESTANDING, NARROW, RV32
    from hash_flow import SCALAR_SECRETS

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = Path("compiler/tests/fixtures/runtime")

# Every CPU level of every target `refine targets` lists, synthetic-32 aside.
LEVELS = {
    "linux-x86-64": ("x86-64-v1", "x86-64-v2", "x86-64-v3", "x86-64-v4", "x86-64-v3-crypto"),
    "freebsd-x86-64": ("x86-64-v1", "x86-64-v2", "x86-64-v3", "x86-64-v4", "x86-64-v3-crypto"),
    "windows-x86-64": ("x86-64-v1", "x86-64-v2", "x86-64-v3", "x86-64-v4", "x86-64-v3-crypto"),
    "linux-arm64": ("armv8-a", "armv8.1-a", "armv8-a+crypto", "armv8-a+crypto+sha3"),
    "freebsd-arm64": ("armv8-a", "armv8.1-a"),
    "darwin-arm64": ("armv8-a", "armv8.1-a"),
    "windows-arm64": ("armv8-a", "armv8.1-a"),
    "linux-rv64": ("rv64gc", "rv64gc_zba", "rv64gc_xtheadba", "rv64gc_zba_xtheadba", "rv64gc_zkn", "rv64gcv_zvkn"),
    "cortex-m0": ("armv6-m", "armv7-m", "armv7e-m", "armv8-m.main"),
    "rv32": ("rv32imc", "rv32imac", "rv32imac_zbb_zbkb"),
    "xtensa": ("xtensa-esp32", "xtensa-esp32s3"),
    "wasm32": ("wasm32",),
    "wasm32-wasi": ("wasm32",),
    "wasm32-browser": ("wasm32",),
}

# The three inventories by source, and the wrappers each source holds.
# A hash's update, finalization and digest store carry secret words: the
# key HMAC hashes, the seed and nonce prefix Ed25519 signing hashes.
def SHA2_STREAM(width):
    return tuple(f"core.sha2.{f}_{width}" for f in ("new", "update", "finalize", "store"))



HASH = {
    FIXTURES / "library-shared-hkdf/main.ldn": (
        "core.sha2.four_256", "core.sha2.compress_256", *SHA2_STREAM("256"),
        "core.hmac.init_256", "core.hkdf.finalize_256"),
    FIXTURES / "crypto-hkdf-512/main.ldn": (
        "core.sha2.four_512", "core.sha2.compress_512", *SHA2_STREAM("512"),
        "core.hmac.init_512", "core.hkdf.finalize_512"),
    FIXTURES / "library-shared-sha3/main.ldn": ("core.sha3.permute", "core.sha3.absorb"),
    FIXTURES / "library-shared-blake3/main.ldn": ("core.blake3.mix", "core.blake3.compress"),
}
AEAD = {
    FIXTURES / "library-shared-chacha/main.ldn": tuple(
        "core.chacha." + k for k in (*AEAD_KERNELS["chacha"], "seal", "open")) + (
        "core.mem.equal_constant_time",),
    FIXTURES / "library-shared-gcm/main.ldn": tuple(
        "core.gcm." + k for k in dict.fromkeys(
            (*AEAD_KERNELS["gcm"], *WIDE_GCM, "gcm_clmul", *NARROW_KERNELS["gcm"], "seal", "open"))),
    # The one-block primitive, which alone calls the 32-bit gcm_encrypt.
    FIXTURES / BLOCK / "main.ldn": tuple(
        "core.gcm." + k for k in dict.fromkeys((*BLOCK_KERNELS[True], *BLOCK_KERNELS[False]))),
}
# The kernels a 32-bit target has (aead_flow.NARROW), WebAssembly's
# three included, and those only the 64-bit targets have.
NARROW_TARGETS = ("cortex-m0", "rv32", "xtensa", "wasm32", "wasm32-wasi", "wasm32-browser")
AEAD_NARROW = {f"core.{a}.{k}" for a, ks in NARROW_KERNELS.items() for k in ks}
AEAD_WIDE = {f"core.{a}.{k}" for a, ks in AEAD_KERNELS.items() for k in ks}
NARROW_ONLY, WIDE_ONLY = AEAD_NARROW - AEAD_WIDE, AEAD_WIDE - AEAD_NARROW
CURVE = {
    Path("scripts/crypto/curve.ldn"): (
        *("core.curve25519." + k for k in CURVE_KERNELS), "core.bits.ct_eq"),
}
INVENTORIES = {"hash": HASH, "aead": AEAD, "curve": CURVE}

# WebAssembly has no C ABI for curve.ldn's entry points: its own caller.
WASM_SOURCES = {Path("scripts/crypto/curve.ldn"): Path("scripts/crypto/curve_wasm.ldn")}


def source_for(source, target):
    return WASM_SOURCES.get(source, source) if target.startswith("wasm32") else source

# Routines whose inputs are all public: verification and its helpers.
PUBLIC_INPUTS = {"core.curve25519." + n for n in (
    "ed_decode_negative", "ed_equation", "ed_valid_key", "ed_verify")}

# Secret scalar arguments by 1-based lowered position.
SECRET_SCALARS = {}
for _name, (_types, _positions) in SCALAR_SECRETS.items():
    for _module in ("core.gcm.", "core.sha3.", "core.blake3."):
        SECRET_SCALARS[_module + _name] = _positions
for _name, (_types, _positions) in CURVE_KERNELS.items():
    SECRET_SCALARS["core.curve25519." + _name] = _positions
SECRET_SCALARS["core.bits.ct_eq"] = (1, 2)
#  The digest word a store serializes; its output and position are public.
SECRET_SCALARS["core.sha2.store_256"] = (3,)
SECRET_SCALARS["core.sha2.store_512"] = (3,)

# Callees outside the inventories a kernel may call, with the arguments
# that may be secret and whether the result is. Addresses and lengths are
# public; the callee's writes reach only memory its written parameters name.
HELPERS = {
    "core.bits.read_u32": ((), True),
    "core.bits.read_u64": ((), True),
    "core.bits.write_u32": ((3,), False),
    "core.bits.write_u64": ((3,), False),
    "core.bits.left_after": ((), False),
    "core.mem.zero_explicit": ((), False),
    "core.mem.fill": ((2,), False),
    "core.panic.require": ((), False),
    "core.chacha.chacha_lengths": ((), False),
    "core.gcm.gcm_check": ((), False),
    "core.gcm.gcm_wipe": ((), False),
    "core.mem.overlaps": ((), False),
    "core.hkdf.require_separate": ((), False),
    "core.bits.ct_lt": ((1, 2), True),
    "core.bits.ct_select": ((1, 2, 3), True),
}
for _w in ("256", "512"):
    for _f in ("new", "update", "finalize", "store", "compress"):
        HELPERS[f"core.sha2.{_f}_{_w}"] = ((), False)
    for _f in ("init", "update", "finalize"):
        HELPERS[f"core.hmac.{_f}_{_w}"] = ((), False)

# Helpers that write only one value: fill its argument 2, the wipe zero.
WRITES_VALUE = {"core.mem.fill": 2, "core.mem.zero_explicit": 0}

# The routines that may disclose one status, a zero test outside every
# loop: the tag comparison's bit, open where the comparison is inlined
# into it, and the exchange's zero result.  The IR audits prove the
# tested value is the whole fold.
DISCLOSURES = {
    "core.mem.equal_constant_time": None,
    "core.chacha.open": None,
    "core.gcm.open": None,
    "core.curve25519.x25519": None,
}


# ---------------------------------------------------------------------------
# IR types

SCALARS = {"u8": 1, "i8": 1, "bool": 1, "u16": 2, "i16": 2, "u32": 4, "i32": 4,
           "u64": 8, "i64": 8, "f32": 4, "f64": 8}


@dataclass
class Type:
    kind: str                   # scalar, array, struct
    name: str = ""
    count: int = 0
    element: object = None
    fields: tuple = ()

    def size(self, word):
        return layout_of(self, word)[0]


NAMED = {}


def parse_type(text, pointees=None):
    text = text.strip()
    named = re.fullmatch(r"struct (\w+)", text)
    if named:
        if named[1] not in NAMED:
            raise M.Refusal(f"unknown struct {named[1]}")
        text = NAMED[named[1]] + " nominal " + named[1]
    text = re.sub(r" nominal (?:\d+ )?(\w+)", r" named \1", text)
    tokens = re.findall(r"\[\d+\]|struct|\(|\)|,|[\w]+", text)
    pos = 0

    def one():
        nonlocal pos
        tok = tokens[pos]
        pos += 1
        if tok.startswith("["):
            return Type("array", count=int(tok[1:-1]), element=one())
        if tok == "struct":
            assert tokens[pos] == "("
            pos += 1
            fields = []
            while tokens[pos] != ")":
                fields.append(one())
                if tokens[pos] == ",":
                    pos += 1
            pos += 1
            name = ""
            if pos < len(tokens) and tokens[pos] == "named":
                name = tokens[pos + 1]
                pos += 2
            return Type("struct", name=name, fields=tuple(fields))
        if tok == "usize" and pos < len(tokens) and tokens[pos] == "pointee":
            pos += 2
            return Type("scalar", name="usize")
        return Type("scalar", name=tok)

    return one()


# Struct fields that hold public numbers whatever their type, by field
# position: a hash state's status, buffered count and message length.
PUBLIC_FIELDS = {
    "context_256": (2, 3, 4),
    "context_512": (2, 3, 4, 5),
}


def layout_of(t, word):
    """(size, alignment, cells): cells are (offset, width, public); a
    PUBLIC_FIELDS cell's public is "field", one no secret may reach."""
    if t.kind == "scalar":
        if t.name in ("usize", "isize"):
            return word, word, [(0, word, True)]
        size = SCALARS.get(t.name)
        if size is None:
            raise M.Refusal(f"unknown scalar {t.name}")
        return size, size, [(0, size, False)]
    if t.kind == "array":
        size, align, cells = layout_of(t.element, word)
        out = [(i * size + o, w, p) for i in range(t.count) for o, w, p in cells]
        return size * t.count, align, out
    offset, align, out = 0, 1, []
    public = PUBLIC_FIELDS.get(t.name, ())
    for i, f in enumerate(t.fields):
        size, a, cells = layout_of(f, word)
        offset = (offset + a - 1) // a * a
        out += [(offset + o, w, "field" if i in public else p) for o, w, p in cells]
        offset += size
        align = max(align, a)
    return (offset + align - 1) // align * align, align, out


def kept_public(t, word):
    """The byte ranges of T's PUBLIC_FIELDS cells, which hold public numbers."""
    return tuple((o, o + w) for o, w, p in layout_of(t, word)[2] if p == "field")


def contents(t, word, secret=True):
    """A region layout: public cells hold public numbers, others secrets."""
    size, _, cells = layout_of(t, word)
    public = [(o, o + w) for o, w, p in cells if p]

    def cell(lo, hi, width):
        if not secret:
            return M.PUB
        if lo == hi:
            for a, b in public:
                if a <= lo and lo + width <= b:
                    return M.PUB
        return M.SEC
    return cell, size


# ---------------------------------------------------------------------------
# IR dumps: routines, parameters and results

@dataclass
class Param:
    position: int
    type: str                   # the slot's lowered type
    name: str


@dataclass
class Routine:
    name: str
    result: str
    signature: str              # the signature table's text
    params: list
    body: str


def learn_structs(dump):
    """Record each named struct's fields as the dump spells them."""
    for m in re.finditer(r"struct \(", dump):
        depth, i = 1, m.end()
        while depth and i < len(dump):
            depth += {"(": 1, ")": -1}.get(dump[i], 0)
            i += 1
        name = re.match(r" nominal (?:\d+ )?(\w+)", dump[i:i + 80])
        if name:
            NAMED.setdefault(name[1], dump[m.start():i])


def routines(dump):
    learn_structs(dump)
    pointees = dict(re.findall(r"^pointee (\d+) (.+)$", dump, re.M))
    signatures = dict(re.findall(r"^signature (\d+) (.+)$", dump, re.M))
    out = {}
    for body in re.split(r"^item ", dump, flags=re.M)[1:]:
        header = body.partition("\n")[0].split()
        if len(header) < 3 or header[1] != "ROUTINE":
            continue
        sig = re.search(r" signature (\d+) ", body.partition("\n")[0])
        params = []
        for slot in re.finditer(r"^  slot \d+ (\S+) (.+?) param (\d+)(?: home \d+)?$", body, re.M):
            kind = re.sub(r"usize pointee (\d+)", lambda m: "pointer to " + pointees[m[1]], slot[2])
            params.append(Param(int(slot[3]), kind, slot[1]))
        params.sort(key=lambda p: p.position)
        result = header[header.index("result") + 1] if "result" in header else "none"
        out[header[2]] = Routine(header[2], result, signatures.get(sig[1], "") if sig else "",
                                 params, body)
    return out, pointees, signatures


def result_type(routine, pointees):
    """The lowered result of an aggregate return: the signature's result."""
    text = routine.signature.rpartition("->")[2].strip()
    text = re.sub(r" errors .*$", "", text)
    return text


# Source parameter modes: which pointer or slice parameters the routine may
# write through, and the element size of each slice.
SOURCE_PARAM = re.compile(r"^\s*(?:(inout)\s+|caller\s+)?(\w+)\s*:\s*(.+)$", re.S)


def source_params(name, word):
    module, _, short = name.rpartition(".")
    directory = ROOT / module.replace(".", "/")
    files = sorted(directory.glob("*.ldn")) if directory.is_dir() else []
    # A module-level fixed if can give a routine two bodies. Use a
    # shared contract only when every parameter list agrees.
    declarations = set()
    for path in files:
        text = path.read_text()
        for m in re.finditer(rf"^[ \t]*(?:public )?{re.escape(short)}\s*:\s*\(", text, re.M):
            depth, i = 1, m.end()
            while depth:
                depth += {"(": 1, ")": -1}.get(text[i], 0)
                i += 1
            declarations.add(" ".join(text[m.end():i - 1].split()))
    if not declarations:
        return None
    if len(declarations) != 1:
        raise M.Refusal(f"{name}: parameter lists differ between declarations")
    inner = declarations.pop()
    parts, depth, cur = [], 0, ""
    for ch in inner:
        depth += {"(": 1, "[": 1, ")": -1, "]": -1}.get(ch, 0)
        if ch == "," and depth == 0:
            parts.append(cur)
            cur = ""
        else:
            cur += ch
    if cur.strip():
        parts.append(cur)
    out = []
    for part in parts:
        pm = SOURCE_PARAM.match(part.strip())
        if not pm:
            raise M.Refusal(f"{name}: unreadable parameter {part!r}")
        mode, pname, ptype = pm.groups()
        ptype = " ".join(ptype.split())
        if ptype.startswith("type") or " is " in ptype:
            continue
        writes = bool(mode) or ptype.startswith(("ptr mut", "[]mut"))
        element = None
        em = re.match(r"\[\](?:mut )?(\w+)$", ptype)
        if em:
            element = SCALARS.get(em[1], word if em[1] in ("usize", "isize") else None)
            if module == "core.curve25519" and em[1] == "fe_word":
                element = word
        out.append((pname, writes, element))
    return out


# ---------------------------------------------------------------------------
# Contracts

@dataclass
class Contract:
    name: str
    params: list                # (kind, writes, element, type)
    secret_args: tuple
    secret_result: bool
    result: str
    fallible: bool
    word: int
    isa: object
    widths: tuple = ()          # bytes of each scalar parameter, 0 otherwise
    checked: bool = False       # an inventory routine, itself checked

    def apply(self, machine, st, ins):
        public = machine.public_inputs
        locations = self.isa.locations(self.params, self.word, call=True)
        values = [self.isa.read_argument(machine, st, loc) for loc in locations]
        for i, (loc, width) in enumerate(zip(locations, self.widths)):
            if loc[0] == "reg" and 0 < width < self.word:
                # A narrow argument is its register's low part: the bits
                # above it are not the callee's, whatever they hold.
                values[i] = machine.value(st, f"{loc[1]}:{8 * width}")
        for i, (v, p) in enumerate(zip(values, self.params), 1):
            if v.sec and i not in self.secret_args:
                machine.find(ins, f"secret argument {i} to {self.name}")
        for (kind, writes, element, t), v in zip(self.params, values):
            if not writes:
                continue
            written = M.PUB if public else M.SEC
            if self.name in WRITES_VALUE:
                k = WRITES_VALUE[self.name]
                if k == 0 or not values[k - 1].sec:
                    written = M.PUB
            if kind == "slice":
                self.write_slice(machine, st, ins, v, element, written)
            elif kind == "pointer":
                size = t.size(self.word) if t is not None else None
                self.write(machine, st, ins, v, size, written)
                if self.checked and t is not None:
                    # A checked callee stores no secret in a public field:
                    # those cells keep a public number.
                    for region, lo, hi in v.ptrs:
                        if region != "null" and lo == hi:
                            mem = st.mems[region]
                            for a, b in kept_public(t, self.word):
                                mem.store(lo + a, lo + a, b - a, M.PUB, region=machine.region(region))
        result = M.SEC if self.secret_result and not public else M.PUB
        for r in self.isa.ABI.caller_saved:
            M.set_reg(st, r, M.SEC)
        if self.result not in ("none", "array", "struct", "noreturn"):
            for r in self.isa.result_registers(self.result, self.word):
                M.set_reg(st, r, result)
        if self.fallible and self.isa.ABI.status:
            M.set_reg(st, self.isa.ABI.status, M.V(num=(0, 2 ** 32 - 1)))
        self.isa.after_call(machine, st)

    def write(self, machine, st, ins, v, size, written):
        if v.sec:
            machine.find(ins, f"secret address passed to {self.name}")
        if size is None:
            raise M.Refusal(f"{machine.name}: {self.name} writes an unknown extent")
        for region, lo, hi in v.ptrs:
            if region == "null":
                continue
            r = machine.region(region)
            if not r.writable:
                raise M.Refusal(f"{machine.name}: {self.name} writes read-only {region}")
            mem = st.mems.setdefault(region, M.Memory())
            mem.store(lo, hi + size - 1, 1, written, region=r, weak=True)
        if v.num is not None or not v.ptrs:
            raise M.Refusal(f"{machine.name}: {self.name} writes through an unknown pointer")

    def write_slice(self, machine, st, ins, desc, element, written):
        word = self.word
        for region, lo, hi in desc.ptrs:
            if region == "null":
                continue
            r = machine.region(region)
            mem = st.mems.get(region)
            data = mem.load(r, lo, hi, word) if mem else r.layout(lo, hi, word)
            length = mem.load(r, lo + word, hi + word, word) if mem else r.layout(lo + word, hi + word, word)
            if element is None or length.num is None or length.sec:
                raise M.Refusal(f"{machine.name}: {self.name} writes a slice of unknown extent")
            size = element * length.num[1]
            for dregion, dlo, dhi in data.ptrs:
                if dregion == "null":
                    continue
                dr = machine.region(dregion)
                if dregion == "stack" or (dr.extent is None and size != M.INF):
                    if size == M.INF:
                        raise M.Refusal(f"{machine.name}: {self.name} writes an unbounded slice")
                    dmem = st.mems.setdefault(dregion, M.Memory())
                    dmem.store(dlo, dhi + int(size) - 1, 1, written, region=dr, weak=True)
                elif dr.extent is None:
                    dmem = st.mems.setdefault(dregion, M.Memory())
                    dmem.store(-M.INF, M.INF, 1, written, region=dr, weak=True)
                else:
                    dmem = st.mems.setdefault(dregion, M.Memory())
                    dmem.store(0, dr.extent - 1, 1, written, region=dr, weak=True)
        if desc.num is not None or not desc.ptrs:
            raise M.Refusal(f"{machine.name}: {self.name} receives an unknown slice")


def param_kind(p):
    t = p.type
    if t in ("address of [2]usize", "elements 2 of usize"):
        return "slice", None
    m = re.match(r"(?:address of|pointer to) (.+)$", t)
    if m:
        return "pointer", m[1]
    return "scalar", t.split()[0]


def contract_for(name, routines_, isa, word, inventory):
    r = routines_.get(name)
    if r is None:
        return None
    if name in inventory:
        secret_args = SECRET_SCALARS.get(name, ())
        secret_result = name not in PUBLIC_INPUTS and r.result not in ("none",)
    elif name in HELPERS:
        secret_args, secret_result = HELPERS[name]
    else:
        return None
    widths = tuple(SCALARS.get(param_kind(p)[1], 0) if param_kind(p)[0] == "scalar" else 0
                   for p in r.params)
    return Contract(name, typed_params(r, word), secret_args, secret_result,
                    r.result, " errors " in r.signature, word, isa, widths, name in inventory)


def typed_params(r, word):
    source = source_params(r.name, word)
    hidden = len(r.params) - len(source) if source is not None else 0
    source = source or []
    out = []
    for i, p in enumerate(r.params):
        kind, t = param_kind(p)
        if i < hidden:
            # The caller's storage for an aggregate result comes first.
            text = r.signature.rpartition("->")[2].strip()
            out.append(("pointer", True, None, parse_type(re.sub(r" errors .*$", "", text))))
            continue
        _, writes, element = source[i - hidden] if source else (None, kind != "scalar", None)
        if p.type.startswith("address of") and kind == "pointer" and not writes:
            # An aggregate passed by value travels as the address of a copy.
            writes = False
        out.append((kind, writes, element, parse_type(t) if kind == "pointer" else None))
    return out


# ---------------------------------------------------------------------------
# One routine

def entry_state(r, isa, word, public_inputs):
    """Regions, registers and incoming stack cells for R's parameters."""
    regions = {}
    params = typed_params(r, word)
    secrets = SECRET_SCALARS.get(r.name, ())
    locations = isa.locations(params, word)
    values = []
    for i, ((kind, writes, element, t), loc) in enumerate(zip(params, locations), 1):
        name = f"arg{i}"
        if kind == "slice":
            data = name + ".data"
            regions[data] = M.Region(data, lambda lo, hi, w, s=not public_inputs: M.SEC if s else M.PUB)

            def desc(lo, hi, w, data=data):
                if lo == hi == 0 and w == word:
                    return M.pointer(data)
                if lo == hi == word and w == word:
                    return M.V(num=(0, M.INF))
                if 0 <= lo and hi + w <= 2 * word:
                    # A copy loop reads the descriptor at an offset it
                    # does not resolve: the address or the length, both
                    # public, or a byte of one.
                    if w == word and hi <= word:
                        return M.join(M.pointer(data), M.V(num=(0, M.INF)))
                    return M.V(num=(0, M.INF))
                return M.SEC
            regions[name] = M.Region(name, desc, writable=False, extent=2 * word)
            values.append(M.pointer(name))
        elif kind == "pointer":
            layout, size = contents(t, word, secret=not public_inputs)
            regions[name] = M.Region(name, layout, writable=True, extent=size,
                                     kept=kept_public(t, word))
            values.append(M.pointer(name))
        else:
            values.append(M.SEC if i in secrets and not public_inputs else M.PUB)
    regs, stack = isa.entry(params, locations, values, word)
    return regions, regs, stack


def check_routine(r, body, isa, word, routines_, inventory, policy, symbols):
    public_inputs = r.name in PUBLIC_INPUTS
    # An extern(c) routine's entry follows the target's C convention.
    isa.c_routine = " link " in r.body.partition("\n")[0]
    regions, regs, stack = entry_state(r, isa, word, public_inputs)
    instructions = isa.decode(body, symbols)
    blocks, entry = M.blocks_of(instructions)
    calls = {}
    called = {op.target for ins in instructions for op in ins.ops if op.kind == "call"}
    for symbol in called:
        name = symbols.get(symbol)
        c = contract_for(name, routines_, isa, word, inventory) if name else None
        if c is not None:
            calls[symbol] = c
    disclosure = None
    if r.name in DISCLOSURES:
        disclosure = isa.disclosure(r, DISCLOSURES[r.name], symbols)
    machine = M.Machine(r.name, blocks, entry, isa.ABI, regions, regs, stack,
                        calls, policy, disclosure)
    machine.public_inputs = public_inputs
    findings = machine.run()
    if disclosure is not None:
        findings += disclosure.verdict(machine)
    return findings


# ---------------------------------------------------------------------------
# Targets

ISAS = {"wasm32": "machine_wasm", "wasm32-wasi": "machine_wasm", "wasm32-browser": "machine_wasm",
        "x86-64": "machine_x86", "arm64": "machine_arm64", "rv64": "machine_riscv",
        "rv32": "machine_riscv", "cortex-m0": "machine_thumb", "xtensa": "machine_xtensa"}


def isa_for(target):
    import importlib
    name = next((m for suffix, m in ISAS.items() if target.endswith(suffix)), None)
    if name is None:
        raise M.Refusal(f"no machine checker for {target}")
    module = importlib.import_module("." + name, __package__) if __package__ else importlib.import_module(name)
    return module.for_target(target)


# The library the sources compile against; a test points it at a mutant.
LIBRARY = "."


def compile_source(refine, source, target, level, profile, work):
    optimize, specialize = profile.split("/")
    stem = Path(work) / f"{source.parent.name if source.name == 'main.ldn' else source.stem}-{target}-{level}-{optimize}-{specialize}"
    common = [refine, "compile", f"--library={LIBRARY}", f"--target={target}", f"--level={level}",
              f"--optimize={optimize}", f"--specialize={specialize}"]
    stem = str(stem)
    ir = Path(stem + ".ir")
    subprocess.run([*common, "--emit=ir-annotated", source, "-o", ir], check=True, cwd=ROOT)
    if target.startswith("wasm32"):
        out = Path(stem + ".wasm")
        subprocess.run([*common, source, "-o", out], check=True, cwd=ROOT)
        return ir.read_text(), out.read_bytes()
    out = Path(stem + ".s")
    subprocess.run([*common, "--emit=asm", source, "-o", out], check=True, cwd=ROOT)
    return ir.read_text(), out.read_text()


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()[:16]


AES_LEVELS = {"x86-64-v3-crypto", "armv8-a+crypto", "armv8-a+crypto+sha3"}


def check_chacha_xor(level, body):
    """Distinguish a full-block XOR from register clearing at return."""
    if level in ("x86-64-v1", "x86-64-v2"):
        if re.search(r"%ymm|\bvpxor\b", body):
            raise M.Refusal(f"{level}: unexpected AVX in ChaCha XOR")
        pattern = r"pxor (%xmm\d+), (%xmm\d+)"
    elif level in ("x86-64-v3", "x86-64-v4", "x86-64-v3-crypto"):
        pattern = r"vpxor (%ymm\d+), (%ymm\d+), %ymm\d+"
    elif level in LEVELS["linux-arm64"]:
        pattern = r"eor v\d+\.16b, (v\d+)\.16b, (v\d+)\.16b"
    else:
        return
    if not any(a != b for a, b in re.findall(r"\b" + pattern, body)):
        raise M.Refusal(f"{level}: missing full-block ChaCha vector XOR")


def check_level(level, code):
    """Check optional instructions even in helpers outside the inventory."""
    if not isinstance(code, str):
        return
    allowed = {
        "aesenc|aesenclast|pclmulqdq|sha256rnds2|sha256msg[12]": {"x86-64-v3-crypto"},
        "aese|aesmc|pmull": {"armv8-a+crypto", "armv8-a+crypto+sha3"},
        "sha256h2?": {"armv8-a+crypto", "armv8-a+crypto+sha3"},
        "eor3": {"armv8-a+crypto+sha3"},
        "sha(256|512)(sum|sig)[01]": {"rv64gc_zkn"},
        r"vsha2c[lh]\.vv|vsetivli": {"rv64gcv_zvkn"},
        "roriw?": {"rv64gc_zkn", "rv32imac_zbb_zbkb"},
    }
    instructions = set(re.findall(r"^[ \t]*([a-z][\w.]*)[ \t]", code, re.M))
    for pattern, levels in allowed.items():
        if level not in levels:
            for op in instructions:
                if re.fullmatch(pattern, op):
                    raise M.Refusal(f"{level}: unexpected {op}")


def check_source(refine, source, names, target, level, profile, work, inventory):
    """Check NAMES in SOURCE's code for one configuration: name -> (digest, findings)."""
    dump, code = compile_source(refine, source_for(source, target), target, level, profile, work)
    check_level(level, code)
    isa = isa_for(target)
    word = isa.ABI.word
    routines_, _, _ = routines(dump)
    symbols = isa.symbols(code, routines_)
    policy = isa.variable_latency(level)
    out = {}
    for name in names:
        if name not in routines_:
            raise M.Refusal(f"{target} {level} {profile}: no routine {name}")
        body = isa.function(code, symbols, name)
        if name in ("core.gcm.gcm_encrypt", "core.gcm.gcm_clmul") and level in AES_LEVELS:
            if name == "core.gcm.gcm_encrypt":
                required = ("aesenc", "aesenclast") if level.startswith("x86") else ("aese", "aesmc")
            else:
                required = ("pclmulqdq",) if level.startswith("x86") else ("pmull",)
            for op in required:
                if not re.search(rf"^\s*{op}\s", body, re.M):
                    raise M.Refusal(f"{level}: {name} lacks {op}")
        if name == "core.chacha.chacha_rounds" and level == "rv32imac_zbb_zbkb" and profile == "speed/auto":
            if not re.search(r"^\s*rori\s", body, re.M):
                raise M.Refusal(f"{level}: missing quarter-round rotate")
        if name.startswith("core.sha2.compress_") and level == "rv64gc_zkn":
            for part in ("sig0", "sig1", "sum0", "sum1"):
                op = "sha" + name[-3:] + part
                if not re.search(rf"^\s*{op}\s", body, re.M):
                    raise M.Refusal(f"{level}: {name} lacks {op}")
        if name == "core.sha2.compress_256" and level == "x86-64-v3-crypto":
            for op in ("sha256rnds2", "sha256msg1", "sha256msg2"):
                if not re.search(rf"^\s*{op}\s", body, re.M):
                    raise M.Refusal(f"{level}: {name} lacks {op}")
        if name.startswith("core.sha2.four_"):
            required = (("vsha2cl.vv", "vsha2ch.vv") if level == "rv64gcv_zvkn"
                        else ("sha256h", "sha256h2"))
            for op in required:
                if not re.search(rf"^\s*{re.escape(op)}\s", body, re.M):
                    raise M.Refusal(f"{level}: {name} lacks {op}")
        if name == "core.sha3.permute" and level == "armv8-a+crypto+sha3" and "eor3 " not in body:
            raise M.Refusal(f"{level}: missing SHA-3 parity instruction")
        if name == "core.chacha.chacha_xor" and profile == "speed/auto":
            check_chacha_xor(level, body)
        try:
            findings = check_routine(routines_[name], body, isa, word, routines_, inventory,
                                     policy, symbols)
        except M.Refusal as error:
            findings = [M.Finding(name, f"cannot check: {error}")]
        out[name] = (digest(body), findings)
    return out


def run_job(task):
    refine, work, job = task
    inv, source, names, (target, level, profile), inventory = job
    try:
        return job, check_source(refine, source, names, target, level, profile, work, inventory), None
    except (M.Refusal, subprocess.CalledProcessError) as error:
        return job, None, error


def configurations(targets, levels, profiles):
    for target in targets:
        for level in LEVELS[target]:
            if levels and level not in levels:
                continue
            for profile in profiles:
                yield target, level, profile


# The curve's target-dependent routines. The 32-bit field path's carry,
# fold and squaring rows exist on every target whose word is 32 bits, the
# WebAssembly ones included; the comb's recoding and table select on the
# freestanding ones, plain wasm32 included; the shared rows on RV32.
CURVE_NARROW_TARGETS = ("cortex-m0", "rv32", "xtensa")
CURVE_FIELD32_TARGETS = CURVE_NARROW_TARGETS + ("wasm32", "wasm32-wasi", "wasm32-browser")
CURVE_COMB_TARGETS = CURVE_NARROW_TARGETS + ("wasm32",)
CURVE_FIELD32 = {"core.curve25519." + k for k in NARROW}
CURVE_COMB = {"core.curve25519." + k for k in FREESTANDING}
CURVE_RV32 = {"core.curve25519." + k for k in RV32}


def curve_extra(target):
    """How many target-dependent curve routines TARGET's code holds."""
    return (len(CURVE_FIELD32) * (target in CURVE_FIELD32_TARGETS)
            + len(CURVE_COMB) * (target in CURVE_COMB_TARGETS)
            + len(CURVE_RV32) * (target == "rv32"))


# Reviewed records: a routine the check cannot clear may pass only on a
# record of its reviewed body, `target level profile routine digest`, one a
# line.  A changed body no longer matches its record and fails; a record
# for a routine the check clears is stale and fails too.
RECORDS = ROOT / "compiler/tests/crypto/machine-reviewed.txt"


def read_records(path=RECORDS):
    out = {}
    for line in Path(path).read_text().splitlines():
        line = line.split("#", 1)[0].strip()
        if not line:
            continue
        target, level, profile, routine, dig = line.split()
        key = (target, level, profile, routine)
        if key in out:
            raise ValueError(f"{path}: two records for {' '.join(key)}")
        out[key] = dig
    return out


def judge(key, dig, findings, records):
    """The findings that stand for KEY after its reviewed record, if any."""
    record = records.get(key)
    if record is None:
        return findings
    name = key[3]
    if not findings:
        return [M.Finding(name, "stale reviewed record: the check clears this body")]
    if record != dig:
        return [M.Finding(name, f"changed body {dig} invalidates its reviewed record {record}")]
    return []


WIDE_NAMES = {"core.gcm." + n for n in WIDE_GCM}


def select(names, target, level, source=None):
    """The routines of NAMES that TARGET's code at LEVEL holds, compiled
    from SOURCE where the program decides it (the one-block primitive)."""
    selected = names
    if target not in GCM_TARGETS:
        selected = tuple(n for n in names if n not in WIDE_NAMES)
    if level != "rv64gcv_zvkn":
        selected = tuple(n for n in selected if n != "core.sha2.four_512")
        if level not in ("armv8-a+crypto", "armv8-a+crypto+sha3"):
            selected = tuple(n for n in selected if n != "core.sha2.four_256")
    if level in AES_LEVELS:
        selected = tuple(n for n in selected if n not in {
            "core.gcm.gcm_mix", "core.gcm.gcm_spread", "core.gcm.gcm_transpose",
            "core.gcm.gcm_shiftrows"})
    else:
        selected = tuple(n for n in selected if n != "core.gcm.gcm_clmul")
    if target not in NARROW_TARGETS:
        selected = tuple(n for n in selected if n not in NARROW_ONLY)
    else:
        selected = tuple(n for n in selected if n not in WIDE_ONLY
                         or n == "core.chacha.chacha_rounds"
                         or (n == "core.gcm.gcm_encrypt" and BLOCK in str(source)))
        if target == "cortex-m0":
            selected = tuple(n for n in selected if n != "core.chacha.chacha_rounds")
    if target not in CURVE_FIELD32_TARGETS:
        selected = tuple(n for n in selected if n not in CURVE_FIELD32)
    if target not in CURVE_COMB_TARGETS:
        selected = tuple(n for n in selected if n not in CURVE_COMB)
    if target != "rv32":
        selected = tuple(n for n in selected if n not in CURVE_RV32)
    return selected


def matrix(refine, targets=None, levels=None, profiles=None, inventories=None,
           routines_=None, jobs=0, records=None, out=print):
    """Check the inventories' routines in every configuration.

    Returns ({(target, level, profile): [checked, failed]}, failures)."""
    targets = targets or list(LEVELS)
    profiles = profiles or PROFILES
    inventories = inventories or list(INVENTORIES)
    records = read_records() if records is None else records
    inventory = set(n for sources in INVENTORIES.values() for ns in sources.values() for n in ns)
    work_items = []
    for inv in inventories:
        for source, names in INVENTORIES[inv].items():
            if routines_:
                names = tuple(n for n in names if n in routines_ or n.rpartition(".")[2] in routines_)
                if not names:
                    continue
            for config in configurations(targets, levels, profiles):
                selected = select(names, config[0], config[1], source)
                if selected:
                    work_items.append((inv, source, selected, config, inventory))
    failures = 0
    rows = {key: [0, 0] for key in configurations(targets, levels, profiles)}
    import os
    with tempfile.TemporaryDirectory(prefix="landin-machine-") as work:
        with ProcessPoolExecutor(max_workers=jobs or os.cpu_count() or 4) as pool:
            for job, result, error in pool.map(run_job, [(refine, work, j) for j in work_items]):
                inv, source, names, key, _ = job
                if error is not None:
                    failures += 1
                    rows[key][1] += len(names)
                    rows[key][0] += len(names)
                    out(f"REFUSED {' '.join(key)} {source}: {error}")
                    continue
                for name, (dig, findings) in result.items():
                    rows[key][0] += 1
                    findings = judge((*key, name), dig, findings, records)
                    if findings:
                        failures += 1
                        rows[key][1] += 1
                        for f in findings:
                            out(f"FAIL {' '.join(key)} {f}")
    return rows, failures


def table(rows, profiles=None):
    profiles = profiles or PROFILES
    lines = [f"{'target':16} {'level':22} " + " ".join(f"{p:>10}" for p in profiles)]
    seen = []
    for target, level, _ in rows:
        if (target, level) not in seen:
            seen.append((target, level))
    for target, level in seen:
        cells = []
        for p in profiles:
            checked, failed = rows.get((target, level, p), [0, 0])
            cells.append(f"{checked - failed:>4}/{checked:<5}")
        lines.append(f"{target:16} {level:22} " + " ".join(f"{c:>10}" for c in cells))
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Controls: the leaks compiler/tests/crypto holds, each with what the
# emitted code must give at the target's first level and speed/auto.

CONTROL_SOURCES = (Path("compiler/tests/crypto/leaks.ldn"), Path("compiler/tests/crypto/control.ldn"))
WASM_CONTROLS = Path("compiler/tests/crypto/control_wasm.ldn")
#  The backends that make a comparison's truth value with a branch.
TRUTH_BY_BRANCH = {"cortex-m0", "xtensa"}
CONTROLS = {
    # name: (secret scalar positions, expectation)
    "branch_leak": ((1,), "finding"),
    "lookup_leak": ((1,), "finding"),
    "divide_leak": ((1, 2), "finding"),
    "narrow_leak": ((1,), "finding"),
    "early_status": ((), "finding"),
    "unknown_callee": ((1,), "refused"),
    "compare_leak": ((1, 2), "truth"),
    "equal_leak": ((1, 2), "truth"),
    "invert_leak": ((1,), "clean"),
    "ct_eq": ((1, 2), "clean"),
    "minimum": ((1, 2), "clean"),
    "wipe": ((), "clean"),
    "forget": ((1,), "clean"),
}


def control_outcome(target, name, findings, refusal):
    expected = CONTROLS[name][1]
    if expected == "truth":
        expected = "finding" if target in TRUTH_BY_BRANCH else "clean"
    if refusal is not None:
        got = "refused" if "unknown callee" in refusal else f"refused ({refusal})"
    else:
        got = "finding" if findings else "clean"
    return expected, got


def controls(refine, targets=None, out=print):
    """Check every control on every target; the number checked."""
    targets = targets or list(LEVELS)
    checked = 0
    problems = []
    with tempfile.TemporaryDirectory(prefix="landin-controls-") as work:
        for target in targets:
            level = LEVELS[target][0]
            isa = isa_for(target)
            sources = (WASM_CONTROLS,) if target.startswith("wasm32") else CONTROL_SOURCES
            for source in sources:
                dump, code = compile_source(refine, source, target, level, "speed/auto", work)
                routines_, _, _ = routines(dump)
                symbols = isa.symbols(code, routines_)
                for full in routines_:
                    name = full.rpartition(".")[2]
                    if name not in CONTROLS or full.startswith("core."):
                        continue
                    SECRET_SCALARS[full] = CONTROLS[name][0]
                    if name == "early_status":
                        DISCLOSURES[full] = None
                    body = isa.function(code, symbols, full)
                    findings, refusal = [], None
                    try:
                        findings = check_routine(routines_[full], body, isa, isa.ABI.word, routines_,
                                                 {"core.bits.ct_eq"}, isa.variable_latency(level),
                                                 symbols)
                    except M.Refusal as error:
                        refusal = str(error)
                    expected, got = control_outcome(target, name, findings, refusal)
                    checked += 1
                    detail = "; ".join(f.what + " " + f.where.split(": ", 1)[-1] for f in findings)
                    out(f"{target:16} {name:16} {got:10} {detail or refusal or ''}")
                    if got != expected:
                        problems.append(f"{target} {name}: expected {expected}, got {got}")
    missing = len(targets) * len(CONTROLS) - checked
    if missing:
        problems.append(f"{missing} control(s) missing from the compiled sources")
    if problems:
        raise ValueError("; ".join(problems))
    return checked


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("refine", type=Path)
    parser.add_argument("--target", action="append", choices=sorted(LEVELS))
    parser.add_argument("--level", action="append")
    parser.add_argument("--profile", action="append", choices=PROFILES)
    parser.add_argument("--inventory", action="append", choices=sorted(INVENTORIES))
    parser.add_argument("--routine", action="append", help="check only these routines")
    parser.add_argument("--jobs", type=int, default=0)
    parser.add_argument("--controls", action="store_true",
                        help="check the leak controls instead of the inventories")
    args = parser.parse_args(argv)
    refine = args.refine.resolve()
    if args.controls:
        try:
            print(f"{controls(refine, args.target)} controls as expected")
        except ValueError as error:
            print(error)
            return 1
        return 0
    rows, failures = matrix(refine, args.target, args.level, args.profile, args.inventory,
                            args.routine, args.jobs, out=lambda line: print(line, flush=True))
    if not any(count for count, _ in rows.values()):
        print("no routines selected: check the target, level, inventory and routine filters",
              file=sys.stderr)
        return 1
    print(table(rows, args.profile))
    if failures:
        print(f"{failures} routine(s) failed or could not be checked")
        return 1
    print("every routine clean")
    return 0


if __name__ == "__main__":
    sys.exit(main())
