# Agent harnessの信頼主体とdeployment決定票

U02-W01のZoo独自契約。正本は本書と `../examples/agent_harness_policy.json`。
状態は `not_deployed`、保証scopeは `contract_only`、`secure_ready=false` である。
実UID、host、ACL、endpoint、backend、秘密store、公開trust rootのowner記録は未提出。
本書は配置、鍵、権限、API、runtimeを作成・変更していない。同一UIDのデモを行う場合の
表示は必ず `trusted_process_only` とする。この決定票の静的受入と、将来の実配置受入を分ける。

## 起源と現sourceの範囲

起源は原計画 `themes/U.json` のU02-W01と統合backlogのWP-agent_harness-01、
external dependency補正、`integration_agent.md`、R04-W02/T03-W01の要求である。
current_delta indexにU02-W01の個別修正はない。文書を実backend待ちにしないという統合補正を
採用する。実owner入力と動的結果receiptを同時に要求して検証開始を循環させない。
別論文・別実装の再現又はmethod承認とは分類しない。静的reviewのsource hashは別票に固定する。

`isolation.backend_contract/command/probe` はmethod workerのreadonly allowlist、環境、
network/PID namespaceとbackend一致を扱う。親Agentから評価serviceへの境界は提供しない。
`runner.prepare` はtruthをrun領域へ事前保存し、`calibrate` と評価が読む。
同じUIDでその領域が読めるときに「未開封」という意味上の順だけでは秘密を保護しない。
`bayesian_search.run` は全候補prepare後にdevelopmentを評価し、selection seal後にconfirmationへ
進む。これらの既存trusted処理を別ownerの評価serviceへ変更済みとは記録しない。
R04のgeneralization threat modelとT02/T03のworker試験も親Agent境界へ拡張したとは扱わない。

## 主体と変更の権限

`agent` は任意コードを作るsource author、`method_worker` は承認snapshotだけを実行する
短命process。`dataset_owner` は入力権利・custody・確認sourceを管理する。
`evaluation_owner` は固定metric、校正、開封、返却とserviceを管理する。
`review_signer` は独立source reviewと署名keyを管理し、`operator` は起動・停止等の運用を担う。
主体は役割であってUIDや実在組織の認証ではない。Agentがreview_signer/evaluation_ownerを
兼務できる実権限を持つ配置はsecure候補として受理しない。
管理者・kernel・hypervisor・物理hostを信頼基盤に含める。operatorにroot/管理権がある場合は
秘密へ到達できる権限をowner記録へ明示する。下表の通常API権限だけで管理者からの保護を主張しない。

## Resource × actorの正本表

この表は将来配置の規範であり現hostのACL測定値ではない。`r`読取、`rw`読取/更新、`n`拒否、
`append`はowner認証下の追記のみ。`use`はjob限定credentialの提示だけで発行権を含まない。
`issue_revoke`はcredentialの発行・失効、`open_after_seals`は下記順序とowner認可後だけの読取。
秘密のownerは各行に指定する。resourceを経由したコピー・cache・logも元の可視性を継承する。

| resource | owner | agent | method_worker | dataset_owner | evaluation_owner | review_signer | operator |
|---|---|---|---|---|---|---|---|
| candidate_source | agent | rw | n | n | r | r | n |
| reviewed_source_snapshot | review_signer | r | r | n | r | rw | n |
| dependency_snapshot | review_signer | r | r | n | r | rw | n |
| development_results | evaluation_owner | r | n | n | rw | r | n |
| permitted_fit_inputs_labels | dataset_owner | r | r | rw | r | r | n |
| calibration_visible_inputs | dataset_owner | n | r | rw | r | n | n |
| calibration_truth | evaluation_owner | n | n | r | rw | n | n |
| confirmation_visible_inputs | dataset_owner | n | r | rw | r | n | n |
| confirmation_truth | dataset_owner | n | n | rw | open_after_seals | n | n |
| metric_code | evaluation_owner | r | n | n | rw | r | n |
| public_log | evaluation_owner | r | n | n | rw | r | r |
| private_log | evaluation_owner | n | n | n | rw | n | n |
| private_cache | evaluation_owner | n | n | n | rw | n | n |
| public_anchor_receipt | evaluation_owner | r | n | r | append | r | r |
| review_signing_key | review_signer | n | n | n | n | rw | n |
| service_auth_key | evaluation_owner | n | n | n | rw | n | n |
| agent_job_credential | evaluation_owner | use | n | n | issue_revoke | n | n |
| review_trust_root | evaluation_owner | r | n | n | rw | r | n |
| confirmation_custody_history | dataset_owner | n | n | append | r | n | n |
| worker_output | evaluation_owner | n | rw | n | r | n | n |

