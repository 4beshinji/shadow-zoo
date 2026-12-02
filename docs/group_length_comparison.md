# Group長と包含を分ける比較protocol

M02-W02のZoo独自事前登録 `zoo-group-length-comparison-v1`。
本書のregistryはprotocolを登録する文書であり、実データの取得・fit・calibration・確認実行は未実施である。
性能向上や統計的有意差をprotocol完成の条件にしない。主張はA01のstudy contractへ対応させ、
実行時には新しいclaim/runを作る。旧run・score・署名・receipt・監査は書き換えない。

原典は原計画M02-W02、比較統合仕様 `WP-comparative_design-13`、
[scoreの参照仕様](group_score_estimands.md)、[game署名](game_signatures.md)、
[主張契約](study_contracts.md)、[group v2](group_protocol_v2.md)、
[custody](group_identity_custody.md)である。外部論文の再現や新method接続の認定ではない。

## 長さ、重み、権限

所属単位・採点単位をdeclared person group、各groupの全record包含をmembershipの定義とする。
分割は宣言済み上位cluster、確認の推論単位もそのclusterとして別々に記録する。
実人物の真正性とcluster独立性はownerの証拠が必要であり、宣言IDの非交差から生成しない。
実行gameが別の単位を使う場合は別game/question IDで登録する。

本書の長さn_gは**実際に採点するquery行数** `query_rows_per_group` である。
trainingの全group行数 `training_rows_per_group`、前処理前行数、保持record数と別fieldにする。
queryが全保持recordを網羅すると検証できた場合だけ両者の等値を記録する。
queryの一部しか公開しないgameでは、公開query長を本人の全受診数と呼ばない。
等group重みはgroup間の平均の取り方であり、各group scoreの長さ依存性を消す操作ではない。
mean/maxの全行複製不変性も、新しい独立行を加えた際の分布不変性を意味しない。

attack可視入力はrelease、background、許可query列、およびgameが明示した公開query linkageだけである。
評価者だけが持つperson対応、membership truth、上位cluster、全training長をattackへ渡さない。
private query linkageで評価者がmean/maxを集約することと、attackが長さを特徴へ使うことは別の権限である。

size-only baselineは公開query linkageから計算する `score(g)=n_g` とする。
`count_visibility=public` だけでは公開query対応の許可にならない。
別にversioned public linkage契約、query行の公開group対応、可視phase、hashを要する。
未提供ならこのbaselineを `not_executed_missing_public_linkage` として登録に残し、
次の実行条件を「M07相当の公開対応契約・実装・source-bound検証が揃った時」とする。
私有対応を代用せず、mean/maxの評価者側protocol登録はその完成を待たない。

## 登録する推定対象

M∈{0,1}をgroup membership、Nをquery長、Sをgroup scoreとする。
meanはΣ_i s_i/n、maxはmax_i s_iで、native row scoreの尺度と原点を保持する。
size-onlyは公開query行数の整数尺度である。sumは手計算参照のままで本protocolの実行settingにしない。
新しい集約・長さ調整は別setting ID、尺度、校正、source reviewへ登録できる。
本書で具体化していない方式もカタログに残し、未実行理由と次の実行条件を個別に記録する。

|estimand ID|対象分布と主指標|長さ分布の登録|support単位|
|---|---|---|---|
|`GL-natural`|自然なquery選択のTPR/FPRとAUROC。member/nonmemberの長さ構成差も含むリスク|P_1(N=n), P_0(N=n)を別々に保存。長さに合わせた再重み付けなし|各groupを1観測としてmember/nonmember別件数。独立支持は上位cluster別件数|
|`GL-stratified`|fitで固定したbin b(N)=k内のTPR/FPRとbin内AUROC|P_m(N=n\|b(N)=k)、binの元分母と条件付け後分母を保存|binごとのgroup支持、上位cluster支持、record支持を別々に保存|
|`GL-matched`|両labelで同じ事前分布w(n)を持つ長さ対応母集団のTPR/FPRとAUROC|fitだけでw(n)とlabel別割当quotaを固定。元P_mと対応後wを併記|対応前/後のgroup、record、上位cluster、採用率と対応不能質量をlabel別保存|

