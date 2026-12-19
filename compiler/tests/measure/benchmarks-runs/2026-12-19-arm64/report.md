# Benchmarks, performance size

Host: unknown, Linux 6.17.0-1031-nvidia; core 9; median of 3 runs (one when a run took over 60 s); load average 1.11 before and 2.43 after.

- main: refine dev (d840bef0)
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
| main | 18.9 (0.82) | 10.4 (1.13) | 1.23 (1.74) | 0.523 (0.55) | 6.77 (1.21) | 1.95 (1.32) | 0.773 (1.24) | 9.8 (3.13) | 0.971 (2.78) | 3.38 (0.27) | 1.15 |
| C | 23.2 | 9.22 | 0.706 | 0.959 | 5.6 | 1.49 | 0.622 | 3.13 | 0.35 | 12.7 | |
| Ada | 13.9 (0.60) | 9.25 (1.00) | 1.83 (2.60) | 2.8 (2.91) | 6.29 (1.12) | 1.71 (1.15) | 0.632 (1.02) | 5.81 (1.85) | 0.35 (1.00) | 6.66 (0.53) | 1.19 |
| Rust | 14.7 (0.63) | 1.89 (0.21) | 1.76 (2.49) | 0.832 (0.87) | 1.77 (0.32) | 1.1 (0.74) | 0.736 (1.18) | 2.44 (0.78) | 0.351 (1.00) | 0.676 (0.05) | 0.56 |
| Go | 12.8 (0.55) | failed: wrote other output than C | 2.45 (3.48) | 0.444 (0.46) | 15.8 (2.82) | 1.44 (0.97) | 0.667 (1.07) | 18.2 (5.81) | 0.395 (1.13) | 17.6 (1.39) | 1.42 |
| Node.js | 24.5 (1.06) | 15.1 (1.63) | 7.7 (10.92) | 2.15 (2.24) | 8.76 (1.57) | 2.17 (1.46) | 1.16 (1.86) | 52.8 (16.86) | 5.09 (14.56) | 2.16 (0.17) | 2.44 |
| Python 3 | 367 (15.83) | 320 (34.76) | 18.2 (25.82) | 1.6 (1.67) | 40.2 (7.18) | 146 (98.27) | 126 (203.05) | 98.4 (31.41) | 2.3 (6.58) | 5.58 (0.44) | 14.09 |

## Peak resident memory

In megabytes.

| | fannkuch-redux | mandelbrot | fasta | reverse-complement | binary-trees | n-body | spectral-norm | k-nucleotide | pidigits | regex-redux |
|---|---|---|---|---|---|---|---|---|---|---|
| main | 1.1 | 1.1 | 1.1 | 243.0 | 128.1 | 1.1 | 1.2 | 362.2 | 1.1 | 148.0 |
| C | 1.5 | 1.5 | 1.5 | 123.2 | 257.8 | 1.5 | 1.6 | 124.5 | 2.5 | 148.4 |
| Ada | 2.1 | 1.3 | 1.5 | 129.5 | 257.4 | 1.5 | 1.6 | 250.7 | 2.3 | 149.2 |
| Rust | 2.0 | 32.4 | 1.8 | 244.3 | 129.8 | 1.6 | 2.0 | 135.1 | 2.5 | 150.1 |
| Go | 4.3 | — | 2.1 | 245.2 | 364.7 | 2.1 | 3.3 | 559.6 | 4.0 | 383.4 |
| Node.js | 56.2 | 63.5 | 65.8 | 738.9 | 1198.9 | 57.3 | 58.2 | 748.3 | 183.2 | 870.5 |
| Python 3 | 11.2 | 11.2 | 11.5 | 133.6 | 268.1 | 11.6 | 12.3 | 490.1 | 12.0 | 431.6 |

## The image's allocated sections

In bytes.

