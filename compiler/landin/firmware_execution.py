"""Link and run verified firmware selectors against the production Ada driver."""
import argparse
import json
from pathlib import Path
import struct
import subprocess
import sys

from compare import frame, host, probe_stack, run
from firmware_cases import ROOT, build, description, gcc_tool, readers, request, same, string

sys.path.insert(0, str(ROOT / "environments/cortex-m"))
sys.path.insert(0, str(ROOT / "scripts"))
from compare_images import Image
from firmware import execute
from run import Run

PEER = """extern unsigned callback(unsigned);
unsigned peer(unsigned a, unsigned b, unsigned c, unsigned d, unsigned e,
              unsigned f, unsigned g, unsigned h, unsigned i) {
    return callback(a+b+c+d+e+f+g+h+i);
}
"""
SOURCE = """linker.library("peer")
extern(c) peer: (a: u32, b: u32, c: u32, d: u32, e: u32, f: u32, g: u32, h: u32, i: u32) -> (r: u32)
mut counted: u32 = 1
public extern(c) callback: (n: u32) -> (r: u32) =
    r = n + counted
end callback
link(vector: SLOT) public extern(interrupt) irq: () -> none =
    counted += 10
end irq
link(symbol: "start") start: () -> none =
    counted = peer(1,2,3,4,5,6,7,8,9)
    INTERRUPT
end start
"""


def application(rv):
    if rv:
        interrupt = 'assembler.block("csrsi mie, 8")'
    else:
        interrupt = 'assembler.block("svc #0")'
    return SOURCE.replace("SLOT", "3" if rv else "11").replace("INTERRUPT", interrupt)


def compile_peer(directory, args, rv):
    directory.mkdir(exist_ok=True, parents=True)
    (directory / "peer.c").write_text(PEER)
    flags = (["-march=rv32imc", "-mabi=ilp32"] if rv else
             ["-mcpu=cortex-m0", "-mthumb", "-fno-short-enums"])
    subprocess.run([gcc_tool(args, "gcc"), *flags, "-ffreestanding", "-O1", "-g",
                    "-fno-omit-frame-pointer", "-c", "peer.c", "-o", "peer.o"],
                   cwd=directory, check=True)
    subprocess.run([gcc_tool(args, "ar"), "rcs", "libpeer.a", "peer.o"],
                   cwd=directory, check=True)


def emit(output, probes, data, name):
    (output / (name + ".in")).write_bytes(data)
    traces = [run(command, output / f"{name}.{label}", data)
              for label, command in probes.items()]
    for trace in traces[1:]:
        same(name, traces[0], trace)
    return traces[0]


