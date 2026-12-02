# データセットと手法を横断する自動評価

主張を登録する場合は[study-contract-v1](study_contracts.md)のregistered_conditionを
使い、dataset内調整と未知corpusへの無調整transferを別claimとして記録します。

`cross-evaluate`は、外部から宣言したデータセット・公開処理・攻撃の各条件で、
固定設定の評価またはベイズ探索を行い、選択後の確認結果を横断集計する。
現在の接続は監査付きのrow MIA、数値攻撃パラメータ、AUROC最大化である。
各データセット内での調整を扱い、未知コーパスへの転移評価は別の実験契約とする。

## 実行と再開

```sh
uv run shadow-zoo cross-evaluate --config /path/to/campaign.json --output /path/to/run
```

段階は`prepare → search → predict → score`。`--until search`で全条件の選択まで進め、
同じconfigとoutputで再開できる。`--anchor`には別途保持した`campaign_sha256`を指定する。
設定・入力CSV・source・依存版を変える場合は新しいrunを作る。
再開時も入力と既存成果物を検証し、生成・予測・採点のreceiptを再利用する。

## 外部タスクの契約

`schema_version`は`shadow-zoo-cross-evaluation-v1`。
`tasks`、`deferred`、`execution`を明示する。
taskは安全な固有`id`、`dataset`、`release`と`method`の方式ID、`mode`、`config`を持つ。
同じデータセット・公開処理・攻撃の条件を重複登録しない。

`mode=bayesian`のconfigは[既存のベイズ探索設定](bayesian_search.md)である。
攻撃の数値パラメータを、具体的に監査した候補から逐次選ぶ。
`mode=fixed`のconfigは`shadow-zoo-fixed-evaluation-v1`で、development・confirmationの
外部matrixとobjectiveを持つ。パラメータ軸は空にし、同じ固定設定を評価する。
固定方式に探索用の架空パラメータを付けない。

各taskは一つの公開処理と攻撃を`configured_processing`、`configured_mia`で接続する。
dataset adapterは明示CSVまたはsynthetic、内側の実験実行はserialとする。
CSVの列型やNA解釈を含むschema契約を指定し、必要な静的比較・動的監査を各具体的設定へ
結び付ける。監査を自動承認する処理は含まない。

`deferred`には未接続の課題の固有ID、実際のreason、next_execution_conditionを残せる。
このrunのtask集合や試行予算は、研究catalogの範囲や将来の方式追加を制限しない。

## 対応比較と確認の境界

同じデータセットでは、開発・確認それぞれの入力、member/background件数、fold、
partition seed、processing seed、目標FPRを方式間で揃える。
prepare後に各episodeのsource IDと順序付きquery IDのhashを照合する。
開発と確認でmember・control・backgroundのsource recordが重なる設定を拒否する。

全taskの具体的設定のprepareと監査検証後に探索へ進む。
すべてのBO設定選択と固定設定の宣言を`selections.json`へ封印するまでは、
確認側の生成と予測を実行しない。BOの選択は既存runnerの`selection`段階を利用する。

確認側では、同じデータセットと公開処理に対して全攻撃が同一の公開物hashを受け取ったか
照合する。全条件の予測を`confirmation-predictions.json`へ封印してから確認採点に進む。
選択後の確認結果による設定や手法の選び直しはしない。
通常の信頼するprocess内での評価であり、任意コードを書くAgentから評価者を隔離するharnessではない。

## 集計と資源

各条件の初期設定と選択設定について、確認AUROC、校正後の実測TPR/FPR、AUROC差を残す。
目標FPRと実測FPRは別の値である。seed反復と同じqueryを独立人口の標本数へ換算しない。
データセット間のmacro平均にはコーパスごとに同じ重みを使い、条件別結果と対象データ数を併記する。
異なるデータのレコード分母をpoolした推定値として扱わない。
数値距離、密度比、局所影響などのnativeなscore scaleも混合しない。

