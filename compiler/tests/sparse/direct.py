"""Reproduce the natural-order CXSparse comparison from the pinned triplets."""
import ctypes as c
from ctypes.util import find_library
import math
from pathlib import Path
import re
import sys


class Matrix(c.Structure):
    """CXSparse cs_di in compressed-column form."""
    _fields_ = [('nzmax', c.c_int), ('m', c.c_int), ('n', c.c_int),
                ('p', c.POINTER(c.c_int)), ('i', c.POINTER(c.c_int)),
                ('x', c.POINTER(c.c_double)), ('nz', c.c_int)]


def compare(name, solve):
    source = (Path(__file__).parent / 'collection' / name / 'matrix.ldn').read_text()
    n = int(re.search(r'order: usize = (\d+)', source)[1])
    rows, cols, values = (part.split(']')[0].strip().rstrip(',').split(',')
                          for part in source.split(' = [')[1:])
    a = [dict() for _ in range(n)]
    for i, j, x in zip(map(int, rows), map(int, cols), map(float, values), strict=True):
        a[i][j] = a[j][i] = x

    # Count structural fill independently by joining later neighbours.
    later = [{j for j in row if j > i} for i, row in enumerate(a)]
    for neighbours in later:
        for i in neighbours:
            later[i].update(j for j in neighbours if j > i)
    stored = n + sum(map(len, later))

    starts, indices, data, b = [0], [], [], []
    for row in a:
        for j in sorted(row):
            indices.append(j)
            data.append(row[j])
        starts.append(len(data))
        total = 0.0
        for value in data[starts[-2]:]:
            total += value
        b.append(total)
    size = len(data)
    matrix = Matrix(size, n, n, (c.c_int * (n + 1))(*starts),
                    (c.c_int * size)(*indices), (c.c_double * size)(*data), -1)
    x = (c.c_double * n)(*b)
    if not solve(0, c.byref(matrix), x):
        raise ValueError(name)
    residual = []
    for i, row in enumerate(a):
        total = 0.0
        for j in sorted(row):
            total += row[j] * x[j]
        residual.append(b[i] - total)
    print(name, n, len(rows), stored, stored - len(rows),
          math.hypot(*residual) / math.hypot(*b))


if __name__ == '__main__':
    lib = c.CDLL(sys.argv[1] if len(sys.argv) > 1 else find_library('cxsparse'))
    solve = lib.cs_di_cholsol
    solve.argtypes = [c.c_int, c.POINTER(Matrix), c.POINTER(c.c_double)]
    for name in ('hb_bcsstk01', 'hb_nos4', 'hb_bcsstk05'):
        compare(name, solve)
