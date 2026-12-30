"""Compare firmware JSON bytes and first faults with Ada on linked and modified images."""
import argparse
import json
import os
from pathlib import Path
import re
import struct
import subprocess
import sys

import esp_cases
from firmware_cases import LEVELS, ROOT, description, descriptions, same

sys.path.insert(0, str(ROOT / "scripts"))
import lane_refine  # noqa: E402


def field(value):
    return struct.pack(">I", len(value)) + value


def profile(path, p, ram):
    """Feed both implementations the description before layout selection."""
    src = b"\n".join(f.read_bytes() for f in sorted(path.glob("*.ldn")))
    device, = re.findall(rb'^compiler\.device\("([^"]+)"\)', src, re.M)
    stage = re.findall(rb'^link\(boot_stage\) extern\(naked\) (\w+):', src, re.M)
    if bool(stage) != p["stage"]:
        raise ValueError(f"{path}: unrecognised boot stage")
    data = field(device) + bytes([p["cpu"], p["boot"], path.name == "reference",
                                  ram, p["vfp"], p["cache"]])
    data += field(stage[0] if stage else b"")
    data += struct.pack(">HI", p["vectors"], p["stack"])
    data += esp_cases.profile(path.name)[2:12] if p["boot"] == 3 else bytes(10)
    data += bytes([len(p["regions"])])
    names = []
    for name, origin, size, mode in p["regions"]:
        names.append(name)
        data += field(name.encode()) + struct.pack(">IIB", origin, size, ("rx", "rw", "rwx").index(mode))
    return data + bytes(names.index(p["placed"][key])
                        for key in ("vectors", "text", "rodata", "data", "bss", "stack"))


def build(refine, out):
    reference = out / "reference"
    subprocess.run(["gprbuild", "-p", "-P", "compiler/landin/reference.gpr",
                    "firmware_measure_reference.adb"], check=True, cwd=ROOT,
                   env=os.environ | {"REFERENCE_OUTPUT": str(reference)})
    probes = [[reference / "firmware_measure_reference"]]
    for arch, mode, prefix in (("x86-64", "none", []), ("arm64", "speed", ["qemu-aarch64"])):
        binary = out / arch
        subprocess.run([*refine, "--root=.", "--library=.", "--link=libc",
                        "--target=linux-" + arch, "--optimize=" + mode,
                        "compiler/landin/firmware_measure_probe", "-o", binary],
                       check=True, cwd=ROOT, timeout=300)
        probes.append([*prefix, binary])
    # Supply the ESP member list from the Landin packager independently
    # of the surrounding object the bootstrap driver writes.
    pack = out / "esp"
    subprocess.run([*refine, "--root=.", "--library=.", "--link=libc",
                    "compiler/landin/esp_probe", "-o", pack], check=True, cwd=ROOT, timeout=300)
    return probes, [pack]


def compare(probes, name, facts, elf=b"", mapping=b"", esp=b"", *, mode=1, fault=b"", driver=None):
    data = bytes([mode]) + facts + field(esp) + field(elf) + field(mapping)
    expected = subprocess.check_output(probes[0], input=data, timeout=30)
    if fault:
        if not expected.startswith(b"!") or fault not in expected:
            raise AssertionError((name, fault, expected))
    elif not expected.startswith(b'{"firmware":'):
        raise AssertionError((name, expected))
    if driver:
        # Preserve whitespace, member order and number spelling in the
        # exact byte interval from the bootstrap driver's build report.
        text = driver.read_text()
        start = text.index('"firmware":') + len('"firmware":')
        _, end = json.JSONDecoder().raw_decode(text, start)
        same(name, b'{"firmware":' + text[start:end].encode() + b"}", expected)
    for probe in probes[1:]:
        actual = subprocess.check_output(probe, input=data, timeout=30)
        same(f"{name} {probe}", expected, actual)


