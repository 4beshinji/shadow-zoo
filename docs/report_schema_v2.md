# Canonical report v2

`shadow_zoo.report_schema` is the Zoo-original Z10-W01 representation contract.
It validates data without opening input/truth files, executing a method, publishing
artifacts, verifying filesystem hashes or inferring scientific claims. The shared
read-once reader owns byte verification; workflow export adapters own extraction.

`CanonicalReport(dict)` stores immutable canonical JSON bytes and `as_dict()`
returns a detached copy. `validate_report`, `parse_report`, `report_bytes` expose
validation, strict bytes parsing and deterministic serialization. Errors expose
only `reason` and field location. Unknown schema versions, keys, definitions,
dangling references, duplicate JSON keys and nonfinite JSON numbers fail.

The exact root fields are schema_version, provenance_mode, run_ref, plan_ref,
artifacts, definitions, observations, contrasts and claims. The JSON schema resource
`schemas/report_v2.json` supplies structural rules. Python also validates registry
bindings, conditional state/value rules, typed sufficient statistics, pairs and
references. Structural validation alone does not establish semantic validity.

Definitions delegate to `metric_definitions.MetricDefinition`; status delegates to
`metric_status_v2`; typed support delegates to `metric_support`; tagged results
retain `aia_evaluation.MetricResultV2`. These providers own their respective
vocabularies and calculations. The report validator never averages MetricResult
components or replaces undefined, unknown, infinite or failed results with zero.
The defined positive-infinity result is JSON null with a tag, distinct from a
numeric failure. Status and evidence remain separate axes.

Every observation carries a definition reference; run, plan, episode, release,
query, target, role, method, arm and pair identity; result; typed support; sufficient statistics;
interval with assumptions; seed roles; visibility; lineage and parent references.
Unknown historical episode/release/query/pair/method/arm identities remain null with exact
unavailable-reason entries. They cannot support a paired contrast. A native
observation requires input/source/lock/prediction seal provenance. Optional
model/transform/calibration seal/truth opening references require `not_applicable` if absent.
Legacy read-only exports may record actual provenance gaps with explicit reasons.
No missing hash, population evidence, source statistic or raw output is invented.

Sufficient-statistic tags are record_rate, group_rate, weighted_absolute,
weighted_square, mean_roots, auc_pairs and unavailable. Group-rate numerator is a
sum of group rates; group denominator is the number of groups. `correct_records`
is record metadata and is never divided by group count. Weighted absolute sums
and squared sums have explicit weight sums. RMSE applies the square root after
the weighted squared mean; mean RMSE has a separate registered definition and
averages release roots for record metrics or group roots for group metrics. AUROC uses positive/negative class counts and strict wins plus
half ties; it has no threshold-specific TP denominator. Supplied sufficient
statistics validate a finite result; they never overwrite source values.

Support units are denominator units. The selection-world-query-pair definition
binds class_pair support, and record mean-RMSE binds release support; group mean-RMSE binds group support. Record
and group definitions bind their corresponding denominators. Unique queries,
extended score counts, releases, declared populations and nullable independence
evidence remain distinct. Population intervals require a separate evidence ref;
this is a provenance requirement, not validation of the evidence's scientific truth.
Seed repetition alone supplies no population interval.

Contrasts join complete definition identity and explicit pair identity before
computing right minus left or a declared direction times that delta. The matched release remains the same, while method/arm may differ. Duplicate full observation identities are rejected. Different
units, targets, weighting, games, missing identities or result states cannot be
silently merged. Empirical observations and formal guarantees are separate claim
kinds. Formal guarantees require explicit guarantee-evidence references. Hashes,
metrics and successfully parsed metadata do not establish DP, paper fidelity,
official scores or generalization.

This opt-in v2 contract leaves v1 values, APIs, source guards, checkpoints and
seals unchanged. Exports use a new destination; source-bound old runs use their
original snapshot. The schema JSON must be shipped as package data during the
separate reviewed distribution integration. Source presence alone is not wheel
verification, method connection approval or publication authorization.

