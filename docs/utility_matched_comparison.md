# Utilityを揃えた比較の事前登録（S04-W01）

Zoo独自の研究protocol `zoo-utility-matched-comparison-paper-v1`。
原S04-W01の全3steps・2受入・静的validationと互換/監査/リスクを保持する。
完全な観測utility一致を達成したこと、同等性selector/validator/CIを実装したこと、性能・安全性を認定したことは意味しない。
実データの値・実用途のδ・科学的合否は未提供/未実施。本書の数値は元計画又は明示した人工紙上例だけである。

providerは原hard依存S02-W01の受理済み私有候補で、固定release/生成process、権限、量、query/source identity、
人口と反復、selection/confirmationを分ける契約を引き継ぐ。providerの実公開・台帳記録はROOTが別に扱う。
S02の既存receipt/source observationを現在の全source不変の証拠として再使用しない。
現在sourceは新しい狭いread-only captureへ固定し、ROOTのsource179/B05 holdに対して実行承認を追加しない。

## 比較する三つの質問

| protocol view | 選択/比較の対象 | 結論の範囲 |
|---|---|---|
| A 用途制約付き選択 | 開発側で固定した基準損失ベクトル、δ、群制約をV_gで満たす候補から、事前privacy規則で選択 | 選択時の制約充足と、別Tでの制約再現を別に報告。完全一致とはしない |
| B 計算/公開量固定の全曲線 | 事前に固定した計算予算・公開行数又はbytes・用途の全登録設定 | utilityを揃えた効果ではなく、その予算で得られたprivacy/utility曲線。失敗・欠測も残す |
| C 近接utility範囲 | 宣言したutility band/共通supportの範囲内で、外挿せず比較 | 重なりがなければno_overlap。都合のよい人口/queryを事後除外して重なりを作らない |

同じ結果をA/B/Cの別名で使って結論を強めない。比較ID/estimand/type/登録band/coverageを別に持つ。
S02のfixed_releaseではS/query順を一致させる。generator_processではS差は処置だが、比較するT/対象query/metricの対応が必要である。
全曲線の各pointは設定・量・cost・人口支持を持ち、観測gridを超えるcurveや最適点を計算済みとしない。
行数固定とbytes固定は別estimand。量/計算予算固定を、患者情報量又は同等utilityの認証へ変換しない。

## V_g閲覧前の登録カード

次の項目は実設定で明示する。unknownは理由と次資料を残せるが、選択/合格の空欄として通さない。
現時点では実用途の許容差とprivacy選択重みはnullであり、候補の科学的合否は未判定である。

| field | 事前に固定する意味 |
|---|---|
| question/task/game | S02 comparison_type、用途ID/目的、target/X/予測時点、utilityとprivacy各game、符号/単位/metric版 |
| reference | baseline arm/固定実装又は事前基準u*、評価集団、比較対応。観測後の最良基準へ置換しない |
| main loss | lossの向き・分母・対象row/query/person/group、curve座標、必要なら明示単位換算 |
| claim type | equivalence又はnoninferiority。両方を報告するなら別claim ID/別判定 |
| delta | metric/群ごとの非負有限δ、単位、domain決定者・根拠・許容する悪化。CI幅やp値から選ばない |
| group constraints | 事前定義群、membership/overlap、必要metric/支持、worst-group等の集約。平均合格だけで免除しない |
| population weights | 対応人口/対象source、人口内平均と外側weight、transport/case-mix、共有source graphと独立単位 |
| interval plan | 比較差の対応CI、confidence/multiplicity、sampling/cluster/校正scope、支持/precision不足の扱い。実方法は将来監査 |
| candidates and budgets | 全登録候補・params・source/audit refs、生成/公開量、learner/attackのfit/tuning/label閲覧・再適応予算 |
| selection policy | feasible集合からのprivacy比較規則、ties、追加cost基準、全候補の記録、空集合/未完了の扱い |
| close-range view | utility band、overlap定義、共通query/人口・coverage、補間を使うならその新仕様と監査。既定は観測点外の外挿なし |
| temporal seals | 登録hashとV_g最初の閲覧、selection seal、T予測seal、T truth開封、確認後の変更履歴 |

