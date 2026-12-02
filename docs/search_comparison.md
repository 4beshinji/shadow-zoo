# 探索比較の情報予算と盲検確認 protocol

E01-W01 の決定票。原仕様は `themes/E.json` の E01-W01 と
`WP-comparative_design-04`、E テーマ原調査・QA/修正票である。
これは Zoo 独自の比較設計であり、比較 controller、原著 BO、実データでの性能を実装・
検証した成果物ではない。実研究 run、fit、予測、GP/EI 計算、確認採点は行わない。
新入口名は `shadow-zoo-comparative-search-v1`。現時点で既存 CLI が受理する設定ではない。

固定するのは開いた研究 batch の入力・仮説・具体設定・policy・情報利用契約である。
将来の研究 catalog は開いたままにする。新しい機構の研究開始は、既存機構の性能失敗を
条件としない。未評価設定を catalog に残し、実際の不足理由と次の実行条件を記録する。
新しい設定・座標・仮説を扱う場合は別 batch と binding を作り、過去の結果を保持する。

<a id="observation-budget"></a>
## 一観測と課金

一観測は、一つの具体 setting について事前固定した seed block の **全 score vector** を
一つの探索器へ開示する事象である。平均だけを見せて後で分散・個別 seed score・別 metric
を無課金で追加しない。全 vector から既宣言の平均を再計算することは新情報の開示ではない。
setting ID、seed block ID、source/query の順序付き hash、score definition、観測 receipt、
受領 policy、直前 history hash を一つの開示台帳へ結ぶ。評価計算費用と情報開示費用は別欄。
同じ結果を複数 policy で計算再利用しても、各 policy に見せた初期情報は各々の q に含める。

基本 variant は `budget.mode=unique_setting`、単位は
`setting_seed_block_disclosure`。共通初期 ID の開示も q に含める。
初期2点なら、q=2 は初期開示だけの有効な停止点、q=7 は追加5点、q=13 は追加11点である。
一 setting の再提案はこの variant で拒否する。seed を追加した再観測は別の有料 action とし、
別 variant で `(setting_id, seed_block_id)`、追加 block の範囲・配分規則・費用を事前宣言する。
同じ block を意図して再開示する場合も追加開示として台帳へ残す。一方、同一 receipt の
再開検証と history 再生は新規開示を発生させず、過去の初期費用を消したり再課金したりしない。
新しい数値を含む retry は新開示であり、単なる再開という名称で費用を省かない。

全候補表を参考作成する場合も、未観測 score は競争中の policy に渡さない。
全推薦を封印した後の隔離した監査者へ、未観測 block だけを追加で開く場合は、追加数 N−q、
生成・fit・採点費用、再利用済み数、受領者、開示時点を明記する。これは非競争的な事後参照で、
q の同予算成績へ混ぜない。既観測 block を含む表の再交付をする場合は、その再開示も別記する。

| N=13 / 共通初期2 | 初期開示 | 追加探索開示 | 競争側開示合計 | 未観測 block を監査者へ追加 | 全評価参照 |
|---|---:|---:|---:|---:|---|
| q=2 | 2 | 0 | 2 | 11 | 未完了 |
| q=7 | 2 | 5 | 7 | 6 | 未完了 |
| q=13 | 2 | 11 | 13 | 0 | 完了点 |

表は全 block が有効に開示できた有限例。全評価完了には q=N で全 ID が観測済みであることが
必要であり、q<N の行へ完了 label を付けない。再観測型では q=N だけで全 ID 観測を意味しない。
欠落・非有限・実装例外は成功 score に補完しない。失敗 attempt、消費した実計算と予約 slot、
実際に開示できた件数を残して停止し、達成していない q 行を完成させない。

<a id="policy-contracts"></a>
## policy、同点、全評価参照

同じ具体 ID 集合・宣言順・共通初期 ID/順序・seed block・role 別入力を使う。
ID は実行 parameter 契約へ対応し、異なる文字列で同じ実行設定を二重登録しない。
座標 hash、kernel、rng、初期来歴、推薦と同点規則を score 開示前に固定する。

- **BO**: 既存 `bayesian_search.propose` の固定 Matérn 5/2 / analytic EI adaptation を
  参照する。観測 block mean を最大化方向へ合わせ、平均を引いて固定 GP に渡す。
  signal variance、length scale、noise floor、improvement margin は明示値。
  noise floor は正則化であり、seed の記述 SD を独立標本 SE 又は推定ノイズへ読み替えない。
  EI が厳密同値なら未観測の宣言先頭。将来の新比較入口では posterior 入力を stable setting ID
  で canonical 化する契約とし、既存 v1 の history 順・式・戻り値を変更しない。
