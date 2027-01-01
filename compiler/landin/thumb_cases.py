"""Feed only sources to the Thumb selector. Keep the Ada trace for diagnosis."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
from pathlib import Path

import allocation_cases
import cortex_cases
import cortex_reference
import lowering_cases
import rv_cases
import static_cases

LONG = """public edge: (a: bool) -> (r: u32) =
    if a then
""" + (f'        assembler.block("{rv_cases.NOPS}")\n' * 3) + """    end if
    r = 1
end edge
"""
POOLS = ("public f: (x: u32) -> (v: u32) =\n    v = x\n"
         + "".join(f"    v = v +% {12345678 + i}\n" for i in range(44))
         + "end f\n")
STORAGE = """mut n: u32 = 0
public f: () -> (v: u32) = v = n end f
public callback: () -> (v: u32) = f
public first: u32 = 4098
public table: [8]u16 = [of 42]
mut zeroes: [12]u8 = zeroed
"""
RANGE = """public increment: (a: u32) -> (v: u32) = a + 1 end increment
public diff: (a: i32, b: i32) -> (v: i32) = a - b end diff
public check: (a: u32, b: u32) -> (r: bool) = a < b end check
"""
LOGICAL = """public f: (a: u32, b: u32) -> (v: u32) = (a & b) | (a ^ b) end f
public wide: (a: u64, b: u64) -> (v: u64) = a +% b end wide
"""
CALLS = """public extern(c) other: (x: u32) -> (v: u32)
public f: (x: u32) -> (v: u32) = other(x) end f
public g: (p: (x: u32) -> (v: u32), x: u32) -> (v: u32) = p(x) end g
"""
INTEGER = """public x: (a: f64) -> (v: i32) = i32(a) end x
public y: (a: u32) -> (v: f32) = f32(a) end y
"""
ASM = """public f: (seed: u32) -> (v: u32) =
    v = assembler.block("mov {r}, {s}", in s: u32 at r1 = seed, out r: u32 at r2)
end f
"""
SELF_MOVE = ASM.replace("mov {r}, {s}", "mov {r}, {r}")
MOVE_PAIRS = ASM.replace("mov {r}, {s}",
                         r"mov {r}, {s}\nmov {r}, {s}\nmov {r}, {r}\nmov {s}, {r}")
NAKED_MOVES = cortex_cases.NAKED.replace("bx lr", r"\tmov r1, r1\n\tmov ip, r1\n\tmov ip, r1\nbx lr")
VFP = """public f: (seed: f64) -> (v: f64) =
    v = assembler.block("vneg.f64 {r}, {s}", in s: f64 at d1 = seed, out r: f64 at d2)
end f
"""
SHORT = """public f: (a: bool) -> (r: u32) =
    if a then r = 12 else r = 21 end if
end f
"""
SOFT = """public product: (a: f32, b: f32) -> (v: f32) = a * b end product
public sub: (a: f64, b: f64) -> (v: f64) = a - b end sub
public diff: (a: f32, b: f32) -> (v: f32) = a - b end diff
"""


PRODUCT = """public f: (a: u64, b: u64) -> (v: u64) = a * b end f
public g: (a: i64, b: i64) -> (v: i64) = a * b end g
"""
SMALL = """public f: (a: u8, b: u8) -> (v: u8) = a + b end f
public g: (a: i16, b: i16) -> (v: i16) = a - b end g
"""
COMPARE = """public f: (a: i64, b: i64) -> (v: bool) = a < b end f
public g: (a: u64, b: u64) -> (v: bool) = a == b end g
"""
NARROW = """public f: (a: i64) -> (v: u8) = u8(a) end f
public g: (a: u32) -> (v: i32) = i32(a) end g
"""
FLOAT_COMPARE = """public f: (a: f64, b: f64) -> (v: bool) = a < b end f
public g: (a: f32, b: f32) -> (v: bool) = a <> b end g
"""
FLOAT_MATH = """public f: (a: f64, b: f64) -> (v: f64) = a * b end f
public g: (a: f32, b: f32) -> (v: f32) = a / b end g
"""
HARD = """public root: (a: f64) -> (v: f64) = compiler.square_root(a) end root
public mac: (a: f32, b: f32, c: f32) -> (v: f32) =
    compiler.fused_multiply_add(a, b, c)
end mac
"""
COLLISION = """link(symbol: "landin.dmul") public product: (a: f64, b: f64) -> (v: f64) =
    a * b
end product
"""


ORDERED = """public f: (inout a: u32) -> (v: u32) =
    compiler.atomic_store(addr a, 5, compiler.release)
    v = compiler.atomic_load(addr a, compiler.acquire)
