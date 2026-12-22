# core/big against Python

`core/big` and `core/big/limbs` are checked against another
implementation of arbitrary-precision arithmetic: Python's own integers
and its `fractions.Fraction`, which share no code with them. Three kinds
of evidence come from here:

- **The `big-*` runtime fixtures**, which run on every target a runtime
  fixture runs on, the firmware lanes included. Each holds a table of
  operations, their operands and the results Python gives, and exits 42
  only when every result `core/big` gives agrees, limb for limb and sign
  for sign, or for a float bit for bit. Operands too long for a table, up
  to 320 limbs, are drawn inside the program from `core/random`'s
  xoshiro256\*\*, which `scripts/big_oracle.py` draws alike, and their
  products, quotients and remainders are compared by a 64-bit FNV-1a
  digest of their limbs. An operation numbered from 0x100 in a table
  writes its result over its first operand, as D2595 allows.
- **`time`**, a multiplication of two numbers of n limbs, a division of
  2n limbs by n and the decimal text of n limbs, timed on the host from
  one limb of its width to a million bits.
- **The Cortex-M0 sizes** of the layers, read from the firmware lane's
  images of the fixtures.

## Two widths

A limb is as wide as the target's word (D5337): 64 bits on x86-64, arm64
and RV64, every hosted target, and 32 bits on every firmware target. So
the limb tables and the routines that draw limbs or count their bits
come in two versions. The signed byte vectors below work at either width.

- The 32-bit tables and routines stay where they always were, in a
  `fixed if compiler.word_size <> 64`, and their values are the ones
  they always had. A firmware image's code and the line every one of its
  checks reports are unchanged: a table is written in two lines fewer, to
  make room for the arm's own `fixed if` and `end if`, and a `u32` that
  is a limb, or a word read from a table of limbs, is spelled
  `limbs.limb`, which is `u32` there, rather than converted, since even a
  conversion of a `u32` to `u32` changes the code. The digest of digits
  is FNV-1a's 32-bit one, its products wrapped at a limb's width.
- The 64-bit ones are in a `fixed if compiler.word_size == 64` at the
  end. Their records come from draws of their own, and drawn operands
  take whole 64-bit limbs, `random.next` where 32-bit ones take
  `random.next_u32`.
- The lengths sit on each side of each width's thresholds, at odd and
  even lengths: those at which multiplication takes Karatsuba's and
  Toom-3's methods, division recurses and decimal text is written by
  halves. The generator reads them, and the constants the scratch
  lengths are computed from, out of core/big/limbs's sources for each
  width, so a threshold timed again moves the lengths with it when the
  fixtures are written again.
- Algorithm D's numerators that add the divisor back were found by a
  search over limbs near 0, half the base and the base, for each width;
  the generator checks that each still does before it writes them.

## Signed byte vectors

`big-integer-bytes` uses one byte table on both word widths. Run this
Python code to reproduce its `cases` declaration. The fixture constructs
the integers with shifts and addition, checks each encoding in both
orders at its shortest width and with one and two extra sign bytes,
then reads each result back. It also checks that a short write leaves
the buffer unchanged and that empty input clears a previous value.

```python
data = []
for k in (0, 7, 15, 31, 32, 63, 64, 127, 128):
    for sign in (1, -1):
        for delta in (-1, 0, 1):
            x = sign * (1 << k) + delta
            n = (x if x >= 0 else ~x).bit_length() // 8 + 1
            b = x.to_bytes(n, 'big', signed=True)
            assert int.from_bytes(b, 'big', signed=True) == x
            data.extend([n, *b])
print(f'cases: [{len(data)}]u8 = [' + ', '.join(map(str, data)) + ']')
```

## Files

| file | what it is |
|---|---|
| `scripts/big_oracle.py` | the generator: Python's results for each table, the drawn operands' digests, and each fixture's program |
| `timing.ldn` | the program `time` runs |

## Commands

Inside `nix develop`:

