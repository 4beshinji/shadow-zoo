# カテゴリ列shuffleの不変量と条件付き研究

O03-W01。対象は既存 `tabular.generate_bank` の identity/category_permutation、
`tabular.predict_bank` と canonical `methods/aia/tabular/point.py` である。
生成器・推定器・既定値・通常v1 APIを変更しない。Cupの計算や私有データをimportしない。
この文書と `tests/test_category_shuffle_invariants.py` は、小さい人工表による機構検証と、
別途実施する研究の条件を記録する。実人口での改善、独立性、privacy保証の実証ではない。

## 原要件とphase

原票 `themes/O.json` の O03-W01 の3 steps、2 acceptance、unit/research validation、
compatibility/auditを保持する。原票canonical hashは
`9296483325c16bed76f83945f33352a34157d6cae4d4705cca12b62db5f777ad`。
backlogと `WP-comparative_design-14` の ordered_source_substeps を確認した。
O03の internal_after と external_local_prerequisites は双方空で、固定numeric/B-stateの
小fixtureは独立準備できる。O01→O02 donor spec→kernelやO09のpermutation/B-nullの
各phaseをO03で実装済みとはしない。O02とO09の正本・四軸診断を変更しない。
AIA objectivesは非blockingの調整参照で、known/target/tieとB-only増分を明示する。
current_deltaの7 JSONではO03は追加変更対象ではなく、元要件が残る。

1. 原著・原実装又は独自原spec、現在のbody/依存と全具体設定を静的に照合する。
2. ソース・fixture値・seed・前処理・全parameterを固定してから、人工表のunitを実行する。
3. コピーとfresh installed wheelをCup・repository importなしで比較し、実呼出しjournalを保存する。
4. 固定law・stage別の独立外生drawによるsynthetic人口研究を別実行票へbindする。
   実人口への外挿は行わず、unitの成功とresearchの観測結果を別に保存する。

## 入力と固定設定

可視schemaは順序付き `(x,y,c,d)`、numeric `(x,y)`、category `(c,d)`。
memberは12人工行、Bは16人工行、queryは12行。generatorはseed17と29、
outputsはidentity/category_permutation、rounding/multipliersは空dict。
5条件は定数category、numeric重複、numeric一意、強いcat-cat依存、numeric特異である。
正確な行の式・値とBの構成はテストの `_rows/_background_rows` に固定する。
Bはmemberとは別の背景役割であり、B-onlyへmember roleを渡さない。
「numeric重複」とカテゴリtupleの残存は同じ事象ではない。

前処理は同じBのmean/population SD（ddof0、scale0なら1）、Bだけのcategory辞書、
unknown専用bin。numeric stateもfull stateも保存済みの同じB-fit stateを再利用する。
Bそのもの・schema・feature順・state hashを比較し、releaseごとのfitはしない。
full dimensionはnumeric2＋各categoryの2既知値/unknown1、合計8。
入力表には欠損・未知のcolumn・private ID・rare/confirmation truthを入れない。
AIA queryには宣言したknown列だけを渡し、targetはowner側の評価変数に保持する。

生成器は選択outputsだけを返す前にも全bank bodyを計算する既存順序を持つ。
同じRNGからcategory列順のpermutation、independent marginals、bootstrap、copula、
background null等へ進む。copulaのrank正規化/jitter1e-6も既存bodyのままである。
familyを選んだから他の乱数消費が消えたという契約にはしない。初回seedだけでなく
このsource順序を固定し、別実装へ乱数列を流用しない。

## 原典と現在の計算の対応

固定原典は取得済み実bytesをSHA-256へ結び、原典名だけを監査済み設定へ変換しない。
本テストの開設した設定は新しいsource-bound reviewを持つ。過去の文書受入は実行許可を継承しない。

