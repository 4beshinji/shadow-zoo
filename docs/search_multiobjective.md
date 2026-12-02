# 多目的 game・推薦集合・確認費用の決定票（E08-W01）

本書は Zoo 独自の `search-multiobjective-protocol-spec-v1` である。
多目的研究の入力、推薦集合、確認費用、不確実性の意味を決める文書であり、
`multiobjective-search-v1` の実装・runner 設定・実研究 run を作成するものではない。
将来の vector block の予定呼称 `multiobjective-search-v1` は、E01/E04 共通の新設定
`shadow-zoo-comparative-search-v1` と新 output に接続する設計である。
本書の protocol-spec ID、予定 vector block、共通比較 schema を別 field に記録し、
旧 bayesian-search-v1 / cross-evaluation-v1 を自動変換しない。
将来の numerical body は `methods/search/multiobjective.py`、比較 driver は
`comparative_search.py` の予定正本を使う。既存単一 winner の v1 を変更しない。

[探索比較](search_comparison.md) が情報開示、共通初期情報、方策比較、確認 barrier の正本、
[typed objective](search_objectives.md) が raw metric、支持、可否、group と utility の正本である。
本書はその予算・GP/EI・既存推薦規則を再定義せず、別 vector descriptor と panel を追加する設計である。
既存単体 mean_auc/mean_tpr/mean_fpr と横断 v1 mean_auc/maximize の受理条件を保持する。
E04 の L06 `MetricResultV2` と finite-only provider を複製せず、新しい型も実装済みと扱わない。

## 攻撃者と公開者を別 game にする

| game | raw vector と方向 | 必要な入力と比較範囲 |
| --- | --- | --- |
| attacker | 宣言した攻撃強度 maximize、攻撃費用 minimize | 固定 release/background/query、可視 schema・許可 fit、攻撃 task、metric、校正 policy と FPR 条件。例は calibrated TPR と CPU 秒であり、raw score を AUROC と混合しない |
| publisher | utility maximize 又は loss minimize、risk minimize、公開処理と監査の費用 minimize | 異なる release/公開機構を含む別 game/question。utility の許可 train/selection/test task と、固定した攻撃評価者・risk 定義・生成予算を必要とする |

攻撃強度は metric ID/revision、game、target/known columns、unit、方向、支持、
校正・許容 FPR を含む descriptor で束縛する。AIA 誤差、row MIA、group MIA、
selector 学習用 AUROC、下流 utility を同じ risk の別名にしない。
公開者の risk に TPR を採用するなら、同じ校正・支持条件で高い TPR ほど悪いため minimize とする。
形式 DP の epsilon/delta と経験攻撃 risk は別 field に保存し、一方を他方へ換算しない。

公開者の内側 attack 選択は **開発段階**で独立に宣言する。
公開候補ごとの許可 attack catalog、共通初期、seed block、情報・fit/sample 予算、
selection metric/FPR 条件、同点規則、終了規則を固定し、各公開候補に適用した実費と失敗を残す。
選ばれた attack の ID/source/config/fit state/calibration policy を封印してから公開側の推薦を封印する。
確認時はその固定 attack の確認 risk を測る。確認 truth/score を見て attack、帯域、
reference、公開候補や重みを選び直さない。
「全 attack の最大値」を別 estimand とする場合は、確認する attack 集合と最大化を開発前に宣言し、
全点の採点費用と多重性を記録する。後から観測最大を採用して元の固定 attack 確認と呼ばない。
探索済み attack の結果だけから未知の攻撃者に対する最悪 risk を証明したとはしない。

攻撃帯域だけを変え、release/task/model/preprocessor/seed/test が同一なら、utility は同じ測定参照である。
測定済みなら constant_by_design と差0、未測定なら not_evaluated を表示する。
この条件で attack-strength/cost の二目的を扱うことはできるが、utility を新しい第三目的の
改善・trade-off と表示しない。公開処理を変える研究は E04 の別 game/schema/許可学習入力を要する。

## 開発前に固定する vector packet

以下を canonical finite JSON（UTF-8、sorted keys、compact separators、allow_nan=False）へ含め、
実物の source/lock/role/input と解決した参照を束縛する。未束縛の設計例では score を開封しない。

