# 学習状態の期待契約と信頼主体

AA01-W01の決定記録。`shadow-zoo-model-state-v2` の文書仕様であり、
現行 `contextual.ModelState`、reader、factory、codec又は接続を実装したという意味はない。
原典はZoo独自のAA01要求、統合backlog、実sourceと
[三層の監査契約](method_audit.md) である。無関係な論文の再現とは分類しない。
本unitでは学習、予測、model roundtrip、test suite、wheel buildを実行していない。

## 現在の保証と三層への対応

現 `TrainingProvenance.validate` は許可されたrole文字列、非空で重複しない
population/lineage宣言、入力hashの小文字16進64文字等を検査する。
populationとlineageの要素数一致、実入力bytesとの一致、fitの実施又は人物の独立性は検査しない。
`ModelState.validate` はその検査に加えてmethod IDと `TableSchema` の一致を検査する。
payloadは `Any` のままである。frozen dataclassも内側のdictやestimatorを不変にしない。
`methods.api.predict_profile` のmodel検査は各branchの既存呼出位置にあり、
全headへのv2検査があると読み替えない。実入力hash、学習role、固有head条件は
READMEに記すとおり接続側の責任である。

`generalization._task` はplan、入力receipt、保存出力とsealを結ぶ。
`fit_attacks` は許可したfit/selection worldのfeatureとtruthを明示的に読み、
`predict` は確認側の可視featureと保存modelを読む。これはrunner内の保護であり、
外から持ち込んだ任意modelの横断的なbindingや真正fitの認証とは異なる。
`learning.fit_logistic` はregularizationをsklearnの `C` へ渡すが返却dictには
その設定を保存せず、予測はmean/scale/coefficient/interceptを読む。
同じ幅のfeatureだけでは列の意味は分からない。selectorも元scoreの選択であり、
自動的にprobabilityへ変換されたとは扱わない。

| 層 | この契約との関係 |
|---|---|
| setting | method/version、schema/task、parameters、feature/outputの意味、前処理policy、codec要件を決める。実入力値や学習済みweightsはsetting identityに入れない |
| source-bound比較 | 具体settingへの適用、原資料、実装・依存・backend閉包と必要なdynamicをレビューする。新bytesへ旧source承認を移さない |
| run/state | 実際のfit入力順、population/lineage対応、実seed、前処理/weights/payload、custody、実source/環境を封印し、別保持した期待契約と照合する |

## 発行者・保持者・確認者

trusted fit主体はデータowner又は許可されたtrainerであり、評価者がその主体と入力権限を
事前に信頼している場合に限って発行記録を採用する。アップロードcallerが自分で記した
issuer名や公開keyは、その信頼を作らない。評価者はtask/setting/許可入力/実装の期待値を
callerのmodel manifestとは別に保持し、fit完了後は信頼経路で受けたpayloadの期待値も保存する。
fit結果を事前に予言する必要はないが、検証時に未信頼payloadから期待値を作ってはならない。

```mermaid
flowchart LR
    O[owner: 許可入力と権限証拠] --> F[trusted fit: 実際に読むbytesと表を採取]
    E[evaluator: task・setting・sourceの独立期待値] --> F
    F --> P[codecで得たpayload bytesとfit receipt]
    F --> C[信頼経路の発行記録]
    C --> H[evaluator側の期待契約保管]
    U[callerのstate・manifest・artifact] --> V[verify: 実体再hashと期待値比較]
    H --> V
    P --> U
    V --> D[一致した明示v2入口だけpredict/sample]
```

この図は役割の契約であり、署名、key管理、OS隔離又はネットワーク認証の実装ではない。
同じプロセスでcallerが期待値保管を変更できるなら、この信頼分離は成立しない。
hash一致はbytesの整合を示す。fit実施、教師の正当性、原典への忠実性、性能、DP、
人物又はpopulationの独立性を証明しない。truthやowner私有metadataはtrusted側に保持し、
bindingのために攻撃callableの可視入力へ追加しない。

## v2共通形式とdigest規約

