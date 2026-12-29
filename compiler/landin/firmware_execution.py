"""Link and run verified firmware selectors against the production Ada driver."""
import argparse
import json
from pathlib import Path
import struct
import subprocess
import sys

from compare import frame, host, probe_stack, run
from firmware_cases import LANES, ROOT, build, description, gcc_tool, readers, request, same, string

sys.path.insert(0, str(ROOT / "environments/cortex-m"))
sys.path.insert(0, str(ROOT / "scripts"))
from compare_images import Image
from firmware import execute
from run import Run
from setup import installed_tools, inventory, supported_host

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


BINDINGS = """arr: [9]u32 = [of 5]
record: type = struct
    view: []u32
    title: cstring
end record
mut objects: [2]record = [of record(view: arr[2..<4], title: "hey")]
first: atom
second: atom
choice: type = first | second
mut chosen: choice = second
mut scale: f32 = 1.5
"""
READ = """    if chosen == second then
        counted += objects[0].view[0] + u32(scale * scale)
    end if
"""
FIBRE = """mut backing: [2048]u8 = zeroed
mut saved: usize = 0
mut resumed: usize = 0
link(symbol: "fibre") fibre: (n: usize) -> noreturn =
    counted += u32(n)
    compiler.stack_switch(addr resumed, saved)
    loop do end loop
end fibre
"""
SWITCH = """    resumed = compiler.stack_prepare(backing[0..<2048], fibre, 5)
    compiler.stack_switch(addr saved, resumed)
"""


def application(rv, prepared):
    if rv:
        interrupt = 'assembler.block("csrw mie, {mask}", in mask: u32 at general = 128)'
    else:
        interrupt = 'assembler.block("svc #0")'
    code = SOURCE
    declarations, statements = (FIBRE, SWITCH) if prepared else (BINDINGS, READ)
    code = code.replace('link(symbol: "start")', declarations + 'link(symbol: "start")')
    code = code.replace("end start", statements + "end start")
    if rv:
        code = code.replace("counted += 10", 'assembler.block("csrwi mie, 0") counted += 10')
    return code.replace("SLOT", "7" if rv else "11").replace("INTERRUPT", interrupt)


def compile_peer(directory, args, rv):
    directory.mkdir(exist_ok=True, parents=True)
    (directory / "peer.c").write_text(PEER)
    flags = (["-march=rv32imc", "-mabi=ilp32"] if rv else
             ["-mcpu=cortex-m0", "-mthumb", "-fno-short-enums"])
    if "--root=" + str(LANES) in args:
        flags = ["-mcpu=cortex-m7", "-mthumb", "-mfloat-abi=hard", "-mfpu=fpv5-d16", "-fno-short-enums"]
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


def check_frames(key, header, ada, rv):
    report = json.loads((ada / "stack.json").read_text())
    expected = {r["item"]: (r["frame_bytes"], r["stack_bytes"], report["margin_bytes"])
                for r in report["routines"]}
    selected = {}
    for line in header.splitlines():
        if line.startswith(b" 84 "):
            row = list(map(int, line.split()))
            if rv:
                selected[row[1]] = row[6], row[8] * 65536 + row[9], row[-1]
            else:
                selected[row[1]] = row[2] * 65536 + row[3], row[4] * 65536 + row[5], row[6]
    if selected != expected or not selected:
        raise ValueError(f"{key} frame, stack and margin {selected} != {expected}")


