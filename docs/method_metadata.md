# Method metadata v1: 所有と入力需要

H02-W01のZoo独自仕様。公開台帳は`method_ownership.toml`、需要の追加先は
`method_input_demands.toml`とする。TOMLの形式許可と内容の安全性、技術検査と公開権利、
source追跡と原著忠実性・監査済み接続の認定を別に扱う。
本作業は計算式、関数signature、登録、入力権限、結果の順、監査承認を変更しない。
実行時の行・truth・回答・checkpoint・receiptを台帳へ複写しない。

## 共通headerとsource snapshot

両table_kindのrootは次の四fieldだけを持つ。未知版・未知kind・追加fieldは拒否する。

|field|型/意味|
|---|---|
|schema_version|string、`shadow-zoo-method-metadata-v1`のみ|
|table_kind|string、`ownership`又は`input_demands`|
|sources|非空source table array。source_idはファイル内で一意|
|entries|非空entry table array。setting_idはファイル内で一意|

`[[sources]]`の必須/許可fieldは`source_id,path,symbol,sha256,role`の五つだけ。
全て非空string。pathはproject root（pyproject.toml所在）相対の正規POSIX pathであり、
`src/shadow_zoo/*.py`の子孫又は`docs/`内のmd/tomlだけを許す。絶対path、親参照、
逆slash、colon、dot segment、隠しdirectory、private/runtime/data/artifacts/receipts/
checkpoints/outputsのdirectory、symlink及びroot逸脱を拒否する。
SHA-256は小文字16進64桁で、実際のsnapshot bytesと一致を要する。
Python symbolはASTにある定義・宣言名又はmodule docstringの`__doc__`。
文書symbolは本文中のlocator。sourceをimportしてhashやsymbolを取得しない。

roleは`entrypoint,kernel,legacy_calculation,profile,backend_boundary,
compatibility_facade,declaration,read,specification`のいずれか。
source IDの参照をpath/symbol/role/hashへ解決するため、全inventory rowから実行所在へ戻れる。
hash一致は実processの署名、人物の本人性、モデル学習の真正性や原著解釈の正しさを証明しない。

共通entry fieldは`setting_id,operation,classification,review_status,reason,next_condition`。
setting_idは英数字と`_.:-`だけの一意ID。operationは実入口又は登録identityである。
classificationは`cup_original,repository_original,estimator_adaptation,paper_reproduction`。
review_statusは`source_static_only,needs_source`だけを許し、実行承認の値を用意しない。
reason/next_conditionは既知の限界と次に必要なsource/照合を必ず持つ。
method catalogへ件数の天井を置かず、新機構は既存方式の成否を待たず登録できる。

## ownership固有field

下記は全て必須であり、これ以外のentry fieldを受理しない。

|field|型/意味|
|---|---|
|entrypoint_kind|string、configured/registry/lifecycle/native_lifecycle/native_interface/profile/named_catalog/named_setting/catalog_provider/backend/unbundled_host|
|execution_source|source ID string。実行関数又は未同梱hostを示す実在のZoo境界|
|kernel_sources|source ID string配列。実際の式/計算本体、legacy本体も明記|
|profile_sources|source ID string配列。schema/clinical binding・入力role・call分岐|
|backend_sources|source ID string配列。外部service注入と既定値/欠落境界|
|facade_sources|source ID string配列。旧公開signature/委譲先|
|catalog_sources|source ID string配列。宣言したoperation/setting rosterの正本|
|named_settings|一意string配列。その宣言の既存名。空ならprovider sourceで定義される|
|parameter_names|一意string配列。実行値・seed・payloadを格納しない|
|placement_status|string、methods_owned/legacy_calculation_pending/binding_only/external_backend/unknown_host|
|score_contract|非空string。scale/tie/fallbackと読み取った範囲|
|differences|非空string。重複式・guard/丸め順・wrapper差と未解決を残す|
|origin_locator|非空string。元Cup/Zoo独自spec又は外部実装への実在locator|
|needed_source_revision|非空string。未同梱の正確なrevision/hash、既知bytes変更後の再確認条件|

