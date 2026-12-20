"""WebAssembly modules for the machine secret-flow check.

The compiler emits a binary core module, not assembly. This reads it into
one line of text per instruction, the form the reviewed control records
hold, and translates each function's structured code into the operations
the register machines use: the operand stack's slots and the locals become
registers, a block's end and a loop's start become labels, and `br_if`,
`if` and `br_table` become conditional transfers, the only places a
WebAssembly engine is bound to branch.
"""
import re
import struct

if __package__:
    from . import machine as M
else:
    import machine as M

VALTYPES = {0x7F: "i32", 0x7E: "i64", 0x7D: "f32", 0x7C: "f64", 0x7B: "v128",
            0x70: "funcref", 0x6F: "externref"}


class Reader:
    def __init__(self, data, at=0, end=None):
        self.data, self.at, self.end = data, at, len(data) if end is None else end

    def byte(self):
        b = self.data[self.at]
        self.at += 1
        return b

    def u(self):
        out = shift = 0
        while True:
            b = self.byte()
            out |= (b & 0x7F) << shift
            shift += 7
            if b < 0x80:
                return out

    def s(self, bits):
        out = shift = 0
        while True:
            b = self.byte()
            out |= (b & 0x7F) << shift
            shift += 7
            if b < 0x80:
                if b & 0x40 and shift < bits + 7:
                    out -= 1 << shift
                return out

    def bytes(self, n):
        out = self.data[self.at:self.at + n]
        self.at += n
        return out

    def name(self):
        return self.bytes(self.u()).decode()

    def done(self):
        return self.at >= self.end


class Module:
    def __init__(self, data):
        if data[:4] != b"\0asm":
            raise M.Refusal("not a WebAssembly module")
        self.types, self.imports, self.functions, self.bodies = [], [], [], []
        self.globals, self.data_ranges, self.passive = [], [], []
        r = Reader(data, 8)
        while not r.done():
            sid = r.byte()
            size = r.u()
            end = r.at + size
            s = Reader(data, r.at, end)
            if sid == 1:
                for _ in range(s.u()):
                    s.byte()
                    params = [VALTYPES[s.byte()] for _ in range(s.u())]
                    results = [VALTYPES[s.byte()] for _ in range(s.u())]
                    self.types.append((params, results))
            elif sid == 2:
                for _ in range(s.u()):
                    module, field, kind = s.name(), s.name(), s.byte()
                    if kind == 0:
                        self.imports.append((f"{module}.{field}", s.u()))
                    elif kind == 1:
                        s.byte()
                        self.limits(s)
                    elif kind == 2:
                        self.limits(s)
                    elif kind == 3:
                        s.byte()
                        s.byte()
            elif sid == 3:
                self.functions = [s.u() for _ in range(s.u())]
            elif sid == 6:
                for _ in range(s.u()):
                    t = VALTYPES[s.byte()]
                    s.byte()
                    self.globals.append(t)
                    self.skip_expr(s)
            elif sid == 10:
                for _ in range(s.u()):
                    n = s.u()
                    self.bodies.append((s.at, s.at + n))
                    s.at += n
            elif sid == 11:
                for _ in range(s.u()):
                    flags = s.u()
                    offset = None
                    if flags in (0, 2):
                        if flags == 2:
                            s.u()
                        offset = self.const_expr(s)
                    n = s.u()
                    if offset is not None:
                        self.data_ranges.append((offset, offset + n))
                    elif flags == 1:
                        self.passive.append(n)
                    s.at += n
            r.at = end
        self.data = data

    @staticmethod
    def limits(s):
        flag = s.byte()
        s.u()
        if flag & 1:
            s.u()

    @staticmethod
    def skip_expr(s):
        while True:
            op = s.byte()
            if op == 0x0B:
                return
            if op in (0x41,):
                s.s(32)
            elif op == 0x42:
                s.s(64)
            elif op == 0x23:
                s.u()
            elif op == 0x43:
                s.bytes(4)
            elif op == 0x44:
                s.bytes(8)

    @staticmethod
    def const_expr(s):
        value = 0
        while True:
            op = s.byte()
            if op == 0x0B:
                return value
            if op == 0x41:
                value = s.s(32)
            elif op == 0x42:
                value = s.s(64)
            elif op == 0x23:
                s.u()

    def signature(self, index):
        """(params, results) of function INDEX, imports first."""
        if index < len(self.imports):
            return self.types[self.imports[index][1]]
        return self.types[self.functions[index - len(self.imports)]]


