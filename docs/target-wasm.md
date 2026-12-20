# WebAssembly

`refine` builds WebAssembly modules for three targets: `wasm32`, a
module with no imports for any engine to call; `wasm32-wasi`, a command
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
| `wasm32` | `core`, `numeric` and `strings` | `hosted` modules: they are refused, as on firmware | any engine; tested on Wasmtime and Node |
| `wasm32-wasi` | those, and `hosted/system`, `hosted/blocking` and `hosted/heap`: arguments, environment, the standard streams, files under preopened directories, entropy and clocks | sockets, subprocesses, threads, events or stack switching; permission bits or terminal dimensions | Wasmtime |
| `wasm32-browser` | `core`, `numeric` and `strings`; `hosted/events` for the standard streams and timers, `hosted/thread` on Workers over shared memory, and `core/fibre`, whose stack switches use JavaScript Promise Integration (JSPI) | filesystem or network access; `hosted/blocking` | a page served with cross-origin isolation, or Node 24 |

No target has a debugger: `refine targets` lists each with `debug:
none`. Each has one CPU feature level, `wasm32`.

## A first module: wasm32

A `wasm32` module exports `landin_main` when the program has a `public
main` returning an `i32`. The engine calls it with no arguments and gets
that status back:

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

`wasmtime sum.wasm` without `--invoke` runs nothing and exits 0, since
the module is not a command. A program that imports a `hosted` module,
such as [the README's first program](../README.md#your-first-program), is
refused for `wasm32` with L0015, "module unavailable for target"; build
it for `wasm32-wasi` instead. The module also exports `memory` and
`__heap_base`, which [Freestanding
WebAssembly](#freestanding-webassembly) describes.

## A first command: wasm32-wasi

A WASI command runs from its `_start`, which calls `main` and passes its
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

Without a preopened directory the open fails, and the program reports
its own status 1. With the current directory preopened it reads the
file:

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

Node 24 needs `--experimental-wasm-jspi` for JSPI. Without it, the
bridge stops at the first call that may suspend:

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
page must be cross-origin isolated: served over HTTPS or from loopback
with `Cross-Origin-Opener-Policy: same-origin` and
`Cross-Origin-Embedder-Policy: require-corp`, which shared memory needs.
Served without those headers, `run` refuses at once with `Error:
wasm32-browser requires cross-origin isolation (COOP and COEP)`. The
browser also needs module Workers, shared memory, Wasm atomics and JSPI.

A browser program has two stack limits. A fibre's frames go on the
slice its caller supplies, and running out of it traps
`stack_exhausted`. The engine's own call stack is separate, and the
slice does not bound it: running out of that ends the whole run as a
host failure, with no Landin panic handler, even when the slice has room
left. [Browser execution](../spec-targets.md#browser-execution) states
both.

## How the project tests these targets

The gate's `wasm` job builds each test program with the debug and
release compilers on Linux x86-64, Ubuntu 24.04, and runs:

| runner | programs | on |
| --- | --- | --- |
| `compiler/tests/wasm.py` | the freestanding runtime corpus | Wasmtime's Python package and Node |
| `compiler/tests/wasi.py` | the hosted runtime corpus as WASI commands, and probes of preopened directories, files, providers and memory growth | Wasmtime's Python package |
| `compiler/tests/browser.py` | atomics, threads, fibres, Worker reuse, nested and failed starts, requests, delayed input and both kinds of stack exhaustion, after four refusals of foreign imports | Node and headless Chromium |

Each runner first compares the two compilers' modules byte for byte.
`browser.py` serves each Chromium run an isolated loopback page with the
cross-origin headers and keeps its log as the job's `wasm-browser`
artifact.

To repeat the job on Linux x86-64, install the pinned engines, Node
24.19.0, the Chrome headless shell 159.0.8154.112 and Wasmtime 51.0.0's
Python package, into a directory of your choice, then run the three
runners with one compiler or two:

```sh
python3 scripts/wasm_tools.py "$TOOLS"
export PATH="$TOOLS:$PATH" PYTHONPATH="$TOOLS"
export CHROMIUM="$TOOLS/chrome-headless-shell-linux64/chrome-headless-shell"
python3 compiler/tests/wasm.py "$REFINE" --jobs=4
python3 compiler/tests/wasi.py "$REFINE" --jobs=4
python3 compiler/tests/browser.py "$REFINE"
```

`scripts/wasm_tools.py` installs Wasmtime's Python package, which the
runners use, and not the `wasmtime` command this page's examples run.
`CHROMIUM` names any Chromium executable, and Node must be on `PATH`.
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
external linker. Instantiation installs active data segments, then a
private initializer copies repeated array elements in doubling steps.
Only the embedding calls `landin_main`, which the module exports only
when the program has its `main`.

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
`proc_exit`. The private initializer still runs only at instantiation.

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
