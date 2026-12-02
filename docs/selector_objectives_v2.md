# Selectorの目的・人口重み・score scale

AC03-W01 の独自decision specである。現在の `visible_selector/1` と `selection_world_auc` を保持し、低FPR教師、人口平均による回帰、selection側のtail変換を別の将来契約として記録する。この文書はadapterの実装・登録・実行を行わない。既存の [generalization契約](generalization.md) とruntimeは読み取り専用である。元targetへの対応本文をこの新文書に保存し、元要件を省略しない。

原票 `themes/AC.json` のAC03-W01はhard dependencyなし、calibration_policyは非blocking調整参照である。WP-search_objectives-02のS04-W01（utility同等性・非劣性）とはestimandを共有しない。AC03-W02の選択metadata、AC03-W03の新kernel、AC05-W02の予算契約は別workであり、本書から実装済みとしない。current_deltaに本workの要件変更はない。

## 現在のAUROC selector

`learning.fit_selector` はselection world eごとに、可視descriptor d[e]と各基礎score列jの教師

`u[e,j] = AUROC(selection membership labels[e], features[e][:,j])`

を作る。二値AUROCの説明用式は、member scoreとnonmember scoreの全対に対する `1[s+ > s-] + (1/2)1[s+ = s-]` の平均で、分母は `n_member × n_nonmember`。これは指定FPRでのTPRでもpartial AUROCでもない。現コードは `roc_auc_score` に `max_fpr` を渡していない。

世界を1回帰rowとし、descriptorを全selection world間のmeanとpopulation SD（ddof0）で標準化する。scale0は1へ置く。`Ridge(alpha=regularization)` の多出力回帰を、sample_weightを渡さずfitする。libraryの目的は二乗誤差の**和**とL2罰則である。現在はworld等重みであり、同じ人口のrelease worldを増やすと、その人口の学習上の重みも増える。

modelはmean/scale/coefficient/intercept/training_worlds/seed/tie_rule/objectiveを保存する。seedは保存するが、Ridgeのrandom_stateへ渡していない。fit_intercept=True（interceptはL2罰則外）、solver=autoなどのlibrary既定値を使用する。CPU dense経路のsolver選択とfallbackは固定library sourceの比較対象であり、この文書は実際のsolver実行を検証しない。低水準fitにはfeature名や人口IDの意味を保証する契約はなく、現在のrunnerが固定する列順・source/config/環境と単体model再利用を同一視しない。

predictはdescriptorからutility vectorを計算し、argmaxの**先頭**列を全queryに一括適用する。queryごとに方法を選ばず、scoreの平均にもならない。予測utilityを[0,1]へclipする処理はない。返すのは選択したfeatureのnative score列であり、AUROC値や予測utilityをmembership scoreに変換したものではない。

`generalization.fit_attacks` はsingle/multi-world learnerへfit role、learned_selectorへselection roleを渡す。`PERMISSION` はfit=membership、selection=membership、calibration=nonmembership、confirmation=[]。predict callableの引数はmodel/features/descriptorで、world/family/population/source IDや確認truthは渡さない。可視descriptorはrelease/Bを使うbackground自己probeのscore平均・SDであり、確認queryのtruthから作らない。

現行の `paired_summary` が確認reportで人口内release平均を取ることは、上の学習world重みを人口等重みへ変える機能ではない。人口ラベルをclusterとして集計するコードも、実人口の独立性を取得した証拠とは別である。

## 将来contractの名前と分母

既存metric metadataの `selector.selection_world_auroc` と `describe_selector_objective` は、現目的の名前を説明するinterfaceである。新目的をその名前へ上書きしない。下記IDは文書上の比較契約IDで、登録済みadapter名ではない。

- 現在の観察対象は `observed.selection_world_auc.native.v1`。
- 将来案は `proposed.{objective}.{weighting}.{scale}.v2`。
- objectiveは `selection_world_auroc` / `selection_utility_tpr`。
- weightingは `world_equal` / `population_mean_regression`。
- scaleは `native` / `selection_nonmember_tail`。

