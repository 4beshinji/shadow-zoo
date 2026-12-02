# 階層paired区間の仕様（M09-W01）

本書はZoo独自の `shadow-zoo-group-uncertainty-v2` 仕様を定める決定記録である。
M09-W01時点では計算adapter・runner接続は実装せず、文書と有限treeの算術を検証する。
M09-W02でこの仕様に対応する新bytes・全settingのsource reviewと必要な動的auditを
記録した後、新runに接続する。既存v1の数値、signature、field、区間nullを保持し、
旧report・checkpoint・receipt・anchorを書き換えない。

[階層game](group_protocol_v2.md)のsplit、membership、score aggregation、privacy、
independent cluster、budgetの各unitは区別する。人物IDや同一施設の宣言は、
実人物同一性、抽出の無作為性、cluster独立性の証明ではない。

## 必須contractと推定対象

以下は設定ごとにreceiptへ固定するfieldであり、現行runnerが受理する新configと
誤認しない。欠けた抽出設計を既定値で補わない。

| field | 意味と照合 |
| --- | --- |
| schema_version / setting_id / spec_sha256 | 本仕様版、下記setting、実際の仕様bytes |
| hierarchy | facility→household→person→recordのprivate tree、level namespace、親辺、time scope、元ID roster/assignment hash。交差分類や施設移動を単純treeへ変換しない |
| sampling_frame | 抽出frame ID、対象母集団、段階ごとの抽出単位・抽出確率の根拠、固定層、observed roster/hash、独立性を裏付けるowner evidence refsと未確認理由 |
| independent_cluster_unit / evidence | 独立性を主張するlevelとその証拠。既知の共有祖先、役割間依存、未知依存を明記する。分割unitから推測しない |
| resample_levels / resampling_scheme | 復元抽出するlevelの順、各親の子rosterと元の子数、抽出せず全件を保持する下位level、固定層 |
| estimand_weighting / metric_spec | person_equalまたはfacility_equal、行→personのloss/score式、metric operator、rare/role mask、向き、typed tie、有限条件のhash |
| pair_id / pair_roster_sha256 | 比較するbaseline/attack、D+/D−、metricの全armを同じ元unit・query順へ対応させるprivate key。役割/seed/release対応も完全照合する |
| conditioned_on | 固定した生成/攻撃modelの実artifact hash、fit/selection seal、観測release/seed roster、固定facility strata等。数値APIへ渡したhashの形だけで実物検証済みとしない |
| confidence / interval_method / quantile_method | 0<c<1の有限confidence、percentile、linear |
| invalid_replicate_policy | fail_interval。下記の欠測replicateを除外しない |
| bootstrap_seed / bootstrap_draws | master seed、予定B（正整数）、乱数方式/版、抽出mode、実draw transcript/hash。Bを独立cluster数としない |
| calibration_uncertainty_scope | fixed_thresholdまたはresample_and_recalibrate。元/派生calibration seal、ID/score roster、閾値・同点規則のspec hash |
| source_and_environment | evaluator/共通kernel/adapterの全source closure、lock/runtime、実行workers/threads、run ID。過去監査を新bytesへ流用しない |

同じtreeでも、各personの行loss平均を d_fp として、人物等重みは
T_P = Σ_f Σ_p d_fp / Σ_f N_f、施設等重みは
T_F = (1/F) Σ_f (Σ_p d_fp / N_f) とする。
N_fはその標本の各facility **copy** 内に実際に保持/抽出されたperson **instance** 数
（N_f*）であり、origin施設の人数や元IDの種類数ではない。Hでhouseholdごとの
person数が異なるとN_f*もdrawごとに変わり、facility copyの総重みが1になるよう
その都度1/N_f*を使う。Cの全下位保持ではN_f*はorigin人数に等しい。
元の行数が異なるpersonも、この二つの推定対象ではperson内行lossを先に平均する。
既存M04のrow_event/equal_group_mean_rowと接続する場合、score groupがpersonで
あること、役割とrareの支持定義が一致することを明示する。household等をscore groupに
するgameは別metric_specであり、person式へ自動読替えしない。

