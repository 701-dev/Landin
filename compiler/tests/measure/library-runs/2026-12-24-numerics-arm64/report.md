# The library's operations against their references

Written by `scripts/library_costs.py report`. A multiple is Landin's time for one operation over the reference's, on one core.

- unknown, Linux 6.17.0-1031-nvidia, core 9, 5 runs a side; refine dev (02ccd348), built from 02ccd348a7c666092af45e7ebd67c93ee6561229

Geometric means of positive primary ratios by part

| part | unknown |
|---|---:|
| numerics | 10.85× |

| part | operation | stated size | Landin µs | reference | reference µs | × (unknown) |
|---|---|---|---:|---|---:|---:|
| numerics | `u128-divide@clang` | 1,000,000 quotients of u128 by a u128 divisor | 1,125,335 | unsigned __int128 division (__udivti3), Clang | 6,775 | 166.11 |
| numerics | `u128-divide` | 1,000,000 quotients of u128 by a u128 divisor | 1,125,335 | unsigned __int128 division (__udivti3), GCC | 8,259 | 136.26 |
| numerics | `u128-modulo` | 1,000,000 remainders of u128 by a u128 divisor | 1,124,497 | unsigned __int128 remainder (__umodti3), GCC | 8,371 | 134.33 |
| numerics | `i128-modulo@clang` | 1,000,000 remainders of i128 by an i128 divisor | 1,132,240 | __int128 remainder (__modti3), Clang | 8,459 | 133.86 |
| numerics | `u128-modulo@clang` | 1,000,000 remainders of u128 by a u128 divisor | 1,124,497 | unsigned __int128 remainder (__umodti3), Clang | 8,751 | 128.51 |
| numerics | `i128-divide@clang` | 1,000,000 quotients of i128 by an i128 divisor | 1,129,730 | __int128 division (__divti3), Clang | 9,013 | 125.34 |
| numerics | `i128-divide` | 1,000,000 quotients of i128 by an i128 divisor | 1,129,730 | __int128 division (__divti3), GCC | 10,246 | 110.26 |
| numerics | `i128-modulo` | 1,000,000 remainders of i128 by an i128 divisor | 1,132,240 | __int128 remainder (__modti3), GCC | 10,606 | 106.75 |
| numerics | `u128-modulo-by-u64` | 1,000,000 remainders of u128 by a 64-bit divisor | 1,125,941 | unsigned __int128 remainder (__umodti3), GCC | 11,885 | 94.73 |
| numerics | `u128-divide-by-u64` | 1,000,000 quotients of u128 by a 64-bit divisor | 1,123,648 | unsigned __int128 division (__udivti3), GCC | 12,387 | 90.71 |
| numerics | `u128-divide-by-u64@clang` | 1,000,000 quotients of u128 by a 64-bit divisor | 1,123,648 | unsigned __int128 division (__udivti3), Clang | 13,001 | 86.43 |
| numerics | `u128-modulo-by-u64@clang` | 1,000,000 remainders of u128 by a 64-bit divisor | 1,125,941 | unsigned __int128 remainder (__umodti3), Clang | 13,388 | 84.10 |
| numerics | `reduced-narrow-f16` | round 1,048,576 f32 in binary16's normal range | 12,954 | float to _Float16, GCC | 527 | 24.58 |
| numerics | `i128-multiply@clang` | 1,000,000 checked products of i128 pairs below 2^62 in magnitude | 17,954 | __int128 multiplication, Clang | 835 | 21.50 |
| numerics | `reduced-narrow-f16-mixed` | round 1,048,576 f32 of eight kinds to binary16 | 10,199 | float to _Float16, GCC | 525 | 19.41 |
| numerics | `i128-multiply` | 1,000,000 checked products of i128 pairs below 2^62 in magnitude | 17,954 | __int128 multiplication, GCC | 968 | 18.54 |
| numerics | `masked-invert-u8-64k@o3` | invert 65,557 pixels in 32-lane masked blocks, a partial last | 149 | the same C loop at -O3 | 8.05 | 18.45 |
| numerics | `masked-invert-u8-1m@o3` | invert 1,048,597 pixels in 32-lane masked blocks, a partial last | 2,365 | the same C loop at -O3 | 129 | 18.36 |
| numerics | `masked-invert-u8-4k@o3` | invert 4,117 pixels in 32-lane masked blocks, a partial last | 9.24 | the same C loop at -O3 | 0.505 | 18.28 |
| numerics | `view-crop-read` | read the 1000 by 1000 box at (12, 12) of a 1024 by 1024 f64 matrix | 4,303 | a C loop over a raw pointer with strides it reads from volatile storage, GCC | 258 | 16.70 |
| numerics | `view-reversed-read` | read a 1024 by 1024 f64 matrix from its last element back | 4,618 | a C loop over a raw pointer with strides it reads from volatile storage, GCC | 339 | 13.62 |
| numerics | `masked-invert-u8-64k` | invert 65,557 pixels in 32-lane masked blocks, a partial last | 149 | the plain C loop, GCC -O2 | 11 | 13.45 |
| numerics | `masked-gain-f32-4k@o3` | scale 4,117 samples in 8-lane masked blocks, then sum them in order | 26.8 | the same C loop at -O3 | 1.99 | 13.43 |
| numerics | `masked-gain-f32-64k@o3` | scale 65,557 samples in 8-lane masked blocks, then sum them in order | 427 | the same C loop at -O3 | 32 | 13.34 |
| numerics | `masked-invert-u8-4k` | invert 4,117 pixels in 32-lane masked blocks, a partial last | 9.24 | the plain C loop, GCC -O2 | 0.693 | 13.33 |
| numerics | `masked-invert-u8-1m` | invert 1,048,597 pixels in 32-lane masked blocks, a partial last | 2,365 | the plain C loop, GCC -O2 | 189 | 12.52 |
| numerics | `u128-multiply-wide-u64@clang` | 1,000,000 128-bit products of u64 pairs | 4,553 | unsigned __int128 multiplication, Clang | 370 | 12.30 |
| numerics | `masked-gain-f32-1m@o3` | scale 1,048,597 samples in 8-lane masked blocks, then sum them in order | 6,942 | the same C loop at -O3 | 568 | 12.22 |
| numerics | `bits-multiply-wide@clang` | 1,000,000 128-bit products of u64 pairs | 4,451 | unsigned __int128 multiplication, Clang | 370 | 12.01 |
| numerics | `masked-gain-f32-4k` | scale 4,117 samples in 8-lane masked blocks, then sum them in order | 26.8 | the plain C loops, GCC -O2 | 2.25 | 11.88 |
| numerics | `masked-gain-f32-64k` | scale 65,557 samples in 8-lane masked blocks, then sum them in order | 427 | the plain C loops, GCC -O2 | 36.4 | 11.73 |
| numerics | `masked-gain-f32-1m` | scale 1,048,597 samples in 8-lane masked blocks, then sum them in order | 6,942 | the plain C loops, GCC -O2 | 621 | 11.18 |
| numerics | `u128-multiply-wide-u64` | 1,000,000 128-bit products of u64 pairs | 4,553 | unsigned __int128 multiplication, GCC | 483 | 9.42 |
| numerics | `bits-multiply-wide` | 1,000,000 128-bit products of u64 pairs | 4,451 | unsigned __int128 multiplication, GCC | 510 | 8.73 |
| numerics | `reduced-widen-f16-mixed` | widen 1,048,576 binary16, every encoding sixteen times | 2,931 | _Float16 to float, GCC | 541 | 5.42 |
| numerics | `view-transpose-copy` | copy the transpose of a 1024 by 1024 f64 matrix element by element | 9,513 | a C loop over a raw pointer with strides it reads from volatile storage, GCC | 1,816 | 5.24 |
| numerics | `reduced-widen-f16` | widen 1,048,576 normal finite binary16 to f32 | 2,709 | _Float16 to float, GCC | 540 | 5.02 |
| numerics | `u128-multiply@clang` | 1,000,000 wrapped products of u128 pairs | 2,657 | unsigned __int128 multiplication, Clang | 632 | 4.20 |
| numerics | `u128-add-carry@clang` | the sum of two 1,000,000-word u128 numbers with carries | 8,731 | unsigned __int128 addition with a carry, Clang | 2,321 | 3.76 |
| numerics | `u128-multiply` | 1,000,000 wrapped products of u128 pairs | 2,657 | unsigned __int128 multiplication, GCC | 747 | 3.56 |
| numerics | `slice-crop-read` | read the 1000 by 1000 box at (12, 12) of a 1024 by 1024 f64 matrix | 677 | a C loop over a raw pointer with strides it reads from volatile storage, GCC | 270 | 2.51 |
| numerics | `reduced-narrow-bf16` | round 1,048,576 normal f32 to bfloat16 | 12,471 | float to __bf16, GCC | 5,332 | 2.34 |
| numerics | `slice-reversed-read` | read a 1024 by 1024 f64 matrix from its last element back | 816 | a C loop over a raw pointer with strides it reads from volatile storage, GCC | 354 | 2.30 |
| numerics | `u128-add-carry` | the sum of two 1,000,000-word u128 numbers with carries | 8,731 | unsigned __int128 addition with a carry, GCC | 4,052 | 2.15 |
| numerics | `reduced-widen-bf16-mixed` | widen 1,048,576 bfloat16, every encoding sixteen times | 1,521 | __bf16 to float, GCC | 755 | 2.01 |
| numerics | `reduced-widen-bf16` | widen 1,048,576 normal finite bfloat16 to f32 | 1,495 | __bf16 to float, GCC | 751 | 1.99 |
| numerics | `reduced-narrow-bf16-mixed` | round 1,048,576 f32 of eight kinds to bfloat16 | 10,531 | float to __bf16, GCC | 6,338 | 1.66 |
| numerics | `slice-transpose-copy` | copy the transpose of a 1024 by 1024 f64 matrix element by element | 2,157 | a C loop over a raw pointer with strides it reads from volatile storage, GCC | 1,824 | 1.18 |

