# Benchmarks, performance size

Host: unknown, Linux 6.17.0-1031-nvidia; core 9; median of 3 runs (one when a run took over 60 s); load average 1.60 before and 1.79 after.

- main: refine dev (79b2d36c)
- C: gcc (GNAT-FSF-builds) 16.1.0 -pipe -Wall -O3 -fomit-frame-pointer -march=native
- Ada: GNATMAKE 16.1.0 -O3 -gnatNp -march=native
- Rust: rustc 1.97.1 (8bab26f4f 2026-07-14) (built from a source tarball) --edition 2021 -C opt-level=3 -C target-cpu=native -C codegen-units=1
- Go: go version go1.26.5 linux/arm64
- Node.js: v24.19.0
- Python 3: Python 3.14.7

## Time

Seconds, and in brackets the multiple of C's time; the geometric mean is over the programs both ran.

| | fannkuch-redux 12 | mandelbrot 16,000 | fasta 25,000,000 | reverse-complement, fasta 25,000,000's output | binary-trees 21 | n-body 50,000,000 | spectral-norm 5,500 | k-nucleotide, fasta 25,000,000's output | pidigits 10,000 | regex-redux, fasta 5,000,000's output | geometric mean |
|---|---|---|---|---|---|---|---|---|---|---|---|
| main | 18.9 (0.82) | 10.4 (1.13) | 1.28 (1.74) | 0.701 (0.94) | 6.89 (1.23) | 1.95 (1.32) | 0.762 (1.23) | 9.76 (3.12) | 0.971 (2.79) | 2.9 (0.26) | 1.21 |
| C | 23.2 | 9.21 | 0.732 | 0.742 | 5.6 | 1.48 | 0.622 | 3.12 | 0.349 | 11.2 | |
| Ada | 13.9 (0.60) | 9.25 (1.00) | 1.84 (2.52) | 2.84 (3.83) | 6.24 (1.12) | 1.71 (1.15) | 0.633 (1.02) | 5.76 (1.84) | 0.349 (1.00) | 6.67 (0.60) | 1.24 |
| Rust | 14.6 (0.63) | 1.97 (0.21) | 1.72 (2.35) | 0.719 (0.97) | 1.77 (0.32) | 1.1 (0.74) | 0.735 (1.18) | 2.46 (0.79) | 0.35 (1.01) | 0.68 (0.06) | 0.58 |
| Go | 12.8 (0.55) | failed: wrote other output than C | 2.44 (3.34) | 0.703 (0.95) | 15.8 (2.83) | 1.43 (0.97) | 0.665 (1.07) | 18.1 (5.81) | 0.394 (1.13) | 17.6 (1.57) | 1.55 |
| Node.js | 24.5 (1.06) | 15.1 (1.64) | failed: returned 134 | 2.49 (3.36) | 8.85 (1.58) | 2.17 (1.46) | 1.16 (1.86) | 52.5 (16.79) | 5.05 (14.47) | 2.17 (0.19) | 2.19 |
| Python 3 | 368 (15.87) | 323 (35.03) | 18.9 (25.82) | 2.06 (2.78) | 40.2 (7.18) | 146 (98.22) | 123 (197.31) | 98.6 (31.55) | 2.3 (6.58) | 5.65 (0.51) | 15.01 |

## Peak resident memory

In megabytes.

| | fannkuch-redux | mandelbrot | fasta | reverse-complement | binary-trees | n-body | spectral-norm | k-nucleotide | pidigits | regex-redux |
|---|---|---|---|---|---|---|---|---|---|---|
| main | 1.1 | 1.1 | 1.2 | 243.0 | 128.1 | 1.2 | 1.1 | 362.2 | 1.2 | 148.2 |
| C | 1.5 | 1.5 | 1.5 | 123.2 | 257.8 | 1.5 | 1.6 | 124.5 | 2.4 | 148.4 |
| Ada | 2.1 | 1.3 | 1.5 | 129.6 | 257.4 | 1.5 | 1.6 | 250.7 | 2.3 | 149.2 |
| Rust | 2.0 | 32.4 | 1.8 | 244.3 | 129.8 | 1.6 | 2.0 | 134.8 | 2.5 | 150.1 |
| Go | 4.3 | — | 2.1 | 245.2 | 364.7 | 2.1 | 3.3 | 548.9 | 4.0 | 366.0 |
| Node.js | 56.2 | 63.7 | — | 837.5 | 1199.7 | 57.5 | 58.2 | 748.6 | 183.7 | 870.6 |
| Python 3 | 11.2 | 11.2 | 11.5 | 133.6 | 268.1 | 11.6 | 12.3 | 490.1 | 12.0 | 431.6 |

