# 公開 rule と学習依存 profile の判断契約（O07-W01）

本書と constraint_profiles.json（親ワークスペース資料、未同梱: `../../../manifests/pwscup2026/zoo_work_planning_20261018/constraint_profiles.json`） は project-original な意思決定仕様である。runtime reader、生成 kernel、adapter 接続や学習を追加しない。原著再現という分類は付けず、臨床 safety・性能・DP を認定しない。臨床 domain が未指定なので、医学的な範囲・禁忌・事象の優先順は推測しない。

## 原要件と出典の型

O07-W01 の original canonical SHA-256 は `8525bbcb7eb22119b348a9ab2e93b785890f1245209b3c1bf13862ad83cae24b`。元 steps / acceptance / validation / dependencies / compatibility / audit を保持する。WP-generator_extensions-01 は共通 clip/round/grid と rule DAG/rejection を別 owner に置くが、元要件や各方式を置換しない。current_delta の O07 は unchanged。原 local dependency は空で、group_protocol は patient branch の実行前に必要な nonblocking reference である。

公開 rule は authority、一次資料 locator と版、実 bytes hash、変数、単位、式、許容域、例外、hard/soft、訂正履歴を持つ。一次資料がない clinical rule は needs_evidence のまま残し、source locator や range を捏造しない。既存 code の出力が有限であることも医学的な安全性の根拠にはしない。

本書の公開 toy は外部の臨床事実を引用せず、start/duration/end と架空の color/shape の数学的定義を一次仕様とする。project source の二つの bytes は source-bound review で一緒に固定する。自己 hash を相互埋め込みして循環させず、文書と JSON の source hash を外側の review に結ぶ。公開 rule と D_train で推定した条件表は別 profile である。後者の観測 zero を公開の構造 zero に読み替えない。

## 公開 toy と未提示の clinical rule

| rule | 単位・式 | 許容域・例外 | authority / hard-soft |
|---|---|---|
| toy.duration.nonnegative | {'start': 'toy_tick', 'duration': 'toy_tick', 'end': 'toy_tick'} / end=start+duration; duration>=0 | {'start': 'finite real', 'duration': 'finite real >=0', 'end': 'finite real'} / {'equality': 'duration0 permitted', 'missing': 'invalid_input', 'negative_duration': 'reject candidate, not silentlyabs'} | project-original toy v1 / hard |
| toy.forbidden.red_circle | {'color': 'category', 'shape': 'category'} / not(color=red and shape=circle) | {'color': ['blue', 'red'], 'shape': ['circle', 'square']} / {'unknown_category': 'invalid_input', 'no_implicit_medical_meaning': True} | project-original toy v1 / hard |
| toy.grid.nearest | {'x': 'toy_unit'} / x_out=argmin_{g in {0,2}} |x-g| | {'input': 'finite real', 'output': [0, 2]} / {'distance_tie': 'choose smaller declared gridvalue', 'grid_not_patient_donor': True} | project-original toy v1 / hard |

clinical age / time / onset / death の 4 card は、一次資料・版・bytes hash、domain、単位、式、範囲、例外、hard/soft を None と actual reason で保持する。既存の age_range / horizon_years という変数名から測定単位や臨床対象を確定しない。次条件は、利用対象と primary authority の提示、版・raw bytes hash、単位・例外・優先順の明示、その新 profile の source-bound review である。toy の検討はこの資料取得を待たない。

D_train 推定条件表は P(B=b|A=a)=(count_train(a,b)+alpha)/(count_train(a)+alpha*K_B)、alpha=1 の明示した toy estimator 仕様とする。確率は dimensionless、count は record_count、関係は soft probability であり医学的 hard law ではない。未取得の counts/category support/source hashes を埋めない。観測 zero は alpha の指定によって扱い、public forbidden pair は別 rule としてのみ適用する。未知の親カテゴリへ backoff distribution を自動生成しない。

## 分けて保持する機構と入力権限

