# Privacy/utility比較の推定対象（S02-W01）

Zoo独自の文書仕様 `zoo-privacy-utility-comparison-paper-v1`。原S02-W01の全3steps・2受入・静的validation、
compatibility/audit/risksを保持する。既存計算の欠陥認定や新metric/validator/controllerの実装ではない。
全実測値はnull/未実施で、文書受理をmethod接続・科学的支持・権利・独立性の承認にしない。

機械可読正本はrepository rootから
`manifests/pwscup2026/zoo_protocols_20261018/s02_privacy_utility_comparison.json`。
standaloneで読めるよう本書末尾へ同じraw JSONをそのまま埋め込む。
元agent-planの`pwscup/shadow-zoo/examples/privacy_utility_comparison.json`はこのsidecarへの明示requirement aliasである。
ROOTが承認した先行S01-W01のlayout方式に合わせる。原計画は修正可能なagent decisionであり、科学的受入や必須fieldは削らない。
現release_auditはexamples JSONを実runnerへ検査するので、未実装paper schemaをそこへ置いて実行可能と偽らない。
auditor/runner/provenance guardは変更しない。将来のS02-W02等のruntime exampleは別版・別artifactとして監査する。

## 二つのcomparison_type

| type | 固定する対象と処置 | 推定対象・不適合 |
|---|---|---|
| fixed_release | 同じ公開Sの実bytes/公開履歴、同じ順序付きquery。B/game/prior/metadata/許可label/校正/FPR/開発予算は固定又は明示差分 | 固定Sに条件付けた攻撃/情報policyの対比。S又はquery順が違えばこの比較を拒否 |
| generator_process | D/B/T、生成器設定、総公開量、learner/tuning、生成器既知/未知attack、人口内fit/sampleを登録。Sの違いは処置 | 登録した生成過程の対比。生成器ごと違うTを黙認しない。Sが違うことだけで拒否しない |

固定SでもB、metadata、生成器知識、label、再適応予算が違えば情報/計算条件の対比であり、同情報のattack順位とはしない。
全軸にinvariant/intentional treatment/explicit contrast/unknown+理由を付ける。
S/queryはfixed_releaseの必須一致。game/metric role/unit/directionが違う結果は同じpaired-effect panelへ混ぜず、別questionとして記録する。
priorや抽出lawの差は率の重みとgameを変える。変更を隠して攻撃再適応の改善を生成器の防御効果へ帰属しない。
権限差・総公開量差・再適応予算差が空欄のまま比較結果を表示できない。
unknownはその理由・不足資料・次条件を登録できるが、結果や公平性を推測で埋めない。

processのpaired比較では同じ登録Tの対象query/順序/採点truth/metricを各armに対応づける。
異なるcohortを意図する研究は別estimand/panelへ分け、coverageや移送条件を表示する。
片方が失敗したためにTを取り替えたり、結果の出たarmだけで母対象を変更しない。
原S02-W02の人口内平均→人口対応差の集計は後続所有であり、この文書は集計コードや区間を追加しない。

## 比較対象のslotと符号

| slot | 分母・意味・良い方向 | 混同しない対象 |
|---|---|---|
| prediction utility | 明示target/X/予測時点/arm/独立Tのloss、metric別unit/direction | AIA nonmember誤差、臨床便益、DP |
| clinical utility | 実domainのendpoint/horizon/介入/便益害/打切り/施設Tと採用原式が必要 | accuracy、time属性MAE、fidelity |
| privacy game | row/person/groupの所属・介入・prior・可視情報・採点unit・校正・支持を明示 | 表示名privacyだけで統一した保証 |
| absolute AIA loss | 同じtargetのmember/nonmember/rare等role別L。小さい方が予測良好 | 公開Sの増分、個人包含効果、一般utility |
| exposure increment | 同じquery/target/contextでB-only対B+S。lossならL_B−L_BS、hitならH_BS−H_B | その人物を学習に入れた効果 |
| causal inclusion contrast | 明示P/Q、target/donor、D0/D1、B/query、fit/sample coupling。lossはL_minus−L_plus、hitはH_plus−H_minus | 通常のmember/nonmember誤差差、B-only差、DP証明 |

