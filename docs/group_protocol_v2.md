# 階層group v2の仕様

M01-W01のZoo独自仕様。M01-W02で実装する`GroupProtocolV2`と割当validatorの契約を定める。
この文書はbackend実装やmethod接続の承認ではない。game意味型は
[GameSignature](game_signatures.md)が所有し、group_protocol.pyで再定義しない。

## 版と単位

protocolの版は`shadow-zoo-group-protocol-v2`。runner入口はtaskに対応した
`shadow-zoo-mia-group-v2` / `shadow-zoo-aia-group-v2`を明示する。
旧`shadow-zoo-mia-group-v1` / `shadow-zoo-aia-group-v1`とDatasetBundleは変更しない。
v2の階層fieldを旧bundleへ暗黙注入せず、新しいHierarchicalDatasetBundleを要求する。
v1 artifactを新しい意味へ変換せず、旧runは元source・依存環境で再開する。

|宣言|役割|他の単位への読み替え|
|---|---|---|
|split_unit + split_scope|role/fold/armの交差を防ぐ単位・範囲|独立clusterを自動的に分割単位へ昇格しない|
|membership_unit|所属を決める単位。entityなら対象範囲の全recordを含む|人物の一受診だけを除去して人物非memberとしない|
|score_aggregation_unit|一つのscore/lossを返す単位|record数とscore支持数を混同しない|
|independent_cluster_unit|推論で独立と仮定するcluster|seed数・release数・ID数で独立性を証明しない|
|budget_unit|要求件数を数える単位|人物予算をhousehold数やrecord数として解釈しない|

前三単位と独立clusterはGameSignatureから取得する。budget_unitはprotocolで明示し、
entity_levelsのいずれかを指定する。instanceのmember/background等の要求件数はrun設定、
実際に得た数はassignmentのrequested/achievedで別に保持する。

## protocolとbundle

GroupProtocolV2は次を持つ不変な宣言である。

- schema_version、game_signature。
- entity_levels: record/person/household/facility等、明示したlevel IDの順序。
- parent_edges: child_level、parent_level、edge_typeを持つ辺。
  tree_parentではchildに親が一意で、循環・自己辺・未定義level・重複辺を拒否する。
- level_namespaces: 各levelのID namespace。sourceをまたぐ同一性の宣言範囲も記録する。
- identity_scope: ID発行主体、収集・対応範囲、canonicalization版とcrosswalk参照、
  owner証拠のdeclared/verified/unknown状態。未提供項目には実際の理由を残す。
- time_scope: 階層関係が成立する時点・期間と証拠参照。関係変更を黙って別人物へ変換しない。
- budget_unit、budget_policy。budget_policyの既定はexact、可変達成は明示的なat_least。

identity_scopeにはscope IDとentity namespaceの版を持たせ、GameSignatureのidentity_scopeと
entity_namespaceはその宣言を参照する。同じscope IDへ異なる対応・時点・namespaceを割り当てた
入力は拒否する。level_namespacesはこの宣言のlevel別namespaceである。

HierarchicalDatasetBundleはschema/partitions/source_ids/custody/source_filesと、
partitionごとのlevel_idsを持つ。level_idsは全levelについて元row順と同じ長さのID配列であり、
record levelはsource_idsと一致する。IDと対応表は評価者用sidecarで、可視tableの列にしない。
schemaへID列を混入した入力はprepare前に拒否する。queryへの順序対応はordered row IDで固定する。

source row IDは全体で一意、各IDは非空・空白のみでない文字列とする。
既定の同一性は(namespace, exact文字列)であり、大小文字・Unicode・前後空白を推測統合しない。
M03の明示canonicalization/crosswalkを使う場合はその版・raw/canonical hashを参照し、
未承認の多対一衝突を拒否してからcanonical IDで交差を検査する。
別namespaceの同じ文字列は自動的な同一人物にも別人物にも認定しない。
実人物対応表の本体は私有領域に保持し、公開summaryとattack入力には出さない。

