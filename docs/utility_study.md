# 用途別 utility 原仕様（S01-W01）

Zoo独自仕様 `shadow-zoo-utility-study-protocol-v1`。対応する機械可読paper protocolはrepository側 `manifests/pwscup2026/zoo_protocols_20261018/s01_utility_study.json`（親ワークスペース資料、未同梱: `../../../manifests/pwscup2026/zoo_protocols_20261018/s01_utility_study.json`）。
SHA256 `caec14dbeeb84b79c9760432276e5cc3093f92899810501d0afce0cf42af11b7`、24428 bytes。project外のlinkが利用できない読者には、
末尾の同一JSON全文を提供する。
<!-- s01-utility-paper-protocol: {"kind":"non_executable_paper_protocol","repository_path":"manifests/pwscup2026/zoo_protocols_20261018/s01_utility_study.json","sha256":"caec14dbeeb84b79c9760432276e5cc3093f92899810501d0afce0cf42af11b7","bytes":24428,"embedded_json_fence_id":"s01-paper-protocol","runtime_example":false} -->
原agent計画の `examples/utility_study.json` はこのrepository sidecarへの明示aliasとする。
user AGENTSのagent作成計画を改訂可能な判断とする規定と、ROOTの2026-10-19配置修正指示に基づく。
現release_auditはexamplesを実行schemaとして検査し、この非実行protocolはrunner契約に合わない。
配置を訂正し、runtime/provenance guardやallowlistは変更しない。
元の全用途要件・設定内容を保持し、将来の監査済runtime exampleは別成果物とする。これは文書・紙上設定の登録であり、実行用設定ではない。
後続S03-W02の `shadow-zoo-utility-study-v1`、utility-study CLI、validator、
fit/predict/score接続はこの単位では追加しない。下記の「拒否」は将来の契約上の判定であり、
現在のCLIがこのJSONを検査するという意味ではない。実データの性能値は全て未実施である。

原仕様は2026-10-18計画S01-W01、分類の具体政策はS01-W02、臨床の別仕様はS01-W03、
統合契約はWP-utility_workflow-01/02とWP-aia_objectives-01の共有descriptor契約による。
外部論文の再現ではなく、Cup/Zooの用途・権限・表示の独自契約である。
本単位のaudit.requiredはfalse。計算methodの接続は各featureの原著/原実装又は独自specと
全具体settingのsource-bound reviewを必要とする。文書の完成はその承認を兼ねない。

## 用途ID、観測対象、推定対象

各taskはtask_id、task_type、目的、target、X、arm、estimand、評価集団、query単位、
予測時点、主損失、宣言metric ID、単位、良い方向、許容差、実validation利用を持つ。
表のIDは将来utility政策のIDであり、現metric registryへの実装済登録とは異なる。

| task_type | 推定対象と主metric候補 | 単位・方向 | 反証/適用不能条件 |
|---|---|---|---|
| classification | 固定typed class universe UでTのラベルを予測。accuracy/error、binary Brier、unhalved multiclass Brier、clipped loglossを別IDにする | error/Brierはdimensionless、loglossはnat、lossは小さい方が良い | T由来のU拡張、不正soft、未宣言positive class、未知truthの黙った除外は拒否/理由付き未採点 |
| regression | T上の数値targetの点予測誤差。MAEとRMSEを別IDにする | targetの宣言単位、小さい方が良い | target/X直接重複、不一致単位、非finite予測、評価集団不一致は拒否 |
| dependence | 公開又は許可された列対の共分散/交互作用の再現。周辺頻度との別task | covarianceは単位の積、interactionは宣言した積/関数の単位、絶対差は小さい方が良い | 周辺一致だけから依存一致を認定しない。関数・中心化・分母・列対未宣言は拒否 |
| distribution | 許可された評価分布とSの周辺頻度差/分位点差。予測精度と別task | frequency L1はdimensionless、quantile差は列単位、小さい方が良い | universe、分位点定義、q、ties、支持欠落を隠した比較は拒否 |
| clinical | 対象施設/患者、endpoint/horizon、介入と便益損失で定義する独立task | S01-W03で決める。現時点はunknown | 原典不足はpending_reference、role/重み/時点等の不足はpending_domain_spec。accuracyから臨床便益を推定しない |

同じtarget `outcome` の分類 `class.outcome.synthetic` と臨床
`clinical.outcome.intervention` は別IDである。列名は測定意味、臨床真正性、人物独立性を証明しない。
目的の異なる指標を合算して用途悪化を隠さず、各taskの値・単位・支持・失敗を保持する。
主損失に加える補助指標、学習器、新機構のcatalogに数量上限は置かない。
未接続の実際の理由と次の実行条件を各候補に残し、既存方式の成績を着手条件にしない。

## 学習armと可視入力

B=許可背景、S_train/S_validation=生成物内で事前に分けた学習/調整、real_train=許可された実学習、
real_validation=明示された実調整、T=最終評価のqueryと採点truthである。
Sの生成過程の入力権限は別台帳に固定し、S学習器からその元の非公開Dへ再アクセスしない。

| arm | learner fit / preprocessing fit | 調整 | 予測/採点 |
|---|---|---|---|
| B | B / Bだけ | B内の宣言済分割又は固定設定。実validation使用は別fieldで開示 | TのXで予測、seal後にT truth採点 |
| S | S_train / S_trainだけ | S_validation又は固定設定。純粋TSTRは実validationなしの場合のみ | TのXで予測、seal後にT truth採点 |
| B+S | BとS_train / 宣言したBとS_train | 使用集合/探索予算を宣言。B-only encodingを使う場合も明示 | TのXで予測、seal後にT truth採点 |
| real-train | real_train / real_trainだけ | 宣言したreal_validation又は固定設定 | 別のTのXで予測、seal後にT truth採点 |