数値RMSEなら宣言した重みで二乗lossを集約してからsqrtを取る。カテゴリは
各行の一致indicatorをperson内平均し、上記重みでaccuracyを作る。
単なる多数決・人物targetの不変性検査を追加しない。
MIAでは既に宣言されたperson scoreを使い、weighted AUCは
Σ_positive_i Σ_negative_j w_i w_j [1(s_i>s_j)+0.5·1(s_i=s_j)] /
[(Σ_positive_i w_i)(Σ_negative_j w_j)] とする。
w_fpはperson_equalで1、facility_equalで1/N_f（共通の1/Fは相殺される）。
これは施設別AUCの平均ではなく、施設間のpositive/negative pairも含む別の統計量である。
FPR/TPRは該当labelの重み付き割合、threshold同値は既存のstrict `>` とする。
AUC片側labelなし、rare支持ゼロ等はundefinedで、別metricに置換しない。
この非線形metricへの区間に一般的な被覆率の保証を付けない。

## 抽出settingと校正scope

Cはnew-facility cases、Hはmultistage、FH/FPはfixed-facility strataを表す。
各settingのsampling frame・独立性証拠・観測単位の少なくとも二つの支持が必要である。
本specは各抽出段階の親内rosterから一様復元抽出し、対象frameの根拠に応じて
独立・交換可能な抽出unitを仮定する。元の不等抽出確率や有限母集団補正を
自動処理したとはしない。それらを扱うdesign/weightは根拠を持つ別settingとして追加できる。
FH/FPでは各対象層に二つ以上の該当独立unitを要する本specを明示し、
不十分な層を除いて推定対象を変えない。Hでは最上位の独立facility数を数え、
一つの子しかない親での条件付き抽出は同じ子を返すだけで独立支持を増やさない。

| scheme | resample_levelsと保持 | independent_cluster_unit / 推論scope |
| --- | --- | --- |
| C | facilityをF回復元抽出。選んだfacilityの全household/person/recordを保持し、下位を再抽出しない | facility。宣言frameからの新施設に関する推論。施設内相関を保持するZoo独自cases scheme |
| H | facility→household→personの順に、選択した各親copy内で元の子数だけ復元抽出。personの全recordを保持 | facility。全段階が再抽出される宣言実験。下位frame/抽出条件も要するSaravanan着想の推定器adaptation |
| FH | facilityは観測層として固定。層内householdを元のhousehold数だけ復元抽出し、その全person/recordを保持 | household conditional_on facility strata。層内/層間のhousehold独立性を要し、新施設への推論をしない |
| FP | facilityは固定。層内personを元のperson数だけ復元抽出し、全recordを保持 | person conditional_on facility strata。person独立性の証拠を要し、household共有依存が未知なら不能。新施設への推論をしない |

全設定を以下で個別に登録する。P/Fはそれぞれperson_equal/facility_equal、
Kはfixed_threshold、Rはresample_and_recalibrateである。
全行は上記metric式・strict `>`/AUC tie0.5・空支持不能・代替なしを適用するが、
抽出levelと校正scopeの違いを監査票で省略しない。

| setting_id | scheme | estimand_weighting | calibration_uncertainty_scope |
| --- | --- | --- | --- |
| C-P-K | C | person_equal | fixed_threshold |
| C-F-K | C | facility_equal | fixed_threshold |
| C-P-R | C | person_equal | resample_and_recalibrate |
| C-F-R | C | facility_equal | resample_and_recalibrate |
| H-P-K | H | person_equal | fixed_threshold |
| H-F-K | H | facility_equal | fixed_threshold |
| H-P-R | H | person_equal | resample_and_recalibrate |
| H-F-R | H | facility_equal | resample_and_recalibrate |
| FH-P-K | FH | person_equal | fixed_threshold |
| FH-F-K | FH | facility_equal | fixed_threshold |
| FH-P-R | FH | person_equal | resample_and_recalibrate |
| FH-F-R | FH | facility_equal | resample_and_recalibrate |
| FP-P-K | FP | person_equal | fixed_threshold |
| FP-F-K | FP | facility_equal | fixed_threshold |
| FP-P-R | FP | person_equal | resample_and_recalibrate |
| FP-F-R | FP | facility_equal | resample_and_recalibrate |

