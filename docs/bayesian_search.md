# ベイズ最適化によるパラメータ探索

`bayes-search`は、既存のZoo row MIA runnerを使い、提案、実験、結果の反映を逐次実行する。
初期設定の評価後は、ガウス過程とExpected Improvementで次の設定を選ぶ。
専用skill、Coding Agentによるコードの自動変更、外部知識からの仮説生成は今後の課題である。

## 実行と再開

プロジェクトのPython 3.11環境で実行する。

```sh
uv run shadow-zoo bayes-search --config examples/bayesian_mia.json --output /tmp/zoo-bayes
```

`--until prepare`は全候補の具体的な設定監査と入力固定まで、`--until search`は探索まで進む。
`--until search --trial-limit 3`は3回の観測後に停止する。同じcommandからlimitを外して再開できる。
`--until selection`は全探索と選択の封印まで進め、確認側を生成しない。
この段階は[横断評価](cross_evaluation.md)の全条件を揃えるときにも使う。
`--anchor`には別途保持した`search_sha256`を渡す。設定、入力、source、依存版を変えた場合は
新しいoutputを使用する。完了済みの生成、予測、校正、採点はrunnerのreceiptから再利用する。

## 設定候補と探索予算

`development`と`confirmation`は外部設定matrixで、同じ数値パラメータ軸を宣言する。
この版は各具体的設定の静的監査を実行前に検証できるよう、宣言済み候補を提案対象とする。
候補の全採点は行わず、`optimizer.trial_count`回だけ評価する。
これは一回の探索対象と実行予算であり、研究catalogの方式数や将来の候補追加を制限しない。
未評価候補はconfigに保持される。追加評価は新しい実験設定で行える。

`initial_indices`は最初に評価する異なる候補で、先頭を確認比較のbaselineとする。
その後は未評価候補の獲得関数が最大となる設定を選び、同点なら宣言順を使う。
数値軸ごとに`linear`または`log`変換を指定し、宣言候補の最小値と最大値で0〜1へ正規化する。
カテゴリ・条件付き空間、連続空間での獲得関数最適化、多目的探索はこの版では未実装。

