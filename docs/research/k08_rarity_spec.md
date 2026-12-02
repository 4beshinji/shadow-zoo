# K08 B-only rarity-state-v1

この仕様と初版 `methods/mia/rarity/adaptive.py` は Zoo-original estimator の原仕様／原実装である。
原票は `zoo_work_planning_20261018/themes/K.json` の K08-W01、統合単位は
WP-new_mia-13。特定論文の再現ではない。旧 `rare.column/equals`、既存 v1 の入口、
score、閾値、凍結成果物は変更しない。K08-W02 の null 変換・層別校正も実装しない。

## 入力と fit の所有

`fit_rarity(B, *, numeric_columns=(), category_blocks=(), k=1, smoothing=1.0, bins=4)`
は宣言した可視列だけを受け取る。列宣言は tuple、block は非空 tuple の tuple。
numeric 列は重複なし、numeric と categorical は交差させない。別 block 間で同じ列を
使うことは可能で、例えば単列頻度と結合頻度を別 channel とする。余分な列、欠損、
非有限数値、空 B を拒否する。numeric 列は明示した float conversion を使い、
bool と数値文字列も数値へ変換する。元の型付き値は B hash／位置照合に残す。C、membership、confirmation labels、source/person ID は
引数にない。k と bins は bool を除く正の native int、smoothing は有限の正値。
B の各行を leave-one-out probe に使うため、`1 <= k < len(B)` を要求する。
これはカテゴリのみの設定にも適用する。

B-fit の列順、行順、型付き可視値の JSON SHA-256 が background_hash。
DataFrame index は位置／人物の証明として使わず hash に含めない。
state は fit 専用 opaque frozen dataclass と immutable tuple に全データを所有し、
公開 constructor／dataclasses.replace は ValueError。通常の復元 API は提供せず、
呼出側 B や ndarray を
保持しない。`to_dict()` は detached JSON-compatible description、`digest` は全 state field の
SHA-256。全 payload の integrity_hash と B hash／定数を transform の数値処理前に検証し、
未初期化／変更 state は ValueError。反射操作を隔離する sandbox ではない。
設定変更には新 fit が必要。これは署名・データ権限・人物同一性の証明ではない。

## 数値 channel

B の numeric 列ごとに平均と population SD (`ddof=0`) を固定し、真の定数列だけ scale=1 とする。非定数列なのに SD が丸め0なら ValueError。
変換後の Euclidean 距離の k 番目（1-based）が `numeric_radius`。大きいほど B の局所支持が
薄いという記述量で、所属確率ではない。計算は NumPy と SciPy `cdist` を使用する。
極値で平均／SD／変換値／距離が非有限なら ValueError。
smoothing が float に表現できない整数なら ValueError。極大値で分母が overflow する場合、または極小値で確率が丸め0になる場合も
ValueError とし、真の確率0や半径0と報告しない。変換座標が異なるのに距離が丸め0の場合も ValueError。別距離への fallback はしない。
半径だけを出すため距離同点の donor index を選択・返却しない。

## 型付きカテゴリ／宣言 block channel

category/block 内の joint tuple を一単位として数える。文字列、bool、int、有限 float を
型名と値の token にし、True、1、1.0、"1" を混同しない。通常の pandas iterator が返す
native 値に加え、明示した NumPy str_/bool_/int32/int64/float32/float64 scalar を native 値へ
移す。任意 object、欠損、非有限値を文字列化して受理しない。

共通 `methods/common/research_kernels.py::combination_surprisal` を B の各 block へ個別に呼び、
typed-token joint counts を再利用する。複数 block の `__` 連結名が衝突しても個別呼出しの
最初の count 列だけを読むため別 block を混合しない。共通 helper の確率式は N+alpha*V だが、
本 kernel はその確率を再利用せず、unknown bucket を一つ予約する新しい式を使う。

B 全体で観測した vocabulary の大きさを V、query block の B count を c、alpha=smoothing とする。
通常 query の `block_i_probability = (c+alpha)/(N+alpha*(V+1))`。
未見 joint tuple は `alpha/(N+alpha*(V+1))` で、未見値ごとに vocabulary を拡張しない。
`block_i_surprisal = -log(probability)`。確率と surprisal の両方を返す。
各 block は独立 channel であり、numeric 半径や他 block の尺度と足し合わせない。

## 自己点除外

fit 時 B probe i は位置 i だけを除外する。numeric では対応距離を選択対象から外し、
カテゴリでは count と N を各一つ減らす。vocabulary V と unknown bucket は full B のまま。
probe 確率は `(c-1+alpha)/(N-1+alpha*(V+1))`。

`transform_rarity(q, state)` は通常 inclusive query。値が B と一致しても除外しない。
明示 `background_positions=[...]` は「同じ凍結 B の該当位置由来」という呼出側の宣言で、
query の全可視 typed row が当該位置と一致することを検証する。長さ、範囲、bool/float 位置、
不一致は拒否する。同値の別行を一括除去せず、source truth や人物名は参照しない。
同じ位置を反復 query することは可能で、各 query から一位置を除く。
値照合だけで人物の同一性が確認されたとは解釈しない。

## 固定 quantile と bin

各 score channel（radius と block surprisal）について、B leave-one-out probe の score を
`quantile(j/bins, method="inverted_cdf")`, j=1..bins-1 で区切る。
重複境界を統合し最大値と等しい境界を除く。`searchsorted(side="left")` により境界値と
等しい score は下側 bin に入る。等しい score を異なる bin に分けない。
state は requested_bins、各 channel の bin_edges、実 bin 数 actual_bins、B probe の bin_support
を記録する。空候補 bin は作らず、全同値 B probe は一 bin、支持 N。
query が B score 範囲外なら端の bin に入る。未知カテゴリも同じ固定辺境規則を使う。
query の行数、値、C、確認 label で境界／支持／state を再 fit しない。

## 手計算境界と検証 scope

B.x=[0,0,2,4] の平均は 1.5、SD=sqrt(2.75)。k=1 の B probe 半径は
[0,0,2/SD,2/SD]。requested_bins=4 または20でも実 bin は2、境界0、支持[2,2]。
query.x=2 は inclusive 半径0、位置2を宣言した時だけ半径2/SD。
B.c=[a,a,b,c], alpha=1 は V=3。通常 a は3/8、未見 z は1/8、
B probe a は2/7、b/c は1/7。alpha の数値そのものを確率とは呼ばない。
全同値 B の k 半径／block surprisal はそれぞれ一 bin になる。

数値 expected は scalar math/sorted-count oracle、bin rank は ceil(j*N/bins)-1 から独立計算する。
型、重複、定数列、単列／joint block、全同値、未見値、境界、過大 k、明示位置、
不正列、B mutation、detached state、禁止引数を copy／fresh installed wheel で検査する。
依存は project の固定 NumPy2.4.6 / pandas2.3.3 / SciPy1.17.1、Python3.11。
common helper／transitive imports と実行依存 artifact は source-bound review の対象。

この API は単独 kernel/state であり、generalization registry、feature-spec、MethodAudits の
approval record、calibration、learner へ自動接続しない。全実行設定の静的比較と必要な独立
数値監査を経て、別の接続単位が state/source/parameter hash を結ぶ。
旧 run の source hash を更新して再開せず旧 snapshot／wheel で再開する。
本単位の有限検査は実データでの希少性代表性、人物／独立人口支持、診断能力、MIA 性能、
群別 FPR や DP 保証を示さない。これらは未確認であり、許可された input/custody と
K08-W02/W03 の該当契約・確認手順が揃った時に別途評価する。
