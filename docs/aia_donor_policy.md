# Donor分布とmatchingの研究契約（L04-W01）

本書は[PairSpec](aia_pairing.md)のdonor Q subspecである。L01-W01と
X03-W03の変数表（親ワークスペース資料、未同梱: `../../../docs/pwscup2026/protocols/zoo/x03_donor_intervention_20261018.md`）を再利用する。
正本の現配置は`docs/aia_pairing.md`であり、計画時の`docs/protocols/aia_pairing.md`ではない。
別のPairSpec、controller、registry、runtime設定formatは作らない。文書の完成は新Qの接続承認ではない。

## 1. 推定対象と現sourceの区別

同じtarget t、既知列順K、他のtraining多重集合S、背景Bに対し、
D⁺=S⊎{t}、D⁻(d)=S⊎{d}、|S|=n−1、両腕n、公開mを固定する。
lossは小さいほどよく、包含差はΔloss(d)=E_U[L⁻(d,U)−L⁺(U)]、
hit差はE_U[H⁺−H⁻]。P、Q、Uのlaw・結合・重みを変えると推定対象が変わる。
matchingは別Qに条件付けた研究であり、無作為Qを無効にしたり、分散改善を既定事実にしたりしない。
正・負・0を保存し、別Qの値を普遍的な本人効果や臨床因果効果へまとめない。

現`generalization.prepare`はworld seedでsource rowsをpermutationし、member/control/Bを非交差の
位置に切る。v1 `release_study.run`はmember position iをcontrol position iへ交換する。
v2 `aia_study._pair_from_world`も同位置controlを使い、`aia_pairing.validate_sampling` /
`validate_profile`は`aligned_control_position`以外を`unsupported_game`として拒否する。
locked rosterに条件付ければ選択確率はそのdonorに1、他に0である。無作為な順序の作成と、
各targetで新たにdonorをiid抽出するlawは同じでない。人物の独立性・代表性もsource IDだけでは証明しない。

以下のrandom/known/clinical/secretは識別可能な文書上のQ profileである。
新しい文字列を現`sampling`へ足して実行できるとはしない。既存aligned-controlの無作為control設定は
その元source/監査の有効な比較群として保持する。別Qの実装はL04-W02等で明示version・新runへ接続する。

## 2. 四つのgameと入力権限

|文書上のgame|donor候補条件|選択主体と攻撃への可視入力|
|---|---|---|
|Q-random|固定した合法な候補poolから値matchingなし。新規uniform例は各1/M|評価者が選ぶ。攻撃は許可B/C、task/schema、query X_K、固定設定のみ|
|Q-known|明示Kに含まれる列だけでpredicate。age幅やsex一致もその列がK内の時だけ|評価者がrosterを固定。query Yを条件にしない。B/Cの合法なtarget値の利用は別途許可|
|Q-clinical|ownerが認めた列・単位・event定義・B由来rare規則を持つ専用profile|列の存在だけで権限・臨床的意味を認定しない。K外のpredicateを使うならその秘密権限も明示した別条件付きgame|
|Q-evaluator-secret|例：target YやK外のevent/rare条件を用いた感度分析|評価者専用。query・state・metadataへ秘密を追加するattack契約ではない|

例えばtargetがageならageはKに入らず、age matchingをQ-knownと呼ばない。
K外のclinical条件を使う場合も、known条件の名前で秘密を運ばない。
秘密条件をQへ使うことが許可されなければ、そのprofileは未接続のまま理由を残す。
Qの名前や公開された一般定義を知ることと、対象別の秘密・roster・supportを直接渡すことを分ける。
Qの条件付きreleaseから統計的に秘密を推測できないという保証も置かない。

