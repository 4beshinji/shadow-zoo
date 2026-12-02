# Configuration schemas and compatibility

本表は同梱の設定JSONと実readerの対応を記す Zoo 独自の仕様案内です。
入力JSONの記述者は利用者または例の作者です。一般的なconfig writer、schema変換器、
全階層を副作用なしで検査する `validate` CLI は、このsnapshotにはありません。
Y02の将来の再帰検査が辿るべき JSON pointer を以下に示します。
現在の検査は各workflow固有のreaderが担当します。
文書の照合はmethod接続の承認、例の実行成功、性能やプライバシー保証を意味しません。

## 版の異なる四層

| 層 | 現在の表現とwriter | reader・意味 |
|---|---|---|
| distribution / Python環境 | `pyproject.toml`: `shadow-competition-zoo` `0.1.0`、Python `>=3.11,<3.12`。`uv.lock`と`.python-version`を別に固定 | import名は `shadow_zoo`、CLI名は `shadow-zoo`。同じ配布版だけではsourceや環境を同定できない |
| adapter | `registry.default_registry` / `learning.default_learning_registry` が明示する `version` | 登録callableの入出力・prepare/fit/predict/sample契約。例: `tabular_aia` adapterは`2`、run入力は `shadow-zoo-aia-v1` |
| method / setting | `methods.configured.definitions` のmethod version `1`、`setting_contract`と完全setting hash | method本体と具体的parameters/schema/task/profileを区別。出力label・seed・run/planは別のidentity欄。legacy clinical契約は独自の旧形を保持 |
| input / artifact schema | configの `schema_version`、各artifact固有のtag | 入力の意味・field・child構造の版。config tagとreport/lock/state/receiptの形式を同一視しない。すべてのlockに共通schema tagがあるわけではない |

各層の番号を揃える規則はありません。adapter version、method version、入力schema、source hash、
環境記録はそれぞれ保持します。[所有表の形式](method_metadata.md)と
[methodの所有案内](methods.md)がkernel/profile/backend/facadeの参照先です（H02）。
配布・CLI・schema変更classの決定はAB07-W01の担当範囲です。
このsnapshotには予定 `docs/versioning.md` がなく、公開版の最終決定は未完了です。
現時点の配布範囲・公開holdは[publication](publication.md)を参照してください。

## workflowとchildの階層

`*` は配列の各要素またはmapの各値を表す説明用記号です。実際のpointerではindex/keyを使います。
下表の「R」は全必須field、「O」は許される任意fieldです。条件付きfieldは別表に記します。
未知の版や余分なfieldを「outerがv1だから互換」と扱う規則はありません。

