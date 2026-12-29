# The intermediate representation

Landin's compiler, `refine`, translates checked source into an intermediate
representation, or IR, before it emits assembly. The IR makes execution
order, storage and control flow explicit while retaining the types and
source identities needed to check and explain the result. It is the point
where the compiler stops describing how a program was written and starts
describing what it will do.

This is a maintained, non-authoritative explanation derived from the
implementation and its tests. It defines no language rule, compiler contract
or future work. The [specification](../spec.md) decides language semantics;
the implementation and executable tests establish the current IR; the
[roadmap](../ROADMAP.md) owns plans. When any of those
change, this account follows them. It must never be used to justify changing
the compiler to match the prose.

`D339` names a decision recorded in `spec.md`, and `[1960]` a numbered
paragraph of `tour.md` or `spec.md`; `refine explain D339` prints either.

## Where it sits

The frontend first parses source into a syntax table, resolves names and
checks types, reference use and definite assignment. Lowering consumes those
answers and builds the IR. It does not resolve the program again or decide
whether a source construct is legal. Rejected source does not reach it.

The current path is:

```text
checked source
    -> lowering -> verified IR
    -> evidence specialization
    -> inlining at speed, forwarders' calls at size
    -> vector slots made whole, at size and speed
    -> scalar replacement and simplification
    -> if-conversion
    -> loop-invariant hoisting
    -> counted loops on vector lanes, at speed
    -> in-place parameter reads
    -> block layout, for a hosted target -> verified IR
    -> target layout, allocation and instruction selection
    -> assembly -> platform assembler and linker
```

The same IR feeds every native emitter, x86-64, arm64, RISC-V, Cortex-M
and Xtensa, for hosted executables and firmware alike; the
[capability inventory](capabilities.md) names the targets each supports and
their limits. The IR is expressed without machine registers, stack offsets or
instruction encodings. Each backend translates its operations into machine
instructions and supplies the calling convention and object-format details.
Xtensa's does so in two steps: its emitter writes RISC-V-form instructions
over words kept in memory, and a selector turns each into Xtensa
instructions as it is written ([target contracts](target-xtensa.md)).

There is a reason for having a representation between syntax and assembly.
The syntax already preserves nested statements and expressions. Repeating
that structure would leave every backend to rediscover evaluation order,
branch destinations and storage transfers. Lowering makes those decisions
once, in a form that can be inspected and verified before machine code enters
the picture.

## Items, blocks, values and slots

An IR unit contains the routines and data needed for a compilation, together
with shared descriptions of signatures, types and evidence tables. Four
terms describe its executable structure:

| term | meaning |
|---|---|
| item | A routine or a module datum. An imported routine can carry a signature without an executable body. |
| block | A straight-line sequence of instructions with exactly one terminator at the end. |
| value | The result of one instruction, usable by later instructions in the same block. |
| slot | Typed storage belonging to a routine, used for parameters, named results, locals and lowering's temporary storage. |

A terminator jumps to another block, chooses between two blocks, returns
successfully, exits with a declared failure, or traps with `Halt`. A loop is represented with
blocks and a backward edge. There is no separate loop instruction for the
backend to interpret.

A signature records whether its routine returns at all (infallible
`noreturn`, D231). A failure-only routine uses the usual failure slot
and branch. Its impossible success edge ends in `Halt` (D6304).
A direct or indirect call of one that does not is followed at once by `Halt`,
its block's terminator, which reports `unreachable` if a faulty callee
returns after all (D232). That `Halt` has control and trap effects, and the
verifier refuses a returning body with a nonreturning signature. Generic and erased evidence signatures retain
the same flag; it never becomes an ordinary IR value type.

An erased call of a concept that no conformance in the program answers has
no evidence table to load its function from, because no value of that `any`
type can be made. Lowering gives it no call at all: the block ends in `Halt`
at the call's site, before its arguments, as `compiler.unreachable()` does
(D377).

An instruction produces at most one value. Its position within its item is
also its value identity, so there is no separate register-like namespace to
keep synchronized. The verifier requires every operand to name a producing
instruction earlier in the same block. A slot has a different identity:
several stores can change its contents, and loads produce new values from it.

That distinction is central. Values describe individual computations; slots
describe storage whose contents can survive a change of block. A slot does
not promise a stack address. The backend may keep eligible storage in a
register, and simplification can remove redundant loads. The neutral
representation does not make that placement decision.

## Following a branch

The positive fixture
[`arm-scopes-are-siblings`](../compiler/tests/fixtures/positive/arm-scopes-are-siblings/program.ldn)
contains this routine. It returns `1` when `c` is true and `2` otherwise:

```landin
f: (c: bool) -> (r: u32) =
    r = 0
    if c then
        t: u32 = 1
        r = t
    else
        t: u32 = 2
        r = t
    end if
end f
```

The two declarations named `t` belong to different scopes. Lowering gives
them different slots; it does not identify storage by spelling. The named
result `r` has one slot shared by both arms and the return path.

Here is its complete compact IR dump, copied from
[`compiler/tests/lowering.ir`](../compiler/tests/lowering.ir). This is the
output of lowering, before evidence specialization and simplification:

```text
unit signatures 1 items 1
signature 1 (in bool) -> u32
item 1 ROUTINE f result u32 signature 1 params 1 slots 4 blocks 5 values 17
  slot 1 c bool param 1
  slot 2 r u32 return
  slot 3 t u32
  slot 4 t u32
  block 1 scope 5 BLOCK length 4
    1 NUMBER u32 0
    2 STORE slot 2 <- 1
    3 LOAD bool slot 1
    4 BRANCH target 2 alternative 3 <- 3
  block 2 scope 6 BLOCK length 5
    5 NUMBER u32 1
    6 STORE slot 3 <- 5
    7 LOAD u32 slot 3
    8 STORE slot 2 <- 7
    9 JUMP target 4
  block 3 scope 5 BLOCK length 1
    10 JUMP target 5
  block 4 scope 5 BLOCK length 2
    16 LOAD u32 slot 2
    17 LEAVE <- 16
  block 5 scope 7 BLOCK length 5
    11 NUMBER u32 2
    12 STORE slot 4 <- 11
    13 LOAD u32 slot 4
    14 STORE slot 2 <- 13
    15 JUMP target 4
```

The headers describe one routine with a Boolean input, a `u32` result, four
slots and five blocks. `scope` refers to a lexical scope in the resolver's
tables; `length` counts the block's instructions. The item header's
`values 17` counts all instruction identities, including stores and
terminators, even though those instructions produce no usable value.

Read `2 STORE slot 2 <- 1` as: instruction 2 writes the value produced by
instruction 1 into slot 2 (`r`). The number after `<-` identifies an operand;
it is not a literal. In contrast, the final `0` in `1 NUMBER u32 0` is the
literal being produced. `3 LOAD bool slot 1` reads `c`, and instruction 4
uses that value to choose block 2 when true or block 3 when false.

The true path is `1 -> 2 -> 4`. The false path is `1 -> 3 -> 5 -> 4`:
block 3 is a forwarding block containing only a jump to the `else` arm.
The dump lists blocks by identity, so block 4's instructions 16 and 17
appear before block 5's instructions 11 through 15. Execution follows the
terminators, not the printed order.

Both arms write slot 2, using separate slots 3 and 4 for their respective
declarations of `t`. Neither arm's loaded value crosses into the merge block.
Block 4 loads `r` afresh as value 16, and `17 LEAVE <- 16` returns it. The
initial store of zero and the loads through `t` are still visible because
this dump shows lowering before optimization.

The current IR has no phi instructions or block parameters: the mechanisms
many static single assignment representations use to select a value from
incoming edges. Storage provides that connection here, including for
expression results and short-circuit Boolean expressions. For `and`, the
right operand runs only on the edge where the left operand was true; `or`
uses the complementary choice. These are branches, not eager arithmetic
operations.

When the `and` or `or` is itself the condition of an `if`, a `while` or a
`when`, no answer crosses a merge. Each operand branches straight to the
block its value decides, and a `not` over one exchanges the two
destinations. Lowering makes the blocks that test the right operands before
it lowers the operands, so that each follows the test before it. A
condition holding a control expression keeps the slot form instead, because
that operand's arms could all leave and strand those blocks. A block nothing
reaches is malformed IR, so a loop likewise makes its blocks only after its
bounds or source, and a `while` whose condition does not jump only after
that condition.

This makes the initial lowering straightforward and its operand rule cheap
to check: block membership and instruction order suffice, without computing
which definitions dominate which uses across the graph. The cost is explicit
loads and stores around merges. Some disappear later, but this form does not
itself provide global value propagation or guarantee the fewest memory
accesses.

## Neutral operations, concrete target facts

Target neutrality means that the IR names a computation or a storage part
without prescribing its machine implementation. It does not mean that a
compilation can ignore its selected target.

For example, `usize` remains `usize` rather than becoming `u64` because the
compiler happens to run on a 64-bit host. Size and alignment operations retain
the shape being measured. Field access retains the identity of the field;
it does not carry a byte offset. The target layout machinery derives sizes,
alignment, padding and placement from those shapes and explicit target
facts. Source field order and physical placement order are separate facts.
An `offsetof` is the same kind of question: its measurement carries the
record's field run, its layout policy and the path of field positions, and
the backend answers it from the placement it computes for the target.

A `layout(c, packed)` record places fields at alignment one, so a scalar
inside it may be unaligned. A backend can tell from the shapes along a field
path, and an address slot that lowering forms for such a scalar is marked
unaligned in the IR, so a target whose ordinary loads need alignment moves
it a byte at a time while the others load it whole.

Target facts also enter verification and simplification where an answer
requires them. A folded initializer must fit the type that will hold it, and
folding a pointer-sized integer operation needs the target's width. This
does not require putting a register or an offset into the IR, or consulting
the host's pointer size.

The operation vocabulary preserves distinctions that affect behavior.
An application of a written type, such as `[]u8(text)`, lowers through the
same checked conversion as an application of an alias for that type. Its
source spelling adds no IR operation; exact representation extraction, text
validation and numeric conversion retain their existing operations and
origin facts.
Ordinary integer addition and wrapping addition are different operations.
A checked conversion and a range check are different too: conversion
can change the integer type, while a range check passes a value of the same
type through only if it satisfies the bounds. D232 marks range checks used
for representation validation separately: null pointer construction, malformed
text and reserved-bit patterns report `bad_conversion`; other bounds report
`out_of_range`. Rewriting and specialization preserve this flag, and proved
constant replacements remove it with the check. The verifier refuses it on
other opcodes. A range check keeps both bounds, but every backend tests
only an edge inside its type: `ptr(n)`'s check is `1` up to the largest
`usize`, and only the nonnull edge is emitted. A load of an atom-typed value
tests that its bits are one of its set's codes. A sealed slot is the
exception: a compiler temporary that nothing but loads, stores and the call
whose failure it carries names, which the verifier enforces, so it can only
read back a value of its set or a call's zero status. An atom
`match` keeps its subject in one, so the subject is tested once where it is
read and each arm only compares; every call's failure slot is one (D3176). A signed right shift describes
the language's shift semantics; the x86 emitter is responsible for handling
counts that the hardware would otherwise mask.

