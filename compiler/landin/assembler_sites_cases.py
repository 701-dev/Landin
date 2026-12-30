"""Compare refusal placement against the Ada driver with a failing assembler."""
import argparse
from pathlib import Path
import subprocess
import sys

from files_cases import ROOT, require


def frame(raw):
    return len(raw).to_bytes(2, "big") + raw


def probe(program, emitted, output, blocks, status=0):
    request = frame(emitted) + frame(output) + bytes([len(blocks)]) + b"".join(map(frame, blocks))
    run = subprocess.run([program], input=request, capture_output=True, timeout=10)
    require(run.returncode == status, (run.returncode, run.stderr, output))
    return run.stdout


def compare(refine, program, out):
    # Capture the exact assembly seen by the Ada driver's tool, so a change
    # to the prologue or staging name cannot move the simulated refusal.
    tool = out / "refuse"
    tool.write_text(f"#!{sys.executable}\n" + r"""
import sys
from pathlib import Path
data = next(Path(name) for name in sys.argv[1:] if name.endswith(".s")).read_bytes()
root = Path(__file__).parent
(root / "seen").write_bytes(data)
lines = [line.strip() for line in data.splitlines()]
report = b"a.out.s: Assembler messages:\n"
for word in (root / "refusals").read_bytes().split():
    report += b"a.out.s:%d: Error: no such instruction\n" % (lines.index(word) + 1)
(root / "output").write_bytes(report)
sys.stderr.buffer.write(report)
sys.exit(1)
""")
    tool.chmod(0o700)
    for blocks, words, placed in [
        ([b"nop"], b"nop", True),
        ([b"nop"], b"ret", False),
        ([b"nop"], b"nop ret", False),
        ([b"nop", b"nop"], b"nop", False),
        ([b"nop\\nnop"], b"nop", False),
    ]:
        source = b"public main: () -> (code: i32) =\n"
        source += b"".join(b'    assembler.block("' + block + b'")\n' for block in blocks)
        (out / "main.ldn").write_bytes(source + b"    code = 0\nend main\n")
        (out / "refusals").write_bytes(words)
        (out / "output").unlink(missing_ok=True)
        run = subprocess.run([refine, "compile", "--link=libc", "--emit=exe",
                              "--toolchain=" + str(tool), "main.ldn", "-o", "program"],
                             cwd=out, capture_output=True, timeout=30)
        require(run.returncode != 0 and (out / "output").exists(), (source, run.stderr))
        actual = probe(program, (out / "seen").read_bytes(), (out / "output").read_bytes(),
                       [b.replace(b"\\n", b"\n") for b in blocks])
        if placed:
            require(actual[:1] == b"\x01" and b"--> main.ldn:2:5" in run.stderr and
                    b"error[L0501]: " + actual[1:] in run.stderr, (actual, run.stderr))
        else:
            require(not actual and b"failed with status 1" in run.stderr and
                    b"this block" not in run.stderr, (actual, run.stderr))

    emitted = b"\tnop \nret\n  another\t"
    blocks = [b"\tfirst\n another ", b"nop"]
    output = b"a.s:0: skip\na.s:x: skip\na.s:01: 7: error \t\na.s:3:\tsecond"
    expected = (b"\x02the assembler refused this block's `nop`: 7: error\n"
                b"\x01the assembler refused this block's `another`: second\n")
    require(probe(program, emitted, output, blocks) == expected, output)
    for message in (b"", b"banner", b"x.s:1", b"x.s:4: absent", b"x.s:1: bad\nx.s:2: bad"):
        require(not probe(program, emitted, message, blocks), message)
    require(not probe(program, emitted, b"x.s:1: bad\n" * 17, blocks, 2), "report capacity")
    require(not probe(program, emitted, b"x.s:1:" + b"x" * 65529, blocks, 2), "message capacity")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("refine", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    refine = args.refine.resolve()
    out = args.output.resolve()
    out.mkdir(parents=True)
    program = out / "probe"
    subprocess.run([refine, "compile", "--root=.", "--library=.", "--link=libc",
                    "compiler/landin/assembler_sites_probe", "-o", program],
                   check=True, cwd=ROOT, timeout=300)
    compare(refine, program, out)
    print("Assembler sites: 5 Ada driver comparisons and 8 placement and capacity cases passed")


if __name__ == "__main__":
    main()
