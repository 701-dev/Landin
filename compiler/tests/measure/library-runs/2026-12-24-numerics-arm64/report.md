# The library's operations against their references

Written by `scripts/library_costs.py report`. A multiple is Landin's time for one operation over the reference's, on one core.

- unknown, Linux 6.17.0-1031-nvidia, core 9, 5 runs a side; refine dev (9ab35873), built from 9ab358730fc94545aa3e9ea44c030a0f04a3db0b

Geometric means of positive primary ratios by part

| part | unknown |
|---|---:|
| numerics | 9.98× |

| part | operation | stated size | Landin µs | reference | reference µs | × (unknown) |
|---|---|---|---:|---|---:|---:|
| numerics | `u128-divide` | 1,000,000 quotients of u128 by a u128 divisor | 1,125,520 | unsigned __int128 division (__udivti3), GCC | 6,009 | 187.30 |
| numerics | `u128-divide@clang` | 1,000,000 quotients of u128 by a u128 divisor | 1,125,520 | unsigned __int128 division (__udivti3), Clang | 7,073 | 159.12 |
| numerics | `u128-modulo@clang` | 1,000,000 remainders of u128 by a u128 divisor | 1,126,684 | unsigned __int128 remainder (__umodti3), Clang | 7,778 | 144.85 |
| numerics | `u128-modulo` | 1,000,000 remainders of u128 by a u128 divisor | 1,126,684 | unsigned __int128 remainder (__umodti3), GCC | 8,111 | 138.90 |
| numerics | `i128-divide@clang` | 1,000,000 quotients of i128 by an i128 divisor | 1,132,550 | __int128 division (__divti3), Clang | 8,805 | 128.62 |
| numerics | `i128-divide` | 1,000,000 quotients of i128 by an i128 divisor | 1,132,550 | __int128 division (__divti3), GCC | 9,452 | 119.82 |
| numerics | `i128-modulo` | 1,000,000 remainders of i128 by an i128 divisor | 1,130,752 | __int128 remainder (__modti3), GCC | 10,444 | 108.27 |
| numerics | `i128-modulo@clang` | 1,000,000 remainders of i128 by an i128 divisor | 1,130,752 | __int128 remainder (__modti3), Clang | 10,713 | 105.55 |
| numerics | `u128-divide-by-u64@clang` | 1,000,000 quotients of u128 by a 64-bit divisor | 1,125,335 | unsigned __int128 division (__udivti3), Clang | 10,934 | 102.92 |
| numerics | `u128-modulo-by-u64@clang` | 1,000,000 remainders of u128 by a 64-bit divisor | 1,126,825 | unsigned __int128 remainder (__umodti3), Clang | 11,864 | 94.98 |
| numerics | `u128-divide-by-u64` | 1,000,000 quotients of u128 by a 64-bit divisor | 1,125,335 | unsigned __int128 division (__udivti3), GCC | 12,414 | 90.65 |
| numerics | `u128-modulo-by-u64` | 1,000,000 remainders of u128 by a 64-bit divisor | 1,126,825 | unsigned __int128 remainder (__umodti3), GCC | 13,445 | 83.81 |
| numerics | `i128-multiply@clang` | 1,000,000 checked products of i128 pairs below 2^62 in magnitude | 17,880 | __int128 multiplication, Clang | 763 | 23.45 |
| numerics | `masked-invert-u8-1m@o3` | invert 1,048,597 pixels in 32-lane masked blocks, a partial last | 2,366 | the same C loop at -O3 | 125 | 18.91 |
| numerics | `masked-invert-u8-64k@o3` | invert 65,557 pixels in 32-lane masked blocks, a partial last | 148 | the same C loop at -O3 | 7.98 | 18.56 |
| numerics | `i128-multiply` | 1,000,000 checked products of i128 pairs below 2^62 in magnitude | 17,880 | __int128 multiplication, GCC | 967 | 18.48 |
| numerics | `masked-invert-u8-4k@o3` | invert 4,117 pixels in 32-lane masked blocks, a partial last | 9.28 | the same C loop at -O3 | 0.509 | 18.25 |
| numerics | `view-crop-read` | read the 1000 by 1000 box at (12, 12) of a 1024 by 1024 f64 matrix | 4,296 | a C loop over a raw pointer with strides it reads from volatile storage, GCC | 278 | 15.47 |
| numerics | `masked-gain-f32-4k@o3` | scale 4,117 samples in 8-lane masked blocks, then sum them in order | 26.9 | the same C loop at -O3 | 2 | 13.49 |
| numerics | `masked-gain-f32-64k@o3` | scale 65,557 samples in 8-lane masked blocks, then sum them in order | 429 | the same C loop at -O3 | 31.8 | 13.48 |
| numerics | `masked-invert-u8-64k` | invert 65,557 pixels in 32-lane masked blocks, a partial last | 148 | the plain C loop, GCC -O2 | 11 | 13.44 |
| numerics | `masked-invert-u8-1m` | invert 1,048,597 pixels in 32-lane masked blocks, a partial last | 2,366 | the plain C loop, GCC -O2 | 177 | 13.39 |
| numerics | `view-reversed-read` | read a 1024 by 1024 f64 matrix from its last element back | 4,625 | a C loop over a raw pointer with strides it reads from volatile storage, GCC | 348 | 13.30 |
| numerics | `masked-invert-u8-4k` | invert 4,117 pixels in 32-lane masked blocks, a partial last | 9.28 | the plain C loop, GCC -O2 | 0.72 | 12.90 |
| numerics | `u128-multiply-wide-u64@clang` | 1,000,000 128-bit products of u64 pairs | 4,492 | unsigned __int128 multiplication, Clang | 355 | 12.67 |
| numerics | `bits-multiply-wide@clang` | 1,000,000 128-bit products of u64 pairs | 4,460 | unsigned __int128 multiplication, Clang | 353 | 12.62 |
| numerics | `masked-gain-f32-1m@o3` | scale 1,048,597 samples in 8-lane masked blocks, then sum them in order | 6,839 | the same C loop at -O3 | 547 | 12.51 |
| numerics | `masked-gain-f32-4k` | scale 4,117 samples in 8-lane masked blocks, then sum them in order | 26.9 | the plain C loops, GCC -O2 | 2.23 | 12.08 |
| numerics | `masked-gain-f32-64k` | scale 65,557 samples in 8-lane masked blocks, then sum them in order | 429 | the plain C loops, GCC -O2 | 35.8 | 11.98 |
| numerics | `masked-gain-f32-1m` | scale 1,048,597 samples in 8-lane masked blocks, then sum them in order | 6,839 | the plain C loops, GCC -O2 | 639 | 10.70 |
| numerics | `bits-multiply-wide` | 1,000,000 128-bit products of u64 pairs | 4,460 | unsigned __int128 multiplication, GCC | 451 | 9.90 |
| numerics | `u128-multiply-wide-u64` | 1,000,000 128-bit products of u64 pairs | 4,492 | unsigned __int128 multiplication, GCC | 459 | 9.78 |
| numerics | `reduced-narrow-f16` | round 1,048,576 f32 in binary16's normal range | 12,581 | float to _Float16, GCC | 2,097 | 6.00 |
| numerics | `reduced-widen-f16-mixed` | widen 1,048,576 binary16, every encoding sixteen times | 2,878 | _Float16 to float, GCC | 537 | 5.36 |
| numerics | `view-transpose-copy` | copy the transpose of a 1024 by 1024 f64 matrix element by element | 9,530 | a C loop over a raw pointer with strides it reads from volatile storage, GCC | 1,812 | 5.26 |
| numerics | `reduced-widen-f16` | widen 1,048,576 normal finite binary16 to f32 | 2,710 | _Float16 to float, GCC | 538 | 5.04 |
| numerics | `reduced-narrow-f16-mixed` | round 1,048,576 f32 of eight kinds to binary16 | 10,345 | float to _Float16, GCC | 2,114 | 4.89 |
| numerics | `u128-multiply@clang` | 1,000,000 wrapped products of u128 pairs | 2,660 | unsigned __int128 multiplication, Clang | 626 | 4.25 |
| numerics | `u128-add-carry@clang` | the sum of two 1,000,000-word u128 numbers with carries | 8,603 | unsigned __int128 addition with a carry, Clang | 2,303 | 3.74 |
| numerics | `u128-multiply` | 1,000,000 wrapped products of u128 pairs | 2,660 | unsigned __int128 multiplication, GCC | 749 | 3.55 |
| numerics | `slice-crop-read` | read the 1000 by 1000 box at (12, 12) of a 1024 by 1024 f64 matrix | 676 | a C loop over a raw pointer with strides it reads from volatile storage, GCC | 270 | 2.51 |
| numerics | `slice-reversed-read` | read a 1024 by 1024 f64 matrix from its last element back | 809 | a C loop over a raw pointer with strides it reads from volatile storage, GCC | 361 | 2.24 |
| numerics | `reduced-narrow-bf16` | round 1,048,576 normal f32 to bfloat16 | 12,979 | float to __bf16, GCC | 5,983 | 2.17 |
| numerics | `u128-add-carry` | the sum of two 1,000,000-word u128 numbers with carries | 8,603 | unsigned __int128 addition with a carry, GCC | 4,003 | 2.15 |
| numerics | `reduced-widen-bf16-mixed` | widen 1,048,576 bfloat16, every encoding sixteen times | 1,516 | __bf16 to float, GCC | 747 | 2.03 |
| numerics | `reduced-widen-bf16` | widen 1,048,576 normal finite bfloat16 to f32 | 1,498 | __bf16 to float, GCC | 749 | 2.00 |
| numerics | `reduced-narrow-bf16-mixed` | round 1,048,576 f32 of eight kinds to bfloat16 | 10,603 | float to __bf16, GCC | 7,342 | 1.44 |
| numerics | `slice-transpose-copy` | copy the transpose of a 1024 by 1024 f64 matrix element by element | 2,179 | a C loop over a raw pointer with strides it reads from volatile storage, GCC | 1,816 | 1.20 |

