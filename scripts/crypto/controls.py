"""Compile positive and negative controls and inspect each backend's wipe."""

import argparse
from pathlib import Path
import re
import subprocess
import tempfile

from ct import findings, routine

HERE = Path(__file__).resolve().parent
TARGETS = (
    "linux-x86-64", "linux-arm64", "linux-rv64", "darwin-arm64",
    "freebsd-x86-64", "freebsd-arm64", "windows-x86-64", "windows-arm64",
    "cortex-m0", "rv32", "xtensa",
)

# Pin the zero definition through to the byte store. A register allocation
# change needs a fresh inspection, even if the mnemonic stays the same.
STORES = {
    "x86-64": r"movl \$0, %r11d\s+movq %\w+, %rcx\s+movb %r11b, %al\s+movb %al, \(%rcx\)",
    "arm64": r"movz x9, #0\s+strb w9, \[x10\]",
    "cortex-m0": r"movs r0, #0\s+strb r0, \[r2\]",
    "rv": r"li x16, 0\s+mv x6, x12\s+mv x5, x16\s+sb x5, 0\(x6\)",
    "xtensa": r"movi a14, 0\s+extui a14, a14, 0, 8\s+s8i a14, a13, 0",
}


def function(assembly, name):
    start = re.search(rf"^_?{name}:$", assembly, re.M)
    if not start:
        raise ValueError(f"missing {name}")
    return re.split(r"^(?!L)[a-zA-Z_]\S*:$", assembly[start.end():],
                    maxsplit=1, flags=re.M)[0]


def check_wipe(target, assembly, ir):
    body = routine(ir, "@zero_explicit")
    if not re.search(r"VOLATILE_STORE U8.*COMPILER_BARRIER", body, re.S):
        raise ValueError(f"{target}: missing volatile store or barrier")
    pattern = next(regex for arch, regex in STORES.items() if arch in target)
    store = re.search(pattern, function(assembly, "zero_explicit"))
    if not store:
        raise ValueError(f"{target}: inspect zero_explicit")
    for name in ("wipe", "forget"):
        caller = function(assembly, name)
        if not (re.search(pattern, caller) or
                re.search(r"\b(bl|call8?) _?zero_explicit\b", caller)):
            raise ValueError(f"{target}: inspect {name}")
    return store[0].splitlines()[-1].strip()


def check(refine, target, directory):
    def emit(source, kind):
        output = directory / f"{source}.{kind}"
        subprocess.run([refine, "compile", "--library=.", "--optimize=speed",
                        f"--target={target}", f"--emit={kind}",
                        HERE / f"{source}.ldn", "-o", output],
                       cwd=HERE.parents[1], check=True)
        return output.read_text()

    good = emit("control", "ir")
    bad = emit("leaks", "ir")
    for name, params in (("@ct_eq", ["x", "y"]), ("@ct_lt", ["x", "y"]),
                         ("@ct_select", ["mask", "yes", "no"])):
        issues = findings(good, name, params)
        if issues:
            raise ValueError(issues)
    for name, secret, sink in (("branch_leak", "x", "branch"),
                               ("lookup_leak", "x", "address"),
                               ("divide_leak", "y", "division"),
                               ("divide_leak", "x", "division")):
        issues = findings(bad, name, [secret])
        if not any(f"secret {sink} " in issue for issue in issues):
            raise ValueError(f"{target}: missed {name} via {secret}")
    store = check_wipe(target, emit("control", "asm"), good)
    print(f"{target}: masks clean, branch/address/division rejected, wipe {store}",
          flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("refine", type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as work:
        for target in TARGETS:
            check(args.refine.resolve(), target, Path(work))
