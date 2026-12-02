# 学習modelの保管・受渡しと列の権限

AA07-W01のZoo独自決定記録。private学習state、攻撃者へ渡すmodel、公開releaseを
明示した役割と配布先で区別する文書仕様である。現実装の観測と後続のexport仕様を
分け、model export preflight、権限認証、codec又は漏洩防止の実装済みとは扱わない。
原典はAA07元要求、統合backlog、実source、[model state契約](model_state_contract.md)、
[配布artifact契約](publication.md) とする。原著のmodel再現を認定する文書ではない。
実データ・source IDの実値は収載せず、モデル実行、学習、予測、tests/buildも行っていない。

## 三つの配布先とexportable metadata

AA01のvisibilityは保管の可視範囲、以下のcustody区分は受渡しの用途であり、別の軸である。
`owner_private` を `private_owner` と、`attacker_model` を `private_evaluator` と
文字列置換する規約ではない。受取主体、目的、input/column権限、payload kind、
保管先ACL、公開範囲を独立に記録し、owner/evaluatorが元証拠へ照合する。
名前を宣言しただけで主体や権限を認証しない。

| custody区分 | 許可される用途・保持する内容 | 他の配布先へ移す条件と限界 |
|---|---|---|
| `owner_private` | owner又は明示許可されたtrusted trainer/evaluatorの私有fit/sample。必要なraw records、owner fit labels、前処理、weights、fit IDsとreceiptを保持する | 受取主体/目的/列role/codec/export policyを別に審査する。私有保存できたことは攻撃者配布・公開許可ではない。rawを必要とする機構から削って同じmodelと表示しない |
| `attacker_model` | gameが明示的に許可する学習済みmodelを、そのtaskの攻撃側へ渡す用途。許可済みfeature/output契約、payload kindと受渡しscopeが必要 | 汎用公開と同じ意味ではない。元のfit権限とmodel配布権限は別。raw個票を内蔵したowner empirical stateをこの区分へ自動昇格しない。native内部の記憶やcacheが未確認ならeligibilityはunverified |
| `public_release` | gameが許可したschemaの公開表・公開出力。AIAでもreleaseの許可target列の値は見える場合がある | model全体の公開とは別artifact。ownerの私有truth/ID/weights/receiptをreleaseへ添付しない。値が元個票と一致し得る機構を、列削除で別機構へ変えず、その保証範囲を記す |
| exportable metadataの射影 | 以下のallowlist候補を、配布先とowner policyへ照合して別artifactにする操作 | 第四のmodel custodyではなく、元payloadから許可情報だけを選ぶ将来export。任意dict/headをrepr・pickleしてmetadata扱いしない |

公開code wheel/source bundleはcode・文書・合成例の配布であり、上表のprivate modelや
runtime出力の公開先ではない。public treeへ移す前に、個々のartifactの配布目的を確認する。
この文書の「許可/拒否」は明示した次版の受渡し仕様であり、現在の任意file copyを
ライブラリが技術的に阻止するという主張ではない。

| metadata候補 | 配布先ごとの判定 |
|---|---|
| method/version、codec ID/version、既に公開承認されたschema/feature/output意味、公開sourceのrevision/hash | ownerが公開可とした静的specだけを候補にする。column名や設定自体が私有なら公開しない。未知schemaをmethod名から補完しない |
| parameters、domain profile、単位・前処理policy | 正確な意味とowner公開権限を確認する。閾値やcategory rosterが訓練個票から得られた場合は単なる静的設定として扱わない |
| population/lineage/source/person ID、私有path、教師列の値、raw records、trained statistics、weights、native内部cache | owner/evaluator用の私有情報として保持する。public metadataへ自動転記しない。行数や集約値も一律に公開安全とはしない |
| input/model artifact hash、私有contract digest | hashだけでも辞書照合やlinkingに使われ得るので、自動的な公開allowlistにしない。公開済みspecのdigestと区別し、必要な公開識別子はownerが別policyで決める |

AA01のcustodyはissuer、trust policy、permission、fit receipt、独立期待契約保管先と
evidence refsへ結ぶ。宣言とhashの自己整合は真正fit・署名・実人物独立性を証明しない。
既存sourceと取得資料にない権限やcolumn意味はunknownのまま残す。

## actorとcolumn roleはdataset/gameから宣言する

