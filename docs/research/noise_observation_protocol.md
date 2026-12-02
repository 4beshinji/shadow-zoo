# Noise observation protocol: D02/E05 共通語彙

この文書が WP-research_noise-01 の観測単位・推定対象・単位・費用の正本である。
[D02 の校正・後悔 protocol](bayesian_noise_protocol.md) と
[E05 の反復配分 protocol](../search_noise_protocol.md) は固有の設計を持ち、この語彙を参照する。
新しい研究用の仕様であり、既存 `bayesian_search.propose/_evaluate` の動作を変更しない。
用語 owner は D02-W02、一つの共通文書を両 work から参照する。

<a id="estimands"></a>
## 推定対象の登録

可視 corpus D、設定 x、許可された処理乱数 U、固定した metric の値を Y(D,x,U) とする。
score の向き・単位・集約重みを先に宣言する。nonfinite/未評価/失敗は状態として残し、
有限0への置換や失敗行の除去で推定対象を変えない。以下の三つは別の claim ID を持つ。

<a id="fixed_seed_mean"></a>
### fixed_seed_mean

F_S(D,x)=|S|⁻¹Σ_{u∈S}Y(D,x,u)。S は開いた batch の固定 seed roster と全乱数役割の対応。
同じ入力・コード・依存・決定的 backend を含む場合の固定有限集合の目的値である。
全 S を評価した値に、S の再抽選についての標準誤差を後付けしない。
S の一部しか開示していない段階の予測不確実性は、未観測値についてのモデル仮定である。
backend 非決定性がある場合は別乱数源として宣言し、同じ seed で同じ観測とは仮定しない。

<a id="processing_rng_expectation"></a>
### processing_rng_expectation

M(D,x)=E_{U∼P_U}[Y(D,x,U)|D,可視入力・全固定条件]。
P_U と generator/attack/calibration/split の各乱数 stream を登録する。
独立な処理乱数 block を抽選できる場合にのみ、その抽選に関する Monte Carlo 不確実性を扱う。
同じ D の再 seed は別 corpus にならない。共有乱数を設定間で使う場合は共分散を保持する。
固定 S の平均を、この期待値の厳密値と呼ばない。

<a id="unseen_corpus_expectation"></a>
### unseen_corpus_expectation

T(P_D,x)=E_{D∼P_D}[M(D,x)]、または事前固定した探索・推薦 policy 全体の同様の期待性能。
P_D、source owner、抽出機構、lineage/共有祖先・cluster、重み、独立単位を指定する。
同じ owner/corpus の再 seed や非重複 row ID だけで独立性を認定しない。
未知 corpus への不確実性は独立 corpus/cluster の評価設計から求め、GP 内部 std や
seed 標準誤差から自動的に作らない。対象母集団が未定なら `population_unspecified` とする。

<a id="observation_blocks"></a>
## 観測 block と計数

原子 action は `(setting_id, seed_block_id)`。seed_block_id は公開された固定 roster を指し、
block_width はその roster の処理 seed 数。各 seed の乱数役割・共有範囲も hash で固定する。
一つの開示 event は各 seed score と同じ metric の block 平均を渡す。event は action、
受領 policy、直前 history、receipt を参照する。action ID と開示 event ID は別 field にする。

| field | 意味 |
|---|---|
| q | policy ごとの課金対象開示 event 数。初期観測・意図的再開示も含む |
| n_unique_actions | 異なる (setting_id,seed_block_id) 数。再開示 event で増やさない |
| block_width | action 内の処理 seed 数。q とは別 |
| n_seed | 指定設定で開示済みの異なる処理 seed 数。独立 corpus 数ではない |
| n_independent_blocks | 登録した抽選機構で独立と確認した処理乱数 block 数 |
| n_corpus / n_lineage_cluster | corpus 件数と独立性判定に用いた cluster 数。両方保存 |
| planned/completed/failed/nonfinite | action の全予定・完了・失敗・定義済み非有限状態の件数 |

同じ block を複数設定で共有する CRN は、同じ設定の追加反復ではない。
異なる block の独立性は seed の整数が異なることだけでは証明されず、stream 分離と抽選機構が必要。
block 内の依存が不明なら n_seed で割った分散を観測誤差として採用せず `dependence_unknown` を残す。

<a id="units"></a>
## Noise・共分散・予測不確実性の単位

| quantity / field | 条件と単位 |
|---|---|
| `score` / `conditional_mean` | 固定 metric の score 単位 u |
| `conditional_seed_variance` | D,x 固定の一処理 draw 分散、u² |
| `conditional_block_mean_variance` | 登録した一 block 平均の分散、u² |
| `conditional_setting_covariance` | 同じ共有 block による二設定の block 平均誤差の共分散、u² |
| `descriptive_seed_sd` | 観測 roster 内の記述 SD、u。ddof と n を保存 |
| `conditional_mean_mc_se` | 独立処理 draw に対する平均の SE、u。独立性と推定式を併記 |
| `gp_latent_std` | 採用 GP モデル条件付き潜在関数予測 SD、u |
| `gp_predictive_std` | 新しい観測の noise を含めた予測 SD、u。latent と別 field |
| `corpus_effect_se_or_interval` | 独立 corpus/cluster による事前指定集約の不確実性、u |
| `fixed_alpha` / `signal_variance` | GP target 単位の二乗 u²。正則化 alpha は実測分散の認定ではない |

