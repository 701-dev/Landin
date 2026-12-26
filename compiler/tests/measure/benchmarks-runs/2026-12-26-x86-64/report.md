# Benchmarks, performance size

Host: AMD EPYC-Milan Processor, Linux 6.12.122+deb13-cloud-amd64; core 3; median of 3 runs (one when a run took over 60 s); load average 1.11 before and 1.89 after.

- main: refine dev (bc7c36e0)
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
| main | 37 (1.01) | 16.1 (1.14) | 1.14 (1.27) | 0.452 (0.84) | 6.43 (0.50) | 2.89 (1.09) | 1.07 (1.38) | 12.2 (2.54) | 0.89 (2.35) | 4.05 (1.77) | 1.26 |
| C | 36.7 | 14.1 | 0.894 | 0.538 | 13 | 2.65 | 0.773 | 4.83 | 0.379 | 2.28 | |
| Ada | 29.7 (0.81) | 14.2 (1.01) | 2.84 (3.18) | 3.82 (7.09) | 10.6 (0.82) | 3 (1.13) | 1.48 (1.92) | 6.94 (1.44) | 0.38 (1.00) | 9.93 (4.35) | 1.70 |
| Rust | 27.6 (0.75) | 2.37 (0.17) | 2 (2.24) | 0.456 (0.85) | 1.81 (0.14) | 2.02 (0.76) | 1.12 (1.44) | 3.02 (0.63) | 0.383 (1.01) | 0.833 (0.37) | 0.62 |
| Go | 27.5 (0.75) | 8.91 (0.63) | 3.42 (3.83) | 0.386 (0.72) | 17.7 (1.36) | 2.74 (1.03) | 1.49 (1.93) | 23.1 (4.78) | 0.491 (1.30) | 24.9 (10.91) | 1.73 |
| Node.js | 38.1 (1.04) | 16.5 (1.17) | failed: returned 134 | 3.28 (6.09) | 18.3 (1.41) | 3.19 (1.20) | 1.53 (1.98) | 60.8 (12.61) | 6.65 (17.54) | 3.22 (1.41) | 2.71 |
| Python 3 | 606 (16.50) | 515 (36.58) | 27.1 (30.25) | 0.91 (1.69) | 60.6 (4.67) | 246 (92.68) | 189 (244.84) | 135 (28.07) | 3.2 (8.45) | 9.43 (4.13) | 17.81 |

## Peak resident memory

In megabytes.

| | fannkuch-redux | mandelbrot | fasta | reverse-complement | binary-trees | n-body | spectral-norm | k-nucleotide | pidigits | regex-redux |
|---|---|---|---|---|---|---|---|---|---|---|
| main | 1.5 | 1.5 | 1.6 | 244.6 | 132.2 | 1.5 | 1.5 | 365.5 | 1.5 | 152.5 |
| C | 2.2 | 2.2 | 2.2 | 123.8 | 258.4 | 2.2 | 2.4 | 125.2 | 3.1 | 151.7 |
| Ada | 2.5 | 1.8 | 1.9 | 131.6 | 258.0 | 2.4 | 2.5 | 251.3 | 3.0 | 154.5 |
| Rust | 2.4 | 33.0 | 2.3 | 248.3 | 130.2 | 2.3 | 2.5 | 135.2 | 3.1 | 151.1 |
| Go | 9.3 | 35.5 | 3.7 | 248.4 | 399.2 | 3.7 | 7.8 | 566.0 | 8.2 | 322.4 |
| Node.js | 60.5 | 68.0 | — | 412.0 | 1177.0 | 62.6 | 62.5 | 736.3 | 187.7 | 874.1 |
| Python 3 | 12.5 | 11.8 | 11.8 | 134.0 | 268.3 | 12.9 | 12.7 | 490.4 | 12.3 | 433.4 |

## The image's allocated sections

In bytes.