- **具体 ID の重複なし一様ランダム**: 共通初期集合を除いた ID に同確率を与える。
  明示した `numpy.random.Generator` / bit generator / seed / 版を使い、残り ID の一つの
  一様順列を記録し順に消費する。各 step で再 seed しない。連続 bandwidth 一様や
  mechanism 一様と同じ分布ではない。実状態・順列 hash は後続接続で取得し、未取得を捏造しない。
- **宣言順**: 共通初期 ID を開示した後、残りを宣言順に観測する。
- **変換座標 maximin**: 既観測集合 O に対し、未観測 i の
  `min(j in O) ||x_i-x_j||²` を最大にする。同値なら宣言先頭。距離は宣言した変換・正規化後。
  Zoo 独自の空間充填規則であり、特定原論文の再現とはしない。
- **全評価参照**: 宣言順と同じ経路を N まで完了する参照 label。共通初期後の prefix も同じ。
  別の独立 algorithm として結果数を増やさず、同じ trace/result の参照関係を保持する。

共通推薦は、観測済み block の oriented mean が最大の setting。mean 同値なら宣言順の先頭。
baseline は **初期宣言先頭**であり、winner や初期集合内 best と別 field にする。
初期 `[setting-00, setting-04]` とその順序交換は baseline を変え得る。
同じ初期集合に基づく posterior の順序効果は E02 の別検証であり、この票で実証済みにしない。

有効な同一 score block を全 ID で観測した q=N では、各 policy の観測集合は同じであり、
同じ推薦規則の incumbent/oracle gap は0となる。途中の発見経路と計算費用は同じとは限らない。
q<N の完成 oracle gap を表示するなら、上記の非競争参照費用・権限を必ず併記する。

<a id="visibility-and-barriers"></a>
## 入力可視性と全条件 barrier

row MIA 攻撃の可視入力は schema、公開 release、許可 background、query と事前宣言した
fit 情報だけ。member/control 真値、確認真値・確認 score を探索器へ与えない。
既存 runner の evaluation fold で計算した得点も、探索へ開示すれば開発情報である。
role は `development_selection`、`calibration`、`confirmation` を区別する。
E04 の [typed objective と可否契約](search_objectives.md)が接続される場合も、この情報予算と
barrier を参照し、確認 constraint を推薦へ戻す経路を作らない。

同じ role の対応比較では、全 policy の seed block、schema/release/background、source ID と
query ID の順序付き hash を一致させる。同 role 内の共有は公平な対応比較として必要であり、
重複拒否の対象にしない。development と confirmation の source record 交差は拒否する。
ID の非重複だけで人物や収集 corpus の独立性を認証しない。source の系譜・権限は別証拠。

将来 controller は以下を順に保存し、早い段階の変更を後の確認結果で行わない。

1. 全 parameter/policy/入力・仮説/初期/予算/δ/controls/負結果解釈の pre-score commitment。
2. 全候補・両 role の prepare、設定ごとの新 source-bound review と source/query 整合。
3. policy ごとに自分の開発 history だけで ask/tell。各 q の推薦・baseline をその q の時点で封印。
   後の q=N の情報で q=7 の推薦を編集しない。異なる policy の未観測 score も渡さない。
4. 全 policy × 全指定 q の推薦集合を selection seal に束縛。
5. その全 selection seal の後に確認の生成・fit・予測を行い、全確認予測を封印。
6. 全確認予測 seal の後だけ、確認真値を採点者へ開示して採点。
7. 絶対確認値、対応差、status、全開示/計算/再利用費用を記録。確認後の選び直しはしない。

同じ推薦 ID や baseline が複数条件へ現れる場合、同じ確認 block の予測を一度計算し共有できる。
logical な比較数、unique candidate 数、予測計算・receipt 数、共有 query 数を別欄に残す。
共有 query や同 source の seed 反復を独立 n へ加算しない。再開は hash 一致 receipt を再生し、
既存成果物を上書きしない。これは信頼する process 内の権限契約であり、任意コード Agent から
正解を OS 隔離する実装ではない。実 barrier/監視 call の接続検証は E01-W02 で行う。

<a id="pre-score-commitment"></a>
## score 開封前に固定する票

下の例は全 field を持つ **非実行の説明用 fixture**。N=13、初期2、q=2/7/13、δ=.02 AUROC、
BO 対一様 ID 抽出を q=7 の主要対比とする選択は、既存実研究 run から得た推奨値ではない。
13個の帯域 `2^i` は有限の数え上げ・変換座標を手で追うための人工設定であり、
既存例の `.05..3.8` 又はその最適値を置換しない。設定ごとの未接続理由と次条件を含める。

