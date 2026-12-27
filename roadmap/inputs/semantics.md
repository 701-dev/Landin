# Comparing semantic stages

Ada still compiles every program. The separate Landin path selects
modules, evaluates fixed conditions and resolves imports and lexical
names over the published syntax trees. Both selection and lookup use
the scanner's shared spelling table.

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
python3 compiler/landin/compare.py --resolution-only "$refine" "$out/ada/reference" "$out/scopes"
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
declaration on duplicates. This leaves wording, suggestions and fixes
for the full resolution comparison. A type name bound to a value can
pass resolution and still fail checking.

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
python3 compiler/landin/compare.py --projects-only "$refine" "$out/ada/reference" "$out/projects"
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
assertions or the native filesystem. The body walk still covers only
the lexical subset above and simple calls and selections. Application
classification, general body resolution and diagnostic wording and fixes
belong to the next comparison.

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
