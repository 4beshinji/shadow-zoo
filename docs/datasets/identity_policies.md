# Record identity policy と deduplication の推定対象

決定版 `q07-record-equivalence-20261019-v1`。Q07-W01 の決定記録であり、
新しい hash helper、adapter、event game の実装・接続承認ではない。
原仕様は `docs/pwscup2026/plans/zoo_work_planning_20261018/Q.md` の Q07-W01、
統合正本は同 `integration_data.md` の `WP-dataset_identity-01`。
原論文の再現ではなく、Zoo 固有の入力・identity 契約である。

## 1. 同一と呼ぶ対象

|対象|同値を決める情報|この記録での意味|
|---|---|---|
|complete record value|宣言した全列の順序、値、policy|正規化後の可視値の同値。人物や event の同一性を含まない。|
|person/entity|発行元・namespace・scope と出典のある人物対応|同じ人物の異時点・異値行も同じ人物。値 hash から推定しない。|
|event occurrence|出典のある group/entity と event ID|同じ値の別 event を区別する。行番号だけでは真正 event を証明しない。|
|same-group complete record|宣言 group ID と complete record value の組|現 grouped_csv の除去対象。同 group の同値の別 event も除去され得る。|

同値 record の別人物、異値 record の同一人物の両方があり得る。
`physical_people_identity_verified=False` は不明を保持する宣言であり、
人物数・人物独立性・母集団独立標本の証拠ではない。
SHA-256 digest は各規約の canonical bytes の識別子として扱う。
以下の同値関係は bytes/意味値で定義し、digest の衝突不存在を数学的に保証しない。

## 2. 現行 `legacy-json-v1` の正確な境界

この名称は現 `record_hashes` の記録用の版名であり、既存引数や ID に
実際の version prefix が付いているという意味ではない。

`frame[list(schema.columns)].itertuples(index=False, name=None)` の各 tuple を
`list` にし、`json.dumps(..., ensure_ascii=False, separators=(",", ":"))` の
UTF-8 bytes の SHA-256 hex を返す。schema 列順は効くが列名、numeric/categorical
分類、source scope、role、policy 名は payload にない。同じ値列が別 schema や
別 source で同じ digest になっても、その二つの identity domain が同じとは言えない。
この不足を既存 hash の再計算で修正せず、新しい規約で domain を分離する。

JSON が受け取った native int `1` は `[1]`、float `1.0` は `[1.0]`、
int `0` / float `0.0` / float `-0.0` はそれぞれ `[0]` / `[0.0]` / `[-0.0]`。
ただし、これは元 CSV token の型・綴りの保存を意味しない。
pandas の列 dtype 推論・明示 dtype・concat・adapter 正規化が先に作用する。
`itertuples` は列ごとの scalar を返し、単なる numeric/categorical 分類だけでは
元 token の int/float を復元しない。全 row を ndarray float にして hash している
わけでもない。ハッシュ前に失われた精度・表記は hash policy では回復できない。

固定 runtime（Python 3.11.11 / pandas 2.3.3 / NumPy 2.4.6）で現 reader と
helper の実入力を確認した例は次の通り。表中の改行は CSV record 境界を表す。

|CSV の x 列|読込 dtype|helper が JSON にする行|帰結|
|---|---|---|---|
|`1`, `1.0`|float64|`[1.0]`, `[1.0]`|この読込では legacy でも合流する。|
|`0`, `-0.0`|float64|`[0.0]`, `[-0.0]`|符号付きゼロはこの読込では区別される。|
|`9007199254740993`, `9007199254740992.0`|float64|両方 `[9007199254740992.0]`|読込で既に丸まる。v2 に渡しても元整数は復元できない。|

したがって次節の大整数区別の受入は、整数が整数として保存された入力が前提。
reader options、実 dtype、正規化前後の custody を固定する。
カテゴリも `dtype=str` 等の宣言なしに token `01` が常に保持されるとは主張しない。
現 `validate_table` は numeric の real numeric dtype と有限値を要求し、bool/complex、
欠損・非有限値を拒否する。カテゴリは列内で一様な string 又は有限 numeric を受理し、
string と number の混在、bool・欠損を拒否する。`record_hashes` 単独はこの validator
を呼ばないため、その単独呼出しの受理範囲を adapter の受理範囲と混同しない。
JSON encoder 自体の既定非有限値出力は、validated adapter での受理を意味しない。