end f
"""


def cases():
    common = dict(indexed=cortex_cases.INDEXED, mixed=cortex_cases.FLOAT,
                  outgoing=rv_cases.outgoing(), long=LONG, short=SHORT, pools=POOLS, storage=STORAGE, calls=CALLS,
                  checked=RANGE, logical=LOGICAL, arithmetic=rv_cases.ARITH,
                  rotate=rv_cases.ROTATE, rotate64=rv_cases.ROTATE64, unary=rv_cases.UNARY,
                  conversions=rv_cases.CONVERT, integer=INTEGER, widen=cortex_cases.WIDEN,
                  floating=SOFT, assembly=ASM, naked=cortex_cases.NAKED, irq=cortex_cases.IRQ)
    common["float-pressure"] = allocation_cases.pressure("f64", "+")
    common["self-move"] = SELF_MOVE
    common["move-pairs"] = MOVE_PAIRS
    common["naked-moves"] = NAKED_MOVES
    common["orders"] = Path("compiler/tests/fixtures/runtime/atomic-accesses-at-every-ordering/main.ldn").read_text()
    # A firmware budget overrun still permits routine, helper and data emission.
    # An unaddressable frame prevents emission of the entire unit.
    common["over-budget"] = cortex_cases.large(4073) + SOFT + STORAGE
    common["address-limit"] = cortex_cases.large(2**32 - 63) + SOFT + STORAGE
    common.update(record=cortex_cases.AGGREGATE, array=rv_cases.INDEX, boundary=rv_cases.boundary(),
                  pressure=allocation_cases.pressure("u64", "+%"), frame=cortex_cases.large(4072),
                  narrow=NARROW, compare=COMPARE, product=PRODUCT, small=SMALL, collision=COLLISION,
                  float_compare=FLOAT_COMPARE, float_math=FLOAT_MATH,
                  wrapping="public f: (a: u64, b: u64) -> (v: u64) = a *% b end f\n",
                  helper="public quotient: (a: u64, b: u64) -> (v: u64) = a / b end quotient\n")
    common.update((name, source) for name, source, _ in static_cases.cases()
                  if name in ("references", "ref-record", "empty", "inside", "atoms"))
    common.update(wide=rv_cases.WIDE_SLOT, fields=rv_cases.WIDE_FIELDS, ordered=ORDERED)
    common.update((name, src) for cpu, objective, name, src in cortex_cases.cases()
                  if not cpu and not objective and name in
                  ("split", "flatten", "holes", "alias", "packed-fields", "packed-array-snapshot",
                   "packed-construction"))
    storage = {
        "targets-image", "ops-pointer", "ops-slice", "ops-slice-size", "ops-callback",
        "sh-nested", "sh-pointer", "sh-slice", "layout", "nested-layout", "array-layout",
        "variant-local-tag", "variant-module-alias", "variant-module-array-zero",
        "variant-match-selects-tag", "variant-module-case-image-is-distinct",
        "variant-struct-payloads", "nested-variant-parts", "generic-evidence-indirect",
        "any-converts-to-parents",
    }
    common.update((name, src) for name, src, _ in lowering_cases.cases() if name in storage)
    if storage - common.keys():
        raise ValueError(f"missing Thumb cases {storage - common.keys()}")
    for cpu, (_, core) in enumerate(cortex_reference.PROFILES):
        for objective in range(3):
            for name, source in common.items():
                yield cpu, objective, name, source
            if core == "M7-vfp":
                yield cpu, objective, "clobbers", cortex_cases.DECLARED
                yield cpu, objective, "vfp", VFP
                yield cpu, objective, "sqrt-fma", HARD


def object_evidence(output, key, label, assembly, run):
    obj = output / f"{key}.{label}.o"
    run(["arm-eabi-as", "--fatal-warnings", "-o", obj, "-"],
        output / f"{key}.{label}.as", assembly)
    elf = run(["arm-eabi-readelf", "-W", "-r", "-s", "-A", obj],
              output / f"{key}.{label}.elf")
    listing = run(["arm-eabi-objdump", "-drz", obj], output / f"{key}.{label}.dis")
    sites = []
    section = None
    for line in listing.splitlines():
        if line.startswith(b"Disassembly of section "):
            section = line
        elif b"\tudf\t" in line:
            sites.append((section, line.split(b":", 1)[0].strip(), line.split(b"\t")[-1]))
    if b".symtab" not in elf or b"Tag_CPU_arch" not in elf:
        raise ValueError(f"{key}: missing symbol table or ISA attributes")
    return elf, sites, obj.read_bytes()


def coverage(key, cpu, name, assembly, evidence):
    elf, sites, obj = evidence
    level, core = cortex_reference.PROFILES[cpu]
    isa = b".cpu cortex-m0" if not cpu else b".arch " + level.encode()
    if isa not in assembly or (b".fpu fpv5-d16" in assembly) != (core == "M7-vfp"):
        raise ValueError(f"{key}: wrong instruction set")
    if name == "long":
        jump = b"\tbeq .L1_3\n" if cpu else b"\t.word .L1_3 + 1\n"
        if assembly.count(b"\tnop\n") != 2160 or jump not in assembly:
            raise ValueError(f"{key}: missing long transfer across inline assembly")
    if name == "pools" and not cpu and assembly.count(b"\t.balign 4\n") < 2:
        raise ValueError(f"{key}: missing intermediate literal pool")
    if name == "self-move" and b"\tmov r2, r2\n" in assembly:
        raise ValueError(f"{key}: retained a self-move")
    if name == "move-pairs" and (assembly.count(b"\tmov r2, r1\n") != 1
                                 or b"\tmov r2, r2\n" in assembly or b"\tmov r1, r2\n" in assembly):
        raise ValueError(f"{key}: expected one surviving move")
    if name == "naked-moves" and b"\tmov r1, r1\n\tmov ip, r1\n\tmov ip, r1\n" not in assembly:
        raise ValueError(f"{key}: changed verbatim naked assembly")
    if name == "over-budget" and (b"callback" not in elf or (not cpu and b"\nlandin.fmul:\n" not in assembly)):
        raise ValueError(f"{key}: missing data or helper after over-budget frame")
    if name == "orders":
        if core == "M33":
            for op in (b"lda", b"stl", b"ldab", b"stlb", b"ldah", b"stlh"):
                if assembly.count(b"\t" + op + b" ") != 2:
                    raise ValueError(f"{key}: wrong ordered access count for {op}")
        if assembly.count(b"\tdmb sy\n") != (0 if core == "M33" else 15):
            raise ValueError(f"{key}: wrong barrier count")
    if name == "ordered":
        expected = (b"\tlda ", b"\tstl ") if core == "M33" else (b"\tdmb sy",)
        if not all(op in assembly for op in expected):
            raise ValueError(f"{key}: wrong acquire or release operation")
    if name == "packed-fields" and (b"\tubfx " in assembly) != bool(cpu):
        raise ValueError(f"{key}: wrong packed field instruction")
    if name == "float-pressure" and core == "M7-vfp" and "-2-" in key and b"vpush" not in assembly:
        raise ValueError(f"{key}: no VFP register cycle")
    if name == "storage" and not (b"R_ARM_ABS32" in elf and b"callback" in elf
                                  and b".fill 8, 2, 42" in assembly):
        raise ValueError(f"{key}: missing function address or repeated datum")
    if name == "references" and not (b".long data + 8" in assembly and b".short 55357" in assembly
                                     and b"peer_call" in elf and b"R_ARM_ABS32" in elf):
        raise ValueError(f"{key}: missing reference, text or slice relocation")
    if name == "collision" and not cpu and b"bl landin._dmul" not in assembly:
        raise ValueError(f"{key}: helper shadows a user symbol")
    if name == "sqrt-fma" and not (b"vsqrt.f64" in assembly and b"vfma.f32" in assembly):
        raise ValueError(f"{key}: missing VFP operation")
    if name == "any-converts-to-parents" and not (
            b".type Llandin_evidence_" in assembly and b".size Llandin_evidence_" in assembly
            and b"R_ARM_ABS32" in elf):
        raise ValueError(f"{key}: missing evidence table or ancestor address")
    if name == "sh-nested" and (b"\t.balign 4\n.L1_2:" in assembly) != (cpu > 0 and "-2-" in key):
        raise ValueError(f"{key}: wrong loop alignment")
    if name == "checked" and not sites:
        raise ValueError(f"{key}: no arithmetic trap")
    if name == "conversions":
        multiply = (b"vmul.f32" if core == "M7-vfp" else
                    b"bl __aeabi_fmul" if cpu else b"bl landin.fmul")
        if multiply not in assembly:
            raise ValueError(f"{key}: wrong float multiply")
    return Counter(objects=1, traps=len(sites), relocations=elf.count(b"R_ARM_"),
                   object_bytes=len(obj))


def compare(observer, programs, output, host, frame, run):
    def check(task):
        cpu, objective, name, source = task
        _, core = cortex_reference.PROFILES[cpu]
        key = f"thumb-{core}-{objective}-{name}"
        tag = 64195 - cpu * 3 - objective
        request = frame(host(source))
        trace = run([observer], output / f"{key}.trace", tag.to_bytes(2, "big") + request)
        header, separator, assembly = trace.partition(b"\n\n")
        refused = name == "address-limit"
        if not header.startswith(b" 0\n 27\n"):
            raise ValueError(f"{key}: no verified IR")
        if refused:
            if separator or b" 80 1 0" not in header.splitlines():
                raise ValueError(f"{key}: expected an address refusal without assembly")
        elif not assembly:
            raise ValueError(f"{key}: missing assembly")
        if name == "over-budget" and b" 80 1 1 0" not in header.splitlines():
            raise ValueError(f"{key}: expected an addressable over-budget frame")
        # Strip the planner's intermediate frames and observed register writes.
        rows = [line for line in header.splitlines()
                if not line.startswith((b" 84 ", b" 86 ", b" 87 ", b" 90 ", b" 91 "))]
        expected = trace if refused else b"\n".join(rows) + b"\n\n" + assembly
        (output / f"{key}.ada").write_bytes(expected)
        data = (tag - 30).to_bytes(2, "big") + request
        (output / f"{key}.in").write_bytes(data)
        for label, command in programs.items():
            path = output / f"{key}.{label}"
            if run(command, path, data) != expected:
                raise ValueError(f"{path} differs from Ada")
            if name == "storage":
                crowded = (tag - 45).to_bytes(2, "big") + request
                if run(command, output / f"{key}.crowded.{label}", crowded) != expected:
                    raise ValueError(f"{key}: hash order changed {label}")
        if refused:
            return cpu, Counter(refused=1), expected
        actual = (output / f"{key}.x86_64").read_bytes().partition(b"\n\n")[2]
        ada = object_evidence(output, key, "ada", assembly, run)
        landin = object_evidence(output, key, "landin", actual, run)
        for field, a, b in zip(("ELF tables", "trap sites", "object bytes"), ada, landin):
            if a != b:
                raise ValueError(f"{key}: different {field}")
        return cpu, coverage(key, cpu, name, assembly, landin), expected

    digest = hashlib.sha256()
    totals = [Counter() for _ in cortex_reference.PROFILES]
    with ThreadPoolExecutor(max_workers=6) as pool:
        for cpu, counts, expected in pool.map(check, cases()):
            digest.update(expected)
            totals[cpu].update(counts)
    for (_, core), counts in zip(cortex_reference.PROFILES, totals):
        print("Thumb", core, dict(counts), flush=True)
    print("Thumb emission", sum(totals, Counter()), digest.hexdigest(), flush=True)


def driver_requests():
    """Exercise the standalone driver alongside the private selector trace."""
    import driver_cases

    for name, args, data, status in driver_cases.cases():
        if name.startswith('cortex-m0-'):
            yield name, args, data, status

    flags = ['compile', f'--library={driver_cases.ROOT}', '--target=cortex-m0',
             '--emit=asm', 'main.ldn', '-o', 'product']
    # The same frame is legal in an assembly unit and too large for
    # startup on the reference device. Keep it live across the call.
    large = b"""mut seen: u8
