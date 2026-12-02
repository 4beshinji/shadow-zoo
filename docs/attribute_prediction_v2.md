# L06-W01 属性予測 batch と評価状態 v2

Zoo 独自のデータ契約と evaluator bridge。原仕様は themes/L.json の L06-W01 全文。
原著 pipeline 再現や新方式の性能承認ではない。新入口のみで既存 clinical AIAPrediction、
TimeDistributionBatch、AttributeTask、same-target evaluator の本体と signature を保つ。
新 plan hash と新 output root にだけ出力し、旧 artifact を推測変換・再封印しない。
L01-W01 の許可 B/C/query K と evaluator truth の境界をそのまま保持する。

## 正本の調整

原 work proposed_symbols と engine package の明示分離を採用する。
`methods/common/attribute_prediction.py` が AttributePredictionBatchV2 と opaque ID join の正本。
評価専用 MetricResultV2 と集約・表示・search adapter は `aia_evaluation.py` の正本。
aia_utility 統合の「両型を methods/common に置く」という記述とはこの点を明示調整した。
common から evaluator への import はなく、MetricResult/truth は予測型へ入らない。
既存 aia_evaluation は保存し新 symbol を末尾追加する。Z08 はこの実型を参照する。

## 予測入力

`AttributePredictionBatchV2(value, expected=contract)` / `validate_prediction_batch` を明示使用。
value の fields は schema_version=`attribute-prediction-batch-v2`、tag、target、known_columns(K)、
query_ids、unit、domain、output_scale、origin、payload。categorical_probability だけ
ontology_sha256 と class_order を追加する。expected は target/K/unit/domain/output_scale と
categorical 時の ontology_sha256/class_order を持つ事前契約で、canonical JSON の一致を要求。
query_ids/K は重複のない非空文字列 ID の list。空 query batch は許す。target は K に含めない。
`query_join_indices(actual, requested)` / batch.align は ID 集合を一致検査し bijective join。
shape だけによる同長逆順の取り違えを認定しない。意図的に誤った値へ正しい ID を後付けした
場合の科学的正しさは validator だけでは検出できず、方式ごとの独立 oracle が必要。

origin は kind、source_sha256、setting_sha256。kind は public_schema_metadata / development_B /
visible_C のどれか。query_truth を拒否し、hidden Y を ontology/support の作成に使わない。
これらは呼出側の許可/provenance 宣言であり、hash で発行者や権限を認証しない。

- point: payload は行ごとの値。output_scale=target_value。numeric domain は
  `{kind:real|integer,bounds:null|[low,high]}`、category は `{kind:category,values:[...]}`。
  numeric は有限値、integer は Python int（bool 不可）。category は型付き文字列/int/float。
- categorical_probability: payload は N×K、output_scale=probability、category domain を要求。
  class_order は一意な class ID、domain.values との位置対応を事前 contract で固定する。
  実確率は有限、0≤p≤1、行和 abs(sum−1)≤1e-12/rtol0。raw をそのまま保持し除算正規化しない。
  JSON 数値はこの入口で binary64 計算対象。float32 backend/dtype byte 接続は別 adapter の監査が必要。
- numeric_discrete_distribution: payload 各行は非空同長 support/probability。support は有限、
  domain 内、厳密昇順、重複なし。real は負値可。probability は有限非負、行和の同じ absolute
  tolerance の内側だけ各 p/sum へ明示正規化。単一 mass が 1+5e-13 の場合もこの規則で1となる。
  categorical の [0,1] 検査・無正規化とは区別する。許容差外は修正せず拒否。

as_dict は normalized payload、input_sha256、normalization_policy を返す。input hash は元 value
の UTF-8、ensure_ascii=False、sort_keys、compact separators、改行なし SHA256。丸め・clip・
support 並替え・重複併合はしない。保存 reader `from_dict(saved,expected,original_input)` は
元入力を再検証して normalized payload と hash の完全一致を要求する。元入力は別途保持する。
class codec は Z04 決定通り、string 原値、integer 十進文字列、float64 big-endian hex。
float の ±0 は +0 に揃え、int 0 と float 0.0 は別 class。bool/nonfinite/null は拒否する。

