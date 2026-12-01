"""Reference values for the learn-prepare and learn-bayes fixtures.

Run with scikit-learn 1.8.0, NumPy 2.4.4 and SciPy 1.17.1:

    nix shell --impure --expr 'with import <nixpkgs> {};
      python3.withPackages (p: [p.scikit-learn p.numpy p.scipy])' \
      -c python3 compiler/tests/learn/answers_prepare.py prepare|bayes [CACHE]

It reads the UCI datasets through scripts/learn_datasets.py from CACHE,
by default the cache that script fetches into, and prints the answers the
fixture named holds, as Landin arrays: floats as f64 in hex, so that the
program reads exactly the double scikit-learn computed, and folds,
classes and counts as u8 or u16.

learn-prepare:
- StandardScaler, MinMaxScaler, MaxAbsScaler and RobustScaler fitted to
  the wine data (178 x 13): each fit's centre and scale per feature
  (mean_ and scale_; data_min_ and data_range_; 0 and max_abs_; center_
  and scale_), and rows 0, 77 and 177 transformed.  StandardScaler and
  RobustScaler on the airfoil data (1503 x 5) likewise, rows 0, 751 and
  1502.
- KFold(5) on iris, KFold(5) on wine and KFold(7) on zoo, and
  StratifiedKFold(5) on iris, (5) and (3) on wine and (5) and (3) on zoo,
  none shuffled: each sample's test fold.
- train_test_split's test counts for 150 samples at 0.25, 178 at 0.3 and
  101 at 0.2.
- accuracy_score and confusion_matrix of a made prediction of iris's
  labels, label + [i % 7 == 0] + [i % 11 == 0] mod 3; mean_squared_error
  and r2_score of a made prediction of airfoil's targets,
  0.875 y + 15.5 + (i % 5 - 2) / 4, every term exact at f32 too.

learn-bayes:
- GaussianNB() on iris and on wine: theta_, var_, class_prior_ and
  epsilon_, predict_log_proba and predict on the training data; and
  cross_val_predict(GaussianNB(), wine, cv=StratifiedKFold(5)).
- CategoricalNB() on zoo (alpha 1) and CategoricalNB(alpha=0.5):
  feature_log_prob_ feature by feature, class by category laid out by
  rows, and the priors exp(class_log_prior_); predict on the training
  data, and for alpha 1 predict_log_proba too.
"""
import pathlib
import sys

import numpy as np
import scipy
import sklearn
from sklearn.metrics import (accuracy_score, confusion_matrix, mean_squared_error,
                             r2_score)
from sklearn.model_selection import (KFold, StratifiedKFold, cross_val_predict,
                                     train_test_split)
from sklearn.naive_bayes import CategoricalNB, GaussianNB
from sklearn.preprocessing import (MaxAbsScaler, MinMaxScaler, RobustScaler,
                                   StandardScaler)

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3] / 'scripts'))
import learn_datasets  # noqa: E402

assert sklearn.__version__ == '1.8.0', sklearn.__version__
assert np.__version__ == '2.4.4', np.__version__
assert scipy.__version__ == '1.17.1', scipy.__version__


def f64(x):
    x = float(x)
    if x == 0.0:
        return '0.0' if np.copysign(1.0, x) > 0 else '-0.0'
    return x.hex()


def floats(name, values):
    return array(name, 'f64', [f64(v) for v in np.ravel(values)])


def whole(name, kind, values):
    return array(name, kind, [str(int(v)) for v in np.ravel(values)])


def array(name, kind, items, width=99):
    """A Landin array declaration, its lines no longer than `width`."""
    head = '%s: [%d]%s = [' % (name, len(items), kind)
    pad = ' ' * len(head)
    lines, line = [], head
    for at, text in enumerate(items):
        text += ']' if at == len(items) - 1 else ','
        if line not in (head, pad) and len(line) + 1 + len(text) > width:
            lines.append(line)
            line = pad
        line += ('' if line in (head, pad) else ' ') + text
    lines.append(line)
    return '\n'.join(lines) + '\n'


def load(cache):
    sets = learn_datasets.datasets(cache, False)
    out = {}
    for name, (spec, features, labels, targets) in sets.items():
        out[name] = (np.array(features, dtype=np.float64),
                     None if labels is None else np.array(labels),
                     None if targets is None else np.array(targets, dtype=np.float64))
    return out


def folds_of(splitter, x, y):
    fold = np.full(len(x), -1)
    for f, (_, test) in enumerate(splitter.split(x, y)):
        fold[test] = f
    assert (fold >= 0).all()
    return fold


