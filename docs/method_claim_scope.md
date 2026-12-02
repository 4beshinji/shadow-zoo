# 再現・推定器適応・独自specのclaim範囲

このG02-W01 decision recordは、監査の受入verdictと、何を再現・適応したという科学的claimを
別に記録する仕様です。3例の静的な分類根拠を示し、既存の計算、KDE選択、tabularの
「estimator adaptersであり原著pipeline全体の再現ではない」という説明を維持します。
schema、validator、接続guardを実装する作業ではなく、新しいmethod接続・原著忠実性の認可、
実機構の実行、性能や形式privacy保証を発行しません。

## 三分類と判断の単位

分類の単位はmethod名だけではなく、game、可視入力と権限、推定対象、式、前処理、
fit/sample/predict、score尺度、ties、fallback、依存、実験pipelineとその設定です。
人の比較判断と取得bytesの一致は別の証拠です。hashの一致だけで意味を判定しません。

| `claim_scope` | game / 権限 / 推定対象 | 式・計算との対応 | 実験pipelineについて主張する範囲 |
| --- | --- | --- | --- |
| `paper_pipeline_reproduction` | 指定版の原論文に対応するgame、利用可能な観測、fit・調整label、対象unitとestimandを明示する | 原論文と対応する原実装・呼出先・前処理・scale/ties/fallback/依存・設定の比較を持つ。意図的な相違とその影響も開示する | 指定したdataset/分割/学習・生成/調整・校正/確認/metric/反復を含む再現範囲を列挙する。式だけの一致から全体再現へ拡張しない。再現の成否・性能結果は別status |
| `estimator_adaptation` | 継承した原著の推定対象と、実際に使うgame/入力権限/単位を対比する | 継承式・原実装をpinし、表現/学習器/帯域/出力尺度/同点/補正/失敗枝の変更をsettingごとに書く | Zooで独立に組んだ評価pipelineの範囲を記す。原著の全benchmark、trained資材、性能や定理の適用を自動継承しない |
| `project_original` | このprojectで定義した具体的control又は機構のgame/権限/estimandをoriginal_specへ結ぶ | 独自specと実装bytes、採用した既知の演算・一般式、他方式からの継承を区別する。無関係paperを起源に付けない | このspecの構成・評価契約を主張する。一般の距離、KDE、対数、近傍法そのものを発明したとは主張しない |

資料不足や分類未決は`claim_scope=unknown`としてcatalogに残し、不足資料と次の取得/レビュー条件を
持たせます。unknownは第四の再現種別又は受入verdictではありません。原著全体の再現を
意図するがまだ確認できない候補も、その目標claimと実際の確認statusを別に保持します。
新candidateの登録・開発を既存方式の性能や原典取得の成否へ従属させません。

## 固定した原典・原実装・独自spec

2026-10-19に次の実bytesを照合しました。PDFの該当ページをrenderして式と見出しを目視しました。

