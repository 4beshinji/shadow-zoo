# 主張と証拠の契約

`study-contract-v1` は評価者が明示的に作る独立sidecarです。既存runnerの設定、
report、metric、sealを変更しません。構造の受理、参照bytesの一致、科学的支持は
別の判断です。validatorは支持や独立性を推論しません。

## 封筒と未知値

封筒は `schema_version`, `claims`, `evidence` のみを持ちます。claimは固有の
`claim_id`, `question_id`, `claim_type`, `estimand`, `game_signature`, `scope`,
`input_authority`, `role`, `independent_unit`, `implementation_state`, `support_state`,
`evidence_state`, `evidence_refs`, `claim_refs`, `unknown_reasons`, `transfer`,
`formal_guarantee` をすべて持ちます。未知field、空ID、重複ID、未解決参照、循環参照を
拒否します。IDは英数字から始まる英数字・`_ . -`の文字列です。

scopeは `workflow`, `population`, `sampling_rule`, `corpus_revision`,
`generator_revision`, `calibration`, `primary_contrast`, `run_anchor`,
`disclosure_history` を持ちます。workflow以外は非空文字列またはnullです。
nullは `unknown_reasons` に `scope.population` 等の非空理由を要求します。
`independent_unit` もnullと理由を許可し、値がある場合は `record/person/group/population`
を宣言します。IDやseedだけから実人物や独立人口を認定しません。

game_signatureは `split_unit`, `membership_unit`, `score_unit`, `intervention`,
`count_visibility`, `donor_law`, `query_columns`, `aggregation`, `weighting`, `metric`
を持ちます。query_columnsは順序付きの重複しない列名配列、それ以外は非空文字列です。
同じquestion_idとestimandのprimary contrastで異なる署名を混合すると拒否します。
異gameの別研究課題には別question_idを使い、claim_refsで関係を残せます。
input_authorityは `actor`, `visible_inputs`, `hidden_inputs` を明示し、可視と秘密は交差しません。
roleは `fit/selection/calibration/confirmation/evaluator/documentation` のいずれかです。

implementation_stateは `planned/implemented/not_applicable`、support_stateは
`not_assessed/needs_evidence/supported/refuted` を別々に持ちます。evidence_stateは
`not_provided/provided` です。not_providedではevidence_refsが空で、supportedやrefutedに
しません。providedでは実際のevidence IDを一つ以上要求します。宣言した支持状態は
人による主張であり、構造検証の成功による認定ではありません。

## 六つのscope

|claim_type|表せる例|支持の限界|
|---|---|---|
|fixture|有限人工tableの算術oracle|実corpus・実人物の性能へ変換しない|
|interface|fit/predictの入出力契約|実行・性能証拠を含意しない|
|registered_condition|dataset内cross-evaluateで調整した具体設定|未知corpusへの無調整transferではない|
|transfer|同一schemaのgeneralizeで設定を固定して別drawを評価|宣言した軸・母集団・校正条件の範囲|
|official|公式結果artifactの明示参照|公式対象・開催条件の範囲|
|formal_guarantee|明示的なDP証明と会計への参照|証明の仮定・隣接関係・会計範囲を別途審査|

transfer claimは `transfer={"mode":"without_target_tuning","setting_sha256":<完全SHA256>,
"selection_scope":<非空説明>}` を必須とします。他のclaim_typeではtransferはnullです。
未知corpusで再調整した設定はregistered_conditionとして別claim IDにします。
generalizeのrow train/test・同一schemaと、crossのdataset内調整はscope.workflowで区別し、
母集団・校正・一次比較を別に記録します。旧reportの欠落値を自動補完しません。

formal_guarantee claimは `formal_guarantee={"assumptions":<非空説明>,
"proof_refs":[<証明ID>],"accounting_refs":[<会計ID>]}` を必須とします。
両配列は空にできず、各IDはclaim自身のevidence_refsに含めます。証明categoryはdp_proof、
会計categoryはdp_accountingです。他のclaim_typeではformal_guaranteeはnullです。
AUROCのexecution evidenceだけを付けたDP宣言や証明未取得のDP宣言は拒否します。
証明内容・数学的正しさ・依存するprivacy仮定をこのvalidatorが検証することはありません。

## 証拠graphと参照

