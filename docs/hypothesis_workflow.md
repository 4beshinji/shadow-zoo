# 仮説・実装改訂の状態契約（U01-W01）

`shadow-zoo-hypothesis-workflow-v1` はZoo独自のmetadata契約です。既存run、BO、cross-evaluate、generalize、release-study又はContextualの引数・戻り値を変更せず、明示的に選んだ新しい私有ledgerで使います。生成器・攻撃器・採点器を呼ぶcontrollerではありません。実行済み・確認支持・独立人口への一般化・形式保証を別の証拠で扱います。

正本は `src/shadow_zoo/hypothesis_workflow.py` です。保存は共通 `exposure_ledger.EventLedger` だけが所有し、U01は別のevent chainやheadファイルを作りません。原workの保存要件は、同じ共通writerの実装bytesを用いたCAS・再送・中断・復旧の検証まで含みます。型又はstubの完成だけでは完了しません。

## 科学的仮説と登録

`HypothesisSpec(value)` は下記の厳格fieldを要求します。有限native JSONの一つのsnapshotを先に固定し、その同じsnapshotを意味検査・保存します。`as_dict()` は新しいcopyを返します。schema版は全行で上記v1です。

| field | 内容 |
|---|---|
| hypothesis_id | 新しい仮説ID。既存IDのspecを書き換えない |
| parent_hypothesis_ids | 既存parent IDの配列。root仮説も空配列を明記し、self/重複/未登録parentを拒否 |
| game | idとdefinition。row MIA、AIA、人物包含などを同じ結果にしない |
| estimand | idとdefinition。対象と比較、集団・条件、metricの意味を宣言 |
| baseline | idとreference_sha256。比較相手の来歴を参照 |
| visible_inputs | roleとcontract_sha256の配列。重複roleを拒否し、実入力・権限の正当性はownerの別証拠 |
| roles | fit/selection/calibration/confirmation全四role。各definition/contract_sha256を分離 |
| falsifier | 反証条件。観測されていない結果を埋めない |

SpecのSHA-256は、意味検査する同snapshotのsorted key・UTF8・compact JSON（区切り`,`と`:`、改行なし）のdigestです。これは外側ledgerのcanonical bytesとは別の型の指紋であり、二つの保存chainを意味しません。IDやactorの文字列は人物真正性の認証ではありません。

方式catalogの件数に数値的な保持制限はなく、新仮説の登録は既存方式の失敗や成績を待ちません。未評価・実装失敗・資源待ちを実際の理由と次条件とともに保持します。開いた評価batchの入力と仮説を固定することと、将来のcatalog追加を別にします。2026-08-18のbank復帰、PV14、2026-09-14の語彙gateの訂正履歴を読み、古いagent計画をユーザー要求として再導入しません。

## 一つのGLOBAL chainとTransitionEvent

共通writerのenvelopeは `shadow-zoo-ledger-event-v1` で、厳格fieldはschema_version/event_id/event_type/actor/origin/previous_hash/recorded_at_utc/payloadです。U01のevent_typeは `hypothesis_transition`。他のA05 eventへ仮装しません。

`previous_hash` は直前のGLOBAL envelopeのdigest又はgenesisのnullです。他kind・他仮説も含みます。`recorded_at_utc` は明示UTCで、時刻の自動補完や人間の初回閲覧時刻の推定をしません。originはmachine/self_report/unknown、U01のactorは空でない宣言名を要求します。署名、認証又はOS identityはこのfieldから成立しません。

`canonical_event_bytes` と `event_digest` は共通writerの正本を用います。plain JSON、安全整数、有限float、負のzeroの正規化を検査し、既存 `artifacts.json_bytes` のsorted key・UTF8・改行付き表現でhashします。sequenceはこのdigestに含めません。U01 projectionのheadは、この同じGLOBAL保存envelopeのdigestです。

payloadの厳格fieldは以下です。

| field | 内容 |
|---|---|
| schema_version | shadow-zoo-hypothesis-workflow-v1 |
| hypothesis_id | 当該仮説ID |
| transition | 下記のphase又は運用event |
| bindings | input_sha256/source_sha256/config_sha256/dependency_sha256の全四digest |
| spec | 登録時のみ完全Spec、他のeventはnull |
| receipt_refs | 相対path/sha256/bytesの配列。不要な遷移では空配列 |
| reason | 失敗・延期・撤回の具体理由。正常eventではnullを使える |
| next_condition | resource_deferredとimplementation_failureでは次条件を必須とし、他はnull |

truthのtable、label配列、scoreを渡すfieldはありません。ただし自由記述や参照先内容が秘密を含まないことをこの型が証明するわけではなく、ownerの入力権限・公開投影・保存場所の管理が別に必要です。

