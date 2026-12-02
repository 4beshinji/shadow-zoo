# 加工対照のprivacy claimと論文来歴表（P06-W01）

この文書は既存の加工対照に対する表記契約です。`privacy_claim=None` は、この設定へ形式的DP保証を付与していないという意味です。ε=0、未確認の保証の成立、又は方式名に属する全設定がDPでないという定理へ置換しません。方式catalogと未評価設定を保持し、各設定の実際の条件・未確認理由・次の検証を記します。新たなAPI、report schema又は機構を追加しません。

## 原稿で使う説明文

以下は結果を伴わない記述用ひな形です。「加工対照には数値丸め、行bootstrap、経験分布に基づくcopulaを含める。copulaの対角項1e-6は covariance regularization（共分散の数値正則化）である。これらの設定には形式的DP保証を付与しない。AUROC、指定FPRでのTPR、属性推定誤差を報告する場合、その値は宣言した可視release・背景・query、攻撃と評価gameの経験的測定である。攻撃成績の低下はその条件の当該攻撃に関する結果であり、全攻撃に対する安全性又は人物単位のεを示さない。」本P06では生成・攻撃・utility実験を行っておらず、性能数値は未実施です。

## 現sourceの対照と設定

以下の全行の `privacy_claim` は **None** です。bankの正本は `src/shadow_zoo/tabular.py::generate_bank`、独立fit/sampleの正本は `src/shadow_zoo/methods/generators/empirical/lifecycle.py` です。`learning.py` は現在の互換facadeであり、元計画の旧行番号を現計算の所在として引用しません。原典のpipeline再現ではなくZoo独自の診断対照です。

| bank control | 計算用途・設定 | 読む値と件数の注意 |
|---|---|---|
| `identity` | member表のcopy、加工なし | memberの全列、n行 |
| `numeric_rounding` | 指定列の `round(x/step)*step`、次に指定倍率を乗算 | `params.rounding` の正有限stepと `params.multipliers` の正有限factor、未指定列はその操作をしない |
| `category_permutation` | カテゴリ列ごとの行並べ替え | memberの値、行数n、同一の行対応を保持する処理ではない |
| `independent_marginals` | 各列を復元抽出して周辺分布対照を作る | 列ごとにmemberの経験値からn回 |
| `row_bootstrap` | 行を一様復元抽出 | member n行からn回（bankではm=n） |
| `numeric_gaussian_copula` | rankdata/(n+1)を正規分位点へ、経験共分散の対角へ1e-6を加算、潜在正規標本を経験分位点へ戻す | numeric列とn>=2が必要。逆変換は `inverted_cdf`、カテゴリ等はmember行抽出由来 |
| `background_null` | 背景表の行を復元抽出 | backgroundからn回。memberを直接出さなくても、nや入力契約metadataを含む全公開物の独立性は別確認 |

bankの `covariance_jitter=1e-6` は、潜在共分散行列の対角加算です。ε、公開値のprivacy noise scale、DP Gaussian mechanismの標準偏差ではありません。数値正則化が個票入力の感度や公開分布をDPにする証明はありません。他moduleのjitterの意味・保証はこのsource reviewの対象外です。

bankは一つの `default_rng(seed)` を共有し、カテゴリ並べ替え→列ごと抽出→bootstrap→条件を満たすcopula→背景抽出という順序で計算し、最後に要求familyを選びます。要求subsetごとの独立乱数とは説明しません。分岐、列順、seed、backendを再現条件へ残し、`rng_convention=shared_bank_order_Adult_pilot_v1`、control名と既存metadataの `formal_privacy_guarantee=None` を保持します。公開seedの再現性はDP乱数の妥当性を意味しません。

| empirical lifecycleの `mechanism` | fit時stateとsample処理 | bankとの差 |
|---|---|---|
| `bootstrap` | fitはraw recordsを保存、sampleは行復元抽出 | sample引数count=mとsample seedを使用 |
| `marginals` | 初期行抽出後、各列を独立復元抽出 | fit seedとsample seedを別記録 |
| `copula` | fitはraw recordsと上記対角1e-6の共分散、sampleは潜在正規と経験分位点 | sampleは保存stateを読む。DP stateと推定しない |
| `rounded_bootstrap` | 行復元抽出後に `params.rounding` の指定列を丸める | bankのmultipliers引数はない |

`fit_empirical` のstateはschema/params/seed/raw recordsと保証Noneを保持し、copulaでは共分散も保持します。`sample_empirical` はfitを呼ばず、別のsample seedと正整数countでstateから標本化します。保存stateにraw recordsがあるため「fit後だからDP後処理」という説明はしません。stateの公開可否はownerの別判断です。

## method表の列と未実測値

これは原稿・来歴表の列定義であり、既存JSONへ新しいfieldを挿入する指示ではありません。各行はsource revisionと設定の組に対応します。同名の別設定・別公開transcriptへ保証や観測を移しません。