δの単位は主損失と同じである。MAEとRMSE、accuracyから変換したerror、raw AIA loglossとutility-clipped logloss、
臨床便益は別metric/単位/政策であり、同じ.02で一律の意味を持たない。
実臨床domainを本書で選ばない。S01-W03の原workはdomain定義/採用原典/第三者review/数値例照合が未完了であり、
clinicalのδ/endpoint/horizon/介入重みはpending_domain_spec又はpending_referenceのまま。
それは一般utilityや他の研究の着手条件ではない。

## 悪化差と二種類の判定

主損失Lは小さいほど良い規約にそろえ、candidate cとreference rの悪化差を
`d=L(c)−L(r)`とする。d>0は悪化、d<0は改善。
accuracy等の大きいほど良いscoreを使う場合、例えばerror=1−accuracyへ明示変換すると
`d=accuracy(r)−accuracy(c)`。raw scoreの同符号差をそのまま使わない。
S02の正改善gainは逆符号`gain=L(r)−L(c)=−d`であり、field/定義変換を記録する。

同じ対応対象・人口weight・metricで推定したdの区間をI=[l,u]、登録δ≥0とする。
ここでの境界は閉区間で、epsilonによる自動移動をしない。

| claim | 充足 | 明確に許容外 | 不確実 |
|---|---|---|---|
| equivalence | −δ≤lかつu≤δ（I全体が[-δ,δ]内） | u<−δ又はl>δ（I全体が帯の外） | それ以外の境界交差はinconclusive |
| noninferiority | u≤δ（悪化の上端が許容内） | l>δ | それ以外はinconclusive |

値やp値の非有意だけで同等とはしない。二つの別区間が重なるだけでも、対応差区間の同等性にはならない。
区間が得られない/支持不足/仮定未確認ならこの表で合否を推定せず、理由付きnullである。
負のδ、単位/方向不一致、l>u、NaN又は不正なfinite値を合格にせずinvalid_contractとして残す。
片側上限や無限端点を持つ手法を採る場合は、そのcoverage/境界/判定の別仕様と監査を登録し、
下の有限紙上fixtureを実CI手法の選択や数値実装の証拠としない。
原受入の「許容差外」は選んだclaimの許容集合外を指す。大幅な改善はnoninferiorityを満たし得るが、
対称equivalenceには適合しない場合がある。同じpassへ混ぜない。
δ=0ではequivalenceの許容集合は{0}となる。これは人工境界仕様であり実用途への推奨ではない。

### 紙上参照（実験ではない）

| ID | δ | 悪化差区間/状況 | equivalence | noninferiority |
|---|---|---|---|---|
| original.within | .02 | [-.01,.01] | equivalent | noninferior |
| original.cross | .02 | [-.01,.03] | inconclusive | inconclusive |
| original.outside | .02 | [.03,.04] | constraint_not_reproduced | constraint_not_reproduced |
| boundary.closed | .02 | [-.02,.02] | equivalent | noninferior |
| boundary.upper | .02 | [.02,.02] | equivalent | noninferior |
| boundary.cross_upper | .02 | [.02,.03] | inconclusive | inconclusive |
| improvement.outside_band | .02 | [-.04,-.03] | constraint_not_reproduced | noninferior |
| improvement.cross_lower | .02 | [-.03,-.01] | inconclusive | noninferior |
| zero.delta | 0 | [0,0] | equivalent | noninferior |
| missing.interval | .02 | interval=null/未算出 | insufficient_support等の理由付きnull | 同左 |

