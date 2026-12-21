"""Exchange TLS 1.3 data and alerts with OpenSSL and GnuTLS over socket pairs."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager, ExitStack
import ctypes as c
from ctypes.util import find_library
import itertools
import os
from pathlib import Path
import select
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import time


ALPN = b"http/1.1"
NAME = b"localhost"
TIMEOUT = 15
FRAGMENTS = (1, 2, 5, 17, 31)
OPENSSL_PROFILE = """openssl_conf = init
[init]
ssl_conf = tls
[tls]
system_default = profile
[profile]
Ciphersuites = {suite}
Groups = X25519
SignatureAlgorithms = ed25519
"""
GNUTLS_PROFILE = (
    b"NONE:+VERS-TLS1.3:+%s:+AEAD:+GROUP-X25519"
    b":+SIGN-EDDSA-ED25519:+CTYPE-X509"
)


def certificates(directory, openssl):
    """Issue a one-day Ed25519 root and server leaf in the core/x509 profile."""
    profile = directory / "certificates.cnf"
    profile.write_text("""[req]
distinguished_name = dn
[dn]
[root]
basicConstraints = critical,CA:TRUE,pathlen:0
keyUsage = critical,keyCertSign,cRLSign
subjectKeyIdentifier = hash
[leaf]
basicConstraints = critical,CA:FALSE
keyUsage = critical,digitalSignature
extendedKeyUsage = serverAuth
subjectAltName = DNS:localhost
subjectKeyIdentifier = hash
authorityKeyIdentifier = keyid:always
""", encoding="ascii")

    def command(*args):
        return subprocess.check_output([openssl, *args], cwd=directory, timeout=TIMEOUT)

    command("req", "-config", profile, "-new", "-x509", "-newkey", "ED25519",
            "-noenc", "-subj", "/CN=Landin TLS test root", "-days", "1",
            "-set_serial", "1", "-extensions", "root", "-keyout", "root.key",
            "-out", "root.pem")
    command("req", "-config", profile, "-new", "-newkey", "ED25519", "-noenc",
            "-subj", "/CN=localhost", "-keyout", "leaf.key", "-out", "leaf.csr")
    command("x509", "-req", "-in", "leaf.csr", "-CA", "root.pem", "-CAkey",
            "root.key", "-set_serial", "2", "-days", "1", "-extfile", profile,
            "-extensions", "leaf", "-out", "leaf.pem")
    encoded = command("pkey", "-in", "leaf.key", "-outform", "DER")
    # OpenSSL emits the Ed25519 seed as a 32-byte OCTET STRING inside PKCS #8.
    pkcs8 = bytes.fromhex("302e020100300506032b657004220420")
    if len(encoded) != len(pkcs8) + 32 or not encoded.startswith(pkcs8):
        raise ValueError("unexpected Ed25519 private key encoding")
    root, leaf = (command("x509", "-in", f"{name}.pem", "-outform", "DER")
                  for name in ("root", "leaf"))
    return root, leaf, encoded[len(pkcs8):]


def landin_prefix(server, credentials):
    root, leaf, seed = credentials
    return (struct.pack(">BQH", server, int(time.time()), len(root)) + root
            + struct.pack(">H", len(leaf)) + leaf + seed + os.urandom(64))


def openssl_peer(directory, suite):
    config = directory / "openssl.cnf"
    config.write_text(OPENSSL_PROFILE.format(suite=suite), encoding="ascii")
    # OpenSSL loads its default context profile when Python first imports ssl.
    os.environ["OPENSSL_CONF"] = str(config)
    import ssl

    @contextmanager
    def connect(wire, server):
        kind = ssl.PROTOCOL_TLS_SERVER if server else ssl.PROTOCOL_TLS_CLIENT
        context = ssl.SSLContext(kind)
        context.minimum_version = context.maximum_version = ssl.TLSVersion.TLSv1_3
        context.set_alpn_protocols([ALPN.decode("ascii")])
        suites = [suite["name"] for suite in context.get_ciphers()
                  if suite["protocol"] == "TLSv1.3"]
        if suites != [suite]:
            raise RuntimeError(f"OpenSSL did not apply the TLS test profile ({suites})")
        if server:
            context.load_cert_chain(directory / "leaf.pem", directory / "leaf.key")
        else:
            context.load_verify_locations(directory / "root.pem")
        wire.settimeout(TIMEOUT)
        with context.wrap_socket(
            wire, server_side=server, suppress_ragged_eofs=False,
            server_hostname=None if server else NAME.decode("ascii"),
        ) as tls:
            if (tls.version(), tls.cipher()[0], tls.selected_alpn_protocol()) != (
                "TLSv1.3", suite, ALPN.decode("ascii"),
            ):
                raise ValueError("OpenSSL negotiated unexpected TLS parameters")
            yield tls.recv, tls.sendall, tls.unwrap

    return connect


class Datum(c.Structure):
    _fields_ = [("data", c.c_void_p), ("size", c.c_uint)]


class GnuTLS:
    def __init__(self, library, directory, cipher):
        self.cipher = cipher
        self.lib = c.CDLL(library)
        self.directory = directory
        ptr, integer, string = c.c_void_p, c.c_int, c.c_char_p
        unsigned, size, ssize = c.c_uint, c.c_size_t, c.c_ssize_t
        for name, result, args in (
            ("alpn_get_selected_protocol", integer, [ptr, c.POINTER(Datum)]),
            ("alpn_set_protocols", integer, [ptr, c.POINTER(Datum), unsigned, unsigned]),
            ("bye", integer, [ptr, integer]),
            ("certificate_allocate_credentials", integer, [c.POINTER(ptr)]),
            ("certificate_free_credentials", None, [ptr]),
            ("certificate_set_x509_key_file", integer, [ptr, string, string, integer]),
            ("certificate_set_x509_trust_file", integer, [ptr, string, integer]),
            ("cipher_get", integer, [ptr]),
            ("cipher_get_name", string, [integer]),
            ("credentials_set", integer, [ptr, integer, ptr]),
            ("deinit", None, [ptr]),
            ("group_get", integer, [ptr]),
            ("group_get_name", string, [integer]),
            ("handshake", integer, [ptr]),
            ("handshake_set_timeout", None, [ptr, unsigned]),
            ("init", integer, [c.POINTER(ptr), unsigned]),
            ("priority_set_direct", integer, [ptr, string, c.POINTER(string)]),
            ("protocol_get_name", string, [integer]),
            ("protocol_get_version", integer, [ptr]),
            ("record_recv", ssize, [ptr, ptr, size]),
            ("record_send", ssize, [ptr, ptr, size]),
            ("record_set_timeout", None, [ptr, unsigned]),
            ("server_name_set", integer, [ptr, unsigned, ptr, size]),
            ("session_key_update", integer, [ptr, unsigned]),
            ("session_set_verify_cert", None, [ptr, string, unsigned]),
            ("strerror", string, [integer]),
            ("transport_set_int2", None, [ptr, integer, integer]),
        ):
            function = getattr(self.lib, f"gnutls_{name}")
            function.argtypes, function.restype = args, result

    def checked(self, name, *args):
        status = getattr(self.lib, f"gnutls_{name}")(*args)
        # Processing KeyUpdate can return GNUTLS_E_AGAIN before app data.
        if name == "record_recv" and status == -28:
            status = self.lib.gnutls_record_recv(*args)
        if status < 0:
            message = self.lib.gnutls_strerror(status).decode()
            raise ValueError(f"GnuTLS {name} failed ({message})")
        return status

    @contextmanager
    def connect(self, wire, server):
        pem, certificate_credentials = 1, 1
        server_flag, client_flag = 1, 2
        dns_name, alpn_mandatory, shutdown_both = 1, 1, 0
        credentials, session = c.c_void_p(), c.c_void_p()
        with ExitStack() as cleanup:
            self.checked("certificate_allocate_credentials", c.byref(credentials))
            cleanup.callback(self.lib.gnutls_certificate_free_credentials, credentials)
            self.checked("init", c.byref(session), server_flag if server else client_flag)
            cleanup.callback(self.lib.gnutls_deinit, session)
            offered = self.cipher
            if not server and self.cipher == b"CHACHA20-POLY1305":
                # Require the Landin server to honor its own preference.
                offered = b"AES-128-GCM:+CHACHA20-POLY1305"
            self.checked("priority_set_direct", session, GNUTLS_PROFILE % offered, None)
            self.checked("credentials_set", session, certificate_credentials, credentials)
            if server:
                self.checked("certificate_set_x509_key_file", credentials,
                             os.fsencode(self.directory / "leaf.pem"),
                             os.fsencode(self.directory / "leaf.key"), pem)
            else:
                roots = self.checked("certificate_set_x509_trust_file", credentials,
                                     os.fsencode(self.directory / "root.pem"), pem)
                if roots != 1:
                    raise ValueError(f"GnuTLS loaded {roots} trust anchors")
                self.checked("server_name_set", session, dns_name, NAME, len(NAME))
                self.lib.gnutls_session_set_verify_cert(session, NAME, 0)
            name_buffer = c.create_string_buffer(ALPN)
            protocol = Datum(c.addressof(name_buffer), len(ALPN))
            self.checked("alpn_set_protocols", session, c.byref(protocol), 1,
                         alpn_mandatory)
            self.lib.gnutls_transport_set_int2(session, wire.fileno(), wire.fileno())
            self.lib.gnutls_handshake_set_timeout(session, TIMEOUT * 1000)
            self.lib.gnutls_record_set_timeout(session, TIMEOUT * 1000)
            self.checked("handshake", session)
            # GNUTLS_KU_PEER asks Landin to update its sending key too.
            self.checked("session_key_update", session, 1)
            selected = Datum()
            self.checked("alpn_get_selected_protocol", session, c.byref(selected))
            version = self.lib.gnutls_protocol_get_version(session)
            cipher = self.lib.gnutls_cipher_get(session)
            group = self.lib.gnutls_group_get(session)
            if (self.lib.gnutls_protocol_get_name(version),
                    self.lib.gnutls_cipher_get_name(cipher),
                    self.lib.gnutls_group_get_name(group),
                    c.string_at(selected.data, selected.size)) != (
                        b"TLS1.3", self.cipher, b"X25519", ALPN,
                    ):
                raise ValueError("GnuTLS negotiated unexpected TLS parameters")

            def receive(count):
                output = c.create_string_buffer(count)
                read = self.checked("record_recv", session, output, count)
                return output.raw[:read]

            def send(data):
                while data:
                    written = self.checked("record_send", session, data, len(data))
                    if written == 0:
                        raise ValueError("GnuTLS wrote no bytes")
                    data = data[written:]

            def close():
                self.checked("bye", session, shutdown_both)

            yield receive, send, close


def dialogue(wire, connect, server, truncate):
    with wire, connect(wire, server) as (receive, send, close):
        def expect(message):
            received = bytearray()
            while len(received) < len(message):
                chunk = receive(len(message) - len(received))
                if not chunk:
                    raise ValueError(f"peer ended before sending {message!r}")
                received.extend(chunk)
            if received != message:
                raise ValueError(f"expected {message!r}, received {bytes(received)!r}")

        if server:
            expect(b"ping")
            send(b"po")
            send(b"ng")
        else:
            send(b"pi")
            send(b"ng")
            expect(b"pong")
        if not truncate:
            if server and receive(1) != b"":
                raise ValueError("expected peer close_notify after application data")
            close()


def relay(left, right):
    """Split writes in both directions and propagate transport EOF separately."""
    targets = {left: right, right: left}
    sizes = {wire: itertools.cycle(FRAGMENTS) for wire in targets}
    reading, writing = set(targets), set(targets)
    deadline = time.monotonic() + TIMEOUT
    for wire in targets:
        wire.settimeout(TIMEOUT)
    while reading:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError("TLS exchange timed out")
        ready, _, _ = select.select(reading, [], [], remaining)
        for source in ready:
            target = targets[source]
            try:
                data = source.recv(4096)
            except ConnectionResetError:
                data = b""
            if not data:
                reading.remove(source)
                if target in writing:
                    writing.remove(target)
                    target.shutdown(socket.SHUT_WR)
                continue
            if target not in writing:
                continue
            try:
                offset = 0
                while offset < len(data):
                    end = offset + next(sizes[source])
                    target.sendall(data[offset:end])
                    offset = end
            except (BrokenPipeError, ConnectionResetError):
                writing.remove(target)


def check_exchange(executable, credentials, connect, server, truncate):
    parent, child = socket.socketpair()
    left, right = socket.socketpair()
    with ThreadPoolExecutor(max_workers=1) as pool, tempfile.TemporaryFile() as errors:
        with parent, child, left, right:
            process = subprocess.Popen([executable], stdin=child, stdout=child, stderr=errors)
            child.close()
            try:
                parent.settimeout(TIMEOUT)
                parent.sendall(landin_prefix(server, credentials))
                peer = pool.submit(dialogue, right, connect, not server, truncate)
                relay(parent, left)
                status = process.wait(timeout=TIMEOUT)
                peer.result(timeout=TIMEOUT)
                expected = 2 if truncate else 0
                if status != expected:
                    raise ValueError(f"Landin exited {status}, expected {expected}")
            except Exception as error:
                if process.poll() is None:
                    process.kill()
                    process.wait()
                errors.seek(0)
                details = errors.read().decode(errors="replace").strip()
                raise ValueError(f"{error} (Landin stderr: {details or 'empty'})") from error


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("executable", type=Path, help="compiled Landin TLS peer")
    parser.add_argument("--openssl", default=shutil.which("openssl"),
                        help="OpenSSL executable for generating test certificates")
    parser.add_argument("--gnutls-library", default=find_library("gnutls") or "libgnutls.so.30",
                        help="GnuTLS shared library")
    profiles = {
        "chacha": ("TLS_CHACHA20_POLY1305_SHA256", b"CHACHA20-POLY1305"),
        "aes": ("TLS_AES_128_GCM_SHA256", b"AES-128-GCM"),
    }
    parser.add_argument("--suite", choices=profiles, help="exercise just this suite")
    args = parser.parse_args()
    if not args.suite:
        # OpenSSL reads its process-wide configuration once at ssl import.
        for profile in profiles:
            result = subprocess.run([sys.executable, __file__, *sys.argv[1:], "--suite", profile])
            if result.returncode:
                parser.exit(1)
        return
    suite, cipher = profiles[args.suite]
    if not args.openssl:
        parser.error("put openssl on PATH or specify --openssl")
    try:
        with tempfile.TemporaryDirectory(prefix="landin-tls-") as work:
            directory = Path(work)
            credentials = certificates(directory, args.openssl)
            providers = (("OpenSSL", openssl_peer(directory, suite)),
                         ("GnuTLS", GnuTLS(args.gnutls_library, directory, cipher).connect))
            for name, connect in providers:
                for server, role in ((False, "client"), (True, "server")):
                    for truncate, closure in ((False, "close_notify"), (True, "truncation")):
                        label = f"{suite} {name} with Landin {role}, {closure}"
                        try:
                            check_exchange(args.executable.resolve(), credentials, connect,
                                           server, truncate)
                        except ValueError as error:
                            raise ValueError(f"{label}: {error}") from error
                        print(f"{label}: passed")
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