T truthはfit、前処理、U構成、hyperparameter選択、threshold決定へ渡さない。
予測時点より後の情報はXに入れない。人物、施設、時点、source共有は別来歴を要し、
split名や異なるrow IDから独立性を認定しない。同じsourceの再分割はcorpus条件付きである。
実validationを使ったS学習は `synthetic_training_with_real_validation` と明記し、純粋TSTRとは表示しない。
B+SをS-onlyへ読み替えない。validationのラベルと使用目的・探索/校正予算も開示する。

時間契約は `permitted fit + validation → model/U凍結 → T.X予測 → prediction seal → T.truth採点`。
確認Tを見た後のmetric/重み/許容差の変更は別版の開発設定へ戻し、新しい確認条件を必要とする。
時点資料未提供はunknownの理由を残し、未来情報未使用の認証済み結果として表示しない。

## metric、分母、符号

宣言IDは以下の独自定義を参照する。現行点指標と同じ式でも、別集団やarmの同一性を認証しない。

* `utility.protocol.point.mae.v1`: Σ|pred-truth|/N。RMSEは
  `utility.protocol.point.rmse.v1`: sqrt(Σ(pred-truth)^2/N)。空Nはnull。
* `utility.protocol.class.error.v1`: 1−accuracy。accuracy=正解数/Nは補助指標で大きい方が良い。
  `utility.protocol.class.binary_brier.v1` は宣言positive_classについて平均(p_positive−I)^2。
  `utility.protocol.class.multiclass_brier.v1` は平均Σ_j(p_j−I_j)^2、scale_by_half=false。
  `utility.protocol.class.clipped_logloss_eps_1e-15.v1` は自然対数で平均−ln clip(p_true,eps,1−eps)。
* `utility.protocol.dependence.covariance_abs_gap.v1`: 有限の明示toy/評価集団ごとに
  Cov=Σ(x−mean(x))(y−mean(y))/N（ddof=0）、|Cov(S)−Cov(T)|。
  `utility.protocol.dependence.interaction_abs_gap.v1`: 宣言h(x,y)の平均差の絶対値。
  h、列対、中心化を明記し、欠測の行削除を暗黙に行わない。
* `utility.protocol.distribution.frequency_l1.v1`: 固定typed U上のΣ_u|p_S(u)−p_T(u)|。
  TV=0.5 L1を別metric IDなしに混在させない。未知値は理由付き未採点。
  `utility.protocol.distribution.quantile_abs_gap.v1`: |Q_S(q)−Q_T(q)|、0<q≤1、
  Q(q)=inf{x:F(x)≥q}のleft generalized inverse、同値は同じ値を返す。補間法を黙って変えない。
* clinical主損失は未定義のまま理由を保存する。net benefit等の式・重み・thresholdをこの文書では導入しない。

全metricにtask_id、対象hash/query順序hash、target/X、arm、population、単位、重み、方向、
定義版、status、total_support、scored_supportを対応づける。distribution/dependenceはS/T各支持も保存する。
支持0はempty_support/value=null/scored_support=0。既知分母0をnullで消さず、分母不明はnullと理由を持つ。
未実施はnot_evaluated/value=nullと具体理由を持つ。失敗値を0で補わない。
許容差は主損失の単位で確認前に決める。現例は科学的許容差未提供のためnull+理由であり、合格判定を出さない。
比較増分はΔ_loss=L(B)−L(B+S)を正改善とする。accuracy増分はacc(B+S)−acc(B)。
絶対accuracy .99→.99は高い絶対accuracyと増分0を同時に示す。

## 分類descriptorへの参照とpolicy adapter

現行の型正本は `methods/common/attribute_prediction.py` の AttributePredictionBatchV2、
評価専用MetricResultV2は `aia_evaluation.py` にある。L06-W01の受入文書
`attribute_prediction_v2.md` が、原統合記述の両型common配置を明示調整している。
将来の共通 `methods/common/prediction_metrics.py` は共有reader/式を一度持ち、utility側がtask/game権限と
以下のS01-W02政策をadapterにする。型が存在しても、このutility adapter、metrics、workflowが接続済みとは限らない。
現行型のtag/class_order/ontologyとS01のoutput_kind/class_axis/Uは、将来明示mappingを保存する。
現行AIAの別政策をutilityへ暗黙適用しない。hard/soft descriptorの共通fieldはtask_id、query順序hash、target、
output_kind、class_axis、positive_class、decision_rule、probability_atol、clip_policy、metric_id、loss_direction、status、支持。

S01政策: 公開schema又は許可fitのsource/role/hashから順序付きtyped Uを固定し、T truthで増やさない。
hard_labelはN個のU内値、class_probabilityはN×|U|でaxis=U。finite float64、各値[0,1]、
abs(row sum−1)≤1e-12/rtol=0を要求し、自動再正規化をしない。不正はinvalid_prediction/null/scored_support=0。
soft→hardは宣言argmax、tieはUの先頭。hard-onlyから確率を作らず、確率lossはprobability_required。
U内のfit未観測classは0列で整列、single-class fitは観測classへのone-hotとfallbackflagを保存する。
truthにU外があれば全batchのclassification metricがtruth_outside_declared_universe/null/scored_support=0。
total/in_universe/unknown_truth/fit_unseen_in_universe支持を全て残し、既知行だけへ黙って切り替えない。
|U|=1の確率lossはdegenerate_class_universe、hard accuracy/errorは定義可能なら採点する。

utilityのeps=1e-15は検査後のloss評価clipでありraw pを保存する。
AIA raw loglossのp_true=0の+∞政策、旧AIA point-only未知truthを誤答とする政策、
別のdtype依存clip政策をこのutility規約と混ぜない。epsはDP epsilon、row和atol、主損失の許容差とも別である。
形式/定義一致だけでclass意味や実入力への束縛が認証されるわけではない。

