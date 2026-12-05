# Benchmarks, performance size

Host: AMD EPYC-Milan Processor, Linux 6.12.118+deb13-cloud-amd64; core 3; median of 3 runs (one when a run took over 60 s); load average 3.13 before and 2.20 after.

- main: refine dev (ae52454c)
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
| main | 29.7 (0.94) | 16.8 (1.10) | 1.79 (1.83) | 0.573 (0.87) | 8.3 (0.72) | 3.63 (1.36) | 1.77 (1.79) | 41.8 (8.29) | 3.62 (7.39) | 6.07 (3.03) | 1.87 |
| C | 31.7 | 15.3 | 0.975 | 0.663 | 11.6 | 2.66 | 0.991 | 5.04 | 0.489 | 2 | |
| Ada | 22.8 (0.72) | 15.3 (1.00) | 2.61 (2.68) | 3.79 (5.72) | 10.2 (0.88) | 3.07 (1.15) | 1.58 (1.60) | 6.71 (1.33) | 0.49 (1.00) | 9.41 (4.70) | 1.60 |
| Rust | 21.9 (0.69) | 2.28 (0.15) | 1.85 (1.90) | 0.492 (0.74) | 2.05 (0.18) | 1.9 (0.71) | 1.08 (1.09) | 3.21 (0.64) | 0.498 (1.02) | 0.851 (0.43) | 0.59 |
| Go | 21.9 (0.69) | 8.68 (0.57) | 3.52 (3.61) | 0.519 (0.78) | 15.2 (1.32) | 2.83 (1.06) | 1.63 (1.65) | 24.1 (4.79) | 0.615 (1.26) | 27.3 (13.65) | 1.71 |
| Node.js | 31.7 (1.00) | 16.3 (1.06) | 17.2 (17.63) | 3.37 (5.09) | 10.9 (0.95) | 3.77 (1.42) | 1.72 (1.74) | 62.8 (12.46) | 6.25 (12.78) | 2.9 (1.45) | 2.96 |
| Python 3 | 651 (20.54) | 551 (35.95) | 30 (30.77) | 1.12 (1.69) | 62.7 (5.42) | 277 (104.20) | 217 (219.32) | 146 (28.94) | 2.82 (5.77) | 9.03 (4.51) | 18.01 |

## Peak resident memory

In megabytes.

| | fannkuch-redux | mandelbrot | fasta | reverse-complement | binary-trees | n-body | spectral-norm | k-nucleotide | pidigits | regex-redux |
|---|---|---|---|---|---|---|---|---|---|---|
| main | 1.5 | 1.6 | 1.6 | 243.6 | 130.2 | 1.5 | 1.5 | 364.7 | 1.5 | 150.7 |
| C | 2.2 | 2.2 | 2.1 | 123.8 | 258.5 | 2.2 | 2.4 | 125.1 | 3.2 | 152.2 |
| Ada | 2.5 | 1.9 | 1.9 | 132.0 | 258.0 | 2.3 | 2.5 | 251.3 | 2.9 | 157.3 |
| Rust | 2.4 | 32.9 | 2.3 | 247.9 | 130.2 | 2.2 | 2.5 | 138.6 | 3.1 | 151.1 |
| Go | 9.1 | 37.7 | 5.7 | 248.3 | 399.2 | 5.7 | 7.8 | 565.8 | 8.2 | 323.3 |
| Node.js | 60.4 | 68.0 | 69.9 | 745.1 | 1232.9 | 61.7 | 62.7 | 736.0 | 187.3 | 874.1 |
| Python 3 | 12.5 | 11.7 | 12.7 | 134.0 | 268.4 | 11.8 | 12.7 | 490.4 | 12.3 | 433.0 |

## The image's allocated sections

In bytes.

