# 設定・静的比較・run instanceの契約

G01-W01の決定記録。2026-10-19に採取した実sourceを対象とする。
この文書は `setting-contract-v2` の設計を確定する。現在の実装は
`method-connection-audit-v1` であり、v2 reader、backend呼出時照合、identity viewを
実装したとは扱わない。文書の受入は個々の方法の実行承認を発行しない。
根拠は末尾のsymbol表と、実行台帳の `G01-W01` source-bound reviewに固定する。

## 三層と責任

| 層 | 同一性の対象 | 収載する内容 | 収載しない内容と理由 | 拒否する場所 |
|---|---|---|---|---|
| setting contract | 同じ式・入力意味・設定をもつ一つの操作 | method/version/track、parameters、schema/task、clinical role/config/owner_schema、前処理policy、backendサービス要求 | 出力labelと実行seedは表示と反復の属性。データ行・モデルpayload・学習済み前処理値はrun実体 | 将来v2 request builderが必須field/未知field/権限/整合性を検査し、audit readerがsetting digestを比較 |
| 静的比較文書 | そのsettingへ適用できる比較判断と実装閉包 | 原著・原実装又はZoo独自specのrevision/取得hash、閲覧symbol、比較/差分、setting別適用根拠、source/dependency/backend manifest、必要dynamic証拠 | 実行ごとに変わる許可データ値・seed・payload値は比較文書のmethod identityにしない | 将来v2 audit readerとsource verifierが未確認資料・不適用設定・変更bytes・未完dynamicを拒否。意味比較はレビュー担当の責任 |
| run instance | 許可された実入力・state・seed・source/環境での実行 | setting/audit digest、dataset/source/provenance、split/query順、modelと前処理state値のdigest、実backend stateとseed、plan/adapter/source/環境/出力receipt | truthは採点側に保持し、attack argument又はsetting builderへ追加しない | runner/callerの入力・state・permission・source/環境/anchor検査。変更があれば新runを作り、凍結checkpoint/receiptを上書きしない |

hash一致は、申告したbytesが比較時から変わっていないという証拠である。
原典の意味、reviewer本人性、実人物独立性、性能又はDPの証明ではない。
再現・適応・Zoo独自specの分類は [claim範囲](method_claim_scope.md) に従い、
accepted verdictと別欄に置く。原資料未取得の方法は不足と次の取得条件をcatalogに残す。

## 現在のv1対応表

以下は設計の期待値ではなく採取sourceの静的な挙動である。original計画の開始hashと
現在のhashは別に保存し、current_deltaのconfig/backend追加を二重実装しない。

| field | clinical `api.request_contract` / `authorize` | configured `setting_contract` / `prepare_inputs` | `runner.prepare` のplanと実引数 |
|---|---|---|---|
| method/version/track | trackとrequest全体。requestはid/mechanism/parameters。独立method版fieldはない | 定義のmethod/version/track | adapter名/version/callable/preparation、config全体、package source |
| label | request.idを含むのでv1 hashが変わる | output idを除外。review_keyはcontract全体のSHA | config.outputsとparams.methods、予測output順へ保持 |
| parameters / seed | parameters全体。legacy recipe seedも含まれる | parametersを含む。再帰的 `_no_seeds` がseed/random_state/seedsを拒否。seed_sourceは値ではなく定義のpolicy | partition_seedとprocessing_seedをconfigへ保持。episode seedはprocessing_seed + episode index。query permutationもepisode seedを使う |
| schema / task | clinical_columnsを含み、authorizeがschemaとの完全一致を別検査。schemaそのものとAIA AttributeTaskはhashへ入らない | schema.as_dict、attributeのtarget/known_columns又はNone | schemaとconfig.attribute。MIA queryは全schema列、AIA queryはdeclared known_columnsだけ |
| clinical config / role / owner | role対応、実config、backend_contractをhash化。owner_schemaは独立fieldでない | clinical profileにcolumns/config/owner_schema、実backend_contract。非clinicalはこれらprofile入力を拒否 | standard generator引数はmember/background/schema/seed/params。native GenerationContextのparent/owner_labels/owner_schema実値をstandard runnerが自動供給する訳ではない |
| 前処理 | request parametersや計算bodyに含まれるpolicy以外の共通明示fieldなし | supplied preprocessingはcontract外。prepareが状態をfit/照合しstateを返す。静的policy全体を独立fieldにしたv2ではない | prepare結果をinput-preparation artifactへ保存。_stageでpreprocessingをparamsへ戻す |
| backend | requestに現在のservices/sources/dependency_scopeを含む | clinicalだけprofile.backendsへ現在契約を追加。非clinical contractにはbackend欄を自動挿入しない | environment.method_backendsを保持し再開時比較。package全*.pyとadapter/明示helperをsourceへ採取。 |
| 原典・比較と実装 | MethodAudits v1の別文書。requireは明示runtime_sourcesをroot内でhash照合 | 同じreader。contract重複はreview_keyで共有され得るが各settingへの適用判断を省略しない | source/主要package版/adapterを比較し、external datasetのloaded hashとcapture hashも照合 |
| run実体 / truth | request hashはデータ行/model/前処理state実値を持たない。native modelsは別引数 | contractは実データ行/前処理state値を持たない | member/background/queryとtruthを別leafへ保存。attack payloadにtruth/labels/targets/source query IDsを含めない |

