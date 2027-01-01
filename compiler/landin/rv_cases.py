"""Compare verified IR, transport, frame plans, assembly and RISC-V objects."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib

import aggregate_cases
import allocation_cases
import bit_cases
import lowering_cases
import pipeline
import placement_cases
import rv_reference
import static_cases
import target_abi_cases


def boundary():
    # A pair cannot straddle a7 and the stack. The trailing word must
    # stay on the stack too. An indirect callee consumes no argument.
    types = ["u32"] * 7 + ["u64", "usize", "u64", "u32"]
    params = ", ".join(f"p{i}: {t}" for i, t in enumerate(types))
    args = ", ".join(f"p{i}" for i in range(len(types)))
    return f"""bad: atom
public task: ({params}) -> (value: u64) ! bad =
    fail bad when p0 == 0
    value = p7 +% p9
end task
public relay: (f: ({params}) -> (v: u64) ! bad, {params}) -> (value: u64) ! bad =
    a := try f({args})
    value = a +% try task({args})
end relay
"""


def outgoing():
    params = ", ".join(f"p{i}: u32" for i in range(20))
    args = ", ".join(f"p{i}" for i in range(20))
    return f"""public consume_all: ({params}) -> (value: u32) = value = p19 end consume_all
public caller: ({params}) -> (value: u32) = value = consume_all({args}) end caller
"""


FLOAT_OPS = {"ops-sqrt": 698, "lift-fma-vector": 700}


# Three legal templates span more than a conditional branch's reach
# even when each nop compresses to two bytes.
NOPS = r"\n".join(["nop"] * 720)
LONG = """public edge: (a: u32) -> (r: u32) =
    if a == 0 then
""" + (f'        assembler.block("{NOPS}")\n' * 3) + """    end if
    r = a + 1
end edge
"""
INDEX = """public f: (i: usize) -> (r: u32) =
    a: [4]u32 = [42, 3, 5, 7]
    r = a[i]
end f
"""
ARITH = """public f: (a: u32,b: u32) -> (r: u32) =
    r = ((a << 3) ^ (b >> 1)) +% ((a * b) / 8)
end f
"""

FLOAT_ASM = """public flip: (seed: f64) -> (r: f64) =
    r = assembler.block("fneg.d {r}, {s}", in s: f64 at float = seed, out r: f64 at float)
end flip
"""
FIXED_ASM = """public flip: (seed: f64) -> (r: f64) =
    r = assembler.block("fmv.d fs0, {s}\\nfneg.d {r}, fs0", in s: f64 at f4 = seed, out r: f64 at float, out _ at f8)
end flip
"""
ROTATE = """public f: (a: u32) -> (r: u32) = (a << 7) | (a >> 25) end f
"""
ROTATE64 = """public f: (a: u64) -> (r: u64) = (a << 7) | (a >> 57) end f
"""
WIDE_SLOT = """public f: (a: i128) -> (r: i128) = a end f
"""
WIDE_FIELDS = """pair: type = struct x: u8 w: u128 y: u128 end pair
public f: (p: pair) -> (r: u128) = p.y +% p.w end f
"""
BAD_DATA = """link(symbol: "1a") amount: u16 = 3
public f: () -> (r: u16) = amount end f
"""
UNARY = """public negate: (a: i32) -> (r: i32) = -a end negate
public flip: (a: u64) -> (r: u64) = ~a end flip
public negative: (a: f32) -> (r: f32) = -a end negative
public invert: (a: bool) -> (r: bool) = not a end invert
"""
CONVERT = """public wide: (a: f32) -> (r: f64) = f64(a) end wide
public narrow: (a: f64) -> (r: f32) = f32(a) end narrow
public truth: (a: f64) -> (r: bool) = bool(a) end truth
public product: (a: f32, b: f32) -> (r: f32) = a * b end product
public difference: (a: f64, b: f64) -> (r: f64) = a - b end difference
public rounded: (a: i64) -> (r: f32) = f32(a) end rounded
"""
PREPARE = """mut stack: [2048]u8 = zeroed
entry: (argument: usize) -> noreturn =
    _ = argument
    compiler.unreachable()