Instructions in an `unchecked` region retain the flag needed to omit the
particular runtime checks the language permits removing. The verifier limits
it to eligible operations. It supplies neither a new aliasing assumption nor
permission to disregard the source's static rules.

## Keeping data structured

The IR is more than scalar instructions and branches. Arrays, structures,
variants, function values and dynamic dispatch need enough information to
remain distinguishable before their physical representation is chosen.

Shapes describe scalar fields, fixed arrays, nested aggregates and variant
cases. Nominal identities distinguish declared types and their instances
even when their fields look alike. A path into an aggregate records the
successive fields and variant cases it traverses. The backend follows that
path through a target layout to obtain the final address.

Whole-array copy, clear and fill operations stay compact. Describing a
million-element array does not require a million field descriptors or a
million copy instructions. The IR retains element shape and length; the
backend decides how to perform the operation. Initializer contents are a
separate matter: an explicit static image can contain per-element values.

Aggregates generally travel through storage operations and internal address
carriers rather than becoming large scalar values. An internal address used
to pass an aggregate is distinct from a source-language pointer. In
particular, passing a value by an address carrier does not silently change
the source operation into an alias: the receiving routine copies the
aggregate where the calling contract requires it. The caller takes a snapshot
of its own only when a later argument may write storage, as a call or a
statement-bearing expression may; arguments that only read, form values or
trap cannot change the bytes before the receiving routine copies them. A
carrier addresses storage aligned for the parameter's shape: frame and module
storage by their layout, and storage reached through a pointer, slice or `any`
because [0430] makes a pointer's alignment the program's obligation. Each
backend therefore moves an aligned parameter into its fresh slot, or clears
it, by machine words, and keeps byte transfers for a byte-aligned extent.
An aggregate result's hidden address is formed from the caller's own storage
in the same way. An ordinary copy or clear relies on the same alignment
wherever its storage is: the part it reaches is aligned for its shape, a
byte-packed C record's parts at alignment one. The RISC-V backend moves it
by the widest unit that alignment allows, up to a register's width, and the
Cortex-M backend by words when it allows four; a whole frame slot may move
by the alignment its offset gives it. A direct `zeroed` internal
aggregate argument instead carries scalar zero in the same argument position;
the callee clears its own complete shaped parameter slot. Stored values still
carry addresses and are copied. C ABI arguments retain caller materialization
and C classification. Lowering emits zero carriers in the final call block,
after source-ordered argument evaluation, so later control-flow expressions
cannot strand a carrier in a predecessor block.

Under size and speed, `Landin.IR.In_Place` lets the receiving routine read
such a parameter where its caller keeps it when nothing could tell the
difference. That holds when:

- the routine only reads the parameter, and passes its address on only as
  another by-value argument;
- nothing it does before its last read can write memory outside its own
  frame: no store through an address or to a module datum, atomic access,
  assembly block, indirect call, call to an import, or direct call to a
  routine that may do any of those, which a whole-unit summary answers;
  or, at speed, nothing it writes can reach the argument at all, which
  `Landin.IR.Origins` answers for the whole program (D4761): every call
  of the routine is a direct call whose argument lies only in private
  frame slots, slots whose address goes only to calls that read it by
  value, write their result there or take it as an `inout` place they do
  not retain, and no `inout` argument or result destination of the same
  call may lie in them;
- for a parameter two words wide or narrower, a slice among them, the read
  is outside loops, where its copy costs more than reading through a carrier
  that may sit in memory.

A call's address of the parameter may pass through a slot that lowering
keeps it in across later arguments. At speed a read through that slot counts
as a read of the parameter, which is how an inlined copy reads a parameter
its caller passed on. The parameter's slot then
becomes an address slot holding the carrier, reached as an `inout` place is,
and keeps its declaration so a debugger still shows the value. Its former
shaped slot stays as its home: a zero carrier clears that home, and the
parameter addresses it. The same pass gives a call the storage of a slice or
`any` argument directly, instead of lowering's fresh copy, when nothing
between that copy and the call can write memory. `--optimize none` keeps
every copy.

The [experimental Landin pass](../compiler/landin/optimization/in_place.ldn)
also performs this parameter rewrite. Its slot records store the local
id of the anonymous home. The verifier checks the shape and source
location of each home and uses its original type to check calls.
Field and element operations in this representation carry an explicit
address mode, which changes along with the source bindings.

At speed the Ada pass also reads a local aggregate where its copy read from
(D4760). A local filled only by whole copies and otherwise only read, by
field and element loads, copies out, variant reads, its address passed by
value, except to a parameter `Landin.IR.Origins` fenced, or kept in an
address slot only read through, becomes an address slot holding the
source's address, and each copy into it stores that
address, when no write that could reach the source comes between a copy
and a read it reaches on any path: anything but a scalar store, a copy
into another such local, or a write to a frame slot no such copy reads and
whose address goes only to calls that read it or write their result
there. Address slots that only ever hold one frame slot's whole address are
read as that slot, and the forward walk checks every such local at once,
dropping those that fail until the rest hold. This is how a copied call's
aggregate result, the binding it initializes and a copied body's
aggregate parameter are read where the bytes lie.

Variant selection retains the selected case identity. Each backend derives
its padded payload extent, clears that payload and writes the tag; a bare
case writes only the tag. Inactive bytes and layout padding are unspecified.
Explicit whole-object `zeroed` still clears the complete object, and whole
copies still transfer the complete reserved extent.

Aggregate results currently retain separate named-result storage and the
successful-exit copy. The specification permits direct caller storage only
when equivalence for aliasing, partial results, failure and cleanup is proved;
that permission is not an implemented result-storage optimization.

Module data is also distinct from routine execution. A datum holds a static
value description or image, including nested contents and function
relocations where needed. Instructions used to describe a static value are
not startup code. They do not introduce execution before the entry point.
A datum written `link(thread)` is marked thread storage and is otherwise the
same item; the backend for a target with threads places it in the system's
thread storage and reaches it through the thread pointer, and the dump shows
it as `thread storage` (D496).

A program, one whose entry module declares a public `main`, gets an item only
for the module routines and bindings it can reach (D296), and an evidence
table only for the conformances it reaches. Lowering walks the checked
syntax before it creates any item, from the routines the entry module
defines and from whatever a linker, a C peer or an `assembler.block`'s text
may name: link symbols on data, public or linked C definitions, machine
conventions, imports' link names and placements. A firmware image, a
compilation given `--firmware-entry`, is walked the same way from what the
image starts from instead: the entry and `panic_handler` rather than every
routine of the entry module, and no machine convention that takes no
vector slot (D1358). A reached declaration
reaches every routine or binding a resolved reference in it names, every
generic instance its calls select and every conformance its selections,
`any` constructions and `for` loops read; an instance is walked in its own
checker view. Everything is still checked. What nothing reaches, in a
library module or the program's own, is not lowered, simplified, emitted or
assembled, so a module of a thousand public constants costs a program that
uses one of them a single datum, and a hello-world over `core/io` 64
routines rather than 546. A compilation without such an entry keeps
everything, since anything in it may be what its consumer came for.

A reached conformance does not reach every provider. A direct table's
entry is reached only by a reached `t.entry` selection naming it, in the
instance's own view, so a call of `io.out` lowers the provider's `out` and
none of its other `process` entries; the rest are absent entries, which
name no routine and keep their places (D484). An erased table, and a `for`
loop's iterable table, reach every entry, since an `any` value may have
any of them read. An erased call names a table only for its shape, since
it reads its function from the value's own: every erased table of a
concept has one layout, so the call names the first one the program
builds for an `any` construction, and the table its checker chose is
built, with every provider, only when the program builds none (D1358).

Even a reached entry need not be named by the emitted table. Each
table records its concept, and the backends keep entry N only where code
that can run projects entry N from some table of that concept (D374): the
concept rather than the table a projection names, because an `any` value
may carry any of its concept's tables. A root is a routine that something
other than a call names, a routine without parameters, or the panic handler.
Code that can run is what a root reaches through calls, taken addresses and
the routines an `assembler.block`'s text names by name or link name. So a
routine that only a left-out entry's target calls projects nothing, on a
hosted target too, whose startup and system calls are blocks as on any other.
An entry left out is a zero word in its place, so every offset D144 and
D147 give stays put, and the routine it named is linked only if something
else reaches it.

An array is storage, read and written element by element, with one
exception (D4560). Where the target and level hold an array of its size in
one vector register, which `Landin.Targets.Levels.Vector_Bytes` answers
(on x86-64 16 bytes at every level and 32 from `x86-64-v3`, on arm64 16
bytes, D4720; no other family yet), lowering gives [0590]'s element-wise
arithmetic on an array of fixed-width integer or float lanes as vector
values: a `Load` of a vector slot reads the whole array as one value
whose type is `Fixed_Array`, a `Broadcast` makes every lane a scalar
operand, a
`Lanewise` applies one scalar operation to every lane, and a `Store`
writes the whole answer back. Each of these carries its lane count and
lane type. A lanewise operation is a float add, subtract, multiply, divide
or negation, a float fused multiply-add of three operands, which
`compiler.fused_multiply_add` of three arrays makes where the level has
the instruction (D5174), or a wrapping add, subtract or multiply of integers, a
multiply only of lanes the level multiplies
(`Landin.Targets.Levels.Multiplies_Lanes`); a checked integer operation
keeps D209's loop, and so does every array whose size fills no vector
register. Lanes are independent and round as the
scalar operation rounds, so the values are the loop's to the bit. The
verifier holds every vector operation to agreeing lane counts and types
and keeps vectors out of every other instruction.

`Landin.IR.Vector_Slots` then says the other whole uses of a vector slot
as whole loads and stores, at `size` and `speed`: a whole copy between two
slots of one vector shape, a clear and a fill. The mark spreads across
copies and back from a fill to the array that supplied its lane when
both arrays have the same shape. A read at a constant position becomes a whole
load and an `Extract_Lane`, a write of one a whole load, an `Insert_Lane`
and a whole store, and an array literal written whole the first element's
`Broadcast` with each other element inserted, stored once. When
simplification folds an index such as `lanes - 1` to an in-range constant,
the pass revisits indexed reads and simplification forwards the new
whole loads in the affected routines. This gives arm64's indexed `fmla`
the lane directly from the panel vector in a dense product. A slot that
nothing else names is then held in a vector register like a float slot,
across blocks though not across a call, so a loop's sums need no frame
cell. One element read at a run-time index or a taken address keeps the
slot in its frame cell, which the whole loads and stores still read and
write; there a literal's element stores are not joined past a call or an
access through an address, which could read the cell between them
(D5579).