```sh
python3 scripts/big_oracle.py fixtures [NAME...]
python3 scripts/big_oracle.py time [--most LIMBS] [--spend SECONDS]
```

`fixtures` writes each generated `compiler/tests/fixtures/runtime/big-*` fixture,
or the ones named. The signed byte vectors have their own generator above.
Register a new fixture with
`scripts/add_fixture.py`. `time` compiles `timing.ldn` at `--optimize
speed` and prints a line for each length: its bits, and the nanoseconds a
multiplication, a division and a decimal text took. Its `--most` counts
limbs of the host's width, and is a million bits when left out.

## The fixtures

Each fixture holds one area, so that its image fits a small part where it
can. On the Cortex-M0 reference, whose probes link into 32 KiB of flash,
`compiler/tests/cortex-m/corpus.json` records a profile limit for each
image that does not fit, with its measured size; such a fixture leaves
`cortex-m0` out of its `targets:`, every profile that fits still runs
there, and the `mps2-an500` lane, with 4 MiB, runs every profile.

| fixture | what it checks | Cortex-M0 at `size/auto` |
|---|---|---|
| `big-limbs` | every routine of `core/big/limbs` but multiplication and division, results over an operand among them, decimal and hexadecimal text both ways, and text that is no number refused | 22,124 bytes; none/off over |
| `big-limbs-products` | products, quotients and decimal text of drawn operands from 1 to 320 limbs, on each side of the Karatsuba, Toom-3, recursive division and decimal halving thresholds, operands of all one bits among them, and quotients whose divisor's top limb is cut to three bits, a shift of 29 to 31, or 61 to 63 with 64-bit limbs, with quotients of one and two limbs that hosted targets divide without shifting (D5269) | 16,620 bytes, every profile |
| `big-integer` | sums, differences, comparison, sign, negation, absolute value | 17,108 bytes, every profile |
| `big-integer-products` | products, and products of drawn operands to 160 by 151 limbs of 32 bits, and by one limb at 64, 65 and 151 (D5270), or of 64-bit limbs on each side of both of their thresholds | 15,640 bytes, every profile |
| `big-integer-quotients` | quotients alone over either operand, both divisions, those of drawn operands, and those at which Algorithm D adds the divisor back, with a shift and without one | 25,784 bytes; none/off over |
| `big-integer-powers` | powers | 14,684 bytes, every profile |
| `big-integer-roots` | integer roots, of negative values at odd degrees | 25,576 bytes; none/off over |
| `big-integer-gcd` | the greatest common divisor, of numbers of three to seventeen limbs with common factors and of consecutive Fibonacci numbers among them, which take Lehmer's steps on the hosted targets, a 126-bit window on a 64-bit host, at odd and even lengths (D6591) | 17,048 bytes, every profile |
| `big-integer-modular` | the inverse modulo a modulus, the power modulo one | 28,336 bytes; none/off over |
| `big-integer-power-modulo` | powers modulo a modulus, in Montgomery's form on hosted targets: exponents at each window width's edges, even moduli and one of a single limb, and moduli of 17 to 64 limbs drawn in the program, or of 9 to 48 limbs of 64 bits | 30,084 bytes; none/off over |
| `big-integer-bits` | and, or, exclusive or, complement, shifts, single bits, bit lengths, of negative values among them | 24,528 bytes; none/off over |
| `big-integer-bytes` | signed two's complement bytes in both orders, sign extension and short buffers | 12,387 bytes, every profile |
| `big-integer-conversion` | to and from `i64`, `u64`, `f64` and `f32`: the limits of each, ties to even, overflow to infinity | 21,240 bytes; none/off over |
| `big-integer-text` | decimal and hexadecimal text written and read back, and refusals | 19,324 bytes; none/off over |
| `big-rational` | lowest terms, sums, differences, comparison, sign, negation | 29,692 bytes; none/off over |
| `big-rational-products` | products and quotients | 25,660 bytes; none/off over |
| `big-rational-powers` | powers | 26,448 bytes; none/off over |
| `big-rational-rounding` | floor and truncation | 27,356 bytes; none/off over |
| `big-rational-floats` | the nearest `f64` and `f32`: ties, quotients in the subnormal range, overflow | 31,136 bytes; none/off over |
| `big-rational-from-floats` | the exact values of floats | 26,528 bytes; none/off over |
| `big-rational-text` | text written, read back and refused | 30,864 bytes; none/off over |