| profile | 別 mechanism | fit / sample の資料 | 状態 |
|---|---|---|
| public.latent_duration.toy.v1 | constraint.latent_duration | fit=[] / sample=['public_profile', 'permitted_proposal_state'] | specified_toy_only |
| public.category_graph.toy.v1 | constraint.category_graph.public | fit=[] / sample=['public_profile', 'permitted_proposal_state'] | specified_toy_only |
| private.category_graph.train_estimated.v1 | constraint.category_graph.private | fit=['GenerationContext.member under explicit method/source permission'] / sample=['source/profile-bound private fittedconditional state'] | needs_training_evidence |
| public.projection.toy.v1 | constraint.projection.public | fit=[] / sample=['public_profile', 'permitted_proposal_state'] | specified_toy_only |
| public.rejection.toy.v1 | constraint.rejection.public | fit=[] / sample=['public_profile', 'permitted_proposal_state'] | specified_toy_only |
| private.nearest_donor.v1 | constraint.donor_recovery.private | fit=['GenerationContext.member with separate donor-state storage/access permission'] / sample=['explicit authorized private saved donorstate, no attackepisode access'] | needs_permission_and_private_state |
| patient.series.v1 | constraint.patient_series | fit=['explicit patientfit data permission and owner-held hierarchy/time metadata after groupcontract approval'] / sample=['savedpatientmodel plus declaredwholeentity identity/time protocol; no rawpatientIDs invisible schema'] | needs_group_protocol_and_domain_evidence |
| baseline.unconstrained.v1 | constraint.baseline.unconstrained | fit=[] / sample=['public_profile', 'permitted_proposal_state'] | needs_underlying_generator_binding |

latent duration は非負 duration を構成して end=start+duration とする案である。projection は与えられた proposal を公開 feasible set に写す案、rejection は hard rule を満たさない候補を採用しない案として別 catalog ID にする。カテゴリ条件 graph も、公開 DAG/禁止 pair と私有の条件頻度推定を別 ID にする。patient-series は別 game/生成機構で、row generator の別名にはしない。これらは案の仕様であり、同等な分布や性能を意味しない。

private nearest-donor 復帰は独立 method/profile であり、公開 projection/rejection の m 未達時に黙って呼ばない。fit で許可された D_train を持ち、sample 時に private donor state を読むなら、その保存・読取権限と source/state hash を別に宣言する。distance の尺度・カテゴリ weight・stable opaque donor ID の tie も明示する。exact record を出力し得ることは保持・包含差の検証対象で、public-only と表示しない。現時点では donor state/permission が未提示である。

実 Context の型は権限証明器ではない。GenerationContext は member/background/parent、seed、owner_labels/schema を持つが、validate は表・seed・shape を検査するだけで primary rule や private access を自動承認しない。公開 postprocessor に member/background/owner_labels を余分に渡さない。学習 profile は明示 fit role と source identity/hash の下でだけ推定し、sample は source/profile-bound saved state を使う。query/calibration/confirmation truth は生成器へ渡さず、攻撃の VisibleEpisode は release/background/query の可視資料のままとする。

## rule 順序、zero、tie、例外

projection の順序は units/categories 検査→end=max(start,end)→公開禁止 pair の feasible-set 投影→grid→全 hard rule 再検査、とする。公開 pair の Hamming 距離同点は declared tuple order、grid {0,2} への x=1 は小さい 0 と明示する。これは私有 donor tie ではない。max passes=2 でも hard rule が満たせない、または cycle/limit の場合は projection_limit として止め、隠れた再始動をしない。順序を変えるなら新 setting/hash とする。一般の rule satisfiability を解決済みとはせず、単純な下限>上限など証明できる矛盾は invalid_rule_profile、未解決は needs_evidence と分ける。

rejection は proposal sequence の順に処理し、試行した候補は不正値や hard rule 違反でも budget を消費する。同じ候補の複数 rule 違反を、棄却候補数へ重複計上しない。soft violation は diagnostic で、暗黙に棄却へ変更しない。未知単位・未知 profile・未承認 private access・未確認 clinical authority は proposal を始める前に理由付きで止める。rule 不足は実装 failure と混同しない。

## literal illustration の範囲

atomic_rule_component_only の例は related profile の一部だけを示し、toy_component_valid は full profile の validity を表さない。counter 算術例は予め検査済みの acceptance events を仮定した数だけの確認で、count requirement met でも release_sealed=false とする。complete_projection_profile は start/end/color/shape/x と全単位を持ち、duration を導出し、順序・禁止 pair・grid・hard rule の全 component を確認する。shape 不足の例は projection 前の missing_required_component として拒否する。これらも runtime engine や method connection の実証ではない。

## m、終了条件、RNG と state

