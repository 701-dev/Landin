# Benchmarks, performance size

Host: unknown, Linux 6.17.0-1031-nvidia; core 9; median of 3 runs (one when a run took over 60 s); load average 3.23 before and 1.58 after.

- main: refine dev (994044ea)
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
| main | 19.6 (0.84) | 10.4 (1.13) | 1.05 (1.48) | 0.587 (0.66) | 7.57 (1.35) | 2.75 (1.85) | 1.66 (2.67) | 26.4 (8.43) | 2.6 (7.42) | 5.38 (0.43) | 1.67 |
| C | 23.2 | 9.21 | 0.708 | 0.884 | 5.59 | 1.48 | 0.622 | 3.13 | 0.35 | 12.5 | |
| Ada | 13.9 (0.60) | 9.24 (1.00) | 1.82 (2.57) | 2.75 (3.11) | 6.24 (1.12) | 1.71 (1.15) | 0.633 (1.02) | 5.77 (1.84) | 0.35 (1.00) | 6.68 (0.53) | 1.20 |
| Rust | 14.7 (0.63) | 1.89 (0.20) | 1.25 (1.76) | 0.586 (0.66) | 1.76 (0.32) | 1.1 (0.74) | 0.736 (1.18) | 2.45 (0.78) | 0.351 (1.01) | 0.681 (0.05) | 0.53 |
| Go | 12.8 (0.55) | failed: wrote other output than C | 2.44 (3.45) | 0.486 (0.55) | 16.1 (2.88) | 1.44 (0.97) | 0.665 (1.07) | 18.3 (5.84) | 0.397 (1.13) | 17.5 (1.40) | 1.45 |
| Node.js | 24.5 (1.06) | 15.1 (1.63) | failed: returned 134 | 2.18 (2.47) | 8.83 (1.58) | 2.17 (1.46) | 1.16 (1.86) | 52.1 (16.66) | 5.1 (14.59) | 2.15 (0.17) | 2.09 |
| Python 3 | 368 (15.85) | 320 (34.77) | 18.3 (25.88) | 1.78 (2.01) | 40.1 (7.16) | 146 (98.62) | 122 (196.17) | 98.5 (31.47) | 2.3 (6.57) | 5.62 (0.45) | 14.34 |

## Peak resident memory

In megabytes.

| | fannkuch-redux | mandelbrot | fasta | reverse-complement | binary-trees | n-body | spectral-norm | k-nucleotide | pidigits | regex-redux |
|---|---|---|---|---|---|---|---|---|---|---|
| main | 1.2 | 1.1 | 1.2 | 242.5 | 128.1 | 1.1 | 1.1 | 361.7 | 1.1 | 148.2 |
| C | 1.5 | 1.5 | 1.5 | 123.2 | 257.8 | 1.5 | 1.6 | 124.5 | 2.5 | 148.4 |
| Ada | 2.1 | 1.3 | 1.5 | 129.5 | 257.4 | 1.5 | 1.7 | 250.7 | 2.3 | 149.2 |
| Rust | 2.0 | 32.4 | 1.8 | 244.3 | 129.8 | 1.6 | 2.0 | 135.2 | 2.5 | 150.1 |
| Go | 4.3 | — | 2.1 | 245.2 | 397.4 | 2.1 | 3.3 | 564.9 | 4.0 | 372.3 |
| Node.js | 56.0 | 63.8 | — | 836.5 | 1230.2 | 58.6 | 58.1 | 731.9 | 182.5 | 870.6 |
| Python 3 | 11.2 | 11.2 | 11.5 | 133.6 | 268.1 | 11.5 | 12.3 | 490.1 | 12.0 | 431.6 |

## The image's allocated sections

In bytes.

