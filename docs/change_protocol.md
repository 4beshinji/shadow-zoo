# 変更記録と対応比較 (`shadow-zoo-change-v1`)

これは U03-W01 の Zoo 独自 workflow specification である。原仕様は
`manifests/pwscup2026/zoo_work_planning_20261018/themes/U.json` の U03-W01、
`docs/pwscup2026/reviews/zoo_independent_20261018/U.md` の U03、および
`manifests/pwscup2026/zoo_independent_review_20261018/qa/D_resolution.json` の
U03 修正確認である。論文再現、推定器 adaptation、方式接続承認ではない。

2026-10-18 の訂正は、攻撃変更と生成器・防御変更で比較入力を分岐させる。
攻撃変更では release を固定する。生成器・防御変更では release 差が処置に
なるため、その差を許した上で member/background/query と seed の対応を検査する。
この訂正を新 planner の両分岐と fixture に適用した。

## 独立した明示入口

`ChangeRecord(value, hypothesis=HypothesisSpec(...))`、`plan_contrast(record)`、
`seal_predictions(plan, {arm_id: prediction_bytes})`、
`sealed.evaluate(trusted_scorer)` を明示的に呼ぶ。既存の run、bayes-search、
cross-evaluate、generalize、release-study、Contextual callable は変更しない。
依存先は U01 の `HypothesisSpec` と、その import closure の共通 A05
`exposure_ledger` である。新たな writer、head、永続イベント列を作らない。
所有者が記録・receipt を保存する際は共通 `EventLedger` と U01 の適切な遷移を使う。
`HypothesisSpec` の ID と canonical hash を検査するが、登録・監査・確認の遷移が
実際に完了したとは推論しない。U03-W02 の全 setting 監査接続は別の作業である。

## ChangeRecord の全フィールド

全 dict は明記したフィールドのみを許す。原生 JSON のみを canonical UTF-8
JSON に複写する。循環、非有限値、非文字列 key、非 JSON object、無効 Unicode
を拒否する。返却 dict の変更は記録を変えない。hash は lowercase SHA-256 64桁。

- `schema_version`, `change_id`, `hypothesis_ref` (`hypothesis_id`, `spec_sha256`)。
- `parent`, `child`: 各 `arm_id` は異なる。各 arm の以下の情報を省略しない。
- `components`: attack/generator/defense の3 role。各 role に `method_id`,
  `source_sha256`, `dependency_sha256`, 全 `settings`, `interface` を保存する。
  未適用の role は明示した identity component として記録する。
  interface は `input_contract_sha256`, `prediction_scale`, `ties`, `fallback`,
  `fit_roles`, `predict_roles`。設定値を推定・補完しない。encoding、NA、fit 統計の
  由来、目的式、label 権限、component artifact/routing/weights の由来などは
  対応 component の全設定と change details に宣言する。内容の科学的監査は別途必要。
- `game`: `task`, `unit` (row/group), `estimand`, `definition`。
  MIA/membership_inference、AIA/attribute_prediction または background_only_prediction、
  causal/inclusion_effect、downstream/downstream_utility を区別する。
- `visible_inputs`: role から可視入力契約 hash への非空 map。
  `calibration_contract`: `id`, `source_sha256`, 全 `settings`, `input_contract_sha256`。
- `artifacts`: member/background/query/release の各 `sha256`, `order_sha256`, `rows`。
  hash と順序は所有者の宣言を比較する。実表の読込や hash 計算はここではしない。
  予測 byte capture と、入力表についての宣言検査を区別する。
- `seeds`: 非負整数の `split` と role ごとの `processing` seed。bool は整数にしない。
  `rng_mapping`: 各 role の `algorithm`, `stream_id`, `seed`, `correspondence_key`。
  mapping の seed は同 arm の processing seed と一致させる。
- `changed_sides`: attack/generator/defense の重複のない集合表現。
  宣言した side と実際に source/settings/interface が変わった component が一致する。
- `changes`: feature/objective/algorithm/composition の重複のない集合表現。各要素に
  `symbols`, `expected_action`, 非空の `details` を保存する。複数種類の変更も保持する。
