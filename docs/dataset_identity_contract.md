# Dataset identity と段階別の除去契約

I07-W01 の決定版 `zoo-dataset-identity-contract-20261019-v1`。
同値規約の正本は [Q07-W01 の決定](datasets/identity_policies.md) と、その既存計算正本
[`record_identity.py`](../src/shadow_zoo/record_identity.py) である。
[`dataset_identity.py`](../src/shadow_zoo/dataset_identity.py) は保持位置・除去対応を作る
既存 view であり、本記録は別の hash primitive を定義しない。原仕様は
I07-W01（親ワークスペース資料、未同梱: `../../../docs/pwscup2026/plans/zoo_work_planning_20261018/I.md`） と
統合契約 WP-dataset_identity-01（親ワークスペース資料、未同梱: `../../../docs/pwscup2026/plans/zoo_work_planning_20261018/integration_data.md`）。
Zoo 固有の入力・推定対象の決定であり、外部論文の再現又は新 method 接続の承認ではない。

## 1. 同一性の対象と owner の根拠

|対象|同値を決める対象と owner が残す根拠|推論できないこと|
|---|---|---|
|原 bytes / artifact reference|実際に読んだ file/member の SHA-256・長さ、取得版、参照 root、読取 options と来歴。path の一致と bytes の一致も分ける。|別 bytes が同じ意味値を持たない、又は同じ bytes が独立取得であるとは言えない。|
|完全な正規化 record|schema 列順、型・値、policy、正規化段階と identity scope。同一 domain の canonical bytes の一致。|同じ人物・受診・世帯・施設又は独立観測であるとは言えない。|
|entity / event|level、issuer、namespace、有効期間、canonicalization の版、owner の crosswalk・発行/移動/再利用資料。|値一致、同名 ID、非交差の宣言 ID だけでは真正な同定や独立性を確定できない。|
|符号化 vector|fit role、固定前処理 state/reference hash、使用列と変換段階。座標の完全一致は診断。|射影・丸め・未知 bin が一致しても完全 record、人物、membership label は同一にならない。|

owner は用途ごとに次のカードを私有 custody へ記録する。ここでの項目名は文書上の記録項目であり、
既存 adapter に未定義の JSON field を追加して受理させる指示ではない。

|項目|必須の記述と unknown の扱い|
|---|---|
|dataset mode / estimand|`unique-complete-record`、`same-group-complete-record`、又は別契約の occurrence/owner-multiset を区別する。raw 頻度を保持する game と値を一意化する game を混同しない。現 loader の mode は §3 に記す。|
|corpus|取得元・版・権利・artifact hash、対象期間/母集団、source の関係、正規化 recipe を owner 資料へ結ぶ。同じ corpus の別ファイル・別名・再分割を独立収集 corpus と数えない。未取得の出典・独立性は理由付き unknown。|
|draw|どの固定 corpus 又は law から何をどう抽出したか、draw/episode ID、source/role/元位置、抽出 seed・置換有無・要求/実行数を記す。seed 違いは law や独立収集 corpus の証拠ではない。draw 間の実体重複は別に調べる。|
|hierarchy / scope|record/person/household/facility の level、親関係、namespace、期間と split/membership/score/privacy/独立 cluster 単位を別に記す。owner 資料と対応の有無を level 別に記録し、unknown を件数0や verified へ変換しない。|

現 `DatasetBundle` は partitions/source_ids/custody と任意の group roster を持つ。
`HierarchicalDatasetBundle` / `GroupProtocolV2` は明示された別入口であり、旧 bundle へ階層を
推定追加しない。構造 validator は長さ・木・親矛盾・証拠参照の形を検査しても、資料の真実性を
認証しない。[実体 ID custody](group_identity_custody.md) の `unknown` / `declared` /
`verified_within_scope` と、実装の `evidence_state="verified"` の形状検査を同一視しない。
同じ値の別人物はあり、同じ人物の異値 record もある。別 issuer の同じ ID の対応が不明なら
`unknown_entity_correspondence` を保持する。資料がないことは不一致の証明ではない。

