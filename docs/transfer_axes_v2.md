# 転移軸の意味契約と同値類台帳（R01-W01）

本書は Zoo 独自の設計仕様 `transfer-axis-semantics-v2` である。family の文字列キー、生成機構、実装、parameter、学習件数、生成件数、母集団 law、corpus、draw、情報条件を区別する。未知性は評価者が根拠付きで登録する比較関係であり、別名や seed の差から自動生成する属性ではない。

これは文書・有限 metadata 例の仕様である。v2 parser/world count の実装と接続は R01-W02、law/corpus/draw の供給と系譜は dataset identity の担当が行う。現在の [generalization v1](generalization.md) の schema、arm、値、RNG、可視入力、拒否条件を変更したと扱わない。旧 plan/checkpoint/receipt の書換え・再封印・再採点は行わず、旧 run は元 source と依存環境で再開する。新 source・新設定・新 claim は新しい output/plan と来歴を持つ。

## 1. 現行検査と新しい意味の境界

現行 `generalization.validate_config` の `unseen_family` は、confirmation の family キーが fit・selection・calibration のキー集合に無いことを検査する。adapter 名と params が同じでも別キーであれば、このキー検査だけから未知機構を除外できない。逆に同名で parameter が変わった設定は、新しい機構名を作らず parameter の差として記録できる。

`new_draw` も現在は既知の開発 family キーを要求するが、law の同一性や確率的独立性の証明を行わない。現在の member_count/background_count/release_count は run 共通で、world ごとの n の違いを新たに受理したわけではない。dataset spec の fingerprint と source ID の検査、固定 source/environment/adapters と既存 run の差異拒否は保持する。これらの再現性検査を、機構同値性や実人口の独立性の証明へ読み替えない。

採録時の現 source は `src/shadow_zoo/generalization.py`、SHA256 `a6cc2d80cd837f35742cf19bd72972ddb85b8b95664c64ad79d31e99418e876d`。`AXES/PERMISSION/validate_config`、`_sources/_identities/prepare`、`fit_attacks/predict/calibrate/score` を静的に参照した。旧レビュー source `60111f703eb4bb0127f6ad94e031a1670012f2b3c0357896b3717135ba6e7cc9` の全 bytes はこの source の prefix として保持され、末尾の metric support 記述 API は転移軸 validator の実装ではない。本書の有限例ではこの module を import・実行していない。

## 2. 評価者用の軸 record

次は将来の `shadow-zoo-transfer-axes-v2` の提案 field 表で、現行 CLI に追加できる設定ではない。ArtifactRef は T04/T08 の共通 `{path, sha256, bytes}` を参照し、別 reader/codec は作らない。参照する bytes・schema/version・役割まで照合し、hash 一致だけで許諾、同値性、独立性、科学的妥当性を認定しない。

| field | 型・内容 | 判定上の役割 |
| --- | --- | --- |
| schema_version | 上記 literal | v1 と別 dispatch。未知 field/version を黙認しない |
| comparison_id / world_id / role | 非空文字列、role は fit/selection/calibration/confirmation | world と比較の対応。role の違い自体を母集団の変化と数えない |
| family_key | 元の表示・routing キー | 科学的同値類の証拠ではない。元 v1 の値も保存する |
| mechanism_ref | 機構の独自 spec 又は原典/原実装監査と適用 domain への参照 | canonical mechanism_id、parameter の意味、同値性根拠を得る |
| implementation_ref | 選択 callable/symbol、実 source/helper/assets、runtime/environment/依存・数値設定への参照 | 同名・同版の実体差も識別。学習済み state は別の由来付き出力参照とする |
| parameters_ref | 型付き全有効値、展開した default、parameter schema/正規化規則への参照 | count/law の欄へ分けた field も full configuration から削除しない |
| law_ref | law_id、unit、joint law、取得・選択・欠損・観測/前処理の意味、根拠と status | dataset 名や seed を law_id の代用品にしない |
| corpus_ref | canonical collection ID、版、収集主体/施設/期間/対象 frame、権限、raw→view 系譜 | 実収集と同 corpus の再分割・再加工を区別する |
| draw_ref | draw_id、law/corpus、抽出設計・単位・元 source、realization/view の親参照、依存関係根拠 | draw の別 ID と、独立な抽出の成立を別に記す |
| counts | 下記の n、b、m、m/n、座標と供給行数 | 学習件数と release 情報量を混同しない |
| knowledge_ref | R03 の canonical K manifest/snapshot・用途/role/game への参照、又は理由付き未取得 | raw/extracted/rule の bytes と実際の許可 projection を保持する |
| past_exposure_ref | E07 等の過去 score/label/確認接触、取得/fit 費用と source の台帳参照 | target score 未観測と過去情報なしを区別する |
| visibility_ref | 評価者 metadata、攻撃者の許可値、公開先・時点の契約 | 評価者側 ID や確認 truth を攻撃入力へ流さない |
| relation_ledger_ref / comparison_ref | 同値・差異・未確認の根拠と事前宣言した変更集合への参照 | 比較全体の claim と反証条件へ結ぶ |

