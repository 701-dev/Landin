# A BlueZ peer for the BLE central

The [replay](../fixtures/runtime/library-shared-ble/main.ldn) supplies
controller reports and ATT packets. This Linux check uses the heart rate
peripheral from [BlueZ 5.82](https://www.kernel.org/pub/linux/bluetooth/bluez-5.82.tar.xz).
It runs the server on a Unix sequenced-packet socket. No adapter, radio,
Bluetooth daemon or privileges are needed. The wrapper replaces the
listener and command prompt. BlueZ provides the attribute database,
request handling, subscription callbacks and measurement timer.

In the development shell, set `BLUEZ` to an absolute path to a fresh,
unpacked copy of that release. Run from the repository root in Bash.
The second build reserves one more handle in the GAP service in the
temporary copy, moving the heart rate service and both handles.

```sh
out=$(mktemp -d)
r=compiler/ada/build/$LANDIN_BUILD_TAG/debug/bin/refine
"$r" compile --root=. --library=. compiler/tests/ble/main.ldn -o "$out/client"
cp -R "$BLUEZ" "$out/source"
cp compiler/tests/ble/peer.c "$out/source/"
(
    set -e
    cd "$out/source"
    build_peer() {
        gcc -I. -ffunction-sections -fdata-sections -Wl,--gc-sections peer.c \
            src/shared/{att,gatt-server,gatt-db,crypto,queue,util,io-mainloop,timeout-mainloop,mainloop,mainloop-notify}.c \
            lib/{uuid,bluetooth}.c -o "$1"
    }
    build_peer ../first
    sed -i 's/true, 6);/true, 7);/' tools/btgatt-server.c
    build_peer ../second
)
timeout 20 python3 compiler/tests/ble/interop.py "$out/client" "$out/first" "$out/second"
```

Each line gives a request and its response in hex. Expect writes
`120e000100` and `120f000100`, each acknowledged by `13`. The two
notifications begin with `1b0d00` and `1b0e00`. The heart rates vary.
The bridge prefixes each packet on the pipes with its length and reports
disconnect with a zero length. One Landin process must deliver a value on
each connection. This checks ATT interoperability above the link layer.