row toy の宣言値は requested_m=3、max_proposals=5、projection_work_budget={unit:rule_dag_pass,scope:one_proposal_event,amount:2,exhausted:projection_limit_no_release}、max_rejection_decisions=5、elapsed deadline=5000ms。これは開いた toy 実行の資源設定で、方式や文献 catalog の保持数の上限ではない。sample は accepted=m で直ちに止め、stable accepted prefix を保存する。最大試行後 accepted=2 なら requested=3 / proposed=5 / accepted=2 / rejected=3 / reason を記録し、public release を seal しない。partial table は private diagnostic のみとし、別 algorithm / donor / seed reset で穴埋めしない。m=0、unknown count unit、非有限値、矛盾 rule は別の明示拒否条件にする。

patient 案の m は patient 数である。requested_patients=2 / max_patient_proposals=4 / max_total_visit_proposals=12 は illustrative resource declarations に留め、未提示の max_visits_per_patient や time/domain rule は推測しない。患者の途中を切って row m を合わせない。完全な accepted patients の数と released rows の数、visit/proposal budget を別に記録する。実 patient 設定は根拠と group contract が揃うまで needs_group_protocol_and_domain_evidence である。

RNG の PCG64 と fit11/proposal17/projection_tie19/rejection23 は planned declarations であり、まだ runtime/state codec を実証していない。実装前には algorithm/version/child namespace/seed と full state before/after、proposal index、accepted prefix、counter を source/params/input/dependency hash と束縛する。state や source/profile が違う再開は new run とし、counter reset や元 state の再署名で続けない。今回の literal fixtures は予め並べた proposal sequence を読むだけで RNG を実行しない。deterministic public tie では RNG を消費せず、その stream も unused と記録する。

proposal/acceptance の一意性は (run_id, stream_namespace, monotonic_proposal_index) の event ID による。同じ synthetic row value を持つ別 proposal は別の accepted record として m に数える。private donor-origin ID や値の重複排除で m を変えない。同一 event を複数 rule label や resume によって二重計上せず、duplicate values / exact donor retention / group independence は別の量として測る。3 distinct proposal IDs が全て同じ値でも accepted=3 となる counter 例を追加した。

## row と patient の game / 現行接続点

row では membership/split/intervention/privacy/count unit は record、独立単位は宣言した人口 cluster とし、seed の反復を独立人口に数えない。patient では membership は whole patient/all records、split/privacy/intervention unit も patient とし、query/aggregation/weight/metric/FPR と cardinality/donor law/identity scope を別に宣言する。ここにある game requirements は実行可能な GameSignature object ではなく、未決項目を列挙する予定仕様である。

generalization.prepare は現 bytes でも group_ids を拒否し、row train/test dataset を要求する。patient ID を捨てたり owner_labels に押し込んだりしてそこへ強制接続しない。既存 GroupProtocolV2 / GameSignature / HierarchicalDatasetBundle / validate_bundle / allocate / validate_assignment は owner-held hierarchy/custody/whole-entity allocation の接続点として source hash を保持する。ID 文字列だけで実患者同定や独立性が証明されるわけではない。

さらに現 group_protocol.validate_setting は observational_membership と record query を扱う。group metadata 型が存在するだけで patient-series generation / intervention backend が対応済みとはしない。実患者の time order/series model/identity source、whole-patient cardinality、source-bound runner/serializer を別途確定し、その設定の必要な dynamic audit を完了してから接続する。patient branch の不足を row 一般化の結果で埋めない。

## 既存 clinical _finalize と優先順の対応

| stage | 現行 source の動作 | 汎用 profile との意味・順序の差 |
|---|---|---|
| 1 | `age.round().clip(*schema.age_range).astype(int)` | No genericage or clinicalrange is assumed. Age source/range/unit/rounding requires specificprofile authority, not guessedfrom oldschema. |
| 2 | `Loop schema.ranges clip in mapping iterationorder` | Generichardrules use explicit ordered ruleIDs/DAG and revalidation; range iteration or overlap must not accidentally define priority. |
| 3 | `sex,smoking,onset,death round/clip0..1/int` | Binary coding is specific oldclinicalprofile semantics; genericschema categories remain explicit and no onset/death meaning is inferred. |
| 4 | `time.clip(1e-8, config.onset.horizon_years default10.0)` | These literalcode thresholds are not externally authorized clinicalranges or verified actualtime units. Generictoy uses toy_tick and no clinicalhorizon. |
| 5 | `onset==1 anddeath==1 => death=0` | Legacy gives onset priority. Newclinicalpriority unknown; genericpublictoy either declaredfeasible-set projection/tie or rejection, never hidden death-reset. |
| 6 | `validate_visible(out,COLUMNS)` | Finite/column validation is not evidence of clinicalvalidity, temporalordering, patientidentity or safety. |

