# 科学manifestと実行eventの版契約 — T08-W01

本書はZoo独自のschema decisionであり、実装・方式接続・実験実行の承認ではない。
新規成果はこの文書だけで、原targetのrunner.pyは参照対象とする。実行可能sourceは変更しない。
T01-W01は本候補作成時の台帳でpending。privateの静的レビューは先行するが、T08-W01の完了受入・公開記録前に原hard依存のvalidationを確認する。
T04/T05/T06/T08の実装と新しいmethod接続はそれぞれの元work・source監査・動的受入へ引き渡す。
この決定を読んだだけで未実装reader/manifest/RNG/保証が利用可能とは表示しない。

## 観測snapshotと版名の区別

最初に145 Python moduleを捕捉し、その後ROOTの別統合作業で151へ移った。
145は歴史snapshotとして保存し、151は別snapshotとして全件hashを固定した。旧145の9変更・6追加を同じbytesと主張しない。
151の新しい計算やmethod監査をこの文書が承認するものではなく、record/schema/interfaceへの影響だけを読む。
151ではrunnerの既存group-v2だけにoptional group_uncertaintyがあり、既存のconnection_contractへ同じ値が入る。
generalization.pyは145→151で同hashであり、既存_taskの時間分離とrole境界を維持している。
後のsource差分は別hash/再照合を要する。本書がまだ入っていない配布snapshotへ本書の検証実績を付けない。

ここでrecord-v2は以下の新しいrecord型のversionである。既存のtask/gameに付くv2とは別namespaceである。
現在のshadow-zoo-mia-group-v2 / shadow-zoo-aia-group-v2は階層game/allocationを意味し、record-v2を実装済みとは言わない。
既存shadow-zoo-release-study-v2はaia_studyの包含対応AIA、study-contract-v2はgame署名を持つclaim契約であり、どちらも本書のrecord-v2へ改名しない。

### 名前衝突に関するdecision amendment

元T08計画はgroupの新record用にもgroup-v2という呼称を提案していた。しかし実装済みgroup-v2は現在の厳密field集合を持つ。
その既存入力へ新しいruntime/RNG/record fieldを追加要求すると旧契約を破壊するため、groupの新record選択名をgroup-v3として提案する。
これは実sourceと完成した階層契約に基づく命名修正で、元workの目的・受入・旧v1保持・元requirement本文は台帳へそのまま保存する。
row-v2とgeneralization-v2は本snapshotで未受理の提案名のまま、新readerができるまで現在のvalidatorは拒否する。
既存group-v2をrecord-v2へ黙って昇格させず、実装時はこのamendmentをT08-W03/T04/T06の版dispatchと受入表へ渡す。

|現在受理するtask/schema|現在の意味|本書の後続提案|
|---|---|---|
|release_mia_row / shadow-zoo-mia-v1|row MIA、旧receipt/seal|新runだけshadow-zoo-mia-v2 + record_schema=shadow-zoo-run-record-v2|
|release_aia_row / shadow-zoo-aia-v1|row AIA、旧selection/report|新runだけshadow-zoo-aia-v2 + 同record_schema|
|release_mia_group / shadow-zoo-mia-group-v1|既存group集約、旧receipt|既存のまま読取/元source再開|
|release_aia_group / shadow-zoo-aia-group-v1|既存group行属性評価、旧receipt|既存のまま読取/元source再開|
|release_mia_group / shadow-zoo-mia-group-v2|実装済み階層game/allocation、旧runner receipt|新record付き新runはshadow-zoo-mia-group-v3を提案|
|release_aia_group / shadow-zoo-aia-group-v2|実装済み階層game/allocationとAIA、旧runner receipt|新record付き新runはshadow-zoo-aia-group-v3を提案|
|shadow-zoo-generalization-v1|実装済みworld learning、既存科学_task receipt|新runだけshadow-zoo-generalization-v2 + record_schema=shadow-zoo-run-record-v2|
|shadow-zoo-release-study-v2|別entryの包含対応AIA|今回のdispatch対象に追加しない。別adapter/監査が必要|

## 現行required fieldと参照graph

以下は現在sourceの正規dict入力についてのtop-level完全一致規則である。
configの未知field拒否と、旧receipt読取の未知field非検証を同一視しない。
runnerのbase requiredは次の12個で、MIA/AIA/group/階層に応じた集合との和を要求する。

`schema_version, task, dataset, generator, attack, member_count, background_count, fold_counts, partition_seed, processing_seed, baseline, rare`

|task/schema|追加必須field|optional field（存在時にrequiredへ加算）|
|---|---|---|
|release_mia_row / shadow-zoo-mia-v1|target_fpr|execution|
|release_aia_row / shadow-zoo-aia-v1|attribute, background_source|execution|
|release_mia_group / shadow-zoo-mia-group-v1|target_fpr, group|execution|
|release_aia_group / shadow-zoo-aia-group-v1|attribute, background_source, group|execution|
|release_mia_group / shadow-zoo-mia-group-v2|target_fpr, group, group_protocol, group_audit, allocation|execution, group_uncertainty|
|release_aia_group / shadow-zoo-aia-group-v2|attribute, background_source, group, group_protocol, group_audit, allocation|execution, group_uncertainty|

MIAはtarget_fpr、AIAはattribute/background_sourceを要求する。groupはgroup、現group-v2はgroup_protocol/group_audit/allocationを要求する。
executionを置く場合はbackend/max_workers/memory_reserve_gib/rss_safety_factorが必須、isolationだけが追加任意で、それ以外のkeyを拒否する。
backendはserial/process、workersはint1..30、reserve>=8GiB、RSS係数>=1.5、bubblewrapはprocessのみ。
group_uncertaintyは151で加わったgroup-v2限定の明示opt-inであり、145のvalidatorには存在しない。
それはshadow-zoo-group-uncertainty-v2の独立field契約を持ち、scientific-record-v2ではない。

|現行の下位契約|実required/条件|検査範囲|
|---|---|---|
|dataset spec|adapter, params|paramsはdict。adapter固有内部の許可keyはその実装が検証する|
|generator/attack spec|adapter, params, outputs|outputs非空・固有・宣言順、baselineはattack.outputs内|
|fold_counts|fit, calibration, evaluation|各int>=1|
|group|aggregation, rare_aggregation|MIA mean/max、AIA mean。rareはany/all|
|AttributeTask|target, known_columns|公開schemaと既知列、隠すのはquery個体のtarget値|
|rare|null または column,equals|このtop検査だけでequalsの全意味/臨床適切性を認定しない|
|group_protocol|schema_version,game_signature,entity_levels,parent_edges,level_namespaces,identity_scope,time_scope,budget_unit,budget_policy|GroupProtocolV2の実closed field。ID宣言は実人物認証ではない|
|allocation|max_states|有限割当の既存resource条件。探索未完は不可能性の証明ではない|
|group_uncertainty（151）|schema_version,analysis_id,spec_sha256,settings,metrics,roles,contrasts,sampling_frame,confidence,bootstrap_seed,bootstrap_draws,mode,max_index_cells,interval_method,quantile_method,invalid_replicate_policy,calibration_rule|validate_configへ接続された実field集合。数学的/独立性の再承認は本書の範囲外|

generalization-v1のtop requiredは次の16個でoptional fieldを許さない。

`schema_version, protocol, worlds, generators, features, direct, learner, selector, training_permission, member_count, background_count, release_count, target_fpr, rare, seed, statistics`

worldはid/role/population/transfer_axis/dataset/family/seed、learner/selector/generator lifecycle specはadapter/params。
statisticsはindependent_unit/confidence/bootstrap_draws/minimum_clusters/minimum_calibration_nonmembers/minimum_rare_support/maximum_interval_width。
roleはfit/selection/calibration/confirmation、permissionはmembership/membership/nonmembership/空配列という実値を保持する。
同じdataset specを別population名へ付け替える拒否や、role横断source再利用拒否を維持する。
unknown familyでprivate family/populationをroutingへ流さず、既知family監査とglobal移送を区別する。

### 現在のrunner系

plan.lock.jsonはconfig/schema/custody/source_contract/snapshots/environment/external_sources/episodes/adapters、membership/split/score unit、isolationを持つ。
階層時はgroup_protocolとそのhash、dataset/assignment hash、group_audit、budget_unit等、AIA時はinformation_budgetを追加する。
plan.anchor.jsonがplan bytesを参照し、source/env/adapters/config/external loaded bytesと各葉を元sourceで再照合する。
source_contractは全package Pythonと宣言helperのlabel/hash/bytesであり、wheel/任意asset/importの完全自動閉包ではない。

`plan -> generate receipt/outputs -> generate-seal -> predict receipt/outputs -> predict-seal -> calibration-seal -> evaluation-metrics/report`

矢印は実行順である。hash参照方向は後のseal/receiptから既にあるplan/入力/出力へ向く。
_stageのkeyはplan_sha256/stage/episode（predictだけfamilyも）で、pathはtasks/fingerprint(key)/receipt.json。
生成inputsはplanとmember/backgroundおよび必要preparation、予測inputsはplan/release/background/queryと必要preparation。
生成recordsはepisode/family/release、予測recordsはこれにpredictionを持ち、prediction葉はquery_idsを含む。

|現writerが作るrunner receipt field|内容|現在のhash/readerの意味|
|---|---|---|
|key,inputs,outputs|task keyと参照|_receiptがkey/inputs一致とoutputs bytesを検査|
|records,metadata|episode/family/outputとadapter metadata|writerの実field。v1読取はclosed-field/records意味完全性を包括検証していない|
|wall_seconds,resources|wall/CPU/RSS/thread設定等|receipt bytesへ入り、そのreceiptをstage sealがhash参照する|

stage sealはplan/receipts/records、.anchor.jsonはそのbytes参照である。
_calibrate/_scoreは同じprediction sealを検証してから校正・採点する。MIAはfit roleのAUCでmethodを選択し、校正roleのnonmemberをfamily×methodへpoolする。
AIAのcalibrateはfit member lossによる選択とcalibration diagnosticsで、MIA閾値作成へ代替しない。
既存group-v2もこのrunner receiptを使うため、階層gameのversionが2でもwall/RSS混入は現writerの事実として残る。
151のgroup_uncertaintyは明示setting/入力/校正/元予測とのbindingを持つ追加reportであり、本書が新しい被覆率を認定するものではない。

run末尾のinvocations/<time_ns>.jsonはstage/resources/wall_seconds/peak_rss_mib/plan_sha256/execution_statusを持つ。
process_tasksは固有execution_statusへrequested/effective worker、profiles、RSS、reserve等をfinallyで保存する。
run末尾のinvocationは例外で到達しない場合があり、現状に全run開始/失敗/再開eventが揃うとは記さない。

### 現在のgeneralization系

plan.lock.jsonはconfig/sources/environment/adapters/schema/worlds/snapshots/external_sourcesと可視/評価者境界を持ち、anchor名はplan.lock.json.anchor.jsonである。
_taskのkeyはstage/identity/plan参照、receiptのwriter fieldは **key/inputs/outputsのみ**。科学葉はartifact.json、実測wall/RSSは別execution_status/<time_ns>.jsonへ保存する。
この既存分離を再実装する変更はしない。_seal_stageはplan/recordsを封印し、roleごとのmodel/release/features/predictionを実参照で結ぶ。
_taskは旧経路の既存receiptにanchorがなければ元bytesからanchorを作る分岐を持つ。これも現旧sourceの挙動であり、新v2 reader/exportが旧runを自動再封印する許可ではない。

`plan -> generator_fit -> sample -> features -> attack_fit -> predict -> calibrate -> report`

