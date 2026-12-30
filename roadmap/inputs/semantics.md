# Comparing semantic stages

Ada still compiles every program. The separate Landin path selects
modules, evaluates fixed conditions, resolves names, matches
applications and checks declarations, expressions, reached routines,
generic instances, evidence and flow over the published syntax trees.
Both selection and lookup use the scanner's shared spelling table.
The Landin path also [lowers and verifies units](#verification-and-semantic-parity)
for comparison with Ada before optimization.

The commands use [the compiled readers](frontend.md#repeat-from-the-repository-root)
on both architectures. Earlier four-reader runs include two Python
translations and their mutation controls. The current module listener
requires `--native-only`.

## Comparison boundaries

At `d5a4805bf3f9`, counting lines including comments with `wc -l` under
`compiler/ada/src` gives the following sizes. These counts cover the named
packages only. In particular the checker body alone spans 47,519 lines.
Its type, expression, instance and flow passes need separate comparisons.

| Boundary | Files | Lines |
|---|---|---:|
| Resolution | `resolution/*`, `stages/*resolution*` | 5,457 |
| Checking and its tables | `stages/*checking*`, `checking/landin-checking*`, `checking/landin-types*`, `checking/landin-evidence*` | 69,943 |
| IR tables | `checking/landin-ir.ads`, `checking/landin-ir.adb` | 10,834 |
| Lowering | `stages/*lowering*` | 25,170 |
| Verification | `checking/landin-ir-verifier.*` | 9,909 |

## Lexical resolution

Follow the [frontend recipe](frontend.md#repeat-from-the-repository-root)
through building the Ada reference. To run just the new comparison use

```sh
python3 compiler/landin/compare.py --native-only --resolution-only "$refine" "$out/ada/reference" "$out/scopes"
```

The [driver](../../compiler/landin/compare.py) sends tag 65,529 and a
group of files for each module. The Ada program runs syntax, configuration
and resolution on those bytes in memory twice, once for Linux x86-64 and
once for RV32. Its output file contains both runs. The driver requires
identical halves and compares one half byte for byte with each Landin
result. No layout is computed in this slice.

The [resolver](../../compiler/landin/resolution/resolve.ldn) collects
module declarations across files before visiting bodies. Each ordinary
routine collects all parameters and named returns before looking up
their types. A local initializer sees the preceding declarations. The
first slot of a block holds its final expression, so the walk visits
that slot last. A conditional binding belongs to the guarded block.
The comparison forces storage exhaustion before opening the module and
again before recording the last declaration, then reuses the arrays.

The records cover scope kinds and parents, declaration sites, scopes
and visibility, and each node's declaration, opened scope, binding and
deferred type lookup scope. Errors compare in source order by code,
primary file and byte span, and the same fields for the earlier
declaration on duplicates. The original frames omitted suggestions and fixes.
The [extended comparison](#application-matching-and-repairs) includes both.
A type name bound to a value can pass resolution and still fail checking.

At `1ea92a8c4` the two Python translations and both Linux binaries
(x86-64 and arm64 under QEMU) agreed with Ada on 64 files in 57 modules.
Resolution accepted 24 modules and rejected 33. The sum was 259
declarations, 1,263 nodes and 64 reports. The SHA-256 of one Ada result
per module in driver order was
`45531836fdac9e87f54db66b259efb388f3481daebab700b32d8f2be5c847255`.
The 15 fixture modules and 42 probes include file permutations, a
duplicate pointing into a sibling file, a reference before a local
declaration, a name in its own array bound, reserved tool names and
27 variations of shadowing and sibling lookup across two arms.

## Configuration and imports

Build the [reference](../../compiler/landin/reference.adb) as in the
[frontend recipe](frontend.md#repeat-from-the-repository-root). From
the repository root, compare only the rooted requests with

```sh
python3 compiler/landin/compare.py --native-only --projects-only "$refine" "$out/ada/reference" "$out/projects"
```

Each request has a `.in` file. Redirect it into the reference or either
binary as for the smaller frontend frames. Tag 65,528 selects Linux
x86-64 and 65,527 selects RV32, regardless of which binary reads the
frame. The first pair names the entry directory and optional library
root. The remaining pairs supply ordered roots, overrides and a fake
filesystem. The driver gives the same bytes to Ada's
`Load_Reachable_Program` and the [Landin loader](../../compiler/landin/modules/load.ldn).
Neither gets a list of the files it is meant to reach.

The loader walks imports in first-in, first-out order, sorting sibling
files before assigning source identities. A second spelling of the
entry directory leads back to the entry module. Several hosts put
unparsable or unreadable files where an incorrect search would find
them. Each Landin run first tries a table with room for one module and
then reuses the storage for the full graph.

[Configuration](../../compiler/landin/modules/configure.ldn) collects
options from every reached file. A forward reference uses the effective
value of the option it names, including its override. An override cannot
repair a bad default. The fixed evaluator validates both sides of a
logical operation before short-circuiting the calculation. An inactive
declaration loses its whole subtree, while its arm and condition stay in
the tree. For example, the `width` request imports `lib.value` on both
targets. A different declaration node supplies the same name at each
width.

[Resolution](../../compiler/landin/resolution/imports.ldn) collects
the active declarations of all modules before binding any import. Each
alias belongs to one file. A local can shadow an alias. An option
conflicts with a module or import binding only in its declaring module.
A refused binding keeps later uses from generating more reports.

The first line gives the last stage reached (0 for loading, 1 for
configuration, 2 for resolution), then module, file and diagnostic
counts. The records compare logical and directory paths, file membership,
source order, each import's target, activity and recorded fact values,
declaration and reference identities and the lookup of every import name.
Diagnostics compare in order by code and primary and related source spans.
A refusal compares the tables through the last stage reached.

At `101093996` the two translations and both Linux binaries agreed
byte for byte with Ada on 102 fake hosts at both target widths. Of the
204 requests, 29 stopped in loading, 74 stopped in configuration and 101
reached resolution. The comparisons covered 277 module records, 301
source records, 87 import edges, 2,496 nodes (990 marked inactive)
and 154 diagnostics. The SHA-256 of the Ada outputs in driver order was
`5b43f792d29c3a2f9169ca3069c2e869f96a7ed3d611c60007dea5eb19e0fb30`.

The first extended comparison differed on eight requests. Both targets
exposed the same four cases. The default levels are x86-64-v3 and
rv32imc, wide integers align like u64, and both a literal leading
hyphen and one written as an escape make a library name invalid. The
escaped-name request also checks a NUL in a directory name.

Review caught another difference in the missing module diagnostic.
With a library supplied, a moved path or one of its descendants gets
L0696 on the path alone. The same code applies to the removed module
`core/failure`, but a missing child of that module gets L0006. The
`present` and `no-library` requests check that finding the module or
failing to find a library takes precedence.

Each translation read 58 files totalling 641,506 bytes and reproduced
its output on a second run. The scope comparison repeated the digest
above. The stream trial rebuilt identical binaries per architecture.
The combined debug check, reference build check, both comparisons and
stream trial took 254.83 seconds with peak child RSS of 365.4 MiB on
a shared Linux host. This run establishes no native host budget.
A separate replay compared the catalogue, audit, headers, modules,
fragments, preludes, trees and untagged source frames through the
shared reader. It did not repeat the full frontend corpus.

This comparison covers directory entries with ordinary ordered roots,
an explicit library when supplied, default target levels, debug mode
and syntactically valid reached files. Both comparison hosts have
64-bit words for the option magnitudes. It does not exercise package
manifests, named-file requests, device descriptions, late layout
assertions or the native filesystem.

## Application matching and repairs

Build the Ada reference as in the [frontend recipe](frontend.md#repeat-from-the-repository-root).
Run all the semantic comparisons with one pair of builds.

```sh
python3 compiler/landin/compare.py --native-only --semantics-only "$refine" "$out/ada/reference" "$out/semantics"
```

The [declaration walk](../../compiler/landin/resolution/declarations.ldn)
collects static and runtime parameters and named returns before looking
up their types. A function type inside a signature has labels of its own.
A return source names a runtime parameter position there without adding
a declaration to the enclosing scope. The same rule handles an escaping
parameter's destination. Under [1800] and [1810] a local can hold a
function value. A nested named function definition is outside the block
grammar. The comparison exercises nested signatures, local function
values and calls in recovery blocks.

The [application walk](../../compiler/landin/resolution/applications.ldn)
resolves the callee first. A qualified public routine supplies the same
formal positions as a bare one. In `ambiguous.ldn` the routine declares
`t` twice. The type formal wins the label even on that refused signature.
The positional argument skips the caller parameter and takes runtime
position two. The unknown label still exposes the unresolved name in its
value. A builtin conversion can take a type spelling without looking for a
value of that name. Checking owns scalar conversion validity and the final
match for a stored function.

Both frames now include the declaration spelling, sort and traversal
owner, import refusals and binding origins, return source positions,
application classes, argument roles and positions. The rooted frame
also includes the scope and declaration tables on reaching resolution.
For resolution diagnostics the records include the ordered fixes, their
kind and applicability and each edit's source, span and replacement bytes.
A value of 256 ends a replacement, so a newline in an import edit stays
inside the record. The comparison checks codes and sites, leaving
rendered messages and explanatory notes outside the comparison.

[Suggestions](../../compiler/landin/resolution/suggestions.ldn) use
`core/text/scanning` to rank nearby spellings. Only public declarations
compete for a qualified member. A refused selected import accounts for
every later use of the name. The whole-import repair qualifies only
uses bound to the selected declaration. The first rooted comparison
reported L0201 on the wildcard at byte 685 in
[the alias fixture](../../compiler/tests/fixtures/runtime/import-alias-selected-identities/main.ldn).
That label has no spelling to look up. The correction removed the
extra report on both targets.

Review found that a namespace could suppress a concept suggestion.
In the new probe, the module imports `shapes` and declares a concept
`shape`. The constraint `t: type is shapes` gets a suggestion to use
`shape`. A bare value use of `shapes` gets no suggestion. Another
probe adds a sibling's aliased import after an existing import.
The resolver stores applicability and replacement bytes in the
caller's tables. The printer reads the completed edits.

The [generator](../../compiler/landin/vocabulary.py) reads the removed
member list from Ada. The probes cover renames, a successor in a
different module, two errors with the same successor, swapping arguments,
rewriting a tree lookup, calling a compiler member and a removal that
needs a person to choose the replacement. The trial translator now
accepts a literal byte slice as a result.

At `0cf9bb109` both Python translations and both Linux binaries
(x86-64 and arm64 under QEMU) agreed byte for byte with Ada. Each
translation repeated exactly. The stream trial rebuilt identical
binaries on each architecture.

The module comparison covered 106 files in 95 groups.
Resolution accepted 51 and refused 44. The records contain 957 scopes,
1,610 declarations, 7,059 nodes and 157 diagnostics. Each growth probe
has 448 declarations and 125 scopes. The driver reverses the three files
and checks each order against Ada after retrying with larger tables.
The SHA-256 over one Ada answer per group in driver order was
`cdd51a62c08489dd9857b03d649d31d06c9bd338f94bfa0e4de6a8a107b0209d`.

The 128 rooted hosts supplied 256 requests. Of those, 29 stopped in
loading, 74 in configuration and 153 reached resolution. The records
contain 875 scopes, 456 declarations, 4,052 syntax nodes and 216
diagnostics across all stages. The SHA-256 over the rooted answers was
`591423f826e6cff5248af9c313d706068dce028f792e82493ee7429e39a9ba48`.
The two comparisons together checked 158 individual edits.

These are bounded comparisons over accepted syntax. The small frames
allow 2,048 tokens per source and 4,096 nodes across the forest. The alignment workspace allows 1,024 bytes in
the shorter spelling. The tree lookup rewrite has 65,536 bytes of
scratch space. Each comparison provides 131,072 bytes for replacements.
The fake host exercises reached library modules and
sibling imports. It supplies no separate catalogue of unimported modules.

## Types, layout and constant evaluation

At `29596aad0bf2` the checker and table globs above held 70,044
lines. The main checker body accounted for 47,620 of them.
`stages/landin-stages-folding.*` added 1,271 lines. The boundaries
below follow the dependencies between operations in that body.

- `Type_At`, `Signature_At` and `Settled_Type` need declaration
  identities before they can ask for field storage. The
  [type pass](../../compiler/landin/checking/types.ldn) gives a nominal
  declaration its own key. An alias follows its destination. A signature
  keeps the resolved parameter and result types at their syntax nodes.
- [Layout](../../compiler/landin/checking/layout.ldn) follows
  `Measure_Shape` and nominal placement in `landin-checking.adb`.
  Only a value needs its complete layout. Even a zero-length array
  requires its element's layout. A pointer back to a named struct needs
  only the identity. A cycle of aliases has no such identity.
- [Fixed counts](../../compiler/landin/checking/bounds.ldn) can be
  needed before layout. They admit scalar measurements and follow
  immutable module integers back to their initializers. An integer
  initialized with `sizeof` of a struct is a valid module value, but
  using its name as an array bound gets L0305 at that name.
- [Module folding](../../compiler/landin/checking/folding.ldn) can
  measure completed layouts. A sign and a `u128` magnitude preserve
  both endpoints of the wide integer range. The Ada probe
  runs the checker, then uses its
  [folding package](../../compiler/landin/landin-stages-show_constants.adb)
  to read back integer and Boolean values.

This comparison starts after name resolution in one module. It prints
declarations, including signatures with return sources and concrete
errors. It uses the same checker as the rooted comparison below. In a
standalone module every routine is a root, so a failed local initializer
also appears in the diagnostics. The rooted comparison additionally
prints inferred locals, expression types and calls on success.

Both comparisons check the initializer's type before folding it.
For example, the value of `k` in `k: u32 = 1` fits in a `u64`, but
`j: u64 = k` still gets L0301. A failure in a measurement can leave
an initializer untyped. The scalar walk still checks its operands.
In `measure-sibling` this finds the zero divisor beside the recursive
array count.
The small frames above supply one row per syntax node plus a sentinel.
Neither the rows nor the numeric dump form a compiler interface.

Build the Ada probe as in the
[frontend recipe](frontend.md#repeat-from-the-repository-root).
Run just the [declaration cases](../../compiler/landin/type_cases.py)
with the following command. `--semantics-only` includes them too.

```sh
python3 compiler/landin/compare.py --native-only --types-only "$refine" "$out/ada/reference" "$out/types"
```

Each of 553 groups runs with Linux x86-64 and RV32 target facts.
The host addresses the tables. Target byte counts, array lengths and
alignment use `u64`. Placement checks a product before multiplying
and checks padding against the remaining space before adding it.

| Probe | Ada and Landin result |
|---|---|
| `padding`, a byte, a `usize` and another byte | RV32 offsets 0, 4, 8 and size 12. Linux x86-64 offsets 0, 8, 16 and size 24. The folded size, alignment and middle offset agree with the layout. |
| `c` and `c-packed`, a byte followed by `u16` and `u32` | Natural offsets 0, 2, 4 and size 8. Byte-packed offsets 0, 1, 3 and size 7. A flexible `u32` tail after a byte starts at 4 or 1 respectively. |
| `bits-holes` and `encoded` | The first image holds bits 1 through 3 and bit 8 in 16 bits. The second holds a four-bit atom code, four two-bit elements and bit 31. In `atom-fields` even a three-bit atom set takes four bytes outside a packed image. |
| `alias-signature` and `mutual` | L0307 on the recursive alias name. L0313 on the recursive value field with the containing body as a related site. |
| `overflow-usize` and `object64` | Only RV32 refuses 4,294,967,296 as a `usize`. Both refuse an array of 2⁶⁴ − 1 bytes followed by a byte. RV32 fails at the bound, Linux x86-64 at placement. |
| `before-wrap` and `short-circuit` | Wrapping addition still needs operands that fit. A zero divisor on the right of a false conjunction still gets L0306. |

Review found several places where the order of the checks matters.
The following results refer to the named probes in this comparison.

- In `alias-to-distinct` the walk starts at an alias and returns to
  it through a distinct base. L0307 names the alias. In
  `recursive-count-divide`, a field `x: [1 / 0]s` inside `s` gets
  L0313 on the recursive type before the count is needed. The pointer
  case `x: [1 / 0]ptr s` reaches the division. In the Ada dump a
  pointer to four bytes printed as a pointer to four Booleans until
  the probe read the separate scalar and nominal element slots.
- In `signature-element-direct` the parameter type `[1 / 0][2]s`
  needs only the identity of `s` to check the counts. In
  `signature-element-array` the inner array has its own declaration.
  That declaration needs the layout of `s`. A failure there prevents
  checking the outer count. In `large-inline-result` the routine
  needs space for the argument and result. Both exceed the RV32
  address range. The function type in `large-inline-type` needs
  space only for a pointer.
- In `extent-word-pointer` even RV32 keeps 4,294,967,296 in the
  identity of the array behind the pointer. In `extent-word-function`
  a routine takes that many bytes by value and RV32 reports L0300.
  In `extent-word-zero-size` each element occupies zero bytes, so the
  same count fits. Reversing the dimensions in `extent-word-empty`
  requires the oversized element layout even for a count of zero.
- A measurement in a count can require the layout of the very record
  being placed. In `measure-sizeof-callback` the cycle still names the
  field that contains the callback. In `measure-sizeof-left` the
  division by zero in the other operand gets its own L0306.
  In `count-first-array` the alias `t: type = [sizeof s]u8` needs
  the layout of `s`. Its field of type `t` gets L0313 and the
  measurement gets L0305. In `record-first-array` the field starts
  the walk. The recursive request for the active layout gets L0313
  alone.
- In `variant-excess-cases`, two payloads overflow on RV32. L0300
  names the enclosing record once. A field in a later record that
  needs the failed layout gets L0304. In `variant-excess-invalid`,
  a bad field type prevents placement altogether.
- A distinct type with a fixed array base cannot pass by value across
  a C signature. A field of that distinct type gets L0346 even though
  a direct array field can succeed. A callback field can refer to an
  unfinished record by value. Like Ada's `Late_C_Fault`, the pass
  checks that part again after placement. `callback-self-plain` and
  `callback-self-natural` show the effect of the record's layout policy.
- Both dumps print folded values for integer and Boolean bindings.
  `distinct-constructor` converts back to `u8` to observe the result.
  In `carrier-conversion`, the inner `u16` fixes the operand width
  before the outer conversion to `u8`. A literal outside the target
  range in `u8(256)` gets L0300 on the literal. For the computed
  operand in `u8(255 + 1)` the same code points at the call.
- A complement or wrapping operation checks its operands before
  masking. A shift uses the whole count. In `shift-multiple` a count
  of `255 + 1` shifts all the bits out of a byte. A negative computed
  count gets L0306. In `divisor-range` invalid literals get their
  range errors without a second complaint about division by zero.
- [Cycle checks](../../compiler/landin/checking/cycles.ldn) start
  from different sites. In `image-after-second` a pair of copies has
  no initial image. A separate scalar read enters the cycle at the
  second binding. In `cycle-operand-right` the failed read and an
  overflowing conversion on the other side both get a diagnostic.
  In `short-self` the initializer `false and a` never reads `a`, so
  the binding has a value.
- In `overflow-chain` each scalar read of the failed sum gets its own
  L0300. In `overflow-image-wide` the constructor argument overflows.
  Two copies of the distinct value add no reports. Converting the
  last copy back to `u64` requires a scalar read and gets L0300.
  In `overflow-read-count` the failed module initializers already
  account for both errors. Neither array use adds another.

At `a9684bca1e22` the Ada checker accepted the array field in
`k: u128 = 18446744073709551619` followed by a struct containing
`f: [k]u8`. Asking for the offset of the next field then exited with
status 70. The initializer fits its type. Both checkers now keep the
wide intermediate until the use of `k` and report L0300 there. The
`bound-intermediate` pair also checks a sum that exceeds 64 bits before
a division brings it back into range. Only the wide initializer can
evaluate that sum. In `inferred-bound-sum`, `m := k + 1` inherits
the wide type. The count in `[m]u8` receives the same diagnostic as
a direct use of `k`.

An array type can precede both bindings. Each count walk records the
first typed operand and whether an intermediate exceeded 64 bits.
It waits for the entire initializer before testing that limit. This
lets the right operand in `(18446744073709551615 + 1) - k` supply
the width. Starting general inference during layout instead could
give `k` a default width or try to settle a declaration twice when
`j := lenof x` sized `x: [j]u8`. In `both-count-operands` the two
names in `[j - k]u8` each exceed the count magnitude. Each gets
L0300 at its own span.

An array name cannot supply a count. In `count-cycle-named`, reading
`x` in `j := x` must not demand the layout of `x: [j]u8` again. Both
declaration orders give L0305 at the use of `j`. A named alias or
record can have its own cycle diagnostic as well. In the
`count-storage` groups, `j := 2` at module scope supplies a count.
Inside a routine the same binding denotes runtime storage and gets
L0305 at its use in `[j + 1]u8`. A literal zero divisor in a local count gets
L0306 during layout and again when the routine checks operands. Only
layout evaluates the divisor in `1 / (2 - 2)`.

In `count-field-copy`, `j := v.a` copies an array field. The selection
has no module declaration of its own. The copy is a valid initializer,
so leaving its use as a count without a diagnostic let the compiler
reach lowering with no length for `[j]u8`. Both checkers now give
L0305 at `j` in the bound.

Extra probes on the same base found 22 differences in secondary
diagnostics on rejected inputs. The declaration cases now include the
distinct sources. Copying a failed distinct value and reading its
scalar need different checks. A failed dividend can suppress a zero
divisor report. A field that measures its own record through an alias
can get L0313 at the field instead of L0307 at the alias. The cases
also vary whether a pointer has already forced the alias.

At `e07bba98b` both repeatable Python translations and both Linux
binaries (x86-64 and arm64 under QEMU) agreed byte for byte with Ada.
Of 862 requests, 212 succeeded and 650 produced 977 diagnostics.
The refusal records compare ordered codes and primary and related
source spans. Seventy-four groups changed with the target width.
The SHA-256 of the Ada outputs in driver order was
`8770e54a4b9057f9353694c215da00c685ed8fe52ab862b40b9f505af9802dd5`.

The old translator refused an assignment to a record with a wide
field. To repeat the refusal on the new sources, run

```sh
git show 29596aad0bf2:compiler/trial/translate.py > "$out/before.py"
python3 -I -B "$out/before.py" compiler/landin/compare x86_64 > "$out/old.py"
```

At `e07bba98b` the refusal took 0.92 seconds and 15,308 KiB peak RSS.
The translator now checks each unsigned field at its declared width.
It translated 73 files totalling 794,169 bytes in 1.06 seconds with
16,924 KiB peak RSS. These are single GNU time observations on a shared
Linux x86-64 host. They establish no native build budget.

The translated comparison worked before the native build did. Copying
a folded value made Ada lowering load both limbs of a wide field as one
scalar. Lowering now copies the complete pair along the source and
destination paths. The [runtime case](../../compiler/tests/fixtures/runtime/wide-field-copy/main.ldn)
copies nested signed and unsigned fields and returns 42.

## Expression and routine checking

Build the probe as above. The following command runs the
[rooted programs](../../compiler/landin/expression_cases.py) alone.
`--semantics-only` includes them and the earlier semantic comparisons.

```sh
python3 compiler/landin/compare.py --native-only --expressions-only "$refine" "$out/ada/reference" "$out/expressions"
```

Each request supplies files through the same fake host used for project
selection. On success the probe prints a count and the declaration
identity and type of each module and local binding. Each typed expression
then gives its source, local node, syntax kind and normalized type.
A call also gives the declaration bound to its head, or zero for a
built-in type. On failure the comparison reads the ordered diagnostic
codes and primary and related spans. Warnings on a successful check
leave the type table visible.

- The [expression pass](../../compiler/landin/checking/expressions.ldn)
  can use a type on either side of an arithmetic operator before
  committing a literal to a width. It follows forward declarations
  during inference and distinguishes an inference cycle from a cycle
  between explicitly typed module values.
- [Calls](../../compiler/landin/checking/calls.ldn) use the resolved
  head to distinguish labeled arguments from struct fields. A result
  context can select the type of an anonymous struct or the length
  of an array repetition. The [float reader](../../compiler/landin/checking/floats.ldn)
  rounds decimal and hexadecimal literals at the chosen precision.
  A conversion to an integer or Boolean can also require the rounded
  sum, difference, product or quotient of literal operands. For example,
  `bool(1.5 - 0.5)` succeeds and `bool(1.1 + 1.2)` gets L0300.
- The [routine pass](../../compiler/landin/checking/routines.ldn)
  checks assignments, conditions, value arms, loops, numeric ranges and
  writes to named results. In an imported routine outside the roots,
  `x: i32 = true` contributes the type of `x` without checking the
  initializer. With `x := true + 1` inference needs the expression
  and reports L0301. Calling the routine through a second imported
  routine brings the body into the check.
- Every active module binding needs a static image. Even when a public
  `main` never reads `j`, the checker reports L0301 for `j: u8 = true`
  and L0306 for `j := 1 / (2 - 2)`. The `unused-value` and
  `unused-import` groups check both the entry module and an import.
- In a routine, `x + 1` and `1 + x` with `x: [2]u8` both type the
  literal as `u8` and produce a two-element array. Two arrays need
  the same length and element type. Neither arrays nor records compare
  directly. A module initializer cannot run the element operations.
  It can copy an array field of a named value. In `n * x - x`
  with `n: u8`, the product takes its shape from the right operand.
  The checker rejects `x + zeroed` at `zeroed` and `u8(x)` at `x`.
- With `v` a value of type `s`, `offsetof s.a` measures a field
  and `offsetof v.a` gets L0304. This holds for qualified names in
  an import too. In type position, `sizeof v.a` gets L0201. The
  declaration probe reads the checked length in `lenof v.a + 1`
  during the fold, so the addition sees the element count.

At `a100b5554` the x86-64 host translation agreed with Ada on 420
rooted groups at both widths. The 264 successful requests compared
353 bindings, 909 typed expressions and 89 applications. The 576
refusals compared 648 reports. Four groups changed with target width.
The 553 declaration groups at both widths gave 229 successes, 877
refusals and 1,302 reports. The SHA-256 digests in driver order were
`6c80b9c64b2acad2ece62643ff1f31245baed603c4b3274a94676c26a4d20cc0`
and `bbb95baf3ed1edd2a28ac28fc580b6ccac5ee4db55af87b2d3e1192d7b073e09`,
respectively.

This is a comparison over concrete programs. It does not establish
coverage of every expression or statement. Text, patterns, calls with
multiple results, generic instances, evidence, reference operations,
error paths and full control-flow and origin analysis lie outside
these cases. The shipped compiler still uses Ada.

## Generic instances and evidence

Build the probe as above. To run the [instance cases](../../compiler/landin/instance_cases.py)
alone, use

```sh
python3 compiler/landin/compare.py --native-only --instances-only "$refine" "$out/ada/reference" "$out/instances"
```

The [Ada reader](../../compiler/landin/reference.adb) and
[Landin reader](../../compiler/landin/compare/instances.ldn) give each
routine instance a key made of the declaration and its ordered type
and fixed arguments. Two uses of the same key share one body check.
A [specialized view](../../compiler/landin/checking/worklist.ldn)
keeps the routine’s facts, including the locals in a recovery arm,
apart from the facts of other instances of the same routine.

The first line counts diagnostics. On refusal the readers give each
code and both source spans in order. On success the driver sorts
whole records because the order in which the checkers intern keys
can differ. It preserves duplicates and every position inside a record.

| Tag | What the readers compare |
|---|---|
| 1 | Routine key, hidden tables by formal position and effective error set |
| 2 | Concept, represented type, inputs, evidence origin and providers in entry order, including a forwarded field and its table |
| 3 | Calling view, source and call node, and the selected routine key |
| 4 | Calling view, source and selection node, entry slot, hidden position, erased forwarding and evidence where present |
| 5 | Ordinary routine declaration and nonempty error set |

The [deduction pass](../../compiler/landin/checking/deduction.ldn)
matches nested patterns and checks repeated bindings against their
first occurrence. A recursive call with the same arguments reuses
the key. Changing the key on an expanding path gets L0340. In
`cycle-unrelated`, the generic call takes a literal while its caller’s
error set is open. In
[the circular case](../../compiler/tests/fixtures/negative/r490-generic-error-key-cycle)
the argument is the error itself. Its type would depend on the very
instance being requested. The second program gets L0340 even through
a local alias.

The [register](../../compiler/landin/checking/evidence.ldn) places
providers in concept order even when their labels arrive in reverse.
The cases include a missing entry, a duplicate conformance, two
different answers to a constraint, and two formals that need the
same table. For [erased calls](../../compiler/landin/checking/dispatch.ldn)
a concrete table supplies the shape. The runtime receiver supplies
the provider. A call can precede the construction that first brings
a parameterized table into the program. The checker revisits such
selections after the worklist closes.

In `reverse` the only route to the imported operation is the direct
call through `u32` in [swap](../../compiler/tests/fixtures/runtime/type-name-entry-call/main.ldn).
In `reverse-broken` the fake host supplies the same module with a
Boolean assignment in the provider. The refusal checks that selection
also reaches its body. The separate [execution evidence](#direct-calls-through-a-type-name)
below concerns the Ada compiler.

A family must apply its complete binder in order. A valid family
and a concrete provider for one of its members conflict before the
first call, in either declaration order. A missing parent gives a
refusal at the declaration and at each constrained call. In a diamond
the erased table counts a common ancestor once. Two different entries
of the same name make the selection ambiguous. The comparison checks
the related span too. A provider whose labels differ from the visible
ones cannot supply the call’s signature.

The `direct-unhandled`, `direct-try` and `direct-recovery` cases
assign the result of a fallible `i32.read` to an existing variable.
Inferring the type of a new local could select the entry early and
hide the missing edge in Ada’s error inference. The checker now
selects the signature before it closes the error sets. An unhandled
call gets L0329, `try` propagates the atom and the recovery arm can
pass it to another generic routine. In `constrained-relay` the
recovery itself belongs to an instance. Its caller stays open until
the recovered error has given the nested call a key. The
[checking suite](../../compiler/ada/tests/src/landin-tests-checking_suite.adb)
tests both paths in `entry errors precede graph closure`.

In `conditional-family` the binder needs a table for the inner type.
The checker looks for an existing table before it admits the family.
An outer application does not recursively supply its own premise.
In `entry-labels`, a positional receiver precedes a named argument
on a direct call and a constrained call. All three forms of dispatch
use the concept’s label even when the provider spells it differently.
A rejected family need not hide a second error. The combined case
reports L0341, L0317 and L0301 in source order.

An array literal can take its shape from a slice parameter. That
context stops at the argument and cannot supply an open formal
during deduction. An incomplete table supplies no direct entry.
A mismatched provider parameter gives the related span for L0341.
In `body-mismatch-shared`, two instances report the same error once.
In `body-mismatch-distinct` the mismatches involve different types.
Both reports survive despite their identical spans. The checker
compares the kinds or fixed values named in these diagnostics.
In `body-range`, 300 fits neither `u8` nor `i8`, so both reports
survive. In `body-pointer`, Ada describes both pointer types as
“a pointer”. The four instances of `h` give three reports.
The comparison checks the counts, codes and spans. It does not
compare the rendered messages.

At `179d8172f` the x86-64 host translation agreed with Ada on 184
groups at both widths. The 126 successful requests gave 210 routine
instances, 140 tables, 236 generic calls, 198 evidence selections and
78 ordinary error sets. The 242 refusals gave 302 reports. The
`sizeof usize` count changed one group with target width. The SHA-256
digest in driver order was
`e2e913bd525b9d340f7c71a70efb83bfd5630be694696f9dfbde1706e3e35adc`.

The [additional controls](#verification-and-semantic-parity) check
the undeclared head of an unused conformance family. Both readers
now give L0341 where the head is written. A predeclared scalar also fails this check
because it cannot name a type family. The controls check aggregate
conditions, array updates, slice expressions and reports tied at one
primary span. The checker breaks ties by severity, code and diagnostic
text. Swapping the order of instantiation tests the tie break. The
driver keeps refusal records in the order each reader supplies.

The semantic probes reserve a 32 MiB stack for caller-owned tables.
The parser depth controls still use their original stack. The cases
exercise checking only. They do not execute the selected Landin
providers or establish full pattern, control-flow, permission or
origin checking.

## Flow, origins and escape checks

Build the Ada reader as in the [frontend recipe](frontend.md#repeat-from-the-repository-root).
The [driver](../../compiler/landin/compare.py) includes the
[flow groups](../../compiler/landin/flow_cases.py) in `--semantics-only`.
To repeat just these groups, use a fresh output directory.

```sh
python3 compiler/landin/compare.py --native-only --flow-only "$refine" "$out/ada/reference" "$out/flow"
```

The [flow pass](../../compiler/landin/checking/flow.ldn) runs after
the instance and error worklists close. Each body starts with its
own parameters. A join keeps writes made on every arriving edge
and unions possible origins, consumptions and conflicts with a live
view. A loop reaches a fixed point before reporting. Transfers run
deferred calls down to the destination scope. Failure also runs
undo calls. A call that cannot return normally can still reach its
recovery arm or propagate failure through `try`.

A control at the end of a routine block supplies its result only
when an arm supplies a value. Otherwise each surviving path must
have assigned the named result. A control used as the entire
expression body owes a value on each fallthrough. Reports about
the same missing value fold together after source ordering.
For an empty arm the report stands on the control and names the
gap between the delimiters. A missing `else` can still give a
separate report. A failing call that leaves its `else` to the
enclosing `if` names that token in the unhandled failure report.
A `noreturn` body gets one report however many normal exits it has.
A `return` that runs a diverging deferred call never reaches the
caller. The checker requires no assigned result on that path. A
return before the `defer` still counts as a normal exit.
For a generic `noreturn` call the groups also check that a write
in its recovery arm reaches the next read. The call contributes
no normal path on which the write could be missing.

A diverging call can end a control arm. For a concept operation
the checker learns this from the selected signature. A binding,
assignment, argument or operator that needs a value cannot take
such a call as its input, even under `try`. When the other operand
is a call with the wrong number of arguments, the checker reports
that fault and any unhandled failure. It has no result type from
that call with which to check the operator. A wrong argument
count still leaves a `noreturn` call without a normal successor.
A call with several named results supplies an aggregate. The
groups check destructuring and the refusal to use that aggregate
where a scalar is required. Two calls can supply the same aggregate
when the names and types match in order. A copy or control join
keeps the possible origins of each named field separate. A partial
write leaves the whole set of possible origins for subsequent reads.
In a flat destructuring pattern the checker looks up even a
discarded field. An array literal cannot infer its element type
from a list of named results.

The [nested cases](#verification-and-semantic-parity) check the
source before looking up any fields. A direct struct construction
gets L0334. Binding that construction to a name first permits
destructuring. Each inner name gets its field's type and origins,
even when the body reads a different field. The expression reader
can print a list of named results. Trying to deduce a generic type
from the whole list gets L0340. Selecting a field first supplies
an ordinary type.

The two readers use the instance records above. A probe must
parse and resolve before it reaches checking. If either step
fails, the Ada reader raises `Program_Error` with the earlier
diagnostic. Such a probe gives no checker result.

The effective error sets include inferred errors from direct
failure, propagation and recovery. Refusals compare codes and both
spans in order. Neither reader publishes its private origin tables.
Instead, for each of the seven nonempty sets of three pointer
parameters, a program assigns exactly those possible sources to
its result. The driver tries all eight declarations of the result’s
sources and repeats the experiment with slices. Exactly the
matching set must pass. Every other declaration must give just
L0316. These 112 groups
distinguish every set in this experiment at each target width.

Other groups exercise held arguments, a store through an alias,
views live across an `inout` call, sink arguments, a literal lent
as a slice, destructuring, an escape into another parameter and
a reference across `compiler.stack_switch`. The switch cases check
the save and resume operands and the continuation. They do not
switch a running stack.

At `9f4eafa73` the 660 groups gave 266 acceptances and 1,054 refusals
with 1,288 reports across both widths. The flow answers agreed across
widths. Their digest in driver order was
`658d2d07ac99aec42b274ed7509e026cde19d1f017bac90f1aea067fa99f28e7`.
The groups include 261 negative and 54 runtime fixture sources.
A runtime source here exercises checking only.

Both readers now retain the complete sequence of fields and literal
indices when a call consumes an element. Reading that element, its
row or the whole array gives L0302 until a write covers the consumed
path. A sibling remains live. The [additional cases](#verification-and-semantic-parity)
also check computed indices, restoration and the obligations of
`inout` at entry, return and failure. A slice element is inadmissible
as a sink argument. After L0337 a literal index still identifies
the element for recovery. A later read gives one L0302, even if it
selects a field or an array element. A rejected field selection as
the sink argument has no checked field index and creates no such
fact. Reading a sibling, the descriptor for `lenof` or a record
containing the descriptor adds no report. If the descriptor itself
was consumed, indexing reports its read once, before the index runs.

A permitted assignment restores the place it covers. A refused write
suppresses further reports about missing assignments but leaves
consumed places unavailable. The controls check both source ranges
for these reports, including when the index calls a function.
A loop can carry a consumed element to a read earlier in the body.
The readers check that read even when no earlier statement has
produced a diagnostic.

The wider flow audit selects single-file inputs by diagnostic code
or runtime fixture name. At `8d31b7c7f0ee` each width gave 338 matches,
nine stops and five differences. Both widths now give 64 acceptances
and 288 refusals in agreement. This selection skips 78 imports.
The remaining input, `r440-optional-origin-edges`, needs a companion
file. The Ada reader stops at the undeclared name `absent` (L0201).

## IR construction and scalar lowering

Run the [frontend recipe](frontend.md#repeat-from-the-repository-root)
through the Ada reference build, then use a fresh output directory.

```sh
python3 compiler/landin/compare.py --native-only --scalar-only "$refine" "$out/ada/reference" "$out/scalars"
```

The [Landin builder](../../compiler/landin/lowering/program.ldn) walks
the resolver's dense declaration numbers in definition order. It assigns
each reached routine or datum its item number and internal symbol before
filling any body. Forward calls and recursion can therefore use the
same map. The builder gives each item separate runs of slots, blocks and
instructions. Values name instructions within the item. Operands must
come from earlier instructions in the same block. When the right operand
might change blocks the left travels through a slot, even in a simple
sum. A call saves earlier arguments in written order and reloads them
in formal order. A logical value uses a temporary at the join. A logical
condition can branch straight to either destination.

The [comparison](../../compiler/landin/scalar_cases.py) sends the same
fake project to Ada and Landin for Linux x86-64 (65,520) and RV32
(65,519). The Ada reader projects the tables immediately after lowering.
It includes declaration numbers, parameters, named results, Boolean
images, scope numbers, instruction order, block membership, operands,
destinations, removable checks and source file and byte spans. This is
private test output. Neither compiler reads it. Each Landin run fills
roomy arrays, fails with space for one instruction too few and retries
in the same storage with exactly enough items, slots, blocks, instructions
and operands. Both successful projections must equal Ada byte for byte.
The driver repeats this on binaries compiled for Linux x86-64 and
arm64, the latter under QEMU.

For programs with a hosted entry the test evaluates the matching integer
and Boolean instructions and compares the answer to an expected value
and a separate build by Ada with optimization off. On x86-64 this runs
the executable linked with libc. On RV32 it assembles the compiler's
output with a short entry that calls `main` and exits with its return
register. The pinned RISC-V assembler and linker select ILP32 and
`qemu-riscv32` runs the result. This checks routine execution only.
It exercises no firmware startup, peripherals or board. A trap must
stop at the expected expression in the evaluator and give SIGILL on
both machines. The hosted report must also identify its line and column.
The tests distinguish a checked `usize` addition from wrapping, a
short-circuited divisor from a reached one, and overflow in an unchecked
block from a division that still traps.

At `83fecb681` the 62 groups yielded 124 matching units. The 45
executable programs gave 90 results, including 19 traps. Three programs
gave different results at the two widths. The SHA-256 of one Ada reply
per target per group in driver order was
`2e6c1984c4ceede0930c6ad782c44da480868ec46b45f0d982e96aeacde3d0fb`.

The scalar run covers ordinary scalar slots and module data, by-value direct
calls, conversions, arithmetic, comparisons, conditions, blocks, returns,
`while` and unconditional loops with unlabelled transfers. Floating-point
examples compare IR only. The reader has room for 512 items, 2,048
slots and blocks each, 8,192 instructions and operands each, and 256
arguments per call. This is a subset comparison. In particular Ada
lowers 128-bit integer values through array slots. The [next comparison](#lowering-across-target-widths) covers these
with the other forms of aggregate storage.

At `736490732047`, `wc -l` on the two Ada IR files and the four
lowering files listed [above](#comparison-boundaries) gave 10,834
and 25,172 lines respectively. Counting from each body header through
its named end in `landin-stages-lowering.adb` gives the following
boundaries for extending the comparison. The counts include comments
and nested routines.

| Body | Lines | What to compare separately |
|---|---:|---|
| `Write_Shaped_Value` | 649 | Storage transfers and overlapping places |
| `Lower_Call` | 1,377 | Address arguments, evidence and indirect calls |
| `Lower_Slice_Into` | 1,335 | Slice storage and text conversions |
| `Lower_Loop` | 1,649 | Traversal, iteration state and exits |
| `Lower_Statements` | 2,990 | Assignments, result storage and cleanup edges |
| `Lower_Through` | 519 | Forwarding through evidence |

## Lowering across target widths

Use a fresh output directory with the [same Ada reader](#ir-construction-and-scalar-lowering).

```sh
python3 compiler/landin/compare.py --native-only --lowering-only "$refine" "$out/ada/reference" "$out/lowered"
```

[The cases](../../compiler/landin/lowering_cases.py) include complete
runtime and negative fixture sources, smaller programs that isolate one
operation, and imports in the fake filesystem. Requests 65520 and 65519
select the 64-bit and 32-bit descriptions. The reader prints the count
of errors first. A refusal gives each code and the primary and related
source numbers and byte ranges, in report order. One case calls an
imported fallible routine without handling its error. The two ranges
must then belong to different sources.

On success the driver compares the ordered projection of the two units
before optimization. It includes definitions, slots, block scopes,
instruction kinds and operands, destinations, storage paths and source
spans. Static images carry scalar folds, compact repetitions, nested
descriptors, variant tags and function targets. A run that fills the
instruction array one instruction short must fail. A retry in the same
storage with the measured lengths for items, slots, blocks, instructions,
operands, paths, image cells, descriptors and assembly operands must
give the same projection. The driver saves the request, the Ada answer
and each reader's answer under the group name and target width.

The following observations distinguish programs with similar results.

- The alias and view assignments read the old destination before the
  first overlapping write. A computed destination is reached once.
  A match through an inout argument, pointer or slice keeps the holder's
  address. A computed index into an array value takes a copy. Array
  payloads retain the case and field along the path.
- On a transfer, cleanups run in reverse registration order down to the
  destination's scope. Failure runs both deferred and undo actions.
  Recovery has its own continuation. A trap has no cleanup successor.
- A call captures its function or erased receiver before evaluating the
  arguments. The callee can come from an indexed local or module
  array, a slice, a parameter or a dereferenced pointer. A later
  argument can replace the original descriptor.
  The failure slot is separate from the result. A generic instance
  gets its number on first use, including a use from a provider or
  from the tail checked for an implicit result.
- Layout questions retain the declared shape. The comparison observes
  size, alignment and offsets, the lanes of array operations, and the
  register and memory operations each target accepts. A wide integer
  uses two 64-bit limbs even when a pointer occupies four bytes.
  Comparisons of distinct wide integers save the wrapper before
  extracting its two limbs. A stored conversion assigned to a module
  datum builds the result in a temporary before copying it into place.
  A flag update through a slice retains the selected element across
  the right operand and stores through the address of the flag field.
  A bitwise expression can write straight to that field.
  Slice size multiplies the target word size by two. An array asks
  for the count times the element size. The operand order is visible
  even where multiplication would give the same answer.

At `54345bfa1`, the 319 groups gave 604 units and 34 refusals.
Forty-one groups gave different records at the two widths. The SHA-256
of the ordered Ada replies, one per group and target, was
`3fb4863be65d55009b160b1f37ce128c17c4d2499ece746f27f3655051883123`.

## Verification and semantic parity

The [verifier](../../compiler/landin/verifier/graph.ldn) runs after
each successful fill, including the exact-fit retry. It first checks
table bounds, block ownership, terminators and operand order. It
then selects each item's checked instance and checks its frame,
static images, calls, storage paths and operators. The entry walk
must reach every block. For each local address slot a second walk
stops at stores. Any read it reaches lacks a store on some path.
The checker and its type descriptors are trusted. A short scratch
array raises `syntax.no_room`. The reader returns 4 for that error,
including exhausted lowering tables, and 2 for unsupported lowering.

Run the following from the repository root on Linux x86-64 after
[the lowering comparison](#lowering-across-target-widths). To repeat
the same substitutions, first run the lowering comparison and the
first command below on a checkout of `8d31b7c7f0ee`. Keep that
`survey/results.tsv` as `$base_survey`. Use a fresh output directory
for the current tree. Omitting `--survey` runs the controls and wider
flow selection alone.

```sh
python3 compiler/landin/lowering_audit.py "$out/ada/reference" "$out/lowered/x86_64" "$out/survey"
python3 compiler/landin/parity.py "$out/ada/reference" "$out/lowered/x86_64" "$out/parity" --survey "$base_survey"
```

On `35cfb1e98866`, run the lowering comparison without `--native-only`
to generate the Python reader for this additional check.

```sh
python3 compiler/landin/malformed.py "$out/lowered/x86_64.py" "$out/ada/reference"
```

The [malformed unit test](../../compiler/landin/malformed.py) intercepts
the x86-64 translation at the verifier call. At each width it checks
15 valid programs, rejects 35 individual corruptions, tests short
scratch space and restores each changed field. The restored programs
must still give Ada's projection twice. The cases include invalid
cursors, overlapping blocks, a missing successor, a forward operand,
a changed parameter mode, bad images and invalid call targets.
The Ada verifier has its own malformed units in the `verifier` suite.

The [runtime survey](../../compiler/landin/lowering_audit.py) supplies
the fake host with one file. It selects every runtime fixture with just
one Landin file, directly in its directory, up to 60,000 bytes. It
writes each outcome to `results.tsv`, keeps the input and both answers
for disagreements and saves stderr for absent Ada replies. Its exit
status records completion. Read the counts to judge agreement.

| Tree | Bits | Inputs | No Ada reply | Equal | Landin stopped | Different replies |
|---|---:|---:|---:|---:|---:|---:|
| `8d31b7c7f0ee` | 64 | 1,586 | 933 | 608 | 16 | 29 |
| `8d31b7c7f0ee` | 32 | 1,586 | 935 | 606 | 16 | 29 |
| `54345bfa1` | 64 | 1,587 | 933 | 654 | 0 | 0 |
| `54345bfa1` | 32 | 1,587 | 935 | 652 | 0 | 0 |

All 45 differences at each width preceded the unit comparison.
The corrections cover contextual literals and control joins, named
calls, retained references, nested aliases, text traversal, generic
representations, evidence, distinct conversions and target checks.
The additional fixture assigns both literal and local signed and
unsigned wide integers to a variant payload and reads both limbs back.

The missing replies stop before the Ada reader can supply a comparison
record. At 64 bits, 929 requests lack a module (L0006), two lack a
declaration (L0201) and two fail a fixed assertion (L0324). At 32 bits
the corresponding counts are 912, three and three, with another 17
imports unavailable on the target (L0015). These exclusions describe
the one-file requests. The ordinary fixture harness can supply libraries,
companion files and different target facts.

The [controls](../../compiler/landin/parity_cases.py) compare both
widths through the expression, instance or lowering request as
appropriate. The [driver](../../compiler/landin/parity.py) compares
diagnostic codes and both source ranges in order. Only successful
instance records are sorted. It also checks the expected code lists
for consumption and restoration independently of the Ada reader.
At 64 bits, 103 requests succeeded and 221 were refused. At 32 bits,
101 succeeded and 223 were refused.

For the substitutions, take the 608 agreeing 64-bit inputs on the
starting tree. On all lines except those starting with `public main`,
replace one whole type name at a time. At 64 bits use `u32` to `u16`,
`u8` to `u32`, `i32` to `i128` and `u16` to `u64`. At 32 bits use
`i32` to `i64` or `i8`, `u64` to `u128` and `usize` to `u16`.
Skip unchanged inputs. Of 1,712 requests on the starting tree, 922
units and 685 refusals agreed, 90 differed and 15 lacked an Ada
reply. One cleanup case needed 8,202 path entries. The reader now
provides 16,384. Five substitutions exposed the missing second limb
in Ada's variant payload assignment.

There are now 960 matching units and 742 matching refusals. The ten
remaining missing replies are all at 32 bits. Five substitutions
make the source fail parsing (one L0101 and four L0103), two leave
`copy` undeclared (L0201) and three fail a fixed assertion (L0324).
The two surveys log those exclusions separately from agreements.
The SHA-256 of the comparable answers to the controls, flow selection
and substitutions in driver order, including both copies of each
successful unit, was
`eb4222be9f9f9f8b139dca277b3f142ee0904c19433e5657cbb3f7a37f3c198c`.

The projection leaves out private table identities and some signature
and type metadata. These comparisons establish agreement on the
tested inputs. They do not prove that the verifiers reject every
possible malformed unit. The gate continues to use the Ada compiler.

## Bootstrapping the comparison

The base translator refused the second `report` record. Reproduce with

```sh
git show d5a4805bf3f9:compiler/trial/translate.py > "$out/before.py"
python3 -I -B "$out/before.py" compiler/landin/compare x86_64 > "$out/old.py"
```

The translator now keeps each imported module's definitions in its
own Python function scope. The parser and resolver both define `report`,
and both the scanning library and resolver define `table`. Duplicates
within a module still fail. The translator remains a trusted subset.
For example, it reserves the Python built-in `list` as a local name.

At `1ea92a8c4` each translation read 49 files totalling 578,479 bytes, including both
text library modules. Repeating each translation produced identical
bytes. The debug reference build check and focused comparison together
took 68.66 seconds with peak child RSS of 187.2 MiB on a shared Linux
host. The [stream trial](../../compiler/trial/run.py) rebuilt identical
binaries per architecture. These runs establish no native host budget.

## Direct calls through a type name

With only `import core/bits` and the direct call in the conditional
of [swap](../../compiler/tests/fixtures/runtime/type-name-entry-call/main.ldn),
the original RV32 compiler stopped in lowering because it had skipped
the body of `reverse_bytes_u32`. Neither the concept nor its provider
appears as a resolved name in that call. A first fix for scalars still
left the body of `box_count` unchecked in an imported module. The checker
now matches the concrete type and entry name to find the concept.
Its existing conformance walk then reaches the providers (D3555).

The fixture checks that `0x01020304` becomes `0x04030201` on the true
arm and stays unchanged on the false arm. It returned zero on RV32
at both profiles below. This invocation runs a supplied program, so
check the return values in its output.

```sh
python3 environments/cortex-m/backend_corpus.py --refine "$refine" \
    --tools "$HOME/.cache/landin/cortex-m" --output "$out/rv32" \
    --program compiler/tests/fixtures/runtime/type-name-entry-call/main.ldn \
    --root . --level rv32imac --profile none-off --profile speed-auto --jobs 2
```

For the [imported struct](../../compiler/tests/fixtures/runtime/an-unreached-routine-is-checked-with-its-module-only/main.ldn)
use the same profiles with that file as the program and the fixture's
`root` directory as the root. Both runs returned 42 at `11018ad96`.
That requires `tally.box.count(b)` to return 3 while the checker leaves
`tally.broken` alone. At the same commit the scalar program again
returned zero, and the scope comparison reproduced the digest above.
