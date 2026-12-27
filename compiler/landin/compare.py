"""Compare source snapshots from the repository root on Linux x86-64."""
import argparse
import hashlib
from pathlib import Path
import subprocess
import sys

HERE = Path("compiler/landin")
TESTS = Path("compiler/tests")
FIXTURES = TESTS / "fixtures"
PYTHON = [sys.executable, "-I", "-B"]


def corpus():
    files = set()
    for group in ("positive", "negative"):
        paths = set((FIXTURES / group).rglob("*.ldn"))
        if not paths:
            raise ValueError(f"no {group} sources")
        print(group, len(paths))
        files.update(paths)
    diagnostic = set()
    for line in (TESTS / "diagnostics.matrix").read_text().splitlines():
        if line and not line.startswith("#"):
            for owner in line.split()[-1].split(","):
                if "/" in owner:
                    directory = FIXTURES / owner
                    if not directory.is_dir():
                        raise ValueError(owner)
                    diagnostic.update(directory.rglob("*.ldn"))
    if not diagnostic:
        raise ValueError("no diagnostic fixture sources")
    print("diagnostic", len(diagnostic), "additional", len(diagnostic - files))
    files.update(diagnostic)
    for path in sorted(files):
        yield str(path).encode(), path.read_bytes()


def batches():
    # Keep every file whole. Even all-newline text fits the line workspace.
    group = []
    used = 0
    for name, text in corpus():
        size = len(name) + len(text)
        if len(group) == 257 or used + size > 131072:
            yield group
            group = []
            used = 0
        group.append((name, text))
        used += size
    if group:
        yield group
    # Retain the first id across 256 additions under the same name.
    cases = [b"", b"\r\n\r\n\n\r", bytes(range(256)), b"a\r\nb\rc\n",
             b"v = 4 >> 1", b"call(1,,]\r\n\xff", b"\n" * 32769]
    cases.extend(str(i).encode() for i in range(257 - len(cases)))
    yield [(b"same", data) for data in cases]


def frame(group):
    def size(n):
        return n.to_bytes(2, "big")
    return size(len(group)) + b"".join(size(len(s)) + s for pair in group for s in pair)


def run(command, path, data=b"", status=0):
    with path.open("wb") as stream:
        job = subprocess.run(command, input=data, stdout=stream, timeout=120)
    if job.returncode != status:
        raise RuntimeError(f"{command} returned {job.returncode}, expected {status}: {path}")
    return path.read_bytes()


def compare(refine, reference, output):
    output.mkdir()
    programs = {}
    for arch, target in [("x86_64", "x86-64"), ("arm64", "arm64")]:
        script = output / f"{arch}.py"
        translation = PYTHON + ["compiler/trial/translate.py", HERE / "compare", arch]
        source = run(translation, script)
        if source != run(translation, output / f"{arch}.repeat"):
            raise ValueError(f"nondeterministic translation for {arch}")
        programs[arch + "-python"] = PYTHON + [script]
        binary = output / arch
        subprocess.run([refine, "compile", "--root=.", "--library=.", "--link=libc",
                        "--target=linux-" + target, HERE / "compare", "-o", binary],
                       check=True, timeout=120)
        programs[arch] = [binary] if arch == "x86_64" else ["qemu-aarch64", binary]

    total = length = 0
    digest = hashlib.sha256()
    for i, group in enumerate(batches()):
        data = frame(group)
        (output / f"{i}.in").write_bytes(data)
        expected = run([reference], output / f"{i}.ada", data)
        if not expected:
            raise ValueError("empty reference")
        digest.update(expected)
        for tag, command in programs.items():
            path = output / f"{i}.{tag}"
            if run(command, path, data) != expected:
                raise ValueError(f"{path} differs from {i}.ada")
        total += len(group)
        length += sum(len(text) for _, text in group)
        print(i, "matched", len(group), "snapshots", len(expected), "output bytes", flush=True)

    for tag, command in programs.items():
        for invalid in [b"", b"\0\1\0\0\0\2x", b"\0\0x", frame([(b"", b"")] * 258)]:
            if run(command, output / f"{tag}.invalid", invalid, 2):
                raise ValueError(f"partial output on refusal from {tag}")
    print(total, "snapshots", length, "bytes", total + length, "positions", digest.hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("refine", type=Path)
    parser.add_argument("reference", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    compare(args.refine.resolve(), args.reference.resolve(), args.output.resolve())
