"""Compare firmware producers at the assembler and linker boundaries.

Use the same bootstrap driver for verified application code, tool invocation,
boot2 checksum, ESP packaging, post-link contract checks and reports. The
second invocation replaces only the firmware producer's outputs before GCC
reads them. Keep every input and both result trees for inspection.
"""
import argparse
import difflib
import json
import math
from pathlib import Path
import py_compile
import re
import shutil
import struct
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
LANES = ROOT / "environments/cortex-m/lanes"
CPUS = ("cortex-m0", "cortex-m0plus", "cortex-m3", "cortex-m4", "cortex-m7",
        "cortex-m33", "hazard3", "sifive-e31", "esp-rv32imc", "esp-rv32imac-clic",
        "xtensa-lx6", "xtensa-lx7")
LEVELS = ("armv6-m", "armv6-m", "armv7-m", "armv7e-m", "armv7e-m", "armv8-m.main",
          "rv32imac", "rv32imac", "rv32imc", "rv32imac", "xtensa-esp32", "xtensa-esp32s3")
BOOTS = ("vector-table", "rp2040-boot2", "rp2350-image-block", "esp-app-image")
PREPARE = """mut stack: [256]u8 = zeroed
first: (argument: usize) -> noreturn = loop do end loop end first
link(keep) go: () -> none =
    _ = compiler.stack_prepare(stack[0..<128], first, usize(addr stack[128]))
end go
"""
PANIC = """public panic_handler: (kind: panic.panic_kind, site: u32) -> noreturn =
    loop do end loop
end panic_handler"""
SECTIONS = """link(section: ".rodata.pair", keep, align: 16) left: [4]u8 = [of 1]
link(section: ".rodata.pair") right: [4]u8 = [of 2]
link(section: ".bss.buffer", keep, align: 32) mut buffer: [8]u8 = zeroed"""


def descriptions():
    for machine in ("cortex_m", "riscv"):
        yield machine, ROOT / "platform" / machine / "reference"
    for root in (ROOT / "devices", LANES):
        for path in sorted((root / "descriptions").iterdir()):
            if path.is_dir() and path.name not in ("esp32", "esp32s3"):
                yield root.name + "-" + path.name, path


def extent(expr):
    # The shipped maps use literal addresses and products of literals.
    return math.prod(int(x.strip(), 0) for x in expr.split("*"))


def description(path):
    source = "\n".join(f.read_text() for f in sorted(path.glob("*.ldn")))

    def one(pattern):
        value, = re.findall("^" + pattern, source, re.M)
        return value

    regions = [(name, extent(start), extent(size), access)
               for name, start, size, access in re.findall(
                   r'^linker\.region\("(\w+)", (.*?), (.*?), "(\w+)"\)', source, re.M)]
    placed = dict(re.findall(r'^linker\.place\("(\w+)", "(\w+)"', source, re.M))
    return dict(cpu=CPUS.index(one(r'compiler\.core\("([^"]+)"\)')),
                boot=BOOTS.index(one(r'compiler\.boot\("([^"]+)"\)')),
                vectors=int(one(r'compiler\.vectors\((\d+)\)')),
                irqs={16 + int(n) for n in re.findall(
                    r'^compiler\.interrupt\("[^"]+", (\d+)\)', source, re.M)},
                stage=bool(re.search(r"^link\(boot_stage\)", source, re.M)),
                vfp='compiler.float_unit("fpv5-d16")' in source,
                cache='compiler.cache("armv7-m-l1", 32)' in source,
                regions=regions, placed=placed,
                stack=extent(one(r'linker\.place\("stack", "\w+", (.+)\)')))


