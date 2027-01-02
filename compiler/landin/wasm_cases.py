"""Compare Wasm output through the standalone writer or an independent driver."""
import argparse
from pathlib import Path
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]


def exporter(out):
    # Keep the production library, generated files and build cache untouched.
    ada = ROOT / "compiler/ada"
    private = out / "ada"
    tag = os.environ["LANDIN_BUILD_TAG"]
    build = Path("build") / tag / "debug"
    shutil.copytree(ada / "src", private / "src")
    for pattern in ("*.gpr", "*.adc"):
        for path in ada.glob(pattern):
            shutil.copy2(path, private)
    shutil.copytree(ada / build / "generated", private / build / "generated")
    unit = "landin-backend-wasm.adb"
    shutil.copyfile(ROOT / "compiler/landin/wasm_reference" / unit,
                    private / "src/backend" / unit)
    subprocess.run(["gprbuild", "-p", "-P", private / "refine.gpr"], check=True,
                   env=os.environ | {"LANDIN_BUILD_MODE": "debug", "LANDIN_EXEC_SUBDIR": "bin"})
    return private / build / "bin/refine"


def compile_module(export, writer, args):
    """Only implement the compile -o requests made by the engine tests."""
    position = args.index("-o") + 1
    output = Path(args[position])
    with tempfile.TemporaryDirectory() as work:
        facts = Path(work) / "unit"
        command = [export, *args[:position], facts, *args[position + 1:]]
        status = subprocess.run(command).returncode
        if status:
            return status
        with facts.open("rb") as source:
            result = subprocess.run([writer], stdin=source, stdout=subprocess.PIPE)
        if result.returncode == 4:
            print("error[L0505]: data and stacks exceed wasm32 linear memory", file=sys.stderr)
            return 1
        if result.returncode == 3:
            print("error[L0504]: wasm32 decoder limit exceeded", file=sys.stderr)
            return 1
        if result.returncode or not result.stdout.startswith(b"\0asm"):
            raise ValueError(f"{args}: writer exit {result.returncode}")
        output.write_bytes(result.stdout)
    return 0


def adapter(out, export, writer):
    import shlex
    path = out / "compile"
    command = [sys.executable, str(Path(__file__).resolve()), "--emit",
               str(export), str(writer)]
    path.write_text("#!/bin/sh\nexec " + shlex.join(command) + ' "$@"\n')
    path.chmod(0o755)
    return path


def samples(out):
    tests = ROOT / "compiler/tests"
    for case in ("infallible-function-values/main", "declared-errors-direct-and-inferred/main",
                 "declared-errors-indirect-abi/main", "evidence-projected-entries-kept/main",
                 "module-variant-images/main", "r640-packed-static/program",
                 "r640-packed-index-bound/program"):
        yield "wasm32", tests / "fixtures/runtime" / (case + ".ldn")
    for case in ("pages", "providers"):
        yield "wasm32-wasi", tests / "wasi" / (case + ".ldn")
    for case in ("threads", "nested", "reuse"):
        yield "wasm32-browser", tests / "browser" / (case + ".ldn")
    # Keep a no-entry module and an image that fits until the reserved
    # reporting and shadow stacks are placed.
    library = out / "library.ldn"
    library.write_text("public identity: (x: i64) -> (y: i64) = x end identity\n")
    for target in ("wasm32", "wasm32-wasi", "wasm32-browser"):
        yield target, library


def compare(out, refine, export, programs):
    for target, path in samples(out):
        for opt in ("none", "size", "speed"):
            label = f"{target}-{path.parent.name}-{path.stem}-{opt}"
            reference = out / (label + ".wasm")
            facts = out / (label + ".facts")
            command = ["compile", "--target=" + target, "--library=.",
                       "--optimize=" + opt, path, "-o"]
            for compiler, product in ((refine, reference), (export, facts)):
                subprocess.run([compiler, *command, product], check=True, cwd=ROOT, timeout=90)
            expected = reference.read_bytes()
            if not expected.startswith(b"\0asm\1\0\0\0"):
                raise ValueError(f"{label}: missing core module header")
            request = facts.read_bytes()
            for name, run in programs.items():
                actual = subprocess.check_output(run, input=request, timeout=90)
                if actual != expected:
                    (out / (label + "." + name)).write_bytes(actual)
                    pos = next((i for i, (x, y) in enumerate(zip(expected, actual))
                                if x != y), min(len(expected), len(actual)))
                    raise ValueError(f"{label} {name} differs at byte {pos}")
            print(label, len(expected), "matched", flush=True)