# Opcode table: name and immediates. "m" is a memory argument (align,
# offset); "bt" a block type; "l" a label; "x" an index; "i32"/"i64"
# constants.
OPS = {
    0x00: ("unreachable", ""), 0x01: ("nop", ""), 0x02: ("block", "bt"), 0x03: ("loop", "bt"),
    0x04: ("if", "bt"), 0x05: ("else", ""), 0x0B: ("end", ""), 0x0C: ("br", "l"),
    0x0D: ("br_if", "l"), 0x0E: ("br_table", "table"), 0x0F: ("return", ""),
    0x10: ("call", "x"), 0x11: ("call_indirect", "xx"), 0x1A: ("drop", ""), 0x1B: ("select", ""),
    0x1C: ("select", "types"),
    0x20: ("local.get", "x"), 0x21: ("local.set", "x"), 0x22: ("local.tee", "x"),
    0x23: ("global.get", "x"), 0x24: ("global.set", "x"),
    0x28: ("i32.load", "m"), 0x29: ("i64.load", "m"), 0x2A: ("f32.load", "m"), 0x2B: ("f64.load", "m"),
    0x2C: ("i32.load8_s", "m"), 0x2D: ("i32.load8_u", "m"), 0x2E: ("i32.load16_s", "m"),
    0x2F: ("i32.load16_u", "m"), 0x30: ("i64.load8_s", "m"), 0x31: ("i64.load8_u", "m"),
    0x32: ("i64.load16_s", "m"), 0x33: ("i64.load16_u", "m"), 0x34: ("i64.load32_s", "m"),
    0x35: ("i64.load32_u", "m"), 0x36: ("i32.store", "m"), 0x37: ("i64.store", "m"),
    0x38: ("f32.store", "m"), 0x39: ("f64.store", "m"), 0x3A: ("i32.store8", "m"),
    0x3B: ("i32.store16", "m"), 0x3C: ("i64.store8", "m"), 0x3D: ("i64.store16", "m"),
    0x3E: ("i64.store32", "m"), 0x3F: ("memory.size", "b"), 0x40: ("memory.grow", "b"),
    0x41: ("i32.const", "i32"), 0x42: ("i64.const", "i64"), 0x43: ("f32.const", "f32"),
    0x44: ("f64.const", "f64"),
}
_NUMERIC = """
45 i32.eqz 46 i32.eq 47 i32.ne 48 i32.lt_s 49 i32.lt_u 4A i32.gt_s 4B i32.gt_u 4C i32.le_s
4D i32.le_u 4E i32.ge_s 4F i32.ge_u 50 i64.eqz 51 i64.eq 52 i64.ne 53 i64.lt_s 54 i64.lt_u
55 i64.gt_s 56 i64.gt_u 57 i64.le_s 58 i64.le_u 59 i64.ge_s 5A i64.ge_u 5B f32.eq 5C f32.ne
5D f32.lt 5E f32.gt 5F f32.le 60 f32.ge 61 f64.eq 62 f64.ne 63 f64.lt 64 f64.gt 65 f64.le
66 f64.ge 67 i32.clz 68 i32.ctz 69 i32.popcnt 6A i32.add 6B i32.sub 6C i32.mul 6D i32.div_s
6E i32.div_u 6F i32.rem_s 70 i32.rem_u 71 i32.and 72 i32.or 73 i32.xor 74 i32.shl 75 i32.shr_s
76 i32.shr_u 77 i32.rotl 78 i32.rotr 79 i64.clz 7A i64.ctz 7B i64.popcnt 7C i64.add 7D i64.sub
7E i64.mul 7F i64.div_s 80 i64.div_u 81 i64.rem_s 82 i64.rem_u 83 i64.and 84 i64.or 85 i64.xor
86 i64.shl 87 i64.shr_s 88 i64.shr_u 89 i64.rotl 8A i64.rotr 8B f32.abs 8C f32.neg 8D f32.ceil
8E f32.floor 8F f32.trunc 90 f32.nearest 91 f32.sqrt 92 f32.add 93 f32.sub 94 f32.mul 95 f32.div
96 f32.min 97 f32.max 98 f32.copysign 99 f64.abs 9A f64.neg 9B f64.ceil 9C f64.floor 9D f64.trunc
9E f64.nearest 9F f64.sqrt A0 f64.add A1 f64.sub A2 f64.mul A3 f64.div A4 f64.min A5 f64.max
A6 f64.copysign A7 i32.wrap_i64 A8 i32.trunc_f32_s A9 i32.trunc_f32_u AA i32.trunc_f64_s
AB i32.trunc_f64_u AC i64.extend_i32_s AD i64.extend_i32_u AE i64.trunc_f32_s AF i64.trunc_f32_u
B0 i64.trunc_f64_s B1 i64.trunc_f64_u B2 f32.convert_i32_s B3 f32.convert_i32_u
B4 f32.convert_i64_s B5 f32.convert_i64_u B6 f32.demote_f64 B7 f64.convert_i32_s
B8 f64.convert_i32_u B9 f64.convert_i64_s BA f64.convert_i64_u BB f64.promote_f32
BC i32.reinterpret_f32 BD i64.reinterpret_f64 BE f32.reinterpret_i32 BF f64.reinterpret_i64
C0 i32.extend8_s C1 i32.extend16_s C2 i64.extend8_s C3 i64.extend16_s C4 i64.extend32_s
"""
_parts = _NUMERIC.split()
for _code, _name in zip(_parts[::2], _parts[1::2]):
    OPS[int(_code, 16)] = (_name, "")