`backend_contract()` の現在の範囲は、import可能なPython関数のmodule.qualname、
そのsource fileと明示 `MethodBackends.source_files` のbasename/hashである。
lambda、closure、`__main__`、symbol解決不一致等は拒否する。任意のtransitive依存、
module global、native ABI、mutable state、呼出途中の差替えまで自動証明しない。
backend未指定時のservices/sourcesは空であり、native defaultの完全なv2 descriptorではない。
reference synthesis/generator不足時の既存エラーを別algorithmへ置換しない。
現在runner.environmentは監査票の有無によらずstrict collectorを呼ぶため、非audited
serial runでもlambda等がprepareで拒否され得る。raw using_backendsの直接dispatchとは
異なる経路である。この互換差の解決はH02-W03に引き継ぎ、解決済みとは表示しない。

| 現backend変更例 | 現contract / run environmentの静的期待 | 未保証の範囲 |
|---|---|---|
| importable function Aから別symbol Bへ変更 | servicesが変化しclinical/configured-clinical契約とrun envが変わる | 認可後の途中差替え照合は未実装 |
| 宣言済みhelperの1 byte変更 | sourcesのSHAが変化し旧clinical票/旧runの比較が不一致 | loaded codeがfile bytesと同じことまでは証明しない |
| 宣言していないhelper又はmutable globalのみ変更 | 現collectorによる検出を保証しない | 原依存/状態資料と完全closure policy、呼出時照合を次実装で要求 |
| native defaultでbackend未指定 | services/sourcesは空 | native identity/ABI/stateを完全収載したとは扱わない |

`MethodAudits` は入力をdeepcopyし、document/methods/reviewsのaccessorもcopyを返す。
requireとsource_filesは同じprivate snapshotを見る。一方で採取版のroot/digestは
公開代入できる。通常accessorのcopy保証を、read-only root/digest、TOCTOU防止又は
任意Python隔離へ拡張しない。残修理はG05-W01の責務である。

### 実configを渡すclinical例

[methods.md](methods.md) の短い `request_contract(request, track, columns)` 表記は
引数の一部を省略した旧例である。実configが非空なら次の形で作り、同じ値を
`params.config` へ渡す。省略はAPI上 `{}` という契約であり、実行configを取得する処理ではない。

```python
# 構造を示す文書例。比較票の自動承認helperではない。
contract = api.request_contract(request, "generator", columns, config=actual_config)
params = {"methods": [request], "columns": columns.roles,
          "config": actual_config, "static_audit": reviewed_document}
```

| 例 | 現在の意味 | v2への差分 |
|---|---|---|
| clinicalでactual_configあり | 同じ実configをrequest builderとparamsへ渡す。値だけの変更もv1 contract不一致になる | schema/task/owner/policy/backendサービス要求を明示し、新setting bindingへ比較 |
| clinicalでconfigなし | params省略時もbuilder省略時も `{}`。非空設定が必要な機構へ適用可能と推測しない | 必須clinical configが欠落又は不適合ならbuilderで拒否 |
| clinical AIA | authorizeはroleからschemaを検査するがtaskをhash化しない。predict_profileはtimeを隠し正確なQIを要求 | authorize前のsetting builderに宣言taskを含める。truth値は含めない |
| 非clinical configured | complete schema/task/parametersを持つcontract。clinical columns/config/owner_schemaを渡すとprepareで拒否 | clinical欄を明示not_applicableにし、同じv2封筒へ写す。存在しないclinical意味を補わない |

## setting-contract-v2の決定

field名は次実装の正本型へ対応させる設計名であり、現v1 readerへ投入するJSONではない。
全fieldを明示し、適用しない欄はnull又は型で規定したnot_applicableを使う。
未知field、未知version、不足情報を旧ID文字列から推測補完することはしない。

