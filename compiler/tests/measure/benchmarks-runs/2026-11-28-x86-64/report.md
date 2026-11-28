# Benchmarks, performance size

Host: AMD EPYC-Milan Processor, Linux 6.12.118+deb13-cloud-amd64; core 3; median of 3 runs (one when a run took over 60 s); load average 3.31 before and 1.90 after.

- main: refine dev (f2358243)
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
| main | 34.7 (1.00) | 15.8 (1.20) | 1.71 (1.95) | 0.431 (0.87) | 6.5 (0.57) | 4.87 (2.00) | 1.68 (2.39) | 32.4 (7.30) | 3.06 (8.71) | 5.77 (2.76) | 1.99 |
| C | 34.5 | 13.1 | 0.877 | 0.495 | 11.4 | 2.43 | 0.703 | 4.43 | 0.351 | 2.09 | |
| Ada | 27.6 (0.80) | 13.1 (1.00) | 2.65 (3.02) | 3.62 (7.31) | 9.16 (0.81) | 2.76 (1.14) | 1.35 (1.92) | 6.3 (1.42) | 0.344 (0.98) | 9.25 (4.43) | 1.69 |
| Rust | 25.4 (0.74) | 2.18 (0.17) | 1.9 (2.17) | 0.421 (0.85) | 1.65 (0.15) | 1.85 (0.76) | 1.04 (1.48) | 2.61 (0.59) | 0.348 (0.99) | 0.772 (0.37) | 0.62 |
| Go | 25.5 (0.74) | 8.24 (0.63) | 3.22 (3.67) | 0.362 (0.73) | 16 (1.41) | 2.5 (1.03) | 1.34 (1.90) | 21.5 (4.85) | 0.424 (1.21) | 22.7 (10.88) | 1.71 |
| Node.js | 35.5 (1.03) | 15.3 (1.16) | 14.5 (16.54) | 3.06 (6.18) | 10.1 (0.89) | 2.87 (1.18) | 1.41 (2.01) | 55.8 (12.58) | 6.08 (17.33) | 2.99 (1.43) | 3.09 |
| Python 3 | 566 (16.40) | 492 (37.58) | 25.1 (28.65) | 0.845 (1.71) | 54.3 (4.78) | 238 (97.95) | 174 (247.29) | 122 (27.59) | 2.92 (8.32) | 8.64 (4.14) | 17.87 |

## Peak resident memory

In megabytes.

| | fannkuch-redux | mandelbrot | fasta | reverse-complement | binary-trees | n-body | spectral-norm | k-nucleotide | pidigits | regex-redux |
|---|---|---|---|---|---|---|---|---|---|---|
| main | 1.6 | 1.4 | 1.6 | 243.9 | 130.2 | 1.6 | 1.5 | 364.4 | 1.5 | 152.0 |
| C | 2.2 | 2.2 | 2.2 | 123.8 | 258.4 | 2.1 | 2.3 | 125.2 | 3.3 | 152.7 |
| Ada | 2.5 | 1.9 | 1.9 | 131.8 | 258.0 | 2.4 | 2.4 | 251.3 | 3.0 | 154.9 |
| Rust | 2.4 | 33.0 | 2.3 | 248.5 | 130.3 | 2.3 | 2.5 | 135.4 | 3.1 | 151.2 |
| Go | 10.9 | 35.7 | 5.7 | 249.3 | 398.1 | 3.7 | 5.8 | 555.8 | 8.2 | 371.4 |
| Node.js | 60.5 | 68.4 | 70.4 | 396.6 | 1230.0 | 62.6 | 62.6 | 754.5 | 187.7 | 874.1 |
| Python 3 | 11.4 | 12.7 | 11.8 | 134.0 | 268.4 | 11.9 | 12.6 | 490.3 | 12.3 | 433.0 |

## The image's allocated sections

In bytes.