## MetricResultV2

constructor `(status,value,reason,support,finite_count,infinite_count,unknown_count)`、
strict `from_dict`、detached `as_dict` と read-only properties、sha256 を提供する。
as_dict はこの7 fields だけ。sha256 は既存 artifacts.fingerprint と同じ JSON bytes 規則。
count は bool を除く非負 int。F+I+U≤support とし、未評価/失敗行も support に残せる。

| status | value | 閉じた reason |
|---|---|---|
| finite | 有限 number | null |
| positive_infinity | null | zero_probability_for_truth |
| no_support | null | empty_support / no_positive_weight / no_effective_support |
| unknown_class | null | truth_outside_ontology |
| not_evaluated | null | not_evaluated / required_component_no_support |
| implementation_error | null | implementation_error / numeric_overflow |

finite は positive finite_count、positive_infinity は positive infinite_count、unknown_class は
positive unknown_count が必要。empty_support は raw support0 の時だけ使う。数値 overflow は定義された無限損失にしない。raw exception 文字列を
reason に入れない。finite aggregate でも事前 weight0 の無限/未知項目 count は保存する。

`categorical_raw_log_loss_v2(batch,truth_by_query_id,policy='aia_raw_log_loss_v1')` は evaluator のみ。
truth ID 集合と型付き class codec を使い、ontology を変更しない。各行 -ln(p_true) を返す。
p_true=0 は positive_infinity、ontology 外は unknown_class、有限 .5 は ln2。
これは L06-W01 の状態 bridge で全カテゴリ指標は後続 work。
Z04 の dtype epsilon 両端 clip（float64=2^-52、float32=2^-23、clip 後無正規化）と utility
clipped_logloss_eps_1e-15 は別 policy。ここへ指定すれば拒否し raw loss を黙って有限化しない。
point から soft probability は作らない。Z04 clipped 計算の実装完了を本 work へ算入しない。

## 集約

`metric_weight_plan(weights,required)` を採点前に宣言し、artifacts.fingerprint(plan) を保存する。
`aggregate_metric_results(results,weights=...,required=...,weight_plan_sha256=...)` はその同一性を検証。
hash 自体は宣言時刻の証明ではなく plan/実行 provenance は呼出側が保持する。
全項目の support/F/I/U を、weight0 も含めて合計し脱落させない。
正 weight の状態優先は implementation_error → not_evaluated → unknown_class →
positive_infinity → finite。必須 no_support は not_evaluated/required_component_no_support。
この必須欠測は他の not_evaluated と共存しても同 reason を返す。error はその前に伝播する。
optional no_support を対象外とする場合だけ required=false を事前宣言する。optional でも
実際の error/not_evaluated/unknown/infinity は正 weight なら伝播する。
正 weight が無ければ no_support/no_positive_weight。対象が optional 空群だけなら raw支持0はempty_support、zero-weight項目にraw支持が残る時は
no_effective_support。
有限平均は事前 weight の加重平均。weight を最大値で割ってから加算し overflow を避け、
有限演算が成立しない場合だけ implementation_error/numeric_overflow。数学的 infinity のある平均を
有限行だけで計算し直さない。列挙6状態は平均後も別状態のまま保存する。

## 表示・保存・search

finite は数値文字列、infinity は `+∞（真値に確率0）`、他は `NA [status: reason]`。
表示は保存 value=null を変更しない。既存 artifacts publish/read/非有限 guard は変更しない。
`metric_to_search_observation(result,output_root=new_dedicated_root,plan_sha256=new_plan_hash)` は
versioned receipt を immutable publish した後に finite だけ float を返す。root は空又はこの v2
receipt だけの専用場所を要求し、旧 workflow artifacts の root へ追加しない。
positive_infinity receipt は evaluation_status=completed_nonfinite_objective、
search_status=unusable_objective。MetricSearchObservationError(code=unusable_objective,receipt=...)
で停止し GP fit/propose も次候補提案も呼ばない。他の非finite status も receipt を残して停止。
raw NaN/Infinity、0補完、無断 clip、欠測行削除は使わない。実 GP に対する最適化性能の証拠ではない。
