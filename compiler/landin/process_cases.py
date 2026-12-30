"""Compare child supervision, channels and resource samples on Linux."""
import argparse
import fcntl
import os
from pathlib import Path
import subprocess
import time
import tempfile

from files_cases import PLATFORM, ROOT, require

PROBE = ROOT / "compiler/landin/process_probe"
WRAPPED = ["landin_" + name for name in (
    "tool_capture", "tool_capture_read", "tool_capture_close",
    "tool_wait_reserved", "tool_stop", "resource_usage", "allocated_bytes",
    "channel_pending", "channel_read", "channel_write")]


def build(refine, out):
    def cc(*args):
        subprocess.run(["cc", "-O2", *args], cwd=out, check=True)

    cc(PROBE / "child.c", "-o", "child")
    # Both probes interpose the same failures at the C interface. Use
    # ld --wrap for Ada's existing library and rename the definitions
    # when compiling the standalone platform objects for Landin.
    cc("-c", PROBE / "faults.c", "-o", "ada_faults.o",
       *(f"-D{name}=__wrap_{name}" for name in WRAPPED),
       *(f"-Dreal_{name}=__real_{name}" for name in WRAPPED))
    reference = out / "reference"
    subprocess.run(["gprbuild", "-p", "-P", "compiler/landin/reference.gpr",
                    "process_reference.adb", "-largs", out / "ada_faults.o", "-llandin",
                    *("-Wl,--wrap=" + name for name in WRAPPED)],
                   cwd=ROOT, check=True, env=os.environ | {"REFERENCE_OUTPUT": str(reference)})
    sources = [PLATFORM / f"landin_{name}.c" for name in
               ("file_identity", "format_replace", "executable", "publication", "tool_process",
                "channel", "resource_usage")]
    cc("-c", *sources, *(f"-D{name}=real_{name}" for name in WRAPPED))
    cc("-c", PROBE / "faults.c")
    subprocess.run(["ar", "rcs", "libhostfiles.a", "faults.o",
                    *(p.with_suffix(".o").name for p in sources)], cwd=out, check=True)
    programs = {"ada": reference / "process_reference"}
    for mode in ("none", "size", "speed"):
        programs[mode] = out / mode
        subprocess.run([refine, "compile", "--root=.", "--library=.", "--link=libc",
                        "--optimize=" + mode, "-L", out, "compiler/landin/process_probe",
                        "-o", programs[mode]], cwd=ROOT, check=True, timeout=300)
    return programs


def run(program, root, env, mode, fault, out):
    name = f"{mode}.{fault}.{program.name}"
    argv = [out / "child", "ignore-child", program] if mode == "ignored" else [program, mode]
    result = subprocess.run(argv, cwd=root, env=env | {"FAULT": fault},
                            restore_signals=fault != "ignore-pipe",
                            input=b"in\0!", capture_output=True, timeout=10)
    (out / (name + ".out")).write_bytes(result.stdout)
    (out / (name + ".err")).write_bytes(result.stderr)
    require(result.returncode == 0, (name, result.returncode, result.stderr, result.stdout[:300]))
    if mode in ("timeout", "cancel"):
        with (root / "held").open() as handle:
            # Even a descendant still holding the descriptor keeps this locked.
            # A killed descendant may not yet have been scheduled to exit.
            # The child's own five-second alarm bounds a missed group kill.
            start = time.monotonic()
            fcntl.flock(handle, fcntl.LOCK_EX)
            require(time.monotonic() - start < 2, (name, "descendant survived"))
        (root / "held").unlink()
    require(sorted(os.listdir(root)) == ["absent", "bin", "input", "other"], name)
    return result.stdout, result.stderr


