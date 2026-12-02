# 条件付き校正v2の権限とscope（C04-W01）

本書と workspace 正本 `manifests/pwscup2026/zoo_study_protocols/calibration_protocol_v2.spec.json` はZoo独自の決定仕様である。
配布物には[人向けの所在案内](../examples/calibration_protocol_v2.spec.md)を置く。完全な機械研究台帳は配布project外に保持し、実行可能なexample設定ではない。
package内の実行設定はこのworkspace台帳を開かず、package単独で利用できる。
将来の明示 `shadow-zoo-generalization-v2` に渡す校正契約を定め、現在のrunnerへ接続しない。
新規 `calibration_protocol.py` の一つの正本実装はC04-W02、保証付きpolicyの計算・原典/原実装監査は
C06の別unitで行う。本作業でv2が実行可能、原著再現済み、実人口で性能検証済みとは主張しない。

## 版とfieldの責任

spec自体は `zoo-calibration-protocol-v2-spec-v1`、将来の校正blockは
`shadow-zoo-calibration-protocol-v2` とする。runner v1のschema/field集合・通常scope・float threshold・
strict >・人口平均・区間・checkpoint/receipt/sealを変更しない。v1へblockを足して自動昇格せず、
旧source/lockで旧runを再開する。変更bytesは新run/plan、独立analysisへ進め、親hashを記録する。

校正blockのfield集合はspecの `calibration_block_fields` を正本とし、必須fieldの欠落や未知fieldを
将来実装では生成前に拒否する。scope、policy、routing、mixture、calibration_unit、aggregation、
unknown_group_action、permissions、assumptions、claim_scopeは独立fieldである。
target_fprは運用目標、tail_probabilityは統計的な失敗確率、confidence=1−tail_probabilityを意味する。
これらをDP epsilon/deltaと同じfieldへ格納しない。tail_probability/confidenceはempirical_higherや
conformal_orderの運用targetと混ぜず、該当しないpolicyではnullと理由を持つ。
このblockの仕様決定は、他のv2 runner root fieldや未実装backendの受理を約束しない。

## scopeは四つの異なるgame

校正stratum gと、複数recordをまとめるentity group unitは別概念である。
`visible_group` のgroupは可視特徴による条件stratumを指し、`calibration_unit=group` は
一つの人物/世帯等のscore集約unitを指す。split、membership、privacy、独立clusterとも区別する。

| scope | scope keyの許可された入力 | 閾値と未解決条件 |
| --- | --- | --- |
| global | 一つの固定global key。family/population/source IDは使わない | armごとに校正非member unitをpool。poolから個人/群の率を保証しない |
| family_known | ownerが公開を許可したrelease family metadata。実artifactとpermission scopeを固定 | 許可family×arm。評価者の私有family名を公開metadataへ自動変換しない。許可なしは生成前拒否 |
| visible_group | 許可済みquery列だけから作る事前固定predicateとtyped stratum key | stratum×arm。truth/ID由来の秘密predicate、未宣言routing列は生成前拒否 |
| release_probe | 当該releaseと独立B_cal probeを、同じB_fit/前処理で採点する将来game | C07のsource非交差・既知nonmember権限・代表性・独立probeとsource auditが未完。未実行理由をcatalogに保持し、背景自己probeで代用しない |

family_unknown_transferのv1はglobalであり、私有family/population/source IDを変えても未知familyの
routingを変えない。v2のfamily_knownをその設定に暗黙追加しない。family_knownの許可は評価者だけの
ID対応とは別資料であり、公開releaseに適用できるmetadataのauthority/revision/hashと利用scopeを要する。

visible predicateはspecに列挙するeq/in/and/or/not/is_missingの宣言ASTとする。
任意Python callableやevalは受けず、列名だけでなく各入力の可視性・来歴class・typed vocabularyを固定する。
membership label、確認truth、私有source/person/population/family IDを別名の列に入れても許可しない。
private IDのhash・rank・符号化等の派生にも元の権限制約を引き継ぎ、列名変更やhash化を公開許可にしない。
同じ列名のhashだけでその意味の真正性を証明せず、ownerの役割資料と未確認理由を保持する。
現在のrare truth maskは評価用で、校正routingへ渡さない。公開query predicateを使うなら独立に宣言・再計算する。
複数stratumを扱うpredicateは全許可domainを排他的なkeyへ写すことを要求し、重複/順序依存のfirst matchは採用しない。

## 単位、集約と母数

