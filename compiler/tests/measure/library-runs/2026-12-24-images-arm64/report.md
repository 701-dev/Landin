# The library's operations against their references

Written by `scripts/library_costs.py report`. A multiple is Landin's time for one operation over the reference's, on one core.

- unknown, Linux 6.17.0-1031-nvidia, core 9, 5 runs a side; refine dev (2d90b813), built from 2d90b81334a44c1a00854e1d68fb113b99f0a2d0

Geometric means of positive primary ratios by part

| part | unknown |
|---|---:|
| images | 3.77× |

| part | operation | stated size | Landin µs | reference | reference µs | × (unknown) |
|---|---|---|---:|---|---:|---:|
| images | `jpeg-decode-444@simd` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 125,880 | libjpeg-turbo with SIMD, JDCT_ISLOW, chroma replicated | 5,467 | 23.02 |
| images | `jpeg-decode-420@simd` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 85,319 | libjpeg-turbo with SIMD, JDCT_ISLOW, chroma replicated | 4,174 | 20.44 |
| images | `jpeg-encode-444@simd` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 136,589 | libjpeg-turbo with SIMD, the same tables | 8,000 | 17.07 |
| images | `jpeg-decode-420` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 85,319 | libjpeg-turbo without SIMD (JSIMD_FORCENONE=1), JDCT_ISLOW, chroma replicated | 6,279 | 13.59 |
| images | `jpeg-decode-444` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 125,880 | libjpeg-turbo without SIMD (JSIMD_FORCENONE=1), JDCT_ISLOW, chroma replicated | 9,329 | 13.49 |
| images | `jpeg-decode-444@stb` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 125,880 | stb_image stbi_load_from_memory, smooth upsampling | 11,527 | 10.92 |
| images | `jpeg-decode-420@stb` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 85,319 | stb_image stbi_load_from_memory, smooth upsampling | 9,095 | 9.38 |
| images | `jpeg-encode-444` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 136,589 | libjpeg-turbo without SIMD, JDCT_ISLOW, every quantizer 2, 4:4:4, standard tables | 14,848 | 9.20 |
| images | `png-decode-rgb@libpng` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 108,876 | libpng png_read_image | 18,300 | 5.95 |
| images | `png-decode-rgb` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 108,876 | libspng spng_decode_image SPNG_FMT_PNG | 18,569 | 5.86 |
| images | `png-decode-rgba@libpng` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 128,535 | libpng png_read_image | 22,062 | 5.83 |
| images | `png-decode-rgba` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 128,535 | libspng spng_decode_image SPNG_FMT_PNG | 22,488 | 5.72 |
| images | `png-decode-gray@libpng` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 38,847 | libpng png_read_image | 9,300 | 4.18 |
| images | `png-decode-rgba@stb` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 128,535 | stb_image stbi_load_from_memory | 31,828 | 4.04 |
| images | `png-decode-rgb@stb` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 108,876 | stb_image stbi_load_from_memory | 27,688 | 3.93 |
| images | `png-decode-gray` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 38,847 | libspng spng_decode_image SPNG_FMT_PNG | 10,012 | 3.88 |
| images | `png-decode-gray@stb` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 38,847 | stb_image stbi_load_from_memory | 12,030 | 3.23 |
| images | `jpeg-encode-444@stb` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 136,589 | stb_image_write quality 100 (every quantizer 1), 4:4:4 | 45,560 | 3.00 |
| images | `qoi-encode-rgb` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 21,761 | qoi.h qoi_encode | 7,830 | 2.78 |
| images | `qoi-encode-rgba` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 22,310 | qoi.h qoi_encode | 8,071 | 2.76 |
| images | `qoi-decode-rgba` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 9,295 | qoi.h qoi_decode | 4,819 | 1.93 |
| images | `png-encode-rgb` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 101,817 | libspng, filter none, zlib level 1 Z_FIXED | 54,509 | 1.87 |
| images | `png-encode-rgba@libpng` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 128,215 | libpng, filter none, zlib level 1 Z_FIXED | 68,670 | 1.87 |
| images | `png-encode-rgb@libpng` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 101,817 | libpng, filter none, zlib level 1 Z_FIXED | 54,590 | 1.87 |
| images | `png-encode-rgba` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 128,215 | libspng, filter none, zlib level 1 Z_FIXED | 68,958 | 1.86 |
| images | `qoi-decode-rgb` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 8,998 | qoi.h qoi_decode | 5,068 | 1.78 |
| images | `png-encode-gray@libpng` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 36,249 | libpng, filter none, zlib level 1 Z_FIXED | 22,104 | 1.64 |
| images | `png-encode-gray` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 36,249 | libspng, filter none, zlib level 1 Z_FIXED | 22,979 | 1.58 |
| images | `png-encode-rgba@stb` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 128,215 | stb_image_write, filter none, level 1 (its own deflate) | 156,119 | 0.82 |
| images | `png-encode-rgb@stb` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 101,817 | stb_image_write, filter none, level 1 (its own deflate) | 125,837 | 0.81 |
| images | `png-encode-gray@stb` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 36,249 | stb_image_write, filter none, level 1 (its own deflate) | 51,157 | 0.71 |