`library-shared-big`, the module's small probe, is 9,916 bytes at
`size/auto` and runs at every profile. A routine that loops keeps its
temporaries (D2596), so each record runs in an arena of a few KiB, inside
the reference's 16 KiB of RAM.

## Size on Cortex-M0

What `core/big/limbs` takes in an image on Cortex-M0's constrained
reference at `size/auto`, from the lane's map of `big-limbs` and
`big-limbs-products`, in bytes. A program takes only the routines it
calls. On firmware every product is schoolbook and a greatest common
divisor is Euclid's by division (D4152): Karatsuba's and Toom-3's
methods took about 9.1 KiB of every image that multiplied, and Lehmer's
steps 3.8 KiB of one that keeps rationals.

| part | bytes |
|---|---:|
| the whole layer | 10,288 |
| multiplication, schoolbook | 858 |
| division by Algorithm D | 1,828 |
| decimal and hexadecimal text both ways | 2,894 |
| the rest: sums, differences, one-limb products and quotients, shifts, comparison | 4,708 |

The integers above it add their storage and the routines a program
calls: `library-shared-big`, which adds and compares in an arena, is
9,916 bytes all told. A program that both multiplies and divides, as an
integer root, a modular inverse or power and the rationals do, fits the
reference's 32 KiB at `size/off`, `size/auto` and `speed/auto`, and so
does one that converts rationals to floats, or floats to rationals, as
well. On RV32's lanes, whose code is larger, none of those fits 32 KiB.

## Timing

### Hosted integer operations, 2026-12-17

The same compiler built the library at `22ab3b6e53ba` and at `dd6f931c8`
with `--optimize speed`. Each column gives the median of five runs on
one pinned Linux core. The first five rows are microseconds per operation
from `library_costs.py run --part numbers`. The last is seconds to print
10,000 digits, checked byte for byte against the C program using GMP.

| operation | x86-64 before | after | GMP | arm64 before | after | GMP |
|---|---:|---:|---:|---:|---:|---:|
| multiply | 412.21 | 415.65 | 103.12 | 264.33 | 264.19 | 65.53 |
| divide | 282.56 | 279.58 | 91.96 | 172.75 | 173.18 | 57.56 |
| power modulo | 1070.24 | 1011.01 | 371.61 | 541.17 | 492.71 | 218.63 |
| GCD | 176.69 | 66.19 | 47.56 | 83.71 | 38.39 | 27.86 |
| decimal | 1159.92 | 897.50 | 301.10 | 699.38 | 544.34 | 181.16 |
| `pidigits` | 1.229 | 1.029 | 0.490 | 0.996 | 0.858 | 0.347 |

Measured separately, fusing the diagonal and doubling into each square
cut power time by 5% on x86-64 and 8% on arm64. At four limbs the inline
quotient estimate cut division time by 7% and 4%, and the cached reciprocal
cut decimal time by 22% and 20%. Splitting at powers of five alone cut
the large decimal workload by 20% on both hosts. In five interleaved
sweeps of `timing.ldn`, decimal conversion improved at every length
through a million bits, where it took 54.7 ms and 34.3 ms, down from
68.9 ms and 43.2 ms. D6591 records the cutoffs and discarded alternatives.

### Earlier limb measurements

