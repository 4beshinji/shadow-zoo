# 包含対応AIAのPairSpec

L01-W01のZoo独自仕様。PairSpecの正本をこの文書に置き、
[aia_study_v2](aia_study_v2.md)はworkflow側の利用契約とする。
将来のwhole-person/donor条件や観測truth profileは明示subspecとしてここへ結び、
rowのn−1条件をwhole-personへそのまま適用しない。

## 対象P、donor Qと置換対

Pは対象record tを選ぶ母集団・抽出規則、Qはdonor dの分布・条件である。
採集corpus、source partition、選択position、対象時点とownerの由来を別に記録する。
v1は選択済みmemberのposition iをtarget、同じworldのcontrol position iをdonorにする。
これだけからP/Qの実人物代表性や無条件のiid性は認定しない。

row replace-oneでは、固定した他の多重集合S=D₋ᵢに対して
D⁺=S⊎{t}、D⁻=S⊎{d}、|D⁺|=|D⁻|=n、|S|=n−1とする。
Sの全値・source ID・順序対応と重複度が一致し、tとdは明示した別sourceである。
person介入ではTを対象人物の全recordとしてD⁺=D₀⊎Tとする。
removeはD⁻=D₀、同長donor exchangeはD⁻=D₀⊎Uかつ|T|=|U|である。
10受診の一行交換は9行を残し、全person除去は0行を残す。両者を同じgameにしない。
複数対象の一括除去を単一人物の効果へ帰属しない。

Q=random、known-matched、clinical条件付き、evaluator-secretは別の条件付きestimandを定める。
donorの条件、候補集合、抽出規則、乱数版と可視/秘密の別をPairSpecへ固定する。
Qの妥当性や別条件の結果はL04等の個別subspecと監査で確認し、ここでは実装済みとしない。

## 可視入力と秘密

背景Bと公開物C⁺/C⁻、公開schema・task・宣言済み可視metadata、query X_K=t[K]を
予測器の許可入力とする。Kは順序付き既知列で、queryの秘密target Yを含まない。
B/Cの合法なtarget列は利用でき、query行のYを隠すことと混同しない。
generator ownerは許可されたDでfitする。target/donor source ID、私有roster、query Y、
confirmation label、非可視family・人口情報は攻撃器へ渡さない。

B-only回答、B+C⁺回答、B+C⁻回答は同じquery・K・targetと明示metricで比較する。
query順、B、K、target、損失、同じ対のseed結合が違えば対応差として採点する前に拒否する。
B-onlyが両腕で同一になることは対の整合性controlであり、安全保証ではない。

## 乱数結合と対identity

fit/sampleの同じ乱数結合を宣言してC⁺/C⁻を作る。v1はfit seed=w.seed、
sample seed=w.seed+2、生成件数=base.release_countを両腕に使用する。
同seedでも異なる学習集合から同じCが出るという仮定は置かない。
release全体への干渉は効果の経路に含まれる。Cの一行だけがtの影響を受けるとは仮定せず、
合成行を特定個人へ帰属させない。これは公開処理の入力介入であり、医療処置等の臨床因果効果ではない。

`aia-pair-key-v2`は少なくとも次をbindする評価者専用の不変keyである。

- 新plan hash、world ID、game signatureの版/hash。
- target source ID、donor source IDまたは全entity集合のhash、P/Qの定義・抽出版。
- 固定した他のtraining recordの値・ordered source ID hashと、両腕の件数。
- Bの値・ordered source ID hash、Kの列順/hash、query値・順序/hash、target列。
- generator/attack settingと依存source、fit seed、sample seed、release件数。
- metric/lossと効用方向、target/donor/seed/人口を集約する事前weight policy。

ID本体・Yをattack payloadへ移さず、私有artifactとそのhashを評価者が保持する。
同名IDで異なる値、変更された他行、異B/K/query、異metric、異sourceへの再bindを拒否する。
keyの一致はID発行主体の真正性や人口の独立性の証明ではない。

## 差の符号と推定対象