end entry
public prepare: () -> (resume: usize) =
    resume = compiler.stack_prepare(stack[0..<2048], entry, 0)
end prepare
"""


def asm_symbol(symbol, operand=""):
    return f"""public f: (a: u32) -> (r: u32) =
    assembler.block("la t0, {symbol}"{operand})
    r = a
end f
"""


def cases():
    static = {n: s for n, s, _ in static_cases.cases()}
    sources = dict(placement_cases.cases())
    aggregates = dict(aggregate_cases.probes())
    extra = {name: src for name, src, _ in lowering_cases.cases()}
    views = dict(bit_cases.views())
    for i in range(len(rv_reference.LEVELS)):
        for profile in range(3):
            yield i, profile, "rotate", ROTATE
            yield i, profile, "rotate64", ROTATE64
            yield i, profile, "wide-slot", WIDE_SLOT
            yield i, profile, "targets-atomic", extra["targets-atomic"]
            yield i, profile, "long", LONG
            yield i, profile, "index", INDEX
            yield i, profile, "arith", ARITH
            yield i, profile, "references", static["references"]
            yield i, profile, "boundary", boundary()
            yield i, profile, "alias", aggregates["indirect-overlap"]
            yield i, profile, "pressure", allocation_cases.pressure("u64", "+%")
            yield i, profile, "large", large(8193)
            yield i, profile, "helper", """public quotient: (a: u64, b: u64) -> (r: u64) =
    r = a / b
end quotient
"""
            yield i, profile, "assembly", """public clobber: (seed: u32) -> (r: u32) =
    r = assembler.block("mv x27, {s}\\naddi {r}, x27, 1",
        in s: u32 at general = seed, out r: u32 at general, out _ at x27)
