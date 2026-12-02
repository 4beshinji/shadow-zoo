# World学習と転移の契約

主張のscopeと証拠を別artifactへ記録する場合は[study-contract-v1](study_contracts.md)を
使います。row・同一schemaの宣言と、実際の移送軸・校正・run参照を保持します。

`shadow-zoo generalize --config examples/generalization_mia.json --output /tmp/zoo-transfer`
でrow-level release MIAを実行します。旧runnerの工程とは別のversioned protocolです。

## 固定と再開

工程は`prepare → generator_fit → sample → features → attack_fit → predict → calibrate → score`。
worldはfit・selection・calibration・confirmationのrole、人口、移送軸、dataset、生成器、seedを
評価者用契約として持ちます。同じdataset drawを別の独立人口として数える設定、roleを横断する
source record、未見familyの開発roleへの混入を拒否します。同一人口の複数releaseは同じclusterです。

`plan.lock.json`が入力・全package sourceと追加adapter source・依存版・adapter版・seedを固定します。
モデルはJSONとして保存し、各task receiptがplanと入力・model・releaseのhashを結びます。
学習モデルの再利用でも来歴を検証します。seed、コード、依存、入力、モデルの変更は別runへ進めます。
`--until attack_fit`や`--until predict`で停止し、同じcommandで再開できます。
信頼する`plan_sha256`を別に保持して`--anchor`で照合してください。

生成器は`GeneratorLifecycle.fit(member, schema, seed, params)`と
`sample(model, count, seed)`を別々に実装します。経験分布controlはbootstrap、周辺分布、
Gaussian copula、丸めbootstrapに対応します。fitモデルの元recordは私有outputに保存します。
同じモデルからの追加samplingはfitを呼びません。独立refitはseedと別modelを記録します。
経験分布の決定的fitでは、独立refitでも推定パラメータは同一になり得ます。
旧Adult bankの共有RNG契約を変更したものではありません。

## 学習と可視情報

`AttackLifecycle.fit(examples, seed, params)`と`predict(model, features, descriptor)`を
`LearningRegistry`へ登録します。examplesは可視score特徴、可視release descriptor、許可された
開発labelです。world、family、人口ID、source ID、確認truthをattack callableへ渡しません。
追加adapterはsource_filesへpackage外helperを宣言します。

比較群は固定直接score、最初のfit worldからのlogistic、全fit worldからのlogistic、
selection worldのAUROCをrelease descriptorから予測するridge選択器です。
選択器は宣言featureのscoreを選びます。学習情報と計算費用は群によって異なり、予算同一化を
主張しません。可視release・背景・queryと基礎scoreは同じです。taskごとのwall timeとprocessの
累積peak RSS、fit/sample回数、学習world数と行数を保存します。

fitとselectionではshadow所属labelを許可し、校正にはcalibration非memberを使います。
全予測seal後に校正し、閾値sealと確認開封時刻を保存してからconfirmation truthを採点します。
確認truthを用いた再校正はありません。通常実行は信頼する関数引数の境界です。
この追加runnerにはOS隔離を実装していません。旧runnerの隔離受入は別に維持します。

## 校正と評価

`family_known_audit`は既知family別の研究監査です。`family_unknown_transfer`では
校正非memberをpoolし、全確認worldに同じarm別閾値を適用します。確認family識別を
閾値選択へ渡しません。`unseen_family`のfamilyはfit・selection・calibrationから外します。
`new_draw`、`distribution_shift`、`unseen_family`、`other_corpus`を別に記録します。

目標FPR、観測FPR、FP/TPと全支持分母、希少群支持、strict-greater同点規則、higher quantile、
release条件付きWilson区間を保存します。校正非memberの延べ数とunique record数、人口cluster数を
区別します。対比較では同一人口内のreleaseを平均した後に人口bootstrap区間を作ります。
校正人数、希少群人数、人口数、区間幅の受入値はstatisticsに事前宣言します。
公開releaseと背景の適合度は所属識別力とは別の項目に記録します。
既知corpusの部分集合を独立した実人口のdrawへ換算しません。

## 複数release・包含対応AIA・下流utility