tree_parentはaligned row対応から親の一意性を照合する。例えば同じperson IDが同じ有効期間に
二つのhouseholdへ対応したら曖昧として拒否する。転居や共有世帯等を扱う場合は
temporal_parent/shared_group等の明示edge型と意味・時点が必要である。
tree profileで未対応のedge型はunsupported_relationshipとし、実装・監査の次条件を残す。
別名へ付け替えてtreeとして通さない。これらの課題もcatalogに保持する。

## scopeと全block割当

割当slotは(role, fold, arm)で、armはmember/control/background等のworkflow専用の値を持つ。
role名の意味や可視権限は各workflowが定め、group validatorで別のworkflow controllerを作らない。

|split_scope|split-unit IDの非交差を検査する範囲|
|---|---|
|all_roles|全role・全fold・全armの異なるslot間|
|within_role|各role内のfold・arm間。role間の祖先共有は記録する|
|within_fold|各(role,fold)内のarm間。別episodeの祖先共有は記録する|

既定のall_rolesでは上位split blockの全rowを同じslotへ割り当てる。
狭いscopeは許された範囲での分割を明示した別gameであり、全role非交差とは表示しない。
その場合もmembership単位の全recordは一つのslotに入り、source recordの重複再利用は拒否する。
scope外の共有祖先はB01のInferenceContractへ渡し、無条件に独立確認へ数えない。
scopeの指定だけで秘密truthの再利用やworkflow固有のrole非交差guardを解除しない。

allocatorは上記制約と適格source partitionを満たす全blockだけを候補にし、部分householdを
使って件数を合わせない。exactの可否はblockの処理順やseedによらない有限の実行可能性問題とする。
探索を完了して実行可能割当がない時だけbudget_unsatisfiedを返す。
貪欲法の失敗や計算資源不足は不可能の証明ではない。資源不足ならresource_unavailableとし、
解法・資源・次の実行条件を記録する。seedは実行可能解の選択に使い、可否判定を変えない。

at_leastでは要求以上の全blockを選べる。超過総量が最小の実行可能解を選び、同じ超過の解は
事前宣言したseed付きの安定した順序で決める。requestedとachieved、実際のrecord/person等の
件数を残す。予算不足を達成済みにせず、黙ってexactからat_leastへ切り替えない。
上位blockとmembership全行の制約をどちらも満たせない組合せは実行前に理由付きで停止する。

採点unitが複数membership unitを含む場合、query内のそのunitのmembership truthが混ざれば
一つのMIA labelへ集約しない。majorityや最大labelへのfallbackをせずprepareで拒否する。
数値/カテゴリAIAの一lossへの集約式はmetric policyで別に明示する。

## 手で追える階層例

|record ID|person|household|facility|割当slot|
|---|---|---|---|---|
|r1|p1|h1|f1|fit/0/member|
|r2|p1|h1|f1|fit/0/member|
|r3|p2|h1|f1|fit/0/member|
|r4|p3|h2|f1|evaluation/0/control|
|r5|p3|h2|f1|evaluation/0/control|
|r6|p4|h3|f2|evaluation/0/control|

membership=person、score_aggregation=person、split=household、split_scope=all_roles、
independent_cluster=facility、budget_unit=personとする。
fitは2人物/1世帯/1施設/3record、evaluationは2人物/2世帯/2施設/3record。
全体は4人物/3世帯/2施設/6recordであり、独立性を検証した件数ではなく宣言したIDの支持である。
household交差は空、facility f1は両roleに共通する。facility分割へ自動変更せず、共有祖先を記録する。
p1の2recordの所属は一致し、一受診だけをcontrolへ移す割当は拒否する。

同じ割当でscore_aggregation=recordにすればsplit=household、membership=person、score=recordの
三つが全て異なる例になる。人物支持4とrecord支持6を別表示し、seed反復で増やさない。
score_aggregation=householdならh1のp1/p2が同じlabelであることを確認する。
p1をmember、p2をcontrolとしたh1の混合labelを一つのMIA labelへ集約しない。

予算反例として、利用可能blockがh1の2人物とh2の1人物だけで、2slotへ各1人物を要求する。
合計人物数3が要求合計2を超えていてもexactは不可能である。h1を割らずに1人物を取れず、
h2を二重使用できないためで、seedによる解決はない。
at_leastを明示した場合はachieved=(2,1)または(1,2)、requested=(1,1)を記録できる。
この例の施設支持やrecord件数も各割当から別に数える。