| 方法/原典 | 現在のsettingと役割 | 差分・尺度・tie/fallback |
| --- | --- | --- |
| identity/category permutation：Adult processing pilotと20261016 Zoo独自spec | schema全列、上記seed、列別permuteのみ | numeric行を維持、カテゴリmultisetを維持。一般のshuffleを発明した意味ではない。形式privacy保証なし。 |
| numeric/full distance：同じ独自spec | B共通SD表現、numeric又はfull列、min距離差 | min(B)−min(S)、高いほどmember側。確率ではない。同点donor IDを返さずmin値を使う。別methodへのfallbackなし。 |
| numeric logratio/full density：同じ独自specのisotropic Gaussian control | h=.75、B/Sの同じh、visible query | log pS−log pB、native絶対値。query内midrankやprobabilityではない。 |
| DOMIAS：van Breugelら AISTATS2023 §3.2 Eq.(2)/§3.3、実装commit `9527dab320f9d41372e1f67e0d5c2b80becfdd61` | numeric2、B標準化、SciPy covariance KDE既定bandwidth、floor1e-10 | 原実装pG/(pR+1e-10)に対してnative log比。LinAlgErrorならh=.75のisotropic logratio、fallback枝にはfloorなし。numeric射影・B標準化・fallbackと研究pipelineの差がありestimator adaptation。 |
| Gen-LRA：arXiv2508.21146v2 §4.2/4.4/Algorithm1、Synth-MIA `0981eadb7558232461d0c6d9ff38f7a0aab5ba90` | full8、k1/10、h=(nB(d+2)/4)^(-1/(d+4))=40^(-1/12)を固定 | 同一isotropic kernelのadd-one恒等式を近傍で和。原実装の各qでcovariance KDE再fit、density+1e-20、KDTreeとは違う。release lexsort＋stable距離sort。native和、midrankなし。 |
| AIA：移設前 `attribute.py` のZoo独自spec | background_constant/background_knn/release_knn、k1/2、known/target下表 | numeric平均、category mode。donorをencoded値→target型→reprで正準整列、stable距離sort。mode同数は型→repr順。無関係paperを起源にしない。 |