## 紙上参照と拒否例

sidecarのhand_oraclesは全て人工の有限紙上参照で、実験結果ではない。
truth[0,2]/pred[1,1]のMAE=RMSE=1。U=[0,1]、positive1、p=[.25,.75]、truth1ならbinary Brier=.0625、
unhalved multiclass Brier=.125、logloss=−ln(.75)。loglossの小数近似は計算せず式を保持する。
U=[0,1]、fit=[0]、truth1はone-hot[1,0]、fit-unseen支持1、binary Brier1、loss=−ln(1e-15)。
truth[0,2]はU外を含むため全batch未採点、total2/inU1/unknown1を残す。
hard[1,0]/truth[1,1]はaccuracy/error=.5、確率lossはprobability_required。
S/T周辺が共に半々でも、T={(0,0),(1,1)}とS={(0,1),(1,0)}はCov=+.25対−.25で絶対差.5、
E[XY]=.5対0で差.5。周辺frequency L1=0だけでは依存再現を示さない。
分位点例T=[0,0,2,2],S=[0,1,1,2],q=.5は0対1、絶対差1。

拒否例はtarget∈X、metric未宣言、目的空欄、実validation=trueでpure_TSTR、
clinicalをaccuracyからcompletedへ昇格、空値に未実施理由なし、T truthからU追加を含む。
不正soft [.6,.6]はrow和、[-.1,1.1]はrange、非finiteはfinite理由、axis/shape不一致も拒否する。
[.5,.5000000000005]は許容差内でraw保持、[.5,.500000000005]は拒否する。
これらは独立読者の紙上照合であり、未実装validatorのテスト成功と表現しない。

## 現行実装・未実施・互換性

現行release_study.validate_config/_downstreamはtarget/known_columns分離、B由来encoding、
Ridge(alpha)/LogisticRegression(C)の点予測とsingle-class label fallbackを持つ。
runはB対B+Sのcontrol点予測を全予測seal後にattribute.attribute_metricsで採点する。
alphaとCの数値は正則化の同じ強さを意味しない。metric_definitionsはopt-in metadataでありsoft utility readerではない。
上記全用途/arm/soft/臨床便益を既実装とはしない。現在sourceの正確なhash/ASTと独自設定を私有reviewへ束縛する。
実行時のROOT source/claim-registry対応、実データhash、実時点資料はlate bindingが必要で、現sidecarではnull+理由。

既存release_study.run/validate_config/_downstream、release-study CLI、generalization-v1の厳格fields/返値を保持する。
凍結run/checkpoint/receipt bytesを変えず、旧source anchorへ新sourceを当てない。変更sourceで旧lockを再開せず、
元snapshot環境から再開する。追加schemaは新規run用で、旧runを暗黙変換しない。
本protocolでfit、metric、数値oracle、実データ実験、CLI接続を実行しない。
formal DP epsilon/deltaはnull/unknown。utility、忠実度、UEM0、非攻撃成功からMIA不可能性やDP保証を推論しない。
人口一般化、独立性、臨床有効性、公式scoreは別の証拠を必要とする。

S01-W02の共有core/utility adapter、S03-W01/W02の分割とcontroller、S01-W03のdomain/原典、
V08-W01の外部metrology対応はそれぞれ未提供条件・次のsource-bound reviewを持つ。
一般用途は臨床の未確定を待たず進める。原packageのS01-W03/V08-W01や他の原workをこの文書だけで完了認定しない。

## 自己完結した機械可読paper protocol全文

以下のfence内部は上記repository sidecarとbyte一致する。数値は人工紙上参照だけで、実測結果ではない。