calibrate-sealはinputs/protocol/target_fpr/tie_rule/quantile/thresholds等を持つ。
scoreは全予測・閾値seal後にconfirmation truthを開き、confirmation-opening.jsonにfirst_opened_at_utcを記録する。
このtimestamp付き葉には独自anchorがあるが、report.inputsにopening葉は入らない。全runの全fileが時間非依存という主張はしない。
既存_taskの時間分離とreportの実参照範囲を区別し、v2ではopeningの観測時刻もExecutionEventへ置く。
末尾invocationは別fileで、失敗時に統一eventが必ず残るとは認定しない。

## v2のidentityと非循環性を決める

scientific_context_idはplanのcanonical bytes hashであり、game/schema/入力/params/source/依存/RNG/数値設定/校正とmetricの事前規則を束ねる。
まだ存在しない出力や閾値結果をplanへ入れない。完了したscientific_result_idはreceipt/seal/reportのhashを通じて実出力・閾値・指標を含む。
stage_graph_refの事前task rosterはworkflow/stage/role/unit_key/adapter_keyというsemantic locatorだけで、plan_sha256や将来成果Refを含めない。manifest確定後に同hashをlocatorへ付けてTaskKey rosterを作り、TaskAccounting.roster_refはこの事後rosterを参照する。manifestから事後rosterへ逆参照しないため、自分のhashを含む循環を作らない。
前者が同じでも非決定的出力が違えば後者は異なる。出力差を時刻変更だけと扱わず、同名異bytesは止め、別attempt/new rootと元証拠を保存する。

canonical encoding profileをshadow-zoo-json-v2-cpython311とする。UTF-8 strict、BOMなし、object keyはUnicode code point順、ensure_ascii=False、separators=(",",":"), indent=None、allow_nan=False、末尾LFをちょうど一つとする。
型検査後のstring-key dict/list/str/bool/null/int/finite binary64 floatだけを受け入れ、lone surrogate・非有限値を再帰的に拒否する。文字列をNFC/NFKCへ変換せず、別code point列は別bytesである。
整数は符号付き十進（-0という整数表記はcanonicalではない）、floatは固定したCPython 3.11 encoderの最短round-trip表現を使い、exponent形式や-0.0を別表記へ正規化しない。1 / 1.0 / 0.0 / -0.0は型またはbytesが異なる。
実装前にT08-W03でencoder/CPython exact patch版とsource/dependency bytesを固定し、科学manifestのRuntimeManifestへ結ぶ。pinned encoderでparse後に同じ規則へ再encodingして元bytesと一致しなければ非canonicalとして拒否する。
これは言語横断の普遍的JSON数値正規化を認定するものではない。preplan eventも同じ固定writer profileを使うが、まだ検証できないRuntimeManifestを捏造しない。
v2 readerはduplicate object keyも拒否し、検証した同じbytesをparseする。実artifacts.read_jsonがこの新しい全条件を満たすと遡及表示しない。
科学keyにUUID/時刻/絶対host pathを使わず、Ref.pathは規定された相対artifact layoutの一部としてhashに含める。
相対layoutを変えればhashは変わり得る。別rootへの移動だけで絶対pathを科学identityへ追加しない。
科学fileには自分自身のhashを入れず、外側Ref/anchorがそのbytesを参照する。

```text
source/assets/dependency/lock ─> RuntimeManifest ─┐
semantic seed mapping ────────> RngContract ─────┼─> ScientificManifest
numerical contract ────────────────────────────┘       │
                          completed inputs/outputs ─> ScientificReceipt
                                                       │
                                   predecessors ─> ScientificStageSeal ─> ScientificReport
NumericalContract ─> ExecutionEnvelope ─┐
ScientificManifest/Receipt ─────────────┴─> ExecutionEvent
earlier ExecutionEvent ───────────────────> later ExecutionEvent
```

図の矢印は依存先から利用側。科学nodeからexecution event/status/invocationへ逆参照しない。
イベントのUUID/host/time/RSSだけが変わっても同じ科学bytesを作る設計であるが、この決定だけでその動的再現性を検証済みとは言わない。
旧v1 receiptからwall/RSSだけを消して元seal hashが保たれるとは言わず、新しい派生exportと区別する。

数値thread、batch size、dtype、backend/device/精度flag、reduction orderはNumericalContractへ残す。
投入worker許可範囲とrequested/effective concurrencyはExecutionEnvelope/Eventに置くが、数値がworker数へ依存するmethodはbound_workersを科学契約に固定する。
serial/processも数値の実行modelとして科学契約へ置く。実測thread/子孫threadが未観測ならnull+理由で、設定1を測定1と表示しない。
worker不変性はsource-boundな設定ごとの根拠が要り、宣言だけで認定しない。数値依存が未解決ならそのsettingの新実行は未準備として残す。
Resource policyはCPU30以内・各数値thread1・8GiB留保を守り、実workload見積もりと実測を別に記録する。hard quotaや瞬時超過防止は保証しない。

## 共通型・field表

ここからはすべて **提案** である。Sは空白だけでないstring、hex64は小文字SHA256、uintはboolを除く非負integer。
有限numberはNaN/±infを拒否する。listは明記した順序を保持し、mapは閉じた許可keyまたは宣言済みkey集合だけを受理する。
以下のrecord共通型表は全fieldを列挙し、表外field/versionを拒否する。これらのrecord fieldは全て必須で、nullableを任意key省略と同義にしない。後述の新config表はfieldごとに必須/任意を示す。
型表のRef<T>はArtifactRefをhash/size照合し、その同じbytesをTのvalidatorへ渡すことを意味する。
型と構造の受理は、計算正当性、原著忠実性、作者認証、実人物/独立人口、DP/権利/公式性能の保証ではない。

### ArtifactRef（共通型）

所有: T01/T04/T08。closed object。

|field|型|必須|identityへの寄与|受理条件|非保証|
|---|---|---|---|---|---|
|path|S|yes|reference bytes plus role/order|normalized relative POSIX path in the statically declared resolution base; no absolute/..//, symlink escape or event/time-derived science path; OriginSealRef.original and OriginCapture.files resolve only inside that origin captured_prefix|path safety is not writer authentication|
|sha256|hex64|yes|reference bytes plus role/order|SHA256 of exact artifact bytes, not reconstructed JSON|no author/rights/independence proof|
|bytes|uint|yes|reference bytes plus role/order|exact byte length; bool rejected|no semantic validity proof|

### RoleRef（共通型）

所有: T05/T08。closed object。

|field|型|必須|identityへの寄与|受理条件|非保証|
|---|---|---|---|---|---|
|role|S|yes|canonical scientific bytes|registered workflow/stage input or output role|role declaration is not permission provenance|
|logical_key|S|yes|canonical scientific bytes|semantic namespace/index; stable ordered roster, no display labels/UUID/time|ID is not physical identity|
|artifact|ArtifactRef|yes|reference bytes plus role/order|hash/size and expected role checked before use|bytes do not prove scientific value|
|ordered_identity_ref|ArtifactRef\|null|yes|reference bytes plus role/order|required for row/query/entity/order-sensitive data; null only for nonordered artifact|cannot infer lost IDs/order|
|not_applicable_reason|S\|null|yes|canonical scientific bytes|nonempty iff ordered_identity_ref=null, otherwise null|null is not zero support|

### RuntimeManifest — `shadow-zoo-runtime-manifest-v2`

所有: T04-W01。closed object。

|field|型|必須|identityへの寄与|受理条件|非保証|
|---|---|---|---|---|---|
|schema_version|literal|yes|canonical scientific bytes|exact listed version; unknown fields/version rejected|decision is not implemented runtime|
|python|PythonRuntime|yes|canonical scientific bytes|implementation/version/ABI/byteorder and interpreter artifact binding|version alone is not interpreter-byte identity|
|modules|list[ModuleBinding]|yes|canonical scientific bytes|unique logical names and relative layout; explicit source/native extension bytes|no automatic arbitrary import closure|
|assets|list[AssetBinding]|yes|canonical scientific bytes|explicit non-Python data/model/config assets, scope and hash|missing trained weights are not replaced|
|dependencies|list[DependencyBinding]|yes|canonical scientific bytes|distribution/version/wheel and used native-file refs|same version does not imply same wheel|
|lock_ref|ArtifactRef|yes|reference bytes plus role/order|actual lock supplied and checked|lock intent is not installed-origin observation|
|build_config_ref|ArtifactRef|yes|reference bytes plus role/order|project/build metadata, not run plan or receipt|build recipe alone does not prove wheel equivalence|
|backend_factories|list[FactoryBinding]|yes|canonical scientific bytes|empty if no external service; otherwise module/qualname/params/assets/allowed stages|ContextVar injection is not process reconstruction|
|origin_policy|list[OriginRule]|yes|canonical scientific bytes|logical allowed roots and expected logical origins, no absolute host paths|runtime observation belongs to event; no universal hermeticity|
|closure_status|literal declared_closure|yes|canonical scientific bytes|only explicitly declared source/assets/backend dependencies|not an automatic total closure guarantee|

### RngContract — `shadow-zoo-rng-contract-v2`

所有: T06-W02。closed object。

|field|型|必須|identityへの寄与|受理条件|非保証|
|---|---|---|---|---|---|
|schema_version|literal|yes|canonical scientific bytes|exact listed version|no implementation approval|
|scheme|RngScheme|yes|canonical scientific bytes|algorithm/version/state width/backend conversion fixed by T06 implementation|distinct seed integers do not prove independent streams|
|root_seed|uint\|ArtifactRef|yes|canonical scientific bytes|reproducibility seed or private-entropy artifact ref with explicit classification|no publication of private DP entropy|
|seed_visibility|enum public_reproducibility/private_entropy|yes|canonical scientific bytes|private entropy stays evaluator/owner-private; public projections separate|hash does not establish DP/private-noise conditions|
|mapping|list[SeedBinding]|yes|canonical scientific bytes|role/semantic unit/CRN group to seed/state; display labels/order excluded|mapping is not independent population evidence|
|unused_roles|map[S,S]|yes|canonical scientific bytes|Only actually unused roles with source-bound reason; no invented optimizer seed. Unknown usage blocks execution.|omission or a reason does not prove independent streams|
|collision_policy|literal reject|yes|canonical scientific bytes|reject accidental collisions between distinct logical RNG streams; an explicitly declared CRN group is one intentionally shared stream, with verified exact mapping|collision absence is not statistical independence|

### NumericalContract — `shadow-zoo-numerical-contract-v2`

所有: T08/T04/T06。closed object。

|field|型|必須|identityへの寄与|受理条件|非保証|
|---|---|---|---|---|---|
|schema_version|literal|yes|canonical scientific bytes|exact listed version|no numerical reproduction result|
|execution_model|enum serial/process|yes|canonical scientific bytes|must match envelope requested_backend|changing process model is not silently nonnumerical|
|dtype_contract_ref|ArtifactRef|yes|reference bytes plus role/order|per input/output dtype/shape/scale/missing convention|cast/schema acceptance not estimator fidelity|
|backend_settings_ref|ArtifactRef|yes|reference bytes plus role/order|libraries/precision/device class/determinism flags and algorithm settings|no GPU access/execution claim|
|numeric_threads|uint>=1|yes|canonical scientific bytes|user policy currently1 per worker; expected setting not measured thread count|environment setting is not actual-thread observation|
|batch_contract|BatchContract|yes|canonical scientific bytes|fixed size or explicit unused+reason|batch size can affect numerical results|
|reduction_contract|ReductionContract|yes|canonical scientific bytes|declared task/output order or source-bound equivalent rule|completion order is not an allowed implicit reduction order|
|parallel_numerics|ParallelNumerics|yes|canonical scientific bytes|worker-sensitive=true fixes worker count; otherwise source-reviewed reason|worker invariance is not inferred from executor name|
|reproduction|ReproductionRule|yes|canonical scientific bytes|byte_exact/value_exact/tolerance chosen before run, output hashes always retained|tolerance match never makes different artifact hashes equal|

