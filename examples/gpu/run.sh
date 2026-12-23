#!/usr/bin/env bash
# Run from the repository root with refine on PATH.
set -euo pipefail
refine run --root=. --library=. examples/gpu/fake/main.ldn
echo 'fake provider passed'
if [[ $# == 0 ]]; then exit 0; fi

resources=$(realpath -- "$1")
out=$(mktemp -d)
out=$(realpath -- "$out")
trap 'rm -rf -- "$out"' EXIT
gcc -Wall -Werror -fPIC -shared -I"$resources" examples/gpu/native/bridge.c \
    -L"$resources" -lwgpu_native-release -o "$out/libquad.so"
export LD_LIBRARY_PATH="$out:$resources${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
refine compile --root=. --link=libc -L "$out" examples/gpu/native/main.ldn -o "$out/quad"
cd ./examples/gpu/native
MESA_SHADER_CACHE_DISABLE=true python3 - "$out/quad" <<'PY'
import os
import sys
import time

for _ in range(5):
    start = time.monotonic()
    pid = os.posix_spawn(sys.argv[1], sys.argv[1:], os.environ)
    _, status, usage = os.wait4(pid, 0)
    elapsed = time.monotonic() - start
    if status:
        sys.exit(f"quad failed, exit code {os.waitstatus_to_exitcode(status)}")
    print(f"64 bytes matched in {elapsed * 1000:.1f} ms, peak RSS {usage.ru_maxrss} KiB")
PY