`content` の UTF-8 / sorted keys / compact separators / finite JSON / 改行なしを hash 化し、
`pre_score_commitment.sha256` へ格納する。hash 自体の field は hash 対象外。
将来の実行では、実際の corpus/input/source/lock/review hash、全設定値、初期 ID/順序、q、
seed block、変換 anchor、policy/rng/ties、objective/δ、対照、費用・負結果規則を含む票を、
開発 score の初開封より前に immutable に封印する。署名者・承認機構と署名対象 digest を
実際に記録・検証してから開封する。hash だけを人・入力権限・科学的真偽の認証と呼ばない。
この例には実研究 batch も署名鍵もないため、署名は not_provided と明示し、取得条件を残す。

```json
{
  "content": {
    "schema_version": "shadow-zoo-comparative-search-v1",
    "document_type": "protocol_design_example_not_runtime_config",
    "batch_id": "E01-W01-toy13-no-research-run",
    "game": "release_mia_row",
    "catalog_policy": {
      "future_catalog_open": true,
      "opened_batch_frozen_fields": [
        "inputs",
        "hypotheses",
        "candidate_execution_contracts",
        "policies",
        "seed_blocks",
        "q",
        "delta",
        "controls",
        "negative_interpretation"
      ],
      "new_mechanisms_wait_for_performance_failure": false
    },
    "candidate_settings": [
      {
        "setting_id": "setting-00",
        "parameters": {
          "bandwidth": 1
        },
        "execution_contract_sha256": "7209c89e182ddefe8eb38adc70caa3a4c9d426631271cd61403738f4f9235588",
        "transformed_coordinate_fraction": [
          0,
          12
        ],
        "audit_status": "not_connected",
        "reason": "protocol_fixture_only",
        "next_execution_condition": "source-bound review of actual setting and permitted inputs before a separate authorized run"
      },
      {
        "setting_id": "setting-01",
        "parameters": {
          "bandwidth": 2
        },
        "execution_contract_sha256": "637cda4db82555d9c19bba28f1ab3b425657a4d259bde117ade4632bfd484e71",
        "transformed_coordinate_fraction": [
          1,
          12
        ],
        "audit_status": "not_connected",
        "reason": "protocol_fixture_only",
        "next_execution_condition": "source-bound review of actual setting and permitted inputs before a separate authorized run"
      },
      {
        "setting_id": "setting-02",
        "parameters": {
          "bandwidth": 4
        },
        "execution_contract_sha256": "e49cfda22154a85b7aed8d6b24378b9c735a3fe91062c20eadcff576729272e8",
        "transformed_coordinate_fraction": [
          2,
          12
        ],
        "audit_status": "not_connected",
        "reason": "protocol_fixture_only",
        "next_execution_condition": "source-bound review of actual setting and permitted inputs before a separate authorized run"
      },
      {
        "setting_id": "setting-03",
        "parameters": {
          "bandwidth": 8
        },
        "execution_contract_sha256": "978a609f5442a0cc73ec8f0a17353f039cd3d4fdf7c2547aacc2ebfe61f5f398",
        "transformed_coordinate_fraction": [
          3,
          12
        ],
        "audit_status": "not_connected",
        "reason": "protocol_fixture_only",
        "next_execution_condition": "source-bound review of actual setting and permitted inputs before a separate authorized run"
      },
      {
        "setting_id": "setting-04",
        "parameters": {
          "bandwidth": 16
        },
        "execution_contract_sha256": "1c671af9e81b26727142719f56ccf0db8bad6facb05b182bdbd61e05c6f75956",
        "transformed_coordinate_fraction": [
          4,
          12
        ],
        "audit_status": "not_connected",
        "reason": "protocol_fixture_only",
        "next_execution_condition": "source-bound review of actual setting and permitted inputs before a separate authorized run"
      },
      {
        "setting_id": "setting-05",
        "parameters": {
          "bandwidth": 32
        },
        "execution_contract_sha256": "f0b9d3928285b460a0c38ca9e72891556d2007a53573275d5786994fb5999714",
        "transformed_coordinate_fraction": [
          5,
          12
        ],
        "audit_status": "not_connected",
        "reason": "protocol_fixture_only",
        "next_execution_condition": "source-bound review of actual setting and permitted inputs before a separate authorized run"
      },
      {
        "setting_id": "setting-06",
        "parameters": {
          "bandwidth": 64
        },
        "execution_contract_sha256": "bfa3547db00973b5557431cad80d9af3f2cb135856051755ed761845dab24135",
        "transformed_coordinate_fraction": [
          6,
          12
        ],
        "audit_status": "not_connected",
        "reason": "protocol_fixture_only",
        "next_execution_condition": "source-bound review of actual setting and permitted inputs before a separate authorized run"
      },
      {
        "setting_id": "setting-07",
        "parameters": {
          "bandwidth": 128
        },
        "execution_contract_sha256": "8d669aa41e2ea971b2b0e194ba00e7ccaa061675328eda98897f3f04600e23eb",
        "transformed_coordinate_fraction": [
          7,
          12
        ],
        "audit_status": "not_connected",
        "reason": "protocol_fixture_only",
        "next_execution_condition": "source-bound review of actual setting and permitted inputs before a separate authorized run"
      },
      {
        "setting_id": "setting-08",
        "parameters": {
          "bandwidth": 256
        },
        "execution_contract_sha256": "012fc561a5f4a1d8b8f4a8401aec872ca4919c5465571f7c1f302435bf554773",
        "transformed_coordinate_fraction": [
          8,
          12
        ],
        "audit_status": "not_connected",
        "reason": "protocol_fixture_only",
        "next_execution_condition": "source-bound review of actual setting and permitted inputs before a separate authorized run"
      },
      {
        "setting_id": "setting-09",
        "parameters": {
          "bandwidth": 512
        },
        "execution_contract_sha256": "82a0c2619a4419ded7f421413c393d85092127c5cf4d4369ba05561611f734d6",
        "transformed_coordinate_fraction": [
          9,
          12
        ],
        "audit_status": "not_connected",
        "reason": "protocol_fixture_only",
        "next_execution_condition": "source-bound review of actual setting and permitted inputs before a separate authorized run"
      },
      {
        "setting_id": "setting-10",
        "parameters": {
          "bandwidth": 1024
        },
        "execution_contract_sha256": "e5e4cecf665344c5e44a3d120d05a6d526db641bfa75a85a99eef602673c9f5e",
        "transformed_coordinate_fraction": [
          10,
          12
        ],
        "audit_status": "not_connected",
        "reason": "protocol_fixture_only",
        "next_execution_condition": "source-bound review of actual setting and permitted inputs before a separate authorized run"
      },
      {
        "setting_id": "setting-11",
        "parameters": {
          "bandwidth": 2048
        },
        "execution_contract_sha256": "3ff31f2887ded247a95884164b233e65f3e358fa4255e7c07622892b4092b0b6",
        "transformed_coordinate_fraction": [
          11,
          12
        ],
        "audit_status": "not_connected",
        "reason": "protocol_fixture_only",
        "next_execution_condition": "source-bound review of actual setting and permitted inputs before a separate authorized run"
      },
      {
        "setting_id": "setting-12",
        "parameters": {
          "bandwidth": 4096
        },
        "execution_contract_sha256": "4a2fa0e3e9bd5e3c4ba1cc6d6562969fb9f795cff0ff3476dce8fe088939dda8",
        "transformed_coordinate_fraction": [
          12,
          12
        ],
        "audit_status": "not_connected",
        "reason": "protocol_fixture_only",
        "next_execution_condition": "source-bound review of actual setting and permitted inputs before a separate authorized run"
      }
    ],
    "candidate_count": 13,
    "declaration_order": [
      "setting-00",
      "setting-01",
      "setting-02",
      "setting-03",
      "setting-04",
      "setting-05",
      "setting-06",
      "setting-07",
      "setting-08",
      "setting-09",
      "setting-10",
      "setting-11",
      "setting-12"
    ],
    "initial_ids": [
      "setting-00",
      "setting-04"
    ],
    "baseline_id": "setting-00",
    "budget": {
      "mode": "unique_setting",
      "unit": "setting_seed_block_disclosure",
      "q_checkpoints": [
        2,
        7,
        13
      ],
      "initial_charge": 2,
      "reobservation_in_this_mode": "reject",
      "separate_reobservation_variant": "one_paid_event_per_new_setting_seed_block; not the q=N unique-setting theorem",
      "oracle_scope": "isolated_noncompetitive_auditor_only",
      "failure_policy": "stop_and_preserve_failed_attempt_cost; do_not_manufacture_completed_q_row"
    },
    "roles": {
      "development": {
        "source": {
          "ids": [
            "development-source-0",
            "development-source-1",
            "development-source-2",
            "development-source-3"
          ],
          "ordered_sha256": "d9c7a37decb7d4bae6a4dfe4d3e8475255b9a91361d65ce66a42e89c391d1905"
        },
        "query": {
          "ids": [
            "development-query-0",
            "development-query-1",
            "development-query-2",
            "development-query-3"
          ],
          "ordered_sha256": "6f2a6c570588eeb24ee49171785d7c8aacee6b7701f0d39ef4261dba34a71efc"
        },
        "seed_block": {
          "partition_seeds": [
            11
          ],
          "processing_seeds": [
            21,
            22
          ],
          "ordered_seed_keys": [
            [
              11,
              21
            ],
            [
              11,
              22
            ]
          ],
          "scores_per_disclosure": 2,
          "sha256": "35100d96b720ff2a44b451c140864467a0a576c6bba8287ee694c8a779ac2d00"
        }
      },
      "confirmation": {
        "source": {
          "ids": [
            "confirmation-source-0",
            "confirmation-source-1",
            "confirmation-source-2",
            "confirmation-source-3"
          ],
          "ordered_sha256": "c45c5dce2ae072d84ee42c18564a7a3c0f31bb192f4e2f910d79c63626bee7fb"
        },
        "query": {
          "ids": [
            "confirmation-query-0",
            "confirmation-query-1",
            "confirmation-query-2",
            "confirmation-query-3"
          ],
          "ordered_sha256": "3353614c2c809d70052b133b906fa7c80edaa1080a9250539a8eab4cf86b3bee"
        },
        "seed_block": {
          "partition_seeds": [
            101
          ],
          "processing_seeds": [
            201,
            202
          ],
          "ordered_seed_keys": [
            [
              101,
              201
            ],
            [
              101,
              202
            ]
          ],
          "scores_per_disclosure": 2,
          "sha256": "e46de6e37692bf2e01276db7cd047ec4982f23a3328fb412076a5de971a3860a"
        }
      }
    },
    "visible_inputs": {
      "attack": [
        "schema",
        "release",
        "permitted_background",
        "query",
        "declared_fit_information"
      ],
      "declared_fit_information": {
        "known_member_labels": false,
        "confirmation_truth": false,
        "teacher_scores": false
      },
      "search": [
        "candidate_contracts",
        "transformed_coordinates",
        "its_own_development_disclosures_only"
      ],
      "scorer": [
        "sealed_prediction_refs",
        "confirmation_truth_after_all_predictions_sealed"
      ],
      "oracle_auditor": [
        "unseen_development_score_blocks_after_all_recommendations_sealed"
      ],
      "corpus_independence_evidence": "unknown_no_external_collection_in_toy"
    },
    "objective": {
      "objective_spec_ref": {
        "work_id": "E04-W01",
        "status": "not_connected",
        "descriptor_sha256": null,
        "reason": "typed_objective_packet_not_activated_in_protocol_example",
        "next_condition": "bind exact E04 descriptor fields/hash before future score opening"
      },
      "metric": "mean_auc",
      "direction": "maximize",
      "unit": "AUROC_dimensionless",
      "block_aggregation": "equal_weight_mean_of_2_declared_seed_scores",
      "role": "development_selection",
      "confirmation_metric": "same_definition_new_confirmation_block",
      "missing_or_nonfinite": "stop_undefined_or_implementation_failure_no_zero_fill"
    },
    "transform": {
      "axis": "bandwidth",
      "kind": "log",
      "log_base": 2,
      "normalization_anchor": [
        1,
        4096
      ],
      "normalization_scope": "this_opened_pool_only",
      "coordinate": "log2(bandwidth)/12",
      "distance": "squared_Euclidean_on_declared_transformed_coordinates",
      "maximin_tie": "first_in_declaration_order",
      "anchor_change": "new_batch_and_new_hash"
    },
    "bo": {
      "existing_source_sha256": "a3907b18906746fdca3543c346bad0ecfb54e016c17ebeb5aa31f6f1037135d4",
      "kernel": "ConstantKernel(signal_variance)*Matern(nu=2.5)",
      "length_scale": [
        0.25
      ],
      "signal_variance": 0.04,
      "noise_floor": 0.0001,
      "improvement_margin": 0.001,
      "fit": "center oriented observed block means; fixed kernel optimizer=None",
      "EI_tie": "exact_equal_first_remaining_declared_ID",
      "EI_tie_atol": 0,
      "EI_tie_rtol": 0,
      "new_entry_posterior_order": "stable_setting_ID; legacy_v1_history_order_unchanged",
      "execution_status": "not_run_protocol_only"
    },
    "uniform_rng": {
      "backend": "numpy.random.Generator",
      "bit_generator": "PCG64",
      "numpy_version_from_lock": "2.4.6",
      "seed": 20261019,
      "draw_rule": "one permutation of remaining concrete IDs in declaration order; no reseeding",
      "initial_state_sha256": null,
      "state_reason": "not_executed_in_decision_document",
      "next_condition": "record actual version/state/permutation before first future policy ask"
    },
    "policies": [
      {
        "policy_id": "bo_fixed_matern_ei",
        "initial_ids": [
          "setting-00",
          "setting-04"
        ],
        "shared_inputs_sha256": "ddcefed6ca390697e5e707370f03e6a3366635150e54f0e05fb2b60a324ad102",
        "budget_unit": "setting_seed_block_disclosure",
        "recommendation": "best_observed_oriented_block_mean_tie_declared_order",
        "independent_algorithm": true,
        "path_alias_of": null,
        "oracle_visible": false
      },
      {
        "policy_id": "uniform_concrete_ID_without_replacement",
        "initial_ids": [
          "setting-00",
          "setting-04"
        ],
        "shared_inputs_sha256": "ddcefed6ca390697e5e707370f03e6a3366635150e54f0e05fb2b60a324ad102",
        "budget_unit": "setting_seed_block_disclosure",
        "recommendation": "best_observed_oriented_block_mean_tie_declared_order",
        "independent_algorithm": true,
        "path_alias_of": null,
        "oracle_visible": false
      },
      {
        "policy_id": "declared_order",
        "initial_ids": [
          "setting-00",
          "setting-04"
        ],
        "shared_inputs_sha256": "ddcefed6ca390697e5e707370f03e6a3366635150e54f0e05fb2b60a324ad102",
        "budget_unit": "setting_seed_block_disclosure",
        "recommendation": "best_observed_oriented_block_mean_tie_declared_order",
        "independent_algorithm": true,
        "path_alias_of": null,
        "oracle_visible": false
      },
      {
        "policy_id": "transformed_maximin",
        "initial_ids": [
          "setting-00",
          "setting-04"
        ],
        "shared_inputs_sha256": "ddcefed6ca390697e5e707370f03e6a3366635150e54f0e05fb2b60a324ad102",
        "budget_unit": "setting_seed_block_disclosure",
        "recommendation": "best_observed_oriented_block_mean_tie_declared_order",
        "independent_algorithm": true,
        "path_alias_of": null,
        "oracle_visible": false
      },
      {
        "policy_id": "full_enumeration_reference",
        "initial_ids": [
          "setting-00",
          "setting-04"
        ],
        "shared_inputs_sha256": "ddcefed6ca390697e5e707370f03e6a3366635150e54f0e05fb2b60a324ad102",
        "budget_unit": "setting_seed_block_disclosure",
        "recommendation": "best_observed_oriented_block_mean_tie_declared_order",
        "independent_algorithm": false,
        "path_alias_of": "declared_order",
        "oracle_visible": false
      }
    ],
    "controls": {
      "primary_contrast": {
        "left": "bo_fixed_matern_ei",
        "right": "uniform_concrete_ID_without_replacement",
        "q": 7
      },
      "secondary_contrasts": [
        {
          "left": "bo_fixed_matern_ei",
          "right": "declared_order",
          "q": 7
        },
        {
          "left": "bo_fixed_matern_ei",
          "right": "transformed_maximin",
          "q": 7
        }
      ],
      "full_enumeration": "same_declared_path_reference_not_extra_algorithm",
      "all_q_curves": "q=2..13; checkpoints2,7,13; no post-confirmation cherry-picking"
    },
    "practical_delta": {
      "value": 0.02,
      "unit": "paired_confirmation_AUROC_difference",
      "direction": "positive_favors_BO",
      "origin": "illustrative_protocol_value_not_empirically_estimated"
    },
    "estimand": {
      "primary": "paired_confirmation_difference_conditional_on_this_fixed_corpus_and_initial_set",
      "paired_block_aggregation": "equal_weight_mean_difference",
      "corpus_macro": "not_assessed",
      "corpus_macro_reason": "independent_collection_and_lineage_evidence_unavailable",
      "corpus_macro_next_condition": "separately documented independent collected corpora with permissions and comparable game before a new macro claim"
    },
    "negative_interpretation": {
      "below_delta": "valid_completed_result; BO added-value hypothesis not supported at this setting",
      "negative_difference": "preserve signed value and absolute outcomes; no algorithm-wide worthlessness inference",
      "incomplete_or_failure": "not a scientific performance negative; preserve reason/cost/next condition",
      "confirmation_reuse": "once opened becomes development history for a newly declared confirmation batch"
    },
    "barriers": [
      "freeze_protocol_hash_before_any_development_score_disclosure",
      "prepare_all_candidate_contracts_and_pairing_checks",
      "search_development_disclosures_only",
      "seal_all_policy_q_recommendations_and_common_baselines",
      "create_and_seal_all_confirmation_predictions",
      "open_confirmation_truth_for_scoring_only",
      "publish_complete_values_statuses_costs_no_reselection"
    ],
    "execution_policy": {
      "research_run": false,
      "GPU": false,
      "example_validation_workers": 1,
      "numerical_threads": 1,
      "production_resource_policy": "measure actual tasks/RSS; CPU cap30 and memory reserve8GiB apply only when separately executing"
    },
    "input_artifacts": {
      "schema": {
        "status": "not_provided_protocol_example",
        "sha256": null,
        "reason": "no_actual_corpus_or_method_execution",
        "next_condition": "bind permitted actual bytes and role before a separately opened run"
      },
      "release": {
        "status": "not_provided_protocol_example",
        "sha256": null,
        "reason": "no_actual_corpus_or_method_execution",
        "next_condition": "bind permitted actual bytes and role before a separately opened run"
      },
      "background": {
        "status": "not_provided_protocol_example",
        "sha256": null,
        "reason": "no_actual_corpus_or_method_execution",
        "next_condition": "bind permitted actual bytes and role before a separately opened run"
      },
      "query_table": {
        "status": "not_provided_protocol_example",
        "sha256": null,
        "reason": "no_actual_corpus_or_method_execution",
        "next_condition": "bind permitted actual bytes and role before a separately opened run"
      },
      "fit_information": {
        "status": "not_provided_protocol_example",
        "sha256": null,
        "reason": "no_actual_corpus_or_method_execution",
        "next_condition": "bind permitted actual bytes and role before a separately opened run"
      },
      "confirmation_truth": {
        "status": "not_provided_protocol_example",
        "sha256": null,
        "reason": "no_actual_corpus_or_method_execution",
        "next_condition": "bind permitted actual bytes and role before a separately opened run"
      }
    },
    "source_binding": {
      "origin": "Zoo-original E01-W01 decision specification",
      "work_canonical_sha256": "deb7b6e5cec0e3c05750843d442a9acc29a021445f2f258fb69be88d4f48c894",
      "observed_legacy_package_python_manifest_sha256": "ec748d03c16181a69d94d510cfe9a2c6bcff16357b4796ee37441f903ac857d7",
      "observed_legacy_python_module_count": 171,
      "pyproject_sha256": "ccc493927a1b625f979673481b89992ee3f0e4afb30cff414e1cba5bd89a86b5",
      "lock_sha256": "fd61aca912d66679a5daf970238bd651e1d61994ff4a81c1fde38d13a1b13b9f",
      "python_version": "3.11.11",
      "connection_approved": false,
      "future_condition": "renew actual source/helper/lock/all-settings review before any new runtime connection"
    }
  },
  "pre_score_commitment": {
    "canonicalization": "UTF-8 sorted-key compact finite JSON of content; no newline",
    "sha256": "067a1c398d6dcfffb3fc06a7775ae1e86aabee64fe1295757784071d2b99b560",
    "score_disclosed_before_commitment": false,
    "signature_status": "not_provided_protocol_example",
    "signature_reason": "No research batch opened and no signer identity/key configured. Hash is byte binding, not identity authentication.",
    "future_activation_condition": "separate actual run must bind source/lock/input/review hashes and record a verified configured signer or explicitly governed acknowledgement before any score opening"
  }
}
```

