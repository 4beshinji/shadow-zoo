# 探索転移の情報予算と corpus 外側確認（E07-W01）

本書は Zoo 独自の設計仕様 `search-transfer-protocol-spec-v1` である。
過去情報を使う探索手続きと target 内 cold-start を別の情報条件として比較する。
[探索比較 E01](search_comparison.md)の開示課金・確認 barrier と
[目的値 E04](search_objectives.md)の metric/支持/可否を参照し、両文書を変更しない。
将来の `transfer-search-v1` input を明示した `shadow-zoo-comparative-search-v1` に接続するための
manifest・解釈・有限例であり、現行 CLI が受理する設定や実装済み adapter ではない。
実 corpus、trained prior、利用許可、独立性、転移性能を実証する成果物ではない。

既存 `bayesian_search.propose` は現在 run の observations だけで固定 Matérn/EI を fit する。
外部 prior/state を受け取る引数はなく、`cross_evaluation` は dataset 内の調整を扱う。
既存 API・v1 設定・値・順序・RNG・拒否条件へ暗黙の転移を追加しない。
E07-W02 の初期点/prior mean/multitask 接続には完成 source と全 setting の別監査が必要で、
本書から Swersky 等の原著再現や著者実装一致を認定しない。原実装 revision の取得・比較は未実施。
旧 run/receipt/source/anchor は保持し、旧 run は元 source/依存 snapshot でのみ再開する。
新 Python file 追加も package source identity を変えるため、新接続は新 output/plan hash を使う。

<a id="information-budget"></a>

## 過去情報と target 観測を別々に数える

一つの target 観測は、事前固定した target setting/seed block の全 score vector を
一つの policy へ開示する事象である。初期点の評価も E01 と同じく課金する。
開示数 q は compute call 数でも label 行数でもなく、recipient ごとに数える。
同一 receipt の再開検証と新しい数値の開示を区別し、score 以外の追加 metric/label/oracle 表を
無課金で加えない。target schema/background からの許可 descriptor は score 観測 q と別の情報欄。
したがって q=0 は「target score 未開示」であって「target の情報を一切使わない」ではない。

| ledger component | 必須の内容と単位 |
| --- | --- |
| past sources | corpus/収集 source/派生 graph、版、期間・施設・人物 scope、公開/私有区分、permission/取得日時と参照 hash |
| past observations | 開示 setting ID と実行契約、seed block と各 seed score、metric/単位/role、全開示 event と recipient、unique 設定数と再開示数 |
| past labels | 誰がどの fit/選択/採点で何の label を読んだか、直接読んだ件数・unique 支持・由来。score 由来の label 使用と、policy への raw label 開示を区別 |
| past confirmation history | 過去に開封した確認値・失敗・負差・選び直し・文書/descriptor/prior 改訂の全履歴。確認値を一度読んだことを public/sunk という名前で消さない |
| past trained state | payload kind、元学習 procedure/source/revision、全 input/feature/target/unit、前処理/standardization、fit seed/hyperparameter、権限、state bytes/hash と独立期待契約 |
| target observations | 現在 q、target に関係する過去開示数、setting/seed block/ordered query/source hash、実際の開示 vector、recipient、history hash |
| target side information | schema/許可 background の descriptor 入力・列・取得範囲・artifact/計算 spec、可視情報量と計算費用。descriptor を score 観測へも無情報へも読み替えない |
| costs | 原データ取得/label/過去探索/確認/descriptor/rule-fit/prior-fit/保存/target fit・採点の費用。実測、推定、未知、仮想算術を別 status にする |

過去 asset の全 score と確認履歴を受け取る initial/prior policy は、q=0 でも past_information>0。
policy が raw labels を直接読んでいなくても、由来の score/state が label 依存ならその来歴を残す。
未取得の歴史件数を 0 と補完せず、unknown と不足資料/next_condition を記録する。
過去 asset の閲覧は許されても、その model/state の配布・target 用途への再利用まで許可されたとは限らない。
[model custody](model_custody.md)の recipient/task/column 権限を別に検証する。

<a id="lineage-and-holdout"></a>

## lineage、alias、外側 holdout の manifest

次の設計 field を一つの immutable な manifest へ束縛する。現在の dataset parser の field 追加ではない。

