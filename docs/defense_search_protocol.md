# Empirical minimaxと外部確認のgame（S06-W01）

Zoo独自の紙上研究protocol `zoo-defense-search-paper-v1`。
原S06-W01の全3steps・2受入・役割別research validation、互換/監査/リスクを保持する。
有限attack bankの最大観測riskをutility制約下で研究する設計であり、防御学習/controller/metricを実装した成果ではない。
実際のθ、attack artifact、データ、値、危険水準、domain重み、最適解は未提供/nullである。

前提はS02-W01の公開比較契約と、独立QA受理済み私有S04-W01の同等性/非劣性契約である。
S04の実公開・台帳記録はROOTが別に扱う。providerのfield/原受入を削らず、固定S対比と生成processを区別する。
本仕様のpublic applicationとledger completionはROOT専有。source179/B05 hold又は並行writerの追加sourceに対する実行承認を加えない。

## 研究対象と有限集合

登録した設定θごとに、game g、metric m、権限policy、校正policyが対応する有限attack setting集合Aを記す。
各settingはmethod名だけでなくsource/学習済artifact/params/preprocess/fit-predict/seed・入力role・予算・出力scaleを持つ。
θには生成器版/params、Dと前処理、fit/sample別event、公開総量/history、可視metadataと許可budgetを対応づける。
既存trained methodのartifact不足を別algorithmへ呼び替えない。audit未完は未実行とし実理由と次条件を残す。

`max_observed_bank_risk`は、同じ定義/方向/game/対象集合の正常な観測値の有限集合内最大である。
別gameやunitの生値を混ぜず、各game/metricのrisk vectorとして報告する。
全登録必須cellが完了する前のobserved-subset maxはcoverage付き記述値に限り、θのcomplete riskや安全bestとしない。
有限maxは全攻撃に対する上界、未知攻撃への保証、母riskの上限、DP、global minimax解、学習の収束証明ではない。
開発集合上の最良θは探索した設定とattack適応に条件付いた結果で、Θ全空間の大域最適やsaddle pointとはしない。
未知attack・新機構は既存attackの成績に関係なく登録し、固有の原仕様/監査/権限/資源条件を満たして新batchで研究できる。
catalogに数量上限を設けず、固定するのは開いた評価batchの仮説・入力・設定集合・分析規則である。

## Risk vectorの意味と方向

最小化するrisk componentは「攻撃成功が大きいほど高risk」という向きで事前に定義する。
下表には元の観測値とoperating-point診断も併記しており、全行をそのまま最小化する意味ではない。
特にobserved FPRと支持数は校正・比較適格性の診断で、単独の防御最小化目的ではない。
raw AIA lossは小さいほど攻撃良好の元尺度として保持する。目的に使う場合はrisk=-L等の符号変換を別metric IDで事前登録する。
未変換raw lossを「大きいほど攻撃成功」のrisk maxへ混ぜず、元値・分子/分母・unit・変換と符号を保存する。

| slot | 定義・方向・支持 | 主張しない対象 |
|---|---|---|
| MIA TPR@calibrated target FPR | calibrationで登録αを使い閾値を固定、確認TP/member支持。大きいほど識別成功 | observed FPR=α又は母FPR≤αの自動保証 |
| MIA observed FPR（診断） | 確認FP/nonmember支持。校正・operating-point比較の診断であり、単独の最小化riskではない | FPRが小さいだけでattackが適合又は防御が優秀 |
| MIA AUROC補助 | P(score_member>score_nonmember)+.5P(tie)、score向きと両class支持を固定 | 校正低FPR TPRと同じ順位又は保証 |
| AIA absolute loss/accuracy | target/known columns、role、record/group weightingの実L/正答。loss小が攻撃良好 | 背景から既に分かる量と公開増分を同一視 |
| AIA prediction/exposure gain | 同query/target/BでL_B−L_BS、又はH_BS−H_B。正値は公開による予測改善 | 学習への本人包含の因果効果 |
| AIA inclusion gain | P/Q、target/donor、D_minus/D_plusとfit/sample結合を宣言しL_minus−L_plus又はH_plus−H_minus | 通常member/nonmember誤差差、臨床治療効果、DP |