def program(path, p, extra=""):
    cpu = p["cpu"]
    names = [r[0] for r in p["regions"]]
    code = [] if path.name == "reference" else ["import descriptions/" + path.name]
    handlers, items = {}, []

    def handler(index, slot, symbol, naked=False, region="", section=""):
        attrs = [f"vector: {slot}"]
        if region:
            attrs.append(f'region: "{region}"')
        if section:
            attrs.append(f'section: "{section}"')
        items.append((index, 0, region, section, False, 0, False))
        handlers[slot] = (symbol, naked, region, section.startswith(".ramtext."))
        machine = "naked" if naked else "interrupt"
        body = 'assembler.block("mret")' if naked else ""
        code.append(f'link({", ".join(attrs)}) extern({machine}) {symbol}: () -> none = {body} end {symbol}')

    if cpu == 6:
        handler(1, 16, "irq", region="RAM")
        handler(2, 7, "tick", naked=True, section=".ramtext.tick")
        handler(3, 3, "soft", naked=True)
    else:
        slot = {7: 7, 8: 1, 9: 17}.get(cpu, min(p["irqs"], default=15))
        handler(1, slot, "irq")
    region = next((name for name in ("SCRATCH_X", "DTCM") if name in names), "")
    if region:
        items.append((len(handlers) + 1, 2, region, "", False, 0, False))
        code.append(f'link(region: "{region}") mut scratch: u32 = 7')
    index = len(handlers) + bool(region) + 1
    items.extend([(index, 2, "", "", False, 0, False),
                  (index + 1, 0, "", "", False, 0, False)])
    code.append("mut counted: u32 = 1")
    code.append("start: () -> none = counted += " + ("scratch" if region else "1") + " end start")
    if extra.startswith("link(region:"):
        placement, = re.findall(r'region: "(\w+)"', extra)
        kind = 3 if "zeroed" in extra else 0
        items.append((index + 2, kind, placement, "", True, 0, cpu >= 6 and kind == 3))
    elif extra == PANIC:
        code.insert(0, "import core/panic")
    elif extra == SECTIONS:
        items.extend([(index + 2, 1, "", ".rodata.pair", True, 16, False),
                      (index + 3, 1, "", ".rodata.pair", False, 0, False),
                      (index + 4, 3, "", ".bss.buffer", True, 32, cpu >= 6)])
    code.append(extra)
    return "\n".join(code) + "\n", handlers, items


def string(value):
    data = value.encode()
    return struct.pack(">H", len(data)) + data


def request(p, ram, handlers, items, debug=False, prepared=False, archives=False, panic=False):
    names = [r[0] for r in p["regions"]]

    def region(name):
        return names.index(name) + 1 if name else 0

    data = bytearray([p["cpu"], p["boot"], p["stage"], p["vfp"], p["cache"],
                      ram, debug, archives, len(names)])
    for name, start, size, access in p["regions"]:
        data += string(name) + struct.pack(">IIBB", start, size, "w" in access, "x" in access)
    data += bytes(names.index(p["placed"][key])
                  for key in ("vectors", "text", "rodata", "data", "bss", "stack"))
    data += struct.pack(">IH", p["stack"], p["vectors"])
    for i in range(p["vectors"]):
        symbol, naked, placement, ramtext = handlers.get(i, ("", False, "", False))
        data += bytes([i in p["irqs"]]) + string(symbol) + bytes([naked, region(placement), ramtext])
    data += struct.pack(">H", len(items))
    for index, kind, placement, section, keep, align, push in items:
        data += struct.pack(">HBB", index, kind, region(placement)) + string(section)
        data += struct.pack(">BHB", keep, align, push)
    data += string("start") + string(".Llandin_stack_limit" if prepared else "")
    # In this closure core/panic supplies the first four atoms through unreachable.
    return data + string("panic_handler" if panic else "") + struct.pack(">H", 4 if panic else 0)


def same(label, a, b):
    if a == b:
        return
    diff = difflib.unified_diff(a.decode(errors="replace").splitlines(),
                                b.decode(errors="replace").splitlines(), n=2)
    raise ValueError(f"{label} differs\n" + "\n".join(diff)[:1400])


def irq_body(assembly):
    first = assembly.index(b"\nirq:\n") + 1
    end = assembly.index(b"\t.size irq,", first)
    return assembly[first:end]


