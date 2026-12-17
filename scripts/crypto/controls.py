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
    start = re.search(rf"^_?{re.escape(name)}:$", assembly, re.M)
    if not start:
        raise ValueError(f"missing {name}")
    return re.split(r"^(?!L)[a-zA-Z_]\S*:$", assembly[start.end():],
                    maxsplit=1, flags=re.M)[0]


# The three leaf bodies need only register operations and frame accesses.
# Keep this small list independent of the IR taint propagation. In
# particular a new branch, div instruction or helper call needs review.
LEAF_OPS = set("""
and brk eor ldp lsr mov movz mvn orr ret stp str sub
andl leaq movl movq notl orl popq pushq shrl subl subq xorl
add ands bx eors ldr lsrs movs mvns orrs pop push stmia subs
addi ld li mv not or sd slli srli unimp xor lw sw
entry ill j movi retw s32e srl ssr
""".split())


def check_leaf(target, assembly, name):
    lines = [line.strip() for line in function(assembly, name).splitlines()
             if line.strip() and not line.strip().endswith(":")
             and not line.strip().startswith(".")]
    for index, line in enumerate(lines):
        op = line.split()[0]
        if op == "bltu" and target == "xtensa":
            # The Xtensa shift guard compares the literal count to 32.
            guard = re.fullmatch(r"bltu (a\d+), (a\d+), \.Llandin_step_\d+_shift", line)
            if guard and index >= 2 and lines[index-2:index] == [
                    f"movi {guard[1]}, 31", f"movi {guard[2]}, 32"]:
                continue
        if op not in LEAF_OPS or (op == "bx" and line != "bx lr"):
            raise ValueError(f"{target}: inspect {name}: {line}")
        if "(" in line and not re.fullmatch(
                r"(?:l[wd]|s[wd]) \w+, \d+\(sp\)|leaq \(%rbp\), %rsp", line):
            raise ValueError(f"{target}: inspect address in {name}: {line}")
        if "[" in line and not re.search(r"\[sp(?:, #-?\d+)?\]", line):
            raise ValueError(f"{target}: inspect address in {name}: {line}")
        if op == "s32e" and line != "s32e a8, a1, -12":
            raise ValueError(f"{target}: inspect spill in {name}: {line}")
        if op == "stmia" and (not index or lines[index-1] != "mov r6, sp"
                              or not line.startswith("stmia r6!, ")):
            raise ValueError(f"{target}: inspect spill in {name}: {line}")
    if not lines:
        raise ValueError(f"{target}: empty body for {name}")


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
    assembly = emit("control", "asm")
    for name in ("core.bits.ct_eq", "ct_lt", "ct_select"):
        check_leaf(target, assembly, name)
    store = check_wipe(target, assembly, good)
    print(f"{target}: masks clean, branch/address/division rejected, wipe {store}",
          flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("refine", type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as work:
        for target in TARGETS:
            check(args.refine.resolve(), target, Path(work))
