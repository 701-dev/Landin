#!/usr/bin/env bash
# From the repository root with refine on PATH.
set -euo pipefail
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
demo=examples/gpu/compute
if [[ ${1:-} == --browser ]]; then
    refine compile --library=. --root=. --target=wasm32 "$demo/browser/main.ldn" -o "$tmp/compute.wasm"
    cp "$demo"/browser/{compute.mjs,index.html,test.py} "$demo/vector.wgsl" "$tmp"
    (cd "$tmp" && python3 test.py)
    exit
fi
extra=()
if [[ ${1:-} == --ops ]]; then
    demo=$demo/ops
    extra+=("$demo/native/ops.c")
    shift
fi
resources=$(cd "${1:?supply wgpu/resources or --browser}" && pwd)
refine compile --library=. --root=. --emit=asm "$demo/native/main.ldn" -o "$tmp/compute.s"
common=("${extra[@]}" -O3 -Wall -Werror -I"$resources" examples/gpu/native/bridge.c "$demo/native/run.c" "$tmp/compute.s")
if [[ $(uname) == Darwin ]]; then
    ln -s "$resources/libwgpu_native-release.dylib" "$tmp/libwgpu_native.dylib"
    clang "${common[@]}" -L"$tmp" -lwgpu_native -Wl,-rpath,"$tmp" -o "$tmp/run"
else
    cc "${common[@]}" -L"$resources" -lwgpu_native-release -Wl,-rpath,"$resources" -o "$tmp/run"
fi
cd "$demo"
"$tmp/run"