| | fannkuch-redux | mandelbrot | fasta | reverse-complement | binary-trees | n-body | spectral-norm | k-nucleotide | pidigits | regex-redux |
|---|---|---|---|---|---|---|---|---|---|---|
| main | 27,137 | 40,719 | 18,544 | 42,080 | 41,166 | 54,818 | 75,397 | 106,945 | 119,232 | 320,072 |
| C | 5,007 | 3,329 | 5,216 | 4,675 | 4,865 | 4,383 | 5,261 | 10,347 | 5,213 | 7,418 |
| Ada | 437,659 | 265,051 | 334,416 | 344,991 | 371,689 | 380,521 | 368,435 | 633,359 | 263,503 | 712,185 |
| Rust | 454,884 | 455,244 | 371,039 | 458,872 | 473,252 | 386,567 | 477,944 | 423,897 | 366,028 | 1,700,806 |
| Go | 1,897,926 | 1,902,367 | 1,846,864 | 1,844,666 | 1,841,234 | 1,840,444 | 1,842,492 | 1,815,605 | 1,989,230 | 2,150,346 |

## The image's `.text`

In bytes.

| | fannkuch-redux | mandelbrot | fasta | reverse-complement | binary-trees | n-body | spectral-norm | k-nucleotide | pidigits | regex-redux |
|---|---|---|---|---|---|---|---|---|---|---|
| main | 25,184 | 38,196 | 16,292 | 39,600 | 38,500 | 51,892 | 71,888 | 103,120 | 116,536 | 283,308 |
| C | 1,512 | 676 | 1,708 | 1,168 | 1,796 | 1,548 | 2,460 | 6,808 | 1,016 | 1,588 |
| Ada | 245,240 | 143,256 | 182,424 | 191,480 | 212,568 | 215,960 | 208,568 | 382,744 | 141,528 | 446,200 |
| Rust | 318,384 | 319,184 | 261,520 | 321,520 | 331,696 | 272,368 | 334,832 | 298,128 | 257,264 | 881,648 |
| Go | 680,852 | 682,020 | 652,740 | 652,084 | 650,020 | 649,636 | 650,596 | 635,604 | 766,452 | 784,180 |

## Compile time

In seconds.

| | fannkuch-redux | mandelbrot | fasta | reverse-complement | binary-trees | n-body | spectral-norm | k-nucleotide | pidigits | regex-redux |
|---|---|---|---|---|---|---|---|---|---|---|
| main | 0.20 | 0.27 | 0.18 | 0.26 | 0.27 | 0.30 | 0.38 | 0.41 | 0.42 | 1.13 |
| C | 0.19 | 0.16 | 0.19 | 0.16 | 0.20 | 0.21 | 0.20 | 0.32 | 0.17 | 0.21 |
| Ada | 0.26 | 0.24 | 0.26 | 0.23 | 0.26 | 0.27 | 0.25 | 0.30 | 0.24 | 0.30 |
| Rust | — | — | 0.39 | — | — | 0.35 | — | — | 0.31 | — |
| Go | 0.14 | 0.14 | 0.14 | 0.12 | 0.15 | 0.13 | 0.13 | 0.13 | 1.03 | 0.15 |

## The game's programs

| | fannkuch-redux | mandelbrot | fasta | reverse-complement | binary-trees | n-body | spectral-norm | k-nucleotide | pidigits | regex-redux |
|---|---|---|---|---|---|---|---|---|---|---|
| C | #3 | #8 | #3 | #4 | #1 | #3 | #3 | #1 | #1 | #5 |
| Ada | #3 | #2 | #2 | #1 | #1 | #1 | #1 | #2 | #2 | #5 |
| Rust | #5 | #4 | #3 | #3 | #2 | #2 | #5 | #3 | #2 | #1 |
| Go | #3 | #1 | #1 | #1 | #6 | #3 | #4 | #8 | #3 | #1 |
| Node.js | #8 | #2 | #8 | #2 | #7 | #6 | #7 | #8 | #2 | #4 |
| Python 3 | #6 | #3 | #2 | #3 | #2 | #1 | #6 | #1 | #4 | #1 |