def compare(output, refine, selectors, writers, rv, profile, level, objective, debug, ram, prepared):
    path = ROOT / "platform" / ("riscv" if rv else "cortex_m") / "reference"
    source = application(rv, prepared)
    hard = profile == 3 and not rv
    if hard:
        path = LANES / "descriptions/mps2_an500"
        source = "import descriptions/mps2_an500\n" + source
        source = source.replace("end start", '    assembler.block("nop", out _ at d9, out _ at d12)\nend start')
    args = ["--target=" + ("rv32" if rv else "cortex-m0"), "--level=" + level.split("+")[0],
            "--firmware-layout=" + ("ram" if ram else "boot"),
            "--optimize=" + ("none", "size", "speed")[objective],
            "--debug=" + ("lines" if debug else "none")]
    if hard:
        args.append("--root=" + str(LANES))
    work = output / "work"
    key = f'{level}-{objective}-{"ram" if ram else "boot"}-{"lines" if debug else "none"}'
    if prepared:
        key += "-fibre"
    ada, landin = (output / side / key for side in ("ada", "landin"))
    gcc = gcc_tool(args, "gcc")
    compile_peer(work, args, rv)
    build(work, refine, args, source, gcc, False, None, "")
    ada.parent.mkdir(exist_ok=True)
    work.rename(ada)
    compile_peer(work, args, rv)
    tag = ((64105 if rv else 64120) if debug else (64096 if rv else 64165))
    data = struct.pack(">H", tag - profile * 3 - objective) + frame(host(
        source.replace("import descriptions/mps2_an500", ""), entry="app"))
    if debug:
        files = sorted(path.glob("*.ldn"))
        data += string(str(work)) + struct.pack(">H", len(files))
        for file in files:
            data += string(str(file) if hard else "/landin-library/" + str(file.relative_to(ROOT)))
    if rv:
        regions = description(path)["regions"]
        data += struct.pack(">H", len(regions))
        for _, _, length, _ in regions:
            data += struct.pack(">I", length)
    trace = emit(work, selectors, data, "selector")
    header, _, asm = trace.partition(b"\n\n")
    if not header.startswith(b" 0\n 27\n") or not asm:
        raise ValueError(f"{key} missing verified unit or assembly")
    if debug:
        check_frames(key, header, ada, rv)
    handlers = {7 if rv else 11: ("irq", False, "", False)}
    facts = request(description(path), ram, handlers, [], debug, prepared=prepared, archives=True)
    result = emit(work, writers, facts, "writer")
    (work / "outputs").write_bytes(result)
    limits, startup, script, stage, padding = result.split(b"\0")
    first = asm.index(b"\t.section .text.landin_")
    full = asm[:first] + (b"\n" if debug and not rv else b"") + startup + b"\n" + asm[first:]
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