evidence nodeは `evidence_id`, `kind`, `category`, `artifact_ref` のみを持ちます。
kindは `source_static/test_defined/execution_observed/empirical_confirmed/planned`、categoryは
`source/test/execution/official_result/dp_proof/dp_accounting` です。
artifact_refはnullまたは `{"run_id":<ID>,"artifact":{"path":<相対path>,
"sha256":<完全SHA256>,"bytes":<非負整数>}}` です。
execution_observed/empirical_confirmedはartifact_refを必須とします。plannedの存在を
実行済み表示に変換しません。提供されたsourceやtest_definedだけから性能支持を受理しません。
registered_condition/transferのsupported/refutedにはexecution_observedまたは
empirical_confirmedを要求し、officialにはofficial_resultの実行証拠を要求します。

`validate_claim(claim, *, claims=(), evidence=())` と
`validate_study_contract(contract)` はmetadataだけを検証し、deep copyを返します。
filesystemやtruthを読みません。単一claimの参照先も同時に渡して閉じたgraphを検査します。
`verify_evidence_refs(contract, *, run_roots)` は独立した評価者APIです。
run_rootsは評価者が管理するrun ID→rootの対応表であり、sidecarからrootを選びません。
許可runに対してのみartifacts.verifyでpath・SHA256・bytesを照合します。
absolute/親遡及/非正規path、root外symlink、壊れたhash、未指定runを拒否し、claim_idとfieldを
例外に含めます。内容をJSONとして解釈せず、指定したartifactだけを読みます。

## 未取得の登録例

六scopeとも実測run未取得ならevidence_state=not_provided、evidence_refs=[]、
support_state=not_assessedで記録します。ただしformal_guaranteeは証明・会計参照が必須のため、
取得前はそのclaimを提出せずinterfaceのplanned claimに証明取得の課題を記録します。
通常のtransfer登録でもscope.run_anchor=nullと理由を記せます。後の観測は新sidecarへ保存します。
fixture/interfaceは人工例またはAPIの証拠であり、実人物独立性や性能を認定しません。

新moduleの追加もsource契約を変えます。旧runの再開は元snapshot・依存環境を使います。
本契約はZoo独自specで、攻撃・生成methodの接続を追加しません。
設定別の原著・原実装監査を代替するものではありません。

## 読取専用の参照とreport封筒

`study_report.validate_report_envelope(report)` はmetadataだけを検証し、deep copyを返します。
`parse_report_envelope(content)` はJSON bytes/textを読み、重複field・非有限値も拒否します。
`build_study_report(report, *, run_roots, output_root)` は明示したclaimと親artifactのbytesを
照合して、評価者が所有するoutput_rootへ `<report_id>.json` を一度だけ保存します。
output_rootがreport IDの名前空間です。同一ID・同一の正規JSON bytesは再利用でき、
同一ID・異なるbytesは拒否します。元claim、seal、report、checkpointを書き換えません。

`study-report-v1` の全fieldは次のとおりです。

- schema_version、report_id。
- claim_ref: `{"claim_id":<ID>,"artifact_ref":<run_id/artifact参照>}`。
  参照先はstudy-contract-v1封筒であり、指定claimの存在も照合します。
- parent_refs: 元seal/report等へのrun_id/artifact参照の配列。重複は拒否します。
- derives_from: `{"report_id":<旧ID>,"artifact_ref":<参照>}` の配列。
  各参照はparent_refsにも含め、旧reportのIDとclaim_refが一致することを検査します。
  section追加は新IDとこの親hashで前版へ結び付けます。
- independent_unit: record/person/group/populationまたはnull。参照claimの宣言と一致が必要です。
- unique_support、total_support: 非負整数またはnull。両方既知ならunique≤totalです。
  0は測定した支持ゼロ、nullは未取得として別に保持します。
- unknown_reasons: 上記unitと支持のnull項目にだけ非空理由を記します。
- visibility_phase: development/confirmation_sealed/confirmation_opened/private/public。
- execution_state: planned/not_executed/execution_observed。
- support_state: not_assessed/needs_evidence/supported/refuted。
- sections: attribute_contrasts/claim_assessment/budget_summary/mechanism_diagnosticsの任意subset。
  各値はJSON objectです。空subsetと単独sectionも有効です。