新しい再利用計算本体は`src/shadow_zoo/methods/`へ置く。Cupは大会schema binding、
公式kit backend、artifact loading、scoring、submission及び固定大会feedback assemblyを担う。
現行のtabular Gaussian/局所影響とlearning logistic/selectorの残存計算は
`legacy_calculation_pending`で表示し、H02-W02/AC04-W01へ移管条件を残す。
単にZooからCupの計算を呼ぶadapterは独立した計算所有ではない。

## 現inventoryの追跡範囲

所有台帳は`configured.definitions`の55operationを一件ずつ、`registry.default_registry`の
19adapterと実際のAdapter.prepare_inputs callbackをbindingとして、`default_learning_registry`の3lifecycleを区別する。
configuredのstable IDはparameter/seed variantを展開した新catalogではない。
既存のliteral又は宣言式で定義されるnamed panel/baseline/density/event設定は
元catalog sourceとnamed_settingsを対応させる。callerが選ぶ具体的なparameter値、
recipe hash/seed由来IDはproviderへの参照で残し、推測した架空の接続settingを作らない。
`catalog_provider`はread-only constructorであり、その存在は生成方式の実行承認ではない。

native lifecycleは名称prefixだけから推測せず、copula fit/sample/generate/postprocess/propose、
event fit/iter/decode、mixture fit/calibrate/iter/learning table、rare fit/predict、
明示teacher fitと推論、answer objective fit/apply/optimizeの入口を別に示す。
内部helperと公開module interface、通常Registryへの登録を同一視しない。
clinical profileの意味・列roleはschema-general array kernelから分離したまま保持する。

`request_contract`と`backend_contract`は設定/source collectorであり、数値kernelではない。
nearest/poolは無注入時にmethods内referenceを使う。activate欠落はno-op、
generate_release/synthesis欠落は明示dependency errorであり、他アルゴリズムへ代替しない。
注入callableのmodule/qualname/source/helper closureは宣言と照合の対象だが、任意Pythonを隔離しない。
未閲覧の外部host/Cup facadeはneeds_sourceであり、文字列のCup名だけからimport依存違反を断定しない。
原kit・facade・helperの正確なrevision/bytesを取得するまで新たな忠実性承認を発行しない。
Cup独自の機構へ無関係のpaperを由来として割り当てない。

## 重複式と既存差分

configured Gaussian/logratioとlocal influenceは現在も`tabular.py`をimportする。
methods側Gaussianはbandwidth/reference/次元/finiteを検査し、local influenceはk範囲を検査する。
旧tabularはこれら全ての同一guardを持たない。双方とも固定bandwidthのGaussian混合和、
lexicographic release順、query chunk128を使うが、局所影響の累積と減算順が異なる。
この静的所見からraw bit一致や無効入力の互換を認定しない。
rank/Nとrank/(N+1)、native絶対score、scalar time、同点平均などは各wrapperのscaleとして残す。
集約による性能差の不存在、原著pipeline再現、DP又は公式得点はここで主張しない。

## input_demands固有fieldとH07への接続

H07-W01は同じheader/sources/common fieldsを使い、固有fieldを次の集合へ固定する。
`source_ids,required_roles,calculation_columns,tie_order_columns,fit_reference,uses_query_batch,
needs_model,needs_auxiliary,output_identity,panel_scope,fixture_conditions,oracle_expectations`。
source_idsは非空の既知source ID配列。他の列/role/fixture/oracle配列は一意非空string要素、
fit_reference/output_identity/panel_scopeは非空string、三つのuses/needs欄は厳密boolとする。
ownership固有fieldを需要台帳へ入れることも、逆方向も拒否する。
需要には計算で未使用でもtie順に使う列、panel共有中間量、モデル/補助release要件を残す。
fixture_conditions/oracle_expectationsは仕様文でありraw行値・truth・予測配列を置かない。

H02では所有台帳だけを実台帳として検査する。H07追加前の需要正例はschema形を示す合成fixtureであり、
全operationの最小需要が検証済みという主張ではない。H07の実台帳追加後は同じvalidatorで両方を読み、
public-copyの二TOML同居検査をH07-W01の受入へ接続する。strict入力wrapperの数値受理はH07-W02に残る。

## 内容schema、public-treeと互換性

