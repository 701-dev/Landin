# Benchmarks, performance size

Host: unknown, Linux 6.17.0-1031-nvidia; core 9; median of 9 runs (one when a run took over 60 s); load average 0.95 before and 1.18 after.

- base: refine dev (6e547e17)
- mine: refine dev (9f2845c6)
- C: gcc (GNAT-FSF-builds) 16.1.0 -pipe -Wall -O3 -fomit-frame-pointer -march=native

## Time

Seconds, and in brackets the multiple of C's time; the geometric mean is over the programs both ran.

| | reverse-complement, fasta 25,000,000's output | geometric mean |
|---|---|---|
| base | 0.517 (0.87) | 0.87 |
| mine | 0.498 (0.84) | 0.84 |
| C | 0.593 | |

## Peak resident memory

In megabytes.

| | reverse-complement |
|---|---|
| base | 243.0 |
| mine | 243.0 |
| C | 123.2 |

## The image's allocated sections

In bytes.

| | reverse-complement |
|---|---|
| base | 47,028 |
| mine | 51,224 |
| C | 4,675 |

## The image's `.text`

In bytes.

| | reverse-complement |
|---|---|
| base | 44,652 |
| mine | 48,680 |
| C | 1,168 |

## Compile time

In seconds.

| | reverse-complement |
|---|---|
| base | 0.32 |
| mine | 0.31 |
| C | 0.19 |

## The game's programs

| | reverse-complement |
|---|---|
| C | #4 |
