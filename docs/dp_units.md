# 人物・世帯のDP単位と評価契約

P05-W01のZoo独自文書契約 `zoo-dp-unit-conversion-v1`。
人物・世帯の全寄与、機構が扱う入力domain、隣接経路と公開transcriptを明示する。
以下の票はowner側の証明資料であり、production schema/validatorや単位変換APIを追加しない。
[group custody](group_identity_custody.md)、[DP固定ペア](differential_privacy.md)、
[前処理のinventory](dp_preprocessing.md)と併用する。
条件付き会計の算術と、実機構のDP証明・実行・認証を分ける。

## 単位とowner票

同じ宣言group文字列でも、実人物・世帯・独立clusterが一致するとは限らない。
`privacy_unit` は形式保証の隣接単位、`membership_unit` は全寄与を含む所属介入、
`split_unit` と `split_scope` はrole/fold交差を防ぐ範囲、`score_aggregation_unit` は
一score/lossの単位、`independent_cluster_unit` は推論で扱う依存単位として別々に記録する。
施設clusterで推論することは、人物を施設へ置換するDP隣接定義を意味しない。

ownerは次の内容をversion付き私有票へ保存する。実ID、個票、crosswalk、私有pathを
attack payloadや公開reportへ自動追加しない。公開投影は承認した件数、型付きstatus、
証拠hashに限定する。hashはbytesの整合であり、内容の真正性や人物独立性の証明ではない。

|票の欄|必要な内容|
|---|---|
|`schema_version`, `revision`, `parent_ref`|上記の文書契約名、旧版を保持する親参照、改訂理由。既存DPProtocolへこのfield集合を直接追加しない。|
|`identity_scope`|owner/issuer、namespace、source集合、施設、対象期間・端点・timezone、level、許可された対象domain。別施設aliasとID再利用を記録する。|
|`custody_refs`, `identity_state`, `unknown_reasons`|M03の票、source横断crosswalk、確認者・根拠・権限・hash/長さ。`unknown` / `declared` / `verified_within_scope`を分け、未確認期間を残す。|
|`unit_roster_refs`, `occurrence_roster_refs`|Dbase/D0/D1と旧・新targetの全寄与を、元occurrence、可視値、多重度、unit対応で列挙する。同値行をset化しない。元行、loader保持行、削除行、結合後の寄与の対応を残す。|
|`household_membership_refs`|対象時点の全構成員、転居・merge/split、複数世帯への所属、共有行の所有・影響規則。人物ごとの所属期間と世帯の有効期間を分ける。|
|`mechanism_domain`, `base_adjacency`, `target_adjacency`|rowが値の多重集合か、順序付きrecordか、IDを含むか。add/removeとreplace、全中間表の合法条件を記す。|
|`contribution_policy`, `uniform_bound_K`, `bound_evidence_refs`|全許容隣接対で有効な上限と証明。clip/selectionの順序・source・乱数・固定上限、その処理が他unitを変えない条件を含む。観測最大行数を一律上限へ読み替えない。|
|`actual_pair_counts`, `path_refs`|当該pairの旧/新行数、実際の値multiset差、合法な隣接列、各stepの方向・件数と経路長k。大域上限Kと別に保存する。|
|`joint_transcript_ref`, `public_inputs_refs`, `proof_refs`|公開するstate、件数、metadata、全release、選択結果と乱数公開を含む機構の定義。固定公開入力と秘密再アクセス、原保証、単位変換導出、会計source/versionを対応させる。|
|`claim_status`, `needed_evidence`|owner scope、全寄与、経路上限、機構証明又はRNGが不明なら人物/世帯claimは `unsupported` 又は `not_established`。数値0へ補完しない。|

人物Pの施設A/Bでの別名が未解決なら、二つの文字列を別人物として上限を減らさない。
世帯Hの共有行が複数人物へ影響する場合、P01の一occurrence一unit表へ任意に一人を割り当てない。
所有・影響のmodelと全寄与の変換証明が必要で、未提供ならそのclaimはunsupportedとする。
複数世帯への所属や期間を跨ぐ再利用は同じ扱いで、世帯IDの非交差から人物非交差を導かない。

## 隣接経路からの導出

固定された同一機構Mの完全な公開出力を考える。Mは宣言domainの全てのbase隣接対に対し、
両方向で `(ε,δ)`-DPとする。確率は機構の乱数について取る。固定公開入力は同じであり、
私有前処理、機構が実際に読むowner metadataやID、保存stateもdomainと保証に含める。
可視行だけが同じでも、機構が読む別の私有入力が変わるなら距離0とは扱えない。

許容domain内に `X0=D0, X1, ..., Xk=D1` があり、各stepがそのbase隣接又は同一なら、
任意の公開event Eに対して、DP不等式を逐次代入できる。`a=exp(ε)` と置くと、