`tests/test_method_metadata.py`の`validate_metadata/read_metadata`が閉じたfield集合、厳密型、
一意ID、hash/snapshot/symbol/pathをimportなしで検査する。これはtest/documentation consumerであり、
release_auditに新しいTOML内容validatorが実装されたとは表示しない。
truth/行/予測配列/receipt/payload bytes/runtimeを未知fieldで拒否し、許可fieldも型を固定する。
既知の私有path・secret patternはtext内でも拒否する。任意PIIや権利の不存在を認定する検査ではなく、
実データをTOMLの文字列へ隠して通す運用を認めない。内容reviewを別に要する。

release_auditのbytesは変更しない。現在のJSON規則はexamplesの版別validator、dependency inventory、
provenance schemaのexact hash及び歴史catalogのexact path/hashだけの例外を保持する。
未知docs JSON、同名catalogの異なるbytes、別path同内容、truth/private example/secret/
競技host import/symlinkの旧拒否を維持する。TOMLへしただけでこれらの内容検査を代替しない。

public-copyのtechnical_tree_check_passed=trueでもpublication_ready=false、
owner_license_status=pending_owner_decisionと既存LICENSE/owner保留を維持する。
H02は権利判断・外部公開・ライセンス変更を行わない。旧checkpoint/run/receipt/anchorを保持し、
metadataへruntime artifactを複写しない。旧sourceの再開と変更sourceの新runは別に記録する。
検証driver/fixture/document自身のhashと参照source hashを新receiptへ保存し、旧監査票を更新しない。


## Historical revision7 recorded-CSV context, 2026-10-19

H02 revision7 keeps the previously reviewed ownership rows and adds three source-bound rows for the external LLMCSV01 parser, package exports and private recorded-attempt adapter. Their project-original specification is `llm_csv_source.md`. The core owns whole-response schema parsing and structural validation; the package exports its interfaces; the adapter owns private artifact IO and unverified caller declarations. No provider backend, fit/predict, registered operation or preparation callback is added. The 55 configured operations and existing registry/prepare bindings are unchanged. The three rows grant no original598 LLM completion, scientific approval or performance claim. At revision7 the technical-tree context contained154 modules and all original151 module bytes were unchanged; this is historical evidence, not a claim about later source snapshots. Existing independent numerical evidence is reused only for those identical original bytes.


## Frozen168 source-bound revision8

The frozen168 snapshot contains168 source modules, with17 added and8 changed whole modules relative to the historical151 snapshot;143 whole modules retain their historical bytes. Existing147 ownership identities are retained. Changed source records bind actual current hashes and an explicit old-to-new symbol bridge; historical source and science receipts retain their original hashes. Symbol AST identity alone does not approve a changed transitive closure. This revision follows the actual current snapshot rather than the earlier proposed162-source waiting condition, which was a revisable ROOT planning assumption.

New support-interface rows trace the actual audit store, feature-contract implementation and identity alias, model codec, global event writer/domain reducers, seed scheduling, evidence verifier/import bridge, metric identities, generator group report and related dispatch/read bindings. Source count and semantic ownership row count are different quantities; actual public interfaces and versions determine coverage. Registered operation/preparation identities are checked against actual declarations. There is no new scientific/backend connection approval.

`binding_only` on these support rows denotes evaluator, contract, persistence or dispatch placement outside a method fit/predict kernel. It does not assert that the source performs no calculation. Actual descriptive arithmetic, array validation, canonicalization, interval classification and scheduling hashes are explicitly listed in kernel/profile references and output contracts. The generator group report calculates descriptive row-reference statistics; it does not fit a generator or establish independent-population inference. Supplied scorer/domain callbacks and backend implementations remain source/permission responsibilities of their caller; missing source is not treated as an approved dependency.

Canonical AA08 empirical implementation_revision1.0.1 is distinct from learning adapter version1, codec version1/payloadv2 and package0.1.0. Actual published lifecycle bytes and release-note semantics replace the superseded private adapter-version proposal. The LLM parser now includes explicit Comparison/RowConstraint semantics; empty constraints keep v1 while nonempty constraints use v2, with all-or-failure rows and no provider invocation. Both changes have renewed current source/spec bindings, not inherited scientific approval.

The common validator and production releaseaudit remain unchanged. The strict public source/spec allowlist is not widened for publication tools outside the project source/docs scope; those tools remain separately hashed context. Existing JSON/secret/symlink/import refusals and pending owner-license decision remain in force. Later unit integrations update only their affected ownership/source hashes and roles with their own unit; they do not require reopening all historical scientific reviews or treating an older agent schedule as a user requirement.


