# The Landin target contracts

> **You probably do not want to read this either.** It is the normative
> companion of [the specification](spec.md): what the language's rules
> leave to the selected target, its C ABI and the toolchain. Come here from
> the paragraph of `spec.md` that sent you.

`spec.md` says what a Landin program means on every target. This document says
what differs by target and what the compiler and its tools owe a program at its
edges: link names and exports, the C ABIs, the binding generator, hosted start-up,
the firmware image, inline assembly's registers and text, placement, and where
stacks and thread storage live. It is normative as `spec.md` is, and it describes
the compiler as it is today.

Each section continues one or more numbered paragraphs of `spec.md` and names
them. A citation of that paragraph, in a diagnostic, a fixture or another
document, covers its continuation here; the number is defined in `spec.md` alone,
and `refine explain 1975` prints the paragraph there. A number in brackets below
is a paragraph of `spec.md` or `tour.md`. `D257` names a decision under
`docs/decisions/`, cited here beside the sentence it decided, and `L0347` a
diagnostic code that [`docs/diagnostics.md`](docs/diagnostics.md) explains.

[`docs/targets.md`](docs/targets.md) describes how the compiler's packages
implement these contracts, and [`docs/target-matrix.md`](docs/target-matrix.md)
which targets exist; both are derived and neither decides anything.

## LINK NAMES AND EXPORTS

This section continues [1975]: what a link name becomes on each platform, which of
a program's symbols other objects can see, and what two items that want one
spelling are called.

The name is a logical external identity, before the platform's symbol prefix: ELF
uses it unchanged; Darwin prepends one underscore, including when the logical name
already begins with an underscore. Thus `foreign_name` maps to `_foreign_name` and
`_foreign_name` maps to `__foreign_name` on Darwin. This applies equally to
explicit native and C link names and default external names. It does not select a
calling convention or enable a backend. Assembly quoting follows that mapping and
does not change the resulting object symbol. Compatible bodyless C declarations
may share a symbol with each other or with one definition; incompatible signatures
and multiple definitions are refused. C imports and public C definitions default
to their declared spelling. A private C definition without an override uses
collision-safe internal naming.

`public` is not an export (D415). The global symbols of a program, the names the
linker resolves against the C library and every other object, are its hosted or
firmware entry; its C imports and public C definitions under their declared
spelling; every routine and module datum with a link name, public or not, which is
how data is exported deliberately (D416); every public definition in a machine
convention, platform/linux's `_landin_start` among them; and every Cortex-M
routine or datum with [1640]'s section, alignment, vector or `keep`. Every other
routine and datum, public or private, is a symbol local to the image under its own
name: no C library or linked object can collide with it or be replaced by it, and
a debugger, a backtrace and the symbol table name it as the source does. A C
import's spelling is never checked against the selected C library's: nothing but
an export can meet it. Exports meet each other, and a public definition in a
machine convention with no link name is held under its own spelling to the rule a
link name is: no other export may have it (L0347, D770).

Within one program two items can still want one spelling: two modules' routines
named `reset`, or a routine beside a C import of its own name, since an assembly
reference to that name would reach the local definition. Each such item that is
not an export takes its qualified spelling (D417): its module's logical path with
every `/` replaced by `.`, or `main` for the entry module, then `.` and its name,
so `core/arena`'s `reset` is `core.arena.release` and an entry-module `read`
beside C's is `main.read`. An export keeps its spelling and never yields. An
identifier cannot hold `.`, so only an explicit link name can hold a qualified
spelling as well; then, and for every instance of one generic routine after the
first, the item takes the first of the qualified spelling followed by `.1`, `.2`
and so on that no other item holds, in item order. The qualified spelling is a
function of the declaration alone. Whether an item needs it depends on what else
the program holds, and an instance's number on which instances it holds.

## THE SELECTED C ABIS

On every target, `u128` and `i128` [1870] are internal to Landin. A C
parameter, result, variadic argument or field of a `layout(c)` or
`layout(c, packed)` record cannot carry one by value, even inside an
array. Landin alignment follows `u64` even where a C extension would
give a 16-byte integer stricter alignment.

This section continues [1975]: the C ABI of each target, the facts and aliases
that name it, and how each transports a C signature's values.

A C function type applied to one `usize`, written in place or through an alias,
`adder(address)`, makes a C function value of the code at that address, as a
loader's symbol lookup gives one. Nothing can check that code of that signature is
there: that is the program's, as it is a C cast's. The bits are unchanged; zero,
the address of no code, traps where the value is made, inside `unchecked` too, and
a known zero is refused with L0335. The address carries no origin [0810], so the
value is not held to the life of the object it was found in, and a `from` clause
cannot name one for it, because a function value holds no reference (L0339). Only
the C convention is made so: a native Landin function type applied to an address
is refused with L0301, since code outside the program is reached only through its
C entry points, and so are an integer of another type and a pointer, which
`usize(p)` converts first. The way back is `usize(f)` (D1343): a C function value,
written as a declared `extern(c)` function or kept in a binding of a C function
type, converts to the address of its code, the word C keeps for that function
pointer, with its bits unchanged and no origin. Only a C function value converts,
and only to `usize`; a function value in Landin's own convention, or the
conversion to another integer type, is L0301, and the address of an interrupt or
naked function is no C function's either.