rowでは各非member rowが一つのscoreで、aggregationはidentityの明示spec hashを持つ。
groupではquery unit IDの対応、全rowのmembership一致、score aggregation mean/maxとrare any/allを固定し、
集約した非member unitのscoreを一つだけ閾値計算へ渡す。校正・確認で同じcalibration_unitと
aggregation spec/source hashを使い、meanで作った閾値をmaxへ再利用しない。
unit内のvisible stratum keyは全rowで一致を要し、不一致は停止する。異なるkeyを多数決で補わない。
別の公開summaryでstratumを決める案は別predicate/aggregation specとして監査してから追加できる。

n₀,gはstratum gの既知非member **校正unit** 数である。延べrow数、unique record数、entity unit数、
人口cluster数、query/release反復数を別fieldへ出す。宣言ID件数を実人物の認証や独立性証明にしない。
π_cal,gは校正unitの混合、π_target,gは対象非member lawの混合とし、値・unit・取得phase・根拠を別記する。
既知なら非負で和1、未知ならnull+unknown_reasonを持ち、校正の人数比を対象人口比へ推測しない。
member/nonmemberを含む可視query混合だけでは目標nonmember分布のπ_target,gを同定できない。
追加の許可情報と識別条件がなければ補完せず、C07の別仮説として未確認に残す。
確認truth開封後に求めた混合は説明用診断にだけ使い、閾値や方式選択へ戻さない。
同じunit、同じ分割を持つlawではp_pool=Σ_g π_target,g p_gである。pool閾値はpool scoreから作り、
群閾値の平均や群FPRの単純平均へ置換しない。

### 二つの有限反例

共通stratumの混合99/100とFPR0、rare stratumの混合1/100とFPR1なら、
p_pool=(99/100)×0+(1/100)×1=1/100である。全体.01はrare1と両立する。
これは宣言した有限lawの算術であり、実人口での群保証/母FPR達成の測定ではない。

100行unit一つと1行unit九つを作り、各unitにscore1を一つだけ置き、残りを0とする。
固定閾値.5のstrict >では行FPR=10/109。max集約では全10unitが陽性でgroup FPR=1、
mean集約では大unitが.01、九つが1なのでgroup FPR=9/10である。
校正もgroup unitなら渡すscore長は109ではなく10。row/group、mean/maxを同じFPRと呼ばない。
score=.5は陰性であり、同値を≥で数え直さない。この作業のFraction手計算はspy/runner実行ではなく、
M06の実装回帰・seal検証を完了した証拠にはしない。

## policyとclaimを分離する

| policy | 候補claim_scope | 仮定と現在の状態 |
| --- | --- | --- |
| empirical_higher | empirical_fixed_threshold_diagnostic | 既存higherとstrict >。経験校正率/確認率を記述するだけで、target_fprを移送先母FPR上限としない |
| np_order | class0_exceedance_probability | 将来の固定score・独立class0 unit等の仮定と原典/原実装review後に、Pr_calibration(p₀>target_fpr)≤tail_probabilityという種類のclaimを検討する。現時点not_established |
| conformal_order | marginal_nonmember_probability | 将来のcalibration/new非member scoreの交換可能性等と原典/原実装review後に、Pr_calibration,new(score>t)≤target_fprという種類のclaimを検討する。個別stratumの固定t条件付き母率上限とは別。現時点not_established |

