# Benchmarks, performance size

Host: AMD EPYC-Milan Processor, Linux 6.12.118+deb13-cloud-amd64; core 3; median of 3 runs (one when a run took over 60 s); load average 1.00 before and 1.00 after.

- base: refine dev (295e257c)
- base-v1: refine dev (295e257c)
- C: gcc (GNAT-FSF-builds) 16.1.0 -pipe -Wall -O3 -fomit-frame-pointer -march=native

## Time

Seconds, and in brackets the multiple of C's time; the geometric mean is over the programs both ran.

| | pidigits 10,000 | geometric mean |
|---|---|---|
| base | 1.39 (4.08) | 4.08 |
| base-v1 | 1.41 (4.11) | 4.11 |
| C | 0.342 | |

## Peak resident memory

In megabytes.

| | pidigits |
|---|---|
| base | 1.7 |
| base-v1 | 1.6 |
| C | 3.3 |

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
| base | 0.56 |
| base-v1 | 0.56 |
| C | 0.24 |

## The game's programs

| | pidigits |
|---|---|
| C | #1 |