| | fannkuch-redux | mandelbrot | fasta | reverse-complement | binary-trees | n-body | spectral-norm | k-nucleotide | pidigits | regex-redux |
|---|---|---|---|---|---|---|---|---|---|---|
| main | 54,523 | 71,287 | 36,102 | 63,179 | 72,634 | 99,165 | 127,218 | 176,115 | 154,581 | 463,515 |
| C | 5,007 | 3,329 | 5,216 | 4,675 | 4,865 | 4,383 | 5,261 | 10,347 | 5,213 | 7,418 |
| Ada | 437,659 | 265,051 | 334,416 | 344,991 | 371,689 | 380,521 | 368,435 | 633,359 | 263,503 | 712,185 |
| Rust | 454,884 | 455,244 | 371,023 | 458,872 | 473,252 | 386,567 | 477,944 | 423,897 | 366,028 | 1,700,806 |
| Go | 1,897,902 | 1,902,351 | 1,846,840 | 1,844,650 | 1,841,210 | 1,840,420 | 1,842,468 | 1,815,581 | 1,989,214 | 2,150,322 |

## The image's `.text`

In bytes.

| | fannkuch-redux | mandelbrot | fasta | reverse-complement | binary-trees | n-body | spectral-norm | k-nucleotide | pidigits | regex-redux |
|---|---|---|---|---|---|---|---|---|---|---|
| main | 36,440 | 48,992 | 23,972 | 44,496 | 50,192 | 68,048 | 88,736 | 128,936 | 112,540 | 350,524 |
| C | 1,512 | 676 | 1,708 | 1,168 | 1,796 | 1,548 | 2,460 | 6,808 | 1,016 | 1,588 |
| Ada | 245,240 | 143,256 | 182,424 | 191,480 | 212,568 | 215,960 | 208,568 | 382,744 | 141,528 | 446,200 |
| Rust | 318,384 | 319,184 | 261,520 | 321,520 | 331,696 | 272,368 | 334,832 | 298,128 | 257,264 | 881,648 |
| Go | 680,852 | 682,020 | 652,740 | 652,084 | 650,020 | 649,636 | 650,596 | 635,604 | 766,452 | 784,180 |

## Compile time

In seconds.

| | fannkuch-redux | mandelbrot | fasta | reverse-complement | binary-trees | n-body | spectral-norm | k-nucleotide | pidigits | regex-redux |
|---|---|---|---|---|---|---|---|---|---|---|
| main | 0.44 | 0.51 | 0.41 | 0.47 | 0.49 | 0.54 | 0.64 | 0.65 | 0.62 | 1.51 |
| C | 0.18 | 0.18 | 0.20 | 0.18 | 0.19 | 0.20 | 0.21 | 0.30 | 0.19 | 0.22 |
| Ada | 0.26 | 0.24 | 0.23 | 0.26 | 0.27 | 0.25 | 0.27 | 0.28 | 0.28 | 0.28 |
| Rust | — | — | 0.36 | — | — | 0.33 | — | — | 0.32 | — |
| Go | 0.14 | 0.12 | 0.14 | 0.13 | 0.13 | 0.13 | 0.12 | 0.14 | 1.07 | 0.15 |

## The game's programs

| | fannkuch-redux | mandelbrot | fasta | reverse-complement | binary-trees | n-body | spectral-norm | k-nucleotide | pidigits | regex-redux |
|---|---|---|---|---|---|---|---|---|---|---|
| C | #3 | #8 | #3 | #4 | #1 | #3 | #3 | #1 | #1 | #5 |
| Ada | #3 | #2 | #2 | #1 | #1 | #1 | #1 | #2 | #2 | #5 |
| Rust | #5 | #4 | #3 | #3 | #2 | #2 | #5 | #3 | #2 | #1 |
| Go | #3 | #1 | #1 | #1 | #6 | #3 | #4 | #8 | #3 | #1 |
| Node.js | #8 | #2 | #8 | #2 | #7 | #6 | #7 | #8 | #2 | #4 |
| Python 3 | #6 | #3 | #2 | #3 | #2 | #1 | #6 | #1 | #4 | #1 |