| ID | 原典と版 | bytes / SHA-256 | 今回の閲覧範囲と未確認範囲 |
| --- | --- | --- | --- |
| D-P | [van Breugelほか、DOMIAS、AISTATS 2023 / PMLR 206](https://proceedings.mlr.press/v206/breugel23a/breugel23a.pdf) | 8564222 / `b9b2be03dd794263b156e630332563e0f897cf0f63cb4cd4fe211a81aebe95bf` | §3.2 Eq.(2)の密度比、§3.3の推定器選択、PDF pp.3–4。KDEも許容される。原著の全benchmarkは再実行しない |
| D-I | [DOMIAS著者evaluator](https://github.com/vanderschaarlab/DOMIAS/blob/9527dab320f9d41372e1f67e0d5c2b80becfdd61/src/domias/evaluator.py)、commit `9527dab320f9d41372e1f67e0d5c2b80becfdd61` | 11927 / `d455600f448f8cf072def8dd8790b22c95f6316a69626311a35adfbc0d7b5f8c` | `evaluate_performance`のmember/holdout/reference分割、generator fit/generate、kde/bnaf/prior、density-space floor。指定rawの再取得が既存pinと一致。全loader/生成器/BNAF/学習資材/実行依存の忠実性は未照合 |
| L-P | [Wardほか、Gen-LRA](https://arxiv.org/pdf/2508.21146v2)、arXiv:2508.21146v2、2026-05-08 | 1304090 / `4cc77247f42b5d4321e5da371e417cca498679d2a2e24043901f348c3f1e6d23` | §4.2 Eq.(4)、§4.4 Eq.(6)とEq.(7)、§4.6/Algorithm 1、§6.1–6.2。RとR+qを別にfitする記述と、原著のordinal/k=10の評価条件を区別 |
| L-I | [Joshua Ward名義のSynth-MIA公開source](https://github.com/joshward96/Synth-MIA/blob/0981eadb7558232461d0c6d9ff38f7a0aab5ba90/synth_mia/attackers/gen_lra.py)、commit `0981eadb7558232461d0c6d9ff38f7a0aab5ba90` | 7569 / `4f9a3f9d60728755be70d114ee12b25b9806c1ae2bc7bef53c0c2738c1a91202` | `GenLRA._fit_estimator/_compute_attack_scores/_compute_log_likelihood_ratio/_find_closest_k_points`、`multi=False`。同pinのbase/utils/README/requirementsも私有票へ保存。このcommitがL-P版の全benchmarkに使われたことは未確認 |
| Z-S | Zooのexternal settings導入前の`src/shadow_zoo/tabular.py` snapshot、2026-10-16取得版 | `6e3afcb2caca867d6efa90a979d426d031b5785b3e22b06b555b96283beab33a` | `predict_bank.full_distance/numeric_distance`の背景fitと距離差。今回の具体的controlのoriginal_spec/原実装。現generic tabularと同bytesで、数学的一般式の新規性を主張しない |

L-Iは公開sourceを取得済みであり「コードが存在しない」とは記しません。一方、そのpaper版との
対応、全runtime closure、trained設定、実験資材まで確認済みとはしません。BNAF、multi枝、
KDTree同距離順、数値端点など今回比較しない範囲を他の実装で補完せず、次の取得/比較条件へ残します。
原論文・著者コード・Zoo独自specはそれぞれの識別子で持ち、同じ出典にまとめません。

分類fixtureでは、D1/D2/L1/L2/Z1は数値列xだけのschema、L3/Z2は数値xとカテゴリgのschema、
D3/L4は現clinical COLUMNSと列role対応を用います。下表の9行はk/encoding/旧method名を
区別した14 variantへ展開してsource hashを結びます。fixtureの入力条件や分類は静的な宣言で、
実データ抽出、原著と同じ実験、動的backend検証を済ませたものではありません。

## 例D：DOMIAS covariance adaptation

対象claimは「可視release S、許可背景B、query qから、背景密度に対する生成密度の比を推定する
row-level release MIAのadapter」です。元member/所属truth、生成器内部、私有IDをpredictへ
追加しません。Bの公開性・保護scopeはowner証拠の問題で、role名だけから公知と認定しません。
論文D-P Eq.(2)の`p_G(q)/p_R(q)`を継承します。KDEを選ぶことだけをDOMIASの原理違反とは
しません。D-P §3.3は推定器の選択肢を示し、D-Iにも`density_estimator='kde'`の実装があります。

| setting / 実symbol | 前処理と密度fit | 尺度・ties・fallback | claimと差分 |
| --- | --- | --- | --- |
| D1 `tabular.mia.covariance_logratio`、schemaは数値列x、`columns=['x'], bandwidth='scott', denominator_floor=1e-10, fallback_bandwidth=0.75`。`configured.predict_mia_bank` | Bのmean/sdで同じ列を変換。S/BへSciPy covariance KDEを別fit。`n_S,n_B>d`をpreflight | `log p_S(q) − log(p_B(q)+1e-10)`のnative値。rank変換なし。同値scoreをそのまま保持。`LinAlgError`時はh=.75のisotropic logratioへ切替え、この枝では分母floorを使わない。非finite結果は拒否 | `estimator_adaptation`。D-Iのdensity-space比をlogへ写し、公開B由来の前処理と入力条件、明示fallbackを持つ。BNAF又は原著全pipelineの再現ではない |
| D2 `tabular.predict_bank`の`domias_numeric_covariance`、schema.numeric全部、SciPy既定bandwidth、floor=1e-10、fallback h=.75 | B由来numeric state。S/Bへcovariance KDE | native logratio。特異時はisotropic logratio、floorなし。`DOMIAS_covariance_fallback`を返す | 同じadapter分類でもD1とは選択列/params/入口を別にbindingする |
| D3 clinical `covariance.density_attacks`の`mia_domias_continuous`、COLUMNSのうち非categorical列、既定bandwidth/floor=1e-10 | clinical role profileに依存し、B由来`ordinal_reference`の数値scaleは`max(sd,1e-8)`。任意CSV用入口ではない | raw logratioへ`rankdata(...)/(n_query+1)`を適用。平均rankが同点を共有しquery集合で値が変わる。特異時はB由来`h=(n_B(d+2)/4)^(-1/(d+4))`のisotropic logratio、floorなし | 別の`estimator_adaptation`。native絶対scoreと同一尺度ではなく、posterior membership probabilityではない |

D-Iはgeneratorをmemberへfitしsynthetic/validationを生成し、member/nonmemberをまとめて評価する
evaluatorです。ZooのS/B/qだけのscore入口とその実験全体を同一視しません。
真の密度比の可逆変換に関するD-Pの性質を、分母floor、有限標本推定、数値列だけへの射影、
one-hot/ordinalやrank変換へ条件なしに移しません。原著と同じ性能・表現不変性は未確認です。

## 例L：固定hの局所影響

`n=|B|`、固定した同じisotropic Gaussian kernelを`K_h`として、
`p_B(s)=(1/n)Σ_{b∈B} K_h(s−b)`と定義します。Bへqを追加する際も同じkernelを使うと、

```text
p_(B+q)(s) = [n p_B(s) + K_h(s−q)] / (n+1)
L_k(q) = Σ_{s∈N_k(S,q)} log{[n p_B(s)+K_h(s−q)] / [(n+1)p_B(s)]}
```

が代数的に成立します。これは指定した固定kernelのadd-one恒等式です。L-P Eq.(6)の局所対数差と
対応しますが、Eq.(7)の漸近近似、任意の再fit推定器、原著全pipelineの一致と同じ主張ではありません。

| setting / symbol | 権限・前処理・parameter | 尺度・ties・fallbackと原実装との差 |
| --- | --- | --- |
| L1 `configured.predict_mia_bank`、`tabular.mia.local_influence`、数値schema x、`columns=['x'], neighbors=1, bandwidth=0.75` | S/B/qのみ。Bのmean/sd。h=.75をBとB+qで固定する。fitする生成器や所属truthは受け取らない | nativeな近傍和。releaseをencoded値でlexsortし、距離をstable argsort。同距離の異なる点はlex順、同じencoded点の重複は保持。自動KDE再fitやfloor追加はしない。k不足は拒否 |
| L2 同入口、同じx、`neighbors=10, bandwidth='normal_reference'` | hをBのnとencoded dから一度決め、B+qの仮想計算でも固定。n_S≥10が必要 | L1と同じnative尺度だが別parameter binding。L-Iのcovariance KDE再fitと同じ処理とはしない |
| L3 legacy `tabular.local_influence/predict_bank`、`gen_lra_onehot_k1/k10` | B由来SD+onehot+unknown、hはBとencoded d由来で固定 | native和。tabularには同式の旧bodyが残り、methods側kernelとsource/guardが異なる。両者をdelegation済みと扱わない |
| L4 clinical `covariance.density_attacks`の`mia_gen_lra_{ordinal,onehot}_k{1,10}` | clinical COLUMNSを対応encoderで変換、B由来h、kは1又は10 | 計算kernelは`methods/mia/local_influence/kde.py`。最後に平均midrank/(n_query+1)へ写す。L1–L3のnative和と別setting/尺度 |

現L1/L2のconfigured入口は`tabular.local_influence`をimportして呼びます。
L4のmethods側kernelへの統合・delegationを、この文書の分類作業で実装したとは扱いません。

これらは`estimator_adaptation`です。L-Iは`_fit_estimator`でSciPy covariance KDEをBとB+qへ
毎回fitします。`bw_method='silverman'`でもdata covarianceと標本数が変わり得るため、
同じ固定isotropic hとは異なります。L-Iはdensityへ各`1e-20`を加えてからlogを取り、
近傍はKDTreeで選びます。既定k=200とpaperの評価k=10も分けます。KDTree同点順の
backend依存性はこの文書で実証していません。baseの評価wrapperはtruthを別に構成し、
utilsはsynth又はreferenceへのfitを選択できるため、ZooのB固定前処理の自動再現ではありません。
同pinrequirementsはlibrary名の列挙でversion固定がなく、原著実行環境の完全一致は未確認です。

## 例Z：Zooの距離control

Z1は`configured.predict_mia_bank`の`tabular.mia.distance`、数値schema x、`columns=['x']`です。
S/B/qだけを受け取り、B由来mean/sdで共通に変換した後、

```text
score(q) = min_{b∈B} ||q−b||_2 − min_{s∈S} ||q−s||_2
```

を返します。releaseに近いほど高い向きのnative距離差で、確率尺度ではありません。
同距離候補のIDは出さずminimum値なので同値最小値の選択順はscoreへ影響しません。
空表・列不整合は入口条件で拒否し、別距離やclassifierへのfallbackはありません。
Z2の旧`tabular.predict_bank.full_distance/numeric_distance`はschema全列/数値列で同じ構成を
持ち、前者はB由来onehot+unknownも使います。Z1/Z2は選択列と入口を別にbindingします。

この具体的controlの分類は`project_original`、original_specはZ-Sです。一般のEuclidean距離、
最近傍又は他論文のDCRを発明したという意味ではありません。無関係のpaperを独自specへ
付けたり、この分類からすべてのclinical distance機構を一括分類したりしません。
Z1の明示feature選択はexternal setting化による拡張で、原著benchmarkの忠実性は主張しません。

## 誤表記、unknownとG03への引継ぎ

| 誤表記例 | 必要な訂正 |
| --- | --- |
| row-level release MIAを、モデル出力が必要な別gameの完全再現とする | game・可視入力・label/学習権限の差を記録し、対象claimを修理する |
| D3/L4の0から1のmidrankをmembership probability又はnative logratioと呼ぶ | query集合依存の順位尺度と明記し、確率の校正根拠が無いことを残す |
| 固定h恒等式が一致したのでR+qのcovariance再fit、前処理、原著全pipelineも再現したとする | 固定kernelの代数一致と原実装/実験pipelineの一致を別statusにする |
| Z1が距離を使うので無関係paperの再現、又は距離一般式がprojectの新規発明とする | 具体的controlのZ-Sと継承した一般演算を分ける |
| KDE採用だけをDOMIASの原理違反とする | D-P §3.3とD-Iのkde枝を確認し、実際の前処理・scale・floor/fallback・評価差を比較する |

G03-W01へ渡す将来v2仕様では、`claim_scope`はverdictと別fieldです。
`verdict`が受入語彙のいずれかでも、scopeが欠落/unknown/未対応ならv2で受理しません。
3分類の値があることも十分条件ではなく、game/入力権限/estimand/式とpipeline、
原典又はoriginal_spec、前処理・尺度・ties・fallback・依存・差分の根拠と比較statusが必要です。
不足を適切にunknownとするcatalog表示と、実行の認可を分けます。

現`MethodAudits`はv1 readerです。`ACCEPTED`の`first_party_original`、
`conforms_to_declared_contract`、`documented_adaptation`は既存のまま保持し、この文書で
claim_scope検査が追加されたとは扱いません。v1 verdictからv2 scopeを推測補完せず、
新review IDと人の比較で記録します。旧票・run・checkpoint・plan anchorは上書きせず、
旧source再生と新sourceでの新runを分けます。

私有の静的reviewは、D1–D3/L1–L4/Z1–Z2の各parameter/列/scale/fallbackと全source hash、
原典pin、宣言的な分類正負例・期待値導出を結びます。新しいbackend、task/列、bandwidth/k、
source、game又は再現claimへ変更するときは新reviewを作ります。静的に解けない数値/backend/
同点/lifecycleの疑問にはその質問の動的監査が必要です。今回その実行は行いません。
