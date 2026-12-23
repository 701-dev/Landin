"""Run a hosted peer against the compiled ethernet-stream fixture executable.

Pass --record to replace the fixture transcript after a successful exchange.
"""
import argparse
from pathlib import Path
from struct import pack, unpack
import subprocess

A, B = bytes.fromhex("020000000001"), bytes.fromhex("020000000002")
X, Y = bytes([192, 0, 2, 1]), bytes([192, 0, 2, 2])
FF = b"\xff" * 6
ROOT = Path(__file__).resolve().parents[1] / "fixtures/runtime/ethernet-stream"


def check(data):
    data += bytes(len(data) % 2)
    total = sum(unpack(f"!{len(data)//2}H", data))
    while total >> 16:
        total = (total & 65535) + (total >> 16)
    return pack("!H", 65535 - total)


def ip(src, dst, proto, header, offset, body):
    size = len(header) + len(body)
    pseudo = src + dst + pack("!HH", proto, size)
    value = check(pseudo + header + body)
    packet = header[:offset] + value + header[offset + 2:] + body
    h = pack("!BBHHHBBH", 69, 0, size + 20, 0, 16384, 64, proto, 0) + src + dst
    return b"\x08\x00" + h[:10] + check(h) + h[12:] + packet


def dhcp(kind, extra=b"", xid=1234, cookie=0x63825363):
    client = kind in (1, 3)
    h = pack("!BBBBIHH", 1 if client else 2, 1, 6, 0, xid, 0, 32768)
    h += bytes(4) + (bytes(4) if client or kind == 6 else X) + bytes(8) + A
    h = h.ljust(236, b"\0") + pack("!I", cookie) + bytes([53, 1, kind])
    if kind == 3:
        h += bytes([50, 4]) + X
    if kind != 1:
        h += bytes([54, 4]) + Y
    if not client:
        h += bytes([51, 4, 0, 0, 0, 2])
    h = (h + extra + b"\xff").ljust(300, b"\0")
    ports = (68, 67) if client else (67, 68)
    return FF + (A if client else B) + ip(bytes(4) if client else Y, FF[:4], 17,
                                         pack("!4H", *ports, 308, 0), 6, h)


def arp(client, query):
    a, b, x, y = (A, B, X, Y) if client else (B, A, Y, X)
    return ((FF if query else b) + a + pack("!5H", 2054, 1, 2048, 1540, 1 if query else 2)
            + a + x + (bytes(6) if query else b) + y + bytes(18))


def tcp(client, seq, ack, flags, body=b"", options=b"", window=256, offset=None):
    ports = (7001, 7002) if client else (7002, 7001)
    words = 5 + len(options) // 4 if offset is None else offset
    h = pack("!HHIIBBHHH", *ports, seq, ack, words << 4, flags, window, 0, 0)
    return ((B + A if client else A + B) + ip(X if client else Y, Y if client else X,
                                               6, h + options, 16, body)).ljust(60, b"\0")


def encode(data):
    return bytes(65 + int(c, 16) for c in data.hex())