`shadow-zoo release-study --config examples/release_study.json --output /tmp/zoo-sources`
は同一fitの追加sampling、同一学習集合の独立refit、異なる学習集合を区別します。
元sourceの重複行列、unique元record数、背景との重複、生成総件数、fit数、sampling数を保存します。
別学習集合はquery/control/背景と交差しない未使用recordから作ります。

AIAは同じ既知query列と近傍数で、背景のみと背景+releaseを比較します。
包含対応は同じ標的1件をcontrol1件へ置換し、他の学習record・fit seed・sampling seedを揃えます。
複数標的を一括で除去した比較へ個人の包含効果を帰属しません。
[PairSpec](aia_pairing.md)にP/Q、対identity、差の符号と可視境界を定義し、
[v2 workflow仕様](aia_study_v2.md)に後続の明示入口と受入条件を記しています。
この仕様追加で現v1のgameや回答は変更していません。
下流utilityは独立controlでのridge回帰またはlogistic分類です。目的、target、特徴、学習器、
評価集団を設定に明示します。AIAのnonmember誤差を一般のutilityへ読み替えません。

これらのcontrolと実装検証はDP保証、公式得点、一般の性能優越を示しません。
研究catalogは追加可能です。確認後の方式変更には新しい確認batchを登録します。

対応属性差の評価者APIは[attribute_contrasts](attribute_contrasts.md)を参照してください。
完了report・予測seal・target/query/background/seedの対応から差を計算し、私有sidecarへ保存します。

新しい包含対応AIAは[aia_study v2](aia_study_v2.md)の明示入口を使います。
PairSpecと全予測barrier、失敗receipt、target/donor/RNG/人口集約を持ちます。
経験controlと表形式AIAの計算所有権は[diagnostic methods](diagnostic_methods.md)を参照してください。

DP監査の固定隣接D0/D1、保護unitの全寄与、機構乱数とjoint releaseの契約は
[differential privacy](differential_privacy.md)を参照してください。
通常MIAや包含対応AIAの差を、隣接性と統計手順の検証なしにepsilon下界へ換算しません。

攻撃用の背景fitとDP候補の秘密member由来stateは
[前処理と公開metadataのinventory](dp_preprocessing.md)で区別します。
scale・辞書・clip・希少群選択・件数/hashの入力scope、公開先、隣接差の伝播、会計根拠を
確認し、未証明欄はunknownとして必要資料を記します。この文書追加によって既存前処理、
生成control、公開serializer又は形式保証を変更・追加したものではありません。

## 経験校正と移送先FPRの読取（C01-W01）

[校正契約](calibration_contract.md)は、校正経験率、確認release経験率、固定releaseの母率、
人口内release平均後の記述量を別の推定対象として定義します。target_fprは経験higher分位点の入力で、
移送先の母FPR上限が確立したという表示ではありません。確認側−校正側の差は、確認有限標本誤差、
固定条件下の移送差、校正経験率の誤差の三項に分けます。fit/sample RNG、人口/前処理の寄与は
現行world.seedだけでは分離できず、source再分割・共有query・seed反復を独立人口数へ換算しません。

現行global/family pool、strict >、予測/閾値seal、人口内release平均、固定校正条件付きbootstrapを
保持します。確認labelによる閾値更新は行わず、校正再取得を含む推論は親hashを持つ別analysis IDと
outputへ登録します。既存truth/cluster検査の実在名とsource reviewのscopeを校正契約へ記し、
この文書追加から計算変更、OS隔離、母率保証、実人口の独立性確認を導きません。

## 人物・世帯のDP単位（P05-W01）

[単位変換と評価契約](dp_units.md)は、人物・世帯の全寄与、row add/removeとreplaceの合法な経路、
一律の寄与上限、P01の実pair診断とP03の条件付き会計への証拠接続を定義します。
group mean/maxの集約後校正と群分母を保持し、行数層のFP/TP・row支持・人物clusterを別欄にします。
宣言IDやhashだけで実人物の同一性・独立性を認定せず、経験的group攻撃から人物DPを自動生成しません。

## 加工対照のprivacy claimと来歴（P06-W01）

