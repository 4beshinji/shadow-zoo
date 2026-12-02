# Metric / attempt status (`shadow-zoo-metric-status-v1`)

Z08-W01 の Zoo 独自 metadata 契約。`metric_status.py` は計算状態 × 証拠状態の型正本で、
metric 計算、支持の統計型、claim 判定、success seal の writer を重複実装しない。
既存 InputContractError / MethodDependencyError、CLI exit2/3 と unexpected traceback
再raise、artifacts の既存 allow_nan=False と named NaN/Infinity の parse guard は維持する。
新 metadata は明示 opt-in であり、既存 CLI / runner / error class の変更はない。
read_json に限り下記の exponent overflow guard を追加する。Z08-W02 の実際の演算
overflow 検出・stage 接続は別作業。

原仕様は themes/Z.json Z08-W01、backlog の WP-report_schema-01 と integration/reports.json。
current_delta 各分類には Z08-W01 の追加差分はない。原 Z08 調査の「CLI 分類と非有限 JSON
拒否は既存」の再確認を保持し、既存機能を新実装として数えない。

## 計算と証拠の独立な軸

計算状態は computed / not_run / not_applicable / input_incompatible /
dependency_unavailable / implementation_failure / undefined_statistic / numeric_failure。
証拠状態は sufficient / insufficient_support / insufficient_precision / not_assessed。
これらを相互変換しない。証拠状態は caller の明示した評価であり、source hash や値の有無
から科学的十分性を推論しない。各組合せは metadata として保持でき、performance supported
や causal claim へ自動昇格しない。各 evidence 状態には対応する固定 reason code を持つ。

`status(...)` 又は `MetricStatus(dict)` で明示的に作る。snapshot は原生 finite JSON を
canonical UTF-8 / sort_keys / compact separators / 改行なしで捕捉し、返却 dict は複写。
未知 field/version/state、循環、任意 object、非文字列 key、無効 Unicode、NaN/Infinity
を拒否する。value は以下の厳密な関係を満たす。

| computation / value_kind | value / support |
|---|---|
| computed / finite | 有限 int/float（bool 除外）、正の整数 support、reason=null |
| computed / positive_infinity | value=null、正の support、reason=defined_positive_infinity |
| その他 / absent | value=null、support は非負整数又は未知を示す null。状態固有 reason が必須 |

computed0 と absent/null は異なる。評価対象 support0 は undefined_statistic/support_zero。
not_run は実行していないことなので、support が未知である null と理由/次実行条件を残せる。
probability 未出力は not_applicable/probability_not_emitted、欠落依存は dependency_unavailable。
定義上の無限損失は computed の tagged result であり、演算 overflow の numeric_failure へ
読み替えない。ここから search 数値を作る adapter は置かない。

context は setting_id、attempt_id、stage、task、target_kind、unit、role、definition_sha256。
attempt_id と definition_sha256 は lowercase SHA-256。task は MIA/AIA/utility/workflow、
target_kind は numeric/categorical/not_applicable、unit は record/group/population/query_pair/
component。stage は明示した prepare/generate/predict/calibrate/score/search/selection/confirm/
report/validation。context/権限の真偽や物理的独立性を認証する型ではない。

## L06 の actual provider を lossless に包む

原 L06-W01 proposed_symbols と役割分離に従い、予測 batch は
`methods/common/attribute_prediction.py`、評価専用 `MetricResultV2` は既存
`aia_evaluation.py` への追加を正本とする。backlog の別の file 位置表記はこの原要件と
役割境界に対応付ける。Z08 に MetricResultV2 を複製しない。

`from_metric_result(result, context=..., next_condition=...)` は actual MetricResultV2 の
exact type を要求する。as_dict の7 field と provider の sha256 をそのまま保持する。
読戻しも actual `MetricResultV2.from_dict` を呼び、独自の代替型を作らない。

| provider status/reason | Z08 computation / kind / reason |
|---|---|
| finite | computed / finite / null |
| positive_infinity | computed / positive_infinity / defined_positive_infinity |
| no_support | undefined_statistic / absent / support_zero。no_positive_weight/no_effective_support は同名理由と raw support/count を保持 |
| unknown_class | undefined_statistic / absent / unknown_truth_class |
| not_evaluated | not_run / absent / provider_not_evaluated。required_component_no_support は同名理由を保持 |
| implementation_error | implementation_failure / absent / provider_implementation_error。numeric_overflow は numeric_failure/arithmetic_overflow |