|情報・artifact|保持主体/用途|attackへ渡す条件|
|---|---|---|
|tの完全行、dの完全行、S|generator ownerが合法なD⁺/D⁻をfit。評価者が対を検査|完全target/donorの追加sidecarは不可。可視release Cと許可Bは通常の入力|
|query X_K、target列名、K順、metric|固定taskのqueryと評価契約|X_Kのみ。query Y、confirmation label、私有source/person IDは不可|
|target/donor ID、候補pool、適合support、距離、確率、再利用履歴|評価者の私有rosterとPairSpec binding|秘密条件を反映する値・hashをpublic metadataとして流さない|
|B_ref、rare fit state、event変換|許可された固定B範囲だけでfitし、評価者がprofileへbind|B自体の公開権限と、対象別秘密条件や私有derived stateの公開を混同しない|
|attack学習済みstate/前処理|許可されたfit/selection資料と可視Bから作り、比較中は固定|宣言したpredict入力とstateのみ。query Y/confirmation結果で再fitしない|

同じIDや同じ値から真のquery↔release本人対応を補って渡さない。source IDはrecord単位であり、
同一人物の複数受診・世帯・施設の独立性は別custodyを要する。whole-personはM08等の別介入である。
任意Python callbackのOS隔離、鍵配置、外部filesystem権限制御をこの文書で認定しない。

## 3. 候補集合、距離、確率、再利用

新Qの設計票はtarget/K、metric、候補poolの取得権限・時点・順序付きID/value hash、
除外条件、predicate、乱数law/RNG版・seed→stream、再利用範囲、target処理順、出力scopeを先に固定する。
候補roster・許可B範囲・Q/rare規則とstateのsource/params/hashは両腕を作る前に同じものへ固定する。
C⁺/C⁻、予測誤差やconfirmation結果に応じてdonorを別選択しない。
候補poolはtargetとSおよびBとのsource交差を明示排除したcontrol範囲とし、person単位を必要とするなら
entity custodyも要する。名称やhashだけで実独立人物とみなさない。

紙上のknown profileは年齢差|age_d−age_t|≤δ（年、閉端点）、sexカテゴリ完全一致を使う。
δは非負の有限値、欠測・単位不明・型不明は適合扱いにせずschema/権限不適合として止める。
δ∈{1年,5年}は下記の二つの人工設定で、実clinicalの推奨幅ではない。
距離は人工例では年齢差をそのまま年で保存し、候補条件を通った全員からuniformに選ぶ。
最短距離優先やk近傍抽出へ黙って切り替えず、採用するなら距離尺度・scaleのfit範囲・ties・重みを別Qへ固定する。
IDの順序はroster整列と乱数対応を固定するためであり、同距離者の秘密target値で選ばない。

候補集合E_iが非空なら、人工uniform規則はp_i(d)=1/|E_i|、d∈E_i、それ以外0。
再利用ありでは各targetで候補集合を保つ。drawを独立とする場合はそれもjoint lawへ宣言する。
再利用なしでは固定したtarget順序と既選択集合A_<iを使い、E'_i=E_i\A_<i、
p_i(d|過去選択)=1/|E'_i|とする。joint roster確率は宣言した条件付き確率の積であり、
同seedというだけで独立drawや同じ周辺lawとは認定しない。代替重みw_dを採用するなら
w_d≥0、正の和、p=w_d/Σwを別settingへ固定し、ゼロ/未知重みを推測しない。

候補0なら`no_donor`、donorなしの確率1で全target台帳に残す。loss差はnull/未評価であり0ではない。
無作為Q、秘密条件Q、再利用あり、幅を広げたQへの自動fallbackをしない。
別Qとして事前登録して比較することはできるが、元Qの結果を書き換えない。
列/権限不足は`profile_not_applicable`、ownerが幅等を決めていない場合は`unresolved_owner_inputs`であり、
定義済みprofileの適合候補0とは別statusにする。

## 4. clinical profileとrareの未確定条件

実clinical profileについてownerはまだ以下を確定していない。unknownを値や別列で埋めない。

