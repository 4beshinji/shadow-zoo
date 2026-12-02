# 探索目的・制約・group・utility の決定票（E04-W01）

本書は Zoo 独自の設計仕様 `search-objective-protocol-spec-v1` である。
将来の `search_objective_v1` block と `shadow-zoo-comparative-search-v1` の意味を決める。
文中の JSON と数値表は有限の仮想 fixture であり、実行可能な runner 設定でも実測性能でもない。
新 evaluator・推薦器の接続は E04-W02 の実装と新しい source-bound 監査で扱う。
[比較 protocol](search_comparison.md) が情報開示予算・比較方策・確認 barrier の正本であり、
本書はそのアルゴリズム、観測課金、比較回数を再定義しない。

既存単体 `shadow-zoo-bayesian-search-v1` は `mean_auc`、`mean_tpr`、`mean_fpr` と
maximize/minimize を受理する。したがって **mean_auc と mean_tpr は既存単体で利用できる**。
一方、`shadow-zoo-cross-evaluation-v1` は **mean_auc / maximize のみ**を受理する。
新目的の field を旧設定へ挿入せず、現行の値・順序・同点・拒否条件を保持する。
既存 `_evaluate` の有限非負 guard は 0、1、1.1 を受理し、負値を拒否する。
新型で signed value を扱うためにこの guard を弱めない。
旧 run は元 source/依存環境でのみ再開する。将来の Python file 追加も source identity を変えるため、
新入口には新 output/plan hash を使い、旧 receipt/seal を変換・上書きしない。

<a id="typed-objective-contract"></a>

## 一つの平均 scalar へ名前を付け替えない

目的の共通 descriptor は task、game、target、known columns、metric ID/revision、unit、
weighting、direction、support policy、status、raw signed value を持つ。
[Metric definition](metric_definitions.md) と [GameSignature](game_signatures.md) の参照を検証し、
同じ値や表示名でも game/target/role/unit/重みが違うものを結合しない。
将来の reader 正本は `search_objectives.py`、AIA 用 facade は `aia_search.py` とする。
本書はこれらを実装済みとはしない。既存 AIA `MetricResultV2` の再利用と探索への接続は別に確認する。

| family | raw metric と方向 | threshold / support / 意味 |
| --- | --- | --- |
| auroc | 正負対に対する AUROC、maximize | 同点は 1/2。member と nonmember の両方が必要。閾値は非適用 |
| calibrated_tpr | TP / member 評価 unit 数、maximize | 別の nonmember 校正から固定した t を適用。target_fpr、実測 FPR と feasibility を別 field に保持 |
| fpr_constraint | FP / nonmember 評価 unit 数を上限と比較 | 目的値そのものと分離。`cap = target_fpr + fpr_tolerance`、比較は `<=`。数値 violation は max(0, FPR−cap) |
| worst_group | 事前に必要と宣言した group の base metric の min を maximize | base metric、全 group 集合、各支持、mask 権限を固定。高い方がよい metric のみこの min。loss の worst は max / minimize と別 descriptor |
| utility | task に固有の accuracy / MAE / loss 等、宣言した方向 | feature/target/domain/単位、学習・評価 role、前処理・model・seed、baseline と差の定義を必要とする |

AUROC は `sum(1[s_member>s_nonmember]+0.5*1[equal])/(n1*n0)`。
TPR/FPR は同じ固定閾値について `score > t` の TP/FP をそれぞれの分母で割る。
row、person 等の score unit と独立 cluster、校正 stratum は別 field にする。
seed 平均、population 等重み、row pool は異なる estimand であり、分母を黙って変更しない。
目的の向きに合わせる内部符号変換を行う場合も raw value、単位、direction と変換を別保存する。
負の utility 差・包含差を 0 に clip せず、MAE を AUROC のような値へ置換しない。

### score 開封前の必須票