共通封筒にはsectionの数式や集計を実装しません。各sectionの意味・数値・権限は担当validatorで
別途確認します。空sectionだけのreportや未実行reportをsupported/refutedにはできません。
封筒の受理は、sectionの科学的妥当性や公開権限の自動認定ではありません。
builderは指定したclaim/親参照だけを読み、truthの探索や採点をしません。
参照hashを照合した後、parseする実際のbytesも再照合します。旧artifactは参照されるだけで、
section追加や再開のために再署名・再採点されません。

## 明示的なv2 game署名

`study-contract-v2`は同じclaim/evidence封筒で、game_signatureだけを
`GameSignature`（zoo-game-signature-v2）へ切り替えます。
`validate_claim(..., schema_version="study-contract-v2")`または明示v2封筒を使います。
[包含game仕様](game_signatures.md)に
介入・分割/所属/採点/独立単位・FPRと手計算oracleを記しています。
v1のgame field・JSON schemaはそのまま保持し、不足値を推測してv2へ変換しません。
v2の一次比較ではcompare_game_signatureが全相違と未知単位を確認します。
game_idの改名は同じ宣言の別表示であり、人口や独立観測を増やしません。
claimのindependent_unitは既存の粗いrecord/person/group/population分類を維持し、
具体的なcluster階層はv2署名で明示します。これらは独立性の証拠ではありません。

## A05-W01: 私有閲覧台帳と共通writer

`exposure_ledger.py` はZoo独自の明示評価者APIです。元run/report/config/開封記録を
変更せず、指定した別の私有rootへ保存します。既存runner、v1設定、metric、攻撃callableを
接続しません。原A05の `exposure-ledger-v1` は各payloadのschema_versionに保持し、
backlogの共通storage正本へ合わせたouter framingは `shadow-zoo-ledger-event-v1` です。
原 `previous_event_hash` はpayload内で共通 `previous_hash` と同値を要求するaliasです。
同じeventを別chainや別event bodyへ複写しません。

共通envelopeのfieldはschema_version/event_id/event_type/actor/origin/previous_hash/
recorded_at_utc/payloadのみです。actorは不明ならnull、originはmachine/self_report/unknown。
記録時刻は明示UTC、観測時刻が分からないexposureのobserved_at_utcはnullです。
`canonical_event_bytes` はplain JSON、有限値、安全整数、負zero正規化を検査し、
既存artifacts.json_bytesのsorted key・UTF8・非ASCII保持・末尾newlineへ変換します。
`event_digest` はその実bytesのSHA256です。sequenceはdigestに含めません。
宣言のhash一致は主体の真正性や未申告閲覧を認証しません。

### 同じglobal系列と永続化

`EventLedger(root, validators=..., profile="cas", writer_id=None)` が唯一のwriterです。
型ごとのcallbackは既commit envelope列と候補の所有copyを受け、参照先event_type/ID/hashと
遷移を検査します。A05五型をstorage engineへhardcodeせず、明示registryで拡張します。
U01 pure reducerは同writerの全commit envelopeを投影し、他kind/他仮説でもglobal headを
進めます。U01のstate.headも同じenvelope digestであり、別の保存系列を作りません。

`ExposureLedger` は同writerの `single_writer` 制限profileがdefaultです。
宣言writer_id/profileを不変ledger.jsonへ結合します。writer名はOS認証ではありません。
複数の協調writerは同じcas profileを使い、既存profileを黙って変更しません。

- events/<event_id>.json はartifacts.publishによるcanonical event実bytes。
- sequence/<20桁sequence>.json は1からの不変indexで、同じevent ID/hash/byte数と前hashを参照。
- head.json はcommit済み先端だけです。安定したregular lock fileをfcntlで排他し、
  GLOBAL expected_headとprevious_hashを照合、型別参照検証、event/index publish・fsync後に
  一時fileとos.replace・directory fsyncでheadを更新します。Linux協調writerの範囲です。

同ID・同canonical bytesの既commit再送は、stale caller head/新遷移のphase/pending tail
拒否より先に元CommitReceiptを返します。global head/count/tailは変わりません。
同ID・異bytesは停止します。新規eventのstale head/誤parent/型別参照不備はleaf公開前に拒否。