|項目|定義すべき内容|現状態/次条件|
|---|---|---|
|age|実列名、年/基準時点、許容幅δと閉端点|幅・実column mapping未決。ownerのschema/権限/単位確認後に固定|
|sex|実列名・カテゴリdomain・欠測/unknownの扱い|型と列権限未決。列名やproxyから生成しない|
|発症型|onset/death等の実列名、event code、観測窓と打切りの意味|現clinical role名にはage/sex/onset/death/timeがあるが意味・使用許可を自動移譲しない|
|rarity|B_refの取得許可、時点・partition・row/ID hash、group関数、閾値α、必要支持|全Bか部分Bかも実owner確認待ち。確認targetや後続releaseでfit/閾値を変更しない|
|donor law|候補範囲、再利用/なし、target順、選択重み・確率|実Q未決。人工uniform例を実clinicalの選択確率へ換算しない|

event typeを単なる列名一致で推測しない。人工の(onset,death)=(1,0)/(0,1)/(0,0)という
flag例を使う場合も、(0,0)を医学的censoringと自動解釈せず、両方1の処理や観測窓を別に定める。
現clinical役割名の一覧は列の存在確認の参考であり、一般schemaに欠けた列の値を生成する根拠ではない。

rarityの人工例では、事前固定B_refの4行を全て使い、group gの頻度f_B(g)=count_B(g)/4、
rare=1{f_B(g)≤1/4}とする。group関数と閾値はこの例のみに固定し、実clinicalでは未選択。
Bに未観測のgroupは`rarity_unknown`とし、頻度0のrareと黙って認定しない。
B_refやrare classifier/scaleは許可development/Bだけでfitし、source・params・学習物hashを固定する。
K外のtarget側group/event/rareを条件に使うなら評価者専用の秘密gameとして明示する。

実例`examples/aia_study_v2.json`はschema=(x,z,y)、K=(x,z)、target=yで、age/sex/onset/deathがない。
旧`release_study.json`の例は(age,hours_per_week,sex,income)でonset/deathがない。
必要列を(age,sex,onset,death)と宣言したevent-matched profileは両例で`profile_not_applicable`。
age/sexだけを要する別profileまで一括不適用にしない。旧例では両列がありKにも含まれるが、
幅・pool・権限などのowner入力が未定なので、構造上存在することと接続済みを分ける。
擬似eventやage proxyを足さず、それぞれのschemaで許された無作為/aligned-control Qは別の有効設定として保持する。

[Heart Failureカード](datasets/heart_failure.md)と現exampleは、target=time、
K=(age,serum_creatinine,ejection_fraction,diabetes,sex)、B/Cは13列である。
age/sexはK内にある一方、DEATH_EVENTはqueryに見せない。onset/deathという列はないため、
上記event-matched profileは不適用。DEATH_EVENTからonset型やdeath列を推定生成しない。
Heartのage/sexだけの別Qは構造上の列条件を満たすが、幅/単位/利用権限・clinical真正性・予測起点は別途確認が必要である。
DEATH_EVENTを別の専用event条件に使う案は、そのmapping/観測窓とK外条件の評価者権限を独立に記入する。
現common.tabularのQIにはage/sexが含まれ、onset/deathは含まれないが、
そのQI定数も他taskのKやHeartの権限を上書きしない。

## 5. 固定学習物と予測barrier

Q比較では同じtarget/query/K/B、評価metric/方向、target重み、公開件数、generator/attackの
algorithm/source/params/依存、前処理とfit/sample/attack乱数law・結合を固定する。
両腕generatorを同じ学習済みweightsに固定する意味ではない。D⁺/D⁻に応じて別fit stateが必要であり、
同一Dのfit cache再利用と異Dのstate流用を分ける。共通seedでも生成物やdraw順の同一性は保証しない。
攻撃fit/selectionとB由来rare/前処理の学習物は、許可資料・hashを固定して比較中に再学習しない。

Q/predicate/age幅/rare閾値/モデル選択をconfirmation結果から調整しない。
secret Qがquery Yを事前条件として要するなら、評価者がそのYを選択に使える権限を別途確認する。
その権限がないembargoではsecret profileを実行しない。secret選択のため評価者がYを読む場合と、
prediction seal後のtruth採点を分け、評価者が予測前にYを一度も読まないという虚偽の境界は置かない。
生成器ownerの合法D fit権限からattackへquery Yや秘密selector/rosterを渡す権限も生じない。

