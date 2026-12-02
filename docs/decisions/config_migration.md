# 非破壊のconfig schema移行 — Y03-W02

状態: **decision-only / 2026-10-20**。Zoo独自の入力・再開契約を対象とする。
現在この決定で登録・実装・承認したsource→destination pairはない。
`shadow-zoo-config-migration-v1` は以下の**変換receiptの新仕様案**であり、
実在するwriter、validator、CLI command、汎用migrate APIの名前ではない。
現在のruntime reader、公開signature、正常値、label順序、拒否guardを変更しない。

## 1. 決定と対象

移行は、利用者が指定した元configのbytesを読む操作から、**別pathのJSON**と
**別pathの変換receipt**を作る操作として設計する。変換されたconfigで実験する場合の
output rootも新しくする。元config、旧run、旧checkpoint、plan/lock、anchor、leaf、
prediction、report、既存の変換receiptや監査receiptは変更しない。
旧runは保存した旧source・依存環境・元のanchorでのみ再開する。

[configuration](../configuration.md)の四層を維持する。配布版`0.1.0`、adapter/method版、
入力schema tag、source/environmentのidentityは別である。同じschemaや同じ配布版でも、
sourceや環境が違えば既存runの再開条件を満たさない。hashの更新やtagの差替えは監査ではない。

pairは単なる末尾番号でなく、入口・sourceとdestinationの正確なtag・必要なchild契約・
transform revision・前提と意味差分を合わせて決める。未知tag、未知pair、未知field、
欠損来歴、未対応childは拒否し、出力configも成功receiptも作らない。
outerが既知でも、childの未知版を削除・v1扱い・別readerへの迂回で吸収しない。

出力configとreceiptのpathは非存在を要求し、同じbytesがあっても上書き・既存成功扱いにしない。
元ファイルまたは旧runへのaliasとなるpathも使わない。既存runを移行先outputに指定しない。
将来のwriterは専用のexclusive publicationを検証する必要がある。
既存`artifacts.publish`の「同bytes既存leafは許す」規則を、そのままこの新規file拒否契約の
実装と見なしてはならない。途中失敗の部分ファイルを成功扱いせず、再実行で旧成果物を直さない。

## 2. 変換receiptの閉じたfield契約案

以下は将来のpair固有writer/readerを設計する時の必須field。
この文書だけでreceiptを実行認可のsealにしない。実JSONの値・path・hashは具体pairの着手時に固定する。

| field | 型・意味 |
|---|---|
| `schema_version` | 正確に`shadow-zoo-config-migration-v1`。config tagとは別 |
| `status` | `converted` / `already_target` / `rejected`。成功・非変換・拒否を区別 |
| `source` | `{config_path, schema_version, child_schemas, sha256, bytes}`。`sha256`は元fileのraw bytes。`child_schemas`は正確なJSON pointerとtagの配列で宣言順を保持 |
| `destination` | `{config_path, schema_version, child_schemas, sha256, bytes}`。変換後に保存するraw bytesのhash。未作成ならpath/hash/bytesはnull、予定tagとchildは合意したpairだけを記録。未知版を推測しない |
| `transform` | `{id, revision, source_bindings}`。revisionは固定した実装revision、bindingsは実際のtransformとhelper/asset/lockの`{path, sha256, bytes}`。実装がない段階はnullで実行済みとしない |
| `field_differences` | 下記の完全な型付き差分配列。無変更なら空配列 |
| `explicit_semantic_choices` | `{pointer, choice, reason, decision_ref, effect}`の配列。利用者が明示選択した意味変更とその根拠を省略しない。無選択は空配列であり推測補完の許可ではない |
| `invariants` | 第3節の各不変量について`{name, source_evidence, destination_evidence, result, reason}`。resultは`equal` / `different` / `unknown`。証拠不足をequalにしない |
| `validation` | `{pair_spec_ref, source_review_ref, setting_bindings, focused_results, meaning_preserving, execution_authorized}`。参照はpath/hash/bytesで固定。未実施結果はnullまたは空配列と理由を残す。`execution_authorized`はこのreceiptではfalse。実験実行の認可は別に行う |
| `new_output` | 新runの明示path、または未実行/非変換ならnull。旧rootや旧anchorを修正する指定は不可 |
| `reason` | 非変換・拒否・保留の正確な理由。成功時も意味差分の説明を省略しない |

`field_differences`の各要素は`{pointer, operation, before, after}`。
operationは`add` / `remove` / `replace`、pointerはRFC 6901の`~0`/`~1` escapingを使い、
rootは空文字列とする。before/afterはそれぞれ
`{present, json_type, value_sha256, value_ref}`。
`present=false`とJSON nullを区別し、存在する値のtypeは
`null|boolean|integer|number|string|array|object`、不在のtype/hash/refはnullとする。
`value_ref={config_path, config_sha256, pointer}`で保存元の正確な値を再読できるようにする。
個票や秘密値を公開logに複写せず、必要なprivate入力の保管場所とhashを結ぶ。
将来のpair固有parserは重複object keyと非有限数値も拒否し、型やfieldを失ってから差分比較しない。
これは既存`artifacts.read_json`に重複key拒否を追加済みという説明ではない。

