#!/usr/bin/env bash
# From the repository root, with refine on PATH.
set -euo pipefail
resources=$(cd "${1:?supply the wgpu/resources directory}" && pwd)
shift
tmp=$(mktemp -d)
tmp=$(cd "$tmp" && pwd)
trap 'rm -rf "$tmp"' EXIT
demo=examples/gpu/surface
refine compile --library=. --root=. --emit=asm "$demo/main.ldn" -o "$tmp/frame.s"
common=(-Wall -Werror -I"$resources" examples/gpu/native/bridge.c "$tmp/frame.s")
if [[ $(uname) == Darwin ]]; then
    # The wheel filename differs from the install name.
    ln -s "$resources/libwgpu_native-release.dylib" "$tmp/libwgpu_native.dylib"
    clang "${common[@]}" -x objective-c -fobjc-arc "$demo/window.c" \
        -framework AppKit -framework QuartzCore -L"$tmp" -lwgpu_native \
        -Wl,-rpath,"$tmp" -o "$tmp/tile"
else
    cc "${common[@]}" "$demo/window.c" -lX11 -L"$resources" \
        -lwgpu_native-release -Wl,-rpath,"$resources" -o "$tmp/tile"
fi
cd "$demo"
"$tmp/tile" "$@"
