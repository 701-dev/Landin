# Benchmarks, performance size

Host: unknown, Linux 6.17.0-1031-nvidia; core 9; median of 5 runs (one when a run took over 60 s); load average 1.08 before and 1.06 after.

- mine: refine dev (d5149014)
- C: gcc (GNAT-FSF-builds) 16.1.0 -pipe -Wall -O3 -fomit-frame-pointer -march=native

## Time

Seconds, and in brackets the multiple of C's time; the geometric mean is over the programs both ran.

| | pidigits 10,000 | geometric mean |
|---|---|---|
| mine | 1.34 (3.85) | 3.85 |
| C | 0.349 | |

## Peak resident memory

In megabytes.

| | pidigits |
|---|---|
| mine | 1.1 |
| C | 2.5 |

## The image's allocated sections

In bytes.

| | pidigits |
|---|---|
| mine | 128,931 |
| C | 5,087 |

## The image's `.text`

In bytes.

| | pidigits |
|---|---|
| mine | 126,288 |
| C | 1,016 |

## Compile time

In seconds.

| | pidigits |
|---|---|
| mine | 0.54 |
| C | 0.16 |

## The game's programs

| | pidigits |
|---|---|
| C | #1 |