最初の3例は元S04-W01の指定fixtureであり、.02が実domainで妥当という根拠ではない。
後続例は閉境界とclaimの差の独自有限参照で、数値ライブラリ/CI/モデルを実行していない。
向きの人工例: reference accuracy .90、candidate .88ならerror .10対.12、悪化差+.02。
reference MAE2、candidate MAE1なら悪化差−1、正改善gain+1。異単位の.02と1を同じ制約へ合算しない。

## 人口、control、群と閲覧権限

| role | 許可用途 | 確認に持ち込まない情報 |
|---|---|---|
| D/B・S又は許可real_train | 生成器・各utility armのfit、宣言前処理 | 元Dを許可されていないS-only learnerに追加しない |
| V_u | 宣言した下流model/calibrator/hyperparameter調整 | 実validation利用を隠してpure TSTRとしない |
| V_g/selection | 登録δ/群/weight/比較基準で設定選択、privacy選択規則の適用 | T truth又は将来の確認結果を教師にしない |
| T.X | selection seal後の同じ順序付きqueryを予測、全arm予測seal | T.truth/endpoint/将来列をX又は選択featureへ渡さない |
| T.truthと評価者私有来歴 | seal後の確認制約とprivacy/utilityの採点 | 同じTで別候補へ切替、δ・weight・群・metricを更新しない |

utility用の独立control TはAIAのtarget置換donor/controlと別roleである。
共通評価人口/query/target/X/metric対応を各候補に固定し、設定ごと違うcase-mixや難しい人口の除外を隠さない。
患者/施設/世帯/時点/source共有と独立性はowner来歴を要し、宣言IDだけで実人口を認定しない。
同一corpusの再分割はcorpus条件付き。fit/sample/query反復は人口内に置き、生成行数/seed数を人口nへ加算しない。
人口p0の反復差[0,2]→平均1、p1差[4]→平均4、等人口平均2.5というS02原仕様の人工例を参照する。
外側重みを1:3と事前指定すれば(1+3×4)/4=3.25で別estimand。等world、等人口、等recordを黙って入れ替えない。
source共有成分を外側clusterにするか、独立性未確認として人口間区間を未算出にする。

群constraintは全体平均の代わりに消さない。事前に登録した全必須metric×群について値/支持/区間/判定を残す。
同じqueryでprivacyとutilityを選ぶと相関も選択に入る。情報権限と多指標/multiple candidate選択を事前に記録し、
選択時CIを無条件の確認CIや全候補同時保証と呼ばない。CI方法、同時性、支持/幅の実閾値は未選択ならnullと理由を持つ。
weightsや参照資料の正当性はhash一致だけで認証しない。

## 選択失敗、重なりなし、確認での非再現

選択receiptは登録候補全件、params/source、metric/群/δ、V_g値/区間/支持、feasible可否と理由、
privacy選択規則/単位/向き/同点rule、実閲覧/調整budget、selection ID/sealを残す。
feasibleの確定した候補がなければ`no_feasible_configuration`でwinner=null。
全候補が不確実/未完了/無効の場合もwinnerを捏造せず、それぞれの理由とcoverageを保持する。
least-violation等を研究するなら別の事前目的/claimであり、制約合格candidateへ読み替えない。

view Cで登録utility領域に共通対象/重なりがないときは`no_overlap`。
空の共通領域、選択不能、支持不足、実装failureは違う理由であり、性能0/安全bestに変換しない。
比較できない範囲を外挿せず、view Bの計算予算固定/全曲線を別結果として残す。
観測utilityだけで人群を選ぶと人口構成が設定と結びつくため、重なりviewの対象/weight/coverageも登録時に定義する。

