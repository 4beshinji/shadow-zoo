# データと方式の追加

`Registry`にはdataset、generator、attackのbankを登録します。bankのversion、callable、
sourceと依存環境を実験ごとに固定します。同じtaskとschemaを使う追加実験ではrunnerの
変更を要しません。未対応のtaskやgroup契約は明示的に実装してから接続します。

## Dataset

loaderは`params: dict`を受けて`DatasetBundle`を返します。

- `schema`は全可視列をnumeric/categoricalに分類します。
- `partitions`と`source_ids`はtrain/testの元partitionを持ちます。AIAの
  `background_source="separate"`ではbackground partitionも必要です。
- source IDは役割分割前の安定したrecord識別です。split間も含めて重複を拒否します。
- `custody`に品質処理、人物独立性のscope、出典・利用条件を保持します。
- ファイルを読むloaderは`source_files`と、実際に読んだbytesのSHA-256を
  `custody["loaded_source_hashes"][absolute_path]`に記録します。

`csv`はschemaで指定した列だけを持つtrain/test CSVを読み、完全recordの重複を除きます。
CSVの各論理recordはheaderと同じfield数を必要とし、空recordも拒否します。
引用符の中の改行・区切り文字は一つのfieldとして保持します。余剰fieldをindexへ移して
捨てる処理や、空行の暗黙省略は行いません。
数値欠損は拒否します。前処理を追加するadapterは補完・除去規則をcustodyに記録します。
Adult adapterは元ZIPからincome末尾periodを正規化し、literal `?`をcategoryとして保持します。
row分割を人物独立性の証明へ換算しません。

`multisource_csv`は`params={"schema": ..., "sources": {"train": [...], "test": [...],
"background": [...]}}`を受けます。各sourceは`{"name": "...", "path": "..."}`で、
nameとファイルは重複させません。各役割に複数sourceを連結でき、train→test→backgroundの
順に完全record重複を除き、残った行のsource名・元行位置と読込byte hashを保存します。
役割割当は観測したsource独立性の証明ではありません。

`heart_failure`は`csv`、`split_seed`、`test_fraction`を受けます。原CSVの13列を要求し、
二値列の値と欠損・非有限値を検査します。重複除去後に固定seedでrecord分割し、
元行位置を保存します。人物独立性・施設移送・臨床予測の確認を済ませたとは扱いません。

## GeneratorとAttack

generator callable:

```python
def generate(member, background, schema, seed, params):
    return {"my_release": release_frame}, {"generation_scope": "..."}
```

attack callable:

```python
def predict(release, background, query, schema, params):
    return {"my_score": score_array}, {"score_direction": "higher_is_member"}
```

初期MIAのscoreはquery順の有限な1次元値で、値が大きいほどmemberを示します。
query/source ID、所属真値、希少群truthをcallableに渡しません。
生成されたreleaseの行数はschema契約から独立で、元memberと同じ行数を要求しません。
bank出力の名前と順序は実験設定の`outputs`へ宣言します。

## 登録と実行

```python
from shadow_zoo.contracts import Adapter
from shadow_zoo.registry import default_registry
from shadow_zoo.runner import run

registry = default_registry()
registry.register("attack", Adapter("my_bank", "1", predict, source_files=(helper_path,)))
result = run(config, output_path, registry=registry)
```

callableはsourceファイルを持つPython関数です。package外のlocal helper依存を
`source_files`に宣言します。初期source snapshotはこの宣言を検証します。
custom registryを使うsnapshotの再実行には同じ登録入口とhelperのimport構成が必要です。
組込bankのsnapshotは`source_snapshot/`をPYTHONPATHに指定して同じCLIを実行できます。

## 実験の固定と再開

### 入力契約と前処理の保存

組込表形式bankは、実数のnumeric列と、各列内でstringまたは有限数値に揃ったcategorical列を
受け付けます。欠損、複素数、numeric列の文字列、カテゴリ列でのstringと数値の混在は、
`InputContractError`で方式・role・列・dtype等を示して拒否します。自動の文字列化や補完はしません。

`input_contracts.MethodInputContract`が設定ごとの最少行数、numericの必要性、共分散KDEの
行数と次元の関係を宣言します。k10の必要件数はk10を指定した設定に適用します。
共分散KDEは`n > d`を必要とし、この条件を満たしても共分散が特異になることがあります。
既存の特異共分散fallbackと、標本不足の拒否を区別します。