## Sparse171 external-source metadata proposal

The accepted168 candidate, source captures, four-positive log and independent review remain immutable historical evidence. A sparse bridge adds only three observed external modules and three changed modules, plus their observed supporting docs/tests. The snapshot captures171 Python source files. Future mechanisms remain visible with their actual reason and next condition when unevaluated. All165 accepted ownership identities remain in order; only the actual CLI dispatch and copula configuration-ownership closures receive required text/ref changes, while four new rows distinguish catalog views, static workflow descriptions, canonical prediction data and evaluator metric states.

Absent V01/Y01/AA10/L06 public work records at capture are recorded as actual provenance gaps. H02 source-static ownership classification does not fill those gaps, assign another unit completion, authenticate callers, approve external backends or grant scientific execution. Copula fit now owns supported configuration snapshots while the fitted model remains caller-owned; no implementation revision is invented from AA08. L06 keeps truth/MetricResult in evaluator scope and prediction data under methods/common, with raw/infinite/unknown/missing metric states separate.

The intended literature_registry JSON is retained exactly in this private context. Unchanged production releaseaudit rejects it as an unapproved JSON artifact; current171 technical-tree positive is pending independent ROOT-owned exact-resource disposition. H02 changes no guard or metadata path allowlist, and does not silently omit that intended JSON. Observed project-local generated pytest cache is captured separately with explicit exclusions from intended public files; the actual shared tree is not claimed clean. Only a reviewed late-binding resource/source delta can resolve technical acceptance.


## Final captured172 technical bridge

The preceding168 and171 sections describe immutable historical captures and their then-current findings. This successor captures172 actual source modules and renews only the observed artifact reader/source refs, exact resource-auditor admission, actual V1 metric-status roles and supporting public owner-record links. Previous absent AA10/Y01/V01/L06 records are now captured public records with their own review scope. No proposed V2 provider, new backend or scientific acceptance is substituted. Future units update their affected ownership/hash roles as part of their own integration; unevaluated mechanisms keep their actual reason and next execution condition.

The separately reviewed ROOT resource change adds only the exact literature JSON path/hash to DOCUMENT_HASHES. Auditor function AST and existing negative guards remain unchanged; the constant itself legitimately changes. ROOT's27 releaseaudit passes and independent69 resource probes retain their exact scope. Intended literature JSON is included. Generated private runtime is excluded explicitly from this intended-public copy and captured separately; this is not certification of the actual shared tree. Owner license status stays pending and publication remains on hold.

The distribution manifest originally enumerates its then-current source modules as required wheel payload. No current executable consumer reads required_modules; source discovery and releaseaudit use their own contracts. The documentary list is historical151 while this capture has172 modules; this is a distribution-manifest freshness item for its owner, not an H02 metadata/tree positive prerequisite. H02 changes no distribution manifest or scientific formula.


## Captured173 current resource/API successor

This successor preserves previous168/171/172 captures and the172 two metadata passes plus two failed technical-tree checks. It traces actual current source changes only: categorical probability methods and compatibility delegate, opt-in baseline head preflight, empirical implementation1.0.2/learning adapter2 and release-study sample-count check. Their original project specs, public record status, declared APIs and exact source hashes are separate from scientific approval. Actual published Z08 uses V1; no private proposed V2 is substituted.

The approved working auditor successor accepts the exact U02 not-deployed decision example through the reviewed path/hash map branch before generic runner examples, while preserving the original private-path diagnostic in that approved-resource branch. The173 _inspect AST deliberately differs from historical172; common guards and the unchanged negative predicates are qualified by the exact independent proof rather than a blanket byte-identity claim. Resource admission is not deployment, rights, isolation or method approval. H02 preserves all intended public resources and current foreign prefixes; generated/private exclusions never certify the actual shared tree.

The two historical metadata/completeness passes retain their172 source scope. After renewed independent static review, only the affected technical-tree and two-table coexistence positives are repeated on this private captured context. No numerical, fit, backend, scientific, build or distribution campaign is repeated. Owner license status and publication hold remain unchanged. Later source integrations update their own affected ownership/hash entries; they do not reopen all historical scientific evidence.


