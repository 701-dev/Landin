#!/usr/bin/env python3
"""The answers the learn-kmeans and learn-components fixtures hold.

Computed with scikit-learn 1.8.0 on NumPy 2.4.4 and SciPy 1.17.1, from
the UCI datasets as scripts/learn_datasets.py reads them from its cache
(fetch them first with `python3 scripts/learn_datasets.py --fetch`):

    nix shell --impure --expr 'with import <nixpkgs> {};
      python3.withPackages (p: [p.scikit-learn p.numpy p.scipy])' \\
      -c python3 compiler/tests/learn/answers_cluster.py kmeans|components

`kmeans` prints, as Landin declarations to paste into the fixture,
KMeans(init=centres, n_init=1, algorithm='lloyd', tol=0)'s labels,
centres, inertia and iteration count for Iris from samples 0, 50 and
100; for Iris from those and a centre at 20 in every feature, which no
sample is nearest, so that the first iteration moves an empty cluster;
and for Wine standardized as StandardScaler does from samples 0, 59 and
130; then the least inertia KMeans(n_clusters=3, n_init=10) finds on
Iris over random_state 0 to 9.  `components` prints PCA(svd_solver=
'full')'s means, components, explained variances, their ratios and the
singular values for Iris, all four components, and standardized Wine,
the first five, and the scores of every seventh sample.
"""
import os
import sys
from pathlib import Path

#  scikit-learn sums the inertia over threads, whose number changes its
#  last bit from run to run: one thread makes the answers reproducible.
os.environ['OMP_NUM_THREADS'] = '1'

import numpy as np  # noqa: E402
import sklearn  # noqa: E402
from sklearn.cluster import KMeans  # noqa: E402
from sklearn.decomposition import PCA  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'scripts'))
import learn_datasets  # noqa: E402

assert sklearn.__version__ == '1.8.0', sklearn.__version__
assert np.__version__ == '2.4.4', np.__version__


def load(name):
    found = learn_datasets.datasets(learn_datasets.cache_dir(), False)
    _, features, labels, targets = found[name]
    return np.array(features, dtype=np.float64), labels


def standardized(x):
    """As StandardScaler: mean and population deviation."""
    return (x - x.mean(axis=0)) / x.std(axis=0)


def table(head, items):
    """A declaration `head` = [items], wrapped at 99 columns under its bracket."""
    lines, line = [], head + ' = ['
    indent = ' ' * len(line)
    for at, item in enumerate(items):
        text = item + (']' if at == len(items) - 1 else ',')
        if len(line) + 1 + len(text) > 99 and line.strip() not in ('', head + ' = ['):
            lines.append(line.rstrip())
            line = indent + text
        else:
            line += ('' if line.endswith('[') or line == indent else ' ') + text
    lines.append(line)
    print('\n'.join(lines))
    print()


def floats(name, values):
    values = [float(v) for v in np.ravel(values)]
    table('%s: [%d]f64' % (name, len(values)),
          [v.hex() if v != 0.0 else '0.0' for v in values])


def counts(name, values):
    values = [int(v) for v in np.ravel(values)]
    table('%s: [%d]u8' % (name, len(values)), [str(v) for v in values])


def kmeans(name, x, init):
    model = KMeans(n_clusters=len(init), init=init, n_init=1, algorithm='lloyd', tol=0.0,
                   max_iter=300).fit(x)
    counts(name + '_labels', model.labels_)
    floats(name + '_centres', model.cluster_centers_)
    floats(name + '_inertia', [model.inertia_])
    print('%s_iterations: usize = %d' % (name, model.n_iter_))
    print()


def main(part):
    iris, _ = load('iris')
    wine = standardized(load('wine')[0])
    if part == 'kmeans':
        kmeans('iris', iris, iris[[0, 50, 100]])
        far = np.vstack([iris[[0, 50, 100]], np.full((1, 4), 20.0)])
        kmeans('iris_far', iris, far)
        kmeans('wine', wine, wine[[0, 59, 130]])
        best = min(KMeans(n_clusters=3, n_init=10, random_state=seed).fit(iris).inertia_
                   for seed in range(10))
        floats('iris_best', [best])
    elif part == 'components':
        for name, x, q in (('iris', iris, 4), ('wine', wine, 5)):
            model = PCA(n_components=q, svd_solver='full').fit(x)
            floats(name + '_means', model.mean_)
            floats(name + '_components', model.components_)
            floats(name + '_variances', model.explained_variance_)
            floats(name + '_ratios', model.explained_variance_ratio_)
            floats(name + '_values', model.singular_values_)
            floats(name + '_scores', model.transform(x)[::7])
    else:
        raise SystemExit('answers_cluster.py kmeans|components')


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else 'kmeans')