def substitute(directory, args):
    """Run inside the driver's staging directory, once per GCC command."""
    _, startup, script, stage, padding, *sections = (directory / "outputs").read_bytes().split(b"\0")
    if "-c" in args:
        path = Path(args[args.index("-c") + 1])
        asm = path.read_bytes()
        if (directory / "selected.s").exists():
            # Only the driver appends the source-map identity.
            body, marker, identity = asm.partition(b"# Landin caller files ")
            selected = (directory / "selected.s").read_bytes()
            same("whole firmware assembly", body, selected)
            built = selected + marker + identity
            path.write_bytes(built)
            (directory / "assembled.s").write_bytes(built)
            return
        if startup.startswith(b".section .isr_vector,"):
            start = asm.index(b".section .isr_vector,")
        elif b".section .text.landin_entry," in asm:
            start = asm.index(b".section .text.landin_entry,")
        else:
            start = asm.index(b"\t.section .isr_vector,")
        stop = asm.index(b"\n\n", start) + 1
        same("startup", asm[start:stop], startup)
        built = asm[:start] + startup + asm[stop:]
        if stage:
            begin = built.index(b"\t.section .boot2," if padding else b"\t.section .text.landin_firmware_reset_stage,")
            end = built.index(b":\n", begin) + 2
            same("stage", built[begin:end], stage)
            built = built[:begin] + stage + built[end:]
        if padding:
            begin = built.index(b"\t.size _landin_firmware_boot2,")
            end = built.index(b"\t.word 0\n", begin) + len(b"\t.word 0\n")
            same("boot2 padding", built[begin:end], padding)
            built = built[:begin] + padding + built[end:]
        # Match a section by its item identity or explicit source name,
        # independent of its region, flags, alignment and section type.
        contributors = {}
        for section in ([] if (directory / "stacks.s").exists() else sections):
            name = section.split(b" ", 1)[1].split(b",")[0]
            key = re.search(rb"\.landin_(?:routine_|datum_)?(\d+)$", name)
            suffix = rb"[^,\n]*\.landin_(?:routine_|datum_)?" + key[1] if key else re.escape(name)
            pattern = rb"^\t\.(?:push)?section " + suffix + rb",[^\n]*\n"
            # Cortex-M selects a zero datum twice. RV32 pushes its
            # BSS section after selecting an ordinary datum section.
            if section.startswith(b"\t.pushsection "):
                pattern = pattern.replace(b"(?:push)?", b"push")
            matches = list(re.finditer(pattern, built, re.M))
            if name == b".rodata.pair":
                index = contributors.get(name, 0)
                contributors[name] = index + 1
                matches = matches[index:index + 1]
            if not matches:
                raise ValueError(f"missing section {name!r}")
            for match in reversed(matches):
                end = match.end()
                if b"\t.balign " in section:
                    end = built.index(b"\n", end) + 1
                same("item section", built[match.start():end], section)
                built = built[:match.start()] + section + built[end:]
        if (directory / "stacks.s").exists():
            expected, = sections
            begin = built.index(b"\t.section .text.landin_stack,")
            end = built.index(b"\t.popsection\n", begin) + len(b"\t.popsection\n")
            same("Xtensa stack helpers", built[begin:end], expected)
            built = built[:begin] + expected + built[end:]
        if (directory / "irq.s").exists():
            expected = irq_body(built)
            handler = (directory / "irq.s").read_bytes()
            same("Thumb interrupt", expected, handler)
            built = built.replace(expected, handler, 1)
        path.write_bytes(built)
        (directory / "assembled.s").write_bytes(built)
    else:
        index = args.index("-T") + 1
        path = Path(args[index + (args[index] == "-Xlinker")])
        if path.name == "core.elf.ld":
            same("linker script", path.read_bytes(), script)
            path.write_bytes(script)
        (directory / "linked.ld").write_bytes(path.read_bytes())


def invoke(directory, gcc, args):
    substitute(directory, args)
    result = subprocess.call([gcc, *args])
    if not result and "-c" not in args and (directory / "custom.ld").exists():
        # Keep the linker's result even if the driver refuses publication.
        shutil.copyfile(args[args.index("-o") + 1], directory / "before-contract")
    return result


