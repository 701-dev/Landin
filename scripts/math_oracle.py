#!/usr/bin/env python3
"""core/math against MPFR and numeric/complex against MPC: the fixtures'
tables, and the larger runs.

    python3 scripts/math_oracle.py fixtures [NAME...]
    python3 scripts/math_oracle.py measure FUNCTION WIDTH [--count N] [--seed N]
    python3 scripts/math_oracle.py exhaustive FUNCTION [--jobs N]
    python3 scripts/math_oracle.py digest FUNCTION [--target T] [--runner P] [--jobs N]

`fixtures` writes each `math-*` and `complex-*` runtime fixture
compiler/tests/math/cases/*.json describes, or the ones named: a program
whose tables hold
inputs and MPFR's correctly rounded results, and which checks that every
result core/math gives is within the table's bound of it, counted in
representable floats, each part of a complex result on its own, on
every target the fixture names.  It writes
compiler/tests/math/evaluate.ldn too, the program the other two run.

`measure` draws COUNT inputs (a million by default) from the function's
domains in its fixture's description, or from those `--domain` names, runs them through evaluate.ldn on
this host, and prints MPFR's verdict as one JSON object: the largest
error in units in the last place and an input that gives it.
`exhaustive` does the same for every one of the 2^32 inputs of a
one-argument f32 function, split among JOBS processes.  `digest` hashes
those 2^32 results as a target gives them, compiled with `--target` and
run through `--runner`, such as qemu-aarch64, so that another target's
results are compared with the checked host's bit for bit.

The oracle is compiler/tests/math/oracle.c, built here against the MPFR,
MPC and GMP of flake.lock's nixpkgs, which `nix build --inputs-from .`
fetches, or of the prefixes $LANDIN_MPFR, $LANDIN_MPC and $LANDIN_GMP
name.  The
programs are compiled with `--refine`, $LANDIN_REFINE, or the refine this
checkout built last.  compiler/tests/math/README.md says what the
evidence is.
"""

import argparse
import concurrent.futures
import hashlib
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))

import lane_refine  # noqa: E402

MATH = ROOT / 'compiler/tests/math'
CASES = MATH / 'cases'
EVALUATE = MATH / 'evaluate.ldn'
FIXTURES = ROOT / 'compiler/tests/fixtures/runtime'

#  How many parts `digest` hashes apart, in order, whatever the job count.
DIGEST_PARTS = 256
#  How many parts `exhaustive` checks apart: small enough that MPFR's
#  slow regions, gamma's near zero and erfc's in [9, 17], spread out.
EXHAUSTIVE_PARTS = 1024

#  Every target a runtime fixture runs on; the Cortex-M, RV32 and Xtensa
#  firmware lanes take theirs from compiler/tests/cortex-m/corpus.json.
TARGETS = ('linux-x86-64, linux-arm64, darwin-arm64, freebsd-x86-64, '
           'freebsd-arm64, linux-rv64, cortex-m0, windows-x86-64, '
           'windows-arm64')

#  The functions the oracle knows, with their arity.
ARITY = {
    'sqrt': 1, 'cbrt': 1, 'hypot': 2, 'fma': 3, 'floor': 1, 'ceil': 1,
    'trunc': 1, 'round': 1, 'round_even': 1, 'remainder': 2,
    'remainder_nearest': 2, 'exp': 1, 'exp2': 1, 'expm1': 1, 'log': 1,
    'log2': 1, 'log10': 1, 'log1p': 1, 'pow': 2, 'sin': 1, 'cos': 1,
    'tan': 1, 'asin': 1, 'acos': 1, 'atan': 1, 'atan2': 2, 'sinh': 1,
    'cosh': 1, 'tanh': 1, 'asinh': 1, 'acosh': 1, 'atanh': 1, 'erf': 1,
    'erfc': 1, 'gamma': 1, 'log_gamma': 1,
    'log_beta': 2, 'gamma_lower': 2, 'gamma_upper': 2, 'gamma_lower_inverse': 2,
    'gamma_upper_inverse': 2, 'beta_lower': 3, 'beta_upper': 3,
    'beta_lower_inverse': 3, 'beta_upper_inverse': 3, 'digamma': 1,
    'inverse_erf': 1, 'inverse_erfc': 1, 'exponential_integral': 1,
    'bessel_j': 2, 'bessel_y': 2, 'bessel_i': 2, 'bessel_k': 2,
}

#  The functions numeric/special holds; the rest of ARITY are core/math's.
SPECIAL = ('log_beta', 'gamma_lower', 'gamma_upper', 'gamma_lower_inverse',
           'gamma_upper_inverse', 'beta_lower', 'beta_upper', 'beta_lower_inverse',
           'beta_upper_inverse', 'digamma', 'inverse_erf', 'inverse_erfc',
           'exponential_integral', 'bessel_j', 'bessel_y', 'bessel_i', 'bessel_k')


def qualified(fn):
    """FN as a program calls it."""
    if fn in COMPLEX:
        return fn
    return ('special.' if fn in SPECIAL else 'math.') + fn


#  The functions whose error the oracle measures against an envelope
#  where they have zeros (oracle.c says which); a table of one marked
#  `"envelope": true` carries each case's own bound in floats after its
#  result, which the oracle works out from the table's bound.
ENVELOPED = ('bessel_j', 'bessel_y', 'bessel_i', 'digamma')

#  numeric/complex's functions, by their shape: `z` a complex argument or
#  result, two floats, the real part first, and `r` a real one.
COMPLEX = {
    'complex.add': ('zz', 'z'), 'complex.subtract': ('zz', 'z'),
    'complex.multiply': ('zz', 'z'), 'complex.divide': ('zz', 'z'),
    'complex.negate': ('z', 'z'), 'complex.conjugate': ('z', 'z'),
    'complex.project': ('z', 'z'), 'complex.abs': ('z', 'r'),
    'complex.arg': ('z', 'r'), 'complex.from_polar': ('rr', 'z'),
    'complex.exp': ('z', 'z'), 'complex.log': ('z', 'z'),
    'complex.pow': ('zz', 'z'), 'complex.sqrt': ('z', 'z'),
    'complex.sin': ('z', 'z'), 'complex.cos': ('z', 'z'),
    'complex.tan': ('z', 'z'), 'complex.asin': ('z', 'z'),
    'complex.acos': ('z', 'z'), 'complex.atan': ('z', 'z'),
    'complex.sinh': ('z', 'z'), 'complex.cosh': ('z', 'z'),
    'complex.tanh': ('z', 'z'), 'complex.asinh': ('z', 'z'),
    'complex.acosh': ('z', 'z'), 'complex.atanh': ('z', 'z'),
}