```text
q_i = Pr[M(X_i) in E]
q_0 <= a q_1 + δ
    <= a^2 q_2 + δ(1+a)
    <= a^k q_k + δ sum_{j=0}^{k-1} a^j.
ε_k = k ε,   δ_k = δ sum_{j=0}^{k-1} exp(j ε).
```

逆順の経路で反対方向も得る。これは本票で明示した反復導出で、DR Theorem 2.2が直接
述べる純粋DPのgroup privacyと整合する。DRの近似DPに関する脚注の粗い上界そのものを
この等比和の式として引用しない。これは一機構を異なる入力へ適用するgroup privacyであり、
一入力から複数の機構出力を公開する逐次compositionとは異なる。

`k=1` は元の `(ε,δ)`。`ε=0` なら各指数が1なので `δ_k=kδ`。
`δ=0` なら `(kε,0)`。`k=0` は完全な機構入力と公開条件が同じ場合の数学的同一分布であり、
証拠不足のledgerに0費用を付ける規則ではない。`δ_k>=1` はvacuousで、1にcapしても
有用な保証にはならない。`δ_k<1`でもその大きさを報告し、単に形式上有限であることを
強い保護と表現しない。数値化する場合は上向きに保守的な丸めとoverflow診断が必要で、
本作業は指数計算・conversion kernelを実装しない。

一つのpairのkを計算しただけでは、全人物に対する機構保証ではない。
全ての許容人物/世帯隣接対で合法な経路長が `k<=K` と示されて初めて、
共通上界 `(Kε, δ sum_{j=0}^{K-1} exp(jε))` を使える。
全寄与が無制約なら有限Kは未確立である。row変換にはこの根拠が必要だが、全DP機構へ
一律のrow寄与上限やclipを要求するものではない。直接user-DPの証明は固有の前提を確認する。

|target操作とbase保証|合法な経路の例・条件|
|---|---|
|一人物の全r行の追加/削除、baseはrow add/remove|r回のrow追加/削除。残る人物は不変で、全中間件数がMのdomain内であること。rに大域上限が必要。|
|旧人物r0行と新人物r1行の全置換、baseはrow add/remove|D0→Dbaseへ旧r0行を削除し、Dbase→D1へ新r1行を追加。`r0+r1`は保守的経路長。同値の寄与が打ち消される値domainなら短い経路も可能だが、全寄与をowner票から消さない。|
|固定n、旧r行を新r行へ置換、baseは直接row replace|許容された対応付けでr回のrow置換ができるなら、そのbase保証でr step。row add/remove保証を使う場合は削除+追加の2r stepを別に示す。|
|固定nのrow replace保証しかなく、r0とr1が異なる|件数が変わるpairはそのグラフで結べない。行をpadding・除去したと仮定せずunsupported。|
|h人物の世帯を全追加/削除、baseは直接person add/remove|全構成員と対応を確認した上でh回のperson操作。person保証からhousehold保証へ変換するにもhの一律上限と合法な中間表が必要。|
|同じ世帯、baseはrow add/remove|世帯の全寄与を一度ずつ数えたrow経路を使う。例えば二人物が2行と1行を持ち共有行がないなら3 step。person経路の2 stepと同じεではない。|

ここでのdirect row replaceはDRのhistogram add/removeを自動的に読み替えたものではない。
GDP v3の元domainは固定nのrecord列の一位置置換であり、§2.5のk-neighborもそのbase関係に
従う。GDPのtrade-off関数によるgroup operationと、上の保守的な `(ε,δ)` の反復上界も区別する。
SQL v3は全user寄与のadd/remove、所有の追跡、寄与制約と公開keyの保護を組み合わせる設計例であり、
Zooのgroup平均/maxをそのSQL機構として扱わない。

clipを使う変換では、元の人物隣接入力を前処理した二表が常にK step以内になること、
他人物の選択・件数・公開metadataへの影響、全中間表での後段保証を証明する。
確認データから最大寄与数を選び、その値を無保護で公開するだけではこの前提を満たさない。
直接user-DPという別経路では、原機構の単位・隣接定義・感度・全出力・乱数と実装を個別に監査し、
row保証の換算を経ずに、その人物scopeの証明を使う。

## P01/P03への接続境界

この票に書く `uniform_bound_K` / `path_refs` は文書上のfieldであり、既存のstrictfield集合へ
渡す引数ではない。単位変換の自動validator、真の人物認証、機構実行器は実装しない。