end clobber
"""
        yield i, 0, "asm-symbol", asm_symbol("f1")
        # On RV32 even a saved floating register alias can be a symbol.
        # A fixed operand still needs a real register of the target.
        yield i, 0, "asm-saved", asm_symbol("fs0")
        yield i, 0, "asm-fixed", asm_symbol("f1", ", out _ at f8")
        yield i, 1, "bad-data", BAD_DATA
        yield i, 0, "outgoing", outgoing()
        yield i, 1, "view-f32", views["view-f32"]
        yield i, 1, "float-asm", FLOAT_ASM
        if i < 6:
            yield i, 1, "fixed-asm", FIXED_ASM
        for name in FLOAT_OPS:
            yield i, 2, name, extra[name]
        fixed = 44 if i >= 6 else 80
        for size in (4080 - fixed, 4081 - fixed, 2**31 - 16 - fixed, 2**31 - 15 - fixed):
            yield i, 0, f"frame-{size}", large(size)
        if i not in (0, 6):
            continue
        for name in ("r640-packed-static", "r640-packed-evidence", "r490-generic-atom-arrays",
                     "recursive-module-images-are-laid-out-and-distinct",
                     "variant-module-case-image-is-distinct", "generic-evidence-indirect",
                     "any-converts-to-parents"):
            yield i, 1, name, static[name]
        for name in ("ops-switch", "ops-register", "lift-wide"):
            yield i, 1, name, extra[name]
        for profile in range(3):
            yield i, profile, "wide-fields", WIDE_FIELDS
            yield i, profile, "unary", UNARY
            yield i, profile, "convert", CONVERT
            yield i, profile, "prepare", PREPARE
            for name in ("copy", "forward", "across-try", "loop-slice", "loop-field",
                         "home", "across-call", "nested", "arguments"):
                yield i, profile, name, sources[name]
            for name in ("private", "quoted", "ref-record", "pointer-run", "inside", "atoms", "empty"):
                yield i, profile, name, static[name]
            for name in ("bound-16", "bound-17", "zero", "result", "array", "slice-barrier", "direct-apart"):
                yield i, profile, name, aggregates[name]
            yield i, profile, "float", allocation_cases.pressure("f64", "+")
            yield i, profile, "c-copy", next(s for n, s, _ in target_abi_cases.cases(
                "rv32" if i else "linux-rv64") if n == "flatten")
            yield i, profile, "gap", GAP
            for name in ("packed-fields", "packed-array-snapshot"):
                yield i, profile, name, extra[name]


def large(size):
    return f"public edge: () -> none =\n    mut bytes: [{size}]u8\nend edge\n"


def object_evidence(output, key, label, arch, abi, assembly, run):
    obj = output / f"{key}.{label}.o"
    run(["riscv64-linux-gnu-as", "-march=" + arch, "-mabi=" + abi,
         "--fatal-warnings", "-o", obj, "-"], output / f"{key}.{label}.as", assembly)
    elf = run(["riscv64-linux-gnu-readelf", "-W", "-r", "-s", "-A", obj],
              output / f"{key}.{label}.elf")
    listing = run(["riscv64-linux-gnu-objdump", "-drz", obj],
                  output / f"{key}.{label}.dis")
    sites = []
    section = None
    for line in listing.splitlines():
        if line.startswith(b"Disassembly of section "):
            section = line
        elif line.endswith(b"\tunimp"):
            sites.append((section, line.split(b":", 1)[0].strip()))
    if b".symtab" not in elf or b"Tag_RISCV_arch" not in elf or not sites:
        raise ValueError(f"{key}: missing symbol table, ISA attributes or trap sites")
    return elf, sites, obj.read_bytes()


def compare_objects(output, key, cpu, name, expected, actual, run):
    pairs = cpu >= 6
    level = rv_reference.LEVELS[cpu]
    arch = level + ("_zicsr_zifencei" if pairs else "")
    abi = "ilp32" if pairs else "lp64d"
    if not expected.startswith(f'\t.attribute arch, "{arch}"\n'.encode()):
        raise ValueError(f"{key}: wrong architecture")
    if name == "long" and not (expected.count(b"\tnop\n") == 2160
                               and b"\tlla x26, .L1_3\n\tjr x26\n" in expected):
        raise ValueError(f"{key}: missing long transfer across inline assembly")
    if name == "targets-atomic" and b"lr.w.aq " not in expected:
        raise ValueError(f"{key}: missing atomic reservation")
    if name == "index":
        op = {1: b"sh2add", 2: b"th.addsl", 3: b"sh2add"}.get(cpu, b"slli")
        if b"\t" + op + b" " not in expected:
            raise ValueError(f"{key}: wrong scaled address instruction")
    if name == "references":
        directive = b".long" if pairs else b".quad"
        if directive + b" data + 8" not in expected or b".short 55357" not in expected:
            raise ValueError(f"{key}: missing slice relocation or wide literal")
    ada = object_evidence(output, key, "ada", arch, abi, expected, run)
    landin = object_evidence(output, key, "landin", arch, abi, actual, run)
    for field, a, b in zip(("ELF tables", "trap sites", "object bytes"), ada, landin):
        if a != b:
            raise ValueError(f"{key}: different {field}")
    elf, sites, obj = landin
    if name == "references" and not (b"R_RISCV_" in elf and b"data + 8" in elf):
        raise ValueError(f"{key}: missing object relocation")
    if name in ("asm-symbol", "asm-saved"):
        symbol = b"f1" if name == "asm-symbol" else b"fs0"
        if not any(b"R_RISCV_" in row and symbol in row.split() for row in elf.splitlines()):
            raise ValueError(f"{key}: missing relocation for assembly symbol")
    return Counter(objects=1, traps=len(sites), relocations=elf.count(b"R_RISCV_"),
                   object_bytes=len(obj))


def coverage(key, cpu, profile, name, rows):
    pairs = cpu >= 6
    if (pairs and name == "asm-fixed") or (not pairs and name == "asm-saved"):
        if rows[:1] != [[1]] or [r[0] for r in rows[1:]] != [330]:
            raise ValueError(f"{key}: wrong assembly register diagnostic")
        return
    if pairs and name == "float-asm":
        if len(rows) != 3 or rows[0] != [2] or [r[0] for r in rows[1:]] != [304, 304]:
            raise ValueError(f"{key}: wrong RV32 assembly operand diagnostics")
        return
    if cpu == 6 and name == "targets-atomic":
        if len(rows) != 2 or rows[0] != [1] or rows[1][0] != 344:
            raise ValueError(f"{key}: RV32IMC must refuse compare-exchange")
        return
    if name == "bad-data" or (pairs and name in ("private", "quoted")):
        count = 2 if name == "quoted" else 1
        if rows[:1] != [[count]] or [r[0] for r in rows[1:]] != [347] * count:
            raise ValueError(f"{key}: wrong data symbol diagnostic")
        return
    if pairs and name in FLOAT_OPS:
        if len(rows) != 2 or rows[0] != [1] or rows[1][0] != FLOAT_OPS[name]:
            raise ValueError(f"{key}: wrong RV32 floating-point diagnostic")
        return
    if rows[:2] != [[0], [27]] or not any(r[0] == 80 for r in rows):
        raise ValueError(f"{key}: no verified routine")
    if name == "wide-slot":
        offsets = [r[-1] for r in rows if r[0] == 86 and r[-2]]
        if offsets[-2:] != [24, 40]:
            raise ValueError(f"{key}: wrong i128 slot alignment")
    if name == "outgoing" and not any(r[0] == 84 and r[7] == 96 and r[12] for r in rows):
        raise ValueError(f"{key}: missing outgoing stack check")
    if name.startswith("frame-"):
        size = int(name.split("-")[1])
        used = size + (44 if pairs else 80)
        expect = [80, 1, 0] if used > 2**31 - 16 else [80, 1, 1, int(used <= 4080)]
        if [r for r in rows if r[0] == 80] != [expect]:
            raise ValueError(f"{key}: wrong frame limit")
    if name == "boundary":
        bank = 7 if pairs else 8
        entry = [r for r in rows if r[0] == 83][:11]
        locations = [(i + 1, 0) for i in range(bank)] + [(0, i * 8) for i in range(11 - bank)]
        if [(r[2], r[3]) for r in entry] != locations or bool(entry[7][4]) != pairs:
            raise ValueError(f"{key}: wrong argument bank boundary")
        if not any(r[0] == 88 and len(r) == 4 and r[2] == 31 and r[3] for r in rows):
            raise ValueError(f"{key}: missing failure return")
    if name == "assembly" and not any(r[:2] == [85, 27] for r in rows):
        raise ValueError(f"{key}: missing declared save")
    if name == "fixed-asm" and not any(r[:2] == [85, 40] for r in rows):
        raise ValueError(f"{key}: missing f8 save")
    if name == "helper" and profile:
        if not any(r[0] == 84 and r[6] <= 64 and r[11] == pairs for r in rows):
            raise ValueError(f"{key}: wrong small leaf check")


def compare(reference, programs, output, host, frame, run):
    observer = rv_reference.build(output / "rv-observer", reference)

    def check(task):
        cpu, profile, name, source = task
        key = f"rv-{rv_reference.LEVELS[cpu]}-{profile}-{name}"
        tag = 64297 - cpu * 3 - profile
        data = tag.to_bytes(2, "big") + frame(host(source))
        (output / f"{key}.in").write_bytes(data)
        expected = run([observer], output / f"{key}.ada", data)
        trace, _, assembly = expected.partition(b"\n\n")
        rows = pipeline.records(trace)
        coverage(key, cpu, profile, name, rows)
        for label, command in programs.items():
            path = output / f"{key}.{label}"
            actual = run(command, path, data)
            if actual != expected:
                raise ValueError(f"{path} differs from Ada")
            if name in ("alias", "boundary", "across-try"):
                crowded = (tag - 27).to_bytes(2, "big") + data[2:]
                if run(command, output / f"{key}.crowded.{label}", crowded) != expected:
                    raise ValueError(f"{key}: hash order changed {label}")
        accepted = rows[0] == [0] and not any(r[:1] == [80] and not r[2] for r in rows)
        if bool(assembly) != accepted:
            raise ValueError(f"{key}: wrong emission outcome")
        if name in ("rotate", "rotate64"):
            levels = (4, 8) if name == "rotate" else (4,)
            if (b"\trori" in assembly) != (cpu in levels and profile != 0):
                raise ValueError(f"{key}: wrong rotate for this width, objective or level")
        evidence = Counter()
        if accepted:
            # All readers agreed byte-for-byte. Assemble one of them
            # and the independent bootstrap result with identical flags.
            evidence = compare_objects(output, key, cpu, name, assembly,
                                       actual.partition(b"\n\n")[2], run)
        return cpu, profile, rows, expected, evidence

    digest = hashlib.sha256()
    counts = [Counter() for _ in rv_reference.LEVELS]
    with ThreadPoolExecutor(max_workers=6) as pool:
        for cpu, profile, rows, expected, evidence in pool.map(check, cases()):
            digest.update(expected)
            n = counts[cpu]
            n.update(evidence)
            n["requests"] += 1
            if rows[0] != [0]:
                n["diagnostics"] += 1
                continue
            for r in rows:
                if r[0] == 80:
                    n["refused"] += not r[2]
                    n["over_stack"] += r[2] and not r[3]
                elif r[0] == 82:
                    n["entries" if not r[1] else "calls"] += 1
                    n["indirect"] += r[2]
                    n["failure"] += bool(r[3])
                elif r[0] == 88:
                    n["returns"] += 1
                elif r[0] == 83:
                    n["stack"] += not r[2]
                    n["pair"] += r[4]
                elif r[0] == 84:
                    n["routines"] += 1
                    n["saves"] += r[4]
                    n["outgoing"] += bool(r[7])
                elif r[0] == 86:
                    n["slots"] += 1
                    n["gaps"] += bool(r[7])
                elif r[0] == 87:
                    n["values"] += 1
                    n["float"] += r[1] >= 32
                    n["registers"] += bool(r[1])
                    n["spills"] += bool(profile and r[9])
    for level, n in zip(rv_reference.LEVELS, counts):
        print(level, dict(n), flush=True)
        for field in ("entries", "calls", "indirect", "failure", "saves", "registers",
                      "stack", "outgoing", "spills", "refused", "over_stack"):
            if not n[field]:
                raise ValueError(f"{level}: missing {field}")
    if not counts[0]["gaps"] or not counts[0]["float"] or not counts[6]["pair"]:
        raise ValueError("missing a gap, float register or register pair")
    print("RISC-V native", sum(counts, Counter()), digest.hexdigest(), flush=True)


# Integer loop from the bootstrap's RISC-V gap regression.
GAP = """pack: (n: usize, c: i64, row: []mut u8) -> none =
    size: i64 = i64(n)
    first: usize = 0
    for column in first..<lenof row do
        start: usize = column * 8
        mut bits: usize = n - start
        if bits > 8 then
            bits = 8
        end if
        mut packed: u8 = 0
        for offset in first..<bits do
            packed <<= 1
            r: i64 = 2048 * i64(start + offset) / size - 1536
            mut x: i64 = 0
            mut y: i64 = 0
            mut xx: i64 = 0
            mut yy: i64 = 0
            mut i: u32 = 0
            while i < 50 and xx + yy <= 4096 do
                y = 2 * x * y / 1024 + c
                x = xx - yy + r
                xx = x * x / 1024
                yy = y * y / 1024
                inc i
            end while
            if xx + yy <= 4096 then
                packed |= 1
            end if
        end for
        row[column] = packed << u8(8 - bits)
    end for
