#!/usr/bin/env python3
"""Build the expected values of runtime/dense-lapack-generator from
LAPACK itself.

Writes a Fortran driver for the cases in cases.py, compiles it with
Reference-LAPACK 3.12.1's own MATGEN, dlatb4, the SRC routines they
call and the reference BLAS, runs it at double and at single precision, and writes
the fixture's expected.ldn: every number as a hexadecimal literal, so
the fixture compares with the bits LAPACK computed.

    nix shell --inputs-from . nixpkgs#gfortran --command \
        python3 compiler/tests/lapack/oracle/oracle.py \
            --lapack PATH/lapack-3.12.1 --work "$(mktemp -d)"

gfortran compiles at -O2 with -ffp-contract=off, so no product is fused
into a sum, as refine emits none.
"""

import argparse
import os
import struct
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cases import (CASES, EIGEN_CASES, PATHS, RANDOM_CASES,  # noqa: E402
                   RNV, RUV)

HERE = os.path.dirname(os.path.abspath(__file__))
FIXTURE = os.path.join(HERE, '..', '..', 'fixtures', 'runtime',
                       'dense-lapack-generator', 'expected.ldn')

MATGEN = ['latms', 'latm1', 'lagge', 'lagsy', 'larot', 'laran', 'larnd',
          'latmr', 'latm2', 'latm3', 'latme', 'large']
SRC_F = ['laruv', 'larnv', 'laset', 'lange', 'lansy', 'lansb', 'langb',
         'lansp', 'larfg', 'lapy2', 'isnan', 'laisnan']
SRC_F90 = ['lartg', 'lassq']
BLAS = ['nrm2', 'scal', 'gemv', 'ger', 'symv', 'syr2', 'dot', 'axpy',
        'copy', 'rot']

