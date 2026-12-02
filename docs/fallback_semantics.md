# Fallback 分岐の意味と旧値保持（G08-W01）

この決定は、現行 source の例外境界・式・出力尺度を分けて記述する。実装、既定値、
返却 array/dict、query 順序、registry、監査 guard、旧 run/receipt は変更しない。
表の branch ID は文書の識別子であり、現 runtime がその ID を返すとは表示しない。
数値/backend/lifecycle の実行と新たな method 接続の承認は行っていない。

`S` は可視 release、`B` は許可された background、`q` は可視 query、`m=|query|`。
背景 role の名前だけではデータの利用権限・公知性を証明しない。predict へ所属 truth、
私有 world ID、欠落 trained head の代用を追加しない。下表の log は自然対数である。

## 現行 branch 表

| 文書 branch ID | 実 symbol | 分母 policy |
| --- | --- | --- |
| `configured_input_incompatible` | `methods/configured.py::prepare_inputs` | not reached |
| `configured_covariance_floor` | `methods/configured.py::predict_mia_bank` | epsilon=parameters.denominator_floor positive; additive density-space floor |
| `configured_isotropic_no_floor` | `methods/configured.py::predict_mia_bank` | 0; denominator_floor is not used |
| `tabular_covariance_floor` | `tabular.py::predict_bank` | additive 1e-10 |
| `tabular_isotropic_no_floor` | `tabular.py::predict_bank` | 0 |
| `clinical_covariance_midrank` | `methods/mia/density_ratio/covariance.py::density_attacks` | additive 1e-10 BEFORE rank |
| `clinical_isotropic_midrank` | `methods/mia/density_ratio/covariance.py::density_attacks` | 0 in raw fallback |
| `reference_covariance_confidence` | `methods/aia/nearest/reference.py::covariance_density_confidence` | clip lower bound1e-300, not additive floor |
| `reference_singular_half` | `methods/aia/nearest/reference.py::covariance_density_confidence` | no density evaluated |
| `pool_quartile_transform` | `methods/aia/nearest/reference.py::pool_predictions` | inherits confidence parent branch; no density floor added |
| `blocked_nearest_tiers` | `methods/aia/nearest/reference.py::blocked_nearest` | not a density or membership formula |
| `backend_reference_dispatch` | `methods/backends.py::pool_predictions` | custom policy unknown unless separately reviewed |
| `backend_dependency_unavailable` | `methods/backends.py::generate_reference_release` | not applicable |

表の詳細条件・尺度は各行の節で固定する。

### configured_input_incompatible

`methods/configured.py::prepare_inputs`。release or background rows n <= selected numeric columns d; before estimator try。

- 式: InputContractError; no score
- 分母: not reached
- 帯域・前処理: not reached
- 尺度・単位: no score
- 方向: not applicable
- query 依存: no score
- ties: not applicable
- 既存 metadata: input_incompatible details; separate from covariance_fallback

### configured_covariance_floor

`methods/configured.py::predict_mia_bank`。gaussian_kde constructor and both logpdf evaluations in try complete without LinAlgError。

- 式: log pS(q) - log(pB(q)+epsilon), evaluated with logaddexp
- 分母: epsilon=parameters.denominator_floor positive; additive density-space floor
- 帯域・前処理: parameters.bandwidth=scott/silverman/positive scalar, separate S/B covariance KDE
- 尺度・単位: native absolute natural-log density ratio; dimensionless ratio in fixed encoded coordinates
- 方向: higher is intended membership evidence; not calibrated probability
- query 依存: each q row uses fixed background-fitted state/S/B; no query ranking
- ties: equal raw values retain ties; backend floating precision unmeasured
- 既存 metadata: covariance_fallback=False; effective_bandwidth absent on this branch

### configured_isotropic_no_floor

`methods/configured.py::predict_mia_bank`。LinAlgError from either constructor OR logpdf call inside try; other exceptions propagate。