<a id="estimand-and-interpretation"></a>
## 推定対象、δ、負結果

主推定対象は、この固定 corpus・許可された role 分割・初期集合・予測/採点契約を条件とした
推薦の確認差。policy p と control c について共通確認 block の
`D[p,c,q] = mean_b(metric(confirm(p,q),b) - metric(confirm(c,q),b))` を記録する。
例は maximize AUROC なので正の差が p に有利。一般の minimize では raw 差も保存し、
有利方向へ符号を変えた値を別 field にする。確認 absolute 値、初期 baseline、初期 best、
controls 間差、全 policy の曲線を残し、都合のよい比較だけを成功後に選ばない。

独立に収集された corpus の来歴・利用権限・人物/収集単位の重複条件・同じ game が
文書化されたときだけ、各 corpus 内の対応差を **corpus 等重み**で macro 集計する。
seed 違い、同表の分割、合成 fixture の反復を独立 corpus に数えない。根拠がなければ
macro は not_assessed、独立性は unknown とし、不足情報と次条件を保存する。
レコード分母を pool した値や seed SD を独立 corpus に対する信頼区間へ変換しない。

事前 δ に届かない差や負の差も、有効に完了した結果として保存する。
この条件での BO 追加価値仮説が支持されないという解釈と、実装・入力・資源 failure を区別する。
BO が勝つことを protocol の受入条件にしない。平坦面、良い初期点、宣言順の偶然、
座標/kernel 不適合、費用、role 間分布差は競合説明であり、一つの差から原因を断定しない。
oracle 未観測なら「改善余地がない」と確定しない。failure/unfinished を0 AUROC や性能負例へ
補完せず、理由・費用・次条件を持つ別状態で残す。確認後の改良にその得点を使う場合は
開発履歴として登録し、新しい確認 batch を作る。方式全体の研究価値へ一般化しない。

