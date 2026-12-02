# Utility array learners and shared metric core

This implements the Zoo-original S01-W01 numerical specification (manifest
`s01_utility_study.json`, SHA-256
`caec14dbeeb84b79c9760432276e5cc3093f92899810501d0afce0cf42af11b7`).
It is an estimator adaptation using scikit-learn 1.9.0, NumPy 2.4.6 and SciPy
1.17.1. The extra class, permission and undefined-result policies are Zoo
policies. They are not an unchanged reproduction of sklearn classification
metrics. The original S01-W02 seven steps, eight acceptance items and two
validation items remain the acceptance basis.

`methods/utility/learners.py` owns `fit_linear` and `predict_linear`.
`methods/common/prediction_metrics.py` is the single calculation/descriptor
reader. `methods/utility/metrics.py` is a thin re-export. Existing AIA raw
categorical log loss delegates only its finite natural-log calculation to that
core; its explicit zero-probability infinity, unknown-class state and public
`MetricResultV2` fields remain unchanged. Both games can read the common
prediction descriptor with distinct game/task IDs. Utility arm roles are listed
below; the AIA reader separately recognizes reference_B/B and reference_C/C,
matching the existing visible-reference methods. This does not grant utility
S_train permissions to an AIA task. Existing AIA batch output
is a separate versioned descriptor; this work does not silently reinterpret
its ontology/class-order fields as utility U or connect a new AIA controller.

## Fit, predict and provenance

`fit_linear(blocks, *, task_id, target, feature_names, arm, unit, task_type,
class_axis=None, universe_source=None, positive_class=None, alpha=1.0, C=1.0)`
accepts numeric dense arrays and explicitly supplied labels. Each block has
exactly `role`, `source_sha256`, `X`, `y`. The supplied role set must be B for
arm B, S_train for S, both B and S_train for B+S, or real_train for real-train.
S-only fitting has no B input. Evaluation truth, query arrays and validation
roles cannot be supplied as training blocks. This checks declarations and
actual array hashes, not external custody or a caller's identity.

Training mean and population standard deviation (ddof=0) are saved with their
input hashes. Constant-feature scale is 1 with a flag. Prediction applies this
state with the exact feature order and performs no fit. Inputs need an explicit
prior numeric encoding; this module does not infer schema fields, one-hot
columns or a target. Direct target/feature overlap and nonfinite arrays fail.
Empty training fails. Empty query arrays of shape (0,D) return an empty output.
A zero-feature trained linear model is unsupported except the mandated
single-class one-hot case. The S01 distribution task with X=[] calls a fixed
statistic and needs no trained linear model.

Regression is fresh `Ridge(alpha=alpha, solver="svd", fit_intercept=True,
copy_X=True, tol=1e-4)` on standardized permitted training inputs. Its objective
is the sum of squared residuals plus alpha times squared coefficient norm;
alpha is not divided by row count. alpha must be finite and nonnegative.

Classification is fresh `LogisticRegression(C=C, l1_ratio=0.0, solver="lbfgs",
max_iter=1000, tol=1e-4, fit_intercept=True, warm_start=False,
class_weight=None, random_state=None)`. `penalty` and `n_jobs` are omitted for
the installed 1.9.0 API. The unweighted objective is average cross entropy plus
squared weight norm/(2*C*N), with an unpenalized intercept. C must be finite and
positive. C and Ridge alpha are separate parameterizations; no conversion is
inferred. The other branch's requested regularization is recorded and unused.
An optimizer convergence warning fails without publishing a model. No different
trained algorithm is substituted after failure. Backend exceptions propagate.

The model is a live estimator with detached saved JSON preprocessing, fitted
state, implementation hashes and actual backend versions. Predict checks the
fitted-state fingerprint before and after use. There is no portable model
codec, artifact authentication or cross-process persistence guarantee here.
Deliberate self-consistent replacement of an estimator and metadata is outside
this accidental-mutation check. Existing release_study._downstream, its API and
frozen run receipts are unchanged.

## Ordered class universe and prediction reader

U is an explicitly ordered typed universe fixed before evaluation truth.
Typed class IDs distinguish integer 1 from float 1.0 and reject booleans.
A public universe binds a public-schema source role/hash. A fit-derived
universe binds every ordered fit input role/hash in `input_refs`, whose
canonical manifest hash is `source_sha256`; this is a reference-manifest hash,
not a falsely claimed raw table hash. It must equal observed fit classes.
Actual numeric-array and label hashes are separately saved in `fit_sources`.
`observed_fit_classes` follows U order in the model and prediction descriptor.

Backend labels are integer positions in U. `predict_proba` columns in actual
backend `classes_` order are explicitly placed into U; missing public-U
classes have zero columns. A single observed fit class uses a one-hot vector
at that class with `single_class_fallback=true`. This is required Zoo behavior,
whereas sklearn's classifier refuses a single class.

`predict_linear(model, X, *, feature_names, query_ids, output_kind=None)` returns
`UtilityPrediction.as_dict()` with version, descriptor, raw payload and
provenance. Classification output kinds are `hard_label` and
`class_probability`; regression is `point`. Hard labels from soft outputs use
argmax with the first declared U entry winning a tie. This differs from an
AIA method's type/repr label tie policy and does not reuse that policy.