[privacy reporting](privacy_reporting.md)は、bankと独立fit/sampleの設定、保証None、
対角1e-6のcovariance regularization、丸め・bootstrapの具体的反例と定数出力例外を記します。
MIAのFPR支持数/区間scope、AIA nonmember誤差、一般の下流utilityを別claimとして報告し、
未実測欄は未実施を保持します。固定公開mの解析モデルとbankのm=n/共有RNGは区別します。
P01の隣接対整合とP03の条件付き会計は機構/RNGのDP証明・実行・認定ではありません。
source・全params・可視入力・unit/adjacency・完全公開transcriptを各claimへ結び、
旧report/checkpoint/receiptを補完・再署名せず、未評価方式は実理由と次の検証条件を残します。


## Donor Q と matching の条件（L04-W01）

[donor方針](aia_donor_policy.md)は既存[PairSpec](aia_pairing.md)とX03-W03の変数を再利用する。
無作為、known列条件、clinical、評価者秘密条件は別Qであり、matchingによる性能向上を前提にしない。
現runtimeはaligned_control_positionだけを受け付け、新Qの文書化は接続承認ではない。
age幅・sex/event実列・B由来rare範囲・候補確率・再利用と処理順は両腕作成前に固定し、
候補0はno_donorとして全target台帳に残す。全target平均と共通支持上の条件付き平均を区別する。
必要列を欠くprofileだけを不適用とし、欠けたclinical値を生成しない。age/sexだけの別Qや
無作為Qはそれぞれの権限・schemaで保持する。秘密Qはquery Y、私有ID、donor rosterや
confirmation labelをattackへ渡す許可ではない。両腕generatorはDに応じて別fitし、
attack/前処理/rarity学習物と選択規則は許可資料から固定してconfirmation結果を戻さない。

## V04-W01: AIA の観測 truth と推定対象

[AIA estimand sidecar](protocols/aia_estimands.md) は、観測 Y、記録された event indicator、潜在 T、
event/censor の role、QI 派生量と loss の意味を区別する研究宣言仕様です。既存 AttributeTask の
`target` / `known_columns` と通常の点予測・採点 API は保持します。未観測 T の full-cohort
MAE/RMSE は採点不能として支持・理由を記録し、観測 Y の点誤差は別 claim の proxy と明示します。
観測 Y や event の評価はそれぞれ観測可否と権限で判断し、打切りの存在だけで一括拒否しません。
背景予測、B と B+S の差、train/control の差、同一 x の replace-one 差は別 claim ID にします。
この文書・有限例は clinical owner、潜在真値、実人物の独立性、method 接続の承認を補完しません。

## Selector目的・重み・score scale（AC03-W01）

[selector目的の独自spec](selector_objectives_v2.md)は、現在のselection-world AUROC教師、world等重みridge、release全体の先頭argmax、native score返却を記録します。低FPR教師はselection内でsource非重複のutility-calibrationとutility-evaluationを使う別の将来契約です。人口平均回帰とnative/固定selection-tail変換を別settingとし、教師用閾値と通常calibrationの最終arm閾値を区別します。

目的・重み・変換・支持/精度/FPR受入policyは事前固定し、confirmation truthを教師・変換model・採用目的へ戻しません。支持不足/交差は理由付き停止とし、確認から補充しません。この文書追記はselectorの実装・学習・性能検証を行わず、既存API/値/guard/旧runを変更しません。

## 転移軸の意味と同値性（R01-W01）

[転移軸 v2 の意味契約](transfer_axes_v2.md)は、family キーの未知性を機構・実装・parameter・law・corpus・draw の未知性から分け、同値性と独立性の根拠を評価者の台帳へ記します。現行 v1 の unseen_family は開発 role とのキー非交差の検査であり、この文書追加で機構の未知性を確認済みにしたり、world 別 count や新しい可視入力を受理したりするものではありません。

人数 n と相対 release 量 ρ=m/n の科学的座標、および実 count n,m,b を併記し、ρ 固定で n,m を比例変更する比較と、m 固定で n と ρ が変わる比較を区別します。同 law の独立 draw、同 corpus の再分割、複合 shift、K/過去 label・score の情報差を別に記録し、未確認の同値性・収集由来・権限を推測で埋めません。新 parser/setting の接続は後続の別監査とし、旧 source/run/checkpoint/receipt の意味・bytes は保持します。