開設する比較では組合せごとに別ID・params/source hashを持たせる。ここで8組合せを文書化することは研究catalogの保持数制限ではない。新mechanismを既存案の失敗待ちにしない。固定するのは開いたbatchの入力・仮説・比較規約である。

| 目的 | 教師 | 教師の閾値source | 必要な支持分母 |
| --- | --- | --- | --- |
| current AUROC / proposed AUROC | worldごとのAUROC vector | 閾値なし。二値所属labelの許可selection source。 | 各worldのmember/nonmember数と全対数、unique records、world数、人口数。 |
| proposed TPR | 独立utility-evaluation memberでの `TP/n_member` vector | selection内部utility-calibrationのnonmemberだけで、方式別higher分位点。 | 校正nonmember延べ数/unique数、評価member/nonmember数、TP/FP、world数、人口数、subrole交差検査。 |

TPR目的は通常の最終arm校正を代替しない。教師を作るための方式別閾値と、predict後の通常calibration roleで作るarm別閾値を別artifact・別名前にする。低FPR目的を名乗る新adapterは、後述のsource分割・支持停止を持つ新opt-in契約を要する。既存PERMISSIONへsubroleを暗黙追加しない。

## selection内部subroleと権限

| Field / stage | 元roleと新subrole | 可視性・用途 |
| --- | --- | --- |
| objective_id / weighting / scale、target_fpr、raw ridge alpha / 正規化λ規約 | 事前登録する設計control、評価者保持 | method/utility結果・確認truthから選び直さず、開設batchの設定hash/登録時点/保持者を固定する。既存v1へ新fieldを注入しない。 |
| 最小支持・precision・FPR達成受入policy、method/descriptor schema/方向/順序 | 事前登録する設計control、評価者保持 | 支持不足/逸脱の扱いも開設前に固定。source/params/登録policy hashをfit state・予測/校正sealの来歴へ対応させ、確認から補完しない。 |
| release、B、method score、descriptor、ordered feature schema | 許可された可視tablesから作るfeatures | fit/predictの許可入力。IDを特徴へ足さない。method/version/方向/単位/列順/sourceを保存する。 |
| AUROC label/utility | selection membership | 現v1はfeatures/descriptor/labelsをfitへ渡す。新案では評価者が教師vectorを確定して別契約へ渡す。 |
| tail anchor score | selection.transform_fit のnonmember | tail案だけに必要。方式別変換のfitに使い、教師評価queryや確認labelを使わない。native案にdummy anchorを補わない。 |
| utility threshold | selection.utility_calibration のnonmember | higher quantile専用。labelは非所属という許可だけ。TPRを同じrecordで評価しない。 |
| utility TPR/FPR | selection.utility_evaluation のmember/nonmember | 別sourceでTP/FPと分母を得る。memberがTPR教師、nonmemberは達成FPRと支持診断。 |
| population/source lineage、world→population対応 | 評価者専用sidecar | 分割・重み・支持の算出だけ。attacker predictへ渡さない。hashや別名IDも追加権限にならない。 |
| mean/scale、teacher utility、変換anchor model、回帰係数 | selection由来の私有fit state | 学習source/設定/完全性hashを保持。公開release-only artifactへ元label/ID/anchor recordsを混入しない。 |
| final arm threshold | 通常calibration nonmember | 全予測seal後、固定selector/固定transformの出力で作る。teacher utility閾値を流用しない。 |
| confirmation labels、rare truth、family/population identity | evaluatorのみ | 学習教師・変換・重み・目的選択には使用不可。予測/校正sealとopening後の評価だけ。 |

