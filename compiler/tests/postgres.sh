#!/usr/bin/env bash
# Run in the pinned Linux x86-64 shell as an unprivileged user.
set -euo pipefail
refine=${1:-compiler/ada/build/$LANDIN_BUILD_TAG/debug/bin/refine}
package() {
    nix build --no-link --print-out-paths --impure --expr \
        "(builtins.getFlake (toString ./.)).inputs.nixpkgs.legacyPackages.x86_64-linux.$1"
}
pg=$(package postgresql.out)
client=$(package postgresql.lib)
openssl=$(package openssl.bin)/bin/openssl
work=$(mktemp -d)
cleanup() {
    if [[ $? != 0 && -f $work/server.log ]]; then tail -20 "$work/server.log" >&2; fi
    if [[ -f $work/db/postmaster.pid ]]; then
        "$pg/bin/pg_ctl" -D "$work/db" -m immediate -w stop
    fi
    rm -rf "$work"
}
trap cleanup EXIT
"$refine" compile --library=. --link=libc -L "$client/lib" \
    compiler/tests/fixtures/end-to-end/postgres-inventory/main.ldn -o "$work/client"
cd "$work"
unset PGHOSTADDR PGSERVICE PGSERVICEFILE PGOPTIONS PGSSLMODE PGSSLROOTCERT PGPASSWORD
export PGHOST="$work" PGUSER=inventory PGDATABASE=postgres
PGPORT=$(python3 -c 'import socket
with socket.socket() as s:
    s.bind(("127.0.0.1", 0))
    print(s.getsockname()[1])')
export PGPORT
"$openssl" rand -hex 32 > password
"$pg/bin/initdb" -D db -U inventory --auth-local=trust --auth-host=scram-sha-256 --pwfile=password --no-locale -E UTF8 > init.log
for cert in server unrelated; do
    "$openssl" req -x509 -newkey rsa:2048 -nodes -days 1 -subj /CN=inventory.test \
        -addext subjectAltName=DNS:inventory.test -keyout "db/$cert.key" \
        -out "db/$cert.crt" 2> "$cert-key.log"
done
chmod 600 db/server.key
options="-k $work -h 127.0.0.1 -p $PGPORT -c ssl=on"
"$pg/bin/pg_ctl" -D db -l server.log -o "$options" -w start
"$pg/bin/psql" -X -v ON_ERROR_STOP=1 -c \
    'CREATE TABLE stock(id BIGINT PRIMARY KEY, price DOUBLE PRECISION, note VARCHAR(32), data BYTEA, other BYTEA, name VARCHAR(32))' \
    -c 'CREATE TABLE orders(stock_id BIGINT REFERENCES stock(id) DEFERRABLE INITIALLY DEFERRED)'
(
    PGPASSWORD=$(cat password)
    export PGPASSWORD
    export PGHOSTADDR=127.0.0.1 PGSSLMODE=disable SERVER=inventory.test
    refused() {
        local rc=0
        ./client || rc=$?
        [[ $rc == 2 ]]
    }
    export PGSSLROOTCERT="$work/db/unrelated.crt"
    refused
    export PGSSLROOTCERT="$work/db/server.crt"
    SERVER=wrong.test refused
    ./client

    # Keep the trusted certificate and matching name. Prove the server
    # accepts verified TLS 1.2 before checking the driver's higher floor.
    "$pg/bin/pg_ctl" -D db -l server.log -m fast -w restart \
        -o "$options -c ssl_min_protocol_version=TLSv1.2 -c ssl_max_protocol_version=TLSv1.2"
    version=$(PGSSLMODE=verify-full "$pg/bin/psql" -XAt -h "$SERVER" \
        -c 'SELECT version FROM pg_stat_ssl WHERE pid = pg_backend_pid()')
    [[ $version == TLSv1.2 ]]
    refused
)
[[ $("$pg/bin/psql" -XAtc "SELECT id, name, encode(data,'hex') FROM stock") == '5000000000|é!|ff002a' ]]
echo 'PostgreSQL verified TLS and version floor, inventory, deferred errors, unsupported columns, rollback, cancellation and reconnect passed'