Measured on `2026-12-12` with a release `refine` of `main` at `18f2ee254`,
at `--optimize speed`, with 64-bit limbs (D5337), from 64 bits (one limb)
to 1,000,000 bits (15,625 limbs). Each figure is the median of three
interleaved runs on one pinned core, in nanoseconds per call, running
`timing.ldn` beside a GMP 6.3.0 counterpart (`mpn_mul` and `mpn_tdiv_qr`,
built with `gcc -O3 -march=native`). Landin's multiple of GMP's time is
shown in parentheses. These two-machine 64-bit-limb measurements replace
the earlier `2026-12-05` 32-bit-limb table measured on a shared build
host.

### x86-64 (rented Hetzner Cloud CCX33, `2026-12-12`, `18f2ee254`)

vCPU 3 of a rented Hetzner Cloud CCX33 (AMD EPYC Milan, 8 dedicated
vCPUs, Debian 13, Linux 6.12), running nothing else. Across the size
range from 64 bits to 1,000,000 bits, `core/big` runs from 1.69× to
9.14× GMP's time for multiplication and from 1.80× to 8.17× (8.03× at
1,000,000 bits) for division:

| bits | multiply n by n (vs GMP) | GMP 6.3.0 mul | divide 2n by n (vs GMP) | GMP 6.3.0 div | decimal text of n |
|---:|---:|---:|---:|---:|---:|
| 64 | 49 (1.69) | 29 | 63 (1.80) | 35 | 105 |
| 128 | 56 (1.87) | 30 | 118 (2.68) | 44 | 166 |
| 256 | 72 (2.06) | 35 | 163 (2.30) | 71 | 311 |
| 512 | 130 (2.60) | 50 | 277 (2.10) | 132 | 641 |
| 768 | 235 (2.94) | 80 | 430 (2.43) | 177 | 864 |
| 1,152 | 446 (3.08) | 145 | 741 (2.72) | 272 | 1,448 |
| 1,728 | 947 (3.57) | 265 | 1,433 (2.61) | 549 | 2,712 |
| 2,560 | 1,922 (3.78) | 508 | 2,706 (2.83) | 955 | 4,953 |
| 3,840 | 3,869 (4.16) | 930 | 5,284 (2.84) | 1,863 | 7,820 |
| 5,760 | 7,595 (4.15) | 1,832 | 11,239 (3.13) | 3,595 | 14,813 |
| 8,640 | 15,405 (4.56) | 3,379 | 24,506 (3.29) | 7,447 | 31,813 |
| 12,928 | 29,097 (4.21) | 6,915 | 47,724 (3.59) | 13,285 | 51,526 |
| 19,392 | 53,451 (4.25) | 12,570 | 96,241 (3.67) | 26,230 | 109,648 |
| 29,056 | 99,107 (4.69) | 21,136 | 188,075 (3.68) | 51,065 | 192,152 |
| 43,584 | 192,784 (4.64) | 41,580 | 368,651 (3.89) | 94,751 | 390,122 |
| 65,344 | 342,627 (4.94) | 69,410 | 703,818 (4.01) | 175,343 | 837,691 |
| 97,984 | 638,448 (4.96) | 128,635 | 1,346,050 (4.21) | 319,914 | 1,430,210 |
| 146,944 | 1,151,303 (5.04) | 228,219 | 2,539,723 (5.33) | 476,260 | 3,024,500 |
| 220,416 | 2,155,235 (5.49) | 392,687 | 4,750,791 (5.20) | 913,067 | 5,320,471 |
| 330,624 | 3,981,669 (5.61) | 710,059 | 8,968,008 (5.33) | 1,681,647 | 10,475,144 |
| 495,936 | 7,173,340 (7.00) | 1,024,822 | 16,691,642 (6.45) | 2,586,422 | 19,140,719 |
| 743,872 | 13,223,848 (9.14) | 1,446,211 | 30,769,794 (8.17) | 3,768,361 | 36,382,000 |
| 1,000,000 | 20,102,353 (9.14) | 2,199,987 | 48,047,853 (8.03) | 5,985,251 | 57,318,886 |