def build(directory, refine, command, source, gcc, candidate, custom, refusal):
    (directory / "app").mkdir(parents=True)
    if "linker.library" in source:
        if not (directory / "libpeer.a").exists():
            (directory / "libpeer.a").write_bytes(b"!<arch>\n")
        command = [*command, "-L."]
    (directory / "app/main.ldn").write_text(source)
    if candidate:
        proxy = directory / "tool-gcc"
        proxy.write_text(f"#!{sys.executable}\nimport sys\n"
                         f"sys.path.insert(0, {str(Path(__file__).resolve().parent)!r})\n"
                         f"from firmware_cases import invoke, Path\n"
                         f"sys.exit(invoke(Path({str(directory)!r}), {gcc!r}, sys.argv[1:]))\n")
        proxy.chmod(0o700)
        gcc = str(proxy)
    args = [refine, "compile", "--root=.", "--library=" + str(ROOT), "--keep-asm", "--firmware-entry=start",
            "--build-report=build.json", "--stack-report=stack.json", "--toolchain=" + gcc, *command]
    if custom is not None:
        (directory / "custom.ld").write_bytes(custom)
        args.append("--linker-script=custom.ld")
    result = subprocess.run([*args, "app", "-o", "core.elf"], cwd=directory,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=60)
    (directory / "compile.log").write_bytes(result.stdout)
    if result.returncode != int(bool(refusal)) or refusal.encode() not in result.stdout:
        raise ValueError(f"{directory} expected {refusal or 'success'}\n{result.stdout.decode()}")
    if refusal and (directory / "core.elf").exists():
        raise ValueError(f"{directory} published a refused image")
    if not refusal:
        symbols = subprocess.check_output([gcc_tool(command, "readelf"), "-Ws", "core.elf"], cwd=directory)
        (directory / "symbols").write_bytes(symbols)


def gcc_tool(command, tool):
    if "--target=xtensa" in command:
        level, = [a.split("=")[1] for a in command if a.startswith("--level=")]
        return shutil.which(level + "-elf-" + tool)
    prefix = "riscv64-elf-" if "--target=rv32" in command else "arm-eabi-"
    return shutil.which(prefix + tool)


def rom_check(programs, directory, image, p, readelf, bad):
    sections = subprocess.check_output([readelf, "-SW", image], text=True)
    name = ".boot2" if p["boot"] == 1 else ".embedded_block"
    section, = [line.split("]")[1].split() for line in sections.splitlines() if f"] {name} " in line]
    address, offset, length = (int(field, 16) for field in section[2:5])
    origin, = [start for region, start, _, _ in p["regions"] if region == p["placed"]["vectors"]]
    request = struct.pack(">BBBIH", 255, p["boot"], p["cpu"], address - origin, length)
    request += image.read_bytes()[offset:offset + length]
    (directory / "rom.in").write_bytes(request)
    for command in programs:
        result = subprocess.run(command, input=request, timeout=30)
        if result.returncode != (4 if bad else 0):
            raise ValueError(f"{directory} {command} ROM check exited {result.returncode}")


def compare(output, refine, programs, key, path, ram, *, debug=False, extra="",
            refusal="", custom=None, level=None, bad_rom=False):
    p = description(path)
    source, handlers, items = program(path, p, extra)
    data = request(p, ram, handlers, items, debug, extra == PREPARE, "linker.library" in extra,
                   panic=extra == PANIC)
    ada, landin = (output / side / key for side in ("ada", "landin"))
    landin.mkdir(parents=True)
    (landin / "input").write_bytes(data)
    if p["cpu"] < 6 and not debug:
        group = "prepared" if extra == PREPARE else "ordinary"
        profile = {"armv6-m": 0, "armv7-m": 1, "armv7e-m": 3 if p["vfp"] else 2,
                   "armv8-m.main": 4}[level or LEVELS[p["cpu"]]]
        shutil.copyfile(output / "thumb" / f"{group}-{profile}.s", landin / "irq.s")
    run = subprocess.run(programs[0], input=data, capture_output=True, timeout=10)
    for command in programs[1:]:
        other = subprocess.run(command, input=data, capture_output=True, timeout=30)
        if other.returncode != run.returncode:
            raise ValueError(f"{key} {command} exit {other.returncode}: {other.stderr}")
        same(f"{key} {command}", run.stdout, other.stdout)
    (landin / "outputs").write_bytes(run.stdout)
    no_ram = ram and path.name in ("microbit_rodata_in_ram", "sifive_e_rodata_in_ram")
    if run.returncode != (3 if no_ram else 0):
        raise ValueError(f"{key} probe exit {run.returncode} {run.stderr}")
    if no_ram:
        refusal = "--firmware-layout=ram needs an executable writable"
    cpu = p["cpu"]
    args = ["--target=" + ("rv32" if cpu >= 6 else "cortex-m0"),
            "--level=" + (level or LEVELS[cpu]), "--firmware-layout=" + ("ram" if ram else "boot")]
    if debug:
        args.append("--debug=lines")
    if path.name != "reference":
        args.append("--root=" + str(path.parents[1]))
    gcc = gcc_tool(args, "gcc")
    # Use one working path for both passes so debug paths and source
    # identities match. Move the entire first result out before rebuilding.
    work = output / "work"
    ada.parent.mkdir(exist_ok=True)
    build(work, refine, args, source, gcc, False, custom, refusal)
    work.rename(ada)
    landin.rename(work)
    build(work, refine, args, source, gcc, True, custom, refusal)
    work.rename(landin)
    if no_ram:
        print(key, "no executable RAM", flush=True)
        return
    for artifact in ("assembled.s", "linked.ld"):
        if not (landin / artifact).exists():
            raise ValueError(f"{key} producer did not reach {artifact}")
    if not ram and p["boot"] in (1, 2) and (custom is not None or not refusal):
        image = landin / ("before-contract" if custom is not None else "core.elf")
        rom_check(programs, landin, image, p, gcc_tool(args, "readelf"), bad_rom)
    if refusal:
        print(key, "refused", refusal, flush=True)
        return
    extra = []
    if custom is None:
        extra.append("core.elf.ld")
    if p["boot"] == 3 and not ram:
        extra.append("core.elf.bin")
    check_link(key, ada, landin, run.stdout.split(b"\0", 1)[0], debug, extra)