## 原典・互換性・未実装の境界

設計の原典は上記 Zoo 原票と独自規則。既存 BO の actual `validate_config/propose` と
既存横断評価 `_alignment/run`、既存文書・例・テストを revision/hash へ束縛して静的に読む。
固定 Matérn/EI adaptation と、原著の kernel 積分・cost-aware/pending/noisy acquisition を含む
全体再現を混同しない。この単位では原論文・著者原実装の新規取得や revision 監査をしていない。
それらの取得状況は unknown/未取得として、後続の原著アルゴリズム接続前に一次資料と
原実装 revision/hash・全差分を実際に照合する条件を残す。既存文書のリンクを取得済み証拠としない。

既存 `bayesian_search.run/propose`、`cross_evaluation.run`、v1 の数値・RNG・順序・guard は
変更しない。とくに v1 は初期観測だけの budget を拒否するまま、新比較入口の q=initial 停止は
E01-W02 の別契約。旧設定の自動変換や既存 receipt の再署名を行わない。新入口は新 output。
package 全 Python source の lock は新 Python file 追加でも変わるため、旧 run は元 source/lock/
環境の snapshot でだけ再開する。新 source で旧 hash guard を緩和しない。

E01-W01 は文書・手 oracle の有限照合だけ。実 controller は E01-W02、曲線/確認差 report は
E01-W03、初期化・費用・座標・確認計数は各原 work へ残す。これらを package 所属だけで
実装/監査済みとしない。後続は実 source closure と依存版・全 setting/policy/seed/transform、
入力/前処理/fit-predict 権限/尺度/ties/fallback を再 review し、未解決の backend・状態復元・
数値・interface は手計算と独立式で動的 audit してから接続する。未取得 trained method を
別 algorithm で代用しない。有限 fixture は性能・公式得点・DP・真の隔離を示す証拠ではない。