Kは元のmodel・calibration sample・thresholdを固定した条件付き区間で、
calibrationの標本変動を含めない。Rもmodelは固定し、ID/scoreを保存したcalibration
sampleだけを宣言frameで再抽出し、既定ではない明示の校正規則を再実行する。
Rの初期接続specはcalibration/confirmationが同じ最上位cluster rosterを持ち、
そのprivate対応が検証できるjoint designを要求する。共通の最上位drawで両roleを
同時に取り、下位で対応するunitは同じdrawを使う。対応しないrole内の子rosterは
それぞれ宣言したroster/hashと独立substreamを使う。共有祖先の依存を壊すために
calibration/confirmationを別々に最上位抽出しない。
role間が独立した別frameの設計は別setting/specを登録できる。現在のR接続で
roster、ID、score、seal、frameの対応が欠けるときは
`calibration_design_unavailable` とし、Kへ黙って変更しない。

## pair、release、seed、抽出copyの順序

一回のbootstrap replicateで一つのtree draw transcriptを生成し、完全に対応する
baseline/attack、D+/D−、全metric、同一populationのrelease/seedへ共有する。
pair_id、元unit・query順、全release/seed集合の欠落・重複・役割不一致を採点前に拒否する。
armごとの独立乱数でpaired対応を崩さない。release/seedは観測rosterとして保持し、
独立clusterとして抽出しない。対比較の向き（例えばloss_baseline−loss_attack）を
metric_specに固定し、全armを入れ替えたとき符号と区間端点が反転するようにする。

各draw bに対し、release r・seed sごとに**再抽出した全treeのmetric** T_a,r,s(b)を
先に計算する。次にpair差 d_r,s(b) を作り、release内seed平均、最後にrelease等重み平均
z_b = (1/R)Σ_r[(1/S_r)Σ_s d_r,s(b)] を取る。
seed数が異なるreleaseをseed本数で重くしない。
非線形metricでscoreを先にseed平均してからAUCを計算する操作は別estimandである。
例えば二seedのpositive score=[0,10]、negative score=[1,2]ではseed別AUCは0/1で
平均0.5だが、先にscoreを平均するとAUC=1となる。
release Aのseed差[1,3]とrelease Bのseed差[-1]なら本specは(2−1)/2=0.5で、
全seedをまとめた平均1とは異なる。
加法的lossでもcopyの元IDを先に一意化せず、instanceを保持したまま同じ順で集約する。
新しいmodelのfit、release生成、hyperparameter選択はこの区間に含まれない。

抽出copyのIDは `(replicate, role_draw_domain, facility_copy_position,
household_copy_position, person_copy_position, record_position)` のような
**祖先copyの全path** とlevelを含む。originのnamespace/IDは別fieldに残す。
同じorigin facilityを二度引くと、その全子孫にも別pathを与える。
Cでは全下位recordがそのまま複製される。Hでは同じoriginを引いた別parent copyも
別substreamで下位を抽出する。origin IDで再group化してcopyを潰さない。
全arm/metric/releaseの対応するcopyは同じtranscriptを参照する。

乱数specはmaster seed、PCG64/NumPy版、rosterの固定順、draw番号、role domain、
parent copy path、level、substream seed導出spec/versionをreceiptに固定する。
同じ親originではなく親**copy path**をsubstream keyにする。
実装時にstream導出algorithmとcanonical bytesをsource reviewし、index transcript/hash
から再生できるようにする。本書だけから未実装のseed byte一致を主張しない。
Bやseed反復を増やしても、independent_clustersは元標本の証拠付きunit数のままである。

## percentile、linearと不能理由

