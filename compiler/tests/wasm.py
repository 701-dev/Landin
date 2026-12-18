"""Check the freestanding runtime corpus. See docs/measurement.md."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile

import fixture_meta


HERE = Path(__file__).resolve().parent
ROOT = fixture_meta.FIXTURES.parents[2]
RUNTIME = fixture_meta.FIXTURES / "runtime"
PLAN = json.loads((HERE / "wasm.json").read_text())
REFUSALS = {name: code for code, names in PLAN["refusals"].items() for name in names}
COUNTERPARTS = set(PLAN["counterparts"])
PROTECTED = {"immutable-module-value-write-faults", "immutable-zero-module-value-write-faults"}
NODE = """
const fs = require('node:fs');
const moduleImage = new WebAssembly.Module(fs.readFileSync(process.argv[1]));
const {memory, __heap_base, landin_main} = new WebAssembly.Instance(moduleImage).exports;
if (!(memory instanceof WebAssembly.Memory) ||
    !(__heap_base instanceof WebAssembly.Global))
    throw Error("missing memory exports");
const heap = __heap_base.value >>> 0;
if (heap < 65536 || heap % 16 || heap > memory.buffer.byteLength)
    throw Error("linear memory layout");
for (let i = 0; i < Number(process.argv[2]); ++i) {
    try {
        console.log(landin_main());
    } catch (error) {
        if (!(error instanceof WebAssembly.RuntimeError) || !error.message.includes("unreachable"))
            throw error;
        console.log(process.argv[3] === "marker"
            ? "trap " + new DataView(memory.buffer).getUint32(128, true) : "trap");
        break;
    }
}
"""


def wasmtime_run(path, count, marker):
    import wasmtime as w

    config = w.Config()
    config.parallel_compilation = False
    engine = w.Engine(config)
    module = w.Module(engine, path.read_bytes())
    if module.imports:
        raise ValueError("unexpected import")
    store = w.Store(engine)
    exports = w.Instance(store, module, []).exports(store)
    main = exports["landin_main"]
    signature = main.type(store)
    if signature.params or signature.results != [w.ValType.i32()]:
        raise ValueError("expected landin_main() -> i32")
    memory = exports["memory"].type(store).limits
    heap = exports["__heap_base"].value(store) & 0xFFFFFFFF
    if memory.min != memory.max or heap % 16 or not 65536 <= heap <= memory.min * 65536:
        raise ValueError("linear memory layout")
    for _ in range(count):
        try:
            print(main(store))
        except w.Trap as error:
            if error.trap_code != w.TrapCode.UNREACHABLE:
                raise
            if marker:
                data = exports["memory"].read(store, 128, 132)
                print("trap", int.from_bytes(data, "little"))
            else:
                print("trap")
            break


def engines(output, expected):
    # Bound even the deliberately non-returning panic handlers. A timeout,
    # an unhandled engine error or a late process abort is never a pass.
    count = str(len(expected))
    marker = "marker" if expected == ["trap 42"] else "plain"
    for command in ([sys.executable, __file__, "--wasmtime", output, count, marker],
                    ["node", "-e", NODE, output, count, marker]):
        result = subprocess.run(command, capture_output=True, timeout=120, text=True)
        if result.returncode or result.stdout.splitlines() != expected:
            raise ValueError(f"{command[0]} exit {result.returncode} expected {expected}, "
                             f"got {result.stdout!r} {result.stderr[-600:]}")


def check(compilers, args, expected, refusal=None, cwd=ROOT):
    with tempfile.TemporaryDirectory() as directory:
        first = None
        for index, compiler in enumerate(compilers):
            output = Path(directory) / f"{index}.wasm"
            result = subprocess.run([compiler, "compile", "--target=wasm32",
                                     f"--library={ROOT}", "-o", output, *args],
                                    cwd=cwd, capture_output=True, text=True, timeout=180)
            if refusal:
                if (result.returncode != 1 or output.exists()
                        or not re.search(r"error\[" + refusal + r"\]", result.stderr)):
                    raise ValueError(f"expected {refusal}, exit {result.returncode}: "
                                     + result.stderr[:500])
                continue
            if result.returncode:
                raise ValueError(f"compile exit {result.returncode}: {result.stderr[:600]}")
            image = output.read_bytes()
            if index and first != image:
                raise ValueError("different bytes between compiler builds")
            first = image
        if refusal:
            return f"refused {refusal}"
        engines(output, expected)
        return f"{expected[0]} {len(first)} {hashlib.sha256(first).hexdigest()}"


def fixture(name, compilers):
    base = RUNTIME / name
    meta = fixture_meta.read(base)
    if name in PROTECTED:
        if meta.get("protected") != "yes":
            raise ValueError("page protection exclusion no longer applies")
        return "excluded page protection"
    args = meta.source_arguments(base)
    if name in COUNTERPARTS:
        # Keep the original result, with the shared 32-bit layout oracle.
        args = [HERE / "cortex-m" / "cases" / name / "main.ldn"]
    status = 1 if name == "fixed-conditional-runtime" else meta.status
    return check(compilers, args, ["trap" if meta.traps else str(status)],
                 REFUSALS.get(name), base)


def boundary_sources():
    # Each nonzero u64 leaves a 16-byte gap, beyond the 12-byte merge
    # threshold. The last nonzero word also exercises the final flush.
    for count in (100000, 100001):
        source = (f"mut data: [{3 * count}]u64 = [" + "1, 0, 0, " * (count - 1)
                  + "1, 0, 0]\npublic main: () -> (code: i32) = "
                  + f"i32(data[{3 * (count - 1)}]) end main\n")
        yield f"sparse-{count}", source, ["1"], "L0504" if count > 100000 else None
    yield "many-updates", ("mut x: u32 = 0\npublic main: () -> (code: i32) =\n"
                           + "    x = x +% 1\n" * 14000
                           + "    code = i32(x)\nend main\n"), ["14000"], None
    for count, fallible in ((999, True), (1000, False), (1000, True), (1001, False)):
        params = ", ".join(f"a{i}: i32" for i in range(count))
        errors = " ! bad" if fallible else ""
        source = (("bad: atom\n" if fallible else "")
                  + f"public f: ({params}) -> (v: i32){errors} = a{count-1} end f\n"
                  + "public main: () -> (code: i32) = 42 end main\n")
        yield (f"params-{count}-{fallible}", source, ["42"],
               "L0504" if count + fallible > 1000 else None)
    for count in (999, 1000):
        params = ", ".join(f"a{i}: i32" for i in range(count))
        source = (f"public f: ({params}) -> (v: [2]i32) = [a0, a0] end f\n"
                  + "public main: () -> (code: i32) = 42 end main\n")
        yield f"array-{count}", source, ["42"], "L0504" if count == 1000 else None
    packed = (RUNTIME / "r640-packed-index-bound/program.ldn").read_text()
    masked = packed.replace("= 4 end index", "= 32 end index")
    yield "masked-index", masked, ["trap"], None
    yield "masked-read", masked.replace("x.values[index()] = 1", "_ = x.values[index()]"), ["trap"], None
    odd = (RUNTIME / "r630-atomic-load-alignment/program.ldn").read_text()
    for op, statement in (
        ("store", "compiler.volatile_store(p, 42)"),
        ("atomic-store", "compiler.atomic_store(p, 42, compiler.relaxed)"),
        ("add", "_ = compiler.atomic_add(p, 42, compiler.relaxed)"),
        ("exchange", "_ = compiler.atomic_exchange(p, 42, compiler.relaxed)"),
        ("compare", "_ = compiler.atomic_compare_exchange(p, 1, 42, "
                    "compiler.relaxed, compiler.relaxed)"),
    ):
        source = odd.replace("ptr u32", "ptr mut u32").replace(
            "_ = compiler.atomic_load(p, compiler.relaxed)", statement)
        # Leave a marker only on the required panic path. Never resume
        # a trapped instance. The reserved page is inspected by the test.
        handler = """import core/panic
