"""Compare Xtensa placement and native selection with the Ada backend.

Both implementations receive the same logical words, labels and declared
home widths. Only the Landin selector sees the Landin placement decisions.
The direct cases bypass placement on both sides.
"""
import argparse
from dataclasses import dataclass
from pathlib import Path
import struct
import subprocess
import sys

from firmware_cases import ROOT, readers, same

sys.path.insert(0, str(ROOT / "scripts"))
import lane_refine

PROLOGUE = struct.Struct(">IBII")  # Low bytes, save a7, a7 home, register count.
FRAME = struct.Struct(">I")
HEADER = struct.Struct(">BBIII")


# A string goes through Add or Select_Word. Bytes are exact Add_Line text.
@dataclass(frozen=True)
class Case:
    name: str
    lines: list[str | bytes]
    widths: tuple[int, ...] = ()
    extent: int = 0  # Direct cases supply the entire frame here.
    serial: int = 37
    direct: bool = False
    compact: bool = True
    mode: int = 2  # 0 full bank, 1 compact bank, 2 placed
    far: bool = False

    def request(self):
        if self.direct:
            header = HEADER.pack(self.mode, 2 * self.compact, self.extent,
                                 self.serial, len(self.lines))
        else:
            header = (struct.pack(">III", self.serial, self.extent, len(self.widths))
                      + bytes(self.widths) + struct.pack(">I", len(self.lines)))
        data = bytearray(header)
        for line in self.lines:
            logical = isinstance(line, str)
            text = line.encode() if logical else line
            data += struct.pack(">BH", logical, len(text)) + text
            if self.direct and logical:
                data.append(0)  # No explicit bindings in direct selection.
        return bytes(data)


def arithmetic():
    # Keep every result live, including comparisons whose values must
    # be selected without a branch.
    for op in "li lui la lla".split():
        value = "target" if op in ("la", "lla") else "71"
        yield f"{op} x5, {value}"
        yield "sw x5, 0(sp)"
    for op in "mv sext.w neg not zext.b zext.h seqz snez sgtz".split():
        yield f"{op} x5, x10"
        yield "sw x5, 4(sp)"
    for op in "add sub mul mulhu mulh and or xor div divu rem remu sll srl sra sltu slt".split():
        yield f"{op} x5, x10, x11"
        yield "sw x5, 8(sp)"
    for op in "addi andi ori xori slti sltiu".split():
        yield f"{op} x5, x10, -27"
        yield "sw x5, 12(sp)"
    for op in "slli srli srai".split():
        for shift in (0, 15, 16, 31):
            yield f"{op} x5, x10, {shift}"
            yield "sw x5, 16(sp)"


def accesses():
    for op, width in (("lb", 1), ("lbu", 1), ("lh", 2), ("lhu", 2), ("lw", 4)):
        store = {1: "sb", 2: "sh", 4: "sw"}[width]
        for offset in (-4, 0, 1, 255 * width, 256 * width):
            yield f"{op} x5, {offset}(x10)"
            yield f"{store} x5, {offset}(x11)"
        yield f"{op} x5, -64(x8)"
        yield f"{store} x5, -32(x8)"
    for offset in (-4096, -64, 0, 127, 128, 4096):
        yield f"addi x6, x8, {offset}"
        yield "sw x6, 0(sp)"


def branches():
    for op in "beq bne blt bge bltu bgeu".split():
        yield f"{op} x10, x11, .Lexit"
    for op in "beqz bnez bltz bgez blez bgtz".split():
        yield f"{op} x10, .Lexit"


def comparisons():
    for op in "slt sltu slti sltiu seqz snez".split():
        right = {"slt": ", x11", "sltu": ", x11", "slti": ", -2", "sltiu": ", 9"}.get(op, "")
        for test in ("beqz", "bnez"):
            yield f"{op} x5, x10{right}"
            yield "li x6, 99"  # Dead between the comparison and its test.
            yield b"\t.loc 1 4"
            yield f"{test} x5, .Lexit"


