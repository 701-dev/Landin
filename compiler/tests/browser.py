#!/usr/bin/env python3
"""Compile the browser corpus and run it on Node and headless Chromium."""

import argparse
import os
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
BROWSER = ROOT / "compiler/tests/browser"
RUNTIME = ROOT / "compiler/tests/fixtures/runtime"
TARGET = "--target=wasm32-browser"


def refusals(compiler, directory):
    # The address type is significant even though both types lower to i32.
    source = directory / "foreign.ldn"
    image = directory / "foreign.wasm"
    for symbol, kind in (("__browser_unknown", "u32"), ("__browser_join", "usize"),
                         ("__browser_start", "u32"), ("__wasi_fd_close", "u32")):
        source.write_text(
            f'extern(c) link(symbol: "{symbol}") operation: (id: {kind}) -> (s: u32)\n'
            'public main: () -> (code: i32) =\n'
            '    _ = operation(1)\n    code = 0\nend main\n')
        result = subprocess.run([compiler, "compile", TARGET, "-o", image, source],
                                capture_output=True, timeout=60)
        if result.returncode != 1 or b"L0347" not in result.stderr or image.exists():
            raise ValueError(f"{symbol}({kind}) expected L0347: {result.stderr[:400]!r}")


def cases():
    for name in ("atomic-accesses-at-every-ordering", "atomic-read-modify-write",
                 "thread-storage-holds-its-instance", "fibre-group-own-failure",
                 "fibre-join-first-failure", "fibre-turns-end-keeps-lap",
                 "thread-runs-fibres", "thread-join-first-failure",
                 "thread-creation-and-join-order-writes", "thread-lock-one-thread"):
        yield RUNTIME / name / "main.ldn", 42, b"", b"", {}
    yield BROWSER / "reuse.ldn", 0, b"", b"", {}
    yield BROWSER / "threads.ldn", 0, b"", b"", {}
    yield BROWSER / "nested.ldn", 0, b"", b"", {}
    yield BROWSER / "failure.ldn", 0, b"", b"", {"LANDIN_BROWSER_FAIL_STARTS": "1"}
    yield BROWSER / "requests.ldn", 0, b"WAIT 200 a\nNOW b\n", (
        b"b done\na done\nstopped after 2 requests\n"), {}
    yield BROWSER / "event-input.ldn", 0, b"xy", b"ready\nxy", {
        "LANDIN_BROWSER_WAIT_FOR_OUTPUT": "1"}
    yield BROWSER / "exhaustion.ldn", 125, b"", b"", {}
    yield BROWSER / "engine.ldn", 125, b"", b"", {}


def run(args, directory):
    flags = []
    probe = subprocess.run(["node", "-p", "typeof WebAssembly.promising"],
                           check=True, capture_output=True, timeout=10)
    if probe.stdout.strip() != b"function":
        flags.append("--experimental-wasm-jspi")
    for compiler in args.compilers:
        refusals(compiler, directory)
    for source, status, data, expected, options in cases():
        name = source.parent.name if source.name == "main.ldn" else source.stem
        image = directory / f"{name}.wasm"
        roots = ([f"--root={ROOT / 'examples/derived_server'}"]
                 if name == "requests" else [])
        reference = None
        for compiler in args.compilers:
            subprocess.run([compiler, "compile", TARGET, f"--library={ROOT}",
                            *roots, "-o", image, source], check=True, timeout=90)
            binary = image.read_bytes()
            if reference is not None and binary != reference:
                raise ValueError(f"{name}: compilers disagree")
            reference = binary
        for host in ("node", "chromium"):
            result = subprocess.run(
                ["node", *flags, BROWSER / "run.mjs", host, image],
                input=data, capture_output=True, timeout=45, env=os.environ | options)
            # A timeout also exits 125. Require the actual terminal cause.
            diagnostic = {
                "exhaustion": b"stack_exhausted\nError: RuntimeError: unreachable",
                "engine": b"Error: RangeError: Maximum call stack size exceeded",
            }.get(name)
            if (result.returncode != status or result.stdout != expected
                    or (diagnostic and not result.stderr.startswith(diagnostic))
                    or (not diagnostic and result.stderr)):
                raise ValueError(f"{name} on {host}: {result.returncode}, "
                                 f"{result.stdout[:400]!r}, {result.stderr[:800]!r}")
        print(f"{name}: {len(binary)} bytes, Node and Chromium passed", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("compilers", nargs="+", type=Path)
    with tempfile.TemporaryDirectory() as work:
        run(parser.parse_args(), Path(work))