Tでの確認は固定した選択IDについて`assess_constraints`する別段階で、再選択ではない。
区間が許容外なら`constraint_not_reproduced`、境界交差なら`inconclusive`。
確認で非再現でも同じTで別IDに自動切替せず、選択IDと元結果を残す。
後からδ/群/基準/weightを変える場合は親plan/閲覧記録に結ぶ新batch・新確認条件とし、元確認を上書きしない。
T truthの変更で採点/判定が変わり得るが、同じV_gと固定設定で選択IDは変わらないという将来受入を保持する。
以上はS04-W02で実装する契約であり、本書が現在のcallableを実装又は試験した意味ではない。

## 現実装、由来、互換と監査

本仕様の起源はZooの原S04-W01とS02/S01契約・原統合packageであり、外部同等性検定packageの無変更再現ではない。
既存release_studyはB由来encoding、Ridge(alpha)/LogisticRegression(C)の点予測とcontrol採点。
alphaとCの同じ数値は同じ正則化強度/費用を意味しない。
generalization.paired_summaryのMIA人口内平均/bootstrapをutility同等性selectorの実装済み証拠に転用しない。
現selection-world AUROC教師、AC03の独立utility-calibration由来TPR教師、utility同等性/非劣性は別estimand IDである。
共通descriptorを使っても分母/校正source/重み/native-vs-tail変換を共有済みとしない。AC03原workはこの文書で完了しない。

原package WP-search_objectives-02はAC03-W01とS04-W01の固有要件を保持する。
後続select_feasible/assess_constraintsはS04-W02正本、CI/人口対応はS02-W02等の担当、GP提案器は別責務。
新しい第二selectorや別の比較計算を文書unitで追加しない。
将来の票は原spec/paper/code URL/revision/hash、reviewed symbols、全具体params、入力権限、前処理/fit/predict、
式/向き/分母/尺度/ties/NA/fallback、依存lock/helper closure、差分、未解決事項/次条件を持つ。
静的未解決の数値/backend/lifecycle/interfaceは動的監査後に接続する。文書audit.required=falseを監査免除へ転用しない。

既存release_study.run/validate_config/_downstream、release-study CLI、generalization-v1の厳格fields/返値を変更しない。
凍結run/checkpoint/audit receiptを変換せず、変更sourceで旧anchorを再開せず元snapshotを使う。
追加schema/新設定は明示版・新runのみ。旧artifactを新監査合格へ書き換えない。
未評価機構は実理由と次のsource-bound review/実行条件を持つ。
平均成績を理由に新機構登録を待たせず、新batchへ設定を追加できる。catalogに数量上限はない。
開いた評価batchの仮説/入力を固定し、確認済みbatchへ設定を後付けしない。

## 文書用登録template

以下は有限native JSONの紙上templateで、runtime schemaや実domainの確定値ではない。

```json
{
  "schema_version": "zoo-utility-matched-comparison-paper-v1",
  "comparison_id": "utility.constraint.pending",
  "view": "constraint_selection",
  "comparison_type": null,
  "task_metric_reference": null,
  "claim_type": null,
  "deterioration_difference": "candidate_loss_minus_reference_loss",
  "reference_and_units": null,
  "delta_by_metric_group": null,
  "domain_delta_authority": null,
  "group_constraints": null,
  "population_weights_and_source_graph": null,
  "interval_confidence_multiplicity_support_plan": null,
  "candidate_roster_source_and_budgets": null,
  "selection_privacy_rule_and_ties": null,
  "overlap_band_coverage_policy": null,
  "Vg_viewing_and_selection_seals": null,
  "T_prediction_and_truth_opening_refs": null,
  "winner": null,
  "actual_value": null,
  "status": "not_evaluated",
  "reason": "Actual task, domain tolerance, data permissions and audited workflow not supplied",
  "next_condition": "Bind the pre-Vg registration, source and population evidence before separately audited selection and confirmation",
  "method_connection_approved": false
}
```

私有受入mapは原全文、全setting、手計算、実sourceのhash/実CPython AST、S02providerの凍結版を結ぶ。
記録template/紙上判定の受理を、実world独立性、臨床便益、privacy優越、DP又は実用途のδの妥当性へ換算しない。
