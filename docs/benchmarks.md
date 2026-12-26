# The Benchmarks Game, measured

All ten programs of The Computer Language Benchmarks Game are Landin
fixtures, and this page records what they cost against the game's own
programs in other languages on two machines: a rented Hetzner Cloud
CCX33 for x86-64 and a Cortex-X925 arm64 workstation for arm64. It is
derived from measurements and decides nothing: the fixtures in
`examples.md` are the programs.

The first section measures all ten programs on both machines, followed by
earlier measurements on those same two machines, compile times and peak
compile memory on both machines, deterministic figures for targets
neither host times, and a note on earlier single-host baselines that were
not re-measured here.

## All ten programs

`scripts/benchmarks.py` built and ran every program below on 26 December
2026 (`2026-12-26`), at `main` `6882075bf`, inside the pinned
environment:

```sh
nix develop
python3 scripts/benchmarks.py --compiler main=PATH --core N --output DIR
```

It fetches the game's source archive and takes from it each program
`compiler/tests/measure/benchmarks.json` names, refusing one whose SHA-256
differs. C and Ada build with the pinned environment's GCC and GNAT
16.1.0; Rust (`rustc` 1.97.1), Go (1.26.5), Node.js (v24.19.0), Python 3
(3.14.7), the libraries GMP 6.3.0 and PCRE2, and GNU `time` where the
system has none are nixpkgs' at `flake.lock`'s revision, which the script
builds with `nix build`; a Rust program's crates come from its
`Cargo.lock` under `compiler/tests/measure/benchmarks-cargo/`. It writes
the tables below, and `results.json` holds every run.

Each language ran the game's own program, unedited. Of those that build
and print C's output, it is one that runs on one thread and uses no
explicit SIMD, the fastest at a smaller size. Where a language has only
programs that start threads, the fastest of those ran, with its pool held
to one thread where it reads a setting, and every run was pinned to one
core. The game no longer carries Zig, and Zig is no longer in the pinned
environment, so Zig is left out. Landin was built with `--optimize speed`
at its default target level (`x86-64-v3` on x86-64, D5154), static and
without a C library, by a release `refine` of `main` at `6882075bf` (each
measurement host built from a tarball of that tree in a fresh temporary git
repository, so the archived `2026-12-26` reports show those temporary
commits `bc7c36e0` on x86-64 and `79b2d36c` on arm64). Each
figure is the median of three runs, interleaved, or one run when the
first took over a minute; a run over 900 seconds would have been stopped.
A language's geometric mean is taken over the programs it ran.

### x86-64

A Hetzner Cloud CCX33 machine: eight dedicated vCPUs of an AMD EPYC
(Milan), 32 GB, Debian 13 on Linux 6.12, running nothing else; every run
on vCPU 3. Measured on `2026-12-26` at `main` `6882075bf` (default
`x86-64-v3` level, [report](../compiler/tests/measure/benchmarks-runs/2026-12-26-x86-64/report.md)). Its load average was 1.11 at the start and 1.89 at
the end. Node.js's fasta stopped with exit status 134 and has no figure;
every other output was byte-identical to C's.

Time in seconds, with the multiple of C's in parentheses (`2026-12-26`,
`6882075bf`, rented Hetzner Cloud CCX33):

| | fannkuch-redux 12 | mandelbrot 16000 | fasta 25,000,000 | reverse-complement | binary-trees 21 | n-body 50,000,000 | spectral-norm 5,500 | k-nucleotide | pidigits 10,000 | regex-redux | geometric mean |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Landin | 37.0 (1.01) | 16.1 (1.14) | 1.14 (1.27) | 0.452 (0.84) | 6.43 (0.50) | 2.89 (1.09) | 1.07 (1.38) | 12.2 (2.54) | 0.890 (2.35) | 4.05 (1.77) | 1.26 |
| C | 36.7 | 14.1 | 0.894 | 0.538 | 13.0 | 2.65 | 0.773 | 4.83 | 0.379 | 2.28 |  |
| Ada | 29.7 (0.81) | 14.2 (1.01) | 2.84 (3.18) | 3.82 (7.09) | 10.6 (0.82) | 3.00 (1.13) | 1.48 (1.92) | 6.94 (1.44) | 0.380 (1.00) | 9.93 (4.35) | 1.70 |
| Rust | 27.6 (0.75) | 2.37 (0.17) | 2.00 (2.24) | 0.456 (0.85) | 1.81 (0.14) | 2.02 (0.76) | 1.12 (1.44) | 3.02 (0.63) | 0.383 (1.01) | 0.833 (0.37) | 0.62 |
| Go | 27.5 (0.75) | 8.91 (0.63) | 3.42 (3.83) | 0.386 (0.72) | 17.7 (1.36) | 2.74 (1.03) | 1.49 (1.93) | 23.1 (4.78) | 0.491 (1.30) | 24.9 (10.9) | 1.73 |
| Node.js | 38.1 (1.04) | 16.5 (1.17) | failed | 3.28 (6.09) | 18.3 (1.41) | 3.19 (1.20) | 1.53 (1.98) | 60.8 (12.6) | 6.65 (17.5) | 3.22 (1.41) | 2.71 |
| Python 3 | 606 (16.5) | 515 (36.6) | 27.1 (30.3) | 0.910 (1.69) | 60.6 (4.67) | 246 (92.7) | 189 (245) | 135 (28.1) | 3.20 (8.45) | 9.43 (4.13) | 17.81 |