## 区間scopeの明示的な読取専用export（Z07-W01）

`generalization.with_interval_semantics(report, statistics, *, query_assumption,
independence_evidence_ref=None)` は、既存reportをdeep copyして区間metadataを追加します。
`statistics` は当該runの保存済み設定から明示的に渡します。このAPIは設定や証拠bytesの
照合を代行せず、その由来を未検証のcaller宣言として記録します。欠けた旧情報を区間端点や
IDから推測して補いません。`rate_interval`、`paired_summary`、`score`と通常のv1出力は変更せず、
既存の区間値・assessment・seal・凍結artifactを書き換えません。後日のsource変更による
旧run再開のhash guardも緩和しません。

metadata schemaは`shadow-zoo-interval-semantics-v1`で、各intervalにconditioned_onの
release/threshold、resampling_unit、cluster_count、confidence、包含/除外uncertainty、
query抽出仮定とreason_codeを持たせます。confidenceは名目のモデル水準であり、coverageを
実証した値ではありません。`query_assumption`は`fixed_finite_census`、
`iid_bernoulli_model`、`unknown`のいずれかを明示します。抽出仮定の確認はこのAPIの外の責務です。

**固定RでFP 2/100のcaption例。** 固定した一つの観測release Rと事前校正済み閾値について、
100件の固定有限nonmember queryのFPが2件なら経験率は2/100です。全100件を全数とする解釈では
query抽出の不確実性はなく、Wilsonは独立Bernoulli抽出モデルを仮定した場合の参考区間です。
この参考値はrelease再生成、閾値の再推定、人口再抽出、未知人口のFPR保証を含みません。
区間式は[NIST §7.2.4.1](https://www.itl.nist.gov/div898/handbook/prc/section2/prc241.htm)の
Wilson score inversionに対応します。exact binomial区間やadjusted Waldへの変更ではありません。
空のquery支持は従来どおり区間nullで、追加理由は`insufficient_support`です。

**人口対差のcaption例。** 各declared population内で、各armの観測release値を等重み平均し、
その平均のdirectとの差を作ります。外側bootstrapはこの人口対差を人口ごと等重みで再標本化します。
release数が人口ごとに異なっても人口の重みを延べquery数やrelease件数へ置き換えません。
同じ人口へのseed/release追加はcluster_countを増やしません。declared population IDは独立性の
証明ではなく、独立性証拠のpath/hash/bytes refは別欄です。refを渡してもこのexportは証拠bytesを
検証せず、`population_independence_verified_here=false`を保持します。

このbootstrapは各人口の観測release集合・観測平均と固定済み閾値に基づきます。閾値再推定と
人口内release再生成を別層としてresampleしたり、人口効果とrelease noiseを分散分解したりしません。
実現release noiseは観測人口対差のばらつきに混在し、bootstrap幅へ寄与し得ます。
例えば観測対差が[-a,+a]なら、2人口から2回復元抽出する全4組の平均は[-a,0,0,+a]です。
a=1/4で名目confidence=1/2なら、この4値のlinear percentile端点は[-1/16,+1/16]です。
少数clusterの名目coverage、人口独立性、DP保証、未知人口への確率保証は成立済みとしません。

既存assessmentは保持します。追加`reason_code`は、必要cluster数を満たさないか区間がnullなら
`insufficient_support`、cluster受入後に幅だけが上限を超えるなら`insufficient_precision`、
幅が上限と等しい場合を含めて受入可能なら`sufficient_support_and_precision`です。
したがって旧assessmentが`insufficient_support`であっても、理由が精度不足かを区別できます。
1clusterには人口区間を付けず、区間幅を計算できない場合のprecision_sufficientはnullです。

`attribute_evaluation.with_interval_semantics(report, *, query_assumption)` は、旧AIAの
`interval=null`と`interval_reason=record_partitions_not_independent_populations`を保存し、
`reason_code=insufficient_support`と同じ詳細理由を追加します。fold/record partition数を
独立人口数へ変換せず、confidence・cluster_count・resampling_unitはnullです。
空支持のloss null、numeric/categorical、row/groupの既存値も変えません。
出力は読取専用の新しいdictであり、元reportやartifactへの書戻し・公開を行いません。