参照先の不足は null と実際の理由・必要資料・次の確認条件を持つ metadata として残せる。対応する未知性・独立性・入力権限が未確認なら、その主張を confirmed にせず、その根拠を必要とする接続を止める。観測済みの固定条件の記述や未評価案の登録を消す理由にはしない。

implementation identity には full source closure と同時に選択 symbol を含める。同じ package hash に複数方式が含まれることを利用して、別 callable を同一実装へまとめない。数値 backend、precision、前処理、trained asset、RNG scheme 等の意味を変える差は根拠付きの実装/数値条件の差として残す。別 draw から得た fitted state はその draw/fit の子出力であり、source が同じというだけで同じ学習状態とはしない。

parameter fingerprint は、version を固定した既存 canonical artifact 規則と型付き schema に束縛する。文字列 `"1"` と整数 `1`、省略 default と実装版で変わる default、列順・preprocessing の差を勝手に同一化しない。law の parameter、生成器の parameter、攻撃器・選択器の parameter、数値設定は役割を別欄へ分け、比較の full setting には全て結ぶ。

科学的 parameter fingerprint と raw full-configuration fingerprint は別に保存する。source-bound parameter schema は各 field を algorithm/numerical parameter、count、law、draw/fit/sample/query の乱数 realization とその親 state のいずれへ対応させたかを明示する。new_draw で機構の有効 parameter が等しくても、draw ID/seed を含む full config は異なり得る。`seed` という名前の field を一律に取り除かず、意味と使用箇所を個別に確認する。RNG algorithm/scheme/backend 自体の変更は実装・数値条件の差である。現 v1 の world.seed は行抽出/並替・fit/sample 等へ使われるため、それを変更しただけで人口 draw だけを介入したとは表示しない。有限例は draw_seed と fit/sample/query の条件を明示的に分けた人工 metadata であり、v1 をその形式へ黙示変換しない。

## 3. 機構の同値類は spec と setting の監査から作る

mechanism_id は台帳への索引である。同じ ID を付けたことも、異なる ID を付けたことも、その関係の証明ではない。class の owner は次を一緒に固定する。

- 機構が定義する入力単位・可視情報、parameter の対応、fit/sample/predict の役割と出力 law/尺度。
- 原著/著者原実装の固定版・hash、又は Zoo/Cup 独自 spec の原 source。無関係な論文を起源にしない。
- 比較した各 setting の source/helper/依存・assets と全有効値。前処理、数値近似、tie、fallback、欠落 trained state 等の実差。
- 同値を主張する入力/parameter domain と意味の粒度、静的な比較結果、未解決事項、必要な数値/backend/lifecycle 検査。

