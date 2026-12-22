"""Run the hosted HTTPS peer over a duplex socket with each TLS implementation."""

import argparse
from ctypes.util import find_library
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts/crypto"))
import tls_peers as tls


def dialogue(connect, wire, case):
    server = case not in ("serve", "short")
    with connect(wire, server) as (receive, send, close):
        def message(request, response):
            expected, outgoing = (request, response) if server else (response, request)
            if not server and outgoing:
                send(outgoing)
            while expected:
                data = receive(len(expected))
                if not data or not expected.startswith(data):
                    raise ValueError(f"expected {expected!r}, received {data!r}")
                expected = expected[len(data):]
            if server:
                send(outgoing)

        if case in ("http-surplus", "tls-surplus"):
            # One record. In the second case the first final response ends
            # exactly at the HTTP read boundary, leaving only TLS read-ahead.
            prefix = (b"HTTP/1.1 103 Early Hints\r\n\r\n"
                      b"HTTP/1.1 200 OK\r\nContent-Length: 3\r\nX-Pad: ")
            end = b"\r\n\r\none"
            pad = 2048 - len(prefix) - len(end) if case == "tls-surplus" else 0
            message(b"GET /one HTTP/1.1\r\nHost: localhost:8443\r\n\r\n",
                    prefix + b"x" * pad + end + b"HTTP/1.1 200 OK\r\nContent-Length: 3\r\n\r\ntwo")
        if case in ("authority", "http-surplus", "tls-surplus"):
            try:
                data = receive(1)
            except (OSError, ValueError):
                return
            if data:
                raise ValueError("sent a refused request")
            return
        first = b"HEAD /one HTTP/1.1\r\nHost: localhost:8443\r\n\r\n"
        second = b"GET /two HTTP/1.1\r\nHost: localhost:8443\r\nConnection: close\r\n\r\n"
        if case == "serve":
            # Request read-ahead on the server remains legal.
            first, second = first + second, b""
        message(first, b"HTTP/1.1 200 OK\r\nContent-Length: 42\r\n\r\n")
        if case == "short":
            send(b"POST /two HTTP/1.1\r\nHost: localhost:8443\r\nContent-Length: 4\r\n\r\nabc")
            return
        message(second,
                b"HTTP/1.1 200 OK\r\n\r\ndone" if server else
                b"HTTP/1.1 200 OK\r\nContent-Length: 4\r\n\r\ndone")
        if not server:
            # The server has sent close_notify and may already have released
            # its socket. Verify its alert without racing a return write.
            if receive(1) != b"":
                raise ValueError("expected server close_notify")
        elif case != "truncate":
            close()


def check(executable, credentials, connect, events, case, origin=None):
    role, expected = {"serve": (1, 0), "fetch": (0, 0), "truncate": (0, 2),
                      "name": (2, 3), "authority": (3, 0), "short": (4, 2),
                      "http-surplus": (5, 0), "tls-surplus": (5, 0), "invalid": (6, 0)}[case]
    wire, child = socket.socketpair()
    wire.sendall(bytes([events]) + tls.landin_prefix(role, credentials))
    if origin is not None:
        wire.sendall(len(origin).to_bytes(2, "big") + origin)
    if events:
        child.setblocking(False)
    with wire, child, subprocess.Popen([executable], stdin=child, stdout=child) as peer:
        child.close()
        try:
            try:
                if origin is None:
                    dialogue(connect, wire, case)
                else:
                    wire.settimeout(tls.TIMEOUT)
                    if wire.recv(1):
                        raise ValueError(f"sent ClientHello for {origin!r}")
            except (OSError, ValueError):
                if case != "name":
                    raise
            wire.close()
            status = peer.wait(timeout=tls.TIMEOUT)
            if status != expected:
                raise ValueError(f"Landin exited {status}, expected {expected}")
        finally:
            if peer.poll() is None:
                peer.kill()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("executable", type=Path)
    parser.add_argument("--gnutls-library", default=find_library("gnutls") or "libgnutls.so.30")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as work:
        directory = Path(work)
        credentials = tls.certificates(directory, shutil.which("openssl"))
        for events in (False, True):
            for origin in (b"", b":443", b"host/path", b"bad name", b"a..b", b"-bad",
                           b"bad-", b"127.0.0.1", b"bad\0name", b"x" * 64, b"host:65536"):
                check(args.executable.resolve(), credentials, None, events, "invalid", origin)
            print("events" if events else "blocking", "invalid origins emitted no bytes")
        for name, connect in (
            ("OpenSSL", tls.openssl_peer(directory, "TLS_CHACHA20_POLY1305_SHA256")),
            ("GnuTLS", tls.GnuTLS(args.gnutls_library, directory, b"CHACHA20-POLY1305").connect),
        ):
            for events in (False, True):
                for case in ("fetch", "serve", "truncate", "name", "authority", "short",
                             "http-surplus", "tls-surplus"):
                    print(name, "events" if events else "blocking", case, flush=True)
                    check(args.executable.resolve(), credentials, connect, events, case)


if __name__ == "__main__":
    main()
