# Cortex-M firmware

`--target=cortex-m0` builds firmware for Arm's Cortex-M cores: an image
with no operating system under it, which the core starts from reset. It
is one target for the whole family, Cortex-M0 to Cortex-M33, and
`--level` chooses the architecture. This page says what works, runs a
first program under QEMU, says how to package it for a board, and then
gives the contracts the compiler keeps, from [How the compiler builds an
image](#how-the-compiler-builds-an-image) on.

## What works

| `--level` | cores built at this level |
| --- | --- |
| `armv6-m`, the default | Cortex-M0, Cortex-M0+ |
| `armv7-m` | Cortex-M3 |
| `armv7e-m` | Cortex-M4, Cortex-M7 |
| `armv8-m.main` | Cortex-M33 |

Each core is listed at its own level. For the M3, `refine` also accepts
`armv6-m`; for the M4, M7 and M33, it also accepts `armv6-m` and
`armv7-m`. Neither `armv7e-m` nor `armv8-m.main` includes the other.
[CPU feature levels](targets.md#cpu-feature-levels) says what each level
lets the compiler use; layout and calling conventions are the same at
every level.

- **The program** has no hosted `main` convention and no exit status.
  The examples here use an entry `start: () -> none`, named on the
  command line with `--firmware-entry`, and the compiler supplies the
  vector table and the reset code that calls it. The entry is a defined,
  nongeneric routine of the entry module, not a C one, and need not be
  public: an ordinary `() -> none` or `() -> noreturn` routine or a naked
  `() -> none` one, declaring no failures, as [firmware images and
  reset](../spec-targets.md#firmware-images-and-reset) states in full.
- **The library:** `core`, `numeric` and `strings`, and
  `platform/cortex_m` for the core's own registers. The `hosted` modules
  need an operating system and are refused.
- **The memory map** is the device description's that the program
  imports. With none, the image has the reference profile: 32 KiB of
  flash and 16 KiB of RAM, the top 4 KiB of it for the stack. The
  repository's `devices/descriptions` describes the RP2040, the RP2350 and
  the STM32H753.
- **A float unit** is a fact of the description: the STM32H753's
  Cortex-M7 builds hard-float at `armv7e-m`.
- **C** follows AAPCS32 at every level: `layout(c)` records, C function
  types, `extern(c)` imports and `public extern(c)` definitions, and C
  archives linked with `linker.library`. A variadic C call is refused.
- **Debugging:** `--debug=lines` gives a debugger line tables, functions
  and module bindings; `--debug=none` is the default and `--debug=full`
  is refused.
- **The link** needs Arm's GCC: unless `--toolchain` names one, `refine`
  tries `arm-eabi-gcc`, then `arm-none-eabi-gcc`. Checking and
  `--emit=asm` need no GCC.

## Running a firmware image under QEMU

The first program is [Firmware for a
microcontroller](../examples.md#firmware-for-a-microcontroller) in the
examples. It adds up the squares of 1 to 10 and writes the sum to the
serial port of QEMU's `microbit` machine. Save it as `main.ldn`.

`refine` ships no emulator, and none is needed to build. A Cortex-M0
image built without a device description has the reference profile's map,
32 KiB of flash at zero and 16 KiB of RAM at `0x2000_0000`, and that map
fits QEMU's `microbit` machine, a BBC micro:bit with an nRF51 Cortex-M0.
`qemu-system-arm` comes with a distribution's QEMU: Debian's and
Ubuntu's `qemu-system-arm` package, Fedora's `qemu-system-arm`, Homebrew's
and Nix's `qemu`.

```sh
refine compile --target=cortex-m0 --firmware-entry=start main.ldn -o firmware.elf
qemu-system-arm -M microbit -display none -monitor none -serial stdio -kernel firmware.elf
```

The emulator prints the example's line and then keeps running:

```text
sum of squares: 385
```

`-kernel` loads the ELF image where its headers say, and the core starts
from the vector table at zero, as after a power-on. `-serial stdio` sends
the machine's UART to the terminal, which is how
[the firmware example](../examples.md#firmware-for-a-microcontroller)
prints. The emulator runs until you stop it, with Ctrl-C: firmware has
nowhere to exit to, and an entry that returns stops in the compiler's
`_landin_firmware_returned` loop. With no panic handler selected, as
here, that loop is an undefined instruction with a branch back to it: the
core takes a fault, and the default fault path masks interrupts and waits
at `_landin_firmware_unhandled`. A program that selects a panic handler
returns to that handler instead.

A program that writes nothing is read with a debugger. Add `-S -gdb
tcp::1234` to the QEMU command, which waits for one, and connect a GDB
that knows Arm, `gdb-multiarch` or `arm-none-eabi-gdb`, from another
terminal:

```sh
gdb-multiarch firmware.elf -ex 'target remote :1234' -ex 'break _landin_firmware_returned' -ex continue
```

At the stop, `print NAME` reads a module binding that has storage in
the image. With `--debug=lines` GDB knows its source type (D1291).
Without debugging information the image carries symbols alone, so
supply the type with a cast, for example `print (unsigned) NAME` for
a `u32`.
`break _landin_firmware_unhandled` instead catches a trap or an unhandled
interrupt. The gate runs its own pinned QEMU the same way; its lanes are
[the emulator evidence](../environments/cortex-m/README.md).

The example's `uart`
is an immutable constant the compiler folds into its uses, and GDB prints
a wrong number for it; a binding the program writes, such as a `mut
total: u32` that `start` sets to the sum, prints `385`. [Cortex source
debugging](#cortex-source-debugging) gives the whole debugging contract.

## Packaging it for a board

The example writes to the micro:bit's UART at `0x4000_2000`, an address
QEMU's machine has and a real board's chip generally does not. Before a
board can print anything, change `uart` and the register offsets to that
chip's UART and add the code that sets up its pins and clock; nothing
here does that for you, and the project's own board runs check builds
and recorded programs, not this example.

A board needs its chip's map and boot format, so the program imports the
board's description. The descriptions are in the source repository's
`devices/` directory, not in a release archive; name that directory with
`--root`. For a Raspberry Pi Pico, whose RP2040 boots through a second
stage the description supplies:

```sh
refine compile --root=PATH/TO/devices --target=cortex-m0 --firmware-entry=start --emit=exe main.ldn board.ldn -o firmware.elf
```

where `board.ldn` holds only `import descriptions/rp2040`, as [Cortex-M
firmware images](#cortex-m-firmware-images) explains. Load the ELF with
[probe-rs](https://probe.rs/docs/tools/probe-rs/)'s `download` through a
debug probe, or with [picotool's
`load`](https://github.com/raspberrypi/picotool#load) on a Pico.
[Loading an image onto your own
board](targets.md#loading-an-image-onto-your-own-board) gives the route
for every chip.

## How the compiler builds an image

The sections from here on are the contracts the compiler keeps, for work
on the compiler and for firmware that links C or its own linker script.
`D542` names a decision, recorded under `docs/decisions/`, and `[1640]` a
numbered paragraph of `tour.md` or `spec.md`; `refine explain --full
D542` and `refine explain --full '[1640]'` print them.

### Cortex-M environment boundary

The [execution profile](../environments/cortex-m/README.md) pins QEMU's
Cortex-M0 micro:bit CPU lane and a synthetic peripheral lane on the same QEMU. C/assembly
probes establish the environment. Layout and ABI planning follow below, then
compiler-generated execution and compiler-owned firmware startup and linking.

### Cortex-M layout and ABI planning

`--target=cortex-m0` is the whole Cortex-M family, M0 through M33, and
`--level` chooses the architecture: `armv6-m` for M0 and M0+, `armv7-m` for
M3, `armv7e-m` for M4 and M7, `armv8-m.main` for M33. The name is the
target's spelling only; this page says Cortex-M for the family and the
backend.

`Targets.Cortex_M` (`cortex-m0`) defaults to ARMv6-M Thumb,
little endian and base AAPCS32 soft-float identity. A device description
with a float unit, a Cortex-M7's `compiler.float_unit("fpv5-d16")`, makes the
build hard-float at `armv7e-m` with AAPCS32's VFP variant (D615, D616),
below. `refine compile --target=cortex-m0 --emit=asm`
emits ARMv6-M assembly at the default `armv6-m` level;
selecting `armv7-m`, `armv7e-m` or `armv8-m.main` permits instructions from that higher level
while retaining the same layout and ABI. The toolchain identity is
`arm-eabi`, the locked nix-packages compiler's; with no `--toolchain`, a
link tries `arm-eabi-gcc` and then `arm-none-eabi-gcc`, the name the
distributions and Arm's own releases give the same GCC (D532). Executable
requests require the explicit
`--firmware-entry=NAME` source identity (D229); missing or invalid entries report
L0502. Its C ABI is AAPCS32, `compiler.c_aapcs32`, at every level
(D920): C signatures and `layout(c)` records are enabled, in the base PCS
or, with a float unit, the VFP variant, and `platform/c` gives its ILP32
aliases (D921). Variadic C calls and standalone object output remain
disabled; a variadic C signature's refusal names the fixed-arity C
function to import instead (D922). The explicit `lines` source-debug
contract is [Cortex source debugging](#cortex-source-debugging). The independent external startup/linker
harness remains distinct from the compiler-owned firmware path.

D231's infallible `noreturn` is shared across target descriptions. Its signature
identity survives ordinary function values, generics and erased evidence. An
ordinary Cortex firmware entry may use it; interrupt/naked signatures remain
`()->none`. A violated nonreturning-call promise traps after the call on every
backend. C signatures support it within their existing ABI, Cortex-M's
AAPCS32 among them.

The existing scalar and recursive shape machinery supplies all byte placement;
there is no separate Cortex layout algorithm in checking or neutral IR.

| represented value | Cortex-M0 storage and alignment |
|---|---|
| enabled integer and float scalars | 1/2/4/8 bytes with equal natural alignment; bool occupies one byte |
| `usize`, `isize`, references, optional atom/pointer, function address | four bytes, aligned four; semantic identities remain distinct |
| slice, utf8/utf16 view, `any` | two four-byte cells, aligned four; slice base then length, any data then table |
| cstring | one four-byte pointer |
| natural structs, fixed arrays and instantiated generic records | shared source-order placement, element stride and final padding, bounded by target `usize` |
| variants | smallest enabled tag carrier, followed by maximally aligned/padded case storage; the golden example is 12 bytes, payload at four |
| ordinary atoms and declared-error codes | four-byte unsigned carriers; dense nonzero identities, zero reserved for successful call outcome |
| direct and flattened erased evidence tables | size/alignment at 0/4, functions at 8, 12, …; extent `(N+2)*4`, alignment four |

Distinct wrappers retain their base representation. Caller coordinates retain
D192's three `u32` fields (12 bytes), rather than turning into pointer-sized
integers. The 32-bit maximum object extent is 4294967295 bytes; it is a layout
arithmetic limit, not an available-RAM promise. The selected probe image still
has 32 KiB flash, 16 KiB RAM and a 4 KiB stack reservation. D228 packed images use the same target facts;
over-aligned source types and deferred scalar widths remain unavailable.

`Backend.Arm32_ABI` derives placement from neutral signature parts, including
entry signatures and direct/indirect call operands. It selects the convention
explicitly; a four-byte pointer never implies compatibility. The external C
planner follows [AAPCS32 2025Q4](https://github.com/ARM-software/abi-aa/blob/2025Q4/aapcs32/aapcs32.rst):
r0–r3 precede the stack, double-word arguments start at even registers or
8-byte stack addresses, and a composite may split at the register/stack
boundary. Narrow integers extend to 32 bits. Stack argument extents round to
four bytes; the total outgoing area rounds to eight. Soft-float values use
core bit carriers, including float-only records, and without a float unit
there is no VFP register bank. With one (D616) an f32 or f64, or a
composite of one to four of one of them, takes the lowest free run of
s0-s15, a double an even-aligned pair, so a single back-fills; once one goes
to the stack no VFP register is taken again; results are s0/d0, s0-s3/d0-d3
for an aggregate whatever its size; a variadic call keeps the base PCS
throughout; s16-s31 are call-preserved; and every other argument keeps the
base placement. `compiler/tests/cortex-m.contract`'s `vfp.` rows are the
planner's, measured against GCC at `-mfloat-abi=hard -mfpu=fpv5-d16` on
QEMU's `mps2-an500` by `environments/cortex-m/abi.py`. Every C signature of
a program uses the variant its description's unit selects, and only a
variadic call keeps the base PCS.
C composite results through four bytes use r0; larger results use a hidden
address in r0, consuming that argument position. The IR still names a
record result's destination as the first operand of a call and the first
parameter of a definition; the backend passes it only when the plan's
result is indirect, and otherwise stores r0, or the VFP members, through it.
A C record argument is copied by value from the address its IR operand
carries: its words into the core registers and the outgoing area, a split
record's suffix after its registers, or its members into their VFP
registers, by words only where its alignment admits word access and never
past its extent. A C definition copies such a parameter back into its slot
from the same places, and extends a narrow integer result as AAPCS32's
callee must. Scalar 64-bit results use
r0/r1. Variadic tails use this same base PCS after default promotions, with
unpromoted tails refused by the planner. Empty/non-C/variant records and
Landin errors or multiple results are outside the C boundary.

The internal Landin convention uses the same scalar/word placement but passes
aggregate, array, slice and any values by address, with the required callee
value copy. `inout` instead carries the original place address. Aggregate and
multiple results always use caller-owned storage, even below five bytes.
Its address comes first; the existing signature's generic evidence pointers
follow in D144 order, then written parameters. With a float unit an `f32`
or `f64` parameter or result takes the VFP bank as the C convention places
it. Static type/fixed parameters
consume no runtime position. Erased dispatch inserts its data pointer in the
provider's self position, without a hidden table argument. Declared failure
uses r12: zero on success, otherwise the nonzero atom code. Successful scalar
results remain in r0/r1, and failed calls promise no successful result. C
calls do not preserve this internal error carrier. Linker call veneers may
clobber r12 on entry; it is only an outcome after the called routine returns.

Call-bearing and other framed Landin routines keep r11 pointing to an
eight-byte record: previous r11 then incoming lr. Publish the frame pointer
only after constructing that record. Eligible leaves use SP-relative homes,
leave r11 and LR untouched, and save only the low registers their body uses.
Preserve r4–r11 and sp, reserve r9 from allocation, treat r0–r3/r12/lr and condition
flags as call-clobbered, maintain sp modulo four at all times and modulo eight
at calls, and allocate no red zone below sp. The backend implements this record
and checks framed construction through instruction stepping, including nested
calls. Eligible leaves have separate SP-based unwind evidence, including selection
of the interrupted hardware context. Ordinary unwinding still stops at
interrupt entry. The earlier
handwritten witness remains independent evidence. GCC's C routines may use r7 as a local frame base; no continuous mixed-C
r11 chain or foreign-exception unwinding is promised. Code addresses retain
the Thumb low bit for tables and indirect calls; data pointers gain no such bit.
[Arm ELF32](https://github.com/ARM-software/abi-aa/blob/2025Q4/aaelf32/aaelf32.rst),
[GNU Arm directives](https://sourceware.org/binutils/docs/as/ARM-Directives.html)
and [GCC Arm options](https://gcc.gnu.org/onlinedocs/gcc-14.2.0/gcc/ARM-Options.html)
are checked against the pinned tools. Their unsigned plain C char and ILP32
model are measured, not inherited from the hosted `platform/c` aliases.

The [probe guide](../environments/cortex-m/README.md#layout-and-abi-evidence)
distinguishes Ada planner/IR tests, GCC layout measurements and executed
C/assembly witnesses. No language semantic decision, instruction selection,
Landin startup or source debugger is supplied by these plans.

### Cortex-M assembly implementation

`Backend.Cortex_M` consumes verified IR and `Backend.Arm32_ABI` entry/call plans.
It does not change ordinary or C layout. Without optimization every
source slot and scalar value has a home; verified block-local scalar
temporaries reuse homes of at least a word, a narrower value written
zero-extended, only after their last operand read (D1563). At `size` and
`speed` slots and values are held in r4-r7, r3 or r1 where the routine's
first emission, with every value in a home, writes none of them over their
intervals, and the second emission is checked against that plan (D1567).
Heap-owned work arrays keep allocation scratch off the Ada host stack. r0-r7
are selector scratch, with r4-r7 saved in framed routines and only used low
registers saved in leaves, r8/r10 untouched, r9 reserved, and r11 the frame
pointer in framed routines. Their prologue saves r4-r7, constructs the
eight-byte previous-r11/lr record, publishes r11, then reserves aligned homes
and incoming-register staging. Eligible leaves use SP-relative homes and
preserve LR and r11 in registers. Epilogues restore only their own saved
registers. Incoming stack arguments begin above the actual save area. A
call loads scalar register arguments from where their values are and
reserves the planner's aligned area for its stack arguments alone; one
passing a C record in core registers stages them at sp first (D1565).
Code labels are assembler-local `.L` labels, outside the symbol table
(D1569).

| Selection | Implemented choice and boundary |
|---|---|
| Instructions and constants | ARMv6-M low-register forms are the baseline at every level; high-register MOV/BX where admitted. Higher levels add only what [the levels table](targets.md#cpu-feature-levels) lists, MOVW, MOVT, MOV.W's modified immediate and ITE for a kept comparison (D1564, D1568), and a float unit its VFP operations (below). At ARMv6-M small constants use MOVS and shifts and other constants aligned adjacent literal islands skipped in execution. No other Thumb-2 arithmetic, bitfield or exclusive-access instructions. |
| Addresses and branches | A home sp's own offset form reaches is addressed from sp, Thumb-1's word form to 1020 bytes and Thumb-2's to 4095; any other frame offset materializes into a low register (D1563). A comparison only its branch reads sets that branch's flags, and an edge to the next block falls through (D1566). At ARMv6-M a conditional transfer B cannot reach inverts its condition over an absolute Thumb jump, or is a BL when it goes to a trap (D1571); at the Thumb-2 levels it is one B whose width the assembler chooses (D1564). Direct BL relocations permit GNU veneers; indirect calls use BLX. ELF function identity carries the Thumb bit, ordinary data identity does not. |
| Frames and limits | Shared target-byte placement, no red zone. Preflight reserves selector and outgoing-call overhead inside the 32-bit address budget and reports L0504. The external test map's 32 KiB flash/16 KiB RAM/4 KiB stack limits are separate from that arithmetic bound. |
| Integer operations | Enabled 8/16/32/64-bit values, explicit narrow extension and pair operations, width-bounded shifts, signed/unsigned comparisons, checked overflow, division-zero and signed minimum/-1 handling. D187 removes only its specified checks. |
| Conversion and floating operations | Software IEEE arithmetic/comparison and integer-to-float/float-width helpers. Float-to-integer selection decodes the IEEE carrier and checks range before constructing the integer; bool accepts only its specified domain. Finite narrowing overflow traps. With a float unit (D617): VADD, VSUB, VMUL, VDIV and VNEG; VCMP or VCMPE, VMRS and a branch false when unordered; VCVT between the widths and from or to integers of at most 32 bits, a float-to-integer conversion widening to f64 and checking its open range first; operands moved by VLDR and VSTR through r6; no float helper. 64-bit integer conversions keep the base-PCS runtime conversion or the carrier decoding. |
| Calls and values | Direct/indirect entries, value copies, inout places, caller-owned aggregate/multiple results, generic evidence and erased self/table dispatch. Capture r12 immediately after a Landin call; foreign helpers and veneers may clobber it. Every successful Landin return writes zero privately. |
| Images and checks | Raw packed copies retain every bit. Extraction validates named encodings even when discarded or unchecked; insertion fit, indices and reserved policies retain their guards. Ordinary atoms still exclude zero. |
| Memory and traps | One aligned LDRB/LDRH/LDR or STRB/STRH/STR per admitted transaction. An atomic takes DMB SY only where its ordering needs one (D499), and at `armv8-m.main` none, its acquire or release being LDA or STL in the access's width (D606); compiler barriers emit no hardware operation, device/thread barriers use DMB SY, completion uses DSB SY. Checked failure uses UDF #1. No interrupt masking or helper atomics. |
| Stack switching | D450's prepare is inline: it aligns the slice's top down to eight and lays a 48-byte frame whose CONTROL word selects PSP and whose limit word is the slice's base plus D472's 384-byte margin, and traps `stack_exhausted` when the slice cannot hold both. A switch checks nothing: it calls one per-program routine that pushes r4-r7 and the return address, a scratch word and the current limit cell, then CONTROL with r8-r11 above it, stores SP, writes the resumed pointer into MSP or PSP as that frame's CONTROL word says, writes CONTROL with an ISB, pops, and installs the resumed frame's limit in the cell; its CFI is exact at every instruction. In a program that prepares a stack each routine checks its frame against the cell in its prologue, eight instructions with a far branch to the trap, and an interrupt handler keeps the interrupted limit below its frame record and runs with zero in the cell (D471). A prepared stack's first return is a start routine whose CFI leaves the return address undefined. D460 records the layout, D461 the exception frame each fibre's backing holds, D472 the limit. With a float unit the frame is 120 bytes, d8-d15 and FPSCR between the limit and r8-r11, and the margin 528 (D620). |

The instruction envelope follows the official
[ARMv6-M Architecture Reference Manual](https://documentation-service.arm.com/static/5f8ff05ef86e16515cdbf826),
with executable legal/illegal encoding controls under the pinned assembler.
Per-routine ELF input sections let the external test linker place and
garbage-collect routines. The compiler-owned Cortex firmware path also accepts
`link(section: ...)` for explicit placement and `link(keep)` to retain the
containing input section under the fixed flash/RAM map described below.
The flash-to-SRAM control forces a real call veneer while preserving the
selected core and physical RAM map.

The emitter performs no body sharing. Shared optimization and specialization
still transform verified IR before selection, preserving atom domains, stored
array/struct shapes, memory effects and private call-status validation. Hosted
body-sharing repairs remain unchanged. Code size is a retained physical-image
constraint, not a competitive-optimization claim.

An ordinary `assembler.block` loads each input straight into its register,
addressing its home through that same register, extends a signed byte or
halfword to the whole register, and emits the text one instruction a line.
Each output is then stored through a low register no output still waiting
holds; a block whose outputs hold all of r0-r7 moves its first aside into r12,
which no block may name and every block may overwrite, and stores it last. A
branch then skips the literal pool the text may have used. With a float unit, d0-d15 are float operand
registers and `float` chooses from d0-d7: a float input is loaded first by
`vldr` through r6, before any integer input holds it, and a float output is
stored by `vstr` through a free low register, as `s(2n)` for an `f32` and
`d(n)` for an `f64`; a routine with a block already keeps d8-d15 (D617), so a
declared one needs no save of its own (D630). The existing low-register/flag clobbers and full
opaque effects remain; no high-register, frame or naked-body restriction is
relaxed. `platform/cortex_m` uses MRS PRIMASK/CPSID I, MSR PRIMASK/ISB SY and DSB
SY/WFI through `general` operands. CPU functions retain ordinary framed Landin calls in both thread and
handler mode. Its explicit barriers preserve D227, including the difference
between a compiler boundary and device completion. The freestanding consumers
retain map/module/helper closure evidence under the same fixed image profile.

#### Runtime helper boundary

The external test link selects the pinned GCC 16.1.0
`thumb/v6-m/nofp/libgcc.a` (SHA-256
`df72e583b667e1a7df6f366078f930ac0f0dd80b2d7950667f30f2aef776c16e`).
Helpers use the Arm base runtime ABI, not Landin's r12 failure outcome.
The [Arm runtime ABI](https://github.com/ARM-software/abi-aa/blob/2025Q4/rtabi32/rtabi32.rst)
and [GCC runtime description](https://gcc.gnu.org/onlinedocs/gccint/Libgcc.html)
are checked against actual linked code and execution.

| Helper family | Purpose and transport |
|---|---|
| `__aeabi_lmul` | low 64-bit product, two core-register pairs; checked selection first proves the product fits; not requested at a Thumb-2 level, which multiplies in hardware (D605) |
| `__aeabi_idivmod`, `__aeabi_uidivmod` | 32-bit quotient in r0 and remainder in r1; not requested at a Thumb-2 level, which divides in hardware (D255) |
| `__aeabi_ldivmod`, `__aeabi_uldivmod` | 64-bit quotient in r0/r1 and remainder in r2/r3; also bounds checked multiplication |
| `__aeabi_fadd/fsub/fmul/fdiv`, `__aeabi_dadd/dsub/dmul/ddiv` | soft IEEE f32/f64 arithmetic in core bit carriers; at `armv6-m` a subtraction calls the program's own `landin.fsub` or `landin.dsub`, which flips the right operand's sign and calls the addition, and a product `landin.fmul` or `landin.dmul`, which rounds the product of two normal operands when it is normal and calls the helper for every other pair (D5900) |
| `__aeabi_fcmp*`, `__aeabi_dcmp*` | ordered/equality predicates; inequality inverts equality |
| `__aeabi_i2f/ui2f/l2f/ul2f`, corresponding `*2d` | signed/unsigned integer-to-float rounding; at `armv6-m` an `i64` or `u64` becomes an f32 in the program's own `landin.l2f` or `landin.ul2f`, rounded once with no f64 between (D5900) |
| `__aeabi_f2d`, `__aeabi_d2f` | float-width conversion with Landin's retained finite-overflow guard |

The linked archive is an external pinned compiler runtime dependency. Source
provenance includes GCC's [Arm integer routines](https://github.com/gcc-mirror/gcc/blob/releases/gcc-14.2.0/libgcc/config/arm/lib1funcs.S)
and [soft-float routines](https://github.com/gcc-mirror/gcc/blob/releases/gcc-14.2.0/libgcc/config/arm/ieee754-sf.S);
their headers carry GPLv3 with GCC Runtime Library Exception 3.1. Every image
retains requested helper names, archive path/hash, ELF/map/disassembly and an
empty undefined-symbol inventory. This links no libc, allocator, scheduler or
atomic emulation. Division guards prevent entering the archive's divide-zero
fallback; dependency members remain visible in the map. The firmware linker explicitly selects the pinned thumb/v6-m/nofp archive
with `-lgcc`. Runtime and CPU-library packaging belong to the freestanding
`core` slice.

At `armv7-m` (D255) the emitter names `.arch armv7-m` instead of `.cpu
cortex-m0`, a 32-bit quotient is SDIV or UDIV and its remainder MLS after it,
after the same zero-divisor and minimum-over-minus-one guards, and the link
selects the pinned `thumb/v7-m/nofp/libgcc.a` with `-march=armv7-m`. A
product of 32 bits or fewer is SMULL or UMULL into r1:r0, a checked one
compared with its high word as the helper's result was, and a 64-bit one
UMULL of the low halves with MUL and MLA adding the cross products to its
high word (D605). `armv7e-m` and `armv8-m.main` select the same, with their
own `.arch`, `-march=` and multilib, `thumb/v8-m.main/nofp` for the latter,
and `armv8-m.main` takes LDA and STL for an acquiring load and a releasing
store (D606). Every other selection above, the r0-r7 selector and the
64-bit divide helpers, is unchanged. With a float unit the assembly also says `.fpu fpv5-d16` and
declares `Tag_ABI_FP_number_model` IEEE 754 and `Tag_ABI_VFP_args` VFP
registers, the tools are told `-mfloat-abi=hard -mfpu=fpv5-d16`, and GCC
selects `thumb/v7e-m+dp/hard/libgcc.a` from them; the linker then refuses a
soft-float object that declares a number model, and a libgcc helper object,
which declares none, leaves the image's attribute standing (D617). Without
a unit the assembly declares the same number model and `Tag_ABI_VFP_args`
0, the base variant, as GCC's soft-float objects do, so it and a
hard-float object refuse each other in either link order (D780). Only the
64-bit integer conversions and divisions still call libgcc there. A framed
routine holding an assembly block keeps the run of d8-d15 its blocks
declare in its frame with VSTM and VLDM, between its homes and its staging,
where D471's check covers them (D1570). Inline assembly keeps the ordinary block's straight-line and
register restrictions, but the ARMv6-M instruction allowlist applies only
at `armv6-m`; at higher levels the assembler checks instructions against
the selected `.arch`.

The [execution guide](../environments/cortex-m/README.md#compiler-generated-execution)
separates generated code, independent controls, target refusals and physical
limits. Compiler-owned startup is D229; the bounded Landin source-debugging
contract is [Cortex source debugging](#cortex-source-debugging).

### Cortex-M firmware images

`--target=cortex-m0 --firmware-entry=NAME --emit=exe` selects the entry-module
source definition; its exported symbol may differ. The image follows the
profile of the device description the program imports (D542, D543): a module
of `compiler.device`, `compiler.core`, `compiler.vectors`,
`compiler.interrupt`, `compiler.boot`, `linker.region` and `linker.place`
directives, which configuration reads into a `Landin.Targets.Firmware`
profile that the IR carries to the verifier and the backend. A program that
imports none is given the library's `platform/cortex_m/reference`: 32 KiB
flash and 16 KiB RAM, the top 4 KiB of RAM reserved for stacks, with
eight-byte-aligned initial MSP `0x20004000`, so static images cannot overlap
`0x20003000`. RP2040's is `devices/descriptions/rp2040`, imported as
`descriptions/rp2040` under `--root=devices`, and RP2350's
`devices/descriptions/rp2350`.
A program that imports no description is built against one unchanged by
naming one more source file beside its own: a file holding only
`import descriptions/NAME` joins the entry module, as every file named
together does, and the import selects the profile. A rooted request names
either the entry module's directory or its source files and never both
(L0002), so a program kept in a directory is then named by that directory's
`.ldn` files: `refine compile --root=devices prog/*.ldn with-rp2040.ldn`.
The driver refuses a known compiler-framed routine larger than the selected
stack reservation, counting its saved registers and reserved homes. This
per-routine check does not bound stack use through calls or interrupt nesting.
A firmware build is lowered from what its image starts from (D1358): the
`--firmware-entry` routine and `panic_handler`, the handlers its vector slots
take, its placed declarations and boot stage, its public `extern(c)`
definitions and those with a link symbol, and what an `assembler.block`
names, and what those reach. A
routine nothing enters, beside the entry or in an imported module, is not
emitted, so the assembly, `--stack-report=PATH`'s rows (D467) and the build
report hold the routines the image does. Assembly without
`--firmware-entry`, for an object another link takes, keeps everything.
The vector image has the description's word count at its boot address, the
start of the region it places `vectors` in, after RP2040's 256-byte
second-stage slot for `rp2040-boot2` (D545), which holds the description's
`link(boot_stage)` routine and the checksum the driver writes into the
assembled object (D587, D588). An `rp2350-image-block` image's table is
followed directly by its IMAGE_DEF block in `.embedded_block`, which the
driver reads back from the assembled object and refuses as L0555 if it is
not the block D637 gives (D638). The slots a handler takes are its
core's exceptions and 16 + IRQ for each interrupt the description names, and
every other slot is zero (D544). There is no VTOR relocation or
exclusive-access implementation; with a float unit reset grants CP10 and
CP11 in CPACR, then DSB and ISB, before the copies, and an exception
interrupting a float context stacks the extended frame lazily (D618). D229 owns the typed handlers and
ordinary/naked obligations.

`Backend.Firmware` derives the reset source and the linker script from the
profile: a MEMORY region for each of the description's, each part of the image
in the region it is placed in, and an output section, a reset copy and a reset
clear for each region `link(region: "NAME")` uses (D547). A `text` or
`rodata` placed in a writable region other than the vectors' runs or is read
there and loads from flash, and reset copies it before data; when the text is
copied, reset, its copies, the description's stage and the unhandled entry
stay in a `.landin_boot` section after the vector table, and the vectors'
region holds every load image (D1359). For the reference the
script is D229's, byte for byte. The driver retains `OUTPUT.s`, `OUTPUT.o`,
`OUTPUT.ld`, `OUTPUT.map` and the ELF; `--emit=linker-script` writes the
script alone, with no program to link (D589). `--linker-script=FILE` links with a
developer's script instead, still writing `OUTPUT.ld`, and then holds the ELF
to D546's five clauses: the vector table at the boot address, with the
second stage or the image block its boot kind gives, the startup
symbols, the stack in a writable region of its size with no section of
the image in it (D1114), each initialized image loaded from the text
region, or the vectors' when the text is copied, with reset where it is
loaded (D1359), and no datum or routine at address zero (D1115, D1323); a
broken one is L0519, naming it.
With `--build-report=PATH`, a successful firmware executable also reports
post-link occupied flash and static RAM extents, their limits and remaining
capacity, the reserved stack size, the selected libgcc archive members, and
the profile it was built for: device, core, boot kind, vector address and
length, regions and placements, and the second stage or the image block.
The sizes come from ELF load segments; the helper names come from the linker
map. Assembly-only reports have no linked capacity measurement.

`--firmware-layout=ram` derives an SRAM layout from the same profile
(D900), using executable data RAM where available and retaining the
description's stack reservation and separate instruction/data mappings.
Initialized sections have equal load and runtime addresses; startup skips
self-copies and clears BSS. The flash second stage and ROM image packaging
are omitted, while initialization stages needed by ordinary startup remain.
The driver checks every RAM ELF's loaded sections, vectors, startup symbols
and stack against that layout, including when using a developer script.
The report names the layout, original boot kind and effective vector-table
kind, code/RAM capacities and linked load segments. Capacity diagnostics
name the boot layout and board boot check. The debugger or board tool owns
core and peripheral reinitialization before entry; linking does not perform
it. The [board tools](../environments/boards/README.md) keep warm runs and
cold-boot evidence separate.

The assembler uses Cortex-M0/Thumb/soft-float/AAPCS flags and fatal warnings,
or hard float and the unit with a float unit (D617).
The linker uses those flags plus `-nostdlib -nostartfiles -nodefaultlibs`, the
explicit generated script, `--gc-sections --build-id=none --emit-relocs` and
`-lgcc`. Host writes and invocations pass through `Landin.Platform`.
There is no implicit hosted startup, libc, allocator or scheduler. A
`linker.library("NAME")` is a static archive, `libNAME.a` (D923): the link
adds `-static`, each `linker.directory` and `-L` as `-L` with its absolute
path, `-L`'s first and with no runtime path, and each archive as `-lNAME`
after refine's object and before `-lgcc`. The archive's `.text`, `.rodata`,
`.data` and `.bss` land in the script's own output sections, so reset copies
its data and clears its BSS as it does the program's. A link with archives
derives one more output section, `.init_array`, keeping every
`.preinit_array`, `.init_array` and `.ctors` input that `--gc-sections`
would otherwise drop unseen; after the link `Landin.Build_Reports.Firmware`
reads the image's section headers and L0587 refuses, and removes, an image
holding C constructors, a TLS section or a dynamic linkage (D924).
A C archive must supply `memcpy`, `memmove`, `memset` and `memcmp` itself
when its code needs them. GCC requires the four of a freestanding program
and calls them for a structure it copies, clears or compares, whatever
`-ffreestanding` says; firmware has no C library and refine's own code
calls none of them, so an archive without them fails the link with L0501
relaying the linker's undefined reference to `memcpy`.
`environments/cortex-m/probes/c-runtime.c` supplies them for the corpus,
as byte loops.
Assembler/linker failures retain the invoked tool's diagnostic and driver
failure status, a library built for the other float variant among them
(D780).

#### Sections, startup and panics

`.text.*` and `.rodata.*` reside in the regions text and rodata are placed in;
`.data.*`, `.bss.*` and `.ramtext.*` in the data and BSS regions, with load
images in the text region for initialized data and RAM code, and for text or
read-only data placed in RAM, whose load images are in the vectors' region
when the text is copied (D1359).
Each conformance evidence table has its own `.rodata.landin_evidence_*` input
section, so section garbage collection can discard an unused table and its
provider references independently of live tables.
Startup copies every load image and clears BSS before source entry. GNU ARM
veneers handle out-of-range calls between flash and RAM. Link assertions bound
physical images; before emission L0505 independently holds every image the
compilation lowers, before GC, to the profile's 32 KiB flash, and the mutable
ones to its 16 KiB RAM (D537). Explicit symbol/section collisions and alignment/convention violations
refuse rather than silently changing requested placement. Section retention
is independent of calling convention, and a kept vector image retains its
referenced handlers. Linker symbols are private fixed assembly inputs, not
user-code module initialization or general static address arithmetic.

D232 enables the same canonical `core/panic` handler contract on Linux, Darwin
and Cortex. Default checks retain UD2/BRK/UDF termination. A selected handler
uses the ordinary two-scalar ABI and a four-byte private entry latch, with
process-wide exchange/exclusive synchronization on hosted targets and ordinary
single-core word accesses on ARMv6-M. No source atomics, FPU, cache, VTOR or
interrupt-masking helper are added on Cortex by it; a cached profile's
caches are D973's. Compiler startup clears the latch;
synthetic entry/root violations use site zero. Naked fallthrough and hardware
faults retain separate machine obligations. `--panic-map` is optional off-target
mapping, not Cortex source-debugger acceptance.

The [device fixture interface](../devices/README.md) preserves vendor
32-bit transaction sizes independently of field masks. Its real RP2040 address
constants are data, not a target/board selection. Execution explicitly remaps
a bounded peripheral subset while retaining the accepted M0 map and ABI;
RP2040's dual M0+ hardware is not claimed as an executable target.

The [driver evidence](../compiler/tests/driver/DERIVATION.md) uses the same
32 KiB flash, 16 KiB RAM and 4 KiB stack reservation. Compiler-owned firmware
links NOLOAD BSS with an explicit RAM LMA; initialized data and RAM code retain
flash load images. This prevents a zero-fill ELF segment inheriting a spurious
flash address. QEMU checks poisoned reset and vector/frame state; a separately
named synthetic model executes the complete program's GPIO/timer/UART/DMA path.
Its finite count and drain acknowledgment are synthetic premises, not RP2040
or microbit peripheral behavior. No target layout, MMIO width or ABI changes.

### Cortex source debugging

`refine compile --target=cortex-m0 --firmware-entry=start --debug=lines`
adds DWARF 4 line tables, source function identities, ordinary-frame CFI
and each module binding with its type (D1291).
The pinned Linux-hosted GDB 16.3 connects to the QEMU microbit CPU lane, or
through the peripheral harness's relay to the same QEMU with the driver's
synthetic device behind it. Native Linux GDB and Darwin LLDB acceptance remain
separate.

`--debug=full` remains refused on Cortex. `lines` advertises no source locals,
arguments or optimized-value locations: it describes no routine's slots and
emits no location list. For a module binding that the linked image keeps
in storage, `print NAME` and `print NAME.field` read the value using
its source type. This works for structs, arrays and atom sets.

Check for a defined object in `arm-eabi-readelf -Ws firmware.elf` before
trusting the value of a constant. The type can survive in DWARF even
when the compiler folded every use and the linker discarded the object.
In the serial example, `info address uart` then says static storage at
address zero. GDB 16.3 reads the initial stack pointer there and
`print/x uart` gives `0x20004000`. The source constant is `0x40002000`.
Neither a successful `ptype` nor that address proves the object exists.

A source line removed by optimization has no guaranteed stopping address.
Emitted generic specializations retain
the template's source name/coordinates, and a source breakpoint can select
multiple instances. Hosted targets retain their existing `full` contract and
refuse `lines`, rather than silently substituting a different interface.

Ordinary routine CFI describes callee saves and the changing CFA through
prologue/epilogue. Framed routines describe their previous-r11/incoming-lr
record; eligible leaves describe SP-relative homes without that record. Interrupt and naked
routine CFI explicitly makes LR undefined: ordinary unwinding stops there.
EXC_RETURN is never an ordinary return PC. Hardware exception entry, alignment
padding, nested exception records and restoration have independent executable
controls. An ordinary block has its source line, and the `platform/cortex_m` source session
stops on `disable_interrupts`' block with PRIMASK clear and steps past it to
find it set. Naked assembly has a source function/declaration boundary, not
line-by-line locations inside its assembly string or an inferred stack frame.
Linker veneers have no Landin source line. Use an explicit callee breakpoint
when source stepping across a veneer skips the callee; call stacks in the
Landin caller/callee and returns through flash/RAM veneers are tested.

The shared DWARF encoder consumes existing source provenance; Cortex register
numbers and CFI stay in the backend, outside target-neutral IR. Reset and
unhandled-exception CFI terminate unwinding. Copied RAM code carries its RAM
execution address, while resource accounting includes its flash load image.

Before attachment, `scripts/cortex_debug.py` checks the selected ELF32 ARM
load image against the symbol ELF, their nonallocated `.landin_id` against
the source table, the assembly digest and every source snapshot digest. The
reference runner fails on missing debug sections, a changed executable, stale
assembly/table or changed source. A stripped deployment image can use matching
separate symbols; ordinary debug stripping retains the nonallocated identity.
This is artifact matching, not authentication against forged
inputs or protection against concurrent filesystem replacement.

```sh
python3 scripts/cortex_debug.py firmware.elf --symbols firmware.elf \
  --sources firmware.elf.sources.json --assembly firmware.elf.s \
  --source-root BUILD_DIRECTORY
```

Debug sections, source snapshots, optional panic maps and generator provenance
are off target. Acceptance compares complete ELF LOAD images between `none`
and `lines`, including zero-fill extents, and checks that debug sections neither
allocate storage nor overlap load payloads. No debugger helper dereferences a
source device pointer or reads destructive registers to display a value.

A debugger session meets the symbol spellings of D415 and D417, which
[the package boundaries](targets.md#the-package-boundaries) describe. A module binding of the entry module that
shares its name with an imported routine, `mut geometry` beside
`l1.geometry`, is neither's export, so the image holds
`main.geometry` and `platform.cortex_m.l1.geometry` and no `geometry`.
With `--debug=lines` the debugging information names the binding by its
source name, so in GDB `print geometry` is the binding's value as a `u32`
and `&geometry` its address, `(u32 *) 0x20000000 <main[geometry]>`; the
routine is still `break geometry` and `info functions geometry`. Without
debugging information the bare name is refused with GDB's own
`No symbol table is loaded.  Use the "file" command.`, which only means
that no symbol of that spelling exists: find the spelling with
`info variables geometry` (GDB 16 prints it `main[geometry]`) or
`nm IMAGE`, and read it quoted and cast, since an unquoted dot is GDB's
member operator and a symbol alone has no type:
`print *(unsigned*)&'main.geometry'` or `x/wx &'main.geometry'`. A name no
other item holds, or an export, keeps its own spelling.

The decisions use [GNU CFI directives](https://sourceware.org/binutils/docs/as/CFI-directives.html),
[GDB ARM behavior](https://sourceware.org/gdb/current/onlinedocs/gdb.html/ARM.html),
[DWARF 4](https://dwarfstd.org/doc/DWARF4.pdf),
and [Arm DWARF32 2025Q4](https://github.com/ARM-software/abi-aa/blob/2025Q4/aadwarf32/aadwarf32.rst),
consulted on 2026-09-18. The acceptance tool versions remain pinned; no network
access is needed to repeat these tests.
