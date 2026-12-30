"""Compare the standalone Landin ESP image writer and reader with linked driver products."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import struct
import subprocess

from firmware_cases import ROOT, extent

TARGETS = {
    "esp32": ("xtensa", "xtensa-esp32", 94),
    "esp32s3": ("xtensa", "xtensa-esp32s3", 94),
    "esp32c3": ("rv32", "rv32imc", 243),
    "esp32c5": ("rv32", "rv32imac", 243),
}


def build(refine, output):
    """Build the standalone probe once, returning commands for check()."""
    output = Path(output).resolve()
    output.mkdir(parents=True, exist_ok=True)
    programs = []
    for target, prefix in (("x86-64", []), ("arm64", ["qemu-aarch64"])):
        binary = output / ("esp-probe-" + target)
        subprocess.run([Path(refine).resolve(), "compile", "--root=.", "--library=.",
                        "--link=libc", "--target=linux-" + target,
                        "compiler/landin/esp_probe", "-o", binary],
                       check=True, cwd=ROOT, timeout=300)
        programs.append([*prefix, binary])
    return programs


def profile(device):
    # Read the profile apart from the driver's report and image.
    source = (ROOT / "devices/descriptions" / device / "memory.ldn").read_text()
    fields, = re.findall(r'^compiler\.esp_image\((.*)\)$', source, re.M)
    chip, minimum, maximum, offset = map(extent, fields.split(","))
    regions = [(extent(start), extent(size)) for start, size in re.findall(
        r'^linker\.region\("\w+", (.*?), (.*?), "\w+"\)', source, re.M)]
    return struct.pack(">HHHHIB", TARGETS[device][2], chip, minimum, maximum, offset,
                       len(regions)) + b"".join(struct.pack(">II", *r) for r in regions)


def probe(command, facts, elf, image=None, *, status=0, label="make"):
    request = bytes([image is not None]) + facts + struct.pack(">I", len(elf)) + elf
    if image is not None:
        request += struct.pack(">I", len(image)) + image
    result = subprocess.run(command, input=request, capture_output=True, timeout=30)
    if result.returncode != status or ((status or image is not None) and result.stdout):
        raise ValueError(f"{label} {command} expected {status}, got {result.returncode}, "
                         f"{len(result.stdout)} output bytes, stderr {result.stderr!r}")
    return result.stdout


def sample(facts, count):
    """Small ELF with a three-byte load, exercising padding even for aligned driver ELFs."""
    machine, chip, minimum, maximum = struct.unpack_from(">4H", facts)
    entry, = struct.unpack_from(">I", facts, 13)
    # Include a BSS-only load which must consume no image segment.
    sections = 52 + (count + 1) * 32
    payload = sections + (count + 3) * 40
    table = payload + count * 4
    names = b"\0_landin_firmware_entry\0"
    elf = bytearray(table + 32)
    struct.pack_into("<7s9xHHIIIIIHHHHHH", elf, 0, b"\x7fELF\1\1\1", 2, machine,
                     1, entry, 52, sections, 0, 52, 32, count + 1, 40, count + 3, 0)
    bss = entry + 4 * count
    struct.pack_into("<8I", elf, 52 + count * 32, 1, 0, bss, bss, 0, 64, 6, 4)
    struct.pack_into("<10I", elf, sections + 40, 0, 2, 0, 0, table, 32, 2, 1, 4, 16)
    struct.pack_into("<10I", elf, sections + 80, 0, 3, 0, 0, table + 32, len(names), 0, 0, 1, 0)
    struct.pack_into("<IIIBBH", elf, table + 16, 1, entry, 3, 0x12, 0, 3)
    elf += names
    image = bytearray(struct.pack("<BBBBIB3xHBHH4xB", 0xe9, count, 2, 32, entry, 0xee,
                                  chip, 0, minimum, maximum, 1))
    checksum = 0xef
    for i in range(count):
        address, first = entry + 4 * i, payload + 4 * i
        struct.pack_into("<8I", elf, 52 + i * 32, 1, first, address, address, 3, 4, 5, 4)
        struct.pack_into("<10I", elf, sections + (3 + i) * 40, 0, 1, 2, address, first, 3, 0, 0, 1, 0)
        elf[first:first + 4] = bytes([1, i + 1, 3, 255])
        image += struct.pack("<II4B", address, 4, 1, i + 1, 3, 0)
        checksum ^= 1 ^ (i + 1) ^ 3
    image += bytes(15 - len(image) % 16) + bytes([checksum])
    return bytes(elf), bytes(image) + hashlib.sha256(image).digest()


def refusals(command, facts):
    elf, image = sample(facts, 16)
    if probe(command, facts, elf).partition(b"\n")[2] != image:
        raise ValueError(f"{command} wrong 16-segment image")
    probe(command, facts, elf, image, label="16 segments")
    probe(command, facts, sample(facts, 17)[0], status=15, label="17 segments")
    probe(command, facts, elf[:51], status=10, label="short ELF")

    def change(at, value):
        return elf[:at] + struct.pack("<I", value) + elf[at + 4:]

    first, = struct.unpack_from("<I", elf, 56)
    sections, = struct.unpack_from("<I", elf, 32)
    late_start = bytearray(elf)
    struct.pack_into("<I", late_start, 56, first + 1)
    struct.pack_into("<I", late_start, 68, 2)
    for label, bad, status in (
        ("ELF class", elf[:4] + b"\2" + elf[5:], 10),
        ("byte order", elf[:5] + b"\2" + elf[6:], 10),
        ("machine", elf[:18] + struct.pack("<H", 40) + elf[20:], 10),
        ("program headers", change(28, 0xffffffff), 11),
        ("section headers", change(32, 0xffffffff), 11),
        ("file bounds", change(56, len(elf) - 1), 11),
        ("mapped ELF headers", change(56, 0), 12),
        ("start edge", late_start, 12),
        ("end edge", change(68, 2), 12),
        ("NOBITS", change(sections + 3 * 40 + 4, 8), 12),
        ("unallocated", change(sections + 3 * 40 + 8, 0), 12),
        ("physical address", change(64, 0xffffffff), 13),
        ("no loads", elf[:44] + bytes(2) + elf[46:], 14),
        ("string table", change(sections + 40 + 24, 0xffffffff), 11),
        ("no entry", elf.replace(b"_landin_", b"_absent_"), 16),
        ("entry mismatch", change(24, 0), 17),
    ):
        probe(command, facts, bad, status=status, label=label)
        probe(command, facts, bad, image, status=status, label=label + " readback")

    # Require the specific failure, so an unchecked field cannot hide behind
    # a subsequently failing digest. Include both padding boundaries.
    for index, status in ([(i, 20) for i in range(24)] +
                          [(24, 21), (28, 21), (32, 22), (35, 23), (-34, 23),
                           (-33, 24), (-32, 25), (-1, 25)]):
        bad = bytearray(image)
        bad[index] ^= 1
        probe(command, facts, elf, bad, status=status, label=f"flip byte {index}")
    for size, status in ((23, 20), (31, 21), (35, 21), (-34, 23), (-33, 24), (-1, 25)):
        probe(command, facts, elf, image[:size], status=status, label=f"truncate at {size}")
    probe(command, facts, elf, image + b"\0", status=25, label="trailing data")


def check(programs, device, elf, *, controls=True):
    """Use a driver ELF, its .bin and sibling build.json. Raise on any mismatch."""
    elf = Path(elf)
    facts = profile(device)
    executable = elf.read_bytes()
    image = Path(str(elf) + ".bin").read_bytes()
    report = json.loads(elf.with_name("build.json").read_text())["firmware"]["esp_image"]
    if not programs:
        raise ValueError("no ESP probes")
    for command in programs:
        fields, _, made = probe(command, facts, executable, label=str(elf)).partition(b"\n")
        if made != image:
            at = next((i for i, (a, b) in enumerate(zip(made, image)) if a != b),
                      min(len(made), len(image)))
            raise ValueError(f"{elf} {command} image differs at byte {at} "
                             f"(Landin {len(made)}, driver {len(image)})")
        if json.loads(b"{" + fields + b"}") != report:
            raise ValueError(f"{elf} {command} report differs: {fields!r} vs {report}")
        probe(command, facts, executable, image, label=f"{elf} readback")
        if controls:
            refusals(command, facts)
    print(device, elf, len(image), "bytes and report match, readback passed", flush=True)


def linked(programs, refine, output, device):
    """Exercise packaging when there is no linked pair for this device."""
    target, level, _ = TARGETS[device]
    directory = Path(output).resolve() / device
    (directory / "app").mkdir(parents=True)
    (directory / "app/main.ldn").write_text(
        f"import descriptions/{device}\nmut count: u32 = 1\n"
        "start: () -> none = count += 1 end start\n")
    subprocess.run([Path(refine).resolve(), "compile", "--library=" + str(ROOT),
                    "--root=.", "--root=" + str(ROOT / "devices"), "--target=" + target,
                    "--level=" + level, "--firmware-entry=start", "--firmware-layout=boot",
                    "--build-report=build.json", "app", "-o", "core.elf"],
                   cwd=directory, check=True, timeout=60)
    check(programs, device, directory / "core.elf")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("refine", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--device", action="append", choices=TARGETS)
    args = parser.parse_args()
    probes = build(args.refine, args.output)
    for name in args.device or TARGETS:
        linked(probes, args.refine, args.output, name)
