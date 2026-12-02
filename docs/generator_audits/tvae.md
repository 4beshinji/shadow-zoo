# TVAE 原著・原実装 closure 監査票

<a id="scope"></a>
## 範囲と状態

O06-W02 / audit revision `20261019-r2`。本票は資料・固定ソース・設定の静的監査である。受入対象はこの文書と 機械可読票（親ワークスペース資料、未同梱: `../../../../manifests/pwscup2026/zoo_work_planning_20261018/generator_audits/tvae.json`） の対応であり、trained method の接続承認ではない。依存の install/import、学習、生成、pickle 読込、GPU probe、性能実験はしていない。候補は **TVAE の estimator adaptation 候補**、原著の実験再現でも Cup 独自機構でもない。既存 ARF/clinical trained-generator 経路は存在するが、TVAE の代用品にしない。

原票は `themes/O.json` の O06-W02、canonical JSON SHA-256 `5c40057f563586390179b4e20f43671341007c03036b8d7fe3a7bea6eb10ec46`。3 steps、2 acceptance、static validation、空の local depends_on、非 blocking の audit_source_closure 参照、互換性・監査・リスクを全て継承する。backlog/integration の `WP-literature_registry-05` は CTGAN W01 と資料取得を共有する単位であり、TVAE の encoder/decoder/KL/sigma と全設定を CTGAN 条件付き生成/pac/GP へまとめない。QA N_O の確認は現行 default/clamp/joblib/追加乱数の根拠であり、全 closure の忠実性監査ではない。current_delta 7 JSON に O06-W02/O06 の追加指定はなく、原票の範囲を縮めていない。

<a id="source-chain"></a>
## 一次資料、版、取得と引用