後二つの式は候補claimの型を区別する記号であり、この文書による理論適用の承認ではない。
候補claimの型の文脈だけを[Tong/Feng/Li出版版 Proposition1](https://pmc.ncbi.nlm.nih.gov/articles/PMC5804623/)と
[Angelopoulos/Bates arXiv:2107.07511v6 §1.1/§4.1](https://arxiv.org/html/2107.07511v6)へ照合し、
取得bytesのhashを静的reviewへ結ぶ。原実装は今回取得せず、MIA/groupへの適用・順位/tie/endpoint、
no-positive/支持不足とbackend数値の検証はC06へ残す。
全policyでscore尺度・向き・unit・aggregation・同点・source/fit state・population/stratum scopeを固定する。
一つのscopeのtail_probabilityを、複数stratum/arm/探索選択の同時成功確率へ読み替えない。
同時主張には別の事前割当・補正と適用根拠が必要であり、本決定で認定しない。
np_order/conformal_orderを選んでも、未確認独立性・交換可能性・適切なfit分離・対象law対応・群支持の
不足をknownへ変えない。各assumptionにstate/authority/revision/証跡hash/unknown_reasonを持たせる。
宣言だけのknownを物理的な独立性の計測と同一視しない。

個人/群FPR、pool FPR、固定release条件付き区間、人口間区間、閾値推定/校正取得誤差を別namespaceにする。
0FPを母率0と呼ばず、独立試行の根拠がない延べqueryへ二項上限を付けない。
V07の低FPR文献版照合、支持目標と上側区間幅、校正人口再抽出→閾値再計算→別確認人口再抽出は
別研究protocolで扱う。本書は文献台帳更新や新しい区間を実装・実行せず、共通scope語彙を渡す。
[C01の三項分解](calibration_contract.md)と[再取得分析](calibration_transfer_study.md)の
固定校正/再取得analysis ID、fit/sample/人口shiftの未同定を保持する。

## 未知群、空支持とfallback

未宣言predicate/permissionやunauthorized keyという不正設定と、既に許可されたpredicateが返す
未校正の合法値というunknown観測を区別する。後者だけを予約unknown keyとして扱い、
新しいstratum設定やthresholdを確認後に足さない。

unknown_group_actionの既定はstop。未知の許可stratum key、校正support0、未推定thresholdは
数値0や「FPR0」に置換せず、reasonを持つ未推定結果として停止する。
事前にunknown_group_action=global_fallbackを明示許可したfamily_known/visible_groupだけは、
許可済みglobal poolに同じarm/policy/score尺度/unit/aggregationの閾値があることを検証して使える。
結果はfallback_used=true、requested_scope、effective_scope=global、fallback_reason、参照thresholdを保持し、
群条件付きclaimはnot_establishedにする。全体のclaimも元の仮定statusから自動認定しない。

fallbackは未知/空支持の許可keyに対するroutingの選択だけである。秘密predicate、公開許可なし、
seal改変、aggregation不一致、未実装policy、足りないNP順位、未取得release_probeを
別算法やempirical_higherへ置換して通す機能ではない。この場合は停止し、本来の理由を残す。
判定順は権限・seal・unit/aggregation・policy/probe利用条件を先に検証し、その後にrouting支持を判定する。
宣言済みstratumのn₀,g=0では、そのstratumのNP順位計算を行わずstatus=not_evaluated_zero_supportとする。
このrouting支持欠測だけは、明示global_fallbackと同policyの有効global閾値があればfallbackできる。
n₀,g>0でNP順位計算後にinsufficient_supportとなった場合はpolicy failureとして停止し、fallbackしない。
global側NPも順位不足なら停止する。空支持をNP順位計算の失敗へ二重分類せず、この優先順位をcaseへ固定する。
全体poolにも支持がなければ停止する。global自身のfallbackと、probe未実装時のglobal代用は宣言しない。
カタログは残し、実際の不足資料・権限・実装と次の実行条件を表示する。

## roleと封印順序

fit/selectionは許可された開発labelで攻撃/群定義等を固定する。確認labelを群発見や特徴選択へ戻さない。
攻撃callableへ渡すのはrelease/background/query/schema/固定feature名と許可された開発labelであり、
world/family/population/source ID、校正/確認truthを渡さない。family_knownの公開metadataは
評価者routingへ限定し、攻撃modelへ新たに入力するなら別の可視gameとして明示する。

将来v2は全arm/worldのprediction coverage・plan・receipt・実leaf hashを検証してから、
calibration roleの既知非memberを示すtruthだけを閾値算出に使う。
policy/scope/unit/aggregation/predicate/permission/source hashをthreshold sealへ結び、全predictionと
全threshold sealを検証後にconfirmation/evaluation truthをscore段階だけで開く。
未許可truth、欠落/改変seal、query順やkeyの不整合を停止し、確認truthで閾値を再取得しない。
sealは内容と来歴の検証で、信頼する同一processからのOS隔離を新たに主張しない。
固定sourceの旧sealへ新bytesを当てず、再校正は新analysis/新threshold sealへ進める。

## 静的settingと実装への引継ぎ

specは4scope、3policy、rowとgroup mean/max×rare any/allの5unit profile、4armを登録する。
unknown actionはglobal/release_probeでstop、family_known/visible_groupでstop又は明示global_fallbackとし、
360の宣言profileを個別ID・parameter・source-context hashへ結ぶ。これは将来catalogの上限ではない。
全profileのruntime_connected=false、保証status=not_establishedを保持し、release_probeと保証付きpolicyは
実際の不足と次条件を記す。現在の145module snapshotを根拠とし、今後の151moduleや変更bytesへ監査を流用しない。

本作業はspec上でtruth/IDの別名混入、秘密列、family permissionなし、未宣言key、空支持、
既定stop/明示fallback、group unit不一致、policy代替、seal開封順を机上照合する。
既存generalization/runner/groups/tabularのsymbol、既存truth/routing/cluster検査名とlock/pinsをhashで固定する。
方法import、fit/sample、test suite、buildや実データ研究を実行しない。
C04-W02は本仕様から一つのrouting正本へ接続し、原典・原実装と実際の全settingを変更sourceへ
再レビューした後、未解決の数値/backend/lifecycle/interfaceを必要な動的auditで確定する。
protocol_claim_registryへの共通ID連携は非blockingの調整として残し、本書でregistry実装を捏造しない。