## What the system does a rep

On the first run: each operation's memory calls a rep, counted under strace in `OP R` less `OP 0`; its page faults a rep and the system's share of its processor time, from the timed runs' resource usage; Landin's and then the reference's.

| part | operation | mmap | munmap | mremap | faults | system | ref. mmap | ref. munmap | ref. brk | ref. faults | ref. system |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| images | `jpeg-decode-444@simd` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| images | `jpeg-decode-420@simd` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0 | 5% |
| images | `jpeg-encode-444@simd` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 11.3 | 0% |
| images | `jpeg-decode-420` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0 | 0% |
| images | `jpeg-decode-444` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| images | `jpeg-decode-444@stb` | 0 | 0 | 0 | 0 | 0% | 0 | 0.333 | 1.33 | 213 | 3% |
| images | `jpeg-decode-420@stb` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0.25 | 0% |
| images | `jpeg-encode-444` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 11.7 | 2% |
| images | `png-decode-rgb@libpng` | 0 | 0 | 0 | 0.333 | 0% | 0 | 0 | 0 | 0.333 | 0% |
| images | `png-decode-rgb` | 0 | 0 | 0 | 0.333 | 0% | 0 | 0 | 0 | 0.333 | 2% |
| images | `png-decode-rgba@libpng` | 0 | 0 | 0 | 0.333 | 0% | 0 | 0 | 0 | 0 | 0% |
| images | `png-decode-rgba` | 0 | 0 | 0 | 0.333 | 0% | 0 | 0 | 0 | 0 | 0% |
| images | `png-decode-gray@libpng` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| images | `png-decode-rgba@stb` | 0 | 0 | 0 | 0.333 | 0% | 0 | 0 | 1 | 245 | 2% |
| images | `png-decode-rgb@stb` | 0 | 0 | 0 | 0.333 | 0% | 0 | 0 | 1 | 182 | 1% |
| images | `png-decode-gray` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.125 | 0% |
| images | `png-decode-gray@stb` | 0 | 0 | 0 | 0 | 0% | 0.125 | 0.125 | 0.125 | 20 | 2% |
| images | `jpeg-encode-444@stb` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| images | `qoi-encode-rgb` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0.267 | 48.5 | 2% |
| images | `qoi-encode-rgba` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0.286 | 54 | 2% |
| images | `qoi-decode-rgba` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.031 | 0% |
| images | `png-encode-rgb` | 0 | 0 | 0 | 0.333 | 0% | 0 | 0 | 0 | 0 | 0% |
| images | `png-encode-rgba@libpng` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 1% |
| images | `png-encode-rgb@libpng` | 0 | 0 | 0 | 0.333 | 0% | 0 | 0 | 0 | 0 | 1% |
| images | `png-encode-rgba` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| images | `qoi-decode-rgb` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.062 | 0% |
| images | `png-encode-gray@libpng` | 0 | 0 | 0 | 0.111 | 0% | 0 | 0 | 0 | 0 | 0% |
| images | `png-encode-gray` | 0 | 0 | 0 | 0.111 | 0% | 0 | 0 | 16 | 515 | 2% |
| images | `png-encode-rgba@stb` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0.667 | 169 | 0% |
| images | `png-encode-rgb@stb` | 0 | 0 | 0 | 0.333 | 0% | 0 | 0 | 1 | 134 | 0% |
| images | `png-encode-gray@stb` | 0 | 0 | 0 | 0.111 | 0% | 0 | 0 | 36 | 1.43e+03 | 3% |