def folded():
    for value in (1, 2, 32768, 65536, 131072, 1073741824, 7):
        yield f"li v0, {value}"
        yield "mv x6, v0"
        yield "sext.w x7, x6"
        for op in ("mul", "divu", "remu"):
            yield f"{op} x5, x10, x7"
            yield "sw x5, 0(sp)"
        yield "mul x5, x7, x10"
        yield "sw x5, 4(sp)"
    for value in (-129, -128, 0, 127, 128):
        yield f"li x5, {value}"
        yield "add x6, x5, x10"
        yield "add x7, x6, x5"
        yield "sw x7, 0(sp)"


def cases():
    entry, leave = "landin.entry", "landin.leave"
    yield Case("full", [entry, "mv x3, ra", "mv x26, x3", "li x8, 4096", "mv x10, x8",
                        "addi sp, sp, -32", *arithmetic(), *accesses(), "call helper",
                        "jalr ra, 0(x11)", *branches(), "j .Lexit", b".Lexit:", "jr x5", leave],
               direct=True, mode=0, compact=False)
    yield Case("scratch", [entry, "mv x10, x8", "li x18, 73", *arithmetic(), *accesses(),
                           "call helper", "mv x28, x18", "mv x28, x31", "addi sp, sp, -32",
                           *branches(), b".Lexit:", leave], extent=256, direct=True, mode=1)
    # A two-line movi/jx pair contributes to the original distance.
    # 8187 lines fit the conservative 131000-byte bound, 8188 do not.
    for distance in (8187, 8188):
        yield Case(f"compact-{distance}", ["j .Lend", *([b"\tnop"] * (distance - 2)),
                                           b".Lend:", "j .Lend", "j external"],
                   direct=True, mode=0)
    yield Case("directives", ["  .option push\n.cfi_startproc\n.attribute tag\n\t.balign 16",
                              b".Lstart:", "  nop\n\tfence\nfence.tso  ", "unimp"])
    yield Case("arithmetic", [entry, *arithmetic(), "li x31, 0", leave])
    yield Case("memory", [entry, *accesses(), "mv x5, x8", "sw x5, 0(sp)"], extent=16)
    yield Case("large-frame", [entry, *accesses(), "mv x5, x8", "sw x5, 0(sp)"], extent=8193)
    yield Case("folds", [entry, *folded(), "li x5, 0", "bnez x5, .Lexit", "li x6, -1",
                         "beqz x6, .Lexit", b".Lexit:", "div x5, x10, x11", "lw x9, 0(sp)"], (4,))
    yield Case("loop", [entry, "li v0, 0", "li v1, 0", b".Lloop:", "add v0, v0, v1",
                        "addi v1, v1, 1", "sltu x5, v1, x10", "bnez x5, .Lloop",
                        "mv x10, v0", "li x31, 0", leave], (4, 4))
    yield Case("join", [entry, "beqz x10, .Lother", "li v0, 2", "j .Ldone", b".Lother:",
                        "li v0, 4", b".Ldone:", "mul x10, x11, v0", "li x31, 0", leave], (4,))
    yield Case("copy", [entry, "mv v0, x10", "sext.w v1, v0", "add x11, v1, x10",
                        "sw v0, 4(sp)", "sw x10, 0(sp)", "li x31, 0", leave], (4, 4))
    for total in (7500, 7501):
        body = [entry, b".Lstart:", *branches(), *comparisons()]
        tail = ["j .Lstart", b".Lexit:", "li x31, 0", leave]
        yield Case(f"branches-{total}", body + ["nop"] * (total - len(body) - len(tail)) + tail,
                   far=total > 7500, serial=101)
    yield Case("calls", [entry, "mv v0, x10", "call first, 1", "call second, 1",
                         "add x10, x10, v0", leave], (4,))
    # Swap the first two arguments in place. The call and return
    # windows must each break the resulting transfer cycle with a8.
    swap = ["mv x5, x10", "mv x10, x11", "mv x11, x5"]
    yield Case("return-cycle", [entry, *swap, "li x31, 0", leave])
    yield Case("call-cycle", [entry, "call first, 0", *swap, "call second, 2", leave])
    yield Case("incoming-a7", [entry, "sw x15, 0(sp)", "jalr ra, 0(x10)", leave])
    yield Case("indirect", [entry, "la x5, helper", "jalr ra, 0(x5), 2",
                            "bnez x31, .Lfail", "j .Ldone", b".Lfail:", "unimp",
                            b".Ldone:", leave])
    # Force all six scratch webs across the call. Only a2-a6 survive.
    scratch = (5, 6, 7, 9, 18, 26)
    yield Case("scratch-spill", [entry, *[f"lw x{x}, {4*i}(x10)" for i, x in enumerate(scratch)],
                                 "call helper, 0", "add x10, x5, x6",
                                 *[f"add x10, x10, x{x}" for x in scratch[2:]], leave])
    widths = (1, 2, 4) * 8
    yield Case("weighted-spills", [entry, *[f"lw v{i}, {4*i}(x10)" for i in range(len(widths))],
                                   b".Lhot:", "add v23, v23, v22", "bnez v23, .Lhot",
                                   *[f"sw v{i}, {4*i}(sp)" for i in range(len(widths))]], widths)
    # Live at entry, packed beyond a single 64-bit liveness row and
    # beyond the scaled displacement limits for all three widths.
    yield Case("distant-homes", [b".Lagain:", *[f"sw v{i}, 0(sp)" for i in range(262)],
                                 "sw v260, 2048(v261)", "bnez v0, .Lagain"], (4,) * 260 + (1, 2))
    yield Case("fallback-values", [entry, "addi sp, sp, -32", "li v0, 7", "mv v1, v0",
                                   "sw v1, 0(v3)", "lw v3, 0(x8)", "jr v3"],
               (1, 2, 0, 4) + (4,) * 260, mode=1)
    yield Case("fallback-label", [entry, "bnez x10, .Loutside", "j .Llocal", b".Llocal:", leave],
               mode=1)
    yield Case("fallback-native", [entry, b"\tmemw", "call helper", leave], mode=1)
    yield Case("fallback-live-in", ["sw x5, 0(sp)"], mode=1)