The selected hosted ABIs are Linux and FreeBSD x86-64 SysV AMD64 LP64, Darwin
arm64 AAPCS64 with Apple's platform differences, both conventions with signed
plain C `char`, and Linux and FreeBSD arm64's standard AAPCS64 LP64, whose plain
`char` is unsigned, and RV64 Linux LP64D, also with unsigned plain `char`, and
Windows x86-64's x64 convention and Windows arm64's variant of AAPCS64, LLP64
with a 32-bit `long` and a signed plain `char` (D2190, D2347). Cortex-M
firmware's C ABI is AAPCS32 (D920), ILP32 with an unsigned plain `char`, at the
base PCS or, with a description's float unit, the VFP variant (D616). RV32
firmware's C ABI is soft-float `ilp32` (D677, D6320). ESP32 and ESP32-S3 use
Xtensa windowed ILP32 (D903, D6321). Both RV32 and Xtensa have an unsigned
plain `char`. `compiler.c_sysv_lp64`, `compiler.c_darwin_lp64`,
`compiler.c_aapcs64_lp64`, `compiler.c_riscv_lp64d`, `compiler.c_aapcs32`,
`compiler.c_riscv_ilp32`, `compiler.c_xtensa_windowed_ilp32`,
`compiler.c_win64_llp64` and `compiler.c_windows_arm64_llp64` are their respective
fixed bool configuration facts. Each is true for its own ABI alone. The fixed
bool configuration fact `compiler.c_runtime` is true when C's runtime starts
the program and its library is linked, which on Darwin and FreeBSD is always
and on Linux only for a request with `--link=libc`, and false
for every other Linux request, a check that emits nothing among them, on Windows,
which links no C runtime (D2188), on WASI and on a target with no hosted system. A source
selects C library calls by it, so a static Linux program never reaches one. The
ordinary `platform/c` aliases assert one supported fact before exposing `c_char`,
`c_schar`, `c_uchar`, `c_short`, `c_ushort`, `c_int`, `c_uint`, `c_long`,
`c_ulong`, `c_longlong`, `c_ulonglong`, `c_size`, `c_ptrdiff`, `c_float`,
`c_double` and `c_bool`. These name existing scalar identities: signed/unsigned 8,
16, 32 and 64-bit integers as appropriate, `usize`/`isize`, `f32`/`f64` and
`bool`; under the LP64 ABIs `long` and `long long` are both 64-bit, and under
AAPCS32, RV32 `ilp32`, Xtensa windowed ILP32 and Windows LLP64 `long` is 32-bit
(D921, D2190, D6320, D6321). The selected ABI determines the signedness of
plain C `char`. It is `i8` under SysV, Darwin and Windows LLP64 and `u8` under
standard AAPCS64, RISC-V LP64D, AAPCS32, RV32 `ilp32` and Xtensa windowed
ILP32. It is a numeric byte. `c_schar` is always signed and `c_uchar` is
always unsigned. A described target's ABI identity and widths do not imply
that its C boundary is implemented.
C signature, record-layout and variadic-call capabilities are selected explicitly;
neither `platform/c` nor generated bindings may infer them from LP64 alone.

A C signature is nongeneric and infallible, takes only `in` runtime parameters,
and returns at most one value. Its admitted values are the enabled integer
scalars, bool, pointers, D189's named one-atom pointer unions, f32, f64, fixed C
function values and recursively compatible nonempty `layout(c)` structs. D213
distinct identities over an admitted scalar, pointer, callback or C record have
their base's layout and transport, while retaining their own Landin signature
identity. A distinct identity does not make an excluded base admissible. Such
structs contain those leaves, nested C structs and nonempty fixed arrays of
compatible fields, with the selected C field offsets, alignment and trailing
padding. A `layout(c, packed)` record (D410) and a record whose last field is a
`[0]T` flexible array member (D413) are C records too, but a C signature takes or
returns either, or a record holding one, only through a pointer (D414). Ordinary
Landin structs, variants, slices, text and `any` do not become C records by having
a similar byte count. Arrays are fields or pointees, not by-value C array
parameters or results. Pointer permission, `escaping` and written `from` contracts
remain Landin checks; a header alone establishes none of their ownership or
retention promises.

The SysV C transport classifies actual target-byte eightbytes as INTEGER or SSE,
recursively merging fields at their offsets. In this non-vector subset an
aggregate above sixteen bytes uses MEMORY. Integer/pointer and SSE argument
register banks are independent. A register aggregate is assigned wholly or rolled
back wholly to inline stack storage when either bank is exhausted; it is not
passed as the internal Landin pointer carrier. Results use the corresponding
integer/SSE return banks, or caller storage through the hidden C result pointer,
returned again by the callee. Copies and partial eightbyte loads/stores stay
inside the actual object extent. None of this changes Landin's internal convention
or [1980]'s separate failure carrier.

Darwin uses independent x0–x7 integer/pointer and v0–v7 floating argument banks. A
homogeneous aggregate of one through four f32 or one through four f64 leaves
(including nested C records and arrays) uses consecutive floating registers. Other
aggregates through sixteen bytes use integer chunks; larger aggregates use a
pointer to a caller-owned copy. A register aggregate that cannot fit its bank goes
wholly to the stack, exhausting that bank. Fixed scalar and homogeneous floating
aggregate stack arguments have their natural size and alignment rather than a
mandatory eight-byte slot; any other aggregate on the stack occupies whole
eight-byte slots aligned to at least eight, as AAPCS64's B.5 and C.14 require. The
caller extends narrow integer arguments to at least 32 bits. Results use x0–x1 or
v0–v3; an indirect result uses caller storage addressed by x8 without consuming an
ordinary argument register. Copies stay within the object extent. Every Landin
routine preserves a frame record through x29; x18 is reserved. These physical
rules do not enter target-neutral IR or change source cleanup.

The standard AAPCS64 shares Darwin's banks, homogeneous floating aggregates,
sixteen-byte indirect bound, narrow-integer extension, results and x8. It differs
in two places. Every stack argument, scalar or aggregate, occupies its size
rounded up to whole eight-byte slots and is aligned to at least eight, as C.16
requires. An unnamed variadic argument is assigned exactly as a named one of its
promoted type would be, to the next register of its bank and to the stack only
when that bank is exhausted. x18 stays reserved there too, so one register rule
holds wherever `compiler.arch == arm64`.

RV64 Linux uses the RISC-V LP64D psABI: little-endian, 64-bit pointers, 64-bit
`long`, 32-bit `int`, 64-bit ABI floating registers and a stack kept 16-byte
aligned. Scalar alignment is natural, through sixteen bytes; C records keep
natural field placement and trailing padding. Integer and pointer arguments use
a0–a7; floating scalars use fa0–fa7 while available. A named C record flattening
to one or two floating leaves, or one floating leaf and one integer or pointer
leaf, uses the corresponding independent banks if the whole flattened value fits.
Flattening includes nested C records and arrays at their actual byte offsets. When
either required bank cannot fit, the whole value falls back to integer transport
without consuming the floating bank. Other values through sixteen bytes use one or
two integer chunks. An integer value needing two carriers can split between a7 and
the stack. Larger C records pass a pointer to a caller-owned copy. Integer scalars
narrower than 64 bits extend according to their signedness to 32 bits and then
sign-extend to 64 bits, including unsigned 32-bit values. Floating register values
narrower than 64 bits are NaN-boxed. Stack arguments occupy whole eight-byte
slots, naturally aligned to at least eight and at most sixteen. Results use the
same classification in a0–a1 or fa0–fa1. An indirect result consumes a0 as an
implicit first argument; its address need not be returned. Copies stay within the
actual object extent. Every Landin frame keeps x8 as the entry CFA, the saved
return address at CFA−8 and previous frame pointer at CFA−16. x0, x1, x2, x3, x4
and x8 are unavailable to ordinary assembly operands; integer operands use
canonical xN names, with `general` selecting caller-clobbered registers. Named
callee-saved registers are preserved; their raw ABI aliases identify those same
registers, and only caller-clobbered floating registers may be named without float
operands. C signature, C record and outgoing variadic-call capabilities are
enabled explicitly for this ABI.