def check_link(key, ada, landin, limits, debug, extra):
    """Check the linked products and the writer's independent capacity figures."""
    files = ["core.elf.s", "core.elf.o", "core.elf", "core.elf.map", "symbols", "stack.json"]
    if debug:
        files.append("core.elf.sources.json")
    for artifact in files + extra:
        same(key + "/" + artifact, (ada / artifact).read_bytes(), (landin / artifact).read_bytes())
    report = json.loads((ada / "build.json").read_text())["firmware"]
    if report != json.loads((landin / "build.json").read_text())["firmware"]:
        raise ValueError(key + " firmware report differs")
    symbols = {row.split()[-1]: int(row.split()[1], 16)
               for row in (ada / "symbols").read_text().splitlines() if "_landin_firmware_stack_" in row}
    expected = [report[k] for k in ("code_limit", "static_ram_limit", "ram_layout_limit")]
    expected += [symbols["_landin_firmware_stack_top"], symbols["_landin_firmware_stack_bottom"],
                 report["vector_address"]]
    actual = list(map(int, limits.split()))
    if actual != expected:
        raise ValueError(f"{key} limits {actual} != {expected}")
    print(key, "code", report["code_used"], "static", report["static_ram_used"], "limits", actual, flush=True)


def readers(refine, output, source):
    programs = {}
    for arch, target in (("x86_64", "x86-64"), ("arm64", "arm64")):
        binary = output / arch
        subprocess.run([refine, "compile", "--library=.", "--root=.", "--link=libc",
                        "--target=linux-" + target, source, "-o", binary],
                       check=True, cwd=ROOT, timeout=300)
        programs[arch] = [binary] if arch == "x86_64" else ["qemu-aarch64", binary]
        script = binary.with_suffix(".py")
        python = [sys.executable, "-I", "-B"]
        command = [*python, "compiler/trial/translate.py", source, arch]
        script.write_bytes(subprocess.check_output(command, cwd=ROOT, timeout=60))
        same(arch + " translation", script.read_bytes(),
             subprocess.check_output(command, cwd=ROOT, stderr=subprocess.PIPE, timeout=60))
        programs[arch + "-python"] = [*python, py_compile.compile(str(script), doraise=True)]
    return programs


def interrupts(refine, output):
    # Compile just the bound handler through the verified Thumb pipeline.
    # Whether a sibling prepares a stack is a whole-program fact.
    from compare import frame, host, probe_stack, run

    output.mkdir()
    programs = readers(refine, output, "compiler/landin/compare")
    request = frame(host("public extern(interrupt) irq: () -> none = end irq\n"))
    with probe_stack(programs, output, 512) as probes:
        for group, header in (("ordinary", 64165), ("prepared", 64135)):
            for profile in range(5):
                key = f"{group}-{profile}"
                data = (header - 3 * profile - 1).to_bytes(2, "big") + request
                (output / (key + ".in")).write_bytes(data)
                traces = [run(command, output / f"{key}.{label}", data)
                          for label, command in probes.items()]
                for trace in traces[1:]:
                    same(key, trace, traces[0])
                body = irq_body(traces[0])
                if (b"landin_stack_limit" in body) != (group == "prepared"):
                    raise ValueError(f"{key} wrong interrupt frame")
                (output / (key + ".s")).write_bytes(body)


