# Which compiler should ship?

The maintainer chose [a direct build](../questions/Q-1552.md). Ada ships
until a separate decision switches the entire toolchain. R37 records the
parity and rollback rules.

## Recommendation before the decision

At `b8533bf4accb` I recommended continuing with Ada and leaving edit-to-build
work in R40.30. Incremental replacement is the stronger of the two ways
to self-host. It can expose a bad boundary before the next stage depends
on it. We have yet to demonstrate even one complete stage that can be
rebuilt by the proposed source bootstrap.

## What the experiments buy

The [scanner comparison](scanner-trial.md) exercised the real Ada parser
on Linux x86-64. All 13 pairs agreed after the importer preserved spacing.
Omitting it moved a missing-name diagnostic from 3:5 to 2:18 and changed
its code. Only six files were real valid sources. The trial still splits
`>>`, lacks lexical fault records and refuses inputs above 524,288 bytes
or 32,768 lines. The Ada tree and reports survived stream disposal and
table growth. Separate processes cannot test a borrowed buffer's lifetime
across a native call.

The [offline builds](debian-bootstrap.md#bootstrap-choice) took 1.19 and
1.17 seconds on amd64 for a stream compiler that cannot compile the
scanner module. The scanner build used an existing Ada-built `refine`.
Emulated arm64 agreement checks semantics. Neither native reference
machine has a budget result. For either migration, first demonstrate the
actual transitive sources, including library and target branches, offline
on the Ryzen 5 5600 and Raspberry Pi 5. [Q-1437](../questions/Q-1437.md)
allows 60 minutes and 8 GiB whole-build peak on each from generation
through native rebuild and fixture checks, excluding package installation.

## Three ways to carry a compiler change

1. **Replace one stage at a time.** Build a candidate frontend beside Ada,
   then semantics and verified IR, then optimization, emitters and tools.
   Compare each at its consumer before extending it. A scanner fix already
   needs agreement on token kinds, spacing, coordinates and interned names.
   Keeping the process boundary adds checked I/O, launch, cancellation and
   record validation. Linking in process instead requires a host ABI,
   allocation and lifetime tests, and mixed builds on every compiler host.
   Keep adapters out of the public interface and remove each when both
   neighbours move. Maintain the Ada reference and Python translator while
   moving the stages. This buys local rollback at the cost of updating both
   paths and their adapters for changes that cross a boundary.
2. **Build a complete Landin compiler directly.** Keep Ada shipping while
   a separate Landin tree grows to cover the driver and all commands.
   This avoids mixed builds and temporary stage formats. It makes the
   translator responsible for the whole first build and leaves two complete
   implementations tracking language, target and tool changes until parity.
   End-to-end differences can originate anywhere from parsing to linking.
   Rollback is the entire previous compiler and command set. The stream
   fixed point provides no estimate for that first build.
3. **Continue Ada.** One fix reaches the compiler library, commands and
   internal tests together. Keep the pinned GNAT and GPRbuild environments,
   host adapters and release machinery. The cost includes maintaining those
   pins and forgoing a compiler-sized Landin workload. Debian's stock GNAT
   14 stopped at five ambiguous conversions on amd64 before linking.
   Arm64 has package evidence only. Keeping Ada leaves that distribution
   gap open. The Python and scanner trials can remain reproducible examples
   outside the production build without a second compatibility obligation.

## What all three paths must preserve

The [Ada projects](../../compiler/ada/README.md#layout) share a library.
The tree has 403 Ada source and specification files under `compiler/ada/src`
and 120 under `compiler/ada/tests` (count tracked `*.ad?` files in each).
Running a new executable against fixtures alone would leave internal
contracts untested. For either port, run the same independent positive,
negative, runtime and ABI fixtures against both drivers. Keep Ada tests
until equivalent checks exercise fake filesystems, cancellation, child
environments, atomic publication, target-width layout and rejection of
invalid IR in the candidate. Compare token and syntax dumps, diagnostic
bytes and locations, acceptance, verified behaviour and optimized output.

Apply the [target matrix](../../docs/capabilities.md) to each candidate:

- Run Linux x86-64 and arm64 natively, Linux RV64 under QEMU, Darwin arm64
  natively and FreeBSD x86-64 and arm64 in guests. Preserve native compiler
  builds where available, debugger sessions and cross-host manifests.
- Run Linux-linked llvm-mingw images on Windows x86-64 and arm64. Also
  link Linux-prepared inputs with `link.exe` on both Windows runners.
  Preserve C peer, PDB and debugger checks.
- Compare Cortex-M levels, RV32 and Xtensa images, size and stack limits,
  emulator results and physical board runs. Keep Cortex-M GDB coverage.
- Run freestanding wasm32, wasm32-wasi and wasm32-browser through their
  existing engines, including the browser Worker tests.

Keep the [gate](../../.github/workflows/gate.yml) split between lean batch
feedback and full phase and release evidence. A migration adds paired
artifacts with distinct source and toolchain manifests and continuous
clean bootstrap checks. Preserve debug versus release emission comparisons,
clean versus cached release executable equality where required, timing,
size and scaling baselines, installation and the flake. Include `bindings`,
`dap`, `site` and `svd` from the [command list](../../compiler/ada/split-commands.json).
Preserve the [release builds](../../.github/workflows/release.yml) for Linux
x86-64 and arm64 (static and dynamic), Darwin arm64 and FreeBSD x86-64,
along with archive checks, attestations and both container images.
FreeBSD arm64 source builds remain a separate host check.
For either port discard temporary translations, require identical second
and third native builds from the same sources and settings, then run the
rebuilt tools through the full matrix and rehearse distribution. Keep Ada
as fallback through a demonstrated rollback and a separate switch decision.

## Does latency change the order?

On 119,170 bytes the valid parse took 135.90 ms through the trial against
107.14 ms through Ada. After a one-byte edit the totals were 219.53 and
185.11 ms. The scanner took 14.05 ms after the edit, but import alone took
46.18 ms against 26.01 ms for Ada lexing. The transfer occupied 730,026
bytes. Indexing spellings had already cut import from 159.65 ms. A port
should measure stream construction before assuming launch dominates.

Both paths reparsed the whole file. Neither timed an editor cache,
resolution, emission or linking of the edited program. The 452 ms scanner
build excluded building the Ada compiler and probe. These observations
cannot establish a return on caching or separate compilation. Keep the
cold and warm multi-project comparison in R40.30. Revisit the order if
paired clean and edited builds of real projects show repeated work on the
critical path and safe reuse wins after invalidation and recovery costs.