<!-- s01-paper-protocol -->
```json
{
  "schema_version": "shadow-zoo-utility-study-protocol-v1",
  "work_id": "S01-W01",
  "origin": "Cup/Zoo original protocol; original S01-W01 and S01-W02 policies",
  "execution": {"executable": false, "method_connection_approved": false, "scientific_execution_performed": false, "future_controller_schema": "shadow-zoo-utility-study-v1", "reason": "Paper contract only; S01-W02 and S03 workflow source-bound reviews remain separate."},
  "actual_bindings": {"root_source": null, "dataset_hash": null, "query_order_hash": null, "claim_registry_key": null, "reason": "ROOT runtime source, permitted data, ordered queries and claim registry require explicit late binding before a new run."},
  "formal_privacy": {"epsilon": null, "delta": null, "status": "unknown", "reason": "No mechanism-specific DP evidence is established by this utility protocol."},
  "input_roles": {
    "B": {"fit": ["B"], "preprocessing_fit": ["B"], "validation": "declared B partition or fixed settings", "prediction": "T.X", "truth": "T.truth after prediction seal"},
    "S": {"fit": ["S_train"], "preprocessing_fit": ["S_train"], "validation": "S_validation or fixed settings; real validation must be separately disclosed", "prediction": "T.X", "truth": "T.truth after prediction seal"},
    "B+S": {"fit": ["B", "S_train"], "preprocessing_fit": ["B", "S_train"], "validation": "declared permitted partitions and tuning budget", "prediction": "T.X", "truth": "T.truth after prediction seal", "variant_rule": "B-only encoding is an explicit different preprocessing setting"},
    "real-train": {"fit": ["real_train"], "preprocessing_fit": ["real_train"], "validation": "declared real_validation or fixed settings", "prediction": "T.X", "truth": "T.truth after prediction seal"}
  },
  "descriptor_reference": {
    "type_owner": "src/shadow_zoo/methods/common/attribute_prediction.py",
    "evaluation_type_owner": "src/shadow_zoo/aia_evaluation.py",
    "accepted_owner_adjustment": "docs/attribute_prediction_v2.md keeps MetricResultV2 and truth evaluation outside methods/common; original integration wording is not the actual owner layout",
    "type_version": "attribute-prediction-batch-v2",
    "planned_calculation_owner": "src/shadow_zoo/methods/common/prediction_metrics.py",
    "utility_policy_owner": "S01-W02",
    "connection_status": "not_connected_by_this_work",
    "mapping_status": "explicit adapter from tag/class_order/ontology to output_kind/class_axis/U required before utility connection",
    "shared_fields": ["task_id", "query_order_hash", "target", "output_kind", "class_axis", "positive_class", "decision_rule", "probability_atol", "clip_policy", "metric_id", "loss_direction", "status", "total_support", "scored_support"],
    "fixed_universe": {"ordered": true, "typed": true, "sources": ["public_schema", "permitted_fit"], "source_role_hash_required": true, "truth_expansion": false, "fit_unseen_class_probability": 0, "single_class_fallback": "one_hot_observed_class_with_flag"},
    "output_kinds": {"hard_label": "N typed labels in U", "class_probability": "N by |U| finite float64, class_axis equals U"},
    "probability_validation": {"minimum": 0, "maximum": 1, "probability_atol": 1e-12, "rtol": 0, "renormalize": false, "raw_probability_retained": true},
    "soft_to_hard": {"rule": "declared_argmax", "tie": "first_in_U"},
    "hard_to_soft": {"permitted": false, "status": "probability_required", "value": null, "scored_support": 0},
    "logloss": {"base": "natural", "epsilon": 1e-15, "clip_stage": "loss_only_after_probability_validation", "policy_id": "utility.protocol.class.clipped_logloss_eps_1e-15.v1", "not_dp_epsilon": true},
    "binary_brier": {"positive_class_required": true, "formula": "mean((p_positive-I[y=positive])^2)"},
    "multiclass_brier": {"formula": "mean(sum_j((p_j-I[y=j])^2))", "scale_by_half": false},
    "outside_universe_truth": {"scope": "whole_batch_all_classification_metrics", "status": "truth_outside_declared_universe", "value": null, "scored_support": 0, "retain_counts": ["total_support", "in_universe_support", "unknown_truth_support", "fit_unseen_in_universe_support"], "silently_drop_rows": false},
    "singleton_universe": {"probability_loss_status": "degenerate_class_universe", "probability_loss_value": null, "probability_loss_scored_support": 0, "hard_metrics": "score_if_defined"},
    "policy_differences": ["AIA raw logloss positive infinity is a separate policy", "Legacy AIA point-only unknown truth counting is not this utility whole-batch policy", "Other dtype-dependent clip policies are not utility epsilon=1e-15"]
  },
  "metric_definitions": [
    {"id": "utility.protocol.point.mae.v1", "formula": "sum(abs(pred-truth))/N", "unit": "target_unit", "direction": "minimize", "implemented_by_this_work": false},
    {"id": "utility.protocol.point.rmse.v1", "formula": "sqrt(sum((pred-truth)^2)/N)", "unit": "target_unit", "direction": "minimize", "implemented_by_this_work": false},
    {"id": "utility.protocol.class.error.v1", "formula": "1-correct/N", "unit": "dimensionless", "direction": "minimize", "implemented_by_this_work": false},
    {"id": "utility.protocol.class.accuracy.v1", "formula": "correct/N", "unit": "dimensionless", "direction": "maximize", "implemented_by_this_work": false},
    {"id": "utility.protocol.class.binary_brier.v1", "formula": "mean((p_positive-I[y=positive])^2)", "unit": "dimensionless", "direction": "minimize", "implemented_by_this_work": false},
    {"id": "utility.protocol.class.multiclass_brier.v1", "formula": "mean(sum_j((p_j-I[y=j])^2))", "unit": "dimensionless", "direction": "minimize", "implemented_by_this_work": false},
    {"id": "utility.protocol.class.clipped_logloss_eps_1e-15.v1", "formula": "mean(-ln(clip(p_true,1e-15,1-1e-15)))", "unit": "nat", "direction": "minimize", "implemented_by_this_work": false},
    {"id": "utility.protocol.dependence.covariance_abs_gap.v1", "formula": "abs(Cov_S-Cov_T); Cov=mean((x-mean(x))*(y-mean(y))); ddof=0", "unit": "x_unit*y_unit", "direction": "minimize", "implemented_by_this_work": false},
    {"id": "utility.protocol.dependence.interaction_abs_gap.v1", "formula": "abs(mean_S(h(x,y))-mean_T(h(x,y)))", "unit": "declared_h_unit", "direction": "minimize", "implemented_by_this_work": false},
    {"id": "utility.protocol.distribution.frequency_l1.v1", "formula": "sum_u_in_fixed_U(abs(p_S(u)-p_T(u)))", "unit": "dimensionless", "direction": "minimize", "implemented_by_this_work": false},
    {"id": "utility.protocol.distribution.quantile_abs_gap.v1", "formula": "abs(Q_S(q)-Q_T(q)); Q(q)=inf{x:F(x)>=q}; 0<q<=1", "unit": "column_unit", "direction": "minimize", "implemented_by_this_work": false}
  ],
  "task_common_contract": {
    "query_unit": "record",
    "weighting": "equal_record; no population independence certified",
    "purpose_required": true,
    "direct_target_in_X": "reject",
    "undeclared_metric": "reject",
    "prediction_timing": "permitted fit/validation -> model and U freeze -> T.X predict -> prediction seal -> T.truth score",
    "future_information": "reject when known; semantic/timing provenance must be supplied, not inferred from names",
    "empty_support": {"status": "empty_support", "value": null, "total_support": 0, "scored_support": 0},
    "unmeasured_support": {"total_support": null, "scored_support": null, "reason": "no empirical data evaluated"},
    "known_denominator_zero": "retain 0 count, undefined rate null",
    "increment": {"loss": "L(B)-L(B+S)", "accuracy": "acc(B+S)-acc(B)", "positive_means": "improvement", "absolute_utility_separate": true},
    "automatic_cross_task_aggregate": false,
    "catalog_numerical_ceiling": null
  },
  "tasks": [
    {"task_id": "regression.value.background", "task_type": "regression", "purpose": "Estimate background-trained point prediction error on declared T", "target": "value", "X": ["x"], "arm": "B", "estimand": "equal-record expected absolute point error conditional on permitted B and registered T population", "evaluation_population": "declared_T_not_yet_supplied", "unit": "toy_value_unit_declared_unverified", "main_loss": "utility.protocol.point.mae.v1", "metrics": ["utility.protocol.point.mae.v1", "utility.protocol.point.rmse.v1"], "direction": "minimize", "tolerance": {"value": null, "unit": "toy_value_unit", "reason": "purpose-specific tolerance not supplied; no pass/fail claim"}, "query_unit": "record", "real_validation_used": false, "validation_use": "fixed settings in this paper example", "label": "background_training", "prediction_time": "before T.truth access; actual timing provenance not supplied", "status": "not_evaluated", "value": null, "reason": "paper contract; S01-W02/S03 utility connection and real T absent"},
    {"task_id": "regression.value.synthetic", "task_type": "regression", "purpose": "Estimate synthetic-only point prediction error on declared T", "target": "value", "X": ["x"], "arm": "S", "estimand": "equal-record expected absolute point error conditional on S_train and registered T population", "evaluation_population": "declared_T_not_yet_supplied", "unit": "toy_value_unit_declared_unverified", "main_loss": "utility.protocol.point.mae.v1", "metrics": ["utility.protocol.point.mae.v1", "utility.protocol.point.rmse.v1"], "direction": "minimize", "tolerance": {"value": null, "unit": "toy_value_unit", "reason": "purpose-specific tolerance not supplied; no pass/fail claim"}, "query_unit": "record", "real_validation_used": false, "validation_use": "S_validation or fixed settings only", "label": "pure_TSTR", "prediction_time": "before T.truth access; actual timing provenance not supplied", "status": "not_evaluated", "value": null, "reason": "paper contract; synthetic-only learner/preprocessor connection absent"},
    {"task_id": "regression.value.augmented", "task_type": "regression", "purpose": "Estimate declared background-plus-synthetic point prediction error", "target": "value", "X": ["x"], "arm": "B+S", "estimand": "equal-record expected absolute error conditional on B plus S_train and common registered T", "evaluation_population": "same_declared_T_not_yet_supplied", "unit": "toy_value_unit_declared_unverified", "main_loss": "utility.protocol.point.mae.v1", "metrics": ["utility.protocol.point.mae.v1", "utility.protocol.point.rmse.v1"], "direction": "minimize", "tolerance": {"value": null, "unit": "toy_value_unit", "reason": "purpose-specific tolerance not supplied; no pass/fail claim"}, "query_unit": "record", "real_validation_used": false, "validation_use": "fixed settings in this paper example", "label": "background_plus_synthetic", "prediction_time": "before T.truth access; actual timing provenance not supplied", "status": "not_evaluated", "value": null, "reason": "paper contract; future controller and permitted source binding absent"},
    {"task_id": "regression.value.real_reference", "task_type": "regression", "purpose": "Estimate real-training reference error with disclosed real validation", "target": "value", "X": ["x"], "arm": "real-train", "estimand": "equal-record expected absolute error conditional on real_train and declared real_validation selection", "evaluation_population": "declared_separate_T_not_yet_supplied", "unit": "toy_value_unit_declared_unverified", "main_loss": "utility.protocol.point.mae.v1", "metrics": ["utility.protocol.point.mae.v1", "utility.protocol.point.rmse.v1"], "direction": "minimize", "tolerance": {"value": null, "unit": "toy_value_unit", "reason": "purpose-specific tolerance not supplied; no pass/fail claim"}, "query_unit": "record", "real_validation_used": true, "validation_use": "real_validation; source/labels and tuning budget required before execution", "label": "real_training_with_real_validation", "prediction_time": "before T.truth access; actual timing provenance not supplied", "status": "not_evaluated", "value": null, "reason": "permitted real_train/real_validation/T and provenance unavailable"},
    {"task_id": "class.outcome.synthetic", "task_type": "classification", "purpose": "Estimate synthetic-only outcome classification losses with fixed U", "target": "outcome", "X": ["x"], "arm": "S", "estimand": "equal-record classification losses on declared T under utility fixed-universe policy", "evaluation_population": "declared_T_not_yet_supplied", "unit": "dimensionless; logloss separately nat", "main_loss": "utility.protocol.class.error.v1", "metrics": ["utility.protocol.class.error.v1", "utility.protocol.class.accuracy.v1", "utility.protocol.class.binary_brier.v1", "utility.protocol.class.multiclass_brier.v1", "utility.protocol.class.clipped_logloss_eps_1e-15.v1"], "direction": "minimize", "tolerance": {"value": null, "unit": "dimensionless", "reason": "purpose-specific tolerance not supplied; no pass/fail claim"}, "query_unit": "record", "real_validation_used": false, "validation_use": "S_validation or fixed settings only", "label": "pure_TSTR", "prediction_time": "before T.truth access and after fixed U; actual timing provenance not supplied", "classification": {"descriptor_ref": "#/descriptor_reference", "U": [0, 1], "positive_class": 1, "U_source": "hypothetical public toy schema", "U_source_hash": null, "U_hash_reason": "no actual dataset or declaration bound", "output_kind": "class_probability", "decision_rule": "argmax_first_in_U", "observed_fit_classes": null}, "status": "not_evaluated", "value": null, "reason": "S01-W02 utility adapter and actual permitted data/source audit absent"},
    {"task_id": "dependence.xy.synthetic", "task_type": "dependence", "purpose": "Detect loss of declared pairwise dependence despite equal marginals", "target": "y", "X": ["x"], "arm": "S", "estimand": "absolute covariance and h(x,y)=x*y moment differences between S and registered evaluation T", "evaluation_population": "declared_T_not_yet_supplied", "unit": "x_unit*y_unit_declared_unverified", "main_loss": "utility.protocol.dependence.covariance_abs_gap.v1", "metrics": ["utility.protocol.dependence.covariance_abs_gap.v1", "utility.protocol.dependence.interaction_abs_gap.v1"], "direction": "minimize", "tolerance": {"value": null, "unit": "x_unit*y_unit", "reason": "purpose-specific tolerance not supplied; no pass/fail claim"}, "query_unit": "record", "real_validation_used": false, "validation_use": "none; fixed descriptive statistic", "label": "synthetic_distribution_comparison", "prediction_time": "no predictor; statistic and column pair fixed before T access", "dependence": {"ddof": 0, "interaction": "x*y", "missing_policy": "reject_or_reasoned_undefined; no silent row removal"}, "status": "not_evaluated", "value": null, "reason": "new statistic connection requires S01-W02 review; no empirical S/T"},
    {"task_id": "distribution.x.synthetic", "task_type": "distribution", "purpose": "Estimate marginal fidelity separately from dependence and prediction", "target": "x", "X": [], "arm": "S", "estimand": "fixed-universe marginal frequency L1 and declared q quantile absolute gaps between S and T", "evaluation_population": "declared_T_not_yet_supplied", "unit": "frequency dimensionless; quantile x_unit separately", "main_loss": "utility.protocol.distribution.frequency_l1.v1", "metrics": ["utility.protocol.distribution.frequency_l1.v1", "utility.protocol.distribution.quantile_abs_gap.v1"], "direction": "minimize", "tolerance": {"value": null, "unit": "dimensionless", "reason": "purpose-specific tolerance not supplied; no pass/fail claim"}, "query_unit": "record", "real_validation_used": false, "validation_use": "none; statistic fixed before T access", "label": "synthetic_distribution_comparison", "prediction_time": "no predictor; fixed statistic before T access", "distribution": {"frequency_U": [0, 1, 2], "q": 0.5, "quantile": "left_generalized_inverse", "ties": "same_value", "unknown_value": "reasoned_undefined_no_silent_drop"}, "status": "not_evaluated", "value": null, "reason": "S01-W02 statistic connection and empirical S/T not supplied"},
    {"task_id": "clinical.outcome.intervention", "task_type": "clinical", "purpose": "Reserve a separate clinical intervention benefit task for the same outcome target", "target": "outcome", "X": ["x"], "arm": "S", "estimand": "pending endpoint/horizon/intervention/censoring/case-mix domain definition", "evaluation_population": "pending facility and patient eligibility", "unit": "unknown", "main_loss": null, "metrics": [], "direction": null, "tolerance": {"value": null, "unit": "unknown", "reason": "clinical weights, threshold, endpoint and benefit scale not defined"}, "query_unit": "pending_patient_or_episode_domain_spec", "real_validation_used": null, "validation_use": "unknown until domain specification", "label": "pending_clinical_design", "prediction_time": "pending observation timeline; no future-information claim", "status": "pending_domain_spec", "value": null, "reason": "S01-W03 endpoint/horizon/roles/weights/timing and source/domain review not supplied", "reference_status": "pending_reference", "reference_reason": "No clinical benefit formula or author implementation is adopted or acquired in this unit", "next_condition": "domain expert specification and selected original formula/implementation pinned and reviewed"}
  ],
  "hand_oracles": [
    {"id": "paper.regression", "evidence_kind": "hypothetical_hand_calculation", "truth": [0, 2], "prediction": [1, 1], "expected": {"mae": 1, "rmse": 1, "support": 2}, "derivation": "absolute errors 1,1; squared errors 1,1"},
    {"id": "paper.class.soft", "evidence_kind": "hypothetical_hand_calculation", "U": [0, 1], "positive_class": 1, "p": [0.25, 0.75], "truth": 1, "expected": {"binary_brier": 0.0625, "multiclass_brier_unhalved": 0.125, "logloss_expression": "-ln(.75)", "support": 1}, "derivation": "(.75-1)^2=1/16; (.25-0)^2+(.75-1)^2=1/8"},
    {"id": "paper.class.fit_unseen", "evidence_kind": "hypothetical_hand_calculation", "U": [0, 1], "observed_fit": [0], "truth": [1], "fallback_p": [[1, 0]], "expected": {"accuracy": 0, "binary_brier": 1, "logloss_expression": "-ln(1e-15)", "total_support": 1, "in_universe_support": 1, "unknown_truth_support": 0, "fit_unseen_in_universe_support": 1, "scored_support": 1}},
    {"id": "paper.class.unknown", "evidence_kind": "hypothetical_hand_calculation", "U": [0, 1], "truth": [0, 2], "expected": {"all_class_metrics_value": null, "status": "truth_outside_declared_universe", "total_support": 2, "in_universe_support": 1, "unknown_truth_support": 1, "scored_support": 0}},
    {"id": "paper.class.hard_only", "evidence_kind": "hypothetical_hand_calculation", "U": [0, 1], "truth": [1, 1], "hard": [1, 0], "expected": {"accuracy": 0.5, "error": 0.5, "hard_scored_support": 2, "probability_loss": null, "probability_loss_status": "probability_required", "probability_loss_scored_support": 0}},
    {"id": "paper.class.singleton", "evidence_kind": "hypothetical_hand_calculation", "U": [0], "truth": [0], "p": [[1]], "expected": {"accuracy": 1, "hard_scored_support": 1, "probability_loss": null, "probability_loss_status": "degenerate_class_universe", "probability_loss_scored_support": 0}},
    {"id": "paper.class.tie", "evidence_kind": "hypothetical_hand_calculation", "U": [0, 1], "p": [[0.5, 0.5]], "expected": {"hard": [0], "decision_rule": "argmax_first_in_U"}},
    {"id": "paper.class.row_tolerance", "evidence_kind": "hypothetical_boundary", "accepted_raw": [0.5, 0.5000000000005], "rejected_raw": [0.5, 0.500000000005], "expected": {"accepted_kept_raw": true, "rejected_reason": "row_sum", "renormalize": false}},
    {"id": "paper.dependence", "evidence_kind": "hypothetical_hand_calculation", "T": [[0, 0], [1, 1]], "S": [[0, 1], [1, 0]], "equal_record_weight": true, "expected": {"marginal_frequency_l1": 0, "cov_T_ddof0": 0.25, "cov_S_ddof0": -0.25, "cov_absolute_gap": 0.5, "interaction_T": 0.5, "interaction_S": 0, "interaction_absolute_gap": 0.5}, "derivation": "each mean=1/2; mean(x*y) is 1/2 vs 0; subtract mean(x)*mean(y)=1/4"},
    {"id": "paper.quantile", "evidence_kind": "hypothetical_hand_calculation", "T": [0, 0, 2, 2], "S": [0, 1, 1, 2], "q": 0.5, "expected": {"left_quantile_T": 0, "left_quantile_S": 1, "absolute_gap": 1}},
    {"id": "paper.absolute_vs_increment", "evidence_kind": "hypothetical_hand_calculation", "accuracy_B": 0.99, "accuracy_B_plus_S": 0.99, "expected": {"loss_B": 0.01, "loss_B_plus_S": 0.01, "loss_improvement": 0, "accuracy_improvement": 0, "absolute_accuracy": "high .99 in both arms; no incremental benefit"}},
    {"id": "paper.empty", "evidence_kind": "hypothetical_contract", "N": 0, "expected": {"value": null, "status": "empty_support", "total_support": 0, "scored_support": 0}}
  ],
  "negative_contract_cases": [
    {"id": "reject.target_overlap", "mutation": {"target": "outcome", "X": ["x", "outcome"]}, "expected": "reject_direct_target_overlap"},
    {"id": "reject.metric", "mutation": {"main_loss": "undeclared_metric"}, "expected": "reject_undeclared_metric"},
    {"id": "reject.purpose", "mutation": {"purpose": ""}, "expected": "reject_missing_purpose"},
    {"id": "reject.tstr", "mutation": {"arm": "S", "real_validation_used": true, "label": "pure_TSTR"}, "expected": "reject_concealed_real_validation"},
    {"id": "accept.disclosed_validation", "mutation": {"arm": "S", "real_validation_used": true, "label": "synthetic_training_with_real_validation"}, "expected": "contract_permitted_with_explicit_sources_and_budget; not evaluated"},
    {"id": "reject.clinical_from_accuracy", "mutation": {"clinical_value_from": "classification_accuracy", "clinical_status": "completed"}, "expected": "reject_unsupported_clinical_benefit"},
    {"id": "reject.reason", "mutation": {"value": null, "reason": null}, "expected": "reject_missing_unperformed_reason"},
    {"id": "reject.truth_universe", "mutation": {"U_source": "T.truth"}, "expected": "reject_truth_derived_universe"},
    {"id": "reject.row_sum", "mutation": {"p": [[0.6, 0.6]]}, "expected": "invalid_prediction.row_sum"},
    {"id": "reject.range", "mutation": {"p": [[-0.1, 1.1]]}, "expected": "invalid_prediction.range"},
    {"id": "reject.nonfinite", "mutation_description": "nonfinite probability; no nonfinite JSON literal stored", "expected": "invalid_prediction.finite"},
    {"id": "reject.axis", "mutation": {"U": [0, 1], "class_axis": [1, 0]}, "expected": "invalid_prediction.class_axis; explicit recorded reindex is a separate operation"},
    {"id": "reject.shape", "mutation": {"U": [0, 1], "p": [[1]]}, "expected": "invalid_prediction.shape"}
  ],
  "remaining_catalog": [
    {"candidate": "S01-W02 utility learners and metrics", "status": "not_connected", "reason": "separate implementation and original-source/backend audit required", "next_condition": "shared core and each utility setting reviewed before execution"},
    {"candidate": "S03-W01/W02 utility split/controller", "status": "not_implemented_by_this_work", "reason": "separate original workflow ownership", "next_condition": "task/role/source contracts and original feature acceptance completed"},
    {"candidate": "S01-W03 clinical utility", "status": "pending_domain_spec", "reason": "clinical role/endpoint/horizon/weights/primary reference unavailable", "next_condition": "domain review and acquired selected primary formula/implementation"},
    {"candidate": "V08-W01 external metrology", "status": "not_approved_by_this_work", "reason": "separate external metadata/provenance contract", "next_condition": "versioned original tool and Zoo adapter review"},
    {"candidate": "additional metrics and mechanisms", "status": "catalog_open", "reason": "each proposal records its actual unavailable evidence or implementation condition", "next_condition": "proposal-specific specification and source-bound review; no existing-method performance prerequisite"}
  ],
  "compatibility": {"legacy_apis_unchanged": ["release_study.run", "release_study.validate_config", "release_study._downstream", "release-study CLI", "generalization-v1 strict fields and returns"], "new_schema_new_run_only": true, "frozen_run_bytes_preserved": true, "old_receipt_conversion": false, "changed_source_old_lock": "reject mismatch; resume from original source snapshot"},
  "validation": {"kind": "independent_static_paper_review", "runtime_expected": false, "no_method_or_metric_execution": true, "scope": "five task input rights, estimands, refutations, original requirements, all concrete settings and handwritten references; no empirical or clinical validity"}
}
```

