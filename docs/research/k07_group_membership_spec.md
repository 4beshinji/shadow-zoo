# 集合所属 game と score の原仕様

`group-set-score-spec-v1`、revision `k07-w01-20261019-v1`。
K07-W01 の Zoo-original 決定仕様である。原票は workspace の
`manifests/pwscup2026/zoo_work_planning_20261018/themes/K.json`、統合正本は
`WP-group_protocol-06`。無関係な row MIA 論文をこの機構の原著にしない。
本書は既存 mean/max と混合 truth 拒否を保持し、新しい集合 score の式・権限・
校正 identity を後続へ渡す。新 method、runtime schema、公開対応 adapter、学習器は実装しない。
以下の分数は有限の人工入力の期待値であり、実データ性能や形式 privacy の証拠ではない。

## 既存の正本と接続状態

|対象|再利用する正本と現在の意味|K07 で追加する意味・未実装部分|
|---|---|---|
|game の意味型|`study_contract.GameSignature`、`zoo-game-signature-v2`。単位・介入・可視性・重み・FPR を明示する|別の GameSignature/controller を作らず、K07 の明示 game をこの型へ対応付ける。型の受理だけで backend 対応とはしない|
|表・階層|`TableSchema`、`DatasetBundle`、明示 v2 の `HierarchicalDatasetBundle` / `GroupProtocolV2`|source/私有 ID と可視 table を分離。未対応の関係や新しい replace-one 接続を既存入口へ押し込まない|
|既存 group 評価|`groups.validate_groups`、`positions`、`membership_inputs`|現在は私有 query_groups から mean/max を評価者が集約する。新 Q/H/J/block score や公開 query mapping の実装と取り違えない|
|query/release の情報予算|[group_visibility_games](../group_visibility_games.md)|公開 query mapping を使う K07 は Q 可視の別 game。release mapping は不要で、私有 cross-table edge は与えない。M07 の未接続 adapter を実装済みとしない|
|校正|[calibration_protocol_v2](../calibration_protocol_v2.md)、[経験校正契約](../calibration_contract.md)|entity score unit と可視 stratum を区別し、K07 の kind/channel/bin ごとに新しい集約 spec を参照する。既存 mean/max 校正を流用して計算を変えない|
|仮説・主張|`HypothesisSpec` / `study-contract-v2`|仮説の game/estimand/baseline/visible_inputs/roles/falsifier と artifact binding を既存正本へ記録する。別の proposal controller や ledger を作らない|

`GameSignature` の field 集合・enum は既存型のままである。主 game は
membership_inclusion=all_records、intervention=replace_one、
intervention_unit=membership_unit、cardinality_policy=fixed_records を使う。
split_scope=all_roles、split_unit は宣言された最上位共有 source cluster、
score_aggregation_unit/query_unit/fpr_unit は下表の所属 unit とする。
query_columns は許可した順序付き可視全列、aggregation は kind の spec 参照、
weighting は group 間の等重み、metric は AUROC と別記した group-FPR、
fpr_policy は既存 higher/strict の具体的版を参照する。target_fpr は運用値である。
identity_scope/entity_namespace、donor_law、privacy_unit、count_visibility、
independent_cluster_unit と unknown_reasons も省略しない。独立 cluster が不明なら
null と理由を残す。privacy_unit の宣言は DP 証明ではない。

HypothesisSpec の game/estimand は既存の id/definition 対であり、全 GameSignature や新score fieldを
そこへ直接注入しない。既存の定義参照・receipt/source bindingへ本specとgameのdigestを対応付ける。
base-row予測は既存の行順/shape契約を保つ。集合scoreの一group一値/maskを返す新出力対応は
後続の明示adapterの責任で、既存workerの一query行一予測checkへ別長の配列を通さない。

これらは将来の adapter が満たす意味対応である。現在の group-v2 runner は
observational_membership、query_unit=record と mean/max に対応する入口であり、この replace-one/set-score
設定をそのまま実行できない。型や guard を緩めず、K07-W02 の別 opt-in 接続で扱う。

