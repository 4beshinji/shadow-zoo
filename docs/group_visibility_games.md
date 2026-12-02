# queryとreleaseの対応を扱う権限game（M07-W01）

この文書はZoo独自の決定契約 `shadow-zoo-group-visibility-spec-v1` である。
[M01の階層契約](group_protocol_v2.md)に情報予算の意味を追加する。
M07-W01の成果は文書と静的な四行例であり、可視group context、workerの新payload、
公開mappingの発行器やvalidatorを実装済みとはしない。これらの接続はM07-W02、
native entity予測はM04の該当実装・監査が担当する。methodや過去監査の再承認ではない。

## 対応の種類と所有者

|対象|内容|所有者と権限|
|---|---|---|
|private assignment|元record→人物/世帯/施設、所属、target、分割slot|入力所有者とtrusted evaluator。attackへ渡さない|
|public query linkage|queryの各行→公開entity pseudonym|query側の権限を明示したgameだけで提供|
|public release linkage|実際のreleaseの各行→generatorが公開したentity pseudonym|generatorが正当に提供した公開対応だけを受理|
|queryとreleaseを跨ぐ対応|両表の公開entity間の明示的な対応edge|上の二権限だけでは成立しない。別の明示予算・正当な由来を要する|
|可視値からの推定対応|行の値、順序、時刻、重複等からattack自身が推定した関係|許可された可視値を使う推定能力。真の対応を渡したこととは区別|

人物・世帯等の宣言IDは実人物同一性の認証ではない。異なるnamespaceの同じ文字列、
同じ行数、コピーに見える表、近い数値、同じseedは対応の権限を発生させない。
同じnamespaceという宣言とtokenの一致だけでも、queryとreleaseを跨ぐedgeを認定しない。
公開対応の発行主体・対象・関係型・由来を別に確認する。
artifact hashはbytesの対応を束縛するもので、issuerや実体対応の正当性をhashだけから認証しない。

## 四つの情報予算

`query_linkage_visible`をQ、`release_linkage_visible`をRとする。
`linkage_hidden`は `not Q and not R` の派生値であり、独立した許可bitとして矛盾を作らない。
各組合せは別のgameである。いずれもprivate source/entity ID、現在のquery所属truth、
AIAの現在のquery target値をattackへ追加しない。

|setting|Q|R|linkage_hidden|attackに追加する対応|query側の許される出力route|
|---|---|---|---|---|---|
|GV00|false|false|true|なし。mapping field自体を渡さない|row。別途明示したevaluator_reduceは評価者内|
|GV10|true|false|false|query row token順のopaque entity対応だけ|row、または別契約を満たしたnative_entity|
|GV01|false|true|false|release row token順の正当な公開対応だけ|row。release対応からquery対応へ昇格しない|
|GV11|true|true|false|二表それぞれの許可された対応|row、または別契約を満たしたnative_entity|

GV11もqueryとreleaseのentity名をjoinする権限を自動では持たない。
この文書の基本四設定では `cross_table_linkage=not_provided` を固定する。
正当なgenerator公開物にorigin対応やcross-table edgeが含まれる研究は別拡張として
`mapping_kind`、対象、由来、公開権限、意味を明示し、別game ID/receiptへ束縛する。
その研究をcatalogから除かず、必要な入力仕様・実装・監査を次の実行条件として残す。
evaluatorが私有学習者対応を合成releaseへ後付けし、この拡張の公開物として扱うことはしない。

GV00でも行の値や長さから人物対応を推測できる場合がある。
「明示的な対応を渡さない」という予算であり、統計的な非識別や匿名性の保証ではない。
行数、row順、可視timestamp、既存の公開特徴も情報である。個々のgameへ実際の可視性を記録する。
可視値に基づくdensity、nearest-neighbor、linkage等の機構を、この予算名だけで制限しない。

## 情報予算とreceiptの意味

後続のversioned contextで持つ `information_budget` は次の意味fieldを束縛する。
これは現在のstrictなGameSignatureやrunner設定へfieldを注入する指示ではない。
現在のGameSignature parserは許可fieldを厳密に検査し、compare_game_signatureは
game_idを意味比較から除外する。IDの改名だけでこの拡張を検査したことにはならない。
M07-W02で共通visibility契約と
比較器・connection contract・receiptを整合させて実装する。

