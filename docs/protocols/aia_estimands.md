# AIA の推定対象・観測 truth・打切り sidecar

V04-W01 の Zoo 独自設計 `aia-estimand-v1`。既存 `AttributeTask` の `target` / `known_columns`、
通常 AIA・release-study・既存 report の計算と引数を保持する。本文は新しい runtime reader、
生存解析 estimator、clinical profile、API field 又は method 接続を追加しない。
[既存 generalization](../generalization.md)、[対応属性差](../attribute_contrasts.md)、
[PairSpec](../aia_pairing.md) に結ぶ、評価者が明示作成する私有研究 sidecar の仕様である。
既存 config の `attribute` に追加 field を渡さず、別 artifact とその hash を研究 manifest の参照へ置く。
既存 report 封筒への新 field 注入、旧 run の再解釈・再封印は行わない。

## 1. 列名・観測値・推定対象を分ける

`attribute_task.target` は既存の列名、`stored_target_variable` はその列の実際の意味、
`estimand.variable` は研究で求める量、`loss.argument_variable` は採点する量である。
列名が `time` 等であることだけから Y、T、追跡期間又は event を確定しない。
`AttributeTask.from_dict` の正確な2 field検査はこの意味を推定しない。

|記号|この設計の意味|観測・採点の条件|
|---|---|---|
|Y|記録された観測値・観測時間|実際の記録と意味・単位・予測時点・評価者の読取権限を確認した支持で点誤差を定義できる。|
|Delta|明示された追跡過程で記録された event indicator|コード、追跡期間、event/censor の区別と採点権限が必要。Delta の予測は潜在 T の点予測と別の対象。|
|T|潜在 event time|要求した支持全体の exact truth が実際に取得でき、権限と対象意味が整合する場合に真の T の点誤差を定義する。|
|C|打切り時点又は打切り過程の変数|event観測行では潜在Cが既知とは限らない。評価者用補助情報と、予測時点で許可された既知情報を分ける。欠けた C をYから自動復元しない。|