### ScientificManifest — `shadow-zoo-scientific-manifest-v2`

所有: T08-W03。closed object。

|field|型|必須|identityへの寄与|受理条件|非保証|
|---|---|---|---|---|---|
|schema_version|literal|yes|canonical scientific bytes|exact listed version|not existing plan.lock schema|
|workflow|enum runner/generalization|yes|canonical scientific bytes|workflow binding registry distinguishes role vocabularies|same label across workflows is not same game|
|task_schema_version|S|yes|canonical scientific bytes|full validated config version; record and game versions separate|group-v2 is not record-v2|
|scientific_config_ref|ArtifactRef|yes|reference bytes plus role/order|closed projection of all scientific config fields; excludes only validated control-only envelope fields|no silent deletion of params or numerical thread/batch settings|
|game_ref|ArtifactRef|yes|reference bytes plus role/order|game/intervention/units/visibility and permitted-input contract|game declaration not clinical/person/DP truth|
|schema_ref|ArtifactRef|yes|reference bytes plus role/order|column order/dtypes/units/query/target and semantic sidecars|schema equality is not transport evidence|
|input_refs|list[RoleRef]|yes|reference bytes plus role/order|ordered source/data/asset/preprocessing inputs with actual loaded-byte custody|no inferred population independence|
|params_ref|ArtifactRef|yes|reference bytes plus role/order|full scientific method/fit/sample/selection settings|same method name is not same estimator|
|runtime_manifest_ref|ArtifactRef<RuntimeManifest>|yes|reference bytes plus role/order|T04 manifest verified and source/dependencies/layout matched|not arbitrary import completeness|
|rng_contract_ref|ArtifactRef<RngContract>|yes|reference bytes plus role/order|T06 mapping and actual role binding checked|no seed-count-as-population inference|
|numerical_contract_ref|ArtifactRef<NumericalContract>|yes|reference bytes plus role/order|same ref in envelope; its numerical settings stay scientific|host/time observations remain separate|
|calibration_contract_ref|ArtifactRef|yes|reference bytes plus role/order|predeclared policy/unit/authority; explicit not_applicable artifact for AIA|plan cannot contain future threshold result|
|metric_contract_ref|ArtifactRef|yes|reference bytes plus role/order|metric/weight/tie/empty/interval/reproduction rules before score|metric declaration is not performance or coverage proof|
|stage_graph_ref|ArtifactRef|yes|reference bytes plus role/order|pre-plan acyclic workflow/role/semantic task locator roster + expected output schemas; locator contains workflow/stage/role/unit_key/adapter_key only, never plan_sha256 or future outputs|plan does not hash not-yet-existing output bytes|

### TaskKey（共通型）

所有: T05/T08。closed object。

|field|型|必須|identityへの寄与|受理条件|非保証|
|---|---|---|---|---|---|
|workflow|enum runner/generalization|yes|canonical scientific bytes|must match plan|no cross-workflow task reuse|
|stage|S|yes|canonical scientific bytes|registered workflow stage|no arbitrary callable permission|
|role|S|yes|canonical scientific bytes|runner fit/calibration/evaluation; generalization fit/selection/calibration/confirmation|confirmation is not a training permission|
|unit_key|S|yes|canonical scientific bytes|semantic episode/world index/roster, no invocation UUID/time|label rename alone does not establish RNG independence|
|adapter_key|S|yes|canonical scientific bytes|source-bound adapter/arm/output identity|metadata identity not paper fidelity|
|plan_sha256|hex64|yes|canonical scientific bytes|exact ScientificManifest bytes|not an externally retained anchor by itself|

### OutputRecord（共通型）

所有: T05-W02。closed object。

|field|型|必須|identityへの寄与|受理条件|非保証|
|---|---|---|---|---|---|
|output_keys|list[S]|yes|canonical scientific bytes|nonempty unique declared bank/order IDs|not inferred from arbitrary dict order|
|kind|enum release/prediction/model/feature/calibration/metric|yes|canonical scientific bytes|stage-specific output kind|different kinds not substitutes|
|artifact|ArtifactRef|yes|reference bytes plus role/order|bijection with scientific receipt outputs by exact ref/order|hash agreement alone does not validate records semantics|
|schema_ref|ArtifactRef|yes|reference bytes plus role/order|typed output schema|does not prove correct numerical calculation|
|ordered_identity_ref|ArtifactRef\|null|yes|reference bytes plus role/order|required for query/entity/row alignment, null only typed nonordered state|never synthesize missing source/person identities|
|shape|list[uint]\|null|yes|canonical scientific bytes|vector/table/model shape per source-bound kind|finite/shape is not predictive validity|
|scale_contract_ref|ArtifactRef\|null|yes|reference bytes plus role/order|score/target/metric scale where applicable|no substitute AIA/MIA/processing labels|
|semantic_metadata_ref|ArtifactRef\|null|yes|reference bytes plus role/order|closed stage-specific expected episode/family/method/query-order/support metadata|free execution/host/time blobs not accepted here|
|not_applicable_reasons|map[S,S]|yes|canonical scientific bytes|exact keys for nullable fields; no empty reasons|missing is not zero or safe|

### ScientificReceipt — `shadow-zoo-scientific-receipt-v2`

所有: T05/T08-W03。closed object。

|field|型|必須|identityへの寄与|受理条件|非保証|
|---|---|---|---|---|---|
|schema_version|literal|yes|canonical scientific bytes|exact listed version|old receipt is not v2|
|plan_ref|ArtifactRef<ScientificManifest>|yes|reference bytes plus role/order|exact verified plan|no new root auto-adoption|
|key|TaskKey|yes|canonical scientific bytes|expected task roster/input roles checked|same key can still collide on nondeterministic output|
|inputs|list[RoleRef]|yes|reference bytes plus role/order|ordered refs before compute/reuse|no truth to attacker|
|outputs|list[RoleRef]|yes|reference bytes plus role/order|all outputs hash/size verified|not compute-correctness certification|
|records|list[OutputRecord]|yes|canonical scientific bytes|outputs-ref bijection and expected role/kind/order/shape/finite/domain checked on publish+reuse|v1 records semantics not retroactively certified|

### ScientificStageSeal — `shadow-zoo-scientific-stage-seal-v2`

所有: T08-W03。closed object。

|field|型|必須|identityへの寄与|受理条件|非保証|
|---|---|---|---|---|---|
|schema_version|literal|yes|canonical scientific bytes|exact listed version|not a v1 reseal|
|plan_ref|ArtifactRef<ScientificManifest>|yes|reference bytes plus role/order|same expected plan across stage|local anchor not external custody|
|workflow|enum runner/generalization|yes|canonical scientific bytes|must match plan|role vocabularies remain distinct|
|stage|S|yes|canonical scientific bytes|registered stage|not every role executes every stage|
|runtime_manifest_ref|ArtifactRef<RuntimeManifest>|yes|reference bytes plus role/order|must equal plan runtime ref|no per-stage backend substitution|
|rng_contract_ref|ArtifactRef<RngContract>|yes|reference bytes plus role/order|must equal plan RNG ref|no seed-scheme fallback|
|predecessor_seals|list[ArtifactRef]|yes|reference bytes plus role/order|only completed predecessors from declared DAG|no event/status refs|
|receipts|list[ArtifactRef<ScientificReceipt>]|yes|reference bytes plus role/order|declared task order, exact expected coverage|completion order does not set scientific order|
|records|list[OutputRecord]|yes|canonical scientific bytes|canonical flattening of those receipts; no omissions/duplicates|metadata is not a scientific result guarantee|

### ScientificReport — `shadow-zoo-scientific-report-v2`

所有: T08-W03。closed object。

|field|型|必須|identityへの寄与|受理条件|非保証|
|---|---|---|---|---|---|
|schema_version|literal|yes|canonical scientific bytes|exact listed version|not old report conversion|
|plan_ref|ArtifactRef<ScientificManifest>|yes|reference bytes plus role/order|same verified plan|no independent evaluation claim|
|prediction_seal_ref|ArtifactRef<ScientificStageSeal>|yes|reference bytes plus role/order|full registered prediction coverage before calibration/scoring|seal means bytes committed within its trust model|
|calibration_seal_ref|ArtifactRef<ScientificStageSeal>|yes|reference bytes plus role/order|MIA thresholds; AIA explicit no-threshold calibration stage with not_applicable contract|no threshold learned from confirmation truth|
|score_inputs|list[RoleRef]|yes|reference bytes plus role/order|evaluator-owned truth after seals, predicted inputs and metric support|these refs are not attacker payload|
|metric_contract_ref|ArtifactRef|yes|reference bytes plus role/order|equals declared plan metric rule|no posthoc metric rename|
|metrics_ref|ArtifactRef|yes|reference bytes plus role/order|actual metric/threshold/interval outputs and null reasons|empirical FPR not population upper bound|
|support_ref|ArtifactRef|yes|reference bytes plus role/order|unique/total/cluster counts and actual independence status|seeds/releases not independent populations|
|claim_scope_ref|ArtifactRef|yes|reference bytes plus role/order|evidence/unknown/privacy/official scope kept explicit|technical receipt does not promote scientific support|

### ExecutionEnvelope — `shadow-zoo-execution-envelope-v2`

所有: T07/T08。closed object。

|field|型|必須|identityへの寄与|受理条件|非保証|
|---|---|---|---|---|---|
|schema_version|literal|yes|event/control only|exact listed version|not current execution config|
|requested_backend|enum serial/process|yes|scientific projection only|equals NumericalContract.execution_model|backend choice is not an independence guarantee|
|allowed_workers|WorkerRange|yes|event/control only|min>=1,max<=30; fixed singleton when numerically worker-sensitive|permission range is not actual concurrency|
|requested_workers|uint[1,30]|yes|event/control only|within allowed range; actual launch count recorded in events|not a command to always run30|
|memory_policy|MemoryPolicy|yes|event/control only|reserve>=8GiB, RSS safety factor>=1.5, workload estimate/measurement required before launch|admission is not a hard quota or no-OOM proof|
|numerical_contract_ref|ArtifactRef<NumericalContract>|yes|scientific projection only|must equal scientific plan ref; never omit numerical thread/batch/reduction|envelope is not wholly non-scientific|
|isolation_policy|IsolationPolicy|yes|event/control only|explicit mode and source-bound scope; no silent fallback|ordinary process/generalization trusted callbacks not OS isolation|
|gpu_policy|GpuPolicy|yes|scientific projection only|normal one training process if used, verified device contract in numerical/runtime inputs|hardware detection is not execution access|
|failure_policy|FailurePolicy|yes|event/control only|owner/cleanup/log scope explicit; no signals to other runs|no universal descendant cleanup or authenticity claim|

### ExecutionEvent — `shadow-zoo-execution-event-v2`

所有: T08-W02。closed object。

