# 経験校正と移送先FPRの契約（C01-W01）

本書はZoo独自の評価契約であり、既存generalization v1の意味を記録する。
計算・routing・seal・既存reportを変更せず、論文の再現、新たな方法接続、母率保証、
実人口への移送性能を認定しない。v2の校正game・権限・unitの正本は
C04-W01の `calibration_protocol_v2.md` と対応specで定める予定である。
その作成前に、本書からv2 configや未実装policyが利用可能とは読まない。

## 率と条件を固定する

一つのarmと校正scopeについて、可視score関数・向き・前処理state、背景、
生成/攻撃のfit model、観測release、校正非member配列、target_fprを固定する。
校正配列から得た閾値をtとし、陽性はscore > tである。同値は陽性に含めない。
`target_fpr=α` は経験higher分位点への入力であり、確認releaseの母FPRがα以下である
という統計保証は現行の実装・検査からは確立していない。

Cは校正側の非member score取得設計、Wは確認release wの非member query取得設計とする。
Q_c、Q_wをその設計で定める新しい非member Xの法とし、人口・時点・前処理・release条件を添える。
校正が複数worldのpoolなら、Q_cの混合比も宣言する。単純な独立同分布を自動仮定しない。
以下のp_c、p_wは、取得設計と固定されたscore/tを評価する概念上の率である。
校正標本から選んだtにも条件付けるが、これは同じ校正標本の再利用を独立な検証標本へ
変える操作ではない。実データではこの二つの母率は通常未知である。

| 記号 | 対象、分母と固定条件 |
| --- | --- |
| p̂_c | 校正非memberのうちscore > tの件数 / 校正非member延べ行数n_c。閾値作成に用いた同じ標本上の経験率 |
| p̂_w | 確認release wの非memberのうちscore > tの件数 / そのreleaseの非member行数n_w。全予測・閾値seal後にtruthを使って計数 |
| p_c | Q_cについてのPr(score_c(X) > t)。固定した校正側score機構と閾値に対する率 |
| p_w | Q_wについてのPr(score_w(X) > t)。確認release・fit/背景/前処理を固定した率 |
| μ̂_pop | 宣言人口pごとに観測releaseのp̂_prを均等平均し、さらに人口を均等平均した記述量。母人口への推論には別途抽出・独立性の根拠が必要 |

率は無次元で、差の符号は確認側−校正側とする。率のpointと不確実性のscopeを別に記録する。
人口ごとのrelease数が異なるとき、μ̂_popは全query又は全releaseを一括した率と一般には異なる。
現行summaryの独立unitは宣言populationである。ID宣言やsource非交差だけでは実際の収集人口の
独立性を証明しない。独立単位契約（親ワークスペース資料、未同梱: `../../../docs/pwscup2026/protocols/zoo_inference_20261018.md`）
に従い、query/record/person/corpus/draw/fit/sampleと共有祖先を別々に棚卸しする。
このrepository内リンクはソース配置での参照であり、wheel内から外部文書を同梱する約束ではない。

## 差の三項分解

固定した同じt、arm、scopeについて、次の恒等式が成り立つ。

p̂_w − p̂_c = [p̂_w − p_w] + [p_w − p_c] + [p_c − p̂_c]

第一項は確認側の有限標本誤差、第三項は閾値を選んだ校正標本側の経験率と母率の差である。
第三項を独立な固定閾値検証の誤差と同一視せず、校正選択を含む依存を残す。
中央項は固定条件下の移送差であり、一つの因果原因の推定値ではない。
両端の誤差も共有query・共通祖先・同じ校正tを通じて依存し得る。

fit RNGが変われば生成modelや攻撃modelが変わり、sample RNGが変われば同じ生成modelからの
releaseが変わり得る。いずれもscore関数又はその入力を通してp_wやp_cを変える。
人口/収集時点/分布の差はQを、前処理state・未知カテゴリ・丸めやbackendの差はscore機構を
変え得る。これらの寄与を分離したと主張するには、一因子を変え他を固定した別conditionが必要である。
現行world.seedはpartitionのpermutation、fit、sample(seed+2)へ関係し、query shuffleはseed+1である。
seed値を変えただけでfit/sample/人口差が別々に識別されたとは報告しない。
同じlawを別seedで生成した反復、固定corpusのsource再分割、共有queryの再採点、
bootstrap draw数を独立収集人口数へ換算しない。

### 固定scoreによる手計算

これは実人口の観測結果ではなく、式の意味だけを検査する有限の人工例である。
校正非member配列は[0,1,2,3,4]、α=1/4とする。higher分位点はt=3、strict >の
校正FPは1件なのでp̂_c=1/5となる。確認非member配列は[0,1,2,4]、FPは1件でp̂_w=1/4。
score法Q_cを[0,1,2,3,4,5]の一様分布、Q_wを[0,1,2,3,4,5,6,7]の一様分布と宣言する。
上記配列はいずれも各法の取り得る一標本であり、法の全支持とは区別する。
固定t=3ではp_c=2/6=1/3、p_w=4/8=1/2である。

| 項 | 正確な有理数 |
| --- | --- |
| p̂_w−p_w | 1/4−1/2=−1/4 |
| p_w−p_c | 1/2−1/3=1/6 |
| p_c−p̂_c | 1/3−1/5=2/15 |
| 三項の和 | −1/4+1/6+2/15=1/20 |
| 直接の経験差 | 1/4−1/5=1/20 |

この例でp_w=1/2とα=1/4は異なる。有限配列の恒等式確認は、移送先母率の上限や
区間の被覆率を検証した実験ではない。手計算のFraction照合は監査receiptへ保存する。

## 現行経路と全宣言setting

