# Benchmarks, performance size

Host: unknown, Linux 6.17.0-1031-nvidia; core 9; median of 3 runs (one when a run took over 60 s); load average 0.94 before and 1.00 after.

- base: refine dev (6e547e17)
- mine: refine dev (9f2845c6)
- C: gcc (GNAT-FSF-builds) 16.1.0 -pipe -Wall -O3 -fomit-frame-pointer -march=native

## Time

Seconds, and in brackets the multiple of C's time; the geometric mean is over the programs both ran.

| | fannkuch-redux 12 | mandelbrot 16,000 | fasta 25,000,000 | reverse-complement, fasta 25,000,000's output | binary-trees 21 | n-body 50,000,000 | spectral-norm 5,500 | k-nucleotide, fasta 25,000,000's output | pidigits 10,000 | regex-redux, fasta 5,000,000's output | geometric mean |
|---|---|---|---|---|---|---|---|---|---|---|---|
| base | 18.9 (0.82) | 10.4 (1.13) | 1.26 (1.77) | 0.486 (0.89) | 6.96 (1.24) | 1.96 (1.32) | 0.764 (1.23) | 14 (4.47) | 1.31 (3.76) | 3.4 (0.30) | 1.31 |
| mine | 18.9 (0.82) | 10.4 (1.13) | 1.26 (1.77) | 0.755 (1.39) | 6.93 (1.24) | 1.96 (1.32) | 0.764 (1.23) | 14.1 (4.50) | 1.3 (3.74) | 3.4 (0.30) | 1.37 |
| C | 23.2 | 9.21 | 0.71 | 0.543 | 5.59 | 1.48 | 0.623 | 3.14 | 0.349 | 11.3 | |

## Peak resident memory

In megabytes.

| | fannkuch-redux | mandelbrot | fasta | reverse-complement | binary-trees | n-body | spectral-norm | k-nucleotide | pidigits | regex-redux |
|---|---|---|---|---|---|---|---|---|---|---|
| base | 1.1 | 1.1 | 1.1 | 243.0 | 128.1 | 1.1 | 1.1 | 362.2 | 1.1 | 148.2 |
| mine | 1.1 | 1.1 | 1.1 | 243.0 | 128.1 | 1.1 | 1.1 | 362.2 | 1.1 | 148.2 |
| C | 1.5 | 1.5 | 1.5 | 123.2 | 257.8 | 1.5 | 1.6 | 124.5 | 2.5 | 148.4 |

## The image's allocated sections

In bytes.

| | fannkuch-redux | mandelbrot | fasta | reverse-complement | binary-trees | n-body | spectral-norm | k-nucleotide | pidigits | regex-redux |
|---|---|---|---|---|---|---|---|---|---|---|
| base | 33,144 | 46,474 | 23,795 | 47,028 | 47,221 | 62,471 | 83,930 | 119,818 | 125,551 | 369,392 |
| mine | 33,144 | 49,966 | 23,795 | 51,224 | 50,713 | 62,471 | 89,726 | 124,046 | 131,347 | 373,556 |
| C | 5,007 | 3,329 | 5,216 | 4,675 | 4,865 | 4,383 | 5,261 | 10,347 | 5,087 | 7,292 |

## The image's `.text`

In bytes.

| | fannkuch-redux | mandelbrot | fasta | reverse-complement | binary-trees | n-body | spectral-norm | k-nucleotide | pidigits | regex-redux |
|---|---|---|---|---|---|---|---|---|---|---|
| base | 31,076 | 44,036 | 21,460 | 44,652 | 44,608 | 59,472 | 80,484 | 116,120 | 122,908 | 332,708 |
| mine | 31,076 | 47,360 | 21,460 | 48,680 | 47,932 | 59,472 | 86,112 | 120,180 | 128,536 | 336,704 |
| C | 1,512 | 676 | 1,708 | 1,168 | 1,796 | 1,548 | 2,460 | 6,808 | 1,016 | 1,588 |

## Compile time

In seconds.

| | fannkuch-redux | mandelbrot | fasta | reverse-complement | binary-trees | n-body | spectral-norm | k-nucleotide | pidigits | regex-redux |
|---|---|---|---|---|---|---|---|---|---|---|
| base | 0.25 | 0.32 | 0.23 | 0.31 | 0.34 | 0.38 | 0.50 | 0.52 | 0.52 | 1.40 |
| mine | 0.25 | 0.33 | 0.23 | 0.30 | 0.36 | 0.38 | 0.49 | 0.52 | 0.51 | 1.41 |
| C | 0.17 | 0.16 | 0.20 | 0.14 | 0.19 | 0.19 | 0.17 | 0.30 | 0.20 | 0.16 |

## The game's programs

| | fannkuch-redux | mandelbrot | fasta | reverse-complement | binary-trees | n-body | spectral-norm | k-nucleotide | pidigits | regex-redux |
|---|---|---|---|---|---|---|---|---|---|---|
| C | #3 | #8 | #3 | #4 | #1 | #3 | #3 | #1 | #1 | #5 |
