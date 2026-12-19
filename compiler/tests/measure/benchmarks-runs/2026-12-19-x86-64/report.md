# Benchmarks, performance size

Host: AMD EPYC-Milan Processor, Linux 6.12.121+deb13-cloud-amd64; core 3; median of 3 runs (one when a run took over 60 s); load average 0.96 before and 1.98 after.

- main: refine dev (dd41c6b7)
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
| main | 36 (0.99) | 16 (1.14) | 1.2 (1.27) | 0.448 (0.83) | 6.27 (0.37) | 2.78 (1.11) | 1.07 (1.45) | 12.1 (2.59) | 0.85 (2.34) | 4.09 (1.87) | 1.23 |
| C | 36.3 | 13.9 | 0.948 | 0.541 | 17 | 2.49 | 0.737 | 4.67 | 0.363 | 2.19 | |
| Ada | 29 (0.80) | 13.8 (0.99) | 2.83 (2.98) | 4.82 (8.93) | 13.7 (0.81) | 2.8 (1.12) | 1.41 (1.91) | 7.93 (1.70) | 0.363 (1.00) | 9.75 (4.45) | 1.75 |
| Rust | 26.8 (0.74) | 2.31 (0.17) | 2.06 (2.17) | 0.479 (0.89) | 1.72 (0.10) | 1.89 (0.76) | 1.07 (1.45) | 3.12 (0.67) | 0.37 (1.02) | 0.806 (0.37) | 0.60 |
| Go | 26.7 (0.74) | 8.69 (0.62) | 3.54 (3.73) | 0.42 (0.78) | 18.7 (1.10) | 2.61 (1.05) | 1.4 (1.90) | 23 (4.92) | 0.461 (1.27) | 24.1 (11.02) | 1.70 |
| Node.js | 37.1 (1.02) | 16.2 (1.16) | 16.9 (17.79) | 3.22 (5.95) | 11.7 (0.69) | 3.04 (1.22) | 1.47 (2.00) | 74.6 (15.97) | 6.38 (17.56) | 3.05 (1.40) | 3.10 |
| Python 3 | 600 (16.55) | 510 (36.60) | 27 (28.51) | 0.92 (1.70) | 66.2 (3.90) | 245 (98.23) | 182 (247.34) | 141 (30.18) | 3.07 (8.44) | 9.09 (4.15) | 17.66 |

## Peak resident memory

In megabytes.

| | fannkuch-redux | mandelbrot | fasta | reverse-complement | binary-trees | n-body | spectral-norm | k-nucleotide | pidigits | regex-redux |
|---|---|---|---|---|---|---|---|---|---|---|
| main | 1.5 | 1.5 | 1.5 | 244.8 | 132.2 | 1.4 | 1.4 | 365.2 | 1.6 | 152.5 |
| C | 2.2 | 2.2 | 2.2 | 123.9 | 258.4 | 2.2 | 2.4 | 125.2 | 3.2 | 152.7 |
| Ada | 2.6 | 1.9 | 1.9 | 131.6 | 258.0 | 2.3 | 2.4 | 251.3 | 3.0 | 154.5 |
| Rust | 2.4 | 33.0 | 2.3 | 248.3 | 130.3 | 2.3 | 2.5 | 138.7 | 3.1 | 151.1 |
| Go | 9.2 | 36.2 | 3.7 | 248.3 | 399.7 | 5.7 | 7.8 | 544.2 | 6.2 | 368.5 |
| Node.js | 60.5 | 68.4 | 70.0 | 506.4 | 1229.7 | 62.4 | 62.8 | 735.3 | 187.1 | 874.1 |
| Python 3 | 11.5 | 11.8 | 11.7 | 134.0 | 268.5 | 11.9 | 12.7 | 490.3 | 12.3 | 433.6 |

## The image's allocated sections

In bytes.