## 追加 API: utility-split-v1（S03-W01）

この節は上記 S01-W01 の文書 bytes を保存した追記であり、Zoo 独自の分割仕様である。
原典は計画 themes/S.json の S03-W01 全文、WP-dataset_identity-03、上記 paper protocol の
input_roles・task_common_contract・compatibility。論文再現や臨床データ認証ではない。
`utility_contracts.prepare_utility_split` は実験 controller から独立した metadata-only API。
`release_study`、generalization-v1、旧 CLI・receipt・source lock の変更や変換は行わない。
後続 controller/learner は別単位で接続する。

入力は厳密版 `utility-split-v1` の manifest、既存 `validate_provenance` が返した
`ValidatedProvenance`、manifest 外から評価者が渡す role authority、取得済み custody・dictionary・
identity の bytes。provenance は評価者が権限を持つ root と loader が実際に読んだ CSV bytes に
既存の検証を適用する。追加 API は loader/code を dispatch しない。
各 role の provenance role・artifact ID・source SHA256 を loaded map と照合する。
外部 authority は provenance role・source SHA256・許可目的を結ぶ。authority の SHA256 も結果へ残す。
この整合検査は、呼出者の権限、取得元の真正性、実在人物の同一性を認証するものではない。
実データでその主張を行うには、取得元・権限主体による別の実証が必要である。

