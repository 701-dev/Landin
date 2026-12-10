# Benchmarks, performance size

Host: unknown, Linux 6.17.0-1031-nvidia; core 9; median of 5 runs (one when a run took over 60 s); load average 1.09 before and 1.08 after.

- base: refine dev (656faa73)
- C: gcc (GNAT-FSF-builds) 16.1.0 -pipe -Wall -O3 -fomit-frame-pointer -march=native

## Time

Seconds, and in brackets the multiple of C's time; the geometric mean is over the programs both ran.

| | pidigits 10,000 | geometric mean |
|---|---|---|
| base | 1.31 (3.76) | 3.76 |
| C | 0.349 | |

## Peak resident memory

In megabytes.

| | pidigits |
|---|---|
| base | 1.1 |
| C | 2.5 |

## The image's allocated sections

In bytes.

| | pidigits |
|---|---|
| base | 125,551 |
| C | 5,087 |

## The image's `.text`

In bytes.

| | pidigits |
|---|---|
| base | 122,908 |
| C | 1,016 |

## Compile time

In seconds.

| | pidigits |
|---|---|
| base | 0.54 |
| C | 0.17 |

## The game's programs

| | pidigits |
|---|---|
| C | #1 |