原著は [Xu ら, Modeling Tabular Data using Conditional GAN, NeurIPS 2019 会議版](https://proceedings.neurips.cc/paper_files/paper/2019/file/254ed7d2de3b23ab10936522dd547b78-Paper.pdf)、§4.5（印刷 page 6 と page 7 冒頭、前処理は §4.2）。PDF 実 bytes は 1,867,698 bytes、SHA-256 `b7ce2ff1a54b82ae9176dd86675240c70c8da2b180bf28ccdde31c6176154033`。実 PDF の text を抽出し page 6 を画像化して式を読んだ。引用は次の一文に限る。

> We adapt VAE to tabular data by using the same preprocessing and modifying the loss function.

原著は latent 128、二つの 128 ReLU hidden layers、Gaussian の連続正規化値、mode/category の categorical PMF、ELBO を記す。page 7 冒頭の TVAE Adam 学習率は 0.001。Gaussian の紙面記号 δ/σ を code の分散と無条件に同一視しない。実装では encoder が logvar から std を作り、decoder の sigma を標準偏差として二乗分母と log 項へ使う。原著の stochastic categorical PMF 表現と、後述する実 code の argmax 逆変換は同一の生成規則とはしない。

| 対象 | 固定版と確認状態 | 用途と限界 |
| --- | --- | --- |
| 現行 CTGAN | `v0.11.0` annotated tag object `d156140e116a301be08649ccfd785d52ec156735` → commit `8f332b0c341355daa408d7fd8d8cc2c58ff836e1` | 14 files × tag/commit の実 bytes、Git blob/tree と SHA-256 を照合。tag の同定と raw bytes 照合を区別した。署名認証の主張はしない。 |
| 公開当時の CTGAN comparator | commit `76044100dca0f3eba5325f52667e4e8099277bea`（2019-12-13） | `ctgan/synthesizer.py` はあるが TVAE はこの tree にない。現在の `tvae.py` を当時の CTGAN に存在したとしない。 |
| 公開当時の SDGym comparator | commit `aa2b82b2a68e9d0391ea67704b4b058cad867512`（2019-08-08） | `sdgym/synthesizers/tvae.py` の TVAESynthesizer/BGMTransformer を比較。両 historical tree の取得 source 73 files を Git blob と照合。 |
| RDT source comparator | `1.14.0` → `03bd31f5d779cc050ee25b153ee449968a5fc477` | CTGAN requirement の互換下限を明示選択した参照。全 archive 108 files を Git tree/blob 照合。実行環境の依存解決結果ではない。 |
| joblib source comparator | `1.5.3` → `40cd002ae1765195dfc4738a6bc7f5534b420a21` | 現 Zoo lock の参照版、5 files の source/licence/pin。CTGAN 専用環境を確定した意味はない。 |
| TabDDPM crosscheck | `b476257dd460b778ba09eb97f7a51d6490fa17f8` | W03 所有の実 archive を read-only 再利用。ここでは入力読取・保存形式の step 3 だけを照合。 |

原著は DAI-Lab の CTGAN/SDGym URL を示すが、実験 commit/lock を指定しない。historical comparator は defaultbranch history の `until=2019-12-15T23:59:59Z` による直近取得版であり、当該論文の厳密な実験 revision は **unknown**。次条件は著者由来の実験 commit/config/environment 証拠、又は差分を明示した再現定義の固定である。単に日付が近い版を原著実験版へ昇格しない。

実 bytes の durable receipt は `.local/pwscup2026/artifacts/zoo-work-execution-20261018/` 配下に置く。shared `o06w01-work/shared-primary-acquisition.json` SHA-256 `62682df6a1dd39e1c8817699a4cd8a3c27d7fd82058a5e5ea61021b558826c3e`、自票 `o06w02-work/historical-primary-verification-v1.json` SHA-256 `d3d0e9fcda3b427e2a8e64df543bbecc4278237efcfcd62eb1182519665a6bf0`。public card には主 source の URL/revision/hash、private evidence には取得日時・transport・raw acquisition・全取得 bytes の別 hash 保存先がある。sandbox DNS 失敗後の公開 URL read-only 取得は保存し、upstream code を実行していない。GitHub connector metadata の JSON は返却された content 文字列の保存であり、raw HTTP packet と称さない。

主要 source SHA-256（全 symbol の行範囲と AST hash は機械票 `reviewed_symbols`）：

| source | SHA-256 |
| --- | --- |
| CTGAN `ctgan/synthesizers/tvae.py` | `e56628a5f59a5ef165505ae6686d6ee09184d532707fdaca13eedc01a76b260d` |
| CTGAN `ctgan/data_transformer.py` | `9e0aa6f35efa6cf19741396b0b14868afcaa39bd77127f107ebbe4c819b54386` |
| CTGAN `ctgan/synthesizers/base.py` | `f598ea791b4851ab3c878feb96b43218c95f4c6e1a67a04c0e782e67b9a59e09` |
| CTGAN `pyproject.toml` | `67dd488ad0d0280ce05ca9d7685e45b1c97551b1a577e4fd2812579727be37b4` |
| TabDDPM `scripts/utils_train.py` | `26e9eea579f3ca5943c8fde2bb6658545205efec3626f3cda1d9cc5c2eca79cc` |
| TabDDPM `scripts/sample.py` | `92fac2dce4e0cc7064bcb71d833c1bed028817f2ff8465f9978ae88caadc8ddd` |

<a id="tvae-calculation"></a>
## 原著節 → symbol → 設定 → fit/sample の対応

`Encoder.__init__/forward`、`Decoder.__init__/forward`、`_loss_function`、`TVAE.__init__/fit/sample/set_device`、DataTransformer の全 fit/transform/inverse branch、BaseSynthesizer の RNG/保存/復元、RDT numeric/category/null/base/utils と addon resolver、joblib の選択規則、historical TVAE/BGM、TabDDPM の読取 chain を読んだ。機械票は 84 reviewed symbols の full-file SHA-256・行・AST hash を持つ。取得ファイルの全 import を AST で列挙したことと、全 import の実装を意味的に監査したことは区別する。eager import の他機構や未取得の第三者実装は未監査欄へ残す。

初期 source profile は `tvae.ctgan_v0_11_0.initial_source_profile.v1` 一つである。これはデータも seed も与えていない設定票で、実研究 batch/run ではない。機械票の `profile_canonical_sha256` と 77 個の parameter leaf bindings が実値・明示 unknown・source AST 群を結ぶ。複数設定で計算を共有しても新 profile は個別に静的監査する。

| 設定群 | 初期 source 値／未解決項目 | source と役割 |
| --- | --- | --- |
| network | embedding 128、compress/decompress 各 `[128,128]`、hidden ReLU | Encoder は μ/logvar の二 head、std=`exp(0.5*logvar)`。Decoder の出力幅は transformed dimension。 |
| sigma |全 transformed dimension に parameter、初期 0.1、各 optimizer step 後 `[0.01,1]` clamp | continuous scalar span 開始 index の値を Gaussian reconstruction と逆変換に使用。未使用 categorical entries も vector に存在。 |
| train | epochs 300、batch 500、float32、shuffle True、drop_last False、verbose False | supplied train_data の transformer fit/transform 後、encoder/decoder を最適化。最後の端数 batch も処理。 |
| objective | loss_factor 2、KL weight 1 | factor は reconstruction だけに掛かる。数値 audit は未実行。 |
| optimizer | Adam、weight_decay=`l2scale=1e-5` | lr/betas/eps 等は呼出しで省略。paper lr 0.001 と code の省略 default は別欄。未選択 Torch の default を断定せず、実 backend pin と signature を次監査で取得する。 |
| preprocess | max_clusters 10（実際は `min(n,10)`）、valid weight `>.005`、prior process `.001`、probability smoothing `1e-6`、std multiplier 4 | DataTransformer + RDT reference。normalized clip `[-.99,.99]`、inverse clip `[-1,1]`。その他 sklearn 省略 defaults は環境未確定。 |
| numeric/null | from_column、mean replacement、learn_rounding False、enforce_min_max False | RDT FloatFormatter/NullTransformer。整数は reverse で丸め、最終 original inferred dtype へ cast。nullable interface は未解決（下記）。 |
| discrete | future schema で列名／index を明示、OHE first-seen nonnull + NaN category | CTGAN の条件 vector は使わない。pac/critic/GP/logfrequency を TVAE 設定に流用しない。 |
| sample | latent standard normal `[500,128]`、steps=`count//500+1`、全 output に tanh、`[:count]` | decoder eval、transformer inverse。category/mode argmax、continuous 追加 NumPy noise。 |
| device/seed | constructor cuda=True、actual device unknown、外部 random_states default None | flag と torch.cuda availability により選択。source profile の fit/sample seed、dataset/schema hash は null（run 未開設理由付き）。no GPU/ROCm claim。 |

再構成項は batch size B、normalized continuous x、raw decoder a、scalar span sigma s に対し、各 continuous span の `Σ(x−tanh(a))²/(2s²) + B log(s)` と、各 mode/discrete span の raw logits cross_entropy（onehot truth の argmax、sum reduction）を足し、`loss_factor/B` を掛ける。Gaussian の定数は省かれている。KL は `−0.5/B Σ(1+logvar−μ²−exp(logvar))`。total は reconstruction + KL。これは source 式の転記であり、float32 overflow、gradient、安定性、訓練分布を数値検証した意味ではない。

`TVAE.fit(train_data, discrete_columns)` は渡された table だけを前処理・最適化するが、Zoo の role 権限 guard は持たない。fit の encoder/optimizer は local、保存されるのは decoder/transformer/sigma/loss data 等である。学習再開 checkpoint の完全性はない。sample は source 上 fit を呼ばず train_data 引数も取らない。ただし学習 file を切り離した fresh-process sample、参照の独立性、state 不変／seed 遷移は未実行で、O06-W05/O10 の受入へ残す。

## DataTransformer、RDT と RNG/domain

DataTransformer.fit は列順に serial で学習する。continuous は ClusterBasedNormalizer を使い mode onehot と scalar を作り、discrete は OneHotEncoder。array の列名は文字列 index に変換し、DataFrame の列名・infer_objects dtype を保持する。category の first-seen order は fit table と結ぶ必要がある。RDT normalizer は sklearn BayesianGaussianMixture を動的 import し、weights > threshold の成分を残す。選択確率へ `1e-6` を加えて random choice し、mean と `4*std` で正規化する。

逆変換では mode onehot の argmax、category onehot の argmax を使う。tie は入力列順の最初の index。RDT unknown category transform は warning と全 zero であって、厳密な未知カテゴリ拒否ではない。code の argmax を categorical PMF 抽選と呼ばず、all-zero から最初の category へ倒れる場合を安全な fallback と承認しない。将来 Zoo の strict schema guard を加えるなら明示 adaptation として source 再監査する。ARF 置換、null の zero 補充、row drop、黙示 repair は行わない。

TVAE.sample は decoder 全 output を tanh し、DataTransformer inverse に sigma を渡す。continuous normalized 値にはさらに `np.random.normal(value, sigma[span_start])` が入る。RDT reverse は normalized 値を clip し、選択 GMM mean+4std へ戻し、dtype 丸め/null 復元を行う。raw release は元の DataFrame/array 分岐と inferred dtype へ戻るが、任意 schema 制約を保証する後処理はない。count 500 は latent 1000 行を生成して 500 へ切り詰め、count 0 でも一 batch を生成する source 計算である。0/negative/bool count の下流挙動を受理契約として承認しない。

BaseSynthesizer.random_state は NumPy global と CPU torch RNG を swap/restore し、model 側 state を進める。CUDA RNG を保存する code はない。RDT は INITIAL_FIT_STATE 42、列名と先頭5値の文字列表現の SHA-256 mod `(2**32−1)` による transform seed、+1 の reverse seed、method 別 NumPy state を持つ。外部 seed だけでは順序・dtype・RDT state・CUDA・process 並列の再現性が閉じない。fit/sample seed、列/category 順、RNG state の所属と遷移を将来 profile ごとに pin する。

**未実行の nullable interface リスク**：RDT1.14.0 は from_column で observed null がある continuous column に is_null output を追加し得る。一方 CTGAN は transform で normalized/component のみを採り、inverse は `column_data[:,:2]` を `list(gm.get_output_sdtypes())` の列名で DataFrame にする。条件付きで data 幅2／列名3となる静的 shape リスクがある。no-null 分岐との差を明記し、実 backend/addons 固定後の raw/adapted fixture と必要な修正レビューを次条件にする。実際の runtime failure を再現したとは述べない。

<a id="cross-method-decisions"></a>
## Step 3 の共有論点と Zoo adaptation 判断

| 論点 | 固定 source で確認した事実 | 判断／未解決の次条件 |
| --- | --- | --- |
| joblib workers | CTGAN/TVAE DataTransformer は rows < 500 で synchronous、rows >= 500 で `_parallel_transform` の `Parallel(n_jobs=-1)`。RDT fit の列 loop 自体は serial。 | BLAS/OpenMP=1 は joblib worker 数の保証ではない。joblib `_get_config_param` は明示 -1 を context n_jobs=1 より優先する。将来の一 worker 条件は、明示 serial adaptation 又は selected SequentialBackend source と実測をレビュー。現時点の one-worker backend 成功を主張しない。 |
| TabDDPM input access | make_dataset の classification/regression 両枝が train/val/test を read_pure_data で読む。各 np.load は allow_pickle=True。変換が train fit でも read 権限は発生する。change_val=True は train/val を組み替える。 | train-only 許可でそのまま使えない。read と fit 汚染の実証を混同せず、許可された table のみで fit 済 preprocessing を作り、sample から学習 file 再読取を除く adaptation が必要。 |
| TabDDPM sample | sample は make_dataset を再呼出し、`torch.load(model_path,map_location='cpu')`（weights_only 引数なし）、integer support/rounding のため X_num_train を allow_pickle=True で再読取、class frequency は D.ytrain。 | Torch 版に依存する omitted default を常に False と断定しない。安全な state reader と transformed schema/metadata の保存、fresh-process file-detached sample は W03/W06/O10 の別受入。 |
| TVAE serializer | BaseSynthesizer.save は CPU へ移して `torch.save(self,path)`、load は明示 `weights_only=False`、__setstate__ と load が利用 hardware で device を再選択。 | 任意 object 復元を Zoo safe codec と承認しない。weights/transformer/category/GMM/null/dtype/seed metadata の許可 codec、source hash と shape/完全性検査を O06-W05/O10 で別実装・監査。pickle を実際に読み込まない。 |
| role separation | upstream fit は任意 train_data、sample は learned transformer/decoder/sigma を保持。 | 明示 opt-in adapter が required=allowed roles、ordered table/schema hashes を持つ。private source IDs/rare truth/confirmation truth は渡さず、dummy table で契約を通さない。population/lineage は runner provenance に残し sample payload へ移送しない。 |

## 公開当時版との material differences

SDGym historical TVAESynthesizer は同系統の encoder/decoder/loss/sigma init/clamp を持つが、`drop_last=True`（current False）で、fit が Decoder に保存済み decompress_dims でなく compress_dims を渡す（current は decompress_dims）。初期値が双方 `[128,128]` でも差が消えたと一般化せず、非対称 profile は別監査する。historical BGMTransformer は RDT を使わず sklearn BGM と numeric-encoded metadata/category counts を直接使う。current の raw DataFrame 型/nullable/dtype/seed/addon/interface と同一ではない。historical も inverse category/mode argmax と追加 NumPy normal を使うので、これを current だけの追加変更とはしない。

historical fit_sample は fit 後 `sample(len(data))` を呼ぶ便宜 API。current Base の whole-object serializer/RNG decorator と同じ lifecycle ではない。historical dependency ranges は numpy >=1.16.3,<1.18、pandas >=.24.2,<.26、sklearn >=.21.1,<.22、torch >=1.1,<2 等を含み、現 Python3.11 にそのまま復元していない。paper source が特定されたという理由で依存互換・数値同一を推定しない。

<a id="dependency-license-missing"></a>
## helper/import、依存、license、未確認欄

current CTGAN tvae imports は NumPy/pandas/Torch(nn/functional/optim/DataLoader/TensorDataset)/tqdm、DataTransformer、BaseSynthesizer。DataTransformer は joblib と RDT を呼ぶ。RDT は numerical/categorical/null/base/utils だけでなく package eager exports、Faker 等を import し、`rdt.__init__._find_addons` が `rdt_modules` entry point を load して export を差し替え得る。全取得 source の hash と import index を保存したが、installed addon inventory がなく実際に import される class は未確定。取得済み未精読 helper と、実装 bytes 自体が未取得の第三者依存を分ける。

CTGAN v0.11.0 は Python >=3.8,<3.14、3.11 では numpy >=1.23.3、pandas >=1.5、torch >=2.0、tqdm >=4.29,<5、rdt >=1.14.0（上限なし）を要求する。RDT reference は SciPy/sklearn/Faker 等を加える。全 marker を機械票 dependency_manifests にそのまま保存し、joblib は CTGAN direct import だが直接 requirement にない点も残す。現 Zoo lock の joblib 版や source comparator を、そのまま TVAE の解決済み optional lock としない。Torch/NumPy/pandas/SciPy/sklearn/Faker/tqdm の selected source/native wheel と全 transitive closure は未取得・未選択である。

historical CTGAN/SDGym は MIT、current CTGAN と RDT1.14.0 は **BSL-1.1**（MIT と記載しない）。CTGAN の Additional Use Grant は Synthetic Data Creation Service、RDT は Data Transform Service に関する制限、Change Date は release から4年、Change License は MIT と原文に記す。joblib reference は BSD-3-Clause。これは actual LICENSE の記録であり、用途に対する法的な許可判断ではない。将来の使用・配布・サービス形態と exact release/change date の照合を未解決欄へ残す。

機械票の missing_status は、paper experiment revision、runtime dependency closure、installed addons、optimizer defaults、nullable interface、一 worker 証明、numerical/RNG、safe serializer/lifecycle、許可 role、license intended use、count domain、full import semantics を個別に status/reason/next_condition として持つ。いずれも connection_approved=false。動的 audit は数値/backend/RNG/serialization/lifecycle/interface が静的に決まらない箇所へ、設定別 static review と source hash 固定後に行う。現票は unresolved を除去したという認可 receipt ではない。

<a id="validation-and-boundaries"></a>
## 静的検証の意味

metadata-only validator は primary 保存 hash、Git blob、source AST、constructor defaults、all profile leaf bindings、数式の source 構造、branch threshold、serializer keyword、TabDDPM split/allow_pickle、全原要件 mapping と private patch を有限照合する。n=499/500 と count=0/500/501 は source branch/arithmetic の例であり upstream 計算実行ではない。上流依存を import せず、学習・sample・serialization を起動しない。metadata の整合 PASS と trained-method numerical/lifecycle audit PASS を別状態にする。paper 性能、DP 保証、ROCm 成功、method connection の承認へ換算しない。

<a id="compatibility-and-research-policy"></a>
## 互換性と研究方針

既存 GeneratorLifecycle/legacy bank/通常 v1 設定は維持する。将来追加は新 adapter 名又は generator-study-v1 opt-in だけで、原票の O06-W05/O01/O10 と接続する。旧 snapshot/lock/receipt を保存し、変更 bytes の current package で旧 run を再開しない。旧 JSON の欠損を推測で補完・再署名・再採点せず、hash 付き read-only export のみを比較に使う。source guard、入力/provenance 検査を弱めない。

将来の method catalog は開いたままにする。新機構や新 profile の検討を既存設定の性能失敗に依存させない。固定するのは開設した研究 batch の inputs/hypotheses であり、候補の総数ではない。未評価・未接続候補は実際の理由と次条件を残す。資源測定は batching/concurrency の根拠で、研究価値の不存在を示さない。確認済み implementation failure と一設定の performance claim の不成立を区別する。本単位の文書受入後も、実研究 run と原著 algorithm の接続は別の設定別受入を要する。
