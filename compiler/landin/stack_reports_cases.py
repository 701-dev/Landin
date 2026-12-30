"""Compare stack JSON bytes and panic handler refusals with the Ada driver."""
import argparse
import difflib
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

from files_cases import ROOT, require

sys.path.insert(0, str(ROOT / "scripts"))
import lane_refine  # noqa: E402


def pack(*numbers):
    return struct.pack(f">{len(numbers)}H", *numbers)


OPS = ("other", "direct", "indirect", "address", "code", "table", "project",
       "load", "store", "prepare", "switch", "assembly")


def request(items, target="linux-x86-64", level="x86-64-v3", optimize="none", specialize="off",
            handler=0, main=0, initializer=0, check=0, tables=(), aggregates=(), fp=False,
            fit=False, edges=1024, openings=1024, limit=65535):
    words = [b"", target.encode(), level.encode(), optimize.encode(), specialize.encode()]

    def word(s):
        raw = s if isinstance(s, bytes) else s.encode()
        if raw not in words:
            words.append(raw)
        return words.index(raw)

    def site(row):
        return pack(word(row.get("file", "main.ldn" if "line" in row else "")),
                    row.get("line", 0), row.get("column", 1),
                    row.get("first", 0), row.get("last", 0))

    hosted = target not in ("cortex-m0", "rv32", "xtensa", "wasm32")
    data = pack(fp, hosted and not handler, handler, main, initializer, check, len(items) + 1)
    values = []
    for r in items:
        start = len(values) + 1
        for v in r.get("code", []):
            operand = v.get("operand", 0)
            values.append(pack(OPS.index(v["op"])) + site(v) +
                          pack(v.get("callee", 0), start + operand - 1 if operand else 0,
                               v.get("slot", 0), v.get("sig", 0), v.get("c", False),
                               v.get("table", 0), v.get("which", 0), word(v.get("text", ""))))
        data += pack(word(r.get("name", "")), word(r.get("link", ""))) + site(r)
        data += pack(r.get("emitted", True), r.get("external", False), r.get("exported", False),
                     r.get("exposed", False), r.get("image", 0), r.get("sig", 0),
                     start, len(values) + 1, r.get("shared_with", 0), r.get("frame_bytes", 0),
                     r.get("stack_bytes", 0), r.get("panic", False),
                     r.get("naked", False), r.get("helpers", 0))
    data += pack(len(values) + 1) + b"".join(values)
    data += pack(len(aggregates), *aggregates, len(tables) + 1)
    for family, erased, entries in tables:
        data += pack(family, erased, len(entries))
        for entry in entries:
            data += pack(*entry)
    return (pack(fit, edges, openings, limit, len(words)) +
            b"".join(pack(len(w)) + w for w in words[1:]) + data)


def probe(program, status=0, **kwargs):
    run = subprocess.run([program], input=request(**kwargs), capture_output=True, timeout=10)
    require(run.returncode == status, (run.returncode, run.stderr, kwargs))
    return run.stdout


VALUE = """leaf: (x: u32) -> (y: u32) =
    y = x + 1
end leaf
apply: (f: (x: u32) -> (y: u32), x: u32) -> (y: u32) =
    y = f(x)
end apply
public main: () -> (code: i32) =
    _ = apply(leaf, 7)
    code = 0
end main
"""

OPEN = """extern(c) labs: (value: i64) -> (result: i64)
down: (n: u32) -> (y: u32) =
    y = 0
    return when n == 0
    y = down(n - 1)
end down
public main: () -> (code: i32) =
    assembler.block("pushq %rax\\npopq %rax")
    _ = labs(3)
    _ = down(4)
    code = 0
end main
"""

RATIO = """mut seen: u32 = 7
ratio: (a: u32, b: u32) -> (q: u32) =
    q = a / b
end ratio
public main: () -> (code: i32) =
    seen = ratio(seen, seen + 1)
    code = 0
end main
"""

