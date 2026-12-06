# numeric/fractional against exact and MPFR values

`numeric/fractional`'s routines are integer arithmetic, so a result is the
same bits on every target, and each is held to a reference computed
outside the program under test:

- **The routines that round once**, the arithmetic, the conversions, the
  square root, the reciprocal, the dot product and the FIR filter, have
  one right answer, which Python's exact rationals give. Their results
  must agree bit for bit.
- **The elementary functions**, `sin`, `cos`, `tan`, `atan`, `atan2`,
  `exp` and `log`, are held to MPFR's values at 160 bits, computed in
  half-turns by MPFR's `sinpi`, `cospi`, `tanpi`, `atanpi` and `atan2pi`,
  and their error is counted in units of the result's last place, against
  the exact value brought into the format's range; an angle's is counted
  modulo a whole turn, and a `scaled` result's in units of its fraction.

Three kinds of evidence come from here:

- **The `fractional-*` runtime fixtures**, which run on every target a
  runtime fixture runs on, the firmware lanes' included. Each holds
  tables of operands and their reference and exits 42 only when every
  result is the exact one, or within the stated error of MPFR's value,
  counted in 1/256 of a unit; the elementary tables hold the ends of the
  range, random inputs and those of a larger random pool whose exact
  values lie nearest a rounding boundary. The q15 sweeps then run the
  routine over every q15 input, every 16th on firmware, and compare the
  digest of the results with the one the host's checked results give.
- **`measure`**, every q15 input of each one-argument routine and a
  million random operands, with the ends of the range, otherwise, run on
  the host and checked against the references.
- **The timing workloads** `runtime/firmware-fractional-q15`, `-q31` and
  `-f32`, `runtime/firmware-fractional-angle-q15`, `-q31` and `-f32`, and
  `runtime/firmware-fractional-sine-q15` and `-q31`, which
  docs/measurement.md's firmware set times on every board; sine has no f32
  workload, since `math.sin` alone passes RV32's 32 KiB at `none`.

## Files

| file | what it is |
|---|---|
| `oracle.c` | the MPFR program: reads `FUNCTION BITS A [B]` lines and writes each exact value as a hexadecimal float |
| `evaluate.ldn` | the program `measure` and `fixtures` run on the host: records of an operation's number and two operands in, its result and power out |
| `../../../scripts/fractional_oracle.py` | the references, the measurement and the fixtures' writer |

## Commands

Inside `nix develop`:

```sh
python3 scripts/fractional_oracle.py measure [--count N]
python3 scripts/fractional_oracle.py fixtures [NAME...]
python3 scripts/fractional_oracle.py constants
```

`fixtures` writes the seven `fractional-*` fixtures, checking every row
and sweep against its reference as it goes, and puts each in `refine
fmt`'s layout; a new one is then made known with `scripts/add_fixture.py`.
`constants` prints the fractions of 2^32 that numeric/fractional/wide.ldn
holds. The oracle is built against the MPFR and GMP of `flake.lock`'s
nixpkgs, which `nix build --inputs-from .` fetches, or the prefixes
`$LANDIN_MPFR` and `$LANDIN_GMP` name.

## Measured error

`measure --count 1000000` on Linux x86-64, in units of the last place,
the larger of two runs with different seeds; each doc comment states the
figure rounded up:

| routine | q15, every input | q31, a million random inputs |
|---|---|---|
| `sin` | 0.49997, correctly rounded | 1.51 (stated 1.6) |
| `cos` | 0.49997, correctly rounded | 1.56 (stated 1.6) |
| `tan` | 0.49993, correctly rounded | 3.35 (stated 3.4) |
| `atan` | 0.49998, correctly rounded | 1.06 (stated 1.1) |
| `atan2` | 0.500003 on a million random pairs, 3 of them not correctly rounded (stated 0.501) | 1.07 (stated 1.1) |
| `exp` | 0.499998, correctly rounded | 0.96 (stated 1) |
| `log` | 0.49998, correctly rounded | 0.81 (stated 0.9) |

Every other routine gave the exact result for every input tried.

## Cost on Cortex-M0

Instructions a call executes on the Cortex-M0 reference at `speed/auto`,
measured by programs that call each routine 200 times over a spread of
inputs, against the same function in soft float through `core/math`:

| routine | q15 | q31 | f32 in software |
|---|---|---|---|
| multiply | 229 | 502 | 115 |
| square root | 255 | 1,635 | 4,500 |
| sine | 832 | 1,020 | 3,157 |
| tangent | 955 | 1,206 | 4,264 |
| `atan2` | 1,791 | 1,788 | 3,699 |
| `exp` | 1,226 | 1,452 | 1,763 |
| `log` | 3,123 | 3,273 | 2,488 |

A fraction crosses every call as an aggregate, as D213 passes a distinct
type, which is most of a multiply's cost; `log` divides 64-bit integers,
which Cortex-M0 does in software. The timing workloads give the boards'
cycles for the same work; on this reference at `speed/auto` the signal
block takes 0.56 M instructions at q15, 0.83 M at q31 and 0.86 M in soft
float, 64 `atan2`s 0.15 M at either width and 0.29 M in soft float, and
64 sines 0.08 M at either width.