GPはscikit-learnの`GaussianProcessRegressor`、固定のsignal varianceとMatérn 5/2 kernelを用いる。
長さ尺度、対角noise floor、改善余裕は外部設定とする。目的値から観測平均を引いてfitし、
最大化方向へ揃えた予測平均と標準偏差から解析的EIを計算する。
kernel parameterの最尤推定や事後積分を含む論文全体の再現ではない。
[GPによるベイズ最適化の原論文](https://arxiv.org/abs/1206.2944)と
[利用するGP API](https://scikit-learn.org/1.9/modules/generated/sklearn.gaussian_process.GaussianProcessRegressor.html)を参照。

## 開発と確認の境界

探索中に各runnerのevaluation foldから得る得点は、ループ全体では開発情報である。
seedを変えた反復の得点、平均、標準偏差を保存する。共有レコードを独立人口と数えず、
反復のばらつきから独立標本としての標準誤差を推定しない。
noise floorは明示した正則化値であり、真の観測ノイズを推定した値ではない。
観測最大値を基準にするEIなので、ノイズを積分する獲得関数と同等とは扱わない。

確認側も探索開始前に全候補の入力と監査を固定するが、生成と採点は選択後に実行する。
両roleで使用するmember、control、backgroundのsource record IDの共通部分を拒否する。
レコードIDの非重複は物理的人物や実人口の独立性の証明ではない。
確認用のdatasetと外部seed以外の条件は開発側と一致させる。

全探索結果から一つの設定を選び、`selection.json`を封印してから、その設定と先頭の初期設定を
確認する。両設定の全予測を封印してから採点し、確認得点による選び直しを行わない。
`search.lock.json`、各提案・観測、posteriorとEI、`selection.json`、最終`report.json`を保存する。
確認結果を見た後の改良では、その結果も開発情報として扱い、次の確認batchを用意する。

通常の信頼するprocess内での境界であり、任意コードを実行するAgentから正解や採点器を
隔離するharnessは含まない。CPU workerと数値threadは各1、メモリ8 GiBを留保する。
entry admissionと小規模逐次実行を使い、動的メモリ監視の保証はしない。

## 合成データの例

`examples/bayesian_mia.json`は公開物をmember行のbootstrapで作り、数値列の固定Gaussian KDE
対数密度比攻撃の帯域を調整する。13候補のうち、初期2設定とEIによる5設定を評価する。
開発と確認は異なるseedで作る合成fixtureで、それぞれ生成seedを2回反復する。
各設定のパラメータとsource hashを原来のfirst-party実装との静的比較へ結び付けている。
原著pipelineの再現、実人物での性能、公式得点、DP保証を示す実験ではない。

## 新しい探索比較 protocol（E01-W01）

[比較 protocol](search_comparison.md) は、固定 seed block の score 開示を初期点から課金し、
BO・重複なし一様 ID 抽出・宣言順・変換座標 maximin を同じ情報で比較する新契約の決定票。
全評価参照は宣言順と同じ経路で、q<N は未完了、q=N が完了点となる。
新比較入口の初期観測だけの停止と全推薦→全確認予測→採点 barrier は後続実装の対象である。
この文書の既存 v1 guard・数値・順序・RNG・receipt は変更せず、旧設定を自動変換しない。
開いた batch の入力・仮説を固定し、将来 catalog の追加は継続する。


## D02-W01: 固定 GP の noise 単位と独立 posterior 検証

対象は固定 Matérn 推定器の数値契約であり、新 noise モデルの実装ではない。
D01-W01 の方向・中心化・EI 積分 fixture を保持し、その後で実 GP の行列を照合する。
[noise 研究 protocol](research/bayesian_noise_protocol.md) と
[共通の観測語彙](research/noise_observation_protocol.md) にある固定 seed 目的、処理 RNG 期待値、
未知 corpus への転移は別の estimand である。この検査を coverage や転移の成立へ換算しない。

### 1.9.0 原実装との対応

公式 [tag 1.9.0](https://github.com/scikit-learn/scikit-learn/releases/tag/1.9.0) の annotated tag
`e5c209cd950f2448d76e840e34f433d4fa8e5883` は commit
`77def0ed6e3beab57244885d2a584470e96c103d` を指す。D01 が取得した公式 API record と
原 bytes を再利用し、今回の installed bytes と hash/Git blob を照合する。
前回の 1.9.1 参照を同版の実装証拠へ流用しない。tag は unsigned であり署名検証成功とは称さない。

|原実装 / 実 bytes|照合 symbol|SHA-256|
|---|---|---|
|[`_gpr.py`](https://github.com/scikit-learn/scikit-learn/blob/77def0ed6e3beab57244885d2a584470e96c103d/sklearn/gaussian_process/_gpr.py)、28281 bytes|GaussianProcessRegressor.__init__/fit/predict|`d135acc1e3b186f0b0829a6fe38ec1877d104f9b997edafb330a21626bdd5f4d`|
|[`kernels.py`](https://github.com/scikit-learn/scikit-learn/blob/77def0ed6e3beab57244885d2a584470e96c103d/sklearn/gaussian_process/kernels.py)、85311 bytes|ConstantKernel.__call__/diag、Product.__call__、Matern.__call__、_check_length_scale|`e985326714f38ab7a6c7cbe10a9eb3409fdcec198c1708de2194fe979bf54f7b`|

実 wheel は `scikit_learn-1.9.0-cp311-cp311-manylinux_2_27_x86_64.manylinux_2_28_x86_64.whl`、
archive SHA-256 は `f7e254636164090da847715a27f8e5478feb98c40a9e0ee90cbd277de9e5ceb8`。
METADATA の Version=1.9.0、WHEEL、RECORD と実 archive の展開先 bytes を証跡へ固定する。
uv.lock の宣言 hash と、取得済み archive/installed files の確認を区別する。
同じ Python source と wheel payload の一致は、wheel のビルド再現性や出版者署名の証明ではない。

|項目|1.9.0 の原動作|Zoo の固定設定と単位|
|---|---|---|
|ConstantKernel(v) * Matern|ConstantKernel の値そのものが共分散を乗算。repr の sqrt(value)**2 を入力標準偏差と解釈しない|signal_variance=v、score 単位の二乗|
|Matérn length_scale|各座標を ell で除した距離。nu=2.5 は (1+sqrt(5)r+5r²/3)exp(−sqrt(5)r)|ell は正規化後の各座標単位。異方的 2D の二要素を独立宣言|
|fit の alpha|訓練 kernel 行列の対角へ加算して Cholesky/solve。内部 alpha_ は別の係数ベクトル|noise_floor=alpha は score 単位の二乗の明示正則化。反復から推定した分散ではない|
|normalize_y|True なら平均と標準偏差で正規化し、予測時に戻す|False を指定。Zoo が符号付き観測 mean の平均 c だけを引く。標準偏差で割らない|
|predict(return_std=True)|k A⁻¹y と kernel.diag−VᵀV。負の丸め variance は警告付きで 0 にする|返す sigma² は latent variance。noise_floor を query 対角へ再加算しない。WhiteKernel は使用しない|
|hyperparameter optimizer|指定すれば likelihood 最適化。kernel parameter は内部 theta では log 表示を持つ|optimizer=None、両 kernel bounds=fixed。最尤推定/事後積分を実行しない|
|repetition_std|GP API に自動注入する経路はない|_evaluate の ddof=0 記述量。propose の入力 mean と区別し、noise_floor を置換しない|

### 独立行列 oracle と有限設定

テストは sklearn kernel、GPR、cdist、Cholesky、ライブラリ solve を期待値側で呼ばず、
scalar math と partial-pivot Gaussian elimination で以下を直接計算する。
EI の期待値は D01 の正規密度の positive-part 積分を再利用し、production の norm.cdf/pdf を呼ばない。

`r²=sum_j((x_j−x'_j)/ell_j)²`、
`K(x,x')=v(1+sqrt(5)r+5r²/3)exp(−sqrt(5)r)`、`A=K_train+alpha I`。
符号を揃えた目的値 y に対し `c=mean(y)`、`beta=solve(A,y−c)` とし、
`mu(q)=c+k(q)^T beta`、`sigma²(q)=v−k(q)^T solve(A,k(q))`。
`alpha+sigma²` は将来の noisy-observation 分散という別量で、今回の latent oracle と混ぜない。

`tests/test_bayesian_search_numerics.py` の D02 append は、観測数 n={2,3,4}、
d={1,2}、alpha={1e-6,1e-2}、v={.04,1}、direction={maximize,minimize} の48設定を宣言する。
8点の有限座標 pool、使用 index、観測 mean、ell と margin=.03 は同ファイルの D02 定数が正本。
1D ell=[.35]、2D ell=[.35,.65]。y=[.2,.8]、[.2,.8,.5]、[.2,.8,.5,1.3] で、
非単位の標準偏差と非ゼロ平均を使い、center-only と scale normalization を区別する。
乱数 seed は使用しない。固定 kernel/optimizer off の有限 GP fit だけを呼ぶ。

全候補の mu、sigma²、sigma、EI は `atol=1e-12, rtol=1e-10` で直接 oracle と照合し、
sigma² へ alpha を再加算した値には一致しないことも確認する。条件の悪い極限の精度保証や
負 variance clipping の有効性をこの中条件の検査から推定しない。
正の単位換算 a={.5,2} では y/xi を a 倍、v/alpha を a² 倍し、
candidate 不変、mu/sigma/EI の a 倍、sigma² の a² 倍を個別確認する。
repetition_std だけを 10+i に変更する対照、および raw y へ +4 を加える中心化対照も置く。
これらは既存 GP 数値を変更せずに行う検査で、観測 noise 推定の導入ではない。

全240 D02 case（48 posterior、96 unit-scale、48 repeat-std、48 raw-shift）の実引数を
実行前 source-bound review に固定する。各 case は有限な posterior 全行を確認し、
新 method、実データ学習、未知 corpus 性能、公式得点、DP 保証の承認を発行しない。
検査・文書以外の runtime/schema/API を変更せず、既存 D01 本文/AST と本節以前の文書 bytes を保持する。
旧 run/receipt/anchor は旧 snapshot/依存で再開し、新 source hash を旧 output に適用しない。


## D03-W01: 座標の期待値と安全側の拒否

この節は既存 v1 の数値範囲と拒否順を検査で固定する。公開 run/propose、候補宣言順、
通常設定、runtime source、凍結 run/receipt は変更しない。検査と文書の追加で schema 移行はない。
座標変換は Zoo 独自の探索仕様であり、原論文の全 pipeline 再現とは区別する。

両 role に同一の軸を渡し、linear `[2,4,8]` は Decimal の比から `[0,1/3,1]`、
log `[1,10,100]` は指数の関係から `[0,1/2,1]` と照合する（`rtol=0, atol=1e-14`）。
宣言順 `[8,2,4]` と `[100,1,10]` でも同じ値と座標の対応を確認する。
有限性、列の最小 0・最大 1、行の一意性、候補と反復 seed の対応を個別に確認する。
固定 partition seed=71、processing seed=81、initial indices=[0,2]、trial_count=3、
length_scale は各軸 .3、signal_variance=.04、noise_floor=.0001、improvement_margin=.001。
座標検査では生成方式の計算、攻撃予測、GP fit を呼ばない。

|入力|現行の拒否位置と例外|
|---|---|
|単一値 `[2]`|補助軸 `[3,5,7]` で候補数と初期数条件を満たした後、軸の値数を ValueError で拒否|
|`[1,1.0,2]`、`[2**53,2**53+1,2**53+2]`|float 変換後に座標が重なるため ValueError|
|bool を含む軸|軸の数値型条件で ValueError|
|NaN / +inf / −inf|候補を hash 化する strict JSON が ValueError。座標 guard より前に止まる|
|log の 0 / 負値|log の定義域条件で ValueError|
|`[1e100,1.0000000000000002e100,1e101]` の log|異なる正値の log が float で衝突し、座標の一意性条件で ValueError|
|`[-1e308,0,1e308]`|有限端点でも端点差が overflow し、非有限座標を ValueError で拒否|
|`[1,2,10**100]`|NumPy 2.4.6 の isfinite が巨大 int を受けず TypeError。通常の ValueError 契約とは別の診断 issue|

NaN/inf は候補展開が完了する前に拒否される。それ以外の fixture は候補数、初期 index、
探索予算の guard を満たす。全拒否 fixture で proposal・GP・`_evaluate` の到達回数 0 と
出力 directory 未作成を確認し、例外分類と実際の RuntimeWarning を JUnit XML に記録する。
巨大 int の例外分類は依存版付きの診断であり、入力需要と診断 API の改善は別 decision の対象とする。

数学的に正規化できる値でも、この float 実装が受理しない数値範囲がある。
重複候補の自動融合、別値への置換、数値範囲の自動拡張は行わない。
有限端点 overflow の拒否は性能 failure でも研究 catalog から方式を削除する根拠でもない。
より広い数値域が必要な場合は、この characterization と実入力需要を別 decision に記録し、
source-bound review を更新して新 run で検証する。旧 output に新 source hash を適用しない。
検査は有限設定の実装契約を示す。大会性能、DP 保証、未知人口への一般化の証拠ではない。
