#!/usr/bin/env bash
# Linux x86-64, in the development shell. Keep all state under a private
# directory, including the Erlang cookie and the single-node database.
set -euo pipefail
refine=${1:-compiler/ada/build/$LANDIN_BUILD_TAG/debug/bin/refine}
package=$(nix build --no-link --print-out-paths --impure --expr \
    '(builtins.getFlake (toString ./.)).inputs.nixpkgs.legacyPackages.x86_64-linux.couchdb3')
work=$(mktemp -d)
cleanup() {
    if [[ -n ${server:-} ]]; then
        kill "$server" 2>/dev/null || true
        wait "$server" || true
    fi
    if [[ -n ${mapper:-} ]]; then
        kill "$mapper" 2>/dev/null || true
        wait "$mapper" || true
    fi
    rm -rf "$work"
}
trap cleanup EXIT
"$refine" compile --library=. --link=libc \
    compiler/tests/fixtures/end-to-end/couchdb/main.ldn -o "$work/client"
cd "$work"
export HOME=$work
password=$(python3 -c 'import secrets; print(secrets.token_hex(24))')
AUTH="Basic $(printf 'tester:%s' "$password" | base64)"
export AUTH
ERL_EPMD_PORT=$(python3 -c 'import socket
with socket.socket() as s:
    s.bind(("127.0.0.1", 0))
    print(s.getsockname()[1])')
export ERL_EPMD_PORT
epmd=("$package"/erts-*/bin/epmd)
"${epmd[0]}" -address 127.0.0.1 &
mapper=$!
cat >local.ini <<INI
[couchdb]
single_node = true
database_dir = $work/data
view_index_dir = $work/data
uri_file = $work/uri
[smoosh]
state_dir = $work/data
[chttpd]
bind_address = 127.0.0.1
port = 0
[admins]
tester = $password
INI
export COUCHDB_INI_FILES="$package/etc/default.ini $work/local.ini"
"$package/bin/couchdb" -start_epmd false >server.log 2>&1 &
server=$!
if ! PORT=$(python3 - <<'PY'
import os, pathlib, time, urllib.request, urllib.parse
for attempt in range(150):
    try:
        uri = pathlib.Path("uri").read_text().strip()
        request = urllib.request.Request(uri + "fruit", method="PUT",
                                         headers={"Authorization": os.environ["AUTH"]})
        with urllib.request.urlopen(request, timeout=2) as response:
            assert response.status == 201
        print(urllib.parse.urlsplit(uri).port)
        break
    except (FileNotFoundError, ConnectionError, urllib.error.URLError) as error:
        if attempt == 149:
            raise
        time.sleep(0.1)
PY
); then
    tail -25 server.log >&2
    exit 1
fi
export PORT
timeout 30 ./client
echo "${package##*/} document revisions, conflicts, Mango pages, deletion and connection failure passed"
