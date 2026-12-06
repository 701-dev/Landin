# numeric/learn against scikit-learn

`numeric/learn`'s evidence is four public datasets, fetched by hash, and one
reference program a part that runs scikit-learn on them: each fixture
holds the values its program printed and exits 42 only when every check
holds. Discrete results, which are labels, predictions, neighbours, folds
and tree structure, are held exactly; continuous results are held within a
bound stated beside each check, and the tables below give the largest
error measured as a fraction of it. Every fixture runs at f64 and at f32,
and a fixture with more than 41 checks numbers its failures past 42, so no
failure reads as a pass.

## The datasets

`scripts/learn_datasets.py` names four datasets of the UCI Machine
Learning Repository by the URL of the zip archive the repository serves
and that archive's SHA-256, fetches each into `$LANDIN_INPUTS/uci` or
`~/.cache/landin/inputs/uci`, refuses one whose bytes differ, and writes
one file of it as a test-support module, `datasets/NAME/NAME.ldn`: the
number of samples and of features, the features row by row, and the
classes, counted from 0 in the order the dataset's description lists
them, or the targets. Only the notation changes, which the datasets'
CC BY 4.0 licence allows with the notice and citations in
`datasets/NOTICE`.

```sh
python3 scripts/learn_datasets.py --fetch      # fetch, verify and write
python3 scripts/learn_datasets.py --check      # the modules are what the cache writes
python3 scripts/learn_datasets.py --csv DIR    # each dataset as CSV, for a reference program
```

| import | samples x features | labels or targets |
|---|---|---|
| `compiler/tests/learn/datasets/iris` | 150 x 4 | 3 classes; Bezdek's corrected `bezdekIris.data`, as scikit-learn's `load_iris` |
| `compiler/tests/learn/datasets/wine` | 178 x 13 | 3 classes, as `load_wine` |
| `compiler/tests/learn/datasets/airfoil` | 1503 x 5 | targets, the sound pressure in decibels |
| `compiler/tests/learn/datasets/zoo` | 101 x 16 | 7 classes; fifteen columns 0 or 1, the thirteenth the number of legs (0, 2, 4, 5, 6 or 8), the animals' names left out |

A fixture copies a dataset into module-level work arrays of its own width,
never into a large local, since firmware stacks are 4 KiB.

## The reference programs