### 既存の除去順と loader ごとの差

`deduplicate` は渡された `partitions` dict の反復順、各 frame の行順で全 role 共有
`seen` に最初の digest を残す。直接呼出しで role 名を並べ替える処理はない。
`load_csv` / `load_adult` は train → test、`load_multisource_csv` は
train → test → background の順に組み立てる。role 内の source concat 順も保持先へ影響する。
`profiles` は raw/retained/removed 件数と保持位置を返すが、全削除行から保持行への
対応表は現時点で返さない。ある partition が全除去なら `ValueError` で停止する。

`load_heart_failure` は全 source をこの JSON 規約で最初に一意化してから RNG で
record split し、その結果を再度 `deduplicate` に渡す。seed/test_fraction と
分割前除去位置を custody に持つ。これは患者単位や臨床外部検証の split ではない。

`load_grouped_csv` は hidden group 列を明示 str とし、空・空白だけの ID と
role 横断の同じ group ID を拒否する。group の同一性はその現文字列による。
各 key は `sha256(json.dumps([group_id, complete_record_digest]).encode())`。
同 group 同値だけを初出順に残し、別 group 同値は残す。同 group の異値行は残る。
これは raw event 頻度保持ではない。`load_grouped_csv_v2` の人物 ID 処理は
この loader の後に行われる別契約で、既に消えた event を復元しない。

`load_adult_projection` は完全な正規化済み Adult record を dedup した後に列を
射影する。source_ids を再計算しない。射影後に同値となった行も保持し、ID は
`complete_normalized_source_record_not_projected_values_or_person` の scope に属する。
Adult の income 終端 period 除去等も完全 record hash より先である。

## 3. 明示 opt-in `numeric-rational-v2` の決定

この節は後続 Q07-W02/I07-W02 の実装の受入仕様。旧 `record_hashes` を変更しない。
統合計画の計算正本は `record_identity.py`、`dataset_identity.py` が必要なら薄い view
とする。現在未実装の adapter がこの記録だけで利用可能になることはない。

numeric 列の整数 `n` は `(n,1)`、有限 binary float はその値そのものの既約な
整数比 `(n,d)`（`d>0`, gcd=1）へ変換する。整数を float 経由にしない。
zero はすべて `(0,1)` とし、numeric の `1` と `1.0`、`+0` と `-0` を統合する。
十進文字列の見かけの近さや tolerance、rounding は同値の根拠にしない。
`0.1` float は `1/10` と仮定せず、下表の binary64 の正確な比になる。

受理 scalar は native int（bool を除く）と有限 native binary64 float、及び
それらへ値を失わず変換できる NumPy integer / float32 / float64。
カテゴリ dtype の scalar も同じ lossless extraction を経て型を判定する。
unsupported scalar、bool、complex、非有限値・欠損は `input_incompatible` として
明示拒否し、別表現や別 algorithm に置き換えない。extended precision float 等を
binary64 へ丸めて受理しない。将来の追加 scalar 意味は別の明示契約が必要である。

カテゴリは既定で型と値を保持する。string は元 Unicode を保持し、strip/casefold、
Unicode 正規化、先頭ゼロ除去をしない。int は正確な十進整数、float は有限値の
`float.hex()` 表現（signed zero を含む）で保存する。int `1` と float `1.0` は
numeric 列では同値、カテゴリ列では別になる。カテゴリを数値意味へ寄せるには
列ごとの明示 scalar 意味とその版・設定 hash を別契約で宣言する。既存 TableSchema
の分類だけから自動推測しない。本版の既定にその override はない。

### Canonical payload と domain

本決定の既定の payload は以下。key を `sort_keys=True`、`ensure_ascii=False`、
`allow_nan=False`、区切り `,` / `:` で JSON 化し、UTF-8 bytes を SHA-256 へ渡す。
key 順の canonical 化で schema/values 配列の順を変更しない。

```json
{
  "domain": "shadow-zoo/record-identity",
  "policy": "numeric-rational-v2",
  "schema": {"columns": ["x"], "numeric": ["x"], "categorical": []},
  "identity_scope": "complete-normalized-record/corpus-example-v1",
  "values": [{"kind": "numeric-rational", "numerator": "1", "denominator": "1"}]
}
```