manifest は game・arm・provenance SHA256・record namespace・custody/dictionary artifact ID、
role ごとの source と目的および record 配列、preprocessing/universe reference、target・features、
prediction/endpoint UTC 時点を持つ。record は exact record ID、宣言 entity ID、facility ID、
observed_at、available_at を持つ。entity/facility/time の不明値は null であり勝手に補わない。
施設や corpus/source の共有から人物共有を推定しない。文字列は無変換で比較し、strip・casefold・
Unicode 正規化や別名推定を行わない。全 role の T との record 交差は拒否する。
D、B、V_u、V_g、fit、selection、calibration、replacement_control、S/real の学習・調整分割を区別し、
T は evaluation だけ、replacement_control はその用途だけを許可する。

custody は既存 provenance の `row_map` artifact に SHA256 と byte 数で結び付けた
`{record_namespace, roles}`。roles の record metadata は manifest と完全一致を要求する。
dictionary は同じ provenance の schema_dictionary_ids に登録された artifact bytes の
`{columns: {column: {role, copy_of, available_at}}}`。identity は既存 group_identity の
mapping_artifact_id の identity_map bytes の `{namespace, record_entities}`。
role source、取得来歴、共通 namespace と既存 graph を再利用し、別の来歴 codec は導入しない。
元データからこれら metadata を作る処理・意味づけの正しさは入力主体の責任として明示する。