| field 群 | 意味 |
| --- | --- |
| corpus identity | 表示名、canonical corpus ID、実 artifact 版/hash、収集 owner、license/取得条件、authority/revision/status |
| lineage | root source、derived_from 辺、再分割/再標本化/前処理/再命名の由来、既知 alias、schema 変換と等価性根拠 |
| overlap scope | record/person/household/facility/期間の照合範囲、namespace、crosswalk、片側欠落、交差件数、unknown_reason。私有対応は評価者が保持 |
| transfer axes | mechanism/implementation revision/parameters/law/draw/n/release/corpus/施設/時期、各 effective axis と同値性 status |
| outer split | 過去 fit/selection/calibration と target holdout の lineage component、割当 seed/規則、全 artifact・source scope と既知交差検査 |
| inner split | 過去 corpus だけで descriptor/rule/prior/hyperparameter を選ぶ内側 fold、過去確認の開封履歴、採用理由と負結果 |
| target roles | 許可 descriptor background、target development selection、独立に宣言した nonmember calibration、confirmation と各 ordered roster/source binding |
| state/use policy | schema/単位/列順/前処理意味の対応、対象 task/game、許可 recipient/用途、state/code/input hashes、拒否理由と次の実行条件 |

同じ root source の再分割・再命名・決定的変換を derived_from graph の同じ component に置く。
外側 fold はこの component を分割しない。表示名が違っても一部だけ過去 fit に入れて、
残りを「未知 corpus」として確認する配置は `lineage_overlap` で受理しない。
同じ root からの new draw を調べる研究は別の within-source/new_draw view として残せる。
corpus-heldout や新収集人口の実証へ読み替えない。

同じ candidate spec の別名も新機構にはならない。元 method source/parameter/前処理/実行契約へ
canonical ID を対応させ、alias の追加で target 数や情報予算の枠を増やさない。
feature 次元・単位・background scale が変わる場合、同じ bandwidth 数値の意味は同じとは限らない。
同一性又は明示した変換規則を監査し、不明なら incompatible_schema/unknown_equivalence を保持する。

人物交差の判定は明示した namespace/crosswalk/時点/収集範囲に限る。
source ID 非重複、異なる corpus 名、seed の違い、ID hash の違いは人物や人口の独立性を証明しない。
権限と lineage が確認できる固定 corpus 条件付き比較と、独立新収集 corpus への一般化を別 claim にする。
未確認の実名 corpus や新人口 G の取得元を推測して作らない。

### 有限 alias 例（実在の corpus ではない）

| 表示名 | canonical/root | 派生関係 | 外側確認での扱い |
| --- | --- | --- | --- |
| A-full | A / source-A | 原表という仮想宣言 | 過去側に置いたら同 component を過去側に保持 |
| A-split1 / A-renamed | A / source-A | 再分割 / 再命名 | A-full から分離した未知 target として登録不可 |
| B / B-alias | B / source-B | 同じ取得物の別名 | target 名が二つでも canonical target は1 |
| C | C / source-C | 関係未確認 | record/source の宣言範囲で別でも人物 crosswalk は unknown |

既知 graph に A→A-split1 と A-split1→A-renamed があれば、推移的に同じ component。
過去={A-full}、target={A-renamed} は拒否する。
過去={A-full}、target={B,B-alias,C} の canonical target は B/C の2つだが、
人物・独立収集の根拠が無いので independent_target_count は null とする。
固定 target2の記述を independent n=2 の推論へ変えない。
過去台帳に B の確認閲覧が後で判明した場合、current q=0 でも target-related history は非0。
その B を手続き選択から未接触の outer holdout と呼べず、履歴を消さず target_history_overlap を記す。
次の独立確認に必要な新しい取得資料を残し、その間も別の開発・方式の作成は進められる。

<a id="descriptor-permissions"></a>

## descriptor と学習の権限

descriptor の入力を target の schema metadata と、用途許可のある background B_desc からの
事前固定した集約量に宣言する。使用しない場合も schema_only / none と明示する。
列順、単位、numeric/category 定義、missing/unknown-bin policy、標準化と計算 source を固定する。
B_desc を許可したことは hidden target label、target confirmation score、私有 source/person/family ID、
秘密 rare mask を descriptor へ追加する許可ではない。hash 化や列名変更も権限を変えない。
release/query を descriptor に含める拡張はこの基本 setting とは別の可視情報条件で明示監査する。

どの descriptor を使うか、どの past corpus を重み付けするか、initial mapping、prior mean、
multitask kernel/hyperparameter は過去 corpus 内の inner fit/selection で決める。
その選択に外側 target の fit/selection/calibration/confirmation score・label を混ぜない。
固定した規則が target の許可 background から descriptor を計算する行為と、
target の正解を見て descriptor/規則を選び直す行為は別である。
後者の確認情報は adaptation history として継承し、新しい確認 batch を要する。

