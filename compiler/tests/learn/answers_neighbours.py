"""Reference values for the learn-neighbours fixture.

Run with scikit-learn 1.8.0, NumPy 2.4.4 and SciPy 1.17.1:

    nix shell --impure --expr 'with import <nixpkgs> {};
      python3.withPackages (p: [p.scikit-learn p.numpy p.scipy])' \
      -c python3 compiler/tests/learn/answers_neighbours.py

The datasets come from the cache scripts/learn_datasets.py --fetch fills,
checked by hash.  The program prints Landin arrays for the fixture and,
as comments, how scikit-learn's answers compare with them.

The fixture's own arithmetic is repeated here at each width, operation by
operation in NumPy arrays of that width, so the data and the distances
are bit for bit the program's: the standardization (the mean and the
population variance by sums in sample order, each feature less its mean
over its deviation, a zero deviation taken as 1), the query points (a
sample, or the halfway point of two), and the squared distance (the
squares of the differences added in feature order from zero).  The
neighbours are then the k least (square, row) pairs, the order
`learn.nearest` defines; scikit-learn computes the same neighbours except
where distances tie, and these comments say whether any tie changed an
answer.

- airfoil, standardized, 300 queries for 5 neighbours: the neighbours of
  the first 20 and the k-nearest-neighbour regression of all 300 with
  the whole set as training data, against KNeighborsRegressor(5,
  algorithm='brute') and KDTree.
- iris as it is and wine standardized: k-nearest-neighbour
  classification of every sample, 5 neighbours, under KFold(5) (five
  contiguous folds, the first n mod 5 a sample longer), each fold's
  samples classified from the other four's, against
  KNeighborsClassifier(5, algorithm='brute').
"""
import pathlib
import sys

import numpy as np
import scipy
import sklearn
from sklearn.model_selection import KFold
from sklearn.neighbors import KDTree, KNeighborsClassifier, KNeighborsRegressor

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3] / 'scripts'))
import learn_datasets  # noqa: E402

K = 5
QUERIES = 300
SHOWN = 20


def standardized(features, width_type):
    """The fixture's standardization of the rows `features` at a width."""
    x = np.array(features, dtype=np.float64).astype(width_type)
    n = width_type(x.shape[0])
    total = np.zeros(x.shape[1], dtype=width_type)
    for row in x:
        total = total + row
    mean = total / n
    squares = np.zeros(x.shape[1], dtype=width_type)
    for row in x:
        d = row - mean
        squares = squares + d * d
    deviation = np.sqrt(squares / n)
    deviation[deviation == 0] = width_type(1)
    return (x - mean) / deviation


def queries(x, width_type):
    """The airfoil queries: sample 5t for even t, else halfway from 5t to 5t + 3."""
    out = []
    for t in range(QUERIES):
        if t % 2 == 0:
            out.append(x[5 * t].copy())
        else:
            out.append((x[5 * t] + x[5 * t + 3]) / width_type(2))
    return np.array(out, dtype=width_type)


def squares(x, point):
    """The fixture's squared distances from every row of `x` to `point`."""
    s = np.zeros(x.shape[0], dtype=x.dtype)
    for j in range(x.shape[1]):
        d = x[:, j] - point[j]
        s = s + d * d
    return s


def nearest(x, point, k):
    """The k least (square, row) pairs' rows and distances."""
    s = squares(x, point)
    rows = np.lexsort((np.arange(x.shape[0]), s))[:k]
    return rows, np.sqrt(s[rows])


def vote(labels, rows, classes):
    counts = np.bincount(labels[rows], minlength=classes)
    return int(np.argmax(counts))


def folds(n):
    return [test for _, test in KFold(5).split(np.zeros((n, 1)))]


def classified(x, labels, classes):
    """Each sample's class from the other folds' 5 nearest, by the fixture's rule."""
    out = np.zeros(len(labels), dtype=int)
    for test in folds(len(labels)):
        train = np.setdiff1d(np.arange(len(labels)), test)
        for i in test:
            rows, _ = nearest(x[train], x[i], K)
            out[i] = vote(labels[train], rows, classes)
    return out


def sklearn_classified(x, labels):
    out = np.zeros(len(labels), dtype=int)
    for test in folds(len(labels)):
        train = np.setdiff1d(np.arange(len(labels)), test)
        model = KNeighborsClassifier(K, algorithm='brute').fit(x[train], labels[train])
        out[test] = model.predict(x[test])
    return out


def mean_targets(targets, rows, width_type):
    total = width_type(0)
    for r in rows:
        total = width_type(total + targets[r])
    return width_type(total / width_type(len(rows)))


def array(name, kind, values, per_line=6):
    items = [v.hex() if kind in ('f64',) else str(v) for v in values]
    lines = []
    for start in range(0, len(items), per_line):
        lines.append('    ' + ', '.join(items[start:start + per_line]))
    return '%s: [%d]%s = [\n%s]\n' % (name, len(items), kind, ',\n'.join(lines))