<a id="typed-objectives-e04"></a>

## typed objective・制約の決定票（E04-W01 追記）

比較の情報予算・方策・確認 barrier は本書の E01-W01 本体を正本とする。
[目的値の決定票](search_objectives.md#typed-objective-contract)は AUROC、校正 TPR、FPR 可否、
worst-group、utility の metric/単位/方向と支持・権限を別 descriptor にする。
score 開示前 commitment は同票の hash を参照し、α、FPR 許容幅、最小 group 支持、
unknown rule、対照と実用差 δ、その metric/単位、全 policy/seed/transform を含める。
δ の比較意味・方策ごとの課金をこの追記で再定義しない。

[役割と可視性](search_objectives.md#roles-and-visibility)に従い、確認 FPR 再検証は推薦修正へ戻さない。
[可否と推薦](search_objectives.md#feasibility-and-recommendation)では経験可否と保証を区別し、
独立単位未確定なら区間を作らず、支持不足・空群・unknown を 0 や全体値で補わない。
feasible 候補なしの no_recommendation と least_violation 診断、全件 nonmember の退化を別に残す。
[有限判定票](search_objectives.md#finite-decision-fixtures)は仮想の算術例で、比較 run の実績ではない。
固定 release の攻撃パラメータ比較では [utility 一定](search_objectives.md#utility-game)を表示する。
公開処理を変える utility 研究は別 game/schema/許可 train-test task を宣言して扱う。
この決定は既存単体 mean_auc/mean_tpr、横断 v1 の mean_auc のみという受理条件を変更しない。
新しい接続は E04-W02 等の実装・source-bound 監査後、新 schema と新 output を使う。

本体の mean_auc・δ=.02 AUROC の非実行例と、E04 F0 の δ=.05 TPR の票は別 descriptor である。
本体 JSON の objective_spec_ref=not_connected/null は書き換えず、実行接続のない状態を保持する。
制約付き新 packet では支持が成立した feasible 候補を推薦対象にし、有限値でも unknown を混ぜない。
feasible 集合が空なら推薦/定義可能な oracle gap は欠測として扱い、gap0 へ補完しない。
E01 の予算・方策・既存無制約の推薦規則をこの新しい票へ黙って変換しない。
