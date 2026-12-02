# 群別 generator report v1（O08-W01）

この新規 opt-in API の原仕様は本書。論文の再現ではなく Zoo 独自の evaluator 用計測である。
明示 opt-in は呼出側が `shadow_zoo.generator_group_metrics.generator_group_report` を
import し、domains、D/B/control、S、固定 query と sealed outcomes をキーワード引数として
直接呼ぶ操作である。出力 `schema_version` は `generator-group-report-v1`。これは新しい名前の
evaluator report adapter で、既存 default dispatch に接続しない。
`generator_group_metrics.generator_group_report` は生成器を fit/sample せず、既存 report、
GeneratorLifecycle、legacy bank、v1 設定を変更しない。旧 report の不足欄は補完しない。
再計算時は本書・実装・入力・設定・outcome の hash と新 output を保存する。
実験の性能、臨床妥当性、人物の実在、DP を認定する機能ではない。

## 宣言と権限

`GroupPredicate.create` の正確な fields は `id, version, origin, authority_sha256, expression`。
origin は `public_taxonomy`、`development_B`、`evaluator_hidden_target`。
authority_sha256 は実際に保持する taxonomy 又は開発 B 仕様 artifact の hash を呼出側が指定する。
ハッシュの構文確認は発行者や権限の認証ではない。定義の canonical JSON hash も保存する。
expression は `{"column":"g","equals":"rare"}` 又は非空 `all_of` による equals の交差。
未知 operator/column、重複句、null/nonfinite、非宣言 origin を拒否する。
値の比較は JSON scalar の型を保持する（1、1.0、true は別の値）。
`predicate_mask(..., audience="attack")` と `FixedGroupQueries.prepare` の attack audience は
hidden target 群を拒否する。hidden target 群は evaluator が完全な原票で採点するときだけ計算する。
report 自体は private evaluator artifact であり attack 公開用 export ではない。

## 入力と固定 query

ordered domains の各列に `{"kind":"number","bounds":[low,high]}`（有限で幅が正）又は
`{"kind":"category","values":[...]}` を指定する。全行は正確にその列を持つ非 null 有限 JSON scalar。
D、B、control は `rows/source_ids`。同じ source ID は同じ値を持ち、三 role は source-disjoint。
これは宣言 ID の整合性であり現実の独立性の証明ではない。source 行は domain 合法、S は
不合法値も行削除せず legality の分母に残す。control にだけ任意の `donor_source_ids` を認める。
S には source/person ID を作らない。

生成前に `FixedGroupQueries.prepare(query, labels, predicates, columns)` を呼び、結果を保持する。
labels は int 0/1、query は source ID と原票を含む。report は query/mask を再検証し、
label=1 の行が D、label=0 の行が control と一致することを確認する。mask は S を一切参照しない。
query outcome は sealed な `mia_positive` と `aia_correct` の bool 列で渡す。閾値や prediction の
fit/selection はこの API の前段で固定する。utility は control 全行の `utility_correct` bool。
これは明示的な row accuracy であり AIA、MAE、他の utility と混ぜない。ID や outcome は返さず hash を返す。

## 四つの分母

1. D/B/control は群内 rows と distinct declared source ID 数を別々に返す。同値でも ID が違えば
   別 source。同じ ID の反復行は source 数を増やさない。control donor trace がある時だけ private
   donor source 数を別欄に記録し、無い時は null。S は generated_rows と unique_value_rows、
   群 present、全 S 行に対する群率を返す。S の source_unique_count は常に null。
2. 群率 pS と pcontrol、差 pS−pcontrol、群内 S 合法率、群内 S/control の列別 empirical value
   total variation を返す。TV は各観測値を atom とした 0.5Σ|pS(v)−pcontrol(v)|。
   連続量も exact value atom であり、平滑化した density 距離とは異なる。
3. 群内 S の各行について、群内 D/control のどれかへの exact value row 一致率と最小距離平均を
   別々に計測し D−control 差を返す。距離は列を等重みで平均し、数値列は
   min(1,|a−b|/(high−low))、category 又は型不適合は exact typed equality の 0/1。
   数値差は有理数で計算してから clip し、巨大な不合法 int と float の混合でも overflow させない。
   全行の型付き JSON 値が一致するときだけ exact match。両 reference の件数を併記する。
   差は明示 control contrast であり、不等 reference 予算や依存を消す不偏補正ではない。
4. 固定 Q の各群 member/nonmember 別の MIA positives と AIA correct を、固定 mask の支持で割る。
   独立 control utility accuracy は群内 control 行だけを分母にする。S 群欠落で Q 支持は変わらない。

各率は成功数・行支持・Wilson 95% reference interval・sufficiency を返す。
既定 min_support=20 は記述的な表示規則で、検出力保証ではない。支持 0 は rate/interval=null。
exact match は generated/reference のどちらかが空なら null。small support は区間を保持する。
Wilson は独立 Bernoulli を仮定した参考区間であり、重複行・同一 source・人口 cluster の依存を
補正した信頼区間ではない。差、TV、距離は記述統計で、区間はこの API では推定しない。
query 支持と control 支持も保持する。低 MIA TPR を DP 保証や utility に読み替えない。

## 一件置換 contrast

任意の replacement は `training, generated, mia_positive, aia_correct, utility_correct,
pair_id, fixed_context_sha256` を持つ。D は unique source 行、source 集合の削除/追加が各一件で、
共有 source 行は値が同一。B/control と交差せず、生成行予算 m を保つ。固定 context hash は
呼出側の保持 artifact（他条件・モデル設定・seed coupling 等）の宣言で、API はその内容を認証しない。
Q/labels/mask は元の game を保持し、除去標的を Q から落とさない。paired_report の D reference
は明示的に元 D を使う。replacement D は置換検証と pair hash に束縛する。
replacement−original の pS、control utility accuracy、member AIA correct、元 D exact match、
元 D nearest distance を返す。これは同じ固定 Q の paired release contrast であり、一般的な
包含効果、因果識別、DP の証明ではない。新しい training D に Q labels を付け替えない。

## 境界・運用

empty S、群 support0、train 群0、同値の別 source、全コピー、不合法 S、hidden target、交差群を
単体テストで確認する。生成有無は一つの release の bool、生成割合はその release の行率。
複数 release の出現頻度を推測しない。閾値校正、生成、cluster 区間、研究 batch は別作業。
元 prepare/membership_metrics の固定 rare mask 分母と整合するが既存の関数は呼出/変更しない。
入力や report は private として保存し、既存の公開経路へ自動接続しない。
