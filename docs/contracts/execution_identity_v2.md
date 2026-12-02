# 実行 identity-v2 の範囲と移行に関する決定記録

D07-W02 / 2026-10-20 / decision record。文書の決定は完了対象であり、共通 identity-v2 の実装・schema・runner 接続の完成を示さない。現在の `run` / `propose` / `environment()` の引数、戻り値、通常設定、旧 lock / anchor / receipt を変更しない。

決定は `WP-experiment_identity-02` の共通契約へ集約する。将来の実装正本は AB03-W01 の `environment_contract.py` とし、BO 専用の別 manifest / digest encoding を作らない。D07-W02 の内部依存は空、AB03-W01 と同じ package に属するが、本書の完成だけで package 全体や AB03 の実装受入を完了扱いにしない。experiment_identity / public_distribution / agent_harness との連携は原要求どおり非 blocking である。

## 現在の証拠と保証の範囲

以下は本書作成時に固定した source の静的観測である。原 assessment の runner SHA `ef02bd3c53758378fbd4bc71942c2c4c27bb55c1fccd7f41d2e440ad478352bb` と現在の runner は異なる。原レビュー・QA は歴史資料として残し、旧行番号を現在の body の位置としない。

| 固定 source / symbol | SHA-256 | この文書が使う事実 |
| --- | --- | --- |
| `runner.py`: `environment` L136–158, `source_files` L161–173, `source_contract` L176–181, `prepare` L237–525 | `bf00c7a2add4586fd24a9bd5417b64e4cd392fce3ee7719cd009e47931948e9c` | Python/package version、明示 backend、package Python と adapter 宣言 source、dataset custody、再開比較 |
| `bayesian_search.py`: `run` L184–278 | `a3907b18906746fdca3543c346bad0ecfb54e016c17ebeb5aa31f6f1037135d4` | search lock に config / environment / package Python reference を固定し、未選択も含む両 role の全候補を prepare |
| `generalization.py`: `prepare` L221–339 | `a6cc2d80cd837f35742cf19bd72972ddb85b8b95664c64ad79d31e99418e876d` | config / sources / environment / adapter と external dataset / snapshot の再検証 |
| `methods/backends.py`: `backend_contract` L30–66 | `e095ba869e8cd485f8bfe514b1efc504d0434036cdee09d4e068eb90a35011c1` | 明示 service symbol と source / helper bytes。任意 callable の推移依存を自動発見しない |
| `methods/configured.py`: `prepare_inputs` L183–275 | `f4b58b6ccb3fda70ab5220d70a460a05c5b6e8999682ba306984472154becae8` | 具体 setting contract を監査へ渡す。version identity はこの設定監査を代替しない |
| `method_audit.py`: `MethodAudits` L34–267 | `059397e7314197158eb9855f8fd7d01e59acd68142aa3981554b7fbd0e2f2535` | v1 source-bound review と明示 v2 metadata admission を分ける |
| `artifacts.py`: `json_bytes`, `publish`, `reference`, `verified_bytes_once` | `d18432611ecf60685c8861b07ec6ddfc65058b5971476da8e4ae9490a764d6f6` | 旧 canonical JSON / immutable publication と個別 byte reference。新 identity codec の黙示的な変更はしない |
| `isolation.py`: `backend_contract` L17–24, `command` L27–70 | `ad3b87230686e9ce921b428f41ffad31d77da81fabe94e068cbd59f07eeda4ee` | bubblewrap を要求した既存経路はその executable / version / SHA と readonly bind 等を持つ。全 dependency closure の証明ではない |
| `runtime_manifest.py`: `RuntimeManifest`, `verify_runtime_manifest`, `verify_physical_runtime`, `verify_loaded_runtime`, `verify_active_python` | `b8ffe379040c55994eb5236d03762531d8e56975d2af6d2c29026ca826572ebc` | 既存の明示 runtime-v2 byte / origin / interpreter 検査。共通 environment identity-v2 と同一 schema ではない |
| `release_audit.py`: `audit` L187–324 | `c7408cb4b4ab065efb8819af8e2551cfcd60a677d4c6d997a70175bd1bb482bc` | 現 wheel inventory は path / bytes を記録する。これを完全な RECORD / installed closure の検証済み証拠にしない |

