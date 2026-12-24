# The library's operations against their references

Written by `scripts/library_costs.py report`. A multiple is Landin's time for one operation over the reference's, on one core.

- unknown, Linux 6.17.0-1031-nvidia, core 9, 5 runs a side; refine dev (ab1f3c88), built from ab1f3c887d1c9e348e400d8339174a5ec8cd3306

Geometric means of positive primary ratios by part

| part | unknown |
|---|---:|
| images | 3.76× |

| part | operation | stated size | Landin µs | reference | reference µs | × (unknown) |
|---|---|---|---:|---|---:|---:|
| images | `jpeg-decode-444@simd` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 127,001 | libjpeg-turbo with SIMD, JDCT_ISLOW, chroma replicated | 5,340 | 23.78 |
| images | `jpeg-decode-420@simd` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 85,582 | libjpeg-turbo with SIMD, JDCT_ISLOW, chroma replicated | 4,084 | 20.95 |
| images | `jpeg-encode-444@simd` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 137,220 | libjpeg-turbo with SIMD, the same tables | 8,215 | 16.70 |
| images | `jpeg-decode-444` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 127,001 | libjpeg-turbo without SIMD (JSIMD_FORCENONE=1), JDCT_ISLOW, chroma replicated | 9,221 | 13.77 |
| images | `jpeg-decode-420` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 85,582 | libjpeg-turbo without SIMD (JSIMD_FORCENONE=1), JDCT_ISLOW, chroma replicated | 6,298 | 13.59 |
| images | `jpeg-decode-444@stb` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 127,001 | stb_image stbi_load_from_memory, smooth upsampling | 11,355 | 11.18 |
| images | `jpeg-decode-420@stb` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 85,582 | stb_image stbi_load_from_memory, smooth upsampling | 8,860 | 9.66 |
| images | `jpeg-encode-444` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 137,220 | libjpeg-turbo without SIMD, JDCT_ISLOW, every quantizer 2, 4:4:4, standard tables | 15,053 | 9.12 |
| images | `png-decode-rgb` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 109,098 | libspng spng_decode_image SPNG_FMT_PNG | 18,519 | 5.89 |
| images | `png-decode-rgb@libpng` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 109,098 | libpng png_read_image | 18,674 | 5.84 |
| images | `png-decode-rgba` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 128,811 | libspng spng_decode_image SPNG_FMT_PNG | 22,218 | 5.80 |
| images | `png-decode-rgba@libpng` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 128,811 | libpng png_read_image | 22,559 | 5.71 |
| images | `png-decode-gray@libpng` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 38,780 | libpng png_read_image | 9,255 | 4.19 |
| images | `png-decode-rgba@stb` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 128,811 | stb_image stbi_load_from_memory | 32,201 | 4.00 |
| images | `png-decode-gray` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 38,780 | libspng spng_decode_image SPNG_FMT_PNG | 9,763 | 3.97 |
| images | `png-decode-rgb@stb` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 109,098 | stb_image stbi_load_from_memory | 27,657 | 3.94 |
| images | `png-decode-gray@stb` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 38,780 | stb_image stbi_load_from_memory | 12,087 | 3.21 |
| images | `jpeg-encode-444@stb` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 137,220 | stb_image_write quality 100 (every quantizer 1), 4:4:4 | 45,322 | 3.03 |
| images | `qoi-encode-rgb` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 21,538 | qoi.h qoi_encode | 7,956 | 2.71 |
| images | `qoi-encode-rgba` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 22,125 | qoi.h qoi_encode | 8,291 | 2.67 |
| images | `qoi-decode-rgba` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 9,339 | qoi.h qoi_decode | 4,904 | 1.90 |
| images | `png-encode-rgba@libpng` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 128,507 | libpng, filter none, zlib level 1 Z_FIXED | 68,787 | 1.87 |
| images | `png-encode-rgb@libpng` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 102,682 | libpng, filter none, zlib level 1 Z_FIXED | 54,996 | 1.87 |
| images | `png-encode-rgb` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 102,682 | libspng, filter none, zlib level 1 Z_FIXED | 55,021 | 1.87 |
| images | `png-encode-rgba` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 128,507 | libspng, filter none, zlib level 1 Z_FIXED | 69,158 | 1.86 |
| images | `qoi-decode-rgb` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 9,028 | qoi.h qoi_decode | 5,096 | 1.77 |
| images | `png-encode-gray@libpng` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 35,722 | libpng, filter none, zlib level 1 Z_FIXED | 22,134 | 1.61 |
| images | `png-encode-gray` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 35,722 | libspng, filter none, zlib level 1 Z_FIXED | 22,893 | 1.56 |
| images | `png-encode-rgb@stb` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 102,682 | stb_image_write, filter none, level 1 (its own deflate) | 124,590 | 0.82 |
| images | `png-encode-rgba@stb` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 128,507 | stb_image_write, filter none, level 1 (its own deflate) | 156,416 | 0.82 |
| images | `png-encode-gray@stb` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 35,722 | stb_image_write, filter none, level 1 (its own deflate) | 51,198 | 0.70 |