自然長はθ_TPR=Σ_n P_1(n)P(S>τ_natural\|M=1,N=n)、
θ_FPR=Σ_n P_0(n)P(S>τ_natural\|M=0,N=n)である。
層別は同じ自然gameの閾値τ_naturalを固定してbin内で診断する。
pooled nonmember校正からbin別FPR保証を主張しない。
将来bin別閾値を使う場合は、別setting IDとbin別calibration支持を事前登録する。

長さ対応はθ_TPR=Σ_n w(n)P(S>τ_matched\|M=1,N=n)、
θ_FPR=Σ_n w(n)P(S>τ_matched\|M=0,N=n)を別に推定する。
τ_matchedのcalibration rosterも同じwを満たすnonmember groupで構成する。
quotaは整数として固定し、sample数とwの実現値を記録する。候補不足なら対応不能を報告し、
確認結果を見てquota・w・対象binを変更しない。再設計は別runへ登録する。
対応後のgroupには等重みを使い、record複製でquotaを満たしたことにしない。

AUROCはP(S_1>S_0)+1/2 P(S_1=S_0)である。
自然長では正負の自然分布から各1 group、層別では同じbinから各1 groupを抽出する。
長さ対応の**周辺AUROC**はΣ_n,m w(n)w(m) AUROC(S_1,n,S_0,m)である。
Σ_n w(n) AUROC(S_1,n,S_0,n)という同長ペア平均は別推定対象で、周辺AUROCへ読み替えない。
既存native scoreは再順位変換せず、異なる尺度の方式の閾値を共有しない。

## Setting registryと固定するscope

以下の9行は個別settingであり、各行に上のestimandと次の共通scopeを結び付ける。
`paired_query_ref=PQ-private` は評価者だけが対応を持つquery、`PQ-public` は公開対応があるqueryを指す。
いずれも実データのquery hashは未取得でnullと理由を保存し、実行前に実bytesへ解決する。
実行結果の無いhashを64桁の仮値で補完しない。人工fixtureの実hashは次節に別記する。

|setting ID|estimand|score/入力権限|length distribution|paired query ref|選択/校正/確認scope|
|---|---|---|---|---|---|
|`GL-N-mean`|GL-natural|mean / 評価者のprivate対応|自然P_1,P_0|PQ-private|F / C-natural / H-natural|
|`GL-N-max`|GL-natural|max / 評価者のprivate対応|自然P_1,P_0|PQ-private|F / C-natural / H-natural|
|`GL-S-mean`|GL-stratified|mean / 評価者のprivate対応|fit固定bin内P_1,P_0|PQ-private|F / C-naturalのτ_natural固定 / H-naturalの固定bin|
|`GL-S-max`|GL-stratified|max / 評価者のprivate対応|fit固定bin内P_1,P_0|PQ-private|F / C-naturalのτ_natural固定 / H-naturalの固定bin|
|`GL-M-mean`|GL-matched|mean / 評価者のprivate対応|両label共通w、整数quota|PQ-private|F / C-matched / H-matched|
|`GL-M-max`|GL-matched|max / 評価者のprivate対応|両label共通w、整数quota|PQ-private|F / C-matched / H-matched|
|`GL-N-size-public`|GL-natural|n_g / 公開query linkage必須|自然P_1,P_0|PQ-public|F / C-natural / H-natural|
|`GL-S-size-public`|GL-stratified|n_g / 公開query linkage必須|fit固定bin内P_1,P_0|PQ-public|F / C-naturalのτ_natural固定 / H-naturalの固定bin|
|`GL-M-size-public`|GL-matched|n_g / 公開query linkage必須|両label共通w、整数quota|PQ-public|F / C-matched / H-matched|