ERASED = """counter: type = concept (provider: type)
    total: (self: provider) -> (sum: u32)
end counter
tally: type = struct
    sum: u32
end tally
tally_total: (self: tally) -> (sum: u32) =
    sum = self.sum
end tally_total
tally is counter (total: tally_total)
erased: (item: any counter) -> (sum: u32) =
    sum = item.total()
end erased
mut held: tally = (sum: 3)
public main: () -> (code: i32) =
    _ = erased(any(addr held))
    code = 0
end main
"""

HANDLER = """import core/panic
mut memory: [2048]u8 = zeroed
mut saved: usize = 0
mut seen: i32 = 0
public panic_handler: (kind: panic.panic_kind, site: u32) -> noreturn =
    _ = kind
    _ = site
BODY
    loop do
    end loop
end panic_handler
fibre: (argument: usize) -> noreturn =
    seen = i32(argument)
    loop do
    end loop
end fibre
public main: () -> (code: i32) =
    saved = SETUP
    code = seen
end main
"""

SMALL = "    seen = 1"
LARGE = """    mut notes: [512]u8 = zeroed
    mut index: usize = 0
    while index < 512 do
        notes[index] = 7
        inc index
    end while
    seen = i32(notes[index - 1])"""
RECURSIVE = "    panic_handler(kind, site)"


def driver(refine, out, source, target, refused=False):
    (out / "main.ldn").write_text(source)
    for file in ("stack.json", "build.json", "out.s"):
        (out / file).unlink(missing_ok=True)
    link = ["--link=libc"] if target.startswith("linux") else []
    if target.endswith("x86-64"):
        link.append("--level=x86-64-v1")
    emit = "exe" if target.startswith("wasm32") else "asm"
    run = subprocess.run([*lane_refine.command(refine, "compile"), "--library=" + str(ROOT),
                          "--target=" + target, *link, "--optimize=none", "--specialize=off",
                          "--emit=" + emit, "--stack-report=stack.json", "--build-report=build.json",
                          "main.ldn", "-o", "out.s"], cwd=out, capture_output=True, timeout=30)
    if refused:
        require(run.returncode and b"error[L0508]" in run.stderr, (target, run.stderr))
        require(not (out / "stack.json").exists(), "unexpected rejected stack report")
        return run.stderr
    require(run.returncode == 0, (target, source, run.stderr))
    build = json.loads((out / "build.json").read_bytes())
    # Only item origins, names and backend statistics come from the build.
    # Call, address and panic facts below follow the source of each case.
    records = {r["item"]: r for r in build["build"]["routines"]}
    items = [dict(emitted=False) for _ in range(max(records))]
    for r in build["items"]:
        index = r["item"]
        if index <= len(items):
            line = source.count("\n", 0, r["first"]) + 1
            items[index - 1] = dict(r, line=line, emitted=index in records)
            items[index - 1].update(records.get(index, {}))
    args = {k: build["build"][k] for k in ("target", "level", "optimize", "specialize")}
    return dict(args, items=items), (out / "stack.json").read_bytes()


def compare(program, args, expected):
    got = probe(program, **args)
    if got != expected:
        raise AssertionError("".join(difflib.unified_diff(
            expected.decode().splitlines(True), got.decode().splitlines(True), "Ada", "Landin")))


def routine(args, name):
    return next(row for row in args["items"] if row.get("name") == "main." + name)


