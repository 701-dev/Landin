"""Reference values for the learn-linear and learn-logistic fixtures.

Run with scikit-learn 1.8.0, NumPy 2.4.4 and SciPy 1.17.1:

    nix shell --impure --expr 'with import <nixpkgs> {};
      python3.withPackages (p: [p.scikit-learn p.numpy p.scipy])' \\
      -c python3 compiler/tests/learn/answers_regression.py

The datasets are read as scripts/learn_datasets.py reads them, from its
cache of the UCI archives pinned by SHA-256, so the values are those the
fixtures' imported modules hold.  Each answer is printed as a Landin array
of f64 in hex, or of usize for classes, in the order the fixtures check
them.

learn-linear, on NASA's airfoil self-noise data (1503 samples, 5
features, the sound pressure as the target):
- `LinearRegression()`: the 5 coefficients and the intercept;
- `Ridge(alpha=10.0)`, which takes its `cholesky` solver for dense data:
  the 5 coefficients and the intercept;
- the first 4 samples' predictions of the least-squares model;
- the same three for the features standardized by their means and
  population standard deviations, as `StandardScaler`, which the f32
  checks take: raw, the centred data's condition, 3.8e5, is past the
  rank threshold eps*max(rows, columns) at f32;
and on iris (150 samples) the petal width fitted on sepal length, sepal
width, petal length and sepal length again, a design of rank 3, by
`LinearRegression()`, whose least-norm answer splits the repeated
column's coefficient in two; and `Ridge(alpha=1.0)` of the petal width
on the first three features and a constant column of 5, whose
coefficient is 0.

learn-logistic:
- iris's versicolor (class 0 here) against virginica (class 1), 100
  samples of the 4 raw features, `LogisticRegression(C=1.0, tol=1e-12,
  solver='newton-cholesky')`: the 4 coefficients and the intercept, the
  first 3 samples' probabilities of class 1, and every sample's class;
- wine's 178 samples standardized by their means and population standard
  deviations, as `StandardScaler`, 3 classes, the same model, which is
  multinomial for 3 classes: the 3 by 13 coefficients, the 3 intercepts,
  the first 3 samples' 3 probabilities, and every sample's class.
`solver='lbfgs'` is fitted beside each and its largest difference from
the Newton fit printed, to show how far the comparison would trust it.
"""
import sys
from pathlib import Path

import numpy as np
import scipy
import sklearn
from sklearn.linear_model import LinearRegression, LogisticRegression, Ridge

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'scripts'))
import learn_datasets  # noqa: E402


def load():
    found = learn_datasets.datasets(learn_datasets.cache_dir(), False)
    out = {}
    for name, (_spec, features, labels, targets) in found.items():
        out[name] = (np.array(features, dtype=np.float64),
                     np.array(labels) if labels is not None else np.array(targets))
    return out


def floats(name, values):
    values = [float(v) for v in np.ravel(values)]
    print('%s: [%d]f64 = [%s]' % (name, len(values), ', '.join(v.hex() for v in values)))


def counts(name, values):
    values = [int(v) for v in np.ravel(values)]
    print('%s: [%d]usize = [%s]' % (name, len(values), ', '.join(str(v) for v in values)))


def relative(a, b):
    a = np.ravel(a)
    b = np.ravel(b)
    return float(np.max(np.abs(a - b) / np.maximum(np.abs(b), 1e-300)))


def linear(data):
    x, y = data['airfoil']
    least = LinearRegression().fit(x, y)
    floats('airfoil_least_squares', np.append(least.coef_, least.intercept_))
    ridge = Ridge(alpha=10.0).fit(x, y)
    assert ridge.solver == 'auto'
    floats('airfoil_ridge', np.append(ridge.coef_, ridge.intercept_))
    floats('airfoil_predictions', least.predict(x[:4]))
    scaled = (x - x.mean(axis=0)) / x.std(axis=0)
    least = LinearRegression().fit(scaled, y)
    floats('airfoil_scaled_least_squares', np.append(least.coef_, least.intercept_))
    ridge = Ridge(alpha=10.0).fit(scaled, y)
    floats('airfoil_scaled_ridge', np.append(ridge.coef_, ridge.intercept_))
    floats('airfoil_scaled_predictions', least.predict(scaled[:4]))
    iris, _labels = data['iris']
    design = iris[:, [0, 1, 2, 0]]
    repeated = LinearRegression().fit(design, iris[:, 3])
    print('-- rank of the repeated design:', repeated.rank_)
    floats('iris_repeated', np.append(repeated.coef_, repeated.intercept_))
    constant = np.column_stack([iris[:, :3], np.full(len(iris), 5.0)])
    ridge = Ridge(alpha=1.0).fit(constant, iris[:, 3])
    floats('iris_constant_ridge', np.append(ridge.coef_, ridge.intercept_))


def logistic(data):
    iris, labels = data['iris']
    chosen = labels > 0
    x = iris[chosen]
    y = (labels[chosen] == 2).astype(int)
    model = LogisticRegression(C=1.0, tol=1e-12, max_iter=1000, solver='newton-cholesky')
    model.fit(x, y)
    other = LogisticRegression(C=1.0, tol=1e-12, max_iter=10000, solver='lbfgs').fit(x, y)
    print('-- iris binary: Newton steps %d, lbfgs differs by %.3g relative'
          % (model.n_iter_[0], relative(other.coef_, model.coef_)))
    floats('iris_binary', np.append(model.coef_, model.intercept_))
    floats('iris_binary_probabilities', model.predict_proba(x[:3])[:, 1])
    counts('iris_binary_classes', model.predict(x))
    wine, classes = data['wine']
    scaled = (wine - wine.mean(axis=0)) / wine.std(axis=0)
    model = LogisticRegression(C=1.0, tol=1e-12, max_iter=1000, solver='newton-cholesky')
    model.fit(scaled, classes)
    other = LogisticRegression(C=1.0, tol=1e-12, max_iter=10000, solver='lbfgs')
    other.fit(scaled, classes)
    print('-- wine multinomial: Newton steps %d, intercepts sum %.3g, lbfgs differs by %.3g'
          % (model.n_iter_[0], model.intercept_.sum(),
             np.max(np.abs(other.coef_ - model.coef_))))
    floats('wine_multinomial', np.append(model.coef_, model.intercept_))
    floats('wine_probabilities', model.predict_proba(scaled[:3]))
    counts('wine_classes', model.predict(scaled))


def main():
    print('-- scikit-learn %s, NumPy %s, SciPy %s'
          % (sklearn.__version__, np.__version__, scipy.__version__))
    data = load()
    linear(data)
    logistic(data)


if __name__ == '__main__':
    main()
