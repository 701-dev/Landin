# Landin — orientation

Everything a fresh reader, or a fresh session, needs before touching
anything. Kept current at version **0.2.16**. How work is done and
checked — the development loop, the multi-host gate and the physical
boards on the rig — is in [`docs/process.md`](docs/process.md). `D211`
names a decision recorded in `spec.md`; `refine explain D211` prints its
title.

---

## What this is

A systems language, a compiler and a small standard library, built from
scratch as a serious learning project. Comparable in scope to Odin, Hare
and Crystal; one person, several years.

**The range is the point.** A Cortex-M0 with 32 KB of flash at one end,
a hosted application at the other, and the same way of writing code on
both. Every decision in the specification was taken against both ends
at once, and several of them look odd until you remember the small end.
The stated 32 TB hosted endpoint is an unverified project goal: what it
measures and the evidence needed to prove it remain open. Existing hosted
runs do not establish a 32 TB bound.

---

## The design, in one page

**Memory** is manual, and arenas are the idiom. No garbage collector,
no reference counting, no destructors. Allocation is an ordinary
concept, so a container runs on a heap, in an arena, or on a fixed
buffer with no dynamic allocation at all — and a deliberately failing
allocator makes the out-of-memory paths testable, which almost nobody
bothers with in C because it is too awkward. An ordinary arena or counted
arena accepts only backing the caller may retain; a frame buffer requires
the explicitly named unchecked constructor because allocator results carry
no backing origin. What is edited, a list or a map, is passed `inout`; a
service, an allocator or an I/O provider, is a handle: a small copyable
value passed `in` that refers to state its caller declares, checked once
where it is made, so sharing one locks nothing.

**References** answer two independent questions in two places. `mut` on
the binding says whether the name may be re-pointed. `mut` inside the
type — `ptr mut T`, `[]mut T` — says whether the thing may be written.
A `mut` reference satisfies a plain one, one way only; that is not an
implicit conversion, because no bit changes and a permission is merely
forgotten. Permission is shallow: an `in` parameter protects the value,
not what it points at, because deeper protection needs to know what a
value owns and this language does not track ownership.

**Lifetime** has no borrow checker and no annotations. Every reference
carries an origin — static, allocated or frame — and frame origin may
not be returned or stored anywhere longer-lived. A reference built from
several takes the shortest-lived of their origins. `escaping` marks a
parameter the callee may keep. A `from` clause marks a returned
reference as borrowing what it came from. Both are written rather than
inferred, deliberately: inference across calls lets a distant body
change a signature, and for `from` inference was shown to get the
allocator wrong. A checked arena constructor rejects frame backing,
because the allocations it hands out carry no origin and would hide
that frame lifetime.

**Errors** are atoms in a dedicated register, declared per function
after `!`, with `fail`, `try` and an `else` clause on the call. Since
D1652 a traversal whose steps can fail is a `while` over tried steps;
the caller can handle a step's failure with that same call `else`. No
exceptions, no unwinding, no catchable panics. And only half of what
goes wrong belongs in that channel: the test is whether it can be
determined from what you already hold. A syntax mistake is in the bytes
you are looking at, so check it and work around it; out of memory hangs
on the world, so `fail`. `undo` is defer's machinery under a condition,
running only when its block is left by `fail`.

**Types** are static with local inference and no implicit conversions.
Atoms are identity without payload and serve as enumerations, error
sets, variant tags, register encodings and panic kinds alike — there is
no `enum`, because nothing is left for it to be. Structs may carry a
variant part. `distinct` inherits no operations, and a value known to lie
in a range is a distinct type its checking function makes. Overflow
traps; wrapping is a separate operator.

**Generics** take the type as an ordinary compile-time parameter.
Concepts are named requirement bundles with explicit conformances,
declared anywhere, and a collision is simply an error. The inherited
design also requires a closed, named set of representation-derived
compiler-supplied conformances. D143 settled `zeroable` as a closed
compiler concept family: source conformances can neither add an entry nor
override one. Generic code is a value plus evidence that its type
satisfies a concept; `any C` is the same evidence with the type erased,
which makes static generics and runtime dispatch one mechanism seen from
two sides. The evidence table is the foundation, and specializing is an
optimization weighed per instantiation against code size. Instantiation,
which checks a generic body at its types, is separate from
specialization, an optional optimization of its dispatch (D211): incoming
evidence must still be proved, the evidence positions the checked
instance body selects and its hidden result positions stay, and
heterogeneous `any` dispatch needs no specialization at all. The default
profile, size/auto, is the same in both build modes. `unchecked`
establishes no optimizer facts. Fields are never reordered: a struct is
laid out in the order written (D1660).

