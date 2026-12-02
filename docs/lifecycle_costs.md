# lifecycleの依頼・実行・再利用と費用

AA09-W01の決定記録。Zoo独自の費用会計仕様であり、event emitter、reducer、
v2 report又はmethod接続を実装したという意味はない。現sourceと原AA09要求、
統合backlogのT08/run_records契約を原典とする。方式の性能やDPを主張しない。
本unitではmodel実行、学習、予測、test suite、buildを行っていない。

## 現sourceの観測範囲

`generalization._task` は検証済みcache receiptならcompute前にreturnする。
miss成功時は科学artifact/receiptをsealし、その後に別 `execution_status` fileへ
wallと `RUSAGE_SELF.ru_maxrss` を保存する。科学receiptはkey/inputs/outputsだけであり、
この既存分離は維持する。compute失敗、cache hit、強制停止、event書込失敗を
完全なattempt表にした実装ではない。`generate` の `fit_count=1` と
`sampling_count=1` は生成物の論理由来を表す既存fieldであり、再開時の実計算数に
読み替えない。`release_study.source_accounting` はmodel SHAの種類数を数える。
同一bytesを再計算した回数や失敗attemptをその値から復元できない。

`worker.main` はresolve/import後からcomputeまでのperf_counter/process_time差を測る。
CPUはそのprocess、RSSはimportsを含むfresh process全体のpeakで、同じ観測窓ではない。
`execution.process_tasks` の外側process wallはstartup/終了待ちを含み、worker内wallと
足し合わせない。serial runnerはcontroller processのCPU差と累積peak RSSを記録し、
現v1 receiptにはそのresourcesが入る。このv1 hash連鎖を本unitで書き換えない。
sample内でfitを呼ぶ方式では、子fitも別に記録する。
外側sample数だけを数えて「新fitなし」と表示しない。

## 共通codecの所有とidentity

予定T08の `run_records` を唯一のoperation/attempt/event codecとし、本書はその
費用semantic profileを定義する。AA09用の競合JSON codecや二つ目の科学sealを作らない。
`lifecycle_events` は同じ型のemit primitive、T08はrunner/process adapter、
generator accountingはpure reducerとしてこのfieldを参照する。
T04 runtime manifest、T06 RNG、T05 receiptとT08 eventの版を共通参照で結ぶ。
未知field/version、重複key、型不正、矛盾するeventや参照は明示的に拒否する予定とし、
未実装readerへこの文書の表をそのまま投入しない。

| identity / 参照 | 定義と不変条件 |
|---|---|
| `operation_id` | plan参照、workflow/stage、identity、順序付き入力refs、config/setting、source/runtime/RNG/数値thread/batchの科学契約をcanonical化した論理依頼ID。時計・host・RSS・attempt番号を含めない |
| `invocation_id` | runner起動又は明示再試行の一意ID。cache lookupもどの呼出に属したかを示す。再開で新しくなっても同一operationへの再利用は可能 |
| `attempt_id` | computeを実際に開始する一回ごとの一意ID。開始前に発行し、再試行/同一bytes再計算では必ず別ID。model SHA又はoperation IDを代用しない |
| `parent_attempt_id` | 実行を直接内包した親attempt。rootはnull。循環/不存在/別runへの無許可参照を拒否。論理入力依存と実行包含は別であり、sampleが読む過去fitは親とは限らない |
| `cache_key` | 保存済みscience receiptを検索・検証するkey。operation/input/source等の必要科学契約へ束縛する。単なる同じpayload SHAだけで再利用を許可しない |
| `model_ref`, `output_refs` | 正確なartifact実bytesの参照。fit結果modelとsample/predict出力を区別する。同一model refは複数attemptで得られ得る |
| `origin_attempt_ref` | cacheが再利用する成果を実際に生成したattempt/event記録への参照。未取得ならunknownであり、新fitを捏造しない |
| `event_id` | append-only recordの一意ID。同じeventの再送は同一ID/hashで冪等化し、別bytesで同じIDを使えば拒否。新attemptを同一model hashで除去しない |

operationのlogical input/configが変われば別依頼になる。別source/lockで旧cacheを
使えるという決定ではなく、実source-bound契約と保存anchorの一致が必要である。
時刻だけの違いを新しい科学結果にせず、事前登録replicateの実行は別の科学依頼として
T08側の契約へ結ぶ。資源eventだけから独立population数を増やさない。

## eventと状態のfield

以下は共通codecへ渡すsemantic field rosterであり、requiredかnullかを区別する。
入力/labelの私有値はeventへ複製せずartifact digestとfield名で診断する。