## all-in/all-out と割当

固定した他の多重集合 D0 に対し、対象 group の全 record を T、同サイズ control を U とし、
D+=D0⊎T、D−=D0⊎U、|T|=|U| とする。query は両腕で同じ T の可視表である。
T が全部入る腕の label は 1、T が全部入らない腕の label は 0。
一行だけの包含や majority/any label を全 group の包含へ読み替えない。
D0 の値・ID・順序・重複度、B、query、生成設定、対応する乱数規則を対で固定する。
T と U の source/identity 非交差・対象 scope は owner 側の証拠で確認する。
可視値の一致だけでは同じ人物とも別人物とも認証しない。

|membership/score/FPR unit|label=1 / label=0|同サイズ置換の紙上例|採点分母|
|---|---|---|---|
|person|対象期間の全受診が入る / 全受診が入らない|T=2 record、U=2、D0 の群サイズ=[1,3]。両腕とも6 record・3群・サイズ多重集合[1,2,3]|一人一 score、member/nonmember の unique 宣言人物群をそれぞれ等重み|
|household|対象世帯の全対象 record が入る / 入らない|T=3、U=3、D0=[1,2]。両腕6 record・3群・[1,2,3]|一世帯一 score。世帯内の行数で世帯の重みを増やさない|
|facility|対象施設・期間の全対象 record が入る / 入らない|T=4、U=4、D0=[1,2]。両腕7 record・3群・[1,2,4]|一施設一 score。人物・受診の支持も別に表示|

割当時に源総行数、membership group 数、group サイズの多重集合を両腕で照合する。
同サイズ U が無ければ `matching_insufficient` として当該設定を停止し、行数や介入を変えない。
下位 level の人物数も matching する設計は、その追加条件を明示する。
同じ record 数だけで下位人物数まで一致したと表示しない。

全 role の分割は、owner が共有を宣言した最上位 source cluster の全 block を維持する。
階層・期間・共有祖先は既存 GroupProtocolV2 と custody の正本へ結び付ける。
最上位共有 scope が不明なら `unresolved_split_cluster` と不足資料・次条件を残す。
record random split を代用しない。宣言群数、unique 人物数、record 数、独立 cluster 支持、
実人物同定の証拠 scope を別々に報告し、未知の人物数は null と理由を持つ。
時系列特徴は時刻とその精度・順序の公開が許可された設定だけで使う。

`any-in`、部分包含、異サイズ置換、add/remove は別の研究仮説・protocol として保持する。
any-in を既存 all_records 型の別名で通さない。対応する truth、型、校正、独立 oracle、
source-bound review と公開権限が整った別入口で接続する。これらの案の登録を本案の成績に依存させない。

## 予測に見せるもの

attack は宣言された C、B、q の可視 table、schema、凍結した base-score 契約と設定、
公開 query group の `opaque token -> zero-based row positions` だけを受け取る。
mapping は query 行順へ一意に整列し、各行は一つの非空 group に属する。
未宣言行、重複 position、範囲外 position、空 group、欠落 mapping は拒否する。
同じ値の別行は別 position のまま残す。mapping の一括 opaque 改名と整合した行順変更は
同じ内容 score を与える契約であり、token の文字列そのものは kernel 入力にしない。

非公開施設名、私有 source/person ID、membership truth、確認 label は可視特徴へ足さない。
query boundary が非公開なら新しい集合 attack は `input_incompatible` で実行しない。
評価者が既存 row score を私有対応で mean/max 集約する経路とは別である。
既存の caller-supplied query_ids を公開 pseudonym と認定せず、公開 token の発行・由来・
namespace・table hash・順序を明示 adapter で検証する必要がある。
release row と query の人物対応を evaluator が後付けで公開しない。