| block | 固定する field と拒否条件 |
| --- | --- |
| identity | schema/version、objective_id、task/game 参照、target、ordered known columns、metric ID/revision、raw 単位、direction、集約と事前重み。未知版・異 target/game/unit は unsupported / incompatible |
| threshold_policy | policy/version、score 尺度・向き、fit/preprocessing state hash、calibration role/unit/aggregation/scope、strict `>`、threshold receipt。AUROC だけなら非適用を理由付き明示 |
| constraint | `target_fpr=α`、`fpr_tolerance`、実測支持、empirical / interval 判定 mode、unknown rule。α は運用目標であり母率保証ではない |
| support | min calibration nonmember、min evaluation member/nonmember、group ごとの最小支持、必要 group と optional group の事前区別。支持不足を score 開封後に緩和しない |
| groups | group ID と predicate revision/hash、許可列・来歴・owner 権限、evaluator-only / routing 用の区別、unit と重複群の扱い、empty/unknown rule |
| uncertainty | independent unit の宣言・根拠・未知理由、conditioning、interval method/revision/level、multiplicity、必要な再取得。未確定なら interval=null と理由 |
| comparison | E01 の対照・paired identity・実用差 `minimum_effect_delta=δ` への参照。δ の metric/単位/方向を含め、FPR 許容幅や統計 tail probability、DP δ と混ぜない |
| utility | task/schema、X/Y、許可 train/test role、metric/direction、model/preprocessor/seed、比較 arm と source/release/query binding、constant 判定と別 game 条件 |

これらを candidate/setting の具体 parameter、全 seed block、変換・policy、未評価項目の reason と
next_execution_condition、source closure・依存 lock hash と一緒に canonical JSON へ束縛する。
この設計の hash は UTF-8、sorted keys、compact separators、`allow_nan=False` で作る。
E01 の score 開示前 commitment はこの objective packet の SHA-256 を含める。
hash 単独を宣言時刻や権限の証明にせず、外部保持した plan anchor と開示台帳の来歴を結ぶ。
α・δ・最小 group 支持・可否不明 rule を落とした票では score を開封しない。
empirical_higher の α は既存単体と同じ 0<α<1、許容幅は有限の 0<=fpr_tolerance<=1−α。
最小支持は bool を除く正の整数、δ は metric/単位を持つ有限非負値とする。
比較改善は maximize なら candidate−baseline、minimize なら baseline−candidate と明示する。
score/threshold は有限値とし、未推定を ±Infinity の sentinel にしない。
group mask は ordered query ID と一致する bool 配列で、長さだけの対応を認めない。

### 型付き packet の記入例（fixture 専用・未接続）

この例は F0 の意味を JSON で表す設計票で、既存 runner に渡す config ではない。
`*_ref` は実物の authority/receipt を与えるまで未束縛であり実行 admission は成立しない。
実際の packet は参照解決後の全値を含めて hash 化し、下記の仮想値を実績へ読み替えない。

```json
{
  "schema_version": "search_objective_v1",
  "protocol_kind": "design_fixture_not_runner_config",
  "objective_id": "F0-calibrated-tpr",
  "task": "release_mia_row",
  "game_signature_ref": null,
  "target": "membership",
  "known_columns": ["age_band"],
  "family": "calibrated_tpr",
  "raw_metric": "TP/member_evaluation_units",
  "metric_definition_ref": null,
  "unit": "record",
  "weighting": "equal_record_within_declared_group",
  "direction": "maximize",
  "threshold_policy": {
    "policy": "empirical_higher",
    "comparison": "strict_gt",
    "calibration_role": "development_calibration_nonmember",
    "calibration_unit": "record",
    "aggregation": "identity",
    "scope": "global",
    "score_state_ref": null,
    "threshold_receipt_ref": null
  },
  "constraint": {
    "target_fpr": 0.25,
    "fpr_tolerance": 0.0,
    "mode": "empirical",
    "scope": "each_required_group",
    "unknown_rule": "no_recommendation"
  },
  "support": {
    "min_calibration_nonmember": 4,
    "min_evaluation_member": 2,
    "min_evaluation_nonmember": 2,
    "min_group_member": 2,
    "min_group_nonmember": 2
  },
  "group_masks": {
    "required": ["all", "older"],
    "optional": [],
    "predicates": {
      "all": {"kind": "all_declared_query_units"},
      "older": {"column": "age_band", "operator": "eq", "value": "older"}
    },
    "permission_scope": "visible_query_evaluator_only_no_threshold_routing",
    "authority_ref": null,
    "allow_overlap": true,
    "empty_required_group": "unknown_no_recommendation"
  },
  "uncertainty": {
    "independent_unit": null,
    "independence_status": "not_established",
    "interval": null,
    "reason": "independent_unit_not_established"
  },
  "comparison": {
    "protocol_ref": null,
    "minimum_effect_delta": 0.05,
    "delta_unit": "paired_TPR_difference",
    "baseline_ref": null
  },
  "utility": {
    "task_ref": null,
    "status": "not_evaluated",
    "reason": "permitted_train_test_task_and_measurement_not_provided"
  },
  "admission": "illustrative_unbound_not_executable"
}
```

