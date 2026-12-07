# What is left in `core/*`: a read for R24.60

*An input of the third roadmap, the finding R24.60's exit evidence names.
It is not edited once R24.60 is complete.*

2026-12-07, over main `e00331325`, which is R24.50 complete. Read-only.
The graph below comes from the `import` lines of every `.ldn` file under
the five roots, a module being a directory, so a submodule such as
`core/io/fake` is a module of its own. None of the branches running beside
R24.60 that day, batch 21 among them, adds a module to `core` or changes
an import of one, so the graph is the one the R24 gate meets.

The rule the maintainer set for the phase: everything may import a `core`
module, no `core` module imports everything else, and what stays in
`core/*` is either something another library module is written over or
what a program of any kind reaches for first.

## The graph after R24.50

`core/*` holds 32 modules, 27 at the top and 5 submodules, in 76 files and
28,817 lines; R24.40 and R24.50 moved 24 modules, submodules counted, and 58,526
lines out. An import is named without its `core/`. *Reach* is how many modules a
program that imports the module loads with it, every import followed.
*Imported by* lists the library's modules only; fixtures, examples and
board programs are not counted.

| module | lines | imports | reach | imported by (library) |
|---|---:|---|---:|---|
| `core/arena` | 133 | `mem` | 1 | none |
| `core/args` | 1251 | `io`, `mem`, `panic`, `text`, `vec` | 10 | none |
| `core/atomic` | 292 | none | 0 | `hosted/events`, `hosted/system`, `hosted/thread`, `hosted/thread/lock`, `platform/posix`, `platform/windows/sockets` |
| `core/big` | 1790 | `big/limbs`, `bits`, `cmp`, `mem`, `panic`, `text` | 7 | none |
| `core/big/limbs` | 1429 | `bits`, `cmp`, `panic`, `text` | 7 | `core/big`, `core/text` |
| `core/bits` | 750 | `mem` | 1 | `core/big`, `core/big/limbs`, `core/random`, `core/text` |
| `core/cache` | 105 | none | 0 | `platform/cortex_m/l1` |
| `core/cmp` | 386 | none | 0 | `core/big`, `core/big/limbs`, `core/io/fake`, `core/map`, `core/net`, `core/random`, `core/sort`, `core/text`, `core/time`, `hosted/system` |
| `core/diag` | 203 | `io`, `mem`, `text` | 9 | none |
| `core/fault` | 207 | `mem` | 1 | none |
| `core/fibre` | 327 | `mem` | 1 | `core/fibre/stacks`, `core/io/fake`, `core/io/signal`, `hosted/blocking`, `hosted/events`, `hosted/thread` |
| `core/fibre/stacks` | 285 | `fibre`, `mem` | 2 | `hosted/events` |
| `core/io` | 2322 | `mem`, `text`, `time` | 8 | `core/args`, `core/diag`, `core/io/fake`, `core/io/signal`, `core/net`, `core/random`, `hosted/blocking`, `hosted/events`, `hosted/system` |
| `core/io/fake` | 2611 | `cmp`, `fibre`, `io`, `io/signal`, `mem`, `net`, `text`, `time` | 12 | none |
| `core/io/signal` | 85 | `fibre`, `io` | 10 | `core/io/fake`, `hosted/events` |
| `core/iter` | 23 | none | 0 | `core/map`, `core/text`, `core/tree`, `strings/regex`, `strings/unicode` |
| `core/line` | 130 | none | 0 | none |
| `core/map` | 919 | `cmp`, `iter`, `mem`, `vec` | 4 | none |
| `core/math` | 6105 | none | 0 | `core/random` and every module of `numeric` but `numeric/fractional` |
| `core/mem` | 1062 | none | 0 | 19 of `core`, 7 of `hosted` and `platform`, every module of `strings` |
| `core/net` | 1587 | `cmp`, `io`, `mem`, `text`, `time` | 9 | `core/io/fake`, `hosted/blocking`, `hosted/events`, `hosted/system` |
| `core/panic` | 37 | none | 0 | `core/args`, `core/big`, `core/big/limbs` |
| `core/pool` | 291 | `mem` | 1 | none |
| `core/random` | 332 | `bits`, `cmp`, `io`, `math` | 10 | `numeric/distribution`, `numeric/learn` |
| `core/region` | 248 | `mem` | 1 | none |
| `core/sort` | 117 | `cmp` | 1 | `numeric/learn`, `strings/regex` |
| `core/spill` | 206 | `mem`, `vec` | 2 | none |
| `core/text` | 4756 | `big/limbs`, `bits`, `cmp`, `iter`, `mem` | 7 | `core/args`, `core/big`, `core/big/limbs`, `core/diag`, `core/io`, `core/io/fake`, `core/net`, `hosted/blocking`, `hosted/events`, `hosted/system`, `platform/posix`, `platform/windows`, every module of `strings` |
| `core/time` | 140 | `cmp` | 1 | `core/io`, `core/io/fake`, `core/net`, `hosted/blocking`, `hosted/events`, `hosted/system` |
| `core/tree` | 246 | `iter`, `mem`, `vec` | 3 | none |
| `core/vec` | 209 | `mem` | 1 | `core/args`, `core/map`, `core/spill`, `core/tree`, `strings/regex` |
| `core/zone` | 233 | `mem` | 1 | none |