予定正本は `model_state.py` の `ModelBinding` / `BoundModelState`、
型別codec正本は `model_codec.py` とする。H05の共通互換facadeやO10のgenerator adapterは
このcoreを参照し、別の競合digest/BoundModelStateを作らない。
field表は設計上の厳密なroot field rosterである。全field必須、未知root/nested field、
未知schema/version、重複JSON key、誤った型、欠落、非有限数はv2読込時に拒否する。
仕様上openなmapはparameters等の登録された具体schemaがkeyと型を定義する。
未登録の拡張fieldは将来versionで定義し、現在のreaderが黙って捨てない。

canonical metadataはJSON互換のdata-only値とし、UTF-8、`sort_keys=True`、
`allow_nan=False`、Python JSONのdefault escaping/separatorsを用いる。
object key順だけを同一視し、array順、1と1.0を区別する。plain scalarは
str/bool/None/整数/有限binary64で、metadata整数は `[-(2**53)+1, 2**53-1]`、
整数fieldのboolは拒否する。AA06の予定v2 encoderと同じく負zeroは+0.0へ正規化する。
このmodel metadata規約でG01の旧setting artifactやv1 hashを再計算しない。
`repr`、`hash(object)`、
install先絶対path又はestimator表示文字列をstate identityにしない。
kind別payload構造、dtype/shapeと有限値の再帰検査はAA06の版付きcodecで実装し、
この決定記録だけで任意JSONがcodec適合したとは扱わない。

SHA-256は全64文字の小文字16進で保持する。`*_sha256` は表に指定する対象だけのdigestであり、
metadata自身のdigestを自分のhash対象へ入れない。envelopeの `binding_sha256` は
同fieldを除いたroot metadata全体のcanonical bytesから計算する。
payloadと外部artifactのbytesは別にhashする。parameter等の意味digestとfile生bytesの
digestを同じ欄に混在させない。参照はroot metadata内に展開したdataと一意に対応させる。

`ArtifactRef` の厳密fieldは `kind`、`locator`、`bytes`、`sha256`。
kindは具体schemaで許可したartifact種別、locatorは私有store内の論理参照、bytesは非負整数、
sha256は取得した実bytesのhashとする。URLやpathの文字列そのものは内容hashにしない。
解決不能、欠落、サイズ/hash違いは拒否し、別artifactへfallbackしない。
table意味hashは別の `TableObservation` に `canonicalization_id/version`、
`schema_sha256`、`row_count`、`table_sha256` を持つ。実際にfitが読んだ順序付き表の
列順、値の型、欠損、行順を版付きcanonicalizerがどう表現したかを固定する。
生CSV hashとparse後表hashは両方を残す。曖昧な文字列化や丸めにより型情報を失った後で
元の値を復元したとは表示しない。Q01/Q07のidentity用canonical表現が目的を満たすかを
後続のsource-bound比較で確認し、無条件にfit payload codecと同一視しない。

## 全fieldの責任表

各digestの生成者は表の「生成者」一者に固定する。検証者は指定対象の実体を再取得して
再計算し、評価者側の独立期待値と比較する。「期待参照」はmodel manifest自身から作らない。
構造digestの生成者はtrusted fit factory、事前setting digestの生成者は評価者の
setting builderであり、両者が同じ値を期待することも別途照合する。