`TabularPreprocessor.fit(background, schema, columns)`は背景の平均・population SD・
カテゴリ辞書・unknown binを作ります。`as_dict()`と`from_dict()`で状態を保存・復元でき、
`transform()`は再fitしません。状態はschema、使用列、fit role、参照表hashと件数へ結び付けます。
許可roleは呼出側が明示し、組込攻撃ではbackgroundを使います。確認・queryのfitは拒否します。

`Adapter(..., prepare_inputs=callback)`を宣言すると、runnerはprepareでcallbackを呼びます。
signatureは`callback(tables, schema, params, attribute)`で、generatorにはmember/background、
attackにはbackgroundと可視queryを渡します。releaseの実際の適合性は生成後に再検査します。
返却された契約と前処理状態はepisodeの`input_preparation`へ保存し、taskの入力receiptへ
含めます。返却値の`preprocessing`は、そのcallbackを宣言したadapterのparamsへ渡されます。
組込MIA/AIAはそれを再利用し、参照表やschemaが違う状態を拒否します。
独自adapterがcallbackを省略する場合は、そのadapter自身の契約と前処理を使います。

CSV、multisource CSV、grouped CSVは任意で次の`read_options`を受けます。

```json
{
  "sep": ";",
  "encoding": "utf-8",
  "dtype": {"amount": "float64", "region": "string"},
  "keep_default_na": false,
  "na_values": ["MISSING"]
}
```

dtypeは`str`、`string`、`int64`、`float64`、`category`を明示できます。
指定のない項目は従来の読込条件を維持します。`on_bad_lines=error`を固定し、読込条件はcustodyへ
残します。group IDは引き続きstringで読み、可視列へ混入させません。

CLIは入力不適合を`input_incompatible`と終了code 2、importや明示backendの不足を
`dependency_unavailable`と終了code 3で示します。予期しない実装例外は
`implementation_error`を出し、元のtracebackを保持して失敗します。

`run(..., until="predict")`は全予測をsealして停止します。`run(..., anchor=sha256)`は
保持したplan SHA-256を使って再開します。CLIは`--anchor`を受け付けます。
plan anchorと各stage anchorをoutput外にも保存することで、信頼基準を保持できます。
output内のanchorと全leafを一貫して書き換えられる主体への認証は提供しません。

code、adapter version、callable、依存version、入力、設定の変更は別runへ固定します。
完了taskのreceipt、予測、校正、reportを検証して再利用します。途中leafを残したtaskは
同じseedから再実行し、既存leafの内容一致を確認します。
生成や予測に非決定的なbackendを接続する場合は、その再開条件を別途定義してください。

## AIAとutility

`schema_version="shadow-zoo-aia-v1"`、`task="release_aia_row"`を指定します。
MIA設定の`target_fpr`に代えて、`attribute={"target": "...", "known_columns": [...]}`と
`background_source="episode"`または`"separate"`を持ちます。targetは既知列に含めません。
queryには既知列だけが渡され、target以外の未宣言列も除きます。
generatorのsignatureはMIAと共通です。AIA attackのsignatureは次の通りです。

```python
def predict(release, background, query, schema, task, params):
    # task is AttributeTask; query columns equal task.known_columns.
    return {"my_prediction": prediction_array}, {"fit_scope": "visible_inputs_only"}
```

各出力はquery順の1次元点予測です。数値targetは有限数値、カテゴリtargetは有効な
カテゴリscalarを返します。targetのquery真値・所属・source IDは引数にありません。
release/backgroundは元schemaの全列が可視です。列と役割の情報予算はplan/reportへ固定します。

組込`tabular_aia`は`methods`と`neighbors`を受け、`background_constant`、`background_knn`、
`release_knn`を返せます。数値の近傍平均、カテゴリの近傍最頻値を使い、尺度とカテゴリ辞書は
背景の既知列でfitします。カテゴリ値は列ごとに同じscalar型を使ってください。
近傍数を参照行数より大きくすると拒否します。距離同点はencoded donor値、target型・repr、
カテゴリ最頻同点はtarget型・reprの順で決定します。