The shared descriptor records game/task, target, ordered feature names, arm,
fit roles, query IDs/order hash, target unit, output kind, U, positive class,
observed fit classes, universe source, decision rule, tolerance, clipping policy
and model hash. Readers require an independently held exact expected descriptor.
The received descriptor used as its own expectation is not authentication.
An axis swap against a held expected axis is rejected. Numerical columns with
unchanged declared metadata form a different valid prediction; a reader cannot
discover an unreported semantic lie from the values alone.

## Numerical policies and undefined support

Probability input becomes float64; booleans, strings, nonfinite values, entries
outside [0,1], shape mismatch or row sums outside absolute 1e-12 (rtol=0) are
invalid_prediction before any loss calculation. The common original
`attribute_prediction._probabilities` validator is reused. Accepted raw values
are preserved without normalization, including rows inside the tolerance.

Hard-only output cannot manufacture probabilities: accuracy/error may score,
while probability metrics are null/probability_required/scored_support=0.
K=1 permits hard metrics but probability losses are null with
`degenerate_class_universe`. Binary Brier requires K=2 and an explicit positive
class; otherwise only that metric is null with a specific reason.

Each classification row retains total_support, in_universe_support,
unknown_truth_support, fit_unseen_in_universe_support and scored_support.
Any truth outside U makes the whole batch null with
truth_outside_declared_universe for every classification metric; known rows
are never silently selected. In-U classes absent during fit are still scored.
Empty evaluation data is null/empty_support with all counts zero. Validation
still runs before scoring; for combined failures the result precedence is
empty batch, unknown truth, invalid prediction, then per-metric applicability.
All support counts remain visible. An invalid held expectation or truth shape
is a contract error, since there is no trustworthy row roster to score.

| Metric ID suffix under `utility.protocol.` | Value | Unit | Direction |
|---|---|---|---|
| point.mae.v1 | mean absolute error | target unit | minimize |
| point.rmse.v1 | square root of mean squared error | target unit | minimize |
| class.error.v1 | 1 - accuracy | dimensionless | minimize |
| class.accuracy.v1 | exact typed correct/N | dimensionless | maximize |
| class.binary_brier.v1 | mean positive-class squared residual | dimensionless | minimize |
| class.multiclass_brier.v1 | mean sum of class squared residuals; no half scaling | dimensionless | minimize |
| class.clipped_logloss_eps_1e-15.v1 | mean -ln(clip(p_true,1e-15,1-1e-15)) | nat | minimize |
| distribution.frequency_l1.v1 | sum of absolute frequencies over fixed typed U; not total variation | dimensionless | minimize |
| distribution.quantile_abs_gap.v1 | absolute left generalized inverse quantile difference, 0<q<=1 | column unit | minimize |
| dependence.covariance_abs_gap.v1 | absolute covariance difference, ddof=0 | x unit times y unit | minimize |
| dependence.interaction_abs_gap.v1 | absolute mean h difference; this setting h=x*y | declared h unit | minimize |

`METRIC_DEFINITIONS` is the authoritative ID/direction/unit-rule mapping.
Scalar rows retain metric_id, unit, loss_direction, descriptor hash and support.
For a comparison metadata adapter, semantic_id=metric_id and
direction=loss_direction; comparison role must be independently declared.
An average of saved RMSE or quantile scalars is a mean_saved_metric estimand,
not a pooled RMSE or quantile recomputation. No metric values are combined into
an automatic utility score. Statistics retain sample and truth supports and
undefined reasons without dropping missing/unknown rows. Quantile ranks use
the exact rational representation of the supplied finite binary64 q and
integer ceiling of N*q. A rounded floating product must not move a rank
across an empirical CDF jump; no epsilon or q-domain narrowing is applied. Clinical endpoints,
weights, horizon, roles and benefit metrics remain pending_domain_spec under
S01-W03. New catalog entries retain their own review and execution conditions.

## Source comparison and validation boundary

The primary backend revision is sklearn 1.9.0 commit
`77def0ed6e3beab57244885d2a584470e96c103d`:
[_classification.py](https://github.com/scikit-learn/scikit-learn/blob/77def0ed6e3beab57244885d2a584470e96c103d/sklearn/metrics/_classification.py),
[_ridge.py](https://github.com/scikit-learn/scikit-learn/blob/77def0ed6e3beab57244885d2a584470e96c103d/sklearn/linear_model/_ridge.py),
[_logistic.py](https://github.com/scikit-learn/scikit-learn/blob/77def0ed6e3beab57244885d2a584470e96c103d/sklearn/linear_model/_logistic.py).
The selected official 1.9.0 classification/label source cache matches installed
bytes. Ridge/logistic are reviewed from exact installed source; their upstream
URLs are explicit, and no unperformed full-file byte comparison is claimed.
Moving /1.9 documentation currently describes 1.9.1 and is not the installed
source pin. This is no claim of reproducing a separate scientific paper.

Sklearn can infer/sort labels from truth and has different probability-shape,
row-sum warning/tolerance, class-degeneracy and clipping conventions. Zoo fixes
U from permitted non-truth inputs, preserves its typed order, rejects invalid
rows, uses a fixed loss-only epsilon and exposes whole-batch unknown support.
Primary source comparison, exact symbols, setting table and backend closure
pins are recorded in the private source review before first execution.

The focused fixtures cover original hand calculations and every classification
boundary; tiny Ridge and logistic references use a closed-form penalty solution
and a separately solved one-dimensional stationarity equation. A legacy AIA
raw-loss fixture preserves finite, infinity and unknown states. These fixtures
are implementation evidence, not measured utility on real data or clinical,
privacy, scientific adoption, deployment, copy/wheel or public distribution
approval. Those later phase conditions remain separately recorded.
