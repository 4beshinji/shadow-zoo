# Heart Failure: record属性gameのデータカード

このカードは `examples/heart_failure_aia.json` の既存 `release_aia_row` を説明する。
`target=time` のrecord属性推測として利用できる。既存JSON、adapter、`TableSchema`、
入力形式、予測値、凍結runを変更しない。臨床profileの実行時検査は後続Q05-W02であり、
この文書の記入から `clinical_validation=True` を作らない。

## 配布定義と参照版

[UCI Heart Failure Clinical Records](https://archive.ics.uci.edu/dataset/519/heart+failure+clinical+records)
（dataset DOI `10.24432/C5Z89R`、donated 2020-02-04）の
Additional Variable Informationは、`time` を “follow-up period (days)”、
death eventを “if the patient died during the follow-up period (boolean)” と定義する。
この配布定義を `time=追跡期間（日）`、`DEATH_EVENT=追跡中死亡の有無` として用いる。
配布元が示す論文はChicco and Jurman (2020), DOI `10.1186/s12911-020-1023-5` である。
このカードは配布辞書と実装の照合であり、その論文の解析手順の再現や臨床性能の検証ではない。

2026-10-19T00:21:05Zに取得した説明HTMLは207,220 bytes、
SHA-256 `3209b439a7ddc9b617797c1530c61a2948d3e147f55a52799ff8ae143ab23f27`、
HTTP ETag `"s8zcu4"` で固定した。ETagは配布データの版保証ではない。
患者CSVとZIPはこの作業では取得しておらず、実データの行数、個人同一性、
観測時刻、臨床的妥当性を新たに確認したとは扱わない。
配布ページはCC BY 4.0を表示する。実験者は使用する実ファイルの出典・権利・帰属を保持する。

## 現exampleの情報予算

`HEART_SCHEMA` は次の順序の13列を持つ。numeric/categoricalはZooの計算上の型分類で、
ベースライン時点の取得可能性を表さない。`TableSchema` 自体は予測起点、
追跡、event、打切り、因果順序を検証しない。

| 列（schema順） | Zoo型 | queryへ可視 | release/backgroundへ可視 | 観測時点の根拠 |
| --- | --- | --- | --- | --- |
| age | numeric | はい（既知1） | はい | baseline取得可能時点はunknown |
| anaemia | categorical（0/1） | いいえ | はい | baseline取得可能時点はunknown |
| creatinine_phosphokinase | numeric | いいえ | はい | baseline取得可能時点はunknown |
| diabetes | categorical（0/1） | はい（既知4） | はい | baseline取得可能時点はunknown |
| ejection_fraction | numeric | はい（既知3） | はい | baseline取得可能時点はunknown |
| high_blood_pressure | categorical（0/1） | いいえ | はい | baseline取得可能時点はunknown |
| platelets | numeric | いいえ | はい | baseline取得可能時点はunknown |
| serum_creatinine | numeric | はい（既知2） | はい | baseline取得可能時点はunknown |
| serum_sodium | numeric | いいえ | はい | baseline取得可能時点はunknown |
| sex | categorical（0/1） | はい（既知5） | はい | baseline取得可能時点はunknown |
| smoking | categorical（0/1） | いいえ | はい | baseline取得可能時点はunknown |
| time | numeric | いいえ（標的） | はい | 追跡期間の最終値。baseline既知とは宣言しない |
| DEATH_EVENT | categorical（0/1） | いいえ | はい | 追跡中死亡。baseline既知とは宣言しない |

query列の順序は `age, serum_creatinine, ejection_fraction, diabetes, sex` の5列である。
表のschema順序と混同しない。queryでは標的 `time` と `DEATH_EVENT` を含む残り8列が非可視となる。
release/backgroundは元schemaの13列全てを保持する。したがってdonor側のtime/eventを
利用できるrecord属性gameである。query自身のtime/eventを渡す契約ではない。
queryのtarget真値、所属、source IDは攻撃器の引数から除かれ、評価者が別に保持する。
ここでの可視性はrunnerの引数・情報予算の契約であり、全実行環境のOS隔離の保証ではない。

exampleは `background_source="episode"`、`member_count=12`、`background_count=16`、
fit/calibration/evaluation各1 fold、dataset split seed `26101301`、test fraction `0.4` を宣言する。
加工出力は `identity / numeric_rounding / background_null` で、`numeric_rounding` のtime幅は7。
攻撃出力は `background_constant / background_knn / release_knn`、`neighbors=1`、
固定baselineは `background_constant`、rare条件は `diabetes == 1` である。
これは有限の例の設定であり、公式評価や臨床性能を示す結果ではない。

## 四つの目的を区別する

| 目的 | 現契約・必要な追加事項 | 指標の意味 |
| --- | --- | --- |
| member AIA | 現example。releaseの元memberについて、既知5列からtimeを点予測 | `report.summaries` のmember MAE/RMSE。record属性推測誤差 |
| nonmember同target予測 | 同じ既知5列、同じtime、同じ予測器をnonmemberへ適用 | `report.utility.summaries`。参照は方式によりrelease又はbackground。同targetの点予測utility |
| baseline死亡予後 | 将来の別task。予測起点とhorizon、その時点の可視特徴、死亡eventの定義等を明示 | 現time AIAや同target utilityから死亡予測性能へ読み替えない |
| survival解析 | 将来の別task。time/eventの組、追跡・打切りの解釈、評価estimandと対応指標が必要 | 単純time MAE/RMSEはsurvival性能を測る指標ではない |

現実装はfit foldのmember MAEで出力方式を選び、calibration foldは診断とし、
予測と選択のseal後にevaluation truthで集計する。`utility` は
`same_known_columns_target_prediction_on_nonmembers` である。
この名称から別の下流予測器を学習した、baseline死亡予測を行った、
生存確率やhazardを推定した、という意味を補わない。

## baseline予後を提案する際の必須記入カード

以下は将来の別profileを作るための記入項目であり、現在のadapter paramsや
example JSONへ追加する新しい必須入力ではない。未取得値は `unknown` を保持し、
慣習や配布列名だけで埋めない。通常のtime属性gameの利用は継続する。

| 項目 | 現時点で記入できる内容 |
| --- | --- |
| claim_scope | 現exampleはrecord属性game。baseline prognosisは未実装の別宣言 |
| prediction_origin（予測起点） | unknown。入院時・診断時・採血時等を推定しない |
| horizon（起点からの予測期間） | unknown。各recordのtimeを共通horizonに読み替えない |
| event | 配布上のDEATH_EVENTは追跡中死亡。将来taskの死亡対象・起点との対応はunknown |
| censoring | unknown。打切り理由・行政打切り・脱落・独立性仮定を補完しない |
| feature_availability | 列ごとの取得時点と予測時点での利用可能性はunknown。timeは追跡終了値でありbaseline既知に置かない |
| evaluation_population | unknown。施設・対象患者の選択・暦時刻・移送先と分割設計を別途記入する |

baselineの特徴へ追跡終了のtimeを入れたり、取得時点unknownの特徴をbaselineで
利用可能と扱ったりする宣言には、別の時点整合検査と証拠が必要となる。
このカードだけで新profileを受理・拒否する実装は接続しない。

## loaderの既存scopeと互換性

`load_heart_failure` は13列、有限数値・欠損、categorical列の0/1を検査する。
完全recordの現hash規則で分割前に重複を除き、seed付きrandom permutationで
`ceil(retained_rows * test_fraction)` 行をtest、残りをtrainへ割り当てる。
元CSV bytesのhash、元行位置、除去数、seed/fraction、
`clinical_validation=False` をcustodyに保持する。
source recordの識別と実患者の真正な識別は別である。

現CSV schemaには施設ID、患者ID、暦時刻がない。
random row splitは同じ提供corpusのrecord分割であり、患者独立性や
施設・地域・暦時刻を越える臨床移送性能を実証しない。
予後・survivalの研究には必要なmetadataと評価設計を別に揃える。
凍結run、checkpoint、receipt、anchor、旧設定は保持し、将来sourceやadapterの契約を
変更する場合はそのsourceを固定した新dataset/runとして扱う。

## 静的照合した実装

Q05-W01ではmethod実行やmethod接続承認を行っていない。
下記は141 production moduleを固定した時点の参照であり、
原179-file snapshotの古いhashで現在の実装を承認したとは扱わない。
`load_heart_failure` のASTは179-file snapshotと一致し、exampleのbytesも一致した。

| 現path（project相対） | reviewed symbols / 契約 | SHA-256 |
| --- | --- | --- |
| `src/shadow_zoo/datasets.py` | HEART_COLUMNS / HEART_CATEGORICAL / HEART_SCHEMA / load_heart_failure | `6c2316d83215beacc3eecb282ef2c4c018f0e99f2727e1127a5a16a13c42bd59` |
| `src/shadow_zoo/contracts.py` | TableSchema / AttributeTask.query_schema | `6bf3ec78ff275c22bc14abe9ddb5d3f00796e7cc9742165108b7c12f118fe2da` |
| `src/shadow_zoo/runner.py` | prepare: query projection / private truth / information_budget | `f482e549483812dbd0fa6a804fb579a525cf14a313d704581f6fb9b96caa7607` |
| `src/shadow_zoo/attribute.py` | attribute_metrics: numeric MAE/RMSE | `4680c180e9ab09b66c51fc6dbb55cc34a419b98664c3aa52133ed35614f90a51` |
| `src/shadow_zoo/attribute_evaluation.py` | _metrics / calibrate / score: member vs nonmember utility | `7442e7c42c0f4db02fe93f72293808bdccab0ec5ef80828fbc3a54e0bf51e0c3` |
| `examples/heart_failure_aia.json` | attribute / dataset / generator / attack / role budgets | `c11e7176a20b4dd4d3b738c8ed76f284daf46b5c5744493c3fdf9cc1bc3233c6` |
| `uv.lock` | dependency versions; no new method execution | `fd61aca912d66679a5daf970238bd651e1d61994ff4a81c1fde38d13a1b13b9f` |

`docs/extending.md` のAIA/utility説明、原計画 `Q.md` / `themes/Q.json`、
backlog `WP-protocol_claim_registry-03`、`integration_protocols.md` の
現情報予算を照合した。独立レビューと実施receiptで全参照bytesを別途固定する。
将来の計算変更・接続にはそのbytesと全設定に対応するsource-bound reviewが必要である。