| root field / 子field | 値・digest対象 | 生成者 | 独立期待参照と確認者 |
|---|---|---|---|
| `schema_version` | 固定 `shadow-zoo-model-state-v2` | trusted fit factory | evaluatorの選択版。v2 readerが完全一致を確認 |
| `method_id`, `method_version` | 宣言された計算のID/操作版 | trusted fit factory | evaluatorの期待setting。binding verifierが比較 |
| `setting_ref` | G01の具体setting artifactの実bytes | evaluator setting builderがartifact/refを発行 | verifierが別保持したsetting refと実bytesを照合 |
| `schema`, `schema_sha256` | `TableSchema` のordered columns/numeric/categoricalを含むcanonical schema object | trusted fit factory | verifierが期待schema object/digestと比較し再hash |
| `task`, `task_sha256` | 版付きgenerator/MIA/AIA/domain task。target、既知列、label種別、単位等の宣言を含むcanonical object | trusted fit factory | evaluatorの期待taskとverifier。targetの実truth値は対象外 |
| `domain_profile`, `domain_profile_sha256` | clinical/domain schemaの意味・単位・role/configを含むcanonical profile。非clinicalは登録されたnot_applicable tagと理由 | trusted fit factory | evaluatorのH05等の期待profile object/digestとverifier。clinical profile producerの未実装を非clinical bindingの前提にしない |
| `parameters`, `parameter_sha256` | fitに実際に渡した検証済み全parameter snapshotのcanonical bytes | trusted fit factory | evaluatorの許可parameter object/digestとverifier。regularization等をpayloadから推測しない |
| `fit_randomness` | seed policy、実effective seed/stream参照。未使用は明示 `unused` | trusted fit factory | evaluatorのrun期待値とverifier。seedはrun属性でsettingへ混ぜない |
| `inputs` | 次節のordered input records。role、実artifact、表観測、行対応、権限証拠 | trusted fit factory | owner/evaluatorの許可入力一覧とverifier。参照artifactのSHAは発行時に実bytesから計算し検証時に再計算 |
| `population_lineage` | 次節の対応recordsと根拠refs。単なる二つの同長配列ではない | trusted fit factoryがownerの宣言を採録 | evaluatorがownerの独立保持記録と対応を照合。独立性の科学的主張は別レビュー |
| `runtime_closure`, `runtime_closure_sha256` | ordered source/dependency/backend manifestのcanonical bytes。各leafは実source/配布bytesのArtifactRef、版、role、symbol/ABI、宣言state refs。依存lockの実bytes/refとhashも含む | trusted fit側source collector | verifierがsource-bound reviewの許可closureと実稼働環境の再採取値を照合。未宣言依存の完全探索を自称しない |
| `feature_contract`, `feature_contract_sha256` | ordered feature/descriptor、dtype/shape、計算source、前処理policyと必要state refのcanonical契約 | trusted fit factory | evaluatorのAA02/H05等の期待feature契約とverifier。無名配列の幅一致で代用しない |
| `output_contract`, `output_contract_sha256` | target/class順/positive class、方向、単位、link、scale、shape、tie/fallbackを含むcanonical契約 | trusted fit factory | evaluatorの期待output契約とverifier。scoreを勝手にprobabilityへ昇格しない |
| `codec_id`, `codec_version` | 登録された型別codec名と版 | trusted fit factory | verifierが許可codec roster/expected kindと照合し、payload構造を先に検査 |
| `payload_ref`, `payload_sha256` | codecが出力した保存payloadの正確な実bytes。ref.sha256とpayload_sha256は同値必須 | trusted fit factoryがcodec出力後に計算 | verifierが実bytesを再hashし、信頼経路のfit完了記録に保存された期待payload SHAと比較 |
| `custody` | 次節のissuer、permission、fit receipt、expected-store参照、公開範囲と証拠refs | trusted fit factoryがowner/evaluatorの独立記録を参照して発行 | evaluatorの信頼policyとverifier。callerの自己申告で信頼主体を増やさない |
| `binding_sha256` | このfieldを除くroot metadata全体のcanonical bytes | trusted fit factory | verifierが再計算し、独立保持したfit完了binding SHAと比較。自己整合確認だけなら真正性はunknown |

各contract objectには登録schema/versionを必須とし、未知又は証拠不足を空objectで通さない。
feature契約が意味上ないgeneratorは、登録されたgenerator profileが認めた
`not_applicable` tagと理由を使い、そのtagもhash・期待比較に含める。
featureが不明なlearnerを同じtagへ逃がさない。出力schema/scaleはgeneratorにも必要である。

