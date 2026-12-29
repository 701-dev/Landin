"""Link and run complete RV64 units from the private verified-IR readers."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
from pathlib import Path
import resource
import runpy
import signal
import subprocess
import tempfile
from types import SimpleNamespace

from abi_cases import FIXTURES
import pipeline
import rv_reference


# Use the lane's own source, stop and backtrace oracles. The lane normally
# takes executables from the driver. Here only the private reader supplies them.
LANE = runpy.run_path(str(FIXTURES.parent / "rv64/check.py"))
PROFILES = (("none", "off"), ("size", "auto"), ("speed", "auto"), ("size", "off"))
HANDLERS = ("stack-exhausted-reaches-the-handler", "stack-frame-past-limit-traps",
            "stack-frame-past-address-zero-traps")
TRAPS = {
    "panic-require-reports-its-caller": "main.ldn:17:5: trap: unreachable",
    "checked-overflow-traps": "main.ldn:6:9: trap: overflow",
    "computed-array-index-traps": "main.ldn:4:9: trap: out_of_range",
    "float-to-bool-invalid-traps": "main.ldn:2:14: trap: bad_conversion",
    "compiler-unreachable-in-unchecked-traps": "main.ldn:8:13: trap: unreachable",
    "stack-prepare-too-small-traps": "main.ldn:15:18: trap: stack_exhausted",
}
STARTUP = {
    "hooks": r"""mut result: i32 = 0
public extern(c) link(symbol: "_landin_host_check_level") check_level: () -> none =
    result = 41
end check_level
public extern(c) _landin_host_initialize_arguments:
    (count: i32, escaping values: ptr ptr u8, escaping environment: ptr ptr u8) -> none =
    if usize(values) <> 0 and usize(environment) <> 0 then
        result = result + count
    end if
end _landin_host_initialize_arguments
public main: () -> (code: i32) = code = result end main
""",
    "process": r"""public extern(naked) _landin_start: () -> none =
    assembler.block("li x8, 0\nli ra, 0\nandi sp, sp, -16\ncall main\nli a7, 93\necall")