DRIVER = r'''
      SUBROUTINE XRUN( TAG )
      CHARACTER*1 TAG
      INTEGER NC
      PARAMETER ( NC = {ncases} )
      CHARACTER*2 PATHS( 6 )
      DATA PATHS / 'GE', 'GT', 'PO', 'PT', 'SY', 'QR' /
      INTEGER KND( NC ), IP( NC ), IM( NC ), MM( NC ), NN( NC ),
     $        LD( NC ), KLS( NC ), KUS( NC ), MDS( NC )
      CHARACTER*1 PK( NC ), SY( NC )
      INTEGER NR, NE
      PARAMETER ( NR = {nrandom}, NE = {neigen} )
      INTEGER RM( NR ), RN( NR ), RMO( NR ), RKL( NR ), RKU( NR ),
     $        RLD( NR ), RAE( NR ), IPIV( 1 ), IWORK( 64 )
      REAL_T RCO( NR ), RSP( NR ), RAM( NR ), DL( 1 ), DR( 1 )
      CHARACTER*1 RSY( NR ), RDI( NR ), RRS( NR ), RPK( NR )
      INTEGER EN( NE ), EMO( NE ), EMS( NE ), ELD( NE ), EAE( NE )
      REAL_T ECO( NE ), ECS( NE ), EAM( NE ), DS( 64 )
      CHARACTER*1 EDI( NE ), ERS( NE ), EUP( NE ), ESI( NE ), EI( 1 )
      REAL_T ONE, TWO
      PARAMETER ( ONE = 1, TWO = 2 )
      INTEGER ISEED( 4 ), I, J, C, KL, KU, MODE, INFO
      REAL_T X( 512 ), D( 64 ), A( 512 ), WORK( 512 ), ANORM, CNDNUM
      CHARACTER*1 TYPE, DIST
      CHARACTER*3 PATH
      REAL_T XLARAN, XLARND
      EXTERNAL XLARAN, XLARND
{data}
      EI( 1 ) = ' '
      CALL SEEDS( ISEED )
      CALL XLARUV( ISEED, {ruv}, X )
      DO 10 I = 1, {ruv}
         WRITE( *, FMT ) X( I )
   10 CONTINUE
      WRITE( *, '(4I6)' ) ISEED
      DO 30 J = 1, 3
         CALL SEEDS( ISEED )
         CALL XLARNV( J, ISEED, {rnv}, X )
         DO 20 I = 1, {rnv}
            WRITE( *, FMT ) X( I )
   20    CONTINUE
         WRITE( *, '(4I6)' ) ISEED
   30 CONTINUE
      CALL SEEDS( ISEED )
      DO 40 I = 1, 4
         WRITE( *, FMT ) XLARAN( ISEED )
   40 CONTINUE
      DO 50 J = 1, 3
         WRITE( *, FMT ) XLARND( J, ISEED )
         WRITE( *, FMT ) XLARND( J, ISEED )
   50 CONTINUE
      WRITE( *, '(4I6)' ) ISEED
      DO 90 C = 1, NC
         CALL SEEDS( ISEED )
         IF( KND( C ).EQ.1 ) THEN
            PATH = TAG // PATHS( IP( C ) )
            CALL XLATB4( PATH, IM( C ), MM( C ), NN( C ), TYPE, KL, KU,
     $                   ANORM, MODE, CNDNUM, DIST )
         ELSE
            TYPE = SY( C )
            KL = KLS( C )
            KU = KUS( C )
            ANORM = 1
            MODE = MDS( C )
            CNDNUM = 2
            DIST = 'S'
         END IF
         DO 60 I = 1, 512
            A( I ) = -7
   60    CONTINUE
         CALL XLATMS( MM( C ), NN( C ), DIST, ISEED, TYPE, D, MODE,
     $                CNDNUM, ANORM, KL, KU, PK( C ), A, LD( C ), WORK,
     $                INFO )
         IF( INFO.NE.0 ) THEN
            WRITE( *, '(A,I4,A,I4)' ) 'INFO ', INFO, ' CASE ', C
            STOP 1
         END IF
         WRITE( *, '(A,I4)' ) 'CASE', C
         DO 70 I = 1, MIN( MM( C ), NN( C ) )
            WRITE( *, FMT ) D( I )
   70    CONTINUE
         DO 80 I = 1, LD( C )*NN( C )
            WRITE( *, FMT ) A( I )
   80    CONTINUE
         WRITE( *, '(4I6)' ) ISEED
   90 CONTINUE
      DO 190 C = 1, NR
         CALL SEEDS( ISEED )
         DO 160 I = 1, 512
            A( I ) = -7
  160    CONTINUE
         ANORM = RAM( C )*TWO**RAE( C )
         CALL XLATMR( RM( C ), RN( C ), RDI( C ), ISEED, RSY( C ), D,
     $                RMO( C ), RCO( C ), ONE, RRS( C ), 'N', DL, 1,
     $                ONE, DR, 1, ONE, 'N', IPIV, RKL( C ), RKU( C ),
     $                RSP( C ), ANORM, RPK( C ), A, RLD( C ), IWORK,
     $                INFO )
         IF( INFO.NE.0 ) THEN
            WRITE( *, '(A,I4,A,I4)' ) 'INFO ', INFO, ' RANDOM ', C
            STOP 1
         END IF
         WRITE( *, '(A,I4)' ) 'CASE', C
         DO 170 I = 1, MIN( RM( C ), RN( C ) )
            WRITE( *, FMT ) D( I )
  170    CONTINUE
         DO 180 I = 1, RLD( C )*RN( C )
            WRITE( *, FMT ) A( I )
  180    CONTINUE
         WRITE( *, '(4I6)' ) ISEED
  190 CONTINUE
      DO 290 C = 1, NE
         CALL SEEDS( ISEED )
         DO 260 I = 1, 512
            A( I ) = -7
  260    CONTINUE
         ANORM = EAM( C )*TWO**EAE( C )
         CALL XLATME( EN( C ), EDI( C ), ISEED, D, EMO( C ), ECO( C ),
     $                ONE, EI, ERS( C ), EUP( C ), ESI( C ), DS,
     $                EMS( C ), ECS( C ), EN( C ), EN( C ), ANORM, A,
     $                ELD( C ), WORK, INFO )
         IF( INFO.NE.0 ) THEN
            WRITE( *, '(A,I4,A,I4)' ) 'INFO ', INFO, ' EIGEN ', C
            STOP 1
         END IF
         WRITE( *, '(A,I4)' ) 'CASE', C
         DO 270 I = 1, EN( C )
            WRITE( *, FMT ) D( I )
  270    CONTINUE
         IF( ESI( C ).EQ.'T' ) THEN
            DO 275 I = 1, EN( C )
               WRITE( *, FMT ) DS( I )
  275       CONTINUE
         END IF
         DO 280 I = 1, ELD( C )*EN( C )
            WRITE( *, FMT ) A( I )
  280    CONTINUE
         WRITE( *, '(4I6)' ) ISEED
  290 CONTINUE
      END
'''

