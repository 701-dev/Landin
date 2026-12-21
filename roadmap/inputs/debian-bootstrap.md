# A Debian source bootstrap

The first target is Debian 13 (trixie, main and trixie-security/main)
on native Linux amd64 and arm64. Keep the suite fixed across trials.
The amd64 Ada build failed during compilation. On arm64 the signed
package index offers the same [GNAT](https://packages.debian.org/trixie/gnat)
and [GPRbuild](https://packages.debian.org/trixie/gprbuild) versions.
Only amd64 was run. Neither architecture has a successful bootstrap here.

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
the provisional ceiling of one hour and 8 GiB on **each** machine for
one clean run from generation through rebuild and fixture checks.
Exclude provisioning and unpacking. Use a fresh scope with that memory
limit, no swap and a one-hour timeout. Count timeout or OOM as failure.
Record CPU, RAM, suite, package versions, source digest, command lines,
worker settings and scope counters with each result. Keep emulated runs
separate from native timings.