この packet の最適化目的は全体 TPR、FPR 制約は required 群ごとである。
worst-group を選ぶ packet は family と base_metric/min 集約を別途明示する。
全体 TPR も必要支持を満たしていなければ未成立である。
`utility.status=not_evaluated` を accuracy の値や制約達成へ補完しない。
utility を目的に選ぶには次節の task 入力と観測が必要になる。

<a id="roles-and-visibility"></a>

## 開発・校正・確認の役割

| role | 許可用途 | 次の role への持込み |
| --- | --- | --- |
| development_fit | 許可された学習・前処理・攻撃 fit | fit state と source 参照を固定。現在の query truth/秘密 target を予測器へ渡さない |
| development_selection | E01 に課金した目的値・制約の開示と推薦 | selection 内の評価 score は開発情報。低 FPR 教師には selection 内で独立に宣言した校正 role が必要 |
| development_calibration_nonmember | 開発 objective 用の既知 nonmember 閾値取得 | 評価分母と別の roster。開発 threshold を確認用へ自動転用しない |
| confirmation_calibration_nonmember | 選択封印後、固定 policy で確認閾値を作る | 値を推薦・帯域・group 定義の修正へ戻さない。開発 fit/選択 roster と交差させない |
| confirmation_evaluation | 全比較の推薦・予測・閾値の封印後に採点 | 実測 FPR の再検証も評価結果。選び直し・再校正・比較票修正に使わない |

全推薦封印→確認予測/固定 policy の校正→全予測・閾値封印→確認採点という barrier を守る。
許可された fit 情報と schema/release/background/query 以外の確認 truth を探索器へ渡さない。
`calibration_scope`、`fpr_unit`、score aggregation、t の方向と同点を
[条件付き校正契約](calibration_protocol_v2.md)へ一致させる。
empirical_higher の有限 fixture では、昇順 n 個の校正 score の
`ceil((n−1)*(1−α))` 番目（0 始まり）が t で、t と等しい score は陰性である。
支持ゼロで分位点を作らず、group 閾値の平均を pool 閾値にしない。

visible group の mask は許可された query 特徴だけの固定 predicate から再計算する。
任意 callable や確認 membership/target truth、私有 source/person/population ID、秘密 rare mask を
routing へ渡さない。hash 化・改名でも元入力の権限制約を引き継ぐ。
evaluator-only group は owner が許可した private assignment/crosswalk と query ID から
trusted evaluator 内で作ることもできるが、authority/revision/取得範囲を固定し外部へ渡さない。
その採点権限は method の入力・閾値 routing 権限にはならない。
membership truth は TP/FP の計数だけに使い、確認 score/truth を見て群の定義を作り替えない。
[階層単位](group_protocol_v2.md)と[対応の可視性](group_visibility_games.md)を参照し、
public linkage、group ID、独立 cluster が同じものだとは扱わない。
重複群を許すなら各群内の分母を別表示し、群支持の和を unique query 数や独立数へ換算しない。
未知 group から全体 metric や global threshold への暗黙 fallback は行わない。
校正仕様で明示された fallback を使う拡張は、effective scope/理由を別 setting として監査する。

<a id="feasibility-and-recommendation"></a>

## 数値状態、可否、推薦を分ける

metric payload は L06 の `MetricResultV2` の七 field
`{status,value,reason,support,finite_count,infinite_count,unknown_count}` を保持する。
`finite` だけが有限 signed number の value を持つ。
`positive_infinity`、`no_support`、`unknown_class`、`not_evaluated`、`implementation_error` は value=null。
raw JSON の NaN/Infinity は受理しない。真値に確率 0 の log loss は定義済みの
`positive_infinity / zero_probability_for_truth` であり implementation_error に読み替えない。
receipt を `completed_nonfinite_objective` として保存し、`unusable_objective` で GP fit/propose へ渡さない。
他の非 finite 状態も欠落・0 補完・無断次提案で消さない。生の有限値に下限 0 を新設しない。

`objective_status`、`feasibility`、`recommendation` は上の metric status を拡張する field ではなく、
別 envelope として保存する。min support 未達でも定義可能な raw TPR/FPR は診断として残せるが、
objective_status=insufficient_support なら探索の usable objective にはしない。