end pack
public main: () -> (code: i32) =
    mut room: [4]u8 = zeroed
    pack(32, 256, room)
    code = i32(room[0] & 1)
end main
"""


def driver_requests():
    """Exercise complete driver paths that the private IR reader omits."""
    import driver_cases

    large = "r450-review-backend-large-routine"
    for target, name, flags in (
            ("rv32", "generic-scalar-result-origin", []),
            ("rv32", "bits-every-u16-pairs", []),
            ("rv32", "multi-result-field-element-store", []),
            ("rv32", "instance-named-only-as-type-argument", []),
            ("rv32", "failure-words-own-atom", []),
            ("rv32", "for-over-map-and-tree", []),
            ("rv32", "distribution-continuous-beta", []),
            ("linux-rv64", "multi-result-field-element-store", ["--optimize=size"]),
            ("linux-rv64", "codec-json", ["--optimize=size"]),
            ("rv32", "checked-products-of-arguments", ["--debug=lines"]),
            ("rv32", large, ["--debug=lines"]),
            ("linux-rv64", large, ["--optimize=size"]),
            ("linux-rv64", "cmp-bytes-ordered", ["--optimize=size"]),
            ("linux-rv64", "optional-values", ["--optimize=size"]),
            ("linux-rv64", "r480-generic-provider-entry", ["--debug=full", "--optimize=none"])):
        args = ["compile", f"--library={driver_cases.ROOT}", f"--target={target}",
                "--emit=asm", *flags, "main.ldn", "-o", "product"]
        yield f"{target}-{name}", args, driver_cases.source("runtime/" + name), 0
    # A pair passed in argument registers from beyond the immediate range.
    yield "rv32-distant-pair", [
        "compile", f"--library={driver_cases.ROOT}", "--emit=asm", "main.ldn",
        "-o", "product", "--target=rv32", "--optimize=none",
    ], b"""public read: (a: []u8, x: u64) -> (r: i32) =
    r = i32(a[0]) +% i32(x)