全予測seal後にfit foldのmember MAE（数値）またはerror（カテゴリ）で方式を選びます。
family・foldを同じ重みで平均し、同点は宣言した出力順で決めます。calibration foldは
診断として保存し、閾値の調整には使いません。選択をsealしてから確認truthを開きます。
全方式のmember/nonmember/rare群のsupportとMAE/RMSEまたはaccuracy/errorを保存します。
固定baselineとの差は同じfamily・foldの対比較です。

reportの`summaries`はmember AIA、`utility.summaries`は非member query上の同じtargetの
予測utilityです。`release_knn`の参照元はrelease、背景方式の参照元はbackgroundです。
未知の下流目的や臨床性能へ一般化しません。複数背景sourceではepisode間もrecordを再利用せず、
必要行数は全fold数×background_countです。

## Group task

`release_mia_group`/`shadow-zoo-mia-group-v1`、または
`release_aia_group`/`shadow-zoo-aia-group-v1`を指定します。row設定に
`group={"aggregation": "mean", "rare_aggregation": "any"}`を追加します。
MIAのaggregationはmean/max、AIAはgroup内lossのmeanです。rareはany/allを指定します。
member_count/background_countはgroup数で、各groupの全recordを割り当てます。

DatasetBundleに`group_ids`（partitionごとの各行に対応するID）、`group_unit`、
`custody["group_identity_scope"]`を宣言します。groupのsource partition横断、
episode/role間の再利用を拒否します。group付きdatasetをrow taskへ渡すことも拒否します。
group IDは攻撃器・加工器の可視tableへ含めません。

`grouped_csv`のparamsは`partitions={"train": path, "test": path}`（AIAの別背景には
background pathも追加）、schema、group_column、group_unit、group_identity_scopeです。
group_columnは可視schemaに含めず、非空stringとして読みます。同じ宣言group内の完全record
重複を除き、別groupの同じ可視recordは保持します。IDのnamespaceは全sourceで共通です。
宣言されたIDの非交差を確認する機能であり、実人物の真正な識別を保証しません。

MIAの閾値とAUROC/supportはgroup scoreに基づきます。AIA/utilityはgroup内MAE/MSEまたは
accuracyを計算してgroupを同じ重みで平均し、group supportとrecord supportを併記します。
行数の多いgroupに余分な重みを与えません。reportのgroup_evaluationが単位・集約規則・
宣言IDのscopeを示します。合成例はsynthetic_mia_group.json/synthetic_aia_group.jsonです。

## 資源と並列実行

executionを省略した設定はLinux、CPU1 worker、numeric thread1です。
`execution={"backend": "process", "max_workers": 30, "memory_reserve_gib": 8,
"rss_safety_factor": 1.5}`で独立taskを新しい子processへ割り当てます。
開始時に可用メモリ8.5GiBとdisk2GiBを要求し、各stageの最大入力byte数のtaskを
直列pilotとして実行します。以降は実測RSS×安全係数、現在の可用メモリ、CPU数、
独立task数から同時実行を決めます。max_workersは1〜30、reserveは8GiB以上です。

待機中のworkerにも見積りRSSを予約し、各worker開始前と実行中にメモリを検査します。
留保を下回った場合はworkerを止め、未完了stageをsealしません。
RSS見積りは将来のtaskの上界証明ではなく、実行中監視にも検査間隔があります。
kernelによるメモリ量の強制上限とは扱いません。
execution_statusにpilot条件、実測wall/CPU/peak RSS、同時実行数と最小観測可用メモリを
保存し、invocationから参照します。子processのpeak RSSはimportを含みます。

親processだけが成果物・receipt・sealを公開し、task完了順から独立した宣言順に並べます。
中断後は完了receiptを再利用します。同じrunの親processはファイルlockで一つに限定します。
process backendのcustom adapterはimport可能な関数と宣言helperを使ってください。
通常processはOS隔離を提供しません。

## 隔離worker

executionに`"isolation": "bubblewrap"`を指定します。backendはprocessが必要です。
`shadow-zoo isolation-check`はtoolの存在と実際のnamespace起動を別に検査します。
toolのversionとbinary hashをprepareで固定し、変更されたbackendを同じrunに取り込みません。

workerにはread-onlyのPython環境・package・宣言したadapter/helperのsourceと、可視tableを
JSONで渡します。private run directoryをmountしません。helperがprivate runtimeを
参照する宣言や、code/runtime mountがrun全体を露出する配置は拒否します。
queryの非公開列・source/group ID・truthはJSONへ含めません。
custom packageは必要な__init__.pyとhelperをsource_filesへ宣言します。
workerの書込先は当該taskの一時出力とtmpfsだけで、親processが結果を検証して公開します。