Reverse-complement and k-nucleotide read fasta 25,000,000's output, and
regex-redux fasta 5,000,000's. On rented CCX33 instances, Landin's
geometric mean fell from 1.99 times C's time on 28 November (`0e8f33eca`),
to 1.87 on 5 December (`994044ea4`), to 1.45 on 8 December (`26e8f6218`),
to 1.34 on 12 December (`18f2ee254`), to 1.23 on 19 December
(`97f8cef03`), and was 1.26 here (`6882075bf`). Against 19 December every
Landin time is within 5 per cent; most of the change in the mean is C's
binary-trees, which took 13.0 seconds here against 17.0, moving Landin's
multiple from 0.37 to 0.50. Separate CCX33 instances do not clock
identically, so compare multiples of C's time rather than raw seconds
across dates.

Peak resident memory in mebibytes (`2026-12-26`, `6882075bf`, rented
Hetzner Cloud CCX33):

| | fannkuch-redux | mandelbrot | fasta | reverse-complement | binary-trees | n-body | spectral-norm | k-nucleotide | pidigits | regex-redux |
|---|---|---|---|---|---|---|---|---|---|---|
| Landin | 1.5 | 1.5 | 1.6 | 245 | 132 | 1.5 | 1.5 | 365 | 1.5 | 152 |
| C | 2.2 | 2.2 | 2.2 | 124 | 258 | 2.2 | 2.4 | 125 | 3.1 | 152 |
| Ada | 2.5 | 1.8 | 1.9 | 132 | 258 | 2.4 | 2.5 | 251 | 3.0 | 154 |
| Rust | 2.4 | 33 | 2.3 | 248 | 130 | 2.3 | 2.5 | 135 | 3.1 | 151 |
| Go | 9.3 | 35 | 3.7 | 248 | 399 | 3.7 | 7.8 | 566 | 8.2 | 322 |
| Node.js | 60 | 68 | — | 412 | 1,177 | 63 | 63 | 736 | 188 | 874 |
| Python 3 | 12 | 12 | 12 | 134 | 268 | 13 | 13 | 490 | 12 | 433 |
load [1.1083984375, 1.0390625, 1.09716796875] [1.88720703125, 1.8134765625, 1.7568359375] alloc main 23744 420581

### arm64

One Cortex-X925 core of a 20-core NVIDIA arm64 workstation, ten
Cortex-X925 and ten Cortex-A725 cores (a Linux container on Ubuntu,
Linux 6.17), running on core 9 on a host otherwise idle. Measured on
`2026-12-26` at `main` `6882075bf` ([report](../compiler/tests/measure/benchmarks-runs/2026-12-26-arm64/report.md)). Its load average was 1.60 at the
start and 1.79 at the end. Go's mandelbrot #1 printed an image other than
C's and Node.js's fasta stopped with exit status 134, and neither has a
figure; every other output was byte-identical to C's. C's regex-redux
takes 11.2 seconds on this core against 2.28 on the x86-64 machine, so
every regex-redux multiple below is small. On this workstation, Landin's
geometric mean fell from 1.83 on 28 November (`0e8f33eca`), to 1.67 on 5
December (`994044ea4`), to 1.30 on 12 December (`18f2ee254`), to 1.15 on
19 December (`97f8cef03`), and was 1.21 here (`6882075bf`). Nearly all of
that change is reverse-complement, a program of under a second that mostly
reads and writes: Landin's took 0.701 seconds against 0.523 on 19
December, while C's took 0.742 against 0.959. Landin's regex-redux fell
from 3.38 to 2.90 seconds, and every other Landin time is within 4 per
cent of 19 December's.