## 2. 明示する identity mode と既存正本への対応

|I07 の名称|既存正本への対応|用途と境界|
|---|---|---|
|`legacy_json_record_v1`|Q07 の記録名 `legacy-json-v1`、`datasets.record_hashes`|従来の完全 record 値 JSON。既存関数に mode 引数や prefix があるという意味ではない。|
|`semantic_record_v2`|Q07 の `numeric-rational-v2`、`RecordIdentityPolicy` と `canonical_record_bytes`|明示 opt-in の完全 record 値規約。同じ schema/policy/identity_scope の中で比較する。|
|entity + complete record|従来 grouped key 又は既存 `deduplicate_v2` の明示 group roster/scope|entity の宣言キーと完全 record の積。同値の別 entity を残す。真正な entity 同定は別資料。|
|encoded-vector equality|既存 preprocessor の出力についての診断|identity mode を暗黙選択する入口ではなく、query 除去にも使わない。|

legacy は schema 順の各行を `itertuples(index=False, name=None)` で取り、`list` を
`json.dumps(ensure_ascii=False, separators=(",", ":"))` で UTF-8 化して SHA-256 を求める。
元 token の型ではなく、parser/正規化後に実際に届いた型が対象である。列 dtype の統一で
`1` / `1.0` が既に float に合流する場合は legacy でも同じになる。元 bytes の綴りや失った
精度を hash から回復しない。legacy payload に schema 名・policy・source scope の domain
separator はないので、別 domain の raw digest 同士を意味上同一と認定しない。

semantic は整数を float 経由にせず `(n,1)`、有限 binary float をその値の厳密な既約整数比
`(n,d)`、`d>0` として正準化する。numeric の int `1` / float `1.0` は `1/1`、
int/float の符号付き zero は `0/1`。異なる有限 binary64 値は別の比となる。
`0.1` は十進 `1/10` ではなく `3602879701896397/36028797018963968` である。
`2**53+1` の整数と `float(2**53)` は別であり、読込前に float 化しない。

カテゴリは I04 の意味型 `value_kind=string/number` を明示し、文字と数値を混ぜない。
これは現 `TableSchema` が value_kind を保存するという意味ではない。I04 の v2 state 接続は
その原 work の受入が別途必要である。identity 正本のカテゴリ token は更に `str/int/float`
を保存し、float は signed zero を含む `float.hex()`、整数は厳密な十進表記、文字は元 Unicode。
`"01"`、`"1"`、int `1`、float `1.0` はこのカテゴリ規約では四 class。
strip、casefold、数値文字列の parsing、許容誤差丸めを同値化へ追加しない。
列内で文字/数値を混在させた frame が受理されるという例ではない。

現在の正本は native int/有限 float/str と宣言済みの lossless NumPy 数値 scalar を扱い、
bool、complex、欠損、非有限値、未対応 scalar、numeric string を明示拒否する。
`RecordIdentityError.details` は `status="input_incompatible"`、`component="record_identity"`
と code を持つ。旧 `record_hashes` 単独は validator を呼ばないため、単独 encoder の
NaN 出力等を validated loader での受理と扱わない。

v2 の domain は Q07 正本の `domain/policy/schema/identity_scope/values` である。
schema の columns/numeric/categorical の順序、完全/射影対象、正規化 recipe の版と scope を
束縛する。現在の `RecordIdentityPolicy` の field は policy と identity_scope の二つであり、
独立した normalization ID field が実装済みとはしない。将来 I07-W02 が必要とする明示 mode/
normalization/entity scope の接続はこの正本を再利用し、別 hash 規約を作らない。
role を record 値 payload に加えて cross-role の値重複を隠さない。別 policy/schema/scope の
ID は別 domain で、legacy digest・人物 ID・reference hash と混用しない。