* `record_disjoint`: T と全ての非 T record の非交差を検査する。entity が未提供でも合法な
  record-only synthetic fixture を扱える。人物独立性の主張は行わない。
* `independent_patient`: group_identity の unit=person と declared/verified 状態、
  source-bound identity map が全 record を覆うことを要求し、T entity と全非 T entity の
  交差を拒否する。同じ人物の別受診 record もこの交差となる。宣言された系譜の検査であり、
  物理的患者独立性の認証ではない。取得元の系譜が不足する実データはこの game で止まる。
* `future_visit`: 同じ source-bound entity の共有を明示的に許す。全 record の UTC 時点を要求し、
  共有 entity の非 T 観測が全 T 観測より厳密に前で、可視時点も prediction および T 観測までに
  あることを要求する。全非 T の既知 available_at は prediction を超えてはならない。
  available_at は observed_at より前にはできない。endpoint は prediction より前にはできない。

前処理と class universe の fit reference は独立に明示する。S arm は S_train、B は B、
real-train は real_train だけ。B+S は B/S_train の空でない宣言部分集合であり、B-only encoding も
明示された別設定として残す。reference は fit を許可した role のみで、T は常に拒否する。
これは学習器・scale・U を実際に fit する機能ではなく、その前段の権限検査である。

X は dictionary role=feature のみ。直接 target、copy_of を辿った target/endpoint、copy cycle、
prediction 後に利用可能な特徴は拒否する。列名や相関による推測は使用しない。
未宣言列・未知 role・不正時点・不足した権限/来歴・異なる source bytes は reason code 付きで停止する。
結果 `UtilitySplitManifest` は immutable private snapshot と識別子を除いた public_summary を持つ。
public_summary は record 数と宣言検査 scope を示し、physical_people_independence と
source_authenticity は `not_established_by_validator`、runtime_connected は false とする。

有限 fixture の具体引数・全 byte 入力・期待判定は新 test の `concrete_settings()` で列挙する。
これは候補 module を import しない metadata 関数であり、監査者は実行前に全設定を固定できる。
`execute_setting` が既存 provenance 検証と追加 prepare を実際に呼ぶ。新実装 bytes と全設定は
source-bound review 後にのみ実行する。copy と独立 wheel は別環境で同じ有限設定を検証する。
fixture は人工 metadata の判定を示し、実 TSTR 性能、臨床妥当性、実取得元の identity/timing
真正性の証拠として使用しない。
