"""Compare verified Xtensa assembly, linked boot and RAM images and execution."""
import argparse
import json
from pathlib import Path
import struct
import subprocess
import sys

import esp_cases
from compare import frame, host, probe_stack
from firmware_cases import PREPARE, ROOT, build, check_link, description, gcc_tool, readers, request, same, string
from firmware_execution import check_frames, emit

sys.path.insert(0, str(ROOT / "environments/xtensa"))
from remote import observe
from tools import Tools

sys.path.insert(0, str(ROOT / "environments/boards"))
from common import Failed, validate_ram_image

SOURCE = """link(vector: 0) public extern(interrupt) irq: () -> none =
    counted += 10
end irq
mut counted: u32 = 1
public add: (x: u32, y: u32) -> (z: u32) = z = x + y end add
link(symbol: "start") start: () -> none =
    counted = add(counted, 41)
end start
"""


# Exercise a7 as the sixth incoming argument, a checked shift, divergent
# branch arms, bitwise operations, a multiply, division and remainder.
WINDOW = SOURCE.replace("x: u32, y: u32", "x: u32, y: u32, a: u32, b: u32, c: u32, d: u32").replace(
    "z = x + y", "z = if x < y then ((x | y) ^ (x & y)) + (a << b) + c * d +% 4294967295 +% 1 "
    "else y % x + d / x end if"
).replace("add(counted, 41)", "add(counted, 3, 5, 1, 5, 6)")

# Both factors are negative. The quotient truncates towards zero.
SIGNED = SOURCE.replace("u32", "i32").replace(
    "x + y", "(x - 8) * (y - 10) + y / (x - 3) - y % (x - 3) + 10"
).replace("add(counted, 41)", "add(counted, 5)")


# A separate windowed peer raises the level-one software interrupt
# and acknowledges it from the handler. Both calls have void results.
INTERRUPT = """linker.library("peer")
extern(c) trigger: () -> none
extern(c) ack: () -> none
""" + SOURCE.replace("vector: 0", "vector: 7").replace(
    "    counted +=", "    ack()\n    counted +=").replace("end start", "    trigger()\nend start")
PEER = """.text
.p2align 2
.globl trigger
.type trigger, @function
trigger:
    entry a1, 32
    movi a2, 128
    wsr a2, INTENABLE
    rsync
    wsr a2, INTSET
    rsync
    retw
.size trigger, .-trigger
.p2align 2
.globl ack
.type ack, @function
ack:
    entry a1, 32
    movi a2, 128
    wsr a2, INTCLEAR
    rsync
    retw
.size ack, .-ack
"""


def compile_peer(directory, args):
    directory.mkdir(exist_ok=True)
    (directory / "peer.s").write_text(PEER)
    subprocess.run([gcc_tool(args, "gcc"), "-mabi=windowed", "-c", "peer.s", "-o", "peer.o"],
                   cwd=directory, check=True)
    subprocess.run([gcc_tool(args, "ar"), "rcsD", "libpeer.a", "peer.o"], cwd=directory, check=True)


def selector_input(source, path, work, objective, debug, device):
    # The description reader supplies the memory map and interrupts.
    # Retain those file identities and compile the actual naked stage.
    files = sorted(path.glob("*.ldn"))
    supplied = {str(f): f.read_text() if f.name == "prepare.ldn" else ""
                for f in files if device}
    data = struct.pack(">H", (64084 if debug else 64087) - objective)
    data += frame(host(source, supplied, entry="app", roots=[str(ROOT / "devices")]))
    if debug:
        extra = [] if device else files
        data += string(str(work)) + struct.pack(">H", len(extra))
        for file in extra:
            data += string("/landin-library/" + str(file.relative_to(ROOT)))
    return data


def execute(directory, tools, chip, expected):
    symbols = {row.split()[-1]: int(row.split()[1], 16)
               for row in (directory / "symbols").read_text().splitlines()
               if len(row.split()) >= 8 and row.split()[0][:-1].isdigit()}
    # Read the source-level result cell at the normal firmware stop.
    symbols["_landin_xtensa_fixture_status"] = symbols["counted"]
    result = observe(tools.qemu, chip, directory / "core.elf", symbols, directory)
    (directory / "observation.json").write_text(json.dumps(result, indent=2) + "\n")
    cells = result["values"]
    if cells["_landin_xtensa_fixture_status"] != expected or cells["_landin_firmware_trap_count"]:
        raise ValueError(f"{directory} unexpected execution {cells}")