単位・列意味・前処理・target/game が合わない prior、state の source/hash/権限が不明な prior は
接続を停止し不足理由を返す。cold-start や別の estimator を代わりに実行して prior 転移成功とはしない。
trained state を受け取ることと、その原学習・権限・信頼性を認証したことを区別する。
任意コード/unsafe payload の実行許可はこの文書では与えない。

<a id="four-comparators"></a>

## 四つの比較条件と確認 barrier

| comparator | 過去情報と変更点 | target 開示の公平条件 |
| --- | --- | --- |
| cold_start | past score/labels/state を policy へ渡さず、事前の初期規則を使う | 同じ q、seed block 幅、target metric/role/入力・source/query順、確認機会 |
| initial_transfer | 過去だけで決めた初期 setting/順序を移す。target score の初期開示は q に課金 | 初期点が異なることを intervention として表示。以後の基礎更新規則・残り budget は対照と対応させる |
| prior_transfer | 過去 state の prior mean 等を固定し、新 target 観測で更新する | 同じ q と評価契約。prior/task-kernel mode、source/state/fit権限と追加費用を区別 |
| unrelated_information_control | 事前に無関係と定義した過去情報、又は事前固定 permutation を使う対照 | 過去の情報量・取得費用・fit procedure をできるだけ対応させ、関係だけを変える。target 得点を見て無関係表を選ばない |

E01 の同じ初期集合による algorithm 比較を、この initial_transfer 比較へ黙って変換しない。
本書では **初期情報/初期点の変化自体**が別の比較介入である。共通にできない初期 ID の差を明示し、
同 target 開示数だけで全情報量が同じとは呼ばない。
prior と initial が小さい q で同じ trace を持つ場合も、別の機構効果を識別できたとはしない。
無関係という対照名から確率的独立性を認定しない。以下の U は過去 setting の事前固定 permutation
[0,3,1,2] という placebo であり、本物の無関係 corpus を取得した証拠ではない。
無関係対照が正の差を出すことも可能で、その存在を異常や実装失敗と決めつけない。

過去側だけで全 policy/rule/descriptor と E04 objective/constraint を固定し、その hash を
E01 pre-score commitment へ参照する。target の現在 q と過去関連開示を別に記録する。
q=0 ではまだ target score を見ていない first proposal を示せるが、観測済み incumbent や
target 確認成績を捏造しない。q>0 の推薦は事前指定の usable 観測/可否規則から得る。
feasible/support 不足なら E04 の no_recommendation/unknown を保持し、過去の高得点で補完しない。

全 target × comparator × 指定 q の推薦・対照・選択 state を封印してから確認へ進み、
全確認予測/閾値を封印後、trusted evaluator だけが確認 truth で採点する。
target development の観測から prior を更新できる mode でも、target 確認値は更新・再推薦に使わない。
開発用/確認用 nonmember 校正と支持も E04 の role/unit/scope に従って区別する。
外側 target の結果を読みモデルを修正した場合は、その target は以後の過去情報であり、
以前の確認を新しい未接触 target の証拠として再利用しない。

<a id="finite-transfer-fixtures"></a>

## 正・無・逆相関の仮想曲面と q=1 の算術

これは4 setting a,b,c,d の有限 lookup 表であり、corpus/GP/prior の実験ではない。
raw metric は maximize の仮想 AUROC 尺度とし、seed block は2つの同値な仮想 score を持つ。
過去の開発 block は seed=[11,12]、過去確認1block は seed=[21,22]、
target block は seed=[101,102]。同じ数値の反復は独立性の証拠ではない。
過去 P=[1/5,2/5,3/5,4/5] だけから定めた initial/prior の first proposal は d、
cold の宣言 first は a、事前の無関係 U=[1/5,4/5,2/5,3/5] の first は b。
prior はこの**指定された first preference**の算術だけであり、trained prior/GP を作っていない。
q=0 ではこれらは提案で、target score 開示は0、確認値は未開封。
q=1 で各 policy が自分の1 setting block を開示すると、唯一の観測 setting が推薦になる。
曲面全体はこの文書の手 oracle 専用で、未観測側を policy に渡した trace ではない。

| target fixture | a,b,c,d の仮想曲面 | P との相関 | cold(a) | initial(d) / prior(d) | unrelated(b) |
| --- | --- | --- | --- | --- | --- |
| T-positive | [1/5,2/5,3/5,4/5] | Pearson +1 | 1/5 | 4/5、対 cold 差 +3/5 | 2/5、差 +1/5 |
| T-zero | [1/2,4/5,4/5,1/2] | Pearson 0 | 1/2 | 1/2、差0 | 4/5、差 +3/10 |
| T-negative | [4/5,3/5,2/5,1/5] | Pearson −1 | 4/5 | 1/5、差 −3/5 | 3/5、差 −1/5 |

