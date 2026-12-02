# 列 role と game 別の可視権限 — I06-W01

この意思決定票は Zoo 独自の列権限 spec である。現行 API・計算・loader・payload を変更しない。
以下の profile は明示した新 adapter/version へ渡す設計であり、I06-W02 の実装完了や
method 接続承認を表さない。有限例は手作りで、Adult の個票・性能・人物独立性を示さない。
実 source の owner 根拠がない profile は `owner_evidence_pending` のまま保持する。

## 1. 正本と決定の境界

共通の主張・入力権限は [study contracts](study_contracts.md)、包含・単位・件数可視性は
[game signatures](game_signatures.md) の正本を使う。この文書はその `game_signature` と
`input_authority` に渡す列 role/profile の意味を定め、第二の validator/schema を作らない。
同じ question の一次比較では split/membership/score 単位、列順、aggregation、weighting、
metric、件数公開、介入を固定する。違う権限の比較には別 profile/game/question ID を与え、
関係を記録する。公開 schema・task と、非公開の各行の値を分ける。

Package `WP-protocol_claim_registry-02` の順序は、この主体別表・単位の決定から始め、
次に fnlwgt feature と weight 採点を分ける。K05-W01 の family 教師の取得経路・descriptor・
oracle 群は別の担当 spec である。ここで family key の権限を追加しない。許可された教師のない
payload に family/source/owner state を渡すことは本 profile の許可に含まれない。
K05 が定める descriptor は許可された C/B 由来の統計という境界を引き継ぐ。oracle 群を
実測せず、常に優れる上限とも扱わない。汎用 spec の作成は実 owner 資料の取得待ちにしない。
新しい profile/mechanism は引き続き catalog に追加でき、未評価の理由と次条件を残す。

## 2. Role と権限の二つの軸

|role|意味|既定の扱い|
|---|---|---|
|`visible_feature`|当該 game/table の method が使うことを許された観測値|主体・table・stage の allowlist と列順を明示する|
|`hidden_target`|query ごとに予測又は識別したい正解|評価者の私有 truth に保持し attack 入力から分離する|
|`entity_key`|owner が同一 entity と宣言する照合キー|私有 identity 側。単位・namespace・scope は別に必要|
|`record_key`|宣言した完全 record 又は観測の対応キー|私有 identity 側。人物 ID や予測特徴とは自動で同一視しない|
|`survey_weight`|対象人口・取得設計に依存する集計重み|survey profile では evaluator-only の weight 側|

Role は意味、可視権限は `(actor, table, stage, column)` の契約である。列名や numeric/categorical
分類から ID/target/weight を推定しない。表に存在しない列を補完せず、全対象列に role と権限を
割り当てる。未分類列・矛盾する権限・不明な scope は profile 未確定とする。
同じ値・同じ列でも role 又は権限が変われば別 profile ID を付ける。
AIA の同名 target は query では hidden、許可された release/background では教師として可視、
という table 別の role 適用を持つ。hidden という語を使って合法な教師列まで削除しない。
公開 ID profile でもキーの同一性 role は維持し、可視 join の許可を明記する。

`generator` は許可された member/fit 表から release を作る主体、`attack` は release/query と
宣言済み background から推論する主体、`evaluator` は split/identity/truth/weight を管理して
採点する主体である。organizer による split と generator の特徴入力を混同しない。
公開された schema、target 名、known 列名、query の対応 slot は各値の公開許可とは別である。
opaque slot の存在を人物 ID の可視性又は匿名性保証へ変換しない。

## 3. Profile と主体別の表

記号は F=宣言した通常特徴、Y=予測対象、R=release、B=許可 background、Q=query、
D=generator の member/fit 表、K=raw entity/record key、W=survey weight である。
「なし」は当該 method の可視 feature/payload へ渡さない意味で、owner が私有管理をやめる意味ではない。
全 profile で calibration/confirmation truth は evaluator の私有領域に保持し、
confirmation の真値・所属を fit/selection 入力へ戻さない。以下は権限の設計例である。