def shape(fn):
    """FN's arguments and result, `z` complex and `r` real."""
    if fn in COMPLEX:
        return COMPLEX[fn]
    return ('r' * ARITY[fn], 'r')


def width_of(kinds):
    """How many floats the arguments or result KINDS take."""
    return sum(2 if kind == 'z' else 1 for kind in kinds)


def inputs_of(fn):
    return width_of(shape(fn)[0])


def outputs_of(fn):
    return width_of(shape(fn)[1])


def known(fn):
    return fn in ARITY or fn in COMPLEX


#  Each argument's name in the routine, for the generated calls.
PARAMETERS = {1: ('x',), 2: ('x', 'y'), 3: ('x', 'y', 'z')}
COMPLEX_PARAMETERS = {'z': ('z',), 'zz': ('z', 'w'), 'rr': ('magnitude', 'angle')}


class Failure(Exception):
    """A refusal to report on one line."""


def nix_prefix(attribute):
    found = subprocess.run(
        ['nix', 'build', '--inputs-from', str(ROOT), 'nixpkgs#' + attribute,
         '--no-link', '--print-out-paths'],
        capture_output=True, text=True, check=False)
    if found.returncode != 0:
        raise Failure('nix build nixpkgs#%s failed; name the prefixes with $LANDIN_MPFR,'
                      ' $LANDIN_MPC, $LANDIN_GMP and $LANDIN_FLINT instead:\n%s'
                      % (attribute, found.stderr))
    return Path(found.stdout.split()[-1])


def build_oracle():
    """The oracle, built once per source into the checkout's build tree."""
    source = MATH / 'oracle.c'
    tag = os.environ.get('LANDIN_BUILD_TAG', 'host')
    out = ROOT / 'compiler/ada/build' / tag / 'math'
    out.mkdir(parents=True, exist_ok=True)
    binary = out / 'oracle'
    if binary.exists() and binary.stat().st_mtime >= source.stat().st_mtime:
        return binary
    names = ('LANDIN_MPFR', 'LANDIN_MPC', 'LANDIN_GMP', 'LANDIN_FLINT')
    if all(os.environ.get(name) for name in names):
        mpfr_include = mpfr_lib = Path(os.environ['LANDIN_MPFR'])
        mpc_include = mpc_lib = Path(os.environ['LANDIN_MPC'])
        gmp_include = gmp_lib = Path(os.environ['LANDIN_GMP'])
        flint = Path(os.environ['LANDIN_FLINT'])
    else:
        mpfr_include, mpfr_lib = nix_prefix('mpfr.dev'), nix_prefix('mpfr.out')
        mpc_include = mpc_lib = nix_prefix('libmpc')
        gmp_include, gmp_lib = nix_prefix('gmp.dev'), nix_prefix('gmp.out')
        flint = nix_prefix('flint')
    compiler = shutil.which('cc') or shutil.which('clang')
    if compiler is None:
        raise Failure('no C compiler on PATH: run inside nix develop')
    command = [compiler, '-O2', '-o', str(binary), str(source),
               '-I%s/include' % mpfr_include, '-I%s/include' % mpc_include,
               '-I%s/include' % gmp_include, '-I%s/include' % flint,
               '-L%s/lib' % flint, '-Wl,-rpath,%s/lib' % flint,
               '-L%s/lib' % mpfr_lib, '-L%s/lib' % mpc_lib, '-L%s/lib' % gmp_lib,
               '-Wl,-rpath,%s/lib' % mpfr_lib, '-Wl,-rpath,%s/lib' % mpc_lib,
               '-Wl,-rpath,%s/lib' % gmp_lib,
               '-lflint', '-lmpc', '-lmpfr', '-lgmp', '-lm']
    built = subprocess.run(command, capture_output=True, text=True, check=False)
    if built.returncode != 0:
        raise Failure('building the oracle failed:\n' + built.stderr)
    return binary


def default_refine():
    """The refine this checkout built last."""
    found = sorted(ROOT.glob('compiler/ada/build/*/*/bin/refine'),
                   key=lambda path: path.stat().st_mtime)
    if not found:
        raise Failure('no refine: build one with ./scripts/dev-build.sh, or name'
                      ' one with --refine')
    return found[-1]


def descriptions():
    """Every fixture's description, by fixture name, in file order."""
    found = {}
    for path in sorted(CASES.glob('*.json')):
        data = json.loads(path.read_text(encoding='utf-8'))
        for name, fixture in data['fixtures'].items():
            if name in found:
                raise Failure('%s describes %s a second time' % (path, name))
            fixture['source'] = path
            found[name] = fixture
    return found


def special_bits(text, width):
    """The bits of a special input, written as Python reads a float or
    a hexadecimal float, or `nan`, rounded to nearest at WIDTH, so that
    an f32 table takes msun's decimal thresholds as they are written."""
    value = float.fromhex(text) if 'x' in text.lower() else float(text)
    if width == 64:
        return struct.unpack('<Q', struct.pack('<d', value))[0]
    if float.fromhex('0x1.fffffefffffffp127') < abs(value) < float('inf'):
        raise Failure('special %s overflows f32' % text)
    return struct.unpack('<I', struct.pack('<f', value))[0]