end _landin_start
public main: () -> (code: i32) = code = 42 end main
""",
}
SWITCH = "stack-switch-frames"
CC = "riscv64-linux-gnu-gcc"


def cases():
    if set(PROFILES) != set(LANE["PROFILES"]):
        raise ValueError("update RV64 hosted profile coverage")
    for cpu in range(6):
        for profile in range(len(PROFILES)):
            for name in sorted(LANE["ISA_REQUIRED"]):
                yield cpu, profile, name, False
            for name in sorted(LANE["ABI_REQUIRED"]):
                yield cpu, profile, name, False
            for name in ("debug", SWITCH, *STARTUP, *HANDLERS):
                yield cpu, profile, name, True
            for name in TRAPS:
                yield cpu, profile, name, profile % 2 == 0
            if cpu == 0:
                for name in ("assembly-operands", "stack-switch-round-trip"):
                    yield cpu, profile, name, True


def command(directory, *args, data=b""):
    return subprocess.run(args, cwd=directory, input=data, stdout=subprocess.PIPE,
                          check=True, timeout=60).stdout


def link(directory, assembly, level, peers, flags, debug):
    # The linker writes input paths in the map. Give the two independent
    # links the same relative names so no output needs normalizing.
    directory.mkdir()
    (directory / "program.s").write_bytes(assembly)
    command(directory, "riscv64-linux-gnu-as", "-march=" + level, "-mabi=lp64d",
            "--fatal-warnings", "-o", "program.o", "-", data=assembly)
    command(directory, CC, "-no-pie", "-march=" + level, "-mabi=lp64d",
            "-Wl,-Map=program.map", "program.o", *peers, *flags, "-o", "program")
    size = command(directory, "riscv64-linux-gnu-size", "-A", "program")
    (directory / "size").write_bytes(size)
    if b".text" not in size or b".text.landin_routine_" not in (directory / "program.map").read_bytes():
        raise ValueError(f"{directory}: missing program text")
    if debug:
        sections = command(directory, "riscv64-linux-gnu-readelf", "-W",
                           "--debug-dump=info,decodedline,loc,frames", "program")
        if not all(key in sections for key in (b"DW_TAG_subprogram", b".debug_line", b".debug_frame")):
            raise ValueError(f"{directory}: incomplete DWARF")
        (directory / "dwarf").write_bytes(sections)


def execute(directory, status, expected, report):
    program = directory / "landin/program"
    job = subprocess.run(["qemu-riscv64", "-cpu", "max,xtheadba=true", program],
                         cwd=directory, capture_output=True, timeout=30)
    (directory / "stdout").write_bytes(job.stdout)
    (directory / "stderr").write_bytes(job.stderr)
    (directory / "status").write_text(str(job.returncode) + "\n")
    if job.returncode != status or job.stdout != expected:
        raise ValueError(f"{directory}: expected {status}, got {job.returncode}, "
                         f"stdout {job.stdout!r}, stderr {job.stderr!r}")
    if report and job.stderr.splitlines()[:1] != [report.encode()]:
        raise ValueError(f"{directory}: missing {report!r} in {job.stderr!r}")


def session(directory, name, profile, source):
    label = "-".join(["switch" if name == SWITCH else "debug", *PROFILES[profile]])
    result = {"label": label}
    if name == SWITCH:
        symbols = command(directory, "riscv64-linux-gnu-nm", "-S", "landin/program")
        result["switch"] = LANE["switch_frames"].symbol_extent(symbols.decode())
    else:
        result["lines"] = {
            needle: next(i for i, line in enumerate(source.splitlines(), 1) if needle in line)
            for needle in ("result = local + 1", "result = step(local)", "result = ready", "result = 0")
        }
    # Keep QEMU's Unix socket below the kernel pathname limit even in a
    # deeply nested output tree. Retain the session and script on success.
    with tempfile.TemporaryDirectory() as temp:
        path = Path(temp)
        (path / "bundle").mkdir()
        (path / "bundle" / label).symlink_to(directory / "landin/program")
        args = SimpleNamespace(output=path, gdb="gdb-multiarch", qemu="qemu-riscv64")
        try:
            LANE["debugger"](args, {"source_root": str(FIXTURES.parents[2]), "results": [result]})
        finally:
            for file in path.glob(label + "*"):
                (directory / file.name).write_bytes(file.read_bytes())


def check(task, observer, programs, output, host, frame, run):
    cpu, profile, name, debug = task
    level = rv_reference.LEVELS[cpu]
    directory = output / "-".join([level, *PROFILES[profile], name])
    directory.mkdir()
    status, expected, peers, flags = 42, b"", [], []
    if name == "debug":
        source = (FIXTURES.parent / "rv64/debug.ldn").read_text()
        entry = "compiler/tests/rv64"
        files = [(k.replace(b"/main.ldn", b"/debug.ldn"), v)
                 for k, v in host(source, entry=entry)]
    elif name in STARTUP:
        source = STARTUP[name]
        files = host(source)
        if name == "process":
            flags = ["-nostdlib", "-static", "-Wl,-e,_landin_start"]
    else:
        base = FIXTURES / ("abi" if name in LANE["ABI_REQUIRED"] else "runtime") / name
        meta = LANE["metadata"](base / "fixture.meta")
        if not meta.applies_to("linux-rv64"):
            raise ValueError(f"{base}: not an RV64 fixture")
        source = (base / meta["program"]).read_text()
        root = FIXTURES.parents[2]
        libraries = {}
        if name in HANDLERS or name == "panic-require-reports-its-caller":
            path = "core/panic/panic.ldn"
            libraries["root/" + path] = (root / path).read_text()
        files = host(source, libraries, entry=str(base.relative_to(root)))
        status = -signal.SIGILL if meta.traps else meta.status_at(level)
        if name == "rv64-feature-fact" and cpu == 3:
            status = 43  # Also present on the combined Zba/XTheadBa level.
        expected = meta.run_expected(base) or b""
        flags = meta.c_args_for("linux-rv64")
        for i, peer in enumerate(meta.c_sources):
            obj = f"peer-{i}.o"
            command(directory, CC, "-O2", "-std=c11", "-Wall", "-Wextra", "-Werror",
                    "-march=rv64gc", "-mabi=lp64d", "-c", base / peer, "-o", obj)
            peers.append("../" + obj)
        if name in LANE["ABI_REQUIRED"] and not peers:
            raise ValueError(f"{name}: missing C peer")
    tag = 64243 - cpu * 8 - 4 * debug - profile
    data = tag.to_bytes(2, "big") + frame(files)
    (directory / "request").write_bytes(data)
    ada = run([observer], directory / "reference", data)
    trace, _, assembly = ada.partition(b"\n\n")
    rows = pipeline.records(trace)
    frames = [r for r in rows if r[0] == 84]
    if rows[:2] != [[0], [27]] or not assembly or not frames:
        raise ValueError(f"{directory}: missing verified, emitted program")
    if name in HANDLERS and (b"call panic_handler" not in assembly
                             or b"landin_trap_report" in assembly):
        raise ValueError(f"{directory}: missing selected panic handler")
    if name == "rv64-indexed-address":
        operation = {1: b"sh3add", 2: b"th.addsl", 3: b"sh3add"}.get(cpu, b"slli")
        if b"\t" + operation + b" " not in assembly.split(b".size", 1)[0]:
            raise ValueError(f"{directory}: wrong indexed address for {level}")
    if name == "process" and (b".cfi_undefined ra" not in assembly or any(frames[0][2:-1])):
        raise ValueError(f"{directory}: unexpected frame at process entry")
    for label, reader in programs.items():
        actual = run(reader, directory / label, data)
        if actual != ada:
            raise ValueError(f"{directory / label} differs from Ada")
    for side, reply in (("ada", ada), ("landin", actual)):
        records, _, text = reply.partition(b"\n\n")
        link(directory / side, text, level, peers, flags, debug)
        stack = [r for r in pipeline.records(records) if r[0] == 84]
        (directory / side / "stack").write_text("".join(
            f"{r[1]} frame {r[6]} outgoing {r[7]} stack {65536*r[8]+r[9]}\n" for r in stack))
    for file in ["program.o", "program", "program.map", "size", "stack"] + (["dwarf"] if debug else []):
        if (directory / "ada" / file).read_bytes() != (directory / "landin" / file).read_bytes():
            raise ValueError(f"{directory}: different {file}")
    execute(directory, status, expected, TRAPS.get(name))
    debugger = name in ("debug", SWITCH)
    if debugger:
        session(directory, name, profile, source)
    return ((directory / "landin/program").read_bytes(),
            Counter(images=1, frames=len(frames), debug=int(debug), gdb=int(debugger),
                    abi=int(bool(peers)), traps=int(name in TRAPS), handlers=int(name in HANDLERS)))


def compare(reference, programs, output, host, frame, run):
    observer = rv_reference.build(output / "rv-hosted-observer", reference)
    digest = hashlib.sha256()
    total = Counter()
    soft, hard = resource.getrlimit(resource.RLIMIT_CORE)
    resource.setrlimit(resource.RLIMIT_CORE, (0, hard))
    try:
        with ThreadPoolExecutor(max_workers=4) as pool:
            jobs = pool.map(lambda task: check(task, observer, programs, output, host, frame, run),
                            cases())
            for image, counts in jobs:
                total.update(counts)
                digest.update(image)
    finally:
        resource.setrlimit(resource.RLIMIT_CORE, (soft, hard))
    print("RV64 hosted", dict(total), digest.hexdigest())