def main():
    print('-- scikit-learn %s, NumPy %s, SciPy %s'
          % (sklearn.__version__, np.__version__, scipy.__version__))
    data = learn_datasets.datasets(learn_datasets.cache_dir(), False)

    _, airfoil_x, _, airfoil_y = data['airfoil']
    targets64 = np.array(airfoil_y, dtype=np.float64)
    targets32 = targets64.astype(np.float32)
    rows_by_width, means_by_width, tied, kd_sets, brute_sets, predicted = {}, {}, {}, {}, {}, {}
    for width_type in (np.float64, np.float32):
        x = standardized(airfoil_x, width_type)
        q = queries(x, width_type)
        targets = targets64 if width_type is np.float64 else targets32
        rows_all, means, ties = [], [], []
        for point in q:
            rows, _ = nearest(x, point, K)
            s = np.sort(squares(x, point))
            ties.append(bool(s[K - 1] == s[K]))
            rows_all.append(rows)
            means.append(mean_targets(targets, rows, width_type))
        rows_by_width[width_type] = np.array(rows_all)
        means_by_width[width_type] = np.array(means, dtype=np.float64)
        tied[width_type] = np.array(ties)
        tree = KDTree(x.astype(np.float64), leaf_size=16)
        _, tree_rows = tree.query(q.astype(np.float64), k=K)
        model = KNeighborsRegressor(K, algorithm='brute').fit(x, targets)
        _, brute_rows = model.kneighbors(q)
        kd_sets[width_type] = np.array([set(a) == set(b) for a, b in zip(tree_rows, rows_all)])
        brute_sets[width_type] = np.array([set(a) == set(b)
                                           for a, b in zip(brute_rows, rows_all)])
        predicted[width_type] = model.predict(q).astype(np.float64)
        name = width_type.__name__
        print('-- airfoil %s: %d of %d queries tie at the 5th neighbour'
              % (name, int(tied[width_type].sum()), QUERIES))
        print('-- airfoil %s: neighbour sets differ from KDTree on %d queries, '
              '%d of them untied; from brute force on %d, %d untied'
              % (name, int((~kd_sets[width_type]).sum()),
                 int((~kd_sets[width_type] & ~tied[width_type]).sum()),
                 int((~brute_sets[width_type]).sum()),
                 int((~brute_sets[width_type] & ~tied[width_type]).sum())))
    same = np.array([set(a) == set(b) for a, b in zip(rows_by_width[np.float64],
                                                     rows_by_width[np.float32])])
    print('-- airfoil: f32 neighbour sets differ from f64 on %d queries, %d of them untied'
          % (int((~same).sum()), int((~same & ~tied[np.float64] & ~tied[np.float32]).sum())))
    settled = (~tied[np.float64] & ~tied[np.float32] & same & brute_sets[np.float64]
               & brute_sets[np.float32])
    print('-- airfoil: %d queries settled (untied at both widths, the same neighbours '
          'in scikit-learn and at both widths)' % int(settled.sum()))
    regression = predicted[np.float64]
    for width_type in (np.float64, np.float32):
        error = np.max(np.abs(means_by_width[width_type] - regression)[settled]
                       / np.abs(regression)[settled])
        print('-- airfoil %s: settled regression within %.3g relative of scikit-learn f64'
              % (width_type.__name__, error))
    error = np.max(np.abs(predicted[np.float32] - regression)[settled]
                   / np.abs(regression)[settled])
    print('-- airfoil: scikit-learn f32 within %.3g of its f64 on settled queries' % error)
    print(array('airfoil_rows', 'usize', [int(v) for v in rows_by_width[np.float64][:SHOWN]
                                          .reshape(-1)], 10))
    shown32 = np.array_equal(rows_by_width[np.float64][:SHOWN], rows_by_width[np.float32][:SHOWN])
    print('-- airfoil: neighbours of the first %d queries equal at f32: %s' % (SHOWN, shown32))
    print(array('airfoil_rows_narrow', 'usize',
                [int(v) for v in rows_by_width[np.float32][:SHOWN].reshape(-1)], 10))
    print('--  scikit-learn f64 regression of each settled query, 0 for the rest')
    print(array('airfoil_regression', 'f64',
                [float(v) if ok else 0.0 for v, ok in zip(regression, settled)], 3))

    for name, scale in (('iris', False), ('wine', True)):
        _, features, labels, _ = data[name]
        labels = np.array(labels)
        classes = int(labels.max()) + 1
        results = {}
        for width_type in (np.float64, np.float32):
            x = (standardized(features, width_type) if scale
                 else np.array(features, dtype=np.float64).astype(width_type))
            ours = classified(x, labels, classes)
            theirs = sklearn_classified(x, labels)
            print('-- %s %s: KNeighborsClassifier differs on %d of %d; accuracy %.4f'
                  % (name, width_type.__name__, int(np.sum(ours != theirs)), len(labels),
                     float(np.mean(ours == labels))))
            results[width_type] = ours
        print('-- %s: f32 classes equal f64 classes: %s'
              % (name, np.array_equal(results[np.float64], results[np.float32])))
        print(array('%s_classes' % name, 'usize', [int(v) for v in results[np.float64]], 25))


if __name__ == '__main__':
    main()