|field|型|必須|identityへの寄与|受理条件|非保証|
|---|---|---|---|---|---|
|schema_version|literal|yes|event/control only|exact listed version|event not a scientific receipt|
|event_id|UUID string|yes|event/control only|fresh event identity|not trusted timestamp/signature|
|invocation_id|UUID string|yes|event/control only|same invocation grouping|not scientific run identity|
|sequence|uint|yes|event/control only|monotone within invocation; predecessor earlier|no inferred events for old failures|
|phase|enum preplan/planned|yes|execution observation only|preplan never invents or promotes incomplete scientific plan; planned requires verified plan/envelope/task roster|a started/preplan event does not establish successful preparation or runtime audit|
|event_type|enum started/plan_published/task_started/task_reused/task_published/completed/failed/interrupted/resumed|yes|event/control only|terminal success/failure/interruption in finally where process permits|hard kill may leave no terminal event; show unknown|
|scientific_plan_ref|ArtifactRef<ScientificManifest>\|null|yes|event/control only|nonnull iff phase=planned; preplan null with exact missing reason, no intermediate plan promoted|event is not an extra scientific dependency|
|execution_envelope_ref|ArtifactRef<ExecutionEnvelope>\|null|yes|event/control only|planned requires verified envelope; preplan may be null until its successful validation/publication, with exact reason|no actual measurement inferred from config|
|scientific_receipt_refs|list[ArtifactRef<ScientificReceipt>]|yes|event/control only|preplan empty; planned references only completed/reused tasks and aligns exact keys with task_accounting|event points to science, never the reverse|
|previous_event_ref|ArtifactRef\|null|yes|event/control only|earlier event only, null first|no cycles or mutable event overwrite|
|resumes_event_ref|ArtifactRef\|null|yes|event/control only|earlier invocation event if known, else null+reason|do not invent old start/resume history|
|stage|S\|null|yes|event/control only|workflow stage if known|no fake completed stage|
|role|S\|null|yes|event/control only|registered role if known|no truth/secret IDs in public event projection|
|utc_time|UTC ISO8601 string|yes|event/control only|observed wall clock, not time authority|clock is not external custody proof|
|task_accounting|TaskAccounting\|null|yes|event/control only|planned partitions fixed post-plan bound TaskKey roster; full keys bind plan_sha256 after manifest publication, never referenced back by manifest; preplan null with reason|logical tasks are not internal fit event counts|
|observations|Observations|yes|event/control only|actual measurements with explicit scope/null reasons|requested threads not measured threads; RSS SELF not all descendants|
|error_type|S\|null|yes|event/control only|exception type only, preserve original exception if event write fails|no secret raw exception message in public projection|
|private_diagnostic_ref|ArtifactRef\|null|yes|event/control only|private redacted/log provenance reference if present|not public release permission|
|missing_reasons|map[S,S]|yes|event/control only|exact keys for required-null fields and unobserved values|unknown is not success|

### ReadOnlyExport — `shadow-zoo-run-export-v2`

所有: T01/T08。closed object。

|field|型|必須|identityへの寄与|受理条件|非保証|
|---|---|---|---|---|---|
|schema_version|literal|yes|event/control only|exact export version; never active run schema|not v2 execution evidence|
|mode|literal read_only_evidence_export|yes|event/control only|new artifact/root only|never old run overwrite/resume adoption|
|origin_format|S|yes|event/control only|exact known old task/profile plus artifact_root_only policy; old plan.external_sources must be empty; unknown external/source ref positions reject with reason/next condition, never follow host paths|do not rename its receipt scientific|
|origins|nonempty list[OriginCapture]|yes|new export identity; old scientific bytes unchanged|unique origin_id/nonoverlapping captured_prefix; copy exact-byte closure only from closed-profile run-root Ref positions; nonempty legacy external_sources unsupported and refused, never infer a root from ref shape|copy custody and local hashes do not authenticate original authorship or independent expected-anchor holder|
|origin_seal_refs|nonempty list[OriginSealRef]|yes|event/control only|original Ref retained verbatim; origin_id selects only its captured origin subtree; verify all transitive old refs against that same base without mutation|local-only seals not externally held by assertion|
|expected_anchor_status|enum external_expected_verified/local_only/not_provided|yes|event/control only|aggregate weakest status of origins (external_expected_verified > local_only > not_provided); every origin keeps its actual status/evidence, never promote copy to authority|not a signature or independence proof|
|projection_rule_ref|ArtifactRef|yes|event/control only|declared analytical projection rules|dropping v1 timing does not preserve old seal hash|
|missing_contracts|list[MissingContract]|yes|event/control only|actual missing runtime/RNG/role/order/authority fields with reasons|no invented measured history|
|derived_view_ref|ArtifactRef|yes|event/control only|new derived report/view only|not regenerated outputs or method fidelity|

### 下位のclosed object型

次の各memberもすべて必須。identity寄与は親fieldと同じで、ExecutionEnvelopeではNumericalContractへ射影した参照だけが科学identityへ入る。
各memberに共通の非保証は、宣言/bytes整合から作者・物理的独立性・計算正当性・測定成功・privacy/性能を認定しないことである。

#### PythonRuntime

|field|型|必須|identityへの寄与|非保証|
|---|---|---|---|---|
|implementation|S|yes|親fieldを継承（数値射影は科学、event観測は非科学）|宣言/bytes整合のみ。上記共通の非保証を継承|
|version|S|yes|親fieldを継承（数値射影は科学、event観測は非科学）|宣言/bytes整合のみ。上記共通の非保証を継承|
|abi_tag|S|yes|親fieldを継承（数値射影は科学、event観測は非科学）|宣言/bytes整合のみ。上記共通の非保証を継承|
|byteorder|enum little/big|yes|親fieldを継承（数値射影は科学、event観測は非科学）|宣言/bytes整合のみ。上記共通の非保証を継承|
|interpreter_ref|ArtifactRef|yes|親fieldを継承（数値射影は科学、event観測は非科学）|宣言/bytes整合のみ。上記共通の非保証を継承|

#### ModuleBinding

|field|型|必須|identityへの寄与|非保証|
|---|---|---|---|---|
|logical_module|S|yes|親fieldを継承（数値射影は科学、event観測は非科学）|宣言/bytes整合のみ。上記共通の非保証を継承|
|relative_path|S|yes|親fieldを継承（数値射影は科学、event観測は非科学）|宣言/bytes整合のみ。上記共通の非保証を継承|
|sha256|hex64|yes|親fieldを継承（数値射影は科学、event観測は非科学）|宣言/bytes整合のみ。上記共通の非保証を継承|
|bytes|uint|yes|親fieldを継承（数値射影は科学、event観測は非科学）|宣言/bytes整合のみ。上記共通の非保証を継承|
|kind|enum python/native_extension|yes|親fieldを継承（数値射影は科学、event観測は非科学）|宣言/bytes整合のみ。上記共通の非保証を継承|

#### AssetBinding

|field|型|必須|identityへの寄与|非保証|
|---|---|---|---|---|
|logical_id|S|yes|親fieldを継承（数値射影は科学、event観測は非科学）|宣言/bytes整合のみ。上記共通の非保証を継承|
|relative_path|S|yes|親fieldを継承（数値射影は科学、event観測は非科学）|宣言/bytes整合のみ。上記共通の非保証を継承|
|sha256|hex64|yes|親fieldを継承（数値射影は科学、event観測は非科学）|宣言/bytes整合のみ。上記共通の非保証を継承|
|bytes|uint|yes|親fieldを継承（数値射影は科学、event観測は非科学）|宣言/bytes整合のみ。上記共通の非保証を継承|
|media_type|S|yes|親fieldを継承（数値射影は科学、event観測は非科学）|宣言/bytes整合のみ。上記共通の非保証を継承|
|visibility|enum private/public|yes|親fieldを継承（数値射影は科学、event観測は非科学）|宣言/bytes整合のみ。上記共通の非保証を継承|

#### DependencyBinding

|field|型|必須|identityへの寄与|非保証|
|---|---|---|---|---|
|distribution|S|yes|親fieldを継承（数値射影は科学、event観測は非科学）|宣言/bytes整合のみ。上記共通の非保証を継承|
|version|S|yes|親fieldを継承（数値射影は科学、event観測は非科学）|宣言/bytes整合のみ。上記共通の非保証を継承|
|wheel_ref|ArtifactRef|yes|親fieldを継承（数値射影は科学、event観測は非科学）|宣言/bytes整合のみ。上記共通の非保証を継承|
|native_refs|list[ArtifactRef]|yes|親fieldを継承（数値射影は科学、event観測は非科学）|宣言/bytes整合のみ。上記共通の非保証を継承|

#### FactoryBinding

|field|型|必須|identityへの寄与|非保証|
|---|---|---|---|---|
|factory_id|S|yes|親fieldを継承（数値射影は科学、event観測は非科学）|宣言/bytes整合のみ。上記共通の非保証を継承|
|module|S|yes|親fieldを継承（数値射影は科学、event観測は非科学）|宣言/bytes整合のみ。上記共通の非保証を継承|
|qualname|S|yes|親fieldを継承（数値射影は科学、event観測は非科学）|宣言/bytes整合のみ。上記共通の非保証を継承|
|params_ref|ArtifactRef|yes|親fieldを継承（数値射影は科学、event観測は非科学）|宣言/bytes整合のみ。上記共通の非保証を継承|
|asset_refs|list[ArtifactRef]|yes|親fieldを継承（数値射影は科学、event観測は非科学）|宣言/bytes整合のみ。上記共通の非保証を継承|
|source_refs|list[ArtifactRef]|yes|親fieldを継承（数値射影は科学、event観測は非科学）|宣言/bytes整合のみ。上記共通の非保証を継承|
|allowed_stages|list[S]|yes|親fieldを継承（数値射影は科学、event観測は非科学）|宣言/bytes整合のみ。上記共通の非保証を継承|

#### OriginRule

|field|型|必須|identityへの寄与|非保証|
|---|---|---|---|---|
|logical_root|S|yes|親fieldを継承（数値射影は科学、event観測は非科学）|宣言/bytes整合のみ。上記共通の非保証を継承|
|module_prefix|S|yes|親fieldを継承（数値射影は科学、event観測は非科学）|宣言/bytes整合のみ。上記共通の非保証を継承|
|layout_ref|ArtifactRef|yes|親fieldを継承（数値射影は科学、event観測は非科学）|宣言/bytes整合のみ。上記共通の非保証を継承|

#### RngScheme

|field|型|必須|identityへの寄与|非保証|
|---|---|---|---|---|
|algorithm|S|yes|親fieldを継承（数値射影は科学、event観測は非科学）|宣言/bytes整合のみ。上記共通の非保証を継承|
|algorithm_version|S|yes|親fieldを継承（数値射影は科学、event観測は非科学）|宣言/bytes整合のみ。上記共通の非保証を継承|
|state_bits|uint>0|yes|親fieldを継承（数値射影は科学、event観測は非科学）|宣言/bytes整合のみ。上記共通の非保証を継承|
|backend_conversion_ref|ArtifactRef|yes|親fieldを継承（数値射影は科学、event観測は非科学）|宣言/bytes整合のみ。上記共通の非保証を継承|

#### SeedBinding

|field|型|必須|identityへの寄与|非保証|
|---|---|---|---|---|
|role|enum partition/query_order/generator_fit/sample/attack_fit/selection/calibration/resampling/optimizer|yes|親fieldを継承（数値射影は科学、event観測は非科学）|宣言/bytes整合のみ。上記共通の非保証を継承|
|unit_key|S|yes|親fieldを継承（数値射影は科学、event観測は非科学）|宣言/bytes整合のみ。上記共通の非保証を継承|
|crn_group|S\|null|yes|親fieldを継承（数値射影は科学、event観測は非科学）|宣言/bytes整合のみ。上記共通の非保証を継承|
|seed_or_state_ref|uint\|ArtifactRef|yes|親fieldを継承（数値射影は科学、event観測は非科学）|宣言/bytes整合のみ。上記共通の非保証を継承|

#### BatchContract