| field | 型・必須性・意味 |
|---|---|
| `record_version`, `cost_profile` | 必須の登録済みT08 event版とこのsemantic profile版。未登録版を自動変換しない |
| `event_id`, `invocation_id`, `operation_id`, `stage`, `operation_kind` | 必須の非空ID。kindはfit/sample/predictと、必要なfeature/calibrate/score/lookup等の登録区分 |
| `attempt_id`, `parent_attempt_id` | started/terminalはattempt必須、parentはrootのみnull。cache_hitはcompute attemptを作らずattempt_id=null、parentはlookupを行った既存親がある場合の参照だけ |
| `status`, `sequence` | started/succeeded/failed/interrupted/cache_hit。attempt内でstarted後terminalは一つ。観測eventの追記順を保持し、異なるprocessの壁時計順から因果を推測しない |
| `science_refs`, `cache_key`, `model_ref`, `output_refs`, `origin_attempt_ref` | 必須欄。まだ出力のないstarted/failed等は該当refをnull又は空listとし、存在する出力を隠さない。cache_hitは検証済みscienceと元出力を必須とし、元attempt未取得は明示unknown tag |
| `measurement_scope` | 必須。process identity/clock origin、self/thread/process-tree、観測開始終了、同process再入の子区間又は別process子CPU、imports/startup/serialize/waitの包含、CPU/RSS collectorと単位を明記 |
| `wall_ns`, `inclusive_cpu_ns`, `exclusive_cpu_ns`, `child_cpu_ns` | 必須欄、非負整数又はnullとreason。boolを整数として受理しない。startedは未完了値null。clock差分だけを記録し、未観測を0で埋めない。後述の関係はscope適合時だけ要求 |
| `peak_rss_bytes`, `rss_scope` | 必須欄。実観測値又はnullとreason。process生涯peak/fresh-process peak/同期treeサンプル等を区別し、過去peakとの差を今回allocationと表示しない |
| `error`, `observation_completeness` | errorはfailed/interrupted時の秘密を含まない型/理由、他はnull。completenessはcomplete/partial/unknownと未取得項目。eventが存在しない状態を成功扱いしない |

`started` はcompute直前に追記する。`succeeded` は計算とscience artifact/receiptの
検証・公開が成功した終端、`failed` は捕捉した失敗終端、`interrupted` は監督側が
停止を確認した終端とする。killによりfinallyが走らず終端がない場合、reducerは
`unknown/incomplete` と表示する。これは観測上の集約状態であり、元startedを改変して
架空のterminalを追加しない。外側collectorが一部CPUを取得しても、未取得部分を0にしない。
science publish後event保存が失敗した場合はscienceを再実行せず、観測の不足を別に残す。

`cache_hit` は検証済み成果の再利用eventであり、started→succeededという新computeの
成功列を作らない。新fit/sample/predict実行数は0である。lookup/参照検証/読み出しに
実CPUがあれば別のoverhead scopeへ計上し、その費用まで「全実行費用0」とは呼ばない。
元fitの論理由来数と、参照している過去CPUは説明用に示せるが、新実費へ再加算しない。

## count、CPU、wall、RSSの集約

`logical_count` は当該成果の由来となる依頼数、`new_attempt_count` は対象期間に
startedを持つ一意attempt数、`succeeded/failed/interrupted_count` はその終端別数、
`incomplete_count` はstartedがあり終端未取得の数、`cache_hit_count` は一意reuse event数。
成功artifact数、modelの異なるSHA数、sampling出力数はそれぞれ別fieldにする。
failedやinterruptedも実費を消さず、完了した成功のCPUと分けて表示する。
cache由来のlogical countは元receiptに依存し、元記録不明ならunknownである。
startedは実行span開始の観測であり、その直後のkillでsolver/headまで到達したかは別の問題である。
実body呼出数が必要ならentry観測を別に保持し、started数だけで呼出完了を証明しない。

CPUの `inclusive` は指定scope内の親自身と、含まれている子実行のCPUであり、
`exclusive` はそこから重複なく帰属できる直接の子包含分を除いた親自身のCPUである。
同processの入れ子計測は親process_time差に子が含まれる。同processで
別threadが並行実行する等、区間差だけでは帰属できない場合はexclusiveをunknownにする。
別processの子はparentのprocess_timeに含まれないため、parent-self CPUに
観測済み非重複子process CPUを足してtree-inclusiveを作る場合も、scopeを明記する。
子孫が未取得ならtree totalはunknownであり、self-onlyの既知値とは別表示にする。

