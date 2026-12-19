# Starting a project

This guide takes you from an installed `refine` to a package that builds,
runs and passes its test, and that uses two other packages: one beside it
on your disk and one fetched with Git. It takes a few minutes.

A package is a directory with a `landin.package` file, which names it and
says what it needs. A project is the package you work in together with
every package it needs.
[The refine manual](refine.md#projects-and-packages) is the reference for
each command this guide runs.

## What you need

- `refine`, Landin's compiler, on your `PATH`.
- The system's C compiler driver, which `refine` uses as the linker:
  GCC on Linux, Xcode's command-line tools on macOS and the base system's
  `cc` on FreeBSD. The installing page's
  [linker section](install.md#the-linker-on-linux-and-macos) says which
  names it looks for.
- Git, only for the packages you fetch from somewhere else.

## Start a package

Make a directory and start a program package in it:

```sh
mkdir hello && cd hello && refine init me/hello
```

```text
started program package me/hello in the working directory:
  landin.package
  greeting/greeting.ldn
  greeting/greeting_test.ldn
  cmd/hello/main.ldn
refine build makes .landin/build/default/hello and refine test runs greeting's test
```

A package's name has two lower-case segments, `owner/name`. Each
segment is a lower-case letter followed by lower-case letters, digits or
`_`, and neither may be a reserved word of the language, as `if` is. The
first segment may not be `core`, `hosted`, `platform`, `strings` or
`numeric`, the roots of the library, nor `landin`, which is reserved for
the toolchain. In a program package the second segment is also the
program's name, at most 64 bytes.

The full form is `refine init [--kind=program|library] OWNER/NAME [DIR]`.
`DIR` defaults to the working directory, and `refine init` makes it when
its parent exists, so `refine init me/hello hello` followed by `cd hello`
does the same as the line above.

`refine init` never overwrites. It writes only files that are not there.
If any of them is taken, it lists them, writes nothing and exits with
status 2:

```text
error[L0002]: refine init writes only what is not there, and the working directory holds landin.package, greeting/greeting.ldn, greeting/greeting_test.ldn, cmd/hello/main.ldn; nothing was written: start the package in another directory, or move those away
```

## What init wrote

`landin.package` is the project's manifest:

```text
-- The package me/hello. docs/commands.md says what each statement
-- means: refine build builds it, refine test runs its tests, and
-- refine add adds a package it needs.
package  me/hello
kind     program
program  hello  cmd/hello
```

The second segment of the name, `hello`, is also the name of the
executable. `cmd/hello` is the directory that holds its `main`.

A directory below the package is a module. You import it by the package's
name followed by the directory: `greeting/` is `me/hello/greeting`. Its
one source file is `greeting/greeting.ldn`:

```landin
--  What the package says, in a module of its own so that a test
--  can check it.
public line: () -> (result: []u8) =
    result = "hello from me/hello"
end line
```

Tests live beside a module's files, in files named `*_test.ldn`. A test is
a routine named `test_NAME` that takes one `inout test.case`. This is
`greeting/greeting_test.ldn`:

```landin
--  refine test runs each test_ routine of this file, which no other
--  command reads.
import core/test

test_line: (inout each: test.case) -> none =
    test.equal_bytes(each, line(), "hello from me/hello")
end test_line
```

The program itself is `cmd/hello/main.ldn`. It imports the module and
prints what it returns:

```landin
--  The program refine build makes: it prints the greeting and returns 0.
import core/io
import hosted/blocking
import me/hello/greeting

public main: () -> (code: i32) =
    host := blocking.new()
    line := greeting.line()
    io.write_format(host, io.out(host), "{}\n", [any(addr line)]) else none
    code = 0
end main
```

## Build, run and test

Run these in the package's directory:

```sh
refine build
```

```text
built hello: .landin/build/default/hello
```

The executable is `.landin/build/default/hello`: `default` is the build
made without a profile, and a build for a Windows target names it
`hello.exe`. `refine run` reads no `landin.package`, so run the program
by its path:

```sh
.landin/build/default/hello
```

```text
hello from me/hello
```

`refine test` runs the tests of every module of the package:

```sh
refine test
```

```text
me/hello/greeting: test_line: ok
me/hello/greeting: 1 passed
```

## A package of your own beside it

Code that several programs share goes in a library package. Start one
next to `hello`:

```sh
cd .. && refine init --kind=library me/util util
```

```text
started library package me/util in util:
  landin.package
  greeting/greeting.ldn
  greeting/greeting_test.ldn
cd util, then refine build checks the module and refine test runs its test
```

A library has no executable. In `util`, `refine build` checks its modules
and prints `checked me/util/greeting`, and `refine test` runs their tests.

Go back to `hello` and say that it needs the library:

```sh
cd hello && refine add ../util
```

```text
added needs ../util to landin.package
the project needs no remote package
```

`refine add` wrote the line `needs    ../util` to `landin.package`. It
puts the line after the last `needs` line and lays it out like that one,
or, as here where there is none, after the last statement before any
profile. It keeps your comments and layout. The path is relative to the package's
directory and is written with `/` on every host. To change a package
other than the one in the working directory, name it with
`--project=DIR`.

A module of `me/hello` can now `import me/util/greeting`. Without the
`needs` line, `me/util` is not part of the project, and the compiler
refuses that import with error L0006, module not found. A package may
import only what its own manifest says it needs: importing a package that
is in the project only because another package needs it is a phantom
import, error L0704.

An editor checks less than this. Its language server reads no
`landin.package`, so it can mark `import me/hello/greeting` as module not
found while `refine build` accepts it, and it does not report a phantom
import. `refine build` and `refine test` decide;
[What the editor checks](refine.md#what-the-editor-checks) lists the
differences.

`refine tree` shows what the project needs:

```sh
refine tree
```

```text
me/hello  .
`-- me/util  ../util
```

## A package from somewhere else

A remote package is named by where Git finds it, `HOST/OWNER/NAME`, and a
version, and Git fetches it from `https://HOST/OWNER/NAME`. With a real
repository you skip to `refine add` below. To try it without one, make
the package `demo/words` in a Git repository on your disk, beside
`hello`, and tag a release:

```sh
cd .. && mkdir -p repos/demo
refine init --kind=library demo/words repos/demo/words
cd repos/demo/words && git init -q && git add . && git commit -qm words && git tag v1.2.0
cd ../../..
```

The repository's `landin.package` declares `demo/words`, the name its
location ends with, as a fetched package's must. `example.com` stands
for a host that serves no package, so tell Git to fetch that host's
locations from `repos/` instead:

```sh
git config --global url."file://$PWD/repos/".insteadOf https://example.com/
cd hello
```

This changes your Git configuration until you remove it, as
[Changing your mind](#changing-your-mind) shows. Now add the package:

```sh
refine add example.com/demo/words v1.2.0
```

```text
added needs example.com/demo/words v1.2.0 to landin.package
locked example.com/demo/words v1.2.0
```

With a real repository, the lines name that one. Leave the version
out and `refine add` takes the newest release tag that `git ls-remote`
lists. A release tag has the form `vMAJOR.MINOR.PATCH`; pre-releases are
not considered.

After writing the `needs` line, `refine add` fetches as `refine fetch`
does and writes `landin.lock`, which records the version chosen for every
remote package.

If the fetch fails because there is no such tag, as for
`refine add example.com/demo/words v9.9.9`, or no network, `refine add`
puts `landin.package` back as it was, says so and exits 1:

```text
refine add put landin.package back as it was, since the fetch failed
```

`landin.lock` and a `vendor/` that `refine fetch` wrote are unchanged as
well. Other failures, and an edit you make to `landin.package` while it
fetches, can end otherwise; [Use another package](refine.md#use-another-package)
says how.

`refine tree` reads the lock and needs no network. This is a project
that needs `../util` and two remote packages, one of which needs the
other:

```text
me/hello  .
|-- me/util  ../util
|-- demo/greet  example.com/demo/greet v1.0.0
|   `-- demo/words  example.com/demo/words v1.1.0
`-- demo/words  example.com/demo/words v1.0.0 (locked v1.1.0) (shown above)
```

Each line gives the package's name, then where it comes from. The notes
in brackets mean:

| note | meaning |
| --- | --- |
| `(locked v1.1.0)` | the lock holds a higher version of the same major than the line asks for: one another package needs, or one an earlier fetch chose |
| `(shown above)` | the package is printed already, so its own needs are not repeated |
| `(cycle)` | the package needs one it was reached through |
| `(instead ...)` | an `instead` line of the manifest stands in for the package |

## Document it

`refine doc` writes the project's documentation as HTML pages. It takes
the text from doc comments: the lines beginning `---` above a `public`
declaration. Give `greeting/greeting.ldn`'s routine one:

```landin
--- The line the program prints.
---
--- The line that programs share is in [`me/util/greeting`].
public line: () -> (result: []u8) =
    result = "hello from me/hello"
end line
```

An empty `---` line separates paragraphs, and the first paragraph is the
summary that the module's index shows. A name in backticks inside square
brackets is a doc reference. It becomes a link to what it names: a
declaration, written as the file's code would name it, or a module by
its import path, as here.

Run it in the package's directory:

```sh
refine doc
```

The line it prints counts the packages, modules and pages and ends with
the page to open, `.landin/doc/index.html`. That page lists the
project's package and every package it needs. Each package has a page,
and each module a page that shows its `public` declarations as written,
with their doc comments. The pages need no server and no network.

`refine doc` checks the modules as `refine build` does, and it checks
every doc reference. A reference that names nothing, or a declaration
that is not `public`, is error L0709. The report points at the reference
in the source, nothing is written, and the pages of the last run stay as
they were. A name in backticks without the brackets is shown as code and
is not checked.

## What to commit

- Commit `landin.package`, your sources and `landin.lock`, which
  `refine fetch` writes once the project needs a remote package.
- `refine fetch --vendor` keeps the locked trees in `vendor/`, so that
  the project builds offline. Commit `vendor/` if you use it.
- Do not commit `.landin/`. It holds builds, documentation and the files
  `refine` stages. `refine init` writes no ignore file; with Git, add one:

```sh
printf '.landin/\n' >> .gitignore
```

A fresh clone with a committed `vendor/` that `refine fetch --vendor`
wrote builds offline, as long as the local packages its `needs` paths
name, such as `../util`, are there too. Without
`vendor/`, it builds when your cache already holds the locked trees;
otherwise `refine build` refuses each missing one with L0707 until
`refine fetch` has fetched it into your cache. In CI,
`refine fetch --check` exits 1 when the lock is out of date.

## Changing your mind

To change the version of a remote package, run `refine add` for it again
with the version you want. It changes the existing `needs` line. The
lock keeps a version it already holds while that version still serves
every `needs` line. So asking for a lower version of the same major
leaves the higher one locked, and `refine tree` shows it as
`(locked VERSION)`. `refine fetch --update` moves each to the newest
release of its major version; [Use another package](refine.md#use-another-package)
says where a version stays.

There is no `refine remove`. To drop a need, delete its line from
`landin.package` and run `refine fetch`.

When you are done with the repository on your disk, remove the Git
setting it needed:

```sh
git config --global --unset url."file://$PWD/repos/".insteadOf
```

Run it in the directory you ran `git config` in, the one that holds
`hello` and `repos`.

## Where to read next

| read | for |
| --- | --- |
| [Start a package](refine.md#start-a-package) | `refine init` |
| [Build a project](refine.md#build-a-project) | `refine build` and its profiles |
| [Test a module](refine.md#test-a-module) | `refine test`, writing tests and running them for another target |
| [Use another package](refine.md#use-another-package) | `refine add`, imports and changing a version |
| [Fetch remote packages](refine.md#fetch-remote-packages) | `refine fetch`, the lock, `vendor/` and CI |
| [See what a project needs](refine.md#see-what-a-project-needs) | `refine tree` |
| [Document a project](refine.md#document-a-project) | `refine doc`, its pages and doc references |
| [The project files](refine.md#the-project-files) | what each `landin.package` statement means, the lock and `vendor/` |
| [Exit status](refine.md#exit-status) and [Environment](refine.md#environment) | what each status means, and the variables `refine` reads |
| [The tour](../tour.md) | the language |
| [Examples](../examples.md) | complete programs |