FC = {0: "i32.trunc_sat_f32_s", 1: "i32.trunc_sat_f32_u", 2: "i32.trunc_sat_f64_s",
      3: "i32.trunc_sat_f64_u", 4: "i64.trunc_sat_f32_s", 5: "i64.trunc_sat_f32_u",
      6: "i64.trunc_sat_f64_s", 7: "i64.trunc_sat_f64_u", 8: "memory.init", 9: "data.drop",
      10: "memory.copy", 11: "memory.fill"}
ATOMIC = {0x00: "memory.atomic.notify", 0x01: "memory.atomic.wait32", 0x02: "memory.atomic.wait64",
          0x03: "atomic.fence", 0x10: "i32.atomic.load", 0x11: "i64.atomic.load",
          0x12: "i32.atomic.load8_u", 0x13: "i32.atomic.load16_u", 0x14: "i64.atomic.load8_u",
          0x15: "i64.atomic.load16_u", 0x16: "i64.atomic.load32_u", 0x17: "i32.atomic.store",
          0x18: "i64.atomic.store", 0x19: "i32.atomic.store8", 0x1A: "i32.atomic.store16",
          0x1B: "i64.atomic.store8", 0x1C: "i64.atomic.store16", 0x1D: "i64.atomic.store32"}


def disassemble(module, index, names):
    """Function INDEX as text: one instruction a line, calls by name."""
    start, end = module.bodies[index - len(module.imports)]
    r = Reader(module.data, start, end)
    params, results = module.signature(index)
    lines = [f"func ({' '.join(params)}) -> ({' '.join(results)})"]
    for _ in range(r.u()):
        n, t = r.u(), VALTYPES[r.byte()]
        lines.append(f"local {n} {t}")
    while not r.done():
        op = r.byte()
        if op == 0xFC:
            sub = r.u()
            name = FC.get(sub)
            if name is None:
                raise M.Refusal(f"unknown instruction 0xFC {sub}")
            if name == "memory.copy":
                r.byte()
                r.byte()
            elif name == "memory.fill":
                r.byte()
            elif name in ("memory.init",):
                name += f" {r.u()}"
                r.byte()
            elif name == "data.drop":
                name += f" {r.u()}"
            lines.append(name)
            continue
        if op == 0xFE:
            sub = r.u()
            name = ATOMIC.get(sub)
            if name is None:
                raise M.Refusal(f"unknown atomic 0xFE {sub}")
            if name == "atomic.fence":
                r.byte()
                lines.append(name)
            else:
                align, offset = r.u(), r.u()
                lines.append(f"{name} offset={offset}")
            continue
        if op not in OPS:
            raise M.Refusal(f"unknown instruction 0x{op:02x}")
        name, imm = OPS[op]
        if imm == "":
            lines.append(name)
        elif imm == "bt":
            b = module.data[r.at]
            if b == 0x40:
                r.at += 1
                lines.append(name)
            elif b in VALTYPES:
                r.at += 1
                lines.append(f"{name} (result {VALTYPES[b]})")
            else:
                t = r.s(33)
                p, res = module.types[t]
                lines.append(f"{name} ({' '.join(p)}) -> ({' '.join(res)})")
        elif imm == "l":
            lines.append(f"{name} {r.u()}")
        elif imm == "table":
            targets = [r.u() for _ in range(r.u())]
            default = r.u()
            lines.append(f"{name} {' '.join(map(str, targets))} {default}")
        elif imm == "x":
            x = r.u()
            if name == "call":
                p, res = module.signature(x)
                lines.append(f"call {names.get(x, f'function {x}')} ({' '.join(p)}) -> ({' '.join(res)})")
            else:
                lines.append(f"{name} {x}")
        elif imm == "xx":
            t = r.u()
            r.u()
            p, res = module.types[t]
            lines.append(f"call_indirect ({' '.join(p)}) -> ({' '.join(res)})")
        elif imm == "types":
            for _ in range(r.u()):
                r.byte()
            lines.append("select")
        elif imm == "m":
            r.u()
            lines.append(f"{name} offset={r.u()}")
        elif imm == "b":
            r.byte()
            lines.append(name)
        elif imm == "i32":
            lines.append(f"{name} {r.s(32)}")
        elif imm == "i64":
            lines.append(f"{name} {r.s(64)}")
        elif imm == "f32":
            lines.append(f"{name} {struct.unpack('<f', r.bytes(4))[0]!r}")
        elif imm == "f64":
            lines.append(f"{name} {struct.unpack('<d', r.bytes(8))[0]!r}")
    return "\n".join(lines) + "\n"