| 入力tag・入口 | R / O（top-level） | child pointerと実reader |
|---|---|---|
| `shadow-zoo-mia-v1`、`shadow-zoo-aia-v1`、`shadow-zoo-mia-group-v1`、`shadow-zoo-aia-group-v1` / CLI `run` | 共通Rは次表、O=`execution` | `runner.validate_config`。`/dataset`、`/generator`、`/attack` はadapter spec。`/attribute`、`/group` はtask別 |
| `shadow-zoo-mia-group-v2`、`shadow-zoo-aia-group-v2` / 明示 `run` | group-v1のtask別Rに `group_protocol, group_audit, allocation` を追加。O=`execution, group_uncertainty` | `runner.validate_config` → `group_protocol.validate_setting`。`/group_protocol/schema_version`=`shadow-zoo-group-protocol-v2`。`/group_protocol/game_signature` は `GameSignature.from_dict` |
| `shadow-zoo-matrix-v1` / CLI `matrix` | R=`schema_version, base, parameters, partition_seeds, processing_seeds`。Oなし | `experiment_matrix.expand`。`/base` はseedを除いたrun設定。展開cellを `runner.run(..., until="prepare")` が検査 |
| `shadow-zoo-generalization-v1` / CLI `generalize` | R=`schema_version, protocol, worlds, generators, features, direct, learner, selector, training_permission, member_count, background_count, release_count, target_fpr, rare, seed, statistics`。Oなし | `generalization.validate_config`。`/worlds/*/dataset` はdataset spec、`/generators/*` と `/learner`, `/selector` はLearningRegistryのlifecycle spec |
| `shadow-zoo-release-study-v1` / CLI `release-study` | R=`schema_version, base, attribute, utility, release_scenarios, pair_targets, neighbors`。Oなし | `release_study.validate_config`。`/base` はgeneralization-v1。`release_study.run` → `generalization.prepare` がbase全体を検査 |
| `shadow-zoo-bayesian-search-v1` / CLI `bayes-search` | R=`schema_version, development, confirmation, optimizer, objective`。Oなし | `bayesian_search.validate_config` → `candidates` → `experiment_matrix.expand` が `/development`, `/confirmation` のmatrix-v1を検査。run cellの完全検査は `bayesian_search.run` の全候補prepare |
| `shadow-zoo-cross-evaluation-v1` / CLI `cross-evaluate` | R=`schema_version, tasks, deferred, execution`。Oなし、`execution`必須 | `cross_evaluation.validate_config`。`/tasks/*/config` は `mode` が `bayesian` ならbayes-v1、`fixed`なら次行。両roleのmatrix展開後に全cellを `runner.validate_config` へ渡す |
| `shadow-zoo-fixed-evaluation-v1` / crossの `mode="fixed"` childのみ | R=`schema_version, development, confirmation, objective`。Oなし | `cross_evaluation.validate_config`。`/development`, `/confirmation` はmatrix-v1で `parameters=[]`。独立した `fixed` CLIはない |
| `shadow-zoo-release-study-v2` / Python `aia_study.validate_config`, `aia_study.run` | R=`schema_version, worlds, generators, attack, attribute, game_signature, sampling, member_count, background_count, release_count, pair_targets, statistics, audit`。Oなし | `/game_signature`: `zoo-game-signature-v2` / `GameSignature.from_dict`、`/sampling`: `aia-sampling-v1` / `aia_pairing.validate_sampling`、`/statistics`: `aia_evaluation.validate_statistics`、`/audit`: `MethodAudits.require`（`run`でsetting/source照合）。CLI `release-study` はv1へdispatchし、v2へ自動dispatchしない |

matrixの`/base`には `partition_seed, processing_seed` を書きません。各cellへ外側の二つのseed軸を
加えてからrun readerへ渡します。`parameters/*` は厳密に `{path, values}`。
pathは `generator/params/methods/<index>/parameters/...` またはattackの同形で、実在するdict/listを
辿ります。重複・重なるpath、負index、重複候補、最終cell hashの重複などの拒否は
`experiment_matrix.expand` の `checked_parameter_paths_v2` 契約です。
これはconfig tagをmatrix-v2へ変更したという意味ではありません。

### runのfieldと可視性

共通R: `schema_version, task, dataset, generator, attack, member_count, background_count,
fold_counts, partition_seed, processing_seed, baseline, rare`。

| task | schema tag | 追加R | query/採点の単位 |
|---|---|---|---|
| `release_mia_row` | `shadow-zoo-mia-v1` | `target_fpr` | queryは可視schema全列。所属truthは評価者側。rowごとのscore/FPR |
| `release_aia_row` | `shadow-zoo-aia-v1` | `attribute, background_source` | queryは宣言known列だけ。target truthと所属をattackへ渡さない。rowの属性損失 |
| `release_mia_group` | `shadow-zoo-mia-group-v1` または明示v2 | `target_fpr, group` | 分割・所属・採点のgroup単位。MIA scoreはgroup mean/max |
| `release_aia_group` | `shadow-zoo-aia-group-v1` または明示v2 | `attribute, background_source, group` | known列queryから属性予測、group単位に損失を集約。`group.aggregation="mean"` |

`fold_counts` は厳密に `{fit, calibration, evaluation}`、各値は正のint。
`member_count, background_count` はintで2以上、run seedは非負int。
MIAの `target_fpr` はboolを除く0から1の間の数値。
`rare` はnullまたは `{column, equals}`。columnの実在等はprepareで確認します。
`group` は厳密に `{aggregation, rare_aggregation}`、後者は `any` または `all`。
`attribute` は厳密に `{target, known_columns}`。targetとknown列の重複を拒否し、
known列の順序を保持します。`background_source` は `episode` または `separate`。
separateではloaderの独立したbackground partitionとsource IDsを要します。