ARF _encode は onset/death を joint outcome factor にし、_decode で pair を戻す。これは fit data の組合せ support に依存する局所手法で、医学的禁止 pair の authority を与えたり generic schema に clinical semantics を付けたりしない。TableSchema は columns/numeric/categorical、validate_table は型・欠損・finite の表契約を検査する。既存 empirical の計算本体は methods/generators/empirical/lifecycle.py にあり、learning.py は facade である。これらを Cup 実装経由へ戻さず、現 clinical profile と generic array kernel を分けて保持する。

## 評価仮説と分母

制約なし arm と、公開 rule / 学習条件表 / donor / patient の各 arm を別に比較する。開いた比較 batch では base generator source/state/D_train、n,m,Q,B、query support と hypothesis を固定し、実際の fit/sample/proposal/row cost が違えば別に記録する。将来の方式 catalog 自体を固定しない。underlying generator ID/source が未指定なので、既存 ARF や empirical を訓練方式の代用品として選ばない。

hard toy 違反の減少は utility 改善や漏洩低下を保証しない。投影・棄却で rare group を多く失う、条件表に train の rare cell が残る、exact donor が増える等は反証可能な仮説として扱う。acceptance=unique accepted/proposed、rejection=unique rejected/proposed、rule ごとの violations、fixed eligible group/query support 上の coverage、別 heldout の TSTR/B-only utility、MIA/AIA・一標的置換差を、異なる分母と独立単位で保存する。query を減らして coverage や FPR を良く見せない。優越、医学的安全性や DP を受入条件にしない。

## 静的検証と互換性

機械可読票の 8 profile と 18 literal cases、4 clinical evidence-gap card、既存 source28 symbol/16 files の hash を source-bound に固定する。公開 duration 正/zero/負、単位不明、projection 順序/tie、禁止 pair、rule 矛盾、m 未達/exact stop、clinical 未提示、patient 未提示、private donor 権限、zero-count smoothing の hypothetical result を仕様の例として確認する。これは O07-W02 kernel の実装試験や RNG/state/numeric/backend の再現検査ではない。臨床 fact を仮定しないため外部医学資料を捏造せず、未提示 authority を None として残す。

旧 GeneratorLifecycle、通常 v1、clinical _finalize/ARF、凍結 source/lock/checkpoint/receipt/seal は変更しない。新 schema/adapter/runtime は O07-W02 の別実装と新 output identity へ分離する。共通 clip/round/grid の原子演算は planned methods/common/array_processing.py、rule DAG/rejection/coverage は planned methods/generators/constraint_profiles.py の責務であり、この W01 は両方の runtime を実装しない。private source 復帰は別 adapter を所有する。profile 数の数値的な保持制限はなく、未評価の案には実際の理由と次条件を残す。

## source / parameter 索引