これは報告語彙の mapping で、元 status/reason/support/finite_count/infinite_count/unknown_count
を失わない。未知 provider 状態、hash 又は mapping の矛盾は拒否する。not_run には
next_condition を明示する。数学的無限と overflow、未評価と支持0を統合しない。

## requested coverage

`coverage(list[MetricStatus])` は全 requested observation を数える。identity は context 全体。
同一 setting/attempt 内の異なる definition/role も別観測として保持し、完全重複は拒否する。
requested = computed + failed + not_run + not_applicable + undefined_statistic。
failed は input/dependency/implementation/numeric の4状態。computed の finite/infinite 件数、
全 computation/evidence/reason 件数、各 next_condition も返す。これは行支持数の合計ではない。

completion_fraction は computed/requested。requested0 は null/no_requested_observations。
undefined や failure を除いた分母へ変更しない。defined infinity は評価された結果として
computed に数えるが、有限 search observation として受理した意味ではない。

## 公開 sanitized error と私有詳細

`run_attempt(operation, context=..., on_failure=..., next_condition=...)` は任意の計算結果を
成功時にそのまま返す。context は operation の前に複写する。operation は計算だけを担当し、
成功公開は owner の既存 runner が成功後に行う。この helper 自身は success publisher を
受け取らず、ファイル/旧成功 receipt を開かず、success seal を作らない。

Exception は InputContractError、ImportError/MethodDependencyError、NumericMetricError、
その他の unexpected に分類する。NumericMetricError の operation は subtract/square/
reduction/other のみで、値を含めない。実際の数値演算検出は Z08-W02 が実装する。

public error bytes は version/stage/computation_status/reason_code の許可 field だけから
構築する。str(error)、args、error class 名、observed、traceback を公開用へ入れない。
`sanitized_error_ref` は kind=sanitized_error、実 bytes の hash と byte 数だけで、私有 path
を含まない。owner はこの bytes を別 artifact として保存し、私有 Exception を安全な詳細
store へ保持できる。caller の context/next_condition が安全であることは別途 owner が確認する。

on_failure は AttemptFailure（immutable status/public bytes、actual private exception）を
受ける。failure-only sink から戻った後、元の例外を bare raise し、別 algorithm への差替えや
黙った継続をしない。sink 自体の Exception でも元の例外を保って再raiseし、固定文の note を
付ける。これは failure 保存の成功を保証しない。KeyboardInterrupt/SystemExit 等の BaseException
を通常の metric failure に変換しない。owner の operation 自身が先に行った任意 side effect
を rollback する機能もない。適切な stage 分離と既存 immutable writer が必要である。

## 互換性・検証

原 CLI の exit2/3/再raise と既存 test を固定 baseline のまま確認する。private failure fixture
では plan/prediction/calibration の既存成功 bytes を保ち、failure attempt だけを保存し、
unexpected 時に新 calibration/report seal を作らないことを確認する。これを全実 runner の
新しい failure 接続が完成した証拠にはしない。

既存 API/通常 config/数値/receipt/source snapshot は変更しない。上記の JSON 追加拒否と新 module で
package source hash は変わるため、旧 run は元 snapshot/lock/環境で再開する。欠けた旧 metadata
を推測補完・再署名・再採点しない。新 metadata は新 run 又は読取専用 export 用。

全8×4 status の truth table、computed0/null、provider 全状態/各 count、strict JSON、context
snapshot、sanitization、coverage、callback failure/再raiseと各新設定を source-bound review へ
束縛し、copy と installed wheel を Cup/repo import なしで確認する。研究上の性能、包含効果、
DP 保証、authenticity をこれらの型・hash・有限 fixture から主張しない。

既存 read_json の parse_constant は named NaN/Infinity を拒否するが、JSON number の
exponent overflow（例1e400）が inf に復号される経路は残っていた。Z08-W01 は局所的に
parse_float callback を加え、元と同じ float 変換の結果が非有限なら ValueError を送出する。
有限値・int/float 型・signed zero・通常の JSONDecodeError・重複 key の last-wins は保持する。
許容された有限 underflow の0への丸めも元の Python float のままで、0への代替処理はない。
parse_checked_json の別の厳格 field/重複 key 契約は流用・変更しない。新 MetricStatus も
渡された非有限値を独立に拒否する。json_bytes/fingerprint の式・値は変えない。
