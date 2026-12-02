# 指標の定義IDと結合契約（Z03-W01）

Zoo独自spec `shadow-zoo-metric-definition-v1`。表示名と数値だけでは推定対象を識別できない。
新しいmetadata exportを明示的に呼ぶ時だけ定義を付ける。既存report、学習値、通常APIの返却値、
凍結artifactとsealは変更しない。新sourceでは従来通りsource guardが働く。

## 登録式とID

revisionは現在1。以下は現時点の定義であり、将来の方式や指標catalogに数量上限を設けない。
accuracy/error/mae/rmseについて、`aia.point_prediction.{record,group}.{metric}` と
`aia.nonmember_prediction.{record,group}.{metric}` を区別する。前者のroleはall/member/rare_member、
後者はnonmember/rare_nonmemberである。点予測を評価しており包含介入の効果を表すIDではない。

record accuracyは `mean_i(1[pred_i=truth_i])`。group accuracyは
`mean_g(mean_i_in_g(1[pred_i=truth_i]))` で、人数や行数へ重みを戻さない。
errorは1−accuracy。record MAEは `mean_i(abs(pred_i-truth_i))`、group MAEは
`mean_g(mean_i_in_g(abs(pred_i-truth_i)))`。record RMSEは
`sqrt(mean_i((pred_i-truth_i)^2))`、group RMSEは
`sqrt(mean_g(mean_i_in_g((pred_i-truth_i)^2)))` であり、群別RMSEの平均とは異なる。
空支持の既存nullはnullのまま保持する。数値計算本体をこのregistryへ複製しない。

`utility.downstream_control.record.{metric}` は明示した下流task/targetのcontrol上の点予測である。
AIA nonmember上の同じtarget予測をこのIDへ読み替えない。
`selector.selection_world_auroc` は各selection world内のmember/nonmember pairについて
P(score_member>score_nonmember)+0.5P(tie)を学習targetとする。未知worldでの性能や包含効果ではない。
既存objective文字列 `selection_world_auc` は明示aliasとして残す。学習数値と既存field名を変更しない。

## 必須contextと結合

定義はschema_version、metric_id/revision、target、role、prediction_kind、unit、weighting、game、
claim_scope、formulaを持つ。targetとgameはcallerが実際の評価から供給する。欠落を列名や同じ値から
推測しない。gameは空でない有限native JSON objectのcanonical snapshotであり、key順だけの違いを除く。
boolと整数のような型差は区別する。宣言gameの内容や実入力への束縛の真正性をこの層では認証しない。

`require_same_definition` は結合前に版・登録内容と全contextの一致を検査する。異なるtarget、role、
unit、weighting、prediction_kind、game、ID/revisionを理由とfield付きで拒否する。
改変されたweightやformulaはdefinition自体が無効である。同じ表示0.8でもこの検査を省略しない。
未知ID/revision/schema版は `unsupported_definition`。別metricへの代用はしない。
bare accuracy/utility/gainからIDを補完しない。定義一致は結合の必要条件であり、評価cohortやsource/予測の
対応・独立性を認証する十分条件ではない。それらは既存のrun/claim/provenance契約が別に束縛する。

## 明示opt-inと互換性

`attribute_evaluation.describe_metrics` は既存のrow/group metric dictを受け取り、callerが宣言した
target/role/numeric/grouped/gameに基づくenvelopeを返す。
`release_study.describe_utility_metrics` は既存の下流control metric dictへ専用IDを付ける。
`learning.describe_selector_objective` はselectorの旧objectiveと新IDを併記する。
いずれも既存fit/score/runへの引数追加や標準出力の変更を行わない。旧reportは読取専用入力である。

attribute/downstream用envelopeはlegacy_metricsをそのまま別copyへ保持し、definitionsを併記する。
`inclusion_effect_inferred=false` はこのmetadata層が包含claimを自動生成しないことを示す。
高いbackground_constant accuracyから因果効果を推論しない。このenvelopeにはcontext_authenticated=falseを残す。
selector用はlegacy_objectiveと単数のdefinitionを持つ専用schemaであり、宣言contextの認証は行わない。
nullを0へ置換しない。boundしたfieldがない場合や非有限/非native数値の場合は理由付きで停止する。
誤ったmetricへ「値が近い」という理由で代替しない。

## 原典・source reviewと受入

本registryとexportは本書を原仕様とするproject-original metadata契約である。
既存式の実装は `attribute.attribute_metrics`、`groups.attribute_metrics`、
`attribute_evaluation.score`、`release_study.run`、`learning.fit_selector` と比較する。
外部論文の新たな再現・新手法の接続を主張しない。完成sourceとlock、既存関数の変更前後AST、
全具体row/group・numeric/categorical・role・control/selector設定と拒否fixtureを監査票へ結ぶ。
source bytes変更後の旧runを通すためにhash guardを弱めない。

有限例は行accuracy2/3対群accuracy1/2、行MAE1/RMSE2対群MAE2/RMSEsqrt8、
同じ表示0.8の異なるcontext、nonmember予測と下流control、空支持、未知版、宣言context改変である。
単体検証と独立copy/wheelで同じ期待値を照合する。これらの通過を性能・独立性・DP保証へ換算しない。