| field | 収載内容と実装時の検査 |
|---|---|
| schema_version / method / version / track | setting-contract-v2、定義ID/操作版、generator/mia/aia。adapter/package版はaudit/runで別に保持 |
| parameters | 式を決める全parameter値と順序付きfeature列。seed値は含めず、seed policyと別にする。未知値/欠落/非有限値/実行seed混入をbuilderで拒否 |
| schema | TableSchemaの列順/numeric/categorical。role対応との不一致をbuilderで拒否 |
| task | generatorはnull、MIAはfull_attributesの意味、AIAはtarget/known_columns/出力意味。targetがknown列に含まれる等の不正は生成前拒否。taskは教師値を含まない |
| clinical_profile | clinical role全単射、実config、owner_schema。非clinicalはnot_applicable。configのrangesやrare_detector列等は実際のnormalize意味と照合し、欠落やrole不一致を拒否 |
| preprocessing_policy | 使用列/順序、fitに許可されたrole、encoding/unknown-bin、centering/scale/ddof、constant-column処理、state schema/codecとreference拘束policy。平均/scale/levels実値はrun側 |
| backend_requirements | 到達し得るservice名、logical backend/version、入力role/schema/出力scale、config、許可依存/ABI、state schema・許可来歴・state変化policy。native defaultも明示descriptorをもつ。未宣言service/不明state契約は接続前拒否 |
| seed_policy | operationの乱数使用・fit/sample/episode seedの役割と供給元。実seed値を含めない。deterministic操作のeffective seedはunusedとして記録 |

backendのサービス要求や意味を変えればsettingが変わる。同じ要求を満たすという主張の
source bytes更新でも、新source/dependency/backend manifestへの再比較が必要である。
同じ式・policyのまま許可された学習によりstate値が変わる場合は、新run bindingと
来歴/整合性検査を要求する。毎runの数値stateをmethod identityへ入れない。
ただしstateの由来role、codec、feature意味、構造/algorithm又は許可範囲が変わるなら
policy変更であり、再レビューする。「state値」の名目で別algorithmや未確認trained headを
旧承認へ入れることはしない。backend stateはcallerが宣言・照合する責任を持つ。

静的比較文書は具体setting SHAとその適用根拠を結ぶ。複数設定が同じ計算を共有しても、
全settingについてparameters/schema/task/profile/backend条件を比較する。
原著/原実装又はZoo独自specの資料、変更closure、dynamic未解決点と証拠はG03/G04/G05/G06が
実装する正本型へ渡す。取得できていないbackend state、原実装、native配布bytes等は
unverifiedと次取得条件を残し、当該接続の実行前に解決する。

## hashの期待変更表

v2設計のcanonical JSONはUTF-8、sort_keys=True、allow_nan=False、既存Python JSONの
default escaping/separatorsを用いる設計とする。JSON objectのkey順のみを同一視し、
1と1.0、配列/列順は区別する。pathのinstall絶対位置や出力labelをsettingへ混ぜない。
現 `contract_hash` のencodingや旧hashを変更する決定ではない。

| 変更 | v2 setting | audit binding | run |
|---|---|---|---|
| output labelのみ | 不変 | 同setting比較を利用可 | config/output対応が変わるので別plan |
| partition/processing/fit/sampleの実seedのみ | 不変 | 静的policy同一なら利用可 | 変化。独立人口が増えたとは限らない |
| parameter値、schema列順/分類、task、role/config/owner_schema、前処理policy、backend要求/config | 変化 | 変更settingの新適用比較 | 変化 |
| source/依存配布bytes/backend実体のみ | 要求意味が同じ場合にsettingは不変でもよい | 新manifest/比較が必要、旧binding拒否 | source/環境又はstate拘束が変化 |
| 許可されたdataset/model/前処理state実値だけ | 不変 | 同policyの静的比較を利用可。許可来歴・codec・shape等の検査を省略しない | 実体hash/来歴が変化 |
| JSON objectのkey順のみ | 不変 | 内容同一 | artifactの生bytes差と意味hashを区別 |
| 数値1→1.0、列配列の順序変更 | 変化 | 新setting binding | 変化 |

この表の文書fixtureはlabel/seedをsetting射影から除外する設計を確認するものとする。
有限fixtureはsymbolic objectのfield射影を対象とし、clinical role全単射等のdomain検証を
代行しない。未実装v2 APIの実行成功、任意methodの意味的同値又は同一生成値の保証へ換算しない。
full SHAを保持し、表示prefixだけではidentityを照合しない。旧request不足時は
unresolved mappingとし、method名からparameters/task/profileを復元しない。

## 実引数と情報権限