TPR案のutility-calibrationとutility-evaluationはsource非重複である。tail案を併用する場合、transform_fitも両方から非重複にする。確認・通常calibration・fit role等へのsource流出入も検査し、同じ人物を別IDにしただけで独立と認定しない。同じqueryを複数methodで評価する対応比較と、subrole間で同じsourceを使う漏洩は区別する。method間は同じ評価query/label・分母を共有する。

native/tail両案のdescriptorは、同じnative method順のB自己probe平均・SDを用いて固定する。tailはscore/教師側の変換であり、descriptorを別の変換後統計へ暗黙変更しない。別descriptor案は別契約にする。

新fit入力は、許可descriptor、確定utility vector、必要な重み/標準化規約、ordered method schemaという数値/契約だけへ写す。集約や重みの算出に使った人口IDやsource IDは評価者が保持し、predictはmodel、可視features、descriptorだけを受ける。母集団名を特徴にするroutingはこの案に含まない。

## TPR教師と支持不足

方式jのutility-calibration nonmember scoresを昇順 `s_(0)..s_(n-1)`、事前targetをαとする。`0<α<1`、`n>0` に対し、higher indexは `ceil((n-1)(1-α))`。教師閾値 `τ[e,j]` をそのscoreとし、別utility-evaluationで `s>τ` をpositiveとする。tieはnegative。`u[e,j]=TP[e,j]/n_member[e]` とし、`FP/n_nonmember` も別保存する。

これは経験的な指定FPR付近の教師であり、未知人口のFPR上限、低FPR精度、母TPRを保証しない。`max_fpr`付きpartial AUROCとも別である。値の少ない校正やtieでは経験FPR0になり得る。0件は保証ではなく、有限支持を付けた観測値として扱う。

必要な最小校正nonmember、評価member/nonmember、unique records、人口数、区間/精度の登録値は、実際のstudyで事前指定する。この文書には実人口・検出力・精度の根拠がないため数値を捏造しない。未登録はneeds_evidence、未達はinsufficient_support、subrole交差はinput_incompatibleとして、teacher/model artifactを確定せずfitを止める。単一class AUROC、非有限score、空anchor、method順不一致も理由付き停止にする。confirmationや他roleから行を補充しない。

達成FPRが事前受入範囲を外れた場合の扱いも結果を見る前に登録する。観測後に都合のよいworldやmethodを除外しない。失敗・零・逆向き・支持不足の人口を可視のまま残し、定義できない教師を0として回帰へ入れない。

## 世界等重みと人口平均回帰

`world_equal` は各world descriptor d[w]とutility u[w,j]を1rowとして、現v1と同じworld単位の標準化・回帰を行う。表示する平均utilityの分母はW、各人口の学習重みはW[p]/W。同人口からの追加releaseは独立人口数を増やさない。

`population_mean_regression` は別設定として定義する。評価者が人口p内のworldを等重み平均し、`bar_d[p]=sum_w_in_p d[w]/W[p]` と `bar_u[p,j]=sum_w_in_p u[w,j]/W[p]` を作る。各人口を1row、分母Pの等重みとし、平均descriptorを人口row間で標準化して、平均utilityに多出力ridgeを当てる。人口IDはfitのグループ化前に評価者側で落とす。

この人口平均rowの回帰は、個々のworld rowへ `1/W[p]` のsample_weightを与える回帰と同一ではない。後者を試すなら別契約ID・別estimandを登録する。人口平均descriptorで学習した写像をrelease descriptorへpredictする移送も設計上の仮説であり、予測改善を仮定しない。world間の同じ人口の定義・取得来歴・不足worldの扱いを先に固定する。

両設定のlibrary二乗損失はrowごとの**和**である。報告MSEの分母W/PとRidgeのraw alphaを混同しない。平均損失に対する正則化λを合わせるなら、row数Nに応じて `alpha=N×λ` と対応させるか、raw alphaを比較条件として固定し、実効罰則の違いを記録する。今のalphaを暗黙変更しない。各world内のTPRはmember分母、AUROCはmember×nonmember分母であり、全queryを人口横断poolした教師に置換しない。

