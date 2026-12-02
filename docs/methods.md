# 手法本体と独立した評価

G01-W02以降のpackage 0.2.0では、下記に残る3引数のrequest_contract例、
v1/config省略とprofile直接呼出の説明は旧sourceの記録です。現在のv2必須signature、
6adapterの版、backend/stateの照合と移行条件は
[backend binding v2移行仕様](audit_backend_binding_v2.md)を参照してください。
旧sourceの再生と新sourceによる新runを分け、旧監査票を自動承認しません。

clinical接続の監査契約はrequest、列role、実行config、外部backendのsymbolとsource hashを
含む。`request_contract(..., config=...)`へ実際のconfigを渡して比較する。
外部serviceはimport可能なPython関数を使い、追加依存を`MethodBackends.source_files`へ宣言する。
監査済み入口ではlambda/closureを受理しない。backend変更は新しい監査とrunを必要とする。
再開時にもbackendを環境契約で検査し、保存済み予測の再利用前に変更を拒否する。
依存closureの正確な申告は接続側の責務であり、Pythonの任意コード隔離を示さない。

手法の正本は`src/shadow_zoo/methods/`に置く。`common`、`generators/<family>`、`mia/<family>`、`aia/<family>`、`composition`へ分け、取得・私有checkpoint読込・大会採点・提出処理を含めない。パッケージを単独でコピー／wheel installして利用できる。

配列kernel（Gaussian KDE、固定bandwidth局所影響、再構成、時間分布／行動目的など）は入力配列に対して動く。臨床・生存時間の意味を必要とする機構はclinical profileであり、任意の表をそのまま受け付けるとは扱わない。`methods.api.ClinicalColumns`へ臨床roleと実列名の全単射を渡し、schemaの分類、timeを隠したQI、イベント列の意味を明示する。大会の列名・範囲・所属truthを自動取得しない。

通常の`Registry`には次の接続を登録した。

| adapter | 入力 |
|---|---|
| `clinical_processing` | member/background、schema、seed、`methods`、role対応、config、静的監査 |
| `clinical_mia` | release/background、全属性query、schema、手法spec、role対応、静的監査 |
| `clinical_aia` | release/background、宣言したQIだけのquery、AttributeTask、手法spec、role対応、静的監査 |

`params.methods`は`id`、`mechanism`、`parameters`を持つ明示したlist。生成は`recipe`（既存recipeの全定義）またはnativeの`parent_transform`。MIAはdistance、traces、residual、density、local_influence、subspace_linkage、candidate、research、divergent。AIAはbaseline、candidate、research、divergent、nativeのcross_releaseを扱う。`setting`は各計算moduleが宣言する元のsetting名を使う。新しいIDや設定も研究catalogへ保持し、接続時の監査を追加する。

接続には`params.static_audit`として`MethodAudits`形式の比較記録を必須とする。契約hashは`api.request_contract(request, track, columns)`、実行sourceは`shadow_zoo/`を基準とした相対pathで固定する。各IDのパラメータ、列role対応、一次資料pin、実コードとの比較・差分と必要な動的監査を含める。configごとrun lockへ記録し、未監査・変更済みsourceは停止する。`tests/test_clinical_methods.py`の固定fixtureは比較済みspecの例で、任意の方式を自動承認するツールではない。

モデルはnativeの`predict_profile(..., models=...)`へ来歴付き`ModelState`を渡す。学習本体は`aia/event_survival/training.py`のfit/predict、`aia/learned_reconstruction/rare_training.py`のrare head fit/predict、`composition/event_mixture.py`のfit/calibrate/predict、`composition/tournament_learning.py`の明示feature/teacher fitと推論、`generators/copula/lifecycle.py`のfit/sampleにある。予測へ評価truthを渡さず、モデル固有のhead・feature契約を守る。独立したfit／評価の証拠と、既存の特定大会への返却適応を混同しない。

元のkitを必要とするreference copula等は`MethodBackends`を明示して呼ぶ。指定がなければ必要なreference synthesisの欠落をエラーにする。backendはContextVarで呼び出し範囲に限定し、Zooから大会hostをimportしない。blocked nearest-timeとcovariance KDE confidenceには、元の数式・同点・fallbackを照合した単独実装もある。これらとDOMIASのrank/floor変種は別契約である。

通常のbankにはbase lockを使う。Coxに基づくclinical生成は`uv sync --locked --extra clinical`、ARFは`--extra forest`も指定する。ARFは原実装のarfpy 0.1.1を使い、別の森林を代用しない。全計算moduleはrecursive source snapshotへ収め、wheelや凍結sourceからの再開にも同じ相対package構造を保つ。

監査の受入verdictと再現claimは[claim範囲](method_claim_scope.md)で分けます。
原著pipeline再現・推定器adaptation・project独自specをgame/権限/式/尺度へ対応付け、
未確認範囲と次条件を残します。これはv2 schema/guardや新method接続の追加ではありません。

## 設定・比較記録・実行の三層