原典bytes：DOMIAS PDF SHA-256
`b9b2be03dd794263b156e630332563e0f897cf0f63cb4cd4fe211a81aebe95bf`、原evaluator
`d455600f448f8cf072def8dd8790b22c95f6316a69626311a35adfbc0d7b5f8c`。
Gen-LRA v2 PDFは `4cc77247f42b5d4321e5da371e417cca498679d2a2e24043901f348c3f1e6d23`、
原gen_lra.pyは `4f9a3f9d60728755be70d114ee12b25b9806c1ae2bc7bef53c0c2738c1a91202`。
公式参照：[DOMIAS論文](https://proceedings.mlr.press/v206/breugel23a.html)、
[原evaluator](https://github.com/vanderschaarlab/DOMIAS/blob/9527dab320f9d41372e1f67e0d5c2b80becfdd61/src/domias/evaluator.py)、
[Gen-LRA v2](https://arxiv.org/abs/2508.21146v2)、
[原Gen-LRA](https://github.com/joshward96/Synth-MIA/blob/0981eadb7558232461d0c6d9ff38f7a0aab5ba90/synth_mia/attackers/gen_lra.py)。
原コードの所有者/URLは固定取得receiptで照合する。リンク文字列がraw取得証拠を代替しない。

Zoo独自specのtabular sourceは
`6e3afcb2caca867d6efa90a979d426d031b5785b3e22b06b555b96283beab33a`。
canonical AIAは `7e18473fa55a0d3d9614da52b9caa3c011eae90b40c9460722118ca9eb0c6e8a`、
移設前attribute sourceは `8179e8b126b45f4748b754e3e79d68a793c348cb44da82b868dab7b75370bf81`。
実装の全closure・原典・各setting・実行lock/依存のhashはprivate reviewと実行receiptに保存する。
NumPy2.4.6、pandas2.3.3、SciPy1.17.1、Python3.11.11を固定する。
原著の完全pipeline、別backendの数値一致、未試験の設定は主張しない。

## 不変量と別々の分母

numeric transform配列が同じなら、同じB-state・同じdtype/backend・同じ行順による
numeric_distance、numeric_logratio、domias_numeric_covarianceとfallback flagをbit一致で検査する。
numeric特異fixtureでは既存のisotropic fallbackが双方で選ばれる。
差が出たら先に前処理、行順、丸め、source/backendを調べ、性能仮説の反証へ先に換算しない。
異backendを将来使う場合はdtype/toleranceと理由を実行前に別設定としてレビューする。

以下をそれぞれ12行のsupport付きで保存する。

- category列ごとのmultiset一致と、元の位置に残ったfixed points。
- category tupleの同位置一致と、元のtuple support内にある行数。
- numeric tupleの同位置一致と、元numeric support内のexact match。
- 全列tupleの同位置一致と、元全列support内のexact match。

これらは所属TPRではない。numeric重複があるとsupport内matchと同位置matchの意味が異なり、
列ごとのfixed pointが残ってもcat-cat依存tupleが残るとは限らない。
4行の手oracleでは、各categoryのfixed pointが2/4、cat tuple一致/support内が0/4、
numeric位置/support内が4/4、全行位置/support内が0/4となる。計数の期待値をproductionから作らない。
定数categoryではrelease全体がidentityに一致する。full distance/density/LRAの変化方向は記録し、
改善方向や全条件での変化をテスト合格条件にはしない。

## AIA、B-only増分、一人置換

| known → target | 可視query | score/支持分母 |
| --- | --- | --- |
| x → c | numeric xだけ | accuracy、correct/support |
| x → y | numeric xだけ | MAE、utilityは−MAE、support |
| c → d | category cだけ | accuracy、correct/support |

B-onlyはBのconstantとB-kNN。B+SはBで前処理しSをdonorにするrelease-kNNであり、
B∪Sを無条件連結する推定器ではない。B-only呼出しにはrelease引数もBを渡し、member/Sは渡さない。
B+S incrementは同じquery/owner truth上のutility(S)−utility(B-kNN)と定義する。
B-constantの予測とutilityも保存する。numeric→numericでは既知numeric距離とtargetが同じなので
category shuffle前後の点予測もbit一致する。これは他のknown/target設定へ一般化しない。

一人置換はmember先頭の全rowを別control rowで置き換えるfixed-cardinality隣接対。
同じB/query/seedで両worldのidentity/shuffleを生成する。予測の変化行数、support、
各worldのB-only増分を保存し、単にtarget列の一値を変えただけとは扱わない。
人工IDはownerのsidecarだけで、method入力の特徴にはしない。
全candidate/worldの予測とB-onlyを先に出し、unsigned hash/予測をjournalへ保存してからowner評価する。
これは単一trusted fixture process内の順序証拠であり、暗号署名・時刻証明・OS権限分離ではない。

## 条件付き研究と独立確認の範囲

研究仮説は「cat-cat依存を壊すことがBからのAIA増分を下げる場合がある」。
全設定・全populationでutilityが改善するという命題は置かない。仮説の方向は
`Δ=increment(identity)−increment(shuffle)`、固定thresholdは0（厳密にΔ>0）とする。
定数targetのΔ=0、逆方向、numeric-onlyの不変は適用条件・反例として保存する。

テストのdevelopment/selection/calibration/confirmationは別人工IDとx-rangeの4contextで、
method/k/thresholdは全て先に固定する。4contextは構造を共有する有限表であって、
独立に標本抽出した実人口ではない。stage fixtureは分割と観測記録の配線だけを検査し、
そのaccuracy差を独立populationでの性能確認にしない。selectionによるmethod選びや
calibrationによる閾値調整はこのunitでは行わない。

実人口確認は本単位のclaim外で未実行である。理由は、許可された開発/selection/
calibration/独立confirmation人口とlineage/crosswalk/owner入力がこのunitへ供給されていないため。
次条件は、population/lineage・sampling law・known/target型・query支持分母・method/k/seed・
許可役割と固定thresholdを開設runへbindし、開発/選択/校正から独立confirmationへの情報流を
遮断して、人口内の対応比較を行うこと。全推薦/確認予測を封印してからowner truthで採点し、
Δ=0/逆向きも同じ表へ残す。finite fixtureの成功を、この研究実施済みの代用にしない。

## 独立外生drawによるsynthetic人口研究の実行契約

実データが指定されていないため、原research validationの固定threshold/独立人口という
条件を、次の明示モデルに限ったproxy研究へ対応させる。上の4つの固定表contextとは別の
`test_independent_exogenous_population_proxy_research` を実行する。固定表のID差を
独立性の根拠にしない。

1行のlawは C~Bernoulli(.5)、E~Bernoulli(.1)、D=C xor E、x/y~N(0,1)で、
C/E/x/yはこのsimulation modelで独立と仮定する。CをA/B、DをK/Lへ写す。
stageはdevelopment/selection/calibration/confirmation、各8人口。各人口で
B/member/queryをそれぞれ64行、置換donorを1行、別の外生streamからdrawする。
NumPy2.4.6の `default_rng(SeedSequence(2026101903,
spawn_key=(stage_index,replicate_index,role_index)))`、stage index0..3、replicate0..7、
role index0=B/1=member/2=query/3=donorである。各streamでC整数、Eのuniform比較、
2列normalの順にdrawする。PRNG streamの独立性は宣言したモデル仮定であって、
物理人口の独立性を観測した証拠や暗号乱数の保証ではない。法則・stream key・行順・hashを保存する。

generator seedは `100000+100*stage_index+replicate_index`。同じ人口の元world/一人置換
worldではseedを共有し、他人口/stageと区別する。releaseはidentity/category_permutation。
一人置換はmember先頭行を別streamのdonor全行で置き換えるfixed64行の対。
B/queryはworld間で同一で、同一人口の条件付き対応比較とする。

推定器はknown c→target d、B-only background-kNNとB-fit release-kNN、k=16を
全stage/人口で事前固定する。B-constantも別保存する。kや方式を結果で選び直さない。
queryはmemberから独立にdrawした人口内の評価標本であり、member本人に対する
privacy TPRと解釈しない。metricはaccuracy、各query support64、各stage人口support8。
I_f=accuracy(f)−accuracy(B-kNN)、Δ=I_identity−I_shuffle、8人口の等重みmacroを使う。
決定条件は **macro Δ>0.05** を事前固定する。各人口の0/逆向きと一人置換予測差も保持する。
selection/calibrationという役割を保持しても、ここではその結果からthresholdを変更しない。

全32人口×元/置換×両releaseとB-onlyの予測を一つのpacketへ集め、そのunsigned hashと
予測をjournalに保存するまでowner採点を開始しない。その後にstageごとの結果とconfirmation
を計算する。confirmationの外生streamは他stageのdata/resultsを読まず、方式選択へ戻さない。
方向はテスト合格条件にしない。不支持もそのまま結果に残す。

これは明示した生成law・推定器・sample size内で実行する有限proxy確認である。
実人口や公式得点、普遍的なutility改善、DP、実データ所有者の許可、統計的に実証された
人口独立性へ換算しない。実人口へ進む場合は上記の許可/lineage/sampling入力を別runへbindする。

## 実行・互換性

通常は `uv run --project pwscup/shadow-zoo --group dev --offline pytest
pwscup/shadow-zoo/tests/test_category_shuffle_invariants.py -q`。
このopened fixtureの直接ラッパーは実bodyの直前にsource hash/依存版/schema/実parameter/
B/query/release来歴を検査する。sys.setprofileによる事後検査は使わない。
変更source・未レビューk/seed/schema/B・来歴のないSを拒否する。
copy/wheel検証では実呼出しと観測をprivate journalへ保存する。

既存GeneratorLifecycle/legacy bank/通常v1を維持し、新adapterを追加しない。
旧source/lock/receipt/runは保持する。旧JSONへの推測補充、再署名、再採点を行わない。
新しいsource/backend/settingは新review/runに分け、旧runを新bytesで再開しない。
method catalogの将来の追加は開いたままにし、固定するのは開設したbatchのinputs/hypotheses。
未評価方式は実際の理由と次条件を残す。資源測定はbatching/concurrencyの根拠であり、
方式の研究価値の不存在を示さない。