leaf先行でhead未確定なら未commitです。inspectはcommit済みprefixとpending IDを分け、
read_committedは未確定tailで停止します。読取が自動昇格させることはありません。
明示recover_uncommitted=Trueだけが、同一候補bytes・次sequence・期待head・参照を
再照合して復旧できます。別orphan、欠損、壊れた系列を上書きして修復しません。
実装はheadを巻き戻しません。外から古いheadへ戻すと残ったtailを検出して停止しますが、
悪意あるstore ownerが全履歴を差し替える真正性検査には独立保持したheadが必要です。
symlink/不正path/未知field/重複JSON key/破損参照は拒否します。

### 五事象と実bytes参照

|event_type|保持・検証する意味|
|---|---|
|exposure|artifact hash、任意の実参照、粒度、role、corpus来歴、観測時刻、目的。decisionは不要。schema/予測/label/集計/summary/順位/plot/失敗logを区別し、未取得corpus項目は理由付きnull|
|decision_record|固有decision ID、pending/resolved、変更前hash、nullable変更後hash、理由、用途tag、任意supersedes。resolvedは前後hash・理由・tag必須|
|decision_resolution|既存pending decisionのID/hash、同じbefore、確定after/理由/tag。別IDの競合resolutionは拒否。同一事象再送はwriterで冪等|
|exposure_decision_link|既存exposure/decisionの型・ID/hash。多対多を許可。訂正は既存linkをsupersedesする新事象と理由を持ち、訂正のforkを拒否|
|config_application|resolved decisionと、元がpendingならその正しいresolution、実before/after config ArtifactRef。各実bytesのhashが決定の前後hashに一致する時だけappliedの記録となる|

ArtifactRefは `{root_id,artifact:{path,sha256,bytes}}` の閉じた形式です。
root_id→rootは評価者が別に与え、eventからrootを選びません。指定したfileだけを
artifacts.verifyと実bytes再hashで照合し、root外/親遡及/symlinkを拒否します。
ledger rootと親artifact rootは互いに別領域とし、既存runへledgerを書き込みません。
config適用の記録は、実config bytesが確定判断と一致したという意味です。
人間やsoftwareが実際に稼働設定を変更した認証や、OSアクセス強制の証明ではありません。

self_report/unknown exposureは参照bytes未取得でも宣言hashを保持でき、そのoriginを
実参照の照合成功でmachineへ昇格しません。machineには実artifact参照が必要ですが、
それも記録者の真正性を自動認定しません。未知owner/期間や未リンクを未閲覧と補完しません。

### 読取専用導出と旧開封記録

`statuses()` は検証済みcommit列からexposureごとのunlinkedと、各link/decisionの
linked_pending/linked_resolved/applied、resolution、application、訂正元/訂正先を返します。
一つのexposureの複数判断を一個の最終statusへ潰しません。古いeventとconfigは不変です。
純粋 `exposure_statuses(events)` は検証済み列のviewで、単独ではartifact検証や権限承認を
行いません。未確定判断はそのまま保存でき、新判断は新IDで先行判断を参照します。

`import_confirmation_opening` は原openingの選択したraw bytesだけを検証し、
prediction/calibration/truth参照は辿りません。粒度opening_record、origin=machine、
意味runner_opening_onlyとして原first_opened_at_utcを別に保持し、人間の観測時刻はnull。
runnerの開封記録を「人間の初回label閲覧」と改名せず、元run/開封timestamp/hashを保ちます。

この型・保存契約はA01-W02を参照する評価者拡張で、特定の論文推定器を再現しません。
新Python bytesは新source契約で使い、旧runは凍結source/lockで再開します。
過去棚卸しの未完了を新方式の文書・実装の一律条件にしません。真の観測強制・actor認証は
別harnessの責務であり、U01/B10/P09/W09等のviewは共通writer上の別担当workです。

roleは非空の元宣言語を保持し、pilot等を別roleへ黙って丸めません。
この閲覧roleの記録だけでfit/predict権限を発行するものではありません。

lock path は非 blocking open 後に regular file を検査し、FIFO を待機せず拒否する。構築後の root 交換も inspect 前に symlink として拒否し、dangling symlink を空台帳として扱わない。協調 writer の通常の flock 待機とは区別する。

## A06-W01: 質問別の事前比較宣言