列名の `id`、`target`、`label` 等を秘密判定の正本にしない。同じ列名でも、
どのsourceの値か、誰がどのstageで何のために読むかで権限が異なる。
dataset/game側のrole bindingはschema/semantic版、列順、source artifact、subject、
fit/sample/predict/score/export用途、許可する受取先とowner根拠を明記する。
以下は分類表であり、実装された新しいpermission readerのfield集合ではない。

| roleと由来 | owner/trusted fit・generator | attacker側predict | evaluator/export |
|---|---|---|---|
| source/person/cohort/population/lineage ID | 分割・対応・除外・来歴のため私有側で保持。featureへ自動投入しない | 宣言した可視入力へ自動追加しない | trusted evaluatorの再利用/重複確認に用い、公開metadataには自動転記しない。名前一致/相違は人物独立性の証明ではない |
| opaque query alignment ID | 元source IDと別の行対応tagとして扱う | APIが許可するquery/output join用には使用できる。秘密IDの代用品として値やfeatureを推測しない | predictionとtruthのjoinはtrusted側で対応を保持する。opaque IDを学習特徴へ変換しない |
| owner fit labels: 所属、rare、臨床event等の教師値 | 個々のfit/game permissionが許可したsource/列/行だけを明示入力にする。ownerの自分のmember rare maskを必要とするgeneratorには明示供給する | 評価queryの確認truthを予測引数へ渡さない。fitで合法だった教師の配布まで許可されたとはしない | 確認truthは採点側。AA05のfit/selection/confirmation権限を参照し、合法な0/1値だけでfit権限を認証しない |
| owner member/backgroundのschema値 | generatorに許可した完全表ではAIA targetも含み得る。必要なrawを保持する | 攻撃側が受ける背景/公開表はgameが許可したものに限る | private owner memberとpublic releaseは別artifact・別由来で扱う |
| public releaseの許可schema列 | ownerが元機構と許可schemaに従い生成する | gameで可視ならtarget列も可視。公開表のtargetとqueryの隠しtruthを同一視しない | 許可列を検査する。MIA membership truthやowner labelsがschema外なら添付しない |
| AIA queryの既知列/hidden target | fitで許可された元targetは別sourceとして処理する | `AttributeTask.known_columns` だけ。target truthをqueryへ戻さない | target truthは採点側のleaf。predictionは推定値であり、truthの公開ではない |
| MIA queryの属性/所属truth | fitのshadow所属教師は別の許可source | gameが許可した全属性queryは読めるが、所属truthは渡さない | 所属truthは採点時に対応付ける |
| 前処理state・feature・descriptor・trained head | 許可roleからfitした統計/特徴/weightsを保持し、sourceと意味を束縛する | 許可されたmodel/featureだけを受ける。array幅や同名列だけで意味を保証しない | mean/scale/levels/係数も私有由来を持ち得る。列やIDの除去だけで安全な公開物とは認定しない |

owner fit labelsとrelease値は、同じ値に見えても別の権限行である。
bootstrap releaseが元の値を正当に再標本化することと、非許可の教師列をsidecarへ
漏らすことを混同しない。public releaseの列を削る・別の値へ変える必要があるなら
それはgame/機構の明示変更であり、元機構を保ったredactionとは表示しない。

query alignment IDの配布方針を、現在の全保存IDがunlink済みという保証にしない。
現runnerは私有plan/truth/predictionの `query_ids` にloader由来のIDを保存する経路がある。
通常workerの可視表引数へそのIDを自動追加する訳ではないが、私有出力の公開は別審査である。
native `VisibleEpisode.query_ids` の一意文字列検査も、callerが生のsource IDを渡さないことや
実人物とのunlinkを認証しない。

## 実装されている境界と将来仕様

