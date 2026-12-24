#!/usr/bin/env bash
# From the repository root on macOS with refine on PATH.
set -euo pipefail
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
demo=examples/gpu/metal
refine compile --library=. --root=. --emit=asm "$demo/trial/main.ldn" -o "$tmp/exchange.s"
clang -Wall -Werror -fobjc-arc -framework Metal -framework Foundation \
    "$demo/bridge.m" "$demo/peer.m" "$tmp/exchange.s" -o "$tmp/exchange"
"$tmp/exchange"
