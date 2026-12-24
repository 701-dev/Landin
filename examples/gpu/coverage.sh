#!/usr/bin/env bash
# From the repository root with refine on PATH. No cross linker required.
set -euo pipefail
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT

for target in linux-x86-64 linux-arm64 linux-rv64 windows-x86-64 windows-arm64 \
              freebsd-x86-64 freebsd-arm64 darwin-arm64 wasm32 wasm32-browser \
              wasm32-wasi cortex-m0 rv32 xtensa; do
    case "$target" in
        wasm*) options=() ;;
        *) options=(--emit=asm) ;;
    esac
    for source in compiler/tests/fixtures/runtime/library-shared-{graphics,glyphs,display}/main.ldn \
                  examples/gpu/{fake,compute/browser}/main.ldn; do
        refine compile --root=. --library=. --target="$target" "${options[@]}" \
            "$source" -o "$tmp/output"
        echo "$target $source"
    done
done