本書の「同一機構」は宣言した parameter 対応を持つ機構族の意味の同一性であり、同じ seed で bitwise 一致するという意味とは区別する。有限精度・regularization・backend の差で同じ名目式に留まる場合、数学的な同値を自動認定しない。具体 setting が退化条件で同じ作用を持つ可能性も別に確認し、family 名の違いだけで新規性を作らない。

| relation status | 必要な根拠・表示 |
| --- | --- |
| verified_equal | 宣言 domain 内の同値性の原典/spec・実装比較が成立。変更のない exact setting の alias も同一にまとめる |
| verified_different | 宣言 domain 内の違いを spec/監査された反例等で特定。異なる表示名や hash だけを根拠にしない |
| unknown / unverified | 原典・parameter 対応・helper・backend 等が不足。理由と次の取得/検査条件を保持 |
| not_applicable | 比較対象にその概念が適用されない理由を明記。欠落を equal に変える値ではない |

同値の domain が違う二つの監査票を、未確認の domain へ推移させない。class の登録は共通 domain の関係を確認して行い、未知の組合せを台帳に残す。有限 fixture の同じ出力や同じ確認得点は、その外側の機構同値性の証明ではない。

mechanism holdout の confirmed 表示には、confirmation setting と **全 fit・selection・calibration** setting の class/実設定を比較し、その適用 domain で未知機構という根拠が必要である。開発 role の alias 同設定、確認対象を既に使った設定、関係が unknown の setting があれば confirmed unseen mechanism とは表示しない。未知性の未確認と、比較の性能差が負又はゼロという結果は別である。

## 4. law、corpus、draw の同一性と独立性

law は実世界の人口 law、固定 corpus の経験分布、宣言した人工生成 law を区別する。joint law の依存構造、観測/選択の条件、unit と parameter が違えば、同じ列名・平均・seed だけで同じ law とはしない。law_id の根拠が無い実 corpus は、観測した corpus 条件付きの結果を残し、人口 law への外挿を unknown とする。

corpus は収集由来と派生版を持つ。同じ raw corpus の別名、split、dedup、変換、seed 反復は新しい独立収集ではない。[record identity の契約](datasets/identity_policies.md)にある値同値、source record、人物/event の区別を継承する。値 hash の一致/不一致だけでは実人物の同一性・独立性を証明しない。別施設・時期・収集 frame を使う場合はその差も axis 又は複合条件へ記録する。

draw_id は取得/抽出事象と realization の索引であり、独立性フラグを兼ねない。独立 draw の根拠は、law と抽出単位、収集/抽出設計、共有 source・人物・時期・cluster・乱数源の関係を評価者が確認して記録する。非交差は依存が無いことの十分な証拠ではなく、異なる seed やファイル名も独立性の証明ではない。同じ人口の追加 release、同じ fit の追加 sampling、同じ corpus の再分割はそれぞれの親を共有する反復である。

`new_draw` を confirmed とする比較は、law/機構/実装/有効 parameter、schema/game/情報契約、n と release 情報量等を固定し、population draw だけが独立に替わったことを要する。独立性の根拠が無ければ `different_draw_independence_unverified` とし、実人口数や人口 CI の分母へ加えない。

law を変えて同じ seed を使った二つの realization は new_draw の条件を満たさない。対応する乱数を使う設計を登録しても、それは依存を持つ coupling の根拠であり独立性の根拠ではない。draw の実差も含む変更集合を示し、law 単独と確認できない場合は law/draw の複合条件として記録する。実現データが偶然同じ場合も、bytes から law 同一を逆算しない。

同じ固定4 corpus の記述 μ4 は canonical collection ごとの重み1/4である。alias を5行目に追加しても実 corpus 数は増えない。[探索転移](search_transfer.md)と同じく、固定 corpus の記述、人口平均の区間、新 corpus の予測区間は別の推定対象とする。独立新収集 G の採取 frame・許可・系譜が不明なら world mean/new-corpus claim は not_established とし、固定 corpus 条件付きの記述は保持する。施設/時期/法の違いを含む G の結果から、corpus 名だけの因果効果を分離したとはしない。

