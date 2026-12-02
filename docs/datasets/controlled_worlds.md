# Controlled worlds: P1–P4 事前protocol v1

この文書は受入済みの四つの固有lawを、入力権限・対照・予測・反証・独立単位へ固定する紙上仕様である。world生成、method fit、近傍予測、serialization、数値fixture、性能評価は実行していない。新adapterの接続はQ03-W02、入力/数値監査はQ03-W03以降の別作業である。負の結果や精度を満たす不確定結果でも、仕様の完成とは両立する。

## 配置と原pathの対応

原examples/controlled_worlds_protocol.jsonは、この紙上機械仕様の論理aliasとして保持する。実体はworkspaceのmanifests/pwscup2026/zoo_protocols_20261018/q03_controlled_worlds_protocol.jsonであり、下のJSONへ全byteを埋め込む。既存auditorは未知examples schemaをrunner configへ送るため、schema名の偽装やallowlist追加をしない。この配置は新runtime入力の許可ではない。source bundleの文書は単独で仕様を読める。wheelへdocs/resourceを追加したとは主張しない。

## 設計と入力権限

|案|law・対照|query可視|primaryと解釈|
|---|---|---|---|
|P1|X1正規、X2=X1²+0.2E。独立二値Y対sigmoid依存、Y行置換対照。別drawの背景と同一行数row_bootstrap。|X1,X2。Yはcategorical target、query truthは評価者のみ。|nonmemberカテゴリ誤差。背景constant→knnの減少に対するlaw対差。条件付き予測可能性であり人物包含ではない。|
|P2純mask|X1≡0、観測/補完も0。公平Mと反転EからY=M xor E。独立YのMCAR/MAR対照。|常にX1=0,X2。追加categorical Mを示すarmと隠すarm。|nonmemberカテゴリ誤差。M情報の比較。oracleと有限knn誤差は別。|
|P2連続点補完|連続X1を公開cで補完。純maskとは別game_id。|補完済みX1,X2と公開c/規則、任意の明示M列。|cとの一致からMを復元できるため、M列なしを情報なしとは呼ばない。|
|P3|S希少率.05、X正規、N反転率.1。背景はY=1[X>0] xor N、targetのS=1だけ反転。release Y置換対照。|X,S。query Y/source/所属は隠す。|S別nonmember release対background誤差。source-law移送であり同一人物包含ではない。|
|P4|balanced U=0/2、Y=U、連続独立X。背景サイズ2/20、評価11/11対2/20、Y置換、noise案は別設定。|Xのみ。group IDとUは評価/生成側のみ。|等group MAEとrecord MAEを並記。重み/依存の診断であり人口数やMIA能力ではない。|

reference/backgroundは許可された同じ特徴とYを持つ。hidden Mは列だけでなくschema、metadata、transform state、元欠損位置/行mapからも除く必要がある。現在のNA拒否は維持し、新loaderがfinite観測表を作る契約を別途監査する。group/source/person ID、query Y、所属truthをworkerへ渡さない。全settingのknown_columns、target、背景law、release family、role、metric、未確認条件は下の機械仕様へ対応する。

## 手計算の基準

P2純maskでは独立なM~Bern(1/2),E~Bern(1/5),Y=M xor Eより、(M,Y)=(0,0),(0,1),(1,0),(1,1)の確率は2/5,1/10,1/10,2/5。M非可視の(X1=0,X2)からYは独立で公平なのでBayes誤差1/2。M可視なら予測Y=Mの誤差P(E=1)=1/5。MCAR/MARのY独立対照は両arm1/2。これはoracleであり1NNの達成値ではない。

連続点補完では非欠損の条件付き分布が既知cにatomを持たず、M=1[X1_observed=c] a.s.となる。visible featuresからEの追加情報がない指定lawでは、MNAR型の両arm oracleは1/5。明示Mの情報増分3/10を予測しない。これは元QAの補完痕跡訂正を維持するもので、query-relative名称を一般的なmissing-data分類の再現としない。

P4の固定背景はU0二行/U2二十行なのでb=(0·2+2·20)/22=20/11。群別誤差は20/11と2/11。評価11+11のrecord/等group MAEは両方1。評価2+20では等group=(20/11+2/11)/2=1、record=(2·20/11+20·2/11)/22=40/121。supportは22records/2groupsであり独立人口二つとは言わない。uniform Y行置換はrecord MAEを保ち、等group MAEがrecord MAEと一致するのは置換に関する期待値で、各seedでの必然ではない。任意のrandom背景では実際のbとU別構成へ条件付け、20/11を一律assertしない。

## Draw、seed、反証と完了条件

development_fit、selection、calibration、confirmationはpairwise disjointなdraw_idを使う。同drawのrelease/置換/permutation/fit seed反復は同clusterへまとめ、人口反復数へ加算しない。各roleの個人とgroupの非交差を明示し、seed名だけで独立性を認定しない。既存AIA runnerには独立selection foldがなく、fit member lossによるoutput選択とcalibration diagnosticsを新selectionと呼ばない。選択が必要なら確認batch外の明示開発/selection runで行い、確認前にchoiceを固定する。

向きを正に揃えたDの区間について、technical_failure、insufficient_support、insufficient_precisionを先に判定する。事前に宣言したsupport/precision条件を満たしたときだけ、上端<0をopposite_effect、下端>0をdirectional_effect_supported、0を含む/触れる区間をsufficient_precision_inconclusiveとする。方向を支持しないことだけで反対効果を立証しない。support閾値・interval手法・precision値は現在未指定であり、確認を開く前の新batchで固定する。未実装・未実行・負/不確定は別状態で記録し、性能成功をこの文書の受入条件にしない。

各cardのcontrol/visible_input/directional_prediction/falsification/origin_auditは原taskの全五fieldをそのまま保持する。新lawはZoo固有の設計であり無関係な原著を出自に割り当てない。既存sourceとの差と設定別source/helper/lock/schema/paramsのhashを後続の監査へ結び付け、変わったbytesへ過去承認を転用しない。旧adapter/API/乱数消費順、凍結run/checkpoint/receipt/anchorと旧plan hashは変更しない。

## Law、操作、設定と既存sourceの対応

law_idは元の人口生成式を識別し、M可視/不可視armや同drawのY置換seedを別人口lawへ数えない。可視armは同じ物理drawを共有する。P1/P3/P4のY置換は明示sample操作として記録する。異なるlawの対差は事前にpair_idと実際のdraw/base乱数共有を宣言し、その独立pair/block内の反復を同clusterにする。noise未指定案は別law提案として未実行理由/次条件を残す。

既存sourceの参照は以下のhashへ固定する。これは新law計算の承認ではなく、旧loaderの保持、有限表guard、背景尺度fit、近傍tie、fit-member選択、group重み、draw拘束の実契約である。新lawのsourceは未実装であり、後続workが全settingの実source/paramsを監査する。

|project相対path|SHA-256|
|---|---|
|src/shadow_zoo/datasets.py|e18724e75a680f4fb291ad7eaa6ff886bd96f530f8b94e63659dae5d74dd03f5|
|src/shadow_zoo/contracts.py|7534215476d667fb2bc023683d26f7b13111bf8d1a3997e4d770797350d2e805|
|src/shadow_zoo/input_contracts.py|7029f15f2a00c097ed7e9cc7ba167748520c1488fab5fee008ad8bd5694afcbd|
|src/shadow_zoo/attribute.py|887be01e734886c5e9d1fbdab07cdae22641119264737cabdad9945900f6b45e|
|src/shadow_zoo/methods/aia/tabular/point.py|7e18473fa55a0d3d9614da52b9caa3c011eae90b40c9460722118ca9eb0c6e8a|
|src/shadow_zoo/preprocessing.py|926a21a2958632db129c062b64ffeb67b86d89c035e823a4c9ee95b23aa95af7|
|src/shadow_zoo/methods/configured.py|f4b58b6ccb3fda70ab5220d70a460a05c5b6e8999682ba306984472154becae8|
|src/shadow_zoo/runner.py|bf00c7a2add4586fd24a9bd5417b64e4cd392fce3ee7719cd009e47931948e9c|
|src/shadow_zoo/attribute_evaluation.py|ec6ef490782a495ef0175bf3765012cc8f5f3a767e07fe8b9417bdf123a00692|
|src/shadow_zoo/groups.py|16ff2c3392f02e798586989f8cb59f3a9905347e221fe321605fb319da48987d|
|src/shadow_zoo/generalization.py|a6cc2d80cd837f35742cf19bd72972ddb85b8b95664c64ad79d31e99418e876d|
|src/shadow_zoo/release_audit.py|c7408cb4b4ab065efb8819af8e2551cfcd60a677d4c6d997a70175bd1bb482bc|
|docs/distribution_manifest.toml|2355efef1d9904e6663a44ad1544c42faca62bc2348889ece7a33fc88b9b262d|
|pyproject.toml|ccc493927a1b625f979673481b89992ee3f0e4afb30cff414e1cba5bd89a86b5|
|uv.lock|fd61aca912d66679a5daf970238bd651e1d61994ff4a81c1fde38d13a1b13b9f|
|.python-version|35cafb8c702c5f217b67df5648dfb141cba38156c135a85cf5026d4d92d6bab3|

有限float/serializationは理想連続lawと同一とは限らない。補完値cへの非欠損atom、scalar型、完全record同値判定、dedup前後supportを後続source-bound fixtureで確認する。理論oracleから有限実装の達成誤差をassertしない。

## 完全機械仕様

埋込みJSON raw bytesのSHA-256: `6e5d2503152ed2d91d9e799371b838f580ac8d2ca5fdb863bfa1cb5690266f4a`。末尾LFまでsidecarと同じである。