Cortex-M firmware's AAPCS32 (D920) places arguments in r0–r3 in four-byte words
and then in the outgoing area, which the caller keeps eight-byte aligned. A scalar
or `layout(c)` record takes the next words that hold it; a record that does not
fit splits between the remaining registers and the area while nothing has gone to
the area yet, and once one argument is there every later one is. A value aligned
to eight, an `i64`, `u64` or `f64` or a record holding one, starts at an even
register and at an eight-byte offset of the area. The caller extends a narrow
integer argument to a word, and the callee a narrow result. A record result of up
to four bytes returns in r0, an eight-byte scalar in r0–r1, and a larger record
through a hidden address in r0, which takes the first argument register. With a
description's float unit the VFP variant (D616) passes an `f32`, an `f64` and a
record of one to four of one of them in s0–s15 instead, and returns one in s0–s3
or d0–d3. Copies stay within the actual object extent.

RV32 firmware's C ABI is the RISC-V psABI's soft-float `ilp32` (D660, D677):
little-endian, 32-bit pointers, `int` and `long`, and no floating-point registers,
so `f32` is one integer word and `f64` two. Scalar alignment is natural, an
eight-byte scalar at eight, and the stack is kept 16-byte aligned. Arguments use
a0–a7 in four-byte words: a value of up to eight bytes, scalar or C record, takes
one or two, low word first, and splits between a7 and the stack when one register
is left; a larger C record passes a pointer to a caller-owned copy, and a larger
result comes back through a hidden pointer in a0. Stack arguments occupy four-byte
words, aligned to their own alignment up to sixteen, with an indirect aggregate's
pointer slot aligned to four bytes (XLEN) while its caller-owned copy keeps the
aggregate's alignment. An unnamed eight-byte
argument takes an even register pair. Every Landin frame keeps x8 as the entry
CFA, the saved return address at CFA−4 and the previous frame pointer at CFA−8.
C signatures and `layout(c)` records are enabled for RV32 `ilp32` (D677, D6320);
variadic C calls stay disabled as on Cortex-M (D922).

Xtensa firmware's windowed ILP32 C ABI (D903, D6321) is little-endian,
with four-byte pointers, `int` and `long`, eight-byte alignment for 64-bit
scalars and a 16-byte-aligned stack. Fixed-arity C calls use CALL8 or CALLX8,
with six four-byte argument words in a10–a15 at the caller and a2–a7 at the
callee. Floating scalars use integer words. The caller extends narrow integer
arguments to a word according to their signedness, and the callee does the same
for narrow integer results. An eight-byte-aligned argument
starts at an even register or an eight-byte-aligned stack offset. When an
argument cannot fit the remaining registers, the whole argument and every
following argument go on the stack. Stack slots are rounded up to whole
four-byte words. C records are passed by value, including records that
occupy the stack. A result of up to sixteen bytes uses a2–a5 at the callee,
visible as a10–a13 at the caller. A larger result uses a caller-owned
destination addressed by a hidden first argument in a2. Copies stay within
the object extent. C objects use the windowed ABI of their selected chip.

A final `, ...` after at least one fixed parameter marks a variadic C signature.
It is not [0960]'s `! ...`. Variadic calls use only positional arguments,
including their fixed prefix, evaluated in written order. Their unnamed tail
admits scalars, pointers (including named optional unions) and fixed C callbacks,
not aggregates, arrays, slices, atoms or erased values. Outgoing direct and
indirect calls promote unnamed f32 to f64 and bool/narrow integers to C int;
untyped integer and floating literals take i32 and f64 respectively. Other
admitted tail identities remain unchanged. SysV calls supply the ABI's
SSE-register count; Darwin places every promoted unnamed argument in an eight-byte
stack slot; standard AAPCS64 assigns them as named arguments. RISC-V LP64D assigns
the promoted unnamed tail by the integer convention, including floating-point bit
patterns; after one unnamed argument goes to the stack, all subsequent unnamed
arguments go to the stack. AAPCS32, RV32 `ilp32` and Xtensa windowed ILP32
require fixed-arity C signatures (D922, D6320, D6321). Import a fixed-arity
C wrapper for a variadic C routine on those targets. Fixed arguments retain
their declared types. Variadic C function values may be stored and called
in Landin, but a C callback parameter, result or record field must have a
fixed signature. A native Landin definition
that receives varargs is refused: incoming entries require a generated C adapter
with an explicit extraction schema rather than an untyped Landin `va_list`. No
declared or inferred Landin error set, exception unwinding, or `longjmp` across
Landin frames is part of this boundary.

## BINDING GENERATION

This section continues [1975]: what `refine bindings` owes a header.

Header processing belongs to Clang, which the deterministic binding generator
`refine bindings` asks for a header's AST (D820); no compilation reads a header.
The generator contract covers declarations and C adapters for integer-backed
enums, untagged unions, bitfields, globals, thread-local access, nullable
callbacks and schema-defined incoming varargs. It does not introduce native C
union, bitfield or TLS grammar. Policy supplies missing nullability, origin,
retention and adapter choices, not handwritten replacement signatures. Nullable
callbacks require a genuine code-pointer adapter representation, never a pointer
to a function-value cell. Selected extended/x87 or 128-bit scalars, complex,
vector, atomic or volatile types, old-style or non-C-calling-convention functions,
packed, overaligned, flexible or zero-size by-value records, anonymous unaliased
declarations, unsupported arrays, unsafe, stale or missing policies, and
unsupported `va_list` forwarding receive explicit generator refusals rather than
guessed layout or a fallback ABI. Enums, unions, bitfields, globals and TLS,
nullable callbacks and bounded incoming-varargs schemas cannot be refused
wholesale as a completion shortcut. This rule states the generator's contract; it
is not a claim that its implementation or differential evidence is complete.

## FREESTANDING WEBASSEMBLY

On `wasm32` a compilation produces one core WebAssembly module (D6794).
The designated module's public entry of [1970]'s shape, when present,
is exported as `landin_main`, with no arguments and one i32 result.
There are no imports. A private start function expands repeated array
initializers when needed. Instantiation initializes the
data once. Successive calls share the instance's storage. A trap ends
execution and the embedding must discard the instance.

The other exports are `memory` and the immutable i32 global `__heap_base`.
Pointers and sizes occupy four bytes, scalars align naturally up to eight
bytes and memory is little-endian. A slice holds the address then the
count. Routine addresses are nonzero indices into a private fixed table.
Indirect calls check the signature. There is no C ABI, assembly, absolute
placement or stack switching.

Linear memory has no read-only pages. Module values declared immutable
remain immutable in Landin, but a write through a forged pointer need
not trap (D3014). Thread storage starts zeroed as required by [1996].