## 3. 宣言 priority と三つの loader profile

|profile|現処理と保持元の規則|記録すること|
|---|---|---|
|Adult full record → projection|income の終端 period を除去した全15列を train→test・元 frame 順に一意化。その後の projection で再 hash / 再除去をしない。|元 ZIP/member hash、parser/正規化版、保持位置、除去前後 n、投影前 schema/ID binding。`?` は既存 category として保持する。|
|Heart dedup → split|全13列の同じ JSON 値の初出を元 CSV 順に残してから seed 付き permutation。test は `ceil(n_retained * test_fraction)`、残り train。|元 CSV hash、分割前保持位置、seed/fraction、分割位置、前後 n。患者独立性・施設外検証は unknown。|
|group + complete record|hidden group ID は明示 str。train→test→background 順で、role 横断の同 group 宣言は現 loader が拒否。同一 partition 内の `(group, complete record)` の初出を残す。|group namespace/scope、元位置、group 内除去数、level 別支持と実体証拠状態。別 group の同値行は残す。|

一般の legacy `deduplicate` は dict 挿入順・各 frame 順で共有 seen を使う。
`load_csv` は train→test、`load_multisource_csv` は train→test→background で、その中の source
concat 順も保持元を決める。現 `deduplicate_v2` は全 role と一致する明示 `role_order` を要求し、
private `removed_to_retained`、保持元位置、raw/retained/removed 数を返す。公開投影は集計と
binding hash のみで、生 ID・個票・削除対応は私有とする。全行が消える role は旧 helper では
`ValueError`、v2 では `input_incompatible/all_rows_removed` で停止する。別抽出で埋めない。

以下は実データ結果ではなく、手入力の人工期待表。位置は読込済み frame の0始まり位置であり、
CSV 物理行番号ではない。`a,b,c,d,e` は同一 domain の完全 record class とする。

|priority と入力|保持位置（role: 元位置）|raw → retained（removed）|
|---|---|---|
|train `[a,c]` → test `[a,b,e]` → background `[a,b,d]`|train `[0,1]`; test `[1,2]`; background `[2]`|train 2→2(0), test 3→2(1), background 3→1(2); total 8→5(3)|
|同じ入力を background→test→train（直接 helper の別宣言）|background `[0,1,2]`; test `[2]`; train `[1]`|background 3→3(0), test 3→1(2), train 2→1(1); total 8→5(3)|
|Heart 人工元行 `[a,a,b,c,c]`|分割前 `[0,2,3]`、n=3。fraction .4 なら test 2/train 1。permutation の実位置は seed の実行証拠がないため未記載。|5→3(2) の後に分割。先に raw 5 を分けた game へ読み替えない。|
|group P の `[a,a,b]` と group Q の `[a]`、同一 role|全元位置 `[0,2,3]`|4→3(1)、宣言 group 支持2→2。実人物支持は双方 unknown。|

同 class の初出は宣言順で一意に決まり、priority の逆転は class 自体を変えず保持元を変える。
同値関係を tolerance の隣接判定へ変えない。例えば .00≈.06、.06≈.12 でも .00≈.12 でない
規則では推移性が壊れる。採用する JSON bytes 又は正準比の equality は反射的・対称的・推移的。
entity 積も同じ固定 scope の宣言キー equality なら三性質を保つ。scope 間の人物対応 unknown は
同値 class へ強制投入せず、比較未確立と記録する。

## 4. 各 mode の期待 class と残存元位置