可変 `candidate_source` のworkspaceをworkerへmountしない。
review後の同一bytesをdigest解決した `reviewed_source_snapshot` だけを起動する。
snapshot/dependencyの `rw` は新versionの採取・承認権で、既存封印bytesの上書き権ではない。
`metric_code` と `review_trust_root` は公開読取を許すがsource authorの改変を拒否する。
metric変更は独立ownerの新versionと新source review・新runを必要とする。
review_signerは承認に必要な公開schema/許可fit資料のみを読み、確認truthの権限を得ない。
許可fit labelsはdataset_ownerの明示的許可範囲だけで、公開かどうかから推測しない。
校正/確認visible inputはworkerの当該jobだけへ渡し、Agentへ生データとして戻さない。
dataset_ownerが入力/校正truthを読む権限はcustody上の信頼であり、source authorとの兼務は許さない。
確認truthをevaluation_ownerが開く条件とdataset_owner自身のcustody読取を混同しない。
worker outputは未信頼入力としてsize/schema/有限値/ID/順序を検査し、許可結果だけを公開する。
public anchorはowner保持の外部期待digestで照合し、callerが同時に書けるhashを信頼根にしない。
private log/cacheはscore/label/source行/secretの混入を想定し、public logに例外trace、環境値、
ファイル内容、私有locator、認証情報をそのまま出さない。public logのr権限はsanitized結果に限る。
OS rootによる緊急読取は通常表の暗黙例外にせずowner承認・目的・時刻・対象を別receiptへ残す。

## 実配置のowner記録と六つの経路

ownerは別OS principal又は別hostのどちらかを選ぶ。現exampleの `selection=null` は未選択。
各actorの実UID/host/service identity、管理権、非共有領域のACL/mount map、backendの
executable/version/実bytes SHA-256、依存rootを外部deployment recordへ記す。
Agentが管理者権限、共有group、ptrace、同ownerのcredential、書込可能な依存root等を通して
評価serviceを変更できないことを対象環境で検証する。別UIDの文字列だけでは受理しない。

| 経路 | 配置で必要な制御・確認 | 反証・停止条件 |
|---|---|---|
| filesystem | private truth/calibration/store/cache/log/keyを非共有owner領域へ分け、digest解決snapshotとjob可視入力のみreadonly mount。ancestor/symlink/helper/dependency rootを確認 | Agent/workerが秘密を読取/変更、又はmetric/trust rootを変更できる（許可済公開読取は維持） |
| environment | clearenv後の固定allowlist。秘密key/tokenを親からworkerへ継承しない。Agent credentialはAgent clientだけが使う | env・例外・childへ私有値が漏れる |
| network | workerはdeny、Agentはowner記録の認証済job endpointだけ。別hostは相互認証transport、local socketは実peer identity/ACLを照合 | localhost・外部host・別serviceで秘密又は直接scoreに到達する |
| PID/process | 親Agentを含めevaluator PID/process memory/FD/proc/IPCへ触れないOS配置。worker namespace検査は別scope | Agentがevaluatorのmemory/FD/secretを取得又はprocessへ注入する |
| log | private/publicを別owner領域に保管し、公開前に固定output契約で検査。cache/temp/core dumpも私有扱い | traceback・cache・logから早期truth/score/keyが得られる |
| API | 認証主体・action/run/digest・stageをowner保持stateと照合。raw truth、path mount、任意metric実行APIを公開しない | credentialなし、他run、失効済、早期開封又は直接scorer要求が通る |

この六経路に加えtimeout/出力検査/worker権限をT02/T03へ渡し、親Agentのcanary取得試験を
U02-W03へ渡す。canaryの早期取得は隔離主張の反証であり、そのrunを停止してsealed成果と
失敗証拠を保持する。kernel/native依存の安全性、resource exhaustion耐性、全side channel、
悪意ある管理者に対する完全保護をこの文書又は有限probeの成功から導かない。

