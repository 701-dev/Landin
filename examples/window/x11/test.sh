#!/usr/bin/env bash
# From the repository root, with refine, Xlib development files and Xvfb.
set -euo pipefail
tmp=$(mktemp -d)
trap 'if [[ -n ${server:-} ]]; then kill "$server" || true; wait "$server" || true; fi; rm -rf "$tmp"' EXIT
cc -std=c11 -Wall -Wextra -Werror -c runtime/window/x11.c -o "$tmp/x11.o"
cc -std=c11 -Wall -Wextra -Werror -c examples/window/x11/probe.c -o "$tmp/probe.o"
ar rcs "$tmp/liblandin_x11.a" "$tmp/x11.o" "$tmp/probe.o"
refine compile --library=. --root=. --link=libc -L"$tmp" examples/window/x11/main.ldn -o "$tmp/test"
status=0
DISPLAY= "$tmp/test" || status=$?
test "$status" = 2
mkfifo "$tmp/display"
Xvfb -displayfd 3 -screen 0 640x480x24 -nolisten tcp 3>"$tmp/display" &
server=$!
read -r number <"$tmp/display"
DISPLAY=:$number timeout 10 "$tmp/test"