Pearson は4つの setting の中心化した積和から求めた有限曲面の記述で、
母 corpus の相関や学習された task kernel の値ではない。T-zero でも unrelated 対照には正差がある。
「相関0だから転移利得は常に0」という一般則をこの例から主張しない。
この表の score は仮想の固定確認 lookup としても同じ値を割り当てて差を計算する。
新たな確認データを生成・観測した証拠ではなく、確認差 reducer の期待算術を示すだけである。

<a id="estimand"></a>

## target macro、負の転移率、未知の人口

metric/target/game/unit が比較可能な canonical target t ごとに、同じ確認 block 上の
`D[t,p]=mean_b(metric[p,t,b]−metric[cold,t,b])` を raw 差として残す。
有利方向の advantage は maximize なら `A[t,p]=D[t,p]`、minimize なら `A[t,p]=−D[t,p]`。
固定 target 集合 T について raw macro=`sum_t D[t,p]/|T|` と
advantage macro=`sum_t A[t,p]/|T|` を別 field で保存し、元 metric の単位を保持する。
負の転移率は **`count(A[t,p]<0)/|T|`**。
事前に practical δ を使う場合は **`count(A[t,p]<−δ)/|T|`** を別名で併記する。
minimize の raw D<0 は改善であり、負の転移に数えない。
δ と同点の扱いは score 開封前に固定する。0 は負に数えず、δ 境界も strict < とする。
seed 行数で target を重み付けしない。empty/unknown/unsupported を0補完又は黙って drop しない。
必要 target が未評価なら intended macro は not_established とし、観測済み部分集合の記述を別表示する。
全 target の絶対値、対 cold 差、支持、費用、status と未完了理由を保持する。

上の3つの**仮想** target で initial/prior の差は [+3/5,0,−3/5]。
等重み macro=0、負の転移率=1/3、δ=1/10 の実用的負転移率も1/3。
unrelated の差は [+1/5,+3/10,−1/5]、macro=1/10、負の転移率=1/3。
正の転移だけを抜き出さず、負差・差0・δ未達も有効な完了結果として残す。
追加の minimize 手計算は MAE を単位とし、cold=1 に対して candidate=2/5,1,8/5。
raw D=[−3/5,0,+3/5]、advantage A=[+3/5,0,−3/5] なので、
raw macro=advantage macro=0、負の転移率と δ=1/10 の実用的負転移率はともに1/3。
MAE candidate=11/10、cold=1 の境界は D=+1/10、A=−1/10。
負転移ではあるが strict `A<−δ` は偽で、実用的負転移には数えない。
maximize の candidate=9/10、cold=1 も同じ A=−1/10 となり同じ境界分類。
これらは同じ MAE 内又は同じ AUROC 内の判定だけを行い、異なる metric/単位の raw macro を混合しない。

別名 T-positive-alias を重複追加しても canonical target 数3とこれらの値は変わらない。
この3条件は実在の独立 corpus 数3ではなく、人口区間/新 corpus 予測区間は null。

同じ固定4 corpus を集計する別 view μ4 は各 canonical corpus の重み1/4という記述であり、
本書の3曲面例とは別の target set である。B09 の実名や独立新収集 G を推測しない。
G の取得 law・許可・lineage が未提示なら world mean / new-corpus claim は not_established。
固定 corpus 条件付き差の記述、人口平均の信頼区間、新 corpus の予測区間を区別する。
独立収集の根拠が無い seed/query/release/再分割反復へ人口標本数や区間を与えない。
転移優位を protocol 受入条件にせず、corpus を替えて差が消える、情報量を対応させると消える、
又は負になる結果も適用範囲の反証・未支持として保持する。

<a id="costs"></a>

## 原費用の全課金と既存 asset の償却

過去費用を `past_acquisition + past_scores + past_confirmation + rule/prior_fit + storage`、
target 費用を `descriptor + target_observation + confirmation` に分け、全課金はその和。
既存 asset 償却 view は、事前の利用回数 K/配賦規則を明記した `past_cost/K + target_cost`。
元の過去費用、K、配賦先、実利用数、未償却残高を別に残し、情報量まで1/Kにしない。
未知費用を0にせず、実測総額のない model の推定値には status と根拠を付ける。
同じ past artifact を initial/prior が再利用するとき、policy ごとの全額帰属比較と
実際の unique 計算総額を別集計し、共有計算を物理的に二度実行したと表示しない。

