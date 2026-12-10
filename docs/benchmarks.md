# The Benchmarks Game, measured

All ten programs of The Computer Language Benchmarks Game are Landin
fixtures, and this page records what they cost against the game's own
programs in other languages on one machine. It is derived from
measurements and decides nothing: `ROADMAP.md` owns the work they led to,
and the fixtures in `examples.md` are the programs.

The first section measures all ten, and one command measures them again.
The sections after it are the history of the first five: the baseline
taken in October before any code-generation work aimed at them, and each
later measurement added beside it rather than in its place, so the page
keeps showing what changed.

## All ten programs

`scripts/benchmarks.py` built and ran every program below on 5 December
2026, inside the pinned environment:

```sh
nix develop
python3 scripts/benchmarks.py --compiler main=PATH --core N --output DIR
```

It fetches the game's source archive and takes from it each program
`compiler/tests/measure/benchmarks.json` names, refusing one whose SHA-256
differs. C and Ada build with the pinned environment's GCC and GNAT
16.1.0; Rust, Go, Node.js, Python, the libraries GMP and PCRE2, and GNU
`time` where the system has none are nixpkgs' at `flake.lock`'s revision,
which the script builds with `nix build`; a Rust program's crates come
from its `Cargo.lock` under `compiler/tests/measure/benchmarks-cargo/`.
It writes the tables below, and `results.json` holds every run.

Each language ran the game's own program, unedited. Of those that build
and print C's output, it is one that runs on one thread and uses no
explicit SIMD, the fastest at a smaller size. Where a language has only
programs that start threads, the fastest of those ran, with its pool held
to one thread where it reads a setting, and every run was pinned to one
core. The game no longer carries Zig, so Zig is left out. Landin was built
with `--optimize speed` at its default level, static and without a C
library, by a release `refine` of `main` at `994044ea4`. Each figure is
the median of three runs, interleaved, or one run when the first took
over a minute; a run over 900 seconds would have been stopped.

### x86-64

A Hetzner Cloud CCX33 machine: eight dedicated vCPUs of an AMD EPYC
(Milan), 32 GB, Debian 13 on Linux 6.12, running nothing else; every run
on vCPU 3. Its load average was 3.1 at the start, the compiler build
just finished, and 2.2 at the end. The three runs of a program differed
by a median of 1.4 per cent. Every output was byte-identical to C's.
This machine was not the CCX33 of 28 November and timed differently:
most of C's times are longer here, by up to 41 per cent (spectral-norm,
0.991 seconds against 0.703), and fannkuch-redux's and regex-redux's a
little shorter, so compare the multiples of C's time rather than the
seconds across the two runs.

Time in seconds, with the multiple of C's in parentheses:

| | fannkuch-redux 12 | mandelbrot 16000 | fasta 25,000,000 | reverse-complement | binary-trees 21 | n-body 50,000,000 | spectral-norm 5,500 | k-nucleotide | pidigits 10,000 | regex-redux | geometric mean |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Landin | 29.7 (0.94) | 16.8 (1.10) | 1.79 (1.83) | 0.573 (0.87) | 8.30 (0.72) | 3.63 (1.36) | 1.77 (1.79) | 41.8 (8.29) | 3.62 (7.39) | 6.07 (3.03) | 1.87 |
| C | 31.7 | 15.3 | 0.975 | 0.663 | 11.6 | 2.66 | 0.991 | 5.04 | 0.489 | 2.00 |  |
| Ada | 22.8 (0.72) | 15.3 (1.00) | 2.61 (2.68) | 3.79 (5.72) | 10.2 (0.88) | 3.07 (1.15) | 1.58 (1.60) | 6.71 (1.33) | 0.490 (1.00) | 9.41 (4.70) | 1.60 |
| Rust | 21.9 (0.69) | 2.28 (0.15) | 1.85 (1.90) | 0.492 (0.74) | 2.05 (0.18) | 1.90 (0.71) | 1.08 (1.09) | 3.21 (0.64) | 0.498 (1.02) | 0.851 (0.43) | 0.59 |
| Go | 21.9 (0.69) | 8.68 (0.57) | 3.52 (3.61) | 0.519 (0.78) | 15.2 (1.32) | 2.83 (1.06) | 1.63 (1.65) | 24.1 (4.79) | 0.615 (1.26) | 27.3 (13.6) | 1.71 |
| Node.js | 31.7 (1.00) | 16.3 (1.06) | 17.2 (17.6) | 3.37 (5.09) | 10.9 (0.95) | 3.77 (1.42) | 1.72 (1.74) | 62.8 (12.5) | 6.25 (12.8) | 2.90 (1.45) | 2.96 |
| Python 3 | 651 (20.5) | 551 (36.0) | 30.0 (30.8) | 1.12 (1.69) | 62.7 (5.42) | 277 (104) | 217 (219) | 146 (28.9) | 2.82 (5.77) | 9.03 (4.51) | 18.01 |

Reverse-complement and k-nucleotide read fasta 25,000,000's output, and
regex-redux fasta 5,000,000's. The first run of these tables, on the
shared EPYC 7302 of the sections below at a load average of 20 to 25,
gave Landin 2.28 times C's time, and the CCX33 of 28 November, at
`main`'s `0e8f33eca`, 1.99; this machine gives 1.87, n-body falling from
2.00 to 1.36 times C's and spectral-norm from 2.39 to 1.79, pidigits
from 8.71 to 7.39, and k-nucleotide rising from 7.30 to 8.29.

