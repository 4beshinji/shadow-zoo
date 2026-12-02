# AIA probability contract v2: class 集合・zero support の決定

Z04-W01 の decision record。契約識別子は `shadow-zoo-aia-probability-contract-v2`。
文書を確定する作業であり、v2 validator、確率を出す推定器、runner 接続は未実装。
Z04-W02 がこの決定を別 source-bound review と新 run へ実装する。Z03-W01 の既存
point metric ID/数値、旧 point-only `(n,)` 出力、通常 config と artifact は変えない。

## 1. 決定の由来と一次資料

原仕様は `manifests/pwscup2026/zoo_work_planning_20261018/themes/Z.json` の Z04-W01。
2026-10-18 の Z04 調査と Q_Z QA は、現行が point-only で class enum を持たないこと、
99:1 の micro と balanced の差、確認 truth に依存しない registry、zero support と clip
の明示を要求した。当時読んだ公式 docs は 1.9.1、依存 pin は 1.9.0 であり、当時は
数値互換を確認していない。その過去の状態を遡って変更しない。

2026-10-19 に公開 tag を commit へ解決し、以下の一次資料を新たに取得した。
取得 bytes/hash/時刻/HTTP locator は private evidence の `primary/receipts.json`、
対応 symbol/line/AST hash は `primary-source-comparison-v3.json` へ保存する。原典の全文は
再配布せず、公開物には locator/hash と比較結果を残す。