## 正常遷移とreceipt

ideaは未登録という初期状態です。`WorkflowState()` と `reduce_event(state, TransitionEvent(...))` は時計・filesystem・method・process I/Oのない純projectionです。意味検査に失敗した場合、元state/eventのbytesとhead/countは変更されません。

| 元phase | transition / 次phase | 必要なreceipt kind |
|---|---|---|
| idea（IDなし） | hypothesis_registered | なし。全Specとparentを検査 |
| hypothesis_registered | patch_proposed | なし。source/context revisionを開始 |
| patch_proposed | source_review_pending | なし |
| source_review_pending | reviewed | source_review |
| reviewed | development_ready | なし。現在revisionのreviewを前提 |
| development_ready | development_run | development_execution |
| development_run | analysis_recorded | development_analysis |
| analysis_recorded | selection_sealed | selection |
| selection_sealed | confirmation_predicted | confirmation_prediction |
| confirmation_predicted | confirmation_opened | disclosure |
| confirmation_opened | claim_recorded | claim |

reviewを飛ばす実行、selection前の確認、prediction前の開封、開封前のclaimを拒否します。development_run等は、そのroleの実行receiptを記録する状態名であり、このreducerが実methodを起動・再実行するという意味ではありません。確認の真値管理、全arm予測の実内容・独立性、開示認可はowner/将来のreceipt importer・confirmation registryの別責務です。

各receipt本体は `shadow-zoo-hypothesis-receipt-v1` の厳格metadataです。kind/hypothesis_id/spec_sha256/bindings/revision_sha256/parents/evidence_ref/scope/outcomeを持ちます。evidence_refは空でない実証拠bytesの相対参照です。claimのみoutcomeにsupported_within_scope/not_supported_within_scope/inconclusiveを記し、他kindではnullにします。これは人が記録した範囲付き主張であり、数値又はscientific truthの自動認定ではありません。

全receiptは当該Spec、全四digest、patch envelopeのrevision digestに一致する必要があります。parentsは直前の当該仮説eventと、reviewならpatch/review request、実行ならreview/ready、analysisならdevelopment、selectionならanalysis、predictionならselection、開封ならselection/prediction、claimならselection/prediction/disclosureの正確なhashを要求します。役割違い・別仮説・別revision・別source/contextのreceiptを流用しません。

`TransitionEvent(value, receipt_contents=...)` は明示したreceiptとevidenceの実bytesを先にhash/size検査し、metadataを閉じたschemaで検査してcaptureします。余分なbytesを拒否します。`load_transition(value, receipt_root=...)` はownerが別引数で与えたrootから明示参照だけを読み、root外参照、NUL、絶対path、親移動、symlink、欠落・改変bytesを拒否します。event自身からrootを選ばせず、truth領域の探索も行いません。

純reducerはcapture済みbytesだけを使い、後からreceiptファイルを再読しません。保存時のdomain callbackと再読時のreaderは、その時点の実bytesを改めて検査します。型別scopeとhash一致は内容整合であり、外部reviewerの権限、紙上の機構証明、method fidelity、人物真正性又は署名認証を代替しません。

## source改訂・失敗・資源待ち・次仮説

開封前のphaseではpatch_proposedへ戻れます。sourceだけでなくinput/config/dependencyのどれかを変える場合もpatch→source_review_pending→新reviewが必要です。patchは新しいrevision digestを作り、現在適用できるreview/selection/predictionの権限を失効させます。同じsourceへ戻す場合でも旧revision receiptからreviewedへ直接戻りません。以前のevent・証拠hashはGLOBAL chainとhistory参照に保持し、旧観測を削除・再署名しません。

confirmation_opened又はclaim_recorded後の改訂、撤回後の改訂は、新IDとparent仮説を登録します。新IDが既存開示を未開封に変えるとは扱いません。U01はparentとGLOBAL履歴を残しますが、子孫への開示outbox、未開封episode予約、実人物重複と独立性の確認を実装・認証しません。

implementation_status、evidence_status、scientific_judgment、operational_statusを分けます。phase由来のunmeasured_reason/next_conditionと、資源待ちのresource_waitを別に持ち、defer/resumeが未完了review・修理の理由を消さないようにします。source_review_pending、implementation_failure又はresource_deferredから科学的不支持を作りません。reviewedでは完了したreview待ち理由を消し、development_readiness_pendingと当該review済みcontextのready記録条件を表示します。development_readyでその未評価理由を解消し、defer/resumeはこのphase由来の表示を変更しません。

