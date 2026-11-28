# Benchmarks, performance size

Host: unknown, Linux 6.17.0-1031-nvidia; core 9; median of 3 runs (one when a run took over 60 s); load average 2.00 before and 1.73 after.

- main: refine dev (6bb6c7f7)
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
| main | 21.1 (0.91) | 10.6 (1.15) | 1.47 (2.08) | 0.667 (0.55) | 7.65 (1.36) | 4.31 (2.91) | 1.66 (2.67) | 27.9 (8.90) | 2.6 (7.45) | 5.83 (0.50) | 1.83 |
| C | 23.2 | 9.22 | 0.707 | 1.22 | 5.6 | 1.48 | 0.622 | 3.13 | 0.35 | 11.7 | |
| Ada | 13.9 (0.60) | 9.25 (1.00) | 1.84 (2.60) | 2.76 (2.26) | 6.24 (1.11) | 1.71 (1.15) | 0.633 (1.02) | 5.74 (1.83) | 0.35 (1.00) | 6.68 (0.57) | 1.17 |
| Rust | 14.7 (0.63) | 2.01 (0.22) | 1.8 (2.54) | 0.942 (0.77) | 1.77 (0.32) | 1.1 (0.74) | 0.736 (1.18) | 2.46 (0.78) | 0.352 (1.01) | 0.674 (0.06) | 0.57 |
| Go | 12.8 (0.55) | failed: wrote other output than C | 2.45 (3.47) | 0.988 (0.81) | 15.8 (2.82) | 1.43 (0.97) | 0.666 (1.07) | 18.3 (5.84) | 0.396 (1.13) | 17.5 (1.50) | 1.53 |
| Node.js | 24.5 (1.06) | 15.1 (1.63) | 7.87 (11.13) | 2.23 (1.83) | 11.3 (2.01) | 2.17 (1.46) | 1.16 (1.86) | 52.6 (16.81) | 5.05 (14.45) | 2.16 (0.19) | 2.48 |
| Python 3 | 368 (15.88) | 318 (34.46) | 19.2 (27.08) | 2.07 (1.70) | 40.2 (7.18) | 146 (98.33) | 122 (196.51) | 98.6 (31.48) | 2.3 (6.57) | 5.59 (0.48) | 14.25 |

## Peak resident memory

In megabytes.

| | fannkuch-redux | mandelbrot | fasta | reverse-complement | binary-trees | n-body | spectral-norm | k-nucleotide | pidigits | regex-redux |
|---|---|---|---|---|---|---|---|---|---|---|
| main | 1.1 | 1.1 | 1.2 | 242.5 | 128.1 | 1.1 | 1.1 | 361.9 | 1.1 | 148.3 |
| C | 1.5 | 1.5 | 1.5 | 123.2 | 257.8 | 1.5 | 1.7 | 124.7 | 2.4 | 148.4 |
| Ada | 2.1 | 1.3 | 1.5 | 129.5 | 257.4 | 1.6 | 1.8 | 250.7 | 2.3 | 149.2 |
| Rust | 2.0 | 32.6 | 1.8 | 244.5 | 129.8 | 1.8 | 2.0 | 135.2 | 2.5 | 150.2 |
| Go | 4.3 | — | 2.1 | 245.2 | 364.7 | 2.1 | 3.3 | 545.6 | 4.0 | 319.9 |
| Node.js | 56.2 | 64.0 | 65.8 | 835.1 | 1228.1 | 57.6 | 58.5 | 731.8 | 182.9 | 870.7 |
| Python 3 | 11.2 | 11.2 | 11.5 | 133.7 | 268.1 | 11.6 | 12.3 | 490.1 | 12.0 | 431.6 |

## The image's allocated sections

In bytes.