- **F: selection scope。** 上位cluster集合Fで候補の集約、長さ調整、bin、w、quota、対照、metric、
  target_fpr、tie policyを選び、source/lock/設定のhashとともに固定する。binの例[1],[2],[10]は
  人工対照のbinであり、実データのbin境界はFだけで決める。長さ調整案を使う場合は追加settingにする。
- **C: calibration scope。** Fと異なる上位cluster集合Cのgroup nonmemberだけで、
  各settingのnative scoreの `higher` quantileを計算し `score > threshold` を陽性にする。
  実行manifestにtarget_fpr∈(0,1)を固定する。目標値は実測FPRや有限標本保証とは別である。
  同点はjitterで割らない。Cのmember/確認truthで閾値やsettingを選び直さない。
- **H: confirmation scope。** F/Cと異なる未使用上位cluster集合Hへ固定適用する。
  H-naturalをbin診断にも使う場合は同じ支持の再利用として参照し、独立確認を追加したと数えない。
  H-matchedは同じHの固定quota viewでよいが、元と対応後の対象・分母・roster hashを別に残す。
  一度開いたHを次の設定選択へ使う場合、その後の観測は別の適応claimであり、新たな未使用確認を要する。

F∩C=F∩H=C∩H=∅を上位clusterのcanonical keyで手照合し、source/record/person/household/facilityの
交差表も保存する。上位clusterの実体対応がunknownなら推論の独立性もunknownのままである。
宣言上非交差の人工例はF={fixture-facility-F}、C={fixture-facility-C}、H={fixture-facility-H}。
この例は実人物の非交差や実データの割当証拠を含まない。

## Paired queryのbytesとhash

PQ-private/PQ-publicそれぞれの私有artifactには、schema/version、corpus/preprocessing revision、
順序付きquery IDと許可列の値、row重複度、評価者のgroup/cluster対応参照、公開linkage契約とprojection、
F/C/H roster参照、unit/namespace/identity/time scopeを含める。
`shadow_zoo.artifacts.json_bytes` と同じ、key順sort・ensure_ascii=False・allow_nan=False・末尾改行の
UTF-8 JSONをSHA-256へ渡し、byte数も保存する。list順は変更しない。
release、背景、包含腕間で同じquery artifactを参照し、metadataではなく実bytesの一致を確認する。
queryの順序・値・可視列・重複度・公開対応が変われば新query hashにする。
公開reportには参照hashと件数を出し、私有row/対応/owner文面を投影しない。

未実行registryの `paired_query_sha256=null` は「実queryをまだ抽出していない」という理由を持つ。
実行lockではnullを許さず、query artifactのpath/hash/bytesと親corpus参照を解決してからfitを開始する。
ハッシュの一致は同じquery bytesの証拠であり、queryや共有seedを独立group人数へ加算しない。

同じparent queryを使う層別診断はquery hashに加えてbin predicate/評価maskのview hashを保存する。
長さ対応でquery rosterを減らす場合もparentと選択viewを分け、最終的に予測器へ渡すquery bytesを別にhash化する。
query集合に依存する方式の予測を別query viewへ流用しない。
registryのPQ-private/PQ-publicはこのparent+view参照の型であり、実行時にsetting/scopeごとの参照へ解決する。

人工metadata fixtureだけは実bytesを固定している。nを1,2,10の順、iを0からn-1の順に列挙し、
query ID=`fixture-q-{n}-{i}`、値={"x":0.0}、group ID=`fixture-g-{n}` とする。
全queryのowner clusterは`fixture-facility-H`、F/C/H rosterは前節の各1個の人工IDである。
共通headerは次のとおりで、`query` と `owner_linkage` はこの列挙順の配列である。