| block | 必須事項 |
| --- | --- |
| identity | schema/spec revision、question/game、ordered objective IDs、候補 ID と実 parameter/source 対応、baseline、metric/game 定義参照、target/known columns、ordered query/role hashes |
| each objective | raw 単位・方向・式、集約/人口重み、finite/status/support、校正/threshold receipt、group/utility 権限、制約と unknown rule。任意の signed finite raw value を保持し clip しない |
| orientation / normalization | 全目的を高い方がよい座標へ写す符号と式、事前固定の anchor L/U と U>L、raw の物理単位、変換版、外挿規則。正規化しない場合も理由と座標単位を明記 |
| reference | HV reference の全座標、raw と変換後の対応、単位・方向・版、選定理由。確認結果で動かさない |
| scalarization | 各 scalarization の事前 weight vector、重み単位と正規化、式、direction、同点、weight の集合/割当。各観測後の新しい重みは別 policy action と予算へ記録 |
| observation | E01 の setting×seed-block 開示、全 raw vector と付随 status、受領 policy/history、再利用と新規開示、全計算費・失敗 attempt |
| confirmation | single panel / whole-front panel の目的、開発選択関数、封印する ordered set、全 point×seed block の費用、全推薦→全予測/閾値→全採点の barrier |
| uncertainty | fixed source/release/seed 条件、独立 unit と evidence、joint index/transcript、重み/集約、区間法・水準・多重性、invalid replicate policy、未確定理由/次条件 |

必要な支持・FPR 可否・権限が不明ならその候補の vector は unusable/unknown として保持し、
有限成分だけの平均やゼロ補完で Pareto/HV/GP に通さない。
no_recommendation、least_violation 診断、all_nonmember の退化は E04 のまま別 field に残す。
vector 次元・objective 順・尺度/source hash・候補 ID の不整合は contract error であり、
別 metric や algorithm へ fallback しない。

正規化する例では、raw 最大化目的 x に y=(x−L)/(U−L)、最小化目的 c に
z=(U−c)/(U−L) を使う。L/U は開発 score から都合よく再推定せず、anchor の出所と実値を固定する。
範囲外 raw を自動 clip しない。全候補/方策へ同じ変換を使う。
変換と reference が変わった場合、別設定・別比較として保存する。

## 方策と原典・実装の状態

一様ランダム、事前 scalarization、EHVI 系 adaptation を別 policy ID として保持する。
それぞれ同じ候補集合、共通初期 ID/順、vector 観測契約、role と E01 情報予算を使う。
一様ランダムは残りの **具体 ID** の重複なし一様順列とし、連続値一様や機構一様と混同しない。
seed/RNG/版・実順列は接続時に保存し、未実行の現在は実 RNG state を捏造しない。
scalarization は上の変換済み目的と事前 weight の宣言式で選ぶ。確認後に weight を最適化しない。
一つの weight だけの winner と、複数 weight による候補集合は異なる推薦 panel とする。

EHVI 系は将来の比較候補であり、この文書による実装・原著準拠・優越の承認はない。
原 work が指定する Daulton et al. arXiv:2006.05078v3 §3/E.1.1/F.3 と、著者実装の
完全 revision/closure/利用条件、計算 symbols、実 backend の保存 bytes は本 unit で未取得である。
次条件はその一次資料を取得し、具体 setting ごとの acquisition、posterior、batch、noise、
MC、ties、reference、finite 挙動と dependencies を新 source hash に対して照合すること。
EHVI、qEHVI と noisy 積分型を同一仕様として登録しない。どれを使うかも具体的に固定し、
未確認 backend は未接続のまま catalog に残す。別方式で代用して合格させない。
既存 BO は固定 Matérn/EI adaptation の単一目的経路であり、多目的 EHVI の実装証拠にはならない。

これは単位・推薦・確認を決める Zoo 独自 protocol である。以下の有限矩形和はこの独自定義を
手計算する例であり、EHVI の最適化、posterior fitting、数値積分、原著全体の再現を行わない。

## Pareto 集合、同点と HV の定義

全て高い方がよい有限ベクトル y について、a が b を支配する条件は
全軸 a_j>=b_j かつ少なくとも一軸 a_j>b_j とする。
同じ vector の異なる候補 ID は互いを支配しない。候補としては全 ID を保存し、
確認 panel の重複 ID は拒否する。幾何計算で同一 vector を一度だけ使っても ID の来歴を失わない。
同値から single 推薦を選ぶ場合は事前候補宣言順とする。

reference r に対して HV は、各点が作る矩形/直方体 [r_1,y_1]×…×[r_d,y_d] の和集合の体積とする。
r より小さい軸を含む点は支配体積へ寄与しないと事前規定し、その ID と理由を表示する。
いずれかの軸が reference と等しい点は体積0。これは負の体積や clip した点へ変える規則ではない。
Pareto 判定自体と reference に対する HV 寄与は別 field とする。
必要全次元が有限/成立した同じ game/metric/support の点だけを幾何計算へ渡す。