PairSpecのplan/world/game/P/Q/S/B/K/query/target-donor/setting/source/環境/seed/m/metric/重みをbindし、
新plan→private roster/keyの順でhashを結ぶ。既存closed samplingへ未定義fieldを足さない。
新Q・matchingの具体adapterは接続前に全settingを原spec・source/import closure・依存lockへ照合し、
数値/backend/lifecycle/interfaceの未解決点を必要な隔離copy/wheel監査後に接続する。
本書はそのcontroller、selector、state codec、MethodAudits承認を実装しない。

## 6. 紙上例と支持分母

以下は人工recordsと定義したpotential loss差だけの算術で、donor抽出やmethodを実行した結果ではない。
K=(age,sex)、targetは別列y、metricはMAE、attack手順とその近傍数1を固定する紙上仕様とする。
partition/fit/sampleのseedは人工票では11/13/17とラベル付けし、乱数実行やiid性を主張しない。
実clinicalのseed/target/列・学習物/確率は未選択である。

### A. 同じsexカテゴリだけの候補

標的はage=40, sex=F。candidate A=(39,F)、B=(43,F)、C=(55,F)。

|Q|適合donor|各確率|定義したΔ(A)=1, Δ(B)=−1, Δ(C)=0の平均|
|---|---|---|---:|
|random|A,B,C|各1/3|0|
|sex一致だけ|A,B,C|各1/3|0|
|known age幅5かつsex一致|A,B|各1/2|0|
|known age幅1かつsex一致|A|1|1|

sex条件だけでは、この同じpool/再利用lawの例の分布は変わらない。age差1は閉端点で含める。
幅やQの変更で平均が変わる例は、真の個人効果の回復や性能向上の証明ではない。

### B. 希少層の候補0

B_refのgroupは(c,c,c,r)なのでf_B(c)=3/4、f_B(r)=1/4、α=1/4でrがrare。
標的rに対し候補A/B/Cは全てcとする。sex/ageが適合してもrare一致を要求したprofileのsupportは0、
`no_donor`確率1、効果はnull。rをcへ置き換えたりrandomへ戻したりして成功対を捏造しない。
このgroup条件がK外なら、この例はevaluator-secret権限を要するQである。

### C. 再利用と処理順

2標的、候補{A,B}のuniform例では、再利用ありのjoint AA/AB/BA/BBは各1/4、
再利用する確率は1/2。再利用なしで固定順t1→t2ならAB/BAが各1/2、AA/BBは0。
各targetの周辺1/2が同じでもjoint lawと相関は異なる。3標的目の残候補0はno_donorとして残す。
別例でt1候補{A}、t2候補{A,B}ならt1先行はAB確率1、t2先行はA選択後t1=no_donorが1/2、
B選択後t1=Aが1/2。処理順や既選択historyを隠して一律1/|E_i|と書かない。

### D. 全targetと共通支持

事前target重み各1/3の3標的に対し、matching支持が(あり,なし,あり)ならcoverage=2/3。
全target数3、適合2、未適合1を同時に記録し、成功targetだけの平均は元P平均ではない条件付きestimandとする。
全Pでの平均は未定義/nullと理由を残し、未適合標的を効果0として平均しない。
共通支持2標的で条件付けた比較は重み各1/2と明示し、全targetの結果と別表にする。
Qごとの適合集団を混ぜず、共通target/事前重みとpositive supportを検査する。
選択確率が既知でもsupport0をIPWで回復できるとはしない。全target台帳と未評価理由は保持する。
同target/donor/seed反復を独立人口数へ加算しない。

## 7. 互換性、原要求、根拠

既存v1のcallable/通常値/点回答/guardと凍結source・lock・checkpoint・receipt・sealを維持する。
新Q/profileは明示version、新plan hashと新output root。旧runを変更sourceで再開せず元snapshotを使う。
旧成果との比較はhash付きread-only派生reportとし、欠損fieldの推測や旧receiptの再sealをしない。
`generalization.md`への短い導線と要点は親の単一append ownerが統合する。
この作業者は元文書を編集せず、同時に静的確認した別append payloadだけを提供する。