`validate_comparisons(comparison_dict, *, previous=None)` は評価者が明示的に呼ぶ
Zoo独自の純粋metadata APIです。観測値、予測器、採点、区間、ledger writerを実行せず、
artifactやtruthを読みません。既存の `validate_study_contract` / `validate_claim` と
`study-contract-v1/v2` のfield集合、通常runner設定と返値は保持します。
cross-evaluate の `mean_auc` / `maximize` objective guardも変更しません。

新sidecarは `schema_version="study-comparisons-v1"` とし、既存の封筒名を
`study_contract_schema_version="study-contract-v1"`、
`study_report_schema_version="study-report-v1"` で明示します。
この比較payloadを既存claim封筒へ暗黙に追加する変更ではありません。
後続のreport sectionやadapterは、明示versionを持つ別の派生artifactとして参照します。
元run/source/checkpoint/receipt/開封記録を書き換えず、旧runの再開は元snapshotと環境を使います。

### 六質問と同じ推定対象の境界

question signatureは次の六つを別の `kind` とします。

|kind|登録する質問と条件|
|---|---|
|aia_inclusion|同じ標的の包含介入。replace_one又はadd_remove game、生成過程のSとDが処置、B/T/query/truthは対応|
|same_release_mia|固定Sに対するMIA。観測的gameの役割・metric・順序付きqueryを明示|
|learning_transfer|登録した学習転移の予測課題、入力とlearnerの情報/計算条件|
|selected_baseline|同一corpus内のselected対baseline。固定Sと登録した選択条件に条件付ける|
|other_corpus|別corpusへのwithout-target-tuning宣言。元corpusでの選択差と別question|
|downstream_utility|下流予測のtarget/X/role/unitと、固定S又は生成過程の比較|

`question_signature` は `kind`, `comparison_type`, `corpus_scope`, `game_signature`,
`metric`, `target`, `known_columns` のみです。comparison_typeは
`fixed_release/generator_process`、corpus_scopeは
`within_corpus/other_corpus_without_target_tuning`です。
other_corpus kindだけが後者を使います。same_release_mia/selected_baselineは固定releaseです。
aia_inclusionはgenerator_processかつ介入gameを要求します。
同じquestion_idへ異なるsemantic signatureを併合しません。
game_idの改名は別人口や独立観測を作らず、signatureのsemantic hashからだけ除きます。
登録したbatch hashには元の全宣言bytesが残ります。

v2 `GameSignature.from_dict` と `compare_game_signature` がgame比較の正本です。
metric descriptorは `semantic_id`, `direction`, `role`, `unit` の閉じた辞書で、
directionは `maximize/minimize`。各armと質問のdescriptorは完全一致が必要です。
game.metricはsemantic_id、game.query_columnsはordered known_columnsと一致させます。
target名とKの列名は非空の文字列で、列順も比較します。
このAPIはdescriptor間の一致を検査し、metric実装の式やdirectionの正しさを
新たに認定するregistryではありません。観測値を渡すadapterが実producerの定義へ束縛します。

### 封筒と比較field

封筒の全fieldは `schema_version`, `study_contract_schema_version`,
`study_report_schema_version`, `contract_id`, `batch_id`, `phase`,
`registered_contract_sha256`, `opening_ref`, `derived_exploratory_from`,
`comparisons`, `catalog`です。phaseは `registered/opened`。
comparisonsは空にできず、comparison_idとcatalog.entry_idは各名前空間内で唯一です。

各comparisonは `comparison_id`, `question_id`, `analysis_role`, `question_signature`,
`arms`, `baseline_arm_id`, `weights`, `delta`, `multiplicity`, `population`, `missing`,
`axis_dispositions`, `scope`, `unknown_reasons`を全て持ちます。
analysis_roleは `primary/exploratory`、scopeは明示的な非空説明です。
全辞書は閉じたfield集合、JSON配列はlist、数値は有限plain JSONです。
numberへのbool混入、未知field、重複ID、循環Python containerを拒否します。

armsは二つ以上で、各armは `arm_id`, `game_signature`, `metric`, `target`,
`known_columns`, `query_binding`, `bindings`です。
query_bindingは `ordered_query_sha256`, `truth_binding_sha256`, `unknown_reasons`。
hashは完全SHA256又はnullで、nullのfieldだけに非空理由を要求します。
同じ集合という説明だけでquery順を対応させず、既知のquery/truth digestが異なるpairは拒否します。
二つのnullから同一性を推測しません。