## native scaleと固定tail変換

native案は選択列をそのまま返す。異methodの距離差・log ratio等の単位が違うことを保存し、確認側で列が変わっても再標準化しない。

tail案の一つの独自比較規約として、方式別selection.transform_fit nonmember anchor a[1..N]から、

`T_j(s) = (count(a<s) + (1/2)count(a=s) + 1/2)/(N+1)`

を固定する。方向は高いほどmembership側、同値はmid-count、平滑化定数は1/2。anchorの上/下ではそれぞれ `(N+1/2)/(N+1)` と `(1/2)/(N+1)`。これは有限anchorに基づく単調非減少の位置変換であって、確率校正やp値の保証ではない。有限stepのため新しいtieが生じ、AUROCも常に厳密保存とは限らない。tail案の教師はその固定変換後のscoreから定義し、native教師を流用しない。

tailモデルはmethod名・版・score方向/単位・preprocessing/source hash、anchor source hash、N、同点・範囲外規則を保存する。学習に使った私有anchorの保持/codecは将来別監査を要する。query集合内midrankや確認queryの分布でfitする変換ではない。methodごとの固定Tをfeaturesに適用し、release単位で選択した列の変換値を返す。raw native値と変換の有無は別metadataで追跡する。

通常calibrationは、固定modelと固定Tから全arm予測を作った後に最終arm閾値を決める。`family_unknown_transfer` は各armについて校正nonmemberをpoolしたglobal閾値を全確認worldへ適用する。family-knownの研究監査は別protocolである。選んだmethodごとの確認family routingや確認時のT再fitを追加しない。native/tailの採否・α・人口重み・目的IDは確認を読む前に固定し、同じconfirmationで目的/scaleを選び直さない。

## 実行前に固定する手計算例

以下は独自specの有限配列例で、学習済みselectorや実人口の結果ではない。method順はA,B、score高値をmember方向、α=1/10。higher分位点とstrict >を使う。校正と評価のIDは別で、値が同じでもrecordの再利用ではない。

| 例 | 固定入力 | 手計算期待値 |
| --- | --- | --- |
| ROC交差 | A: 校正NMは0が9件と5が1件、評価NM=[0,0,0,5]、評価M=[1,2,3,4]。B: 校正NM=1が10件、評価NM=[1,1,1,1]、評価M=[0,0,10,10]。 | AUROC A=3/4、B=1/2。閾値A=5、B=1。評価TPR A=0、B=1/2、FPR双方0。AUROC教師はA、TPR教師はBが上。教師順位の例でありRidgeの実選択結果ではない。 |
| 全同点 | 校正NM=1が10件、評価M/NM各[1,1]。予測utilityもA,B同値と仮定。 | AUROC=1/2、閾値1、strict >のTPR/FPRは0。utility margin0、先頭A。 |
| native offset | AのNM/M=10/11、B=0/1。最終校正worldではA、確認worldではBを選ぶと事前に指定。 | 両AUROC1でも、校正NM10が10件のarm閾値10をBに適用すると確認TPR0、FPR0。確認labelで閾値を修正しない。 |
| tail offset | selection anchor A=10が10件、B=0が10件。外側校正NM=Aの10、確認BのNM/M=0/1。 | T_A(10)=T_B(0)=1/2、T_A(11)=T_B(1)=21/22、anchor未満=1/22。変換後の固定arm閾値1/2でTPR1/FPR0。この位置shift例の一致を未知familyでの改善に一般化しない。 |
| 人口重み | pに3world、qに1world。A utilityはpで1,1,1、qで0。Bはpで1/2,1/2,1/2、qで1。descriptorはpで0,1,2、qで9。 | world平均A=3/4,B=5/8、人口平均A=1/2,B=3/4。world descriptor平均3、人口平均descriptor5。分母4world/2人口で教師集計順位が逆転する。回帰fitは行わない。 |
| 支持未登録/欠落 | utility-calibration NM0、評価M4、必要最小支持未登録。 | needs_evidenceでfitなし、確認から補充しない。 |
| subrole交差 | transform_fit={n0,n1}、utility_calibration={n2,n3}、utility_evaluation={n3,p0}。 | n3交差でinput_incompatible、fitなし。 |
| 確認label反転 | selection教師・anchor・目的IDを固定し、確認labelsだけ[0,1,0,1]→[1,0,1,0]へ変更。 | 許可入力への射影で、教師・変換model・目的IDは同一。変わり得るのはowner側の確認metric。実selectorの非干渉実行を行った証拠ではない。 |