原L04-W01の3steps（四Q、全選択条件/確率、schema不適用）、2acceptance（同じ性だけ/希少0、
秘密条件の権限）、profile/schemaの静的validationを本書で扱う。matching roster実装や効果試験は別work。
clinicalの未確認owner入力は実行条件であり、無作為Qの削除や文書完成の妨げにはしない。
以下はこの記録の閲覧source/spec bytesで、旧recordや計画内hashを現bytesへ読み替えない。
初期L01-W01のartifact hashは当時版であり、L01-W02追記後の現文書へ付け替えない。
AST行のinventoryは場所の補助であり、全数値bodyのfidelity承認ではない。

|reference|SHA-256|
|---|---|
|`pwscup/shadow-zoo/docs/aia_pairing.md`|`817efae5beb4208bb53185dcab23ab989b26e2b273e75d84f9045f1f573017db`|
|`pwscup/shadow-zoo/docs/aia_study_v2.md`|`b94765aeab7122432b324188e1254078c9097ef001fa30b8378f9f6c65c49802`|
|`docs/pwscup2026/protocols/zoo/x03_donor_intervention_20261018.md`|`56587143a1b9d09e4636595b7c02b6abe81ce71c14148a2ac8c249e5f259a013`|
|`manifests/pwscup2026/zoo_protocols_20261018/x03_donor_intervention.json`|`ffaeb98ff0e836b4d06a16ba5ea2a127e067c6cb864ce4997a59cef1dc56cb85`|
|`pwscup/shadow-zoo/src/shadow_zoo/aia_pairing.py`|`2e6d5a991efd644af5c68c7ed9a76fdae00e42ecbe16d5092796003fe659da0a`|
|`pwscup/shadow-zoo/src/shadow_zoo/aia_study.py`|`834ed2f953c99f4e6c2101fbdb53cdf0f221ee201f56c0866d72cdb801cdaf25`|
|`pwscup/shadow-zoo/src/shadow_zoo/release_study.py`|`b6b47679fdf4ec1acb03f6f7fbd09c96053ed7bcb4888bbc47b23077ba1b5379`|
|`pwscup/shadow-zoo/src/shadow_zoo/generalization.py`|`a6cc2d80cd837f35742cf19bd72972ddb85b8b95664c64ad79d31e99418e876d`|
|`pwscup/shadow-zoo/src/shadow_zoo/contracts.py`|`6bf3ec78ff275c22bc14abe9ddb5d3f00796e7cc9742165108b7c12f118fe2da`|
|`pwscup/shadow-zoo/docs/generalization.md`|`2b5bde45c59196ee88917293222d07aa2dc9ddbd89c528681b87bf534def423a`|
|`pwscup/shadow-zoo/docs/datasets/heart_failure.md`|`e22873534208e9853182375b44ceb1793b535e369977b8df8c5c936665e980b1`|
|`pwscup/shadow-zoo/examples/heart_failure_aia.json`|`c11e7176a20b4dd4d3b738c8ed76f284daf46b5c5744493c3fdf9cc1bc3233c6`|
|`pwscup/shadow-zoo/src/shadow_zoo/datasets.py`|`e18724e75a680f4fb291ad7eaa6ff886bd96f530f8b94e63659dae5d74dd03f5`|
|`pwscup/shadow-zoo/src/shadow_zoo/methods/common/tabular.py`|`8ca0fdf023b40ee093b6d3a152fda4afbc9c49added6f2ecb05d9167f7b3e66a`|
|`pwscup/shadow-zoo/examples/aia_study_v2.json`|`0d592c12df38aa30537bfb8c3cbe127c8f2e6a7b866be2d3c8b9876fa16760d6`|
|`pwscup/shadow-zoo/examples/release_study.json`|`e6d0555e5bbc1db760e41f53344ef932f33d55f10716edeb11eb68cf85863c58`|