Peak resident memory in megabytes:

| | fannkuch-redux | mandelbrot | fasta | reverse-complement | binary-trees | n-body | spectral-norm | k-nucleotide | pidigits | regex-redux |
|---|---|---|---|---|---|---|---|---|---|---|
| Landin | 1.5 | 1.6 | 1.6 | 244 | 130 | 1.5 | 1.5 | 365 | 1.5 | 151 |
| C | 2.2 | 2.2 | 2.1 | 124 | 258 | 2.2 | 2.4 | 125 | 3.2 | 152 |
| Ada | 2.5 | 1.9 | 1.9 | 132 | 258 | 2.3 | 2.5 | 251 | 2.9 | 157 |
| Rust | 2.4 | 33 | 2.3 | 248 | 130 | 2.2 | 2.5 | 139 | 3.1 | 151 |
| Go | 9.1 | 38 | 5.7 | 248 | 399 | 5.7 | 7.8 | 566 | 8.2 | 323 |
| Node.js | 60 | 68 | 70 | 745 | 1,233 | 62 | 63 | 736 | 187 | 874 |
| Python 3 | 12 | 12 | 13 | 134 | 268 | 12 | 13 | 490 | 12 | 433 |

### x86-64 at `x86-64-v3`, the default since 8 December

Since 8 December a hosted x86-64 build assumes `x86-64-v3` (D5154), so the
x86-64 table was measured again that day, on another CCX33 of the
same kind, with a release `refine` of the tree at `26e8f6218`:
Landin at its new default and, beside it, at `--level=x86-64-v1`, the
default the table above was measured at. The load average was 1.1 at the
start and 1.9 at the end; every output was byte-identical to C's.

| | fannkuch-redux 12 | mandelbrot 16000 | fasta 25,000,000 | reverse-complement | binary-trees 21 | n-body 50,000,000 | spectral-norm 5,500 | k-nucleotide | pidigits 10,000 | regex-redux | geometric mean |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Landin, `x86-64-v3` | 35.9 (0.98) | 16.1 (1.15) | 1.19 (1.23) | 0.477 (0.82) | 6.41 (0.51) | 2.84 (1.09) | 1.47 (1.96) | 14.6 (3.07) | 2.09 (5.64) | 4.34 (1.94) | 1.45 |
| Landin, `x86-64-v1` | 35.9 (0.98) | 16.1 (1.15) | 1.23 (1.27) | 0.486 (0.84) | 6.36 (0.50) | 2.84 (1.09) | 1.45 (1.94) | 14.6 (3.07) | 2.27 (6.12) | 4.26 (1.91) | 1.47 |
| C | 36.5 | 14.0 | 0.971 | 0.578 | 12.7 | 2.60 | 0.747 | 4.76 | 0.371 | 2.23 |  |
| Ada | 29.0 (0.80) | 14.0 (0.99) | 2.87 (2.96) | 4.02 (6.95) | 10.5 (0.83) | 2.96 (1.14) | 1.43 (1.91) | 7.10 (1.49) | 0.371 (1.00) | 9.94 (4.45) | 1.69 |
| Rust | 27.3 (0.75) | 2.34 (0.17) | 2.07 (2.14) | 0.482 (0.83) | 1.75 (0.14) | 1.99 (0.77) | 1.08 (1.45) | 2.94 (0.62) | 0.376 (1.01) | 0.823 (0.37) | 0.62 |
| Go | 27.5 (0.75) | 8.70 (0.62) | 3.54 (3.65) | 0.414 (0.72) | 19.0 (1.50) | 2.68 (1.03) | 1.42 (1.90) | 22.8 (4.78) | 0.476 (1.28) | 24.4 (10.9) | 1.73 |
| Node.js | 37.9 (1.04) | 16.4 (1.16) | 15.8 (16.3) | 3.12 (5.40) | 19.4 (1.53) | 3.02 (1.16) | 1.51 (2.02) | 60.4 (12.7) | 6.54 (17.6) | 3.19 (1.43) | 3.23 |
| Python 3 | 599 (16.4) | 511 (36.4) | 27.2 (28.0) | 0.934 (1.61) | 60.1 (4.74) | 247 (95.1) | 183 (245) | 133 (27.9) | 3.12 (8.41) | 9.27 (4.15) | 17.64 |

The default's programs take 0.99 times the baseline's time, geometric
mean: pidigits 0.92 and fasta 0.97, the rest within 2 per cent either
way. Each default image is about 4 KB larger, the entry's level check and
its text. Against the table above, measured at `994044ea4`, k-nucleotide
went from 8.29 to 3.07 times C's time and binary-trees from 0.72 to 0.51
by the items between, at both levels alike. The run is kept with
[its report](../compiler/tests/measure/benchmarks-runs/2026-12-08-x86-64/report.md),
its Landin labelled `default` and `baseline`.

pidigits and regex-redux were timed again on 2026-12-09, on another CCX33
and on the Cortex-X925 below, after `core/big`'s short quotients and long
one-limb products got faster (D5269-D5271). pidigits went from 1.96 to
1.41 s against C's 0.344 s on x86-64, 5.69 to 4.09 times, and from 2.08 to
1.31 s against 0.349 s on arm64, 5.95 to 3.76; regex-redux took the same
time at both ends. Those runs are kept with their reports, for
[x86-64](../compiler/tests/measure/benchmarks-runs/2026-12-09-x86-64/report.md)
and [arm64](../compiler/tests/measure/benchmarks-runs/2026-12-09-arm64/report.md),
the Landin labelled `base` and `mine`.