def exchange(step):
    step("E")
    step("D", want=dhcp(1))
    step("D", want=dhcp(1))  # Lost discover
    step("L", dhcp(2, cookie=0), "discard")
    step("L", dhcp(2, xid=999), "discard")
    step("L", dhcp(2, b"\x01\xff"), "discard")
    step("L", dhcp(2))
    step("D", want=dhcp(3))
    step("L", dhcp(6))
    step("Q", want="discard")
    step("D", want=dhcp(1))
    step("L", dhcp(2))
    step("D", want=dhcp(3))
    step("L", dhcp(5))
    step("Q", want=arp(True, True))
    step("A", arp(False, True), arp(True, False))
    step("A", arp(False, False))
    for _ in range(2):
        step("T", want=tcp(True, 4294967294, 0, 2))
    step("R", tcp(False, 100, 4294967295, 18, options=bytes.fromhex("02040218")))
    step("T", want=tcp(True, 4294967295, 101, 16))
    step("R", tcp(False, 100, 4294967295, 18))
    step("T", want=tcp(True, 4294967295, 101, 16))
    step("W", bytes(257), "full")
    step("W", b"hello")
    step("R", tcp(False, 101, 4, 16), "discard")
    step("W", b"busy", "full")
    for _ in range(2):  # Lost segment
        step("T", want=tcp(True, 4294967295, 101, 24, b"hello"))
    step("R", tcp(False, 101, 1, 16, window=2))
    step("T", want=tcp(True, 1, 101, 24, b"ll"))
    step("R", tcp(False, 101, 1, 16, window=0))
    step("T", want=tcp(True, 1, 101, 16))
    step("R", tcp(False, 101, 1, 16, window=3))
    step("T", want=tcp(True, 1, 101, 24, b"llo"))
    step("R", tcp(False, 101, 5, 16), "discard")
    step("R", tcp(False, 101, 4, 24, bytes(257)), "full")
    step("R", tcp(False, 106, 4, 24, b"!"))
    packet = tcp(False, 101, 4, 24, b"world")
    step("R", tcp(False, 101, 4, 24, b"world", offset=4), "discard")
    step("R", packet[:22] + b"\0" + packet[23:], "discard")
    step("R", packet[:54] + b"X" + packet[55:], "discard")
    step("R", packet, b"world")
    step("R", packet)  # Lost ACK
    step("T", want=tcp(True, 4, 106, 16))
    # A stale ACK cannot roll back the window or block fresh bytes.
    step("R", tcp(False, 106, 3, 24, b"!", window=0), b"!")
    step("R", tcp(False, 104, 4, 25, b"ld!?"), b"?")
    step("R", tcp(False, 109, 5, 16))
    step("T", want=tcp(True, 4, 109, 17))
    step("R", tcp(False, 109, 5, 16))
    step("T", want="discard")
    step("A", arp(False, False))
    # Shrink before the first send. ACKs must cover only emitted bytes.
    step("T", want=tcp(True, 4294967294, 0, 2))
    step("R", tcp(False, 4294967293, 4294967295, 18))
    step("W", b"abc")
    step("R", tcp(False, 4294967294, 4294967295, 16, window=1))
    step("T", want=tcp(True, 4294967295, 4294967294, 24, b"a"))
    step("R", tcp(False, 4294967294, 2, 16), "discard")
    step("R", tcp(False, 4294967294, 0, 24, b"xyz", window=0), b"xyz")
    step("R", tcp(False, 1, 4294967295, 24, b"!", window=2), b"!")
    step("T", want=tcp(True, 0, 2, 16))
    step("R", tcp(False, 4294967295, 0, 24, b"yz!?", window=2), b"?")
    step("T", want=tcp(True, 0, 3, 24, b"bc"))
    step("R", tcp(False, 2, 2, 17, b"?", window=0))
    step("T", want=tcp(True, 2, 4, 16))
    step("R", tcp(False, 4, 2, 16))
    step("T", want=tcp(True, 2, 4, 17))
    step("R", tcp(False, 4, 3, 16))
    step("A", arp(False, False))
    step("E")
    step("T", want=tcp(True, 4294967294, 0, 2))
    step("R", tcp(False, 100, 4294967295, 18))
    step("T", want=tcp(True, 4294967295, 101, 16))
    step("W", bytes(range(256)))
    step("T", want=tcp(True, 4294967295, 101, 24, bytes(range(256))))
    step("R", tcp(False, 101, 255, 24, bytes(range(256))), bytes(range(256)))
    step("E")
    step("T", want="discard")
    step("D", want=dhcp(1))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("program")
    parser.add_argument("--record", action="store_true")
    args = parser.parse_args()
    requests, replies = bytearray(), bytearray()
    with subprocess.Popen([args.program], stdin=subprocess.PIPE, stdout=subprocess.PIPE) as p:
        def step(op, data=b"", want=b""):
            line = op.encode() + encode(data) + b"\n"
            requests.extend(line)
            p.stdin.write(line)
            p.stdin.flush()
            expected = (b"!" + want.encode() if isinstance(want, str) else encode(want)) + b"\n"
            got = p.stdout.readline()
            if got != expected:
                raise ValueError((requests.count(10), op, got, expected))
            replies.extend(got)

        try:
            exchange(step)
        finally:
            p.stdin.close()
        if p.wait() != 42:
            raise ValueError(p.returncode)
    for name, data in [("input", requests), ("output", replies)]:
        path = ROOT / (name + ".txt")
        if args.record:
            path.write_bytes(data)
        elif path.read_bytes() != data:
            raise ValueError(path)
    print(requests.count(10), "exchanges passed")


if __name__ == "__main__":
    main()