- 式: log pS_iso(q;h) - log pB_iso(q;h)
- 分母: 0; denominator_floor is not used
- 帯域・前処理: parameters.fallback_bandwidth positive h
- 尺度・単位: native absolute natural-log density ratio, different estimator from covariance branch
- 方向: higher intended membership evidence
- query 依存: per-row; no query ranking
- ties: raw ties retained
- 既存 metadata: covariance_fallback=True,effective_bandwidth=h; final nonfinite check rejects

### tabular_covariance_floor

`tabular.py::predict_bank`。domias_numeric_covariance selected; input contracts pass; try succeeds。

- 式: log pS(q)-log(pB(q)+1e-10)
- 分母: additive 1e-10
- 帯域・前処理: SciPy default Scott covariance factor; numeric state fitted on background
- 尺度・単位: native absolute logratio
- 方向: higher intended membership evidence
- query 依存: per-row no midrank
- ties: raw ties retained
- 既存 metadata: DOMIAS_covariance_fallback=False

### tabular_isotropic_no_floor

`tabular.py::predict_bank`。same selected method; LinAlgError in constructor/logpdf expression。

- 式: log pS_iso(q;.75)-log pB_iso(q;.75)
- 分母: 0
- 帯域・前処理: fixed isotropic h=0.75
- 尺度・単位: native absolute logratio
- 方向: higher intended membership evidence
- query 依存: per-row no midrank
- ties: raw ties retained
- 既存 metadata: DOMIAS_covariance_fallback=True

### clinical_covariance_midrank

`methods/mia/density_ratio/covariance.py::density_attacks`。mia_domias_continuous selected; nS,nB > d_numeric; constructor/logpdf try succeeds。

- 式: raw=log pS-log(pB+1e-10); served=average_rank(raw)/(m+1)
- 分母: additive 1e-10 BEFORE rank
- 帯域・前処理: SciPy default Scott covariance KDE; background ordinal_reference numeric mean/std with min std1e-8
- 尺度・単位: query-relative midrank in (0,1); not posterior membership probability
- 方向: higher native/served ordering intended; monotone rank within same batch
- query 依存: served depends on full query batch/distractors/m; raw formula is per row
- ties: average ties; coarsens native magnitude
- 既存 metadata: domias_covariance_fallback=False

### clinical_isotropic_midrank

`methods/mia/density_ratio/covariance.py::density_attacks`。n>d precondition passed; LinAlgError in covariance constructors/logpdf try。

- 式: raw=log pS_iso-log pB_iso; served=average_rank(raw)/(m+1)
- 分母: 0 in raw fallback
- 帯域・前処理: h=(nB*(d+2)/4)^(-1/(d+4)), B size/dimension in same transformed numeric space
- 尺度・単位: query-relative midrank; distinct native estimator
- 方向: higher ordering intended
- query 依存: rank batch-dependent; raw per-row
- ties: average ties
- 既存 metadata: domias_covariance_fallback=True; None if DOMIAS setting not requested

### reference_covariance_confidence

`methods/aia/nearest/reference.py::covariance_density_confidence`。both gaussian_kde constructors succeed; evaluation is OUTSIDE try。

- 式: r=pS/max(pB,1e-300); value=r/(1+r)
- 分母: clip lower bound1e-300, not additive floor
- 帯域・前処理: SciPy default Scott; background mean/population std ddof0; zero/nonpositive std replaced1
- 尺度・単位: confidence transform in [0,1] when finite; not calibrated probability
- 方向: larger r gives larger confidence for finite nonnegative densities
- query 依存: per-row with fixed fitted densities; no rank in this function
- ties: same confidence retains ties; underflow/overflow may lose raw information
- 既存 metadata: returns array only; no branch details; runtime branch cannot be inferred from .5

### reference_singular_half

`methods/aia/nearest/reference.py::covariance_density_confidence`。LinAlgError in KDE CONSTRUCTION ONLY。

- 式: array length m filled with0.5
- 分母: no density evaluated
- 帯域・前処理: no successful fitted KDE
- 尺度・単位: declared singular constant confidence, not a trained prediction
- 方向: no ordering information
- query 依存: same constant per row; length follows query
- ties: all tied
- 既存 metadata: array only, indistinguishable from legitimate .5 normal values