各 pair は独立した人工の canonical 入力列で、説明位置 `[0,1]`、同じ schema/scope、
明記した native 型が hash 直前まで保たれる場合の class を示す。これは全 pair を一つの
validated pandas frame で表現できるという表ではない。例えば numeric の int1/float1.0 を
一列に読み込んで float64 に統一すれば、L も `{01}` / `[0]` になる。object numeric 列を
旧 validator が拒否する場合もあるため、実 loader では実 dtype を先に確認する。`{01}` は二位置が一 class、`{0}|{1}` は別 class。
L は legacy、S は semantic、G は group+semantic。特記しない G は両行とも宣言 group P。
`keep` は型保存されたこの列の同値 class に初出優先を当てた手計算位置であり、
未受理 frame の実行成功を意味しない。実入力で role が全除去となる場合は §3 の拒否が先行する。
E は明示変換後の診断 class で、
E による keep は常に `[0,1]`（query/label を消さない）。変換が未宣言なら E は比較対象外。
byte/reference はこの値表から推定せず、入力参照ごとに元 hash をそのまま残す。

|pair と型・変換条件|L class / keep|S class / keep|G class / keep|E 診断と query keep|
|---|---|---|---|---|
|numeric int1 / float1.0|`{0}\|{1}` / `[0,1]`|`{01}` / `[0]`|`{01}` / `[0]`|数値座標は同じでも `[0,1]`|
|numeric float+0.0 / -0.0|`{0}\|{1}` / `[0,1]`|`{01}` / `[0]`|`{01}` / `[0]`|座標同値でも `[0,1]`|
|category `"01"` / `"1"`|`{0}\|{1}` / `[0,1]`|`{0}\|{1}` / `[0,1]`|`{0}\|{1}` / `[0,1]`|両方未観測なら同じ未知 bin、`[0,1]`|
|category `"01"` / int1、独立した一様型 frame 同士の比較|別 / 各 `[0]`|別 / 各 `[0]`|別 / 各 `[0]`|I04 v2 は role 型差を拒否。二行混在 frame を受理する意味ではない。|
|numeric1.01 / 1.04、幅 .1 で丸めた場合|`{0}\|{1}` / `[0,1]`|`{0}\|{1}` / `[0,1]`|`{0}\|{1}` / `[0,1]`|丸め後1.0が同じでも `[0,1]`|
|完全行 `(30,A)` / `(30,B)`、年齢30だけへ射影|`{0}\|{1}` / `[0,1]`|`{0}\|{1}` / `[0,1]`|`{0}\|{1}` / `[0,1]`|射影後30が同じでも元 complete ID と `[0,1]`|
|category `"novel-c"` / `"novel-d"`、背景語彙は `known-a,known-b`|`{0}\|{1}` / `[0,1]`|`{0}\|{1}` / `[0,1]`|`{0}\|{1}` / `[0,1]`|同じ未知 bin。未知同士の二乗距離0でも `[0,1]`|
|同じ完全値a、宣言 group P / Q（別 entity の資料あり）|`{01}` / `[0]`|`{01}` / `[0]`|`{0}\|{1}` / `[0,1]`|値座標が同じでも `[0,1]`|
|同じ group P の異値a / b|`{0}\|{1}` / `[0,1]`|`{0}\|{1}` / `[0,1]`|`{0}\|{1}` / `[0,1]`|人物は同じでも record は二つ。E を理由に削除しない。|
|numeric1.0 / 1.0000000000000002|`{0}\|{1}` / `[0,1]`|`{0}\|{1}` / `[0,1]`|`{0}\|{1}` / `[0,1]`|未宣言の誤差丸めはしない。|
|native int9007199254740993 / float9007199254740992.0|`{0}\|{1}` / `[0,1]`|`{0}\|{1}` / `[0,1]`|`{0}\|{1}` / `[0,1]`|後段float化の衝突は診断だけ、`[0,1]`|

L の group composite を選ぶ場合も同じ積の規則だが、中の record class は L を使う。
したがって同 group の int1 / float1.0 は legacy group では二行、semantic group では一行。
P/Q が単に別の宣言文字列で、実人物対応が不明な場合、G の宣言上の二 class と keep は同じだが、
実人物が別という証拠状態は unknown のままである。