**Capabilities** replace effects in interfaces. An allocator, an Io, a
diagnostics log, a peripheral handle are values a function can receive.
Their parameters show which supplied values it uses, but do not bound
what the function can do: any ordinary hosted routine can call the public
host I/O or heap constructor, and a driver can form an address literal.
Passing roots from the entry point is a convention, not a checked effect
boundary.
Provider parameters still let callers substitute an in-memory world or
bounded allocator for code that uses them. A whole-call-tree claim needs
inspection of its calls and imports; signatures alone do not establish it.

**Syntax** is `name: type = value`, with the name always left of the
colon. Names are immutable by default. Keyword blocks close with `end`,
and blocks are expressions — a block has the value of its last
expression, and `if`, `match`, `else` clauses and loops all follow from
that one rule. Statements need no terminator.

**The machine** is served by Landin's own native backends. The bootstrap
compiler is written in Ada 2022 with pinned GNAT/GPRbuild, minimal
dependencies, no SPARK, and a custom test harness. It compiles whole
programs, may keep private caches, and lowers through a verified,
target-neutral internal IR that evolves from implementation evidence to
assembly text for the platform assembler and linker. Hosted routines
keep an ordinary frame pointer; eligible Cortex-M leaves use SP-relative
homes and preserve r11. Linux x86-64 comes first, native macOS arm64
second, and emulator-first Cortex-M third. It is not LLVM, which is a
dependency larger than the language, and not C, which loses the calling
convention, traps and debug information the design spends its precision
on. Ada package boundaries are tested seams for a self-hosting trial. No
cross-language stage protocol is frozen.

**Deliberately absent:** classes, inheritance, methods, runtime type
information, exceptions, unwinding, garbage collection, reference
counting, destructors, capturing closures, implicit conversions, null,
positional tuples, function name overloading, multiple dispatch,
user-defined operators, macros, compile-time execution, separate
interface files, header parsing.

---

## The principles

- **Require a capability, do not track an effect.** Interfaces pass
  capabilities as ordinary arguments. The argument list exposes the
  supplied dependencies; it cannot rule out a fresh host root or an
  address literal in an ordinary routine. Substitution is reliable for
  uses of the supplied provider, not a proof that the entire call tree
  avoids the host. There is no effect system.
- **One mechanism with two readings beats two mechanisms.** Static
  generics and runtime dispatch are one thing from two sides.
- **Atoms are the same idea wherever they appear.**
- **Check once, then carry the proof.** A buffer that passed the
  alignment test becomes a `dma_buffer`, and the interface asks for
  nothing else. The checked value carries the proof; a preceding guard
  on an ordinary integer does not itself give that integer a range
  subtype or remove the check when it enters one (D188).
- **How a new feature earns its place.** Can an existing mechanism
  express it? Then a library. Can the compiler work it out? Then no
  syntax. Must the programmer say it, and does saying it remove another
  mechanism? Then a candidate. Does it only solve this one case? Then
  not yet. A new mechanism should let two old ones leave the building —
  and one of them actually has.

---

## How the work is done

1. Start with the smallest executable vertical slice; do not require
   unrelated language foundations to be settled first.
2. Resolve language and architecture questions when the first slice
   needs them. Record the decision, its alternative and the fixture that
   pins it in `spec.md`'s register of decisions, and any work it leaves in
   `ROADMAP.md`.
3. Turn the prototypes into derived positive and negative conformance
   tests while preserving their historical finding sections.
4. When implementation changes semantics, update `tour.md`, the
   affected prototype-derived tests, and `ROADMAP.md` together, then
   reread the prototypes against the revision and against each other.
5. Run `check.py`. Every new cheap invariant, and every defect it once
   missed, belongs there.
6. State the relation before measuring the property. A determinism,
   parity or reproducibility claim with no stated equivalence — what may
   differ between two runs and still count as the same build — is not a
   claim, and it will be read later as stronger than it was. Say what
   varies, say what is not claimed, and give the claim a gate that can
   refuse it; a check nobody can fail reports success while the property
   rots.