public panic_handler: (kind: panic.panic_kind, site: u32) -> noreturn =
    if kind == panic.bad_conversion and site <> 0 then
        seen: ptr mut u32 = ptr(usize(128))
        seen.val = 42
    end if
    compiler.unreachable()
end panic_handler
"""
        yield op, handler + source, ["trap 42"], None
    yield "high-address", """mut x: [2147483648]u8
public main: () -> (code: i32) =
    x[2147483647] = 42
    code = i32(x[2147483647])
end main
""", ["42"], None
    yield "repeat-entry", """bad: atom
mut hits: i32 = 0
seed: [100003]u32 = [100003 of 42]
take: (fails: bool) -> (v: i64) ! bad =
    mut data: [1048576]u8 = zeroed
    data[1048575] = u8(seed[100002])
    fail bad when fails
    v = i64(data[1048575])
end take
public main: () -> (code: i32) =
    a: i64 = take(true) else 0
    b: i64 = take(false) else 0
    inc hits
    code = i32(a + b) + hits
end main
""", [str(i) for i in range(43, 59)], None
    for value, answer in (("127.999", "127"), ("128.0", "trap"),
                          ("-128.999", "-128"), ("-129.0", "trap")):
        yield f"narrow-{value}", f"""narrow: (x: f64) -> (v: i8) = i8(x) end narrow