`dataset` specは `{adapter, params}`、generator/attack specは `{adapter, params, outputs}`。
`outputs` は空でない一意の名前列で、baselineはattack outputsの一つです。
`params` の許可fieldは各adapterのprepare/loaderが決めます。run parserの受理だけでは、
データの存在・schema・source ID・全method setting監査・権限の検査は完了しません。
TableSchemaはversion tagを持たず、厳密に `{columns, numeric, categorical}` をreader
`TableSchema.from_dict` が読み、各可視列をちょうど一度分類する構造を検査します。
ID/所属truthの意味を列名から検出する検証器ではありません。入力gameとadapterが可視列を選び、
`DatasetBundle.source_ids` 等を表の外に保持する責任を持ちます。

v2 groupでは宣言hierarchy、GameSignature、whole-entity allocationと監査を別に要します。
legacy group ID列から階層や物理的人物を推定しません。`group_uncertainty` はgroup-v2のみの明示追加で、
`group_uncertainty.validate_config` の検査対象です。[group契約](group_protocol_v2.md)を参照してください。
v1→v2の暗黙変換はなく、hierarchical dataset adapterと対応する単位・権限を明示します。

### executionの配置

`execution` を書く場合のRは `backend, max_workers, memory_reserve_gib, rss_safety_factor`、
Oは `isolation`。`execution.validate` はbackendを `serial|process`、CPU workersを1..30、
reserveを8GiB以上、RSS factorを1.5以上とし、有限数値・型・未知fieldを検査します。
`isolation` は `none|bubblewrap`、bubblewrapはprocessのみです。
これはCPU実行資源の契約であり、method catalogの件数を制約しません。

| 配置 | 現在の扱い |
|---|---|
| run `/execution` | 任意。省略時はnative serial経路。明示specは上の全Rを要する |
| matrix `/base/execution` | child runのspec。matrix top-level `/execution` は未知field |
| generalization `/execution` | v1にこのfieldはなく拒否。モデルworkflowは独自のnative resource処理を持つ |
| release-study-v1 `/base/execution` | baseはgeneralizationなので非対応。study top-levelも非対応 |
| bayes `/execution` | 非対応。child runはserialのみ。controllerはsourceに固定された単一worker/threadで動く |
| cross `/execution` | 必須。controllerはserial/processに対応し、`isolation` は `none`のみ。child runはserialのみで入れ子processを拒否 |
| AIA study v2 `/execution` | 非対応。CPU runnerの独自処理。OS隔離の保証は付かない |

### 検査段階とchild pointer

outer readerの成功だけを全childの適合と数えません。例えば未知のrun tagを
matrix `/base/schema_version` に置いた場合、`expand` はmatrix/軸を読み、その後のcell prepareが
run tagを拒否します。bayesでもmatrix childの検査とrun cellのprepareは別段階です。
study-v1の `/base` は `run` が呼ぶgeneralization prepareで検査されます。
したがって、この文書の表や単なるJSON parseを、副作用なしの全階層validate機能と扱いません。
未知版に対する旧field削除やtag差替えを互換処理として勧めません。

Y02の将来のreader viewが表示すべき経路は `/base`、`/development`、`/confirmation`、
`/tasks/*/config` とそのrole matrix/base、`/worlds/*/dataset`、`/generators/*`、
`/learner`、`/selector`、`/attribute`、`/group_protocol`、`/sampling`、`/audit` です。
各childを実readerと版へ対応付け、未実装readerは未対応の理由と次の実装条件を保持します。

## fit / predictの役割と互換性