```json
{"schema_version":"zoo-group-length-query-fixture-v1","corpus_revision":"synthetic-metadata-only-v1","preprocessing_revision":"identity-no-dedup-v1","unit":"declared_fixture_group","namespace":"M02-W02-synthetic","identity_scope":"not_real_people","time_scope":"not_applicable","query_columns":["x"]}
```

private版のpublic_linkageはnull。public版はcontract_id=`fixture-public-query-linkage-v1` と、
query順の `query_to_group=[{query_id,group_id},...]` を持つ。
両版は `split_rosters={"fit":["fixture-facility-F"],"calibration":["fixture-facility-C"],"confirmation":["fixture-facility-H"]}`
を持つ。owner対応の各要素はquery_id/group_id/cluster_id、queryの各要素はquery_id/valuesである。

|fixture参照|SHA-256|bytes|
|---|---|---:|
|`PQ-private-fixture`|`40a73cf88be5206e02678e29ce0b9497dd1bc6adfe0b6ef2e588dce544df621e`|2440|
|`PQ-public-fixture`|`6f38aa2d0b6c99e081516e242445874d9eb4167d4d997536babff9254948d886`|3280|

これはhash・非交差の手照合用metadataであり、実query、model score、実データの実行証拠ではない。
query値x=0は次節のBernoulli scoreを生成していない。
fixture hashを実データのquery hashとして再利用しない。

## 対照と反証条件

|control ID|比較の対象と固定する条件|解釈と実行条件|
|---|---|---|
|`GL-independent-release`|同じquery、同じ訓練group数/長さ分布、同じ生成設定で、標的人物を含まない独立source drawのrelease|長さ構成の効果を調べる。releaseを独立と呼ぶにはsource drawとfit/sample乱数の来歴を記録する。query共有は独立支持を増やさない|
|`GL-person-inclusion-pair`|同じ人物の全対象record Tと同じqueryを固定し、D+=S⊎TとD-=S、又は明示donor UによるS⊎Uを比較|観測的所属と別game/question。add/removeとreplace-oneを混合しない。背景S、donor law、全record介入、乱数結合を記録するbackendと監査が必要。単一row置換で代用しない|
|`GL-background-only`|同じ許可queryとbackgroundだけを使いreleaseを使わない参照|背景由来の推測とrelease追加の寄与を分ける。入力権限差をclaimへ明示し、同じ情報予算の比較と偽らない|

包含対は両腕で同じ人物/同じqueryを使うため、差の観測単位をpairとする。
複数query、sample seed、release seedを同じ人物の独立な複数人へ換算しない。
実装が未提供の対照は理由と次条件を残す。観測的protocolの登録を止める条件にはしない。

長さだけでmaxの自然長差が生じるという仮説と、包含による増分があるという仮説を分ける。
同長対比で差が消える・逆転することを競合説明として報告する。
自然長と長さ対応の対象母集団が異なるため、両者の差をそのまま包含の因果効果としない。
bin内にも内容・時間・site・希少性の構成差が残り得る。調整により消した対象質量も隠さない。

## 長さ1/2/10の閉形式対照

各行が独立同分布Bernoulli(p)、p=.1である人工nullを事前登録する。
row score X_iを集約したとき、E(mean)=p、Var(mean)=p(1-p)/n、
P(max>0)=1-(1-p)^nである。参照sumの期待値npも手計算として示す。

|n|E(mean)|Var(mean)|P(max>0)|参照E(sum)|
|---:|---:|---:|---:|---:|
|1|.1|.09|.1|.1|
|2|.1|.045|.19|.2|
|10|.1|.009|.6513215599|1|

member/nonmemberとも同じ行lawを使い、包含効果を入れない。
固定閾値0の診断では、自然長がmember n=10/nonmember n=1ならTPR=.6513215599、FPR=.1、
二値maxのAUROC=.5+.5×(.6513215599-.1)=.77566077995である。
長さを逆にすればAUROC=.22433922005になる。
各nの層内ではTPR=FPR、AUROC=.5。
両labelをn=1/2/10の一様wに合わせればTPR=FPR=.3137738533、周辺AUROC=.5となる。
この閾値0の算術例は実calibrationの実行やtarget_fpr達成の証拠ではない。