def table_cases(oracle, table, seed):
    """The oracle's lines for TABLE: lists of integers, the inputs and the
    correctly rounded result."""
    width = table['width']
    arity = inputs_of(table['fn'])
    command = [str(oracle), 'cases', '--fn', table['fn'], '--width', str(width),
               '--seed', str(seed), '--random', str(table.get('random', 0)),
               '--hard', str(table.get('hard', 0)),
               '--pool', str(table.get('pool', 20000))]
    if table.get('envelope'):
        if table['fn'] not in ENVELOPED:
            raise Failure('%s has no envelope' % table['fn'])
        command += ['--envelope', str(table['bound'])]
    for argument, flag in enumerate(DOMAIN_FLAGS):
        for domain in domains_of(table, argument):
            command += [flag, domain]
    for special in table.get('specials', []):
        values = special if isinstance(special, list) else [special]
        if len(values) != arity:
            raise Failure('special %s of %s has not %d inputs' % (special, table['fn'], arity))
        command += ['--special', ','.join('%x' % special_bits(v, width) for v in values)]
    made = subprocess.run(command, capture_output=True, text=True, check=False)
    if made.returncode != 0:
        raise Failure('the oracle refused %s:\n%s' % (' '.join(command), made.stderr))
    return [[int(word, 16) for word in line.split()] for line in made.stdout.splitlines()]


DOMAIN_FLAGS = ('--domain', '--domain2', '--domain3', '--domain4')


def domains_of(table, argument):
    key = 'domains' if argument == 0 else 'domains%d' % (argument + 1)
    return table.get(key, [])


def landin_array(name, kind, words, width):
    """An array value NAME of WORDS in hexadecimal, wrapped at 72 columns."""
    digits = width // 4
    items = ['0x%0*x' % (digits, word) for word in words]
    lines, line = [], '    '
    for item in items:
        piece = item + ', '
        if len(line) + len(piece) > 76:
            lines.append(line.rstrip())
            line = '    '
        line += piece
    lines.append(line.rstrip().rstrip(','))
    return '%s: [%d]%s = [\n%s]\n' % (name, len(items), kind, '\n'.join(lines))


CHECKER = '''\
--  Reading and comparing bits, written here rather than taken from
--  core/math, so that the check does not lean on what it checks.
bits_64: (x: f64) -> (bits: u64) =
    view: ptr u64 = ptr(usize(addr x))
    bits = view.val
end bits_64

from_64: (bits: u64) -> (x: f64) =
    view: ptr f64 = ptr(usize(addr bits))
    x = view.val
end from_64

bits_32: (x: f32) -> (bits: u32) =
    view: ptr u32 = ptr(usize(addr x))
    bits = view.val
end bits_32

from_32: (bits: u32) -> (x: f32) =
    view: ptr f32 = ptr(usize(addr bits))
    x = view.val
end from_32

--  A float's place in the order of all floats: the next float up is one
--  more, and both zeros are one place.
place_64: (bits: u64) -> (key: u64) =
    key = if bits >> 63 == 1 then 0x8000000000000000 - (bits & 0x7fffffffffffffff)
          else 0x8000000000000000 + bits end if
end place_64

place_32: (bits: u32) -> (key: u32) =
    key = if bits >> 31 == 1 then 0x80000000 - (bits & 0x7fffffff)
          else 0x80000000 + bits end if
end place_32

--  Whether `got` is within `bound` floats of the correctly rounded
--  `want`: NaN only for NaN, an infinity only for itself, and a zero's
--  sign kept.
within_64: (got: f64, want: u64, bound: u64) -> (yes: bool) =
    expected := from_64(want)
    have := bits_64(got)
    if expected <> expected or got <> got then
        yes = expected <> expected and got <> got
    elsif want & 0x7fffffffffffffff == 0x7ff0000000000000
      or have & 0x7fffffffffffffff == 0x7ff0000000000000 then
        yes = have == want
    elsif (expected == 0.0 or got == 0.0) and have >> 63 <> want >> 63 then
        yes = false
    else
        a := place_64(have)
        b := place_64(want)
        yes = (if a > b then a - b else b - a end if) <= bound
    end if
end within_64

within_32: (got: f32, want: u32, bound: u32) -> (yes: bool) =
    expected := from_32(want)
    have := bits_32(got)
    if expected <> expected or got <> got then
        yes = expected <> expected and got <> got
    elsif want & 0x7fffffff == 0x7f800000 or have & 0x7fffffff == 0x7f800000 then
        yes = have == want
    elsif (expected == 0.0 or got == 0.0) and have >> 31 <> want >> 31 then
        yes = false
    else
        a := place_32(have)
        b := place_32(want)
        yes = (if a > b then a - b else b - a end if) <= bound
    end if
end within_32
'''


def signature_of(fn, width):
    """FN's parameters and result type at WIDTH, and its parameters' names."""
    kind = 'f%d' % width
    number = 'complex.number(%s)' % kind
    arguments, result = shape(fn)
    if fn in COMPLEX:
        names = COMPLEX_PARAMETERS[arguments]
    else:
        names = PARAMETERS[len(arguments)]
    parameters = ', '.join('%s: %s' % (name, number if a == 'z' else kind)
                           for name, a in zip(names, arguments))
    return parameters, number if result == 'z' else kind, names


def runner_name(fn, width):
    arguments, result = shape(fn)
    if fn not in COMPLEX:
        return 'run_%d_%d' % (width, len(arguments))
    return 'run_%d_%s_%s' % (width, arguments, result)


def table_runner(table):
    """The name of the routine TABLE is run through."""
    return (runner_name(table['fn'], table['width']) + ('_norm' if table.get('norm') else '')
            + ('_envelope' if table.get('envelope') else ''))


def real_runner(width, arity, envelope=False):
    """The routine that runs a table of WIDTH and ARITY through a routine
    given as a value, counting the results past the bound, or with
    ENVELOPE past each case's own bound, the word after its result."""
    if envelope:
        return enveloped_runner(width, arity)
    kind = 'f%d' % width
    parameters = PARAMETERS[arity]
    signature = ', '.join('%s: %s' % (p, kind) for p in parameters)
    reads = '\n'.join('        %s := from_%d(cases[at + %d])' % (p, width, k)
                      for k, p in enumerate(parameters))
    return '''\
run_{width}_{arity}: (cases: []u{width}, routine: ({signature}) -> (result: {kind}),
               bound: u{width}) -> (failures: u32) =
    failures = 0
    mut at: usize = 0
    while at < lenof cases do
{reads}
        if not within_{width}(routine({arguments}), cases[at + {arity}], bound) then
            failures = failures + 1
        end if
        at = at + {stride}
    end while
end run_{width}_{arity}
'''.format(width=width, arity=arity, signature=signature, kind=kind, reads=reads,
           arguments=', '.join(parameters), stride=arity + 1)


