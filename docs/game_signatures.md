# 包含game・単位と一次比較

A02-W01のZoo独自仕様。`study_contract.GameSignature`をgame意味型の正本とする。
新しい署名は`zoo-game-signature-v2`、これを含む主張封筒は`study-contract-v2`を明示する。
既存のstudy-contract-v1・runner v1・release-study-v1のfieldと意味は維持する。
v1の不足fieldは推測せず、新署名をv1封筒へ渡すと拒否する。

## 多重集合と介入

recordの多重集合をD、標的の全record集合をT、donorの全record集合をUとする。
背景集合Sに対してadd/removeはD⁺=S⊎T、D⁻=S、replace-oneはD⁺=S⊎T、D⁻=S⊎U。
⊎は重複度を保持する和で、personのTはその人の全対象recordを含む。
record単位なら|T|=|U|=1でreplace-oneの行数が同じになる。
person単位で|T|≠|U|なら人物数を同じにしても行数は変わるので、固定行数とは宣言しない。
観測的MIAは選択した集合での所属分類であり、対応した介入差を表さない。

全person介入の将来backendは、他人物の値・ID・重複度不変、本人集合の全変更、同じquery、
明示donor、背景とfit/sample乱数の結合を個別に検査する。未対応gameは実行前に停止し、
row置換へ読み替えない。現release-study-v1は単一record置換を保持し、personやadd/removeの
設定はfields/version guardで拒否する。

## 署名field

|field|意味|
|---|---|
|game_id|表示・参照ID。改名だけで独立した実験や別gameにはならない|
|split_unit / split_scope|交差を防ぐ単位と範囲。all_roles / within_role / within_fold|
|membership_unit / membership_inclusion|所属の単位とsingle_record / all_records。record以外は全record包含|
|score_aggregation_unit|一つのscore/lossの単位。v1のscore_unitから自動変換しない|
|independent_cluster_unit|推論で独立と仮定するclusterの宣言。未知はnullとunknown_reasonsの理由|
|privacy_unit|privacy隣接関係を検討する単位。形式保証を示すfieldではない|
|intervention / intervention_unit|observational_membership / replace_one / add_removeとその所属単位|
|cardinality_policy|fixed_records / fixed_membership_units / variable_records|
|count_visibility|public / hidden。件数signalを利用可能か|
|donor_law|donorの分布・条件・版。非適用も明示する|
|query_unit / query_columns|query対象の単位と順序付き可視列|
|aggregation / weighting / metric|集約式・重みpolicy・評価指標を別々に宣言|
|fpr_unit / target_fpr / fpr_policy|FPR分母の単位、[0,1]の目標、校正规則。目標は実測FPRや保証ではない|
|identity_scope / entity_namespace|ID同一性の宣言範囲とnamespace。実人物認証ではない|
|schema_version / unknown_reasons|版と未知項目の非空理由|

FPR非適用ならfpr_policy=fpr_unit=not_applicable、target_fpr=null。
適用する場合は分母単位と有限な目標を必須とする。AUROC、MAE、正答率の尺度は混合しない。
同点処理等を含む具体的校正规則をfpr_policyへ版付きで記す。実際の校正artifact・保証・
metricの数式は後続の個別契約と監査で確認し、この型から成立済みとしない。

`compare_game_signature`はgame_id以外の宣言の相違をfieldごとに返す。query順・集約・重み・
metric・FPR単位・target等が違えばcomparable=falseとなる。未知の独立clusterがあれば、
両方nullでも同じgameの全条件が確認できたとはせずunknown_fieldsに残す。
主張のquestion_id+estimandが同じ一次比較はこの判定を満たす必要がある。
別gameは別question_idにして関係をclaim_refsへ残す。名称だけの違いは比較を妨げない。
physical_person_verifiedをID検証や比較から生成しない。実人物・世帯の同一性はownerの
custody/crosswalk証拠と時点・収集範囲に依存する。全カタログと未確認理由を保持する。

## 四つの別gameの宣言例

|game_id|membership / inclusion|intervention|score単位|件数policy|metric / FPR|
|---|---|---|---|---|---|
|row-observational-mia|record / single_record|observational_membership|record|fixed_records|AUROC、record単位の校正も別宣言|
|row-replacement-aia|record / single_record|replace_one|record|fixed_records|MAE、FPR非適用|
|person-all-visits|person / all_records|replace_one|person|fixed_membership_units|MAE、FPR非適用|
|household-membership|household / all_records|observational_membership|household|variable_records|AUROC、household分母のFPR|

person/householdの実行backendがあるという宣言ではない。分割は別単位にでき、例えば人物を
所属・採点、世帯をall_roles分割、施設を独立clusterとする。階層・割当はM01-W02で追加するgroup_protocol.pyが担当し、本workでは実装していない。
施設を独立clusterとしただけで施設分割へ変更しない。

## 独立した手計算oracle

### 件数公開

|条件|Sの行数|T / Uの行数|D⁺ / D⁻の公開件数|件数だけをscoreにしたAUROC|
|---|---:|---|---|---:|
|add/remove record|2|1 / 非適用|3 / 2|1|
|replace-one record|2|1 / 1|3 / 3|1/2（全同点）|

member/nonmember各2観測ならscore=[3,3,2,2]と[3,3,3,3]、truth=[1,1,0,0]。
前者は4つの正負対を全て正しく順序付け、後者は4対が全て同点なので1/2となる。
これは件数signalの人工例であり、実データの性能やprivacy保証を示さない。

### 反復受診

S={s1,s2}、同じ人物pのT={p_visit1,p_visit2}とする。
D⁺は4行、全person除去のD⁻は2行。visit1だけ除去した3行の集合にはp_visit2が残るため、
全personを非memberにした対ではない。Uが2受診なら全person置換の両腕は4行、Uが1受診なら
4行対3行となる。人物数の固定とrecord数の固定を区別する。

### 一行groupと可変行数group

一行group g0/g1、score=[0.2,0.8]、truth=[0,1]ではmean/maxとも同じ配列と分母2を返す。
これは数値一致の条件で、group IDを実人物の証拠へ変換しない。
g0のscore=[0,0.4]、g1のscore=[0.8]ならmean=[0.2,0.8]、max=[0.4,0.8]、
record数3・group数2である。g0の2行が正答、g1が誤答なら等record accuracy=2/3、
等group accuracy=(1+0)/2=1/2。混合membership truthのgroupは単一labelへ集約せず拒否する。
期待値はこの有限表から固定し、production関数を使って再生成しない。