## Z10 canonical report and explicit raw-v2 contract

Z02 typed-support roles remain their own source-bound predecessor. Z10 adds the
canonical report and explicit raw-v2 status contract, renewing only affected
metric-definition source hashes. Public Z08 V1/L06, its record and completion
remain intact. Raw v2 adds a Z10 dependency without implicit conversion or new
Z08 work credit. Full declaration/observation/contrast/claim meaning, supplied
statistic arithmetic, physical units, component/denominator basis, pairing and
legacy missing evidence remain explicit. No truth read, evaluator call, method
fit/predict, filesystem verifier or scientific approval is introduced.

Private helper evidence comprises 155 initial passes and six corrected negative
cases on unchanged production bytes. Separate resource evidence covers 28
metadata fixtures and one wheel in its frozen context; normal isolated imports
were package/artifacts/release_audit plus resource access. This is not installed
canonical-helper or method semantic execution. Its py.py shim was reviewed after
that attempt; 451 pre-execution descriptors were not exhaustive, and the future
452 proposal did not rerun healthy tests/build. Actual shared integration, source
closure and existing owner/publication conditions remain separately recorded.

For affected ownership rows, retained source-count and b561/f8fc descriptions
refer to the earlier H02/U02 capture. Their renewed source hashes select the
working resource successor with the exact canonical JSON admission. The separate
HEAD-owned resource variant remains static evidence, not that working runtime
context. These existing row meanings are preserved rather than recertifying
unrelated source or historical distribution-manifest gaps.


## H07-W01 input-demands table

`method_input_demands.toml` uses `table_kind = "input_demands"` in the existing
`shadow-zoo-method-metadata-v1` format. It adds no validator fields or release-audit
format exception. Its common fields and source records have the same closed shape
as `method_ownership.toml`; unknown/private/runtime fields, unsafe paths, symlinks,
secrets, changed source hashes and absent symbols remain errors. The table stores
field names and contract descriptions, never raw truth, participant rows, model
payloads, predictions or private artifact locations.

| Field | Meaning in this table |
| --- | --- |
| `required_roles` | Mandatory role/guard envelope for this exact phase; optional/default branches are stated in the reason/reference/panel text. |
| `calculation_columns` | Actual value, encoding, copy and shared eager reads, distinguishing guard-only reads. Expressions such as selected schema columns remain source-bound parameters, not guessed clinical demands. |
| `tie_order_columns` | Actual donor-column, array, class, action, rank or ID order dependency, including complete COLUMNS sorts. |
| `fit_reference` | Allowed reference/fit phase and conditional state; generation/training/evaluator labels are separate from attack permissions. |
| `uses_query_batch` | True when query values or population statistics are consumed; count/ID-only fixed helpers are false. `panel_scope` distinguishes pointwise from joint/rank/cache work. |
| `needs_model`, `needs_auxiliary` | Mandatory state for this row/phase, rather than every optional branch of a family. Branch-specific learned rows identify required state. |
| `output_identity`, `panel_scope` | Actual output positions/opaque IDs/model metadata and any shared intermediary; the exact declared family roster is enumerated here when outputs share consumption. |
| `fixture_conditions`, `oracle_expectations` | Static, source-specific H07-W02 acceptance specifications; no new strict runtime success or measured minimum claim. |

Every captured ownership ID is preserved in order. Separately referenced public
native calculation/lifecycle functions have `native_api.*` rows so fitting,
sampling, decoding, state validation and prediction do not inherit one blanket
clinical budget. Full panels explicitly enumerate their declared output roster
and share the eager-read union; selection does not eliminate other panel reads.
Declarations/metadata support APIs are identified as such, not assigned invented
clinical features. Pure metadata enum labels are not independent algorithms.
Different input/model/reference phases have distinct native or setting rows.

`review_status = "source_static_only"` means the input trace was inspected, not
that minimum sufficiency, scientific fidelity or strict runtime admission was
proved. `needs_source` retains actual missing external/host closure and next
review condition. Parameter-selected columns, fallback paths, ties and optional
inputs must remain visible in every later source-bound update. H07-W02 must check
the static oracles against a separately versioned strict boundary before claiming
new acceptance; it must not delete a current guard or acquire hidden query truth.