def enveloped_runner(width, arity):
    kind = 'f%d' % width
    parameters = PARAMETERS[arity]
    signature = ', '.join('%s: %s' % (p, kind) for p in parameters)
    reads = '\n'.join('        %s := from_%d(cases[at + %d])' % (p, width, k)
                      for k, p in enumerate(parameters))
    return '''\
run_{width}_{arity}_envelope: (cases: []u{width}, routine: ({signature}) -> (result: {kind}),
                        bound: u{width}) -> (failures: u32) =
    failures = 0
    mut at: usize = 0
    while at < lenof cases do
{reads}
        allowed := if cases[at + {after}] > bound then cases[at + {after}] else bound end if
        if not within_envelope_{width}(routine({arguments}), cases[at + {arity}], allowed) then
            failures = failures + 1
        end if
        at = at + {stride}
    end while
end run_{width}_{arity}_envelope
'''.format(width=width, arity=arity, signature=signature, kind=kind, reads=reads,
           arguments=', '.join(parameters), after=arity + 1, stride=arity + 2)


ENVELOPE_CHECKER = '''\
--  Whether `got` is within `bound` floats of `want`, as `within` has
--  it, save that a zero's sign is not compared: the bound is the case's
--  own, an error measured against the function's envelope, which a zero
--  of either sign may lie within.
within_envelope_64: (got: f64, want: u64, bound: u64) -> (yes: bool) =
    expected := from_64(want)
    if expected == 0.0 and got == 0.0 then
        yes = true
    else
        yes = within_64(got, want, bound)
    end if
end within_envelope_64

within_envelope_32: (got: f32, want: u32, bound: u32) -> (yes: bool) =
    expected := from_32(want)
    if expected == 0.0 and got == 0.0 then
        yes = true
    else
        yes = within_32(got, want, bound)
    end if
end within_envelope_32
'''


PART_CHECKER = '''\
--  Whether a part `got` of a complex result is within `bound` floats of
--  `want`, as `within` has it, save that beside a NaN part, the result's
--  `other`, it is compared by magnitude: Annex G leaves the sign of
--  nearly every zero or infinity beside a NaN unspecified.
within_part_64: (got: f64, want: u64, other: u64, bound: u64) -> (yes: bool) =
    if other & 0x7fffffffffffffff > 0x7ff0000000000000 then
        yes = within_64(from_64(bits_64(got) & 0x7fffffffffffffff), want & 0x7fffffffffffffff,
                        bound)
    else
        yes = within_64(got, want, bound)
    end if
end within_part_64

within_part_32: (got: f32, want: u32, other: u32, bound: u32) -> (yes: bool) =
    if other & 0x7fffffff > 0x7f800000 then
        yes = within_32(from_32(bits_32(got) & 0x7fffffff), want & 0x7fffffff, bound)
    else
        yes = within_32(got, want, bound)
    end if
end within_part_32
'''

NORM_CHECKER = '''\
--  Whether `got` is within `bound` floats of `want`, counted in units in
--  the last place of `larger`, the larger part of the result in
--  magnitude: NaN only for NaN, an infinity only for itself, a zero's
--  sign kept where both parts are zero, and beside a NaN part, `other`,
--  the magnitude alone compared, as `within_part` does.
within_norm_64: (got: f64, want: u64, other: u64, larger: u64, bound: u64) -> (yes: bool) =
    expected := from_64(want)
    have := bits_64(got)
    e := (larger >> 52) & 0x7ff
    if expected <> expected or got <> got then
        yes = expected <> expected and got <> got
    elsif want & 0x7fffffffffffffff == 0x7ff0000000000000
      or have & 0x7fffffffffffffff == 0x7ff0000000000000 then
        yes = have == want
    elsif larger & 0x7fffffffffffffff == 0 or other & 0x7fffffffffffffff > 0x7ff0000000000000 then
        yes = within_part_64(got, want, other, bound)
    else
        ulp: u64 = if e > 52 then (e - 52) << 52 elsif e > 0 then u64(1) << (e - 1) else 1 end if
        difference := if got > expected then got - expected else expected - got end if
        yes = difference <= f64(bound) * from_64(ulp)
    end if
end within_norm_64

within_norm_32: (got: f32, want: u32, other: u32, larger: u32, bound: u32) -> (yes: bool) =
    expected := from_32(want)
    have := bits_32(got)
    e := (larger >> 23) & 0xff
    if expected <> expected or got <> got then
        yes = expected <> expected and got <> got
    elsif want & 0x7fffffff == 0x7f800000 or have & 0x7fffffff == 0x7f800000 then
        yes = have == want
    elsif larger & 0x7fffffff == 0 or other & 0x7fffffff > 0x7f800000 then
        yes = within_part_32(got, want, other, bound)
    else
        ulp: u32 = if e > 23 then (e - 23) << 23 elsif e > 0 then u32(1) << (e - 1) else 1 end if
        difference := if got > expected then got - expected else expected - got end if
        yes = difference <= f32(bound) * from_32(ulp)
    end if
end within_norm_32

--  The larger of two parts in magnitude, as bits.
larger_64: (a: u64, b: u64) -> (bits: u64) =
    bits = if a & 0x7fffffffffffffff >= b & 0x7fffffffffffffff then a & 0x7fffffffffffffff
           else b & 0x7fffffffffffffff end if
end larger_64

larger_32: (a: u32, b: u32) -> (bits: u32) =
    bits = if a & 0x7fffffff >= b & 0x7fffffff then a & 0x7fffffff else b & 0x7fffffff end if
end larger_32
'''