### pool_quartile_transform

`methods/aia/nearest/reference.py::pool_predictions`。reference pool called after raw confidence returns, m>0 for rank formula。

- 式: t=(average_rank(confidence)-.5)/m; output=min(3,floor(4*t))/3
- 分母: inherits confidence parent branch; no density floor added
- 帯域・前処理: inherits parent
- 尺度・単位: four levels 0,1/3,2/3,1; query-relative quantized rank
- 方向: nondecreasing but ties merge; same-batch AUC need not equal raw when new ties form
- query 依存: depends on full MIA query batch and m
- ties: average rank then floor merges ties; all equal .5 -> 2/3
- 既存 metadata: mia_reference_kde keeps raw confidence; mia_kde_four_levels separate output; legacy dict has no parent branch detail

### blocked_nearest_tiers

`methods/aia/nearest/reference.py::blocked_nearest`。candidate set exact block; if empty first block-key; if still empty all release rows。

- 式: RMS standardized numeric distance; nearest-distance ties use mean(sorted target values)
- 分母: not a density or membership formula
- 帯域・前処理: background sample std ddof1; nonpositive/NaN std ->1; no bandwidth
- 尺度・単位: target column units, clinical target time; not MIA probability
- 方向: target prediction, no higher-member direction
- query 依存: each query row chooses own fixed release candidate tier
- ties: all candidates at distance<=minimum; sorted target arithmetic mean
- 既存 metadata: array only; nearest_time wrapper stable-sorts release by COLUMNS first

### backend_reference_dispatch

`methods/backends.py::pool_predictions`。explicit custom pool supplied -> custom result once; absent -> declared reference pool。

- 式: pass returned dict without inferred branch or extra reference evaluation
- 分母: custom policy unknown unless separately reviewed
- 帯域・前処理: custom declared service or reference contract
- 尺度・単位: custom scale unknown from values; reference six outputs explicit
- 方向: per output, never infer from name/value only
- query 依存: custom unresolved until reviewed
- ties: custom unresolved
- 既存 metadata: current old dict contract, no details API or BackendBinding v2 inferred

### backend_dependency_unavailable

`methods/backends.py::generate_reference_release`。generate_release backend absent; synthesis_backend similarly requires synthesis。

- 式: MethodDependencyError dependency_unavailable; no generated output
- 分母: not applicable
- 帯域・前処理: not applicable
- 尺度・単位: no score/release
- 方向: not applicable
- query 依存: not applicable
- ties: not applicable
- 既存 metadata: required synthesis is not replaced by nearest/constant/reference KDE

## 拒否と既存 adaptation の境界

configured は選択 numeric d、generic tabular の input contract は schema.numeric d、
clinical density は clinical COLUMNS の非カテゴリ d を使い、S/B の n<=d を事前拒否する。
n>d でも列線形従属等により covariance が特異になり得る。このとき限定した LinAlgError
枝が既存 isotropic adaptation を選ぶ。事前拒否をこの枝へ流したとは扱わない。
clinical profile 上位 input contract の schema dimension と、低水準の clinical numeric
projection の検査は別 locator で確認する。異なる schema の全条件を同一とはしない。

低水準 reference confidence は n<=d の独自 preflight を持たない。指定 SciPy 1.17.1
constructor は d>n で ValueError を投げ、これは当該 LinAlgError catch の対象外である。
constructor 内の LinAlgError だけが0.5になる。成功後の gc(q)/gb(q) は try の外であり、
評価時の例外や NaN/Inf を一律0.5にする契約ではない。設定/API ごとの guard の有無を
区別し、低水準に実装されていない検査を存在すると記さない。

isotropic helper も二つある。configured と tabular は tabular.gaussian_log_density を呼び、
clinical fallback は methods/mia/density_ratio/gaussian.py を呼ぶ。後者には正の有限 h、
非空 reference、2D 同次元・有限入力の明示検査がある。前者へ同じ検査を転記したとはしない。

## 等価な数値表現と推定器変更

