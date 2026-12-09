# Target matrix

What runs where: every target against the language's constructs and the
library's modules, counted from the programs the gate runs. Derived; never
an authority. [What refine does today](capabilities.md#targets) describes
each target in words, and its table says how the gate runs it and which
debugger reads it.

The tables exist only on the rendered page, which counts them when it is
built, so no count is written here to go stale. `python3
docs/site/matrix.py` prints the library's table as text.

## How to read it

A cell is a number of programs: the runtime and ABI fixtures under
`compiler/tests/fixtures` that the gate builds for that column, runs
there, and holds to their recorded output or status. Its shade is its
share of the largest count in its row, so an evenly shaded row is a
construct or a module covered alike everywhere, whatever its size.

A count is a claim the fixtures make, and no measure of a target:

- A zero says that no program there names the construct or imports the
  module. It does not say the target lacks it. A construct no fixture
  names is zero in every column, and its row is set faint.
- A dash says the module is not available on the target at all, as
  `hosted` modules are not on firmware.
- A program counts for a construct its metadata names in `constructs:`,
  and for a module one of its own source files imports. A module reached
  only through another module is not counted.

The hosted columns are targets as `refine --target=` spells them, each
counting the fixtures whose `targets:` name it. The firmware columns are
the emulator lanes of the firmware corpus, read from its inventory,
`compiler/tests/cortex-m/corpus.json`:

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
checks what the other passed. RV32's and Xtensa's C conventions are not
enabled, so those two run none.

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