| | fannkuch-redux | mandelbrot | fasta | reverse-complement | binary-trees | n-body | spectral-norm | k-nucleotide | pidigits | regex-redux |
|---|---|---|---|---|---|---|---|---|---|---|
| main | 33,118 | 48,415 | 23,744 | 49,900 | 49,154 | 64,627 | 88,481 | 123,501 | 138,380 | 420,581 |
| C | 4,770 | 3,092 | 4,896 | 4,223 | 4,789 | 4,162 | 5,216 | 11,322 | 4,616 | 7,193 |
| Ada | 450,011 | 276,282 | 344,233 | 353,468 | 380,570 | 393,830 | 379,892 | 660,249 | 274,878 | 739,165 |
| Rust | 481,992 | 482,668 | 394,311 | 485,188 | 502,012 | 414,535 | 510,104 | 453,969 | 388,284 | 1,892,368 |
| Go | 1,953,795 | 1,957,946 | 1,898,219 | 1,894,135 | 1,892,319 | 1,891,506 | 1,893,610 | 1,863,164 | 2,174,948 | 2,216,254 |

## The image's `.text`

In bytes.

| | fannkuch-redux | mandelbrot | fasta | reverse-complement | binary-trees | n-body | spectral-norm | k-nucleotide | pidigits | regex-redux |
|---|---|---|---|---|---|---|---|---|---|---|
| main | 30,885 | 45,716 | 21,232 | 47,252 | 46,356 | 61,165 | 84,820 | 119,572 | 135,508 | 355,924 |
| C | 1,718 | 745 | 1,628 | 1,276 | 1,969 | 1,563 | 2,561 | 8,132 | 863 | 1,962 |
| Ada | 261,609 | 156,713 | 195,113 | 202,985 | 224,105 | 232,489 | 222,953 | 410,217 | 155,113 | 469,545 |
| Rust | 349,038 | 350,030 | 288,110 | 351,454 | 363,390 | 303,726 | 370,590 | 331,438 | 283,070 | 1,057,486 |
| Go | 719,793 | 720,561 | 687,985 | 685,905 | 685,041 | 684,689 | 685,681 | 667,665 | 937,080 | 833,073 |

## Compile time

In seconds.

| | fannkuch-redux | mandelbrot | fasta | reverse-complement | binary-trees | n-body | spectral-norm | k-nucleotide | pidigits | regex-redux |
|---|---|---|---|---|---|---|---|---|---|---|
| main | 0.27 | 0.32 | 0.26 | 0.31 | 0.33 | 0.39 | 0.48 | 0.49 | 0.49 | 1.20 |
| C | 0.27 | 0.26 | 0.30 | 0.27 | 0.29 | 0.30 | 0.32 | 0.51 | 0.28 | 0.30 |
| Ada | 0.36 | 0.32 | 0.34 | 0.35 | 0.35 | 0.36 | 0.35 | 0.38 | 0.34 | 0.39 |
| Rust | — | — | 0.56 | — | — | 0.47 | — | — | 0.43 | — |
| Go | 0.17 | 0.17 | 0.17 | 0.17 | 0.18 | 0.18 | 0.17 | 0.17 | 1.41 | 0.18 |

## The game's programs

| | fannkuch-redux | mandelbrot | fasta | reverse-complement | binary-trees | n-body | spectral-norm | k-nucleotide | pidigits | regex-redux |
|---|---|---|---|---|---|---|---|---|---|---|
| C | #3 | #8 | #3 | #4 | #1 | #3 | #3 | #1 | #1 | #5 |
| Ada | #3 | #2 | #2 | #1 | #1 | #1 | #1 | #2 | #2 | #5 |
| Rust | #5 | #4 | #3 | #3 | #2 | #2 | #5 | #3 | #2 | #1 |
| Go | #3 | #1 | #1 | #1 | #6 | #3 | #4 | #8 | #3 | #1 |
| Node.js | #8 | #2 | #8 | #2 | #7 | #6 | #7 | #8 | #2 | #4 |
| Python 3 | #6 | #3 | #2 | #3 | #2 | #1 | #6 | #1 | #4 | #1 |