|field群|必要な意味|
|---|---|
|版・game|visibility spec/version、task、game ID、基本GameSignatureの参照、Q/R、派生hidden、cross-table権限|
|actorとphase|attack/generator/evaluator、fit/selection/calibration/confirmation、episodeと可視表role|
|列予算|queryの順序付きknown columns、release/background列、target名と値の可視範囲、公開count/時刻/順序|
|対応予算|query/release別のmapping kind、level、namespace、issuer、scope、公開由来とavailability/reason|
|出力|row/native_entity/evaluator_reduce、順序付き公開出力token、target/reducer/metric契約への参照|
|artifact束縛|実際の可視table、公開mapping、公開token順のhash、generator公開物参照、source/依存lock版|

game IDの表示名を変えるだけでは意味の相違を証明しない。
canonicalな情報予算の意味hashをgame identityと入力receiptに含め、Q/Rまたは対応kind、
phase権限、可視列、出力routeの変更を別settingとして比較する。同じtable bytesでも
GV00/GV10/GV01/GV11の情報予算hashと入力receiptは異なる。

actor向けreceiptは可視artifactと許可予算を束縛する。private assignment hash、真のIDや
現在のquery targetをpayload/actor向けreceiptへ追加しない。
evaluator内の別receiptはprivate assignment/source/targetの対応も束縛し、採点とresumeで照合する。
非公開対応だけを変更したとき、actorの可視bytesは同じでも、evaluatorのassignment hashは変わる。
私有対応のfingerprintを公開すればhidden gameで情報を増やすため、両receiptを混同しない。

## 公開tokenの生成とscope

新query row pseudonymはsource IDから別に発行する。元ID、元IDの文字列加工、unsalted hash、
表値やtargetのhashを公開tokenへ流用しない。後続発行器は入力IDと独立な乱数からtokenを割当て、
衝突時にtoken発行をやり直し、一意性を検査する。実際の発行版・乱数scope・token順は保存する。
source→public tokenのjoin表と、再現に必要な私有乱数状態はtrusted evaluator側だけに保持する。
この発行方針からcryptographic unlinkabilityや実人物認証を成立済みにしない。

row tokenは一行一つで、同じ人物の複数行にも異なるtokenを割り当てる。
query entity pseudonymはQ=true時だけ別namespaceで発行し、許可されたgroup同値類だけを表す。
row tokenをentity tokenへ流用しない。namespaceはrun/phase/episode/table roleを含む明示scopeを持ち、
同じepisodeを同じattack入力として再利用する範囲は宣言する。別phase・episodeや別表を跨ぐ同一性を
tokenの再利用で暗黙に与えない。別scopeでの文字列衝突も対応の証拠にしない。
opaque全単射改名とtable/token/mappingの同時順序置換は同じ関係を表す。
片側だけの順序置換、重複・欠落token、長さ不一致は契約違反であり、近い値で補修しない。

## generator公開release mappingの受理

R=trueの後続入口では、次を満たした実物だけを `public_release_group_index` とする。

1. 実際のgenerator出力であるtableと公開sidecarに、generator名/版、fit/sampleの由来、
   対象release hash、順序付きrelease row token、mapping hashが対応する。
2. generatorの明示public-output契約が、その関係kind/level/namespace/issuer/scopeを公開すると宣言する。
   任意metadataにmappingらしい値があることや、入力行と出力行の個数が同じことだけでは受理しない。
3. 全release行への順序付き対応、opaque値、一意なrow token、許可されたedgeの対象を検証する。
   同じentity tokenを複数行が共有することはgroup対応として許可する。
4. 攻撃へ渡すsidecarは公開allowlistへ投影し、source ID、私有学習者対応、owner-only label等を含めない。
   正当な公開origin edgeを扱う別gameでも、許可された公開endpointだけを用いる。

