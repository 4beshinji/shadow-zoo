# 支持単位と集約descriptor（Z02-W01）

Zoo独自spec `shadow-zoo-metric-support-v2`。原仕様は2026-10-18計画Z02-W01と
WP-score_semantics-01。既存の計算結果へ明示的に支持・identity・重み・出典を付ける。
`metric_support.py` がこの型の正本で、既存のscore/calibrateの数値と設定は保持する。
旧runは元source/lockで再開する。新metadataは新しいsidecar/outputへ保存する。

## 分母の単位

`validate_support(dict)` は次の9fieldを検証し、切り離したcopyを返す。
`unit`, `count`, `record_count`, `unique_queries`, `extended_scores`, `releases`,
`declared_populations`, `independence_evidence_ref`, `unavailable_reason`。

unitは `record/group/class_pair/fold/release/population`。countはその分母単位の件数で、
metricの物理単位とは別である。counterは非負整数又はnull。boolや数値文字列を整数へ変換しない。
未知counterがあればunavailable_reasonを必須とし、未知を0又は他counterから補完しない。

両counterが既知の場合、recordはcount==record_count、groupはcount<=record_count、
releaseはcount==releases、populationはcount==declared_populationsを検査する。
class_pair数はrecord数を超えることも0になることもある。foldのcountは実際に観測したfold数で、
release数と別に保持する。foldsという追加fieldやfold→releaseの別名変換はない。

宣言人口数と独立性証拠は別である。independence_evidence_refはnull又はartifact ID文字列。
そのIDの存在やcountだけでは独立性を認証しない。既知の0支持と未知のnullも区別する。

例として、2foldの旧meanに付ける支持を次のように明示できる。

```python
support = validate_support({
    "unit": "fold", "count": 2, "record_count": 10,
    "unique_queries": 10, "extended_scores": 10,
    "releases": None, "declared_populations": None,
    "independence_evidence_ref": None,
    "unavailable_reason": "legacy_release_and_population_not_recorded",
})
```

fold数は元leaf/キーを検証したcallerが供給する。releaseや人口の欠落を上の2から推測しない。

## Leaf identityと出典

`describe_leaf` は既存のscalar metricと明示identityを結び付ける。
identityはepisode/fold/release/population/family/method/role/target/condition/pair_identity。
episode又はreleaseの少なくとも一方を指定し、未取得のcontextはnullで残す。
source_refは `{artifact: {path, sha256, bytes}, pointer}` 又は理由付きnull。
この層が検査するのは参照の形であり、実bytes/hash連鎖の照合は共通readerが担当する。

query IDはcallerのquery_scopeと合わせてhash化し、同じsource queryをrelease間で重複計上しない。
異なるnamespaceの同名IDを同一queryと推測しない。生のquery rosterは返却descriptorへ入らない。
人口・release identityが未取得なら対応する支持もnull/reasonで残す。

`describe_membership_leaf` はgroup集約後を含む既存のrole rate/positives/supportをbindする。
`describe_attribute_leaf` は既存のrow/group・numeric/categorical点予測値をbindする。
group correct_recordsは行metadataとして保持し、群正答率の分子へ使わない。
AUCは明示されたclass_pair支持をdescribe_leafへ渡せる。AUC reducer自体はB03の責務である。

## 既存値と集約階層

`describe_aggregation` は既存summaryの値をそのまま受け取り、キー付きleaf値と有理数の重みを示す。
policyはequal_fold、equal_group_within_fold_then_equal_fold、
equal_release_within_population_then_equal_population。mean/RMSE/AUCや区間を再計算しない。
欠測leafを黙って除外せずcoverageを残す。二重leaf/fold/releaseキー、family/method/role/target/condition/単位/重みの不一致を拒否する。

TPRが2/2と0/8なら旧equal-fold meanは.5である。
`requested_pooled_rate(..., requested=True)` は既存の整数分子/分母から別metric IDの.2を計算する。
既定のrequested=Falseではpooled値を作らない。群accuracyからcorrect_recordsを使ってpooled率を
逆算しない。9正答行の群と1誤答行の群はgroup support2/record support10/accuracy.5を保持する。

group MAEは群内MAEの群平均、group RMSEは群内MSEの群平均の平方根である。
反復releaseは人口内で平均し、その後人口等重みにする既存generalizationの順序を記述する。
人口平均に実現release noiseが含まれ得ることと、別の再生成層をresampleすることを区別する。

`describe_calibration_pool` は既存の延べscore等重みの混合を記述する。
延べ数、unique query数、release数、宣言人口数、人口別release数、score数に比例する混合重みを残す。
1releaseの人口と3releaseの人口では校正poolの重みが1:3でも、確認summaryは人口等重みでよい。
このdescriptorは閾値や校正混合を変更しない。同じqueryを同じ宣言人口のまま反復してもunique queryと人口を増やさない。

## 呼出し面と他の型との境界

runnerにはdescribe_membership_support_v2、describe_fold_aggregation_v2、
describe_calibration_support_v2を追加する。attribute_evaluationには
 describe_attribute_support_v2、describe_fold_aggregation_v2、groupsには
 describe_membership_support_v2、describe_attribute_support_v2、generalizationには
 describe_membership_support_v2、describe_population_aggregation_v2、
 describe_calibration_support_v2を追加する。各wrapperはmetadata正本へ委譲する。
既存関数の本体、通常の引数、reportのfield、methodの呼出しを変更しない。

Z03 definitionの物理単位、Z02 supportの分母単位、Z08 V1 MetricStatus.context.unitは別契約である。
現在のZ08 V1 context単位はrecord/group/population/query_pair/componentであり、
Z02のfold/release/class_pairをそのまま代入してV1 validatorを広げない。
L06 actual MetricResultV2.supportのrecord/denominator/unknown basisとcanonical型との結合は
Z10 adapterが明示する。Z02はstatus語彙やMetricResultV2を複製・書換えしない。

既存の数値/カテゴリ点予測leafへのdescriptor追加と、L06のtagged結果の対応付けは別である。
この型検査からcreator/custody/時刻・物理identity・独立性・DP・大会得点の保証は生成しない。

## Sourceと検証の範囲

原workの3step・3受入・2検証、互換性、監査、校正重みの変更を別protocolにするriskを維持する。
原実装のrunner.score/calibrate、attribute_evaluation、groups、generalizationと式/分母/権限を照合した。
新kernelはstdlibのみをimportし、4wrapperは明示呼出し時にこのkernelをimportする。
新規methodの接続や外部論文の再現ではなく、Zoo独自の報告metadataである。

rev3の54pytest+6独立群はそのsourceで合格した履歴である。rev4はfold enum追加だけを静的照合し、
新fold境界11件を実行した。旧54件はdeselect、旧6群は実行0。各実行は私有copyのimport元と
source/test hashの前後一致、1worker・数値thread1を記録した。現在projectへの統合は追加の静的照合で、
この文書作成時に既検証fixtureを再実行していない。元run/receipt/sealは不変。
