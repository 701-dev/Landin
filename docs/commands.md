# Writing a command for refine

This page is the whole contract between `refine` and a contributed
`refine-NAME`, a tool of your own that `refine NAME` runs. It is derived
from the dispatcher and held to it by `scripts/tests/test_cli_native.py`,
which runs this page's example. It decides nothing: `spec.md`'s decisions
D1384, D1385, D1387, D1484-D1488 and D6369-D6374 do, and `refine explain
D1384` prints one. [The refine manual](refine.md) shows how to use the
built-in commands this page describes.

## Finding the command

`refine NAME ARGS...` runs a contributed command when NAME is an ASCII
letter followed by letters, digits, `-` and `_`, and is neither one of
`refine`'s built-in commands, which `refine help` lists, nor one of the
split commands `refine` ships, today `svd`, `bindings`, `site` and `dap`.
A word with `/` or `.` in it is never a command name (D1484).

The executable is `refine-NAME` in a directory on `PATH`. The first
directory that has one wins. An empty `PATH` element is skipped, not read
as the working directory (D1384, D1484).

`build` is a built-in command (D6373): a contributed `refine-build` is
not run. A build tool of your own takes another name.

An option written before NAME, as in `refine -v NAME`, is `refine`'s own,
and the request is refused. Write the tool's options after its name. A
name that nothing answers is refused as an unknown command.

## What refine asks of it

`refine` runs the tool in five ways. A tool must answer the first; the
others matter as soon as someone uses the feature behind them.

### 1. `refine-NAME --describe`

Asked before every run, before `refine help NAME`, before forwarding an
explanation, and for every listing in `refine help`. The tool must exit 0
within 10 seconds and print one JSON object on standard output. It is run
without `LANDIN_REFINE`, since a description must not depend on its caller.

| key | required | value |
|---|---|---|
| `format` | yes | the string `"landin-command-1"` |
| `name` | yes | a string equal to NAME |
| `summary` | yes | a string, which may be empty; `refine help` shows it beside the command and its path |
| `codes` | yes | an array, which may be empty, of the diagnostic-code prefixes the tool claims |
| `source_digest` | no | only for commands shipped with `refine`; leave it out, it is not checked for a contributed command |

Each prefix in `codes` is two to eight capital ASCII letters. `L` is
Landin's own and is never claimed. Other keys are ignored.

A refused description is error L0695 (D1387). It names the tool's path,
what `refine` asked, what came back and what to do, and the command is not
run. The description is refused when the tool could not be started, did
not answer within 10 seconds, was ended by a signal or exited with a
nonzero status; when the answer is not JSON or not an object; when a key
is missing or has the wrong type; and when it gives another format or
another name, claims `L`, or has a malformed prefix.

### 2. `refine-NAME ARGS...`

Run for `refine NAME ARGS...`. The tool receives every word after NAME,
exactly as written, in order, empty ones included. `refine` expands no
`@file` and parses no option in them, so `--help` and `@args` there are
the tool's own. Standard input, output and error are the terminal's, and
`refine` exits with the tool's status (D1484).

### 3. `refine-NAME --help`

Run for `refine help NAME`. It is the tool's own help, shown as the tool
prints it (D1488).

### 4. `refine-NAME --complete -- WORD...`

Run from the shell completion scripts that `refine completion bash`, `zsh`
or `fish` writes. WORD... are the words after NAME up to and including the
one being completed. That one comes last and is empty when nothing has
been typed yet, so completing right after `refine NAME ` passes
`--complete -- ""`. Print one candidate a line and exit 0. The scripts
call it through `refine NAME --complete -- ...`, so the same lookup and
the same description check apply (D1485).

### 5. `refine-NAME explain CODE`

Run for `refine explain CODE` when CODE is a claimed prefix followed by at
least one digit, such as `RB0102` for the prefix `RB`, and exactly one
contributed command on `PATH` claims that prefix. Before running it,
`refine` prints on standard output:

```text
CODE is explained by refine-NAME at PATH, not by Landin
```

If no command claims the prefix, or more than one does, `refine` refuses
the code and names them (D1385).

## The environment

