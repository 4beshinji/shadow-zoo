# 校正固定と再取得を区別する移送研究protocol（C01-W02）

本書はZoo独自の将来研究仕様を説明する。機械可読の完全な研究台帳はworkspace側で管理し、
[人向けの所在案内](../examples/calibration_transfer_study.spec.md)に正本識別子とbytesのhashを記す。
研究台帳はpackageの実行入力ではなく、同梱configの独立利用にworkspace台帳は不要である。
研究実行・fit・sample・区間計算はこの文書作業では行わない。
C01-W01の[率と三項分解](calibration_contract.md)を参照し、校正経験率、確認経験率、
固定releaseの母FPR、人口内release平均後の人口等重み平均を別に記録する。
workspaceの研究台帳はC01-W01の率定義と元の取得・監査参照をhash付きで保持する。
研究台帳の配置変更で、率、条件、80設定や元の研究要件を変更しない。

## 問いと分析単位

問いは、固定校正での移送差と、独立sourceから校正を再取得する手順を含む差が、
どの固定条件・変更因子の下で観測されるかである。改善を受入条件にしない。
同じlawでの機構乱数反復は生成変動、別に収集/抽出された人口drawは人口差として別表にする。
実人口独立性の証拠がない固定corpus部分集合や人工dataset seedを、独立収集人口の実証へ変えない。

独立unitはownerの人口custodyと共有祖先の根拠で定めた人口clusterである。
各人口内に学習集合、fit event、model、sampling event、release、queryを入れ子に記録する。
同じ人口のfit/sample反復は内側へ保持し、人口内の宣言release平均後に人口を等重み平均する。
共有背景・攻撃学習state・query・校正を持つ条件比較は、その共有を保持した対応比較とする。
seed、source再分割、共有query再採点、bootstrap回数、別名populationを独立人口数へ加えない。
分布パラメータ間で共通乱数を使うなら対応pairを最上位の抽出単位として明示し、
その二条件を独立な二人口の証拠に数えない。抽出法が不明なら区間は未確立理由とともに残す。

## 五つのconditionを区別する

基準law・schema・生成器/攻撃adapter版とparams、scoreの向き・前処理、校正policy・α、
背景とqueryの対応、roleと抽出計画を登録してからconditionを開く。
以下の固定は実artifactのhashとevent IDで照合し、nullのまま実行可能としない。

| condition_id | 変更する上流因子 | 固定条件と解釈 |
| --- | --- | --- |
| same_release_same_threshold | 変更なし。既存予測を同じtで再採点する対照 | 入力/予測/閾値seal、labelとquery順を全て同一にし、経験率の一致を確認する。新fit/sample/人口ではない |
| sample_only | sample seed/streamとsampling event | 人口、学習record、query/背景、前処理、生成model、攻撃model、固定校正sealを同じhashにする。新releaseは同一fit内の生成変動 |
| fit_only | 生成器fit seed/streamとfit event | 人口、学習record、query/背景、前処理/攻撃model、sample seed/stream規則、固定校正を固定する。新model bytesは同一でもよく、fit eventとcontent hashは別々に記録する |
| population_draw | 同一law/同一分布paramsからの新しい人口draw | law/params、adapterと乱数割当規則、開発で固定した攻撃stateと固定校正を保持する。人口に属する学習/背景/queryとその下流modelは変わり得る。独立人口custodyが実行前に必要 |
| distribution_parameter | 明示したlaw parameterの介入 | 変えるparameter path/valueと固定parameterを記録し、schema/adapter/乱数対応規則・攻撃state/固定校正を保持する。新drawと下流stateの変化は介入の子であり、学習値も同一という主張はしない |

sample_onlyとfit_onlyでは学習集合・背景の実hashを固定する。後二条件は上流の人口law/drawが
変わるため、その子である学習集合や背景の不変を同時に要求しない。代わりに各新hashと親辺を記録する。
分布介入は実行batchを開く前にlaw spec hash、parameterの正確なpath、基準/介入値の型・unit/scale、
他parameterのhashとdrawの対応規則を埋める。現時点はlaw未選定であり、値を推測して実行可能にしない。
人口draw数、人口ごとのfit/sample seed roster、校正取得replicateと共有panelもbatchへ事前登録する。
開いたbatchの入力・仮説を固定することと、将来の方法catalogを追加可能に保つことは別である。
背景/前処理が変わる下流効果をfitだけの効果と呼ばない。前処理だけの介入は別conditionとして追加できる。
既存案の結果はその追加の実行条件にしない。