|field|型|必須|identityへの寄与|非保証|
|---|---|---|---|---|
|mode|enum fixed/unused|yes|親fieldを継承（数値射影は科学、event観測は非科学）|宣言/bytes整合のみ。上記共通の非保証を継承|
|size|uint>0\|null|yes|親fieldを継承（数値射影は科学、event観測は非科学）|宣言/bytes整合のみ。上記共通の非保証を継承|
|unused_reason|S\|null|yes|親fieldを継承（数値射影は科学、event観測は非科学）|宣言/bytes整合のみ。上記共通の非保証を継承|

#### ReductionContract

|field|型|必須|identityへの寄与|非保証|
|---|---|---|---|---|
|policy|enum serial/fixed_task_order/method_declared|yes|親fieldを継承（数値射影は科学、event観測は非科学）|宣言/bytes整合のみ。上記共通の非保証を継承|
|spec_ref|ArtifactRef|yes|親fieldを継承（数値射影は科学、event観測は非科学）|宣言/bytes整合のみ。上記共通の非保証を継承|

#### ParallelNumerics

|field|型|必須|identityへの寄与|非保証|
|---|---|---|---|---|
|worker_sensitive|bool|yes|親fieldを継承（数値射影は科学、event観測は非科学）|宣言/bytes整合のみ。上記共通の非保証を継承|
|bound_workers|uint[1,30]\|null|yes|親fieldを継承（数値射影は科学、event観測は非科学）|宣言/bytes整合のみ。上記共通の非保証を継承|
|reason|S|yes|親fieldを継承（数値射影は科学、event観測は非科学）|宣言/bytes整合のみ。上記共通の非保証を継承|

#### ReproductionRule

|field|型|必須|identityへの寄与|非保証|
|---|---|---|---|---|
|mode|enum byte_exact/value_exact/tolerance|yes|親fieldを継承（数値射影は科学、event観測は非科学）|宣言/bytes整合のみ。上記共通の非保証を継承|
|comparator_spec_ref|ArtifactRef\|null|yes|親fieldを継承（数値射影は科学、event観測は非科学）|宣言/bytes整合のみ。上記共通の非保証を継承|
|not_applicable_reason|S\|null|yes|親fieldを継承（数値射影は科学、event観測は非科学）|宣言/bytes整合のみ。上記共通の非保証を継承|

#### WorkerRange

|field|型|必須|identityへの寄与|非保証|
|---|---|---|---|---|
|minimum|uint[1,30]|yes|親fieldを継承（数値射影は科学、event観測は非科学）|宣言/bytes整合のみ。上記共通の非保証を継承|
|maximum|uint[1,30]|yes|親fieldを継承（数値射影は科学、event観測は非科学）|宣言/bytes整合のみ。上記共通の非保証を継承|

#### MemoryPolicy

|field|型|必須|identityへの寄与|非保証|
|---|---|---|---|---|
|reserve_gib|finite number>=8|yes|親fieldを継承（数値射影は科学、event観測は非科学）|宣言/bytes整合のみ。上記共通の非保証を継承|
|rss_safety_factor|finite number>=1.5|yes|親fieldを継承（数値射影は科学、event観測は非科学）|宣言/bytes整合のみ。上記共通の非保証を継承|
|estimate_ref|ArtifactRef|yes|親fieldを継承（数値射影は科学、event観測は非科学）|宣言/bytes整合のみ。上記共通の非保証を継承|
|measurement_scope|S|yes|親fieldを継承（数値射影は科学、event観測は非科学）|宣言/bytes整合のみ。上記共通の非保証を継承|

#### IsolationPolicy

|field|型|必須|identityへの寄与|非保証|
|---|---|---|---|---|
|mode|enum none/bubblewrap|yes|親fieldを継承（数値射影は科学、event観測は非科学）|宣言/bytes整合のみ。上記共通の非保証を継承|
|scope_ref|ArtifactRef|yes|親fieldを継承（数値射影は科学、event観測は非科学）|宣言/bytes整合のみ。上記共通の非保証を継承|
|required|bool|yes|親fieldを継承（数値射影は科学、event観測は非科学）|宣言/bytes整合のみ。上記共通の非保証を継承|

#### GpuPolicy

|field|型|必須|identityへの寄与|非保証|
|---|---|---|---|---|
|used|bool|yes|親fieldを継承（数値射影は科学、event観測は非科学）|宣言/bytes整合のみ。上記共通の非保証を継承|
|maximum_training_processes|literal1|yes|親fieldを継承（数値射影は科学、event観測は非科学）|宣言/bytes整合のみ。上記共通の非保証を継承|
|device_contract_ref|ArtifactRef\|null|yes|親fieldを継承（数値射影は科学、event観測は非科学）|宣言/bytes整合のみ。上記共通の非保証を継承|
|not_applicable_reason|S\|null|yes|親fieldを継承（数値射影は科学、event観測は非科学）|宣言/bytes整合のみ。上記共通の非保証を継承|

#### FailurePolicy

|field|型|必須|identityへの寄与|非保証|
|---|---|---|---|---|
|cleanup_scope|S|yes|親fieldを継承（数値射影は科学、event観測は非科学）|宣言/bytes整合のみ。上記共通の非保証を継承|
|owner_contract_ref|ArtifactRef|yes|親fieldを継承（数値射影は科学、event観測は非科学）|宣言/bytes整合のみ。上記共通の非保証を継承|
|private_log_policy_ref|ArtifactRef|yes|親fieldを継承（数値射影は科学、event観測は非科学）|宣言/bytes整合のみ。上記共通の非保証を継承|

#### TaskAccounting

|field|型|必須|identityへの寄与|非保証|
|---|---|---|---|---|
|roster_ref|ArtifactRef|yes|親fieldを継承（数値射影は科学、event観測は非科学）|宣言/bytes整合のみ。上記共通の非保証を継承|
|reused|list[TaskKey]|yes|親fieldを継承（数値射影は科学、event観測は非科学）|宣言/bytes整合のみ。上記共通の非保証を継承|
|new_complete|list[TaskKey]|yes|親fieldを継承（数値射影は科学、event観測は非科学）|宣言/bytes整合のみ。上記共通の非保証を継承|
|incomplete|list[TaskKey]|yes|親fieldを継承（数値射影は科学、event観測は非科学）|宣言/bytes整合のみ。上記共通の非保証を継承|

#### Observations

|field|型|必須|identityへの寄与|非保証|
|---|---|---|---|---|
|wall_seconds|finite number>=0\|null|yes|親fieldを継承（数値射影は科学、event観測は非科学）|宣言/bytes整合のみ。上記共通の非保証を継承|
|cpu_seconds|finite number>=0\|null|yes|親fieldを継承（数値射影は科学、event観測は非科学）|宣言/bytes整合のみ。上記共通の非保証を継承|
|peak_rss_bytes|uint\|null|yes|親fieldを継承（数値射影は科学、event観測は非科学）|宣言/bytes整合のみ。上記共通の非保証を継承|
|rss_scope|S|yes|親fieldを継承（数値射影は科学、event観測は非科学）|宣言/bytes整合のみ。上記共通の非保証を継承|
|effective_workers|uint[0,30]\|null|yes|親fieldを継承（数値射影は科学、event観測は非科学）|宣言/bytes整合のみ。上記共通の非保証を継承|
|requested_threads|uint>=1\|null|yes|親fieldを継承（数値射影は科学、event観測は非科学）|宣言/bytes整合のみ。上記共通の非保証を継承|
|observed_threads|uint\|null|yes|親fieldを継承（数値射影は科学、event観測は非科学）|宣言/bytes整合のみ。上記共通の非保証を継承|
|observed_descendant_threads|uint\|null|yes|親fieldを継承（数値射影は科学、event観測は非科学）|宣言/bytes整合のみ。上記共通の非保証を継承|
|minimum_available_bytes|uint\|null|yes|親fieldを継承（数値射影は科学、event観測は非科学）|宣言/bytes整合のみ。上記共通の非保証を継承|
|maximum_observed_poll_gap_seconds|finite number>=0\|null|yes|親fieldを継承（数値射影は科学、event観測は非科学）|宣言/bytes整合のみ。上記共通の非保証を継承|
|host_observation_ref|ArtifactRef\|null|yes|親fieldを継承（数値射影は科学、event観測は非科学）|宣言/bytes整合のみ。上記共通の非保証を継承|
|missing_reasons|map[S,S]|yes|親fieldを継承（数値射影は科学、event観測は非科学）|宣言/bytes整合のみ。上記共通の非保証を継承|

#### MissingContract

|field|型|必須|identityへの寄与|非保証|
|---|---|---|---|---|
|contract|S|yes|親fieldを継承（数値射影は科学、event観測は非科学）|宣言/bytes整合のみ。上記共通の非保証を継承|
|reason|S|yes|親fieldを継承（数値射影は科学、event観測は非科学）|宣言/bytes整合のみ。上記共通の非保証を継承|
|next_condition|S|yes|親fieldを継承（数値射影は科学、event観測は非科学）|宣言/bytes整合のみ。上記共通の非保証を継承|

#### OriginSealRef

|field|型|必須|identityへの寄与|非保証|
|---|---|---|---|---|
|origin_id|S in origins|yes|親fieldを継承（数値射影は科学、event観測は非科学）|宣言/bytes整合のみ。上記共通の非保証を継承|
|original|ArtifactRef with exact original path/hash/bytes; scoped to that origin captured_prefix|yes|親fieldを継承（数値射影は科学、event観測は非科学）|宣言/bytes整合のみ。上記共通の非保証を継承|

#### OriginCapture

|field|型|必須|identityへの寄与|非保証|
|---|---|---|---|---|
|origin_id|S unique in export|yes|親fieldを継承（数値射影は科学、event観測は非科学）|宣言/bytes整合のみ。上記共通の非保証を継承|
|captured_prefix|S normalized nonempty relative directory inside new export root; prefixes nonoverlapping|yes|親fieldを継承（数値射影は科学、event観測は非科学）|宣言/bytes整合のみ。上記共通の非保証を継承|
|files|nonempty list[ArtifactRef] exact unique-path transitive closure of declared run-root slots only; path scoped to captured_prefix; external_sources must be empty|yes|親fieldを継承（数値射影は科学、event観測は非科学）|宣言/bytes整合のみ。上記共通の非保証を継承|
|expected_anchor_status|enum external_expected_verified/local_only/not_provided|yes|親fieldを継承（数値射影は科学、event観測は非科学）|宣言/bytes整合のみ。上記共通の非保証を継承|
|custody_evidence_ref|ArtifactRef\|null resolved against new export root|yes|親fieldを継承（数値射影は科学、event観測は非科学）|宣言/bytes整合のみ。上記共通の非保証を継承|
|not_provided_reason|S\|null required iff custody evidence missing|yes|親fieldを継承（数値射影は科学、event観測は非科学）|宣言/bytes整合のみ。上記共通の非保証を継承|


### 提案task configの全field

次の五つは未実装の新config schemaである。旧validatorのfield集合を変更しない。
既存fieldの意味・下位objectはsource-boundな元validatorを保持し、新しい四fieldを追加する。
新configでは旧optional executionを受理せずexecution_envelopeを必須とする。group-v3のgroup_uncertaintyは明示opt-inの任意fieldとして保持する。
optional fieldは不在ならその機能を使わず、nullや暗黙defaultへ変換しない。下位の既存型を新たに実装済みと主張しない。

#### shadow-zoo-mia-v2

