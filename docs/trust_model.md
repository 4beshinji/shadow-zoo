# anchor保持者と証拠の信頼境界

T01-W01の文書仕様。現行の `artifacts` と汎用row/group MIA/AIA `runner` を静的に読み、
bytes整合、作成者、独立性、閉包、計算正当性を別の主張として記録する。
新しい照合API、署名、外部store、ACL、時刻証明又は認証サービスは実装しない。
T01-W02の `verify_evidence(root, expected_seals)` は後続の予定APIであり、現CLIの機能ではない。
この作業ではrun、破損注入、方式のfit/predict、test suite、buildを実行していない。
以下の経路は公開済み145-module snapshotと、適用済み151の関連symbolを静的に比較した記述である。
末尾に両者のhashを区別する。151の新しい数値計算や実行結果の承認は本書に含めない。

## 五つの主張

以下の保持者・段階は、その主張を採用するための運用上の条件である。
この文書自体が、実際の外部保持や主体の真正性を確認したという意味ではない。
Eは独立した評価者、Wはrunを実行・管理する作業者、Pは配布する公開者を表す。

| 主張ID | 主張 | 守る期待値と保持者 | 期待値を確定・保持する段階 | 現実装が確認する範囲／別途必要な証拠 |
|---|---|---|---|---|
| bytes_integrity | 指定参照に対するbytes整合 | path/bytes/SHA-256参照を照合者が保持。外部改変検出ならWが書換えられないEの控え | 対象段階が完了し、比較対象の再読込みより前に控えを確定 | `reference/verify` は対象fileと参照を比較。期待値まで同じwriterが交換できる場合の独立な真正性は得られない |
| creator_authenticity | 誰が作ったか | Eが別経路で信頼した主体・権限と発行記録。caller自身の名前やhashは期待値にしない | 発行記録を採用する前。署名等を導入する場合は別の運用決定と検証が必要 | 現hash/anchorには主体認証の検証がない。作成者はunknownのままになり得る |
| evaluation_independence | 予測確定と採点・選択の分離／独立な評価 | Eがpredict sealの控えと相対的な確定順序、truth権限・開封記録を別保持。実人口の独立性は別のowner証拠 | predict完了後かつ評価truthを採点に使う前。planだけの控えではこの段階を代用しない | 列挙予測の後の変更は外部期待値へ照合可能。親・同権限workerの先読みや独立人口をhashだけでは証明しない |
| source_dependency_closure | どのcode・依存・入力が対象か | Eが許可source/helper/environment/input契約を別保持し、source reviewerが実到達範囲を確認 | prepareでsource/入力/環境を固定し、変更・backend追加ごとに再レビュー | `source_files/source_contract/environment` はpackage Pythonと宣言extension等を記録。任意Pythonの全動的依存・外部状態・実loaded-codeの同値性を自動発見する機能ではない |
| computation_correctness | 指定された計算・式が正しいか | 独立な再計算担当が、信頼した入力・truth・予測と期待する式/単位/設定を保持 | 比較する式・単位は採点前に固定し、予測等をsealした後に別の再計算を行う | hash一致や既存receipt再読込みは再計算ではない。指標再集計と元方式の再実行は別検証で、原著忠実性・DP・性能も別証拠を要する |

五つの行の間に自動的な昇格はない。bytesが一致しても、作成者・評価独立性・
到達する全依存・計算の正しさが一緒に確認されたとは表示しない。
population名、run名、source_contract文字列の一致を人物又は人口の独立性に換算しない。

## 四つの保持設定と権限

これは具体的な四つの**想定設定**であり、実機のACLや外部保管を観測した結果ではない。
現 `run` はlocal anchorをroot内へ作る。Eへの自動転送・外部storeへの書込みは行わない。
保護された外部storeの保持者・書込者・保管時点を確認できなければ、その欄をunknownとする。
root外のpathへコピーしただけでは同権限writerから保護された独立保管とは限らない。
権限表の仮定、実際の宣言、確認済みの証拠を別に記録する。

