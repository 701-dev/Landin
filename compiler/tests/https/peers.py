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
            if not server:
                send(outgoing)
            while expected:
                data = receive(len(expected))
                if not data or not expected.startswith(data):
                    raise ValueError(f"expected {expected!r}, received {data!r}")
                expected = expected[len(data):]
            if server:
                send(outgoing)

        if case == "authority":
            try:
                data = receive(1)
            except (OSError, ValueError):
                return
            if data:
                raise ValueError("sent request to another authority")
            return
        message(b"HEAD /one HTTP/1.1\r\nHost: localhost:8443\r\n\r\n",
                b"HTTP/1.1 200 OK\r\nContent-Length: 42\r\n\r\n")
        if case == "short":
            send(b"POST /two HTTP/1.1\r\nHost: localhost:8443\r\nContent-Length: 4\r\n\r\nabc")
            return
        message(b"GET /two HTTP/1.1\r\nHost: localhost:8443\r\nConnection: close\r\n\r\n",
                b"HTTP/1.1 200 OK\r\n\r\ndone" if server else
                b"HTTP/1.1 200 OK\r\nContent-Length: 4\r\n\r\ndone")
        if not server:
            # The server has sent close_notify and may already have released
            # its socket. Verify its alert without racing a return write.
            if receive(1) != b"":
                raise ValueError("expected server close_notify")
        elif case != "truncate":
            close()


def check(executable, credentials, connect, events, case):
    role, expected = {"serve": (1, 0), "fetch": (0, 0), "truncate": (0, 2),
                      "name": (2, 3), "authority": (3, 0), "short": (4, 2)}[case]
    wire, child = socket.socketpair()
    wire.sendall(bytes([events]) + tls.landin_prefix(role, credentials))
    if events:
        child.setblocking(False)
    with wire, child, subprocess.Popen([executable], stdin=child, stdout=child) as peer:
        child.close()
        try:
            try:
                dialogue(connect, wire, case)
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
        for name, connect in (
            ("OpenSSL", tls.openssl_peer(directory, "TLS_CHACHA20_POLY1305_SHA256")),
            ("GnuTLS", tls.GnuTLS(args.gnutls_library, directory, b"CHACHA20-POLY1305").connect),
        ):
            for events in (False, True):
                for case in ("fetch", "serve", "truncate", "name", "authority", "short"):
                    print(name, "events" if events else "blocking", case, flush=True)
                    check(args.executable.resolve(), credentials, connect, events, case)


if __name__ == "__main__":
    main()