def parity(refine, out, program):
    targets = ("linux-x86-64", "linux-arm64", "linux-rv64", "darwin-arm64", "freebsd-x86-64",
               "freebsd-arm64", "cortex-m0", "rv32", "xtensa", "wasm32", "wasm32-wasi",
               "wasm32-browser")
    for target in targets:
        args, expected = driver(refine, out, VALUE, target)
        leaf, apply, main = (routine(args, s) for s in ("leaf", "apply", "main"))
        leaf.update(sig=1, panic=target.startswith(("linux", "freebsd", "darwin")))
        apply.update(code=[dict(op="other"), dict(op="indirect", operand=1, sig=1)])
        main.update(code=[dict(op="address", callee=leaf["item"]),
                          dict(op="direct", callee=apply["item"])])
        compare(program, args, expected)

    args, expected = driver(refine, out, OPEN, "linux-x86-64")
    labs, down, main = (routine(args, s) for s in ("labs", "down", "main"))
    labs.update(external=True)
    down.update(panic=True, code=[dict(op="direct", callee=down["item"], line=5, column=9)])
    main.update(code=[dict(op="assembly", text="pushq %rax\npopq %rax", line=8, column=5),
                      dict(op="direct", callee=labs["item"], line=9, column=9),
                      dict(op="direct", callee=down["item"])])
    compare(program, args, expected)

    args, expected = driver(refine, out, RATIO, "cortex-m0")
    ratio = routine(args, "ratio")
    ratio.update(helpers=1)
    routine(args, "main").update(code=[dict(op="direct", callee=ratio["item"])])
    compare(program, args, expected)
    args, expected = driver(refine, out, ERASED, "linux-x86-64")
    provider, erased, main = (routine(args, s) for s in ("tally_total", "erased", "main"))
    args["tables"] = [(1, True, [(provider["item"], 1)])]
    erased.update(code=[dict(op="other"), dict(op="project", operand=1, table=1, which=1),
                        dict(op="indirect", operand=2)])
    main.update(code=[dict(op="direct", callee=erased["item"])])
    compare(program, args, expected)

    for target in ("windows-x86-64", "windows-arm64"):
        # Windows always imports platform/windows. Compare its machine
        # and trap facts without projecting that separate runtime here.
        args, expected = driver(refine, out, VALUE, target)
        args["items"] = []
        require(probe(program, **args).splitlines()[:2] == expected.splitlines()[:2], target)
    print(f"Stack reports: {len(targets) + 3} byte comparisons on {len(targets)} targets"
          " and 2 Windows machine and trap comparisons")


def fit_cases(refine, out, program):
    setup = "compiler.stack_prepare(memory[0..<2048], fibre, 3)"
    for target in ("linux-x86-64", "linux-arm64", "linux-rv64", "cortex-m0"):
        for body in (SMALL, LARGE, RECURSIVE):
            source = HANDLER.replace("BODY", body)
            # Obtain the same handler's statistics without a prepared stack
            # first. The prepared program may be refused before writing them.
            args, expected = driver(refine, out, source.replace("SETUP", "0"), target)
            handler = routine(args, "panic_handler")
            args["handler"] = handler["item"]
            handler["panic"] = True  # includes the re-entry guard
            if body == RECURSIVE:
                handler["code"] = [dict(op="direct", callee=handler["item"], line=8, column=5)]
            routine(args, "fibre")["panic"] = True
            compare(program, args, expected)
            require(not probe(program, **args, fit=True), (target, "no prepared stack"))
            routine(args, "main")["code"] = [dict(op="prepare")]
            observed = probe(program, **args, fit=True)
            prepared = source.replace("SETUP", setup)
            if body == SMALL:
                driver(refine, out, prepared, target)
                require(not observed, (target, observed))
            else:
                diagnostic = driver(refine, out, prepared, target, refused=True)
                message, location = observed.split(b"\n")
                require(b"error[L0508]: " + message + b"\n" in diagnostic and
                        b"--> main.ldn:" + location + b"\n" in diagnostic,
                        (target, observed, diagnostic))
    print("Stack fit: 12 prepared and 12 unprepared Ada comparisons")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    lane_refine.argument(parser)
    parser.add_argument("output", type=Path, nargs="?")
    args = parser.parse_args()
    if args.output:
        args.output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=args.output) as directory:
        out = Path(directory).resolve()
        program = out / "probe"
        subprocess.run([*lane_refine.command(args.refine, "compile"), "--root=.", "--library=.",
                        "--link=libc", "compiler/landin/stack_reports_probe", "-o", program],
                       check=True, cwd=ROOT, timeout=300)
        parity(args.refine, out, program)
        fit_cases(args.refine, out, program)


if __name__ == "__main__":
    main()
