# core/fourier against direct transforms

`core/fourier`'s transforms are checked against direct transforms that
each fixture computes itself, to about twice f64's precision: exact sums
and fused multiply-adds of the fixture's own, and each `e^(-2πi·jk/n)`
folded into the first octant in whole numbers and summed from its Taylor
series to the term below 2^-110. The check leans on nothing it checks and
carries no tables in, so the same program runs on every target, the
firmware lanes included (D3824).

| fixture | what it holds |
|---|---|
| `fourier-complex-f64`, `-f32` | `forward` and `inverse` for every length from 1 to 36 and 39, 40, 48, 60, 64, 81, 96, 100, 125 and 128 by the mixed-radix passes, and 37, 61, 97 and 127 by Bluestein's method |
| `fourier-real-f64`, `-f32` | `forward_real` and `inverse_real` for every length from 1 to 17 and 30, 32, 37, 64, 100, 128, 254 and 256; the complex transform in two dimensions of 8 by 12, 5 by 7 and 3 by 37, and the real one of 6 by 9 and 4 by 16, with their inverses |
| `fourier-cosine-f64`, `-f32` | `cosine_ii` and `cosine_iii` for every length from 1 to 16 and 20, 31, 32, 37, 64, 100 and 128, and type III of type II against 2n times the data |
| `fourier-convolution` | `convolve` and `correlate`, direct and by transform, at both widths, for seven pairs of lengths through plans of the shortest length and of the next power of two |
| `fourier-fraction-q15`, `-q31` | `forward_fraction` and `inverse_fraction` for every power of two from 1 to 256, and a constant near one |
| `library-shared-fourier` | a small consumer at f32 and in Q15 with none of `core/math`'s functions |

The data are pseudo-random, from one linear congruential generator, with
parts in [-1, 1), or [-0.7, 0.7) for the fixed-point transform.

## The error grows with log n

Each floating-point fixture bounds the relative error of a whole result,
‖X - X_ref‖/‖X_ref‖, in units of the format's epsilon, 2^-53 or 2^-24, by
a constant times log₂ n: 1.5 for the complex and real transforms, 2 for
the cosine transforms and for convolution by transform, whose bound is on
each value against ‖x‖·‖y‖. The largest ratio of the error to log₂ n over
the fixtures' lengths, measured with each check replaced by a record of
the ratio:

| transform | f64 | f32 |
|---|---:|---:|
| complex, forward and inverse | 0.69 | 0.73 |
| real and two-dimensional | 0.62 | 0.77 |
| cosine, types II and III | 1.46 | 1.09 |

The fixed-point transform rounds each part once a pass, so a part is
within 0.5·log₂ n units of the last place of the exact transform divided
by n, and the twiddles' own rounding adds at most another unit; the
fixtures hold each part within 0.5·log₂ n + 1 units. The largest error
of a part, in units, for one set of data in [-0.7, 0.7) at each length,
the larger lengths past the fixtures' measured once on the host:

| n | 4 | 16 | 64 | 256 | 1024 |
|---|---:|---:|---:|---:|---:|
| q15 | 0.75 | 1.63 | 2.30 | 2.58 | 3.27 |
| q31 | 0.00 | 0.62 | 0.97 | 1.10 | 1.43 |

## Firmware

FIRMWARE
