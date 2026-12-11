#!/usr/bin/env python3
"""numeric/fractional against exact and MPFR values.

    python3 scripts/fractional_oracle.py constants
    python3 scripts/fractional_oracle.py measure [--count N] [--seed S] [--output FILE]
    python3 scripts/fractional_oracle.py fixtures [--refine REFINE]

compiler/tests/fractional/README.md describes the method.  `constants`
prints the fractions of 2^32 numeric/fractional/wide.ldn holds.
`measure` runs compiler/tests/fractional/evaluate.ldn on the host over
every q15 input of each one-argument routine, and over N random inputs
and the ends of the range otherwise, and holds each result to its
reference: Python's exact rationals for the routines that round once,
which must agree bit for bit, and MPFR's sinpi, cospi, tanpi, atanpi,
atan2pi, exp and log for the elementary functions, whose largest error
it reports in units of the last place.  `fixtures` writes the
`fractional-*` runtime fixtures from the same references.  Run it inside
`nix develop`: MPFR comes from the pinned nixpkgs, as for
scripts/math_oracle.py.
"""

import argparse
from decimal import Decimal, getcontext
from fractions import Fraction
import json
import math
import os
from pathlib import Path
import random
import shutil
import struct
import subprocess
import sys

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))

import lane_refine  # noqa: E402

HERE = ROOT / 'compiler/tests/fractional'
FIXTURES = ROOT / 'compiler/tests/fixtures/runtime'

#  The operations' numbers in evaluate.ldn: q15's, and q31's from 32.
OPERATIONS = ('add', 'subtract', 'negate', 'abs', 'multiply', 'divide', 'shift', 'sqrt',
              'reciprocal', 'sin', 'cos', 'tan', 'atan', 'atan2', 'exp', 'log',
              'from_f32', 'from_f64', 'to_f32', 'to_f64', 'narrow', 'widen')
NUMBER = {name: i for i, name in enumerate(OPERATIONS)}
BINARY = ('add', 'subtract', 'multiply', 'divide', 'shift', 'atan2')
ELEMENTARY = ('sin', 'cos', 'tan', 'atan', 'atan2', 'exp', 'log')
SCALED = ('reciprocal', 'exp', 'log')


class Failure(Exception):
    """A refusal to report on one line."""


# --- References -------------------------------------------------------------

def lowest(bits):
    return -(1 << bits)


def highest(bits):
    return (1 << bits) - 1


def saturate(v, bits):
    return max(lowest(bits), min(highest(bits), v))


def half_up(q):
    """The integer nearest the rational q, a tie upward."""
    return math.floor(q + Fraction(1, 2))


def float_bits_64(x):
    return struct.unpack('<Q', struct.pack('<d', x))[0]


def float_bits_32(x):
    return struct.unpack('<I', struct.pack('<f', x))[0]


def from_bits_64(v):
    return struct.unpack('<d', struct.pack('<Q', v))[0]


def from_bits_32(v):
    return struct.unpack('<f', struct.pack('<I', v & 0xffffffff))[0]


def normalized(value, bits):
    """A nonzero rational as (fraction, power): the fraction's magnitude in
    [1/2, 1), rounded to `bits` with a tie upward."""
    magnitude = abs(value)
    power = magnitude.numerator.bit_length() - magnitude.denominator.bit_length()
    while magnitude >= Fraction(2) ** power:
        power += 1
    while magnitude < Fraction(2) ** (power - 1):
        power -= 1
    raw = half_up(value / Fraction(2) ** power * (1 << bits))
    if abs(raw) == 1 << bits:
        raw //= 2
        power += 1
    return raw, power


def exact(name, bits, a, b):
    """The result of an operation that rounds once: (first, second) as
    evaluate.ldn writes them, a float as its bits."""
    one = 1 << bits
    if name == 'add':
        return saturate(a + b, bits), 0
    if name == 'subtract':
        return saturate(a - b, bits), 0
    if name == 'negate':
        return saturate(-a, bits), 0
    if name == 'abs':
        return saturate(abs(a), bits), 0
    if name == 'multiply':
        return saturate(half_up(Fraction(a * b, one)), bits), 0
    if name == 'divide':
        if b == 0:
            return (highest(bits) if a > 0 else lowest(bits) if a < 0 else 0), 0
        return saturate(half_up(Fraction(a * one, b)), bits), 0
    if name == 'shift':
        if b < -(bits + 2):
            #  Below half the last place, which 2^b need not be formed for.
            return 0, 0
        if b > bits + 1:
            return saturate(a * (1 << (bits + 2)), bits), 0
        return saturate(half_up(Fraction(a) * Fraction(2) ** b), bits), 0
    if name == 'sqrt':
        if a <= 0:
            return 0, 0
        n = a << bits
        root = math.isqrt(n)
        if n - root * root > root:
            root += 1
        return saturate(root, bits), 0
    if name == 'reciprocal':
        if a == 0:
            return highest(bits), bits + 2
        return normalized(Fraction(one, a), bits)
    if name in ('from_f32', 'from_f64'):
        x = from_bits_32(a) if name == 'from_f32' else from_bits_64(a)
        if x != x:
            return 0, 0
        if math.isinf(x):
            return (highest(bits) if x > 0 else lowest(bits)), 0
        return saturate(half_up(Fraction(x) * one), bits), 0
    if name == 'to_f32':
        return float_bits_32(a / one), 0
    if name == 'to_f64':
        return float_bits_64(a / one), 0
    if name == 'narrow':
        return saturate(half_up(Fraction(a, 1 << 16)), 15), 0
    if name == 'widen':
        return a << 16, 0
    raise Failure('no exact reference for ' + name)


def parse_hex(text):
    """A C99 hexadecimal float, or an infinity, as a rational."""
    text = text.strip()
    if text in ('inf', '-inf'):
        return text
    sign = -1 if text.startswith('-') else 1
    text = text.lstrip('-')
    if not text.startswith('0x'):
        raise Failure('unreadable oracle value ' + text)
    mantissa, exponent = text[2:].split('p')
    whole, _, fraction = mantissa.partition('.')
    digits = int(whole + fraction, 16)
    return sign * Fraction(digits) * Fraction(2) ** (int(exponent) - 4 * len(fraction))