`inputs` の各recordは `input_key`、`position`、`role`、`artifact_ref`、
`table_observation`、`row_alignment_ref`、`permission_ref` を持つ。
positionは0からの連続整数でarray順に一致し、input_keyは一意。
roleはfit_member、fit_background、fit_parent、fit_features、fit_labels、
fit_preprocessing又は明示登録されたcalibration等のprofile別許可roleとする。
同じroleの複数worldは異なるinput_keyで順序を残す。実入力を読まないnot_applicable欄も
profileが明示許可したtagであり、必要な教師/行対応を省略する理由にはならない。
教師とfeatureの行対応、parentとmemberの対応、前処理stateのfit入力refsは
行対応artifactを再検証する。秘密のsource/person IDをattack側に渡さない。

`population_lineage` は `input_key`、`population_id`、`lineage_id`、
`relation`、`evidence_ref` の対応record配列とする。relationは登録された
source/derived/subset/shared等の意味を持ち、参照input_keyが存在すること、空ID、
同一recordの重複、矛盾する対応、根拠不足を検査する。
二人口P1/P2が共通収集lineage L0から来るrecords二つも、人口P1に別release lineage
L1/L2を対応させるrecords二つも表現でき、人口数とlineage数の一致は要求しない。
意味上有効かはownerの証拠と期待task次第であり、名前が違うだけで独立とはしない。

`custody` は `issuer_id`、`trust_policy_ref`、`permission_ref`、`fit_receipt_ref`、
`expected_contract_store_ref`、`visibility`、`evidence_refs` を持つ。
visibilityはprivate_owner/private_evaluator/public_releaseの登録区分。
fit receiptは実入力records、実parameters、実source/環境、出力payloadを結ぶdata-only記録である。
expected storeをmodel artifact内の相対fileで指しただけでは独立保管にならない。
`expected_contract_store_ref` は信頼主体と保管policyの不変descriptorを参照し、
今回のbinding SHAを含む可変な期待record自体をrootからhash参照しない。
fit receiptはbinding SHAを逆参照せず、完了binding SHAは評価者の別recordへ後から保存する。
これによりself hashや循環するartifact hashを要求しない。
permissionはAA05のteacher/input role許可、公開範囲はowner policyに照合し、
raw records/weights/owner labelsをpublic releaseへ自動同梱しない。

## 検証の順序と三形態

明示v2入口は未知field/versionとref構造を検査し、許可codecによるload-time構造検査、
実payload/artifact hash、独立期待method/schema/task/parameters/source/feature/output/role、
population-lineage/custodyを照合してからhead/sampleを呼ぶ設計とする。
検証に必要な外部資料が未取得ならunverified/unsupported理由を返す仕様であり、
旧APIへ切り替えたり別推定器を代用したりしない。エラーの公開診断にはfield名と
artifact digestを使い、私有行値やteacher labelsを含めない。

| 形態 | 検証できる範囲と追加条件 |
|---|---|
| raw dict | 登録JSON codecでencodeした専有bytesの構造・値域・digest・期待契約を照合する設計。元dictへのalias変更や任意objectをreprした値は証拠にしない。codec実装/alias検証はAA06/AA10で行う |
| live estimator | 現v1はpayload参照を保持できる。v2ではbackend固有のsource/依存/feature/class/state観測、保存codecとclone/read-only又は専用instance policyが必要。Python object identity、pickle/deepcopy成功だけでは安全性も不変性も認めない。未監査nativeはstrict経路でunsupported、catalogには必要資料と次条件を残す |
| 保存artifact | 実bytes、typed codec、全参照と独立期待値を検証する設計。metadata-only sidecarはweights/transformer/optimizer等が必要なのに欠けたnative stateを復元しない。generatorのcomplete/failed、sample-onlyか再学習可能か、全weights/前処理refsはO10 profileが追加検査する |

H05のclinical profile/setting/feature/依存差とO10のgenerator固有rolesは共通core上の
domain profileで宣言し、別封筒へ競合実装しない。empirical/logistic/selectorのJSON stateを
初回codec実装候補として残すが、この文書はcodecを完成させない。
native codecには原実装・元artifact・class/特徴・依存/安全性資料と個別監査が必要である。
不足時も方法catalogから削除せず、未取得資料、担当work、次の取得/接続条件を残す。
新機構を既存方法の失敗待ちにせず、資源測定は実行batch/concurrencyの決定に使う。