|field|型|必須|identityへの寄与|非保証|
|---|---|---|---|---|
|schema_version|literal listed full version|yes|scientific config/context|schema/declared ref consistency only; execution, privacy, actual independence and numerical fidelity unestablished|
|task|literal release_mia_row/release_aia_row/release_mia_group/release_aia_group matching profile|yes|scientific config/context|schema/declared ref consistency only; execution, privacy, actual independence and numerical fidelity unestablished|
|dataset|closed {adapter:S, params:adapter-specific object}|yes|scientific config/context|schema/declared ref consistency only; execution, privacy, actual independence and numerical fidelity unestablished|
|generator|closed {adapter:S, params:adapter-specific object, outputs:list[S]}|yes|scientific config/context|schema/declared ref consistency only; execution, privacy, actual independence and numerical fidelity unestablished|
|attack|closed {adapter:S, params:adapter-specific object, outputs:list[S]}|yes|scientific config/context|schema/declared ref consistency only; execution, privacy, actual independence and numerical fidelity unestablished|
|member_count|uint>=2|yes|scientific config/context|schema/declared ref consistency only; execution, privacy, actual independence and numerical fidelity unestablished|
|background_count|uint>=2|yes|scientific config/context|schema/declared ref consistency only; execution, privacy, actual independence and numerical fidelity unestablished|
|fold_counts|closed {fit:uint>=1, calibration:uint>=1, evaluation:uint>=1}|yes|scientific config/context|schema/declared ref consistency only; execution, privacy, actual independence and numerical fidelity unestablished|
|partition_seed|uint|yes|scientific config/context|schema/declared ref consistency only; execution, privacy, actual independence and numerical fidelity unestablished|
|processing_seed|uint|yes|scientific config/context|schema/declared ref consistency only; execution, privacy, actual independence and numerical fidelity unestablished|
|baseline|S in attack.outputs|yes|scientific config/context|schema/declared ref consistency only; execution, privacy, actual independence and numerical fidelity unestablished|
|rare|null or closed {column:S, equals:finite JSON value}|yes|scientific config/context|schema/declared ref consistency only; execution, privacy, actual independence and numerical fidelity unestablished|
|target_fpr|finite number (0,1)|yes|scientific config/context|schema/declared ref consistency only; execution, privacy, actual independence and numerical fidelity unestablished|
|record_schema|literal shadow-zoo-run-record-v2|yes|scientific config/context|schema/declared ref consistency only; execution, privacy, actual independence and numerical fidelity unestablished|
|runtime_manifest|ArtifactRef<RuntimeManifest>|yes|scientific config/context|schema/declared ref consistency only; execution, privacy, actual independence and numerical fidelity unestablished|
|rng_contract|ArtifactRef<RngContract>|yes|scientific config/context|schema/declared ref consistency only; execution, privacy, actual independence and numerical fidelity unestablished|
|execution_envelope|ExecutionEnvelope|yes|validated scientific config projection; envelope only numerical_contract_ref goes into science|schema/declared ref consistency only; execution, privacy, actual independence and numerical fidelity unestablished|

#### shadow-zoo-aia-v2

|field|型|必須|identityへの寄与|非保証|
|---|---|---|---|---|
|schema_version|literal listed full version|yes|scientific config/context|schema/declared ref consistency only; execution, privacy, actual independence and numerical fidelity unestablished|
|task|literal release_mia_row/release_aia_row/release_mia_group/release_aia_group matching profile|yes|scientific config/context|schema/declared ref consistency only; execution, privacy, actual independence and numerical fidelity unestablished|
|dataset|closed {adapter:S, params:adapter-specific object}|yes|scientific config/context|schema/declared ref consistency only; execution, privacy, actual independence and numerical fidelity unestablished|
|generator|closed {adapter:S, params:adapter-specific object, outputs:list[S]}|yes|scientific config/context|schema/declared ref consistency only; execution, privacy, actual independence and numerical fidelity unestablished|
|attack|closed {adapter:S, params:adapter-specific object, outputs:list[S]}|yes|scientific config/context|schema/declared ref consistency only; execution, privacy, actual independence and numerical fidelity unestablished|
|member_count|uint>=2|yes|scientific config/context|schema/declared ref consistency only; execution, privacy, actual independence and numerical fidelity unestablished|
|background_count|uint>=2|yes|scientific config/context|schema/declared ref consistency only; execution, privacy, actual independence and numerical fidelity unestablished|
|fold_counts|closed {fit:uint>=1, calibration:uint>=1, evaluation:uint>=1}|yes|scientific config/context|schema/declared ref consistency only; execution, privacy, actual independence and numerical fidelity unestablished|
|partition_seed|uint|yes|scientific config/context|schema/declared ref consistency only; execution, privacy, actual independence and numerical fidelity unestablished|
|processing_seed|uint|yes|scientific config/context|schema/declared ref consistency only; execution, privacy, actual independence and numerical fidelity unestablished|
|baseline|S in attack.outputs|yes|scientific config/context|schema/declared ref consistency only; execution, privacy, actual independence and numerical fidelity unestablished|
|rare|null or closed {column:S, equals:finite JSON value}|yes|scientific config/context|schema/declared ref consistency only; execution, privacy, actual independence and numerical fidelity unestablished|
|attribute|existing closed AttributeTask {target:S, known_columns:list[S]}|yes|scientific config/context|schema/declared ref consistency only; execution, privacy, actual independence and numerical fidelity unestablished|
|background_source|enum episode/separate|yes|scientific config/context|schema/declared ref consistency only; execution, privacy, actual independence and numerical fidelity unestablished|
|record_schema|literal shadow-zoo-run-record-v2|yes|scientific config/context|schema/declared ref consistency only; execution, privacy, actual independence and numerical fidelity unestablished|
|runtime_manifest|ArtifactRef<RuntimeManifest>|yes|scientific config/context|schema/declared ref consistency only; execution, privacy, actual independence and numerical fidelity unestablished|
|rng_contract|ArtifactRef<RngContract>|yes|scientific config/context|schema/declared ref consistency only; execution, privacy, actual independence and numerical fidelity unestablished|
|execution_envelope|ExecutionEnvelope|yes|validated scientific config projection; envelope only numerical_contract_ref goes into science|schema/declared ref consistency only; execution, privacy, actual independence and numerical fidelity unestablished|

#### shadow-zoo-mia-group-v3

|field|型|必須|identityへの寄与|非保証|
|---|---|---|---|---|
|schema_version|literal listed full version|yes|scientific config/context|schema/declared ref consistency only; execution, privacy, actual independence and numerical fidelity unestablished|
|task|literal release_mia_row/release_aia_row/release_mia_group/release_aia_group matching profile|yes|scientific config/context|schema/declared ref consistency only; execution, privacy, actual independence and numerical fidelity unestablished|
|dataset|closed {adapter:S, params:adapter-specific object}|yes|scientific config/context|schema/declared ref consistency only; execution, privacy, actual independence and numerical fidelity unestablished|
|generator|closed {adapter:S, params:adapter-specific object, outputs:list[S]}|yes|scientific config/context|schema/declared ref consistency only; execution, privacy, actual independence and numerical fidelity unestablished|
|attack|closed {adapter:S, params:adapter-specific object, outputs:list[S]}|yes|scientific config/context|schema/declared ref consistency only; execution, privacy, actual independence and numerical fidelity unestablished|
|member_count|uint>=2|yes|scientific config/context|schema/declared ref consistency only; execution, privacy, actual independence and numerical fidelity unestablished|
|background_count|uint>=2|yes|scientific config/context|schema/declared ref consistency only; execution, privacy, actual independence and numerical fidelity unestablished|
|fold_counts|closed {fit:uint>=1, calibration:uint>=1, evaluation:uint>=1}|yes|scientific config/context|schema/declared ref consistency only; execution, privacy, actual independence and numerical fidelity unestablished|
|partition_seed|uint|yes|scientific config/context|schema/declared ref consistency only; execution, privacy, actual independence and numerical fidelity unestablished|
|processing_seed|uint|yes|scientific config/context|schema/declared ref consistency only; execution, privacy, actual independence and numerical fidelity unestablished|
|baseline|S in attack.outputs|yes|scientific config/context|schema/declared ref consistency only; execution, privacy, actual independence and numerical fidelity unestablished|
|rare|null or closed {column:S, equals:finite JSON value}|yes|scientific config/context|schema/declared ref consistency only; execution, privacy, actual independence and numerical fidelity unestablished|
|target_fpr|finite number (0,1)|yes|scientific config/context|schema/declared ref consistency only; execution, privacy, actual independence and numerical fidelity unestablished|
|group|existing closed {aggregation:enum mean/max (MIA) or mean (AIA), rare_aggregation:enum any/all}|yes|scientific config/context|schema/declared ref consistency only; execution, privacy, actual independence and numerical fidelity unestablished|
|group_protocol|existing GroupProtocolV2 closed object; exact current source validator reference|yes|scientific config/context|schema/declared ref consistency only; execution, privacy, actual independence and numerical fidelity unestablished|
|group_audit|existing source-bound audit object; exact group_protocol.validate_setting reference|yes|scientific config/context|schema/declared ref consistency only; execution, privacy, actual independence and numerical fidelity unestablished|
|allocation|closed {max_states:uint>0}|yes|scientific config/context|schema/declared ref consistency only; execution, privacy, actual independence and numerical fidelity unestablished|
|record_schema|literal shadow-zoo-run-record-v2|yes|scientific config/context|schema/declared ref consistency only; execution, privacy, actual independence and numerical fidelity unestablished|
|runtime_manifest|ArtifactRef<RuntimeManifest>|yes|scientific config/context|schema/declared ref consistency only; execution, privacy, actual independence and numerical fidelity unestablished|
|rng_contract|ArtifactRef<RngContract>|yes|scientific config/context|schema/declared ref consistency only; execution, privacy, actual independence and numerical fidelity unestablished|
|execution_envelope|ExecutionEnvelope|yes|validated scientific config projection; envelope only numerical_contract_ref goes into science|schema/declared ref consistency only; execution, privacy, actual independence and numerical fidelity unestablished|
|group_uncertainty|existing closed group-uncertainty-v2 object; exact current source validator reference|no|scientific opt-in if present; absence is explicit no opt-in|schema consistency does not establish valid statistical coverage or independence|

#### shadow-zoo-aia-group-v3

