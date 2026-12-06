"""Reference values for the learn-trees fixture.

Run with scikit-learn 1.8.0, NumPy 2.4.4, SciPy 1.17.1 and mpmath 1.4.1:

    nix shell --impure --expr 'with import <nixpkgs> {};
      python3.withPackages (p: [p.scikit-learn p.numpy p.scipy p.mpmath])' \\
      -c python3 compiler/tests/learn/answers_trees.py

The datasets are read through scripts/learn_datasets.py from its cache,
verified by hash.  For each tree the fixture grows, scikit-learn's
DecisionTreeClassifier or DecisionTreeRegressor is fitted with the first
`random_state` from 0 whose tree is the one numeric/learn's rule grows: at
every inner node, the split whose impurity reduction is greatest in exact
arithmetic (fractions for Gini's and the squared error's, mpmath at 50
digits for the entropy's), the first in order of feature and then of
threshold among equal ones.  scikit-learn visits the features in an order
that `random_state` draws and keeps the first strictly better split, so
where two splits tie, which it takes depends on that order; and where one
partition of the samples comes from two features, its own rounding picks
one.  The check below proves the chosen tree is the rule's at every node:
the same feature and the same samples on each side.

Printed, as Landin arrays: each tree's shape, its nodes (feature, left,
right, samples), its thresholds at f64 and at f32 (the midpoint of the
two values of the split feature either side of it, computed at that
width, the lower value when the midpoint rounds to the upper), its values
and impurities rounded from their exact values, and scikit-learn's
predictions.  Also printed, as comments: scikit-learn's own largest
relative difference from the exact values, the least relative gap between
the best split and the next best other partition over every node (a
measure of how far the choice is from a rounding tie), and that f32
rounding keeps every feature's distinct values distinct and in order.
"""
import math
import pathlib
import sys
from fractions import Fraction

import mpmath
import numpy as np
import scipy
import sklearn
from sklearn.tree import DecisionTreeClassifier, DecisionTreeRegressor

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3] / 'scripts'))
import learn_datasets  # noqa: E402

mpmath.mp.dps = 50

#  name, dataset, measure, max_depth, min_samples_split, min_samples_leaf
TREES = [
    ('iris_gini', 'iris', 'gini', None, 2, 1),
    ('iris_entropy', 'iris', 'entropy', 3, 2, 1),
    ('wine_gini', 'wine', 'gini', None, 2, 1),
    ('wine_entropy', 'wine', 'entropy', None, 10, 4),
    ('airfoil', 'airfoil', 'squared_error', 5, 2, 1),
]
#  Every 15th airfoil sample's prediction is printed.
AIRFOIL_STRIDE = 15


def proxy(kind, ys, left, right, classes):
    """The quantity the rule maximizes for a split into `left` and `right`."""
    if kind == 'squared_error':
        sl = sum(ys[i] for i in left)
        sr = sum(ys[i] for i in right)
        return sl * sl / len(left) + sr * sr / len(right)
    cl = [0] * classes
    cr = [0] * classes
    for i in left:
        cl[ys[i]] += 1
    for i in right:
        cr[ys[i]] += 1
    if kind == 'gini':
        return (Fraction(sum(c * c for c in cl), len(left))
                + Fraction(sum(c * c for c in cr), len(right)))
    def bits(cs, n):
        return sum(c * mpmath.log(mpmath.mpf(c) / n, 2) for c in cs if c)
    return bits(cl, len(left)) + bits(cr, len(right))


def best_split(X, ys, samples, kind, classes, leaf):
    """(value, feature, left set) of the rule's split, and every candidate."""
    best = None
    candidates = []
    n = len(samples)
    for f in range(X.shape[1]):
        order = sorted(samples, key=lambda i: (X[i, f], i))
        if kind == 'squared_error':
            total = sum(ys[i] for i in order)
            sl = Fraction(0)
        for p in range(1, n):
            if kind == 'squared_error':
                sl += ys[order[p - 1]]
            if p < leaf or n - p < leaf or X[order[p - 1], f] == X[order[p], f]:
                continue
            if kind == 'squared_error':
                sr = total - sl
                value = sl * sl / p + sr * sr / (n - p)
            else:
                value = proxy(kind, ys, order[:p], order[p:], classes)
            part = frozenset(order[:p])
            candidates.append((value, f, part))
            if best is None or value > best[0]:
                best = (value, f, part)
    return best, candidates


def midpoint(low, high, dtype):
    low = dtype(low)
    high = dtype(high)
    two = dtype(2)
    middle = low / two + high / two
    if middle == high or math.isinf(middle):
        middle = low
    return middle


def exact_node(kind, ys, samples, classes):
    """(values, impurity) of a node, exact, rounded to f64."""
    n = len(samples)
    if kind == 'squared_error':
        mean = sum(ys[i] for i in samples) / n
        squares = sum((ys[i] - mean) ** 2 for i in samples) / n
        return [float(mean)], float(squares)
    counts = [0] * classes
    for i in samples:
        counts[ys[i]] += 1
    values = [float(Fraction(c, n)) for c in counts]
    if kind == 'gini':
        impurity = float(1 - Fraction(sum(c * c for c in counts), n * n))
    else:
        impurity = float(-sum(mpmath.mpf(c) / n * mpmath.log(mpmath.mpf(c) / n, 2)
                              for c in counts if c))
    return values, impurity