MAIN = r'''
      SUBROUTINE SEEDS( ISEED )
      INTEGER ISEED( 4 )
      ISEED( 1 ) = 1988
      ISEED( 2 ) = 1989
      ISEED( 3 ) = 1990
      ISEED( 4 ) = 1991
      END
      PROGRAM ORACLE
      CHARACTER*8 ARG
      CALL GET_COMMAND_ARGUMENT( 1, ARG )
      IF( ARG( 1:1 ).EQ.'D' ) THEN
         CALL DRUN( 'D' )
      ELSE
         CALL SRUN( 'S' )
      END IF
      END
'''


def constant(v):
    """A number exact at both widths as a Fortran real constant."""
    return repr(float(v))


# The dlatmr and dlatme cases' columns of the driver's DATA: the name,
# the field and whether it is a character (True), an integer (False)
# or a real (None).
RANDOM_COLUMNS = [
    ('RSY', lambda c: c[0], True), ('RDI', lambda c: c[1], True),
    ('RMO', lambda c: c[2], False), ('RCO', lambda c: c[3], None),
    ('RRS', lambda c: c[4], True), ('RKL', lambda c: c[5], False),
    ('RKU', lambda c: c[6], False), ('RM', lambda c: c[7], False),
    ('RN', lambda c: c[8], False), ('RSP', lambda c: c[9], None),
    ('RAM', lambda c: c[10][0], None), ('RAE', lambda c: c[10][1], False),
    ('RPK', lambda c: c[11], True), ('RLD', lambda c: c[12], False)]
EIGEN_COLUMNS = [
    ('EN', lambda c: c[0], False), ('EDI', lambda c: c[1], True),
    ('EMO', lambda c: c[2], False), ('ECO', lambda c: c[3], None),
    ('ERS', lambda c: c[4], True), ('EUP', lambda c: c[5], True),
    ('ESI', lambda c: c[6], True), ('EMS', lambda c: c[7], False),
    ('ECS', lambda c: c[8], None), ('EAM', lambda c: c[9][0], None),
    ('EAE', lambda c: c[9][1], False), ('ELD', lambda c: c[10], False)]


def driver(prefix):
    """The driver at one precision: 'D' or 'S'."""
    data = []
    kinds, ips, ims, ms, ns, lds, kls, kus, mds, pks, sys_ = (
        [] for _ in range(11))
    for case in CASES:
        if case[0] == 'raw':
            _, sym, mode, kl, ku, m, n, pack, lda = case
            kinds.append(2)
            ips.append(1)
            ims.append(0)
            kls.append(kl)
            kus.append(ku)
            mds.append(mode)
            sys_.append(sym)
        else:
            path, imat, m, n, pack, lda = case
            kinds.append(1)
            ips.append(PATHS.index(path) + 1)
            ims.append(imat)
            kls.append(0)
            kus.append(0)
            mds.append(0)
            sys_.append('N')
        ms.append(m)
        ns.append(n)
        pks.append(pack)
        lds.append(lda)

    def emit(name, values, quote=False):
        for start in range(0, len(values), 8):
            part = values[start:start + 8]
            text = ', '.join(("'%s'" % v) if quote else str(v) for v in part)
            data.append('      DATA ( %s( I ), I = %d, %d ) / %s /'
                        % (name, start + 1, start + len(part), text))

    emit('KND', kinds)
    emit('IP', ips)
    emit('IM', ims)
    emit('MM', ms)
    emit('NN', ns)
    emit('LD', lds)
    emit('KLS', kls)
    emit('KUS', kus)
    emit('MDS', mds)
    emit('PK', pks, True)
    emit('SY', sys_, True)
    for name, column, quote in RANDOM_COLUMNS:
        emit(name, [constant(v) if quote is None else v
                    for v in (column(c) for c in RANDOM_CASES)],
             quote is True)
    for name, column, quote in EIGEN_COLUMNS:
        emit(name, [constant(v) if quote is None else v
                    for v in (column(c) for c in EIGEN_CASES)],
             quote is True)
    text = DRIVER.format(ncases=len(CASES), ruv=RUV, rnv=RNV,
                         nrandom=len(RANDOM_CASES),
                         neigen=len(EIGEN_CASES), data='\n'.join(data))
    real = 'DOUBLE PRECISION' if prefix == 'D' else 'REAL'
    fmt = "'(ES26.17E3)'" if prefix == 'D' else "'(ES17.9E3)'"
    text = text.replace('REAL_T', real)
    text = text.replace('XRUN', prefix + 'RUN')
    for name in ('XLARUV', 'XLARNV', 'XLARAN', 'XLARND', 'XLATB4',
                 'XLATMS', 'XLATMR', 'XLATME'):
        text = text.replace(name, prefix + name[1:])
    text = text.replace('WRITE( *, FMT )', 'WRITE( *, %s )' % fmt)
    return text


