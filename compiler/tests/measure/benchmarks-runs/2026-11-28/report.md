# Benchmarks, performance size

Host: AMD EPYC 7302 16-Core Processor, Linux 6.18.52; core 15; median of 3 runs (one when a run took over 60 s); load average 24.55 before and 20.72 after.

- main: refine dev (d1287c8a, dirty)
- C: gcc (GNAT-FSF-builds) 16.1.0 -pipe -Wall -O3 -fomit-frame-pointer -march=native
- Ada: GNATMAKE 16.1.0 -O3 -gnatNp -march=native
- Rust: rustc 1.97.1 (8bab26f4f 2026-07-14) (built from a source tarball) --edition 2021 -C opt-level=3 -C target-cpu=native -C codegen-units=1
- Go: go version go1.26.5 linux/amd64
- Node.js: v24.19.0
- Python 3: Python 3.14.7

## Time

Seconds, and in brackets the multiple of C's time; the geometric mean is over the programs both ran.

| | fannkuch-redux 12 | mandelbrot 16,000 | fasta 25,000,000 | reverse-complement, fasta 25,000,000's output | binary-trees 21 | n-body 50,000,000 | spectral-norm 5,500 | k-nucleotide, fasta 25,000,000's output | pidigits 10,000 | regex-redux, fasta 5,000,000's output | geometric mean |
|---|---|---|---|---|---|---|---|---|---|---|---|
| main | 45.6 (1.12) | 19.9 (1.06) | 2.84 (3.07) | 0.826 (0.93) | 12 (0.80) | 9.1 (2.62) | 2.6 (2.27) | 46.1 (6.36) | 4.49 (9.12) | 10.9 (3.97) | 2.28 |
| C | 40.7 | 18.8 | 0.926 | 0.883 | 15.1 | 3.47 | 1.14 | 7.25 | 0.493 | 2.76 | |
| Ada | 26.3 (0.65) | 18.5 (0.98) | 2.89 (3.12) | 3.17 (3.59) | 13 (0.86) | 4.1 (1.18) | 1.87 (1.63) | 9.98 (1.38) | 0.504 (1.02) | 12.9 (4.69) | 1.55 |
| Rust | 24 (0.59) | 2.73 (0.15) | 2.12 (2.28) | 0.823 (0.93) | 3.5 (0.23) | 2.3 (0.66) | 1.43 (1.25) | 4.98 (0.69) | 0.498 (1.01) | 1.46 (0.53) | 0.65 |
| Go | 28.7 (0.70) | 12.2 (0.65) | 3.7 (3.99) | 0.723 (0.82) | 19.2 (1.27) | 3.93 (1.13) | 1.88 (1.64) | 36.4 (5.01) | 0.599 (1.22) | 43.5 (15.77) | 1.79 |
| Node.js | 43.4 (1.07) | 19.5 (1.04) | failed: returned 134 | 3.77 (4.27) | 14.1 (0.94) | 5.31 (1.53) | 2.11 (1.84) | 92.9 (12.81) | 7.97 (16.17) | 4.42 (1.60) | 2.52 |
| Python 3 | over 900 | over 900 | 50.3 (54.34) | 1.36 (1.54) | 99.8 (6.61) | 412 (118.93) | 387 (338.39) | 272 (37.51) | 3.51 (7.13) | 13.4 (4.85) | 20.31 |

## Peak resident memory

In megabytes.

| | fannkuch-redux | mandelbrot | fasta | reverse-complement | binary-trees | n-body | spectral-norm | k-nucleotide | pidigits | regex-redux |
|---|---|---|---|---|---|---|---|---|---|---|
| main | 1.3 | 1.6 | 1.6 | 242.5 | 128.0 | 1.6 | 1.6 | 361.8 | 1.4 | 148.2 |
| C | 1.6 | 1.6 | 1.4 | 123.1 | 257.4 | 1.4 | 1.6 | 124.6 | 2.2 | 147.9 |
| Ada | 1.6 | 1.3 | 1.6 | 129.3 | 257.1 | 1.4 | 1.6 | 250.4 | 2.1 | 148.5 |
| Rust | 1.4 | 32.1 | 1.6 | 243.8 | 129.3 | 1.4 | 1.6 | 134.3 | 2.1 | 149.6 |
| Go | 4.8 | 32.8 | 1.6 | 244.5 | 396.8 | 1.6 | 2.8 | 561.7 | 3.4 | 363.8 |
| Node.js | 41.5 | 48.7 | — | 436.8 | 1207.7 | 44.1 | 43.8 | 731.3 | 169.1 | 857.2 |
| Python 3 | — | — | 10.4 | 132.6 | 267.0 | 10.3 | 11.2 | 488.9 | 10.8 | 429.2 |

