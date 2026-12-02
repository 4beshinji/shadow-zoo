# Methods, parameters and random seeds

`shadow-zoo methods` lists stable operation definitions. Parameter values, output
labels, seed replicates and experiment cells are not new method definitions.

Use `configured_processing`, `configured_mia` and `configured_aia` adapters with
explicit setting requests:

```json
{
  "id": "local_attack",
  "method": "tabular.mia.local_influence",
  "parameters": {
    "columns": ["amount", "age", "region"],
    "neighbors": 3,
    "bandwidth": "normal_reference"
  }
}
```

The normal runner receives `partition_seed` and `processing_seed` separately.
Generation uses `processing_seed + episode index`; each setting has its own RNG
initialized with that episode seed. Adding, reordering or renaming another output
does not consume its stream. Deterministic operations report no effective random
seed. Seed fields inside parameters, including nested clinical recipes, are errors.
For an existing fit/sample lifecycle, pass its fit and sample seeds independently;
the one-call generation adapter does not pretend to separate those stages.

All parameter names and values must be explicit. The canonical operations include
feature selection, Gaussian bandwidth, local influence k, covariance KDE bandwidth
rule/floor/fallback, donor source and AIA k. A numerical bandwidth is positive;
local influence also accepts `normal_reference`, computed from the permitted
background size and encoded dimension. Covariance bandwidth accepts `scott`,
`silverman` or a positive scalar. The covariance precondition is n > selected d.
Its only numerical fallback is the explicitly recorded singular-covariance
isotropic KDE. Output scores remain native absolute values.

Generation controls expose their column lists, rounding/multipliers and numeric
copula jitter. They have no formal privacy guarantee. Clinical recipe and parent
definitions require a complete clinical role mapping; they are not arbitrary-CSV
methods. Recipe feature names refer to clinical roles. Parent transforms additionally
require an explicit parent, boolean owner rare mask and reviewed owner schema.

Every concrete parameter/schema/task/profile contract requires a `static_audit`
document using the existing `MethodAudits` schema. Its setting key is returned by
`configured.review_key(configured.setting_contract(...))`. The review must compare
the actual original specification/implementation and pin its runtime sources;
computing a hash alone does not perform that review. Output labels and execution
seed values are separate from this parameter contract. New parameters need a new
review binding even when the method ID is already reviewed. Code drift is rejected.
Generator reviews use complete member/background tables independently of the
attack's hidden-target task; AIA attack reviews include that task.

`examples/configured_mia_matrix.json` contains a source-bound review of its finite
example settings. It demonstrates two neighborhood sizes and two generation seeds
with one fixed data-partition seed. It is an interface example, not a privacy
performance benchmark with useful low-FPR precision.

```sh
shadow-zoo matrix --config examples/configured_mia_matrix.json \
  --output /tmp/zoo-configured-example
```

This command illustrates explicit setting/audit binding, cell preparation and saved
predictions. With valid inputs, dependencies and reviews bound to the actual source,
the intended result is verified plans/receipts, prediction seals and a report. Y08-W01
has not run this example and supplies no observed score. The declared example has
one calibration fold of 16 nonmembers per cell. Two neighborhood values and two
processing seeds give four cells; rescoring the shared partition does not create
64 independent calibration records or four independent populations. Read the
[purpose/support guide and five interpretation questions](example_interpretation.md)
next to this command. Keep the JSON bytes and frozen reviews; source drift requires
an actual source-bound review and a new run, not an automatic hash refresh.

The matrix has no default grid or generated seed list. `base` omits seeds;
`partition_seeds`, `processing_seeds` and explicit `parameters` path/value axes
define its cells. All cells are prepared and reviewed before generation. Predictions
for all cells are sealed before any confirmation scores are opened. Configuration,
source, driver and setting changes invalidate resumption. Repeated method arms and
seeds may share source records and do not multiply the independent data denominator.
`processing_seed` also controls the existing runner's query permutation; membership
role assignments remain controlled by `partition_seed`.

Historical tabular/clinical bank adapters remain compatibility interfaces. Their
rosters and registered recipe seeds reproduce old runs; canonical definitions do
not consult those rosters. The new generic generation stream intentionally differs
from the old shared bank-order stream. Existing clinical calculations receive the
same native parameters and seed. Complex trained/answer-composition attack profiles
retain their original contracts until a specific native parameter interface has
been reviewed; method names are not parsed to guess hyperparameters.

The [claim-scope record](method_claim_scope.md) distinguishes paper pipeline
reproduction, estimator adaptation and a project-original specification for each
declared setting. Native scores, query-relative ranks and fallback variants keep
separate claims. Existing v1 verdicts are not automatically classified as v2 claims.

## Setting, review and run identity

[The audit contract](method_audit.md) separates setting policy, a source-bound
comparison and actual run data/state/seeds. It records current v1 fields and the
future v2 contract, including schema/task, clinical configuration and backend
service requirements. Output labels and execution seed values stay outside the
v2 setting identity. New bytes require a renewed review; permitted fitted state
values require run provenance checks. This design does not implement v2 or migrate
v1 approvals. Historical contracts and frozen runs retain their original hashes.


## Matrix path validation revision: AD01-W01