| | fannkuch-redux | mandelbrot | fasta | reverse-complement | binary-trees | n-body | spectral-norm | k-nucleotide | pidigits | regex-redux |
|---|---|---|---|---|---|---|---|---|---|---|
| main | 52,424 | 68,578 | 35,334 | 60,671 | 70,528 | 97,166 | 124,256 | 168,243 | 153,385 | 448,660 |
| C | 4,770 | 3,092 | 4,896 | 4,223 | 4,789 | 4,162 | 5,216 | 11,322 | 4,616 | 7,193 |
| Ada | 450,011 | 276,282 | 344,233 | 353,468 | 380,570 | 393,830 | 379,892 | 660,249 | 274,878 | 739,165 |
| Rust | 481,992 | 482,668 | 394,311 | 485,188 | 502,012 | 414,535 | 510,104 | 453,969 | 388,284 | 1,892,368 |
| Go | 1,953,787 | 1,957,938 | 1,898,211 | 1,894,127 | 1,892,311 | 1,891,498 | 1,893,610 | 1,863,156 | 2,174,940 | 2,216,254 |

## The image's `.text`

In bytes.

| | fannkuch-redux | mandelbrot | fasta | reverse-complement | binary-trees | n-body | spectral-norm | k-nucleotide | pidigits | regex-redux |
|---|---|---|---|---|---|---|---|---|---|---|
| main | 35,299 | 47,779 | 23,779 | 43,007 | 49,571 | 67,107 | 87,971 | 124,031 | 112,675 | 341,503 |
| C | 1,718 | 745 | 1,628 | 1,276 | 1,969 | 1,563 | 2,561 | 8,132 | 863 | 1,962 |
| Ada | 261,609 | 156,713 | 195,113 | 202,985 | 224,105 | 232,489 | 222,953 | 410,217 | 155,113 | 469,545 |
| Rust | 349,038 | 350,030 | 288,110 | 351,454 | 363,390 | 303,726 | 370,590 | 331,438 | 283,070 | 1,057,486 |
| Go | 719,793 | 720,561 | 687,985 | 685,905 | 685,041 | 684,689 | 685,681 | 667,665 | 937,080 | 833,073 |

## Compile time

In seconds.

| | fannkuch-redux | mandelbrot | fasta | reverse-complement | binary-trees | n-body | spectral-norm | k-nucleotide | pidigits | regex-redux |
|---|---|---|---|---|---|---|---|---|---|---|
| main | 0.75 | 0.80 | 0.72 | 0.76 | 0.79 | 0.89 | 0.96 | 0.98 | 0.95 | 1.87 |
| C | 0.52 | 0.49 | 0.53 | 0.50 | 0.52 | 0.52 | 0.54 | 0.69 | 0.52 | 0.55 |
| Ada | 0.60 | 0.63 | 0.64 | 0.63 | 0.64 | 0.65 | 0.66 | 0.68 | 0.65 | 0.68 |
| Rust | — | — | 0.85 | — | — | 0.69 | — | — | 0.73 | — |
| Go | 0.23 | 0.24 | 0.25 | 0.24 | 0.24 | 0.27 | 0.21 | 0.26 | 2.68 | 0.27 |

## The game's programs

| | fannkuch-redux | mandelbrot | fasta | reverse-complement | binary-trees | n-body | spectral-norm | k-nucleotide | pidigits | regex-redux |
|---|---|---|---|---|---|---|---|---|---|---|
| C | #3 | #8 | #3 | #4 | #1 | #3 | #3 | #1 | #1 | #5 |
| Ada | #3 | #2 | #2 | #1 | #1 | #1 | #1 | #2 | #2 | #5 |
| Rust | #5 | #4 | #3 | #3 | #2 | #2 | #5 | #3 | #2 | #1 |
| Go | #3 | #1 | #1 | #1 | #6 | #3 | #4 | #8 | #3 | #1 |
| Node.js | #8 | #2 | #8 | #2 | #7 | #6 | #7 | #8 | #2 | #4 |
| Python 3 | #6 | #3 | #2 | #3 | #2 | #1 | #6 | #1 | #4 | #1 |