confidence=c、alpha=1−cとし、予定B回のpaired値が**全て**定義され有限なら
昇順列 z[0:B] の p=alpha/2、1−alpha/2 を使う。
h=(B−1)p、j=floor(h)、gamma=h−j、
Q(p)=(1−gamma)z_j+gamma·z_min(j+1,B−1) とする。
`interval_method="percentile"`、`quantile_method="linear"`、
`invalid_replicate_policy="fail_interval"` をreceiptへ記録する。
同値は順序を問わず同じ値として扱い、B=1なら両端が同じ値になるが精度を証明しない。
別区間法・補間法・設計は別setting/specを追加できる。

| reason | interval / 点推定 / attempted_replicates |
| --- | --- |
| original_metric_undefined | null。元metricの片側labelなし/rare支持0等をoriginal_metric_reasonsへ記録し、point_estimate=null。抽出未着手なら0 |
| independent_cluster_evidence_unknown | null。元点推定が可能なら保持。根拠がない単なるID数はobserved_cluster_labelsへ記録し、verified_independent_clusters=null。抽出未着手0 |
| insufficient_independent_clusters | null。証拠付き元cluster数が二未満。点推定は可能なら保持。抽出未着手0 |
| insufficient_support | null。固定層の必要unit数不足等をstratum/metric別private reasonで記録。可能な点推定は保持。抽出未着手0 |
| calibration_design_unavailable | null。Rに必要な対応/ID/score/seal/frameなし。元thresholdの点推定が可能ならそのconditionを明記して別fieldに保持。抽出未着手0 |
| invalid_replicate | null。B回全てを試みたうち少なくとも一つ無効。元点推定は別fieldに保持。attempted_replicates=B |

原点不能、独立証拠不明、独立cluster不足、stratum支持不足、校正design不能の順に
primary reasonを選び、同時に判明した理由もreasonsへ保持する。これはmethodを捨てる
判定ではなく、この宣言区間を算出できるかの記録である。
入力artifact破損、異なるpair、宣言矛盾はinvalid contractとして実行を拒否する。

実行に進んだら予定B回を変更せず、undefined AUC、rare支持0、非有限、校正不能を
各replicateのfailureとして記録する。一つでもあればinterval=nullで、
`attempted_replicates=B`、`invalid_replicates`、`invalid_reason_counts` を返す。
一replicateに複数原因があれば詳細listを保持し、primary reasonの件数合計をinvalid数と
一致させる。値を捨てたpercentile、都合のよいmetricへの置換、有効になるまでの引直しを
返さない。途中中断は未完了receiptとし、B回完走した数を装わない。
原点が定義可能なら `point_estimate` とそのconditionを区間から分けて残す。
全有効でも被覆率は未検証であり、区間幅の目標未達は精度の問題として支持不足と区別する。

## 有限treeと手計算oracle

以下は抽出設計を追う架空のpost-loader表であり、人や施設を確認した実データではない。
dはloss_baseline−loss_attackの人工的な行差である。

```json
{
  "fixture_id": "m09-finite-tree-v1",
  "rows": [
    {"facility":"F1","household":"H1","person":"P1","record":"r1","d":-1},
    {"facility":"F2","household":"H2","person":"P2","record":"r2","d":1},
    {"facility":"F2","household":"H2","person":"P2","record":"r3","d":1},
    {"facility":"F2","household":"H2","person":"P3","record":"r4","d":1},
    {"facility":"F2","household":"H3","person":"P4","record":"r5","d":1}
  ]
}
```

元支持はfacility2、household3、person4、record5。
人物等重みの点は(-1+1+1+1)/4=1/2、施設等重みは(-1+1)/2=0、
全行平均は3/5であり、三者を混同しない。

| Cのfacility index（F1=0,F2=1） | person instance数 | record instance数 | T_P | T_F |
| --- | --- | --- | --- | --- |
| [0,0] | 2 | 2 | -1 | -1 |
| [0,1] | 4 | 5 | 1/2 | 0 |
| [1,0] | 4 | 5 | 1/2 | 0 |
| [1,1] | 6 | 8 | 1 | 1 |

最後の行はF2内record4件を各copyで保持した8件である。
`(b,0,H2,P2,r2)` と `(b,1,H2,P2,r2)` は別instanceであり、元r2の二copyを
一つへ潰さない。元の独立cluster支持は常に2、最後のdrawで選ばれたorigin種類数は1、
facility copy数は2である。これらを別countにする。