|実在API|実際に検査・保存する内容と、接続側が追加で示す内容|
|---|---|
|`DPProtocol`, `NeighborPair`|protocolの `privacy_unit={unit,namespace,identity_scope}`、adjacencyのkind/direction、protected-source、公私参照、joint transcript、RNG、claimとbindingsを宣言。pairはDbase/D0/D1、target_units、contribution_refsを持つ。人物・世帯の名前だけでは実体確認にならない。|
|`validate_neighbor_pair(protocol,pair,owner_root=...,binding_verifiers=...)`|実owner bytes、occurrence/unit/値multisetと全寄与、両側の固定公開入力を検査。`contribution_counts`、`row_multiset_l1_distance`、`declared_unit_operations=1`を返す。最後の1は宣言unit操作数でありkではない。可視row L1は当該pairの診断で、全許容pairのKや追加私有stateの距離ではない。|
|`ValidatedNeighborPair.require_execution_ready()`|providerの確認完了とowner unit scope確認を要求する。identity/provenance hookは実bytesとowner contextへ束縛する。人物真正性は別にunknownを保ち、合成owner fixtureのscope確認を実人物証明に変えない。P03はこの関数を自動呼出ししない。|
|`PrivacyEvent`, `PrivacyLedger`|私有custody・全寄与・経路票はowner evidenceと実 `private_refs`へ結ぶ。`public_refs`は承認された公開入力・投影のみ、`accountant.source_refs`は会計/変換source・versionの実参照とする。`state_ref`、profile、protocol、owner_scope、fit_parentと公開履歴も保持する。新unit・新保証は新protocol/ledgerとして作り、古い票を上書きしない。|
|`compose_basic(ledger,root,verifiers=...)`|同一unit/adjacency/owner scopeで、各私有アクセスの `(ε,δ)` を足す。変換済み人物profileを使うなら、元row保証・全寄与・一律経路上限・変換値・完全なtranscriptの証明をtrusted owner/mechanism/RNG reviewに束縛する。protocol/profile/stateの値も一致させる。会計API自身は変換を計算・認定しない。|
|`compose_parallel(ledger,root,disjoint_evidence=...,verifiers=...)`|各検証済み固定partition内をsumしてからmax。実保護単位の非交差、partition-localなjoint保証と秘密state/noiseの跨ぎchannelがない条件もreviewする。世帯名やrow hashの非交差、marginal保証だけでは足りない。共有人物のいる世帯を自動で別partitionにしない。|

接続側はまずowner側で実pairを検証し、その実pair/protocol、全寄与scope、変換票を同じreviewへ
束縛する。P03のtrusted callbackは `(actual_evidence_bytes, context, materialized_blobs)` を受ける。
票の内部に書いた参照がcoreによって再帰的に全て開かれるとは限らないため、必要な実表・
全寄与・証明・helper bytesは対応する実refとして列挙し、callbackで内容を照合する。
参照hash、reviewer source/code hashとcontext一致は整合性の検査であり、人の判断の真正性や
定理の真実性を暗号的に証明する仕組みではない。

各private accessは、どの固定された過去の公開履歴を条件にしても宣言DPとなる証明とRNG条件を
要する。別fitは別費用。同じDP stateだけと固定公開入力からのsamplingは、parentだけに依存する
後処理の証拠がある場合に限り追加費用なしと扱う。生state保持、秘密再アクセス、未確認correlation、
不明unit、empirical controlの `formal_privacy_guarantee=None` を0費用へ変えない。
`unknown` / `unsupported` / `vacuous` を維持し、条件付き算術出力を実DP認証と表現しない。

順序も記録する。例えばrow保証が各 `(ln2,1/100)` の二つのprivate accessでK=2なら、
個々を人物へ変換してbasic compositionすると `(4ln2,6/100)`。
先にrow joint保証 `(2ln2,2/100)` を作ってからK=2へ変換する保守的上界は
`(4ln2,10/100)`。両経路の前提を示し、group privacyの等比和を単なるk回の費用加算で代用しない。

## group評価の分母と既存校正

現行 `groups.membership_inputs` はgroup内の同じtruthを要求してmean又はmaxで集約する。
`runner.calibrate` はこの集約の後で非member groupのscoreを抽出し、family/methodごとに
higher分位点を求める。`runner.score`も同じ集約を適用し、strict `score > threshold` で採点する。
row閾値の流用を現在の確定欠陥として修正しない。mean/max、rareのany/all、role分割、
hidden-ID、予測/閾値seal、再開の検査を保持する。row-onlyのgeneralizeへgroupを通す変更も行わない。

手入力の既存期待値は次のとおりである。文書の代数確認はruntime test成功とは別に記録する。

