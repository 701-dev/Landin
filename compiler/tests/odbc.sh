#!/usr/bin/env bash
# Run in the pinned Linux x86-64 shell. No system DSN or server required.
set -euo pipefail
refine=${1:-compiler/ada/build/$LANDIN_BUILD_TAG/debug/bin/refine}
work=$(mktemp -d)
cleanup() {
    if [[ -f $work/db/postmaster.pid ]]; then
        "$pg/bin/pg_ctl" -D "$work/db" -m immediate -w stop
    fi
    rm -rf "$work"
}
trap cleanup EXIT
package() {
    nix build --no-link --print-out-paths --impure --expr \
        "(builtins.getFlake (toString ./.)).inputs.nixpkgs.legacyPackages.x86_64-linux.$1.out"
}
manager=$(package unixodbc)
sqlite=$(package unixodbcDrivers.sqlite)
postgres=$(package unixodbcDrivers.psql)
pg=$(package postgresql)
"$refine" compile --library=. --link=libc -L "$manager/lib" \
    compiler/tests/fixtures/end-to-end/odbc-inventory/main.ldn -o "$work/client"
cd "$work"
export ODBCSYSINI="$work" ODBCINI="$work/odbc.ini"
cat > odbcinst.ini <<CONFIG
[SQLite]
Driver=$sqlite/lib/libsqlite3odbc.so
[PostgreSQL]
Driver=$postgres/lib/psqlodbcw.so
CONFIG
python3 - <<'PY'
import sqlite3
with sqlite3.connect("stock.db") as db:
    db.execute("CREATE TABLE stock(id BIGINT PRIMARY KEY, price DOUBLE, note VARCHAR(32), data BLOB, other BLOB, name VARCHAR(32))")
PY
state=$(CONNECTION="Driver=SQLite;Database=$work/stock.db;BigInt=1" ./client)
[[ $state == HY000 ]]
echo 'SQLite passed'
export PGHOST="$work" PGUSER=inventory PGDATABASE=postgres
"$pg/bin/initdb" -D db -U inventory -A trust --no-locale -E UTF8 > init.log
"$pg/bin/pg_ctl" -D db -l server.log -o "-k $work -h ''" -w start
"$pg/bin/psql" -X -v ON_ERROR_STOP=1 -c \
    'CREATE TABLE stock(id BIGINT PRIMARY KEY, price DOUBLE PRECISION, note VARCHAR(32), data BYTEA, other BYTEA, name VARCHAR(32))'
state=$(CONNECTION="Driver=PostgreSQL;Servername=$work;Database=postgres;Uid=inventory;ByteaAsLongVarBinary=1;BI=0" ./client)
[[ $state == 42P01 ]]
echo 'PostgreSQL passed'
