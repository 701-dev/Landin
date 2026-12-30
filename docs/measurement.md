# Measuring generated code

This is the measurement contract for generated code: what the gate measures
of the code `refine` emits, where, and how a change is held to it. It is a
maintained reference. The choices it makes are decisions in `spec.md`'s
register under the toolchain, and the data is under
`compiler/tests/measure/`. `scripts/measure.py` measures and compares; its
`--help` names every command used below.

## What is measured

A **configuration** is a target, one of its CPU feature levels, a firmware
profile where the target has them, an optimization profile (`--optimize`
`none`, `size` or `speed`) and a specialization policy (`--specialize`
`off`, `auto` or `all`). Every native machine target is measured at every
level `refine targets --json` gives it, with the features each level
assumes, and at all nine profiles. Nothing in the data lists the levels: a
level the compiler adds is measured from the commit that adds it, and fails
the comparison as unrecorded until its baselines and its runner-table row
exist.

A **workload** is a program with an oracle. A run whose oracle fails is a
failed measurement, never a figure.

| set | workloads | runs on |
|---|---|---|
| hosted | the five Benchmarks Game ports of [`docs/benchmarks.md`](benchmarks.md) and the pidigits, regex-redux, k-nucleotide, n-body and spectral-norm ports of [`examples.md`](../examples.md); `measure-fibre-switches` and `measure-thread-switches`, two fibres taking turns through a chain of calls, on the main stack and on a started thread's, which pay the prologue's stack check on every call; and the library's seven parts, `library-numbers` to `library-crypto` ([The library](#the-library)) | every hosted target |
| firmware | `sieve-of-eratosthenes`, `merge-sort`, `binary-search` and `cmp-siphash-vectors`, which the firmware lanes already execute; firmware forms of fannkuch-redux and mandelbrot, new fixtures; and `fractional-q15`, `fractional-q31` and `fractional-f32`, one block of signal work in fixed point at each width and in soft float, with `fractional-angle-q15`, `-q31` and `-f32` and `fractional-sine-q15` and `-q31`, the trigonometry apart, which compare their costs (D3381); `fourier-q15` and `fourier-q31`, a 256-point transform and its inverse at each (D3824); `library-float` and `library-integer`, what of the library fits (D4057); each fitting the constrained 32 KiB reference | every firmware target and level |
| counterpart | prototype 5's firmware counterpart, which fits the constrained reference's 32 KiB at `size` and `speed` since D1567 | `cortex-m0`, on the 256 KiB description its lane uses (D1036) |

`compiler/tests/measure/workloads.json` names each workload, its fixture and
the set it is in. An existing fixture keeps the oracle it has: its status,
and its output where it has one. A new one brings its own, held by the
test program like any fixture's.

A firmware workload's size is measured on the image `refine` itself links,
with the entry `compiler/tests/measure/entry.ldn` that runs the fixture's
`main` and keeps its status: at the target's reference profile, the one a
program importing no description gets, except on Xtensa, whose workloads
link against the ESP32's and the ESP32-S3's own descriptions, the boards'
whose cycles the timing runs count. Its time is measured on the image the
timing lane runs: an emulator lane's own profile, or a board's RAM layout.

A hosted workload's **timing run** uses arguments large enough to be timed,
named in the same file. Its output is not the fixture's, so the output's
digest is recorded with the baseline and must be the same for every
configuration of every target; the thread program's output names no thread
order. A firmware program takes no arguments and prints nothing: its oracle
is its status, and the new firmware fixtures also leave a full-width
checksum in a named word that the emulator and the probe read after the run.

## Size

Size is the byte count of each allocated section of the linked image, read
from the image by `scripts/measure.py`'s own ELF, Mach-O and PE readers.
`measure.py size` removes each measured image and build report once
measured unless `--keep-images` is given, and defaults `--jobs` to at most
one worker per 2 GiB of available physical or cgroup memory (up to the
processor count). Debug sections, symbol and string tables, `.comment` and
notes are not allocated and not counted; a PE section counts its size in
memory, and the DWARF sections a MinGW link keeps under long names are
left out. For a firmware image the build report's `flash_used`, the load
segments' extent, is kept beside the sections. The report's routine
counters count emission sites, not bytes, and are not compared.

The linker is part of the image. Each size baseline records its
**environment**, the linker's own version line and the pinned environment's
name. When a runner's image moves Darwin's `ld` or FreeBSD's toolchain, a
measurement that still matches its baseline passes and names the new
environment; one that differs fails, saying the environment moved and that
`record --from-run` takes the new figures, exactly as a compiler change
would. No growth passes in the window between the two.

Emission is deterministic, so size has no tolerance. A section that differs
from the base commit's baseline in either direction fails, unless the
candidate's own baseline files record exactly the measured figure for that
key. Changing those files is the declaration, and their diff names each key
it changes; the comparison prints those keys grouped by target, level and
profile with their base and new totals, and the commit message says why. A
smaller image is declared the same way, so a later change cannot grow back
into it unnoticed. The base is the merge base with `main` for a branch and
the first parent for a commit on `main`.

`scripts/measure.py record --from-run RUN` writes the figures a gate run
measured, read from its artifacts, into the candidate's files, so a change
seen on Darwin or FreeBSD is recorded from a Linux checkout. `--key` limits
it to named keys.

On a branch the comparison reports rather than fails (D2854). Every
event but `main`'s gives `compare --report`: an undeclared or unrecorded
key is listed in the run's summary and in `moves.json` beside the figures,
kept in the same artifact, and the lane passes; the aggregate counts them
in one `unrecorded figures` annotation. So an emission change costs one
gate, not one to fail and one to record. The steps:

1. Push the change; its gate passes and its summary names the moved keys.
2. `scripts/measure.py record --from-run RUN` in the candidate, and for the
   boards' cycles `environments/boards/timing.py record` of the run's
   `measure-cycles` artifact; commit the files alone, the message saying
   why the figures moved and `Gate: explanatory`.
3. Push it. Its `inputs` job reads the run's artifacts and reuses the
   run's pass when every reported key is recorded with exactly its figure
   and no other entry changed, except to the run's figure or by leaving a
   key no workload measures any more; anything else runs every lane.

A pass that reported a move is reused by that commit alone; `item.py
promote` refuses a head whose gate or boards reported one, and main's push
refuses the tree in `inputs` when the pass or boards it would take
reported a figure no baseline there records. On `main`, the schedule and a
dispatch from it, the comparison fails as before.

Configurations whose images are byte-identical are measured once, for size
and for time; the others cite it by the image's digest. A wall pair whose
candidate image is byte for byte the base's is recorded as identical and
not timed: it can only measure the runner, which once judged an image
against itself 2.04 times slower on a single sample. Every timed image runs
once untimed before its samples, since macOS vets a newly linked program
on its first launch.

### Certificate verification and TLS on firmware

The Cortex-M and RV32 corpus lanes hold
[`library-shared-x509`](../compiler/tests/fixtures/runtime/library-shared-x509/main.ldn)
to a 32 KiB flash ceiling at `size` and `speed`, except that the RV32
lanes hold it at `speed` alone. RISC-V's register placement at `size`
keeps copies its `speed` placement avoids, and with the 32-bit Curve25519
field (D7943) the RV32 image at `size` exceeds 32 KiB. The program
verifies a client certificate against its issuer and rejects a changed
signature. These are loaded bytes for the whole program, including both
certificates and the lane startup code. The ceiling applies even on the
M7's larger map.