Time in seconds, with the multiple of C's in parentheses (`2026-12-26`,
`6882075bf`, Cortex-X925 arm64 workstation):

| | fannkuch-redux 12 | mandelbrot 16000 | fasta 25,000,000 | reverse-complement | binary-trees 21 | n-body 50,000,000 | spectral-norm 5,500 | k-nucleotide | pidigits 10,000 | regex-redux | geometric mean |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Landin | 18.9 (0.82) | 10.4 (1.13) | 1.28 (1.74) | 0.701 (0.94) | 6.89 (1.23) | 1.95 (1.32) | 0.762 (1.23) | 9.76 (3.12) | 0.971 (2.79) | 2.90 (0.26) | 1.21 |
| C | 23.2 | 9.21 | 0.732 | 0.742 | 5.60 | 1.48 | 0.622 | 3.12 | 0.349 | 11.2 |  |
| Ada | 13.9 (0.60) | 9.25 (1.00) | 1.84 (2.52) | 2.84 (3.83) | 6.24 (1.12) | 1.71 (1.15) | 0.633 (1.02) | 5.76 (1.84) | 0.349 (1.00) | 6.67 (0.60) | 1.24 |
| Rust | 14.6 (0.63) | 1.97 (0.21) | 1.72 (2.35) | 0.719 (0.97) | 1.77 (0.32) | 1.10 (0.74) | 0.735 (1.18) | 2.46 (0.79) | 0.350 (1.01) | 0.680 (0.06) | 0.58 |
| Go | 12.8 (0.55) | failed | 2.44 (3.34) | 0.703 (0.95) | 15.8 (2.83) | 1.43 (0.97) | 0.665 (1.07) | 18.1 (5.81) | 0.394 (1.13) | 17.6 (1.57) | 1.55 |
| Node.js | 24.5 (1.06) | 15.1 (1.64) | failed | 2.49 (3.36) | 8.85 (1.58) | 2.17 (1.46) | 1.16 (1.86) | 52.5 (16.8) | 5.05 (14.5) | 2.17 (0.19) | 2.19 |
| Python 3 | 368 (15.9) | 323 (35.0) | 18.9 (25.8) | 2.06 (2.78) | 40.2 (7.18) | 146 (98.2) | 123 (197) | 98.6 (31.6) | 2.30 (6.58) | 5.65 (0.51) | 15.01 |

Peak resident memory in mebibytes (`2026-12-26`, `6882075bf`, Cortex-X925
arm64 workstation):

| | fannkuch-redux | mandelbrot | fasta | reverse-complement | binary-trees | n-body | spectral-norm | k-nucleotide | pidigits | regex-redux |
|---|---|---|---|---|---|---|---|---|---|---|
| Landin | 1.1 | 1.1 | 1.2 | 243 | 128 | 1.2 | 1.1 | 362 | 1.2 | 148 |
| C | 1.5 | 1.5 | 1.5 | 123 | 258 | 1.5 | 1.6 | 125 | 2.4 | 148 |
| Ada | 2.1 | 1.3 | 1.5 | 130 | 257 | 1.5 | 1.6 | 251 | 2.3 | 149 |
| Rust | 2.0 | 32 | 1.8 | 244 | 130 | 1.6 | 2.0 | 135 | 2.5 | 150 |
| Go | 4.3 | — | 2.1 | 245 | 365 | 2.1 | 3.3 | 549 | 4.0 | 366 |
| Node.js | 56 | 64 | — | 837 | 1,200 | 57 | 58 | 749 | 184 | 871 |
| Python 3 | 11 | 11 | 12 | 134 | 268 | 12 | 12 | 490 | 12 | 432 |
load [1.6025390625, 1.29638671875, 1.3740234375] [1.79248046875, 1.67236328125, 1.626953125] alloc main 18384 368177

### Programs compared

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
  regex-redux are written for OpenMP and were compiled without it, and
  Go's regex-redux and Python's regex-redux start workers on the one
  core.
- Rust's mandelbrot computes eight pixels together, which
  `target-cpu=native` makes vector code, and its binary-trees takes nodes
  from an arena, as Landin's `core/zone` does, where C's calls `malloc`
  for each node.
- C's, Ada's and Rust's pidigits use GMP's arithmetic; Landin uses its
  own `core/big`, Go `math/big`, Node.js `BigInt` and Python its built-in
  integers.