scopeが整合し、直接子の包含範囲が重複せず全て観測されているtreeについてだけ、
`parent.inclusive_cpu = parent.exclusive_cpu + Σ direct_child.inclusive_cpu` とする。
grandchildをchild inclusiveと重ねて引かない。
総CPUは「計測coverageが互いに重複しないrootのinclusive合計」又は
「tree内のexclusive合計」のいずれか一方で出す。root IDが親子でないだけでは
coverageの排他性を保証しない。CPUの単位・scope/clock契約を照合し、同processの
並行rootが同じprocess_time区間を覆う場合はscope対応の外部計測で重複を除くか
総計をunknownにする。別processなら物理CPU帰属が別である根拠も保持する。
親inclusiveと子inclusiveを両方加える集約は禁止する。
成功/失敗別内訳もexclusive又は非重複帰属で作り、子の成功CPUを含む失敗親inclusiveを
さらに成功内訳へ足すような二重分類をしない。scope不整合、計時負値、矛盾した終端は
diagnosticにし、差を0へ丸めて整合したふりをしない。

wallは同じclock originの区間のunion又はroot makespanであり、並列workerのwall合計を
elapsed timeと呼ばない。逐次で非重複の固定表では足し算できる。
RSSはprocessごとのpeakであり累積peakの合計は同時使用量でも追加allocationでもない。
同じprocess生涯の複数peakならmaxのみをそのprocessの観測peakとして示し、
process全期間を観測できたとは別に扱う。別processのpeakを足した値が必要なら
非同時のcapacity推定であることを表示し、実同時メモリには同期tree観測が必要とする。
worker許可数と実観測並列度、数値thread、CPU/RSSの単位と期間も別に記録する。
観測費用はbatch/concurrency検討に使い、未評価方法のcatalogを閉じる根拠にしない。

## 四つの静的event表

以下は手で置いた正確な整数秒/MiBの文書fixtureで、実機測定値ではない。
実eventのns/bytesへは正確な単位変換をする。空欄を0と解釈しない。
scope Pは単一process内、逐次、重複なし、子なし、CPUはself差分、RSSはそのprocessの
累積peakとする。attemptのstartedとterminalは別event IDである。
M/S/Yはmodel/sample/predictionの完全SHA参照の表示名で、私有 `static-events.json` に固定する。
4表を一つの実runとして加算せず、それぞれの分母を明示して比較する。

### A: cold fit → sample → predict

| event | operation / attempt | status | CPU inclusive / exclusive s | wall区間 s | RSS MiB | 出力 |
|---|---|---|---|---|---|---|
| A1 | fit / a-fit | started | null / null | start=0 | null | null |
| A2 | fit / a-fit | succeeded | 6 / 6 | [0,8] | 120 | M |
| A3 | sample / a-sample | started | null / null | start=8 | null | null |
| A4 | sample / a-sample | succeeded | 2 / 2 | [8,11] | 160 | S |
| A5 | predict / a-predict | started | null / null | start=11 | null | null |
| A6 | predict / a-predict | succeeded | 1 / 1 | [11,13] | 160 | Y |

分母は三つの実attempt。fit/sample/predictの新attemptは各1、各成功1、cache_hit0。
logical由来も各1。CPU総計9秒、逐次wall13秒、process観測peak160MiB。
120+160+160=440MiBを同時メモリとは表示しない。

### B: 検証済みcacheからの再開

| event | operation / attempt | status | 元attempt / 出力 | 新compute CPU |
|---|---|---|---|---|
| B1 | fit / null | cache_hit | a-fit / M | 0 |
| B2 | sample / null | cache_hit | a-sample / S | 0 |
| B3 | predict / null | cache_hit | a-predict / Y | 0 |

分母は再開invocationの三つのreuse eventで、compute attemptは0。
新fit/sample/predict実行0、各logical由来1、各cache_hit1。
再利用先が参照する元CPU9秒は新実費へ加えない。lookup overheadはこの表では未測定なので
null/unknownであり、新compute CPU0と区別する。再開の総CPU/wall/RSSもunknownである。

### C: failed fit → retry

| event | operation / attempt | status | CPU inclusive / exclusive s | wall区間 s | RSS MiB | 出力 |
|---|---|---|---|---|---|---|
| C1 | fit-c / c-fail | started | null / null | start=0 | null | null |
| C2 | fit-c / c-fail | failed | 3 / 3 | [0,4] | 100 | null |
| C3 | fit-c / c-retry | started | null / null | start=4 | null | null |
| C4 | fit-c / c-retry | succeeded | 5 / 5 | [4,10] | 130 | M |