| | fannkuch-redux | mandelbrot | fasta | reverse-complement | binary-trees | n-body | spectral-norm | k-nucleotide | pidigits | regex-redux |
|---|---|---|---|---|---|---|---|---|---|---|
| main | 53,182 | 69,336 | 34,370 | 61,198 | 69,750 | 100,085 | 124,423 | 171,885 | 153,936 | 431,672 |
| C | 4,770 | 3,092 | 4,896 | 4,223 | 4,789 | 4,162 | 5,216 | 11,322 | 4,616 | 7,193 |
| Ada | 450,011 | 276,282 | 344,233 | 353,468 | 380,570 | 393,830 | 379,892 | 660,249 | 274,878 | 739,165 |
| Rust | 481,992 | 482,668 | 394,311 | 485,188 | 502,012 | 414,535 | 510,104 | 453,969 | 388,284 | 1,892,368 |
| Go | 1,953,787 | 1,957,938 | 1,898,211 | 1,894,127 | 1,892,311 | 1,891,498 | 1,893,610 | 1,863,156 | 2,174,940 | 2,216,254 |

## The image's `.text`

In bytes.

| | fannkuch-redux | mandelbrot | fasta | reverse-complement | binary-trees | n-body | spectral-norm | k-nucleotide | pidigits | regex-redux |
|---|---|---|---|---|---|---|---|---|---|---|
| main | 36,063 | 48,543 | 22,815 | 43,436 | 48,799 | 68,767 | 86,879 | 126,700 | 112,991 | 325,228 |
| C | 1,718 | 745 | 1,628 | 1,276 | 1,969 | 1,563 | 2,561 | 8,132 | 863 | 1,962 |
| Ada | 261,609 | 156,713 | 195,113 | 202,985 | 224,105 | 232,489 | 222,953 | 410,217 | 155,113 | 469,545 |
| Rust | 349,038 | 350,030 | 288,110 | 351,454 | 363,390 | 303,726 | 370,590 | 331,438 | 283,070 | 1,057,486 |
| Go | 719,793 | 720,561 | 687,985 | 685,905 | 685,041 | 684,689 | 685,681 | 667,665 | 937,080 | 833,073 |

## Compile time

In seconds.

| | fannkuch-redux | mandelbrot | fasta | reverse-complement | binary-trees | n-body | spectral-norm | k-nucleotide | pidigits | regex-redux |
|---|---|---|---|---|---|---|---|---|---|---|
| main | 0.57 | 0.63 | 0.55 | 0.60 | 0.63 | 0.72 | 0.80 | 0.82 | 0.74 | 1.72 |
| C | 0.27 | 0.24 | 0.28 | 0.25 | 0.27 | 0.28 | 0.29 | 0.50 | 0.26 | 0.28 |
| Ada | 0.35 | 0.31 | 0.33 | 0.32 | 0.33 | 0.34 | 0.34 | 0.37 | 0.32 | 0.38 |
| Rust | — | — | 0.56 | — | — | 0.46 | — | — | 0.42 | — |
| Go | 0.20 | 0.19 | 0.19 | 0.19 | 0.19 | 0.19 | 0.19 | 0.19 | 1.28 | 0.21 |

## The game's programs

| | fannkuch-redux | mandelbrot | fasta | reverse-complement | binary-trees | n-body | spectral-norm | k-nucleotide | pidigits | regex-redux |
|---|---|---|---|---|---|---|---|---|---|---|
| C | #3 | #8 | #3 | #4 | #1 | #3 | #3 | #1 | #1 | #5 |
| Ada | #3 | #2 | #2 | #1 | #1 | #1 | #1 | #2 | #2 | #5 |
| Rust | #5 | #4 | #3 | #3 | #2 | #2 | #5 | #3 | #2 | #1 |
| Go | #3 | #1 | #1 | #1 | #6 | #3 | #4 | #8 | #3 | #1 |
| Node.js | #8 | #2 | #8 | #2 | #7 | #6 | #7 | #8 | #2 | #4 |
| Python 3 | #6 | #3 | #2 | #3 | #2 | #1 | #6 | #1 | #4 | #1 |