ratio の両数は任意長整数の canonical 十進文字列（`+`/余分な先頭ゼロなし）。
カテゴリ要素は `{"kind":"category","type":"str","value":"01"}`、
int は `type="int", value="1"`、float は `type="float", value="0x1.0000000000000p+0"`
の形である。numeric と category の tag が異なるため列分類も同値に影響する。

`schema` は ordered columns/numeric/categorical の完全な三配列を持つ。
`identity_scope` は空でない宣言済み scope で、正規化段階と complete/projected
等の対象を特定する。source/run に跨る同値比較には同じ corpus identity scope を
宣言する。role をこの record payload に加えて cross-role 衝突を消してはならない。
raw/normalized/encoded は別段階の診断であり、encoded collision から query を除去しない。
別 schema、policy、scope の ID は別 domain として扱い、旧 digest と比較・混用しない。
projection が完全 record ID を保持する場合、投影先 schema へ結び直さず、元 schema/
policy/scope binding を custody に保持する。group+record composite の group scope は
別に束縛する。人物 canonicalization の M03 policy とこの値規約は独立である。

## 4. 手計算の期待 class と保持結果

次の各行は、示した native 型が pandas/coercion 前後で保持され、同一 schema/scope
にある場合。legacy 欄は hash 直前の JSON。`n1` 等は説明用 fixture ラベルである。
同じ v2 class の行だけが numeric 値として合流する。

|行|numeric native 値|legacy JSON（全行別 class）|v2 整数比|v2 class|
|---|---|---|---|---|
|n1|int 1|`[1]`|1/1|one|
|n2|float 1.0|`[1.0]`|1/1|one|
|n3|int 0|`[0]`|0/1|zero|
|n4|float +0.0|`[0.0]`|0/1|zero|
|n5|float -0.0|`[-0.0]`|0/1|zero|
|n6|int 9007199254740993 = 2**53+1|`[9007199254740993]`|9007199254740993/1|big-int|
|n7|float 9007199254740992.0 = 2**53|`[9007199254740992.0]`|9007199254740992/1|big-float|
|n8|float 0.5|`[0.5]`|1/2|half|
|n9|float 0.1|`[0.1]`|3602879701896397/36028797018963968|binary-tenth|

legacy 9 class、v2 6 class。n6 と n7 は異なる。
カテゴリの c1–c8 は legacy でも v2 の既定でも全て別 class となる。

|行|カテゴリ native 値|v2 の type/value|
|---|---|---|
|c1|string `01`|str / `01`|
|c2|string `1`|str / `1`|
|c3|int 1|int / `1`|
|c4|float 1.0|float / `0x1.0000000000000p+0`|
|c5|string ` 1`|str / ` 1`|
|c6|string `1 `|str / `1 `|
|c7|float +0.0|float / `0x0.0p+0`|
|c8|float -0.0|float / `-0x0.0p+0`|

これは一つのカテゴリ列に string/number 混在を受理するという表ではない。
現 validator の列内一様性を満たす独立 frame/partition の scalar 期待値である。

|入力・関係|現 unique-complete-record|現 same-group-complete-record|person / occurrence の意味|
|---|---|---|---|
|同値 a 90件、b 10件（同一 domain）|a,b を各1件|同 group 内なら a,b を各1件。別 group の値は別に残る。|元の人物数/event 数は値だけでは不明。|
|train a,c / test a,b,e / background a,b,d|train a,c / test b,e / background d|group が role を跨ぐ場合は拒否。異 group 同値は残る。|値除去は人物独立性を確立しない。|
|上の role を background→test→train へ入替|background a,b,d / test e / train c|固定現 loader の role 順を変更する設定ではない。|直接 deduplicate の優先順依存を示す。|
|同人物 p の異値 a,b|a,b を保持|同 group p の a,b を保持|人物は一つでも record は二つ。|
|別人物 p,q の同値 a,a|a を一つだけ保持|p/a, q/a を両方保持|unique-record は人物数を保持しない。|
|同 group p の同値 a、別 event e1,e2|a を一つだけ保持|p/a を一つだけ保持|真正 event 契約なら二つを区別する必要がある。現 loader はその game ではない。|
|完全行 (age=30, occupation=A),(age=30, occupation=B) を age へ射影|完全行で先に残った二つを投影後も保持|完全 record scope を引き継ぐ場合も ID を再計算しない。|可視値 30 が二つでも元の complete-record IDs は別。|
|test が train と同値の行だけ|全除去で ValueError、bundle を返さない|role 横断 group の検査は別|空 role を別方式で埋めない。|