正のgainは宣言した予測gameで攻撃者の予測が改善した向きであり、privacyが良くなった意味ではない。
絶対loss、背景支配の高accuracy、公開による予測増分と包含差を別欄に保つ。
異なるtarget/role/unit/gameの値をrawで加算したprivacy/utility総合順位は作らない。
形式DPのepsilon/deltaは証明・会計・隣接性/機構/RNG仮定がある別slotであり、経験的失敗や低AUROCから補完しない。

現MIAのAUROCはP(score_member>score_nonmember)+0.5P(tie)、TPRはTP/member支持、FPRはFP/nonmember支持。
高いscoreをmember寄りとする宣言、閾値の向き、record/groupの分母を明記する。
group mean/max scoreやrow lossの等group平均を等record平均へ戻さない。group RMSEも群別RMSEの平均とは限らない。
現旧AIAreportの`paired_loss_minus_baseline`はL_method−L_baselineで、上記の正改善gainと符号が逆である。
field名のまま保存し、比較adapterが意味/符号の変換を宣言する。選択world AUROCという学習objectiveも確認性能ではない。
人工参照はL_B=2/L_BS=1ならexposure gain1、L_minus=3/L_plus=2ならinclusion gain1、
method loss2/baseline3なら旧field−1に対して正改善gain1。いずれも仮の損失単位で、実験や臨床値ではない。

`utility_study.md` とそのsidecarの用途ID/arm/主loss/固定class/支持policyを参照する。
既存release_studyの下流controlはB由来encodeとridge/logisticの点予測で、全臨床/soft用途を実装しているわけではない。
S01-W03は文書設計QAだけが受理され、原workの実domain定義/原典条件/第三者domain review/数値例照合は未完了。
新clinical profileやweightsを本書で選ばず、clinical slotはnull/pending_domain_spec又はpending_reference。
それは一般utilityや新機構の研究を待たせる条件ではない。

## 入力権限・identity・来歴

攻撃者には宣言S/history、許可B、順序付きqueryの可視列、公開metadata、許可された開発label/生成器知識だけを渡す。
確認truth、私有人口/family/source ID、donor roster/対台帳、未宣言D/保存stateは渡さない。
評価者がそれらを持てることをattack featureへ流用する許可としない。
target modelもarmで許されたfit/preprocessing/validationとT.Xだけを使う。T.truthや予測時点より後の値は選択/fitへ使わない。
同じschema/列名は同じ利用可能時刻・意味・権利の証拠ではない。

比較票はoperatorが許可したrun/rootのartifact参照、path/SHA256/bytes、source lineage、ordered query/target/truth binding、
ゲーム署名、pair IDと介入、予測seal/閾値seal、開封記録を持つ。declared hashやIDだけで権限/患者同一性/独立性を認証しない。
pair IDが同じでも元source/target/donor/順序/couplingが不一致なら該当paired比較を拒否する。
私有row/source対応graphは評価者側へ残し、公開比較には承認された集約/hash/理由だけを出す。
宣言metadataの妥当性、実bytes照合、科学的同一条件は別の検査である。

## 公開量・反復と人口

行数固定、bytes固定、両方を明示した制約は別estimand。
serialization/encoding/compression、公開列・精度・metadata、過去release履歴まで総量へ含む範囲を宣言し、
行数だけ同じならbytesも同じ、圧縮fileが同じなら情報内容も同じ、とはしない。
fit数、sample回数、生成件数、unique original record数、公開履歴、開発label数/人口数、wall-time/RSS等の実costは別項目。
計測していないcost/差分はnull+理由。論理eventと今回physical実行を混同しない。