[method audit契約](method_audit.md) に現v1のfield/実引数対応と次版v2設計を記す。
上記の短い `api.request_contract(request, track, columns)` は省略例であり、
実configが非空なら `api.request_contract(request, track, columns, config=actual_config)` と
同じ `params.config` を使う。config省略は `{}` を表し、実行値の自動取得ではない。
clinical AIA taskの現在のhash外範囲と、非clinical configuredの拒否条件も同文書を参照する。
この文書追加はv2接続実装又はmethod承認を発行しない。

## 学習状態の期待契約

[model state契約](model_state_contract.md) はAA01-W01のv2文書仕様です。
trusted fitが実際に読んだ入力・parameters・source・payloadと、評価者が別保持する
期待契約を結び、population/lineageは同数配列ではなく対応recordsで表します。
現ModelStateのmethod/schema・来歴構文検査を保持し、真正fitの認証やv2実装済みとは
表示しません。raw dict、live estimator、保存artifactの範囲とlegacy_unknown、
正当な転移・期待task相違、codec/profileの後続実装条件は同文書を参照してください。

## 構造化監査票v2

`MethodAudits` は `method-connection-audit-v1` と明示したv2を版別に読む。
新しい呼出側は `require(contracts, required_schema="v2")` を使い、v1票を拒否する。
canonical長名 `method-connection-audit-v2` も同じ指定である。既存callerのv1票、
canonical digestとreceiptの全field、科学的性能Noneを保持し、自動移行しない。

v2はreview ID/parent ID/reviewer/date、claim_scope、verdict、人による比較statusを
別に持つ。原論文の版・節・式、原実装の完全commit/path/symbol/hash、又は
project_originalのhash付き独自specを明示する。無関係なpaperを独自specの代用にしない。
10個の意味項目はgame/inputs/schema-role/preprocessing/fit-sample-predict/scale/ties/
fallback/dependencies/differencesで、各項目を原典と実装の宣言済みlocatorへ結ぶ。
verifiedにはfinding、not_applicableには理由と両側locatorが必要で、unverifiedの必須項目は
admissionで拒否する。unknown scopeや要修理のdraftはcatalog文書として保持できるが、
実行前の `require` を通過しない。必要dynamicはpassedと証拠参照を要する。

原典取得の申告、artifact integrityの申告、人の比較判断は別statusである。
この版のvalidatorが実bytesを照合するのは宣言runtime sourceであり、primary artifactの
offline照合はG03-W02の別機能である。v2 receiptはschema/review IDsと申告statusを返し、
`reference_bytes_verified=False`、`admission_scope="source_bound_metadata_only"`、
`method_execution_approved=False` を明記する。レビュー担当の本人性・比較内容の真実性・
性能/DPは認証しない。実method接続の原典取得・全設定比較・必要dynamicという条件を
metadata receiptだけで満たしたとは扱わない。既存source hashの不一致拒否も保持する。

## model受渡しとcolumnの権限

[model custody契約](model_custody.md) はAA07-W01の文書仕様です。ownerの私有fit state、
許可taskのattacker model、公開releaseを別にし、dataset/gameの明示roleへ照合します。
raw recordsを必要とするempiricalの計算とformal_privacy_guarantee=Noneを保持します。
event priorや任意native headは、ID削除やmetadata検査だけで公開安全と認定しません。
現APIの制御と将来のexport preflight、trusted backendとOS隔離の範囲は同文書に記します。

## V01-W01 一次資料・game・権限の共通台帳

原題・著者・版・節/式・取得状態とローカルsymbol対応は
[文献manifest](literature_registry.json) と [比較view](literature.md) を参照する。
source card/historyの唯一readerはU07 LiteratureRegistryで、文献viewは同じcardを参照する。
DOMIAS/Gen-LRA/Anonymeter/TAPAS/LiRAのgameと入力・生成器・shadow labelの権限を分け、
web閲覧、原artifact bytes、原実装commit取得、原著比較、方式接続を別状態に保持する。
未取得hashやrightsを推測で埋めず、未接続catalog IDと次取得条件を残す。
KDE adaptationを全pipeline再現へ昇格せず、model出力のないLiRA比較はincomparableとする。
この追記は計算・既定値・凍結run/receipt/source/lockを変更しない。

## 計算所有とmetadata台帳

[所有台帳](method_ownership.toml)はoperation/lifecycleから実行symbol、kernel、clinical profile、
optional backend、legacy facadeへの現source参照を持つ。[共通metadata仕様](method_metadata.md)で
ownershipとH07の入力需要をtable_kind別の閉じたfieldへ分け、実行データや私有pathを格納しません。
残存するtabular/learning計算、未同梱Cup facade、source未取得の外部backendは理由と次条件を残します。
source追跡、public-tree技術検査、原著忠実性と接続承認、ownerの公開権利判断を別に扱います。


## Clinical profile

The `clinical.*` methods use a fixed profile of 13 roles declared in
`methods/common/tabular.py`. Every role is required; `ClinicalColumns` maps them to
actual column names. Use the `tabular.*` methods for other tables.

