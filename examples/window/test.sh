#!/usr/bin/env bash
# Run from the repository root with refine on PATH.
set -euo pipefail
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
demo=examples/window
refine compile --library=. --root=. --emit=asm "$demo/native/main.ldn" -o "$tmp/scene.s"
cc "$demo/headless.c" "$tmp/scene.s" -o "$tmp/headless"
"$tmp/headless" < "$demo/replay.txt" > "$tmp/reference"
test "$(wc -c < "$tmp/reference")" -eq 29376

if [[ $(uname) == Darwin ]]; then
    clang -Wall -Werror -fobjc-arc -framework AppKit -framework QuartzCore \
        -Iruntime/window runtime/window/appkit.m "$demo/native/demo.m" "$tmp/scene.s" -o "$tmp/demo"
    "$tmp/demo" caller < "$demo/replay.txt" > "$tmp/caller"
    "$tmp/demo" platform < "$demo/replay.txt" > "$tmp/platform"
    cmp "$tmp/caller" "$tmp/reference"
    cmp "$tmp/platform" "$tmp/reference"
    echo "AppKit caller and platform captures match headless"
fi

if [[ ${1:-} == --browser ]]; then
    refine compile --library=. --root=. --target=wasm32 "$demo/browser/main.ldn" -o "$tmp/scene.wasm"
    cp "$demo/browser/index.html" "$demo/browser/wake.js" "$demo/replay.txt" runtime/window/canvas.mjs "$tmp"
    test_script=$PWD/$demo/browser/test.py
    (cd "$tmp" && python3 "$test_script" reference)
fi

if [[ ${1:-} == --graphics ]]; then
    refine compile --library=. --root=. --target=wasm32-browser "$demo/browser/main.ldn" -o "$tmp/worker.wasm"
    cp "$demo/browser/graphics.html" "$demo/replay.txt" runtime/window/canvas.mjs \
        runtime/browser/{host,worker,graphics}.mjs runtime/browser/window.wgsl "$tmp"
    test_script=$PWD/$demo/browser/graphics.py
    (cd "$tmp" && python3 "$test_script")
fi