差分は単なる「変更あり」hash一覧ではない。全追加・削除・型/値変更、array長と順序変更、
object/array構造変更を型付きnodeごとに列挙し、元/先の完全JSONと照合して漏れがないことを確認する。
object key順だけの違いはraw bytes差として別記できるが、semantic field差分を偽造しない。
`1`と`1.0`、booleanと整数、欠落とnull、列やoutputsの順序を同一視しない。
raw file hashとfragment hashを区別する。`value_sha256`は、
`{json_type: TYPE, value: VALUE}`をkey順ソート・UTF-8・ensure_ascii=false・
有限JSON値のみ・compact separators・末尾改行なしでencodeしたbytesのSHA-256と定義する。
元fileの空白や数値の字句表現はraw hashが別に保持する。
fragmentのhashだけで意味の一致・監査の完了を主張しない。

拒否は診断だけでよい。拒否receiptを残す設計なら、上の同じ閉集合を使い、destinationは未作成、
未確認の証拠はnull/unknown、成功を示すfieldはfalseとする。拒否の記録先にも既存file拒否を適用する。
`already_target`は検査した入力自体をsource/destinationの同じraw hashで参照し、
新config・新output・新研究観測を作らない。新しいreceiptを任意に残す場合も別pathにだけ書く。

## 3. 意味不変量と明示選択

| 不変量 | 比較する実際の意味・場所 |
|---|---|
| task | `/task`、MIAの所属推定とAIAの属性推定、world/lifecycle game。MIA→AIAやgeneralize→runを自動互換にしない |
| 可視列 | datasetのordered schema、AIAの`/attribute/target`と`known_columns`、背景のepisode/separate、queryに渡す列とtruthの分離。列名だけで権限を推定しない |
| 学習/選択/校正/確認role | runの`fold_counts={fit,calibration,evaluation}`とgeneralizationの`training_permission`/各world.role、bayes/crossのdevelopment/confirmationをそれぞれ保持。`evaluation`を勝手にselection/confirmationへ改名しない |
| baseline・出力identity | `/baseline`とgenerator/attackのordered outputs、method名・family・比較対象。別methodへの置換は変換ではない |
| seed | partition/processing、dataset内seed、world seed、generalization seed、matrixの外部seed軸、明示method子seedを値・型・役割・namespaceごと保持。省略seedを新しく発明しない |
| row/group単位 | split・membership・query・score・FPR・rare集約、group mean/maxとany/all。group ID/hierarchy・entity namespaceをrow番号から補わない |
| source ID・来歴 | source partitions、dataset bytes/custody、元record ID、world人口ID、fit/selection/calibration/confirmation間の分離。名前の一致は同一母集団や独立性の証拠ではない |
| audit setting key | 実際のmethod/parameters/schema/task/profileと完全setting identity、原reviewのsource bindings。新sourceに旧票のhashだけを差し替えず、旧票を保存して新票へ全設定を束縛 |

source IDや実際の列・dataset custodyはconfig外にある場合がある。JSONがparseできるだけではこれらの
不変量は証明できない。元のartifact/owner証拠を参照できなければ`unknown`とし、推測しない。
本作業はdatasetを読込まず、4例のsource ID生成・split・学習・校正を実行していない。

自動で意味保存を認められるのは、合意されたpairで全不変量がequalと証拠で示され、
field/defaultの差が意味を変えない場合だけ。既定値補完で可視列・権限・単位・seed等が変わるなら
自動移行不可。`different`/`unknown`を消す目的でfieldやauditを削除しない。
意味変更を利用者が選ぶ場合は`explicit_semantic_choices`と承認された新gameの決定を記録し、
`meaning_preserving=false`とする。その内容を自動互換・旧runの続きとは呼ばない。
具体pairの意味差分と新gameの権限・全設定レビューが未確定なら拒否/保留であり、
明示選択欄があるだけで変更が認可されるわけではない。

## 4. 実在する4 run例への適用

以下は同梱JSONの読取対応で、どの例も変換・実行・新監査は行っていない。
4例のpartition/processing seedはそれぞれ`26101202`/`26101203`。
可視dataset列の順序はすべて`[amount, age, region]`、numericは`[amount, age]`、categoricalは`[region]`。