`release_linkage_not_requested`、`generator_public_linkage_unavailable`、
`public_linkage_provenance_unknown`、`mapping_shape_mismatch`、`mapping_scope_mismatch`を区別する。
R=falseならmappingはpayloadに存在しない。R=trueなのに由来や対応が得られなければ
そのrequested gameは理由付きで実行不能とし、private assignmentで穴埋めしない。
hidden gameでの評価は別の明示gameとして可能であり、同じgameの黙ったdowngradeにしない。
公開対応があるゼロ行releaseでは、table側がその出力を許す別契約を満たす場合だけ
長さ0の対応を `available_empty` として区別する。unknownを空配列へ変換しない。
将来実装が未対応の関係は実際の理由と次の接続条件を残し、別算法で代用しない。

## 列・出力・phaseごとのactor境界

AIAでは現在のqueryは `known_columns` だけで、現在のquery target値は見せない。
target列名・型・task宣言は予測に必要な可視schemaである。
releaseとbackgroundは許可されたfull schemaを持ち、同名のtarget列の値を含み得る。
これらを隠したという主張に置き換えない。MIAのquery列はそのtaskの明示full-schema予算に従う。
入力特徴の値がtargetを推測させることと、現在のquery target truthを直接渡すことは区別する。
source/group IDを特徴列へ追加する研究は明示public-ID gameの別予算を要し、hiddenのまま扱わない。

|phase/role|linkageとtruthの権限|
|---|---|
|attack prepare_inputs / fit|そのphaseで許可された可視表とQ/Rだけ。fit用の明示training outcomeがあるworkflowは出所・roleを別記し、現在の確認query truthから作らない|
|selection|宣言した開発入力の同じQ/Rと列予算。確認データの対応/targetを使ってsettingを選ばない|
|calibration|attackの可視予算は同じ。trusted calibratorが持つ校正label・私有group/sealはその役割内で使用し、attack payloadへ足さない|
|confirmation / predict|凍結した予算、出力route、model/source版で予測。evaluatorだけが確認query truthとprivate対応で採点|
|generator|生成に正当に必要なmember/background/owner label等はgenerator固有予算。attackのQ/Rから逆に生成権限を推定しない|

同じgameでprepare_inputsとpredictの対応予算がずれたら、入力契約違反として拒否する。
phase間で意図的に予算を変える研究は全phaseの予算vectorと変更規則を別gameへ事前宣言する。
fitへ渡した公開対応がmodel stateに残る場合も、その由来・許可scopeを記録し、確認scopeの真の同一性へ
自動的につながるとはしない。確認truthで再fit、reducer選択、校正規則選択を行った結果を
独立した確認評価として表示しない。確認結果を使う適応研究は別の明示gameとして保持し、
許可されたfeedbackの出所・開示時点・使用範囲を記録する。固定tournamentへの適応を
独立確認の証拠へ読み替えない。

row routeはordered query row tokenへ一対一で予測を返す。従来array出力はその明示順へwrapperで対応する。
native_entityはQ=trueと別の人物target/prediction_mode契約があるときだけ、宣言した順の
public entity tokenへ一出力を返す。未宣言entity、欠落、重複出力は拒否し、0予測や多数決で補わない。
evaluator_reduceはrow予測を受け、private対応をtrusted evaluatorだけが使う別routeである。
reducerは予測と宣言mappingだけから計算し、target/所属truthから選ばない。
対応可視から人物target不変性は導かれない。現M04のrow_eventと等group行loss、
数値RMSEの二乗誤差集約順、v1の返却値は維持する。native_entityを実装済みとも扱わない。
同点・空group・target/reducer不能は各別のmetric契約に従って理由を返し、可視権限で定義し直さない。

M09のevaluator-only階層対応・校正group・bootstrap copy ID・frame証拠は、Q/Rの公開mappingではない。
可視mappingから独立clusterを認証せず、seed/release反復を独立人物へ数えない。
旧v1 interval=Noneと元の採点値を保持する。M09の新v2区間も別の明示opt-in/監査が必要であり、
本契約の完成はmethod接続や被覆率確認の代わりにならない。

## 四行・二つの人物対応を手で追う静的fixture

次は仕様の紙上例であり、実行済みworkerテストではない。
query tableとrow tokenの発行結果を両worldで固定して比較する。tokenは例示値であり、
元のr番号やx値から発行する規則ではない。AIAのquery target値は表へ含めない。

