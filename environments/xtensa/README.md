# Xtensa execution checks

These runners execute compiler-generated firmware on Espressif's QEMU.
Chip controls use its `esp32` and `esp32s3` machines; the complete corpus
uses its `sim` machine with the exact selected CPU and explicitly virtual
RAM. They use the windowed ABI throughout, the
chip-specific assembler configuration, and the matching windowed libgcc.
The core names LX6 and LX7 identify configurable processor families; the
selected levels describe the actual ESP32 and ESP32-S3 configurations.

Build `refine` in the [pinned environment](../../docs/process.md#local-agent-feedback)
and install the [shared cross-target tools](../cortex-m/README.md). Every
command below takes `--refine REFINE`, the binary that build wrote. Its
directory depends on the environment: the gate runs
`compiler/ada/build/linux-amd64/release/bin/refine`, while in `nix develop`
on Linux x86-64 the same build is
`compiler/ada/build/nix-x86_64-linux/release/bin/refine`, and `echo
$LANDIN_BUILD_TAG` there names the tag in place of `nix-x86_64-linux`.

`--tools DIRECTORY` names the installation and selects its QEMU and wrappers.
A corpus run is `COMPLETE` only with that argument. The runner verifies the lock,
archive pin, whole installation hashes before and after execution, binary
versions and both configuration multilibs. Other runs may
instead pass `--qemu PATH` and use wrappers from `PATH`; they record those
actual tool hashes and versions, and a whole corpus run that way reports
`UNLOCKED` rather than `COMPLETE`. A run with both is refused unless they
name the same QEMU. Output directories must
be new; every command, assembly image, linker script, helper-library hash,
disassembly, remote-protocol transcript and verdict stays in that directory.

The locked QEMU is Espressif's fork at tag `esp-develop-9.2.2-20260417`,
built from source as a static binary by
[701-dev/nix-packages](https://github.com/701-dev/nix-packages) and
downloaded from its cache as an archive the lock pins by SHA-256. Any
`--qemu` must answer `--version` with Espressif's package string,
`QEMU emulator version 9.2.2 (esp_develop_9.2.2_20260417)`; a build of
the same source without `--with-pkgversion=esp_develop_9.2.2_20260417`
says only `9.2.2` and is refused as a version mismatch. Nix users get
the same build as `github:701-dev/nix-packages#qemu-espressif-static`.

On NixOS, run them from `nix develop`, which puts both Xtensa compiler
configurations on `PATH`. With `--tools`, a runner on NixOS's stub loader
runs itself again inside the flake's `landin-fhs`, as the
[Cortex-M lanes](../cortex-m/README.md#on-nixos) do, because the
installation's compiler archive is built for an FHS distribution. A run
with `--qemu` alone needs no FHS environment: the installation's QEMU is
static and runs as it is, and so does the Nix package:

```sh
nix develop -c python3 environments/xtensa/corpus.py \
  --refine "$REFINE" --qemu "$TOOLS/qemu-xtensa/bin/qemu-system-xtensa" \
  --output "$OUT/unlocked" --chip esp32 --all
```

A tool that cannot start is refused as one that did not run, naming the
`landin-fhs` route when NixOS's stub loader refused it; one that runs and
answers with another version is a version mismatch.

Run selected native controls, including an independent nonzero-status
control and an intentional trap control:

```sh
python3 environments/xtensa/backend.py \
  --refine "$REFINE" --tools "$TOOLS" --output "$OUT/controls" \
  --chip esp32 --control status-control --control trap-control \
  --control window-depth --control window-switch --control window-arguments \
  --control double-exception-control \
  --control scalars \
  --control software-float --control assembly-operands --control feature-level \
  --control break-control --control early-stop-control --control premature-stop-control \
  --control nonterminating-control
```

Repeat with `--chip esp32s3` and a new output path. The source wrapper
initializes a separate status cell to `-999`, records `main()`'s result,
then enters its own nonreturning completion loop. QEMU's remote protocol
checks the stop PC, that status cell and the compiler's trap cells. The
oracle finds a guest parked in that loop or in the firmware's stopped loop
by interrupting it every 50 milliseconds and reading its PC, and sets no
breakpoint there: QEMU runs every page holding a breakpoint one instruction
per translated block, and a completion loop sharing its page with libgcc's
soft float made `runtime/special-beta` ten times slower, past its limit.
Each observation counts those `looks` in its `guest_clock`. Normal
corpus images use the emitted assembly unchanged. Separate negative controls
exercise an illegal instruction, a debug break, an early debugger stop and
a premature firmware stop; the latter two cannot count as completion even
with zero status and no recorded trap. Trap controls also check the recorded
PC against the emitted instruction. The window controls exercise overflow and
underflow, round trips between two stacks with live recursive frames, and a
caller whose window is taken beneath a callee that passes stack arguments.
A double exception control raises an illegal instruction with `PS.EXCM`
set and checks that the recorded PC is that instruction's, which only
`DEPC` holds.

The corpus adapter reads the sole shared
[inventory](../../compiler/tests/cortex-m/corpus.json) and its retained
[counterparts](../../compiler/tests/cortex-m/counterparts.json). It executes
four standard optimization/specialization profiles and the additional
specialization profiles requested by fixture metadata. A run says its scope
in its first and last lines and in `result.json`: `FILTERED` for exact
`--fixture` or `--profile` selectors, which may be written `none/off` as
the log prints them, `UNLOCKED` for every row without `--tools`, and
`COMPLETE` for every row at every profile with the locked tools.
`--memory-profile` defaults to `sim`, the profile the gate runs; with
`chip` not every row fits the chips' own 128 KiB IRAM and DRAM,
and a row that does not fit and records no limit fails saying which
profile's map it overflowed and by how much, and that the gate runs `sim`:

```sh
python3 environments/xtensa/corpus.py \
  --refine "$REFINE" --tools "$TOOLS" --output "$OUT/focused" \
  --chip esp32 --fixture runtime/calls-return-through-the-abi \
  --fixture runtime/fibre-join-first-failure --profile none-off
```

A complete lane uses `--all` and `--tools` without fixture or profile
selectors, and reports `COMPLETE`. With `--shard=I/N` it makes the I-th of N
shares of those runs and reports `SHARD`: the N shards together are the
complete run, which is how the gate's three jobs a chip divide it. Run both chips separately.

Each guest has 20 seconds of its own time. That is the wall time since it
was continued less the time the host kept QEMU waiting to run, which Linux
reports per thread in `/proc/PID/task/TID/schedstat`, so a loaded host
slows a guest without failing it: the heaviest fixture,
`runtime/core-mem-blocks-alignment` on the ESP32-S3, needs about 11 seconds
alone and 16 beside two or four busy threads per hardware thread, when it
takes 32 and 70 wall seconds. A guest that waits for an interrupt is not
kept waiting, so it is bounded too. Each observation records its
`guest_clock`: the clock's kind, its seconds, the wall seconds, the
limit and the looks. On a host without schedstat the clock is the wall clock and says so.

A guest that ran and did not stop within its time is a `guest timed out`
failure, which retains its stop/register evidence in `timeout-remote.json`
and remains failed until investigated; it supplies no source or capacity
exemption. The `nonterminating-control` holds the oracle to that with a
guest that branches to itself under a three-second limit. A guest the host
kept from running for ten times its limit fails as `the host starved the
guest`, which is the host's, not the program's. A guest that never started,
its PC and address registers still those it held at reset when it was
interrupted, is started again once, each start's transcript and QEMU log
kept as `not-started-N.json` and `qemu-N.log`; a run that started the
second time records `"starts": 2` in its observation, and one that started
neither time fails as `the guest never started`. The assembler has a
budget of its own, 300 seconds, since GNU `as --auto-litpools` takes about
35 seconds on the corpus's largest program on a quiet host.
`result.json` contains the
aggregate verdict; each selected case has `verdict.json` and its build and
execution evidence. Source refusals require the inventory's exact diagnostic
codes and no assembly output. A failed execution stays failed until its
cause is fixed or an explicit target disposition establishes a real
boundary. Target overrides live in the shared inventory's `targets`
object, `"targets": {"xtensa": {...}}`, and are exposed to other tools by
`backend.disposition`; the Cortex-M lanes' `lanes` entries are the same
idea per lane. The lane compiles the ABI fixtures’ C peers with the
chip's windowed GCC, using its freestanding headers, the fixture's C options
and any pinned header inputs. It links the peer objects and the freestanding
copy, comparison and clear routines GCC can call for record values. A `restriction` row is built
as D986 has it and must stop where its `stops` says: refine's compilation,
then an ABI fixture's C, compiled by the chip's pinned GCC with the
freestanding contract, then the link and the oracle; a row that refine
refuses here, or that gets past its stop, fails, naming the `targets.xtensa`
entry to write. Each refusal's and restriction's `reason` in the results is
rendered for the selected chip and memory profile and names
`environments/xtensa/abi.py`, this target's own independent C controls.

```sh
python3 environments/xtensa/corpus.py \
  --refine "$REFINE" --tools "$TOOLS" --output "$OUT/corpus-esp32" \
  --chip esp32 --memory-profile=sim --all
```

Each case's image stays in its directory under `--output`, so two runs of
one chip and profile, one with the compiler built before a change and one
with the compiler after it, compare image by image with
`python3 scripts/compare_images.py BASE_DIR NEW_DIR`
([comparing the images two compilers link](../../docs/process.md#comparing-the-images-two-compilers-link)).

`--program PATH` runs a program of your own instead of the corpus, a `.ldn`
file or a module directory, with `--root DIR` for the roots it imports
from, at the corpus's four profiles, or the `--profile`s named, as the
[Cortex-M corpus's](../cortex-m/README.md) `--program` does. It is staged
as a corpus fixture is, with the lane's description and the oracle
wrapper, which calls its `main` for an `i32`, as a corpus fixture's
`public main: () -> (code: i32)` is called, and each run prints
what `main` returned or where the program trapped; no oracle is held. A
program that does not fit the profile's map says by how much, and the run
fails only when a profile could not be built or run. Repeat `--program` to
run several; two that share a file name are told apart by their
directories. `--library DIR` names the library for a `refine` copied out
of its build directory, for the corpus and `--program` alike; a compiler
that found none fails each run saying so, never as a changed verdict. Its
runs are no corpus evidence. The `--program` runner assembles and links
the staged source with libgcc. For a program using `linker.library` and
`linker.directory`, use `refine compile --emit=exe` so the driver resolves
the archives. The `archive_peer` example in [abi.py](abi.py) shows the
driver invocation and QEMU observation.

An example with a Landin entry follows.

```sh
python3 environments/xtensa/corpus.py \
  --refine "$REFINE" --tools "$TOOLS" --output "$OUT/mine" --chip esp32s3 \
  --profile none-off --program compiler/tests/fixtures/runtime/add-exits-with-its-sum/main.ldn
Xtensa programs of your own on esp32s3 at sim memory: not corpus evidence
Xtensa program: main.ldn none/off returned 42
```

The SIM profile declares 64 MiB of emulator RAM, separate code/data regions
and an 8 MiB stack. It retains the selected chip's actual ISA configuration;
it supplies no physical SRAM, PSRAM, cache or peripheral claim. Chip-machine
controls and physical runs retain their bounded internal-SRAM maps.
SIM uses QEMU's generic ELF loader with `cpu-num=0`, whose reset callback
selects the ELF entry; the runner independently verifies the initial PC
against that entry before continuing. The unchanged two-GiB static-array
fixture exceeds this virtual map too. Its existing selected-image limit
requires an actual capacity-only link failure corroborated by the retained
link map and object sections, and makes no execution claim. A row with
that limit is also met by a routine whose frame the selected stack cannot
hold: the lane builds with a firmware entry, where refine refuses such a
frame with L0507, and it records the limit when L0507 is the only code and
no assembly was written. That is no `refuse` row: a refusal is compiled
without an entry, where L0507 is not given.

Configuration and compatibility controls run separately:

```sh
python3 environments/xtensa/boundaries.py \
  --refine "$REFINE" --tools "$TOOLS" --output "$OUT/boundaries"
```

They compile real inline assembly blocks and invoke both strict assemblers,
including real compiler invocations with `--level` omitted for the ESP32 default.
Both accept emitted checked integer division and reject the optional `CONST16`; only the
S3 configuration accepts `SALT`, and only the ESP32 configuration accepts
the selected double-precision accelerator register instruction. The feature-level
source returns 6 on ESP32 and 7 on S3 through a `compiler.feature.salt` branch. The common
controls also assemble the same generated source with both configurations,
then link the original ESP32 object against the S3 memory map and matching
S3 libgcc and execute it on S3. The result establishes compatibility for
those emitted scalar operations and selected helpers. It does not establish
compatibility for arbitrary ESP32 assembly or the ESP32 helper library.

Independent vendor-C layout and calling-convention probes run beside them:

```sh
python3 environments/xtensa/abi.py \
  --refine "$REFINE" --tools "$TOOLS" --output "$OUT/abi"
```

Pass `--library DIR` here too for a compiler copied outside its build tree.
Both configurations check C sizes and alignments, integer and floating-point
carriers, aggregate register/stack placement, 12/16/20-byte returns and
sixteen-byte stack alignment. Handwritten assembly checks GCC's carriers.
These controls must return zero and a deliberate nonzero status, with no trap
and an intact stack guard. A separate [C peer](../../compiler/tests/fixtures/abi/xtensa-c-peer/peer.c)
is compiled into `libpeer.a` and linked by `refine compile --emit=exe` using
`linker.library("peer")` and `-L`. The program and its C peer check each
other's scalar and record arguments, register and hidden-pointer returns, and
calls through function pointers in each direction. The link map identifies the
archive member and each chip must return 42.
Both vendor configurations refuse C
`unsigned __int128`; sixteen-byte vector storage alignment is checked
separately and supplies no C integer-mode claim.

The same boundary command links every compiler-reserved libgcc helper root
and follows actual instruction PCs through all conditional branches and
calls. The audit retains the linked image, map, helper-library hash, root
list and each reachable instruction. It rejects undecodable instructions,
unresolved edges and instructions outside the reviewed state policy. This
checks that an interrupt wrapper preserving the integer windows, SAR,
loop registers and the single-precision bank with FCR/FSR also preserves
all state used by the selected helpers. It does not infer state use from
linear disassembly of literal pools and alignment bytes.