完全相関の別null X_i=Z、Z~Bernoulli(.1)では全nでP(max>0)=.1となる。
独立行の閉形式を相関した実人物の行へ一般化しない。
実際のscore依存性、生成器、query選択のlawを観測するまでは両nullを説明候補として保持する。

## 実データ抽出と実行lockの仕様

1. ownerが権限・source revision・取得bytes/hash・schema・ID発行主体・適用期間を記録する。
   名前が同じdatasetでもrevisionを同一視しない。実ID/秘密列/所属truthは私有側で保持する。
2. versionedなexact又は明示canonicalization/crosswalkを適用し、M03のcollision/source bindingと
   level別のsource/episode/role交差を検査する。未知の人物真正性をtrueに変更しない。
3. 前処理前の行数、同group完全record除去後の行数、query選択後の行数をgroupごとに対応させる。
   raw eventと同値recordは同じ意味ではない。異人物の同値recordを統合しない。
4. 上位clusterごとにF/C/Hを先に割り当て、canonical keyの非交差とsource/level別交差表を確認する。
   以後のrole別histogramやFでの設定選択は、この割当後にだけ行う。
5. n_g=query行数とtraining長を別々に抽出し、label/role/cluster別の長さhistogramとsupportを私有保存する。
   Fだけでbin/w/quota/比較指標を決め、C/Hのscore・秘密target・成果から更新しない。
   両labelの長さ対応は各scope内のgroup全体を選択し、groupの一部行を切り取って長さを合わせない。
   選択前後のroster、落とした対象と理由、支持を残す。
6. groupのn=0はscoreを作れない。query適格条件n≥1と、適格前の全group数・n=0件数を併記する。
   undefinedを0へ変換しない。singleton n=1は有効。bin/label/cluster支持0は当該指標をnullと理由にする。
   片方labelが無ければAUROCはundefinedである。support不足でbin統合やpooled値へ置換しない。
7. 設定、source/helper/lock、query/paired view、bin/w/quota、比較族、校正scope、確認rosterのhashを
   実行前に固定する。新しいsettingが増える場合も既に開いたbatchはその登録条件で完了し、追加は別登録へ置く。
8. 封印後の確認結果を9つのsetting IDとcontrol/question IDへ対応させ、自然分布・層別・対応後を別列で報告する。
   row/group/declared person/independent cluster数、unique/reused数、release/pair数を別fieldにする。
   cluster推論の実装・前提が未確定ならintervalをnullと理由にし、point estimateと区別する。

## A01主張契約への対応と完成判定

将来の実行は `study-contract-v2` と完全なGameSignatureを使う。
registryのestimand ID、setting ID、control IDはclaimの `estimand` / `scope.primary_contrast` へ記録し、
query列/公開対応/件数可視性/集約/重み/metric/FPR単位と校正規則を署名へ明記する。
同じquestion_id+estimandの一次比較に異なるgame署名を混ぜない。
異game・入力権限・自然長と対応後は別question/claimへ置き、関係をclaim_refsで残す。

本登録段階は `role=documentation`、`implementation_state=planned`、
`support_state=not_assessed`、`evidence_state=not_provided`、`evidence_refs=[]` である。
実corpus/run/query/独立支持のnullには具体的理由を付ける。
`claim_type=registered_condition` の将来計画を実行済みやsupportedへ昇格しない。
この研究protocolの完成は、3 estimand・9 settingのregistry、権限、scope、pairing、
閉形式対照、実データ抽出仕様、source-bound静的票と独立QAの整合で判定する。
実データ結果や性能向上は未実施のままで完了できる。