## 同schema・同methodの静的な三反例

下表は文書上のfield追跡fixtureであり、実装済みvalidatorを呼んだ結果ではない。
全例は同じmethod/version/schema/taskを宣言し、変更対象以外の値は固定する。
完全なv2 instanceを省略fieldから作るhelperではなく、期待側と観測側の相違を示す射影である。
具体bytesと全64文字のSHAはsource-bound reviewの `static-cases.json` に固定する。

| fixture | evaluator側の独立期待 | 観測側 | v2で拒否するfieldと根拠 |
|---|---|---|---|
| AA01-payload | trusted fit完了記録のpayload bytes `{"coefficient":[1.0]}` のSHA | 一byteだけ変えた `{"coefficient":[2.0]}` を再hashした自己整合manifest | `payload_sha256` / `payload_ref.sha256` が期待payload SHAと異なる。metadata自己整合だけでは通さない |
| AA01-parameter | 許可parameters `{"regularization":1.0}` のcanonical SHA | `{"regularization":2.0}` のcanonical SHA。payload係数自体が偶然同一でもよい | `parameter_sha256` とparameters objectが期待設定と異なる。payloadだけの比較で代用しない |
| AA01-source | 許可closureのsource leaf bytes `source-A` とそのmanifest SHA | leafを `source-B` へ交換してmanifest SHAも更新 | `runtime_closure_sha256` とsource leaf refが許可closureに不一致。同じsymbol名やsource_contract文字列では通さない |

各例の観測側が新payload、parameters、source、manifest、binding hashを全て整合させても、
期待側の独立記録を変えられない限り拒否できる。独立期待値がなく、callerが期待値も
自分で供給した場合は三例とも `authentication_unknown` であり、真正fitと認証できない。
この未知状態をhash照合成功によって認証済みへ昇格しない。

正当な転移は、元fit入力/role/来歴を保持し、転移先taskへの利用をowner/evaluatorが
明示許可し、feature/output/parameter/source条件と変換artifactをレビューした新期待契約で
比較する操作である。学習人口と予測人口が違うだけでは不正としない。
反対に、同じ列名・shapeでもtarget単位、positive class、QI、feature順又は許可roleが
期待taskと違えば、そのtaskのv2入口で拒否する。これは方法自体に研究価値がないという判断ではない。

## 互換性、移行、後続の受入

現 `ModelState` とfeature-only APIの署名、v1設定、元計算と正常値/順序は保持する。
v2は別entry/schemaの明示選択とし、legacyを自動承認しない。
旧checkpointでsource/feature/target/permissionが不明なら `legacy_unknown` のまま記録する。
元資料なしにfeature名、class、target、学習role又は元の正則化値を補完しない。
明示変換をする場合も元artifact SHA、変換revision、新契約を別artifactに保存し、
純粋変換、凍結旧lockでの再生、再fit、unsupportedを区別する。
旧checkpoint、receipt、run root、source/lock/anchorは上書きしない。
新Python bytesでの実行は新run rootと新anchorを作り、旧runの再開は凍結source/lockを使う。

AA01-W01の完了範囲は全field責任、信頼図、三形態、三反例の静的照合である。
AA06-W01がtyped codecと数値/構造拒否、AA01-W02がtrusted factory/verifyと
payload/parameter/source/role交換時predict呼出0、AA02がordered feature/output、
AA05が権限、AA07がpreprocessing、AA10がownership/cloneを実装・監査する。
H05/O10はprofile/codec取得・migration/native比較を追加する。
各変更sourceを使用する全settingへ原資料/独自spec、parameters、closureと必要dynamicを
source-boundに結び、copy/wheel独立環境等の元受入を省略しない。
この文書のfixture受入は新method、native artifact又は本番接続の承認を発行しない。

## source locator

