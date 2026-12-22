"""Run from the checkout with python3 compiler/tests/python_columns.py REFINE."""

import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, "hosted/python")
from landin_columns import decode, encode


def check(client):
    def run(frame):
        return subprocess.run([client, "exchange"], input=frame,
                              capture_output=True, timeout=10)

    def round_trip(columns):
        frame = encode("qd", columns)
        result = run(frame)
        assert result.returncode == 0 and not result.stderr, result
        assert result.stdout == frame
        assert decode("qd", result.stdout) == columns
        return frame

    def reject(frame):
        try:
            decode("qd", frame)
        except (ValueError, EOFError):
            pass
        else:
            raise AssertionError("Python accepted an invalid frame")
        result = run(frame)
        assert result.returncode == 1 and result.stderr and not result.stdout, result

    frame = round_trip([[-2**63, None], [None, -0.0]])
    assert frame == bytes.fromhex(
        "4c444331 0200000000000000 0200000000000000 7164 "
        "0100 0000000000000080 0000000000000000 "
        "0001 0000000000000000 0000000000000080")
    for end in range(len(frame)):
        reject(frame[:end])
    reject(frame + b"!")
    reject(b"BAD!" + frame[4:])
    reject(frame[:4] + b"\xff" * 8 + frame[12:])
    reject(frame[:12] + b"\xff" * 8 + frame[20:])
    reject(frame[:20] + b"dq" + frame[22:])
    reject(frame[:41] + b"\x02" + frame[42:])
    round_trip([[], []])
    round_trip([[2**63 - 1, None, -(2**53 + 1)], [5e-324, 1.0000000000000002, None]])
    round_trip([[None] * 3639, [1.25] * 3639])
    oversized = run(encode("qd", [[None] * 3640] * 2))
    assert oversized.returncode == 1 and oversized.stderr and not oversized.stdout
    print("Python column exchange passed")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as work:
        client = Path(work) / "client"
        subprocess.run([sys.argv[1], "compile", "--library=.",
                        "compiler/tests/fixtures/runtime/python-columns/main.ldn",
                        "-o", client], check=True)
        check(client)
