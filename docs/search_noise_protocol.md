# Search noise と反復配分の数値研究 protocol

E05-W01 の project-original 決定票である。ここで確定するのは推定対象、比較条件、
手入力した有限確率モデルの確認仕様であり、GP の学習、NEI の接続、表データ探索や
実測性能の検証を実施したことにはならない。将来の E05-W02 実装は別の監査を要する。
観測・単位・費用の正本は D02-W02 所有の
[共通語彙](research/noise_observation_protocol.md) である。E05 はその定義を複製せず、
以下の適用条件と固有の配分比較を登録する。共通語彙 v3 の参照 hash は
`2d4635be65d6c820e71f86862d76e550032b6308cbd63a1c1b1818e810db9ecc`。

<a id="estimands"></a>
## 推定対象と現行コード

今回の有限モデルは一つの固定 source 条件付きの
[processing_rng_expectation](research/noise_observation_protocol.md#processing_rng_expectation)
を真値として与える。実験から推定した真値ではない。
[fixed_seed_mean](research/noise_observation_protocol.md#fixed_seed_mean) と
[unseen_corpus_expectation](research/noise_observation_protocol.md#unseen_corpus_expectation)
には別 claim ID を与える。source、個人、lineage cluster、corpus、処理 seed/block は別階層である。
同じ corpus の再 seed、異なる row ID、共有元の分割だけで独立 corpus や独立個人を認定しない。

現行 `bayesian_search._evaluate` の `repetition_std` は score roster 内の
`np.std(scores)`、ddof=0 の記述量である。`propose` は平均値の向きを揃え、
固定 Constant×Matérn(ν=2.5)、scalar `alpha=noise_floor`、optimizer 無効、
`normalize_y=False` の GP から observed-best 基準 EI を計算する。
使用済み setting は候補から外し、反復配分を実装しない。この alpha を実測 seed 分散や
独立人口に関する標準誤差と呼ばない。既存 v1 API・非負 score guard・凍結 run を変更しない。

[単位表](research/noise_observation_protocol.md#units) に従い、
`conditional_seed_variance` / `conditional_block_mean_variance` /
`conditional_setting_covariance` は u²、記述 SD・conditional mean MC SE・GP std は u。
`gp_latent_std` と新観測 noise を含む `gp_predictive_std` は別 field とする。
`corpus_effect_se_or_interval` は独立 corpus/cluster 設計がない今回のモデルでは
`null`、理由は `population_unspecified` とする。未評価 GP field も `null` とし、0 で埋めない。
独立な処理 draw を仮定した場合の variance/n は固定 source 条件付き mean variance であり、
人口の観測 noise や人口 CI へ自動変換しない。依存不明なら `dependence_unknown` とする。

二つの観測 score が (0,2) の場合、記述分散 ddof=0 は1、ddof=1 は2となる。
しかし noise が ±1 各1/2 のモデルと、±1,±3 各1/4 のモデルは同じ順序の二観測をともに
生成でき、真の条件付き分散は1と5で異なる。この二 seed 例から分散の安定性や人口 CI の
成立を主張しない。新たな seed 数の追加も独立 corpus 数の増加とは別に報告する。

<a id="primary-audit"></a>
## 原典と実装の監査境界

一次原典は [Letham et al., arXiv:1706.07094v2](https://arxiv.org/abs/1706.07094v2)
（2018-06-26）、§3.2–4 である。
[原文 PDF](https://arxiv.org/pdf/1706.07094v2) と
[同 revision の著者 TeX 配布](https://arxiv.org/src/1706.07094v2) を取得した。
PDF SHA256 は `bdd96cba75ad0343d47885988f91b078cfca1a0d58358c35c8d084526f465c34`、
配布 archive は `188feaaf7ab5f64985b04413d1c018c00e014bda4f91e8377429a462fc712233`。
11 regular files の内訳は原稿・組版資材・図で、実行可能な benchmark optimizer 一式ではない。
著者実験コードの exact revision・学習済み状態・依存 lock と論文実験との対応は未確認である。
検索・取得できた資料の範囲を記録し、公開コードが存在しないとは断定しない。

同論文の NEI は潜在 incumbent と candidate の同時事後に改善量を積分し、QMC を用いる。
基本形の目的・制約 GP の独立性も監査対象である。
§3.2 の既観測点における NEI=0 という性質から、ここで研究する再観測の配分 policy は
論文 NEI の反復機構と同一ではない。有限モデルの積分例も Gaussian NEI の数値再現ではない。

比較用に後年の公開実装
[BoTorch v0.1.0 exact commit](https://github.com/meta-pytorch/botorch/tree/aaeacb0d7bea225debcfbd41a085e350cce6b0bf)
（2019-05-01）を取得・静的確認した。source archive SHA256 は
`42cbb3ec81455ade732cca602195684928778a2ee3b30f11dcb1ee2ee4762cdf`。
これは著者関係の公開実装候補であり、2018 年の論文実験の原実装と同一だと認定していない。
取得192 file 全体を科学監査済みとは扱わず、以下に列挙する symbol だけを確認した。

- `FixedNoiseGP(train_X,train_Y,train_Yvar)` は既知の観測 variance を likelihood に渡す。
  Matérn/事前分布など現行 Zoo の固定 GP と相違がある。
- `HeteroskedasticSingleTaskGP` は `log(train_Yvar)` を別 GP で学習する構成。
  正の variance、変換、noise 学習元を要し、ゼロや未観測 variance の暗黙補完を承認しない。
- `qNoisyExpectedImprovement` は candidate と baseline を同時 sampling し、
  各 sample の両最大値の差を正部分にして平均する。既定 sampler は Sobol QMC 500 sample。
- analytic `NoisyExpectedImprovement` は single-output/q=1 と `FixedNoiseGP` を要求し、
  既定20 fantasy、fantasy noise `1e-7` を使う。`best_f` が最大値を取る source のため、
  minimize flag を含む方向別の等価性は未検証とする。jitter・dtype・backend の数値差も未検証。
- 別 symbol の `ConstrainedExpectedImprovement` の独立 output/feasibility weighting を
  任意の制約や一般の NEI 接続と同一視しない。

この revision の `setup.py` は `torch>=1.1`, `gpytorch>=0.3.2`, `scipy` を指定し、
完全な固定 lock ではない。ここではインストール・import・fit・sampling をしていない。
原実装 closure、全依存 hash、変換・fit/predict・乱数・ties・fallback・出力 scale の監査と
実 backend 数値検証は未完了である。別アルゴリズムへの差替えで不足を埋めない。

<a id="four-modes"></a>
## 四つの方式の別登録

| mode | 入力・計算・fit/predict | ties / fallback / 現状態と次条件 |
|---|---|---|
| 現行 fixed EI | 設定別 mean、固定 kernel、scalar 正則化 alpha。観測最大 mean と GP std の EI | 既存実装の ordering/有限値 guard を維持。今回 source inspection の参照のみで、原著再現とは呼ばない |
| known-diagonal-variance GP 提案 | block mean とその条件付き variance u² を対角 likelihood に渡す。正則化 jitter を実測 variance とは別保存 | `proposed_not_connected`。variance の由来・block 内独立性・全 setting・backend audit が次条件。CRN の非対角項を無視した model misspecification は別に検証する。未確認値を0に置換しない |
| separate-log-variance GP 提案 | mean と log variance を別学習。訓練 variance の推定誤差、positive domain、予測 variance の変換を登録 | `proposed_not_connected`。原著実験との対応・学習元・小標本不確実性・ゼロ時 policy・exact backend closure 未確認。二 seed の ddof=0 値を安定した正解として学習しない |
| latent-incumbent NEI 提案 | objective/constraints の潜在同時事後を積分。QMC/fantasy 数、base samples、pending/batch、noise と feasibility の扱いを全設定に束縛 | `proposed_not_connected`。原実装 revision/closure と各入力・出力方向の監査が次条件。以下の再観測配分は別 project-original policy。未取得 state を他の GP で代用しない |

新方式を試す候補台帳は継続して開く。未接続は上記の具体的な証拠不足であり、別の方式の
失敗を実行条件にしない。資源制約は batch/同時実行条件に反映し、研究価値の判定とは分ける。
既存 source guard や凍結 receipt を変えず、将来の比較には新 schema/output root を使用する。

<a id="finite-models"></a>
## 手入力された有限モデル

score は一般の実数単位 u、方向 maximize、真の平均が同じ場合はどちらも最適とする。
これは 0–1 範囲の AUROC の模擬値ではなく、既存 v1 score guard へ入力しない。
noise L は −1,+1 各1/2、H は −2,+2 各1/2。
setting ごとの draw は独立と明示した場合だけ直積を取り、すべて Fraction で列挙する。
推薦は観測平均が大きい setting、完全同点は宣言順 A とする。真に劣る推薦の確率を
recommendation error、真の平均差の損失を regret とする。等しい最適値同士の選択は誤りでない。
この tie 規則は有限 oracle 専用で、原著 source の tie を検証したものではない。

| case | 手入力モデル | 比較・固定期待値 |
|---|---|---|
| M0 | μA=μB=1、A noise L、B noise H | variance は A=1、B=4。反復 (1,1),(2,2) とも true error/regret=0 |
| M1 | μA=1 L、μB=0 H | (nA,nB)=(1,1),(2,1),(1,2),(2,2),(1,3) の error は順に 1/4,3/8,1/8,3/16,1/4。gap1 のため regret も同値 |
| M2 | μA=1 L、μB=0 L、費用 cA=1,cB=4 | (2,2) は error1/16・費用10、(3,1) は error1/4・費用7。同じ q=4 でも費用が異なる |
| M3 | μ固定、両 noise の marginal=L。共有 pair は (Z,Z)、独立直積、(Z,−Z) | covariance は +1,0,−1 u²、差の variance は0,2,4 u²。独立な joint block 二つの平均差では0,1,2 u² |

M1 の equal repetition (2,2) から uncertainty 配分 (1,3) へ変えると、
B mean variance は2から4/3、両 mean variance の和も5/2から7/3へ減る一方、
error は3/16から1/4へ悪化する。分散低下から推薦改善を推論しない。
同モデルの一観測ずつの observed maximum の期待値は3/2、真の最大平均は1であり、
observed-best を noiseless incumbent とすることの違いを示す例となる。

別の手入力 joint law で (baseline,candidate)=(0,1),(2,1) を各1/2 とすると、
正の改善量の期待値は1/2、平均の差の正部分は0となる。これは期待と非線形変換の非交換性の
有限例であり、NEI backend の性能や Gaussian/QMC 計算の証明ではない。

独立処理 draw の mean count は1,2,4を確認し、variance はσ²/count。
正の単位換算3/2では variance が9/4倍になる。
別の既知 predictive law は −3,+3 各1/20、−1,+1 各9/20で、平均0、variance9/5、
区間[−1,1]の確率質量9/10である。既知分布の厳密 coverage であり、学習 GP の経験的な校正や
独立人口 interval の検証ではない。全法則・費用・tie・期待値を実行前に固定する。

<a id="allocation"></a>
## 同じ情報予算での反復配分

action と計数の正本は
[observation_blocks](research/noise_observation_protocol.md#observation_blocks)。
この有限 fixture は block_width=1、A/B 各一つの初期 action を必ず課金し、q=4 まで計二つの
新 seed block を追加する。同一設定の追加 seed も新 observation action として q・費用へ加える。
既存 receipt の検証 retry は新しい情報でなく、検証 IO/実費は残す。
意図的な score 再開示は receipt 検証とは別の charged event として
[E01 の予算](search_comparison.md#observation-budget) に従って記録する。

有限 oracle は真の variance/cost が既知で、これ自体の学習や uncertainty 推定をしない。
各方式の宣言順 tie は A が先である。

| policy | 次 action の規則 | v=(1,4), c=(1,1), q=4 | v=(1,1), c=(1,4), q=4 |
|---|---|---|---|
| equal_repetition | 現 count 最小を選択 | (2,2) | (2,2) |
| conditional_uncertainty_reduction | mean variance 和の既知 marginal decrease v_i/[n_i(n_i+1)] 最大 | (1,3) | (2,2) |
| cost_adjusted | 上記 decrease / c_i 最大 | (1,3) | (3,1) |

これは有限既知モデルの count oracle であり、実装済み探索 controller ではない。
variance の推定法や数値不安定時の挙動は後続実装で別途固定する。未定義時に equal repetition
へ黙って fallback せず、状態・理由・次条件を残す。失敗・非有限値を良好な0としない。
新しい候補の探索と既存候補の反復配分の二 decision を区別し、同じ E01 disclosure ledger に
すべての初期点・再観測・意図的再開示を課金する。

等 q 比較と等費用比較は別 curve とする。M2 は等 q の例だけであり、費用上限が等しい比較を
実施したことにはならない。将来の等費用比較は、事前定義 currency/core-seconds の上限、
未着手 action の予測 cost と超過時停止規則、初期点の費用、失敗/再試行、最終未消化残額を固定する。
上限を跨ぐ action は開始前に停止する設計を候補とし、事後に都合のよい action を除去しない。
noise/GP fit・acquisition・配分選択も実費に含める。
[full_cost と allocation_cost](research/noise_observation_protocol.md#costs) を両方保存し、
この例の c_i は toy allocation_cost のみ、実測 full_cost は未測定と表示する。
wall/CPU/GPU/IO/起動・待機・seal/失敗費用などを0と仮定しない。RSS は加算費用と分ける。

<a id="evaluation"></a>
## 将来の検証仮説と開封規則

将来の数値研究は、固定した真の latent mean、noise law/covariance、cost、draw 機構と
全設定・source・lock を保存した別 batch で行う。D02 の
[校正・後悔 protocol](research/bayesian_noise_protocol.md) と共通 claim/units を使い、
次の仮説は不成立・逆効果も保存する。下表は予定された検証であり、今回の有限算術から
surrogate の fit や検証済み performance を主張しない。

| hypothesis | 事前固定の評価対象 | 失敗として残す例 |
|---|---|---|
| variance-aware prediction は校正を改善する | latent/predictive を分けた interval、名目90%の条件付き draw coverage、prediction error/Brier 等の適用可能な尺度。離散法則は達成可能な質量と区間規則も固定 | 等分散で noise learner が過適合、coverage の不足/過剰、GPstd の二重 noise 加算 |
| 反復配分が推薦誤りを減らす | 真の最適集合に対する error、方向を揃えた simple regret、E04 utility/制約の別 field。共通 draw の paired 差・covariance を保持 | M1 のように variance だけ低下し推薦は悪化。等 mean を誤りに数える tie の誤定義 |
| cost adjustment が予算当たりの利益を増やす | 等 q と等費用の各 curve、full_cost/allocation_cost、失敗費用・未消化額 | M2 のような安さと誤りの tradeoff、選択自体の cost が利益を上回る |
| development の予測が確認に移る | 全方式の推薦・予測・interval・source/依存・cost/予算・開封条件を seal 後、owner が blind confirmation を採点。符号付き確認差・無改善・悪化を保存 | development 適応、校正崩れ、confirmation 差が0/逆符号。結果を見て旧推薦を選び直さない |

calibration fold と model/候補/variance 学習の development を分け、confirmation は全推薦 seal
後に開く。固定 source の独立 RNG draw による確認と、独立 corpus による外的な確認は別 claim。
前者から後者への保証は与えない。経験的 coverage の独立単位は登録した独立 block/実験反復で、
seed の整数の違いだけでは確定しない。posterior nominal interval、条件付き SE、人口 CI を区別し、
独立単位が未確定なら interval の対象・モデル仮定を明記して保証 claim は未成立とする。

実表データは source/owner、許可可視入力、truth custodian、lineage alias/共有祖先、個人/group
単位、抽出機構、独立性、利用/再配布権限が未取得のため `not_acquired` /
`lineage_unverified` / `permission_unverified` / `independence_unverified` /
`population_unspecified` と理由付きで登録する。次条件は実際の取得・許可・crosswalk 証拠を
B01/Q08 の契約と照合し、事前 protocol と source-bound review を更新すること。
合成の有限算術、同 corpus の RNG 研究、独立 corpus 研究は別 root/batch/claim とする。

<a id="validation-scope"></a>
## 今回の検証範囲

`tests/test_search_noise.py` は Fraction、直積列挙、手入力の期待値だけを使う。
production helper、統計 backend、乱数 sampling、GP fit、NEI 実装、Cup を import しない。
32 の既存有限 case に、単位換算と既知 predictive law の各一 case を加えた34 case が対象。
原典は上記の非等価性の確認に使い、有限 oracle の出自はこの project-original protocol とする。
テスト PASS はこの有限仕様の算術整合だけを示す。
著者コードとの数値等価性、GP predictive calibration の実証、原実装 closure、人口性能、権限や
独立性の認定、後続実装の接続承認へ換算しない。全 actual case、doc/test bytes、原典と共通語彙の
hash を実行前 review に束縛し、変更時は review を更新する。