## 起源・source binding・次の実験条件

これはZoo独自のcontroller目的specである。現fit/predictの原実装は `learning.py`、呼出しと許可は `generalization.py`、higher/strict >は `tabular.py`、目的名metadataは `metric_definitions.py` を起源として識別する。scikit-learnのRidgeとROC実装、NumPy higher分位点はlibrary原sourceとして比較する。無関係な論文をこの選択機構の原著に割り当てない。

現在捕捉した主要bytesは次の通り。原計画/scanの旧hashをこのepochへ付け替えない。

| source | SHA-256 | 静的に読んだ内容 |
| --- | --- | --- |
| learning.py | ac2c09890dd88a1a2c5db458066805db3705eb88e9e6bfd8909d634443dd5735 | visible_features、fit_selector、predict_selector、registry |
| generalization.py | a6cc2d80cd837f35742cf19bd72972ddb85b8b95664c64ad79d31e99418e876d | PERMISSION、fit_attacks、predict、calibrate、paired_summary、score |
| tabular.py | 6e3afcb2caca867d6efa90a979d426d031b5785b3e22b06b555b96283beab33a | calibrate_threshold、membership_metrics |
| sklearn/linear_model/_ridge.py | 09c1cfaca28c124982d52ee4258f9022de3f24fda9922f3ae41cc834d63ede31 | Ridge objective/defaults、fit、solver dispatch |
| sklearn/metrics/_ranking.py | 60ea6743a3be0c979aa3e4441b38593141f0de5e9011c1722af754cf41a6bed5 | roc_auc_score、binary ROC/AUC、partial-AUCとの区別 |

Python3.11.11、NumPy2.4.6、scikit-learn1.9.0、SciPy1.17.1のlockと実source bytesをprivate reviewへ固定する。この文書ではlibraryをimportせず、solver・学習・selector predictを実行しない。手例はstdlib Fraction/metadataだけで検証する。library backendの数値忠実性やserialization/lifecycleの承認にはならない。

将来の実装・比較では、実人口/取得来歴・subrole source非重複・許可label予算、ordered feature/descriptorの意味、全比較ID/params/λの規約、支持停止、target FPRと校正policy、raw/変換score、選択列・utility・margin、fit/sample回数・延べ/unique label・CPU費用、独立確認を先に登録する。必要な新kernelはmethods所有とし、v1 facade/通常設定を保持する。全settingとsolver/変換helperまでsource-bound reviewし、静的に残る数値・backend・乱数・codec・lifecycle・interfaceを動的監査してから、新しいopt-in adapterへ接続する。

実験の次条件は上記のデータ・権限・支持/精度登録と実装/監査がそろうことである。現在は独立selection内部支持と変換の移送効果が未取得であり、採用・低FPR改善・未知人口一般化を主張しない。情報予算がAUROC目的より増える場合を計上し、同じ計算量やlabel量と偽らない。零・逆向き・FPR逸脱・支持不足も残す。

旧source/環境/lock/checkpoint/receipt/model/予測は変更せず、旧runは固定source環境で再現する。新artifactはplan/seal/sourceの親hashを持つ別出力とする。新しい目的や変換情報を旧modelへ推測補完せず、既存prepare/resumeのsource/config/environment拒否を弱めない。
