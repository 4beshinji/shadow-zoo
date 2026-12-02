# 固定deltaの統計的epsilon下界

P02-W01は、固定した検定eventについて、独立な機構実行の二項成功数を片側
Clopper–Pearson（CP）限界へ変換し、二つのDP不等式を反転する数値kernelを定義する。
正本は `shadow_zoo.methods.common.privacy_audit`。これは隣接ペアの検証器、
機構の反復実行器、独立性の認証器、workflow接続、機構のDP上界の実装ではない。
隣接gameと公開transcriptの契約は [differential_privacy.md](differential_privacy.md)
を参照する。通常runnerのWilson区間、query単位の低FPR評価、release条件付きの区間と、
本kernelの機構試行についての推定を区別する。

## 原典、導出、Zooの実装範囲

|一次資料・固定版|確認箇所と用途|bytes / SHA-256|
|---|---|---|
|[Jagielski, Ullman and Oprea, NeurIPS 2020 proceedings](https://proceedings.neurips.cc/paper_files/paper/2020/file/fc4ddc15f9f4b4b06ef7844d6bb53abf-Paper.pdf)|§2.2、Algorithm 2。固定した攻撃の成功確率のCP限界とprivacy下界。|445516 / `aecf67f5e180bbc200f1de4343091f27750838cc11a8034831beabd10ea9ec3b`|
|[同論文の公式supplement](https://proceedings.neurips.cc/paper_files/paper/2020/file/fc4ddc15f9f4b4b06ef7844d6bb53abf-Supplemental.zip) 内 `anonymous-auditing-dpsgd-master/paper_with_supplement.pdf`|Appendix A、PDF 13頁。deltaとgroup privacyの対応。|PDF: 441349 / `1b74cc13a7b43f8577211667152a5ca8836b6ec53543f411bb8e001f375dd6e6`|
|[著者実装 `code/bkd_parser.py`](https://github.com/jagielski/auditing-dpsgd/blob/731a71ac19dbef4e9d24668b73a91fe211b73a87/code/bkd_parser.py)、commit `731a71ac19dbef4e9d24668b73a91fe211b73a87`|`clopper_pearson`, `bkd_get_eps`, `bkd_find_thresh`。tail、event、event方向選択とgroup距離の処理を照合。|5481 / `82e3d7e14df339d8459ef79430ffe559cc63fc41bb4c25f39364aca8519aec13`|
|[Dong, Roth and Su, arXiv:1905.02383v3](https://arxiv.org/pdf/1905.02383v3)、2019-05-30版|§2.1、式(5)、Proposition 2.5。両方向DPと二仮説検定errorを二反転式へ対応。Gaussianのdelta曲線を述べるCorollary 2.13とは別。|1480365 / `e14c6e526a925687f31d2c0553a7797d150d842fea651ec8028929c0048f39da`|

公式supplement ZIP自体は85793771 bytes、SHA-256
`a53916a01ac21263f69ba4976983928603053f1d4e9e217d554c8faee06d70d7`。
CPはexactな二項確率の反転であり、正規近似やWilson近似へ置換しない。
「exact」は被覆の構成を指し、浮動小数点の丸めがないという意味ではない。

著者の `clopper_pearson(count,trials,conf)` は下側 `beta.ppf(conf/2)` と上側
`beta.isf(conf/2)` を使用する。`conf` は二側の不被覆率であり、各端点のtailは
`conf/2`。`bkd_get_eps` の最終 `conf=.01` は使用する二端点に各`.005`を割り当てる。
ZooのAPIは片側tail自体を渡すため、さらに二分しない。原論文Algorithm 2の近傍proseに
ある限界方向の記述と、algorithm/証明の方向を区別し、ここでは下限/上限を後者および
DP不等式から導く。成功確率の方向は下記のD1/D0定義に統一する。

著者実装のeventは `score >= threshold` でtiesを含む。探索用の先頭`search_ct`と残部の
評価を分離し、`bkd_L/nobkd_U` と補事象の比の側を選ぶ。探索は `conf=.05` 又はmainの
DKW経路を持ち、同値の閾値更新では昇順で最初のthresholdを保持する。このkernelは
score、閾値探索、tiesの処理を実行せず、事前固定eventのcountsだけを受ける。
著者コードにない任意のdeltaと二不等式ごとの寄与を明示し、group距離への単純除算
`/int(cfg[0])` を採用しない。Appendix Aの複数unitについてのdelta処理はgroup privacyの
多項式を用いるため、固定した隣接1辺のdelta付き反転を距離で割る操作では代替できない。

このkernelは数理的関係を用いるZooのestimator adaptationであり、著者コードの
逐語的な再現ではない。論文の学習機構・攻撃・event探索・確認実行を再現したと宣言しない。
原典の版、該当symbol、tailと二反転式との差分をP02-W01のsource reviewに固定し、
kernelのsource hashと対応させる。数値テストの合格だけでmethod接続を承認しない。

## 入力APIと機構試行scope

公開APIはいずれもJSONに保存可能な `dict` を返す。

```python
exact_binomial_limits(
    successes, support, *, lower_tail=None, upper_tail=None, trial_scope
)
epsilon_lower_bound(
    t_successes, t_support, f_successes, f_support, *, alpha, delta,
    trial_scope, tails=None, event_direction="D1_over_D0"
)
invert_probability_limits(t_lower, f_upper, *, delta)
```

`successes` と `support` はboolを除く整数で、`0 <= successes <= support`。
`alpha` は `0 < alpha < 1`、`delta` は `0 <= delta < 1` の有限値とする。
`delta=0` は有効である。確率限界は有限な `[0,1]` の値とし、範囲外、NaN、Infinity、
不正なcount/tail/scopeは計算前に `PrivacyAuditInputError`（`ValueError` の派生）で拒否する。
例外の `details` は `status="rejected", reason="invalid_input"` を保持し、数値結果を返さない。
count APIのdomain検証が終わってからsupport不足を判定する。不正入力を支持不足へ読み替えない。

`trial_scope` のfield集合は次の七つに厳密に一致する。三つのSHA-256はそれぞれ
64桁の小文字16進文字列であり、任意の識別名をhashとして受理しない。

```json
{
  "schema_version": "dp-independent-trials-v1",
  "unit": "mechanism_execution",
  "pair_sha256": "<fixed pair digest>",
  "event_sha256": "<fixed event digest>",
  "trial_roster_sha256": "<trial roster digest>",
  "sampling": "independent_fixed_count",
  "confirmation": "event_fixed_before_confirmation"
}
```

この表示中の山括弧は説明用であり、実入力には正しいdigestを与える。
scopeは呼出側の宣言と参照の束縛である。宣言やhash自体から、機構試行が物理的に独立、
各側で同じ法則に従う、ペアが本当に隣接する、eventが確認前に固定された、と認証しない。
その実行証拠とownerによる入力対応の検証は別に必要である。

`t_successes/t_support` はD1でeventが起きた回数/機構試行数、
`f_successes/f_support` はD0で同じeventが起きた回数/機構試行数である。
双方のsupportは異なってよい。各側では固定された機構分布とeventに対する
独立同分布Bernoulli試行を仮定する。同じfitから100queryを評価しても機構試行は1回であり、
query数、sampling回数、score行数をsupportへ足さない。10回の独立fitそれぞれに100queryを
与える設計なら、事前に定義したjoint transcriptのeventを1fitにつき一つ採点し、supportは10。

`event_direction="D1_over_D0"` を既定とする。
逆方向 `"D0_over_D1"` は確認結果を見る前に指定し、内部でD1側とD0側の成功数/分母を
交換して同じ計算を行う。結果には入力方向と不等式IDを残す。両方向を自動で試して
大きい下界を選ばない。方向やeventを追加して同時に報告するなら、追加の失敗確率配分と
事前の比較計画が必要であり、この一呼出しのalphaをそのまま全比較へ流用しない。

`invert_probability_limits` は既に与えられた同時確率限界を反転する解析用の関数であり、
count、alpha、trial scopeの正当性や同時被覆を認証しない。手計算oracleや検証済み限界の
算術に用い、未検証の点推定を代入した結果を経験的DP下界と報告しない。

## 片側CPと同時失敗確率の配分

`exact_binomial_limits` は少なくとも一つのtailを要求する。要求したtailはそれぞれ
`0 < tail < 1` の有限値とする。両側を要求する場合はtailの合計も厳密に1未満とする。
未要求の側は計算済み限界として扱わない。
成功数 `k`、支持数 `n > 0` に対して、片側下限Lと上限Uを次で定義する。
`BetaQuantile` は指定したbeta分布の分位点である。

```text
L(k,n;a) = 0                              (k = 0)
         = BetaQuantile(a; k,n-k+1)       (k > 0)
U(k,n;b) = 1                              (k = n)
         = BetaQuantile(1-b; k+1,n-k)     (k < n)
```

したがって `P(L > p) <= a`、`P(U < p) <= b`。実装では上側tailを直接扱う数値経路を使い、
`1-b` の丸めによる偽の端点を避ける。0成功の上限は `1-b**(1/n)`、全成功の下限は
`a**(1/n)` となる。前者は必要に応じて `-expm1(log(b)/n)` で評価する。
内部countの分位点は、得た値を元のbetaのtail式へ戻し、要求tailとの相対残差が
`5e-9` 以下かを確認する。これはbackendの健全性診断であり、被覆確率の誤差を
`5e-9` まで認めるという規則でも、丸め込みの被覆証明でもない。
CPの数学的被覆と、その浮動小数点実装の数値健全性を区別する。
外部のSciPy error policyが `raise` を指定して送出した `SpecialFunctionError`、及び
`warn` とwarnings-as-errorsの組合せで例外化した `SpecialFunctionWarning` も、
構造化した `numerical_failure` として返す。これらのbackend通知をprivacyの
無限下界に変換しない。外部error policyによって診断結果が異なる場合はその来歴を保存する。

`epsilon_lower_bound` の `tails` は `numerator_lower` と `denominator_upper` の
二つのfieldを持つ。省略時は双方 `alpha/2`。明示時は双方正で、
`numerator_lower + denominator_upper <= alpha` を満たすよう検証する。
分子側の下限 `t_L=L(t_successes,t_support;numerator_lower)` と、分母側の上限
`f_U=U(f_successes,f_support;denominator_upper)` を使う。この二限界をunion boundで結ぶと、
同時に `t >= t_L` かつ `f <= f_U` が成り立つ確率は少なくとも `1-alpha`。
union bound自体にはD1側とD0側の間の独立性を必要としない。各側のCPに必要な
独立同分布Bernoulli仮定は残る。片側alphaを二つに使って合計2alphaにしたり、
既に半分にしたtailをCPの内部で再び半分にしたりしない。

予算の和は、受け取った各binary64値を厳密な有理数に変換して比較する。
合計への許容誤差を設けず、最小の正のsubnormal値による超過も入力拒否する。
十進表示の和が同じに見えても実際のbinary64値の厳密和がalphaを超えれば拒否する。
例えば明示tail `.1` と `.2`、`alpha=.3` はこの比較では予算超過となる。
既定の `alpha/2` は通常の値域では厳密な半分だが、極小のsubnormal値では
0への丸めや二つのtailの合計超過が起こり得る。入力domainが有効でも、
この自動配分が正のtailと予算を保てなければ、support0の判定後に
`numerical_failure` / `unknown`、理由 `tail_allocation_precision` を返す。
利用者が指定したtailのdomain違反や予算超過は、これと区別して入力拒否する。

## 二つのDP不等式の反転

固定eventをE、`t=P(M(D1) in E)`、`f=P(M(D0) in E)` とする。
指定した隣接関係で機構が `(epsilon,delta)`-DPなら、Eへの一方向の不等式と、
補集合への逆方向の不等式から次が同時に必要になる。

```text
[event]       t   <= exp(epsilon) * f     + delta
[complement]  1-f <= exp(epsilon) * (1-t) + delta
```

ここで `t >= t_L`、`f <= f_U` を代入した必要条件を反転する。
正の分子と分母がある項については、下界は次となる。

```text
term1: N1 = t_L - delta,       D1 = f_U
term2: N2 = 1 - f_U - delta,   D2 = 1 - t_L

epsilon_L = max(0, log(N1/D1), log(N2/D2))
```

実際の計算は下記の境界判定を先に適用するため、非正分子や0分母へこの対数式を
機械的に適用しない。各不等式のID、分子/分母、寄与、status、支配したtermのIDを保存する。
二つの寄与が浮動小数点値として厳密に同値なら両方のIDを保持する。外部公差でtieを
新しく作らない。DP上界との違反比較APIは今回追加せず、このkernelは自動判定しない。
CP端点の丸め/underflow、非有限又は不整合な数値結果、backendで整数を正確に表現できない
場合は、未確定な数値結果から確定した下界を作らず `numerical_failure` / `unknown` とする。

## 境界の判定順とJSON表現

入力domainを最初に検証する。その後はsupport不足、有限CPの数値失敗、各項の算術の
順とする。片側がsupport 0なら、もう片側のCPや対数を計算して下界を埋めない。

|条件|term status|全体status / bound_kind|値の扱い|
|---|---|---|---|
|不正count、非整数support、不正alpha/delta/tail/scope、範囲外/非有限の限界|未計算|例外details: `rejected` / `invalid_input`|epsilonを生成しない。|
|どちらかの仮説側でsupport 0|`not_evaluated`|`insufficient_support` / `unknown`|`epsilon_value=null`。|
|正tail・有限supportで理論上開区間内のCP端点が丸めにより0/1となる、又は数値計算が失敗する|`numerical_failure`|`numerical_failure` / `unknown`|`epsilon_value=null`。無限下界に変換しない。|
|`N <= 0, D >= 0`。`N=D=0`も含む|`inactive_nonpositive_numerator`|他項と最大値を取る|寄与0。対数や0/0を計算しない。|
|`N > 0, D > 0`|`finite_term`|正なら `finite_lower_bound` / `finite`、全寄与0なら `no_positive_lower_bound` / `finite`|寄与 `max(0,log(N/D))`。|
|解析的に正確な端点から `N > 0, D=0`|`infinite_term`|`infinite_lower_bound` / `positive_infinity`|`epsilon_value=null`。この不等式を満たす有限epsilonが存在しない。|

CPの `k=0` による下限0、`k=n` による上限1は定義上の端点であり、数値失敗とは異なる。
正tail・有限supportのD0上限は厳密には正、D1下限は厳密には1未満である。
特に0FP観測は真FPR=0を意味せず、有限CPから `f_U=0` 又は `t_L=1` が出たときは
`numerical_failure`。解析用反転へ明示的に渡す正確な `f_U=0` / `t_L=1` と区別する。

main APIの返却dictは成功数と分母、指定delta、alphaと各tail、方向、trial scope、
CP限界、各termの不等式ID/寄与/status、支配term ID、全体status、`bound_kind`、
`epsilon_value` を保持する。CPのstatusはmainで集約し、片側が数値失敗なら
`limits` 内の二つの値をnullにする。mainに各側のCPstatusというfieldは設けない。個別のCP限界と
そのstatus、count、tailの詳細は `exact_binomial_limits` の返値で検査できる。
未要求又は未評価の値はnullであり、NaNやInfinityをJSON数値として出力しない。
全体の主要fieldは `status`, `epsilon_value`, `bound_kind`, `terms`, `dominant_terms`。
`terms` は `id="event"` 又は `id="complement"`、`numerator`, `denominator`,
`status`, `epsilon_value` を保持する。main APIはさらに `delta`, `alpha`,
`tail_allocation`, `counts`, `limits`, `trial_scope`, `event_direction` を返す。
解析用反転は `inference_kind="algebraic_probability_limits"` とし、存在しないcountや
信頼水準を補完しない。この関数単独では統計的保証を付さない。

`no_positive_lower_bound` の値0は「この監査から正の下界を得なかった」という意味であり、
機構が0-DPという保証ではない。有限の正下界も、指定したペア・event・deltaに対する
統計的証拠であり、全隣接ペアに対するprivacy上界ではない。

## 独立に導く決定的oracle

期待値はkernel自身の計算結果から作らず、次の有理数式と閉形式から導く。

|case|入力|期待する寄与と全体結果|
|---|---|---|
|第1不等式が支配|`t_L=4/5, f_U=1/10, delta=0`|term1=`ln8`、term2=`ln(9/2)`、`epsilon_L=ln8`。|
|補集合の不等式が支配|`t_L=19/20, f_U=1/5, delta=0`|term1=`ln(19/4)`、term2=`ln16`、`epsilon_L=ln16`。|
|deltaを引く|`t_L=4/5, f_U=1/10, delta=1/10`|term1=`ln7`、term2=`ln4`、`epsilon_L=ln7`。|
|非正分子|`t_L=4/5, f_U=1/10, delta=4/5`|term1はinactive、term2のlog比は非正、全体0 / `no_positive_lower_bound`。|
|解析的なFPR上限0|`t_L=4/5, f_U=0, delta=0`|term1は `infinite_term`、全体 `infinite_lower_bound` / `positive_infinity`、値null。|
|解析的なTPR下限1|`t_L=1, f_U=1/5, delta=0`|term2は `infinite_term`、全体 `infinite_lower_bound` / `positive_infinity`、値null。|
|0/0はinactiveを先に適用|`(t_L,f_U,delta)=(0,0,0)` 又は `(1,1,0)`|0/0の項はinactive、他項はln1、全体0 / `no_positive_lower_bound`。|
|CPから下界まで|D1成功20/20、D0成功0/20、`alpha=.1`、tail各`.05`、`delta=0`|`a=.05**(1/20)`、`t_L=a`、`f_U=1-a`。両項とも `ln(a/(1-a))>0`。|

最後の例では `t_L` と `f_U` をcountsから得る過程を含めて検証する。二項限界の入れ替え、
常時0、一方の不等式の欠落、tailの二重配分を検出する。追加の端点referenceとして、
`k=0,n=100,upper_tail=.05` は `1-.05**(1/100)`、約 `0.029513` となる。

小さいnの全countを列挙した二項確率の直接総和で、各片側の失敗確率が割当tail以下で
あることを確かめる。独立したbeta分布reference、count 0/count n、support0、非正分子、
解析的0分母、極端tail、deltaの増加で下界が増加しないことを検証する。
数値演算で開区間の端点を表現できない場合は失敗として保持し、科学的な無限下界へ
読み替えない。JSONは `allow_nan=False` で保存できることを確認する。

## 呼出側との責任境界

ペア/event/閾値/固定trial数/比較数/停止規則は確認データを見る前に固定する。
探索と確認を混ぜたeventや、未申告の任意停止をこのcount APIが正当化することはない。
P01-W02のペア検証とP02-W02の独立機構trial workflowは別の成果物として接続・監査し、
その実行前にsourceと入力の束縛を再確認する。本kernelだけの検証からそれらを完了扱いに
しない。人物や世帯の真正性、実行乱数の独立性もowner側の証拠を要する。

共通のCP計算を後続のquery低FPR計算が再利用しても、推定対象と支持単位を保存する。
既存のWilson reportから本下界へ変換する暗黙の経路は作らない。通常設定、凍結run、
checkpoint、receipt、旧監査hashと旧sourceでの再開契約を変更せず、新しいschema/sourceの
監査結果は別の来歴として記録する。公開文書には私有入力、実個票、私有artifactのpathを載せない。
