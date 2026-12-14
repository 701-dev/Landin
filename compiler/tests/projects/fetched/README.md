# A project with a remote package, vendored

This program needs `example.com/demo/words` at `v1.1.0`, a remote package
(D6389). `refine fetch --vendor` fetched it from a throwaway Git
repository, wrote `landin.lock` and copied the locked tree into
`vendor/`, with `vendor/locked`, the line that says refine fetch wrote
it and then a copy of the lock (D6397); that repository exists nowhere now, so a build of this
project reads `vendor/` alone, offline, and verifies the tree's SHA-256
against the lock's (D6395). `hello` returns 21.

Each consumer copies the tree before building, since a build writes
`.landin/build/`: `scripts/tests/test_cli_native.py` on the compiler's
host and for both Windows targets, and the Windows runtime lane
(`compiler/tests/windows/check.py`), which runs `hello.exe` on Windows.
A change to a file under `vendor/` changes the tree's SHA-256, and
the build refuses it with L0707 until `landin.lock` holds the new sum.
