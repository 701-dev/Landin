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
  one limb to a million bits.
- **The Cortex-M0 sizes** of the layers, read from the firmware lane's
  images of the fixtures.

A limb is 32 bits on every target (D2594), so every routine gives the
same limbs everywhere; the fixtures check it on each.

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

`fixtures` writes each `compiler/tests/fixtures/runtime/big-*` fixture,
or the ones named; a new one is then made known with
`scripts/add_fixture.py`. `time` compiles `timing.ldn` at `--optimize
speed` and prints a line for each length: its bits, and the nanoseconds a
multiplication, a division and a decimal text took.

## The fixtures

Each fixture holds one area, so that its image fits a small part where it
can. On the Cortex-M0 reference, whose probes link into 32 KiB of flash,
`compiler/tests/cortex-m/corpus.json` records a profile limit for each
image that does not fit, with its measured size; such a fixture leaves
`cortex-m0` out of its `targets:`, every profile that fits still runs
there, and the `mps2-an500` lane, with 4 MiB, runs every profile.

| fixture | what it checks | Cortex-M0 at `size/auto` |
|---|---|---|
| `big-limbs` | every routine of `core/big/limbs` but multiplication and division, results over an operand among them, decimal and hexadecimal text both ways, and text that is no number refused | 22,824 bytes; none/off over |
| `big-limbs-products` | products, quotients and decimal text of drawn operands from 1 to 320 limbs, on each side of the Karatsuba, Toom-3, recursive division and decimal halving thresholds, operands of all one bits among them, and quotients whose divisor's top limb is cut to three bits, a shift of 29 to 31, with quotients of one and two limbs that hosted targets divide without shifting (D5269) | 17,100 bytes, every profile |
| `big-integer` | sums, differences, comparison, sign, negation, absolute value | 17,108 bytes, every profile |
| `big-integer-products` | products, and products of drawn operands to 160 by 151 limbs, and by one limb at 64, 65 and 151, which x86-64 and arm64 take two limbs at a time (D5270) | 16,308 bytes, every profile |
| `big-integer-quotients` | both divisions, those of drawn operands, and those at which Algorithm D adds the divisor back, with a shift and without one | 24,900 bytes; none/off over |
| `big-integer-powers` | powers | 14,684 bytes, every profile |
| `big-integer-roots` | integer roots, of negative values at odd degrees | 25,576 bytes; none/off over |
| `big-integer-gcd` | the greatest common divisor, of numbers of three to seventeen limbs with common factors and of consecutive Fibonacci numbers among them, which take Lehmer's steps on the hosted targets, two limbs at a time on x86-64 and arm64 at odd and even lengths (D5100) | 17,632 bytes, every profile |
| `big-integer-modular` | the inverse modulo a modulus, the power modulo one | 28,336 bytes; none/off over |
| `big-integer-power-modulo` | powers modulo a modulus, in Montgomery's form on hosted targets: exponents at each window width's edges, even moduli and one of a single limb, and moduli of 17 to 64 limbs drawn in the program | 30,084 bytes; none/off over |
| `big-integer-bits` | and, or, exclusive or, complement, shifts, single bits, bit lengths, of negative values among them | 24,528 bytes; none/off over |
| `big-integer-conversion` | to and from `i64`, `u64`, `f64` and `f32`: the limits of each, ties to even, overflow to infinity | 21,240 bytes; none/off over |
| `big-integer-text` | decimal and hexadecimal text written and read back, and refusals | 20,688 bytes; none/off over |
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

`python3 scripts/big_oracle.py time` on Linux x86-64, one core of an AMD
EPYC host shared with other work, 2026-12-05, at `--optimize speed`:
nanoseconds per call.

| bits | multiply n by n | divide 2n by n | decimal text of n |
|---:|---:|---:|---:|
| 32 | 93 | 91 | 133 |
| 256 | 209 | 559 | 646 |
| 1,280 | 1,960 | 4,639 | 7,112 |
| 4,320 | 15,601 | 30,751 | 44,134 |
| 9,696 | 57,552 | 119,795 | 145,471 |
| 32,672 | 366,847 | 795,617 | 1,021,023 |
| 110,208 | 2,260,219 | 5,257,981 | 6,241,891 |
| 371,936 | 13,601,714 | 33,299,053 | 46,508,372 |
| 1,000,000 | 58,762,384 | 146,228,403 | 206,225,079 |

Multiplication grows as Toom-3's n^1.47 above its threshold. Division,
by Burnikel and Ziegler's recursion above 16 limbs, takes two to three
multiplications' time from a few limbs up; on 2026-11-26, when it was
Algorithm D alone, a division at a million bits took 2.13 s. Decimal text,
by halves above 20 limbs over that division, takes one to one and a half
divisions' time (D4400).
