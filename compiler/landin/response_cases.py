"""Compare response expansion, including the snapshot names used for publication."""
from pathlib import Path
import subprocess
import tempfile


def compare_responses(refine, program, out):
    with tempfile.TemporaryDirectory(dir=out) as name:
        root = Path(name)
        request = root / "request"

        def run(*cmd):
            p = subprocess.run(cmd, cwd=root, capture_output=True, timeout=20)
            return p.returncode, p.stdout, p.stderr

        def check(data, args=(), nested=(), problem=None):
            request.write_bytes(data)
            got = run(program)
            ada = run(refine, "@request")
            if problem is not None:
                if got != (2, problem, b"") or ada[0] != 2 or problem not in ada[1] + ada[2]:
                    raise AssertionError((data[:80], got, ada))
                return
            expected = b"".join(x + b"\0" for x in (b"request", *nested, b"", *args))
            if got != (0, expected, b""):
                raise AssertionError((data[:80], got, expected[:100]))
            direct = run(refine, *args)
            if direct != ada:
                raise AssertionError((data[:80], direct, ada))

        check(b'# comment\r\n--"ver"\'sion\'\t', [b"--version"])
        check(br"""check one\ two 'three\four' "a\"b" '' hash#tag""",
              [b"check", b"one two", br"three\four", b'a"b', b"", b"hash#tag"])
        (root / "options").write_bytes(b"check -- @missing")
        check(b"@options @tail", [b"check", b"--", b"@missing", b"@tail"], [b"options"])
        (root / "options").write_bytes(b"# nothing")
        check(b"@options @options --version", [b"--version"], [b"options", b"options"])
        check(b"@", problem=b"response files need a path and at most eight nesting levels")
        check(b"@missing", problem=b"cannot read response file: missing")
        check(b"@request", problem=b"response file cycle: request")
        (root / "alias").hardlink_to(request)
        check(b"@alias", problem=b"response file cycle: alias")
        for bad in (b"'", b'"', b"abc\\"):
            check(bad, problem=b"unterminated quote or escape in response file: request")
        for i in range(1, 8):
            (root / str(i)).write_text(f"@{i + 1}" if i < 7 else "--version")
        check(b"@1", [b"--version"], [str(i).encode() for i in range(1, 8)])
        (root / "7").write_bytes(b"@8")
        check(b"@1", problem=b"response files need a path and at most eight nesting levels")
        check(b"--version".ljust(1048576), [b"--version"])
        check(b" " * 1048577, problem=b"response expansion exceeds 1 MiB")
        (root / "options").write_bytes(b" " * 524288)
        check(b"@options @options", problem=b"response expansion exceeds 1 MiB")
        check(b"check " + b"x " * 8191, [b"check"] + [b"x"] * 8191)
        check(b"x " * 8193, problem=b"response expansion exceeds 8192 arguments")