個々のtargetに対して正答指標H∈{0,1}の差はΔhit=H⁺−H⁻∈{−1,0,1}。
小さい方がよい損失LではΔloss=L⁻−L⁺とし、正値が包含側の誤差改善を表す。
entity内平均や人口平均のhit差は[−1,1]の連続値を取り得る。
符号を都合よく反転せず、ゼロ・逆方向・donor依存も保存する。

固定S/B/Kと実現target/donor/乱数ωでの差は条件付き実現差である。
E_{t∼P,d∼Q,ω}[L⁻−L⁺]を主張する場合は、平均する分布・条件とweightを別途宣言する。
同target内のdonor/乱数反復→人口内のtarget平均→独立人口の平均という事前順序を記録し、
同人口のseed/releaseを独立人口の件数へ加えない。独立人口不足の区間はnullと理由を残す。

|量|固定した損失の例|値|
|---|---|---:|
|背景による予測との差 Δpred=L_B−L_{B+C⁺}|L_B=0.4、L_{B+C⁺}=0.3|0.1|
|包含対応差 Δincl=L_{B+C⁻}−L_{B+C⁺}|L_{B+C⁻}=0.5、L_{B+C⁺}=0.3|0.2|
|B-onlyの両腕差|同じB/K/queryでL_B=0.4|0|

Δpred、Δincl、MIA所属識別、加工判別、独立control上の下流utilityは異なる量である。
通常AIAの高正答率を包含効果へ変換せず、包含差ゼロも安全証明へ変換しない。

## 現sourceとの対応

release_study.runはwithout=member.copy()からposition iだけをcontrol.iloc[i]へ置換し、
source IDも対応control IDへ置換する。fit/sampleのseedは上記と一致する。
pair_predictionsはmember.iloc[[i]][K]だけをqueryに渡し、各腕でB+releaseをreferenceとする。
background_knnは同じBを使用する。採点用Yは予測seal後のpaired_aia集計で参照する。
generatorが合法なDのtarget列でfitする権限と、攻撃器へquery Yを渡さない境界を区別する。
既存v1はこの固定件数row置換の正しい実装として保持する。

この文書の完成はPairSpecのコード、平均効果の推定、全person backend、形式privacy、
臨床的妥当性や原著pipeline再現の認定ではない。新実装は完成bytesと全具体settingをこの独自spec・
該当する原著/原実装へ照合し、未解決の数値/backend/lifecycle/interfaceを動的監査してから接続する。

## 実装したrow PairSpec（L01-W02）

aia_pairing.PairSpecはaia-pair-v2の不変JSONを保持し、取得した辞書は独立copyとなる。
root fieldはschema_version/context/included/excluded/key。
contextはplan_sha256、world_id、population_id、generator_id、schema、attribute、game_signature、
sampling、generator_setting、attack_setting、source_contract_sha256、environment_sha256、
target_source_id、donor_source_id、fit_seed、sample_seed、release_countを持つ。

各armはrecords/source_ids、background/background_ids、query/query_ids、fit_seed/sample_seed/
release_countを持つ。row置換profileで同位置のt/dだけが異なり、他の値・ID・順序、B/K/queryが
一致することを、keyを比較する前に実dataから検査する。queryは対象recordのKと同順で、
query Yを含めない。source IDを可視列へ混入させた入力も拒否する。

key版はaia-pair-key-v2。contextのplan/world/人口/setting/source/環境/seed/countに加えて、
game・P/Q・schema・task・両腕D・他のS・B・K・query・target/donor値のhash、
重みと効用方向を持つ。make_pairで構成し、validate_pairで保存済みkeyと再計算値を照合する。
planはrow sourceを先に固定し、keyを持つrosterはそのplan hashへ別に結び付ける。
このhash順序によってplanとkeyの循環を避ける。

登録profileはrecord/replace_one、within_fold、score/query=record、aggregation=none、
MAE/errorである。具体的なworkflow・全予測barrier・source-bound audit・失敗/再開は
[aia_study v2](aia_study_v2.md)を参照する。whole-personと別donor lawのworkは引き続き保持し、
その実装・監査・入力条件が揃った時に別adapterとして接続する。
