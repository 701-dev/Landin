# What refine does today

This is the maintained inventory of what Landin's compiler, its library and
its tooling do today. The [README](../README.md#current-compiler-capabilities)
summarises it; `ROADMAP.md` owns what comes next, and `spec.md` decides what
is legal. Derived; never an authority.

Keep it an inventory rather than a log: when a capability changes, edit the
entry that describes it, and put a new one where a reader would look for it.
Evidence belongs to the README that owns it; an entry links there.

`D542` names a decision, recorded under `docs/decisions/`, and `[1480]`
a numbered paragraph of `tour.md` or `spec.md`; `refine explain --full
D542` and `refine explain --full '[1480]'` print them.

## Targets

[The target matrix](target-matrix.md) counts the programs the gate runs on
each target, by language construct and by library module. Each firmware
and WebAssembly family has a page that runs a first program and gives
its contracts: [Cortex-M](target-cortex-m.md), [RV32](target-rv32.md),
[Xtensa](target-xtensa.md) and [WebAssembly](target-wasm.md).

| target | builds | where the gate runs it | debugger |
| --- | --- | --- | --- |
| `linux-x86-64` | hosted executables | natively | GDB |
| `linux-arm64` | hosted executables | natively | GDB |
| `linux-rv64` | hosted executables, LP64D | QEMU's user emulation | GDB, through QEMU's stub |
| `darwin-arm64` | hosted executables | natively | LLDB with dSYM |
| `freebsd-x86-64` | hosted executables, emitted on Linux or by `refine` on FreeBSD x86-64 | a FreeBSD VM under KVM, emitted there too | LLDB in the VM |
| `freebsd-arm64` | hosted executables, emitted on Linux or by `refine` on FreeBSD arm64 | an emulated FreeBSD VM; emitted and run under KVM on an arm64 host | LLDB in the VM |
| `windows-x86-64` | hosted executables, emitted on Linux | natively, on a GitHub-hosted Windows runner | LLDB over CodeView and a PDB, natively and through `refine dap` from WSL |
| `windows-arm64` | hosted executables, emitted on Linux | natively, on GitHub's Windows 11 arm64 runner | as `windows-x86-64`'s, with llvm-mingw's arm64 LLDB |
| `cortex-m0` | Cortex-M firmware, ARMv6-M by default and up to ARMv8-M Mainline by `--level` | the pinned QEMU | GDB, lines and functions |
| `xtensa` | windowed LX6 and LX7 firmware, ILP32; physical ESP32 and ESP32-S3 RAM and boot ports | Espressif QEMU chip controls and complete corpus on exact CPUs with explicitly virtual RAM | lines with `--debug=lines`; no gate debugger session |
| `wasm32` | freestanding WebAssembly module | [Wasmtime and Node](measurement.md#freestanding-webassembly) | none |
| `wasm32-wasi` | WASI Preview 1 command | Wasmtime | none |
| `wasm32-browser` | shared memory and Workers | [Node and headless Chromium](../compiler/tests/browser.py) in the `wasm` job | none |
| `rv32` | RV32IMC and RV32IMAC firmware, ilp32 | Espressif's QEMU, `sifive_e` and `esp32c3` | lines with `--debug=lines`; no gate session |

Browser WebAssembly runs [on a Worker](refine.md#browser-webassembly).
`core/fibre` switches stacks with JSPI. `hosted/events` handles byte
streams and timers. `hosted/thread` uses Workers and shared memory.
A fibre checks its caller-supplied stack separately from the engine's
stack. Engine exhaustion ends the whole run.

Freestanding WebAssembly and WASI use private 32-bit linear memory. A program whose
entry module has [1970]'s entry exports it as `landin_main` on
freestanding WebAssembly; on WASI the runtime calls its `_start`. The
`platform/wasi` bindings give `hosted/system` and `hosted/blocking`
arguments, environment, streams, files under preopened directories,
entropy and clocks. `hosted/heap` grows memory and reuses released pages.
Preview 1 exposes no permission bits or terminal dimensions. Changing
permissions and creating an owner-only temporary file fail. The command
has no sockets, subprocesses, threads, events or stack switching.

FreeBSD runs in [architecture-specific VMs](../environments/freebsd/README.md)
with separate runtime, C ABI and debugger verdicts in the gate.
`refine` also runs on FreeBSD x86-64 and arm64, built there with the
pinned GNAT and GPRbuild, which a FreeBSD guest builds from source
([the toolchain's record](../compiler/ada/TOOLCHAIN.md#freebsd-built-from-source)).
There the host's own FreeBSD target is the default, and a program links
with the base system's `cc`, and on x86-64 binutils' `as`. The gate
builds it in an amd64 guest and runs the whole test program there, the
hosted corpus compiled, linked and run by that `refine` ([the host lane](../compiler/tests/freebsd/README.md#refine-on-freebsd));
arm64's is the same lane in a guest under KVM on the maintainer's arm64
host, run after every push to `main` and outside the gate, since
GitHub's arm64 runners have no KVM.
Windows builds COFF executables through llvm-mingw's
`x86_64-w64-mingw32-clang`, Clang's assembler and LLD, which link
kernel32, the system libraries `platform/windows`'s files name and no C
runtime: `platform/windows`'s `_landin_start` runs `main` and ends the
process with its result (D2188, D2189). C calls take
the Windows x64 convention, LLP64 (D2190), held against independently
compiled C peers, which the gate's Windows runners compile and link with
llvm-mingw's Clang and C runtime on both architectures (D2471-D2473),
routines carry unwind tables
for their frame records and epilogues in the forms the unwinder reads
(D2191, D5702), and a failed check writes its line to
standard error and ends with `STATUS_ILLEGAL_INSTRUCTION` (D2192). A
program has the hosted providers, written over `platform/windows`:
`hosted/system`, `hosted/blocking`, `hosted/events` over an I/O
completion port, `hosted/thread` with Windows threads and each thread's
own storage (D2274, D2275), and `hosted/heap` over `VirtualAlloc`
(D2276). A file is a handle, `last_errno` keeps the Win32 error code
(D2270) and a host string is WTF-8 (D2268). The hosted corpus
[runs natively in the gate](../compiler/tests/windows/README.md), apart
from the fixtures that need POSIX itself. With `--debug=full` its
objects carry CodeView and LLD links a PDB beside the image, which LLVM's
LLDB for Windows reads (D2287-D2292); two such builds of one program in
one directory give the same image and PDB (D2486). An image named
without `.exe` keeps the name asked for (D2485). Microsoft's toolchain is a
second, optional one on a Windows host, selected with
`--toolchain=x86_64-pc-windows-msvc-clang`, a Clang under that name, or
`aarch64-pc-windows-msvc-clang` for Windows arm64: it assembles the same
output and links it with Visual Studio's `link.exe`, or LLVM's
`lld-link` under `--linker=lld`, against the Windows SDK's import
libraries (D2327, D2387, D2388). llvm-mingw stays the default on both
architectures and the one a Linux host builds Windows images with. The
gate links the corpus with `link.exe` on its Windows runners of both
architectures and runs it. Windows arm64 is the same
target on arm64 through `aarch64-w64-mingw32-clang`, whose import
libraries a Linux host takes from the pinned llvm-mingw release (D2348).
C calls take Microsoft's variant of AAPCS64, LLP64, whose variadic call
passes every argument as integers and splits a composite that reaches
x7 between x7 and the stack, as `cl.exe` does (D2347, D5700); its unwind
tables, every epilogue a scope of them, and CodeView are arm64's (D2349,
D5701), and it reaches thread storage and the
stack's bounds through x18 (D2350). Its corpus and debugger sessions run
on GitHub's `windows-11-arm` runner.

RV64 runs its whole test program and its GDB sessions under QEMU's
user emulation, which is evidence about its emitted code and none about
RV64 hardware. Its [physical RISE lanes](../compiler/tests/rv64/README.md),
with separate runtime, native GDB, C ABI and ISA-level verdicts, are
suspended from the gate until they are dependable.

macOS checks a host-dependent large-image loader limitation against a
native Clang control: the shared-region placement limit observed on some
hosts.
Cortex-M builds firmware with compiler-owned reset, data and RAM-code
copying, BSS clearing, typed interrupt and naked functions, vector
references, placement and fixed assembly. The memory map, the vector slots
a handler takes and the boot image follow the device description the
program imports (D542-D545), Landin source of directives such as
`linker.region`; with none, the reference firmware profile of 32 KiB
flash, 16 KiB RAM and a 4 KiB stack applies, itself a description in the
library. [The device descriptions](../devices/README.md) cover RP2040,
whose second stage, marked `link(boot_stage)`, refine seals with the boot
ROM's checksum (D587, D588); RP2350's Cortex-M33, whose IMAGE_DEF block
refine emits after the vector table and reads back (D636-D638); and the
STM32H753, whose supply stage runs before reset writes any RAM (D653).
Their registers are checked in as generated device fixtures.
Prototype 1's application runs on a Raspberry Pi Pico, on a Pico 2 at
`--level=armv8-m.main`, and on a NUCLEO-H753ZI at `--level=armv7e-m` with
its float unit and, in the cached firmware profile `stm32h753_cached`, its
caches maintained through `core/cache`, beside controls that fail when
the maintenance is left out (D974, D975). Each port is checked against
its expected output by [the board tools](../environments/boards/README.md),
which record a RAM run, loaded into SRAM without writing flash, and a
boot check from power-on separately (D593-D596, D647-D655, D901, D902).
The cached STM32H753 profile runs from SRAM only. The
[physical gate](process.md#physical-boards-and-promotion) can reuse
passed results when the board inputs match (D904, D905, D1647,
D2774, D2775).
The derived linker script is written as `OUT.ld`, or alone with its
limits by `--emit=linker-script` (D589), a developer's own is linked with
`--linker-script=FILE` and held to a contract of five clauses, among
them every section with content clear of the stack and nothing a program
declares at address zero (D546, D1323), and
`link(region: ...)` places a declaration in a named region (D547). A
generic routine's `section:`, `align:` and `region:` place every instance
the program makes of it (D1322).
A flash image whose description places `text` or `rodata` in RAM it
does not boot from gives the section a load image in flash, and reset,
which stays with the vector table, copies it before anything reads it
(D1359); the STM32H753 runs its text from its ITCM so. The link asserts the stack's reservation against whatever
shares its region (D1114), the build report's `flash_remaining` leaves
out a stack reserved in text's region, and nothing a program declares is
placed at address zero (D1115).
Cortex-M, RV32 and Xtensa also derive an in-place SRAM layout with
`--firmware-layout=ram` (D900), checking the linked vectors, sections and
stack, retaining BSS clearing and omitting ROM packaging.
Firmware runs on the pinned QEMU
[emulator](../environments/cortex-m/README.md), with synthetic devices
served through its debugger stub.
RV32 is a firmware target, `--target=rv32`, at `rv32imc` or
`rv32imac` with the ILP32 soft-float layout (D660). Its programs check,
configure against a device description or the library's
`platform/riscv/reference`, QEMU `sifive_e`'s map at the Cortex-M
reference's capacities (D661), and lower to IR; a description may name
`hazard3`, `sifive-e31`, `esp-rv32imc` or `esp-rv32imac-clic`, whose
interrupt model decides which mcause codes take handlers (D662). Its
backend is RV64's at XLEN 32 (D671): eight-byte integers are register
pairs, f32 and f64 are libgcc's soft float but for a subtraction, a
product and a 64-bit integer made an f32, which are routines of refine's
own here and at Cortex-M0's `armv6-m` (D5900), and 64-bit division is
libgcc's, with the language's checks unchanged. An image begins with its
entry word and its trap table, a `j` per mcause code, which reaches a
routine beyond its 1 MiB through a stub near the table (D1290):
vectored mtvec on
the E31 and the ESP32-C3, a common CLIC entry on the ESP32-C5, beside
mtvt's table of stubs for an interrupt the program vectors (D830), and
Hazard3's meinext dispatch, with a stub that saves the caller-saved
registers, calls an `extern(interrupt)` routine and unwinds to mepc
(D680, D686). An exception's mcause, mepc, mtval and sp are recorded in
`_landin_firmware_trap_*` cells any probe reads as memory (D656).
For `rp2350-image-block`, refine checks that the linked IMAGE_DEF
carries the RISC-V image type and fits in the first 4 KiB of flash,
even when a developer supplies the linker script (D638, D682).
For `esp-app-image`, the description names the chip with
`compiler.esp_image` and may include a stage that stops the watchdogs
before reset. `refine` writes `OUT.bin` beside the executable and reads
it back (D683-D685). The ESP32-C3's ROM boots this image on
Espressif's QEMU.
`platform/riscv` and `platform/riscv/hazard3` hold the core's CPU
operations (D687). The Pico 2's port on its Hazard3 cores, at
`rv32imac`, takes its interrupts through Xh3irq and counts its telemetry
with an `amoadd.w` (D710), and is checked by an oracle of its own,
[`board.py`](../environments/boards/rp2350_hazard3/README.md) (D711-D713).
Its cold-boot record enters the cores' RISC-V mode from power-on; its
repeated RAM records load and resume SRAM without flash programming or
a ROM reset. Both modes take TIMER0's, DMA's and a forced USBCTRL
interrupt through the meinext dispatch, number all seven telemetry
frames with `amoadd.w`, and echo 11,202 bytes in order with the counters read
over SWD equal to the trace's. Its malformed-block control remains
disabled. The ESP32-C3's and
ESP32-C5's ports of the same application receive UART0 by interrupt through each chip's
interrupt matrix, a vectored line on the C3 and a CLIC identity on the
C5, hold it off by threshold while a 1 ms timer keeps interrupting, and
run the level's atomics, stores and loads at `rv32imc` and an AMO and
compare-exchanges at `rv32imac` (D720, D721). Their tools,
[`esp32c3`](../environments/boards/esp32c3/README.md) and
[`esp32c5`](../environments/boards/esp32c5/README.md), read `OUT.bin`
apart from refine and the ROM's boot log, refuse an image whose checksum
is wrong on the board, and check counters and cells over JTAG
(D722-D727). A run of each is recorded, `record.json` beside its tool:
booted from power-on, the ROM's log matching the image, a refused
checksum, the echo, the indicator, both interrupts, the atomics, a ring
overrun, a FIFO overflow under the threshold with the timer still
running, and the counters and cells over JTAG.

A float unit is a fact of a description: a Cortex-M7's
`compiler.float_unit("fpv5-d16")`, which the STM32H753's has, builds
hard-float at `armv7e-m` (D615). f32 and f64 arithmetic, negation,
comparison and conversion are VFP instructions with no software helper,
floats travel in s0-s15 under AAPCS32's VFP variant for C and Landin
alike (D616, D617), reset grants the unit and handlers take its extended
frames (D618), and a fibre's switch keeps d8-d15 and FPSCR (D620). An
object built with a unit and one built without declare their float
attributes as GCC's do, so the linker refuses to mix them in either
order (D780). The convention's C half is measured against GCC on
QEMU's `mps2-an500`. The whole runtime corpus also runs there, on a lane
described in Landin source (D619).

C on Cortex-M follows AAPCS32, `compiler.c_aapcs32`, at every level
(D920): `layout(c)` records, C function types, `extern(c)` imports and
`public extern(c)` definitions, in the base PCS without a float unit
and in the VFP variant with one. `platform/c` gives ILP32 aliases with an
unsigned plain `char` (D921). A variadic C call is refused, naming a
fixed-arity C wrapper to import instead (D922). Records pass by value,
split between registers and the stack, and return in r0 or the float
registers as GCC's do, and `linker.library` links a C archive into the
firmware (D923). The Cortex-M corpus executes C on QEMU: ABI fixtures'
freestanding C peers, built by the pinned GCC with no C library and
linked with the program, among them a hand-written peer that calls and is
called with every scalar width, records of 3 to 32 bytes, a callback and
C data, also linked by refine itself from archives, and the generated
CMSIS NVIC and SysTick adapters, whose effects are read back from the
registers (D985). A C peer of the other variant is refused before it
links. Each fixture that does not run there is a refusal with its codes
or a restriction its build is held to (D986). C on RV32 follows
`ilp32`, `compiler.c_riscv_ilp32`, at both `rv32imc` and `rv32imac`
(D677, D6320): `layout(c)` records, C function types, `extern(c)` imports
and `public extern(c)` definitions, with soft-float integer transport,
ILP32 `platform/c` aliases and unsigned plain `char`, archive linking via
`linker.library` (D923), and variadic C calls refused as on Cortex-M
(D922), executed against freestanding C peers on QEMU `sifive_e` and
`esp32c3` (`abi/rv32-c-peer` and the shared ABI fixtures).

C on Xtensa follows windowed ILP32 on ESP32 and ESP32-S3
(`compiler.c_xtensa_windowed_ilp32`, D903, D6321). It supports
`layout(c)` records, fixed C function types, imports, exports and
callbacks, with float values in integer carriers, ILP32 `platform/c`
aliases and unsigned plain `char`. Static C archives use `linker.library`.
A variadic routine needs a fixed-arity C wrapper. `abi/xtensa-c-peer`
exercises both directions with the pinned GCC drivers on Espressif QEMU.

A cache is a fact of a description too: a Cortex-M7's
`compiler.cache("armv7-m-l1", 32)` makes a cached profile, whose reset
invalidates and enables the level 1 caches once memory is written and
whose entry's return cleans and disables them, `compiler.feature.cache`
and `compiler.cache_line` reading it (D971, D973). The STM32H753's cached
profile is the one admitted (D974); on QEMU's `mps2-an500`, which models
no cache, a lane run shows the order of every cache register write and
nothing of a cache (D977).

Devices are learnt from their CMSIS-SVD files: `refine svd` reads a
vendor's SVD, fetched by its hash, and a reviewed selection policy, and
writes the register modules and the generated half of the device's
description, its interrupts (D555-D559). It reads peripheral derivation,
device-level property inheritance, alternate registers, an alternate of
an array element held to that element's own address, elements of
register arrays and fields with or without enumerations, and refuses
clusters, field and peripheral arrays and derived registers by name
(D703). What an SVD omits, overstates or says twice is refused at its
element: a missing child, a number that wraps, two elements of a
selected name, and a source or module name Landin reserves (D1062,
D1063); a large file is read in time proportional to its size. A policy may name a RISC-V description's core, move a register
or add a peripheral the SVD lacks, each correction with its source, and
on the ESP cores the SVD's interrupts become a module of interrupt-matrix
sources rather than slots (D700, D701, D704, D705). The RP2040 and RP2350
fixtures are regenerated byte for byte and held to pico-sdk's headers,
the STM32H753's selection to ST's CMSIS header, and the ESP32-C3's and
ESP32-C5's to ESP-IDF v6.1's headers and their TRMs (D702); RP2350's
Hazard3 cores have a description of their own (D706). The two ESP
descriptions are RAM-only images with a stage that stops the watchdogs
before reset (D707, D708).

Synthetic-32 is a checking-only target, which no backend emits.

### CPU feature levels

A build assumes a level of its target's family, selected with `--level=`,
each defaulting to what the backend always emitted, but x86-64's, which
defaults to `x86-64-v3`: AVX2, 32-byte vectors and fused multiply-add.
`--level=x86-64-v1` builds for any x86-64 processor, and a default build
on a processor without the level is refused before `main` with a line
naming that option. A level the target's family does not have is refused
with the levels it does have.
`refine targets` lists them, and [the target contracts](targets.md) say
what each selects.

| family | levels |
| --- | --- |
| x86-64 | `x86-64-v3` default; `x86-64-v1` baseline, `x86-64-v2`, `x86-64-v4`, `x86-64-v3-crypto` |
| arm64 | `armv8-a`, `armv8.1-a`, Linux also has `armv8-a+crypto` and `armv8-a+crypto+sha3` |
| M profile | `armv6-m`, `armv7-m`, `armv7e-m`, `armv8-m.main` |
| RV64 | `rv64gc` baseline; `rv64gc_zba` and `rv64gc_xtheadba` add independent address-generation extensions, and `rv64gc_zba_xtheadba` selects both. `rv64gc_zkn` and `rv64gcv_zvkn` select scalar and vector cryptography |
| RV32 | `rv32imc` baseline; `rv32imac` adds A, `rv32imac_zbb_zbkb` adds bit operations to it |
| Xtensa | `xtensa-esp32` default; `xtensa-esp32s3` exposes `compiler.feature.salt`; independent chip configurations |

- A level changes instructions and never layout or ABI: BMI2 shifts at
  `x86-64-v3`, LSE atomics at `armv8.1-a` on Linux, macOS and FreeBSD,
  hardware division and multiplication at every Thumb-2 level, `armv7-m`,
  `armv7e-m` and `armv8-m.main`, and acquiring loads and releasing stores
  in one instruction at `armv8-m.main`. Each is executed at its level and at
  the default, the Cortex-M ones on QEMU's Cortex-M3 and Cortex-M33, which
  runs the whole Cortex-M corpus again at `armv8-m.main`, and the linked
  image is read for the instructions its level selects. A description's
  float unit is not a level and does change the ABI; `compiler.feature.fp`
  and `compiler.feature.fp_dp` read it (D615).
- An array whose size is a vector register's, of one fixed-width integer
  or float type, is held in that register, and its element-wise float
  arithmetic and wrapping integer arithmetic are one vector instruction
  each, lane for lane the element loop's results; checked integer
  arithmetic and a 64-bit lane's wrapping multiply keep the loop. On
  x86-64 that is 16 bytes in an XMM register at every level and 32 in a
  YMM register from `x86-64-v3`, which writes them, and every scalar SSE
  instruction beside them, in the VEX forms (D4560, D4983); on arm64, 16
  bytes in one of 29 NEON V registers between calls (D4720). Such an
  array read or written whole through an address, `core/mem`'s
  `load_each` and `store_each` among them, moves as one vector (D4980,
  D4982), and `compiler.fused_multiply_add` of three such arrays, from
  `x86-64-v3` and on arm64, is one `vfmadd` or `fmla` (D5174). On
  arm64, `fmla` can read a factor directly from a constant lane of a
  vector of either float width, including a vector read directly from a
  slice and a lane whose index folds to a constant. Every other target
  keeps the loop.
- At `--optimize speed` on those targets a counted loop over slices runs
  its iterations a vector at a time, behind run-time guards, with the
  loop itself running the iterations left over and every iteration when a
  guard fails: element-wise float arithmetic, wrapping, bitwise and
  shifted integers, fills and copies, `core/big`'s limb shifts, and
  searches that stop at the first element that matches (D4780-D4782).
  A loop that carries a value from one iteration to the next, such as a
  sum, can still divide several steps at once on x86-64. In spectral-norm
  the compiler packs the divisors in pairs, divides and multiplies on
  lanes, then adds the products in their original order (D6160).
- For partial vectors, `core/mem` takes an `[n]bool` mask alongside the
  fixed array. `load_masked` zeroes inactive lanes and `store_masked`
  leaves them untouched. Both check every active index before transfer.
  `reduce_each` folds all lanes from a caller-supplied seed in index order.
- A program reads a level as `compiler.feature.NAME` in `fixed if` or in a
  module value, which a routine body then branches on, and every compiler
  fact reads the same way (D437).
- The assembler holds an assembly block to the level, and a level runs only
  on a processor that confirms it; an unconfirmed level fails as unverified.
- A static Linux executable and every Windows image built above the
  baseline check the processor before `main`: one without a feature of the
  level writes one line naming the level and the feature to standard error
  and ends with status 127 (D284, D2475). Linux RV64 does not check
  XTheadBa and Windows arm64 not RDM, which neither system reports.

## The command line

The README has [the commands in brief](../README.md#refine-in-brief),
[the refine manual](refine.md) explains how to use each command, and
`refine help reference` prints the complete interface.

### Installed forms

- A release publishes an archive for Linux x86-64, Linux arm64 and macOS
  arm64, an installed prefix of `bin/refine`, `libexec/landin` and
  `lib/landin`, each attested by the release workflow; from the release
  after 0.2.11 also one for FreeBSD x86-64,
  `landin-VERSION-x86_64-freebsd.tar.gz`, built in a FreeBSD guest, whose
  `refine` needs only the base system to start. The macOS archive's
  `refine` needs macOS 26 or later, the `minos` the runner's SDK gives it,
  which the release workflow holds every executable in the archive to and
  `install.sh` checks before it downloads (D2974). The host lane makes
  the FreeBSD arm64 one, `landin-VERSION-aarch64-freebsd.tar.gz`, in an
  arm64 guest, but no release publishes it yet. Homebrew's
  `701-dev/tap/landin` and the flake's default package install a Linux or
  macOS one, the one-line `install.sh` the site serves also the FreeBSD
  one (D2975), the flake's
  `nix run` runs it,
  and its `refine` package builds from source. From the release after
  0.2.11, a release publishes two archives for each Linux architecture
  (D1791). The static one has the platform's name: its `refine` and its
  commands are linked statically with glibc (D1787) and run on any Linux,
  musl distributions and NixOS included, and it carries `LICENSE-GLIBC`
  and `NOTICE-GLIBC` (D1788). The dynamic one adds `-dynamic` to that
  name, uses the system's glibc and needs glibc 2.38 and its loader, as
  the one Linux archive of 0.2.11 and earlier does. Homebrew, the flake
  and the container image take the static one. A static `refine` linked
  against musl and jemalloc was tested once and is not published; the
  [toolchain record](../compiler/ada/TOOLCHAIN.md#a-static-refine-on-musl-built-once) says what it took. The
  script picks the host's archive, on Linux the static one unless
  `--variant dynamic` asks for the other, refuses one whose `.sha256`
  differs, a host no archive serves and, rather than refusing hosts by
  their loader, an archive whose `refine` does not start on the host
  (D1789). The gate runs it on all three hosts and in the FreeBSD guest
  against its own packaged compiler served as a release would be, and
  runs the packaged static
  compiler in an empty root and on Alpine (D1790). The
  [installing guide](install.md) gives each route.
- From the release after 0.2.11, a release also publishes two container
  images, each one tag of the version alone holding Linux amd64 and arm64
  (D1667, D1668): `ghcr.io/701-dev/landin`, the Linux archive in
  `/usr/local` over Debian 13's `gcc` and `libc6-dev`, which links native
  Linux programs and holds no firmware or cross toolchain; and
  `ghcr.io/701-dev/landin-contributor`, the pinned GNAT and GPRbuild with
  the tools that build and test the compiler. The gate builds the user
  image from its packaged release compiler on amd64 and arm64 and runs the
  first program in it as the README says; the release workflow builds and
  checks both images, the contributor one by building the compiler inside
  it, before the approval and pushes them after it.

### Commands

- `refine check program.ldn ...` runs the frontend, lowering and
  verification on the named sources as one whole program, without writing
  an artifact. A program checks the body of every routine it can reach and
  of every routine of its entry module, and leaves an imported routine it
  cannot reach to its own module's check, which checks every body as any
  compilation without `main` does (D3555). It takes every option that says which program is compiled,
  `--link`, `--firmware-entry` and `--build-report` among them.
  `--option NAME=VALUE` overrides a build option the program declares, and
  `--build-mode debug|release` sets the built-in `compiler.build_mode`,
  which is independent of optimization and debug information; `compile`
  and `run` take both too. With
  `--root` the operand is the entry module's directory or its source files;
  source files named as the entry are not also imported as their
  directory's module, which is L0616 (D1055).
  It stays silent when the program is accepted.
- `refine compile program.ldn -o program` assembles and links an executable.
  `--emit asm` writes assembly, `--emit ir` writes the IR the backend would
  receive, and `refine compile program.s -o program` links an assembly file
  as a compiled program is linked. `--emit ir-annotated` writes the same IR
  with what a later comparison needs: a first line recording the target,
  level, optimization and specialization, each routine's module and, for a
  generic instance, its template and item, and the IR's metadata. The
  compile leaves only the executable; `--keep-asm` keeps the assembly
  beside it.
  `--toolchain DRIVER` overrides the target's native compiler driver, and
  `--linker NAME` selects the native linker through that driver; `run`
  takes both too.
Publishing outputs: generated artifacts use one
loss-preserving publication group (D907): exclusive private staging beside
each destination, verification before installation, and prior versions kept
through verification of the whole group, including an ESP image or Darwin
debug bundle. Unchanged files retain their original inode. Failure or
cancellation restores prior versions without overwriting a concurrent
change, or reports the retained recovery paths. A cleanup refusal says
which state the group ended in: published, with the replaced copy kept;
not published, with every output back and only this build's private files
kept; or a rollback that did not finish. It names only the recovery entries
it holds, and an ESP image as checked only when it was written and read
back. A build cancelled while it holds outputs reports no output fault;
refine's last line names the signal. A preparation refused for a resource
limit, such as the file-size limit, removes the workspace it made when it
captured nothing, and removing a tool's capture takes no further
descriptor; refine ignores SIGXFSZ, so that limit is a refusal and
never the signal's end (D1047).
An earlier retained publication is diagnosed before retrying; only a
directory the invoking user owns is read as one, and another user's is
passed over (D1049). Builds of different outputs into one directory run
at once, each waiting while another holds its workspace's lock (D1583).
A published file has the mode a fresh build gives it
under the umask, an unchanged file among them, and a replaced file's own
mode is not carried over (D1048). An output's directory may not be a
symbolic link, and an output replaces only a regular file; a refusal says
so in the rule's words (D1051). A name outside ASCII builds on every
filesystem, and one holding `~` or `:` only where refine recognises the
filesystem (D1052). `-o`, or `--output`, names
the file to write: an existing directory there is refused before anything
is compiled, with a file under it as the example. A path that cannot be
prepared is refused naming the option that gave it, `-o`,
`--build-report`, `--stage-report`, `--stack-report` or `--depfile`.
The group is not an atomic
snapshot for readers, and ordinary recovery is not power-loss durability.
Protected inputs include the source closure, response files, policies,
selected tools, supplied tool inputs and known resolved libraries; bindings
also records Clang's consumed headers. External dependency filenames do not
provide identities from the tool's read descriptors, and arbitrary wrappers
and implicit toolchain internals are outside that protection. Relative or
indirect file directives in assembly or linker scripts are refused: use
plain absolute file paths or a standalone assembly input or linker script.
The directive is found wherever its word stands, so an assembly input that
defines macros is refused with it (D1060), and each tool text input is
scanned once, within 4,096 inputs and 64 MiB a build (D1059).
A relative Clang dependency that escapes its private workspace is also
refused; use an absolute include path or a declared `--include-dir`.
Cancelling a build. An interrupt, termination or hangup ends a
command with `refine: cancelled by signal N` and status 128 plus the
number: at once when it holds nothing to recover, and at the next stage
boundary, the frontend's stages included, while it holds a tool, staged
outputs or a run directory (D1046). Holding something, it forwards
cancellation to its active tool's process group, allows bounded
shutdown, stops remaining ordinary group members and reaps its direct
child before recovering outputs.
Tools that escape their group or change credentials are outside that
supervision contract. A signal unanswered for ten seconds ends refine by
that signal, leaving its workspace as SIGKILL would. `refine lsp` begins
no such command, and a signal ends it by the signal's default action.
Inherited ignored signals stay ignored.
Tools are refused before spawning if ignored `SIGCHLD` or `SA_NOCLDWAIT`
would discard their exit status. Start refine with `SIGCHLD` at its default
disposition and `SA_NOCLDWAIT` clear; refine preserves the inherited policy.

- `refine run program.ldn -- ARGUMENT ...` compiles into a new private
  directory under `TMPDIR` or `/tmp`, runs the program on this terminal with
  the arguments after `--` exactly, exits with its status, or with 128 and
  the number of the signal that ended it and a line naming it, except for
  a closed pipe, which ends it quietly as a shell would (D1528). The program
  shares refine's process group, and while it runs refine ignores SIGINT
  and SIGQUIT, so the terminal's Ctrl-C and Ctrl-\ reach the program and
  refine stays to clean up; an interrupt or quit refine's caller ignored
  stays ignored in the program. A termination or hangup sent to refine is
  passed on to the program, unless refine was started with it ignored. So
  a supervisor that signals refine alone, rather than its process group,
  sends SIGTERM or SIGHUP: an interrupt sent only to refine is ignored. It
  cleans up its directory after every outcome, a closed pipe on refine's
  own output among them. If a changed directory or
  cleanup failure prevents safe removal, it retains the entries and reports
  their recovery location and what to do. It takes `compile`'s
  options except those that say what is written, and runs only the
  compiler's own host.
- `refine test MODULE ...` runs a module's tests: the routines named
  `test_NAME` of its `*_test.ldn` files, each taking one `inout` case of
  `core/test`, which no other command compiles (D6362, D6363). MODULE is a
  module's directory, one of its files, or a library module's import path,
  `core/fault`. The module is compiled with its test files and a run that
  calls each test in turn, into a private directory as `run`'s program is,
  and run on the compiler's host; each test is reported `ok`, `FAILED` with
  every failed check at its file, line and column, `STOPPED` with what it
  wrote and the trap that ended the program, or `not run`, and the status
  is 0 when every test passed, 1 otherwise and 2 for misuse, a filter that
  selects no test among it (D6364-D6366). `--filter=TEXT`,
  repeatable, runs the tests whose names contain one TEXT, `--list` names
  them and compiles nothing, and `-v` shows what a passing test wrote too.
  For another target the program is built and, with `--runner=COMMAND`,
  run as `COMMAND IMAGE`; on firmware the first failed check stops the
  image at that check, as `panic.require` does, and the runner's status is
  the run's verdict (D6367). It takes `run`'s options but `--firmware-entry`,
  which it writes, and the reports and maps written beside a program; it
  writes nothing outside its private directory. `core/fault` has its tests
  so. In a directory that holds a `landin.package`, `refine test` reads the
  project: with no MODULE it tests every module of the package that holds a
  test file, holds every import to the manifests' needs, and
  `--profile=NAME` takes a profile's settings and runner (D6374).
- `refine build [DIR]` builds a project from its `landin.package` files,
  the form [`docs/commands.md`](commands.md#the-project-manifest)
  gives: `package OWNER/NAME`, `kind program|library`, `program NAME
  MODULE`, `needs ./PATH`, `needs HOST/OWNER/NAME VERSION`, `instead`,
  `option NAME VALUE` and `profile NAME` blocks of
  `target`, `level`, `option`, `layout`, `entry`, `build-mode`, `debug` and
  `runner` settings, every line out of the form refused at its word with
  L0702 (D6369). The project is DIR's package and every package its
  `needs` reach (D6372); each is a mapped root, `--root=OWNER/NAME=DIR`,
  serving its own imports alone (D6370), and an import of a package the
  importer does not need, a phantom import, is refused with L0704 (D6371).
  A program package's programs are linked into
  `.landin/build/PROFILE/NAME`, `.exe` on Windows, and a library's modules
  are checked; `--profile=NAME` selects a profile, and options on the
  command line replace the profile's and the package's (D6373).
- `refine fetch [DIR]` fetches the remote packages a project needs,
  `HOST/OWNER/NAME` at a release tag or a commit and named `OWNER/NAME`
  (D6389), with the host's Git into the user's cache (D6393, D6394),
  choosing the highest tag of one major each package needs and refusing
  two majors, a tag and a commit, or two locations of one name with L0703
  (D6390). It writes `landin.lock`, one line per package with its commit
  and its tree's SHA-256, the same bytes for the same needs (D6391,
  D6392); `--vendor` keeps the locked trees in `vendor/`, marked by
  `vendor/locked`, which opens with refine's own line, and replaced by
staging and renaming, `vendor/` before the lock, with what was renamed
put back when a rename fails, `--check`
  verifies the lock, the trees and `vendor/` without changing them, and
  `--update` locks the newest release of each major (D6397). Git runs with
  no hook, monitor or template, in the server's SHA-1 or SHA-256 object
  format (D6394). An `instead` line in
  the project's package stands a checkout or a fork in for a remote
  package (D6396). `refine build` and `refine test` read the lock alone,
  offline, from `vendor/` or the cache, and verify every tree, refusing a
  missing, out-of-date or changed one with L0707 (D6395); the Windows
  runtime lane builds and runs a vendored project, and on Windows `refine`
  fetches and vendors from WSL.
- `refine init [--kind=program|library] OWNER/NAME [DIR]` starts a
  package: its `landin.package`, a module with a test and, for a program,
  a program that prints the module's greeting, staged in `.landin/` and
  moved into place; it writes only names that are not there and nothing
  when one is taken, a link included (D6398). `refine add` puts a `needs`
  line, local or remote (the newest release when no version is given),
  into the `landin.package` of the working directory or `--project=DIR`,
  keeping every other byte, renames the staged text
  over it and fetches, putting the old text back when the fetch fails,
  unless the file changed meanwhile (D6399). `refine tree` prints the needs a project's packages reach, as
  written and as locked, each package's once, marking cycles (D6400).
  [Starting a project](starting.md) is the newcomer's guide to them.
- `refine doc [options] [DIR]` checks every module of the project's
  package and of the packages its `needs` reach, from the lock and
  offline as `refine build` reads them, and writes static HTML into
  `.landin/doc/`: an index of the packages, a page for each package and
  one for each module at its import path, one stylesheet, no JavaScript,
  the same bytes on every host; each run writes the pages afresh, and a
  refused run leaves the previous ones (D6401). A module's page shows
  each `public` declaration as written, a routine without its body, with
  its `---` doc comment read as a small part of Markdown and its file and
  line (D6402); `fixed if` follows the root package's options, the
  `--profile=NAME` profile and the command line's `--option=NAME=VALUE`,
  and a needed package keeps its own option defaults (D6401). A doc
  reference, ``[`name`]``, ``[`module.name`]`` or
  ``[`owner/name/module`]``, resolves as the declaration's file resolves
  the name and becomes a link, a library declaration's being checked and
  shown without one; a reference that names nothing or a declaration
  that is not public is L0709, and nothing is written (D6403).
- Every request names its command. A source given without one, `refine
  program.ldn`, is refused, and the refusal writes the request out after
  the command that takes it: `refine check program.ldn`, or `compile` when
  an option only `compile` takes was given. When the first word is neither
  a `.ldn` file nor a path, the refusal also says that `refine help` lists
  the commands.
- The default target is the compiler's own host; cross-compilation names a
  `--target`. `compile`'s `--emit=asm|exe` remain compatibility spellings.
  `--root=OWNER/NAME=DIR` maps a package to its directory, so
  `import OWNER/NAME/inner` is `DIR/inner`, and a root written so serves
  that package's imports alone (D6370).
- `refine fmt source.ldn ...` rewrites each named source, or every `.ldn`
  file under a named directory, in the one layout
  [`docs/format.md`](format.md) shows, changing its space and nothing else.
  `--check` writes nothing and reports every line that is not in it, showing
  the line as the layout writes it and marking where it differs; `--stdout`
  prints one source in the layout. Rewriting retains the original read
  descriptor and updates that inode, preserving metadata and hard links. A
  save renamed over the source is never overwritten; a late name change can
  leave the old inode formatted and the original bytes at a reported recovery
  path. Concurrent writes to the same inode through another descriptor remain
  unsupported. `--check` and `--stdout` acquire no writable lease. Before it
  writes, `fmt` parses its own output and refuses, as a defect, a layout
  that no longer parses. The library
  roots, the examples and the tour's examples are kept in that layout.
- `refine fix program.ldn ...` checks a program as `check` does and
  applies every exact fix its report carries, checking again until none is
  left, so a fix a refusal hid is applied once the refusal is mended; it
  writes each changed source in place as `fmt` does, lists each fix applied
  on standard output, and reports what is left. A likely fix, a guess such
  as the nearest name to a misspelling, is never applied. `--check` writes
  nothing and fails when a fix would be applied (D1847). `--code=CODE`,
  which may be repeated, limits the fixes applied to the exact fixes of
  diagnostics with that code, so a migration off a removed form applies
  only that rewrite; the report is still the whole check's, so the fixes
  left out are still reported. A code that is unknown, retired or whose
  diagnostics never carry a fix is refused (D2186). Exact fixes today
  mend a closer that names the wrong function, an unread `mut`, an unused
  literal local and an `else` binding its block never reads, among others.
  A form the language removes is refused naming its replacement, and where
  the rewrite is mechanical the refusal carries it as its exact fix, which
  this command applies. Anonymous functions, a written `in` on a parameter,
  several names in one binding, field or atom declaration, the inline
  struct declaration and selected imports are refused so, each with its
  rewrite (D1654-D1658, D1888). An import of a library module that moved
  whole, `core/c` or `core/heap`, is refused naming the path it is at now,
  and the fix rewrites the import and nothing else (D4239).
- `refine svd --policy=POLICY.json --out-dir=DIR DEVICE.svd` reads a
  vendor's CMSIS-SVD file and a reviewed selection policy, requires the SVD
  to be the file the policy names by SHA-256, and writes a register module
  per selected peripheral, their correspondence and manifest, and the
  device description's generated `interrupts.ldn` (D555-D558). It stages
  every output privately beside its destination and reads it back before
  publishing the group through D907's shared contract, leaves unchanged files
  alone and removes what its old manifest names and it no longer makes with
  the same recovery checks, a stale file only while it is still what that
  manifest hashed: a changed one stops the run with L0531 (D1064). Output
  paths that are equal, or one below another, are refused before anything
  is prepared. [The device guide](../devices/README.md)
  describes the policy.
- `refine bindings --clang=CLANG [--sysroot=DIR] --policy=POLICY.json
  --out-dir=DIR HEADER.h ...` asks the named Clang, in an environment of
  its own, for the headers' declarations and writes the bindings a reviewed
  policy selects: Landin declarations, C adapters for the forms Landin does
  not carry natively, the header that declares them, and metadata (D820,
  D821). It binds for Linux x86-64, Linux arm64, macOS arm64 and
  freestanding Cortex-M, the last under AAPCS32's base procedure call
  standard or its VFP variant as the policy says, with Clang's own headers
  alone and adapters that allocate nothing (D935-D938).
  `--define NAME[=VALUE]` defines a macro for Clang, and
  `--system-include-dir DIR` names a root of system headers, which for
  `cortex-m0` is that of Clang's own freestanding headers; both repeat.
  It stages its four outputs and compiles the adapters before
  publishing them through the same protected-input and recovery contract as
  `refine svd`. Missing output directories are staged privately and published
  only after validation; refusal preserves any tree created there meanwhile.
  Existing output directories retain unrelated files.
  [The binding guide](../bindings/README.md)
  describes the policy; installed command help points to its generated
  reading copy, `bindings.html`.
- `refine lsp` is a language server over standard input and output;
  `--stdio` is accepted and changes nothing, since an editor's language
  client often adds it. An
  editor started with it gets diagnostics, definitions, hover types,
  formatting and quick fixes from the compiler's own stages, as
  [`docs/server.md`](server.md) describes. A build option the editor
  configures reaches the modules that declare it (D1068); an unsaved buffer
  is the file it names through a symbolic link and in a directory not yet on
  disk (D1069, D1070); watched-file changes cover a directory's removal, an
  import directory that was empty and an earlier root; and a document may
  be as large as a message carries. While a module's publication ends in a
  compiler defect, each of its open documents shows that one report at its
  first line until a publication completes (D1250), and an analysis that
  exhausts the server's stack or memory is that document's defect, with the
  session kept (D1220). The packages under `highlight/`
  start it.
- `refine explain CODE` prints [what a diagnostic code means](diagnostics.md)
  and what to change, from text the compiler carries; where an explanation's
  example is a fixture, it shows the fixture's files and report (D1230). It
  answers the citations a note carries as well:
  `refine explain [1760]` or `D275` names the construct's or decision's title,
  its document and its page on the site, and `--full` adds the construct's
  text or the decision's chosen rule. These it reads from `citations.txt` in
  the library, or under `--library=DIR`; without a readable file it names
  the path it read and what to install (L0003, D1240). A file generated
  beside other compiler sources than the compiler's own, or naming none,
  is still read, with an L0017 warning that names both (D1357).
- `refine site PROGRAM SITE` names the source line of a panic site a
  `panic_handler` received, and the check that failed, and
  `refine site PROGRAM FILE LINE COLUMN` the source position of a caller's
  three coordinates. PROGRAM is what the compilation wrote, an executable,
  a firmware image or the assembly of `--emit=asm`; the table is the
  `PROGRAM.sources.json` that `--panic-map` writes beside it, or
  `--map=FILE`. The table answers only for the build it was written with,
  whose identity the command reads from the program itself, a stripped
  executable's included, and `--dsym=FILE` holds a Darwin dSYM to the
  executable's UUID (D1292).

### Help, options and completion

- `refine --help`, or `-h`, lists commands. `refine compile --help`,
  `refine --help compile` and `refine help compile` give the same command
  help. `refine completion bash|zsh|fish` prints shell completion
  definitions from the same option catalogue.
- Shared options work before or after the command. Command-specific options
  follow it, and one written before it is refused naming the command it
  belongs to and where it goes.
- Values accept a space or `=`, repeatable options retain their order, and
  duplicate single-valued options are refused. Use `--` before literal
  operands. `@FILE` expands a bounded response file with single and double
  quotes and backslash escapes, without shell expansion.

### External commands

- `refine NAME` runs an external command when NAME is not a built-in one.
  A split command shipped with `refine` is `libexec/landin/refine-NAME`
  under the directory that holds `bin/refine`, and is looked for nowhere
  else. Any other NAME is a contributed `refine-NAME` on `PATH`, where the
  first directory that has one wins (D1384, D1484); an empty element of
  `PATH` names no directory, here or for any tool `refine` runs (D5722). Every word after NAME
  is passed to the command as written. `svd`, `bindings`, `site` and `dap`
  are split commands, `refine-svd`, `refine-bindings`, `refine-site` and
  `refine-dap`, each
  built from the same tree as `refine` and linked from the same library
  without its front end (D1383, D1543); `compiler/ada/split-commands.json`
  lists them, and the release archive and the flake ship them in
  `libexec/landin` (D1483). Each reads its own options and response files
  and answers `--help`, `--describe` and `--complete`, and takes the
  shared `--color`, `--diagnostics`, `--quiet` and `--verbose`, so a
  request written before the split means what it did (D1544). An option
  written before a split command's name is `refine`'s own, and the
  request is refused with its form, the name first (D1545).
- Before running one, `refine` asks it `refine-NAME --describe`. It
  refuses a command whose answer it cannot accept, saying what came back
  and what to do: a shipped one built from other compiler sources, a
  contributed one that claims the `L` prefix, or any that does not answer
  within ten seconds (L0695, D1387). A shipped one that the installation
  lacks is refused with L0694.
- A dispatched command finds the `refine` that ran it in `LANDIN_REFINE`,
  so a tool that calls the compiler back uses the same one (D1486).
- `refine help` lists the external commands under their own heading, and
  `refine help NAME` shows the command's own help (D1488). The completion
  scripts hand the words after NAME to `refine NAME --complete` (D1485).
- `refine explain CODE` forwards a code with another prefix, two to eight
  capital letters, to the one contributed command that claims that prefix,
  after a line saying whose explanation it is. It refuses the code when no
  command or more than one claims the prefix (D1385).

### Version and targets

- `refine version` (also `--version`) prints `refine 0.2.16` for an exact
  release checkout, or `refine dev (01234567)` for a development commit. A
  modified checkout adds `dirty`; a modified release also includes its
  commit. The release name comes from an exact numeric `v` tag,
  independently of debug or release optimization. Tracked edits anywhere in
  the checkout and untracked compiler inputs count as dirty; generated build
  outputs do not. Without Git metadata, the banner identifies the source
  digest instead. Below the library line it names the `citations.txt`
  that `refine explain` reads and says whether it can be read, then lists
  each split command `refine` was built with and where it is (D1487).
- `refine version --json` retains the full revision, compiler-input digest,
  dirty state, build mode and host triplet, with `version` set to the
  release name or `null` for development. It gives the citations file and
  the split commands as `citations` and `split_commands`. The input digest covers compiler
  sources and build policy, so a prose edit changes dirty state without
  changing that digest.
- `refine targets` lists described targets, their CPU feature levels and
  accepted debug modes, and for a firmware target the cores each level is,
  so a Cortex-M4 reads as `cortex-m0`'s `armv7e-m`; `--json` gives
  structured output, with a `cores` list of names and levels and a
  `features` list for each level. `refine targets --identify` is refused:
  only the bare `refine --identify`, a compatibility spelling from before
  the commands existed, prints the older summary of the backends, the IR,
  the targets and their levels. Use `refine targets`.

### Reports and diagnostics

- `--verbose` (or `-v`) describes the compilation request and names each
  source read, in load order; repeating it
  also traces the actual native tool argument vectors. `--quiet` (or `-q`)
  suppresses progress and retains warnings and errors.
- `--color auto|always|never` controls human diagnostic colour; `auto`
  checks standard error's terminal, `NO_COLOR` and `TERM`.
- `--diagnostics human|short|json` selects the source report, which is
  written to standard error in every format: read JSON diagnostics from
  there, as `2>report.jsonl` does, since standard output carries only what
  the command itself prints. JSON diagnostics are schema-versioned newline-delimited objects carrying
  labels, notes and fixes; line and byte-column coordinates are one-based,
  spans retain the compiler's byte offsets, and paths also carry a
  hexadecimal encoding of their original bytes. A failed tool's output is
  shown a line each, and JSON carries it as `tool_output` (D1057).
- A command whose standard output cannot be written exits with status 71,
  the host's fault, as it does when the host's resources are exhausted
  (D1061).
- A refused program gets a report with a span, a caret and a note, one per
  mistake and on the token it is about. What a mistake leaves behind is not
  reported again, and where one change of a token mends a line the report
  says which change and offers it as a fix, for each of the first sixteen
  refused lines of a routine, each judged with the lines before it mended.
  A routine the grammar reads without a mistake is read so however its
  lines are laid out, so a mistake in another routine is reported alone.
- When a refused form matches a spelling from another language, such as
  `elif`, `fn`, `x as i32`,
  `x++`, `x--`, prefix `!`, C-family comments, braces, semicolons, `*u8`,
  `&&`, `!=` or `..=`, the report names what Landin writes instead,
  and `io.println`, `io.printf`, `io.print` or `io.puts` is shown the
  `io.write_format` call that prints a value, spelt with the program's
  alias for `core/io`.
  A construct the tour describes and the enabled language omits is refused with a note
  naming the paragraph that describes it and whether the form is a recorded
  boundary, withdrawn or transferred to a successor.
  Refused leading-keyword typos point at the misspelled word and offer a
  likely respelling; a returned expression names assignment to the named
  result followed by a bare `return`. A keyword written as a name is one
  report for the file, offering a longer spelling (D1190).

### Warnings

- `check` and `compile` accept `--warnings default|all|none` and repeated
  `--warn CODE|all`, `--allow CODE|all` and `--deny CODE|all`. The baseline
  is applied first; the repeated controls then apply in their written
  order, with the last matching control winning. Only live warning codes are
  accepted. `--deny all --allow L0326` denies every warning except the
  unnecessary-`mut` warning, which it suppresses.
- Denial returns status 1 before producing artifacts; ordinary warnings
  retain status 0 and the same generated bytes. Quiet mode retains selected
  diagnostics.
- Every current warning is recommended, L0016 among them, which says a
  `--root` holds a module the library supplies instead, and L0628, which
  marks a bidirectional control character in a comment or a literal and
  shows it escaped (D1077), L0684, which marks an `else (name)` whose
  block never reads `name`, names the forms that bind nothing and offers
  the exact rewrite to `else begin` (D1261, D1341), and L0692, which marks
  a declaration that takes a predeclared type's name, `u8` or `cstring`
  (D1342), and L0693, which marks a body that ends with a value after its
  named result was assigned, `code = 0 1` (D1367), so `default` and `all`
  currently select the same warnings.
- A report made in a generic routine's instance names the instance and the
  call that made it, and how many more instances made the same report
  (D1368).
- Unnecessary local declarations produce advisories even when comments or
  layout prevent a safe automatic repair; unused signed numeric literals are
  also covered. A warning can report an observation without an edit; exact
  fixes remain available where their edits preserve meaning and comments.

### Build integration

- `refine compile --dry-run` checks and emits in memory, prints planned
  writes and tool arguments, and performs no writes or tool executions.
- `--depfile PATH` writes Make-format source dependencies after successful
  emission, its rule's target the artifact whatever `--emit` asks for,
  including observed module-search directories so import
  membership changes can cause a rebuild. Keep artifacts and reports outside
  those watched directories: creating them there changes directory
  timestamps and can cause redundant rebuilds. Paths Make cannot carry, a line
  break or one of the characters it reads specially, are refused when a
  depfile is requested (D1058). A consuming build rule must also
  track its compiler and native tool configuration.
- Build mode, optimization, specialization and debug information remain
  independent controls.

## The language

- **Wide integers.** `u128` and `i128` support literals, checked and
  wrapping arithmetic and explicit integer conversions. Both occupy 16
  bytes aligned like `u64` and pass by value within Landin only (D7659).
  A struct copy preserves both 64-bit limbs of each wide field,
  including fields inside nested structs.
  A program's quotients and remainders call a shared routine, one for
  `u128` and one for `i128`, and on 32-bit targets its checked and
  wrapped products another; x86-64, arm64
  and RV64 form a product's high word with their high multiply (D7901).

- **Forms.** Functions, aggregates and variants, block-valued control flow,
  lexical `defer` and failure-only `undo`, declared errors, failure-only
  helpers (`-> noreturn ! errors`) that can end a value-owing recovery, every loop and
  literal family, and `unchecked` regions. A program the grammar derives is
  accepted in every layout: indentation decides nothing in an accepted
  program (D1074). An inferred `if` with a numeric literal in one arm and
  a typed number in another gives the literal the other arm's width (D6303).
  A text literal may hold about a mebibyte.
- **Types and conversions.** Explicit conversion to a written type such as
  `[]u8(text)`, `utf16(units)`, which checks the units are well-formed
  UTF-16, and `[]u16(text)` (D3235), the enabled scalar conversions; a
  range subtype is refused,
  naming a distinct type and its checking function (D1661). An atom
  union may be written in place as a binding's, parameter's, return's or
  field's type. A distinct type compares wherever its base does, updates
  flags in place with `|=`, `&=` and `^=`, and has its base's zero image; a
  pointer union holds one atom and compares with it, and two or more atoms
  beside a pointer are refused (D1659). A nearer declaration of
  a predeclared type's name, `u8` or `utf8`, shadows it in type positions as
  any declaration shadows a name (D1260).
- **Measuring.** `lenof` measures a field or element path or a call's
  result, `offsetof t.field` measures where a field begins, and
  `compiler.assert` measures a declared type's size, alignment and field
  offsets. Evaluated slice operands receive origin checks and run once;
  fixed-array paths and array-literal elements remain unevaluated, and a
  measured literal's elements may be of any one type, structs included
  (D1664).
- **Failures.** `else (problem)` recovers a call in an `if` arm as anywhere
  else, and `else none` ignores the failure of a call that returns none.
  A callee selected through a type parameter's entry or a function-valued
  field keeps its error set, so `try` and `else` work there (D1091). A
  failure outside a declared error set is refused naming every atom that
  enters there, each with its module (D1200). `compiler.unreachable(where)`
  given its routine's `caller` parameter traps at the call that filled it,
  through any forwarding wrappers, in the hosted report, a selected
  handler and firmware alike (D1262).
- **Names and summaries.** `compiler.name(x)` gives the spelled name of
  the declaration `x` names and `compiler.summary(x)` the first paragraph
  of its doc comment, lines joined by single spaces, or the name when it
  has none: a routine, type, concept, binding, parameter, field or
  imported module, as constant text. An atom-typed operand answers for
  the atom it holds, at run time for a failure's `problem` whatever set
  it comes from, the library's atoms and the program's own alike, at
  about 22 bytes of Cortex-M0 code an atom of the set (D4218-D4221).
- **Matching and places.** A match's `_ (rest):` arm binds the atoms no
  other arm named, and `ptr (sink p):` consumes the matched place.
  Field bindings can take apart nested structs. Variant arms can test
  inner tags and bind writable leaves, with overlap and missing paths
  checked across arms (D7739). Destructured results are local places, and an assignment on every edge
  leaving a loop holds after it. An `inout` payload binding needs a
  writable matched value (D1085), and a loop may replace a variant beside
  the match that reads its payload (D1112). A whole array parameter or
  named array return is assigned to an array field (D1180), and a whole
  array field is passed as an `inout` array argument (D1201). An array
  literal, mixed repetition or struct construction assigned to a place reads
  the place as it was before the assignment, so `row = [row[1], row[0]]`
  swaps; it is built in a temporary only where it could observe the place
  (D1827).
- **Module values.** An inferred array, a literal or a counted repetition,
  takes its element type from its first element or repeated value whatever
  its shape, at module scope as in a body (D1664, D1947). Module arrays hold variant-bearing struct images, a
  module array or an array field of a module struct takes a call's array
  result, and a module struct may hold an array field before a slice
  field. A
  module binding of function type may be written on one line,
  `chosen: () -> (v: i32) = seven`, and an immutable module integer sizes an
  array, `[path_max]u8` (D438). If an integer fits its wide binding
  but exceeds the 64-bit count magnitude, L0300 points to the name
  in the array type. An array length, in a routine body too,
  reads an integer compiler fact and `sizeof` or `alignof` of a built-in
  scalar at the selected target's value: `[sizeof usize]u8` is `[4]u8` on
  a 32-bit target and `[8]u8` on a 64-bit one (D1321, D1340). A type
  application's fixed actual folds the same expressions, so
  `buf(compiler.word_size)` and `buf(sizeof u32)` are types (D1663). A run in a static image is
  written as one `.zero` or `.fill` where one directive writes it, and as
  repetitions no wider than 256 otherwise, so the assembly and the
  assembler's memory stay the source's size rather than the image's (D536). Before emission every
  target holds a program's images to a budget, refused as L0505: written
  images to the code model's reach, 2 GiB on x86-64, Darwin and RV64 and
  4 GiB on arm64, or to a firmware profile's flash and RAM, and zero images
  to the address space alone (D537). Every backend writes an immutable
  module-level value, a wholly zero one included, to the target's read-only
  section, flash on a firmware target and the image's read-only pages on
  Linux, macOS, FreeBSD and Windows, so a write through a pointer made from
  its address faults rather than changing it; on a hosted target an
  immutable value whose image holds an address of something else, a
  function, a pointer or a slice of other data, stays in writable storage
  for now (D3014).
- **Generics and dispatch.** Generics take fixed parameters by compile-time
  substitution, an untyped literal argument takes its parameter's type, and
  a fixed array is lent to a generic slice parameter. A generic
  signature's array bound may use an immutable module integer (D1101), and
  `t(x)` with `t` a type parameter converts to each instance's actual type,
  with that conversion's checks (D1100). A routine's error set may be one of
  its type formals, `! failure_type`, which a call deduces from an argument
  as any formal and which a function type or a struct's field may write too
  (D4278). An instance may hold a smaller instance of its own template
  from its actuals, so an optional value written as a generic struct with
  a variant part nests, `optional(optional(i64))`, laid out as the struct
  written by hand at every depth (D7879, D7880). Concepts carry a
  whole-program record of their conformances. Generic calls pass only the evidence
  their checked bodies use; direct and `any C` dispatch share table storage
  only when their layouts and entries match, and an `any C` call no
  conformance of C answers builds as a trap no value reaches. An `any C`
  itself satisfies C and every concept C refines, so a generic routine can
  take it and call each entry through its table (D492), and it converts to
  an `any` of each concept C builds on, keeping its data pointer and
  taking that concept's table for the same type on every target (D1949,
  D1968). A conformance may
  hand the entries its list does not name to a field, or a routine's
  result, `through` it, its table holding a routine the compiler makes for
  each (D1363), and an entry is called through a concrete type's name,
  `box.count(b)`, by the one conformance of that type that declares it
  (D1364). This includes calls through a scalar name. With `core/bits`
  imported, `u32.reverse_bytes(word)` reaches its provider directly.
  If the entry can fail, the caller must propagate its errors with
  `try` or handle them with `else`.
- **Pointers and slices** get local origin, borrow, `escaping`,
  `escaping into` (D445), `from` and consume checks. A view no name holds
  is in use until what took it is done, a `for` loop's source and a view
  passed as an argument among them (D1084), whether given by value or lent
  `inout` or `sink`, and an `any` call's receiver too (D5658). A result `from held p` is what
  `p` holds, read out of an element, and lends no view of `p`; the
  library's `get`, `last`, `pop` and `next_entry` say so, and its inserts
  keep what they are given `escaping into` the container (D1369). A view
  holds the field it was taken of and not its neighbours, so two handles
  over different fields of one state are in use together; an element or
  a step through a pointer stands for its field, and a record that holds
  a reference into itself lends its reference-holding fields together
  (D1371).
- **Modules.** Directory modules have file-local imports, aliases, typed
  global options and ordered roots; a module is imported whole, and a
  selected import is refused with the whole import and qualified uses as its
  fix (D1658). Option names collide with
  ordinary declarations/imports only in their declaring module; unrelated
  modules may reuse the spelling in the ordinary namespace. Static Linux
  checking includes an available implicit startup module before configuration.
  A `public mut` binding named `module.name` is assigned, updated,
  addressed, matched and given to a `sink` as its plain name is, and
  `offsetof` measures a
  qualified struct's field.
  Your own modules are
  found under the roots given with `--root` [1480]; an import whose first
  directory holds no source while a later root holds the module is refused
  naming both (D563).
- **Hardware.** D227's memory model supplies scalar atomics, volatile
  accesses and barriers, each atomic fenced only as its ordering asks on
  every backend (D499), and D228 packed register images with checked
  encoded fields. Cache maintenance for DMA is `core/cache`'s provider,
  never a builtin (D970).
- **Assembly operands.** A block carries integers at `general` or a named
  integer register on every target with registers, and on x86-64, arm64 and
  RV64, and on a Cortex-M whose description has FPv5-D16, `f32` and `f64`
  at `float` or a named float register, a declared callee-saved float
  register saved by its routine (D630). A Cortex-M with no float unit
  refuses a float operand as its boundary. A block's text is held to its
  rules behind any margin of blanks or tabs, and an ordinary block defines
  neither a label nor a symbol (D1054); on x86-64 the straight-line rule
  reads past instruction prefixes (D1117). An ordinary RV64 or RV32 block's
  text may name `zero`, x0, as a source and as a destination, though no
  operand may be placed there (D1320).
- **Stacks.** D450's stack builtins, `compiler.stack_prepare` and
  `compiler.stack_switch`, run on every target with a native backend. On
  Cortex-M0 a prepared stack runs on the process stack pointer, and an
  interrupt in a fibre runs its handler on the main one (D460, D461).
  Synthetic-32 refuses both builtins, where the program reaches them
  (D564): a module that offers a switch nothing calls is admitted.
- **Stack limits.** In a program that prepares a stack, every routine checks
  its frame against the current stack's limit in its prologue and traps
  D451's fifth panic kind, `stack_exhausted`, at its own site before it
  writes below the stack, at any depth. A switch carries each stack's limit,
  which stands a margin above its base for the handler (D471, D472). A
  selected handler that does not fit that margin, or whose calls the
  compiler cannot measure, is refused when the program is compiled (D474).
  A frame larger than the stack pointer's value is past the limit
  (D1111). On Xtensa a routine's outgoing argument area is part of its
  frame, so the stack pointer moves only in the prologue and the check, the
  build report and the stack report count the area (D1110), and a double
  exception records its PC from DEPC. A program that prepares no stack has
  no check. The limit is the running
  thread's own: ELF thread storage on Linux and FreeBSD, a pthread key's
  slot read directly on Darwin (D497, D506). Off Linux the default report
  claims a latch before it uses the one report stack, so two threads
  failing at once write one line (D498, D507).
- **Thread storage.** `link(thread) mut cell: T` gives every thread its own
  zeroed instance of a module binding: ELF local-exec thread storage on
  Linux and FreeBSD, which a static Linux program's start lays itself and
  `--link=libc` leaves to the C library, Darwin's thread-local variables,
  and ordinary module storage on Cortex-M0 (D496, D504); x86-64 reads and
  writes an instance through one `%fs`-relative operand. `hosted/system`
  keeps each thread's last errno and last signal so, and a handle from
  `system.new()` records into the calling thread's (D503, D509).
  platform/linux lays the block a new thread's `clone` takes (D504).
  An instance's address stored in a module binding without
  `link(thread)` is refused (D772).
- **Fibres on Cortex-M0.** On the retained Cortex-M0 profile a consumer of
  `core/fibre`'s round of turns, two fibres on 1,472-byte stacks cut from
  fixed module storage, fits with its painted peaks and D461's exception
  frame, and the Cortex-M lane reports its flash, static RAM, backing and
  verdict at every profile (D470).
- **Stack reports.** `--stack-report=PATH` writes, for every emitted routine
  on each of those targets, its frame, its own stack and the deepest stack
  of the call graph it can close, and names each foreign call, recursion,
  runtime helper and stack-moving assembly that opens it (D447, D467,
  D468). Its `frame_bytes` and `stack_bytes` are the build report's
  figures of the same names
  ([the compiler guide](../compiler/ada/README.md#the-build-report)). A
  call through `any`, a generic's table or a function value is counted as
  reaching every routine of the program it could call, so a fibre's task
  has a depth to size its stack from wherever nothing foreign is reached
  (D570).

`compiler/tests/constructs.matrix` records every normative construct's
state, targets and evidence, and `check.py` refuses a stale or unexplained
row.

## The library

The standard library comes with `refine`: `core`, `numeric`, `strings`,
`hosted` and `platform` are found beside the executable. [The library overview](library.md)
introduces each module, and the site's
[library reference](https://www.701.dev/library.html) is generated from it,
the public signatures and their doc comments, with module browsing, search,
source links and examples taken directly from runtime fixtures.

### `core`

The shared `core/*` modules take arena and pool allocators and a failure
injector as arguments, as providers. Everything may import a `core`
module, and no `core` module is in an import cycle or reaches half of
`core` through its imports, which `check.py` holds (D5060).

- **Memory and containers.** Raw memory, vectors, inline-prefix spill lists,
  maps, trees, strided multidimensional views over slices, and sorting by ordering evidence or by a comparison given a
  context. A pool grows a block within its slot. Containers share
  construction and release names, and vectors, spill lists and maps lend
  writable slots with `at` alongside copying `get`. Maps use 16-byte
  buckets and hold at most 2^32 entries (D6653). A map lends a key's
  slot inserting the key with a given item when it is absent (D4441), and
  appends its entries to a list, which the sorts then order (D4442).
  `vec.append_bytes`,
  `text.append` and `text.format` accept the container's own bytes
  (D1122); `core/mem`'s `reserve_admit_copy` is the growth that copies them
  before the old block is released. An arena is an ordinary
  allocator, not syntax (D212). A zone is a bump allocator that grows
  by taking blocks from another allocator. `zone.reset` gives its
  allocations back through the handle (D2449), and a lifetime nested in a
  region's takes one, since a free into a region gives nothing back
  (D2531). `mem.allocate_copy` keeps lent bytes as a `[]mut u8` in the
  caller's allocator (D2532).
- **Comparison.** The comparison concepts are a module of their own,
  `core/cmp`, with library-supplied evidence for integer keys and ordering,
  Boolean and byte slice keys, UTF-8 keys and ordering, and `f32` and
  `f64` ordering by IEEE 754's totalOrder (D2815). Every shipped hash is
  SipHash-1-3 keyed by a seed, and a map hashes under the seed it is made
  with: a hosted program draws one from its entropy, and firmware gives
  one (D1360).
- **Text.** Byte-oriented and validated text. Positions over `utf8` step
  a whole scalar and keep its byte offset, and searches for text or a
  scalar return where the match begins, so the parts around it are
  zero-copy `utf8` views of the source (D945, D946). Beside them are a
  prefix and a suffix test, the last occurrence, a count of occurrences
  without overlap, byte searches over `[]u8` (D3114) and byte equality
  beside text's (D4443); trimming Unicode's
  White_Space, which `core/text` holds as 25 scalars the Unicode generator
  checks, or a named scalar (D3115); and `for` walks over the parts
  between a separator, the fields between spaces and the lines, each part
  a span of the source (D3116). `text.ascii_folded` folds one ASCII
  letter at a time. `core/text/html` escapes bytes for HTML text and
  double-quoted attributes. `core/text/paths` joins slash-separated byte paths
  in caller storage, either preserving the spelling or reducing dot
  segments. It can also take the directory part and trim a path for
  display. For arbitrary bytes, including malformed
  text, `core/text/locations` indexes line starts in caller storage and
  resolves offsets through EOF to byte columns and line extents.
  `core/text/scanning` checks one UTF-8 scalar at an arbitrary byte
  offset, interns byte strings in caller storage with stable ids and
  computes optimal string alignment distance between byte strings.
  A scalar encodes into
  a caller's buffer whole or not at all (D947). A builder over a caller's
  buffer, or one an allocator grows, takes bytes, scalars, text, host
  strings, decimals of every integer width and hexadecimal, aligned in a
  field, parts joined by a separator, a text with each occurrence
  replaced or repeated, and a text quoted as a Landin literal spells it,
  which reads back as the text (D3117, D3118); it lends the room past
  its bytes for a read to fill, as a list does (D4440). A `utf8_builder` takes only text, scalars and numbers, so it
  always holds UTF-8 and lends it as one `utf8` view with no scan (D948).
  `compiler.utf8_unvalidated` makes such a view of bytes valid by
  construction, admitted only inside `unchecked` (D949), and
  `compiler.utf16_unvalidated` one of UTF-16 code units (D3235).
  `text.format` fills a template's placeholders with any value that has
  `formattable` evidence, checked against its values when it runs, each
  `{}` or Rust's `{:spec}`: fill, alignment, sign, `#`, zero padding, a
  width in scalars, precision and a radix or exponent kind, which a
  conformance reads through `text.placeholder` (D2758, D2759).
  `io.write_format` writes one to a file in a single call, through a
  128-byte store on its own stack that goes out whenever it fills, so a
  value of any length is printed on every target (D527). Floats are
  written as the shortest text that reads back, spelled as a Landin
  literal, by Ryu's method from 620 bytes of tables (D2754, D2755), or
  rounded once to places after the point or the first digit, byte for
  byte C's `printf` (D2756), and are parsed rounded once, an `f32` at its
  own width, every `f32` checked exhaustively (D2757). Every width parses
  back from bytes, in decimal or in any radix from 2 to 36 with the
  prefix that names 16, 8 or 2, checked against Python at every width,
  prefix and radix, and a `bool` parses from `true` or `false` (D3119);
  no locale is consulted. Comparing without case by A to Z alone, for an
  image without `strings/unicode`, is here too; text a person wrote is
  compared by `strings/unicode`'s full folding.
- **Bytes.** Byte slices copy, with overlap allowed either way, fill,
  compare and search with their lengths checked.
- **Failures and panics.** Bulk cleanup, panic dispatch, the
  `any`-dispatched `core/diag.log` and a phrase for a person for every
  library failure atom, which begins the atom's doc comment and which
  `compiler.summary` gives, as it does for a program's own atoms (D4280).
  A closed set of named values, such
  as a diagnostic's severity, is an atom set.
- **Serial lines.** `core/line` holds a UART line's settings, rate, data
  bits, parity and stop bits, and computes the divisor a PL011, an STM32
  USART or an Espressif UART is set to, refusing an unreachable rate, one
  more than two percent out, or a frame, with shared atoms and nothing
  written; it reads no register and runs on every target (D955, D956).
  The derived driver and every board port's serial module program their
  line through it. The STM32H753, ESP32, ESP32-S3 and ESP32-C5 change line
  during their runs over their tty bridges, a rate change and two frame
  changes each and two refusals, with the payload echoed; the Picos and the
  ESP32-C3 stay at their probehive bridge's fixed 115200 8N1, their line
  code checked by arithmetic and the derived driver's emulator register
  images only (D957-D964).
- **Random numbers.** `core/random` is a deterministic generator,
  xoshiro256**, seeded from a fixed seed or from entropy, which draws the
  same sequence on every target, Cortex-M0 included. It draws unbiased
  integers below a bound or between two ends, floats in [0, 1), picks,
  samples without replacement, weighted choices, bytes, shuffles, and
  standard normal and exponential values, and `jump` gives threads or
  fibres separate streams from one seed (D3054-D3057).
- **Mathematics.** `core/math` has the functions of C's `<math.h>` that
  most programs use, each generic over `f32` and `f64`: roots, `hypot` and
  `fma`, exponentials, logarithms and powers, the trigonometric and
  hyperbolic functions and their inverses, `erf`, `erfc`, `gamma` and
  `log_gamma`, rounding, remainders, classification and the
  representation, the constants and each width's facts. It is written in Landin, from msun,
  so a result is the same on every target, Cortex-M0's soft float
  included; the square root and `fma` are the float unit's instructions
  where there is one (D2551, D2552), as `compiler.square_root` and
  `compiler.fused_multiply_add`, each of which a backend selects as one
  instruction and which `speed` copies into a loop that calls `math.sqrt`
  or `math.fma` on a hosted target (D3195-D3197, D5140). `fma_each`
  fuses whole arrays, one vector instruction from `x86-64-v3` and on
  arm64 and an exact emulation in SSE2 below `x86-64-v3` (D5174, D5175).
  The `f32` sine, cosine and tangent reduce and evaluate in integers,
  then round once to `f32`. On x86-64, arm64 and RV64 a single multiply
  supplies each high word at `speed`. No double soft float enters an
  `f32` program through these routines (D4155, D4820). Each routine's error
  bound is checked against MPFR tables on every target. For each
  one-argument `f32` routine, a host measures the error on every input
  and records the code it checked. The gate reports whether that record
  is current (D2553, D2874).
- **Command-line arguments.** `core/args` reads a command line against
  a table the program declares as values: short and long options with
  `--name=value` and `--name value`, clustered and counted flags, `--`
  ending the options, values read as unsigned, signed or float numbers or
  checked text, or kept as the host string a path wants, required
  arguments and defaults, requirements and conflicts between explicitly
  given arguments, positional arguments with one trailing list, and
  commands that nest. It writes the usage line and the help, and refuses
  an argument naming it and what was expected (D3094-D3096, D6300). It
  parses any list of byte slices and allocates only from the caller's
  allocator, so a test or a firmware console uses it too; on Cortex-M0 a
  small table parses in a 21.9 KB image at `size/auto`, but the refusal's
  words and the usage line do not fit beside it, nor does the parser at
  `none/off` (D3097). The examples read their arguments through it.
  Values from the environment or a configuration file, and shell
  completions, are not covered.
- **Dates and time zones.** `core/date` has dates, times of day,
  date-times and moments with their offset from UTC on ISO 8601's
  proleptic Gregorian calendar from year -999,999 to 999,999, in integer
  arithmetic with no allocation: day numbers, weekdays and ISO weeks,
  days, months and years added with the day kept or made the month's last,
  spans of `core/time` added, calendar periods, and the wall clock seen at
  an offset (D6424, D6425). It reads and writes ISO 8601's dates, times,
  date-times, offsets and durations and RFC 3339's timestamps, refusing
  with the atom that says why (D6426, D6427). `core/date/tz` reads a time
  zone from a TZif file of the IANA database, versions 1 to 4, from the
  caller's bytes without copying them, or from a POSIX TZ rule alone, and
  gives the offset, daylight saving time and name at a moment, the next
  change, and the moments a local time a zone shows twice or never names,
  as Python's `fold` does; the program reads the file, and nothing is
  read from the system (D6428-D6430). The `date-*-oracle` fixtures check
  every day of years 1 to 9999 against Python's `datetime`, 402 texts
  against its `fromisoformat` and twenty-two zones from 1800 to 2100 against
  its `zoneinfo`; `runtime/library-shared-date` runs on Cortex-M0.
  Locale-formatted dates, calendars other than the Gregorian, and leap
  seconds are not covered.
- **Structured logging.** `core/log` provides operational structured
  logging with zero ambient global state over its own `log.handler`
  concept (`enabled`, `emit`), separate from `core/diag.log`'s
  source-positioned diagnostics (D6484). It defines five ordered levels
  (`trace`, `debug`, `info`, `warn`, `error`) plus `off` thresholds and
  ASCII case-insensitive parsing; typed key-value fields (`str`,
  `utf8_str`, `int`, `uint`, `hex`, `flag`, `float`); optional
  `time.wall_time` stamps formatted via `core/date` as UTC RFC 3339
  truncated to milliseconds for years 0000–9999, ISO 8601 expanded-year
  moments outside 0000–9999 within `core/date`'s range, and decimal Unix
  seconds beyond it (`emit_now` queries `time.wall_clock` only when
  enabled); `key_value` (logfmt) and `json_lines` (RFC 8259) formatters
  that preserve valid UTF-8 and replace malformed or truncated UTF-8
  bytes with `\ufffd`; caller-supplied `stream_sink` (512-byte stack line
  cap, failing `io.io_failed` on overflow), zero-allocation `buffer_sink`
  with overflow rollback and saturating counters, fixed-capacity
  structured `memory_sink` with documented truncation caps and saturating
  drop counter, and `discard`; and zero-allocation `filtered`, `scoped`,
  fail-fast `tee` and `erased` adapters. `runtime/library-shared-log`
  exercises zero-allocation firmware logging on Cortex-M0 and
  `runtime/log-structured` exercises hosted sinks, formats and adapters.
- **Images.** [`core/png`](library.md#corepng) reads and writes
  non-interlaced 8-bit grayscale and RGB images, with or without alpha.
  Callers supply the byte stride and all storage. `runtime/codec-png`
  checks all five filters against libpng pixels, and
  `runtime/library-shared-png` checks the header on Cortex-M0.
  [`core/bmp`](library.md#corebmp) reads both row orders of 24-bit
  uncompressed BMP and writes bottom-up files. [`core/jpeg`](library.md#corejpeg)
  decodes single-scan baseline grayscale and YCbCr images and encodes
  grayscale and 4:4:4. [`core/qoi`](library.md#coreqoi) reads and writes
  lossless RGB and RGBA. [`core/pixels`](library.md#corepixels) crops,
  resizes by nearest neighbor and converts between gray and RGB with
  optional straight alpha.
  [`core/graphics`](library.md#coregraphics) replays polygons, rectangular
  clips, isolated layers, masks and images into straight RGBA8 rows.
  Whole-pixel fills and inset strokes draw directly into clipped rows.
  `runtime/graphics` compares them with even-odd polygon replay and
  checks full and strip replay against PNG references.
  `runtime/library-shared-graphics` draws a clipped triangle.
  [`core/display`](library.md#coredisplay) packs dirty rectangles into
  caller-sized monochrome, grayscale or RGB565 strips. The caller releases
  each strip after transfer. A device can fill or blend a solid colour
  into the strip, with software fallback for declined operations.
  Monochrome spans and rectangles can set or clear packed bits directly.
  `runtime/library-shared-display` checks clipped bits, both paint paths and early
  reuse. It compares the updated panel with a full redraw.
  [`core/window`](library.md#corewindow) describes software surfaces and
  input events, modifier bits, buttons, one-shot wakes and a frame callback
  with borrowed native handles and messages. [Linux X11](library.md#hostedx11)
  runs that loop with libc and the optional Xlib adapter. The GUI owns
  input methods. Separate AppKit and Canvas 2D adapters present caller-owned
  pixels. `runtime/library-shared-window` checks clipping and short storage.
  [The window example](../examples/window/README.md) compares both loop
  modes with headless output. Its [Worker adapter](../examples/window/README.md#worker-graphics)
  draws opaque RGBA8 frames with WebGPU or WebGL 2, falls back to
  Canvas 2D and repaints after context loss. Only WebGPU exposes compute.
  The [coverage matrix](../examples/gpu/README.md#graphics-and-compute-coverage)
  separates compilation, software runs and physical acceleration by target.
  The optional [GPU examples](../examples/gpu/README.md) draw and read back
  an offscreen textured quad on Linux x86-64 through wgpu-native and Vulkan.
  A clipped tile draws to both a resizable surface and a capture on
  macOS Metal, Linux Vulkan and OpenGL, and Windows Direct3D 12.
  Only the Metal run used hardware acceleration.
  The [windowless compute example](../examples/gpu/README.md#windowless-compute)
  keeps a vector on one device across transform and reduction calls.
  The same Landin dispatches run on Metal, Vulkan and browser WebGPU,
  with explicit transfers, queue waits and a separate CPU implementation.
  [Optional native kernels](../examples/gpu/README.md#matrix-products-and-image-resizing)
  multiply dense binary32 matrices and resize RGBA8 images on Metal
  and Vulkan. Both accept padded rows. CPU defaults are unchanged.
  An optional [Metal binding](../examples/gpu/README.md#direct-metal-buffer-exchange)
  fills a range of a native peer's shared buffer on the same device and
  waits for completion before the peer reads it.
  [`core/glyphs`](library.md#coreglyphs) looks up Unicode scalars in a
  precomputed table and draws scaled masks into RGBA8, RGB565 or one-bit
  images and strips. `runtime/library-shared-glyphs` checks all three.
  Its bundled 5 by 7 bitmap alphabet covers printable ASCII and a replacement
  diamond. `runtime/library-shared-glyphs-bitmap` checks that all 96 cells
  render differently.
- **Compression.** [`core/compress`](library.md#corecompress) streams raw
  DEFLATE, zlib and gzip through `core/io`. The encoder emits fixed
  Huffman blocks. The decoder accepts stored, fixed and dynamic blocks,
  checks wrapper checksums and shares one output limit across gzip
  members. For zlib the declared window sets the history requirement
  (256 to 32768 bytes). `runtime/codec-compress` exercises short transfers and malformed
  streams. `runtime/library-shared-compress` exercises the encoder without
  the decoder's 32 KiB history.
  [`hosted/frames`](library.md#hostedframes) streams Zstandard and LZ4
  through their C libraries. [The live test](../compiler/tests/frames.sh)
  cross-reads both formats with their command-line tools.
- **ZIP archives.** [`core/zip`](library.md#corezip) writes stored ZIP32
  entries and reads stored and deflated entries into caller buffers.
  `runtime/codec-zip` checks Python archives, CRCs, duplicate names,
  empty files, truncated input and expansion limits.
- **Serialization.** `core/data` has the `data.reader` and
  `data.writer` concepts a format satisfies with its own functions, so
  one function written over them reads or writes any format with no
  table between them, and an `any data.reader` where a program wants
  dispatch at run time (D6505). Immediate mode streams with no storage;
  retained mode reads into a `data.tree` over node and byte slices the
  caller gives, found by key in any order, read back through a
  `data.cursor` and written to any writer (D6506); `data.copy` converts
  format to format. A record writer can check for repeated keys with
  `data.begin_names`, `index_name` and `finish_names` in the same storage.
  A refusing reader says where, by byte and, for a
  format with lines, line and column (D6507). `runtime/data-serdes` runs
  both modes over a JSON and a MessagePack of its own on hosted targets,
  and `runtime/library-shared-data` and `runtime/library-shared-data-tree`
  one mode each on Cortex-M0. The library supplies `core/json`,
  `core/cbor` and `core/msgpack`. All three read and write the shared
  value types, subject to the [format limits](library.md).
  JSON checks UTF-8 and surrogate pairs and uses `core/text` for floats.
  Its [document reader](library.md#corejson) can require unique object
  names, bound nesting and retain exact number spellings.
  Its [lossy text writer](library.md#corejson) escapes each invalid byte
  as `\ufffd`. The ordinary and ASCII writers refuse malformed
  UTF-8. The ASCII writer escapes every non-ASCII scalar.
  `core/yaml` sends plain-text block mappings and sequences to a
  `data.writer` and reports the position of unsupported syntax.
  `core/protobuf` reads and writes wire fields and lets a relay preserve
  unknown fields byte for byte without a schema compiler.
  CBOR accepts indefinite lengths. MessagePack exposes extension payloads.
  `core/toml` reads and writes TOML 1.0 with pull events and retained
  tables. A retained cursor and a record writer support `data.copy`.
  Dates and times project to text. `core/csv` streams RFC 4180 rows with
  configurable delimiters and retains each row as a list of text fields.
  `runtime/codec-cross` checks both streaming and retained conversion.
- **XML 1.0.** `core/data/xml` implements XML 1.0 (Fifth Edition) and
  Namespaces in XML 1.0 with zero heap allocation (D6565): an immediate
  pull-parser (`xml.parse`, `xml.next`) and streaming writer
  (`xml.write_over`, `xml.copy_events`) with exact `data.position`
  error reporting, a retained caller-storage DOM tree
  (`xml.document_over`, `xml.read_document`, `xml.write_document`)
  preserving elements, attributes, namespaces, mixed content, ordered
  duplicate children, CDATA, comments and processing instructions, and
  an optional projection into `core/data`'s `data.reader` and
  `data.writer` concepts (`xml.data_cursor`, `xml.data_writer`) for
  data-oriented XML. `xml.fault` identifies the reason and position of
  a parser refusal, including individual XML declaration errors and
  invalid name characters. `xml.parse_raw_utf8` checks all characters
  before reading names without namespace processing.
  `runtime/data-xml` exercises W3C well-formedness
  and refusal cases, streaming and DOM round-trips, CMSIS-SVD parsing
  and `core/data` projection; `runtime/library-shared-xml` exercises
  immediate streaming and refusal reporting on Cortex-M0.
- **Big numbers.** `core/big` has integers and rationals of any size over
  the caller's allocator, and `core/big/limbs` the natural numbers in
  caller-supplied slices of limbs beneath them, which allocates nothing.
  A limb, `limbs.limb`, is as wide as the target's word: a `u64` on
  x86-64, arm64 and RV64 and a `u32` on the 32-bit firmware targets, whose
  code and images are as they were (D2594, D5337). A destination may be one
  of the operands. `big.quotient_truncating` gives just the quotient rounded
  toward zero, often from the leading limbs alone (D6590). The routines
  that loop keep their temporaries, so an arena holds them (D2595, D2596).
  Multiplication is schoolbook,
  Karatsuba and Toom-3 by size on hosted targets, from 40 and 150 limbs
  of 64 bits (D5338), and schoolbook alone on
  firmware, and division Knuth's Algorithm D, with Burnikel and Ziegler's
  recursion from 48 limbs on hosted targets, where decimal text splits
  by shifts and powers of five from 30 limbs on x86-64 and 20 elsewhere
  (D6591) and
  Algorithm D shifts neither operand, a quotient of one limb taking one
  pass (D5269); a 64-bit limb's products take the target's high multiply
  and its quotients by one limb a reciprocal (D5341); `big.add_product`
  and `big.subtract_product` add or take off a product by one limb in one
  pass (D5339); the
  greatest common divisor uses Lehmer's steps on a 126-bit window
  with 64-bit limbs (D6591), and a power modulo an odd
  modulus of two limbs or more is taken in Montgomery's form over a
  sliding window on hosted targets (D4860); the integers add powers,
  roots, the greatest common divisor, modular inverse and power, two's
  complement bit operations (D2599), signed byte conversion in either
  byte order (`big.set_signed_bytes`, `big.write_signed_bytes`) and
  decimal and hex text, which
  `big.read_decimal` and `big.read_hex` also read into the caller's limbs
  without allocating (D5061). A mistake in the program, as a zero divisor is, stops it,
  and what a caller can foresee fails (D2597). A conversion to a float
  rounds once, to nearest with ties to even (D2598), and a rational is
  always in lowest terms (D2600). The `big-*` fixtures check every
  routine against Python's integers and fractions on every target.
- **Hashes and key derivation.** Five freestanding modules stream bytes
  into caller-owned state. `core/sha2` implements SHA-256 and SHA-512,
  `core/sha3` all four SHA-3 digests and SHAKE128 and SHAKE256, and
  `core/blake3` unkeyed hashing with extendable output. `core/hmac` and
  `core/hkdf` use either SHA-2 width. HMAC verifies full tags with
  `mem.equal_constant_time`. A zeroed or consumed hash or MAC state
  traps on update or finalization, and each state has a wipe for one
  abandoned before finalization. Runtime fixtures scan the stack each
  public entry that handles a secret leaves on every target for unwiped
  copies of it (on RV32, Ed25519 signing at none/off is a recorded lane
  limit). See the [examples](library.md#coresha2)
  and [verification limits](crypto-verification.md).
- **Board cryptography.** [Explicit providers](library.md#corecryptoport)
  select SHA-256, caller-key HMAC-SHA-256, AES block encryption, integer
  multiplication and P-256 point checks. The [physical results](crypto-verification.md#board-peripherals)
  identify the hardware and fallback paths. On the ESP32-S3, C3 and C5
  they include the dedicated HMAC engine with a public test key in
  eFuse.
- **TLS streams.** [core/tls](library.md#coretls) connects and accepts
  server-authenticated TLS 1.3 over caller-supplied readers and writers.
  Both roles require fresh entropy and one agreed ALPN protocol. The
  profile uses X25519, Ed25519 and SHA-256. Both roles prefer
  ChaCha20-Poly1305 and support AES-128-GCM.
  The stream distinguishes authenticated closure from transport EOF.
- **Certificates.** [core/x509](library.md#corex509) checks bounded
  Ed25519 v3 chains against a supplied anchor, clock, TLS role and DNS
  name. [hosted/trust](library.md#hostedtrust) checks anchor membership
  in plain system PEM bundles. No revocation or path discovery.
  The [verification example fits in 32 KiB of flash](measurement.md#certificate-verification-and-tls-on-firmware)
  on the Cortex-M corpus maps at `size` and `speed`, and on the RV32
  maps at `speed`.
- **Key exchange and signatures.** [`core/curve25519`](library.md#corecurve25519)
  implements X25519 and pure Ed25519, including public key derivation,
  signing and verification. Key exchange and signing run in constant
  time; verification handles only public values and runs in variable
  time, checking the cofactorless equation (D7942). On Cortex-M0 and
  RV32 each primitive's image is within 1.3 times Monocypher's flash,
  and the curve fixtures claim 32 KiB images at `size` and `speed`
  only. See the [checks and limits](crypto-verification.md#curve25519).
- **Authenticated encryption.** [`core/chacha`](library.md#corechacha)
  implements ChaCha20-Poly1305 and [`core/gcm`](library.md#coregcm)
  implements AES-GCM at all three key sizes. Both use a 12-byte nonce
  and check the full 16-byte tag before writing plaintext. Cortex-M,
  RV32, Xtensa and WebAssembly have 32-bit kernels of their own: bitsliced AES on two
  blocks at a time, GHASH from 32-bit multiplies, and ChaCha in scalar
  words beside ten 13-bit Poly1305 limbs.
- **Secret data.** `core/bits` provides `ct_eq`, `ct_lt` and `ct_select` for
  unsigned 32-bit words. `core/mem.zero_explicit` clears a mutable byte
  slice with volatile stores. On x86-64, arm64 and Cortex-M the crypto
  routines also clear their frames and scratch registers on ordinary
  returns, including errors ([scope](decisions/D7297.md)).
  The [verification contract](crypto-verification.md)
  describes the checks and their limits: the IR audits, timing judged
  against a declared plan on Linux x86-64 and arm64 and counted in cycles
  on every board port (D7197), and a check of
  the emitted code of every crypto routine at every CPU level of all
  fourteen targets, WebAssembly included, that no branch, address,
  division, shift count, unknown call or variable-latency multiply is fed
  by a secret.
- **Bits and byte order.** `core/bits` has the bit operations of `u8`,
  `u16`, `u32` and `u64`, written from shifts and masks so every target
  gives the same answer; integers in either byte order and LEB128 read
  from and written to the caller's bytes; and union, intersection,
  difference and emptiness of a set of flags [0730]. The `u8` and `u16`
  operations are checked on every input, and the `u32` and `u64` ones
  against Python's integers on every target. `core/big` and `core/random`
  use its operations instead of private copies.
- **Atomic cells.** `core/atomic` holds a `u8`, `u16`, `u32` or `u64` in a
  cell whose operations carry their orderings in their names, with a
  relaxed family and the single writer's `sole_add`, a load and a store,
  on every target. Cortex-M0 refuses a `u64` cell and a read-modify-write
  where the program uses it, naming `sole_add` and the critical section
  (D500, D510, D511); RV32 refuses a `u64` cell at both levels and a
  read-modify-write at `rv32imc`, naming `rv32imac`, which admits it, the
  one checking rule a level decides (D690, D691).

### Providers

An allocator or an I/O provider is reached through a handle passed by
value over state its caller declares, so a program and its logger write
through one handle, and a region allocates beside its parent while both are
live; the checker ties neither up, and any lock is the provider's own
business. Each one has a caller-backed fake; the fakes of a system's
providers are `core/io/fake`'s, each named for what it fakes.

| concept | what it does | its fake |
| --- | --- | --- |
| reader, writer, file | caller-backed I/O; a streaming log needs only a writer; `read_all` reads a stream to its end into a builder (D4440); `write_text` writes a UTF-8 value's bytes directly (D6302); `write_format` writes a template and its values in one call, a buffered writer gathers many writes in a caller's buffer until it is flushed, and a line reader lends each line until the next read | the memory world |
| process | lends standard input beside standard output and error, the arguments and the name the program was run by, `argv[0]` (D2536) | the memory world, named by `memory_named` |
| directories | lists a directory through a buffer its caller supplies, lending each name until the next read, and makes and removes directories and files | the memory world |
| environment | lends the read-only environment | an environment over data |
| programs | starts a program by its path with the arguments and environment its parent builds, in the parent's working directory or another (D2534), each standard stream inherited, discarded or piped; reads its output and errors together while it runs, and waits for it to exit with a code or be ended by a signal; `find_program` finds a name on a `PATH` value as a shell does (D2535) | scripted programs, each in a directory |
| clocks, in `core/time` | a monotonic clock with sleeping and a wall clock, with time in nanoseconds in a `u64` and no floating point; on Linux the clock is read through the vDSO the auxiliary vector names, falling back to the system call | `fake.clock`, a manual clock |
| entropy | the system's entropy | `fake.entropy`, scripted entropy |
| [Key-value storage](library.md#coreiokv) | exclusive transactions over seven 4 KiB blocks, two snapshots, a [hosted file adapter](library.md#hosteddisk) and NOR flash with erase counts | [write and flush interruptions, disk reopen](../compiler/tests/fixtures/runtime/kv-recovery/main.ldn), [flash model](../compiler/tests/fixtures/runtime/flash-recovery/main.ldn) |
| [SQL](library.md#hostedsql) with [SQLite](library.md#hostedsqlite), [PostgreSQL](library.md#hostedpostgres) or [ODBC](library.md#hostedodbc) | prepared statements, copied parameters and columns, transactions, direct SQLite integer scans and lock contention, PostgreSQL verified TLS and cancellation, and ODBC capabilities and SQLSTATE | [SQLite](../compiler/tests/sqlite.sh), [PostgreSQL](../compiler/tests/postgres.sh) and [two ODBC drivers](../compiler/tests/odbc.sh) on Linux x86-64 |
| [CouchDB](library.md#hostedcouchdb) | document creation, lookup, revision-checked replacement and deletion, Mango bookmarks over HTTP | [temporary single-node database](../compiler/tests/couchdb.sh) on Linux x86-64 |
| [MongoDB](library.md#hostedmongodb) | BSON, single-document writes and batched reads through the optional MongoDB C driver | [Standalone and sharded collection](../compiler/tests/mongodb.py) on Linux x86-64 |
| [Tracing and metrics](library.md#hostedtelemetry), in `hosted/telemetry` | W3C traceparent version 00, correlated `core/log` fields and single-record OTLP/HTTP JSON export | [two processes](../compiler/tests/fixtures/runtime/telemetry/main.ldn), label limits, bounded storage and loss counts when the collector is unavailable |
| [Unary RPC](library.md#hostedrpc), in `hosted/rpc` | typed Protocol Buffers over HTTP/2, static and DNS discovery, client deadlines and cancellation | [two loopback servers](../compiler/tests/fixtures/runtime/rpc-services/main.ldn) on Linux and macOS, membership changes and no automatic replay after a lost reply |
| [HTTP/2](library.md#hostedhttp2), in `hosted/http2` | TLS negotiation, HPACK, eight concurrent streams and per-stream and connection flow control | both roles against hyper-h2, stalled streams and malformed frames |
| [HTTPS](library.md#hostedhttps), in `hosted/https` | HTTP/1.1 over TLS 1.3, DNS name verification, one origin per client connection and sequential reuse | blocking and event providers against OpenSSL and GnuTLS |
| [HTTP/1.1](library.md#hostedhttp), in `hosted/http` | client and server on connected streams, pipelining, keep-alive, fixed-length, chunked and close-delimited bodies, bounded heads, strict framing checks, method and path routing, streaming multipart uploads, WebSocket server upgrades and bounded server-sent events | `io.memory` with short reads and writes, [streaming fixture](../compiler/tests/fixtures/runtime/http-socket/main.ldn) for frame checks and enqueue during flush, [Firefox peer](../compiler/tests/http/browser.py) for fragmentation, controls and event replay |
| Classical CAN, in [`core/can`](library.md#corecan) | A device concept for standard and extended frames, acceptance filters, controller state and restart. | Two simulated nodes exercise arbitration, retry, filtering and recovery after injected bus-off. Physical bus comparison remains open. |
| Bluetooth LE, in [`core/ble`](library.md#coreble) | Scan legacy advertising reports and subscribe to a characteristic by 16-bit UUID over a supplied ATT bearer. | Controller replay and a [BlueZ software peer](../compiler/tests/ble/README.md) exercise disconnect and resubscription with changed handles. |
| USB serial, in `core/cdc` | Full-speed enumeration, configuration and CDC ACM line controls. A [Pico RAM console](../environments/boards/rp2040/README.md#usb-console) echoes bulk packets on Linux across a reconnect. | Control replay covers truncated descriptors, interrupted writes, invalid requests and bus reset. |
| freestanding Ethernet, in `core/net/ethernet` | One pair of stations sends and receives UDP over unfragmented IPv4 in caller-owned Ethernet II frames. ARP resolves a neighbour, DHCPv4 acquires a lease and an active TCP opener retains one segment of up to 256 bytes. | The Pico exchanges UDP frames over UART. A hosted peer checks lease expiry, stream retransmission, duplicate delivery and sequence wrap. |
| network, in `core/net` | TCP and UDP over IPv4 and IPv6 that listen, accept, connect, send and receive, blocking the thread over `hosted/blocking` and letting other fibres run over `hosted/events`; address values read from and written to their text, an IPv6 address's zone among it, `fe80::1%eth0`, which the hosted providers turn into the interface's number and back (D581); time limits whose passing is an atom, a connection's own among them (D580); a connection read and written as a file, a line reader and a buffered writer among them; a host name resolved to its addresses by the system's resolver, or from `/etc/hosts` and the name servers of `/etc/resolv.conf` by a static Linux program itself (D3075), and a connection by name that tries each address in turn (D3076); socket options set and read back, address and port reuse, keepalive and its spans, buffer sizes, broadcast, IPv6 only, hop limits and linger among them, with multicast groups joined and left (D3074); Unix-domain sockets at a path, streams on every hosted system and datagrams on all but Windows (D3077) | `fake.network`, loopback addresses in the caller's buffers, with names from a hosts file's text, options kept and read back, Unix-domain paths and multicast groups (D3078), whose calls take turns where they would wait when it is given a `fibre.turns`, beside a `fake.clock` whose sleepers it waits for (D483, D493) |
| file system | opening with options, appending and exclusive creation among them, and a directory opened as a file refused as `io.is_a_directory`; renaming that replaces a taken name in one step; a status of size, kind, modification time, a read-only flag and whether a file is executable (D2535); read-only files, synchronizing, truncation, reading and writing at an offset; temporary files created exclusively under names drawn from entropy; the working directory's path | `fake.volume`, over the caller's nodes |
| terminals | detection and size, plus [hosted/lineedit](library.md#hostedlineedit) for interactive UTF-8 editing, searchable history and Tab completion on native hosts | `fake.terminals` for detection and size, a POSIX pseudo-terminal for editing |
| signals, in `core/io/signal` | the signals a server cares about, delivered as events: `signals` refines `fibre.turns`, so only a provider whose fibres take turns delivers them, and a fibre waits for the next one as for a receive (D477, D482) | `fake.signals`, those a test raises, on Cortex-M0 too |

The clocks, entropy, network, file system and terminals sit outside
`world`. A write to a peer that has gone is an error atom, since a hosted
process ignores SIGPIPE and gives its children the default back.

### `numeric`

The numerical methods, and the complex and fixed-point numbers they
use, are `numeric/*` (D4340), available on every target `core` serves.
Their storage is the caller's and their scratch a passed allocator or
buffer, as `core`'s is.

- **Special functions.** `numeric/special` has the incomplete gamma and
  beta functions and their inverses, `log_beta`, `digamma`, the inverse
  error functions, the exponential integral and the Bessel functions J,
  Y, I and K of real order, each generic over `f32` and `f64` and
  computed at `f64`, ported from Boost.Math, each routine's error stated
  and checked against Arb or MPFR on every target (D3295-D3304).
- **Complex numbers.** `numeric/complex` has `complex.number(f32)` and
  `complex.number(f64)`, a struct of a `real` and an `imaginary` part, and
  named routines generic over both: the arithmetic, the conjugate and the
  projection, magnitude, angle and polar form, `exp`, `log`, `pow` and
  `sqrt`, and the trigonometric and hyperbolic functions and their
  inverses (D2634). Infinities, NaN, signed zeros and branch cuts follow
  C's Annex G (D2635). Nothing is ported: each routine is written from the
  mathematics and published methods (D2637). Each routine's error is
  stated for each part and checked against MPC on every target the gate
  runs (D2636): `tan` and `tanh` within 2.3 units at `f64`, from one
  `expm1` and a cosine squared beside its poles through
  `math.reduce_half_pi` (D3816), and `pow` within 3.5 of the larger part
  whatever |w·log z|, its logarithm taken to twice the precision (D3817);
  at `f32` these three round the `f64` result once. On Cortex-M0 the arithmetic, `sqrt`, `atan` and `atanh` fit
  at `f32`; the larger functions pass 32 KiB and run on the Cortex-M7
  emulator lane instead.
- **Reduced precision.** `numeric/reduced` stores binary16 and bfloat16 in
  distinct two-byte types. Widen explicitly to compute in `f32` and round
  once from `f64` when storing a result (D7679). On arm64 and from
  `x86-64-v3` binary16 converts with the float unit's instructions,
  `compiler.widen_half` and `compiler.narrow_half`, and a widened NaN is
  the unit's, quieted with its sign and payload; there a bfloat16 widens by
  a shift, its NaN quieted the same way, and on every x86-64 and arm64
  level it rounds from an `f32`'s bits (D7981, D7982).
- **Fixed and decimal scales.** `numeric/scaled` stores 64-bit units at a
  binary or decimal scale that is part of the type. Values of different
  scales do not mix. Multiplying, dividing and rescaling name the
  destination scale and rounding mode, round the exact 128-bit result
  once and fail with a declared overflow (D7759).
- **Fixed point.** `numeric/fractional` has the Q15 and Q31 fractions
  firmware signal processing uses on a core without a float unit,
  `fractional.q15` and `fractional.q31`, distinct integers whose routines
  are generic over both (D3375): saturating arithmetic, rounded once with a
  tie upward and never trapping (D3376), conversion to and from `f32` and
  `f64`, the square root, the reciprocal, `exp` and `log`, the last three
  as a fraction and a power of two (D3378), `sin`, `cos`, `tan`, `atan`
  and `atan2` in half-turns (D3377), and dot products and FIR filters that
  sum exactly (D3379). A q15 result of a one-argument function is
  correctly rounded, checked against MPFR for every input, `atan2`'s is
  within 0.501 units, and a q31 one is within the units its doc comment
  states, from 0.9 to 3.4, all of them in 32-bit integers (D3380). On
  Cortex-M0 a q15 sine takes about a quarter of soft float's
  instructions; firmware workloads at q15, q31 and soft-float f32 time
  the same signal work and trigonometry on every board (D3381).
- **Fourier transforms.** `numeric/fourier` transforms complex data of any
  length in place, forward and inverse, the inverse divided by n,
  through a plan made once in storage the caller gives and used with work
  space the caller gives (D3818): Stockham's mixed-radix passes where the
  length's prime factors are at most 31 and Bluestein's method otherwise,
  from tables whose angles are reduced exactly in whole numbers, so that
  the relative error grows with log n (D3819). On x86-64 and arm64 the
  passes of radix 4 and 2 run on the real and imaginary parts apart, as
  arrays of the level's vector registers, with the scalar passes' bits
  (D5266). Real data are transformed
  into half their spectrum and back, and both kinds in two dimensions
  (D3820); the cosine transforms of types II and III are scaled as FFTW's
  (D3821); and real sequences are convolved and correlated directly or by
  transform (D3822). In Q15 and Q31 a power-of-two length is transformed
  in place, each pass halving its results with one rounding (D3823).
  Fixtures hold every transform against a direct one summed to twice
  f64's precision, within 1.5 units of the last place times log2 n, and the
  fixed-point one within 0.5·log2 n + 1 units, on every target; firmware
  workloads time a 256-point transform at q15 and q31 on every board
  (D3824). Transforms in more than two dimensions, wavelets,
  the other cosine and sine transforms and number-theoretic transforms
  are not covered.
- **Dense vectors and matrices.** `numeric/dense` has `dense.vector` and
  `dense.matrix`, views over the caller's storage generic over `f32` and
  `f64`, with a step for rows and one for columns, so either layout, a
  transpose and a block are views of the same storage (D2694-D2697); the
  element-wise operations, reductions and norms; and the BLAS's three
  levels on them, plane rotations, matrix-vector products and rank-one
  updates, symmetric and triangular products and solves, symmetric rank-k
  updates, and the matrix product, packed into the caller's scratch and
  blocked for the cache (D2700). Nothing allocates and nothing is ported
  (D2702). The reference BLAS's test programs, translated, hold every test
  ratio under their threshold of 16 at both widths on every hosted target
  and on the Cortex-M7 and Xtensa emulators; past 32 KiB, they are image
  limits on Cortex-M0 and RV32. Every step of the product is a fused
  multiply-add, and its depth is cut the same way by every kernel, so
  the product's bits are the same on every target, at every level and
  with the vector kernels off (D5177). Where refine holds an array in a
  vector register, the kernel keeps its sums in them: twelve, two arrays
  of rows by six columns of `[4]f64` or `[8]f32`, at `x86-64-v3`, and
  sixteen, four by four of `[2]f64` or `[4]f32`, on arm64. The x86-64
  baseline keeps eight, two by four, and emulates `fma_each` exactly
  and slowly. Every other target runs the scalar 4 by 2 kernel, as
  does any target with `--option=library_kernels=false` (D4980, D4981, D5177).
  The `f64` product at n=1000 takes 1.5 times OpenBLAS's time on an
  arm64 core, 1.3 times on an x86-64 core at
  `x86-64-v3`, and over a hundred times at x86-64's baseline (D2703,
  D4981, D5177).
  Matrix multiplication, triangular solves and LU, Cholesky and QR
  factorizations default to one thread. Their `_threaded` forms take
  a worker provider. On hosted systems `hosted/workers` runs shares on
  stacks the caller lends, joining before the next panel.
  On the products stand LAPACK's linear equations and least squares,
  blocked over the matrix product (D3455, D3458): LU with partial
  pivoting, Cholesky, the symmetric indefinite LDLᵀ with Bunch and
  Kaufman's pivoting, QR by Householder reflections with and without
  column pivoting and the complete orthogonal factorization, with their
  solves for many right-hand sides, determinants, inverses and condition
  estimates by Higham's 1-norm estimator (D3459); least squares of full
  rank and minimum-norm solutions of any rank (D3463); and general and
  positive definite tridiagonal systems (D3462). A singular or indefinite
  matrix fails with `dense.singular` or `dense.not_positive_definite`
  (D3456), and work space is the caller's scratch (D3457). LAPACK's own
  test programs for these families, translated over its matrix generator,
  hold every ratio under 20 at both widths on every hosted target and on
  the Cortex-M7 and Xtensa emulators (D3465); at n=1000 each factorization
  takes eight to ten times LAPACK's time over OpenBLAS on one core, about
  the product's own ratio (D3466). On those stand the eigenvalues and
  singular values (D3636): the symmetric eigenproblem by tridiagonal
  reduction from either triangle, the root-free and implicit QL and QR
  iterations and divide and conquer, its vector driver dividing and
  conquering when the scratch holds it (D3638); the singular value
  decomposition by bidiagonal reduction and Demmel and Kahan's QR, thin
  or full by its views, with the pseudo-inverse and the rank at NumPy's
  cut-off (D3639); and the general eigenproblem by balancing, Hessenberg
  reduction and the real Schur form, the double-shift QR or for blocks of
  75 and more the multishift QR with aggressive early deflation, its
  eigenvalues `numeric/complex`'s numbers and its eigenvectors on request,
  right, left or both (D3640). An iteration past its bound fails with
  `dense.not_converged` (D3637). On them the exponential by Higham's
  scaling and squaring (D3641) and the principal square root by his real
  Schur method, which fails with `dense.no_square_root` where no real
  one exists (D3642). LAPACK's `TESTING/EIG` programs for the three
  paths, translated over its generators, hold every ratio under 20 at
  both widths but the symmetric value comparisons at the larger orders
  added, under `sep.in`'s 50, on every hosted target and on the
  Cortex-M7 and Xtensa emulators (D3643); at n=1000 the drivers take 3.8
  to 11.3 times LAPACK's time over OpenBLAS on one core (D3644). Banded
  and packed storage beyond tridiagonal, equilibration, refinement,
  factorization updates, generalized and banded eigenproblems, selecting
  eigenvalues by range, reordering a Schur form, other functions of a
  matrix and complex elements are not covered.
- **Functions of one variable.** `numeric/calculus` finds a root in a
  bracket by bisection, Brent's method or Newton's kept within it, failing
  `calculus.not_bracketed` when the bracket keeps its sign (D3678); a
  minimum in an interval by golden section or Brent's method (D3679); the
  derivative by Ridders' extrapolation (D3680); and the integral by any
  order of Gauss–Legendre rule, or adaptively by QUADPACK's Gauss–Kronrod
  method over finite, half-infinite and infinite intervals in the caller's
  scratch, saying when it did not reach its tolerance (D3681). The function
  is a function value given a context, and every result counts the
  evaluations it took (D3677). `numeric/polynomial` holds polynomials as
  slices of coefficients with their arithmetic, derivatives and integrals
  (D3682), every root as `numeric/complex`'s numbers by the Aberth–Ehrlich
  iteration (D3683), and Chebyshev series fitted to a function, with their
  derivatives and integrals (D3684). `numeric/interpolation` interpolates
  tabulated data linearly, by the barycentric polynomial, at Chebyshev
  points among others (D3686), and by natural, clamped and not-a-knot
  cubic splines and the monotone cubic, all evaluated as their slopes
  (D3685). Each routine is generic over `f32` and `f64`, and test
  problems with known answers hold each to its stated tolerance with its
  evaluations, the same on every target; the method fixtures are past
  Cortex-M0's 32 KiB and run on the Cortex-M7 lane, the modules' small
  consumers on Cortex-M0 (D3687). Cubature in several dimensions, rational
  and minimax approximation and symbolic differentiation are not covered.
- **Audio.** [`numeric/audio`](library.md#numericaudio) reads integer PCM WAV
  blocks into f32 channels for filtering and linearly resamples them
  with integer phase across input and output boundaries. It mixes bounded
  mono blocks with per-voice gain and schedules MIDI channel messages at
  sample frames, preserving the order of simultaneous messages.
- **Filters.** `numeric/filter` writes ten window shapes, from rectangular
  to Kaiser's, symmetric for a filter's taps or periodic for spectral
  analysis, with Kaiser's beta and tap count for an attenuation (D3825,
  D3827, D3828). It filters
  a block by an FIR filter's taps or by an IIR filter given as a cascade
  of second-order sections in direct form II transposed, the caller's
  state carrying the signal across blocks, and gives the frequency
  response of either at a frequency (D3830, D3833). It designs lowpass, highpass,
  bandpass and bandstop filters two ways: FIR by the window method, as
  scipy.signal.firwin does, and Butterworth of any order by the bilinear
  transform, as second-order sections each of unit gain at its reference
  frequency (D3829, D3831). A frequency is a fraction of the Nyquist
  frequency, from 0 to 1 (D3826). The same sections run in Q15 and Q31 over `numeric/fractional`,
  each section's coefficients scaled by a power of two and its products
  summed exactly and rounded once, so the result is the same bits on
  every target; the Q15 and Q31 FIR filter is `fractional.fir` (D3832). Each
  float routine is generic over `f32` and `f64`, nothing allocates, and
  the fixtures hold windows, designed taps and sections, filter outputs
  and responses against scipy's on every target, and the fractional
  sections against exact integer references (D3834); a mistaken operand
  stops the program at the call (D3835). Adaptive filters, the other
  IIR families, Chebyshev, elliptic and Bessel, FIR design by the
  Parks–McClellan method or by least squares, and filters in more than
  one dimension are not covered.
- **Optimization.** `numeric/optimize` finds the least value of a function
  of many variables by BFGS with its whole inverse Hessian, by the
  limited-memory BFGS of Byrd, Lu, Nocedal and Zhu, which keeps the
  variables within bounds (D3760), by nonlinear conjugate gradients with
  Fletcher–Reeves's, Polak–Ribière's or Hager–Zhang's beta (D3761), each
  with a line search for the strong Wolfe conditions of at most 40
  evaluations (D3759), and by Nelder and Mead's simplex search with Gao
  and Han's coefficients, which needs no derivatives (D3762). The least
  sum of squares is by Gauss–Newton's method with a line search or by
  Levenberg and Marquardt's with Nielsen's damping and Moré's scaling
  (D3763); a system of nonlinear equations by Newton's method with a line
  search or by Powell's hybrid method, a dogleg with Broyden's updates
  (D3764); and a linear program, the least of cᵀx over x >= 0 with rows at
  most, equal to or at least their bounds, by the two-phase simplex
  method, which does not cycle (D3765). The function writes its gradient
  or Jacobian when the argument for it is not empty, NLopt's convention,
  and forward or central differences stand in for one it does not have
  (D3757). No method fails: each says whether it `converged`, `stalled`
  or reached its `limit`, and counts its function
  evaluations, the differences' included; a linear program ends
  `optimal`, `infeasible`, `unbounded` or at its limit of pivots (D3758).
  It is one module, each routine generic over `f32` and `f64`, with work
  space the caller's scratch (D3756). The methods are held run by run to
  the 35 test problems of Moré, Garbow and Hillstrom, with how each
  ended, the minimum it reached and its evaluations; the fixtures are
  past Cortex-M0's 32 KiB and run on the Cortex-M7 and Xtensa lanes, the
  module's small consumer on Cortex-M0 (D3766). For smooth inequalities,
  `inequalities` uses an augmented Lagrangian with caller-supplied
  derivatives. It counts iterations against its limit and returns the
  last point and nonnegative multipliers. Convergence requires feasibility,
  stationarity and complementarity within tolerance. Nonlinear equality
  constraints, integer and mixed-integer programming, global and
  stochastic methods, automatic differentiation, and conic and
  semidefinite programming are not covered.
- **Differential equations.** `numeric/ode` solves initial value problems
  of a system given as a function value over slices with a context, its
  state advanced in place in the caller's scratch (D3776): by a stepper
  the caller advances, or `ode.solve` to the end with the state written at
  the caller's times, each result saying why it stopped and the steps,
  rejections and evaluations it spent (D3777). The adaptive methods are
  Bogacki and Shampine's 3(2) and Dormand and Prince's 5(4) explicit
  pairs with dense output, taking exactly SciPy's steps (D3778), and for
  stiff systems Rodas5P over `numeric/dense`'s LU, its Jacobian the caller's
  or by differences (D3779). `ode.solve_until` stops at the first sign
  change of an event function, located on the dense output by
  `calculus.next_root`, Brent's method a step at a time (D3780).
  `ode.fixed_step` takes equal steps of five explicit Runge–Kutta methods
  and `ode.symplectic` of Störmer–Verlet or Forest–Ruth for separable
  mechanics (D3781). Robertson's and van der Pol's stiff problems,
  Kepler's orbit and others with known solutions hold each method within
  a stated number of tolerances, every count recorded, on every target at
  f64 and f32 (D3782). Boundary value problems, delay, stochastic and
  differential-algebraic equations are not covered.
- **Partial differential equations.** `numeric/pde` turns a scalar field
  that diffuses, is carried by a flow and has sources into a sparse
  system over `numeric/sparse`, assembled term by term into the caller's
  arrays (D3916): by finite differences on structured grids of one to
  three dimensions, each node standing for the box halfway to its
  neighbours, a node of fixed value held and the diffusion's matrix
  symmetric (D3917), or by finite volumes on unstructured meshes of
  polygons or polyhedra in OpenFOAM's form, points, faces, owners and
  neighbours, its geometry computed as OpenFOAM's (D3918). The diffusion
  is corrected for faces askew to the lines between cell centres,
  over-relaxed as Jasak gives it, the correction from the field's
  gradient assembled again from each solution (D3919); the gradient is by least
  squares or Gauss's theorem (D3920); convection is upwind or central
  (D3921); boundaries take a fixed value or a fixed normal gradient. Time
  is stepped by the theta method, implicit Euler or Crank–Nicolson, or by
  `numeric/ode`'s methods through the system's rate (D3922). Manufactured
  solutions converge at each scheme's order on grids and on skewed
  meshes of triangles, quadrilaterals, hexahedra and prisms (D3923).
  Mesh generation and mesh files, finite elements, pressure–velocity
  coupling, turbulence models, adaptive refinement and parallel
  decomposition are not covered.
- **Statistics and probability.** Two modules: `numeric/distribution` for
  what a family's parameters determine and `numeric/statistics` for what
  data determine (D3852). `numeric/distribution` has the uniform, normal,
  log-normal, exponential, gamma, chi-squared, beta, Student's t, F and
  Weibull families, each with its density and log-density (D3839), its
  distribution function from below and from above, and the quantiles of
  both, found in each tail directly (D3841); the densities of large shapes
  take Loader's saddle-point form (D3840), and a rounded argument is
  corrected to first order (D3842). The binomial, Poisson, geometric and
  negative binomial families have masses in that form, tails by
  `numeric/special`'s functions and searched quantiles over `u64` counts,
  with `distribution.no_count` where a count does not exist (D3843). The
  multivariate normal has its density and draws from its covariance's
  Cholesky factor (D3844). Every family draws from `core/random`'s
  generator at f64 by a published method, the same values from a seed on
  every target (D3845). Each routine computes at f64 for both widths and
  rounds once, and a parameter outside its domain gives NaN (D3853).
  `numeric/dataframe` reads nullable integer and real cells from CSV,
  filters by a nullable boolean column, joins integer keys and computes
  counts and weighted means by group in caller storage.
  [`numeric/plots`](library.md#numericplots) draws labelled lines and
  histograms from nullable real columns. Nulls break lines and count as
  missing in histograms.
  [hosted/python](library.md#hostedpython) exchanges nullable signed
  64-bit and binary64 columns with a Python process. The
  [pipe test](../compiler/tests/python_columns.py) runs in the native CLI
  tests in the compiler-checks and release lanes. It checks a fixed byte
  vector, both numeric widths and rejection of every truncated prefix.
  `numeric/statistics` has streaming and two-pass moments and covariances in
  accumulators whose empty value is `zeroed` (D3836), with SciPy's edge
  values and adjusted skewness and kurtosis (D3837). It computes weighted
  means and central sums through the fourth power, skipping zero weights.
  Type-7 quantiles take sorted data or sort a copy in caller scratch.
  Quantiles and histograms follow NumPy (D3838). Tests include the one-sample, paired,
  pooled and Welch t-tests and the chi-squared tests of fit and of
  independence, held to SciPy's definitions at 40 digits (D3846); the
  Mann–Whitney, Wilcoxon, Kruskal–Wallis and Spearman rank tests in the
  caller's scratch (D3847), with SciPy's asymptotic p-values and
  Mann–Whitney's exact one (D3848); the Kolmogorov–Smirnov tests of one
  sample, exact for its size, with their distributions public (D3849),
  and of two samples, exact up to 10,000 values each (D3851); and
  least-squares regression by Householder QR with standard errors, R² and
  F, beside the straight line through pairs (D3850). The exact
  small-sample distributions of the Wilcoxon, Kruskal–Wallis and Spearman
  statistics, the multivariate normal's distribution function and F with
  infinite degrees are
  not covered.
- **Learning from data.** `numeric/learn` takes samples by features as a
  `numeric/dense` matrix, classes counted from 0, generic over `f32` and
  `f64`, with every model and all work space the caller's. It has the
  standard, min-max, max-abs and robust scalings; k-fold and stratified
  k-fold assignments, a drawn permutation and a split into training and
  test sets; accuracy, the confusion counts, the mean squared error and
  the coefficient of determination; k-means by Lloyd's iterations with
  k-means++ seeding from `core/random`'s generator; principal components
  by the singular value decomposition, with their variances and the
  projection onto them; a k-d tree with the k nearest samples and those
  within a radius, equal to a brute-force search, and the neighbours'
  majority class and mean target; least squares by pivoted QR, ridge
  regression by Cholesky and logistic regression, binary and
  multinomial, by Newton's method; Gaussian and categorical naive Bayes
  with their log-posteriors; and CART classification and regression
  trees by Gini's impurity, the entropy or the squared error, under
  limits of depth and node size. Each is written from its published
  method and held to scikit-learn 1.8.0's results on the Iris, Wine,
  Airfoil Self-Noise and Zoo datasets of the UCI repository, fetched by
  hash, on every target: folds, labels, predicted classes and trees
  exactly, fitted numbers within 2^-40 relative at f64 and 2^-11 at f32.
  Neural networks, support vector machines, forests, boosting and other
  ensembles, Gaussian mixtures, kernel methods, reinforcement learning,
  the lasso and elastic net, shuffled stratified folds and distances
  other than the Euclidean are not covered.
- **Sparse matrices and solvers.** `numeric/sparse` has
  `sparse.matrix`, a view over the caller's `starts`, `indices` and
  `values` generic over `f32` and `f64`, compressed by rows or by columns
  with sorted indices, its transpose a view of the same arrays; the form
  by columns is the one sparse direct factorizations take (D3656). A
  matrix is built from triplets by two counting sorts, duplicates summed
  and stored zeros kept (D3657). The products with `numeric/dense`'s vectors
  and matrices and the triangular solves take its triangles and diagonals
  (D3658). Two matrices by columns give a sparse product. Natural-order
  Cholesky reads the upper triangle by columns and returns a lower factor
  by columns, with structural fill. Both operations can count the result
  slots before the caller supplies storage. The preconditioners are
  Jacobi, symmetric Gauss–Seidel and the
  zero-fill incomplete Cholesky and LU, which keep the matrix's pattern
  and fail with `dense.singular` or `dense.not_positive_definite` (D3659).
  Conjugate gradients, BiCGSTAB and restarted GMRES stop on the true
  residual relative to the right-hand side's and report their iterations, residual and
  outcome rather than failing (D3660, D3662); BiCGSTAB starts again when
  its residual turns orthogonal to its shadow (D3661). Nothing allocates,
  and work space is the caller's scratch (D3656). Eleven matrices of the
  SuiteSparse collection, fetched by hash, are solved to a residual of
  1e-8 on every hosted target, the first of them on the Cortex-M7 and
  Xtensa emulators, each case bounded a tenth over its recorded iterations
  (D3663); Cortex-M0 solves a Poisson problem at `f32`, a fixture per
  solver within its 32 KiB at `size` (D3664). Fill-reducing
  orderings, algebraic multigrid, eigensolvers, block and hierarchical
  formats, incomplete factorizations with fill and
  complex elements are not covered.
- **Small vectors, rotations and transforms.** `numeric/geometry` has
  vectors and matrices of two, three and four elements as plain structs
  over `f32` and `f64`, each routine named for its size, `add3`,
  `inverse4` (D3475); a matrix is its columns and multiplies a vector on
  the right (D3476). On them are the element-wise arithmetic, dot and
  cross products, lengths and normalization, interpolation, the
  transpose, products, determinants and inverses; rotations of the plane,
  and of space as matrices, quaternions and an axis and angle, with the
  conversions between them, each giving one canonical answer, and the
  rotation between two directions (D3477); spherical and normalized
  linear interpolation (D3478); rigid and affine transforms with their
  composition, inverses and 4×4 matrices; and a perspective projection to
  depth [0, 1], its far plane at infinity if wanted (D3479). Nothing
  allocates, nothing is rescaled against overflow, and only an exact zero
  length or determinant is refused (D3480). Each routine states its error
  in units of epsilon, and the `geometry-*` fixtures hold the identities those
  bounds imply, a rotation's inverse its transpose and a quaternion's
  round trips among them, on every target the gate runs (D3481).
  On Cortex-M0 a program using every routine but those that take or
  give an angle fits at `f32` at every profile, and at `f64` at the size and speed
  profiles; the angles' sine and cosine take a program past 32 KiB
  (D3482). Computational geometry, dual quaternions, Euler angles and
  camera models beyond the perspective projection are not covered.

### `strings`

Unicode, the character encodings, the locales and regular expressions are
`strings/*` (D4800), available on every target `core` serves and written
over `core/text`, whose `utf8` they read and write.

- **Unicode text.** `strings/unicode` follows Unicode 18.0.0, its tables
  generated from a pinned copy of the Unicode Character Database: a
  scalar's general category, Script, Script_Extensions, combining class
  and six binary properties;
  simple case mappings and the default full upper, lower, title and
  folded case of a text, with final sigma, and Turkish, Azerbaijani and
  Lithuanian's tailorings for a `strings/locale` locale (D3258); equality, a
  prefix and a suffix without case by full folding with no buffer, and
  the canonical caseless match, checked against the database over every
  scalar and against every NormalizationTest line (D3120); the NFC,
  NFD, NFKC and NFKD normalization forms; and UAX #29's default grapheme
  cluster, word and sentence boundaries, as positions or as walks a `for`
  loop takes. UAX #14 line breaks distinguish optional wraps from required
  breaks. `collate_in` compares Latin text by letter, accent and case with
  Spanish, Swedish and Turkish tailorings and a common order elsewhere.
  It is written in Landin and allocates nothing: a routine
  that writes appends to a `text.utf8_builder`, whole or not at all.
  Hosted fixtures run Unicode's full normalization and break conformance
  files. Firmware checks a sample of the scalars. An image links only the
  tables its routines reach, which stay in flash; NFKC and NFKD alone do
  not fit Cortex-M0's 32 KiB profile. The Latin profile covers selected
  locale rules, leaving full Unicode collation outside its scope.
- **Wire formats and identifiers.** `strings/base64` and `strings/hex`
  implement strict RFC 4648 codecs. `strings/uuid` reads and writes RFC
  9562 UUIDs and generates v4 and v7 with caller providers. `strings/url`
  parses and resolves RFC 3986 references, normalizes absolute URIs and
  percent-encodes and decodes bytes. All four run on firmware.
- **Character encodings.** `strings/encoding` converts between `utf8` and
  the 40 encodings the WHATWG Encoding Standard names, by its algorithms:
  UTF-8, UTF-16BE and UTF-16LE, the 28 single-byte encodings, GBK,
  gb18030, Big5, EUC-JP, ISO-2022-JP, Shift_JIS, EUC-KR, replacement and
  x-user-defined. A decoder takes its input in pieces cut anywhere and
  either replaces bytes not in the encoding with U+FFFD or refuses them;
  an encoder either writes a scalar the encoding cannot hold as an HTML
  numeric character reference or refuses it. Each encoding is a value,
  and the Chinese, Japanese and Korean ones are submodules, so a program
  carries only the tables of the encodings it names; a program names its
  encoding, since nothing finds one by a label. The module also converts between `utf8` and
  `utf16`, the language's UTF-16 text, and a program can make an
  encoding of its own from its own steps. It is written in Landin and
  allocates nothing: every call writes whole or not at all. The tables
  are generated from ICU's mapping tables and Unicode's ISO 8859-16
  table, so Big5, EUC-KR, EUC-JP's JIS X 0212, KOI8-U, windows-874,
  windows-1253, windows-1255, windows-1256 and windows-1257 map some byte
  sequences otherwise than the standard, each of them listed; every
  two-byte input and every scalar of each encoding is checked against an
  independent reading of the standard's algorithms with those
  differences, and the web-platform-tests' ISO-2022-JP and gb18030
  decoder cases pass. Firmware
  runs UTF-8, UTF-16 and the single-byte encodings on Cortex-M0; the
  Chinese, Japanese and Korean tables are tens of kilobytes each.
- **Locales.** `strings/locale` holds the 105 modern-coverage locales of
  CLDR 49 as values, generated from a pinned copy of CLDR, each a
  function a program links only when it names it, so a firmware image
  that writes German carries German alone: 31,100 bytes on Cortex-M0 at
  `size/auto`, which RV32's 32 KiB does not hold (D3255, D3256). A locale is
  passed, never global (D1955). It writes numbers plainly, as percents,
  in scientific notation and compact short and long, in the locale's
  digits, separators, grouping and signs, through a template's `{}` with
  its width, precision, `+`, `0` and `e`, and gives a number's plural
  category by CLDR's rules; every row of CLDR's own decimal test data
  and every plural sample it lists pass on every hosted target (D3257).
  `choose` picks the locale that fits a BCP 47 identifier, and
  `hosted/system`'s `preferred_locale` reads the user's from the
  environment on POSIX systems and from Windows (D3259, D3260).
  Currencies, units and ordinal plurals are not covered. The Latin
  comparison in `strings/unicode` accepts this module's locales.
- **Regular expressions.** `strings/regex` compiles a pattern when the
  program runs, with the caller's allocator, and searches `utf8` in time
  linear in the text: the syntax and leftmost-first meaning of Rust's
  `regex` crate, without backreferences and look-around, with groups,
  walks over every match and replacement from a template. A Pike VM, a
  lazy DFA, a one-pass DFA and a literal prefilter are chosen per
  pattern. With library kernels on x86-64 and arm64, automatic selection
  can also scan separated runs of ASCII ranges directly. The `lean` options link none
  of Unicode's tables, and `smallest` options the Pike VM alone. A
  program of one pattern and one search is still about 113 KB of Thumb
  code at `size/auto` with `smallest`, past the 32 KiB Cortex-M0
  profile, a third of it the container routines instantiated once per
  item type, so firmware runs it on the Cortex-M7 corpus lane. It passes the 897
  cases of the `regex` crate's test suite that it can state and the
  crate's three Greek script examples. Both Script (`\p{Greek}`) and
  Script_Extensions (`\p{scx:Hira}`) work in character classes.

### `hosted` and `platform`

- `hosted/app` runs a fallible callback with the blocking host and heap
  handles and turns its outcome into a status for `main`. It reports a
  failure using the failed atom's summary (D6301).
- `hosted/thread/lock` is a lock that waits through the system's wait on
  an address, beside the flag that a thread has started, and `hosted/heap`
  keeps its size classes behind it once one has (D501, D502, D513).
  `hosted/heap` says the bytes it holds for live blocks, their peak, the
  bytes it has mapped that hold no block, and the process's peak resident
  size as the system counts it (D2533, D5378). It keeps a freed large
  block's pages for reuse, at most eight runs and 32 MiB, which a later
  block or a growing mapping takes without a system call; on POSIX
  systems the runs split and join, and Windows keeps whole mappings
  (D5377).
- `hosted/heap`, `hosted/system`, `hosted/blocking` and `hosted/events`
  supply the hosted heap, what the system offers that does not wait, the I/O
  provider that blocks the thread while it waits and the one that switches
  fibres, written over `platform/posix` on Linux, macOS and FreeBSD and
  over `platform/windows` on Windows (D476, D478, D479).
  `hosted/events` is one handle over state its caller declares, which
  holds its last-error and last-signal cells too (D1372); it supplies
  every concept the blocking provider does, and `fibre.turns` and
  `signal.signals` beside them, on Linux over epoll and a signalfd and on
  Darwin and FreeBSD over kqueue. On Linux only the process's first thread
  may `signal.watch` (D1126). Its fibres take turns on a round whose
  wait, when every fibre waits, is the loop's wait for events, limited by
  the earliest deadline. A read, a write, a socket's accept, connect, send
  and receive, a child's pipes and end, a sleep and a signal each submit a
  record on the waiting fibre's own stack and are answered by the loop;
  closing or shutting a socket wakes its waiters with `io_failed`, and a
  child's end is a pidfd or kqueue's process filter (D485--D488). A pipe
  left blocking is written at most `PIPE_BUF` bytes a call, so another
  fibre of the same thread reading it does not hold it (D1045). A write to
  any other blocking descriptor except a regular file, such as a terminal,
  a socket or `/dev/null`, is refused with `io_failed`, since it could hold
  the thread (D1278).
- `hosted/thread` starts threads as a group a routine joins, made over a
  `hosted/system` handle, a backing the caller lends and a count, as
  `core/fibre` starts fibres: each task's stack is prepared and checked,
  the group keeps the first failure, of the set the group is generic over,
  a program's own atoms as readily as the library's (D4279), a thread
  begins with every asynchronous signal blocked, and creation and join are
  the only edges it supplies (D494, D495). A static Linux program starts a thread with `clone` and waits on
  the word the kernel clears; under `--link=libc`, on Darwin and on
  FreeBSD the C library starts it on the caller's stack area and joins it
  (D517--D520). Each thread checks its frames against its own stack's
  limit, kept in its thread-local storage (D497).
- `platform/posix` gives POSIX in Landin types: files, directories, memory
  mappings, `poll`, non-blocking descriptors, pipes, spawning, waiting and
  sockets, Unix-domain ones
  among them; reading and writing at an offset, renaming, hard and symbolic
  links, permission bits, owners and file times; whole-file and record
  locks; terminals, their raw mode and pseudo-terminals; the user and group
  databases, read from /etc/passwd and /etc/group by a static Linux program
  and through the C library elsewhere; and shared objects loaded with the
  system's own loader, on Darwin, FreeBSD and Linux under `--link=libc`.
  It waits on and wakes an address, through the futex, `_umtx_op` and
  `os_sync_wait_on_address` (D512).
  Every descriptor is closed on exec, with a descriptor handle type and
  errno atoms that keep their numbers and have words for a person, C's
  `strerror` wording, which `compiler.summary` gives as it gives a core
  library failure's (D582, D4280). `duplicate_above`
  duplicates a descriptor at or above a number, clear of the standard
  streams with 3. `kill` sends a signal to a process it names, or to a
  process group as C's `kill` names one, zero for the caller's own and a negated leader's ID for another,
  refusing -1, beside `current_process` and the signal numbers (D1279,
  D1356). It sits over `platform/libc` on
  Darwin and FreeBSD and `platform/linux` on Linux. `platform/libc`
  installs a signal handler with `libc.handling(handler, flags)` and
  `sigaction`, its `signal_action` holding the handler's address, which a
  static Linux program cannot use (D1280, D1344).
- A hosted program started with SIGCHLD ignored gets the signal's default
  back at start, so it can wait for its children (D1125).
  [`posix.startup_signals()`](library.md#platformposix) reports whether
  startup reset SIGCHLD or ignored SIGPIPE. The raw C bindings include
  [`access`, `getenv` and `strerror`](library.md#platformlibc).
- A path, a process argument and a directory entry's name are host strings,
  never converted on the way through, with a checked conversion to UTF-8.
- `platform/linux` supplies Linux's system calls, epoll and signalfd among
  them, and the static process entry, with a raw `system_call` that reaches any call by the number
  `platform/linux/numbers` names, generated from a pinned kernel release.
  `platform/kqueue` supplies kqueue on Darwin and FreeBSD (D481).
  Linux executables link with no C library by default (`--link=libc` keeps
  it), through the first GCC a distribution installs that the host can
  start.
- `linker.library("NAME")` links a C library under `--link=libc` as the C
  driver's `-lNAME`, shared or archive, on every hosted target.
  `linker.directory("DIR")`, relative to its file, and a repeatable `-L DIR`
  on `check`, `compile` and `run` say where, `-L`'s first, and each is also
  the executable's runtime search path. A missing directory is refused
  before any tool runs, and a library a failed link cannot find is L0509,
  naming every directory searched. The static Linux link refuses all
  three. Firmware links each library as a static archive between its
  object and libgcc, with the directories ahead and no runtime path
  (D923), and refuses an image whose archives bring C constructors,
  thread-local storage or a dynamic linkage, with L0587 (D924).
- `platform/c` supplies aliases for the supported C ABIs, the four LP64
  ones, the two Windows LLP64 ones (x64 and arm64) and the three ILP32 ones
  (Cortex-M AAPCS32, RV32 `ilp32` and Xtensa windowed).
  `platform/cortex_m` supplies M-profile CPU operations. It declares nothing
  on another target, so a program for every target imports it and calls it
  from a `fixed if compiler.arch == cortex_m0` arm (D575).
  `platform/cortex_m/l1` is the Cortex-M7's cache provider on a cached
  profile alone, and a call elsewhere says it is a cached profile's (D972).
- **Cache maintenance.** `core/cache`'s `maintenance` concept cleans,
  invalidates or does both to a range of whole lines, refusing one that is
  not with `cache.misaligned` and never rounding it, and its cacheless
  provider, the barriers alone, serves every target (D970).
- An import outside a module's target scope is refused by name, including
  through a project-root override.
- A failed check in a hosted program with no `panic_handler` writes its kind
  and source site to standard error before its terminal instruction;
  firmware keeps the bare instruction. The check is a call followed by a
  six-byte record of its site, and one table holds the kinds and file
  names the line is formed from (D5020).

## The C boundary

- The C ABI of each hosted target, and `layout(c)`.
- C's byte-packed records as `layout(c, packed)` on every target, whose
  unaligned fields RV64 and Cortex-M0 move a byte at a time, and a
  last-field flexible array member, both passed to C by pointer.
- Callbacks and variadic calls, a C function value made from an address
  a loader found, and the address of a C function value, `usize(f)`
  (D1343).
- `refine bindings` ([`bindings/`](../bindings/README.md)) generates
  bindings, packed and flexible-member records among them and every pointer
  to a generated record typed to it, from an external
  Clang's view of a header, with nothing but refine and that Clang, for
  Linux x86-64, Linux arm64 and macOS arm64 and for Cortex-M's ILP32
  AAPCS32 in both procedure call standards; two committed Cortex-M bindings come from pinned CMSIS headers
  (D939). It binds a pointer to a pointer, a tag declared again after its
  definition, and the functions of the system's own `<string.h>`,
  `<stdlib.h>` and `<stdio.h>`, `strlen`, `malloc` and `printf` among
  them, passing over the attributes Clang itself adds and fifteen written
  kinds that say nothing of the call, and a function that does not return
  binds as `-> noreturn` (D1065, D1252); a C name that is a Landin
  scalar's is written `c_NAME`
  (D1066), and a record is laid out in the target's bytes, past 2 GiB where
  the target has room (D1067). Unsupported C forms are refused by name.
- A hosted entry may spell the linkage it has, `link(symbol: "main")`
  (D1113).
- Only the entry, C imports, public C definitions, link names and Cortex-M
  placements are global symbols. Every other routine and datum, public or
  not, is local to the image, so none meets the C library's names.

## Code generation

- **Determinism.** Target code and the build report are byte-identical
  whatever the build directory, environment or order, on every target,
  with both Xtensa configurations;
  a hosted linked image without `--debug` is too, on one host's toolchain
  and under one output name (D810).
- **Switches.** D209 and D211 specify compact numeric-array arithmetic and
  optional evidence-proved specialization, which are independent switches;
  fields are always placed in the order written (D1660). A specialized
  instance whose tables nothing reads any more no longer takes them as
  parameters (D6957). The driver selects
  size/auto by default; `--optimize=none --specialize=off` selects the
  reference, and `--build-report=PATH` requests deterministic off-target
  JSON, [whose fields the compiler guide lists](../compiler/ada/README.md#the-build-report),
  and whose every routine row counts frame, stack, saves, spills,
  registers, instructions, stack traffic and calls the same way on every
  backend (D791). Build mode remains independent.
- **The simplifier.** At size and speed it forwards a slot's value across
  writes that cannot reach it and computes identical operations and checks
  within a block once. It drops unread stores to a private named local
  unless `--debug=full` needs the local's home (D6632). At `speed` on
  x86-64, arm64 and RV64 a loop can keep named results and direct fields
  of an `inout` record in registers, with stores at return. Full debugging
  keeps their memory locations current (D7277). Immutable module
  values fold, a check a dominating
  comparison proves is removed, and a callee reads an aggregate argument
  where its caller keeps it when nothing can change it. A slot stored once
  with a constant, such as a `for` loop's constant end, is read as that
  constant wherever the store dominates (D2148). A loop's index is
  bounded below by its first value and above by its test, and those
  bounds carry through a constant offset or multiple, so `w[t - 15]` and
  `4 * t + 3` in SHA-256's loops keep no check (D2207); an index counted
  down from a slice's length, as reverse-complement's, keeps none either
  (D2491, D2492). An index incremented after its bounds check in the
  same block, and a count stepped at most once a step of the loop that
  counts it, as fasta's, keep no overflow check (D2816, D2817). Sums and
  products whose operands' bounds keep them within their type keep none,
  with an index below a `[]f64`'s length at most an eighth of `usize`'s
  greatest, as spectral-norm's, a popcount's sums and two widened words'
  products among them; `panic.require`'s argument bounds what follows it,
  and a shift by an amount so proved below the width has no width test
  (D4740-D4745). One product written four times is made once (D2247,
  D2248). On x86-64 and arm64
  two shifts that rotate a value are one rotate instruction, and a proved
  product by a power of two is a shift (D1624, D2251). On x86-64, arm64
  and RV64 the high word of a `u64` product formed from four products of
  32-bit halves, `bits.multiply_wide`'s, is the target's one high-multiply
  instruction (D4820). On x86-64 and arm64 a wrapping `u64` sum or
  difference can supply the carry or borrow directly to an unsigned
  comparison. In the single-limb product loops, arm64 and BMI2 x86-64
  keep the carry in one register across iterations. A float's bits read
  through its own address,
  `ptr(usize(addr x)).val` as `core/math` reads them, are one move between
  the float and integer registers (D5141). SHA-256's majority
  and choice take gcc's shorter forms on every target, the second with an
  instruction the source never computed, and rotations of one value
  joined by a bitwise operation turn one chain (D2447, D2448). A call
  that can fail is followed by one test of its status, in the register
  the call left it in, branching on it directly on every target (D3175,
  D3176).
- **Register allocation.** The x86-64 and arm64 allocators give slots
  registers over their live intervals, small routines' among them in
  caller-saved registers, floating-point values included, at size as at
  speed (D1625); x86-64 offers `%r10` and `%r11` where selection does not
  write them (D2088) and reads float constants from a read-only pool
  (D2092). On every target, firmware's too, a loop is laid out tested at its
  foot, and no block that only jumps on is emitted (D2096, D2408). x86-64
  and arm64 keep each routine's traps after its body, compute into a
  result's own register with immediate operands, fuse comparisons with their
  branches and fold indexed accesses into scaled operands, x86-64 with an
  index's constant offset in the displacement (D2252). RISC-V, RV64 and
  RV32, places slots and values with arm64's placement in the registers a
  routine's text, emitted once with every value in a home, does not write
  over their intervals, checking its second emission against the plan; RV32
  holds eight-byte values in register pairs (D1503), and RV64 floats in the
  float registers the convention does not preserve (D3696). Both then fold
  a scratch address into its access, forward a reloaded home from the
  register it was stored from, RV64 a word through `sext.w` where that
  register may be wider (D5417), drop stores no load reads and reach a home
  from sp where the compressed forms take it (D4660); RV32 lets the linker
  relax its calls and addresses (D4661). Cortex-M does the same
  over r4-r7, r3 and r1 at every level (D1567), with r12, r8 and r10 at
  the Thumb-2 levels' speed (D1772), eight-byte integers in the pairs
  r4:r5, r6:r7 and r8:r10 at the Thumb-2 levels and in their homes at
  armv6-m (D6937), and, with a float unit, floats in d0-d15 (D1771); it
  rotates by a constant in one form (D6938), places a literal pool behind
  an unconditional jump where it can (D6939), makes a word constant
  where it is read, as an immediate where the operation has one (D1767),
  reads a frame part in place (D1769), converts between word integers with
  one comparison (D1770), at the Thumb-2 levels branches directly, builds
  constants with MOVW and MOVT (D1564), tests zero with CBZ and CBNZ (D1768)
  and moves packed fields with UBFX and BFI (D1773), and divides by a
  constant power of two with shifts (D1626). Xtensa places every word of a
  routine without an assembly block, its selection's scratch words and each
  scalar value and unaddressed slot, over the routine's own liveness in
  a2-a6, which a call preserves, and a10-a15, dropping operations nothing
  reads, folding constants into the operations that read them, dividing by a
  constant power of two with shifts and masks, and making a comparison's
  flag and its test one branch (D1627), and fuses a comparison with the
  branch after it (D1628).
- **At speed** a direct call to a small routine becomes a copy of its body,
  which the debuggers show as an inlined frame of that routine (D339), a
  routine weighed as it will run rather than as lowering made it, a loop
  and all (D2100, D3216), and a slice argument read where its caller keeps
  it, split into registers (D3215, D3217); a copy's own calls of small
  routines are copied in turn, up to three deep, each shown as an inlined
  frame inside its caller's copy (D4540), and an argument reached through
  an `inout` parameter is read where it is (D4542); a local aggregate only
  filled by copies, such as a copied call's result or a copied body's
  parameter, is read where its copy read from while nothing can write
  those bytes (D4760), and a by-value aggregate parameter is read where its
  caller keeps it when no write of any of its calls can reach that storage,
  which a whole-program analysis of where arguments lie answers (D4761);
  at size a call of a
  routine that only forwards to another is a call of that one (D3218);
  the build report's `copies` names every call considered, the rule
  that copied or kept it and the copy it stands in (D4541);
  slices and small structs split into scalars; a branch whose arms only
  compute becomes a choice (D338); and on a hosted target a loop's float
  constants, invariant arithmetic, the fields of slots it does not write
  and the addresses of arrays it indexes are made once before it, within a
  register budget of the target's, and a slot it stores once with what
  does not vary is stored before it (D2149, D2150, D6080-D6082). arm64 makes a value stored into a slot's register in
  that register, also when the value is read again after its store
  (D2164, D2714).
- **Reachability.** A program with a public `main` lowers, emits and
  assembles only the routines it can reach, so it pays for the library it
  calls rather than everything it imports, and a firmware image only those
  its entry, handlers, placed declarations, boot stage and exported C
  definitions reach, so its assembly and stack report hold what the image
  does (D296, D1358, [Cortex-M firmware images](targets.md)).
- **Measured code.** Every push measures the size of each allocated
  section of the image every measured workload links to, at every target,
  level and of the nine optimization and specialization profiles, and the
  instructions each executes under QEMU on RV64 and the Cortex-M machines,
  and fails on any change its commit does not record in the committed
  baselines. The daily schedule and a dispatch also time the hosted
  workloads natively, the candidate's images against its base's on one
  processor, and the firmware workloads by each board's cycle counter on
  the rig. [Measuring generated code](measurement.md) is the contract,
  `scripts/measure.py` the tool, and its ranked findings the optimization work's starting
  point; `scripts/measure.py count` counts one firmware or RV64 program's
  instructions, whole or between two symbols. The library's own code is
  among the workloads, one program for each of its five parts and two
  firmware programs, and `scripts/library_costs.py` times each of its
  operations against msun, GMP, OpenBLAS and LAPACK, FFTW, RE2, PCRE2, ICU
  and GSL on one core, which
  [the library's ranked costs](../compiler/tests/measure/library-costs.md)
  record.
- `./scripts/quality.sh` measures the objects a built compiler produces, and
  [the Benchmarks Game, measured](benchmarks.md) compares the ports of all
  ten of the game's programs, their running and their compile times, with
  the game's own programs in C, Ada, Rust, Go, Node.js and Python, which
  `scripts/benchmarks.py` measures again in one command.

## Debugging

`refine compile --debug=full program.ldn -o program` requests source
debugging; the default is `--debug=none`, and debugging metadata is
independent of the program's optimization and source build-mode settings.
Add `--target=darwin-arm64` for native macOS output, then open
`lldb ./program`. See
[source debugging and identity](targets.md#native-source-debugging).

- **Per target.** DWARF and GDB on Linux; native LLDB in both FreeBSD VMs
  for source-line stops, frames, local values and unwinding; LLDB with dSYM
  and exact Mach-O identity on Darwin; CodeView and a PDB on Windows, which
  llvm-mingw's LLDB for Windows reads, for the same stops, frames, locals
  and steps (D2287-D2292); and line and function debugging on Cortex-M0.
  Under `--debug=lines` a firmware image also names its module
  bindings with their types (D1291). GDB can [read their values](target-cortex-m.md#cortex-source-debugging)
  when the linked image keeps their storage. FreeBSD's
  LLDB sessions also run against Linux images with the
  development shell's LLDB, `compiler/tests/debugging/lldb_linux.py`, as
  feedback before the VM lanes run them.
- **Optimized code.** At speed a local held in a register is described past
  its last use until the register is written over, and the GDB and LLDB
  sessions read such locals there.
- **Stack switches.** A backtrace through a stack switch names the switch
  and start routines, `landin.stack_switch` and `landin.stack_start` (D469;
  on Windows procedures of the PDB, D2481), and a scripted session on every
  target with a native backend steps two switches and holds the leaving and
  resumed fibres' frames at every instruction. On Windows both routines
  carry unwind tables, a fibre's walk ends at the start routine (D2480),
  and a prepared stack is the thread's in its TEB while it runs (D2479).
- **Names.** An atom set is described as an enumeration, so a debugger
  prints an atom's name, and a generic instance is a symbol named after its
  routine.
- **Library paths.** A library file is recorded as `/landin-library/` and its
  module path, never where the library was installed, which a session maps
  to the directory `refine version` names.
- **From an editor.** `refine dap` is a Debug Adapter Protocol server that
  an editor starts as its debug adapter. It debugs Linux programs over
  GDB/MI. For macOS, FreeBSD and Windows programs it starts and relays
  `lldb-dap`, LLVM's own adapter; for a Windows program `lldb-dap.exe`,
  which refine started in WSL reaches on Windows' search path (D2292) and speaks to through a PowerShell relay that takes one connection, its own (D5679). It launches a program or attaches to a debugger
  stub. GDB reads commands while the program runs, so `pause` and
  `disconnect` are answered then; a debugger that ends, or stops
  answering, is reported to the editor as `terminated` and the session
  goes on, to launch again (D5721). It shows the library's files from the
  installed library. With
  `--panic-map`, it shows a stop in `panic_handler` as an exception at the
  source line of its site (D1523-D1527). The gate scripts a session over
  GDB on Linux x86-64, Linux arm64 and RV64 under QEMU, and over LLDB on
  macOS, in both FreeBSD VMs and on Windows x86-64 and arm64 from WSL. See
  [debugging from an editor](targets.md#debugging-from-an-editor).
- Debug provenance stays independent of its formats: DWARF and CodeView
  are two serializations of the same source, IR and allocation facts. A
  Windows image's CodeView describes each inlined copy as an inline site,
  a frame of its routine with its own variables, as DWARF does (D2964).

## Programs that run

- **Derived programs.** Programs derived from prototypes 2, 3 and 4 run as
  the recovering configuration parser, the container client and the log
  filter on every hosted target, with native debugging coverage. The one derived
  from prototype 1 runs as the
  [derived driver](../compiler/tests/driver/DERIVATION.md) on the Cortex-M0
  emulators, opening any line its PL011 can carry, whose register images
  the emulator's model holds to an oracle (D957, D964). Each runs against
  generated expected output. The driver and its
  application run with compiler-owned startup within the recorded 32 KiB
  capacity and source-debugging limits. The server derived from prototype
  5's hosted half runs on every hosted target from one source over both
  I/O providers, in a process of its own, asked by a client in another: over
  `hosted/blocking` it answers one request at a time and SIGTERM ends it,
  and over `hosted/events` two requests are in flight and its signal
  waiter stops it cleanly (D490). It also runs in one process over the
  fake network on a round of turns. Its firmware counterpart, derived in
  [`compiler/tests/counterpart`](../compiler/tests/counterpart/DERIVATION.md),
  takes the same two requests on prototype 1's synthetic serial line on the
  Cortex-M0 emulator, with a taker and an answerer fibre on `core/fibre`'s
  round and SysTick counted by `atomic.sole_add`, and answers them one at
  a time in arrival order; its recorded trace of when each request arrived,
  began and ended being answered is held to an oracle for that single-core
  answer at every profile, with controls that overlap, drop, trap and stall
  (D448, D1034, D1035). It runs on a description of the micro:bit's own
  256 KiB nRF51822 (D1036); since D1567 it also links within the 32 KiB
  reference's flash at `size` and `speed`, about 32 KB.
- **Example programs.** Every hosted program in
  [`examples.md`](../examples.md)
  runs against its recorded output on Linux (x86-64, arm64 and RV64),
  macOS and FreeBSD: everyday tools,
  the printing and failure lessons, the classic exercises from FizzBuzz to
  merge sort, the sensor-polling program, and ten Benchmarks Game ports at
  correctness scale. On Windows all but seven run: the primes-on-threads
  example, plugin loading, the shell, the tree copy, and the binary-trees,
  mandelbrot and reverse-complement ports do not. Its firmware example
  builds for Cortex-M0 and is held
  to its serial output on the emulator.

## Where the evidence comes from

The [experimental Landin checker](../compiler/landin/checking/flow.ldn)
also checks assignment, cleanup and reference lifetimes on a subset
of the language. Its [IR verifier](../compiler/landin/verifier/graph.ldn)
checks lowered units before the [comparison driver](../compiler/landin/compare.py)
compares them with Ada on in-memory projects at two target widths.
Use `--native-only` for every comparison mode on the current sources.
This runs the compiled Linux x86-64 and arm64 readers against Ada.
The trial Python translator cannot read the module loader's listener
concept, so these runs omit both translations and their mutation controls.
The driver also compares the [Landin simplifier](../compiler/landin/optimization/simplification.ldn)
with Ada after check proofs and dead code removal. It checks which
instructions survive and compares the verified result, including
trap locations and debugger homes. It then compares
[conditional selection](../compiler/landin/optimization/selection.ldn)
and [loop-invariant code motion](../compiler/landin/optimization/hoisting.ldn).
Each comparison checks the instructions, their effects and their source
locations. A separate layout check follows the loop entry across a call.
The [vector comparison](../compiler/landin/vector_cases.py) checks when
a whole loop can run on lanes and when only independent steps can share
a division instruction. It compares verified IR on x86-64, arm64 and
RV32 and interprets selected loops to check tails, overlap and traps.
The [aggregate comparison](../compiler/landin/aggregate_cases.py) follows
addresses through calls, including recursion, and checks when a callee
can read a by-value parameter directly from its caller's storage. It
compares the slots reserved for zero arguments and runs overlapping
reads and writes in an IR interpreter.
The [RISC-V and Cortex-M C ABI comparison](../compiler/landin/target_abi_cases.py)
checks entry, call and result locations against Ada for Linux RV64,
RV32 and Cortex-M with and without VFP. It checks where a record
splits between registers and the stack, which results need a hidden
address and how a variadic RV64 call passes its unnamed arguments.
The [hosted placement comparison](../compiler/landin/placement_cases.py)
checks which slots can use registers, where each value is defined and
last used, which calls it crosses and which blocks begin loops. It
compares these facts after layout, before either backend assigns registers.
The [allocation comparison](../compiler/landin/allocation_cases.py) then
checks registers, spill homes and frame offsets on Linux, FreeBSD and
Windows for x86-64 and arm64, and on Darwin for arm64. The private
[allocation report](../compiler/ada/README.md#finding-a-slot-or-value-after-allocation)
gives the location, live interval and deciding rule for each slot and value.
The [static data comparison](../compiler/landin/static_cases.py) checks
routine symbols and static images for the same targets. With Ada routine
text held fixed, it compares section contents, symbols and relocations
in ELF, Mach-O and COFF objects.
The [routine comparison](../compiler/landin/routine_cases.py) checks
complete unoptimized assembly and object relocations for Linux, FreeBSD
and Windows on x86-64 and arm64, and for Darwin on arm64. It covers
five x86-64 levels and four arm64 levels where supported. It runs Linux
objects natively on x86-64 and under QEMU on arm64, including programs
that call C and receive callbacks.
The [integrated emission comparison](../compiler/landin/emission_cases.py)
runs both hosted emitters from verified Landin IR at `size` and `speed`.
It compares complete assembly, section bytes, symbols and relocations
with Ada across all supported system and processor pairs, with placement
reports off and on. It runs C peers and checks stack depth, frame size,
spill counts and bytes used for spills and saved registers against Ada's
build report.
The [debug comparison](../compiler/landin/debug_cases.py) compares complete
assembly and object contents with Ada on all seven targets at `none`,
`size` and `speed`. Each Landin emitter places its own instructions, trap
sites and source rows. The comparison covers unwind directives, line
tables, variable locations and inline scopes in DWARF or CodeView.
Linux GDB sessions on both architectures check calls, traps, optimized
locals and the value at a caller's reported spill offset.
The [firmware comparison](../compiler/landin/firmware_execution.py) links
the verified RV32 and Thumb selectors' assembly with a C peer in boot
and SRAM layouts. GDB under QEMU checks source breakpoints, the return
through C, module bindings, interrupts, a switch to a prepared stack
and back, and the trap when the firmware entry returns. The separate
[placement comparison](../compiler/landin/firmware_cases.py) covers the
shipped device and emulator descriptions for these two targets.
The [Xtensa comparison](../compiler/landin/xtensa_cases.py) selects
word operations and naked reset stages, links LX6 and LX7 images and
checks the interrupt result in QEMU. The [machine comparison](../compiler/landin/xtmachine_cases.py)
also exercises spills, register windows and long branches. The
[ESP writer and reader](../compiler/landin/esp_cases.py) compare ROM
images for ESP32, ESP32-S3, ESP32-C3 and ESP32-C5.
The [WebAssembly comparison](../compiler/landin/wasm_cases.py) checks
module bytes against Ada before the engine tests run freestanding,
WASI and browser programs, including nested Workers.
The [toolchain comparison](../compiler/landin/toolchain_cases.py) checks
which drivers to try, what to install when none can start and which
arguments and settings to pass. It runs Linux and firmware links and
both Windows link paths with LLD, using the same assembly for each pair.
The [host comparison](../compiler/landin/files_cases.py) checks how
the Landin loader reads files and unsaved editor buffers into source
snapshots. It compares fake and native Linux results with Ada, including
the refusal to overwrite a file whose identity or bytes have changed.
The [process comparison](../compiler/landin/process_cases.py) checks
tool selection, child environments and working directories, captured
and attached streams, termination, channel I/O and resource counters.
It compares the two adapters on Linux, including cleanup after a
timeout, cancellation or an injected failure.
The [report comparison](../compiler/landin/report_cases.py) checks
build decisions, source coordinates, file digests and the identities
in native assembly and WebAssembly sidecars. Separate comparisons
cover [stage timing](../compiler/landin/stage_reports_cases.py),
[stack depths](../compiler/landin/stack_reports_cases.py),
[firmware measurements](../compiler/landin/firmware_measure_cases.py)
and [publication after a failure](../compiler/landin/report_publication_cases.py).
The [independent driver](../compiler/landin/driver_cases.py) connects
the Landin stages in a separate executable. On Linux x86-64 its 161
paired cases exercise option handling, `check`, `compile`, `run` and `fmt`.
They cover imports of `core/text`, `core/io`, `core/math` and
`hosted/blocking`, failed links, cancellation and cleanup. They check
warning selection, suppression and promotion, including the exact edits
for L0326 and L0349. Denying a warning keeps the previous output intact
and stops `run` before it starts a program. The cases compare
Linux x86-64 and Arm64 assembly and reports and execute programs on
x86-64. Across all [1,612 negative fixtures](../roadmap/inputs/backends.md#comparing-all-negative-reports),
the two drivers agree on status, diagnostic codes and complete reports.
All eight refused compilations leave the output directory empty or
preserve the existing product and source map. Both drivers also pass
[296 native emissions and 65 recorded commands](../roadmap/inputs/backends.md#positive-emission-and-recorded-commands),
including target levels, static imports, link plans and failed firmware
links.

The independent driver can [start and build projects](../roadmap/inputs/backends.md#projects-and-package-resolution).
It implements `init`, `add`, `tree`, `fetch` and `build`. A build checks
the declared dependencies, applies the selected profile and command-line
overrides, and reads remote packages offline from verified trees.
The comparison with Ada includes local packages, Git tags, conflicting
versions, a damaged cache, vendoring and recovery after a failed write.

The independent driver can [list and run tests](../roadmap/inputs/backends.md#module-and-project-tests)
for a module or a project. It compiles the selected module with its
test files and keeps the generated sources in memory. A project can
supply options and a runner through a profile. The Linux x86-64
comparison includes Arm64 runs under QEMU, Cortex-M0 builds with a
scripted runner, and cleanup when a runner interrupts the driver.

The independent driver can [document a project](../roadmap/inputs/backends.md#project-documentation)
and its dependencies offline. It checks references against the public
declarations that each module's page shows. On Linux x86-64 the
comparison with Ada checks the generated files, links and diagnostics,
including the fate of earlier pages after cancellation or a failed
directory replacement.

The independent driver can [serve editor requests](../roadmap/inputs/backends.md#language-server)
over standard input and output. It applies incremental edits, checks
unsaved files with their imports and answers requests for hover,
definitions, formatting and fixes. It rechecks a module for a semantic
query. Ada still runs the installed language server.

The independent [C bindings command](../roadmap/inputs/backends.md#c-bindings-command)
reads headers with Clang and generates Landin declarations, C adapters,
an export header and JSON metadata. It checks the adapters with Clang
and protects the headers read during generation before replacing the
four files together. Ada still supplies the installed command.

The independent driver can [format and repair sources](../roadmap/inputs/backends.md#source-formatting-and-exact-fixes).
`fmt` walks directories, checks the layout or prints a single file.
Before rewriting a file, it checks that the result parses and retains
the original tokens and comments. `fix` rechecks the program after each
pass, applies only exact edits and leaves guesses in the report.
Both commands can report changes without writing. The Linux x86-64
comparison covers aliases, malformed input, cancellation and write
failures. The independent driver holds up to 8 MiB of source names
and original bytes for repairs.

Of the 296 assemblies, 295 are identical. The independent driver has
fixed workspaces. Its `--identify` and `targets` outputs describe the
bootstrap toolchain. The [installed comparison](../roadmap/inputs/backends.md#whole-toolchain-comparison-and-rollback)
finds that the independent driver rejects all three Wasm targets and
refuses emission for Linux RV64, RV32 and Xtensa. It can assemble and
link the Cortex-M serial example. It requires an explicit firmware entry
even for assembly and cannot produce Cortex-M debug information or a
stack report. Its stack check uses the Cortex-M frame layout. Xtensa
still checks a lower bound. On FreeBSD x86-64 the independent driver
omits the startup CPU check above the baseline level. On Linux x86-64
both drivers pass [all 1,616 runtime fixtures](../roadmap/inputs/backends.md#independent-runtime-execution)
across 6,972 profile and CPU level combinations. That includes prepared
stack traps, the selected panic handler and frame clearing on return.
Both drivers also pass [all 57 native ABI fixtures](../roadmap/inputs/backends.md#independent-abi-execution-and-fixture-parity)
in 246 executions with C peers. These Linux x86-64 runs cover all
four shared fixture groups.

On both Linux hosts [whole_cases.py](../compiler/landin/whole_cases.py)
rejected the independent installation. After rollback, the rebuilt Ada
`refine compile` reproduced the saved results for all 320 of the 469
requests that differed. The runner packaged the four rebuilt split
commands and verified their digests. The installed command comparisons
on x86-64 and the language server sessions on arm64 had passed and
did not run again. Ada remains the default. Driver parity,
the full host and target matrix, physical boards, performance comparisons
and a gate after rollback are still required.

The [command dispatcher](../roadmap/inputs/backends.md#built-in-commands-and-diagnostics)
also matches 226 command cases. It prints help for all 18 commands,
the CLI reference, version and target information, and completion
definitions for Bash, Zsh and Fish. It explains catalogue codes from
the build and reads decisions and numbered paragraphs from the
installed library. Version probes only the four shipped tools.
The [dispatcher](../roadmap/inputs/backends.md#installed-and-contributed-commands) looks up
each shipped tool under `libexec/landin`, checks its description and
bootstrap source digest, and finds contributed tools on `PATH`. It can
list them, forward help and route a diagnostic prefix to its sole
claimant. For malformed JSON, both direct invocation and help report
the reader's reason and byte offset. The independent dispatcher allows
2 MiB per description and 8,192 member names across open objects.
Installed library lookup accepts any of the five roots alone.
A local package with the Landin dispatcher and the four Ada tools
matched the reference on generated bindings, SVD output, site lookup
and four GDB transcripts.
The [Landin site command](../roadmap/inputs/backends.md#site-lookup)
resolves panic sites and caller coordinates without reading the source.
It checks the assembly hash or the linked image's build identity and,
when given a dSYM, the Mach-O UUID. The `svd` and `dap` split commands
still run only in Ada.
The distributed `refine` still uses Ada for these passes.

The recurring gate runs Linux, macOS and Windows programs natively, FreeBSD
programs in accelerated VMs, where it also builds and tests `refine` on
FreeBSD x86-64, and Cortex-M firmware under QEMU, with separate runtime,
C ABI and debugger verdicts; RV64 Linux runs under QEMU's user emulation, as
above. In the project repository the daily schedule, a manual dispatch
and a push to `main` marked `Gate: complete` require board evidence.
The [rig](../environments/boards/README.md) checks eight ports on
seven boards. The Pico 2 runs both RP2350 ports. The gate can reuse
[earlier results](process.md#physical-boards-and-promotion).
The gate's scripts job holds every workflow to the pinned actionlint, which
runs the pinned shellcheck over every `run:` script; both, the editor
grammar's tree-sitter CLI and the link checker come from the nix-packages
cache, so no gate job downloads a release binary or an npm package. The
[gate reference](process.md#the-mechanical-gate) describes every job.
The recorded boundaries stand as measured: the 32 KiB capacity verdicts, linked again against RP2040's,
RP2350's and the STM32H753's derived scripts, the lines-and-functions Cortex-M
debugging contract and the macOS shared-region placement limit observed on
some hosts.

The Cortex-M lanes also run one thing at a time on a developer's Linux
host, under the same locked QEMU and GDB: a program of one's own at the
corpus's profiles, printing what it returned or where it trapped, a single
lane, a firmware case or an evidence control, each marked `FILTERED`; a
stack that overruns its reservation is named with its routine. On NixOS
they run from `nix develop`, re-running themselves inside its `landin-fhs`
FHS environment with the same locked binaries, and refuse outside it
naming that route
([the lane's guide](../environments/cortex-m/README.md#on-nixos)).

The test program lists a suite's cases as selectors with
`./scripts/dev-test.sh --cases=SUITE`, and its fixture comparison names
every differing fixture at once with the one `--record=` command. A
recorded report holds a library line by its text, so a moved library line
re-records nothing (D1306), and a runtime fixture may name the targets that
do not emit it yet with `not_yet_emitted`, which fails once one does
(D1308). The scripts, and every lane that takes `--refine`, warn when that
compiler was not built from the checkout's compiler sources (D1307).

What the evidence shows is all that is claimed. D227's memory-ordering
trials and bounded store-buffer models are evidence, not a formal proof,
and no wait-free or timing bound is claimed. A firmware stack figure, from
stack paint or an observed stack pointer, is a measurement, not a
worst-case bound, and the reset stage assumes no NMI or fault while it
runs. Choosing a source or debug file by its identity is matching: it does
not authenticate the file or protect it against replacement meanwhile. The
native failure controls cover output preparation under a file-size or
descriptor limit, a closed output pipe and a removed working directory;
device and capture failures are exercised only on the fake host. Mutation
testing reaches the frontend alone, through `compiler/tests/fuzz/fuzz.py`:
not the driver's options, the targets other than the default, or the
emission, linking and running of accepted mutants.
