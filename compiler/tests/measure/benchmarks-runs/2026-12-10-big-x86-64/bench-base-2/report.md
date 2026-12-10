# Benchmarks, performance size

Host: AMD EPYC-Milan Processor, Linux 6.12.118+deb13-cloud-amd64; core 3; median of 3 runs (one when a run took over 60 s); load average 0.93 before and 0.95 after.

- base: refine dev (295e257c)
- base-v1: refine dev (295e257c)
- C: gcc (GNAT-FSF-builds) 16.1.0 -pipe -Wall -O3 -fomit-frame-pointer -march=native

## Time

Seconds, and in brackets the multiple of C's time; the geometric mean is over the programs both ran.

| | pidigits 10,000 | geometric mean |
|---|---|---|
| base | 1.46 (4.09) | 4.09 |
| base-v1 | 1.46 (4.10) | 4.10 |
| C | 0.356 | |

## Peak resident memory

In megabytes.

| | pidigits |
|---|---|
| base | 1.5 |
| base-v1 | 1.5 |
| C | 3.1 |

## The image's allocated sections

In bytes.

| | pidigits |
|---|---|
| base | 136,208 |
| base-v1 | 131,560 |
| C | 4,490 |

## The image's `.text`

In bytes.

| | pidigits |
|---|---|
| base | 133,293 |
| base-v1 | 128,877 |
| C | 863 |

## Compile time

In seconds.

| | pidigits |
|---|---|
| base | 0.57 |
| base-v1 | 0.56 |
| C | 0.25 |

## The game's programs

| | pidigits |
|---|---|
| C | #1 |