### arm64 (Cortex-X925 arm64 workstation, `2026-12-12`, `18f2ee254`)

Core 9 (a Cortex-X925 core) of the 20-core NVIDIA arm64 workstation
(Linux container on Ubuntu, Linux 6.17). Across the size range from 64
bits to 1,000,000 bits, `core/big` runs from 1.73× to 10.2× (9.89× at
1,000,000 bits) GMP's time for multiplication and from 2.19× to 9.02×
for division:

| bits | multiply n by n (vs GMP) | GMP 6.3.0 mul | divide 2n by n (vs GMP) | GMP 6.3.0 div | decimal text of n |
|---:|---:|---:|---:|---:|---:|
| 64 | 45 (1.73) | 26 | 57 (2.19) | 26 | 98 |
| 128 | 50 (1.92) | 26 | 105 (3.28) | 32 | 159 |
| 256 | 61 (1.85) | 33 | 147 (2.41) | 61 | 300 |
| 512 | 101 (1.91) | 53 | 252 (2.19) | 115 | 575 |
| 768 | 173 (2.19) | 79 | 383 (2.34) | 164 | 815 |
| 1,152 | 344 (2.39) | 144 | 675 (2.49) | 271 | 1,331 |
| 1,728 | 744 (2.62) | 284 | 1,298 (2.37) | 548 | 2,501 |
| 2,560 | 1,560 (3.28) | 475 | 2,552 (2.47) | 1,035 | 4,555 |
| 3,840 | 3,160 (3.48) | 909 | 5,151 (2.69) | 1,918 | 7,164 |
| 5,760 | 6,346 (3.51) | 1,808 | 11,029 (3.15) | 3,501 | 13,492 |
| 8,640 | 12,857 (3.74) | 3,442 | 21,309 (3.17) | 6,714 | 27,464 |
| 12,928 | 25,187 (3.91) | 6,443 | 41,357 (3.15) | 13,139 | 46,683 |
| 19,392 | 45,896 (4.08) | 11,259 | 85,439 (3.42) | 24,947 | 98,318 |
| 29,056 | 86,869 (4.39) | 19,792 | 163,847 (3.43) | 47,781 | 170,184 |
| 43,584 | 167,094 (4.62) | 36,140 | 324,076 (3.75) | 86,320 | 343,604 |
| 65,344 | 301,102 (4.64) | 64,935 | 615,144 (3.95) | 155,886 | 733,223 |
| 97,984 | 560,517 (4.80) | 116,775 | 1,169,802 (4.61) | 253,836 | 1,245,340 |
| 146,944 | 1,023,691 (5.25) | 195,140 | 2,227,486 (5.19) | 429,314 | 2,623,256 |
| 220,416 | 1,900,737 (5.55) | 342,606 | 4,183,645 (5.40) | 775,161 | 4,619,846 |
| 330,624 | 3,478,172 (6.39) | 544,022 | 7,872,346 (5.96) | 1,321,282 | 9,116,847 |
| 495,936 | 6,253,502 (7.55) | 827,776 | 14,731,449 (6.98) | 2,110,956 | 16,691,636 |
| 743,872 | 11,773,670 (10.2) | 1,149,459 | 27,182,569 (8.70) | 3,123,205 | 31,657,554 |
| 1,000,000 | 17,932,086 (9.89) | 1,813,681 | 42,657,374 (9.02) | 4,727,741 | 50,207,262 |

Multiplication grows as Toom-3's n^1.47 above its threshold, whereas GMP
uses hand-tuned assembly kernels and switches to higher-order Toom and
FFT at large sizes; that is why the multiple of GMP widens across the
size range rather than staying flat. Division, by Burnikel and Ziegler's
recursion from 48 limbs of 64 bits, takes about two to two and a half
multiplications' time at large sizes. Decimal text in these runs, by halves from 30
limbs over that division, takes about one to one and a third divisions'
time (D4400).
