# 評価者の対応属性差sidecar

A03-W02のZoo独自API。式と反例は
予測・包含・所属・加工の有限反例（親ワークスペース資料、未同梱: `../../../docs/pwscup2026/protocols/zoo_prediction_inclusion_oracles.md`）、
対の意味は[PairSpec](aia_pairing.md)、意味型は[GameSignature](game_signatures.md)を参照する。
このsectionは[study-report-v1封筒](study_contracts.md)を拡張する。

## 入口と可視境界

`study_report.attribute_contrasts(report, inputs_ref, *, run_roots, output_root)`は評価者が明示呼出しする。
reportは既存のstudy-report-v1封筒で、visibility_phase=privateを要求する。
claimはstudy-contract-v1またはv2として検証し、対象gameと独立単位の宣言を照合する。
section計算でclaimのsupport_stateや独立性を昇格しない。

inputs_refはrun_idとartifact(path/sha256/bytes)から成る参照である。
run_rootsは評価者が指定した許可rootだけを持つ。入力に書かれた任意のrootは使わない。
このAPIはgenerator/predictor/callbackを受け取らず、既存run stageを再実行しない。
完了report・予測seal・その全pairの対応を検証してから、私有truthを採点に使う。
truthや私有target IDを攻撃callableへ戻す経路は持たない。

現在の数値profileはrecordのreplace_one、record query/score、aggregation=none、
MAEまたは0/1誤分類損失である。whole-person等の対応は別adapterと監査で追加する対象であり、
このrow profileへ読み替えない。未対応game・損失・重みは理由付きで拒否する。

## 封印した入力protocol

以下のartifactは全てhash付き参照で結ぶ。JSONは重複key・非有限値を拒否する。

|artifact版|必須field|意味|
|---|---|---|
|attribute-contrast-inputs-v1|schema_version, analysis, source_report, prediction_seal|一つの設定と対比を宣言|
|attribute-contrast-source-report-v1|schema_version, prediction_seal, source_refs, state|state=scored、同じ予測sealと元artifact参照を保持|
|attribute-contrast-prediction-seal-v1|schema_version, analysis_sha256, pairs|全pair artifactの封印済みroster|
|attribute-contrast-pair-v1|schema_version, pair_id, arms|background/included/excludedの三arm|

analysisはgame_signature、attribute_task(target/known_columns)、loss、method_id、weighting、
generator_setting_sha256、attack_setting_sha256を必須とする。
lossはabsolute_errorまたはzero_oneで、gameのmetric=MAE/errorと一致させる。
同じanalysis hashに異なるtarget・known列順・損失・game・method設定を混在させない。

各armはbindingとpredictionsを持つ。predictionsはquery_id/valueの順序付き配列である。
各armのquery ID順が同じquery artifactと一致することを検査する。
値だけを並べた配列や、同じshapeの別対象回答を対応済みとはしない。

bindingはanalysis_sha256、population_id、release_id、target_ids、query_ref、background_ref、
truth_ref、fit_seed、sample_seed、provenanceを必須とする。三armのbindingは全fieldで一致させる。
現在のrecord profileではtarget_idsはquery_idsと同順であり、重複を認めない。
release_idはprovenance全field、fit/sample seed、背景artifact hashの正準fingerprintとする。
world名だけを変更して同じ抽出を別releaseへ数えない。同じ人口・target・releaseの重複、
同じtarget IDへの異なるknown値またはYの割当も拒否する。

query artifactはquery_ids/columns/rows、truth artifactはquery_ids/target_column/valuesを持つ。
queryにはknown列だけを許し、秘密target列を混入させない。backgroundは許可された元tableの
hash参照を固定する。fit/sample seedは非負整数として対応を固定する。
provenanceはsource_contract_sha256、pair_plan_sha256、other_training_sha256、
donor_identity_sha256、included_release_sha256、excluded_release_sha256を持つ。

これはtrusted evaluatorのartifact整合性契約である。ID発行主体の真正性、実processの署名、
対象人口の独立性はhash一致から補わない。必要なowner証拠・attestationは別の根拠である。

