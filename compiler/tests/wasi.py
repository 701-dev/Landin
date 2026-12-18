"""Run the hosted runtime corpus under Wasmtime. See docs/measurement.md."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

import fixture_meta


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RUNTIME = fixture_meta.FIXTURES / "runtime"
SMOKE = HERE / "wasi"
PROBES = {"preopens": (45, b"", b""),
          "files": (44, b"", b""),
          "providers": (42, b"file data\n", b"stdin data\n"),
          "pages": (43, b"", b"")}


# Keep each original test, changing only its target-specific oracle.
ADAPT = {
    "diagnostic-loggers-dispatch": [("18446744073709551615", "4294967295")],
    "measure-library-text": [("value: isize = try text.parse_isize(",
                              "value: i64 = try text.parse_i64(")],
    "target-hosted-system-facts": [
        ("compiler.os == freestanding",
         "compiler.os == wasi and compiler.arch == wasm32 and compiler.word_size == 32"),
    ],
    "core-mem-owned-bytes": [("18_446_744_073_709_551_615", "4294967295")],
    # Linear memory cannot shrink. Evicting a run from the bounded
    # cache transfers it to the spare list, still counted by kept.
    "hosted-heap-kept": [
        ("    for index in usize(0)..<10 do\n        mem.release",
         "    retained := heap.kept(memory) + (heap.in_use(memory) - in_use)\n"
         "    for index in usize(0)..<10 do\n        mem.release"),
        ("heap.kept(memory) > before + budget", "heap.kept(memory) <> retained"),
        ("    mem.release(memory, huge, 2 * budget)",
         "    extent := heap.in_use(memory) - in_use\n"
         "    mem.release(memory, huge, 2 * budget)"),
        ("heap.kept(memory) > settled", "heap.kept(memory) <> settled + extent"),
    ],
    "hosted-heap-provider": [("18446744073709551615", "4294967295")],
    # Fibonacci F47 is the last representable count. The two leaves
    # and 45 branches need one fewer growth than on a 64-bit target.
    "core-tree-count-overflow": [
        ("tree.id(4294967296)", "tree.id(65536)"),
        ("<> 4294967296", "<> 65536"),
        ("count > 4294967295", "count > 65535"),
        ("before_release == 94", "before_release == 48"),
        ("12200160415121876738", "2971215073"),
        ("fault.frees(counted) == 4", "fault.frees(counted) == 3"),
    ],
    "buffered-writer-closed-output": [("bad_handle: i32 = 9", "bad_handle: i32 = 8")],
    "word-count-closed-input": [("bad_handle: i32 = 9", "bad_handle: i32 = 8")],
    "hosted-heap-resize": [("usize(14), usize(20)", "usize(14), usize(25)")],
    "heap-in-use": [("resident < whole and not sampled", "resident <> 0 and not sampled")],
    "directory-name-not-utf8": [
        ("compiler.os == darwin", "compiler.os == wasi"),
        ("refused_number: i32 = 92", "refused_number: i32 = 25"),
    ],
    "directory-missing-path": [
        ('"/landin-absent-parent/absent"', '"landin-absent-parent/absent"'),
        ('"/landin-absent-parent/absent/new"', '"landin-absent-parent/absent/new"'),
        ("missing_number: i32 = 2", "missing_number: i32 = 44"),
        ("absent(host, problem, 2)", "absent(host, problem, 44)"),
    ],
}


def adapt(value, changes):
    for old, new in changes:
        if value.count(old) != 1:
            raise ValueError(f"stale target oracle: {old!r}")
        value = value.replace(old, new)
    return value


def discover():
    names = {path.parent.name for path in RUNTIME.glob("*/fixture.meta")}
    counterparts = json.loads((HERE / "wasm.json").read_text())["counterparts"]
    excluded = {}
    for reason, group in json.loads((HERE / "wasi.json").read_text()).items():
        if not reason.strip() or not group:
            raise ValueError("empty exclusion reason or group")
        for name in group:
            if name in excluded:
                raise ValueError(f"duplicate exclusion: {name}")
            excluded[name] = reason
    planned = counterparts + list(excluded) + list(ADAPT)
    planned.extend(["library-system-arguments", "fixed-conditional-runtime"])
    if not names or len(set(planned)) != len(planned) or set(planned) - names:
        raise ValueError(f"empty corpus, duplicate or stale rows: {set(planned) - names}")
    if names & PROBES.keys() or {p.stem for p in SMOKE.glob("*.ldn")} != PROBES.keys():
        raise ValueError("missing, unplanned or ambiguous WASI probe")
    return names, excluded, set(counterparts)


def wasmtime_run(image, expected, *argv, nested=False):
    import wasmtime as w

    config = w.Config()
    config.parallel_compilation = False
    engine = w.Engine(config)
    module = w.Module.from_file(engine, image)
    if any(item.module != "wasi_snapshot_preview1" for item in module.imports):
        raise ValueError("unexpected import namespace")
    wasi = w.WasiConfig()
    wasi.env = [("LANDIN_TEST", "one=two")]
    if nested:
        prefix = "/".join(["a"] * 2048)  # 4095 bytes
        mounts = [("work", prefix), ("private", prefix + "/private")]
        if argv[0] == "long-first":
            mounts.reverse()
        for host, guest in mounts:
            wasi.preopen_dir(host, guest)
        wasi.argv = ["program", prefix + "/file", prefix + "/private/file"]
    else:
        wasi.argv = ["program", *argv]
        wasi.preopen_dir("work", ".")
    wasi.inherit_stdin()
    wasi.inherit_stdout()
    wasi.inherit_stderr()
    store = w.Store(engine)
    store.set_wasi(wasi)
    linker = w.Linker(engine)
    linker.define_wasi()

    # Wasmtime rejects proc_exit values outside 0..125. For just those
    # fixtures intercept the i32 at the import, still through _start.
    class WideExit(Exception):
        pass

    def exit_with(code):
        raise WideExit(code)

    if expected != "trap" and not 0 <= int(expected) <= 125:
        linker.allow_shadowing = True
        linker.define_func("wasi_snapshot_preview1", "proc_exit",
                           w.FuncType([w.ValType.i32()], []), exit_with)
    exports = linker.instantiate(store, module).exports(store)
    if not isinstance(exports["memory"], w.Memory):
        raise ValueError("expected exported memory")
    start = exports["_start"]
    if start.type(store).params or start.type(store).results:
        raise ValueError("expected _start() -> ()")
    try:
        start(store)
    except w.ExitTrap as exit_trap:
        actual = str(exit_trap.code)
    except WideExit as exit_trap:
        actual = str(exit_trap.args[0])
    except w.Trap as trap:
        if trap.trap_code != w.TrapCode.UNREACHABLE:
            raise
        actual = "trap"
    else:
        raise ValueError("_start returned without proc_exit")
    if actual != expected:
        raise ValueError(f"expected {expected}, got {actual}")


def run(directory, image, expected, argv, stdin, output, merged=False, error=None,
        mode="--wasmtime"):
    command = [sys.executable, __file__, mode, image, str(expected), *argv]
    result = subprocess.run(command, cwd=directory, input=stdin, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT if merged else subprocess.PIPE,
                            timeout=120)
    if result.returncode:
        raise ValueError(f"engine exit {result.returncode}: "
                         f"{(result.stdout if merged else result.stderr)[-800:]!r}")
    for stream, want, got in (("output", output, result.stdout),
                              ("stderr", error, result.stderr)):
        if want is not None and want != got:
            raise ValueError(f"{stream}: expected {len(want)} bytes {want[:100]!r}, "
                             f"got {len(got)} {got[:100]!r}")


def check_imports(compiler, directory):
    # No general C ABI. A known name alone must not grant a mismatched
    # signature, even if it would lower to the same Wasm value types.
    source = directory / "foreign.ldn"
    image = directory / "foreign.wasm"
    for symbol, kind in (("__wasi_unknown", "u32"), ("__wasi_fd_close", "usize"),
                         ("__wasm_memory_grow", "u64")):
        source.write_text(
            f'extern(c) link(symbol: "{symbol}") operation: (fd: {kind}) -> (s: u32)\n'
            'public main: () -> (code: i32) =\n'
            '    _ = operation(1)\n    code = 0\nend main\n')
        result = subprocess.run([compiler, "compile", "--target=wasm32-wasi",
                                 "-o", image, source], capture_output=True, timeout=60)
        if result.returncode != 1 or b"L0347" not in result.stderr or image.exists():
            raise ValueError(f"{symbol}({kind}) expected L0347: {result.stderr[:400]!r}")


def check(name, compilers, counterparts, directory):
    work = directory / "work"
    work.mkdir()
    if name in PROBES:
        base = SMOKE
        sources = [base / f"{name}.ldn"]
        expected, output, error = PROBES[name]
        (work / "sample").write_bytes(b"file data\n")
        arguments = (["sample"], b"stdin data\n", output, False, error)
    else:
        base = RUNTIME / name
        meta = fixture_meta.read(base)
        sources = meta.source_arguments(base)
        if name in counterparts:
            sources = [HERE / "cortex-m" / "cases" / name / "main.ldn"]
        elif name in ADAPT:
            source = (base / meta["program"]).read_text()
            path = directory / "main.ldn"
            path.write_text(adapt(source, ADAPT[name]))
            sources = [path]
        expected = "trap" if meta.traps else meta.status
        if name == "fixed-conditional-runtime":
            expected = 1
        for path in meta.run_files:
            (work / path).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(base / path, work / path)
        output = meta.run_expected(base)
        if name == "library-system-arguments":
            output = adapt(output, [(b"(errno 2)", b"(errno 44)")])
        arguments = (meta.run_args + meta.run_files,
                     Path(meta.standard_input(base)).read_bytes(), output,
                     meta.stream == "merged", b"" if meta.stream == "output" else None)
    for index, compiler in enumerate(compilers):
        if name == "pages":
            check_imports(compiler, directory)
        image = directory / f"{index}.wasm"
        command = [compiler, "compile", "--target=wasm32-wasi", f"--library={ROOT}",
                   "-o", image, *sources]
        result = subprocess.run(command, cwd=base, capture_output=True, timeout=180)
        if result.returncode:
            raise ValueError(f"compile exit {result.returncode}: {result.stderr[:800]!r}")
        if index == 0:
            first = image.read_bytes()
        elif image.read_bytes() != first:
            raise ValueError("different bytes between compiler builds")
    if name == "preopens":
        sentinels = [work / "private" / "file", directory / "private" / "file"]
        for path in sentinels:
            path.parent.mkdir()
        failures = []
        for order in ("short-first", "long-first"):
            for path in sentinels:
                path.write_bytes(b"keep")
            try:
                run(directory, image, expected, [order], b"", output, error=error,
                    mode="--preopens")
            except ValueError as exc:
                failures.append(f"{order}: {exc}")
            for path in sentinels:
                if path.read_bytes() != b"keep":
                    failures.append(f"{order}: truncated {path.relative_to(directory)}")
        if failures:
            raise ValueError("; ".join(failures))
    else:
        run(directory, image, expected, *arguments)
    return f"{expected} {len(first)} {hashlib.sha256(first).hexdigest()}"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("refine", type=Path)
    parser.add_argument("second", type=Path, nargs="?")
    parser.add_argument("--jobs", type=int, default=2)
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--boundaries-only", action="store_true", help="only WASI probes")
    selection.add_argument("--case", action="append", help="runtime fixture or WASI probe")
    args = parser.parse_args()
    compilers = [path.resolve() for path in (args.refine, args.second) if path]
    try:
        names, excluded, counterparts = discover()
    except ValueError as error:
        parser.error(str(error))
    selected = set(PROBES) if args.boundaries_only else names | PROBES.keys()
    if args.case:
        if set(args.case) - selected:
            parser.error(f"unknown case: {set(args.case) - selected}")
        selected = set(args.case)
    if args.jobs < 1:
        parser.error("--jobs must be positive")

    def test(name):
        if name in excluded:
            return f"excluded: {excluded[name]}"
        try:
            with tempfile.TemporaryDirectory() as temp:
                return check(name, compilers, counterparts, Path(temp))
        except (ValueError, OSError, subprocess.SubprocessError) as error:
            return f"FAIL {error}"

    ordered = sorted(selected)
    failures = 0
    with ThreadPoolExecutor(args.jobs) as pool:
        for name, result in zip(ordered, pool.map(test, ordered)):
            print(name, result, flush=True)
            failures += result.startswith("FAIL")
    skipped = len(selected & excluded.keys())
    passed = len(selected) - failures - skipped
    label = "FILTERED " if args.case or args.boundaries_only else ""
    print(f"{label}wasm32-wasi: {passed} executed, {skipped} excluded, {failures} failed")
    return int(bool(failures))


if __name__ == "__main__":
    if sys.argv[1:2] == ["--preopens"]:
        wasmtime_run(*sys.argv[2:], nested=True)
    elif sys.argv[1:2] == ["--wasmtime"]:
        wasmtime_run(*sys.argv[2:])
    else:
        sys.exit(main())