For runs, `--help`, `--complete` and `explain`, `refine` sets
`LANDIN_REFINE` to the absolute path of its own executable, links
resolved, replacing any value the caller had. It is empty when the host
cannot name that path. A tool that calls the compiler back should run that
path, and fall back to `refine` on `PATH` when the variable is unset, as
it is when the tool is run by its own name (D1486).

## What a build tool reads

A command that builds programs, and so keeps a cache, takes what a build
read from the build report rather than from `refine version --json`, which
identifies the compiler alone. `--build-report=PATH`'s `sources` lists
every source the program was compiled from, the library's included, each
with its path and sha256, and `--depfile=PATH` lists the same files for a
tool that compares times. The cache key is those files, the compiler's
identity, the options the command passes and the assembler and linker the
tool put on `PATH` or named with `--toolchain`, which it chose itself.
`refine` reports no digest of the whole library, which would change for
files a program never reads (D6368).

A module's tests are `refine test MODULE`'s, built in rather than a
`refine-test`: it compiles the module with its `*_test.ldn` files, which no
other command reads (D6362). A test is a routine of one of them named
`test_NAME` that takes one `inout` `core/test` case and returns nothing,
and may declare errors (D6363). A failed check is reported at the test's
file, line and column with its message, and the test goes on (D6364). The
status is 0 when every test passed, 1 when one did not, and 2 for misuse,
a filter that selects no test among it (D6366). `refine test` writes
nothing outside the private directory its program is built in, so a build
tool takes a module's sources from `refine check --build-report` and its
test files from the module's directory.

## The project manifest

`refine build` and `refine test` read a package's description from
`landin.package` in its directory (D6369). A tool of your own reads the
same file rather than inventing another. It is data, one statement a line,
each begun by its keyword, and `--` begins a comment:

```text
-- An application that needs a library in a sibling checkout.
package  demo/app
kind     program
licence  MIT OR Apache-2.0
program  hello  cmd/hello
needs    ../util
option   loud false

profile  firmware
   target  cortex-m0
   layout  ram
   option  loud true
end firmware
```