| 実source/主体 | 現在の制御 | この文書で追加実装したとはしないこと |
|---|---|---|
| `TableSchema` / `AttributeTask` | 列の型分類とqueryの既知列/隠しtargetの整合。runner/workerはgameに従ってqueryをprojectionする | schemaだけによる権利認証、列名からの秘密推定、全backendの行動制限 |
| `GenerationContext` / `VisibleEpisode` | member/background/parent/owner_labelsとvisible release/background/queryを別の明示引数で持ち、表/行対応等を検査する | owner rare labelの自動取得や任意file探索。通常runnerがnative parent/owner教師を自動供給する訳ではない |
| `TrainingProvenance` / `ModelState` | provenanceの構文・許可role文字列とmethod/schemaを照合する。payloadは任意objectを保持できる | 実payload/fit権限/入力bytes/真正性/codec/公開安全性の共通認証。frozen wrapperで内部objectが不変になる訳ではない |
| `generalization.prepare/fit_attacks/predict` | planがowner/evaluator情報を保持し、fit/selection教師を明示fitへ渡し、予測には可視features/modelを渡す。science receiptとstatusを分ける | 親evaluatorの悪意からの保護や、未信頼Pythonが私有rootを読むことの防止。通常境界はtrusted function arguments |
| `artifacts` store | root内参照、size/hash、symlink/path検査とimmutable publish。新しいdirectoryの作成modeはある | 既存directoryの全ACL/共有設定・受取人本人性・保存payloadの意味解析。hash検査は配布権限検査ではない |
| `release_audit` | 既知artifact名/型、JSON、private path、host import、key pattern、wheel収録等の技術検査。license holdも別表示する | 任意個人情報/モデル記憶/権利関係の意味的証明。technical check成功だけでmodel public exportを承認しない |
| 明示bubblewrap worker | 要求した場合にfilesystem allowlistとnetwork/PID namespaceを構成する経路がある。失敗時に通常実行へfallbackしない | 本unitでその環境を実際にprobeした証拠、親trusted evaluatorや全native内部の安全性。OS隔離とモデル公開安全性は別 |
| 予定 `model_export` | AA07-W02でcustody/codec/export policy、safe metadata、秘密を出さない診断を実装・監査する | 現在既にexport preflightがraw payloadを機械拒否しているという主張。元private stateは保持し、任意headを他のalgorithmで代用しない |

採取sourceの `csv_v2` / `DatasetSemantics` には列の単位・尺度・時点・codebook等の
宣言と実bytesの整合を検査し、custodyへ `meaning_authenticity=declared_unverified` を
保存するコードもある。これはcolumnの意味の真正性やownerの配布権限を認証する仕組みではない。
このcodeの閲覧は、並行して準備中のsource/配布検証や全method接続の承認を発行しない。

### trusted external backendの範囲

`MethodBackends` はPython callableと明示helper sourceを受け、ContextVarで呼出範囲を
設定する。監査用collectorはimport可能な関数/symbol/file bytesと明示helperを照合し、
lambda/closure等を拒否する。これは正常な宣言を比較する仕組みで、任意のtransitive依存、
global state、native内部、呼出途中の差替えを全て発見するものではない。
reference generator/synthesisの不足は既存エラーを保ち、別推定器へ置換しない。

外部serviceへの許可は、actor、purpose、入力roles/columns、受取先、state保持と出力を
ownerが確認する責任を含む。通常の関数呼出でbackendに全hostへのアクセスがないと
仮定せず、入力に渡していない値を読めないという強い保証へ換算しない。
`generate_reference_release(member, background, recipe, config)` と
`pool_predictions(release, background, mia_query, aia_query)` は受け取るroleが異なる。
訓練backendに許可したowner入力を、予測backendへ自動拡張しない。
source hashを比較できたことと、backendの記憶/通信/保持policyやmodel内の秘密が
検証済みであることを分ける。本unitでremote serviceを呼んだり、権限/隔離を試したりしない。

## 三例の静的custody割当

以下は実sourceに対応する文書上のcaseで、modelを作成/実行した結果ではない。
実入力値・ID・raw records・学習済み係数は使わず、全条件とsource hashをprivate reviewへ束縛する。