## What the system does a rep

On the first run: each operation's memory calls a rep, counted under strace in `OP R` less `OP 0`; its page faults a rep and the system's share of its processor time, from the timed runs' resource usage; Landin's and then the reference's.

| part | operation | mmap | munmap | mremap | faults | system | ref. mmap | ref. munmap | ref. brk | ref. faults | ref. system |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| images | `jpeg-decode-444@simd` | 0 | 0 | 0 | 0.333 | 1% | 0 | 0 | 0 | 0 | 0% |
| images | `jpeg-decode-420@simd` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| images | `jpeg-encode-444@simd` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 88.7 | 8% |
| images | `jpeg-decode-444` | 0 | 0 | 0 | 0.333 | 1% | 0 | 0 | 0 | 0 | 0% |
| images | `jpeg-decode-420` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 3% |
| images | `jpeg-decode-444@stb` | 0 | 0 | 0 | 0.333 | 1% | 0 | 0 | 1.33 | 213 | 0% |
| images | `jpeg-decode-420@stb` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 2% |
| images | `jpeg-encode-444` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 89.3 | 4% |
| images | `png-decode-rgb` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 1% |
| images | `png-decode-rgb@libpng` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| images | `png-decode-rgba` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| images | `png-decode-rgba@libpng` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 1% |
| images | `png-decode-gray@libpng` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| images | `png-decode-rgba@stb` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 1 | 245 | 2% |
| images | `png-decode-gray` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.125 | 0% |
| images | `png-decode-rgb@stb` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 1 | 181 | 1% |
| images | `png-decode-gray@stb` | 0 | 0 | 0 | 0 | 0% | 0.125 | 0.125 | 0.125 | 20.4 | 0% |
| images | `jpeg-encode-444@stb` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 73.7 | 2% |
| images | `qoi-encode-rgb` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0.267 | 48.6 | 1% |
| images | `qoi-encode-rgba` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0.286 | 53.9 | 2% |
| images | `qoi-decode-rgba` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 1% |
| images | `png-encode-rgba@libpng` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 234 | 0% |
| images | `png-encode-rgb@libpng` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 26.3 | 1% |
| images | `png-encode-rgb` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 310 | 2% |
| images | `png-encode-rgba` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 273 | 1% |
| images | `qoi-decode-rgb` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.034 | 1% |
| images | `png-encode-gray@libpng` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 15.9 | 0% |
| images | `png-encode-gray` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 16 | 554 | 2% |
| images | `png-encode-rgb@stb` | 0 | 0 | 0 | 0 | 1% | 0 | 0.333 | 1 | 292 | 0% |
| images | `png-encode-rgba@stb` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0.5 | 378 | 0% |
| images | `png-encode-gray@stb` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 36 | 1.47e+03 | 3% |
