# K03 加工像・列block対応の原仕様 v1

状態は **文書仕様・有限人工例の検証**。Zoo-original の研究仮説であり、推定kernel、
method adapter、学習器、実データMIA、公開C fit を実装・実行したとの主張はない。
`correspondence.py` の追加・feature接続は K03-W02、包含gameの人口研究は K03-W03 の別workである。
数値例に member/nonmember の実truthはない。値の一致・加工一致・人物同一性・所属を区別する。

## 正本と訂正履歴

正本は `manifests/pwscup2026/zoo_work_planning_20261018/themes/K.json` の K03-W01 全要求と、
統合 `WP-new_mia-07`。backlog/scan2の同workと同一である。現current_delta七文書に当該workの
追加修正はない。原workのdepends_on/external_dependencies、統合external_conditionsは空である。
これはmethod実行許可ではない。全setting/spec・runtime helper・依存の照合と必要なbackend検証を
接続側の新しい監査で行う。

20261018の元レビューには「C由来step/offsetをselection時に固定」という曖昧な記述があった。
計画原票はこれを二契約へ明示修正している。現在の `visible_release_fit` は **selectionで
推定algorithmを固定し、各公開Cへtruthなしfit** する。Cの観測fitまで禁止する旧解釈を持ち込まない。
known/推定Tの履歴は別欄にし、公開されないdonor人物IDを要求しない。
研究catalogには数の保持上限を設けず、新方式の開始を他方式の失敗条件にしない。
ここで固定するのは開いた評価batchの入力・仮説・推定手順である。

## 入力権限と二つのT契約

攻撃側の値入力は公開release `C`、許可background `B`、visible query `q`、公開schema・単位・
列role・block宣言だけとする。C/Bは表のmultisetであり、row indexやファイル順を人物IDにしない。
query IDは出力との位置合わせだけに用い、距離・候補・T推定のfeatureにはしない。
私有fit表、hidden target、所属truth、人物/source/donorの私有crosswalk、生成器の隠れた状態を渡さない。
公開条件の正本が欠ける場合は `missing_permission_evidence` とし、名前やhashだけで権限を補完しない。

| mode | 許可された決定とfit | 固定するもの | receiptで区別するもの |
| --- | --- | --- | --- |
| known_transform | 公開生成仕様によるT。数値gridではstep、offset原点、tie、単位を公開資料から指定 | 公開specのrevision/digest、列別T、入力roleと前処理 | mode、公開spec参照、宣言T、権限資料。公開情報から既知である理由 |
| visible_release_fit | selectionで固定した手順が各公開Cだけを観測fit。Cのmembership truthは一切使わない | 推定algorithm/helper revision、候補family、支持条件、許容差、曖昧時規則、列block、scale、全feature順 | Cの正確なinput digest、推定Tと候補集合、支持数、status、T/state digest、推定器/source/spec/dependency digest |

推定時にB/qからTを調整しない本版と、別の可視入力fitを使う将来案は区別する。
Bは後段の比較分布と、selectionで宣言したB-only尺度fitにだけ使う。scale fitの母数・ゼロ尺度時規則も
別stateとして固定する。ここで新しいnoise推定器やB-fitを実装したわけではない。
selectionに許可shadowのlabelsを使う場合もfit対象と役割を明記し、確認truthはalgorithm/候補/符号/
尺度/閾値の選択に使わない。予測と校正済み閾値のsealを作った後に評価者が確認truthを開く。
本workはseal engineやactor/OS隔離・署名を提供しない。

## 丸め、単位、格子非識別

数値列jの丸めを次で定義する。

`T_j(x) = o_j + s_j * R_even((x - o_j) / s_j)`, `s_j > 0`。

`R_even` は最も近い整数、ちょうど半分なら偶数整数である。負値も同じ実数距離で扱い、
正方向へ一律に丸めない。identity controlは別kindとして明示し、未知Tをidentityへ代用しない。
カテゴリ列は本版では公開型の厳密一致で、数値丸めを暗黙適用しない。

offsetは格子原点であり、単なる `o mod s` に置換しない。
`s=2,o=0,x=1` は0、`s=2,o=2,x=1` は2となる。同じ格子集合でもtieのindex偶奇が違う。
receiptはoriginとnearest-evenのindex原点を保存する。単位変換 `x'=a*x+b` (`a>0`) では
`s'=a*s`, `o'=a*o+b` として同じ正規化座標を保つ。変換後のoriginをmodで縮約しない。
列ごとの単位・a/b・変換順序を明示する。丸め後の乗算と丸め前の単位変換は同じ処理と推定しない。