At `speed`, on a hosted x86-64 or arm64 target, `Landin.IR.Loop_Vectors`
then runs a counted loop over slices on a vector register's lanes (D4780).
It makes three more forms, all at once in the copy of a loop: a
`Load_Indirect` whose lanes are not zero reads that many adjacent elements
at its address as one vector, and a `Store_Indirect` of a vector writes
them; `Lanewise` also applies the bitwise operations, complement, an
unsigned shift by one scalar amount, its second operand, and `Equal_To`,
whose lanes are all ones where the two lanes are equal; and `Any_Lane` is
a bool, true when some lane of a mask is not zero. A loop qualifies when
its head compares a `usize` counter with a bound it never changes and its
latch steps the counter by one, up or down. Each value of its body is
uniform, the same for every iteration a vector covers or an element
address that differs only by position, or one per lane, computed as the
scalar operation computes it. A slot carried from one iteration to the
next keeps the loop scalar, so no sum is reordered; another slot it steps
is stepped on every path through an iteration by an amount the loop never
changes, read before its step. The copy computes an index sum once a
vector and unchecked, so a checked one is taken only as a checked access's
own index or a step, which the guards bound (D5577).

The pass leaves the loop as it was and puts a copy before it. The
preheader's jump goes to a chain of guards, each a block whose branch
goes on or to the original loop's head: the loop runs, a vector's worth
of iterations remain, every other stepped slot steps by one, one whose
step is checked and indexes no checked access does not overflow while the
copy runs, each checked
access is in bounds for every iteration the copy runs, the slice written
does not start just past a slice read in the loop's direction, and, by
D4781, no field the loop reads of storage whose address is taken lies in
what is written. The last guard block broadcasts each invariant a lane
operation reads into a vector slot of its own, and jumps to the copy's
head, which runs on while the counter has not reached where the whole
vectors end. The copy has a block for each block of the body, lane slots
for the slots written with lane values, and a latch that steps the
counter and each stepped slot by a vector. When it ends, or a search's
lanes find a match, it jumps to the original head, and the original loop
runs what remains. A vector is the level's widest register, but a
search's is 16 bytes at every level, since the original loop reads the
matching vector's elements again (D5159). The copy's blocks and slots come after the routine's
own, so no identity the routine had changes; layout then places them.

```text
preheader -> guard -> guard -> ... -> broadcasts -> copy head <-----+
               |        |                           |    |          |
               v        v                           |    v          |
         original head <----------------------------+  copy body ---+
             |   ^
             v   |
         original body: the tail, and every iteration when a guard fails
```

A loop that carries a value, such as a sum, or converts, calls or checks
its integer arithmetic stays scalar there. `Landin.IR.Step_Vectors` runs
next (D6160) on x86-64: a loop counted the same way, `counter < bound` stepped up by
one, whose body is a chain of blocks each jumping to the next and holds a
float division whose operands differ from step to step, gets one block in
front of it that runs a vector's worth W of its steps. The block is the W
steps one after another with each read of a slot taken from the write
before it, so the steps' instructions read values rather than slots; the W
steps' divisions are then one `Lanewise` division over a vector made by
`Broadcast` and `Insert_Lane` from their operands, and a float operation
that reads such a vector's lanes and otherwise only values every step
shares or W adjacent elements of one slice becomes one too. Each step reads
its lane back with `Extract_Lane`. The block's instructions are ordered by
their steps as far as what they read allows: an instruction that can trap
keeps its order among the others that can, a read of memory never moves
before one, the body writes no memory, and the sum each step adds to is
still added in the steps' order. A guard once before the loop asks that W
iterations can remain at all, and one before each W steps that the counter
is below the bound less W − 1. The original loop runs the rest.

Each adjacent vector load has its own address slot so the backend can
fold that address into the load even when the tail uses the original
slot. On x86-64, a consecutive chain that fills every lane in order can
pack pairs directly when the scalars are in registers, the intermediates
have no other reader and the chain stays in one register. At `x86-64-v3`
four doubles take two unpacks and a join. For eight singles each half
also takes two single-lane inserts. When every extraction feeds just
the following scalar addition in registers, the first lane is already
in place and one extraction serves the entire upper half. The additions
keep their order and operand positions.

## Calls, evidence and failure

A function value needs more than an address. Its signature descriptor
retains ordered parameters and results, their shapes, and the applicable
calling-convention and failure information. Direct calls name a routine as
well as a descriptor; indirect calls carry a descriptor even when the
concrete routine is unknown. The verifier can therefore check a call without
mistaking every pointer-sized quantity for a compatible function.

One operation gives a pointer-sized quantity a descriptor on purpose. A C
function type applied to an address, as a loaded library's symbol is found,
lowers to a range check that traps on zero followed by `Code_Address`, which
changes no bits and carries the C signature the source named. Unlike a
function address it names no routine, so nothing about the callee is known
and no call through it is resolved to one. The verifier admits it only from
a plain `usize` and only with a C signature. The way back, `usize(f)` of a C
function value, needs no operation of its own: it is the ordinary integer
`Conversion` of the value's word to `usize`, whose result carries no
descriptor, so what it gives is an integer and never again a function until
`Code_Address` makes one.

Landin's concepts describe required operations. Evidence tables supply the
implementations for a particular type. The IR describes those tables and
their ordered entries, and has operations to obtain a table address or
project a function from it. An entry index remains a semantic identity until
the backend turns it into an offset.

An `any C` value packages an object with evidence for concept `C`, allowing
runtime selection. The IR retains the represented shape and the relationship
between the selected function and its receiver. Verification checks that
relationship; an erased call cannot freely pair a function from one
projection with an unrelated receiver. The receiver is the object's address
whether the entry takes `self` as a pointer or takes a record by value: an
aggregate parameter already travels as the address of its storage, which the
receiving routine copies, so the erased signature replaces that parameter
with the same address word and the verifier holds it to the represented
record.

An `any C` converts to `any P` for a concept P that C builds on (D1949) by
keeping its data word and replacing its table word. The new table is the
same type's erased table of P, whose address C's erased table holds in a
parent cell after its entries, one cell for each concept C builds on
(D1968). `Evidence_Parent` reads that cell from a table word, naming it by
position as `Evidence_Function` names an entry; the backend turns the
position into an offset past the entries. Only a concept some `any` is
converted from has the cells, and the verifier holds each to an erased
table of the same represented type.

Declared failure is separate from ordinary results. A call can have a
failure slot, and a failure test selects the subsequent control flow; at
`size` and `speed` every backend makes that test the branch after it and,
when only the store of the call's result lies between, reads the status
from the register the call left it in rather than loading it (D3175). A
failure exit carries an atom belonging to the declared error set. The
backend chooses the physical success and failure carriers. These explicit
edges represent recoverable language-level outcomes; they are distinct from
runtime traps such as a failed arithmetic check.

## Verification and optimization

The experimental [Landin verifier](../compiler/landin/verifier/graph.ldn)
checks the comparison reader's unit after lowering and again after
each isolated optimization. It uses the checked program for types, signatures
and instance substitutions. It validates the table ranges before
following local references, checks operations and static images,
and walks each routine from its entry to check reachability and
initialization of local address slots. Its caller supplies two
scratch arrays, each with one word per block in the largest routine.

The experimental [distinct scalar pass](../compiler/landin/optimization/transport.ldn)
keeps the checked nominal types and records the scalar carrier for each
eligible type in the IR. The old slots keep their numbers. A parameter
can now name an appended scalar slot, and a scalar result can displace
the leading hidden destination. The verifier checks the mapping against
the signature, checks calls with the new carriers and rejects storage
access through a home described solely by its scalar piece.
[General rewriting](../compiler/landin/optimization/rewriting.ldn)
rebuilds the reachable block, instruction, operand and assembly runs.
An insertion can use an earlier insertion in the same block.

The experimental [specializer](../compiler/landin/optimization/specialization.ldn)
uses a routine's [dominator tree](../compiler/landin/optimization/dominance.ldn)
when a call saves its callee in one block and reloads it in another.
It can follow a private slot across that boundary if the slot has one
store and that store's block dominates the load's. An assembly output
counts as a write. The pass proves incoming evidence across the unit
before choosing which calls to make direct. Removing an unread evidence
argument can make another table unread in the caller, so removal repeats
until the remaining signatures are stable. The verifier checks the
surviving bindings and rejects references to omitted slots.

The following pipeline describes the Ada compiler used by `refine`.

Verification runs in release builds as well as debug builds. It checks the
unit lowering completes and the unit the optimization passes leave, before
backend use. Where in between it runs depends on how `refine` was built
(D4480). The debug compiler, which the test program, the test lanes and
the build-modes comparison run, verifies the output of each pass that
changed the unit, so a pass's defect is refused naming that pass; scalar
replacement runs first inside simplification, whose output verification
covers both. The release compiler, which people run, verifies once after
the last pass, and only when a pass changed the unit: each pass's own
verification was more than a third of a release compile of a regular
expression program, and the bytes emitted are the same either way. A
fault found there is refused as a compiler defect "after the optimization
pipeline", and the debug compiler names the pass. A pass's `Run`, which
tests call on their own units, verifies its input first in both builds.
The stage report shows the passes and that last verification as the
`optimization` and `verification` steps of its `emission` row. It
checks storage runs and identities before dereferencing them, then block structure,
reachability, operand order, type agreement, signatures, shapes, paths,
evidence and static images. Pointer-provenance verification indexes stores
and reads, then, for each read that precedes every store to its slot in its
own block, walks back from that block through predecessors until a block
that stores the slot, and keeps the first read a path from entry reaches in
block and instruction order. Walking back costs the blocks between a read
and the stores before it, where a walk forward from entry for each slot
cost every block up to the store, and grew with the square of a long
routine. Its heap scratch grows with blocks, slots, values and pointer
uses, and holds no table of blocks by slots.
Successors come directly from validated terminators, so constructing a graph
introduces no automatic queue or returned graph temporary. Array byte sizes
and use counts are checked before allocation; partial allocations are released
on faults and host-resource failures. An item with no pointer reads needs no
slot/value dataflow scratch, but still receives signature, true reachability
and ordered pointer/storage checks. There are no additional per-item block,
value or slot caps; D247's existing source limits remain unchanged.

This is structural and semantic consistency checking of a compiler data
structure, not a proof that compilation preserves every program's behavior.
Source diagnostics belong to the frontend. Malformed IR at this boundary is
a compiler defect, and the tests deliberately construct malformed units to
check that they are rejected. Recorded lowering and executable fixtures test
different things: what the compiler produced, and how the emitted program
actually behaved.

