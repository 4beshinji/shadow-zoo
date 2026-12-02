# Explicit metric status v2

The installed V2 module is `shadow_zoo.metric_status_v2`. Import it explicitly:

```python
from shadow_zoo import metric_status_v2 as metric_status
```

Every `metric_status` reference below uses this explicit V2 alias. The existing
`shadow_zoo.metric_status` module retains its V1 VERSION, error class and wire
format. No facade alias or implicit conversion between the two formats is
introduced by this V2 API.

Source origin: the Zoo-original Z08-W01 selected implementation, SHA-256
`2e0c4da2aba04f5f9178580b9f61f31a93cddfb81f4ddf6499b9821ff9163633`,
is relocated byte-identically to `metric_status_v2.py`. This document succeeds
the preserved raw specification (`bbbd8c2a9e7b4fbda3bf4768aba22985e5f9d07d9ad3a9d43201cc1503ecd2b6`)
by clarifying the import namespace. All original metadata rules below remain
unchanged.

This Zoo-original metadata specification implements Z08-W01. It is opt-in:
legacy CLI output, exit codes, ordinary metric returns, strict JSON, source
guards, and all frozen artifacts remain unchanged. The module does not execute
metrics, methods, workflows, fitting, prediction, calibration, or selection.

`metric_status.VERSION` is `shadow-zoo-metric-status-v2`.
`COMPUTATION_STATES` and `EVIDENCE_STATES` are the sole vocabularies. The former
has computed, not_run, not_applicable, input_incompatible,
dependency_unavailable, implementation_failure, undefined_statistic, and
numeric_failure. The latter has sufficient, insufficient_support,
insufficient_precision, and not_assessed. Every axis pair is representable;
an evidence declaration does not follow from a calculation completing.

`validate_status(dict)` requires exactly computation, evidence, reason,
error_ref, and next_execution_condition and returns a detached dict. Reasons
are explicit snake-case codes. Every noncomputed state requires a reason.
not_run and the four failure states require an explicit next execution
condition. That condition is owner-authored public text, never copied from an
exception. error_ref is null or an opaque ID for a failure, with no path or raw
exception fields. Reference validation/trust and public artifact admission are
the consumer's responsibility. This validator does not authenticate an ID or
decide that an owner's reason or condition is suitable for publication.

`validate_metric_observation(value, support, status, result_tag=...)` validates
supplied metadata without recalculating a metric. support is a nonnegative
native integer denominator count or null when unknown. Typed units, actual
class support, and independence evidence remain the Z02 support provider's
responsibility. Observed support zero requires undefined_statistic; no state
is silently converted. A positive denominator does not guarantee a statistic
is defined, for example AUROC with a missing class. computed with tag finite
requires a finite native number, including zero. A defined positive-infinity
result has computed, value null, and tag positive_infinity. Noncomputed states
require value null and tag none. This does not implement L06's result type or
infer infinity from overflow. L06/report adapters preserve their original
tags and explicitly pass the corresponding coarse tag here.

`failure_projection(error, error_ref=..., next_execution_condition=...)`
maps InputContractError to input_incompatible, ImportError and
MethodDependencyError to dependency_unavailable, and other exceptions to
implementation_failure. A numerical caller may explicitly select
numeric_failure for another exception. Known input/dependency errors cannot
be overridden to another class. Public status uses only fixed reason codes,
owner-supplied evidence/condition, and the opaque error ID. Message, exception
type and traceback are private. The helper does not catch or suppress an
exception, emit stderr, write artifacts, produce success seals, or resume a
workflow. Existing main() still exits 2/3 for expected errors and rethrows
unexpected exceptions. Calling this metadata helper is not CLI migration.

`summarize_coverage(attempts)` requires an explicit list, each item having
exactly attempt_id, setting_id, and status. Attempt IDs are unique. A retry has
a new attempt ID while retaining its setting ID. The public projection counts
requested attempts, unique requested settings, computed, failed, not_run,
every computation/evidence state, and each reason. Failed means the four
input/dependency/implementation/numeric failure states; undefined and
not_applicable remain separately counted. Counts do not partition into just
computed/failed/not_run: the complete computation_counts map is the partition.
There is no mean, zero imputation, omitted-setting inference, or catalog
mutation. The private projection retains every supplied setting/status and
next condition. It does not invent settings that the owner omitted from the
explicit request ledger.

All return values are detached from input mutable containers. Serialization
uses existing artifacts.json_bytes with allow_nan=False. Existing read_json
rejects NaN/Infinity literals. The new observation validator also rejects any
nonfinite supplied numeric value. The existing read-once artifact APIs remain
unchanged; this work does not add file readers or writers.

The implementation has no method or numerical estimator origin. Its source is
the Z08 original work, the corrected planning QA, and the reports integration
contract, bound in the work metadata to source/lock/fixture hashes. Validation
is finite metadata and CLI error control-flow evidence; it establishes no
coverage rate, scientific sufficiency, privacy guarantee, sampling provenance,
performance, or method fidelity.
