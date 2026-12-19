"""Compile positive and negative controls and inspect each backend's wipe."""

import argparse
import difflib
from pathlib import Path
import re
import subprocess
import tempfile

if __package__:
    from .ct import findings, routine
else:
    from ct import findings, routine

HERE = Path(__file__).resolve().parent
TARGETS = (
    "linux-x86-64", "linux-arm64", "linux-rv64", "darwin-arm64",
    "freebsd-x86-64", "freebsd-arm64", "windows-x86-64", "windows-arm64",
    "cortex-m0", "rv32", "xtensa",
)

# Keep full, readable instruction records for the small controls. Comparing
# whole bodies binds register definitions, address computations, labels,
# loop edges and directives together. A matching store on a dead path or
# in a comment cannot substitute for the reviewed instruction sequence.
LEAVES = ("core.bits.ct_eq", "ct_lt", "ct_select", "ct_eq", "minimum")
WIPES = ("zero_explicit", "wipe", "forget")


def function(target, assembly, name):
    darwin = target == "darwin-arm64"
    symbol = ("_" if darwin else "") + name
    starts = list(re.finditer(rf"^{re.escape(symbol)}:$", assembly, re.M))
    if len(starts) != 1:
        raise ValueError(f"{target}: expected one {symbol}")
    body = assembly[starts[0].end():]
    if darwin:
        # Mach-O has no .size. Use the next known symbol, never the first
        # label inside the function. Include intervening alignment.
        following = {
            "ct_eq": "minimum", "minimum": "wipe", "wipe": "forget",
            "forget": "ones_u32", "ct_select": "core.bits.ct_eq",
            "core.bits.ct_eq": "ct_lt", "ct_lt": "overlaps",
            "zero_explicit": "equal_constant_time",
            "equal_constant_time": "block_bytes",
        }
        boundary = rf"^_{re.escape(following[name])}:$"
    elif target.startswith("windows-"):
        boundary = r"^\s*\.seh_endproc$"
    else:
        boundary = rf"^\s*\.size {re.escape(symbol)}, \. *- *{re.escape(symbol)}$"
    end = re.search(boundary, body, re.M)
    if not end:
        raise ValueError(f"{target}: missing end of {symbol}")
    # Discard only full-line comments. Keep Arm's immediate '#' operands.
    lines = [line.strip() for line in body[:end.start()].splitlines()
             if line.strip() and not line.lstrip().startswith(("# ", "// ", "@ "))]
    return "\n".join(lines) + "\n"


def record_path(target):
    # The two FreeBSD targets use the same sequences as Linux.
    return HERE / "assembly" / (target.replace("freebsd-", "linux-") + ".txt")


def local_labels(body):
    """Renumber defined local labels and all their uses in definition order."""
    # Another routine compiled earlier can change the item and step numbers.
    # Preserve the edges, including any external targets, and all operands.
    labels = re.findall(r"^(\.?L\w+):$", body, re.M)
    if len(set(labels)) != len(labels):
        raise ValueError("duplicate local label")
    names = {label: f"<local {i}>" for i, label in enumerate(labels)}
    return re.sub(r"(?<![.\w])\.?L\w+(?![.\w])",
                  lambda m: names.get(m[0], m[0]), body)


def check_leaf(target, assembly, name):
    expected = record_path(target).read_text().split(f"[{name}]\n")[1].split("\n[", 1)[0]
    actual = function(target, assembly, name)
    if local_labels(actual) != local_labels(expected):
        delta = difflib.unified_diff(expected.splitlines(), actual.splitlines(),
                                     "reviewed", "emitted", lineterm="")
        raise ValueError(f"{target}: inspect {name}\n" + "\n".join(delta))


def check_wipe(target, assembly, ir):
    standalone = routine(ir, "@zero_explicit")
    callee = standalone.split()[0]
    for name in WIPES:
        body = standalone if name == "zero_explicit" else routine(ir, name)
        if name != "zero_explicit" and target in ("cortex-m0", "rv32", "xtensa"):
            if not re.search(rf"^    \d+ CALL none callee {callee} zero_explicit signature ",
                             body, re.M):
                raise ValueError(f"{target}: missing call in {name}")
        else:
            effects = re.findall(r"^    \d+ MEMORY_ACCESS (\w+) U8 ", body, re.M)
            if effects != ["VOLATILE_STORE", "COMPILER_BARRIER"]:
                raise ValueError(f"{target}: missing volatile store or barrier in {name}")
        check_leaf(target, assembly, name)


def check(refine, target, directory):
    def emit(source, kind):
        output = directory / f"{source}.{kind}"
        subprocess.run([refine, "compile", "--library=.", "--optimize=speed",
                        f"--target={target}", f"--emit={kind}",
                        HERE / f"{source}.ldn", "-o", output],
                       cwd=HERE.parents[2], check=True)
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
                               ("divide_leak", "x", "division"),
                               ("compare_leak", "x", "comparison"),
                               ("equal_leak", "y", "comparison"),
                               ("invert_leak", "x", "comparison")):
        issues = findings(bad, name, [secret])
        if not any(f"secret {sink} " in issue for issue in issues):
            raise ValueError(f"{target}: missed {name} via {secret}")
    assembly = emit("control", "asm")
    for name in LEAVES:
        check_leaf(target, assembly, name)
    check_wipe(target, assembly, good)
    check_leaf(target, emit("comparison", "asm"), "equal_constant_time")
    print(f"{target}: masks clean, branch/address/division/comparison rejected, "
          "wipes and byte comparison verified",
          flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("refine", type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as work:
        for target in TARGETS:
            check(args.refine.resolve(), target, Path(work))