| 資料 | 固定 revision と確認した範囲 |
|---|---|
| [scikit-learn 1.9.0 source](https://github.com/scikit-learn/scikit-learn/tree/77def0ed6e3beab57244885d2a584470e96c103d) | `_classification.py`: `_one_hot_encoding_multiclass_target`, `_validate_multiclass_probabilistic_prediction`, `_prf_divide`, `precision_recall_fscore_support`, `balanced_accuracy_score`, `log_loss`, `_log_loss`。`_label.py`: LabelBinarizer の class 順 |
| [scikit-learn 1.9.1 source](https://github.com/scikit-learn/scikit-learn/tree/866c0f51e7560ef0303cbcc5f159df5382ea9e3f) | 同 symbol と user-guide source を比較。選択した計算 symbol の AST は一致。全 package の同一性や全 backend の互換は主張しない |
| [log_loss official docs](https://scikit-learn.org/1.9/modules/generated/sklearn.metrics.log_loss.html) | 2026-10-19 取得の 1.9.1 文書。自然対数・dtype epsilon・label 順の説明 |
| [PR/F1 official docs](https://scikit-learn.org/1.9/modules/generated/sklearn.metrics.precision_recall_fscore_support.html) | class ごとの量、平均対象、zero_division の説明 |
| [balanced accuracy official docs](https://scikit-learn.org/1.9/modules/generated/sklearn.metrics.balanced_accuracy_score.html) | class recall の平均。ここでは adjusted=False のみ参照 |

| 項目 | pinned 1.9.0 / 閲覧 1.9.1 の対応 | この v2 契約の選択 |
|---|---|---|
| class 順 | 両版とも LabelBinarizer の辞書順を使用。`labels` が別順でも順を尊重せず警告する | 明示 payload class 順から registry ID へ bijection を検査し、必要なら scorer adapter で事前に並べ替える。truth から推定しない |
| zero_division | 両版の対象 PR/F1 計算は同一。既定 warn は0へ置換、明示 np.nan では平均から未定義を除く | 未定義は JSON null + 理由。対象集合と coverage を残す。自動的な0置換をしない |
| balanced accuracy | 両版とも true-support が0の recall を平均から除く | supported-class recall 平均を別 ID で表し、実際の対象 class ID を保存する |
| log loss | 両版の対象計算は同一。自然 log、dtype epsilon で両端 clip、clip 後の再正規化なし | 同じ clip 式を明示採用する。raw p=0 と clip の適用を別記する |
| 行和 | 両版は dtype の sqrt(eps) 等による近似一致を確認し、不一致を警告する | 下記固定 absolute tolerance を超えた payload を seal 前に拒否する。警告だけで通さない |
| 算術 dtype | pinned helper は input dtype/namespace で log 等を計算する | この v2 は float32 入力でも log/集計を float64 にする adaptation。float32 の参照照合は有限誤差内であり bit 同一性を主張しない |
| label 数・未知 truth | 両版の log_loss は2 class 以上が必要。明示 labels 外の truth は例外 | registry K<2 又は未知 truth は評価状態として非値報告し、worker の予測を別方式へ変更しない |

取得した公式 HTML の表示版は 1.9.1 だが、実際の source link は tag とは別の
[docs build commit afe5bcd80ce17fd8ca88c33beb17534bd36423bc](https://github.com/scikit-learn/scikit-learn/tree/afe5bcd80ce17fd8ca88c33beb17534bd36423bc)
を指す。この commit も別途取得・hash 固定した。同じ7 symbol の AST は pinned 1.9.0
と一致する。HTML の版名だけから tag source と bytes が同一とは仮定しない。
追加取得は `primary/docs-build-receipts.json` に記録する。

`_classification.py` 全体の 1.9.0/1.9.1 bytes は異なる。確認した差は別関数
`jaccard_score` の zero_division docstring の訂正で、上記 symbol の計算変更では
ない。`_label.py` と `model_evaluation.rst` の取得 bytes は両版で一致する。ローカル pinned
1.9.0 の `_classification.py` は取得した 1.9.0 source bytes と一致する。有限 fixture の
照合範囲だけを evidence とし、過去の未確認や全 version 互換へ拡張しない。

## 2. Class registry の権威と封印時点

registry は公的 domain 辞書又は当該 game で許可された fit 情報から作る。各 registry に
以下を保存し、prediction 前に入力/source/config/権限とともに固定する。

- `registry_id`, version、target、game/role、canonical `class_order` と `K`。
- origin=`public_domain` 又は `permitted_fit`。公開辞書の authority/URL/revision/取得 bytes
  hash/利用条件、又は許可 fit partition ID/actual input hash/可視入力契約 hash。
- class 抽出 symbol と source hash、抽出設定、label codec、並び順の生成規則、registry
  内容の canonical hash。許可の主体・範囲と、不足事項があれば理由/次条件。
- fit/selection/calibration/confirmation の role。ここで class を新たに抽出できるのは
  許可を明記した公開 domain 又は fit role。selection/校正/確認 truth から追加しない。

この記録は許可範囲の宣言と bytes の同一性を保つ。hash が資料の真正性、実世界 domain
の網羅性、独立性を認証するわけではない。class 辞書が存在しない dataset に完全な
closed-world ontology を仮定しない。fit で観測した集合も、将来 target の全 class とは
主張しない。欠落資料は `registry_unavailable` と理由/次条件を残す。

class の型と値の対応を registry に明示する。文字列と数値を同じ class にしない。
新 v2 の既定 label codec は type-tagged scalar (`string`, `integer`, `float64`) であり、
型を跨ぐ暗黙変換や文字列の Unicode/大文字小文字正規化はしない。有限値のみを使い、
bool/NaN/Infinity/null は class 値にしない。整数を浮動小数点へ一括変換して class を
潰さない。異なる loader/model 表現からの明示変換が必要なら、その mapping/source/
権限を別 adapter setting として prediction 前に監査する。旧 v1 の等値比較は変更しない。

class ごとに一意の `class_id` を与え、型・値との対応を固定する。重複 ID/重複 typed 値は
拒否する。registry hash 用の canonical JSON は UTF-8、sort_keys、compact separators、
ensure_ascii=False、改行なしとし、型別値は次の token へ固定する。integer は任意精度の
canonical base10 文字列（先頭+と不要な0なし、0は "0"）で保存する。float64 は有限な
IEEE754 binary64 の big-endian bits を16桁 lowercase hex にし、-0.0/+0.0 だけは同一
float64 class として +0.0 の bits に明示正規化する。integer 0 と float64 0.0 は別 tag の
ままにする。string は元 Unicode 値を保つ。この同じ codec を seal 後の truth lookup にも
使うが、語彙は追加しない。canonical class_order はこの ID の順序であり、alphabetical
order を推測しない。
K に人工 class を加えない。K=0 なら registry_unavailable、K=1 の point 指標は定義できるが
この契約の確率 log loss は `undefined_statistic/insufficient_classes`。2列を作るための架空
class や implicit unknown probability column は追加しない。

## 3. Closed-set 予測と open-set 観測を分ける

v2 は categorical target の明示 opt-in。point_predictions[n] と、任意の
probabilities[n,K]、payload `class_order`、query_ids、probability_source、fit provenance を
別々に持つ。payload class_order は registry の全 class ID との bijection を要求する。
列 permutation は明示 ID mapping を介して canonical order へ対応させる。ID が欠ける、
重複する、K が合わない、column-ID sidecar と矛盾する場合は seal 前停止。

point は registry に対応する class 値だけを出す。確率がない方式の point から one-hot、
softmax、疑似確率を自動生成しない。確率と point の argmax 一致も既定では要求しない。
必要な追加 setting は tie/例外/argmax 規則を独立に宣言・監査する。native score、rank、
距離を確率と自動宣言しない。numeric target への class 指標・log loss は not_applicable。

同じ shape・有限・非負・行和1でも、数値列だけを交換した matrix の意味的誤りを一般
validator は検出できない。P と class_order の同時 permutation は同じ確率割当になり得る。
明示 mapping の形式不整合と、宣言した確率の科学的正しさを区別する。

確認 truth は全 arm の prediction seal 後に trusted evaluator が開く。その時初めて registry
外の typed target を観測したら、registry・K・class_order・clip・校正を変更しない。
`unknown_target_records`、weight、group 数、known/unknown support を保存する。
未知 truth を新 class として密かに追加したり、既知 class へ map したり、drop しない。

log loss は cohort に1件でも unknown truth があれば全 cohort について
`value:null, computation_status:undefined_statistic, reason:unknown_truth_class` とする。
未知件数0と正の既知 support が必要である。known-only loss を後から主指標へ置換しない。
別途 conditional diagnostic を作る場合は別 ID/対象集合/支持と事前設定が必要である。

closed-set point の micro accuracy は全評価行での typed 完全一致とし、unknown truth は
不一致として分母に残す。以下の U は未知という観測状態の集計であり、新 class ではない。
unknown の重みと coverage は比較時にも報告する。包含効果や open-set 検出性能の証明には
読み替えない。

## 4. Point 指標、重み、zero support

role/mask ごとに n 行、G 非空群を扱う。row 指標は w_i=1。
group 指標はその role/mask 内に残った群の行数 n_g で w_i=1/n_g とする。群が1票となり、
W=sum(w)=G。role/mask、rare 集約規則、raw record support、group support、weighted support
を明示する。row と group を同じ metric ID/分母として比較しない。

registry class a,b について C_ab=sum_i w_i 1[y_i=a,point_i=b]。
unknown truth の予測先について U_b=sum_i w_i 1[y_iがregistry外,point_i=b] を別保存する。
既知 truth の S_c=sum_b C_cb、予測支持 Q_c=sum_a C_ac+U_c、TP_c=C_cc。
FP_c=Q_c-TP_c、FN_c=S_c-TP_c。未知 class の名前や非公開 raw target を公開する必要はない。

| 指標 | 定義と未定義条件 |
|---|---|
| micro exact accuracy | sum_c TP_c / W。W=sum(C)+sum(U)。W=0 は null/support_zero |
| class precision P_c | TP_c/Q_c。Q_c=0 は null/no_predicted_support |
| class recall R_c | TP_c/S_c。S_c=0 は null/no_true_support |
| class F1_c | 2TP_c/(2TP_c+FP_c+FN_c)。分母0 は null/no_true_or_predicted_support |
| supported-class balanced accuracy | S_c>0 の class c に対する R_c の等重み平均。対象集合が空なら null/support_zero |

S=0 の recall を0へ置換しない。S=Q=0 の P/R/F1 はすべて未定義。S=0,Q>0 の precision
と F1 が式から0になる場合は、偽陽性を観測した computed zero であり、未観測値の0補完
とは異なる。true-support-zero フラグと式の分母も残す。zero_division="warn" の既定動作を
そのままこの契約の値へ採用しない。JSON に NaN/Infinity を書かない。

macro は1種類にまとめない。prediction 前に対象候補集合 A を registry class ID から
指定する。macro を要求する設定では A が非空であることを prediction 前に検査する。
K=0 の registry_unavailable では macro は not_run とし、空 A の coverage を計算しない。
既定 A は利用可能な registry 全体で、confirmation truth で A を書換えない。
各 metric m=P/R/F1 について E_m={c in A: m_cが定義される}、M_m=A-E_m を保存する。

- `macro_full_m`: M_m が空かつ A 非空の時だけ sum_A(m_c)/|A|。それ以外は
  undefined_statistic と missing class ID/理由を残す。
- `macro_defined_m`: E_m 非空なら sum_E_m(m_c)/|E_m|。E_m が空なら support_zero。
  A、E_m、M_m、coverage=|E_m|/|A| を必須とし、full macro と別 ID にする。

macro_F1 は class F1 の平均である。macro_P と macro_R の調和平均から再計算しない。
balanced は supported recall の ID であり、macro_full/defined recall と名前だけで同一に
しない。比較には registry hash/codec、A、実際の E_m、task/role/target、row/group 重み、
unknown 方針、metric formula/revision が同一であることが必要。class 集合が不一致なら
`incomparable_class_set`。欠測 class を0埋めして差や優越順位を作らない。

## 5. 確率 dtype、row sum、clip と log loss

以下を default v2 の固定 setting とする。変更は別 setting/source review/new run。

| probability dtype | epsilon | 行和の absolute tolerance (rtol=0) |
|---|---:|---:|
| IEEE float32 | 2^-23 = 1.1920928955078125e-7 | 1e-6 |
| IEEE float64 | 2^-52 = 2.220446049250313e-16 | 1e-12 |

payload dtype を宣言し実 bytes の dtype と一致させる。計算集計は float64。
shape [n,K]、query IDs の同一順序、確率が finite かつ 0<=p<=1、行和の deviation を
clip 前に検査する。全要素のうち負値、p>1、非有限値、query/K/ID 不整合、許容誤差超過は
seal 前に拒否する。許容内でも rows を無記録に再正規化しない。

raw P を保持し、metric 計算用 q_ik=min(1-epsilon,max(epsilon,p_ik)) を別に計算する。
clip 後も再正規化しない。明示 `clip_policy=two_sided_dtype_epsilon_no_renormalization`、
epsilon、input/computation dtype、raw/clip 後最大行和偏差、clip 件数・方向・重み、raw zero
件数・true-class raw-zero 件数を保存する。数値安定化の操作を確率校正の成功とは呼ばない。

全 truth が既知、W>0、K>=2、確率が実際に出力された categorical setting でのみ
L=-sum_i w_i ln(q_i,class(y_i))/W を計算する。単位 nat、lower is better。
対応点予測だけの旧方式は not_applicable/probability_not_emitted。empty rare/mask は
undefined_statistic/support_zero。元 p_true=0 は unclipped loss が無限大となる事実として
`unclipped_true_zero_count>0` と保持し、clipped finite 値と区別する。非有限値を JSON に
流さず、unclipped finite value は null と reason=infinite_from_raw_zero を報告できる。

true-class clip だけでなく全 matrix の変化を記録する。probability の model/source/fit
権限が未監査なら未接続とし、別 algorithm の出力や one-hot で補完しない。

## 6. 有限 hand oracle と照合範囲

fixture は人工 class ID 0/1/2 を使う計算例で、実 dataset の class 集合ではない。
`finite-oracles.json` は fixture/source/driver/lock hash と pinned 1.9.0 参照値を記録する。
取得した 1.9.1 source は実行せず、選択 symbol の静的比較に留める。

| fixture | 手計算と判定 |
|---|---|
| truth 99:1、全て多数派へ point | micro=.99、balanced=.5。P=[.99,null]、R=[1,0]、F1=[198/199,0]。macro_defined_F1=99/199。precision の full macro は未定義 |
| truth=[0,0], point=[0,2], registry=[0,1,2] | P=[1,null,0]、R=[.5,null,null]、F1=[2/3,null,0]。欠測 class 1 と class 2 の false positive を区別 |
| confusion [[1,1],[0,1]] | macro_P=macro_R=.75、macro_F1=2/3。macro_P/R の調和平均 .75 は macro_F1 ではない |
| 1行正答群と9行誤答群 | row micro=.1、equal-group micro=.5。group support=2、raw record support=10。correct_records/group_support で復元しない |
| P=[[.8,.2],[.2,.8]], truth=[0,1] | loss=-ln(.8)。数値列だけ交換なら valid matrix のまま loss=-ln(.2)。class_order と同時交換し ID を明示対応すれば loss 不変 |
| true-class p=0 | raw zero の事実を保持。clipped loss は float32=23ln2、float64=52ln2。point からこの確率を作らない |
| unknown truth 1件 | registry/K/hash は不変。log loss=null/unknown_truth_class、unknown count/weight を保持し行を除外しない |
| empty rare・numeric target・K=1 | それぞれ support_zero / not_applicable / insufficient_classes。値0へ置換しない |

row と group の確率 loss の違いも手計算する。上記1対9群で正答群の真値確率 .8、
誤答群の真値確率 .2 なら row L=(-ln(.8)-9ln(.2))/10、group L=(-ln(.8)-ln(.2))/2。
確認 truth を使うのはこの封印後の採点だけで、class 語彙や clip の選択に使わない。

これらは式と有限数値の照合であり、実方式の性能、calibration、独立 population、包含効果、
原著全 pipeline の忠実性、DP 保証の証拠ではない。Z03 既存 definition を書換えず、将来
v2 metric は full context/class集合/clip を含む新 ID/revision へ束縛する。新 source を旧 lock
へ適用せず、凍結 run は元 snapshot/環境から再開する。旧 receipt/point 配列の再署名・
再採点・確率への推測移行を行わない。