def error_units(name, bits, got, exact_value):
    """The error of an elementary function's result in units of its last
    place, against the exact value brought into the format's range; an
    angle's modulo a whole turn."""
    first, power = got
    unit = Fraction(1, 1 << bits)
    if name in SCALED:
        if isinstance(exact_value, str):
            raise Failure('%s gave an infinity' % name)
        value = first * unit * Fraction(2) ** power
        return abs(value - exact_value) / (unit * Fraction(2) ** power)
    if isinstance(exact_value, str):
        exact_value = highest(bits) * unit if exact_value == 'inf' else lowest(bits) * unit
    if name == 'atan2':
        difference = first * unit - exact_value
        while difference > 1:
            difference -= 2
        while difference < -1:
            difference += 2
        return abs(difference) / unit
    clamped = max(lowest(bits) * unit, min(highest(bits) * unit, exact_value))
    return abs(first * unit - clamped) / unit


# --- Running ------------------------------------------------------------------

def nix_prefix(attribute):
    found = subprocess.run(
        ['nix', 'build', '--inputs-from', str(ROOT), 'nixpkgs#' + attribute,
         '--no-link', '--print-out-paths'],
        capture_output=True, text=True, check=False)
    if found.returncode != 0:
        raise Failure('nix build nixpkgs#%s failed; name the prefixes with $LANDIN_MPFR'
                      ' and $LANDIN_GMP instead:\n%s' % (attribute, found.stderr))
    return Path(found.stdout.split()[-1])


def build_directory():
    tag = os.environ.get('LANDIN_BUILD_TAG', 'host')
    out = ROOT / 'compiler/ada/build' / tag / 'fractional'
    out.mkdir(parents=True, exist_ok=True)
    return out


def build_oracle():
    source = HERE / 'oracle.c'
    binary = build_directory() / 'oracle'
    if binary.exists() and binary.stat().st_mtime >= source.stat().st_mtime:
        return binary
    if os.environ.get('LANDIN_MPFR') and os.environ.get('LANDIN_GMP'):
        mpfr_include = mpfr_lib = Path(os.environ['LANDIN_MPFR'])
        gmp_include = gmp_lib = Path(os.environ['LANDIN_GMP'])
    else:
        mpfr_include, mpfr_lib = nix_prefix('mpfr.dev'), nix_prefix('mpfr.out')
        gmp_include, gmp_lib = nix_prefix('gmp.dev'), nix_prefix('gmp.out')
    compiler = shutil.which('cc') or shutil.which('clang')
    if compiler is None:
        raise Failure('no C compiler on PATH: run inside nix develop')
    command = [compiler, '-O2', '-o', str(binary), str(source),
               '-I%s/include' % mpfr_include, '-I%s/include' % gmp_include,
               '-L%s/lib' % mpfr_lib, '-L%s/lib' % gmp_lib,
               '-Wl,-rpath,%s/lib' % mpfr_lib, '-Wl,-rpath,%s/lib' % gmp_lib,
               '-lmpfr', '-lgmp']
    built = subprocess.run(command, capture_output=True, text=True, check=False)
    if built.returncode != 0:
        raise Failure('building the oracle failed:\n' + built.stderr)
    return binary


def default_refine():
    found = sorted(ROOT.glob('compiler/ada/build/*/*/bin/refine'),
                   key=lambda path: path.stat().st_mtime)
    if not found:
        raise Failure('no refine: build one with ./scripts/dev-build.sh, or name one'
                      ' with --refine')
    return found[-1]


def build_evaluate(refine):
    binary = build_directory() / 'evaluate'
    command = [str(refine), 'compile', '--optimize=speed', '--root', str(ROOT),
               str(HERE / 'evaluate.ldn'), '-o', str(binary)]
    built = subprocess.run(command, capture_output=True, text=True, cwd=ROOT, check=False)
    if built.returncode != 0:
        raise Failure('compiling evaluate.ldn failed:\n' + built.stdout + built.stderr)
    return binary


def evaluate(binary, records):
    """Each record (name, bits, a, b) run through the program: (first,
    second) with the fraction read back as signed."""
    payload = bytearray()
    for name, bits, a, b in records:
        op = NUMBER[name] + (32 if bits == 31 and name not in ('narrow', 'widen') else 0)
        payload += struct.pack('<QQQ', op, a & (2 ** 64 - 1), b & (2 ** 64 - 1))
    done = subprocess.run([str(binary)], input=bytes(payload), capture_output=True,
                          check=False)
    if done.returncode != 0 or len(done.stdout) != 16 * len(records):
        raise Failure('evaluate exited %d with %d bytes for %d records'
                      % (done.returncode, len(done.stdout), len(records)))
    results = []
    for i, (name, bits, a, b) in enumerate(records):
        first, second = struct.unpack_from('<QQ', done.stdout, 16 * i)
        if name not in ('to_f32', 'to_f64'):
            first = first - (1 << 64) if first >= 1 << 63 else first
        second = second - (1 << 64) if second >= 1 << 63 else second
        results.append((first, second))
    return results


def mpfr(binary, records):
    """MPFR's exact value of each elementary record."""
    lines = ''.join('%s %d %d %d\n' % (name, bits, a, b) for name, bits, a, b in records)
    done = subprocess.run([str(binary)], input=lines, capture_output=True, text=True,
                          check=False)
    if done.returncode != 0:
        raise Failure('the oracle failed:\n' + done.stderr)
    values = done.stdout.split()
    if len(values) != len(records):
        raise Failure('the oracle wrote %d values for %d records' % (len(values), len(records)))
    return [parse_hex(v) for v in values]


# --- Inputs -------------------------------------------------------------------