|profile ID / game|generator に渡す列|attack に渡す列|evaluator の私有値・保持先|
|---|---|---|---|
|`record-mia-hidden-id-v1`|D の F|R/B/Q の F と公開 schema。B の有無も事前固定|membership label、record 対応、split、K を private truth/identity に保持|
|`entity-mia-hidden-id-mean-v1`|whole entity で割り当てた D の F。K はなし|R/B/Q の F。entity key は encoder に渡さず、row score を返す|entity key・包含 label・query 対応・group 集約を private truth/identity に保持|
|`aia-hidden-target-v1`|許可 D の F と Y。K はなし|R/B の許可 F と Y、Q は known F のみ。task の Y 名は公開|Q の Y、query membership、K、split を private truth/identity に保持|
|`adult-fnlwgt-feature-record-v1`|D の F に fnlwgt を含める|R/B/Q の同じ F に fnlwgt を含める|record MIA truth/identity。採点 weight は使わない|
|`survey-evaluator-weight-v1`|D の F。W/K はなし|R/B/Q の許可 F、又は Q の事前予測。W/K はなし|W と正解・対応を private weight/truth に保持。W は採点器だけへ渡す|
|`public-id-linkage-mia-v1`|公開許可のある D の F と ID|公開許可のある R/B/Q の F と ID。join を明示許可|membership truth と未公開 identity を private 管理。公開 ID 列と許可 scope を記録|

Public ID linkage は MIA の独立 profile である。hidden-ID MIA/AIA の例外スイッチにはしない。
本票の AIA profile は query target と group ID を可視 feature に入れない。
ID の可視連結を使った結果を ID 非公開 profile の性能へ移さない。ID の公開資料がなくても
hidden-ID profile の実人物適合性が証明されたことにはならない。
R/B が保持してよい教師 Y は各 source の許可範囲で明示する。query truth を R/B と呼び替えて
入力することは許可しない。group 境界を attack に公開する設計も新しい権限/game として記録する。

### 単位・包含・採点

|profile|membership の対象|split 単位|score 単位・分母|hidden label の管理|
|---|---|---|---|---|
|record MIA / fnlwgt feature|宣言した正規化完全 record の D への包含|完全 record。人物非交差は未確認|一 query record 一 score、unweighted metric の対象 n を明示|evaluator の membership truth|
|entity MIA|同一宣言 entity の対象 row 集合全体の包含|entity 全体。同一 key を partition 横断させない|row score の entity 内 mean を先に固定、entity 一票。entity 数 g と row 数 n を併記|evaluator の query-group 対応と同一 group 内で一定の membership truth|
|AIA|推定対象は Q の Y。membership label を教師にしない|元の包含 game が record/entity のどちらかも明示|record 版は n。group 版を使うなら別 ID と equal-group 集約を固定|evaluator の Q target truth。合法 B/R の教師とは別|
|survey 評価|人口重み付き誤差/正答の対象。MIA 包含とは別 field|owner が設計単位/cluster を提示するまで未確定|weighted score の分母 Wtotal=sum(weights)、raw support n も必須|evaluator-only weight/target 対応|
|公開 ID linkage MIA|公開 ID の宣言 scope で定めた record 又は entity|record/entity を owner 資料に基づき明示|対応する score 単位と support。ID join 自体は独立性を示さない|evaluator の membership truth|

Entity の一部 row だけを D に入れる介入は上表の whole-entity game とは異なる。
均等な row 平均と均等な entity 平均を混合しない。異なる entity の同値 row はそのまま別の
観測として保持し、値の一致で entity を統合しない。ID 再採番のみで hidden-ID feature/score が
変わる設計は本票の権限に適合しない、という将来 I06-W02 の検証条件を残す。
cluster の identity 宣言と統計的独立性は別であり、entity/record 数だけから人口区間を作らない。

## 4. Adult 原資料と現在実装の対照