The first 64 KiB page is reserved. Static data, zero storage and thread
storage precede a 64 KiB panic reserve and an 8 MiB downward-growing
shadow stack. Its frames are aligned to 16 bytes. The stack check precedes
frame allocation and a normal return restores the caller's stack pointer.
The aligned end of these reservations is `__heap_base`. Memory has a fixed
page count rounded up to cover it. The engine can exhaust its own call
stack independently. A failed Landin check invokes the selected terminal
panic handler with kind and site, if present, and cannot resume.

## WASI COMMANDS

`wasm32-wasi` selects `compiler.arch == wasm32` and `compiler.os == wasi`
(D6795). The freestanding module's layout, stack and trap rules apply.
Linear memory can grow in pages of 65,536 bytes. The instance has one
thread. When the module has [1970]'s entry, the runtime calls its exported
`_start() -> ()` once. It passes the entry's result to
`wasi_snapshot_preview1.proc_exit`. The wrapper passes all 32 bits.
Wasmtime 51 rejects unsigned statuses of 126 or greater. Use 0 through
125 for a command that needs to report its status on that runtime.

`system.last_errno` and `blocking.last_errno` report Preview 1 errno
numbers on WASI. For example, ENOENT is 44 and ENAMETOOLONG is 37.
Zero means the last operation reported no errno.

There is no general C ABI. An external declaration uses `extern(c)` with
one of the exact scalar signatures and link symbols of `platform/wasi`.
The compiler maps `__wasi_NAME` to the Preview 1 import `NAME` and
`__wasm_memory_size` and `__wasm_memory_grow` to the corresponding memory
instructions. The runtime supplies the descriptors and directory rights.

## BROWSER EXECUTION

On `wasm32-browser`, `compiler.arch` is `wasm32` and `compiler.os` is
`browser` (D6796). The host runs [1970]'s `landin_main() -> i32` on a
dedicated Worker. It creates fresh shared linear memory with the minimum
page count in the module's `landin.pages` section (one little-endian u32)
and a maximum of 65,536 pages. Every instance imports the same
`landin.memory`. All use the freestanding module's
pointer and table layout. The only external routine declarations admitted
are the scalar signatures of `platform/browser`. Each `__browser_NAME`
names the import `landin.NAME`. The bridge implements `read`, `try_read`,
`write`, `now`, `delay`, `start`, `join` and `finish` in this namespace.
Each returns one i32. The three stream operations take three i32 arguments
(handle, byte offset and count). `finish` takes none. Each remaining call
takes one i32. `read`, `delay`, `start` and `join` may suspend the calling
Worker.

The module exports its imported `memory` and the immutable i32 globals
`__heap_base` and `tls_size`. The latter counts each Worker's thread storage
and 64 KiB panic reserve together. Mutable i32 globals `sp`, `limit` and
`tls` hold the shadow stack pointer, lower bound and thread storage base.
The application Worker uses their initial values and calls the exported
`init() -> ()` once before `landin_main`. Children never call `init`, so
they leave application data intact. Each child sets `tls` to the base of a
disjoint, zeroed, 16-byte aligned region of `tls_size` bytes. The exported
`enter(context: i32) -> ()` installs the prepared stack's pointer and limit
and invokes its entry with the saved argument. The entry must never return.

The compiler imports two additional operations when their respective
builtins occur. Both take two i32 words and return no value.

- `landin.prepare(base, length)` runs synchronously after the slice checks
  and before the first frame is written. The Worker discards every parked
  continuation whose saved pointer is in the supplied half-open byte range.
  Both operands are unsigned and the exclusive end can be 2³². A discarded
  continuation cannot be resumed. Disjoint stacks remain resumable.
- `landin.switch(from, to)` suspends after the leaving pointer `from` has
  been stored through `save`. The Worker parks the continuation under
  `from` with its limit and schedules `to`. After `finish` the next switch
  discards the leaving continuation instead. A terminal transfer to zero
  ends a child Worker.

For [1995], preparation takes 16 bytes at the aligned top of the supplied
slice. The limit is the slice's base. Each call checks its shadow frame
before taking space. Running out of this backing traps `stack_exhausted`.
JavaScript Promise Integration (JSPI) keeps the engine's own call stack
alive during a switch. **The caller's slice does not bound the engine
stack.** Exhaustion of that separate resource is a fatal host failure
even if space remains in the slice. An unexpected host exception or
engine trap ends the computation. The host stops the Workers and discards
the group. No Landin panic handler is guaranteed for a host failure.

A switch saves the leaving shadow pointer and suspends the call. The
Worker restores the chosen continuation's pointer and limit before it
resumes, or calls `enter` on a prepared context. A task's terminal
transfer retires its continuation. Fibres on the same Worker share
[1996]'s thread storage. Each new thread gets a fresh instance, zeroed
thread storage and a separate panic reserve. Atomic operations on shared
memory use naturally aligned, sequentially consistent Wasm atomics.
Joining a thread waits until it can no longer touch its backing.

A contended lock rechecks its atomic word after a one-millisecond timer.
Unlocking does not wake the timer. When reads and deadlines are pending
together, the event loop caps its next wait at one millisecond to retry
input. With only reads pending it can suspend until input arrives. Timer
delivery can be later than requested.

## HOSTED START AND THE HOST LIBRARY

This section continues [1970] and [1975]: how foreign failure detail reaches a
program, what runs before a hosted entry's body, and which library modules stand
between a program and its host.

Foreign failure detail is ordinary explicit state. `platform/posix` reads the
errno after a documented libc failure indication on Darwin and FreeBSD, through
`platform/libc`'s `errno_cell` before any other host call, and on Linux takes it
from the failing system call's negative result (D279); either way it reaches
`hosted/system` or a provider built over it, `hosted/blocking`, as an atom of
`posix.errno` with its number (D298). Each retains the exact terminal value in the
last-error cell the system handle names, exposed by `system.last_errno` and
`blocking.last_errno`: the process's private cell for a handle from `system.new()`
or `blocking.new()`, or a caller-declared `system.space` for one from
`system.over` or `blocking.over` (D288, D476). Safe interrupted open/read/write
attempts may retry; completed read/write progress is never replayed. Close
consumes the handle even on failure and is never blindly retried, including EINTR.
These facts neither add payloads to error atoms nor make errno a public Landin
variable.

