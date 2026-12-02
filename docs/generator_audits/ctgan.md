# CTGAN: 原著・原実装と依存 closure の静的監査

O06-W01 / 2026-10-19。対象は Xu らの NeurIPS 2019 会議版 §4.2–4.4 と、sdv-dev/CTGAN v0.11.0 の固定 source である。文書の照合を完了した。CTGAN の Zoo 接続、学習・生成、論文性能、DP、ROCm 動作を承認する票ではない。実行・インストール・GPU 操作は行っていない。

機械可読の正本は ctgan.json（親ワークスペース資料、未同梱: `../../../../manifests/pwscup2026/zoo_work_planning_20261018/generator_audits/ctgan.json`） の `sources`、`review_cards`、`profiles`、`unresolved` である。原 O06-W01 の全要件と canonical SHA-256 `3f9de464705a28a51a4b4cfd7c726c51191c1aadcd1c8e70de0f2b27d480f00d` を保持する。統合 package は WP-literature_registry-05。TVAE と資料を共有するが、conditional/pac/gradient penalty の票は CTGAN 専用で、TVAE の目的関数・sigma の票は O06-W02 とする。

## 一次資料と版

| 対象 | 固定した資料・状態 |
| --- | --- |
| 原著 | [Xu らの会議版 PDF](https://proceedings.neurips.cc/paper_files/paper/2019/file/254ed7d2de3b23ab10936522dd547b78-Paper.pdf)。PDF 実 bytes SHA-256 `b7ce2ff1a54b82ae9176dd86675240c70c8da2b180bf28ccdde31c6176154033`。printed pp.3–6 を本文・図・式で確認した。 |
| 現代 reference | [v0.11.0 release](https://github.com/sdv-dev/CTGAN/releases/tag/v0.11.0)、2025-02-26。annotated tag `d156140e116a301be08649ccfd785d52ec156735` → commit `8f332b0c341355daa408d7fd8d8cc2c58ff836e1`。署名は unsigned。 |
| tag と commit の実 bytes | core/preprocess/sampler/base/TVAE/init/error/demo/data と license/dependency/history の14 file pairs を独立取得した。28回の Git blob hash と公式 commit tree の照合、14組の tag/commit 全 bytes 一致を確認した。以前の raw cache miss は解消した。 |
| 公開時期の比較 source | [CTGAN `76044100dca0f3eba5325f52667e4e8099277bea`](https://github.com/sdv-dev/CTGAN/tree/76044100dca0f3eba5325f52667e4e8099277bea)。2019-12-15 までの履歴から得た dated comparator。原著の脚注は版なし URL であり、論文実験に使われた exact commit/lock は不明のままである。 |
| RDT reference | v1.14.0 → `03bd31f5d779cc050ee25b153ee449968a5fc477`。CTGAN が要求する下限に対応する明示的な比較版。archive 全108 files を commit tree/blob と照合した。将来の CTGAN 実行環境を選定したものではない。 |
| joblib reference | 既存 Zoo lock にある1.5.3 → `40cd002ae1765195dfc4738a6bc7f5534b420a21` の並列設定・backend source を確認した。CTGAN 用 lock の存在を意味しない。 |

全取得 source の URL、revision、SHA-256、size、レビュー symbol と span hash は JSON にある。hash は取得した実 bytes から計算した。CTGAN/RDT の upstream code は文書の資料であり、Zoo の runtime にコピー・import していない。

## 原著から実 code への対応

短い原文は §4.4 の “We use the PacGAN [17] framework”。以下は本文・式と取得 source の照合である。

| 原著・役割 | 実 symbol と処理 | 対応・差・停止条件 |
| --- | --- | --- |
| §4.2、numeric preprocessing | `DataTransformer._fit_continuous/_transform_continuous` → RDT `ClusterBasedNormalizer` → `FloatFormatter`、`NullTransformer`、`BaseTransformer` | 各列に Bayesian mixture。component 数は `min(n,10)`、prior は Dirichlet process /0.001、weight>0.005 を残す。posterior に1e-6を足して再正規化し component を抽選、`alpha=(x-mu)/(4 sigma)` を [-0.99,0.99] に clip。sklearn の未指定 default は未固定。mixture warning の抑制があり、別推定器への置換はない。 |
| §4.2、categorical preprocessing | `DataTransformer._fit_discrete` → RDT `OneHotEncoder` と dtype helpers | 非 null の `pd.unique` 順、必要なら NaN category。unknown transform は warning+全零 vector。逆変換は first-argmax。条件値の変換は全零を拒否する。2019 sklearn encoder と順序・dtype が同一とは扱わない。 |
| §4.3、conditional training | `DataSampler.__init__/sample_condvec/sample_data`、`CTGAN._cond_loss/fit` | discrete 列を一様選択し、カテゴリは `log(count+1)` の正規化 PMF。該当行を復元抽出して condition を対応させる。選択列の raw-logit cross entropy を mask と batch 平均で加える。discrete 列なしは明示的 unconditional branch。 |
| §4.4、generator | `Residual`、`Generator`、`_apply_activate/_gumbel_softmax` | 128-D noise、二段256幅の Linear/BN/ReLU、alpha は tanh、mode/category は Gumbel tau0.2。NaN は同じ Gumbel 処理を最大10回試し、なお不成立なら ValueError。別 algorithm の fallback ではない。 |
| §4.4、critic/GP | `Discriminator.forward/calc_gradient_penalty`、`CTGAN.fit` | pac10、二段256幅、LeakyReLU0.2、Dropout0.5、非確率の scalar score。pack ごとの補間係数と packed gradient norm に lambda10 を使用。批内行数の pac divisibility を assert する。batch500 は偶数かつ10で割り切れる。 |
| §4.4、optimizer/loop | `CTGAN.__init__/fit` | G/D Adam lr2e-4、betas(0.5,0.9)、decay1e-6、D steps1、epochs300。各 epoch は `max(n//500,1)` steps。validation による停止・best checkpoint 選択はない。Torch の未指定 default と kernel は runtime lock 不足として残す。 |
| fit/sample 分離 | `CTGAN.fit/sample` | fit は caller の table と discrete schema のみを使用する。sample は保存 G/transformer/sampler を使い、core 内で再 fit・train/val/test file 読取を行わない。返す table は fitted ndarray/DataFrame の種別と列順・dtype に戻す。 |

原著の generator 式は旧特徴を先に連結し、現 source の `Residual.forward` は `[out,input]` の順で連結する。critic 式も全 rows→全 conditions の表示に対して、source は各 row+condition を pack する。次元の一致から固定 weights の一致を推測しない。座標対応と raw/adapted 数値比較は未実行である。

## profile と material differences

初回票は `ctgan-v0.11.0-default-source-profile-1` 一つである。constructor の全14項目と、optimizer/activation/GP/preprocessing/conditional/state の計58項目を個別に source と結ぶ。JSON の配列は tuple default の値を記録するための表現であり、runtime container を変更した実行ではない。fit input、sample count、run seed は未選定で、値を創作していない。upstream fit/sample の signature defaults と RDT の missing-value/dtype/初期 seed の literal は interface/source fact として記録し、実行時 object や選定済み schema とは区別する。

- constructor: embedding128、G/D=(256,256)、G/D lr2e-4、G/D decay1e-6、batch500、D steps1、log_frequency=true、verbose=false、epochs300、pac10、cuda=true。
- activation/GP: Adam betas=(0.5,0.9)、Gumbel tau0.2/hard=false/eps1e-10/dim=-1、NaN attempts10、critic leaky0.2/dropout0.5、GP lambda10。cuda=true は source の自動 device 選択要求であり、ここで検証した device ではない。
- preprocessing: maximum components10、weight cutoff0.005、prior0.001、posterior smoothing1e-6、scale4、forward clip±0.99/reverse clip±1、learn_rounding_scheme=false、min/max enforcement=false。整数 dtype はそれでも round(0) して戻す。数値が訓練 min/max 内になる保証はない。

**生成 PMF。** 原著 §4.3 は original distribution の marginal recovery を記す。2019 comparator の `ConditionalGenerator.sample_zero` は、列を選んでその列の保存された各行 category から抽選する。一方 v0.11.0 の `sample_original_condvec` は、training 用に保存した log-weighted PMF を再利用する。default log_frequency=true で実頻度と同じとは扱えない。source の式の相違であり、訓練済み出力の影響は測っていない。

**明示条件。** `generate_cond_from_condition_column_info` は初期値 zero の `_discrete_column_matrix_st` を参照する。この配列には取得 source 内で後続の代入がなく、training 用に埋める `_discrete_column_cond_st` と異なる。複数 discrete 列の後段条件を含む oracle が必要で、現時点では条件対応を認定しない。条件を与えても出力が必ずその値になる API ではない。

**その他の2019との差。** 旧版は sklearn mixture の component 上限を10固定で使い、RDT なし・並列なし・逆変換で raw dtype を復元しない。旧 D Adam は weight_decay を省略し、現版は1e-6を指定する。旧版の numeric-only critic branch は raw fake、現版は activated fakeact を使う。現版は null/discrete 検査、RNG wrapper、明示条件 API、whole-object serializer を追加する。これらを論文と同じ環境・同じ数値出力と呼ばない。

この版を使う将来の Zoo 接続は estimator adaptation として差を明示する。原著の exact experimental revision が不明なので paper reproduction の完了は主張しない。既存 ARF や臨床専用生成器は別機構であり、CTGAN の不足 state・依存を補う代用品にしない。新 profile は個別の実値・source binding と未解決欄を持たせ、他の方式の結果を追加条件にしない。

## RNG、state、serializer と input authority

`sample` は `n//batch+1` batches を生成して n 行へ切る。G を eval に切り替えず、no_grad context も置かないため、BN buffer を含む state の非変更は証明されていない。eval 化を将来行う場合も、同値と推測せず adaptation としてレビューする。

BaseSynthesizer の wrapper が保存・復元するのは NumPy と CPU Torch RNG。CUDA RNG を保存する処理ではない。RDT の transform/reverse RNG は列名と先頭5行の文字列の SHA から派生し、fit は INITIAL_FIT_STATE を使う。外側 seed だけを全 RNG state と同一視しない。CTGAN の inverse call は sigmas を渡さないが、同じ helper を使う TVAE の sigma noise は別票の対象である。inverse の mode/category tie は先頭 argmax、整数は backend の rounding を用いる。

upstream `save` は `torch.save(self)`、`load` は明示 `weights_only=False`。`__getstate__/__setstate__` は device/RNG object を変換し、load は device を自動選択する。G の weights/BN、transformer、sampler の row-index/category 情報、loss history 等を含む Python object graph であり、Zoo の native array/JSON envelope ではない。fit 内の discriminator/optimizer はこの object の再開用 checkpoint ではない。一般 object loader を Zoo codec の代用にせず、必要な weights・変換・category・RNG の明示 state、source/dep hashes、欠落拒否、学習入力を切り離した fresh-process sample を O06-W04 で別途検証する。

RDT の import は広い transformer 群を読み、`rdt_modules` entrypoint を load して属性を追加・置換できる。取得した source の意味と実際に import される class の一致には、選定環境の addon inventory も必要である。`ctgan.demo.load_demo` は明示呼出し時に URL を読む helper であり、import 時にデータを取得する処理ではない。これは fit の許可入力には含めない。

## CTGAN/TVAE 並列と TabDDPM の横断判断

共有 `DataTransformer` の列 fit は直列で、transform は500行未満なら直列、それ以外は `Parallel(n_jobs=-1)` である。厳密な呼出し位置は CTGAN wrapper で、RDT 内の当該処理と混同しない。joblib1.5.3 の `_get_config_param` は explicit argument を context より優先するため、`parallel_config(n_jobs=1)` や BLAS/OpenMP=1 だけで上書きを保証しない。将来の adaptation は実際の一 worker backend 又は serial route と RNG/state の差を照合する。今回は worker を起動していない。

TabDDPM の比較 source は author commit `b476257dd460b778ba09eb97f7a51d6490fa17f8` の `scripts/utils_train.py`、`sample.py`、`train.py`、`lib/data.py`。classification/regression とも `make_dataset` が train/val/test を読む。`read_pure_data` は `allow_pickle=True`。default の変換は train で fit して全 split を transform するので、file を読む事実だけで fit 漏洩とは断定しない。`change_val=True` は train+val を混ぜて再分割する。

TabDDPM sample は `make_dataset` を再度呼び、class frequency/transform を再構成し、numeric training file を整数 support・nearest rounding のため再読取する。train は denoiser/EMA の `state_dict` を保存し、sample は `torch.load(...,map_location='cpu')` を `load_state_dict` へ渡す。`weights_only` が省略されるため、安全性・形式の既定動作は Torch 版に依存する。CTGAN の明示 whole-object load との違いを保持する。Zoo adaptation は許可 fit 入力のみで変換・class frequency・rounding support を state 化し、sample で元 file を要求しない設計と比較検証を要する。TabDDPM 固有の loss/EMA/config は O06-W03 の別票である。

## license・依存と残る条件

現 CTGAN/RDT の license header は BSL-1.1。Additional Use Grant の用途制限、release ごとの Change Date、Change License=MIT の記載を source と結ぶ。2019 CTGAN の MIT と混同しない。この票は使用・配布を許可する判断ではなく、予定用途と通知条件の確認を未解決欄に残す。

Python3.11 について CTGAN は numpy>=1.23.3、pandas>=1.5.0、torch>=2.0.0、tqdm>=4.29,<5、rdt>=1.14.0 を宣言する。RDT1.14.0 は scipy>=1.9.2、sklearn>=1.1.3、Faker>=17 等を宣言する。上限・全 transitive pin を持つ候補専用 lock ではない。既存 Zoo の lock/数値 fixture は CTGAN の runtime compatibility を確定しない。

| 未解決 | 次に必要な具体条件 |
| --- | --- |
| 論文 exact experimental code/lock | 著者の実験 revision/config/environment を入手するか、dated comparator と差を明示した reproduction 範囲を保つ。 |
| numerical/helper/import closure | 候補専用 uv lock、Torch/sklearn/NumPy/SciPy の実版・必要 source/kernel/binary、joblib loky/executor、RDT optional import/addon inventory を取得し、実際に使う closure を再レビューする。未読 helper を取得済み扱いしない。 |
| PMF/condition-offset/BN/RNG/domain | 接続側の current source/settings 監査後、raw/adapted の小数表・複数 categorical・numeric-only・small/constant/domain/tie/count・fresh-process を動的比較する。今回は未実行。 |
| weights/state/serializer | 明示版の safe codec、欠落/不一致拒否、学習 file 切離し、sample seed/state 所有を検証する。whole-object loader への置換はしない。 |
| license/use と device | 予定用途に対する license/notice 判断を別途行う。GPU 使用時は選定環境で device/tensor probe を行う。今回 GPU・性能・privacy の結果はない。 |

これらは当該設定の接続判断に必要な条件である。方法 catalog の件数や他機構の探索を制限する規則にはしない。既存 API、値、legacy bank、旧 source/lock/receipt/checkpoint/seal は変更していない。後の変更は明示版・新 source binding を持ち、旧 state の推測補完や receipt 再発行は行わない。
