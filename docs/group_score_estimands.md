# Group v1のscore集約と長さの手計算参照

M02-W01は既存のZoo独自仕様を独立検証する作業である。原典は
`src/shadow_zoo/groups.py` の `membership_inputs`、
`src/shadow_zoo/runner.py` の `validate_config`、
`src/shadow_zoo/tabular.py` の `calibrate_threshold` / `membership_metrics`、
および実行計画 `docs/pwscup2026/plans/zoo_work_planning_20261018/M.md` の
M02-W01である。無関係な論文の再現とは扱わない。
新しいattack、method、adapter、集約settingは登録しない。

## 評価対象と入力の権限

ここでのMIA単位は宣言されたgroupであり、各groupが一つのscoreとlabelを持つ。
同じgroupの全行のmembership labelが一致することを前提にする。
宣言IDの同一性は実人物の同一性や独立性の証明ではない。
評価者は封印済み予測のrow scoreと非公開truthの `query_groups` / `labels` / `rare` を
整列して集約する。group IDをattackやgeneratorの可視tableへ追加しない。
この検証は合成した数値配列だけを使い、raw dataset、学習済みmodel、実queryを使わない。
fit/predictは実行せず、model fittingや実験での優劣も主張しない。

`shadow-zoo-mia-group-v1` のMIA設定は `aggregation=mean|max` と
`rare_aggregation=any|all` の四組である。いずれも同じ権限と単位を使うが、
各組を別の静的検証票とsource hashへ結び付ける。
`shadow-zoo-aia-group-v1` のAIAは既存のmean契約を維持する。
本作業のAIA検査はsum設定の拒否だけで、AIA lossの新規検証ではない。

## 手計算で区別する三つの量

n行のnative scoreをs_iとすると、meanはΣs_i/n、maxはmax_i s_iである。
この二つは入力scoreと同じ尺度を保つ。sum=Σs_iはテスト内だけの参照量であり、
現行APIへの接続はない。入力scoreの原点が変わるとsumの群間順位も変わり得る。

| 入力 | mean (A, B) | max (A, B) | 参照sum (A, B) |
| --- | --- | --- | --- |
| A=[.6], B=[.4,.4,.4] | (.6, .4): A>B | (.6, .4): A>B | (.6, 1.2): A<B |
| A=[.5,.5], B=[0,.8] | (.5, .4): A>B | (.5, .8): A<B | (1.0, .8): A>B |

全行に定数cを加えるとmean/maxはc、参照sumはn*cだけ増える。
同じgroupの全行を同じ回数複製するとmean/maxは変わらない。
これは全行の複製についての性質であり、特定の行だけを複製する操作についての主張ではない。
参照sumは行を複製した回数に比例して増える。
テストの参照sumは `Fraction` による手計算で、productionにsum実装を追加しない。

## 同点、空群、fallback

集約後の同点は同じ数値のまま返し、入力groupの最初の出現順を保つ。
同点解消のためのjitterや乱数は加えない。現行metricsのAUROCは同点を含み、
全同点のmember/nonmember二群の例では.5である。
calibrationのquantileは `method="higher"`、陽性判定は `score > threshold` なので、
閾値と等しいscoreは陰性である。
rareは同じgroupのrow flagにanyまたはallを適用し、集約scoreの式には加えない。

IDが一度も現れない空groupを作るAPIはない。空queryは三つの空配列を返し、
架空のgroup scoreや0を補わない。空calibration scoreは拒否する。
score/truthの長さ不一致と一群内の混在membership labelは既存仕様で拒否する。
この独立検証はNaN、無限大、非数値入力に新たな許容契約を与えない。
既存helperをconfig検証の代わりに使わない。
特にsumの拒否は公開入口 `runner.validate_config` でMIA/AIA v1の両方を確認する。
helper単独へ不正設定を渡した時の挙動をsumの対応と解釈しない。

## 長さによるmax陽性確率の参照モデル

各行が独立同分布のBernoulli(p)であるという仮定のもとでは、
maxが1となる確率はP(max_i X_i=1)=1-(1-p)^nである。
p=.1の場合、n=1は.1、n=10は1-.9^10=.6513215599となる。
これは全行が0である確率の補集合から得る独立行モデルの閉形式である。
実人物内の行は相関し得るため、この確率式を実人物や世帯のデータへ一般化しない。
実験結果、真の包含効果、または公式scoreの証拠でもない。

将来sumや長さ調整を接続する場合は、mean/maxと異なる推定対象として
別setting ID、score尺度、長さの扱い、fitでの選択、非member群での校正を明示し、
未使用の確認scopeを固定する。新たな実装bytesに原典とsource hashを対応させ、
必要な数値・interface・権限検証を終えてからその接続を実行する。
既存settingを自動変換したり、既存の監査認定を流用したりしない。

## 検証の範囲

`tests/test_group_score_oracles.py` は上表の手計算順位、定数移動、全行複製、
四つのMIA集約/rare設定、同点、空query、v1のsum拒否、独立Bernoulliの閉形式を検査する。
source、helper、既存test、仕様、依存lockと新しい検証bytesのhashはM02-W01の記録へ保存する。
既存production実装は変更せず、過去のrunや監査を再承認しない。