Before anything else, at every objective, `Landin.IR.Distinct_Scalars`
gives a `distinct` type over a plain scalar its base's transport (D4840).
Lowering keeps such a value as a one-field nominal record, which would go to
a call as an address and come back through a hidden result address. The
pass rewrites the signatures that name the type so the parameter or result
is the base scalar; each caller reads the value where its address pointed
and stores a returned one where the hidden address pointed, and the routine
carries the parameter or result in the scalar. Where only the declared
slot's own field loads and stores name it, those become loads and stores of
the scalar, and the slot, which keeps the nominal, is described by the
scalar as its one piece (`First_Piece`), so a debugger still sees a formal
parameter of the distinct type; otherwise the routine stores the incoming
value into the slot on entry. The inliner renumbers a copied slot's piece
with the slot. A whole copy or clear of the type becomes one
load and one store, through the frame slot an address slot only ever holds
where there is one, and the address temporaries this leaves unread are
dropped, so scalar replacement can split the slot. At `speed` a copy out
of memory stays a copy, which `Landin.IR.In_Place` then reads where the
bytes lie. A type keeps the aggregate convention when an erased table
represents it, or when an import, a link name, a machine convention or a
variadic signature names it, since something outside the program may rely
on that transport; a C signature already passes the base. A result that
can fail keeps its hidden address.

Specialization currently proves incoming static evidence where it can and
replaces eligible indirect dispatch with direct calls. It retains existing
instance entries and the working indirect fallback for unknown or exposed
entries. Once every dispatch through a proven instance's table is direct,
nothing in the instance reads the table. Specialization then removes the
table's hidden parameter, and every call of the instance stops passing it
(D6957). With `--specialize=off`, nothing is dropped. Specialization creates no new semantic instances: generics and
dynamic dispatch must already work without it. Its profitability policy,
D211's, charges an instance's weighted operations as growth under size and
none, where unspecialized instances can share one body; under speed a
rewrite inside an existing instance counts no growth. An instance is not an
export: a public template gives its instances no symbol of their own, so
only a function value, an image or an evidence entry exposes one.

Lowering makes two kinds of routine with no source of its own, and both
are ordinary routine items. A table entry whose provider is generic gets a
routine that binds the provider's evidence and calls it. An entry a
conformance hands `through` a field or a routine (D1363) gets one that
puts the field, or the routine's result, in the holder's place and calls
that provider's entry, or dispatches on the `any` the field holds. Each is
named after the declared routine it reaches, where there is one, carries
its conformance's source
position, and is filled after every declared routine, in the order it was
made. Specialization that proves such an entry's table calls the routine
directly. A routine an evidence entry names keeps its body for the table,
and a direct call of it is still copied, as any other is (D3196).

At `--optimize speed`, `Landin.IR.Inlining` then replaces a direct call
to a small routine with a copy of its body (D339). First, a call of a
routine that only hands its parameters on to one other routine and returns
what that returns, as a generic routine's instance often does, becomes a
call of that other routine (D3197); at `--optimize size` that is all the
pass does, and a forwarder no call reaches is not emitted (D3218). The routine must have a body, the
ordinary convention and Landin's own transport, and weigh no more than a fixed bound of those weighted
operations, where a load or store of a scalar slot nothing addresses
weighs nothing, since allocation keeps such a slot in a register, a loop
or not (D2100, D3216). Its address may be taken: the routine
keeps its body for whatever reaches it by address (D3196).
Copies are made in up to three rounds (D4540): after the first, each
round considers only the calls inside the copies the round before it made,
so `mem.length` inside a copied `mem.get` is copied too, a routine that
already has copies of its own is copied with them, and a call of a
routine inside that routine's own copy stays a call. A caller
grows by at most the larger of a fixed floor and its own weight, across
all the rounds, and calls inside loops are copied first. The call's block ends by storing each argument into the copy of its
parameter, copying or clearing a by-value aggregate as the routine's entry
would, or reading it where the caller keeps it when the routine only reads
it and nothing can write that storage while the copy runs: in the slot
itself when the caller kept only that whole slot's address for the call,
dropping the address it no longer takes, so scalar replacement can split
the slot (D3215) and describes the copied parameter by its pieces (D3217). A scalar
parameter the routine only reads, given as a load of a caller slot that
only its own loads and stores name, is read in that slot when no store of
it lies between the load and the call: the copy cannot write it, so no copy
of the argument is made, and the debugger describes the parameter through
the slot's own location, a register where allocation holds one (D4701,
D4702). A load of a temporary that lowering filled from such a slot earlier
in the block, with neither stored since, reads that slot instead (D4709):
`sum += f(i)` keeps `sum` and `i` in temporaries across its call.
A parameter the routine reads as a whole vector is read in place only in
a whole array slot of the caller's, which the copy then reads as a vector
slot too, and has no alias, which would keep the slot in its frame cell
for the debugger (D5176).
A routine that writes nothing but its own frame reads any storage its
call was handed where it is, through an address slot: an `inout`
parameter's storage, a field of it or of a frame slot, or what an
enclosing copy reads in place; a call handed storage an address reaches
for any other routine stays a call (D4542). A parameter the
caller passes as a constant is read as that constant, which is what lets
simplification fold the copy. The copy's blocks come next in the item, its
one return last, and the rest of the caller's block after them; values that
crossed the call wait in slots, constants and loads of such a slot that
nothing stores up to their last use are made again (D4700), and the call's
result is read from the copy's result slot. A routine that can fail is
copied only at lowering's failure test after its call: its `fail` stores
the atom into the call's status slot and jumps to the failing block, and
its return to the other. Each copied block, slot and source alias names
its `Inline_Site` — the routine, the call's origin, the call's scope and,
for a copy made inside another, that copy's site as its parent — and every
copied instruction keeps its own origin, so its traps and line rows are
the routine's. Debug emission turns a site into DWARF's inlined
subroutine, nested inside its parent's. Firmware targets, Cortex-M, RV32 and Xtensa, are left alone:
no firmware debugging contract describes an inlined frame. Every direct
call the pass considers goes into the build report's `copies`, copied or
kept, with the rule that decided it and, for a call inside a copy, the
routine whose copy it stands in (D4541).

Scalar replacement runs at size and speed, as the first step of
simplification, whose output verification, in a debug compiler, covers
the two passes in one walk; at speed
that is after inlining, so an inlined copy's slots are split like the
caller's own, and each piece keeps its slot's inline site. A slot
holding a slice, or a record or fixed array of at most four scalars, is
otherwise reached only through field loads, field stores and whole copies.
Forwarding, the proofs of checks and a backend's register allocation see
through none of those. When every use of a local slot names one of its
parts or copies or clears it whole, the pass gives each part a scalar slot
of its own: part accesses become ordinary loads and stores, a whole copy one
load and store per part, and a clear one store of zero per part. A taken
address, an internal address carrier, a partial copy, a nested path, a
routine's result slot or a source alias keeps the slot whole; D94's callee
copy then still reads complete storage. A parameter the routine never writes
stays whole as its caller's copy arrived; at speed each part a loop reads is
copied out of it once on entry, where a backend can keep it in a register.
The copy's one store comes first, so a check's proof still sees the
parameter's part through it, and the parameter, now read only on entry, may
then be read in place. Parts with packing, atom codes or an erased receiver
are left alone, so every load the pass rewrites carries no check and no trap
moves; a slice's bounds checks read its length from the new scalar slot.
Size keeps declared variables in their frame cells and splits only compiler
temporaries. The pass finds cycles by a strongly connected component walk and
scans the instructions and slots a bounded number of times.

D7277 extends the speed pass on x86-64, arm64 and RV64. A small plain
result record written by parts and read in a loop gets scalar pieces.
Every successful return copies them into the original result record.
For a single `inout` record the pass follows direct field addresses
through their private carriers. All indirect accesses must resolve to
those fields, with no call or other possible writer. A cached field's
accesses must share one loop block and begin with a read before any
possible trap in it. A guard copies the field on the first visit to
that block. A zero trip or an earlier return skips the read (D227).
One field can change. If the routine
can trap, that field keeps its loads and stores. Otherwise its scalar
piece goes back to memory at each exit, guarded by a flag set on update
so an early return or a zero trip adds no write. Full debugging disables
both transformations.

Simplification folds supported constants, forwards eligible local slot
values, simplifies known branches and removes unused computations when
their effects allow it. A read of a module value that is not `mut` folds to
the static image every backend emits for it, measured for the selected
target, and a measurement [0370] asks for folds the same way; a module
value defined outside the program, given a link name or placed keeps its
read. Values remain block-local. Forwarding hands a load
the stored value itself, so floating-point and pointer slots forward too:
the bits, and a pointer's pointee, are the ones the store verified; so do
a function value's slot and an atom's, whose code its own load from memory
checked, so a comparison of `record.state` checks it once (D5920). A
compiler temporary whose loads were all forwarded, such as the slot that
carries a binary operation's left operand, loses its stores. At `size` and
`speed` the same rule applies to a named local and the pieces scalar
replacement makes of it (D6632). With `--debug=full` these keep their
stores as the variable's home. A result slot always keeps its stores.
A slot is eligible only while
nothing names it except as a load or store target: any instruction that
addresses it, reads or writes it through another opcode, or names it as an
assembly output leaves it in memory. So no call, element or indirect store,
or memory event can reach an eligible slot, and its forwarded value survives
them all until the slot's own next store, the end of the block or an
assembly block, whose text is opaque. A later load of a slot that nothing
stored to in the block is not replaced by the first one, which would only
stretch a value across code that has no register left for it, but it is
numbered the same. Overwritten stores are dropped only between calls,
because the debugger shows a caller's variables while its callee runs.
On hosted targets a load through an address slot right after a store
through it, from the same address with nothing between that writes memory
or calls, reads the stored value, and a load of an address slot that
nothing uses goes (D4717); an unchecked narrowing of `x & mask`, where the
mask keeps every bit the narrowing keeps, narrows `x` (D4704). The
effects model treats reads, writes, calls, traps, control flow and required
instruction adjacency conservatively for everything else. An unused result
alone is not enough to delete an operation: a possible trap is observable.
Floating-point reassociation and assumptions invented from `unchecked` are
outside these rewrites.

What nothing reads goes in one demand after every other rewrite of
simplification, on every target (D5920). It starts from the instructions
an observer sees and keeps the operands of each it keeps. A store to an
eligible slot other than a result or debugger home is kept only when a
kept load reads the slot, and a
load kept later keeps that slot's stores then, so a function's or an
evidence table's address stored for a copy's parameter that
specialization made direct goes with its load. A field, a referent or a
module value read from memory and not used goes unless its type is an atom
set, whose code the backend checks as it loads it; an operation whose one
check edge is proved or waived has no effect left, nor has an address
with no index. Each value and each store is visited once.

