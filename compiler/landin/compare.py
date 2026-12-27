"""Compare sources, tokens and syntax trees from the repository root on Linux x86-64."""
import argparse
import hashlib
from pathlib import Path
import subprocess
import sys

import vocabulary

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
    # No earlier opener can hide a byte in these separate snapshots.
    yield [(b"byte", bytes([b]) + b' "x' + bytes([b]) + b'" --' + bytes([b]))
           for b in range(256)]
    # Shared identities across snapshots and a forced index replacement
    # after the first file. Revisit every spelling in reverse order.
    words = [f"name_{i}".encode() for i in range(1500)]
    yield [(b"grow", data) for data in (
        b"Repeat repeat Repeat " + b" ".join(words),
        b" ".join(reversed(words)) + b" repeat Repeat new_name",
        b"Repeat new_name repeat name_0 name_1499",
    )]
    yield [(b"lex", data) for data in (
        b"a[0250] [0260] x: [0280]u8 = zeroed",
        b"v = 4 >> 1 << 3 >>= <<= += -= *= /= %= &= |= ^= +%= -%= *%=",
        b"& | ^ : := , . = == > >= [ ( < <= <> - -> -% % + +% ] ) / * *% ~ _ ! ... .. ..<",
        b"addr alignof and any atom begin break continue dec defer do else elsif end "
        b"escaping extern fail false fixed for from if import in inc inout loop match "
        b"mut none not or ptr public return sink sizeof struct then true try type "
        b"unchecked undo uninit when while zeroed End __ _9",
        b"import a/701_dev/2b 701_dev 1__2 0b102 0x 0Xff 0o7 1u64 1..2 1. 1._5",
        b"1_.5 1.5e+ 1.5f32 0x1.fp-2 0x1.f 1e10 0x1p-20 0x.1p0 1_e2 1e+2abc",
        br'''"\xF" "\u{D800}" "\u{41}\q" '' 'ab' '\x41' '\u{110000}' ''',
        b"'\xc3\xa9' '\xff' \"bad\\\r\n'open",
        b'"""\n x\n  """ """"raw\n"""\n"""" """open',
        b"--( --( x )-- )-- --- doc  \t\r\n-- line\t\n--(\xff\xfe\xe2\x80\xae",
        b'--\xd8\x9c\xff\r"\xe2\x81\xa6\xe2\x81\xa7\\q"\n\xff@$abc',
    )]


def trees():
    # Fixed construction recipes in compare/trees.ldn use token indices.
    # Ada gets only the sources and runs its ordinary parser.
    return [
        (b"imports", b"import core/io as stream\r\nvalue: i32 = 0xff + value\n"),
        (b"foreign", b"extern(c) probe: (caller site: location) -> none\n"),
        (b"body", b"run: () -> none =\n unchecked begin\n  n := probe() else 0\n end unchecked\nend run\n"),
        (b"bad", b"missing: i32 =\n"),
        (b"empty", b" -- comment\n"),
        (b"growth", b"".join(f"item_{i}: atom\n".encode() for i in range(512))),
    ]


def preludes():
    # The only declaration recipe here is a single atom after the stop.
    cases = [
        b"", b"  -- no tokens\r\n\t", b"first: atom",
        b"import a", b"import core/io as stream",
        b"import core/map (get, put, remove)\r\nvalue: atom",
        b"import a import b/c as d import e (one) tail: atom",
        b"import a\nas: atom", b"import a as\nname",
        b"--- docs\r\n  import -- line\r\n\tcore/--(x\ny)--text\n"
        b"   (read,\r\n    write) -- tail\r\n  next: atom",
        b"import a --(\n)--  as b\rimport c\r\n",
        b"import a/\n --( gap )--  b (as, other)",
        b"import", b"import  \r\n", b"import path/ -- missing\n",
        b'import "core/io"\nimport ok', b'import """\nraw\n"""',
        b"import 0", b"import core/701_dev/bad\nimport good",
        b"import a//", b"import a/*", b"import a/ /", b"import a///b",
        b"import //", b"import a/--(comment)--/", b"import a (-- note\r\nif, if)",
        b"import a-b/c as d\r\nimport good (a,b)",
        b"import a.b\nnext: atom", b"import a/.b",
        b"import a (", b"import a ()", b"import a (one,)",
        b"import a (one, two -- missing\r\n",
        b"import a (one\r\nnext: atom", b"import a (one next: atom",
        b"import a (one\nimport b (two\nimport c",
        b"import _\nimport if\nimport if\nimport end\nimport end",
        b"import a (if, _, else)\nimport b (if)",
        b"import @\nimport a (x @)\nimport b (x @",
        b"import Bad/Name\nimport c.d\nimport good as Alias",
        b"import " + b"/".join([b"part"] * 256),
        b"import m (" + b", ".join([b"field"] * 256) + b")",
        b"import a/b as c\n" * 128 + b"last: atom",
    ]
    return [(f"prelude-{i}".encode(), data) for i, data in enumerate(cases)]


def fragments():
    # One damaged import per file. The suffix may itself report, so
    # compare just the first report and the nodes through the prefix.
    cases = [b"import !=", b"import a/!=", b"import a (!=)", b"import a (b, !=",
             b"import a (b, c++\n", b"import a (\nb++\n", b"import a (b\nfn c (d)",
             b"import a (b ++ c", b"import a (b ! =", b"import a (b\n/ /",
             b"import a (\nfn c (d)", b"import a (\nimpor x", b"import a (\nexter x",
             b"import a (\npbulic x", b"import a (\nmutx x", b"import a (\nfixde x",
             b"import a (\nimpor : atom", b"import a (\nimpor && x", b"import a (b\nfn c", b"import a (//)", b"import a (b\n++"]
    for gap in (b" ", b"\r\n"):
        for suffix in (b"!= c)", b"&& c)", b"|| c)", b"//", b"/*", b"++"):
            cases.append(b"import a (b" + gap + suffix)
    return [(f"fragment-{i}".encode(), data) for i, data in enumerate(cases)]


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
    if vocabulary.OUTPUT.read_text() != vocabulary.vocabulary():
        raise ValueError("stale scanner vocabulary, run python3 compiler/landin/vocabulary.py")
    if vocabulary.KINDS.read_text() != vocabulary.syntax_kinds():
        raise ValueError("stale syntax kinds, run python3 compiler/landin/vocabulary.py")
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

    for name, prefix, group in [("fragments", b"\xff\xfd", fragments()),
                                ("preludes", b"\xff\xfe", preludes()),
                                ("trees", b"\xff\xff", trees())]:
        data = prefix + frame(group)
        (output / f"{name}.in").write_bytes(data)
        expected = run([reference], output / f"{name}.ada", data)
        if not expected:
            raise ValueError(f"empty {name} reference")
        for tag, command in programs.items():
            path = output / f"{name}.{tag}"
            if run(command, path, data) != expected:
                raise ValueError(f"{path} differs from {name}.ada")
        print(name, len(group), "files", len(expected), "bytes", hashlib.sha256(expected).hexdigest())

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