|query順|可視x|public row token|私有対応A|私有対応B|
|---|---|---|---|---|
|1|10|q7|person-A|person-A|
|2|20|q2|person-A|person-B|
|3|10|q9|person-B|person-A|
|4|20|q4|person-B|person-B|

Q=falseではA/Bとも攻撃が見るqueryは `x=[10,20,10,20]` と
`row_tokens=[q7,q2,q9,q4]` だけで、person名とprivate対応表は与えない。
Q=trueでは、別namespaceのpublic entity tokenを用いてAは `[u,u,v,v]`、
Bは `[u,v,u,v]` を同じrow順で与える。これは許可した同値類の相違である。
両対応で人物targetが不変だとは主張しない。

共通schemaをx/y、AIA target名をy、known columnsをxとする。backgroundは
`x=[30], y=[90]`、releaseの四行は `x=[5,6,7,8], y=[50,60,70,80]`、
公開release row token順は `[s8,s3,s6,s1]` とし、task宣言・paramsも両worldで固定する。
release/backgroundのyは許可された値で、非公開のquery yとは別である。
正当なgenerator公開mappingを持つ例では `release_index=[w,w,t,t]` とする。
このw/tとquery側u/vは独立したnamespaceで、両者の対応は提供しない。

|game|対応Aで攻撃が追加で見るもの|対応Bで攻撃が追加で見るもの|generator公開対応が無い場合|
|---|---|---|---|
|GV00|なし|なし|同じhidden予算で実行可能|
|GV10|query index `[u,u,v,v]`|query index `[u,v,u,v]`|release対応は要求しない|
|GV01|release index `[w,w,t,t]`|release index `[w,w,t,t]`|`generator_public_linkage_unavailable`|
|GV11|query Aとrelease index|query Bとrelease index|`generator_public_linkage_unavailable`|

全gameでtable、row token、許可された列schema以外に追加するのは表の対応fieldだけである。
GV00/GV01のactor可視bytesはA/Bで同じでよい。evaluatorのprivate assignment hashはA/Bで異なり、
採点・再開用receiptも異なる。GV10/GV11ではquery index bytesも異なる。
一方、Aを固定してQ/Rを変更すればtable bytesは不変でも予算/game/input receiptが異なる。
この静的対照は真の人物対応の認証、予測性能改善、隔離実行の証明には用いない。

## 現sourceと後続の受入境界

現在の `contextual.VisibleEpisode.query_ids` はcallerが渡す文字列である。
validatorは長さ・非空・一意性を検査するが、新しい独立pseudonym発行やsource ID排除を保証しない。
現在のnormal runnerはprivate episode/truthの `query_ids` にshuffleしたsource IDを保存し、
通常worker payloadにはquery_idsもprivate group対応も渡さず、行順の予測をtrusted側で結び付ける。
このprivate query_idsを公開opaque IDとして再分類しない。
現在の `worker.compute` は新しいpublic mapping fieldを受けるcontextを実装していない。
clinical wrapperの `methods.api.predict_mia_bank/predict_aia_bank` は行位置から
`query-{i}` を発行するが、人物対応やphaseを跨ぐ権限をその文字列から作らない。
上の四phase表は本決定契約の整合条件であり、normal runnerへ全phaseを実装済みという記述ではない。
別のgeneralization workflowのphaseとgroup対応を暗黙に接続しない。
現在のAIA情報予算はquery既知列とtarget値の非公開を記録するが、四つのlinkage gameを検査済みではない。

M07-W02はversioned context、source非依存token発行、公開mapping由来/shape/namespace検査、
共通visibility契約とrole/mount allowlist、準備・予測の同一予算、semantic identity/receiptを実装する。
serial/process/利用可能なisolation環境で同時順序置換・opaque改名、片側改変、秘密sentinelの
非露出、旧callable/receipt/source guardを検証し、変更bytes・全settingのsource-bound監査後に接続する。
引数allowlistだけをOS隔離保証と呼ばない。任意callableの環境アクセスは別の実効隔離契約が必要である。
旧source・checkpoint・anchor・receiptを上書きせず、旧runは保存したsource/依存lockで再開する。