| case | sourceにあるpayloadとcolumn/actor役割 | custody/export判定と根拠 |
|---|---|---|
| empirical bootstrap | `fit_empirical` はschema/params/seed/recordsと `formal_privacy_guarantee=None` を保存する。`sample_empirical` はrecordsから表を復元しrowを抽出する。owner memberのraw schema値を必要とする | raw payloadは `owner_private`。個票を内蔵するmodelのpublic exportは本仕様でunsupported。recordsを削ると同じstateから同じbootstrapをsampleする機構を維持できない。許可schemaのsample releaseの受渡しは別判定 |
| event prior | `FittedEventPrior` はclassifier、categories、numeric_bounds、transition_prior/risk_counts、fit population/lineage宣言、fit_people、feature_names等を持つ。fitは元の許可臨床教師を読み、predictは可視episodeを読む | 元native stateは `owner_private`。attacker_model配布には元教師/列/row/recipientの権限と型別codec/state/export審査が別途必要。raw表が返却fieldにないことは記憶漏洩がない証明ではない。fit IDs/訓練統計はpublic metadataへ自動転記しない |
| 任意head | `ModelState.payload: Any` 又はcustom native head。学習記憶、内部field、cache、file/communication能力、serializer/cloneの意味が不明 | 内部漏洩はunverified。ownerが元stateを私有保持し、attacker_modelのeligibilityはunknown、未監査kindのpublic model exportはunsupported。method/schema一致やpickle/deepcopy成功で公開可にしない。代替headを作らず、必要な元spec/codec/依存資料と次の審査条件を残す |

event priorのpopulation/lineage除外guardは、callerが両contextを供給した場合の
既知fit ID再利用等を検査する既存局所規則である。文脈が省略された時に実人物の独立性を
証明したとは扱わない。現native profileの同数宣言規則と、AA01の将来の対応records設計も
別に記録し、この文書で既存validatorを変更しない。

## 保証・移行・後続受入

empiricalの `formal_privacy_guarantee=None` を保持する。raw recordsを私有保存する仕様を
保持それ自体で欠陥やDP違反と呼ばず、ID削除、metadata redaction、hash、列projection又は
ACLをDP保証へ置き換えない。モデルの記憶/推論攻撃の保護は、codecやmetadata検査だけでは
確立しない。モデルの公開/受渡し許可は、分布や人物の独立性、性能、臨床的移送性とも別である。

旧ModelState/feature-only APIのsignature、v1設定と元のfit/sample計算を維持する。
legacyの教師source/feature/target/codec/custodyが不足ならunknownを保ち、名前から補完しない。
明示変換には元artifact digest・変換revision・新契約を別artifactへ保存する。
旧source/lock/checkpoint/run root/receipt/anchorを変更せず、新source実行は新rootを作る。
本unitではAA01/AA09の凍結文書・証拠を上書きせず、既存文書には独立した追記だけを提案する。

AA07-W02は本仕様とAA06のtyped codecを受け、raw owner stateのpublic export拒否、
safe metadataと秘密を含まない診断、sentinelによる各経路、owner保存と元sample意味の
保持を実装・監査する。現在の文書の三caseはその実装や本番接続の承認ではない。
新backend/head/role/export先ごとに元spec/原実装・依存・parameters/入力/fit/predict/scaleを
source-boundに比較し、未解決の数値/backend/lifecycle/interfaceだけ必要なdynamicで確認する。
未取得方法は実際の不足と次の取得/審査条件をcatalogへ残し、新機構の検討を他方式の失敗待ちにしない。

## AA07-W02: opt-in public static-spec projection

この節は AA07-W01 の仕様に対する実装追補である。上の W01 時点の未実装という記録はそのまま保持する。
`shadow_zoo.model_export` は Zoo 独自の export 境界であり、論文由来の推定器ではない。
既存 `ModelState`、私有 codec、学習・sample、汎用 `InputContractError` の契約は変更しない。

`export_model_metadata(model, *, request, public_spec)` と同じ preflight は、
**別途公開承認された静的仕様の宣言**だけを新しい辞書に投影する。model は opaque で、
属性・payload・metadata・provenance・schema・repr・serializer を一切呼ばない。
返り値 `status=declared_unverified` は、宣言と実モデルの identity/kind/codec 適合、学習来歴、
公開承認者の権限を認証しない。呼出し側が公開宣言の正本と承認を用意する必要がある。
モデル引数から自動的に得られる公開情報はない。

request は builtin dict の厳密な6欄とする。

| 欄 | 許可値 |
| --- | --- |
| schema_version | `model-export-request-v1` |
| source_custody | `owner_private` または `attacker_model` |
| recipient | `public` |
| content | `public_static_spec` または停止される `model_payload` |
| public_spec_approved | builtin `True` |
| codec | builtin dict: id=`shadow-zoo.strict-json-model`, version=`1`, kind=`empirical`/`logistic`/`visible_selector` |