def build(lapack, work):
    sources = []
    for p in 'ds':
        sources += [os.path.join(lapack, 'TESTING', 'MATGEN', p + r + '.f')
                    for r in MATGEN]
        sources += [os.path.join(lapack, 'SRC', p + r + '.f') for r in SRC_F]
        sources += [os.path.join(lapack, 'SRC', p + r + '.f90')
                    for r in SRC_F90]
        sources += [os.path.join(lapack, 'BLAS', 'SRC', p + r + '.f')
                    for r in BLAS if r != 'nrm2']
        sources.append(os.path.join(lapack, 'BLAS', 'SRC', p + 'nrm2.f90'))
        sources.append(os.path.join(lapack, 'TESTING', 'LIN', p + 'latb4.f'))
    sources += [os.path.join(lapack, 'BLAS', 'SRC', 'lsame.f'),
                os.path.join(lapack, 'BLAS', 'SRC', 'xerbla.f'),
                os.path.join(lapack, 'BLAS', 'SRC', 'idamax.f'),
                os.path.join(lapack, 'BLAS', 'SRC', 'isamax.f'),
                os.path.join(lapack, 'SRC', 'lsamen.f'),
                os.path.join(lapack, 'INSTALL', 'dlamch.f'),
                os.path.join(lapack, 'INSTALL', 'slamch.f')]
    driver_path = os.path.join(work, 'driver.f')
    with open(driver_path, 'w') as f:
        f.write(MAIN)
        f.write(driver('D'))
        f.write(driver('S'))
    constants = os.path.join(lapack, 'SRC', 'la_constants.f90')
    exe = os.path.join(work, 'oracle')
    flags = ['-O2', '-ffp-contract=off', '-std=legacy', '-J', work]
    isnan = os.path.join(lapack, 'SRC', 'la_xisnan.F90')
    objects = [os.path.join(work, 'la_constants.o'),
               os.path.join(work, 'la_xisnan.o'),
               os.path.join(work, 'driver.o')]
    subprocess.run(['gfortran'] + flags + ['-c', constants, '-o',
                    objects[0]], check=True)
    subprocess.run(['gfortran'] + flags + ['-c', isnan, '-o', objects[1]],
                   check=True)
    subprocess.run(['gfortran'] + flags + ['-ffixed-line-length-none', '-c',
                    driver_path, '-o', objects[2]], check=True)
    subprocess.run(['gfortran'] + flags + objects + sources + ['-o', exe],
                   check=True, cwd=work)
    return exe


def run(exe, prefix):
    out = subprocess.run([exe, prefix], check=True, capture_output=True,
                         text=True).stdout
    values, seeds = [], []
    for line in out.splitlines():
        words = line.split()
        if not words or words[0] == 'CASE':
            continue
        if len(words) == 4:
            seeds += [int(w) for w in words]
        else:
            values.append(float(words[0].replace('D', 'E')))
    return values, seeds


def literal(x, single):
    if single:
        x = struct.unpack('f', struct.pack('f', x))[0]
    if x == 0:
        return '-0.0' if str(x).startswith('-') else '0.0'
    return x.hex().replace('0x1.0000000000000p', '0x1.0p')