`unknown` は上表の三つの意味を区別する。未観測の同じ意味型の category は有効な別値であり、
encoder が同じ bin へ写す。欠損 None/NaN は現 validated loader と v2 正本では拒否され、
共通 unknown record class を作らない。owner の実体対応不明は値ではなく証拠状態である。
現 v1 encoder に後から I04 の型拒否を足したとは主張せず、v2 の接続は別 work に残す。

## 5. 除去件数、label 分母、保持すべき custody

各 dataset profile は raw/normalized/retained/projection/rounded/encoded の段階、policy、
優先順、前後 n、元位置、除去理由、利用可能なら削除元→保持元 private refs を記す。
現 legacy profile は全削除対応を返さないため、その field を実装済みとはしない。
元 bytes/reference/source_ids/preprocessing reference hash を書き換えず、意味 ID と別 field にする。
`reference_hash` は固定 frame の前処理来歴を束縛する別規約で、row hash の集合へ置換しない。

dataset の保持数と実際の query/label 分母は別に報告する。source 除去で利用可能数が変われば、
後の episode が必要とする member/control/rare の支持と予算を再確認する。分母を勝手に減らさず、
不足なら当該契約の拒否を記録する。丸めや符号化の衝突から label を再推測しない。

人工 query 元順が `[(a,member=1),(a,member=0),(b,member=0)]` なら、完全値aの二行が
同じ vector でも query3・label3・member1/control2 のまま。encoder collision 診断は a class の
支持2を記すだけで、二行を一行へしない。別途 raw record dataset の unique policy を選んで
3→2へ変えたなら、その新 estimand と新 draw の label 分母を別に定義する必要があり、
既存 query の 1/2 を新 1/1 へ自動変換する処理ではない。
90a/10b を unique 値へすれば100→2、頻度0.9/0.1から等確率 unique 抽出0.5/0.5へ変わる。
背景から train/test 同値 class を除く場合の条件付き support も記す。値 ID を人物支持、
独立人口数、raw event 数、DP owner typed multiset の等しさ又は隣接性へ読み替えない。

## 6. 受入・互換性・実装状況

|原 I07-W01|本記録での対応|
|---|---|
|step1: legacy と semantic、文字/丸め|§2 の正本対応・型境界、§4 の期待 class。|
|step2: 厳密比、signed zero、value_kind|§2、§4 の異なるfloat/巨大整数/カテゴリ。|
|step3: priority と三 profile、query 保持|§3、§4、§5。|
|acceptance1: 各 mode の pair/保持元|§3 の role 順/元位置と §4 の L/S/G/E 表。|
|acceptance2: hash 不変、人物の検証|§1、§2、§5。|
|acceptance3: 前後n、分母、encode後非除去|§3 と §5 の人工件数・query3/label3例。|
|static validation|§3 の三性質と固定scope、§4 の手分け。同値未確立と拒否を class へ混ぜない。|

この文書は新しい adapter/reader/encode/collision emitter を接続しない。既存 Q07-W02 の
opt-in core/view は存在するが、I07-W02 の段階別衝突・adapter 接続・元位置/分母の回帰が
すべて完了したという意味ではない。計画時 current_delta/csv.md の「未実装」は当時の状態であり、
現在の Q07 core の存在と区別する。残る I07-W02 と occurrence game 等の原受入は保持する。

追加の public API 拒否や既存の通常値の式変更はない。将来 mode/normalization/schema/
entity scope/source/adapter を変える接続は明示した新 version・新 run・新 plan anchor に固定し、
新 bytes を旧 receipt へ結ばない。旧 v1 state を自動 v2 変換せず、旧 snapshot/lock/adapter での
再開を保持する。読戻し互換の追加検証は別 fixture と実行 source に束縛する。
本文作成段階では method、実データ loader、stdlib 数値例を実行せず、原仕様・既存実装・
人工期待表を静的に照合した。独立の有限算術・メタデータ確認は別の実行票に記録し、
本文作成段階の実行実績へ換算しない。性能・人物独立性・privacy 保証・未実装接続の成功は主張しない。