def function_names(module, routines):
    """Function index -> routine name: the definitions follow the IR's
    routines in order, after the imports; bodyless routines are the
    imports, in the same order."""
    names = {}
    defined = [n for n, r in routines.items() if not re.search(r" blocks 0\b", r.body.partition("\n")[0])]
    imported = [n for n, r in routines.items() if re.search(r" blocks 0\b", r.body.partition("\n")[0])]
    for i, n in enumerate(imported[:len(module.imports)]):
        names[i] = n
    for i, n in enumerate(defined):
        names[len(module.imports) + i] = n
    return names


# ---------------------------------------------------------------------------
# The target interface the machine driver expects

ABI = M.ABI(
    registers=(),
    args=tuple(f"a{i}" for i in range(32)),
    results=("r0",),
    caller_saved=("r0", "r1"),
    sp="g0",
    noreturn=frozenset(),
    status="r0",
    word=4,
)


class Target:
    ABI = ABI

    def __init__(self, target):
        self.target = target
        self.module = None

    def locations(self, params, word, call=False):
        return [("reg", f"a{i}" if call else f"l{i}") for i, _ in enumerate(params)]

    def read_argument(self, machine, st, loc):
        return st.regs.get(loc[1], M.SEC)

    def entry(self, params, locations, values, word):
        # Global 0 is the shadow stack pointer; the others (its limit,
        # thread storage, the heap) hold public addresses.
        regs = {f"g{i}": M.PUB for i in range(len(self.module.globals))}
        regs["g0"] = M.pointer("stack", 0)
        for loc, v in zip(locations, values):
            regs[loc[1]] = v
        return regs, {}

    def result_registers(self, result, word):
        return ("r0",)

    def after_call(self, machine, st):
        pass

    def variable_latency(self, level):
        return frozenset()

    def symbols(self, code, routines):
        self.module = Module(code)
        self.names = function_names(self.module, routines)
        self.module.data_ranges += initialized(self.module, self.names)
        return {name: name for name in self.names.values()}

    def function(self, code, symbols, name):
        index = next((i for i, n in self.names.items() if n == name), None)
        if index is None or index < len(self.module.imports):
            raise M.Refusal(f"{self.target}: no function for {name}")
        return disassemble(self.module, index, self.names)

    def disclosure(self, routine, fold, symbols):
        if __package__:
            from .machine_disclose import Disclosure
        else:
            from machine_disclose import Disclosure
        return Disclosure(routine, fold, symbols)

    def decode(self, body, symbols):
        return translate(body, self.module.data_ranges)


def for_target(target):
    return Target(target)


def initialized(module, names):
    """Where an initializer copies a passive data segment, the shared-memory
    browser module's form of static data: `i32.const D; i32.const S;
    i32.const N; memory.init K` with every operand a constant."""
    out = []
    if not module.passive:
        return out
    for index in range(len(module.imports), len(module.imports) + len(module.bodies)):
        lines = disassemble(module, index, names).splitlines()
        for i, line in enumerate(lines):
            m = re.fullmatch(r"memory\.init (\d+)", line)
            if not m or i < 3 or int(m[1]) >= len(module.passive):
                continue
            ops = [re.fullmatch(r"i32\.const (-?\d+)", x) for x in lines[i - 3:i]]
            if all(ops):
                d, src, n = (int(x[1]) for x in ops)
                if 0 <= src and src + n <= module.passive[int(m[1])]:
                    out.append((d, d + n))
    return out


# ---------------------------------------------------------------------------
# Structured code to labelled transfers

WIDTH = {"load": 4, "load8": 1, "load16": 2, "load32": 4, "store": 4, "store8": 1,
         "store16": 2, "store32": 4}
COMPARE = {"eq": "eq", "ne": "ne", "lt_s": "slt", "lt_u": "ult", "gt_s": "sgt", "gt_u": "ugt",
           "le_s": "sle", "le_u": "ule", "ge_s": "sge", "ge_u": "uge"}