`environment()` は `platform.python_version()` と11 distribution の `importlib.metadata.version()`、`method_backends` を返す。11件は numpy, pandas, scipy, scikit-learn, threadpoolctl, joblib, narwhals, python-dateutil, pytz, tzdata, six。Zoo distribution 自身の version、optional extras の全推移依存、wheel bytes、全 native library、CPU をこの11件一覧から推定しない。`method_backends` の実際の値は呼出し時の明示 service context に依存する。既存 group-v2 の opt-in は group protocol の版であり、environment identity-v2 の実装を意味しない。

本書の読み取り専用 metadata 観測は CPython **3.11.11**、Zoo distribution **0.1.0**、numpy **2.4.6**、pandas **2.3.3**、scipy **1.17.1**、scikit-learn **1.9.0**、threadpoolctl **3.6.0**、joblib **1.5.3**、narwhals **2.26.0**、python-dateutil **2.9.0.post0**、pytz **2026.5**、tzdata **2026.5**、six **1.17.0**。これは各 dist-info の METADATA を読む観測で、対象 package を import せず、`runner.environment()` も呼び出していない。実験環境全体の確認済み manifest ではない。

観測 process の実 interpreter file SHA-256 は `89b2f5166fb529c259aedd43e5f718c60e35d58e630cb40ae6accb48fc4f961a`、ABI cache tag は `cpython-311`。これも stdlib / dynamic loader / 実験 worker 全体の同一性を示さない。package Python の disk inventory は観測時185件、その canonical inventory digest は `f63a99bdeda883238f755990031957a2a4b4c5d18c6a262d23efdc77436249aa`。件数を将来の前提にせず、loaded namespace や native closure と同一視しない。

v1 の package source は単一の version 字句ではなく、`source_files` の package 全 Python と宣言 adapter function / helper / prepare source に対する label / SHA / bytes の列である。search 側は package Python reference を別途 lock する。行/group cell の `prepare` は config / sources / environment / adapters、外部 dataset reference と source snapshots を比較する。初回の外部 dataset は `loaded_source_hashes` が読んだ CSV 等の bytes と対応することを要求する。generalization も別の prepare 入口で同様の dataset custody と capture 後 source 比較を持つ。

`adapter.source_files` の明示リストには非 Python file や wheel を含めることもでき、その場合 v1 source_contract はその宣言 bytes の差を検出し得る。「v1 はどんな wheel 差も見逃す」とは主張しない。一方、package 全 Python の走査から任意 asset / distribution RECORD / 全 native closure を自動的に取得する契約ではない。`backend_contract` の helper も呼出側の宣言で、返す source identity は basename と hash であり、推移依存の完全な layout manifest ではない。

本作業では dataset / run を選択せず、external dataset digest の実観測値は **null（未取得・dataset 未ロード）** である。実 dataset hash や run anchor を例から捏造しない。dataset identity / split / record lineage は環境 identity と別の入力契約であり、環境が一致してもその検証を省かない。

通常の config / source / input / 列挙 version drift の拒否経路と、build bytes / BLAS / CPU / loaded object / TOCTOU の保証は別である。disk source が同じでも、それより前に読み込んだ code object や monkey patch、native library の状態は同じとは限らない。capture 前後の hash 比較は有用だが、検査後の全変更を排除する OS 境界ではない。

原 QA の D07 はこの限界を受理している。U_resolution は D05 の期待例修正であり、D07 により強い保証を追加した訂正ではない。監査票の primary locator/hash と review 宣言は科学的妥当性の機械的証明にならない。現在の `_require_v2` は明示的に `method_execution_approved=False` を返し、reference bytes の検証を追加しても実行承認にはならない。

## すでに存在する明示 runtime-v2 との境界

`runner.verify_runtime_v2` / `capture_runtime_v2` は v1 prepare / source_contract の外にある。`runtime_manifest.py` の schema は `shadow-zoo-runtime-manifest-v2`。宣言 modules / assets / dependency wheel / native refs / lock / build config / interpreter を扱い、byte capture と wheel member 対応を検査する。全 import の自動発見や factory 実行、record-v2 run の実装ではない。