| current source | SHA-256 | scope |
|---|---|---|
| `pwscup/shadow-zoo/src/shadow_zoo/contracts.py` | `6bf3ec78ff275c22bc14abe9ddb5d3f00796e7cc9742165108b7c12f118fe2da` | Listedlocalinterfaces/body behavior only; no newconnection approval |
| `pwscup/shadow-zoo/src/shadow_zoo/input_contracts.py` | `251a3887d58fa7ba16c9d5922836b631bfdbb29933c551878d90a78baf111f8f` | Listedlocalinterfaces/body behavior only; no newconnection approval |
| `pwscup/shadow-zoo/src/shadow_zoo/contextual.py` | `7de740dd2b5262ad71bd18217fc931df071882cdd2da3873adace6f7f1fe74e4` | Listedlocalinterfaces/body behavior only; no newconnection approval |
| `pwscup/shadow-zoo/src/shadow_zoo/learning.py` | `ac2c09890dd88a1a2c5db458066805db3705eb88e9e6bfd8909d634443dd5735` | Listedlocalinterfaces/body behavior only; no newconnection approval |
| `pwscup/shadow-zoo/src/shadow_zoo/methods/generators/empirical/lifecycle.py` | `d5a3bc041a69ad62c5e5aa21b7c1e4a2b7c6dddfb78b863076fd5070e6ba8324` | Listedlocalinterfaces/body behavior only; no newconnection approval |
| `pwscup/shadow-zoo/src/shadow_zoo/methods/generators/copula/lifecycle.py` | `0c1e53ded63c7c25dfe040862e9a1ee90c51fe594812535fb03e4d2e5bb9d94e` | Listedlocalinterfaces/body behavior only; no newconnection approval |
| `pwscup/shadow-zoo/src/shadow_zoo/methods/generators/forest/arf.py` | `0d00eef2c2af35e657e0a457107490f98344ff9dfd54c313d0ec99641cd10980` | Listedlocalinterfaces/body behavior only; no newconnection approval |
| `pwscup/shadow-zoo/src/shadow_zoo/methods/api.py` | `d3da2680448d3fad1883b1ca2329fea2c827817e6000ccd506a366100c605c4d` | Listedlocalinterfaces/body behavior only; no newconnection approval |
| `pwscup/shadow-zoo/src/shadow_zoo/generalization.py` | `60111f703eb4bb0127f6ad94e031a1670012f2b3c0357896b3717135ba6e7cc9` | Listedlocalinterfaces/body behavior only; no newconnection approval |
| `pwscup/shadow-zoo/src/shadow_zoo/groups.py` | `9bb72751a41ecadda49d7ee44db34bea2457c5cff0f9cf6d1ee4e3f4a862c465` | Interface/declared metadata and current runner compatibility only; not full allocator/identity/scientific fidelity audit. |
| `pwscup/shadow-zoo/src/shadow_zoo/study_contract.py` | `66acde33cbfa77d17d0ee4221d7cb9bf3db7231239095b3de555032dd48d7e8f` | Interface/declared metadata and current runner compatibility only; not full allocator/identity/scientific fidelity audit. |
| `pwscup/shadow-zoo/src/shadow_zoo/group_protocol.py` | `b6b3024ffdcb01f3e497473071f5bad9c41663bb5d38f64c8b215bdccf9bcddb` | Interface/declared metadata and current runner compatibility only; not full allocator/identity/scientific fidelity audit. |
| `pwscup/shadow-zoo/pyproject.toml` | `ccc493927a1b625f979673481b89992ee3f0e4afb30cff414e1cba5bd89a86b5` | Listedlocalinterfaces/body behavior only; no newconnection approval |
| `pwscup/shadow-zoo/uv.lock` | `fd61aca912d66679a5daf970238bd651e1d61994ff4a81c1fde38d13a1b13b9f` | Listedlocalinterfaces/body behavior only; no newconnection approval |
| `pwscup/shadow-zoo/.python-version` | `35cafb8c702c5f217b67df5648dfb141cba38156c135a85cf5026d4d92d6bab3` | Listedlocalinterfaces/body behavior only; no newconnection approval |
| `pwscup/shadow-zoo/src/shadow_zoo/methods/common/tabular.py` | `8ca0fdf023b40ee093b6d3a152fda4afbc9c49added6f2ecb05d9167f7b3e66a` | Clinicalcolumn/category constants and finite/columns helper called by current_finalize/ARF, not genericclinicalauthority. |

| profile | parameter SHA-256 |
|---|---|
| `public.latent_duration.toy.v1` | `56345e381d3d5efc06d774b17a0caa886bea2ce9940392a4551f8d136447f1a7` |
| `public.category_graph.toy.v1` | `38526ae7c788ffba2cc6ba29f79aa6db4985758c9d7dbbb3c5f3a4ea83b76c09` |
| `private.category_graph.train_estimated.v1` | `37d9e79e715e161142c5a47516a29b09ef97fd5e06e3fb67fd5daaec7ce79968` |
| `public.projection.toy.v1` | `cf16df04204cebe9c25d35b1cfcc56cab6c0d8c2ea2d1e72596b7360a08c3426` |
| `public.rejection.toy.v1` | `45345d7247d15dde86bfe7d8fc560b1251d40e1902058f066edeaa8f9cdbb18a` |
| `private.nearest_donor.v1` | `b77e5374d865cc9ff9f00f8846c98b883976300deec2a7d30b86173a48834c2d` |
| `patient.series.v1` | `b827950976f4a3190f726d2a67e7c9beac5b2d71d2894661cb8580ca600ed876` |
| `baseline.unconstrained.v1` | `e363d26a1283257f02491dc94d7209decbd039d8e1d3a32662fa68723e312579` |
