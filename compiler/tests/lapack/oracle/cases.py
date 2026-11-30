"""The cases runtime/dense-lapack-generator checks, shared by the driver
oracle.py writes in Fortran and the fixture data it writes in Landin.

A path case is (path, imat, m, n, pack, lda): dlatb4's parameters for
kind imat of the path, given to dlatms.  A raw case is
('raw', sym, mode, kl, ku, m, n, pack, lda): dlatms with condition 2,
DMAX 1 and DIST 'S', for the branches no path reaches (the rotations
from the top down, which only increasing values take).
"""

PATHS = ['ge', 'gt', 'po', 'pt', 'sy', 'qr']

CASES = []
# DGE: every kind at 4 by 4, and the shapes whose narrow band dlatms
# makes by Givens rotations (n = 2 triangular, and a wide and a tall).
CASES += [('ge', k, 4, 4, 'N', 4) for k in range(1, 12)]
CASES += [('ge', 2, 2, 2, 'N', 2), ('ge', 3, 2, 2, 'N', 2),
          ('ge', 2, 5, 2, 'N', 5), ('ge', 3, 2, 5, 'N', 2),
          ('ge', 4, 5, 3, 'N', 6)]
# DGT: kinds 1-6 in the band storage dchkgt gives dlatms, rotations at
# n = 5, dlagge at n = 3.
CASES += [('gt', k, 5, 5, 'Z', 3) for k in range(1, 7)]
CASES += [('gt', 2, 3, 3, 'Z', 3)]
# DPO: every kind at 4, upper; two lower.
CASES += [('po', k, 4, 4, 'U', 4) for k in range(1, 10)]
CASES += [('po', 2, 4, 4, 'L', 4), ('po', 9, 3, 3, 'L', 5)]
# DSY: every kind at 4, lower; one upper.
CASES += [('sy', k, 4, 4, 'L', 4) for k in range(1, 11)]
CASES += [('sy', 3, 5, 5, 'U', 5)]
# DPT: kinds 1-6 in the lower band storage dchkpt gives, rotations at
# n = 5, dlagsy at n = 2.
CASES += [('pt', k, 5, 5, 'B', 2) for k in range(1, 7)]
CASES += [('pt', 2, 2, 2, 'B', 2)]
# DQR: every kind tall, one wide.
CASES += [('qr', k, 5, 3, 'N', 5) for k in range(1, 9)]
CASES += [('qr', 4, 3, 5, 'N', 3)]
# The rotations from the top down, by values increasing (mode -3).
CASES += [('raw', 'N', -3, 1, 1, 5, 5, 'N', 5),
          ('raw', 'N', -3, 1, 1, 5, 5, 'Z', 3),
          ('raw', 'N', -3, 2, 1, 6, 4, 'N', 6),
          ('raw', 'P', -3, 1, 1, 5, 5, 'B', 2),
          ('raw', 'S', -3, 1, 1, 5, 5, 'U', 5),
          ('raw', 'S', 3, 1, 1, 5, 5, 'L', 5)]
# The eigenvalue programs' other forms: ddrvst's symmetric band stored
# as 'Z', by rotations each way and by dlagsy, and dchkbd's band past
# the matrix's edges.
CASES += [('raw', 'S', 3, 1, 1, 6, 6, 'Z', 6),
          ('raw', 'S', -3, 2, 2, 6, 6, 'Z', 7),
          ('raw', 'S', 3, 3, 3, 6, 6, 'Z', 7),
          ('raw', 'N', 3, 5, 4, 5, 4, 'N', 5),
          ('raw', 'N', 3, 4, 6, 3, 5, 'N', 3)]

# The random numbers: dlaruv's first numbers and dlarnv's of each
# distribution past a 64-number batch.
RUV = 8
RNV = 130