`generalization.calibrate`はcalibration roleのlabel=0のscoreをscope×armへ連結する。
非member延べ行数、source query IDのunique数、宣言人口数を別々に保存し、
unique化した配列や人口等重みへ閾値計算を変更しない。scopeは次の二つである。

| protocol | calibration pool | 確認閾値keyと権限 |
| --- | --- | --- |
| family_unknown_transfer | 校正worldをglobalへpool | global×arm。同じarmの全確認worldに同じt。evaluator-only family/populationをroutingに渡さない |
| family_known_audit | family別に校正worldをpool | 既知family×arm。確認familyに校正が必要。未知familyへglobal fallbackを暗黙追加しない |

両protocolともarmはdirect/single_world/multi_world/learned_selectorの4つで、全8組を
静的照合した。higher分位点、native score尺度、strict >、固定校正、確認truth未使用が共通である。
一部のfamilyだけを読んだことを全family設定の監査とは呼ばず、各実runのfamily/params/入力hashは
そのplanに固定する。`calibration_support_sufficient`はunique件数の事前下限との比較であり、
母FPRやi.i.d.性の保証検査ではない。旧 `runner.calibrate` は別経路であり、fit役割のAUCによるmethod選択と
calibration splitのfamily×method非memberpool、`family_known_research_calibration`を保持する。
旧runnerのgroup設定があれば既存membership_inputsの集約を通る。本書はそのunitをrowへ読替えず、
generalization v1のrow train/test制約も拡張しない。

`generalization.paired_summary` はaxis×familyごとに同じ宣言人口内の観測releaseを平均してから、
arm−directの人口差を人口等重みでbootstrapする。校正scoreやt、生成/攻撃fit、queryを再抽出せず、
再fit/recalibrationも行わない。少なくとも二つの宣言人口がなければintervalはnullである。
release条件付きWilson区間は別の診断で、rowの独立性・抽出法等の妥当性を追加認証しない。
B02の明示API（親ワークスペース資料、未同梱: `../../../docs/pwscup2026/protocols/zoo_inference_20261018.md`）も固定fit hashesと
校正sealを条件とし、既存summaryを置換しない。B02はquery/person/releaseを再抽出せず、
宣言ID整合の検査を物理的独立性の認証へ変えない。

通常のgeneralization実行はtrusted function argumentsの境界であり、OS隔離を実装していない。
artifactのhash/anchorは内容・来歴照合であって、悪意ある同一processからtruthを隔離する証明ではない。
旧runnerのgenerate/predict workerの隔離条件とそのscopeは別契約として維持する。

## 確認truthと別分析の境界

開発fit/selection labelは許可された学習にだけ使う。calibration非memberのtruthは全予測seal後に
閾値算出へ使い、confirmation truthは全予測と閾値sealの後にscore段階で初めて開封する。
確認labelを使った閾値更新、最良運用点選択、既存校正sealの書換えはこの契約には含めない。
開封後の確認ROCやshift診断を行う場合も説明用の派生analysisとして元sealを保存する。

校正取得も変動させる推論は、固定校正の推論と異なるanalysis ID・新しいoutput rootで登録する。
元plan/report/prediction/threshold sealの親hash、校正sourceと非member権限、
独立性/共有祖先の根拠、校正取得の抽出unit、fit/sampleの固定又は変更、再校正の各replicate手順を
その分析へ明示する。別校正再取得は独立sourceを用いる設計とし、未知の独立性はunknownと残す。
確認labelを新校正標本へ移用せず、選択を変えるなら新しい確認batchを用意する。
本書はその再取得engineを実装せず、現在のbootstrapに校正不確実性を含むと表示しない。
旧sourceのcheckpoint/receipt/sealは保存環境で再開し、新しいbytesは新run/planへbindする。
派生artifactには親hashを持たせ、旧artifactのin-place変換や既存guard緩和を行わない。

## 保持対象の既存検査と静的監査の限界

以下は実在する `tests/test_generalization.py` の関数名であり、本作業ではsourceを読み取って
検査意図を照合した。再実行、新しいtest追加、method実行、原データ取得は行っていない。

- `test_learning_and_confirmation_truth_have_separate_permissions`：校正・確認truthの開封前sealと人口数。
- `test_confirmation_permission_is_rejected`：確認labelを学習権限に入れない。
- `test_unknown_protocol_excludes_family_from_predictions_and_calibration`：global scopeと未見familyの分離。
- `test_known_audit_uses_explicit_known_family_protocol`：既知family scope。
- `test_evaluator_family_identity_does_not_change_unknown_predictions`：private family/population変更が未知family予測を変えない。
- `test_repeated_releases_are_averaged_inside_population`：3宣言人口×4releaseで12release/3cluster。
- `test_same_population_cannot_be_counted_twice`：同じdataset specを別人口名へしない。
- `test_same_records_cannot_cross_training_confirmation_roles`：role横断source再利用を拒否。
- `test_completed_resume_reuses_models_without_reopening_truth`：完了後の再開でtruthを再開封しない。
- `test_corrupt_model_or_prediction_rejected` と `test_changed_dependency_and_adapter_version_reject_resume`：改変や依存変更を既存runへ混ぜない。
- `test_ties_and_empty_rare_support_remain_explicit`：全同点のstrict >と支持ゼロのnull。

文書・source・lock・全8protocol×arm setting・旧runner境界・既存検査名のhashをC01-W01の
静的reviewへ束縛する。Zoo独自の記号定義と有限算術の検証であり、外部原著をこの仕様の出自に
割り当てない。実装変更や新しい保証付きpolicyの接続には、その原典/原実装、全settingと
変更sourceの再レビューを後続unitで行う。未実装案は資料・権限・実装の実際の不足と次の実行条件を
保持し、現在の案の成否を新しい案の実行条件へしない。
