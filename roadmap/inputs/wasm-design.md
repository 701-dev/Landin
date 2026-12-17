# A proposed wasm32 contract

Design input for R30.20 through R30.40, measured on 2026-12-17 against
the library at `3046a0263a9a`. No Wasm target ships with this proposal.

Use one core Wasm module per whole program. Keep the provider's scheduling
decisions in Landin. On the browser target, JavaScript Promise Integration
(JSPI) can park an ordinary call chain at a switch. Reserve a Worker for
each concurrently running thread. Starting even a pair of Workers took
milliseconds here, while handing control to another ready fibre took a
fraction of a microsecond.

R30.20 owns the binary, call and memory rules and freestanding entry.
R30.30 adds the WASI entry and providers. R30.40 adds browser entry,
shared memory, switching and joining.

## What carries over from Linux

- [Joel Severin's port](https://github.com/joelseverin/linux-wasm)
  describes a NOMMU kernel and position-independent user programs.
  Landin can assign offsets once at final emission. There is no process
  loader, address-space isolation inside a memory or implicit guard page.
- [Unkernel](https://github.com/pithings/unkernel) uses JSPI for kernel
  task switches and emulates AArch64 user code. The useful boundary here
  is the suspended import. The Wasm call stack stays live, even through
  indirect calls, without a second calling convention for waiting routines.
- [LinuxOnTab 2.0](https://linuxontab.com/2.0/) runs Wasm user programs
  with a Worker per process. Landin needs the independent execution agent
  but also shared object identity. Every thread must see the same memory,
  data offsets and function indices.

## What the two hosts actually ran

Run `python3 roadmap/inputs/wasm/spike.py /path/to/chromium` with
the Python package `wasmtime==51.0.0` installed. The [driver](wasm/spike.py)
uses that wheel's private C bindings and serves the [browser probe](wasm/browser.js)
on an ephemeral loopback port with cross-origin isolation. Use ordinary
Python with assertions enabled. Both hosts consume the same two modules
assembled from the embedded WAT. The samples below used Linux x86-64,
AMD EPYC 7302, Python 3.14.7 and headless Chromium 153.0.8010.36 (V8).
The driver prints six rows per host, Wasmtime first, columns in table
order. Discard the first pair of tasks and threads on each host. Each
cell gives the median of the remaining five runs and their range.

| host | suspend/resume, µs | start two threads, ms | atomic handoff, µs |
|---|---:|---:|---:|
| Wasmtime, native equivalents | 4.702 (4.655–4.911) | 0.687 (0.612–1.145) | 6.584 (6.246–6.885) |
| Chromium, JSPI and Web Workers | 0.1975 (0.163–0.267) | 8.545 (7.610–9.515) | 5.928 (3.740–7.174) |

Two instances each run 10,000 nested calls that keep a counter live
across a void import. Divide elapsed time including instantiation and
completion by 20,000. Each browser call parks on a promise and wakes
its peer, with the last also releasing itself. The test checks the turn
and total count. No external I/O intervenes.

Those two JSPI instances have separate globals. The probe leaves the
single-instance design untested. R30.40 should first suspend two
`promising` entries in one instance with distinct shadow stacks. Alternate
resumption and check each entry's SP, limit and frame contents after
every switch, since both entries share the SP and limit globals.

Wasmtime supplies neither a JS promise API nor Web Workers.
Its [async C API](https://docs.wasmtime.dev/c-api/async_8h.html)
runs each call on a separate stack. Alternate two futures on one OS
thread, each with its own store, yielding once per import and checking
the poll count and completion. The time includes Python callbacks,
ctypes and the polling loop. Comparing the rows as engine speeds would
be misleading. A store with a pending call cannot host another such
call, so a native embedding would need distinct stores and shared
linear memory to multiplex fibres. The suspension probe uses no memory.

For threads, time creation through readiness of two fresh Workers or
two native Python threads, including per-thread instantiation of the
already compiled module. Then time release through both completion
messages or native joins, divided by 20,000 turns. Each thread takes
10,000 turns on one aligned shared word, loading, waiting on the other
value as necessary, storing and notifying in Wasm. A two-second wait
timeout traps. Check both completions and the final zero. This includes
scheduling noise and turns that needed no sleep. No browser Worker
teardown is charged. The measurements establish feasibility of the
primitives only. They exclude Landin stack bookkeeping, event delivery,
failure propagation and the complete Prototype 5 workload.

The native atomic handoff varied substantially between runs. An
independent rerun measured 0.81–6.58 µs per turn. Treat the table's
range as the spread within one run. It gives no performance bound.

## Binary and call boundary

Emit binary directly from verified IR in Ada. Buffer each function and
section before writing its length, encode integers with shortest legal
signed or unsigned LEB128 and floats by little-endian bits. Intern
signatures in deterministic first-use order over stable IR order, assign
imports before definitions in each index space, and resolve references
before writing bodies. Emit sections in validation order. Omit timestamps
and host paths. Use WAT only to inspect or test. For arbitrary control
flow, lower block arguments by parallel copies into locals and dispatch
a block number inside a loop with nested blocks and `br_table`. Straight
structured regions can later bypass dispatch. Compare bytes from clean
builds and validate and execute them independently in Wasmtime and Node.

Use little-endian 32-bit target addresses and `usize`, with layout computed
in Landin.Targets. Align scalar storage naturally up to eight bytes.
Use i32 for integers through 32 bits, bool, addresses and function slots,
i64 for 64-bit integers, f32 and f64 for their respective floats. Extend
narrow values by signedness at call boundaries and normalize bool to 0/1.
Use a fixed funcref table with slot zero empty, stable nonzero slots for
address-taken routines and signature-checked indirect calls. Keep the
table private and identical across instances. Evidence in memory names
slots, never JS objects.

Pass arguments in source order. Pass aggregate values by address of a
caller copy, references by address of the original. A slice occupies two
words, address then element count. A single scalar result returns directly.
For multiple or aggregate results prepend an i32 caller result pointer,
returning void. A fallible call always uses caller result storage for any
success values and returns i32 status, zero for success or a nonzero
failure-set ordinal mapped at the call site. Only read results on success.
Use adapters for host calls. Refuse unsupported C linkage, absolute
placement and target intrinsics during checking.

## One linear memory

Use 64 KiB pages. Reserve the low page including offset zero. Wasm can
still load it, so emit required checks explicitly. Place literals and
initializers, zero storage, then the initial thread's zeroed TLS, panic
reserve and downward growing main shadow stack, each region rounded up
to 16 bytes. Export the aligned end as `__heap_base`. Compute endpoints
in wider arithmetic and reject wrapping layouts. Fix the initial and
maximum page counts equal for the first implementation. Freestanding
programs supply their own storage. A hosted heap acquires only the
remaining interval and reports exhaustion through its usual result.

Keep SP, limit and TLS base in instance-private mutable globals. Keep
addressable locals, spills that need an address and outgoing copies in
linear memory. Preserve 16-byte alignment, save the old SP on entry
and restore it on every ordinary exit, including failure. Check space
before subtracting or writing. Charge a minimum frame even for recursive
calls with no addressable locals on prepared stacks. Reserve space for
the switch record and the largest unchecked path in the target margin.
Derive that bound from emitted code and check the library's minimum
prepared size against it before enabling fibres.

For threads, import bounded shared memory. Use passive data segments
and a single initializer before publishing readiness with an atomic
store. Subsequent instances must never replay initialization or clear
live storage. Give each thread disjoint stack, TLS and panic space from
its backing, zero TLS once per start, and retain the same TLS across
fibre switches. Lower shared atomics to naturally aligned Wasm atomics,
reject unsupported widths and recheck conditions after every wake.

## Entry and failure

- `wasm32` defines and exports memory and `landin_main() -> i32` for
  runnable images, with no ambient imports. Initialize once at entry.
  Refuse stack switching where the embedding supplies no suspension
  mechanism.
- `wasm32-wasi` exports memory and `_start() -> ()`. Use only needed
  `wasi_snapshot_preview1` imports, adapt handles, byte counts and errno
  in `platform/wasi`, and deliver exit status through `proc_exit`.
  Baseline WASI promises neither the Wasmtime async embedding nor threads.
- `wasm32-browser` runs the application on a dedicated Worker, leaving
  the page responsive. Require JSPI for switching and isolated shared
  memory, Workers and atomics for threads. Probe before launch and name
  missing features. A program needing neither can use ordinary exports.
  Validate offset and length without wrap before borrowing byte ranges.
  Copy async inputs or retain a live provider-owned buffer until delivery.
  Return expected I/O failures as status codes. The host grants opaque
  handles through the root provider and checks them on use.

### Why start with Preview 1

The first CLI needs synchronous calls over byte buffers. Preview 1
lets the freestanding emitter supply those calls as ordinary core
imports and keeps the ABI conversion in `platform/wasi`. Its cost is
dependence on a legacy interface. The alternative, WASI 0.2 (Preview 2),
provides typed WIT interfaces and composable commands but requires
Component Model packaging and Canonical ABI bindings or a
[Preview 1 adapter](https://component-model.bytecodealliance.org/reference/faq.html).
Keep that packaging outside the first CLI so its tests can run the
emitted module directly.

### Why require JSPI for browser fibres

JSPI ships in V8 ([Chrome 137](https://developer.chrome.com/release-notes/137)),
SpiderMonkey ([Firefox 153](https://developer.mozilla.org/en-US/docs/Mozilla/Firefox/Releases/153))
and JavaScriptCore ([Safari 27](https://webkit.org/blog/18325/webkit-features-for-safari-27-0/)).
Check for both `WebAssembly.Suspending` and `WebAssembly.promising` in
the application Worker. If either is absent, refuse fibre programs
before entry and report the missing API. There is no automatic fallback.
JSPI preserves ordinary calls across a switch. Supporting older browsers
would require another strategy, such as lowering every potentially
suspending call chain to explicit continuations. That would also change
which frames the caller's backing must hold, the resource question in
[Q-1290](../questions/Q-1290.md).

### Terminal failures

Preserve [1960] at the failing operation. Check bounds, integer overflow,
division and conversions before a native instruction could wrap, trap
without the selected handler or produce a different value. On a Landin
trap pass kind and site to the selected terminal panic path, using
reserved reporting space for stack exhaustion. End in `unreachable`.
No cleanup, resumption or translation to a declared failure. A host
exception, an engine stack overflow or an unexpected Wasm trap poisons
the execution. Stop dispatch, terminate sibling Workers and discard the
instance group. [Q-1290](../questions/Q-1290.md) asks whether to accept
the separate engine stack limit. JSPI cannot enforce it from the caller's
slice.

## Switching and joining

For [1995], prepare a context at the aligned top of the supplied slice
with saved SP, limit, entry slot and argument. Trap if it and the margin
do not fit. Its offset is the resume word. At a switch, evaluate once in
order, spill, store the leaving context offset through `save` and call
`landin.switch(from, to)` as a suspending import. Treat the switch as a
full memory boundary. On return restore SP and limit and reload shared
state. No unrelated import yields implicitly.

The Worker keeps a resolver per parked context. Register the leaving
resolver before queuing the destination. On first entry invoke a
`WebAssembly.promising` trampoline with the prepared offset. On re-entry
install the destination globals before resolving its promise. Dispatch
only one runnable continuation at a time, on its original Worker. Keep
the provider's choice of destination, including the return to entry zero
when a task ends. Retire a finished task's final parked continuation
before reusing its backing, dropping host references and invalidating
late events by generation. Use a distinct terminal transfer in the
provider adapter so a final switch cannot be mistaken for a yield.
When idle, let `hosted/events` park on the next completion and return
control to the event loop. An endless chain of ready microtasks would
starve I/O.

For `hosted/thread`, reserve a ready Worker before publishing admission.
Copy task state into the caller's backing and publish its record offset
with atomic ordering. A failed start must leave the slot reusable and
report the provider's start error. Enter via a Wasm adapter in place of
the native C thread entry. Each Worker can run its own fibre group.
Preserve the first failure claim and use an atomic completion word per
slot. Join every admitted task before reading failure data or releasing
backing. Signal only after the Worker has ceased all access to the slot.
A blocking join on the application Worker must be able to finish by
shared words alone, without processing a message on that same Worker.
Keep Worker creation and fatal error supervision on a responsive host.
Test immediate completion, failed admission, slot reuse, concurrent
failure, nested waits and stack exhaustion alongside Prototype 5.
