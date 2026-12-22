"""Exercise both roles over TLS 1.3 with hyper-h2 and OpenSSL."""
from pathlib import Path
import socket
import subprocess
import sys
import tempfile

import h2.config
import h2.connection
import h2.events
import h2.settings
import hpack

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts/crypto"))
import tls_peers as tls


def exchange(receive, send, server, malformed):
    peer = h2.connection.H2Connection(config=h2.config.H2Configuration(client_side=not server))
    peer.initiate_connection()
    if malformed:
        send(peer.data_to_send() + malformed)
        return
    if not server:
        peer.update_settings({h2.settings.SettingCodes.INITIAL_WINDOW_SIZE: 3})
        peer.ping(b"12345678")
        for stream in (1, 3):
            peer.send_headers(stream, [(b":method", b"GET"), (b":scheme", b"https"),
                                       (b":authority", b"localhost"), (b":path", b"/"),
                                       (b"x-marker", b"repeated")], end_stream=True)
    send(peer.data_to_send())
    bodies = {1: b"", 3: b""}
    requests = []
    ping = released = sent = False
    while True:
        chunk = receive(16384)
        if not chunk:
            raise ValueError("missing GOAWAY")
        for event in peer.receive_data(chunk):
            if isinstance(event, h2.events.RequestReceived):
                requests.append(event.stream_id)
                assert dict(event.headers)[b":authority"] == b"localhost"
                peer.send_headers(event.stream_id, [(b":status", b"200")])
                if event.stream_id == 1:
                    for n in (16384, 16384, 16384, 16383):
                        peer.send_data(1, b"x" * n)
            elif isinstance(event, h2.events.WindowUpdated) and event.stream_id == 1:
                assert sent and event.delta == 65535
                released = True
                peer.send_data(1, b"end", end_stream=True)
            elif isinstance(event, h2.events.PingAckReceived):
                ping = event.ping_data == b"12345678"
            elif isinstance(event, h2.events.DataReceived):
                bodies[event.stream_id] += event.data
                if event.stream_id == 3:
                    assert event.stream_ended and bodies[1] == b"sta"
                    peer.increment_flow_control_window(1, 1)
                    peer.increment_flow_control_window(1, 1)
                else:
                    assert bool(event.stream_ended) == (bodies[1] == b"stall")
            elif isinstance(event, h2.events.ConnectionTerminated):
                assert event.error_code == 0
                if server:
                    assert requests == [1, 3] and released
                else:
                    assert ping and bodies == {1: b"stall", 3: b"ok"}
                return
        if server and requests == [1, 3] and not sent and peer.local_flow_control_window(3) >= 2:
            assert peer.local_flow_control_window(1) == 0
            peer.send_data(3, b"ok", end_stream=True)
            sent = True
        pending = peer.data_to_send()
        if pending:
            send(pending)


def check(connect, credentials, role, malformed=b"", expected=0):
    wire, child = socket.socketpair()
    with wire, child, subprocess.Popen([sys.argv[1]], stdin=child, stdout=child) as peer:
        child.close()
        try:
            wire.sendall(tls.landin_prefix(role, credentials))
            server = not (role & 1)
            with connect(wire, server) as (receive, send, _):
                exchange(receive, send, server, malformed)
                status = peer.wait(timeout=tls.TIMEOUT)
                if status != expected:
                    raise ValueError(f"{role=} {malformed[:24]!r}: exited {status}, expected {expected}")
        finally:
            if peer.poll() is None:
                peer.kill()


def frame(kind, flags, stream, payload):
    return (len(payload).to_bytes(3, "big") + bytes([kind, flags])
            + stream.to_bytes(4, "big") + payload)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        directory = Path(tmp)
        credentials = tls.certificates(directory, "openssl")
        tls.ALPN = b"h2"
        connect = tls.openssl_peer(directory, "TLS_CHACHA20_POLY1305_SHA256")
        # Low bit selects the Landin server. In refusal mode (bit 1)
        # the upper bits count valid frames before the offending frame.
        timestamp = subprocess.run([sys.argv[1]], input=b"\0\x80" + bytes(7), timeout=tls.TIMEOUT)
        if timestamp.returncode != 1:
            raise ValueError("expected refusal of an out-of-range timestamp")
        check(connect, credentials, 0)
        check(connect, credentials, 1)
        refusals = []

        def reject(server, bad, *valid, expected=2):
            mode = (len(valid) << 2) | 2 | int(server)
            check(connect, credentials, mode, b"".join(valid) + bad, expected)
            refusals.append(bad)

        def request(path, authority=b"localhost", method=b"GET"):
            block = hpack.Encoder().encode([(b":method", method), (b":scheme", b"https"),
                                            (b":authority", authority), (b":path", path)])
            return frame(1, 5, 3, block)

        for bad in [
            frame(8, 0, 0, bytes(4)), frame(8, 0, 0, bytes.fromhex("7fffffff")),
            frame(4, 0, 0, bytes.fromhex("000480000000")), frame(6, 0, 1, bytes(8)),
            frame(0, 0, 1, b"idle"), frame(9, 4, 1, b""), frame(1, 12, 1, b"\x01"),
            frame(1, 0, 1, b"") + frame(9, 4, 3, b""),
            frame(1, 4, 1, b"\x80"), frame(1, 4, 1, b"\x82\x82\x87\x84\x01\x01a"),
        ]:
            reject(True, bad)
        reject(True, bytes.fromhex("004001000000000001"), expected=3)
        for path in (b"/%", b"/%2", b"/?x=%", b"/?x=%rr", b"/a#frag", b"/[", b"*"):
            reject(True, request(path))
        for authority in (b"localhost#part", b"host?x", b"local..host", b"-host", b"host:bad"):
            reject(True, request(b"/", authority))
        for server in (True, False):
            for kind in (3, 8):
                # Stream 3 skips 1, leaving 2 idle. PRIORITY on 2 and
                # late controls on closed stream 1 remain legal.
                valid = []
                if server:
                    valid.append(request(b"*", method=b"OPTIONS") if kind == 3 else
                                 request(b"//a%2Fb?x=%23/?"))
                valid.extend([frame(2, 0, 2, bytes(5)), frame(kind, 0, 1, bytes.fromhex("00000001"))])
                reject(server, frame(kind, 0, 2, bytes.fromhex("00000001")), *valid)
            high = frame(7, 0, 0, bytes.fromhex("0000000300000000"))
            low = frame(7, 0, 0, bytes.fromhex("0000000100000000"))
            reject(server, high, high, low)
        reject(False, frame(5, 4, 3, bytes(4)))
        reject(False, frame(4, 0, 0, bytes.fromhex("000200000001")))
        reject(False, frame(0, 1, 3, b"before headers"))
        for status in (b"101", b"bad"):
            reject(False, frame(1, 5, 3, hpack.Encoder().encode([(b":status", status)])))
        head = hpack.Encoder().encode([(b":status", b"200"), (b"content-length", b"2")])
        reject(False, frame(0, 1, 3, b"x"), frame(1, 4, 3, head))
        print(f"HTTP/2: both roles, two stalled streams and {len(refusals)} protocol refusals passed")