def compare(output, refine, selectors, writers, images, tools, chip, device, ram, objective,
            debug, prepared=False, arithmetic=None):
    reference = "reference" if chip == "esp32" else "reference_lx7"
    path = ROOT / ("devices/descriptions" if device else "platform/xtensa") / (chip if device else reference)
    profile = description(path)
    source = (f"import descriptions/{chip}\n" if device else "") + (arithmetic or SOURCE)
    interrupt = not (device or prepared or arithmetic)
    if interrupt:
        source = INTERRUPT
    if arithmetic == WINDOW and chip == "esp32s3":
        source = source.replace("3, 5, 1, 5, 6)", "1, 5, 1, 5, 42)")
    if prepared:
        source += PREPARE
    layout = "ram" if ram else "boot"
    opt = ("none", "size", "speed")[objective]
    level = "lines" if debug else "none"
    args = ["--target=xtensa", "--level=xtensa-" + chip, "--firmware-layout=" + layout,
            "--optimize=" + opt, "--debug=" + level]
    if device:
        args.append("--root=" + str(ROOT / "devices"))
    gcc = gcc_tool(args, "gcc")
    work = output / "work"
    key = f"{path.name}-{layout}-{opt}-{level}" + ("-prepared" if prepared else "")
    if arithmetic:
        key += "-window" if arithmetic == WINDOW else "-signed"
    ada, landin = (output / side / key for side in ("ada", "landin"))
    if interrupt:
        compile_peer(work, args)
    build(work, refine, args, source, gcc, False, None, "")
    ada.parent.mkdir(exist_ok=True)
    work.rename(ada)
    work.mkdir()
    if interrupt:
        compile_peer(work, args)
    handlers = {7 if interrupt else 0: ("irq", False, "", False)}
    data = request(profile, ram, handlers, [], debug, prepared=prepared, archives=interrupt)
    result = emit(work, writers, data, "writer")
    (work / "outputs").write_bytes(result)
    limits, startup, script, stage, padding, *extra = result.split(b"\0")
    if prepared:
        # Keep the driver's stack intrinsic lowering, replacing both the
        # window save/restore code and the prepared startup.
        stack, = extra
        (work / "stacks.s").write_bytes(stack)
        (work / "outputs").write_bytes(b"\0".join((limits, startup, script, stage, padding)))
    else:
        data = selector_input(source, path, work, objective, debug, device)
        trace = emit(work, selectors, data, "selector")
        header, _, asm = trace.partition(b"\n\n")
        if not header.startswith(b" 0\n 27\n") or asm.count(b"\0") != 1 + device:
            raise ValueError(key + " missing verified unit, startup or boot stage")
        check_frames(key, header, ada, False)
        full = asm.replace(b"\0", startup + b"\n", 1).replace(b"\0", stage)
        (work / "selected.s").write_bytes(full)
    build(work, refine, args, source, gcc, True, None, "")
    landin.parent.mkdir(exist_ok=True)
    work.rename(landin)
    same(key + "/assembler input", (landin / "assembled.s").read_bytes(),
         (landin / "core.elf.s").read_bytes())
    same(key + "/linker input", (landin / "linked.ld").read_bytes(), script)
    files = ["core.elf.ld"]
    if interrupt:
        files += ["peer.o", "libpeer.a"]
    if device and not ram:
        files.append("core.elf.bin")
        esp_cases.check(images, chip, landin / "core.elf", controls=objective == 0)
    check_link(key, ada, landin, limits, debug, files)
    if debug:
        lines = subprocess.check_output([gcc_tool(args, "readelf"), "--debug-dump=decodedline",
                                         landin / "core.elf"])
        (landin / "decoded").write_bytes(lines)
        if b"main.ldn" not in lines or (device and b"prepare.ldn" not in lines):
            raise ValueError(key + " missing source lines")
    if device and ram:
        # Apply the board helper's admission check offline. A valid
        # windowed ELF for the other chip must still be refused.
        elf = landin / "core.elf"
        if validate_ram_image(elf, chip) != int(limits.split()[-1]):
            raise ValueError(key + " warm vector base differs")
        other = "esp32s3" if chip == "esp32" else "esp32"
        try:
            validate_ram_image(elf, other)
        except Failed:
            pass
        else:
            raise ValueError(key + " admitted on the other chip")
    if not device:
        execute(landin, tools, chip, 52 if interrupt else 42)


def cases(output, refine, selectors, writers, images, tools):
    for chip in ("esp32", "esp32s3"):
        for device in (False, True):
            for ram in (False, True):
                for objective in range(3):
                    compare(output, refine, selectors, writers, images, tools, chip, device,
                            ram, objective, debug=objective != 1)
            compare(output, refine, selectors, writers, images, tools, chip, device,
                    False, 0, True, prepared=True)
            if not device:
                for objective in range(3):
                    compare(output, refine, selectors, writers, images, tools, chip, device,
                            False, objective, True, arithmetic=WINDOW)
                    compare(output, refine, selectors, writers, images, tools, chip, device,
                            True, objective, True, arithmetic=SIGNED)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("refine", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--tools", type=Path, required=True)
    args = parser.parse_args()
    output, refine = args.output.resolve(), args.refine.resolve()
    output.mkdir(parents=True)
    tools = Tools(args.tools)
    writers = readers(refine, output, "compiler/landin/firmware_probe")
    root = output / "selector"
    root.mkdir()
    programs = readers(refine, root, "compiler/landin/compare")
    images = esp_cases.build(refine, output)
    with probe_stack(programs, root, 512) as probes:
        cases(output, refine, probes, writers, images, tools)
    tools.finish(output)


if __name__ == "__main__":
    main()