## The image's allocated sections

In bytes.

| | fannkuch-redux | mandelbrot | fasta | reverse-complement | binary-trees | n-body | spectral-norm | k-nucleotide | pidigits | regex-redux |
|---|---|---|---|---|---|---|---|---|---|---|
| main | 27,137 | 40,807 | 18,384 | 42,212 | 41,302 | 54,710 | 75,433 | 105,989 | 119,760 | 368,177 |
| C | 5,007 | 3,329 | 5,216 | 4,675 | 4,865 | 4,383 | 5,261 | 10,347 | 5,213 | 7,418 |
| Ada | 437,659 | 265,051 | 334,416 | 344,991 | 371,689 | 380,521 | 368,435 | 633,359 | 263,503 | 712,185 |
| Rust | 454,884 | 455,244 | 371,039 | 458,872 | 473,252 | 386,567 | 477,944 | 423,897 | 366,028 | 1,700,806 |
| Go | 1,897,918 | 1,902,359 | 1,846,856 | 1,844,666 | 1,841,226 | 1,840,436 | 1,842,484 | 1,815,597 | 1,989,222 | 2,150,338 |

## The image's `.text`

In bytes.

| | fannkuch-redux | mandelbrot | fasta | reverse-complement | binary-trees | n-body | spectral-norm | k-nucleotide | pidigits | regex-redux |
|---|---|---|---|---|---|---|---|---|---|---|
| main | 25,184 | 38,412 | 16,164 | 39,836 | 38,780 | 51,816 | 72,052 | 102,340 | 117,160 | 303,792 |
| C | 1,512 | 676 | 1,708 | 1,168 | 1,796 | 1,548 | 2,460 | 6,808 | 1,016 | 1,588 |
| Ada | 245,240 | 143,256 | 182,424 | 191,480 | 212,568 | 215,960 | 208,568 | 382,744 | 141,528 | 446,200 |
| Rust | 318,384 | 319,184 | 261,520 | 321,520 | 331,696 | 272,368 | 334,832 | 298,128 | 257,264 | 881,648 |
| Go | 680,852 | 682,020 | 652,740 | 652,084 | 650,020 | 649,636 | 650,596 | 635,604 | 766,452 | 784,180 |

## Compile time

In seconds.

| | fannkuch-redux | mandelbrot | fasta | reverse-complement | binary-trees | n-body | spectral-norm | k-nucleotide | pidigits | regex-redux |
|---|---|---|---|---|---|---|---|---|---|---|
| main | 0.19 | 0.26 | 0.17 | 0.23 | 0.25 | 0.30 | 0.35 | 0.39 | 0.42 | 1.04 |
| C | 0.18 | 0.18 | 0.21 | 0.19 | 0.19 | 0.22 | 0.22 | 0.32 | 0.19 | 0.20 |
| Ada | 0.29 | 0.27 | 0.27 | 0.25 | 0.27 | 0.26 | 0.27 | 0.27 | 0.26 | 0.29 |
| Rust | — | — | 0.35 | — | — | 0.33 | — | — | 0.30 | — |
| Go | 0.14 | 0.14 | 0.14 | 0.14 | 0.13 | 0.15 | 0.15 | 0.13 | 1.07 | 0.14 |

## The game's programs

| | fannkuch-redux | mandelbrot | fasta | reverse-complement | binary-trees | n-body | spectral-norm | k-nucleotide | pidigits | regex-redux |
|---|---|---|---|---|---|---|---|---|---|---|
| C | #3 | #8 | #3 | #4 | #1 | #3 | #3 | #1 | #1 | #5 |
| Ada | #3 | #2 | #2 | #1 | #1 | #1 | #1 | #2 | #2 | #5 |
| Rust | #5 | #4 | #3 | #3 | #2 | #2 | #5 | #3 | #2 | #1 |
| Go | #3 | #1 | #1 | #1 | #6 | #3 | #4 | #8 | #3 | #1 |
| Node.js | #8 | #2 | #8 | #2 | #7 | #6 | #7 | #8 | #2 | #4 |
| Python 3 | #6 | #3 | #2 | #3 | #2 | #1 | #6 | #1 | #4 | #1 |