pidigits was timed again on 2026-12-10, after `core/big`'s limbs became
as wide as the target's word (D5337-D5342), each tree's own port, which
now adds and takes off a product by one limb in one pass as GMP's program
does. It went from 1.39 to 1.23 s against C's 0.342 s on x86-64, 4.08 to
3.58 times, and from 1.31 to 1.34 s against 0.349 s on arm64, 3.75 to
3.85. The runs alternate the start and the end twice: on x86-64
[base-1](../compiler/tests/measure/benchmarks-runs/2026-12-10-big-x86-64/bench-base-1/report.md), [mine-1](../compiler/tests/measure/benchmarks-runs/2026-12-10-big-x86-64/bench-mine-1/report.md), [base-2](../compiler/tests/measure/benchmarks-runs/2026-12-10-big-x86-64/bench-base-2/report.md) and [mine-2](../compiler/tests/measure/benchmarks-runs/2026-12-10-big-x86-64/bench-mine-2/report.md); on arm64 [base-1](../compiler/tests/measure/benchmarks-runs/2026-12-10-big-arm64/bench-base-1/report.md), [mine-1](../compiler/tests/measure/benchmarks-runs/2026-12-10-big-arm64/bench-mine-1/report.md), [base-2](../compiler/tests/measure/benchmarks-runs/2026-12-10-big-arm64/bench-base-2/report.md) and [mine-2](../compiler/tests/measure/benchmarks-runs/2026-12-10-big-arm64/bench-mine-2/report.md).

All ten were timed again on 2026-12-10, on another CCX33 at both levels
and on the Cortex-X925, after `hosted/heap` began keeping freed pages for
reuse (D5377). None of the programs asks the heap for memory over and
over, and each took its earlier time and memory within 4 per cent;
binary-trees' peak grew by 2 MB of its 130. Each image that uses the heap
is 3 to 6 KB larger, its code for the kept pages. Those runs are kept
with their reports, for
[x86-64](../compiler/tests/measure/benchmarks-runs/2026-12-10-x86-64/report.md)
and [arm64](../compiler/tests/measure/benchmarks-runs/2026-12-10-arm64/report.md),
with reverse-complement timed again alone on arm64
([its report](../compiler/tests/measure/benchmarks-runs/2026-12-10-arm64/reverse-complement/report.md)),
the Landin labelled `base` and `mine`.

### arm64

One Cortex-X925 core of a 20-core NVIDIA arm64 workstation, ten
Cortex-X925 and ten Cortex-A725 cores (a Linux container on Ubuntu,
Linux 6.17), on a host otherwise idle: its load average was 3.2 at the
start, the compiler build just finished, and 1.6 at the end. The three
runs of a program differed by a median of 0.6 per cent, a tenth of them
by more than 23 per cent, all short runs. Go's mandelbrot #1 printed an
image other than C's here, and Node.js's fasta #8 stopped with status 134
on this run, though it ran on 28 November; neither has a figure. C's
regex-redux takes 12.5 seconds on this core against 2.0 on the x86-64
machine, so every regex-redux multiple below is small. On 28 November,
at `0e8f33eca`, Landin's geometric mean here was 1.83; n-body fell from
2.91 to 1.85 times C's and fasta from 2.08 to 1.48.

| | fannkuch-redux 12 | mandelbrot 16000 | fasta 25,000,000 | reverse-complement | binary-trees 21 | n-body 50,000,000 | spectral-norm 5,500 | k-nucleotide | pidigits 10,000 | regex-redux | geometric mean |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Landin | 19.6 (0.84) | 10.4 (1.13) | 1.05 (1.48) | 0.587 (0.66) | 7.57 (1.35) | 2.75 (1.85) | 1.66 (2.67) | 26.4 (8.43) | 2.60 (7.42) | 5.38 (0.43) | 1.67 |
| C | 23.2 | 9.21 | 0.708 | 0.884 | 5.59 | 1.48 | 0.622 | 3.13 | 0.350 | 12.5 |  |
| Ada | 13.9 (0.60) | 9.24 (1.00) | 1.82 (2.57) | 2.75 (3.11) | 6.24 (1.12) | 1.71 (1.15) | 0.633 (1.02) | 5.77 (1.84) | 0.350 (1.00) | 6.68 (0.53) | 1.20 |
| Rust | 14.7 (0.63) | 1.89 (0.20) | 1.25 (1.76) | 0.586 (0.66) | 1.76 (0.32) | 1.10 (0.74) | 0.736 (1.18) | 2.45 (0.78) | 0.351 (1.01) | 0.681 (0.05) | 0.53 |
| Go | 12.8 (0.55) | failed | 2.44 (3.45) | 0.486 (0.55) | 16.1 (2.88) | 1.44 (0.97) | 0.665 (1.07) | 18.3 (5.84) | 0.397 (1.13) | 17.5 (1.40) | 1.45 |
| Node.js | 24.5 (1.06) | 15.1 (1.63) | failed | 2.18 (2.47) | 8.83 (1.58) | 2.17 (1.46) | 1.16 (1.86) | 52.1 (16.7) | 5.10 (14.6) | 2.15 (0.17) | 2.09 |
| Python 3 | 368 (15.8) | 320 (34.8) | 18.3 (25.9) | 1.78 (2.01) | 40.1 (7.16) | 146 (98.6) | 122 (196) | 98.5 (31.5) | 2.30 (6.57) | 5.62 (0.45) | 14.34 |