公開 mapping から group の n と unique tuple 数は計算可能であり、その情報予算を game に記録する。
これを非公開 source D の総件数や人物真正性を知る権限へ拡張しない。
fit/selection は各 phase の許可入力だけ、calibration truth は trusted calibrator だけ、
confirmation truth は全予測・閾値 seal 後の evaluator だけが使う。
確認結果で kind、p、u、block、符号、bin、threshold、query 対象群を選び直さない。
その結果を次の仮説に使う場合は親開封情報を継承した新 batch として記録する。

## tuple、重複と尺度

G=(q1,...,qn) は公開全列の順序・型を保つ tuple 列、s_i は整列した有限な base score とする。
同じ tuple とは、宣言された parser/schema の後の全可視値が型付きで厳密に同じことを指す。
float の −0.0 は同じ float 型の +0.0 へ正規化する。int 1 と float 1.0 は異なる型として保ち、
文字 `01`、int 1、bool true も相互に統合しない。数値として未宣言の bool を numeric へ昇格しない。
非有限値、未宣言の型、未定義の欠損表現は `input_incompatible`。
近接値の丸め、許容誤差、射影一致、encode 後の unknown-bin 一致で tuple をまとめない。
Q07 の型を統合する rational identity や entity-ID canonicalization をこの tuple 規則の代用にしない。

U(G) はこの同値関係での一意 tuple。重複 tuple の全 s_i は同じ有限数値である必要があり、
違えば `alignment_incompatible`。平均や最初の値で修復しない。
score の ±0 は同じ数値だが、非ゼロの微差を同点へ丸めない。
base score ID/version、ordered feature/schema/parser/前処理 state の hash、source/依存、
fit model、出力尺度と `higher_is_member=true` の仮説方向を契約へ固定する。

|内容 channel|標本点と重み|重複の扱い|
|---|---|---|
|copy|全 n position に w_i=1/n|同じ tuple の複数行も別の copy として含む|
|unique|U(G) の各 tuple に w_i=1/|U(G)|、一意な共通 score を使用|同じ tuple の追加 copy に不変。異なる tuple の同じ score は別点|

`copy_count=n`、`unique_count=|U(G)|`、`size_only=ln(n)` はそれぞれ別の count-only
control channel である。内容 Q/H/J/block の copy/unique と混用せず、個別の kind/channel/変換を
校正 key に持つ。ln は自然対数、n>=1。log(|U|) はこの size_only と別の将来設定になる。
count-only の base_score/reference_measure は not_applicable と明示する。
同サイズの対では件数が同じという control を保持し、実データの所属性能を予告しない。

## 集合 score の全 kind

重みは正で和1。以下で i は選択 channel の標本点を指す。
p と u は別 parameter であり、p=quantile level、u=base-score 高値判定 threshold である。

- `group_quantile(p)`：p∈[0,1]。p>0 は Q_p=inf{t: Σ_{s_i<=t} w_i >= p}。
  p=0 は min(s_i)。同じ score の質量を合わせた加重経験 inverse-CDF で、補間しない。
- `group_high_fraction(u)`：H_u=Σ_i w_i 1[s_i>u]。u は有限、等号は high にしない。
- `group_joint_high(u)`：J_u=Σ_{i!=j} w_i w_j 1[s_i>u,s_j>u] / Σ_{i!=j} w_i w_j。
  ordered distinct-index pair で、分母=1−Σ_i w_i²。copy では行 position、unique では一意 tuple が index。
  H_u² で代用しない。独立性や因果関係をこの比から主張しない。
- `group_block_joint_excess(blocks,kernel,reference_measure)`：次節の S_G。

Q は base と同じ尺度、H/J は無次元の [0,1]、後述 S は符号付き無次元で、正を member 方向とする。
高値方向は全 kind の事前仮説であり、確認値を見て反転しない。
u は有限な事前値、又は許可 fit row-score から事前固定 rule で得た値で、fit source/role/rule/state hash を記録する。
確認 label、確認 score の分布、校正の成績による事後選択を u の fit へ混ぜない。

### Q/H/J の紙上入力と期待値

この表の各 tuple は一列の可視 categorical 値で、a/b/c は互いに異なる。p=3/5、u=1。
`—(pairs)` は J のみ insufficient_pairs、値は null/mask であり0ではない。