固定した isotropic Gaussian kernel なら、logsumexp(kernel log values)-log(n)-
d*log(h*sqrt(2*pi)) は同じ KDE の対数表現である。logaddexp(log pB,log epsilon) は
log(pB+epsilon) を保つ表現である。有限精度の端点/警告/overflow の同値性を今回の静的
確認だけで認定しない。

covariance KDE を isotropic fixed-h KDE に切替えること、floor を加える・外すこと、
additive floor と clip を交換すること、入力列/encoding/情報源/学習済み head を変えることは、
数値表現の等価化ではない。現 no-floor fallback 値と発火例外範囲を互換対象として保持する。
fallback に floor を追加する提案は、別 version/setting と新しい source-bound 比較・必要な
数値監査を持つ候補として扱う。既存 source、旧 threshold、model、receipt を書き換えない。

rank は校正 membership probability ではない。clinical DOMIAS は average_rank/(m+1)、
pool は (average_rank-.5)/m の後に四分位化する。API の local_influence/subspace_linkage
の rank/m とも分母を混ぜない。raw の大小が同じでも magnitude は失われ、distractor 追加や
query 分割で served 値が変わる。同一 batch の strict increasing 変換による順序の議論と、
丸め/四分位化で新しい ties が生じる変換の議論は別である。

静的算術例: raw[1,2,100] と raw[1,2,3] は同じ clinical rank[1/4,1/2,3/4]になる。
raw2 の値は固定でも batch[1,2,3,50,100] では2/6=1/3になる。raw1 を単独 query にすると
1/2になり元の1/4と異なる。固定 S/B/state の native 式には他 query 行を使う項がないが、
全backend/浮動小数点条件での bitwise invariance を実測済みとはしない。

reference confidence の正常枝でも S=B かつ pB>=1e-300 なら r=1、confidence=.5になる。
特異枝も全.5を返す。値から実 branch を逆推定できない。全同値の pool confidence は
平均rank=(m+1)/2、t=1/2なので四分位出力は2/3になる。raw .5 と四分位2/3は別尺度であり、
「chance の posterior probability」を推定したとはしない。m=0 の既存低水準動作は本記録で
新たに定義・修理しない。

## 旧 pool API と欠落 trained method

reference.pool_predictions の旧 dict は6出力を保つ。MIA の raw confidence、四分位変換、
AIA の blocked-nearest、half-year rounding（np.round(aia*2)/2）、constant10、constant.5を
別々の出力として扱う。AIA constant は既存の明示 control であり、trained predictor が欠落
した際の代用品ではない。blocked-nearest の空 block への first-key/all 候補拡張は当該
nearest estimator の宣言済み手順であり、任意の欠落 trained method を選び直す規則ではない。

backends.pool_predictions -> composition.reference_pool.predict_pool_attacks は旧 dict を返す。
custom pool があればその返値を一回だけ使い、失敗時に reference を再計算して埋めない。
custom がなければ明示 reference service を選ぶ。これは required synthesis resource の欠落とは
別であり、generate_reference_release/synthesis_backend は backend 未提供で dependency_unavailable
を返す。legacy predict_baseline も requires_model の checkpoint 欠落を ValueError で拒否する。
別 opt-in の preflight_baseline と旧入口を混同せず、G05 の metadata 検査だけを全 head の
真正性又は全 caller の厳密接続完成と認定しない。

現 methods.api.predict_profile の density -> predict_mia_bank metadata 経路は存在するが、
reference pool 分岐はない。covariance_density_confidence_details、pool_predictions_details、
predict_pool_attacks_details、predict_reference_pool_details の追加・BackendBinding の詳細契約・
G08-W02 の伝達実装は、この decision で完了したとはしない。通常 clinical density、既存
registry、custom pool の dict へ新経路を黙って接続しない。custom の実 branch は未確認のまま
保持し、branch を必要とする後続受入の次条件を実 callsite/詳細提供元の監査へ結ぶ。

## 原典・取得 epoch・未確認範囲