The focused tests validate the actual two TOMLs, configured/native trace coverage,
closed metadata rejections and technical public-tree coexistence. Existing JSON,
private-path, secret, host-import and symlink guards and the owner/license hold
remain in force. These checks execute metadata/auditor code only, not methods.


## S01-W02 schema-general utility ownership

The utility learner owns fit/predict and saved training-only preprocessing in
`methods/utility/learners.py`. The common prediction descriptor, strict probability
checks and metric calculations live in `methods/common/prediction_metrics.py` and
reuse the typed class/probability validators in `methods/common/attribute_prediction.py`.
`methods/utility/metrics.py` exports those same common callables. These native
interfaces do not register additional runner or registry connections.

AIA delegates its finite scalar natural logarithm to the common calculation.
`aia_evaluation.py` retains the opaque-ID truth join, exceptional-state/support
translation, aggregation, weights and search receipts. Utility epsilon clipping
and whole-batch unknown-truth policy have distinct metric identities. Existing
v1 downstream behavior and frozen-run bytes remain unchanged.

Ownership and H07 input-demand rows describe inspected sources and declared
roles. They remain `source_static_only`; they establish neither a measured
minimum input nor H07-W02 admission. Each concrete setting remains bound to its
reviewed parameters and source bytes. Source changes require renewed review
before a new connection executes.

S01-W02 implementation and validation have separate accepted 43-case focused
and 89-case affected fixture evidence. A frozen 186-source distribution cut has
separate copied-project and installed-wheel availability/byte-parity evidence;
those technical checks invoke no learner or metric API. The earlier failed
technical attempt remains historical evidence. These proofs do not describe all
later workspace sources or establish clinical validity. The original
`audited_execution` phase remains pending while G05-W02 validation is pending;
G03-W01 and U07-W01 provider records retain their own scope. The original
WP-utility_workflow-02 package remains open. S01-W03 clinical work is separate.
The research catalog retains unevaluated mechanisms with their actual reasons
and next conditions. Publication rights and license decisions retain their
existing status.

H07 retains four aggregate H02 owner-ID mirror rows in owner order, followed by
the unchanged fifteen detailed native API phase rows (nineteen rows total).
Aggregate mirrors route metadata only; they do not combine fit, predict and
evaluator scoring permissions or create additional algorithms. Each actual
API call retains its separate source, parameter and role requirements. The
existing owner-subsequence invariant remains strict. This correction preserves
the earlier three-pass/one-failure data-only check as history and claims no
post-correction execution result. ROOT rebinds actual publication prefixes and
source counts at application time.


## Z07-W01: 区間意味の読取専用metadata

`interval_semantics.py`のrate/population/partition metadata providerと、
`generalization.with_interval_semantics`、`attribute_evaluation.with_interval_semantics`は
明示opt-inのbinding interfaceである。`kernel_sources=[]`、`placement_status=binding_only`
として追跡し、Wilson・bootstrapの計算本体を移動又は複製したとは扱わない。
既存interval、assessment、閾値、旧artifactは保持し、独立人口の証拠refと宣言IDを分ける。
固定有限queryの参考区間、人口内観測release平均を用いた人口再抽出、AIAのnullを区別する。
H02のsource hashと静的所有票は、coverage、人口独立性、DP保証又は新手法接続を認定しない。
既存source rowの全体hash更新は既存symbolのAST不変を別に確認し、他writerの行と追記を保つ。


### Z07 H07 native API and metadata phases

The five owner declarations have five corresponding `native_api.*` views in
`method_input_demands.toml`. They describe the same functions, not five extra
methods. Existing intervals, supports, fixed release/threshold declarations and
ordered population/release incidence are metadata inputs. Source/copy/wheel or
coverage success is not established by these rows. The historical 27 finite
fixtures remain bound to their exact sources and are not repeated here.

Both wrappers eagerly deep-copy the whole caller report, including extra nested
fields. Supplied objects may provide custom deepcopy hooks; this interface is
not a safe-object/closed JSON boundary. Only the reported legacy AIA null reason
is supported. Population IDs and path/hash/bytes evidence refs are declarations,
not authenticated independence or opened artifact bytes. H07-W02 owns any later
strict boundary, and later source/closure changes need their own review.