The game's program each language ran, by its number:

| | fannkuch-redux | mandelbrot | fasta | reverse-complement | binary-trees | n-body | spectral-norm | k-nucleotide | pidigits | regex-redux |
|---|---|---|---|---|---|---|---|---|---|---|
| C | #3 | #8 | #3 | #4 | #1 | #3 | #3 | #1 | #1, GMP | #5, PCRE2 |
| Ada | #3 | #2 | #2 | #1 | #1 | #1 | #1 | #2 | #2, GMP | #5 |
| Rust | #5 | #4 | #3 | #3 | #2 | #2 | #5 | #3 | #2, GMP | #1 |
| Go | #3 | #1 | #1 | #1 | #6 | #3 | #4 | #8 | #3 | #1 |
| Node.js | #8 | #2 | #8 | #2 | #7 | #6 | #7 | #8 | #2 | #4 |
| Python 3 | #6 | #3 | #2 | #3 | #2 | #1 | #6 | #1 | #4 | #1 |

What separates them:

- Threads held to one: Ada's fannkuch-redux and k-nucleotide run tasks;
  Rust's fannkuch-redux, mandelbrot, reverse-complement, binary-trees,
  spectral-norm and regex-redux use rayon with one thread, and its
  k-nucleotide starts threads of its own; C's k-nucleotide and
  regex-redux are written for OpenMP and were compiled without it, and Go's
  regex-redux and Python's regex-redux start workers on the one core.
- C's fasta is #3, which counts its lookup in integers, where the tables
  further down used #2; reverse-complement is #4 where they used #5, the
  two equal at the survey size. These two, and a quieter, newer machine,
  are why C's times here are not those of the tables further down.
- Rust's mandelbrot computes eight pixels together, which
  `target-cpu=native` makes vector code, and its binary-trees takes nodes
  from an arena, as Landin's zone does, where C's calls `malloc` for each.
- C's, Ada's and Rust's pidigits are GMP's arithmetic; Landin's is its own
  `core/big`, Go's `math/big`, Node.js's BigInt and Python's integers.

Landin's largest multiples on both machines are k-nucleotide, whose time
is the map's, and pidigits, whose time is `core/big`'s division;
`ROADMAP.md` owns both.

Image sizes, `.text` and compile times are in each run's `results.json`,
kept with [the x86-64 report](../compiler/tests/measure/benchmarks-runs/2026-12-05-x86-64/report.md)
and [the arm64 report](../compiler/tests/measure/benchmarks-runs/2026-12-05-arm64/report.md)
under `compiler/tests/measure/benchmarks-runs/`, beside the runs of 28
November ([x86-64](../compiler/tests/measure/benchmarks-runs/2026-11-28-x86-64/report.md),
[arm64](../compiler/tests/measure/benchmarks-runs/2026-11-28-arm64/report.md));
a Go or Rust image holds its runtime, about 0.4 to 2 megabytes, and C's
leaves out its C library, which it loads at run time. Every compile time
there was taken inside the pinned environment, whose `ld` is Nix's
wrapper: it spends 0.15 to 0.2 seconds of each static link scanning for
run paths a static image does not need.

## How they were measured

One host: an AMD EPYC 7302 (Zen 2) under NixOS on Linux 6.18. Every program
was pinned to one core with `taskset` and run alone at the Benchmarks Game's
performance size. Wall time is the median of three runs when the first took
under a minute, and one run otherwise, with a fifteen-minute cap. Peak
resident memory is GNU time's. Other work ran on other cores throughout,
including compiler builds during the fasta, reverse-complement and
binary-trees runs. Repeated runs agreed within 0.3 per cent, but a
difference of a few per cent between programs is still noise.

Each language ran the Benchmarks Game's own single-threaded program that uses
no explicit SIMD, where one exists. Otherwise it ran the closest program
made sequential by the smallest change, or a port using only the standard
library. Zig, which the Benchmarks Game no longer carries, ran ports of the
Landin programs. Every output was byte-identical to C's, and every output
at the correctness size to the Benchmarks Game's own file.

| language | version and flags | checks |
|---|---|---|
| Landin | `refine` built from `main` at `2c5e6b70`, `--optimize speed`, the x86-64-v1 baseline, static, no C library | on |
| C | gcc 15.2.0, `-O3 -march=native -fomit-frame-pointer` | none |
| Ada | GNAT 16.1.0, `-O3 -gnatNp -march=native` | off |
| Rust | rustc 1.95.0, `-C opt-level=3 -C target-cpu=native -C codegen-units=1` | on |
| Zig | 0.16.0, `ReleaseFast -mcpu=native` | off |
| Go | 1.26.7, `GOAMD64=v3` | on |
| Node.js | 24.19.0 | on |
| Python 3 | CPython 3.13.15, no extension modules | on |

The nix compiler wrappers drop `-march=native` silently unless
`NIX_ENFORCE_NO_NATIVE=0` is exported where the compiler runs, inside the
development shell for GNAT; the C and Ada figures are with it set.

`--build-mode release` changes no generated code, and `--level x86-64-v3`
measured within two per cent of the baseline on fannkuch-redux and
mandelbrot, so Landin ran with the defaults.

## Time

Seconds, and in brackets the multiple of C's time, C built with gcc 15.2.0
as the table above says.