def runner(fn, width, norm=False, envelope=False):
    """The routine that runs a table of FN's shape at WIDTH through a
    routine given as a value, counting the results past the bound: each
    part of a complex result is within it, in units of its own last place
    or, with NORM, of the larger part's, or the case fails."""
    if fn not in COMPLEX:
        return real_runner(width, ARITY[fn], envelope)
    parameters, result, names = signature_of(fn, width)
    arguments, given = shape(fn)
    reads, word = [], 0
    for name, a in zip(names, arguments):
        if a == 'z':
            reads.append('        %s: complex.number(f%d) = (real: from_%d(cases[at + %d]),'
                         ' imaginary: from_%d(cases[at + %d]))'
                         % (name, width, width, word, width, word + 1))
            word += 2
        else:
            reads.append('        %s := from_%d(cases[at + %d])' % (name, width, word))
            word += 1
    if given == 'z' and norm:
        reads.append('        larger := larger_{w}(cases[at + {k}], cases[at + {k1}])'.format(
            w=width, k=word, k1=word + 1))
        check = ('not within_norm_{w}(got.real, cases[at + {k}], cases[at + {k1}], larger, bound)\n'
                 '          or not within_norm_{w}(got.imaginary, cases[at + {k1}], cases[at + {k}],'
                 ' larger, bound)').format(w=width, k=word, k1=word + 1)
        stride = word + 2
    elif given == 'z':
        check = ('not within_part_{w}(got.real, cases[at + {k}], cases[at + {k1}], bound)\n'
                 '          or not within_part_{w}(got.imaginary, cases[at + {k1}], cases[at + {k}],'
                 ' bound)').format(w=width, k=word, k1=word + 1)
        stride = word + 2
    else:
        check = 'not within_{w}(got, cases[at + {k}], bound)'.format(w=width, k=word)
        stride = word + 1
    name = runner_name(fn, width) + ('_norm' if norm else '')
    return '''\
{name}: (cases: []u{width}, routine: ({parameters}) -> (result: {result}),
         bound: u{width}) -> (failures: u32) =
    failures = 0
    mut at: usize = 0
    while at < lenof cases do
{reads}
        got := routine({arguments})
        if {check} then
            failures = failures + 1
        end if
        at = at + {stride}
    end while
end {name}
'''.format(name=name, width=width, parameters=parameters,
           result=result, reads='\n'.join(reads), arguments=', '.join(names),
           check=check, stride=stride)


def wrapper(table, index):
    """The routine value table INDEX is run through: one width's call."""
    parameters, result, names = signature_of(table['fn'], table['width'])
    fn = qualified(table['fn'])
    return '''\
call_{index}: ({parameters}) -> (result: {result}) =
    result = {fn}({arguments})
end call_{index}
'''.format(index=index, parameters=parameters, result=result, fn=fn,
           arguments=', '.join(names))


def fixture_program(name, fixture, oracle):
    """The program of fixture NAME."""
    tables = fixture['tables']
    if len(tables) > 40:
        raise Failure('%s has more than 40 tables, which its status cannot name' % name)
    complex_tables = any(t['fn'] in COMPLEX for t in tables)
    if complex_tables:
        opening = '''\
--  Each table holds inputs and MPC's correctly rounded result for them;
--  the program exits 42 when each part of every result numeric/complex
--  gives is within the table's bound of that part, counted in floats,
--  and otherwise with the number of the first table that was not, from 1.
import numeric/complex
import core/math
'''
    elif any(t['fn'] in SPECIAL for t in tables):
        opening = '''\
--  Each table holds inputs and the correctly rounded result for them, of
--  Arb or MPFR; the program exits 42 when every result numeric/special gives
--  is within the table's bound of it, counted in floats, and otherwise
--  with the number of the first table that was not, from 1.
import numeric/special
'''
    else:
        opening = '''\
--  Each table holds inputs and MPFR's correctly rounded result for them;
--  the program exits 42 when every result core/math gives is within the
--  table's bound of it, counted in floats, and otherwise with the number
--  of the first table that was not, from 1.
import core/math
'''
    parts = ['''\
--  Generated by scripts/math_oracle.py from {source}: edit that and run
--  `python3 scripts/math_oracle.py fixtures {name}`, never this file.
'''.format(source=fixture['source'].relative_to(ROOT).as_posix(), name=name) + opening,
             CHECKER]
    if complex_tables:
        parts.append(PART_CHECKER)
    if any(t.get('norm') for t in tables):
        parts.append(NORM_CHECKER)
    if any(t.get('envelope') for t in tables):
        parts.append(ENVELOPE_CHECKER)
    for index, table in enumerate(tables, start=1):
        seed = table.get('seed', index)
        words = [word for case in table_cases(oracle, table, seed) for word in case]
        width = table['width']
        parts.append('--  %s at f%d: the specials, %d random inputs and the %d hardest'
                     ' to round of %d\n' % (table['fn'], width, table.get('random', 0),
                                            table.get('hard', 0), table.get('pool', 20000)))
        parts.append(landin_array('cases_%d' % index, 'u%d' % width, words, width))
        parts.append(wrapper(table, index))
    seen = {}
    for table in tables:
        seen.setdefault(table_runner(table), (table['fn'], table['width'], bool(table.get('norm')),
                                              bool(table.get('envelope'))))
    for key in sorted(seen):
        parts.append(runner(*seen[key]))
    #  A table with a `firmware_bound` holds a hosted form's tighter bound,
    #  where firmware keeps a former form (D5260): its bound is chosen by
    #  the target.
    for index, table in enumerate(tables, start=1):
        if 'firmware_bound' in table:
            parts.append(FIRMWARE_BOUND.format(i=index, width=table['width'], fn=table['fn'],
                                               firmware=table['firmware_bound'],
                                               hosted=table['bound']))
    calls = '\n'.join('''\
    if {run}(cases_{i}, call_{i}, {bound}) <> 0 and code == 42 then
        code = {status}
    end if'''.format(i=i, run=table_runner(t),
                 bound=('bound_%d()' % i) if 'firmware_bound' in t else t['bound'],
                 status=i if i < 42 else i + 1)
                      for i, t in enumerate(tables, start=1))
    parts.append('''\
public main: () -> (code: i32) =
    code = 42
{calls}
end main
'''.format(calls=calls))
    return '\n'.join(parts)


