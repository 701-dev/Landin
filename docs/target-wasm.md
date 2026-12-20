# WebAssembly

`refine` builds WebAssembly modules for three targets: `wasm32`, a
module with no imports for an engine to call; `wasm32-wasi`, a command
for a WASI Preview 1 runtime such as Wasmtime; and `wasm32-browser`, a
module that a JavaScript bridge runs on Workers in a web page or in
Node. `refine` writes the module itself, so no linker or other tool is
needed to build one. [The manual's table](refine.md#webassembly) helps
you choose between them.

This page says what a program can use on each target, runs a first
program on each, and says how the project tests them. The contracts the
compiler keeps, for the reader who embeds a module or works on the
compiler, follow from [How the compiler builds a
module](#how-the-compiler-builds-a-module).

## What works

All three use 32-bit linear memory and run the same language. What
differs is what the host gives a program, and so which library modules
it can import:

| target | a program can use | it has no | runs under |
| --- | --- | --- | --- |
| `wasm32` | `core`, `numeric` and `strings` | `hosted` modules: they are refused, as on firmware | an engine with the features the module uses, bulk memory among them; tested on Wasmtime and Node |
| `wasm32-wasi` | those, and `hosted/system`, `hosted/blocking` and `hosted/heap`: arguments, environment, the standard streams, files under preopened directories, entropy and clocks | sockets, subprocesses, threads, events or stack switching; permission bits or terminal dimensions | Wasmtime |
| `wasm32-browser` | `core`, `numeric` and `strings`; `hosted/events` for the standard streams and timers, `hosted/thread` on Workers over shared memory, and `core/fibre`, whose stack switches use JavaScript Promise Integration (JSPI) | filesystem or network access; `hosted/blocking` | a page served with cross-origin isolation, or Node 24 |

None gives a debugger source information: `refine targets` lists each
with `debug: none`, and `--debug=none` is the only mode they accept. Each
has one CPU feature level, `wasm32`.

## A first module: wasm32

A `wasm32` module exports `landin_main` when the entry module, the
source named on the command line, has [1970]'s entry `public main: () ->
(code: i32) =`, which declares no failures; a `main` in an imported
module does not count. The engine calls `landin_main` with no arguments
and gets that status back:

```landin
--- The sum of the squares of 1 to `last`.
sum_of_squares: (last: i32) -> (sum: i32) =
    sum = 0
    for n in 1..last do
        sum += n * n
    end for
end sum_of_squares

public main: () -> (code: i32) =
    code = sum_of_squares(10)
end main
```

Build it, then call `landin_main` from Wasmtime or from Node:

```text
$ refine compile --target=wasm32 sum.ldn -o sum.wasm
$ wasmtime --invoke landin_main sum.wasm
warning: using `--invoke` with a function that returns values is experimental and may break in the future
385
$ node -e 'const fs = require("node:fs"); const m = new WebAssembly.Module(fs.readFileSync("sum.wasm")); console.log(new WebAssembly.Instance(m).exports.landin_main())'
385
```

`wasmtime sum.wasm` without `--invoke` calls no export and exits 0,
since the module is not a command; instantiating it still sets up its
memory. A program that imports a `hosted` module,
such as [the README's first program](../README.md#your-first-program), is
refused for `wasm32` with L0015, "module unavailable for target"; build
it for `wasm32-wasi` instead. The module also exports `memory` and
`__heap_base`, which [Freestanding
WebAssembly](#freestanding-webassembly) describes.

## A first command: wasm32-wasi

When the entry module has the same entry, a WASI command exports
`_start`, which the runtime calls once; it calls `main` and passes its
status to the runtime as the exit status. [The README's first
program](../README.md#your-first-program) builds unchanged:

```text
$ refine compile --target=wasm32-wasi hello.ldn -o hello.wasm
$ wasmtime hello.wasm
Hello, world!
```

The runtime gives the command the standard streams and the arguments
after the module's name. A file is reachable only under a directory the
runtime preopens for it: Wasmtime's `--dir=DIR` grants one. This program
copies the file its first argument names to standard output:

```landin
import core/io
import hosted/blocking

--- Copy the file named by the first argument to standard output.
show: () -> (code: i32) ! ... =
    host := blocking.new()
    name := try io.argument(host, 0)
    opened := try io.open_read(host, name)
    mut room: [4096]u8 = zeroed
    loop do
        got := try io.read(host, opened, room[0..<4096])
        break when got == 0
        try io.write(host, io.out(host), room[0..<got])
    end loop
    try io.close(host, opened)
    code = 0
end show

public main: () -> (code: i32) =
    code = show() else 1
end main
```

With a file `notes.txt` in the current directory holding the two lines
`one` and `two`: without a preopened directory the open fails, and the
program reports its own status 1; with the current directory preopened
it reads the file:

```text
$ refine compile --target=wasm32-wasi show.ldn -o show.wasm
$ wasmtime show.wasm notes.txt
$ echo $?
1
$ wasmtime --dir=. show.wasm notes.txt
one
two
```

The status passes all 32 bits. Wasmtime 51 refuses an unsigned status of
126 or more, so a command that reports its status there keeps it
between 0 and 125.

## A first browser program: wasm32-browser

A browser module runs on a Worker that the JavaScript bridge in the
repository's [`runtime/browser`](../runtime/browser) directory starts.
The bridge is not in a release archive: copy `runtime/browser` from a
clone of the repository, or from its source archive, and serve it beside
the module.

The program reaches the standard streams through `hosted/events`, whose
`events.over` needs a table of at least two fibre entries.
`hosted/blocking` is not available here. This program greets whoever
standard input names:

```landin
import core/io
import hosted/events

--- Greet whoever standard input names.
greet: (host: events.host) -> none ! ... =
    mut name: [64]u8 = zeroed
    got := try io.read(host, io.input(host), name)
    try io.write(host, io.out(host), "Hello, ")
    try io.write(host, io.out(host), name[0..<got])
end greet

public main: () -> (code: i32) =
    code = 1
    mut state: events.space = zeroed
    mut fibres: [2]usize = zeroed
    host := events.over(state, fibres) else (problem)
        _ = problem
        return
    end
    greet(host) else (problem)
        _ = problem
        return
    end
    code = 0
end main
```

To run it in Node, save this beside the module and the `runtime`
directory as `run.mjs`:

```js
import { readFile } from "node:fs/promises"
import { run } from "./runtime/browser/host.mjs"

const moduleBytes = await readFile("./greet.wasm")
const input = new TextEncoder().encode("Ada\n")
const { status, output } = await run(new Uint8Array(moduleBytes), { input })
console.log(status, new TextDecoder().decode(output))
```

This module imports the bridge's blocking `read`, an operation that may
suspend, so it needs JSPI. The bridge checks a module's imports before
it instantiates it: a module that imports a fibre's switch, a blocking
`read`, `delay`, a thread's `start` or `join` needs JSPI even if no call
ever suspends, and one that imports only the synchronous `try_read` and
the other imports does not. Node 24.19.0, the version the project tests,
gives JSPI only with `--experimental-wasm-jspi`; a Node whose
`WebAssembly.promising` is already a function needs no flag. Without
JSPI the bridge refuses the module before running it:

```text
$ refine compile --target=wasm32-browser greet.ldn -o greet.wasm
$ node --experimental-wasm-jspi run.mjs
0 Hello, Ada

$ node run.mjs
...
Error: Error: landin.read requires WebAssembly.Suspending and WebAssembly.promising
```

In a browser, the same `run` call goes in a JavaScript module on the
page, as [the manual's recipe](refine.md#browser-webassembly) shows. The
page must be cross-origin isolated, which shared memory needs: the
project's tests serve it from loopback with
`Cross-Origin-Opener-Policy: same-origin` and
`Cross-Origin-Embedder-Policy: require-corp`, and HTTPS with the same
two headers serves it isolated too. On a page that is not isolated,
`run` refuses at once with `Error: wasm32-browser requires cross-origin
isolation (COOP and COEP)`. The browser also needs module Workers,
shared memory, Wasm atomics and, for a module like this one, JSPI.

A browser program has two stack limits. A fibre's frames go on the
slice its caller supplies, and running out of it traps
`stack_exhausted`. The engine's own call stack is separate, and the
slice does not bound it: running out of that ends the whole run as a
host failure, and no Landin panic handler is guaranteed to run, even
when the slice has room left. [Browser execution](../spec-targets.md#browser-execution) states
both.

## How the project tests these targets

The gate's `wasm` job runs on Linux x86-64, Ubuntu 24.04, whenever a
gate runs the software lanes without reusing an earlier pass or keeping
an earlier `wasm` result. It takes the debug and the release compiler
and runs three runners:

| runner | programs | on |
| --- | --- | --- |
| `compiler/tests/wasm.py` | a selection of the freestanding runtime corpus, adapted where a case needs it, with the refusals the target should give, the cases that need page protection left out, and extra probes of the module boundary | Wasmtime's Python package and Node |
| `compiler/tests/wasi.py` | the hosted runtime corpus as WASI commands, with cases adapted or left out where WASI lacks what they use, each module's imports checked, and probes of preopened directories, files, providers and memory growth | Wasmtime's Python package |
| `compiler/tests/browser.py` | four refusals of foreign imports for each compiler, then atomics, threads, fibres, Worker reuse, nested and failed starts, requests, delayed input and both kinds of stack exhaustion | Node and headless Chromium |

Each runner builds every module with both compilers, compares the
modules byte for byte, and runs the one that both produced. `browser.py`
serves each Chromium run an isolated loopback page with the
cross-origin headers; the job pipes its output to `browser.log`, which it
keeps as the `wasm-browser` artifact. Before the browser runner, on an
Ubuntu that restricts unprivileged user namespaces, the job lets the
pinned Chromium's sandbox create them.

To repeat the job on Linux x86-64, run these from the repository's root.
`TOOLS` is an absolute directory of your choice, into which
`scripts/wasm_tools.py` installs the pinned engines, Node 24.19.0, the
Chrome headless shell 159.0.8154.112 and Wasmtime 51.0.0's Python
package; `DEBUG` and `RELEASE` are absolute paths of the two compilers,
or name one compiler alone to run without the comparison:

```sh
python3 scripts/wasm_tools.py "$TOOLS"
export PATH="$TOOLS:$PATH" PYTHONPATH="$TOOLS"
export CHROMIUM="$TOOLS/chrome-headless-shell-linux64/chrome-headless-shell"
python3 compiler/tests/wasm.py "$DEBUG" "$RELEASE" --jobs=4
python3 compiler/tests/wasi.py "$DEBUG" "$RELEASE" --jobs=4
python3 compiler/tests/browser.py "$DEBUG" "$RELEASE"
```

Run `python3 compiler/tests/browser.py REFINE` with Node and Chromium on
the path. Set `CHROMIUM` to an alternate Chromium executable; without it
the runner starts `chromium` from the path. Pass a second compiler after
the first to compare their modules byte for byte before executing them.
The runner serves an isolated loopback page for each headless run and
checks the same program in Node.

`scripts/wasm_tools.py` installs Wasmtime's Python package, which the
runners use, and not the `wasmtime` command this page's examples run.
The job's own invocations are in `.github/workflows/gate.yml`.

## How the compiler builds a module

The sections from here on are the contracts the compiler keeps, for an
embedding and for work on the compiler. [Freestanding
WebAssembly](../spec-targets.md#freestanding-webassembly), [WASI
commands](../spec-targets.md#wasi-commands) and [Browser
execution](../spec-targets.md#browser-execution) in `spec-targets.md`
state the rules they implement.

### Freestanding WebAssembly

`Landin.Backend.Wasm` emits the [core module](../spec-targets.md#freestanding-webassembly)
in memory. The driver publishes that buffer through the same platform
interface it uses for other artifacts. There is no assembly file or
external linker. Instantiation installs active data segments, then,
when repeated array data needs expansion, a private initializer copies
it in doubling steps. Only the embedding calls
`landin_main`, which the module exports only when the entry module has
[1970]'s entry.

A pointer, a routine slot and an integer through 32 bits each use an i32.
Wider integers use i64. Floating values keep their width. A slice in memory
holds two words. An aggregate argument travels by address of a caller copy,
a reference by address of its original. One scalar result returns directly.
For multiple results or an aggregate the first parameter points to caller
storage. A fallible call uses that storage for success values and returns
an i32 status, zero on success or the failure ordinal.

A routine with only forward edges branches directly to its basic blocks.
A back edge calls for a loop and `br_table`, with the program counter in
a local. The compiler reuses locals of the same type when their values
are no longer live. A local holds the frame pointer. The shadow stack
resides in private linear memory. Atomic operations on it have no other
thread to synchronize with. An indirect call checks a private table slot
against the interned signature. Slot zero is empty.

### WASI commands

For [WASI](../spec-targets.md#wasi-commands) the same emitter numbers
imported functions before local definitions. The checker verifies each
external name and signature against the Preview 1 operations exposed
by `platform/wasi`. Memory size and growth become local functions
containing the corresponding instructions. A command with an entry
exports `_start`, which calls the Landin entry and passes its result to
`proc_exit`. The private initializer, where there is one, still runs
only at instantiation.

### Browser Workers

The [browser target](../spec-targets.md#browser-execution) imports shared
memory. Only the application Worker copies the passive data segments
and expands repeated initializers. A thread starts on its prepared
stack with a private instance of the same module. Its table has the same
slot numbers and its globals select its own thread storage and panic stack.

The bridge in `runtime/browser` supervises the Workers. A Worker records
the shadow pointer and limit of each parked fibre. The round chooses
the next fibre and the Worker schedules that transfer through a message
channel, allowing timers and I/O to make progress between turns.
The last transfer drops the continuation. A thread's join waits for the
supervisor to acknowledge completion before the caller reuses its slot.