| | fannkuch-redux 12 | mandelbrot 16000 | fasta 25,000,000 | reverse-complement, fasta's 25,000,000 | binary-trees 21 |
|---|---|---|---|---|---|
| Landin | 106.1 (2.7) | 92.3 (5.0) | 14.2 (4.7) | 6.15 (7.9) | 236.4 (15.9) |
| C | 39.7 | 18.6 | 3.05 | 0.78 | 14.9 |
| Ada | 25.3 (0.64) | 18.5 (0.99) | 2.89 (0.95) | 3.73 (4.8) | 13.2 (0.89) |
| Rust | 36.6 (0.92) | 4.49 (0.24) | 2.11 (0.69) | 0.79 (1.0) | 16.3 (1.1) |
| Zig | 39.8 (1.0) | 19.4 (1.04) | 4.03 (1.3) | 0.74 (0.95) | 13.4 (0.90) |
| Go | 38.6 (0.97) | 18.6 (1.0) | 3.77 (1.2) | 0.80 (1.0) | 31.1 (2.1) |
| Node.js | 42.9 (1.1) | 19.3 (1.04) | 17.3 (5.7) | 4.09 (5.2) | 14.2 (0.95) |
| Python 3 | over 900 | 875.8 (47) | 41.6 (13.6) | 3.23 (4.1) | 99.1 (6.7) |

Landin's geometric mean over the five is six times C's time.

### After the first fixes

The cheapest of the causes below were fixed next. At `speed` small copies
and clears became moves; traps moved after each routine's body; a float
register is copied with `movapd`; the slice element's self-comparison was
dropped; a result may take its dying operand's register; routine-wide
registers are chosen by loop depth; jumps are threaded past empty blocks;
and `hosted/heap` and `core/region` were reworked. The same five sources, rebuilt and run the same way
on the same core with no build running beside them, C's still with gcc
15.2.0, produced the same output:

| | fannkuch-redux 12 | mandelbrot 16000 | fasta 25,000,000 | reverse-complement, fasta's 25,000,000 | binary-trees 21 |
|---|---|---|---|---|---|
| Landin, before | 106.1 (2.7) | 92.3 (5.0) | 14.2 (4.7) | 6.15 (7.9) | 236.4 (15.9) |
| Landin, after | 84.8 (2.1) | 72.2 (3.9) | 9.72 (3.2) | 4.82 (6.2) | 79.5 (5.3) |
| Landin, after the second fixes | 47.4 (1.19) | 21.1 (1.13) | 6.04 (2.0) | 1.53 (2.0) | 56.9 (3.8) |

The geometric mean fell from six times C's time to 3.9, and binary-trees'
peak from 656 megabytes to 394.

The second fixes went after the larger causes: float and pointer slots
forwarded, a forwarded value kept across writes that cannot reach its slot,
identical operations and checks within a block computed once, results
computed in their own register with immediate operands, float registers in
routines that call, every slot given a register over its live interval,
indexed accesses as scaled operands, `and` and `or` conditions as jumps,
float comparisons fused with their branches, division by a constant as a
multiplication, and `core/mem` moving words. Run the same way, with the same
output, the geometric mean is 1.8 times C's time: fannkuch-redux and
mandelbrot within a quarter of C's, Go's and Zig's, and reverse-complement
faster than Ada's, Node.js's and Python's.

### Closing the remaining gap

The next fixes came from measuring native arm64 and ordinary programs as
well as these five. The arm64 backend gained what x86-64 had: floating-point
values in registers, results in their own register with immediate operands,
fused comparisons, division by a constant as a multiplication and small
copies as moves. Both backends give small routines registers, caller-saved
where no call crosses a value. Immutable module values fold; a check a
dominating comparison or a type's range proves is removed; a callee reads an
aggregate argument where its caller keeps it when nothing can change it; an
allocator resizes a block in place or with `mremap`. Then small direct calls
are copied into their callers at `speed`, slices and small structs are split
into scalars, a branch whose arms only compute becomes a choice, and every
x86-64 routine starts on a 64-byte boundary. fasta's port now counts in its
lookup, as the Benchmarks Game's C program does, rather than leaving at the
first match.

Copying an unchanged executable moved its time by up to half, with where its
code landed in physical memory, so these times are the median of three
fresh copies of each executable, C's re-measured the same way in the same
session, still with gcc 15.2.0:

| | fannkuch-redux 12 | mandelbrot 16000 | fasta 25,000,000 | reverse-complement, fasta's 25,000,000 | binary-trees 21 |
|---|---|---|---|---|---|
| Landin, before | 47.6 (1.20) | 21.2 (1.14) | 6.09 (1.99) | 1.63 (2.10) | 57.6 (3.87) |
| Landin, after | 41.7 (1.05) | 20.0 (1.07) | 3.78 (1.23) | 0.99 (1.30) | 32.8 (2.22) |
| C | 39.7 | 18.6 | 3.08 | 0.76 | 14.8 |

The geometric mean fell from 1.86 times C's time to 1.32, with every output
the C program's.

On an Apple M1 Pro, at sizes of a few seconds (fannkuch-redux 11, mandelbrot
4000, fasta 2,500,000, binary-trees 16, reverse-complement on that fasta's
output), as multiples of C built with the system's own compiler:

| | fannkuch-redux | mandelbrot | fasta | reverse-complement | binary-trees |
|---|---|---|---|---|---|
| Darwin, before | 2.35 | 8.66 | 10.8 | 6.87 | 4.89 |
| Darwin, after | 1.07 | 1.50 | 2.51 | 2.01 | 1.60 |
| Linux arm64, before | 2.60 | 8.99 | 4.39 | 7.53 | 9.18 |
| Linux arm64, after | 1.18 | 1.55 | 0.99 | 2.26 | 2.98 |