The applicability object binds a protocol artifact to prediction kind and explicit
model, transform, calibration and truth modes. Native fit/fitted/sealed-threshold/
opened modes require their exact lineage refs; stateless/none/not-used/not-required
modes require absent refs with not_applicable. The protocol remains a declaration
until the reader and scientific review validate it. The schema makes no assertion
about first human viewing or execution order from a hash alone. The release in
identity is the common paired-draw identifier; arm-specific release content hashes
may differ in the artifact table.

Equal-weight ratio/weighted-loss sufficient-statistic denominators bind the typed
support count. AUROC instead binds class-pair count to positive times negative and
record exposure support to positive plus negative. A result support count is never
used as a TP denominator. Unavailable legacy sufficient statistics remain explicit,
while finite metric domain restrictions still apply. Custom weighted reducers need
an explicit registered definition and policy; no unregistered estimator is inferred.

L06 fine result states map explicitly to Z08 computation states: no_support and
unknown_class are undefined_statistic; required_component_no_support is likewise
undefined; ordinary not_evaluated keeps a declared nonexecuted/incompatible/missing
dependency state. implementation_error and numeric_overflow
map respectively to implementation_failure and numeric_failure.
The original fine tag/reason/counts remain present. Coarse value/support checks still
delegate to the canonical status provider.


The physical target/value units are separate from aggregation and denominator
units. `units` supplies target/value identifiers plus a producer-protocol context
reference. Rate/AUC value units are ratio; natural-log losses use nat; MAE/RMSE
value units equal the target unit. Years and months are never silently merged or
converted. Unknown legacy physical units remain null with an unavailable reason
and cannot support a contrast. Existing MetricDefinition shapes remain unchanged.

`result_support` declares record, denominator or unknown basis plus context and
an unavailable reason. Record binds the result support to the entire declared
record roster, including zero-weight components. Denominator binds it to the typed
statistic denominator. Unknown is available only for a legacy export with an
actual reason. Basis selection comes from the producer/metric protocol, never
from a function name. A group result may retain ten record components while the
statistic denominator is two groups; an absent-class AUC may retain three record
exposures while pair count/result support are zero. These distinctions preserve
the canonical L06 counts without recalculating or truncating their roster.

Known legacy applicability declarations must be consistent with observed refs.
A stateless model declaration cannot accompany a model artifact, for example.
An applicable historical model may still have a missing hash with a reason;
unknown historical modes are retained without fabricating applicability.

A known historical producer-protocol reference is retained even when a physical
unit or result-count basis is genuinely unknown. The unavailable reason describes
that actual gap; retaining an existing context ref never forces invented metadata
or deletion of known provenance. Native contexts, units and count basis remain
required. Fully known unit metadata cannot carry a contradictory gap reason.

The ordinary membership definitions use `mia.membership.{record|group}` and the
suffixes auroc, tpr and fpr. AUROC has role all; TPR has member/rare_member and FPR
has nonmember/rare_nonmember. The source is `tabular.membership_metrics`; positive
decisions use strict greater than the sealed threshold. Group membership uses
`groups.membership_inputs`: one mean/max score per declared group, uniform group
membership labels and the configured any/all rare rule. The supplied game retains
those actual policies and identity scope. This defines no physical-person claim.
These observations cannot substitute for selector.selection_world_auroc.

`threshold_rate` statistics carry integer positives/denominator in the actual
record/group role unit. AUROC statistics explicitly carry class_unit record/group.
`auc_pairs` includes observed strict wins and ties. A legacy `auc_support` carries
only known positive/negative class counts, half-tie convention and the reason why
win/tie counts are unavailable. It retains the original AUC value and does not
manufacture pair outcomes or reopen truth. The class-pair denominator is the
product of the class counts. Raw record exposure is their sum for record scores;
for group scores raw records remain separate and may be unknown. The class_queries
result-count basis binds the sum of the two actual class-query counts in their
declared unit; it never treats groups as records.