外側は既存の実測RSS schedulerを利用し、大きい入力の一つをfresh processで実行した後に
後続taskの並列数を決める。CPU worker上限30、数値thread各1、メモリ留保8 GiB以上を要求し、
独立task数、実測RSSとsafety factor、可用メモリで実効数を減らす。実行中もメモリを監視する。
内側のprocess並列とOS隔離はこの接続では受け付けない。
実際のworker数、RSS、wall/CPU timeは`execution_status/`に保存し、科学的な固定成果物と分ける。

`report.json`は全条件の結果とmacro平均を持つ。task内のartifact参照は
`tasks/<id>/`を基準とする。taskを追加する場合は新しいcampaignとして記録し、過去runを保持する。

## 探索方式間の情報予算（E01-W01）

[比較 protocol](search_comparison.md#visibility-and-barriers) は、同 role の source/query/seed を
対応させ、全 policy の各 q 推薦封印→全確認予測封印→採点の順を新比較入口で引き継ぐ決定票。
同じ role の共有は許し、開発と確認の source 交差を拒否する。ID 非重複だけで人物・corpus の
独立性を認定しない。主推定対象は固定 corpus 内の確認差であり、独立収集の根拠がある場合に
corpus 等重み macro を加える。既存 cross-evaluation-v1 API・順序・guard・receipt はそのまま。
確認後の選び直しをせず、新方式は別 batch と review binding で追加できる。

## 外部anchorからの読取view（F06-W01）

`cross_report.load_campaign_report(root, campaign_anchor=..., expected_seals=None,
purpose="campaign_full")` は既存runを再開せず、native v1のfixed/BO成果物を読む。
`campaign_anchor` は別途保持した `campaign.lock.json` の64桁SHA256、又は
`{path: "campaign.lock.json", sha256, bytes}` の完全refを必須とする。
local anchorを外部期待値へ自動昇格させない。

campaign lockのtask順・id/dataset/release/method/modeと、prepared/selections/reportの
campaign SHA、confirmation-predictionsのselection ref、全4stageのtask結果を照合する。
fixedのcellは `tasks/<id>/confirmation/cells/<cell>/`、BOは
`tasks/<id>/confirmation/<cell>/` であり、report参照の検証済みparentからcell scopeを定める。
task相対refとcell相対refを混ぜず、異なるtaskに同じ相対pathがあっても独立に照合する。
不明task・別task・未知version・絶対/..・symlink・dangling ref・hash/size不一致はview完成前に拒否する。

必要なrunner report→plan/prediction/calibration/metrics、generate/predict sealとreceiptの
入力/出力/records、planのrun内snapshot/episode/input-preparationを辿る。
campaignに宣言されたmatrixのbase・明示parameter軸・外部seed軸から各planの設定を
逆照合し、native JSON fingerprintとcell directoryの同一性を照合する。BOの全prepared plan、
各trialと確認armのcandidate番号・parameter値・seed反復のcoverageと順序を照合する。
この照合はmetadataの宣言関係であり、registryやmethodの入力妥当性検査・optimizerの
再実行を代行しない。generateとpredictのepisode/family別release参照をjoinし、各receiptの
入力と対応recordのrelease、出力とrecordのrelease又はpredictionをnative契約へ照合する。
BOではsearch lock、prepared全plan、proposal/observationのprevious連鎖、searchとselection、
task reportの確認armへの結び付けも照合する。既存matrix/runner/optimizerを呼び出して
再生成・再採点せず、記載された平均値の算術やmethodの原式を再計算するreaderではない。
参照されない任意のrun fileまで検証したという保証は付けない。

戻り値の `CampaignReport.as_dict()` はdetachedな私有viewであり、元runを再読込しない。
`export_view(view, output=...)` は新しい別directoryの `view.json` に
`shadow-zoo-cross-report-view-v1` を保存する。既存directory、input runの内部・祖先、
symlinkを通る出力は書込み前に拒否する。既存report/receipt/anchorへ追記・上書きしない。
共通export helperへ直接渡すsource rootも全ancestorをnofollowで検査し、symlink aliasを
使って入力run内を別出力に見せる操作を、出力directoryの作成前に拒否する。
viewのrefは `scope / scope_root / task_id / cell_id / ref` とglobal-relative ref、role、
検証status、外部期待値の有無を持つ。外部dataset絶対pathやsource契約はprovenanceとして残すが、
任意の元datasetを自動読込しない。未保有・未再確認を成功又は性能0に置換しない。

### 共通readerとtruthの範囲

`report_readers.ReportReader(root, purpose=...)` がscope付きcacheと検証primitiveの共有正本である。
path/refは `artifacts.checked_reference`、payloadは `verified_bytes_once` で一度captureし、
その同じbytesを `parse_checked_json` でparseする。既存 `verified_json` の再open動作へ戻さない。
同じglobal pathへ矛盾したrefが来れば拒否し、同じrefへの再要求はcaptured cacheを使う。
終了後のroot全体が変化していないことや、同時writerに対するatomic snapshotは認証しない。

local anchorのJSONはnofollow/NONBLOCKで一度読み取る未信頼pointerである。
そのpayload refをcanonical primitiveで照合する。local pointerのhashを観測したことと、
外部holderが独立に保持した期待値は別である。`expected_seals` に別途保持したglobal
`prepared / selections / prediction / report`（又は対応filename）の完全refを渡せば追加照合する。
campaign anchorだけが固定するのは入力契約bytesであり、将来outputの作成者、予測時刻、
未開封性、数式の正しさ、実人物独立性、OS隔離を証明しない。外部holderのACL/確定phaseも別に記録する。

既定 `campaign_full` はdeclared truth leafを不透明bytesとしてhash検証し、JSONとして開封しない。
`purpose="report_export"` は、宣言されたtruth/targets/labelsを `reference_only` と理由付きで
保持し、byte openもhash再検証も行わない。これはfull closureと異なる明示scopeであり、
必要なreport/plan/metrics/prediction/calibration等の非truth chainを省略する権限ではない。
T01のtruth path profileを利用するが、任意graph中の個人情報全体を自動分類できる保証は付けない。
`source_snapshot` 等のopaque専用roleは `read_json` のparse権限にはならない。
どの非truth JSONが必須metadataかを決めるnative adapterの役割と、任意graphの秘密分類は別である。

truth宣言は後続のroleやfilenameの見た目で消えない。一度metadataとして読んだpathを後から
truth非開封へ読み替える操作は拒否し、readerをrole conflict状態にする。既読byte/JSON数を
truth0へ巻き戻さず、以後のJSON/bytesアクセスとdocumentsを拒否する。
評価者による許可されたtruth採点とworkerへの非可視truth漏洩、引数分離とOS隔離は別である。
このviewの技術検証から公開許諾、DP、公式score又は科学的性能の承認を導かない。

共通APIは `ReportScope(kind, prefix, task_id, cell_id)` と、
`read_json(ref, scope=..., role=..., versions=...)`、`verify_opaque`、
`read_seal(name, scope=..., expected=..., anchor_name=...)`、cache-only `reference(path)`、
metadata-only/cache-only `read_bytes(ref)`、`evidence()`、`verification_summary()` を持つ。
`read_seal` は `(ref, payload)` を返す。通常runnerのplanは `anchor_name="plan.anchor.json"`、
他のnative sealは `<name>.anchor.json` を明示して使う。外部dataset/source契約又は許された
export truthの `preserve_reference` には必ずreasonが要り、一般の必須artifactのskip APIではない。
Z10/report export等はこのproviderを利用し、独自のseal/hash verifierを再実装しない。

本API追加はsource閉包の変更となる。各method接続を新sourceから実行する前には、
影響する全具体settingのsource-bound静的reviewと必要な動的auditを別途満たす。
readerの有限合成metadata fixtureはmethodの性能・原著再現・配布全体の承認とは別の検証である。

## Controllerとtask入口の状態遷移契約（F01-W01）

この節は現在の `shadow-zoo-cross-evaluation-v1` の実装を説明するZoo独自の契約表です。
新しいcontroller、検査入口、隔離機能やseal形式を追加する変更ではありません。
公開入口は `cross_evaluation.run(config, output, *, until="score", anchor=None)`、
CLIは `cross-evaluate --config ... --output ... [--until ...] [--anchor ...]` です。
`STAGES` は `prepare, search, predict, score` の4段階で、`until` は指定段階を含みます。

### 入力・sealと全件遷移

入力は厳密に `schema_version, tasks, deferred, execution`。taskは
`id, dataset, release, method, mode, config` です。現在は監査されたconfigured row MIA、
同じ条件内の一つの公開処理・攻撃、`mean_auc`最大化が接続範囲です。
fixed childは `shadow-zoo-fixed-evaluation-v1`（両roleのmatrix parameter軸が空）、
BO childは `shadow-zoo-bayesian-search-v1` です。両roleは明示matrix-v1から展開します。
`validate_config` はID・条件重複、role間の契約、全cell、serialな内側実行を検査します。
`execution` は必須で、外側backendはserial/process、isolationはnoneです。
`deferred` の理由・次条件を含むconfig全体が、このcampaignの固定入力になります。
現在のtask集合を固定することは、将来の研究catalogや別campaignへの方式追加を妨げません。

`campaign.lock.json` はconfig、入力CSVの参照、package内の全Python source参照、
`runner.environment()`、`threads_per_worker=1` を束縛します。
caller anchorを指定した場合は、既存lockのSHA256と照合します。
`publish_json` は同じ既存bytesなら受理し、異なる既存bytesへの上書きを拒否します。
lockの作成・照合と全taskのprepareの後に、最初のglobal sealが成立します。

| controller段階 | 直前に満たす条件・入力 | task入口と全件成功条件 | global出力と次への辺 |
|---|---|---|---|
| `prepare` | 入力検査、resource admission、排他lock、campaign lockの作成/一致 | `_dispatch(...,"prepare")` が全taskを返す。fixedは両roleのmatrix prepare、BOはsearch prepare。`_alignment` は各planをanchor/refで読み、role・seedごとのsource/query順序を照合し、development/confirmation source重複を拒否。さらに同datasetの全taskのalignment一致を要する | `prepared.json` と `prepared.json.anchor.json`。payloadは `campaign_sha256, tasks`。成功後だけsearchへ |
| `search` | 同じ呼出し内の全prepare成功とprepared seal確定 | `_dispatch(...,"search")` が全taskのselection refを返す。BOは `search.run(...,until="selection")`、fixedはdevelopment matrixをscoreまで進めcandidate0を選択として封印。developmentの校正・評価はここで行われ得る | `selections.json` とanchor。payloadは `campaign_sha256, tasks`。全selection封印後だけ確認生成・予測へ |
| `predict` | 同じ呼出し内の全selection成功とselections seal確定 | `_dispatch(...,"predict")` が全taskを返す。`_confirmation_refs` がtask selectionで選ばれたbaseline/selected候補の全seed cellを `runner.run(...,until="predict")` へ渡す。候補内のrelease hashを照合し、controllerが同dataset/releaseの攻撃間でrelease hash一致を確認 | `confirmation-predictions.json` とanchor。payloadは `selections` 完全refと `tasks`。全確認predictionとrelease照合の成功後だけscoreへ |
| `score` | 同じ呼出し内のconfirmation-predictions seal確定 | `_dispatch(...,"score")` が全taskを返す。fixedはconfirmation matrix、BOはsearch confirmを通り、内側runnerのcalibrate/scoreを行う。`_summary` が各reportとplan/prediction/calibration/metrics参照を検証 | 全条件rowsとmacro等を `report.json` とanchorへ封印。score結果が一件でも失敗した場合は完成reportを封印しない |

先行段階は後段taskをdispatchする前に同期的に戻る必要があります。
3つのbarrier用global sealは `prepared.json`、`selections.json`、
`confirmation-predictions.json` です。最終 `report.json` はこれらと区別する結果sealです。
`_dispatch` はtaskごとの `stages/<stage>/<id>.json` とanchorを作り、結果をconfig宣言順に返します。
processの完了順そのものを宣言順と見なす実装ではありません。

stageのtask失敗、alignment/release不一致、sealのimmutable不一致が例外になれば、
その呼出しでは次のcontroller段階へ進みません。失敗した段階の成功済みtask出力や一部の
leaf/receiptが残ることはあります。processでは同じ段階の他taskがすでに開始済みの場合もあり、
「最初の障害後に同じ段階の仕事が一切存在しない」という保証ではありません。
`execution.process_tasks` は例外を再送し、実行中childを終了処理します。
既存のglobal sealが再開rootに存在していても、それだけを見て後段を開始しません。

これは `run` の制御順序による事前条件であり、各 `run_task` がcampaignのglobal sealを
入力引数として受け取って強制する新APIではありません。

### until停止と同一config再開

| `until` | 正常return時にこの呼出しが到達した全件状態 | この呼出しで開始しない後段 |
|---|---|---|
| `prepare` | 全task prepare、alignment照合、prepared seal | search、確認generate/predict、確認calibrate/score |
| `search` | 上記に加え全task selection、selections seal | 確認generate/predict、確認calibrate/score |
| `predict` | 上記に加え全確認prediction、release照合、confirmation-predictions seal | 確認calibrate/score |
| `score`（既定） | 上記に加え全確認score、report seal | 後段なし |

表はこの呼出しの制御を記し、以前にscoreまで進んだrootにmetricsが存在しないことを
意味しません。早期returnでは末尾のcontroller invocation記録まで到達しないため、
`invocations/` の新しいfileの有無だけを停止段階の証明にしません。

同じconfig・output・source・環境で `run` を再呼出しすると、再びprepareから順番に検査・dispatchします。
前のglobal sealの存在を使ってtask全体を無条件skipするものではありません。
内側runnerはplan/config/source/environment/adaptersと外部入力・snapshot・episode参照を照合し、
成功済み計算のreceiptはkey・入力ref・出力bytesが一致した場合に再利用します。
制御処理や検証処理の再実行と、新しい生成・予測を実行したことを区別します。
後段へ進む際にも同じ順序で3つのglobal sealを作成/一致照合します。
設定・入力CSV・source・依存環境を変更する場合は新outputと新しい監査束縛を使用し、
旧runのlock/anchor/leaf/receiptを変更しません。旧runは保存した元source・依存環境で再開します。

### truthの作成・byte照合・意味上の利用

- **prepareでの作成**: `runner.prepare` はepisode分割時に `truth.json` のlabels、rare、query IDs等を作り、planのleaf参照へ含めます。確認truthも予測前から存在します。
- **byte検証**: 同じrunのprepare再開はsnapshotとepisode leafを `artifacts.verify` で検証します。truth leafのhash照合と、そのlabelsを校正・採点へ使うことは別イベントです。`_alignment` もplanのsource/query IDsを扱い、所属truthを評価しません。
- **可視入力**: `runner._stage.payload_for` と `worker.compute` は生成へmember/background、予測へrelease/background/queryを渡します。通常の予測引数にtruthを渡す実装ではありません。ただし信頼するcontrollerのfilesystemにtruthはあり、任意コードから隠すOS境界ではありません。
- **意味上の利用**: row MIAの `runner.calibrate` はfit/calibration episodeのlabelsを使い、`runner.score` はevaluation episodeのlabelsを使います。controller searchで使うdevelopment truthと、全確認prediction後のscore段階で使うconfirmation truthを区別します。再利用済みcalibration/reportがあるときは対応ref照合の経路を通るため、毎回labelsを再解釈するとは限りません。

`_read_seal` はanchorの完全refからseal bytesを検証します。内側 `_receipt`、
`_verified_predictions`、`_summary` も、該当する入力・出力・prediction/release・report参照の
内容hashとbytesを検証するため、fileの存在確認だけが成功条件ではありません。
一方で任意の未参照file、すべての先行graph、将来の同時変更まで常に検証するという主張はしません。
local anchorと関連fileを一式変更できる主体への認証、署名、未開封性、実時刻の証明は別です。
前節のF06読取viewの強い参照検査と、ここで述べたnative controllerの実行責任も区別します。

### 単独task/APIと隔離の境界

`cross_evaluation.run_task(task, root, stage)` は信頼するworker用の単独入口です。
引数にcampaign全体のconfig/anchorや全taskのsealを取りません。
`stage="score"` を直接呼んでも他taskのselection/predictionが完了したかは検査せず、
そのtask・modeに必要なlocal artifactと内側workflowに従って進みます。
fixedは両roleをprepareした後に指定操作を行い、BOはprepare/search/scoreを
それぞれsearchのprepare/selection/confirmへ写像します。predictは両modeとも
`_confirmation_refs` です。global barrierを必要とする評価はcontroller `run` を使います。

`runner.run`、matrix、Bayesian searchを単独で利用した場合も、それぞれのlocalな段階・seal契約だけで、
campaign全taskの順序を追加で提供しません。未知stageを受理しない公開controllerの検査を、
内部 `run_task` に同じ形で備えたものと扱いません。
外側process workerのfresh process化や数値thread制限はOS隔離・アクセス制御とは異なります。
任意コードへの隔離が必要な場合は[Agent harness境界](agent_harness_boundary.md)の別契約・配備条件に従います。
このF01-W01はそのharnessを接続・配備せず、予測前truth不存在や秘密file読取不能を保証しません。
遅延・障害を使う動的barrier検査はF01-W02等の別workであり、本節の静的照合をその実行結果へ換算しません。

### 照合した一次source

下のfile bytesとsymbolを静的に比較しました。起源は既存Zoo実装と元F01契約であり、
無関係な論文の再現とはしません。文書更新だけでmethodの設定別監査を承認しません。

| source | symbols | SHA-256 |
|---|---|---|
| `src/shadow_zoo/cross_evaluation.py` | `STAGES / validate_config / run / run_task / _dispatch / _alignment / _selection / _confirmation_refs / _summary` | `862b2ad1bbbef59437e28ce1a320f28d810ab4d2a6be7766c01f923e9c5fbd9e` |
| `src/shadow_zoo/runner.py` | `prepare / _seal / _read_seal / _receipt / _stage / _verified_predictions / calibrate / score / run / environment` | `bf00c7a2add4586fd24a9bd5417b64e4cd392fce3ee7719cd009e47931948e9c` |
| `src/shadow_zoo/bayesian_search.py` | `run / _evaluate` | `a3907b18906746fdca3543c346bad0ecfb54e016c17ebeb5aa31f6f1037135d4` |
| `src/shadow_zoo/experiment_matrix.py` | `expand / run` | `d92893d35ec12077af8aeded906a594c424d7b5d7ef96545a10f1a9f59b9082e` |
| `src/shadow_zoo/artifacts.py` | `publish / publish_json / reference / verify / verified_json` | `d18432611ecf60685c8861b07ec6ddfc65058b5971476da8e4ae9490a764d6f6` |
| `src/shadow_zoo/execution.py` | `validate / exclusive_run / process_tasks` | `11fab28183af4d2dc4a8ec2bf5a286d6f07098b1ad131ab3bfc32e8862f63ab6` |
| `src/shadow_zoo/worker.py` | `compute` | `4f5686a1d8bf062bd3f7abeaf056d4e7e0c473bf5e408bd30e60a92edd5fd2cf` |
| `src/shadow_zoo/__main__.py` | `_parser / _dispatch` | `fcecbbf0c86a84cca0eb9d6dc14a9f61587592655e3312cb63ebba281b225308` |