Landin's own times are nearly the same on both systems; the multiples differ
because C's do, fasta's C being two and a half times faster on Darwin and
binary-trees' twice as fast on Linux.

Ordinary programs, each timed against a C one, also guided these changes:
containers, text formatting, a lexer, word count and calls through `any`.
Their C sources and the commands that ran them were not kept, so this page
gives no figures for them. The comparisons above are the five Benchmarks Game
programs, whose sources and method the page describes.

### At 0.2.10 and after

The measurements were taken again on 20 November 2026 with
`scripts/benchmarks.py`, which reproduces the comparison inside the pinned
environment:

```sh
python3 scripts/benchmarks.py --compiler 0.2.10=PATH --compiler candidate=PATH --language C --core N --output DIR
```

The C programs were the Benchmarks Game's fannkuch-redux #3, mandelbrot
#8, fasta #2, reverse-complement #5 and binary-trees #1, pinned by their
SHA-256 in `compiler/tests/measure/benchmarks.json` until all ten were
measured.

The host was an AMD EPYC 7302 (Zen 2) under NixOS, Linux 6.18. Every run was
pinned to core 15 and took a fresh copy of its image; each figure is the
median of three runs, interleaved. The host was shared with other work: its
load average was 10.6 before the session and 3.4 after. Landin was built
with `--optimize speed` at the default x86-64-v1 level, static and without a
C library. C was built with gcc 16.1.0, where the tables before this section
used gcc 15.2.0, with `-pipe -Wall -O3 -fomit-frame-pointer -march=native`, and
linked dynamically against glibc. Every output was byte-identical to C's.

Time in seconds, with the multiple of C's in parentheses:

| | fannkuch-redux 12 | mandelbrot 16000 | fasta 25,000,000 | reverse-complement | binary-trees 21 | geometric mean |
|---|---|---|---|---|---|---|
| 0.2.10 | 41.8 (1.06) | 20.1 (1.07) | 3.74 (1.23) | 0.953 (1.26) | 42.9 (2.84) | 1.38 |
| main at 93e34ad1a | 42.2 (1.07) | 20.0 (1.06) | 3.57 (1.18) | 0.946 (1.25) | 36.1 (2.39) | 1.32 |
| C | 39.4 | 18.8 | 3.03 | 0.756 | 15.1 | |

Reverse-complement read fasta 25,000,000's output. Binary-trees is the
change between the first two rows: main runs it about 16% faster, after the
heap's lock and alignment changes. The other four agree with 0.2.10 within
a few per cent, which is the noise of this shared host.

Allocated bytes of each image, with `.text` in parentheses:

| | fannkuch-redux | mandelbrot | fasta | reverse-complement | binary-trees |
|---|---|---|---|---|---|
| 0.2.10 | 43,463 (29,286) | 58,865 (41,062) | 38,456 (26,150) | 63,881 (44,716) | 58,177 (40,422) |
| main at 93e34ad1a | 43,015 (28,838) | 58,829 (41,126) | 38,456 (26,150) | 65,573 (46,508) | 58,077 (40,422) |
| C | 4,744 (1,718) | 3,066 (745) | 5,690 (2,295) | 4,249 (1,212) | 4,789 (1,969) |

C's figures leave out its C library, which it loads at run time; Landin's
include everything the program runs.

A compile took 0.51 to 0.60 seconds per program with 0.2.10, 0.52 to 0.59
with main and 0.28 to 0.34 with gcc, each the median of five compiles after
a warm-up on the shared host. These are not comparable with the compile-time
table above, which used a different setup.

Binary-trees took 2.39 times C's time, where the "after" table above,
measured at `9b951b821` in October, had 2.22. 0.2.9, measured on the same
day, gave 2.73 and 0.2.10 2.84, so what widened the gap came before 0.2.9;
its cause has not been found.

#### binary-trees on a zone

The cause was its allocator, not its code. A `core/region` asked the heap
for every node, recorded it and freed each one back. The port now takes
its nodes from a `core/zone`, which takes blocks from the heap and hands
out their bytes in order, and resets the zone after each tree. Measured
on 25 November 2026 the same way, C with gcc 16.1.0, with `--only
binary-trees`, on core 15 of the same host, its load average 1.8 to 3.3:

| | binary-trees 21 | peak resident memory |
|---|---|---|
| main at 90b2c8f02, a region | 32.4 (2.18) | 385 MB |
| the zone | 12.8 (0.85) | 128 MB |
| C | 14.9 and 15.1 | 258 MB |

At depth 15 under QEMU the port's own code executes 54.8% fewer
instructions on x86-64 at `speed` and 56.7% fewer on arm64. Its image is
362 bytes larger. The other four programs' images are unchanged.

#### Targets this host cannot time

The figures below were not measured in that session. They come from the
compiler's committed measurement records, instruction counts under QEMU and
cycles read on the boards, and from the figures the register allocation work
recorded against its own starting point. The geometric means compare each
record's first entry, of 17 and 18 November, with main; board figures are at
speed-auto, over the six firmware workloads (five on the ESP32-C3), with the
range per workload in parentheses.