def run(label, command, data, path):
    result = subprocess.run(command, input=data, capture_output=True, timeout=120)
    path.write_bytes(result.stdout)
    if result.returncode:
        raise ValueError(f"{label} exited {result.returncode}: "
                         + result.stderr.decode(errors="replace")[:1400])
    return result.stdout


def selection(case, placed, reference):
    """Check allocator statistics before handing the request to the selector."""
    offset = PROLOGUE.size
    expected = PROLOGUE.unpack_from(reference)
    actual = PROLOGUE.unpack_from(placed)
    if actual != expected:
        raise ValueError(f"prologue {actual} != Ada {expected}")
    frame, = FRAME.unpack_from(reference, offset)
    mode, flags, size, serial, _ = HEADER.unpack_from(placed, offset)
    header = (case.mode, 2 + case.far, frame, case.serial)
    if (mode, flags, size, serial) != header:
        raise ValueError(f"selector header {(mode, flags, size, serial)} != {header}")
    return placed[offset:]


def compare(case, reference, output, placement, machine):
    directory = output / case.name
    directory.mkdir()
    data = case.request()
    (directory / "input.bin").write_bytes(data)
    original = data if case.direct else b"\x02" + data
    expected = run(case.name + " Ada", [reference], original, directory / "ada.bin")
    assembly = expected if case.direct else expected[PROLOGUE.size + FRAME.size:]
    if not assembly:
        raise ValueError(f"{case.name}: Ada emitted no assembly")
    (directory / "ada.s").write_bytes(assembly)
    first = None
    for target, command in machine.items():
        key = f"{case.name} {target}"
        request = data
        if not case.direct:
            placed = run(key + " placement", placement[target], data, directory / (target + ".bin"))
            try:
                request = selection(case, placed, expected)
            except (ValueError, struct.error) as error:
                raise ValueError(f"{key}: {error}") from error
            if first is None:
                first = placed
            elif first != placed:
                raise ValueError(f"{key}: placement bytes differ across implementations")
        result = run(key + " selection", command, request, directory / (target + ".s"))
        same(key + " assembly", assembly, result)
    print(case.name, len(assembly), "assembly bytes matched", len(machine), "readers", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference", type=Path, required=True)
    lane_refine.argument(parser)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)

    def build(module):
        directory = output / module
        directory.mkdir()
        return readers(args.refine.resolve(), directory, "compiler/landin/" + module)

    placement = build("xtplace_probe")
    machine = build("xtmachine_probe")
    for case in cases():
        compare(case, args.reference.resolve(), output, placement, machine)


if __name__ == "__main__":
    main()