## 5. n、生成件数、release/n の座標を明示する

row-level の例では n は member 数、control も n、b は背景数、m は release_count、ρ=m/n である。将来の count 検証は exact int（bool 以外）の n,b,m>=2、供給行数 N>=2n+b、query 長2n、truth 支持 n/n、生成長 m を必要とする。ρ は約分した正の有理数として m と n の実値から得る。整数にならない m を丸めて補わない。本書で実 dataset の slicing/sample を実行したわけではない。

科学的な count 座標を事前に宣言する。本書の標準は `(n,ρ)` で、実行件数 `(n,m)` と b、N、role/unit も必ず記録する。これにより n 単独の比較は ρ を固定して m を比例変更する条件となる。対して m 固定で n を替える条件では ρ も替わる。この二つを同じ「人数だけの効果」へまとめない。`(n,m)` 座標を使う研究はその宣言と差分も残し、座標の異なる n 単独という表示を混合しない。ρ は n,m から導かれるので、三つを独立な自由 parameter と数えない。

| 基準 n=4,b=4,m=8,ρ=2 | 比較条件 | 標準 `(n,ρ)` の変更集合 | 実 count の差 |
| --- | --- | --- | --- |
| n=6,b=4,m=12,ρ=2 | n 単独、相対 release 量固定 | {n} | n,m が比例変更。query=12、支持6/6、必要行数16 |
| n=6,b=4,m=8,ρ=4/3 | 固定 m の人数比較 | {n,ρ} | n のみ変更でも相対情報量が変わる |
| n=4,b=4,m=12,ρ=3 | release/n 単独 | {ρ} | m が変更 |
| n=6,b=4,m=9,ρ=3/2 | 人数と相対 release 量の複合比較 | {n,ρ} | n,m が非比例変更 |
| n=3,ρ=1/2 から m=3/2 | 無効な要求 | 受理しない | 整数の生成件数に黙示変換しない |

n の変更に伴う member/query/model/output の artifact 差は、親 draw からの割付・派生参照として記録する。これを独立な人口 draw の増加へ数えない。n が違えば query 支持も違うので、同一 query 一件ごとの対効果を測ったと扱わない。固定 source pool での部分集合比較と、別人口抽出を同時に行う比較を分ける。背景数 b、前処理 fit 元、schema、権限等が変わればその実差も追加し、count 欄だけを揃えて他軸固定と表示しない。

## 6. 単独・複合・未確認を区別する判定手順

比較ごとに reference/target の **declared intervention axes**、比較する coordinate system、各軸の関係と根拠、実 artifact の派生差、unresolved axes を持つ。world/role/display ID は追跡用の context とし、seed や artifact の字面の相違を機構軸の差へ変換しない。

1. game/unit/schema、数値/前処理、可視入力と role、情報予算の比較可能性を確認する。違いがあればその条件を変更集合へ追加するか、別の game とする。
2. 各軸について根拠付き equal/different/unknown を求め、宣言と実差を照合する。単独 axis の confirmed は、その軸以外の科学的条件が equal と確認できる場合に限る。未知欄を equal で埋めない。
3. 複数の軸が変われば全変更集合を出す。機構が新しく実装も違う条件は、未知機構への転移の対象として残せるが、機構単独の因果効果を分離したとはしない。
4. source/hash だけが違う実装を、同値監査なしに同一機構の implementation-only 比較へしない。逆に同値監査が成立した二つの実装は、異なる source hash を持っても機構 class は同じである。
5. 不足資料・permission・metadata・scope の不整合は具体的に残し、必要な接続・主張を止める。他方式・予測値・空の同一 record で成功を代用しない。

未確認の関係、負の性能差、独立性の不足は異なる批評である。機構同値性の未確認、draw の依存、law/corpus の移送、学習情報量、n/ρ、校正の適合度、metric 支持、実装失敗を分けて記録する。例えば target FPR の変化は未知機構への適用範囲の材料になるが、移送差と有限標本誤差・校正誤差を分ける必要があり、family の新しい名前からは原因を決められない。原資料の不足を性能劣位の実証に変換せず、有限例の一致を一般性能の証明にも変換しない。