# dlatmr, the matrices of random elements of the eigenvalue and singular
# value test programs: (sym, dist, mode, cond, rsign, kl, ku, m, n,
# sparse, anorm, pack, lda), DMAX 1, GRADE 'N', PIVTNG 'N'.  ANORM is
# (mantissa, exponent), mantissa·2^exponent, exact at both widths; a
# negative mantissa asks for no scaling.  dchkst, ddrvst, dchkhs and
# ddrvev pass SYM 'S' with the band 0 or N, dchkhs and ddrvev SYM 'N'
# with (N, N) and (N, 0), dchkbd SYM 'N' with (0, 0) and the band past
# a rectangle's edges, all of mode 6, DIST 'S', RSIGN 'T', SPARSE 0,
# PACK 'N', ANORM 1 or near overflow or underflow; the rest take the
# other forms the module translates.
ONE, LARGE, SMALL, NONE = (1, 0), (3, 40), (3, -40), (-1, 0)
RANDOM_CASES = [
    ('S', 'S', 6, 1, 'T', 0, 0, 5, 5, 0, ONE, 'N', 5),
    ('S', 'S', 6, 1, 'T', 0, 0, 4, 4, 0, LARGE, 'N', 6),
    ('S', 'S', 6, 1, 'T', 5, 5, 5, 5, 0, ONE, 'N', 5),
    ('S', 'S', 6, 1, 'T', 6, 6, 6, 6, 0, SMALL, 'N', 7),
    ('S', 'S', 6, 1, 'T', 4, 4, 4, 4, 0, LARGE, 'N', 4),
    ('N', 'S', 6, 1, 'T', 5, 5, 5, 5, 0, ONE, 'N', 5),
    ('N', 'S', 6, 1, 'T', 6, 6, 6, 6, 0, LARGE, 'N', 6),
    ('N', 'S', 6, 1, 'T', 5, 0, 5, 5, 0, SMALL, 'N', 5),
    ('N', 'S', 6, 1, 'T', 0, 0, 4, 4, 0, ONE, 'N', 4),
    ('N', 'S', 6, 1, 'T', 6, 4, 6, 4, 0, ONE, 'N', 6),
    ('N', 'S', 6, 1, 'T', 3, 6, 3, 6, 0, SMALL, 'N', 4),
    ('N', 'S', 6, 1, 'T', 4, 2, 4, 2, 0, ONE, 'N', 4),
    # The other forms: a band, the sparsity, the other distributions,
    # the modes that scale D to DMAX, the triangles, no scaling.
    ('N', 'S', 6, 1, 'T', 1, 2, 5, 6, 0, ONE, 'N', 5),
    ('S', 'S', 6, 1, 'T', 1, 1, 6, 6, 0, ONE, 'N', 6),
    ('N', 'S', 6, 1, 'T', 5, 5, 5, 5, 0.25, ONE, 'N', 5),
    ('S', 'N', 6, 1, 'T', 4, 4, 4, 4, 0.5, LARGE, 'N', 4),
    ('N', 'U', 6, 1, 'T', 4, 4, 4, 4, 0, NONE, 'N', 4),
    ('S', 'S', 3, 64, 'T', 4, 4, 4, 4, 0, ONE, 'N', 4),
    ('N', 'S', -4, 8, 'F', 5, 5, 5, 4, 0, NONE, 'N', 5),
    ('S', 'S', 5, 16, 'T', 5, 5, 5, 5, 0, SMALL, 'U', 5),
    ('S', 'S', 1, 4, 'T', 4, 4, 4, 4, 0, ONE, 'L', 5),
]

# dlatme, dchkhs's and ddrvev's general matrices of given eigenvalues:
# (n, dist, mode, cond, rsign, upper, sim, modes, conds, anorm, lda),
# DMAX 1, EI ' ', KL = KU = N.  They pass DIST 'S', modes 1, 3, 4 and
# 5, COND 1/ulp, RSIGN, UPPER and SIM 'T', MODES 4 with CONDS 1 or
# 1/sqrt(ulp), ANORM 1 or near overflow or underflow; the rest take
# the other forms the module translates.
EIGEN_CASES = [
    (5, 'S', 4, 2 ** 20, 'T', 'T', 'T', 4, 1, ONE, 5),
    (6, 'S', 3, 2 ** 20, 'T', 'T', 'T', 4, 1, LARGE, 6),
    (6, 'S', 1, 2 ** 20, 'T', 'T', 'T', 4, 2 ** 10, SMALL, 7),
    (7, 'S', 5, 2 ** 20, 'T', 'T', 'T', 4, 2 ** 10, ONE, 7),
    (8, 'S', 5, 2 ** 20, 'T', 'T', 'T', 4, 1, ONE, 8),
    (1, 'S', 4, 2 ** 20, 'T', 'T', 'T', 4, 1, ONE, 1),
    (2, 'S', 3, 2 ** 20, 'T', 'T', 'T', 4, 2 ** 10, ONE, 2),
    # The other forms.
    (5, 'N', -5, 64, 'F', 'T', 'T', 3, 8, ONE, 5),
    (5, 'U', 6, 1, 'T', 'T', 'F', 4, 1, NONE, 6),
    (6, 'S', 4, 2 ** 20, 'T', 'F', 'T', -4, 16, LARGE, 6),
    (4, 'S', 2, 16, 'T', 'F', 'F', 4, 1, ONE, 4),
]