def case_table():
    """The cases as main.ldn's `oracle_case` records."""
    packs = 'NULBZ'
    syms = 'NSP'
    rows = []
    for case in CASES:
        if case[0] == 'raw':
            _, sym, mode, kl, ku, m, n, pack, lda = case
            path, imat = 0, 0
        else:
            name, imat, m, n, pack, lda = case
            path, sym, mode, kl, ku = PATHS.index(name) + 1, 'N', 0, 0, 0
        rows.append('    (path: %d, imat: %d, sym: %d, mode: %d, kl: %d, ku: %d,'
                    ' m: %d, n: %d, pack: %d, lda: %d)'
                    % (path, imat, syms.index(sym), mode, kl, ku, m, n,
                       packs.index(pack), lda))
    return ('case_count: usize = %d\n\ncases: [case_count]oracle_case = [\n'
            % len(CASES) + ',\n'.join(rows) + '\n]')


def random_table():
    """The dlatmr cases as main.ldn's `random_case` records."""
    rows = []
    for (sym, dist, mode, cond, rsign, kl, ku, m, n, sparse, anorm, pack,
         lda) in RANDOM_CASES:
        rows.append('    (sym: %d, which: %d, mode: %d, cond: %d, signs: %s,'
                    ' kl: %d, ku: %d, m: %d, n: %d, sparse: %r,'
                    ' mantissa: %d, exponent: %d, pack: %d, lda: %d)'
                    % ('NS'.index(sym), 'USN'.index(dist), mode, cond,
                       'true' if rsign == 'T' else 'false', kl, ku, m, n,
                       float(sparse), anorm[0], anorm[1], 'NUL'.index(pack),
                       lda))
    return ('random_count: usize = %d\n\n'
            'random_cases: [random_count]random_case = [\n'
            % len(RANDOM_CASES) + ',\n'.join(rows) + '\n]')


def eigen_table():
    """The dlatme cases as main.ldn's `eigen_case` records."""
    rows = []
    for (n, dist, mode, cond, rsign, upper, sim, modes, conds, anorm,
         lda) in EIGEN_CASES:
        flag = lambda c: 'true' if c == 'T' else 'false'  # noqa: E731
        rows.append('    (n: %d, which: %d, mode: %d, cond: %d, signs: %s,'
                    ' upper: %s, similar: %s, modes: %d, conds: %d,'
                    ' mantissa: %d, exponent: %d, lda: %d)'
                    % (n, 'USN'.index(dist), mode, cond, flag(rsign),
                       flag(upper), flag(sim), modes, conds, anorm[0],
                       anorm[1], lda))
    return ('eigen_count: usize = %d\n\n'
            'eigen_cases: [eigen_count]eigen_case = [\n'
            % len(EIGEN_CASES) + ',\n'.join(rows) + '\n]')


def table(name, kind, values, per_line):
    lines = ['%s: [%d]%s = [' % (name, len(values), kind)]
    for start in range(0, len(values), per_line):
        part = values[start:start + per_line]
        end = ',' if start + per_line < len(values) else ''
        lines.append('    ' + ', '.join(part) + end)
    lines.append(']')
    return '\n'.join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    parser.add_argument('--lapack', required=True,
                        help='the Reference-LAPACK 3.12.1 source tree')
    parser.add_argument('--work', required=True,
                        help='a scratch directory for the build')
    parser.add_argument('--output', default=FIXTURE,
                        help='the expected.ldn to write')
    args = parser.parse_args()
    exe = build(args.lapack, args.work)
    d_values, d_seeds = run(exe, 'D')
    s_values, s_seeds = run(exe, 'S')
    parts = ['--  Generated by compiler/tests/lapack/oracle/oracle.py from',
             '--  Reference-LAPACK 3.12.1 compiled by gfortran: the cases of',
             '--  cases.py and what LAPACK draws for them, at double precision',
             '--  and at single, in the order main.ldn walks them.  Do not edit.',
             '']
    parts.append(case_table())
    parts.append('')
    parts.append(random_table())
    parts.append('')
    parts.append(eigen_table())
    parts.append('')
    parts.append(table('expected_64', 'f64',
                       [literal(v, False) for v in d_values], 3))
    parts.append('')
    parts.append(table('expected_32', 'f32',
                       [literal(v, True) for v in s_values], 4))
    parts.append('')
    parts.append(table('seeds_64', 'i32', [str(v) for v in d_seeds], 8))
    parts.append('')
    parts.append(table('seeds_32', 'i32', [str(v) for v in s_seeds], 8))
    with open(args.output, 'w') as f:
        f.write('\n'.join(parts) + '\n')
    print('%s: %d values and %d seed words a width'
          % (args.output, len(d_values), len(d_seeds)))


if __name__ == '__main__':
    main()