read: (data: []u8) -> none = seen = data[0] end read
public reset: () -> none =
    data: [8192]u8 = zeroed
    read(data)
end reset
"""
    yield 'unbound-frame', [*flags, '--optimize=none'], large, 0
    yield 'reserved-frame', [*flags, '--optimize=none', '--firmware-entry=reset'], large, 1
    for name in (
            'array-arguments-cross-calls', 'atom-out-of-its-set-traps',
            'bool-to-integer-conversions', 'c-packed-record-fields',
            'control-expression-function-values', 'generic-scalar-result-origin',
            'core-sort-introsort', 'destructured-locals-are-places',
            'library-shared-compress', 'math-acosh', 'math-representation',
            'multi-result-field-element-store', 'big-integer-bytes', 'vector-masked-edges',
            'r450-optimal-layout-composition', 'r490-generic-atom-storage',
            'shifts-that-rotate', 'variable-shifts-at-every-width',
            'wide-integer-product-traps'):
        yield name, flags, driver_cases.source('runtime/' + name), 0
    for name in ('atom-union-written-in-place', 'fourier-fraction-q15',
                 'library-shared-pixels',
                 'r450-review-backend-large-routine'):
        yield name, [*flags, '--debug=lines'], driver_cases.source('runtime/' + name), 0


def compare_driver(reference, candidate, out):
    from whole_cases import capture

    failures = []
    count = 0
    for name, args, data, expected in driver_requests():
        folder = out / name
        folder.mkdir(parents=True)
        a = capture(folder, 'ada', reference, args, data)
        b = capture(folder, 'landin', candidate, args, data)
        if a['status'] != expected or a != b:
            failures.append(name)
        count += 1
    print(f'{count} Thumb comparisons, {len(failures)} differences')
    if failures:
        raise SystemExit(', '.join(failures))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('reference', type=Path)
    parser.add_argument('candidate', type=Path)
    parser.add_argument('output', type=Path)
    options = parser.parse_args()
    compare_driver(options.reference.resolve(), options.candidate.resolve(), options.output.resolve())