end read
public main: () -> (code: i32) =
    mut room: [2304]u8 = zeroed
    code = read(room[0..<2304], 42)
end main
""", 0
    yield next(row for row in driver_cases.cases() if row[0] == "rv32-compile-deep")


def main():
    import argparse
    from pathlib import Path
    from whole_cases import capture

    parser = argparse.ArgumentParser(description=driver_requests.__doc__)
    parser.add_argument("ada", type=Path)
    parser.add_argument("landin", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--collisions", type=Path, help="driver built by whole_cases.changed_hashes")
    args = parser.parse_args()
    drivers = {"ada": args.ada, "landin": args.landin}
    failures = []
    for key, flags, source, status in driver_requests():
        folder = args.output.resolve() / key
        folder.mkdir(parents=True)
        pair = {side: capture(folder, side, exe.resolve(), flags, source)
                for side, exe in drivers.items()}
        ok = pair["ada"] == pair["landin"] and pair["ada"]["status"] == status
        if status:
            error = (folder / "ada/stderr").read_bytes()
            ok = ok and b"L0508" in error and b"1312" in error
        else:
            ok = ok and "product" in pair["ada"]["files"]
        if args.collisions and key.endswith(("checked-products-of-arguments", "cmp-bytes-ordered")):
            crowded = capture(folder, "collisions", args.collisions.resolve(), flags, source)
            ok = ok and crowded == pair["landin"]
        print(key, "PASS" if ok else "FAIL", flush=True)
        if not ok:
            failures.append(key)
    if failures:
        raise SystemExit(f"RISC-V driver differences: {failures}")


if __name__ == "__main__":
    main()