Two habits produced most of the good outcomes and are worth keeping
deliberately. **Disagreement gets argued out rather than
smoothed over** — the best decisions here came from someone pushing
back with a reason. And **an overstated claim gets corrected in place**:
several findings said more than was true, several principles claimed
more than the language delivered, and saying so plainly was worth more
than the claim.

---

## Positions held — do not reopen quietly

Each of these has been argued against by an outside reader and kept on
purpose. Reopening is allowed; doing it quietly is not, and doing it
without new evidence is a waste. The reasons and evidence required to
reopen them are in `ROADMAP.md`'s retained positions.

- Integer indexing of `utf8` stays, at a linear scan, for ergonomics.
- No weak conformances and no orphan rule yet.
- No compile-time execution and no macros.
- `escaping` and `from` are written, not inferred.
- Its own backend, not LLVM and not C.
- One version of a package name per program.

And one thing that is *not* a held position but reads like one: `sink`
is a use-after-consume check on one place, not ownership. A copy taken
beforehand is not affected. Affine values, which ownership would need,
are a separate idea, parked in the roadmap's register with a condition
rather than refused.

---

## Where the work stands

The specification is coherent and mechanically checked. Five prototypes
exist. The first four's findings are all worked in; the fifth's were
decided and the concurrency phase implemented them. Independent reviews
are folded back into the specification, roadmap and executable evidence
rather than kept as a second authority.

The current compiler capabilities, targets, execution coverage and recorded
limits are maintained in [what refine does today](docs/capabilities.md).
The [construct matrix](compiler/tests/constructs.matrix) records each
normative construct's state and evidence; completed roadmap items record
what landed and where its exit evidence is.

Every inherited item and later discovery has a terminal disposition, and
the transferred ones are owned by the successor families in the register
under `roadmap/register/`. Feature-complete pre-v1 is a claim about
coverage. The broader standard library remains successor work.
`ROADMAP.md` is the sole work authority. Outstanding grammar,
representation, ABI, guarantee, and diagnostic questions are settled by
the first slice that needs them rather than forming one blanket
front-end barrier.

The first major compiler milestone was a complete derived version of
the parser prototype with useful diagnostics, evidence-table dispatch,
and `any`, explicitly without specialization. Work then proceeded through
the complete hosted Linux x86-64 path, native macOS arm64, and
emulator-first Cortex-M.

The first roadmap's endpoint was feature-complete pre-v1, and it closed
there. The second roadmap took the compiler to an editor, more hosted
targets, the RP2040, RP2350, STM32 and ESP32 families, a library split
along the capability line into freestanding and hosted halves,
concurrency and the start of measured optimization. Its Windows phase
was never started, and its optimization phase continued in the third
roadmap, which rebuilt the process, split `refine` into commands,
simplified the language, divided the standard library by subject
(`core/*`, `numeric/*`, `strings/*`), added Windows and expanded the
library with numerical methods, Unicode, encodings, locales and regular
expressions. The fourth added the project workflow, everyday libraries,
cryptography and WebAssembly. The fifth roadmap expands the library and
language, tests a Debian source bootstrap and makes self-hosting
conditional on a measured trial. It then covers resource costs,
deterministic replay, developer tools and adoption. Compiler and library
optimization, cryptographic optimization, validation and hardening, and
recurring documentation reviews continue alongside the serial phases.
The register is one file a row under `roadmap/register/`, and roadmap
identities are cited in `ROADMAP.md` and the files under `roadmap/` and
nowhere else.

**Next roadmap item: R37.366 — Independent positive emission and recorded commands (planned).**

## Versions

The specification's version is the README's status line; the tour repeats
it. What each version changed, with the decisions in `spec.md` that record
it:

