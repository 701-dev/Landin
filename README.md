# Landin

> Ada, but small. Zig, but sweeter. One systems language from 32 KB to
> 32 TB*. Move fast, keep the pointers, and let the compiler tell you
> when you are being an idiot.

**Status: version 0.2.16. Landin programs build and run on Linux,
macOS, FreeBSD, Windows and WebAssembly, and firmware builds for
Cortex-M, RV32 and Xtensa microcontrollers.**

The language is pre-v1 and still growing. Its compiler, `refine`, builds
programs for Linux (x86-64, arm64 and RV64), FreeBSD (x86-64 and arm64),
macOS (arm64), Windows (x86-64 and arm64) and WebAssembly (freestanding,
WASI and browser), and firmware for Cortex-M, 32-bit RISC-V and the
Xtensa cores of the ESP32 and ESP32-S3.
[Current compiler capabilities](#current-compiler-capabilities) lists what
works today.

## What Landin is

Landin is a systems programming language with its compiler and a small
standard library, all designed and built from scratch. It is named after
Peter Landin, who coined the term *syntactic sugar* and wrote *The Next 700
Programming Languages* in 1966 — this one is the 701st.

One target range covers all of it, and code is written the same way across
the range: a Cortex-M0 with 32 KB of flash at one end, a hosted desktop
application at the other.

Memory is manual. Arenas are the idiom and allocators are passed in as
arguments; there is no garbage collector, no reference counting and no
destructors. What can go wrong is declared in the signature: a function
names its failures as a set of atoms, named values such as `not_found`,
and a caller handles them with `else` or passes them on with `try`.
Pointers and slices get origin and escape checks within a function — the
compiler tracks the storage a reference comes from and refuses the escapes
it can see, such as returning a pointer to a local — but the language does
not claim memory safety. It is deliberately unsafe, with useful local
checks rather than a borrow checker.

- Generic code works through concepts, named sets of operations a type
  provides, dispatched statically or at run time through `any`.
- There are no macros and no compile-time execution.
- Native code comes from Landin's own backends, handed to the platform's
  assembler and linker.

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

It unpacks the newest release into `~/.landin`. If `~/.landin/bin` is
not on your `PATH` yet, it prints the line that puts it there: run that
line in your shell, and add it to your shell's startup file for the
shells you open later. There are six ways to get `refine`, each
described in full in [Installing Landin](docs/install.md):

| route | where `refine` runs |
| --- | --- |
| [the install script](docs/install.md#with-the-install-script) | Linux x86-64 and arm64, macOS 26 or later on Apple Silicon, FreeBSD x86-64 |
| [Homebrew](docs/install.md#with-homebrew) | macOS 26 or later on Apple Silicon, Linux x86-64 and arm64 |
| [a release archive](docs/install.md#from-a-release) | Linux x86-64 and arm64, macOS 26 or later on Apple Silicon, FreeBSD x86-64 |
| [a container](docs/install.md#in-a-container) | Linux amd64 and arm64, under Docker or Podman |
| [nix](docs/install.md#with-nix) | Linux x86-64 and arm64, macOS 26 or later on Apple Silicon |
| [from source](docs/install.md#from-source) | Linux x86-64 and arm64, macOS on Apple Silicon, FreeBSD x86-64 and arm64 with a toolchain built from source |

No route runs `refine` on Windows or on an Intel Mac. Programs for
Windows are built with `refine` on Linux; see [Targets](#targets).

Linking, and so `refine run`, needs the system's GCC on Linux, Xcode's
command-line tools on macOS, and the base system's `cc` on FreeBSD, with
binutils' `as` on FreeBSD x86-64; see
[the linker on Linux and macOS](docs/install.md#the-linker-on-linux-and-macos).

### Checking the install

Run `refine version`. It names the compiler: a release, or
`refine dev (01234567)` for a clean build from a clone that is not
exactly on a release's tag; a build with uncommitted changes adds the
revision and `dirty`. Its `library: ` line names the directory the standard
library is read from: the archive's `lib/landin`, the one in Homebrew's
directory for the package, or the clone. From 0.2.11, the lines under it
name the `citations.txt` that `refine explain` reads, say whether it can
be read, and list each command shipped beside `refine` with its path.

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

A failed check, such as an index past the end of an array, stops the
program at once. With the default report, a program on Linux, macOS,
FreeBSD or Windows first prints the check's kind on standard error, and
its place where the source is known: for example
`main.ldn:4:9: trap: out_of_range`. Nothing runs after it, not even a
`defer`.

The default handler then ends the program with a trap instruction. On
Linux, x86-64 and RV64 receive SIGILL and arm64 receives SIGTRAP, which a
shell usually reports as status 132 and 133. `refine run` exits with 128
plus the signal's number. On Windows the program ends with the status
`0xC000001D`. That is the check stopping the program, not the compiler
crashing.

By default firmware stops without printing. A program can declare a
handler of its own, which receives the check's kind and site, reports in
its own way and cannot resume; [the tour](tour.md) explains both in
[1670]. A WebAssembly module traps as its host's rules say.

## What to read next

| read | for |
| --- | --- |
| [The tour](tour.md) | the language, from this program up, one numbered entry at a time |
| [`examples.md`](examples.md) | complete programs to copy, compile and run |
| [Landin for C programmers](docs/from-c.md) | the Landin form of each C habit you bring |
| [Starting a project](docs/starting.md) | a package of your own: `refine init`, `build`, `test`, `add`, `fetch`, `tree` and `doc` |
| [The refine manual](docs/refine.md) | every `refine` command: what it is for, how to use it, its options, the files it reads and writes and its exit statuses |
| [The library reference](docs/library.md) | every public module of `core`, `strings`, `numeric`, `hosted` and `platform`, with examples |
| [Editor support](highlight/README.md) | highlighting for many editors, JetBrains IDEs among them, and packages that start the language server in Neovim, Helix, Emacs, Zed, VS Code, Vim, Sublime Text and Kate |

All of them are also published as reading copies at
<https://www.701.dev>, where every `[NNNN]` citation links to the construct
it names.

### Straight to a subject

| subject | where |
| --- | --- |
| projects and packages | [starting a project](docs/starting.md), then [the manual's project commands](docs/refine.md#projects-and-packages) |
| audio | [Stream PCM WAV](docs/library.md#numericaudio) through filters, resample, mix voices and schedule MIDI |
| windows | [Present a software image](docs/library.md#corewindow) on [Linux X11](docs/library.md#hostedx11), in AppKit or in a browser, [draw Worker frames with WebGPU or WebGL 2](examples/window/README.md#worker-graphics), or replay input headlessly |
| images | Read and write [PNG](docs/library.md#corepng), [BMP](docs/library.md#corebmp), [JPEG](docs/library.md#corejpeg) and [QOI](docs/library.md#coreqoi), [crop, resize and convert pixels](docs/library.md#corepixels), and [draw clipped paths, images and masks](docs/library.md#coregraphics) |
| compression | [ZIP archives](docs/library.md#corezip), [DEFLATE, zlib and gzip](docs/library.md#corecompress) and hosted [Zstandard and LZ4](docs/library.md#hostedframes) with output limits |
| data formats | readers and writers that the formats share within each one's limits, [`core/data`](docs/library.md#coredata), streaming values or keeping a tree in storage you supply, with [JSON](docs/library.md#corejson), [XML](docs/library.md#coredataxml), [TOML](docs/library.md#coretoml), [CSV](docs/library.md#corecsv), [CBOR](docs/library.md#corecbor), [MessagePack](docs/library.md#coremsgpack) and [YAML block input](docs/library.md#coreyaml), plus [Protocol Buffers wire fields](docs/library.md#coreprotobuf); fixed-width and variable-length (LEB128) integers in [`core/bits`](docs/library.md#corebits) |
| dates and time zones | [`core/date`](docs/library.md#coredate) and [`core/date/tz`](docs/library.md#coredatetz) |
| cryptography | hashes in [`core/sha2`](docs/library.md#coresha2), [`core/sha3`](docs/library.md#coresha3) and [`core/blake3`](docs/library.md#coreblake3); [HMAC generation and verification](docs/library.md#corehmac) and [HKDF](docs/library.md#corehkdf); [ChaCha20-Poly1305](docs/library.md#corechacha) and [AES-GCM](docs/library.md#coregcm); [X25519 and Ed25519](docs/library.md#corecurve25519), [Ed25519 certificate paths](docs/library.md#corex509) and [TLS 1.3 streams](docs/library.md#coretls); and [how secret-dependent code is checked](docs/crypto-verification.md) |
| Durable settings | [Binary keys and values](docs/library.md#coreiokv) with atomic commits, recovery and a [file adapter](docs/library.md#hosteddisk) |
| Documents | [MongoDB](docs/library.md#hostedmongodb) with BSON documents and batched queries |
| SQL | [Statements and transactions](docs/library.md#hostedsql) with optional [SQLite](docs/library.md#hostedsqlite), [PostgreSQL](docs/library.md#hostedpostgres) and [ODBC](docs/library.md#hostedodbc) drivers |
| CouchDB | [Document reads, revision-checked writes and Mango queries](docs/library.md#hostedcouchdb) |
| Terminal input | [`hosted/lineedit`](docs/library.md#hostedlineedit) edits UTF-8 by grapheme cluster, searches history and calls your Tab completer. Pipes supply plain lines. |
| Tracing and metrics | [`hosted/telemetry`](docs/library.md#hostedtelemetry) carries W3C trace context, correlates structured logs and exports spans, counters and histograms to OpenTelemetry |
| HTTP | [`hosted/http`](docs/library.md#hostedhttp): HTTP/1.1 clients and servers, [HTTPS](docs/library.md#hostedhttps), [HTTP/2](docs/library.md#hostedhttp2) with multiplexed streams, [typed RPC](docs/library.md#hostedrpc) with static and DNS discovery, method and path routing, streaming multipart uploads, WebSocket upgrades and server-sent events |
| WebAssembly | [a first program on each of the three targets](docs/target-wasm.md), [choosing between them](docs/refine.md#webassembly) and [compiling for the browser](docs/refine.md#browser-webassembly) |
| firmware | a first program under QEMU, and how to package it for a board, for [Cortex-M](docs/target-cortex-m.md), [RV32](docs/target-rv32.md) and [Xtensa](docs/target-xtensa.md) |

Questions, bugs and ideas go to
[Discussions](https://github.com/701-dev/Landin/discussions), as
[Questions, bugs and ideas](#questions-bugs-and-ideas) describes.

## refine in brief

The commands you use while writing a program:

| command | what it does |
| --- | --- |
| `refine check main.ldn` | check a whole program, writing nothing |
| `refine run main.ldn -- ARGS` | compile, run and remove a program, exiting with its status |
| `refine test geometry` | compile a module with its `*_test.ldn` files and run its `test_` functions, each failed check reported at its line on a hosted run; `--filter=TEXT` runs those whose names contain TEXT, and `refine test core/fault` a library module's |
| `refine build` | build the project in the working directory from its `landin.package`: its packages, their `needs` and a `--profile=NAME`'s target and options, each program into `.landin/build/` |
| `refine init me/hello` | start a package in the working directory: its `landin.package`, a program, a module and a test that `refine build` and `refine test` take at once |
| `refine add ../util` | add a package to `landin.package`'s `needs`, keeping its comments and layout, and update `landin.lock`; a remote one is `refine add example.com/owner/name v1.2.0` |
| `refine tree` | show the packages the project needs, and what each of them needs, with the versions the lock chose |
| `refine doc` | write the project's documentation into `.landin/doc/` as static HTML: a page for each package and module, from the `public` declarations and their `---` doc comments, every doc reference checked |
| `refine fetch --vendor` | fetch the remote packages the project needs with Git, lock each in `landin.lock` with its tree's SHA-256, and keep them in `vendor/` for offline builds |
| `refine compile main.ldn -o prog` | compile and link an executable |
| `refine compile --debug=full ...` | include source debugging for GDB or LLDB |
| `refine compile --target=linux-arm64 ...` | compile for another target; `refine targets` lists them |
| `refine fmt main.ldn` | rewrite a source in the one layout; a source that does not scan or parse is refused, and wrong names or types do not stop it; `--check` only reports |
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
| `refine dap` | the debug adapter an editor starts: a Debug Adapter Protocol server that debugs through GDB or LLDB; for a program compiled with `--panic-map`, it shows a stop in `panic_handler` at the failed check's line and column |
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
one built with `--link=libc`, which glibc's loader refuses instead), in a
FreeBSD x86-64 executable and in every Windows image.

WebAssembly targets, each with its own contract:

| target | builds | tested |
| --- | --- | --- |
| [`wasm32`](docs/target-wasm.md#a-first-module-wasm32) | a freestanding module with no imports | under Wasmtime and Node |
| [`wasm32-wasi`](docs/target-wasm.md#a-first-command-wasm32-wasi) | a WASI Preview 1 command, run with `wasmtime main.wasm` | under Wasmtime |
| [`wasm32-browser`](docs/target-wasm.md#a-first-browser-program-wasm32-browser) | a module for a web page, with [its JavaScript bridge](docs/refine.md#browser-webassembly), shared memory and Workers | under Node and headless Chromium |

Build a freestanding module with
`refine compile --target=wasm32 main.ldn -o main.wasm`, whose host calls
its `landin_main` when it has one; write `--target=wasm32-wasi` for a
WASI command, which runs from its `_start`, or `--target=wasm32-browser`
for a module the JavaScript bridge runs. All three use 32-bit linear
memory, and `refine` writes the module itself, with no linker.
[WebAssembly](docs/target-wasm.md) says what each provides and runs a
first program on each. WASI's providers can open files under directories
the host preopens for the program, and have no sockets, subprocesses,
threads, events or stack switching; the browser target runs fibres and
Workers.

Firmware targets:

| target | builds | on boards | tested |
| --- | --- | --- | --- |
| [Cortex-M](docs/target-cortex-m.md) | boot or RAM firmware for the device description it imports, or for the reference firmware profile of 32 KiB flash and 16 KiB RAM | RP2040, RP2350 and STM32H753, whose Cortex-M7 uses its float unit and caches | under the pinned QEMU, with GDB |
| [Xtensa](docs/target-xtensa.md) | firmware at `xtensa-esp32` (LX6, default) or `xtensa-esp32s3` (LX7) | ESP32 and ESP32-S3 | under Espressif's QEMU |
| [RV32](docs/target-rv32.md) | firmware at `rv32imc` or `rv32imac` for the device description it imports, or within the same reference's capacities | ESP32-C3, ESP32-C5 and RP2350 Hazard3 | under Espressif's QEMU |

[What refine does today](docs/capabilities.md#targets) says what each board
run records and what CI checks for each target.

### Language, library and tooling

The enabled language has integers through 128 bits, functions, aggregates,
nested field and variant patterns, declared failures with `else` and
`try`, `defer` and `undo`, generics and concepts with static or `any`
dispatch, local origin and escape checks, directory modules, atomics,
volatile access and packed register images, and stackful fibres on every
native target.

The library comes in five namespaces: `core`, `strings`, `numeric`,
`hosted` and `platform`. The table below says what they hold.

The C boundary covers each native hosted target's C application binary
interface (ABI), packed and flexible records, callbacks and variadic
calls. Cortex-M's AAPCS32, RV32's soft-float ILP32 and Xtensa's windowed
ILP32 support fixed-arity C signatures, and `refine bindings` generates
bindings over Clang.

Output is reproducible on every target: the target code is byte-identical
whatever the build directory, environment or order, with the conditions
[the target contracts](docs/targets.md) list for each artifact: debug
information records the compilation directory, and the build report the
source paths as written. A linked hosted image without `--debug` is too,
on one host's toolchain and under one output name.

The backends optimize for speed: they allocate registers, inline and
simplify. Where the linker drops unreachable sections, an image keeps the
functions its entry, exports, C references and kept tables reach.
[The Benchmarks Game, measured](docs/benchmarks.md) compares all ten of
the game's programs with C, Ada, Rust, Go, Node.js and Python.

Tooling covers source debugging with GDB or LLDB on the native hosted
targets, line and function debugging with GDB on Cortex-M and line
information under `--debug=lines` on RV32 and Xtensa, a formatter, a
language server, a debug adapter that an editor runs over GDB or LLDB,
explained diagnostics with fixes, stack-depth reports, and `refine site`,
which turns a panic site into its source line.

What the library's namespaces hold:

| namespace | what it holds |
| --- | --- |
| `core`: memory and text | allocators, containers, strided multidimensional views, text, I/O, command-line arguments parsed against a table with their help, and floats written and read as text, with a template's placeholders taking a subset of Rust's format specification |
| `core`: data and time | readers and writers the formats share, streaming values or keeping a tree in storage you supply, with JSON, XML, CBOR, MessagePack, TOML and CSV, whose rows are lists of text; YAML block input and Protocol Buffers wire fields; PNG, BMP, JPEG and QOI images, ZIP archives, streaming DEFLATE, zlib and gzip; structured logging; time, and dates with their ISO 8601 and RFC 3339 text and time zones from IANA database files you supply or POSIX rules |
| `core`: systems and security | networking including freestanding ARP, DHCPv4, UDP and single-connection TCP over Ethernet, Bluetooth LE discovery and GATT notifications, USB CDC serial control transfers, serial line settings, random numbers, atomic cells, bit operations and byte order; SHA-2, SHA-3, SHAKE, BLAKE3, HMAC, HKDF, ChaCha20-Poly1305, AES-GCM, X25519 and Ed25519, written in Landin. Each `core` provider, the value through which a program reaches the host's I/O, time or other services, has a fake for testing. |
| `core`: numbers | the elementary mathematical functions, and integers and rationals of any size |
| `strings` | as available as `core`: Base64, hex, UUIDs, URLs, Unicode text, line breaking, Latin collation, character encodings, numbers written for CLDR's locales and regular expressions |
| `numeric`: linear algebra | dense vectors and matrices with LAPACK's factorizations, solves, least squares, eigenvalues and singular values, and a matrix's exponential and square root; optional worker teams for matrix products, triangular solves and LU, Cholesky and QR; sparse products, Cholesky and iterative solvers; small vectors, rotations and transforms |
| `numeric`: calculus and equations | roots, minima, derivatives and integrals of a function of one variable; polynomials and their roots; interpolation by polynomials and splines; minimization, least squares, nonlinear equations and linear programs; ordinary differential equations, stiff ones and events among them; partial differential equations by finite differences on grids and finite volumes on meshes of polygons and polyhedra |
| `numeric`: data and signals | [dataframes](docs/library.md#numericdataframe) with nullable columns, filters, joins, weighted groups, [line plots and histograms](docs/library.md#numericplots) and [Python column exchange](docs/library.md#hostedpython); statistics with the common distributions, their draws, the standard tests and linear regression; learning from data by clustering, principal components, nearest neighbours, regression, naive Bayes and decision trees; Fourier transforms, convolution and correlation; digital filters with their windows, FIR and IIR filtering and the design of both |
| `numeric`: other | the special functions, complex numbers, binary16 and bfloat16 storage, Q15 and Q31 fixed point, and decimal and binary scales with written rounding |
| `hosted` | providers over POSIX on Linux, macOS and FreeBSD and over Windows' own interface (`platform/windows`) on Windows, among them threads started as a group a function joins. [HTTP/1.1 clients and servers](docs/library.md#hostedhttp) run over blocking or fibre connections. `hosted/app` runs a command's work with explicit I/O and heap handles and reports a failure in words. |
| `platform` | modules for the narrower target scope each one declares, such as `platform/windows` |

`numeric` is as available as `core`. A Linux executable links no C library unless `--link=libc` asks
for one.

## The roadmap

[`ROADMAP.md`](ROADMAP.md) is the sole authority for open work: the
current phases and their items, what each waits for, and the positions
the project kept after outside review. The fifth roadmap expands the library and language, tests a Debian
source bootstrap and makes self-hosting conditional on a measured trial.
It then covers resource costs, deterministic replay, developer tools and
adoption. Compiler and library optimization, cryptographic optimization,
validation and hardening, and recurring documentation reviews continue
alongside the serial phases.

**Next roadmap item: R37.366 — Independent positive emission and recorded commands (planned).**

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
| `examples.md` | complete programs, each printing what it computes; the automated tests run every one, the firmware example in an emulator. |
| `prototype-*.md` | the five design stress tests; see [The prototypes](#the-prototypes). |
| `compiler/ada/` | [the Ada 2022 bootstrap compiler](compiler/ada/README.md): `refine`, its frontend, verified IR, native backends and test harness. |
| `compiler/tests/` | [the fixtures](compiler/tests/README.md), in a format that outlives the implementation checking them. |
| `core/`, `strings/`, `numeric/`, `hosted/`, `platform/` | the standard library. |
| `docs/` | guides derived from the specification and the compiler, which decide nothing, among them [installing](docs/install.md), [the documents' arrangement](docs/documents.md), [diagnostics](docs/diagnostics.md), [formatting](docs/format.md), [the language server](docs/server.md), [starting a project](docs/starting.md), [writing a command for refine](docs/commands.md), [the IR](docs/ir.md), [target contracts](docs/targets.md), [environments](docs/environments.md), and non-normative [design notes](docs/notes/printf-alternative.md); the decision records under `docs/decisions/`, which `spec.md` cites; and contributor procedures such as [the validation workflow](docs/process.md). |
| `examples/` | the programs derived from prototypes 2, 3, 4 and 5: [`config_parser/`](examples/config_parser/), [`derived_containers/`](examples/derived_containers/), [`derived_hosted/`](examples/derived_hosted/) and [`derived_server/`](examples/derived_server/). |
| [`bindings/`](bindings/README.md) | `refine bindings`' policy, its tests and its documentation. The C binding generator asks an external Clang for a header's AST (abstract syntax tree), so the compiler never parses C. |
| [`highlight/`](highlight/README.md) | highlighting and editor packages, from VS Code and JetBrains IDEs through Vim, Emacs and Notepad++. |
| [`skills/landin/SKILL.md`](skills/landin/SKILL.md) | a concise, pitfall-first skill for people and AI coding agents writing Landin programs. |
| `environments/` | `pins.sh`, the one place a toolchain version or checksum is written, and the environments that produce evidence. |
| `scripts/`, `check.py`, `flake.nix` | build, test and check commands, and `nix develop`. |

### The prototypes

The five `prototype-*.md` files are not tutorials and not example programs.
Each was written before the compiler could do what it asks, to make the
specification fail. Each ends with its findings, and keeps the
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