| 設定ID | 仮定する権限 | 何を誰が保持するか | 保持段階 | 言える範囲と不足 |
|---|---|---|---|---|
| worker_only | Wがrun root・local anchor・成果fileを管理。truthも信頼された親の管理下 | Wのみがlocal plan/predict/report参照を保持。Eの外部控えはなし | 各local stageの保存時。外部保持の段階は存在しない | local参照を変えない通常の単葉破損は不一致。Wが全chainを作り直した場合、独立な旧期待値がなく評価独立性は未確認 |
| evaluator_plan | Wはrootを書けるが、Eの別storeを書けないと仮定。実ACLは別確認 | Eはprepare時の `plan.anchor.json` 参照の控えP_refを保持。predict/report外部控えは保持していない | prepare完了後、将来の生成・予測より前 | P_refの指すplanとその列挙入力/source等の整合を確認できる。将来predict fileのdigestや事前確定を保証しない |
| evaluator_predict | Wはrootを書けるがEの別storeを書けないと仮定。truth利用順序も信頼された運用で区別 | Eは `predict-seal.json` の参照Y_refを保持。planのprepare時点での外部保持やreport保持は別記録がなければ未確認 | predict完了後、calibrate/scoreがtruthを採点に使う前 | Y_refに対応する列挙予測・receiptと内包plan参照を比較できる。plan自体がprepare時点で外部保持されたとは遡及しない。実主体・先読み・正しい計算は未確認 |
| publisher_hash_only | Pが公開fileとhash一覧を同時に配布。独立評価者の事前控えはない | 受領者は受領したfile/hashの控えを保持できるが、発行者の身元と過去stageは別確認 | 公開・受領時。生成/予測/採点より後の場合もある | 受領後のbytes比較の手掛かり。配布者がfileとhashを同時に変更できる状況から過去の予測確定・独立評価・権利を認証しない |

P_ref/Y_refは本書の説明名であり、新しいruntime fieldではない。
Eがplanとpredictの両方を別保持した場合は、両方の取得段階をそれぞれ記録する。
片方を持つことから、他方も保持していたと補完しない。
reportの外部参照R_refも、実際に採点後に受領・保護した場合にだけ保持済みと記録する。
後からR_refを作った事実を、予測やcalibrationの先行確定へ読み替えない。

## 現在のstageとartifact

表の「外部保持」は運用で選ぶ操作であり、runnerが自動で行う操作ではない。
prepareの信頼された親はdatasetとtruthを作成・保持し得る。
「truth利用前」はcalibrate/scoreの採点上の開封順序であり、親が一度もtruthを知らないという意味ではない。

| 段階 | 現artifact／source symbol | その段階で作られるもの | 外部で保護するなら誰がいつ何を保持するか |
|---|---|---|---|
| prepare | `plan.lock.json`, `plan.anchor.json`; `runner.prepare/_save` | config/source/environment/adapterと列挙episode leaves等。plan参照はpath/bytes/SHAを含む | Eがprepare完了時のP_refを、将来生成・予測より前に別保持。実施しなければ未保持 |
| generate | `tasks/.../receipt.json`, release leaves, `generate-seal.json.anchor.json`; `_stage/_seal` | 列挙generation receipts/recordsとplan参照 | Eがgenerationまでを固定したい場合のみ実参照を別保持。plan保持からこのseal保持を補完しない |
| predict | `tasks/.../prediction.json`, receipts, `predict-seal.json.anchor.json`; `_stage.publish/_seal` | 全列挙episode×familyの予測と入力/出力receipt。shape等を確認してから予測leaf・receiptを保存 | Eがpredict完了後・calibrate/scoreのtruth利用前にY_refを別保持 |
| calibrate/selection | `calibration-seal.json.anchor.json`; `runner.calibrate` / `attribute_evaluation.calibrate` | predict参照に結ぶ選択・閾値又はAIA診断。evaluation truthをこの選択に使わない現経路 | Eが選択の確定まで示す場合、その完了時の参照をscoreより前に別保持。Y_refだけではcalibration seal保持を主張しない |
| score/report | `evaluation-metrics.json`, `report.json.anchor.json`; `runner.score` / `attribute_evaluation.score` | plan/predict/calibration/metricsを参照するreport | E又は受領者が採点後のR_refを実際に取得した場合だけ保持済みと記録 |
| invocation/status | `invocations/...json`, execution status; `runner.run` | 呼出時間・資源・stage等の運用記録 | 必要なら運用担当が別保持。local時計やreceiptの文字列を第三者の時刻証明へ換算しない |

`_seal(name, value)` はJSONを保存し、その参照を **同じroot内** の
`{name}.anchor.json` に保存する。`_read_seal` はそのlocal anchorを読み、
当該seal fileを `verified_json` で確認する。これだけで任意の推移閉包を探索するわけではない。
`_verified_predictions` が現在たどる範囲は、内包plan参照、plan内episode×family coverage、
列挙receiptのinputs/outputs、release/prediction leavesとquery ID整合である。
未列挙fileや外部状態も全て検証した、という表示を追加しない。
report再読込みでは現在のscore経路がplan/predict/calibration/metrics参照を照合する。