|field|型|必須|identityへの寄与|非保証|
|---|---|---|---|---|
|schema_version|literal listed full version|yes|scientific config/context|schema/declared ref consistency only; execution, privacy, actual independence and numerical fidelity unestablished|
|task|literal release_mia_row/release_aia_row/release_mia_group/release_aia_group matching profile|yes|scientific config/context|schema/declared ref consistency only; execution, privacy, actual independence and numerical fidelity unestablished|
|dataset|closed {adapter:S, params:adapter-specific object}|yes|scientific config/context|schema/declared ref consistency only; execution, privacy, actual independence and numerical fidelity unestablished|
|generator|closed {adapter:S, params:adapter-specific object, outputs:list[S]}|yes|scientific config/context|schema/declared ref consistency only; execution, privacy, actual independence and numerical fidelity unestablished|
|attack|closed {adapter:S, params:adapter-specific object, outputs:list[S]}|yes|scientific config/context|schema/declared ref consistency only; execution, privacy, actual independence and numerical fidelity unestablished|
|member_count|uint>=2|yes|scientific config/context|schema/declared ref consistency only; execution, privacy, actual independence and numerical fidelity unestablished|
|background_count|uint>=2|yes|scientific config/context|schema/declared ref consistency only; execution, privacy, actual independence and numerical fidelity unestablished|
|fold_counts|closed {fit:uint>=1, calibration:uint>=1, evaluation:uint>=1}|yes|scientific config/context|schema/declared ref consistency only; execution, privacy, actual independence and numerical fidelity unestablished|
|partition_seed|uint|yes|scientific config/context|schema/declared ref consistency only; execution, privacy, actual independence and numerical fidelity unestablished|
|processing_seed|uint|yes|scientific config/context|schema/declared ref consistency only; execution, privacy, actual independence and numerical fidelity unestablished|
|baseline|S in attack.outputs|yes|scientific config/context|schema/declared ref consistency only; execution, privacy, actual independence and numerical fidelity unestablished|
|rare|null or closed {column:S, equals:finite JSON value}|yes|scientific config/context|schema/declared ref consistency only; execution, privacy, actual independence and numerical fidelity unestablished|
|attribute|existing closed AttributeTask {target:S, known_columns:list[S]}|yes|scientific config/context|schema/declared ref consistency only; execution, privacy, actual independence and numerical fidelity unestablished|
|background_source|enum episode/separate|yes|scientific config/context|schema/declared ref consistency only; execution, privacy, actual independence and numerical fidelity unestablished|
|group|existing closed {aggregation:enum mean/max (MIA) or mean (AIA), rare_aggregation:enum any/all}|yes|scientific config/context|schema/declared ref consistency only; execution, privacy, actual independence and numerical fidelity unestablished|
|group_protocol|existing GroupProtocolV2 closed object; exact current source validator reference|yes|scientific config/context|schema/declared ref consistency only; execution, privacy, actual independence and numerical fidelity unestablished|
|group_audit|existing source-bound audit object; exact group_protocol.validate_setting reference|yes|scientific config/context|schema/declared ref consistency only; execution, privacy, actual independence and numerical fidelity unestablished|
|allocation|closed {max_states:uint>0}|yes|scientific config/context|schema/declared ref consistency only; execution, privacy, actual independence and numerical fidelity unestablished|
|record_schema|literal shadow-zoo-run-record-v2|yes|scientific config/context|schema/declared ref consistency only; execution, privacy, actual independence and numerical fidelity unestablished|
|runtime_manifest|ArtifactRef<RuntimeManifest>|yes|scientific config/context|schema/declared ref consistency only; execution, privacy, actual independence and numerical fidelity unestablished|
|rng_contract|ArtifactRef<RngContract>|yes|scientific config/context|schema/declared ref consistency only; execution, privacy, actual independence and numerical fidelity unestablished|
|execution_envelope|ExecutionEnvelope|yes|validated scientific config projection; envelope only numerical_contract_ref goes into science|schema/declared ref consistency only; execution, privacy, actual independence and numerical fidelity unestablished|
|group_uncertainty|existing closed group-uncertainty-v2 object; exact current source validator reference|no|scientific opt-in if present; absence is explicit no opt-in|schema consistency does not establish valid statistical coverage or independence|

#### shadow-zoo-generalization-v2

|field|型|必須|identityへの寄与|非保証|
|---|---|---|---|---|
|schema_version|literal listed full version|yes|scientific config/context|schema/declared ref consistency only; execution, privacy, actual independence and numerical fidelity unestablished|
|protocol|enum family_known_audit/family_unknown_transfer|yes|scientific config/context|schema/declared ref consistency only; execution, privacy, actual independence and numerical fidelity unestablished|
|worlds|nonempty list[existing closed WorldV1 object]|yes|scientific config/context|schema/declared ref consistency only; execution, privacy, actual independence and numerical fidelity unestablished|
|generators|nonempty map[S,closed {adapter:S,params:adapter-specific object}]|yes|scientific config/context|schema/declared ref consistency only; execution, privacy, actual independence and numerical fidelity unestablished|
|features|nonempty unique list[S] in existing ATTACKS|yes|scientific config/context|schema/declared ref consistency only; execution, privacy, actual independence and numerical fidelity unestablished|
|direct|S in features|yes|scientific config/context|schema/declared ref consistency only; execution, privacy, actual independence and numerical fidelity unestablished|
|learner|existing closed {adapter:S,params:adapter-specific object}|yes|scientific config/context|schema/declared ref consistency only; execution, privacy, actual independence and numerical fidelity unestablished|
|selector|existing closed {adapter:S,params:adapter-specific object}|yes|scientific config/context|schema/declared ref consistency only; execution, privacy, actual independence and numerical fidelity unestablished|
|training_permission|existing closed permission object; fit/selection membership, calibration nonmembership, confirmation []|yes|scientific config/context|schema/declared ref consistency only; execution, privacy, actual independence and numerical fidelity unestablished|
|member_count|uint>=2|yes|scientific config/context|schema/declared ref consistency only; execution, privacy, actual independence and numerical fidelity unestablished|
|background_count|uint>=2|yes|scientific config/context|schema/declared ref consistency only; execution, privacy, actual independence and numerical fidelity unestablished|
|release_count|uint>=2|yes|scientific config/context|schema/declared ref consistency only; execution, privacy, actual independence and numerical fidelity unestablished|
|target_fpr|finite number (0,1)|yes|scientific config/context|schema/declared ref consistency only; execution, privacy, actual independence and numerical fidelity unestablished|
|rare|null or closed {column:S, equals:finite JSON value}|yes|scientific config/context|schema/declared ref consistency only; execution, privacy, actual independence and numerical fidelity unestablished|
|seed|uint|yes|scientific config/context|schema/declared ref consistency only; execution, privacy, actual independence and numerical fidelity unestablished|
|statistics|existing closed seven-field generalization statistics object; exact current source validator reference|yes|scientific config/context|schema/declared ref consistency only; execution, privacy, actual independence and numerical fidelity unestablished|
|record_schema|literal shadow-zoo-run-record-v2|yes|scientific config/context|schema/declared ref consistency only; execution, privacy, actual independence and numerical fidelity unestablished|
|runtime_manifest|ArtifactRef<RuntimeManifest>|yes|scientific config/context|schema/declared ref consistency only; execution, privacy, actual independence and numerical fidelity unestablished|
|rng_contract|ArtifactRef<RngContract>|yes|scientific config/context|schema/declared ref consistency only; execution, privacy, actual independence and numerical fidelity unestablished|
|execution_envelope|ExecutionEnvelope|yes|validated scientific config projection; envelope only numerical_contract_ref goes into science|schema/declared ref consistency only; execution, privacy, actual independence and numerical fidelity unestablished|


### 条件付き必須と意味規則

- Refは実bytesとsizeを照合し、root外path/symlink/不正layout/重複logical moduleを拒否する。private参照をpublic配布へ自動昇格しない。
- RuntimeManifestの依存wheel/資産が欠けた場合、未知のまま完全再構築済みと表示せず停止する。外部backendはfactory/params/assets/stagesを明示し、別algorithmへ置換しない。
- RngSchemeのalgorithm/version/state長/変換規則はT06-W02の実装・固定版監査で値を確定する。schemaの型が決まっても未定schemeを実行しない。
- SeedBinding.mappingには実際に使うroleだけを置く。未使用optimizer等はunused_rolesに理由を置き架空seedを作らない。CRN groupは同一streamの意図した共有を明記するもので独立性証明ではない。異なる論理streamの偶発collisionは拒否し、CRN指定の不一致を暗黙共有へ変えない。
- SeedBinding.crn_groupは共有なしならnull。BatchContractはmode=fixedならsize>0/unused_reason=null、unusedならsize=null/非空理由。
- ParallelNumericsはworker_sensitive=trueならbound_workers>0とsingleton worker許可範囲が一致する。falseならbound_workers=nullとsource-bound理由が必要。
- ReproductionRuleはbyte_exactならcomparator_spec_ref=null/適用不要理由を置く。value_exact/toleranceは比較component、順序、単位、NaN/欠測、絶対/相対許容差を事前固定したcomparator refが必須。
- いずれの比較modeも出力bytes hashは保存する。数値許容差内でも別bytesのreceipt/report hashは異なる。ScientificManifestのcontext一致とresult hash一致と数値比較成功を別欄へ出す。
- WorkerRangeは1<=minimum<=maximum<=30。actual effective_workers=0は全task再利用等で新workerなしというevent観測で、起動許可0workerへ変換しない。
- GPU未使用ならdevice_contract_ref=nullと理由。利用時はnumerical/runtime側にも実device/backendの契約を置き、deviceアクセス/tensor probeの未確認を成功と表示しない。
- Observationsのnullable field（preplanのrequested_threads未確定を含む）はmissing_reasonsへちょうど該当fieldの理由を置く。peak RSSのSELF/worker/子孫scopeや観測gapを明記し、20ms sleepを最大監視間隔保証にしない。
- TaskAccountingは宣言task key rosterをreused/new_complete/incompleteへ重複なく分割する。葉だけ残りreceipt未完ならincomplete。論理task数を内部fit/sample回数と同義にしない。
- lock取得直後のstartedはphase=preplanで記す。scientific_plan_refとtask_accountingはnull、scientific_receipt_refsは空とし、まだ検証・publishしていないenvelopeもnull＋正確な理由にする。stage/role/requested_threadsも不明ならnull＋理由で、失敗configや途中planを架空の科学manifestへしない。
- runtime/RNG/数値/config/input検証と科学manifest publish後にplan_published、phase=plannedへ移る。その後のeventはverified plan/envelopeと固定rosterを必須とし、observations.requested_threadsはNumericalContract.numeric_threadsと一致するnonnull値にする。科学receiptはreused/new_completeの実成果だけを参照する。
- preplanのprepare/manifest/envelope失敗もfailed/interrupted terminal eventをfinallyで残す。成功completedはplannedだけに許す。resumedは旧eventを情報として指せるが、実task再利用はplan/source/input一致検証後だけである。
- eventを書けないhard killは開始のみの未確認として残し、時刻やterminal成功を創作しない。
- 元例外がある場合event書込み失敗で隠さない。秘密値を例外/public eventへ出さず、診断はprivate rootに保持する。cleanupの対象所有者とscopeはT07の契約に従い、他runへsignalを送らない。

## workflow bindingと段階ごとの参照

v2 configの新必須fieldはrecord_schema（literal shadow-zoo-run-record-v2）、runtime_manifest（ArtifactRef<RuntimeManifest>）、rng_contract（ArtifactRef<RngContract>）、execution_envelope（ExecutionEnvelope）である。
数値設定はenvelope.numerical_contract_refから同じRefをScientificManifestへ固定する。worker許可/観測だけを科学config投影から除く。
投影規則はsource-bound closed config schemaの全fieldを「科学/制御」のいずれかへ一度だけ割り当て、未分類keyを拒否する。v1からの値を暗黙移行しない。
新runのplan作成前にruntime/RNG/可視権限と実入力を照合し、unknown/missing/不一致は予測前に停止する。
config.runtime_manifest/rng_contractはScientificManifestの対応Refと同一でなければ拒否する。旧seed fieldは科学configに残し、RngContract.mappingは各実効seedと元field/導出式をsemantic roleへ対応付ける。
runnerのpartition_seed/processing_seed、generalizationのworld.seed・sampleの+2・attack config.seedという現行値と新schemeの関係をT06が明示し、不一致を片方の値で上書きしない。新schemeへ変える場合は新source/new runとして固定する。
科学planがexecution_envelopeの全hashを参照して時刻/worker観測を逆流させる設計にはしない。