ALU = {"add": "add", "sub": "sub", "mul": "mullo", "and": "and", "or": "or", "xor": "xor",
       "shl": "shl", "shr_u": "shr", "shr_s": "sar", "rotl": "rol", "rotr": "ror"}


def arity(text):
    m = re.search(r"\(([^)]*)\) -> \(([^)]*)\)", text)
    if m:
        return len(m[1].split()), len(m[2].split())
    if "(result" in text:
        return 0, 1
    return 0, 0


NEGATE = {"eq": "ne", "ne": "eq", "ult": "uge", "uge": "ult", "ugt": "ule", "ule": "ugt",
          "slt": "sge", "sge": "slt", "sgt": "sle", "sle": "sgt"}


def test(compared, cond, when, target):
    """A branch to TARGET when the truth value COND is WHEN, on the
    comparison that made it if the instruction before was one."""
    if compared is not None:
        a, b, c, bits = compared
        return M.Op("branch_regs", srcs=(a, b), cond=c if when else NEGATE[c], target=target, width=bits)
    return M.Op("branch_regs", srcs=(cond,), cond="ne" if when else "eq", target=target, width=32)


def translate(body, data_ranges):
    lines = body.splitlines()
    head = lines[0]
    params, results = arity(head)
    out = []
    serial = [0]

    def label(kind):
        serial[0] += 1
        return f".w{kind}{serial[0]}"

    def emit(text, ops, label_=None):
        out.append(M.Instruction(text, ops, label=label_))

    nlocals = params
    pre = []
    for line in lines[1:]:
        m = re.fullmatch(r"local (\d+) (\w+)", line)
        if not m:
            break
        for i in range(int(m[1])):
            pre.append(M.Op("mov", dst=f"l{nlocals + i}", srcs=(0,)))
        nlocals += int(m[1])
    emit("<locals>", pre)
    depth = 0
    # (kind, branch label, end label, height, params, results, else label)
    ctrl = [("func", ".wreturn", ".wreturn", 0, 0, results, None)]
    dead = 0
    # The comparison the instruction before made: (left, right, condition).
    # A branch on it tests the comparison itself, so a check whose ranges
    # decide it is never a branch on a secret.
    compared = None
    # Slots that still hold a local or a constant pushed unchanged: a
    # comparison of them names the local, so a check's range reaches it.
    held = {}

    def below(keep, d):
        return {k: v for k, v in keep.items() if int(k[1:]) < d}

    def slot(i):
        return f"s{i}"

    def moves(dst_height, n, src_top):
        return [M.Op("mov", dst=slot(dst_height + i), srcs=(slot(src_top - n + i),))
                for i in range(n) if dst_height + i != src_top - n + i]

    def branch_target(n):
        kind, branch, end, height, p, r, _ = ctrl[-1 - n]
        if kind == "loop":
            return branch, height, p
        if kind == "func":
            return ".wreturn", 0, results
        return end, height, r

    # The backend's dispatch loops: `loop; block...; local.get K; br_table`.
    # A branch back to one with K just set to a constant goes straight to
    # that state's block, so the paths of different states do not merge at
    # the dispatch and a loop's bound stays with the state that tests it.
    dispatch = {}               # loop label -> (local, [target per state])
    opened = None               # (loop label, names since its start)
    truth = {}                  # local -> comparison whose truth value it holds
    known = {}                  # local -> the constant it was last set to
    state = None                # (local, constant) the instruction before set
    skip_lines = 0
    body_lines = lines[1:]

    def threaded(n, local, value):
        kind, branch, *_ = ctrl[-1 - n]
        d = dispatch.get(branch) if kind == "loop" else None
        if d is None or d[0] != local:
            return None
        return d[1][value] if 0 <= value < len(d[1]) - 1 else d[1][-1]

    for idx, line in enumerate(body_lines):
        if skip_lines:
            skip_lines -= 1
            continue
        if line.startswith("local "):
            continue
        parts = line.split()
        name = parts[0]
        last, compared = compared, None
        keep, held = held, {}
        last_state, state = state, None
        if name in ("block", "loop", "if", "else", "end", "br", "br_if", "br_table", "call"):
            truth = {}          # another path may reach what follows
            known = {}
        if opened is not None:
            if name in ("block", "local.get", "br_table"):
                opened[1].append(name)
            else:
                opened = None
        if dead:
            if name in ("block", "loop", "if"):
                dead += 1
                continue
            if name == "else" and dead == 1:
                dead = 0
            elif name == "end":
                dead -= 1
                if dead:
                    continue
            else:
                continue
        ops = []
        if name in ("block", "loop", "if"):
            p, r = arity(line)
            if name == "if":
                depth -= 1
                cond = slot(depth)
            height = depth - p
            end = label("end")
            if name == "loop":
                start = label("loop")
                emit(line, [], start)
                emit(line, [])
                ctrl.append(("loop", start, end, height, p, r, None))
                opened = (start, []) if p == 0 else None
            elif name == "block":
                emit(line, [])
                ctrl.append(("block", end, end, height, p, r, None))
            else:
                other = label("else")
                emit(line, [test(last, cond, False, other)])
                ctrl.append(("if", end, end, height, p, r, other))
            continue
        if name == "else":
            kind, branch, end, height, p, r, other = ctrl[-1]
            emit(line, moves(height, r, depth) + [M.Op("jump", target=end)])
            emit(other, [], other)
            ctrl[-1] = (kind, branch, end, height, p, r, None)
            depth = height + p
            dead = 0
            continue
        if name == "end":
            kind, branch, end, height, p, r, other = ctrl.pop()
            if dead == 0 and kind != "func":
                emit(line, moves(height, r, depth))
            if other:
                emit(other, [], other)
            if kind == "func":
                if dead == 0:
                    emit(line, [M.Op("mov", dst="r0", srcs=(slot(depth - 1),))] if r else [])
                emit(".wreturn", [M.Op("ret")], ".wreturn")
                break
            emit(end, [], end)
            depth = height + r
            dead = 0
            continue
        if name == "br" and last_state is not None:
            to = threaded(int(parts[1]), *last_state)
            if to is not None:
                emit(line, [M.Op("jump", target=to)])
                dead = 1
                continue
        if name == "br":
            target, height, n = branch_target(int(parts[1]))
            if target == ".wreturn" and n:
                ops.append(M.Op("mov", dst="r0", srcs=(slot(depth - 1),)))
            else:
                ops += moves(height, n, depth)
            ops.append(M.Op("jump", target=target))
            emit(line, ops)
            dead = 1
            continue
        if name == "br_if":
            depth -= 1
            cond = slot(depth)
            target, height, n = branch_target(int(parts[1]))
            fix = (moves(height, n, depth) if target != ".wreturn"
                   else ([M.Op("mov", dst="r0", srcs=(slot(depth - 1),))] if n else []))
            if not fix:
                emit(line, [test(last, cond, True, target)])
            else:
                skip = label("skip")
                emit(line, [test(last, cond, False, skip)])
                emit(line, fix + [M.Op("jump", target=target)])
                emit(skip, [], skip)
            continue
        if name == "br_table":
            depth -= 1
            index = slot(depth)
            labels = [int(x) for x in parts[1:]]
            if (opened is not None and opened[1][-2:] == ["local.get", "br_table"]
                    and set(opened[1][:-2]) == {"block"} and keep.get(index, "")[:1] == "l"
                    and all(branch_target(n)[2] == 0 for n in labels)):
                dispatch[opened[0]] = (keep[index], [branch_target(n)[0] for n in labels])
            opened = None
            for k, n in enumerate(labels[:-1]):
                target, height, count = branch_target(n)
                fix = moves(height, count, depth) if target != ".wreturn" else []
                if fix:
                    skip = label("skip")
                    emit(line, [M.Op("branch_regs", srcs=(index, k), cond="ne", target=skip, width=32)])
                    emit(line, fix + [M.Op("jump", target=target)])
                    emit(skip, [], skip)
                else:
                    emit(line, [M.Op("branch_regs", srcs=(index, k), cond="eq", target=target, width=32)])
            target, height, count = branch_target(labels[-1])
            fix = moves(height, count, depth) if target != ".wreturn" else []
            emit(line, fix + [M.Op("jump", target=target)])
            dead = 1
            continue
        if name == "return":
            if results:
                ops.append(M.Op("mov", dst="r0", srcs=(slot(depth - 1),)))
            ops.append(M.Op("jump", target=".wreturn"))
            emit(line, ops)
            dead = 1
            continue
        if name == "unreachable":
            emit(line, [M.Op("trap")])
            dead = 1
            continue
        if name == "nop":
            continue
        if name == "call":
            n, r = arity(line)
            target = parts[1]
            for i in range(n):
                ops.append(M.Op("mov", dst=f"a{i}", srcs=(slot(depth - n + i),)))
            ops.append(M.Op("call", target=target))
            depth -= n
            for i in range(r):
                ops.append(M.Op("mov", dst=slot(depth + i), srcs=(f"r{i}",)))
            depth += r
            emit(line, ops)
            continue
        if name == "call_indirect":
            emit(line, [M.Op("icall")])
            continue
        if name == "drop":
            depth -= 1
            continue
        if name == "select":
            # The engine may compile it to a branch: a secret condition is
            # refused like a branch's.
            c, b, a = slot(depth - 1), slot(depth - 2), slot(depth - 3)
            after = body_lines[idx + 1:idx + 3]
            sm = re.fullmatch(r"local\.set (\d+)", after[0]) if len(after) == 2 else None
            bm = re.fullmatch(r"br (\d+)", after[1]) if sm else None
            cond = truth.get(keep.get(c))
            if last is not None and keep.get(c) is None:
                cond = last         # the comparison just made
            # A condition that tests a value against zero may be a wrapper's
            # one disclosed status, as a branch on it may.
            zero = cond is not None and cond[2] in ("eq", "ne") and 0 in cond[:2]
            check = M.Op("condcheck", srcs=(c,), detail="secret select condition",
                         extra={"zero": True} if zero else {})
            if (bm and isinstance(keep.get(a), int) and isinstance(keep.get(b), int)
                    and threaded(int(bm[1]), f"l{sm[1]}", keep[a]) is not None):
                # Choosing the next state: a branch on the comparison that
                # made the condition, or on the condition, each way straight
                # to its state.
                local, n = f"l{sm[1]}", int(bm[1])
                yes, no = label("then"), label("else")
                emit(line, [check, test(cond, c, True, yes)])
                emit(line, [M.Op("mov", dst=local, srcs=(keep[b],)),
                            M.Op("jump", target=threaded(n, local, keep[b]))])
                emit(yes, [], yes)
                emit(line, [M.Op("mov", dst=local, srcs=(keep[a],)),
                            M.Op("jump", target=threaded(n, local, keep[a]))])
                depth -= 3
                skip_lines = 2
                dead = 1
                continue
            ops.append(check)
            ops.append(M.Op("alu", dst=a, srcs=(a, b, c), detail="choose"))
            depth -= 2
            emit(line, ops)
            continue
        if name in ("local.get", "global.get"):
            src = ("l" if name[0] == "l" else "g") + parts[1]
            emit(line, [M.Op("mov", dst=slot(depth), srcs=(src,))])
            held = below(keep, depth)
            held[slot(depth)] = src
            depth += 1
            continue
        if name in ("local.set", "local.tee", "global.set"):
            dst = ("l" if name[0] == "l" else "g") + parts[1]
            emit(line, [M.Op("mov", dst=dst, srcs=(slot(depth - 1),))])
            held = {k: v for k, v in below(keep, depth - 1).items() if v != dst}
            truth = {k: c for k, c in truth.items() if k != dst and dst not in c[:2]}
            if name == "local.set" and last is not None and dst[0] == "l":
                truth[dst] = last
            if name == "local.set" and isinstance(keep.get(slot(depth - 1)), int):
                state = (dst, keep[slot(depth - 1)])
            if isinstance(keep.get(slot(depth - 1)), int):
                known[dst] = keep[slot(depth - 1)]
            else:
                known.pop(dst, None)
            if name != "local.tee":
                depth -= 1
            else:
                held[slot(depth - 1)] = dst
            continue
        if name in ("i32.const", "i64.const"):
            k = int(parts[1])
            if name == "i32.const" and any(lo <= k < hi for lo, hi in data_ranges):
                # An address in the module's static data: read-only and public.
                ops.append(M.Op("lea", dst=slot(depth), addr=M.Addr(symbol="data", disp=k)))
            else:
                k &= 2 ** (32 if name[1] == "3" else 64) - 1
                ops.append(M.Op("mov", dst=slot(depth), srcs=(k,)))
                held = below(keep, depth)
                held[slot(depth)] = k
            depth += 1
            emit(line, ops)
            continue
        if name in ("f32.const", "f64.const"):
            emit(line, [M.Op("set", dst=slot(depth), extra={"value": M.PUB})])
            depth += 1
            continue
        m = re.fullmatch(r"(i32|i64|f32|f64)\.(?:atomic\.)?(load|store)(8|16|32)?(?:_([su]))?", name)
        if m:
            offset = int(parts[1].split("=")[1]) if len(parts) > 1 else 0
            width = int(m[3]) // 8 if m[3] else (4 if m[1] in ("i32", "f32") else 8)
            if m[2] == "load":
                a = slot(depth - 1)
                ops.append(M.Op("load", dst=a, addr=M.Addr(base=a, disp=offset), width=width,
                                extra={"bits": 8 * width} if m[4] != "s" and width < 8 else {}))
            else:
                v, a = slot(depth - 1), slot(depth - 2)
                ops.append(M.Op("store", addr=M.Addr(base=a, disp=offset), srcs=(v,), width=width))
                depth -= 2
            emit(line, ops)
            continue
        if name in ("memory.copy", "memory.fill"):
            count, src, dst = slot(depth - 1), slot(depth - 2), slot(depth - 3)
            if name == "memory.copy":
                ops.append(M.Op("copy", srcs=(dst, src, count), width=1))
            else:
                ops.append(M.Op("copy", srcs=(dst, dst, count), width=1, extra={"fill": src}))
            depth -= 3
            emit(line, ops)
            continue
        if name in ("memory.size", "memory.grow", "atomic.fence") or name.startswith(("memory.atomic", "data.drop", "memory.init")):
            if name == "memory.size":
                ops.append(M.Op("set", dst=slot(depth), extra={"value": M.PUB}))
                depth += 1
            elif name == "memory.grow":
                ops.append(M.Op("set", dst=slot(depth - 1), extra={"value": M.PUB}))
            elif name.startswith("memory.atomic"):
                raise M.Refusal(f"atomic wait or notify {line}")
            emit(line, ops)
            continue
        m = re.fullmatch(r"(i32|i64)\.(\w+)", name)
        if m:
            bits = 32 if m[1] == "i32" else 64
            op = m[2]
            if op in ("eqz",):
                a = slot(depth - 1)
                if last is None:
                    truth = {k: c for k, c in truth.items() if "%c0" not in c[:2]}
                    ops.append(M.Op("mov", dst="%c0", srcs=(a,)))
                ops.append(M.Op("alu", dst=a, srcs=(a,), detail="bool"))
                compared = (keep.get(a, "%c0"), 0, "eq", bits)
                if last is not None:
                    # Not of a comparison's truth value: the opposite comparison.
                    compared = (*last[:2], NEGATE[last[2]], last[3])
            elif op in COMPARE:
                a, b = slot(depth - 2), slot(depth - 1)
                ops.append(M.Op("mov", dst="%c0", srcs=(a,)))
                ops.append(M.Op("mov", dst="%c1", srcs=(b,)))
                ops.append(M.Op("alu", dst=a, srcs=(a, b), detail="bool"))
                left, right = keep.get(a, "%c0"), keep.get(b, "%c1")
                compared = (known.get(left, left), known.get(right, right), COMPARE[op], bits)
                truth = {k: c for k, c in truth.items() if not {"%c0", "%c1"} & set(c[:2])}
                depth -= 1
            elif op in ALU:
                a, b = slot(depth - 2), slot(depth - 1)
                if op == "mul":
                    ops.append(M.Op("mulcheck", srcs=(a, b), detail=name))
                ops.append(M.Op("alu", dst=a, srcs=(a, b), detail=ALU[op], extra={"bits": bits}))
                depth -= 1
            elif op in ("div_s", "div_u", "rem_s", "rem_u"):
                a, b = slot(depth - 2), slot(depth - 1)
                ops.append(M.Op("div", dst=a, srcs=(a, b)))
                depth -= 1
            elif op in ("clz", "ctz", "popcnt", "extend8_s", "extend16_s", "extend32_s") \
                    or op.startswith(("trunc", "reinterpret")):
                a = slot(depth - 1)
                ops.append(M.Op("alu", dst=a, srcs=(a,), detail="other", extra={"bits": bits}))
            elif op == "wrap_i64":
                a = slot(depth - 1)
                ops.append(M.Op("alu", dst=a, srcs=(a,), detail="zext", extra={"bits": 32}))
            elif op == "extend_i32_u":
                pass
            elif op == "extend_i32_s":
                a = slot(depth - 1)
                ops.append(M.Op("alu", dst=a, srcs=(a,), detail="sext32"))
            else:
                raise M.Refusal(f"unknown instruction {line}")
            emit(line, ops)
            continue
        m = re.fullmatch(r"(f32|f64)\.(\w+)", name)
        if m:
            op = m[2]
            if op in ("abs", "neg", "ceil", "floor", "trunc", "nearest", "sqrt") \
                    or op.startswith(("convert", "demote", "promote", "reinterpret")):
                a = slot(depth - 1)
                ops.append(M.Op("alu", dst=a, srcs=(a,), detail="other"))
            else:
                a, b = slot(depth - 2), slot(depth - 1)
                ops.append(M.Op("alu", dst=a, srcs=(a, b), detail="other"))
                depth -= 1
            emit(line, ops)
            continue
        raise M.Refusal(f"unknown instruction {line}")
    return out