`verify_runtime_manifest` は宣言 bytes を検査し、caller-supplied origin はその由来も明記する。`verify_physical_runtime` は disk bytes と `sys.modules` の spec / file / package path を trusted process 内で観測し、未分類 namespace を報告する。`verify_loaded_runtime` は未分類があれば拒否する別入口である。`verify_active_python` は active `/proc/self/exe` の bytes 等を比較する。これらの存在を「v1 全 runner が自動的に使う」「任意依存 closure を網羅する」と言い換えない。

同 source は `stdlib_closure_verified=False`、`in_memory_code_authenticated=False`、`native_libraries_loaded_verified=False` を残す。`origins_verified` が true の経路でも、この限定は消えない。将来の environment-v2 はこの既存 evidence を型付き参照で再利用できるが、別 schema を黙って同じ digest と呼ばない。今回これら API は実行していない。

## 候補の比較と採否

| 候補 | 決定 | 取得できる証拠 / 限界 / 次の条件 |
| --- | --- | --- |
| Python / package version の項目 | legacy-v1 の version 項目として保存し、既存 source / backend / input guard も保持する。新 v2 の十分条件にはしない | version 項目だけでは同 version 別 build を区別できない。旧結果の保証を後から拡大しない |
| wheel 配布 artifact digest と installed RECORD / payload の対応 | v2 の使用 distribution ごとの evidence として採用方針 | wheel bytes と installed payload 対応を分ける。RECORD の記載だけで publisher 真正性や全 system library を証明しない。public_distribution owner が実 artifact / RECORD verifier / source 対応の正確な revision と receipt を提供してから verified にする |
| Python executable / implementation / patch / ABI / build と lock / build config digest | v2 field として採用方針 | executable digest だけでは stdlib・dynamic loader・全 system ABI は閉じない。未取得項目は null と理由を持ち、取得済み値と同等にしない |
| 使用 extras の直接・推移 distribution と数値 backend / OS / architecture / CPU feature 条件 | 宣言 profile closure に含める方針 | core11件に限定しない。実際に必要な optional / custom 依存を列挙する。BLAS 等は名称/版と対象 binary digest を分け、loaded library と disk file の対応も別 evidence。serial number 等を公開 identity に要求しない。未宣言 custom 依存は closure 不明として止める |
| immutable source snapshot から fresh process | v2 の起動契約として採用方針、現在未実装部分を残す | snapshot bytes / import roots / 起動 executable / entry point / args / thread/RNG 方針 / 起動 receipt を束縛する。単に directory 名を snapshot と呼ぶだけでは immutable でない。readonly mount と権限、外部 capability、書換え可能な別依存を agent_harness owner と確認する |
| loaded object の真正性、完全な TOCTOU 排除、署名 owner / truth 隔離 | build identity 単独の保証としては採用しない | in-memory code と disk の同一性、署名鍵の信頼、同権限攻撃や side channel は別 requirement。agent_harness / audit_immutability / process isolation の証拠を別に参照する。fresh process だけで成立したことにしない |

使用 profile closure の正本を AB03 が定義する。無関係な dev distribution は宣言 closure 外なら科学計算 identity を変えない。依存を隠してこの条件を満たした扱いにはできない。実行に必要な依存・extras・backend はすべて宣言する。必須依存欠落と未宣言 custom 依存は当該 v2 実行の不足理由であり、方式の研究価値や catalog 掲載可否の判断ではない。

null の一致は verification の一致ではない。各観測項目は値、取得 status、evidence reference、取得不能理由、取得すべき次条件を持つ。`not_observed` / `unavailable` / `not_applicable` は意味を分け、not_applicable には profile 根拠が必要である。未取得 closure を含む宣言 manifest は保存できても、完全 closure や強い実行同一性を主張せず、要求 profile の admission 条件を満たすまで実行承認へ昇格しない。

現在、実 wheel artifact、完全な installed payload / native / stdlib closure、実験 process の loaded object 真正性、fresh immutable 起動の receipt は未取得である。値は null、成功率や実行結果も null。利用可能な dist-info METADATA / RECORD の disk digest を観測しても、これらの未取得項目を埋めたことにしない。

## 共通 reference と version 移行

採用するのは **一つの identity-v2 manifest の digest を search / cell / generalization から同じ参照型で束縛する構成** である。wire の field 名・schema version・canonical bytes・差分 API は AB03 の一つの実装正本で固定し、他入口が独自 encoding を作らない。

