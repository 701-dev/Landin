"""Exact references for the survey cases of statistics-moments and statistics-quantiles."""
from fractions import Fraction

values = [5, 1, 5, 9, -2]
weights = [Fraction(1, 2), 1, Fraction(3, 2), 0, 1]
total = sum(weights)
mean = sum(w * x for x, w in zip(values, weights)) / total
print(total, mean)
for k in range(2, 5):
    print(sum(w * (x - mean)**k for x, w in zip(values, weights)))

ordered = sorted(values)
for i in range(9):
    rank = Fraction(i, 8) * (len(values) - 1)
    left = int(rank)
    right = -int(-rank // 1)
    print((1 - (rank - left)) * ordered[left] + (rank - left) * ordered[right])
