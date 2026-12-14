# A project of four packages

`refine build` and `refine test` read these packages' `landin.package`
files (D6369-D6374). `app` is a program that needs the library `util`,
which needs `deep`; `blink` is a Cortex-M0 firmware program that needs
`util` too. `app`'s `hello` returns 2, or 42 when its `big` profile, or
`--option=loud=true`, sets the option `loud`.

Each consumer copies the tree before building, since a build writes into
each program package's `.landin/build/`:
`scripts/tests/test_cli_native.py`'s project cases on the compiler's
host and for both Windows targets, and the Windows runtime lane
(`compiler/tests/windows/check.py`), which runs `hello.exe` on Windows.