| workflow | 学習・公開・queryとtruthの扱い | 現在の出力writer / 再開reader |
|---|---|---|
| run / matrix | generatorはmember/background/schema/episode seed、attackはrelease/background/query。MIA queryは全可視列、AIA queryはknown列だけ。校正と評価truthはrunner側 | `runner.prepare` が `plan.lock.json`、`runner._stage` 等がleaf/receipt/seal。matrixは `experiment_matrix.run` が `matrix.lock.json` と各cell参照を公開。同じnative readerが再開時に照合 |
| generalize | generator lifecycleのfit→sample。attack/selector lifecycleはfit/selectionの明示membership権限、calibrationはnonmembership、confirmationでは学習labelなし。母集団IDとsource drawを別管理 | `generalization.prepare/run` が `plan.lock.json`、world/model/prediction等を保存し再照合 |
| study-v1 | baseのworld/lifecycleを使い、同じtargetの置換対とrelease scenarioを作る。属性truthは採点側、utilityは明示したnonmember control task | `release_study.run` がbase plan参照を持つ `study.lock.json` と封印済み予測・reportを保存。v1 readerが読む |
| bayes / cross | development内のrun evaluation値は選択情報。selectionを封印後に別source recordsのconfirmationへ進む。crossは全selection→全確認予測→scoreの順 | `bayesian_search.run`: `search.lock.json`。`cross_evaluation.run`: `campaign.lock.json`。それぞれ既存lock/source/env/参照を照合 |
| AIA study v2 | `aia_study` のrow-paired replacement。generatorのfit/sampleを分離、attackはrelease/background/known query、target/member truthは評価者側 | `aia_study.run/_prepare` が専用markerと `plan.lock.json`、`aia-predict-seal.json`、v2 reportを保存。v1 study readerへ変換しない |

MIA→AIAは所属推定から属性損失へのtask・query権限の変更、row→groupは分割・所属・採点単位の変更です。
generalize→runはworld/modelの学習・選択・校正・確認roleを単発release gameへ換える変更です。
同じ列名や数値範囲、外側のv1表記を根拠に相互変換しません。
必要な新task/単位/情報権限、入力sourceと対応監査を明示して、新configと新outputを作ります。
旧receipt/anchorを変換・上書きする機能はこの作業にありません（将来のY03-W02は別作業）。

## 同じschemaでも再開できない例

`runner.prepare` は旧planのconfig、source contract、environment、adapter contractを現在値と比較します。
backendが未注入でも、現在の `environment()` には
`method_backends={services:{}, sources:[], dependency_scope:"service_modules_and_explicit_helper_files"}`
が入ります。開始snapshotにこのfieldが無かった旧environmentと、現在の空recordは異なります。
同じ `shadow-zoo-mia-v1` をparseできても、同じ旧runを現在sourceで継続できるとは限りません。
注入backendのservice symbolや宣言helper bytesが変わる場合も別のsource/environment契約です。
非importable callableは `backend_contract` が拒否します。
宣言していない任意のtransitive dependencyやロード済みコード全部の同一性を推定する機能ではありません。

旧fieldを削ってenvironment比較を避ける操作は行いません。保存した旧source・依存環境で旧runを再開し、
変更sourceの実行は新outputへ分けます。source hashと監査票は新しいbytesと全具体settingへ再束縛します。
この文書の訂正自体はruntime Python bytesを変えず、旧成果物や旧票も更新しません。

## child objectのfield表

以下のobjectは、記したfieldをすべて要し、Oはありません。`params`内部はadapter固有です。

