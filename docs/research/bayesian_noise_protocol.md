# D02-W02: ベイズ探索 noise 研究の事前登録仕様

共通の推定対象・観測 block・noise/covariance 単位・費用は
[一つの共通語彙](noise_observation_protocol.md) を正本とする。
本書は将来研究の完成した登録案であり、GP 実行・表データ評価・coverage 成立の結果ではない。
原 work の `depends_on=[]` を保持する。D02-W01 の検証を完了済みとは称さず、その将来作業も
本書の着手条件にしない。通常の `bayesian_search.propose/_evaluate` は変更しない。

## 既存契約と今回の境界

現 source の `propose` は符号を揃えた観測 mean を中心化し、固定 signal variance と
Matérn 5/2、`alpha=optimizer['noise_floor']`、`optimizer=None, normalize_y=False` を使う。
`_evaluate` は固定 seed 群の mean と `np.std(scores)`（ddof=0）を保存し、
`repetition_std` は GP fit に渡さない。alpha は明示正則化であり、実測 noise 分散ではない。
本書では既存 alpha を実測 variance に置換せず、latent posterior と新観測予測を区別する。
1.9.0 原実装/posterior の直接 solve 一致は D02-W01 の別検証事項として残す。
旧 API/通常 score/凍結 run/checkpoint/receipt/seal と source guard は保存する。
本研究を実装する時は新 kind/plan hash/output root と新監査票を使用する。

## 登録票と三つの claim

| claim ID | target / 観測 noise | 可視入力・独立単位 | primary outcome |
|---|---|---|---|
| fixed_seed_mean | 共通語彙 F_S(D,x)。固定 S の未開示値に関するモデル不確実性 | development D と許可された S の開示。S 自体は独立 corpus ではない | 固定 roster 目的に対する推薦誤り/後悔。seed SEM を母集団 CI にしない |
| processing_rng_expectation | 共通語彙 M(D,x)。D 条件付き処理 RNG の score/block noise | D 固定、登録済み独立処理 block。CRN は設定間 covariance を伴う | 既知合成 M の latent interval nominal90% coverage、推薦後悔 |
| unseen_corpus_expectation | 共通語彙 T(P_D,x) または探索 policy の corpus 期待性能 | lineage/permission を確認した独立 corpus/cluster、新 owner truth | 独立 corpus の盲検確認差/後悔と corpus 単位の不確実性。別 batch |

方向は最大化、score 単位 u、同じ候補/metric/重みを全対照に使用する。
表データではこの u と方向/許可 metric を別途実値で登録し、合成 u を大会得点へ読み替えない。
開示は development だけ。calibration は指定した別 draw/fold に限定し、最終確認 truth は
新 source owner が管理する。候補 roster・各推定対象・primary outcome・全モデル設定・
開封条件・全費用を登録し、予測/推薦 seal 前の確認採点を認めない。

## 並列 catalog と監査の着手点

次は別 policy kind。どれかの得点悪化を他の研究着手条件にしない。
catalog に数値上限を設けず、今回の開いた研究 batch の比較集合だけを固定する。
未評価/未接続の項目は理由と次条件を残す。原著 pipeline 再現、推定器 adaptation、
Zoo 独自合成仕様を区別し、互換テストだけで fidelity を認定しない。