全主体の経路権限はexampleの `actor_channels` の36cellを正本とする。filesystemの
`resource_access_table` は前表全cellを参照する。networkはAgentだけがjob endpointを使い、
workerは全拒否。dataset_ownerは認可済custody、evaluation_ownerはowner承認job/custody/review、
review_signerはreview、operatorはhealth/control endpointに限る。いずれも実endpoint未選択で、
他主体の例外を継承しない。全接続を認証・明示allowlistし、owner recordにないegressは拒否する。
envの私有値は当該owner processだけに保持する。dataset_owner/review_signerは自己processだけ、
evaluation_ownerは自己serviceと起動jobだけ、operatorはhealth/start/stopだけでmemory/FDを読まない。
dataset_ownerの私有custody logとreview_signerの私有review logも自己ownerが保管し公開へ漏らさない。
APIは各actorの下記担当actionに限り、operatorの停止権限は開封・採点権へ拡張しない。
root管理の実能力は別途管理権TCB欄に記すため、この通常権限表と同一視しない。

| actor | env | network | PID | log | API |
|---|---|---|---|---|---|
| agent | clientのみ・owner秘密なし | 認証job endpointのみ | client自己processのみ | sanitized public読取 | submit/fetch/cancelのみ |
| method_worker | clearenv固定allowlist・credentialなし | 全拒否 | job namespaceのみ | size検査済の未信頼outputのみ | owner service APIなし |
| dataset_owner | custody自己秘密のみ | 認可custodyのみ | custody自己processのみ | 私有custodyと公開sanitized | reserve/input認可/custodyのみ |
| evaluation_owner | service自己秘密のみ | owner承認job/custody/reviewのみ | 自己service/起動jobのみ | 私有評価と公開sanitized | 固定metric dispatch/seal/open/returnのみ |
| review_signer | 自己signing storeのみ | 認可reviewのみ | review自己processのみ | 私有reviewと公開sanitized | review/sign/revoke/rotateのみ |
| operator | sanitized制御・keyなし | 認可health/controlのみ | health/start/stop・memory/FD禁止 | sanitized healthのみ | health/start/stop・採点/開封禁止 |

## Request、認証、artifact ownership

単一の `agent-harness-v1` 意味契約を使い、BO/V別controllerを作らない。
以下はU02-W02 codecへ渡す仕様上のfield rosterであり、実装済みAPIではない。
全field必須、objectの未知field・重複key・型違い・未知version・非有限数を拒否する。
JSONはUTF-8、重複keyを許さず、入力size上限と各文字列/array/出力size上限はownerの
output contractへ正整数で事前固定する。上限未設定の接続は起動しない。巨大入力の打切りは
推測でデータを修復する処理にしない。identifierは空でない論理IDでpath/URLとして解釈しない。

| object | exact fieldsと型 |
|---|---|
| authenticated envelope | `protocol_version`=`agent-harness-v1`、`request_id/run_id/actor_id`非空文字列、`action`下記enum、`job_capability_ref`owner発行の論理参照、`nonce`非空文字列、`expires_at`owner検証UTC時刻文字列、`body`action別object |
| submit body | `hypothesis_ref/source_snapshot_ref/setting_ref/environment_ref/visible_payload_ref/input_authorization_ref/selection_seal_ref/review_receipt_ref/metric_definition_ref/output_contract_ref`は全てArtifactRef |
| fetch body | `job_id`非空文字列、`permitted_result_ref` ArtifactRef |
| cancel body | `job_id`非空文字列 |
| response | `protocol_version/request_id/run_id/job_id`非空文字列、`status`=`accepted/rejected/sealed/result_available/cancelled`、`permitted_artifact_refs` ArtifactRef array、`public_error_code` null又は固定公開error ID |
| ArtifactRef | `owner` actor ID、`artifact_id`非空論理ID、`sha256`小文字16進64文字、`bytes`0以上の整数（bool拒否）、`schema`非空version文字列。外部locatorはownerだけが解決 |

`action`は `submit_sealed_job/fetch_permitted_result/cancel_job` のみ。
ownerはactor identityを認証済transportと結合し、短命capabilityをactor/run/action、入力digest、
job、stage、expiryへ限定して発行する。request自己申告のactor/owner/trust rootを採用しない。
nonce/request_idをowner側で記録し、再送は同じbytes/digestのidempotentな既存結果だけを返す。
異なるbody、期限切れ、失効、他run/jobへのcredential流用はworker起動前に拒否する。
fetchは当該actorへ既に許可された返却だけ、cancelは当該jobの停止要求だけを行い、秘密開封権を
新たに与えない。拒否responseのjob_idは予約済opaque IDとし、存在する他jobを列挙しない。