実閲覧bytes、行範囲、symbol AST hash、原work全fieldとの対応はAA01-W01 private reviewへ固定する。
主な確認対象は `contextual.TrainingProvenance/ModelState/VisibleEpisode/GenerationContext`、
`learning.visible_features/fit_logistic/predict_logistic/fit_selector/predict_selector`、
`methods.api.request_contract/authorize/predict_profile`、`generalization._task/fit_attacks/predict`、
`contracts.TableSchema/AttributeTask`、`method_audit.MethodAudits/contract_hash` と
`methods.generators.empirical.lifecycle.fit_empirical/sample_empirical` である。
原計画の開始source、current_deltaと今回採取sourceは別々のhashで保存する。
既存runtime guard/params copy/監査config追加を二重実装せず、そこから残る期待bindingを定義した。

## 実行費用はstate identityから分離する

AA09-W01の[lifecycle費用契約](lifecycle_costs.md) に従い、論理operation、
実行ごとのattempt、cache再利用、model/output artifact参照を分けます。
同一payload bytesを再計算したattempt費用は消えず、cache reuseによる新fit実行0と
参照元のlogical fit数を区別します。state自体へsample履歴やtime/RSSを追記しません。
親inclusiveとchild CPUは二重加算せず、欠落terminalはunknown/incompleteです。
この追記はAA01のfield/bytesを変更せず、event emitter又はv2実装の承認を発行しません。

## model custodyと列権限

AA07-W01の[model custody契約](model_custody.md) でowner_private、attacker_model、
public_releaseとexportable metadataを、actor・目的・column role・配布先で区別します。
bootstrapに必要なraw recordsはowner stateへ保持し、個票内蔵modelのpublic exportは
非対応とします。これは新export preflightの実装済み保証ではありません。
owner fit labels、公開release値、queryのhidden truthは別の権限行です。
trusted external backend、通常の関数引数境界、明示OS隔離と公開安全性も区別します。

先行節の「AA07がpreprocessing」という担当参照は誤りです。本追記でAA07はcustody/exportと
訂正します。前処理stateの専用契約はI02/I10、feature/output意味はAA02を参照します。
この訂正はAA01/AA09の保存bytes・receiptを書き換えず、独立した追記として記録します。

## AA02-W01: ordered feature / output契約の明示型

正本は `feature_contracts.py`、`feature_contract.py` は同一classの薄い再exportです。
原AA02-W01の単数pathを保持し、原backlogのmodule_aliasesと
WP-feature_contract-01の正本決定に従います。learner計算body、registry、runner、
`learning.visible_features` の2tupleやv1設定・source bytesは変更しません。
AA02-W02のlearner接続、AC04のmethods内kernel、K01のextractor接続は別workです。

| 型 / field | 発行・照合責務 |
|---|---|
| `SourceDefinition(revision,sha256)` | trusted setting/source collectorが計算source closureを発行。契約はrevisionと全64文字SHAを比較し、実source取得・監査は呼出側が行う |
| `FeatureDefinition(feature_id,method_id,source,score,parameter_sha256)` | ordered methodsごとに具体settingのparameter snapshot digest、計算source、target/target_unit/unit/direction/link/scaleを宣言。名前や同shapeから意味を推定しない |
| `FeatureContract.methods/descriptor_names` | methods順を列順に固定。descriptorは各methodの`(mean,std)`順、`std`は既存visible_featuresの`ddof=0`。descriptor名は`method_id:mean`,`method_id:std`。固有feature IDとmethod IDは各々一意 |
| `source/preprocessing_policy/preprocessing_state_sha256` | assembly sourceと前処理policy、実fit済みstateへのdigestを分離。mean/scaleの値をoutput scaleとは呼ばない |
| `dtype/feature_dimension/descriptor_dimension` | 明示float32又はfloat64、feature数と2倍のdescriptor数。構築時にdtype・次元・有限値を検査し、無名配列を自動castしない |
| `FeatureBatch` | query行数は可変、feature行列とdescriptor vectorだけを所有。labels、row ID、population/familyは追加しない。copyしたimmutable bytesからread-only配列を作り、別保持期待契約との`verify_binding`後に取り出す |
| `OutputContract` | query数のvector、target/単位/方向/link/scale、class順/positive class、値域、tieと選択元feature IDを別保持期待契約と照合 |