The hosted argument root belongs to `platform/posix`, which defines the public
C-convention routine `_landin_host_initialize_arguments` with the signature
`(count: i32, escaping values: ptr ptr u8, escaping environment: ptr ptr u8) ->
none`, which C declares as `void _landin_host_initialize_arguments(int argc, char
**argv, char **envp);` under the platform symbol prefix. When a hosted entry is
selected and the program defines a C routine with that link symbol, the selected
no-argument Landin entry calls it with the actual incoming C carriers, `argc`,
`argv` and `envp`, still in the first three argument registers, before its source
body runs; a program that defines none calls nothing. Beside a hosted entry every
declaration carrying that symbol must be exactly `extern(c) (i32, ptr ptr u8, ptr
ptr u8) -> none`, whatever its `escaping` markers, or it is refused. The
environment table is retained beside the argument table without copying, a null
table meaning an empty environment, and an identical repeat must repeat all three
carriers. A C-owned startup that drives public C-convention Landin routines calls
it explicitly before `system.new()` or `blocking.new()` can mint an argument-table
capability and before starting any thread that may do so. Merely importing
`core/io` does not perform initialization, and file, stream and heap work, which
needs no argument root, may run without it. Ordinary exports and callbacks never
initialize, replace or reset this state.

The host I/O and heap constructors are public, zero-argument library routines. Any
ordinary hosted routine can call them; hosted argument services still require the
startup described here. Constructor use is not restricted to the entry point or to
a routine that received a capability argument. A routine's parameter list
therefore records supplied capabilities, not an enforced upper bound on host I/O
or allocation in its call tree [1660] [1680]. For a call tree that uses only its
supplied providers, a caller can substitute an in-memory world or bounded
allocator without changing that code. Establishing that premise requires
inspecting the called code; a signature alone cannot establish it, including for
code offered as untrusted.

The first call requires a nonnegative `argc` and non-null `argv` and retains that
exact pair as the one argument root. It allocates and copies nothing: the C owner
must keep the `argv` table and every argument it names readable for the whole
lifetime of every Landin world, view and callback derived from them. A later call
with the identical count and pointer is harmless; a negative count, null table or
attempt to replace either part of the established root traps. `system.new()` and
`blocking.new()` trap before initialization. The published user table begins at
`argv + 1`, its count is `max(argc - 1, 0)`, and indexed lookup traps on a null
entry within that count.

The compiler names no other host routine, except that a static Linux link enters
the program at `platform/linux`'s `_landin_start` (D280). The public module
`platform/libc` declares the C library beneath the hosted providers as ordinary
`extern(c)` imports: `open`, `read`, `write`, `close`, `strlen`, `malloc`, `free`,
`stat` and the calling thread's errno cell, with the constants and records whose
values differ between systems selected by `compiler.os` and the C ABI. These are
library declarations, not privileged language operations, and the compiler
reserves none of their names. On Darwin and FreeBSD, `hosted/system` and
`hosted/heap` reach the host only through them. On Linux they reach it through the
public module `platform/linux`, which declares Linux's system calls in source as
ordinary assembly blocks and owns the process entry `_landin_start` (D279); a
hosted Linux executable links statically by default, with no C runtime or library,
and `--link=libc` links C's runtime instead (D280). `hosted/system` turns
descriptors and pointer-and-length argument views into ordinary values and maps
foreseeable host failures onto declared atoms; it opens and closes files and names
the streams but reads and writes none, so it is no world (D476).
`hosted/blocking`, built over a system handle, reads and writes, and threads its
`world(provider)` concept as the authority for opening files and touching streams
[1660] [1680]. The required `world.write_some` reports counted progress for one
attempt, with no transfer on failure and no host call for an empty slice.
`io.write_text` takes an `io.writer` provider, a file and a `utf8` value and
delegates to `io.write` with the text's byte view, reporting the same
`io.io_failed`, which may follow partial output (D6302).
`world.same_file` follows path aliases and compares file identity before any
destructive output open; a missing output returns false, while failed input lookup
or other output lookup failures refuse. It assumes stable names, rather than
providing race-safe output opening. D153 states these ordinary library contracts
and their provider obligations, and D276 the boundary that replaced its
compiler-emitted bridge.

`hosted/app`'s `app.run(work, subject)` (D6301) takes a function of type
`(blocking.host, heap.heap) -> none ! Failure`, deducing the nonempty atom set
`Failure` from `work`, and calls it once with handles from `blocking.new()` and
`heap.new()`. Success returns 0. Failure attempts to write `subject: summary` and
a newline to standard error, the summary being `compiler.summary` of the failed
atom, and returns 1 even if that write fails. It is an ordinary library call from
[1970]'s infallible entry.

## TRAPS AND THE ERROR OUTCOME IN THE COMPILER

This section continues [1960] and [1980].

The default Linux x86-64 handler deliberately emits `ud2`; D232 defines
selected-handler dispatch. It does not inherit the accidental fault or value of
the machine instruction used for the operation.

Neutral IR keeps successful results and errors separate. Atom constants carry
source declaration identity and atom-set metadata; slots, datums, signature parts
and values retain that structural set. A call with errors names a separate error
slot, `Failure_Test` branches on the abstract outcome, and `Fail` is its own
terminator. No inferred marker reaches IR. Verification checks set runs, identity
membership, widening stores and arguments, complete signature equality, call
failure slots, and failure subsets before a backend sees the unit.

For the documented Linux x86-64 internal convention, ordinary atom values use a
32-bit carrier. The backend assigns dense nonzero codes in declaration- identity
order. They use the ordinary integer argument positions and `%eax` for a
successful atom result. `%r10d` is the dedicated failure carrier for both direct
and indirect Landin calls: zero means success and a nonzero dense atom code means
failure. A successful callee clears `%r10d`; `fail` writes it. The ordinary scalar
or function result remains in `%rax`, and an aggregate success still uses
caller-owned storage, so the error carrier consumes no source parameter, result
position, or stack argument. No source atom has code zero.

## FIRMWARE IMAGES AND RESET

This section continues [1990]: the firmware entry request, the image a profile
gives, reset, and exception entry.

D229 enables the constrained Cortex-M0 firmware path. The request selects
`--target=cortex-m0 --firmware-entry=NAME` and an assembly or executable output.
NAME is a source declaration in the entry module, not a linker symbol or a hosted
`main` convention. It must identify one defined, nongeneric ordinary `() -> none`
or `() -> noreturn` routine, or a naked `() -> none` routine, with no declared
error outcome. Source duplicate names, missing entries, invalid signatures and
duplicate request options are errors. Entry selection does not require `public`. A
different explicit `link(symbol: text)` does not change which source declaration
is selected. Hosted entry and linkage rules remain [1970]/[1975].