| | `.text` | instructions under QEMU | board cycles |
|---|---|---|---|
| arm64 at `size` | about a third smaller (497,380 to 327,272 bytes at Linux armv8-a) | mandelbrot 0.30, fannkuch-redux 0.37, fasta 0.38, binary-trees 0.66 | |
| RV64 at `speed` | 19.9% smaller from near jumps, then 19.4% from register allocation | mandelbrot 0.55, fasta 0.67, fannkuch-redux 0.72, binary-trees 0.82; geometric mean 0.62 over the seven hosted workloads | |
| RV32 firmware | 17.5% smaller at `size`, 18.4% at `speed` | | ESP32-C3 0.72, ESP32-C5 0.72, Pico 2's Hazard3 0.82 |
| Cortex-M firmware | 0.71 at armv6-m, 0.57 at the Thumb-2 levels | 0.28 to 0.88 at speed-auto | RP2040 0.43 (0.27 to 0.96), RP2350's Cortex-M33 0.42 (0.29 to 0.89), STM32H753 0.37 (0.23 to 0.83) |
| Xtensa | unchanged | unchanged | unchanged |

Up to the last optimization work no board configuration got slower. With
it the STM32H753's binary-search runs 9.7% slower at `size` (3.4% at
`speed`, and merge-sort 2.2% at `speed`), where the RP2040 and RP2350 run
every configuration faster; this is filed to be fixed. Xtensa's selection
is later work.

## Peak resident memory

Megabytes, before the fixes.

| | fannkuch-redux | mandelbrot | fasta | reverse-complement | binary-trees |
|---|---|---|---|---|---|
| Landin | 1.1 | 1.4 | 1.1 | 262 | 656 |
| C | 1.1 | 1.1 | 1.1 | 249 | 264 |
| Ada | 1.3 | 1.1 | 1.1 | 132 | 263 |
| Rust | 1.4 | 33 | 1.3 | 249 | 264 |
| Zig | 1.1 | 1.1 | 1.1 | 249 | 132 |
| Go | 1.9 | 1.9 | 1.9 | 162 | 288 |
| Node.js | 44 | 52 | 1,230 | 554 | 1,241 |
| Python 3 | — | 9.8 | 10 | 455 | 273 |

## What the programs were

| | fannkuch-redux | mandelbrot | fasta | reverse-complement | binary-trees |
|---|---|---|---|---|---|
| C | #3 | #8 | #2 | #5 | #1 |
| Ada | #3, its chunks run in sequence | #2 | #2 | #1 | #1 |
| Rust | #2, made sequential | #1, made sequential | #3 | #2 | a port of #1 without its crate |
| Zig | the Landin port | the Landin port | the Landin port | the Landin port | the Landin port |
| Go | #8 | #8 | #1 | #2 | #1 |
| Node.js | #8 | #2 | #8 | #2 | #7 |
| Python 3 | #6 | #3 | #2 | #2 | #2 |

The programs differ in ways that matter to their times:

- Rust's mandelbrot iterates eight pixels together, which `target-cpu=native`
  turns into AVX2. It does more iterations than the others and is still four
  times faster.
- Rust's fasta compares integer thresholds against the raw seed and does no
  floating-point arithmetic. Python's uses `bisect` and writes the ALU
  sequence as one block.
- The Landin fasta timed here stopped its probability search at the first
  cumulative probability above the random number, a branch the processor
  mispredicts about once a symbol. The port now counts the probabilities
  the number reaches, as C's program does, which the compiler selects
  without a branch.
- C's fannkuch-redux uses a different permutation generator and skips the
  last flip.
- In binary-trees, C, Ada and Rust allocate and free each node through
  `malloc`; Zig bump-allocates in one arena per tree; Go, Node.js and Python
  use their collectors; Landin took one `core/region` per tree over
  `hosted/heap` until 25 November 2026, and since then takes its trees
  from a `core/zone` over the heap, reset after each tree.

## Where Landin's time went

The checks are not where the time goes. Hand-edited assembly of
fannkuch-redux that keeps every bounds and overflow check runs at gcc
`-O2`'s speed, and with the traps moved out of the hot path all its checks
together cost about three per cent. Hand-edited assembly and library
copies, each with output unchanged, measured these causes:

| cause | measured on | gain |
|---|---|---|
| A small fixed copy or clear through `rep movsb` or `rep stosb`, including every 16-byte slice passed by value | fasta, binary-trees, fannkuch-redux | 24, 13 and 5 per cent |
| Every check's trap inline, so that a passing check is a taken branch | fannkuch-redux | 13.5 per cent |
| A register-to-register `movsd`, which waits on its destination | mandelbrot | 21 per cent |
| `hosted/heap` reading and writing its headers a byte at a time, and placing them unaligned | binary-trees | 35 per cent, and a node's slot from 64 bytes to 32 |
| `core/region`'s ledger copied on every doubling and mapped and unmapped above 4 KiB | binary-trees | a further 21 per cent, and 29,000 fewer system calls at depth 16 |
| Floating-point temporaries forwarded through the stack rather than kept in registers | mandelbrot | 35 per cent |
| Each operation computed in `%rax` or `%xmm0` and copied out | mandelbrot, fannkuch-redux | 41 and about 25 per cent |
| `core/mem`'s `copy` and `find` working a byte at a time | reverse-complement | 58 per cent |
| No inlining | all five | about 10 per cent each |

With all of them applied by hand, mandelbrot at 4000 ran in 1.20 seconds
against C's 1.15, fannkuch-redux at 11 in 2.77 against 2.70 for a C program
using Landin's algorithm, reverse-complement in 80 milliseconds against 46,
and binary-trees at depth 18 in 6.9 seconds against 1.29.