| | fannkuch-redux | mandelbrot | fasta | reverse-complement | binary-trees | n-body | spectral-norm | k-nucleotide | pidigits | regex-redux |
|---|---|---|---|---|---|---|---|---|---|---|
| main | 33,118 | 48,423 | 23,904 | 49,820 | 49,178 | 64,736 | 88,553 | 124,773 | 137,652 | 376,780 |
| C | 4,770 | 3,092 | 4,896 | 4,223 | 4,789 | 4,162 | 5,216 | 11,322 | 4,616 | 7,193 |
| Ada | 450,011 | 276,282 | 344,233 | 353,468 | 380,570 | 393,830 | 379,892 | 660,249 | 274,878 | 739,165 |
| Rust | 481,992 | 482,668 | 394,311 | 485,188 | 502,012 | 414,535 | 510,104 | 453,969 | 388,284 | 1,892,368 |
| Go | 1,953,795 | 1,957,946 | 1,898,219 | 1,894,135 | 1,892,319 | 1,891,506 | 1,893,610 | 1,863,164 | 2,174,948 | 2,216,254 |

## The image's `.text`

In bytes.

| | fannkuch-redux | mandelbrot | fasta | reverse-complement | binary-trees | n-body | spectral-norm | k-nucleotide | pidigits | regex-redux |
|---|---|---|---|---|---|---|---|---|---|---|
| main | 30,885 | 45,596 | 21,360 | 47,068 | 46,236 | 61,242 | 84,764 | 120,668 | 134,684 | 339,740 |
| C | 1,718 | 745 | 1,628 | 1,276 | 1,969 | 1,563 | 2,561 | 8,132 | 863 | 1,962 |
| Ada | 261,609 | 156,713 | 195,113 | 202,985 | 224,105 | 232,489 | 222,953 | 410,217 | 155,113 | 469,545 |
| Rust | 349,038 | 350,030 | 288,110 | 351,454 | 363,390 | 303,726 | 370,590 | 331,438 | 283,070 | 1,057,486 |
| Go | 719,793 | 720,561 | 687,985 | 685,905 | 685,041 | 684,689 | 685,681 | 667,665 | 937,080 | 833,073 |

## Compile time

In seconds.

| | fannkuch-redux | mandelbrot | fasta | reverse-complement | binary-trees | n-body | spectral-norm | k-nucleotide | pidigits | regex-redux |
|---|---|---|---|---|---|---|---|---|---|---|
| main | 0.28 | 0.34 | 0.25 | 0.30 | 0.34 | 0.38 | 0.49 | 0.50 | 0.50 | 1.18 |
| C | 0.28 | 0.25 | 0.30 | 0.26 | 0.29 | 0.29 | 0.31 | 0.48 | 0.27 | 0.30 |
| Ada | 0.37 | 0.33 | 0.34 | 0.32 | 0.34 | 0.35 | 0.34 | 0.39 | 0.34 | 0.39 |
| Rust | — | — | 0.55 | — | — | 0.47 | — | — | 0.43 | — |
| Go | 0.21 | 0.18 | 0.17 | 0.18 | 0.18 | 0.17 | 0.19 | 0.17 | 1.33 | 0.19 |

## The game's programs

| | fannkuch-redux | mandelbrot | fasta | reverse-complement | binary-trees | n-body | spectral-norm | k-nucleotide | pidigits | regex-redux |
|---|---|---|---|---|---|---|---|---|---|---|
| C | #3 | #8 | #3 | #4 | #1 | #3 | #3 | #1 | #1 | #5 |
| Ada | #3 | #2 | #2 | #1 | #1 | #1 | #1 | #2 | #2 | #5 |
| Rust | #5 | #4 | #3 | #3 | #2 | #2 | #5 | #3 | #2 | #1 |
| Go | #3 | #1 | #1 | #1 | #6 | #3 | #4 | #8 | #3 | #1 |
| Node.js | #8 | #2 | #8 | #2 | #7 | #6 | #7 | #8 | #2 | #4 |
| Python 3 | #6 | #3 | #2 | #3 | #2 | #1 | #6 | #1 | #4 | #1 |