|入力|保持する結果|
|---|---|
|group a=[0,2], b=[3]、truth=[1,1,0]、rare=[true,false,false]|mean=[1,3]、rare any=[true,false]。max=[2,3]、rare all=[false,false]。group内truth混在は拒否。|
|group aの数値誤差[0,0,0]、bの誤差[4]|等groupのMAE=2、RMSE=√8、support=2、record_support=4。row平均MAE=1と区別。|
|同じ行構成でaは3行正解、bは1行不正解|等group accuracy=1/2、correct_records=3、record_support=4。3/4をgroup accuracyへ使わない。空支持では該当率はnull。|

行数によるFP差の確認研究は、許可された独立の確認人口と固定したgroup定義を使い、
mean/maxそれぞれの集約後scoreを開発/校正し、確認truthを開く前に全予測と閾値をsealする。
行数stratumの境界と閾値共有/層別の規則を事前に宣言し、確認labelで選び直さない。
これは後続研究の契約であり、本作業で実人口の校正性能を測定したものではない。

|報告欄|分母・意味|
|---|---|
|`aggregation`, `row_count_stratum`, `threshold`, `target_fpr`|mean/max別、宣言した行数層とhigher/strict >の規則。targetは観測・母FPR上限の保証ではない。|
|`nonmember_groups`, `FP_groups`, `member_groups`, `TP_groups`|group分母で `FPR=FP/nonmember_groups`, `TPR=TP/member_groups`。空分母はnullと理由。rare支持も群分母を別に保持する。|
|`nonmember_rows`, `member_rows`, `retained_rows`, `raw_rows`|各groupが含むrow支持とdedup/clip前後の来歴。人物数・独立試行数へ換算しない。|
|`declared_person_support`, `verified_person_support`, `household_support`|宣言と実体確認の範囲を分ける。証拠がなければverified値はnull+unknown。|
|`person_cluster_ref`, `independent_cluster_unit`, `cluster_support`, `population_support`|同じ人物のalias、反復query、複数releaseの依存を保持する。人物が適切なclusterでも上位世帯/施設依存が残れば追加で扱い、独立性を宣言IDだけで仮定しない。|
|`claim_scope`, `guarantee_scope`, `unknown_reasons`|特定groupの経験的攻撃性能と、全隣接対の形式DPを別claimへ記録する。低AUCや非検出からDPを推定しない。|

独立なrow誤検出確率pという合成toyに限れば、maxのm行群で少なくとも一つ誤検出する確率は
`1-(1-p)^m` となる。同一人物内の実record独立性はこのtoyから導けない。
群サイズによるFP差が独立確認人口で再現しなければ、そのリスク仮説は支持されない。
平均集約で差が小さくなる例や、真に一人一行でunitが一致する例も保持する。

## 一次資料と受入境界

固定した一次資料の版と全PDF SHA-256は次のとおり。選択ページを読み、図と数式を確認する。

|資料|照合範囲|PDF SHA-256|
|---|---|---|
|[Dwork and Roth 2014](https://www.cis.upenn.edu/~aaroth/Papers/privacybook.pdf)、DOI 10.1561/0400000042|Definition 2.3/2.4、Proposition 2.1、Theorem 2.2、Theorem 3.16、Appendix B.1。add/removeと純粋group privacy、固定履歴条件。近似DPの等比和は上の反復導出。|`599bb0add9a0ec7bf85a6561dbc7619f45403892a19084eb1fe622352ef91ef7`|
|[Dong, Roth and Su, arXiv:1905.02383v3](https://arxiv.org/pdf/1905.02383v3)|§2の固定n/一位置置換、Proposition 2.5/式(5)、§2.5/Theorem 2.14のbase隣接経路。f-DP/GDPをZooが計算するとは主張しない。|`e14c6e526a925687f31d2c0553a7797d150d842fea651ec8028929c0048f39da`|
|[Wilson et al., arXiv:1909.01917v3](https://arxiv.org/pdf/1909.01917v3)|§1.3、§2.1–2.2、§3.6。userの全寄与と所有、公開key、寄与制約とcompositionの区別。原SQL engineを接続・再現しない。|`01e23f1d87d6b3deca6be6397aa3d5baf5f170ea6aff084e6a1e64499d32bfe6`|

受入は文書の各例・全settingを原task、一次資料、実P01/P03とgroup sourceのhashへ束縛し、
有限multiset経路と有理数の手計算を独立に照合することとする。
既存 `test_group_membership_aggregation_and_rare_rule`、等group採点、whole-group/hidden-ID/resumeの
期待値とsourceを保持する。追加のruntime検証が必要な実接続は、変更sourceに対する別監査と
該当testを実行してから扱い、文書fixtureをその代わりにしない。

実人物alias、世帯対応、対象期間、全寄与上限のowner資料は未提供である。
元のcatalog、凍結run、checkpoint、receipt、旧sourceの意味は保持し、旧group runへ人物DPを追記しない。
新しいunit、scope、clip又は機構は新manifest/別runとし、必要な証拠と再検討条件を記録する。