The image follows the profile the program's device description selects (D542,
D543): its regions, where each part of the image is placed, its stack and its
vector table. A program that imports no description is given the constrained
reference profile, `platform/cortex_m/reference`: 32 KiB flash at zero and 16 KiB
RAM at `0x20000000`, the initial SP `0x20004000`, aligned to eight bytes, the
upper 4 KiB of RAM reserved for stacks, so static RAM ends no later than
`0x20003000`. That is a constrained test profile, not permission to use a board's
larger flash. The firmware request refuses a compiler-framed routine when its
known frame alone, including saved registers and reserved homes, exceeds the
selected stack reservation. This does not bound total stack use across calls or
interrupts; those paths remain programmer obligations. The compiler creates the
profile's vector image, as many words as its description counts, aligned to its
length rounded up to a power of two and no less than 128 bytes, at its boot
address (D545). An `rp2040-boot2` image begins instead with the description's
second stage, the naked routine it marks `link(boot_stage)`, assembled into the
256 bytes before the table and sealed with the boot ROM's checksum in their last
four (D587, D588). An `rp2350-image-block` image's table is followed directly by
the IMAGE_DEF block its boot ROM searches the first 4 KiB of flash for (D637,
D638). Its first two words are the initial SP and compiler reset function. The
slots a handler may take are the profile's (D544): its core's architectural
exceptions and 16 + IRQ for each interrupt its description names; every other slot
is zero, which in the reference is core slots 4–10 and 12–13 and slots 21 and
42–47 of its 48. Other unspecified handlers enter the compiler's terminal
unhandled-exception loop. There is no VTOR relocation, exclusive-access primitive
or priority grouping. A Thumb-2 level selects its own instructions: hardware
division (D255), the long multiply (D605) and, at `armv8-m.main`, acquiring loads
and releasing stores (D606). With a float unit (D615) an exception taken in a
float context stacks the extended frame (D618), and a fibre's context holds d8-d15
and FPSCR (D620); without one there is no FPU frame.

On `rv32` (D660) the image begins instead with its entry word,
`_landin_firmware_entry`, a jump to compiler reset, and the table follows at the
first address its alignment allows, one jump per slot (D662, D686). Reset clears
mstatus.MIE, writes mtvec as the core's interrupt model needs, sets sp to the
stack's top, copies and clears as below, fences, sets MIE and calls the entry. A
handler is entered through compiler-owned code (D680): a stub saves ra, t0-t6 and
a0-a7 and calls an `extern(interrupt)` routine, which is an ordinary routine, and
its unwind rules return to mepc; a naked routine is jumped to from a slot the
hardware enters and owns its `mret`; there is no nesting. The unhandled loop first
records mcause, mepc, mtval, the interrupted sp and a count in
`_landin_firmware_trap_*` cells a probe reads as memory (D656). A description's
stage runs from the entry word, before reset (D684), and an `esp-app-image`
profile's executable is followed by the image its ROM loads, `OUT.bin` (D683,
D685).

Reset masks configurable interrupts, initializes reserved r9 and the root r11 to
zero, and, when the description has a float unit (D615), gives CP10 and CP11 full
access in CPACR followed by DSB and ISB, before anything can execute a float
instruction, leaving lazy stacking at its reset default (D618). It then copies
text and read-only data a description places in RAM (D1359), then initialized RAM
data and RAM code, each from its load address, skipping a copy whose source is
already its destination, and clears BSS. `--firmware-layout=ram` derives an
in-place SRAM image instead of the default boot image (D900); a debugger
establishes the core and device state before entering its startup. DSB and ISB
precede unmasking and transfer to the selected entry. It does not call user module
initializers [1460]/[1940], construct a hosted environment, allocate memory or run
a scheduler. This reset contract assumes execution through the hardware reset
vector, with no NMI or fault during initialization; a custom NMI/HardFault handler
cannot assume initialized storage before reset has completed it, nor, where reset
copies the text, that its own code is there yet. D232 routes ordinary entry return
and failed language checks to the selected panic handler, or the terminal default.
Naked fallthrough retains its undefined-instruction guard. Hardware faults retain
hardware fault dispatch; no failure is returned to a nonexistent hosted caller.
`none` remains absence of a result, not the distinct `noreturn` return form
(D231).

On exception entry ARMv6-M saves r0–r3, r12, incoming LR, return PC and xPSR on
the interrupted stack, adding the architectural alignment word when needed. With a
float unit, an exception that interrupts a context with an active float state
stacks ARMv7-M's extended frame, s0–s15, FPSCR and a reserved word as well, whose
space is reserved and filled lazily (D618). Handler mode uses MSP; thread mode may
use MSP or programmer-established PSP. Ordinary and interrupt routines preserve
each r4–r7 register their emitted instructions use, and with a float unit d8–d15,
which only an assembly block can name, so a framed routine that holds one saves
all eight (D617). An ordinary routine with no calls, no inline assembly, and no
transient stack changes may use SP-relative homes, leave r11 and LR untouched, and
save only the low registers it uses. Other routines construct a
previous-r11/incoming-LR eight-byte record before publishing r11; they also save
the low register used to carry r11 and round the low save area for eight-byte call
alignment. r8 and r10 are untouched, r9 remains reserved, and a published r11 is
restored. Incoming LR in an interrupt record is EXC_RETURN, not a code address.
The epilogue uses BX LR; the hardware restores volatile state, flags and the
interrupted stack. `0xfffffff1`, `0xfffffff9` and `0xfffffffd` are respectively
supported returns to a handler, a thread using MSP, and a thread using PSP; with a
float unit `0xffffffe1`, `0xffffffe9` and `0xffffffed` are the same three returns
from an extended frame, and the epilogue's BX LR takes either. The NVIC implements
four programmable priority levels (the upper two priority bits), with fixed
NMI/HardFault priorities and no priority grouping. Higher-priority interrupts may
nest; same/lower priority ones remain pending. PRIMASK masks configurable
exceptions, not NMI/HardFault or DMA. The compiler adds no interrupt masking
around source memory events. Eight-byte alignment at ordinary calls, callee saves,
no red zone and the private r12 zero-success/nonzero-failure outcome are
unchanged. Zero is not added to any ordinary source atom domain.

## INLINE ASSEMBLY BY TARGET

This section continues [1990]: the registers an operand may name on each target
and the rules a block's text is held to. An atomic operation of [1990] is admitted
at the widths the selected target has instructions for; a width it lacks is
refused, and no runtime library stands in. On the single-core Cortex-M0 the
critical section of [1990] saves PRIMASK, disables maskable interrupts and
restores exactly the prior PRIMASK on every exit; it excludes neither NMI,
HardFault, another core nor DMA.

A register is a name the selected target's table answers for, never text:

