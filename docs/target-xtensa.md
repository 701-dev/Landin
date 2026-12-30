# Xtensa firmware

`--target=xtensa` builds firmware for Espressif's ESP32 and ESP32-S3: an
image with no operating system under it, which the core starts from
reset. This page says what works, runs a first program under Espressif's
QEMU, says how to package it for a board, and then gives the contracts the
compiler keeps, from [How the compiler builds an
image](#how-the-compiler-builds-an-image) on.

## What works

| `--level` | chip | core |
| --- | --- | --- |
| `xtensa-esp32`, the default | ESP32 | LX6 |
| `xtensa-esp32s3` | ESP32-S3 | LX7 |

Each level is one chip's configuration, and neither contains the other:
the classic ESP32 has instructions the S3 lacks, and the S3 has
instructions the ESP32 lacks. Build for the chip you run on.

- **The program** has no hosted `main` convention and no exit status.
  The examples here use an entry `start: () -> none`, named with
  `--firmware-entry`, and the compiler supplies the vectors and the
  startup that calls it. The entry is a defined, nongeneric routine of
  the entry module, not a C one, and need not be public: an ordinary
  `() -> none` or `() -> noreturn` routine or a naked `() -> none` one,
  declaring no failures, as [firmware images and
  reset](../spec-targets.md#firmware-images-and-reset) states in full.
- **The library:** `core`, `numeric` and `strings`, and `platform/xtensa`
  for interrupt masks, pending and enabled lines, cycle counting, waiting
  and barriers. The `hosted` modules need an operating system and are
  refused.
- **The memory map** is the device description's that the program
  imports, and the ESP32's and ESP32-S3's descriptions each admit only
  their own level. With none, the image has the level's reference map in
  the chip's internal SRAM: 32 KiB of instruction RAM and 16 KiB of data
  RAM. Images use internal SRAM only; the ESP32 and ESP32-S3
  descriptions' startup keeps the caches off and stalls the second
  core.
- **C** follows the windowed ILP32 convention at both levels: `layout(c)`
  records, fixed-arity C function types, `extern(c)` imports and `public
  extern(c)` definitions, and C archives linked with `linker.library`. A
  variadic C routine needs a fixed-arity C wrapper.
- **Interrupts:** handlers run with ordinary interrupts masked, and
  nested handlers are not claimed.
- **Debugging** defaults to `--debug=none`. Use `--debug=lines` for
  DWARF source rows. The Xtensa assembler does not accept call frame
  directives, so these rows provide no unwind table.
- **The link** needs Espressif's GCC for the chip: unless `--toolchain`
  names one, `xtensa-esp32-elf-gcc` at `xtensa-esp32` and
  `xtensa-esp32s3-elf-gcc` at `xtensa-esp32s3`, from Espressif's
  `xtensa-esp-elf` toolchain. Checking and `--emit=asm` need neither.

## Running a firmware image under QEMU

This program adds up the squares of 1 to 10 and writes the sum to the
serial port of an ESP32. It is [the Cortex-M
example](../examples.md#firmware-for-a-microcontroller) with the ESP32's
UART in place of the micro:bit's; an ESP32-S3's UART is not at the same
place, so the listing is the ESP32's alone:

```landin
--  Firmware for an ESP32: add up the squares of 1 to 10 and write the
--  sum as a line to the serial port of Espressif's QEMU `esp32` machine.
--  There is no `main` and no host; the build names `start` as the entry.
import core/text

--  The ESP32's first UART and the two registers of it the program uses,
--  as offsets from its address.
uart: usize = 0x3ff4_0000
transmit_data: usize = 0x00
status: usize = 0x1c

--- Write `value` to the UART's register at `offset`.
put: (offset: usize, value: u32) -> none =
    port: ptr mut u32 = ptr(uart + offset)
    compiler.register_write(port, value, compiler.normal_write,
                            compiler.write_zero, 0xffff_ffff)
end put

--- Wait until the UART's 128-byte queue has room, then send one byte.
send: (byte: u8) -> none =
    state: ptr u32 = ptr(uart + status)
    loop do
        queued: u32 = compiler.register_read(state, compiler.normal_read)
        break when (queued >> 16) & 0xff < 127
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
    sum: u32 = sum_of_squares(10)
    mut room: [48]u8 = zeroed
    mut line := text.over(room)
    text.format(line, "sum of squares: {}\n", [any(addr sum)]) else none
    for byte in room[0..<text.length(line)] do
        send(byte)
    end for
end start
```

The `esp32` machine is in Espressif's QEMU, not in QEMU's own releases,
whose `qemu-system-xtensa` lacks it. Espressif publishes builds of it,
and Nix users can take `github:701-dev/nix-packages#qemu-espressif-static`,
the build the project's tests use:

```sh
refine compile --target=xtensa --firmware-entry=start main.ldn -o firmware.elf
qemu-system-xtensa -M esp32 -display none -monitor none -serial stdio -kernel firmware.elf
```

The emulator prints two warnings of its own and the program's line:

```text
Not initializing SPI Flash
Warning: both -bios and -kernel arguments specified. Only loading the the -kernel file.
sum of squares: 385
```

The two warnings are QEMU's: `-kernel` loads the ELF in place of a flash
image and the ROM. The emulator runs until you stop it, with Ctrl-C.

## Packaging it for a board

The example writes to the UART QEMU's `esp32` machine gives at
`0x3ff4_0000`. Before a board can print anything, check that address
against the chip's manual and add the code that sets up its pins and
clock; nothing here does that for you, and the project's own board runs
check builds and recorded programs, not this example.

A board needs its chip's map and boot format, so the program imports the
board's description. The descriptions are in the source repository's
`devices/` directory, not in a release archive; name that directory with
`--root`. For an ESP32, with `board.ldn` holding only `import
descriptions/esp32`:

```sh
refine compile --root=PATH/TO/devices --target=xtensa --level=xtensa-esp32 --firmware-entry=start --emit=exe main.ldn board.ldn -o firmware
```

Beside the ELF `firmware`, `refine` writes `firmware.bin`, the image the
chip's ROM boots, which goes to the description's flash offset: 0x1000
on the ESP32 and 0x0 on the ESP32-S3, with
[esptool](https://docs.espressif.com/projects/esptool/)'s `write-flash
OFFSET firmware.bin`. An ESP32-S3 imports `descriptions/esp32s3` and
builds at `--level=xtensa-esp32s3`. [Loading an image onto your own
board](targets.md#loading-an-image-onto-your-own-board) gives the route
for every chip.

## How the compiler builds an image

The sections from here on are the contracts the compiler keeps, for work
on the compiler and for firmware that links C or handles interrupts.
`D1627` names a decision, recorded under `docs/decisions/`; `refine
explain --full D1627` prints it.

### The target

`--target=xtensa` selects the little-endian ELF32 windowed ABI, with
`--level=xtensa-esp32` as default and `--level=xtensa-esp32s3` selecting
its independent chip configuration. Both share ILP32 layout: four-byte
pointers, eight-byte alignment for 64-bit scalars and a sixteen-byte
stack. `compiler.c_xtensa_windowed_ilp32` identifies this ABI.
Both levels enable `layout(c)`, fixed-arity C function types,
`extern(c)` imports and `public extern(c)` definitions (D6321).
Floating values travel in integer carriers. Pinned runtime helpers may
use the configured FPU.

### Code generation

The backend works in two layers. `Landin.Backend.Xtensa`, which began as a
copy of the RISC-V emitter, still lowers verified IR to RISC-V-form logical
instructions, `addi`, `lw`, `beq`, `call`, over words: the logical words
x0-x31 its selection names and, in a routine without an `assembler.block`,
a word `vN` for each scalar value and each slot no address reaches, a
64-bit one a pair of them. `Landin.Backend.Xtensa_Machine` selects the
Xtensa instructions they stand for and places the words (D1627).

Such a routine's body is buffered whole. The machine layer computes each
word's liveness over the routine's own text, joins the definitions that
reach a common use into webs, folds a word that only ever holds a number
into the `mul`, `add`, `divu` or `remu` that reads it where a shift, an
`addi` or a mask does its work and decides a zero test of it, drops an
operation whose results nothing reads, makes a set on a comparison that
only the zero test after it reads that test's branch, and places the webs
in order of their first use. A
web live across a call takes a2-a6, which CALL8 preserves; another may
also take a10-a15, preferring the argument or result register a call or
the routine's entry and exit wants it in, or the register of the word it
is copied from. a7 is the base of the frame, and a8 and a9 are selection's
transients. A web that finds no register stays in its home in the frame,
the value's or slot's own, or a logical word's in the 80-byte bank, and is
loaded into a8 or a9 where it is read; the scratch words x5-x7, x9 and
x18 have no home and always take a register, another web giving up its
own if it must. A Landin call moves its argument words into
a10-a15 for CALL8 or CALLX8 and its results from a10-a13 and a14, the
failure word x31. Its entry moves the incoming a2-a6 into x10-x14 and the
exit x10-x13 and x31 into a2-a6. A comparison only the branch after it
reads is that branch (D1628), and a conditional branch is the native one,
which the assembler relaxes to an inverse branch around a `j` when its
target is beyond reach. A routine too long for `j` to reach every target
jumps with `movi` and `jx` through a8. The build report's `register_count`
is the registers a routine's placement used.

A routine with an `assembler.block`, whose text the analysis cannot
follow, or too long for it, more than 150,000 lines, is selected word by
word as the first form of this layer was: each
word in its home at a7 + 4×N, an operation loading its operands into the
transient a8-a13, computing, and storing its result back; x0 reads as zero,
sp is a1, and x8, the CFA, is a7 plus the frame size. Without a block the
scratch words x5-x7, x9 and x18 are then in a2-a6; with one the routine
keeps all 32 words, 128 bytes, and a 64-byte snapshot of the physical
registers. A word with no home, or a logical operation the selector does
not know, is a compiler defect.

### Windows, startup and interrupts

Routines use ENTRY and RETW, with compiler-owned window overflow and
underflow vectors for CALL4, CALL8 and CALL12 helpers. Each firmware profile has an aligned 1 KiB architectural vector block,
followed immediately by its image entry. Startup initializes register
windows, the FPU controls, stack, VECBASE and static storage before calling
the entry. Ordinary interrupt handlers save all 64 physical address
registers, the floating bank and control state. They run with ordinary
interrupts masked; nested handlers are not claimed. CPU line zero is an
explicit vector placement, distinct from an unplaced routine. CPU line
14 is reserved for NMI.

`platform/xtensa` supplies explicit interrupt masks, pending/enabled lines,
cycle counting, waiting and barriers. A program imports a device
description, or receives the selected level's constrained reference map.
The ESP32 and ESP32-S3 descriptions admit only their own exact level.
Their images use internal executable SRAM and byte-accessible data SRAM,
with caches disabled, CPU1 hardware-stalled and no external-memory claim.
RAM development entry and ROM boot validation are separate workflows.

### The C boundary

`abi/xtensa-c-peer` checks the C boundary with the pinned vendor compilers on
both Espressif QEMU configurations. Its archive links via `linker.library`
and exchanges scalars, by-value records and callbacks with Landin. C
arguments use a2-a7 at entry and a10-a15 at the CALL8 site. An argument
that needs more registers than remain goes as a whole to the stack,
followed by all later arguments. A result of up to sixteen bytes uses
a2-a5 at exit. Larger results use a caller-provided pointer in the first
argument register. See [the C transport in the target specification](../spec-targets.md#the-selected-c-abis).
Variadic calls need fixed-arity C wrappers. The vendor compilers refuse
C `unsigned __int128`.

### Tools and evidence

The tool adapter selects `xtensa-esp32-elf-gcc` or
`xtensa-esp32s3-elf-gcc` from the pinned Espressif archive and uses
`-mabi=windowed`. Their matching assemblers use `--abi-windowed`,
`--auto-litpools` and `--longcalls`, with the chip's configuration plugin.
`compiler.feature.salt` selects source branches at the S3 level; its
assembler admits SALT/SALTU. Ordinary generated comparisons currently use
the common branch instructions at both levels. The configured instruction
sets are not a superset relation:
classic ESP32 has DFP accelerator instructions absent from S3.

The [Xtensa emulator recipe](../environments/xtensa/README.md) explains
configured-core controls and the sole freestanding corpus inventory;
[board tools](../environments/boards/README.md) explain checked transport,
RAM runs and separate boot checks. An S3 run of an LX6-level build requires
compatibility evidence for that image and its helpers.
[Loading an image onto your own board](targets.md#loading-an-image-onto-your-own-board)
says what an ESP32 or ESP32-S3 of your own is given.
