# Installing Landin

This page gives each of the six ways to install `refine`, Landin's
compiler, in full: what each route installs, where it puts the files and
what it needs. [The README](../README.md#installing) has the short
version, with the install script and a table of which route serves which
host. Whichever route you take,
[Checking the install](../README.md#checking-the-install) says what
`refine version` prints, and [your first program](../README.md#your-first-program)
comes next.

## With the install script

On Linux x86-64 or arm64, on a Mac with Apple Silicon and macOS 26 or
later, or, from 0.2.12, on FreeBSD x86-64:

```sh
curl -fsSL https://www.701.dev/install.sh | sh
```

It downloads the newest release's archive for your platform, the one
[From a release](#from-a-release) describes, checks it against the
`.sha256` published beside it and unpacks it into `~/.landin`. On Linux
that is the static archive unless you ask for the other one. It needs no
root and edits no shell startup file. When `~/.landin/bin` is not on
your `PATH` yet, it prints the line that puts it there, which you add to
your shell's startup file; when it is, it says to run `refine version`.

Run it again to replace that install with the newest release. The
script replaces the whole directory, so give Landin a directory of its
own. It installs into a directory that is missing or empty, or into
one that holds an earlier install: an executable `bin/refine` and a
`lib/landin` directory, beside which only the names an install has may
stand, at the top (`libexec` and the licence files) and directly in
`bin`, `lib` and `libexec`. Any other entry at those levels, and any
other directory that is not empty, a shared prefix such as
`/usr/local` among them, is refused. Everything under `lib/landin` and
`libexec/landin` is replaced as a whole, anything you added there
included.

### Options

Options follow `sh -s --`. To install a named release into a directory
of your choosing:

```sh
curl -fsSL https://www.701.dev/install.sh | sh -s -- --version 0.2.11 --dir ~/opt/landin
```

From 0.2.12 a release has two archives for each Linux
architecture, and `--variant static` or `--variant dynamic` chooses
between them. Without the option you get the static one, which needs no
loader and no shared library of the system. The dynamic one uses your
system's glibc and needs glibc 2.38 or later:

```sh
curl -fsSL https://www.701.dev/install.sh | sh -s -- --variant dynamic
```

The option is for Linux only. On a Mac or on FreeBSD the script refuses
it, because each of them has one archive.

`--list` prints the archive names that today's packaging gives for the
version, both Linux ones among them. It does not ask the release, so for
an old release it may name archives that release never published.

`--help` lists the options. The script is [`install.sh`](../install.sh) in
this repository, served unchanged; read it before you run it if you like.

### When it refuses

Two of its refusals concern your host:

- A host no archive serves: Intel Macs, Macs older than macOS 26, FreeBSD
  on arm64, Windows and other CPU architectures among them.
- An archive whose `refine` does not start on your host. After
  downloading the archive and checking its sum and its layout, and before
  touching an earlier install, the script runs the new `refine version`.
  An archive of 0.2.7 or earlier fails the layout check before that. The
  dynamic Linux archive, and the Linux archives of 0.2.8 to 0.2.11, need
  glibc 2.38 or later and the standard loader; either may be missing, as
  on a typical NixOS or musl installation or with an older glibc. With
  `--platform`, which names an archive rather than letting the script
  pick the host's, the script neither detects the host nor runs the new
  `refine`; it still checks the sum and the layout.

In both cases it says so, installs nothing, and names nix and the source
build instead. If the new `refine` fails to start on Linux under
`--variant dynamic`, it also says that that archive needs glibc 2.38 and
that the static one starts on any Linux.

With the GitHub CLI installed, the script also prints the commands that
check the archive's attestation, as [From a release](#from-a-release)
describes. They name today's owner, `701-dev`, even for an old release.

To remove the install, delete `~/.landin`, or the directory you gave
with `--dir`.

## With Homebrew

Homebrew installs `refine` on a Mac with Apple Silicon and macOS 26 or
later, and on Linux x86-64 and arm64. An Intel Mac is not covered.

```sh
brew install 701-dev/tap/landin
```

`brew upgrade landin` updates it and `brew uninstall landin` removes it.
To move an install from the earlier tap `janhaan/tap`, run `brew
uninstall landin`, then the command above.
`brew upgrade landin` takes a new release once the tap's formula has
moved to it, which happens after the release is published.

This installs the release archive for your platform, the one
[From a release](#from-a-release) describes; on Linux, from 0.2.12,
that is the static one. Its `bin/refine`,
`libexec/landin` and `lib/landin` stay together in Homebrew's own
directory for the package, and Homebrew puts `refine` on your `PATH`.

Linking, and so `refine run`, needs Xcode's command-line tools on macOS
and the system's GCC driver on Linux. See
[the linker on Linux and macOS](#the-linker-on-linux-and-macos).

The `library: ` line of `refine version` then names the library inside
that directory, for example
`/opt/homebrew/Cellar/landin/VERSION/lib/landin` on a Mac.

## From a release

The archive for your platform on
[the releases page](https://github.com/701-dev/Landin/releases) holds
`bin/refine`, the commands it runs from `libexec/landin` and the library
under `lib/landin`, with no top-level directory. Unpack it into a
directory of its own and put its `bin` on your `PATH`.

From 0.2.12, a release publishes two archives for each Linux
architecture, x86-64 and arm64: a static one, which has the platform's
name, and a dynamic one beside it. macOS has one archive, as before, and
FreeBSD x86-64 has one too.

In the names, `ARCH` is `x86_64` or `aarch64`:

| archive | name | what it needs |
| --- | --- | --- |
| Linux, static | `landin-VERSION-ARCH-linux.tar.gz` | no system loader or shared library to start: its `refine` and the commands it runs have glibc linked in and ask for no loader or shared library, so it runs on musl distributions such as Alpine, on NixOS and on distributions whose glibc is older |
| Linux, dynamic | `landin-VERSION-ARCH-linux-dynamic.tar.gz` | glibc 2.38 or later and its standard loader, `/lib64/ld-linux-x86-64.so.2` on x86-64 and `/lib/ld-linux-aarch64.so.1` on arm64; it takes the system's glibc fixes |
| macOS | `landin-VERSION-aarch64-darwin.tar.gz` | macOS 26 or later |
| FreeBSD x86-64 | `landin-VERSION-x86_64-freebsd.tar.gz` | only the base system; it links with its `cc` and binutils' `as` (`pkg install binutils`) |

An unmodified Debian 12 (glibc 2.36), Ubuntu 22.04 (2.35) or RHEL 9
(2.34) has too old a glibc for the dynamic archive, and a typical NixOS
or musl installation lacks that glibc or its loader where it looks.

### glibc's licence

The static archive holds two more files at its top
level, which the dynamic one does not have:

- `LICENSE-GLIBC` is the copyright file of the Debian or Ubuntu
  `libc6-dev` package whose `libc.a` was linked in, with glibc's licence,
  the LGPL, version 2.1 or later.
- `NOTICE-GLIBC` names that glibc by its package version and
  distribution, says where its source is, and says how to relink `refine`
  with a modified glibc from Landin's public source.

### The checksum

Beside each archive is
`landin-VERSION-PLATFORM.tar.gz.sha256`, one line in `sha256sum`'s own
format: `SUM  landin-VERSION-PLATFORM.tar.gz`. For a dynamic archive,
`PLATFORM` here and below ends in `-dynamic`, as in
`x86_64-linux-dynamic`. Download it into the same directory as the
archive and check the archive against it:

```sh
sha256sum -c landin-VERSION-PLATFORM.tar.gz.sha256        # Linux
shasum -a 256 -c landin-VERSION-PLATFORM.tar.gz.sha256    # macOS
```

It prints `OK` after the file name when the archive arrived whole and
unchanged. It does not say who built it.

### The attestation

The attestation does say who built it: the release workflow built each
archive from its tag. With the GitHub CLI, check a downloaded archive
before you unpack it:

```sh
gh attestation verify landin-VERSION-PLATFORM.tar.gz --repo 701-dev/Landin \
  --signer-workflow 701-dev/Landin/.github/workflows/release.yml \
  --source-ref refs/tags/vVERSION --deny-self-hosted-runners
```

Attestations start with 0.2.10, and releases before it have none: for
them the checksum is the only check. 0.2.10 was built before the
repository moved from the account `JanHaan` to the organisation
`701-dev`, and its attestations name the old owner: for it, write
`JanHaan` for `701-dev` in both options.

### Debug archives

From 0.2.9, each archive leaves the compiler's own debug information
out and publishes it beside it as
`landin-VERSION-PLATFORM-debug.tar.gz`, which for a dynamic archive ends
in `-dynamic-debug.tar.gz`. You need that file only to read a crash of
the compiler itself; debugging your own programs does not use it.

### Older releases

**Through 0.2.11** a release published one dynamic Linux archive for
each architecture it supported, and those stay published. Each has the
platform's name but is a dynamic one,
linked against the glibc of Ubuntu 24.04, with the same needs as the
dynamic archive above; for them, leave out `--variant`. Where it does not
start, install with nix or build from source. Releases 0.2.1 to 0.2.3
published Linux x86-64 and macOS archives; Linux arm64 joined in 0.2.4.

The layout above, `bin/refine` beside `lib/landin`, starts with 0.2.8,
and the install script needs it; `libexec/landin` starts with 0.2.11.
Archives of 0.2.7 and earlier hold only `refine` and the licences, at
their top level, and no library.

## In a container

Each release publishes an image on GitHub's container registry,
`ghcr.io/701-dev/landin:VERSION`. Images start with 0.2.12; 0.2.11 and
earlier have none.

The tag is the release's version without the `v`: release `vVERSION` is
tag `VERSION`. There is no `latest` tag, so name the version. Each tag
holds Linux amd64 and arm64, and Docker or Podman picks the one for your
host.

The image is Debian 13 with the static release archive for its platform
unpacked in `/usr/local`: `refine` in `/usr/local/bin`, its commands in
`/usr/local/libexec/landin` and the library in `/usr/local/lib/landin`. It
also holds Debian's `gcc` and `libc6-dev`, which `refine` links with.

### Running a program

The image's working directory is `/work`. Mount
your directory there and run as your own user, so the files `refine`
writes are yours:

```sh
docker run --rm -v "$PWD:/work" --user "$(id -u):$(id -g)" \
  ghcr.io/701-dev/landin:VERSION refine run main.ldn
```

Compile and run a program the same way: give
`refine compile main.ldn -o main` as the command, and then `./main`.
`podman` takes the same arguments.

With no command the image runs `refine version`, whose `library: ` line
then says `/usr/local/lib/landin`.

### Checking an image

The release workflow attests each image. With the
GitHub CLI, check one:

```sh
gh attestation verify oci://ghcr.io/701-dev/landin:VERSION --repo 701-dev/Landin \
  --signer-workflow 701-dev/Landin/.github/workflows/release.yml \
  --source-ref refs/tags/vVERSION --deny-self-hosted-runners
```

### Other targets

The image links only for Linux on its own
architecture; a WebAssembly module needs no linker, so it builds those
too. It holds no toolchain for firmware (Cortex-M, RISC-V,
Xtensa) or for the other Linux architecture. Add one from Debian in an
image of your own, for example for Cortex-M:

```dockerfile
FROM ghcr.io/701-dev/landin:VERSION
RUN apt-get update \
 && apt-get install --no-install-recommends --yes gcc-arm-none-eabi libnewlib-arm-none-eabi \
 && rm -rf /var/lib/apt/lists/*
```

`refine` also finds these Debian packages:

- `gcc-riscv64-unknown-elf`, for RV32 firmware;
- `gcc-aarch64-linux-gnu` and `libc6-dev-arm64-cross`, to link Linux
  arm64 programs on amd64;
- `gcc-x86-64-linux-gnu` and `libc6-dev-amd64-cross`, to link Linux
  amd64 programs on arm64.

Espressif's Xtensa compiler is not in Debian; it comes from Espressif.
When a driver is missing, `refine`'s error names the package to install.

### Debugging

To debug inside a container, install `gdb` the same way.
It needs no extra capability. It warns that it cannot turn off address
randomisation, which Docker's default security profile refuses, so a
program's addresses can differ from one run to the next.

### Updates

An image moves only at a release: the Debian packages inside
are the ones of the day the release was built.

### Building the compiler

A second image,
`ghcr.io/701-dev/landin-contributor:VERSION`, is for building the
compiler itself. See [Building and checking](../README.md#building-and-checking).

## With nix

This command installs the prebuilt compiler and puts `refine` on your
`PATH`:

```sh
nix --extra-experimental-features 'nix-command flakes' \
    profile install github:701-dev/Landin
```

It works on Linux x86-64, Linux arm64 and macOS arm64. It fetches the
release archive for your system that the flake's revision pins and
compiles nothing. On Linux, from 0.2.12, that is the static archive.

You can leave the `--extra-experimental-features` option out once
`experimental-features = nix-command flakes` is in `~/.config/nix/nix.conf`.

To run `refine` without installing it, use `nix run`. Everything after
`--` goes to `refine`:

```sh
nix run github:701-dev/Landin -- version
nix run github:701-dev/Landin -- run main.ldn
```

The second line runs [the first program](../README.md#your-first-program).

To build from source instead, for example to get unreleased changes from
main, install `#refine`. The first source build also fetches the pinned
toolchain, which takes a few minutes:

```sh
nix profile install github:701-dev/Landin#refine
```

In a clone, `nix build .#refine` builds the checkout into `result/`, and
`nix build` alone fetches the release.

## From source

On Linux x86-64, Linux arm64 or a Mac with Apple Silicon, you can fetch
the pinned GNAT and GPRbuild and build from a clone. Their makers publish
no FreeBSD archive: on FreeBSD x86-64 and arm64 the pinned versions are
built from source first,
as [the toolchain's record](../compiler/ada/TOOLCHAIN.md#freebsd-built-from-source)
describes.

`environments/pins.sh` holds the versions, URLs and SHA-256 sums of GNAT
and GPRbuild. Its `landin_install_toolchain` downloads both archives and
checks each against its sum. The archives are about 500 MB together.

You need these tools first:

- `curl`, `sha256sum` and `tar` for `landin_install_toolchain`;
- `python3` and `git` for the build;
- on a Mac, Xcode's command-line tools as well.

```sh
git clone https://github.com/701-dev/Landin
cd Landin
. environments/pins.sh
landin_install_toolchain "$HOME/landin-toolchain" x86_64-linux
export LANDIN_GNAT_HOME="$HOME/landin-toolchain/gnat-$LANDIN_GNAT_VERSION"
export LANDIN_GPRBUILD_HOME="$HOME/landin-toolchain/gprbuild-$LANDIN_GPRBUILD_VERSION"
./scripts/build.sh --compiler-only
```

These commands name `x86_64-linux`. Name `aarch64-linux` on Linux arm64
instead, and `aarch64-darwin` on a Mac.

The build prints where it put `refine`. On Linux x86-64 that is
`compiler/ada/build/linux-amd64/debug/bin/refine`, where `linux-amd64` is
the build tag that keeps each host's objects apart.

That is the debug build, which keeps the compiler's own internal checks
on. `LANDIN_BUILD_MODE=release` builds the faster release one beside it.
On Linux the release build links statically and needs glibc's static
library, `libc.a`: `libc6-dev` has it on Debian and Ubuntu, and on Fedora
you install `glibc-static`. The debug build does not need it.

The static glibc archive is the supported way to run `refine` on a musl
distribution. A static `refine` linked against musl was built once, as a
test, and is not published;
[its record](../compiler/ada/TOOLCHAIN.md#a-static-refine-on-musl-built-once)
says what it took.

This `refine` reads the clone's library, so put its directory on your
`PATH` rather than copying it elsewhere.

## The linker on Linux and macOS

Linking on Linux uses GCC as the linker driver, even when the program
links no C library. `refine run` links, so it needs GCC too. The GCC is
the one your distribution installs. `refine` looks for it under these
names, in this order, and runs the first one it can start, so any one of
them is enough:

- `x86_64-pc-linux-gnu-gcc`, the name a GCC built from its own sources
  takes;
- `x86_64-linux-gnu-gcc`, on Debian and Ubuntu;
- `x86_64-redhat-linux-gcc`, on Fedora;
- `gcc`, which `nix-shell -p gcc` provides on NixOS and `apk add gcc`
  on Alpine.

On an arm64 machine the names are `aarch64-linux-gnu-gcc`,
`aarch64-redhat-linux-gcc`, `aarch64-unknown-linux-gnu-gcc` and `gcc`, in
that order. `--toolchain=NAME` names a driver yourself, and then `refine`
tries that one alone.

On Alpine, a program that links the C library, with `--link=libc`, also
needs the `musl-dev` package.

Without one, `refine` names each driver it looked for, in the same order,
and says what to install. Checking, formatting, the
language server and emitting assembly or the intermediate representation
(IR) need none.

macOS links through the Xcode command-line tools.