| | Cortex-M0 | Hosted x86-64 | Hosted arm64 | RV64 Linux | RV32 |
| --- | --- | --- | --- | --- | --- |
| instruction text | ARMv6-M unified | AT&T | GNU or Apple arm64 | GNU RISC-V | GNU RISC-V |
| integer operand registers | `r0`–`r7` | `rax` `rbx` `rcx` `rdx` `rsi` `rdi` `r8`–`r15` | `x0`–`x17`, `x19`–`x28` | `x5`–`x7`, `x9`–`x31` | `x5`–`x7`, `x9`–`x31` |
| `general` chooses from | `r0`–`r7` | `rax` `rcx` `rdx` `rsi` `rdi` `r8`–`r11` | `x0`–`x17` | `x5`–`x7`, `x10`–`x17`, `x28`–`x31` | `x5`–`x7`, `x10`–`x17`, `x28`–`x31` |
| float operand registers | `d0`–`d15` with an FPv5-D16 unit (D615), else none | `xmm0`–`xmm15` | `v0`–`v31` | `f0`–`f31` | none |
| `float` chooses from | `d0`–`d7` with the unit | `xmm0`–`xmm15` | `v0`–`v7`, `v16`–`v31` | `f0`–`f7`, `f10`–`f17`, `f28`–`f31` | none |
| every ordinary block overwrites | `r0`–`r7`, flags, and with the unit the `float` row and FPSCR's flags | the `general` and `float` rows, flags | the `general` and `float` rows, flags | the `general` and `float` rows | the `general` row |
| saved by the routine when a block names one | `d8`–`d15` with the unit | `rbx`, `r12`–`r15` | `x19`–`x28`, `v8`–`v15` | `x9`, `x18`–`x27`, `f8`, `f9`, `f18`–`f27` | `x9`, `x18`–`x27` |
| never named | `r8`–`r15` and their aliases, `sp`, `lr`, `pc`, `msp`, `psp`, `control` | `rsp`, `rbp`, `rip` | `sp`, `fp`, `lr`, `x18`, `x29`, `x30` | `x1`–`x4`, `x8` and their aliases; `x0` by an operand | `x1`–`x4`, `x8` and their aliases; `x0` by an operand |

A fixed register is its full-width name; `general` and `float` are the two
classes, spelled the same on every target, and each asks the compiler to choose a
register of its row it does not otherwise name in the block. Every register an
operand names is distinct from every other, and a block cannot ask a class for
more registers than it has left once its fixed registers and every register its
text names are set aside; the two classes count apart. Every ordinary block may
overwrite the overwritten row; a register the routine saves must be declared, as
an operand or as `out _ at register`, which is what makes the routine save and
restore it. A discarded output names one fixed register. The text writes `{name}`
where an operand's register belongs, spelled at the width its type selects (`%eax`
or `%rax`, `w9` or `x9`, `r3`; RV64 and RV32 use their full-width `xN` name for
every enabled integer width; a float register is `%xmm3` at both widths, `s3` or
`d3` on arm64, `f3` on RV64, and on a Cortex-M float unit `s6` for an `f32` at
`d3` and `d3` for an `f64`); `{{` and `}}` are literal braces. Every `{name}` must
name an operand, every `general` operand must be written in the text, and every
register the text names at any width must be declared or overwritten and never be
one no block names. Frame pointers, stack pointers, link registers, the platform
register and Cortex-M0's reserved r9 are therefore never named, and no register is
reserved by the language beyond them. RISC-V's `x0`, `zero`, reads as zero and
discards every write, so an ordinary block's text may name it as a source or a
destination, as in `sw zero, 4(t0)` or `csrrw zero, mscratch, zero`; no operand
names it, since an input there would be lost and an output would read zero
(D1320). arm64's `v8`–`v15`, whose low halves AAPCS64 preserves, and RV64's `f8`,
`f9` and `f18`–`f27` (`fs0`–`fs11`) are declared as the saved integer registers
are, at whatever width the text names them: `d8`, `s8` and `q8` are all `v8`,
x86-64's `ymm3` and `zmm3` are `xmm3`, and on a Cortex-M float unit `s16` and
`s17` are the halves of `d8`, one of the eight its routine saves. RV64 and RV32
operands use canonical `xN` and `fN` names, while raw text may use the ABI's `a`,
`t` and `s` aliases and their float `fa`, `ft` and `fs` forms. An alias identifies
the same register for declaration checks and exclusion from a class, so naming
`s1` requires declaring `x9` and naming `fs0` requires declaring `f8`. The private
failure registers are overwritten: a failure outcome is copied out as its call
returns and is never live across a block.

Every block is a conservative read/write, call and trap boundary in IR, on every
target: memory knowledge is invalidated and memory operations cannot be moved
across it, and it runs exactly once each time it is reached, never removed,
duplicated or merged, in order with other blocks, volatile accesses, atomics,
barriers and calls. The memory effect is fixed; no block declares a narrower one
(D248). This compiler boundary alone issues no hardware barrier and establishes
neither device completion nor cache coherence. D227's external-writer obligations
remain.

The text is at most 4096 decoded ASCII bytes, or 32768 in a naked Xtensa body
(D903), using LF, horizontal tabs and printable characters. Every rule below reads
a line without the blanks and tabs around it (D1054). A line may end in the
selected target's own line comment, from its marker to the end of the line: `@` on
Cortex-M0, `//` on arm64 and `#` on x86-64, RV64, RV32 and Xtensa, the spelling
that target's GNU or Apple assembler reads (D597). In an ordinary and a naked
block alike the comment is removed before any other rule reads the text, so
nothing in it is an instruction, a register, a label or a `{name}` slot, and the
emitted assembly does not hold it. Every other comment form is refused, naming the
target's own: `/*`, another target's marker, and on Cortex-M0 and arm64 a line
that begins with `#`. A number is the assembler's syntax and takes no digit
separator; the refusal names the number to write. Directives, statement
separators, labels and symbol assignments are refused in an ordinary block, which
is straight-line: it cannot branch, call, return or change control mode, on x86-64
behind an instruction prefix or in a far form either (D1117), except that
Cortex-M0 `svc` enters the SVC exception handler at vector 11. That handler
decides whether execution resumes after `svc`; this exception does not admit other
control transfers in an ordinary block. At the default `armv6-m` level the
accepted spelling is a bounded subset of ARMv6-M unified assembly; its instruction
allowlist is an implementation limit, pinned by the machine checks. At the Thumb-2
levels, `armv7-m`, `armv7e-m` and `armv8-m.main`, the checker retains the text and
straight-line restrictions, and the assembler enforces the selected architecture's
instruction set. `UDF` and `BKPT` are refused in ordinary blocks at every level
because they enter exception handling. Naked blocks additionally admit labels,
branches, BL/BLX/BX, PUSH/POP, UDF and the MSP/PSP/CONTROL system registers, and
take no operands. CPS changes PRIMASK at every level and may change FAULTMASK at a
Thumb-2 level; barrier operands are `sy` or omitted. BASEPRI and FAULTMASK system
registers are available at those higher levels. Unsupported system registers
remain refused. On hosted x86-64, arm64 and RV64 the checker refuses control
transfer by mnemonic and leaves which instructions exist to the platform
assembler. The system call, x86-64 `syscall`, arm64 `svc` and RV64 `ecall`,
returns to the next instruction and is not a control transfer there (D281). RV32
reads RV64's rule, except that firmware's `wfi` resumes at the next instruction
and is admitted, and its `ecall`, an exception that enters the unhandled loop, is
refused (D670). Unencodable operands and instructions remain explicit assembler
failures under the pinned flags, never a target upgrade. Assembly must not
overwrite compiler spill or frame storage, saved registers or immutable source
storage through an indirect address, leave the stack pointer changed, on x86-64
leave the direction flag set, or leave a float unit's rounding mode or exception
flags other than it found them: x86-64's MXCSR, arm64's FPCR and FPSR, RV64's
`fcsr` and a Cortex-M float unit's FPSCR (D630). An instruction's implicit
register effects are the programmer's to declare, as `cpuid`'s write of `rbx` is.
Arbitrary machine text cannot prove those obligations.

