# The refine manual

`refine` is Landin's compiler and its project tool. One executable checks,
compiles, runs, tests, formats and documents Landin programs, keeps a
project's packages, and serves editors and debuggers. This manual covers
each of its commands: what it is for, how to use it, every option it takes,
and the files it reads and writes. It ends with reference sections:
[options for compiling](#options-for-compiling),
[environment variables](#environment), [files](#files) and
[exit statuses](#exit-status).

`refine help reference` prints the interface of every built-in command,
exactly as the `refine` you have installed takes it, and `refine COMMAND
--help` prints one command's part. This manual says the same things with
the reasons and the examples. Other pages go deeper on one subject; this
one links to them where they start:

| page | for |
| --- | --- |
| [Starting a project](starting.md) | a walk from an empty directory to a package that builds, tests and needs two others |
| [Writing a command for refine](commands.md) | the full contract of a contributed `refine-NAME`, and the reference text of `landin.package`, `landin.lock` and `vendor/` |
| [What each diagnostic means](diagnostics.md) | every diagnostic code, the text `refine explain` prints |
| [How `refine fmt` lays out a source](format.md) | each rule of the one layout |
| [What the language server answers](server.md) | `refine lsp`, request by request |
| [Target contracts](targets.md) | the targets at a glance, link modes, levels, debugging and boards |
| [Cortex-M](target-cortex-m.md), [RV32](target-rv32.md), [Xtensa](target-xtensa.md) and [WebAssembly](target-wasm.md) | each family's first program, how to run it and its contracts |
| [What refine does today](capabilities.md) | the inventory of everything `refine` supports |

## Commands at a glance

| command | what it does |
| --- | --- |
| [`refine check`](#refine-check) | check a whole program and write nothing |
| [`refine compile`](#refine-compile) | compile a whole program to an executable, assembly or IR, its intermediate representation |
| [`refine run`](#refine-run) | compile a program to a temporary executable, run it and remove it |
| [`refine fix`](#refine-fix) | apply the exact fixes a check reports |
| [`refine fmt`](#refine-fmt) | rewrite sources in the one Landin layout |
| [`refine test`](#test-a-module) | compile a module with its `*_test.ldn` files and run its tests |
| [`refine init`](#start-a-package) | start a package |
| [`refine build`](#build-a-project) | build a project's programs as its `landin.package` says |
| [`refine add`](#use-another-package) | add a needed package and update the lock |
| [`refine fetch`](#fetch-remote-packages) | fetch, lock and vendor the remote packages a project needs |
| [`refine tree`](#see-what-a-project-needs) | show the packages a project needs |
| [`refine doc`](#document-a-project) | write a project's documentation as HTML |
| [`refine explain`](#refine-explain) | explain a diagnostic code, a numbered paragraph or a decision |
| [`refine lsp`](#refine-lsp) | serve the Language Server Protocol to an editor |
| [`refine dap`](#refine-dap) | serve the Debug Adapter Protocol to an editor |
| [`refine site`](#refine-site) | turn a panic site or a caller's coordinates into a source line |
| [`refine svd`](#refine-svd) | generate a device's register modules from its SVD file |
| [`refine bindings`](#refine-bindings) | generate Landin bindings and C adapters for C headers |
| [`refine version`](#refine-version) | identify this compiler, its library and its shipped commands |
| [`refine targets`](#refine-targets) | list the targets and their CPU feature levels |
| [`refine completion`](#refine-completion) | print shell completion definitions |
| [`refine help`](#refine-help) | show a command's help or the whole reference |
| [`refine NAME`](#contributed-commands) | run a contributed `refine-NAME` found on `PATH` |

`dap`, `site`, `svd` and `bindings` are split commands: executables of
their own, `refine-dap` and so on, that are installed beside `refine` in
`libexec/landin` and that `refine` runs for you. They read their own
options, so an option for one of them goes after its name.

## Invoking refine

```text
refine COMMAND [options] [operands]
```

Every request names its command. A source given without one is
refused, and the refusal shows the request written properly:

```text
$ refine messy.ldn
error[L0002]: unknown command: messy.ldn; name the command first: refine check messy.ldn
```

### How options are written

- An option's value follows a space or `=`: `--target linux-arm64` and
  `--target=linux-arm64` are the same.
- An option that takes one value may be given once. A repeatable option,
  such as `--root`, `-L`, `--warn` or `--filter`, keeps the order it was
  written in.
- The shared options below work before or after a built-in command. Every
  other option follows the command; one written before it is refused,
  naming the command it belongs to. A shipped or contributed command, such
  as `refine dap`, takes every option after its name: `refine --help dap`
  is refused and names `refine dap --help` instead.
- `--` ends the options. Everything after it is an operand, so a source
  whose name begins with `-` can follow it. For `refine run`, what follows
  `--` is the program's own arguments instead.
- `@FILE` reads more words from a response file. The file's words are split
  at blanks and line ends; single and double quotes group words, a backslash
  escapes the next character except inside single quotes, a `#` that begins
  a word starts a comment to the end of the line, and nothing is expanded.
  A response file may name another, eight levels deep at most; all of them
  together may hold 1 MiB and expand to 8,192 words:

  ```sh
  printf -- '--warnings=all\nmain.ldn\n' > check.rsp
  refine check @check.rsp
  ```

### Shared options

Every built-in command takes these, except `refine lsp`, which takes only
`--help`. `-q` and `-v` together are refused. A contributed or shipped
command such as `refine dap` takes its options after its name and answers
them itself; `refine dap` takes only `-h` or `--help`.

| option | effect |
| --- | --- |
| `-h`, `--help` | print the command's help and exit |
| `-v`, `--verbose` | describe the request and name every source read, in the order read; give it twice, or write `-vv`, to also print each command `refine` runs, such as the assembler and linker |
| `-q`, `--quiet` | print no progress; warnings and errors are still printed |
| `--color auto\|always\|never` | colour in human diagnostics; `auto`, the default, colours only when standard error is a terminal, `NO_COLOR` is unset and `TERM` is not `dumb` |
| `--diagnostics human\|short\|json` | the form of the diagnostics written to standard error; see [Diagnostics](#diagnostics) |

`refine --version` is the same as `refine version`. `refine --identify`
is an older spelling kept for compatibility; it points to `refine version`
and `refine targets`.

## A first program

A single file is a whole program when it imports nothing but the library:

```landin
import core/io
import hosted/blocking

public main: () -> (code: i32) =
    host := blocking.new()
    n := 2
    io.write_format(host, io.out(host), "{}\n", [any(addr n)]) else none
    code = 0
end main
```

Save it as `main.ldn` and:

```sh
refine check main.ldn          # say what is wrong, write nothing
refine run main.ldn            # compile, run, clean up
refine compile main.ldn -o two # keep an executable
./two
```

Linking a hosted executable, and so `refine run`, uses the system's C
compiler driver as the linker: GCC on Linux, Xcode's command-line tools on
macOS and the base system's `cc` on FreeBSD. The installing guide's
[linker section](install.md#the-linker-on-linux-and-macos) says which
names it looks for. `refine check` needs none of it.

Once a program has more than one module, or needs another package, make it
a project: see [Projects and packages](#projects-and-packages).

## Checking, compiling and running

`check`, `compile`, `run` and `fix` read the same kind of input: one whole
program, given as source files or as an entry module's directory, and they
share most options. The [option reference](#options-for-compiling) lists
those options once, with the commands that take each.

### Which sources form the program

The operands of these commands are the program's entry module: one or more
`.ldn` files, which together form that module. Every module they import is
found under an import root:

- The library's modules, `core/...`, `hosted/...`, `platform/...`,
  `numeric/...` and `strings/...`, are found in the library installed with
  `refine`, `lib/landin` beside its `bin/`. `--library=DIR` names another.
- `--root=DIR` adds a directory under which an import path is a directory:
  `import geo/shapes` reads `DIR/geo/shapes/`. Roots are searched in the
  order given.
- `--root=OWNER/NAME=DIR` maps a package to its directory, so `import
  OWNER/NAME/inner` reads `DIR/inner/`. A root written so serves that
  package's imports and nothing else. This is how `refine build` hands a
  project's packages to the compiler.

With a `--root`, the operand may be the entry module's directory rather
than its files:

```sh
refine check --root=me/hello=. --root=me/util=../util cmd/hello
```

A module is a directory, and all the `.ldn` files directly in it are one
module. A file named `*_test.ldn` belongs to the module's tests and only
[`refine test`](#test-a-module) reads it.

### refine check

```text
refine check [options] source.ldn ...
```

Checks the program as a compilation would, through the front end, lowering
and IR verification, and writes nothing. It prints nothing when the program
is accepted without a warning, and exits 0. A rejected program exits 1,
with every diagnostic on standard error.

A check reads the body of every routine the program can reach and of every
routine of its entry module. A library module checked on its own, a
directory with no `main`, has every routine body checked.

Had the first program declared `mut n := 2`, the check would accept it with
a warning:

```text
$ refine check main.ldn
warning[L0326]: `n` is declared `mut` and nothing writes it
  --> main.ldn:6:5
  |
6 |     mut n := 2
  |     ^^^
  = note: D251: the language permits this declaration; without `mut` it means the same
  = help: declare `n` without `mut`
```

A warning does not change the status unless it is denied; see
[Warnings](#warnings). `check` takes the options that decide which program
is compiled, `--target`, `--level`, `--link`, `--firmware-entry` and
`--option` among them, so a check for a target is the check that target's
build would make. `--build-report=PATH` writes the build report without
building; its `sources` list is every file the program was compiled from.

### refine compile

```text
refine compile [options] source.ldn ...
refine compile [options] program.s -o program
```

Compiles and links an executable, by default `a.out` in the working
directory; `-o PATH` (`--output`) names it. The assembly is the link's
input and is removed afterwards; `--keep-asm` keeps it beside the
executable as `OUT.s`.

```sh
refine compile main.ldn -o prog
refine compile --emit=asm main.ldn -o prog.s
refine compile prog.s -o prog
refine compile --target=linux-arm64 main.ldn -o prog-arm64
refine compile --debug=full main.ldn -o prog
```

`--emit` chooses what is written:

| `--emit` | writes | default output |
| --- | --- | --- |
| `exe` (default) | a linked executable or firmware image | `a.out` |
| `asm` | the assembly the backend emits | `a.s` |
| `ir` | the IR the backend receives | `a.ir` |
| `ir-annotated` | the same IR, headed by the target and settings, with each routine's module and each generic instance's template, for comparing two builds | `a.ir` |
| `linker-script` | a firmware target's derived linker script alone | `a.ld` |

A `.s` operand on a hosted target is linked as a compiled program is, with
the same `--target`, `--level` and `--link`.

Options only `compile` takes:

| option | effect |
| --- | --- |
| `--emit KIND` | the artifact, as above |
| `-o`, `--output PATH` | where to write it; an existing directory there is refused before anything is compiled |
| `--keep-asm` | keep an executable's assembly as `OUT.s` |
| `--dry-run` | check and plan, then print each file it would write and each command it would run; write and run nothing |
| `--depfile PATH` | after a successful build, write Make-format dependencies of the artifact: every source read and every directory searched for a module |

`--dry-run` shows how an executable is linked:

```text
$ refine compile --dry-run main.ldn -o prog
write "prog.s"
write "prog"
run ["x86_64-pc-linux-gnu-gcc","-nostdlib","-static","-no-pie",...]
remove "prog.s"
```

A build replaces its outputs only once every one of them has been written
and checked. A failed or cancelled build leaves the previous outputs in
place, or names where it kept them.

A program that links a C library names it in source with
`linker.library("NAME")`; `-L DIR` says where to look, before the
directories the source names with `linker.directory`. On Linux this needs
`--link=libc`:

```sh
refine compile --link=libc -L vendor/lib program.ldn -o program
```

### refine run

```text
refine run [options] source.ldn ... [-- ARGUMENT ...]
```

Compiles the program into a new directory only you can enter, under
`TMPDIR` or `/tmp`, runs it, and removes the directory when it ends. What
compiling printed comes first, then the program's own output.

```sh
refine run main.ldn
refine run main.ldn -- input.txt --verbose
```

- Arguments after `--` are the program's, exactly as written, so
  `--verbose` above reaches the program and not `refine`.
- The program runs in the working directory on this terminal, and `refine
  run` exits with its status, or with 128 plus the number of the signal
  that ended it.
- Ctrl-C and Ctrl-\ reach the program through the terminal, and `refine`
  stays to clean up. A supervisor that signals `refine` alone, rather than
  its process group, should send SIGTERM or SIGHUP, which `refine`
  forwards; SIGINT and SIGQUIT sent to `refine` alone are ignored.
- `run` builds for this compiler's own host only. Build for another target
  with `refine compile --target=NAME`.

`run` takes `compile`'s options except those that say what is written:
`--emit`, `-o`, `--keep-asm`, `--dry-run` and `--depfile`.

### refine fix

```text
refine fix [options] source.ldn ...
```

Checks the program as `check` does and applies every exact fix its report
carries, then checks again until no exact fix is left. Each fix applied is
listed on standard output; the diagnostics left are reported as usual.

```text
$ refine fix main.ldn
main.ldn:6:5: L0326: declare `n` without `mut`
```

After it, line 6 reads `n := 2`.

An exact fix is one with only one possible meaning: an unread `mut`, a
closing `end` that names the wrong routine, the rewrite of a form the
language removed. A likely fix, such as the nearest name to a misspelling,
is shown in the report and never applied.

| option | effect |
| --- | --- |
| `--check` | write nothing; exit 1 if a fix would be applied |
| `--code CODE` | apply only the exact fixes of diagnostics with this code; repeatable. The report is still the whole check's. A code that is unknown, retired or never carries a fix is refused |

`fix` also takes `check`'s options except the two reports,
`--build-report` and `--stage-report`. It writes each changed file in
place as `fmt` does.

### refine fmt

```text
refine fmt [options] source.ldn|DIR ...
```

Rewrites each named source, or every `.ldn` file under a named directory
except those in directories whose names begin with `.`, in Landin's one
layout. It changes space and line ends, never a token or a comment, and
there are no settings. [How `refine fmt` lays out a source](format.md)
shows every rule.

```sh
refine fmt main.ldn        # rewrite in place
refine fmt .               # every source below here
refine fmt --check .       # report, write nothing
refine fmt --stdout main.ldn
```

| option | effect |
| --- | --- |
| `--check` | write nothing; report each line not in the layout, show it as the layout writes it, and exit 1 if any |
| `--stdout` | print the one named source in the layout and leave its file alone |

```text
$ refine fmt --check messy.ldn
error[L0008]: this line is not in the layout
  --> messy.ldn:7:41
  |
7 |     io.write_format(host, io.out(host),   "{}\n", [any(addr n)]) else none
  |                                         ^^
  = note: the layout writes it `    io.write_format(host, io.out(host), "{}\n", [any(addr n)]) else none`, which differs from column 41
```

`fmt` reads only the files it is given, never standard input. An editor
formats an unsaved buffer through [`refine lsp`](#refine-lsp). A file that
does not parse is refused with the report a compilation would give, and is
left as it was.

## Projects and packages

A package is a directory with a `landin.package` file, its manifest. It
has a name of two lower-case segments, `owner/name`. Each directory that
holds its `.ldn` files is one of its modules, imported as the package's
name followed by the directory: `greeting/` of `me/hello` is
`me/hello/greeting`. A directory with a `landin.package` of its own is
another package, not a module of the one around it.

A project is the package in the directory you name, or the working
directory, together with every package its `needs` lines reach. `refine
build`, `test`, `doc` and `tree` read the project; `refine init`, `add`
and `fetch` write its files. [Starting a project](starting.md) walks
through all of them from an empty directory.

A project's layout, as `refine init me/hello` starts it and the other
commands add to it:

```text
hello/
  landin.package            the manifest: what the package is and needs
  greeting/
    greeting.ldn            the module me/hello/greeting
    greeting_test.ldn       its tests, read only by refine test
  cmd/hello/
    main.ldn                the program hello: its main
  landin.lock               written by refine fetch when a remote package is needed
  vendor/                   written by refine fetch --vendor
  .landin/                  builds, documentation and staging; never commit it
```

Commit `landin.package`, your sources, `landin.lock` when there is one
and, if you use it, `vendor/`. Do not commit `.landin/`: it holds builds,
documentation and the files `init`, `fetch` and `add` stage before moving
them into place. `refine init` writes no ignore file, so with Git add the
line yourself:

```sh
printf '.landin/\n' >> .gitignore
```

| to | run | section |
| --- | --- | --- |
| start a package | `refine init` | [Start a package](#start-a-package) |
| build its programs | `refine build` | [Build a project](#build-a-project) |
| run its tests | `refine test` | [Test a module](#test-a-module) |
| need another package | `refine add` | [Use another package](#use-another-package) |
| fetch, lock and vendor remote packages | `refine fetch` | [Fetch remote packages](#fetch-remote-packages) |
| see what it needs | `refine tree` | [See what a project needs](#see-what-a-project-needs) |
| write its documentation | `refine doc` | [Document a project](#document-a-project) |

[What the editor checks](#what-the-editor-checks) says where an editor's
report differs from these commands', and
[The project files](#the-project-files) is the reference for
`landin.package`, `landin.lock` and `vendor/`.
[Exit status](#exit-status) and [Environment](#environment) list what
each command's status means and the variables `refine` reads.

### Start a package

```text
refine init [--kind=program|library] OWNER/NAME [DIR]
```

`refine init` starts a package named OWNER/NAME in DIR, or in the working
directory. DIR is made when its parent exists.

```text
$ mkdir hello && cd hello && refine init me/hello
started program package me/hello in the working directory:
  landin.package
  greeting/greeting.ldn
  greeting/greeting_test.ldn
  cmd/hello/main.ldn
refine build makes .landin/build/default/hello and refine test runs greeting's test
```

| option | effect |
| --- | --- |
| `--kind program` | the default: a module with a test, and a program NAME whose entry module is `cmd/NAME` |
| `--kind library` | a module with a test and no program |

Each segment of the name is a lower-case letter followed by lower-case
letters, digits or `_`, and is not a reserved word. The first segment may
not be `core`, `hosted`, `platform`, `strings` or `numeric`, the library's
roots, nor `landin`, which is reserved for the toolchain's modules. For a
program package, the second segment is also the program's name, at most
64 bytes.

`init` never overwrites. If any file it would write, a directory it would
put one in, or the package's `.landin/`, is taken by a file or a link, it
names them all, writes nothing and exits 2. The files are written into
`.landin/init/` first and moved into place with hard links, so a
filesystem without hard links, such as FAT, is refused. A failure takes
back the files it made and, while they are empty, the directories, and
nothing else.

What it writes is a complete package: the manifest, the module
`greeting/greeting.ldn`, its test `greeting/greeting_test.ldn` and, for a
program, `cmd/NAME/main.ldn`. [What init wrote](starting.md#what-init-wrote)
shows each file. The test is described under
[Writing tests](#writing-tests).

### Build a project

```text
refine build [options] [DIR]
```

`refine build` reads the project in DIR, or the working directory, and
builds it. A program package's programs are compiled and linked; a library
package's modules are checked.

```text
$ refine build
built hello: .landin/build/default/hello
$ .landin/build/default/hello
hello from me/hello
```

Each program goes to `DIR/.landin/build/PROFILE/NAME`, PROFILE being
`default` without `--profile`; a Windows target adds `.exe`. A library's
modules are reported as `checked OWNER/NAME/MODULE`, the module in the
package's own directory as `checked OWNER/NAME`. A program that failed to
compile is not printed.

`refine run` reads no manifest: it compiles the files or directory it is
given, as under
[Checking, compiling and running](#checking-compiling-and-running).
To run a project's program, build it and run it by its path, as above.

| option | effect |
| --- | --- |
| `--profile NAME` | apply the manifest's profile NAME, and build into `.landin/build/NAME/` |

```sh
refine build --profile=arm64          # .landin/build/arm64/hello
refine build --option=loud=true       # replaces the manifest's value
refine build --root=me/util=../util-fork
```

Every package of the project is given to the compiler as
`--root=OWNER/NAME=DIR`. A `--root` on the command line is searched before
those, so a local checkout can stand in for a package the manifest needs.

Settings come from the package's `option` lines, then the profile, then
the command line, each replacing the one before;
[The manifest](#the-manifest) describes options and profiles. `build`
takes the compiling options listed under
[Options for compiling](#options-for-compiling), except the report
options and `-o`.

`build` reads remote packages from `landin.lock` and never fetches; see
[Fetch remote packages](#fetch-remote-packages).

### Test a module

```text
refine test [options] [MODULE ...]
```

`refine test` compiles a module together with its `*_test.ldn` files into
one program, runs it, and reports each test. MODULE is a module's
directory, one of its files, or a library module's import path such as
`core/fault`. In a project's directory, `refine test` with no MODULE tests
every module of the package that has a test file.

| option | effect |
| --- | --- |
| `--filter TEXT` | run only the tests whose names contain TEXT; repeatable, a test matching any one runs |
| `--list` | print the name of each test that would run; run nothing |
| `--runner COMMAND` | run a test program built for another target as `COMMAND IMAGE` |
| `--profile NAME` | apply the manifest's profile NAME, its `runner` included |
| `-v` | also show what a passing test wrote |

`refine test` also takes `run`'s options except `--firmware-entry`, which
it supplies itself, and the options that write reports or maps. In a
project's directory it reads the manifest as `refine build` does: each
import is held to the `needs` lines, the package's `option` lines apply,
and `--profile` takes a profile's settings.

A profile that sets `entry` is for building a firmware program: `test`
refuses it, since it supplies its own entry. Give `test` a profile without
`entry`, or `--target` alone.

The test program is built in a new directory only you can enter, under
[`TMPDIR`](#environment) or `/tmp`, and removed afterwards. `refine test`
writes nothing else. Its exit statuses are listed under
[Exit status](#exit-status).

#### Writing tests

A module's tests live beside its sources, in files whose names end in
`_test.ldn`. `refine test` joins these files to the module it tests; no
other command joins them to a module, so a test can use the module's
private declarations and nothing it needs reaches a program.

A test is a routine named `test_NAME`, declared at the top level of a test
file and not generic, that takes one `inout` case of `core/test` and
returns nothing. Here is a module, `geometry/geometry.ldn`:

```landin
--- A rectangle's sides, in whole units.
public rect: type = struct
    width: u64
    height: u64
end rect

--- The area of `r`.
public area: (r: rect) -> (result: u64) =
    result = r.width * r.height
end area

--- The length of `r`'s border.
public perimeter: (r: rect) -> (result: u64) =
    result = 2 * (r.width + r.height)
end perimeter
```

Its tests, `geometry/geometry_test.ldn`:

```landin
import core/test

test_area: (inout each: test.case) -> none =
    test.equal_u64(each, area(rect(width: 3, height: 4)), 12)
end test_area

test_perimeter: (inout each: test.case) -> none =
    p := perimeter(rect(width: 3, height: 4))
    test.equal_u64(each, p, 14)
    test.check(each, p % 2 == 0, "a perimeter of whole sides is even")
end test_perimeter
```

A failed check is reported at the line that made it, and the test goes on,
so one run shows every check that did not hold. `core/test` gives these
checks:

| call | fails the test unless |
| --- | --- |
| `test.check(each, holds, message)` | `holds` is true; the report is `message` |
| `test.equal_u64(each, got, wanted)` | the two `u64` are equal; the report says both |
| `test.equal_i64(each, got, wanted)` | the two `i64` are equal |
| `test.equal_bytes(each, got, wanted)` | the two `[]u8` hold the same bytes; the report quotes both |
| `test.failure(each, message)` | always fails, with `message` |

`test.failed(each)` says whether a check of this test has failed already,
so a test can stop before a step that needs the earlier ones. A test may
also declare errors; one it returns counts as a failure.

#### Running tests

```text
$ refine test geometry
me/hello/geometry: test_area: ok
me/hello/geometry: test_perimeter: ok
me/hello/geometry: 2 passed
```

Had `test_perimeter` expected 15, the run would report the check at its
line and exit 1:

```text
$ refine test geometry
me/hello/geometry: test_area: ok
me/hello/geometry: test_perimeter: FAILED
    geometry/geometry_test.ldn:9:5: expected 15, got 14
me/hello/geometry: 1 passed, 1 failed
```

Each test is reported once:

| verdict | meaning |
| --- | --- |
| `ok` | every check held |
| `FAILED` | a check failed, or the test returned an error; each failed check follows, at its file, line and column |
| `STOPPED` | the program stopped in this test, at a trap or a signal; what the program wrote follows |
| `not run` | an earlier test stopped the program |

Two more tests added to the file show the last two. `test_corner` indexes
past the end of an array, which traps, so `test_square` after it never
runs:

```landin
test_corner: (inout each: test.case) -> none =
    sides: [2]u64 = [3, 4]
    mut at: usize = 1
    at += 1
    test.equal_u64(each, sides[at], 4)
end test_corner

test_square: (inout each: test.case) -> none =
    test.equal_u64(each, area(rect(width: 2, height: 2)), 4)
end test_square
```

```text
$ refine test geometry
me/hello/geometry: test_area: ok
me/hello/geometry: test_perimeter: ok
me/hello/geometry: test_corner: STOPPED
    the program stopped in this test: a signal ended it
    | me/hello/geometry/geometry_test.ldn:17:26: trap: out_of_range
me/hello/geometry: test_square: not run
me/hello/geometry: 2 passed, 1 stopped, 1 not run
```

Tests run, and are listed, in the order they are written.

```text
$ refine test --list
me/hello/geometry: test_area
me/hello/geometry: test_perimeter
me/hello/geometry: test_corner
me/hello/geometry: test_square
me/hello/greeting: test_line
$ refine test --filter=area geometry
me/hello/geometry: test_area: ok
me/hello/geometry: 1 passed
```

#### Tests for another target

For a target this host cannot run, `refine test --target=NAME` builds the
test program, says how many tests it built, and exits 0 without running
them:

```text
$ refine test --target=linux-arm64 geometry
me/hello/geometry: built 4 tests for linux-arm64, not run: this compiler runs programs for linux-x86-64; --runner=COMMAND runs the image as COMMAND IMAGE
```

`--runner=COMMAND` runs it. COMMAND is split at spaces and the image is
added as its last argument, so an emulator, a board tool or a script of
your own can be the runner:

```sh
refine test --target=linux-arm64 --runner=qemu-aarch64 geometry
refine test --profile=arm64       # the profile's runner qemu-aarch64
```

A hosted test program run so reports each test as a native run does.

A firmware test program has nowhere to write. It reports no test by name,
and its first failed check stops it at that check, as `panic.require` does.
The runner's exit status is the verdict on the whole run: 0 means every
check held, and anything else fails the run with status 1 and shows what
the runner wrote. Turning a stopped image into a nonzero status is the
runner's job: an emulator script, for example, that exits 1 when the image
traps.

### Use another package

```text
refine add [--project=DIR] ../DIR
refine add [--project=DIR] HOST/OWNER/NAME [VERSION]
```

`refine add` adds a `needs` line to the manifest and then fetches as
[`refine fetch`](#fetch-remote-packages) does, so the lock, and a
`vendor/` that `refine fetch` wrote, hold the new package.

```text
$ refine add ../util
added needs ../util to landin.package
the project needs no remote package
$ refine add example.com/demo/words v1.2.0
added needs example.com/demo/words v1.2.0 to landin.package
locked example.com/demo/words v1.2.0
```

| option | effect |
| --- | --- |
| `--project DIR` | change the package in DIR rather than the working directory's |

- A local package is named by its directory, beginning `./` or `../`,
  relative to the package being changed.
- A remote package is named `HOST/OWNER/NAME`. Without VERSION it is
  needed at its newest release tag, not a pre-release. One already needed
  takes the version given, or that newest release; a line that already
  asks for it is left as it is.
- Every other byte of the manifest is kept, comments, layout and line
  endings included. The new line goes after the last `needs` line, spaced
  like it, or, when there is none, after the last statement before the
  first profile. The new text is staged in `.landin/` and renamed over the
  file, so nothing is written through a link, and a manifest that is a
  link is refused.
- When the fetch fails, the earlier text is renamed back, so the manifest
  is as it was, and the lock and a `vendor/` that `refine fetch` wrote are
  unchanged.
- If you edited the manifest while the fetch ran, or the staged earlier
  text in `.landin/landin.package.old` changed, `refine add` leaves both
  files as it finds them and says so; that file then holds the earlier
  text unless it was changed too. While the file is there, every `refine
  add` is refused, status 2, until you remove it.

A module may import its own package, the library and the packages its
own package `needs`. An import that no root answers, the project's
packages', a `--root`'s or the library's, finds no module: L0006, module
not found. For a package you meant to use, add a `needs` line for it. An
import of another package of the project that the importing package
does not need is a phantom import, refused with L0704: add a `needs`
line for it to the importing package's manifest.

To change a version, run `refine add` again with the version you want: it
changes the existing `needs` line and says so. The lock keeps a version
it already holds while that version still serves every `needs` line. So
asking for a lower release of the same major leaves the higher one
locked, and `refine tree` shows it as `(locked VERSION)`. A commit stays
as written. For a package an `instead` line replaces with another
location, that location's version is the one compared; one a local
checkout replaces is not locked. To lock the newest release, not a
pre-release, of each major version needed, run `refine fetch --update`; a
pre-release asked for stays when no release of its major is higher.

Dropping a package needs no command of its own: there is no `refine
remove`, so delete the `needs` line and run `refine fetch`.

### Fetch remote packages

```text
refine fetch [options] [DIR]
```

`refine fetch` fetches the remote packages the project in DIR, or the
working directory, needs, and those packages' own needs in turn, and
records each in `landin.lock`. Each `needs HOST/OWNER/NAME VERSION` is
fetched with Git from `https://HOST/OWNER/NAME` into your cache, which
[Environment](#environment) locates. `refine build`, `test`, `doc` and
`tree` read remote packages only as the lock names them, and never reach
the network.

| option | effect |
| --- | --- |
| `--vendor` | also keep each locked tree in the project's `vendor/`, so the project builds offline |
| `--update` | lock the newest release, not a pre-release, of each major version needed |
| `--check` | write nothing and reach no network; exit 1 if the lock or a tree is not what a fetch would leave |

`--check` and `--update` are not given together.

```sh
refine fetch
refine fetch --vendor
refine fetch --check      # in CI: is the lock up to date?
```

#### Which version is locked

The lock takes the highest of the release tags of one major version that
the project's packages need, and keeps a version it already holds while
that version still serves every need. Two major versions of one package,
a tag and a commit, two commits, or two locations of one `owner/name` are
refused with L0703, because a program holds one version of each package.
An [`instead` line](#the-manifest) in the project's own manifest settles
such a conflict.

#### A fresh clone

A build reads each remote package from the project's
`vendor/` when the project has one that `refine fetch --vendor` wrote, and
from your cache otherwise, and checks each tree against the lock. So
after a clone, a project with such a `vendor/` builds offline, with no
cache. Without one, it builds when your cache already holds the locked
trees, and otherwise each missing one is refused with L0707 until `refine
fetch` has fetched it, from the network or from where Git is pointed. The
local packages its `needs` paths name must be there as well.

#### In CI

`refine fetch --check` exits 1 when the lock is not what a
fetch would write from the manifests, when a locked tree is missing or
changed, or when `vendor/` holds what the lock does not. With `--vendor`
it also requires `vendor/locked`.

#### A mirror or a repository on disk

A HOST is a lower-case DNS name
with a `.` in it. To fetch its packages from somewhere else, such as a
mirror or repositories on your disk, use Git's own `url.BASE.insteadOf`
setting. This setting makes every `example.com` location a directory under
`/srv/git`:

```sh
git config --global url."file:///srv/git/".insteadOf https://example.com/
```

The `instead` line of a manifest is different: it stands a local checkout
or another location in for one package, and it changes what the lock
records.

The fetched package's `landin.package` must declare the name
`OWNER/NAME`. Git runs with a fixed environment that keeps your Git
configuration, credentials and proxies; it never prompts and runs no hook.
[Environment](#environment) lists the variables it keeps.

A refusal says what to run. A missing, changed or out-of-date tree is
L0707, a lock out of form L0706, and a fetch that failed L0708, with
Git's own words when Git failed.

### See what a project needs

```text
refine tree [DIR]
```

`refine tree` prints the project's package, and under each package the
packages its `needs` lines reach, each with its `needs` line's location
or path and version. It reads the project as `refine build` does, from
the lock and offline.

```text
$ refine tree
me/hello  .
|-- me/util  ../util
|-- demo/greet  example.com/demo/greet v1.0.0
|   `-- demo/words  example.com/demo/words v1.1.0
`-- demo/words  example.com/demo/words v1.0.0 (locked v1.1.0) (shown above)
```

| note | meaning |
| --- | --- |
| `(locked VERSION)` | the lock holds a higher version of the same major than this line asks for |
| `(instead ...)` | an `instead` line of the project's manifest stands in for this package |
| `(shown above)` | the package's own needs were printed already |
| `(cycle)` | the package needs one it was reached through |

### Document a project

```text
refine doc [options] [DIR]
```

`refine doc` checks every module of the project's package and of every
package it needs, local or fetched, as `refine build` checks a library's
modules, and writes their documentation as static HTML into
`DIR/.landin/doc/`. The pages hold no JavaScript, fetch nothing, follow
the reader's light or dark setting, and are the same bytes on every host.
Each run writes a fresh set of pages, so a module that was removed has no
page left. While it writes them it holds the project's `.landin/` as
`refine fetch` and `refine add` do, so it waits for one of them that is
writing there.

It reads the project as `refine build` does, from `landin.lock` and
offline, and never fetches: when a locked tree is missing from
`vendor/` and the cache, run `refine fetch` first.

#### Options for refine doc

`refine doc` accepts `refine build`'s options, among them `--target`,
`--option=NAME=VALUE`, `--profile` and the warning options. A `fixed if`
declaration, chosen at compile time and often by a build option, is
documented as the options choose it: the root package's
`option` lines, the settings of the `--profile` profile and the command
line, as in `refine build`. A needed package's modules take every option
but `--option` that the check accepts, so, with `--option` naming the
root package's build options, they are documented with their own option
defaults. Options that only a build uses, such as `--debug`, are accepted
and change no page.

For a firmware target, give `refine doc` a profile without `entry`, or
`--target` alone: a module that is not the entry's fails with L0502.

#### The pages

Documentation comes from doc comments: lines beginning `---` directly above
a `public` declaration. A declaration that is not `public` is not shown.
Here is the start of `geometry/geometry.ldn` from
[Writing tests](#writing-tests), with a reference added to `area`'s
comment; `perimeter` stays below it, or the reference fails:

```landin
--- A rectangle's sides, in whole units.
public rect: type = struct
    width: u64
    height: u64
end rect

--- The area of `r`.
---
--- See also [`perimeter`].
public area: (r: rect) -> (result: u64) =
    result = r.width * r.height
end area
```

```text
$ refine doc
documented 1 package and 3 modules in 5 pages: .landin/doc/index.html
```

The counts include every package the project needs, as in `documented 4
packages and 5 modules in 10 pages`. `index.html` lists the packages.
Each package has a page at its name, `OWNER/NAME/index.html`, and each
module a page at its import path. The one stylesheet is `style.css`:

```text
.landin/doc/
  index.html                       the packages
  style.css
  me/hello/index.html              the package me/hello
  me/hello/geometry/index.html     the module me/hello/geometry
  me/hello/greeting/index.html
  me/hello/cmd/hello/index.html
```

A package's page gives its kind, its licence, where it was fetched from
when it is a remote package, the packages it needs, each a link, and its
modules; the module in the package's own
directory is documented on that page. A module's page lists each `public`
routine, type, concept, atom or binding, in the order of the file names
and then of the source. It opens with an index of those names, each with
the first paragraph of its doc comment, and then a section for each
declaration: the declaration as written, its doc comment, and its file
and line. A routine is shown as its header without its body, a binding as
its first line, and a type or concept whole. This is the
section `area` above gets, the reference to `perimeter` a link to that
routine's section:

```html
<section id="item-area">
<h2><code>area</code><span class="kind">routine</span></h2>
<pre><code>area: (r: rect) -&gt; (result: u64)</code></pre>
<p>The area of <code>r</code>.</p>
<p>See also <a href="#item-perimeter"><code>perimeter</code></a>.</p>
<p class="where">geometry/geometry.ldn:10</p>
</section>
```

#### Doc comments

The text of a doc comment is read as a small part of Markdown:

| written | shown as |
| --- | --- |
| an empty `---` line | a paragraph break |
| lines beginning `- ` or `* ` | a list |
| lines between two ```` ``` ```` lines | a code block |
| text in backticks | code |

Anything else is plain text; HTML in a comment is shown as text.

#### Doc references

A doc reference, a name in backticks inside square brackets, becomes a
link to the section or page that documents what it names. There are
three forms:

| form | names |
| --- | --- |
| ``[`name`]`` | what the declaration's file means by `name`: a declaration of its module, or a module it imports |
| ``[`module.name`]`` | a public declaration of the module the file imports as `module` |
| ``[`owner/name/module`]`` | a module, by its import path |

```landin
import demo/greet/hi
import me/util/greeting as util

--- [`hi.twice`] and [`util.shout`], summed.
public extra: () -> (result: i32) =
    result = hi.twice() + util.shout(1)
end extra
```

A reference into the library, such as a declaration of `core/...` or
`hosted/...`, is checked and shown as code without a link, and so is a
reference to anything else that has no page. A name in backticks without
the brackets is code and is not checked.

A reference that names nothing, that names a declaration that is not
public, or that is in none of the three forms is error L0709 at the
reference. So is a reference to a declaration the page it links to does
not show: a module's page is made from its own package's check, with that
package's options and roots, so a `fixed if` branch the root package's
options choose in a needed package, or a file an extra `--root` answers an
import with, has no section to link to.

```text
error[L0709]: the doc reference [`whisper`] in loudness's doc comment names nothing: me/util/greeting declares no whisper, and its file imports nothing as whisper
  --> ../util/greeting/shout.ldn:1:9
```

Then nothing is written, and the pages of the previous run stay as they
were.

### What the editor checks

An editor's diagnostics come from [`refine lsp`](#refine-lsp), which reads
no `landin.package`. Given roots, it checks a saved file with the other
files of its directory, under the roots the editor gives it, its
workspace folders or root directory, and the library; without them, or
for a buffer with no file, it checks the file alone with the library;
[What the language server answers](server.md) says how it finds them. In
a project, `refine build`, `test` and `doc` read the manifests first. So
the two differ:

| | `refine build`, `test`, `doc` | the editor |
| --- | --- | --- |
| imports of the project's packages, `me/hello/greeting` | found through the manifests' packages | not found, L0006, unless a root holds them as `me/hello/greeting/` |
| a phantom import, L0704; an import across a package's boundary, or a program path inside another package, L0705 | refused | not reported |
| the trees the lock names, from `vendor/` or the cache | each one the project reaches verified | not read |
| the manifest's `option` lines, and a profile `--profile` names | applied | not applied; the editor's own settings choose the target and options |
| `*_test.ldn` files | joined to their module by `refine test` | not joined to their module |
| doc references, L0709 | checked by `refine doc` | not checked |

A file the editor shows clean can still fail `refine build`, and a
project's own imports can show L0006 in the editor while `refine build`
accepts them. `refine build` and `refine test` decide. [What the language
server answers](server.md) also lists the settings an editor can pass.

### The project files

This is the reference for the files the commands above read and write.

#### The manifest

`landin.package` is data, not code: one statement a line, each begun by
its keyword. A word beginning `--` begins a comment that runs to the end
of the line. This one describes a program that needs a library beside it
and one fetched with Git, and has a profile for another target:

```text
-- An application that needs a library in a sibling checkout.
package  me/hello
kind     program
licence  MIT OR Apache-2.0
program  hello  cmd/hello
needs    ../util
needs    example.com/demo/words  v1.2.0
option   loud false

profile  arm64
   target  linux-arm64
   runner  qemu-aarch64
end arm64
```

| statement | what it says |
| --- | --- |
| `package OWNER/NAME` | first and once: the package's name, which begins its modules' import paths |
| `kind program` or `kind library` | once: whether `refine build` links programs or only checks modules |
| `licence TERMS...` | at most once, kept as written |
| `program NAME MODULE` | in a program package: an executable's name and its entry module's directory, `.` for the package's own directory |
| `needs PATH` | a local package this one imports from, by a relative path beginning `./` or `../`, written with `/` on every host |
| `needs HOST/OWNER/NAME VERSION` | a remote package, fetched by [`refine fetch`](#fetch-remote-packages); VERSION is a release tag `vMAJOR.MINOR.PATCH`, with an optional `-PRERELEASE`, or a commit of 40 or 64 lower-case hexadecimal digits |
| `instead HOST/OWNER/NAME PATH` | in the project's own package only: a local checkout stands in for a remote package wherever it is needed |
| `instead HOST/OWNER/NAME HOST/OWNER/NAME VERSION` | the same, with another location, such as a fork |
| `option NAME VALUE` | a build option for every build: `true`, `false` or a decimal integer |
| `profile NAME` ... `end NAME` | settings that `--profile=NAME` applies |

#### Profiles

A profile is a named set of settings that `--profile=NAME` applies.
Inside a profile, each line is one setting:

| setting | same as |
| --- | --- |
| `target NAME` | `--target=NAME` |
| `level LEVEL` | `--level=LEVEL` |
| `option NAME VALUE` | `--option=NAME=VALUE` |
| `layout boot` or `layout ram` | `--firmware-layout` |
| `entry NAME` | `--firmware-entry=NAME` |
| `build-mode debug` or `build-mode release` | `--build-mode` |
| `debug none`, `debug full` or `debug lines` | `--debug` |
| `runner COMMAND WORDS...` | `refine test --runner="COMMAND WORDS..."` |

Settings are applied in order: the package's `option` lines, then the
profile's settings, then the command line, each replacing the one before.

#### Build options

An `option` names a build option that the program declares in its source
with `option NAME: TYPE = DEFAULT`; the manifest only sets its value:

```landin
--- Whether the greeting is shouted.
option loud: bool = false

fixed if loud then
    words: []u8 = "HELLO FROM ME/HELLO"
else
    words: []u8 = "hello from me/hello"
end if
```

A build option that no compiled module declares is refused as unknown. The
package's `option` lines, and those of the profile in use, reach every
module of the package that `refine test` and `refine doc` compile, so set
an option in the manifest only if each such module reaches its
declaration; otherwise pass it to `refine build` as `--option=NAME=VALUE`.
A needed package's modules are documented with their own option defaults.

#### The manifest's limits

A file is at most 64 KiB, a line 1,024 bytes, a word 255 bytes and a
statement 16 words; outside comments it is ASCII. A line out of form is
refused with L0702 at the word that is wrong. The reference form of the
manifest is in
[Writing a command for refine](commands.md#the-project-manifest).

#### The lock

```text
-- Written by refine fetch from the landin.package files: what each
-- remote package was locked at, and its tree's SHA-256.
-- Edit the landin.package files and run refine fetch, not this.
lock 1
fetched example.com/demo/words v1.2.0 69fa4ee0fef8155913b00462da0a4ca3fa65c99e sha256:a3d589c4647a9741ee4abae84ec065be4ab3d69fdc7585ab8bf8cf3f62de00f9
```

Each `fetched` line holds a location, the version chosen, the commit it
named when fetched, and the SHA-256 of the package's tree. The lines are
in byte order, so the same records always write the same bytes. A lock
holds at most 256 records and 128 KiB. Edit the manifests and run
`refine fetch`; never edit the lock.

`refine fetch` writes no lock for a project that has never needed a
remote package. Once written, a lock stays: after the last remote
package is dropped, `refine fetch` leaves it with no `fetched` line.

A fetched tree holds only files and directories: one with a link, a
submodule or anything else, a name Windows or macOS cannot hold apart, or
more than 10,000 files or 64 MiB is refused, so every locked tree checks
out on every host.

Every build checks each tree against its SHA-256 before reading it. A
missing, changed or out-of-date tree is L0707, a lock out of form L0706,
and a fetch that failed L0708.

#### vendor/

`refine fetch --vendor` writes each locked tree to
`vendor/HOST/OWNER/NAME/` and a file `vendor/locked` that says `refine
fetch` wrote the directory and holds a copy of the lock:

```text
vendor/
  locked
  example.com/
    demo/
      words/
        landin.package
        text/...
```

A build reads `vendor/` when it holds `vendor/locked`, and your cache
otherwise. Later fetches, and `refine add`, keep that `vendor/` up to
date. A `vendor/` without `vendor/locked` is your own directory: no build
reads it, no fetch changes it, and `--vendor` refuses to write over it.

A fetch writes the new lock and `vendor/` in `.landin/` first and renames
them into place; one that fails leaves both as they were.

## Diagnostics

Every command writes its diagnostics to standard error, and only what the
command itself prints goes to standard output. Each diagnostic has a code,
such as `L0326`, that [`refine explain`](#refine-explain) explains.

`--diagnostics` chooses the form:

```text
$ refine check --diagnostics=short main.ldn
main.ldn:6:5: warning[L0326]: `n` is declared `mut` and nothing writes it
$ refine check --diagnostics=json nosuch.ldn
{"schema":1,"kind":"diagnostic","code":"L0003","severity":"error","message":"source not found: nosuch.ldn; ...","line":1,"byte_column":1,"labels":[...],"notes":[],"fixes":[]}
```

`human`, the default, shows the source line with a caret, notes and the
suggested fix. `short` is one line a diagnostic. `json` is one JSON object
a line, with a `schema` version, labels, notes and fixes; lines and byte
columns count from 1. Read it from standard error, as `2>report.jsonl`
does. [What each diagnostic
means](diagnostics.md#migrating-diagnostic-consumers) describes the
schema's versions.

### Warnings

A warning is about source the language allows. It does not change the exit
status or the code generated, unless it is denied. The options apply in
order: `--warnings` sets the base, then each `--warn`, `--allow` and
`--deny` in the order written, the last that matches a code winning.

| option | effect |
| --- | --- |
| `--warnings default\|all\|none` | the base selection |
| `--warn CODE\|all` | enable a warning; repeatable |
| `--allow CODE\|all` | suppress a warning; repeatable |
| `--deny CODE\|all` | enable a warning and make it an error; repeatable |

```sh
refine check --deny=all --allow=L0326 main.ldn
```

A denied warning fails the command with status 1 before anything is
written. Only codes that exist today are accepted.

### refine explain

```text
refine explain [--full] [CODE|[NNNN]|DNNN ...]
```

Prints what a diagnostic code means and what to change, from text the
compiler carries. With no operand it lists every code.

```text
$ refine explain L0326
L0326  warning  D251: a local declared `mut` that nothing writes

A warning about legal source: a local binding is declared `mut` and nothing
writes it, ...
```

It also answers the citations diagnostics carry. A numbered paragraph of
the tour or the specification, `[1760]`, or a decision, `D275`, is named
with its title, its document and its page on the site:

```text
$ refine explain '[1760]'
[1760]  Identifiers are lower case, and no identifier is a keyword
  spec.md
  https://www.701.dev/spec.html#1760
```

| option | effect |
| --- | --- |
| `--full` | add a paragraph's text or a decision's chosen rule |
| `--library DIR` | read `citations.txt` from the library in DIR |

Citations are read from `citations.txt`, installed with the library.
Quote `[NNNN]` in a shell, which may otherwise read the brackets as a
pattern. A code with a prefix other than `L` is passed to the contributed
command that claims that prefix; see
[Contributed commands](#contributed-commands).

## Targets, levels and firmware

`refine` builds for the host it runs on unless `--target` names another
target. `refine targets` lists them:

```text
$ refine targets
linux-x86-64: x86-64-v1, x86-64-v2, x86-64-v3, x86-64-v4, x86-64-v3-crypto; debug: full
linux-arm64: armv8-a, armv8.1-a, armv8-a+crypto, armv8-a+crypto+sha3; debug: full
darwin-arm64: armv8-a, armv8.1-a; debug: full
freebsd-x86-64: x86-64-v1, x86-64-v2, x86-64-v3, x86-64-v4, x86-64-v3-crypto; debug: full
freebsd-arm64: armv8-a, armv8.1-a; debug: full
linux-rv64: rv64gc, rv64gc_zba, rv64gc_xtheadba, rv64gc_zba_xtheadba, rv64gc_zkn, rv64gcv_zvkn; debug: full
cortex-m0: armv6-m, armv7-m, armv7e-m, armv8-m.main; debug: lines
  cores by level: armv6-m: cortex-m0, cortex-m0plus; armv7-m: cortex-m3; armv7e-m: cortex-m4, cortex-m7; armv8-m.main: cortex-m33
rv32: rv32imc, rv32imac, rv32imac_zbb_zbkb; debug: lines
  cores by level: rv32imc: esp-rv32imc; rv32imac: hazard3, sifive-e31, esp-rv32imac-clic
synthetic-32 (checking only): ; debug: none
xtensa: xtensa-esp32, xtensa-esp32s3; debug: lines
  cores by level: xtensa-esp32: xtensa-lx6; xtensa-esp32s3: xtensa-lx7
windows-x86-64: x86-64-v1, x86-64-v2, x86-64-v3, x86-64-v4, x86-64-v3-crypto; debug: full
windows-arm64: armv8-a, armv8.1-a; debug: full
wasm32: wasm32; debug: none
wasm32-wasi: wasm32; debug: none
wasm32-browser: wasm32; debug: none
```

Each line is a target, its CPU feature levels and the source debugging
format it can give; every target also accepts `--debug=none`, the
default. A firmware target also names its cores, each under its own
level. `synthetic-32` is for checking only and builds nothing. `--json`
gives the same as JSON, with each target's default level, the features
of each level and whether the target can emit code.
[Target contracts](targets.md) opens with a table of the targets that
leads to each family's page.

| option | effect |
| --- | --- |
| `--target NAME` | the target to build for; default the compiler's host |
| `--level LEVEL` | the CPU feature level whose instructions the code may use; default `x86-64-v3` on x86-64 (AVX2, fused multiply-add) and the baseline elsewhere. `x86-64-v1` runs on any x86-64 processor |
| `--link static\|libc` | on Linux: `static`, the default, links the program alone; `libc` links C's runtime, which a program needs to link a C library |
| `--toolchain DRIVER` | the C compiler driver that assembles and links, in place of the target's default |
| `--linker NAME` | the linker the driver should use |

On x86-64 the default level assumes AVX2. A static Linux executable or a
Windows image built so, run on a processor without it, stops before `main`,
writes one line naming the missing feature, and exits 127. Build with
`--level=x86-64-v1` for older processors.

### WebAssembly

Three targets build WebAssembly. The compiler writes the module itself,
so a build takes no assembly inputs and none of `--emit=asm`,
`--keep-asm`, `--toolchain` or `--linker`, which the compiler refuses;
`--debug` takes only `none`. A module exports its entry only when the
designated entry module has [1970]'s `public main: () -> (code: i32) =`,
which declares no failures; a `main` in an imported module does not count:

| target | the module | what its host gives it | run it with |
| --- | --- | --- | --- |
| `wasm32` | a module with no imports; with the entry it exports `landin_main`, which takes no arguments and returns the `i32` status `main` returns | nothing beyond its own linear memory; `hosted` modules are refused | an engine with the features the module uses, bulk memory among them, that instantiates it and calls `landin_main`, such as Wasmtime's `--invoke` or Node |
| `wasm32-wasi` | a WASI Preview 1 command; with the entry it exports `_start() -> ()`, which the runtime calls once, and which calls `main` and passes its status to `proc_exit` | arguments, environment, the standard streams, clocks and entropy, and files under the directories the runtime preopens | Wasmtime, with `--dir=DIR` for each directory the program may use |
| `wasm32-browser` | a module that the JavaScript bridge in `runtime/browser` runs on Workers over shared memory, calling its `landin_main`, so it needs the entry | the standard streams and timers through the bridge, threads as Workers, and fibres through JavaScript Promise Integration (JSPI); the engine's stack is a limit apart from a fibre's own | a page served cross-origin isolated, or Node 24 |

For a freestanding WebAssembly module, run
`refine compile --target=wasm32 main.ldn -o program.wasm`.
Instantiate without imports and call the exported `landin_main()` for
the status; plain `wasmtime program.wasm` instantiates the module and
calls no export. See
[the module contract](../spec-targets.md#freestanding-webassembly).

For a WASI Preview 1 command, run
`refine compile --target=wasm32-wasi main.ldn -o program.wasm`, then
`wasmtime program.wasm`. The runtime supplies the standard streams and
the arguments after the module name. Grant access to files explicitly
with a preopened directory, for example `wasmtime --dir=. program.wasm`.

[WebAssembly](target-wasm.md) runs a first program on each of the three
and says how the project tests them.

### Browser WebAssembly

Compile with `refine compile --target=wasm32-browser main.ldn -o program.wasm`.
Serve the module alongside the repository's `runtime/browser` directory,
which a release archive does not include.
From a JavaScript module on the page, run

```js
import { run } from "./runtime/browser/host.mjs"

const moduleBytes = await (await fetch("./program.wasm")).arrayBuffer()
const input = new TextEncoder().encode("hello\n")
const { status, output } = await run(new Uint8Array(moduleBytes), { input })
console.log(status, new TextDecoder().decode(output))
```

Serve the page over HTTPS or loopback with
`Cross-Origin-Opener-Policy: same-origin` and
`Cross-Origin-Embedder-Policy: require-corp`. The bridge uses module
Workers, shared memory and Wasm atomics. A module that imports an
operation that may suspend, a blocking `read`, `delay`, `start`, `join`
or a fibre's switch, needs JavaScript Promise Integration (JSPI), even if
no call suspends. Node can run the same bridge with worker threads.
On Node 24, pass `--experimental-wasm-jspi`.

The input can be a `Uint8Array` or a promise for one, such as a pending
response. A read waits for the bytes, then sees EOF once they run out.
A rejected promise reports an I/O failure. The bridge collects standard
output and delivers standard error to the optional `onStderr` callback.
It grants no filesystem or network access. A fatal failure rejects the
promise and ends the Workers. See
[the two stack limits](../spec-targets.md#browser-execution).

### Firmware

A firmware target, `cortex-m0`, `rv32` or `xtensa`, builds an image with no
operating system under it. `cortex-m0` is the whole Cortex-M family,
Cortex-M0 to Cortex-M33, and `--level` chooses the architecture. The
entry is a defined, nongeneric routine of the entry module, not a C one,
named by its source name on the command line; it need not be public. It
is an ordinary routine `() -> none` or `() -> noreturn` or a naked one
`() -> none`, and either declares no failures ([firmware images and
reset](../spec-targets.md#firmware-images-and-reset)). The examples use
`start: () -> none`:

```sh
refine compile --target=cortex-m0 --firmware-entry=start main.ldn -o firmware.elf
qemu-system-arm -M microbit -display none -monitor none -serial stdio -kernel firmware.elf
```

| option | effect |
| --- | --- |
| `--firmware-entry NAME` | the routine reset calls; required for a firmware executable |
| `--firmware-layout boot\|ram` | `boot`, the default, an image in the profile's boot format, which on a supported board the chip loads after reset from flash or through its boot ROM; `ram`, one a debugger loads into RAM and starts |
| `--linker-script FILE` | link a firmware executable with your own script, which is checked against what the image needs |
| `--debug lines` | line information for a debugger; every target accepts `none`, the default, and beyond it firmware takes `lines`, native hosted targets `full`, and WebAssembly nothing more |

A firmware link needs the target's GCC. Unless `--toolchain` names one,
`refine` tries `arm-eabi-gcc`, then `arm-none-eabi-gcc` for Cortex-M,
and `riscv64-elf-gcc`, then `riscv64-unknown-elf-gcc` for RV32; for
Xtensa it uses the ESP toolchain's `xtensa-esp32-elf-gcc` at
`xtensa-esp32` and `xtensa-esp32s3-elf-gcc` at `xtensa-esp32s3`. Each
family's page runs a first program under QEMU and says how to package it
for a board: [Cortex-M](target-cortex-m.md),
[RV32](target-rv32.md) and [Xtensa](target-xtensa.md).
[Loading an image onto your own
board](targets.md#loading-an-image-onto-your-own-board) gives the route
for every chip.

## Editors and debuggers

### refine lsp

```text
refine lsp [--stdio]
```

A language server an editor starts and talks to over standard input and
output. It gives diagnostics, definitions, hover types, formatting and
quick fixes from the compiler's own stages. It reads no `landin.package`,
so in a project it can report what `refine build` accepts and miss what
`refine build` refuses; [What the editor checks](#what-the-editor-checks)
lists the differences. `--stdio` is accepted, since
many editors add it, and changes nothing. The session's status is 0 after
the editor's `shutdown` and `exit`, and 1 for any other end.

The packages under `highlight/` start it in the editors they support; see
[editor support](../highlight/README.md). [What the language server
answers](server.md) describes each request and the settings an editor can
pass, such as a target or build options.

### refine dap

```text
refine dap
```

A Debug Adapter Protocol server. Set the editor's debug adapter to
`refine` with the argument `dap`. A launch request names a program that
`refine compile --debug=full` wrote:

```json
{"request": "launch", "program": "/path/to/program", "args": [],
 "cwd": "/path/to", "stopOnEntry": false}
```

An attach request adds `"remote"`, where a debugger stub listens:
`HOST:PORT`, or for GDB a socket's path. The program and its sources must
be at the same paths on both machines.

A Linux program is debugged with GDB. A macOS, FreeBSD or Windows program
is debugged with LLVM's `lldb-dap`, found on `PATH` or, on macOS, through
`xcrun --find lldb-dap`. `"debugger": "gdb"` or `"lldb"` chooses the other,
and `"debuggerPath"` names the executable to start. Library sources are
shown from the installed library without a source mapping.

Compile with `--panic-map` too, and a stop in `panic_handler` is shown as
an exception at its source line and column, such as `panic: overflow at
main.ldn:36:5`.
[Debugging from an editor](targets.md#debugging-from-an-editor) covers
Windows and remote debugging.

### refine site

```text
refine site [options] PROGRAM SITE
refine site [options] PROGRAM FILE LINE COLUMN
```

Turns the number a `panic_handler` received into the source line and the
check that failed, or a caller's three coordinates into a source position.
This is how a firmware panic, which has no text, becomes a line you can
read.

```sh
refine compile --target=cortex-m0 --firmware-entry=start --panic-map main.ldn -o firmware.elf
refine site firmware.elf 4194
```

PROGRAM is what the compilation wrote: an executable, a firmware image, or
the assembly of `--emit=asm`. SITE is decimal or begins `0x`. The table is
`PROGRAM.sources.json`, which `--panic-map` writes beside the program; it
answers only for the build that wrote it, and a stripped program keeps the
identity that ties them.

| option | effect |
| --- | --- |
| `--map FILE` | the build's source table; default `PROGRAM.sources.json` |
| `--dsym FILE` | a macOS program's dSYM DWARF file, held to the program's UUID |

## Generating sources

### refine svd

```text
refine svd --policy=POLICY.json --out-dir=DIR DEVICE.svd
```

Generates a microcontroller's register modules and interrupt declarations
from the vendor's CMSIS-SVD file. The policy selects the peripherals and
registers and says how each may be read and written, and names the SVD by
its SHA-256, so a different file is refused.

| option | effect |
| --- | --- |
| `--policy FILE` | the policy that selects what is generated, and how |
| `--out-dir DIR` | where the outputs are written |

```sh
refine svd --policy=devices/policies/rp2040.json --out-dir=devices RP2040.svd
```

Every output is written beside its destination and read back before any is
replaced, and a failure puts back what was replaced. [The device
guide](../devices/README.md) describes the policy.

### refine bindings

```text
refine bindings --clang=CLANG [--sysroot=DIR] --policy=POLICY.json --out-dir=DIR [LOGICAL=]HEADER.h ...
```

Reads C headers through Clang and writes, for the declarations the policy
selects, four files: `bindings.ldn`, the Landin declarations;
`adapters.c`, C adapters for forms Landin does not carry directly;
`exports.h`, which declares them; and `bindings.json`.

| option | effect |
| --- | --- |
| `--clang CLANG` | the Clang that reads the headers, by path or name |
| `--target NAME` | the target to bind for; default the host |
| `--sysroot DIR` | the target's system root; required for a hosted target, refused for `cortex-m0` |
| `--policy FILE` | what is generated, and how |
| `--out-dir DIR` | where the four files go |
| `--include-dir DIR` | search DIR for quoted and angled headers; repeatable |
| `--system-include-dir DIR` | search DIR for system headers; repeatable |
| `--define NAME[=VALUE]` | define a macro for Clang; repeatable |

```sh
refine bindings --clang=clang-19 --target=linux-x86-64 \
    --sysroot=sysroot --policy=policy.json --out-dir=generated \
    --system-include-dir="$(clang-19 -print-resource-dir)/include" \
    api/public.h=include/public.h
```

A header is `LOGICAL=PATH`, or `PATH`, whose last name is then its logical
one: the name `exports.h` includes it by. Clang gets `-nostdinc` and only
the roots and macros named here. [The binding guide](../bindings/README.md)
holds the complete policy reference.

## Information

### refine version

```text
refine version [--json] [--library=DIR]
```

Names the compiler, the library it uses, the `citations.txt` that `refine
explain` reads, and each split command with where it is:

For an installation under PREFIX:

```text
$ refine version
refine 0.2.12
library: PREFIX/lib/landin
citations: PREFIX/lib/landin/citations.txt, readable
split command bindings: PREFIX/libexec/landin/refine-bindings
split command dap: PREFIX/libexec/landin/refine-dap
split command site: PREFIX/libexec/landin/refine-site
split command svd: PREFIX/libexec/landin/refine-svd
```

A release prints its version. A development build prints `refine dev
(COMMIT)`, and adds `dirty` when built from a modified checkout. `--json`
adds the full revision, the digest of the compiler's sources, the build
mode and the host triplet. A build tool should key its cache on the build
report's `sources`, not on this; see
[What a build tool reads](commands.md#what-a-build-tool-reads).

### refine targets

```text
refine targets [--json]
```

Lists the described targets, as shown under
[Targets, levels and firmware](#targets-levels-and-firmware).

### refine completion

```text
refine completion bash|zsh|fish
```

Prints shell completion for every command and option, contributed commands
included:

```sh
source <(refine completion bash)                          # bash
autoload -Uz compinit; compinit; source <(refine completion zsh)   # zsh
refine completion fish | source                           # fish
```

### refine help

```text
refine help [COMMAND|reference]
```

`refine help` lists the commands, the external ones under their own
heading. `refine help COMMAND` and `refine COMMAND --help` print one
command's help; for an external command, that is the command's own help.
For a built-in command `refine --help COMMAND` does the same; for an
external one it is refused, since an option before its name is
`refine`'s own. `refine help reference` prints the help of every
built-in command in one text.

## Contributed commands

`refine NAME ARGS...` runs `refine-NAME`, an executable of your own, when
NAME is not a built-in or shipped command. It is found on `PATH`, the
first directory that has one winning, and gets every word after NAME
exactly as written. Its standard streams are the terminal's, and `refine`
exits with its status.

Before running it, `refine` asks `refine-NAME --describe` for a JSON
description, and `refine help`, shell completion and `refine explain` use
it too. `refine` sets `LANDIN_REFINE` to its own path for the command, so a
tool that calls the compiler back runs the same one. `build` is a built-in
command, so a `refine-build` is never run.

```text
$ refine help hello
usage: refine hello [NAME]
$ refine hello Ada
hello, Ada
```

[Writing a command for refine](commands.md) is the whole contract, with a
complete example.

## Options for compiling

These options say which program is compiled and how. Every command that
compiles takes them, as the last column shows.

| option | effect | taken by |
| --- | --- | --- |
| `--target NAME` | the target; default the compiler's host | check, compile, run, test, build, doc, fix |
| `--level LEVEL` | the CPU feature level; see [Targets](#targets-levels-and-firmware) | check, compile, run, test, build, doc, fix |
| `--root DIR` | append an ordered import root; repeatable | check, compile, run, test, build, doc, fix |
| `--root OWNER/NAME=DIR` | map a package to its directory; repeatable | the same |
| `--library DIR` | where `core`, `hosted`, `platform`, `numeric` and `strings` are; default the library installed beside `refine` | check, compile, run, test, build, doc, fix, explain, version |
| `-L DIR` | search DIR for the libraries `linker.library` names; repeatable | check, compile, run, test, build, doc, fix |
| `--option NAME=VALUE` | set a build option the program declares; repeatable | check, compile, run, test, build, doc, fix |
| `--build-mode debug\|release` | the value of `compiler.build_mode`, which source can read; default `debug`. It changes code only where source reads it, and is not optimization | check, compile, run, test, build, doc, fix |
| `--optimize none\|size\|speed` | what code selection, inlining and register allocation aim for; default `size` | check, compile, run, test, build, doc, fix |
| `--specialize off\|auto\|all` | turn a generic instance's evidence call into a direct call where the table is known; `auto`, the default, does so where it is worth it, `all` wherever it can | check, compile, run, test, build, doc, fix |
| `--link static\|libc` | Linux link mode; default `static` | check, compile, run, test, build, doc, fix |
| `--firmware-entry NAME` | the firmware entry routine | check, compile, run, build, doc, fix |
| `--firmware-layout boot\|ram` | the firmware layout; default `boot` | check, compile, run, test, build, doc, fix |
| `--debug none\|full\|lines` | debug information; default `none` | compile, run, test, build, doc |
| `--panic-map` | write `PROGRAM.sources.json`, which [`refine site`](#refine-site) and `refine dap` read | compile, run, build, doc |
| `--toolchain DRIVER` | the native compiler driver | compile, run, test, build, doc |
| `--linker NAME` | the linker, chosen through that driver | compile, run, test, build, doc |
| `--linker-script FILE` | link firmware with FILE | compile, run, test, build, doc |
| `--build-report PATH` | write the build's evidence as deterministic JSON | check, compile, run |
| `--stage-report PATH` | write each compiler stage's CPU time and peak memory as JSON | check, compile, run |
| `--stack-report PATH` | write each emitted routine's frame and deepest stack as JSON | compile, run |
| `--warnings`, `--warn`, `--allow`, `--deny` | see [Warnings](#warnings) | check, compile, run, test, build, doc, fix |

Build mode, optimization, specialization and debug information are
independent. At `--optimize=size` and `--optimize=speed`, the compiler can
use a named local's value directly and omit stores to its slot when no
load remains. Use `--debug=full` to keep those stores for the debugger.
Line information alone does not keep them. At `--optimize=none` this
optimization is off.

`--build-report`'s fields are listed under
[the build report](../compiler/ada/README.md#the-build-report); among them
are `sources`, every file the program was read from with its SHA-256, and
`left_indirect`, each evidence call `--specialize` left indirect and why.

## Environment

| variable | read by | meaning |
| --- | --- | --- |
| `PATH` | every command | where the C compiler driver, Git, debuggers and contributed `refine-NAME` commands are found; an empty element names no directory |
| `TMPDIR` | `run`, `test` | where the private build directory is made; `/tmp` when unset or empty |
| `NO_COLOR` | every command | when set, `--color=auto` gives no colour |
| `TERM` | every command | `dumb` turns off colour under `--color=auto` |
| `LANDIN_CACHE` | `fetch`, `add`, `build`, `test`, `doc`, `tree` | the cache of fetched packages, when set and not empty |
| `XDG_CACHE_HOME`, `HOME` | the same | without `LANDIN_CACHE`, the cache is `$XDG_CACHE_HOME/landin` when that is an absolute path, or `~/.cache/landin`, on Linux and FreeBSD, and `~/Library/Caches/landin` on macOS |
| `LOCALAPPDATA` | the same | without `LANDIN_CACHE`, a `refine` built for Windows keeps its cache in `%LOCALAPPDATA%\landin\cache` |
| `LANDIN_REFINE` | contributed commands | set by `refine` to its own absolute path when it runs a `refine-NAME` |

On Windows, `refine` runs in WSL as a Linux program and uses WSL's
`~/.cache/landin`.

`fetch` and `add` run Git with only these of your variables:

| kind | variables |
| --- | --- |
| the user and temporary files | `HOME`, `PATH`, `USER`, `LOGNAME`, `TMPDIR`, `TEMP`, `TMP`, `SYSTEMROOT`, `USERPROFILE`, `APPDATA`, `LOCALAPPDATA`, `XDG_CONFIG_HOME`, `DEVELOPER_DIR` |
| Git's configuration | `GIT_CONFIG_GLOBAL`, `GIT_CONFIG_SYSTEM`, `GIT_CONFIG_NOSYSTEM` |
| certificates | `GIT_SSL_CAINFO`, `GIT_SSL_CAPATH`, `SSL_CERT_FILE`, `SSL_CERT_DIR`, `NIX_SSL_CERT_FILE`, `CURL_CA_BUNDLE` |
| credentials | `GIT_ASKPASS` |
| proxies, in either case | `http_proxy`, `https_proxy`, `no_proxy`, `all_proxy` |

They add `GIT_TERMINAL_PROMPT=0`, `LC_ALL=C` and settings that turn off
hooks, submodules, background maintenance and the `ext::` transport.

## Files

| path | written by | holds |
| --- | --- | --- |
| `landin.package` | you, `refine init`, `refine add` | the package's manifest |
| `*_test.ldn` | you, `refine init` | a module's tests |
| `landin.lock` | `refine fetch`, `refine add` | the version, commit and tree digest of each remote package |
| `vendor/` | `refine fetch --vendor`, then later fetches and `refine add` | the locked trees, for offline builds |
| `vendor/locked` | the same | the mark that `refine` owns `vendor/`, and a copy of the lock |
| `.landin/build/PROFILE/NAME` | `refine build` | a built program |
| `.landin/doc/` | `refine doc` | the HTML documentation |
| `.landin/landin.package.old` | `refine add` | the manifest's earlier text, when you edited it during a fetch |
| `.landin/` | several | staging for `init`, `fetch` and `add`; never commit it |
| `a.out`, `a.s`, `a.ir` | `refine compile` | the default outputs |
| `OUT.s` | `refine compile --keep-asm` | the executable's assembly |
| `OUT.ld`, `OUT.map` | `refine compile` for firmware | the linker script and the link map |
| `PROGRAM.sources.json` | `--panic-map` | the source table `refine site` and `refine dap` read |
| `lib/landin/` beside `bin/refine` | the installation | the library, and `citations.txt` |
| `libexec/landin/refine-NAME` | the installation | the split commands |

## Exit status

`refine`'s own statuses are these:

| status | meaning |
| --- | --- |
| 0 | success: the program is accepted, every test passed, nothing to change |
| 1 | a reported failure: an error or a denied warning, a failed or stopped test, a `--check` that found something to change |
| 2 | misuse: an unknown command or option, a value out of form, `refine init` into taken names, or `refine test` with nothing to run |
| 70 | an internal compiler defect; the report says so |
| 71 | the host failed: memory ran out, or standard output could not be written |
| 72 | an external tool failed in a way no command reported; `refine` prints `refine: an external tool could not be run`. A tool a command looks for and reports, such as a missing C compiler driver, is status 1 |
| 128 + N | cancelled by signal N; `refine` prints `refine: cancelled by signal N` |

What 0, 1 and 2 mean for each command that gives them a meaning of its
own, and the commands that pass on another status:

| command | status |
| --- | --- |
| `refine check`, `compile`, `fix`, `build`, `doc` | 0 when accepted; 1 for an error or a denied warning |
| `refine fix --check`, `refine fmt --check` | 1 when something would change |
| `refine test` | 0 when every test that ran passed, for a `--list` that succeeds, and for a test program built for a target this host cannot run and given no `--runner`; 1 when a test failed or stopped, or a firmware runner exited nonzero; 2 when there was nothing to run: no module, no test, or no test that a `--filter` matches |
| `refine init` | 2 when a name it would write is taken |
| `refine add` | the fetch's status when the fetch failed, 1 or 2, the manifest put back as [Use another package](#use-another-package) says; 2 while `.landin/landin.package.old` is there |
| `refine fetch --check` | 1 when the lock or a tree is not what a fetch would leave; 2 with `--vendor` when there is no `vendor/` that `refine fetch --vendor` wrote |
| `refine run` | its program's status, or 128 plus the number of the signal that ended the program |
| `refine lsp` | 0 after a clean shutdown, 1 otherwise |
| a contributed `refine-NAME` | its own status, passed on unchanged |

An interrupt, termination or hangup cancels a command: at once if it holds
nothing, otherwise at the next stage boundary, after stopping the tool it
runs and restoring its outputs. Unless `refine` was started with
`SIGALRM` ignored, a command that has not reached such a boundary 10
seconds after the signal ends by that signal then.