The mean_fold_{auroc|tpr|fpr} membership definitions retain runner's equal-fold
summary. They use fold support, separate from release count. Generalization's
record mean_population_{auroc|tpr|fpr} first averages observed releases within each
declared population, then equally averages those population means. Its support is
population and its weighting is equal_release_within_population_then_equal_population.
Declared populations still require separate independence evidence. Attribute
mean_fold_{mae|rmse|error} definitions retain the actual selected primary loss and
member/nonmember role. In particular mean fold RMSE is an average of fold roots.
The mean_values sufficient-statistic tag validates an explicit aggregate sum and
weight sum. It never converts these means to pooled rates or reconstructs missing
TP/FP from an averaged rate.

A legacy scalar that lacks original fine result counts can be represented as one
new converter component: result_support basis legacy_scalar, context_ref of kind
converter, source_ref of kind legacy_source, exact source_pointer and the fixed
reason original_fine_result_counts_unavailable. Its finite component support and
finite_count are one; they count the converted scalar, never original queries,
groups, trials, independent populations or measured fine outcomes. Original typed
supports remain separate. A known empty source has no_support with zero component
counts. One unavailable scalar has not_evaluated with support one and no finite
component. The converter cannot infer infinity or unknown_class from a legacy null.
Native mode forbids this basis. Genuine original MetricResultV2 fields remain
verbatim under their actual declared basis. Unknown old identities remain null;
only such legacy scalar identities also include exact source artifact/pointer to
distinguish actual old cells. Repeated identical pointers remain duplicates.

The original source uses sklearn's unweighted binary ROC AUC. The inspected pinned
implementation groups score ties and integrates the ROC trapezoids, corresponding
to half-credit ties. Its one-class path warns and produces NaN; old strict JSON
seals cannot publish that number. The new canonical undefined/no-support state is
a representation contract, not a claim that old runs stored a valid one-class AUC.
No scorer, threshold fit, model, interval calculation or legacy run is executed by
these schema additions. Existing definitions and public functions retain their
AST and meaning. All new setting identities and original-source hashes are bound
to the v7 source mapping and renewed independent static review before runtime.

The selected published L06 provider is `aia_evaluation.MetricResultV2.from_dict`
followed by `as_dict()`, preserving its exact seven fields and closed reasons.
Its `no_effective_support` and `no_positive_weight` states remain no_support /
undefined_statistic with the actual component counts. Private alternative reason
`invalid_prediction` is rejected by this public provider, without coercion.
The report calls no evaluator, aggregate, display, search or prediction routine.
Approved raw status validation lives in `metric_status_v2`; coexisting v1 has no
implicit wire conversion and its source is retained.

A converted legacy scalar may use `no_support/empty_support` only when the
original typed denominator is explicitly known to be zero. Nonzero or unknown
original denominators do not establish an empty source from a null value; such
an unavailable scalar uses the one-unavailable-component not_evaluated form.
This converter rule does not alter genuine original L06 no_positive_weight or
no_effective_support counts under their declared component basis.

Explanatory unavailable-reason text does not participate in semantic observation
identity. A source scalar at the same source/pointer cannot become a second
observation by changing that text. Native ordinary MIA TPR/FPR, including their
fold/population summaries, require calibration_mode=sealed_threshold and the
calibration_seal lineage reference. A fixed threshold also needs its declared
sealed threshold protocol; aggregate seals can reference a per-fold/release
threshold manifest. This does not assert a fitted calibration procedure. Native
AUROC is threshold independent and acquires no seal or TP denominator requirement.

`interval.scope=conditional_declared_populations` retains an existing declared-
population bootstrap interval conditional on its fixed calibration and observed
releases. Method, assumptions and conditioning refs remain explicit; independence
evidence may remain null. It does not assert sampled-population independence or
a population guarantee. Verified `population` scope still requires its separate
independence evidence. No interval calculation is introduced.