## 7. 外部知識と過去接触は別の情報軸

機構が開発 examples に無いことと、攻撃者が target の機構を知らないことは別である。K に target metadata が含まれる条件は、training mechanism-heldout でも「target 機構情報なし」ではない。family_unknown_transfer の共通閾値・routing と、明示許可された K の内容を混同しない。

K の正本は R03-W01 の `public_knowledge_protocol.md` と canonical SourceReviewRequest/HypothesisSpec、共通 ArtifactRef/closure である。R01 は別の取得 API、K schema、reader、許可判定を実装しない。参照した R03 v5 は私有の静的仕様であり、runtime は G05/G01 の実接続検証待ちだった。公開採用後も、その実際の版・hash・game の適合を確認して接続する。

| 情報欄 | 区別して保存するもの |
| --- | --- |
| research/world-design K | 原典、世界設計に使う facts、許可された fit/selection 用途。これだけで attack fit/predict を許可しない |
| target metadata K | 対象の事前公開された機構/parameter/母集団情報、取得 cutoff、target 接触。family/parameter を本当に公開した game の差 |
| public-reference K | 許可された公開 record・統計、unique source、前処理 fit 元、unit/schema/取得版と権限 |
| past score/labels/history | 元 batch/role、既に見た score/label/確認成績、採取・fit 費用、確認後の更新履歴 |
| target observations | 現 target で開示した score/label/その他情報を recipient 別に数える。q=0 と K/過去情報なしは別 |

R03 が保持する raw/extracted/rule の exact bytes、URL・固定 revision・公表/取得/cutoff・rights・target_contact・missing policy、canonical source mapping と順序付き fact projection を参照する。世界設計用の許可を attack callable の許可へ変えず、評価者 ID/私有 truth/whole plan を payload に入れない。同一 batch の confirmation 由来の内容は、その batch の世界設計・選択・校正・予測へ戻さない。過去 batch の成績由来情報も適応履歴として保持し、新確認 batch で独立性能が成立したと自動認定しない。

K なし/K ありで、確認 population/release/query、基礎 method、fit/selection/calibration の入力と label、予測/閾値 barrier を揃える条件と、同一 compute budget の条件は別に登録する。K により world 数、fit 数、record 数、初期点、calibration、可視 parameter が増えた場合はその変更も報告し、純粋 K 内容の効果へまとめない。関連/無関係/誤った/古い K の対照も事前指定でき、優位は仮定しない。取得欠落・hash 不一致を no-information や別 bundle に黙示変換せず、R03 の明示した欠落分岐に従う。

## 8. 有限対照と反証条件

以下は人工の metadata と式による対照表であり、実人口の draw、機構の実行、学習、転移性能の測定ではない。機構族 T は `emit(values,offset)=values[0]+offset`、別の族 F は `(1-values[0])+offset` と定義し、domain は非空の二値列、offset は宣言 integer とする。I0 は T を直接返す未実行 source snippet、I1 は `first=values[0]` を一度束縛して同じ式を返す snippet、Ix は未取得 helper を呼ぶ snippet。I0/I1 の同値はこの domain の式の置換で確認し、Ix を代用品で埋めない。F と T は offset=0, values[0]=0 の条件で出力1/0という反例を持つ。これらの snippet は実 source bytes として私有監査票へ固定するが、本単位で import/call しない。

基準 A は T/I0/offset=0、law=Bernoulli(1/4)、canonical corpus C0、draw D0、n=4,b=4,m=8、Kなし。独立 draw の正例は、人工の積 law という**宣言した数学的条件**での例であり、seed 差を検査して実人口の独立性を認定したものではない。