## What it shows

1. **Nineteen modules are written over by another library module**:
   `atomic`, `big/limbs`, `bits`, `cache`, `cmp`, `fibre`,
   `fibre/stacks`, `io`, `io/signal`, `iter`, `math`, `mem`, `net`,
   `panic`, `random`, `sort`, `text`, `time` and `vec`. They stay by the
   rule's first clause. Thirteen are imported by no library module, and
   stay only by its second. Seven of those are the allocators and
   containers, the idiom every program of the language is written in:
   `arena`, `pool`, `region`, `zone`, `map`, `tree` and `spill`. `big`
   stays by D4340, as what a number is. That leaves `args`, `diag`,
   `line`, `fault` and `io/fake`, read below.

2. **`core/net` and `core/io` do not import each other.** `core/io`
   imports neither `core/net` nor its own fakes. `core/net` imports
   `core/io` for `io.io_failed`, `io.file` and the reader and writer its
   `network` refines. The edge back is `core/io/fake`'s: its memory
   network fakes `net.network` and imports `core/net`. Read by directory,
   `core/io/` reaches `core/net` and `core/net` reaches back. Read by
   module, the dependency runs one way, as D348 chose when it split them:
   `core/net` and `core/io/fake` import `core/io`, and `core/io` imports
   `core/time`. Whether the fakes stay is Q-910.

3. **`core/args` stays.** It is what a program with a command line
   reaches for first, and a firmware console's line split into words is
   one too, as its opening says. It imports only `core` modules, and
   `core/io` only for the process's arguments and the streams its help
   is written to. Nothing to ask.

4. **`core/line` is imported by no library module.** It is imported only by
   the drivers of the board programs and the derived serial driver, which
   are not library modules. It holds no register and serves every
   target (D955). Whether it stays is Q-911.

5. **`core/diag` is imported by no library module.** It is imported by the
   prototype-derived parsers and the hosted example. It is a log of
   positioned notes over `text.position`, which is what a reader of text
   reaches for, not a program of any kind. The broader library's
   logging, which the maintainer chose on 2026-11-27, is to be a second
   concept of a log. Whether `diag` waits for it is Q-912.

6. **`core/fault` and `core/io/fake` are test doubles**, 2,818 lines. One
   wraps any allocator to fail on the nth call. The other holds the fakes
   of a system's providers: a volume, a network, a clock, entropy,
   terminals and signals. No library module imports either. A test of any
   program reaches for them, and the firmware lanes run the fake signals
   and try the memory network, so they are needed wherever `core` is. That and finding 2
   are Q-910.

7. **There is one cycle, and nothing checks the gate's second
   condition.** `core/text` imports `core/big/limbs` to read and write
   floats and decimals exactly. `core/big/limbs` imports `core/text` for
   one thing: `limbs.read_decimal` and `limbs.read_hex` fail with
   `text.invalid_number`. Mutual imports are legal, and the cycle is no
   hub. But the R24 gate asks that no `core` module import every other,
   held by a check, and `check.py` holds only that no `core` module
   imports a subject namespace (D4340). `core/failure`, the hub D4280
   removed, was in no cycle, as the inventory of 2026-11-16 found; it was
   a low module, imported by `core/fibre`, whose imports reached nearly
   the whole of `core`. The largest reach today is `core/io/fake`'s, 12
   of the other 31. What the check holds is Q-913.

No module beyond these is proposed to leave. Each question's recommended
answer says whether it adds an item before the gate.