FIRMWARE_BOUND = '''\
--  {fn} at f{width}: firmware keeps the former form, within {firmware}
--  floats, and a hosted target's is within {hosted}.
fixed if compiler.os == freestanding then
    bound_{i}: () -> (bound: u{width}) =
        bound = {firmware}
    end bound_{i}
else
    bound_{i}: () -> (bound: u{width}) =
        bound = {hosted}
    end bound_{i}
end if
'''


def write_fixture(name, fixture, oracle, refine):
    directory = FIXTURES / name
    directory.mkdir(parents=True, exist_ok=True)
    program = directory / 'main.ldn'
    program.write_text(fixture_program(name, fixture, oracle), encoding='utf-8')
    formatted = subprocess.run([str(refine), 'fmt', str(program)], capture_output=True,
                               text=True, check=False)
    if formatted.returncode != 0:
        raise Failure('refine fmt refused %s:\n%s' % (program, formatted.stderr))
    meta = directory / 'fixture.meta'
    meta.write_text('''\
class: runtime
profiles: standard
summary: {summary}
program: main.ldn
root: ../../../../..
status: 42
targets: {targets}
constructs: {constructs}
'''.format(summary=fixture['summary'], targets=fixture.get('targets', TARGETS),
           constructs=fixture.get('constructs', '0170, 0290')), encoding='utf-8')
    return directory