bindingsとaxis_dispositionsには、次の七軸を全て宣言します。

1. release
2. training_source
3. background_source
4. evaluation_source
5. information_budget
6. compute_budget
7. publication_quantity

bindingは `{state,value,reason}`。state=knownの最初の四軸はSHA256、後の三軸は
非空の有限plain JSON辞書で、reasonはnullです。後者は情報・計算・rows/bytes等の
実際の宣言内容を保持する枠であり、このvalidatorが予算の実使用や公開量を観測しません。
state=unknown/not_applicableではvalue=null、reasonは非空です。
予算辞書も評価者が管理するmetadataであり、任意の内容から権限や真正性を認定しません。

axis_dispositionは `{mode,reason}`、reasonは非空です。
固定releaseではreleaseのmode=equalを要求し、既知Sの相違を拒否します。
生成過程のreleaseはintentional_treatmentで、Sの差を保持します。
通常のgenerator_processではD/B/Tをequalにし、異なるTの暗黙の対応比較を拒否します。
AIA包含介入だけはtraining_sourceもintentional_treatmentとしてDの処置を登録します。
evaluation_sourceとBは対応し、標的/介入/ドナー等のgame宣言は同じです。
固定Sのtraining/background差や情報/計算/公開量差はexplicit_contrastで明示できます。
training_sourceのnot_applicableは固定Sで全armが理由付きnullを宣言する場合に限ります。
他の不明値はunknownとして保持します。

explicit_contrast又はintentional_treatmentは条件付きの対比として扱い、
equal_information_rankingはfalseです。未知の必須bindingがあればpaired点推定も未確立です。
明示した異予算の結果を同情報の単一順位へ変換する処理はありません。

### baseline、重み、実用差、人口、欠測とfamily

primaryはbaseline_arm_id、weights、delta、multiplicity、populationを全て指定します。
baselineは実在armです。weightsは `arm_coefficients`, `within_population`,
`across_populations`。全armの係数を宣言し、baseline=-1、他係数は有限非負で総和1を
rtol=0/atol=1e-12で検査します。除算正規化せず、重み0のarmも宣言とidentity検査に残します。
人口内/外の集計policyは非空の宣言文字列を保存し、このAPIは値を集計しません。
S02の人口内→外側paired差の計算は別adapterの責任です。

deltaは `{value,unit}`。valueは有限非負でbool不可、unitはmetric.unitと一致します。
0は明示した実用差0で、未指定値の代用品ではありません。
multiplicityは `{family_id,scope,method,unknown_reason}`。
scopeは同familyに属する全comparison_idの閉じた非空集合を宣言します。
methodは非空説明又はnull+理由です。区間法未決でもscopeを残し、
個別CIを全体の同時被覆へ昇格しません。

populationは `{unit,planned_ids,independence_evidence_ref,unknown_reasons}`。
unitは `population/source_component/corpus_partition`。
planned_idsは非空unique ID配列又はnull+理由です。証拠参照もnull+理由を許し、
既知参照は既存の `{run_id,artifact:{path,sha256,bytes}}` metadata形式です。
このAPIは参照先を開かず、ID、seed、hashから実人口独立性を認定しません。
一人口や未確立独立性へ人口CIを作る機能はありません。

missingは `{policy,paired_auxiliary,scope_change_reason}`。
policyはretain_planned_missing_nullです。全登録arm/cellの欠測を0に補完しません。
paired_auxiliaryはnone又はall_arm_common_complete_pairs。
後者には推定対象の変更理由を明示し、補助viewを全登録結果の代用にしません。

exploratoryはbaseline_arm_id/weights/delta/multiplicity/populationのwhole-nullを、
対応するcomparison.unknown_reasons付きで保持できます。
baseline/weights/population未取得ならpaired点推定を許可しません。
baseline不明の既知係数は、符号からbaselineを推測せず、そのまま未推定で保存します。
delta/familyが未取得の探索的点記述はscopeと理由を残し、支持や同時推論を認定しません。

### 開封前hashと派生探索