## 5. 推定対象・報告範囲・他契約

90a/10b の raw empirical law は P(a)=0.9, P(b)=0.1、unique 値を等確率に抽出
する law は P(a)=P(b)=0.5 である。dedup は単に計算を減らす操作ではなく、頻度、
rare support、target law、role の実予算を変える。person/event law とも区別する。
背景から train/test と同値の record を除けば、背景はそれらの観測値 support を
除外した条件付き corpus になる。独立母集団 draw の証拠にはならない。
モデルがどの law を近似し、どの単位へ score を集約するかを別途明記する。

比較 report は raw と各 policy 後の role 別件数・値頻度・rare support・除去理由・
優先順・利用可能な実予算、identity policy/schema/scope/read_options/実 dtype、
射影前後の identity binding、人物/event 出典の不明箇所を併記する。
個票値・生 group/person/event ID・削除元→保持元 crosswalk は私有 custody に留め、
公開 record には承認された識別子・集計・hash と来歴だけを残す。
現 bundle の件数と保持行だけから失われた値別頻度や真正 event 数を逆算しない。

P01 の `dp-owner-table-v1` は owner 提供の exact native typed multiset の領域である。
occurrence_ids/unit_ids と全寄与を伴う生の owner table の検証へ、この numeric-ID
同値関係を自動適用しない。通常 DatasetBundle の dedup 結果から raw multiplicity
を推測しない。値 ID の同値、owner multiset の等しさ、DP 隣接性は別の判定である。
M03 の人物 ID 正規化も別 policy/domain で、値 ID を人物 ID に置換しない。

Q07-W03 の occurrence game は真正 group/event 出典が必要な別研究単位であり、
この記録は event の真正性や新 game の接続を承認しない。必要証拠が未取得なら
その接続は needs_evidence とし、独立に実施できる unique-record 研究は進める。
方式 catalog は追加可能であり、資源測定は batching/concurrency の決定に用いる。

## 6. 受入と互換性の境界

|Q07-W01 の原要求|本記録の受入位置|確認内容|
|---|---|---|
|step 1: legacy JSON、優先順、projection 前 ID|§2、§4|actual helper/loader に照合し、CSV coercion と JSON 型を区別。|
|step 2: rational、型、巨大整数|§3、§4|手計算の整数比と型 class、schema/scope/version separator が一意。|
|step 3: 頻度・cross-role・人物・projection 例|§4、§5|保持位置と law の変化を対応づける。|
|acceptance 1|§4 n1–n9 / c1–c8|legacy/v2 class と n6≠n7。|
|acceptance 2|§1、§5|人物不明、頻度変更、背景条件付けを report scope に含む。|
|static validation / source binding|§2–§4、私有 source_review/oracle|実 source/helper/lock と全宣言設定を hash 束縛。新 helper の接続監査とは分離。|

Q07-W01 は文書だけを追加する。既存 adapter、TableSchema、旧 hash、出力値、
凍結 run/checkpoint/receipt/anchor を変更しない。後続で source/adapter/params/schema/
policy を変更する実行は新 run に束縛し、旧 artifact と旧 snapshot/lock を保存する。
旧 plan の hash を新 bytes へ書き換えず、同じ run に新 source を差し込まない。

この決定の根拠は取得時の immutable snapshot の `datasets.py`、`csv_reading.py`、
`contracts.py`、`input_contracts.py`、`tabular.py` と上記原仕様。取得後の無関係な source
追加まで不変とは主張しない。私有証拠の source_manifest/source_review は各 SHA-256、
reviewed symbols、設定 canonical hash、Python runtime/lock、literal/Fraction oracle と
legacy helper 観測を束縛する。Q07-W02 の新計算 bytes・全接続設定については改めて
source-bound review と必要な dynamic audit を行う。この静的決定はその代用ではない。
