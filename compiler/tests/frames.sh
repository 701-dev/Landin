#!/usr/bin/env bash
# Cross-read the hosted codecs on Linux x86-64 in the pinned shell.
set -euo pipefail
refine=${1:-compiler/ada/build/$LANDIN_BUILD_TAG/debug/bin/refine}
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
nix build --no-link --print-out-paths --impure --expr \
    'with (builtins.getFlake (toString ./.)).inputs.nixpkgs.legacyPackages.x86_64-linux; [lz4.lib lz4.out zstd.bin zstd.out]' > "$work/paths"
mapfile -t libs < "$work/paths"
"$refine" compile --library=. --link=libc -L "${libs[0]}/lib" -L "${libs[3]}/lib" \
    compiler/tests/fixtures/end-to-end/frames/main.ldn -o "$work/client"
cd "$work"
PATH="${libs[1]}/bin:${libs[2]}/bin:$PATH" python3 - <<'PY'
import os
import random
import select
import subprocess


def client(mode, data, cap, status=0):
    request = bytes([mode]) + cap.to_bytes(4, 'little') + data
    p = subprocess.run(['./client'], input=request, stdout=subprocess.PIPE, timeout=10)
    if p.returncode != status or len(p.stdout) > cap:
        raise SystemExit((mode, len(data), cap, status, p.returncode, len(p.stdout)))
    return p.stdout


def drain(mode, tool):
    # Withhold the frame checksum until the client delivers the whole block.
    # A client that reads ahead after its first 8192 bytes will stall here.
    plain = b'ab' * 16384
    wire = subprocess.check_output([tool, '-c'], input=plain)
    cut = -4 if tool == 'zstd' else -8  # LZ4 also has a four-byte end mark
    with subprocess.Popen(['./client'], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          bufsize=0) as p:
        try:
            p.stdin.write(bytes([mode]) + len(plain).to_bytes(4, 'little') + wire[:cut])
            got = bytearray()
            while len(got) < len(plain):
                if not select.select([p.stdout], [], [], 5)[0]:
                    raise SystemExit(f'{tool} stalled after {len(got)} bytes')
                chunk = os.read(p.stdout.fileno(), 8192)
                assert chunk
                got.extend(chunk)
            assert got == plain
            assert p.communicate(wire[cut:], timeout=5)[0] == b''
            assert p.returncode == 0
        finally:
            if p.poll() is None:
                p.kill()


for mode, tool in [(0, 'zstd'), (2, 'lz4')]:
    drain(mode + 1, tool)
    for plain in [b'', b'a', b'ab' * 200000, random.Random(42).randbytes(262145)]:
        n = len(plain)
        frame = client(mode, plain, n + 4096)
        assert subprocess.check_output([tool, '-dc'], input=frame) == plain
        client(mode, plain, 1, 2)
        wire = subprocess.check_output([tool, '-c'], input=plain)
        assert client(mode + 1, wire, n) == plain
        assert client(mode + 1, wire * 2, n * 2) == plain * 2
        client(mode + 1, wire[:-1], n, 3)
        if n:
            client(mode + 1, wire * 2, n * 2 - 1, 2)
    print(tool, 'cross-read and limits passed')
PY
