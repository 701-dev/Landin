"""Compare the compiler host seam with Ada in disposable Linux directories."""
import argparse
import os
from pathlib import Path
import stat
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
PLATFORM = ROOT / "compiler/ada/src/platform"


def build(refine, out):
    reference = out / "reference"
    subprocess.run(["gprbuild", "-p", "-P", "compiler/landin/reference.gpr",
                    "files_reference.adb"], cwd=ROOT, check=True,
                   env=os.environ | {"REFERENCE_OUTPUT": str(reference)})
    sources = [PLATFORM / f"landin_{name}.c" for name in
               ("file_identity", "format_replace", "executable", "publication", "tool_process")]
    subprocess.run(["cc", "-O2", "-c", *sources], cwd=out, check=True)
    subprocess.run(["ar", "rcs", "libhostfiles.a", *(p.with_suffix(".o").name for p in sources)],
                   cwd=out, check=True)
    programs = {"ada": reference / "files_reference"}
    for mode in ("none", "size", "speed"):
        programs[mode] = out / mode
        subprocess.run([refine, "compile", "--root=.", "--library=.", "--link=libc",
                        "--optimize=" + mode, "-L", out, "compiler/landin/files_probe",
                        "-o", programs[mode]], cwd=ROOT, check=True, timeout=300)
    return programs


def require(condition, what):
    if not condition:
        raise AssertionError(what)


def run(program, native, out, tag):
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        root = Path(tmp)
        d = root / "d"
        if native:
            d.mkdir()
            many = root / "many"
            many.mkdir()
            for i in reversed(range(300)):
                (many / f"name {i}").touch()
            for name in ("Z", "a", "A", "α", "a series", "new"):
                (many / name).touch()
            (d / "file").write_bytes(b"old\r\n\0!")
            (d / "file").chmod(0o640)
            before = (d / "file").stat()
            os.link(d / "file", d / "hard")
            (d / "sym").symlink_to("file")
            (d / "broken").symlink_to("nowhere")
            (root / "alias").symlink_to("d")
            (d / "denied").mkdir()
            os.mkfifo(d / "pipe")
        env = os.environ | {"TMPDIR": tmp, "LANDIN_HOST_TEST": "value", "LC_ALL": "C"}
        env.pop("LANDIN_HOST_UNSET", None)
        result = subprocess.run([program], cwd=root, env=env, input=b"N" if native else b"F",
                                capture_output=True, timeout=20)
        (out / tag).write_bytes(result.stdout)
        require(not result.returncode and not result.stderr,
                (tag, result.returncode, result.stderr, result.stdout))
        if native:
            require(sorted(os.listdir(root)) == ["alias", "d", "many"], "temporary tree leaked")
            listing = b"".join(name + b"\0" for name in sorted(os.listdir(os.fsencode(many))))
            require(listing in result.stdout, "directory out of byte order")
            require(sorted(os.listdir(d)) == ["broken", "denied", "file", "hard", "pipe", "sym"],
                    "replacement debris or unexpected deletion")
            require(not os.listdir(d / "denied"), "wrote inside directory")
            require(os.readlink(d / "sym") == "file" and os.readlink(d / "broken") == "nowhere",
                    "link overwritten")
            require((d / "file").read_bytes() == b"final", "cancelled write reached file")
            hard = d / "hard"
            require(hard.read_bytes() == b"peer" and hard.stat().st_ino == before.st_ino
                    and stat.S_IMODE(hard.stat().st_mode) == 0o640, "old object changed")
            require(not hard.samefile(d / "file"), "replacement failed")
            for message in (b"bytes changed", b"replaced while", b"interrupted before writing"):
                require(message in result.stdout, (tag, message))
        else:
            require(not os.listdir(root), "fake touched disk")
            require(b"original read object changed" in result.stdout and
                    b"the fake host refuses writes" in result.stdout, tag)
        return result.stdout


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("refine", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    out = args.output.resolve()
    out.mkdir(parents=True)
    programs = build(args.refine.resolve(), out)
    for name in ("fake", "native"):
        results = {mode: run(program, name == "native", out, name + "." + mode)
                   for mode, program in programs.items()}
        for mode, data in results.items():
            require(data == results["ada"], (name, mode, results["ada"], data))
        print(name, len(results["ada"]), "bytes matched Ada at none, size and speed")


if __name__ == "__main__":
    main()
