#!/usr/bin/env bash
# Run from the repository root in the pinned environment on Linux x86-64.
set -euo pipefail
refine=${1:-compiler/ada/build/$LANDIN_BUILD_TAG/debug/bin/refine}
sqlite=$(nix build --no-link --print-out-paths --impure --expr \
    '(builtins.getFlake (toString ./.)).inputs.nixpkgs.legacyPackages.x86_64-linux.sqlite.out')
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
"$refine" compile --library=. --link=libc -L "$sqlite/lib" \
    compiler/tests/fixtures/end-to-end/sqlite-inventory/main.ldn -o "$work/client"
cd "$work"
ldd ./client > libraries
grep -F "=> $sqlite/lib/libsqlite3.so " libraries
if [[ ${VALGRIND:-0} == 1 ]]; then
    valgrind --error-exitcode=77 --leak-check=full ./client
else
    ./client
fi
python3 - <<'PY'
import sqlite3

with sqlite3.connect("file:inventory.db?mode=ro", uri=True) as db:
    rows = db.execute("SELECT * FROM stock").fetchall()
    if rows != [(4999999999, 2.5, None, b"\xff\x00*", b"", "nut")]:
        raise SystemExit(f"unexpected inventory: {rows!r}")
    print("inventory verified")
PY