| statement | what it says |
|---|---|
| `package OWNER/NAME` | first: the package's name, two import segments, and the prefix of its modules' imports, `demo/app/greet` for `greet/` |
| `kind program` or `kind library` | once: whether `refine build` links programs or checks modules |
| `licence TERMS...` | at most once, kept as written |
| `program NAME MODULE` | a program of a package of kind program: its executable's name and its entry module's directory below the package, `.` for the package's own |
| `needs PATH` | a package this one imports from, by a relative path begun by `./` or `../`, written with `/` on every host |
| `needs HOST/OWNER/NAME VERSION` | a remote package this one imports from, fetched by `refine fetch`; see [remote packages](#remote-packages) |
| `instead HOST/OWNER/NAME PATH` or `instead HOST/OWNER/NAME HOST/OWNER/NAME VERSION` | read in the project's own package only: a local checkout, or another location, stands in for a remote package wherever it is needed |
| `option NAME VALUE` | a build option for every build: `true`, `false` or a decimal integer |
| `profile NAME` ... `end NAME` | settings `refine build --profile=NAME` takes: `target`, `level`, `option NAME VALUE`, `layout` (`boot` or `ram`), `entry`, `build-mode`, `debug` and `runner` |

A file is at most 64 KiB, a line 1,024 bytes, a word 255 and a statement
16 words; outside comments it is ASCII. A `needs` path names no hidden
directory, one beginning with `.`. A line out of the form is refused with
L0702 at its word.

The project is the package of the directory named, or of the working
directory, and every package its `needs` lines reach, each read once
(D6372). Each is given to the compiler as a mapped root,
`--root=OWNER/NAME=DIR`, which serves that package's imports alone
(D6370), and a module imports only its own package, the library and the
packages its manifest needs (D6371). A directory holding a
`landin.package` of its own is another package, never a module of the
one around it.

`refine build` writes each program to `.landin/build/PROFILE/NAME` under
the package's directory, PROFILE `default` when none is named, and prints
`built NAME: PATH`; a library's modules are checked and printed as
`checked MODULE` (D6373); a program whose compilation failed is not
printed. No program replaces a manifest or a source of the project.
Options come from the package, then the profile, then the command line,
each replacing the one before; a repeatable option such as `-L` is passed
on as often as it is given. A
`--root` on the command line is searched before the project's roots, so a
local checkout stands in for the package a manifest needs. In a project's
directory `refine test` with no operand tests every module of the package
that holds a test file, and takes a profile's `runner` (D6374).

## Remote packages

A `needs` line that names a location rather than a path asks for a
package kept in a Git repository somewhere else (D6389):

```text
needs  example.com/demo/words  v1.2.0
needs  example.com/other/tool  9e1c64a2f0b3d75c8e2a41b6f09d3c7a5e8b2f14
```

The location is `HOST/OWNER/NAME`, as Go names a module: HOST a lower-case
DNS name with a `.` in it, and `OWNER/NAME` the package's own name, which
the fetched `landin.package` must declare and which its modules' imports
begin with, `demo/words/text` for its `text/`. The host says where the
package is kept, never what it is: one program holds one package of each
`owner/name`, whether it is a local directory or came from any host
(D6372). Git fetches the location from `https://HOST/OWNER/NAME`; a mirror,
or a repository on disk, stands in through Git's own setting
`url.BASE.insteadOf`. The version is a release tag, `vMAJOR.MINOR.PATCH`
with an optional `-PRERELEASE`, or a commit, 40 or 64 lower-case
hexadecimal digits.

`refine fetch [DIR]` reads the project's manifests, fetches each remote
package it needs, and those packages' own needs in turn, and writes
`landin.lock` beside the project's `landin.package` (D6391):

```text
-- Written by refine fetch from the landin.package files: what each
-- remote package was locked at, and its tree's SHA-256.
-- Edit the landin.package files and run refine fetch, not this.
lock 1
fetched example.com/demo/words v1.2.0 69fa4ee0fef8155913b00462da0a4ca3fa65c99e sha256:a3d589c4647a9741ee4abae84ec065be4ab3d69fdc7585ab8bf8cf3f62de00f9
```

Each `fetched` line holds a location, the version chosen, the commit it
named when it was fetched and the SHA-256 of the package's tree, one line
a location in byte order, so the same needs write the same file. Commit
it: `refine build` and `refine test` read it and never fetch.

Which version is chosen (D6390): of the tags of one major version that the
project's packages need, the highest, as Go's minimal version selection
chooses, and a version already in the lock while it still serves every
need. `refine fetch --update` locks instead the newest release, not a
pre-release, of each major version needed. Two major versions of one
package, a tag and a commit, two commits, or two locations of one
`owner/name` are refused with L0703: a program holds one version of each
package [1470]. An `instead` line in the project's own package settles
such a refusal, or tries a fork, by standing a checkout or another
location in for a remote package everywhere it is needed (D6396); a fork
still declares the replaced package's name.

The tree's SHA-256 is that of one line per file, `HEX  PATH`, each
file's own SHA-256 and its path below the package, in byte order (D6392).
A tree holding a link, a submodule, a FIFO or anything else that is not a
file or a directory, a name Windows or macOS cannot hold apart or at all,
or more than 10,000 files or 64 MiB is refused with L0708 when it is
fetched, and with L0707 when a build finds it, so every tree a lock holds
checks out on every host.

Fetched trees are kept in the user's cache (D6393): `LANDIN_CACHE` when it
is set; otherwise `~/Library/Caches/landin` on macOS and
`$XDG_CACHE_HOME/landin` or `~/.cache/landin` on Linux and FreeBSD. On
Windows `refine` runs in WSL, a Linux program there, and uses WSL's
`~/.cache/landin`; a `refine` built for Windows would use
`%LOCALAPPDATA%\landin\cache`.

`refine fetch --vendor` also writes the project's `vendor/`: each locked
tree in `vendor/HOST/OWNER/NAME` and a file `vendor/locked`, a line that
says refine fetch wrote the directory and then a copy of the lock. Commit
`vendor/` and a build needs neither the network nor a cache (D6397). The
new `vendor/` and lock are written in the project's `.landin/`, which one
fetch at a time holds from before it reads the lock until it is done, and
renamed into place, `vendor/` first; a fetch
that fails puts back what it renamed, leaving both as they were, and
nothing is written through a link. Later fetches keep such a `vendor/` up
to date. A `vendor/` without `vendor/locked` is the project's own: no
build reads it, no fetch changes it, and `--vendor` refuses to write over
it. A `vendor/locked` that does not open with refine's line is refused,
so it lets no fetch replace `vendor/`. A `needs` path, or its `landin.package`,
that lies in the project's `vendor/` or `.landin/` or passes through them
on its way, by a link or a `..`, or through a name refine cannot inspect,
is refused, and so is a project whose own
`landin.package` does. A build reads `vendor/` when it holds
`vendor/locked` and the cache otherwise, and verifies each tree's SHA-256
against the lock before it reads it (D6395).

`refine fetch --check` changes nothing and exits 1, with L0706 or L0707,
when the lock is not what `refine fetch` would write from the manifests,
a locked tree is missing or changed, or `vendor/` holds what the lock
does not; with `--vendor` it also requires `vendor/locked`. `--check` and
`--update` are not given together. Git runs with a fixed environment
that keeps its own configuration, credentials and proxies, never prompts,
and runs no hook (D6394). A refusal says what to run: a missing,
out-of-date or changed tree is L0707, a lock out of its form L0706, and a
fetch that failed L0708 with Git's own words.

## Starting and changing a project

Three built-in commands write and read the manifests for you; [Starting
a project](starting.md) walks through them.

`refine init OWNER/NAME [DIR]` starts a package in DIR, or the working
directory, making DIR when its parent is there (D6398). It writes
`landin.package`, a module `greeting/` with a test in
`greeting_test.ldn`, and for a program, the default, a program NAME whose
entry module is `cmd/NAME`; `--kind=library` writes no program. It
writes only names that are not there: when one of its files, the
directories they go in or the project's `.landin/` is taken, by a file or
a link, it names them all and writes nothing. The files are staged in
`.landin/init/` and moved into place by a hard link, which replaces
nothing, so a filesystem without hard links, as FAT is, is refused; a
failure takes back the files it made and, while they are empty, the
directories, and nothing else. A name either of whose segments is a reserved word is refused, as
is a program NAME over 64 bytes.

`refine add ../DIR` and `refine add HOST/OWNER/NAME [VERSION]` add a
`needs` line to the `landin.package` of the working directory, or of
`--project=DIR`, and fetch as `refine fetch` does, so `landin.lock` and a
`vendor/` it wrote hold the new package (D6399). A path is relative to
the package's directory; a remote package named without a version is
needed at its newest release. A remote package already needed takes the
version given in place of its own. Every other byte of the file is kept,
comments, layout and line endings included: the line goes after the last
`needs` line, spaced as it is, or after the last statement before the
first profile. The new text is staged in `.landin/` and renamed over the
file, so nothing is written through a link, and a link is refused; when
the fetch fails, the old text is renamed back, and the manifest, the lock
and `vendor/` are as they were. A manifest edited while the fetch ran
keeps the edit, and its text from before stays in
`.landin/landin.package.old` until you remove it.

`refine tree [DIR]` reads the project as `refine build` does, from its
lock and offline, and prints its package, then under each package the
packages its `needs` lines reach, each with the line as written (D6400):

```text
demo/app  .
|-- demo/util  ../util
|-- demo/greet  example.com/demo/greet v1.0.0
|   `-- demo/words  example.com/demo/words v1.1.0
`-- demo/words  example.com/demo/words v1.0.0 (locked v1.1.0) (shown above)
```

`(locked VERSION)` says the lock chose a higher version than the line
asks, `(instead ...)` that the project's `instead` line stood in, `(shown
above)` that the package's needs were printed already, and `(cycle)` that
a package needs one it was reached through.

## Documenting a project

`refine doc [options] [DIR]` writes a project's documentation as static
HTML into `DIR/.landin/doc/` (D6401). DIR, or the working directory,
holds the project's `landin.package`. The command reads the project as
`refine build` does, from `landin.lock` and offline: it never fetches, so
run `refine fetch` first for remote packages. It checks every module of
the project's own package and of every package its `needs` lines reach,
local or fetched, as `refine build` checks a library's modules, and then
writes the pages and says how many:

```text
documented 4 packages and 5 modules in 10 pages: .landin/doc/index.html
```

`index.html` lists the packages. Each package has a page at its name,
`.landin/doc/me/hello/index.html`, and each module a page at its import
path, `.landin/doc/me/hello/greeting/index.html`. The one stylesheet is
`style.css`. The pages hold no JavaScript and fetch nothing from the
network, they take light or dark colours from the reader's system
setting, and the same project gives the same bytes on every host. Each
run writes a fresh set of pages, so a module that was removed has no
page left. While it writes them it holds the project's `.landin/` as
`refine fetch` and `refine add` do, so it waits for one of them that is
writing there.

A package's page gives its kind, its licence, where it was fetched from
when it is a remote package, the packages it needs, each a link, and its
modules (D6402). The declarations of the module in the package's own top
directory are on the package's page.

A module's page lists each `public` declaration, a routine, type,
concept, atom or binding, in the order of the file names and then of the
source. A declaration that is not `public` is not shown. The page begins
with an index: each name with the first paragraph of its doc comment. A
section for each declaration follows, with the declaration as written,
its `---` doc comment, and the file and line it is in. A routine is
shown as its header without its body, a binding as its first line, and a
type or concept whole.

A `fixed if` declaration is documented as the options choose it. The
root package's options and the settings of the `--profile=NAME` profile
apply, as in `refine build`, and an option given on the command line
replaces them. `refine doc` accepts `refine build`'s options, among them
`--target`, `--option=NAME=VALUE`, `--profile` and the warning options.
A needed package's modules take every option but `--option`, which names
the root package's build options, so they are documented with their own
option defaults (D6401).

The text of a doc comment is read as a small part of Markdown (D6402):

| written | shown as |
| --- | --- |
| lines separated by an empty `---` line | paragraphs |
| lines beginning `- ` or `* ` | the items of a list |
| lines between two ```` ``` ```` lines | code |
| text in backticks | code |

