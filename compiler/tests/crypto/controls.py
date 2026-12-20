"""Compile positive and negative controls and inspect each backend's wipe."""

import argparse
import difflib
from pathlib import Path
import re
import subprocess
import sys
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
# The IR audits read TARGETS; the controls run on WebAssembly as well.
WASM_TARGETS = ("wasm32", "wasm32-wasi", "wasm32-browser")

# Keep full, readable instruction records for the small controls. Comparing
# whole bodies binds register definitions, address computations, labels,
# loop edges and directives together. A matching store on a dead path or
# in a comment cannot substitute for the reviewed instruction sequence.
LEAVES = ("core.bits.ct_eq", "ct_lt", "ct_select", "ct_eq", "minimum")
WIPES = ("zero_explicit", "wipe", "forget")


def wasm_module():
    """scripts/crypto's module reader, which disassembles a function."""
    sys.path.insert(0, str(HERE.parents[2] / "scripts" / "crypto"))
    import machine_wasm
    return machine_wasm


def wasm_function(module, name):
    """NAME's body in the module as text, one instruction a line."""
    wasm = wasm_module()
    import machine_flow
    parsed = wasm.Module(module["bytes"])
    names = wasm.function_names(parsed, machine_flow.routines(module["ir"])[0])
    exact = [i for i, n in names.items() if n == name]
    local = [i for i, n in names.items() if n == "main." + name]
    others = [i for i, n in names.items() if n.endswith("." + name) and not n.startswith("main.")]
    found = exact or local or others
    if len(found) != 1:
        raise ValueError(f"expected one function {name}, found {len(found)}")
    return wasm.disassemble(parsed, found[0], names) + "\n"


def zero_stores(body):
    """The byte stores of a constant zero in a module body.  Constants are
    followed through straight-line code: pushes, `and`, `or`, `xor` and
    locals set from them; a block, branch or call forgets them."""
    known, stack, count = {}, [], 0
    ops = {"i32.and": int.__and__, "i32.or": int.__or__, "i32.xor": int.__xor__}
    for line in body.splitlines():
        word = line.split()[0] if line.split() else ""
        m = re.fullmatch(r"i32\.const (-?\d+)", line)
        if m:
            stack.append(int(m[1]))
        elif word in ops and len(stack) >= 2:
            b, a = stack.pop(), stack.pop()
            stack.append(None if a is None or b is None else ops[word](a, b))
        elif word == "local.get":
            stack.append(known.get(line.split()[1]))
        elif word in ("local.set", "local.tee") and stack:
            known[line.split()[1]] = stack[-1]
            if word == "local.set":
                stack.pop()
        elif word.startswith("i32.store8"):
            if len(stack) >= 2 and stack[-1] == 0:
                count += 1
            stack = stack[:-2]
        elif word in ("block", "loop", "if", "else", "end", "br", "br_if", "br_table", "call",
                      "return"):
            known, stack = {}, []
        else:
            # Anything else leaves values this reading does not follow.
            stack = [None] * len(stack)
    return count


def function(target, assembly, name):
    if target.startswith("wasm32"):
        return wasm_function(assembly, name)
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


def linked(ir):
    """control_wasm.ldn's own routines marked as if extern(c), the items up
    to its main, so ct.py names them as it names the native controls."""
    out, own = [], True
    for line in ir.splitlines(keepends=True):
        m = re.match(r"(item \d+ ROUTINE (\S+) )(.*)$", line, re.S)
        if m and own:
            line = f"{m[1]}{m[3].replace(' params ', f' link {m[2]} params ', 1)}"
            own = m[2] != "main"
        out.append(line)
    return "".join(out)


def source(target, name):
    """WebAssembly has no C ABI: control_wasm.ldn holds both files' routines."""
    return "control_wasm" if target.startswith("wasm32") else name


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
    if target.startswith("wasm32"):
        # The module pins each wipe: one byte store of zero in each body,
        # and the bodies match their reviewed records.
        for name in WIPES:
            count = zero_stores(function(target, assembly, name))
            if count != 1:
                raise ValueError(f"{target}: {name} stores zero {count} times in the module")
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
    def emit(name, kind):
        name = source(target, name)
        output = directory / f"{target}-{name}.{kind}"
        emitting = [] if kind == "wasm" else [f"--emit={kind}"]
        subprocess.run([refine, "compile", "--library=.", "--optimize=speed",
                        f"--target={target}", *emitting,
                        HERE / f"{name}.ldn", "-o", output],
                       cwd=HERE.parents[2], check=True)
        if kind == "wasm":
            return {"bytes": output.read_bytes(), "ir": emit(name, "ir-annotated")}
        if kind == "ir" and target.startswith("wasm32"):
            return linked(output.read_text())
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
    assembly = emit("control", "wasm" if target.startswith("wasm32") else "asm")
    for name in LEAVES:
        check_leaf(target, assembly, name)
    check_wipe(target, assembly, good)
    check_leaf(target, assembly if target.startswith("wasm32") else emit("comparison", "asm"),
               "equal_constant_time")
    print(f"{target}: masks clean, branch/address/division/comparison rejected, "
          "wipes and byte comparison verified",
          flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("refine", type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as work:
        for target in TARGETS + WASM_TARGETS:
            check(args.refine.resolve(), target, Path(work))