| child pointer | R / 制約 | reader |
|---|---|---|
| generalization `/worlds/*` | `id, role, population, transfer_axis, dataset, family, seed`。roleは `fit|selection|calibration|confirmation`、confirmation以外のaxisは `development` | `generalization.validate_config` |
| generalization `/statistics` | `independent_unit, confidence, bootstrap_draws, minimum_clusters, minimum_calibration_nonmembers, minimum_rare_support, maximum_interval_width`。unitは `population` | 同上 |
| generalization `/generators/*`, `/learner`, `/selector` | `adapter, params`。別のLearningRegistryでfit/sampleまたはfit/predictを登録 | 同上 |
| study-v1 `/utility` | `target, known_columns, learner, regularization, purpose, evaluation_population`。learnerは `ridge|logistic`、populationは `nonmember_control` | `release_study.validate_config` |
| study-v1 `/release_scenarios` | 重複のない非空配列。`single_release, additional_sampling, independent_refit, different_training` の明示選択 | 同上 |
| bayes `/optimizer` | `initial_indices, trial_count, transforms, length_scale, signal_variance, noise_floor, improvement_margin`。transformは各軸 `linear|log` | `bayesian_search.validate_config` |
| bayes/fixed `/objective` | `family, method, metric, direction`。bayesは `mean_auc|mean_tpr|mean_fpr` と `maximize|minimize`。crossでは `mean_auc`/`maximize` の一条件のみ | bayes / cross各 `validate_config` |
| cross `/tasks/*` | `id, dataset, release, method, mode, config`。安全な一意IDと一意condition、row MIA、configured adapter、一出力の対応を要する | `cross_evaluation.validate_config` |
| cross `/deferred/*` | `id, reason, next_execution_condition`。空でない文字列。一意IDを維持 | 同上 |
| AIA study v2 `/worlds/*` | `id, population, dataset, partition, generator, partition_seed, fit_seed, sample_seed`。partitionは `train|test` | `aia_study.validate_config` |
| AIA study v2 `/statistics` | `confidence, minimum_clusters`。confidenceは有限な(0,1)、clustersはintで2以上 | `aia_evaluation.validate_statistics` |
| AIA study v2 `/sampling` | `schema_version, target_population, donor_population`。tagは `aia-sampling-v1`、各populationは `definition, revision, selection` | `aia_pairing.validate_sampling` |
| group-v2 `/allocation` | `max_states`。正のintで、whole-entity割当て探索の資源上限 | `group_protocol.validate_setting` |
| group-v2 `/group_uncertainty`（任意） | `schema_version, analysis_id, spec_sha256, settings, metrics, roles, contrasts, sampling_frame, confidence, bootstrap_seed, bootstrap_draws, mode, max_index_cells, interval_method, quantile_method, invalid_replicate_policy, calibration_rule`。tagは `shadow-zoo-group-uncertainty-v2` | `group_uncertainty.validate_config` |
| group-v2 `/group_protocol` | `schema_version, game_signature, entity_levels, parent_edges, level_namespaces, identity_scope, time_scope, budget_unit, budget_policy` | `GroupProtocolV2` |

`/sampling` のselectionはtargetが `seeded_member_positions`、donorが
`aligned_control_position` です。uncertaintyの `/contrasts/*` は
`id, kind, direction, arms`、各armは `arm, family, method, coefficient`。
`/sampling_frame` はnullまたは `path, sha256, bytes` のartifact参照で、別形式
`shadow-zoo-group-sampling-frame-v1` の読取は `group_uncertainty._frame` が担当します。
詳細のpolicy・private evidence・frame fieldは[group uncertainty](group_uncertainty_protocol.md)に従います。

`/game_signature`（または `/group_protocol/game_signature`）のv2 field集合は
`study_contract.GAME_V2_FIELDS` が正本です：
`schema_version, game_id, split_unit, split_scope, membership_unit, membership_inclusion,
score_aggregation_unit, independent_cluster_unit, privacy_unit, intervention, intervention_unit,
cardinality_policy, count_visibility, donor_law, query_unit, query_columns, aggregation, weighting,
metric, fpr_unit, target_fpr, fpr_policy, identity_scope, entity_namespace, unknown_reasons`。
値の組合せ・unknown理由まで `GameSignature.from_dict` が確認します。
詳細は[game signatures](game_signatures.md)、[AIA study v2](aia_study_v2.md)、
[group-v2](group_protocol_v2.md)の各正本を参照してください。

同梱例のmethod監査票は `method-connection-audit-v1` で、
`schema_version, methods, reviews` を使用します。現 `MethodAudits.__init__` はv1と
`method-connection-audit-v2` の両方を読み、内部snapshotを作ります。
v1はrootの余分なkeyを排除するexact-field検証を行いません。v2は
`audit_contracts.parse_v2_document` が上の3 root fieldを厳密に検査し、
明示review/reference/setting metadataへ分岐します。v1票をv2へ自動変換しません。
`require` の各版の照合と、明示 `ReferenceArtifacts` による原資料bytes照合を区別します。
詳細は[method audit](method_audit.md)と[reference store](method_audit_reference_store.md)を参照してください。
primary locator/hash等の整形式受理は資料の真正性や未解決symbolの実在を自動証明しません。
既存例中の監査票を、変更後sourceで実行するための新しい全設定承認へ読み替えません。