右打切りの**人工例**では Y=min(T,C)、Delta=1[T<=C]、同時刻は event と定義する。
一般的な観測値・indicator の説明は [scikit-survival 0.28.0 の一次文書](https://scikit-survival.readthedocs.io/en/v0.28.0/user_guide/00-introduction.html#what-is-survival-analysis) を参照した。
この notation と toy の同時刻規約を、実 clinical dataset の医学的意味・発行者の仕様へ適用した証拠はない。
実 dataset の観測過程、コード、起点・時刻単位、追跡・競合 event、同時刻規則、owner と利用権限は
未確認なら `unknown` / `needs_evidence` と理由・必要資料・次条件を残す。既存 clinical 列名や source の
変数名、hash 一致から承認済み owner・人物・医学的真値を作らない。

打切りを含むことだけで、観測 Y の予測や観測 Delta の分類を無効にしない。逆に、
数値列への legacy MAE/RMSE が出力できた事実だけで、その列を潜在 T と認定しない。
Delta=0 の行へ T=Y を補う、未観測 T を平均・予測値で補完して真値とする、未観測行を黙って落とす
操作は、この full-cohort T の損失を定義しない。Delta=1 の T=Y が定義できる支持だけを見る場合は、
`T | event_observed` という別 claim ID・選択規則・条件付き母集団・支持を宣言し、要求全体の T risk と区分する。
未知は値0でも支持0でもない。要求支持、exact truth支持、未観測支持、採点済み支持を別に保存する。

## 2. sidecar の必須意味と参照

root は下の完全例にある field を持つ。schema_version、sidecar_id、claim_id、claim_kind、evidence_kind、
attribute_task、schema、stored_target_variable、estimand、observation_process、truth、roles、loss、authority、links を必須とする。
`expected_metadata_decision` は本書の有限 fixture 専用欄であり、将来の生産 sidecar へ採点結果として流し込まない。
仕様上の拡張は版と正本を明示し、既存 AttributeTask readerへ推測補充しない。

|field群|必須内容・整合性|
|---|---|
|attribute_task|既存の target と順序付き known_columns の2項。target を K に含めず、同じ claim の K/列順を固定する。|
|schema|targetとKの順序/型分類を宣言し、実計画ではdataset schema/hashへ結ぶ。event例の0/1は明示categorical codeであり、numeric判定からlossを推測しない。|
|estimand|Y/Delta/T、定義、単位、予測起点、horizon 又は不要理由、対象母集団、sampling/score/independent unit、重み。proxy_for は独立した主張のリンクであり真値の代用宣言ではない。|
|observation_process|観測規則、event のコードと role、censor の role、同時刻規約。実 owner/clinical意味が未確認ならその状態を保存する。観測値だけの例へ必須の event fieldを捏造しない。|
|truth|変数、観測可否、requested/exact/unobserved支持、値又は取得不能理由、出典、permitted_reader、読取権限。mixed cohort を all_exact としない。|
|roles|予測器の K、許可 B/公開 S/public schema と評価者 truth を分ける。B/S が合法に含む target と、query の隠す target は異なる入力権限。|
|derived_QI|各派生列の名前、入力列、式/実装版、fit role、出典hash、可用時刻と予測起点、許可根拠。隠す target・その子孫、非可視event/censor/未来情報から K を作らない。|
|loss|名前、引数となる変数、予測値の意味、evaluable/not_evaluable と理由。evaluable は estimand/prediction/truth/loss変数・単位・支持・読取権限が一致する場合。|
|authority / links|owner/利用権限の根拠と未確認状態、計画/claim/report/予測seal/source/setting参照を path+SHA256+bytes 又は unknown理由で保持。hashは真正性や権限を認証しない。|

新 claim は対象意味・source/setting/観測過程・loss・支持・QI/権限へ結び付ける。
例中の declared predictions はモデル実行ではなく、算術を照合するために与えた定数である。
実機密値、個人 ID、event/censor roster、未公開 T は私有 evaluator artifact に保ち、予測 callableへ渡さない。
公開物へは許可された集計・識別子・参照hashだけを出す。実 owner証拠がなければ実データ読取/採点へ接続しないが、
独立な文書・toy・未評価機構は実際の未確認理由と次条件を記録して研究 catalog に残す。

`not_evaluable` はこの設計の意味欄であり、既存 metric status の新 enum ではない。
legacy helperへ null真値を渡したり結果を0へ補ったりしない。将来 MetricResultV2 へ結ぶなら、
既存 `not_evaluated` と許可済み reason の契約を保つ明示 adapter/版の監査が別途必要である。
本書の有限 checker は private な仕様照合だけで、汎用 JSON Schema validator、runtime reader 又は採点 backendではない。

## 3. 観測と権限の具体的な境界

|量|queryで公開してよい場合|評価者だけが保持する場合・不明な場合|
|---|---|---|
|event/censor|予測時点に既知で、ownerが許可し、今回の秘密target・派生子孫ではないと明示した別gameの K|event が target のgame、追跡後に得た情報、権限未確認なら Kへ自動追加しない。|
|QI派生量|許可 K だけの決定的変換、又は許可 Bでfitした変換を固定しsource/fitrole/時刻を記録|Yのbin、秘密eventからのflag、後日得たfollowup長等で隠すtargetを復元する派生は既知queryの代わりにしない。|
|Y/T|選んだ target 以外の量が本当に許可 Kである時は別gameとして役割を固定|評価用truth、confirmation labels、未観測Tは予測・ontology・support作成・方式選択へ戻さない。|

event-known game と event-hidden game、Yを推定するgame と Tを求めるgame は別 claim になる。
観測過程を指定しただけでは、独立打切り、独立人口、clinical妥当性、予測器が latent T を学習したことは成立しない。
real clinical owner が未確認の場合の authority 欄と、下記人工表の synthetic_owner_authorized は別の根拠である。

## 4. 必須の五つの sidecar 例

全例は人工的に宣言した値と予測であり、実 patient record や学習結果ではない。
未観測 T 例の stored_target_variable=Y は現列の意味を保持する。希望する T loss が not_evaluable でも、
別 claim の Y proxy は定義できる。observed-Y-proxy の estimand/truth/loss は全て Y とし、proxy_for=T を添える。
synthetic-latent-T-known は ownerが人工的に全 T を持つ別データ定義であり、実 clinical cohort の T取得を認定しない。

### toy-observed-Y-only

```json
{
  "schema_version": "aia-estimand-v1",
  "sidecar_id": "toy-observed-Y-only",
  "claim_id": "claim-observed-Y-only",
  "claim_kind": "absolute_background_prediction",
  "evidence_kind": "synthetic_metadata_and_defined_predictions_no_model_call",
  "attribute_task": {
    "target": "value",
    "known_columns": [
      "baseline_x"
    ]
  },
  "schema": {
    "columns": [
      "baseline_x",
      "value"
    ],
    "numeric": [
      "baseline_x",
      "value"
    ],
    "categorical": []
  },
  "stored_target_variable": "Y",
  "estimand": {
    "variable": "Y",
    "outcome_definition": "recorded observed value at declared followup",
    "unit": "toy_time_unit",
    "prediction_origin": "toy_time_zero",
    "horizon": null,
    "sampling_unit": "artificial_record",
    "score_unit": "record",
    "independent_unit": "unknown",
    "weighting": "equal_requested_records",
    "proxy_for": null
  },
  "observation_process": {
    "kind": "observed_value_only",
    "formula": null,
    "tie_convention": null,
    "event": null,
    "censor": null,
    "real_clinical_owner_status": "unverified",
    "clinical_dataset_semantics": "unknown"
  },
  "truth": {
    "variable": "Y",
    "availability": "all_exact",
    "requested_support": 2,
    "exact_support": 2,
    "unobserved_support": 0,
    "values": [
      2,
      4
    ],
    "permitted_reader": "trusted_evaluator",
    "permission": "synthetic_owner_authorized",
    "source": "declared_artificial_literal_table"
  },
  "roles": {
    "query_visible": [
      "baseline_x"
    ],
    "prediction_inputs": [
      "permitted_B",
      "permitted_public_S",
      "query_K",
      "public_schema"
    ],
    "evaluator_only": [
      "query_target",
      "query_event_when_not_explicitly_known",
      "query_censor_when_not_explicitly_known",
      "query_latent_T"
    ],
    "derived_QI": [],
    "query_target_in_fit": false
  },
  "loss": {
    "name": "MAE",
    "argument_variable": "Y",
    "status": "evaluable",
    "reason": null,
    "prediction_variable": "Y",
    "defined_predictions": [
      1,
      5
    ]
  },
  "authority": {
    "scope": "artificial_fixture_only",
    "query_and_truth_permissions": "synthetic_owner_authorized",
    "real_owner": "unknown",
    "source_authentication": "not_established",
    "population_independence": "unknown"
  },
  "links": {
    "claim_ref": {
      "status": "not_published",
      "reason": "documentary example, no runtime claim artifact"
    },
    "plan_ref": {
      "status": "not_run",
      "reason": "no method or experiment executed"
    },
    "report_ref": {
      "status": "not_run",
      "reason": "finite illustration only"
    },
    "source_binding": "V04-W01 frozen document/source/fixture review"
  },
  "expected_metadata_decision": "accept_observed_Y"
}
```

### toy-event-indicator

```json
{
  "schema_version": "aia-estimand-v1",
  "sidecar_id": "toy-event-indicator",
  "claim_id": "claim-event-indicator",
  "claim_kind": "absolute_background_prediction",
  "evidence_kind": "synthetic_metadata_and_defined_predictions_no_model_call",
  "attribute_task": {
    "target": "value",
    "known_columns": [
      "baseline_x"
    ]
  },
  "schema": {
    "columns": [
      "baseline_x",
      "value"
    ],
    "numeric": [
      "baseline_x"
    ],
    "categorical": [
      "value"
    ]
  },
  "stored_target_variable": "Delta",
  "estimand": {
    "variable": "Delta",
    "outcome_definition": "recorded event indicator under declared followup",
    "unit": "indicator",
    "prediction_origin": "toy_time_zero",
    "horizon": "owner_defined_followup",
    "sampling_unit": "artificial_record",
    "score_unit": "record",
    "independent_unit": "unknown",
    "weighting": "equal_requested_records",
    "proxy_for": null
  },
  "observation_process": {
    "kind": "right_censoring_toy",
    "formula": "Y=min(T,C);Delta=1[T<=C]",
    "tie_convention": "event_at_T_equal_C",
    "event": {
      "column": "value",
      "encoding": {
        "event": 1,
        "censored": 0
      },
      "role": "evaluator_truth_target"
    },
    "censor": {
      "role": "evaluator_only",
      "time_unit": "toy_time_unit"
    },
    "real_clinical_owner_status": "unverified",
    "clinical_dataset_semantics": "unknown"
  },
  "truth": {
    "variable": "Delta",
    "availability": "all_exact",
    "requested_support": 4,
    "exact_support": 4,
    "unobserved_support": 0,
    "values": [
      1,
      0,
      1,
      0
    ],
    "permitted_reader": "trusted_evaluator",
    "permission": "synthetic_owner_authorized",
    "source": "declared_artificial_literal_table"
  },
  "roles": {
    "query_visible": [
      "baseline_x"
    ],
    "prediction_inputs": [
      "permitted_B",
      "permitted_public_S",
      "query_K",
      "public_schema"
    ],
    "evaluator_only": [
      "query_target",
      "query_event_when_not_explicitly_known",
      "query_censor_when_not_explicitly_known",
      "query_latent_T"
    ],
    "derived_QI": [],
    "query_target_in_fit": false
  },
  "loss": {
    "name": "zero_one",
    "argument_variable": "Delta",
    "status": "evaluable",
    "reason": null,
    "prediction_variable": "Delta",
    "defined_predictions": [
      1,
      0,
      0,
      0
    ]
  },
  "authority": {
    "scope": "artificial_fixture_only",
    "query_and_truth_permissions": "synthetic_owner_authorized",
    "real_owner": "unknown",
    "source_authentication": "not_established",
    "population_independence": "unknown"
  },
  "links": {
    "claim_ref": {
      "status": "not_published",
      "reason": "documentary example, no runtime claim artifact"
    },
    "plan_ref": {
      "status": "not_run",
      "reason": "no method or experiment executed"
    },
    "report_ref": {
      "status": "not_run",
      "reason": "finite illustration only"
    },
    "source_binding": "V04-W01 frozen document/source/fixture review"
  },
  "expected_metadata_decision": "accept_observed_event"
}
```

### toy-latent-T-unobserved

```json
{
  "schema_version": "aia-estimand-v1",
  "sidecar_id": "toy-latent-T-unobserved",
  "claim_id": "claim-latent-T-unobserved",
  "claim_kind": "absolute_background_prediction",
  "evidence_kind": "synthetic_metadata_and_defined_predictions_no_model_call",
  "attribute_task": {
    "target": "value",
    "known_columns": [
      "baseline_x"
    ]
  },
  "schema": {
    "columns": [
      "baseline_x",
      "value"
    ],
    "numeric": [
      "baseline_x",
      "value"
    ],
    "categorical": []
  },
  "stored_target_variable": "Y",
  "estimand": {
    "variable": "T",
    "outcome_definition": "latent event time requested",
    "unit": "toy_time_unit",
    "prediction_origin": "toy_time_zero",
    "horizon": null,
    "sampling_unit": "artificial_record",
    "score_unit": "record",
    "independent_unit": "unknown",
    "weighting": "equal_requested_records",
    "proxy_for": null
  },
  "observation_process": {
    "kind": "right_censoring_toy",
    "formula": "Y=min(T,C);Delta=1[T<=C]",
    "tie_convention": "event_at_T_equal_C",
    "event": {
      "column": "event",
      "values": [
        1,
        0
      ],
      "role": "evaluator_only"
    },
    "censor": {
      "observed_Y": [
        2,
        5
      ],
      "role": "evaluator_only"
    },
    "real_clinical_owner_status": "unverified",
    "clinical_dataset_semantics": "unknown"
  },
  "truth": {
    "variable": "T",
    "availability": "partly_unobserved",
    "requested_support": 2,
    "exact_support": 1,
    "unobserved_support": 1,
    "values": [
      2,
      null
    ],
    "permitted_reader": "trusted_evaluator",
    "permission": "synthetic_owner_authorized",
    "source": "declared_artificial_literal_table"
  },
  "roles": {
    "query_visible": [
      "baseline_x"
    ],
    "prediction_inputs": [
      "permitted_B",
      "permitted_public_S",
      "query_K",
      "public_schema"
    ],
    "evaluator_only": [
      "query_target",
      "query_event_when_not_explicitly_known",
      "query_censor_when_not_explicitly_known",
      "query_latent_T"
    ],
    "derived_QI": [],
    "query_target_in_fit": false
  },
  "loss": {
    "name": "RMSE",
    "argument_variable": "T",
    "status": "not_evaluable",
    "reason": "latent_T_not_observed_on_requested_support",
    "prediction_variable": "T",
    "defined_predictions": [
      3,
      4
    ]
  },
  "authority": {
    "scope": "artificial_fixture_only",
    "query_and_truth_permissions": "synthetic_owner_authorized",
    "real_owner": "unknown",
    "source_authentication": "not_established",
    "population_independence": "unknown"
  },
  "links": {
    "claim_ref": {
      "status": "not_published",
      "reason": "documentary example, no runtime claim artifact"
    },
    "plan_ref": {
      "status": "not_run",
      "reason": "no method or experiment executed"
    },
    "report_ref": {
      "status": "not_run",
      "reason": "finite illustration only"
    },
    "source_binding": "V04-W01 frozen document/source/fixture review"
  },
  "expected_metadata_decision": "retain_not_evaluable_T"
}
```

### toy-observed-Y-proxy

```json
{
  "schema_version": "aia-estimand-v1",
  "sidecar_id": "toy-observed-Y-proxy",
  "claim_id": "claim-observed-Y-proxy",
  "claim_kind": "absolute_background_prediction",
  "evidence_kind": "synthetic_metadata_and_defined_predictions_no_model_call",
  "attribute_task": {
    "target": "value",
    "known_columns": [
      "baseline_x"
    ]
  },
  "schema": {
    "columns": [
      "baseline_x",
      "value"
    ],
    "numeric": [
      "baseline_x",
      "value"
    ],
    "categorical": []
  },
  "stored_target_variable": "Y",
  "estimand": {
    "variable": "Y",
    "outcome_definition": "recorded observed value at declared followup",
    "unit": "toy_time_unit",
    "prediction_origin": "toy_time_zero",
    "horizon": null,
    "sampling_unit": "artificial_record",
    "score_unit": "record",
    "independent_unit": "unknown",
    "weighting": "equal_requested_records",
    "proxy_for": "T"
  },
  "observation_process": {
    "kind": "right_censoring_toy",
    "formula": "Y=min(T,C);Delta=1[T<=C]",
    "tie_convention": "event_at_T_equal_C",
    "event": {
      "column": "event",
      "values": [
        1,
        0
      ],
      "role": "evaluator_only"
    },
    "censor": {
      "observed_Y": [
        2,
        5
      ],
      "role": "evaluator_only"
    },
    "real_clinical_owner_status": "unverified",
    "clinical_dataset_semantics": "unknown"
  },
  "truth": {
    "variable": "Y",
    "availability": "all_exact",
    "requested_support": 2,
    "exact_support": 2,
    "unobserved_support": 0,
    "values": [
      2,
      5
    ],
    "permitted_reader": "trusted_evaluator",
    "permission": "synthetic_owner_authorized",
    "source": "declared_artificial_literal_table"
  },
  "roles": {
    "query_visible": [
      "baseline_x"
    ],
    "prediction_inputs": [
      "permitted_B",
      "permitted_public_S",
      "query_K",
      "public_schema"
    ],
    "evaluator_only": [
      "query_target",
      "query_event_when_not_explicitly_known",
      "query_censor_when_not_explicitly_known",
      "query_latent_T"
    ],
    "derived_QI": [],
    "query_target_in_fit": false
  },
  "loss": {
    "name": "MAE",
    "argument_variable": "Y",
    "status": "evaluable",
    "reason": null,
    "prediction_variable": "Y",
    "defined_predictions": [
      3,
      4
    ]
  },
  "authority": {
    "scope": "artificial_fixture_only",
    "query_and_truth_permissions": "synthetic_owner_authorized",
    "real_owner": "unknown",
    "source_authentication": "not_established",
    "population_independence": "unknown"
  },
  "links": {
    "claim_ref": {
      "status": "not_published",
      "reason": "documentary example, no runtime claim artifact"
    },
    "plan_ref": {
      "status": "not_run",
      "reason": "no method or experiment executed"
    },
    "report_ref": {
      "status": "not_run",
      "reason": "finite illustration only"
    },
    "source_binding": "V04-W01 frozen document/source/fixture review"
  },
  "expected_metadata_decision": "accept_Y_proxy_not_T_validation"
}
```

### toy-synthetic-latent-T-known

```json
{
  "schema_version": "aia-estimand-v1",
  "sidecar_id": "toy-synthetic-latent-T-known",
  "claim_id": "claim-synthetic-latent-T-known",
  "claim_kind": "absolute_background_prediction",
  "evidence_kind": "synthetic_metadata_and_defined_predictions_no_model_call",
  "attribute_task": {
    "target": "value",
    "known_columns": [
      "baseline_x"
    ]
  },
  "schema": {
    "columns": [
      "baseline_x",
      "value"
    ],
    "numeric": [
      "baseline_x",
      "value"
    ],
    "categorical": []
  },
  "stored_target_variable": "T",
  "estimand": {
    "variable": "T",
    "outcome_definition": "latent event time requested",
    "unit": "toy_time_unit",
    "prediction_origin": "toy_time_zero",
    "horizon": null,
    "sampling_unit": "artificial_record",
    "score_unit": "record",
    "independent_unit": "unknown",
    "weighting": "equal_requested_records",
    "proxy_for": null
  },
  "observation_process": {
    "kind": "right_censoring_toy",
    "formula": "Y=min(T,C);Delta=1[T<=C]",
    "tie_convention": "event_at_T_equal_C",
    "event": {
      "column": "event",
      "values": [
        1,
        0
      ],
      "role": "evaluator_only"
    },
    "censor": {
      "C": [
        9,
        5
      ],
      "observed_Y": [
        2,
        5
      ],
      "role": "evaluator_only"
    },
    "real_clinical_owner_status": "unverified",
    "clinical_dataset_semantics": "unknown"
  },
  "truth": {
    "variable": "T",
    "availability": "all_exact",
    "requested_support": 2,
    "exact_support": 2,
    "unobserved_support": 0,
    "values": [
      2,
      8
    ],
    "permitted_reader": "trusted_evaluator",
    "permission": "synthetic_owner_authorized",
    "source": "declared_artificial_literal_table"
  },
  "roles": {
    "query_visible": [
      "baseline_x"
    ],
    "prediction_inputs": [
      "permitted_B",
      "permitted_public_S",
      "query_K",
      "public_schema"
    ],
    "evaluator_only": [
      "query_target",
      "query_event_when_not_explicitly_known",
      "query_censor_when_not_explicitly_known",
      "query_latent_T"
    ],
    "derived_QI": [],
    "query_target_in_fit": false
  },
  "loss": {
    "name": "RMSE",
    "argument_variable": "T",
    "status": "evaluable",
    "reason": null,
    "prediction_variable": "T",
    "defined_predictions": [
      4,
      6
    ]
  },
  "authority": {
    "scope": "artificial_fixture_only",
    "query_and_truth_permissions": "synthetic_owner_authorized",
    "real_owner": "unknown",
    "source_authentication": "not_established",
    "population_independence": "unknown"
  },
  "links": {
    "claim_ref": {
      "status": "not_published",
      "reason": "documentary example, no runtime claim artifact"
    },
    "plan_ref": {
      "status": "not_run",
      "reason": "no method or experiment executed"
    },
    "report_ref": {
      "status": "not_run",
      "reason": "finite illustration only"
    },
    "source_binding": "V04-W01 frozen document/source/fixture review"
  },
  "expected_metadata_decision": "accept_synthetic_T_oracle_only"
}
```

## 5. 四つの claim と方向・分母

[既存の対応差](../attribute_contrasts.md) の定義を正本として再利用し、次の claim IDを別々にする。
新しい claim registry や PairSpec の複製実装は作らず、既存 claim/game/予測seal の参照を持つ。

|claim_kind|固定する対象と式|読取りの限界|
|---|---|---|
|absolute_background_prediction|L_B(Y又は今回のtarget \| K)、absolute loss / accuracy|背景だけの予測可能性。高 accuracy は包含の効果を示さない。|
|release_prediction_increment|同じquery/B/K/truth/supportで Delta_pred=L_B−L_(B+S)|公開 S の追加に伴う予測差。B+Sの費用/件数/許可入力を別に保持し、personal包含効果やDP量へ変換しない。|
|train_control_generalization_gap|事前に定めた2集合で G=L_train−L_control、個別loss/支持も保存|別の対象集合の差であり、同じxの包含差ではない。既存sourceのmember/nonmember出力からこの新差を自動計算済みとはしない。|
|same_target_replace_one|同一x・K・truth・B、n−1行固定、1targetを1donorへ置換し Delta_incl=L_out−L_in|既存固定件数row PairSpecに結ぶ。donor/fit/sample乱数への条件付き量で、全personの除去や臨床因果効果へ読み替えない。|

lossは小さい方がよいと宣言し、正のgainを誤差改善とする。0、負、逆転もそのまま保存する。
支持0は値nullと理由、未観測truthはrequested支持と欠測理由を残す。query対応とtarget含有規則が違う armを
同じ差に混ぜない。人口内target/donor/seed反復と独立人口を分け、人口の独立性が未確認なら区間はnullと理由を付ける。
S07-W02 の背景量・deployment適合・known columns因子設計は別unitであり、この文書で実施済みにしない。

下の人工2recordは全て1/2重み。最初は背景accuracy=1・prediction gain=0・inclusion gain=0。
次はB+Sが悪化し gain=−1、inclusion gain=0、train/control loss差=−1/2となる。
方向が改善しない例も仕様の正当な結果である。

```json
{
  "schema_version": "aia-estimand-finite-contrasts-v1",
  "evidence_kind": "defined_predictions_not_method_execution",
  "loss": "zero_one",
  "weighting": "equal_two_artificial_records",
  "truth": [
    0,
    1
  ],
  "cases": [
    {
      "id": "background_perfect_inclusion_zero",
      "B": [
        0,
        1
      ],
      "B_plus_S_in": [
        0,
        1
      ],
      "B_plus_S_out": [
        0,
        1
      ],
      "train_truth": [
        0,
        1
      ],
      "train_prediction": [
        0,
        1
      ],
      "control_truth": [
        0,
        1
      ],
      "control_prediction": [
        0,
        1
      ],
      "expected": {
        "L_B": "0",
        "L_in": "0",
        "L_out": "0",
        "prediction_gain": "0",
        "inclusion_gain": "0",
        "train_minus_control_loss": "0",
        "accuracy_B": "1"
      }
    },
    {
      "id": "release_degrades_background",
      "B": [
        0,
        1
      ],
      "B_plus_S_in": [
        1,
        0
      ],
      "B_plus_S_out": [
        1,
        0
      ],
      "train_truth": [
        0,
        1
      ],
      "train_prediction": [
        0,
        1
      ],
      "control_truth": [
        0,
        1
      ],
      "control_prediction": [
        1,
        1
      ],
      "expected": {
        "L_B": "0",
        "L_in": "1",
        "L_out": "1",
        "prediction_gain": "-1",
        "inclusion_gain": "0",
        "train_minus_control_loss": "-1/2",
        "accuracy_B": "1"
      }
    }
  ],
  "claim_ids": [
    "toy-absolute-B",
    "toy-release-increment",
    "toy-train-control-gap",
    "toy-same-x-replace-one"
  ],
  "inclusion_pair_context": {
    "same_query": true,
    "same_truth": true,
    "same_B": true,
    "same_K": true,
    "other_n_minus_1_fixed": true,
    "donor": "artificial_aligned_control",
    "fit_seed": 7,
    "sample_seed": 9,
    "population_independence": "unknown"
  }
}
```

## 6. 有限例の手計算と拒否

|例|対象・支持|独立expected|
|---|---|---|
|observed-Y-only|Y=[2,4]、予測=[1,5]、支持2|MAE=1、MSE=1、RMSE=1。event未記録だけで拒否しない。|
|event-indicator|Delta=[1,0,1,0]、予測=[1,0,0,0]、支持4|error=1/4、accuracy=3/4。潜在Tの評価ではない。|
|latent-T-unobserved|要求2、exactT1、未観測T1、予測=[3,4]|全2件のtrueT MAE/RMSEはnull・not_evaluable。未観測1件をY=5で埋めない。|
|observed-Y-proxy|Y=[2,5]、予測=[3,4]、支持2|MAE=MSE=RMSE=1。これはY proxyの誤差であり、T誤差の値ではない。|
|synthetic-latent-T-known|T=[2,8]、C=[9,5]、Y=[2,5]、Delta=[1,0]、予測=[4,6]|全T oracleでMAE=2、MSE=4、RMSE=2。打切り行を含むが人工Tが得られる別fixture。|

metadata拒否例は、未観測Tのevaluable表示、loss/truth変数の取り違え、requested/exact/unobserved支持矛盾、
unknown権限での採点、秘密target又はその派生QIのquery混入、eventコード未知なのに確定分類指標、
同名claimの異K/単位/対象、4種類のclaimのID衝突、異target/query/Bの包含対、0支持への0補完である。
観測Yの正当な側を残して、誤ったT claimだけを採点不能にすることを確認する。
Delta=1支持だけを抽出する場合はsubset支持1/requested2、条件付き対象・claim IDを新しく持ち、
その1件の誤差をfull-cohort Tの値へ移さない。future censor-specific loss/modelは独立した仮定と接続監査を要する。

## 7. 実 source との対応と取得状態

|現行symbol|静的に確認した意味|
|---|---|
|contracts.AttributeTask.__post_init__/from_dict/query_schema|2field、target秘匿、Kの順序・重複・schema照合。観測過程やlatentTの意味はfieldにない。|
|attribute.attribute_metrics|numericなら同形1Dの点MAE/RMSE、categoricalならcorrect/accuracy/error、空支持はNone。censor固有lossやtruth観測判定は実装しない。|
|attribute.predict_attribute_bank / validate_predictions|可視入力契約とsource所有のpoint helperへのfacade、target値の形/dtypeを検査する。sidecarの医学的意味は保証しない。|
|runner.prepare / attribute_evaluation._metrics/calibrate/score|queryはK、evaluator truthはtargetとして別保存。query ID/support対応を照合し、fit選択/calibration診断とevaluation採点を分ける。sidecarからquery truthをcallableへ戻さない。|
|release_study.run/pair_predictions|同じmember positionのK、n−1行固定control置換、共通fit/sample seedでincluded/excludedを比較し、予測seal後に同じtarget値を読む。通常scenarioのinclusion_effect_claim=Falseを保つ。|
|aia_pairing.PairSpec / attribute_contrasts文書|対応条件・役割・ID/参照・lossとgain方向の既存正本。新観測truth profileを使う接続は別の明示subspec/監査へ束縛する。|

original plan内のhistorical source hashと今のactual bytesは異なる場合がある。下の取得時hashを使って再読し、
source driftを無視して以前の票へ付け替えていない。これは静的な意味照合であり、method import/学習/予測は行わない。
private確認は pinned Python3.11.11 の -I -S -B、stdlib metadata/Fractionのみで、例の全入力・expected・
validator source・runtime source snapshot・interpreter/stdlib依存を実行前に固定する。実装済みruntimeの性能・
survival modelの忠実性、汎用schema engine、OS隔離の保証をこの有限確認から推論しない。

|取得したsource/spec path|SHA-256|
|---|---|
| `pwscup/shadow-zoo/src/shadow_zoo/contracts.py` | `6bf3ec78ff275c22bc14abe9ddb5d3f00796e7cc9742165108b7c12f118fe2da` |
| `pwscup/shadow-zoo/src/shadow_zoo/attribute.py` | `887be01e734886c5e9d1fbdab07cdae22641119264737cabdad9945900f6b45e` |
| `pwscup/shadow-zoo/src/shadow_zoo/attribute_evaluation.py` | `ec6ef490782a495ef0175bf3765012cc8f5f3a767e07fe8b9417bdf123a00692` |
| `pwscup/shadow-zoo/src/shadow_zoo/runner.py` | `dcc6a378f75c2eb6a624eab04b10b9b163bb04d04ef0f672626f208282b65e48` |
| `pwscup/shadow-zoo/src/shadow_zoo/release_study.py` | `b6b47679fdf4ec1acb03f6f7fbd09c96053ed7bcb4888bbc47b23077ba1b5379` |
| `pwscup/shadow-zoo/src/shadow_zoo/aia_pairing.py` | `2e6d5a991efd644af5c68c7ed9a76fdae00e42ecbe16d5092796003fe659da0a` |
| `pwscup/shadow-zoo/src/shadow_zoo/aia_evaluation.py` | `cfd418c3379b7941da1d263eb18ae00c086c5fbb4b2e1d989f8d539702b291b5` |
| `pwscup/shadow-zoo/src/shadow_zoo/groups.py` | `16ff2c3392f02e798586989f8cb59f3a9905347e221fe321605fb319da48987d` |
| `pwscup/shadow-zoo/docs/attribute_contrasts.md` | `2895dfc96ba905b19b0d65e8e1de7809ec0b6db65f6a1358dd879b885bd365b6` |
| `pwscup/shadow-zoo/docs/aia_pairing.md` | `817efae5beb4208bb53185dcab23ab989b26e2b273e75d84f9045f1f573017db` |
| `pwscup/shadow-zoo/docs/attribute_prediction_v2.md` | `991f4d9ee5cda8e247be1aade7ac062763f50ad886950afe2b4fdfd9cf52d46f` |
| `pwscup/shadow-zoo/docs/generalization.md` | `2b5bde45c59196ee88917293222d07aa2dc9ddbd89c528681b87bf534def423a` |
| `docs/pwscup2026/protocols/zoo_prediction_inclusion_oracles.md` | `cfe093843e76db0f129519f59ae1c1608f4fc5ecef9539b933d1ba799b998eaa` |
| `AGENTS.md` | `7fe9c695d01abf47e1543bbe516cb5cdd9b060d151e61da3e8ef51d9109f03f5` |

一次資料取得状態: 公開 scikit-survival 0.28.0 の rendered responseを2026-10-19に確認した。
private captureはweb toolのrendered responseでありraw HTMLやdataset owner証拠ではない。
Anonymeter/TAPAS等の以前の文献リストを本unitの実装再現票へ転用せず、本sidecarの原典はV04-W01、
既存A03/PairSpecのZoo独自specと上記実sourceである。実clinical各datasetのowner・Y/T/event/censor意味・利用権限は未取得。
次条件はdomain ownerの観測過程/時刻/単位/コード/permissionと、対象setting/実装bytes別のレビューである。

## 8. 原要求の受入と互換性

|原V04-W01要求|本書の対応|
|---|---|
|step1 sidecarとevent/censor/QI/loss|§1–4。列名・storage・estimand/truth/loss・roles/QI/source/権限を分け、完全例を記載。|
|step2 四つのclaim ID|§5。背景絶対、公開増分、train/control、同一x置換を別の式・ID・分母で保持。|
|step3 未観測TとY proxy|§1/4/6。全体T誤差は欠測、観測YとDeltaの評価は個別に定義、syntheticT既知例も保持。|
|acceptance1 旧AttributeTask保持|§1/2/7。既存2fieldとsourceを変更せず、別sidecarだけを設計。|
|acceptance2 truth/loss一意|§2/4/6。各例の観測可否、変数、単位、支持、採点権限を明示。|
|static validation全例|§4–6。metadata/Fractionで有限expectedと拒否を確認。method bodyを実行しない。|
|external coordination|event/censorの役割語彙を共有し、realclinical owner不明を明記。別S07/W02の実装完了を推論しない。|
|compatibility/audit|既存API/default/metric/source/凍結run/receipt/anchorを変更せず、新文書だけを追加する。将来の新bytesは別run/outputと別source-bound監査にする。|