| 元JSON / source schema | 保持すべき具体値 | 自動化しない差分・現在の結果 |
|---|---|---|
| `examples/synthetic_mia.json` / `shadow-zoo-mia-v1` | task=`release_mia_row`、baseline=`full_distance`、dataset seed=`26101201`。全可視列のMIA query、fit/calibration/evaluation folds | AIA化はqueryからageを隠し属性損失を新設するgame変更。対応pair未登録なので拒否 |
| `examples/synthetic_aia_numeric.json` / `shadow-zoo-aia-v1` | task=`release_aia_row`、target=`age`、known=`[amount,region]`、background_source=`episode`、baseline=`background_constant`、dataset seed=`26101201` | known列の並べ替え・targetのquery混入・separateへの変更を補完しない。対応pair未登録なので拒否 |
| `examples/synthetic_mia_group.json` / `shadow-zoo-mia-group-v1` | task=`release_mia_group`、group=`{aggregation:mean,rare_aggregation:any}`、baseline=`full_distance`、grouped_synthetic seed=`26101321`、rows_per_group=`3` | row化、mean→max、any→all、group-v2 hierarchyの推測は別の単位/意味。対応pair未登録なので拒否 |
| `examples/synthetic_aia_group.json` / `shadow-zoo-aia-group-v1` | task=`release_aia_group`、target/known/background/baselineは上のrow AIAと同じ、group=`{aggregation:mean,rare_aggregation:any}`、dataset seed=`26101321`、rows_per_group=`3` | group属性lossとrow lossを同一化しない。v2のGameSignature/権限/identityは別途明示。対応pair未登録なので拒否 |

全例の`fold_counts`は`{fit:2,calibration:2,evaluation:2}`。これは4つの一般roleを新設する指示ではない。
source IDはdataset owner側のbundleにあり、このJSONだけから証明済みとしない。
MIA/AIA、row/groupの相互tag差替えやbaseline置換を「バージョン更新」とはしない。

## 5. nested workflowの対応

| 元例またはreader | childと意味の境界 | 判断 |
|---|---|---|
| `configured_mia_matrix.json` | outer=`shadow-zoo-matrix-v1`、`/base/schema_version=shadow-zoo-mia-v1`。baseにはrun seedなし。`/partition_seeds=[26101601]`、`/processing_seeds=[26101611,26101612]`を展開cellへ追加する契約 | outerだけ更新してchild版を免除しない。軸の順序、method parameter path、全cell identityを保ち、baseへ勝手にseedを補わない |
| `generalization_mia.json` | outer=`shadow-zoo-generalization-v1`。worldsのfit/selection/calibration/confirmation、population、world seed、`seed=261013`とlifecycle specを保持。権限はfit/selection=`[membership]`、calibration=`[nonmembership]`、confirmation=`[]` | v1はexecution fieldを受けない。runへ平坦化して権限やmodel lifecycleを失わせない |
| `release_study.json` | outer=`shadow-zoo-release-study-v1`、`/base/schema_version=shadow-zoo-generalization-v1`。attribute/utilityとrelease_scenarios/paired targetの介入を保持 | baseの未知版を消さず、AIA study v2への暗黙dispatchをしない。単発releaseへ置換しない |
| `bayesian_mia.json` | outer=`shadow-zoo-bayesian-search-v1`、`/development`と`/confirmation`はmatrix-v1、各`/base`はmia-v1。optimizer/objective、role別dataset・外部seedと選択封印を保持 | developmentのevaluationを確認成績へ移さない。全childを別々に照合し、未知childは未対応 |
| `cross_evaluation.validate_config`（同梱JSON例なし） | outer=`shadow-zoo-cross-evaluation-v1`、必須execution、`/tasks/*/config`はmodeに従いbayes-v1またはfixed-v1。fixedは両roleのparametersが空、各roleはmatrix-v1/base run | outer tagだけで任意childを許可しない。存在しない同梱例を実行済みとしない。deferredのreason/next_execution_conditionも落とさない |

outer parse成功と全child検査の成功は別。matrix/bayesのrun childは展開・prepareで、
study-v1のbaseはgeneralization prepareで確認される。文書照合を全階層の副作用なしvalidate機能とは呼ばない。
AIA study-v2、明示group-v2、別protocolの存在は、上のv1からの変換pairを定義したことにならない。

## 6. 具体transformを始める条件と再適用

1. 必要なsource/destination tag、入口、全child、必須/任意field、完全な意味差分、
   受け付けるfield/default、保存する型・順序と拒否理由をpair固有の決定で合意する。
   これは別手法の成否や性能を待つ条件ではない。method catalogの追加や評価を妨げない。
2. 元configと参照入力のbytes/来歴、不変量の証拠、曖昧fieldへの利用者選択、
   transform revisionとhelper/asset/lock、全具体setting/source bindingsを事前に固定する。
   入力/出力版または意味差分が未定ならgeneric converterを先行実装しない。