原資料は [UCI Adult](https://archive.ics.uci.edu/dataset/2/adult)、DOI `10.24432/C5XW20`。
取得済み PR-A05 取得票（親ワークスペース資料、未同梱: `../../../manifests/pwscup2026/paper_external_adult_asset_20261007.json`）
と [Q02 Adult card](datasets/adult.md) を参照する。今回新規 download・個票読取は行わず、
既存 ZIP の `adult.names` だけを意味照合した。取得票の元取得日と、本票の辞書閲覧日
2026-10-19 は別に記録する。原票の「閲覧2026-10-18」を今回の新規取得日とは書かない。

|実 artifact|byte length|SHA-256|
|---|---:|---|
|取得済み adult.zip|620237|`7537312dd56c2b98035880805ce99e68183a30ee468aa5329d6df0fbb3cc21bb`|
|ZIP member adult.names|5229|`c248284c0b5de30c9e1958d6cdd168a34a654758b620e68f46aefa83fc0a576a`|

辞書は 1996 文献を併記する付随 names で、独立した版番号・publisher 署名は確認していない。
URL の内容固定を仮定せず取得 byte hash を識別子にする。権利の記録は既存取得票を保持し、
hash 一致を利用権限・本人同一性の認証とは扱わない。辞書 bytes は私有証跡に保存する。

|原 names の symbol/節|原資料に記された意味|現在 Zoo / 本票との相違|
|---|---|---|
|予測 task と class 宣言|年収 50K の二値分類。class は二つ|income を含む完全 record MIA、known 列だけの AIA は独自 game。元の分類 accuracy は転用しない|
|`Conversion of original data`|所得の二値化、U.S. 表記変更、未知値の ? 化、MLC++ による data/test 生成を列挙|Zoo の CSV dialect、末尾 period 除去、完全 record dedup/projection は別の変換。原資料の記述と同一 pipeline とはしない|
|`Description of fnlwgt (final weight)`|CPS の人口集計に対する重み。州別や人口属性に基づく調整と州内という但し書きを記す|現 ADULT_SCHEMA は fnlwgt を numeric feature に含め、score weight としては使わない。重みの類似は person key の意味ではない|
|連続/カテゴリ属性一覧|14 説明属性と所得 class。fnlwgt は連続属性として列挙|Zoo は所得を含む15列を分類する。ハイフン名を固定 underscore 名に対応。可視権限は元辞書から自動決定しない|

原資料の元分類 task・weight 説明は MIA/AIA の generator/attack 権限を付与しない。
Adult は安定した person/household ID の資料がなく、Zoo の完全 record SHA は人物 ID ではない。
fnlwgt が同じ又は近いことから同一人物を作らない。元 split は同一 corpus 内の区分であり、
未知人口の独立 draw 又は survey 代表性を示さない。
`adult-fnlwgt-feature-record-v1` と `survey-evaluator-weight-v1` は分離する。前者の fnlwgt は
通常 feature、後者に採点 weight を接続するには対象人口・標本設計・変換後の weight 意味・
公開権限・必要な cluster/replicate weight 等の根拠が別途必要で、現時点では未確定である。
単に fnlwgt を特徴から外す操作だけで人口推定の妥当性を認定しない。

### 現 source の静的読取

以下の symbol を source hash 付きの私有レビューへ固定した。import/fit はしていない。

|実 source|照合 symbol と意味|本票が追加する決定|
|---|---|---|
|`contracts.py`|TableSchema は columns/numeric/categorical の3 field、AttributeTask は target/known を分離|意味 role と主体権限を外側の明示 profile にする。既存3 field を拡張したとは扱わない|
|`datasets.py`|ADULT_SCHEMA/load_adult、record_hashes、load_grouped_csv|fnlwgt/income を含む完全 record と person を分け、group key の外置き・partition 横断拒否を保持|
|`methods/aia/tabular/point.py` / `attribute.py`|既知列の前処理、許可 reference target による予測、query target の非入力|合法な教師 target と query truth の役割を維持。前処理・tie・fallback を変更しない|
|`runner.py`|prepare の query schema と private truth targets/query_groups、predict の payload|query target/group identity を可視特徴へ追加しない。既存 guard を置換しない|
|`groups.py`|validate_groups、membership_inputs、attribute_metrics|宣言 group と実人物を分け、mean/max のうち本 entity 例は mean を固定。equal-group と equal-record を区別|

現 source の hash は I06 原票 current_evidence の過去 hash と同じとは限らない。今回読み取った
bytes の hash と symbol を新レビューに保存する。静的な対応の確認は旧監査の再承認ではない。
I06-W02 が実装されるまでは本票の allowlist 拒否が現 runner に追加済みとは表示しない。

## 5. 手作り有限例と分母

以下は確定済み score/正答ベクトルの算術であり、model の予測実験ではない。

1. **列可視例**: raw 列を `(x, y, entity_id, record_id, w)` とする。AIA の D/R/B は
   許可 `(x,y)`、Q は `(x)` だけ。evaluator が Q の y/entity_id/record_id/w を私有管理する。
   Q の y 又は entity_id を attack feature に足す、survey profile の w を attack feature に足す、
   hidden-ID profile の record_id を足す場合は profile 違反。公開 ID MIA は別 ID と許可を要する。
2. **重み**: 正答 c=(1,0,1)、w=(1,3,0) なら n=3、positive-weight support=2、
   Wtotal=4、weighted correct numerator=1、weighted accuracy=1/4。
   unweighted correct=2、accuracy=2/3。重みを10倍しても accuracy=1/4、Wtotal=40、n=3。
   raw support n は評価対象 row 数で、zero-weight row も含む。n を sum(weights) と呼ばない。
3. **空と不正**: n=0 なら empty support。n>0 かつ sum(weights)=0 なら weighted score は
   undefined/no_weight_support と記録し、0 や完全正答で補完しない。負/非有限 weight は不正。
   この規則は point score の算術だけで、SE・人口 confidence interval・独立性保証を作らない。
4. **entity MIA**: 宣言 entity A の row score は (1/4,3/4)、B は (1/4)。A member=1、
   B member=0 とする。mean 集約は (1/2,1/4)。threshold=1/2、以上を member とするなら
   entity 正答は2/2=1。row ごとの同じ threshold では正答2/3。違う score 単位を混合しない。
5. **AIA equal-group**: A の正答は (1,0)、B は (1)。record 平均は2/3、
   equal-group 平均は ((1/2)+1)/2=3/4。support は g=2 と n=3 を両記する。
   hidden target を attack へ渡した例ではなく、採点者が保持する手作り正答である。
6. **再採番の仕様例**: hidden-ID AIA の entity_id を A→Z、B→W と一対一に変えても、
   Q の可視列 `(x)` と上記採点値は同じであるべき。公開 ID の join に用いる対応が変わる場合は
   その join 規則も別途固定する。ここでは現 runtime の非干渉を実行検証したとはしない。

## 6. 未確定 profile と owner へ必要な証拠

|項目|現在の状態|次の確認条件|
|---|---|---|
|実データの ID 同一性|`owner_evidence_pending`。列名・hash・同値 row では人物と認定できない|owner が entity/record/visit/household の単位、namespace、有効期間、scope を提示|
|採番と再採番|`owner_evidence_pending`|安定/一時 ID、再利用、partition 間対応、正規化、crosswalk、衝突・欠損の意味を提示|
|同一 entity の包含と split|`owner_evidence_pending`|全対象 row の範囲、時刻・event の扱い、split 横断なしの根拠、除外/欠損/重複規則を提示|
|weight の意味|`owner_evidence_pending`。Adult names は説明根拠で、当該変換表の標本設計証明ではない|対象人口、抽出/非応答/校正、正規化、zero/負値、変換/dedup 後の扱い、cluster/replicate 情報を提示|
|主体ごとの公開権限|`owner_evidence_pending`|列・table・stage・recipient・目的、公開 ID の照合範囲、background/target/weight の利用許可を実資料で提示|
|独立単位と保証|`unknown`。seed/ID/row 数から推測しない|独立 cluster/人口 draw の根拠又は保証の仮定・証明を別 evidence に登録|

資料取得後は source artifact の取得版/hash、owner の権限根拠、role/allowlist、game/profile ID、
split/membership/score 単位、count visibility、truth/identity/weight の保持者、使用 stage、
公開出力の範囲を一つの新しい契約へ結ぶ。資料が足りない実 profile を承認済みへ変更しない。
未取得 profile は reason/next condition と共に catalog に残し、他の spec・候補の作成は進める。

## 7. 互換性と後続実装の受渡し

旧 TableSchema/Adapter の引数・通常計算・source guard は保持する。凍結 run、checkpoint、
receipt、plan.lock、source snapshot は書換えず、旧 hash の再開には旧 source/adapter を使う。
新 profile の接続は新 adapter/version・新 run・新 plan anchor とし、v1 state を自動変換しない。
後続 I06-W02 は全列分類/主体 allowlist、hidden 列混入の拒否、ID 再採番、whole-entity split、
合法 R/B target の保持、plan/receipt game ID を実装・検証する。survey-weight metric 本体は
別 implementation 単位である。この票の完成から実 payload 拒否・学習・性能・形式 privacy の
証拠を作らない。計算又は入力意味が変わる時は実 bytes と全設定を新たに静的照合し、
数値/backend/lifecycle/interface の未解決点を動的監査してから当該接続を承認する。