Anything else is plain text, and HTML in a comment is shown as text.

A doc reference is a name in backticks inside square brackets (D6403).
It becomes a link to the section or page that documents what it names.
There are three forms:

| form | names |
| --- | --- |
| ``[`name`]`` | what the declaration's own file means by `name` in code: a declaration of its module, or a module the file imports |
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

A reference to a declaration of the library, `core/...` or `hosted/...`,
is checked and shown as code without a link. A name in backticks without
the brackets is shown as code and never checked.

A reference that names nothing, that names a declaration that is not
public, or that is in none of the three forms is error L0709, which
points at the reference in the source. So is a reference to a declaration
the page it links to does not show: a module's page is made from its own
package's check, with that package's options and roots, so a `fixed if`
branch the root package's options choose in a needed package, or a file an
extra `--root` answers an import with, has no section to link to.

```text
error[L0709]: the doc reference [`whisper`] in loudness's doc comment names nothing: me/util/greeting declares no whisper, and its file imports nothing as whisper
  --> ../util/greeting/shout.ldn:1:9
```

Then nothing is written, and the pages of the previous run stay as they
were (D6401).

## An example

A complete `refine-hello`. Save it as `refine-hello` in a directory on
`PATH` and make it executable.

```sh
#!/bin/sh
case "$1" in
--describe)
    printf '%s\n' '{"format":"landin-command-1","name":"hello","summary":"Greet someone","codes":["HELLO"]}'
    ;;
--help)
    printf 'usage: refine hello [NAME]\n'
    ;;
--complete)
    printf 'world\nlandin\n'
    ;;
explain)
    case "$2" in
    HELLO1)
        printf 'HELLO1: hello was given more than one name.\n'
        ;;
    *)
        printf 'unknown code: %s\n' "$2" >&2
        exit 2
        ;;
    esac
    ;;
*)
    if [ "$#" -gt 1 ]; then
        printf 'error[HELLO1]: hello takes one name\n' >&2
        exit 1
    fi
    printf 'hello, %s\n' "${1-world}"
    ;;
esac
```

It offers the same two candidates whatever has been typed; a real tool
would filter them by the last word. It does not call the compiler, so it
does not read `LANDIN_REFINE`.

```text
$ refine help hello
usage: refine hello [NAME]
$ refine hello Ada
hello, Ada
$ refine explain HELLO1
HELLO1 is explained by refine-hello at /home/you/bin/refine-hello, not by Landin
HELLO1: hello was given more than one name.
```