Within a block, value numbering gives a later pure operation the value of an
earlier identical one: the same opcode, type, flags and metadata over
operands numbered the same, hashed so that the pass stays linear; the hash
mixes in the storage an operation reads and the field it selects, which
otherwise put the address of each of a record's fields in one chain. That
includes checked operations, an index's bounds check among them. By [1960]
a check that fails stops the program where it stands, so once the earlier
operation completed, the later one cannot fail. Removing the later one is
that proof; its unchecked flag is never set to record it. An
operation in an `unchecked` region proves nothing for a checked one, so the
flag is part of what must agree. An address through an address slot is the
same only while no store has changed that slot and nothing else can reach
it. Loads, stores and calls are never replaced this way. Equal integer
constants in a block count as one operand for this comparison, though each
stays where it is read (D2248), and a constant left operand of a
commutative integer operation is moved to the right first (D2247), so the
four `4 * t` of SHA-256's load loop are one product. Integer identities
such as `x + 0`, `x * 1`, `x & x` and `x == x` reduce to their operand or
answer; none is applied to a float, where `-0.0 + 0.0` and a NaN's
comparison with itself say otherwise. On x86-64, arm64 and Cortex-M an
`|`, `^` or `+%` of `x << n` and `x >> (w - n)`, for one unsigned value x
of 32 or 64 bits and a constant n, becomes `Rotate_Left`, an operation
lowering never makes, which x86-64 and arm64 select as `rol` and `ror`
(D1624) and Cortex-M at its Thumb-2 levels as `ror` or, for a pair, two
shifted-operand `orr`, at armv6-m as `rors` through a register or
Thumb-1's shifts and `orrs` (D6938). With Zbb or Zbkb (D7579), RISC-V
also forms the rotation for values up to the register width. The backend
uses `rori` at register width and `roriw` for 32 bits on RV64, with a
right count of `w - n`. A shift nothing reads is then removed, since a
shift traps only on a negative amount.
On x86-64, arm64 and RV64 the high word of a `u64` product written as
four products of 32-bit halves, as `core/bits`' `multiply_wide` writes
it, becomes `Multiply_High` of the two words (D4820). Lowering also
makes it directly for the high word of a 128-bit product on those targets
(D7901). Arm64 selects `umulh` and RV64 selects `mulhu`.
On x86-64, `mul` leaves the high word in `%rdx`. With BMI2, `mulx` can
write it straight to a distinct result register. Both forms leave the
low word in `%rax` for a wrapping product of the same registers.
No step of the four products can overflow, so their sums and
products are marked proved and go with the demand once nothing else reads
them; the 32-bit targets keep the products, which is how they multiply.
RV32 alone also forms it one width down: the high word of a `u32`
product written as four products of 16-bit halves becomes `Multiply_High`
of two `u32` values, which RV32 selects as `mulhu` (D7941); the
other 32-bit targets keep the products.
A `u128` or `i128` product is lowered to the same four products for its
high word and to one wrapping `u64` product of the two low words for its
low word, made after the high one so that x86-64 takes the low half its
`mul` left (D7883). On x86-64 that reuse compares only operands held in
general registers, never a constant such as the zero upper word of a
widened `u64` (D7881).
Integer identities fold what the wide words leave: a product by zero and
`x & 0` are zero, `x & m` with every bit of its type set is x (D7882), a
comparison already known is the number 0 or 1 when converted to an
integer, and a shift by a constant at or beyond the width is zero, as
[0320] says (D7883). A wide shift by a written amount thus moves whole
words and shifts each by a constant.
On the same three targets, once forwarding has given a load through an
address slot the address itself, a load of a `u64` or `u32` through the
address of a whole `f64` or `f32` slot, or of a float through that of an
unsigned word, as `ptr(usize(addr x)).val` reads a float's bits, becomes
`Bit_Cast` of a load of the slot (D5141). The address, its null check,
the pointer and the declared binding nothing reads that held it go, so no
address of the slot is left and it may live in a register; the backends
select `movq` or `movd`, `fmov` and `fmv`. A view read twice, or written,
keeps them.

After those rewrites, one pass applies identities that may make an
instruction the source never computed (D2447). `(x & y) ^ (x & z)` and
`(x & y) | (x & z)` become `x & (y ^ z)` and `x & (y | z)`, and the
choice `(x & y) ^ (~x & z)` becomes `(x & (y ^ z)) ^ z`, on every target,
when the ANDs and the complement have no other reader; the two `x` are
one value or two loads of one slot part with nothing between them that
could write it. The later AND is rewritten in place and the choice's new
AND is inserted before the result by the arena rebuild, which takes a
list of insertions beside the instructions it keeps. Two rotations joined
by `^`, `|` or `&`, `rotl(a, m) op rotl(b, n)`, become
`rotl(rotl(a, m - n) op b, n)`, so SHA-256's three rotations of one value
turn a single temporary, which x86-64's two-address code then copies
once rather than three times (D2448).

Values remain block-local, but a constant reaches across blocks through a
slot (D2148). A slot that nothing names but its own loads and stores, and
that has one store, of an integer, bool or atom constant, holds that
constant wherever the store's block strictly dominates, since every path
there passed the store and nothing else writes the slot. Each such load
becomes a copy of the constant, so `for t in usize(0)..<64` compares `t`
with 64 rather than with a slot carried round the loop, which x86-64
reloaded from the frame each iteration; the compiler temporary that held
the end loses its store, and the proofs below see a constant. A float
constant stays in its slot, where a register can hold it across a loop.
The sweep does the same for a copy's slot whose one store's value it has
just folded to a constant, for the loads it reaches after the store
(D4543):
a copy's parameter given what the copy around it computes, `7 % 64` in
`random.next`, is then a constant in the next copy, and the shifts there a
rotate.

