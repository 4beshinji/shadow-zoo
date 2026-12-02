# 旧 profile の seed 役割とラベル互換性

T06-W01 の検証資料。新しい seed scheme や設定項目は追加しない。原票の
`docs/rng_contract.md`、`docs/extending.md`、既存テストへの追加予定を、この独立した
文書と `tests/test_seed_profile_compatibility.py` に対応付ける。T06-W02 の役割別導出、
AD04 の独立した作業、package 全体の完了はこの資料からは認定しない。

## profile 別の使用台帳

| profile / symbol | partition | query | fit | sample / processing | attack | optimizer |
|---|---|---|---|---|---|---|
| runner-v1 `prepare`, `_stage.payload_for` | `partition_seed + split index`。train/test の順に 0/1、別 background があればその列挙 index | `processing_seed + episode index` | 一回呼出し API に独立 fit 引数なし | query と同じ episode seed を生成 callback に渡す。configured は各 setting へ同じ seed から新しい stream | legacy MIA/AIA callback に別 seed 引数なし。params 内の実 backend に依存するものを独立制御済みとしない | この runner に BO optimizer なし |
| generalization-v1 `prepare`, `generate`, `fit_attacks` | `world.seed` で素材を並べ替える | `world.seed + 1` | generator fit は `world.seed` と同値 | generator sample は `world.seed + 2` | learner/selector の fit に `config.seed` を共用。predict に新 seed 引数なし | この workflow に BO optimizer なし |
| configured `generate_context`, `_generate` | 呼出側に委ねる | 呼出側に委ねる | tabular controls に独立 fit なし。copula は member からその呼出し内で順位・共分散を作る | 毎 setting が `default_rng(context.seed)` を新規作成。ID や setting 順序は入力にしない。identity/rounding は乱数未使用 | この表で接続するのは generator の7操作。MIA/AIA 全 backend の保証はしない | 未使用 |
| tabular shared bank `generate_bank` | 呼出側に委ねる | 呼出側に委ねる | copula の統計量は member から同じ呼出し内で計算 | `default_rng(seed)` 一本。category permutation → schema 各列 independent marginals → bootstrap → copula latent/row draw → background draw。選択 roster の順ではなく実装の固定計算順で消費 | 別 callable。生成 seed から attack seed を導出しない | 未使用 |
| historical clinical `api.generate_profile` | 呼出側に委ねる | 呼出側に委ねる | recipe/backend 別。独立 fit を仮定しない | recipe 分岐は `parameters.seed` があれば優先し、なければ context seed。parent transform は context seed を渡す | 別 profile。全 clinical backend の乱数状態は未確認 | 未使用 |
| bayesian-search-v1 `propose` | 各 matrix cell の runner に委ねる | 各 cell に委ねる | 固定 Matérn 5/2 GP。`GaussianProcessRegressor(optimizer=None)`、kernel hyperparameter optimization をしない | generator の processing seed 軸は候補評価の反復であり BO optimizer seed ではない | 各 cell に委ねる | optimizer seed 設定なし。初期候補は宣言 index、EI 同率は残り候補の宣言 index が早いもの |

`generalization.paired_summary` の population bootstrap は `config.seed` を使う。これは
attack fit と同じ数値だが、独立 stream の実装・統計的独立性の証明とはしない。
root81 の episode1 と root82 の episode0 はともに82となる。
generalization の world81 query82 と world82 partition/fit82 も同じ整数になる。
この旧規則を変更せず記録し、同じ整数で入力素材や結果まで同じだとは推論しない。

## 許可入力・計算・出力

テストの configured controls は Zoo 独自の診断用計算で、原典は捕捉した
`methods/configured.py::_generate` と `tabular.py::generate_bank` の実装。
外部論文の再現と表示しない。6行の member と7行の background、numeric `x/y` と
categorical `cat`、明示 seed 0/81/82、7操作すべてのパラメータを固定する。
identity、rounding、category permutation、independent marginals、row bootstrap、
Gaussian copula、background null を接続する。source hash・依存 closure・具体設定と
レビュー revision は実行前に私有監査票へ固定する。

rounding は `np.round(x / step) * step` と multiplier、permutation は指定カテゴリ列の
行置換、independent marginals は指定列ごとの復元抽出、bootstrap/null は member /
background の行復元抽出。copula は member の `rankdata`（同順位は平均順位）、
`norm.ppf(rank / (n+1))`、標本共分散と指定 jitter、正規潜在値、`norm.cdf`、
`quantile(method='inverted_cdf')` を使う。未指定列は選択した member 行の値を保つ。
入力は有限値・宣言列・行数などの既存 contract を通す。背景から前処理を学習する
別 attack 計算をこの生成テストへ持ち込まない。出力は元の列・行数・単位を保った
DataFrame で、スコア正規化や確率校正をしない。copula で数値列がない場合などの
既存拒否条件を維持し、欠けた backend を別 algorithm に置換しない。

## ラベル・順序・監査 identity

同じ許可入力と明示 seed で7操作を比較する。ID rename、宣言順反転、無関係な
bootstrap setting 追加に対して、対応する DataFrame 値は同じ。output key と出力順は
その都度の宣言どおりに変わる。追加 alias を新しい独立標本や人口と数えない。
shared bank には別の literal fixture を置き、configured と数値同一の期待は置かない。
primitive oracle は pinned NumPy の既定 RNG 消費を別途固定したもので、独立実装した
乱数生成アルゴリズムではない。

configured の setting contract は表示 ID を含まず、rename だけでは review key は
変わらない。method、parameters、schema/profile/source が変われば必要な監査は別に
なる。旧 clinical `api.request_contract` は request 全体を含むため、ID rename でも
contract hash が変わり、新 ID の監査が必要。旧 ID の票だけでは新 ID を受理しない。
数値 RNG へのラベル非依存性と、監査 admission の要求を混同しない。

clinical の動的テストは全13 role を明示した4行の非実データを使い、recipe dispatch を
記録 stub に置き換える。root81/82 と recipe seed17 の優先順位・output key のみを
検査し、臨床計算結果や backend の再現性は認定しない。generalization の generator は
bootstrap empirical controls の実 fit/sample を記録付きで実行する。attack fit は
記録 stub で config seed・params・訓練 world 数を照合し、学習結果は保証しない。

## 独立単位と互換性

runner の `independent_population_draws=False`、interval 未設定を保持する。
generalization は反復 release を population 内で平均してから比較し、seed 3種類でも
同じ population は1 cluster。population の宣言だけで物理的な独立性を保証しない。
過去 source/lock/checkpoint/receipt/frozen run は一切書換えず、元 source と依存で再開する。
既定 seed・namespace・公開 callable を変えない。新しい RNG scheme はこの検査の成果ではない。
コピー project と fresh installed wheel を親 repository/Cup の import path なしで検査する。
OS の非 mount 隔離、全 optional backend、研究性能、DP 保証、公開許可の認定ではない。