def controls(out, refine, export, wrapper, programs):
    oversized = out / "oversized.ldn"
    oversized.write_text("mut data: [4290000000]u8\n"
                         "public main: () -> (code: i32) = i32(data[0]) end main\n")
    command = ["compile", "--target=wasm32", oversized, "-o"]
    facts = out / "oversized.facts"
    subprocess.run([export, *command, facts], check=True, timeout=60)
    for compiler in (refine, wrapper):
        image = out / "refused.wasm"
        result = subprocess.run([compiler, *command, image], capture_output=True, timeout=60)
        if result.returncode != 1 or b"L0505" not in result.stderr or image.exists():
            raise ValueError(f"{compiler}: expected image refusal, got {result.stderr[:400]}")
    sample = next(out.glob("wasm32-*-library-none.facts")).read_bytes()
    for name, run in programs.items():
        for data, status in ((sample[:-1], 2), (sample + b"\0", 2), (facts.read_bytes(), 4)):
            result = subprocess.run(run, input=data, capture_output=True, timeout=60)
            if result.returncode != status or result.stdout:
                raise ValueError(f"{name}: expected {status}, got {result.returncode}")
    print("truncated and trailing facts, oversized linear memory refused", flush=True)


def driver_requests():
    """Cases that need the independent frontend and its IR projection."""
    import driver_cases

    from wasm import boundary_sources

    for name, source, _, refusal in boundary_sources():
        if name.startswith(("params-", "array-", "sparse-")):
            yield name, "wasm32", "size", source.encode(), int(bool(refusal))

    for target, opt, name in (
            ("wasm32", "speed", "flexible-member-trailing-bytes"),
            ("wasm32", "none", "placement-alignment-firmware"),
            ("wasm32", "none", "c-library-directories"),
            ("wasm32", "speed", "fibre-join-first-failure"),
            ("wasm32", "speed", "library-shared-cache"),
            ("wasm32-wasi", "size", "r440-callback-pointer-witness"),
            ("wasm32", "speed", "r450-optimal-layout-composition"),
            ("wasm32", "speed", "rv64-indexed-address"),
            ("wasm32", "none", "written-type-c-function")):
        yield name, target, opt, driver_cases.source("runtime/" + name), 1

    for target, name, kind in (
            ("wasm32-browser", "__browser_unknown", "u32"),
            ("wasm32-browser", "__browser_join", "usize"),
            ("wasm32-browser", "__browser_start", "u32"),
            ("wasm32-browser", "__wasi_fd_close", "u32"),
            ("wasm32-wasi", "__wasm_memory_grow", "usize"),
            ("wasm32-wasi", "__browser_join", "u32")):
        source = (f'extern(c) link(symbol: "{name}") operation: (id: {kind}) -> (s: u32)\n'
                  'public main: () -> (code: i32) = i32(operation(1)) end main\n')
        yield target + name, target, "size", source.encode(), 1

    for name, result in (("never", "noreturn"), ("void", "none"), ("signed", "(s: i32)")):
        source = (f'extern(c) link(symbol: "__wasm_memory_grow") grow: (n: u32) -> {result}\n'
                  'public main: () -> (code: i32) = 0 end main\n')
        yield name, "wasm32-wasi", "size", source.encode(), 1
    yield "generic-layout", "wasm32-wasi", "size", (
        b"pair: type (t: type) = layout(c) struct a: t end pair\n"
        b"old: type = pair(u32)\npublic main: () -> (code: i32) = 0 end main\n"), 1
    yield "pages", "wasm32-wasi", "size", (ROOT / "compiler/tests/wasi/pages.ldn").read_bytes(), 0
    yield "browser", "wasm32-browser", "size", (
        b"import platform/browser\npublic main: () -> (code: i32) = i32(browser.finish()) end main\n"), 0
    yield "empty-slice-field", "wasm32", "size", (
        b"pair: type = struct a: []u32 end pair\n"
        b"mut r: [3]pair = [3 of (a: [])]\n"
        b"public main: () -> (code: i32) = i32(lenof r[0].a) end main\n"), 0
    for label, declaration, field in (
            ("record", "pair = zeroed", "r.a"),
            ("field", "pair = (a: zeroed)", "r.a"),
            ("repeated", "[3]pair = [3 of zeroed]", "r[0].a")):
        source = ("pair: type = struct a: []u32 end pair\n"
                  f"mut r: {declaration}\n"
                  f"public main: () -> (code: i32) = i32(lenof {field}) end main\n")
        yield "zeroed-slice-" + label, "wasm32", "size", source.encode(), 1
    yield "packed", "wasm32", "size", (
        b"row: type = layout(c, packed) struct a: u8 b: u32 end row\n"
        b"public main: () -> (code: i32) = i32(sizeof row) end main\n"), 0
    for target, opt, name in (
            ("wasm32-wasi", "size", "hosted-heap-kept"),
            ("wasm32-wasi", "size", "core-mem-zero-prefix"),
            ("wasm32-wasi", "size", "core-tree-indices"),
            ("wasm32-wasi", "size", "find-program-volume"),
            ("wasm32", "none", "core-text-builder"),
            ("wasm32", "none", "atomic-accesses-at-every-ordering"),
            ("wasm32", "speed", "compiler-square-root"),
            ("wasm32", "speed", "codec-json"),
            ("wasm32", "speed", "declaration-name-and-summary"),
            ("wasm32-wasi", "size", "vector-masked-edges"),
            ("wasm32", "none", "wide-products-of-widened-words"),
            ("wasm32", "speed", "wide-shift-counts-past-the-width"),
            ("wasm32", "none", "array-parameter-into-array-field"),
            ("wasm32", "speed", "multi-result-field-element-store"),
            ("wasm32", "speed", "generic-scalar-result-origin"),
            ("wasm32", "none", "generic-evidence-indirect")):
        yield name, target, opt, driver_cases.source("runtime/" + name), 0