- `methods/common/time_grid.py` declares the default follow-up horizon (10 years), hit
  window (0.5) and answer step (0.5). Learned AIA heads depend on the resulting answer
  grid, so these values cannot be changed without refitting the heads.
- `ConditionalEvents` takes the administrative endpoint from the largest visible time.
- `two_layer` and `rare_repair` take `target_count` and `reference_rows`. The rare count
  is scaled by generated rows / `reference_rows`.
- `aia_reference_1nn`, `mia_reference_kde` and `reference_copula` correspond to the
  reference attacks and defense of PWS Cup 2026. Their output is not an official score.

## H07-W01 observed input demands

`method_input_demands.toml` records the visible-role envelope, actual value reads,
tie ordering, fit reference, state/auxiliary conditions and output identity for the
captured ownership catalog and its separately referenced native APIs. The common
closed metadata format is described in `method_metadata.md`. The source hashes
and symbols in the table bind this documentation to the reviewed implementation;
the line ranges in each reason locate the corresponding source body. A source
trace records current consumption. It is not a measured proof of minimum inputs.
In clinical rows, N/NUMERIC means age, BMI, SBP, TG, HDL, ALT and FPG;
clinical-six omits age, and O means time, onset and death. QI means age,
SBP, TG, HDL, ALT, sex and region. These aliases never impose clinical
columns on a schema-general or selected-array API.

Clinical/schema/profile validation, selected numerical values, copied row payload,
eager panel intermediates and tie-only full-row sorts are recorded separately.
In particular, selecting a distance/trace/residual panel output still computes its
shared panel. The direct trace panel reads numeric clinical columns, sex and
region rather than the complete clinical schema; the clinical profile has a
separate complete-schema guard. DOMIAS selected numeric columns differ from the
full ordinal/one-hot Gen-LRA settings. The schema-general local-influence array
kernel needs selected encoded dimensions; its clinical caller has its own guard.
The blocked-nearest helper needs reference target values and query feature/block
keys, while its nearest-time wrapper also sorts complete release COLUMNS.

The fixed ten/half-year helper uses query count and a fixed value, while its legacy
public caller still validates the episode. Configured/tabular background-constant
instead aggregates visible background targets and eagerly prepares known features.
Neither contract may be silently substituted for the other. Optional trained heads,
visible auxiliary releases and supplied preprocessing are conditional inputs;
learned fit and predict phases remain distinct. Own-member rare masks and training
or evaluator labels/source identities are owner-side permissions, never additional
attack-query inputs. Opaque query IDs ordinarily align outputs; rare-expert joint
allocation actually sorts them, so that ordering dependency remains explicit.

Native APIs preserve their actual behavior: supplied prepared native-window state
does not authenticate episode bytes; ConditionalEvents uses current-batch sex
encoding and joint assignment; historical copula sampling can refit its historical
ARF branch. Missing external service/helper sources and unbundled host facade
bodies remain `needs_source` with their actual next review condition. No backend,
estimator, provider or missing learned state is replaced to satisfy this table.
`metric_status.run_attempt` actually invokes its supplied operation and failure
sink; callback inputs and side effects remain an unverified execution boundary,
not an inert metadata operation.

H07-W01 defines static H07-W02 oracles for unused-column perturbation, removal of
required columns, extra hidden-target/source-ID inputs, ties and shared panels.
Current full-schema guards and legacy output order remain unchanged. The new
strict execution boundary and numerical/interface fixture acceptance remain
H07-W02 work. Future methods/settings remain open; each later integration renews
its affected source-bound demand declarations. Technical TOML/public-tree checks
retain the existing pending owner/license publication hold.


## Fallback 分岐の意味と旧値保持

[G08-W01 の決定](fallback_semantics.md) は、covariance+additive floor、既存 isotropic
no-floor、query-relative rank、reference confidence と特異定数を別契約として記す。
発火例外、尺度、query 依存、旧 pool dict と未提供 backend の拒否を区別する。
この文書は計算/API/registry を追加せず、公式 kit 全体の忠実性や G08-W02 の詳細伝送、
G01/G05 の後続接続完成を認可しない。旧 source/run/receipt の値を遡及変更しない。


## 保証の読み方（G09-W01）

[保証五層と信頼主体](audit_assurance.md) を参照してください。accepted review と原典 bytes の一致から、原著全 pipeline の再現、性能、DP、reviewer の独立性は導きません。v1 / v2 snapshot の caller・公開 copy 保護と同一 process の私有属性改変は別で、T04 physical manifest と未完了 G01/G05 接続も区別します。既存 API、計算、receipt の `scientific_performance_claim=None` を維持します。

## G01-W02 backend binding v2への移行

[公開移行仕様](audit_backend_binding_v2.md)に、実schema/task/profile/configの必須binding、
直接profile入口のv2監査、native helper policyと外部state/runtimeの別証拠を記します。
原典比較・全設定のsource-bound review・必要dynamicをmetadata receiptで代用しません。