def linked(refine, out, probes, pack, name, path, ram):
    p = description(path)
    facts = profile(path, p, ram)
    layout = "ram" if ram else "boot"
    key = f"{name}-{layout}"
    work = out / key
    (work / "app").mkdir(parents=True)
    reference = path.name == "reference"
    module = f"platform/{name}/reference" if reference else "descriptions/" + path.name
    (work / "app/main.ldn").write_text(
        f"import {module}\nmut count: u32 = 1\n"
        "link(keep) mut buffer: [41]u8 = zeroed\nstart: () -> none = count += 1 end start\n")
    cpu = p["cpu"]
    target = "xtensa" if cpu >= 10 else "rv32" if cpu >= 6 else "cortex-m0"
    args = [*refine, "--root=.", "--library=" + str(ROOT), "--target=" + target,
            "--level=" + LEVELS[cpu], "--firmware-entry=start", "--firmware-layout=" + layout]
    if not reference:
        args.append("--root=" + str(path.parents[1]))
    subprocess.run([*args, "--emit=linker-script", "--build-report=limits.json", "app", "-o", "only.ld"],
                   cwd=work, check=True, timeout=90)
    compare(probes, key + " limits", facts, mode=0, driver=work / "limits.json")
    subprocess.run([*args, "--build-report=build.json", "app", "-o", "core.elf"],
                   cwd=work, check=True, timeout=90)
    elf = (work / "core.elf").read_bytes()
    mapping = (work / "core.elf.map").read_bytes()
    esp = b""
    if not ram and p["boot"] == 3:
        esp, _, image = esp_cases.probe(pack, esp_cases.profile(path.name), elf).partition(b"\n")
        same(key + " image", (work / "core.elf.bin").read_bytes(), image)
    compare(probes, key, facts, elf, mapping, esp, driver=work / "build.json")
    print(key, "limits and measurement matched", flush=True)
    return facts, elf, mapping


def change(data, at, value):
    return data[:at] + struct.pack("<I", value) + data[at + 4:]


def symbol(elf, name):
    """Find the record to alter independently of the reporter."""
    start, = struct.unpack_from("<I", elf, 32)
    step, count = struct.unpack_from("<HH", elf, 46)
    for i in range(count):
        h = start + i * step
        if struct.unpack_from("<I", elf, h + 4)[0] == 2:
            table, size, link = struct.unpack_from("<III", elf, h + 16)
            strings, = struct.unpack_from("<I", elf, start + step * link + 16)
            for record in range(table + 16, table + size, 16):
                offset, = struct.unpack_from("<I", elf, record)
                if elf.startswith(name + b"\0", strings + offset):
                    return record
    raise AssertionError(name)