## 現v1との対応と後続受入

|現source/symbol|v1の意味|v2で明示する対象|
|---|---|---|
|contracts.DatasetBundle.group_ids / group_unit|単層ID配列と単位|別bundleのpartition別level_idsと辺|
|contracts.DatasetBundle.source_ids / schema / custody|row対応、可視列、由来|元fieldを保持し階層・真正性証拠を私有参照|
|groups.validate_groups|ID長・source partition間交差の単層guard|level別の親一意性・scope交差・row/source対応|
|runner.prepareのgroup_positions/order/row_indices|全groupを展開し、member_count等はgroup件数|budget_unitとscopeで全block割当、requested/achievedを保存|
|runner.prepareのplan三単位|split=membership=score=group_unit|GameSignatureから異なる単位を保存|
|truth.query_groups / groups.membership_inputs|query順の単層groupと混合label拒否|level別ordered ID、所属全行一致、採点groupの混合label拒否|

M01-W02はprotocol/source/row-map/actual assignmentのhashを新plan・truth・reportへ固定し、
v1の通常値・signature・support・guard・再開を保持する。人物/世帯の真の同定と独立性は
M03のcustodyとB01の共有祖先証拠を参照する。これらが未提供でもunknownとして実装・人工fixtureを
進められ、実人物独立性を成立済みにしない。
完成bytesの全対象階層・unit・集約・backend設定をこのspecへ静的に対応付け、必要な動的監査と
独立copy/wheel検証を経てから当該接続を実行する。文書の完成だけでは認定しない。


## 実装したv2入口と監査境界（M01-W02）

`contracts.HierarchicalDatasetBundle`と`group_protocol.GroupProtocolV2`を使用する。
protocolはnative JSONから不変bytesを保持し、取得した辞書の変更は元宣言へ反映しない。
`identity_scope`はscope_id/entity_namespace/issuer/canonicalization/evidence_state/reason/
evidence_refsを必須とする。`time_scope`はscope_id/description/evidence_state/reason/
evidence_refsを必須とする。現在のcanonicalizationはexactだけを実装し、他は理由付きで拒否する。
verified宣言にはowner証拠へのartifact参照が必要であり、参照の存在だけで実人物同定を認定しない。

run設定の三つの追加fieldは`group_protocol`、`allocation`、`group_audit`。
`allocation`は正整数max_statesを必須とする探索資源宣言で、暗黙の解法切替は行わない。
`allocate`はmembership全行と、all_rolesならsplit全blockを結合した有限探索を使う。
exactの不可能性またはat_leastの最小超過を探索完了から判定し、資源上限に達した時は
resource_unavailableを返す。既に見つけた解を最適解と偽って返さない。

runner接続はobservational_membership、record queryと、tree_parentの連結record祖先を実装する。
MIAはAUROC、mean/max集約、higher-quantile-strict-gt-v1のFPRを採用する。
AIAは数値MAEまたはカテゴリerror、mean_record_loss集約を採用する。
両者のweightingはequal_group_within_fold。異なる宣言は実行可能と読み替えず拒否する。
置換・追加除去の包含対はPairSpec側の別入口で扱うため、この入口には接続しない。
fixed_records/fixed_membership_unitsの宣言は、実際のmember release間の件数でも照合する。

`group_audit`は既存MethodAudits形式。setting固有のconnection_contractはschema、全package/
外部helperのsource hash、dataset/generator/attackの設定、三単位、予算、集約、実行backend等を
固定する。監査票を変更した設定やsourceへ転用できない。原典はこのZoo独自仕様と実装自身であり、
無関係な論文の再現とはしない。監査資料は各settingの比較と必要な動的検証を終えてから登録する。
unit testの自明なidentity/zero canary票は試験用であり、実methodを認定する生成器ではない。
未監査settingはprepareでallocatorおよびmethod入力準備より前に拒否する。