metadata digestはAA01のJSON規約に合わせ、key順を同一視しarray順と1/1.0を区別し、
有限値・安全整数範囲・負zeroの+0.0正規化を保持します。`parameter_digest`は明示された
plain JSON snapshotだけを受け、恣意的なreprやobject hashは使いません。発行者は
実引数をそのsnapshotへ結合する責務があり、digest文字列だけで実行を認証しません。
未知constructor field/versionは拒否し、legacy dict/estimatorから自動昇格しません。
このworkはartifact JSON reader/codecを追加しません。

`FeatureContract.semantic_sha256` はworld別の`preprocessing_state_sha256`だけを除く
意味契約、`binding_sha256`はそれを含む完全契約です。正当な新worldのB-fit stateを
training worldと同じhashへ強制しません。各worldの信頼側がそのworldの期待stateを
別保持し、`verify_binding`で比較します。`verify_semantics`だけの成功を前処理state検証や
head呼出許可に代用しません。同一期待bindingへの列順/source/parameter/前処理state/
dtype/target単位の交換は同shapeでも拒否します。自己申告callerが期待値も発行した場合、
一致は宣言の整合であり、issuer/fitの真正性・入力権限・科学的妥当性は未認証です。

名前付き表の列集合検査とfeature列順の検査は別です。
`FeatureBatch.from_named_tables(..., expected=...)`が明示変換境界となり、最初に契約を
照合し、欠落・余分・重複する名前を拒否してから、宣言順へ意図して並べ替えます。
名前付き表の元の順は変更せず、名前だけからsource/前処理/意味を補完しません。
無名行列の列交換を検出するには、発行者が実列順を正しく宣言する必要があります。

logisticの出力契約はmembership positive class=1、class順(0,1)、expit、
unit=1、probability [0,1]、higher_is_positiveです。selectorは選択済み元列の
target/単位/方向/link/scaleを保持する`selected_score`で、確率への変換・自動表示を
行いません。tieは既存`np.argmax`の`first_declared_feature`のままです。
`OutputContract.selector`は元列の意味を参照するだけで、utility計算や列選択は行いません。
実際のselectorが選んだfeature IDとの結合と数値同一性はAA02-W02で検証します。

`validate_head_roster(heads, expected)`のexpected rosterはtrusted callerが別保持します。
未知head/欠落headを拒否し、追加値は予約`__metadata__`のplain JSON data内に限ります。
head objectをmetadataへ隠した場合は拒否します。native head自身の型・学習済属性・class/
固有feature検査は既存rare/event/mixture側に残り、このroster検査で省略しません。
このworkはlearner/runnerへ新入口を接続せず、未監査methodやnative codecの実行・公開を
承認しません。catalogは保持し、後続の具体setting/source/権限証拠が揃った時に接続します。

## AA06-W01: 明示した型別payloadのstrict JSON codec

この追記の原典はZoo独自AA06-W01、上記AA01の信頼契約と現在のempirical/logistic/
selector実計算である。`model_codec.py` は保存payloadの型別正本であり、期待契約・
来歴・権限を照合する将来の `model_state.py` を代行しない。codec成功やhash一致を、
真正fit、custody、教師の正当性、原著忠実性、性能又はDPの認証と表示しない。
既存 `contextual.ModelState`、feature-only API、legacy reader/digestは変更しない。

`encode_model(state, kind=...)` は専有canonical bytes、`decode_model(bytes, ...)` は
独立した通常dict/listを返す。`model_digest(state, kind=...)` は同bytesのSHA256。
CODEC_IDは `shadow-zoo.strict-json-model`、CODEC_VERSIONは文字列 `1` である。
AA01の完全な `shadow-zoo-model-state-v2` envelopeにはcodec ID/versionとpayload参照を
結び、この保存payload自体は区別した `shadow-zoo-model-payload-v2` subschemaを使う。
全fieldはschema_version/codec_id/codec_version/kind/payload。省略した来歴を持つ
payloadを完全なstate-v2 envelopeとして受理しない。自動昇格・pickle退避・native推定器の
代用品は設けず、未対応kind/codec/nativeはcode=unsupported_codecで停止する。
それ以外の型/構造/読込異常はModelCodecError(code=invalid_model_codec)で停止する。