| Map | size/auto | speed/auto |
|---|---:|---:|
| Cortex-M0 reference | 30,273 | 30,569 |
| M7 (mps2-an500) | 28,753 | 29,657 |
| M33 (mps2-an505) | 28,649 | 29,553 |
| esp32c3 | 33,657 | 32,297 |
| sifive-e | 33,401 | 32,041 |

To repeat a measurement, run
[`backend_corpus.py`](../environments/cortex-m/README.md#the-corpus-inventory)
with `--case runtime/library-shared-x509` and the desired `--lane`.
Omit the lane for the M0. On that map the stack paint showed 2,908
bytes used at `size/auto` and 2,932 at `speed/auto`. The assembly for
`main` saves 24 bytes, allocates 600 and passes 16 on the stack to
each of its two calls to `verify`. Those are its only calls. Subtracting
640 gives observed peaks of **2,268 and 2,292 bytes** below entry to
`verify`, including its callees. Paint records writes on this path and
cannot establish a worst-case stack bound.

The [TLS client](../compiler/tests/measure/firmware/tls-client/main.ldn)
links `tls.connect` with a test anchor, `h2` as its sole ALPN name, an empty
memory transport and a static stream. The shared handshake routine also
brings in `ed_sign`, even though the program calls only the client API.
Its Cortex-M33 map reserves 128 KiB each for flash and RAM, including 64
KiB of stack. At `size/auto` the build report
gives **67,844 bytes of flash and 49,864 bytes of static RAM**. This link
measurement exercises no connection. To reproduce it from the repository
root with the locked Arm compiler on the path, run

```sh
client=compiler/tests/measure/firmware/tls-client
refine compile --target=cortex-m0 --level=armv8-m.main --firmware-entry=start \
    --toolchain="$(command -v arm-eabi-gcc)" --root=. --root="$client" \
    --emit=exe --optimize=size --specialize=auto --build-report=tls.json \
    "$client" -o tls.elf
```

## Time

How time is measured depends on where the code runs. Each way is a
**class**, and the runner table gives every target/level pair its classes.

| class | where | the figure | compared with |
|---|---|---|---|
| `wall` | a native hosted runner | the median wall time of the timing run over several fresh copies of each executable, each copied to a new path before it runs, since placement alone moved a run by up to 50% | the base commit's own images, built in the same job by the base's compiler and run interleaved with the candidate's |
| `cycles` | a board on the rig, in a RAM run | the core's counter, started by the probe and read by the program itself just before `main` and just after it returns; the probe stops the program at the return with a breakpoint and reads the two words; the lower median of three runs, and a count past 2³¹ fails rather than risk a wrap | the committed baseline of the same board, clock and RAM placement, within the port's tolerance from its noise study |
| `instructions` | an emulator | the instructions the program's own code executed, counted by a QEMU plugin of the repository's own over the image's address range | the committed baseline of the same emulator |
| `size-only` | an emulator whose count is not the program's | nothing: the target records size alone | — |

A `wall` figure is compared in pairs because the hosted runners are not one
machine: GitHub gives a job one of several processor models and moves its
image weekly, so a committed figure would rarely meet a run on its own
processor. The ratio of candidate to base in one job, on one processor,
is what the tolerance judges. A workload the candidate adds has no
fixture in the base's tree and so no pair: the commit that adds it names
it new and times it from the next. Each side's runs of a workload must
print one result, which shows each did its whole work; the two sides may
differ, as when a library routine rounds a printed figure otherwise, and
the pair is timed all the same, `time.json` naming the workload and both
results under `changed_outputs`. The committed `wall` figures record the
processor model and image beside the median, a trend and not a threshold.

The `cycles` counters, each enabled by the probe before the run:

| board | core | counter |
|---|---|---|
| RP2040 | Cortex-M0+ | the chip's 1 µs timer, `TIMERAWL`, at the 12 MHz crystal, twelve cycles a count; the M0+ has no cycle counter |
| RP2350 Arm | Cortex-M33 | DWT `CYCCNT`, after `DEMCR.TRCENA` and `CYCCNTENA` |
| STM32H753 | Cortex-M7 | DWT `CYCCNT`, likewise; it wraps after 9 s at 480 MHz, so a run stays shorter |
| RP2350 Hazard3 | RISC-V | `mcycle`/`mcycleh`, with `mcountinhibit` cleared |
| ESP32-C3 | RISC-V | the vendor counter `mpccr`, after `mpcer` and `mpcmr` select cycles |
| ESP32-C5 | RISC-V | `mcycle`, with `mcountinhibit` cleared, as ESP-IDF reads it on the C5 |
| ESP32, ESP32-S3 | Xtensa LX6, LX7 | `CCOUNT` |

A `cycles` key includes the board, its clock and where the code ran, since
the same image costs a different count from another RAM. The helper moves
the RP chips to their 12 MHz crystal, as each board's application does,
and reads and decodes the others' clocks. The counter is read by the
program rather than the probe because the ESP32-C3's `mpccr` runs while
the hart is halted, so a probe's span carried 130,000 to 190,000 cycles of
its own against a program's 4,600 to 19,000. The study in
`compiler/tests/measure/noise/cycles.json` found the ESP32, ESP32-S3,
ESP32-C3 and Hazard3 exact, the M33 within 0.05%, the C5 within 0.31% and
the RP2040 within one count; the M7's first run after a load is up to 10%
high, the second up to 26 cycles and the runs after it equal, which the
lower median of three and the port's floor of 40 cycles absorb.

Every board but one is timed where `--firmware-layout=ram` places its
image. The STM32H753's RAM layout puts text, data and stack in the AXI
SRAM, which the M7 reaches uncached, and there the code's place decided
its cost: the same sieve moved 2 bytes at a time took 7,317 to 10,652
cycles, with a period of 32 bytes, and a load soon after a store to the
stack stalled. All ten of its recorded slowdowns with equal or fewer
instructions were these. So `timing.py build` links its images with
refine's derived script moved to the M7's tightly coupled memories, text
and read-only data in the ITCM and data, BSS and stack in the DTCM, where
the same sweep moves a figure by under 0.6% (D2227); its key's placement
says so, `text:itcm,data:dtcm,stack:dtcm`. The ITCM is also where the
board's own description places its text when it boots.

A board's images are identical when their loaded segments and entry are,
whatever the ELF file's debugging information says.

An `instructions` count is deterministic where the emulator runs the
program alone: QEMU's user mode for RV64, given an environment of
`QEMU_CPU` alone since the runtime's start walks every variable, and an
address space QEMU reserves itself (`-R`), since a heap the host's kernel
placed differently once in about fifty runs took another 7,200
instructions of 159 million, and the Cortex-M lanes' machines. The study
in `compiler/tests/measure/noise/instructions.json` counted every hosted
workload on RV64, the thread program among them, and every firmware
workload on each Cortex-M machine five times or more, with no spread, and
the Cortex-M counts are the same with `-icount` and without. A count is
taken at the fixture's own arguments: it is exact at any size, and the
timing arguments would cost hours of emulation. Espressif's QEMU, which
runs the RV32 and Xtensa lanes, is built without plugins, so those levels
are timed on their boards and record size alone under emulation. FreeBSD
arm64 runs as a whole system under emulation, its kernel and timer in any
count, and records size alone.

The plugin, `compiler/tests/measure/qemu/count.c`, declares the dozen
calls it makes rather than including QEMU's header, which needs glib's
headers and which not every QEMU ships (the Cortex-M lanes' archive has it
under `include/`, D2572; D1379); `scripts/measure_count.py`
builds it for the plugin interface the running QEMU accepts, the version
the two in use differ by, and its `check-header` holds the declarations to
a QEMU's own header.

Each class's tolerance comes from a noise study recorded on its runner
before the gate enforces it: the same tree measured repeatedly, its spread
kept in `compiler/tests/measure/noise/`, and the tolerance set above it.
Until a class has its study its comparison reports and does not fail. A
`wall` pair past its tolerance is timed again with three times the samples
and judged on that, since the second A/A run of x86-64 drew one pair at
1.085 with no change to the emitted code, and one already past twice its
tolerance after a single sample of each side is judged on that sample, so
a grossly slower candidate is a verdict rather than a job that runs out
its time; the tolerances, in `compiler/tests/measure/noise/wall.json`,
are 10% on `ubuntu-24.04`, 6% on `ubuntu-24.04-arm` and 40% on `macos-26`,
whose virtual M1 spread to 1.198. The `instructions` class's study found
no spread, so it is held exactly, as size is.

Each target's configurations are timed in shards, `measure.py time
--shard K/N`, one gate job each: six on x86-64, four on arm64 and macOS.
A shard is a set of whole units, a level's workload at every profile, so
a profile's image the same as another's is still timed once, and the
units are dealt heaviest first by each workload's `pair_seconds` in
`compiler/tests/measure/workloads.json`, the seconds one pair took to
time on x86-64, so the shards end together; the N shards are every
configuration once. A single job a target took up to 155 minutes once the
library's workloads were timed, 105 of them timing and 38 building 918
images; a new workload's `pair_seconds` is its time on the job's log,
whose pairs print as they finish.

That timing and re-timing are a pair's first attempt. Once every pair is
timed, a pair still past its tolerance is handled in three steps. The
first retries the pair where the gate allows a retry (`scripts/noise.py`,
off `main` and the schedule): timed again on a fresh interleave of three
times the samples, at most twice, and judged on its last attempt. No
retry starts that would end past `--deadline`, which the job sets 100
minutes after its start in `LANDIN_MEASURE_DEADLINE`. `time.json` keeps
the first attempt and each retry, and the job's summary names the pair
with each ratio.

The second holds the base to itself. A base whose median moved against its
own earlier timing in the run, or whose own runs spread, by more than the
tolerance, is the runner moving, since the base's image is the same bytes
wherever it runs. The pair is reported as `NOISE`, naming how the base
moved, apart from a `SLOWER` candidate, and still fails.

The third counts both images' instructions at the timing run's own
arguments and input, under QEMU's user emulation as `measure.py count`
counts them. The same count on both sides is `PLACEMENT`, the time moved
by where the code lies, and fails nothing; differing counts are named
beside the failure. At most four pairs a run are counted, shared among its
shards and rounded up: one a shard of four or six. Only the `linux-x86-64`
job installs the pinned `qemu-user`: the nix-packages cache has none for
`aarch64-linux`, so `linux-arm64` reports such a pair uncounted, and macOS
has no user emulation of its own programs, nor processor counters a hosted
runner's program may read.

The same counter answers a contributor's question about one routine.
`scripts/measure.py count` (or `scripts/measure_count.py count`) runs a
firmware or RV64 program under its
lane's emulator and prints the instructions executed in all, and between
two symbols with `--from` and `--to`. It counts a `linux-x86-64` or
`linux-arm64` program the same way, under QEMU's user emulation with its
`max` CPU: those lanes time their programs on their own hardware, and a
count is what tells two builds apart on a shared host whose wall time
varies by a tenth. The Cortex-M corpus's `--program`
option (`environments/cortex-m/backend_corpus.py`), which runs any `.ldn`
file or module directory, prints the same count for each program it runs,
which is what choosing between implementations by their cost on a
firmware target needs. `count` builds and counts in one step when given
`--fixture` (a directory under `compiler/tests/fixtures`) or `--source`
(a `.ldn` file or module directory, with `--root` for its roots) in place
of an image, at `--level`, `--optimize` and `--specialize` and with
`--refine` or `$LANDIN_REFINE` naming the compiler. The level is
`refine`'s or a lane's own name for one, and the lane's name says its
description: `armv7e-m+fpv5-d16` builds for the MPS2 AN500's
double-precision float unit and runs on that machine:

```sh
python3 scripts/measure.py count --target cortex-m0 \
    --level armv7e-m+fpv5-d16 --fixture runtime/firmware-mandelbrot \
    --optimize speed --refine "$REFINE" --output /tmp/count
```

A hosted program is built the same way and counted with the arguments
after `--` and the input `--stdin` names, rather than its fixture's own,
so that a benchmark runs at the size the question needs. On either kind
of target, `--library` names the library for a `refine` copied away from
its checkout, such as a base compiler kept to compare against, and a
build that finds none says so:

```sh
python3 scripts/measure.py count --target linux-arm64 --level armv8-a \
    --fixture runtime/benchmark-game-mandelbrot --optimize speed \
    --refine "$REFINE" -- 500
```

## Runners

| target | level | classes | runner |
|---|---|---|---|
| linux-x86-64 | x86-64-v1, v2, v3 | `wall` | `ubuntu-24.04` |
| linux-x86-64 | x86-64-v4 | `limit`: no hosted runner is promised AVX-512 | — |
| linux-x86-64 | x86-64-v3-crypto | `limit`: no hosted runner is promised AES-NI and SHA | — |
| freebsd-x86-64 | x86-64-v1, v2, v3 | `wall`, in the lane's KVM guest | `ubuntu-24.04` |
| freebsd-x86-64 | x86-64-v4, x86-64-v3-crypto | `limit`, as Linux's | — |
| linux-arm64 | armv8-a, armv8.1-a | `wall` | `ubuntu-24.04-arm` |
| darwin-arm64 | armv8-a, armv8.1-a | `wall` | `macos-26` |
| freebsd-arm64 | armv8-a, armv8.1-a | `size-only`: the guest is emulated | — |
| windows-x86-64 | every level | `size-only`: sections measured from the llvm-mingw link on Linux; no lane times an image | — |
| windows-arm64 | every level | `size-only`, as x86-64's | — |
| linux-rv64 | every level | `instructions`, QEMU user mode | `ubuntu-24.04` |
| cortex-m0 | armv6-m | `instructions` on the micro:bit machine; `cycles` on the RP2040 | `ubuntu-24.04`; the rig |
| cortex-m0 | armv7-m | `instructions` on MPS2 AN385 | `ubuntu-24.04` |
| cortex-m0 | armv7e-m | `instructions` on MPS2 AN500; `cycles` on the STM32H753 | `ubuntu-24.04`; the rig |
| cortex-m0 | armv8-m.main | `instructions` on MPS2 AN505; `cycles` on the RP2350 | `ubuntu-24.04`; the rig |
| rv32 | rv32imc | `cycles` on the ESP32-C3; `size-only` under Espressif's QEMU | the rig |
| rv32 | rv32imac | `cycles` on the RP2350's Hazard3 and the ESP32-C5; `size-only` under emulation | the rig |
| rv32 | rv32imac_zbb_zbkb | `size-only` (Hazard3 Zbb/Zbkb is timed by the crypto board suite) | — |
| xtensa | xtensa-esp32 | `cycles` on the ESP32 | the rig |
| xtensa | xtensa-esp32s3 | `cycles` on the ESP32-S3 | the rig |

`compiler/tests/measure/runners.json` holds this table as data, and
`scripts/measure.py runners` checks it against every target/level pair the
compiler gives: a pair with no row fails. A runner that lacks a feature its
row's level needs fails the timing job rather than reclassifying the level.
A `limit` row has a register row with its activation; it is never a skipped
measurement or a lower level measured in its place.

## Baselines

Baselines are committed JSON under `compiler/tests/measure/baselines/`, one
file per target and class, keyed by level, firmware profile where there is
one, optimization profile and workload, with the environment or runner class
and, for time, the processor model, image, sample count and spread. A
candidate is compared with its base commit's baselines, never its own.

## Showing that the gate holds

The exit evidence is three runs of each class's comparison: one of an
unchanged tree, which passes, and one each of two demonstration branches,
which fail. Each branch is cut from `main` once the measurement and its
baselines are there, so a difference fails as undeclared rather than
unrecorded; it is never promoted, and has one commit in the target-neutral
lowering: one adds to every routine a block reached only when a volatile
load reads a value it never holds, making every image larger; the other
adds at each routine's entry a loop whose count is a volatile load, longer
than any class's tolerance, making every workload slower. Neither can be
removed by the optimizer, and the comparison itself shows each present in
every profile's image. The runs are named in the item's `Done:` paragraph.

## Cost

Size runs on every push, in jobs that already have the target's linker:
the Linux, RV64 and firmware targets in one job inside the pinned
environment, Darwin on its native runner and FreeBSD beside its lanes.
The instruction counts, exact and a few minutes each, run on every push
too: RV64's in the same job, Cortex-M's in the `cortex-m` job, which has
the lanes' tools. Wall time and board cycles run on the daily schedule
and on a dispatch, `scope=boards` included, in timing jobs beside the
boards, unless a passed dispatch on the branch already timed the same key
over the same base (D1649). The pilot over the whole matrix, recorded in
`compiler/tests/measure/pilot.json`, gives each job's minutes, the jobs it
adds against the limit it ran under, 20 concurrent jobs and 5 macOS (60
and 15 since 2026-11-20), and each class's noise, before any tolerance is
enforced.

## Reports

The stage report says where a program's compile time goes among its
sources, and its `emission` row's steps where emission's goes among the
optimization passes, their verification, the backend, the check of the
assembly text and the toolchain (D4481). Which compiler build made a
report matters: the debug compiler verifies after every pass and the
release compiler once (D4480), and `compiler/ada/README.md`'s profiling
recipe says which to measure. The stack report's format becomes
`landin-stack-report-2`, in which each frame quantity has the build
report's name: `frame_bytes` is what a routine's prologue reserves and
`stack_bytes` its whole stack. Version 1's `frame_bytes` was the whole
stack, so a consumer that reads it by name must ask for the version.

## Measuring refine itself

A change to `refine`'s own speed is measured in the build a user runs,
the release compiler, built by
`LANDIN_BUILD_MODE=release ./scripts/dev-build.sh --compiler-only`, and
in refine's own instructions, which `perf stat -e instructions:u` counts
around `refine compile` and which repeat to a tenth of a percent on a
loaded host where processor time does not. Without hardware counters,
screen generated programs with `scripts/measure.py count` under QEMU as
described above. That count measures the program, not the compiler.
For compiler timings alternate the two release builds on one dedicated
machine. Even two machines of the same type can clock differently.
The debug compiler is the one the test lanes and the build-modes
comparison pay for. Its instruction count is eight to ten times the
release compiler's, and it verifies the IR after every pass where the
release compiler verifies it once (D4480), so a figure names its build. A
change meant to alter no output proves it with the emitted bytes of both
compilers before and after, as `docs/process.md` shows under "Proving a
change emits the same bytes". The stage report says which stage, and
inside emission which step, to profile first; `compiler/ada/README.md`'s
profiling recipe takes it to the routine.

### On-demand timing with measurebox

An item may rent one Hetzner CCX33 without asking. The project shares
one server at a time. Use the configured rental host, with
`PASEO_AGENT_ID` set. From the checkout, give the command to run after
`--`. For example, to compare a commit with itself before measuring a
change, choose a fresh log directory and run:

```sh
python3 scripts/run_logged.py --detach --light --require-scope --limit 8400 \
  --output "$HOME/timing-control" -- python3 scripts/measurebox.py run control \
  --base HEAD --candidate HEAD -- python3 scripts/library_costs.py run \
  --refine '{refine}' --core 3 --part data --only cmp-hash-word --only sort-u64 \
  --output '{out}/library'
python3 scripts/run_logged.py --wait "$HOME/timing-control"
```

Use committed revisions. The driver installs Nix with the project cache and
sends each commit and its tree without parent history. It checks out the
original revisions on the server, builds both release compilers and
runs three base/candidate pairs on CPU 3. Each command runs in its own
revision's tree. It receives the compiler path for `{refine}` and a fresh
directory for `{out}`. The driver log gives the path to the fetched
results directory. Look there for `base.commit`, `candidate.commit` and
the CPU report in cpu.txt. Each run has its own directory, from
`0-base` to `5-candidate`,
with `load`, `seconds` and `stdout`. Compare the difference with the spread
across runs. Keep the driver log for setup errors and stderr.

Report `hours` from the rental host's `deleted` row in
`~/.local/state/landin/measurebox/rentals.jsonl`. When the primary finds
the server already gone, it records the time it confirmed the absence
and marks the duration with `"upper_bound": true`. If the backup deleted
the server, use its `deleted` row for the same `lease` on the backup host
instead. Otherwise report the upper bound as such.

For interactive tuning use `python3 scripts/measurebox.py hold ITEM`,
then `ssh ITEM` and `drop ITEM` with the same script. A hold prepares Nix
and leaves the machine ready for your files. `list` shows project servers
and SSH keys. Both `run` and `hold` default to two hours from provider
creation, setup included. Set `--hours` up to 3.75 at creation. There is
no renewal. By default an existing CCX33 or unavailable capacity stops
the request. Add `--wait SECONDS` to retry before creation and allow for
that wait in the wrapper limit. A fixed server name prevents two
simultaneous requests from both succeeding. Retire older rental scripts
that use other names before enabling this tool.

#### Operating the reapers

Each host needs its own protected `~/.config/landin/hetzner-cloud.env`
with `HCLOUD_TOKEN=...` for the same project. Only the local API client
reads it. On **both the rental host and the backup host**, install an
executable `~/.config/landin/measurebox-notify`
that forwards one alarm on stdin to the manager and exits zero on
delivery. Failed alarms stay under `~/.local/state/landin/measurebox/`.
A refused request, such as a mistyped item or an inactive timer, prints
the reason to the caller. Reaper and cleanup failures raise alarms.
Schedule these commands from a stable checkout with Python 3.12 or later:

- On the rental host, run `python3 scripts/measurebox.py reap --timer`
  at boot and every five minutes with the user timer
  `measurebox-reap.timer` and linger enabled. The driver cleans up on exit
  and SIGTERM. The timer deletes a run when its driver scope is
  inactive. During hold setup it checks the driver's lock and deletes
  the server if the driver dies. Once setup succeeds it deletes the hold
  when its agent is archived. When Paseo is unreachable the time
  limit still applies. Rentals require an active timer and a successful
  scheduled pass within 15 minutes. A plain `reap` cannot refresh it.
- On an independent host, run `python3 scripts/measurebox.py reap --backup`
  on the same schedule. It uses only provider time of creation and the
  labelled duration, plus five minutes. The primary caps expiry at 3 h
  45 min and the backup at 3 h 50 min, leaving time for retries before
  four hours. Provider outages can delay deletion. Check alarms and
  verify disappearance with `list`.
- Run `python3 scripts/measurebox.py reap --daily` daily on the primary
  to report unmanaged resources. Only keys and servers with the tool's
  ownership and rental labels qualify for deletion.

Before relying on the timers, check a second request is refused during
the control run. Kill a driver and verify the primary removes its rental.
With a short hold, stop the primary timer, check new requests fail and
verify the backup deletes by time. Restart the timer and check `list`
for leftover servers and keys.

## The library

The library's own code is measured the same way, so that a later change
to it is held as the compiler's emission is. Each of the seven
self-contained parts has one hosted workload, `library-PART`, whose
program `runtime/measure-library-PART` runs each of the part's
operations: the numbers (`core/math`, `numeric/complex`,
`numeric/special`, `core/big`, `numeric/polynomial`), linear algebra
(`numeric/dense`, `numeric/sparse`, `numeric/geometry`), the numerical
methods (`numeric/fourier` to `numeric/learn`), text (`core/text`,
`strings/unicode`, `strings/encoding`, `strings/regex`, `strings/locale`),
data (the containers, `core/sort`, `core/cmp`'s SipHash, `core/bits`,
`core/random`, the allocators and `hosted/heap`), wire (`core/json`,
`core/cbor`, `core/msgpack`, `core/csv`, `core/toml`, `core/data/xml`,
`strings/base64`, `strings/hex`, `strings/url` and `core/date`'s text, and
`core/compress`) and crypto (`core/sha2`, `core/sha3`, `core/blake3`,
`core/hmac`, `core/chacha`, `core/gcm`, `core/curve25519`, `core/x509`,
`hosted/trust` and `core/tls`).
Every firmware workload must fit every firmware target and level so that
the same programs can be compared on the smallest board and its larger
counterparts. A hosted size probe has no such constraint.
Two firmware workloads, `library-float` and `library-integer`, run the
freestanding parts that fit the 32 KiB reference. They are in the sets of
`workloads.json`, so their size, instructions, wall time and cycles are
held exactly as the other workloads' are, on every target the set runs
on, and their baselines are beside the others (D4057).

A workload's program takes the operation and a count of repetitions:

| arguments | runs |
|---|---|
| none | every operation once at its small size: the fixture's oracle, and the run the instruction counters count |
| `OP REPS` | operation OP, REPS times at its stated size |
| `all REPS` | every operation, REPS times each: the timing run |

Each operation prints one line, its name and a result folded over its
repetitions, so that no repetition can be removed. Inputs are made in the
program by splitmix64 from a seed of the operation's own.

To compare four participants with a serial call on Linux, run
`python3 scripts/library_costs.py dense --refine PATH --cores 4-7 --output DIR`
with four available physical cores. The five runs alternate which call
comes first. Each times the same column-major `f64` matrices with the
monotonic clock, including thread starts and joins. The triangular solve
uses a 512 by 512 block, the product and LU, Cholesky and QR use 1536 by
1536 matrices. Each pair must agree at every matrix entry.
A sample fails if fewer than three threads start for the operation or
any share falls back to the caller. The command
writes the samples in nanoseconds and the ratio of the serial median to
the threaded median to `DIR/results.json`.

The workload times the part as a whole. What each operation costs against
the library a C programmer would reach for is measured apart, by
`scripts/library_costs.py`, from a reference program for each part,
`compiler/tests/measure/library/PART.c` or `.cc`, which takes the same
arguments and computes on the same inputs; `PART.json` beside it names
each operation's module, stated size, reference routine and how the two
results must agree. An operation's cost is the median time of `OP R` less
that of `OP 0`, which makes the inputs and runs nothing, over R, each run
a fresh copy pinned to one core and the two programs interleaved; R is
chosen from Landin's own runs, grown until a run's difference from `OP 0`
stands out of the setup's noise and then sized so that a run takes about
0.3 s, and both sides run the same R (D4058); `--reps R` fixes R instead,
so that a tree before a change and the tree after it are timed at one R.
`--level LEVEL` builds the Landin programs at a CPU feature level rather
than refine's default, and `--option NAME=VALUE` overrides a build option
for them, `library_kernels=false` for the library's ordinary code without
the forms it writes for the level (D4980); both are recorded in the run's
`results.json` and named in its report, so a level's gain is measured as
the baseline's is. The run also records the commit, dirtiness and source
digest the refine it timed was built from (`refine version --json`), and
its report names the commit, since `--version`'s short revision is not one
a reader can find. The references are msun's routines as
openlibm packages them, GMP, OpenBLAS with its LAPACK, FFTW, RE2, PCRE2,
ICU, GSL where none of those has the operation, and a plain C loop where
no library has it, each at nixpkgs' version at `flake.lock`'s revision,
built with `-O2 -march=native` and held to one thread (D4059); D6917
names the wire and crypto parts' references, with portable C libraries
beside accelerated ones for crypto.

The numerics part, selected with `--part numerics`, measures R34's
machine numbers against C written with GCC's built-in types:
`u128` and `i128` products, quotients by 64- and 128-bit divisors,
remainders and a carried sum against `unsigned __int128` and `__int128`;
`numeric/reduced`'s conversions between `f32` and `f16` or `bf16` against
`_Float16` and `__bf16`, on normal values and on mixed sets that include
ties, subnormals, NaNs and infinities; `core/mem`'s masked image and audio
kernels with `reduce_each` against plain loops at 4,117, 65,557 and
1,048,597 elements; and `core/view`'s transpose copy, crop and reversed
read of a 1024 by 1024 `f64` matrix against a C loop over a raw pointer
with strides read from volatile storage. A part's `variants` build the same
reference again: `clang` uses the environment's Clang and `o3` adds `-O3`.
The Clang build leaves out the reduced conversions, which it is never
asked for, because Clang 19 on arm64 with SVE stops in instruction
selection on the vectorised bfloat16 narrowing loop.
An operation's `second_reference` may list several references, each naming
the variant that answers `OP@NAME`. `u128-multiply-wide-u64` uses the data
part's `bits-multiply-wide-u64` inputs and, at its small size of one rep,
returns the same checksum.
Each `view-` operation has a `slice-` counterpart that runs the same loop
over the plain slice. An operation's `against` names another operation in
its part, and the report's "Landin against Landin" table gives the Landin
time ratio. This yields the `u128`-over-`core/bits` multiple and the
overhead of each view relative to its slice.

Each rep changes its inputs by mixing in the rep number, changing a level
or gain, or alternating between two inputs. Before the next rep writes, it
reads back everything it wrote. A narrowed or widened NaN is
folded as the canonical quiet NaN. `numeric/reduced` canonicalizes NaNs,
while C keeps their payloads. The C reference is built with
`-ffp-contract=off`. Its program lives under
`compiler/tests/measure/library/runtime/`, outside the gate's fixture tree,
so no baseline holds it.

The native comparison reports compression, Unicode scripts, X.509, TLS
and SQL separately so their ratios leave the earlier means unchanged.
Select them with `--part wire`, `--part text`, `--part crypto` or
`--part sql`. The two SQL programs link the same SQLite from the flake
and use an in-memory table. Each statement is prepared for one execution.
The point and scan setup includes populating the table. The SQL driver
lives under `compiler/tests/measure/library/runtime/` because the other
hosted targets need no SQLite installation.

The corpora part, `--part corpora`, times `core/compress` on three files
of the Silesia corpus: `dickens` (English prose), `xml` and `x-ray` (a
16-bit medical image). The files carry no licence that lets the
repository hold them. `corpora.json` therefore pins each by URL and
SHA-256, and the run fetches it into the input cache, decompresses it
from bzip2 and checks the result's SHA-256. Each program takes the files
by path after `OP REPS`, so this part has no `all` and no workload. Its
fixture lives beside the SQL driver's, under
`compiler/tests/measure/library/runtime/`. With no argument it runs over
8 KiB of words made in the program. Each `inflate-` operation decodes the
raw DEFLATE stream that Python's zlib makes of the file at level 6, the
default most streams are written at. The run writes this stream and
records its length and SHA-256. zlib is the primary reference. zlib-ng
and libdeflate, both dispatching to the CPU's kernels, and miniz's
`tinfl` are further references, named `OP@zlibng`, `OP@libdeflate` and
`OP@miniz`. Each `deflate-` operation encodes the file with fixed Huffman
codes, against zlib's level 1 with `Z_FIXED` and miniz's `tdefl` at
level 1 with `MZ_FIXED`. An encoding's checksum folds each rep's
encoded length, which differs between encoders by design, so its
results are not compared. After the last rep, and in `OP 0` after the
one encoding made before the reps, zlib decodes the output to the file,
or Landin's decoder for Landin. A decoding operation folds the decoded
length and every 4096th byte, which must agree. After the last rep the
decoder it names decodes the whole stream once more and checks every
byte against the file. A program whose check fails exits nonzero, which
fails the run. The run records each file's encoded length under
Landin's fixed codes and under every reference and level.

The wire run records the log's compressed length for Landin, zlib at
level 1 with fixed codes and zlib's default. Separate native programs
round-trip the same message through Landin and static miniz. The text
run builds the same ASCII pattern with lean and default regex options.
The hosted size lane also measures both script variants at every level
and profile. The sizes include the whole linked programs. Their
differences include any code and tables the options bring in.

The images part, `--part images`, times `core/qoi`, `core/png` and
`core/jpeg` within what they accept: QOI whole, 8-bit non-interlaced
gray, RGB and RGBA PNG, and baseline JPEG, decoded at 4:4:4 and 4:2:0 and
encoded at 4:4:4. The inputs are four photographs of the Kodak suite.
They are not in the repository: `images.json` pins each by URL and
SHA-256, and also pins the SHA-256 of its decoded 8-bit RGB pixels. The
run fetches them into the input cache. The reference program's `prepare`
command then makes each operation's inputs with libjpeg-turbo's SIMD
off: a gray image (BT.601 luma), an RGBA image whose alpha falls in steps
from the centre, qoi.h's QOI and libpng's default PNG of each, and
libjpeg-turbo's quality 90 JPEGs at 4:4:4 and 4:2:0 with their accurate
integer (`JDCT_ISLOW`) decodings. The run records every made file's
SHA-256, so two hosts can be shown to have timed the same inputs. An
operation's `files` name the inputs it takes, one group an image, after
`OP REPS`; the part has no `all` and no workload, and its fixture lives
beside the SQL driver's. Each rep converts all four images. Before the
reps, each program converts them once, so `OP 0` reads and checks as
`OP R` does.

After the last rep, each program checks that rep's whole output. QOI and
PNG decoding must give the pixel file exactly. QOI encoding must equal
qoi.h's file byte for byte and decode back. PNG encoding must decode back
exactly, by libpng, or by `core/png` for Landin. JPEG decoding must lie
within PSNR 40 dB (a mean squared error of at most 6.502) of
libjpeg-turbo's `JDCT_ISLOW` decoding: the one with chroma replicated,
which is what `core/jpeg` does, or for stb_image the smooth one. JPEG
encoding must decode back within PSNR 40 dB of its input. A failed check
exits nonzero, which fails the run. QOI and PNG decoding and QOI
encoding fold every rep's output into a checksum that must agree. JPEG
decoding prints the largest error, which the comparison `bound 6502`
holds on both sides. PNG and JPEG encoding print the bytes written, which
differ by design and are not compared; each encoder's output must pass
its round trip instead. These three also print a line `OP-checksum`
with the checksum over every rep's output, so every rep's work is
observed. Before the last rep each program overwrites every output
buffer, so the check reads only what that rep wrote.

qoi.h is QOI's reference. libspng is the primary PNG reference, with
libpng and stb_image or stb_image_write as `OP@libpng` and `OP@stb`. PNG
encoding asks each for what `core/png` writes: filter none and zlib level
1 with fixed codes (`Z_FIXED`). stb_image_write has no fixed-code switch,
so it uses its own deflate at level 1. libjpeg-turbo is the primary JPEG
reference with its SIMD off, through `JSIMD_FORCENONE=1`, the run-time
form of `-DWITH_SIMD=0`. It decodes with `JDCT_ISLOW` and chroma
replicated, as `core/jpeg` does. `OP@simd` is the same library on the
CPU's kernels. `OP@stb` is stb_image, with smooth upsampling and its SSE2
or NEON kernels, or stb_image_write at quality 100. JPEG encoding gives
libjpeg-turbo `core/jpeg`'s uniform quantizer of 2 in both tables at
4:4:4, with the standard Huffman tables. Every reference comes from
nixpkgs at `flake.lock`'s revision.

The TLS and X.509 comparisons build portable and dispatched wolfSSL as
separate executables, plus OpenSSL. Use `--wolfssl-flake PATH` to test a
local flake providing both `wolfssl-portable` and `wolfssl`. The programs
share the disposable TLS peer's Ed25519 identity and validation time.
Parsing alone includes Landin's certificate policy checks.
`x509-malformed` times the public path check on the leaf with its last
byte missing. Before timing it, the driver builds a separate copy of
the library with a counter at entry to `ed_verify`. Every proper prefix
of the leaf must return `malformed` with the count still zero. The
complete leaf must pass and advance the count to one.

The trust lookup reads a singleton PEM bundle. OpenSSL queries a
preloaded store by subject and checks the returned
certificate. Landin scans the PEM and wolfSSL decodes it on each lookup.
Each chain operation loads its anchor per repetition. The wolfSSL
certificate manager checks signatures and dates, while OpenSSL and
Landin also check the DNS name. All three handshakes check the peer
name and stop when both peers finish. Landin replays the deterministic
first flight from setup to let the two peers run consecutively.
Record drivers send and check one record per repetition. The Landin
driver installs test traffic keys and the C drivers negotiate them in
setup. Separate programs compile the unmodified private parser and
record sources with their drivers.

`connected_pair_bytes` records two Landin stream values or the net
requested heap bytes for two connected C peers after one warm-up pair.
The latter excludes shared contexts and allocator overhead. OpenSSL
includes its BIO buffers, while wolfSSL's caller-supplied transport and
Landin's in-memory transport are outside the count. Neither figure
measures peak handshake stack use.

The run also says what the system did for each operation, a rep at a
time, Landin's program's and the reference's: the memory calls `mmap`,
`munmap`, `mremap` and `brk`, counted under strace in one run of `OP R`
and one of `OP 0` apart from the timed runs, and the page faults and the
system's share of the processor time, from the timed runs' resource usage.
A first rep's warm-up, a size class's first chunk or the first touch of a
block every rep reuses, is spread over R in these as in the time (D5380).
`--no-calls` leaves strace out; strace is the host's, or nixpkgs' where the
host has none.

The regex part, `--part regex`, times `strings/regex` against the Rust
`regex` crate, whose syntax and leftmost-first meaning it follows, so
the crate is its primary reference. `regex.rs` is built by cargo with
nixpkgs' rustc and cargo, at opt-level 3 with one codegen unit and
`-C target-cpu=native`, from the pinned `regex.lock`: `--locked` refuses
any other crate, and cargo checks each crate's checksum against the lock.
The crates come from crates.io into the input cache, or from that cache
alone when `CARGO_NET_OFFLINE=true`. RE2, PCRE2 with its JIT off and PCRE2
with its JIT on answer the same operations from `regex.cc` as `OP@re2`,
`OP@pcre2` and `OP@pcre2-jit`. The interpreter is the fair comparison of
one matcher with another, and the JIT is the ceiling. The part's
geometric mean is Landin's against Rust's alone. It has the text part's
seven regex operations on the same inputs, eleven of the curated rows of
rebar, the Rust crate's own benchmark harness, with their patterns and
Unicode settings, and a two-group capture walk of its own. The rebar rows
are the literal and literal alternation rows in English and Russian,
case-sensitive and not, the `all-english` and `all-russian` words, and
`letters-ru`'s `\p{L}{8,13}`. They run on a mebibyte of English or Russian
prose made by splitmix64, not on rebar's OpenSubtitles samples. A name
from rebar's patterns comes up about once in 256 tokens. Rust and
`strings/regex` take the English rows with Unicode off, `(?-u)`, as rebar
does. RE2 has no such flag, and its `\w` and `\b` are always ASCII, so it
runs `all-russian` as a class of letters, marks, digits and connectors.
That class finds the same words in this text. PCRE2 takes Unicode's
classes, `PCRE2_UCP`, for the Russian rows alone. Every program folds
each rep's whole result. For a search that is the count of matches and
the sums of where they begin and end; for a capture walk, each group's.
For a replacement it is the text's length and every sixteenth byte, and
the last rep's every byte. The four engines must agree exactly at the
small size and at the stated one; a run checks each reference program's
small-size lines against Landin's oracle before it times anything. The
part's Landin program lives beside the SQL driver's, outside the gate's
fixtures, so no size baseline moves with it. Its run also records the
bytes of `regex_size.rs`, the Rust counterpart of the script size
program, built at opt-level `s` with
link-time optimization and `panic = "abort"`, with the crate's default
features and with `default-features = false` and `std` alone. The Rust
figure leaves out the C library, which the Rust program links
dynamically.

[`compiler/tests/measure/library-costs.md`](../compiler/tests/measure/library-costs.md)
is the ranked list: each part's operations by their ratio to the
reference's time, from a recorded run on a dedicated machine and one on
an idle arm64 workstation, kept under
`compiler/tests/measure/library-runs/`, each cost attributed to the
library's algorithm, data layout or blocking, R22's lane, or to the code
the compiler emits, R16's (D4060).

## Firmware against C

The library comparison times hosted programs. What a library routine
costs on a 32 KiB part, in flash and in instructions, is measured apart
by `scripts/firmware_c.py` against the C a firmware author would link
(D7859). Each workload in `compiler/tests/measure/firmware-c/` has two
programs. One is a Landin program, linked with `firmware-c/entry.ldn`
and built at `size/auto`. The other is a C driver, `c/NAME.c`, linked
with the C side's own startup (`c/start-arm.S` or `c/start-rv32.S`) and
one reference library. Both programs compute the same thing from the
same inputs. Each returns 42 when every call reported success and
leaves `bench_digest`, the FNV-1a hash of its output.

| tier | workloads | C reference |
|---|---|---|
| T2 crypto | `x25519`, `ed25519-sign`, `ed25519-verify`, `chacha-poly` | Monocypher 4.0.2 |
| T2 crypto | `sha256`, `aes-gcm` | BearSSL 0.6, `br_sha256`, `aes_ct` with `ghash_ctmul32` |
| T1 compression | `inflate` | miniz 3.0.2's `tinfl`, uzlib 2.9.5 |
| T5 images | `qoi-decode` | `qoi.h` |
| T3 interchange | `json-validate`, `json-read` | cJSON 1.7.18 |
| T3 interchange | `protobuf-relay` | nanopb 0.4.9.1, read and written by tag without a generated descriptor |

To run it, give a built refine and the Cortex-M lanes' tool
installation, which `environments/cortex-m/setup.py` makes:

    python3 scripts/firmware_c.py run --refine PATH --tools DIR --output DIR

It writes `results.json` and `report.md` there. `--workload NAME` and
`--target cortex-m0` or `--target rv32` narrow the run, and
`firmware_c.py report DIR` writes that report again. The references come
from `references.json`, each archive pinned by URL and SHA-256. They are
fetched into `$LANDIN_FIRMWARE_C_CACHE`, or `~/.cache/landin/firmware-c`
by default, and none of their source enters the repository. An archive
whose bytes have another digest is refused and removed, and the next
run fetches it again. `firmware_c.py fetch` fetches them ahead of a run
on a host that is offline later.

The C side is built with the lanes' pinned `arm-eabi-gcc` and
`riscv64-elf-gcc`, at `-Os -ffunction-sections -fdata-sections -DNDEBUG`,
and linked with `-Wl,--gc-sections` against the toolchain's newlib and
libgcc. That newlib has no nano variant, and its `strtod` brings
`malloc`, the locale and the reentrancy layer into cJSON's images, so
each C image's report row also gives what its link map places from
newlib and libgcc. `c/stubs.c` gives the few system calls newlib then
names, and a heap for its `malloc`. The C images' maps give flash the
machine's 256 KiB, so a C image larger than the Landin reference's
32 KiB is still measured, and the report marks one that is. A Landin
image that does not fit is refused by refine, as any firmware image is.

Each image runs once under its machine's QEMU with `-icount`, on
Cortex-M0 (`armv6-m`) on the microbit machine and on RV32 (`rv32imac`)
on Espressif's `sifive_e`. On Cortex-M0, `measure_count.py`'s plugin
counts the instructions from reset to the stop. Espressif's QEMU takes
no plugin, so on RV32 the debugger reads `minstret` at the stop, which
under `-icount` at shift 0 counts every instruction retired since
reset. A Landin image stops at `_landin_firmware_returned` and a C image
at `bench_done`. An image's status must be 42 and its digest the one
`workloads.json` records, or the run fails. Each recorded digest is
computed from the published test vectors (RFC 7748, RFC 8032, RFC 8439
and NIST CAVS 14) or from the generated inputs, never from either side's
output. So an image whose work was optimised away, or whose result is
wrong, cannot pass. A C fault or trap stops at `bench_done` with status
-2.

Flash is the sum of an image's loadable segments' file bytes, which is
refine's `flash_used` for a Landin image. The `empty` workload is
startup alone. Its flash and its count are subtracted from every image
of the same side, so the figures compare the library and the driver,
not Landin's 48-word vector table and runtime start against a C start
of a few words. Counting from reset rather than from `main` keeps the
copy of each image's own initialised data in its count.
`firmware_c.py inputs` writes the compressed text, the QOI image, the
JSON document and the protobuf message under `landin/data/` and
`c/data/`, and `inputs --check` holds the committed files to it. Dated
runs are kept under `compiler/tests/measure/firmware-c-runs/`.
[`library-costs.md`](../compiler/tests/measure/library-costs.md#firmware-against-c-2026-12-24)
gives the latest. The gate repeats no comparison: the runs are
deterministic, and the instruction counts are exact on any host.

## What the measurements found

The ranked list of each backend's largest measured costs, from which the
register allocation work takes its scope, is
[`compiler/tests/measure/findings.md`](../compiler/tests/measure/findings.md).
A cost is attributed by measuring the same workload with and without the
construct that pays it, at the same configuration. Its answers are the
ones the roadmap's rows ask of this measurement: the atom `match` table,
the heap's lock flag, float selection on Cortex-M, short `u64` routines on
armv6-m, the library's erased tables and formatting, the counterpart's
flash against 32 KiB, list growth through `resize`, any cost attributable
to assembly's fixed memory effect, and x86-64's two-instruction reach of a
thread instance.

## Freestanding WebAssembly

Measure complete module bytes, including data, tables and section headers.
The fixed linear memory reservation takes no corresponding space in the
file. These baselines use the default compile options and are separate
from the native linked-image size comparisons.

| Runtime fixture | Bytes | Wasmtime and Node |
| --- | ---: | --- |
| `recursive-fibonacci` | 664 | 42 |
| `checked-overflow-traps` | 293 | unreachable |
| `module-mixed-array-repetition-holds-hybrid` | 1,171 | 42 |
| `declared-errors-indirect-abi` | 1,622 | 42 |
| `generic-erased-aggregate-try` | 3,537 | 42 |
| `any-converts-to-parents` | 2,887 | 71 |
| `checked-i64-product-carries-out-traps` | 337 | unreachable |
| `float-to-integer-nan-traps` | 294 | unreachable |
| `library-shared-sort` | 2,722 | 42 |
| `library-shared-interpolation` | 12,058 | 42 |
| `library-shared-unicode` | 17,512 | 42 |

With Node on PATH and the Python package `wasmtime==51.0.0` installed,
run `python3 compiler/tests/wasm.py DEBUG RELEASE` with the paths of two
builds of `refine`. The script compares the files byte for byte, checks
the exports and results in both engines and prints sizes and SHA-256
digests. Give one compiler path to skip the byte comparison. Use `--jobs 8`
to run eight fixtures at a time or `--case recursive-fibonacci` to
select one.

The table is a sample. The full run reads every runtime fixture and
checks the diagnostic for each expected refusal in
`compiler/tests/wasm.json`. The same file names fixtures that need the
shared 32-bit programs under `compiler/tests/cortex-m/cases/`.
`fixed-conditional-runtime` returns 1 on the architecture's fallback
branch. The two immutable-write fault tests require page protection
that linear memory lacks. The full run also generates boundary cases
for signatures, locals, memory accesses, repeated entry and float bits.

## Hosted WebAssembly

With the same Python package, run
`python3 compiler/tests/wasi.py DEBUG RELEASE` to compare the two
`wasm32-wasi` modules for each program byte for byte and run one under
Wasmtime. A single compiler path skips the comparison. Use `--jobs 8`
to run eight cases at a time, repeat `--case NAME` to select cases, or
give `--boundaries-only` for the four probes under `compiler/tests/wasi/`.
The `providers` probe checks an argument and an environment value, reads
a file and standard input into opposite ends of a heap allocation, writes
them to separate streams and checks the live byte count after release.
It also checks retained bytes when the heap frees and reuses a run
larger than its common cache.
The `pages` probe checks successful and refused growth and the contents
of the new page. It also checks refusal of unknown or mistyped imports.
The `files` probe creates a directory, writes and renames a file, checks
positioned I/O, truncation and directory entries, then removes both.

The runner discovers every runtime fixture, including new ones regardless
of their native target lists. Each exclusion in `compiler/tests/wasi.json`
names a fixture under its reason, which the run prints. An unknown name
or an overlap with another exclusion or a target adaptation fails the run.
The `preopens` probe mounts two directories under overlapping names in
both descriptor orders. A write through the shorter mount succeeds, but
an ambiguous write must leave both files intact when the longer name
exceeds the provider's buffer.

Each runtime fixture gets a fresh instance with one temporary directory
preopened as `.` and copies of its `run_files` there. The runner supplies
the recorded arguments and standard input and compares the selected
stream byte for byte with `run_expect`. With `stream: output`, standard
error must be empty.

The runner calls `_start` and checks the status at `proc_exit`. Wasmtime
51 rejects exit codes outside 0 through 125. For fixtures expecting such
a code, the runner supplies that import itself to check the full i32.
Only an `unreachable` trap during the call satisfies `traps: yes`.

The two WebAssembly runs share the 32-bit counterparts and the fallback
result described above. For WASI the runner adjusts copies of the native
tests for Preview 1 error numbers, a missing path relative to the preopen,
the eight-byte heap header in a 32-byte slot and the zero returned when
resident size is unavailable. After the heap frees ten runs or one run
larger than its cache, the test checks that all released bytes remain
in `kept` because linear memory cannot shrink.
The 32-bit cases use the corresponding
word limit and tree overflow point, parse 64-bit text as `i64` and
check the WASI system facts. Each substitution must match exactly once.