以下の費用表は **1 target × 1 policy recipient ごと**で、3曲面をまとめた campaign 総額ではない。
3 target すべてを計数するなら今回 target component は3×6=18となり、過去 asset の共有・
全額帰属・償却 K/配賦 scope はその集計について別に宣言する。
以下は実測秒でない仮想 cost unit、K=4、q=1、target descriptor=1、target block=5、
確認費用は未実施/別欄とする。過去 score/確認の作成費は仮想値60、initial rule fit2、
prior/無関係対照 fit10、cold の過去費用0。fit の実行はしていない。
この仮想60は開発score作成48+過去確認12。取得/保存/未実施確認費用はこの cost model の対象外で、
実際の未知費用を0と置いたのではない。表の全課金は明示した仮想 component 内の全額帰属である。

| policy | past score blocks / seed scores / past確認履歴 | past 原費用 | target 今回費用 | 全課金 | 償却 view |
| --- | --- | --- | --- | --- | --- |
| cold | 0 / 0 / 0 | 0 | 6 | 6 | 6 |
| initial | 4開発+1過去確認 / 10 / 1entry | 62 | 6 | 68 | 43/2 |
| prior | 4開発+1過去確認 / 10 / 1entry | 70 | 6 | 76 | 47/2 |
| unrelated | 別の事前指定Uで4開発+1過去確認 / 10 / 1entry | 70 | 6 | 76 | 47/2 |

q=0 の時点でも initial/prior/unrelated の past score blocks は5、seed scoresは10、
見た過去確認履歴は1entryのままで、target score 開示だけが0。
この仮想表の policy への直接 raw label 開示は0であり、実データの label 取得実績ではない。
実際の score 生成で誰が label を使ったかは上の来歴欄で別確認する。
過去 P の同じ4 setting と同値な2 seed を10個の独立 corpus に数えない。
全額/償却のどちらの報告でも target q は全 policy で同じ1であり、既存の確認費用を無料とはしない。
確認が未実施の表から end-to-end 完了費用や確認性能を確定しない。

<a id="unresolved-inputs"></a>

## 未取得 input と次の条件

| 不足 | status / この文書の範囲 | next_condition |
| --- | --- | --- |
| 独立 corpus/人物/施設/期間の辞書とcrosswalk | independence_unknown、条件付き記述のみ。独立 n/人口区間は未成立 | owner の namespace/収集範囲/crosswalk と B01/Q08 identity 契約に照合 |
| 利用許諾・state 配布/target 使用権限 | permission_unverified、当該実データ接続は未実行 | issuer/revision/用途・recipient を含む取得/license/custody を検証 |
| past score/label/確認開封履歴 | past_history_unknown、q=0 を無情報とは呼ばない | 全 receipt と閲覧/改訂 event を閉じた lineage graph へ結ぶ |
| 原 trained prior/state/source/schema/standardization | missing_trained_state / incompatible_schema / unknown_provenance | 原 asset の実 bytes・独立期待契約・許可 fit/input と codec を新 source-bound 監査 |
| 新 corpus G の law・取得根拠 | new_corpus_not_established | 独立収集と権限・比較可能な game/metric を記録し新 batch へ |
| task kernel 原著/原実装/backend | source_review_pending、multitask 接続は未認定 | E07-W02 の一次資料/revision、task相関/fit-predict/依存設定を静的比較し必要な動的監査 |

これらは該当 setting の独立確認・実行接続に必要な条件であり、文書・型・仮想 fixture や
新機構の開発を既存方式の成績に依存させない。catalog は継続して保持・追加し、各未評価案に
実際の理由と次の条件を残す。資源測定は batching/concurrency の根拠であり研究価値の判定ではない。

## 原要件・監査の引継ぎ

原仕様は E07-W01、E07 原調査/QA、WP-transfer_workflow-01 の lineage/情報予算契約。
QA は過去情報と target q の区別・四対照・確認履歴・人物非独立・descriptor権限を保持している。
planning QA の E06 修正は inactive metadata の別件であり、E07 の原要件を免除するものではない。
将来は共通 transfer axis/identity 正本を参照し、この文書から別の reader/body を複製しない。
現在 source の validate_config/propose/run と cross-evaluation の scope、E01/E04 の凍結文書、
本書/全仮想値/期待式・stdlib 検算・依存 lock を新しい source-bound review へ結ぶ。
本作業の受入は原要件と有限算術・status の整合であり、実データ接続、prior 学習、GP、
転移 runtime、method の原著再現・著者実装一致や科学的優位を実施済みにはしない。