def compare(programs, out):
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        root = Path(tmp)
        for directory in ("bin", "other"):
            (root / directory).mkdir()
        for name in ("bin/child", "bin/x86_64-linux-gnu-gcc", "other/gcc",
                     "bin/refine-z", "other/refine-z", "other/refine-a", "absent"):
            (root / name).symlink_to(out / "child")
        (root / "bin/refine-broken").symlink_to("nowhere")
        (root / "bin/refine-dir").mkdir()
        (root / "bin/refine-file").touch()
        (root / "bin/bad").write_bytes(b"#!missing-interpreter\n")
        (root / "bin/bad").chmod(0o700)
        (root / "input").write_bytes(b"file\0!")
        env = {"TMPDIR": tmp, "LC_ALL": "C", "KEEP": "yes", "BLANK": "",
               "PATH": ":./bin::other:", "LANDIN_REFINE": "old",
               "NIX_DONT_SET_RPATH_x86_64_unknown_linux_gnu": "old"}
        child = b"child|yes||old|old|-|:./bin::other:\n"
        normal = b"\0\0\x11\0\0"
        split = b"out\0!\xfferr\0!"
        signaled = b"\0\1\0\0\0\xff"
        cases = {
            "resolve": bytes(5) + os.fsencode(root / "bin/child") + b"\xff",
            "list": bytes(5) + b"other/refine-a\0./bin/refine-z\0\xff",
            "merged": normal + child + b"err\0!out\0!\xff",
            "private": normal + child + split,
            "input": normal + b"file\0!" + child + split,
            "exact": normal + b"child|yes||-|-|a=b|-\n" + split,
            "empty": normal + b"child|-|-|-|-|-|-\n" + split,
            "driver": normal + b"x86_64-linux-gnu-gcc|yes||old|1|-|:./bin::other:\n" + split,
            "description": normal + child.replace(b"|old|old", b"|-|old") + split,
            "signal": signaled,
            "pipe": signaled,
            "ignored": (b"\2" + bytes(4) + b"SIGCHLD is ignored; start refine with SIGCHLD set to its default"
                        b" disposition so child exit status remains waitable; could not run tool: child\xff"),
            "attached": b"in\0!" + child + b"out\0!" + normal + b"\xff",
            "command": child.replace(b"|old|old", b"|new|old") + b"out\0!" + normal + b"\xff",
            "attached-signal": b"\0\1\0\x0f\0SIGTERM\xff",
            "forward": b"\0\1\0\x0f\0SIGTERM\xff",
            "timeout": b"\0\2\0\0\0landin: child ran longer than the limit of 0.250000000 seconds and was stopped\n\xff",
            "cancel": b"\0\1\0\0\x0frefine: command cancelled; tool stopped: child\n\xff",
            "before": b"\0\1\0\0\x0frefine: command cancelled before starting child\n\xff",
            "missing": b"\1" + bytes(4) + b"tool not found on PATH: absent\xff",
            "bad-exec": b"\2" + bytes(4) + b"could not run tool: bad\xff",
            "bad-input": b"\2" + bytes(4) + b"could not open standard input: none\xff",
            "nul": b"\2" + bytes(4) + b"a tool argument holds a NUL byte, which no program can be given: child\xff",
            "large": bytes(70006) + b"\xff",
            "channel": b"in\0!",
            "meter": b"sample",
        }
        tests = [(mode, "", expected) for mode, expected in cases.items()]
        tests.append(("pipe", "ignore-pipe", normal + child + split))
        tests.extend((mode, mode, b"sample" if mode == "counts" else b"unavailable")
                     for mode in ("counts", "meter", "allocated"))
        for fault in ("poll", "input", "write", "log"):
            tests.append(("channel", fault, (b"in\0!" if fault == "log" else b"") + b"unavailable"))
        for fault in ("second", "wait", "reaped", "read", "close", "both", "twoclose"):
            tests.append(("fault", fault, None))
        for mode, fault, expected in tests:
            reference = None
            for tag, program in programs.items():
                answer = run(program, root, env, mode, fault, out)
                if reference is None:
                    reference = answer
                    if expected is not None:
                        stderr = {"channel": b"line\n", "attached": b"err\0!",
                                  "command": b"err\0!"}.get(mode, b"") if not fault else b""
                        require(answer == (expected, stderr), (mode, fault, answer[0][:300], answer[1]))
                    else:
                        require(answer[0].startswith(b"\2" + bytes(4)) and not answer[1], answer)
                        if fault == "twoclose":
                            require(answer[0].count(b"injected close") == 2, answer)
                        if fault == "both":
                            require(b"read retained" in answer[0] and b"cleanup:" in answer[0]
                                    and b"injected close" in answer[0], answer)
                require(answer == reference, (mode, fault, tag, reference[0][:300], answer[0][:300], answer[1]))
        for tag, program in programs.items():
            if tag != "ada":
                require(run(program, root, env, "short", "", out) == (b"\3" + bytes(4) + b"\xff", b""), tag)
        print(len(tests), "cases matched Ada at none, size and speed; short buffers released")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("refine", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    out = args.output.resolve()
    out.mkdir(parents=True)
    compare(build(args.refine.resolve(), out), out)


if __name__ == "__main__":
    main()
