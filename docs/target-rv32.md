# RV32 firmware

`--target=rv32` builds firmware for 32-bit RISC-V microcontrollers: an
image with no operating system under it, which the core starts from
reset. This page says what works, runs a first program under QEMU, reads
a trap with a debugger, says how to package it for a board, and then
gives the contracts the compiler keeps, from [How the compiler builds an
image](#how-the-compiler-builds-an-image) on.

## What works

| `--level` | cores built at this level |
| --- | --- |
| `rv32imc`, the default | the ESP32-C3's |
| `rv32imac` | the RP2350's Hazard3, SiFive's E31, the ESP32-C5's |

Each core is listed at its own level; an `rv32imac` core also runs code
built at `rv32imc`. `rv32imac` adds the A extension's atomic
read-modify-write, which `rv32imc` refuses. [CPU feature
levels](targets.md#cpu-feature-levels) gives the tool arguments of each.

- **The program** has no hosted `main` convention and no exit status.
  The examples here use an entry `start: () -> none`, named with
  `--firmware-entry`, and the compiler supplies the vector table, the
  trap entry and the reset code that calls it. The entry is a defined,
  nongeneric routine of the entry module, not a C one, and need not be
  public: an ordinary `() -> none` or `() -> noreturn` routine or a naked
  `() -> none` one, declaring no failures, as [firmware images and
  reset](../spec-targets.md#firmware-images-and-reset) states in full.
- **The library:** `core`, `numeric` and `strings`, and `platform/riscv`
  for interrupts, waiting and barriers. The `hosted` modules need an
  operating system and are refused.
- **The memory map** is the device description's that the program
  imports. With none, the image has the reference profile: QEMU
  `sifive_e`'s map, 32 KiB of flash at `0x2040_0000` and 16 KiB of RAM at
  `0x8000_0000`. The repository's `devices/descriptions` describes the
  ESP32-C3, the ESP32-C5 and the RP2350's Hazard3 cores.
- **C** follows the soft-float `ilp32` convention at both levels:
  `layout(c)` records, C function types, `extern(c)` imports and `public
  extern(c)` definitions, and C archives linked with `linker.library`. A
  variadic C call is refused. f32 and f64 arithmetic is in software.
- **Debugging:** `--debug=lines` gives a debugger line tables and
  functions; `--debug=none` is the default. An exception, or an
  interrupt no handler takes, is recorded in five memory cells that any
  probe can read, [below](#reading-a-trap).
- **The link** needs a RISC-V GCC for bare metal: unless `--toolchain`
  names one, `refine` tries `riscv64-elf-gcc`, then
  `riscv64-unknown-elf-gcc`. Checking and `--emit=asm` need no GCC.

## Running a firmware image under QEMU

This program adds up the squares of 1 to 10 and writes the sum to the
serial port of QEMU's `sifive_e` machine, whose map is the reference
profile's. It is [the Cortex-M
example](../examples.md#firmware-for-a-microcontroller) with the E31's
UART in place of the micro:bit's:

```landin
--  Firmware for RV32: add up the squares of 1 to 10 and write the sum as
--  a line to the serial port of QEMU's `sifive_e` machine.  There is no
--  `main` and no host; the build names `start` as the entry.
import core/text

--  The SiFive E31's first UART and the two registers of it the program
--  uses, as offsets from its address.
uart: usize = 0x1001_3000
transmit_data: usize = 0x00
transmit_control: usize = 0x08

--- Write `value` to the UART's register at `offset`.
put: (offset: usize, value: u32) -> none =
    port: ptr mut u32 = ptr(uart + offset)
    compiler.register_write(port, value, compiler.normal_write,
                            compiler.write_zero, 0xffff_ffff)
end put

--- Wait until the UART has room, then send one byte.
send: (byte: u8) -> none =
    data: ptr u32 = ptr(uart + transmit_data)
    loop do
        full: u32 = compiler.register_read(data, compiler.normal_read)
        break when full & 0x8000_0000 == 0
    end loop
    put(transmit_data, u32(byte))
end send

--- The sum of the squares of 1 to `last`.
sum_of_squares: (last: u32) -> (sum: u32) =
    sum = 0
    for n in u32(1)..last do
        sum += n * n
    end for
end sum_of_squares

--- The entry: the compiler's reset calls it once memory is ready.
start: () -> none =
    put(transmit_control, 1)
    sum: u32 = sum_of_squares(10)
    mut room: [48]u8 = zeroed
    mut line := text.over(room)
    text.format(line, "sum of squares: {}\n", [any(addr sum)]) else none
    for byte in room[0..<text.length(line)] do
        send(byte)
    end for
end start
```

`qemu-system-riscv32` comes with QEMU's RISC-V system emulators, which
Homebrew's and Nix's `qemu` include, and with Espressif's QEMU:

```sh
refine compile --target=rv32 --firmware-entry=start main.ldn -o firmware.elf
qemu-system-riscv32 -M sifive_e -display none -monitor none -serial stdio -kernel firmware.elf
```

The emulator prints the program's line and keeps running until you stop
it, with Ctrl-C:

```text
sum of squares: 385
```

The image is built at `rv32imc`, which the E31, an `rv32imac` core, also
runs.

### Reading a trap

When the entry returns with no panic handler selected, as here, the image
reaches the compiler's `_landin_firmware_returned`, an illegal
instruction, so it traps; a program that selects a panic handler goes
there first. Every exception, and every interrupt no handler takes,
enters `_landin_firmware_unhandled`, which records it in five cells and
waits; an interrupt a handler takes does not. Start QEMU with `-gdb
tcp::1234` added and read the cells from another terminal:

```sh
gdb-multiarch firmware.elf -ex 'target remote :1234' -ex 'x/5wx &_landin_firmware_trap_cause'
```

In one run of this image GDB printed:

```text
0x80000018 <_landin_firmware_trap_cause>:	0x00000002	0x20400122	0x00000000	0x80004000
0x80000028 <_landin_firmware_trap_count>:	0x00000001
```

The cause, 2, is an illegal instruction, at the address in the second
cell, and the count says one trap has reached the entry; the addresses
are this image's and move with the program. [The trap
entry](#the-trap-entry) below describes every cell, and how to stop at
the entry with `hbreak *_landin_firmware_unhandled`.

## Packaging it for a board

The example writes to the E31's UART at `0x1001_3000`, which QEMU's
machine has and the boards' chips do not. Before a board can print
anything, change `uart` and its register offsets to that chip's UART and
add the code that sets up its pins and clock; nothing here does that for
you, and the project's own board runs check builds and recorded
programs, not this example.

A board needs its chip's map and boot format, so the program imports the
board's description. The descriptions are in the source repository's
`devices/` directory, not in a release archive; name that directory with
`--root`. For an ESP32-C3, with `board.ldn` holding only `import
descriptions/esp32c3`:

```sh
refine compile --root=PATH/TO/devices --target=rv32 --level=rv32imc --firmware-entry=start --emit=exe main.ldn board.ldn -o firmware
```

Beside the ELF `firmware`, `refine` writes `firmware.bin`, the image the
ESP chip's ROM boots, which goes to the description's flash offset: 0x0
on the ESP32-C3 and 0x2000 on the ESP32-C5, with
[esptool](https://docs.espressif.com/projects/esptool/)'s `write-flash
OFFSET firmware.bin`. An RP2350's Hazard3 cores, `descriptions/rp2350_hazard3`
at `rv32imac`, take the ELF through probe-rs or picotool. [Loading an
image onto your own board](targets.md#loading-an-image-onto-your-own-board)
gives the route for every chip.

## How the compiler builds an image

The sections from here on are the contracts the compiler keeps, for work
on the compiler and for firmware that links C or handles interrupts.
`D660` names a decision, recorded under `docs/decisions/`; `refine
explain --full D660` prints it.

### The target

`Targets.RV32` (`rv32`) is RISC-V microcontroller firmware: little-endian
ELF32, the psABI's ILP32 soft-float layout with natural alignment, an
eight-byte `i64` at eight and a 16-byte stack, and `compiler.c_riscv_ilp32`
(D660). Its levels are `rv32imc`, the default, and `rv32imac`. It is
firmware as `cortex-m0` is: the program imports a device description, or
is given `platform/riscv/reference`, QEMU `sifive_e`'s map at the Cortex-M
reference's capacities (D661), and a description names one of the RISC-V
cores, `hazard3`, `sifive-e31`, `esp-rv32imc` or `esp-rv32imac-clic`, whose
interrupt model decides which mcause codes a handler's slot may be (D662).
The toolchain identity is `riscv64-elf`, the locked nix-packages compiler's; with
no `--toolchain`, a link tries `riscv64-elf-gcc` and then
`riscv64-unknown-elf-gcc`. `layout(c)` structs, C function types, `extern(c)`
imports, `public extern(c)` definitions, `platform/c` aliases and archive
linking via `linker.library` are enabled under soft-float `ilp32` (D677, D923,
D6320); variadic C calls stay refused (D922). The [RV32 emulator recipe](../environments/cortex-m/README.md)
locates its controls and corpus in the shared embedded-tool environment;
[Xtensa has its own runner recipe](../environments/xtensa/README.md).
[Loading an image onto your own board](targets.md#loading-an-image-onto-your-own-board)
says what an RV32 board is given.

### The image and its interrupt slots

A firmware image is compiler-owned text and the program's routines, laid
out by `Landin.Backend.Firmware` from the profile (D680, D686). Its first
word, at its vectors' region's origin past the boot kind's prefix, is
`_landin_firmware_entry`, a `j` to reset or to the description's stage,
and the table follows at `Firmware.Vector_Address`, one `j` per slot,
both assembled with no compression and no relaxation. What a slot jumps
to is the core's interrupt model's (D662, D680):

| model | cores | mtvec | slot N |
|---|---|---|---|
| `vectored` | `sifive-e31`, `esp-rv32imc` | the table, mode 1 | the hardware's: a stub `_landin_firmware_slot_N` for an interrupt routine, the routine itself for a naked one; slot 0 takes every exception |
| `clic` | `esp-rv32imac-clic` | `_landin_firmware_trap`, mode 3 | called from that common entry by mcause's low twelve bits; with the interrupt's `shv` set, which the program writes, entered by the CLIC through word N of `_landin_firmware_vector_addresses`, which mtvt names: the slot's stub, or the unhandled entry (D830) |
| `xh3irq` | `hazard3` | the table, mode 1 | 11 is `_landin_firmware_external`, which calls slot 16 + IRQ while meinext names one |

A `j` reaches 1 MiB. A routine a slot would jump to itself that is linked
in another region than the text, some byte of which is farther from the
table than that (`.ramtext` at 0x2000_0000 under a table at 0x1000_0000),
is entered through `_landin_firmware_far_N`, a stub beside the table that
reaches it with `auipc` and `jr` (D1290). A naked routine the hardware
enters still finds every register as the hardware left it: the stub keeps
t0 in 16 bytes below the interrupted sp and a landing linked beside the
routine restores both. An image with no such routine has no stub and is
unchanged.

A stub saves ra, t0-t6 and a0-a7 below the interrupted sp, 64 bytes or,
with a stack limit cell, 80, calls the routine, an ordinary frame,
restores and returns with `mret`; its unwind rules return to mepc. A slot
no handler takes, and every exception, jumps to
`_landin_firmware_unhandled`. A naked routine in a dispatched slot is
L0347.

### The trap entry

The unhandled entry records the trap before it masks interrupts and waits
(D656), so a trap is named by plain memory reads over any probe, even one
that cannot read the core's CSRs. Five words of
`.bss.landin_firmware_trap`, first in `.bss` under the derived script:

| cell | offset | holds |
|---|---|---|
| `_landin_firmware_trap_cause` | 0 | mcause: 2 is an illegal instruction, 5 a load access fault, 7 a store access fault |
| `_landin_firmware_trap_pc` | 4 | mepc, the instruction that trapped |
| `_landin_firmware_trap_value` | 8 | mtval: the faulting address, or the illegal instruction's encoding |
| `_landin_firmware_trap_sp` | 12 | the sp the trap interrupted |
| `_landin_firmware_trap_count` | 16 | traps that reached the entry since reset, written last |

Read them by symbol, `x/5wx &_landin_firmware_trap_cause` in GDB, or at
the address `riscv64-elf-nm` gives with a probe's own memory read, such as
`probe-rs read b32 ADDRESS 5`. A count of zero means no trap has reached
the entry; reset clears the cells, so read them before resetting. The entry
uses no stack and restores every register but mscratch, so a debugger
that can read registers sees the interrupted code's. Cortex-M keeps its
loop: its fault status registers are memory-mapped and its stacked frame
holds the faulting pc.

To stop a debugger at the entry, break at its address:
`hbreak *_landin_firmware_unhandled` in GDB. The compiler-owned routine
has unwind rules and no line information, so for the plain
`break _landin_firmware_unhandled`, or `hbreak` without the asterisk, GDB
guesses a prologue and places the breakpoint past it, beyond the entry,
and a session that waits for a trap never stops. Cortex-M's entry takes
the plain form.

### Reset, the linker script and boot images

Reset clears mstatus.MIE, writes mtvec, sets sp to
`_landin_firmware_stack_top`, copies `.data`, `.ramtext` and used
writable regions and clears `.bss` by the Cortex-M symbols, fences, sets
MIE and calls the entry.

The derived script is `elf32-littleriscv` with
`ENTRY(_landin_firmware_entry)`, `.landin_entry` and `.isr_vector` at their
addresses and the small data sections beside their own, names its
segments so that neither ELF header is loaded, and asserts the entry
word, the table and a sixteen-byte stack top. `rp2350-image-block`
places RISC-V's IMAGE_DEF, image type 0x1101, directly after the table
(D682), and the driver reads it from the EM_RISCV object. `esp-app-image`
is a boot kind of the RISC-V and Xtensa families and never an Arm core's:
the ESP32-C3 and ESP32-C5 descriptions select it for RV32, as the ESP32
and ESP32-S3 ones do for Xtensa (D681, which names only the RISC-V
cores). On RV32 its description's `compiler.esp_image(chip,
min_revision, max_revision, flash_offset)` gives the chip's facts (D683),
an entry-word stage runs before reset (D684), and after the link of a
boot layout, the default, the driver writes `OUT.bin`, the ROM's image of the executable's loaded
segments, and reads it back, `Landin.Driver.ESP_Image` (D685).
`platform/riscv` holds the critical section over mstatus.MIE, mie's lines,
`wfi` and the barriers, and `platform/riscv/hazard3` Xh3irq's meiea and
meifa (D687).

### Code generation

Its backend is the RV64 emitter at XLEN 32 (D671), not a second one. Every
value keeps its frame home, and an eight-byte value is a register pair only
while one operation reads or writes it: its low word in the register named
and its high word in x27 beside x5, or in the next argument register
beside an argument's, so moves, loads and stores need nothing new.
Arithmetic, comparison, shifts, range checks, conversions and packed
members of eight-byte carriers are selected for x10:x11 and x12:x13: a
product inline from M's `mul` and `mulhu`, a checked one proved inline, a
quotient or remainder through libgcc's `__divdi3` family behind the
language's guards. f32 and f64 are libgcc's soft float, called with the
`ilp32` convention, and a conversion to an integer is decoded in words, as
on Cortex-M (D672); a subtraction, a product and an `i64` or `u64` made an
f32 call the program's own routines, as at Cortex-M's `armv6-m`, whose
product's fast path is `mul` and `mulhu` (D5900). An eight-byte language argument takes two registers
(D673). Frames keep x8 as the CFA, the return address at CFA−4 and the
caller's frame at CFA−8; a routine saves only the callee-saved registers
its text names, each with one sp-relative store, and inside a profile's
1 MiB regions jumps and branches are the short forms (D678). Without A the
panic latch is a load and a store (D674), and a fibre switches in a 64-byte
frame of words (D675). Items take the sections their placements name, as
on Cortex-M (D676), and `--debug=lines` writes Cortex-M's line tables.
The C planner's `ilp32` mode places what GCC's does (D677).