|case ID|G の tuple 列|score 列|channel|Q_(3/5)|H_1|J_1|
|---|---|---|---|---:|---:|---:|
|qh-base|[a,b]|[0,2]|copy / unique|2|1/2|0|
|qh-copy-zero|[a,a,b]|[0,0,2]|copy|0|1/3|0|
|qh-copy-zero|[a,a,b]|[0,0,2]|unique|2|1/2|0|
|qh-distinct-ties|[a,b,c]|[0,2,2]|copy / unique|2|2/3|1/3|
|qh-high|[a,b]|[2,2]|copy / unique|2|1|1|
|qh-high-copy|[a,a]|[2,2]|copy|2|1|1|
|qh-high-copy|[a,a]|[2,2]|unique|2|1|—(pairs)|
|qh-singleton|[a]|[2]|copy / unique|2|1|—(pairs)|
|qh-strict-tie|[a,b,c]|[0,1,2]|copy / unique|1|1/3|0|

qh-base の p=0 は Q=0、p=1 は Q=2。p<0/p>1 は拒否。
empty G は全 kind `input_incompatible`、copy_count/unique_count/ln(n) も未計算。
同じ a に scores=[0,1] を渡せば alignment 不正であり、上表へ追加して平均しない。

J の channel 比較では、両 channel で二つ以上の一意 tuple を持つ共通 query group 集合を
label 開封前に固定する。copy-J が定義できても unique-J が不能な qh-high-copy はこの一次比較から除く。
除外 group の全支持、record/unique tuple 数、理由、他 kind が有効だったかを別表示する。
有効例だけを後で選び直さず、J 以外の Q/H の分母を黙って同じにもしない。

## block の同じ行での共同保存

schema の互いに重ならない非空二列 block b1,b2 と、その型付き厳密一致 kernel k1,k2 を宣言する。
各 block は複数列でもよいが、列順・型・schema hash を固定し、未宣言列・重複列・block 重なりを拒否する。
numeric も初版は厳密一致、Gaussian/距離 kernel は別 spec/parameter の研究案として保持する。
空 C/B は input_incompatible、q/C/B の schema/order 不整合も拒否する。

X=C 又は B に対し、参照測度は `reference_measure=empirical_rows`：

m_(b,X)(q)=|X|^(-1) Σ_(x in X) k_b(q,x)
a_X(q)=|X|^(-1) Σ_(x in X) k1(q,x)k2(q,x)
D_X(q)=a_X(q)−m_(1,X)(q)m_(2,X)(q)
S_G=Σ_i w_i [D_C(q_i)−D_B(q_i)]

積 k1*k2 は同じ参照行 x 上で計算する。各 block で別の最良行を選んだ積ではない。
query の copy/unique は w_i の選択であり、C/B は両方の channel で全公開行を分母へ含める。
C/B の duplicate を消す別の参照測度は、新設定/spec を要する。

q=[(a,x),(b,y)]、B=[(a,x),(a,y),(b,x),(b,y)] とする。

|case ID|C|各 q の m1,m2|a_C|D_C|D_B|S(copy / unique)|
|---|---|---|---:|---:|---:|---:|
|block-joint|[(a,x),(b,y)]|1/2,1/2|1/2|1/4|0|1/4|
|block-cross|[(a,y),(b,x)]|1/2,1/2|0|−1/4|0|−1/4|

B は各 q で m1=m2=1/2、a_B=1/4。C_joint/C_cross とも周辺 score m1+m2 は各 q で1、
その mean/max も1であり、共同保存だけが異なる。row 周辺 score の mean/max ではこの対を区別できない。
同じ C_joint の (a,x) を一つ追加した C=[(a,x),(a,x),(b,y)] では、q=(a,x) が
m1=m2=a=2/3、q=(b,y) が1/3、両方 D_C=2/9、S=2/9。参照を一意化した1/4とは別である。
この対照が empirical_rows の分母を検査する。全て手構成例で、実施設の関係推定ではない。

