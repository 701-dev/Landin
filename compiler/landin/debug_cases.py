"""Hosted debug records from the private reader, including live GDB checks."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
import hashlib
from pathlib import Path
import re
import struct
import subprocess
import tempfile
import time

from abi_cases import FIXTURES, TARGETS
from inlining_cases import extra
from routine_cases import cases as routines
from static_cases import observe


CALL = """inc2: (n: i32) -> (result: i32) =
    y: i32 = n + 2
    result = y
end inc2
public main: () -> (r: i32) =
    x: i32 = 40
    r = inc2(x)
end main
"""
BRANCH = """choose: (a: i32, b: i32) -> (r: i32) =
    mut x: i32
    if a > b then
        x = a
    else
        x = b
    end if
    r = x
end choose
public main: () -> (r: i32) = choose(40, 42) end main
"""
RECORD = """pair: type = struct
    left: i32
    right: i32
end pair
base: i32 = 40
public main: () -> (r: i32) =
    mut p: pair
    p.left = base
    p.right = 2
    r = p.left + p.right
end main
"""
PROFILES = ("none", "size", "speed")


def cases(target, profile):
    yield "call", CALL
    yield "join", BRANCH
    yield "fields", RECORD
    arm = target.endswith("arm64")
    if profile == "none":
        yield "trap", CALL.replace("40", "2147483647")
    for name in ("assembly-saved-registers", "inline-copies-trap-in-place",
                 "r491-payload-alias-last-use"):
        yield name, (FIXTURES / "runtime" / name / "main.ldn").read_text()
    yield "recovery", next(src for name, src in extra() if name == "recover-atom-arg")
    for _, name, src, _ in routines(arm):
        if name == "spill":
            yield name, src.replace(" = r = ", " =\n    r = ")
        if name in ("packed-fields", "ops-slice", "variant-local-tag"):
            yield name, src
        if profile == "none" and name == "stack-switch-frames":
            yield name, src


SECTIONS = re.compile(rb"^\t(?:\.section (?:\.debug_abbrev|__DWARF,__debug_abbrev|\.debug\$S)"
                      rb"|\.set \S*debug_cv_next_)", re.M)
EDGE = re.compile(rb"^\S*?(\d+)_V(\d+)_trap_\w+:$", re.M)
SITE = re.compile(rb"^\S*debug_(begin|value|trap)_(\d+)_(\d+):$")
ROW = (b"\t.loc ", b"\t.cv_loc ")
DIRECTIVES = (b"\t.cfi_", b"\t.seh_", b"\t.cv_func_id ", b"\t.cv_inline_site_id ",
              b"\t.cv_file ", b"\t.file ")


def edges(text):
    """The optimized selector owns hard trap placement, even without debugging."""
    ids = sorted({(int(i), int(v)) for i, v in EDGE.findall(text)})
    return struct.pack(">H", len(ids)) + b"".join(struct.pack(">HI", *p) for p in ids)


def split(text):
    match = SECTIONS.search(text)
    if not match:
        raise ValueError("no debug sections")
    return text[:match.start()], text[match.start():]


def bind(machine, projection):
    """Keep optimized instruction positions fixed, as in the static comparison.

    Only actual instructions take rows. Rebind them by IR item and value,
    including trap edges. Check file identities, inline sites and every unwind directive in order.
    """
    plan, sections = split(projection)
    body, _ = split(machine)
    rows = {}
    directives = []
    for line in plan.splitlines(keepends=True):
        if site := SITE.match(line):
            key = site.groups()[1:]
        elif line.startswith(ROW):
            rows[key] = line
        elif line.startswith(DIRECTIVES):
            directives.append(line)
    out = bytearray()
    for line in body.splitlines(keepends=True):
        if site := SITE.match(line):
            key = site.groups()[1:]
        elif line.startswith(ROW):
            line = rows[key]
        elif line.startswith(DIRECTIVES):
            line = directives.pop(0)
        out.extend(line)
    if directives:
        raise ValueError("unused frame or inline records")
    return bytes(out) + sections


@contextmanager
def inferior(program, arm):
    if not arm:
        yield ["run"]
        return
    with tempfile.TemporaryDirectory() as tmp:
        sock = Path(tmp) / "gdb.sock"
        guest = subprocess.Popen(["qemu-aarch64", "-g", sock, program])
        try:
            until = time.monotonic() + 10
            while not sock.exists():
                if guest.poll() is not None or time.monotonic() >= until:
                    raise RuntimeError(f"QEMU failed to start {program}")
                time.sleep(0.02)
            yield [f"target remote {sock}", "continue"]
        finally:
            if guest.poll() is None:
                guest.kill()
            guest.wait()


def session(directory, arm, case, profile):
    program = directory / "program"
    driver = "aarch64-linux-gnu-gcc" if arm else "gcc"
    subprocess.run([driver, "-no-pie", directory / "landin.o", "-o", program],
                   check=True, timeout=30)
    script = directory / "session.gdb"
    with inferior(program, arm) as start:
        commands = ["set confirm off", "set pagination off", "set debuginfod enabled off"]
        if case == "trap":
            required = [b"SIGTRAP" if arm else b"SIGILL", b"#0", b"inc2", b"#1", b"main"]
            commands.extend([*start, "bt", "up", "print x"])
            required.append(b"= 2147483647")
        else:
            spill = case == "spill"
            commands.extend(["break entry/main.ldn:" + ("2" if spill else "3"),
                             *start, "bt", "print a19" if spill else "print y", "continue"])
            required = [b"Breakpoint 1,", b"pressure" if spill else b"inc2",
                        b"= 4\n" if spill else b"= 42\n", b"exited with code 052"]
            required.extend([b"#1", b"main"])
            if case == "call":
                required.append(b"n=<optimized out>" if profile == "speed" else b"n=40")
        script.write_text("\n".join(commands) + "\n")
        log = directory / "session.log"
        with log.open("wb") as stream:
            subprocess.run(["gdb-multiarch" if arm else "gdb", "-q", "-nx", "--batch",
                            "-x", script, program], cwd=directory, stdout=stream,
                           stderr=subprocess.STDOUT, check=True, timeout=40)
        text = log.read_bytes()
        for token in required:
            if token not in text:
                raise ValueError(f"{log}: missing {token!r}")


def compare(reference, programs, output, host, frame, run):
    def check(request):
        target, profile, name, source = request
        directory = output / f"debug-{target}-{profile}-{name}"
        (directory / "entry").mkdir(parents=True)
        (directory / "entry/main.ldn").write_text(source)
        tag = 64822 - 3 * TARGETS.index(target) - PROFILES.index(profile)
        data = tag.to_bytes(2, "big") + frame(host(source))
        manifest, _, expected = run([reference], directory / "ada", data).partition(b"\n\n")
        if not manifest.startswith(b" 0\n") or not SECTIONS.search(expected):
            raise ValueError(f"{directory}: Ada rejected the project")
        (directory / "expected.s").write_bytes(expected)
        if profile != "none":
            data += edges(expected)
        (directory / "request").write_bytes(data)
        previous = None
        for label, command in programs.items():
            reply = run(command, directory / label, data)
            if previous is not None and reply != previous:
                raise ValueError(f"{directory}: readers disagree at {label}")
            previous = reply
        records, _, text = previous.partition(b"\n\n")
        for a, b in zip(manifest.splitlines(), records.splitlines(), strict=True):
            if a.split() != b.split()[:3]:
                raise ValueError(f"{directory}: routine list differs")
        actual = text if profile == "none" else bind(expected, text)
        (directory / "actual.s").write_bytes(actual)
        if expected != actual:
            raise ValueError(f"{directory}: assembly differs")
        left = observe(target, expected, directory / "ada")
        right = observe(target, actual, directory / "landin")
        if left != right:
            raise ValueError(f"{directory}: object differs")
        run_gdb = target.startswith("linux") and (name == "call" or
                   (profile == "none" and name in ("trap", "spill")))
        if run_gdb:
            session(directory, target.endswith("arm64"), name, profile)
        return actual, run_gdb

    requests = [(target, profile, name, source) for target in TARGETS for profile in PROFILES
                for name, source in cases(target, profile)]
    digest = hashlib.sha256()
    sessions = 0
    with ThreadPoolExecutor(max_workers=4) as pool:
        for unit, tested in pool.map(check, requests):
            digest.update(unit)
            sessions += tested
    print(len(requests), "hosted debug units", sessions, "GDB sessions", digest.hexdigest())