public main: () -> (code: i32) = i32(narrow({value})) end main
""", [answer], None
    yield "float-bits", """mut lo: i64 = -9223372036854775808
mut small: i32 = -2147483648
mut neg: i64 = -1
mut bits: u32 = 4294967295
mut x: f64 = -0.0
mut y: f64 = -f64.nan
public main: () -> (code: i32) =
    a: ptr u64 = ptr(usize(addr x))
    b: ptr u64 = ptr(usize(addr y))
    code = 1
    if lo % neg == 0 and small % i32(neg) == 0 and bits >> 31 == 1
      and lo >> 63 == -1 and lo >> 64 == 0 and small >> 32 == 0
      and a.val == 0x8000000000000000 and b.val == 0xfff8000000000000 then
        code = 42
    end if
end main
""", ["42"], None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("refine", type=Path)
    parser.add_argument("second", type=Path, nargs="?")
    parser.add_argument("--jobs", type=int, default=2)
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--boundaries-only", action="store_true",
                           help="run only the generated engine boundary cases")
    selection.add_argument("--case", action="append", help="only this runtime fixture")
    args = parser.parse_args()
    compilers = [args.refine.resolve()]
    if args.second:
        compilers.append(args.second.resolve())
    names = {p.parent.name for p in RUNTIME.glob("*/fixture.meta")}
    planned = PLAN["counterparts"] + list(PROTECTED)
    for group in PLAN["refusals"].values():
        planned.extend(group)
    if not names or len(set(planned)) != len(planned) or set(planned) - names:
        parser.error(f"empty corpus, duplicate or stale plan rows: {set(planned) - names}")
    if args.case and set(args.case) - names:
        parser.error(f"unknown runtime fixture: {set(args.case) - names}")
    selected = [] if args.boundaries_only else sorted(args.case or names)

    def test(name):
        try:
            return fixture(name, compilers)
        except (ValueError, OSError, subprocess.SubprocessError) as error:
            return f"FAIL {error}"

    failures = refused = excluded = 0
    with ThreadPoolExecutor(args.jobs) as pool:
        for name, result in zip(selected, pool.map(test, selected)):
            print(name, result, flush=True)
            failures += result.startswith("FAIL")
            refused += result.startswith("refused")
            excluded += result.startswith("excluded")
    passed = len(selected) - failures - refused - excluded
    if selected:
        print(f"{'FILTERED ' if args.case else ''}wasm32: {passed} executed, "
              f"{refused} expected refusals, {excluded} excluded, {failures} failed")
    if not args.case:
        with tempfile.TemporaryDirectory() as temp:
            for name, source, expected, refusal in boundary_sources():
                path = Path(temp) / f"{name}.ldn"
                path.write_text(source)
                print(name, check(compilers, [path], expected, refusal))
    return int(bool(failures))


if __name__ == "__main__":
    if sys.argv[1:2] == ["--wasmtime"]:
        wasmtime_run(Path(sys.argv[2]), int(sys.argv[3]), sys.argv[4] == "marker")
    else:
        sys.exit(main())