現在の `generalization.prepare/generate` はworld.seedをpartition、fit、sample(seed+2)へ
結び、query shuffleはseed+1を使う。攻撃fit seedはconfig.seedである。
既存 `release_study` は追加samplingやrefitを区別するが、そのAIA/utility経路を
本研究のMIA校正再取得engineとして代用しない。この研究を実行する前に、partition_seed、
query_order_seed、generator_fit_seed、sample_seed、attack_fit_seed、model ID/hashと
実RNG streamの対応を独立に宣言・検証できるversioned契約が必要である。現v1は未実装条件として残す。
seedを異ならせただけではstream独立性・fitの確率性を認定しない。決定的fitでmodelが不変でも故障ではない。

## hash階層と可視権限

specのmanifest宣言は、collection/corpus→population draw→training/query/background roster→
fit event/model→sampling event/release→score/prediction→calibration/threshold→reportを結ぶ。
各nodeにnamespace、ID、parent refs、実artifactのpath/sha256/bytes、source/backend版を持たせる。
背景tableと、背景でfitした前処理/descriptor等のstateは別hashにする。queryの順序付きID hash、
訓練/背景との交差、人物/収集単位対応のowner証拠とunknown理由も私有manifestへ残す。
content hashの一致/相違はevent数や人物の真正性・母集団独立性を証明しない。

攻撃fit/selectionは開発roleの許可labelだけを使う。攻撃callableへ渡せるのはrelease、背景、query、
schema、固定feature名と許可された開発labelであり、family/population/source IDや確認truthを渡さない。
calibrationは既知nonmemberのsourceと権限を評価者が確認する。全arm/conditionの予測sealを検証後に
calibration roleの非memberだけで閾値を作り、全閾値sealを検証後にconfirmation truthを開いて採点する。
sealの欠落・参照hash相違・role漏洩は停止する。単なるsource非交差や既知labelの宣言だけでは
実非member性の証明にならず、owner資料のscopeと未確認理由を記録する。
通常generalizationの関数引数境界にOS隔離の主張は付けない。

## 固定校正と再取得は別analysis

各conditionについて、次の二つのanalysis ID・出力root・推定対象を混ぜない。
共通のprediction sealを読む場合もそれぞれ親hashを持たせ、元予測/thresholdを書き換えない。

| analysis scope | 条件と不確実性 |
| --- | --- |
| fixed_calibration_population_contrast | 元のcalibration score/stateとthreshold sealを固定する。人口内の観測releaseを平均した対応人口差の区間。fitと観測releaseも条件として明記し、再fit/校正再取得の全過程分散を含むと呼ばない |
| independent_calibration_acquisition_and_population_contrast | 別の独立sourceから校正を取得する手順も対象にする新分析。校正source取得cluster、条件別scoreと閾値、人口対応/依存、再取得ごとの外側replicateを明示する。校正と確認の両取得を含む区間を別名で報告し、現行固定校正bootstrapをこのengineと呼ばない |

condition表の固定条件は、同じprotocol/armと一つの対応校正取得replicateの内側で照合する。
再取得replicate kごとに同じ宣言校正law/score手順から独立な非member校正sourceを取得し、
そのtを同じ対応condition/人口panel全体へ適用する。kを人口数へ加えない。人口panelをk間で
再利用するときは同じID/祖先を保持し、その交差依存を区間engineへ渡す。独立に人口panelも
再取得する設計なら各panelの実人口custodyを要する。交差依存を保つjoint抽出と区間算法は
実装前に別途source-bound reviewを行い、単純に全行をi.i.d. bootstrapしない。

再取得は元calibration、開発、confirmationから独立なsourceを使う設計とする。
独立性の物理的根拠と共有law/ancestorを別記し、source/人物対応がunknownなら
人口確認や取得全体の区間のstatusはnot_establishedにする。確認queryは校正標本へ移用しない。
校正score関数を変えるなら、その変化もanalysisに明示してscore/state/policy hashを再固定する。
再取得は未来の所定手順であり、今回の文書作業では取得・再標本化・再校正を実施しない。