独立で同分布の処理 draw m 個の block なら Var(mean)=Var(Y)/m。
一般には Var(mean)=m⁻²Σ_{r,s}Cov(Y_r,Y_s)。設定間の block 共分散も同じ二重和である。
同じ m 個の CRN 対で各 pair の共分散が c、pair 間は独立なら Cov(mean_x,mean_z)=c/m。
Var(mean_x−mean_z)=Var(mean_x)+Var(mean_z)−2Cov(mean_x,mean_z)。
正の単位換算 Y'=aY で mean/SD/SE は a 倍、variance/covariance/alpha は a² 倍。
目的方向の符号反転は mean の符号を変え、variance を負にしない。

現行 `_evaluate` の `repetition_std` は `np.std(scores)`、ddof=0 の記述値である。
現例二 seed から安定した分散推定や人口 CI が成立したと扱わない。
posterior の nominal interval はモデルの主張であり、独立 draw coverage で校正を評価する対象。
対角 noise を latent posterior 分散へ再加算した区間とは区別する。

<a id="costs"></a>
## 費用と比較軸

実行前に metric disclosure と費用を別台帳に定義する。
費用 vector は wall seconds、CPU core-seconds、GPU seconds、peak RSS bytes、IO bytes、
事前 rates による currency を持ち、未測定値を0として埋めない。
RSS は累積費用へ加算せず peak/resource 制約として記録する。
以下の全 component を成功・失敗・retry・再利用ごとに追跡する。

- input/lineage 検証、前処理、生成、attack/learner fit、calibration、prediction、scoring。
- GP/noise fit、hyperparameter 推論、acquisition 最適化、候補/反復配分の選択。
- compile/warmup、worker 起動・待機、IO、receipt/hash/seal、失敗試行・復旧の実費。

共有作業は一つの cost event ID で実費を一度記録し、事前の按分規則も保存する。
`full_cost` は全 event、`allocation_cost` は配分 policy 比較の宣言済み対象部分集合。
両方を報告し、既存生成物を無料とするなら、その仮想比較と実費を別表示する。

等 q 比較は課金対象の情報開示 event 数を揃える。等費用比較は事前に定義した currency または
core-seconds と stopping 規則を揃える。両者の順位を同一と仮定せず、各々の regret/誤りと
費用 curve、予算超過 action の扱いを登録する。初期点も disclosure/費用へ算入する。
固定 seed 幅が異なる比較は q だけで seed exposure を揃えたと呼ばない。

<a id="retries"></a>
## 再試行と新規開示

同一 action の既存 receipt と入力/source/hash を検証する再開/history 再生は新 q ではない。
検証 IO/再計算など発生した実費は残す。receipt 不一致は停止し黙って上書きしない。
同じ score block を意図的に再開示する場合は新しい課金対象 event として q/開示台帳に残す。
同じ結果を別 policy に見せた初期情報も、その受領 policy の q に含める。
これは [E01 開示契約](../search_comparison.md) と同じ区別である。既開示 vector の平均を
再計算するだけで新情報を渡さない操作とは分ける。
新 seed roster は新 seed_block_id/action で、新たな score 開示として q と費用へ加える。
同じ seed でも未宣言 backend RNG で新観測を作るなら別 action として抽選機構を登録する。
途中失敗は planned/failed を残し、開示済み情報と支出を取り消さない。

<a id="permissions"></a>
## 情報権限・開封・将来の表データ

fit/モデル選択/候補選択/ハイパーパラメータ調整は development の許可情報だけを使う。
校正は事前の指定 fold/集合、確認は新 source owner 管理の独立 draw/corpus を使う。
全 method の推薦 ID・設定・予測・区間・source/依存・開封条件を seal した後に確認採点を開く。
確認後の変更は新 development 履歴と新確認 batch を必要とし、旧結果を選び直しに使わない。
これは将来の運用要件であり、文書の存在から機械的な隔離/harness 実装済みとは言わない。

表データ batch の登録には corpus 抽出権限、可視 B/C/query、評価 truth owner、集約単位、
source lineage/共有祖先、重複/cluster、独立性の確認方法、利用・再配布許可が必要。
実取得 evidence が欠ける項目は `lineage_unverified` / `permission_unverified` /
`independence_unverified` / `population_unspecified` を理由・次条件付きで保持する。
corpus 間性能を評価する前に B01/Q08 の実際の証拠と照合する。
同じ corpus の処理 draw 設計、合成数値研究、独立 corpus 研究は別 batch/claim/root/予算。

本書による runtime 接続はない。新 noise/配分 method は原典・原実装 revision、入力/式/
単位/fit/predict/tie/fallback、全 setting/source/lock を監査してから固有の新接続へ進む。
既存 run/receipt/source guard と通常の alpha/posterior 契約を変更しない。
