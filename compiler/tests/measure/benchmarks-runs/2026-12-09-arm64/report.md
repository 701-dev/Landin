# Benchmarks, performance size

Host: unknown, Linux 6.17.0-1031-nvidia; core 9; median of 3 runs (one when a run took over 60 s); load average 3.21 before and 1.48 after.

- base: refine dev (1ecb914d)
- mine: refine dev (c17b32a8)
- C: gcc (GNAT-FSF-builds) 16.1.0 -pipe -Wall -O3 -fomit-frame-pointer -march=native

## Time

Seconds, and in brackets the multiple of C's time; the geometric mean is over the programs both ran.

| | pidigits 10,000 | regex-redux, fasta 5,000,000's output | geometric mean |
|---|---|---|---|
| base | 2.08 (5.95) | 3.39 (0.30) | 1.34 |
| mine | 1.31 (3.76) | 3.4 (0.30) | 1.07 |
| C | 0.349 | 11.2 | |

## Peak resident memory

In megabytes.

| | pidigits | regex-redux |
|---|---|---|
| base | 1.1 | 148.2 |
| mine | 1.1 | 148.2 |
| C | 2.4 | 148.4 |

## The image's allocated sections

In bytes.

| | pidigits | regex-redux |
|---|---|---|
| base | 119,895 | 368,584 |
| mine | 125,551 | 369,392 |
| C | 5,087 | 7,292 |

## The image's `.text`

In bytes.

| | pidigits | regex-redux |
|---|---|---|
| base | 117,276 | 331,988 |
| mine | 122,908 | 332,708 |
| C | 1,016 | 1,588 |

## Compile time

In seconds.

| | pidigits | regex-redux |
|---|---|---|
| base | 0.51 | 1.42 |
| mine | 0.53 | 1.47 |
| C | 0.15 | 0.19 |

## The game's programs

| | pidigits | regex-redux |
|---|---|---|
| C | #1 | #5 |