人口/実source成分→draw/split→fit→sample/history→query/person/groupの階層を記す。
同一sourceの再分割はcorpus条件付きであり、宣言population、split名、seedや生成行数を実人口nへ加算しない。
人口間で元sourceを共有する場合は、共有graphの連結成分を適切な外側clusterへ渡すか、独立性未確認として人口間intervalをnullにする。
IDの異なり、同じfamily名の異なり、同じ患者の複数rowを独立性の実証へ変換しない。
点推定読取の適格性と独立人口推論の適格性は別status。人口1で人口間区間を出したことにしない。

## 校正・確認・支持

scoreの向き/scale/集約、target FPR、経験分位点/tie rule、非member校正sourceのrole/unique支持、
global/family/transfer政策、閾値と予測sealを固定する。現generalizationのhigher/strict >は既存の参照規則であり、
この文書が新controllerや別calibration法を実装するものではない。
目標FPRは校正入力で、移送先母FPRの上限を確立した数値ではない。
calibration、確認のFP/nonmember分母・TP/member分母、rare支持/適格positive、延べqueryとunique record、人口/clusterを別に保持する。
known denominator0は0を残しrate/intervalはnull+insufficient_support。unknown denominatorはnull+取得不足理由。
N>0の観測FP0は経験率0であり、母FPR0の証明ではない。
原metricが定義する+∞（現AIA raw loglossのtruth確率0等）は、typed resultで有限値/定義済infinity/未定義を分ける。
JSONの非標準Infinityを使わず、metric policyとtagを保存する。utilityのclip済logloss、AIA raw logloss、numeric failureを同じ値へ置換しない。

fit/selection/calibration/confirmationを分け、全予測seal→校正/閾値seal→確認truth開封→scoreの順序を対象workflowに束縛する。
確認labelでthreshold、attack、source集合、metric、下流learnerを更新しない。
確認後の変更は親plan/開封記録付き新derived-exploratory IDと新確認条件へ残し、元結果/receiptは変えない。
family-known監査とfamily-unknown移送、固定校正条件付きCIと再校正を含むCI、binomial支持と人口clusterは別scope。
どの区間も実source/観測unit/独立性の仮定を対応する数値単位で監査してから使う。

## 静的受入と未実施表示

全planned arm/query/source rosterとobserved subsetを保つ。失敗run、未実装、未取得、支持不足、invalid comparisonを
理由/次条件付きで残し、numeric0へ置き換えない。全方式共通query/corpusの補助viewにはその集合とcoverage分母を表示し、
全登録結果と併記する。成功したsubsetだけを元計画全体の値へ昇格させない。

末尾JSONの5paper examplesと12static casesは有限の紙上受入で、runtime validatorが既に拒否した実行結果ではない。
S/query順の不一致拒否、processで異なるTの暗黙比較拒否、budget空欄で表示不可、seed/population混同、
未知/未完了/支持0/clinical/DPの非同値を原受入へ照合する。
原packageの人口p0差[0,2]→平均1、p1差[4]→平均4、等人口平均2.5という紙上例も、
反復3を独立人口n3としないための参照である。集計・CI実装は後続S02-W02の受入/監査に残す。
実データhash、値、しきい値、人口証拠、source closureは現例ではnull+理由で、実行時にROOTが実資料へlate bindする。
clinical値を埋めたり元S01-W03を完了にする用途ではない。

## 由来、監査、互換と後続所有