| 条件 | objective_status / feasibility | 推薦・診断 |
| --- | --- | --- |
| 宣言支持と必要 metric が成立、empirical FPR<=cap | ready / feasible | 有効候補の中から direction に従い選択。同点は事前の candidate 順 |
| 十分な支持で FPR>cap | ready / infeasible | raw metric と violation を保存。有効な feasible 推薦の対象外 |
| required group が空 | empty_required_group / unknown | 群 metric は no_support/null。worst-group を 0 や全体値で埋めない |
| member/nonmember 分母ゼロ、最小支持未達、閾値なし | no_support / insufficient_support / no_threshold、feasibility=unknown | 原因と件数を別記し GP へ入れない。TPR が定義可能でも FPR 不明を feasible としない |
| interval 判定を指定したが独立単位・仮定が未確認 | interval_unavailable / unknown | interval=null、必要な根拠/次の実行条件を保持。経験値から仮の上限を作らない |
| group/utility provider 又は権限が欠ける | unsupported_capability 又は unauthorized_input | 必要な入力と理由を返す。mean_auc へ fallback しない |

worst-group は **事前固定された必要群すべて**で base metric と最小支持が成立した場合に限り min。
必要空群を後から optional に変えない。optional no_support を除外できる設定でも対象群・重み・件数を
事前固定し、脱落した群と理由を表示する。未知/未評価/実装失敗のある必須成分を有限平均から除かない。
L06 の集約状態・重み規則を保持する。

feasible 候補が無ければ `recommendation=null / status=no_recommendation` とする。
`least_violation` は、支持と全 constraint が既知の候補だけを用いた別の診断 object である。
制約の宣言順に violation を比較し、同点なら objective の方向、さらに候補宣言順で決める。
constraint が未知の候補には violation=null を残し、0 と扱わない。
least_violation を推薦や制約達成候補へ昇格させない。全件 nonmember とする解の
TPR=0/FPR=0 は退化診断 `all_nonmember` を伴い、FPR が低いだけで攻撃改善と呼ばない。
対照差 δ 未達、負差、no_recommendation も解釈と状態を伴う完了結果として保存する。

empirical mode は有限標本上の可否であり、母 FPR の保証ではない。
interval mode は必要な独立 unit、law、固定 fit/threshold 条件、方法・水準・多重性の根拠が
確定し source-bound 監査を受けた設定だけで使う。例えば上側端点 U<=cap で feasible、
下側端点 L>cap で infeasible、それ以外は unknown と事前指定する。
独立単位未確定の seed/query/release 反復へ二項区間や人口間区間を付けない。
α、fpr_tolerance、δ、interval tail_probability は別量であり、DP epsilon/delta とは別 namespace。

<a id="finite-decision-fixtures"></a>

## 有限の判定表（仮想値、run 未実施）

共通票 F0 は α=1/4、fpr_tolerance=0、比較 δ=1/20（TPR 差の単位）、
min_calibration_nonmember=4、min_evaluation_member=2、min_evaluation_nonmember=2、
各 required group の min_member=2/min_nonmember=2 とする。
mode=empirical、unknown_rule=no_recommendation、constraint_scope=each_required_group、必要 group は all と older、
older は許可された可視 age_band の eq predicate、同点は strict >、集約はこの有限表の row 比率。
独立単位は未確定なので全行の interval=null、理由 independent_unit_not_established。
この例の δ は E01 の比較票に渡す仮想値であり、既存比較設定の値を変更しない。