|workflow/stage|現行のrole/許可入力|現行成果/保持事項|v2で追加するbinding（未実装）|
|---|---|---|---|
|runner prepare|fit/calibrationはtrain、evaluationはtest、別backgroundがあればそのrole source|計数/ID排他・plan/source/env/adapter・公開query境界|ScientificManifestへ同game/schema/input/数値/runtime/RNGと全task rosterを固定|
|runner generate|各episodeのmember/backgroundとgenerator params/seed|familyごとのreleaseと宣言output順、workerにtruthなし|ScientificReceiptのRoleRef/OutputRecordとruntime/RNGを同planへ照合|
|runner predict|release/background/宣言query列、AIA公開task/schema|query_idsの親付与、shape/finite/domain検査、prediction seal|同じ順序key/入力hashと型域、T05のrecords-output意味対応|
|runner calibrate MIA|fit truthのAUC選択、calibration nonmemberだけのthreshold|family×method、higher、strict >、evaluation truth未開封|predeclared calibration contractとprediction sealを同planへ結びthreshold seal|
|runner calibrate AIA|fit member loss選択、calibration diagnostics|threshold tuningへ変更しない|not_applicable threshold契約を明示したselection/calibration seal|
|runner score|evaluation truthは全predictionとcalibration seal後|metric/support、row/group unitとactual group-v2 opt-in report|ScientificReportへactual outputs/校正/metric/support/claim scope。event逆参照なし|
|generalization prepare|四roleのsource/学習権限と同visible schema|config/sources/environment/adapters、role横断source拒否|新validatorだけ4fieldを必須化し同plan/runtime/RNGをstageへ渡す|
|generalization generator_fit|各role worldのmember、schema、generator.fit seed=w.seed|model、fit_count=1。attackへprivate world/familyを渡さない|既存_task時間分離を保持しScientificReceiptへmodel/input/roleを追加binding|
|generalization sample|同じmodel、release_count、sample seed=w.seed+2|保存modelからsample。fitとsampleを別task|model/seed-role/実release bytesを同plan/RNGへ照合|
|generalization features|全roleのrelease/background/query/schema/fixed feature names|featuresとdescriptor、finite検査|ordered query/feature schemaと可視権限を同receiptへ固定|
|generalization attack_fit single_world/multi_world|fit worldのlabelsだけ。singleは先頭fit world|attack model、training_world_indices|source/feature/model/許可label refs。fit roleをselectionへ混ぜない|
|generalization attack_fit learned_selector|selection worldのlabelsだけ|selector model|selection権限、同じruntime/RNGと明示attack seed mapping|
|generalization predict|calibration/confirmation roleのvisible features/descriptor、固定attack models|direct+3learned arms。confirmation truthなし|4arm予測と順序を同plan/model/sourceへ結び全件seal|
|generalization calibrate|calibration roleの既知nonmemberだけ|unknown protocolはglobal、known auditはfamily。strict >、higher|prediction seal確認後、同plan/runtime/RNG/校正policyへthresholdをbinding|
|generalization score|confirmation truthはprediction+threshold seal後|population内release平均、既存report非保証、opening時刻は別葉|科学reportは数値/支持/規則、opening観測はeventへ。既存_task時間分離を再実装しない|
|両workflow run/failure/resume|trusted parentと明示worker契約|旧invocation/statusを保持、新旧eventを混同しない|共通event primitiveをlock取得後〜finallyへbinding。status二重計測を避ける|

各stageの新sealは同一plan/runtime_manifest/rng_contract refsを要求する。
roleごとのstage適用は上表どおりで、fit/selectionのattack_fitをcalibration/confirmationへ拡張しない。
generalizationのstage sealは現在plan/recordsであり、runnerのreceipt一覧sealと同じ既存schemaだと偽らない。
共通primitiveは新recordのidentity/Ref/encoding/validatorだけとし、workflow固有のrole/source/実引数とregistryはbinding側で所有する。

### read-only exportのroot解決規則

ReadOnlyExportのrootは新しい出力rootだけである。各OriginCaptureは固有origin_idと互いに重ならないcaptured_prefixを持ち、旧runの推移的なRef closureをexact-byteコピーして保持する。
origins.filesの旧ArtifactRef.path/hash/bytesは変更せず、解決baseはexport_root/captured_prefixである。OriginSealRef.origin_idからbaseを選び、original.pathをその中だけで解決する。旧profileがrun-root相対と指定するseal/plan/receipt/output等の型とfield位置だけを同じorigin baseで辿り、prefix外や他originへ出すpath/symlinkを拒否する。
任意dictがpath/sha256/bytesを持つだけではRefとみなさない。config/paramsやmetadata内のhost pathは表示対象の元bytesとして保持し、filesystemへ解決しない。未知のRef位置/版を推測しない。
各originは少なくとも一つのorigin_seal_refsから参照され、filesはその宣言seal群の推移的closureをunique pathでちょうど列挙する。未知origin_id、未参照origin、重複path、欠落を拒否する。
新record側の通常Ref（projection_rule/derived_view/custody evidence等）だけはexport_rootをbaseにする。旧Ref.pathをexport_rootへ直接解決したり、旧JSON内pathを書換えて元hashを継承したりしない。
現行runner.prepareのplan.external_sources[*]はabsolute_pathとreferenceを持ち、reference.pathは元source fileのp.parent基準である。generalization.prepareもpath（絶対値）とp.parent基準referenceを保存する。これらはrun-root Refではない。
この提案のartifact_root_only export profileはplan.external_sourcesが空の場合だけを受理する。非空なら外部source未対応を理由・次条件とともにprivate diagnostic/実行eventへ残してvalid exportとして拒否し、missing_contractsだけで成功扱いにしない。旧absolute_path/pathを自動で開かず、external reference.pathをrun-root/origin baseへ推測fallbackしない。
次条件はROOT/入力ownerが指定した安全なsource捕捉base、独立source namespace、実bytes照合・custody規則を明示した別export profileの実装と監査である。既存runと方式は元証拠として保持し、未対応を計算/研究価値の否定にしない。このschema decisionはその外部読取りを許可しない。
全コピーのhash/bytesと閉じたrun-root参照closureを検査し、欠落・異bytes・未知profileは成功exportとして受理しない。旧runtime/RNG等の記録されていなかった契約はmissing_contractsへ理由と次条件を残し、既存bytesで未提供情報を作らない。
旧anchorをcopyすることと、旧runを再封印することは異なる。旧source/rootへは書かず、export経路から旧prepare/run/resumeを呼ばない。origin_formatは指定した一つの旧profileで、異種profileの混合を推測dispatchしない。
expected_anchor_statusは各originの実custody証拠と最弱の集約状態を保持する。external_expected_verifiedにはnonnull custody evidenceと、実保持者のexpected値が当該origin seal hashへ一致した証拠を必須とする。新root内でhashが合うだけでは外部expected保持者の真正性を格上げしない。privateのclosureをpublicへコピーする承認もこのdecisionには含まれない。

## dispatchとmigrationの確定表

|入力/操作|現在の状態|新reader実装後の許可|拒否/保持|
|---|---|---|---|
|v1 config + v2 field|現在unknown field拒否|v1 readerは同じ厳密集合だけ|record_version/record_schema/runtime_manifest/rng_contractをv1へ混ぜない|
|既存group-v2 config|現在階層契約として受理|旧group-v2 readerと元sourceで再開|新record fieldを必須にしない。group-v3は別新run|
|row-v2/group-v3/generalization-v2提案|本snapshotで未実装|新reader/source/監査後だけ、4新必須fieldと全参照を検証|unknown record_schema、未知/欠落/不一致runtime/RNG/数値契約を予測前に拒否|
|旧v1/group-v2 artifactsの表示|元profileによる読取|read-only表示/独立exportのみ|未知の旧schemaへ別version推測fallbackをしない|
|v1→v2 export|現在自動変換なし|ReadOnlyExportを新root/new artifactで作り由来/欠落を記す|旧receipt/anchor/sealを上書き・再封印せず、時刻やruntime/seed証拠を補完しない|
|新record-v2の実行|本workでは実行しない|新root/new config、T01/T04/T06/T05/T08の必要段階とsetting監査後|古いtask key/監査hashを新sourceへ継承しない|
|source/RNG/数値設定変更|旧runは拒否する元guardを維持|新runと新source-bound review|旧checkpointへ新schemeを混入しない|
|同一contextの再開|旧sourceの既存規則を保持|v2は元receipt bytes/hashを検証して未完taskだけ実行|event/時刻差だけで既存科学fileを書換えず、異bytes衝突は保存して停止|

T01の外部expected plan/predict/reportを実際に誰が保持したかは別の証拠である。
local anchor一致だけで独立評価、作者/時刻真正性、PII/権利、論文忠実性、privacy、公式scoreを認定しない。
T04のlayout/lock/wheel/asset照合、T06のrole mapping、T05の意味検証、T08のevent順を同じrecord version registryへ束ねる。
いずれかの必要入力/実装が欠けるsettingは実際の不足と次条件を残して保持し、別algorithmで埋めない。

## 静的受入と後続work

本workの受入は、全field表・版衝突amendment・参照DAG・元required集合・workflow role/stage・非保証を原計画と実sourceへ行別に照合すること。
文書作成はsource/method実行承認ではなく、T08-W03がreader/receipt/sealを、T08-W02が開始/失敗/再開eventを実装する。
T04-W01/T06-W02はこのversion/Ref/schemaを参照する。T05-W02は生成/再利用とも同じrecords-output/query/finite/型域validatorを通す。
T10のfresh/resume受入はbyte/値/許容差とevent差を別に報告し、既存の実行していないunit/distribution検査を合格と表示しない。
T01-W01 pendingという元hard依存は、privateレビューの合格と切り分けて公開完了前に確認する。

原著methodの再現を主張する文書ではない。出自はT08-W01およびT01/T04/T05/T06/T08の原Zoo計画と、以下の実装snapshotである。


## source-bound参照

|source|151 SHA-256|主なreviewed symbols|
|---|---|---|
|runner.py|`fbb9370a5e50cc3ded0e1a7b31b567c6e60b3298f5be9a14ee37f8f557c73c9d`|validate_config, environment, source_files, source_contract, adapter_contract, admission, _save, _seal, _read_seal, prepare, _receipt, _stage, _stage.payload_for, _stage.publish, _verified_predictions, calibrate, score, run|
|generalization.py|`60111f703eb4bb0127f6ad94e031a1670012f2b3c0357896b3717135ba6e7cc9`|validate_config, _sources, _identities, prepare, _task, _seal_stage, generate, _sample, features, fit_attacks, predict, calibrate, paired_summary, score, run|
|execution.py|`11fab28183af4d2dc4a8ec2bf5a286d6f07098b1ad131ab3bfc32e8862f63ab6`|validate, worker_capacity, exclusive_run, process_tasks|
|artifacts.py|`834e11b41b805533e59fe7f5c1ef3a6bfc4dc6bf54a96c706643cfcc8195cb2b`|json_bytes, fingerprint, read_json, publish, publish_json, reference, verify, verified_json|
|worker.py|`4f5686a1d8bf062bd3f7abeaf056d4e7e0c473bf5e408bd30e60a92edd5fd2cf`|compute, resolve_function, main|
|group_protocol.py|`b6b3024ffdcb01f3e497473071f5bad9c41663bb5d38f64c8b215bdccf9bcddb`|GroupProtocolV2, connection_contract, validate_setting|
|group_uncertainty.py|`4a3f86e1b1fa4e797d9ec5ef5d6a8bd1c5a950a4e6163d243fd10a1d0528b312`|validate_config|
|attribute_evaluation.py|`e2a2368c20f148a802e9918072ab1fe551f491192f4a2d736118173909671a53`|calibrate, score|
|aia_study.py|`834ed2f953c99f4e6c2101fbdb53cdf0f221ee201f56c0866d72cdb801cdaf25`|validate_config|
|contracts.py|`6bf3ec78ff275c22bc14abe9ddb5d3f00796e7cc9742165108b7c12f118fe2da`|AttributeTask.from_dict, AttributeTask.query_schema|
|study_contract.py|`66acde33cbfa77d17d0ee4221d7cb9bf3db7231239095b3de555032dd48d7e8f`|validate_study_contract|

145/151全module inventory、snapshot差分、行/AST hash、原work全要件対応とprivate静的reviewはT08-W01の別監査票へ固定する。AST digestのproducerは監査票へimplementation/version/encodingを明記する。3.12のempty type_params等の表現差を3.11の実source変更と混同しない。