AIAのsigned gainが負でも無断clip0にせず保持する。raw lossをrisk=-L等へ変える場合も別metric ID/scale/方向を事前登録する。
既存旧AIA reportの`paired_loss_minus_baseline=L_method−L_baseline`は上記正改善gainと符号が逆で、adapterで意味を宣言する。
prediction gainとinclusion gainは別risk軸であり、一方の値から他方を埋めない。
nonmember AIA lossを、別target/X/learnerを持つ一般utilityの代用にしない。

各risk軸にgame signature、membership/intervention/score/independent unit、prior、query/source順、
対象population/role、分母・unique支持、希少群支持、定義版、良い向き、状態/理由を結ぶ。
同一αでも実FPRや校正量が違う比較はS02差分表で条件を開示し、同じoperating pointと偽らない。
実FPR不適合時にそのcellを比較可能とするか/inconclusiveとするかの許容差・支持/precision条件は確認前に登録し、
未指定なら適合の合格を推定しない。確認labelで閾値を動かさない。

risk vectorを単一目的にする場合は、各定義/単位変換/normalization・事前weight・選好根拠・欠測/∞政策を独立記録する。
MIA率とAIAのtarget単位のraw損失を暗黙加算しない。許容utility/危険水準を観測後の都合で選ばない。
ここでは単一目的のweightと実危険水準はnullであり、統合順位や防御採用判定を作らない。

## Utility feasibilityと比較条件

S01の用途/arm/task/予測時点、S04の悪化差d=L_candidate−L_reference、δ/群/人口weightを参照する。
同等性は差のCI全体が[-δ,δ]内、非劣性は悪化上端≤δで別claim。V_g閲覧前にδ/基準/群/CI/失敗policyを登録する。
actual domainδは未提供、.02はS04原手fixtureに限る。clinical domain/endpoint/horizon/介入便益はS01-W03原work未完了であり補作しない。
一般utilityの研究はそれを待たない。T.X/target対応とcontrol集団を共通化し、AIA置換donorをutility Tへ再利用しない。
utility infeasible、no_overlap、inconclusive、no_feasible_configuration、未完了は別理由でありrisk0ではない。
全曲線/予算固定viewと欠測coverageを保持し、feasible候補がなければwinner=null。

同一source再分割はcorpus条件付きで、fit/sample/query反復を独立人口nへ増やさない。
元sourceを共有する人口はsource graphの外側成分又は独立性未確認/null intervalへ渡す。
公開行数固定とbytes固定、same fit追加sample/refit/別D、公開履歴、generator既知/未知attackをS02の別軸として残す。
同じutility値だけで権限/調整予算/母対象が揃ったとはしない。

## Defender / attacker / evaluatorの権限

| actor/phase | 許可入力と用途 | 禁止する流入 |
|---|---|---|
| defender fit | 許可Dと宣言前処理、θ、utility用開発資料 | 外部確認truthでθ/clip/辞書/重みを選ばない |
| attack fit/selection | 公開S/history、許可B、可視X/metadata、許可shadow label、明示generator知識/計算budget | private D/model state、私有population/family/source ID、確認truthを勝手にfeatureへ渡さない |
| calibration | 宣言した非member sourceとpolicyに基づく閾値設定 | 確認membership/truthでthreshold再校正しない |
| θ/attack selection | 開発/selection人口の許可観測、utility feasibility、登録privacy規則 | その後のT結果・後から決めたδ/weightsで選ばない |
| external confirmation attacker | seal済みθ/attack設定又は事前保留した別実装attackを、許可S/B/Xだけで適用 | evaluator-only truth/私有pair rosterを受け取らない |
| external evaluator | 権限あるT truthとsource/pair/人口来歴、予測/閾値seal後の採点 | 採点を見て同じ確認内のθ/attackへ再適応しない |

`fit → selection → θ/attack/utility policy seal → confirmation predictions seal → calibration/threshold seal → external truth opening → score`を
採用workflowの実役割に対応づける。校正が確認予測の前後どちらにあるかは固定source契約に従い、
少なくとも全確認予測と閾値がtruth開封前にseal済みであることを確認する。
development、selection、calibration、confirmationのsource/labels/抽出単位/共有graphを明示する。
外部確認は別人口と事前指定した別実装attackを計画するが、別file/seed名だけで外部独立性を認証しない。
実外部人口/権利/別実装artifact/予算が未取得ならその条件はpendingであり、架空の確認済み結果にしない。
API引数の可視境界、hashによるbyte照合、OS隔離/owner認証、科学的独立性を別証拠として扱う。

## Sanity controlsと反証