| 列 | 記載内容と空欄の意味 |
|---|---|
| method / setting | bank又はlifecycle名、全params、列順/schema、fit/sample seedとbackend revision |
| privacy_claim | 本対照はNone。機構証明の有無・未確認理由も別記録し、Noneをε=0にしない |
| epsilon / delta | 本対照はnull、保証値未付与。仮説値、形式上界、監査下界、経験率を混同しない |
| unit / adjacency / domain | record/person/household等、add/remove又はreplace、許容入力全域と全寄与、公開固定入力、完全なjoint transcript。人物対応未確認はunknown |
| visible inputs | member/background/release/query各role、列・label・owner state・公開metadata、入力bytes/hash、権限と実公開先。非公開row対応票は公開表へ複製せず参照scopeを記す |
| fit / sample counts | 実呼出、fit parent、sample呼出、追加sample、各出力件数m、実行receipt/sourceを分ける。未実測は未実施 |
| downstream utility task | target/known columns、learnerとparams、学習集団/評価集団、評価metric・分母。未実測は未実施 |
| attack game / FPR support | 攻撃bank版・params、可視情報、校正/確認の役割、閾値とtie、FP数と非member支持数、TP数とmember支持数、rare/group集約単位 |
| interval scope | 推定対象、条件付きreleaseか人口間か、信頼水準、手順、支持数不足とunknownの理由。数値があっても未知の独立性を補わない |
| source revision / evidence | source・lock/backend・設定hash、確認run/予測seal・分母の来歴、原典の版/hash、静的比較と適応差分 |
| status / useful outcome | 未実施、設定内の経験的結果、数値安定性の観測、反例、形式証明を別表示。次の検証条件を残す |

P06の性能欄（AUROC、TPR、FP/支持数、属性誤差、utility、時間/RSS）はすべて **未実施** です。この文書の厳密有理数例は理論的な有限手計算であり、確認runの実測値ではありません。実測を追加する際は確認runのsource/全params/分母と予測・閾値の来歴を揃えます。選択後の確認や共有入力に伴う依存も記録し、選択結果を未使用データでの成立へ拡張しません。

既存 `release_study.source_accounting` の `generator_fit_count` はmodel SHAの異なる数、`sampling_calls` はsource件数です。これを実機構の独立fit回数又はDPイベント数の証明へ読み替えません。異なるfitの同一bytes、同一fitの追加sampleは親と実呼出の証拠で区別します。既存fieldや旧receiptを修正・推測補完しません。

## 攻撃・utility・形式保証の読分け

AIAのnonmember誤差は宣言した既知列と同じtargetについての属性予測です。一般の下流taskのutility、臨床的妥当性、実人物への効果を示しません。`release-study` の明示下流taskは別の比較で、実sourceではnumeric targetにridge、categorical targetにlogisticのhard-label予測（単一class fallbackあり）を用います。log loss又は確率校正の実測があると扱いません。source/実行/evaluation_populationと分母を各taskへ結びます。

MIAではAUROCだけでなく、指定FPRでのTPR、実FP数/非member支持数と閾値固定時点、rare/groupの支持数を併記します。目標FPRと確認側の実FPR、母率上界は異なります。現generalizationのWilson区間は `conditional_on_release_not_independent_population_evidence` と記され、独立人口への証拠に換算しません。母集団・release/RNG反復の推論単位は別途必要です。攻撃の非検出又は低い成績は、その条件で当該攻撃が得た情報について有用な結果であり、全事象・全隣接表に量化するDP保証ではありません。未知の強い攻撃、可視入力差、支持数不足はunknownとして残します。

## 有限手計算による反例と例外

DPの定義は、許容するすべての隣接入力D1,D0と全公開事象Eについて、`Pr[M(D1)∈E] <= exp(ε) Pr[M(D0)∈E]+δ`（対応する逆向きも）を要求します。以下は明示した抽出モデルの解析であり、実装のPRNGを実行した結果又はその乱数分布の認証ではありません。[DR2014]の標準multiset add/remove隣接と、固定行数のreplace隣接を区別します。

固定公開m>=1、n>=1の表から各回独立に一様復元抽出してm行だけを公開する理想モデルを考えます。D1に固有値vがちょうど一行あり、同じnのD0ではその行を別値へreplaceしてvがないとします。Eを「公開表にvが一回以上出る」とすると、D0側は0、D1側は

`q = 1 - (1 - 1/n)^m`

です。非出現がm回続く確率の補数から導く式です。したがってこのreplace隣接に対するDP主張にはδ>=qが必要です（有限εの大小に依存しない）。n=2,m=2ならq=3/4、n=4,m=2なら7/16です。これはm独立回の仮定を含む理論反例です。bankはm=nですが、lifecycleはsample count=mを別に指定します。bankの共有RNG規約をこのモデルによって認証したとは扱いません。

