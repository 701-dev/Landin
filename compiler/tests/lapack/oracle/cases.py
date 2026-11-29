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

# The random numbers: dlaruv's first numbers and dlarnv's of each
# distribution past a 64-number batch.
RUV = 8
RNV = 130