## parameter identity と validity

これは K07 の論理設定表であり、既存 runtime 型へ未知 field を足す JSON config ではない。
後続 adapter は共通の method/setting/source/ArtifactRef 形式へこの内容を結び付ける。

|kind|kind 固有 parameter|共通必須の内容|
|---|---|---|
|group_quantile|p と inverse-CDF/p0 規則|copy/unique、typed tuple rule、base-score契約、方向、schema/feature/state hash|
|group_high_fraction|u、u_origin、fit rule/source/state|同上、strict >|
|group_joint_high|u と pair-index/分母、eligible cohort|同上、insufficient_pairs mask|
|group_block_joint_excess|ordered blocks、typed exact kernel revision、empirical_rows|query channel、C/Bの参照hash・行数、方向、schema/state|
|copy_count / unique_count / size_only|n / |U| / ln(n)、control identity|count visibility、tuple rule、単位、base/reference非適用、方向、尺度|

全 kind に protocol/game、group_unit、group可視予算、source/model/config/依存hash、
校正 policy/target_fpr、bin state、transform/regime、未計算と拒否のstatusを記録する。
metadata の空欄を既定値で推測せず、非適用は明示する。

|条件|score/処理status|判定・TPR/FPR|
|---|---|---|
|empty G、非有限値、未宣言schema/型、非公開boundary|input_incompatible|未計算。0を返さない|
|mixed all-in/out truth|prepareで拒否|多数決や最大labelにしない|
|同tupleの異なるbase score、mapping/score順序不整合|alignment_incompatible|修復せず拒否|
|J の分母0|insufficient_pairs：Jだけnull/mask|J判定未計算。他kindの有効性は独立|
|空C/B、block不正/重なり|input_incompatible|block score未計算|
|同サイズ control 不足|matching_insufficient|当該game停止。異サイズへ代用しない|
|bin未定義又はサイズが宣言範囲外|input_incompatible|未校正groupを含む全体率は未計算|
|binの非member group支持未達/0|insufficient_calibration|そのbinの判定・TPR/FPRはnull|

このstatus表は後続実装への要求であり、今の groups.py が全statusを返すという記載ではない。

## size-bin と strict 校正 identity

bin は正整数サイズに対し、許可 fit/B の group サイズと事前 rule から固定する。
calibration/confirmation truth を使って edges を決めない。bin fit owner、source/role、
raw n/unique u のどちらか、rule/revision、edges、適用範囲、state hash を保存する。
trusted fitter が使う私有 roster を attack へ公開しない。公開部分と私有証拠参照を分ける。
非空・厳密増加の正整数 edges を二つ以上宣言し、左閉右開、最後だけ右閉とする。
例えば edges=[1,3,6] は [1,3),[3,6]。サイズ1/2→bin0、3/6→bin1、0/7は不適合。
G=[a,a,b] の n=3/u=2 は raw-size channelでbin1、unique-size channelでbin0になる。
この二つを別 bin state/parameter に束縛し、境界をclipしたり空binから他binへpoolしない。

閾値の論理 key は、次の全内容と各参照の版/hashを含む。

(protocol/game, group_unit, kind, p/u/blocks/kernel,
 base_score_contract, reference_measure, channel,
 size_bin_state_sha, bin_id, transform/regime)

protocol/game は GameSignature と query 可視予算を束縛する。同名の opaque ID 自体をkeyの特徴にしない。
transform/regime は calibration policy/target_fpr、score向き/変換、release/fit/model/feature/source/依存の
conditioning と群の適用scopeを含む。不適用parameterも明示値として比較する。
kind/p/u/blocks/kernel/channel/bin/尺度が違えば別keyとなり、既存thresholdを使い回さない。
key artifactは既存artifacts.json_bytes（有限JSON、sorted keys、UTF-8、末尾改行）で保存し、
fingerprintをkey digestに使う。MethodAuditsのcontract_hashやspec原bytesのSHA-256と
エンコード規則を混同せず、それぞれの既存形式を保持する。