```json
{
  "schema_version": "shadow-zoo-controlled-worlds-protocol-v1",
  "work_id": "Q03-W01",
  "artifact_kind": "paper_protocol_not_runner_config",
  "state": "static_protocol_candidate_no_execution",
  "runtime_ready": false,
  "observed_results": null,
  "layout": {
    "original_machine_target_alias": "pwscup/shadow-zoo/examples/controlled_worlds_protocol.json",
    "actual_machine_sidecar": "manifests/pwscup2026/zoo_protocols_20261018/q03_controlled_worlds_protocol.json",
    "standalone_document": "pwscup/shadow-zoo/docs/datasets/controlled_worlds.md",
    "embedded_representation": "Full sidecar bytes appear once in a fenced json block in the document.",
    "authority": "ROOT Q03 assignment authorized safe layout consistent with accepted S02 precedent.",
    "reason": "Current auditor routes unrecognized examples schemas into executable config validation. This paper specification is outside that namespace, without a new JSON permission or weakened guard.",
    "scope": "W01 machine ledger and standalone document suffice; runtime consumer implementation belongs to later work and is not required to finish this paper protocol. Wheel excludes docs; no wheel payload/resource addition is claimed."
  },
  "scientific_origin": {
    "classification": "Zoo-original protocol and controlled laws",
    "primary_papers": [],
    "explanation": "Original task provides no primary paper. Elementary hand probability/weight arithmetic below follows its explicit law assumptions. Do not attribute an unrelated missing-data/knn paper or claim a reproduction.",
    "accepted_original_task": {
      "path": "manifests/pwscup2026/zoo_work_planning_20261018/themes/Q.json",
      "sha256": "9ecb6448013e1755268700427374c03b58e2d19ea15db6adb5959401f7cd9824",
      "bytes": 156415,
      "json_pointer": "/tasks/2"
    },
    "accepted_original_work": {
      "path": "manifests/pwscup2026/zoo_work_planning_20261018/themes/Q.json",
      "sha256": "9ecb6448013e1755268700427374c03b58e2d19ea15db6adb5959401f7cd9824",
      "bytes": 156415,
      "json_pointer": "/tasks/2/work_items/0"
    },
    "all_five_fields_per_card": "The research_protocols object in each card is an exact copy of all5 accepted fields; hashes and correspondence map bind the origin."
  },
  "shared_role_contract": {
    "attack_predict": {
      "may_read": [
        "declared known_columns from the selected game only",
        "frozen predictor/transform state fitted from permitted reference roles"
      ],
      "must_not_read": [
        "query Y",
        "membership truth",
        "source/person IDs",
        "group IDs",
        "hidden mask/M or original missing positions",
        "private transform state or row maps revealing hidden M"
      ]
    },
    "attack_fit": {
      "may_read": [
        "release/reference and background with their declared features and target Y",
        "public law/config declarations and predeclared method params"
      ],
      "must_not_read": [
        "confirmation query Y",
        "source/person/group IDs",
        "hidden-arm M through tables/schema/metadata/transforms/row maps"
      ]
    },
    "evaluator": {
      "may_read": [
        "query truth/arm/source/group and hidden M for validation and metrics",
        "reference/query/draw/cluster lineage and declared support"
      ],
      "restriction": "Evaluator access does not become attack permission; no such realized payload is included here."
    },
    "owner_generation": {
      "may_read": [
        "law params, assigned group/mask/target latent state for a future loader"
      ],
      "restriction": "Latents must be removed from all unauthorized worker serialization surfaces before connection."
    }
  },
  "shared_draw_contract": {
    "unit": "independent population draw under declared law, not release/replace/permutation/random-fit seed",
    "phases": {
      "development_fit": {
        "draw_id_slot": "q03.<population_law_id>.development_fit.<independent_draw_id>",
        "opened_draw_ids": [],
        "draw_seed": null
      },
      "selection": {
        "draw_id_slot": "q03.<population_law_id>.selection.<independent_draw_id>",
        "opened_draw_ids": [],
        "draw_seed": null
      },
      "calibration": {
        "draw_id_slot": "q03.<population_law_id>.calibration.<independent_draw_id>",
        "opened_draw_ids": [],
        "draw_seed": null
      },
      "confirmation": {
        "draw_id_slot": "q03.<population_law_id>.confirmation.<independent_draw_id>",
        "opened_draw_ids": [],
        "draw_seed": null
      }
    },
    "disjointness": "The four phase draw_id sets are pairwise disjoint. Within each draw, train/reference/background/nonmember partitions and all groups follow declared non-overlap; different seed labels alone do not prove independence.",
    "within_draw_cluster_key": [
      "physical_draw_id_or_shared_base_draw_id"
    ],
    "within_cluster_repetitions": [
      "release_seed",
      "replacement_seed",
      "permutation_seed",
      "fit_seed"
    ],
    "aggregation": "First summarize paired repetitions within their draw cluster; then compare independent draw-level effects. Report both draw counts and repetition counts. Same-draw seeds are never added to the independent population count.",
    "stage_roles": "Development fits/tunes permitted transformations and candidate settings; selection chooses among them on separate draws; calibration produces declared diagnostics/thresholds on separate draws; confirmation evaluates the frozen choice on untouched draws.",
    "legacy_AIA_runner": "Existing runner has fit/calibration/evaluation folds only. attribute_evaluation.calibrate selects from fit member loss, with calibration diagnostics; it does not implement the independent selection stage above. If selection is needed, use explicitly separate development/selection runs outside the confirmation batch and freeze the choice before confirmation. Do not relabel calibration diagnostics as independent selection.",
    "current_implementation": "This new four-stage law workflow is not implemented/connected by W01; no current runner configuration is supplied.",
    "paired_arm_identity": "M-visible/M-hidden arms of the same P2 law share the exact underlying physical draw and cluster; only permitted serialization differs. A different arm name never creates independent data.",
    "paired_law_contrasts": "Before execution preregister pair_id linking the control/intervention law draws. They may be independently drawn or explicitly coupled; record their actual draw IDs/base-randomness sharing. Any shared base draw stays one inference cluster. Pairing labels alone do not establish independence.",
    "cross_law_pair_cluster": "When two law draws are paired for D, the inference unit is the independent pair/block with all its nested draw/release/permutation repeats; do not count arms twice."
  },
  "reporting_state_contract": {
    "state": "not_executed",
    "oriented_effect": "D is declared so predicted direction is positive; retain native signed components separately.",
    "before_opening_confirmation": [
      "Freeze source/helper/lock/schema/params hashes and independent draw roster.",
      "Choose support minimums, valid interval procedure and its independent unit, confidence level and precision rule from external development reasoning before confirmation.",
      "Record these as a new execution batch; keep this paper protocol and earlier snapshots immutable."
    ],
    "support_thresholds": null,
    "confidence_level": null,
    "interval_method": null,
    "precision_rule": null,
    "report_states": {
      "not_executed": "No observations/intervals have been produced for this protocol.",
      "technical_failure": "Input/serialization/backend/calculation contract failed; not evidence against the population law.",
      "insufficient_support": "Required class/mask/rare donor/group/draw support, coverage or declared independence is absent/unverified; do not turn a missing estimate into zero.",
      "insufficient_precision": "Support criteria are met but the prespecified precision criterion is not met, is undeclared, or a valid interval is unavailable. This does not establish the opposite direction.",
      "opposite_effect": "After support and precision criteria are met, the entire interval is strictly negative (upper endpoint<0). This is setting-specific contrary evidence, not a universal law or method rejection.",
      "sufficient_precision_inconclusive": "Support/precision criteria are met but the interval includes or touches zero; neither expected nor opposite direction is established.",
      "directional_effect_supported": "Support/precision criteria are met and the full interval is strictly positive (lower endpoint>0), only for the frozen estimand/setting."
    },
    "precedence": [
      "technical contract validity",
      "support/coverage/independence",
      "prespecified precision",
      "interval sign; touching zero is inconclusive"
    ],
    "protocol_completion": "All original specification/hand-oracle/mapping checks can complete with future negative or inconclusive outcomes; no performance superiority or observed sign is an acceptance gate."
  },
  "cards": [
    {
      "target": "Y",
      "release_family": {
        "name": "row_bootstrap",
        "release_n": "same as target training row count",
        "seed_field": "release_seed",
        "state": "existing family description, new law loader not connected"
      },
      "reference_methods": [
        "background_constant",
        "background_knn",
        "release_knn"
      ],
      "params": {
        "knn_neighbors": null,
        "reference_row_counts": null,
        "query_row_counts": null,
        "shared_neighbor_rule": "All compared known-column methods use the same preregistered k and background-only scale fit. No new k ceiling is imposed."
      },
      "observed_results": null,
      "execution_state": "unimplemented_controlled_law_adapter",
      "uses_membership_effect": false,
      "protocol_id": "Q03-P1",
      "title": "数値とカテゴリの非線形依存",
      "research_protocols": {
        "control": "対照はX1~N(0,1)、X2=X1^2+0.2E（E~N(0,1)）、Y~Bernoulli(0.5)の独立target。介入は同じX1/X2 lawでP(Y=1|X2)=sigmoid(2*(X2-1))とし、追加対照としてYの行置換で周辺頻度を保ち依存を解く。train/test/backgroundは同じ宣言lawから別drawとし、releaseは同一行数のrow_bootstrap、background_constant/background_knn/release_knnは同じ既知列・近傍数で比較する。",
        "visible_input": "AIA queryはX1,X2だけ、release/backgroundはX1,X2,Y。queryのY、source ID、所属truthは評価者だけが保持する。Yを数値符号でなくcategoricalと明示する。",
        "directional_prediction": "仮説は非線形依存を入れるとnonmemberの背景constant誤差から背景knn誤差への減少が独立target対照より大きく、Y行置換でその減少が小さくなることである。release側にも同じ依存を残す場合に同方向を予測するが、release利用が背景利用を上回るとは仮定しない。この仮説は条件付き予測可能性を測り、人物包含寄与を主張しない。",
        "falsification": "lawの条件付き頻度とclass supportを検査し、背景constantからknnへの誤差減少について介入−独立対照の対差を作る。区間全体が期待する正方向と反対なら当該設定の方向仮説への反証とし、0をまたぐ場合は不確定、幅/support不足ならその状態を記す。Y置換でも差が保たれる場合は依存由来という説明への反証候補とする。単一seedや入力不適合を人口法則の反証としない。",
        "origin_audit": "これは新しいZoo固有lawの設計で原著再現とは称さない。接続時はload_synthetic_world L224-235との差、sigmoid式・乱数消費順・Y行置換・categorical宣言・背景のみの尺度fitをsource hashへ結び付けて監査する。"
      },
      "law_origin": "Zoo-original controlled-law specification; not a paper reproduction or a scientific performance claim.",
      "origin_protocol_sha256": "31fb0502e8458844f7d3e7886c2394e8246e795899a81a4336586475c583051d",
      "future_audit": {
        "state": "not_connected",
        "scope": "Every declared setting and actual law/transform/serialization/profile/helper/lock byte must receive its own source-bound review before execution through an audited connection. W01 is a paper/static contract only.",
        "next_condition": "Q03-W02 implements the versioned loader and all setting bindings; Q03-W03 validates visibility/serialization and fixed arithmetic; later research run binds inputs/settings/source anew."
      },
      "game_id": "q03_p1_attribute_prediction_v1",
      "known_columns": [
        "X1",
        "X2"
      ],
      "target_type": "categorical",
      "background_law": "Same declared control/intervention law as target source, separate draw.",
      "formulas": {
        "features": "X1~N(0,1); E~N(0,1) independent; X2=X1^2+0.2E",
        "independent_target": "Y~Bernoulli(0.5), independent of X1/E/X2",
        "dependent_target": "P(Y=1|X2)=sigmoid(2*(X2-1))",
        "permutation": "Permute target Y rows within the declared table, preserving realized Y counts while disrupting feature-target pairing."
      },
      "primary_metric": {
        "id": "q03_p1_nonmember_categorical_error_v1",
        "definition": "Mean 1[predicted Y != true Y] over nonmember queries; query Y evaluator-only.",
        "estimand": "conditional attribute predictability, not person inclusion"
      },
      "contrasts": [
        {
          "id": "p1_background_dependency_gain",
          "formula": "D=(err_background_constant-err_background_knn)_dependent - (err_background_constant-err_background_knn)_independent"
        },
        {
          "id": "p1_Y_permutation_attenuation",
          "formula": "D=(err_background_constant-err_background_knn)_dependent - (same gain)_Y_permuted"
        }
      ],
      "release_comparison": "Optional same-dependence release results retain separate IDs; release advantage over background is not assumed.",
      "schema_contract": {
        "numeric": [
          "X1",
          "X2"
        ],
        "categorical": [
          "Y"
        ],
        "target": "Y",
        "known_columns": "Exact selected setting list; M categorical only where visible; X1 is the observed finite value, not pre-imputation X1.",
        "query_target_visible": false
      },
      "source_context_fact_ids": [
        "existing_laws",
        "task_and_NA_guard",
        "point_bank",
        "background_scaling",
        "configured_methods",
        "runner_roles",
        "AIA_selection_score",
        "row_group_metrics",
        "draw_population_contract"
      ]
    },
    {
      "target": "Y",
      "release_family": {
        "name": "row_bootstrap",
        "release_n": "same as target training row count",
        "seed_field": "release_seed",
        "state": "existing family description, new law loader not connected"
      },
      "reference_methods": [
        "background_constant",
        "background_knn",
        "release_knn"
      ],
      "params": {
        "knn_neighbors": null,
        "reference_row_counts": null,
        "query_row_counts": null,
        "shared_neighbor_rule": "All compared known-column methods use the same preregistered k and background-only scale fit. No new k ceiling is imposed."
      },
      "observed_results": null,
      "execution_state": "unimplemented_controlled_law_adapter",
      "uses_membership_effect": false,
      "protocol_id": "Q03-P2",
      "title": "純mask情報と補完痕跡を分ける欠損対照",
      "research_protocols": {
        "control": "主gameは補完痕跡を消したtoyとする。元feature X1≡0、観測値も欠損時の補完値も0、X2~N(0,1)は他変数と独立とする。MNAR型の情報対照はM~Bernoulli(0.5)、E~Bernoulli(0.2)を独立生成してY=M xor Eとする（同値にP(M=1|Y=1)=0.8、P(M=1|Y=0)=0.2）。MCAR対照はM~Bernoulli(0.5)をY~Bernoulli(0.5)から独立、MAR対照はP(M=1|X2)=sigmoid(2X2)、Y~Bernoulli(0.5)をX2/Mから独立とする。三者の欠損率はlaw上0.5。各lawでM列を示す/示さないarmを比較し、X1の観測値は両armで常に0にする。別gameとして元の連続X1~N(0,1)をcで点補完する実務的表現も保持するが、こちらは補完痕跡がMを示し得るgameとして解析する。 ここでMCAR/MAR/MNAR型という名称はqueryで観測を許されたX2と隠されたYに相対する情報依存を示し、release/backgroundでYまで既知な状況へ同じ欠損分類を自動移植しない。特にMNAR型toyは「queryから隠れたtargetへMが依存する」という原仕様を意味し、あらゆるmissing-data定義の原著再現とは扱わない。",
        "visible_input": "純mask gameのqueryはX1=0とX2、mask可視armでは追加categorical M、release/backgroundは同じ特徴とYを持つ。queryのY・source ID・所属truth・元欠損位置は評価者だけが持つ。mask非可視armへはM列、別の欠損flag、欠損前表、欠損位置の行mapを渡さない。補完値0は公開固定値で、X1=0がMのどちらの値でも必ず生じるためX1からMを復元できない。現在のNA拒否を迂回せず、観測/補完表を生成する新adapter契約として監査する。連続feature gameでは両armに同じ補完済みX1/X2と補完規則cを示し、補完値と一致する観測から得る情報も許可入力の一部と数える。",
        "directional_prediction": "主gameの推定対象はnonmemberカテゴリAIAの誤差差であり、同一人物の包含効果ではない。純mask toyではMを隠すと(X1,X2)とYが独立なのでBayes誤差0.5、MNAR型でMを示すとBayes誤差0.2、MCAR/MARでMを示してもBayes誤差0.5である。従って仮説は、十分な参照supportを持つmask条件付き多数決等ではMNAR型の誤差減少がMCAR/MARより大きいことである。0.2はoracle基準であり既存1近傍推定器が達成する値とは主張しない。連続feature gameでは連続X1の欠損以外がcと一致する確率は0で、観測X1=cからMを識別できるため、M列非可視をM情報なしとは扱わない。補完規則が既知で理想的な分類器ならMNAR型で両armのBayes誤差は0.2となり、明示M列の純増分0.3を予測しない。",
        "falsification": "純mask toyはまずX1が全行0でMの両値を持つこと、M非可視armの全可視特徴分布がYと独立であることをlawとserializationで確認する。nonmemberと参照は別draw、M/Yの各組に支持を確保し、mask可視/非可視の対差を各lawで比較する。MNAR型で想定した条件付き予測器の誤差減少がMCAR/MARより大きくなければ当該attack・予算の仮説を棄却する。理論oracle値との差と有限標本/近傍数による推定誤差は分ける。連続feature gameではMを隠したまま1[観測X1=c]でMが復元できることを表現検査の対象とし、復元可能ならそのarmを純mask情報なし対照とは呼ばない。そこでM追加による実装上の利得が出てもfeature表現・学習器の差と記録する。 差区間が0をまたぐ場合や精度/supportが足りない場合は方向反対の立証とせず不確定状態で保存する。",
        "origin_audit": "新しいZoo固有toy/観測lawの設計であり原著再現とは称さない。生成式、M/Y/X2の独立関係、X1定数化と補完規則、query truth非可視、mask非可視armの全serialization、補完state/行mapの露出、参照とqueryの別drawをsource hashへ束縛する。load_synthetic_worldの独立生成式との差とvalidate_tableのNA拒否契約を確認し、連続featureでは点補完atomがMを示す経路を監査する。"
      },
      "law_origin": "Zoo-original controlled-law specification; not a paper reproduction or a scientific performance claim.",
      "origin_protocol_sha256": "e5f8e2601397b42cce3f1976d03a03f8be6238d55fbec1595c82efdbcac0b1e0",
      "future_audit": {
        "state": "not_connected",
        "scope": "Every declared setting and actual law/transform/serialization/profile/helper/lock byte must receive its own source-bound review before execution through an audited connection. W01 is a paper/static contract only.",
        "next_condition": "Q03-W02 implements the versioned loader and all setting bindings; Q03-W03 validates visibility/serialization and fixed arithmetic; later research run binds inputs/settings/source anew."
      },
      "game_ids": [
        "q03_p2_pure_mask_v1",
        "q03_p2_continuous_point_imputation_v1"
      ],
      "target_type": "categorical",
      "background_law": "Same selected missingness/law and visible feature budget as the target/query game, independent reference draw.",
      "formulas": {
        "pure_features": "X1_original=0; X1_observed=0 for M=0 or M=1; X2~N(0,1).",
        "MNAR_query_relative": "M~Bernoulli(1/2), E~Bernoulli(1/5), independent; Y=M xor E. Pure X2 independent of M/E.",
        "MCAR_query_relative": "M~Bernoulli(1/2), Y~Bernoulli(1/2), X2~N(0,1), all independent.",
        "MAR_query_relative": "X2~N(0,1); P(M=1|X2)=sigmoid(2X2); Y~Bernoulli(1/2) independent of X2/M. Symmetry gives marginal P(M=1)=1/2.",
        "continuous_features": "X1_original~N(0,1), independent of M/E/X2 (conditional no-atom at c); X1_observed=c if M=1 else X1_original. c=0 is the explicit paper setting; other public finite c may be separately declared. X2/missingness as above.",
        "mask_semantics": "M=1 means missing; imputed value is a finite observed placeholder, not NA."
      },
      "visible_arms": {
        "pure_hidden": [
          "X1_observed=0",
          "X2"
        ],
        "pure_visible": [
          "X1_observed=0",
          "X2",
          "categorical M"
        ],
        "continuous_hidden": [
          "X1_observed",
          "X2",
          "public c and imputation rule"
        ],
        "continuous_visible": [
          "X1_observed",
          "X2",
          "categorical M",
          "public c and imputation rule"
        ]
      },
      "classification_note": "MCAR/MAR/MNAR-type labels describe dependence relative to permitted query X2 and hidden target Y. They are not automatically the missing-data classification when Y is known in a reference table, and do not claim general missing-data paper reproduction.",
      "primary_metric": {
        "id": "q03_p2_nonmember_categorical_error_v1",
        "definition": "nonmember 0-1 target error; hidden-minus-visible paired error by law and by distinct game_id",
        "estimand": "information/representation prediction difference, not person inclusion"
      },
      "oracle": {
        "pure_MNAR_hidden": "1/2",
        "pure_MNAR_visible": "1/5",
        "pure_MCAR_hidden_visible": "1/2,1/2",
        "pure_MAR_hidden_visible": "1/2,1/2",
        "continuous_MNAR_hidden_visible": "1/5,1/5",
        "continuous_MCAR_MAR_hidden_visible": "1/2,1/2",
        "assumptions": "Known c, continuous nonmissing conditional law has no atom at c, and visible features provide no additional E information. M=1[X1_observed=c] almost surely only in the continuous game.",
        "interpretation": "Bayes oracle reference, not attained finite-sample kNN/1NN error. A 0.3 information increment is not predicted for continuous point imputation."
      },
      "contrast": "Pure-game MNAR hidden-minus-visible error reduction is predicted greater than MCAR/MAR for suitable conditional prediction with adequate support. Continuous-game explicit M may change finite learner representation, but is not new oracle information.",
      "serialization_audit": [
        "Hidden arm removes M from worker tables, schema, metadata, transform state, pre-imputation tables and row maps, not merely a displayed column.",
        "Continuous atom reconstruction is deliberately visible information; never call that hidden arm pure-mask-information-free.",
        "Keep current NA rejection. Future loader emits finite observed tables and explicitly audited new mask contracts; no validator bypass.",
        "Under the ideal continuous visible-X2 law complete records differ almost surely. Actual serialized floats and dedup counts must be inspected; do not unique rows to repair collisions without recording a changed effective law."
      ],
      "schema_contract": {
        "numeric": [
          "X1_observed",
          "X2"
        ],
        "categorical": [
          "Y"
        ],
        "target": "Y",
        "known_columns": "Exact selected setting list; M categorical only where visible; X1 is the observed finite value, not pre-imputation X1.",
        "query_target_visible": false
      },
      "source_context_fact_ids": [
        "existing_laws",
        "task_and_NA_guard",
        "point_bank",
        "background_scaling",
        "configured_methods",
        "runner_roles",
        "AIA_selection_score",
        "row_group_metrics",
        "draw_population_contract"
      ]
    },
    {
      "target": "Y",
      "release_family": {
        "name": "row_bootstrap",
        "release_n": "same as target training row count",
        "seed_field": "release_seed",
        "state": "existing family description, new law loader not connected"
      },
      "reference_methods": [
        "background_constant",
        "background_knn",
        "release_knn"
      ],
      "params": {
        "knn_neighbors": null,
        "reference_row_counts": null,
        "query_row_counts": null,
        "shared_neighbor_rule": "All compared known-column methods use the same preregistered k and background-only scale fit. No new k ceiling is imposed."
      },
      "observed_results": null,
      "execution_state": "unimplemented_controlled_law_adapter",
      "uses_membership_effect": false,
      "protocol_id": "Q03-P3",
      "title": "周辺頻度を保つ希少群の条件付き反転",
      "research_protocols": {
        "control": "S~Bernoulli(0.05)、X~N(0,1)、N~Bernoulli(0.1)を独立に生成し、対照はY=1[X>0] xor N。背景lawは対照のまま、介入するtarget source/release/queryではS=1のときだけYを反転する。X,S,Yの周辺頻度はlaw上同じで条件付き関係だけが変わる。releaseはrow_bootstrapとし、負対照にはreleaseのY行置換を用意する。",
        "visible_input": "AIA queryは既知XとS、release/backgroundはX,S,Yを可視とし、queryのYと所属は隠す。Sは許可された可視属性である。primaryはnonmemberでrelease_knnとbackground_knnの誤差差をS別に測り、member結果は別欄に置く。",
        "directional_prediction": "希少群のrelease supportが足り、既知Sを使って近傍が対応群へ到達する条件では、S=1のnonmemberでrelease参照の誤差が背景参照より小さく、S=0では差が小さいと予測する。release Y行置換ではこの希少群利得が弱まると予測する。これは背景とtargetのlaw差に対する予測adaptationで、同一人物の包含効果とは解釈しない。",
        "falsification": "rare query/donorの実supportと周辺頻度保持を確認し、S=1の誤差減少がS=0を上回らない、またはY行置換後にも同じ利得が残れば、この近傍予測仮説を棄却する。rare donor不在はsupport不足として別状態を付ける。 差が不明瞭な区間は不確定とし、期待に反する対差を十分なsupportで示した場合と分ける。",
        "origin_audit": "Zoo固有の条件付き反転lawとして、xor順、Sの可視性、source別lawの割当、row_bootstrapが保持する関係、近傍数と尺度fitを原仕様と対照する。分布差検出、属性予測、所属推論のmetricを別IDへ結び付ける。"
      },
      "law_origin": "Zoo-original controlled-law specification; not a paper reproduction or a scientific performance claim.",
      "origin_protocol_sha256": "1109722aafd8d6c0ac67bc57b6389acef60ab489779efec906915d4f74f6794a",
      "future_audit": {
        "state": "not_connected",
        "scope": "Every declared setting and actual law/transform/serialization/profile/helper/lock byte must receive its own source-bound review before execution through an audited connection. W01 is a paper/static contract only.",
        "next_condition": "Q03-W02 implements the versioned loader and all setting bindings; Q03-W03 validates visibility/serialization and fixed arithmetic; later research run binds inputs/settings/source anew."
      },
      "game_id": "q03_p3_source_transfer_v1",
      "known_columns": [
        "X",
        "S"
      ],
      "target_type": "categorical",
      "background_law": "Unflipped control law for all comparisons, independent reference draw.",
      "formulas": {
        "base": "S~Bernoulli(0.05), X~N(0,1), N~Bernoulli(0.1), mutually independent; Y_base=1[X>0] xor N.",
        "control_target": "Y=Y_base",
        "intervention_target_release_query": "Y=Y_base xor S; only S=1 conditional relationship reverses.",
        "negative_control": "Permute release Y rows, leaving target query law and realized release Y counts explicit.",
        "marginals": "By symmetry Y is fair in both source laws; X,S,Y marginal laws agree, while conditional Y|X,S differs."
      },
      "primary_metric": {
        "id": "q03_p3_nonmember_error_by_S_v1",
        "definition": "Report nonmember release_knn and background_knn 0-1 errors separately for S=1 and S=0, plus query/donor/class supports.",
        "estimand": "source-law prediction transfer/adaptation, not person inclusion"
      },
      "contrasts": [
        {
          "id": "p3_rare_relative_transfer_gain",
          "formula": "D=(err_background_knn-err_release_knn)_{S=1} - (err_background_knn-err_release_knn)_{S=0}"
        },
        {
          "id": "p3_release_Y_permutation_attenuation",
          "formula": "D=rare transfer gain before permutation - after release Y permutation"
        }
      ],
      "support_condition": "Prediction is conditional on sufficient rare release donors and queries, and the permitted S entering the actual neighbor calculation. Missing rare donors are insufficient_support, not zero gain or a universal law falsification.",
      "member_results": "Separate exploratory metric columns; member versus nonmember differences do not identify same-person inclusion effects.",
      "schema_contract": {
        "numeric": [
          "X"
        ],
        "categorical": [
          "S",
          "Y"
        ],
        "target": "Y",
        "known_columns": "Exact selected setting list; M categorical only where visible; X1 is the observed finite value, not pre-imputation X1.",
        "query_target_visible": false
      },
      "source_context_fact_ids": [
        "existing_laws",
        "task_and_NA_guard",
        "point_bank",
        "background_scaling",
        "configured_methods",
        "runner_roles",
        "AIA_selection_score",
        "row_group_metrics",
        "draw_population_contract"
      ]
    },
    {
      "target": "Y",
      "release_family": {
        "primary": "not_used_by_background_constant_oracle",
        "optional_family": "row_bootstrap, separately labelled release-reference method only",
        "state": "not executed or connected"
      },
      "reference_methods": [
        "background_constant"
      ],
      "params": {
        "knn_neighbors": null,
        "reference_row_counts": null,
        "query_row_counts": null,
        "shared_neighbor_rule": "All compared known-column methods use the same preregistered k and background-only scale fit. No new k ceiling is imposed."
      },
      "observed_results": null,
      "execution_state": "unimplemented_controlled_law_adapter",
      "uses_membership_effect": false,
      "protocol_id": "Q03-P4",
      "title": "group random interceptと不均一groupサイズ",
      "research_protocols": {
        "control": "U_gを0または2のrandom interceptとし、各partitionに同数ずつのgroupを生成、Y_gi=U_g、既知X_giは独立N(0,1)とする。背景groupはU=0で2行/U=2で20行、従ってbackground_constantの予測は20/11。評価対照は各group11行、介入はU=0で2行/U=2で20行とし、group数・総record数・背景予測器を同じにする。追加対照は介入表のYを行置換してgroup内依存とサイズとの関連を解く。noiseを足す案はこのゼロnoise基準と別設定にする。 この20/11はU=0と2を各1groupまたは同数含む背景を手作りした固定fixtureの値である。現runnerのrandom episode抽出では背景内のU別group数が同数になる保証はない。",
        "visible_input": "group AIA queryはXだけ、release/backgroundはX,Y。group IDは評価者の全group割当とmetric集約だけに使用し、攻撃器へ渡さない。background_constantを主対照とし、release利用の追加結果は別methodとして保存する。",
        "directional_prediction": "仮説はgroupサイズと予測難度が関連する介入でrecord MAEと等group MAEの乖離が生じることである。指定した二種類groupでは対照の両MAEは1、介入の等group MAEは1、record MAEは40/121≈0.331と手計算できる。Y行置換ではgroupごとの平均誤差が揃うにつれ等group/recordの差が小さくなると予測する。これは重みとgroup依存の診断で、独立患者数やMIA能力の増加ではない。 固定値20/11・1・40/121は上の対称group構成を満たすfixtureの期待値で、任意episodeの達成値ではない。研究runでは実際の背景平均とU別group/record supportを評価者側で記録し、その構成に条件付けた診断として扱う。",
        "falsification": "ゼロnoiseの指定表でMAEが手計算値と一致しなければgroup割当・重み・background fitを再監査する。行置換の反復で差が小さくならなければ、law保持と集約仕様を確認して当該予測を棄却する。U/行数の新drawと同じ表の置換seedは区別し、後者を独立人口へ加算しない。 ランダムepisodeの背景構成が固定fixtureと違うときは20/11をassertしない。実背景平均から算出する手計算期待値とmetricを比較し、構成差を計算誤りや一般的効果の反証と混同しない。",
        "origin_audit": "Zoo固有の階層lawとして、既存load_grouped_syntheticの連番group化との差、Uの生成・groupサイズの割当・全role非交差・ID非公開・group内重複処理を監査する。Xを連続独立にして同group内の可視完全record重複による自動削除がこの手計算を変えないようにする。"
      },
      "law_origin": "Zoo-original controlled-law specification; not a paper reproduction or a scientific performance claim.",
      "origin_protocol_sha256": "95ab6a47a042f35bd9b21806290108100e24fb56a987db9dfe4358c00244a6b4",
      "future_audit": {
        "state": "not_connected",
        "scope": "Every declared setting and actual law/transform/serialization/profile/helper/lock byte must receive its own source-bound review before execution through an audited connection. W01 is a paper/static contract only.",
        "next_condition": "Q03-W02 implements the versioned loader and all setting bindings; Q03-W03 validates visibility/serialization and fixed arithmetic; later research run binds inputs/settings/source anew."
      },
      "game_id": "q03_p4_group_weighting_zero_noise_v1",
      "known_columns": [
        "X"
      ],
      "target_type": "numeric",
      "background_law": "Balanced number of U=0 and U=2 groups; each U=0 group has2 rows, each U=2 group20 rows. This fixed construction is not guaranteed by random legacy episode sampling.",
      "formulas": {
        "groups": "U_g in {0,2} with equal group counts in every declared partition; Y_gi=U_g; X_gi~N(0,1) independent and continuous.",
        "background_constant": "For one group each, b=(2*0+20*2)/22=20/11. Equal numbers of each type retain that ratio.",
        "evaluation_control": "One U=0 and one U=2 group,11 rows each;2 groups/22 records.",
        "evaluation_intervention": "One U=0 group with2 rows, one U=2 group with20 rows;2 groups/22 records.",
        "permutation": "Uniformly permute evaluation Y rows keeping group labels/sizes and Y counts fixed. Record MAE is unchanged; expected equal-group MAE equals record MAE, so the expected signed group-minus-record gap is0, not necessarily0 for each permutation.",
        "noise_extension": "Any added noise is a separate law setting; no noise law/scale is silently assumed in this zero-noise oracle."
      },
      "primary_metric": {
        "id": "q03_p4_equal_group_MAE_v1",
        "definition": "(1/G) sum_g (1/n_g) sum_i |Y_gi-b|; group IDs evaluator-only.",
        "unit": "group-weighted prediction error; not independent patient/population count"
      },
      "companion_metric": {
        "id": "q03_p4_record_MAE_v1",
        "definition": "sum_g sum_i |Y_gi-b| / sum_g n_g",
        "unit": "record-weighted prediction error"
      },
      "contrast": "D=(equal_group_MAE-record_MAE)_unequal - (same gap)_equal, oriented positive; fixed zero-noise D=81/121, an analytical fixture value.",
      "fixed_oracle": {
        "background_mean": "20/11",
        "errors_U0_U2": [
          "20/11",
          "2/11"
        ],
        "control_equal_group_MAE": "1",
        "control_record_MAE": "1",
        "intervention_equal_group_MAE": "1",
        "intervention_record_MAE": "40/121",
        "support": {
          "groups": 2,
          "records": 22
        },
        "arbitrary_background": "Use actual background mean b; expected group and record expressions are conditional on observed group counts, sizes and b. Do not assert20/11 for a random background."
      },
      "visibility": "Group IDs and U assignment are evaluator/owner only, never query features or attack-fit columns. Split whole groups into non-crossing namespaces across all roles/phases. Ideal continuous X makes complete records distinct almost surely; actual serialized values/dedup counts and any effective-law changes must be inspected.",
      "release_results": "Any release-reference result is a separate method and metric; the main fixed oracle uses background_constant only.",
      "schema_contract": {
        "numeric": [
          "X",
          "Y"
        ],
        "categorical": [],
        "target": "Y",
        "known_columns": "Exact selected setting list; M categorical only where visible; X1 is the observed finite value, not pre-imputation X1.",
        "query_target_visible": false,
        "group_id": "Evaluator-only mapping, never attack column."
      },
      "source_context_fact_ids": [
        "existing_laws",
        "task_and_NA_guard",
        "background_scaling",
        "configured_methods",
        "runner_roles",
        "AIA_selection_score",
        "row_group_metrics",
        "draw_population_contract"
      ]
    }
  ],
  "settings": [
    {
      "setting_id": "q03.p1.independent_target",
      "protocol_id": "Q03-P1",
      "game_id": "q03_p1_attribute_prediction_v1",
      "law_id": "q03.p1.independent.population_v1",
      "law_params": {
        "feature_X2_noise_sd": 0.2,
        "target_law": "independent_Bernoulli_half",
        "sigmoid_slope": null,
        "sigmoid_center": null
      },
      "known_columns": [
        "X1",
        "X2"
      ],
      "target": "Y",
      "target_type": "categorical",
      "background_law": "Same declared control/intervention law as target source, separate draw.",
      "release_family": {
        "name": "row_bootstrap",
        "release_n": "same as target training row count",
        "seed_field": "release_seed",
        "state": "existing family description, new law loader not connected"
      },
      "reference_methods": [
        "background_constant",
        "background_knn",
        "release_knn"
      ],
      "knn_neighbors": null,
      "arm": null,
      "draw_plan_ref": "shared_draw_contract",
      "draw_seed": null,
      "release_seed": null,
      "replacement_seed": null,
      "permutation_seed": null,
      "law_vs_seed": "Seeds reproduce or repeat a fixed law; seed variation does not create a new law or independent population by name.",
      "future_audit_state": "unimplemented_law_setting_pending_source_and_serialization_review",
      "next_condition": "Bind new loader/helper/lock/schema/params hash and actual role/column/metric mapping before execution; keep every unexecuted setting visible with its actual reason.",
      "source_context_fact_ids": [
        "existing_laws",
        "task_and_NA_guard",
        "point_bank",
        "background_scaling",
        "configured_methods",
        "runner_roles",
        "AIA_selection_score",
        "row_group_metrics",
        "draw_population_contract"
      ],
      "new_law_calculation_source_ref": null,
      "method_setting_binding": {
        "requested_families": [
          "background_constant",
          "background_knn",
          "release_knn"
        ],
        "actual_selected_output_ids": null,
        "full_params": null,
        "source_review_status": "Legacy source context only; categorical mode/ties/reference fit and full bank work differ from oracle and require exact selected setting review after new loader implementation."
      },
      "sample_operation": {
        "Y_permutation": false,
        "applies_to": "train/background/nonmember query tables independently within their fixed draw, before row_bootstrap; retain marginal Y counts and explicit permutation seeds.",
        "population_interpretation": "Permutation is a same-draw empirical control transformation, not a fresh independent population draw."
      },
      "setting_canonical_sha256": "a8a7577facc0e148570472b4b6d76a49a36a518749ac1bc058ebbcb1973e0c46"
    },
    {
      "setting_id": "q03.p1.nonlinear_dependent_target",
      "protocol_id": "Q03-P1",
      "game_id": "q03_p1_attribute_prediction_v1",
      "law_id": "q03.p1.dependent.population_v1",
      "law_params": {
        "feature_X2_noise_sd": 0.2,
        "target_law": "sigmoid_dependent",
        "sigmoid_slope": 2,
        "sigmoid_center": 1
      },
      "known_columns": [
        "X1",
        "X2"
      ],
      "target": "Y",
      "target_type": "categorical",
      "background_law": "Same declared control/intervention law as target source, separate draw.",
      "release_family": {
        "name": "row_bootstrap",
        "release_n": "same as target training row count",
        "seed_field": "release_seed",
        "state": "existing family description, new law loader not connected"
      },
      "reference_methods": [
        "background_constant",
        "background_knn",
        "release_knn"
      ],
      "knn_neighbors": null,
      "arm": null,
      "draw_plan_ref": "shared_draw_contract",
      "draw_seed": null,
      "release_seed": null,
      "replacement_seed": null,
      "permutation_seed": null,
      "law_vs_seed": "Seeds reproduce or repeat a fixed law; seed variation does not create a new law or independent population by name.",
      "future_audit_state": "unimplemented_law_setting_pending_source_and_serialization_review",
      "next_condition": "Bind new loader/helper/lock/schema/params hash and actual role/column/metric mapping before execution; keep every unexecuted setting visible with its actual reason.",
      "source_context_fact_ids": [
        "existing_laws",
        "task_and_NA_guard",
        "point_bank",
        "background_scaling",
        "configured_methods",
        "runner_roles",
        "AIA_selection_score",
        "row_group_metrics",
        "draw_population_contract"
      ],
      "new_law_calculation_source_ref": null,
      "method_setting_binding": {
        "requested_families": [
          "background_constant",
          "background_knn",
          "release_knn"
        ],
        "actual_selected_output_ids": null,
        "full_params": null,
        "source_review_status": "Legacy source context only; categorical mode/ties/reference fit and full bank work differ from oracle and require exact selected setting review after new loader implementation."
      },
      "sample_operation": {
        "Y_permutation": false,
        "applies_to": "train/background/nonmember query tables independently within their fixed draw, before row_bootstrap; retain marginal Y counts and explicit permutation seeds.",
        "population_interpretation": "Permutation is a same-draw empirical control transformation, not a fresh independent population draw."
      },
      "setting_canonical_sha256": "eabdbec33ba8983fbc155efdf6c9551ad045eb95f59b6b6ca67471b5e1cf82b5"
    },
    {
      "setting_id": "q03.p1.dependent_Y_permutation",
      "protocol_id": "Q03-P1",
      "game_id": "q03_p1_attribute_prediction_v1",
      "law_id": "q03.p1.dependent.population_v1",
      "law_params": {
        "feature_X2_noise_sd": 0.2,
        "target_law": "sigmoid_dependent",
        "sigmoid_slope": 2,
        "sigmoid_center": 1
      },
      "known_columns": [
        "X1",
        "X2"
      ],
      "target": "Y",
      "target_type": "categorical",
      "background_law": "Same declared control/intervention law as target source, separate draw.",
      "release_family": {
        "name": "row_bootstrap",
        "release_n": "same as target training row count",
        "seed_field": "release_seed",
        "state": "existing family description, new law loader not connected"
      },
      "reference_methods": [
        "background_constant",
        "background_knn",
        "release_knn"
      ],
      "knn_neighbors": null,
      "arm": null,
      "draw_plan_ref": "shared_draw_contract",
      "draw_seed": null,
      "release_seed": null,
      "replacement_seed": null,
      "permutation_seed": null,
      "law_vs_seed": "Seeds reproduce or repeat a fixed law; seed variation does not create a new law or independent population by name.",
      "future_audit_state": "unimplemented_law_setting_pending_source_and_serialization_review",
      "next_condition": "Bind new loader/helper/lock/schema/params hash and actual role/column/metric mapping before execution; keep every unexecuted setting visible with its actual reason.",
      "source_context_fact_ids": [
        "existing_laws",
        "task_and_NA_guard",
        "point_bank",
        "background_scaling",
        "configured_methods",
        "runner_roles",
        "AIA_selection_score",
        "row_group_metrics",
        "draw_population_contract"
      ],
      "new_law_calculation_source_ref": null,
      "method_setting_binding": {
        "requested_families": [
          "background_constant",
          "background_knn",
          "release_knn"
        ],
        "actual_selected_output_ids": null,
        "full_params": null,
        "source_review_status": "Legacy source context only; categorical mode/ties/reference fit and full bank work differ from oracle and require exact selected setting review after new loader implementation."
      },
      "sample_operation": {
        "Y_permutation": true,
        "applies_to": "train/background/nonmember query tables independently within their fixed draw, before row_bootstrap; retain marginal Y counts and explicit permutation seeds.",
        "population_interpretation": "Permutation is a same-draw empirical control transformation, not a fresh independent population draw."
      },
      "setting_canonical_sha256": "472cd0ff519d0094de1e9b6c4d6683ea17a9b2e522a118f0fec67bf0e207aa8f"
    },
    {
      "setting_id": "q03.p2.pure_mask.MCAR_query_relative.M_hidden",
      "protocol_id": "Q03-P2",
      "game_id": "q03_p2_pure_mask_v1",
      "law_id": "q03.p2.pure_mask.MCAR_query_relative.population_v1",
      "law_params": {
        "feature_game": "pure_mask",
        "missingness": "MCAR_query_relative",
        "mask_marginal": 0.5,
        "flip_probability": null,
        "imputation_c": 0,
        "continuous_nonmissing_no_atom_at_c": false
      },
      "known_columns": [
        "X1_observed",
        "X2"
      ],
      "target": "Y",
      "target_type": "categorical",
      "background_law": "Same selected missingness/law and visible feature budget as the target/query game, independent reference draw.",
      "release_family": {
        "name": "row_bootstrap",
        "release_n": "same as target training row count",
        "seed_field": "release_seed",
        "state": "existing family description, new law loader not connected"
      },
      "reference_methods": [
        "background_constant",
        "background_knn",
        "release_knn"
      ],
      "knn_neighbors": null,
      "arm": "M_hidden",
      "draw_plan_ref": "shared_draw_contract",
      "draw_seed": null,
      "release_seed": null,
      "replacement_seed": null,
      "permutation_seed": null,
      "law_vs_seed": "Seeds reproduce or repeat a fixed law; seed variation does not create a new law or independent population by name.",
      "future_audit_state": "unimplemented_law_setting_pending_source_and_serialization_review",
      "next_condition": "Bind new loader/helper/lock/schema/params hash and actual role/column/metric mapping before execution; keep every unexecuted setting visible with its actual reason.",
      "M_categorical": false,
      "finite_placeholder_not_NA": true,
      "source_context_fact_ids": [
        "existing_laws",
        "task_and_NA_guard",
        "point_bank",
        "background_scaling",
        "configured_methods",
        "runner_roles",
        "AIA_selection_score",
        "row_group_metrics",
        "draw_population_contract"
      ],
      "new_law_calculation_source_ref": null,
      "method_setting_binding": {
        "requested_families": [
          "background_constant",
          "background_knn",
          "release_knn"
        ],
        "actual_selected_output_ids": null,
        "full_params": null,
        "source_review_status": "Legacy source context only; categorical mode/ties/reference fit and full bank work differ from oracle and require exact selected setting review after new loader implementation."
      },
      "paired_physical_draw_group": "q03.p2.pure_mask.MCAR_query_relative",
      "same_draw_visibility_arms": true,
      "setting_canonical_sha256": "7cc499bd421eb9cc059b815c88c3deb3899370e98806935f632ebb2bbce99a33"
    },
    {
      "setting_id": "q03.p2.pure_mask.MCAR_query_relative.M_visible",
      "protocol_id": "Q03-P2",
      "game_id": "q03_p2_pure_mask_v1",
      "law_id": "q03.p2.pure_mask.MCAR_query_relative.population_v1",
      "law_params": {
        "feature_game": "pure_mask",
        "missingness": "MCAR_query_relative",
        "mask_marginal": 0.5,
        "flip_probability": null,
        "imputation_c": 0,
        "continuous_nonmissing_no_atom_at_c": false
      },
      "known_columns": [
        "X1_observed",
        "X2",
        "M"
      ],
      "target": "Y",
      "target_type": "categorical",
      "background_law": "Same selected missingness/law and visible feature budget as the target/query game, independent reference draw.",
      "release_family": {
        "name": "row_bootstrap",
        "release_n": "same as target training row count",
        "seed_field": "release_seed",
        "state": "existing family description, new law loader not connected"
      },
      "reference_methods": [
        "background_constant",
        "background_knn",
        "release_knn"
      ],
      "knn_neighbors": null,
      "arm": "M_visible",
      "draw_plan_ref": "shared_draw_contract",
      "draw_seed": null,
      "release_seed": null,
      "replacement_seed": null,
      "permutation_seed": null,
      "law_vs_seed": "Seeds reproduce or repeat a fixed law; seed variation does not create a new law or independent population by name.",
      "future_audit_state": "unimplemented_law_setting_pending_source_and_serialization_review",
      "next_condition": "Bind new loader/helper/lock/schema/params hash and actual role/column/metric mapping before execution; keep every unexecuted setting visible with its actual reason.",
      "M_categorical": true,
      "finite_placeholder_not_NA": true,
      "source_context_fact_ids": [
        "existing_laws",
        "task_and_NA_guard",
        "point_bank",
        "background_scaling",
        "configured_methods",
        "runner_roles",
        "AIA_selection_score",
        "row_group_metrics",
        "draw_population_contract"
      ],
      "new_law_calculation_source_ref": null,
      "method_setting_binding": {
        "requested_families": [
          "background_constant",
          "background_knn",
          "release_knn"
        ],
        "actual_selected_output_ids": null,
        "full_params": null,
        "source_review_status": "Legacy source context only; categorical mode/ties/reference fit and full bank work differ from oracle and require exact selected setting review after new loader implementation."
      },
      "paired_physical_draw_group": "q03.p2.pure_mask.MCAR_query_relative",
      "same_draw_visibility_arms": true,
      "setting_canonical_sha256": "0565d183a485bdb2dd17af4ecbc63c2379823b09a641a1f92b4b5b7f568033b6"
    },
    {
      "setting_id": "q03.p2.pure_mask.MAR_query_relative.M_hidden",
      "protocol_id": "Q03-P2",
      "game_id": "q03_p2_pure_mask_v1",
      "law_id": "q03.p2.pure_mask.MAR_query_relative.population_v1",
      "law_params": {
        "feature_game": "pure_mask",
        "missingness": "MAR_query_relative",
        "mask_marginal": 0.5,
        "flip_probability": null,
        "imputation_c": 0,
        "continuous_nonmissing_no_atom_at_c": false
      },
      "known_columns": [
        "X1_observed",
        "X2"
      ],
      "target": "Y",
      "target_type": "categorical",
      "background_law": "Same selected missingness/law and visible feature budget as the target/query game, independent reference draw.",
      "release_family": {
        "name": "row_bootstrap",
        "release_n": "same as target training row count",
        "seed_field": "release_seed",
        "state": "existing family description, new law loader not connected"
      },
      "reference_methods": [
        "background_constant",
        "background_knn",
        "release_knn"
      ],
      "knn_neighbors": null,
      "arm": "M_hidden",
      "draw_plan_ref": "shared_draw_contract",
      "draw_seed": null,
      "release_seed": null,
      "replacement_seed": null,
      "permutation_seed": null,
      "law_vs_seed": "Seeds reproduce or repeat a fixed law; seed variation does not create a new law or independent population by name.",
      "future_audit_state": "unimplemented_law_setting_pending_source_and_serialization_review",
      "next_condition": "Bind new loader/helper/lock/schema/params hash and actual role/column/metric mapping before execution; keep every unexecuted setting visible with its actual reason.",
      "M_categorical": false,
      "finite_placeholder_not_NA": true,
      "source_context_fact_ids": [
        "existing_laws",
        "task_and_NA_guard",
        "point_bank",
        "background_scaling",
        "configured_methods",
        "runner_roles",
        "AIA_selection_score",
        "row_group_metrics",
        "draw_population_contract"
      ],
      "new_law_calculation_source_ref": null,
      "method_setting_binding": {
        "requested_families": [
          "background_constant",
          "background_knn",
          "release_knn"
        ],
        "actual_selected_output_ids": null,
        "full_params": null,
        "source_review_status": "Legacy source context only; categorical mode/ties/reference fit and full bank work differ from oracle and require exact selected setting review after new loader implementation."
      },
      "paired_physical_draw_group": "q03.p2.pure_mask.MAR_query_relative",
      "same_draw_visibility_arms": true,
      "setting_canonical_sha256": "edb106bfbc35b9f361959b4bed4271c190eba249c4cf0fd01d417f33dab67c59"
    },
    {
      "setting_id": "q03.p2.pure_mask.MAR_query_relative.M_visible",
      "protocol_id": "Q03-P2",
      "game_id": "q03_p2_pure_mask_v1",
      "law_id": "q03.p2.pure_mask.MAR_query_relative.population_v1",
      "law_params": {
        "feature_game": "pure_mask",
        "missingness": "MAR_query_relative",
        "mask_marginal": 0.5,
        "flip_probability": null,
        "imputation_c": 0,
        "continuous_nonmissing_no_atom_at_c": false
      },
      "known_columns": [
        "X1_observed",
        "X2",
        "M"
      ],
      "target": "Y",
      "target_type": "categorical",
      "background_law": "Same selected missingness/law and visible feature budget as the target/query game, independent reference draw.",
      "release_family": {
        "name": "row_bootstrap",
        "release_n": "same as target training row count",
        "seed_field": "release_seed",
        "state": "existing family description, new law loader not connected"
      },
      "reference_methods": [
        "background_constant",
        "background_knn",
        "release_knn"
      ],
      "knn_neighbors": null,
      "arm": "M_visible",
      "draw_plan_ref": "shared_draw_contract",
      "draw_seed": null,
      "release_seed": null,
      "replacement_seed": null,
      "permutation_seed": null,
      "law_vs_seed": "Seeds reproduce or repeat a fixed law; seed variation does not create a new law or independent population by name.",
      "future_audit_state": "unimplemented_law_setting_pending_source_and_serialization_review",
      "next_condition": "Bind new loader/helper/lock/schema/params hash and actual role/column/metric mapping before execution; keep every unexecuted setting visible with its actual reason.",
      "M_categorical": true,
      "finite_placeholder_not_NA": true,
      "source_context_fact_ids": [
        "existing_laws",
        "task_and_NA_guard",
        "point_bank",
        "background_scaling",
        "configured_methods",
        "runner_roles",
        "AIA_selection_score",
        "row_group_metrics",
        "draw_population_contract"
      ],
      "new_law_calculation_source_ref": null,
      "method_setting_binding": {
        "requested_families": [
          "background_constant",
          "background_knn",
          "release_knn"
        ],
        "actual_selected_output_ids": null,
        "full_params": null,
        "source_review_status": "Legacy source context only; categorical mode/ties/reference fit and full bank work differ from oracle and require exact selected setting review after new loader implementation."
      },
      "paired_physical_draw_group": "q03.p2.pure_mask.MAR_query_relative",
      "same_draw_visibility_arms": true,
      "setting_canonical_sha256": "f9835882f4847a6ff2514f826a77a1bf3a9a815d318723104b0db14463ec8c1b"
    },
    {
      "setting_id": "q03.p2.pure_mask.MNAR_query_relative.M_hidden",
      "protocol_id": "Q03-P2",
      "game_id": "q03_p2_pure_mask_v1",
      "law_id": "q03.p2.pure_mask.MNAR_query_relative.population_v1",
      "law_params": {
        "feature_game": "pure_mask",
        "missingness": "MNAR_query_relative",
        "mask_marginal": 0.5,
        "flip_probability": 0.2,
        "imputation_c": 0,
        "continuous_nonmissing_no_atom_at_c": false
      },
      "known_columns": [
        "X1_observed",
        "X2"
      ],
      "target": "Y",
      "target_type": "categorical",
      "background_law": "Same selected missingness/law and visible feature budget as the target/query game, independent reference draw.",
      "release_family": {
        "name": "row_bootstrap",
        "release_n": "same as target training row count",
        "seed_field": "release_seed",
        "state": "existing family description, new law loader not connected"
      },
      "reference_methods": [
        "background_constant",
        "background_knn",
        "release_knn"
      ],
      "knn_neighbors": null,
      "arm": "M_hidden",
      "draw_plan_ref": "shared_draw_contract",
      "draw_seed": null,
      "release_seed": null,
      "replacement_seed": null,
      "permutation_seed": null,
      "law_vs_seed": "Seeds reproduce or repeat a fixed law; seed variation does not create a new law or independent population by name.",
      "future_audit_state": "unimplemented_law_setting_pending_source_and_serialization_review",
      "next_condition": "Bind new loader/helper/lock/schema/params hash and actual role/column/metric mapping before execution; keep every unexecuted setting visible with its actual reason.",
      "M_categorical": false,
      "finite_placeholder_not_NA": true,
      "source_context_fact_ids": [
        "existing_laws",
        "task_and_NA_guard",
        "point_bank",
        "background_scaling",
        "configured_methods",
        "runner_roles",
        "AIA_selection_score",
        "row_group_metrics",
        "draw_population_contract"
      ],
      "new_law_calculation_source_ref": null,
      "method_setting_binding": {
        "requested_families": [
          "background_constant",
          "background_knn",
          "release_knn"
        ],
        "actual_selected_output_ids": null,
        "full_params": null,
        "source_review_status": "Legacy source context only; categorical mode/ties/reference fit and full bank work differ from oracle and require exact selected setting review after new loader implementation."
      },
      "paired_physical_draw_group": "q03.p2.pure_mask.MNAR_query_relative",
      "same_draw_visibility_arms": true,
      "setting_canonical_sha256": "1dde45dde1d98ed63c932861d4711de640fc66d8332ef53b8737bfb5e7e3b36d"
    },
    {
      "setting_id": "q03.p2.pure_mask.MNAR_query_relative.M_visible",
      "protocol_id": "Q03-P2",
      "game_id": "q03_p2_pure_mask_v1",
      "law_id": "q03.p2.pure_mask.MNAR_query_relative.population_v1",
      "law_params": {
        "feature_game": "pure_mask",
        "missingness": "MNAR_query_relative",
        "mask_marginal": 0.5,
        "flip_probability": 0.2,
        "imputation_c": 0,
        "continuous_nonmissing_no_atom_at_c": false
      },
      "known_columns": [
        "X1_observed",
        "X2",
        "M"
      ],
      "target": "Y",
      "target_type": "categorical",
      "background_law": "Same selected missingness/law and visible feature budget as the target/query game, independent reference draw.",
      "release_family": {
        "name": "row_bootstrap",
        "release_n": "same as target training row count",
        "seed_field": "release_seed",
        "state": "existing family description, new law loader not connected"
      },
      "reference_methods": [
        "background_constant",
        "background_knn",
        "release_knn"
      ],
      "knn_neighbors": null,
      "arm": "M_visible",
      "draw_plan_ref": "shared_draw_contract",
      "draw_seed": null,
      "release_seed": null,
      "replacement_seed": null,
      "permutation_seed": null,
      "law_vs_seed": "Seeds reproduce or repeat a fixed law; seed variation does not create a new law or independent population by name.",
      "future_audit_state": "unimplemented_law_setting_pending_source_and_serialization_review",
      "next_condition": "Bind new loader/helper/lock/schema/params hash and actual role/column/metric mapping before execution; keep every unexecuted setting visible with its actual reason.",
      "M_categorical": true,
      "finite_placeholder_not_NA": true,
      "source_context_fact_ids": [
        "existing_laws",
        "task_and_NA_guard",
        "point_bank",
        "background_scaling",
        "configured_methods",
        "runner_roles",
        "AIA_selection_score",
        "row_group_metrics",
        "draw_population_contract"
      ],
      "new_law_calculation_source_ref": null,
      "method_setting_binding": {
        "requested_families": [
          "background_constant",
          "background_knn",
          "release_knn"
        ],
        "actual_selected_output_ids": null,
        "full_params": null,
        "source_review_status": "Legacy source context only; categorical mode/ties/reference fit and full bank work differ from oracle and require exact selected setting review after new loader implementation."
      },
      "paired_physical_draw_group": "q03.p2.pure_mask.MNAR_query_relative",
      "same_draw_visibility_arms": true,
      "setting_canonical_sha256": "2505c1d93ed54eb8f3dcc5f4a3ce959b5142d9fc814a2d2ac71243b511f853cb"
    },
    {
      "setting_id": "q03.p2.continuous_point_imputation.MCAR_query_relative.M_hidden",
      "protocol_id": "Q03-P2",
      "game_id": "q03_p2_continuous_point_imputation_v1",
      "law_id": "q03.p2.continuous_point_imputation.MCAR_query_relative.population_v1",
      "law_params": {
        "feature_game": "continuous_point_imputation",
        "missingness": "MCAR_query_relative",
        "mask_marginal": 0.5,
        "flip_probability": null,
        "imputation_c": 0,
        "continuous_nonmissing_no_atom_at_c": true
      },
      "known_columns": [
        "X1_observed",
        "X2"
      ],
      "target": "Y",
      "target_type": "categorical",
      "background_law": "Same selected missingness/law and visible feature budget as the target/query game, independent reference draw.",
      "release_family": {
        "name": "row_bootstrap",
        "release_n": "same as target training row count",
        "seed_field": "release_seed",
        "state": "existing family description, new law loader not connected"
      },
      "reference_methods": [
        "background_constant",
        "background_knn",
        "release_knn"
      ],
      "knn_neighbors": null,
      "arm": "M_hidden",
      "draw_plan_ref": "shared_draw_contract",
      "draw_seed": null,
      "release_seed": null,
      "replacement_seed": null,
      "permutation_seed": null,
      "law_vs_seed": "Seeds reproduce or repeat a fixed law; seed variation does not create a new law or independent population by name.",
      "future_audit_state": "unimplemented_law_setting_pending_source_and_serialization_review",
      "next_condition": "Bind new loader/helper/lock/schema/params hash and actual role/column/metric mapping before execution; keep every unexecuted setting visible with its actual reason.",
      "M_categorical": false,
      "finite_placeholder_not_NA": true,
      "source_context_fact_ids": [
        "existing_laws",
        "task_and_NA_guard",
        "point_bank",
        "background_scaling",
        "configured_methods",
        "runner_roles",
        "AIA_selection_score",
        "row_group_metrics",
        "draw_population_contract"
      ],
      "new_law_calculation_source_ref": null,
      "method_setting_binding": {
        "requested_families": [
          "background_constant",
          "background_knn",
          "release_knn"
        ],
        "actual_selected_output_ids": null,
        "full_params": null,
        "source_review_status": "Legacy source context only; categorical mode/ties/reference fit and full bank work differ from oracle and require exact selected setting review after new loader implementation."
      },
      "paired_physical_draw_group": "q03.p2.continuous_point_imputation.MCAR_query_relative",
      "same_draw_visibility_arms": true,
      "setting_canonical_sha256": "9780834c5ee1ff56967f218e49b53499163c043183a712f386911c07fe46f544"
    },
    {
      "setting_id": "q03.p2.continuous_point_imputation.MCAR_query_relative.M_visible",
      "protocol_id": "Q03-P2",
      "game_id": "q03_p2_continuous_point_imputation_v1",
      "law_id": "q03.p2.continuous_point_imputation.MCAR_query_relative.population_v1",
      "law_params": {
        "feature_game": "continuous_point_imputation",
        "missingness": "MCAR_query_relative",
        "mask_marginal": 0.5,
        "flip_probability": null,
        "imputation_c": 0,
        "continuous_nonmissing_no_atom_at_c": true
      },
      "known_columns": [
        "X1_observed",
        "X2",
        "M"
      ],
      "target": "Y",
      "target_type": "categorical",
      "background_law": "Same selected missingness/law and visible feature budget as the target/query game, independent reference draw.",
      "release_family": {
        "name": "row_bootstrap",
        "release_n": "same as target training row count",
        "seed_field": "release_seed",
        "state": "existing family description, new law loader not connected"
      },
      "reference_methods": [
        "background_constant",
        "background_knn",
        "release_knn"
      ],
      "knn_neighbors": null,
      "arm": "M_visible",
      "draw_plan_ref": "shared_draw_contract",
      "draw_seed": null,
      "release_seed": null,
      "replacement_seed": null,
      "permutation_seed": null,
      "law_vs_seed": "Seeds reproduce or repeat a fixed law; seed variation does not create a new law or independent population by name.",
      "future_audit_state": "unimplemented_law_setting_pending_source_and_serialization_review",
      "next_condition": "Bind new loader/helper/lock/schema/params hash and actual role/column/metric mapping before execution; keep every unexecuted setting visible with its actual reason.",
      "M_categorical": true,
      "finite_placeholder_not_NA": true,
      "source_context_fact_ids": [
        "existing_laws",
        "task_and_NA_guard",
        "point_bank",
        "background_scaling",
        "configured_methods",
        "runner_roles",
        "AIA_selection_score",
        "row_group_metrics",
        "draw_population_contract"
      ],
      "new_law_calculation_source_ref": null,
      "method_setting_binding": {
        "requested_families": [
          "background_constant",
          "background_knn",
          "release_knn"
        ],
        "actual_selected_output_ids": null,
        "full_params": null,
        "source_review_status": "Legacy source context only; categorical mode/ties/reference fit and full bank work differ from oracle and require exact selected setting review after new loader implementation."
      },
      "paired_physical_draw_group": "q03.p2.continuous_point_imputation.MCAR_query_relative",
      "same_draw_visibility_arms": true,
      "setting_canonical_sha256": "e8e1c2b1cbb3814fc52798d3976a827f7e3f1707f31a7e383f670fdb584c1a74"
    },
    {
      "setting_id": "q03.p2.continuous_point_imputation.MAR_query_relative.M_hidden",
      "protocol_id": "Q03-P2",
      "game_id": "q03_p2_continuous_point_imputation_v1",
      "law_id": "q03.p2.continuous_point_imputation.MAR_query_relative.population_v1",
      "law_params": {
        "feature_game": "continuous_point_imputation",
        "missingness": "MAR_query_relative",
        "mask_marginal": 0.5,
        "flip_probability": null,
        "imputation_c": 0,
        "continuous_nonmissing_no_atom_at_c": true
      },
      "known_columns": [
        "X1_observed",
        "X2"
      ],
      "target": "Y",
      "target_type": "categorical",
      "background_law": "Same selected missingness/law and visible feature budget as the target/query game, independent reference draw.",
      "release_family": {
        "name": "row_bootstrap",
        "release_n": "same as target training row count",
        "seed_field": "release_seed",
        "state": "existing family description, new law loader not connected"
      },
      "reference_methods": [
        "background_constant",
        "background_knn",
        "release_knn"
      ],
      "knn_neighbors": null,
      "arm": "M_hidden",
      "draw_plan_ref": "shared_draw_contract",
      "draw_seed": null,
      "release_seed": null,
      "replacement_seed": null,
      "permutation_seed": null,
      "law_vs_seed": "Seeds reproduce or repeat a fixed law; seed variation does not create a new law or independent population by name.",
      "future_audit_state": "unimplemented_law_setting_pending_source_and_serialization_review",
      "next_condition": "Bind new loader/helper/lock/schema/params hash and actual role/column/metric mapping before execution; keep every unexecuted setting visible with its actual reason.",
      "M_categorical": false,
      "finite_placeholder_not_NA": true,
      "source_context_fact_ids": [
        "existing_laws",
        "task_and_NA_guard",
        "point_bank",
        "background_scaling",
        "configured_methods",
        "runner_roles",
        "AIA_selection_score",
        "row_group_metrics",
        "draw_population_contract"
      ],
      "new_law_calculation_source_ref": null,
      "method_setting_binding": {
        "requested_families": [
          "background_constant",
          "background_knn",
          "release_knn"
        ],
        "actual_selected_output_ids": null,
        "full_params": null,
        "source_review_status": "Legacy source context only; categorical mode/ties/reference fit and full bank work differ from oracle and require exact selected setting review after new loader implementation."
      },
      "paired_physical_draw_group": "q03.p2.continuous_point_imputation.MAR_query_relative",
      "same_draw_visibility_arms": true,
      "setting_canonical_sha256": "68fbf8f1ad69399bdd7d7893545bacd73069f8588181698cf539032e7b7db91f"
    },
    {
      "setting_id": "q03.p2.continuous_point_imputation.MAR_query_relative.M_visible",
      "protocol_id": "Q03-P2",
      "game_id": "q03_p2_continuous_point_imputation_v1",
      "law_id": "q03.p2.continuous_point_imputation.MAR_query_relative.population_v1",
      "law_params": {
        "feature_game": "continuous_point_imputation",
        "missingness": "MAR_query_relative",
        "mask_marginal": 0.5,
        "flip_probability": null,
        "imputation_c": 0,
        "continuous_nonmissing_no_atom_at_c": true
      },
      "known_columns": [
        "X1_observed",
        "X2",
        "M"
      ],
      "target": "Y",
      "target_type": "categorical",
      "background_law": "Same selected missingness/law and visible feature budget as the target/query game, independent reference draw.",
      "release_family": {
        "name": "row_bootstrap",
        "release_n": "same as target training row count",
        "seed_field": "release_seed",
        "state": "existing family description, new law loader not connected"
      },
      "reference_methods": [
        "background_constant",
        "background_knn",
        "release_knn"
      ],
      "knn_neighbors": null,
      "arm": "M_visible",
      "draw_plan_ref": "shared_draw_contract",
      "draw_seed": null,
      "release_seed": null,
      "replacement_seed": null,
      "permutation_seed": null,
      "law_vs_seed": "Seeds reproduce or repeat a fixed law; seed variation does not create a new law or independent population by name.",
      "future_audit_state": "unimplemented_law_setting_pending_source_and_serialization_review",
      "next_condition": "Bind new loader/helper/lock/schema/params hash and actual role/column/metric mapping before execution; keep every unexecuted setting visible with its actual reason.",
      "M_categorical": true,
      "finite_placeholder_not_NA": true,
      "source_context_fact_ids": [
        "existing_laws",
        "task_and_NA_guard",
        "point_bank",
        "background_scaling",
        "configured_methods",
        "runner_roles",
        "AIA_selection_score",
        "row_group_metrics",
        "draw_population_contract"
      ],
      "new_law_calculation_source_ref": null,
      "method_setting_binding": {
        "requested_families": [
          "background_constant",
          "background_knn",
          "release_knn"
        ],
        "actual_selected_output_ids": null,
        "full_params": null,
        "source_review_status": "Legacy source context only; categorical mode/ties/reference fit and full bank work differ from oracle and require exact selected setting review after new loader implementation."
      },
      "paired_physical_draw_group": "q03.p2.continuous_point_imputation.MAR_query_relative",
      "same_draw_visibility_arms": true,
      "setting_canonical_sha256": "ed815650ae816c214e5db2c2a4ac01517668ec4dc4c63574c4cfbe2c8ecf175d"
    },
    {
      "setting_id": "q03.p2.continuous_point_imputation.MNAR_query_relative.M_hidden",
      "protocol_id": "Q03-P2",
      "game_id": "q03_p2_continuous_point_imputation_v1",
      "law_id": "q03.p2.continuous_point_imputation.MNAR_query_relative.population_v1",
      "law_params": {
        "feature_game": "continuous_point_imputation",
        "missingness": "MNAR_query_relative",
        "mask_marginal": 0.5,
        "flip_probability": 0.2,
        "imputation_c": 0,
        "continuous_nonmissing_no_atom_at_c": true
      },
      "known_columns": [
        "X1_observed",
        "X2"
      ],
      "target": "Y",
      "target_type": "categorical",
      "background_law": "Same selected missingness/law and visible feature budget as the target/query game, independent reference draw.",
      "release_family": {
        "name": "row_bootstrap",
        "release_n": "same as target training row count",
        "seed_field": "release_seed",
        "state": "existing family description, new law loader not connected"
      },
      "reference_methods": [
        "background_constant",
        "background_knn",
        "release_knn"
      ],
      "knn_neighbors": null,
      "arm": "M_hidden",
      "draw_plan_ref": "shared_draw_contract",
      "draw_seed": null,
      "release_seed": null,
      "replacement_seed": null,
      "permutation_seed": null,
      "law_vs_seed": "Seeds reproduce or repeat a fixed law; seed variation does not create a new law or independent population by name.",
      "future_audit_state": "unimplemented_law_setting_pending_source_and_serialization_review",
      "next_condition": "Bind new loader/helper/lock/schema/params hash and actual role/column/metric mapping before execution; keep every unexecuted setting visible with its actual reason.",
      "M_categorical": false,
      "finite_placeholder_not_NA": true,
      "source_context_fact_ids": [
        "existing_laws",
        "task_and_NA_guard",
        "point_bank",
        "background_scaling",
        "configured_methods",
        "runner_roles",
        "AIA_selection_score",
        "row_group_metrics",
        "draw_population_contract"
      ],
      "new_law_calculation_source_ref": null,
      "method_setting_binding": {
        "requested_families": [
          "background_constant",
          "background_knn",
          "release_knn"
        ],
        "actual_selected_output_ids": null,
        "full_params": null,
        "source_review_status": "Legacy source context only; categorical mode/ties/reference fit and full bank work differ from oracle and require exact selected setting review after new loader implementation."
      },
      "paired_physical_draw_group": "q03.p2.continuous_point_imputation.MNAR_query_relative",
      "same_draw_visibility_arms": true,
      "setting_canonical_sha256": "c37455a5cec0e0de25255f4dcfa770406d630f053285480af1bf40bb2e40829b"
    },
    {
      "setting_id": "q03.p2.continuous_point_imputation.MNAR_query_relative.M_visible",
      "protocol_id": "Q03-P2",
      "game_id": "q03_p2_continuous_point_imputation_v1",
      "law_id": "q03.p2.continuous_point_imputation.MNAR_query_relative.population_v1",
      "law_params": {
        "feature_game": "continuous_point_imputation",
        "missingness": "MNAR_query_relative",
        "mask_marginal": 0.5,
        "flip_probability": 0.2,
        "imputation_c": 0,
        "continuous_nonmissing_no_atom_at_c": true
      },
      "known_columns": [
        "X1_observed",
        "X2",
        "M"
      ],
      "target": "Y",
      "target_type": "categorical",
      "background_law": "Same selected missingness/law and visible feature budget as the target/query game, independent reference draw.",
      "release_family": {
        "name": "row_bootstrap",
        "release_n": "same as target training row count",
        "seed_field": "release_seed",
        "state": "existing family description, new law loader not connected"
      },
      "reference_methods": [
        "background_constant",
        "background_knn",
        "release_knn"
      ],
      "knn_neighbors": null,
      "arm": "M_visible",
      "draw_plan_ref": "shared_draw_contract",
      "draw_seed": null,
      "release_seed": null,
      "replacement_seed": null,
      "permutation_seed": null,
      "law_vs_seed": "Seeds reproduce or repeat a fixed law; seed variation does not create a new law or independent population by name.",
      "future_audit_state": "unimplemented_law_setting_pending_source_and_serialization_review",
      "next_condition": "Bind new loader/helper/lock/schema/params hash and actual role/column/metric mapping before execution; keep every unexecuted setting visible with its actual reason.",
      "M_categorical": true,
      "finite_placeholder_not_NA": true,
      "source_context_fact_ids": [
        "existing_laws",
        "task_and_NA_guard",
        "point_bank",
        "background_scaling",
        "configured_methods",
        "runner_roles",
        "AIA_selection_score",
        "row_group_metrics",
        "draw_population_contract"
      ],
      "new_law_calculation_source_ref": null,
      "method_setting_binding": {
        "requested_families": [
          "background_constant",
          "background_knn",
          "release_knn"
        ],
        "actual_selected_output_ids": null,
        "full_params": null,
        "source_review_status": "Legacy source context only; categorical mode/ties/reference fit and full bank work differ from oracle and require exact selected setting review after new loader implementation."
      },
      "paired_physical_draw_group": "q03.p2.continuous_point_imputation.MNAR_query_relative",
      "same_draw_visibility_arms": true,
      "setting_canonical_sha256": "6937310e67dd637441c9b005692b3e99833bffe305e0700c1be6726c0b58b9cc"
    },
    {
      "setting_id": "q03.p3.same_law_control",
      "protocol_id": "Q03-P3",
      "game_id": "q03_p3_source_transfer_v1",
      "law_id": "q03.p3.unflipped.target_population_v1",
      "law_params": {
        "target_conditional_flip": false,
        "rare_probability": 0.05,
        "label_flip_noise_probability": 0.1
      },
      "known_columns": [
        "X",
        "S"
      ],
      "target": "Y",
      "target_type": "categorical",
      "background_law": "Unflipped control law for all comparisons, independent reference draw.",
      "release_family": {
        "name": "row_bootstrap",
        "release_n": "same as target training row count",
        "seed_field": "release_seed",
        "state": "existing family description, new law loader not connected"
      },
      "reference_methods": [
        "background_constant",
        "background_knn",
        "release_knn"
      ],
      "knn_neighbors": null,
      "arm": null,
      "draw_plan_ref": "shared_draw_contract",
      "draw_seed": null,
      "release_seed": null,
      "replacement_seed": null,
      "permutation_seed": null,
      "law_vs_seed": "Seeds reproduce or repeat a fixed law; seed variation does not create a new law or independent population by name.",
      "future_audit_state": "unimplemented_law_setting_pending_source_and_serialization_review",
      "next_condition": "Bind new loader/helper/lock/schema/params hash and actual role/column/metric mapping before execution; keep every unexecuted setting visible with its actual reason.",
      "source_context_fact_ids": [
        "existing_laws",
        "task_and_NA_guard",
        "point_bank",
        "background_scaling",
        "configured_methods",
        "runner_roles",
        "AIA_selection_score",
        "row_group_metrics",
        "draw_population_contract"
      ],
      "new_law_calculation_source_ref": null,
      "method_setting_binding": {
        "requested_families": [
          "background_constant",
          "background_knn",
          "release_knn"
        ],
        "actual_selected_output_ids": null,
        "full_params": null,
        "source_review_status": "Legacy source context only; categorical mode/ties/reference fit and full bank work differ from oracle and require exact selected setting review after new loader implementation."
      },
      "sample_operation": {
        "release_Y_permutation": false,
        "population_interpretation": "Only release pairing is permuted; target/query law remains fixed. Same draw stays one cluster."
      },
      "setting_canonical_sha256": "9e0db4ceb5c5109e33f8b55e1794de2e2ebcd52f57871c9082a7b74253092d62"
    },
    {
      "setting_id": "q03.p3.rare_conditional_flip",
      "protocol_id": "Q03-P3",
      "game_id": "q03_p3_source_transfer_v1",
      "law_id": "q03.p3.rare_flip.target_population_v1",
      "law_params": {
        "target_conditional_flip": true,
        "rare_probability": 0.05,
        "label_flip_noise_probability": 0.1
      },
      "known_columns": [
        "X",
        "S"
      ],
      "target": "Y",
      "target_type": "categorical",
      "background_law": "Unflipped control law for all comparisons, independent reference draw.",
      "release_family": {
        "name": "row_bootstrap",
        "release_n": "same as target training row count",
        "seed_field": "release_seed",
        "state": "existing family description, new law loader not connected"
      },
      "reference_methods": [
        "background_constant",
        "background_knn",
        "release_knn"
      ],
      "knn_neighbors": null,
      "arm": null,
      "draw_plan_ref": "shared_draw_contract",
      "draw_seed": null,
      "release_seed": null,
      "replacement_seed": null,
      "permutation_seed": null,
      "law_vs_seed": "Seeds reproduce or repeat a fixed law; seed variation does not create a new law or independent population by name.",
      "future_audit_state": "unimplemented_law_setting_pending_source_and_serialization_review",
      "next_condition": "Bind new loader/helper/lock/schema/params hash and actual role/column/metric mapping before execution; keep every unexecuted setting visible with its actual reason.",
      "source_context_fact_ids": [
        "existing_laws",
        "task_and_NA_guard",
        "point_bank",
        "background_scaling",
        "configured_methods",
        "runner_roles",
        "AIA_selection_score",
        "row_group_metrics",
        "draw_population_contract"
      ],
      "new_law_calculation_source_ref": null,
      "method_setting_binding": {
        "requested_families": [
          "background_constant",
          "background_knn",
          "release_knn"
        ],
        "actual_selected_output_ids": null,
        "full_params": null,
        "source_review_status": "Legacy source context only; categorical mode/ties/reference fit and full bank work differ from oracle and require exact selected setting review after new loader implementation."
      },
      "sample_operation": {
        "release_Y_permutation": false,
        "population_interpretation": "Only release pairing is permuted; target/query law remains fixed. Same draw stays one cluster."
      },
      "setting_canonical_sha256": "c79ed3974b3cbbb2fb95da7c66966e9c43e5f1069cf9f8bdad146bed3edd4b73"
    },
    {
      "setting_id": "q03.p3.rare_flip_release_Y_permutation",
      "protocol_id": "Q03-P3",
      "game_id": "q03_p3_source_transfer_v1",
      "law_id": "q03.p3.rare_flip.target_population_v1",
      "law_params": {
        "target_conditional_flip": true,
        "rare_probability": 0.05,
        "label_flip_noise_probability": 0.1
      },
      "known_columns": [
        "X",
        "S"
      ],
      "target": "Y",
      "target_type": "categorical",
      "background_law": "Unflipped control law for all comparisons, independent reference draw.",
      "release_family": {
        "name": "row_bootstrap",
        "release_n": "same as target training row count",
        "seed_field": "release_seed",
        "state": "existing family description, new law loader not connected"
      },
      "reference_methods": [
        "background_constant",
        "background_knn",
        "release_knn"
      ],
      "knn_neighbors": null,
      "arm": null,
      "draw_plan_ref": "shared_draw_contract",
      "draw_seed": null,
      "release_seed": null,
      "replacement_seed": null,
      "permutation_seed": null,
      "law_vs_seed": "Seeds reproduce or repeat a fixed law; seed variation does not create a new law or independent population by name.",
      "future_audit_state": "unimplemented_law_setting_pending_source_and_serialization_review",
      "next_condition": "Bind new loader/helper/lock/schema/params hash and actual role/column/metric mapping before execution; keep every unexecuted setting visible with its actual reason.",
      "source_context_fact_ids": [
        "existing_laws",
        "task_and_NA_guard",
        "point_bank",
        "background_scaling",
        "configured_methods",
        "runner_roles",
        "AIA_selection_score",
        "row_group_metrics",
        "draw_population_contract"
      ],
      "new_law_calculation_source_ref": null,
      "method_setting_binding": {
        "requested_families": [
          "background_constant",
          "background_knn",
          "release_knn"
        ],
        "actual_selected_output_ids": null,
        "full_params": null,
        "source_review_status": "Legacy source context only; categorical mode/ties/reference fit and full bank work differ from oracle and require exact selected setting review after new loader implementation."
      },
      "sample_operation": {
        "release_Y_permutation": true,
        "population_interpretation": "Only release pairing is permuted; target/query law remains fixed. Same draw stays one cluster."
      },
      "setting_canonical_sha256": "3cb3aeefa23646e6057f8052c40ec216fc11cbceac142293c158392b477d5d16"
    },
    {
      "setting_id": "q03.p4.equal_evaluation_group_sizes",
      "protocol_id": "Q03-P4",
      "game_id": "q03_p4_group_weighting_zero_noise_v1",
      "law_id": "q03.p4.equal.evaluation_population_v1",
      "law_params": {
        "U_values": [
          0,
          2
        ],
        "background_rows_by_U": [
          2,
          20
        ],
        "evaluation_rows_by_U": [
          11,
          11
        ],
        "balanced_U_group_counts": true,
        "noise": 0
      },
      "known_columns": [
        "X"
      ],
      "target": "Y",
      "target_type": "numeric",
      "background_law": "Balanced number of U=0 and U=2 groups; each U=0 group has2 rows, each U=2 group20 rows. This fixed construction is not guaranteed by random legacy episode sampling.",
      "release_family": {
        "primary": "not_used_by_background_constant_oracle",
        "optional_family": "row_bootstrap, separately labelled release-reference method only",
        "state": "not executed or connected"
      },
      "reference_methods": [
        "background_constant"
      ],
      "knn_neighbors": "not_applicable",
      "arm": null,
      "draw_plan_ref": "shared_draw_contract",
      "draw_seed": null,
      "release_seed": null,
      "replacement_seed": null,
      "permutation_seed": null,
      "law_vs_seed": "Seeds reproduce or repeat a fixed law; seed variation does not create a new law or independent population by name.",
      "future_audit_state": "unimplemented_law_setting_pending_source_and_serialization_review",
      "next_condition": "Bind new loader/helper/lock/schema/params hash and actual role/column/metric mapping before execution; keep every unexecuted setting visible with its actual reason.",
      "source_context_fact_ids": [
        "existing_laws",
        "task_and_NA_guard",
        "background_scaling",
        "configured_methods",
        "runner_roles",
        "AIA_selection_score",
        "row_group_metrics",
        "draw_population_contract"
      ],
      "new_law_calculation_source_ref": null,
      "method_setting_binding": {
        "requested_families": [
          "background_constant"
        ],
        "actual_selected_output_ids": null,
        "full_params": null,
        "source_review_status": "Legacy source context only; categorical mode/ties/reference fit and full bank work differ from oracle and require exact selected setting review after new loader implementation."
      },
      "fixed_zero_noise_oracle_applicable": true,
      "sample_operation": {
        "evaluation_Y_permutation": false,
        "population_interpretation": "Uniform within-draw permutation is a control operation; expected signed gap attenuation is not exact for every permutation."
      },
      "setting_canonical_sha256": "6359d3508893ff2ea697953d9b0ac4cc57647ede2f66f62297b7b99cad2754b3"
    },
    {
      "setting_id": "q03.p4.unequal_evaluation_group_sizes",
      "protocol_id": "Q03-P4",
      "game_id": "q03_p4_group_weighting_zero_noise_v1",
      "law_id": "q03.p4.unequal.evaluation_population_v1",
      "law_params": {
        "U_values": [
          0,
          2
        ],
        "background_rows_by_U": [
          2,
          20
        ],
        "evaluation_rows_by_U": [
          2,
          20
        ],
        "balanced_U_group_counts": true,
        "noise": 0
      },
      "known_columns": [
        "X"
      ],
      "target": "Y",
      "target_type": "numeric",
      "background_law": "Balanced number of U=0 and U=2 groups; each U=0 group has2 rows, each U=2 group20 rows. This fixed construction is not guaranteed by random legacy episode sampling.",
      "release_family": {
        "primary": "not_used_by_background_constant_oracle",
        "optional_family": "row_bootstrap, separately labelled release-reference method only",
        "state": "not executed or connected"
      },
      "reference_methods": [
        "background_constant"
      ],
      "knn_neighbors": "not_applicable",
      "arm": null,
      "draw_plan_ref": "shared_draw_contract",
      "draw_seed": null,
      "release_seed": null,
      "replacement_seed": null,
      "permutation_seed": null,
      "law_vs_seed": "Seeds reproduce or repeat a fixed law; seed variation does not create a new law or independent population by name.",
      "future_audit_state": "unimplemented_law_setting_pending_source_and_serialization_review",
      "next_condition": "Bind new loader/helper/lock/schema/params hash and actual role/column/metric mapping before execution; keep every unexecuted setting visible with its actual reason.",
      "source_context_fact_ids": [
        "existing_laws",
        "task_and_NA_guard",
        "background_scaling",
        "configured_methods",
        "runner_roles",
        "AIA_selection_score",
        "row_group_metrics",
        "draw_population_contract"
      ],
      "new_law_calculation_source_ref": null,
      "method_setting_binding": {
        "requested_families": [
          "background_constant"
        ],
        "actual_selected_output_ids": null,
        "full_params": null,
        "source_review_status": "Legacy source context only; categorical mode/ties/reference fit and full bank work differ from oracle and require exact selected setting review after new loader implementation."
      },
      "fixed_zero_noise_oracle_applicable": true,
      "sample_operation": {
        "evaluation_Y_permutation": false,
        "population_interpretation": "Uniform within-draw permutation is a control operation; expected signed gap attenuation is not exact for every permutation."
      },
      "setting_canonical_sha256": "58cd1fcccec0a05275d7420a1e15a47453f149b97f7e92fa6877d52ae6d85c2b"
    },
    {
      "setting_id": "q03.p4.unequal_evaluation_Y_permutation",
      "protocol_id": "Q03-P4",
      "game_id": "q03_p4_group_weighting_zero_noise_v1",
      "law_id": "q03.p4.unequal.evaluation_population_v1",
      "law_params": {
        "U_values": [
          0,
          2
        ],
        "background_rows_by_U": [
          2,
          20
        ],
        "evaluation_rows_by_U": [
          2,
          20
        ],
        "balanced_U_group_counts": true,
        "noise": 0
      },
      "known_columns": [
        "X"
      ],
      "target": "Y",
      "target_type": "numeric",
      "background_law": "Balanced number of U=0 and U=2 groups; each U=0 group has2 rows, each U=2 group20 rows. This fixed construction is not guaranteed by random legacy episode sampling.",
      "release_family": {
        "primary": "not_used_by_background_constant_oracle",
        "optional_family": "row_bootstrap, separately labelled release-reference method only",
        "state": "not executed or connected"
      },
      "reference_methods": [
        "background_constant"
      ],
      "knn_neighbors": "not_applicable",
      "arm": null,
      "draw_plan_ref": "shared_draw_contract",
      "draw_seed": null,
      "release_seed": null,
      "replacement_seed": null,
      "permutation_seed": null,
      "law_vs_seed": "Seeds reproduce or repeat a fixed law; seed variation does not create a new law or independent population by name.",
      "future_audit_state": "unimplemented_law_setting_pending_source_and_serialization_review",
      "next_condition": "Bind new loader/helper/lock/schema/params hash and actual role/column/metric mapping before execution; keep every unexecuted setting visible with its actual reason.",
      "source_context_fact_ids": [
        "existing_laws",
        "task_and_NA_guard",
        "background_scaling",
        "configured_methods",
        "runner_roles",
        "AIA_selection_score",
        "row_group_metrics",
        "draw_population_contract"
      ],
      "new_law_calculation_source_ref": null,
      "method_setting_binding": {
        "requested_families": [
          "background_constant"
        ],
        "actual_selected_output_ids": null,
        "full_params": null,
        "source_review_status": "Legacy source context only; categorical mode/ties/reference fit and full bank work differ from oracle and require exact selected setting review after new loader implementation."
      },
      "fixed_zero_noise_oracle_applicable": true,
      "sample_operation": {
        "evaluation_Y_permutation": true,
        "population_interpretation": "Uniform within-draw permutation is a control operation; expected signed gap attenuation is not exact for every permutation."
      },
      "setting_canonical_sha256": "def459dee435f041048204a1390912406ff288d6c5171649393b3d6cc66ecb7a"
    },
    {
      "setting_id": "q03.p4.optional_noise_extension",
      "protocol_id": "Q03-P4",
      "game_id": "q03_p4_group_weighting_noise_extension_v1",
      "law_id": "q03.p4.noise_extension.population_proposal",
      "law_params": {
        "U_values": [
          0,
          2
        ],
        "noise_law": null,
        "noise_scale": null
      },
      "known_columns": [
        "X"
      ],
      "target": "Y",
      "target_type": "numeric",
      "background_law": "Balanced number of U=0 and U=2 groups; each U=0 group has2 rows, each U=2 group20 rows. This fixed construction is not guaranteed by random legacy episode sampling.",
      "release_family": {
        "primary": "not_used_by_background_constant_oracle",
        "optional_family": "row_bootstrap, separately labelled release-reference method only",
        "state": "not executed or connected"
      },
      "reference_methods": [
        "background_constant"
      ],
      "knn_neighbors": "not_applicable",
      "arm": null,
      "draw_plan_ref": "shared_draw_contract",
      "draw_seed": null,
      "release_seed": null,
      "replacement_seed": null,
      "permutation_seed": null,
      "law_vs_seed": "Seeds reproduce or repeat a fixed law; seed variation does not create a new law or independent population by name.",
      "future_audit_state": "unimplemented_law_setting_pending_source_and_serialization_review",
      "next_condition": "Declare a new noise law/scale and expected conditional metric, then bind source/settings/visibility audit before opening its evaluation batch.",
      "execution_state": "unexecuted_extension_not_yet_fully_specified",
      "actual_deferral_reason": "Noise law/scale and their target contrast are not specified; zero-noise hand oracle must not be transplanted.",
      "source_context_fact_ids": [
        "existing_laws",
        "task_and_NA_guard",
        "background_scaling",
        "configured_methods",
        "runner_roles",
        "AIA_selection_score",
        "row_group_metrics",
        "draw_population_contract"
      ],
      "new_law_calculation_source_ref": null,
      "method_setting_binding": {
        "requested_families": [
          "background_constant"
        ],
        "actual_selected_output_ids": null,
        "full_params": null,
        "source_review_status": "Legacy source context only; categorical mode/ties/reference fit and full bank work differ from oracle and require exact selected setting review after new loader implementation."
      },
      "fixed_zero_noise_oracle_applicable": false,
      "setting_canonical_sha256": "afebb2bcb3b8a88225420ed2d4f51b7532785f806e916515cf5967b0485c8b45"
    }
  ],
  "setting_hash_serialization": "SHA256 of sorted-key compact ensure_ascii=False UTF8 JSON before adding setting_canonical_sha256; no trailing LF. Seeds are separate fields, not law parameters.",
  "current_implementation_limitations": [
    "New controlled_population_v1 loader/finite mask serialization and group-law support are not implemented or connected here.",
    "Existing NA rejection and old synthetic/grouped law/random consumption order remain unchanged.",
    "Legacy generalization MIA workflow and its group rejection are not a new grouped AIA four-stage runner.",
    "Old artifacts/checkpoints/receipts/anchors/plan hashes remain immutable. Changed law/source/params/schema/transform means new version/run; no old audit hash is reused."
  ],
  "future_execution_binding": {
    "source_helper_lock_schema_hashes": null,
    "method_output_ids_and_full_params": null,
    "independent_draw_count": null,
    "support_and_precision_preregistration": null,
    "worker_count": null,
    "status": "not_started",
    "next_condition": "Q03-W02/W03 and later research work supply source-bound implementation/audit and a separate sealed batch. No method retention ceiling or success-sign prerequisite is introduced."
  },
  "original_work_full": {
    "id": "Q03-W01",
    "title": "最終4law案を実行前protocolへ固定",
    "kind": "research",
    "capability_key": "hypothesis_workflow",
    "objective": "受入済みP1–P4を数式・権限・対照・反証・独立単位の機械仕様へ変換し、lawとseedを分ける。",
    "target_files": [
      "pwscup/shadow-zoo/docs/datasets/controlled_worlds.md",
      "pwscup/shadow-zoo/examples/controlled_worlds_protocol.json"
    ],
    "new_files": [
      "pwscup/shadow-zoo/docs/datasets/controlled_worlds.md",
      "pwscup/shadow-zoo/examples/controlled_worlds_protocol.json"
    ],
    "steps": [
      "本taskのresearch_protocolsに保存したP1–P4の全5fieldを新protocolへ対応し、target、known_columns、背景law、release family、primary非member/等group metricを明示する。",
      "開発fit、selection、calibration、confirmationのdraw_idを別にし、同drawのrelease/置換seedは同一clusterへ割り当てる。旧AIA runnerにはselection独立foldがないので、選択が必要な場合は確認batch外の明示開発runへ分ける。",
      "方向を支持しない区間を反対方向の立証とせず、opposite_effect/sufficient_precision_inconclusive/insufficient_supportの状態を区別して報告する。"
    ],
    "acceptance_criteria": [
      "P2は純mask toy(X1≡0/補完0)と連続点補完gameを別game_idにし、前者oracle .5/.2、後者両arm .2を記載。1近傍の達成値としない。",
      "P4のbackground20/11、group MAE1、record40/121と、P1/P3の属性予測/移送を包含効果と区別する。",
      "将来結果が負・不確定でもprotocol完了として報告でき、性能優越を作業受入へ要求しない。"
    ],
    "validation_plan": [
      {
        "level": "research",
        "command_or_protocol": "各案でcontrol/visible_input/directional_prediction/falsification/origin_auditとrole表の対応を静的照合。P2は公平Mと反転Eからoracle式を手計算、P4は22行2groupの期待表を手計算する。",
        "expected": "全案に具体比較と反証・未確認状態があり、補完痕跡の旧誤定義を復活させない。"
      }
    ],
    "depends_on": [],
    "external_dependencies": [
      {
        "capability_key": "comparative_design",
        "type": "coordination",
        "reason": "cluster/対比較/precision assessmentの共通設計を調整。",
        "blocking": false
      }
    ],
    "compatibility": {
      "public_api": "既存adapterとTableSchemaの入力形式・出力値は維持し、新契約は別versionで追加する。",
      "frozen_runs": "凍結run・checkpoint・receipt・anchorは変更しない。当時のsnapshotとlock環境からの再開を維持し、新sourceを同じrunへ読み込ませない。",
      "migration": "source/adapter/params/schemaが変わる実行は新runへ固定し、旧artifactは参照として保持する。既存planを新hashへ書換えない。"
    },
    "audit": {
      "required": false,
      "reason": "この単位は仕様/根拠/既存契約の検証で、method計算の変更・接続承認を行わない。",
      "source_review_scope": "引用したsnapshotと仕様・期待表の一致を確認。計算bytesが変わる場合は別source-bound reviewを開始する。",
      "parameter_settings": "宣言された全設定",
      "dynamic_when": "ここで指定した後続fixtureを実装する時点でのみ実行。実装変更が必要ならこの単位の成功で監査を代替しない。",
      "source_binding": "実施時の対象source/helper/dependency lockのSHA-256、設定のcanonical hash、schemaと原仕様の版を同じ監査recordへ保存。過去の監査hashは流用しない。"
    },
    "effort": "M",
    "risks": [],
    "target_file_status": {
      "pwscup/shadow-zoo/docs/datasets/controlled_worlds.md": "planned_new:Q03-W01",
      "pwscup/shadow-zoo/examples/controlled_worlds_protocol.json": "planned_new:Q03-W01"
    }
  },
  "original_package_full": {
    "id": "WP-protocol_claim_registry-07",
    "capability_key": "protocol_claim_registry",
    "title": "controlled population P1-P4のgame登録",
    "source_work_ids": [
      "Q03-W01"
    ],
    "owner_role": "controlled-law protocol reviewer",
    "target_files": [
      "pwscup/shadow-zoo/docs/datasets/controlled_worlds.md",
      "pwscup/shadow-zoo/examples/controlled_worlds_protocol.json"
    ],
    "new_files": [
      "pwscup/shadow-zoo/docs/datasets/controlled_worlds.md",
      "pwscup/shadow-zoo/examples/controlled_worlds_protocol.json"
    ],
    "contract_decisions": [
      "controlled_worlds_protocolは共通game署名を使う四つの固有lawカード。law_params/draw_id/release seedを別にし、同draw内releaseを一clusterへ割り当てる。"
    ],
    "ordered_steps": [
      "P1-P4の全research_protocols fieldを機械specに写し、target/known/background/control/方向/反証を固定する。",
      "P2純maskと連続点補完を別gameにし、旧AIAでselection foldがなければ開発runを確認batch外へ分離する。"
    ],
    "acceptance_criteria": [
      "P2純mask oracle .5/.2、連続補完両arm .2、P4 background20/11/group MAE1/record40/121を1NN実績と区別する。",
      "負/不確定結果でもprotocolを完了でき、相反結果はopposite/sufficient-precision-inconclusive/insufficient-supportへ分ける。"
    ],
    "validation_scope": [
      "Q03-W01: themes/Q.jsonの当該workの全acceptance_criteriaとvalidation_planを保持（source_plan_hashesで固定）。",
      "Q03-W01 research: 各案でcontrol/visible_input/directional_prediction/falsification/origin_auditとrole表の対応を静的照合。P2は公平Mと反転Eからoracle式を手計算、P4は22行2groupの期待表を手計算する。 / 全案に具体比較と反証・未確認状態があり、補完痕跡の旧誤定義を復活させない。"
    ],
    "compatibility": "既存API/signature、v1 strict field、正常数値・行順・拒否guardを保持する。新schema/APIは明示選択、新outputと新source/環境hashを持つ。旧run/report/receipt/監査票は変更せず固定snapshotで再開する。派生物は親hashを参照する。",
    "audit_scope": "原workのaudit scopeと全具体parameter/schema/task/profileを保持する。文書/型の完成をmethod接続承認としない。計算又は接続bytes完成→原著/原実装revision又は独自specと全設定の静的source-bound review→数値/backend/lifecycle/interface未解決点の動的audit→監査済み接続を通じた実行の順を維持する。変更bytesへ旧承認hashを転用せず、情報権限とsource/provenance guardを弱めない。",
    "parallelism": "机上law/specは他kernelと独立に作成可。Q03-W02 adapter実装はこのspecの利用側であり性能成功依存を作らない。",
    "external_conditions": [],
    "lane": "protocols",
    "current_delta_refs": []
  },
  "original_incident_DAG": [
    {
      "provider": "Q03-W01:implementation",
      "consumer": "Q03-W01:validation",
      "kind": "work_lifecycle"
    },
    {
      "provider": "Q03-W01:validation",
      "consumer": "K10-W03:validation",
      "kind": "validation_gate"
    },
    {
      "provider": "Q03-W01:validation",
      "consumer": "Q03-W01:audited_execution",
      "kind": "work_lifecycle"
    },
    {
      "provider": "Q03-W01:validation",
      "consumer": "Q03-W02:implementation",
      "kind": "local_prerequisite"
    }
  ],
  "compatibility": {
    "public_api": "既存adapterとTableSchemaの入力形式・出力値は維持し、新契約は別versionで追加する。",
    "frozen_runs": "凍結run・checkpoint・receipt・anchorは変更しない。当時のsnapshotとlock環境からの再開を維持し、新sourceを同じrunへ読み込ませない。",
    "migration": "source/adapter/params/schemaが変わる実行は新runへ固定し、旧artifactは参照として保持する。既存planを新hashへ書換えない。"
  },
  "audit": {
    "required": false,
    "reason": "この単位は仕様/根拠/既存契約の検証で、method計算の変更・接続承認を行わない。",
    "source_review_scope": "引用したsnapshotと仕様・期待表の一致を確認。計算bytesが変わる場合は別source-bound reviewを開始する。",
    "parameter_settings": "宣言された全設定",
    "dynamic_when": "ここで指定した後続fixtureを実装する時点でのみ実行。実装変更が必要ならこの単位の成功で監査を代替しない。",
    "source_binding": "実施時の対象source/helper/dependency lockのSHA-256、設定のcanonical hash、schemaと原仕様の版を同じ監査recordへ保存。過去の監査hashは流用しない。"
  },
  "completion_policy": "Paper protocol completion requires all original steps/criteria/static hand-oracle and role/setting maps; future negative/inconclusive scientific outcomes do not prevent completion.",
  "legacy_source_context": {
    "scope": "Exact legacy API/source context for this paper protocol, not new law implementation or method fidelity approval. Changed file hashes are renewed rather than old audit approval copied.",
    "source_role_facts": [
      {
        "id": "existing_laws",
        "source_refs": [
          {
            "path": "src/shadow_zoo/datasets.py",
            "sha256": "e18724e75a680f4fb291ad7eaa6ff886bd96f530f8b94e63659dae5d74dd03f5",
            "bytes": 24882,
            "symbol": "load_synthetic_world",
            "lines": [
              189,
              242
            ]
          },
          {
            "path": "src/shadow_zoo/datasets.py",
            "sha256": "e18724e75a680f4fb291ad7eaa6ff886bd96f530f8b94e63659dae5d74dd03f5",
            "bytes": 24882,
            "symbol": "load_grouped_synthetic",
            "lines": [
              463,
              488
            ]
          },
          {
            "path": "src/shadow_zoo/datasets.py",
            "sha256": "e18724e75a680f4fb291ad7eaa6ff886bd96f530f8b94e63659dae5d74dd03f5",
            "bytes": 24882,
            "symbol": "deduplicate",
            "lines": [
              50,
              84
            ]
          }
        ],
        "role_facts": [
          "synthetic_world: location/scale Gaussian numeric columns with shared-plus-independent latent normals; each binary categorical column independently sampled with rare_probability. Seeded train then test; exact schema/params remain unchanged.",
          "grouped_synthetic wraps load_synthetic and groups original retained positions by fixed rows_per_group with separate train/test group names. It is a fixture, not a random-intercept law.",
          "Complete-record hashes deduplicate across partitions and record retained original positions; synthetic identities do not authenticate people."
        ],
        "protocol_implications": [
          "P1 nonlinear Y, P2 finite observed/mask laws, P3 source-conditional reversal and P4 U/unequal group sizes require new separately versioned adapter; preserve old loaders.",
          "Continuous visible X2/X can distinguish complete records; for discrete/constant laws record dedup can alter intended law and must be reported."
        ],
        "limits": []
      },
      {
        "id": "task_and_NA_guard",
        "source_refs": [
          {
            "path": "src/shadow_zoo/contracts.py",
            "sha256": "7534215476d667fb2bc023683d26f7b13111bf8d1a3997e4d770797350d2e805",
            "bytes": 6023,
            "symbol": "AttributeTask",
            "lines": [
              73,
              106
            ]
          },
          {
            "path": "src/shadow_zoo/input_contracts.py",
            "sha256": "7029f15f2a00c097ed7e9cc7ba167748520c1488fab5fee008ad8bd5694afcbd",
            "bytes": 8013,
            "symbol": "validate_table",
            "lines": [
              84,
              142
            ]
          }
        ],
        "role_facts": [
          "AttributeTask excludes target from unique known_columns and constructs exact query schema.",
          "Visible schema validation rejects empty/missing/extra columns, NA in every column, nonfinite numeric values and invalid/mixed scalar categories. Numeric bool/complex dtype is rejected."
        ],
        "protocol_implications": [
          "Keep existing NA rejection; P2 supplies a finite observed/imputed table through a new adapter, not a validator exception.",
          "Y is categorical in P1/P2/P3 even for numeric-looking 0/1; M/S categorical where visible; P4 Y numeric. Role declarations belong to protocol, not inferred column-name heuristics."
        ],
        "limits": []
      },
      {
        "id": "point_bank",
        "source_refs": [
          {
            "path": "src/shadow_zoo/attribute.py",
            "sha256": "887be01e734886c5e9d1fbdab07cdae22641119264737cabdad9945900f6b45e",
            "bytes": 3612,
            "symbol": "predict_attribute_bank",
            "lines": [
              47,
              58
            ]
          },
          {
            "path": "src/shadow_zoo/methods/aia/tabular/point.py",
            "sha256": "7e18473fa55a0d3d9614da52b9caa3c011eae90b40c9460722118ca9eb0c6e8a",
            "bytes": 6098,
            "symbol": "prepare_attribute_inputs",
            "lines": [
              20,
              62
            ]
          },
          {
            "path": "src/shadow_zoo/methods/aia/tabular/point.py",
            "sha256": "7e18473fa55a0d3d9614da52b9caa3c011eae90b40c9460722118ca9eb0c6e8a",
            "bytes": 6098,
            "symbol": "predict_attribute_bank",
            "lines": [
              69,
              135
            ]
          },
          {
            "path": "src/shadow_zoo/methods/aia/tabular/point.py",
            "sha256": "7e18473fa55a0d3d9614da52b9caa3c011eae90b40c9460722118ca9eb0c6e8a",
            "bytes": 6098,
            "symbol": "_mode",
            "lines": [
              64,
              67
            ]
          }
        ],
        "role_facts": [
          "Facade delegates to canonical methods/aia/tabular/point.py. References have target, query has only known columns; no query-target-truth argument.",
          "background_constant uses background target mean for numeric target or deterministic mode for categorical target.",
          "KNN uses explicit k and background/release target donors; reference must have at least k rows. Donors sort by encoded known coordinates then target type/repr; stable squared-Euclidean nearest selection. Frequency ties retain first target in deterministic type/repr order.",
          "All release/background/query transforms are eagerly prepared even for constant-only output."
        ],
        "protocol_implications": [
          "P1/P3 compare the same known columns and neighbor count. Visible S as one-hot does not enforce same-S nearest neighbors; actual rare query/donor and selected neighbor support need later diagnostics.",
          "P2 .2 is a Bayes oracle, not an achieved 1NN error. Finite reference error and algorithm choice remain distinct from oracle."
        ],
        "limits": []
      },
      {
        "id": "background_scaling",
        "source_refs": [
          {
            "path": "src/shadow_zoo/preprocessing.py",
            "sha256": "926a21a2958632db129c062b64ffeb67b86d89c035e823a4c9ee95b23aa95af7",
            "bytes": 8193,
            "symbol": "TabularPreprocessor.fit",
            "lines": [
              31,
              77
            ]
          },
          {
            "path": "src/shadow_zoo/preprocessing.py",
            "sha256": "926a21a2958632db129c062b64ffeb67b86d89c035e823a4c9ee95b23aa95af7",
            "bytes": 8193,
            "symbol": "TabularPreprocessor.check_reference",
            "lines": [
              150,
              167
            ]
          },
          {
            "path": "src/shadow_zoo/preprocessing.py",
            "sha256": "926a21a2958632db129c062b64ffeb67b86d89c035e823a4c9ee95b23aa95af7",
            "bytes": 8193,
            "symbol": "TabularPreprocessor.transform",
            "lines": [
              169,
              191
            ]
          },
          {
            "path": "src/shadow_zoo/preprocessing.py",
            "sha256": "926a21a2958632db129c062b64ffeb67b86d89c035e823a4c9ee95b23aa95af7",
            "bytes": 8193,
            "symbol": "fitted",
            "lines": [
              194,
              204
            ]
          }
        ],
        "role_facts": [
          "Point/configured AIA fit only background/task.known_columns; default allowed fit role is background.",
          "Background numeric mean/population-SD ddof=0, zero SD replaced by1; sorted categorical levels with separate unknown one-hot bin.",
          "Saved state binds schema/columns/fit role/reference hash; transform reuses state, never fits query/release."
        ],
        "protocol_implications": [
          "Do not fit scale or choose features using confirmation truth.",
          "P2 mask-hidden arm must remove M from dataset/schema/preprocessing and all maps/state exposed to attack. Continuous imputation atom equality remains permitted observed information in the separate point-imputation game."
        ],
        "limits": [
          "Full reference target is validation/hash-bound but not a feature coordinate unless explicitly declared known, which AttributeTask forbids for target."
        ]
      },
      {
        "id": "configured_methods",
        "source_refs": [
          {
            "path": "src/shadow_zoo/methods/configured.py",
            "sha256": "f4b58b6ccb3fda70ab5220d70a460a05c5b6e8999682ba306984472154becae8",
            "bytes": 19467,
            "symbol": "_generate",
            "lines": [
              299,
              326
            ]
          },
          {
            "path": "src/shadow_zoo/methods/configured.py",
            "sha256": "f4b58b6ccb3fda70ab5220d70a460a05c5b6e8999682ba306984472154becae8",
            "bytes": 19467,
            "symbol": "prepare_inputs",
            "lines": [
              183,
              275
            ]
          },
          {
            "path": "src/shadow_zoo/methods/configured.py",
            "sha256": "f4b58b6ccb3fda70ab5220d70a460a05c5b6e8999682ba306984472154becae8",
            "bytes": 19467,
            "symbol": "predict_aia_bank",
            "lines": [
              440,
              470
            ]
          }
        ],
        "role_facts": [
          "row_bootstrap samples n=len(member) whole member rows with replacement under seed, retaining within-row dependence. background_null samples background and is separate.",
          "Configured AIA maps constant or reference-knn to canonical point bank, requires declared static_audit, prepares background-known-column state per setting."
        ],
        "protocol_implications": [
          "Law params, draw seed, release seed and Y-permutation seed are distinct fields. Repeated releases/permutations sharing source draw remain one cluster.",
          "This protocol review does not approve new settings or run a generator."
        ],
        "limits": []
      },
      {
        "id": "runner_roles",
        "source_refs": [
          {
            "path": "src/shadow_zoo/runner.py",
            "sha256": "bf00c7a2add4586fd24a9bd5417b64e4cd392fce3ee7719cd009e47931948e9c",
            "bytes": 43875,
            "symbol": "validate_config",
            "lines": [
              36,
              133
            ]
          },
          {
            "path": "src/shadow_zoo/runner.py",
            "sha256": "bf00c7a2add4586fd24a9bd5417b64e4cd392fce3ee7719cd009e47931948e9c",
            "bytes": 43875,
            "symbol": "prepare",
            "lines": [
              237,
              525
            ]
          },
          {
            "path": "src/shadow_zoo/runner.py",
            "sha256": "bf00c7a2add4586fd24a9bd5417b64e4cd392fce3ee7719cd009e47931948e9c",
            "bytes": 43875,
            "symbol": "_stage",
            "lines": [
              550,
              672
            ]
          }
        ],
        "role_facts": [
          "fold_counts exactly fit/calibration/evaluation; no independent selection fold. Fit/calibration draw rows/groups from train, evaluation from test.",
          "background_source=separate requires train/test/background; otherwise background is sampled inside source partition. Random episode extraction does not guarantee balanced U groups.",
          "Generator preparation gets member/background; attack preparation gets background/query projected to known columns. Prediction payload gets release/background/query/schema/task/prepared state; truth/source/group IDs are saved separately for evaluator."
        ],
        "protocol_implications": [
          "For Q03, development-fit/selection/calibration/confirmation draw IDs are distinct. Selection if needed uses explicit development run outside confirmation batch; do not relabel calibration diagnostics independent selection.",
          "P4 entire groups must remain in one role. Record actual background mean and U/group/record support; never apply20/11 to arbitrary episodes."
        ],
        "limits": [
          "Trusted-function-arguments boundary is separate from optional worker isolation and identity authentication."
        ]
      },
      {
        "id": "AIA_selection_score",
        "source_refs": [
          {
            "path": "src/shadow_zoo/attribute_evaluation.py",
            "sha256": "ec6ef490782a495ef0175bf3765012cc8f5f3a767e07fe8b9417bdf123a00692",
            "bytes": 10711,
            "symbol": "_metrics",
            "lines": [
              14,
              47
            ]
          },
          {
            "path": "src/shadow_zoo/attribute_evaluation.py",
            "sha256": "ec6ef490782a495ef0175bf3765012cc8f5f3a767e07fe8b9417bdf123a00692",
            "bytes": 10711,
            "symbol": "calibrate",
            "lines": [
              50,
              88
            ]
          },
          {
            "path": "src/shadow_zoo/attribute_evaluation.py",
            "sha256": "ec6ef490782a495ef0175bf3765012cc8f5f3a767e07fe8b9417bdf123a00692",
            "bytes": 10711,
            "symbol": "score",
            "lines": [
              91,
              195
            ]
          }
        ],
        "role_facts": [
          "Evaluator opens target/membership/rare truth separately after matching sealed prediction/query IDs.",
          "calibrate selects minimum mean fit-member MAE/error, ties by declared output order; calibration split contributes diagnostics only and evaluation truth is skipped.",
          "score opens evaluation truth, reports member and nonmember/rare role metrics. Utility scope is same known columns/target on nonmembers with method-specific release/background reference.",
          "Fold means are reported with null interval reason record_partitions_not_independent_populations. Existing report says independent_population_draws=False and official_score=False.",
          "Current group-v2 metadata/group_uncertainty branches are optional additional contracts, not new independent draws."
        ],
        "protocol_implications": [
          "Q03 confirmed nonmember truth is evaluator-only; never use it to fit scaler, select method/k or adapt a frozen hypothesis.",
          "fit_selected member-loss target differs from Q03 primary nonmember estimand and must remain distinct."
        ],
        "limits": []
      },
      {
        "id": "row_group_metrics",
        "source_refs": [
          {
            "path": "src/shadow_zoo/attribute.py",
            "sha256": "887be01e734886c5e9d1fbdab07cdae22641119264737cabdad9945900f6b45e",
            "bytes": 3612,
            "symbol": "attribute_metrics",
            "lines": [
              61,
              80
            ]
          },
          {
            "path": "src/shadow_zoo/groups.py",
            "sha256": "16ff2c3392f02e798586989f8cb59f3a9905347e221fe321605fb319da48987d",
            "bytes": 18596,
            "symbol": "attribute_metrics",
            "lines": [
              88,
              113
            ]
          },
          {
            "path": "src/shadow_zoo/groups.py",
            "sha256": "16ff2c3392f02e798586989f8cb59f3a9905347e221fe321605fb319da48987d",
            "bytes": 18596,
            "symbol": "validate_groups",
            "lines": [
              16,
              57
            ]
          }
        ],
        "role_facts": [
          "Row MAE averages absolute errors; row RMSE is sqrt mean square.",
          "Group MAE is equal mean per-group mean absolute error; group RMSE is sqrt equal-group mean MSE, not mean group RMSE. Support counts groups and record_support counts rows.",
          "Group alignment/non-crossing checked; IDs used for evaluator grouping, not passed to point predictor."
        ],
        "protocol_implications": [
          "Fixed balanced background: mean=(2*0+20*2)/22=20/11. Equal-group MAE=(20/11+2/11)/2=1. Unequal row MAE=(2*(20/11)+20*(2/11))/22=40/121. Equal11-row groups give both MAE1.",
          "Exact fixture arithmetic is conditional on stated U/group counts; actual episode background mean must replace20/11 when composition differs.",
          "Synthetic group/record support is not verified independent people."
        ],
        "limits": []
      },
      {
        "id": "draw_population_contract",
        "source_refs": [
          {
            "path": "src/shadow_zoo/generalization.py",
            "sha256": "a6cc2d80cd837f35742cf19bd72972ddb85b8b95664c64ad79d31e99418e876d",
            "bytes": 37058,
            "symbol": "validate_config",
            "lines": [
              50,
              175
            ]
          },
          {
            "path": "src/shadow_zoo/generalization.py",
            "sha256": "a6cc2d80cd837f35742cf19bd72972ddb85b8b95664c64ad79d31e99418e876d",
            "bytes": 37058,
            "symbol": "prepare",
            "lines": [
              221,
              339
            ]
          },
          {
            "path": "src/shadow_zoo/generalization.py",
            "sha256": "a6cc2d80cd837f35742cf19bd72972ddb85b8b95664c64ad79d31e99418e876d",
            "bytes": 37058,
            "symbol": "fit_attacks",
            "lines": [
              462,
              500
            ]
          }
        ],
        "role_facts": [
          "Four roles fit/selection/calibration/confirmation; dataset-spec fingerprint maps one-to-one with declared population. Same draw cannot be relabelled fresh independent populations.",
          "Cross-role source-record reuse rejected, train used except confirmation test, identical schemas required. v1 rejects grouped datasets.",
          "Existing generalization is MIA: learner uses fit labels, learned selector uses selection labels. It is not an AIA four-role runner."
        ],
        "protocol_implications": [
          "Reference draw/population identity contract without claiming implemented Q03 AIA selection.",
          "P4 grouped bundles cannot run through generalization-v1 as-is.",
          "Future independent-unit/interval scope is source draw under declared law; seeds alone do not establish physical independence."
        ],
        "limits": []
      }
    ],
    "current_source_and_lock_refs": [
      {
        "path": "src/shadow_zoo/datasets.py",
        "sha256": "e18724e75a680f4fb291ad7eaa6ff886bd96f530f8b94e63659dae5d74dd03f5",
        "bytes": 24882
      },
      {
        "path": "src/shadow_zoo/contracts.py",
        "sha256": "7534215476d667fb2bc023683d26f7b13111bf8d1a3997e4d770797350d2e805",
        "bytes": 6023
      },
      {
        "path": "src/shadow_zoo/input_contracts.py",
        "sha256": "7029f15f2a00c097ed7e9cc7ba167748520c1488fab5fee008ad8bd5694afcbd",
        "bytes": 8013
      },
      {
        "path": "src/shadow_zoo/attribute.py",
        "sha256": "887be01e734886c5e9d1fbdab07cdae22641119264737cabdad9945900f6b45e",
        "bytes": 3612
      },
      {
        "path": "src/shadow_zoo/methods/aia/tabular/point.py",
        "sha256": "7e18473fa55a0d3d9614da52b9caa3c011eae90b40c9460722118ca9eb0c6e8a",
        "bytes": 6098
      },
      {
        "path": "src/shadow_zoo/preprocessing.py",
        "sha256": "926a21a2958632db129c062b64ffeb67b86d89c035e823a4c9ee95b23aa95af7",
        "bytes": 8193
      },
      {
        "path": "src/shadow_zoo/methods/configured.py",
        "sha256": "f4b58b6ccb3fda70ab5220d70a460a05c5b6e8999682ba306984472154becae8",
        "bytes": 19467
      },
      {
        "path": "src/shadow_zoo/runner.py",
        "sha256": "bf00c7a2add4586fd24a9bd5417b64e4cd392fce3ee7719cd009e47931948e9c",
        "bytes": 43875
      },
      {
        "path": "src/shadow_zoo/attribute_evaluation.py",
        "sha256": "ec6ef490782a495ef0175bf3765012cc8f5f3a767e07fe8b9417bdf123a00692",
        "bytes": 10711
      },
      {
        "path": "src/shadow_zoo/groups.py",
        "sha256": "16ff2c3392f02e798586989f8cb59f3a9905347e221fe321605fb319da48987d",
        "bytes": 18596
      },
      {
        "path": "src/shadow_zoo/generalization.py",
        "sha256": "a6cc2d80cd837f35742cf19bd72972ddb85b8b95664c64ad79d31e99418e876d",
        "bytes": 37058
      },
      {
        "path": "src/shadow_zoo/release_audit.py",
        "sha256": "c7408cb4b4ab065efb8819af8e2551cfcd60a677d4c6d997a70175bd1bb482bc",
        "bytes": 15433
      },
      {
        "path": "docs/distribution_manifest.toml",
        "sha256": "2355efef1d9904e6663a44ad1544c42faca62bc2348889ece7a33fc88b9b262d",
        "bytes": 9737
      },
      {
        "path": "pyproject.toml",
        "sha256": "ccc493927a1b625f979673481b89992ee3f0e4afb30cff414e1cba5bd89a86b5",
        "bytes": 834
      },
      {
        "path": "uv.lock",
        "sha256": "fd61aca912d66679a5daf970238bd651e1d61994ff4a81c1fde38d13a1b13b9f",
        "bytes": 66312
      },
      {
        "path": ".python-version",
        "sha256": "35cafb8c702c5f217b67df5648dfb141cba38156c135a85cf5026d4d92d6bab3",
        "bytes": 8
      }
    ],
    "original_vs_current_symbol_bridge": [
      {
        "original": {
          "path": "src/shadow_zoo/datasets.py",
          "sha256": "c6cc05eef61db558184cbe40933980bdfdb26a1220a69e1dda69def4aa1fe0c2",
          "bytes": 19452,
          "symbol": "load_synthetic_world",
          "lines": [
            189,
            242
          ]
        },
        "current": {
          "path": "src/shadow_zoo/datasets.py",
          "sha256": "e18724e75a680f4fb291ad7eaa6ff886bd96f530f8b94e63659dae5d74dd03f5",
          "bytes": 24882,
          "symbol": "load_synthetic_world",
          "lines": [
            189,
            242
          ]
        },
        "AST_equal_ignoring_locations": true
      },
      {
        "original": {
          "path": "src/shadow_zoo/datasets.py",
          "sha256": "c6cc05eef61db558184cbe40933980bdfdb26a1220a69e1dda69def4aa1fe0c2",
          "bytes": 19452,
          "symbol": "load_grouped_synthetic",
          "lines": [
            463,
            488
          ]
        },
        "current": {
          "path": "src/shadow_zoo/datasets.py",
          "sha256": "e18724e75a680f4fb291ad7eaa6ff886bd96f530f8b94e63659dae5d74dd03f5",
          "bytes": 24882,
          "symbol": "load_grouped_synthetic",
          "lines": [
            463,
            488
          ]
        },
        "AST_equal_ignoring_locations": true
      },
      {
        "original": {
          "path": "src/shadow_zoo/datasets.py",
          "sha256": "c6cc05eef61db558184cbe40933980bdfdb26a1220a69e1dda69def4aa1fe0c2",
          "bytes": 19452,
          "symbol": "deduplicate",
          "lines": [
            50,
            84
          ]
        },
        "current": {
          "path": "src/shadow_zoo/datasets.py",
          "sha256": "e18724e75a680f4fb291ad7eaa6ff886bd96f530f8b94e63659dae5d74dd03f5",
          "bytes": 24882,
          "symbol": "deduplicate",
          "lines": [
            50,
            84
          ]
        },
        "AST_equal_ignoring_locations": true
      },
      {
        "original": {
          "path": "src/shadow_zoo/generalization.py",
          "sha256": "60111f703eb4bb0127f6ad94e031a1670012f2b3c0357896b3717135ba6e7cc9",
          "bytes": 35753,
          "symbol": "validate_config",
          "lines": [
            50,
            175
          ]
        },
        "current": {
          "path": "src/shadow_zoo/generalization.py",
          "sha256": "a6cc2d80cd837f35742cf19bd72972ddb85b8b95664c64ad79d31e99418e876d",
          "bytes": 37058,
          "symbol": "validate_config",
          "lines": [
            50,
            175
          ]
        },
        "AST_equal_ignoring_locations": true
      },
      {
        "original": {
          "path": "src/shadow_zoo/generalization.py",
          "sha256": "60111f703eb4bb0127f6ad94e031a1670012f2b3c0357896b3717135ba6e7cc9",
          "bytes": 35753,
          "symbol": "prepare",
          "lines": [
            221,
            339
          ]
        },
        "current": {
          "path": "src/shadow_zoo/generalization.py",
          "sha256": "a6cc2d80cd837f35742cf19bd72972ddb85b8b95664c64ad79d31e99418e876d",
          "bytes": 37058,
          "symbol": "prepare",
          "lines": [
            221,
            339
          ]
        },
        "AST_equal_ignoring_locations": true
      },
      {
        "original": {
          "path": "src/shadow_zoo/input_contracts.py",
          "sha256": "251a3887d58fa7ba16c9d5922836b631bfdbb29933c551878d90a78baf111f8f",
          "bytes": 7072,
          "symbol": "validate_table",
          "lines": [
            84,
            142
          ]
        },
        "current": {
          "path": "src/shadow_zoo/input_contracts.py",
          "sha256": "7029f15f2a00c097ed7e9cc7ba167748520c1488fab5fee008ad8bd5694afcbd",
          "bytes": 8013,
          "symbol": "validate_table",
          "lines": [
            84,
            142
          ]
        },
        "AST_equal_ignoring_locations": true
      },
      {
        "original": {
          "path": "src/shadow_zoo/attribute.py",
          "sha256": "8179e8b126b45f4748b754e3e79d68a793c348cb44da82b868dab7b75370bf81",
          "bytes": 7573,
          "symbol": "prepare_attribute_inputs",
          "lines": [
            17,
            59
          ]
        },
        "current": {
          "path": "src/shadow_zoo/attribute.py",
          "sha256": "887be01e734886c5e9d1fbdab07cdae22641119264737cabdad9945900f6b45e",
          "bytes": 3612,
          "symbol": "prepare_attribute_inputs",
          "lines": [
            13,
            19
          ]
        },
        "AST_equal_ignoring_locations": false
      },
      {
        "original": {
          "path": "src/shadow_zoo/attribute.py",
          "sha256": "8179e8b126b45f4748b754e3e79d68a793c348cb44da82b868dab7b75370bf81",
          "bytes": 7573,
          "symbol": "predict_attribute_bank",
          "lines": [
            85,
            151
          ]
        },
        "current": {
          "path": "src/shadow_zoo/attribute.py",
          "sha256": "887be01e734886c5e9d1fbdab07cdae22641119264737cabdad9945900f6b45e",
          "bytes": 3612,
          "symbol": "predict_attribute_bank",
          "lines": [
            47,
            58
          ]
        },
        "AST_equal_ignoring_locations": false
      },
      {
        "original": {
          "path": "src/shadow_zoo/attribute.py",
          "sha256": "8179e8b126b45f4748b754e3e79d68a793c348cb44da82b868dab7b75370bf81",
          "bytes": 7573,
          "symbol": "_mode",
          "lines": [
            62,
            65
          ]
        },
        "current": {
          "path": "src/shadow_zoo/attribute.py",
          "sha256": "887be01e734886c5e9d1fbdab07cdae22641119264737cabdad9945900f6b45e",
          "bytes": 3612,
          "symbol": "_mode",
          "lines": [
            22,
            27
          ]
        },
        "AST_equal_ignoring_locations": false
      },
      {
        "original": {
          "path": "src/shadow_zoo/attribute.py",
          "sha256": "8179e8b126b45f4748b754e3e79d68a793c348cb44da82b868dab7b75370bf81",
          "bytes": 7573,
          "symbol": "attribute_metrics",
          "lines": [
            154,
            173
          ]
        },
        "current": {
          "path": "src/shadow_zoo/attribute.py",
          "sha256": "887be01e734886c5e9d1fbdab07cdae22641119264737cabdad9945900f6b45e",
          "bytes": 3612,
          "symbol": "attribute_metrics",
          "lines": [
            61,
            80
          ]
        },
        "AST_equal_ignoring_locations": true
      },
      {
        "original": {
          "path": "src/shadow_zoo/groups.py",
          "sha256": "b73cbdd2849fd1767e6b9ae5cb629cbc5c8bd85fff923f97de2df1fa06726d65",
          "bytes": 3919,
          "symbol": "attribute_metrics",
          "lines": [
            64,
            89
          ]
        },
        "current": {
          "path": "src/shadow_zoo/groups.py",
          "sha256": "16ff2c3392f02e798586989f8cb59f3a9905347e221fe321605fb319da48987d",
          "bytes": 18596,
          "symbol": "attribute_metrics",
          "lines": [
            88,
            113
          ]
        },
        "AST_equal_ignoring_locations": true
      },
      {
        "original": {
          "path": "src/shadow_zoo/attribute_evaluation.py",
          "sha256": "a854cd3cab6745a28690b48ecea42ec702a3614bb607ec088a7a0458c15b8003",
          "bytes": 8357,
          "symbol": "_metrics",
          "lines": [
            14,
            47
          ]
        },
        "current": {
          "path": "src/shadow_zoo/attribute_evaluation.py",
          "sha256": "ec6ef490782a495ef0175bf3765012cc8f5f3a767e07fe8b9417bdf123a00692",
          "bytes": 10711,
          "symbol": "_metrics",
          "lines": [
            14,
            47
          ]
        },
        "AST_equal_ignoring_locations": true
      },
      {
        "original": {
          "path": "src/shadow_zoo/attribute_evaluation.py",
          "sha256": "a854cd3cab6745a28690b48ecea42ec702a3614bb607ec088a7a0458c15b8003",
          "bytes": 8357,
          "symbol": "calibrate",
          "lines": [
            50,
            88
          ]
        },
        "current": {
          "path": "src/shadow_zoo/attribute_evaluation.py",
          "sha256": "ec6ef490782a495ef0175bf3765012cc8f5f3a767e07fe8b9417bdf123a00692",
          "bytes": 10711,
          "symbol": "calibrate",
          "lines": [
            50,
            88
          ]
        },
        "AST_equal_ignoring_locations": true
      },
      {
        "original": {
          "path": "src/shadow_zoo/attribute_evaluation.py",
          "sha256": "a854cd3cab6745a28690b48ecea42ec702a3614bb607ec088a7a0458c15b8003",
          "bytes": 8357,
          "symbol": "score",
          "lines": [
            91,
            180
          ]
        },
        "current": {
          "path": "src/shadow_zoo/attribute_evaluation.py",
          "sha256": "ec6ef490782a495ef0175bf3765012cc8f5f3a767e07fe8b9417bdf123a00692",
          "bytes": 10711,
          "symbol": "score",
          "lines": [
            91,
            195
          ]
        },
        "AST_equal_ignoring_locations": false
      },
      {
        "original": {
          "path": "src/shadow_zoo/preprocessing.py",
          "sha256": "926a21a2958632db129c062b64ffeb67b86d89c035e823a4c9ee95b23aa95af7",
          "bytes": 8193,
          "symbol": "TabularPreprocessor",
          "lines": [
            25,
            191
          ]
        },
        "current": {
          "path": "src/shadow_zoo/preprocessing.py",
          "sha256": "926a21a2958632db129c062b64ffeb67b86d89c035e823a4c9ee95b23aa95af7",
          "bytes": 8193,
          "symbol": "TabularPreprocessor",
          "lines": [
            25,
            191
          ]
        },
        "AST_equal_ignoring_locations": true
      },
      {
        "original": {
          "path": "src/shadow_zoo/preprocessing.py",
          "sha256": "926a21a2958632db129c062b64ffeb67b86d89c035e823a4c9ee95b23aa95af7",
          "bytes": 8193,
          "symbol": "fitted",
          "lines": [
            194,
            204
          ]
        },
        "current": {
          "path": "src/shadow_zoo/preprocessing.py",
          "sha256": "926a21a2958632db129c062b64ffeb67b86d89c035e823a4c9ee95b23aa95af7",
          "bytes": 8193,
          "symbol": "fitted",
          "lines": [
            194,
            204
          ]
        },
        "AST_equal_ignoring_locations": true
      }
    ],
    "new_controlled_law_sources": null,
    "new_law_source_audit": "Pending Q03-W02/W03 actual source/settings/serialization review, including all proposed law/visibility/method parameters."
  },
  "correction_history": {
    "initial_QA": "manifests/pwscup2026/zoo_independent_review_20261018/qa/B_Q.json",
    "point_imputation_finding": "manifests/pwscup2026/zoo_independent_review_20261018/qa/B_Q_resolution.json",
    "accepted_resolution_v2": "manifests/pwscup2026/zoo_independent_review_20261018/qa/B_Q_resolution_v2.json",
    "preserved_correction": "Pure constant-X1/no-trace and continuous point-imputation are separate game IDs. M column absence does not remove continuous imputation-atom information. Oracle values are not finite kNN attainments."
  },
  "paper_validation": {
    "P2_hand_algebra": "Joint masses 2/5,1/10,1/10,2/5; Bayes hidden1/2/shown1/5. Continuous no-atom known c recovers M; both1/5. MCAR/MAR independent Y both1/2.",
    "P4_hand_algebra": "b=20/11, fixed equal-group MAE1, control recordMAE1, intervention recordMAE40/121 with2groups22records. Uniform Y permutation keeps recordMAE and has expected groupMAE40/121.",
    "performance_results_produced": false,
    "static_field_and_role_correspondence": "All original5fields per card retained exactly and all setting rows bind actual legacy source facts; new calculation sources remain null/pending."
  },
  "hand_oracle_tables": {
    "scope": "Analytical expectations/declared fixed fixtures, not generated records or measured predictions.",
    "P2_pure_MNAR_joint": [
      {
        "M": 0,
        "Y": 0,
        "probability": {
          "numerator": 2,
          "denominator": 5
        }
      },
      {
        "M": 0,
        "Y": 1,
        "probability": {
          "numerator": 1,
          "denominator": 10
        }
      },
      {
        "M": 1,
        "Y": 0,
        "probability": {
          "numerator": 1,
          "denominator": 10
        }
      },
      {
        "M": 1,
        "Y": 1,
        "probability": {
          "numerator": 2,
          "denominator": 5
        }
      }
    ],
    "P2_0_1_Bayes_error": {
      "pure_MNAR_hidden": {
        "numerator": 1,
        "denominator": 2
      },
      "pure_MNAR_visible": {
        "numerator": 1,
        "denominator": 5
      },
      "continuous_MNAR_hidden": {
        "numerator": 1,
        "denominator": 5
      },
      "continuous_MNAR_visible": {
        "numerator": 1,
        "denominator": 5
      },
      "MCAR_MAR_both_arms": {
        "numerator": 1,
        "denominator": 2
      }
    },
    "P4_background_group_table": [
      {
        "U": 0,
        "group_count": 1,
        "rows_per_group": 2,
        "target_value": 0
      },
      {
        "U": 2,
        "group_count": 1,
        "rows_per_group": 20,
        "target_value": 2
      }
    ],
    "P4_control_evaluation_group_table": [
      {
        "U": 0,
        "group_count": 1,
        "rows_per_group": 11
      },
      {
        "U": 2,
        "group_count": 1,
        "rows_per_group": 11
      }
    ],
    "P4_intervention_evaluation_group_table": [
      {
        "U": 0,
        "group_count": 1,
        "rows_per_group": 2
      },
      {
        "U": 2,
        "group_count": 1,
        "rows_per_group": 20
      }
    ],
    "P4_fixed_expected": {
      "background_mean": {
        "numerator": 20,
        "denominator": 11
      },
      "control_record_MAE": {
        "numerator": 1,
        "denominator": 1
      },
      "control_equal_group_MAE": {
        "numerator": 1,
        "denominator": 1
      },
      "intervention_record_MAE": {
        "numerator": 40,
        "denominator": 121
      },
      "intervention_equal_group_MAE": {
        "numerator": 1,
        "denominator": 1
      },
      "support_records": 22,
      "support_groups": 2
    },
    "P4_permutation": "Only the expectation of signed equal-group minus record MAE is0 under uniform permutation; record MAE stays40/121. No per-seed equality or experimental result is asserted."
  }
}
```