原典はZooのS02-W01全文、WP-comparative_design-01、S01用途原spec、現game/claim/metric/calibration契約である。
無関係な論文を本仕様の起源に付けない。実fileの版/hash、reviewed symbols、許可input、式/符号/単位/role、
全具体settingとsource closureを私有reviewへ束縛する。共有sourceの未関連機構を本単位で承認しない。
現B01inference仕様（親ワークスペース資料、未同梱: `../../../docs/pwscup2026/protocols/zoo_inference_20261018.md`）のidentity DAG/来歴と、
[game signature](game_signatures.md)、[PairSpec](aia_pairing.md)、[metric定義](metric_definitions.md)、
[校正契約](calibration_contract.md)、[claim/evidence](study_contracts.md)、[status](metric_status.md)を参照する。
B01の宣言source graphや構造検査は実人口独立性の認定ではなく、S02の比較engineが接続済みという意味でもない。
各接続methodは原著/原実装又は明示独自spec、params、preprocess、fit/sample/predict/calibrate/score、scale/ties/NA/fallback、
lock/backendとmaterial differencesを持つ票を必要とする。静的未解決の数値/backend/lifecycle/interfaceは動的監査後に接続する。
本単位audit.required=falseは文書区分であり、後続featureの監査を免除しない。

比較可否の正本は将来のstudy_contract.py::validate_comparisons、人口内集約adapterはS02-W02のutility_comparison、
verified/redacted readerや変更planner/corpus viewは原package各ownerに残す。同名の第二validatorを文書作業で作らない。
現v1 game/guard/metric/通常返値を維持し、release_study.run/validate_config/_downstream、release-study CLI、
generalization-v1の厳格fieldを変更しない。凍結run/checkpoint/receiptを変換せず、変更sourceを旧anchorに当てず元snapshotから再開する。
新schema/derived artifactは明示版・新runだけ。研究catalogは追加可能で数量上限なし。
開いた評価batchの入力/仮説を固定し、各未評価機構の実理由と次条件を見える形で残す。

## 機械可読paper contract（正本と同bytes）

