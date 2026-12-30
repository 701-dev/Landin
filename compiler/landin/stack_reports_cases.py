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

    hosted = target not in ("cortex-m0", "rv32", "xtensa", "wasm32", "synthetic-32")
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

SWITCH = """mut main_saved: usize = 0
mut fibre_saved: usize = 0
mut backing: [2048]u8 = zeroed
fibre: (argument: usize) -> noreturn =
    _ = argument
    compiler.stack_switch(addr fibre_saved, main_saved)
    compiler.unreachable()
end fibre
public main: () -> (code: i32) =
    fibre_saved = compiler.stack_prepare(backing[0..<2048], fibre, 0)
    compiler.stack_switch(addr main_saved, fibre_saved)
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


def windows_startup(args, main):
    # The driver links the real platform/windows even for assembly. Its
    # startup routines make direct calls only. Describe the graph here
    # and locate the foreign calls in the library at their current lines.
    rows = {r["name"].removeprefix("platform.windows."): r for r in args["items"]
            if r.get("name", "").startswith("platform.windows.")}
    calls = {
        "host_length": "leading trailing",
        "to_host": "leading trailing",
        "split": "unit_at blank",
        "taken": "virtual_alloc exit_process",
        "vector": "host_length taken bytes_at to_host",
        "read_start": ("command_line split taken vector environment_strings unit_at "
                       "units_at vector free_environment_strings"),
        "_landin_start": "check_level read_start keep_root program_main exit_process",
        "_landin_host_initialize_command_line": "read_start keep_root",
    }
    main.update(link="main", exported=True)
    rows["program_main"]["link"] = "main"
    for name, row in rows.items():
        if not row["emitted"]:
            row["external"] = True
            continue
        file = "windows"
        if name == "check_level":
            file = "level"
        elif name in ("leading", "trailing", "to_host", "host_length"):
            file = "wide"
        path = f"platform/windows/{file}.ldn"
        source = (ROOT / path).read_bytes()

        def origin(at):
            return dict(file=path, line=source.count(b"\n", 0, at) + 1,
                        column=at - source.rfind(b"\n", 0, at))

        row.update(origin(row["first"]))
        row["panic"] = name not in ("check_level", "leading", "trailing", "blank",
                                    "_landin_host_initialize_command_line")
        row["code"] = []
        for dest in calls.get(name, "").split():
            at = source.index(dest.encode() + b"(", row["first"], row["last"])
            row["code"].append(dict(op="direct", callee=rows[dest]["item"], **origin(at)))


def parity(refine, out, program):
    targets = ("linux-x86-64", "linux-arm64", "linux-rv64", "darwin-arm64", "freebsd-x86-64",
               "freebsd-arm64", "cortex-m0", "rv32", "xtensa", "wasm32", "wasm32-wasi",
               "wasm32-browser", "windows-x86-64", "windows-arm64")
    for target in targets:
        args, expected = driver(refine, out, VALUE, target)
        leaf, apply, main = (routine(args, s) for s in ("leaf", "apply", "main"))
        leaf.update(sig=1, panic=target.startswith(("linux", "freebsd", "darwin", "windows")))
        apply.update(code=[dict(op="other"), dict(op="indirect", operand=1, sig=1)])
        main.update(code=[dict(op="address", callee=leaf["item"]),
                          dict(op="direct", callee=apply["item"])])
        if target.startswith("windows"):
            windows_startup(args, main)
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

    switches = ("linux-x86-64", "linux-arm64", "linux-rv64", "darwin-arm64", "cortex-m0")
    for target in switches:
        args, expected = driver(refine, out, SWITCH, target)
        fibre, main = (routine(args, s) for s in ("fibre", "main"))
        fibre.update(panic=target != "cortex-m0", code=[dict(op="switch")])
        main.update(panic=target != "cortex-m0", code=[dict(op="address", callee=fibre["item"]),
                                                       dict(op="prepare"), dict(op="switch")])
        compare(program, args, expected)

    print(f"Stack reports: {len(targets) + len(switches) + 3} byte comparisons on {len(targets)} targets")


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
    print("Stack fit: 12 handler reports, 12 prepared and 12 unprepared Ada comparisons")


def controls(program):
    # Suppress only intra-component edges for depth. Reachability still
    # crosses them and exposes all recursion sites after ordinary openings.
    cycle = [
        dict(name="root", stack_bytes=8, code=[dict(op="direct", callee=2)]),
        dict(name="left", stack_bytes=16, code=[dict(op="direct", callee=3),
                                                dict(op="direct", callee=4)]),
        dict(name="right", stack_bytes=24, helpers=1, code=[dict(op="direct", callee=2),
                                                           dict(op="switch")]),
        dict(name="leaf", stack_bytes=32, naked=True),
    ]
    doc = json.loads(probe(program, items=cycle))
    require([e["kind"] for e in doc["openings"]] ==
            ["helper", "assembly", "recursion", "recursion"], doc)
    root, left, right, leaf = doc["routines"]
    require(root["path"] == ["root", "left", "leaf"] and root["depth_bytes"] == 56, root)
    require(right["path"] == ["right", "(switch)"] and right["depth_bytes"] == 88, right)
    require(all(r["openings"] == [1, 2, 3, 4] for r in (root, left, right)), doc)
    require(leaf["openings"] == [2], leaf)
    for capacity in (dict(edges=3), dict(openings=3), dict(limit=1)):
        require(not probe(program, items=cycle, status=2, **capacity), capacity)

    # Stable ties, startup calls, shared bodies and external link aliases.
    linked = [
        dict(name="start", code=[dict(op="direct", callee=2), dict(op="switch")]),
        dict(name="decl", link="foo", external=True, emitted=False),
        dict(name="def", link="foo", exported=True, shared_with=4),
        dict(name="init", stack_bytes=64, frame_bytes=48),
        dict(name="check", stack_bytes=64),
    ]
    doc = json.loads(probe(program, items=linked, main=1, initializer=4, check=5))
    start, body = doc["routines"][:2]
    require(start["path"] == ["start", "def"] and start["depth_bytes"] == 112, start)
    require(body["frame_bytes"] == 48 and body["stack_bytes"] == 64, body)
    linked[4]["stack_bytes"] = 80
    doc = json.loads(probe(program, items=linked, main=1, initializer=4, check=5))
    require(doc["routines"][0]["path"] == ["start", "check"], doc)

    # A constant projection calls precisely that entry. A nonconstant
    # one takes its family's column. A function value takes all agreeing
    # exposures, including a projected entry with its dispatch signature.
    tables = [(1, False, [(4, 1)]), (1, False, [(5, 1)]), (1, True, [(6, 2)])]
    items = [
        dict(name="constant", code=[dict(op="table", table=1),
                                    dict(op="project", operand=1, table=2, which=1),
                                    dict(op="indirect", operand=2)]),
        dict(name="family", code=[dict(op="other"), dict(op="project", operand=1, table=1,
                                                         which=1), dict(op="indirect", operand=2)]),
        dict(name="projected", code=[dict(op="other"), dict(op="indirect", operand=1, sig=2)]),
        dict(name="first", stack_bytes=10),
        dict(name="second", stack_bytes=20),
        dict(name="erased", stack_bytes=30),
        dict(name="image", stack_bytes=40, sig=3),
        dict(name="aggregate", code=[dict(op="other"), dict(op="indirect", operand=1, sig=3)]),
    ]
    doc = json.loads(probe(program, items=items, tables=tables, aggregates=[7]))
    rows = doc["routines"]
    require([rows[i]["path"][-1] for i in (0, 1, 2, 7)] ==
            ["first", "second", "erased", "image"], doc)
    require(all(r["address_taken"] for r in rows[3:6]) and not rows[6]["address_taken"], doc)

    code = [dict(op="code"), dict(op="store", slot=1, operand=1), dict(op="load", slot=1),
            dict(op="indirect", operand=3, sig=1), dict(op="indirect", operand=3, sig=1, c=True),
            dict(op="project", operand=3, table=1, which=1), dict(op="indirect", operand=6),
            dict(op="project", operand=3, table=2, which=1), dict(op="indirect", operand=8),
            dict(op="other"), dict(op="indirect", operand=10, sig=1, c=True),
            dict(op="assembly", text="callable.label"), dict(op="assembly", text="RSP_1 sp.x"),
            dict(op="assembly", text="mov %RsP, %rax")]
    doc = json.loads(probe(program, items=[dict(name="unknown", code=code)],
                           tables=[(0, True, []), (0, False, [])]))
    require([o["kind"] for o in doc["openings"]] ==
            ["foreign", "foreign", "any", "evidence", "function value", "assembly", "assembly"], doc)

    # At exactly the margin a handler fits. One byte further it fails.
    handler = dict(name="panic", line=4, stack_bytes=488, code=[dict(op="prepare")])
    fit = dict(items=[handler], handler=1, fit=True)
    require(not probe(program, **fit), "exact margin")
    handler["stack_bytes"] += 1
    require(b"needs 641 bytes" in probe(program, **fit), "one byte over")
    require(not probe(program, target="wasm32-browser", **fit), "separate browser stack")
    handler["code"].extend([dict(op="direct", callee=1), dict(op="direct", callee=1)])
    require(probe(program, **fit).endswith(b"and one more (D474)\n4:1"), "fallback origin")
    handler["helpers"] = 1
    require(probe(program, **fit).endswith(b"and 2 more (D474)\n4:1"), "opening precedence")
    doc = json.loads(probe(program, items=[dict(name="switch", code=[dict(op="switch")])],
                           target="cortex-m0", fp=True))
    require((doc["switch_bytes"], doc["margin_bytes"], doc["handler_entry_bytes"]) ==
            (120, 528, 260), doc)
    doc = json.loads(probe(program, items=[dict(name="caller", panic=True, code=[dict(op="prepare")])],
                           target="darwin-arm64"))
    require(doc["trap"]["foreign_write"] and doc["trap"]["closed"] and
            doc["routines"][0]["closed"], doc)
    doc = json.loads(probe(program, items=[], target="synthetic-32"))
    require(doc["margin_bytes"] == 0 and doc["switch_bytes"] == 0 and not doc["routines"], doc)
    encoded = probe(program, items=[dict(name=b'bad\xff"\n\x1a', line=1, file="α.ldn")])
    require(b'bad\\ufffd\\"\\n\\u001a' in encoded and "α.ldn".encode() in encoded, encoded)
    print("Stack controls: components, fanout, aliases, limits, margin, target facts and escaping")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    lane_refine.argument(parser)
    parser.add_argument("output", type=Path, nargs="?")
    args = parser.parse_args()
    if args.output:
        args.output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=args.output) as directory:
        out = Path(directory).resolve()
        for mode in ("none", "size", "speed"):
            program = out / mode
            subprocess.run([*lane_refine.command(args.refine, "compile"), "--root=.", "--library=.",
                            "--link=libc", "--optimize=" + mode, "compiler/landin/stack_reports_probe",
                            "-o", program], check=True, cwd=ROOT, timeout=300)
            print(f"Stack probe compiled with --optimize={mode}", flush=True)
            parity(args.refine, out, program)
            fit_cases(args.refine, out, program)
            controls(program)


if __name__ == "__main__":
    main()