plan/truth/reportへprotocol/assignment hashと各単位を保持する。
私有group-assignment artifactはrequested/achieved、各levelの実支持、row順・元partition・ID対応を
固定し、method payloadへ渡さない。reportは各roleの支持とrole間のlevel別共有件数を返す。
共有facility IDは独立性の証拠にせず、実人物真正性・独立性の認定fieldはfalseのままとする。
再開時は元のsource/environment/adapter guardに加え、実table・全ID対応・custodyのhashと
割当artifactを再照合する。v1へ新fieldを注入せず、新しいbundleのv1利用も明示拒否する。

数値thread各1、単一pytest processの人工階層canaryで、MIAのscore同点はAUROC=.5、
strict thresholdのTPR/FPR=0、AIAの各2受診target=(1,2)へ0予測はMAE=1.5を照合する。
copy/wheel検証とsource-bound監査結果はrepo側のM01-W02実行票で版ごとに記録する。
実データの安定ID、転居・転院、namespace対応と推論独立性はowner証拠と後続作業の対象である。


## query/release対応の情報予算（M07-W01の追加決定）

[query/releaseの可視性game](group_visibility_games.md)を、この階層protocolの
明示的な情報予算拡張の仕様として参照する。既存のM01-W01/M01-W02本文の意味・
既存GroupProtocolV2のfield・既存runtime設定を変更する実装ではない。
M07-W02は共通visibility contractのownerと連携して、新versioned contextと接続を実装する。
本追記の完成だけで公開mappingを現在のworkerへ渡してよいとはしない。

query対応可視とrelease対応可視は別の許可bitであり、hidden/片側/両側の四つを
別game identityとinput receiptへ束縛する。entity_levels、level_namespaces、
identity_scope、time_scopeは評価者の階層宣言であり、公開許可を意味しない。
source/group IDの同じ文字列からquery/release間の対応や公開権限を推定しない。
両対応が可視でもcross-table edgeは別の明示予算と正当な公開由来を必要とする。

新しい公開query row tokenはsource IDと別生成し、私有source→token対応をactorへ渡さない。
query entity tokenとrelease entity tokenも別のnamespace/scopeを持つ。
公開するのは許可したopaque関係だけで、query target値、現在の所属truth、私有assignmentを
payload・actor向けreceiptへ追加しない。AIAのtarget名/schemaとrelease/background中の
同名列値は従来の許可範囲に残る。MIAのquery列はそのtaskの予算に従う。

release mappingは実際のgenerator公開出力とそのrelease hash/順序/関係kind/公開由来が
対応したものだけを受理する。対応を持たない合成generatorへevaluatorが学習者対応を
後付けして公開しない。未知の対応はmissing reasonを持ち、空配列・値一致推定・
hidden gameへの黙った変更で埋めない。可視値からattackが推定する対応は別の許容能力である。

row出力は公開row token順へ、native_entity出力はQ=trueと別の人物target契約がある場合の
公開entity token順へ対応する。evaluator_reduceはrow出力を私有対応で評価者だけが集約する
別routeであり、hiddenでもactorへ人物対応を供給しない。targetや所属truthでreducerを選ばない。
現M04のrow_event、等group行loss、v1の値・signature・interval=Noneをこの権限変更から再解釈しない。
M09の私有frame・校正group・bootstrap copy IDも公開mappingへ昇格しない。
公開対応とIDの支持から実人物同一性・独立性・被覆率を確認済みと表示しない。

同じ四行tableに二つの人物対応を置いた静的fixture、四つの許可ごとの可視field、
fit/selection/calibration/confirmationの役割、欠落理由、出力の順序・同点・空群の別契約は
上記の可視性仕様に記す。現在のVisibleEpisodeはcaller-supplied query_idsのshapeを検査するだけで、
新pseudonym発行を実装していない。normal runnerのprivate query_idsはsource ID由来であり、
現workerがそのIDを受け取らない境界と将来の公開token設計を区別する。

将来の接続では全settingの情報予算をsource/依存lockと実artifactへ結び、mappingの同時順序変更・
opaque全単射改名・片側改変拒否・許可field以外のsentinel非露出を各backendで確認する。
既存callable、旧source/receipt/anchorの再開を維持し、新bytesは別runへ固定する。
このM07-W01は決定契約と静的照合であり、method接続や過去監査の再承認を行わない。