def session(directory, tools, rv, ram, debug, prepared, hard):
    from source_debug import PRELUDE

    elf = directory / "core.elf"
    commands = ["directory " + str(directory), *PRELUDE]
    machine = "sifive_e" if rv else "microbit"
    if hard:
        machine = "mps2-an500"
    if ram:
        # Act as the loader. The micro:bit's M0 cannot relocate vectors,
        # so use the M3 with the same RAM base for the Thumb SRAM image.
        if rv:
            commands += ["set $pc = &_landin_firmware_entry"]
        else:
            if not hard:
                machine = "mps2-an385"
            commands += ["set *(unsigned*)0xe000ed08 = 0x20000000",
                         "set $sp = *(unsigned*)0x20000000",
                         "set $pc = *(unsigned*)0x20000004 & ~1",
                         "set $xpsr = 0x01000000"]
    source = (directory / "app/main.ldn").read_text().splitlines()
    callback = source.index("    r = n + counted") + 1
    irq = next(i for i, line in enumerate(source, 1) if "extern(interrupt)" in line)
    value = "counted" if debug else "*(unsigned*)&counted"
    commands += [
        "break *start", "continue", "delete breakpoints",
        "python", "top = v('$sp')", f"assert v('{value}') == 1", "end",
        f"break app/main.ldn:{callback}" if debug else "break *callback",
        "continue", "delete breakpoints",
    ]
    if debug:
        commands += ["bt", "python", f"frame('callback', 'main.ldn', {callback})",
                     "chain(['callback', 'peer', 'start', '_landin_firmware_reset'])", "end"]
    commands += ["break *irq", "continue", "delete breakpoints", "python",
                 f"assert v('{value}') == 46", "assert v('$sp') % 8 == 0"]
    if debug:
        commands += [f"frame('irq', 'main.ldn', {irq})"]
        if rv:
            commands += ["chain(['irq', '_landin_firmware_interrupt', 'start', '_landin_firmware_reset'])"]
    if rv:
        commands += ["assert v('$mcause') == 0x80000007", "end"]
    else:
        commands += ["assert v('$xpsr') & 511 == 11",
                     "assert v('$lr') == 0xffffffe9" if hard else "assert v('$lr') == 0xfffffff9", "end"]
    if prepared:
        commands += ["break *fibre", "continue", "delete breakpoints", "bt", "python",
                     f"assert v('{value}') == 56", "assert v('$sp') != top",
                     "assert v('&backing') < v('$sp') <= v('&backing') + 2048"]
        if debug:
            commands += ["chain(['fibre', 'landin.stack_start'])"]
        commands += ["end"]
    final = 61 if prepared else 63
    commands += ["break *_landin_firmware_returned", "continue", "delete breakpoints",
                 "python", f"assert v('$sp') == top and v('{value}') == {final}",
                 "trap = v('$pc')"]
    if debug and not prepared:
        commands += ["assert v('sizeof(objects[0].view)') == 8",
                     "assert v('objects[0].view.len') == 2",
                     "assert v('objects[0].view.ptr[0]') == 5",
                     "assert str(gdb.parse_and_eval('chosen')) == 'second'"]
    commands += ["end", "break *_landin_firmware_unhandled", "continue", "python"]
    if rv:
        commands += ["assert v('$mcause') == 2 and v('$mepc') == trap"]
    else:
        commands += ["assert v('$xpsr') & 511 == 3",
                     "assert v('*(unsigned*)($sp+24)') == trap"]
    commands += ["print('FIRMWARE_EXECUTION_PASS')", "end"]
    execute(Run(directory, tools), elf, commands, "FIRMWARE_EXECUTION_PASS",
            machine=machine, rv32=rv)
    print(directory.name, "GDB passed", flush=True)


def matrix(output, refine, selectors, writers, tools):
    levels = (("armv6-m", "armv7-m", "armv7e-m", "armv7e-m+fpv5-d16", "armv8-m.main"),
              ("rv32imc", "rv32imac", "rv32imac_zbb_zbkb"))
    for rv, names in enumerate(levels):
        for profile, level in enumerate(names):
            for objective in range(3):
                for ram in (False, True):
                    hard = not rv and profile == 3
                    switch = hard or level in ("armv6-m", "rv32imac")
                    for prepared in ((False, True) if switch else (False,)):
                        plain, lines = [compare(output, refine, selectors, writers, rv, profile,
                                                level, objective, debug, ram, prepared)
                                        for debug in (False, True)]
                        # RV32 keeps memory operations across debug labels. Both
                        # modes must match Ada and produce the same observations.
                        if not rv and not Image(plain / "core.elf").same_load(Image(lines / "core.elf")):
                            raise ValueError(f"{lines.name} debug changed loaded bytes or layout")
                        if rv or switch:
                            session(plain, tools, rv, ram, False, prepared, hard)
                            session(lines, tools, rv, ram, True, prepared, hard)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("refine", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--tools", type=Path, required=True)
    args = parser.parse_args()
    output, refine = args.output.resolve(), args.refine.resolve()
    supported_host(output)
    tools = installed_tools(args.tools)
    before = inventory(tools)
    output.mkdir()
    (output / "tools.json").write_text(json.dumps(before, indent=2))
    writers = readers(refine, output, "compiler/landin/firmware_probe")
    root = output / "selectors"
    root.mkdir()
    programs = readers(refine, root, "compiler/landin/compare")
    with probe_stack(programs, root, 512) as probes:
        matrix(output, refine, probes, writers, tools)
    if inventory(tools) != before:
        raise ValueError("embedded tool drift")
    subprocess.run([sys.executable, ROOT / "scripts/compare_images.py", output / "ada",
                    output / "landin"], check=True)


if __name__ == "__main__":
    main()