| | fannkuch-redux | mandelbrot | fasta | reverse-complement | binary-trees | n-body | spectral-norm | k-nucleotide | pidigits | regex-redux |
|---|---|---|---|---|---|---|---|---|---|---|
| main | 55,020 | 71,400 | 35,182 | 63,653 | 71,375 | 101,071 | 126,584 | 179,159 | 153,203 | 451,504 |
| C | 5,007 | 3,329 | 5,216 | 4,675 | 4,865 | 4,383 | 5,261 | 10,347 | 5,213 | 7,418 |
| Ada | 437,659 | 265,051 | 334,416 | 344,991 | 371,689 | 380,521 | 368,435 | 633,359 | 263,503 | 712,185 |
| Rust | 454,884 | 455,244 | 371,023 | 458,872 | 473,252 | 386,567 | 477,944 | 423,897 | 366,028 | 1,700,806 |
| Go | 1,897,902 | 1,902,351 | 1,846,840 | 1,844,650 | 1,841,210 | 1,840,420 | 1,842,468 | 1,815,581 | 1,989,214 | 2,150,322 |

## The image's `.text`

In bytes.

| | fannkuch-redux | mandelbrot | fasta | reverse-complement | binary-trees | n-body | spectral-norm | k-nucleotide | pidigits | regex-redux |
|---|---|---|---|---|---|---|---|---|---|---|
| main | 36,944 | 49,112 | 23,052 | 44,872 | 48,940 | 68,696 | 86,844 | 131,008 | 110,928 | 339,412 |
| C | 1,512 | 676 | 1,708 | 1,168 | 1,796 | 1,548 | 2,460 | 6,808 | 1,016 | 1,588 |
| Ada | 245,240 | 143,256 | 182,424 | 191,480 | 212,568 | 215,960 | 208,568 | 382,744 | 141,528 | 446,200 |
| Rust | 318,384 | 319,184 | 261,520 | 321,520 | 331,696 | 272,368 | 334,832 | 298,128 | 257,264 | 881,648 |
| Go | 680,852 | 682,020 | 652,740 | 652,084 | 650,020 | 649,636 | 650,596 | 635,604 | 766,452 | 784,180 |

## Compile time

In seconds.

| | fannkuch-redux | mandelbrot | fasta | reverse-complement | binary-trees | n-body | spectral-norm | k-nucleotide | pidigits | regex-redux |
|---|---|---|---|---|---|---|---|---|---|---|
| main | 0.58 | 0.62 | 0.47 | 0.59 | 0.53 | 0.59 | 0.66 | 0.68 | 0.65 | 1.49 |
| C | 0.29 | 0.23 | 0.21 | 0.25 | 0.18 | 0.16 | 0.16 | 0.31 | 0.16 | 0.17 |
| Ada | 0.33 | 0.32 | 0.33 | 0.24 | 0.22 | 0.24 | 0.24 | 0.26 | 0.25 | 0.28 |
| Rust | — | — | 0.43 | — | — | 0.31 | — | — | 0.28 | — |
| Go | 0.14 | 0.13 | 0.14 | 0.12 | 0.13 | 0.13 | 0.13 | 0.12 | 0.95 | 0.15 |

## The game's programs

| | fannkuch-redux | mandelbrot | fasta | reverse-complement | binary-trees | n-body | spectral-norm | k-nucleotide | pidigits | regex-redux |
|---|---|---|---|---|---|---|---|---|---|---|
| C | #3 | #8 | #3 | #4 | #1 | #3 | #3 | #1 | #1 | #5 |
| Ada | #3 | #2 | #2 | #1 | #1 | #1 | #1 | #2 | #2 | #5 |
| Rust | #5 | #4 | #3 | #3 | #2 | #2 | #5 | #3 | #2 | #1 |
| Go | #3 | #1 | #1 | #1 | #6 | #3 | #4 | #8 | #3 | #1 |
| Node.js | #8 | #2 | #8 | #2 | #7 | #6 | #7 | #8 | #2 | #4 |
| Python 3 | #6 | #3 | #2 | #3 | #2 | #1 | #6 | #1 | #4 | #1 |
