# Benchmarks, performance size

Host: AMD EPYC-Milan Processor, Linux 6.12.118+deb13-cloud-amd64; core 3; median of 3 runs (one when a run took over 60 s); load average 1.00 before and 0.93 after.

- mine: refine dev (006feb48)
- mine-v1: refine dev (006feb48)
- C: gcc (GNAT-FSF-builds) 16.1.0 -pipe -Wall -O3 -fomit-frame-pointer -march=native

## Time

Seconds, and in brackets the multiple of C's time; the geometric mean is over the programs both ran.

| | pidigits 10,000 | geometric mean |
|---|---|---|
| mine | 1.23 (3.58) | 3.58 |
| mine-v1 | 1.23 (3.59) | 3.59 |
| C | 0.342 | |

## Peak resident memory

In megabytes.

| | pidigits |
|---|---|
| mine | 1.5 |
| mine-v1 | 1.6 |
| C | 3.2 |

## The image's allocated sections

In bytes.

| | pidigits |
|---|---|
| mine | 140,944 |
| mine-v1 | 128,936 |
| C | 4,490 |

## The image's `.text`

In bytes.

| | pidigits |
|---|---|
| mine | 138,029 |
| mine-v1 | 126,253 |
| C | 863 |

## Compile time

In seconds.

| | pidigits |
|---|---|
| mine | 0.59 |
| mine-v1 | 0.56 |
| C | 0.25 |

## The game's programs

| | pidigits |
|---|---|
| C | #1 |