2D の最大化では、非支配点を x 昇順・y 降順に置き、x_0=r_x として
HV=Σ_i (x_i−x_(i−1))*(y_i−r_y) と計算できる。
reference 条件を満たす点を対象とし、同一 x の低い y や支配点/重複を二重計上しない。
実装時には独立な矩形和 oracle と比較し、計算本体を二重に所有しない。

### 手計算の二目的 front（仮想値のみ）

攻撃強度 u は任意の固定した benefit 単位で maximize、費用 c は仮想 cost 単位で minimize。
これは実際の TPR でも CPU 秒測定でもなく、方向変換と面積だけの例である。
y=(u,4−c) とし、raw reference=(u=0,c=4) は y-reference=(0,0) になる。
全候補の支持/可否が既知という仮定を算術例だけに置く。実研究の入力権限や独立性は不明のままである。

| ID | raw (u,c) / direction | maximize y | r=(0,0) での状態・面積 |
| --- | --- | --- | --- |
| P | (2,3) / max,min | (2,1) | singleton HV=2 |
| Q | (1,1) / max,min | (1,3) | singleton HV=3 |
| D | (1,3) / max,min | (1,1) | P/Q に支配される。union へ追加面積0 |
| P-copy | (2,3) / max,min | (2,1) | P と vector 同値、ID は別。追加面積0 |
| O | (−1,0) / max,min | (−1,4) | r の外なので HV 寄与なし。全幾何点の記述は保持 |

P-copy は異なる仮想実設定が同じ観測 vector を返した例であり、同じ実行設定への別名重複を登録する例ではない。
P/Q は互いに非支配。F={P,Q} の HV は
1*3+(2−1)*1=4。P/Q/D/P-copy の和集合も4であり、個別面積2+3=5とは異なる。
O は Pareto 集合に残り得るが r の外であり、この reference での体積に寄与しない。
この表は記述的な有限点で、候補を確認した実績や risk/utility の観測ではない。

### E08 QA 訂正：整合単位換算と reference の実移動

benefit 座標に y'_j=a_j*y_j+b_j、a_j>0 を適用するなら、
reference も r'_j=a_j*r_j+b_j とする。
各矩形の辺が a_j 倍になり、同じ一対一写像で和集合も写るので
HV'(F;r')=(∏_j a_j)*HV(F;r)。全方策に同じ変換を適用した順位は不変である。
Pareto 支配・同値・reference 外という関係も維持される。