Hでfacility draw=[1,1]、第一copyのhousehold draw=[H2,H2]、そのperson drawを
それぞれ[P2,P2]と[P3,P3]にし、第二copyのhousehold draw=[H3,H3]、
各person draw=[P4]とすると、person instance6、record instance8、全d=1となる。
同じF2からのcopyでも下位drawが異なる点を確認する。
FHでは施設を固定し、F1のH1一copy、F2で[H2,H2]を引くとperson instance5、
record instance7、T_P=3/5、T_F=0となる。
FPでF1の[P1]、F2の[P2,P2,P4]ならperson instance4、record instance6、
T_P=1/2、T_F=0となる。このtoyのFH/FPはF1内unitが一つしかないため、
本specの区間はinsufficient_supportであり、上記の点算術を区間可能の証拠にしない。

C-Fの全4 indexの分布は[-1,0,0,1]。
confidence=.5ならp=.25/.75、h=.75/2.25なので端点は[-.25,.25]。
confidence=.95ならp=.025/.975、端点は[-.925,.925]。
同じtreeのC-P分布[-1,.5,.5,1]ではconfidence=.5端点は[.125,.625]となり、
重みを変更したまま同じ区間を転用できない。
全armの予測とlossが等しければ全drawのpaired差は0、区間[0,0]である。
全4予定replicateの一つに片側labelなしを注入した例では、元点が定義可能でも
interval=null、reason=invalid_replicate、attempted_replicates=4、
invalid_replicates=1、invalid_reason_counts={"auc_one_class":1}とする。
残り三値の分布から区間を作らない。

## 原典と実装の照合