| fixture | 固定入力・raw metric | 目的 / feasibility / decision |
| --- | --- | --- |
| F1 同点多数 | cal=[0,0,1,1] → t=1。member=[1,1]、nonmember=[1,1]。4正負対すべて同点、AUROC=1/2、TPR=0、FPR=0 | 両群に必要支持がある別 mask を宣言した場合 calibrated_tpr=0、empirical feasible。all_nonmember。対照もTPR0なら差0<δで改善は未成立 |
| F2 空群 | F1 と同じ全体配列だが required older は member0/nonmember0 | older は no_support/null、worst_group=null、empty_required_group / unknown、no_recommendation。全体TPR0を代入しない |
| F3 nonmember 支持ゼロ | cal は F1、member=[2,2]、nonmember=[] | TPR=1、FPR/AUROC=no_support/null。feasibility=unknown、no_recommendation。FPR0とはしない |
| F4 FPR 条件違反 | cal=[0,1,2,3] → t=3。member=[5,4]、nonmember=[4,3,4,1]。TP2/2、FP2/4、AUROC=7/8 | calibrated_tpr=1、FPR=1/2>1/4、violation=1/4、infeasible。支持が成立した群は別表示 |
| F5 最小支持未達 | F4 の nonmember=[4] だけならFP1/1、member2 | raw FPR=1 とTPR1を診断保持。nonmember1<2、insufficient_support / unknown、GP不使用 |
| F6 区間不能 | F4 と同じ値、mode=interval、独立 unit 未確認 | 点のFPR1/2は表示するが区間可否は unknown。interval=null、no_recommendation。empirical 判定と混同しない |
| F7 feasible 無し | 十分な支持の候補AでFPR1/2、候補BでFPR3/4、双方TPR1、cap1/4 | violation A=1/4、B=1/2。no_recommendation、least_violation診断=A。Aを推薦とは表示しない |
| F8 constant utility | 同じrelease/task/model/test入力、攻撃帯域h=.5/1/2だけ変更。仮想utility accuracy=3/4を同じ1回の測定参照で表示 | utility差0、utility status=constant_by_design。同じ公開物の攻撃比較でutility trade-offの発見とはしない |

F1 の group 支持は all と older が同じ全4unitを指す重複許可の仮想 mask とする。
そのため各群の member2/nonmember2 は成立するが unique unit は4のままであり、8にはしない。
F2 は older を空 predicate に置き換えた**別の事前票**である。開封後に同じ票の群を変更した例ではない。
F3/F5/F6 は可否不明の異なる原因であり、低い性能が測れたという一つの状態へ潰さない。
本表は hand calculation と私有 stdlib 検算の対象であり、runner/GP/model fit、coverage campaign、
実人口・公式 tournament の結果を表していない。

<a id="utility-game"></a>

## 固定 release と公開処理を変える研究

攻撃帯域・locality だけを変え、release hash と utility task/train/test/model/seed が同一なら、
utility は同じ測定の参照である。未測定なら not_evaluated のまま、定数値を推測して作らない。
測定済みなら `constant_by_design`、共有 receipt、差0を表示し、複数攻撃の独立 utility 観測に数えない。
同じ schema でも別の fit/randomness を使った utility 値は、この定数の条件を満たさない。

公開処理・生成機構や release を変える utility 研究は別 game と question_id を宣言する。
必要なのは task/schema、target Y と可視 X、domain、train/test 集団・単位・時点、arm、
metric/方向、baseline/difference、許可学習入力、source 非交差、preprocessing/model/seed、重みと支持である。
例えば下流分類は許可された release の X/Y で fit、独立に宣言した utility-development で選択、
utility-confirmation の truth は採点だけに使う。test の正解から feature、前処理、label domain や
hyperparameter を選ばない。許可された元データ学習 arm がある場合はその権限を別に宣言する。
AIA nonmember target prediction、selector の selection-world AUROC、下流 control utility は別 metric/game。
高い background_constant accuracy から包含効果を推論しない。

catalog は新機構を継続して保持・追加する。未評価の各候補は実際の不足入力、未実装、
未取得原典、未確定権限等の理由と次の実行条件を持つ。
資源測定は batching/concurrency の設定根拠であり研究価値の判定ではない。
この票で開封する一つの batch を固定することと、将来の研究候補を追加することを区別する。

## 原仕様・source binding と引継ぎ

原仕様は E04-W01 と WP-search_objectives-01 の typed objective 決定である。
既存 BO は固定 Matérn 5/2 / 解析的 EI の adaptation であり、元論文全体の再現ではない。
今回 GP の計算・探索設定・比較方策を変更せず、原著再現や method 接続承認を発行しない。
静的比較は `bayesian_search.validate_config/_evaluate/propose`、`cross_evaluation.validate_config`、
`aia_evaluation.MetricResultV2/aggregate_metric_results/metric_to_search_observation` と既存契約を対象とする。
本書の二文書 hash、原票・関連仕様・元 source revision/hash、依存 lock、有限票の全設定と
期待値導出を私有監査票へ束縛する。新 evaluator の完成 bytes には改めて原仕様比較と必要な動的監査を行う。
E04-W02 の finite-only reader、signed/schema・strict tie・group/utility capability・推薦テストや
E01-W02 の比較 driver を本決定によって実装済みとはしない。