Landin's largest multiples on both machines remain k-nucleotide, whose
time is dominated by hash-map lookup, and pidigits, whose time is in
`core/big`'s arbitrary-precision arithmetic (pidigits down from 3.61 and
3.72 times C on 12 December to 2.35 and 2.79 here; spectral-norm down from
1.95 to 1.38 on x86-64).

On `2026-12-26` at `6882075bf`, Landin's static executables range from
24 KB (`fasta`) to 421 KB (`regex-redux`) of allocated sections on x86-64
and 18 KB to 368 KB on arm64, with no external C library; a Go or Rust
image holds its runtime (about 0.4 to 2.2 MB), while C's image (3 to
11 KB) loads its C library at run time.

### Earlier runs on these two machines

Earlier measurements on rented Hetzner Cloud CCX33 instances and on the
Cortex-X925 arm64 workstation are archived under
`compiler/tests/measure/benchmarks-runs/`:

- **28 November 2026 (`0e8f33eca`):** first two-machine ten-program run;
  Landin geometric mean 1.99 times C on CCX33
  ([x86-64](../compiler/tests/measure/benchmarks-runs/2026-11-28-x86-64/report.md))
  and 1.83 on Cortex-X925
  ([arm64](../compiler/tests/measure/benchmarks-runs/2026-11-28-arm64/report.md)).
- **5 December 2026 (`994044ea4`):** Landin geometric mean 1.87 on CCX33
  ([x86-64](../compiler/tests/measure/benchmarks-runs/2026-12-05-x86-64/report.md))
  and 1.67 on Cortex-X925
  ([arm64](../compiler/tests/measure/benchmarks-runs/2026-12-05-arm64/report.md)).