<!-- s02-paper-protocol: {"kind":"non_executable_paper_protocol","repository_path":"manifests/pwscup2026/zoo_protocols_20261018/s02_privacy_utility_comparison.json","sha256":"c3c36c35f451a2ddbaee660c798d152d17456f273b1561c7ec598015e91f8616","bytes":19552,"runtime_example":false} -->
```json
{
  "schema_version": "zoo-privacy-utility-comparison-paper-v1",
  "origin": "Zoo-original S02-W01 comparison protocol; not a published-paper reproduction or runtime validator",
  "execution": {"executable": false, "method_connection_approved": false, "scientific_execution_performed": false, "future_owner": "S02-W02 and original workflow integration units"},
  "layout": {
    "original_example_target": "pwscup/shadow-zoo/examples/privacy_utility_comparison.json",
    "actual_machine_sidecar": "manifests/pwscup2026/zoo_protocols_20261018/s02_privacy_utility_comparison.json",
    "standalone_document": "pwscup/shadow-zoo/docs/privacy_utility_comparison.md",
    "alias_authority": "ROOT authorized revisable prior-agent-plan layout successor following accepted S01-W01 layout; original scientific fields and acceptance retained",
    "reason": "Current release_audit sends unrecognized examples schema to executable runner validation. This paper contract is unimplemented; keep it outside the runtime examples namespace without weakening that guard.",
    "future_runtime_example": "Separate versioned artifact after corresponding workflow implementation and setting audits; this sidecar is not made executable by relocation"
  },
  "actual_bindings": {"ROOT_source_closure": null, "dataset_artifacts": null, "release_bytes": null, "ordered_query": null, "truth_binding": null, "run_anchor": null, "population_evidence": null, "reason": "No empirical run/data/owner permissions are supplied. Each actual binding requires exact authorized artifact references before execution."},
  "required_manifest_fields": {
    "comparison_id": "nonempty versioned ID; a new ID does not create a new independent observation",
    "comparison_type": "fixed_release or generator_process",
    "question_signature": "question/estimand/game/role/unit/metric semantic ID+revision/direction/target/X/query unit/weighting; all explicit",
    "registration": "primary or derived_exploratory_from; preopening plan hash, batch ID, opening history and selection/confirmation roles",
    "identity_and_custody": "authorized root/run artifact references with SHA256+bytes, ordered query binding and truth binding; source graph/private linkage stays evaluator-side",
    "arms": "all registered arms, all axes including rights, source sets, total publication and adaptation budgets; no silent omission",
    "axis_dispositions": "each axis invariant, intentional treatment, explicit information/budget contrast, or unknown with reason and next condition",
    "quantity_constraint": "rows_fixed, bytes_fixed or explicit_joint_constraint; record actual rows/bytes/columns/history per arm and do not call these interchangeable",
    "population_and_repeats": "population/draw/source graph, split and independent unit, fit/sample/query IDs and coupling; seed count is not population support",
    "calibration": "permitted nonmember source, target FPR, score direction/tie/quantile policy, threshold seal, support and scope; unknown means not evaluated",
    "selection_and_confirmation": "development/selection/tuning labels and budgets, confirmation barrier, no confirmation-dependent method/threshold replacement within primary analysis",
    "coverage_and_failures": "planned roster, observed subset, every missing/failed/unsupported cell reason, common-target auxiliary view and full registered results",
    "results": "value/status/support/denominators/interval scope; null unknown or undefined, measured zero only as actual zero with support",
    "audit_and_compatibility": "original source/spec+code hashes, all setting params/roles/formulas/units/ties/fallback/backend review; preserve v1 APIs/frozen bytes"
  },
  "comparison_types": {
    "fixed_release": {
      "estimand": "Attack or declared information-policy contrast conditional on the exact same disclosed S and exact same ordered query set, within a registered game and source context",
      "strict_invariants": ["S raw bytes and disclosure-history binding", "ordered query IDs and query-source binding"],
      "axes_fixed_or_explicit_difference": ["B bytes/source/query overlap", "game signature and membership/intervention unit", "membership prior or conditional sampling rule", "public metadata and generator knowledge", "permitted development labels and feature inputs", "calibration source/method/targetFPR", "attack fit/selection/re-adaptation budget", "preprocessing fit scope and score output scale"],
      "disposition": "S or ordered-query mismatch rejects fixed_release comparison. Game/metric/role/unit mismatch prevents the same paired-effect panel. Other declared differences may form an information/budget contrast with exact attribution limits; never silently call them isolated attack superiority or defense effect."
    },
    "generator_process": {
      "estimand": "Declared generator/configuration/publication process contrast across population draws, with generator fit/sample variation nested inside each population and common registered evaluation T",
      "axes": ["D/B/T identities and permitted rights", "generator configuration/version/fit inputs/RNG lifecycle", "total publication rows/bytes/columns/history", "downstream learner/preprocessing/tuning budget", "known-generator vs unknown-generator attack knowledge and adaptation", "population/fit/sample/query coupling and source-sharing graph"],
      "same_S_required": false,
      "common_T_required_for_paired_contrast": true,
      "different_T_disposition": "Never silently compare different per-generator T as one paired generator effect. Explicitly register different-cohort panels/estimands or a new common-T analysis; preserve failure/coverage and do not impute alignment.",
      "aggregation_order": "Within population: declared query/fit/sample aggregation first. Then population-paired contrasts and only justified independent outer clusters. Source-sharing connected components or independent-support-unknown status precede any population interval."
    }
  },
  "input_rights": {
    "attacker": ["declared disclosed S/history", "permitted B", "visible query columns in registered order", "declared public metadata", "explicitly permitted development labels and generator knowledge"],
    "attacker_hidden": ["confirmation membership/target truth", "private population/family/source IDs", "private donor roster and pair ledger", "undeclared original D or saved private generator state"],
    "evaluator": ["authorized full truth and role binding", "private source-sharing/target/donor/pair evidence", "prediction and threshold seals", "planned/observed support and failure receipts"],
    "target_model": "Declared task-specific X only, fit on the arm's permitted training/development input; no T truth or future outcome columns in features",
    "custody": "Names/hashes establish byte identity only. Operator-authorized roots, permissions, role/time/owner records and source lineage are separate evidence. Do not expose evaluator-private IDs through comparison features."
  },
  "estimand_slots": [
    {"slot": "prediction_utility", "meaning": "Declared downstream target/X/loss on common T under S-only/B+S/real-train/B reference rights", "direction": "metric-specific", "not_equivalent_to": ["AIA nonmember error", "clinical benefit", "privacy guarantee"]},
    {"slot": "clinical_utility", "meaning": "Owner-confirmed endpoint/horizon/timing/action/benefit-harm weights and selected original metric", "status": "pending_domain_spec", "value": null, "reason": "Original S01-W03 incomplete: actual domain inputs, source conditions and domain/numerical validation not supplied", "not_equivalent_to": ["accuracy", "time attribute MAE", "fidelity"]},
    {"slot": "privacy_game", "meaning": "Registered row/person/group membership or other declared game with score/prior/intervention/aggregation/threshold/support", "direction": "metric-specific", "not_equivalent_to": ["formal DP", "clinical benefit", "causal inclusion unless designed"]},
    {"slot": "absolute_AIA_loss", "meaning": "L on declared member/nonmember/rare role under actual visible inputs; target and unit explicit", "direction": "minimize", "not_equivalent_to": ["exposure increment", "causal inclusion effect", "general utility"]},
    {"slot": "exposure_increment", "meaning": "Same query/target/role and coupled context, compare B-only vs B+S; loss gain L_B-L_BS, hit gain H_BS-H_B", "direction": "positive means improved attacker prediction", "not_equivalent_to": ["including this person changed output", "DP lower bound"]},
    {"slot": "causal_inclusion_contrast", "meaning": "Explicit target/donor paired inclusion game P/Q with D0/D1, B/query/fit/sample coupling and selected donor law; loss gain L_minus-L_plus or hit gain H_plus-H_minus", "direction": "positive means target inclusion improved the declared prediction", "not_equivalent_to": ["ordinary member/nonmember loss gap", "B-only exposure increment", "formal DP"]}
  ],
  "calibration_and_support": {
    "fixed_legacy_reference": "Current generalization uses higher empirical quantile and strict score>threshold, per-arm thresholds with global/family pool depending on declared audit/transfer mode. This is context, not a new calibration implementation.",
    "target_FPR_is_not_population_bound": true,
    "required_support": ["calibration nonmember total and unique records", "confirmation FP/nonmember and TP/member denominators", "rare subgroup support and positive/negative eligibility", "query/person/population/source-component counts separately", "fit/sample multiplicity without independent population inflation"],
    "zero_support": "Retain known denominator0; rate/value and unsupported interval null with reason. Unknown support is null with a different acquisition reason. Zero FP with positive N is empirical zero, not proof of zero population rate.",
    "threshold_change": "Any score/scale/aggregation/threshold recalibration uses declared development/calibration sources, new parent-linked plan if analysis changes; confirmation labels never select primary thresholds",
    "interval_scope": "Release-conditional binomial, fixed-calibration population summaries, calibration-resampling or clinical cluster intervals are different scopes; select an audited method with actual independence assumptions before calculation",
    "defined_infinity": "Metric-defined positive infinity, such as AIA raw logloss at truth probability0, retains a typed tag and policy. Do not serialize nonstandard JSON Infinity or coerce it to zero, null-missing, numeric failure or utility-clipped loss."
  },
  "population_and_quantity": {
    "same_corpus_resplit": "corpus_conditional; declared population IDs/seed changes do not certify independent real populations",
    "hierarchy": ["actual outer population/source component", "permitted corpus draw/split", "generator fit", "sample release/history", "ordered query/person/group"],
    "nested_repeats": "Generated rows, fit/sample seeds and repeated queries remain inner support, never added to independent population n",
    "shared_sources": "Preserve evaluator-side graph; actual source overlaps connect outer components or make independence unconfirmed; filenames and distinct row IDs alone are insufficient",
    "rows_fixed": "Match actual generated row count/publication history while recording bytes/columns/precision. It is not bytes-fixed.",
    "bytes_fixed": "Match declared serialization/compression/encoding/metadata/history bytes while recording rows/columns. It is not rows-fixed.",
    "unknown_quantity": "No equality claim or primary result when total publication or adaptation differences are left blank; retain not_evaluated reason."
  },
  "paper_examples": [
    {"id": "fixed.attack_only", "comparison_type": "fixed_release", "same_S": true, "same_ordered_query": true, "B": "same", "game_prior_metadata_labels": "same", "attack_budget": "explicit per-arm equal policy, actual cost not supplied", "quantity_constraint": "rows_fixed", "status": "not_evaluated", "value": null, "reason": "Hypothetical contract example; no data/source hashes or audited runtime supplied"},
    {"id": "fixed.information_contrast", "comparison_type": "fixed_release", "same_S": true, "same_ordered_query": true, "difference_table": {"generator_knowledge": ["known", "unknown"], "permitted_development_labels": "explicitly different rights and actual counts required"}, "claim_scope": "Information/adaptation contrast, not equal-information attack ranking or isolated generator defense", "status": "not_evaluated", "value": null, "reason": "Actual knowledge/label/fit budgets are unbound"},
    {"id": "process.common_T.rows", "comparison_type": "generator_process", "D_B_T": "same authorized sources within paired population", "S": "allowed to differ as treatment", "quantity_constraint": "rows_fixed", "learner_tuning": "declared same policy or explicit contrast", "fit_sample": "nested within population", "status": "not_evaluated", "value": null, "reason": "No actual source/population/quantity/learner/attack bindings"},
    {"id": "process.common_T.bytes", "comparison_type": "generator_process", "D_B_T": "same authorized sources within paired population", "S": "allowed to differ as treatment", "quantity_constraint": "bytes_fixed", "serialization": "must declare metadata/compression/encoding/history", "status": "not_evaluated", "value": null, "reason": "Separate estimand; actual bytes/rows/cost not supplied"},
    {"id": "corpus_resplit", "comparison_type": "generator_process", "same_original_source": true, "independence_scope": "corpus_conditional", "population_interval": null, "status": "independence_unconfirmed", "value": null, "reason": "No independent population evidence; seeds and split IDs do not supply it"}
  ],
  "static_contract_cases": [
    {"id": "reject.fixed_different_S", "mutation": {"comparison_type": "fixed_release", "same_S": false}, "expected": "reject_fixed_release_identity"},
    {"id": "reject.fixed_query_permuted", "mutation": {"comparison_type": "fixed_release", "same_query_set": true, "same_order": false}, "expected": "reject_ordered_query_identity"},
    {"id": "reject.process_hidden_T_difference", "mutation": {"comparison_type": "generator_process", "T_per_generator_differs": true, "difference_declared": false}, "expected": "reject_paired_cohort_mismatch"},
    {"id": "reject.blank_rights_budget", "mutation": {"permissions_difference": null, "total_publication_difference": null, "readaptation_budget_difference": null}, "expected": "no_comparison_result_display; retain_missing_fields_and_reasons"},
    {"id": "reject.metric_context", "mutation": {"role_or_unit_or_direction_or_game_differs": true}, "expected": "reject_same_paired_effect_panel; distinct_questions_possible"},
    {"id": "accept.process_different_S", "mutation": {"comparison_type": "generator_process", "same_S": false, "same_T_and_other_required_bindings": true}, "expected": "design_permitted_as_generator_treatment; no_runtime_or_scientific_approval"},
    {"id": "accept.explicit_information_difference", "mutation": {"same_S_query": true, "knowledge_and_label_difference_disclosed": true}, "expected": "information_contrast_only_with_actual_budget_records; not_equal_information_rank"},
    {"id": "not_independent.seeds", "mutation": {"same_corpus": true, "more_seeds": true}, "expected": "population_n_unchanged; corpus_conditional"},
    {"id": "not_zero.unfinished", "mutation": {"planned_cell": true, "completed": false}, "expected": "value_null_reason_not_evaluated; preserve_roster"},
    {"id": "not_zero.denominator", "mutation": {"known_denominator": 0}, "expected": "denominator0_retained_rate_null_insufficient_support"},
    {"id": "not_clinical.accuracy", "mutation": {"accuracy_known": true, "clinical_domain_approved": false}, "expected": "clinical_value_null_pending_domain_spec; no_originalS01W03_completion"},
    {"id": "not_DP.empirical", "mutation": {"empirical_attack_did_not_succeed": true}, "expected": "no_formal_DP_or_MIA_impossibility_claim"}
  ],
  "handwritten_reference_cases": [
    {"id": "exposure_sign", "inputs": {"L_B": 2, "L_BS": 1}, "expected": "gain1 in hypothetical loss units; no empirical observation"},
    {"id": "inclusion_sign", "inputs": {"L_minus": 3, "L_plus": 2}, "expected": "gain1, a different intervention/estimand from exposure"},
    {"id": "legacy_opposite_sign", "inputs": {"L_method": 2, "L_baseline": 3}, "expected": "legacy paired_loss_minus_baseline=-1; explicit positive-improvement adapter gain=1"},
    {"id": "nested_population_mean", "inputs": {"p0_differences": [0, 2], "p1_differences": [4]}, "expected": "inner means1,4; equal-population mean2.5; population support2 not3; no aggregation implementation"}
  ],
  "coverage_and_results": {
    "planned_roster_required": true, "observed_subset_required": true,
    "states": ["not_evaluated", "pending_reference", "pending_domain_spec", "failed_implementation", "invalid_comparison", "insufficient_support", "independence_unconfirmed", "defined_infinity", "observed"],
    "result_template": {"value": null, "status": "not_evaluated", "numerator": null, "denominator": null, "unique_support": null, "population_support": null, "interval": null, "interval_scope": null, "reason": "No observed run", "next_condition": "Bind actual source/roles/custody/complete settings and perform separately audited execution"},
    "display": "Report all planned arms/cells, including failures and missingness; common-query/common-corpus auxiliary view is separate with coverage denominators, never substitutes for full registered results",
    "adaptation_after_confirmation": "New derived exploratory ID/parent plan and new confirmation conditions; preserve old choices/openings/results"
  },
  "future_audit_record": {"origin": "paper/original author code or explicit Zoo-original specification", "required": ["URLs/revision/bytes/hash", "actual implementation and dependency lock/helper closure", "all concrete setting parameters", "reviewed symbols", "input rights and preprocessing fit sources", "formulas/denominators/signs/units/output scale", "fit/sample/predict/calibrate/score roles", "ties/missing/fallback", "material differences", "unresolved backend/numerical/lifecycle/interface evidence", "source-bound static review and necessary independent dynamic audits"], "this_unit_audit_required": false, "this_unit_scope": "documentation only; no setting connection approved"},
  "compatibility": {"legacy_apis_unchanged": ["release_study.run", "release_study.validate_config", "release_study._downstream", "release-study CLI", "generalization-v1 strict fields and returns"], "frozen_run_checkpoint_receipt_bytes_preserved": true, "changed_source_old_anchor": "reject mismatch; resume original snapshot", "new_schema_new_run_only": true, "old_artifact_conversion": false},
  "catalog": {"numerical_ceiling": null, "new_methods_wait_for_old_performance_failure": false, "batch": "Freeze opened evaluation hypotheses/inputs only; each unevaluated method records actual reason and next execution condition"},
  "claim_limits": ["A protocol/template is not a runtime validator or empirical result", "Hashes/IDs do not authenticate permission, independence, domain meaning or causal assumptions", "No clinical metric, model, new attack or aggregation implementation is added", "Original S01-W03 remains incomplete and its unresolved clinical task does not delay generic utility", "Formal epsilon/delta require their own proof/accounting and mechanism assumptions"]
}
```