def fixture_requests():
    # Keep module roots and imported declarations intact for the paired driver.
    import driver_cases
    import fixture_meta

    for target in ("wasm32", "wasm32-wasi", "wasm32-browser"):
        names = ["positive/hosted-main-names-its-own-link-symbol"]
        if target != "wasm32-browser":
            names.extend(["runtime/r450-review-backend-large-routine",
                          "runtime/r490-generic-union-alias", "runtime/sparse-direct"])
        if target == "wasm32":
            names.extend(["positive/thread-storage-declarations",
                          "runtime/thread-storage-holds-its-instance"])
        elif target == "wasm32-wasi":
            names.append("runtime/derived-parser")
        for name in names:
            base = driver_cases.FIXTURES / name
            args = fixture_meta.read(base).source_arguments(base)
            yield f"{target}-{base.name}", target, args
            if base.name == "r450-review-backend-large-routine":
                yield f"{target}-{base.name}-none", target, ["--optimize=none", "--specialize=off", *args]


def compare_driver(out, refine, driver):
    from whole_cases import capture

    differences = []
    requests = [(name, target, [f"--optimize={opt}", "main.ldn"], source, status)
                for name, target, opt, source, status in driver_requests()]
    requests.extend((name, target, args, b"", 0) for name, target, args in fixture_requests())
    for name, target, operands, source, status in requests:
        folder = out / name
        folder.mkdir()
        args = ["compile", f"--target={target}", f"--library={ROOT}", *operands, "-o", "out.wasm"]
        reference = capture(folder, "ada", refine, args, source)
        actual = capture(folder, "landin", driver, args, source)
        if reference["status"] != status or actual != reference:
            differences.append(name)
        print(name, reference["status"], actual["status"], actual == reference, flush=True)
    if differences:
        raise ValueError(f"Wasm driver differences in {out}: {differences}")


def main():
    if sys.argv[1:2] == ["--emit"]:
        return compile_module(*sys.argv[2:4], sys.argv[4:])
    from firmware_cases import readers
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("refine", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--driver", type=Path,
                        help="compare this independent driver directly with refine")
    args = parser.parse_args()
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=True)
    refine = args.refine.resolve()
    if args.driver:
        compare_driver(out, refine, args.driver.resolve())
        return 0
    export = exporter(out)
    programs = readers(refine, out, "compiler/landin/wasm_probe")
    wrapper = adapter(out, export, programs["x86_64"][0])
    compare(out, refine, export, programs)
    controls(out, refine, export, wrapper, programs)
    print("engine test compiler:", wrapper)
    return 0


if __name__ == "__main__":
    sys.exit(main())