CLI `run --anchor` とPython `run(..., anchor=...)` は**既存plan digestの照合**である。
既存local `plan.anchor.json` のsha256とcallerの値を比較してからplanとconfig/source/env等を確認する。
初回prepareに外部anchorを指定して新planを発行させる入口ではなく、既存prepared runが必要である。
外部Y_ref/R_refを渡す汎用照合CLIはこのsourceでは実装していない。
`run(until="score")` は既定で採点まで続けるため、途中の外部保持を自動保証しない。
既存の `until="predict"` で停止して外部保持する運用を選ぶ場合も、保持者・保護権限・順序の実記録が必要である。
別workflowの同名stageをこのtableへ無条件に当てはめず、そのworkflowの実symbolと参照を別に確認する。

## 受入・拒否の期待表

以下は上記sourceを静的に読んだ仕様上の期待結果であり、破損試験の実行結果ではない。

| 状況 | 比較する保持者・期待値と確定段階 | 受入・拒否／主張の範囲 |
|---|---|---|
| 通常の単葉破損、参照を維持 | W又はEが対象stage完了時の元参照を保持し、比較時にも変えない | `verify` がpath/bytes/SHAの不一致を拒否。参照更新まで同時に許した場合とは区別 |
| local全再計算、外部期待値なし | worker_only。比較者も現在のroot内anchorしか持たない | 作り直した全参照が自己整合なら元chainとの差を外から確定できず、独立性は未確認。現APIが独立な旧記録を生成するわけではない |
| planだけ外部保持、将来の予測を別生成 | EのP_refはprepare時に確定、Y_refは未保持 | planに後から生成される予測fileのexpected digestはない。plan一致だけで将来予測が事前に封印されたとは受理しない |
| predict sealを外部保持後、列挙予測を書換え | Eがtruth利用前に受領・保護したY_refを比較時に維持 | 元Y_refと参照先を照合するなら変更は不一致。local anchorの再計算を外部Y_refの更新として採用しない。汎用照合API実装はT01-W02 |
| reportだけ後から再封印・配布 | 公開時又は採点後のR_refしか保持していない | report bytesの受領後比較と、予測・calibrationの先行確定は別。先行sealの外部保持を補完しない |
| sealを照合してから同rootでrun再開 | 現local seal参照、既存reportがある状態 | 既存receipt/reportの再利用は起こり得る。検証済み再読込みを「再計算して一致」と数えない |
| 任意PII・所有権・licenseの問い | データowner/権利者の別証拠を採用前に確認 | hash・seal・release-auditの技術検査だけから権利付与や任意PII不在を保証しない。現owner license決定待ちを維持 |

planがseedとsourceを記録して決定的計算の再現を助けることと、
将来の予測artifactのbytesをその時点でsealしたことは別である。
外部Y_refがあっても、予測時にtruthを先読みしなかったという事実には、
信頼された主体・権限境界・保持順序の別証拠が必要となる。

## 同権限writer、再読込み、再計算の限界

`publish` はAPI経由で既存の同名異bytesを拒否し、temporary file、link、fsyncで保存する。
これはrun rootを直接書き換えられるOSユーザーの権限を取り除く機能ではない。
`exclusive_run` のflockとmode設定も、協調する実行者の再開管理であり、
同権限の敵対writerへ暗号的な真正性を提供しない。
`verified_json` は `verify` 後に別の `read_json` で読み直すため、
検査とparseの間で同権限writerが変更できる場合の完全な防御とはしない。
一回読みの外部期待seal APIはT01-W02の後続作業である。

通常serial/processのcallable引数からtruth等を除く契約は、同一OSユーザーのfile到達権限を
自動的に隔離する契約ではない。AIAの合法release/backgroundのtargetと公開schemaを
query自身の隠されたtruthと混同しない。具体的なOS隔離・依存mount・実行traceの確認は別証拠である。

計算正当性の確認では、まず保持した予測・truth・単位・式から指標を独立に再集計する。
元方式の再現は、信頼された入力、source/依存/RNG、fit/predict役割を固定した別の検証になる。
同じrootに既存reportがあると `score` は参照を確認してreportを返す経路を持つため、
`run` の再呼出しだけでどちらの再計算も完了したとは言わない。
必要な再計算は、元成果を上書きしない別root又は独立実装で記録し、
追加の実行が必要な場合はそのsource-bound reviewと実行条件に従う。
同じ実装の再実行一致は再現性の証拠であり、数式・単位・科学的主張の正当性をそれだけで証明しない。
独立再集計にも採用した式とtruthの信頼性という前提があり、その前提を検証記録に残す。

