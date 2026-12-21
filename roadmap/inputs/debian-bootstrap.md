# A Debian source bootstrap

The first target is Debian 13 (trixie, main and trixie-security/main)
on native Linux amd64 and arm64. Keep the suite fixed across trials.
The amd64 Ada build failed during compilation. On arm64 the signed
package index offers the same [GNAT](https://packages.debian.org/trixie/gnat)
and [GPRbuild](https://packages.debian.org/trixie/gprbuild) versions.
Only amd64 was run. The separate [Python trial](#python-trial) rebuilt
a small compiler on amd64. The [bootstrap choice](#bootstrap-choice)
includes a subsequent arm64 experiment.

## What counts

Start with an unpacked source archive and declared Debian build
dependencies already installed. Disable networking before generating
anything. Leave out Git metadata, caches, downloaded toolchains, binaries
from a previous build and user configuration. Use Debian's native C
toolchain and dynamic system libraries. A Debian source package will
also need packaging rules, build flags, installation and package tests.
This experiment measures the upstream build inside that boundary.

The Ada baseline allows Debian's Ada tools. The R35.20 trial must omit
Ada too, including its runtime, and any installed Landin. Give it Python's
standard library and the native assembler and linker toolchain. Require
the translated compiler to emit a native compiler that rebuilds the trial.
Run positive and negative cases and a linked program, checking diagnostics
and exit status. Preserve the source closure, generated files and their
sizes, command log and first failure. A successful Ada build alone would
leave this trial open.

The [release toolchain](../../compiler/ada/TOOLCHAIN.md) pins GNAT
16.1.0 and GPRbuild 26.0.0. Neither pin is supplied by these suite
indices. The Linux release scripts also select static PIE. Running the
flake, downloading the FSF archives or installing a release in a Debian
image would measure another build. Leave the project switches, including
warnings as errors, intact for the distribution probe.

## Inputs at 339fbf9fdf98

Use the whole source archive. The following packages are the direct tools
and principal dependencies observed on amd64. Licence names describe
the main code. Retain the component exceptions and notices in each
installed package's `/usr/share/doc/PACKAGE/copyright` and record the
resolved closure with `dpkg-query -W`.

| Input | Debian packages and observed versions | Principal licence |
|---|---|---|
| Shell and build environment | bash, coreutils, build-essential 12.12 | GPL-3+ for the GNU tools, GPL-2+ for the build-essential list |
| Identity generator and trial interpreter | python3 3.13.5-1 | PSF licence and bundled notices |
| Native C11 adapters, Ada frontend, binder and runtime | gcc 4:14.2.0-1, gnat 14.1, gnat-14 and libgnat-14 14.2.0-19 | GPL-3+ with GCC Runtime Library Exception on covered runtime files |
| Project builder and configuration | gprbuild and libgnatprj12 2025.0.0-4, XML/Ada libraries 25.0.0-4, gprconfig-kb 25.0.0-2 | GPL-3+ with runtime exception, GPL-3 with that exception for the knowledge base |
| Assembler, archiver and linker | binutils 2.44-3 (`as`, `ar`, `ld`) | GPL-3+ |
| Native headers and startup objects | libc6-dev 2.41-12+deb13u6 and matching libc6 | glibc LGPL-2.1+ with per-file terms |
| Resource log | GNU time 1.9-0.2 | GPL-3+ |

Include the security archive when preparing the root. With main alone,
APT refused the image's libc6 2.41-12+deb13u6 because libc6-dev from
main required exactly 2.41-12+deb13u5. With both sources all requested
packages installed.

* [Landin's licences](../../LICENSE) cover the project sources under
  MIT or Apache-2.0 and enumerate separate notices for the library
  tables, maths ports, devices, bindings and assets. Keep those with the
  archive. No external headers, SVD downloads or fonts are fetched.
* Under `compiler/ada`, `landin_common.gpr` selects the mode, configuration
  pragmas (`landin_release.adc` here) and switches. `landin_lib.gpr`
  builds the static project library from Ada sources and the eight
  platform C files with their local and system headers. The archive
  includes the diagnostic catalogue and generated explanation body.
  No catalogue refresh is needed. Python generates
  `landin-build_identity.ads` from the projects, sources including tests,
  split manifest and build policy files listed by
  [build_identity.py](../../scripts/build_identity.py). Without Git it
  reports an unknown revision and a source digest. GPRbuild generates
  object, library and binder outputs in the new build directory.
* Build the driver and all four commands in `split-commands.json`
  (bindings, dap, site and svd). The native Linux driver uses GCC to
  assemble and link emitted programs. The repository's Ada test runner
  reads `compiler/tests` and the library sources from the tree.
  Clang 19 for binding generation and GDB for debugger sessions are
  separate validation tools. Neither is needed for the run below.

## Repeat the measurement

Prepare a fresh native Debian root with `apt-get update` and
`apt-get install --no-install-recommends build-essential gnat gprbuild python3 time`.
The amd64 root was Debian 13.8 from debuerreotype's
[trixie layer](https://github.com/debuerreotype/docker-debian-artifacts/tree/487d9833dca11a746bb161bf9c7d7277a17c41b3/trixie/oci),
SHA-256 `b0a8c25fcc4a1bd6fb20746ceefa341604da76e8a8044eb166aa1ed4933a72c4`.
Extract `git archive 339fbf9fdf98` into its empty `/src`. Save this as
`/build` inside the root.

```bash
set -ex
cd /src
cat /proc/net/dev /etc/debian_version
dpkg --print-architecture
dpkg-query -W build-essential gnat gnat-14 libgnat-14 gprbuild gprconfig-kb gcc binutils libc6-dev python3 time
test ! -e compiler/ada/build
export LANDIN_BUILD_TAG=debian LANDIN_BUILD_MODE=release LANDIN_LINK=dynamic
python3 scripts/build_identity.py --root . --mode release \
  --output compiler/ada/build/debian/release/generated/landin-build_identity.ads
splits=$(python3 scripts/build_identity.py --root . --split-commands)
cd compiler/ada
gprbuild -p -P refine.gpr
while read -r name project main; do
  gprbuild -p -P "$project"
done <<< "$splits"
gprbuild -p -P landin_tests.gpr
build/debian/release/bin/refine version --json
```

With a fresh network namespace, mounted proc and standard devices,
run the following inside the root. Retain stdout, stderr and the status.

```sh
env -i PATH=/usr/bin:/bin:/usr/sbin:/sbin HOME=/root LC_ALL=C \
  /usr/bin/time -v bash /build
```

For example, on a host permitting user namespaces, from the directory
containing the prepared `root`, put the following in `enter` and run
`unshare -Urmpfn bash enter` in a fresh cgroup v2 scope. Record elapsed
wall time and the scope's `memory.peak` before teardown. GNU time's
maximum RSS covers the largest process and misses concurrent workers.

```sh
set -e
mount --rbind /dev root/dev
mount -t proc proc root/proc
chroot root /usr/bin/env -i PATH=/usr/bin:/bin:/usr/sbin:/sbin \
  HOME=/root LC_ALL=C /usr/bin/time -v bash /build
```

After a successful build, from `/src/compiler/ada` run a focused smoke
test with the same environment and the same resource accounting.

```sh
export LANDIN_REFINE="$PWD/build/debian/release/bin/refine"
build/debian/release/bin/landin_tests \
  --fixture=positive/alias-conversion --fixture=negative/feature-unknown-name \
  --fixture=runtime/constant-return-exits-with-its-code
```

## Baseline and comparison rule

On an AMD EPYC 7302 (32 logical CPUs visible, project default workers),
the [offline log](debian-ada-amd64.log) shows only loopback. Generation
succeeded with source digest
`5b5ae4de0243fbe47591a464a7849e81eb56daf552399245b2a6043316f1bc06`.
GNAT 14 reported ambiguous conversions of indexed container elements at
`landin-bindings-clang.adb:751` and `landin-formatting.adb:457,458,460,611`.
GPRbuild exited 4 before linking. The detached run took 37.72 seconds
and peaked at 6,610,354,176 bytes across the scope. These figures measure
time and space to failure. No split executable or test ran.

For R35.20 and R35.30 use a Ryzen 5 5600 amd64 and a Raspberry Pi 5
arm64, each with 16 GiB RAM, local SSD and no competing build. These
are proposed reference machines. [Q-1437](../questions/Q-1437.md) sets
the agreed ceiling of one hour and 8 GiB on **each** machine for
one clean run from generation through rebuild and fixture checks.
Exclude provisioning and unpacking. Use a fresh scope with that memory
limit, no swap and a one-hour timeout. Count timeout or OOM as failure.
Record CPU, RAM, suite, package versions, source digest, command lines,
worker settings and scope counters with each result. Keep emulated runs
separate from native timings.

## Python trial

On Debian amd64 the [Landin seed](../../compiler/trial/seed/main.ldn)
translated to Python compiled a [stream compiler](../../compiler/trial/compiler.stream)
to assembly. GCC assembled and linked it with libc. That executable read
the same stream source and produced identical assembly. The second link
produced an identical executable. Both compilers accepted the test program
and rejected seven malformed programs with status 1 and a syntax diagnostic.
The linked program wrote `yes` for input `y` and exited 0. For `n` it
wrote nothing and exited 1.

This establishes the source-to-native path for a small language. The
stream compiler cannot compile Landin or replace the Ada compiler.
The [translator](../../compiler/trial/translate.py) consumes trusted
source with the trial's line breaks, declaration forms, distinct names
and simple expressions. It uses Python's expression parser, named
tuples, checked scalar conversions, memory views and exceptions. It has
no general type checker. For example, an unsupported `for` reports its
file and byte position at line 2, column 5 in the test. The tests do
not establish that every program outside the subset is diagnosed.

### Repeat from source

Use the amd64 base layer and both archives above. Install only
`python3 gcc libc6-dev binutils time` with `--no-install-recommends`
and their dependencies. The [package list](debian-python-packages.log)
includes Python 3.13.5-1, GCC 4:14.2.0-1, libc6-dev 2.41-12+deb13u6,
binutils 2.44-3 and GNU time 1.9-0.2. The licence table above applies.
Unpack `git archive 3f26d7361eef` into a fresh `/src` (tar SHA-256
`23fa01c59d77cae3c2fc88ddddf74a8030e9679d26206b9983b331011a34f3fc`).
Use the same isolated `enter` recipe above with this `/build`.

```bash
set -ex
cd /src
cat /etc/debian_version /proc/net/dev
dpkg --print-architecture
dpkg-query -W >/packages
! grep -E '^(gnat|libgnat|gprbuild|refine|landin)' /packages || exit 1
test ! -e compiler/ada/build
test ! -e .git
test ! -e /out
python3 -IB compiler/trial/run.py /out
```

The [offline run](debian-python-amd64.log) saw only loopback. On an AMD
EPYC 7302 with 62 GiB RAM the fresh scope took 1.21 s and peaked at
31,514,624 bytes with an 8 GiB limit, swap disabled, no OOM kills and a
3,600 s timeout. The driver runs commands serially. Provisioning and
unpacking preceded the measurement. The run is evidence of feasibility.
Neither proposed reference machine has a measured verdict.

The log records commands, input paths, statuses, output sizes and hashes.
In `/out`, the two frontends occupy 7,459 bytes each, the probes 3,858
each and the amd64 and arm64 seed scripts 3,288 and 3,287 bytes. Each
compiler assembly file takes 9,274 bytes and each executable 14,488.
The test program takes 246 and 14,480 bytes respectively. GCC's random
temporary object name survived in the symbol table in the first local
comparison. Both links now use `-s` and compare the assembly before
stripping. The compiler executable SHA-256 was
`edff6e61e46680ed2ec4718db9332df329f683943a8b0a5ad398d613bb044a75`.

### What ran at 3f26d7361eef

- The compiler reads stdin and writes assembly through `getchar` and
  `putchar`. The original seed selects the amd64 emitter and refuses
  arm64. The stream language has one input register. `r` reads, `p`
  prints a byte and `d` prints its decimal value. `:L` defines a label,
  `>L` jumps, `!L` jumps on EOF and `?xL` jumps on byte x. Double quotes
  enclose literal output. Space and LF between instructions are ignored.
  `+` and `-` return success and failure. Labels are single letters.
  This experiment trusts label operands and leaves symbol resolution to
  the assembler and linker.
- The [Landin scanner and parser](../../compiler/trial/front/parser.ldn)
  run separately over the frontend, seed, probe, shared index and a
  repository runtime fixture. They check routine headers and nested
  groups, leaving expression and statement semantics to later work.
  Tokens carry byte spans. The only import is
  [core/text/locations](../../core/text/locations/index.ldn).
  Its fixture compares every offset in three inputs with the positions
  and text spans from Ada's `Landin.Source`. The stdin driver checks
  six malformed inputs and distinguishes exhaustion of its 65,536 bytes,
  4,096 line slots or 128 nesting slots from syntax errors.
- The [probe](../../compiler/trial/probe/main.ldn) checks array copy
  versus mutable slice alias, argument order (`AB`), signed extrema,
  the maximum 64-bit `usize`, byte order, propagation of an exhausted
  index through `try`, reuse of its buffer and allocation after arena
  release. Beyond the index it imports `core/arena` and `core/mem`.
  Only this probe models the unit-aligned arena calls in Python. Native
  execution uses the real library. Generic allocator translation remains
  untested. The trace lists all files visited, including those modelled.
- Separately, in the pinned development shell, run
  `python3 compiler/trial/run.py NEW_DIRECTORY --refine PATH_TO_REFINE`.
  At that revision this compares the same sources with native Linux amd64 and QEMU
  Linux arm64, including the seed's arm64 refusal. The native amd64
  seed emitted the same assembly as the translated one. No comparison
  binary enters the offline run.

## Bootstrap choice

Keep Python generating temporary Python for the one-off trial. The
translated seed and both generations of the stream compiler agree on
the tested programs. No failed operation points to temporary C or an
interpreter, and neither would resolve the missing measurements.
The trial needs no Ada seed or earlier Landin release. Discard its
Python output after the build. The subset has no compatibility or
performance commitment.

**Migration remains blocked on evidence.** Neither the Ryzen 5 5600
nor the Raspberry Pi 5 has a native Debian result against the agreed
60 minutes and 8 GiB each. Run the recipe below on both before counting
the route as within budget. A timeout, an out-of-memory kill or a
semantic mismatch fails the trial. Keep the failing input and log for
the next comparison. Even two passes would establish only the stream
trial. The translator has yet to cover the source closure of a Landin
compiler, including its library and target branches.

### Same-source repeat

The starting tree at `8cf2900b5c4f` passed the offline amd64 recipe in
1.29 s with a scope peak of 46,669,824 bytes. Its seed refused arm64.
The [new seed](../../compiler/trial/seed/main.ldn) selects instructions
for either host. The [arm64 stream source](../../compiler/trial/arm64.stream)
keeps the input in the preserved register w19 and saves the return
address across libc calls. Both targets use the same stream operations.

Repeat [the Python recipe](#repeat-from-source) with
`git archive b242c56ede27` (tar SHA-256
`5c4ab5956bfe9f729afac3aeb3a9d9b9aa1a9f1659cbbdfd822995a70a2cea0e`).
On arm64 use a native trixie root with the same package names and
record its own resolved versions. The driver translates both branches
and builds and executes the stream compiler for the host. It runs
serially. Python's standard library, GCC, binutils and libc suffice
for the build. Bash and the Debian utilities run the recipe and GNU
time records process costs. Both amd64 package inventories matched
the [original list](debian-python-packages.log) byte for byte.

| Offline Debian 13.8 amd64 on EPYC 7302, 62 GiB | Wall time | Cgroup peak | OOM kills |
|---|---:|---:|---:|
| First clean build | 1.19 s | 32,456,704 bytes | 0 |
| Fresh unpack and rebuild | 1.17 s | 32,010,240 bytes | 0 |

Each run used a fresh 8 GiB scope with swap disabled and a 3,600 s
timeout. The [repeat log](debian-python-repeat.log) records the
commands and output hashes. All output files matched across runs.
The new amd64 and arm64 seed scripts occupy 3,803 and 3,802 bytes.
The amd64 compiler executable still matches the earlier 14,488-byte
binary.

For a separate comparison on Linux amd64 run
`python3 -IB compiler/trial/run.py NEW_DIRECTORY --refine PATH_TO_REFINE`
in the pinned shell with its cross GCC and QEMU. With refine built
from `b830242c`, the native amd64 and emulated arm64 seeds emitted
the same assembly as their respective translations. On arm64 the
compiler and its rebuild each produced 8,193 bytes of assembly and
identical 67,704-byte executables. Both architectures passed the
frontend and probe checks, seven stream refusals and both linked
program cases. This comparison uses the development toolchains and
supplies no Debian arm64 timing or memory evidence.