def edges(bits):
    one = 1 << bits
    found = {0, 1, -1, 2, -2, one // 2, -one // 2, one // 4, -one // 4, one // 2 + 1,
             one // 2 - 1, highest(bits), highest(bits) - 1, lowest(bits), lowest(bits) + 1,
             one // 3, -one // 3, one // 8, 3 * one // 4, -3 * one // 4}
    return sorted(found)


def inputs(name, bits, count, source):
    """The (a, b) pairs an operation is measured on at a width."""
    if name == 'narrow':
        values = edges(31) + [source.randint(lowest(31), highest(31)) for _ in range(count)]
        values += [(k << 16) + (1 << 15) for k in (-3, -2, -1, 0, 1, 2, 3)]
        return [(v, 0) for v in values]
    if name in ('from_f32', 'from_f64'):
        floats = [0.0, -0.0, 1.0, -1.0, 0.5, -0.5, 1.5, -1.5, math.inf, -math.inf, math.nan,
                  5e-324, -5e-324, 1e-30, 2.0 ** -(bits + 1), -(2.0 ** -(bits + 1)),
                  3 * 2.0 ** -(bits + 1), -3 * 2.0 ** -(bits + 1),
                  1 - 2.0 ** -(bits + 1), -1 + 2.0 ** -(bits + 1), 1 - 2.0 ** -(bits + 2)]
        floats += [source.uniform(-1.25, 1.25) for _ in range(count)]
        floats += [(source.randint(lowest(bits), highest(bits)) + 0.5) / (1 << bits)
                   for _ in range(count // 8)]
        if name == 'from_f32':
            return [(float_bits_32(x), 0) for x in floats]
        return [(float_bits_64(x), 0) for x in floats]
    if bits == 15 and name not in BINARY:
        return [(a, 0) for a in range(lowest(15), highest(15) + 1)]
    if name == 'shift':
        values = [(a, p) for a in edges(bits) for p in (-40, -33, -32, -17, -16, -15, -2, -1,
                                                        0, 1, 2, 15, 16, 17, 32, 33)]
        values += [(source.randint(lowest(bits), highest(bits)), source.randint(-36, 36))
                   for _ in range(count)]
        return values
    if name in BINARY:
        values = [(a, b) for a in edges(bits) for b in edges(bits)]
        values += [(source.randint(lowest(bits), highest(bits)),
                    source.randint(lowest(bits), highest(bits))) for _ in range(count)]
        if name == 'atan2':
            small = [(source.randint(-50, 50), source.randint(-50, 50)) for _ in range(count // 8)]
            values += small
        return values
    values = edges(bits) + [source.randint(lowest(bits), highest(bits)) for _ in range(count)]
    if name in ('sin', 'cos', 'tan', 'log', 'sqrt', 'reciprocal', 'atan', 'exp'):
        values += [source.randint(-200, 200) for _ in range(count // 16)]
        values += [highest(bits) - source.randint(0, 200) for _ in range(count // 16)]
    return [(v, 0) for v in values]


# --- Commands -----------------------------------------------------------------

def constants():
    getcontext().prec = 70
    tiny = Decimal(10) ** -68

    def arctan_inverse(n):
        x = Decimal(1) / n
        total, term, k, sign = Decimal(0), x, 1, 1
        while term > tiny:
            total += sign * term / k
            term *= x * x
            k += 2
            sign = -sign
        return total

    def arctan(x):
        x = Decimal(x)
        ratio = x * x / (1 + x * x)
        total, term, n = Decimal(0), x / (1 + x * x), 0
        while abs(term) > tiny:
            total += term
            n += 1
            term = term * ratio * (2 * n) / (2 * n + 1)
        return total

    def ln_2():
        x = Decimal(1) / 3
        total, term, k = Decimal(0), x, 1
        while term > tiny:
            total += term / k
            term *= x * x
            k += 2
        return 2 * total

    pi = 4 * (4 * arctan_inverse(5) - arctan_inverse(239))
    quarter = pi / 4

    def units(v):
        return int((Decimal(v) * Decimal(2) ** 32 + Decimal('0.5')).to_integral_value(
            rounding='ROUND_FLOOR'))

    def show(name, values):
        print('%s: %s' % (name, ', '.join(hex(units(v)) for v in values)))

    show('sine_terms', [quarter ** (2 * k + 1) / math.factorial(2 * k + 1) for k in range(6)])
    show('cosine_terms', [quarter ** (2 * k) / math.factorial(2 * k) for k in range(1, 6)])
    show('exponential_terms', [Decimal(1) / math.factorial(k) for k in range(2, 10)])
    show('odd_terms', [Decimal(1) / (2 * k + 1) for k in range(1, 6)])
    show('arctangent_eighths', [arctan(Decimal(k) / 8) for k in range(9)])
    show('one_over_pi', [1 / pi])
    show('ln_2', [ln_2()])
    show('sqrt_half', [Decimal(2).sqrt() / 2])
    print('ln 2 / 2 as a fraction of 2^31: %d' % int(ln_2() / 2 * 2 ** 31 + Decimal('0.5')))


def measure(args):
    refine = Path(args.refine) if args.refine else default_refine()
    program = build_evaluate(refine)
    oracle = build_oracle()
    source = random.Random(args.seed)
    report = {}
    failed = []
    for bits in (15, 31):
        for name in OPERATIONS:
            if name in ('narrow', 'widen') and bits == 31:
                continue
            pairs = inputs(name, bits, args.count, source)
            records = [(name, bits, a, b) for a, b in pairs]
            got = evaluate(program, records)
            key = '%s q%d' % (name, bits)
            if name in ELEMENTARY:
                if name == 'log':
                    keep = [i for i, (a, _) in enumerate(pairs) if a > 0]
                    for i, (a, _) in enumerate(pairs):
                        if a <= 0 and got[i] != (lowest(bits), 5 if bits == 15 else 6):
                            failed.append('%s(%d) gave %s' % (key, a, got[i]))
                elif name == 'atan2':
                    keep = [i for i, (a, b) in enumerate(pairs) if (a, b) != (0, 0)]
                    for i, (a, b) in enumerate(pairs):
                        if (a, b) == (0, 0) and got[i][0] != 0:
                            failed.append('%s(0, 0) gave %s' % (key, got[i]))
                else:
                    keep = list(range(len(pairs)))
                values = mpfr(oracle, [records[i] for i in keep])
                worst, where, misrounded = Fraction(0), None, 0
                for i, value in zip(keep, values):
                    if name in ('exp', 'log'):
                        first, power = got[i]
                        if not (1 << (bits - 1)) <= abs(first) < (1 << bits):
                            failed.append('%s(%d) is not normalized: %s' % (key, pairs[i][0],
                                                                            got[i]))
                    err = error_units(name, bits, got[i], value)
                    if err > Fraction(1, 2):
                        misrounded += 1
                    if err > stated(name, bits):
                        failed.append('%s%s is %.6f units off, past its stated %s'
                                      % (key, pairs[i], float(err), float(stated(name, bits))))
                    if err > worst:
                        worst, where = err, pairs[i]
                report[key] = dict(inputs=len(pairs), error=float(worst), at=where,
                                   misrounded=misrounded)
                print('%-14s %8d inputs  error %.12f units at %s, %d not correctly rounded'
                      % (key, len(pairs), float(worst), where, misrounded))
            else:
                wrong = [(pairs[i], got[i], exact(name, bits, *pairs[i]))
                         for i in range(len(pairs))
                         if got[i] != exact(name, bits, *pairs[i])]
                report[key] = dict(inputs=len(pairs), wrong=len(wrong))
                print('%-14s %8d inputs  %s' % (key, len(pairs),
                                                'exact' if not wrong else '%d wrong' % len(wrong)))
                for case in wrong[:5]:
                    failed.append('%s%s gave %s, not %s' % (key, case[0], case[1], case[2]))
    if args.output:
        Path(args.output).write_text(json.dumps(report, indent=1) + '\n', encoding='utf-8')
    for line in failed[:40]:
        print('FAILED ' + line)
    return 1 if failed else 0


# --- Fixtures -----------------------------------------------------------------

#  Each fixture: its tables, as (operation, width), and the q15 routines it
#  sweeps.  A sweep walks every q15 input on a hosted target and every
#  SWEEP_STRIDE-th on firmware, whose emulator runs give a program 20 s.
FIXTURE_SPECS = {
    'fractional-arithmetic': dict(
        field='i32',
        tables=[(name, bits) for bits in (15, 31)
                for name in ('add', 'subtract', 'negate', 'abs', 'multiply', 'divide', 'shift')]
        + [('narrow', 15), ('widen', 15)],
        summary='numeric/fractional\'s saturating and rounding arithmetic, widening and narrowing'
                ' give the exact result, rounded once with a tie upward and saturated, for each'
                ' table\'s ends of the range and random operands, at q15 and q31'),
    'fractional-conversions': dict(
        field='u64',
        tables=[(name, bits) for bits in (15, 31)
                for name in ('from_f32', 'from_f64', 'to_f32', 'to_f64')],
        summary='numeric/fractional\'s conversions from f32 and f64 give the nearest fraction,'
                ' saturated, and to f32 and f64 the exact or correctly rounded float, for'
                ' specials, halfway cases and random values, at q15 and q31'),
    'fractional-roots': dict(
        field='i32',
        tables=[(name, bits) for bits in (15, 31) for name in ('sqrt', 'reciprocal')],
        sweeps=('sqrt', 'reciprocal'),
        summary='numeric/fractional\'s square root and reciprocal are correctly rounded for each'
                ' table\'s ends of the range and random inputs at q15 and q31, and for every'
                ' q15 input by the digest of all their results; firmware walks every 16th'),
    'fractional-trigonometric': dict(
        field='i64',
        tables=[(name, bits) for bits in (15, 31) for name in ('sin', 'cos', 'tan', 'atan', 'atan2')],
        sweeps=('sin', 'cos', 'tan', 'atan'),
        summary='numeric/fractional\'s sin, cos, tan, atan and atan2 in half-turns are within half'
                ' a unit of MPFR\'s sinpi, cospi, tanpi, atanpi and atan2pi for the ends of the'
                ' range, random and hardest-to-round inputs at q15 and q31, and give the'
                ' results checked on the host for every q15 input, by their digest; firmware'
                ' walks every 16th'),
    'fractional-exponential': dict(
        field='i64',
        tables=[(name, bits) for bits in (15, 31) for name in ('exp', 'log')],
        sweeps=('exp', 'log'),
        summary='numeric/fractional\'s exp and log are within half a unit of the fraction of'
                ' MPFR\'s values for the ends of the range, random and hardest-to-round inputs'
                ' at q15 and q31, and give the results checked on the host for every q15'
                ' input, by their digest; firmware walks every 16th'),
}
SWEEP_STRIDE = 16
SIGNALS = {'fractional-signal-q15': (15,), 'fractional-signal-q31': (31,)}
TARGETS = ('linux-x86-64, linux-arm64, darwin-arm64, freebsd-x86-64, freebsd-arm64, linux-rv64,'
           ' cortex-m0, windows-x86-64, windows-arm64')
RANDOM_ROWS = 8
HARD_ROWS = 5
HARD_POOL = 4000
#  The error each elementary function's doc comment states, in units of
#  the last place: every q15 one but atan2, which takes two arguments and
#  is within 0.501, is correctly rounded, and a q31 one is within these.  A fixture holds a result within its bound of MPFR's
#  value, counted in 1/256 of a unit, and one more for the rounding of the
#  reference.
EIGHTHS = 8
STATED_Q31 = dict(sin=1.6, cos=1.6, tan=3.4, atan=1.1, atan2=1.1, exp=1, log=0.9)


def stated(name, bits):
    if bits == 15:
        return Fraction(501, 1000) if name == 'atan2' else Fraction(1, 2)
    return Fraction(str(STATED_Q31[name]))


def bound(name, bits):
    return int(stated(name, bits) * (1 << EIGHTHS)) + 1


def fnv(digest, byte):
    return ((digest ^ byte) * 0x01000193) & 0xffffffff


def sweep_digest(results):
    digest = 0x811c9dc5
    for first, second in results:
        for byte in (first & 0xff, (first >> 8) & 0xff, second & 0xff):
            digest = fnv(digest, byte)
    return digest


def q(bits):
    return 'fractional.q15' if bits == 15 else 'fractional.q31'


def raw(bits):
    return 'i16' if bits == 15 else 'i32'


def call(name, bits, a, b):
    """The Landin expression giving (first, second) as i64 for one
    operation on the i64 operands named `a` and `b`."""
    t, r = q(bits), raw(bits)
    arg_a = '%s(%s(%s))' % (t, r, a)
    arg_b = '%s(%s(%s))' % (t, r, b)
    if name in ('add', 'subtract', 'multiply', 'divide', 'atan2'):
        return 'i64(%s(fractional.%s(%s, %s)))' % (r, name, arg_a, arg_b), None
    if name == 'shift':
        return 'i64(%s(fractional.shift(%s, i32(%s))))' % (r, arg_a, b), None
    if name in ('negate', 'abs', 'sqrt', 'sin', 'cos', 'tan', 'atan'):
        return 'i64(%s(fractional.%s(%s)))' % (r, name, arg_a), None
    if name in SCALED:
        return 'got', 'scaled := fractional.%s(%s)' % (name, arg_a)
    if name == 'narrow':
        return 'i64(i16(fractional.narrow(fractional.q31(i32(%s)))))' % a, None
    if name == 'widen':
        return 'i64(i32(fractional.widen(fractional.q15(i16(%s)))))' % a, None
    raise Failure('no call for ' + name)


def conversion_call(name, bits, a):
    """A conversion's result as a u64 on the u64 operand `a`."""
    t, r = q(bits), raw(bits)
    if name == 'from_f32':
        return 'unsigned(i64(%s(fractional.from_f32(item: %s, x: from_32(%s)))))' % (r, t, a)
    if name == 'from_f64':
        return 'unsigned(i64(%s(fractional.from_f64(item: %s, x: from_64(%s)))))' % (r, t, a)
    if name == 'to_f32':
        return 'bits_32(fractional.to_f32(%s(%s(signed(%s)))))' % (t, r, a)
    return 'bits_64(fractional.to_f64(%s(%s(signed(%s)))))' % (t, r, a)


def rows_for(name, bits, source, pool_values=None):
    """A table's operands: the ends of the range and random ones."""
    pairs = inputs(name, bits, 4 * RANDOM_ROWS, source)
    if name in ('from_f32', 'from_f64'):
        fixed = pairs[:21]
        return fixed + source.sample(pairs[21:], RANDOM_ROWS)
    if name == 'shift':
        #  The ends of the i32 power among them: -2^31 had no negative
        #  until the review of 2026-12-10.
        chosen = [(a, p) for a in (1, -1, highest(bits), lowest(bits))
                  for p in (-2 ** 31, -bits - 2, -bits - 1, -1, 1, bits + 1, 2 ** 31 - 1)]
        return chosen + source.sample(pairs[len(edges(bits)) * 16:], RANDOM_ROWS)
    if name in BINARY:
        ends = (0, -1, highest(bits), lowest(bits), 1 << (bits - 1))
        chosen = [(a, b) for a in ends for b in ends]
        return chosen + [(source.randint(lowest(bits), highest(bits)),
                          source.randint(lowest(bits), highest(bits)))
                         for _ in range(RANDOM_ROWS)]
    ends = [(v, 0) for v in edges(bits)]
    if name == 'narrow':
        ends = [(v, 0) for v in edges(31)] + [((k << 16) + (1 << 15), 0) for k in (-2, -1, 0, 1)]
    return ends + [(source.randint(lowest(31 if name == 'narrow' else bits),
                                   highest(31 if name == 'narrow' else bits)), 0)
                   for _ in range(RANDOM_ROWS)]


def hard_rows(name, bits, source, program, oracle):
    """The inputs of a random pool whose exact results lie nearest a
    rounding boundary, the hardest to round."""
    if name == 'atan2':
        pool = [(source.randint(lowest(bits), highest(bits)),
                 source.randint(lowest(bits), highest(bits))) for _ in range(HARD_POOL)]
    elif name == 'log':
        pool = [(source.randint(1, highest(bits)), 0) for _ in range(HARD_POOL)]
    else:
        pool = [(source.randint(lowest(bits), highest(bits)), 0) for _ in range(HARD_POOL)]
    values = mpfr(oracle, [(name, bits, a, b) for a, b in pool])
    scored = []
    for pair, value in zip(pool, values):
        if isinstance(value, str):
            continue
        if name in SCALED:
            fraction, power = normalized(value, bits + 1)
            scaled_value = value / Fraction(2) ** power * (1 << bits)
        else:
            scaled_value = value * (1 << bits)
        distance = abs(scaled_value - math.floor(scaled_value) - Fraction(1, 2))
        scored.append((distance, pair))
    scored.sort()
    return [pair for _, pair in scored[:HARD_ROWS]]


def reference(name, bits, value):
    """An elementary table's reference: the exact value in 1/256 of a unit
    of the result, at the power the correctly rounded result has."""
    if name in SCALED:
        _, power = normalized(value, bits)
        return half_up(value / Fraction(2) ** power * (1 << (bits + EIGHTHS))), power
    if isinstance(value, str):
        value = Fraction(highest(bits), 1 << bits) if value == 'inf' else Fraction(lowest(bits), 1 << bits)
    if name != 'atan2':
        value = max(Fraction(lowest(bits), 1 << bits), min(Fraction(highest(bits), 1 << bits), value))
    return half_up(value * (1 << (bits + EIGHTHS))), 0


def landin_array(name, kind, values, per_line=4):
    width = {'i32': 11, 'i64': 20, 'u64': 18}[kind]
    if kind == 'u64':
        text = ['0x%016x' % (v & (2 ** 64 - 1)) for v in values]
    else:
        text = [str(v) for v in values]
    lines = []
    for i in range(0, len(text), per_line):
        lines.append('    ' + ', '.join(t.rjust(width) for t in text[i:i + per_line]))
    return '%s: [%d]%s = [\n%s]\n' % (name, len(values), kind, ',\n'.join(lines))


HELPERS = """
signed: (v: u64) -> (result: i64) =
    result = if v < 0x8000000000000000 then i64(v) else -i64(~v) - 1 end if
end signed

unsigned: (v: i64) -> (result: u64) =
    result = if v >= 0 then u64(v) else ~u64(-(v + 1)) end if
end unsigned

from_64: (bits: u64) -> (x: f64) =
    view: ptr f64 = ptr(usize(addr bits))
    x = view.val
end from_64

from_32: (bits: u64) -> (x: f32) =
    narrow: u32 = u32(bits & 0xffffffff)
    view: ptr f32 = ptr(usize(addr narrow))
    x = view.val
end from_32

bits_64: (x: f64) -> (bits: u64) =
    view: ptr u64 = ptr(usize(addr x))
    bits = view.val
end bits_64

bits_32: (x: f32) -> (bits: u64) =
    view: ptr u32 = ptr(usize(addr x))
    bits = u64(view.val)
end bits_32
"""


def write_fixture(name, spec, program, oracle, source):
    field = spec['field']
    tables = spec['tables']
    sweeps = spec.get('sweeps', ())
    elementary = any(n in ELEMENTARY for n, _ in tables)
    records = []
    lines = []
    for index, (op, bits) in enumerate(tables, start=1):
        pairs = rows_for(op, bits, source)
        if op in ELEMENTARY:
            pairs = [p for p in pairs if not (op == 'log' and p[0] <= 0)
                     and not (op == 'atan2' and p == (0, 0))]
            pairs += hard_rows(op, bits, source, program, oracle)
            got = evaluate(program, [(op, bits, a, b) for a, b in pairs])
            values = mpfr(oracle, [(op, bits, a, b) for a, b in pairs])
            for (a, b), mine, value in zip(pairs, got, values):
                ref, power = reference(op, bits, value)
                err = error_units(op, bits, mine, value)
                if err > stated(op, bits):
                    raise Failure('%s q%d(%d, %d) is %s units off' % (op, bits, a, b, float(err)))
                records += [index, a, b, ref, power]
        else:
            got = evaluate(program, [(op, bits, a, b) for a, b in pairs])
            for (a, b), mine in zip(pairs, got):
                want = exact(op, bits, a, b)
                if mine != want:
                    raise Failure('%s q%d(%d, %d) gave %s, not %s' % (op, bits, a, b, mine, want))
                records += [index, a, b, want[0], want[1]]
        lines.append('--  %d: %s at q%d, %d rows' % (index, op, bits, len(pairs)))
    digests = {}
    for stride in (1, SWEEP_STRIDE):
        found = []
        for op in sweeps:
            xs = list(range(lowest(15), highest(15) + 1, stride))
            got = evaluate(program, [(op, 15, x, 0) for x in xs])
            if op in ELEMENTARY:
                keep = [i for i, x in enumerate(xs) if not (op == 'log' and x <= 0)]
                values = mpfr(oracle, [(op, 15, xs[i], 0) for i in keep])
                for i, value in zip(keep, values):
                    if error_units(op, 15, got[i], value) > Fraction(1, 2):
                        raise Failure('%s q15(%d) is not correctly rounded' % (op, xs[i]))
            else:
                for x, mine in zip(xs, got):
                    if mine != exact(op, 15, x, 0):
                        raise Failure('%s q15(%d) gave %s' % (op, x, mine))
            found.append(sweep_digest(got))
        digests[stride] = found
    text = ['--  Generated by scripts/fractional_oracle.py: edit that and run',
            '--  `python3 scripts/fractional_oracle.py fixtures`, never this file.',
            '--  Each row is a table\'s number, two operands, and the result: for a',
            '--  routine that rounds once the exact one, which must agree, and for an',
            '--  elementary function MPFR\'s value in 1/256 of a unit, within half a',
            '--  unit of which it must lie.  The program exits 42 when every row holds',
            '--  and every sweep\'s digest is the one the host\'s checked results give,',
            '--  and otherwise with the number of the first table that did not, or 100',
            '--  and the sweep\'s.',
            'import numeric/fractional', '']
    text += lines + ['']
    text.append(HELPERS.strip('\n'))
    text.append('')
    text.append(landin_array('cases', field, records, 5))
    if elementary:
        text.append('--  Each table\'s bound, in 1/256 of a unit.')
        text.append(landin_array('bounds', 'i64', [bound(op, bits) for op, bits in tables], 8))
    text += build_apply(tables, field)
    if sweeps:
        text += build_sweeps(sweeps, digests)
    text += build_main(field, elementary, bool(sweeps), tables)
    directory = FIXTURES / name
    directory.mkdir(parents=True, exist_ok=True)
    (directory / 'main.ldn').write_text('\n'.join(text).rstrip('\n') + '\n', encoding='utf-8')
    meta = ['class: runtime', 'profiles: standard', 'summary: ' + spec['summary'],
            'program: main.ldn', 'root: ../../../../..', 'status: 42', 'targets: ' + TARGETS,
            'constructs: 0150, 0290, 0320, 0650']
    (directory / 'fixture.meta').write_text('\n'.join(meta) + '\n', encoding='utf-8')
    print('wrote %s: %d tables, %d rows' % (name, len(tables), len(records) // 5))


def build_apply(tables, field):
    """`apply`: one table's operation on a row's operands."""
    if field == 'u64':
        out = ['apply: (table: u64, a: u64) -> (first: u64) =', '    first = 0']
        keyword = 'if'
        for index, (op, bits) in enumerate(tables, start=1):
            out.append('    %s table == %d then' % (keyword, index))
            out.append('        first = %s' % conversion_call(op, bits, 'a'))
            keyword = 'elsif'
        out += ['    end if', 'end apply', '']
        return out
    out = ['apply: (table: i64, a: i64, b: i64) -> (first: i64, second: i64) =',
           '    first = 0', '    second = 0']
    keyword = 'if'
    for index, (op, bits) in enumerate(tables, start=1):
        expression, setup = call(op, bits, 'a', 'b')
        out.append('    %s table == %d then' % (keyword, index))
        if setup:
            out.append('        ' + setup)
            out.append('        first = i64(%s(scaled.fraction))' % raw(bits))
            out.append('        second = i64(scaled.power)')
        else:
            out.append('        first = ' + expression)
        keyword = 'elsif'
    out += ['    end if', 'end apply', '']
    return out


def build_sweeps(sweeps, digests):
    out = ['--  Firmware walks every %dth q15 input, within the emulator\'s session; a'
           % SWEEP_STRIDE, '--  hosted target walks them all.',
           'fixed if compiler.os == freestanding then',
           '    stride: i64 = %d' % SWEEP_STRIDE,
           '    ' + landin_array('digests', 'u64', digests[SWEEP_STRIDE]).replace('\n', '\n    ').rstrip(),
           'else', '    stride: i64 = 1',
           '    ' + landin_array('digests', 'u64', digests[1]).replace('\n', '\n    ').rstrip(),
           'end if', '',
           '--  FNV-1a, 32 bits: fold one byte into the digest.',
           'feed: (inout state: u32, value: i64) -> none =',
           '    state = (state ^ u32(unsigned(value) & 0xff)) *% 0x01000193',
           'end feed', '',
           'sweep_one: (which: usize, x: i64) -> (first: i64, second: i64) =',
           '    first = 0', '    second = 0']
    keyword = 'if'
    for index, op in enumerate(sweeps):
        expression, setup = call(op, 15, 'x', 'x')
        out.append('    %s which == %d then' % (keyword, index))
        if setup:
            out.append('        ' + setup)
            out.append('        first = i64(i16(scaled.fraction))')
            out.append('        second = i64(scaled.power)')
        else:
            out.append('        first = ' + expression)
        keyword = 'elsif'
    out += ['    end if', 'end sweep_one', '',
            'sweep: (which: usize) -> (digest: u32) =',
            '    mut state: u32 = 0x811c9dc5',
            '    mut x: i64 = -0x8000',
            '    while x <= 0x7fff do',
            '        (first: first, second: second) := sweep_one(which, x)',
            '        feed(state, first)',
            '        feed(state, first >> 8)',
            '        feed(state, second)',
            '        x = x + stride',
            '    end while',
            '    digest = state',
            'end sweep', '']
    return out


def build_main(field, elementary, sweeps, tables):
    out = ['public main: () -> (code: i32) =', '    code = 42']
    if field == 'u64':
        out += ['    for r in 0..<lenof cases / 5 do',
                '        table := cases[5 * r]',
                '        if apply(table, cases[5 * r + 1]) <> cases[5 * r + 3] then',
                '            code = i32(table)',
                '            return',
                '        end if',
                '    end for']
    else:
        out += ['    for r in 0..<lenof cases / 5 do',
                '        table := i64(cases[5 * r])',
                '        (first: first, second: second) := apply(table, i64(cases[5 * r + 1]),',
                '                                                i64(cases[5 * r + 2]))',
                '        want := i64(cases[5 * r + 3])',
                '        power := i64(cases[5 * r + 4])']
        if elementary:
            angle = [str(i) for i, (op, _) in enumerate(tables, start=1) if op == 'atan2']
            wide = [str(i) for i, (_, bits) in enumerate(tables, start=1) if bits == 31]
            out += ['        bits: i64 = %s' % ('if ' + ' or '.join('table == ' + w for w in wide)
                                                  + ' then 31 else 15 end if'
                                                  if wide else '15'),
                    '        mut units: i64 = first << %d' % EIGHTHS,
                    '        if second > power then',
                    '            units = units << (second - power)',
                    '        elsif second < power then',
                    '            units = units >> (power - second)',
                    '        end if',
                    '        %soff: i64 = units - want' % ('mut ' if angle else '')]
            if angle:
                out += ['        if %s then' % ' or '.join('table == ' + a for a in angle),
                        '            turn := i64(1) << (bits + %d)' % (EIGHTHS + 1),
                        '            if off > turn / 2 then',
                        '                off = off - turn',
                        '            elsif off < -(turn / 2) then',
                        '                off = off + turn',
                        '            end if',
                        '        end if']
            out += ['        limit := bounds[usize(table - 1)]',
                    '        if off > limit or off < -limit or second - power > 1 or power - second > 1 then',
                    '            code = i32(table)',
                    '            return',
                    '        end if']
        else:
            out += ['        if first <> want or second <> power then',
                    '            code = i32(table)',
                    '            return',
                    '        end if']
        out.append('    end for')
    if sweeps:
        out += ['    for which in 0..<lenof digests do',
                '        if u64(sweep(which)) <> digests[which] then',
                '            code = 100 + i32(which)',
                '            return',
                '        end if',
                '    end for']
    out += ['end main']
    return out


def exact_dot(xs, ys, bits):
    return saturate(half_up(Fraction(sum(a * b for a, b in zip(xs, ys)), 1 << bits)), bits)


def exact_fir(taps, state, block, bits):
    """One block's outputs and the state it leaves."""
    history = list(state) + list(block)
    kept = len(state)
    out = []
    for n in range(len(block)):
        total = sum(taps[k] * history[kept + n - k] for k in range(len(taps)))
        out.append(saturate(half_up(Fraction(total, 1 << bits)), bits))
    return out, history[len(history) - kept:] if kept else []


def signal_cases(bits, source):
    """Dot products and two FIR configurations at a width: the operands, as
    lists of integers, and their exact results."""
    low, high = lowest(bits), highest(bits)
    draw = lambda n: [source.randint(low, high) for _ in range(n)]
    dots = [([], []), ([1], [1 << (bits - 1)]), ([-1], [1 << (bits - 1)]),
            ([high] * 4, [high] * 4), ([low] * 4, [high] * 4), ([low] * 9, [low] * 9),
            (draw(5), draw(5)), (draw(33), draw(33))]
    small = 1 << (bits - 4)
    dots.append(([source.randint(-small, small) for _ in range(40)],
                 [source.randint(-small, small) for _ in range(40)]))
    dots = [(x, y, exact_dot(x, y, bits)) for x, y in dots]
    filters = []
    for count, blocks in ((5, (3, 12)), (1, (4,)), (8, (8, 2, 9))):
        taps = [source.randint(low // 4, high // 4) for _ in range(count)]
        state = [0] * (count - 1)
        runs = []
        for length in blocks:
            block = draw(length)
            out, state = exact_fir(taps, state, block, bits)
            runs.append((block, out))
        filters.append((taps, runs, state))
    return dots, filters


def write_signal(source, widths, fixture):
    lines = ['--  Generated by scripts/fractional_oracle.py: edit that and run',
             '--  `python3 scripts/fractional_oracle.py fixtures`, never this file.',
             '--  Dot products and FIR filters at q%d against the exact sums,' % widths[0],
             '--  rounded once with a tie upward and saturated, which Python\'s integers',
             '--  give: each check that fails exits with its own number, and 42 when',
             '--  all hold.  The operands are the integers of the fractions.',
             'import numeric/fractional', '']
    checks = []
    data = []
    number = 0
    for bits in widths:
        t, r = q(bits), raw(bits)
        dots, filters = signal_cases(bits, source)
        for i, (x, y, want) in enumerate(dots):
            name = 'dot_%d_%d' % (bits, i)
            data.append(landin_array(name + '_x', 'i64', x or [0], 6))
            data.append(landin_array(name + '_y', 'i64', y or [0], 6))
            number += 1
            checks.append((number, 'dot', bits, name, len(x), want))
        for i, (taps, runs, final) in enumerate(filters):
            name = 'fir_%d_%d' % (bits, i)
            data.append(landin_array(name + '_taps', 'i64', taps, 6))
            blocks = []
            for j, (block, out) in enumerate(runs):
                data.append(landin_array('%s_in_%d' % (name, j), 'i64', block, 6))
                data.append(landin_array('%s_out_%d' % (name, j), 'i64', out, 6))
                blocks.append(len(block))
            if final:
                data.append(landin_array(name + '_state', 'i64', final, 6))
            number += 1
            checks.append((number, 'fir', bits, name, (len(taps), blocks, len(final)), None))
    body = []
    for bits in widths:
        t, r = q(bits), raw(bits)
        body += ['load_%d: (values: []i64, into: []mut %s) -> none =' % (bits, t),
                 '    for i in 0..<lenof into do',
                 '        into[i] = %s(%s(values[i]))' % (t, r),
                 '    end for',
                 'end load_%d' % bits, '',
                 'same_%d: (got: []%s, want: []i64) -> (yes: bool) =' % (bits, t),
                 '    yes = true',
                 '    for i in 0..<lenof got do',
                 '        if i64(%s(got[i])) <> want[i] then' % r,
                 '            yes = false',
                 '        end if',
                 '    end for',
                 'end same_%d' % bits, '']
    body += ['--  The operands, the outputs and a filter\'s state, at each width: in',
             '--  module storage, which firmware has more of than stack.']
    body += ['mut %s%d: [40]%s = zeroed' % (n, bits, q(bits))
             for bits in widths for n in ('a', 'b', 'c', 's')]
    body.append('')
    main = []
    for number, kind, bits, name, shape, want in checks:
        a, b, c, st = ('a%d' % bits, 'b%d' % bits, 'c%d' % bits, 's%d' % bits)
        main += ['check_%d: () -> (ok: bool) =' % number, '    ok = false']
        if kind == 'dot':
            n = shape
            main += ['    load_%d(%s_x, %s[0..<%d])' % (bits, name, a, max(n, 1)),
                     '    load_%d(%s_y, %s[0..<%d])' % (bits, name, b, max(n, 1)),
                     '    return when i64(%s(fractional.dot(%s[0..<%d], %s[0..<%d]))) <> %d'
                     % (raw(bits), a, n, b, n, want)]
        else:
            count, blocks, final = shape
            main += ['    load_%d(%s_taps, %s[0..<%d])' % (bits, name, a, count),
                     '    for i in 0..<usize(%d) do' % max(count - 1, 1),
                     '        %s[i] = %s(0)' % (st, q(bits)), '    end for']
            for j, length in enumerate(blocks):
                main += ['    load_%d(%s_in_%d, %s[0..<%d])' % (bits, name, j, b, length),
                         '    fractional.fir(%s[0..<%d], %s[0..<%d], %s[0..<%d], %s[0..<%d])'
                         % (a, count, st, count - 1, b, length, c, length),
                         '    return when not same_%d(%s[0..<%d], %s_out_%d)'
                         % (bits, c, length, name, j)]
            if final:
                main += ['    return when not same_%d(%s[0..<%d], %s_state)' % (bits, st, final, name)]
        main += ['    ok = true', 'end check_%d' % number, '']
    main += ['public main: () -> (code: i32) =', '    code = 42']
    for number, *_ in checks:
        main += ['    if not check_%d() then' % number, '        code = %d' % number,
                 '        return', '    end if']
    main.append('end main')
    text = lines + data + body + main
    directory = FIXTURES / fixture
    directory.mkdir(parents=True, exist_ok=True)
    (directory / 'main.ldn').write_text('\n'.join(text).rstrip('\n') + '\n', encoding='utf-8')
    meta = ['class: runtime', 'profiles: standard',
            'summary: numeric/fractional\'s dot products and FIR filters at q%d give the'
            ' exact sums rounded once and saturated, a filter\'s state carried between blocks'
            ' longer and shorter than it' % widths[0],
            'program: main.ldn', 'root: ../../../../..', 'status: 42', 'targets: ' + TARGETS,
            'constructs: 0150, 0290, 0570, 0650']
    (directory / 'fixture.meta').write_text('\n'.join(meta) + '\n', encoding='utf-8')
    print('wrote %s: %d checks' % (fixture, len(checks)))


def fixtures(args):
    refine = Path(args.refine) if args.refine else default_refine()
    program = build_evaluate(refine)
    oracle = build_oracle()
    chosen = args.names or sorted(FIXTURE_SPECS) + list(SIGNALS)
    for name in chosen:
        source = random.Random(name)
        if name in SIGNALS:
            write_signal(source, SIGNALS[name], name)
        elif name in FIXTURE_SPECS:
            write_fixture(name, FIXTURE_SPECS[name], program, oracle, source)
        else:
            raise Failure('no fixture ' + name)
        laid = subprocess.run([str(refine), 'fmt', str(FIXTURES / name / 'main.ldn')],
                              capture_output=True, text=True, check=False)
        if laid.returncode != 0:
            raise Failure('refine fmt refused %s:\n%s' % (name, laid.stdout + laid.stderr))
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    commands = parser.add_subparsers(dest='command', required=True)
    commands.add_parser('constants')
    measured = commands.add_parser('measure')
    measured.add_argument('--count', type=int, default=20000)
    measured.add_argument('--seed', type=int, default=0x5eedf0)
    lane_refine.argument(measured, required=False, environment=True)
    measured.add_argument('--output')
    written = commands.add_parser('fixtures')
    lane_refine.argument(written, required=False, environment=True)
    written.add_argument('names', nargs='*')
    args = parser.parse_args()
    try:
        if args.command == 'constants':
            constants()
            return 0
        if args.command == 'measure':
            return measure(args)
        return fixtures(args)
    except Failure as failure:
        print('fractional_oracle: %s' % failure, file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
