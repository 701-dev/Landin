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
unset ODBC_TEST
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
# Use the same database to force SQLite's automatic rollback on a duplicate.
connection="Driver=SQLite;Database=$work/stock.db;BigInt=1"
ODBC_TEST=rollback CONNECTION="$connection" ./client
echo 'SQLite rollback cleanup passed'

# Inject a single failure at the driver-manager boundary. Keep transaction
# completion and subsequent statements real, then check from another client.
gcc -shared -fPIC -I "$manager/include" -o fail-restore.so -x c - -ldl <<'C'
#define _GNU_SOURCE
#include <dlfcn.h>
#include <sqlext.h>

SQLRETURN SQL_API SQLSetConnectAttr(SQLHDBC db, SQLINTEGER attr,
                                    SQLPOINTER value, SQLINTEGER length) {
    static int failed;
    if (!failed && attr == SQL_ATTR_AUTOCOMMIT &&
        (SQLULEN)value == SQL_AUTOCOMMIT_ON) {
        failed = 1;
        return SQL_ERROR;
    }
    __typeof__(&SQLSetConnectAttr) set = dlsym(RTLD_NEXT, "SQLSetConnectAttr");
    return set(db, attr, value, length);
}
C
LD_PRELOAD="$work/fail-restore.so" ODBC_TEST=restore CONNECTION="$connection" ./client
python3 - <<'VERIFY'
import sqlite3
with sqlite3.connect("stock.db") as db:
    if db.execute("SELECT price, name FROM stock").fetchall() != [(3.5, "restored")]:
        raise SystemExit("commit or autocommit recovery failed")
VERIFY
echo 'SQLite commit and autocommit recovery passed'
export PGHOST="$work" PGUSER=inventory PGDATABASE=postgres
"$pg/bin/initdb" -D db -U inventory -A trust --no-locale -E UTF8 > init.log
"$pg/bin/pg_ctl" -D db -l server.log -o "-k $work -h ''" -w start
"$pg/bin/psql" -X -v ON_ERROR_STOP=1 -c \
    'CREATE TABLE stock(id BIGINT PRIMARY KEY, price DOUBLE PRECISION, note VARCHAR(32), data BYTEA, other BYTEA, name VARCHAR(32))'
state=$(CONNECTION="Driver=PostgreSQL;Servername=$work;Database=postgres;Uid=inventory;ByteaAsLongVarBinary=1;BI=0" ./client)
[[ $state == 42P01 ]]
echo 'PostgreSQL passed'
