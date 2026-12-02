# TabDDPM 原著・原実装の静的 closure 監査（O06-W03）

この票は接続前の資料・設定・差分の整理である。学習、sample、checkpoint load、外部 package import、依存導入、GPU probe は実行していない。既存 ARF は TabDDPM の代用品にしない。方式の性能・プライバシー保証・ROCm 成功や、論文全 pipeline の再現を認定しない。

## 原要件と原典

O06-W03 の原 work canonical SHA-256 は `725ef8cc9bc755ae11586549aac69d5e12916ab4bc71e6253cdb2b542f01bb61`。WP-literature_registry-06 の統合条件は原 steps / acceptance / validation / dependencies / compatibility / audit を置換しない。原 local dependency は空、audit_source_closure は nonblocking reference。current_delta では O06 は unchanged であり、原要件を維持する。

[Kotelnikov, Baranchuk, Rubachev, Babenko, ICML 2023 / PMLR 202:17564–17579](https://proceedings.mlr.press/v202/kotelnikov23a.html) の [会議版 PDF](https://proceedings.mlr.press/v202/kotelnikov23a/kotelnikov23a.pdf) を保存し、§4、式 (3)–(5)、Fig.1 と Table1 を読んだ。paper SHA-256: `490899fb963b6281e36a172fef20ea5dcede977a39db523d4a96689972878ba6`。本文の性能記述を Zoo の実証値へ移さない。

著者公開 [yandex-research/tab-ddpm の固定 commit](https://github.com/yandex-research/tab-ddpm/tree/b476257dd460b778ba09eb97f7a51d6490fa17f8) の全 archive bytes を取得し、GitHub tree API の 618 blob ID と一致させた。commit は 2023-03-09 の LICENSE 追加 merge。first parent `41f2415a378f1e8e8f4f5c3b8736521c0d47cf22` との実 bytes 差は LICENSE.md 追加のみ。2023-07-29 cutoff の公開履歴はこの commit を最新として返す。ただし著者の実験 checkpoint がこの版で作られたという attestation ではない。2022-09-30 cutoff の履歴は空で、preprint 公開時の実験 source は未確定のまま残す。

以前の計画にある著者 config の cache miss は履歴である。今回は固定版の実 config を取得したため、幅・層・target 条件を推測せず下記へ束縛できる。取得 receipt、版比較、元 work 全文と全項 mapping は durable `.local/.../o06w03-work/` に置く。公開監査 JSON は個々の source URL / SHA / reviewed symbol / line / AST hash を持つ。

## 原式から現行 symbol への対応

| 項目 | 閲覧した symbol | 固定実装の内容と差分 |
|---|---|---|
| mixedloss | `GaussianMultinomialDiffusion.mixed_loss, _gaussian_loss, _multinomial_loss, compute_Lt, kl_prior, sample_time, Trainer._run_step` | Uniformt; numerical mean squared noise error and categorical stochasticVB (KL/pt plus prior, decoderNLL at t0), divided by numberofcategoricalfeatures, then means andsum. Numeric axes average; categoryblock is sum/C. Emptycategory K=[0] sentinel separate. No numerical/backend assertion from source alone. |
| categoricalrepresentation | `index_to_log_onehot, log_sample_categorical, mixed_loss, predict_start` | Actual denoiser categorical input is clamped logonehot (log clamp1e-30), not raw{0,1}onehot as paperdiagram says; percategory logsoftmax, Gumbelargmax, logspaceposterior. Preserve source representation as material detail; no equivalence claim to replacing it by rawonehot. |
| quantile_and_target | `make_dataset, normalize, cat_encode, build_target` | Quantile normaloutput, n_quantiles=max(min(ntrain//30,1000),10), subsample=1e9, seedTseed, fits train only then transforms everyloaded split. Optionalnoise block commented out. Ordinal encoder fittrain and unseen val/test category trainmax+1; onehot is separate optional branch. Regression joint rawtarget prepended before featuretransform; ypolicy may separately normalize D.y. |
| MLP | `MLPDiffusion, MLP.make_baseline, timestep_embedding` | Local rtdl-adapted MLP ReLU/dropout/linear; timeembedding dimension128 default; xprojection+timeembedding+SiLU(label_embedding) forconditional source (paper equation gives yembedding without that explicitSiLU). Derived d_in from trainfeature/categorysizes, no invented numeric d_in. Config exactwidths in source-bound settings. |
| optimizer_EMA | `Trainer, update_ema, scripts/pipeline.py main` | AdamW and linear learningrateannealing perstep, EMA=0.999 eachstep; ema_every1000 member is not the update cadence. Saves model.pt and model_ema.pt state_dict; defaultpipeline sample loads model.pt (nonEMA). top-level config seed applies evaluation; train receives no seed so defaults0, sample receives configured seed. |
| inputs_and_changeval | `make_dataset, read_pure_data, transform_dataset, prepare_fast_dataloader, change_val` | make_dataset eagerlyreads train/val/test y and presentnumeric/categorical .npy plus info.json, all np.load allow_pickle=True. train loader uses only trainsplit; transformer fittrain does not remove val/testread. change_val optin concatenates train+val then resplits random_state777 (stratifiedclassification). Sample calls make_dataset again; original path therefore differs from trainonlyfit/freshstatesample contract. |
| sample_inverse_tie_domain | `sample, to_good_ohe, round_columns, GaussianMultinomialDiffusion.sample_all` | Sample draws class using empirical torch.unique sortedlabels counts from D.ytrain; disbalance fix uses indexed Tensor tupleassignment intended to exchange firsttwo counts; effective counts/viewalias behavior remains unresolved under unacquired Torch1.10.1 source and requires separate pinnedinterfaceprobe, fill targets minoritydeficits, else ordinarycounts. Model usesclassindices, labelencoding/domain assumptions require own audit. Inversequantile/categorical transforms recreated fromdata. Re-reads X_num_train to detect<=32uniqueintegercolumns then nearestobservedvalue using sorted np.unique/cdist/argmin: exactties first/lower supportvalue. Onehot repair marks all equalmaxima (multihot ties), unlike argmaxfirst sampling. NaN sample rows trigger FoundNANsError, not fallbacktrainingrows; that fallback exists onlycommented out. Original infinity/domain/count0 behavior not established dynamically. |
| serializer | `train, sample, read_pure_data, transform_dataset, lib.util.load_pickle/dump_pickle` | torch.save state_dict only; torch.load(model_path,map_location=cpu) has no weights_only flag. Source version is Torch1.10.1+cu111, later defaults must not be assumed. Rawstate has no declaredsafe type/shape manifest or savedpreprocessor/classfreq/roundsupport closure. Numpy loads allow_pickle=True; cachepickle helper exists but make_dataset passes cache_dirNone (inactiveonmainpath). No file loaded duringthisaudit. |

論文と source の対応は形式・入力権限・表現の静的比較である。数値 kernel / RNG / dtype / backend / lifecycle の同等性は未検証。source と異なる log-onehot を通常の one-hot へ置換したり、EMA 保存の存在だけで既定 sample を EMA と表示したりしない。

## 個別設定票

| setting | network / target | optimizer / diffusion | 出力・seed・状態 |
|---|---|---|---|
| train.py signature defaults（不完全） | model_type=mlp、model_params=None、T_dict=None。幅・層・条件 target は未指定 | steps1000 / lr0.002 / weight_decay1e-4 / batch1024 / timestep1000 / cosine / mse | seed0、device cuda:1 は宣言だけ。parent_dir も必須。実行可能な設定として認定しない |
| tabddpm.original.churn2 | MLP [256, 256] / dropout0.0 / classes2 / is_y_cond=true / dim_t128 | steps1000 / lr0.001 / decay1e-05 / batch4096 / T1000 / cosine / mse | sample26000 / batch10000 / seed0 / model.pt |
| tabddpm.original.churn2.ddpm_cb_best | MLP [512, 1024, 1024, 1024, 1024, 512] / dropout0.0 / classes2 / is_y_cond=true / dim_t128 | steps30000 / lr0.0008057094292475385 / decay0.0 / batch4096 / T100 / cosine / mse | sample26000 / batch10000 / seed0 / model.pt |
| tabddpm.original.churn2.ddpm_mlp_best | MLP [512, 1024, 1024, 1024, 1024, 256] / dropout0.0 / classes2 / is_y_cond=true / dim_t128 | steps30000 / lr0.00015044197980173247 / decay0.0 / batch256 / T100 / cosine / mse | sample52000 / batch10000 / seed0 / model.pt |

各著者 config の train.T は quantile、T.seed=0、cat_encoding は unpack 後 None、y_policy=default。`__none__` を None にする lib.util.unpack_config の意味を保持する。7 numeric columns は config 宣言であり、実 d_in は train の category sizes から算出するため、未取得 dataset のカテゴリ数を埋めない。top-level seed は評価用に渡され、pipeline の train 呼出しには渡されないため train seed は signature default 0。diffusion cosine と optimizer の線形 lr annealing は別の scheduler。

JSON の 4 setting は実 config 値または実 signature default 値を canonical JSON hash と全 source hash に結ぶ。classification conditional / unconditional、regression joint / conditional の 4 branch は別の静的説明で、実行設定に数えない。regression conditional source には long cast など追加確認事項があり、paper の joint regression と混同しない。新しい profile は設定ごとに追加でき、文献・方式・設定の保持数を制限しない。

## 論文 Table1 と tuning source の差

論文 Table1 の training iterations は {5000,10000,20000}、生成割合は {.25,.5,1,2,4,8}。固定 scripts/tune_ddpm.py の objective は steps={5000,20000,30000}、2**suggest_int(-2,1) により割合 {.25,.5,1,2} を使う。保存済み著者 config の 30000 や train signature の 1000 を Table1 の値として表示しない。論文側も source 側も書き換えず差として保存する。

tuning trial は train / sample / eval に --change_val を付け、5 sample seeds の validation score を平均するが、最後の best config の train / sample 呼出しは --change_val を付けない。この静的 search protocol は runnable setting と別欄に記録し、実際の探索実行や著者の実験版を認定しない。

## fit / sample の許可入力と serializer

train が train loader を使っていても make_dataset は train / val / test を eager read する。normalizer の fit が train 限定であることは、他 split の読取がないという証拠にならない。change_val=true は train+val の再分割を行う別入力権限である。通常 profile は false を明示した。

sample は make_dataset を再呼出しし、クラス頻度、変換器、整数 support を実 train bytes から復元する。元コードの state_dict だけでは、入力を外した fresh process sample に必要な closure を満たさない。将来 O06-W06 は許可 train 入力だけで fit し、実際の transform/category map/class frequency/round support を安全な明示 state へ保存する差を別に監査する。val/test を渡さないために別アルゴリズムへ差し替えない。

[scripts/sample.py](https://github.com/yandex-research/tab-ddpm/blob/b476257dd460b778ba09eb97f7a51d6490fa17f8/scripts/sample.py) の torch.load は map_location=cpu のみで weights_only を指定しない。README の原環境は Python3.9.7 / Torch1.10.1+cu111 で、後年の default を原版へ当てはめない。torch.save は state_dict だが、任意 loader を安全化する型・shape manifest はない。Numpy 入力は allow_pickle=True、pickle cache helper も存在する（主 make_dataset は cache_dir=None）。この監査で load を実行してはいない。

## entrypoint の eager import closure

pipeline.py は --eval=false の場合も eval_catboost.py / eval_mlp.py / eval_simple.py を module load 時に import する。そのため CatBoost、skorch、sklearn などの実依存は evaluator の call を省略しても残る。3 helper の実 bytes と import statements を追加 pin した。import の必然性と、評価関数を呼ぶ権限・入力は別である。

evaluator の数値的 fitting / evaluation body は取得済みだが、この生成器監査では未レビューとして理由と次条件を残す。原 pipeline を実行する前には import side effect と依存 artifact / license / lock を確認し、評価を行う場合はその数値 body を別途監査する。minimal adapter entrypoint を作る場合も、新 source bytes に対する新監査が必要であり、--eval=false が import を消すとは扱わない。ここではいずれも import していない。

## CTGAN / TVAE との共有項目の照合

原 step3 の n_jobs=-1 は正確には CTGAN v0.11.0 の DataTransformer._parallel_transform が所有する。RDT 本体の loop と呼ばない。DataTransformer.transform は 500 行未満で synchronous、500 行以上で Parallel(n_jobs=-1)。TVAE.fit も同じ transformer を使う。RDT は ClusterBasedNormalizer/OneHotEncoder を提供し、CTGAN の依存指定 rdt>=1.14.0 は上限・完全 lock を持たない。

固定 RDT1.14.0 は `03bd31f5d779cc050ee25b153ee449968a5fc477`、joblib1.5.3 reference は `40cd002ae1765195dfc4738a6bc7f5534b420a21`。joblib._get_config_param は Parallel に明示された n_jobs を context より優先する。BLAS1 や parallel_config(n_jobs=1) の指定だけで、明示 -1 が 1 worker に変わるとは扱わない。将来の adapter は監査済み serial route または実際の 1 worker backend を確認する。ここでは backend を実行していない。joblib reference は現 Zoo lock に由来し、CTGAN 実行 lock の代わりではない。

TabDDPM 自身は RDT を使わず sklearn transform を用いる。lib.__init__ の torch.set_num_threads(1) は外側 concurrency 管理の代用ではない。本作業では import しておらず、それを実行済み設定へ数えない。共有 asset は read-only に reuse し、各 trained method の source/設定/受入は別々に記録する。

## 依存・license・未確認事項

固定 requirements.txt は NumPy1.21.4 / SciPy1.7.2 / sklearn1.0.2 / libzero0.0.8 / rtdl0.0.9 等の version を宣言するが、transitive lock や wheel bytes hash ではない。Torch の指定は README に別記。pipeline が import する matplotlib など明示 requirement にない依存もあり、環境完成としない。lib package の wildcard import により deep/metrics/util も closure に入り、未使用 helper の存在と主経路の実行必要性を区別する。nirvana_dl.snapshot は条件付き backup helper に限られる。

top-level LICENSE.md は MIT（2022 Akim Kotelnikov）。同 notice と条件を保持する。これは全データや全 third-party package の利用・保存・再配布権限をまとめて証明しない。local MLP は rtdl 由来の適応と記されるが、その由来 commit の完全照合は未完。

未取得は dependency 実装 bytes / wheel / transitive lock、実 train data と fitted transformer / category support / class frequency / round support、trained weights、著者実験版 attestation。未実行は numeric / RNG / backend / serialization / fresh-process lifecycle 比較。JSON の unresolved はそれぞれ実理由と次条件を持つ。未取得 helper や新 source は取得・再レビューの対象として catalog に残し、既存方式の結果を実行条件にしない。

## 検証と互換性

原著節→symbol→params→source SHA→fit/sample role→差分を、77 symbol、4 setting、4 branch と dependency 欄で静的照合した。AST・TOML・JSON の読取、hash・locator・原 work mapping の検査だけを行う。動的な trained method test、full suite、CPU/ROCm training、性能測定は行わない。文書追加だけで既存 GeneratorLifecycle / bank / 通常 v1 / 古い source・lock・checkpoint・receipt・seal を変更しない。旧 artifact を補完・再署名・再採点せず、後続 adapter は新 source / output identity と別監査を要する。

## Source hash 索引

完全な symbol/line/AST と setting hash は 機械可読票（親ワークスペース資料、未同梱: `../../../../manifests/pwscup2026/zoo_work_planning_20261018/generator_audits/tabddpm.json`） に置く。以下は原実装の source bytes の SHA-256 で、依存 wheel やモデル重みの hash ではない。

| path | SHA-256 |
|---|---|
| `scripts/train.py` | `60ffb6071e2c119b373008f62cc584c85f77037be7a48340173fe58eb562aac3` |
| `scripts/sample.py` | `92fac2dce4e0cc7064bcb71d833c1bed028817f2ff8465f9978ae88caadc8ddd` |
| `scripts/utils_train.py` | `26e9eea579f3ca5943c8fde2bb6658545205efec3626f3cda1d9cc5c2eca79cc` |
| `scripts/pipeline.py` | `50004ba97ec666b21a105600c7dc4f6aef170a842af06831aa20e08ed73cc804` |
| `scripts/tune_ddpm.py` | `61d47532e0419f22e93465a78b5aba222558f2d720509324f94b68fbf24684ba` |
| `tab_ddpm/gaussian_multinomial_diffsuion.py` | `41f290c0c3bb1fbdbf5f0cf90cf29df0995aa058a846f57ed50a3667093d1486` |
| `tab_ddpm/modules.py` | `c1636d738bad90b571def06ee2b5bcb03e22f7577ab0d2d07ff806fb8b0023b4` |
| `tab_ddpm/utils.py` | `722a19ed84a65745472d95d8c563818f0971f8e946ee5b81d4a7a92670c472e1` |
| `tab_ddpm/__init__.py` | `77fc78fa6a3e838cd8b34790f238c88901494119d35aa7ba019670eb56fcb39a` |
| `lib/__init__.py` | `6802d1802819d9f921bfff3ec36952903d145b094d59bc0fe6b159172049efee` |
| `lib/data.py` | `74080d080ec6195ac73935aaf2a09a20f962ee78ea76c5d5a44e7833900b3556` |
| `lib/util.py` | `e22776aeacf3c5ece6883d8a930549cb4222a7261404dfe54d9a3e9d0529ea44` |
| `lib/deep.py` | `fcfca667a847dd952233a2bfbf6ac37dada9fb9c99ac4a4b5fb7ecdc4c428da1` |
| `lib/metrics.py` | `991ffbf3fdc1248534dee189da4655b0d8df74dea5069a8afcae90a4c0af1746` |
| `lib/env.py` | `b1d0b4f986fa1d8da1b0c83af1a015df4ac02a4ae6208c5cd3e7c2283d91b227` |
| `requirements.txt` | `2a40925a0176ab0f57f415b330ca131e2d1e4d7e47a9d1f702d2df4b5e5160ab` |
| `README.md` | `99b1a451d7161264e8e32433c9b5c4da74879bcd83d1dc3f47a704d8951e652d` |
| `LICENSE.md` | `be701b4d15238cf3c2d730ead1b72868a99e397fe872da0e89e07ce50e68ca99` |
| `CONFIG_DESCRIPTION.md` | `a2586d86251e75695e283862690670402881ce742b4b20f643bf882e6fa6d87b` |
| `exp/churn2/ddpm_cb_best/config.toml` | `c601b334e49062a1fe2da765c22767626e2478bf295faf6313bd704732c5e6d4` |
| `exp/churn2/config.toml` | `e5b571a95162a652fb0bf6963894d4f7bd0ad6af23c8d2e127d86ae8dc999d72` |
| `exp/churn2/ddpm_mlp_best/config.toml` | `b4fed4a225190587ae6f6c5e7f6e9222dee02300e601232414b778488a3722dc` |
| `.gitmodules` | `15245508b46dc04ae25e3a1ac017d93a8e7d1c7ec2043415cc5be1806dea8def` |

Setting `tabddpm.train_signature_defaults_incomplete`: `959c9d3b53e1309168e1893305dd06158ae49dc989ca98b88f531d5d3ef900a6`。

Setting `tabddpm.original.churn2`: `df30eaeb9b4c78e852a6145db32b0eeccaca79dbd3d3ddda3d39c64b656dfc87`。

Setting `tabddpm.original.churn2.ddpm_cb_best`: `f7357ec2306cedb7c98210bf78f555c23fdc650cde458ed26d277c6a84cfabd3`。

Setting `tabddpm.original.churn2.ddpm_mlp_best`: `569c004ba562f7d2010737854973bbae4ed73c1190b52a5da9b208bb8ef3ad07`。

Additional eager import source `scripts/eval_catboost.py`: `3c3818e5c11253134668a199d2a7e19c719dda2c6887fe61ba8a23c247a5c6e9`。

Additional eager import source `scripts/eval_mlp.py`: `6b40725e460979c16910dfd28fb9eb33ebc09cae6b9523176714b22cfb8bd855`。

Additional eager import source `scripts/eval_simple.py`: `b74f103f77b1530263fd5cc10dbbc4cd259c664aa3871345429570d79213f7ce`。