有限手例は厳密有理数である。binary64 backendには割算/積の表現誤差や境界のULPがあり、
このFraction検証をNumPy roundingの全境界実装の動的認証にしない。接続時に元単位、負値、
半端tieとその近傍、signed-zero表現、前処理順を実backendで照合する。値上のゼロとbyte表現は別である。

visible fit の文書版finite referenceは、selection固定の有限candidate familyについて
`T(c_j)=c_j` を全観測cellで満たす候補を列別に集める（許容差0、正確な有理数fixture）。
空Cは `insufficient_release`、候補なし又は複数は `unresolved_transform`。
一つなら `resolved_in_declared_family` とし、真の生成器Tを世界全体で同定したとは言わない。
family中の候補を比較することは、将来のmethod catalogに保持数制限を設けることではない。

例：C={0,2,4}はstep1とstep2（両方origin0）に適合し、格子像だけから真のstepを区別できない。
候補{2,3}だけなら2が残るが、候補外step1を排除する根拠にはならない。
定数列・カテゴリ離散化・表示precision・量子化・noiseによる格子破壊も競合説明として残す。
公開されないnoise law/donor来歴は `unverified_noise`/`unverified_origin` と記録する。
単に支持最大や最小stepを選んで非識別を隠したり、別algorithmへfallbackしたりしない。

## block候補と同一release rowの整合性

schemaのvisible列を順序つきの、互いに重ならない非空blockへ宣言する。全対象列を一度ずつ分類し、
許可のないID/teacher/hidden targetをblockへ入れない。初版の厳密一致はnumericも同じ値で比較する。
別のradius profileでは列単位をそろえたL-infinity距離とepsilonを明記する。暗黙の尺度変更はしない。

`U(X)` は **公開full tuple** の一意集合。型付き値のcanonical順を用い、row順/私有IDに依存しない。
数値と文字列を型tagで区別する。binary64の有限性やゼロcanonical化の実装は後続契約で明示する。
表示用のdigestを人物IDや衝突がない値同一性の代わりに用いない。

block bについて `S_b(q;C) = { r in U(C) : d_b(T(q),r) <= epsilon_b }`。
**full tuple r の集合**なので、共同候補は `W_C(q)=intersection_b S_b(q;C)` と定義できる。
各blockに候補がいても、同じrが全blockを説明しなければjoint witnessは空である。
同じC行を説明するのは可視値の対応であり、その行がqと同じ人物から生じたという証明ではない。
同点は候補を全て保持し、canonical full tuple順を表示・receiptにだけ使う。
最初のrow indexや任意の一候補だけを選んで整合性を作らない。

B側は同じTを適用した `T(B)` を比較対象とし、`W_B(r)` はCのtuple rと全blockで合う
`U(T(B))` の可視tuple集合である。これはbackgroundによる説明可能性であって、生成器の真donorではない。
別々のB行が各blockを説明すること、同一B full tupleが全blockを説明すること、
同一C full tupleがT(q)の全blockを説明することを別channelにする。
未公開のdonor人物IDへのアクセスや、同じ値の人は一人という仮定は置かない。

## local mass、copy、一意tuple、未対応mass

同じpredicateの分母を混ぜない。以下は各qのfeature候補であり、所属確率や校正済みscoreではない。

| channel | 定義と分母 | 解釈上の注意 |
| --- | --- | --- |
| block empirical mass | `m_C,b = sum_{r in C} 1[r in S_b] / len(C)`、baselineは `T(B)` の行数分母 | C/Bへの行複製は重みと分母を変える |
| block unique mass | `u_C,b = len(S_b) / len(U(C))`、baselineは `U(T(B))` | 同一full tupleのコピー追加では不変。人物数ではない |
| joint copy count | `n_C(q)=sum_{r in C}1[r in W_C]` | コピーされた行を含む公開行数 |
| joint unique evidence | `v_C(q)=len(W_C)`、および `v_C/len(U(C))` | distinct可視tupleの支持。人物donorの数ではない |
| mass contrast | 各block/measureで `mass_C - mass_T(B)` を別出力 | 正がmemberを意味するとはまだ規定しない。raw featureのみ |
| background unmatched mass | `len(C)^(-1) * sum_{r in C}1[W_B(r) is empty]` | Bが非空でも対応なしなら1となり得る。隠れたorigin判明とは異なる |
| unique unmatched mass | 同じpredicateを `U(C)` 上で平均 | copy channelと混用しない |