`comparison_contract_hash(payload)` は既存artifacts.json_bytesの正規JSON framingで、
`schema_version`, `study_contract_schema_version`, `study_report_schema_version`,
`contract_id`, `batch_id`, `derived_exploratory_from`, `comparisons`だけをSHA256へ結びます。
phase/opening_ref/registered_contract_sha256/catalogはprojectionから除きます。
呼出側が開封前に計算し、registered_contract_sha256へ明示します。
validatorは毎回その一致を確認します。hash helperは比較可否の第二実装ではありません。

openedにはA05のEventRef `{event_id,sha256}`をopening_refへ指定します。
registeredではopening_ref=nullです。EventRefの構造検査だけを再利用し、writerや履歴を読みません。
previousには評価者が保持する前版の比較封筒を明示します。
前版registeredからopenedへ進む場合も、同じcontract/batch IDと登録済みhashを要求し、
開封への遷移で内容を変更してhashを付け直すことは拒否します。
前版openedと同じbatchでは全登録比較/hash/contract ID/opening_refを保持し、phaseを戻せません。
内容を変えるときは新contract IDと新batch ID、正しい親の
`derived_exploratory_from={contract_id,batch_id,contract_sha256}`を要求し、
新たな比較を全てexploratoryとして保存します。
derived_exploratory_fromがある宣言はprevious未指定でもprimaryへ昇格しません。

catalogは `{entry_id,description,deferral_reason,next_condition}`の配列で、
将来の研究機構を実理由と次条件付きで保持します。個数の上限はありません。
開いたbatchの比較を変えず、新viewでcatalogの追加や理由の更新ができます。
以前のentry IDは保持し、元sidecarのbytesは不変です。
評価batchの入力/仮説の固定を、将来の研究catalogの固定へ拡張しません。

自己申告hash、phase、opening IDは、実際の開封時刻・閲覧者・権限の証明ではありません。
previous又は登録hashを評価者が独立に保持しなければ、履歴全体を差し替える主体を識別できません。
A05のmachine/self_report/unknown、宣言と実bytes照合の区別も維持します。

### 返値と後続adapter

返値は `contract`, `contract_sha256`, `assessments`のみです。
contractは入力のdeep copyで、元metadataを正規化・補完しません。
各assessmentはcomparison_id/question_id/question_signature_sha256/
point_estimation_allowed/descriptive_point_status/game_comparisons/
equal_information_ranking/independent_inference_status/population_interval/
reason_codes/unknown_fieldsです。reasonとunknown pathはsorted uniqueです。
independent_inference_statusは常にnot_establishedで、構造受理から科学的支持を出しません。
point_estimation_allowedも、宣言上のpaired identityが整うことを示すだけで実行許可ではありません。
未知理由、条件付きscope、欠測と未実施をそのまま後続へ渡します。

game_comparisonsには全armのA02 compare_game_signature結果をそのまま保存します。
独立cluster単位が未知なら原comparable=falseとunknown理由をtrueへ変更しません。
score/query/role/truth/source等の必要な既知条件が一致し、欠落がその独立cluster根拠だけなら、
別のdescriptive_point_status=eligible_from_declared_bindingsとして同一対象の記述的点対比を
区別します。不明query、既知semantic差、方向差等をこの経路で許可しません。
population_intervalは常にnullで、独立推論は未確立です。
primaryの人口単位・baseline・δ・同時scopeの必須宣言も維持します。

不正field、既知のpaired identity不一致、開封後の同batch変更等は
ComparisonValidationError(ValueError)で拒否し、reason_codeとfieldを保持します。
S02 utility_comparisonは共有primitiveを一度呼び、選んだcomparison_idのassessmentを保存し、
point_estimation_allowed=falseでnumeric effectを作りません。
人口内平均/外側paired集計、source共有成分、有限値/支持/実sealの検証は各adapterに残します。
run/change/corpus viewも同じprimitiveを参照し、比較可否を別のvalidatorへ複製しません。

原典はA06-W01全文、A01/A02/A05の現契約、S02-W01、WP-comparative_design-01です。
本追加は攻撃/生成methodを接続せず、実装・設定・import closure・lock・独自specの
新hashへsource reviewを結びます。有限metadata fixtureはinterface/lifecycleの検証であり、
人口独立性、因果性、攻撃性能、clinical utility又は形式的privacy保証を実証しません。