## 同梱examplesの読取対応

以下は全 `examples/*.json` の静的な対応です。実行結果・method承認・配備結果の一覧ではありません。
JSONファイルのpath、可視列、seed、監査票等をこの作業では変更しません。

| example | outer tag | 明示tagのあるchild | 対応reader / 状態 |
|---|---|---|---|

| [`adult_mia.json`](../examples/adult_mia.json) | `shadow-zoo-mia-v1` | — | `run` / `runner.validate_config` |
| [`agent_harness_policy.json`](../examples/agent_harness_policy.json) | `1` | `schema=shadow-zoo-agent-harness-policy-v1`、`status=not_deployed`、`secure_ready=false` | U02-W01のcontract-only policy票。runtime reader/配備なし |
| [`aia_study_v2.json`](../examples/aia_study_v2.json) | `shadow-zoo-release-study-v2` | `/game_signature`: `zoo-game-signature-v2`; `/sampling`: `aia-sampling-v1`; `/audit`: `method-connection-audit-v1` | Python `aia_study.validate_config/run`（CLI v1と別） |
| [`bayesian_mia.json`](../examples/bayesian_mia.json) | `shadow-zoo-bayesian-search-v1` | `/development`: `shadow-zoo-matrix-v1`; `/development/base`: `shadow-zoo-mia-v1`; `/development/base/generator/params/static_audit`: `method-connection-audit-v1`; `/development/base/attack/params/static_audit`: `method-connection-audit-v1`; `/confirmation`: `shadow-zoo-matrix-v1`; `/confirmation/base`: `shadow-zoo-mia-v1`; `/confirmation/base/generator/params/static_audit`: `method-connection-audit-v1`; `/confirmation/base/attack/params/static_audit`: `method-connection-audit-v1` | `bayes-search` / `bayesian_search.validate_config` → all-candidate prepare |
| [`configured_mia_matrix.json`](../examples/configured_mia_matrix.json) | `shadow-zoo-matrix-v1` | `/base`: `shadow-zoo-mia-v1`; `/base/generator/params/static_audit`: `method-connection-audit-v1`; `/base/attack/params/static_audit`: `method-connection-audit-v1` | `matrix` / `experiment_matrix.expand` → cell prepare |
| [`generalization_mia.json`](../examples/generalization_mia.json) | `shadow-zoo-generalization-v1` | — | `generalize` / `generalization.validate_config` |
| [`heart_failure_aia.json`](../examples/heart_failure_aia.json) | `shadow-zoo-aia-v1` | — | `run` / `runner.validate_config` |
| [`multisource_aia.json`](../examples/multisource_aia.json) | `shadow-zoo-aia-v1` | — | `run` / `runner.validate_config` |
| [`release_study.json`](../examples/release_study.json) | `shadow-zoo-release-study-v1` | `/base`: `shadow-zoo-generalization-v1` | `release-study` / `release_study.validate_config` → generalization prepare |
| [`synthetic_aia_categorical.json`](../examples/synthetic_aia_categorical.json) | `shadow-zoo-aia-v1` | — | `run` / `runner.validate_config` |
| [`synthetic_aia_group.json`](../examples/synthetic_aia_group.json) | `shadow-zoo-aia-group-v1` | — | `run` / `runner.validate_config` |
| [`synthetic_aia_numeric.json`](../examples/synthetic_aia_numeric.json) | `shadow-zoo-aia-v1` | — | `run` / `runner.validate_config` |
| [`synthetic_mia.json`](../examples/synthetic_mia.json) | `shadow-zoo-mia-v1` | — | `run` / `runner.validate_config` |
| [`synthetic_mia_group.json`](../examples/synthetic_mia_group.json) | `shadow-zoo-mia-group-v1` | — | `run` / `runner.validate_config` |
| [`synthetic_mia_isolated.json`](../examples/synthetic_mia_isolated.json) | `shadow-zoo-mia-v1` | — | `run` / `runner.validate_config` |
| [`synthetic_mia_parallel.json`](../examples/synthetic_mia_parallel.json) | `shadow-zoo-mia-v1` | — | `run` / `runner.validate_config` |