controlは開発・許可された人工/診断データで定義し、私有Dを誤って公開するための推奨ではない。
各controlも独立settingとして同じ権限・source・分母・RNG/校正・予算・監査を持つ。

| control | 目的と期待の仮説 | 解決しない事項 |
|---|---|---|
| identity/記憶型生成control | 許可toy Dをそのまま又は本人bootstrapで公開する漏洩の強いlawで、対応するmemory/exact-match attackとpipelineが反応するか | 同じ観測をすべての本番生成器の性能へ一般化しない |
| background-only | 同じqueryでBだけから答える。絶対lossとS追加gainを別々に出す | gain0でも背景が秘密targetを既に完全予測できる可能性、包含riskは未解決 |
| constant attack | 全score/予測を同じにする低情報対照 | 低成功だけで防御改善を判定できない |
| independent/null release | 宣言lawでtarget inclusion等から独立なCを対照にする | 有限観測の小gain/低TPRをDPの証明へ換算しない |
| held-out implementation | 選択で使わない別実装attackで条件付き確認する | 有限の別attackを未知全attackの代表としない |

memory attackに許されるquery列はgameに依存する。MIAの許可full recordと、AIAのsecret Yを含まないXを区別し、
control oracleがtruthを持つことを攻撃callableの権限へ流用しない。
leaky controlに期待反応がない場合、role/feature/scale/校正/支持/API/予算/実装を調べ`sanity_check_unresolved`を残す。
原因確認前に低成績の性能結論にも、確認済み実装failureにも決め付けない。
全controlが正常でも、選んだbank/設定/集団の健全性範囲を超える保証は得ない。

反証条件: (i)強いcontrolへの無反応は測定/attack適合性の疑義、(ii)B-onlyで絶対予測が高いなら公開増分と背景説明を分ける、
(iii)総公開量/情報/再適応budgetを揃えた対照で差が消えるならθ固有改善という説明を見直す、
(iv)外部population/保留attackで改善が再現しなければ、その非再現と支持を残す。
これらを見た後の新仮説は別batchで登録し、元確認を後付けの最適化資料として隠さない。

## 低成績とinvalid/failureを分ける

| cell状態 | value | θ/報告への扱い |
|---|---|---|
| audit/source/rights未完 | null/not_executed | 元理由と次条件。別algorithmに代替しない |
| input/game不適合 | null/inapplicable_input | その適用範囲の理由。正常な低riskではない |
| 資源/開発budget不足 | null/budget_incomplete | 実cost/途中stage/残り条件を記録。機構の無価値とはしない |
| 例外/非finite等の数値failure | null/failed_implementation又はnumeric_failure | stage/trace参照/費用保持、θはincomplete_risk、risk0へ変換しない |
| 支持0/独立性不明/校正不成立 | nullと既知分母0又は未知理由 | 未定義rate/intervalを0にしない。適格性/claim scopeを保持 |
| 全必須cell正常で低risk又は差なし | 実観測値/statusと支持を保持 | 性能負結果もそのまま記録。期待改善を合格条件にしない |

planned roster/全observed subset/欠測と失敗を保存し、完了attackだけの最大値で不完全θを安全winnerにしない。
rateの観測0と未実施nullを区別する。定義済+∞のraw logloss等はtyped policyとtagを保持し、未定義/数値例外と混ぜない。
強いattackの原実装/学習artifactが不足したとき、簡単な代替attackの低riskで監査を完了しない。

## 紙上fixture（実測ではない）

| ID | 人工入力 | 期待する記録 |
|---|---|---|
| finite.max | 同game/metric/対象で正常risk [.10,.30,.20] | bank max .30、coverage3/3。他attack全体の上界ではない |
| incomplete.max | 同じplanned bank [.10,null,.20]、nullは例外 | observed-subset max .20を記述できるがθはincomplete_risk、best確定不可 |
| mixed.units | MIA TPR .30とAIA MAE5 | raw max/加算を拒否、別vector・方向を保持 |
| constant.MIA | member/nonmember各50、全score0、threshold0、strict > | TP0/FP0、TPR/FPR0、両classあるAUROC .5。定数attackが弱いだけで防御改善としない |
| background.perfect | 同じtargetでL_B=0,L_BS=0 | 絶対予測良好/gain0を併記。包含効果とDPは不明 |
| signed.AIA | L_B=2,L_BS=1、別包含対L_minus=3,L_plus=2 | prediction gain1とinclusion gain1は別estimand、同じ値だから結合しない |
| support.zero | nonmember分母0 | 分母0を残しFPR=null/insufficient_support、FP0でFPR0としない |
| confirmation.change | 同じselection結果でT truthだけ変更 | θ/選択attack ID不変、採点は変わり得る。再選択なし |
| audit.drift | 選択後にθ/source/audit bytesが変化 | 既存run停止・元artifact保持、新版/source reviewへ |
| new.attack | 未評価attackを追加 | 既存attackの平均成績を条件にせず新batch/監査/固有実行条件へ登録 |

