# Benchmarks, performance size

Host: AMD EPYC-Milan Processor, Linux 6.12.118+deb13-cloud-amd64; core 3; median of 3 runs (one when a run took over 60 s); load average 3.31 before and 1.30 after.

- base: refine dev (662b8fc3)
- base-v1: refine dev (662b8fc3)
- mine: refine dev (d6884ab6)
- mine-v1: refine dev (d6884ab6)
- C: gcc (GNAT-FSF-builds) 16.1.0 -pipe -Wall -O3 -fomit-frame-pointer -march=native

## Time

Seconds, and in brackets the multiple of C's time; the geometric mean is over the programs both ran.

| | pidigits 10,000 | regex-redux, fasta 5,000,000's output | geometric mean |
|---|---|---|---|
| base | 1.96 (5.69) | 4 (1.91) | 3.29 |
| base-v1 | 2.13 (6.18) | 4.01 (1.91) | 3.44 |
| mine | 1.41 (4.09) | 4.05 (1.93) | 2.81 |
| mine-v1 | 1.41 (4.09) | 4.04 (1.92) | 2.81 |
| C | 0.344 | 2.1 | |

## Peak resident memory

In megabytes.

| | pidigits | regex-redux |
|---|---|---|
| base | 1.5 | 152.4 |
| base-v1 | 1.4 | 151.1 |
| mine | 1.5 | 151.3 |
| mine-v1 | 1.5 | 151.9 |
| C | 3.2 | 152.7 |

## The image's allocated sections

In bytes.

| | pidigits | regex-redux |
|---|---|---|
| base | 130,552 | 364,387 |
| base-v1 | 126,032 | 360,439 |
| mine | 136,208 | 367,035 |
| mine-v1 | 131,560 | 363,087 |
| C | 4,490 | 7,067 |

## The image's `.text`

In bytes.

| | pidigits | regex-redux |
|---|---|---|
| base | 127,661 | 327,539 |
| base-v1 | 123,373 | 323,827 |
| mine | 133,293 | 330,099 |
| mine-v1 | 128,877 | 326,387 |
| C | 863 | 1,962 |

## Compile time

In seconds.

| | pidigits | regex-redux |
|---|---|---|
| base | 0.53 | 1.39 |
| base-v1 | 0.52 | 1.38 |
| mine | 0.55 | 1.38 |
| mine-v1 | 0.54 | 1.38 |
| C | 0.21 | 0.24 |

## The game's programs

| | pidigits | regex-redux |
|---|---|---|
| C | #1 | #5 |