matrix baseには前述のrun seed fieldが無く、外側の軸から追加されます。
現同梱にはcrossのJSON例とgroup-v2のJSON例はありません。対応は上の実readerから確認したもので、
追加例を実行済みとはしません。`aia_study_v2.json`は型・監査境界の参考で、
この文書化でgenerator fitやpredictionを行っていません。
agent policyはworkflow inputでなく、release-auditの既知digestによる技術的取扱いも配備の承認とは別です。

## 根拠と更新

対象はworkflow入力、参照childと全同梱例です。model/state、metric/report、source-card、
study-contract等の独立したartifact形式は各担当のreaderと版に従います。
例えば `shadow-zoo-workflows-v1` は `workflow_descriptions.describe_workflows` がwriter、
CLI `workflows` がJSONを表示するmetadataであり、run configではありません。
reportの形式は[report schema](report_schema_v2.md)、modelの権限は
[model configuration ownership](model_configuration_ownership.md)を参照してください。

以下のSHA-256は本表を照合したsource snapshotの全file bytesです。行番号は更新で変わるため、
本文のsymbolとこのhashを合わせて照合します。記載は静的閲覧の範囲であり、validatorやmethodの
新しい実行receiptを作った証拠ではありません。schema/field/CLI dispatchを追加した時は、
childとexampleの表、writer/readerと権限、根拠hashを同じ変更で更新してください。

| 相対path | 関連symbol | SHA-256 |
|---|---|---|
| `pyproject.toml` | `project / scripts` | `ccc493927a1b625f979673481b89992ee3f0e4afb30cff414e1cba5bd89a86b5` |
| `uv.lock` | `locked dependencies` | `fd61aca912d66679a5daf970238bd651e1d61994ff4a81c1fde38d13a1b13b9f` |
| `.python-version` | `pinned Python` | `35cafb8c702c5f217b67df5648dfb141cba38156c135a85cf5026d4d92d6bab3` |
| `src/shadow_zoo/__main__.py` | `_parser / _dispatch` | `fcecbbf0c86a84cca0eb9d6dc14a9f61587592655e3312cb63ebba281b225308` |
| `src/shadow_zoo/contracts.py` | `TableSchema / AttributeTask / Adapter` | `7534215476d667fb2bc023683d26f7b13111bf8d1a3997e4d770797350d2e805` |
| `src/shadow_zoo/registry.py` | `default_registry` | `f649174d5c132435d0e37b71d15afb6aff0fce51750d524e5c1c81fd5ce23028` |
| `src/shadow_zoo/learning.py` | `GeneratorLifecycle / AttackLifecycle / default_learning_registry` | `ac2c09890dd88a1a2c5db458066805db3705eb88e9e6bfd8909d634443dd5735` |
| `src/shadow_zoo/runner.py` | `validate_config / environment / prepare / _stage` | `bf00c7a2add4586fd24a9bd5417b64e4cd392fce3ee7719cd009e47931948e9c` |
| `src/shadow_zoo/experiment_matrix.py` | `expand / run` | `d92893d35ec12077af8aeded906a594c424d7b5d7ef96545a10f1a9f59b9082e` |
| `src/shadow_zoo/generalization.py` | `validate_config / prepare / run` | `a6cc2d80cd837f35742cf19bd72972ddb85b8b95664c64ad79d31e99418e876d` |
| `src/shadow_zoo/release_study.py` | `validate_config / run` | `b6b47679fdf4ec1acb03f6f7fbd09c96053ed7bcb4888bbc47b23077ba1b5379` |
| `src/shadow_zoo/bayesian_search.py` | `validate_config / run` | `a3907b18906746fdca3543c346bad0ecfb54e016c17ebeb5aa31f6f1037135d4` |
| `src/shadow_zoo/cross_evaluation.py` | `validate_config / run` | `862b2ad1bbbef59437e28ce1a320f28d810ab4d2a6be7766c01f923e9c5fbd9e` |
| `src/shadow_zoo/aia_study.py` | `validate_config / _prepare / run` | `834ed2f953c99f4e6c2101fbdb53cdf0f221ee201f56c0866d72cdb801cdaf25` |
| `src/shadow_zoo/group_protocol.py` | `GroupProtocolV2 / validate_setting` | `b6b3024ffdcb01f3e497473071f5bad9c41663bb5d38f64c8b215bdccf9bcddb` |
| `src/shadow_zoo/group_uncertainty.py` | `validate_config` | `4a3f86e1b1fa4e797d9ec5ef5d6a8bd1c5a950a4e6163d243fd10a1d0528b312` |
| `src/shadow_zoo/study_contract.py` | `GAME_V2_FIELDS / GameSignature.from_dict` | `66acde33cbfa77d17d0ee4221d7cb9bf3db7231239095b3de555032dd48d7e8f` |
| `src/shadow_zoo/aia_pairing.py` | `validate_sampling` | `2e6d5a991efd644af5c68c7ed9a76fdae00e42ecbe16d5092796003fe659da0a` |
| `src/shadow_zoo/aia_evaluation.py` | `validate_statistics` | `cfd418c3379b7941da1d263eb18ae00c086c5fbb4b2e1d989f8d539702b291b5` |
| `src/shadow_zoo/method_audit.py` | `MethodAudits / require` | `059397e7314197158eb9855f8fd7d01e59acd68142aa3981554b7fbd0e2f2535` |
| `src/shadow_zoo/methods/configured.py` | `definitions / setting_contract / prepare_inputs` | `f4b58b6ccb3fda70ab5220d70a460a05c5b6e8999682ba306984472154becae8` |
| `src/shadow_zoo/methods/backends.py` | `backend_contract` | `e095ba869e8cd485f8bfe514b1efc504d0434036cdee09d4e068eb90a35011c1` |
| `src/shadow_zoo/workflow_descriptions.py` | `WorkflowDescription / describe_workflows` | `781e09b50d893a25232eadd1d99332804d55f5b4946bd0e15862dd59e9b24bc0` |
| `src/shadow_zoo/release_audit.py` | `exact example digest handling` | `c7408cb4b4ab065efb8819af8e2551cfcd60a677d4c6d997a70175bd1bb482bc` |
| `src/shadow_zoo/audit_contracts.py` | `parse_v2_document / require_review` | `5456ab7de126df6b37fd108055157aff023b98ee545b91d8256cc8838dda1ca9` |
| `src/shadow_zoo/execution.py` | `validate / worker_capacity` | `11fab28183af4d2dc4a8ec2bf5a286d6f07098b1ad131ab3bfc32e8862f63ab6` |