次の表は decision の参照案であり、現在受理される JSON schema の追加ではない。候補名 `execution_identity_ref` は AB03 owner との照合対象である。最終 wire 名の承認・実装は未取得であり、現 v1 config に追加しない。

| 対象 | 新規 v2 の参照案 | 保存する別の binding |
| --- | --- | --- |
| identity document | `schema_version` で明示選択する共通 environment / execution identity-v2。使用 profile / dependency graph / source/runtime reference / 各取得 status を canonical 化し digest を計算 | owner署名/隔離/原著監査は別 evidence |
| search lock | 共通 `execution_identity_ref = {path, sha256, bytes}` を一回束縛 | config / 候補全集合 / source / 開発確認 role / input・plan refs |
| row/group cell plan | 同じ型で同じ manifest digest を参照し、search の参照と一致を確認 | adapter設定 / dataset custody / split / task / seeds / source snapshots |
| generalization plan | 同じ型と比較 API を利用し、全 world に必要な closure の和集合を宣言 | world / role / population と source/input identity |
| 使用 profile が異なる場合 | 同じ形式でも digest の一致を偽装しない。親searchが子profile集合と各manifest refsを固定し、各cellが対応refを持つ設計を AB03 と確定する | 別profileのclosureを無断で欠落させない。未決の binding 実装を本書で実現済みにしない |

digest は内容参照であり、自己 hash field を manifest 自身の対象 bytes へ循環的に含めない。canonical codec / type / array ordering / distribution name 正規化 / reference 安全性を一つの正本で決める。現在の `artifacts.json_bytes` と `method_audit._canonical_bytes` は異なる既存 encoding なので、どちらかを旧 artifact の再解釈へ流用しない。本書は v2 の具体的な bytes / digest 値を生成しない。

| 経路 | 読む/再開する source と output | 移行の決定 |
| --- | --- | --- |
| legacy-v1 | 元の固定 source / wheel / dependency 環境と元 config / anchors を用いる | 旧 lock / receipt / report を byte 単位で保存。新field注入・in-place変換・新sourceによる継続をしない |
| 旧環境が用意できない legacy-v1 | 読み取り専用で証拠を保管し、再開できない理由を記録 | 環境を推測して成功扱いにしない。再開結果は未取得 |
| 新規 opt-in v2 | 新 schema / 新 source / 再レビューした依存 closure / 新 output root / 新 anchors | 旧 anchor は必要なら親 provenance として参照する。旧 receipt を v2 receipt と呼び直さない |
| v2 の source / wheel / backend / required optional / platform 等が変化 | 差分を保存し、新run/newoutputとする | 再開前の差分拒否を将来実装で検証する。既存 guard を緩めない |

legacy-v1 に wheel digest を後付けしたり、新しい mandatory v2 gate を遡及適用したりしない。旧経路の source / backend / input guard と限定された保証範囲をともに保存する。強い同一性の不足を隠すことも、新 v2 が未実装だから旧固定sourceの正当な再開を禁止することもしない。

全 bytes が同じという scope の evidence だけで bitwise 数値再現、RNG state、parallel scheduling、性能、DP、人口一般化を保証しない。config / seeds / inputs / audit / execution policy の契約も必要である。資源観測は batching / concurrency の根拠であり、方式採否の根拠にはしない。

## 固定した静的対照例

すべて **紙上の契約対照**。parameter は表に固定、乱数を使わないので全例 `seed = not_applicable`。`aa…` / `bb…` は64桁の人工 SHA 字句であり実 artifact の digest ではない。`H(M)` は将来 AB03 codec による manifest digest の記号であり、ここでは計算・実装していない。異なる canonical bytes の digest 非一致は SHA-256 collision resistance を前提とする。

