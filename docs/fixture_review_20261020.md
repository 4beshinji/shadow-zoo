# 有限 fixture の現行ソース再監査 — 2026-10-20

## 対象と原仕様

切り出し前から存在する O03 カテゴリ shuffle、T06 seed replay、G07 density mutation の
有限 fixture に対する新しい実行バッチです。旧 hash と旧実行結果は歴史資料として保持し、
今回の結果へ読み替えません。実装本体を変更せず、現行 source と v2 接続条件に対して
テスト側の実行宣言を再作成します。hash 検査、入力役割、parameter、tie、期待値を外しません。

O03 の元仕様・原典・版/hash・入力・前処理・各式・尺度・fallback は
[category_shuffle_study.md](category_shuffle_study.md) の原典対応表と固定設定です。
`tabular.py`、`preprocessing.py`、`methods/aia/tabular/point.py` はその旧監査と byte 一致します。
DOMIAS/Gen-LRA の推定器 adapter を原著 pipeline の再現へ変更する主張は行いません。
今回変わった依存 source の旧 bytes を回収し、以下の追加だけであることを比較しました。

| source | 旧 SHA256 | 現行 SHA256 | 実際の差分 |
|---|---|---|---|
| `input_contracts.py` | `251a3887d58fa7ba16c9d5922836b631bfdbb29933c551878d90a78baf111f8f` | `7029f15f2a00c097ed7e9cc7ba167748520c1488fab5fee008ad8bd5694afcbd` | 既存 symbol の AST は全て同一。export 診断専用 `SafeModelExportError` を末尾へ追加。 |
| `contracts.py` | `6bf3ec78ff275c22bc14abe9ddb5d3f00796e7cc9742165108b7c12f118fe2da` | `7534215476d667fb2bc023683d26f7b13111bf8d1a3997e4d770797350d2e805` | 既存 symbol の AST は全て同一。`ArtifactRef` value 契約だけを末尾へ追加。 |
| `methods/configured.py` | `f4b58b6ccb3fda70ab5220d70a460a05c5b6e8999682ba306984472154becae8` | `2baa29e1301c106447d3b7b1caae0dc9d3c05ad5aac488313e3b97d47e30a5bd` | setting v2、task/profile/preprocessing/backend/runtime closure の宣言、defensive copy、backend scope。`_generate` の AST は同一。MIA/AIA 予測本体の追加は入力 params の deepcopy。 |

`generate_context` は事前 prepare の後、`_generate_context` を scoped backend 内で呼びます。
旧 loop 内の RNG seed、`_generate` の計算、出力順序、label と seed の役割は保持します。
seed fixture を旧 v1 admission のまま現行 v2 と同一視せず、現行 `setting_contract` と
v2 review を各設定に bind します。clinical 出力の数値認証を追加しません。

## 全具体設定と source の固定

O03 は元仕様の schema `(x,y,c,d)`、5 CASES、seed 17/29、4 STAGES と、
3 TASKS、k=1/2、原テストの replacement 有無の該当直積です。
可視入力、B-only 前処理、native 尺度、stable tie、fallback は元仕様と同じです。
検査対象 source の旧 map は `HISTORICAL_SOURCES`、今回の map は `SOURCES` として固定します。

T06 の原仕様はこのプロジェクト自身の `SEED_REVIEW_SPEC`、`SETTINGS/EXTRA`、
`MEMBER/BACKGROUND/SCHEMA` と各テストの seed 宣言です。7 generator と追加 rounding、
label/order/addition、seed 81/82、共有 bank と個別 RNG の相違を同じ期待値で検査します。
旧 source map は `HISTORICAL_SOURCE_HASHES` に残します。新 review の原典を
無関係な paper や boundary fixture の仕様へ置き換えません。

G07 の原仕様は本プロジェクトの `NEGATIVE_REVIEW_SPEC`、`Case/_cases/_PATCHES` と
[標準ライブラリ scalar oracle](../tests/oracles/density_scalar.py) です。
scalar oracle SHA256 は `2921789f50efc3cd785483b9f1cd81669f207871a31a4284d36992ca568230c8`。
全 Case の配列・bandwidth・k・operation・control・rank 条件を保持します。
4 mutation は temporary package にだけ適用する、明示された不正計算の負例です。
変更 snippet/count と各生成物の hash を実行前に固定し、旧値は `_HISTORICAL_BASE_PINS` と
`_HISTORICAL_MUTANT_PINS` に残します。gaussian/local kernel と `tabular.py` 自体の
baseline bytes は変わりません。query_fit で変わる configured.py の新固定 hash は
`680d08396ab22ada10013fbbac704db07131a6adaea721b5818acb7b48c81cbc` です。
v2 review はこの有限な意図的負例の接続だけを記述し、production 接続や論文忠実性の
承認へ流用しません。stale runtime source を拒否する追加検査もそのまま実行します。