## 式、集計と支持

各queryでL_B、L_included、L_excludedを同じYへ採点する。
数値は絶対誤差、カテゴリは不一致indicatorを使う。欠測、bool、非scalar、非有限値、
数値損失への文字列、有限範囲を超える損失は拒否する。

- prediction_gain = L_B − L_included。
- inclusion_gain = L_excluded − L_included。
- weighting = release_within_target_then_target_within_population_then_equal_population。

同じ人口・target内でrelease反復を平均し、人口内のtargetを等重みで平均し、最後に宣言人口を
等重みで平均する。query数・release数・seed数が多い人口へ自動的に重みを加えない。
異なるgenerator family・method設定の対比は別analysisとする。
同点の損失差は0、逆方向の差は負のまま保存し、都合のよい符号反転はしない。

出力sectionはpair_support、target_support、query_support、declared_population_supportを分ける。
人口別平均とtarget支持を残し、私有artifactへ各queryの三損失・差・target IDと
対象別平均/release支持を保存する。元予測・reportを上書きしない。
0対なら差はnull、missing_reason=no_paired_targets。0の差を補完しない。
confidence_interval=nullと理由を残し、independence_established=falseとする。
人口名やseed反復を独立人口の証拠にしない。一般utility、MIA、加工判別は別の量として保持する。

## 完了したrelease-study v1からの読取adapter

`release_study.attribute_contrast_inputs(root, *, family, report_sha256, source_run_id,
output_root, output_run_id)`は、呼出者が保持する元reportのSHA-256を要求する。
元rootと新root、新旧run IDは別にする。呼出しにfamilyを明示する。
familyごとに別analysisを作り、全familyの対比を個別に保持する。
これは既に開いたrunの記述的な派生解析であり、新しい独立確認の選択とはしない。

元reportと予測sealのanchor、study/planの参照、全report inputsを照合する。
v1 snapshotのrun関数ASTが読取profileと一致することも確認し、異なる実装は未対応として停止する。
この照合は原著忠実性やprocess attestationの認定ではない。

各対で予測receiptのquery/release lineage、fit receiptの他行とsource ID、sample receiptの
model lineage、両armのfit/sample seedと公開件数を照合する。
実fit tableが元memberとposition iだけcontrolへ置換したtableであることを照合する。
B-onlyの両arm回答も一致させる。queryは同じmember positionのknown列、Yは同じ対象値とする。
B-onlyのbackground_knn、包含/除外のrelease_knnを取り出す。
新しいmethod fitや予測は行わず、旧通常scenarioのinclusion_effect_claim=False、
paired_aia、独立control utility、checkpoint、receiptは元bytesのまま保持する。

導出したGameSignatureはv1の既知のrecord置換条件を表す読取profileである。
旧runをv2 runへ変換せず、元reportにない独立人口証拠はunknownとして残す。
元のsource snapshotと全参照hashを派生入力へ結ぶ。新しいnormalized sealはこの導出の
完全な選択rosterを固定し、元の予測sealを置換しない。

```python
inputs_ref = release_study.attribute_contrast_inputs(
    original_root, family="copula", report_sha256=original_report_sha256,
    source_run_id="original", output_root=derived_inputs_root, output_run_id="derived-inputs",
)
result = study_report.attribute_contrasts(
    private_envelope, inputs_ref,
    run_roots={"claims": claim_root, "original": original_root, "derived-inputs": derived_inputs_root},
    output_root=private_sidecar_root,
)
```

private_envelopeのclaim_refはanalysisのgameと一致する契約へ結び付ける。
別sectionを追加する場合は新しいreport IDと親hashを使う。各artifactは不変で、同じIDへ
異なるbytesを書こうとすれば拒否する。検証途中の私有leafが残る場合も、完了seal/reportが
揃わなければ採点入口は受理しない。公開版への変換・個別IDの開示はこのAPIの操作に含めない。