queryに条件付けた未対応massを加えるなら、numeratorに `r in W_C(q)` も要求し、分母はlen(C)
又はlen(U(C))として別名にする。候補だけの条件付き分母へ無断変更しない。
C/Bが空なら対応した `insufficient_release`/`insufficient_background` とし、分母0を数値0にしない。
T未解決・単位不足・未知列roleはtyped statusでfeatureを未計算にする。
有効Tのもとでjoint witnessが空のときのcount=0は有効な対応featureであり、unresolvedとは異なる。
いずれも自動的なmembership score 0へ変換しない。`membership_score=null`, `connection=not_connected`。

## 残差の符号・共分散

量子化残差 `T(q)-q` と、候補rのrelease残差 `r-T(q)` を別欄にする。
後者を「noise」と断定しない。真のnoise law・donorは非公開なら未確認のままである。
複数の共同候補についてはunique full tupleごとの等重みを本版finite profileに用い、
残差平均とpopulation covariance（ddof=0）を定義する。copy重み版は別channel・別parameterである。
B尺度で標準化する版ではscaleのfit role/state/ゼロ尺度規則を固定し、原単位残差と混ぜない。
候補なしは `no_correspondence` で平均/共分散null。支持1の共分散0は代数的値でありnoise推定精度の証拠ではない。
全行の一方向shiftや単位ずれでも同じ符号が出る。符号・共分散の発見だけで所属を主張しない。

## 有限人工例と反証可能な解釈

この節の値は手計算の期待値であり、実人口や実公開releaseから得た値ではない。
文書・全例・checker sourceを固定した後、stdlib Fractionとmetadata照合だけで検証する。
method/NumPy/scipy/Cup import、実公開Cへの観測fit、GP/学習/score性能測定は行わない。

