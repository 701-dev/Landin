# Landin

> Ada, but small. Zig, but sweeter. One systems language from 32 KB to
> 32 TB*. Move fast, keep the pointers, and let the compiler tell you
> when you are being an idiot.

**Status: version 0.2.14. Landin programs build and run on Linux,
macOS, FreeBSD and Windows, and firmware builds for Cortex-M, RV32 and
Xtensa microcontrollers. The compiler also emits WebAssembly.**

The language is pre-v1 and still growing. Its compiler, `refine`, builds
programs for Linux (x86-64, arm64 and RV64), FreeBSD (x86-64 and arm64),
macOS (arm64) and Windows (x86-64 and arm64), and firmware for Cortex-M,
32-bit RISC-V and the Xtensa cores of the ESP32 and ESP32-S3.
Use `refine compile --target=wasm32 main.ldn -o main.wasm` to build a
freestanding module. For hosted WebAssembly (WASI and browser), choose
`--target=wasm32-browser` with the [JavaScript bridge](docs/refine.md#browser-webassembly)
or compile with
`--target=wasm32-wasi` and run the command with `wasmtime main.wasm`.
[Current compiler capabilities](#current-compiler-capabilities) lists what
works today.

## What Landin is

Landin is a systems programming language with its compiler and a small
standard library, all designed and built from scratch. It is named after
Peter Landin, who coined the term *syntactic sugar* and wrote *The Next 700
Programming Languages* in 1966 — this one is the 701st.

Landin has one target range and the same way of writing code across all of
it. A Cortex-M0 with 32 KB of flash is at one end, and a hosted desktop
application is at the other. This is what it is like to write:

- **Manual memory.** Arenas are the idiom, and you pass allocators in as
  arguments. There is no garbage collector, no reference counting and no
  destructors.
- **Failures in the signature.** A function declares what can go wrong as a
  set of atoms. A caller handles them with `else` or passes them on with
  `try`.
- **Useful local checks, not a borrow checker.** Pointers and slices get
  origin and escape checks within a function. The language does not claim
  memory safety: it is deliberately unsafe, with useful local checks.
- **Generic code through concepts,** dispatched statically or at run time
  through `any`.
- **No macros and no compile-time execution.**
- **Native code from its own backends,** handed to the platform's assembler
  and linker.

## Installing

`refine` is Landin's compiler, and the command you run for everything else
too: checking, running and compiling programs, formatting source, and the
language server and debug adapter your editor starts. An install gives you
`refine`, a few further commands you run through it, and Landin's standard
library.

On Linux x86-64 or arm64, on a Mac with Apple Silicon and macOS 26 or
later, or on FreeBSD x86-64, run the install script:

```sh
curl -fsSL https://www.701.dev/install.sh | sh
```

It unpacks the newest release into `~/.landin` and prints the line that
puts `~/.landin/bin` on your `PATH`: run that line in your shell, and add
it to your shell's startup file for the shells you open later. There are
six ways to get `refine`,
each described under [Install routes in detail](#install-routes-in-detail):

| route | where `refine` runs |
| --- | --- |
| [the install script](#with-the-install-script) | Linux x86-64 and arm64, macOS 26 or later on Apple Silicon, FreeBSD x86-64 |
| [Homebrew](#with-homebrew) | macOS 26 or later on Apple Silicon, Linux x86-64 and arm64 |
| [a release archive](#from-a-release) | Linux x86-64 and arm64, macOS 26 or later on Apple Silicon, FreeBSD x86-64 |
| [a container](#in-a-container) | Linux amd64 and arm64, under Docker or Podman |
| [nix](#with-nix) | Linux x86-64 and arm64, macOS 26 or later on Apple Silicon |
| [from source](#from-source) | Linux x86-64 and arm64, macOS on Apple Silicon, FreeBSD x86-64 and arm64 with a toolchain built from source |

No route runs `refine` on Windows or on an Intel Mac. Programs for
Windows are built with `refine` on Linux; see [Targets](#targets).

Linking, and so `refine run`, needs the system's GCC on Linux, Xcode's
command-line tools on macOS, and the base system's `cc` on FreeBSD, with
binutils' `as` on FreeBSD x86-64; see
[the linker on Linux and macOS](#the-linker-on-linux-and-macos).

### Checking the install

Run `refine version`. It names the compiler: a release, or
`refine dev (01234567)` for a build from a clone. Its `library: ` line
names the directory the standard library is read from: the archive's
`lib/landin`, the one in Homebrew's directory for the package, or the
clone. The lines under it name the `citations.txt`
that `refine explain` reads, say whether it can be read, and list each
command shipped beside `refine` with its path.

Use 0.2.9 or later: [the first program](#your-first-program) needs
`refine run` and `hosted/blocking`, both newer than 0.2.8.

## Your first program

With `refine` installed, make a directory for the program and go into it:

```sh
mkdir hello
cd hello
```

Save this there as `main.ldn`:

```landin
import core/io
import hosted/blocking

public main: () -> (code: i32) =
    host := blocking.new()
    io.write(host, io.out(host), "Hello, world!\n") else none
    code = 0
end main
```

Run it:

```sh
refine run main.ldn
```

It prints

```text
Hello, world!
```

`refine run` compiles the program into a private temporary directory, runs
it, exits with its status and removes the directory. To keep the
executable, compile it instead; the executable prints the same line:

```sh
refine compile main.ldn -o hello
./hello
```

`blocking.new()` is the program's handle on the operating system, and
`io.write` writes through it. Writing can fail; `else none` says that here
it does not matter. [The tour](tour.md) starts from this program and
explains each line.

### When a check stops your program

A failed check stops the program and prints its place. An index past the
end of an array, for example, prints `main.ldn:4:12: trap: out_of_range`.
The shell then reports an illegal instruction, or on some systems a trace
trap, with a status above 128. That is the check stopping the program, not
the compiler crashing.

## What to read next

| read | for |
| --- | --- |
| [The tour](tour.md) | the language, from this program up, one numbered entry at a time |
| [`examples.md`](examples.md) | complete programs to copy, compile and run |
| [Landin for C programmers](docs/from-c.md) | the Landin form of each C habit you bring |
| [Starting a project](docs/starting.md) | a package of your own with `refine init`, the packages it needs with `refine add`, `refine tree`, and its documentation with `refine doc` |
| [The refine manual](docs/refine.md) | every `refine` command: what it is for, how to use it, its options, the files it reads and writes and its exit statuses |
| [The library reference](docs/library.md) | every public module of `core`, `strings`, `numeric`, `hosted` and `platform`, with examples |
| [Editor support](highlight/README.md) | highlighting for many editors, JetBrains IDEs among them, and packages that start the language server in Neovim, Helix, Emacs, Zed, VS Code, Vim, Sublime Text and Kate |

All of them are also published as reading copies at
<https://www.701.dev>, where every `[NNNN]` citation links to the construct
it names. Questions, bugs and ideas go to
[Discussions](https://github.com/701-dev/Landin/discussions), as
[Questions, bugs and ideas](#questions-bugs-and-ideas) describes.

## refine in brief

The commands you use while writing a program:

| command | what it does |
| --- | --- |
| `refine check main.ldn` | check a whole program, writing nothing |
| `refine run main.ldn -- ARGS` | compile, run and remove a program, exiting with its status |
| `refine test geometry` | compile a module with its `*_test.ldn` files and run its `test_` routines, each failed check reported at its line; `--filter=TEXT` runs those whose names contain TEXT, and `refine test core/fault` a library module's |
| `refine build` | build the project in the working directory from its `landin.package`: its packages, their `needs` and a `--profile=NAME`'s target and options, each program into `.landin/build/` |
| `refine init me/hello` | start a package in the working directory: its `landin.package`, a program, a module and a test that `refine build` and `refine test` take at once |
| `refine add ../util` | add a package to `landin.package`'s `needs`, keeping its comments and layout, and update `landin.lock`; a remote one is `refine add example.com/owner/name v1.2.0` |
| `refine tree` | show the packages the project needs, and what each of them needs, with the versions the lock chose |
| `refine doc` | write the project's documentation into `.landin/doc/` as static HTML: a page for each package and module, from the `public` declarations and their `---` doc comments, every doc reference checked |
| `refine fetch --vendor` | fetch the remote packages the project needs with Git, lock each in `landin.lock` with its tree's SHA-256, and keep them in `vendor/` for offline builds |
| `refine compile main.ldn -o prog` | compile and link an executable |
| `refine compile --debug=full ...` | include source debugging for GDB or LLDB |
| `refine compile --target=linux-arm64 ...` | compile for another target; `refine targets` lists them |
| `refine fmt main.ldn` | rewrite a source in the one layout; `--check` only reports |
| `refine fix main.ldn` | apply every exact fix the compiler's report carries, such as a removed form's rewrite; `--code=L0696` applies only that code's fixes; `--check` only reports |
| `refine explain L0301` | explain a diagnostic code and what to change. It also explains a numbered paragraph of the tour or `spec.md`, `[1760]`, or a decision, `D275`, one of the files under `docs/decisions/`. It reads them from the `citations.txt` installed with the library |
| `refine version` | name the compiler, the library it uses and the commands shipped beside it |
| `refine targets` | list the described targets, their CPU feature levels and debug modes; `--json` gives structured output |
| `refine --help`, `refine compile --help` | every command, and one command's options |
| `refine help compile`, `refine help reference` | the same command help, and the reference of every built-in command |

Editors, firmware, C and extensions:

| command | what it does |
| --- | --- |
| `refine site prog SITE` | name the source line and the failed check of the panic site a program's handler received, from the table `--panic-map` writes beside it |
| `refine site prog FILE LINE COLUMN` | name the source position of a caller's three coordinates, from the same table |
| `refine lsp` | the language server an editor starts |
| `refine dap` | the debug adapter an editor starts: a Debug Adapter Protocol server that debugs through GDB or LLDB and shows a panic at its source line |
| `refine svd --policy=P.json --out-dir=DIR CHIP.svd` | generate a chip's register modules and interrupts from its SVD (System View Description); see [devices](devices/README.md) |
| `refine bindings --clang=clang-19 ... api.h` | generate Landin bindings and C adapters for C headers; see [bindings](bindings/README.md) |
| `refine completion bash` | print shell completion definitions; also `zsh` and `fish` |
| `refine NAME ...` | run `refine-NAME`, a command shipped beside `refine` or found on `PATH`; `refine help` lists them |

`refine help reference` prints the complete interface of the built-in
commands, [the refine manual](docs/refine.md) explains each command with
examples, and [the command line](docs/capabilities.md#the-command-line)
lists what it supports. `svd`, `bindings`, `site` and `dap` are split commands,
executables of their own that `refine` runs from `libexec/landin`, and
print their own help: `refine help svd` or `refine svd --help`.

## Current compiler capabilities

This section is a summary. [What refine does today](docs/capabilities.md)
is the full inventory.

### Targets

The tables say what `refine` builds for each target and how the
project's automated tests, its continuous integration (CI), run that
target; see [Building and checking](#building-and-checking).

Hosted targets:

| target | builds | tested |
| --- | --- | --- |
| Linux x86-64, Linux arm64 | hosted executables | natively, with GDB |
| Linux RV64 | hosted executables | under QEMU's user emulation, with GDB |
| macOS arm64 | hosted executables | natively, with LLDB |
| FreeBSD x86-64 and arm64 | hosted executables, emitted on Linux, or on FreeBSD by `refine` built there | in FreeBSD VMs, with LLDB |
| Windows x86-64 and arm64 | hosted executables, emitted on Linux | natively on Windows runners, with LLDB |

An x86-64 build assumes `x86-64-v3` unless it names another level: AVX2
and fused multiply-add, which Intel has had since Haswell (2013) and AMD
since Excavator (2015). `--level=x86-64-v1` builds for any x86-64
processor.

On a processor without the level, a default build stops before `main`,
saying so. That check is in a static Linux executable (the default, not
one built with `--link=libc`) and in every Windows image.

Firmware targets:

| target | builds | on boards | tested |
| --- | --- | --- | --- |
| Cortex-M | boot or RAM firmware for the device description it imports, or for the reference firmware profile of 32 KiB flash and 16 KiB RAM | RP2040, RP2350 and STM32H753, whose Cortex-M7 uses its float unit and caches | under the pinned QEMU, with GDB |
| WebAssembly | `wasm32`, `wasm32-wasi` and [`wasm32-browser`](docs/refine.md#browser-webassembly) | 32-bit linear memory | Wasmtime, Node and Chromium |
| Xtensa | firmware at `xtensa-esp32` (LX6, default) or `xtensa-esp32s3` (LX7) | ESP32 and ESP32-S3 | under Espressif's QEMU |
| RV32 | firmware at `rv32imc` or `rv32imac` for the device description it imports, or within the same reference's capacities | ESP32-C3, ESP32-C5 and RP2350 Hazard3 | under Espressif's QEMU |

[What refine does today](docs/capabilities.md#targets) says what each board
run records and what CI checks for each target.

### Language, library and tooling

- **The enabled language:** functions, aggregates and variants, declared
  failures with `else` and `try`, `defer` and `undo`, generics and concepts
  with static or `any` dispatch, local origin and escape checks, directory
  modules, atomics, volatile access and packed register images, and
  stackful fibres on every native target.
- **The library,** in five namespaces: `core`, `strings`, `numeric`,
  `hosted` and `platform`. The table under this list says what they hold.
- **The C boundary:** each hosted target's C ABI, packed and flexible
  records, callbacks and variadic calls. Cortex-M's AAPCS32, RV32's soft-float
  `ilp32` and Xtensa's windowed ILP32 support fixed-arity C signatures.
  `refine bindings` generates bindings over Clang.
- **Code generation:** on every target, the target code is
  byte-identical whatever the build directory, environment or order, with
  the conditions [the target contracts](docs/targets.md) list for each
  artifact: debug information records the compilation directory, and the
  build report the source paths as written. A linked hosted image without
  `--debug` is too, on one host's toolchain and under one output name. The backends allocate registers,
  inline and simplify for speed, and emit only the functions a program
  reaches.
  [The Benchmarks Game, measured](docs/benchmarks.md) compares all ten
  of the game's programs with C, Ada, Rust, Go, Node.js and Python.
- **Tooling:** source debugging with GDB or LLDB on the hosted targets,
  line and function debugging with GDB on Cortex-M and line information
  under `--debug=lines` on RV32 and Xtensa, a formatter, a language
  server, a debug adapter that an editor runs over GDB or LLDB, explained
  diagnostics with fixes, stack-depth reports, and `refine site`, which
  turns a panic site into its source line.

What the library's namespaces hold:

| namespace | what it holds |
| --- | --- |
| `core` | allocators, containers, text, JSON, CBOR, MessagePack, TOML, CSV, I/O, time, dates with their ISO 8601 and RFC 3339 text and time zones from the IANA database or POSIX rules, networking, serial line settings, random numbers, atomic cells, SHA-2, SHA-3, SHAKE, BLAKE3, HMAC, HKDF, ChaCha20-Poly1305, AES-GCM, X25519, Ed25519, bit operations and byte order; the elementary mathematical functions; integers and rationals of any size; command-line arguments parsed against a table with their help; and floats written and read as text, with a template's placeholders taking Rust's format specification. Each provider has a fake for testing. |
| `strings` | as available as `core`: Base64, hex, UUIDs, URLs, Unicode text, character encodings, numbers written for CLDR's locales and regular expressions |
| `numeric` | as available as `core`: the special functions; complex numbers; Q15 and Q31 fixed point; Fourier transforms, convolution and correlation; dense linear algebra's vectors and matrices with LAPACK's factorizations, solves, least squares, eigenvalues and singular values, and a matrix's exponential and square root; optional worker teams for matrix products, triangular solves and LU, Cholesky and QR; roots, minima, derivatives and integrals of a function of one variable; polynomials and their roots; interpolation by polynomials and splines; minimization, least squares, nonlinear equations and linear programs; ordinary differential equations, stiff ones and events among them; partial differential equations by finite differences on grids and finite volumes on meshes of polygons and polyhedra; statistics with the common distributions, their draws, the standard tests and linear regression; learning from data by clustering, principal components, nearest neighbours, regression, naive Bayes and decision trees; digital filters with their windows, FIR and IIR filtering and the design of both; sparse matrices and their iterative solvers; small vectors, rotations and transforms |
| `hosted` | providers over POSIX on Linux, macOS and FreeBSD and over Windows' own interface (`platform/windows`) on Windows, among them threads started as a group a function joins. [HTTP/1.1 clients and servers](docs/library.md#hostedhttp) run over blocking or fibre connections. `hosted/app` runs a command's work with explicit I/O and heap handles and reports a failure in words. |
| `platform` | modules for the narrower target scope each one declares, such as `platform/windows` |

A Linux executable links no C library unless `--link=libc` asks for one.

## Install routes in detail

### With the install script

On Linux x86-64 or arm64, on a Mac with Apple Silicon and macOS 26 or
later, or, from 0.2.12, on FreeBSD x86-64:

```sh
curl -fsSL https://www.701.dev/install.sh | sh
```

It downloads the newest release's archive for your platform, the one
[From a release](#from-a-release) describes, checks it against the
`.sha256` published beside it and unpacks it into `~/.landin`. On Linux
that is the static archive unless you ask for the other one. It edits
none of your files and needs no root: it prints the line that puts
`~/.landin/bin` on your `PATH`, which you add to your shell's startup
file. Run it again to replace that install with the newest release.

Options follow `sh -s --`. To install a named release into a directory
of your choosing:

```sh
curl -fsSL https://www.701.dev/install.sh | sh -s -- --version 0.2.11 --dir ~/opt/landin
```

From 0.2.12 a release has two archives for each Linux
architecture, and `--variant static` or `--variant dynamic` chooses
between them. Without the option you get the static one, which starts on
any Linux. The dynamic one uses your system's glibc and needs glibc 2.38
or later:

```sh
curl -fsSL https://www.701.dev/install.sh | sh -s -- --variant dynamic
```

The option is for Linux only. On a Mac or on FreeBSD the script refuses
it, because each of them has one archive.

`--list` prints the archive names that today's packaging gives for the
version, both Linux ones among them. It does not ask the release, so for
an old release it may name archives that release never published.

`--help` lists the options. The script is [`install.sh`](install.sh) in
this repository, served unchanged; read it before you run it if you like.

Two of its refusals concern your host:

- A host no archive serves: Intel Macs, Macs older than macOS 26, FreeBSD
  on arm64, Windows and other CPU architectures among them.
- An archive whose `refine` does not start on your host, which the script
  finds after downloading and checking it. That is what the dynamic
  archive, and every archive of 0.2.11 and earlier, does on NixOS, on
  musl distributions and with a glibc older than 2.38.

In both cases it says so, installs nothing, and names nix and the source
build instead. For `--variant dynamic` it also says that the dynamic
archive needs glibc 2.38 and that the static one starts on any Linux.

With the GitHub CLI installed, the script also prints the commands that
check the archive's attestation, as [From a release](#from-a-release)
describes.

To remove the install, delete `~/.landin`.

### With Homebrew

Homebrew installs `refine` on a Mac with Apple Silicon and macOS 26 or
later, and on Linux x86-64 and arm64. An Intel Mac is not covered.

```sh
brew install 701-dev/tap/landin
```

`brew upgrade landin` updates it and `brew uninstall landin` removes it.
To move an install from the earlier tap `janhaan/tap`, run `brew
uninstall landin`, then the command above.
The formula moves to a new release within a day of its publication.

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

### From a release

The archive for your platform on
[the releases page](https://github.com/701-dev/Landin/releases) holds
`bin/refine`, the commands it runs from `libexec/landin` and the library
under `lib/landin`, with no top-level directory. Unpack it into a
directory of its own and put its `bin` on your `PATH`.

From 0.2.12, a release publishes two archives for each Linux
architecture, x86-64 and arm64: a static one, which has the platform's
name, and a dynamic one beside it. macOS has one archive, as before, and
FreeBSD x86-64 has one too.

| archive | what it needs and where it runs |
| --- | --- |
| Linux, static: `landin-VERSION-x86_64-linux.tar.gz` and `landin-VERSION-aarch64-linux.tar.gz` | Its `refine` and the commands it runs have glibc linked in. It asks for no loader and no shared library, so it runs on any Linux: musl distributions such as Alpine, NixOS, and distributions whose glibc is older. |
| Linux, dynamic: `landin-VERSION-x86_64-linux-dynamic.tar.gz` and `landin-VERSION-aarch64-linux-dynamic.tar.gz` | Its `refine` uses the system's glibc, so it takes the system's glibc fixes. It needs glibc 2.38 or later and its standard loader, `/lib64/ld-linux-x86-64.so.2` on x86-64 and `/lib/ld-linux-aarch64.so.1` on arm64. It does not start on Debian 12 (glibc 2.36), Ubuntu 22.04 (2.35) or RHEL 9 (2.34), nor on NixOS or a musl distribution. |
| macOS: `landin-VERSION-aarch64-darwin.tar.gz` | Its `refine` needs macOS 26 or later. |
| FreeBSD x86-64: `landin-VERSION-x86_64-freebsd.tar.gz` | Its `refine` needs only the base system and links with its `cc` and binutils' `as` (`pkg install binutils`). |

**0.2.11 and earlier** have one Linux archive for each architecture, and
those stay published. Each has the platform's name but is a dynamic one,
linked against the glibc of Ubuntu 24.04, with the same needs as the
dynamic archive above. Where it does not start, install with nix or build
from source.

**glibc's licence.** The static archive holds two more files at its top
level, which the dynamic one does not have:

- `LICENSE-GLIBC` is the copyright file of the Debian or Ubuntu
  `libc6-dev` package whose `libc.a` was linked in, with glibc's licence,
  the LGPL, version 2.1 or later.
- `NOTICE-GLIBC` names that glibc by its package version and
  distribution, says where its source is, and says how to relink `refine`
  with a modified glibc from Landin's public source.

**The checksum.** Beside each archive is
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

**The attestation** does: the release workflow built each archive from
its tag. With the GitHub CLI, check a downloaded archive before you unpack it:

```sh
gh attestation verify landin-VERSION-PLATFORM.tar.gz --repo 701-dev/Landin \
  --signer-workflow 701-dev/Landin/.github/workflows/release.yml \
  --source-ref refs/tags/vVERSION --deny-self-hosted-runners
```

Releases up to 0.2.10 were built before the repository moved from the
account `JanHaan` to the organisation `701-dev`, and their attestations
name the old owner: for those, write `JanHaan` for `701-dev` in both
options.

**Debug archives.** Each archive leaves the compiler's debug information
out and publishes it beside it as `landin-VERSION-PLATFORM-debug.tar.gz`,
which for a dynamic archive ends in `-dynamic-debug.tar.gz`. You need
that file only to read a crash of the compiler itself.

### In a container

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

**Running a program.** The image's working directory is `/work`. Mount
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

**Checking an image.** The release workflow attests each image. With the
GitHub CLI, check one:

```sh
gh attestation verify oci://ghcr.io/701-dev/landin:VERSION --repo 701-dev/Landin \
  --signer-workflow 701-dev/Landin/.github/workflows/release.yml \
  --source-ref refs/tags/vVERSION --deny-self-hosted-runners
```

**Other targets.** The image links only for Linux on its own
architecture. It holds no toolchain for firmware (Cortex-M, RISC-V,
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

**Debugging.** To debug inside a container, install `gdb` the same way.
It needs no extra capability. It warns that it cannot turn off address
randomisation, which Docker's default security profile refuses, so a
program's addresses can differ from one run to the next.

**Updates.** An image moves only at a release: the Debian packages inside
are the ones of the day the release was built.

**Building the compiler.** A second image,
`ghcr.io/701-dev/landin-contributor:VERSION`, is for building the
compiler itself. See [Building and checking](#building-and-checking).

### With nix

This command installs the prebuilt compiler and puts `refine` on your
`PATH`:

```sh
nix --extra-experimental-features 'nix-command flakes' \
    profile install github:701-dev/Landin
```

It works on Linux x86-64, Linux arm64 and macOS arm64. It fetches the
release archive that the flake's revision pins, about 17 MB, and compiles nothing, so it takes
seconds. On Linux, from 0.2.12, that is the static
archive.

You can leave the `--extra-experimental-features` option out once
`experimental-features = nix-command flakes` is in `~/.config/nix/nix.conf`.

To run `refine` without installing it, use `nix run`. Everything after
`--` goes to `refine`:

```sh
nix run github:701-dev/Landin -- version
nix run github:701-dev/Landin -- run main.ldn
```

The second line runs [the first program](#your-first-program).

To build from source instead, for example to get unreleased changes from
main, install `#refine`. The first source build also fetches the pinned
toolchain, which takes a few minutes:

```sh
nix profile install github:701-dev/Landin#refine
```

In a clone, `nix build .#refine` builds the checkout into `result/`, and
`nix build` alone fetches the release.

### From source

On Linux x86-64, Linux arm64 or a Mac with Apple Silicon, you can fetch
the pinned GNAT and GPRbuild and build from a clone. Their makers publish
no FreeBSD archive: on FreeBSD x86-64 and arm64 the pinned versions are
built from source first,
as [the toolchain's record](compiler/ada/TOOLCHAIN.md#freebsd-built-from-source)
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

A static `refine` linked against musl and the jemalloc allocator has been
built once, as a test, and the project does not build or publish one. It
was built on Alpine 3.24, for x86-64 only, with Alpine's GNAT 15.2 and a
GPRbuild 26.0.0 built from its sources. The pinned GNAT 16.1 has no musl
build. Run with jemalloc's thread cache off (`MALLOC_CONF=tcache:false`),
it passed the whole test program, 1279 of 1279 cases. On the scaling
corpus it compiled about 6 % slower than the static glibc build. arm64
was not built.

Making one needs source changes that are not in this repository, so you
would have to make them yourself: two musl portability fixes in the C
adapters, about twenty workarounds for GNAT 15.2, the jemalloc link and
its heap figure, and accepting a musl host triple as Linux. Without the
last, a `refine` built for musl refuses every compile that does not pass
`--target=linux-x86-64`. The static glibc archive is the supported way to
run `refine` on a musl distribution.

This `refine` reads the clone's library, so put its directory on your
`PATH` rather than copying it elsewhere.

### The linker on Linux and macOS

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

## The roadmap

[`ROADMAP.md`](ROADMAP.md) is the sole authority for open work. In short:

- **The first roadmap** built the enabled language, hosted Linux, native
  macOS and Cortex-M firmware. It closed with the pre-v1 language
  feature-complete, a claim about coverage and nothing else.
- **The second roadmap** took the compiler to an editor, more hosted
  targets, the microcontrollers people buy, a library split into
  freestanding and hosted halves, concurrency and the start of measured
  optimization. Its Windows phase was never started.
- **The third roadmap** rebuilt the project's process, split `refine` into
  commands, simplified the language, divided the standard library by subject
  (`core/*`, `numeric/*`, `strings/*`), added Windows x86-64 and arm64, added
  install routes and expanded the library with numerical methods, Unicode,
  encodings, locales and regular expressions.
- **The current roadmap** trims the gate to three tiers with cross-provider
  reviews, makes `spec.md` standalone and readable, closes the RV32/Xtensa C
  ABI gaps, brings `refine test`, `refine build`, package management
  (`refine fetch`, `landin.lock`, `vendor/`), project commands and
  `refine doc` into mainline, adds dates
  and time zones, wire/web primitives, structured logging, immediate and
  retained serdes with XML, pure-Landin cryptography with constant-time
  verification and a native WebAssembly (`wasm32`) backend. Measured compiler
  and library optimization, crypto validation and repeatable multi-provider
  documentation passes run beside all of it.

**Next roadmap item: R16.91 — A routine weighed on its body after simplification (held for R16.92) (planned).**

## Questions, bugs and ideas

Ask questions, report bugs and friction, and propose ideas or changes to
the language in
[Discussions](https://github.com/701-dev/Landin/discussions). Each
category's form says what a report needs.

- A typo, a mistake in the documentation, a refusal that did not help or
  an idea each get a thread of their own.
- Put suggestions for the next roadmap in
  [its standing thread](https://github.com/701-dev/Landin/discussions/2).
- Report a security vulnerability privately, through
  [GitHub's private reporting](https://github.com/701-dev/Landin/security/advisories/new),
  and never in a discussion.

The repository has no issue tracker: a discussion that leads to work
becomes an item in `ROADMAP.md` or a register record under
`roadmap/register/`. Everyone taking part follows the
[code of conduct](CODE_OF_CONDUCT.md).

## Working on Landin

[`AGENTS.md`](AGENTS.md) is the guide to working in this repository, for
people and agents alike. It holds the order of authority among the
documents, the common commands, the continuous-integration (CI) gate and
the rules the compiler keeps. For the full command reference it points to
[`docs/process.md`](docs/process.md#command-reference).

[The validation workflow](docs/process.md) explains the edit, test and push
loop.

Feedback goes to GitHub Discussions, as
[Questions, bugs and ideas](#questions-bugs-and-ideas) describes. If you
propose a change there, say which checks cover it: `python3 check.py` for
documentation, or the focused tests the workflow describes for code.

### What is in the repository

| path | what it is |
| --- | --- |
| `tour.md` | the language explained, as a numbered "learn X in Y minutes". Teaches; does not decide. |
| `spec.md` | the normative specification: the grammar and the rules in ten chapters by subject. Its paragraphs cite the decisions, which are recorded one file each under `docs/decisions/` and indexed in `docs/decisions.md`. |
| `spec-targets.md` | its normative companion: what a rule leaves to the selected target, C ABI or toolchain. |
| `handoff.md` | the design in one page, and which decisions must not be quietly reversed. |
| `ROADMAP.md` | the sole authority for open work: phases, dependencies, gates and the retained positions. The register of work waiting for a trigger is one file a row under `roadmap/register/`, with a generated overview in `roadmap/register.md`; decisions only the maintainer can take are under `roadmap/questions/`, and the inputs the decision items cite under `roadmap/inputs/`. |
| `examples.md` | complete programs, each printing what it computes; the gate runs every one. |
| `prototype-*.md` | the five design stress tests; see [The prototypes](#the-prototypes). |
| `compiler/ada/` | [the Ada 2022 bootstrap compiler](compiler/ada/README.md): `refine`, its frontend, verified IR, native backends and test harness. |
| `compiler/tests/` | [the fixtures](compiler/tests/README.md), in a format that outlives the implementation checking them. |
| `core/`, `strings/`, `numeric/`, `hosted/`, `platform/` | the standard library. |
| `docs/` | derived guides, never authorities: [the documents' arrangement](docs/documents.md), [diagnostics](docs/diagnostics.md), [formatting](docs/format.md), [the language server](docs/server.md), [starting a project](docs/starting.md), [writing a command for refine](docs/commands.md), [the IR](docs/ir.md), [target contracts](docs/targets.md), [environments](docs/environments.md), and non-normative [design notes](docs/notes/printf-alternative.md). |
| `examples/` | the programs derived from prototypes 2, 3, 4 and 5: [`config_parser/`](examples/config_parser/), [`derived_containers/`](examples/derived_containers/), [`derived_hosted/`](examples/derived_hosted/) and [`derived_server/`](examples/derived_server/). |
| [`bindings/`](bindings/README.md) | `refine bindings`' policy, its tests and its documentation. The C binding generator asks an external Clang for a header's AST (abstract syntax tree), so the compiler never parses C. |
| [`highlight/`](highlight/README.md) | highlighting and editor packages, from VS Code and JetBrains IDEs through Vim, Emacs and Notepad++. |
| `environments/` | `pins.sh`, the one place a toolchain version or checksum is written, and the environments that produce evidence. |
| `scripts/`, `check.py`, `flake.nix` | build, test and check commands, and `nix develop`. |

### The prototypes

The five `prototype-*.md` files are not tutorials and not example programs.
Each was written before the compiler could do what it asks, in order to
make the specification fail. Each ends with its findings, and keeps the
wording that turned out wrong beside its resolution. The prototypes are
sketches that leave bodies out with `...`; what runs is derived from them.

| prototype | what it presses on | what runs |
| --- | --- | --- |
| `prototype-1-driver.md` | a Cortex-M driver from a vendor SVD: registers, DMA (direct memory access), interrupts, a vector table | [the derived driver](compiler/tests/driver/DERIVATION.md) |
| `prototype-2-parser.md` | a parser that recovers from errors rather than stopping at the first | `examples/config_parser/` |
| `prototype-3-containers.md` | generic containers, allocators, escape rules | the `core` containers and `examples/derived_containers/` |
| `prototype-4-app.md` | a hosted application chosen by its command line: runtime dispatch | `examples/derived_hosted/` |
| `prototype-5-server.md` | a server with two requests in flight, and a Cortex-M0 counterpart answering them on one core: fibres, started as a group | `examples/derived_server/` and [the firmware counterpart](compiler/tests/counterpart/DERIVATION.md) |

### Building and checking

```sh
nix develop                  # or set LANDIN_GNAT_HOME and LANDIN_GPRBUILD_HOME
./scripts/build.sh           # the compiler and its test program
./scripts/test.sh            # the complete suite, on Linux
./scripts/dev-test.sh --suite='fixture execution'   # a FILTERED run while editing
python3 check.py             # the mechanical checks over documents and fixtures
```

Without nix, the contributor image of a release,
`ghcr.io/701-dev/landin-contributor:VERSION`, holds the GNAT and GPRbuild
that release's `environments/pins.sh` names, already set up, with
`python3`, `git`, Clang and GDB, for Linux amd64 and arm64. Use the image
of the release whose pins your checkout has, and give its objects a build
tag of their own:

```sh
docker run --rm -v "$PWD:/work" --user "$(id -u):$(id -g)" -e HOME=/tmp \
  -e LANDIN_BUILD_TAG=image ghcr.io/701-dev/landin-contributor:VERSION \
  ./scripts/build.sh --compiler-only
```

`check.py` is not a parser. It is the set of invariants that are cheap to
check and tedious to re-check by hand, and every defect it missed once
belongs in it.

Changes are pushed in batches, and every push runs
[the gate](AGENTS.md#the-mechanical-gate). An ordinary
push runs its lean form, with the target lanes the change reaches. The
full matrix, which tests every target in separate jobs, runs on the
nightly schedule, on a full dispatch, on a `Gate: complete` push, at phase
gates and before releases. The gate is a safety net, not a verdict on a
revision.

[The site](https://www.701.dev) is rendered from these files by
`./scripts/site.sh` and published only from `main`; see
[the site guide](docs/site/README.md). The repository is hosted on
GitHub.

### Where the history is

The design was argued out over a long sequence of numbered revisions, the
prototypes and two outside reviews. That archive is kept separately, and
nothing here depends on it.

What was worth carrying came along. The tour's closing section, WHAT WAS
TRIED AND DROPPED, keeps the things that were designed and then taken out
again, because a reader who does not know them will propose them back.

The exact-revision acceptance that approved every revision through 0.2.0
[is retired](environments/native-ci/README.md).

## License

Copyright (c) 2026 Jan Haan. `MIT OR Apache-2.0`: use this under either
[the MIT license](LICENSE-MIT) or [the Apache License, Version
2.0](LICENSE-APACHE), at your option. [`LICENSE`](LICENSE) says which file
governs what.

What `refine` produces is not a derivative work of `refine`. Compiling a
program places no licensing condition on that program, and neither does
linking `core/*` into it — which is the point of a language that has to fit
in 32 KB of somebody else's flash.

*32 TB is an unverified goal. What it measures at the hosted end, and what
evidence would prove it, are still open, and nothing hosted today
establishes it. Terabytes may vary.
