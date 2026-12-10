# Benchmarks, performance size

Host: AMD EPYC-Milan Processor, Linux 6.12.118+deb13-cloud-amd64; core 3; median of 3 runs (one when a run took over 60 s); load average 1.02 before and 1.00 after.

- base: refine dev (0d425081)
- base-v1: refine dev (0d425081)
- mine: refine dev (935b1a84)
- mine-v1: refine dev (935b1a84)
- C: gcc (GNAT-FSF-builds) 16.1.0 -pipe -Wall -O3 -fomit-frame-pointer -march=native

## Time

Seconds, and in brackets the multiple of C's time; the geometric mean is over the programs both ran.

| | fannkuch-redux 12 | mandelbrot 16,000 | fasta 25,000,000 | reverse-complement, fasta 25,000,000's output | binary-trees 21 | n-body 50,000,000 | spectral-norm 5,500 | k-nucleotide, fasta 25,000,000's output | pidigits 10,000 | regex-redux, fasta 5,000,000's output | geometric mean |
|---|---|---|---|---|---|---|---|---|---|---|---|
| base | 36 (0.98) | 16.3 (1.14) | 1.22 (1.25) | 0.457 (0.84) | 6.63 (0.44) | 2.91 (1.11) | 1.46 (1.89) | 15 (3.20) | 1.52 (4.01) | 4.3 (1.92) | 1.39 |
| base-v1 | 35.2 (0.96) | 16.4 (1.14) | 1.22 (1.25) | 0.457 (0.84) | 6.62 (0.44) | 2.9 (1.10) | 1.48 (1.92) | 15 (3.20) | 1.53 (4.04) | 4.28 (1.91) | 1.39 |
| mine | 35.4 (0.96) | 16.4 (1.14) | 1.22 (1.25) | 0.456 (0.84) | 6.63 (0.44) | 2.93 (1.12) | 1.49 (1.93) | 15.1 (3.22) | 1.51 (3.98) | 4.32 (1.93) | 1.39 |
| mine-v1 | 36.5 (0.99) | 16.4 (1.14) | 1.22 (1.26) | 0.468 (0.86) | 6.57 (0.44) | 2.88 (1.10) | 1.49 (1.93) | 14.8 (3.16) | 1.51 (3.99) | 4.23 (1.89) | 1.39 |
| C | 36.7 | 14.4 | 0.971 | 0.545 | 15.1 | 2.63 | 0.771 | 4.69 | 0.379 | 2.24 | |

## Peak resident memory

In megabytes.

| | fannkuch-redux | mandelbrot | fasta | reverse-complement | binary-trees | n-body | spectral-norm | k-nucleotide | pidigits | regex-redux |
|---|---|---|---|---|---|---|---|---|---|---|
| base | 1.5 | 1.6 | 1.5 | 244.0 | 130.2 | 1.6 | 1.6 | 365.1 | 1.5 | 151.7 |
| base-v1 | 1.5 | 1.5 | 1.5 | 244.3 | 130.2 | 1.5 | 1.6 | 364.7 | 1.5 | 151.1 |
| mine | 1.5 | 1.6 | 1.5 | 244.8 | 132.2 | 1.5 | 1.5 | 365.0 | 1.6 | 151.1 |
| mine-v1 | 1.7 | 1.5 | 1.5 | 244.1 | 132.2 | 1.6 | 1.6 | 363.9 | 1.6 | 151.9 |
| C | 2.2 | 2.2 | 2.2 | 123.8 | 258.4 | 2.2 | 2.4 | 125.3 | 3.1 | 152.8 |

## The image's allocated sections

In bytes.

| | fannkuch-redux | mandelbrot | fasta | reverse-complement | binary-trees | n-body | spectral-norm | k-nucleotide | pidigits | regex-redux |
|---|---|---|---|---|---|---|---|---|---|---|
| base | 36,953 | 50,275 | 27,632 | 49,675 | 51,382 | 67,676 | 88,867 | 121,149 | 136,208 | 367,035 |
| base-v1 | 32,945 | 46,267 | 23,620 | 45,667 | 47,370 | 63,860 | 84,987 | 117,269 | 131,560 | 363,087 |
| mine | 36,953 | 53,899 | 27,632 | 54,323 | 55,006 | 67,676 | 95,115 | 125,797 | 142,456 | 371,683 |
| mine-v1 | 32,945 | 49,891 | 23,620 | 50,315 | 50,994 | 63,860 | 91,235 | 121,917 | 137,808 | 367,735 |
| C | 4,770 | 3,092 | 4,896 | 4,223 | 4,789 | 4,162 | 5,216 | 11,322 | 4,490 | 7,067 |

## The image's `.text`

In bytes.

| | fannkuch-redux | mandelbrot | fasta | reverse-complement | binary-trees | n-body | spectral-norm | k-nucleotide | pidigits | regex-redux |
|---|---|---|---|---|---|---|---|---|---|---|
| base | 34,605 | 47,533 | 25,005 | 47,027 | 48,493 | 64,109 | 85,165 | 117,171 | 133,293 | 330,099 |
| base-v1 | 30,829 | 43,757 | 21,229 | 43,251 | 44,717 | 60,525 | 81,517 | 113,523 | 128,877 | 326,387 |
| mine | 34,605 | 50,989 | 25,005 | 51,507 | 51,949 | 64,109 | 91,245 | 121,651 | 139,373 | 334,579 |
| mine-v1 | 30,829 | 47,213 | 21,229 | 47,731 | 48,173 | 60,525 | 87,597 | 118,003 | 134,957 | 330,867 |
| C | 1,718 | 745 | 1,628 | 1,276 | 1,969 | 1,563 | 2,561 | 8,132 | 863 | 1,962 |

## Compile time

In seconds.

| | fannkuch-redux | mandelbrot | fasta | reverse-complement | binary-trees | n-body | spectral-norm | k-nucleotide | pidigits | regex-redux |
|---|---|---|---|---|---|---|---|---|---|---|
| base | 0.33 | 0.38 | 0.26 | 0.35 | 0.39 | 0.44 | 0.52 | 0.57 | 0.57 | 1.44 |
| base-v1 | 0.29 | 0.39 | 0.26 | 0.34 | 0.39 | 0.43 | 0.52 | 0.56 | 0.55 | 1.43 |
| mine | 0.32 | 0.40 | 0.26 | 0.36 | 0.42 | 0.44 | 0.53 | 0.58 | 0.59 | 1.45 |
| mine-v1 | 0.32 | 0.38 | 0.26 | 0.36 | 0.39 | 0.44 | 0.54 | 0.57 | 0.56 | 1.44 |
| C | 0.26 | 0.22 | 0.26 | 0.23 | 0.25 | 0.26 | 0.27 | 0.44 | 0.23 | 0.26 |

## The game's programs

| | fannkuch-redux | mandelbrot | fasta | reverse-complement | binary-trees | n-body | spectral-norm | k-nucleotide | pidigits | regex-redux |
|---|---|---|---|---|---|---|---|---|---|---|
| C | #3 | #8 | #3 | #4 | #1 | #3 | #3 | #1 | #1 | #5 |