| 対照 | 根拠と実差 | 判定・反証条件 |
| --- | --- | --- |
| A と alias-A | source/全有効値/意味参照が同じ、表示キーだけ違う | alias-only。unknown mechanism の正例にしない |
| 同名 A、offset=1 | T/I0 は同じ、parameter のみ変更 | parameter axis。名前の一致で差を消さない |
| 同 law、D1 | T/I0/parameter/count/情報固定、積 law の独立 draw 条件を宣言 | new_draw の数学的正例。実収集へ転用するには別の独立性根拠が要る |
| 同 law、D2、独立性根拠なし | draw ID は違うが共有 source/cluster 関係が不明 | different draw、independence unverified。new_draw confirmed としない |
| 異 law、同 seed=7 | Bernoulli(1/4) と Bernoulli(3/4)、draw も別 | law/draw 複合。new_draw 条件の反例。同 seed から law を同一化しない |
| I0 と I1 | source bytes は違うが上記 spec/domain で同値 | implementation-only の数学的正例。bitwise/RNG/backend 一般の証明ではない |
| I0 と Ix | 同機構という tag だけ、helper/数値挙動が未確認 | mechanism relation unknown、implementation-only や unseen mechanism を confirmed としない |
| T/I0 と F/IF | conditional kernel が異なり implementation も変わる | {mechanism,implementation}。新 class 比較を保持し、機構単独の効果へしない |
| C0 と C0 の別 split | 同じ収集 source/人物 frame の派生 | corpus 条件付き view。独立 corpus/人口が増えたと数えない |
| C0 と新 collection C1 | 実資料・law・独立性が未提示 | collection/source 不足を保持。固定 C0 の記述は消さない |
| 同法同件数で K を追加 | 許可した人工 knowledge descriptor のみ差 | K axis。target metadata を含めた場合はその可視 game も明示 |
| 同じ K 名で raw/extracted/rule/版が違う | K の実体差 | knowledge/source の差。旧同一 run の再開成功にしない |
| K と同時に fit label/record を追加 | K と開発情報の双方に差 | 複合情報条件。K だけの増分効果とはしない |

人数/生成件数の5対照は §5 と同じ exact rational で確認する。人工 Bernoulli の P(X1=1)=1/4 と3/4は異なり、独立な Bernoulli(1/4) 二変数の P(X1=X2=1)=1/16 である。共有変数 X2=X1 なら同じ周辺 law でも同確率は1/4で、周辺一致と独立性を区別できる。これらは Fraction の恒等式確認で、実 RNG 抽選・人口推論ではない。

人工の4 canonical corpus 値 [1/10,2/10,3/10,4/10] の μ4 は1/4。C0=1/10の alias を足した単純5行平均11/50は別量であり、canonical corpus 重みを変える根拠にならない。人口 CI/new-corpus 予測区間はこの人工例では未確立である。

## 9. 後続の接続と主張の扱い

R01-W02 はこの意味契約と供給 metadata、world count・source/plan の対応を実装し、alias/不足根拠/宣言外同時変更を prepare 前に拒否する。source/runtime/RNG、method ごとの入力権限・式・fit/predict・尺度・tie/fallback・依存・全 concrete setting を別に再監査してから接続する。文書や有限例の成立だけで method 接続又は実性能を承認しない。

[study-contract](study_contracts.md)へ比較の game/scope、axis と根拠 status、metric/支持、反証・未確認理由と実行 evidence を結ぶ。R01、E07、B09、AC09 は共通台帳を参照するが、本書だけで package の他 work が完了したことにしない。B01/Q08 の収集・系譜証拠、R03 の許可 K、AC09 の確認 bundle が未提示なら、該当する独立確認/接続の条件を未充足として残す。

開いた評価 batch の入力・仮説・比較 roster と同値性判断を版付きで固定する。後の訂正・source/parameter/許可の変更には親参照付きの新 artifact/batch を登録し、既存の raw 記録・凍結結論を保持する。研究 catalog に数値上限を設けず、新しい機構は既存方式の失敗を待たない。未評価案は実際の延期理由と次の実行条件を持って残す。