host environmentをclearし、数値threadとimport設定だけを渡します。network/PID namespaceを
分離し、host localhost・processへのアクセスを検査しています。親runner/loader/評価者は
信頼する実行者です。kernel脆弱性やresource exhaustionを防ぐ完全なsandboxとは扱いません。
reportのOS_isolationはgeneration/prediction workerのscopeです。
適切な境界はbubblewrapの引数で構成する必要があり、[upstream説明](https://github.com/containers/bubblewrap#sandbox-security)も参照してください。
# External parameter and seed control

Use the [configured method and experiment matrix interface](external_settings.md)
for new controlled experiments. Register operations once; provide parameters and
random seeds from the experiment configuration. Historical bank profiles retain
their original replay contracts.


### 階層group v2

新しい階層datasetは`HierarchicalDatasetBundle`を返し、partition別`level_ids`を可視tableと
別に保持する。`shadow-zoo-mia-group-v2` / `shadow-zoo-aia-group-v2`の明示設定、
不変なGroupProtocolV2、source-boundの設定別監査、全entity割当を使用する。
field、対応する集約・件数・探索資源・再開の契約は[group v2仕様](group_protocol_v2.md)を参照。
旧DatasetBundleとv1のsignature・値・guardは継続し、旧runには保存されたsourceを使用する。

## Versioned dataset provenance

`dataset_provenance.validate_provenance(manifest, roots=..., loaded_csv=...)`
validates the additive `dataset-provenance-v1` metadata contract. `roots` is an
owner-supplied mapping of authorized artifact roots; `loaded_csv` maps declared
roles to the exact CSV bytes already read by the caller. The validator checks all
archive/member, schema-dictionary, code/helper, evidence and private row-map
references, an ordered connected transformation graph, and final loaded hashes.
It executes no transformation or adapter. Q08-W02's manifest dataset adapter is a
separate integration; existing CSV adapter parameters stay as documented above.

The canonical structural specification is `schemas/dataset_provenance_v1.json`.
The build copies those exact bytes into the wheel's `shadow_zoo/_schemas/`
resource; installed code reads it with `importlib.resources`. The Python validator
interprets the schema's explicitly supported vocabulary and rejects unknown
keywords/types/references. DAG, role, UTC timestamp and evidence-state checks add
semantic validation. This is a Zoo-original metadata specification, not a paper
reproduction or an authentication service.

Each artifact has an ID, kind, role and root-relative byte reference. Transformations
bind ordered input/output artifact IDs, implementation revision and source/helper
references, fit role, seed and an optional private row-map artifact. References
resolve to the same graph nodes used by later lineage views. Query/confirmation
fitting and fitting on their truth ancestry are rejected; fixed-state applications
have separate `query_apply` / `confirmation_apply` roles. The caller must declare
the actual roles correctly; hashes do not establish those assertions.

Keep `ValidatedProvenance.as_dict()` private. Publish only its whitelisted
`public_summary()`, which omits paths, private values, raw/person identifiers,
row-map contents, attribution text and arbitrary unknown reasons. Unknown release
or origin can coexist with verified current bytes. Unknown license remains
`rights_status=needs_evidence`; supplied hashes never establish rights, consent,
person identity or source authenticity. Declared owner attestations remain
separate from what this validator proves. Frozen runs retain their own schema,
source, lock and receipts; changed provenance belongs to a new dataset/run.

Private-role validation uses verified actual data references as well as declared
artifact IDs: the same file, including authorized root aliases and hard links,
shares private roles throughout the transformation graph. Equal hashes at distinct
files do not establish the same reference. The closure is computed before checking
fits, so a later alias declaration cannot hide private ancestry from an earlier
fit. Code/helper, schema or other metadata references may be reused without
asserting data identity. Byte verification binds physical alias checks to the same
opened file; none of these checks authenticates a real person.

The declared group identity map and private row maps are legitimate terminal
sidecars. A row-map reference may be attached after its transformation's outputs
are produced; this metadata validator verifies its referenced bytes and graph, not
the correctness of its row correspondence or the execution of transformation code.
Owner evidence and source-bound adapter audits supply those additional claims.

Known private roles on any artifact kind also participate in the same-file role
closure. For example, declaring a file as a schema dictionary cannot conceal a
known confirmation-truth role when that exact file is also consumed as data.
Ordinary metadata references with no private-role assertion remain reusable, and
a distinct metadata file with equal bytes is not inferred to be the same source.


## Identity v2の明示adapter（M03-W01）

既存 `load_grouped_csv` / `validate_groups` と group protocol の
`canonicalization="exact"` は従来のsignature・raw ID・record hashを保持する。
`load_grouped_csv_v2` と `groups.canonicalize_group_bundle_v2` は、
`IdentityPolicyV2` を明示した場合だけ使う新しい入口である。
policyは `schema_version="shadow-zoo-identity-policy-v2"`、`namespace`、
`scope_id`、順序付き `transforms` を必須とする。空配列はexactを表す。
`strip`、`casefold` とUnicode正規形 `NFC/NFD/NFKC/NFKD` を選択でき、
重複transformや複数Unicode正規形は拒否する。大小文字・Unicode同値性を
exact時に自動統合しない。CSV/customとも空文字・空白のみ・非文字列を拒否する。

raw→canonicalの多対一はlevel別に全partitionを照合する。未承認なら
`IdentityV2Error.collisions` にprivate衝突一覧を持って拒否する。
`crosswalk`（CSVでは `identity_crosswalk`）は実際のUTF-8 JSON bytesで、
`schema_version="shadow-zoo-identity-crosswalk-v2"`、完全なraw rosterの
`raw_sha256`、実bundleの `source_sha256`、`policy_sha256`、`namespace`、`scope_id`、正確な
`approved_collisions`、非空の `approver` / `reason` を照合する。
承認はこのlabel融合だけを許可し、実人物同一性やissuerの真正性は証明しない。
CSVの元bytes/record hashとretained行は変更せず、新bundleを返す。

階層custom入力はprotocolの `identity_scope.canonicalization` に同じpolicy objectを
置いて `group_protocol.canonicalize_bundle_v2` を呼ぶ。raw階層を先に検査し、
canonical後もsource record一意性・parent整合・既存GameSignatureの
partition/role/split scopeを再検査する。許可されたhousehold/facility共有は保持する。
source recordがcanonical化で重複した場合はcrosswalk承認があっても拒否する。
後続 `validate_bundle` / `validate_assignment` はraw/canonical/crosswalkを再照合する。

private `custody.identity_v2` はraw roster、raw/canonical/policy/crosswalk SHA-256、
policy版、Unicode database版、衝突一覧/数、labelの独立性scopeを記録する。
生IDとcrosswalkの実bytesを含むため公開reportへそのまま転記しない。
`physical_people_identity_verified` はfalseのままで、hash一致から真正性を作らない。
旧snapshotへこのcustodyを後付けせず、新dataset/runとして保存する。
このadapterはZoo独自identity仕様の実装であり、外部論文の再現を主張しない。

`source_sha256` はschema・retained table実値・raw ID map・source record ID・
CSV loaderが記録した元source bytes hashを束ねる。異なるtable値や元sourceへ
同じcrosswalk承認を再利用できない。custom入力の外部出所はowner宣言のままである。
raw-map primitive単体の既定source scopeはraw rosterのみで、dataset adapterは
必ず実bundleのsource hashを渡す。後続検証でも実bundleから再計算する。

階層adapterのsource bindingはprotocol全体も含め、level別namespace・time scope・
GameSignatureが変われば古い承認/custodyを拒否する。単純なnamespace文字列一致だけで
異なる時期やrole gameへ承認を移さない。Unicode変換とcasefoldの順序は明示順に従う
（例: `ϒ` はcasefold→NFKCで `Υ`、NFKC→casefoldで `υ`）。

flat v2のsource hashには `group_unit` と外側 `group_identity_scope` も含める。
再検証は外側scopeとpolicy scopeの一致を要求し、flat/hierarchicalの明示policy object
経路では外側 `physical_people_identity_verified` をfalseとして照合する。
単位や時期を変更したbundleへ旧crosswalkを移したり、外側flagだけtrueに書き換えて
人物真正性を表示したりする入力は拒否する。

`identity_v2` custodyを持つ階層bundleはversioned policy objectを要求する。
protocolだけ旧 `canonicalization="exact"` へ変更してcustody照合を省略する入力は拒否する。
`identity_v2` のない旧exact bundleのsignature・検証動作は保持する。


## Heart Failure属性gameのデータカード（Q05-W01）

[`datasets/heart_failure.md`](datasets/heart_failure.md) は既存
`examples/heart_failure_aia.json` のtime標的、既知5列、queryのevent非可視、
release/background全13列と観測時点を対応付ける。
member属性推測、nonmemberの同target予測utility、将来のbaseline死亡予後、
survival解析の目的と指標を区別する。
この文書追加は既存JSON・adapter・TableSchemaを変更せず、
`clinical_validation=False` と凍結runを保持する。
将来のbaseline案は予測起点・horizon・event・打切り・特徴取得時点・評価人口を記入し、
未取得情報をunknownで保持する。臨床profileの実行時検査はQ05-W02で扱う。


## Group等重みの行属性評価（M04-W01）

既存AIAの予測単位とtargetの意味は `row_event` である。同じ宣言groupの
行targetが `[0,10]` または `[x,y]` でも、v1入力は受理される。
これは人物一属性の不変性検査でも、人物ごとに一つの予測へ変換するreducerでもない。
queryには `AttributeTask.known_columns` だけを渡し、targetとprivate group対応は
評価者が保持する。group labelの一致から実人物同一性や独立性を証明しない。

空でないgroup集合を G、group g 内の行集合を I_g とすると、
MAE = mean_g(mean_i(|prediction_i-target_i|))、
RMSE = sqrt(mean_g(mean_i((prediction_i-target_i)^2))) である。
カテゴリaccuracyは mean_g(mean_i(prediction_i == target_i))、errorは1-accuracy。
従って行lossのgroup内平均に対して各groupを等重みにし、group別RMSEの平均は取らない。
`target=[0,10],prediction=[0,0]` は同一group内でもMAE=5、
`target=[x,y],prediction=[x,x]` はaccuracy=0.5となる。
error `[0,0,0,4]` をgroup `[a,a,a,b]` に割り当てるとMAE=2、
RMSE=sqrt(8)であり、group別RMSEの平均2とは異なる。

各roleのmetricにある `support` はそのroleで支持を持つgroup数、
`record_support` はそのroleの行数、`correct_records` はカテゴリの行正解数である。
例えば9行全正解のgroupと1行不正解のgroupでは、accuracy=0.5、
correct_records=9、record_support=10、support=2となる。
カテゴリ予測の同点や未知カテゴリを多数決で解消する処理はなく、各行を直接比較する。
支持ゼロではsupport/record_support/correct_recordsは0、lossとaccuracy/errorはnullで、
別roleの値へ代替しない。数値metricにはcorrect_records自体を追加しない。

`rare_aggregation="any"` はgroupの一行がrareなら全行をrare部分群へ含め、
`"all"` は全行がrareのgroupだけを含める。member/nonmemberとrareの各roleで
同じ行loss式を適用する。行とtarget/IDの対応長不一致は拒否し、自動補完しない。

新規の明示group v2 AIA reportは `group_evaluation.target_semantics="row_event"`、
`group_evaluation.loss_weighting="equal_group_mean_row"` を記録する。
これは既存の平均行lossを説明するmetadataであり、数値を変更しない。
v1 reportの既存fieldと `loss_weighting="equal_group_weight_within_fold"` は保持する。
共有の `group_protocol.report_metadata` とMIA reportの意味は変更しない。
既存report/anchorから再開するときは保存bytesを検証して読み、旧reportを上書きしない。
変更したsourceは新runへ固定する。

この節と `tests/test_group_attribute_semantics.py` はZoo独自評価式の有限oracleである。
A03-W01の四claim oracleである `tests/test_study_semantics.py` の
prediction/inclusionの区別も保持する。
ここでの行予測精度はinclusion効果、実人物真正性、公式スコア、形式的privacy保証を示さない。
methodを追加接続せず、既存methodの原典再現や監査を再承認しない。


## 評価対象と変換来歴（A09-W01）

dataset-lineage-v1（親ワークスペース資料、未同梱: `../../../docs/pwscup2026/protocols/zoo_dataset_estimand_lineage.md`）は
raw頻度row・unique完全record・宣言person/visitを別の推定対象にし、
既存custodyのhash/count/位置と欠損・重複・受診選択・split・rareの順序を記述する。
Q08の同じprovenance nodeを参照する評価者側の私有viewであり、既存loaderやmetricを変えない。
元multiplicity、人物数、時刻、欠損機構が未取得ならunknownを保持する。
新schemaの構造だけから実人物独立性・実transform実行・臨床性能・privacy保証を認定しない。


## csv_v2 と dataset-semantics-v1

`csv_v2` version `2` は `params={"partitions": {"train": {"path": ...},
"test": {"path": ...}, "background": {"path": ...}}, "schema": ...,
"semantics": {"path": ..., "sha256": ..., "bytes": ...}}` を受けます。
background は separate background を使う場合に指定します。各sourceには
`source_name` と `read_options` を追加できます。従来の `csv` version `1` は保持します。

sidecar `dataset-semantics-v1` は全列の `name/scalar_kind/storage_dtype/unit/
measurement_scale/vocabulary/na_values/observation_time/target_loss`、全source roleの
同じ宣言、`na_policy`、Q07の `identity_policy` を明示します。scalar kind は
`string/integer/number/unknown`、storage は `string/category/int64/float64` です。
未知の測定意味は `unknown` のまま記録し、列名や数値らしい文字から補完しません。
`01` をstring宣言した場合は先頭ゼロを保持します。trainでstring/testでnumberという
明示宣言の矛盾は、文字列への統一前に実role付きで拒否します。CSV文字だけから元の
型意図を認証する機能ではありません。

NA policy は `keep_default_na` と `missing="reject"`、列別の `na_values` を宣言します。
stringのcategory storageは文字列として読み、語彙検査後にcategoryへ明示変換します。
int64は実storageと原lexemeの厳密整数値を検査し、中間floatによる丸めや範囲外を拒否します。
float64は宣言されたpandas binary64表現で、原十進数の厳密同値性を保証しません。
readerは宣言したsep/encoding/quoting/quotechar/doublequote/escapechar/skipinitialspaceを
使い、raw重複・空header・未宣言列とrecord幅をpandas前に検査します。QUOTE_NONNUMERICの
前走査はquote境界だけをMINIMAL相当で読み、数値変換はpandasの宣言dtypeへ委ねます。

`vocabulary` は `policy=unknown/unrestricted/closed`、型付き `values`、任意の
`codebook_ref` を持ちます。辞書は `dataset-column-codebook-v1` JSONで、column、
scalar_kind、storage_dtype、unit、measurement_scale、observation_time、
vocabulary_policy、`entries=[{"value": ..., "meaning": ...}]`、`source_refs` を照合します。
元資料のsource refsは実bytes参照として固定し、内容や臨床的真実性を自動認証しません。
unit/scaleの既知ラベルも `declared_unverified` です。

各列のtarget lossは従来scorerに合わせnumeric=`mae`、categorical=`error`を必要とします。
未知の測定尺度でもこの計算定義は保存し、臨床的・順序尺度上の妥当性へ換算しません。
全roleの検証後にQ07 `deduplicate_v2` を呼び、concatによる型昇格を挟みません。
`custody` はsidecar原bytes hash、正規化semantics hash、辞書・CSVの読込hash、
adapter版、各列loss/尺度、明示identity policyを保持し、prepareがplanへ保存します。
不一致はloader段階で拒否し、新規runのartifact公開へ進みません。既存runのsource、
sidecar、辞書、CSVが変わる場合は新runを作り、過去のreceiptやanchorを書き換えません。

V2 rejects NUL in decoded header cells and logical data fields before pandas; UTF-16 byte zeros remain valid. Oversized JSON integers unsupported by the pinned runtime produce a structured semantics/source-role rejection. Legacy CSV behavior remains unchanged.


## Adultの公式分割とunique-record表（Q02-W02）

[Adultデータカード](datasets/adult.md)は、配布元のtrain32,561/test16,281、
unknown除去benchmarkの条件、既存runの全15列dedup後32,537/16,253、
手作りfixtureと現sourceの静的確認を区別する。`?`を保持し、incomeの末尾periodを一つ除き、
train優先で完全recordを保持する。`fnlwgt`は可視numeric特徴で、評価weightへ自動転用しない。
projection値が同じでもfull-source IDは別のまま保持し、人物IDや人物非交差を認定しない。
元ZIP/memberのhash・権利取得票とQ08/A09への対応、未登録の来歴と未再計算の現151件数を明記する。
Adult専用loaderはcsv_v2の意味sidecar・strict header/lexeme検査へ自動移行しない。