A check can also be proved across blocks. A comparison whose branch is the
only way into a block bounds there the slots it compared: `at` in
`while at > 0 do dec at`, `left` and `right` in
`while left < right do inc left dec right`, and `i` in
`for i in first..<lenof s do s[i]`, whose end is a slot stored once, in a
block that dominates the loop, from the length of a slice nothing in the
routine writes. The bound holds in the block's whole subtree of the
dominator tree unless a store to one of those slots can reach a use there
without passing the block again; otherwise it holds only in the block
itself, before the block stores to them. A value's type and what produced
it bound it too. A contradictory comparison is conservatively bounded at
the type's extremum, without stepping outside its numeric range or requiring
the pass to prove the branch unreachable. A checked `x + k`, `x - k` or
`x * k`, for a constant `k`, that did not trap lies within `x`'s bounds
moved by `k`, so `t - 15` for `t` below 64 indexes a `[64]` array and
`4 * t + 3` for `t` below 16 neither overflows nor needs its own bound
(D2207). A counted slot, stored once with a first value and once with
its own content plus a constant at least zero, in a block the first
store's strictly dominates, is never below the first value's least: `t`
in `for t in usize(16)..<64` is at least 16, so `t - 15` cannot
underflow. That holds only if the step cannot wrap, which the walk
learns when it reaches the step, so a proof resting on it is applied
after the walk, and only when the step is checked or the bounds there
leave room for its constant. A slot stepped instead by its own content
less a constant counts down and is never above its first value, so when
that is a slice's length, `at = lenof s` and then `while at > 0 do dec
at` reading `s[at]`, the element is within the slice (D2491); x86-64
then makes no load of a length only proved checks name (D2492). A `u8` widened to `usize` is always inside a `[256]`
array, and an index that passed a fixed array's check in a block passes any
at least as long later in that block and is at most that length less one,
so `line[width]` then `inc width` cannot carry (D2816). Of two slots
counted up from one block, one is at most the other before its own step
when it starts no higher, steps no further, and cannot step again before
the other has: `inc index` under an `if` inside `for at in 0..<n` never
passes `at`, so it cannot carry either (D2817). A slice's length times
its element's size fits a `usize`, so an index below the length of a
`[]f64` is at most an eighth of the largest `usize`, and `i + j` of two
such indices cannot carry (D4740). Two varying operands of `+`, `-` and
`*`, and a unary `-`, are bounded together, and the bounds pass through
a conversion, a division by a constant and an unsigned value less a part
of itself, `x - ((x >> 1) & m)` (D4742, D4743); a slot holds the bounds
of everything stored into it (D4741). After a call of a routine that
returns only when one bool argument is true, `panic.require`, that
argument's comparison holds, through an `and` too (D4745). A field read
through a slot and stored in an eligible slot is that slot's content where
a later block entered only from the one before it, on a way with no write
of memory, call or store to the slot, reads the field again, and the read
becomes a load of the slot; a value a block stored last in an eligible
slot names that slot on the edges out of it. So `core/mem`'s guard `index
>= length(store)`, its length stored by the copy of `length`, proves the
range check of `store.prefix[index]` on its false edge (D5921). A shift whose
amount is proved at least zero and below the width is marked so, and
the backends leave out its width test (D4744). Such a check cannot fail, so its
instruction keeps its operation and is marked unchecked, which every
backend reads as no check edge. The flag set by an `unchecked` region is
never read as a fact. The dominator tree is Lengauer and Tarjan's, in
O(E log V) work, and each bound then costs a binary search over the blocks
the stores to its slots can reach.

Under size and speed, `Landin.IR.If_Conversion` then turns some branches
into choices (D338). A block that ends in a branch whose arms meet again,
each arm at most one block, computes both arms itself when neither can trap,
call or touch anything but a private slot: a scalar that nothing names but
its own loads and stores. It picks each stored slot's value with `Choose`, an
operation lowering never makes, stores it, and jumps to where the arms met;
nothing reaches the arms' blocks then, and compaction drops them. A checked
`x = x + k` in an arm whose other side leaves `x` alone qualifies too, as
`x + (if c then k else 0)`, because that addition traps exactly when the arm
would have. So `if a < b then inc n end if` becomes a comparison, a choice of
one or zero and an addition, with no branch. A check, a call, a memory access
or a division in an arm keeps the branch, and so does a condition computed
from a slot an arm stores, such as `inc at if at == n then at = 0 end if` in
a loop, where each choice would wait on the one before it. Each arm is held to six operations
besides constants, loads and stores, and the work is linear in the routine.
x86-64 selects a choice as `cmov` or `setcc` and arm64 as `csel`, `fcsel` or
`cset`, each on the flags a comparison right before it leaves when that is
the comparison's only use. A wrapping `u64` sum below either addend
indicates a carry. A minuend below its subtrahend indicates a borrow.
Both backends can take those tests from the arithmetic flags across
plain word moves in one block. A second subtraction can consume the
borrow with `sbb` or `sbc`. The two machines give the carry flag
opposite meanings after a subtraction. A borrow sets it on x86-64 and
clears it on arm64.

For a wide product followed by one or two such updates, the selectors
also recognize the straight-line blocks of a limb loop. Each interior
block must be entered only from the preceding one. The selectors check
every use of the intermediate words before replacing their stores and
reloads. Arm64 starts the low product before the high one. BMI2 x86-64
reads the source limb directly with `mulx`. Both read the operands before
writing the result and leave the high word in the next iteration's carry
register. When subtracting a product, a borrow *increases* the high word
owed, so that step uses `adc` on x86-64 and `cinc` on arm64.

The RISC-V backend, for RV64 and RV32, and the
Cortex-M and Xtensa backends select no conditional move: they use the
condition's own zero or one for a choice of one or zero and branch around
one load for any other. Xtensa has `moveqz` and `movnez`; the backend does
not use them.

At speed, `Landin.IR.Hoisting` then makes a hosted target's loop-invariant
values once before their loop (D2149). A loop is a back edge's natural
loop, and a value belongs to the innermost loop holding its block; the
loop qualifies when exactly one block outside it reaches its head, and
reaches it by a jump, which makes that block its preheader. An operand is
invariant when it is an integer, bool or atom constant, or a load of a
private slot that no block of the loop stores; a value is invariant when it
is a float constant, or an operation over invariant operands that cannot
trap, call or touch memory: bitwise, wrapping, compared or chosen integers,
`unchecked` integer arithmetic, unsigned shifts, float arithmetic, which
never traps, and a conversion that cannot trap and changes the
representation, an integer to a float, an f32 to an f64 or an integer to a
wider one holding every value of its type (D4713). An invariant number that something staying in the loop reads
is made again at the end of the preheader, before its jump, and stored in a
new private slot; the loop loads that slot where it made the value, and
what made it there and nothing else reads is dropped. Nothing that moved
can trap, so a loop entered and left at its test has only made a value it
did not use. A held value takes a register over the whole loop, so each
loop moves values only while the slots it reads before writing, with the
values already moved, number fewer than the target's budget: four integer
and thirteen float registers on x86-64, twelve and sixteen on arm64, ten and
sixteen on RV64, which offers its floats eighteen float registers (D3696). x86-64 moves no float out of a loop
that calls, since SysV preserves no XMM register across a call. An integer
constant a backend takes as an immediate stays, except on RV64, whose
branches compare two registers: there a constant other than zero that a
loop compares with is moved too. Equal constants moved out of one loop
share a slot. An element access that indexes a whole array of plain
scalars, a frame array that is not a parameter or a module datum, reaches
it instead through an address slot the preheader fills with the array's
`Storage_Address`, one slot for each array a loop indexes, within the same
integer budget. arm64 does this for both, since it forms either address
with an instruction of its own each time; x86-64 only for a datum, whose
`leaq` it saves, since it indexes a frame array from rbp in the access
itself; RV64 measured no better with either. An element's address,
an unchecked `Storage_Address` with an index and no path below the
element, is invariant too when its index is and its base is a frame or
module array or an address slot that nothing but its own stores changes
and the loop, which makes no call, does not store; it moves when the value fills a compiler
temporary that is an address slot, whose shape its new slot takes, and
equal addresses moved out of one loop share it (D6100). n-body's pair
loop so makes body i's address once for each i. The same pass then reads
an element address that a straight run of blocks, each the only way into
the next and ending in a jump to it, made before, up to eight blocks back,
from a slot the earlier address is stored in right after it is made,
while neither its index slot nor its base was stored and no call lies between: body j's,
which an inlined square root's block separates from its second use. An
undeclared address temporary that one store fills with such an address,
and that only accesses later in its block reach through, is then read as
that slot itself, its store dropped. A field read is an invariant value too when its slot is named by nothing
but whole and field loads and stores and no block of the loop writes it,
as a slice parameter's pointer and length are; a place address of the
slot, which lowering forms to read an atom field, leaves it so when the
address is stored once to a slot whose loads only address indirect loads
(D6081); equal field reads moved out of one loop share a slot. And in a
loop that makes no call, a slot the loop stores once, in a block of its
own, with a load of a slot it does not store or such a field read, whose
loads all lie in the loop after that store, is stored at the end of the
preheader instead, ahead of the moved values: an inlined copy's parameter
homes, which the loop stored from its caller's every iteration, are
written once (D6080). The slot then lives over the loop, so it takes a
register of the budget unless the loop already read it across blocks,
and on arm64 and RV64 a store moves only while the loop's integer slots
fit the budget. Nothing that can trap moves, so the overflow check
of fasta's copied `lenof cumulative - 1` stays in its loop.
Firmware targets, Cortex-M, RV32 and Xtensa, are left alone.
The work is linear in the routine plus the blocks each loop spans and,
for each element address, the eight blocks before it, and one rebuild of
the unit adds a load for each moved value and its copy before the loop.

Under size and speed, `Landin.IR.Layout` then orders every target's
blocks (D2096, D2408). Every backend lays a routine's blocks out in the
IR's order and falls from one block into the next where a jump would only
reach the block after it, so the order is part of what a loop costs.
Lowering's order is the order it made the blocks in: a loop's test at its
head, the body, the code after the loop, then the step, which the body
reaches by a jump. The pass first sends a jump or branch to a block that
holds nothing but a jump straight to where that chain of jumps ends,
unless a branch's two edges would then reach one block; nothing reaches
the blocks jumped past, and compaction drops them, so no backend emits a
block that only jumps on. Then a loop whose head ends in a branch with one
edge out of the loop is tested at its foot. Its other blocks keep their
order, except that the last of them to jump straight back to the head, a
`for`'s step, comes after the rest; the head follows it, then the block the
head leaves the loop for, then any other block that stood among the loop's
without being in it. The body falls into the step, the step into the test,
and the test branches back to the body's top while the loop runs and falls
out of it when it ends: an iteration takes one taken branch and no
unconditional jump, and entering the loop costs one jump to the test. A
loop is a back edge's natural loop; inner loops are placed before the loops
around them, and a loop's blocks stay together, so an inlined copy's do
too. A loop whose head is the routine's entry, has a block before its head
or has no block jumping straight back to it keeps lowering's order. Block
identities are renumbered to the new order, so a dump after the pass
lists blocks as they are laid out. At speed x86-64 aligns a loop tested at
its foot where its test branches back to, which nothing falls into, and
Thumb-2 and RV32 start such a head on a word, the instruction before it
not falling through, so the padding is never executed (D2308). At speed
on a hosted target, a block that holds more than its jump to a loop's
head, laid out after the one block that jumps to it with a block that
calls between them, as a `for` loop's preheader does once hoisting
filled it, then follows the block that jumps to it: the values made
there live over the loop rather than across that call, and the entry
saves a jump (D6082).

These passes expose useful facts to the backend while leaving register
allocation and machine instruction selection there. The current controls and
defaults are documented in the
[bootstrap compiler guide](../compiler/ada/README.md); their existence is not
a claim of competitive optimization.

## Source identity and readable dumps

Instructions retain source origins; slots retain declaration identities;
blocks refer to lexical scopes. The IR refers back to established source and
resolution tables rather than maintaining a second scope tree. Debug
emission combines those identities with the backend's actual allocation and
layout plans. DWARF records, machine locations and object sections belong to
the emitter, not to the neutral representation. A slice's two-word carrier
shape also keeps the element the slice reaches, wherever the shape appears —
a slot, a datum, a field, a pointer's referent or an array's element — so a
debugger can present it as an element pointer and a length. Nothing that
executes reads that element: it is not pointee evidence, no layout reads it,
shape comparison ignores it, and the verifier neither requires nor trusts it.
Every named module datum is a variable at its own symbol. A declared slot
that scalar replacement split keeps its declaration and records its first
piece; its location is then each piece's location followed by `DW_OP_piece`,
in address order with padding left empty, available where every piece is.

`Landin.IR.Dump` produces deterministic text for inspection and regression
comparison. `compiler/tests/lowering.ir` records the positive fixture corpus
in that form. Items and their contents use dense identities rather than
addresses or hash iteration order. Source byte offsets are deliberately
absent from the dump, so moving a comment does not rewrite the recorded
lowering; dedicated tests check attribution instead.

The default compact dump preserves the existing recorded format and omits
pointer metadata. `Landin.IR.Dump.Text` with `With_Metadata => True` adds
pointee definitions and identity edges, signature/result/slot/value annotations,
nominal shape identities and `Place_Address` storage endpoints. These are
reached-type facts, not source origins or lifetime guarantees. Comparing compact
dumps alone cannot detect a metadata-only change; focused detailed-dump tests
cover that distinction. Pointee edges are printed without recursive expansion.

`refine compile --emit=ir program.ldn -o program.ir` writes the compact dump
of a program as its backend would receive it, after every pass the request's
`--optimize` and `--specialize` run (D365). It shows why a value lives where
it does without reading the lowering or comparing two assemblies.
`refine compile --help` names it. `--link` still decides whether
`platform/linux` joins the program; `--debug` and `--panic-map`, which
describe machine code, are refused with it. Each evidence entry line in this
dump ends `kept` or `dropped`: whether the emitted table names that entry's
routine or holds a zero word in its place (D374), as every backend decides
it for this unit, so a pruning claim can be read here rather than in the
assembly or `nm`. The recorded corpus dump leaves the word out, because the
backend, not the lowering, decides it.

A dump kept to compare against later should say what produced it, and the
annotated form does:

```sh
refine compile --emit=ir-annotated --optimize=none --specialize=off program.ldn -o program.ir
```

Its first line names the target, the CPU feature level and the optimization
and specialization settings. Each routine's name carries its module and, for
a generic instance, its template's name and item identity, and the dump
carries the metadata `With_Metadata` adds. The compact `--emit=ir` form is
unchanged, so it still compares with the recorded fixtures.

The dump has no reader and is not a stable serialization format. Comparing a
fresh dump with the recorded one detects a change in lowering; it does not
make the text an interchange protocol or establish the correctness of the
change. The Ada representation can evolve as the implementation's tests
require, without treating either its printed spelling or this page as a
compatibility promise.

## Target capability checks

The verifier's target-aware entry checks C signature and variadic-call
capabilities through `Landin.Targets.Capabilities`; the source checker also
checks C record eligibility. A second LP64 description therefore cannot inherit
SysV support from its pointer width. Nominal C-layout metadata describes
structural compatibility and also occurs on distinct scalar storage, even
without an implemented C ABI. Its structural verification remains independent
of that capability. The IR carries logical conventions, source link names and
neutral shapes; ABI carrier assignment, object symbol prefixes and debug
format selection stay in target and backend packages. The Linux and Darwin
description seam compares canonical IR for native generic, aggregate and
control-flow source, and no target contract needed an opcode or IR field.

## How each backend places values

A home is the stack cell a backend keeps a slot or a value in. A source
slot's frame home lasts the routine; the home of a value or a compiler
temporary may be reused once nothing reads it. A location held in a register
needs no home while it is held. Spill and save homes keep what a register
held, and the Xtensa backend's scratch homes keep its logical words. Where
the kind does not matter this page says home.

`Landin.IR.Liveness` gives each slot one live interval over the order the
blocks are laid out in, found backward from every block whose first mention
of the slot reads it, and the loop nesting of every block. Its work is the
routine plus the blocks each slot is live into, bounded by a multiple of the
routine past which the remaining slots get the whole routine.

On hosted x86-64, arm64 and RV64, the slot of a named scalar local
can remain in the IR after its last reference disappears. At size and
speed without full debug, the allocator omits its frame cell when the
live interval is empty and placement finds no uses. The slot must be
eligible for a register. Parameters, results, address carriers and
storage reached through an address retain their usual placement rules.
Routines containing assembly keep their frame cells.

x86-64 offers rbx and r12-r14 to slots over these intervals, heaviest first
by references weighted with loop depth, so slots whose intervals are
disjoint share a register. A slot holding an address through which an
operation reaches storage counts each such reach as a read, and may hold a
register too. A load whose value dies before its slot is next stored is the slot's
register. In a routine without assembly, values and compiler temporaries'
single-block spans may also take rsi, rdi, r8 and r9 wherever no call, copy,
clear, fill, leave or fail lies in their interval, and for r8 and r9 no
conversion or field or element operation either; selection uses those
registers only there. A value whose one use is the next operation, an
integer operation or a store to a slot, needs no location when no
register is free for it (D2156): a load is read there as that
operation's memory operand, as a load used as its right operand always
is, and anything else stays in the accumulator it was computed in. A
value stored into a slot held in a register, whose old value is dead
from that value on, is computed in that register, as are the values
before it that each become the next one's left operand (D2157), or when
the slot's interval opens at that store and nothing holds the register
before it (D2654). An addition into a register neither operand holds
can use one `lea` when its flags are unused (D2158). A byte or halfword
slot whose stores all leave its
register zero-extended is widened there with no move (D2654). A
proved product by a power of two is a shift or a scaled `lea` (D2251),
and an element index that is a value plus or minus a constant, made only
for the proved access right after it, is that value's register with the
constant in the access's displacement (D2252). A field at a constant
offset from the address an address slot's register holds is read and
written back at its displacement from that register, rather than through
an address formed for the pair of accesses (D4097). At size and speed (D1625), eligible float slots and
values in routines without inline assembly, among them a float an element,
field, indirect or datum load produces, use XMM8..XMM15 wherever no call
falls inside their interval, since SysV preserves no XMM register across
one; XMM0 remains instruction scratch. A float slot may also take one of
XMM1..XMM7, which only marshalling a C call writes, over an interval with
no call at any position (D2159), and so may a value from its operation
through its last use (D3737). A float stored to an element, a field, a
datum or through a pointer may be held in an XMM register too, and the
store is one `movss` or `movsd` from it (D3736). A slot loaded and stored in one block
only, which stores it before reading it, and not given a register for its
interval, may still hold one from that store through its last use, as a
value does; a float slot stored once whose value outlives its last use
holds that value's XMM register, so the store moves nothing (D3738). At
speed so may a slot of several blocks whose live interval lies wholly
between its first store and its last load, as a copied parameter stored
before the jump into the copy does, unless the span reaches a loop deeper
than the slot's own references (D4703). A float is made in the XMM
register of a slot its store opens, or of a slot a load reads for the last
time, as an integer is (D4712); a float operation's result is not given
its right operand's register, the quotient is made in its own (D4706), and
a square root reads its operand in a register (D4710). A chain of values
each the next one's left operand, or the right one of an addition or
bitwise operation, may end at the store that a value read after it stores,
while nothing else reaches the slot or its register (D4716). An unchecked
narrowing is its operand's register's low part, and a four-byte parameter
moved in with `movl` and never stored is widened where it lies (D4714,
D4715). A word a 32-bit load wrote is widened or converted to a float
where it was loaded (D4705, D4707), and an unsigned division or remainder
by a power of two is a shift or mask of an immediate in the result's
register (D4708).

Size holds a source variable it gives a register there for the whole
routine, and gives single-block spans to compiler temporaries alone, so
every source variable's debugger location covers the routine. At speed a
source variable's debugger location covers its interval and, after the
interval's last position, the rest of that block until a value writes over
the register, including the first address of that value. Address-observed,
parameter-at-a-C-entry, result and C transport slots keep stack homes, as
does the storage a source alias names, on every backend, except a whole
scalar slot, described as the slot is (D4702), and on a hosted target the
carrier a `for` element of a slice is reached through, which no location
describes since each iteration fills it (D4718); source debugger
locations follow the allocation plan. Argument spills
preserve left-to-right evaluation across later control-flow expressions.

The shared arm64 backend gives every routine an x29/x30 frame record and
keeps source slots in frame homes without optimization, where scalar IR
values also have homes of their own. Size and speed reuse nonoverlapping
scalar homes and run the same allocator; size counts each reference once
rather than by the loops around it, and holds a source variable it gives a
register there for the whole routine, as x86-64's size does. Slots and
values whose interval no call or assembly crosses take x0-x7 or, for
floats, d18-d31, neither of which costs a save; a parameter keeps the argument register it arrives in.
A whole vector can occupy v0-v6 or v18-v31 between calls, or v8-v15
when the routine saves and restores the low halves. A call may overwrite
all the upper halves. For a lanewise fused multiply-add, the allocator
extends a broadcast lane's source vector through the product so `fmla`
can read the lane directly. If forwarding left just a store to an unread,
unaddressed local, the store goes with the broadcast and the debugger
gets no location for that local.

Where enough scalar traffic pays for a save, the remaining scalars take callee-saved
registers, which a call leaves alone: a slot over its interval takes one of
x19-x24, a value or a slot's single-block span any of x19-x28, and a float
one of d8-d15. At speed a value whose last use stores it into a slot
already holding a register is made in that register when nothing reads
the slot's old contents first (D2164), so a loop's `a = t +% c` adds into
a's register rather than moving the sum there; a value read again after
its store is made there too when the slot holds the register over the
value's whole span or opens it at the store (D2714). At size and speed a
field at a constant offset from the address an address slot holds, every
use of whose address is an access later in its block, is loaded and
stored at that offset from the slot's register while nothing writes it,
and the slot's interval reaches the last access; at speed a slot of one
block stored once, whose value outlives it or is stored into another such
slot too, takes the value's register at the store, so `bodies[i]`'s
address is never copied (D4520). A float operation, one instruction that
reads its operands before it writes, may be made in a register held only
by an operand dying there, so `dx := b.x - c.x` subtracts into dx's
register (D4711). Declared assembly registers remain excluded, addressable
values stay in storage, and CFI describes the saved registers. Native Landin
calls use integer bit carriers, address-based aggregate copies and a
separate w8 failure carrier. The Darwin C planner maps the same verified
signatures onto Apple's independent register banks, HFA rules, indirect
results and packed or variadic stack rules. These choices belong to the
emitter; error propagation and cleanup edges arrive already verified. arm64
body folding is separate from scalar home reuse. Reports record frame,
spill, save and register use, and source debugging reads the same placement
plan for the source slots.

The RISC-V backend, for RV64 and RV32, keeps x8 holding the entry CFA and
the saved caller frame and return address immediately below it. Without
optimization every slot and scalar IR value has a frame home of its own.
Size and speed place slots and values in registers with arm64's placement,
over the same usage of the routine (D1403, D1503), but RISC-V's selection
names nearly every integer register as scratch somewhere, so what a
register may hold is measured rather than described: the routine is
emitted once with every value in a home while the registers each position
writes are recorded, a call writing every one the convention does not
preserve; a location then takes one of x10-x17, x9, x18-x25 only
where that record writes none of them over its interval, a parameter only
the argument register it arrives in. On RV64 a float location is offered
ft0-ft11 and fa0-fa5 first, which the record numbers past the integer
registers, and a float operation reads and writes them in place; a
float's bits cross to an integer register with `fmv` only where an
integer one is read, as at a call (D3696). The routine is emitted again with
that plan and its writes checked against it, and keeps its first emission
if any meets a held register. The RV32 register plan also omits a frame
cell for a private scalar slot with no uses left after simplification.
This includes the pieces of a named local whose stores D6632 removed.
Placement counts parameters at entry and the result at return, and
excludes addressable storage and failure carriers. Assembly routines
keep the original frame. Held operands are read in place, and a
result is computed into its own register where selection writes it last.
At speed a value whose last use stores it into a slot already holding a
register is made in that register when nothing reads the slot's old
contents first, as on arm64, and the check takes that value's own write
as the slot's new contents (D2307). At size and speed a field at a
constant offset from the address an address slot holds, every use of
whose address is an aligned access later in its block, is loaded and
stored at that offset from the slot's register, or from its cell loaded
into x6; the address is not formed, the temporaries carrying it move
nothing, and the slot's interval reaches its last access (D4097). At
speed a slot of one block stored once, whose value outlives it or is
stored into another such slot too, takes the value's register at the
store rather than one of its own over its interval, so the store moves
nothing (D4098).
What no register holds reuses nonoverlapping homes, a value's home freed
once the operation that reads it last has run. The explicit LP64D and
ilp32 planner assigns C carriers without putting register banks or stack
positions into the IR. The emitter asks the target its XLEN and serves
RV32 at 32 (D671): an eight-byte value is a register pair, x10-x11 to
x16-x17, x18-x19 or x9-x22 where it is held, so the IR does not depend on
the machine's width, and RV32 takes neither RV64's layout nor its ABI.
A routine's jumps are JAL's own where the firmware profile bounds every
region within its reach, and otherwise near where the routine's own text
is provably within it, at either XLEN (D1405, D2309).
Instruction helpers select baseline and
address-generation operations from independent Zba and XTheadBa sets.

The Xtensa backend writes the RISC-V backend's form of each operation over
the logical words x0-x31 and selects Xtensa instructions for it as it is
written. Each logical word is a scratch home at a fixed offset from the
frame base a7, except that in a routine without an `assembler.block` the
emitter's five scratch words, x5-x7, x9 and x18, stay in a2-a6. Every operation therefore
loads its operands from memory and stores its result there, and no value is
allocated a register over an interval as on arm64 and x86-64.

Cortex-M selection without optimization uses pinned source slots and
reusable homes of at least a word for block-local scalar temporaries, which
sp addresses directly where it can (D1563). Last reads come from the
verifier's explicit operand runs; live operands cannot share a home, and a
call cannot destroy a live value. Selection uses low-register scratch, so
size and speed place slots and values as RISC-V does (D1567): the routine
is emitted once with every value in a home while the registers each
position writes are recorded, a location takes r4-r7, r3 or r1 only where
that record writes none of them over its interval, and the second emission
is checked against the plan, with D2307's stored value made in its slot's
register at speed. Eight-byte integers take the pairs r4:r5, r6:r7 and,
at speed, r8:r10 at the Thumb-2 levels the same way and keep their homes
at armv6-m (D6937); floats where the float unit computes them keep their
homes. Routines with
calls or transient stack changes construct the r11 frame record before
publishing it; eligible leaves use SP-relative homes and preserve r11 and
LR. The shared frame placer owns target-byte offsets and limits. Cortex-M
performs no body sharing. The AAPCS32 planner, `Backend.Arm32_ABI`, consumes
lowered pointer, atom, slice and `any`, distinct and evidence carriers, and
adds the physical result address before the signature's evidence and
parameter run; the emitter consumes the same plans, and external C and
internal Landin transport stay separate. Eight source controls compare
detailed IR, pointer metadata included, against synthetic-32. The
[target guide](target-cortex-m.md#cortex-m-assembly-implementation) records the
physical choices and [the planning section](target-cortex-m.md#cortex-m-layout-and-abi-planning)
the ABI.

The shared `Backend.Dwarf` encoder uses neutral source identities and
`Backend.Debug_Locations` availability. Each backend owns its section policy
and CFI, including ELF and the x8 CFA on RISC-V; Darwin's Mach-O sections,
x29 CFI and dSYM packaging stay at the backend and toolchain boundary.
Scalar part addressing on Darwin carries wide IR element positions through
target-byte placement rather than narrowing them through the Ada host index
type. Complete derived programs share the same source, provenance and
location facts across GDB and LLDB sessions; physical encodings and
packaging remain backend-owned. Specialization copies the complete
instruction metadata; it neither erases boundaries nor invents alias facts.

## Memory operations

D227's `Memory_Access` retains operation, scalar width identity and
success/failure orderings. Its variable operand run carries only runtime
values; compile-time ordering atoms do not become machine arguments. The
verifier checks operation/order combinations, arity, operand/result types,
and selected target eligibility. Alignment checks belong to native lowering
and remain enabled inside unchecked regions.

D450's two stack builtins are `Memory_Access` operations too, so they share
its effects and its place in every pass. Their operands are all `usize`:
`Stack_Prepare` carries the stack slice's base and length, the entry function
value and its argument, and gives the stack pointer a switch resumes;
`Stack_Switch` carries the address it saves through and the stack pointer
it resumes, and gives nothing; the limit travels in the frames it saves
(D472). The verifier admits them only where the target's backend emits
them (D453). A prepare's one check, a slice too small, is
`stack_exhausted` (D451) and stays enabled inside unchecked regions. To a
native allocator a switch is a call: it leaves every caller-saved register
changed. The stack-limit check of D471 is no IR operation: a backend adds
it to the prologue of every routine of a program that prepares a stack,
from the routine's frame, which only the backend knows.

All memory primitives conservatively carry read, write, call and trap
effects, so simplification retains discarded accesses. They cannot reach an
eligible slot, so its forwarded value survives them, and address-taken
storage stays pinned by its address paths. Aggregate transfers remain
ordinary copies, with no atomicity promise. The
[target guide](targets.md#explicit-memory-operations) gives each target's
instructions.

## Packed fields and atom codes

D228 adds packed geometry to neutral field shapes: first bit, element width
and total carrier width. Encoded atom sets retain a separate unsigned encoding
table; ordinary values retain their existing atom identities. The verifier
checks geometry, field kinds, encoding membership tables and typed array/address
witnesses. A shaped extraction validates an encoding before producing an atom.
Discarding its result does not remove that check. Field stores preserve the
other image bits and retain fit checks; their effects include reads, writes and
traps. Whole aggregate copies preserve the carrier without extracting fields.

Ordinary atom loads also validate their software codes. The private call-status
slot has a different domain: zero means success, otherwise the code identifies
a declared error. Lowering seals it (D3176), so no backend validates its loads.
`Is_Failure_Status_Load` recognizes only a slot designated by a direct or
indirect call's failure edge, and every implemented backend still asks
`Admits_Reserved_Zero`, which names that load, permitting zero only for it
before `Failure_Test` should an unsealed one reach it; ordinary source atom
storage does not gain a zero value.
Recovery still observes a named error on the failing branch. A pointer union
holds one atom (D1659) and is a pointer whose empty case is the zero address,
so it adds no atom cell for this rule to admit.

The x86 baseline body-sharing check compares slot and value atom domains as
well as scalar carriers: two u32 carriers can require different validation
branches. Optimized body sharing compares the selected machine operations,
including those checks. Representation sharing cannot erase a validation trap.

The native backends consume the same geometry and map validated atoms to or
from each union's encoding table. Explicit device-register accesses reuse the volatile
memory instruction; fixed modes are checked before lowering and reserved-bit
requirements become retained guards before a write. The operation still has
one scalar transaction. No packed field is an independently addressable object.
Debug information exposes a packed nominal as its unsigned `raw` carrier;
field-level bit-array presentation is not claimed.

## Firmware and opaque assembly

D229 machine conventions are part of checked and IR signatures, independently
of C linkage. Signature equality, generic matching and verification preserve
ordinary, interrupt and naked identities. The verifier rejects ordinary calls
to machine-convention routines, invalid machine signatures, invalid placement
and naked bodies other than one opaque assembly operation followed by leave.
Items retain section, alignment, keep and vector metadata and a separate
immutable-image flag. Placement marks roots/address exposure before optimization;
the generated kept vector image supplies linker relocations to its handlers.
A convention alone is not a retention root.

Every `assembler.block` lowers to one `Assembly` instruction: its interned
text, without its comments (D597), and one entry per operand, each a direction,
a name, the written integer or floating-point type, a register — the target's
canonical full-width name, or empty for
`general` — and, for an output, the scalar frame slot it writes. Inputs are
the instruction's operands in written order, evaluated and kept in slots
before it; it defines no value, and lowering reads each output slot back
after it, filling a multi-output block's anonymous result field by field.
Every entry is named but a discarded output's, and an operand-free or naked
block has no entries. The verifier holds entries to their inputs and
slots, refuses outputs that name parameter slots, holds names and registers
to being distinct, and, given target facts, every
register to the target's table and every type to one register's width;
`cortex ABI/assembly IR` corrupts each. Its fixed read, write, call and trap
effects invalidate memory knowledge and preserve ordering through
optimization and specialization, and simplification never forwards a store
across it into an output slot. Specialization also forgets any local
store-to-load evidence alias for each output slot; a later store can
establish a new alias. It is not a hardware barrier. Cortex emission reads live values from their
compiler stack homes after ordinary low-register-clobbering text; ordinary
text cannot name SP, LR, r9, r11 or other high registers. Naked text owns all
machine state and receives no frame. Ordinary and interrupt routines retain
the eight-byte previous-r11/incoming-LR record when framed; eligible leaves
leave both registers untouched. An interrupt's incoming LR is EXC_RETURN.
The hardware frame separately saves volatile registers and flags.

D248's named operands are checked against `Landin.Targets.Assembly`'s
register tables on every target. A backend chooses each `general` register
through the same table, in its written order, passing over every register the
block holds or its text names, and fills `{name}` at the operand's width.
Every implemented backend emits ordinary blocks. A naked body keeps its
no-frame contract on every target, written in that target's assembly.
x86-64's allocator hands out only rbx and r12-r15 in a routine with
assembly, and
never one a block of the routine declares, which it saves instead, so each
input moves straight into its register and each output straight to its slot.

`Landin.Backend.Firmware` constructs reset and the selected memory script;
`Landin.Targets.Firmware` owns board limits and which Cortex-M instructions
an `assembler.block` may use at each level. Startup copies initialized data and RAM code, clears BSS and transfers to the selected
source entry. Neither module-image lowering nor startup executes user module
initializers. Target ELF relocations distinguish Thumb code pointers from data
addresses. The generated firmware probes test these boundaries through actual
QEMU execution, with synthetic devices on the same QEMU; source-level Cortex
debugging is described below.

D232's panic plan is compilation metadata beside the verified IR. It validates
the entry hook before emission and binds byte-position sites to canonical
source snapshots. Backends classify each checked edge and retain the operation's
origin; clones therefore retain sites, and selected-handler immediates prevent
unsafe native body sharing. The failed edge cannot continue or unwind, so the
existing observable trap effects remain barriers. The selected source routine
is public and backend references retain it and its reachable data. Physical
atom codes are refreshed after specialization exposes any additional domains.
The optional source map shares D192 build identity but does not change caller
coordinates. No map or reporting code is required at runtime.

The native debugger gates include a D231/D232 program that enters a selected
handler through erased evidence and a generic nonreturning callback. Source
breakpoints, values, operation sites and unwind frames execute under GDB/LLDB
at three profiles. Darwin out-of-line panic edges carry their originating
source line. On x86-64 a failed check's trap is laid out after its routine's body,
one per operation and kind, so a passing check falls through; each keeps its
operation's line, variable locations and lexical scopes, and the body's frame
description. Those native sessions remain separate from Cortex source debugging.

The [generated device consumers](../devices/README.md) add no IR operation.
Constant addresses and image arithmetic use existing folding; retained data,
volatile accesses, encoded extraction traps and opaque CPU assembly keep their
existing effects. The six optimization/specialization profiles independently
check identical device traces and D232 failure sites, including discarded
extraction under `unchecked`. Existing enum-domain-sensitive body sharing,
array-versus-struct stored-shape and private call-status rules are unchanged.

The [complete derived driver](../compiler/tests/driver/DERIVATION.md) likewise adds
no IR operation. It exposed a checking defect: initializer inference visited
a concrete call's recovery `continue` before its enclosing loop existed.
Recovery bindings settle during inference, but body checking waits for the
routine walk and replays cached calls in their source/routine view. The shared
`r690-recovery-loop-context` execution fixture checks break/continue cleanup
edges through lowering, verification, optimization and every hosted backend.
The full Cortex application executes the same recovered-continue path on
overrun. Volatile transactions, opaque barriers, frame records, private r12
status and retained data keep their existing effects and sharing rules.

The firmware linker now explicitly gives NOLOAD BSS its RAM load address,
avoiding GNU ld's inherited RAM-code VMA/LMA delta. BSS has no file payload;
reset still clears it. A nearly full driver image executes under the original
flash limit, with independent ELF load-header and poisoned-reset assertions.

The Cortex line/function debugger consumes the existing source origins and
generic-template identities. It introduces no target register, DWARF record or
debugger artifact into the IR. `Backend.Dwarf.Line_Sections` emits the bounded
ELF32 function/line contract, and each module datum a declaration names
with its type at its symbol, written by the encoder the hosted description
uses; `Backend.Cortex_M` describes its own physical CFI,
including explicit unwind termination for interrupt/naked routines. No Cortex
variable location plan is advertised or inferred from storage homes: a
routine's slots are not described. Existing
optimization, volatile transaction and private call-status effects remain
unchanged; executable LOAD-image comparisons verify that adding debug metadata
does not change firmware execution or initialization. See the
[target debugger contract](target-cortex-m.md#cortex-source-debugging).

ELF DWARF location and lexical-range references use section relocations.
They remain correct when another linked object contributes DWARF before the
compiler's object, as FreeBSD's startup objects do; a contribution-relative
offset would select the other object's list. This changes debug serialization,
not the IR's verification or optimization boundary.

## Keeping this account current

The implementation starting points are `Landin.IR`, `Landin.Stages.Lowering`
and `Landin.IR.Verifier`; their child packages describe dumping, effects,
specialization and simplification. The
[compiler package guide](../compiler/ada/README.md) maps their responsibilities,
and the [test guide](../compiler/tests/README.md) explains the recorded and
executed tests.

Changes to the representation, its verification boundary or the optimization
pipeline should update this account alongside the implementation. Examples
should continue to follow checked fixtures, and claims about behavior should
be traced to code and tests. A disagreement is a reason to investigate and
correct this derived explanation, never to elevate it into a source of rules.
