# 隣接識別gameとDP claimの契約

2026-10-18、`dp-audit-v1` の研究仕様（P01-W01）。この文書はgame・入力権限・
claimを定義する。DPProtocol/NeighborPairの検証器はP01-W02、反復実行と統計的下界は
後続workで追加する。通常runner、generalization、AIAの設定や回答を変更しない。
文献の閲覧・仕様の受入と、個別methodの原著監査・接続承認は別である。

## 一次資料と対応

2026-10-18に以下のPDFそのものを取得し、版と全bytesのSHA-256を固定した。
以下の定義・式は要約し、Zooのfieldや実験例は本仕様独自の対応として記す。

|資料・固定版|確認箇所|原典の内容と本仕様での対応|
|---|---|---|
|[Dwork–Roth, 2014](https://www.cis.upenn.edu/~aaroth/Papers/privacybook.pdf), DOI 10.1561/0400000042|§2.3 Definition 2.4、本文17–18頁|histogramのL1差が1以下の隣接対、全可測event、機構の乱数についてのDP不等式。`adjacency`、`privacy_unit`、公開transcriptと確率の対象を明示する。|
|同書|Proposition 2.1、本文19頁|私有入力を追加参照しない後処理。公開済み出力と固定補助情報だけの攻撃を対応させる。|
|同書|Theorem 2.2、本文20頁|純粋DPのgroup保証と隣接経路長。replaceとadd/removeの距離や人物の全寄与を区別する。|
|[Dong–Roth–Su, arXiv:1905.02383v3](https://arxiv.org/pdf/1905.02383v3), 2019-05-30版|§2.1 Definition 2.1/2.3、本文5–6頁|二仮説のtype I/II errorとtrade-off。固定D0/D1と出力分布P0/P1を対応させる。|
|同論文v3|式(5)、Proposition 2.5、本文7–8頁|両方向のDPとerror境界の対応。単一ROC点やAUROCをDP保証そのものへ読み替えない。|

- DR2014 PDF: 2,130,940 bytes、SHA-256 `599bb0add9a0ec7bf85a6561dbc7619f45403892a19084eb1fe622352ef91ef7`。
- GDP2019v3 PDF: 1,480,365 bytes、SHA-256 `e14c6e526a925687f31d2c0553a7797d150d842fea651ec8028929c0048f39da`。

DRのhistogram add/remove隣接と、ここで別に宣言する固定サイズreplace隣接を混同しない。
GDPの結果を用いるときも、入力対がどの隣接関係に属するかを先に確定する。

## 固定ペア、保護unit、全寄与

ownerは私有側で固定したmultiset `Dbase` と保護unitの全寄与を保持する。
行の値が等しくても異なる所有unitの行を削除したことにはしない。重複の多重度も保持する。
人物・世帯の所有関係は宣言IDの整合と実世界の対応来歴を分け、不明なら不明とする。
単なるrecord ID非交差や異なるdataset名は、人物単位の隣接性の証拠にしない。

|例|D0、D1|隣接関係と経路長|
|---|---|---|
|行add/remove|`D0=Dbase`, `D1=Dbase ⊎ {x}`。例: `Dbase=[a,a,b]`, `x=c`|行add/removeで1辺。`⊎`は多重集合の追加であり、既存と同じ値のxも1件増える。|
|一行replace|`D0=Dbase ⊎ {x0}`, `D1=Dbase ⊎ {x1}`, `x0 != x1`|宣言した行replaceでは1辺。DRの行add/removeではx0削除→x1追加の2辺。|
|人物add/remove|`D0=Dbase`, `D1=Dbase ⊎ records(u)`|人物隣接を保証する機構なら1辺。uのr行を行単位で扱うとr辺。全寄与を含める。|
|人物replace|`D0=Dbase ⊎ records(u0)`, `D1=Dbase ⊎ records(u1)`|一人物の交換を隣接とする宣言なら1辺。行add/removeでは通常r0+r1辺。所有scopeを事前に固定する。|

同値の行multisetに戻る退化対の実距離は0である。人物の行を一部だけ交換した対から
人物全寄与の保証を報告しない。可変寄与数や重複所属があるときは全寄与の範囲と経路を
ownerが示す。行DPのepsilonを人物DPのepsilonとしてそのまま転記しない。
近似DPのdeltaも隣接経路に応じた検討が必要であり、epsilonだけの倍率変更で済ませない。

## 公開transcriptと固定補助情報

仮説は `H0: D=D0`、`H1: D=D1` とし、ownerだけが仮説の真値を扱う。
公開transcript `T=M(D;R)` は攻撃者に見える全出力を宣言する。release以外に公開する
trained state、選択済み設定、停止判断、失敗通知やdata依存logも公開されるなら含める。
非公開の学習state、所有ID、仮説label、非公開RNG stateはowner側artifactに留める。
保存hashの検査と、そのstateの私有性や真正性の保証は異なる。

同じschema、query、背景B、公開前処理state、公開hyperparameterを両仮説へ与えるのが
この固定ペア実験のcouplingである。値・列・順序・versionとhashを固定し、targetの全寄与を
これらの固定入力へ隠して追加しない。私有Dから前処理や背景を作って公開するなら、それも
含むjoint機構の保証を検討する。個別のreleaseだけの保証をjoint出力へ移さない。

この実験上の固定はDP定義の任意補助知識に対する保護を弱める条件ではない。
攻撃者が標的xの値を既に知ること自体は、所属を識別するDP gameと両立する。
固定した公開補助情報を使う後処理と、仮説ごとに新たな私有情報を公開する処理を区別する。
後者にはその情報を含む保証が必要である。

同一fitからのk回samplingとk回のrefitは、公開される全releaseをjoint transcriptとして
指定する。追加samplingの回数だけで追加privacy費用が0だとは判断しない。逆に、DPで
公開可能なfit済みstateのみからのsamplingはそのstateの後処理になり得る。実機構の
fit/sample入力と保証scopeに照合する。設定探索や選択が私有Dを参照する場合も同様である。

## 乱数、検定、推定対象

DP不等式の確率は固定D0/D1に対する機構Mの乱数Rについて取る。corpusを再抽出して
性能を平均する確率とは異なる。seedは再現用の来歴であり、固定seedの一実現から全乱数の
保証は導けない。乱数やseedを攻撃者へ公開する設計なら、その公開もtranscriptに含める。
両側の乱数を対応させる実験では、各側の周辺分布が宣言したMと一致することを確認し、
対応反復を独立二標本の二項試行と仮定しない。

公開transcriptと許可された固定入力だけから事前に確定した検定φがH1を選ぶとする。
`α=P0(φ=1)` はFPR、`β=P1(φ=0)` はFNR、`1−β` はTPRである。
GDP v3式(5)の対応は次で、全隣接対と両方向に対する保証を扱う。

```text
T(P0,P1)(α) = inf{βφ : αφ <= α}
f_(epsilon,delta)(α)
  = max(0, 1-delta-exp(epsilon)*α,
           exp(-epsilon)*(1-delta-α))
```

DPなら各検定のerror対がこの境界を満たす。有限反復で観測したFPR/TPRには推定誤差があり、
点推定をこの式へ代入して違反を確定しない。下界の統計手順、固定delta、校正/確認の分離、
多重比較は後続workで別に実装する。特定の対・特定の検定に対する反証的な下界と、
全隣接対に対する機構のDP上界・保証を区別する。識別に成功しないこともDP保証の証明ではない。

## claim対応と不適合例

|game / 入力|記録できるclaim|この仕様で必要な追加条件|
|---|---|---|
|通常のrow MIA|宣言したmember/nonmemberと公開releaseに対する識別性能|そのまま固定隣接D0/D1の反復とは見なさない。DP下界には別の固定ペアと機構反復が必要。|
|[AIA包含対応](aia_pairing.md)|同じ標的・queryと置換介入に対応した属性予測差|属性差から所属検定やDP下界を自動生成しない。隣接操作・全寄与・公開出力を別に検証する。|
|corpus識別|指定corpusまたは抽出分布の識別性能|複数unitが変わる対から一人物のepsilon下界を報告しない。|
|固定隣接DP監査|指定unit・adjacency・joint transcript・機構乱数に対する検定結果|完全なペア検証と、適切な反復・確認・統計手順を束縛する。|
|queryに `membership_label=h` を含める|仮説labelを既に渡した不適合な検定入力|検定器がhを読むならMの出力だけの後処理ではない。MのDP違反の証拠へ換算しない。|
|`B0=D0`, `B1=D1` のraw背景を渡す|背景自体が仮説を公開する不適合例|背景を含むjoint機構としての保証なしに、release単体のDPを検定しない。|

queryの列名がlabelであることだけを不適合理由にはしない。例えば既知標的のクラス属性が
同じ値で両側へ公開される場合と、所属・仮説の真値を渡す場合は異なる。
不適合例のartifactと理由を保存し、通常の経験的研究gameや方式catalogの記録は保持する。

## 後続schemaへ渡す所有境界

`dp-audit-v1` は `game_id`、`privacy_unit`、`adjacency`、保護対象の全寄与scope、
固定DbaseとD0/D1のowner参照、公開state/背景/query/schemaの参照、joint release定義、
RNG契約、event/検定のrole、claimとunknown理由を明示する。
実際のペア表現 `dp-pair-v1` の厳密field集合とmultiset検証はP01-W02で定義・実装する。
ownerは値と所有対応を検証し、attack payloadへ私有source ID・仮説label・truthを足さない。
既存のrun、checkpoint、回答、監査hashを新しいschemaへ書き戻さない。

独立機構試行の成功数からのCP限界と固定deltaの二不等式反転は
[privacy audit bounds](privacy_audit_bounds.md)に定義する。
この数値kernelの受入と、ペア検証器・実機構workflowの接続監査は別である。

## dp-pair-v1のowner検証

`dp_contract.DPProtocol`は`dp-audit-v1`、`NeighborPair`は`dp-pair-v1`を読む。
厳密field集合はそれぞれ次のとおりで、nested fieldも検証する。

```text
DPProtocol: schema_version, game_id, privacy_unit, adjacency,
  protected_source_scope, public_inputs, joint_transcript, rng_contract,
  event, claim, bindings
NeighborPair: schema_version, protocol_sha256, owner_inputs,
  target_units, contribution_refs
```

callerのfinite native JSONをcanonical bytesへcaptureして、その同じsnapshotを検証・保存する。
`as_dict()`は独立したコピーを返す。未確認unit種別はstrip/casefold後に拒否するが、
raw source/unit IDはexact文字列として扱う。NULを含む参照pathも構造化診断で拒否する。

`validate_neighbor_pair(...,owner_root=...,binding_verifiers=...)`は実bytesのhash/長さと
schemaを確認し、`owner_inputs.Dbase/D0/D1`を保護source universeと照合する。
`dp-owner-table-v1`のfieldは`schema_version,schema,records,occurrence_ids,unit_ids`。
同値行にも別occurrenceを付け、Dbaseと旧/新targetの全寄与をIDとmultisetの両方で検証する。
通常loaderのdedupから元の多重度を推測しない。add/remove、全単位置換、可変寄与数を扱い、
余分なunit変更や部分寄与を拒否する。同じ可視multisetへ戻る対は距離0として残す。

schema/background/query/preprocessing_state/hyperparametersの公開参照bytesと値を両側で
一致させる。`attack_payload(release)`は宣言した完全な公開transcriptと固定公開入力を
新規構築し、owner metadataからsource/unit ID、target対応、仮説labelやtruthを加えない。
公開transcript、provider票、返却診断にもcapture規則を適用し、検証後のcaller変更を混入させない。
この処理は機構・攻撃を実行せず、並行transactionやowner真正性を認証しない。

trusted owner hookは`(actual_provider_artifact,binding,owner_context)`を受け、
`dp-provider-validation-v1`の票を返す。coreはartifact/source hashと
`owner_binding_sha256`を検査し、protocol/pairと実owner参照・全寄与scopeへ束縛する。
Q08は実`validate_provenance(...,roots=...,loaded_csv=...)`へ実CSV bytesを渡し、
別のowner表との対応はprivate row-mapと実値/occurrence/unit/全寄与の照合で確認する。
M03-W02は文書票の内容確認で、存在しないproduction validatorを仮装しない。

provider票の確認完了と保護unit scopeの確認は`provider_validation_complete`と
`owner_unit_scope_confirmed`で分ける。機構実行前に`require_execution_ready()`で両方を要求し、
未知のperson/group対応からreadyにしない。合成fixtureのscope確認でも人物真正性はunknownを保つ。
このZoo独自validatorは原典の隣接domain/公開入力定義へのadaptationであり、
実人物の認証、機構再現、独立試行、DP上界や下界を生成しない。