| 運用event | 条件と効果 |
|---|---|
| implementation_failure | ready又はdevelopment_runからのみ。failure receipt、実trace evidence、理由、次条件が必要。仮説判断を変更せず、修理patchと新reviewを経てから再実行可能 |
| resource_deferred | 開封前にresource_waitへ理由/次条件/延期event hash/当時phase・revision・四contextを保存。phaseの理由は保持し、development_run/confirmation_predictedだけを復帰待ちにする。他仮説の登録と合法なmetadata遷移は継続可 |
| resource_resumed | 現在のphase/context/revisionと延期eventを親に持つ実resource_ready receiptを検査。resource_waitを解消し、現在phase由来の未評価理由・次条件を保持。成功を推定しない |
| withdrawn | 既存仮説を理由/decision receipt付きで撤回。旧claimや証拠を消さない。次仮説は新ID |

資源待ち中も、既存の遷移規則に従うpatch_proposed/source_review_pending/reviewed/development_ready/analysis_recorded/selection_sealed/confirmation_opened/claim_recordedとwithdrawnを記録できます。実行に対応するdevelopment_run/confirmation_predictedはresource_readyまで拒否します。patchを記録してもresource_waitにある延期時の理由/event/旧contextを上書きせず、phase側のreview理由を新revisionへ更新します。復帰には現在contextに対する新receiptが必要です。重ねてresource_deferredを発行する操作は拒否します。

analysis後の低い観測をimplementation_failureへ付け替える遷移を拒否します。より広い研究memoryの解釈・失効の審査はU04の別projectionです。未評価理由・次条件は表示し、性能、費用又は未確認の独立性から方式の研究価値を自動判断しません。

## 共通writerへの明示接続と再開

`workflow_ledger(root, receipt_root=..., validators=..., profile='cas', writer_id=None)` は共通 `EventLedger` にU01のdomain callbackを登録する薄いadapterです。他kindはownerが明示したsource-reviewed callbackで追加します。U01 callbackの差替えは拒否します。別ownerが作ったledgerのprofileを勝手に変更しません。`hypothesis_validator` 自体は永続化せず、committed履歴をreplayして新eventを検査します。

`append_transition(ledger,value,expected_head=...,recover_uncommitted=False)` は共通writerへ渡します。ここでreceiptの再読やread_committedを先行しません。既にcommitした同ID/同canonical bytesの再送は、古いphase、古いcaller expected_head、別eventのpending tailがあっても先に元receiptを返す必要があります。現在GLOBAL head/count/tailは進めません。同ID異bytesは拒否します。新eventはGLOBAL expected_headとprevious_hashの両方を検査し、pending tailがあれば通常停止します。

共通writerはevents/<event_id>.jsonの不変leaf、同じeventへの連番index、head CASを持ちます。leafだけが先行する途中停止は未commitです。readerは黙って昇格せず、明示した同bytes recoveryでのみ必要条件を再確認します。壊れたparent、競合leaf、欠落・改変履歴は上書きせず停止します。過去headを自動で巻き戻しません。実filesystemのdurability/CASとcooperating writerの運用範囲は共通writerのsource-bound reviewが正本で、単なる既存publish関数の利用から複数writer原子性を主張しません。

`read_committed()` の全GLOBAL eventを `replay_events(...,receipt_root=...)` へ渡します。他kind・他仮説eventは無関係な科学stateを保持してGLOBAL head/countだけ進めます。登録された他kindの意味検査はそのdomain callbackの責務です。正確な重複eventはpure reducerでも同じprojectionを返します。projectionはcache/derived viewであり、認証済みcheckpointではありません。独立に保持したhead等の信頼rootがなければ、悪意あるstore ownerによる全履歴の差替えをhashだけで否定できません。

## 互換・監査・検証の範囲

新module追加もpackage全source hashを変えます。旧runの再開は元source snapshot/環境を使い、新sourceを旧lockへ当てはめません。旧report/lock/checkpointを変換・再署名・再採点しません。既存MethodAuditsの承認をU01へ転用せず、U01の型/状態監査を新method接続の科学的承認へ換算しません。

本実装は原workの四作業、三受入、一検証を、独自spec→実装symbol→全具体setting→実source hashへ結びます。正常列、全正常phase組、四context改訂、再送・parent破損、失敗・待機・新ID、actual receipt bytes、commonwriterの実CAS/中断/復旧とinterleaveを決定的fixtureで確認します。source/settingsの静的reviewが完了する前に候補をimport・実行しません。本文で検証対象として挙げたものの実行状態は最終source-bound receiptに記録し、未完のprovider接続を完成と表示しません。

OS隔離・actor認証・実研究・性能改善・独立人口・DP保証の検証は本作業に含めません。実methodを追加する時は原著・原実装又は独自specの比較と全settingの静的監査、未確定の数値/backend/lifecycle/interfaceの必要dynamicを別に行います。