source snapshot/依存/review receiptのownerはreview_signer、fit/visible inputと入力認可は
dataset_owner、metric/環境/output contract/selection seal/返却はevaluation_ownerが承認する。
hypothesis_refはU01共通eventからのAgent提案を参照し、callerのowner申告だけで採択しない。
全ArtifactRefをowner独立保管の期待値と同じcaptured bytesで再hashしてからschema/role/run/
lineage/許可入力/全setting source-bound reviewを検証する。Agent自由pathをmountしない。
`VisibleEpisode` は許可された入力だけを含め、truth、key、private plan/evaluator metadataを
追加しない。metric本文の公開と変更権を分離し、自由なmetric実装・pickle/callable・source更新を
requestへ入れない。実codec/IPC設計と全具体settingの新source reviewはU02-W02以降で行う。

## 鍵の保管・失効・更新

review署名keyはreview_signer、service認証keyとjob credential発行はevaluation_ownerが所有。
秘密keyは独立ownerの非export store/serviceへ置き、Agent/worker環境・repo・例・log・receiptへ
入れない。exampleには実key、token、endpoint、私有pathを含めない。
公開trust rootのfingerprint/key ID/version/発効時刻と承認経路だけを外部recordへ参照する。
trust rootはownerが別経路で採用し、Agent添付公開keyをそのまま信頼しない。
署名対象はrun/source/setting/environment/input権限/metric/version/receipt bytesの対応を含む。
署名は科学的妥当性・忠実性・性能・DP又はOS隔離の代替にはならない。

漏洩・退職・変更時はownerがkey IDとcredentialを失効し、失効理由・発効時刻・影響job・
新dispatch/開封停止をowner署名履歴へ追記する。旧bytesを再署名・削除して成功へ変えない。
更新は新key ID/version/発効時刻、独立承認、必要な再reviewと新job認可で行う。
過去receiptは署名時trustと失効policy（遡及無効の有無・範囲を含む）で検証し、不確定なら
未確認と報告する。同一jobへ新keyを黙って差替えない。暗号方式と安全な保管backendの実選定・
版/hash・transport認証・取消配布の実証はowner deployment recordが必要である。

## 封印・開封と適応

順序はowner reserve → source/setting/全arm selection bind → 全予測seal → 校正閾値seal →
確認truth開封 → 許可返却履歴。同じownerが確認入力を事前reserve・custody監査することは
許すが、全arm封印前にAgentへtruth/scoreを返さない。U05の予約/bind/開封とU10のmetric/
attestation、U01の共通仮説eventを参照し、別の履歴台帳や開封取消機構を作らない。
BO固有candidate/baseline/selectionはD08のhandoff adapterへ写し、V09は本正本を参照する。
prepareがtruthを先に保存する既存trusted runnerは変更しない。新serviceでのみcustody権限を分ける。

| 文書上のcase | 決定 |
|---|---|
| 同じ承認source/metric、全arm予測と校正閾値seal後の固定予測評価 | owner実配置受入が揃った将来serviceでのみ受理。本例は未接続 |
| 封印後source/config又はmetric差替え | 拒否し新run・新reviewへ |
| 他run receipt/署名又はcaller自作trust root | 拒否 |
| 全予測前のlabel/score要求、直接scorer API | 拒否。実経路で取得できれば隔離主張不成立 |
| 確認結果返却後の変更 | 返却情報を開発情報として子孫へ継承し、新確認batchへ結合 |
| 新確認batch不足 | 開発・未確認候補の記録は継続可能。確認支持は未確認と記録 |

method catalogに数値上限を設けず、新mechanismを既存methodの失敗待ちにしない。
新sourceを旧承認へ流用せず、実装失敗と特定設定の性能結果を分ける。
holdout再利用理論・DP保証・独立汎化性能をこのharness仕様から推定しない。

## Exampleの厳密なfield/schema契約

exampleは未配置決定票の完全なcanonical fixtureである。JSON objectのkey順は無関係、array順は
契約順を保持する。全field必須で未知field拒否。現在のexampleは唯一の具体接続設定であり
**接続なし**。次の表のJSON pointerごとに型と許容値を固定する。