Saravanan, Berman, Sober (2020),
[arXiv:2007.07797v2](https://arxiv.org/html/2007.07797v2)（2020-07-16）、
§2.1/2.3/3.1.2を直接閲覧した。取得HTML SHA-256は
`945edac871ffb7e96e90b50491aadb4fb332dac490f02841062204d8bae4cbfe`。
§2.1の段階的復元抽出、§2.3の研究質問に応じた重み/抽出数、§3.1.2の独立点での
保守性の例を比較対象とする。この論文の結果を、未知のZoo依存構造やAUC等の
非線形metricについての一般被覆保証へ移さない。

論文Methodsが直接リンクする
[著者repository](https://github.com/soberlab/Hierarchical-Bootstrap-Paper)の取得時HEADを
commit `60eeb635f30f5c3747fdd498216856a7cec4524f`（2020-04-28）に固定した。
論文v2が各図に使った正確なcommitを指定しているとは扱わない。
Git tree/blobも実bytesから照合した。著者READMEは、simulation codeを含む一方、
実例の全raw data/解析scriptsを同梱していないと述べている。

| 原実装とhash | 閲覧symbol/実際の計算 | 本specとの差 |
| --- | --- | --- |
| `Bootstrap Paper Simulation Figure Codes.ipynb` SHA-256 `85bbeed6bce5da984234788fa328aa6245e5077edaa590455a4c2649fe70ba6a` | 0-based cell3 `get_bootstrapped_sample`。2D矩形配列のrowを元row数、各row内columnを共通column数だけ復元抽出し、選ばれた値のpooled meanを返す。docstringはrow=neuron、column=trialと表現する | 汎用ragged tree、facility/person重みの選択、private pair/copy ID、joint校正designは持たない。Cの下位全保持はこの二段抽出の再現ではない |
| 同notebook cell3/11/27 | helper既定nboot=1000、閲覧callsiteは引数を省略する。paper §2.1本文の通常10,000回と一致しない。global NumPy RNGで明示copy transcriptなし | 本specはB/seed/runtime/全indexを明示固定する。原著と乱数列や全結果が再現一致したとはしない |
| 同notebook cell4 `get_direct_prob`、cell11/27のcallsite | 各sampleを共通100binへhistogram化し、外積joint matrixを正規化して上三角の和を返す。bootstrap分布のstdも使用する | 本specのpaired差のpercentile/linear端点、fail_interval policyとは別計算。原著の確率解釈を形式的保証として採用しない |
| `make_wn_pitch_shift_generalization_plots_2018_v2.m` SHA-256 `7fee2099eddb475048a8ad6bcdce3d97deb6f0de4d8b4015c268d01b7e317781` | L154–245。nboot=300の準備配列とnboot2=1000、bird→syllable→pullのdatasample、baselineに対するlog pitch変換、nanmean/nanstd。欠けた入力をNaNとして扱う箇所がある | 医療/競技schemaとは別domain。コメントのfrequency weightingを汎用不均衡treeの厳密実装証明にしない。本specは無効replicateを除くnan集計を採用しない |

原著本文の環境はPython3.7.2/NumPy1.15.4等である。現行Zoo lockは
Python3.11/NumPy2.4.6等を固定しており、著者notebook/MATLABの全実行は行っていない。
閲覧notebook cell11はLMM helperへの引数数がcell5の定義と異なる箇所もある。
原実装を黙って修正して全pipeline再現済みとはしない。

claim区分は、Hを**原典に着想を得た推定器adaptation**、C/FH/FPとpaired差・
percentile/linear・fail_intervalのreceiptを**Zoo独自spec**とする。
**原著全pipeline再現**のclaimは本書では認定しない。
原著のsampling手順との類似だけから、異なる重み・校正・metricの設定を同一視しない。

Field & Welsh (2007), *Bootstrapping clustered data*, JRSS B69(3),369–390,
[DOI 10.1111/j.1467-9868.2007.00593.x](https://rss.onlinelibrary.wiley.com/doi/abs/10.1111/j.1467-9868.2007.00593.x)
は出版社の公開Abstract/書誌を閲覧した。本文・著者原実装は未取得/未監査のままである。
特定定理やその仮定に依拠するsettingの認定は、該当本文取得と比較後に行う。
本書の独自cases仕様と有限算術の作成は、その文献の取得状況には依存しない。
新しい機構や設計は、独立した根拠と実行条件を記録してcatalogへ追加できる。

## 既存B02との境界と実装への引継ぎ

B02-W01の `inference_statistics.py` は固定model/校正と観測release平均に条件付けた
**population単位だけ**のbootstrapである。本書の施設/世帯/人物の再抽出や校正Rを
既に実装したとは扱わず、population labelをfacility/personへ置換して使わない。
B02の `methods/common/resampling.py` にあるindex生成、copy position、有限mean、
percentile/linearの共通算術は利用候補であるが、元の単段index/copy positionだけで
祖先copy pathを持つ階層transcriptの実装済みとはしない。
M09-W02は共通kernelとevaluator adapterを分け、必要な拡張ごとに新source hashを
原spec・各settingへ結ぶ。既存B02のsealed evidenceとv1計算を保持する。

M09-W01の検証は有限tree・全4 index・copy ID/重み・不能理由を紙上/独立算術で追い、
原典と実装を比較する範囲である。実データ、model fit、被覆率campaignは未実施。
独立性証拠、未知の多対多構造、calibration ID/scoreが得られたら該当settingの
実行可能性を更新する。被覆率を将来測る場合は生成過程・Monte Carlo誤差・source/seed/
資源条件を記録し、低被覆や保守性も結果として保持する。

## M09-W02実装接続の追加仕様

以下はM09-W01の前記仕様を保持した追加である。新しい実装と新runだけへ適用し、
6554a629で始まるM09-W01文書hashの原決定と旧runを保存する。
`group_uncertainty.py` は信頼する評価者のartifact検証・設定・receiptを扱い、
`methods/common/hierarchical_resampling.py` と `hierarchical_statistics.py` は
schema一般のtree再抽出・統計量本体を扱う。Cupをimportしない。
既存B02のpopulation-only入口と `methods/common/resampling.py` のbytesは変更しない。

### opt-in、設定とreport

現行group-v2 runnerだけが追加field `group_uncertainty` を受理する。
v1にこのfieldを足すと拒否し、fieldのないv1/v2の既存出力と監査contract値は保持する。
新fieldのschema_versionは `shadow-zoo-group-uncertainty-v2` で、
analysis_id、**spec_sha256**、settings、metrics、roles、contrasts、sampling_frame、
confidence、bootstrap_seed、bootstrap_draws、mode、max_index_cells、interval_method、
quantile_method、invalid_replicate_policy、calibration_ruleを必須とする。
spec_sha256はこの追記を含む実際の登録仕様hashへ一致させ、hash形だけを検査しない。
解決した全settingのscheme、重み、校正scopeをreceiptへ明記する。

contrastはid、kind=`observational_method_contrast`、directionとarm一覧を持つ。
各armはarm名、実際のfamily/method、係数を明示し、全入力と監査へ結ぶ。
同一native runのfamilyを名前だけでD+/D−の隣接datasetへ読み替えない。
共通の数値APIは実際に対応する任意armの明示係数を扱えるが、隣接介入というclaimには
呼出側の本物のdataset/owner来歴が必要である。

新結果は `report.group_uncertainty` のsetting/world/contrast/metric/role別に出す。
旧summaryのcross-fold平均とは推定対象が異なるため、その点や区間を置換しない。
現runnerの各foldは異なるquery cohortであり、一つのworldとしてそれぞれ分析する。
共通query rosterを持つ本物の複数release/seedだけを共通数値APIで一緒に扱う。
既存reportの再利用時も新receiptと全input/evidence hashを再検証し、上書きしない。
新設定はgroup connection auditのhashへ全体を追加し、既存設定と同じ監査keyへ潰さない。

sampling_frameはnull、またはrun root内の実JSON artifactへのpath/sha256/bytes参照である。
版、frame ID、実dataset/protocol hash、sampling design、level別元roster、
独立性のowner review/evidence参照と未確認理由を持つ。
参照は実bytesを開いて検証し、実dataset/assignment/queryとの対応を照合する。
証拠の内容を機械的に証明したり、ownerのreview状態だけで物理的独立性を認証したりはしない。
unknown/declaredだけの証拠は区間不能、変造hash・矛盾する対応は契約エラーである。
生の階層ID、truth、score、calibration、draw transcriptはprivate receiptへ保持し、
worker payloadや公開projectionへ追加しない。

### role/rareによる条件付けと校正

重みは**全query tree**を抽出した時点で作る。
person pのbase weightはPで1、Fで所属するfacility copyの全person instance数N_f*の逆数。
role/rareに含まれるかをI_pとすると、AIAの条件付き平均lossは
Σ_p w_p I_p loss_p / Σ_p w_p I_p である。
この分母がゼロならundefinedである。facilityごとのrole平均を先に等重み平均する式とは異なる。
例えばfacility内の全person数が2/4、各施設で対象roleのpersonが一人、lossが0/1なら、
本接続のF重みでは(0/2+1/4)/(1/2+1/4)=1/3であり、role別施設平均1/2とは別estimandとなる。
MIAも同じbase lawからlabel/rare条件付きAUC/FPR/TPRを計算する。
rareのany/allはpersonの**全元行**から決め、非rare行だけをperson内から除かない。

native接続でperson以外がscore aggregation unitなら、人物への暗黙集約を足さず
`unsupported_score_unit` と区間nullを返す。元の旧gameの点は別reportに保持する。
未知hierarchyも `unknown_hierarchy` とし、人物IDを行位置から推測しない。
新estimandの元点が定義可能なら保持し、不能なら元点の理由を別記する。

MIAのRは実calibration nonmemberのperson scoreを再抽出し、
`higher-quantile-strict-gt-person-v1` の無重みhigher quantile（q=1−target_fpr）を使う。
評価時のP/F重みとこの明示calibratorは別である。threshold同値はnegative。
calibration poolは実際の全参照元episode/family/予測sealを記録し、for_release_id/for_seed_idは
適用先を表す。calibrationの元releaseを評価releaseと同じだったと偽らない。
Kは実際の保存thresholdを保持する。
現AIAのcalibrationは診断とfit選択の記録であり、threshold再校正器は存在しない。
AIAでRを指定した場合は元の点とconditionを保持し、
`calibration_rule_unavailable` と区間nullを返す。別方式のfitやKへの置換はしない。
実際の校正規則/入力契約が追加された時に当該settingを別途接続できる。

### 部分的に共通する下位rosterのjoint law

Rの最上位facility rosterは両roleで一致を要し、共通root drawを使う。
下位では、評価側E/calibration側Kの子rosterが部分共通でも次のZoo独自joint designを使う。
各roleの元子数をn_E/n_K、一様lawをp_E/p_Kとする。
共通ID xへc(x)=min(p_E(x),p_K(x))、alpha=Σ_x c(x)を割り当てる。
各対応draw positionでは共通branch `(x,x)` にmass c(x)、alpha<1なら
residual branch `(x,y)` にmass
`(p_E(x)−c(x))(p_K(y)−c(y))/(1−alpha)` を与える。
最初のmin(n_E,n_K)位置へ独立にこのlawを使い、長いroleの余分な位置はそのroleの
完全rosterから独立一様に引く。従って元のrole別抽出数と各roleの位置ごとのiid一様周辺lawを保つ。

再帰を共通にするのは、本当にcommon branchで選んだ同じ親copyだけである。
residual/余剰位置はrole別domain/pathとし、別位置に同じoriginが出たことだけで統合しない。
同じrosterなら共通draw、共通IDがなければ独立drawへlawが還元される。
この結合をSaravananの原著実装や一般被覆保証と表示しない。他の正当なjoint designも
別spec/settingとして登録できる。

手計算例E={A,B}、K={B,C,D}では、
(B,B)のmass=1/3、(A,C)/(A,D)=各1/4、(B,C)/(B,D)=各1/12である。
Eの周辺は各1/2、Kは各1/3となる。
二つのpaired positionとKの余剰一位置の全75trajectoryは同確率ではない。
共通分母で等重みreplicateへ展開するとB=432、Eの各ordered二列は108/432、
Kの各ordered三列は16/432になる。一度ずつの75列を等重みにしてはならない。

### 乱数・全列挙・無効値とreceipt

親のoriginではなく祖先copy全path、level、role-domain、draw番号とmaster seedから
canonical UTF-8 JSON（sort_keys、comma/colon separators、非ASCII維持）のSHA-256を作り、
big-endian整数をPCG64 substream seedにする。versionと実NumPy版をreceiptに固定する。
全arm/metric/release/seedが同じ完全transcriptを参照する。

random modeでは予定Bを固定する。exhaustive modeは各完全trajectoryの厳密有理数massを
計算し、分母の最小公倍数をcanonical denominatorとして、その整数massだけ同じtrajectoryを
異なるdraw instanceへ展開する。展開後の列数と予定bootstrap_drawsが違えば拒否する。
各copyのoriginは保持し、重複trajectoryも異なるdraw/copy IDへ結ぶ。
max_index_cellsはこの一呼出しの実際の探索/展開/保存量の資源guardであり、
方式catalogの上限や研究価値の判定ではない。資源不足は実行未完了で、成功区間を装わない。

構造/arm/roster/入力権限/hashの不整合は再抽出前に拒否し、invalid_replicateへ隠さない。
全armの要求metricを定義できるか検査してからpair差を作る。
同一baseline/attackでもAUC片側labelなしやrare支持0をゼロ差へ短絡しない。
元点不能とreplicate不能を区別し、後者は予定B全件の原因を集計して一つでもあれば
fail_intervalを適用する。全有効なら既存の明示percentile/linear kernelを用い、
confidence、全replicate finite、invalid件数を照合する。

この接続の有限testとsource-bound auditは、実データでの被覆率検証とは別である。
完全cluster内相関・独立行・可変長・rare小支持の将来campaignは、入力生成過程・
Monte Carlo誤差・source/seedと実測資源を明示して別runへ固定し、未実施のまま可視に残す。
低被覆や保守性も保存し、成功を作業受入の条件にしない。
