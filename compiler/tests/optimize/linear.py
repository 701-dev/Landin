#!/usr/bin/env python3
"""Print the optimum of each linear program `runtime/optimize-linear-programs`
solves, found independently of the simplex method: every vertex of the
feasible set, each a basic solution of the rows made equations by a slack
variable apiece, is computed in exact rational arithmetic and the least
objective among the feasible ones taken.  A program with no feasible
vertex is infeasible; the unbounded ones are named as such by hand, which
enumeration cannot show, and the fixture holds that the method says so.

    python3 compiler/tests/optimize/linear.py

The fixture keeps the values; this program is how they were computed.
"""
from fractions import Fraction as F
from itertools import combinations

LE, EQ, GE = "<=", "=", ">="

PROBLEMS = [
    ("Wyndor glass", [-3, -5], [[1, 0], [0, 2], [3, 2]], [LE] * 3, [4, 12, 18]),
    ("two rows at least", [1, 1], [[1, 2], [3, 1]], [GE, GE], [4, 6]),
    ("two equations", [1, 1], [[1, 1], [1, -1]], [EQ, EQ], [3, -1]),
    ("infeasible", [1, 1], [[1, 0], [1, 0]], [LE, GE], [1, 2]),
    ("unbounded", [-1, 0], [[1, -1]], [LE], [1]),
    ("Beale's cycling example", [F(-3, 4), 20, F(-1, 2), 6],
     [[F(1, 4), -8, -1, 9], [F(1, 2), -12, F(-1, 2), 3], [0, 0, 1, 0]], [LE] * 3, [0, 0, 1]),
    ("Klee-Minty, n = 4", [-8, -4, -2, -1],
     [[1, 0, 0, 0], [4, 1, 0, 0], [8, 4, 1, 0], [16, 8, 4, 1]], [LE] * 4, [5, 25, 125, 625]),
    ("a redundant equation", [1, -1], [[1, 1], [2, 2]], [EQ, EQ], [2, 4]),
    ("a negative bound", [2, 3], [[-1, -1]], [LE], [-2]),
    ("transportation", [8, 6, 10, 9, 12, 13],
     [[1, 1, 1, 0, 0, 0], [0, 0, 0, 1, 1, 1], [1, 0, 0, 1, 0, 0], [0, 1, 0, 0, 1, 0],
      [0, 0, 1, 0, 0, 1]], [EQ] * 5, [20, 30, 10, 25, 15]),
    ("diet", [F(3, 2), 2, 1, F(5, 2)],
     [[2, 1, 0, 3], [1, 3, 2, 1], [0, 1, 4, 2], [1, 1, 1, 1]], [GE, GE, GE, LE], [8, 12, 10, 9]),
]


def solve(a, b):
    """Solve the square system a·x = b exactly; None when singular."""
    n = len(a)
    m = [[F(v) for v in row] + [F(b[i])] for i, row in enumerate(a)]
    for c in range(n):
        p = next((r for r in range(c, n) if m[r][c] != 0), None)
        if p is None:
            return None
        m[c], m[p] = m[p], m[c]
        for r in range(n):
            if r != c and m[r][c] != 0:
                f = m[r][c] / m[c][c]
                m[r] = [x - f * y for x, y in zip(m[r], m[c])]
    return [m[i][n] / m[i][i] for i in range(n)]


def optimum(costs, rows, relations, bounds):
    n, m = len(costs), len(rows)
    # Equality form: a slack column for each inequality.
    full = [list(map(F, row)) for row in rows]
    slack = 0
    for i, rel in enumerate(relations):
        for k in range(m):
            full[k].append(F(0))
        if rel != EQ:
            full[i][-1] = F(1 if rel == LE else -1)
            slack += 1
    columns = n + m
    best = None
    # The rows may be dependent: try every basis of every rank.
    for rank in range(m, 0, -1):
        for keep in combinations(range(m), rank):
            for basis in combinations(range(columns), rank):
                a = [[full[i][j] for j in basis] for i in keep]
                x = solve(a, [bounds[i] for i in keep])
                if x is None or any(v < 0 for v in x):
                    continue
                point = [F(0)] * columns
                for j, v in zip(basis, x):
                    point[j] = v
                if any(sum(full[i][j] * point[j] for j in range(columns)) != bounds[i]
                       for i in range(m)):
                    continue
                value = sum(F(costs[j]) * point[j] for j in range(n))
                if best is None or value < best[0]:
                    best = (value, point[:n])
        if best is not None:
            return best
    return None


def main():
    for name, costs, rows, relations, bounds in PROBLEMS:
        found = optimum(costs, rows, relations, bounds)
        if name == "unbounded":
            print(f"{name:26} unbounded")
        elif found is None:
            print(f"{name:26} infeasible")
        else:
            value, x = found
            print(f"{name:26} {str(value):>8} = {float(value)!r:22} x = "
                  + ", ".join(str(v) for v in x))


if __name__ == "__main__":
    main()