The matrix driver source revision that introduces `checked_parameter_paths_v2`
records that name as `validation_contract` in each new `matrix.lock.json`. The
lock also binds the exact driver bytes. This validation revision retains the
`shadow-zoo-matrix-v1` input fields, parameter/partition/processing enumeration
order, canonical cell configuration hashes and `runner_seed_plus_episode_index`
seed policy for valid existing inputs. It is part of the next package release;
this change does not itself publish or increment the distribution version.

Every path component must match its actual container: an existing string key
in a dictionary, or a strict integer index from zero through list length minus
one. This applies to the methods list and to lists nested in parameters. Scalar
traversal, missing keys, boolean indices, negative indices and dictionary/list
key-type aliases fail with a path-bearing `ValueError`. A prior input that used
`columns[0]` and `columns[-1]` as separate axes must be rewritten by its author to
express the intended settings without overlapping paths. Empty parameter axes
still yield the explicit seed product.

Seed axes reject invalid element types and uint32 bounds before duplicate
checking, so a dictionary or list seed reports the documented `ValueError`.
The final episode seed must also fit uint32 in every cell. Duplicate paths,
prefix overlaps and canonical candidate duplicates remain errors. After building
the complete ordered product, the driver rejects duplicate final configuration
hashes before returning cells or publishing the matrix lock. Its diagnostic
contains the hash, both explicit parameter combinations and their partition and
processing seeds; it does not include base tables or other base configuration.

Use a new output root with this source revision and renewed source-bound reviews
for every concrete setting. Existing frozen roots retain their original driver,
source/environment bindings and receipts; reproduce them with that recorded
revision. The new lock field is not appended to an old immutable lock, and source
or audit mismatches are not bypassed. Path checks do not approve a method review.
The all-cell prepare barrier and all-cell prediction seal barrier remain in force.
The regression fixtures establish validation and execution ordering only; they
provide no research performance or official-score evidence.


## Reserved seed keys and native dispatch checks: AD03-W01

`configured.validate_setting` recursively inspects the method request's
`parameters` dictionaries and lists. It rejects dictionary keys `seed`, `seeds`
and `random_state`, and rejects non-string dictionary keys, before exact parameter
field checks or clinical parameter dispatch. Those words as scalar values are
permitted by this guard; the chosen method still validates their meaning. For
example, a schema may legitimately name a feature `seed`. Python tuples are not
part of this JSON recipe input contract. No tuple traversal is added. Extremely
deep input can exceed Python's recursion budget; that failure does not establish
that a reserved key was accepted.

A matrix can expand a valid parameter path whose candidate dictionary contains a
reserved seed key. The cell then fails during preparation, before setting-review
lookup or any generation callback. This is separate from path validation: a legal
expansion can already have published `matrix.lock.json` when preparation rejects
the value. The validation tests use legal paths and do not relax source, audit or
immutable-artifact checks.

Bank-level `config`, `owner_schema` and `preprocessing` are outside that method
parameter traversal. This does not establish that arbitrary values in those
fields are accepted by later profile, review, preprocessing or backend checks.
Tests stop at a recording review boundary without approving it. How every backend
uses seeds from profile/configuration/state remains unverified and requires its
own source-bound setting review; these tests supply no override route or backend
RNG guarantee.

For the selected clinical generator interfaces, validation supplies a dummy root
seed zero to the native recipe validator; generation supplies the explicit
`GenerationContext.seed`. Native composition derives each child seed with
`int(np.random.SeedSequence([root, step_index]).generate_state(1)[0])`.
Recalibration derives its base seed with the same expression and index zero.
Composition steps and recalibration base recipes exclude caller-specified child
seeds. Existing recipe defaults and the `runner_generation_seed` namespace are
preserved.

`tests/test_configured_seed_contract.py` records three composition children and
the base dispatch for each of the three recalibration interfaces. It checks
literal seed values for zero, 81, 82, the two existing recipe-root examples and
uint32 maximum under the pinned NumPy environment. The literals came from a
separate direct NumPy primitive probe, not a project helper; this is not an
independent implementation of SeedSequence. Composition child bodies are stubs,
and recalibration stops at its recorded child boundary. These observations verify
argument/seed routing for the stated fixtures. They do not certify clinical
output values, statistical independence, all recipe/backend RNG behavior,
performance, utility, privacy or reproduction across different environments.
Runtime source bytes, old runs, source bindings and receipts are unchanged.


## Covariance と reference pool の分岐尺度

[Fallback 決定表](fallback_semantics.md) は、この文書の covariance 設定と clinical/reference
経路を別の symbol/条件へ結ぶ。configured の n<=d は入力拒否であり、LinAlgError で起こる
既存 isotropic no-floor 枝とは別である。clinical の rank と pool の四分位値を membership
probability と呼ばない。fallback への floor 追加は別 version/setting と新監査の候補であり、
現値へ黙って追加しない。詳細 API と原kit比較の未確認範囲も同表に残す。


## Setting の監査保証（G09-W01）

[保証五層](audit_assurance.md) の設定・原典・run・入力権限の対応を使います。この文書の将来 v2 設計記述と現 metadata-only v2 API は保証表で版を区別します。全具体 setting の source-bound 比較を要し、hash 一致と非空比較文だけを科学的承認へ換算しません。未取得資材は実際の不足理由と次条件を残します。新機構の検討を既存機構の性能結果へ従属させず、開いた batch の入力と仮説だけを固定します。