def check(model, X, ys, kind, classes, leaf):
    """None unless the model's tree is the rule's; else (gap, count of ties)."""
    t = model.tree_
    path = model.decision_path(X).toarray().astype(bool)
    gap = math.inf
    ties = 0
    for node in range(t.node_count):
        if t.children_left[node] == -1:
            continue
        samples = list(np.nonzero(path[:, node])[0])
        best, candidates = best_split(X, ys, samples, kind, classes, leaf)
        left = frozenset(np.nonzero(path[:, t.children_left[node]])[0])
        if left != best[2] or t.feature[node] != best[1]:
            return None
        others = [c[0] for c in candidates if c[2] != best[2]]
        ties += any(v == best[0] for v in others)
        below = [v for v in others if v != best[0]]
        if below:
            spread = abs(best[0]) if best[0] != 0 else 1
            gap = min(gap, float((best[0] - max(below)) / spread))
    return gap, ties


def hexes(values):
    return ['0.0' if float(v) == 0 else float(v).hex() for v in values]


def array(name, kind, items, per_line):
    items = list(items)
    lines = ['%s: [%d]%s = [' % (name, len(items), kind)]
    for at in range(0, len(items), per_line):
        lines.append('    ' + ', '.join(str(i) for i in items[at:at + per_line])
                     + (',' if at + per_line < len(items) else ''))
    lines.append(']')
    return '\n'.join(lines)


def main():
    print('--  Printed by answers_trees.py with scikit-learn %s, NumPy %s,'
          % (sklearn.__version__, np.__version__))
    print('--  SciPy %s and mpmath %s.'
          % (scipy.__version__, mpmath.__version__))
    data = learn_datasets.datasets(learn_datasets.cache_dir(), False)
    for name, dataset, kind, depth, split, leaf in TREES:
        _, features, labels, targets = data[dataset]
        X = np.array(features, dtype=np.float64)
        X32 = X.astype(np.float32)
        for f in range(X.shape[1]):
            distinct = np.unique(X[:, f])
            assert len(np.unique(X32[:, f])) == len(distinct), (name, f)
            assert np.all(np.diff(distinct.astype(np.float32)) > 0), (name, f)
        if kind == 'squared_error':
            y = np.array(targets)
            ys = [Fraction(v) for v in targets]
            classes = 1
        else:
            y = np.array(labels)
            ys = list(labels)
            classes = max(labels) + 1
        for state in range(2000):
            if kind == 'squared_error':
                model = DecisionTreeRegressor(max_depth=depth, min_samples_split=split,
                                              min_samples_leaf=leaf, random_state=state)
            else:
                model = DecisionTreeClassifier(criterion=kind, max_depth=depth,
                                               min_samples_split=split,
                                               min_samples_leaf=leaf, random_state=state)
            model.fit(X, y)
            found = check(model, X, ys, kind, classes, leaf)
            if found is not None:
                break
        else:
            raise SystemExit('%s: no random_state below 2000 grows the rule\'s tree' % name)
        gap, ties = found
        t = model.tree_
        path = model.decision_path(X).toarray().astype(bool)
        nodes = []
        thresholds = []
        thresholds32 = []
        values = []
        impurities = []
        sk_error = 0.0
        for node in range(t.node_count):
            samples = list(np.nonzero(path[:, node])[0])
            inner = t.children_left[node] != -1
            nodes += [t.feature[node] if inner else 0,
                      t.children_left[node] if inner else 0,
                      t.children_right[node] if inner else 0,
                      t.n_node_samples[node]]
            if inner:
                f = t.feature[node]
                left = np.nonzero(path[:, t.children_left[node]])[0]
                right = np.nonzero(path[:, t.children_right[node]])[0]
                low = X[left, f].max()
                high = X[right, f].min()
                thresholds.append(midpoint(low, high, np.float64))
                thresholds32.append(midpoint(low, high, np.float32))
            else:
                thresholds.append(0.0)
                thresholds32.append(0.0)
            node_values, impurity = exact_node(kind, ys, samples, classes)
            values += node_values
            impurities.append(impurity)
            sk_values = t.value[node].ravel()
            for got, want in zip(list(sk_values) + [t.impurity[node]], node_values + [impurity]):
                if want != 0:
                    sk_error = max(sk_error, abs(got - want) / abs(want))
                else:
                    sk_error = max(sk_error, abs(got))
        leaves = int(np.sum(t.children_left == -1))
        print()
        print('--  %s: %s, max_depth %s, min_samples_split %d,'
              % (name, kind, depth, split))
        print('--  min_samples_leaf %d, random_state %d; nodes where another'
              % (leaf, state))
        print('--  partition ties exactly %d; least relative gap to the next'
              % ties)
        print('--  partition %.3g; scikit-learn\'s largest relative difference'
              % gap)
        print('--  from the exact values %.3g.' % sk_error)
        print(array(name + '_shape', 'usize', [t.node_count, leaves, t.max_depth], 3))
        print(array(name + '_nodes', 'usize', nodes, 16))
        print(array(name + '_thresholds', 'f64', hexes(thresholds), 4))
        print(array(name + '_thresholds_32', 'f32', hexes(thresholds32), 4))
        print(array(name + '_values', 'f64', hexes(values), 4))
        print(array(name + '_impurities', 'f64', hexes(impurities), 4))
        if kind == 'squared_error':
            rows = list(range(0, len(y), AIRFOIL_STRIDE))
            print(array(name + '_predicted', 'f64', hexes(model.predict(X[rows])), 4))
        else:
            print(array(name + '_predicted', 'usize', model.predict(X), 25))
    return 0


if __name__ == '__main__':
    sys.exit(main())