初版の閾値測度は一つの凍結 release/key ごとに非member group一つ一scoreである。
同一measureへ同groupの複数scoreが来たらalignment不正として拒否する。
別release反復をpoolする場合は、事前固定した一group一scoreへのreduce又は選択規則を
別のtransform/regime/specへ宣言する必要がある。暗黙のpoolや観測後の選別を行わない。
支持診断の N_min は unique (source identity scope, nonmember group identity) の件数であり、
同じsource/groupのrelease反復を加算しない。ID別名だけで新しいgroup支持を作らない。

N_min は正整数として校正取得前に宣言する。現higher計算へ渡す α は 0<α<1 とし、
GameSignatureがmetadata上で表現できる端点0/1をこの計算入口の受理と取り違えない。支持 N0,g>=N_min のbinだけ、当該keyの非member
score配列へ現行のhigher分位点とstrict score>thresholdを適用する。同点は陰性。
これは既存のfloat計算規則を保持する記述であり、実数の順位式・母FPR保証へ拡張しない。
有限floatの丸め差の判断や別の保証policyは校正正本の別workへ渡す。

手構成の group score=[0,1,2,3,4]、5つの異なる非member group、α=1/4 ではhigher threshold=3、
strict FP=1、経験率=1/5。同じscoreが閾値3ちょうどなら陰性である。
N_min=6ならthreshold/判定/TPR/FPRは全て未計算、空binでN_min=1も未計算。
5つのrelease観測がg0/g1/g2/g0/g1ならunique支持は3であり5ではない。
これは支持inventoryの例で、5観測を一group一scoreの閾値measureへ渡す許可ではない。

未達binがあれば、そのbinへ属するgroupの判定とTPR/FPRは null とし、
未校正groupを含む全体率も null にする。評価済み部分のgroup/record/unique支持、
除外理由と比率を別表示し、評価済み部分の率を全対象の率へ昇格しない。
別bin、別channel、別尺度のthresholdへ黙ってfallbackしない。

## spec / oracle / 接続の一方向 binding

本書の保存bytesのSHA-256を spec digest S とする。自己hashを本文へ埋め込まない。
この版が要求する独立oracleの所在は K07-W04 の予定成果物
`tests/oracles/k07_set_score_cases.json`、導出説明 `docs/research/k07_set_score_oracles.md`、
`tests/test_k_group_score_oracle_schema.py` である。現在の実oracle digestは未取得であり、
本書の表や私有Fraction照合をW04完了へ換算しない。

W04はS、原入力/tuple、全parameter/channel、分数・中間値・status、導出locatorを固定して
独立レビューを受け、そのoracle artifact digest O を出す。W02のsetting監査が(S,O)と
具体source/依存/setting/可視input/source artifactを参照する。S→O→W02(S,O)の順にして、
oracle自身のhashを遡ってSへ注入する循環を作らない。specの内容変更は新revision/Sと新Oへ進む。
K07-W02にはK07-W01、K01-W01、K07-W04の原hard依存があり、型の受理や本書の完成だけで接続しない。

参照は既存の `{path, sha256, bytes}` 形式とsource/setting contractを使い、独自の参照型を作らない。
参照のbytes一致は内容の真実性、実人物同定、OS隔離、科学的妥当性の認定ではない。

## 仮説 catalog と次の条件

本案は、row周辺scoreの集約と集合の共同保存が別のsignalを持ち得るという研究仮説である。
比較armは現mean/max、copy/unique各kind、count-only controlを別contractで登録する。
新機構・別kernel・any-in・非tree/時系列game等も仮説と未確認理由を保持し、
既存方式の失敗や本案の性能確認を登録・将来設計の条件にしない。
同じ公開値から人物関係や正のsignalが識別できるとは仮定しない。

