# 条件付き校正v2の実行API

C04-W02はZoo独自のC04-W01決定仕様を、明示的な
`shadow-zoo-generalization-v2` 設定と `generalization.run_v2` へ接続する。
既存 `generalization.run` はv1のままであり、新設定は新しい出力rootで実行する。
packageはworkspace研究台帳を読み込まない。v1 checkpoint・receipt・sealの変換は行わない。

`calibration_protocol.py` がvalidator、scope key、routing、PolicyResult、v2の
prepare/calibrate/score/runを所有する。generalization側の新関数はdelegateである。
`prepare_calibration_v2`、`calibrate_v2`、`score_v2` は段階実行にも使える。
独自registryを用いた場合はcalibrate/scoreにも同じregistry/learningを渡す。
通常のrunはこれらを引き継ぐ。

## 入力と権限

v1 rootのfield集合へ `calibration` を加え、schemaだけをv2へ変更する。
calibration blockの必須field集合は受入済みC04-W01の16fieldと同じである。
`routing` は `columns`、`strata`、`families`、`permissions` は
`owner_evidence`、`authority`、`revision` の閉じた集合を持つ。
source_bindingsはname、絶対path、sha256、bytesの組である。
owner JSONを同一の捕捉bytesからhash検証・parseし、その権限と設定を照合する。
これは提出されたowner資料の内容固定であり、外部の発行主体の真正性や統計的独立性を認証しない。

owner資料のschemaは `shadow-zoo-routing-owner-evidence-v1`。
authority、revision、visible_columns、public_families、calibration_nonmembershipを持ち、
最後のfieldはtrueを要する。visible_columnsの各項目はvisibility=public、
source_role=visible_query_feature、dtype_and_vocabulary、derivation_parentsを持つ。
語彙はtype（string/integer/number/boolean）、values、allow_unknown、allow_missing。
全派生祖先へ同じ可視性検査を行う。private IDのhashや別名は公開入力にならない。

visible_groupのstrataはtyped keyとeq/in/and/or/not/is_missingの宣言predicateからなる。
truthやevaluator IDの引数はscope_keyに存在しない。宣言語彙、predicateの全literal、合法unknownの残余同値classとmissingを使い、
許可domain全体で重複predicateを事前拒否する。実観測でも重複を検査し、
任意callableやfirst matchでの順序依存を導入しない。
family_knownは明示family_known_auditと実owner資料が必要である。
public_familiesはworld IDごとに公開value、dataset_sha256、generator_sha256を持つ。
後二つは対応する設定のartifact fingerprintである。私有family名をrouting keyへ流用しない。
globalは定数keyを用いる。私有world/family/population/source IDを参照しない。

## 単位、policyと欠測

rowはidentity/rare=null、groupはmean又はmaxとrare any又はallを宣言する。
aggregation.spec_sha256は次の実行仕様のartifact fingerprintである。
`{calibration_unit, score, rare, tie_rule: strict_greater_than,
stratum: constant_within_unit}`。C04-W01文書profileのhistorical source参照込みdigestとは
用途を分け、実行planが実際のgroups/helper source bytesと実行仕様を一緒に固定する。
別unit・集約への閾値再利用は許されない。
group datasetは既存DatasetBundle group IDs/custodyの検査を通り、学習member、control、
backgroundをwhole groupで割り当てる。member_count/background_countはこの場合unit件数である。
unit内のmembershipとvisible stratumは一定を要する。
prepareはlabelを含まないquery_units leafを別に保存し、生成前にunit内stratumを検査する。
query_unitsはschema_version=shadow-zoo-query-units-v2、calibration_unit=group、
queryのrow順と同じidsだけを持つ。これは評価者側の集約metadataであり、攻撃modelへ渡さない。

`PolicyResult` はfrozen typed resultであり、evaluate_policy(protocol, values)が返す。
policy、status、threshold、nonmember_support、target_fpr、tail_probability、confidence、
tie_rule、claim_scope、claim_status、parameter_sha256、source_sha256、reasonを保持する。
数値計算は既存tabular.calibrate_thresholdのNumPy higherを再利用し、同点はstrict >で陰性。
zero supportはthreshold=null/status=not_evaluated_zero_supportであり、score 0へ変換しない。
source_sha256は実際のadapter bytes、parameter_sha256はpolicy/unit/aggregation/claimの実設定へ結ぶ。
後続C03/C06はこの入口を参照する。typed result自体は監査承認や母FPR保証を付与しない。

empirical_higherのglobal、family_known、visible_groupを実装する。
np_order/conformal_orderはC06の原典・原実装と全実設定の監査を次条件としてcatalogに残す。
release_probeはC07のsource非交差・独立probe権限・実装監査を次条件として残す。
これらは実行前に理由を持って拒否し、empiricalや背景自己probeで置換しない。

未知の合法観測keyと宣言済みzero-support keyは、既定stopで停止する。
事前にglobal_fallbackを宣言したfamily_known/visible_groupでは、同arm・同policy・同unit・
同aggregation・同planの有効なglobal閾値を使える。fallback_used、requested_scope、
effective_scope、fallback_reason、threshold_referenceとconditional_claim_statusを保存する。
条件付きclaimはnot_establishedである。不正権限、未実装policy、seal不整合はfallback対象でない。
空の宣言stratumはthreshold sealにnullと理由を保持し、確認時にそのkeyを要求すると停止又は
宣言fallbackへ進む。要求されなかった空stratumから架空の率を生成しない。

## 開封と再開

全予測のcoverage、plan、source/environment/adapter版、actual prediction leafとreceiptを検証してから
calibration roleのtruthを読む。既知nonmember unitだけからscope×armとglobal poolを作る。
一つのscopeの全校正release/人口をpoolし、releaseごとや人口ごとの閾値へ暗黙分割しない。
新threshold sealへ全校正設定、owner evidence、scope/predicate/unit/aggregation/source hashを結ぶ。

scoreは全予測とthreshold sealを再検証し、確認queryの全routeをtruthなしで解決する。
labelなしquery_unitsの参照とrow alignment・unit内stratum一定を開封前に検証し、
開封後のtruth.query_groupsがその固定mappingと完全一致することを確認する。
全routeが利用可能になってからconfirmation-opening sealを作り、確認truthを初めて読む。
reportのmetricsは群ごと、overallは同じrouted predictionの全unit集計であり、
positives/supportから各FPR/TPRを再計算できる。分母0はnull。
全体の目標達成を群保証や移送先母FPR上限とは呼ばない。
確認truthでthresholdやpredicateを再選択しない。

設定・owner bytes・source・依存・adapter版・親sealが変わる再開は拒否する。
内容の同一性を検証するsealはOS隔離、実人物認証、独立人口数や性能優越を証明しない。
実fixtureは公開の人工値と宣言unitの検証であり、公式scoreや実人口に関する研究結果ではない。