add/remove版でも、n>=2のD1から唯一のv行をremoveした非空D0と、両側同じ公開mを使えば同じ事象確率0/qとなり、[DR2014]の隣接で反例になります。固定nのreplace対はadd/remove距離2なので、標準定義の距離1へ無条件に置換しません。bankのm=nをadd/removeで使うと公開行数自体も変わり得ます。必要な全機構入力・metadata・出力件数・stateを含め、同じ隣接domainと完全公開transcriptで検討します。

決定的丸めの反例は、step=1、D1=[0,2]、D0=[0,0]というreplace対です。丸め後の2というbinがD1にだけ存在し、その全表を出す事象確率は1対0です。rounded bootstrapで固定m=2なら同じbinの出現確率は3/4対0になります。これはtieや浮動小数の境界を避けた例です。raw unique値でも丸めで同じbinへ合流すればこの事象は区別できない場合があり、全設定の非DP性を方式名から断言しません。

例外として、入力と無関係な固定表だけを出す機構は、その全公開transcriptの法則が入力に依存しなければ0-DPです。同じ定数値でも公開行数、state、metadata又は例外発生が秘密に依存すればこの例外を適用できません。例えば全セルが0でもadd/removeに応じて出力行数が変われば、長さの事象が区別できます。これは現在の保証Noneを0へ変更する根拠ではありません。

## P01/P03との接続境界

`DPProtocol` / `NeighborPair` と `validate_neighbor_pair` は固定隣接対・actual owner全寄与・両側で同一bytesの公開入力・事前固定事象等の契約を扱います。`no_formal_guarantee` ではepsilon/deltaはnullです。構造整合や当該pairの検査は、許容domain全体のDP又は人物真正性の証明ではありません。人物/household対応、公開権限、全寄与scope、実機構と乱数の資料がunknownなら保持します。DP学習stateをD0/D1ごとに再学習する場合、それは機構内部/出力のjoint transcriptへ含め、同一固定公開 `preprocessing_state` の欄へ入れて条件を緩めません。

`PrivacyEvent` / `PrivacyLedger` と `compose_basic` / `compose_parallel` は、実bytes/contextとtrusted owner・mechanism・RNG等のreviewを条件に単純会計を返す契約です。固定したすべての過去出力に対する条件付きDPが必要で、個々の周辺分布の保証だけでは足りません。parallelはverified disjoint scopeとpartition-local joint DP等が必要です。raw empirical state、未知の人物対応、未検証の乱数や共有秘密channelをzero-costとしません。私有owner/custody証拠はprivate_refs、承認された公開投影だけpublic_refs、accountant codeはaccountant.source_refsという役割を維持します。callback・hash照合は内容/文脈の確認であり、数学的正しさを暗号学的に証明するサービスではありません。

P03はこの対照へ自動接続しておらず、既存fit/sample countをprivacy eventへ変換する機能もありません。会計関数の条件付き数値結果、合成fixture又はP01の整合は、DP機構/RNGの実装・実行・認定、人物/household単位への自動換算を意味しません。形式保証を追加する場合は別のversion/source-bound reviewでmechanism・全入力/公開state・unit/adjacency・RNGと証明を確認します。既存Noneや凍結runを再署名しません。[前処理](dp_preprocessing.md)、[DP契約](differential_privacy.md)、[unit換算](dp_units.md)を参照してください。

## 原典とsource来歴

[DR2014](https://www.cis.upenn.edu/~aaroth/Papers/privacybook.pdf) はDwork and Roth、2014、DOI10.1561/0400000042、Definition2.4、Proposition2.1、Theorem3.16とAppendixB.1を参照します。PDF SHA-256は `599bb0add9a0ec7bf85a6561dbc7619f45403892a19084eb1fe622352ef91ef7`。隣接/全事象の定義と条件付き会計の境界に用います。bootstrap/丸めの具体例は本書の定理として引用せず、この文書の明示モデルからの導出です。

[LiRA2022v2](https://arxiv.org/pdf/2112.03570v2) はCarlini, Chien, Nasr, Song, Terzis, Tramèr、arXiv2112.03570v2（2022-04-12）、§I、§V–VI、TableII、§VIIIです。PDF SHA-256は `f2e97289de8db23180d1627167b07cef7f7e137a5b6c7e7918996d64a8bb68e1`。低FPRでの評価、攻撃構成/学習条件/可視情報による差を読む一次資料です。画像・言語model等の論文内評価値をZooの表へ転記せず、LiRA実装又は原著pipelineを本P06で接続したとも扱いません。弱い攻撃が失敗しても一般的な安全性を証明できないという区別を保ちます。

P06は現151-module treeの関連sourceを静的に読み、旧145-moduleの検証票は歴史的文脈として別に保持します。旧票を現151のruntime認証として扱いません。関連sourceのrevision/hash、全設定、一次資料と手計算のbindingを私有reviewへ保存します。今回の文書追加はPython、共有RNG順、例JSON、checkpoint/receipt、旧auditやreportのbytes/schemaを変更しません。新しい未評価方式はcatalogへ保持し、未解決理由と次の実行条件を個別に記録します。