## Landin against Landin

Landin's time for an operation over Landin's for another of its part's on the same inputs.

| part | operation | against | × (unknown) |
|---|---|---|---:|
| numerics | `u128-multiply-wide-u64` | `bits-multiply-wide` | 1.01 |
| numerics | `view-transpose-copy` | `slice-transpose-copy` | 4.37 |
| numerics | `view-crop-read` | `slice-crop-read` | 6.35 |
| numerics | `view-reversed-read` | `slice-reversed-read` | 5.72 |

## What the system does a rep

On the first run: each operation's memory calls a rep, counted under strace in `OP R` less `OP 0`; its page faults a rep and the system's share of its processor time, from the timed runs' resource usage; Landin's and then the reference's.

| part | operation | mmap | munmap | mremap | faults | system | ref. mmap | ref. munmap | ref. brk | ref. faults | ref. system |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| numerics | `u128-divide` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| numerics | `u128-divide@clang` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| numerics | `u128-modulo@clang` | 0 | 0 | 0 | 1 | 0% | 0 | 0 | 0 | 1 | 14% |
| numerics | `u128-modulo` | 0 | 0 | 0 | 1 | 0% | 0 | 0 | 0 | 0 | 30% |
| numerics | `i128-divide@clang` | 0 | 0 | 0 | 1 | 0% | 0 | 0 | 0 | 1 | 0% |
| numerics | `i128-divide` | 0 | 0 | 0 | 1 | 0% | 0 | 0 | 0 | 1 | 0% |
| numerics | `i128-modulo` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 1 | 0% |
| numerics | `i128-modulo@clang` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 1 | 0% |
| numerics | `u128-divide-by-u64@clang` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 1 | 0% |
| numerics | `u128-modulo-by-u64@clang` | 0 | 0 | 0 | 1 | 0% | 0 | 0 | 0 | 0 | 0% |
| numerics | `u128-divide-by-u64` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| numerics | `u128-modulo-by-u64` | 0 | 0 | 0 | 1 | 0% | 0 | 0 | 0 | 1 | 0% |
| numerics | `i128-multiply@clang` | 0 | 0 | 0 | 0.059 | 0% | 0 | 0 | 0 | 0.059 | 0% |
| numerics | `masked-invert-u8-1m@o3` | 0 | 0 | 0 | 0.008 | 0% | 0 | 0 | 0 | 0 | 3% |
| numerics | `masked-invert-u8-64k@o3` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| numerics | `i128-multiply` | 0 | 0 | 0 | 0.059 | 0% | 0 | 0 | 0 | 0.059 | 8% |
| numerics | `masked-invert-u8-4k@o3` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 1% |
| numerics | `view-crop-read` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0 | 0% |
| numerics | `masked-gain-f32-4k@o3` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| numerics | `masked-gain-f32-64k@o3` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| numerics | `masked-invert-u8-64k` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.001 | 0% |
| numerics | `masked-invert-u8-1m` | 0 | 0 | 0 | 0.008 | 0% | 0 | 0 | 0 | 0 | 0% |
| numerics | `view-reversed-read` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| numerics | `masked-invert-u8-4k` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| numerics | `u128-multiply-wide-u64@clang` | 0 | 0 | 0 | 0 | 0% | 0 | 0.015 | 0 | 0 | 0% |
| numerics | `bits-multiply-wide@clang` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0 | 0% |
| numerics | `masked-gain-f32-1m@o3` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 3% |
| numerics | `masked-gain-f32-4k` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| numerics | `masked-gain-f32-64k` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 2% |
| numerics | `masked-gain-f32-1m` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.022 | 0% |
| numerics | `bits-multiply-wide` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0 | 3% |
| numerics | `u128-multiply-wide-u64` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| numerics | `reduced-narrow-f16` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| numerics | `reduced-widen-f16-mixed` | 0 | 0 | 0 | 0.01 | 0% | 0 | 0 | 0 | 0 | 0% |
| numerics | `view-transpose-copy` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0 | 0% |
| numerics | `reduced-widen-f16` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 1% |
| numerics | `reduced-narrow-f16-mixed` | 0 | 0 | 0 | 0.033 | 0% | 0 | 0.033 | 0 | 0 | 2% |
| numerics | `u128-multiply@clang` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| numerics | `u128-add-carry@clang` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0 | 0% |
| numerics | `u128-multiply` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| numerics | `slice-crop-read` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.002 | 0% |
| numerics | `slice-reversed-read` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0 | 0% |
| numerics | `reduced-narrow-bf16` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| numerics | `u128-add-carry` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0 | 0% |
| numerics | `reduced-widen-bf16-mixed` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| numerics | `reduced-widen-bf16` | 0 | 0 | 0 | 0.005 | 0% | 0 | 0 | 0 | 0 | 0% |
| numerics | `reduced-narrow-bf16-mixed` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 1% |
| numerics | `slice-transpose-copy` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.007 | 0% |