例として y'=(10*y_1+5,2*y_2−7)、r'=(5,−7) とすると積は20。
HV(P')=40、HV(Q')=60、HV(F')=80 で、Q>P は維持される。
raw cost も c'=2*c+7、cost anchor/reference 4'=15 と同時換算した場合、
第二 benefit 座標は 15−c'=2*(4−c) となる。
この場合の変換を y''=(10*u+5,15−c')、r''=(5,0) とすれば、
同じく HV(P'')=40、HV(Q'')=60、HV(F'')=80。
正規化 anchor まで整合換算するなら y=(x−L)/(U−L) 自体が不変となり、その座標での面積倍率は1である。

一方、点を元のままで reference を r=(9/10,0) へ **実際に移す**と、
HV(P)=11/10、HV(Q)=3/10、HV(F)=13/10 となり singleton の順位が P>Q に反転する。
これは同じ物理的 reference の単位換算ではない。
reference 据置や方策ごとに異なる anchor/換算を使う場合も別の不整合設定として表示する。
整合した cost 単位変更だけで順位が変わる、と結論しない。
参考点・変換を確認後に選び直した結果は、元の確認と別 batch の開発情報になる。

## single 推薦 panel と whole-front panel

開発終了時の候補集合を、panel ごとに全方策分封印する。

- single panel は事前の scalarization/辞書順/予算付き選択関数により、方策ごとに一つの ID を選ぶ。
  同じ選択関数・weight・reference のもとで比較し、単一候補の vector を報告する。
- whole-front panel は事前の支配/可否規則で得た開発推薦 ID 集合をその順序ごと封印する。
  点数、同値 ID、除外理由を保存する。確認後に都合のよい subset だけ残さない。
  設定によって集合の大きさが違う場合、情報・計算費を併記し、同費用と装わない。

確認集合の構成・個数、reference、anchor、重み、utility/risk と内側 attack を封印した後、
**全推薦集合seal→全点の確認予測/固定policy校正→全点の予測/閾値seal→全採点**を守る。
確認値から再計算した非支配集合は、開発集合と比較する評価結果として保存する。
消えた/新たに支配された ID、同値化、可否変化、unknown、ref 外点と理由を全点の元 vector と共に残す。
確認結果で推薦集合・重み・reference を変更しても、それを同じ untouched confirmation と呼ばない。
新しい評価では当該確認を開発祖先へ継承し、別の許可確認 source と新 batch/plan が必要である。

### 全点×seed block の費用票（仮想例）

whole-front panel の方策 A は {P,Q}、方策 B は {D}、single panel は各方策1点とする。
これは方策ごとの観測集合からの推薦という仮想例で、B は D だけを観測したとする。
D を全候補に対する非支配点だと主張するものではない。
seed block は s1,s2,s3 の3個、各 point×block の audit task は1単位という仮定だけを置く。

| panel | point×block の policy 別利用数 | 全評価参照と再利用 |
| --- | --- | --- |
| whole-front | A=2*3=6、B=1*3=3、合計9 | 候補/入力/source/fit/query/seed が違う限り9実計算。厳密同一 artifact だけ再利用を別欄に記録 |
| single | A=1*3=3、B=1*3=3、合計6 | whole-front とは別 estimand/panel。shared artifact を再利用しても各 panel の受領・用途・開示を残す |

「一 block」はここで **一つの登録済み反復 task**を指す。内部に複数 seed があれば、その全 seed 数と
fit/generate/predict/score/utility/inner-attack/校正の実費を別明細に展開し、積の内側へ隠さない。
実費は壁時計/CPU/GPU時間、fit/sample/row数、peak memory、探索器計算、失敗/retry、校正・utility・
内側attack選択、全候補確認を含める。予定予算、attempted/completed/failed、不開示結果を区別する。
同じ公開物を使う候補の生成費再利用と、policy へ見せる vector の情報費は別欄である。
各 policy の初期/追加開示、確認点数差、最大同時資源も保存する。実時間測定は本例で行っていない。

## front の不確実性と joint resampling

**固定 source 条件付きの生成乱数変動**では、元 dataset/source、固定した fitted generator state
（又は宣言した固定 fit regime）、query と比較 role を固定し、記録した generation seed による
release artifact/hash の変動を許す。各 generation seed と実 release hash、条件付けた fit state/regime、
attack 設定・seed block を別 field に残して、front inclusion/HV の変動を記述する。
この panel へ新たな model refit/再選択を暗黙に追加しない。fit も変える別研究は別 conditioning/spec にする。

**固定 release 条件付きの攻撃乱数変動**では、dataset/release hash、fit state、query を固定し、
attack の内部 seed block だけを動かす。生成 seed/release の変動を含む上の panel と混同しない。
どちらも seed 数・API call・探索 trial を人口数へ数えず、未見人物・施設・corpus の区間を付けない。

**母集団への推論**には、独立人物/施設/corpus等の抽出単位と frame/evidence、共有祖先、
階層、役割対応、重み、conditioning が必要である。
[group uncertainty](group_uncertainty_protocol.md) の実装済み provider と宣言した setting を再利用し、
同じ型・再抽出器・status を別実装しない。現 provider がこの vector/front の全入力/出力を
そのまま受理するとは主張せず、front adapter は E08-W02 の新 source-bound 接続で検証する。
独立性・utility task・必要 role 対応がない場合は理由と次条件を保持し、
interval=null/independence_not_established として記述的範囲だけを報告する。
証拠のない person/施設ラベル数、seed 本数、front 点数、resample B を独立 cluster 数としない。

各 replicate b は **一つの joint index/transcript**を全方策、全候補、全目的、内側 attack 評価と
対応する baseline、全 release/seed に共有する。非対応 role の frame が別の場合はその結合 law を
別 spec に固定し、対応が欠けると不能にする。arm ごと・目的ごとの別 index で joint law を壊さない。
cluster の copy path/origin、draw ID、roster/query hashes、weights、予定B/seed/RNG/版、
source/receipt hash、無効理由を記録し、同じ origin を複数回引いた copy を一意化しない。

各 replicate では、同じ draw の各 release/seed に対して元 metric を再計算し、宣言した重みと順序で
block 内反復を集約してから vector を作る。非線形 AUROC の score を先に seed 平均することと
metric を先に計算して平均することを混同しない。生成 model の再 fit/再選択をこの再抽出へ含めない。
校正 fixed_threshold / resample_and_recalibrate と role 対応は元 provider の明示契約に従う。
新たに必要な作用点を追加する場合は別 spec/setting として監査する。

封印された固定 ID 集合 S について、replicate vector y_i^(b) の関係から次を保存する。

- 支配頻度 p_ij=(1/B)Σ_b 1[y_i^(b) が y_j^(b) を支配]。逆向き、同値、非比較の頻度も別欄に残す。
- front inclusion f_i=(1/B)Σ_b 1[i が当該 replicate の非支配集合に入る]。
  同一 vector の ID は全て保持する定義で、事後に ID を削って率を変えない。
- HV_b=HV(ND({y_i^(b):i in S});固定r) と、元 vector の HV、全 replicate と joint transcript。
  点を別々に resample した値を寄せ集めて front や HV を作らない。

これは条件付き再抽出での頻度であり、真の Pareto 支配や最適候補である事後確率とは呼ばない。
独立 unit/evidence と区間設定が成立したときだけ、明示の percentile/linear 分位点から
HV 区間を作り、confidence/multiplicity/conditioning を記録する。一般の被覆保証は主張しない。
予定 B のいずれかで必要 metric/次元/支持/校正が undefined なら fail_interval として
interval=null、失敗数・全原因・元点を保存する。有効 replicate だけに分母を変えて成功区間や率を作らない。
頻度にも complete_joint_replicates=false と missing/null を返し、B 完走/全有効の出力と区別する。
元点不能、独立 unit 不明/不足、role/custody不整合、入力破損、計算失敗も理由を分ける。
独立単位が未確定なら、算術上の quantile を出せても CI と表示せず、別の descriptive range とする。

### joint index の有限算術例（独立性証拠なし）

二つの架空 label h1/h2 に対し、P の二目的 benefit は (2,1)/(4,1)、
Q は (1,3)/(1,1) とする。これは線形な仮想 unit 値であり、AUROC の score 平均ではない。
一つの index pair を全候補・両軸へ共通適用し、二 instance を等重み平均する。
固定 transcript の4列 [h1,h1]、[h1,h2]、[h2,h1]、[h2,h2] を算術的に列挙する。
一様二回復元抽出という仮の law なら各列 mass は1/4で、別に独立性や採用権限を証明しない。

| joint index | 平均 P / Q | 非支配 ID | HV、r=(0,0) |
| --- | --- | --- | --- |
| h1,h1 | (2,1) / (1,3) | P,Q | 4 |
| h1,h2 | (3,1) / (1,2) | P,Q | 4 |
| h2,h1 | (3,1) / (1,2) | P,Q | 4 |
| h2,h2 | (4,1) / (1,1) | P | 4 |

この仮の全列に対する支配頻度は P→Q=1/4、Q→P=0、front inclusion は P=1、Q=3/4。
元の等重み点も P=(3,1)、Q=(1,2)、HV=4 である。
HV の記述的範囲 [4,4] は、独立性未確定の現在、人口 HV の CI ではない。
同じ index で候補と目的を一緒に動かす定義を示す算術であり、モデル・探索や乱数抽出は実行しない。
4列の一つへ required_metric_no_support を置いた別の仮想例では、
attempted=4、invalid=1、interval=null、頻度=null、complete_joint_replicates=false とする。
残る3列だけで頻度や区間を作らず、元の点と不能理由を残す。

## 原要件・未実施事項・次条件

原仕様は E08-W01、WP-search_objectives-03 と E08 の C QA→C_resolution→L_E の訂正履歴である。
正アフィン換算の共通積倍と reference 実移動の区別を、その訂正に従って保持した。
本書の全有限入力・direction/reference/anchor/費用/期待値と二つの矩形和を
実行前の独自 spec/source hash に束縛し、私有 stdlib Fraction 検算で確認する。
数値算術は実際の探索、確認開封、utility測定、bootstrap campaign の実行ではない。

公開者 utility の task/許可 fit-evaluation/sealed vector 観測と、独立 cluster 契約は
front の実検証前の条件である。protocol 文書・手入力 oracle の作成はそれらを推測せず進める。
E08-W02 の vector evaluator、計算 body、EHVI backend、推薦 seal と front 確認は未実装・未接続。
完成後に独自 spec/原典・著者原実装 revision、全具体 setting と新 closure/lock/backend を比較し、
必要な数値・lifecycle・interface の動的 audit を完了してから新 run/新 output へ接続する。
旧単一 winner の API・値・順序・guard、凍結 source/receipt/seal は保持し、自動変換しない。

未評価候補は実際の理由と次の実行条件を catalog に残し、新しい機構の追加・研究を進める。
この一 batch の入力・仮説を固定することと、将来の catalog を固定することを区別する。
資源測定は全点費用・batching/concurrency の根拠であり、機構の研究価値の判定には使わない。
改善が見られない、front が確認で変わる、順位が反転する場合も完了結果として保存する。
