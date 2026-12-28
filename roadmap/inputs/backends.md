# Comparing backend stages

Ada still builds every shipped command. The separate Landin reader
now computes the control flow and slot intervals that register
allocation uses. It stops before rewriting or emitting code.

## Comparison boundaries

At `769d4a92bb78`, counting lines including comments in tracked Ada
bodies and specifications gives the following boundaries. Paths are
under `compiler/ada/src` unless stated otherwise.

| Sources | Files | Lines |
|---|---:|---:|
| `checking/landin-ir-*`, excluding verifier and dump | 48 | 26,289 |
| `backend/` | 75 | 88,199 |
| `platform/` | 14 | 5,266 |
| `driver/` | 52 | 29,262 |
| `server/` | 19 | 5,747 |
| `compiler/ada/tests/src/` | 120 | 156,184 |

Control flow and liveness together occupy 517 lines of the first row.
They can be compared on the [verified units](semantics.md#verification-and-semantic-parity)
without depending on an instruction selector. In the backend row,
the x86-64 and arm64 families account for 18,488 and 12,024 lines.
RISC-V, Cortex-M and Xtensa account for 14,225, 12,923 and 9,945.
WebAssembly has 2,644. These counts group files by the family name
after `landin-backend-`. Shared code such as firmware startup, debug
information and the toolchain adapter is outside those family counts.

The [fixture launcher](../../compiler/tests/README.md#choosing-a-compiler)
covers external driver calls. Neither it nor a successful run of the
comparison reader replaces any of the 120 Ada test sources. In particular
the stage tests still own fake host effects, the IR suites construct
malformed units directly, and the native adapter tests exercise process
and filesystem failures. The [migration matrix](production-compiler.md#what-all-three-paths-must-preserve)
describes the evidence required before a switch.

## Slot intervals

In the pinned Linux x86-64 shell, run from the repository root.

```sh
out=$(mktemp -d)
./scripts/dev-build.sh
refine="compiler/ada/build/$LANDIN_BUILD_TAG/debug/bin/refine"
REFERENCE_OUTPUT="$out/ada" gprbuild -p -P compiler/landin/reference.gpr
python3 compiler/landin/compare.py --liveness-only "$refine" "$out/ada/reference" "$out/live"
python3 compiler/landin/malformed.py "$out/live/x86_64.py" "$out/ada/reference"
python3 compiler/landin/compare.py --lowering-only "$refine" "$out/ada/reference" "$out/ir"
```

Tags 65,518 and 65,517 select Linux x86-64 and RV32 target facts.
The [reference](../../compiler/landin/reference.adb) runs Ada's
`Control_Flow.Make`, `Liveness.Loop_Depths` and `Liveness.Slot_Intervals`
after lowering. Each successful response gives the two successors
of every block, its depth and ordered predecessors, then the first
and last positions of each slot. Position zero denotes entry. The
[Landin analysis](../../compiler/landin/optimization/intervals.ldn)
uses one node per block, one interval per slot and one record per
block and slot that meet, including parameters at entry. It walks
backwards from reads that precede writes, charging one visit per
incoming edge against a shared budget of 32 times the sum of values,
blocks and one. If another edge would exceed that budget the slot
covers the entire routine.

At `63faad260` all four readers (both Python translations, Linux
x86-64 and Linux arm64 under QEMU) agreed with Ada on 319 groups at
both widths. Of 638 requests, 604 produced units and 34 produced the
expected refusals. The two targets gave different responses for 16
groups. The SHA-256 over Ada responses in driver order was
`a8b6edec102b96f22a653fa4d0674da05a7aa519151b714e9e36cc429f137270`.
Successful responses must repeat after storage exhaustion and exact
refill. The [translated controls](../../compiler/landin/liveness_cases.py)
also exercise three short workspaces, nested loops, two latches,
unreachable code and a self-loop. The 256-block chain gives 96 exact
intervals followed by 32 conservative ones.

## Bootstrap

The comparison imported 126 files (1,685,931 bytes) before this port
and 129 (1,697,894 bytes) after it, including the text library.
To reproduce the earlier translator's refusal of the array of records
with a Boolean field, use the new sources with the old translator.

```sh
git show 769d4a92bb78:compiler/trial/translate.py > "$out/before.py"
python3 -I -B "$out/before.py" compiler/landin/compare x86_64 > "$out/before-reader.py"
```

The translator now also replaces a field of an indexed record through
the backing view. The graph walk uses such writes while its working
stacks share the node array. The focused comparison at `86ab9fe48`
took 315 seconds with peak child RSS of 563 MiB on a shared Linux
host, including repeat translations and the two binary builds. The
[stream trial](../../compiler/trial/run.py) rebuilt identical binaries
for each architecture. Neither measurement establishes a native
bootstrap budget.