Each program names the versions it used (scikit-learn 1.8.0, NumPy
2.4.4, SciPy 1.17.1, and mpmath 1.4.1 for the trees' exact proof), reads
the datasets through `scripts/learn_datasets.py`, and prints the values
its fixture holds. None of these packages is part of the pinned
environment: the fixtures keep the values, and the programs are how they
were computed. They run as

    nix shell --impure --expr 'with import <nixpkgs> {};
      python3.withPackages (p: [p.scikit-learn p.numpy p.scipy p.mpmath])' \
      -c python3 compiler/tests/learn/answers_NAME.py [PART]

| program | part | fixtures |
|---|---|---|
| `answers_cluster.py` | `kmeans` or `components` | learn-kmeans, learn-components |
| `answers_neighbours.py` | | learn-neighbours |
| `answers_regression.py` | | learn-linear, learn-logistic |
| `answers_prepare.py` | `prepare` or `bayes` | learn-prepare, learn-bayes |
| `answers_trees.py` | | learn-trees |

`answers_cluster.py` runs with one OpenMP thread, since with more
scikit-learn's inertia changes in its last bit between runs.
`answers_neighbours.py` repeats the fixture's standardization, queries and
squared distances at each width in NumPy arrays of that width. The routines
use only IEEE arithmetic and `core/math`, so every target computes the same
bits, and the draws from a seed are the same on every target.

## k-means and principal components

| fixture | what it holds |
|---|---|
| learn-kmeans | `kmeans`, `kmeans_plus_plus`, `nearest_centres` and their scratch lengths at f64 and f32: from given centres on Iris (samples 0, 50, 100), on Iris with a fourth centre at 20 that leaves a cluster empty in the first iteration, and on standardized Wine (samples 0, 59, 130), labels and iteration counts equal to `KMeans(init=array, n_init=1, algorithm='lloyd', tol=0)`, centres and inertia within tolerance; k-means++ from eight seeds on Iris: distinct samples chosen, every fit converged to a fixed point, at least one reaching `KMeans(n_init=10)`'s least inertia; four samples in two coinciding pairs |
| learn-components | `principal_components`, `principal_components_scratch` and `project` at f64 and f32: `PCA(svd_solver='full')` on Iris (4 components) and standardized Wine (5 of 13): means, signed components, explained variances, ratios, singular values, and the scores of every seventh sample; two samples (one component (0.6, 0.8), ratio 1) and a constant feature (component exactly (1, 0)) |

### Errors measured, as a fraction of each fixture's bound (largest check)

| fixture | quantity | f64 error | f64 bound | fraction | f32 error | f32 bound | fraction |
|---|---|---|---|---|---|---|---|
| learn-kmeans | labels, iteration counts | equal | exact | | equal | exact | |
| learn-kmeans | centres (relative to the largest), inertia (relative) | 5.2e-16 | 2^-46 = 1.4e-14 | 0.036 | 2.9e-7 | 2^-18 = 3.8e-6 | 0.076 |
| learn-kmeans | k-means++ seeds reaching 78.85... (of 8) | 4 | at least 1 | | 4 | at least 1 | |
| learn-components | means (Iris relative to the data's largest, Wine absolute) | 0 | 2^-43 = 1.1e-13 | 0 | 1.7e-7 | 2^-15 = 3.1e-5 | 0.006 |
| learn-components | component elements (absolute) | 8.2e-15 | 1.1e-13 | 0.072 | 1.2e-6 | 3.1e-5 | 0.039 |
| learn-components | variances, ratios, singular values (relative) | 3.4e-15 | 1.1e-13 | 0.030 | 1.2e-6 | 3.1e-5 | 0.038 |
| learn-components | scores (relative to the largest score) | 4.9e-15 | 1.1e-13 | 0.043 | 8.6e-7 | 3.1e-5 | 0.028 |

## Nearest neighbours

| fixture | what it holds |
|---|---|
| learn-neighbours | k-d tree, brute-force and radius search, vote and mean, at f64 and f32: airfoil standardized (1503 x 5, leaves of 16), 300 queries for 5 neighbours equal to brute force exactly, rows and distances; the first 20 queries' rows equal the reference's; the 5-neighbour mean of the 273 settled queries against `KNeighborsRegressor(5, algorithm='brute')`; the tree computes under a tenth of brute force's distances; `within` at the 5th distance on every 10th query equals a direct test; wine standardized (178 x 13, leaves of 8), every sample's 5 neighbours tree = brute force; Iris raw and Wine standardized 5-neighbour classification under `KFold(5)` equal to `KNeighborsClassifier(5, algorithm='brute')` on every sample; edges (k = 0, k = n, an empty tree, identical samples, a tied vote, an empty mean, a negative radius, a tie across a plane) |

| what | bound | largest error | fraction |
|---|---|---|---|
| tree against brute force, airfoil 300 queries, wine 178, both widths | exact | 0 | |
| neighbour rows, first 20 airfoil queries, against the reference's rule | exact | 0 | |
| `KNeighborsClassifier`, Iris 150 and Wine 178, both widths | exact | 0 differences | |
| `KNeighborsRegressor` at f64, 273 settled queries | 2^-50 relative | 2.48e-16 | 0.28 |
| f32 mean against scikit-learn at f64, the same queries | 2^-21 relative | 1.44e-7 | 0.30 |

Scikit-learn's differences from the fixture, all explained by ties: its
`KDTree`'s 5-neighbour sets differ on 7 of the 300 airfoil queries at f64
(4 at f32), all tied at the 5th neighbour; its brute force's on 11 (5),
two of the f64 ones untied near-ties that its |x|^2 - 2 x.y + |y|^2 rounds
differently; 18 queries tie at f64 and 20 at f32; the f32 and f64 neighbour
sets differ on 2 queries, 1 of them untied, from the f32 rounding of the
standardized data. 5-fold accuracy is 0.9133 on Iris and 0.8933 on Wine at
both widths.

Pruning: the 300 queries compute 31,669 distances at f64 and 31,693 at f32,
of the 450,900 brute force computes (7.0%).

## Linear and logistic regression

| fixture | what it holds |
|---|---|
| learn-linear | `fit_least_squares`, `fit_ridge`, `predict_linear`, `least_squares_scratch` and `ridge_scratch` against `LinearRegression` and `Ridge(alpha=10)` on airfoil (1503 x 5; raw at f64, standardized at f32), four predictions, the rank; Iris with a repeated column (rank 3, the least-norm split), ridge with a constant column (coefficient exactly 0), NaN data under ridge (all NaN) and a NaN target under least squares (intercept NaN) |
| learn-logistic | `fit_logistic`, `logistic_probabilities`, `predict_logistic`, `logistic_rows` and `logistic_scratch` against `LogisticRegression(C=1.0, tol=1e-12, solver='newton-cholesky')`: binary on Iris versicolor (0) against virginica (1), 100 x 4 raw; multinomial on Wine standardized (178 x 13, 3 classes): coefficients, intercepts, the first three samples' probabilities, every predicted class; NaN data leaves the fit unconverged with NaN coefficients |

### Errors measured (worst relative error against each fixture's bound)

| fixture | group | f64 worst | f64 bound | f32 worst | f32 bound |
|---|---|---|---|---|---|
| learn-linear | airfoil least squares and predictions | 2^-44 | 2^-40 | 2^-19 (standardized) | 2^-11 |
| learn-linear | airfoil ridge, alpha 10 | 2^-47 | 2^-40 | 2^-18 (standardized) | 2^-11 |
| learn-linear | Iris repeated column (rank 3) | 2^-48 | 2^-40 | 2^-17 | 2^-11 |
| learn-linear | Iris ridge with a constant column | 2^-46 | 2^-40 | 2^-15 | 2^-11 |
| learn-logistic | Iris binary coefficients | 2^-46 | 2^-42 | 2^-17 | 2^-11 |
| learn-logistic | Iris binary probabilities | 2^-48 | 2^-42 | 2^-19 | 2^-11 |
| learn-logistic | Wine multinomial coefficients | 2^-46 | 2^-42 | 2^-15 | 2^-11 |
| learn-logistic | Wine probabilities | 2^-47 | 2^-42 | 2^-19 | 2^-11 |

Every predicted class is equal at both widths (100 of Iris, 178 of Wine),
and the logistic figures are the same on x86-64 and arm64. The fit's
gradient tolerances are 1e-12 at f64 and 1e-7 at f32: 1e-5 and 1e-6 stop
one Newton step earlier and leave f32 Wine at 2^-10. The reference is
`newton-cholesky` because scikit-learn's own `lbfgs` differs from it by
3.4e-9 (Iris binary) and 8e-7 (Wine) at the same tolerance. At f32 the
rank threshold, epsilon times 1503, is 1.8e-4, so raw airfoil, whose
condition is 3.8e5, has rank 4; the f32 checks use the features
standardized.

## Scalings, splits and naive Bayes

| fixture | what it holds |
|---|---|
| learn-prepare | standard, min-max, max-abs and robust scalings on Wine (178 x 13) and standard and robust on airfoil (1503 x 5), at f64 and f32, against `StandardScaler`, `MinMaxScaler`, `MaxAbsScaler` and `RobustScaler`: centres and scales, three rows applied, every value undone; `KFold` (Iris 5, Wine 5, Zoo 7) and `StratifiedKFold` (Iris 5, Wine 5 and 3, Zoo 5 and 3) folds exactly; `train_test_split`'s test counts; a permutation drawn the same from one seed; `accuracy` and `confusion` of a made Iris prediction; `mean_squared_error` and `r_squared` of a made airfoil prediction; edges (constant and NaN features, constant targets, no samples) |
| learn-bayes | `GaussianNB` on Iris and Wine (`theta_`, `var_`, `class_prior_`, `epsilon_`, `predict_log_proba`, `predict`) and Wine's `cross_val_predict` under `StratifiedKFold(5)`; `CategoricalNB` on Zoo with alpha 1 (table, priors, `predict_log_proba`, `predict`) and 0.5 (table, priors, `predict`); at f64 and f32; a class with no samples |

| group | measured | bound | fraction |
|---|---|---|---|
| prepare: scalings at f64 (centres, scales relative; applied relative to max(1, abs v); undone relative to abs x + abs c) | under 2^-45 | 2^-41 | at most 1/16 |
| prepare: scalings at f32 | under 2^-18 | 2^-14 | at most 1/16 |
| prepare: accuracy, mean squared error, r squared at f64 | under 2^-50 | 2^-46 | at most 1/16 |
| prepare: the same at f32 | under 2^-20 | 2^-16 | at most 1/16 |
| prepare: folds, counts, confusion | exact | exact | |
| bayes: Gaussian at f64 (parameters relative, log-posteriors relative to max(1, abs v)) | under 2^-48 | 2^-40 | at most 1/256 |
| bayes: Gaussian at f32 | under 2^-17 | 2^-13 | at most 1/16 |
| bayes: categorical at f64 | under 2^-44 | 2^-40 | at most 1/16 |
| bayes: categorical at f32 | under 2^-17 | 2^-13 | at most 1/16 |
| bayes: every prediction, both widths | exact | exact | |

The f64 scaling figure is scikit-learn's: its airfoil means are 1.3e-14
from `math.fsum`'s, and numeric/learn's mean is compensated.

## Decision trees

| fixture | what it holds |
|---|---|
| learn-trees | `decision_tree_classifier` on Iris (Gini, full depth; entropy, depth 3) and Wine (Gini, full depth; entropy, 10 to split and 4 a leaf), `decision_tree_regressor` on airfoil (depth 5), at f64 and f32, against scikit-learn fitted with the `random_state` that `answers_trees.py` proves grows the same tree; and made cases: a tie of thresholds and of features, a tie only rounding separates, depth 0, constant features, a leaf limit above half the samples, equal targets, `decision_tree_nodes` |

When two splits of a node are equally good scikit-learn takes the one its
random feature order meets first, so the tree it grows depends on the
`random_state`. The routines take the first feature and then the first
threshold, and the program finds the first `random_state` from 0 whose
tree is that one, proving node by node in exact arithmetic (fractions;
mpmath at 50 digits for the entropy) that every split of it is the rule's.

| what | bound | largest | fraction |
|---|---|---|---|
| shape, features, children, sample counts, predicted classes, every tree, both widths | exact | equal | |
| thresholds | exact, the width's midpoint | equal | |
| class shares and impurities at f64 (against exact) | 2^-46 | 2^-49.5 (1.4e-15) | 0.09 |
| class shares and impurities at f32 (against exact) | 2^-19 | 2^-21.1 (4.4e-7) | 0.23 |
| regression means, impurities and scikit-learn's predictions at f64 | 2^-46 | 2^-49.6 (1.2e-15) | 0.08 |
| the same at f32 | 2^-15 | 2^-17.75 (4.6e-6) | 0.15 |

Scikit-learn's own values against exact: 1.2e-15 (Iris Gini), 5.7e-16
(Iris entropy), 8.5e-16 (Wine Gini), 3.2e-16 (Wine entropy), 1.3e-11
(airfoil, its one-pass impurity).

| tree | `random_state` | nodes / leaves / depth | nodes with an exact tie of distinct partitions | least relative gap |
|---|---|---|---|---|
| Iris Gini, full | 15 | 17 / 9 / 5 | 1 | 2.1e-3 |
| Iris entropy, depth 3 | 4 | 9 / 5 / 3 | 0 | 4.4e-2 |
| Wine Gini, full | 360 | 23 / 12 / 5 | 4 | 4.2e-3 |
| Wine entropy, split 10 leaf 4 | 6 | 13 / 7 / 3 | 1 | 6.6e-3 |
| airfoil squared error, depth 5 | 1 | 63 / 32 / 5 | 2 | 1.7e-7 |

## Run times

Measured on x86-64 with a debug build of `refine`; the compile time is
that of `refine run`, which compiles and runs, the run alone is the
executable at `--optimize none` (with `--specialize off` for
learn-neighbours), natively and for linux-arm64 under qemu-aarch64.

| fixture | `refine run` | run, native | run, qemu-aarch64 |
|---|---|---|---|
| learn-kmeans | 4.8 s | 0.03 s | 0.23 s |
| learn-components | 8.4 s (`numeric/dense`'s SVD) | 0.01 s | 0.25 s |
| learn-neighbours | 5.3 s | 0.58 s | |
| learn-linear | 6.4 s compile | 0.03 s | 0.31 s |
| learn-logistic | 5.0 s compile | 0.23 s | 1.20 s |
| learn-prepare | 6.5 s | 0.04 s | 0.42 s |
| learn-bayes | 6.2 s | 0.12 s | 0.46 s |
| learn-trees | 5.2 s | 0.20 s | 1.07 s |

## Firmware

The firmware lanes run every `learn-*` fixture at every profile where its
image fits. On the Cortex-M7 lane, whose map has 4 MiB, and on both Xtensa
lanes, all eight execute at every profile, the datasets and both widths
included. On Cortex-M0, the Cortex-M33 and both RV32 lanes, with 32 KiB of
flash and 12 KiB of RAM, each is an image limit, its sizes in its row of
`compiler/tests/cortex-m/corpus.json`:

| fixture | flash at size/auto | RAM |
|---|---:|---:|
| learn-kmeans | 79,688 | 33,056 |
| learn-logistic | 123,712 | 53,892 |
| learn-bayes | 124,888 | 71,332 |
| learn-prepare | 160,308 | 129,504 |
| learn-neighbours | 163,048 | 187,684 |
| learn-trees | 176,880 | 183,592 |
| learn-components | 211,224 | 70,928 |
| learn-linear | 213,000 | 252,432 |

`library-shared-learn`, the module's small consumer at f32, executes at
every profile on Cortex-M0 (31,960 bytes of flash at none/off, 19,160 at
size/auto), the Cortex-M33, the Cortex-M7 and both Xtensa lanes, and on
the RV32 lanes at every profile but none/off, where its image is 48,612
and 50,588 bytes.