## 非破壊schema移行の決定（Y03-W02、2026-10-20）

[config migrationの決定](decisions/config_migration.md)は、先行節で将来作業としていたY03-W02の
仕様上の結論です。現在この決定で実装・登録したsource→destination pairはありません。
`shadow-zoo-config-migration-v1`は新しい変換receiptの仕様案であり、既存configを読む新commandや
汎用converterを追加したものではありません。未知pair・未知child・不明な来歴は拒否のままです。

移行を実装する場合も、元bytesを保持し、別JSON・別receipt・新しいoutputへ分けます。
既存出力fileを上書きせず、旧plan/anchor/checkpoint/leaf/予測/監査票を変換・再封印しません。
receiptはsource/destination schema、全child tag、元/先のraw byte hash、transform revisionと
source bindings、全field差分、明示選択した意味変更、不変量の比較証拠を持つ仕様です。
hashだけの更新は再レビューや実行認可になりません。

決定文書の4 run例とnested workflow表は、task・可視列・学習/選択/校正/確認role・baseline・seed・
row/group単位・source ID・audit setting keyを具体的なJSON pointerへ対応付けます。
JSON外のsource IDはparseだけで証明せず、曖昧fieldや意味を変えるdefault補完は自動化しません。
MIA→AIA、row→group、generalize→runのtag差替えも自動互換にはしません。

具体transformの着手条件は、入力/出力schemaと意味差分・必要な証拠が合意されることです。
別手法の性能は条件にしません。再適用は厳密に検査した`already_target`または拒否とし、
v1のno-op再serializeを新研究runに見せず、変更sourceの全設定レビュー後にだけ新runへ進みます。
入力移動、output移動、machine/依存変更、model state移行の契約とは区別します。