- `expected_action`, `baseline_reason`。文字列は非空で NUL を含めない。
- `comparison`: `kind` (single/bundle/ablation), `ablation`。
  single は1変更種類・1 side に限定する。複合比較は bundle または明示した ablation。
  ablation は `reference_bundle_sha256`, `component`, `definition` を必要とする。
- `metrics`: privacy と utility の宣言 vector。privacy は非空、utility は空でもよい。
  metric は `semantic_id` (所有者による metric 名), `game`, `target`, `role`,
  `unit`, `weighting`, `scale`, `formula`, `direction` を持つ。direction は
  higher_is_better/lower_is_better。privacy game は親 arm の game と完全一致し、
  utility game は downstream にする。各 vector 内および vector 間で名前の重複を拒否。

親・子の source/dependency hash は component ごとに保存され、全設定を record hash
に含める。入力 bytes の真偽、全設定の申告漏れ、actor 権限をこの型が認証することはない。
全 schema/configuration branches の source-bound review と tests は別記録へ固定する。

## 固定条件と RNG 対応

全比較で game、可視入力契約、事前宣言した calibration 契約を一致させる。
変更しない component の source/settings/interface と RNG mapping を固定する。

攻撃だけの変更は release/background/query の hash・順序・行数を完全一致させる。
生成器または防御を含む変更は member/background/query の hash・順序・行数を一致させ、
split seed と全 role の processing seed を対応させる。各 RNG の correspondence_key
も一致させる。生成器・防御変更の release は一致を要求しない。release の hash、
順序、行数の差は記録に残す。両側変更もこの分岐を使い、bundle として扱える。

同じ seed 値でも異なる algorithm の乱数軌跡が同じになるとは限らない。
変更 component では algorithm/stream が異なっても、同じ対応 key と seed を明示して
比較できる。planner は RNG mapping とこの注意を出力へ残す。対応は同一乱数の証明ではない。

## 全 arm 封印、metric の差、欠測

`seal_predictions` は parent/child の過不足のない非空 immutable bytes を先に捕捉し、
各実 bytes の SHA-256 と byte 数、計画 hash、計画上の query hash/順序を封印参照へ
保存する。入力 dict の差替えで捕捉 bytes は変わらない。両 arm が揃う前に score
callback を呼ぶ API はない。trusted evaluator に渡すのは捕捉 bytes と複写した参照。
予測 format、行対応、truth 権限、式の数値実装は trusted scorer の責任である。
この機構は同 process 内の capture-before-callback 順序を保証する。過去の外部観測や
OS 権限、署名、ネットワーク境界、global opening history は証明しない。

scorer の戻り値は宣言 metric 名ちょうどの dict とし、値は有限な int/float または
`None`。全 arm を score した後、各 metric を `child - parent` で差にする。
差の overflow も拒否する。別々の native scale の足し合わせや自動選択は行わない。
scorer は固定した calibration と宣言 metric の scale/formula に従う必要がある。

`metric_identity(metric)` は全定義の canonical hash から
`shadow-zoo-change-estimand-v1:<sha256>` を作る。所有者による `semantic_id` の
文字列だけを estimand の同一性にしない。`require_same_estimand` は異なる task、
row/group、background-only prediction、包含効果、role、target、formula、weighting、
scale の join を拒否する。出力には定義、hash、`estimand_id` を各差と一緒に残す。
metric の計算を registry が承認したという意味ではない。

utility が未定義または一部未評価なら `utility_not_evaluated` とし、privacy の
差を残す。`None` を0に変えない。utility 優越を自動主張しない。bundle の結果は
全体の対照差であり、構成要素の単独因果寄与を記述しない。明示 ablation の差も
その宣言した比較範囲に留め、因果識別を自動保証しない。

## 互換性・実行範囲

新 schema/version の opt-in 新 run 用である。追加 module が全 package source hash を
変えるため、凍結 run は元 snapshot/環境から再開する。旧 lock、receipt、checkpoint
を再署名・再採点しない。新 source を旧 lock に適用しない。

fixture は攻撃差分、生成器差分、防御差分、両側 bundle、ablation、NA/特徴量追加、
同 query の別順序、seed/RNG 対応、全 arm 捕捉順序、metric identity と欠測を検証する。
実方式・原論文への fidelity、実データの性能、公式 score、DP 保証は検証していない。
未接続の方式は catalog に保持し、個別監査・資源・入力条件を満たした新 run で評価する。