## The image's allocated sections

In bytes.

| | fannkuch-redux | mandelbrot | fasta | reverse-complement | binary-trees | n-body | spectral-norm | k-nucleotide | pidigits | regex-redux |
|---|---|---|---|---|---|---|---|---|---|---|
| main | 53,182 | 69,336 | 34,370 | 61,198 | 69,750 | 100,085 | 124,423 | 171,885 | 153,936 | 431,672 |
| C | 4,770 | 3,092 | 4,896 | 4,223 | 4,789 | 4,162 | 5,216 | 11,322 | 4,616 | 7,193 |
| Ada | 450,011 | 276,282 | 344,233 | 353,468 | 380,570 | 393,830 | 379,892 | 660,249 | 274,878 | 739,165 |
| Rust | 480,320 | 480,652 | 393,127 | 483,508 | 500,132 | 414,343 | 507,968 | 451,209 | 388,284 | 1,859,048 |
| Go | 1,953,811 | 1,957,962 | 1,898,235 | 1,894,159 | 1,892,343 | 1,891,522 | 1,893,634 | 1,863,180 | 2,174,964 | 2,216,286 |

## The image's `.text`

In bytes.

| | fannkuch-redux | mandelbrot | fasta | reverse-complement | binary-trees | n-body | spectral-norm | k-nucleotide | pidigits | regex-redux |
|---|---|---|---|---|---|---|---|---|---|---|
| main | 36,063 | 48,543 | 22,815 | 43,436 | 48,799 | 68,767 | 86,879 | 126,700 | 112,991 | 325,228 |
| C | 1,718 | 745 | 1,628 | 1,276 | 1,969 | 1,563 | 2,561 | 8,132 | 863 | 1,962 |
| Ada | 261,609 | 156,713 | 195,113 | 202,985 | 224,105 | 232,489 | 222,953 | 410,217 | 155,113 | 469,545 |
| Rust | 347,326 | 347,982 | 286,894 | 349,742 | 361,486 | 303,534 | 368,430 | 328,622 | 283,070 | 1,023,918 |
| Go | 719,793 | 720,561 | 687,985 | 685,905 | 685,041 | 684,689 | 685,681 | 667,665 | 937,080 | 833,073 |

## Compile time

In seconds.

| | fannkuch-redux | mandelbrot | fasta | reverse-complement | binary-trees | n-body | spectral-norm | k-nucleotide | pidigits | regex-redux |
|---|---|---|---|---|---|---|---|---|---|---|
| main | 0.91 | 0.84 | 0.93 | 0.78 | 0.83 | 0.95 | 1.09 | 1.15 | 1.05 | 2.53 |
| C | 0.44 | 0.28 | 0.34 | 0.29 | 0.32 | 0.32 | 0.34 | 0.77 | 0.31 | 0.46 |
| Ada | 0.43 | 0.38 | 0.43 | 0.42 | 0.44 | 0.42 | 0.43 | 0.53 | 0.42 | 0.75 |
| Rust | — | — | 0.66 | — | — | 0.56 | — | — | 0.51 | — |
| Go | 0.29 | 0.61 | 0.28 | 0.28 | 0.30 | 0.29 | 0.29 | 0.29 | 1.39 | 0.96 |

## The game's programs

| | fannkuch-redux | mandelbrot | fasta | reverse-complement | binary-trees | n-body | spectral-norm | k-nucleotide | pidigits | regex-redux |
|---|---|---|---|---|---|---|---|---|---|---|
| C | #3 | #8 | #3 | #4 | #1 | #3 | #3 | #1 | #1 | #5 |
| Ada | #3 | #2 | #2 | #1 | #1 | #1 | #1 | #2 | #2 | #5 |
| Rust | #5 | #4 | #3 | #3 | #2 | #2 | #5 | #3 | #2 | #1 |
| Go | #3 | #1 | #1 | #1 | #6 | #3 | #4 | #8 | #3 | #1 |
| Node.js | #8 | #2 | #8 | #2 | #7 | #6 | #7 | #8 | #2 | #4 |
| Python 3 | #6 | #3 | #2 | #3 | #2 | #1 | #6 | #1 | #4 | #1 |