public_spec は builtin dict の `method_id`, `method_version`, `public_spec_revision`,
`public_spec_sha256` の4欄だけで、値は空でない builtin str。
最後の欄は公開仕様そのものの lowercase SHA256 64桁とし、モデル・入力・私有契約の digest を
ここへ自動転記しない。hash の照合対象の取得・公開権限検証はこの関数の役割ではない。
承認欄や公開仕様本文に私有値を意図的に偽装した場合の検出器ではなく、公開承認の正しさは
外部の信頼境界である。method 名等もこの明示公開宣言に限って投影する。

population/person/source/lineage ID、私有パス、学習 labels、raw records、係数、平均、scale、
件数、seed、params、native head、私有 input/model/contract hash は allowlist にない。
私有 metadata を丸ごと公開仕様として渡すと未知欄を拒否する。dict/str subclass、Mapping、
property、任意オブジェクトを公開宣言として正規化・deepcopy・JSON 化する処理はない。
公開 spec の新規列や他の codec は、仕様と source-bound review が用意されるまで
`unsupported_codec` または `invalid_public_spec` として停止する。pickle 等への退避はない。

AA06 の codec ID/version/kinds の実装 marker が import でき、期待値と一致することを確認する。
この確認は既知 codec の所在・marker 条件に限る。実 payload の codec validation ではなく、
encoder/decoder/digest は呼ばない。backend の元例外 str/repr を診断へ移さない。
未知 version/native kind/marker 欠落は実装済みの公開 codec と扱わない。
対応が必要なら、元実装・export 安全性・依存を別途レビューして新しい明示契約を追加する。

全ての `model_payload` export はこの API では非対応である。
特に owner_private empirical は `owner_raw_payload_forbidden` で停止する。
公開 metadata 投影に成功しても私有 payload の公開承認ではない。owner は既存の私有
`model_codec.encode_model`/`decode_model` と既存 custody で raw records を保存できる。
私有状態を削除、redact、別機構へ差替することで export を通す処理はない。
4 empirical 機構の artificial 表について、raw records の保存と同 seed sample の一致を
別の有限 fixture で比較する。これは私有保存互換性の確認であり公開許可ではない。

`validate_public_release(frame, schema, *, allowed_columns)` は別の公開表の検査である。
exact DataFrame/TableSchema と plain tuple/str の列宣言を要求し、schema の列が外部承認済み
allowed_columns に含まれること、および既存 validate_table の列集合・numeric dtype・有限値・
欠損・categorical 型条件を検査する。実データによる権限推定は行わない。
ID/teacher/hidden target の役割は dataset/game 側で決め、列名 heuristic で推測しない。
公開許可列の値が元表の値と偶然一致することと、未許可列の開示は別である。
この validator は任意の悪意ある DataFrame 要素の隔離環境や全オブジェクト hook の安全証明ではない。

`SafeModelExportError` は export 専用の固定 method/code/field/status のみを持つ。
unknown key、method/head 名、missing head、digest、元例外、観測値は転記しない。
任意例外を捕捉する箇所は handler を出てから安全な例外を作り、元 exception context も保持しない。
export 自身は logger を呼ばない。既存の汎用 InputContractError の observed 表示は今回変更せず、
この安全診断の範囲を旧 entry 全体へ拡張したとは扱わない。

検証は人工 sentinel を raw records、私有 metadata、任意 head、未承認 field 名、未知 method/codec
宣言、backend 例外へ個別に置き、output・ログ・str/repr/details・traceback と例外 chain を確認する。
opaque model には属性・repr・serializer hook を呼ぶと停止する object も使う。
別途公開承認された public_spec の文字列は公開対象なので、その同じ文字列の非表示を要求しない。
コピーした独立 Zoo とインストールした wheel を Cup/repository import 不可で検証し、
全 module bytes を照合する。既存 checkpoint/receipt/run、catalog、旧 API を自動移行しない。

メモリ中の学習情報漏洩、model inversion/membership、任意 native head の内部安全性、DP、
実 population の保護、actor/OS 権限、実データ所有者による公開承認はこの実装・fixtureから証明されない。
`formal_privacy_guarantee=None` のままである。publication scanner の pattern 判定は別の技術検査で、
この意味上の公開承認を代替しない。未対応の方式は不足理由と次の実行条件を保持する。