1. nearest-even、s=2,o=0：x=(-5,-3,-1,1,3,5) はT=(-4,-4,0,0,4,4)。負値のtieも偶数indexへ移る。
2. 原点：s=2,x=1に対しo=0は0、o=2は2。同じ格子集合を同じTとみなさない。
3. 単位：x=3,s=2,o=0,a=10,b=7ではT(x)=4、x'=37,s'=20,o'=7のT'(x')=47。
4. 原点縮約の反例：x=1/2,s=1,o=1,a=10,b=7。T(x)=1、x'=12,s'=10,o'=17でT'=17。
   o'を7へ縮約するとT'=7となり、同じ格子集合でも可換性を壊す。
5. 非識別：C=(0,2,4)、候補step=(1,2,3),o=0では候補1,2が残る。候補(2,3)なら2だけだがfamily内の識別に限る。
   C=(0,1)を候補(2,3)へ当てると残らずunresolved。C=(2,2)を候補(1,2)へ当てても双方が残る。
6. same-grid correspondence control：既知s=2,o=0、block=(x),(y)、q=(0,0)。
   C_good=((0,0),(2,2))とC_broken=((0,2),(2,0))は各列multiset、行数、格子が同じ。
   各block massはどちらも1/2。一方joint countはgoodが1、brokenが0。加工検出の同一性と対応の違いを分離できる。
   この差にも人物truthはなく、MIA成功率を計算しない。
7. C_goodへ(0,0)を一つ複製するとjoint copy countは1→2、copy massは1/2→2/3。
   unique witness数1とunique mass1/2は不変。row数3とunique tuple数2と人数は区別する。
8. B=((0,2),(2,0))とするとC_goodのfull-row background unmatched massは1、C_brokenは0。
   q=(0,0)条件付きunmatched massはgoodで1/2、brokenで0。
   C_broken=T(B)なら全てのblock mass contrastは0だが格子は保存される。加工認識を所属の証拠と取り違えない。
9. 同点の残差例は明示identity T、q=(1,1)、C_good、epsilon=1（L-infinity）。両full tupleを保持し、
   unique等重みで残差平均(0,0)、ddof0共分散((1,1),(1,1))。row順を交換しても同じである。
10. 明示identity T、q=(0,0)、C_shift=((1,1),(3,3)),epsilon=1では候補(1,1)の残差平均(1,1)、共分散0。
    元表への共通shiftだけで符号が生じ、人物包含は示されない。
11. identity T、q=(0,0)、C=((2,2)),epsilon=0は共同候補なし。`no_correspondence`、残差平均/共分散nullであり、所属score 0にはしない。

## 既存first-party実装との比較

一次資料は計画原仕様と保存したfirst-party実sourceである。無関係なrow-MIA論文を起源にしない。
原票current_evidenceのtabular/panel/traces hashと現bytesを照合し、追加helperも別に固定する。
具体的なfile/AST/hash一覧と全setting bindingは付属source-bound票に保存する。

| source/symbol | 現在の計算・入力・尺度・tie | 本仕様との関係と差 |
| --- | --- | --- |
| tabular.generate_bank | 丸めは `np.round(x/step)*step` 後に列multiplier。categorical permutation、independent marginals、row bootstrap、background nullを別familyで生成。公開schema/入力contractを検査し共有bank RNG順を使う | implicit origin0、NumPy tie/precision。任意originの推定、same-C-row候補集合、unique/copy/unmatched featureはない。生成処理の再命名を新MIAとしない |
| processing_residual.panel._nearest / predict_panel | clinical固定列、B尺度distance、公開row hashによるdistance tie。fpg/clinical/riskの条件付き残差比、single-nearest full distance ratio。donor_adjustedはCからBへの最短距離/0.5をclipした重み。query panel内average rank/nが出力 | B近接重みは真donor識別でもblock集合交差でもない。rank値を所属確率にしない。本仕様は列blockを明示してC full tuple交差と複数B説明を別に定義 |
| processing_residual.traces._nearest / predict_panel | stable argsort、QI gap/rank jump、clinical 1st/10th距離のshell log ratio/widthとreverse、query内rank/n | shellは距離半径差で、同一C tupleによる全block対応を検査しない。row tie規則も新canonical候補集合とは別で、旧APIを変更しない |

追加の比較では次の差も保存する。

- `distance_matching.panel._distances` はBのpopulation SD（ddof0、非正scaleは1）で数値を割り、
  squared Euclideanへ列別categorical mismatch重みを加えて平方根を取る。任意blockの型付き厳密一致ではない。
- donor_adjustedの式は、最近接C行c*について
  `log((min_B D(q,b)+0.01)/(D(q,c*)+0.01))*clip(min_B D(c*,b)/0.5,0,1)`。
  shell ratioは `log((rC10+0.01)/(rC1+0.01))-log((rB10+0.01)/(rB1+0.01))`、
  shell widthは `(rC10-rC1)-(rB10-rB1)`。既存residual helperは絶対値又はRMSで符号を落とす。
- `noise_rounding.processing.generate` のquantization幅は `recipe.width*SD_B`。量子化後にschema rangeのclipとageの再丸めがある。
  単一のgrid Tだけで最終出力全体を説明しない。clinical独立周辺は列permutationでoutcome blockは一緒に保持し、
  generic bankの列ごとの復元抽出とは違う。noise処理のscaleやscope、donor乱数は隠れた生成来歴であり、攻撃へ自動開示しない。
- 同 `fingerprint` のdecimal_gridはdigits=0,1,2,3に対して
  `isclose(x,round(x,digits),rtol=0,atol=1e-10)` の比率。任意step/offsetの同定器ではない。
- `observations.canonical_rows` と `exact_background_matches` は公開tupleの並び・一致を扱う。
  値一致は人物対応を認証しない。元Cupから移したbodyの同一性と、新K03仕様の未実装は別の事実である。

clinicalの固定列、record_id照合、平均/scale fallback、epsilon安定化、query内rankはその既存設定の
明示事項である。これをschema-general kernelへ暗黙流用しない。既存の検証されていない性能まで
本仕様の手計算成功で承認しない。helper/原実装との詳細差は添付source comparisonへ固定する。

## receipt、未確認事項、互換性

将来の予測receiptには、contract/schema version、mode、入力C/B/queryの各digestとrole、
公開許可根拠、列/単位/block、T/spec/state/helper/dependency hash、known公開revision又は
visible-fit algorithm revision/candidate集合/支持/status、tolerance/tie/origin、reference measure、
feature順とdirection、scale fit role/state、output statusを分けて記録する。
公開receiptへ私有person/donor/source IDや実値を自動転記しない。hashはbyte bindingであり、署名・
人物同一性・独立人口・真の生成器・所有者権限の証明ではない。unsigned receiptを暗号署名と呼ばない。

| 未確認・未対応 | 実際の理由 | 次の確認条件 |
| --- | --- | --- |
| 実生成T/step/noise/originの同定 | Cの格子像だけでは複数の生成過程が同じ。文書例は有限候補内の性質 | 公開生成spec・許可入力、又は識別の仮定を明示した別estimator/state監査 |
| 真donor人物・個人所属 | 可視tupleは人を一意に識別しない。crosswalk権限を攻撃へ与えない | 許可された評価者側game/truthと独立人口設計。攻撃featureへ私有IDを戻さない |
| binary64/backend/lifecycle | Fraction例と静的比較のみ。新kernel/adapterは未接続 | K03-W02の全setting/helper/dependencyレビュー、tie/precision/roworder/duplicate/no-donor oracle |
| 所属性能・加工と所属の分離の実証 | 実人口・実data・確認batchを実行していない | K03-W03でsame-size game、同処理null、block置換/shift対照、人口/source分離、固定閾値/全予測seal |
| 校正・DP・公式得点 | raw対応featureには校正もprivacy theoremもない | 別score/threshold契約と許可された独立評価。DPは別の仮定・証明が必要 |

旧v1入口・score列・閾値規則とclinical panelを変更しない。新version/adapterは明示opt-inで別outputへ。
既存config/model/receipt/run/source/lockは書き換えず、旧runは保存済source又は旧wheelを使う。
新spec/hashを旧runの承認へ付け替えない。明示変換は元artifact digestと新schema/source監査を別artifactに記録する。
このworkの受入は全原要求の文書化・一次資料項目比較・有限例の代数整合であり、method接続や性能向上、
DP、実人口保護、実dataownerの公開承認を意味しない。

## 一次資料のbyte binding

以下を読取専用で取得・保存する。行番号は説明用であり、file hashとAST symbolを照合の正本にする。
現Zooのtabular/panel/tracesは原票current_evidence hashと一致する。
元Cup snapshotは `.local/pwscup2026/artifacts/aia-information-public-20261015-r1/source_snapshot/pwscup/cup2026/`。
元panelの4関数とtracesの2関数ASTは現Zooと同一。noise_roundingはfingerprint/donor等が同一だが
backend import等の移設差分があり、generate/validator全体の一致とはしない。

| primary path | SHA256 |
| --- | --- |
| `manifests/pwscup2026/zoo_work_planning_20261018/themes/K.json` | `88952779c168cefae0ec1760c3ba3e338d29c2036fce1df7ac602a3937893dde` |
| `src/shadow_zoo/tabular.py` | `6e3afcb2caca867d6efa90a979d426d031b5785b3e22b06b555b96283beab33a` |
| `src/shadow_zoo/methods/mia/processing_residual/panel.py` | `f7e2fb8f989e757848a513f68042ef3e6e0a42914847f0f16855714c0548b43f` |
| `src/shadow_zoo/methods/mia/processing_residual/traces.py` | `4c22ceff856a6b41b546bb31110a966ef44bbf0c39f182ea594b22b36e406b96` |
| `src/shadow_zoo/methods/mia/distance_matching/panel.py` | `ca3162e15e985548c590c359f79a6af78cbc73a9bbfe96956249e00d0f929c5f` |
| `src/shadow_zoo/methods/generators/noise_rounding/processing.py` | `c7adb87a3ba330491814972e8840073a6d90346aaac4563915cd7b7f79ac8cdc` |
| `src/shadow_zoo/methods/common/observations.py` | `0c66f50f7de46be20903520bbc6eeeacbd5cea170031fa7cd844da27ff2ac42d` |
| `src/shadow_zoo/methods/common/tabular.py` | `8ca0fdf023b40ee093b6d3a152fda4afbc9c49added6f2ecb05d9167f7b3e66a` |
| 元Cup `methods/mia/processing_residual/panel.py` | `a6ee5d664cca9b4870348c138cc052a98767e4cc7780f66f1dc5c5f9367275d1` |
| 元Cup `methods/mia/processing_residual/traces.py` | `3461500e72ffc24b00b130bf4e48ea6b7b5f4360181a6b4206997c7149747d34` |
| 元Cup `methods/generators/noise_rounding/processing.py` | `aa20fb7122f7cbebe5fe092542e387e63666ecfba022efe41db545286590f5e8` |
| `manifests/pwscup2026/issue27_mia_mechanism_bank_prediction_protocol_20260929.json` | `4a874a9832c8ea745ffd0bd731a46e8345eac1a246e9059b53796ac30aaa6bcf` |
| `docs/pwscup2026/operations/issue27_mia_m1_acceptance_20260929.md` | `09d5c9a2ba54334475ecbd209324a710f373753d073cac40dd3f8bdde4c9f19b` |

`src/`表記は独立Zoo project内相対pathである。原clinical契約は13公開列、許可B、MIA query、truthなし、
B population SD、公開内容tie、rank/Nを定めている。K03はそれらの権限を拡張せず、新block/transformの
明示仕様と既存式との差を保存する。原実装の静的AST一致は実backend・性能の認証ではない。