|未確認事項|現在の状態と次の着手・実行条件|
|---|---|
|人物/世帯/施設の実ID・group境界・時刻公開|ownerのscope/期間/権限とcustody資料を取得して別gameへ固定。資料不足profileは保持|
|全kindの計算bodyと公開mapping接続|K07-W02等の新bytes、全setting review、W04oracle、対応するadapter/backendを確認して接続|
|独立oracle|K07-W04の原入力/分数/拒否/schemaと別reviewを完成してOを固定|
|所属性能・transfer・校正の母率|独立cluster/比較/取得設計・支持・開封順を事前登録し、必要なsource-bound監査後に別batchで実測|
|Gaussian block kernelやreference一意化|別spec/parameter・原典又はZoo独自spec・独立oracleを追加。初版のexact/empirical_rowsを改変しない|
|非公開boundaryや未知階層|row評価等の合法な既存gameは保持し、境界を推測公開して本gameへ代用しない|

既存v1/v2入口のAPI、mean/max、mixed-label/identity/source guardと通常scoreを変えない。
旧config/model/checkpoint/receipt/anchorを保存し、旧runは当時のsource/wheel/lockで再開する。
変更bytesを旧hashへ当てはめず、新adapter/versionの新run/outputにinput/model/feature/source hashを固定する。
旧artifactの派生物は親hashを持つ別出力とし、元の値や未知fieldを補完して上書きしない。
新接続のreviewは全parameter/schema/task/profile、式/前処理/fit-predict役割/尺度/ties/fallback/
依存closureをこの原仕様へ比較し、未解決数値・backend・lifecycle・interfaceを必要な動的監査で解消する。
本書の完成と有限算術はmethod接続承認、実験成功、性能優越、DP保証を与えない。

## 読み合わせた固定source

以下は本仕様作成時のsource bytesで、実行したmethodの一覧ではない。
全closure・依存lock・文書・有限入力のhashは対応するK07-W01 review/evidenceで別に固定する。

<!-- K07-SOURCE-TABLE -->

|固定file|照合symbol|SHA-256|
|---|---|---|
|`src/shadow_zoo/study_contract.py`|GameSignature / GAME_V2_FIELDS / compare_game_signature|`66acde33cbfa77d17d0ee4221d7cb9bf3db7231239095b3de555032dd48d7e8f`|
|`src/shadow_zoo/contracts.py`|TableSchema / DatasetBundle / HierarchicalDatasetBundle|`6bf3ec78ff275c22bc14abe9ddb5d3f00796e7cc9742165108b7c12f118fe2da`|
|`src/shadow_zoo/group_protocol.py`|GroupProtocolV2 / validate_setting / allocate / require_connection_audit|`b6b3024ffdcb01f3e497473071f5bad9c41663bb5d38f64c8b215bdccf9bcddb`|
|`src/shadow_zoo/groups.py`|validate_groups / positions / membership_inputs|`16ff2c3392f02e798586989f8cb59f3a9905347e221fe321605fb319da48987d`|
|`src/shadow_zoo/contextual.py`|VisibleEpisode：新公開mappingの実装と区別|`7de740dd2b5262ad71bd18217fc931df071882cdd2da3873adace6f7f1fe74e4`|
|`src/shadow_zoo/runner.py`|validate_config / prepare / calibrate / score|`dcc6a378f75c2eb6a624eab04b10b9b163bb04d04ef0f672626f208282b65e48`|
|`src/shadow_zoo/tabular.py`|calibrate_threshold / membership_metrics|`6e3afcb2caca867d6efa90a979d426d031b5785b3e22b06b555b96283beab33a`|
|`src/shadow_zoo/hypothesis_workflow.py`|HypothesisSpec / _spec|`2ca98672062c502473558f1555b01ffdd59f5f2ee8a26b54d92ed014cac5f928`|
|`src/shadow_zoo/artifacts.py`|reference / fingerprint|`d18432611ecf60685c8861b07ec6ddfc65058b5971476da8e4ae9490a764d6f6`|
|`src/shadow_zoo/method_audit.py`|MethodAudits / contract_hash|`059397e7314197158eb9855f8fd7d01e59acd68142aa3981554b7fbd0e2f2535`|