def evaluate_program():
    """compiler/tests/math/evaluate.ldn: every function, at either width,
    over inputs read from standard input or over a range of f32 bits."""
    names = list(ARITY) + list(COMPLEX)

    def arm(number, fn, width):
        arguments, result = shape(fn)
        reads, binds, word = [], [], 0
        for a in arguments:
            if a == 'z':
                name = 'zw'[len(binds)]
                binds.append('        {n}: complex.number(f{w}) = (real: from_{w}(take_{w}(record, {k})),'
                             ' imaginary: from_{w}(take_{w}(record, {k1})))\n'.format(
                                 n=name, w=width, k=word, k1=word + 1))
                reads.append(name)
                word += 2
            else:
                reads.append('from_%d(take_%d(record, %d))' % (width, width, word))
                word += 1
        call = '%s(%s)' % (qualified(fn), ', '.join(reads))
        if result == 'z':
            return '''\
    elsif which == {number} then
{binds}        got: complex.number(f{w}) = {call}
        put(into, at, canonical_{w}(bits_{w}(got.real)), {b})
        put(into, at + {b}, canonical_{w}(bits_{w}(got.imaginary)), {b})'''.format(
                number=number, w=width, call=call, b=width // 8, binds=''.join(binds))
        return '''\
    elsif which == {number} then
{binds}        put(into, at, canonical_{w}(bits_{w}({call})), {b})'''.format(
            number=number, w=width, call=call, b=width // 8, binds=''.join(binds))
    arms = {}
    for width in (64, 32):
        body = '\n'.join(arm(number, fn, width)
                         for number, fn in enumerate(names, start=1))
        arms[width] = body.replace('    elsif', '    if', 1)
    numbers = '\n'.join('''\
    elsif same(name, "{fn}") then
        which = {number}'''.format(fn=fn, number=number)
                        for number, fn in enumerate(names, start=1)).replace('    elsif', '    if', 1)
    counts = '\n'.join('''\
    elsif which == {number} then
        inputs = {inputs}
        outputs = {outputs}'''.format(number=number, inputs=inputs_of(fn),
                                     outputs=outputs_of(fn))
                       for number, fn in enumerate(names, start=1)
                       if (inputs_of(fn), outputs_of(fn)) != (1, 1)).replace('    elsif', '    if', 1)
    return '''\
--  Generated by scripts/math_oracle.py: run `python3 scripts/math_oracle.py
--  fixtures` to write it again.  The program `measure` and `exhaustive`
--  run: `evaluate FUNCTION WIDTH` reads records of the function's inputs,
--  little-endian at WIDTH bits, from standard input and writes each
--  record back with the result after it, a complex number as its real
--  and imaginary parts;  `evaluate FUNCTION 32 FIRST COUNT` writes the
--  records of COUNT f32 inputs, every bit pattern from FIRST up, without
--  reading any.
import numeric/complex
import core/io
import core/math
import numeric/special
import core/text
import hosted/blocking

same: (left: []u8, right: []u8) -> (yes: bool) =
    yes = lenof left == lenof right
    if yes then
        for at in 0..<lenof left do
            if left[at] <> right[at] then
                yes = false
            end if
        end for
    end if
end same

bits_64: (x: f64) -> (bits: u64) =
    view: ptr u64 = ptr(usize(addr x))
    bits = view.val
end bits_64

from_64: (bits: u64) -> (x: f64) =
    view: ptr f64 = ptr(usize(addr bits))
    x = view.val
end from_64

bits_32: (x: f32) -> (bits: u64) =
    view: ptr u32 = ptr(usize(addr x))
    bits = u64(view.val)
end bits_32

from_32: (bits: u64) -> (x: f32) =
    narrow: u32 = u32(bits & 0xffffffff)
    view: ptr f32 = ptr(usize(addr narrow))
    x = view.val
end from_32

--  A NaN's bits are the target's own [0240], so every NaN is written
--  as one pattern: what `digest` compares between targets is the value.
canonical_64: (bits: u64) -> (result: u64) =
    result = if bits & 0x7fffffffffffffff > 0x7ff0000000000000 then 0x7ff8000000000000
             else bits end if
end canonical_64

canonical_32: (bits: u64) -> (result: u64) =
    result = if bits & 0x7fffffff > 0x7f800000 then 0x7fc00000 else bits end if
end canonical_32

take_64: (record: []u8, index: usize) -> (bits: u64) =
    bits = 0
    for k in 0..<usize(8) do
        bits = bits | (u64(record[index * 8 + k]) << u64(8 * k))
    end for
end take_64

take_32: (record: []u8, index: usize) -> (bits: u64) =
    bits = 0
    for k in 0..<usize(4) do
        bits = bits | (u64(record[index * 4 + k]) << u64(8 * k))
    end for
end take_32

put: (into: []mut u8, at: usize, bits: u64, bytes: usize) -> none =
    for k in 0..<bytes do
        into[at + k] = u8((bits >> u64(8 * k)) & 0xff)
    end for
end put

--  The function's number, its place in the list, so that each input is
--  dispatched by comparing integers rather than names.
number: (name: []u8) -> (which: u32) =
    which = 0
{numbers}
    end if
end number

--  How many floats the function takes and gives.
shape: (which: u32) -> (inputs: usize, outputs: usize) =
    inputs = 1
    outputs = 1
{counts}
    end if
end shape

--  The function's result for the inputs in `record`, written into `into`
--  from `at`.
apply_64: (which: u32, record: []u8, into: []mut u8, at: usize) -> none =
{arms64}
    end if
end apply_64

apply_32: (which: u32, record: []u8, into: []mut u8, at: usize) -> none =
{arms32}
    end if
end apply_32

argument_number: (host: blocking.host, index: usize) -> (value: u64) =
    value = 0
    given := io.argument(host, index) else begin return end
    value = text.parse_u64(text.os_string_bytes(given)) else 0
end argument_number

public main: () -> (code: i32) =
    host := blocking.new()
    code = 2
    given := io.argument(host, 0) else begin return end
    name := text.os_string_bytes(given)
    width := argument_number(host, 1)
    bytes: usize = if width == 64 then 8 else 4 end if
    which := number(name)
    (inputs: inputs, outputs: outputs) := shape(which)
    record_bytes := (inputs + outputs) * bytes
    mut buffer: [32768]u8 = zeroed
    mut output: [65536]u8 = zeroed
    per_block := lenof output / record_bytes
    if io.arguments_length(host) == 4 then
        first := argument_number(host, 2)
        count := argument_number(host, 3)
        mut done: u64 = 0
        while done < count do
            mut filled: usize = 0
            while filled < per_block and done < count do
                at := filled * record_bytes
                put(output, at, first + done, 4)
                apply_32(which, output[at..<at + 4], output, at + 4)
                filled = filled + 1
                done = done + 1
            end while
            io.write(host, io.out(host), output[0..<filled * record_bytes]) else begin return end
        end while
        code = 0
        return
    end if
    input_bytes := inputs * bytes
    mut held: usize = 0
    loop do
        got := io.read(host, io.input(host), buffer[held..<lenof buffer]) else begin return end
        held = held + got
        whole := held / input_bytes
        for r in 0..<whole do
            at := r * input_bytes
            to := r * record_bytes
            for k in 0..<input_bytes do
                output[to + k] = buffer[at + k]
            end for
            record := buffer[at..<at + input_bytes]
            if width == 64 then
                apply_64(which, record, output, to + input_bytes)
            else
                apply_32(which, record, output, to + input_bytes)
            end if
        end for
        io.write(host, io.out(host), output[0..<whole * record_bytes]) else begin return end
        rest := held - whole * input_bytes
        for k in 0..<rest do
            buffer[k] = buffer[whole * input_bytes + k]
        end for
        held = rest
        break when got == 0
    end loop
    code = 0
end main
'''.format(arms64=arms[64], arms32=arms[32], numbers=numbers, counts=counts)


def compile_evaluate(refine, directory):
    binary = Path(directory) / 'evaluate'
    made = subprocess.run([str(refine), 'compile', '--optimize', 'speed', str(EVALUATE),
                           '-o', str(binary)], capture_output=True, text=True, check=False)
    if made.returncode != 0:
        raise Failure('refine refused evaluate.ldn:\n' + made.stderr)
    return binary


def table_for(fn, width):
    for fixture in descriptions().values():
        for table in fixture['tables']:
            if table['fn'] == fn and table['width'] == width:
                return table
    raise Failure('no fixture describes %s at f%d' % (fn, width))


def measure(args, oracle, refine):
    table = table_for(args.function, args.width)
    with tempfile.TemporaryDirectory() as scratch:
        evaluate = compile_evaluate(refine, scratch)
        command = [str(oracle), 'inputs', '--fn', args.function, '--width', str(args.width),
                   '--seed', str(args.seed), '--count', str(args.count)]
        given = {0: args.domain, 1: args.domain2, 2: args.domain3, 3: args.domain4}
        for argument, flag in enumerate(DOMAIN_FLAGS):
            for domain in given[argument] or domains_of(table, argument):
                command += [flag, domain]
        inputs = subprocess.Popen(command, stdout=subprocess.PIPE)
        evaluated = subprocess.Popen([str(evaluate), args.function, str(args.width)],
                                     stdin=inputs.stdout, stdout=subprocess.PIPE)
        inputs.stdout.close()
        checked = subprocess.run([str(oracle), 'check', '--fn', args.function,
                                  '--width', str(args.width), '--bound', str(table['bound']),
                                  '--show', '5', '--norm', 'yes' if table.get('norm') else 'no'],
                                 stdin=evaluated.stdout, capture_output=True, text=True,
                                 check=False)
        evaluated.stdout.close()
        if inputs.wait() != 0 or evaluated.wait() != 0:
            raise Failure('generating or evaluating the inputs failed')
        sys.stderr.write(checked.stderr)
        print(checked.stdout.strip())
        return 0 if checked.returncode == 0 else 1


def exhaustive_part(oracle, evaluate, function, bound, first, count):
    evaluated = subprocess.Popen([str(evaluate), function, '32', str(first), str(count)],
                                 stdout=subprocess.PIPE)
    checked = subprocess.run([str(oracle), 'check', '--fn', function, '--width', '32',
                              '--bound', str(bound), '--show', '3'],
                             stdin=evaluated.stdout, capture_output=True, text=True,
                             check=False)
    evaluated.stdout.close()
    if evaluated.wait() != 0:
        raise Failure('evaluate failed from %d' % first)
    return json.loads(checked.stdout), checked.stderr


def exhaustive(args, oracle, refine):
    """Every f32 input, in EXHAUSTIVE_PARTS parts that JOBS processes take
    in turn, so a part where MPFR is slow holds up one process and not a
    whole share.  Each part's verdict is appended to --record as it ends,
    and a part already there is not run again, so a run that a limit
    stopped is resumed by the same command."""
    if ARITY.get(args.function) != 1:
        raise Failure('%s is not a one-argument function' % args.function)
    table = table_for(args.function, 32)
    total = 1 << 32
    size = total // EXHAUSTIVE_PARTS
    record = Path(args.record) if args.record else None
    done = {}
    if record and record.exists():
        for line in record.read_text(encoding='utf-8').splitlines():
            entry = json.loads(line)
            if entry.get('function') == args.function and 'part' in entry:
                done[entry['part']] = entry
    first, _, last = (args.parts or '0:%d' % EXHAUSTIVE_PARTS).partition(':')
    chosen = range(int(first), int(last))
    pending = [k for k in chosen if k not in done]
    with tempfile.TemporaryDirectory() as scratch:
        evaluate = compile_evaluate(refine, scratch)
        with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as pool:
            futures = {pool.submit(exhaustive_part, oracle, evaluate, args.function,
                                   table['bound'], k * size, size): k for k in pending}
            for future in concurrent.futures.as_completed(futures):
                result, shown = future.result()
                sys.stderr.write(shown)
                result['part'] = futures[future]
                done[result['part']] = result
                if record:
                    with record.open('a', encoding='utf-8') as out:
                        out.write(json.dumps(result) + '\n')
    summary = {'function': args.function, 'width': 32, 'records': 0,
               'not_correctly_rounded': 0, 'past_bound': 0, 'max_ulp': 0.0}
    for part, result in done.items():
        if part not in chosen:
            continue
        for key in ('records', 'not_correctly_rounded', 'past_bound'):
            summary[key] += result[key]
        if result['max_ulp'] > summary['max_ulp']:
            summary['max_ulp'] = result['max_ulp']
            summary['at'] = result['at']
            summary['gives'] = result['gives']
    summary['parts'] = '%d:%d' % (chosen.start, chosen.stop)
    print(json.dumps(summary))
    return 0 if summary['past_bound'] == 0 and summary['records'] == len(chosen) * size else 1


def digest_part(command, first, count):
    ran = subprocess.run([*command, str(first), str(count)], capture_output=True,
                         check=False)
    if ran.returncode != 0:
        raise Failure('evaluate failed from %d: %s' % (first, ran.stderr.decode(errors='replace')))
    return hashlib.sha256(ran.stdout).hexdigest()


def digest(args, refine):
    """The SHA-256 of every f32 input's record, taken in DIGEST_PARTS
    parts in order, so a target's results are compared with another's
    bit for bit without MPFR."""
    if ARITY.get(args.function) != 1:
        raise Failure('%s is not a one-argument function' % args.function)
    total = 1 << 32
    size = total // DIGEST_PARTS
    with tempfile.TemporaryDirectory() as scratch:
        binary = Path(scratch) / 'evaluate'
        target = ['--target', args.target] if args.target else []
        made = subprocess.run([str(refine), 'compile', '--optimize', 'speed', *target,
                               str(EVALUATE), '-o', str(binary)],
                              capture_output=True, text=True, check=False)
        if made.returncode != 0:
            raise Failure('refine refused evaluate.ldn:\n' + made.stderr)
        command = [*([args.runner] if args.runner else []), str(binary), args.function, '32']
        with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as pool:
            parts = list(pool.map(lambda k: digest_part(command, k * size, size),
                                  range(DIGEST_PARTS)))
    whole = hashlib.sha256(''.join(parts).encode()).hexdigest()
    print(json.dumps({'function': args.function, 'width': 32,
                      'target': args.target or 'host', 'digest': whole}))
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    lane_refine.argument(parser, required=False, environment=True)
    commands = parser.add_subparsers(dest='command', required=True)
    fixtures = commands.add_parser('fixtures', help='write the math-* fixtures')
    fixtures.add_argument('names', nargs='*')
    measured = commands.add_parser('measure', help='measure a random set')
    measured.add_argument('function')
    measured.add_argument('width', type=int, choices=(32, 64))
    measured.add_argument('--count', type=int, default=1000000)
    measured.add_argument('--seed', type=int, default=2551)
    for flag in DOMAIN_FLAGS:
        measured.add_argument(flag, action='append', default=[],
                              help='draw that argument from these domains instead'
                                   ' of its fixture\'s')
    every = commands.add_parser('exhaustive', help='measure every f32 input')
    every.add_argument('function')
    every.add_argument('--jobs', type=int, default=os.cpu_count())
    every.add_argument('--parts', help='FIRST:LAST, the parts of %d to check, each'
                       ' 2^22 bit patterns from FIRST * 2^22 up: 0:768 is every'
                       ' input from +0 up and from -0 to just above -2' % EXHAUSTIVE_PARTS)
    every.add_argument('--record', help='a file each part\'s verdict is appended to,'
                       ' and the parts it already holds are not run again')
    hashed = commands.add_parser('digest', help='hash every f32 result, on a target')
    hashed.add_argument('function')
    hashed.add_argument('--target', help='a refine --target name; the host by default')
    hashed.add_argument('--runner', help='the program that runs it, such as qemu-aarch64')
    hashed.add_argument('--jobs', type=int, default=os.cpu_count())
    args = parser.parse_args()
    try:
        oracle = build_oracle()
        refine = args.refine or default_refine()
        if args.command == 'fixtures':
            known = descriptions()
            for name in args.names:
                if name not in known:
                    raise Failure('no description names %s' % name)
            for name in args.names or known:
                print(write_fixture(name, known[name], oracle, refine).relative_to(ROOT))
            EVALUATE.write_text(evaluate_program(), encoding='utf-8')
            subprocess.run([str(refine), 'fmt', str(EVALUATE)], check=True)
            return 0
        if args.command == 'measure':
            return measure(args, oracle, refine)
        if args.command == 'digest':
            return digest(args, refine)
        return exhaustive(args, oracle, refine)
    except Failure as failure:
        print('math_oracle: %s' % failure, file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
