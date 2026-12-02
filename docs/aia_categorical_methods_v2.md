# L06-W02: visible categorical count/neighbor probability v2

この Zoo 独自機構は `methods/aia/categorical.py` が計算正本。
`attribute.predict_attribute_probability_v2` は明示 opt-in delegate。
既存 `_mode`、point bank、既存 tie/通常設定/clinical API は変更しない。
原 work は themes/L.json L06-W02、統合は WP-method_definition-07。
新 output root/new plan hash だけに保存し、凍結 source/run/receipt を再封印しない。

## 由来と一次比較

原実装は Zoo の `methods/aia/tabular/point.py`（元 attribute.py）。本書を新規 probability
機構の原仕様とする。これはその確率出力への拡張であり、論文 pipeline 再現ではない。
一次資料の取得 bytes、固定 revision/hash、閲覧範囲、差分比較は監査 manifest と private receipts
に保存する。全文 PDF/source を公開 commit へ複製しない。

- [Fix-Hodges 1951 原報告](https://cs.nyu.edu/home/people/in_memoriam/roweis/csc2515-2006/readings/fix_hodges_51.pdf)
  section5/report15-16 は合併標本の近傍地域を扱う。ここは固定 k のクラス頻度を出す。
  原報告の二人口 density/likelihood 比や漸近証明を再現・適用したとは言わない。
- [Cover-Hart 1967](https://isl.stanford.edu/~cover/papers/transIT/0021cove.pdf)
  p22 の距離による NN と多数決の定義を比較した。論文の tie 取扱いと本仕様の固定順は異なる。
  この有限 artifact に論文の大標本 risk 結果を付与しない。
- [公式 scikit-learn 1.9.0 実装](https://github.com/scikit-learn/scikit-learn/blob/77def0ed6e3beab57244885d2a584470e96c103d/sklearn/neighbors/_classification.py)
  KNeighborsClassifier.predict_proba は uniform vote を正規化する。α0 の no-distance-tie fixture
  を動的対照にする。これは比較対象の公式実装であり1951/1967著者による digital code ではない。
  class 推定/辞書順、backend distance、同距離行順と、本仕様の固定 ontology/α/型付き tie は別。
- [CMU 2019 著者講義の posterior mean](https://www.cs.cmu.edu/~epxing/Class/10708-19/notes/lecture-05/)
  の count+Dirichlet parameter の式を数式の照合に使う。この講義を近傍機構の祖先としない。
  α0 は proper Dirichlet prior ではなく、ここで宣言した経験頻度の端点である。

外部依存 literature_registry は上記の実取得資料・公式実装・Cup 原本・新独自仕様で既知 count
機構を照合する。原著者 digital code は取得しておらず、公式 sklearn を著者実装と呼ばない。
較正 classifier は別 method/spec/source/model と fit/calibration 人口が必要で、現時点で未提供。
既知機構の実装をその待ち条件にはしないという統合方針に従う。未接続 family の実理由と次条件を
repository manifest
`manifests/pwscup2026/zoo_work_execution_20261018/method_catalogs/L06-W02.json` に残す。
実理由は特定の較正アルゴリズム原仕様・原実装 revision・訓練済み model・許可された独立の
fit/calibration 人口 artifact が未提供・未取得であること。次の実行条件はそれらを実取得し、
fit/calibration の許可・分離・model 由来を宣言し、その設定固有の static/dynamic audit を
通すこと。頻度法を較正器に代用しない。

## 純粋 kernel

`marginal_probability(reference_values,class_values,alpha=...,unknown_policy='reject')` は
非空の可視 reference target を、事前 ontology の型付き class 順で数える。
`neighbor_probability(reference_features,reference_values,query_features,class_values,
neighbors=k,alpha=...,unknown_policy='reject')` は同じ計算を選択された k 行で行う。
本 kernel に query target、fit/confirmation truth、私有 source/person ID は渡さない。

class_values は事前の非空・重複なし list。L06 の typed_class_key を唯一の codec とし、
int/string/float は別、float ±0 は同一。bool/nonfinite/null を class にしない。
reference が ontology 外なら reject。unknown row を削除したり class を追加したりしない。
採点時の未知 truth は evaluator の unknown_class として別処理する。

各 class count n_j、M=Σn_j、J=class数に対し p_j=(n_j+α)/(M+Jα)。αは明示有限非負 scalar。
α>0 は対称 Dirichlet 型 count smoothing。非空 reference を要求し implicit prior fallback はない。
α0 と未観測 class は確率0のまま。α0 count(1,0) は(1,0)、α1 は(2/3,1/3)。
計算は整数/Fraction による有理数を最後に binary64 へ変換し、分母 overflow を避ける。
正の mass が binary64 の0へ潰れる場合は FloatingPointError で停止し clip や代替法を使わない。
返す raw probability に事後の再正規化をしない。

features は有限 numeric list の行列。同じ幅、reference target と同じ行数、1≤k≤reference rows。
query 行数0・feature幅0は pure array kernel で明示的に扱う。既存 TableSchema/AttributeTask
facade の nonempty K guard はそのまま残る。
距離は binary64 入力値を Fraction にして計算する正確な二乗 Euclidean 順。
同距離は encoded reference tuple、target type名/repr の順で k 行を選ぶ。
同じ feature/target の重複は同 class の寄与なので、その区切りの行順は確率に影響しない。
私有 donor ID を tie 解消のために公開しない。新 v2 は旧 cdist の浮動丸め/overflow と同一計算を
主張せず、旧経路は変更しない。

`point_from_probability` は確率 argmax の後、target type/repr 順で tie を解く。
class_order の先頭を暗黙 tie winner にしない。point から one-hot 確率を捏造しない。
新 v2 は L06 typed classes、旧 `_mode` は既存 Python 等値/type-repr 仕様で、それぞれ保存する。

## 明示 schema adapter と権限

`attribute.predict_attribute_probability_v2(release,background,query,schema,task,
params=...,query_ids=...,expected=...)` は categorical target 専用。
query は task.known_columns のみを持ち、hidden target/余計な列を拒否する。
ID は L06 opaque unique validator を再使用し row 数と一致させる。
expected は L06 categorical_probability の target/K/unit/domain/class_order/ontology_sha256/
output_scale=probability を持つ事前契約。最初に empty tagged batch でその metadata を検証し、
後で実 probability を同じ型に入れる。これは予測の代用や値補完ではない。

params は method、reference_role、alpha、neighbors、unknown_policy、ontology_provenance の正確な
fields を持つ。method は marginal_probability / neighbor_probability。
reference_role は background(B) / release(C)、neighbors は marginal の時 null、neighbor は正 k。
ontology_provenance は kind と source_sha256。kind は public_schema_metadata / development_B /
visible_C のみ。確認 truth から ontology を作る宣言を拒否する。入力 hash/権限は呼出側宣言であり
hash 自体が真正性・権限や完全 ontology を認証するわけではない。

reference target の未知 class、α、ontology/expected metadata を検査した後に計算する。
neighbor は可視 B だけで既存 SD/one-hot/unknown-bin encoder を fit する。
B の全可視 row を type/repr の固定順にしてから fit し、B の並替えによる丸め順差を固定する。
C/query で encoder を再 fit しない。非空 B を要求する。marginal は encoder を使わない。

返値は probability と point の別 AttributePredictionBatchV2、及び count/fit/source/ontology/
tie/setting provenance。raw B/C 入力の順序変更は provenance hash を変えるが、対応 query ID
ごとの probability/point は不変。query 並替えは ID と値を一緒に並べ、L06 align で比較する。
戻り metadata は detached。旧 point bank の戻り値、seed、schema、tie は変更しない。

## 評価と証拠の範囲

L06 canonical evaluator の raw AIA log loss を使う。既知 second class の p0 は
positive_infinity/value=null/zero_probability_for_truth。未知 truth は unknown_class。
Z04 dtype-epsilon clip と utility epsilon1e-15 は別 policy で、ここで混入しない。
新 methods は訓練済み calibration model を持たず calibration 成功を主張しない。
source-bound 設定別 static review 後に finite synthetic oracle / reference比較 / fresh wheel を検証する。
実 tournament、独立 population、性能優越、因果包含、臨床妥当性、DP の証拠は作らない。
