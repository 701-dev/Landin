# Target matrix

Where `refine` runs, what each of those hosts builds for, and what runs on
every target: the language's constructs and the library's modules, counted
from the programs the gate runs. Derived; never an authority.
[What refine does today](capabilities.md#targets) describes each target in
words, and its table says how the gate runs it and which debugger reads it.

The tables exist only on the rendered page, which makes them when it is
built, so no count is written here to go stale. `python3
docs/site/matrix.py` prints the library's table as text.

## Where refine runs

`refine` runs on five hosts, the rows, and on each of them it builds for
every target, the columns: each target `refine targets` lists but
`synthetic-32`, which only checks. It emits the same assembly or
WebAssembly module whatever host it runs on, and the gate compares three
hosts' output byte for byte. A build that names no target is for the host
itself, in bold, and `--target=NAME` names another.

What a host needs for another target is that target's linker, and the one
target a host cannot link is `darwin-arm64` anywhere but on a Mac, since
Apple's linker runs only there. Checking a program, formatting it and
`--emit=ir` need no linker and work for every target on every host, and
so does `--emit=asm` for every target but the three WebAssembly ones,
which write their module directly and refuse it. There is no `refine` for
Windows itself: a Windows program is built on another host, or under WSL.

A cell is the strongest evidence the gate has for that host building that
target, and hovering over it names the gate's lanes:

| cell | meaning |
|---|---|
| `run` | linked on the host, and the image run: natively, under an emulator, in a virtual machine, or on a runner of the target's own |
| `linked` | linked on the host and measured, never run |
| `emitted` | its assembly, or for a WebAssembly target its module, emitted on the host and held to the other hosts' byte for byte; for a target that links, with its linker installed a link is expected to work, and the gate does not try it |
| `run, outside the gate` | linked and run on the host in a named run that is no lane of the gate |
| a dash | nothing checks it |

The table is the record `compiler/tests/hosts.json`, which `check.py`
holds to the compiler's hosts and targets, the release archives and the
gate's lanes.

## What a link needs

The driver `refine` looks for when it links each target, which
`--toolchain=NAME` replaces. When none is installed its refusal names the
package to install.

## How to read the counts

The three tables after this section count programs.

A cell is a number of programs: the runtime and ABI fixtures under
`compiler/tests/fixtures` that the gate builds for that column, runs
there, and holds to their recorded output or status. Its shade is its
share of the largest count in its row, so an evenly shaded row is a
construct or a module covered alike everywhere, whatever its size.

A count is a claim the fixtures make, and no measure of a target. A zero
says that no program there names the construct or imports the module; it
does not say the target lacks it. A construct no fixture names is zero in
every column, and its row is set faint. A dash says the module is not
available on the target at all, as `hosted` modules are not on firmware.
A program counts for a construct its metadata names in `constructs:`, and
for a module one of its own source files imports; a module reached only
through another module is not counted.

The hosted columns are targets as `refine --target=` spells them, each
counting the fixtures whose `targets:` name it. The WebAssembly targets
have no column in these tables: their own runners, which
[WebAssembly](target-wasm.md#how-the-project-tests-these-targets)
describes, run their selections of the runtime corpus apart from these
counts. The firmware columns are the emulator lanes of the firmware
corpus, read from its inventory, `compiler/tests/cortex-m/corpus.json`:

| column | lane | what one program has |
|---|---|---|
| cortex-m, M0 | `backend`: ARMv6-M on QEMU's `microbit` | 32 KiB of code, 16 KiB of data, 20 seconds |
| cortex-m, M7 | `mps2-an500`: ARMv7E-M with its float unit | 4 MiB of code, 4 MiB of data, 20 seconds |
| rv32 | `esp32c3` at RV32IMC or `sifive-e` at RV32IMAC | 32 KiB of code, 16 KiB of data, 20 seconds |
| xtensa | ESP32 and ESP32-S3 under Espressif's QEMU | 16 MiB of code, 48 MiB of data, 20 seconds |

Cortex-M has two columns because the first one's map is the smallest a
supported device has. Most of what its column lacks is a test program too
large for 32 KiB, which the second column runs. The same holds between
`rv32`, measured on that small map alone, and the two larger ones.

The boards the gate runs, a Raspberry Pi Pico among them, are not in this
matrix: each runs one application, which [the device
descriptions](../devices/README.md) and [the board
tools](../environments/boards/README.md) record.

## The targets

Every program the gate runs, by where it runs. A program run against C is
an ABI fixture: it is linked with independently compiled C and each side
checks what the other passed. The firmware columns' ABI fixtures run
against freestanding C on the emulators, Cortex-M's under AAPCS32,
RV32's under `ilp32` and Xtensa's under the windowed ILP32 convention.

## The language

Each construct of [the tour](../tour.md) and of [the
specification](../spec.md), in the documents' own order, with the programs
that name it. A construct that exists only at compile time, a refusal or a
rule of layout, is held by fixtures that run no program, which this
matrix does not count.

## The library

Each module of [the library](library.md), by namespace, with the programs
that import it. `core`, `numeric` and `strings` are available on every
target and `hosted` on a hosted system; a `platform` module declares a
narrower scope of its own, so most of its row is rightly zero.