| version | what it changed |
|---|---|
| 0.1.0 | The first version of the specification proper, after seventeen pre-release revisions, four prototype programs and two outside reviews. |
| 0.2.0 | Sealed the first implementation roadmap: a working compiler, with the specification held to what that compiler could be made to do. |
| 0.2.1 | The specification arranged by subject under the second roadmap, and the rules an outside review found unwritten or wrong: D243 to D245, and where Darwin puts a small composite on the stack [1975]. |
| 0.2.2 | Assembly with typed operands bound to registers [1630], D248, lowered on Cortex-M0, x86-64 and arm64. A refusal by name says what the form is, D246; a routine or struct holds at most a stated number of what it declares, D247. |
| 0.2.3 | The compiler as a tool. A warning is the compiler's judgement with the exact fix that settles it, D251; a source has one layout, which `refine fmt` gives it, D252; an editor is answered by `refine lsp`, past a broken routine body, D253; a doc comment is about the declaration directly below it, [2000] and D254. A UTF-8 index decodes the codepoint it selects, D249, and a range selection is a view and not a place, D250. |
| 0.2.4 | Linux arm64, the standard AAPCS64 with an unsigned plain char, D256. A build assumes a CPU feature level that changes no layout, D255, and targets the compiler's own host unless another is named, D257. A traversal that can fail is written `try for`, [0960] and [1320]; a capability parameter selects a provider without excluding new roots, D258; a UTF-8 ordinal index spans the whole text view, D259. |
| 0.2.5 | A parse's mistake stays inside its construct and the reports it causes are suppressed, D260; a refused statement is reported as the smallest change that mends it, offered to tools as a repair, D261; an import without a root is refused at the import, D262; a checker refusal poisons what it refused, D263. |
| 0.2.6 | FreeBSD x86-64 and arm64, with hosted system identity separate from C transport, D264; Linux RV64 with LP64D and explicit ISA extension sets, D265; conversions that apply the type as written, D266. `refine` gets explicit commands, shared presentation options and build-system dependency files; warnings may also advise without a repair, and command-line policy can enable, suppress or deny them, D251. |
| 0.2.7 | The compiler identifies its exact release, its development commit and a modified checkout. |
| 0.2.8 | A standard library in three roots, `core`, `hosted` and `platform`, found beside the compiler and shipped in its archive, D267 to D279; services are handles, D288; a hosted library over a POSIX layer: files, directories, standard input, the environment, processes, time, randomness, sockets, the rest of the file system and dynamic loading; static Linux programs make their system calls in source, D279 and D280. Several labels share a `match` arm, D405; a value call's failure is ignored under a discard with `else none`, D406; byte-packed C records, `offsetof` and flexible members, D410 to D414; only exports reach the C namespace, D415 to D418; a parameter whose type names no generic formal is an ordinary context, D419 and D420; distinct types compare, update and zero as their bases do, a pointer union compares with an atom and `_ (rest):` binds the atoms no arm named, D427 to D436; module values read compiler facts and size arrays, D437 and D438. The tour, the C guide, the examples and the library reference are rewritten for a reader new to Landin. |
| 0.2.9 | Concurrency: fibres over caller-supplied stacks, started only as a group the caller joins, with concurrency a provider's answer rather than a function's, D444 to D475; a second hosted provider whose waits switch fibres, D476 to D493; threads started as a group, and atomics as a library wrapper, D494 to D522. Microcontrollers: devices described in Landin and learnt from an SVD by `refine svd`, D532 to D562; Thumb-2 levels for Cortex-M33 and Cortex-M7, RV32 and Xtensa firmware, each recorded on its physical board and run in the gate; a freestanding library, and the server's firmware counterpart. `refine run` builds and starts a program; the released compiler ships without its debug information, which is published beside it, D531. The reader-facing pages rewritten for their reader. |
| 0.2.10 | The answers to a defect and security review of 0.2.9, D1046 to D1357. Firmware: an image lowered from what it starts from, so a program reaches every board's flash and RAM, D1358; text and constants placed in RAM and copied there by the image, D1359. Every map hashes its keys with SipHash-1-3 under a seed it requires, D1360. The parser tries each refused line of a routine with the earlier ones mended, D1361 and D1362. A conformance hands its entries `through` a field or a routine, and an entry is called through a concrete type's name, D1363 and D1364. A value written after the result was assigned is warned of, and a report made in a generic instance names it, D1367 and D1368. A result `from held p` is what `p` holds, so a reference read out of a container goes back into it, and a declaration that runs again makes a new binding, D1369 and D1370. Fields of one binding are lent apart, and `hosted/events` keeps its last-error and last-signal cells in its own space, D1371 and D1372. |
| 0.2.11 | Generated code is measured on every push against committed baselines: each image's allocated sections exactly, instructions under QEMU, wall time in pairs on one processor and each board's cycles, D1375 to D1382. Register allocation: one liveness analysis with each backend's own placement, arm64 keeping values in registers at `size` and RV64 jumping near, D1403 to D1405; RISC-V keeps values in registers its emitted text does not write, D1503; Cortex-M reaches its homes from sp, branches and makes constants directly, loads a call's scalar register arguments directly, keeps values in low registers and takes a truth value from an IT block, D1563 to D1571. Two shifts that rotate are one rotate on x86-64 and arm64, x86-64 keeps floats in XMM registers at `size`, and Cortex-M divides by a constant power of two with shifts, D1624 to D1626. `refine` keeps the compiler's commands and ships `svd`, `bindings`, `site` and `dap` as commands beside it, and finds a `refine-NAME` beside itself first and then on `PATH`, D1383 to D1387, D1423, D1483 to D1488 and D1543 to D1545; `refine dap` is a debug adapter that speaks GDB/MI to GDB and relays LLDB's own, D1523 to D1528. Every request names its command and the bare-source form is refused, D1463 and D1464. Compiles into one directory wait for a live build's lock, D1583, and `refine build` runs a contributed `refine-build`, D1603. A `for` binds its element afresh on every walk, D1623. The roadmap's own files leave an explanatory edit's key, D1373, and a gate shard takes the requests its keys' digests name, D1374. |
| 0.2.12 | Breaking language simplifications: loops are statements, one name per declaration and field, range subtypes become distinct types, one-atom pointer unions, written layout, named assembly operands, unified constant folding, single aggregate write order and `any` converting to parent concepts. Windows hosted targets (`windows-x86-64` and `windows-arm64`) with COFF/SEH, `platform/windows`, hosted I/O, threads, debugging and Microsoft toolchain support; FreeBSD x86-64 release archive and FreeBSD arm64 host support. Standard library expanded and split into five roots (`core`, `hosted`, `platform`, `numeric` with 17 numerical modules, `strings` with Unicode, encodings, locales and regular expressions), plus `core/math` (with `f32` routines exhaustively checked against MPFR), `core/big`, `core/text`, `core/args`, `core/bits`, `core/iter`, `core/zone` and `core/net/names`. Static Linux release archives by default beside `-dynamic`, one-line `install.sh`, multi-arch container images on GHCR and prebuilt `refine-bin` as the flake default. Measured optimization across all backends and fixes from a full defect and security review. Decisions D1627 to D6202. |
| 0.2.13 | Project tooling built into `refine`: `refine test` runs a module's `*_test.ldn` tests over `core/test`, D6362 to D6368; a package's `landin.package` and `refine build`, D6369 to D6374; remote packages fetched by `refine fetch` into a deterministic `landin.lock`, verified offline from `vendor/` or the cache, D6389 to D6397; `refine init`, `refine add` and `refine tree`, D6398 to D6400; and `refine doc`, a project's documentation as static HTML, D6401 to D6403. Everyday library: `core/date` and `core/date/tz`, the proleptic Gregorian calendar, ISO 8601 and RFC 3339, TZif and POSIX zone rules, D6424 to D6430; `strings/base64`, `strings/hex`, `strings/uuid` and `strings/url`; and structured logging in `core/log`, D6484. The C ABI on RV32 (`ilp32`) and on Xtensa (windowed calls), D6320 and D6321, so every target Landin supports calls C. `spec.md` stands alone, ten chapters by subject with a target companion `spec-targets.md`, D6280. Newcomer ergonomics: `hosted/app`'s `app.run`, UTF-8 text written directly, a group's failure set named, argument rows that require and conflict, D6300 to D6305. `refine`'s manual, `docs/refine.md`. |
| 0.2.14 | WebAssembly written directly by the compiler: freestanding `wasm32` modules, D6794; `wasm32-wasi` commands over WASI Preview 1 with `platform/wasi`, D6795; and `wasm32-browser`, with fibres over JSPI and threads as Workers on shared memory, D6796. Serialization: `core/data`'s reader and writer concepts, immediate and retained, D6505 to D6508; `core/json`, `core/cbor` and `core/msgpack`; `core/toml` and `core/csv`, D6566 to D6569; and `core/data/xml`, D6565. Cryptography written in Landin: `mem.zero_explicit` and `core/bits`' constant-time word operations with a secret-flow check of the compiler's output; `core/sha2`, `core/sha3`, `core/blake3`, `core/hmac` and `core/hkdf`; ChaCha20-Poly1305 in `core/chacha` and table-free AES-GCM in `core/gcm`; X25519 and Ed25519 in `core/curve25519`, its field arithmetic checked with Z3; what the checks cover is in `docs/crypto-verification.md`. `hosted/http`, an HTTP/1.1 client and server over replaceable byte streams, and `hosted/workers`' opt-in teams for `numeric/dense`. Measured optimization: carries taken from the flags and `mulx` on x86-64 and arm64, 29 vector registers between calls on arm64, memory operands for packed fused adds, and unread stores to named locals dropped unless `--debug=full`, D6632; `core/map`'s buckets in 16 bytes with at most 2^32 entries, D6653; `core/big`'s wider GCD window, decimal conversion by powers of five and `big.quotient_truncating`, D6590 and D6591. |
| 0.2.15 | The last baseline before the library and language expansion. Faster code: optimizing passes rewrite in place, about a tenth fewer compiler instructions; a specialized instance drops the tables nothing in it reads, D6957; Cortex-M holds eight-byte integers in register pairs, rotates in one form and places literal pools off every path, D6937 to D6939; Xtensa makes a comparison's truth value without a branch, D6998; vectors built from scalars in one or two instructions; scalar loop state in a result or an inout record stays in registers, D7277. Library: `strings/regex`, `core/text`'s split and replace, an exact high product in `f32` trigonometry and the `numeric` leaders measured faster; the wire and crypto parts of the library comparison, D6917. Cryptography: its evidence runs in the gate, D6817; the emitted code of every routine is checked at every CPU level and profile and WebAssembly modules as modules, D6997 and D7000; HMAC verification consumes its state and checks a full tag, misuse traps at the call, D7017; every streaming state wipes, what is left on the stack is scanned and frames are cleared on return, D7157, D7158 and D7297; timing judged against a declared plan, D7197; proofs for Poly1305 and Ed25519's scalar arithmetic; portable speedups, Ed25519 signing 2.4 to 2.7 times faster. Guides: install routes in `docs/install.md`, a first page for each target family. |
| 0.2.16 | The library and language expansion. Language: `u128` and `i128` under the ordinary integer rules and internal calls, D7659, with one-multiply low words, word moves for constant shifts and shared quotient routines, D7881 to D7883 and D7901, and RV32 forming a u32 pair's high product in one `mulhu`, D7941; nested patterns follow named fields and positional payloads, D7739; an optional value is a generic struct with a variant part, D7880, and an instance may nest a smaller instance of its own template, D7879; a zero factor or mask is the result, D7882. Numbers: binary16 and bfloat16 as storage types, D7679, converted by the float unit where it can, D7981 and D7982, and widened on bits by CBOR, D7884; a fixed scale is a library type parameter, D7759. Library: forty-six modules, among them `core/tls` and `core/x509`, preferring ChaCha20-Poly1305, D7418, `hosted/https`, `hosted/http2`, `hosted/rpc` and `hosted/telemetry`; `hosted/sql` with SQLite, PostgreSQL and ODBC drivers, CouchDB and MongoDB; `core/io/kv` on disk and NOR flash; `core/compress`, `core/zip` and `hosted/frames`; PNG, JPEG, BMP and QOI, `core/graphics`, `core/glyphs`, `core/display` strips for small panels and `core/window` with AppKit and browser-canvas adapters; `numeric/audio`, `numeric/dataframe` and `numeric/plots`; `core/net/ethernet`, `core/cdc`, `core/can` and `core/ble` for firmware, and hardware cryptography providers for RP2350, STM32H753 and ESP32; the library keeps its two-word products, scalar tails and found flags, D7885; `strings/regex` ranks literal bytes, masks one-bit case folds and prefilters suffixes, D7961. Cryptography: instructions only at explicit CPU levels, D7579; Ed25519 verification cofactorless with the challenge reduced modulo L, D7942; 32-bit kernels: a weakly reduced Curve25519 field, D7943, a signed four-tooth signing comb, D7944, bit-planed AES and GHASH from 32-bit multiplies, D8001, Poly1305 in 13-bit limbs, D8002, and a ChaCha block shaped by the target, D8003; the emitted-code check covers SHA-2's stream routines, D7946. Measurement: firmware compared with C built by the lanes' own GCC, D7859; an RV32 lane may hold a row's flash ceiling at `speed` alone, D7945. |

The history before 0.1.0 is kept in a separate archive. The part of it with
lasting value is at the end of the tour, under WHAT WAS TRIED AND DROPPED.

---

## Working style

German conversation, English keywords, identifiers and documents
throughout. Backticks mark code, names and paths, never emphasis. Prefer
deciding over deferring, and
say plainly where a decision is a guess. Push back with reasons rather
than agreeing.