[claim 範囲](method_claim_scope.md) の G02 記録は DOMIAS AISTATS2023 paper と指定 evaluator
commit9527dab320f9d41372e1f67e0d5c2b80becfdd61 の取得を記録する。本票は保存済み evaluator
11927B / SHA256 d455600f448f8cf072def8dd8790b22c95f6316a69626311a35adfbc0d7b5f8c を
再hashするが、そのことを loader/生成器/BNAF/trained資材/実行closure 全体の忠実性へ拡張しない。
[literature view](literature_registry.json) の旧 requested-pin card が not_acquired を保持する epoch
とは別の取得証拠であり、旧 card/history をこの文書で更新・登録したとは扱わない。

公式 kit confidence の exact pin と全依存を照合した証拠は本票で取得していない。
reference という名前又は既存の定数.5から公式 kit 忠実性を確定しない。未取得の原pin/原kitや
未比較の経路は unverified とし、次条件を exact bytes/revision/rights と設定別比較の取得へ置く。
DOMIAS の KDE 選択そのものを failure と認定せず、既存 adaptation の推定器/前処理/floor/
scale/ties の差を設定ごとに保持する。

G01 の source/settings 監査基盤、G05 の head preflight、G03/G07 の後続接続要件を本票の
文書確認で達成したとはしない。WP-score_semantics-03 の track D は現在 source から着手でき、
track P の G08-W02 自身の依存だけを別に保持する。J01 descriptor/J04診断/原pin取得の全完了を
この文書作成の前提にしない。後続の変更 bytes/具体設定は、それぞれの原要件に従い再比較する。

## 確認範囲と次の実行条件

今回は source と AST の読み合わせ、原要求全leafの対応、文書prefix保存、hash/構造の確認だけを
行う。科学計算、KDE fit、query 実データ、学習、method import、旧値の再計算は0回である。
値保持の根拠は executable bytes と caller/guard/既定値が変更されないことに限定する。
G08-W02 が数値的な旧値保持と実 branch 詳細伝送を検証する際は、n>d線形従属とfull-rank、
正常全.5と特異全.5、floor二値、distractor/分割queryを別 fixture にし、source/全入力/設定/
期待値を実行前に固定して必要監査後に実行する。今回は fixture定義を PASS実行へ読み替えない。

## 読み合わせた source

以下の SHA256 はこの文書の静的読み合わせ epoch を指す。親による統合時に source が変わった
場合は当該記述を新 source に再照合し、この古い証拠のhashだけを付け替えない。

| source | SHA256 |
| --- | --- |
| `src/shadow_zoo/methods/configured.py` | `f4b58b6ccb3fda70ab5220d70a460a05c5b6e8999682ba306984472154becae8` |
| `src/shadow_zoo/tabular.py` | `6e3afcb2caca867d6efa90a979d426d031b5785b3e22b06b555b96283beab33a` |
| `src/shadow_zoo/methods/mia/density_ratio/covariance.py` | `8b5a99d5cc2bb80bef8c5b2e581c75d3ae5fba9209ffd03fe537294f107bdc50` |
| `src/shadow_zoo/methods/mia/density_ratio/gaussian.py` | `2dd4b1d5223aa895722a600c24486da081fdb52a6c6cbcf259326c309228e5d2` |
| `src/shadow_zoo/methods/aia/nearest/reference.py` | `7e2b4794a0d607cede67a4fb47b024f861209356b78ec04a737360882b3b1bb8` |
| `src/shadow_zoo/methods/backends.py` | `e095ba869e8cd485f8bfe514b1efc504d0434036cdee09d4e068eb90a35011c1` |
| `src/shadow_zoo/methods/composition/official_pool.py` | `6e33c4c42455044ccc772aa4eb903a87c8fada329666d126e0549e8866191db5` |
| `src/shadow_zoo/methods/api.py` | `d3da2680448d3fad1883b1ca2329fea2c827817e6000ccd506a366100c605c4d` |
| `src/shadow_zoo/input_contracts.py` | `7029f15f2a00c097ed7e9cc7ba167748520c1488fab5fee008ad8bd5694afcbd` |
| `src/shadow_zoo/methods/composition/aia_baselines.py` | `dbce2eebaecbab77a5fa5dec0e996e427832a3597a30bac19f6df7e616eafb7a` |