This compiler lowers ordinary assembly on every implemented architecture. The
shorthand form retains its Cortex-M contract, and naked routines retain theirs on
Cortex-M. Naked routines are admitted on hosted x86-64, arm64 and RV64 as well:
their text is verbatim, keeps the uniform text rules but may transfer control,
takes no operands and is followed by a trap (D279). The synthetic target has no
registers and refuses assembly outright.

## PLACEMENT AND LINKING

This section continues [1990]: the `link(...)` placement annotations and what
executable emission gives the linker.

Placement is a declaration annotation: `link(section: text, align: integer,
vector: integer, keep, symbol: text, region: text)`. Only supplied attributes
apply, and duplicate attributes/annotations are errors. Section names are at most
80 ASCII letters, digits, underscores or dots, with a nonempty suffix. Functions
select `.text.*` (flash) or `.ramtext.*` (RAM execution with a flash load image,
in a region code runs in, D688); immutable data selects `.rodata.*`, mutable data
`.data.*` or `.bss.*`. An explicit BSS initializer must be `zeroed` or the integer
literal `0`. Compiler `.landin_` section names are reserved. Alignment is a
decimal power of two from 1 through 256 and is a minimum placement alignment; type
layout and `alignof` do not change. Alignment and vector indexes use decimal
integer literals, with the ordinary digit separators allowed; nondecimal prefixes
and computed expressions refuse. Without a section annotation every datum/routine
has its own input section; mutable zero images use BSS and immutable images use
flash.

`keep` marks the containing input section as a retention root. Naming the same
section deliberately coalesces its objects, and keep on any of them retains that
section. Relocations from retained sections retain their targets. Unreferenced
sections are garbage-collected. Symbol linkage does not itself retain a section.
Cortex module data may give one explicit ASCII identifier as its symbol; symbols
cannot collide with other explicit declarations or compiler startup/private Arm
helpers. Function symbol spelling retains [1975]'s existing rules. Ordinary and C
aggregate layout do not change.

`vector: N` associates a defined interrupt/naked routine with one unique exception
slot the selected profile implements (D544): in the constrained reference 2, 3,
11, 14, 15, 16–20 or 22–41. Slots are absolute vector indexes, not IRQ numbers;
external IRQ n is slot 16 + n. `region: text` places the declaration in a region
of the selected description (D547), and `boot_stage` marks a description's
second-stage boot routine, which its boot kind places (D587). Zero, reset,
reserved slots, duplicates and ordinary/C routines are refused. Emitting such an
annotation requires an explicit firmware-entry request. The compiler-owned kept
vector image carries a relocation to the handler; an unreferenced interrupt
routine without keep can still disappear. Thumb function relocations retain bit
zero; data addresses are not tagged as code. Linker-defined startup addresses
distinguish load from execution locations. Existing static function/text-address
images remain relocations, not calls or user-code initialization. The compiler
does not enable an arbitrary source initializer referring to a linker symbol;
fixed assembly can name the documented `_landin_firmware_*` startup symbols.

Executable emission retains assembly, object, compiler-generated linker script,
ELF and map as explicit outputs; `--linker-script=FILE` links with a developer's
script instead, held to D546's contract. The driver passes each host effect
through `Landin.Platform`, checks output/source aliases before writes, uses
ARMv6-M Thumb/AAPCS soft-float assembler flags with fatal warnings, and links with
no hosted startup, default libraries or libc. Only the selected private
`thumb/v6-m/nofp/libgcc.a` helper closure is admitted. This does not enable the
general C source surface. The derived script checks flash bounds, static RAM/stack
overlap and the vector address/size; unresolved symbols and relocation or encoding
failures remain reported tool failures. Before emission the program's static
images are held to the selected profile's capacities (D537): every written image,
including one section GC would drop, to the region text is placed in, 32 KiB in
the reference, or the vectors' when reset copies the text (D1359), and every
mutable written image to the data region, 16 KiB in the reference. The linker
stays the authority for the map itself. Hosted placement annotations, arbitrary
section addresses, weak symbols, inline hints and general tool directives remain
explicit refusals. No request is silently ignored.

## STACKS AND THREAD STORAGE BY TARGET

This section continues [1995] and [1996].

On Cortex-M0 a prepared stack runs on the process stack pointer and the saved
context records which stack pointer it resumes (D460).

On native machines, in a program with a `compiler.stack_prepare`, every ordinary
routine compares the stack pointer less its frame with the current stack's limit
after its frame record and before it reserves its frame, and below it traps
`stack_exhausted` at its declaration's site, with nothing of its frame written; a
call area larger than the target's unchecked figure is checked the same way. The
stack the program started on has no limit. A call-free routine whose frame is
within the unchecked figure, a naked routine, the selected panic handler and, on
Cortex-M0, an interrupt handler are not checked; the margin pays for what runs
below a checked frame (D471, D472). A program with no `compiler.stack_prepare` has
no check, and its code is unchanged. `stack_exhausted` is `core/panic`'s fifth
kind, and D232's handler takes the five-atom domain (D451).

The current stack's limit is the running thread's: on Linux and FreeBSD a word of
its thread storage [1996], on Darwin the slot of a pthread key the program makes
before Landin code runs and reads directly, and on firmware one cell (D497, D506).
A thread whose limit is zero, the one the program started on and a C thread
calling into Landin, never traps until a switch installs a prepared stack's. On
static Linux the routines that make the first thread's storage, platform/linux's
`_landin_start...`, run before the thread has a thread pointer and are not checked
(D504). Off Linux, the default report claims one latch before it moves to the
report stack that every thread shares, and a thread that finds the latch claimed
writes nothing and waits for the process to end (D498, D507).

On a hosted target the instance is in the system's thread storage: ELF
thread-local storage in the local-exec model on Linux and FreeBSD, laid by
platform/linux's start in a static Linux program and by the C library otherwise,
and Darwin's thread-local variables. On firmware it is ordinary module storage,
which interrupt handlers share as they share any.