def controls(probes, images):
    facts, elf, mapping = images["cortex_m"]
    for mode, fault in [(2, b"cannot be read: p.elf"), (3, b"cannot be read: p.elf.map")]:
        compare(probes, "missing file", facts, elf, mapping, mode=mode, fault=fault)
    compare(probes, "members", facts, elf,
            b"/one/libgcc.a(z.o) /two/libgcc.a(A-7+.o) libgcc.a(z.o) libgcc.a(_mul.o)")
    compare(probes, "many members", facts, elf,
            b"".join(b"libgcc.a(unit%d.o)" % (i % 43) for i in reversed(range(400))))
    for bad, fault in [(b"", b"map is empty"), (b"libgcc.a()", b"does not close"),
                       (b"libgcc.a(", b"does not close"),
                       (b"libgcc.a(missing", b"does not close"),
                       (b"libgcc.a(dir/m.o)", b"characters a member name has not")]:
        compare(probes, "map", facts, elf, bad, fault=fault)

    # Build sparse load extents, copied data, a BSS-only segment and
    # empty/non-load entries independently of the toolchain's segmentation.
    loads = [(1, 0, 0, 0, 10, 10), (1, 10, 512, 512, 10, 10),
             (1, 20, 0x20000008, 768, 16, 32), (1, 0, 0x20000080, 0, 0, 8),
             (1, 0, 0, 0, 9, 0), (4, 0, 17, 17, 16, 16)]
    data = bytearray(52 + 32 * len(loads))
    struct.pack_into("<7s9xHHIIIIIHHH", data, 0, b"\x7fELF\1\1\1", 2, 40, 1, 0, 52, 0, 0,
                     52, 32, len(loads))
    for i, load in enumerate(loads):
        struct.pack_into("<6I", data, 52 + 32 * i, *load)
    compare(probes, "sparse", facts, data, mapping)
    for name, bad, fault in (
        ("short", data[:51], b"32-bit little-endian"),
        ("wrong core", change(data, 16, 2 + (243 << 16)), b"profile's core"),
        ("headers", change(data, 28, len(data)), b"program headers"),
        ("overflow", change(data, 28, 0xffffffff), b"headers or symbols"),
        ("no headers", change(data, 44, 0), b"program headers"),
        ("file size", change(data, 68, 11), b"more file bytes"),
        ("file start", change(data, 56, len(data)), b"outside the file"),
        ("static limit", change(data, 124, 0x20003000), b"static RAM limit"),
        ("region", change(data, 124, 0xfffffff0), b"lies in no region"),
        ("load address", change(data, 128, 0xfffffff0), b"in no region"),
        ("writable load", change(data, 128, 0x20000008), b"in writable memory"),
        ("no load", change(change(data, 44, 1), 68, 0), b"loads nothing"),
    ):
        compare(probes, name, facts, bad, mapping, fault=fault)
    compare(probes, "empty map precedes bad ELF", facts, b"", b"", fault=b"map is empty")
    compare(probes, "bad ELF precedes member", facts, b"", b"libgcc.a()", fault=b"32-bit little-endian")

    for mode, image, link_map in (
        (4, data, mapping), (5, data, mapping), (6, data, b"libgcc.a(unit.o)"),
        (7, data, mapping), (8, data, b""), (8, change(data, 28, 0xffffffff), mapping),
        (9, data, mapping),
    ):
        request = bytes([mode]) + facts + field(b"") + field(image) + field(link_map)
        for probe in probes[1:]:
            if subprocess.check_output(probe, input=request, timeout=30):
                raise AssertionError((mode, probe, "partial output after storage exhaustion"))

    for name, target, missing, unloaded in (
        ("devices-rp2040", b"_landin_firmware_boot2", b"defines no", b"checksum word"),
        ("devices-rp2350_hazard3", b"_landin_firmware_image_block", b"whole words", b"holds the image block"),
    ):
        facts, elf, mapping = images[name]
        at = symbol(elf, target)
        compare(probes, "symbol", facts, change(elf, at, 0), mapping, fault=missing)
        stripped = change(change(elf, 32, 0), 46, 0)
        compare(probes, "stripped", facts, stripped, mapping, fault=missing)
        compare(probes, "zero section stride", facts, change(elf, 46, 3 << 16), mapping, fault=missing)
        # The reporter only reads the section type of the final string
        # table. Its unused fields need not be present for measurement.
        compare(probes, "unused section tail", facts, elf[:-1], mapping)
        compare(probes, "unloaded", facts, change(elf, at + 4, 0xfffffff0), mapping, fault=unloaded)
        compare(probes, "sections", facts, change(elf, 32, 0xffffffff), mapping, fault=b"headers or symbols")
        compare(probes, "symbol name offset", facts, change(elf, at, 0xffffffff), mapping,
                fault=b"headers or symbols")
        if target.endswith(b"block"):
            compare(probes, "partial word", facts, change(elf, at + 8, 19), mapping, fault=missing)
    compare(probes, "missing ESP image", *images["devices-esp32"], fault=b"no application image")
    print("map, load, symbol and missing product controls matched Ada, storage rollback passed", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    lane_refine.argument(parser)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    out = args.output.resolve()
    out.mkdir(parents=True)
    refine = lane_refine.command(args.refine, "compile")
    probes, pack = build(refine, out)
    paths = dict(descriptions())
    paths["xtensa"] = ROOT / "platform/xtensa/reference"
    for name in ("esp32", "esp32s3"):
        paths["devices-" + name] = ROOT / "devices/descriptions" / name
    images = {}
    for name in ("cortex_m", "riscv", "xtensa", "lanes-microbit_text_in_ram",
                 "lanes-sifive_e_text_in_ram", "devices-stm32h753_cached",
                 "devices-rp2040", "devices-rp2350", "devices-rp2350_hazard3",
                 "devices-esp32c3", "devices-esp32c5", "devices-esp32", "devices-esp32s3"):
        images[name] = linked(refine, out, probes, pack, name, paths[name], False)
        linked(refine, out, probes, pack, name, paths[name], True)
    controls(probes, images)


if __name__ == "__main__":
    main()