- **8 December 2026 (`26e8f6218`, `x86-64-v3` default):** since 8
  December a hosted x86-64 build assumes `x86-64-v3` (D5154). Measured on
  a CCX33 beside `--level=x86-64-v1`
  ([report](../compiler/tests/measure/benchmarks-runs/2026-12-08-x86-64/report.md)),
  Landin's geometric mean fell to 1.45 at `x86-64-v3` and 1.47 at
  `x86-64-v1` (k-nucleotide dropping from 8.29 to 3.07 times C and
  binary-trees from 0.72 to 0.51; `x86-64-v3` took 0.99 times
  `x86-64-v1`'s geometric mean, with pidigits 0.92 and fasta 0.97, and
  each image about 4 KB larger for the entry's level check).
- **9 December 2026 (`core/big` short quotients and one-limb products,
  D5269-D5271):** pidigits dropped from 1.96 to 1.41 s (5.69 to 4.09
  times C's 0.344 s) on CCX33
  ([x86-64](../compiler/tests/measure/benchmarks-runs/2026-12-09-x86-64/report.md))
  and from 2.08 to 1.31 s (5.95 to 3.76 times C's 0.349 s) on
  Cortex-X925
  ([arm64](../compiler/tests/measure/benchmarks-runs/2026-12-09-arm64/report.md)).
- **10 December 2026 (`core/big` 64-bit limbs, D5337-D5342):** pidigits
  dropped from 1.39 to 1.23 s (4.08 to 3.58 times C's 0.342 s) on CCX33
  and ran 1.31 to 1.34 s (3.75 to 3.85 times C's 0.349 s) on Cortex-X925;
  alternating reports on x86-64
  ([base-1](../compiler/tests/measure/benchmarks-runs/2026-12-10-big-x86-64/bench-base-1/report.md),
  [mine-1](../compiler/tests/measure/benchmarks-runs/2026-12-10-big-x86-64/bench-mine-1/report.md),
  [base-2](../compiler/tests/measure/benchmarks-runs/2026-12-10-big-x86-64/bench-base-2/report.md),
  [mine-2](../compiler/tests/measure/benchmarks-runs/2026-12-10-big-x86-64/bench-mine-2/report.md))
  and arm64
  ([base-1](../compiler/tests/measure/benchmarks-runs/2026-12-10-big-arm64/bench-base-1/report.md),
  [mine-1](../compiler/tests/measure/benchmarks-runs/2026-12-10-big-arm64/bench-mine-1/report.md),
  [base-2](../compiler/tests/measure/benchmarks-runs/2026-12-10-big-arm64/bench-base-2/report.md),
  [mine-2](../compiler/tests/measure/benchmarks-runs/2026-12-10-big-arm64/bench-mine-2/report.md)).
- **10 December 2026 (`hosted/heap` page reuse, D5377):** all ten
  programs stayed within 4 per cent of earlier time and memory on both
  CCX33
  ([x86-64](../compiler/tests/measure/benchmarks-runs/2026-12-10-x86-64/report.md))
  and Cortex-X925
  ([arm64](../compiler/tests/measure/benchmarks-runs/2026-12-10-arm64/report.md),
  with reverse-complement
  [re-timed](../compiler/tests/measure/benchmarks-runs/2026-12-10-arm64/reverse-complement/report.md)).
- **12 December 2026 (`18f2ee254`):** two-machine ten-program run;
  Landin geometric mean 1.34 times C on CCX33 and 1.30 on Cortex-X925.
- **19 December 2026 (`97f8cef03`):** two-machine ten-program run;
  Landin geometric mean 1.23 times C on CCX33
  ([x86-64](../compiler/tests/measure/benchmarks-runs/2026-12-19-x86-64/report.md))
  and 1.15 on Cortex-X925
  ([arm64](../compiler/tests/measure/benchmarks-runs/2026-12-19-arm64/report.md)).

## Compile time and memory

Measured on `2026-12-12` at `main` `18f2ee254` on both machines, inside
the pinned environment, for a minimal `hello-world` and the first five
Benchmarks Game programs (`fannkuch-redux`, `mandelbrot`, `fasta`,
`reverse-complement` and `binary-trees`). Each figure is the median of
five optimized compiles in fresh working directories, including
assembling and linking: Landin (`refine`, release build) at
`--optimize=speed`, C (GCC 16.1.0) at `-O3 -fomit-frame-pointer
-march=native`, Ada (GNAT 16.1.0) at `-O3 -gnatNp -march=native`, Rust
(`rustc` 1.97.1) at `opt-level=3 target-cpu=native codegen-units=1`, and
Go (1.26.5) with a pre-warmed standard-library build cache. Node.js and
Python 3 compile nothing ahead of time and are left out.

Every Landin compile checks and lowers the reachable parts of the
standard library from source. C, Ada and Go use precompiled or cached
standard libraries. Rust invokes `rustc` directly for `hello-world` and
`fasta`, while its `fannkuch-redux`, `mandelbrot`, `reverse-complement`
and `binary-trees` programs build their pinned crates (`rayon`,
`typed-arena`) from source with `cargo` in each fresh directory, which
accounts for their 3–5 second times and ~325 MiB peak memory below.

### x86-64 (rented Hetzner Cloud CCX33, `2026-12-12`, `18f2ee254`)

Optimized compile wall time in seconds (median of 5 compiles):

| program | Landin | C | Ada | Rust | Go |
|---|---:|---:|---:|---:|---:|
| hello-world | 0.199 | 0.213 | 0.350 | 0.296 | 0.177 |
| fannkuch-redux | 0.290 | 0.264 | 0.519 | 4.372 | 0.188 |
| mandelbrot | 0.325 | 0.231 | 0.354 | 4.362 | 0.191 |
| fasta | 0.229 | 0.270 | 0.587 | 0.520 | 0.198 |
| reverse-complement | 0.293 | 0.237 | 0.399 | 4.448 | 0.192 |
| binary-trees | 0.338 | 0.260 | 0.443 | 4.892 | 0.191 |

Peak resident memory of the optimized compiles in mebibytes (GNU
`time -v`, median of 5 compiles):

| program | Landin | C | Ada | Rust | Go |
|---|---:|---:|---:|---:|---:|
| hello-world | 78.7 | 34.8 | 48.1 | 141.8 | 67.3 |
| fannkuch-redux | 92.2 | 44.7 | 63.1 | 328.6 | 72.6 |
| mandelbrot | 102.8 | 41.6 | 50.3 | 328.8 | 73.1 |
| fasta | 89.7 | 45.1 | 57.5 | 177.0 | 72.3 |
| reverse-complement | 98.9 | 41.2 | 56.6 | 328.5 | 68.9 |
| binary-trees | 117.6 | 47.2 | 53.1 | 328.9 | 72.5 |

### arm64 (Cortex-X925 arm64 workstation, `2026-12-12`, `18f2ee254`)

Optimized compile wall time in seconds (median of 5 compiles):

| program | Landin | C | Ada | Rust | Go |
|---|---:|---:|---:|---:|---:|
| hello-world | 0.158 | 0.161 | 0.252 | 0.233 | 0.140 |
| fannkuch-redux | 0.203 | 0.172 | 0.404 | 2.697 | 0.167 |
| mandelbrot | 0.272 | 0.190 | 0.269 | 2.729 | 0.151 |
| fasta | 0.168 | 0.192 | 0.474 | 0.378 | 0.171 |
| reverse-complement | 0.249 | 0.275 | 0.351 | 2.867 | 0.159 |
| binary-trees | 0.287 | 0.280 | 0.463 | 3.076 | 0.164 |

Peak resident memory of the optimized compiles in mebibytes (GNU
`time -v`, median of 5 compiles):

| program | Landin | C | Ada | Rust | Go |
|---|---:|---:|---:|---:|---:|
| hello-world | 80.8 | 33.2 | 44.7 | 135.0 | 60.5 |
| fannkuch-redux | 91.6 | 42.2 | 56.9 | 322.9 | 64.6 |
| mandelbrot | 101.2 | 39.4 | 45.9 | 319.7 | 68.1 |
| fasta | 87.8 | 43.7 | 51.3 | 170.0 | 64.4 |
| reverse-complement | 97.6 | 40.0 | 50.6 | 323.4 | 62.1 |
| binary-trees | 117.3 | 43.6 | 47.5 | 322.9 | 63.6 |

Earlier October measurements taken on a different host and OS reported
lower compile peak memory across every compiler (for example,
`hello-world` at 37 MiB for Landin, 26 MiB for C, 34 MiB for Ada, 84 MiB
for Rust and 54 MiB for Go). Between those environments the other
compilers' reported RSS grew by roughly 10 to 70 per cent alongside the
toolchain and OS shift (GCC 15.2 to 16.1, `rustc` 1.95 to 1.97, and NixOS
to Debian/Ubuntu containers), and Landin's remaining growth from 37 MiB
to 79 MiB (CCX33) / 81 MiB (Cortex-X925) has not been bisected; the two
sets should not be read as a like-for-like regression.

## Targets these two hosts cannot time

The figures below are not host wall-clock timings: they come from the
compiler's committed measurement records — compiled `.text` sizes, exact
instruction counts under QEMU and hardware cycle counts read on
development boards. The geometric means compare each record's first
entry, of 17 and 18 November 2026, with later optimization work; board
figures are at `speed/auto`, over the six firmware workloads (five on the
ESP32-C3), with the range per workload in parentheses.

| | `.text` | instructions under QEMU | board cycles |
|---|---|---|---|
| arm64 at `size` | about a third smaller (497,380 to 327,272 bytes at Linux armv8-a) | mandelbrot 0.30, fannkuch-redux 0.37, fasta 0.38, binary-trees 0.66 | |
| RV64 at `speed` | 19.9% smaller from near jumps, then 19.4% from register allocation | mandelbrot 0.55, fasta 0.67, fannkuch-redux 0.72, binary-trees 0.82; geometric mean 0.62 over the seven hosted workloads | |
| RV32 firmware | 17.5% smaller at `size`, 18.4% at `speed` | | ESP32-C3 0.72, ESP32-C5 0.72, Pico 2's Hazard3 0.82 |
| Cortex-M firmware | 0.71 at armv6-m, 0.57 at the Thumb-2 levels | 0.28 to 0.88 at `speed/auto` | RP2040 0.43 (0.27 to 0.96), RP2350's Cortex-M33 0.42 (0.29 to 0.89), STM32H753 0.37 (0.23 to 0.83) |
| Xtensa | unchanged | unchanged | unchanged |

## Earlier measurements not re-measured here

All host timing and memory tables above come from the two dedicated
measurement machines: the rented Hetzner Cloud CCX33 (x86-64) and the
Cortex-X925 arm64 workstation. Earlier revisions of this page also
recorded figures measured on a shared build host (an AMD EPYC 7302 under
NixOS), which were not re-measured on these two machines and are omitted
from the tables above:

- The 15 October 2026 five-program baseline (`main` at `2c5e6b706`) and
  the October and November build-host follow-up tables (including the
  20 November `0.2.10` comparison and the 25 November `binary-trees`
  zone switch).
- The October build-host compile-time and peak-memory tables (including
  unoptimized `--optimize none` / `-O0` builds).
- Zig, which appeared in the October five-program tables via translated
  ports; the Benchmarks Game no longer carries Zig, and Zig was removed
  from the pinned environment.

Those historical tables remain in the repository's git history.