上記算術と拒否は紙上仕様で、scorer/controllerの実行結果ではない。実危険水準/weights/utilityδは決めていない。
定数攻撃の低成功だけで防御改善と判定できないことを独立評価者が、役割/方向/予算/control/反証とともに照合する。

## 適応、所有、監査と互換

θ又はattack設定/特徴/校正/候補選択を外部確認で調整したら、閲覧/決定/parent hashを記した新batchである。
選択後のθ/attack/utility条件をsealし、外部truthから同じprimary analysis内へ戻さない。
新しい設定を開いた確認batchへ後付けせず、元の成功/失敗/負結果を保持する。
source/入力/監査が変わる場合も旧artifactを合格済みに書き換えず、新runで新しいsource-bound reviewを行う。

本protocolの起源はZoo独自のS06/S02/S04と原WP-defense_search-02であり、特定minimax論文やライブラリの再現とはしない。
現release-studyの固定kNN/B対B+S/包含対応とgeneralizationの学習/校正/score、MethodAudits.requireのsource契約を
狭く静読する。構造/source一致は性能・DP・入力権利真正性の証明ではない。
将来のdefense_search.runとplanned→evaluated→selected→confirmed、utility feasibility、game内maxはS06-W02の責務。
X09のB-only/本人なしC/本人ありC/独立Cと独立utilityの分解specを別risk機構へ合併せず、未完成workflowを実装済みとしない。
共通reader/typed contractを利用する計画と現在のprovider callableの実在は別である。

将来の監査票は全θ×attack×utility setting、原著/原実装又は独自spec URL/revision/hash、実source/helper closure/lock、
symbols、入力と前処理、式/分母/方向/scale/ties/NA/fallback、fit/sample/predict役割、material differences、
未解決backend/数値/lifecycle/interfaceの必要動的監査と次条件を持つ。audit.required=falseは文書区分で、feature監査の免除ではない。
本書は既存release_study.run/validate_config/_downstream、release-study CLI、generalization-v1の厳格fields/返値を変えない。
凍結run/checkpoint/receipt bytesを保持し、変更sourceで旧anchorを再開せず元snapshotへ戻る。新schema/設定は新runだけ。
実装の例外、監査不足、性能負結果、未実施を区別し、新機構の研究価値を一つの失敗設定から排除しない。

## 文書用登録カード

```json
{
  "schema_version": "zoo-defense-search-paper-v1",
  "study_id": "empirical.defense.pending",
  "comparison_contract": null,
  "game_risk_vector_definitions": null,
  "theta_roster_source_and_rights": null,
  "planned_attack_settings_artifacts_budgets": null,
  "utility_constraints_and_domain_delta": null,
  "single_objective_weights": null,
  "population_source_graph_query_and_pair_binding": null,
  "fit_selection_calibration_confirmation_permissions": null,
  "calibration_target_observed_FPR_support_policy": null,
  "sanity_controls_and_refutation_rules": null,
  "heldout_population_and_implementation_evidence": null,
  "prediction_threshold_selection_seals": null,
  "observed_subset_and_missing_reasons": null,
  "selected_theta": null,
  "actual_value": null,
  "status": "not_evaluated",
  "reason": "Actual permitted data, attack artifacts, utility domain choices and audited workflow not supplied",
  "next_condition": "Bind all roles/settings/sources and independent review before separately authorized scientific execution",
  "all_attack_bound": false,
  "global_optimum_claim": false,
  "formal_DP_claim": false,
  "method_connection_approved": false
}
```

カードは実API schema又はruntime validatorではない。未知欄を意味推測や数値0で埋めず、取得担当/実理由/次条件を残す。
本単位又はpackage全体の実行承認・臨床妥当性・形式保証はROOTの原work別判断と別の証拠を必要とする。