## F04・J04・J10 の接続メタデータ

F04 cross resume は元の人工入力・identity/distance・割込境界・不変 artifact 検査を保持し、
手書き contract を現行 v2 の task/preprocessing/backend/seed フィールドへ更新します。
contract の期待値は production の setting constructor から作らず、独立した literal を使います。
ハッシュの JSON default spacing も元 API と同じです。J04 covariance と J10 formula は
元の scalar oracle、literal arrays、floor、fallback bandwidth、singular/refusal 条件を保持し、
接続票だけを v2 にします。covariance kernel は回収した旧レビュー source と byte 一致しました。
T06 の旧 unaudited public clinical call の期待は破棄し、現行 API が dispatch 前に拒否することを
検査します。配置 label は現行 v2 の clinical setting identity からも除外されます。

`fixture_v2_review.py` は有限なテスト接続票を作る scaffolding です。原典はそれぞれの
テスト自身の独自仕様であり、無関係な paper を参照しません。全 package Python source の
固定 digest を先に照合し、変更 source をその場で自動承認しません。
今回の package source closure digest は `de658cb38b221f828e91712c7bfd788936e110e71f0b6e01c6c4ab446dec6e2b` です。
release_audit.py の唯一の変更は、現行 learning.py の観測 hash を記した bibliographic JSON の
新しい exact document hash です。文献の primary bytes 未取得・方式接続未承認の状態は保持します。
元のファイル来歴・raw 実行結果を変更しません。

## 旧 fixture の整理と現行試験環境

所有者は 2026-10-20 に、旧監査 hash・旧テスト・メタデータの不整合は必要に応じて
破棄してよいと指定しました。runtime_manifest の過去関数 AST 完全一致テストは削除し、
現行 API の動作・破損拒否・独立 runtime 検証を維持します。runtime fixture は未宣言 pyc を
生成しない環境で読み込み、明示的な cached-bytecode 拒否条件は変更しません。
spawn に渡していた test module の worker は installed wheel 環境から import できないため、
import 可能な公開 `study_seeds.derive_seed` を worker に渡し、同じ順序・分割・worker 数の
数値比較を維持します。production RNG 計算を変更しません。

ownership/input-demand 表は metadata-only の現行 source hash と実際の preparation callback
だけを更新し、既存の未監査状態・次条件・原典区分を保持します。入力や hash の検査を
弱めて pass させる変更はありません。

## source 固定と動的確認

全具体値・source map・原仕様は次の source bytes に bind します。

- `tests/fixture_v2_review.py`: `80e0066dc96229a25b829abcc66828b4542ccb1fe98518b694f04b3cd6e1d29e`
- `tests/test_category_shuffle_invariants.py`: `699df38d6b752672000c0f0d3d92dae64d57bfedd71efd967e57b59b66aca4bf`
- `tests/test_seed_profile_compatibility.py`: `d550d8e7f1738b7fcdaa1b7299d9e391bbc7a4c66b1968dee07d74de91188201`
- `tests/test_density_oracle_mutations.py`: `6b0e150a4722f0fe2f79b89cac50d17c8f5a0a2a95a55ac119cf166903cb1ad3`
- `tests/test_cross_resume.py`: `a1353af9e3a87e3277a3a54144b061bc5c9a7ad9372d13ab8bcdc21ad4f596ff`
- `tests/test_density_covariance_oracle.py`: `70bbaca6ac9deaba5758eeb7169bbc062817c054cd72da7a2fbcf8e6f237821c`
- `tests/test_density_formula_oracle.py`: `5e4d0d3af048db3c5903f004143469d9198be9a919cc37727454e28208938b08`

ソース版と installed wheel 版で現行 fixture を再実行し、検証記録へ結果を追記します。
実人口や公式 score、独立な実験性能の主張には使いません。

## 動的確認結果

2026-10-20、ソース版・installed wheel 版の全件確認はそれぞれ 8,056 成功・3 skip・0 失敗。
上記の更新 fixture を含め、全収集 node の最終結果を照合しました。
詳細は [単独実験・全体テストの記録](standalone_verification_20261020.md)を参照してください。