`runner.prepare` はgenerator callbackへ `{member, background}`、attack callbackへ
`{background, query}`、schema、paramsのdeepcopy、attributeを渡す。AIAでもgeneratorの
member/backgroundはtargetを含む完全表であり、configured.prepare_generatorは
攻撃用attributeを明示的に無視する。これをgeneratorの情報不足と誤って修理しない。
攻撃側queryはMIA全属性、AIA宣言QIへのprojectionである。prepare時はreleaseがまだなく、
生成後のpredict bankでrelease/background/queryを再検査する。

`worker.compute` のgenerator関数は `(member, background, schema, seed, params)`、
MIAは `(release, background, query, schema, params)`、AIAはそのschemaの後に
`attribute` を追加する。serial経路も同じcomputeを使う。native GenerationContextは
parent/owner_labels/owner_schemaを明示的に持てるが、standard runnerのpayloadは
親表やowner教師を自動探索・追加しない。必要なnative呼出でcallerが許可実体と来歴を渡す。
生成owner rare maskと評価truthを同じ引数枠として扱わない。

truth leafのlabels/rare/targetsとquery source IDsは採点側へ保存する。attack payloadへは
渡さず、api側のquery IDも行順に対応するopaque IDである。run/audit参照を作るために
truthを読み出してsettingへ入れない。既存のfunction_arguments_onlyと任意コード隔離は
別の保証である。

## 移行と検証範囲

v1 clinicalはlabelやlegacy recipe seedを含むrequest hash、configuredはlabel/seed値を
除くsetting hashであり、同じ名前の「identity」として併合しない。旧source、票、hash、
run lock、checkpoint、receipt、plan anchorは保存し元snapshot/環境で再生する。
新sourceを旧runへ適用するとsource/環境比較で停止する。v1からのv2 draftはunverifiedから
始め、全fieldの人による差分比較と新binding、変更sourceへのレビューと必要dynamicの後に
明示次版adapterへ接続する。hash再計算だけ、label除去だけ、backend名補完だけでacceptedにしない。

本unitの検証は、実sourceのfield/引数/拒否地点の静的照合、文書fixtureの期待等号・不等号、
リンク・source hash・append prefix・探索言語gateの確認である。科学的計算bodyを実行せず、
性能/DP/原著全pipeline再現/配布runtimeの承認を追加しない。実装とテストは
G01-W02/G03-W01、identity viewはH08/AD、state拘束はAA/H/O、source閉包はG05/T/ABの
担当へ引き継ぐ。型や本文の完成を、外部trained artifactが取得済みという証拠にはしない。

## source locator

| 対象 | 閲覧symbol / 確認した責任 |
|---|---|
| `methods/api.py` | ClinicalColumns.check/configuration、request_contract/authorize、prepare_mia_inputs、generate_profile、predict_profile、generate_bank/predict_mia_bank/predict_aia_bank |
| `methods/configured.py` | definitions/_no_seeds/validate_setting、setting_contract/review_key、prepare_inputs/prepare_generator/prepare_mia/prepare_aia、generate_context/generate_bank、predict_mia_bank/predict_aia_bank |
| `methods/backends.py` | MethodBackends、backend_contract、using_backends、nearest_time/pool_predictions、generate_reference_release/synthesis_backend |
| `method_audit.py` | contract_hash、MethodAudits.__init__/document/methods/reviews/require/source_files |
| `runner.py` | environment/source_files/source_contract/adapter_contract、prepare、_stage.payload_for、serial worker.compute経路 |
| `worker.py` | compute。generation/predictionの実引数とAIA projection |
| `contextual.py` / `contracts.py` | GenerationContext/VisibleEpisode/ModelState/TrainingProvenance、TableSchema/AttributeTask.query_schema |
| `preprocessing.py` | TabularPreprocessor.fit/as_dict/from_dict/check_reference、fitted。policyと数値state/参照hashの分離 |
| `registry.py` / `pyproject.toml` / `uv.lock` | 現adapter版、package版/依存宣言とlock。将来版を現在登録済みと表示しない |
| `tests/test_method_audit.py` / `test_clinical_methods.py` / `test_configured_methods.py` | source/contract/dynamic拒否、test-only比較票、実config伝播、setting別binding。fixtureをproduction承認へ転用しない |

この契約の起源はG01元計画、current_deltaとZooの上記実装である。無関係な論文を起源に
割り当てない。新たな論文/原実装の取得は本unitで行っていない。141個の実package Python
moduleと179-file開始inventoryの照合、閲覧symbolの行・hash・差分はprivate review evidenceへ
保存し、公開実行台帳からその識別子/hashを参照する。