3. そのpairのtransformとfocused validationを新しい別workで実装する。
   旧入力不変、既存出力file拒否、未知版/field/欠損来歴/child拒否、型・配列順・seed・権限の保持、
   defaultで意味が変わる場合の停止、失敗時に成功receiptを出さないことを検証する。
   共有計算でも接続する全settingを変更後source reviewへ結ぶ。
4. 同じtransformを再適用した入力が既にdestination版なら、pairがその厳密検査を定義している時だけ
   `already_target`を返すか、明示拒否する。新config/outputを作らず、版を再び上げない。
   タグ一致だけで未知field/childや欠損来歴を免除しない。
5. schemaが同じ既存v1をno-opで再serializeしてraw hashだけを変えたものを、新しい研究runや
   新しい独立観測として数えない。単なる表示変更はこの未定pairを実装した証拠ではない。
   `converted`、hash一致、receipt発行だけでsource-bound監査を完了扱いしない。
6. 新config・新outputと変更sourceの全設定レビューを経て初めて新runを実行する。
   静的照合で残る数値/backend/lifecycle/interfaceの不確実性には、そのpairのfocused監査を追加する。
   旧expected hash、source、anchorを編集して再開guardを回避しない。歴史runを再封印する手順は設けない。

同bytesのinput移動、output rootの移動、machine/依存環境の変更は、それぞれ別のcaseである。
この決定はrelocationの許可やmodel state codecではない。同bytesでもpath/source/env契約が異なれば
旧run再開を約束しない。JSON model-stateの明示pairはAA06-W02、入力移動はY07-W02の担当範囲であり、
ここから任意state/native codecやhost移動を認可しない。source同一も独立人口の根拠にはならない。

## 7. 根拠sourceと更新条件

Y03-W01完了record（sequence 157）のreader viewを先行契約として参照した。
本決定の原典は`themes/Y.json`のY03-W02および`WP-resume_contract-03`で、外部論文の再現ではない。
以下は2026-10-20に読んだ実sourceのfile bytes。symbolのASTは別のsource-bound作業票へ記録した。
writer/readerの実行やモデル監査を行ったという表ではない。

| 相対path | 閲覧した主なsymbol | SHA-256 |
|---|---|---|
| `artifacts.py` | `json_bytes, fingerprint, read_json, publish, reference, checked_reference` | `d18432611ecf60685c8861b07ec6ddfc65058b5971476da8e4ae9490a764d6f6` |
| `runner.py` | `validate_config, source_files, source_contract, adapter_contract, environment, prepare, score, _stage, run` | `bf00c7a2add4586fd24a9bd5417b64e4cd392fce3ee7719cd009e47931948e9c` |
| `experiment_matrix.py` | `_seeds, _assign, expand, run` | `d92893d35ec12077af8aeded906a594c424d7b5d7ef96545a10f1a9f59b9082e` |
| `generalization.py` | `validate_config, _sources, _identities, prepare, run` | `a6cc2d80cd837f35742cf19bd72972ddb85b8b95664c64ad79d31e99418e876d` |
| `release_study.py` | `validate_config, run` | `b6b47679fdf4ec1acb03f6f7fbd09c96053ed7bcb4888bbc47b23077ba1b5379` |
| `bayesian_search.py` | `validate_config, candidates, run` | `a3907b18906746fdca3543c346bad0ecfb54e016c17ebeb5aa31f6f1037135d4` |
| `cross_evaluation.py` | `validate_config, task_settings, run` | `862b2ad1bbbef59437e28ce1a320f28d810ab4d2a6be7766c01f923e9c5fbd9e` |
| `contracts.py` | `TableSchema, AttributeTask, Adapter, DatasetBundle` | `7534215476d667fb2bc023683d26f7b13111bf8d1a3997e4d770797350d2e805` |
| `method_audit.py` | `MethodAudits` | `059397e7314197158eb9855f8fd7d01e59acd68142aa3981554b7fbd0e2f2535` |
| `group_protocol.py` | `GroupProtocolV2, validate_setting` | `b6b3024ffdcb01f3e497473071f5bad9c41663bb5d38f64c8b215bdccf9bcddb` |
| `study_contract.py` | `GameSignature` | `fb904919fef1a5baeea987bd3bc30871cb57d245fe062207f4a1499f8ff89be1` |
| `aia_study.py` | `validate_config, run` | `834ed2f953c99f4e6c2101fbdb53cdf0f221ee201f56c0866d72cdb801cdaf25` |

現在のpair未指定は実際の未解決事項であり、一般的な変換を実装済みに見せる理由にしない。
公開版の互換promiseや利用者数は未確認のまま保持する。新しい具体pairが合意された時にだけ、
そのfield・child・意味差分、変換receiptと検証仕様を更新する。