| kind | payloadの全fieldとload-time条件 |
|---|---|
| empirical | schema/params/seed/records/formal_privacy_guarantee。copulaだけcovarianceも必須で、他機構で同fieldを拒否。schemaの全列を各非空records rowへ一意に対応。numericは有限number、categoricalは列内でstr又は有限numberに統一し、欠損/bool cellを拒否。paramsはmechanism/roundingで4機構とnumeric列への正のstep。guaranteeはNone。copulaはnumeric幅のfinite/symmetric/PSD正方covariance |
| logistic | kind/mean/scale/coefficient/intercept/training_rows/training_worlds/seed。kind=logistic、同じ非zero幅のmean/正scale/係数vectorと有限scalar intercept。正training countでworlds<=rows |
| visible_selector | kind/mean/scale/coefficient/intercept/training_worlds/seed/tie_rule/objective。descriptor幅dのmean/正scale、係数(m,d)、intercept(m)、m,d>0。first_declared_featureとselection_world_aucを厳密一致。出力は元feature scoreの選択でありprobabilityへ変更しない |

seedはboolを除く0以上のsafe整数、training countは正safe整数。plain値はstr/bool/None/
整数/有限binary64で、全plain整数は±(2**53-1)内。integer fieldはboolを拒否する。
plain dictのkeyはstrだけ、tuple/listはordered listへ正規化。row/列/feature配列の順序を
保持し、plain int1とfloat1.0は異なるcanonical値である。object/np scalarをreprへ変換しない。

数値vector/matrix欄はexact dtype/shape/dataで、dtype=float64、shapeは正safe整数の
1D又は2D、dataはrow-major flat binary64配列とし、shape積と長さを検査する。
shapeだけからbufferを確保しない。raw入力のlist/tupleとndarray(float64/float32/int64/int32)
はこの保存float64表現へ正規化する。元numpy dtypeの保存を意味しない。
object/bool/complex/string/float16/uint64等のndarray、ragged配列、未知rank/dtypeを拒否する。
数値arrayの整数要素もsafe範囲を確認してbinary64化する。

読込はUTF-8 bytesのみ。重複JSON key、NaN/Infinity、1e400等のoverflow float、
nested nonfinite、過深nest、誤型/欠落/未知field・schema/version/kind、bool seed/shape、
異形係数、nonpositive scale、空recordsをconsumerへ渡す前に拒否する。
canonical bytesはjson.dumps(sort_keys=True,allow_nan=False)のdefault escaping/separatorsを
UTF-8化し、改行を足さない。float負zeroは+0.0へ正規化する。この規則でv1 bytesを再計算しない。

非canonical whitespace/key順の入力も構造が正しければ読めるが、expected_sha256は
canonical model bytes SHAであり、入力file生bytes SHAとは別である。payload_refの実file SHAと
canonical model digestを同じ欄に混ぜない。encode→decode→encodeはbytes一致を要求する。
model digest単独は独立期待値とのbindingではなく、AA01-W02等で別保持した期待契約を照合する。

codecはfit/predict/sample/network/file I/Oを行わない。empiricalの既存sample guardは残し、
load-time検査とruntime検査を分離する。固定logistic/selector係数と4機構の小表について、
source-bound fixtureでcodec前後の数値・列/行順・同点・seed挙動を比較する。
これらの実測範囲とsource/hashは私有受入票へ結び、新method接続やnative保存の承認へ換算しない。
旧checkpoint/receipt/run/source/lockは保持し、新bytesの実行は別root/anchorを要する。
この追記はAA01/AA09/AA07/AA02の既存prefixを保持して追加する。元の学習計算や過去のreceiptは変更しない。