## Compile time

The same programs, and a hello-world in each language, compiled on the same
host with cores 0 to 7 available to every compiler. Each figure is the median
wall time in seconds of five compiles, after one more that warms the caches,
each in a fresh directory and in the compiler's own nix environment, so no
shell start-up is timed. A compile includes assembling and linking. Landin's
is the release `refine`. C, Ada and Rust use their precompiled standard
libraries. Go keeps its standard library in its build cache and Zig its
runtime in its own, and a comment that changes on every compile makes each
rebuild and relink the program itself; Zig compiles the parts of its standard
library a program uses together with it, so ReleaseFast optimizes them again
every time. The programs are the ones timed above, so a row compares one
benchmark rather than one text: Ada's fannkuch-redux is 258 lines and
Landin's 110. Every Landin program also checks its library from source,
about 11,500 lines over 31 files for any program that imports `core/io`.
Node.js and Python compile nothing ahead of time and are left out.

Optimized, as the benchmark builds are: Landin at `--optimize speed`, C at
`-O3 -march=native`, Ada at `-O3 -gnatNp`, Rust at `opt-level=3` with one
codegen unit, Zig ReleaseFast and Go's default:

| program | Landin before | Landin after | C | Ada | Rust | Zig | Go |
|---|---|---|---|---|---|---|---|
| hello-world | 1.16 | 0.29 | 0.09 | 0.42 | 0.23 | 14.41 | 0.24 |
| fannkuch-redux | 1.19 | 0.31 | 0.15 | 0.64 | 0.99 | 14.50 | 0.24 |
| mandelbrot | 1.25 | 0.35 | 0.12 | 0.39 | 0.60 | 14.47 | 0.24 |
| fasta | 1.23 | 0.31 | 0.18 | 0.79 | 0.50 | 14.46 | 0.26 |
| reverse-complement | 1.23 | 0.32 | 0.15 | 0.49 | 0.46 | 14.45 | 0.22 |
| binary-trees | 1.24 | 0.34 | 0.17 | 0.55 | 0.34 | 15.27 | 0.30 |

Unoptimized: Landin at `--optimize none`, C and Ada at `-O0` (C with
`-fgnu89-inline`, which fannkuch-redux's non-static `inline` needs to link
there), Rust's default, Zig Debug and Go with `-gcflags=-N -l`:

| program | Landin before | Landin after | C | Ada | Rust | Zig | Go |
|---|---|---|---|---|---|---|---|
| hello-world | 0.99 | 0.28 | 0.09 | 0.42 | 0.22 | 0.79 | 0.23 |
| fannkuch-redux | 0.99 | 0.32 | 0.09 | 0.53 | 0.31 | 0.79 | 0.23 |
| mandelbrot | 1.03 | 0.35 | 0.09 | 0.36 | 0.33 | 0.81 | 0.25 |
| fasta | 1.04 | 0.31 | 0.10 | 0.63 | 0.33 | 0.79 | 0.25 |
| reverse-complement | 1.05 | 0.34 | 0.10 | 0.44 | 0.31 | 0.79 | 0.22 |
| binary-trees | 1.06 | 0.35 | 0.12 | 0.46 | 0.28 | 0.91 | 0.28 |

Peak resident memory of the optimized compiles, in mebibytes, the largest
process the compiler waited for:

| program | Landin before | Landin after | C | Ada | Rust | Zig | Go |
|---|---|---|---|---|---|---|---|
| hello-world | 68 | 37 | 26 | 34 | 84 | 229 | 54 |
| fannkuch-redux | 69 | 42 | 34 | 44 | 99 | 230 | 56 |
| mandelbrot | 79 | 44 | 32 | 35 | 100 | 229 | 57 |
| fasta | 79 | 42 | 35 | 41 | 99 | 229 | 56 |
| reverse-complement | 79 | 42 | 33 | 38 | 98 | 229 | 51 |
| binary-trees | 80 | 44 | 36 | 37 | 94 | 227 | 57 |

Landin compiles on one core, as C and Ada do here; Go and Zig Debug use
more, so their processor time exceeds their wall time by up to 80 per cent.

### Where the compiler's time went

Before, hello-world cost Landin almost what fannkuch-redux did, because nearly
all of it went to the library. Three causes, each measured alone against the
compiler before them:

| cause | change | hello-world at speed |
|---|---|---|
| Every routine of every imported module lowered, emitted and assembled: hello-world emitted 546 routines and 69,192 lines of assembly, of which the linker kept 34 | only the routines a program can reach are lowered, 64 for hello-world in 8,278 lines | 1.18 to 0.64 seconds |
| A fifth of the compile in GNAT's runtime: each indexed read of a container built a controlled reference, finalized under abort deferral, accessors returned whole records that the controlled scope kept GCC from eliding, and the checker elaborated about ten container instances for every routine it checked | reads through `Element`, the instances at library level | 1.24 to 0.63 seconds, with byte-identical assembly |
| The IR verifier's atom-set and encoding duplicate checks quadratic per set, its pointer-provenance trace clearing every block for every slot, and x86-64 emission allocating every routine once to test its frame and again to emit it | linear checks, a trace that clears what it marked, a frame bound that allocates only when the bound fails | lowering a third and emission at speed 30 per cent faster, with byte-identical assembly |

Together they take hello-world's compile at speed from 1.16 to 0.29
seconds, and each of the five ports' from between 1.19 and 1.25 seconds to
between 0.31 and 0.35, with each port's output unchanged.