| pointer（直下） | 型・許容値 |
|---|---|
| `/schema,/schema_version,/decision_work_id,/harness_contract` | 上記exampleの文字列定数、versionは整数1（bool拒否） |
| `/status,/claim_scope,/secure_ready,/same_uid_demo_scope` | `not_deployed/contract_only/false/trusted_process_only`固定 |
| `/actors` | 上記6actorの重複なしarray、順序固定 |
| `/resource_access` | 上記20resourceだけをkeyとするobject。各値は`owner`（表の定数）と`access`のみ。accessは全6actorのcellを持ち、値は表と完全一致 |
| `/deployment` | `record_id`固定、`record_ref/selection/administration_authority_ref/acl_mount_map_ref/secret_store_ref/dependency_roots_ref/custody_history_ref/public_trust_root_ref/source_metric_review_ref`は全てnull、`allowed_selections`固定2enum array、`principals`は全6actor=null、`backend`は`executable/version/sha256`=null、`ipc`は`endpoint_ref/transport_auth_ref/revocation_ref`=null |
| `/channels` | 六経路のみ。値はexampleの規範文字列定数（実測passではない） |
| `/actor_channels` | 全6actorをkey、各値は`filesystem/environment/network/pid/log/api`の全6cell。各値は本節の主体別規則に対応したexample固定文字列。workerにAgentのendpoint例外を継承しない |
| `/request_contract` | `codec_status/authentication`固定文字列、各`*_body/authenticated_envelope/actions/response_fields`固定field roster array、`caller_path_mounts/caller_trust_roots/caller_metric_code/caller_truth_fields`全てfalse |
| `/key_management` | `private_key_export/repository_secrets/source_author_may_manage_own_trust_root`全てfalse、`custody/revocation/rotation/historical_receipts`固定文字列 |
| `/opening_order,/post_open_adaptation` | 規定の順序arrayと適応規則文字列定数 |
| `/pre_validation` | `status=pending_owner_inputs`、`required_deployment_fields`全12fieldの固定array、`result_receipts_may_be_pending=true` |
| `/post_validation_acceptance` | `status=not_run`、`required_provider_work_ids`固定3array、`required_routes`固定13array、`receipt_refs=[]`、`required_result`固定文字列、`pending_skip_fail_secure_ready=false` |
| `/stop_policy` | 表示された5停止条件の固定文字列と`trusted_fallback=false` |
| `/compatibility` | `existing_runtime_modified=false`、`entry/frozen_artifacts/old_receipts`固定文字列 |

これは将来の実配置recordをnullの置換だけで自動承認するschemaではない。owner実値を記入した
新recordは別artifactとし、source-bound reviewと実経路receiptに結合して改めて受理する。
`status`や`secure_ready`の手編集だけで接続権限は得られない。

## 検証phaseと未決事項

1. 本単位では全120権限cell、20owner、全field、停止条件、現sourceのscopeを静的照合する。
   ownerの実配置承認や独立reviewはそれぞれ別receiptで記録し、著者自己照合から捏造しない。
2. 実配置validationの開始前に、ownerがexampleの不足12項目（実principal/管理権、ACL/store、
   backend/hash、依存、endpoint/認証/取消、custodyと公開trust root等）を外部recordへ供給する。
   結果probe/canary receiptはこの時点でpendingを許す。未供給なら実配置validationを開始しない。
3. 完成serviceのsource review後、U02-W03とT03-W01、T02-W01のscope別動的受入を行う。
   全六経路と追加必須項目についてpass/fail/not_run/skip、未検証範囲を実source/backend/
   deployment digestに結合して保存する。必須pending/skip/failならsecure-ready接続を拒否する。
4. backend unavailable/不一致、権限/認証/入力owner/source/setting/role/metric/stage不一致で停止する。
   別algorithm・trusted fallback・早期scoreで穴を埋めない。失敗時は封印済artifactを保持する。

未決理由は実owner配置recordが未提出であること。次条件はowner入力→service完成bytes review→
対象環境probe/canary→結果receiptの受入。文書・型・stub作成はこの外部待ちにしない。
既存 `run/bayes-search/cross-evaluate/generalize/release-study` とContextual callableの引数・戻り値・
既定動作を維持し、将来入口は明示opt-inの別入口とする。凍結run/source/checkpoint/receiptの
bytesを変更せず、元snapshot/依存環境で再開する。新sourceを旧lockへ適用せず、新protocolは
新run/artifactに保存する。旧結果の再署名・再採点・OS隔離済みへの昇格はしない。