## 外部保持の運用記録と未確認事項

各主張には保持者、外部期待参照、対象stage、受領・確定がどの利用より前か、
書込権限と確認方法を記録する。未確認はunknown/needs_evidenceとして残す。
外部期待値は現在のrun rootから黙って補完しない。
この文書の想定設定を、実際の外部保持や実装済みACLとしてreportへ転記しない。
plan/predict/reportの実内容やprivate ID・truthをpublic treeへそのまま公開しない。

署名・key発行、外部storeのACL/担当分離、第三者時刻証明・保持時点の認証は、
それぞれ別の意思決定と実装・検証記録を必要とする。ここで採用・実装・認証済みとはしない。
自己申告の署名名、主体名、保管時刻を信頼の根拠へ自動昇格しない。
科学的な原著忠実性、性能、DP、実人口独立性、PII・権利はそれぞれ固有の証拠へ結ぶ。

既存callable/default、checkpoint、receipt、run anchorと旧sourceは変更しない。
文書追加から旧成果を変換・再封印せず、再開は当時のsource/lockを使う。
これはZoo独自の証拠・権限仕様であり、method実装や計算bytesの接続承認ではない。

## 今回読んだsource

原T01-W01の三step・二受入・静的検証を次の実bytesへ対応付けた。
下表は公開済み145 source snapshotから読んだbytesである。
適用済み151では下記二fileにopt-in group_uncertainty分岐の追加を観測した。
関連27symbol中25は位置を除くASTが一致し、二つのscoreは追加分岐を除く元のbodyが一致する。
追加分岐はreportの検証・計算の呼出しであり、外部保持・認証・再計算の境界を追加保証しない。
追加数値処理の正当性・完成実行はこの文書の範囲外である。
歴史的145 source contextと別の151 transitionを分け、
追加・変更された未レビューsourceへこの記録の承認を流用しない。
本書は他workflowや151の完成実行・検証を証明しない。

| project相対file | reviewed scope | SHA-256 |
|---|---|---|
| `src/shadow_zoo/artifacts.py` | reference / verify / verified_json / publish / JSON保存 | `834e11b41b805533e59fe7f5c1ef3a6bfc4dc6bf54a96c706643cfcc8195cb2b` |
| `src/shadow_zoo/runner.py` | prepare / source契約 / local seal / coverage / MIA校正・score / run再開 | `f482e549483812dbd0fa6a804fb579a525cf14a313d704581f6fb9b96caa7607` |
| `src/shadow_zoo/attribute_evaluation.py` | AIA calibration / score / reportの再利用 | `e760b196a5042e0d005a9f6a8c4dbf43dad0eb76ae41f653194461cc5677f95d` |
| `src/shadow_zoo/execution.py` | exclusive_run: 協調flockとmode | `11fab28183af4d2dc4a8ec2bf5a286d6f07098b1ad131ab3bfc32e8862f63ab6` |
| `src/shadow_zoo/__main__.py` | _main: run --anchor/--until、汎用外部seal CLIなし | `c16ebdf1e5a802e484143799988f4f0d86ba93384721b32749c811a7d1f3e182` |
| `src/shadow_zoo/release_audit.py` | audit: 技術tree検査とpublication_readyの区分 | `f3f498b2eed986153a3c3c46336135319f75d678b72b3c9f2c60ee9341719d2a` |
| `uv.lock` | 観測sourceの固定依存記録、動的依存全体の証明ではない | `fd61aca912d66679a5daf970238bd651e1d61994ff4a81c1fde38d13a1b13b9f` |

各symbolの行位置・captured bytesと主張・保持設定の対応は、T01-W01の私有static reviewへ保存する。
未実施の動的検証・store/ACL・署名・時刻認証は、その未実施状態を保持する。

適用済み151の関連file（上表の145と別の観測）:

| file | actual151 SHA-256 | T01で比較した差分 |
|---|---|---|
| `src/shadow_zoo/runner.py` | `fbb9370a5e50cc3ded0e1a7b31b567c6e60b3298f5be9a14ee37f8f557c73c9d` | score内の明示opt-in分岐。信頼・seal境界の追加保証なし |
| `src/shadow_zoo/attribute_evaluation.py` | `e2a2368c20f148a802e9918072ab1fe551f491192f4a2d736118173909671a53` | score内の明示opt-in分岐。信頼・seal境界の追加保証なし |

145のcaptured bytesと151のcaptured bytesは、別locatorで私有reviewに保存する。
source pathの現在bytesを歴史的145hashと同一と表示しない。
