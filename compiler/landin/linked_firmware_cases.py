"""Check the linked firmware probe against recorded Ada driver refusals."""
import struct
import subprocess
import sys

from firmware_cases import ROOT


def section(data, wanted):
    start, = struct.unpack_from("<I", data, 32)
    step, count, names = struct.unpack_from("<3H", data, 46)
    strings, = struct.unpack_from("<I", data, start + names * step + 16)
    for i in range(count):
        header = start + i * step
        index, = struct.unpack_from("<I", data, header)
        if data[strings + index:].split(b"\0", 1)[0] == wanted:
            offset, = struct.unpack_from("<I", data, header + 16)
            return header, offset
    raise AssertionError(wanted)


def cases(root):
    for mode, name in ((b"0", "breaks-contract"), (b"0", "reaches-the-stack"),
                       (b"1", "copies-reset"), (b"1", "leaves-copied-text-unloaded"),
                       (b"2", "places-at-zero")):
        path = root / ("firmware-linker-script-" + name)
        expected = (path / "expected.txt").read_bytes()
        fault = expected.split(b"linker script contract, ", 1)[1].split(b" (D546)", 1)[0]
        yield name, mode + (path / "linked.elf").read_bytes(), fault

    archive = bytearray((root / "firmware-archive-with-constructor/linked.elf").read_bytes())
    yield "constructor", b"f" + archive, b"1.init_array"
    header, _ = section(archive, b".init_array")
    for kind, flags, expected in ((1, 0x402, b"2.init_array"), (6, 0, b"3.init_array"),
                                  (1, 0x400, b"0")):
        struct.pack_into("<II", archive, header + 4, kind, flags)
        yield "archive-" + str(flags), b"f" + archive, expected

    for mode, name in ((b"s", "boot-stage-too-long"), (b"b", "image-block-not-as-emitted")):
        path = root / name
        raw = bytearray((path / "assembled.o").read_bytes())
        expected = (path / "expected.txt").read_bytes().split(b"]: ", 1)[1].split(b" (D", 1)[0]
        yield name, mode + raw, expected
        if mode == b"b":
            _, start = section(raw, b".embedded_block")
            struct.pack_into("<I", raw, start + 16, 0xab123579)
            yield "valid-block", mode + raw, b""
        else:
            header, start = section(raw, b".boot2")
            struct.pack_into("<I", raw, header + 20, 256)
            request = mode + raw
            crc = 0xffffffff
            for b in raw[start:start + 252]:
                crc ^= b << 24
                for _ in range(8):
                    crc = ((crc << 1) ^ (0x04c11db7 if crc >> 31 else 0)) & 0xffffffff
            struct.pack_into("<I", raw, start + 252, crc)
            yield "sealed-stage", request, bytes(raw)

    yield "not-elf", b"0", b"the linked image is not a 32-bit little-endian Arm executable"
    yield "no-foreign", b"f", b"0"


def compare(command):
    root = ROOT / "compiler/tests/fixtures/end-to-end"
    for count, (name, data, expected) in enumerate(cases(root), 1):
        actual = subprocess.check_output(command, input=data, timeout=30)
        if actual != expected:
            raise AssertionError((name, actual[:512], expected[:512]))
    print(count, "firmware object and image checks passed", flush=True)


if __name__ == "__main__":
    compare(sys.argv[1:])