| kind | 宣言する式/対象 | 原典・原実装の監査着手点 | 今の状態・次条件 |
|---|---|---|---|
| fixed_alpha | K+αI、αは固定 u² の正則化 | 実際の Zoo `propose` と pinned sklearn1.9.0 `_gpr.py.fit/predict`, kernel parameter 単位。原典 [GPML](https://gaussianprocess.org/gpml/chapters/), ch2 | 現契約を静的に確認。D02-W01 の公式 revision/実 bytes/posterior oracle を完了したとの主張なし。将来設定ごとの再照合後に研究接続 |
| known_setting_variance_oracle | K+diag(v_x/m)、v_x は一処理 draw 分散、m は block 幅 | 本書の Zoo 独自既知-noise spec。GPML ch2/9.2 の noise と latent 予測を比較。`alpha` 配列だけで CRN 全 covariance を表現したと称さない | 研究仕様。対角 noise の backend、target 単位、予測式、全設定/lock を監査して接続 |
| log_variance_model | noise variance>0 を log scale の別モデルで推定 | [Goldberg/Williams/Bishop NIPS1997](https://proceedings.neurips.cc/paper_files/paper/1997/hash/afe434653a898da20044041262b3ac74-Abstract.html), input-dependent-noise paper。noise level の log と variance の log は係数2を照合し、MCMC/inference も比較 | primary abstract/書誌を確認、原実装 revision/完全な inference backend 未取得。原資料・code/model/prior・fit/calibration 集合を特定取得し、source-bound audit 後に固有接続。他法で代用しない |
| known_CRN_covariance_oracle | K+Σ_block、off-diagonal を含む | 本書の既知合成式、[Ankenman/Nelson/Staum stochastic kriging](https://doi.org/10.1287/opre.1090.0754)。原論文の intrinsic/extrinsic 区分と full covariance/replication handling を比較 | 著者/出版社 metadata・abstract 参照、完全本文/原実装 code は未取得。該当原資料/implementation revision・full covariance backend を取得比較し固有監査。現在 GP に行列 alpha を無理に渡さない |
| estimated_CRN_covariance | K+推定Σ、PSD/縮小/stream 共有を明示 | stochastic kriging と [CRN研究の著者 publication list](https://users.iems.northwestern.edu/~nelsonb/pubs.html) を取得先の入口にする。具体 estimator の原仕様・原実装と bias/PSD 修復を別途特定 | 未接続。pair/block 数の設計と推定器原本、失敗時の状態、全設定監査が次条件。現例二 seed の covariance を安定推定済みと扱わない |

ここでの文献閲覧は原典着手点の確認であり、未取得の完全本文/著者 code を取得済みにしない。
監査票は URL/revision/取得範囲と実 bytes の SHA を区別し、source-reader の真正性確認と
人による意味比較を分離する。新接続の前に primary 原本、import closure、lock、具体設定、
入力権限、前処理、fit/predict/出力 scale、ties/fallback と数値疑義を改めて照合する。

## 合成研究 batch S1（将来実行・GP 未実行）

本書が原仕様の既知モデルを使う。候補 X={−1,−.75,−.5,−.25,0,.25,.5,.75,1}、
評価 grid H={−.875,−.625,−.375,−.125,.125,.375,.625,.875} を固定する。
一つの corpus 相当 draw j で owner は A_j∼N(0,1)、B_j∼N(.25,.25²) を独立抽選し、
f_j(x)=A_j x+B_j x² を生成する。f_j はその draw の既知 latent processing-RNG mean。
探索側には latent A/B/f/H の truth を渡さず、可視 (x,Y) と宣言済み noise 条件だけを渡す。
公開された式の知識と、隠された実 draw の係数/score へのアクセスは分ける。
これは実データ corpus の抽出過程や人口を模したと主張するモデルではない。

独立な standard normal Z_jbr と Z_jbrx から
ε_jbr(x)=s(x)[√ρ Z_jbr+√(1−ρ)Z_jbrx]、Y_jbr(x)=f_j(x)+ε_jbr(x)。
j（独立 draw）、b（seed block）、r（block 内処理 draw）の stream は独立とする。
共通 Z は同じ (j,b,r) の設定間だけで共有する。s(x)=.2 または .1+.2|x|、
ρ=0 または .6 の2×2 regime。各 block_width=m=4、
Var(blockmean_x)=s(x)²/4、Cov(blockmean_x,blockmean_z)=ρs(x)s(z)/4（x≠z）。
同じ x 自身の variance は s(x)²/4 であり、ρ倍にしない。
Σ はこの生成式の Gram 表現により PSD。負の variance/非対称/不正 shape は停止する。
既知 covariance oracle は現実データでこの情報が既知であるという仮定ではない。

D02 は predictor/noise model を固定し、E05 は配分 policy を別因子として定義する。
D02 の校正対照は全方法で同じ三設定 x=−1,0,1 を各2独立 block 開示（q=6,n_seed=8/設定）。
GP likelihood は一 action の block mean を一行とする6行で、三つの設定平均へ潰さない。
v_x=s(x)² は一処理 draw の variance、m=4 なので行の対角 noise は s(x)²/4。
異なる x で同じ block_id の行間だけ rho*s(x)*s(z)/4、異なる block_id 間は0とする。
同じ x の二 block も独立の別行とし、追加の m 除算や黙った再平均を行わない。
fixed-design coverage では同じ (j,regime,x,block) の観測 Y/noise tape を全モデル間で共有する。
各 policy の受領開示 q は別計数し、data の共用を無料の初期開示とはしない。
method 別 RNG 名は inference/acquisition の内部乱数用であり、比較の data truth/noise tape を
勝手に独立化しない。posterior coverage は固定設計の draw で比較し、
探索後に選ばれた点だけの coverage にしない。
モデル対照は fixed_alpha α=.01u²、known diagonal、known full covariance oracle。
log-variance/estimated-CRN は catalog に残し、固有監査を満たした方法だけを新 batch に登録する。
この二モデルを既知 oracle に置き換えて同じ method ID で測定しない。
共通比較には signal variance=1u²、Matérn5/2 lengthscale=.4（x 単位）、center-only、
hyperparameter optimizer off、direction=maximize を将来の明示設定案とする。
推定 mean の取り扱いを含むモデル posterior 式と数値 backend は将来の source-bound review 対象。

推薦比較の別 arm では初期 x=−1,1 を各1 block（q=2）から q=6 まで進める。
候補選択 policy は固定 EI と重複なし一様 setting、宣言順の各対照を登録し、
E05 の再反復配分とは直交する因子として保存する。同点は X 宣言順、seed stream は method ごとに
名前を分離する。各 method の最終推薦を seal し、f_j を使う simple regret
`max_{x∈X}f_j(x)−f_j(recommendation)` と推薦誤りを計算する。
推薦誤りは `recommendation∉Argmax_X f_j` の indicator。同値の最適点なら regret=0/error=0。
宣言先頭の canonical optimum ID との不一致は別診断にし、最適点集合との誤りに混ぜない。
初期点を除いた無料観測や、全候補 truth を参照して推薦する経路を作らない。
known f 全参照は oracle regret 計算専用で、実行中の探索入力には含めない。
最大化以外の metric は向きも含め別登録する。

### 90% coverage と独立 draw 不確実性

S1 は development100、calibration100、最終確認400の独立 j を別 roster/owner stream とする。
noise regime の2×2と全 method を事前登録し、同じ j 内で paired 比較する。
calibration 集合で interval 拡張係数等を選ぶ時は、その規則・候補・費用を先に登録する。
raw model interval と calibrated interval の ID/結果を別保存し、未取得校正器を暗黙追加しない。
確認400は選択・校正に使用せず、400完了/全失敗 status の固定で終了し、coverage 値で延長しない。

primary outcome は H 上の各 latent f_j(h) を覆う中央 nominal90% 区間の indicator を
一 draw 内で平均した C_j。全 H・全 draw を残し、pointwise interval を同時区間と呼ばない。
報告は mean_j(C_j)、nominal=.90との差、および独立 j を cluster とする95% uncertainty interval。
主要 interval は400 draw IDを単位とする percentile bootstrap（10000回、登録済み別解析 stream、
同じ index で全 paired method/regime を再標本化、分位点は h=(n−1)p の隣接順序統計量を線形補間）とする。
H 内の相関や同じ j の複数 seed を独立観測として数えない。補助として sd(C_j,ddof=1)/√400 も
Monte Carlo SE と表示する。これは合成 draw 機構についての不確実性であり人口 CI ではない。
interval が .90 を含まなければ「この regime の nominal calibration 仮説は不支持」と記録する。
含んでも校正を証明したとは言わず、有限精度/モデル仮定/区間幅を併記する。
複数 method/regime に対する同時成功の検定は primary にせず、各 pointwise 結果と全比較を保存する。
coverage が良くなることを protocol の受入条件にしない。狭さ・失敗件数・非有限区間も報告する。

secondary outcomes は paired draw ごとの regret、推薦誤り、盲検確認 score 差、
共通語彙の full/allocation cost と等 q/等費用曲線。regret 差も draw 単位の同じ paired bootstrap。
各推薦について別 owner の新しい processing block16個で確認し、全 method の予測/seal 後に
score を開く。これも同じ synthetic j 条件付きの処理反復で、corpus 件数を増やさない。
差が負・不確実・改善なしの場合も保存する。failed/nonfinite は理由付き status と件数を残し、
primary coverage denominator400から黙って落とさず、欠測時は全予定集合に対する主解析が
未成立と表示し、complete-case は追加の記述結果としてのみ別表示する。
盲検を実装した harness や GP 計算が本書の作成で完成したとは言わない。

## 表データ batch T1 と外部条件

T1 は未実行であり、S1 と別の root/claim/予算。実 corpus/P_D は未指定。
`population_unspecified`, `lineage_unverified`, `permission_unverified`,
`independence_unverified` の理由と次条件を登録する。
開封前に B01-W01/Q08-W01 の実 artifact で corpus/source lineage/共有祖先・cluster・
許可を確認し、独立 corpus を単位とする抽出計画、必要 corpus 数/精度目標、全 comparator、
primary metric/集約重み、owner 管理の development/calibration/confirmation を固定する。
証拠未取得の corpus はその status のまま catalog に残し、取得後に固有 batch を開く。
この validation gate は独立 corpus 検証・転移主張の前提であり、仕様文書の完成を待たせない。
protocol_claim_registry との coordination は claim ID/開封履歴/変更履歴の形式を共有する。
現在 schema/registry 実装を追加したとの主張はしない。
GP latent σ、同 source の再 seed 分散、row ID 非重複から未知 corpus の成績や CI を算出しない。

## 実行資源・全費用・状態

S1（GPU不要）と T1 の費用/依存/実行枠は別に計上する。
将来 admission 時に独立 task 数 I、pilot実測 per-worker peak RSS R、available memory A を測り、
`workers=min(30,I,floor((A−8GiB)/R))` の正の範囲で予約する。
R/A/測定期間/他 job への余裕を保存し、A≤8GiB や1workerを収容できない時は
`resource_wait` と次の再測定条件を残す。平均 RSS だけで peak を推定済みとしない。
BLAS/OpenMP/MKL/NUMEXPR は各 worker 1thread、GPU不要 S1 は GPU 枠の確保を待たせない。
T1 が重い依存/GPUを必要とする場合はその実測で別予算・別 admission を決める。
実効 worker 数、独立 task 数、RSS、8GiB留保、thread env、uv pinned/locked source/lock、
seed roster/全乱数 stream と費用 event を run lock/status に残す。
単発測定は動的メモリ保証ではなく、超過時の中断・復旧と既開示情報を保持する。

| stage | 現在の status / 次条件 |
|---|---|
| common glossary / D02 protocol | 文書候補完成。意味・リンク・有限算術 fixture・方針 gate を確認して親統合 |
| GP/新 noise backend | 未実行/未接続。モデル固有原典/原実装/source/setting/数値監査と実装が必要 |
| S1 latent coverage/regret | 未実行。全 backend・事前登録・独立 owner streams・blind seal harness・資源 admission 後に新 batch |
| T1 corpus transfer | 上記 lineage/許可/独立性/母集団未確認。証拠と独立 corpus 設計を得て新 batch |

受入は本 protocol の完成と根拠・互換性の確認。性能優越・coverage成立・DP・実大会成績を
受入条件や結論にせず、実行後の不支持結果も同じ履歴に残す。