def controls(output, refine, programs, profiles):
    def check(key, name, ram=False, **options):
        compare(output, refine, programs, key, profiles[name], ram, **options)

    for name in ("devices-stm32h753_cached", "devices-rp2350_hazard3", "devices-esp32c5"):
        check(name + "-lines", name, debug=True)
    for name, level in (("cortex_m", "armv7-m"), ("riscv", "rv32imac_zbb_zbkb")):
        check(level, name, level=level)
        check(name + "-prepared", name, extra=PREPARE)
        check(name + "-panic", name, extra=PANIC, debug=True)
        check(name + "-sections", name, extra=SECTIONS)
        check(name + "-archives", name, extra='linker.library("peer")')
        check(name + "-stack", name, extra="link(keep) mut image: [12289]u8 = zeroed",
              refusal="reserved 4 KiB stack")
        check(name + "-flash", name, extra="link(keep) image: [32700]u8 = [of 1]",
              refusal="initialized image exceeds flash")
        check(name + "-capacity", name, True, extra="link(keep) mut image: [12100]u8 = zeroed",
              refusal="RAM capacity exceeded")
        check(name + "-readonly", name, extra='link(region: "FLASH", keep) helper: () -> none = end helper')
        check(name + "-bss", name, extra='link(region: "RAM", keep) mut big: [32]u8 = zeroed')
    check("region-overflow", "devices-rp2040",
          extra='link(region: "SCRATCH_X", keep) mut large: [4096]u8 = zeroed',
          refusal="overflowed by 8 bytes")

    # Pass a generated script back as a developer script. Remove or
    # corrupt one clause at a time, including the two ROM formats.
    def script(name):
        return (output / "landin" / (name + "-boot") / "linked.ld").read_bytes()

    for name in ("devices-rp2040", "riscv"):
        good = script(name)
        check(name + "-custom", name, custom=good)
        check(name + "-short-stack", name, custom=good.replace(b"stack_top - 4096", b"stack_top - 2048"),
              refusal="clause 3, the stack")
    bad = script("devices-rp2040").replace(
        b"{ KEEP(*(.boot2)) } > FLASH",
        b"{ _landin_firmware_boot2 = .; LONG(1) . = ORIGIN(FLASH) + 256; } > FLASH\n  /DISCARD/ : { *(.boot2) }")
    check("bad-checksum", "devices-rp2040", custom=bad, refusal="checksum is not the CRC-32", bad_rom=True)
    for name in ("devices-rp2350", "devices-rp2350_hazard3"):
        bad = script(name).replace(b".embedded_block : {", b".embedded_block ORIGIN(FLASH) + 4096 : {")
        bad = re.sub(rb"ASSERT\(ADDR\(\.embedded_block\)[^\n]+\n[^\n]+\n", b"", bad)
        check(name + "-late-block", name, custom=bad, refusal="ends past the first 4 KiB", bad_rom=True)
        check(name + "-last-block", name, custom=bad.replace(b"FLASH) + 4096 :", b"FLASH) + 4076 :"))
        other = b"0x10210142" if name.endswith("hazard3") else b"0x11010142"
        changed = script(name).replace(
            b"{ KEEP(*(.embedded_block)) } > FLASH",
            b"{ _landin_firmware_image_block = .; LONG(0xffffded3) LONG(" + other +
            b") LONG(0x1ff) LONG(0) LONG(0xab123579) } > FLASH\n  /DISCARD/ : { *(.embedded_block) }")
        check(name + "-wrong-core", name, custom=changed, refusal="image type is", bad_rom=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("refine", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    output, refine = args.output.resolve(), args.refine.resolve()
    output.mkdir()
    interrupts(refine, output / "thumb")
    programs = list(readers(refine, output, "compiler/landin/firmware_probe").values())
    profiles = dict(descriptions())
    for name, path in profiles.items():
        for ram in (False, True):
            compare(output, refine, programs, name + ("-ram" if ram else "-boot"), path, ram)
    controls(output, refine, programs, profiles)
    subprocess.run([sys.executable, ROOT / "scripts/compare_images.py", output / "ada", output / "landin"],
                   check=True)


if __name__ == "__main__":
    main()