def prepare(data):
    out = []
    wine = data['wine'][0]
    airfoil = data['airfoil'][0]
    wine_rows = [0, 77, 177]
    airfoil_rows = [0, 751, 1502]
    fits = [('standard', StandardScaler(), lambda s: (s.mean_, s.scale_)),
            ('min_max', MinMaxScaler(), lambda s: (s.data_min_, s.data_range_)),
            ('max_abs', MaxAbsScaler(), lambda s: (np.zeros_like(s.max_abs_), s.max_abs_)),
            ('robust', RobustScaler(), lambda s: (s.center_, s.scale_))]
    for name, scaler, parts in fits:
        t = scaler.fit_transform(wine)
        centres, scales = parts(scaler)
        out.append('--  %s on wine: centres, scales, rows %s transformed.\n'
                   % (type(scaler).__name__, wine_rows))
        out.append(floats('wine_%s' % name,
                          np.concatenate([centres, scales, t[wine_rows].ravel()])))
    for name, scaler, parts in [fits[0], fits[3]]:
        t = scaler.fit_transform(airfoil)
        centres, scales = parts(scaler)
        out.append('--  %s on airfoil: centres, scales, rows %s\n--  transformed.\n'
                   % (type(scaler).__name__, airfoil_rows))
        out.append(floats('airfoil_%s' % name,
                          np.concatenate([centres, scales, t[airfoil_rows].ravel()])))
    out.append('--  Each sample\'s test fold.\n')
    for name, folds in [('iris', 5), ('wine', 5), ('zoo', 7)]:
        x, y, _ = data[name]
        out.append(whole('k_fold_%s_%d' % (name, folds), 'u8',
                         folds_of(KFold(folds), x, y)))
    for name, folds in [('iris', 5), ('wine', 5), ('wine', 3), ('zoo', 5), ('zoo', 3)]:
        x, y, _ = data[name]
        out.append(whole('stratified_%s_%d' % (name, folds), 'u8',
                         folds_of(StratifiedKFold(folds), x, y)))
    counts = []
    for n, fraction in [(150, 0.25), (178, 0.3), (101, 0.2)]:
        _, test = train_test_split(np.arange(n), test_size=fraction, random_state=0)
        counts.append(len(test))
    out.append('--  train_test_split\'s test counts: 150 at 0.25, 178 at 0.3, 101 at 0.2.\n')
    out.append(whole('test_counts', 'u16', counts))
    y = data['iris'][1]
    i = np.arange(len(y))
    predicted = (y + (i % 7 == 0) + (i % 11 == 0)) % 3
    out.append('--  accuracy_score, then confusion_matrix by rows, of the made iris '
               'prediction.\n')
    out.append(floats('iris_accuracy', [accuracy_score(y, predicted)]))
    out.append(whole('iris_confusion', 'u8', confusion_matrix(y, predicted, labels=[0, 1, 2])))
    t = data['airfoil'][2]
    i = np.arange(len(t))
    made = 0.875 * t + 15.5 + (i % 5 - 2) / 4
    out.append('--  mean_squared_error and r2_score of the made airfoil prediction.\n')
    out.append(floats('airfoil_scores', [mean_squared_error(t, made), r2_score(t, made)]))
    return ''.join(out)


def bayes(data):
    out = []
    for name in ['iris', 'wine']:
        x, y, _ = data[name]
        model = GaussianNB().fit(x, y)
        out.append('--  GaussianNB on %s: theta_, var_, class_prior_, epsilon_.\n' % name)
        out.append(floats('%s_gaussian' % name,
                          np.concatenate([model.theta_.ravel(), model.var_.ravel(),
                                          model.class_prior_, [model.epsilon_]])))
        out.append('--  Its predict_log_proba on the training data, sample by sample.\n')
        out.append(floats('%s_gaussian_posteriors' % name, model.predict_log_proba(x)))
        out.append(whole('%s_gaussian_predicted' % name, 'u8', model.predict(x)))
    x, y, _ = data['wine']
    out.append('--  cross_val_predict(GaussianNB(), wine, cv=StratifiedKFold(5)).\n')
    out.append(whole('wine_gaussian_cross', 'u8',
                     cross_val_predict(GaussianNB(), x, y, cv=StratifiedKFold(5))))
    x, y, _ = data['zoo']
    xs = x.astype(np.int64)
    assert (xs == x).all()
    for alpha, label in [(1.0, 'one'), (0.5, 'half')]:
        model = CategoricalNB(alpha=alpha).fit(xs, y)
        assert list(model.n_categories_) == [2] * 12 + [9] + [2] * 3, model.n_categories_
        out.append('--  CategoricalNB(alpha=%s) on zoo: feature_log_prob_ feature by\n'
                   '--  feature, then the priors.\n' % alpha)
        table = np.concatenate([p.ravel() for p in model.feature_log_prob_])
        out.append(floats('zoo_categorical_%s' % label,
                          np.concatenate([table, np.exp(model.class_log_prior_)])))
        if alpha == 1.0:
            out.append('--  Its predict_log_proba on the training data, sample by sample.\n')
            out.append(floats('zoo_categorical_posteriors', model.predict_log_proba(xs)))
        out.append(whole('zoo_categorical_%s_predicted' % label, 'u8', model.predict(xs)))
    return ''.join(out)


def main(argv):
    which = argv[1] if len(argv) > 1 else 'prepare'
    cache = pathlib.Path(argv[2]) if len(argv) > 2 else learn_datasets.cache_dir()
    data = load(cache)
    print({'prepare': prepare, 'bayes': bayes}[which](data), end='')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