| ID | 固定入力と一因子差 | 期待する判定と残る限界 |
| --- | --- | --- |
| I01 | 同一 profile / config / input / source、取得済み wheel / executable / backend refs 全て同じ | 宣言 scope の比較一致。性能や code object 真正性の証明にはしない |
| I02 | distribution=`numpy`, version=`2.4.6` は同じ。wheel A=`aa…`、wheel B=`bb…`、両者の payload は別で、それぞれ正しく束縛 | v1 version 部分は同じになり得る。新 manifest の wheel ref が異なり `H(M_A) != H(M_B)`、同 output 再開を拒否すべき |
| I03 | wheel A とその宣言 digest は保持し、対応する installed payload だけ変える | installed payload と wheel 対応の integrity 検証失敗。黙って identity を再発行して同 run を継続しない。RECORD 記載のみを信じない |
| I04 | required optional=`lifelines 0.30.3` から別版へ変更。あるいは同版で使用 BLAS file SHA `aa…`→`bb…` | 各々独立の変更として identity 差、新 output。実例のbackend成功は未取得 |
| I05 | native closure が両方 `value=null,status=unavailable` | 値が等しくても verified equality ではない。必要 profile では不足理由と次取得条件を返し、強い同一性を不成立にする |
| I06 | 宣言使用 closure 外の dev-only distribution を追加。他の source/input/profile は固定 | v2 科学計算 closure の identity を変えない設計。実は使用される依存ならこの前提に当てはまらない |
| I07 | Python version=`3.11.11` と ABI は同じ、実 executable SHA `aa…`→`bb…` | executable field の差。version 一致から同 build と推定しない |
| I08 | disk source / manifest は同じ、import 後に function object だけ差し替える | disk 比較一致はあり得る。in-memory 認証は未確認。署名/隔離/fresh起動の別検討を要する |
| I09 | hash 読取後に可変 dependency を差し替える | 一時点の hash だけでは TOCTOU 排除を主張しない。不可変起動・権限の証拠が必要 |
| I10 | 旧 v1 lock と receipt が存在。新文書 / 新実装で v2 field を追記しようとする | 追記しない。旧固定sourceの再開経路を保存し、新 v2 は別outputと親refを持つ |
| I11 | search は manifest A、同一profileのcellは manifest B を参照 | 同じ ref 型でも digest mismatch を拒否すべき。search専用の version-only比較を残さない |
| I12 | wheel / executable / closure が同じ、owner署名又はtruth mount policy が未確認 | build一致を根拠に owner真正性・truth非公開・実行承認を与えない |
| I13 | custom adapter の必要 dependency が未宣言 | closure未確定として当該v2 admissionを停止。未評価方式は理由と次条件を付けて可視のまま保持 |

I02 は入力・期待差の具体的対照であり、実際に別 wheel を作成・導入した検査結果ではない。I03–I13 も動的拒否を実装したとの宣言ではない。受入は対照の妥当性と移行方針の静的 review である。

## 未決定事項と次の着手条件

| 論点 | 現在の判断 / 不足 | 次の具体条件と担当 |
| --- | --- | --- |
| 共通 field / version / codec / 差分 API / profile union | 共通正本へ集約を決定。最終 wire と使用 closure の実測は未取得 | experiment_identity / AB03 が field・version・移行表を本書と照合し、全 runner の具体 setting / extras / custom依存を列挙する |
| wheel / RECORD / source対応 | 内容 digest と対応検査を採用方針。実 artifact と verifier evidence は未取得 | public_distribution / audit_source_closure が正確な artifact・RECORD規則・source対応の revision/hash と review を固定する |
| Python / native / OS / architecture 観測 | 読める metadata と必要な binary evidence を分ける。完全closureは未取得 | profileごとの取得器と unavailable policy を定め、required item欠落/同version別wheel/BLAS-only差/無関係dev追加を将来fixtureで検証する |
| immutable fresh process / signed owner / truth isolation | 起動条件を採用方針、identityだけでの成立は認めない | agent_harness / isolation owner が permission・mount・loader・入力可視性・鍵信頼・processの観測証拠を別 contract としてレビューする |
| 実装・接続 | D07は文書のみ。audit.required=false はこの文書作業の範囲 | 変更bytes・独自spec・全影響settingを新source-bound静的reviewへ束縛する。数値/backend/lifecycle/interface/再開の未解決点には必要な動的auditを行い、受入後の接続を別途判定する。旧hashの差替えだけで承認しない |

dependency/build pin変更、任意コード接続、監査closure追加、identity-v2の具体採用時に再検討する。現時点で実装成功を予告しない。catalog の数値上限を設けず、新しい mechanism の研究着手を他方式の失敗待ちにしない。本記録は大会性能・DP保証・人口一般化・原著適合・公開権利の証明ではない。