## Landin against Landin

Landin's time for an operation over Landin's for another of its part's on the same inputs.

| part | operation | against | × (unknown) |
|---|---|---|---:|
| numerics | `u128-multiply-wide-u64` | `bits-multiply-wide` | 1.02 |
| numerics | `view-transpose-copy` | `slice-transpose-copy` | 4.41 |
| numerics | `view-crop-read` | `slice-crop-read` | 6.35 |
| numerics | `view-reversed-read` | `slice-reversed-read` | 5.66 |

## What the system does a rep

On the first run: each operation's memory calls a rep, counted under strace in `OP R` less `OP 0`; its page faults a rep and the system's share of its processor time, from the timed runs' resource usage; Landin's and then the reference's.

| part | operation | mmap | munmap | mremap | faults | system | ref. mmap | ref. munmap | ref. brk | ref. faults | ref. system |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| numerics | `u128-divide@clang` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| numerics | `u128-divide` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 1 | 3% |
| numerics | `u128-modulo` | 0 | 0 | 0 | 1 | 0% | 0 | 0 | 0 | 0 | 9% |
| numerics | `i128-modulo@clang` | 0 | 0 | 0 | 1 | 0% | 0 | 0 | 0 | 0 | 0% |
| numerics | `u128-modulo@clang` | 0 | 0 | 0 | 1 | 0% | 0 | 0 | 0 | 0 | 6% |
| numerics | `i128-divide@clang` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| numerics | `i128-divide` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 7% |
| numerics | `i128-modulo` | 0 | 0 | 0 | 1 | 0% | 0 | 0 | 0 | 0 | 23% |
| numerics | `u128-modulo-by-u64` | 0 | 0 | 0 | 1 | 0% | 0 | 0 | 0 | 0 | 3% |
| numerics | `u128-divide-by-u64` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 1 | 0% |
| numerics | `u128-divide-by-u64@clang` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 15% |
| numerics | `u128-modulo-by-u64@clang` | 0 | 0 | 0 | 1 | 0% | 0 | 0 | 0 | 0 | 1% |
| numerics | `reduced-narrow-f16` | 0 | 0 | 0 | 0.042 | 0% | 0 | 0 | 0 | 0.042 | 3% |
| numerics | `i128-multiply@clang` | 0 | 0 | 0 | 0.059 | 1% | 0 | 0 | 0 | 0.059 | 12% |
| numerics | `reduced-narrow-f16-mixed` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| numerics | `i128-multiply` | 0 | 0 | 0 | 0.059 | 1% | 0 | 0 | 0 | 0 | 12% |
| numerics | `masked-invert-u8-64k@o3` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| numerics | `masked-invert-u8-1m@o3` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| numerics | `masked-invert-u8-4k@o3` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| numerics | `view-crop-read` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.014 | 0% |
| numerics | `view-reversed-read` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| numerics | `masked-invert-u8-64k` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| numerics | `masked-gain-f32-4k@o3` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 1% |
| numerics | `masked-gain-f32-64k@o3` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| numerics | `masked-invert-u8-4k` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| numerics | `masked-invert-u8-1m` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 3% |
| numerics | `u128-multiply-wide-u64@clang` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| numerics | `masked-gain-f32-1m@o3` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 3% |
| numerics | `bits-multiply-wide@clang` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| numerics | `masked-gain-f32-4k` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| numerics | `masked-gain-f32-64k` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| numerics | `masked-gain-f32-1m` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| numerics | `u128-multiply-wide-u64` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| numerics | `bits-multiply-wide` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| numerics | `reduced-widen-f16-mixed` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 1% |
| numerics | `view-transpose-copy` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.031 | 0% |
| numerics | `reduced-widen-f16` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 3% |
| numerics | `u128-multiply@clang` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| numerics | `u128-add-carry@clang` | 0 | 0 | 0 | 0 | 0% | 0 | 0.028 | 0 | 0 | 2% |
| numerics | `u128-multiply` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.009 | 0% |
| numerics | `slice-crop-read` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| numerics | `reduced-narrow-bf16` | 0 | 0 | 0 | 0.042 | 0% | 0 | 0 | 0 | 0.042 | 1% |
| numerics | `slice-reversed-read` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.003 | 0% |
| numerics | `u128-add-carry` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 1% |
| numerics | `reduced-widen-bf16-mixed` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| numerics | `reduced-widen-bf16` | 0 | 0 | 0 | 0 | 0% | 0 | 0.005 | 0 | 0.005 | 0% |
| numerics | `reduced-narrow-bf16-mixed` | 0 | 0 | 0 | 0.033 | 0% | 0 | 0 | 0 | 0 | 0% |
| numerics | `slice-transpose-copy` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