def compare(output, refine, selectors, writers, rv, profile, level, objective, debug, ram):
    path = ROOT / "platform" / ("riscv" if rv else "cortex_m") / "reference"
    source = application(rv)
    args = ["--target=" + ("rv32" if rv else "cortex-m0"), "--level=" + level,
            "--firmware-layout=" + ("ram" if ram else "boot"),
            "--optimize=" + ("none", "size", "speed")[objective],
            "--debug=" + ("lines" if debug else "none")]
    work = output / "work"
    key = f'{level}-{objective}-{"ram" if ram else "boot"}-{"lines" if debug else "none"}'
    ada, landin = (output / side / key for side in ("ada", "landin"))
    gcc = gcc_tool(args, "gcc")
    compile_peer(work, args, rv)
    build(work, refine, args, source, gcc, False, None, "")
    ada.parent.mkdir(exist_ok=True)
    work.rename(ada)
    compile_peer(work, args, rv)
    tag = ((64105 if rv else 64120) if debug else (64279 if rv else 64165))
    data = struct.pack(">H", tag - profile * 3 - objective) + frame(host(source, entry="app"))
    if debug:
        files = sorted(path.glob("*.ldn"))
        data += string(str(work)) + struct.pack(">H", len(files))
        for file in files:
            data += string("/landin-library/" + str(file.relative_to(ROOT)))
    trace = emit(work, selectors, data, "selector")
    asm = trace.split(b"\n\n")[-1]
    handlers = {3 if rv else 11: ("irq", False, "", False)}
    facts = request(description(path), ram, handlers, [], debug, archives=True)
    result = emit(work, writers, facts, "writer")
    (work / "outputs").write_bytes(result)
    limits, startup, script, stage, padding = result.split(b"\0")
    first = asm.index(b"\t.section .text.landin_")
    full = asm[:first] + (b"" if rv else b"\n") + startup + b"\n" + asm[first:]
    (work / "selected.s").write_bytes(full)
    build(work, refine, args, source, gcc, True, None, "")
    landin.parent.mkdir(exist_ok=True)
    work.rename(landin)
    for artifact in ("assembled.s", "linked.ld"):
        if not (landin / artifact).exists():
            raise ValueError(f"{key} did not reach {artifact}")
    for name in ("core.elf.s", "core.elf.o", "core.elf", "core.elf.map",
                 "core.elf.ld", "symbols", "stack.json"):
        same(key + "/" + name, (ada / name).read_bytes(), (landin / name).read_bytes())
    report = json.loads((ada / "build.json").read_text())["firmware"]
    if report != json.loads((landin / "build.json").read_text())["firmware"]:
        raise ValueError(key + " firmware report differs")
    symbols = {row.split()[-1]: int(row.split()[1], 16)
               for row in (ada / "symbols").read_text().splitlines() if "_landin_firmware_stack_" in row}
    expected = [report[k] for k in ("code_limit", "static_ram_limit", "ram_layout_limit")]
    expected += [symbols["_landin_firmware_stack_top"], symbols["_landin_firmware_stack_bottom"],
                 report["vector_address"]]
    if list(map(int, limits.split())) != expected:
        raise ValueError(key + " limits differ")
    print(key, "code", report["code_used"], "static", report["static_ram_used"], flush=True)
    return landin


def session(directory, tools, rv):
    from source_debug import PRELUDE

    elf = directory / "core.elf"
    commands = [
        "directory " + str(directory), *PRELUDE,
        "break *start", "continue", "delete breakpoints",
        "python", "top = v('$sp')", "assert v('counted') == 1", "end",
        "break app/main.ldn:5", "continue", "delete breakpoints", "bt",
        "python", "frame('callback', 'main.ldn', 5)",
        "chain(['callback', 'peer', 'start', '_landin_firmware_reset'])", "end",
        "break *irq",
    ]
    if rv:
        # Machine software interrupt. Withdraw before mret.
        commands.append("set *(unsigned*)0x02000000 = 1")
    commands += ["continue", "delete breakpoints", "bt", "python",
                 "frame('irq', 'main.ldn', 7)", "assert v('counted') == 46",
                 "assert v('$sp') % 8 == 0"]
    if rv:
        commands += ["assert v('$mcause') == 0x80000003", "end",
                     "set *(unsigned*)0x02000000 = 0"]
    else:
        commands += ["assert v('$xpsr') & 511 == 11",
                     "assert v('$lr') == 0xfffffff9", "end"]
    commands += ["break *_landin_firmware_returned", "continue", "delete breakpoints",
                 "python", "assert v('$sp') == top and v('counted') == 56",
                 "trap = v('$pc')", "end",
                 "break *_landin_firmware_unhandled", "continue", "python"]
    if rv:
        commands += ["assert v('$mcause') == 2 and v('$mepc') == trap"]
    else:
        commands += ["assert v('$xpsr') & 511 == 3",
                     "assert v('*(unsigned*)($sp+24)') == trap"]
    commands += ["print('FIRMWARE_EXECUTION_PASS')", "end"]
    execute(Run(directory, tools), elf, commands, "FIRMWARE_EXECUTION_PASS",
            machine="sifive_e" if rv else "microbit", rv32=rv)
    print(directory.name, "GDB passed", flush=True)