family_unknown_transfer/globalとfamily_known_audit/known-familyを別scopeとして扱い、
各scope×4arm×5condition×2analysisの80宣言settingをspecに個別登録する。
policyは既存empirical_higher、strict >、native scoreを記録する。未見familyを既知family監査へ
routingするfallbackを追加せず、未知scope/未許可familyでは実行を停止する。
v2 group/release_probeやNP/conformalを実装済みの選択肢として混ぜない。

## 仮説、反証と報告

各表にpopulation数、fit event数、sampling event数、論理release数、unique record/query数、
固定/変更hash、source custodyと独立性status、target_fpr、FP/n₀、TP/n₁、interval scopeを出す。
実際のp_wが未知なら経験率を母率そのものと呼ばない。

sample_onlyは固定model下の生成変動、fit_onlyは同じ学習集合のfit変動、population_drawは
同じlawの人口差、distribution_parameterは明示介入の差を予測する仮説である。
これらの大きさの序列、非ゼロ差、改善は要求しない。対照で同一release/tの結果が変わる、
固定と宣言したhashが変わる、別因子も変わる、ある因子だけでは差が説明できない場合を反証/再点検条件にする。
契約違反が確認された実装失敗と、一設定の性能仮説が支持されないことを区別する。
各仮説の結果はsupported/not_supported/undetermined、原因解釈はsingle_factor_under_contract/
composite/unidentifiedから根拠付きで記録する。未実行はundeterminedである。

将来の公開fixture研究では乱数反復表と人口draw表を分ける。同一release/同一閾値対照、
3人口×4releaseと同一人口×12release、固定校正と独立再取得の二分析を照合する。
今回の検証はspecのschema/参照/権限/因子宣言、人工metadataの支持計数と拒否例の静的照合だけで、
研究の反復、coverage、移送優越、因果識別を確認したという主張はしない。

## 実行前条件とresource手順

実人口custody、versioned独立seed/model契約、全設定のsource監査、独立校正取得の権限/証跡、
再取得区間の実装と監査が未完である。specはexecution_ready=falseと実際の不足理由・次条件を保持する。
既存方法が失敗することは条件にしない。dataset identity資料未取得は実人口推論の未完理由であり、
人工fixtureの設計や他の独立方法の検討の価値を否定しない。

本作業では実験を開始しない。将来は対象workloadの行数、encoded次元、model/state、score/prediction、
bootstrap配列のサイズを見積もり、許可と実装が揃った小規模pilotでcontroller/workerのpeak RSSを測る。
起動直前にavailable RAM、disk、CPU loadを再確認する。worker見積もりにheadroomを加え、
W=min(30,独立task数,floor((available RAM−8GiB−controller見積もり)/(worker peak RSS×headroom)))
を上限とし、メモリ見積もり不明やW<1なら起動を延期して理由を記録する。
数値threadは各workerでBLAS/OpenMPとも1。CPU cap30は上限であって常時30起動の指定ではない。
共有GPUが必要ならdevice accessと実tensor probe後に通常1training processとするが、この研究仕様はGPUを予約しない。
run lock/statusへeffective worker数、thread設定、見積もりと測定RSS、開始/最小available RAM、
独立task数、途中の8GiB留保監視を記録する。独立taskが少ない/重いmodelならconcurrencyを減らす。

## 互換と根拠

v1公開API、通常設定、score値、既存seal・人口平均・checkpoint/receiptを変更しない。
旧runは保存source/環境で再開し、更新bytesは新run/planへbindする。親hashを持つ独立分析を作り、
既存artifactのin-place変換やguard緩和を行わない。
本作業の出自は原C01-W02と実装されたZoo lifecycle/校正経路であり、外部論文再現ではない。
source/symbol/全80setting、lock/pins、C01-W01の私有文書hash、原work全要件を静的reviewへ結ぶ。
既存 `test_generalization.py` のtruth/cluster/同spec人口拒否検査と
`test_release_study.py::test_same_fit_sampling_refit_and_different_training_accounting` は保持する既存検査であり、
今回再実行せず、将来研究の完了証拠として引用しない。