同じoperation_id、異なるattempt_id。fit attempts2、成功1/失敗1、logical fit1、
cache_hit0。成功CPU5秒、失敗CPU3秒、総CPU8秒、wall10秒、process peak130MiB。
成功したMのbytesはAのMと同じだが、Cの成功attempt費用5秒は消えない。
別々の観測で実施したA-fitとC-retryを比較/合算するなら成功fitは2実行でCPU11秒、
distinct model SHAは1であり、distinct SHAを実行数や実費の分母にしない。

欠落terminalの静的射影としてC4だけ未取得なら、Cのfit attemptsは2、失敗1、
incomplete1、成功数は未確認である。取得済み失敗CPU3秒は示せるが、retryと総CPUは
unknownであり3秒を完全な総費用とはしない。succeeded0という観測数も失敗の証明にせず、
Mを再利用できるかは独立にscience receiptを検証する。

### D: sampleがchild fitを含む

| event | operation / attempt / parent | status | CPU inclusive / exclusive / child s | wall区間 s | 出力 |
|---|---|---|---|---|---|
| D1 | sample-d / d-sample / null | started | null / null / null | start=0 | null |
| D2 | fit-d / d-fit / d-sample | started | null / null / null | start=1 | null |
| D3 | fit-d / d-fit / d-sample | succeeded | 4 / 4 / 0 | [1,5] | private child state |
| D4 | sample-d / d-sample / null | succeeded | 10 / 6 / 4 | [0,12] | S-d |

scopeは同じprocessの逐次入れ子で子は一つ。sample実attempt1、child fit実attempt1、
各成功1。sample inclusive10 = sample exclusive6 + child inclusive4。
総CPUはroot sample inclusive10秒、又はexclusive6+4=10秒であり14秒ではない。
wall makespan12秒であり親12+子4=16秒ではない。RSSは未測定なのでunknown。
このchild fitはscientific input依存を辿って得た過去fitとは別の実呼出である。
別process子が未取得の場合というscope変更ではtree-inclusiveとexclusiveをunknownにし、
親self-only10秒を完全tree CPUとして流用しない。

非親子rootの重複という別の静的scope射影では、同じprocess/clockの同じ区間を
二つのrootがそれぞれCPU5秒と測っても、総計10秒とは推定できない。独立した
process区間計測がその共通区間のCPU5秒を確認した場合だけ総計5秒を使える。
その外部観測がなければ総計はunknownであり、架空のexclusive2.5秒ずつ等を作らない。

## 保存・移行と後続受入

eventは既存 `artifacts.publish_json` を使い、予定
`execution_status/lifecycle_events/<attempt_id>/<event_id>.json` へ追記する。
computeを作らないcache_hitは同じexecution_status配下の別reuse directoryで
invocation/event IDへ保存する設計とし、架空attempt IDを発行しない。
science artifact/receiptからeventへ逆参照を加えず、eventからscience refsへ参照する。
これはAA09-W02手順1のcompute用pathを維持し、同手順2のreuseには
null attemptをdirectory名にせずinvocation/event namespaceを使う、AA09-W01の明示的な
path精密化である。後続AA09-W02/T08はこの選択を共通codecのdispatchへ結ぶ。
cache hitを新fit attemptとして数えないという元受入は保持する。
時刻/host/RSSを科学identityに混ぜず、数値に影響するthread/batch/source/RNGは科学側に残す。
event再送や観測不足の修復で科学計算を自動再実行しない。

既存v1 signature/settings/reportの値と解釈を保持する。v2 opt-in/new exportだけに
追加fieldを置き、旧checkpoint/receipt/run root/source/lock/anchorを書き換えない。
legacyの実費/子CPU/失敗歴が無ければunknownのまま表示し、旧時刻から架空attemptを作らない。
新sourceでの実行は新run root、旧run再開は凍結source/lockを使う。

本unitは4文書fixtureの静的count/算式/field照合だけを完了する。
AA09-W02はcompute spy、fakeclock、cache/failed/retry/nested、event欠落、science hash保持を
実装・監査し、T08のcodec/runner adapter、schedulerの外側停止/子CPUscopeと結ぶ。
強制停止時の完全な消費回収ができるとは仮定せず、欠測の実際の理由と次の観測条件を残す。
変更sourceを接続する全settingについて独自spec/原典、parameters、依存closureと必要dynamicを
新reviewへ束縛する。この文書は計算又は接続の承認を発行しない。
