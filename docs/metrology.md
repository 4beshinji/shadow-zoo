# 外部metrologyの入力・指標・来歴契約（V08-W01）

Zoo独自の比較台帳であり、外部指標をZooのgameへ接続する実装ではない。
機械可読正本はrepository sidecar `manifests/pwscup2026/zoo_work_planning_20261018/metrology_contracts.json`（論理名 `metrology_contracts.json`）。本単位のaudit.requiredはfalseで、
全指標の実行・性能・形式保証・配布承認を認定しない。数値実測値、実行費、runtime backend hashは
未取得のものをnull+理由で残す。SDNist/SDGymをZoo依存lockへ追加せず、外部コードをimport/実行しない。
S01-W01の受入済repository sidecarとportable文書の配置に合わせ、旧project内JSON候補から移す。全旧catalogを保存し、末尾に同一JSON全文を埋め込む。
既存release_auditのJSON/runtime/provenance/secret guardやallowlistは変更しない。

## 原典と実配布版

* [SDNist v2.5.0 release](https://github.com/usnistgov/SDNist/releases/tag/v2.5.0) の実commitは
  `f048b1c2ca3815239982ac181ec8cd01840fc351`。公式raw source、LICENSE、setup、metric/report、
  dataset codebookを取得し各実bytesのSHA256を台帳へ結ぶ。release日時は2025-07-16。
  READMEはv2.5/ACSのみと記す一方、このreleaseと実装はSBOも扱う。readonly調査では実branchを優先し、
  説明の不整合も保存する。version.pyは2.5、Gitタグはv2.5.0である。
* [SDGym v0.15.1](https://github.com/sdv-dev/SDGym/releases/tag/v0.15.1) の実commitは
  `3f8190d8b1cc9110820b271fcd29fba23e31dc30`。公式archive/実sourceとbackend定義を取得し比較する。
  sdmetrics>=0.29.0/SDV>=1.37.0は範囲依存であり、そのままruntime版やbinaryが固定されたとはしない。
  比較用に取得したSDMetrics 0.29.0は明示した静的参照で、SDGym実行時の解決結果ではない。
* [Senほか2023](https://papers.neurips.cc/paper_files/paper/2023/file/a15032f8199511ced4d7a8e2bbb487a5-Paper-Datasets_and_Benchmarks.pdf)
  の実PDFはSHA256 `918386691ee52e0ab6c757ec31b71bd7653ca8557ec1f633479dd26c43035307`。
  §3の2019 ACS/ID・分割の限界、§4のmetrologyとUEMの限界を読む。2023論文を2025/2026実装の
  全branchの式根拠へ代用しない。SDV2016論文は原計画のbibliographic履歴にとどめ、本文未取得の式を推定しない。

SDNistの公式PyPI `sdnist/2.5` と `sdnist/2.5.0` metadataは照会時HTTP404、
取得できた全release metadataは2.4を最新としている。READMEのpip案だけで2.5のwheel取得を認定せず、
2.4へ黙って置換しない。取得済commit sourceのhashと、未取得配布wheel/binaryのhashは別欄である。
指定版releaseにあるBenchmarkData.zipはpublisher digest付きだが、この調査では実データarchiveをdownloadしない。
publisher metadataのdigestは、実受領bytesを自分でhashした証拠ではない。

現V01 `literature_registry.json` はDOMIAS/Gen-LRA/LiRA/TAPAS/Anonymeter等のカードを持ち、
SDNist/SDGymカードは未登録である。V01/U07のsource-cardと未取得状態の規約を参照するが、
架空の既存card IDや取得済statusを作らない。今後の登録はnonblocking coordinationであり、原workに硬い依存を追加しない。

## 入力roleと変換

外部 `target/real_data` は比較参照集合、`deidentified/synthetic_data` は公開合成物である。
SDNistでtargetを参照した前処理・回帰・PCAや、SDGym品質reportが両表を読むことは、
Zoo攻撃者が隠されたmember/truthへアクセスしてよいという権限ではない。
外部benchmarkの参照学習、synthetic learner、validation、holdoutの実集合と使用目的を別に記録する。
列名targetを一つ持たないfidelity指標に、AIAのtarget/known_columnsを推測補完しない。

SDNist Datasetはcodebookにない合成列を除外し、drop/stable特徴を適用し、
invalid値のある特徴を評価対象から外す。validate内では一部NaN行の削除もあり得る。
cleaned(c_)、transformed(t_)、binned(d_)、rawのhash/列順/行数/変換を別に記録する。
数値null/codeのmappingとカテゴリcode変換、DENSITY bin、連続値binの実規則をsourceへ結ぶ。
unknown列・invalid列を黙って消した評価をZooの全schema検証合格と扱わない。

ACS configのstable featureはPUMA、SBOはSECTOR/FIPST。ACSのPCA log変換はfalse、SBOはtrue。
ただしget_stable_featuresはset intersectionをlistへ戻して順序を失うため、SBOのprimaryが常にSECTORとは限らない。
両順序の設定を保持し、実行時に実順序を固定する。bin境界もtarget percentilesだけでなくsynthetic extremaの影響を受け得る。
v2.5のSBO branchでは回帰・相関・inconsistency・一部privacy表示等をskipする。
ACSのSEX/RAC1P/EDU/PINCP_DECILE/QI等は明示domain profileであり、一般schemaに同名列を作って代用しない。
一般schemaへ移す場合は公開/許可参照由来の型・単位・null・カテゴリuniverse・stable group・target/X・
bin/変換と権限を定義した新profileと別source-bound監査を必要とする。対応不能はその指標だけ理由付き未評価。
別指標・別algorithmへの暗黙置換をしない。

## 指標の分類と分母

詳細な式・source symbol/hash・active/skip条件・denominator・directionはJSONの全entryに保持する。
以下の表は結果を合算するscorecardではなく、異なる推定対象を区別する索引である。

| 系統 | 実際に比較するもの | 解釈の境界 |
|---|---|---|
| SDNist K-marginal/群別/背景subsample | binned度数密度の差、overallは平均L1から0–1000へ変換、群別は参照group massでclip/scale | 各表の行数で密度化する。再現行数や人物nではない。group重みとoverallを混ぜない |
| SDNist univariate | 値ごとのcount差の正規化、count表とplot | normalized L1の分母をbackend通り記す。任意のTVや確率L1へ改称しない |
| SDNist Pearson/Kendall | 選択特徴のsigned相関行列差 | 比率や予測accuracyではない。constant列等のfallbackと図のscaleを記録 |
| SDNist regression | ACS EDUとPINCP_DECILEの回帰・群別密度 | slope/interceptやdensityを一般下流taskのholdout精度と表現しない |
| SDNist propensity | target対syntheticのsource labelを同じpooled表上CARTで学習しpMSEを算出 | real/synthetic識別であり、独立member/nonmemberのrelease MIAではない |
| SDNist PCA | target-fit標準化/主成分とsynthetic投影の図 | scalar quality scoreや臨床便益を自動生成しない |
| SDNist inconsistency | ACS明示ルールの違反count/割合 | 臨床・意味真正性を一般検証するものではない。textとcodeの差も保持 |
| SDNist UEM | 全評価特徴でtarget内一度だけのrecordがsyntheticに完全一致する数 | record reproduction。unique-target数が分母、人物同定やMIA性能/DP保証ではない |
| SDNist apparent-match/kDiSCO | QI一致、属性の一意値/条件付き推測とcorrectness | attribute-disclosure proxy。Zoo QI AIA/gameへの同一性を推定しない |
| SDGym quality | column shapesとcolumn-pair trendsのbackend report | fidelity。property内/間の集約、NaN除外と比較対象を記録 |
| SDGym diagnostic | data validity/structure等のbackend report | schema diagnostics。Zoo source sealや測定意味の認証ではない |
| SDGym DCR privacy | syntheticとrealの最近傍距離によるbaseline比較 | distance/disclosure proxy。release MIAのTPR/FPR/包含介入とは別 |
| SDGym optional SDMetrics | callerが明示したmetricとkwargs | 選択ID/版・role・式・支持を個別登録。default未指定で全registry metricを実行したとはしない |
| SDGym resource | fit/sample/evaluation時間・peak memory等の実装欄 | 実際の単位/測定区間を保持し、whole-workflow費用や未測定工程を埋めない |

未知の将来custom metric/synthesizerはcatalogに追加できる。具体式/backendが未取得ならその実際の理由と次の取得条件を残す。
本表の件数はcatalogの上限ではなく、既存方式の失敗を新機構の着手条件にしない。

UEMはtarget内duplicate全行をunique集合から外し、synthetic duplicateは一致count前に除く。
unique-target分母0の場合にbackendがpercentage0を返す規約も記録するが、
その0を定義済risk estimateや「完全なprivacy」と表示しない。空targetの別分母例外もbackendの状態として残す。
UEM=0でも、非自明な変換を施したreleaseにrecord由来の情報が残り得る。
高いfidelity/utility、UEM0、観測した攻撃非成功をMIA不可能性又はformal DPへ自動対応させるentryは作らない。
formal epsilon/deltaは機構と隣接性・profile・会計の別証拠がなければnull/unknownである。

## dataset download、cache、費用、権利

SDNist CLI setupはdownload=trueを渡す一方、report.runの直接API defaultはfalse、Dataset defaultはtrue。
load.check_existsはv2.5.0 BenchmarkData.zipをroot.parent/data.zipへ取得し、CRC等のzip整合後に展開・copy・削除する。
このCRCはsource SHAや署名による真正性検証ではない。既存rootに不足がなければ再downloadせず、
report.runはoutput_directory/report.jsonがあれば再採点を省く。cacheは入力hash/metric版/権限への認証ではない。
公開時にdataの受領hash、source、版、subset、各変換とpermissionを別に固定し、networkを必要とする工程を明示承認する。

SDGymのS3/AWS download・local cache/result reuse・並列/timeout/resource項目はJSONで実引数へ結ぶ。
この調査でS3・AWS認証・data download・synthesizer fit/sample・metric実行をしない。
外部データに明示されたtrain/testがあっても、その用途・粒度・同一person/household/source共有は別の来歴確認を要する。
実memory/time/costは全null/未測定。式が同じでも各settingの分割・サイズ・seed・metric kwargs・backend解決・
thread/worker/GPUと測定区間を新runで固定する。資源の実測はbatchingの根拠で、研究価値の否定には使わない。

SDNist LICENSEはNIST noticeの保持・出所明示・変更通知等を含み、NIST employee codeの米国内copyright非適用を記す。
SDGym v0.15.1はBUSL-1.1のAdditional Use Grant/Change License条件を持ち、単にMITと表示しない。
取得したSDMetrics比較版と依存の権利もそれぞれ原LICENSEへ結ぶ。
source codeの利用条件、各datasetの権利、dependency wheelsの再配布、Zoo owner license holdは別である。
現provenanceのpending_owner_decision/external_publication_authorized=falseを変更・解除しない。
GitHub/PyPIの説明やlabelは権利の認証や法的助言を代替しない。

## ACS、元ID、分割独立性

2019 ACS excerptの公式資料は24特徴とnational27254/MA7634/TX9276を記す。
これは引用元版の説明値であり、この調査でdata行を読んで再計数した実績ではない。
同資料は2018をcontrol/baselineとして添えるが、標準evaluatorは2019を対象とする。
Sen2023 §3は当時のexcerptにhousehold/individual IDと明確なtrain/test区分がないと明記し、
survey weightのsynthetic後の意味の保持も未解決とする。現codebookと資料の版を分け、
年の違い・PUMA名・source-record hash・乱数seedだけでperson/household独立性を認定しない。
SBO target/withheldも別profileで、ACSの人物単位と読み替えない。

Zooへ使う場合、元archive/memberの受領hash、列順/typed値のrecord identity、重複・transform・splitのlineage、
同一person/household/施設/時点の共有、学習/背景/校正/確認の使用権限をdataset_identity側へ渡す。
IDが提供されないならunknownの粒度を記し、同source再分割のcorpus条件付き比較と人口一般化を区別する。
独立性の根拠がない場合は人口間区間や新人口一般化を未算出/未確認にするが、
許可された固定corpusの記述比較を一律停止させない。
source/hash検査は同bytesの確認であり、実person独立性・権利・labelの真実性を暗号学的に認証しない。

## 静的照合と互換性

原3steps/2受入/1static検証、原packageとDAG、全具体profile/metric設定を私有reviewへ固定する。
紙上例は独立読者が分子分母・符号・変換・拒否境界を照合するもので、実metricの実行結果ではない。
未取得backend/binary/licenseの範囲を監査済みにせず、後続実接続で必須source-bound監査を行う。
現Zooのsource_accounting、B/B+S下流点予測、V01 registry、metric definition metadataを別にcaptureし、
外部metadataをZoo source sealと同等の認証へ昇格させない。
計算API/既定設定/lockを変更せず、旧checkpoint/receipt/凍結sourceの値とhashを保持する。
将来sourceが変わった実行は新run/output identityを持ち、過去artifactを新監査の合格へ変換しない。

## 現行providerとの対応と配置

S01-W01の [用途別utility原仕様](utility_study.md)、V01の [一次資料台帳](literature.md)、U07の [source-card契約](literature_registry.md) を読み取り専用で参照する。S01のtarget/X、目的、arm、単位、方向、支持、実validation開示は外部metricと別に宣言する。S01-W03の臨床仕様は未完了であり、accuracyやfidelityから臨床便益を推定しない。現在の15既存cardに指定SDNist/SDGym版のcardはないため、card IDはnull、canonical登録待ちと実理由・次条件を保持する。一次bytesの実受領と、registryへの登録と、実接続の承認は別である。

今回の追補は既存の公式primary byte群を再利用し、元の取得時刻・hash・未取得backendを保持する。新しいネット取得やbackend実行を行ったとは扱わない。15 SDNist metric、27 SDGym metric/report policy、82未選択alias、8人工紙上例と全192元settingを残す。追補のmetric_semantic_viewは全42metric/report policyの分類・estimand・role・尺度・支持・target/X・用途・未測定costを同じ原catalogのpointerへ結ぶ。backendに存在しない2 sequential classは式をnullのまま、実runtime選定と原source取得の次条件を残す。

原target `docs/metrology_contracts.json` は歴史candidateとして保存する。新sidecarの論理名は同じで、provenance.tomlのowned appendもその論理名を参照する。既存provenance prefixは保持し、owner license/publication holdを変更しない。旧receipt/IR/192件の検査は旧bytesの履歴として残し、新source/current-provider束縛の検査へ読み替えない。

## 自己完結した機械可読metrology契約全文

repository正本: `manifests/pwscup2026/zoo_work_planning_20261018/metrology_contracts.json`。SHA256 `c91d8aab9676669de2b3231d67b829d81437d064598a6b0e77818df4a7c8f340`、613483 bytes。以下fence内部は同一bytesで、runtime設定ではない。

<!-- v08-metrology-contract -->
```json
{
  "schema_version": "shadow-zoo-metrology-contracts-v1",
  "work_id": "V08-W01",
  "origin": "Zoo-original comparative documentation of official external implementations; not a paper reproduction or executable adapter",
  "execution": {
    "third_party_imports": false,
    "metrics_run": false,
    "data_download": false,
    "dependencies_added": false,
    "method_connection_approved": false,
    "audit_required": false
  },
  "result": {
    "status": "not_evaluated",
    "value": null,
    "reason": "Documentation/source inspection only; no actual benchmark or metric evaluated"
  },
  "formal_privacy": {
    "epsilon": null,
    "delta": null,
    "status": "unknown",
    "reason": "No mechanism/profile/accounting proof established; fidelity and empirical disclosure proxies are separate evidence"
  },
  "source_card_coordination": {
    "provider": "V01/U07",
    "blocking": false,
    "existing_registry": "pwscup/shadow-zoo/docs/literature_registry.json",
    "sdnist_card_id": null,
    "sdgym_card_id": null,
    "reason": "Current registry has no SDNist/SDGym card; do not invent acquired entries",
    "next_condition": "Canonical source-card owner registers these pinned identities and acquisition states without rewriting prior cards"
  },
  "input_role_policy": {
    "external_target_or_real": "Reference data permitted for each external comparison; not automatically evaluator truth exposed to a Zoo attacker",
    "external_synthetic_or_deidentified": "Released synthetic artifact being evaluated",
    "downstream_target": "Only explicit metric task target, not the name target_data",
    "known_columns": "Explicit predictor or QI subset from the selected metric/profile; no column-name inference",
    "train_validation_test": "Record actual source sets, permitted labels, preprocessing fit and selection roles before any future run",
    "external_label_metadata": "Caller-supplied reporting facts, no authenticated source seal or DP proof",
    "hash_scope": "Byte integrity only, not authorship, rights, independence, truthful labels or scientific validity",
    "authority": "Each new Zoo connection retains original visible-input/provenance contracts and all-setting source-bound audit"
  },
  "sdnist_acquisition": {
    "tag": "v2.5.0",
    "commit": "f048b1c2ca3815239982ac181ec8cd01840fc351",
    "version_py": "2.5",
    "release_published_at": "2025-07-16T15:14:30Z",
    "source_status": "official commit-specific raw files acquired and locally SHA256-hashed",
    "pypi_2_5": {
      "status": "not_acquired",
      "http_status": 404,
      "url": "https://pypi.org/pypi/sdnist/2.5/json"
    },
    "pypi_2_5_0": {
      "status": "not_acquired",
      "http_status": 404,
      "url": "https://pypi.org/pypi/sdnist/2.5.0/json"
    },
    "pypi_all_metadata": {
      "reported_latest": "2.4",
      "contains_2_5_release": false,
      "substitution_permitted": false
    },
    "readme_release_discrepancy": "README introduction onlyACS conflicts with release/SBO branch; Python tag/version and PyPI availability are separate",
    "runtime_backend": null,
    "runtime_reason": "Declared dependency pins inspected, but no installed SDNist/backend binary/source execution closure acquired or approved",
    "next_runtime_condition": "Acquire actual designated distribution or reviewed source build, exact environment/lock/backend bodies and separate all-setting connection audit",
    "benchmark_archive": {
      "status": "not_downloaded",
      "url": "https://github.com/usnistgov/SDNist/releases/download/v2.5.0/BenchmarkData.zip",
      "publisher_reported_bytes": 19904147,
      "publisher_reported_sha256": "3fd0a6b8501562bb8d6c870a5699a7eef891fa9572b7f0103d6565f869f2ee5d",
      "locally_verified_sha256": null,
      "reason": "No person/business record archive acquisition in this paper task"
    },
    "license": {
      "kind": "NIST notice",
      "sha256": "8e6833bd6bd35dadd415147ba53a8eca4c3d31c53cb589e97abba6a4efd5b953",
      "bytes": 1830,
      "scope": "Keep full notice, attribute NIST, mark modifications; US NIST employee copyright scope is not a global dataset/dependency redistribution approval"
    },
    "download_cache": {
      "cli_download": true,
      "direct_report_run_default_download": false,
      "Dataset_default_download": true,
      "root": "BenchmarkData or caller data_root",
      "temporary": "root.parent/data.zip -> sdnist_data -> copy to root -> remove temporary zip/extraction",
      "archive_check": "ZipFile.testzip CRC, not pinned SHA or signature authentication",
      "existing_data": "Existing requested file suppresses download; no input-content authentication inferred",
      "report_cache": "Existing output_directory/report.json reuses UI/report without recomputing; not keyed by scientific input/source identity",
      "future_control": "Preacquire authorized archive, verify actual hash, set download=False and isolated explicit cache/output; do not reuse unverified cache as a new score"
    },
    "runtime_cost": {
      "value": null,
      "unit": "not_measured",
      "reason": "No metric run; source notes retain symbolic scan/fit/plot/combination cost only"
    }
  },
  "dataset_identity_contract": {
    "acs_profile": {
      "source_year": 2019,
      "features": 24,
      "documentation_counts": {
        "national": 27254,
        "massachusetts": 7634,
        "texas": 9276
      },
      "count_status": "official documentation values, not locally reparsed record counts",
      "null_code": "N including numeric columns; transform must be recorded",
      "stable_features": [
        "PUMA"
      ],
      "correlation_features_source": "BenchmarkData/ACSDataExcerpts/config.json",
      "pca_log_continuous": false,
      "survey_weights": "present but metric row-count formulas do not automatically use them"
    },
    "sbo_profile": {
      "source_kind": "business-owner survey excerpt, not person ACS",
      "documented_features": 130,
      "target_and_withheld": "different named state mixtures; independence not certified by the names",
      "null_code": "empty CSV field",
      "stable_features": [
        "SECTOR",
        "FIPST"
      ],
      "primary_order": "get_stable_features set conversion loses key order; record actual order and review both variants",
      "pca_log_continuous": true
    },
    "historical_paper": {
      "url": "https://papers.neurips.cc/paper_files/paper/2023/file/a15032f8199511ced4d7a8e2bbb487a5-Paper-Datasets_and_Benchmarks.pdf",
      "sha256": "918386691ee52e0ab6c757ec31b71bd7653ca8557ec1f633479dd26c43035307",
      "bytes": 2989680,
      "reviewed": "Sections3-5; 2023 excerpt limitations and empirical metrology, not later branch fidelity",
      "historical_missing": [
        "Household IDs",
        "Individual IDs",
        "clear training/testing partition"
      ],
      "scope": "2023 paper version; current metadata must be checked separately"
    },
    "current_metadata": "Commit-specific 2018/2019 ACS schemas and SBO target/withheld schemas acquired without reading records; no individual/household ID columns in listed ACS24 schema",
    "2018_control": "Official README provides prior-year control/baseline, but standard evaluator configured for 2019; different year is not a proof of disjoint people/households",
    "general_schema_conversion": [
      "Explicit typed columns, order, units, null codes, category universe",
      "Permitted fit/target/known/QI roles and actual data hashes",
      "Raw/cleaned/transformed/binned counts and mapping/selection lineage",
      "Source record identities vs person/household/group IDs",
      "Stable/group order, split provenance, leakage and shared source",
      "New profile and independent source-bound review before method connection"
    ],
    "unknown_identity": "Keep actual unavailable ID/person-sharing evidence and next acquisition condition; source-record hash or seed is not population independence",
    "comparison_condition": "Fixed authorized corpus descriptions may proceed; independent-population intervals/generalization require separately verified population/source-sharing assumptions",
    "synthetic_weight_semantics": "Post-synthesis survey weights do not retain original population meaning automatically"
  },
  "paper_oracles": [
    {
      "id": "uem_unique_denominator",
      "kind": "hypothetical_hand_reference",
      "T": [
        "A",
        "A",
        "B",
        "C"
      ],
      "S": [
        "A",
        "B",
        "B",
        "Z"
      ],
      "expected": {
        "unique_target": 2,
        "matched_unique_target": 1,
        "matched_percent": 50,
        "unique_percent_of_target": 50
      },
      "derivation": "A excluded from eligible T because duplicated; B matched once after S dedup; denominator is B,C not all4"
    },
    {
      "id": "uem_zero_eligible",
      "kind": "hypothetical_contract_reference",
      "T": [
        "A",
        "A"
      ],
      "S": [
        "A"
      ],
      "expected": {
        "eligible_support": 0,
        "matched": 0,
        "raw_backend_percent": 0,
        "risk_zero_established": false
      },
      "derivation": "Backend 0 is retained as a raw convention; no defined eligible rate or no-leakage guarantee inferred"
    },
    {
      "id": "kmarginal_score",
      "kind": "hypothetical_hand_reference",
      "p_T": [
        0.5,
        0.5
      ],
      "p_S": [
        0.25,
        0.75
      ],
      "expected": {
        "probability_l1": 0.5,
        "tv": 0.25,
        "score": 750
      },
      "derivation": "sum absolute differences=.5;500*(2-.5)=750; TV is separate factor1/2"
    },
    {
      "id": "univariate_max_count",
      "kind": "hypothetical_hand_reference",
      "counts_T": [
        2,
        1
      ],
      "counts_S": [
        1,
        1
      ],
      "expected": {
        "upstream_max_normalized_l1": 0.5,
        "probability_l1_expression": "|2/3-1/2|+|1/3-1/2|=1/3"
      },
      "derivation": "[1,.5] vs[1,1] is not per-table probability normalization"
    },
    {
      "id": "equal_marginal_different_joint",
      "kind": "hypothetical_hand_reference",
      "T": [
        [
          0,
          0
        ],
        [
          1,
          1
        ]
      ],
      "S": [
        [
          0,
          1
        ],
        [
          1,
          0
        ]
      ],
      "expected": {
        "marginal_frequency_difference": 0,
        "joint_probability_l1": 2,
        "same_dependence": false
      },
      "derivation": "Equal marginals, disjoint2-cell joint support"
    },
    {
      "id": "invertible_release_without_exact_rows",
      "kind": "hypothetical_logical_counterexample",
      "T": [
        1,
        2
      ],
      "S": [
        101,
        102
      ],
      "public_mapping": "S=T+100",
      "expected": {
        "unique_exact_matches": 0,
        "record_information_destroyed": false,
        "dp_or_mia_impossibility_established": false
      },
      "derivation": "Public inverse subtracts100; no source-specific attack or DP calculation performed"
    },
    {
      "id": "labels_are_not_seals",
      "kind": "hypothetical_authority_case",
      "labels": {
        "epsilon": "1",
        "method": "reported"
      },
      "expected": {
        "source_authenticated": false,
        "formal_dp_proven": false
      },
      "derivation": "Caller label lacks actual source/mechanism/proof binding"
    },
    {
      "id": "unmeasured_cost",
      "kind": "hypothetical_status_case",
      "measured_time": null,
      "measured_rss": null,
      "expected": {
        "status": "not_measured",
        "replace_with_zero": false
      },
      "derivation": "No benchmark executed"
    }
  ],
  "claim_constraints": [
    "No UEM0/high fidelity -> MIA impossibility/DP implication",
    "External target/synthetic detection is not Zoo membership intervention",
    "Exact matches refer to record tuples, not authenticated people",
    "Metric family scores, undefined values, backend conventions and missingness remain separate",
    "External labels, source hashes and Zoo seals have different authority boundaries"
  ],
  "catalog": {
    "numerical_retention_ceiling": null,
    "new_mechanisms_wait_for_old_failure": false,
    "unselected_optional": "Remain visible with actual missing selected kwargs/backend/roles/source closure and next connection-review condition",
    "resource_policy": "Measured cost determines batching/concurrency, not research value"
  },
  "compatibility": {
    "computation_apis_defaults_lock_changed": false,
    "frozen_checkpoints_receipts_source_hashes_changed": false,
    "old_artifact_new_approval_conversion": false,
    "future_changed_source": "new run/output identity and all-setting audit; no old-anchor source replacement"
  },
  "rights": {
    "zoo_owner_license_hold": "pending_owner_decision",
    "external_publication_authorized": false,
    "source_code_data_dependency_rights_separate": true,
    "status": "source-text inventory; no legal or publication authorization"
  },
  "sdnist_metric_contract": {
    "schema_version": "sdnist-static-metric-review-v1",
    "upstream": {
      "repository": "https://github.com/usnistgov/SDNist",
      "tag": "v2.5.0",
      "commit": "f048b1c2ca3815239982ac181ec8cd01840fc351",
      "acquisition_file_sha256": "e984b27ae1478e2ab106fae37fd7f9dcb9b878cc80f70979ee6d6f7168d524b7"
    },
    "execution": {
      "third_party_imports": false,
      "metric_execution": false,
      "tests": false,
      "environment_changes": false,
      "network": false,
      "scope": "source reading and stdlib metadata serialization only"
    },
    "primary_paper_review": {
      "DiSCO_paper_cited_by_source": "Raab GM,Nowok B,Dibben C.2024.Practical privacy metrics for synthetic data.arXiv2406.16826",
      "paper_acquired": false,
      "paper_fidelity": "not_established",
      "reason": "DiSCO source cites an adjusted paper implementation. Paper fidelity is not established by this source-only card; acquire versioned primary paper and author implementation before any future paper-reproduction claim or audited connection."
    },
    "backend_closure": {
      "status": "not_acquired_not_executed",
      "declared_versions": {
        "numpy": "1.26.4",
        "pandas": "2.2.0",
        "scikit-learn": "1.6.1",
        "scipy": "1.13.1",
        "matplotlib": "3.9.4"
      },
      "installed_binary_or_source_fidelity": "not_established"
    },
    "reviewed_sources": [
      {
        "path": "README.md",
        "sha256": "476c40e19baeca5006b98506eb21055777a23a5181dcc35bfe5a3b73466ab955",
        "bytes": 18128,
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/README.md",
        "symbols": [
          "ACS-only introduction; SBO CLI examples"
        ]
      },
      {
        "path": "setup.py",
        "sha256": "a7666d82e788e29276bf17c9ee62d9edb3fdd158e302a5dd63f13aa49d0f7359",
        "bytes": 1706,
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/setup.py",
        "symbols": [
          "install_requires"
        ]
      },
      {
        "path": "requirements.txt",
        "sha256": "0c0b013b0921486fdfdba4f64c221d3c8ba8aa48a4b88d6b0007430e93fc5d2d",
        "bytes": 364,
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/requirements.txt",
        "symbols": [
          "UTF-16 dependency pins"
        ]
      },
      {
        "path": "sdnist/__init__.py",
        "sha256": "f2c4170ba17b85093eba5e49e01d193b2491422e39e8d432eb0e4fb9a5b10417",
        "bytes": 4003,
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/sdnist/__init__.py",
        "symbols": [
          "score"
        ]
      },
      {
        "path": "sdnist/report/score/utility/__init__.py",
        "sha256": "4c8080b08d71afc3330a18ed6a00ec5506b8766f71f243d570bd2953d4b5fa00",
        "bytes": 5712,
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/sdnist/report/score/utility/__init__.py",
        "symbols": [
          "utility_score"
        ]
      },
      {
        "path": "sdnist/report/score/privacy.py",
        "sha256": "162686a7146ead14518484009b0aa127533381e18fe4e2deb9b528fcbde35d23",
        "bytes": 8370,
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/sdnist/report/score/privacy.py",
        "symbols": [
          "privacy_score"
        ]
      },
      {
        "path": "sdnist/report/dataset/__init__.py",
        "sha256": "55572921975c3a4a9180a8f5f8fcb45d30aa47acbac953737d3767ebe9f363eb",
        "bytes": 17960,
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/sdnist/report/dataset/__init__.py",
        "symbols": [
          "Dataset.__post_init__",
          "get_stable_features",
          "Dataset._fix_features",
          "Dataset.remove_unknown_features"
        ]
      },
      {
        "path": "sdnist/report/dataset/validate.py",
        "sha256": "43e18247bac45149cf454e37d0c0c6cd2ea16919d751e0760ee0e818e5c8e096",
        "bytes": 8690,
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/sdnist/report/dataset/validate.py",
        "symbols": [
          "validate",
          "validate_categorical_feature",
          "validate_continuous_feature"
        ]
      },
      {
        "path": "sdnist/report/dataset/transform.py",
        "sha256": "d9f87be714978a42b0485c36fc6849c2b05dc32fb5b2cb713d89cdffcb2bc9a4",
        "bytes": 6221,
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/sdnist/report/dataset/transform.py",
        "symbols": [
          "transform",
          "transform_old",
          "get_null_codes",
          "get_str_codes"
        ]
      },
      {
        "path": "sdnist/report/dataset/binning.py",
        "sha256": "5d8756f885f245a19290207173a8490193047165915ad875af0a793870cdcd1c",
        "bytes": 10041,
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/sdnist/report/dataset/binning.py",
        "symbols": [
          "bin_data",
          "bin_continuous_feature",
          "bin_density"
        ]
      },
      {
        "path": "sdnist/report/dataset/data_dict.py",
        "sha256": "b5fc51bb85bb78fbff279f6fe8e80fa043880cc60dc6c6afaff9766d41af06c1",
        "bytes": 2507,
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/sdnist/report/dataset/data_dict.py",
        "symbols": [
          "safe_isnan"
        ]
      },
      {
        "path": "sdnist/utils.py",
        "sha256": "5a258c806d21505dcb6953f5a8bb51fc0bee828e1595d71bfa240b98f151a3c3",
        "bytes": 10150,
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/sdnist/utils.py",
        "symbols": [
          "to_num",
          "df_filter"
        ]
      },
      {
        "path": "sdnist/metrics/unique_exact_matches.py",
        "sha256": "51f2db16824510ab8f129e26f0cfd80e9646ad66c6226732ed52ded776238202",
        "bytes": 1711,
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/sdnist/metrics/unique_exact_matches.py",
        "symbols": [
          "unique_exact_matches"
        ]
      },
      {
        "path": "sdnist/metrics/kmarginal.py",
        "sha256": "299906d590f647902de6d6f3c31548750c797b260493f6bc678f82f315771321",
        "bytes": 6452,
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/sdnist/metrics/kmarginal.py",
        "symbols": [
          "compute_marginal_densities",
          "get_marginal_pairs",
          "KMarginal._compute_score",
          "KMarginal._compute_score_grouped"
        ]
      },
      {
        "path": "sdnist/metrics/univariate.py",
        "sha256": "24c4ecab42fffc5c73a30eadc4a3451611d457ff7f0a83bb7f14af2deb6bad7a",
        "bytes": 13180,
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/sdnist/metrics/univariate.py",
        "symbols": [
          "l1",
          "divergence",
          "UnivariatePlots.save_distribution_plot",
          "UnivariatePlots.count_values",
          "UnivariatePlots.separate_large_count_value"
        ]
      },
      {
        "path": "sdnist/metrics/pearson_correlation.py",
        "sha256": "a1bed7b365a6571a2337e96fd4d7a72e99b04dcf8635bfe1a68529f9fe985eec",
        "bytes": 1827,
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/sdnist/metrics/pearson_correlation.py",
        "symbols": [
          "PearsonCorrelationDifference.pair_wise_correlations",
          "PearsonCorrelationDifference.pair_wise_difference"
        ]
      },
      {
        "path": "sdnist/metrics/regression.py",
        "sha256": "82bda437b4ff6ccb59dac680b2bdfcac39cea2dfc37c2eb00546d9eb961bc188",
        "bytes": 8857,
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/sdnist/metrics/regression.py",
        "symbols": [
          "convert_counts_to_matrix",
          "normalize_on_x",
          "LinearRegressionMetric.compute",
          "LinearRegressionMetric.plots"
        ]
      },
      {
        "path": "sdnist/metrics/propensity.py",
        "sha256": "78890e42d3b5752f3ec6c53f04b4ccc032aad4e591df28f3c28a375959c16c16",
        "bytes": 3759,
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/sdnist/metrics/propensity.py",
        "symbols": [
          "PropensityMSE.pmse"
        ]
      },
      {
        "path": "sdnist/metrics/pca.py",
        "sha256": "3bd4535987dde781982121b94e22382d72d969ed7cb6e1cc39224956d8d88c83",
        "bytes": 9520,
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/sdnist/metrics/pca.py",
        "symbols": [
          "PCAMetric.compute_pca",
          "PCAMetric.plot",
          "min_max_scaling"
        ]
      },
      {
        "path": "sdnist/metrics/inconsistency.py",
        "sha256": "8a4b3f30c0d3d253928e32885b0c6a886ebe5b5fbb7f6c99542879cc12d034f0",
        "bytes": 18220,
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/sdnist/metrics/inconsistency.py",
        "symbols": [
          "ic_types",
          "Inconsistencies.compute"
        ]
      },
      {
        "path": "sdnist/metrics/apparent_match_dist.py",
        "sha256": "5038571c51699483d3e4cf82453f0e0ecf44fe84022c4b7586aec25ae664deb6",
        "bytes": 2218,
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/sdnist/metrics/apparent_match_dist.py",
        "symbols": [
          "cellchange",
          "match"
        ]
      },
      {
        "path": "sdnist/metrics/disco.py",
        "sha256": "d8616eea5511f51d8f9ff4e8c2937d9476652a7d020dc7a28ec7aa2e3badc885",
        "bytes": 18769,
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/sdnist/metrics/disco.py",
        "symbols": [
          "compute_quasi_identifiers",
          "KDiscoEvaluator.compute_disco",
          "KDiscoEvaluator.compute_dio",
          "KDiscoEvaluator.compute_k_disco",
          "KDiscoEvaluator.average_disco",
          "KDiscoEvaluator.compute_disco_dio_qid_avg"
        ]
      },
      {
        "path": "sdnist/metrics/kmarg_old.py",
        "sha256": "28f3b8f910b5084e1bed7ddd609c1ef25d96a15f91bd43dda8e12c6ced4ab2ae",
        "bytes": 11971,
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/sdnist/metrics/kmarg_old.py",
        "symbols": [
          "KMarginalScore",
          "CensusKMarginalScore",
          "TaxiKMarginalScore",
          "CensusLongitudinalKMarginalScore"
        ]
      },
      {
        "path": "sdnist/metrics/hoc.py",
        "sha256": "cf51dcaae7c1b49082ef80f261b3a72f24c1fe9f9504911e62c5c98bd071ac3d",
        "bytes": 3518,
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/sdnist/metrics/hoc.py",
        "symbols": [
          "TaxiHigherOrderConjunction.compute_score"
        ]
      },
      {
        "path": "sdnist/metrics/graph_edge_map.py",
        "sha256": "337c3d7f50dd2e100dc0b5bb40188328f00dbd742664bdd2ba474ce10fe26905",
        "bytes": 276,
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/sdnist/metrics/graph_edge_map.py",
        "symbols": [
          "TaxiGraphEdgeMapScore"
        ]
      },
      {
        "path": "sdnist/report/plots/correlation.py",
        "sha256": "6f894c837c57f97659d22753e8cc1b94c41aad217d2265535167a12e72932d58",
        "bytes": 3558,
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/sdnist/report/plots/correlation.py",
        "symbols": [
          "correlations",
          "correlation_difference",
          "save_correlation_difference_plot"
        ]
      },
      {
        "path": "sdnist/report/plots/pearson_correlation.py",
        "sha256": "5deaebc97bef3c4a6aed7530f8db11a024cf8b0fa72366fc37e37ea24867caa1",
        "bytes": 1832,
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/sdnist/report/plots/pearson_correlation.py",
        "symbols": [
          "PearsonCorrelationPlot.save"
        ]
      },
      {
        "path": "sdnist/report/plots/apparent_match_dist.py",
        "sha256": "04fea8aa5ea4ef320fe0434c70aeef82c770448aaf7e39e1231d516a0ef6e83b",
        "bytes": 3138,
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/sdnist/report/plots/apparent_match_dist.py",
        "symbols": [
          "ApparentMatchDistributionPlot.save",
          "plot_apparent_match_dist"
        ]
      },
      {
        "path": "sdnist/report/score/utility/interfaces/linear_regression.py",
        "sha256": "b3a22c7c7a4add91e9dac81ad8d9a12d149809b9e8016f3404efba0b8590d7ba",
        "bytes": 7136,
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/sdnist/report/score/utility/interfaces/linear_regression.py",
        "symbols": [
          "LinearRegressionReport._create",
          "LinearRegressionReport.can_compute"
        ]
      },
      {
        "path": "sdnist/report/score/utility/interfaces/propensity.py",
        "sha256": "2a6936e8a5d28f2d6d9bfde7343941dcd150fee914bdd2d0f09d63f7010b59d5",
        "bytes": 2398,
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/sdnist/report/score/utility/interfaces/propensity.py",
        "symbols": [
          "PropensityMSEReport.compute",
          "PropensityMSEReport.add_to_ui"
        ]
      },
      {
        "path": "sdnist/report/score/utility/interfaces/pca.py",
        "sha256": "b2e462b879488e6094339aa05641d7e6f6758f50189d777517782f1d8d99ea7b",
        "bytes": 7720,
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/sdnist/report/score/utility/interfaces/pca.py",
        "symbols": [
          "PCAReport._create"
        ]
      },
      {
        "path": "sdnist/report/score/utility/interfaces/univariates.py",
        "sha256": "f87676f9c0793a8a73fce328ed87fbe8cdd82a66f5362569a2b35c2930a4a64a",
        "bytes": 5501,
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/sdnist/report/score/utility/interfaces/univariates.py",
        "symbols": [
          "UnivariatesReport.__init__",
          "UnivariatesReport.add_to_ui"
        ]
      },
      {
        "path": "sdnist/report/score/utility/interfaces/inconsistency.py",
        "sha256": "707bd08fe84ea5a1ede9dc108f4a091419d55fca69672fae20c7dd212033676a",
        "bytes": 5961,
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/sdnist/report/score/utility/interfaces/inconsistency.py",
        "symbols": [
          "InconsistenciesReport._create"
        ]
      },
      {
        "path": "sdnist/report/score/utility/interfaces/kmarginal/__init__.py",
        "sha256": "5d2f2bfedec9562e59d6a3e517e459687788d1c828e324770a1ece95ad947b20",
        "bytes": 13745,
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/sdnist/report/score/utility/interfaces/kmarginal/__init__.py",
        "symbols": [
          "KMarginalReport.compute",
          "KMarginalReport.add_to_ui",
          "KMarginalReport.add_report_data",
          "KMarginalReport.compute_kmarginal_breakdown"
        ]
      },
      {
        "path": "sdnist/report/score/utility/interfaces/kmarginal/subsample_score.py",
        "sha256": "cfd4dcfd23948220259fbf08d1ee1e543543deb2d85fc65bdd9c07943ca22e6e",
        "bytes": 1831,
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/sdnist/report/score/utility/interfaces/kmarginal/subsample_score.py",
        "symbols": [
          "create_subsample",
          "kmarginal_subsamples",
          "kmarginal_stable_feature_subsamples"
        ]
      },
      {
        "path": "sdnist/report/score/utility/interfaces/kmarginal/stable_feature_scores.py",
        "sha256": "8b32794acf8e43458866d5726424ff920bd239713bb5411f4570cee027ba58e1",
        "bytes": 3210,
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/sdnist/report/score/utility/interfaces/kmarginal/stable_feature_scores.py",
        "symbols": [
          "best_worst_performing"
        ]
      },
      {
        "path": "sdnist/report/score/utility/interfaces/kmarginal/detailed_breakdown.py",
        "sha256": "7692ff1b745b1b49aec24787dd654442b3b0db6e5d5ab0e6836a6b9546773ab8",
        "bytes": 4215,
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/sdnist/report/score/utility/interfaces/kmarginal/detailed_breakdown.py",
        "symbols": [
          "worst_kmarginal_score_breakdown"
        ]
      }
    ],
    "profiles": [
      {
        "profile": "ACSDataExcerpts",
        "config_path": "BenchmarkData/ACSDataExcerpts/config.json",
        "sha256": "d620033cf2b37530a9d5578de249c993fb2a6313fd60b494941e78d377ae4710",
        "config": {
          "drop_features": [],
          "k_marginal": {
            "ignore_features": [],
            "stable_feature_1": "PUMA"
          },
          "pca": {
            "log_scale_continuous_features": false
          },
          "bins": {},
          "correlation_features": [
            "PUMA",
            "SEX",
            "AGEP",
            "MSP",
            "HISP",
            "RAC1P",
            "NOC",
            "NPF",
            "HOUSING_TYPE",
            "OWN_RENT",
            "EDU",
            "INDP_CAT",
            "PINCP_DECILE",
            "DVET",
            "DEAR",
            "DPHY",
            "DEYE",
            "DREM",
            "DENSITY"
          ]
        },
        "static_settings": {
          "stable_feature_settings": [
            "PUMA"
          ],
          "actual_primary_order": "set_intersection_order_not_guaranteed",
          "pca_log_scale_continuous": false,
          "bin_data_default_bins": 20,
          "marginal_seed": 0,
          "marginal_large_features_permutations": 200,
          "subsample_random_state": null,
          "propensity_tree_max_depth": 6,
          "propensity_tree_random_state": null,
          "kdisco_stable_identifiers": [
            "RAC1P",
            "SEX"
          ],
          "kdisco_k": 2
        },
        "active": [
          "kmarginal.global",
          "kmarginal.group_if_stable_available",
          "kmarginal.subsample_baselines",
          "univariate",
          "propensity_pmse",
          "pca_visualization",
          "uem",
          "pearson_and_kendall_if_corr_feature_count>1",
          "linear_regression_if_columns_and_actual_demographic_gate",
          "inconsistencies",
          "worst_kmarginal_breakdown_if_group_scores",
          "apparent_match_if_nonempty_QID",
          "kdisco_if_both_stable_QIDs"
        ],
        "skipped": []
      },
      {
        "profile": "SBODataExcerpts",
        "config_path": "BenchmarkData/SBODataExcerpts/config.json",
        "sha256": "e75e362bbc89bb6eb6080fd7ac7281d7f2be57f4753f4f58b99de2b2f7a08f4a",
        "config": {
          "drop_features": [],
          "k_marginal": {
            "ignore_features": [],
            "stable_feature_1": "SECTOR",
            "stable_feature_2": "FIPST"
          },
          "pca": {
            "log_scale_continuous_features": true
          },
          "bins": {},
          "correlation_features": []
        },
        "static_settings": {
          "stable_feature_settings": [
            "SECTOR",
            "FIPST"
          ],
          "actual_primary_order": "set_intersection_order_not_guaranteed",
          "pca_log_scale_continuous": true,
          "bin_data_default_bins": 20,
          "marginal_seed": 0,
          "marginal_large_features_permutations": 200,
          "subsample_random_state": null,
          "propensity_tree_max_depth": 6,
          "propensity_tree_random_state": null,
          "kdisco_stable_identifiers": null,
          "kdisco_k": null
        },
        "active": [
          "kmarginal.global",
          "kmarginal.group_if_stable_available",
          "kmarginal.subsample_baselines",
          "univariate",
          "propensity_pmse",
          "pca_visualization",
          "uem"
        ],
        "skipped": [
          "pearson",
          "kendall",
          "linear_regression",
          "inconsistencies",
          "worst_kmarginal_breakdown",
          "apparent_match",
          "kdisco"
        ]
      }
    ],
    "metrics": [
      {
        "id": "uem",
        "classification": "record_reproduction",
        "file": "sdnist/metrics/unique_exact_matches.py",
        "file_sha256": "51f2db16824510ab8f129e26f0cfd80e9646ad66c6226732ed52ded776238202",
        "symbols": [
          "unique_exact_matches"
        ],
        "inputs": [
          "T:t_target_data",
          "S:t_synthetic_data",
          "all evaluated columns"
        ],
        "formula": "u=#T rows with full tuple multiplicity1; r=#u tuples in deduplicated S; return r,round(100*r/u,2) if u>0 else0,u,round(100*u/n,2)",
        "denominator": [
          "matched percent: u, not n",
          "unique percent: n"
        ],
        "unit": "record count and percent",
        "direction": "lower matched amount describes less exact reproduction; uniqueness has no good direction",
        "target_known": "no target/predictor partition; full-row match",
        "cost_symbolic": "full-column duplicate detection and join; O((n+m)*p) expected structure",
        "limitations": [
          "u=0 returns0 by convention, undefined conditional proportion is not established risk0",
          "n=0 unguarded",
          "pandas duplicate/join NA semantics",
          "counts not MIA/AIA labels"
        ],
        "active_report_path": true,
        "reported": true,
        "release_MIA": "not_established",
        "release_AIA": "not_established",
        "formal_DP": "not_established"
      },
      {
        "id": "kmarginal.global",
        "classification": "fidelity",
        "file": "sdnist/metrics/kmarginal.py",
        "file_sha256": "299906d590f647902de6d6f3c31548750c797b260493f6bc678f82f315771321",
        "symbols": [
          "KMarginal._compute_score",
          "KMarginal._compute_score_grouped"
        ],
        "inputs": [
          "T:d_target_data",
          "S:d_synthetic_data",
          "optional one stable group column"
        ],
        "formula": "P_T=count/n,P_S=count/m; L_a=sum_cells|P_T-P_S|; score=500*(2-mean_a L_a); grouped includes group in each joint marginal",
        "denominator": [
          "n and m for whole-table joint densities",
          "q marginal pairs"
        ],
        "unit": "score points nominal0..1000",
        "direction": "higher",
        "target_known": "no prediction target; all evaluated marginal columns",
        "cost_symbolic": "q groupby passes/support unions per table; q=all pairs for<30 nongroup columns else200",
        "limitations": [
          "singleton column paired with itself",
          ">=30 choice defaults replace=True; repeated pairs/columns",
          "q=0/empty/missing keys not generally guarded",
          "report int truncation"
        ],
        "active_report_path": true,
        "reported": true,
        "release_MIA": "not_established",
        "release_AIA": "not_established",
        "formal_DP": "not_established"
      },
      {
        "id": "kmarginal.group",
        "classification": "fidelity",
        "file": "sdnist/metrics/kmarginal.py",
        "file_sha256": "299906d590f647902de6d6f3c31548750c797b260493f6bc678f82f315771321",
        "symbols": [
          "KMarginal._compute_score_grouped"
        ],
        "inputs": [
          "T:d_target_data",
          "S:d_synthetic_data",
          "one stable g"
        ],
        "formula": "w_g=n_g/n; d_ag=sum_cells_in_g|P_T-P_S|; score_g=1000*(1-mean_a min(w_g,d_ag)/w_g)",
        "denominator": [
          "whole-table n,m",
          "target group mass n_g/n",
          "q pairs"
        ],
        "unit": "score points nominal0..1000 on supported target groups",
        "direction": "higher",
        "target_known": "group membership is reporting stratum, no target y",
        "cost_symbolic": "same q joint groupby passes and per-group support",
        "limitations": [
          "not independently normalized T/S within-group distributions",
          "S-only groups index alignment/NaN possible",
          "stable order loses original config order through set intersection",
          "global is not mean(group score)"
        ],
        "active_report_path": true,
        "reported": true,
        "release_MIA": "not_established",
        "release_AIA": "not_established",
        "formal_DP": "not_established"
      },
      {
        "id": "kmarginal.subsample_baselines",
        "classification": "fidelity",
        "file": "sdnist/report/score/utility/interfaces/kmarginal/subsample_score.py",
        "file_sha256": "cfd4dcfd23948220259fbf08d1ee1e543543deb2d85fc65bdd9c07943ca22e6e",
        "symbols": [
          "create_subsample",
          "kmarginal_subsamples",
          "kmarginal_stable_feature_subsamples"
        ],
        "inputs": [
          "T:d_target_data only",
          "same stable g settings"
        ],
        "formula": "KMarginal(T,T.sample(frac=f)) for f=.01,.05,.1,.2,...,.9; stable baseline mean of5 f=.4 runs; nearest int global score fraction is descriptive",
        "denominator": [
          "per-subsample counts",
          "5 baseline replicates for stable scores"
        ],
        "unit": "score points, displayed equivalent percent",
        "direction": "higher score; closest fraction has no statistical guarantee",
        "target_known": "no target y; sample reuse is not holdout predictive test",
        "cost_symbolic": "11+5 KMarginal calls per relevant stable profile",
        "limitations": [
          "sample random_state unspecified",
          "nearest score tie selects first ascending fraction",
          "JSON sub_sampling_percent_equivalent multiplied by100 twice",
          "not confidence interval or hypothesis test"
        ],
        "active_report_path": true,
        "reported": true,
        "release_MIA": "not_established",
        "release_AIA": "not_established",
        "formal_DP": "not_established"
      },
      {
        "id": "univariate",
        "classification": "fidelity",
        "file": "sdnist/metrics/univariate.py",
        "file_sha256": "24c4ecab42fffc5c73a30eadc4a3451611d457ff7f0a83bb7f14af2deb6bad7a",
        "symbols": [
          "l1",
          "divergence",
          "UnivariatePlots.save_distribution_plot"
        ],
        "inputs": [
          "T:d_target_data",
          "S:d_synthetic_data",
          "schema common columns excluding YEAR for CENSUS"
        ],
        "formula": "D_f=sum_v|count_T(v)/max_v count_T - count_S(v)/max_v count_S|; zero-max vector maps to zeros",
        "denominator": [
          "each table own maximum bin count, not n/m",
          "no division by support cardinality"
        ],
        "unit": "dimensionless sum over support bins",
        "direction": "lower",
        "target_known": "one observed feature at a time; no target/predictors",
        "cost_symbolic": "O((n+m)*p) count scans +support sorting/plots",
        "limitations": [
          "not probability L1/TV",
          "empty vector max failure",
          "INDP diagram set.update result discarded, may omit S-only sectors/codes",
          "largest count exclusion affects plot only; raw count CSV and divergence separate",
          "display default24 is report display setting"
        ],
        "active_report_path": true,
        "reported": true,
        "release_MIA": "not_established",
        "release_AIA": "not_established",
        "formal_DP": "not_established"
      },
      {
        "id": "pearson_difference",
        "classification": "fidelity",
        "file": "sdnist/metrics/pearson_correlation.py",
        "file_sha256": "a1bed7b365a6571a2337e96fd4d7a72e99b04dcf8635bfe1a68529f9fe985eec",
        "symbols": [
          "PearsonCorrelationDifference.pair_wise_correlations",
          "PearsonCorrelationDifference.pair_wise_difference"
        ],
        "inputs": [
          "T/S:t_* selected corr_features",
          "worst-group breakdown uses d_* subsets"
        ],
        "formula": "signed r_S-r_T; r=scipy.stats.pearsonr; diagonal/constant pairs set0; plot abs difference",
        "denominator": [
          "sqrt(centered sumsq X * centered sumsq Y) inside Pearson",
          "no aggregate scalar denominator"
        ],
        "unit": "dimensionless coefficient difference",
        "direction": "smaller absolute difference",
        "target_known": "feature-pair dependence; no target y or learner",
        "cost_symbolic": "O(p_corr^2*(n+m)) pair scans",
        "limitations": [
          "constant fallback0 indistinguishable from true zero correlation",
          "empty x[0] failure",
          "NaN/short samples backend-dependent",
          "category-code numeric correlation may lack substantive meaning",
          "plot color cap.15 hides larger magnitudes; signed CSV retained"
        ],
        "active_report_path": true,
        "reported": true,
        "release_MIA": "not_established",
        "release_AIA": "not_established",
        "formal_DP": "not_established"
      },
      {
        "id": "kendall_difference",
        "classification": "fidelity",
        "file": "sdnist/report/plots/correlation.py",
        "file_sha256": "6f894c837c57f97659d22753e8cc1b94c41aad217d2265535167a12e72932d58",
        "symbols": [
          "correlations",
          "correlation_difference"
        ],
        "inputs": "T/S:t_* selected corr_features",
        "formula": "signed tau_S-tau_T using pandas.corr(method=kendall); diagonal/constant pairs set0; plot abs",
        "denominator": [
          "tau backend normalization/ties delegated pandas2.2/scipy1.13.1, no scalar aggregation"
        ],
        "unit": "dimensionless coefficient difference",
        "direction": "smaller absolute difference",
        "target_known": "feature-pair dependence; no target/predictor split",
        "cost_symbolic": "p_corr^2 Kendall backend calls",
        "limitations": [
          "backend binaries/source not acquired; no paper-fidelity certification",
          "empty x[0] failure",
          "ties/missing follow backend, no wrapper-specific resolution",
          "plot cap.15, CSV signed"
        ],
        "active_report_path": true,
        "reported": true,
        "release_MIA": "not_established",
        "release_AIA": "not_established",
        "formal_DP": "not_established"
      },
      {
        "id": "linear_regression_density",
        "classification": "fidelity",
        "file": "sdnist/metrics/regression.py",
        "file_sha256": "82bda437b4ff6ccb59dac680b2bdfcac39cea2dfc37c2eb00546d9eb961bc188",
        "symbols": [
          "LinearRegressionMetric.compute",
          "LinearRegressionMetric.plots",
          "normalize_on_x",
          "convert_counts_to_matrix"
        ],
        "inputs": [
          "T:dataset.target_data subset numeric via to_num",
          "S:c_synthetic_data same selected columns",
          "all and8 RAC1P/SEX subgroups"
        ],
        "formula": "separate scipy.linregress(EDU,PINCP_DECILE) slope/intercept round2; X-row count grid normalized if row_sum>=20 else0; density diff=T-S",
        "denominator": [
          "within-X row count if>=20; otherwise zero grid row",
          "no holdout loss denominator"
        ],
        "unit": "slope y-code/x-code; intercept y-code; density fraction difference",
        "direction": "coefficient and grid proximity descriptive; no aggregate score",
        "target_known": "y=PINCP_DECILE;X=EDU;RAC1P,SEX select groups",
        "cost_symbolic": "per-profile scans, one-dimensional fit, Cartesian grid+plots",
        "limitations": [
          "no R2/RMSE/coefficient distance metric or TSTR evaluation",
          "too-small/constant-X fit returns initial0/0",
          "UI adult>15 not explicit AGEP filter",
          "all key mismatch makes demographics requirement apply to all",
          "matrix compares positions not supplied code values",
          "all selected-column N rows removed",
          "empty subgroup percentages unguarded"
        ],
        "active_report_path": true,
        "reported": true,
        "release_MIA": "not_established",
        "release_AIA": "not_established",
        "formal_DP": "not_established"
      },
      {
        "id": "propensity_pmse",
        "classification": "fidelity",
        "file": "sdnist/metrics/propensity.py",
        "file_sha256": "78890e42d3b5752f3ec6c53f04b4ccc032aad4e591df28f3c28a375959c16c16",
        "symbols": [
          "PropensityMSE.pmse"
        ],
        "inputs": [
          "T/S:t_* all evaluated features"
        ],
        "formula": "CART(max_depth6,random_state=None) fits concatenated T0/S1; predicts same rows; c=m/(n+m); pMSE=sum_i(p_i-c)^2/(n+m)",
        "denominator": [
          "N=n+m"
        ],
        "unit": "dimensionless squared probability deviation",
        "direction": "lower dataset distinguishability",
        "target_known": "target=dataset-origin indicator; predictors all evaluated features; no hidden subject membership task",
        "cost_symbolic": "tree fit depth6 + O(N*depth) predict; matrixO(Np)",
        "limitations": [
          "in-sample, no independent test",
          "split ties/randomness backend and random_state unspecified",
          "single-origin class may lack class1 proba column",
          "no pMSE ratio normalization",
          "histogram rounds p2 then floor100; p1 tobin99; UI rounds score3"
        ],
        "active_report_path": true,
        "reported": true,
        "release_MIA": "not_established",
        "release_AIA": "not_established",
        "formal_DP": "not_established"
      },
      {
        "id": "propensity_ks_internal",
        "classification": "fidelity",
        "file": "sdnist/metrics/propensity.py",
        "file_sha256": "78890e42d3b5752f3ec6c53f04b4ccc032aad4e591df28f3c28a375959c16c16",
        "symbols": [
          "PropensityMSE.pmse"
        ],
        "inputs": [
          "raw in-sample CART p_i from T vs S"
        ],
        "formula": "ks_2samp(p_T,p_S), stores result in ks_score",
        "denominator": [
          "two empirical-CDF sample counts; SciPy backend exact/asymptotic rules"
        ],
        "unit": "KS statistic plus p-value in internal object only",
        "direction": "lower statistic indicates closer propensity distributions; p-value not a utility score",
        "target_known": "same origin classifier as pMSE",
        "cost_symbolic": "SciPy two-sample KS backend call",
        "limitations": [
          "not serialized by report_data or PropensityMSEReport",
          "backend closure not acquired",
          "not calibrated release MIA/AIA test"
        ],
        "active_report_path": true,
        "reported": false,
        "release_MIA": "not_established",
        "release_AIA": "not_established",
        "formal_DP": "not_established"
      },
      {
        "id": "pca_visualization",
        "classification": "fidelity",
        "file": "sdnist/metrics/pca.py",
        "file_sha256": "3bd4535987dde781982121b94e22382d72d969ed7cb6e1cc39224956d8d88c83",
        "symbols": [
          "PCAMetric.compute_pca",
          "PCAMetric.plot",
          "min_max_scaling"
        ],
        "inputs": [
          "ACS:c_* through transform_old",
          "SBO:t_*",
          "config signed log continuous false/true"
        ],
        "formula": "optional sign(x)*log1p(abs(x)); StandardScaler fitT; PCA k=min(5,p) fitT; S=scaled_S*components_T.T; display both on target min/max per component",
        "denominator": [
          "target standard deviations",
          "target component max-min for display"
        ],
        "unit": "loadings and plots; no scalar score",
        "direction": "no scalar good direction; compare visual shape",
        "target_known": "all features enter unsupervised axes; no target label",
        "cost_symbolic": "PCA/SVD backend + O(mp*k) projection + k^2*N plotting",
        "limitations": [
          "n<k error",
          "zero component display range unguarded",
          "S outside target display range can be cropped",
          "PCA sign/tied eigenbasis backend-dependent",
          "ACS old null sentinels domain-specific",
          "loading contribution top5 rounded2 before sorting"
        ],
        "active_report_path": true,
        "reported": true,
        "release_MIA": "not_established",
        "release_AIA": "not_established",
        "formal_DP": "not_established"
      },
      {
        "id": "inconsistencies",
        "classification": "fidelity",
        "file": "sdnist/metrics/inconsistency.py",
        "file_sha256": "8a4b3f30c0d3d253928e32885b0c6a886ebe5b5fbb7f6c99542879cc12d034f0",
        "symbols": [
          "ic_types",
          "Inconsistencies.compute"
        ],
        "inputs": [
          "S:c_synthetic_data only"
        ],
        "formula": "26 named ACS rules; report individual violation lists/counts/example first row; per age/work/housing union count and round(100*union/m,1)",
        "denominator": [
          "m synthetic rows for each category union"
        ],
        "unit": "row count and percent",
        "direction": "lower for these specific rule checks",
        "target_known": "no learned target; cross-column domain rules",
        "cost_symbolic": "O(m*26) condition scans +example writes",
        "limitations": [
          "absent feature predicates skipped",
          "empty m division unguarded",
          "adult threshold code>15 vs description>14",
          "income code>3000000 vs text300K",
          "DECILE failure appended to POVPIP list",
          "invalid_INDP has no implementation; INDP_CAT null-agreement only",
          "RENT_OWN vs OWN_RENT inconsistency",
          "per-rule lists can repeat row but category union deduplicates"
        ],
        "active_report_path": true,
        "reported": true,
        "release_MIA": "not_established",
        "release_AIA": "not_established",
        "formal_DP": "not_established"
      },
      {
        "id": "apparent_match_distribution",
        "classification": "record_reproduction",
        "file": "sdnist/metrics/apparent_match_dist.py",
        "file_sha256": "5038571c51699483d3e4cf82453f0e0ecf44fe84022c4b7586aec25ae664deb6",
        "symbols": [
          "cellchange",
          "match"
        ],
        "inputs": [
          "T/S:c_*",
          "QID=available ACS list SEX,MSP,RAC1P,OWN_RENT,EDU,PUMA,INDP_CAT,HISP"
        ],
        "formula": "unique-QID rows in each table only; inner join Q; each pair similarity=100*matching nonQ/nonexcluded common columns / number of those columns; UI matched count/n_T",
        "denominator": [
          "|nonQ common columns| for each pair similarity",
          "n_T for overall matched record percent"
        ],
        "unit": "matched row count and percentage distribution",
        "direction": "greater match/similarity describes more reproduction, not verified person linkage",
        "target_known": "QID known; all remaining common features compared, no single y",
        "cost_symbolic": "duplicate detection and join + r*|A| comparisons",
        "limitations": [
          "QID ties excluded entirely",
          "|A|=0, n_T=0 unguarded",
          "empty match plot uses offscreen dummy200",
          "SBO skipped even if QID columns present"
        ],
        "active_report_path": true,
        "reported": true,
        "release_MIA": "not_established",
        "release_AIA": "not_established",
        "formal_DP": "not_established"
      },
      {
        "id": "kdisco",
        "classification": "attribute_disclosure_proxy",
        "file": "sdnist/metrics/disco.py",
        "file_sha256": "d8616eea5511f51d8f9ff4e8c2937d9476652a7d020dc7a28ec7aa2e3badc885",
        "symbols": [
          "KDiscoEvaluator.compute_disco",
          "KDiscoEvaluator.compute_k_disco",
          "KDiscoEvaluator.average_disco"
        ],
        "inputs": "T/S:d_* copies;ACS only;stable[RAC1P,SEX];k2",
        "formula": "for each y and 2 additional nonstable non-y QIDs, S Q-group with nunique(y)=1 produces value; count T rows with matching Q and that y; divide by ALL T rows; average all target*Q combinations equally",
        "denominator": [
          "n_T, not matched T row count",
          "total target-Q result count for global average"
        ],
        "unit": "fraction0..1; result CSV round4",
        "direction": "lower disclosure proxy under this Q/value rule",
        "target_known": "y each nonstable column;known Q=RAC1P,SEX plus2 other non-y nonstable columns",
        "cost_symbolic": "p0*C(p0-1,2) group scans, QID string cache grows combinatorially",
        "limitations": [
          "n_T0 convention0 does not define real risk",
          "string join QID collisions unguarded",
          "nunique excludes NaN but unique()[0] may pick NaN",
          "no nonempty combinations -> average raises",
          "source declares slight adjustments to paper, primary paper comparison unperformed"
        ],
        "active_report_path": true,
        "reported": true,
        "release_MIA": "not_established",
        "release_AIA": "not_established",
        "formal_DP": "not_established"
      },
      {
        "id": "dio_and_difference",
        "classification": "attribute_disclosure_proxy",
        "file": "sdnist/metrics/disco.py",
        "file_sha256": "d8616eea5511f51d8f9ff4e8c2937d9476652a7d020dc7a28ec7aa2e3badc885",
        "symbols": [
          "KDiscoEvaluator.compute_dio",
          "KDiscoEvaluator.compute_disco_dio_qid_avg",
          "KDiscoEvaluator.plot_disco_minus_dio_heatmap"
        ],
        "inputs": "same kDiSCO T/S/Q/y settings",
        "formula": "DiO=#T rows in T Q-groups with nunique(y)=1 /n_T; difference=DiSCO-DiO; heatmap(y,q)=mean difference over Q combinations containing q",
        "denominator": [
          "n_T for DiO",
          "number of combinations containing q for each heatmap cell"
        ],
        "unit": "fraction; signed difference nominal[-1,1]",
        "direction": "DiO intrinsic conditional determinism, no automatic good direction; smaller difference means lower excess proxy",
        "target_known": "same target y; heatmap q axes nonstable only",
        "cost_symbolic": "same group computations + result grouping/plots",
        "limitations": [
          "n0 returns0 convention",
          "empty selected combination division unguarded",
          "heatmap fills structural NaN0 for display, not measured0",
          "plot bounds±.7 only; CSV signed round4"
        ],
        "active_report_path": true,
        "reported": true,
        "release_MIA": "not_established",
        "release_AIA": "not_established",
        "formal_DP": "not_established"
      }
    ],
    "data_contract": {
      "unknown_synthetic_columns": "removed from both tables via common known column selection",
      "invalid_synthetic_columns": "validate logs; Dataset subsequently removes log keys from T/S raw and cleaned tables",
      "invalid_target_columns": "target validation log discarded; not symmetrically guaranteed to remove T-only invalid columns",
      "row_removal": "no blanket dropna; validate may remove isna rows if any raw vob value passes safe_isnan expression; LR to_num removes N rows in every selected column",
      "continuous_validation": "numeric-convertibility and allowed null code, not min/max range",
      "categorical_validation": "dictionary code membership with string normalization",
      "integer_cleaning": "deduced integer columns rounded to Int64 except FIPST",
      "transforms": "c=validated; t=dictionary numeric code transform; d=t plus default20 target-percentile continuous bins with S-extrema adjustments",
      "population_weights": "equal rows, no automatic survey weight usage"
    },
    "legacy_nonreport_catalog": [
      {
        "path": "sdnist/metrics/kmarg_old.py",
        "symbols": [
          "KMarginalScore",
          "CensusKMarginalScore",
          "TaxiKMarginalScore",
          "CensusLongitudinalKMarginalScore"
        ],
        "classification": "legacy_challenge_fidelity",
        "status": "not_report_dispatch; top_level_sdnist.score_and_challenge_refs_remain",
        "difference": "independent within-group normalization and optional bias penalty; not current joint-mass group clipping",
        "full_setting_connection_audit": "not_performed"
      },
      {
        "path": "sdnist/metrics/hoc.py",
        "symbols": [
          "TaxiHigherOrderConjunction"
        ],
        "classification": "legacy_challenge_fidelity",
        "status": "not_report_dispatch; top_level_taxi_score_ref_remains",
        "formula": "50 random archetypes in99dim taxi shift+pickup count vectors; threshold per dimension uniform integer5..50; (1-mean abs(private_similar/n_private - synthetic_similar/n_synthetic))*1000",
        "full_setting_connection_audit": "not_performed"
      },
      {
        "path": "sdnist/metrics/graph_edge_map.py",
        "symbols": [
          "TaxiGraphEdgeMapScore"
        ],
        "classification": "legacy_challenge_fidelity",
        "status": "not_report_dispatch; top_level_taxi_score_ref_remains",
        "settings": "old KMarginalScore subclass pickup_community_area/dropoff_community_area,N_PERMUTATIONS1",
        "full_setting_connection_audit": "not_performed"
      }
    ],
    "material_discrepancies": [
      "README intro ACS-only but SBO CLI/profile exists",
      "SBO primary stable order nondeterministic set intersection",
      "UEM denominator is unique T rows and zero-unique convention not risk0",
      "univariate normalization is max count not probability mass",
      "grouped KMarginal is target joint-mass clipping, not per-table conditional normalization",
      "subsample JSON percent multiplied100 twice",
      "regression has no R2/RMSE/coefficient-distance report; adult filter not explicit; all-group demographic gate typo; positional grid-code lookup",
      "propensity has no pMSE ratio and computed KS object is not reported",
      "inconsistency labels differ from implemented thresholds/list destinations; incomplete rules",
      "legacy metrics remain callable outside report and must not be conflated"
    ],
    "claim_boundary": "All classifications are measurement intent only. No release MIA/AIA performance, privacy guarantee, DP epsilon/delta, Zoo seal/provenance authentication or clinical validity established. Unexecuted values stay absent, not zero."
  },
  "sdgym_metric_contract": {
    "schema_version": "zoo-v08-sdgym-primary-source-notes-v1",
    "work_id": "V08-W01",
    "scope": "SDGym 0.15.1 公式ソースの静的計量調査。Zoo接続、backend選定、実行許可、数値再現性の承認を与えない。",
    "execution": {
      "third_party_imports": false,
      "metric_or_method_execution": false,
      "tests_or_build_or_install": false,
      "benchmark_dataset_download": false,
      "cloud_job_or_s3_operation": false,
      "note": "公式ソースアーカイブに含まれるdemo素材はアーカイブの一部として取得される。ベンチマーク用S3データ、参加者データ、実データは別途取得していない。"
    },
    "upstream": {
      "sdgym": {
        "tag": "v0.15.1",
        "commit": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "repository": "https://github.com/sdv-dev/SDGym",
        "selected_for": "requested original source"
      },
      "sdmetrics": {
        "tag": "v0.29.0",
        "commit": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "selected_for": "explicit dependency minimum static comparison; not runtime resolution"
      },
      "sdv": {
        "tag": "v1.37.0",
        "commit": "9dcaf43d14f8aee1a30408e02fb1495b7c549401",
        "repository": "https://github.com/sdv-dev/SDV",
        "selected_for": "explicit dependency minimum delegated downloader static comparison; not runtime resolution"
      }
    },
    "dependency_binding": {
      "sdgym_pyproject": "sdmetrics>=0.29.0; sdv>=1.37.0; rdt>=1.18.2 for Python<3.14; rdt>=1.20.0 for Python>=3.14",
      "runtime_backend": null,
      "runtime_status": "unresolved_version_range",
      "transitive_backend": "numpy/scipy/pandas/scikit-learn/torch and optional pomegranate also have ranges, not exact lock. Python 3.11 scikit-learn>=1.1.3, scipy>=1.9.2, torch>=2.0.0, numpy>=1.24.0, pandas>=1.5.0,<3.",
      "closure_condition": "実行する環境の厳密lock、wheel/source bytesとhash、Python/backendを固定して再reviewし、選んだ全settingの静的・必要動的監査を終える。0.29.0を取得しただけで実行backendを0.29.0と記録しない。",
      "origin": "フレームワーク作者の原実装を調査。数学定義の由来として無関係な論文を割り当てない。"
    },
    "invocation": {
      "public_exports": "sdgym.__init__ exports benchmark_single_table, benchmark_multi_table and AWS variants; no public sequential benchmark entry in this version.",
      "single_table_defaults": {
        "compute_quality_score": true,
        "compute_diagnostic_score": true,
        "compute_privacy_score": true,
        "sdmetrics": null,
        "timeout": null,
        "limit_dataset_size": false
      },
      "multi_table_defaults": {
        "compute_quality_score": true,
        "compute_diagnostic_score": true,
        "sdmetrics_argument": "not exposed; passed None",
        "compute_privacy_score": false,
        "timeout": null,
        "limit_dataset_size": false
      },
      "cloud_gcp_private_entry": "_benchmark_single_table_compute_gcp defaults privacy=False, unlike public single-table local/AWS defaults privacy=True; same _compute_scores path. Launcher/config is separate resource scheduling, not a new metric definition.",
      "explicit_metric_dispatch": "_compute_scores sets metrics=metrics or []; only len(metrics)>0 invokes get_metrics. Thus DATA_MODALITY_METRICS fallback is not automatically invoked by benchmark(sdmetrics=None). Explicit named metrics resolve get_subclasses() leaf registry for modality; tuple(name,kwargs) supported; caller can provide metric class objects. Unknown strings raise ValueError.",
      "legacy_constants": {
        "binary_classification": [
          "BinaryDecisionTreeClassifier",
          "BinaryAdaBoostClassifier",
          "BinaryLogisticRegression",
          "BinaryMLPClassifier"
        ],
        "multiclass_classification": [
          "MulticlassDecisionTreeClassifier",
          "MulticlassMLPClassifier"
        ],
        "regression": [
          "LinearRegression",
          "MLPRegressor"
        ],
        "bayesian_likelihood": [
          "BNLogLikelihood"
        ],
        "gaussian_likelihood": [
          {
            "name": "GMLogLikelihood(10)",
            "backend": "GMLogLikelihood",
            "n_components": 10,
            "iterations": 10
          },
          {
            "name": "GMLogLikelihood(30)",
            "backend": "GMLogLikelihood",
            "n_components": 30,
            "iterations": 10
          }
        ],
        "single_table": [
          "CSTest",
          "KSComplement"
        ],
        "multi_table": [
          "CSTest",
          "KSComplement"
        ],
        "sequential": [
          "TSFClassifierEfficacy",
          "LSTMClassifierEfficacy",
          "TSFCDetection",
          "LSTMDetection"
        ]
      },
      "legacy_constant_caveat": "PROBLEM_TYPE_METRICS is not referenced by benchmark in reviewed source. Gaussian constant tuple's second value is WithKWargs object, while get_metrics tuple expects keyword dict and keeps only truthy metric_args; do not treat the constant as a tested callable named setting. SDMetrics0.29.0 has LSTMClassifierEfficacy/LSTMDetection but no TSFClassifierEfficacy or TSFCDetection classes; legacy sequential fallback names therefore are not all available in this comparison backend.",
      "explicit_output": "metric.compute(real_data,synthetic_data,metadata,**kwargs) followed by metric.normalize(raw). _compute_scores retains raw+normalized+error+time internally; _format_output publishes normalized value in named column, not raw metric value. Report scores already use [0,1]; _format_output does not call normalize on reports.",
      "failure": "Explicit per-metric failures become score=None/normalized=None with error internally; _format_output does not propagate each per-metric error column. Diagnostic/quality/DCR exceptions escape to outer _score Error path and can stop later reports. Do not turn missing/error/NaN into zero utility."
    },
    "common_metric_roles": {
      "real_data": "Same data passed to synthesizer training in benchmark _score; not independently held-out by this runner.",
      "synthetic_data": "Single table sampled n_samples=len(real_data); multi table sample scale=1.0. This source does not establish independent evaluation population, membership labels, attacker known columns or sealed prediction/truth order.",
      "target_known_columns": "Distribution/diagnostic/DCR reports have no declared prediction target or attacker-known feature set. Metadata sdtypes/key/relationship restrict participating fields. Explicit ML efficacy takes target directly or metadata target, which overrides explicit target; uses remaining table fields as X. Zoo task schema/rights/sealing must be separately declared.",
      "scope": "Similarity, validity, resource cost and backend efficacy are distinct quantities. No equivalence to official competition utility, membership/attribute-inference success, clinical benefit or formal differential privacy is established.",
      "epsilon": "No formal DP epsilon/delta is produced. get_frequencies pseudo-count1e-6, BN zero likelihood floor1e-8 and numerical tolerances are metric arithmetic, not privacy budgets."
    },
    "aggregation": {
      "backend": "All formulas below are source-specific SDMetrics0.29.0 static comparison.",
      "single_quality": "nanmean of Column Shapes and Column Pair Trends property scores; each property mean excludes NaN details. Column-pair contribution applies strict real |correlation|>0.5 or Cramer'sV>0.3. Entire absent property remains NaN, not zero.",
      "single_diagnostic": "nanmean of Data Validity and Data Structure property scores; supported column detail scores are averaged with pandas mean (NaN excluded).",
      "multi_quality": "nanmean of Column Shapes, Column Pair Trends, Cardinality, Intertable Trends. Per-property detail aggregation uses concatenated detail rows and pandas mean, not equal table weight and not row count weight. Intertable trends inner-joins parent/child on declared keys, then parent-column × child-column pairs; child multiplicity affects empirical joint data.",
      "multi_diagnostic": "nanmean of Data Validity, Data Structure, Relationship Validity; latter averages two metric detail rows per relationship (when computed).",
      "normalization": "BaseMetric finite min/max: (raw-min)/(max-min); min=-inf,max finite: exp(raw-max); min finite,max=inf:1-exp(min-raw); both infinite: logistic(raw). Goal.MINIMIZE then complements. Bounds violation raises ValueError. Do not confuse normalized score with raw statistic or report denominator."
    },
    "metric_contract_catalog": [
      {
        "id": "QualityReport.ColumnShapes.KSComplement",
        "invocation": "default quality: numerical/datetime",
        "source": "sdmetrics/single_column/statistical/kscomplement.py",
        "symbols": [
          "KSComplement.compute"
        ],
        "formula": "1 - sup_x |F_real(x)-F_synthetic(x)| via scipy.stats.ks_2samp statistic",
        "preprocessing": "Both columns drop NaN separately; datetime numeric; values rounded MAX_DECIMALS=sys.float_info.dig-1 (14 on usual binary64).",
        "denominator": "Each empirical CDF uses its own nonmissing column sample count.",
        "unit": "column dimensionless similarity [0,1], larger better",
        "empty": "Version-specific scipy empty behavior: explicit matching ValueError maps NaN; otherwise backend result/error propagates."
      },
      {
        "id": "QualityReport.ColumnShapes.TVComplement",
        "invocation": "default quality: categorical/boolean",
        "source": "sdmetrics/single_column/statistical/tv_complement.py",
        "symbols": [
          "TVComplement.compute",
          "get_frequencies"
        ],
        "formula": "1-0.5*sum_k |p_synthetic(k)-p_real_regularized(k)|",
        "preprocessing": "Both drop NaN; synthetic-only category adds 1e-6 pseudo-count to real Counter before real normalization. Thus not exact unsmoothed TV on the union.",
        "denominator": "Synthetic nonmissing count and regularized real count separately",
        "unit": "column dimensionless similarity [0,1], larger better",
        "empty": "Either nonmissing count0 raises IncomputableMetricError; property records NaN/error."
      },
      {
        "id": "QualityReport.ColumnPairTrends.CorrelationSimilarity",
        "invocation": "default quality: two numerical/datetime columns; same kernel for intertable continuous pair",
        "source": "sdmetrics/column_pairs/statistical/correlation_similarity.py",
        "symbols": [
          "CorrelationSimilarity.compute_breakdown"
        ],
        "formula": "1-|rho_real-rho_synthetic|/2; coefficient='Pearson' default, explicit Spearman optional",
        "preprocessing": "Validate nonconstant columns; drop missing pairs separately; datetime numeric. Report defaults threshold .5, rejects contribution if abs(real rho)<=.5.",
        "denominator": "Correlation per eligible complete-pair empirical sample; property denominator number of non-NaN threshold-contributing column pairs.",
        "unit": "column pair similarity [0,1], larger better",
        "empty": "Constant data raises; NaN/threshold insufficient becomes NaN; no claim that low correlation is perfect agreement."
      },
      {
        "id": "QualityReport.ColumnPairTrends.ContingencySimilarity",
        "invocation": "default quality: two discrete or mixed columns; same kernel across related tables",
        "source": "sdmetrics/column_pairs/statistical/contingency_similarity.py",
        "symbols": [
          "ContingencySimilarity.compute_breakdown",
          "ColumnPairTrends._get_processed_data",
          "ColumnPairTrends._discretize_column"
        ],
        "formula": "1 - 0.5*sum_joint_cells |p_real-p_synthetic|; union cell index, missing retained by groupby(dropna=False).",
        "preprocessing": "Report discretizes numeric/datetime mixed-pair members with np.histogram_bin_edges(default bins10) and digitize independently on real and synthetic; not shared real-fit bins in this report path. At most50000 subsample rows per dataset for contingency when max row count>50000, unseeded pandas sampling. Metric direct continuous_column_names optional follows separate discretize_column path. Report real Cramer's V must>.3; association uses scipy contingency association(method='cramer').",
        "denominator": "Joint counts / own sampled dataset row count; threshold-conditioned eligible pair count for property mean.",
        "unit": "column pair similarity [0,1], larger better",
        "empty": "Invalid inputs raise; too-small real contingency or insufficient association yields NaN."
      },
      {
        "id": "DiagnosticReport.DataValidity.BoundaryAdherence",
        "invocation": "default diagnostic numerical/datetime; sequence index excluded",
        "source": "sdmetrics/single_column/statistical/boundary_adherence.py",
        "symbols": [
          "BoundaryAdherence.compute",
          "DataValidity._generate_details"
        ],
        "formula": "count(synthetic value between real min,max inclusive)/len(synthetic after conditional filtering)",
        "preprocessing": "If ANY real NaN, drops NaN from both. If real has no NaN, synthetic NaN retained in denominator and fails between. Datetime numeric.",
        "denominator": "Conditional synthetic row support, not real rows",
        "unit": "column valid fraction [0,1], larger better",
        "empty": "No explicit empty guard; denominator/backend behavior unresolved dynamically."
      },
      {
        "id": "DiagnosticReport.DataValidity.CategoryAdherence",
        "invocation": "default diagnostic categorical/boolean",
        "source": "sdmetrics/single_column/statistical/category_adherence.py",
        "symbols": [
          "CategoryAdherence.compute_breakdown"
        ],
        "formula": "mean(synthetic.fillna(np.nan).isin(real.fillna(np.nan)))",
        "preprocessing": "Null matching follows pandas isin after fillna; no dropna.",
        "denominator": "All synthetic rows",
        "unit": "column category-valid fraction [0,1], larger better",
        "empty": "Pandas empty mean NaN."
      },
      {
        "id": "DiagnosticReport.DataValidity.KeyUniqueness",
        "invocation": "Declared key without supported statistical sdtype; composite primary key added as a tuple/group. A statistical sdtype on a key maps to corresponding adherence metric due to dict.get precedence.",
        "source": "sdmetrics/single_column/statistical/key_uniqueness.py",
        "symbols": [
          "KeyUniqueness.compute_breakdown",
          "DataValidity._generate_details"
        ],
        "formula": "1-count(synthetic.duplicated() OR row all-null)/len(synthetic)",
        "denominator": "All synthetic key rows, first occurrence of each nonnull key retained",
        "unit": "key-valid fraction [0,1], larger better",
        "empty": "No explicit empty guard; real duplicate/null logs only."
      },
      {
        "id": "DiagnosticReport.DataStructure.TableStructure",
        "invocation": "default diagnostic one detail per table",
        "source": "sdmetrics/single_table/table_structure.py",
        "symbols": [
          "TableStructure.compute_breakdown"
        ],
        "formula": "|set((column,str(dtype)))real intersection synthetic| / |union|",
        "denominator": "Union of name/dtype pairs",
        "unit": "table structure similarity [0,1], larger better",
        "empty": "Both empty column sets give division by0; property catches error to NaN."
      },
      {
        "id": "MultiQuality.Cardinality.CardinalityShapeSimilarity",
        "invocation": "default multi-table quality each declared parent/child relationship",
        "source": "sdmetrics/multi_table/statistical/cardinality_shape_similarity.py",
        "symbols": [
          "CardinalityShapeSimilarity.compute_breakdown",
          "get_cardinality_distribution"
        ],
        "formula": "1 - KS_D(real child-count-per-parent distribution, synthetic child-count-per-parent distribution)",
        "denominator": "Cardinality empirical CDF over own parent keys; relationship detail scores averaged, property contributes equally to other properties",
        "unit": "relationship distribution similarity [0,1], larger better",
        "empty": "No relationships NaN; invalid tables/metadata raise; per-property records errors."
      },
      {
        "id": "MultiDiagnostic.RelationshipValidity.ReferentialIntegrity",
        "invocation": "default multi diagnostic each relationship",
        "source": "sdmetrics/column_pairs/statistical/referential_integrity.py",
        "symbols": [
          "ReferentialIntegrity.compute_breakdown"
        ],
        "formula": "mean(synthetic FK left-join deduplicated synthetic PK has indicator both)",
        "preprocessing": "If single-column real FK contains NaN then synthetic FK dropna; otherwise retained. Real missing parents log only.",
        "denominator": "Synthetic FK rows after conditional null handling",
        "unit": "relationship valid fraction [0,1], larger better",
        "empty": "Empty mean NaN; pandas composite/null merge semantics need backend pin/dynamic check."
      },
      {
        "id": "MultiDiagnostic.RelationshipValidity.CardinalityBoundaryAdherence",
        "invocation": "default multi diagnostic each relationship",
        "source": "sdmetrics/column_pairs/statistical/cardinality_boundary_adherence.py",
        "symbols": [
          "CardinalityBoundaryAdherence.compute_breakdown"
        ],
        "formula": "fraction synthetic parents with child counts between real parent cardinality min,max inclusive; missing child counts filled0",
        "denominator": "Synthetic parent-key-indexed cardinality rows",
        "unit": "relationship valid fraction [0,1], larger better",
        "empty": "No explicit empty denominator guard; composite-key implementation behavior needs static/dynamic followup. Class uses annotated metadata instead of assignments; do not infer normalize metadata works from report compute alone."
      },
      {
        "id": "Privacy_Score.DCRBaselineProtection",
        "invocation": "default single-table local/AWS; optional bool disable",
        "source": "sdmetrics/single_table/privacy/dcr_baseline_protection.py",
        "symbols": [
          "DCRBaselineProtection.compute_breakdown",
          "DCRBaselineProtection._generate_random_data",
          "calculate_dcr"
        ],
        "settings": {
          "num_rows_subsample": "floor(0.60*len(synthetic))",
          "num_iterations": 2,
          "chunk_size": 1000,
          "seed": null
        },
        "formula": "For each iteration min(median_i nearest-distance(synthetic_i,real_i)/median_i nearest-distance(random_i,real_i),1); arithmetic mean across2 iterations. Baseline median0 -> NaN, not protection0 or1.",
        "preprocessing": "Random baseline independently generated per column using real dtype bounds/unique categories and missing ratios. default_rng(None) plus np.random.rand missing mask and unseeded DataFrame.sample; not deterministic. If subsampling requested, real, synthetic, baseline each sampled n rows; validates synthetic length but not real length. Small floor value0 and real smaller than requested can fail.",
        "distance": "Metadata modelable overlapping numerical/datetime/categorical/boolean fields only; mean per-column Gower-like distance: continuous min(absdiff/reference_range,1), zero range uses inequality; categorical mismatch1; both missing0, one missing1; closest record min. Reference range from that iteration real sample. No target or attacker-known split.",
        "denominator": "Distance divides by number of common statistical columns; per-iteration synthetic and random medians; ratio denominator random median; final average denominator2.",
        "unit": "dimensionless nearest-record baseline ratio [0,1], larger is farther relative to random baseline",
        "claim_limit": "Empirical distance comparison using synthesizer training data. It is not a membership attack metric, attribute attack metric, impossibility proof or formal DP guarantee."
      },
      {
        "id": "Optional.NewRowSynthesis",
        "invocation": "Explicit backend name only; not default benchmark report",
        "source": "sdmetrics/single_table/new_row_synthesis.py",
        "symbols": [
          "NewRowSynthesis.compute_breakdown"
        ],
        "settings": {
          "numerical_match_tolerance": 0.01,
          "synthetic_sample_size": null
        },
        "formula": "num_new_rows / len(selected synthetic rows); new means no real row matches every eligible numerical/datetime/categorical/boolean field. Returns num_new_rows and num_matched_rows too.",
        "preprocessing": "Datetime converted numeric; missing synthetic field matches real missing. Numerical match is abs(real-synthetic)<=abs(.01*synthetic), relative to synthetic VALUE, not data range. Zero synthetic value permits only exact numeric zero. Categorical exact. IDs/other sdtypes ignored; columns renamed to remove newline/dot/quote for pandas query. Optional sample is pandas random sample; oversize warns and uses all rows.",
        "denominator": "Selected synthetic row count; each repeated synthetic row counted separately, not distinct synthetic rows, not number of unique/matching real persons. Empty or no eligible fields needs dynamic/source followup.",
        "unit": "novel synthetic-row fraction [0,1], normalized unchanged, larger means fewer matching synthetic rows",
        "claim_limit": "Fidelity/reproduction audit proxy; not row-level query MIA/AIA, membership advantage, impossibility or DP. Full value1 does not establish privacy."
      },
      {
        "id": "Optional.TVComplement",
        "invocation": "Explicit single/multi-table named metric; underlying column version also default quality",
        "source": "sdmetrics/single_table/multi_single_column.py",
        "symbols": [
          "TVComplement",
          "MultiSingleColumnMetric.compute",
          "MultiSingleTableMetric.compute"
        ],
        "formula": "Column TVComplement uses dropna, synthetic-only category adds1e-6 pseudo-count to real Counter and renormalizes real, then1-.5*L1 frequencies. Single-table nanmean over eligible categorical/boolean columns; multi-table wrapper combines underlying table scores.",
        "denominator": "Own nonmissing synthetic count / regularized real count; then available column/table scores",
        "unit": "dimensionless [0,1] marginal similarity, normalized unchanged",
        "claim_limit": "Marginal fidelity; not row inference or formal DP."
      },
      {
        "id": "Optional.CSTest",
        "invocation": "Legacy modality fallback only when get_metrics invoked directly with falsey metrics; explicit name supported",
        "source": "sdmetrics/single_column/statistical/cstest.py",
        "symbols": [
          "CSTest.compute",
          "MultiSingleColumnMetric.compute",
          "MultiSingleTableMetric.compute"
        ],
        "formula": "scipy chisquare(f_obs normalized synthetic frequencies, f_exp normalized real frequencies); returns p-value. One supported category ->1. get_frequencies adds1e-6 real pseudo-count for synthetic-only category.",
        "denominator": "Categorical/boolean column counts normalized separately, then column nanmean; multi-table wrapper aggregates underlying table scores",
        "unit": "p-value, normalized unchanged, larger value indicates less evidence against equality within this construction; not probability distributions are equal",
        "roles": "real vs synthetic marginal distribution, no target/X"
      },
      {
        "id": "Optional.KSComplement",
        "invocation": "Legacy modality fallback only through direct get_metrics; explicit name supported",
        "source": "sdmetrics/single_table/multi_single_column.py",
        "symbols": [
          "KSComplement",
          "MultiSingleColumnMetric.compute",
          "MultiSingleTableMetric.compute"
        ],
        "formula": "Underlying KSComplement per numerical/datetime column, column nanmean then optional multi-table wrapper",
        "denominator": "Eligible non-NaN column/table scores, not record pooled average",
        "unit": "normalized [0,1] similarity",
        "roles": "real vs synthetic marginal distribution, no target/X"
      },
      {
        "id": "Optional.BinaryEfficacy",
        "settings": [
          "BinaryDecisionTreeClassifier: max_depth15,class_weight balanced",
          "BinaryAdaBoostClassifier: backend defaults",
          "BinaryLogisticRegression: solver lbfgs,n_jobs2,class_weight balanced,max_iter50",
          "BinaryMLPClassifier: hidden_layer_sizes(50,),max_iter50"
        ],
        "source": "sdmetrics/single_table/efficacy/binary.py",
        "symbols": [
          "BinaryEfficacyMetric",
          "MLEfficacyMetric.compute",
          "MLEfficacyMetric._fit_predict"
        ],
        "formula": "default sklearn binary F1=2TP/(2TP+FP+FN), normalized unchanged. Explicit scorer or tuple scorers can change meaning and need separate setting review.",
        "roles": "First argument real_data is test; second synthetic_data is train. target removed from each, remaining fields X. Object labels map positive to first test truth.unique()[0] including train mapping, so test labels affect fit-side label coding. Not a sealed target-blind Zoo fit contract.",
        "preprocessing": "Single synthetic train class -> constant prediction; otherwise HyperTransformer fit synthetic train, transform real test; infinities toNone; SimpleImputer/RobustScaler/model pipeline fit train. No separate real baseline ratio here.",
        "denominator": "F1 class confusion count on real test rows",
        "unit": "F1 [0,1], larger better",
        "missing": "Exact sklearn defaults/zero_division/label handling unresolved until backend lock/source review."
      },
      {
        "id": "Optional.MulticlassEfficacy",
        "settings": [
          "MulticlassDecisionTreeClassifier:max_depth30,class_weight balanced",
          "MulticlassMLPClassifier:hidden_layer_sizes(100,),max_iter50"
        ],
        "source": "sdmetrics/single_table/efficacy/multiclass.py",
        "symbols": [
          "f1_macro",
          "MulticlassEfficacyMetric",
          "MLEfficacyMetric.compute"
        ],
        "formula": "sklearn f1_score(...,average='macro')",
        "roles": "Synthetic train, real test, target explicit or metadata overrides; remaining fields X; shared train-fit preprocessing/constant fallback",
        "denominator": "Backend default participating label count for macro of per-label F1; no public fixed universe declared here",
        "unit": "macro F1 [0,1], normalized unchanged",
        "missing": "Exact sklearn labels/zero_division requires locked backend audit; no equivalence to Zoo fixed class universe."
      },
      {
        "id": "Optional.RegressionEfficacy",
        "settings": [
          "LinearRegression:backend defaults",
          "MLPRegressor:hidden_layer_sizes(100,),max_iter50"
        ],
        "source": "sdmetrics/single_table/efficacy/regression.py",
        "symbols": [
          "RegressionEfficacyMetric",
          "MLEfficacyMetric.compute"
        ],
        "formula": "sklearn R2=1-SSE/SST; raw range(-inf,1]; BaseMetric normalized exp(raw-1), not max(0,R2) or MAE/RMSE",
        "roles": "Synthetic train real test; declared target, remaining fields X; shared train-fit pipeline, single train target value constant fallback",
        "denominator": "Real test sum centered squared deviations; backend constant-target/less-than2-row policy unresolved",
        "unit": "dimensionless raw R2 / exponential normalized score, larger better"
      },
      {
        "id": "Optional.BNLogLikelihood",
        "source": "sdmetrics/single_table/bayesian_network.py",
        "symbols": [
          "BNLikelihoodBase._likelihoods",
          "BNLogLikelihood.compute"
        ],
        "settings": {
          "structure": "metadata structure overrides explicit or Chow-Liu learned",
          "zero_probability_floor": 1e-08
        },
        "formula": "mean_synthetic ln p_real_fit(x), zero probabilities replaced1e-8; normalized exp(mean log p)",
        "roles": "Fit BayesianNetwork on real categorical/boolean columns; evaluate synthetic rows. Category coding uses concatenated real+synthetic category universe. No target/X split.",
        "denominator": "Synthetic rows (ordinary mean, NaN propagates)",
        "unit": "raw log probability nat/row, normalized geometric mean probability",
        "missing": "pomegranate/torch optional installation/backend revision not locked; no fields yields all-NaN."
      },
      {
        "id": "Optional.GMLogLikelihood",
        "source": "sdmetrics/single_table/gaussian_mixture.py",
        "symbols": [
          "GMLogLikelihood.compute",
          "GMLogLikelihood._select_gmm"
        ],
        "settings": {
          "backend_defaults": {
            "n_components": [
              1,
              30
            ],
            "covariance_type": "diag",
            "iterations": 3,
            "retries": 3
          },
          "legacy_constant_variants": [
            {
              "n_components": 10,
              "iterations": 10
            },
            {
              "n_components": 30,
              "iterations": 10
            }
          ]
        },
        "formula": "Fit GMM on real numerical fields; gmm.score(synthetic) mean log density per synthetic row, then mean successful iteration scores; normalized logistic(raw). Multiple components/covariance candidates choose lowest BIC on real before retries.",
        "preprocessing": "Real missing uses own real column means; synthetic missing uses own synthetic means. Max iterations*retries attempts, stop when iterations successes, partial successes allowed; no successes raises.",
        "denominator": "Synthetic rows within model.score, then count successful GMM fits",
        "unit": "raw log density nat/row (depends on coordinate units), normalized dimensionless logistic; larger better",
        "missing": "Exact sklearn GMM defaults/randomness not pinned; legacy WithKWargs dispatch requires followup."
      },
      {
        "id": "LegacySequential.LSTMClassifierEfficacy",
        "source": "sdmetrics/timeseries/efficacy/base.py",
        "symbols": [
          "TimeSeriesEfficacyMetric._compute_score",
          "ml_scorers.lstm_classifier"
        ],
        "formula": "synthetic-trained accuracy on real held-out entities / real-trained accuracy on same real held-out entities; raw>=0 potentially>1; normalized1-exp(-raw)",
        "roles": "HyperTransformer fit ALL real nonkey/nontarget rows before real train/test split; entity target is first group row; sequence_key and target required, metadata target overrides explicit. Not pure synthetic-only preprocessing.",
        "settings": "train_test_split(default backend fractions, shuffle=True); LSTM hidden32, linear head, Adam lr.01,1024 full training iterations, torch cuda if available else CPU",
        "denominator": "Held-out real entity accuracy, then real-trained accuracy baseline. Baseline0 unguarded.",
        "unit": "raw accuracy ratio; normalized score; documentation mentions ROC-AUC but actual lstm_classifier returns accuracy",
        "missing": "No public sequential benchmark entry; torch/backend/sequence policy needs audit."
      },
      {
        "id": "LegacySequential.LSTMDetection",
        "source": "sdmetrics/timeseries/detection.py",
        "symbols": [
          "TimeSeriesDetectionMetric.compute",
          "ml_scorers.lstm_classifier"
        ],
        "formula": "1 - held-out origin classifier accuracy; raw[0,1], normalized unchanged, not 1-ROC-AUC despite stale class prose",
        "roles": "Real=origin0,synthetic=origin1; HyperTransformer fit real nonkey rows; entity groups converted arrays; shuffled stratified train/test on pooled entities",
        "denominator": "Test entities count",
        "unit": "inverted origin classification accuracy, larger harder to distinguish; random balanced classifier around.5, not1",
        "missing": "No public sequential benchmark; backend split/torch random/GPU unresolved."
      },
      {
        "id": "LegacySequential.TSFClassifierEfficacy",
        "status": "declared_in_sdgym_constant_but_absent_from_sdmetrics_0.29.0_source",
        "formula": null,
        "next_condition": "Select/pin actual runtime backend and verify class source; do not substitute LSTM or another method."
      },
      {
        "id": "LegacySequential.TSFCDetection",
        "status": "declared_in_sdgym_constant_but_absent_from_sdmetrics_0.29.0_source",
        "formula": null,
        "next_condition": "Select/pin actual runtime backend and verify class source; do not substitute LSTM or another method."
      },
      {
        "id": "OperationalCosts",
        "source": "sdgym/benchmark.py",
        "symbols": [
          "_synthesize",
          "_format_output"
        ],
        "formula": "Train_Time elapsed wall seconds; Sample_Time seconds; Evaluate_Time sum report metric_time fields; Dataset_Size_MB get_size_of(data)/1e6; Synthesizer_Size_MB len(cloudpickle.dumps(fitted))/1e6; Peak_Memory_MB tracemalloc peak/1e6",
        "denominator": "Job = dataset × synthesizer; MB is decimal1e6 bytes",
        "unit": "seconds / decimal MB",
        "claim_limit": "tracemalloc excludes much native/GPU memory and is not peak RSS/VRAM. Serialized size depends on exact backend. Unrun here."
      },
      {
        "id": "AdjustedCostsAndQuality",
        "source": "sdgym/benchmark.py",
        "symbols": [
          "_add_adjusted_scores"
        ],
        "formula": "First same-dataset synthesizer name containing UniformSynthesizer is baseline. No error adjusted_time=base_fit+fit+sample; timeout=base_fit+timeout+base_sample; other error=base_fit+fit+sample+base_sample. adjusted_quality=baseline quality when any Error else original quality. Missing baseline times/quality ->None.",
        "denominator": "No division, no utility effect estimate; dataset-specific baseline handling",
        "unit": "seconds / quality score",
        "claim_limit": "Adjusted_Quality_Score may be substituted baseline score; preserve Error and raw Quality_Score. Do not report it as measured candidate quality."
      }
    ],
    "open_optional_catalog": {
      "status": "open_registry_not_finite_sdgym_list",
      "mechanism": "get_metrics accepts current imported backend leaf subclasses or caller-supplied class and kwargs. Thus no finite list covers all permitted custom metrics or all sdmetrics>=0.29.0 versions.",
      "inventory": "backend_class_inventory.json lists static top-level class declarations from downloaded backend files; it is not a runtime get_subclasses resolution and does not certify callable availability, concrete status, dependency import success or fidelity.",
      "unreviewed_optional_settings": "Catalog retains all inventoried classes. Formula/roles/settings of an unselected optional metric remain pending_setting_source_review. Next condition: name exact class, all kwargs, target/columns/data roles, runtime source/lock; read full relevant closure and independently review the proposed connection.",
      "catalog_policy": "新規候補は独立して追加・評価計画化できる。既存方式の成績は候補の追加条件にしない。",
      "public_alias_catalog": "public_alias_catalog.json captures every explicitly exported class alias whose original class is declared in the named module for single_table/multi_table/timeseries. Base/intermediate aliases are tagged; runtime leaf availability remains unverified. Each alias carries family and precise not-selected/pending full-setting review status; optional names are not restricted to legacy constants."
    },
    "schema_and_data": {
      "current_metadata": "Current source consumes SDV metadata V1 (METADATA_SPEC_VERSION='V1'), metadata dict with tables, sdtype/keys/relationships/sequence fields. Single table convert_metadata_to_sdmetrics handles legacy compatibility before scoring. DATASETS.md references older bucket and old API examples; actual implementation is authoritative for this version.",
      "sources": "Public s3://sdv-datasets-public and private s3://sdv-datasets-private; _resolve_dataset lists both, skip_inaccessible=True, and dataset_to_bucket prefers private on duplicate name. List operations are remote and can depend on credentials. No selected dataset identity/content/redistribution license verified here.",
      "public_demo_loading": "_load_sdv_demo_dataset calls SDV download_demo(...,s3_bucket_name=resolved bucket) without output_folder_name. In minimum SDV1.37.0 it downloads data zip + valid V1 metadata into memory each call, returns dataframe/object and saves no local cache by default. Other private path directly calls SDV low-level downloader with SDGym s3_client.",
      "local_additional_cache": "load_dataset/get_dataset_paths default DATASETS_PATH=Path(appdirs.user_data_dir())/'SDGym'/'datasets'/modality. Existing provided dataset directory with metadata*.json and data*.zip is used; then datasets_path/modality/name cache; optional local bucket directory. Else list all remote objects under modality/name prefix and download each into cache. Existing cached directory is accepted by filenames, without source digest/version/ETag authentication or offline-only flag.",
      "read_format": "Local metadata read json; zip CSV via pandas.read_csv(low_memory=False). Multi-table returns dict keyed CSV stem; single/sequential first/one table selected. Actual archive/member content hashes and parser versions must be frozen for any run.",
      "size_controls": "limit_dataset_size defaultFalse; True single table samples min(1000,len(data)) rows with no random_state and keeps mandatory sequence fields + up to10 optional columns. _filter_columns is mandatory+optional[:10], so total can exceed10. Multi uses all mandatory keys plus10 optional and SDV poc.get_random_subset(main table=largest,num_rows=1000), related tables may exceed1000; not an absolute memory/row cap for every table.",
      "dataset_license": "Code license does not establish dataset permissions. SDV get_source/get_readme APIs exist; selected dataset source.txt/README and actual bytes/license/revision must be captured before acquisition/use. No dataset was selected and no dataset license asserted.",
      "primary_and_secondary": "Only official repositories/API/codeload/raw sources acquired; no third-party summary is treated as evidence."
    },
    "download_cache_cost_controls": {
      "offline_use": "For future execution use explicitly reviewed local additional dataset path, sdv_datasets=None, exact frozen local bytes and an externally enforced network boundary; public benchmark has no offline=True/data hash seal. Creating boto client may still attempt credential provider lookup. No such execution performed here.",
      "s3_credentials": "get_s3_client uses explicit credential pair, else default session if found, else UNSIGNED requests. This research does not read credentials or enumerate buckets.",
      "job_cost": "Default single datasets9 × synthesizers3 (GaussianCopula,CTGAN,Uniform); multi datasets7 ×2. Uniform is ensured in synthesizer selection for adjusted scores. _run_jobs map is serial at job level; underlying ML/thread/GPU behavior separate. _run_job np.random.seed() without seed gives no deterministic run seed.",
      "timeout": "Public defaultNone makes _run_job call _score directly, no timeout process enforced. Truthy timeout uses local child process joined then terminated; S3ResultsWriter timeout path uses daemon thread and join(timeout), timeout return does not kill thread. TIMEOUT constant345600 exists but is not public default. Dataset loading occurs before score timeout and is not a whole acquisition budget.",
      "local_output": "output_destination controls artifact persistence, can serialize fitted model and write synthetic CSV/ZIP. Do not assume safe/no sensitive artifacts by default argument alone.",
      "cloud": "AWS entry creates EC2 g4dn.4xlarge and32GiB EBS, S3 temporary cloudpickle job args and outputs, generated script installs unpinned sdgym[all]/s3fs, EXIT termination trap. GCP/launcher modules also exist. None invoked; cloud cost/runtime closure is outside this static survey. Local connection should not invoke cloud entry implicitly.",
      "baseline_record": "All values here describe source controls. No measured runtime/memory/network cost, no quality score, no DCR score, no superiority claim."
    },
    "licenses": {
      "sdgym_0.15.1": "BUSL-1.1 LICENSE. Additional Use Grant permits uses except a Synthetic Data Benchmarking Service as defined in LICENSE. Change license MIT; change date four years from release. Preserve exact license; no claim this release is MIT now.",
      "sdmetrics_0.29.0": "MIT LICENSE (c)2020 MIT Data To AI Lab; preserve copyright and permission notice.",
      "sdv_1.37.0": "BUSL-1.1, exact downloaded LICENSE authoritative; separate from metric backend MIT and dataset-specific rights.",
      "legal_scope": "License inventory of source text, not an individualized legal opinion or dataset rights certification."
    },
    "missing_facts_and_next_conditions": [
      {
        "missing": "Actual runtime dependency versions/wheels/Python/OS/BLAS/torch device",
        "status": "pending_runtime_lock",
        "next": "Choose environment without modifying frozen runs; pin full closure and source-bound review before execution."
      },
      {
        "missing": "Arbitrary optional metric class/custom scorer and exact kwargs",
        "status": "pending_setting_source_review",
        "next": "Keep catalog visible; register exact setting, full implementation closure and hand oracles; independent audit before connection."
      },
      {
        "missing": "Selected benchmark dataset bytes/source/license/cache digest/metadata authorization",
        "status": "pending_dataset_selection_and_provenance",
        "next": "Acquire selected source/README/license and freeze data hashes; no private/public duplicate substitution by dataset name alone."
      },
      {
        "missing": "Tiny/empty/all-missing/composite-key/random backend numerical behavior",
        "status": "pending_source_bound_dynamic_audit",
        "next": "After static setting review, execute approved hand-checkable reference and negative fixtures in frozen environment; no execution authorized by this notes file."
      },
      {
        "missing": "Official Cup scoring, AIA/MIA equivalence, formal DP and clinical endpoint validity",
        "status": "not_established",
        "next": "Declare separate original task/game/inputs/units/guarantee assumptions; external quality/privacy names do not establish these claims."
      }
    ],
    "sources": [
      {
        "path": "sources/SDGym-0.15.1/DATASETS.md",
        "sha256": "1dc34616fbf65931533b3b51a22d9c9ef0a915945de39b2d3e07450f74c79f37",
        "bytes": 4829,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/DATASETS.md",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDGym-0.15.1/LICENSE",
        "sha256": "c18925cb27ffa394f92bdd02cab46d6f40a90c2a7519d5b4e000943acd6e2934",
        "bytes": 4924,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/LICENSE",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDGym-0.15.1/README.md",
        "sha256": "ff81747c94cbfe20be50bcbdb0f308c9d3e2f94198d0a73e5c1b79c8b0dc43b0",
        "bytes": 5710,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/README.md",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDGym-0.15.1/latest_requirements.txt",
        "sha256": "7b8929e85452e9a77571543529bfefee53c3fe79f36497745958cb361dc491dc",
        "bytes": 221,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/latest_requirements.txt",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDGym-0.15.1/pyproject.toml",
        "sha256": "2d48de411bf6a0692aac6e266e130902e75c3541befd65614665ca5858223a17",
        "bytes": 7150,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/pyproject.toml",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDGym-0.15.1/sdgym/__init__.py",
        "sha256": "1a9b707a26051b8edd84e43e0a38d1c2fd428e4c2b65bb8b3010056134609b79",
        "bytes": 1394,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/sdgym/__init__.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDGym-0.15.1/sdgym/_benchmark/__init__.py",
        "sha256": "b8e1dde3f368bd23b76cf718909cc74954c786de43bca2490c41991441345b38",
        "bytes": 42,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/sdgym/_benchmark/__init__.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDGym-0.15.1/sdgym/_benchmark/benchmark.py",
        "sha256": "7290b030da4343e911045f67ddbf1c47258c3acca67267ab65ca261c7d61f4c9",
        "bytes": 17582,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/sdgym/_benchmark/benchmark.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDGym-0.15.1/sdgym/_benchmark/credentials_utils.py",
        "sha256": "2598dafe5f715e0dd74f35ccef30da78385dda8ccfb93ba16e4d7f917456aaa4",
        "bytes": 582,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/sdgym/_benchmark/credentials_utils.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDGym-0.15.1/sdgym/_benchmark_launcher/__init__.py",
        "sha256": "989d64c10cf321c3a2a8ead067ddb6101a0c1848b8e025bf54fe80613c081f2f",
        "bytes": 232,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/sdgym/_benchmark_launcher/__init__.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDGym-0.15.1/sdgym/_benchmark_launcher/_instance_manager.py",
        "sha256": "aa62b777efc45af00bf59a226bd4590c0ddb9c553b51926af88334e10e4140d0",
        "bytes": 4396,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/sdgym/_benchmark_launcher/_instance_manager.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDGym-0.15.1/sdgym/_benchmark_launcher/_storage_manager.py",
        "sha256": "42c875e59a4b45c7293932dedc1636f5e98fa0b661ba6159278d1b24bb0f4eb0",
        "bytes": 6380,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/sdgym/_benchmark_launcher/_storage_manager.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDGym-0.15.1/sdgym/_benchmark_launcher/_validation.py",
        "sha256": "1666717a3886a07bf67c887da5f067c3fb572f63694ce030d3fbc86402e41373",
        "bytes": 7627,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/sdgym/_benchmark_launcher/_validation.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDGym-0.15.1/sdgym/_benchmark_launcher/benchmark_base.yaml",
        "sha256": "94b41a5658638a00fd7995d4467904c1d3247daf50cc11ecb983abbf36fe2715",
        "bytes": 392,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/sdgym/_benchmark_launcher/benchmark_base.yaml",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDGym-0.15.1/sdgym/_benchmark_launcher/benchmark_config.py",
        "sha256": "b1512e3e9cb76bf44c184a9717e631f0da84725dd80e94d3b564a56eb03f71a5",
        "bytes": 4487,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/sdgym/_benchmark_launcher/benchmark_config.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDGym-0.15.1/sdgym/_benchmark_launcher/benchmark_launcher.py",
        "sha256": "83852269414d4c67ab13707629bbc2ea0b816e7edf6b549e864c39ec42d1e09c",
        "bytes": 22380,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/sdgym/_benchmark_launcher/benchmark_launcher.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDGym-0.15.1/sdgym/_benchmark_launcher/script.py",
        "sha256": "69039d2328bdf4f6a0ca4d3c6de90ad8221134c878c9dedbb7feb300e4c2770f",
        "bytes": 6476,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/sdgym/_benchmark_launcher/script.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDGym-0.15.1/sdgym/_benchmark_launcher/utils.py",
        "sha256": "4385c3db4d4bc41e64374445c7eafff075f3c3efd232bc1cbd0ad6b8812e1465",
        "bytes": 13042,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/sdgym/_benchmark_launcher/utils.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDGym-0.15.1/sdgym/_dataset_utils.py",
        "sha256": "3b85def334d546776f412d118eb10cb6d53950e7f191539e520634c6070415f2",
        "bytes": 5709,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/sdgym/_dataset_utils.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDGym-0.15.1/sdgym/benchmark.py",
        "sha256": "d257508fcb7ceff3b0d2a1f8c33eba91a27aa07b1a9997dbce86062ea243e2cc",
        "bytes": 67621,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/sdgym/benchmark.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDGym-0.15.1/sdgym/cli/__init__.py",
        "sha256": "48d0c231b58d10cebf50d143541ebaeacad1fba024fc728b017d949b2d8ef392",
        "bytes": 18,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/sdgym/cli/__init__.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDGym-0.15.1/sdgym/cli/__main__.py",
        "sha256": "73f961c1be18c10e695650f9353b9141b0a12997063810e6ff6bd7a57cbbafb1",
        "bytes": 12214,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/sdgym/cli/__main__.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDGym-0.15.1/sdgym/cli/collect.py",
        "sha256": "e1fe8721c7179ae8fa9234ec8a805eea595ed4ea75c8cd04bb185c479f016de6",
        "bytes": 1433,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/sdgym/cli/collect.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDGym-0.15.1/sdgym/cli/summary.py",
        "sha256": "0a732dac2e4c41feac5385d37ff9c8c4783e3879a491db9892ac673dd6ac3587",
        "bytes": 10702,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/sdgym/cli/summary.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDGym-0.15.1/sdgym/cli/utils.py",
        "sha256": "935a51a8387fe35425852cda99b91d428445e03661b7b7fbadc89ac5824464b2",
        "bytes": 3999,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/sdgym/cli/utils.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDGym-0.15.1/sdgym/dataset_explorer.py",
        "sha256": "b30c1c6c181cfde191100c4f0def6f12af14b638efea5da725ffb0e83081f5cf",
        "bytes": 15916,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/sdgym/dataset_explorer.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDGym-0.15.1/sdgym/datasets.py",
        "sha256": "c3de431211c52a72e0e85b954d6bd1cd9a2689472647218444cae3e1f3310c80",
        "bytes": 15995,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/sdgym/datasets.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDGym-0.15.1/sdgym/errors.py",
        "sha256": "89be95a05a1dbfe1305bb9a1027137d4490ffc95e546cea948506a741408867d",
        "bytes": 927,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/sdgym/errors.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDGym-0.15.1/sdgym/metrics.py",
        "sha256": "0c71d997013eed94da935c874f122635d2c6a5f20d9f78d404d33a40aa6c28d1",
        "bytes": 4069,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/sdgym/metrics.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDGym-0.15.1/sdgym/progress.py",
        "sha256": "de5324ee64ccf253a0b65cccbf058b722f2f0c206b4d254696bf76ee084cc993",
        "bytes": 2119,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/sdgym/progress.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDGym-0.15.1/sdgym/result_explorer/__init__.py",
        "sha256": "ef9f3acdb3704e9015e7c0fc3d012328c1abfed519608a39b96085d97a33efca",
        "bytes": 142,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/sdgym/result_explorer/__init__.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDGym-0.15.1/sdgym/result_explorer/result_explorer.py",
        "sha256": "b00a2168c0ffcfccad76d63bf638437940202e8d360a01205c983f3b9a766ad4",
        "bytes": 9827,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/sdgym/result_explorer/result_explorer.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDGym-0.15.1/sdgym/result_explorer/result_handler.py",
        "sha256": "45aaa2f64aca9670b7b30eeb8a59278e38ef8d7d8bb80ece2717c75a91c070cf",
        "bytes": 23216,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/sdgym/result_explorer/result_handler.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDGym-0.15.1/sdgym/result_writer.py",
        "sha256": "8c9c98f41302c3d48839334e6f1c53928fcc2c32d97e5947ed15b1c7685ce2c1",
        "bytes": 6290,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/sdgym/result_writer.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDGym-0.15.1/sdgym/run_benchmark/__init__.py",
        "sha256": "196a3d1716999ea91b8ad448606a2c23719ae1618a0082b309946c482f39162d",
        "bytes": 50,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/sdgym/run_benchmark/__init__.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDGym-0.15.1/sdgym/run_benchmark/run_benchmark.py",
        "sha256": "d763a52f57e8f0c54aba1e516eff0d5ee5487c3ae156b90099d1de27187627cf",
        "bytes": 2654,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/sdgym/run_benchmark/run_benchmark.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDGym-0.15.1/sdgym/run_benchmark/upload_benchmark_results.py",
        "sha256": "30a158cfdb5c7d0eb2560cdd2c44ae88e442d60fc9d30996c61478d452cb03dc",
        "bytes": 20869,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/sdgym/run_benchmark/upload_benchmark_results.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDGym-0.15.1/sdgym/run_benchmark/utils.py",
        "sha256": "ad766266a643e7ab428b92676aa563dcfa061ce18a29234e5cff3fb2411a1a5c",
        "bytes": 7768,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/sdgym/run_benchmark/utils.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDGym-0.15.1/sdgym/s3.py",
        "sha256": "763244c105c28b3adfdbd01de1f6e312d7e91698e19d137dc1278e23263856f1",
        "bytes": 9438,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/sdgym/s3.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDGym-0.15.1/sdgym/synthesizer_descriptions.yaml",
        "sha256": "f2d18837b5e531c7e9d9a15781dbb209d1200b7f738773c2afa2c5fc6b31bea6",
        "bytes": 5127,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/sdgym/synthesizer_descriptions.yaml",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDGym-0.15.1/sdgym/synthesizers/__init__.py",
        "sha256": "5f125faed29c3f6942697ac3628f89a2f601c4d682417ad3e0b85c77b47489b9",
        "bytes": 1287,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/sdgym/synthesizers/__init__.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDGym-0.15.1/sdgym/synthesizers/base.py",
        "sha256": "9749e962d960ba9f142a892c919096a56a7db81e703a8e5ff6d0132eec7d1189",
        "bytes": 4783,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/sdgym/synthesizers/base.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDGym-0.15.1/sdgym/synthesizers/clavaddpm.py",
        "sha256": "e78d523e1c8a4089b916f5dbaff534220fcd5b9e83d4458b71e774ef1c029bae",
        "bytes": 51977,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/sdgym/synthesizers/clavaddpm.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDGym-0.15.1/sdgym/synthesizers/column.py",
        "sha256": "504929a3fd6deacf4218ca975372b6316e82f9c882e77c082e03f6becc8c4130",
        "bytes": 3103,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/sdgym/synthesizers/column.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDGym-0.15.1/sdgym/synthesizers/generate.py",
        "sha256": "52d74523af2f5fbbc7961e0a2ff15498825ccba15b4a5200d053562e7e5ed944",
        "bytes": 3663,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/sdgym/synthesizers/generate.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDGym-0.15.1/sdgym/synthesizers/identity.py",
        "sha256": "09e4ed6af2ec85eccfca06993a026b4064320548bb3c382dfcf7c778318bc055",
        "bytes": 1188,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/sdgym/synthesizers/identity.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDGym-0.15.1/sdgym/synthesizers/realtabformer.py",
        "sha256": "373106ded708591731d49ce44371bfc92049e4633738439b07372b7918b05d7e",
        "bytes": 1565,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/sdgym/synthesizers/realtabformer.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDGym-0.15.1/sdgym/synthesizers/sdv.py",
        "sha256": "2e945303568c94b476314653431292255b6e675736504b21ad558d0ffb929429",
        "bytes": 3503,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/sdgym/synthesizers/sdv.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDGym-0.15.1/sdgym/synthesizers/tabddpm.py",
        "sha256": "7a1c53a66ac2b36fffe5374f7f959adea2c3edb087814c387c7a0b6c0330bee0",
        "bytes": 45741,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/sdgym/synthesizers/tabddpm.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDGym-0.15.1/sdgym/synthesizers/uniform.py",
        "sha256": "ad9e25e0067ea06df11ce07b23dab224ca00f349454c0bb202fe49f1a33e8baa",
        "bytes": 5107,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/sdgym/synthesizers/uniform.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDGym-0.15.1/sdgym/synthesizers/utils.py",
        "sha256": "20536b7df151496e772fa31d7c4d512757817e3a1536ba301c7500e386a0b608",
        "bytes": 1082,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/sdgym/synthesizers/utils.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDGym-0.15.1/sdgym/utils.py",
        "sha256": "00bfc387de18389bee54f19e85713eab264ac6792ec0ae10029f661e416e4738",
        "bytes": 6066,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/sdgym/utils.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/LICENSE",
        "sha256": "1310119ad2a00b68f05d86309aea0bf1d3853e747d4f5646b1bf60a5a07f09a8",
        "bytes": 1077,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/LICENSE",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/pyproject.toml",
        "sha256": "e0b43386e04be7bcf6a7bd36950b6897b50575787464d7c23c4c02b7db622663",
        "bytes": 6594,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/pyproject.toml",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/__init__.py",
        "sha256": "3d08afa858b87416ad1412a3894fcfbf74f22371b3dbefe29385b097eb4161db",
        "bytes": 5145,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/__init__.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/_utils_metadata.py",
        "sha256": "f116a9ac94f19aea10f2c498d38b3c60f45b14b0f163ee38710e4b9a9dc2d94d",
        "bytes": 6406,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/_utils_metadata.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/base.py",
        "sha256": "c528aaa08a984afc844bf46985728692bddb3c285608b2b275e367b67cc8af62",
        "bytes": 3338,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/base.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/column_pairs/__init__.py",
        "sha256": "a1d4489b5d06a7884756d9981b55acc233857d8595900363c2fc5bb9099c8b65",
        "bytes": 1019,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/column_pairs/__init__.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/column_pairs/base.py",
        "sha256": "ad48fa79e40e521e9834c5ad91b2a346068f1b15bd6013c78b90f5935619fa69",
        "bytes": 1867,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/column_pairs/base.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/column_pairs/statistical/__init__.py",
        "sha256": "5f764603798b1a254e799b3cb983fccde6e40fad4a2ee4bc569c4be00df3dcd3",
        "bytes": 948,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/column_pairs/statistical/__init__.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/column_pairs/statistical/cardinality_boundary_adherence.py",
        "sha256": "a1919dece09650ee7939d9077b5085166cf38e562a0ff23e666ad7d04fcc2707",
        "bytes": 3270,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/column_pairs/statistical/cardinality_boundary_adherence.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/column_pairs/statistical/contingency_similarity.py",
        "sha256": "ee8751c3fbdfb2554d91e5f5ef58950a84c991d45c0077ae25c868e69f6ebb26",
        "bytes": 7323,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/column_pairs/statistical/contingency_similarity.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/column_pairs/statistical/correlation_similarity.py",
        "sha256": "ceb4755dd7653c30158ad6ffee980a0e59c5eb5911e1022644735e82ad7ef598",
        "bytes": 6510,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/column_pairs/statistical/correlation_similarity.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/column_pairs/statistical/inter_row_msas.py",
        "sha256": "c48a6ea559b999a7e51fe63244709869d16902b39cc828f6e68c40e2f478c410",
        "bytes": 5639,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/column_pairs/statistical/inter_row_msas.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/column_pairs/statistical/kl_divergence.py",
        "sha256": "eaf9391eba338d3c037232d520b8cff222eb5d457820d246f373b1fd283ad5af",
        "bytes": 4427,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/column_pairs/statistical/kl_divergence.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/column_pairs/statistical/referential_integrity.py",
        "sha256": "b89fdbb3592f20ea270b875492ef9d34255e74a94fc81ed2eca44a5af99146bd",
        "bytes": 4282,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/column_pairs/statistical/referential_integrity.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/column_pairs/statistical/statistic_msas.py",
        "sha256": "247f7380d1f15bd7f24dd89c5013bc458ab2dbe95d1d9f9e25a5ea2ebacc0adc",
        "bytes": 3620,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/column_pairs/statistical/statistic_msas.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/demos/multi_table/metadata.json",
        "sha256": "177a5bab98e356de0704c67ca592def65e716dd76b6578634e1f310e14a89f0e",
        "bytes": 2392,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/demos/multi_table/metadata.json",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/demos/multi_table/sessions_real.csv",
        "sha256": "ea3b5cc965f8f2ba174051b25d5c141e1f1528d96c1c2e04d2a1e45ae71ad618",
        "bytes": 195,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/demos/multi_table/sessions_real.csv",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/demos/multi_table/sessions_synthetic.csv",
        "sha256": "b313b1fd82b10afff0b519f65ba7e2476894daf8c61956414618a1ba0dc5f43a",
        "bytes": 191,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/demos/multi_table/sessions_synthetic.csv",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/demos/multi_table/transactions_real.csv",
        "sha256": "6b20361c43f8348f8623e2ea17600bdd45babd0cfd3566cec3913592264f0c51",
        "bytes": 399,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/demos/multi_table/transactions_real.csv",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/demos/multi_table/transactions_synthetic.csv",
        "sha256": "5ff1dd9d7a9b5c47cadbe17b0eb554e4c1cc750f1cfe86eccbb546dff6a648b7",
        "bytes": 398,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/demos/multi_table/transactions_synthetic.csv",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/demos/multi_table/users_real.csv",
        "sha256": "90be4db0a9f7ea7dd11c820bc798b4d42022c899f668feb2a082dca6f4b405ba",
        "bytes": 124,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/demos/multi_table/users_real.csv",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/demos/multi_table/users_synthetic.csv",
        "sha256": "83b32849e2f112e422657a72261807f5872b38ddbafa4eaec91cadde1a2818a0",
        "bytes": 126,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/demos/multi_table/users_synthetic.csv",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/demos/single_table/metadata.json",
        "sha256": "3fc4e4052e4af739f22259f006ba993287f839c9a256f54c59c7d610936e85e4",
        "bytes": 2368,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/demos/single_table/metadata.json",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/demos/single_table/student_placements_real.csv",
        "sha256": "635a3c0aeae2f6f337b529cd75870190aaac9819e5e74502fe9b02c117780fdb",
        "bytes": 21159,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/demos/single_table/student_placements_real.csv",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/demos/single_table/student_placements_synthetic.csv",
        "sha256": "cac46b2964161524fbed671a35858c549ff60124ff914584af35222dc5a6bbb0",
        "bytes": 21201,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/demos/single_table/student_placements_synthetic.csv",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/demos/timeseries/metadata.json",
        "sha256": "4f00b9ff8913cb8c3c1b319a0819dbab57d8d7f8a15d08a6fcd71487dc2581d9",
        "bytes": 999,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/demos/timeseries/metadata.json",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/demos/timeseries/timeseries_real.csv",
        "sha256": "16d10649270b7c4855055bfbc61fcb27be9516fabb4fd90443fe548cec6ccc16",
        "bytes": 28256,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/demos/timeseries/timeseries_real.csv",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/demos/timeseries/timeseries_synthetic.csv",
        "sha256": "7183606497f6ddd8e7aec727435aae670c9fa5620c33eac4b93f31ba9d7d64b2",
        "bytes": 33590,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/demos/timeseries/timeseries_synthetic.csv",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/demos.py",
        "sha256": "bf0cfe3b17603a9d31c0ba391297d22f3bfa79dd4033b1ffa2935a2d0e22c7ac",
        "bytes": 2885,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/demos.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/errors.py",
        "sha256": "f45017f3dedafe0a13cb6f1dce9d233877b68c14b0463d3a520471e1995a49fe",
        "bytes": 423,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/errors.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/goal.py",
        "sha256": "52820d3baeeaad08e5c94bc386700d734f4550c096c0331424ea4a675867e355",
        "bytes": 300,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/goal.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/multi_table/README.md",
        "sha256": "8852275783cd8ced5ca72717e5ac48e771b15230cf7de35a4cb8d422f431bb29",
        "bytes": 4347,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/multi_table/README.md",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/multi_table/__init__.py",
        "sha256": "e75ef46d052bc8393f5e4547677fe6a7b662bd620d9e89f894bbcecf3b019a52",
        "bytes": 1675,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/multi_table/__init__.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/multi_table/base.py",
        "sha256": "956f9e39e22806e1a948b6302b6a636e7f35fb0830383ae171895790d1412314",
        "bytes": 1447,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/multi_table/base.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/multi_table/detection/__init__.py",
        "sha256": "066618fc755db024024565cfc08563b8b584af8d186eb65ac1a5d1d449d43f9c",
        "bytes": 71,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/multi_table/detection/__init__.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/multi_table/detection/base.py",
        "sha256": "6658914fa78876cdda91e4a4b66dfb10cf42ba5a23d2694ea93517bbc4938d12",
        "bytes": 2018,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/multi_table/detection/base.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/multi_table/detection/parent_child.py",
        "sha256": "8faa398065da5020ef53260a3db9e2ffecca92ceac1fd8674f1c9c774ae82107",
        "bytes": 4683,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/multi_table/detection/parent_child.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/multi_table/multi_single_table.py",
        "sha256": "87b82d7c82565f8767589ce260cae4332fb0b57e85de02336205db020c58f93b",
        "bytes": 10762,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/multi_table/multi_single_table.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/multi_table/statistical/__init__.py",
        "sha256": "4b97b01a80cb261dae14fc00c409fc2e501a540c33eb8846f08eb7489c9ac625",
        "bytes": 346,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/multi_table/statistical/__init__.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/multi_table/statistical/cardinality_shape_similarity.py",
        "sha256": "6e3530c7ffb4a5f640f33f19698a48a922dcdd67dbe3d97477a62ba1c4466745",
        "bytes": 4821,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/multi_table/statistical/cardinality_shape_similarity.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/multi_table/statistical/cardinality_statistic_similarity.py",
        "sha256": "443f730216eeb92b7e22c3bdd33f01da3ef69236b33837cddd349737e7bc2224",
        "bytes": 7350,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/multi_table/statistical/cardinality_statistic_similarity.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/reports/__init__.py",
        "sha256": "ea234a9f01ce6f9b6549b44be10d876e40d0d73084ea25f81caeb89de385b43f",
        "bytes": 1198,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/reports/__init__.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/reports/base_report.py",
        "sha256": "660c722f4aa2683be387baafdf40db65b9ceac44585142441eaa959cdea538cb",
        "bytes": 12744,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/reports/base_report.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/reports/base_unified_report.py",
        "sha256": "590807076d9bbc0dcf274edfcd1d07fac3f2d69c72564162ecb6fdafba1034c7",
        "bytes": 4304,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/reports/base_unified_report.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/reports/diagnostic_report.py",
        "sha256": "a8a4f822337dd73bba3d5b8a02e9475c5a71cc172e9ece53e65a61ad83e33d84",
        "bytes": 862,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/reports/diagnostic_report.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/reports/multi_table/__init__.py",
        "sha256": "bb04b742ba70292e78230f6efdaa1936ef156e9d4d45bbf1e9ca4f1ef1568304",
        "bytes": 591,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/reports/multi_table/__init__.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/reports/multi_table/_properties/__init__.py",
        "sha256": "7371e9a82f1e0bc5d8fd1d0b011b14774fac8ad8166b199a43692456154f7d5e",
        "bytes": 1182,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/reports/multi_table/_properties/__init__.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/reports/multi_table/_properties/base.py",
        "sha256": "31217073691dd9a24a9ced70073c1d1130385a761af8b1a03548ef43e09a1efe",
        "bytes": 7477,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/reports/multi_table/_properties/base.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/reports/multi_table/_properties/boundary.py",
        "sha256": "2f06147b31092a011e46721f5c196c7671d70af8358f5177783c8f22e766f843",
        "bytes": 723,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/reports/multi_table/_properties/boundary.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/reports/multi_table/_properties/cardinality.py",
        "sha256": "8f9abb257839b9f3f1048ece4a1a83949b73fc1f43397ecf7eb9c98be9f283bf",
        "bytes": 4812,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/reports/multi_table/_properties/cardinality.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/reports/multi_table/_properties/column_pair_trends.py",
        "sha256": "b1ed603f2c9b6647122d8a1ddb79a40ff57b27f8fefce7485c71654edad361ed",
        "bytes": 1268,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/reports/multi_table/_properties/column_pair_trends.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/reports/multi_table/_properties/column_shapes.py",
        "sha256": "e5ab5e845bf1af0322449f237d87198cb1168800ae161480dd81114128ec02a0",
        "bytes": 797,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/reports/multi_table/_properties/column_shapes.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/reports/multi_table/_properties/coverage.py",
        "sha256": "523235d2b6aa6c3c6e10506534333ee503e0e2753b2477bf07724963ce8709fe",
        "bytes": 777,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/reports/multi_table/_properties/coverage.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/reports/multi_table/_properties/data_validity.py",
        "sha256": "11769949bd90091c94cd4933967bf5ef6187f6446fb7d38dae6b97d79a7aaad4",
        "bytes": 906,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/reports/multi_table/_properties/data_validity.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/reports/multi_table/_properties/inter_table_trends.py",
        "sha256": "6689dd86a46e83be08e3cca540c557abfb586de08dedf64fd60831c40c43a860",
        "bytes": 11898,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/reports/multi_table/_properties/inter_table_trends.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/reports/multi_table/_properties/relationship_validity.py",
        "sha256": "cf90bc5f2bfe27e60ed2027163ac7c1f1fcc59eabbdd76762f54668fdc484b57",
        "bytes": 5229,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/reports/multi_table/_properties/relationship_validity.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/reports/multi_table/_properties/structure.py",
        "sha256": "f7c8e355ccbc5df18eee53e86f72f308e550cf91abf6ede91835bfc98315f942",
        "bytes": 2227,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/reports/multi_table/_properties/structure.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/reports/multi_table/_properties/synthesis.py",
        "sha256": "7a6d70574ee3a0c90fc3a1818f9b3a01ffad9e65267b3f654fad5110859720d2",
        "bytes": 680,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/reports/multi_table/_properties/synthesis.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/reports/multi_table/base_multi_table_report.py",
        "sha256": "c755cdb79eb8c80bfad9855957dc1d3c2158917acd3ba75816eb378b2a14ef90",
        "bytes": 7239,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/reports/multi_table/base_multi_table_report.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/reports/multi_table/diagnostic_report.py",
        "sha256": "9e35ebd0265527952181948a37ce1c40c276c1311a15079dbef49ad2cf185baa",
        "bytes": 1037,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/reports/multi_table/diagnostic_report.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/reports/multi_table/quality_report.py",
        "sha256": "d76ad753267904bfabfda459fd60922d69a7b9312ec6b2bed7f016c3fcc5ec4b",
        "bytes": 1176,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/reports/multi_table/quality_report.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/reports/quality_report.py",
        "sha256": "48a9a5aa7aab12017a561cdf4f85e2121e0da53384c0dd554c0ab04afe91df7b",
        "bytes": 901,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/reports/quality_report.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/reports/single_table/__init__.py",
        "sha256": "f6e213efa5ad4993625ab7d19be595fdf82bb8803ecd7e99f04cac6b3ee27757",
        "bytes": 595,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/reports/single_table/__init__.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/reports/single_table/_properties/__init__.py",
        "sha256": "206148c5bde4a79229eaafc77543701e950fc8582361bfd6fef811054254ffc2",
        "bytes": 857,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/reports/single_table/_properties/__init__.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/reports/single_table/_properties/base.py",
        "sha256": "058f359ab6bb588afd2353c914bd837414ff332f65cf5471c5a2d9b199ca8020",
        "bytes": 3192,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/reports/single_table/_properties/base.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/reports/single_table/_properties/boundary.py",
        "sha256": "daed299eb136b4f6f9c4bc6340464d43b7ece92929d74b27c2de2cc2aaf49049",
        "bytes": 4529,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/reports/single_table/_properties/boundary.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/reports/single_table/_properties/column_pair_trends.py",
        "sha256": "e847ea7ec6af8aeda80f87d4da023d3b481be3081c83c17e8bd9b7339e4faa55",
        "bytes": 24886,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/reports/single_table/_properties/column_pair_trends.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/reports/single_table/_properties/column_shapes.py",
        "sha256": "7d415cfb7f2f14b18a1c0ddf96f9d4792dfd9e0f626e31419391e452448c3127",
        "bytes": 4054,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/reports/single_table/_properties/column_shapes.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/reports/single_table/_properties/coverage.py",
        "sha256": "018e7a42575b4d222e0152af81fad4014b11f7efaeb02924a9f9a100e266110c",
        "bytes": 4043,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/reports/single_table/_properties/coverage.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/reports/single_table/_properties/data_validity.py",
        "sha256": "0b005fb6ba300251b2166106578f428f2e7e96d47517113e7cc82e78fcee5ed5",
        "bytes": 5110,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/reports/single_table/_properties/data_validity.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/reports/single_table/_properties/structure.py",
        "sha256": "23baa620eaf40eaa30671e0fbf10a3f9f3bbaf2dc99cd750e046f299b763b8df",
        "bytes": 2067,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/reports/single_table/_properties/structure.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/reports/single_table/_properties/synthesis.py",
        "sha256": "f5eb78a749f8c7434a6a896417e45d284bccac28d32d75d60695d28de782ab8e",
        "bytes": 3201,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/reports/single_table/_properties/synthesis.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/reports/single_table/diagnostic_report.py",
        "sha256": "0026a54aa76ec40619e42206335acc560b7b05e7f63a709619be80523daa4181",
        "bytes": 830,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/reports/single_table/diagnostic_report.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/reports/single_table/plot_utils.py",
        "sha256": "d11fb1585c7c279a3e2890367d316e84631ce0b91d7e7fc747b42258d6160ab9",
        "bytes": 13311,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/reports/single_table/plot_utils.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/reports/single_table/quality_report.py",
        "sha256": "2eeeb054d0fb881a91f224226e06fca0248420d93bd7fdb5e8ea1241635c6531",
        "bytes": 974,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/reports/single_table/quality_report.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/reports/utils.py",
        "sha256": "7076bf5fa09c7e4844498b3e2632e0b7a56d70735a5ffb02def015fb1f07cab2",
        "bytes": 7223,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/reports/utils.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_column/README.md",
        "sha256": "8a49312e9701b7011b2ee360feaac6fca21d7b5a4f049010f05a4e5896f49803",
        "bytes": 1656,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_column/README.md",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_column/__init__.py",
        "sha256": "a40f9f5045f51d77d9e9d6a635577d88d408ce5060be2e32f8ebc98fee2f6512",
        "bytes": 1600,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_column/__init__.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_column/base.py",
        "sha256": "c3a50ae067fc0c6a2554b45f137e33a865f45449c852a563080ca020f54c97db",
        "bytes": 1938,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_column/base.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_column/statistical/__init__.py",
        "sha256": "b833f0105386a282be4a9d4ca58120e15a8b7e9b69bf962d552b002defdd40fe",
        "bytes": 1467,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_column/statistical/__init__.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_column/statistical/boundary_adherence.py",
        "sha256": "650a9db92ce3a1862a79ad6cc1456988345bd9c0c8ac6d9132de2a4eef903e10",
        "bytes": 2244,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_column/statistical/boundary_adherence.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_column/statistical/category_adherence.py",
        "sha256": "918a8115ae20a45197e6f57c92365caf7ff2442fa860001a5e87219f5c14882e",
        "bytes": 1914,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_column/statistical/category_adherence.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_column/statistical/category_coverage.py",
        "sha256": "b0e3ff59b1008b568239eee87fba3ae565752bef4c76797eb5e70387a7a1f0b5",
        "bytes": 2805,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_column/statistical/category_coverage.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_column/statistical/cstest.py",
        "sha256": "7680c0cea9b90e6bfa154c5a1c8a5d034fc619383dff17c7fc204d2d08523970",
        "bytes": 2120,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_column/statistical/cstest.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_column/statistical/datetime_format_adherence.py",
        "sha256": "50aeb4ab52feb216656c44fc8f5aef59f9d1806592b88a2e97b900c4cc60b7b3",
        "bytes": 4265,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_column/statistical/datetime_format_adherence.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_column/statistical/key_uniqueness.py",
        "sha256": "b053ef4d8ea052970d69e648df3842a0024f56b662ff2e857a4ae151eb821a85",
        "bytes": 2502,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_column/statistical/key_uniqueness.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_column/statistical/kscomplement.py",
        "sha256": "b9fa5848b983b110dad2182d309adc5fe2fd23e8c190cef51d7105c8d170714b",
        "bytes": 2867,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_column/statistical/kscomplement.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_column/statistical/missing_value_similarity.py",
        "sha256": "d7f213a1c4dceffb503c1c60299dc3766bbcfdde826128b659ab8bf59b1ea662",
        "bytes": 2748,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_column/statistical/missing_value_similarity.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_column/statistical/range_coverage.py",
        "sha256": "6a317d6eade6e0b34924c55b843deee78c9b5caf952871529be7ce95ecb47aeb",
        "bytes": 2332,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_column/statistical/range_coverage.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_column/statistical/regex_format_adherence.py",
        "sha256": "733a5e4e6df42aaf4fe2e7aeaf989c92f2e1bd465666299c8e49e65219923080",
        "bytes": 3823,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_column/statistical/regex_format_adherence.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_column/statistical/sequence_length_similarity.py",
        "sha256": "17f2a6d364b63de5cffce0c26b650a98bc9e5b98de0dc0ef20a76d7cc8841400",
        "bytes": 1945,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_column/statistical/sequence_length_similarity.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_column/statistical/statistic_similarity.py",
        "sha256": "4ad59010e5d1c34d70183aaeebec4d4c92e1f9c3e7a55957d38c00739a559e47",
        "bytes": 3711,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_column/statistical/statistic_similarity.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_column/statistical/tv_complement.py",
        "sha256": "41d00bdc6d77eab486b475249e501fda0ca27d36ec8bb99c315a68ad328e75c1",
        "bytes": 2315,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_column/statistical/tv_complement.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_table/README.md",
        "sha256": "7a31db0b14a5a2748a56dc1e6e50bb2bc19b515ee1bcd5f01ca6a7649b7572be",
        "bytes": 10199,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_table/README.md",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_table/__init__.py",
        "sha256": "8d0e93b290f64a124a30860b07973f26eeaaa857dfd6c9425cf2b9c9b293bf45",
        "bytes": 4400,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_table/__init__.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_table/base.py",
        "sha256": "20388f995599ac2af2cebf47ea394c590064642a9a7b2d30b43e4e3adad9e1a0",
        "bytes": 8017,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_table/base.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_table/bayesian_network.py",
        "sha256": "f938e3cc7feb60ca27d5b984bf8e3604fec8b8673a86df216c08e43e09ca43dc",
        "bytes": 9878,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_table/bayesian_network.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_table/data_augmentation/__init__.py",
        "sha256": "405575594104c404a788c64f78ae06aac3683995013b977cbbe25e8fc3a8d548",
        "bytes": 402,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_table/data_augmentation/__init__.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_table/data_augmentation/base.py",
        "sha256": "f8d31c57115f68e0096099dd8bf72f32685593241b443869a22feecff74fa4d7",
        "bytes": 12427,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_table/data_augmentation/base.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_table/data_augmentation/binary_classifier_precision_efficacy.py",
        "sha256": "4374c3327d5180a74fd84a5190aec31fb6f4c0f27ca37ae230553939ff74bdea",
        "bytes": 3022,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_table/data_augmentation/binary_classifier_precision_efficacy.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_table/data_augmentation/binary_classifier_recall_efficacy.py",
        "sha256": "e5a96be3e263d66846685d3fb158882b0f6dc7fc4948448d8d4e8059f3a0c15a",
        "bytes": 3055,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_table/data_augmentation/binary_classifier_recall_efficacy.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_table/data_augmentation/utils.py",
        "sha256": "9a4e859748886bf6970cab4575e96b7d9380210012d9c542b410d27867de4854",
        "bytes": 2321,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_table/data_augmentation/utils.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_table/detection/__init__.py",
        "sha256": "a740359399d771ff506f6222310523dfde490c59f3da2eda22b353ae8ac0e6c9",
        "bytes": 203,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_table/detection/__init__.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_table/detection/base.py",
        "sha256": "7bbf6f3338a083437c3e3d750623c61c7984d6c66a02eecc8b5ef0ecf4d7f4bc",
        "bytes": 5494,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_table/detection/base.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_table/detection/sklearn.py",
        "sha256": "26a113d0fc94c629236b92d7e8201ab3b989439170f58680c575247aecb59615",
        "bytes": 2355,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_table/detection/sklearn.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_table/efficacy/__init__.py",
        "sha256": "1a09e8574c204e2151db08ef87a201a4264a349bee162601d7cf99d950263ac9",
        "bytes": 1094,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_table/efficacy/__init__.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_table/efficacy/base.py",
        "sha256": "36c7b49ed8b5c0354a78616223fbede4b25ab1a2ad2ecc1957bf7131b16337fc",
        "bytes": 5372,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_table/efficacy/base.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_table/efficacy/binary.py",
        "sha256": "79b3e8c14125fe2ee4d1b564ace3650b91eeb8d88af9fcb2823eb3bec3f64f46",
        "bytes": 2979,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_table/efficacy/binary.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_table/efficacy/mlefficacy.py",
        "sha256": "a85b9e77907af1e5d98729ba289c6585a0074d33a52a2584df6050a916dcfbb6",
        "bytes": 4213,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_table/efficacy/mlefficacy.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_table/efficacy/multiclass.py",
        "sha256": "ad0f6ccaa566b97cc5e7a59909dc10a1f4675501ccf483190bf5ab766fbc8b18",
        "bytes": 1793,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_table/efficacy/multiclass.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_table/efficacy/regression.py",
        "sha256": "9e6b77b34023b51c87114bf8cf8bbbc8cd81cf0c002d26be96324bffc3cbd2b9",
        "bytes": 1389,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_table/efficacy/regression.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_table/equalized_odds.py",
        "sha256": "f18cc6e9443856593a4e948661b81d5e05433de198841d7011df339aa0aa1490",
        "bytes": 17080,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_table/equalized_odds.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_table/gaussian_mixture.py",
        "sha256": "2b255b10ef82f8b9dd865cb4aeaa83d860c693704ea692ba4fc8994e4c2b5971",
        "bytes": 6826,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_table/gaussian_mixture.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_table/multi_column_pairs.py",
        "sha256": "d322693c644b088bb7f4a65cc24f2aa88603519f6917160bc93a9405530ba846",
        "bytes": 9467,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_table/multi_column_pairs.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_table/multi_single_column.py",
        "sha256": "963ff32878d7b6300a945208d0dc742dbaccbbd9901b6739bc51d1132098a361",
        "bytes": 9109,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_table/multi_single_column.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_table/new_row_synthesis.py",
        "sha256": "41b029846ea061945875f697b93dc2d7b2afaa5e0ecefcce23ccbc94b32524f5",
        "bytes": 9247,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_table/new_row_synthesis.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_table/privacy/__init__.py",
        "sha256": "bd68158d71e5deb65047aa390028badccfbe36bc420d3af8acbdee37f25fef02",
        "bytes": 1476,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_table/privacy/__init__.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_table/privacy/base.py",
        "sha256": "22007aafc132fd7ddfcebb91f61d3d29b339edd19c6bb04f3071033274867b3f",
        "bytes": 14515,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_table/privacy/base.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_table/privacy/cap.py",
        "sha256": "6818eeadd04213e2027c4eda3147eb0149244d398a4c852a480fd07c54dd9d2e",
        "bytes": 14636,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_table/privacy/cap.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_table/privacy/categorical_sklearn.py",
        "sha256": "2b9418b8052e18fe5da34fd5475d062db6bd3b95322a0273520e694a37a84225",
        "bytes": 7988,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_table/privacy/categorical_sklearn.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_table/privacy/dcr_baseline_protection.py",
        "sha256": "16980b5de40389b0b4032c527b27403a8490de78ab61f8752a986445b2d84d65",
        "bytes": 9158,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_table/privacy/dcr_baseline_protection.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_table/privacy/dcr_overfitting_protection.py",
        "sha256": "50171c33b477ac5e721d8b2b281de56b17c8b87aed7e7fce0397aae24fbe3e38",
        "bytes": 8851,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_table/privacy/dcr_overfitting_protection.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_table/privacy/dcr_utils.py",
        "sha256": "ee71436e46f244291b06fdb1f88e9164903c352ebe6729580275434c43dc9992",
        "bytes": 4864,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_table/privacy/dcr_utils.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_table/privacy/disclosure_protection.py",
        "sha256": "fc468a877d65f6b067507366f93841ba92669e6cce5a6595286e9fb17a5bdb1c",
        "bytes": 20620,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_table/privacy/disclosure_protection.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_table/privacy/ensemble.py",
        "sha256": "0cd921b8cda7f528e62fb2ff4caaf6781ff635940b634a6a5cc77ea7c9d18874",
        "bytes": 4569,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_table/privacy/ensemble.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_table/privacy/loss.py",
        "sha256": "57984ce92fe0dea666f57cc0f2976f14235c6dfe7f933ffa57d52423ac00c267",
        "bytes": 2703,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_table/privacy/loss.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_table/privacy/numerical_sklearn.py",
        "sha256": "cf84cedbbefc458a6b76857c570aacbe700d15588be457252b7750cd26f2f18e",
        "bytes": 4149,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_table/privacy/numerical_sklearn.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_table/privacy/radius_nearest_neighbor.py",
        "sha256": "4bbda9621499c2f7715586d02de2ed2b2f282d216b9ec2bd96bfbc81dd396e25",
        "bytes": 4720,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_table/privacy/radius_nearest_neighbor.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_table/privacy/util.py",
        "sha256": "10c0e7b82db9873794d992a62bc3ac885bb9f58641f7f421d20a6b4a16a70dfa",
        "bytes": 4661,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_table/privacy/util.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_table/table_structure.py",
        "sha256": "518b2d29b82200a73c93d55cdba595a0d22f02e5902c2e9dd8c9fcf39edbd03b",
        "bytes": 1997,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_table/table_structure.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_table/utils.py",
        "sha256": "e40567d3df7777bc96c3daf86abba3db1718d84ae93cd90e65e58ab4926eef48",
        "bytes": 6325,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_table/utils.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/timeseries/README.md",
        "sha256": "8258dca83510a942d389fdd43698ddff0369a8e3e56dd4a4f2f56dec876f2286",
        "bytes": 3359,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/timeseries/README.md",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/timeseries/__init__.py",
        "sha256": "330334edba207fadb9c53a7e9011803de3e0534d6923f4d1993ffa34a2578fbb",
        "bytes": 615,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/timeseries/__init__.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/timeseries/base.py",
        "sha256": "66a070afd28bcc9edd0193f6912b4ffa7fd0c8412fe4193fa75e9c881c41414c",
        "bytes": 3758,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/timeseries/base.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/timeseries/detection.py",
        "sha256": "ebe9c437a4df5f792086c02aaba446c479c4dc5be90d4ea8d16a465b5a629c9d",
        "bytes": 4532,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/timeseries/detection.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/timeseries/efficacy/__init__.py",
        "sha256": "0b166f87e62d90d82f7bcd910a8acec250973d5c1fce8abcc5e23cd5596f5210",
        "bytes": 386,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/timeseries/efficacy/__init__.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/timeseries/efficacy/base.py",
        "sha256": "943c27f9c09177d4c249bf117ce0cb766061d384accaf97d84ea3df06ce2af69",
        "bytes": 4864,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/timeseries/efficacy/base.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/timeseries/efficacy/classification.py",
        "sha256": "cf8ddf5bcc46da69adbda58313a7dc42bae87906ba32fab6b60a8c1ea03690a0",
        "bytes": 526,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/timeseries/efficacy/classification.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/timeseries/ml_scorers.py",
        "sha256": "e893d449d64685456066c395f5a292d9212e15e730aeb678d518452c291cc887",
        "bytes": 2152,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/timeseries/ml_scorers.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/utils.py",
        "sha256": "381dc7813a2b464b9c536b41f5dde21124b3ebf711d775efa9c180c6029f1411",
        "bytes": 12028,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/utils.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/visualization.py",
        "sha256": "58b47a866b71b9e26958214a3839a6f788c257afc5d36e49ec4fc0b814f2ad0e",
        "bytes": 30419,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/visualization.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/warnings.py",
        "sha256": "e16ca12d859f9b16c6f6313d4c784722f3d566dc342caa88c2df076a96e09065",
        "bytes": 296,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/warnings.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDV-1.37.0/LICENSE",
        "sha256": "fcaa94d4732eb6af1a75ef2282e286786f3ca07e951b8e138b543fda19baf302",
        "bytes": 4818,
        "repository": "https://github.com/sdv-dev/SDV",
        "revision": "9dcaf43d14f8aee1a30408e02fb1495b7c549401",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDV/9dcaf43d14f8aee1a30408e02fb1495b7c549401/LICENSE",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDV-1.37.0/pyproject.toml",
        "sha256": "158deced0bcf8b223ec7ba02ca21868675e8ba08baa4775ef9f4ceb4b3894392",
        "bytes": 6288,
        "repository": "https://github.com/sdv-dev/SDV",
        "revision": "9dcaf43d14f8aee1a30408e02fb1495b7c549401",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDV/9dcaf43d14f8aee1a30408e02fb1495b7c549401/pyproject.toml",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDV-1.37.0/sdv/datasets/demo.py",
        "sha256": "8b46fdc30048413ba103458971537dcee1f13d2d1a4f206159bc3768cc39d8ff",
        "bytes": 27703,
        "repository": "https://github.com/sdv-dev/SDV",
        "revision": "9dcaf43d14f8aee1a30408e02fb1495b7c549401",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDV/9dcaf43d14f8aee1a30408e02fb1495b7c549401/sdv/datasets/demo.py",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/sdgym-benchmark-raw.py",
        "sha256": "d257508fcb7ceff3b0d2a1f8c33eba91a27aa07b1a9997dbce86062ea243e2cc",
        "bytes": 67621,
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/sdgym/benchmark.py",
        "acquisition": "downloaded_https_bytes"
      },
      {
        "path": "sources/sdgym-v0.15.1-ref.json",
        "sha256": "dbdebb6b0714e90e99e03b4255c89fadfa639507e2f2f0c464255d75a76a040d",
        "bytes": 376,
        "url": "https://api.github.com/repos/sdv-dev/SDGym/git/ref/tags/v0.15.1",
        "acquisition": "downloaded_https_bytes"
      },
      {
        "path": "sources/sdgym-v0.15.1-release.json",
        "sha256": "67b90d188d85a41211bb6c91527b0cf8898bd51696d2b58bc4941606755d50da",
        "bytes": 2258,
        "url": "https://api.github.com/repos/sdv-dev/SDGym/releases/tags/v0.15.1",
        "acquisition": "downloaded_https_bytes"
      },
      {
        "path": "sources/sdgym-v0.15.1.tar.gz",
        "sha256": "fa551571f1c17978067f3a86037c5a523fd673048547200e70a9266561018468",
        "bytes": 1044652,
        "url": "https://codeload.github.com/sdv-dev/SDGym/tar.gz/refs/tags/v0.15.1",
        "acquisition": "downloaded_https_bytes"
      },
      {
        "path": "sources/sdmetrics-dcr-baseline-raw.py",
        "sha256": "16980b5de40389b0b4032c527b27403a8490de78ab61f8752a986445b2d84d65",
        "bytes": 9158,
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_table/privacy/dcr_baseline_protection.py",
        "acquisition": "downloaded_https_bytes"
      },
      {
        "path": "sources/sdmetrics-v0.29.0-ref.json",
        "sha256": "bae97b4bb4198e0bd99779268c3f40ea9434e8032a79743e4616757c5c130d8f",
        "bytes": 384,
        "url": "https://api.github.com/repos/sdv-dev/SDMetrics/git/ref/tags/v0.29.0",
        "acquisition": "downloaded_https_bytes"
      },
      {
        "path": "sources/sdmetrics-v0.29.0.tar.gz",
        "sha256": "8c19a4558b4686f0553444028fe0bf8286aaae9172cbc9ad97897ca4afc14350",
        "bytes": 686256,
        "url": "https://codeload.github.com/sdv-dev/SDMetrics/tar.gz/refs/tags/v0.29.0",
        "acquisition": "downloaded_https_bytes"
      },
      {
        "path": "sources/sdv-v1.37.0-ref.json",
        "sha256": "a713a1afaf4703bd347355a43da182c454acd4b2ed4936d8940b6f5dfbc94468",
        "bytes": 372,
        "url": "https://api.github.com/repos/sdv-dev/SDV/git/ref/tags/v1.37.0",
        "acquisition": "downloaded_https_bytes"
      },
      {
        "path": "sources/sdv-v1.37.0.tar.gz",
        "sha256": "4b44129973a3c514974b132e7543667f49e229b666c0bb13d07a7540067a2c72",
        "bytes": 2054158,
        "url": "https://codeload.github.com/sdv-dev/SDV/tar.gz/refs/tags/v1.37.0",
        "acquisition": "downloaded_https_bytes"
      }
    ],
    "claim_classification": {
      "quality_shapes_pairs_likelihood": "distribution/dependence fidelity; no empirical score measured",
      "new_row_synthesis": "row reproduction proxy",
      "diagnostic": "schema/value/relationship validity",
      "explicit_ml_efficacy": "target prediction on backend-defined fit/test roles",
      "origin_detection": "real-vs-synthetic origin classification; distinct from real-row membership",
      "privacy_aliases": "attribute/disclosure/distance proxies whose exact source/game must be separately audited per selected setting",
      "reproduction_claim": "No reproduction run performed. Source-bound static survey only; no Zoo method fidelity audit approval.",
      "actual_query_row_mia": "not_established",
      "formal_dp": "not_established",
      "clinical_benefit": "not_established"
    }
  },
  "sdgym_public_alias_catalog": {
    "schema_version": "zoo-sdmetrics-public-class-alias-static-v1",
    "backend": "SDMetrics0.29.0 static comparison only",
    "alias_count": 82,
    "aliases": [
      {
        "modality": "single_table",
        "public_alias": "SingleTableMetric",
        "source": "sources/SDMetrics-0.29.0/sdmetrics/single_table/base.py",
        "source_sha256": "20388f995599ac2af2cebf47ea394c590064642a9a7b2d30b43e4e3adad9e1a0",
        "line": 26,
        "family": "statistical_or_table_structure",
        "setting_status": "not_selected_optional_alias_or_base; exact kwargs and eligibility not approved",
        "formula_roles_denominators": "See named reviewed contract when present; otherwise pending_full_setting_source_review",
        "runtime_leaf_registry_availability": "unverified_without_upstream_imports; base/intermediate aliases not necessarily accepted by get_subclasses leaf registry",
        "actual_row_query_mia_equivalence": "not_established",
        "formal_dp": "not_established"
      },
      {
        "modality": "single_table",
        "public_alias": "BNLikelihood",
        "source": "sources/SDMetrics-0.29.0/sdmetrics/single_table/bayesian_network.py",
        "source_sha256": "f938e3cc7feb60ca27d5b984bf8e3604fec8b8673a86df216c08e43e09ca43dc",
        "line": 76,
        "family": "real_fit_synthetic_likelihood",
        "setting_status": "not_selected_optional_alias_or_base; exact kwargs and eligibility not approved",
        "formula_roles_denominators": "See named reviewed contract when present; otherwise pending_full_setting_source_review",
        "runtime_leaf_registry_availability": "unverified_without_upstream_imports; base/intermediate aliases not necessarily accepted by get_subclasses leaf registry",
        "actual_row_query_mia_equivalence": "not_established",
        "formal_dp": "not_established"
      },
      {
        "modality": "single_table",
        "public_alias": "BNLogLikelihood",
        "source": "sources/SDMetrics-0.29.0/sdmetrics/single_table/bayesian_network.py",
        "source_sha256": "f938e3cc7feb60ca27d5b984bf8e3604fec8b8673a86df216c08e43e09ca43dc",
        "line": 158,
        "family": "real_fit_synthetic_likelihood",
        "setting_status": "not_selected_optional_alias_or_base; exact kwargs and eligibility not approved",
        "formula_roles_denominators": "See named reviewed contract when present; otherwise pending_full_setting_source_review",
        "runtime_leaf_registry_availability": "unverified_without_upstream_imports; base/intermediate aliases not necessarily accepted by get_subclasses leaf registry",
        "actual_row_query_mia_equivalence": "not_established",
        "formal_dp": "not_established"
      },
      {
        "modality": "single_table",
        "public_alias": "DetectionMetric",
        "source": "sources/SDMetrics-0.29.0/sdmetrics/single_table/detection/base.py",
        "source_sha256": "7bbf6f3338a083437c3e3d750623c61c7984d6c66a02eecc8b5ef0ecf4d7f4bc",
        "line": 22,
        "family": "real_vs_synthetic_origin_detection",
        "setting_status": "not_selected_optional_alias_or_base; exact kwargs and eligibility not approved",
        "formula_roles_denominators": "See named reviewed contract when present; otherwise pending_full_setting_source_review",
        "runtime_leaf_registry_availability": "unverified_without_upstream_imports; base/intermediate aliases not necessarily accepted by get_subclasses leaf registry",
        "actual_row_query_mia_equivalence": "not_established",
        "formal_dp": "not_established"
      },
      {
        "modality": "single_table",
        "public_alias": "LogisticDetection",
        "source": "sources/SDMetrics-0.29.0/sdmetrics/single_table/detection/sklearn.py",
        "source_sha256": "26a113d0fc94c629236b92d7e8201ab3b989439170f58680c575247aecb59615",
        "line": 40,
        "family": "real_vs_synthetic_origin_detection",
        "setting_status": "not_selected_optional_alias_or_base; exact kwargs and eligibility not approved",
        "formula_roles_denominators": "See named reviewed contract when present; otherwise pending_full_setting_source_review",
        "runtime_leaf_registry_availability": "unverified_without_upstream_imports; base/intermediate aliases not necessarily accepted by get_subclasses leaf registry",
        "actual_row_query_mia_equivalence": "not_established",
        "formal_dp": "not_established"
      },
      {
        "modality": "single_table",
        "public_alias": "SVCDetection",
        "source": "sources/SDMetrics-0.29.0/sdmetrics/single_table/detection/sklearn.py",
        "source_sha256": "26a113d0fc94c629236b92d7e8201ab3b989439170f58680c575247aecb59615",
        "line": 56,
        "family": "real_vs_synthetic_origin_detection",
        "setting_status": "not_selected_optional_alias_or_base; exact kwargs and eligibility not approved",
        "formula_roles_denominators": "See named reviewed contract when present; otherwise pending_full_setting_source_review",
        "runtime_leaf_registry_availability": "unverified_without_upstream_imports; base/intermediate aliases not necessarily accepted by get_subclasses leaf registry",
        "actual_row_query_mia_equivalence": "not_established",
        "formal_dp": "not_established"
      },
      {
        "modality": "single_table",
        "public_alias": "ScikitLearnClassifierDetectionMetric",
        "source": "sources/SDMetrics-0.29.0/sdmetrics/single_table/detection/sklearn.py",
        "source_sha256": "26a113d0fc94c629236b92d7e8201ab3b989439170f58680c575247aecb59615",
        "line": 12,
        "family": "real_vs_synthetic_origin_detection",
        "setting_status": "not_selected_optional_alias_or_base; exact kwargs and eligibility not approved",
        "formula_roles_denominators": "See named reviewed contract when present; otherwise pending_full_setting_source_review",
        "runtime_leaf_registry_availability": "unverified_without_upstream_imports; base/intermediate aliases not necessarily accepted by get_subclasses leaf registry",
        "actual_row_query_mia_equivalence": "not_established",
        "formal_dp": "not_established"
      },
      {
        "modality": "single_table",
        "public_alias": "MLEfficacyMetric",
        "source": "sources/SDMetrics-0.29.0/sdmetrics/single_table/efficacy/base.py",
        "source_sha256": "36c7b49ed8b5c0354a78616223fbede4b25ab1a2ad2ecc1957bf7131b16337fc",
        "line": 12,
        "family": "declared_target_prediction_efficacy",
        "setting_status": "not_selected_optional_alias_or_base; exact kwargs and eligibility not approved",
        "formula_roles_denominators": "See named reviewed contract when present; otherwise pending_full_setting_source_review",
        "runtime_leaf_registry_availability": "unverified_without_upstream_imports; base/intermediate aliases not necessarily accepted by get_subclasses leaf registry",
        "actual_row_query_mia_equivalence": "not_established",
        "formal_dp": "not_established"
      },
      {
        "modality": "single_table",
        "public_alias": "BinaryEfficacyMetric",
        "source": "sources/SDMetrics-0.29.0/sdmetrics/single_table/efficacy/binary.py",
        "source_sha256": "79b3e8c14125fe2ee4d1b564ace3650b91eeb8d88af9fcb2823eb3bec3f64f46",
        "line": 13,
        "family": "declared_target_prediction_efficacy",
        "setting_status": "not_selected_optional_alias_or_base; exact kwargs and eligibility not approved",
        "formula_roles_denominators": "See named reviewed contract when present; otherwise pending_full_setting_source_review",
        "runtime_leaf_registry_availability": "unverified_without_upstream_imports; base/intermediate aliases not necessarily accepted by get_subclasses leaf registry",
        "actual_row_query_mia_equivalence": "not_established",
        "formal_dp": "not_established"
      },
      {
        "modality": "single_table",
        "public_alias": "BinaryDecisionTreeClassifier",
        "source": "sources/SDMetrics-0.29.0/sdmetrics/single_table/efficacy/binary.py",
        "source_sha256": "79b3e8c14125fe2ee4d1b564ace3650b91eeb8d88af9fcb2823eb3bec3f64f46",
        "line": 54,
        "family": "declared_target_prediction_efficacy",
        "setting_status": "not_selected_optional_alias_or_base; exact kwargs and eligibility not approved",
        "formula_roles_denominators": "See named reviewed contract when present; otherwise pending_full_setting_source_review",
        "runtime_leaf_registry_availability": "unverified_without_upstream_imports; base/intermediate aliases not necessarily accepted by get_subclasses leaf registry",
        "actual_row_query_mia_equivalence": "not_established",
        "formal_dp": "not_established"
      },
      {
        "modality": "single_table",
        "public_alias": "BinaryAdaBoostClassifier",
        "source": "sources/SDMetrics-0.29.0/sdmetrics/single_table/efficacy/binary.py",
        "source_sha256": "79b3e8c14125fe2ee4d1b564ace3650b91eeb8d88af9fcb2823eb3bec3f64f46",
        "line": 65,
        "family": "declared_target_prediction_efficacy",
        "setting_status": "not_selected_optional_alias_or_base; exact kwargs and eligibility not approved",
        "formula_roles_denominators": "See named reviewed contract when present; otherwise pending_full_setting_source_review",
        "runtime_leaf_registry_availability": "unverified_without_upstream_imports; base/intermediate aliases not necessarily accepted by get_subclasses leaf registry",
        "actual_row_query_mia_equivalence": "not_established",
        "formal_dp": "not_established"
      },
      {
        "modality": "single_table",
        "public_alias": "BinaryLogisticRegression",
        "source": "sources/SDMetrics-0.29.0/sdmetrics/single_table/efficacy/binary.py",
        "source_sha256": "79b3e8c14125fe2ee4d1b564ace3650b91eeb8d88af9fcb2823eb3bec3f64f46",
        "line": 75,
        "family": "declared_target_prediction_efficacy",
        "setting_status": "not_selected_optional_alias_or_base; exact kwargs and eligibility not approved",
        "formula_roles_denominators": "See named reviewed contract when present; otherwise pending_full_setting_source_review",
        "runtime_leaf_registry_availability": "unverified_without_upstream_imports; base/intermediate aliases not necessarily accepted by get_subclasses leaf registry",
        "actual_row_query_mia_equivalence": "not_established",
        "formal_dp": "not_established"
      },
      {
        "modality": "single_table",
        "public_alias": "BinaryMLPClassifier",
        "source": "sources/SDMetrics-0.29.0/sdmetrics/single_table/efficacy/binary.py",
        "source_sha256": "79b3e8c14125fe2ee4d1b564ace3650b91eeb8d88af9fcb2823eb3bec3f64f46",
        "line": 86,
        "family": "declared_target_prediction_efficacy",
        "setting_status": "not_selected_optional_alias_or_base; exact kwargs and eligibility not approved",
        "formula_roles_denominators": "See named reviewed contract when present; otherwise pending_full_setting_source_review",
        "runtime_leaf_registry_availability": "unverified_without_upstream_imports; base/intermediate aliases not necessarily accepted by get_subclasses leaf registry",
        "actual_row_query_mia_equivalence": "not_established",
        "formal_dp": "not_established"
      },
      {
        "modality": "single_table",
        "public_alias": "MulticlassEfficacyMetric",
        "source": "sources/SDMetrics-0.29.0/sdmetrics/single_table/efficacy/multiclass.py",
        "source_sha256": "ad0f6ccaa566b97cc5e7a59909dc10a1f4675501ccf483190bf5ab766fbc8b18",
        "line": 16,
        "family": "declared_target_prediction_efficacy",
        "setting_status": "not_selected_optional_alias_or_base; exact kwargs and eligibility not approved",
        "formula_roles_denominators": "See named reviewed contract when present; otherwise pending_full_setting_source_review",
        "runtime_leaf_registry_availability": "unverified_without_upstream_imports; base/intermediate aliases not necessarily accepted by get_subclasses leaf registry",
        "actual_row_query_mia_equivalence": "not_established",
        "formal_dp": "not_established"
      },
      {
        "modality": "single_table",
        "public_alias": "MulticlassDecisionTreeClassifier",
        "source": "sources/SDMetrics-0.29.0/sdmetrics/single_table/efficacy/multiclass.py",
        "source_sha256": "ad0f6ccaa566b97cc5e7a59909dc10a1f4675501ccf483190bf5ab766fbc8b18",
        "line": 40,
        "family": "declared_target_prediction_efficacy",
        "setting_status": "not_selected_optional_alias_or_base; exact kwargs and eligibility not approved",
        "formula_roles_denominators": "See named reviewed contract when present; otherwise pending_full_setting_source_review",
        "runtime_leaf_registry_availability": "unverified_without_upstream_imports; base/intermediate aliases not necessarily accepted by get_subclasses leaf registry",
        "actual_row_query_mia_equivalence": "not_established",
        "formal_dp": "not_established"
      },
      {
        "modality": "single_table",
        "public_alias": "MulticlassMLPClassifier",
        "source": "sources/SDMetrics-0.29.0/sdmetrics/single_table/efficacy/multiclass.py",
        "source_sha256": "ad0f6ccaa566b97cc5e7a59909dc10a1f4675501ccf483190bf5ab766fbc8b18",
        "line": 54,
        "family": "declared_target_prediction_efficacy",
        "setting_status": "not_selected_optional_alias_or_base; exact kwargs and eligibility not approved",
        "formula_roles_denominators": "See named reviewed contract when present; otherwise pending_full_setting_source_review",
        "runtime_leaf_registry_availability": "unverified_without_upstream_imports; base/intermediate aliases not necessarily accepted by get_subclasses leaf registry",
        "actual_row_query_mia_equivalence": "not_established",
        "formal_dp": "not_established"
      },
      {
        "modality": "single_table",
        "public_alias": "RegressionEfficacyMetric",
        "source": "sources/SDMetrics-0.29.0/sdmetrics/single_table/efficacy/regression.py",
        "source_sha256": "9e6b77b34023b51c87114bf8cf8bbbc8cd81cf0c002d26be96324bffc3cbd2b9",
        "line": 11,
        "family": "declared_target_prediction_efficacy",
        "setting_status": "not_selected_optional_alias_or_base; exact kwargs and eligibility not approved",
        "formula_roles_denominators": "See named reviewed contract when present; otherwise pending_full_setting_source_review",
        "runtime_leaf_registry_availability": "unverified_without_upstream_imports; base/intermediate aliases not necessarily accepted by get_subclasses leaf registry",
        "actual_row_query_mia_equivalence": "not_established",
        "formal_dp": "not_established"
      },
      {
        "modality": "single_table",
        "public_alias": "LinearRegression",
        "source": "sources/SDMetrics-0.29.0/sdmetrics/single_table/efficacy/regression.py",
        "source_sha256": "9e6b77b34023b51c87114bf8cf8bbbc8cd81cf0c002d26be96324bffc3cbd2b9",
        "line": 35,
        "family": "declared_target_prediction_efficacy",
        "setting_status": "not_selected_optional_alias_or_base; exact kwargs and eligibility not approved",
        "formula_roles_denominators": "See named reviewed contract when present; otherwise pending_full_setting_source_review",
        "runtime_leaf_registry_availability": "unverified_without_upstream_imports; base/intermediate aliases not necessarily accepted by get_subclasses leaf registry",
        "actual_row_query_mia_equivalence": "not_established",
        "formal_dp": "not_established"
      },
      {
        "modality": "single_table",
        "public_alias": "MLPRegressor",
        "source": "sources/SDMetrics-0.29.0/sdmetrics/single_table/efficacy/regression.py",
        "source_sha256": "9e6b77b34023b51c87114bf8cf8bbbc8cd81cf0c002d26be96324bffc3cbd2b9",
        "line": 45,
        "family": "declared_target_prediction_efficacy",
        "setting_status": "not_selected_optional_alias_or_base; exact kwargs and eligibility not approved",
        "formula_roles_denominators": "See named reviewed contract when present; otherwise pending_full_setting_source_review",
        "runtime_leaf_registry_availability": "unverified_without_upstream_imports; base/intermediate aliases not necessarily accepted by get_subclasses leaf registry",
        "actual_row_query_mia_equivalence": "not_established",
        "formal_dp": "not_established"
      },
      {
        "modality": "single_table",
        "public_alias": "GMLogLikelihood",
        "source": "sources/SDMetrics-0.29.0/sdmetrics/single_table/gaussian_mixture.py",
        "source_sha256": "2b255b10ef82f8b9dd865cb4aeaa83d860c693704ea692ba4fc8994e4c2b5971",
        "line": 16,
        "family": "real_fit_synthetic_likelihood",
        "setting_status": "not_selected_optional_alias_or_base; exact kwargs and eligibility not approved",
        "formula_roles_denominators": "See named reviewed contract when present; otherwise pending_full_setting_source_review",
        "runtime_leaf_registry_availability": "unverified_without_upstream_imports; base/intermediate aliases not necessarily accepted by get_subclasses leaf registry",
        "actual_row_query_mia_equivalence": "not_established",
        "formal_dp": "not_established"
      },
      {
        "modality": "single_table",
        "public_alias": "MultiColumnPairsMetric",
        "source": "sources/SDMetrics-0.29.0/sdmetrics/single_table/multi_column_pairs.py",
        "source_sha256": "d322693c644b088bb7f4a65cc24f2aa88603519f6917160bc93a9405530ba846",
        "line": 12,
        "family": "statistical_or_table_structure",
        "setting_status": "not_selected_optional_alias_or_base; exact kwargs and eligibility not approved",
        "formula_roles_denominators": "See named reviewed contract when present; otherwise pending_full_setting_source_review",
        "runtime_leaf_registry_availability": "unverified_without_upstream_imports; base/intermediate aliases not necessarily accepted by get_subclasses leaf registry",
        "actual_row_query_mia_equivalence": "not_established",
        "formal_dp": "not_established"
      },
      {
        "modality": "single_table",
        "public_alias": "ContinuousKLDivergence",
        "source": "sources/SDMetrics-0.29.0/sdmetrics/single_table/multi_column_pairs.py",
        "source_sha256": "d322693c644b088bb7f4a65cc24f2aa88603519f6917160bc93a9405530ba846",
        "line": 150,
        "family": "statistical_or_table_structure",
        "setting_status": "not_selected_optional_alias_or_base; exact kwargs and eligibility not approved",
        "formula_roles_denominators": "See named reviewed contract when present; otherwise pending_full_setting_source_review",
        "runtime_leaf_registry_availability": "unverified_without_upstream_imports; base/intermediate aliases not necessarily accepted by get_subclasses leaf registry",
        "actual_row_query_mia_equivalence": "not_established",
        "formal_dp": "not_established"
      },
      {
        "modality": "single_table",
        "public_alias": "DiscreteKLDivergence",
        "source": "sources/SDMetrics-0.29.0/sdmetrics/single_table/multi_column_pairs.py",
        "source_sha256": "d322693c644b088bb7f4a65cc24f2aa88603519f6917160bc93a9405530ba846",
        "line": 176,
        "family": "statistical_or_table_structure",
        "setting_status": "not_selected_optional_alias_or_base; exact kwargs and eligibility not approved",
        "formula_roles_denominators": "See named reviewed contract when present; otherwise pending_full_setting_source_review",
        "runtime_leaf_registry_availability": "unverified_without_upstream_imports; base/intermediate aliases not necessarily accepted by get_subclasses leaf registry",
        "actual_row_query_mia_equivalence": "not_established",
        "formal_dp": "not_established"
      },
      {
        "modality": "single_table",
        "public_alias": "MultiSingleColumnMetric",
        "source": "sources/SDMetrics-0.29.0/sdmetrics/single_table/multi_single_column.py",
        "source_sha256": "963ff32878d7b6300a945208d0dc742dbaccbbd9901b6739bc51d1132098a361",
        "line": 10,
        "family": "statistical_or_table_structure",
        "setting_status": "not_selected_optional_alias_or_base; exact kwargs and eligibility not approved",
        "formula_roles_denominators": "See named reviewed contract when present; otherwise pending_full_setting_source_review",
        "runtime_leaf_registry_availability": "unverified_without_upstream_imports; base/intermediate aliases not necessarily accepted by get_subclasses leaf registry",
        "actual_row_query_mia_equivalence": "not_established",
        "formal_dp": "not_established"
      },
      {
        "modality": "single_table",
        "public_alias": "CSTest",
        "source": "sources/SDMetrics-0.29.0/sdmetrics/single_table/multi_single_column.py",
        "source_sha256": "963ff32878d7b6300a945208d0dc742dbaccbbd9901b6739bc51d1132098a361",
        "line": 167,
        "family": "statistical_or_table_structure",
        "setting_status": "not_selected_optional_alias_or_base; exact kwargs and eligibility not approved",
        "formula_roles_denominators": "See named reviewed contract when present; otherwise pending_full_setting_source_review",
        "runtime_leaf_registry_availability": "unverified_without_upstream_imports; base/intermediate aliases not necessarily accepted by get_subclasses leaf registry",
        "actual_row_query_mia_equivalence": "not_established",
        "formal_dp": "not_established"
      },
      {
        "modality": "single_table",
        "public_alias": "KSComplement",
        "source": "sources/SDMetrics-0.29.0/sdmetrics/single_table/multi_single_column.py",
        "source_sha256": "963ff32878d7b6300a945208d0dc742dbaccbbd9901b6739bc51d1132098a361",
        "line": 179,
        "family": "statistical_or_table_structure",
        "setting_status": "not_selected_optional_alias_or_base; exact kwargs and eligibility not approved",
        "formula_roles_denominators": "See named reviewed contract when present; otherwise pending_full_setting_source_review",
        "runtime_leaf_registry_availability": "unverified_without_upstream_imports; base/intermediate aliases not necessarily accepted by get_subclasses leaf registry",
        "actual_row_query_mia_equivalence": "not_established",
        "formal_dp": "not_established"
      },
      {
        "modality": "single_table",
        "public_alias": "CategoricalCAP",
        "source": "sources/SDMetrics-0.29.0/sdmetrics/single_table/privacy/cap.py",
        "source_sha256": "6818eeadd04213e2027c4eda3147eb0149244d398a4c852a480fd07c54dd9d2e",
        "line": 82,
        "family": "attribute_or_disclosure_or_distance_proxy",
        "setting_status": "not_selected_optional_alias_or_base; exact kwargs and eligibility not approved",
        "formula_roles_denominators": "See named reviewed contract when present; otherwise pending_full_setting_source_review",
        "runtime_leaf_registry_availability": "unverified_without_upstream_imports; base/intermediate aliases not necessarily accepted by get_subclasses leaf registry",
        "actual_row_query_mia_equivalence": "not_established",
        "formal_dp": "not_established"
      },
      {
        "modality": "single_table",
        "public_alias": "CategoricalZeroCAP",
        "source": "sources/SDMetrics-0.29.0/sdmetrics/single_table/privacy/cap.py",
        "source_sha256": "6818eeadd04213e2027c4eda3147eb0149244d398a4c852a480fd07c54dd9d2e",
        "line": 195,
        "family": "attribute_or_disclosure_or_distance_proxy",
        "setting_status": "not_selected_optional_alias_or_base; exact kwargs and eligibility not approved",
        "formula_roles_denominators": "See named reviewed contract when present; otherwise pending_full_setting_source_review",
        "runtime_leaf_registry_availability": "unverified_without_upstream_imports; base/intermediate aliases not necessarily accepted by get_subclasses leaf registry",
        "actual_row_query_mia_equivalence": "not_established",
        "formal_dp": "not_established"
      },
      {
        "modality": "single_table",
        "public_alias": "CategoricalGeneralizedCAP",
        "source": "sources/SDMetrics-0.29.0/sdmetrics/single_table/privacy/cap.py",
        "source_sha256": "6818eeadd04213e2027c4eda3147eb0149244d398a4c852a480fd07c54dd9d2e",
        "line": 330,
        "family": "attribute_or_disclosure_or_distance_proxy",
        "setting_status": "not_selected_optional_alias_or_base; exact kwargs and eligibility not approved",
        "formula_roles_denominators": "See named reviewed contract when present; otherwise pending_full_setting_source_review",
        "runtime_leaf_registry_availability": "unverified_without_upstream_imports; base/intermediate aliases not necessarily accepted by get_subclasses leaf registry",
        "actual_row_query_mia_equivalence": "not_established",
        "formal_dp": "not_established"
      },
      {
        "modality": "single_table",
        "public_alias": "DisclosureProtection",
        "source": "sources/SDMetrics-0.29.0/sdmetrics/single_table/privacy/disclosure_protection.py",
        "source_sha256": "fc468a877d65f6b067507366f93841ba92669e6cce5a6595286e9fb17a5bdb1c",
        "line": 26,
        "family": "attribute_or_disclosure_or_distance_proxy",
        "setting_status": "not_selected_optional_alias_or_base; exact kwargs and eligibility not approved",
        "formula_roles_denominators": "See named reviewed contract when present; otherwise pending_full_setting_source_review",
        "runtime_leaf_registry_availability": "unverified_without_upstream_imports; base/intermediate aliases not necessarily accepted by get_subclasses leaf registry",
        "actual_row_query_mia_equivalence": "not_established",
        "formal_dp": "not_established"
      },
      {
        "modality": "single_table",
        "public_alias": "DisclosureProtectionEstimate",
        "source": "sources/SDMetrics-0.29.0/sdmetrics/single_table/privacy/disclosure_protection.py",
        "source_sha256": "fc468a877d65f6b067507366f93841ba92669e6cce5a6595286e9fb17a5bdb1c",
        "line": 302,
        "family": "attribute_or_disclosure_or_distance_proxy",
        "setting_status": "not_selected_optional_alias_or_base; exact kwargs and eligibility not approved",
        "formula_roles_denominators": "See named reviewed contract when present; otherwise pending_full_setting_source_review",
        "runtime_leaf_registry_availability": "unverified_without_upstream_imports; base/intermediate aliases not necessarily accepted by get_subclasses leaf registry",
        "actual_row_query_mia_equivalence": "not_established",
        "formal_dp": "not_established"
      },
      {
        "modality": "single_table",
        "public_alias": "NumericalMLP",
        "source": "sources/SDMetrics-0.29.0/sdmetrics/single_table/privacy/numerical_sklearn.py",
        "source_sha256": "cf84cedbbefc458a6b76857c570aacbe700d15588be457252b7750cd26f2f18e",
        "line": 120,
        "family": "attribute_or_disclosure_or_distance_proxy",
        "setting_status": "not_selected_optional_alias_or_base; exact kwargs and eligibility not approved",
        "formula_roles_denominators": "See named reviewed contract when present; otherwise pending_full_setting_source_review",
        "runtime_leaf_registry_availability": "unverified_without_upstream_imports; base/intermediate aliases not necessarily accepted by get_subclasses leaf registry",
        "actual_row_query_mia_equivalence": "not_established",
        "formal_dp": "not_established"
      },
      {
        "modality": "single_table",
        "public_alias": "NumericalLR",
        "source": "sources/SDMetrics-0.29.0/sdmetrics/single_table/privacy/numerical_sklearn.py",
        "source_sha256": "cf84cedbbefc458a6b76857c570aacbe700d15588be457252b7750cd26f2f18e",
        "line": 107,
        "family": "attribute_or_disclosure_or_distance_proxy",
        "setting_status": "not_selected_optional_alias_or_base; exact kwargs and eligibility not approved",
        "formula_roles_denominators": "See named reviewed contract when present; otherwise pending_full_setting_source_review",
        "runtime_leaf_registry_availability": "unverified_without_upstream_imports; base/intermediate aliases not necessarily accepted by get_subclasses leaf registry",
        "actual_row_query_mia_equivalence": "not_established",
        "formal_dp": "not_established"
      },
      {
        "modality": "single_table",
        "public_alias": "NumericalSVR",
        "source": "sources/SDMetrics-0.29.0/sdmetrics/single_table/privacy/numerical_sklearn.py",
        "source_sha256": "cf84cedbbefc458a6b76857c570aacbe700d15588be457252b7750cd26f2f18e",
        "line": 133,
        "family": "attribute_or_disclosure_or_distance_proxy",
        "setting_status": "not_selected_optional_alias_or_base; exact kwargs and eligibility not approved",
        "formula_roles_denominators": "See named reviewed contract when present; otherwise pending_full_setting_source_review",
        "runtime_leaf_registry_availability": "unverified_without_upstream_imports; base/intermediate aliases not necessarily accepted by get_subclasses leaf registry",
        "actual_row_query_mia_equivalence": "not_established",
        "formal_dp": "not_established"
      },
      {
        "modality": "single_table",
        "public_alias": "CategoricalKNN",
        "source": "sources/SDMetrics-0.29.0/sdmetrics/single_table/privacy/categorical_sklearn.py",
        "source_sha256": "2b9418b8052e18fe5da34fd5475d062db6bd3b95322a0273520e694a37a84225",
        "line": 204,
        "family": "attribute_or_disclosure_or_distance_proxy",
        "setting_status": "not_selected_optional_alias_or_base; exact kwargs and eligibility not approved",
        "formula_roles_denominators": "See named reviewed contract when present; otherwise pending_full_setting_source_review",
        "runtime_leaf_registry_availability": "unverified_without_upstream_imports; base/intermediate aliases not necessarily accepted by get_subclasses leaf registry",
        "actual_row_query_mia_equivalence": "not_established",
        "formal_dp": "not_established"
      },
      {
        "modality": "single_table",
        "public_alias": "CategoricalNB",
        "source": "sources/SDMetrics-0.29.0/sdmetrics/single_table/privacy/categorical_sklearn.py",
        "source_sha256": "2b9418b8052e18fe5da34fd5475d062db6bd3b95322a0273520e694a37a84225",
        "line": 185,
        "family": "attribute_or_disclosure_or_distance_proxy",
        "setting_status": "not_selected_optional_alias_or_base; exact kwargs and eligibility not approved",
        "formula_roles_denominators": "See named reviewed contract when present; otherwise pending_full_setting_source_review",
        "runtime_leaf_registry_availability": "unverified_without_upstream_imports; base/intermediate aliases not necessarily accepted by get_subclasses leaf registry",
        "actual_row_query_mia_equivalence": "not_established",
        "formal_dp": "not_established"
      },
      {
        "modality": "single_table",
        "public_alias": "CategoricalRF",
        "source": "sources/SDMetrics-0.29.0/sdmetrics/single_table/privacy/categorical_sklearn.py",
        "source_sha256": "2b9418b8052e18fe5da34fd5475d062db6bd3b95322a0273520e694a37a84225",
        "line": 223,
        "family": "attribute_or_disclosure_or_distance_proxy",
        "setting_status": "not_selected_optional_alias_or_base; exact kwargs and eligibility not approved",
        "formula_roles_denominators": "See named reviewed contract when present; otherwise pending_full_setting_source_review",
        "runtime_leaf_registry_availability": "unverified_without_upstream_imports; base/intermediate aliases not necessarily accepted by get_subclasses leaf registry",
        "actual_row_query_mia_equivalence": "not_established",
        "formal_dp": "not_established"
      },
      {
        "modality": "single_table",
        "public_alias": "CategoricalSVM",
        "source": "sources/SDMetrics-0.29.0/sdmetrics/single_table/privacy/categorical_sklearn.py",
        "source_sha256": "2b9418b8052e18fe5da34fd5475d062db6bd3b95322a0273520e694a37a84225",
        "line": 242,
        "family": "attribute_or_disclosure_or_distance_proxy",
        "setting_status": "not_selected_optional_alias_or_base; exact kwargs and eligibility not approved",
        "formula_roles_denominators": "See named reviewed contract when present; otherwise pending_full_setting_source_review",
        "runtime_leaf_registry_availability": "unverified_without_upstream_imports; base/intermediate aliases not necessarily accepted by get_subclasses leaf registry",
        "actual_row_query_mia_equivalence": "not_established",
        "formal_dp": "not_established"
      },
      {
        "modality": "single_table",
        "public_alias": "CategoricalPrivacyMetric",
        "source": "sources/SDMetrics-0.29.0/sdmetrics/single_table/privacy/base.py",
        "source_sha256": "22007aafc132fd7ddfcebb91f61d3d29b339edd19c6bb04f3071033274867b3f",
        "line": 24,
        "family": "attribute_or_disclosure_or_distance_proxy",
        "setting_status": "not_selected_optional_alias_or_base; exact kwargs and eligibility not approved",
        "formula_roles_denominators": "See named reviewed contract when present; otherwise pending_full_setting_source_review",
        "runtime_leaf_registry_availability": "unverified_without_upstream_imports; base/intermediate aliases not necessarily accepted by get_subclasses leaf registry",
        "actual_row_query_mia_equivalence": "not_established",
        "formal_dp": "not_established"
      },
      {
        "modality": "single_table",
        "public_alias": "NumericalPrivacyMetric",
        "source": "sources/SDMetrics-0.29.0/sdmetrics/single_table/privacy/base.py",
        "source_sha256": "22007aafc132fd7ddfcebb91f61d3d29b339edd19c6bb04f3071033274867b3f",
        "line": 179,
        "family": "attribute_or_disclosure_or_distance_proxy",
        "setting_status": "not_selected_optional_alias_or_base; exact kwargs and eligibility not approved",
        "formula_roles_denominators": "See named reviewed contract when present; otherwise pending_full_setting_source_review",
        "runtime_leaf_registry_availability": "unverified_without_upstream_imports; base/intermediate aliases not necessarily accepted by get_subclasses leaf registry",
        "actual_row_query_mia_equivalence": "not_established",
        "formal_dp": "not_established"
      },
      {
        "modality": "single_table",
        "public_alias": "CategoricalEnsemble",
        "source": "sources/SDMetrics-0.29.0/sdmetrics/single_table/privacy/ensemble.py",
        "source_sha256": "0cd921b8cda7f528e62fb2ff4caaf6781ff635940b634a6a5cc77ea7c9d18874",
        "line": 46,
        "family": "attribute_or_disclosure_or_distance_proxy",
        "setting_status": "not_selected_optional_alias_or_base; exact kwargs and eligibility not approved",
        "formula_roles_denominators": "See named reviewed contract when present; otherwise pending_full_setting_source_review",
        "runtime_leaf_registry_availability": "unverified_without_upstream_imports; base/intermediate aliases not necessarily accepted by get_subclasses leaf registry",
        "actual_row_query_mia_equivalence": "not_established",
        "formal_dp": "not_established"
      },
      {
        "modality": "single_table",
        "public_alias": "NumericalRadiusNearestNeighbor",
        "source": "sources/SDMetrics-0.29.0/sdmetrics/single_table/privacy/radius_nearest_neighbor.py",
        "source_sha256": "4bbda9621499c2f7715586d02de2ed2b2f282d216b9ec2bd96bfbc81dd396e25",
        "line": 126,
        "family": "attribute_or_disclosure_or_distance_proxy",
        "setting_status": "not_selected_optional_alias_or_base; exact kwargs and eligibility not approved",
        "formula_roles_denominators": "See named reviewed contract when present; otherwise pending_full_setting_source_review",
        "runtime_leaf_registry_availability": "unverified_without_upstream_imports; base/intermediate aliases not necessarily accepted by get_subclasses leaf registry",
        "actual_row_query_mia_equivalence": "not_established",
        "formal_dp": "not_established"
      },
      {
        "modality": "single_table",
        "public_alias": "ContingencySimilarity",
        "source": "sources/SDMetrics-0.29.0/sdmetrics/single_table/multi_column_pairs.py",
        "source_sha256": "d322693c644b088bb7f4a65cc24f2aa88603519f6917160bc93a9405530ba846",
        "line": 201,
        "family": "statistical_or_table_structure",
        "setting_status": "not_selected_optional_alias_or_base; exact kwargs and eligibility not approved",
        "formula_roles_denominators": "See named reviewed contract when present; otherwise pending_full_setting_source_review",
        "runtime_leaf_registry_availability": "unverified_without_upstream_imports; base/intermediate aliases not necessarily accepted by get_subclasses leaf registry",
        "actual_row_query_mia_equivalence": "not_established",
        "formal_dp": "not_established"
      },
      {
        "modality": "single_table",
        "public_alias": "CorrelationSimilarity",
        "source": "sources/SDMetrics-0.29.0/sdmetrics/single_table/multi_column_pairs.py",
        "source_sha256": "d322693c644b088bb7f4a65cc24f2aa88603519f6917160bc93a9405530ba846",
        "line": 226,
        "family": "statistical_or_table_structure",
        "setting_status": "not_selected_optional_alias_or_base; exact kwargs and eligibility not approved",
        "formula_roles_denominators": "See named reviewed contract when present; otherwise pending_full_setting_source_review",
        "runtime_leaf_registry_availability": "unverified_without_upstream_imports; base/intermediate aliases not necessarily accepted by get_subclasses leaf registry",
        "actual_row_query_mia_equivalence": "not_established",
        "formal_dp": "not_established"
      },
      {
        "modality": "single_table",
        "public_alias": "BoundaryAdherence",
        "source": "sources/SDMetrics-0.29.0/sdmetrics/single_table/multi_single_column.py",
        "source_sha256": "963ff32878d7b6300a945208d0dc742dbaccbbd9901b6739bc51d1132098a361",
        "line": 201,
        "family": "statistical_or_table_structure",
        "setting_status": "not_selected_optional_alias_or_base; exact kwargs and eligibility not approved",
        "formula_roles_denominators": "See named reviewed contract when present; otherwise pending_full_setting_source_review",
        "runtime_leaf_registry_availability": "unverified_without_upstream_imports; base/intermediate aliases not necessarily accepted by get_subclasses leaf registry",
        "actual_row_query_mia_equivalence": "not_established",
        "formal_dp": "not_established"
      },
      {
        "modality": "single_table",
        "public_alias": "CategoryCoverage",
        "source": "sources/SDMetrics-0.29.0/sdmetrics/single_table/multi_single_column.py",
        "source_sha256": "963ff32878d7b6300a945208d0dc742dbaccbbd9901b6739bc51d1132098a361",
        "line": 222,
        "family": "statistical_or_table_structure",
        "setting_status": "not_selected_optional_alias_or_base; exact kwargs and eligibility not approved",
        "formula_roles_denominators": "See named reviewed contract when present; otherwise pending_full_setting_source_review",
        "runtime_leaf_registry_availability": "unverified_without_upstream_imports; base/intermediate aliases not necessarily accepted by get_subclasses leaf registry",
        "actual_row_query_mia_equivalence": "not_established",
        "formal_dp": "not_established"
      },
      {
        "modality": "single_table",
        "public_alias": "MissingValueSimilarity",
        "source": "sources/SDMetrics-0.29.0/sdmetrics/single_table/multi_single_column.py",
        "source_sha256": "963ff32878d7b6300a945208d0dc742dbaccbbd9901b6739bc51d1132098a361",
        "line": 212,
        "family": "statistical_or_table_structure",
        "setting_status": "not_selected_optional_alias_or_base; exact kwargs and eligibility not approved",
        "formula_roles_denominators": "See named reviewed contract when present; otherwise pending_full_setting_source_review",
        "runtime_leaf_registry_availability": "unverified_without_upstream_imports; base/intermediate aliases not necessarily accepted by get_subclasses leaf registry",
        "actual_row_query_mia_equivalence": "not_established",
        "formal_dp": "not_established"
      },
      {
        "modality": "single_table",
        "public_alias": "StatisticSimilarity",
        "source": "sources/SDMetrics-0.29.0/sdmetrics/single_table/multi_single_column.py",
        "source_sha256": "963ff32878d7b6300a945208d0dc742dbaccbbd9901b6739bc51d1132098a361",
        "line": 191,
        "family": "statistical_or_table_structure",
        "setting_status": "not_selected_optional_alias_or_base; exact kwargs and eligibility not approved",
        "formula_roles_denominators": "See named reviewed contract when present; otherwise pending_full_setting_source_review",
        "runtime_leaf_registry_availability": "unverified_without_upstream_imports; base/intermediate aliases not necessarily accepted by get_subclasses leaf registry",
        "actual_row_query_mia_equivalence": "not_established",
        "formal_dp": "not_established"
      },
      {
        "modality": "single_table",
        "public_alias": "TVComplement",
        "source": "sources/SDMetrics-0.29.0/sdmetrics/single_table/multi_single_column.py",
        "source_sha256": "963ff32878d7b6300a945208d0dc742dbaccbbd9901b6739bc51d1132098a361",
        "line": 232,
        "family": "statistical_or_table_structure",
        "setting_status": "not_selected_optional_alias_or_base; exact kwargs and eligibility not approved",
        "formula_roles_denominators": "See named reviewed contract when present; otherwise pending_full_setting_source_review",
        "runtime_leaf_registry_availability": "unverified_without_upstream_imports; base/intermediate aliases not necessarily accepted by get_subclasses leaf registry",
        "actual_row_query_mia_equivalence": "not_established",
        "formal_dp": "not_established"
      },
      {
        "modality": "single_table",
        "public_alias": "RangeCoverage",
        "source": "sources/SDMetrics-0.29.0/sdmetrics/single_table/multi_single_column.py",
        "source_sha256": "963ff32878d7b6300a945208d0dc742dbaccbbd9901b6739bc51d1132098a361",
        "line": 242,
        "family": "statistical_or_table_structure",
        "setting_status": "not_selected_optional_alias_or_base; exact kwargs and eligibility not approved",
        "formula_roles_denominators": "See named reviewed contract when present; otherwise pending_full_setting_source_review",
        "runtime_leaf_registry_availability": "unverified_without_upstream_imports; base/intermediate aliases not necessarily accepted by get_subclasses leaf registry",
        "actual_row_query_mia_equivalence": "not_established",
        "formal_dp": "not_established"
      },
      {
        "modality": "single_table",
        "public_alias": "NewRowSynthesis",
        "source": "sources/SDMetrics-0.29.0/sdmetrics/single_table/new_row_synthesis.py",
        "source_sha256": "41b029846ea061945875f697b93dc2d7b2afaa5e0ecefcce23ccbc94b32524f5",
        "line": 14,
        "family": "row_reproduction_proxy",
        "setting_status": "not_selected_optional_alias_or_base; exact kwargs and eligibility not approved",
        "formula_roles_denominators": "See named reviewed contract when present; otherwise pending_full_setting_source_review",
        "runtime_leaf_registry_availability": "unverified_without_upstream_imports; base/intermediate aliases not necessarily accepted by get_subclasses leaf registry",
        "actual_row_query_mia_equivalence": "not_established",
        "formal_dp": "not_established"
      },
      {
        "modality": "single_table",
        "public_alias": "TableStructure",
        "source": "sources/SDMetrics-0.29.0/sdmetrics/single_table/table_structure.py",
        "source_sha256": "518b2d29b82200a73c93d55cdba595a0d22f02e5902c2e9dd8c9fcf39edbd03b",
        "line": 7,
        "family": "statistical_or_table_structure",
        "setting_status": "not_selected_optional_alias_or_base; exact kwargs and eligibility not approved",
        "formula_roles_denominators": "See named reviewed contract when present; otherwise pending_full_setting_source_review",
        "runtime_leaf_registry_availability": "unverified_without_upstream_imports; base/intermediate aliases not necessarily accepted by get_subclasses leaf registry",
        "actual_row_query_mia_equivalence": "not_established",
        "formal_dp": "not_established"
      },
      {
        "modality": "single_table",
        "public_alias": "DCRBaselineProtection",
        "source": "sources/SDMetrics-0.29.0/sdmetrics/single_table/privacy/dcr_baseline_protection.py",
        "source_sha256": "16980b5de40389b0b4032c527b27403a8490de78ab61f8752a986445b2d84d65",
        "line": 16,
        "family": "attribute_or_disclosure_or_distance_proxy",
        "setting_status": "not_selected_optional_alias_or_base; exact kwargs and eligibility not approved",
        "formula_roles_denominators": "See named reviewed contract when present; otherwise pending_full_setting_source_review",
        "runtime_leaf_registry_availability": "unverified_without_upstream_imports; base/intermediate aliases not necessarily accepted by get_subclasses leaf registry",
        "actual_row_query_mia_equivalence": "not_established",
        "formal_dp": "not_established"
      },
      {
        "modality": "single_table",
        "public_alias": "DCROverfittingProtection",
        "source": "sources/SDMetrics-0.29.0/sdmetrics/single_table/privacy/dcr_overfitting_protection.py",
        "source_sha256": "50171c33b477ac5e721d8b2b281de56b17c8b87aed7e7fce0397aae24fbe3e38",
        "line": 16,
        "family": "attribute_or_disclosure_or_distance_proxy",
        "setting_status": "not_selected_optional_alias_or_base; exact kwargs and eligibility not approved",
        "formula_roles_denominators": "See named reviewed contract when present; otherwise pending_full_setting_source_review",
        "runtime_leaf_registry_availability": "unverified_without_upstream_imports; base/intermediate aliases not necessarily accepted by get_subclasses leaf registry",
        "actual_row_query_mia_equivalence": "not_established",
        "formal_dp": "not_established"
      },
      {
        "modality": "single_table",
        "public_alias": "EqualizedOddsImprovement",
        "source": "sources/SDMetrics-0.29.0/sdmetrics/single_table/equalized_odds.py",
        "source_sha256": "f18cc6e9443856593a4e948661b81d5e05433de198841d7011df339aa0aa1490",
        "line": 24,
        "family": "statistical_or_table_structure",
        "setting_status": "not_selected_optional_alias_or_base; exact kwargs and eligibility not approved",
        "formula_roles_denominators": "See named reviewed contract when present; otherwise pending_full_setting_source_review",
        "runtime_leaf_registry_availability": "unverified_without_upstream_imports; base/intermediate aliases not necessarily accepted by get_subclasses leaf registry",
        "actual_row_query_mia_equivalence": "not_established",
        "formal_dp": "not_established"
      },
      {
        "modality": "multi_table",
        "public_alias": "MultiTableMetric",
        "source": "sources/SDMetrics-0.29.0/sdmetrics/multi_table/base.py",
        "source_sha256": "956f9e39e22806e1a948b6302b6a636e7f35fb0830383ae171895790d1412314",
        "line": 6,
        "family": "statistical_or_table_structure",
        "setting_status": "not_selected_optional_alias_or_base; exact kwargs and eligibility not approved",
        "formula_roles_denominators": "See named reviewed contract when present; otherwise pending_full_setting_source_review",
        "runtime_leaf_registry_availability": "unverified_without_upstream_imports; base/intermediate aliases not necessarily accepted by get_subclasses leaf registry",
        "actual_row_query_mia_equivalence": "not_established",
        "formal_dp": "not_established"
      },
      {
        "modality": "multi_table",
        "public_alias": "DetectionMetric",
        "source": "sources/SDMetrics-0.29.0/sdmetrics/multi_table/detection/base.py",
        "source_sha256": "6658914fa78876cdda91e4a4b66dfb10cf42ba5a23d2694ea93517bbc4938d12",
        "line": 6,
        "family": "real_vs_synthetic_origin_detection",
        "setting_status": "not_selected_optional_alias_or_base; exact kwargs and eligibility not approved",
        "formula_roles_denominators": "See named reviewed contract when present; otherwise pending_full_setting_source_review",
        "runtime_leaf_registry_availability": "unverified_without_upstream_imports; base/intermediate aliases not necessarily accepted by get_subclasses leaf registry",
        "actual_row_query_mia_equivalence": "not_established",
        "formal_dp": "not_established"
      },
      {
        "modality": "multi_table",
        "public_alias": "ParentChildDetectionMetric",
        "source": "sources/SDMetrics-0.29.0/sdmetrics/multi_table/detection/parent_child.py",
        "source_sha256": "8faa398065da5020ef53260a3db9e2ffecca92ceac1fd8674f1c9c774ae82107",
        "line": 11,
        "family": "real_vs_synthetic_origin_detection",
        "setting_status": "not_selected_optional_alias_or_base; exact kwargs and eligibility not approved",
        "formula_roles_denominators": "See named reviewed contract when present; otherwise pending_full_setting_source_review",
        "runtime_leaf_registry_availability": "unverified_without_upstream_imports; base/intermediate aliases not necessarily accepted by get_subclasses leaf registry",
        "actual_row_query_mia_equivalence": "not_established",
        "formal_dp": "not_established"
      },
      {
        "modality": "multi_table",
        "public_alias": "LogisticParentChildDetection",
        "source": "sources/SDMetrics-0.29.0/sdmetrics/multi_table/detection/parent_child.py",
        "source_sha256": "8faa398065da5020ef53260a3db9e2ffecca92ceac1fd8674f1c9c774ae82107",
        "line": 114,
        "family": "real_vs_synthetic_origin_detection",
        "setting_status": "not_selected_optional_alias_or_base; exact kwargs and eligibility not approved",
        "formula_roles_denominators": "See named reviewed contract when present; otherwise pending_full_setting_source_review",
        "runtime_leaf_registry_availability": "unverified_without_upstream_imports; base/intermediate aliases not necessarily accepted by get_subclasses leaf registry",
        "actual_row_query_mia_equivalence": "not_established",
        "formal_dp": "not_established"
      },
      {
        "modality": "multi_table",
        "public_alias": "SVCParentChildDetection",
        "source": "sources/SDMetrics-0.29.0/sdmetrics/multi_table/detection/parent_child.py",
        "source_sha256": "8faa398065da5020ef53260a3db9e2ffecca92ceac1fd8674f1c9c774ae82107",
        "line": 120,
        "family": "real_vs_synthetic_origin_detection",
        "setting_status": "not_selected_optional_alias_or_base; exact kwargs and eligibility not approved",
        "formula_roles_denominators": "See named reviewed contract when present; otherwise pending_full_setting_source_review",
        "runtime_leaf_registry_availability": "unverified_without_upstream_imports; base/intermediate aliases not necessarily accepted by get_subclasses leaf registry",
        "actual_row_query_mia_equivalence": "not_established",
        "formal_dp": "not_established"
      },
      {
        "modality": "multi_table",
        "public_alias": "BNLikelihood",
        "source": "sources/SDMetrics-0.29.0/sdmetrics/multi_table/multi_single_table.py",
        "source_sha256": "87b82d7c82565f8767589ce260cae4332fb0b57e85de02336205db020c58f93b",
        "line": 263,
        "family": "statistical_or_table_structure",
        "setting_status": "not_selected_optional_alias_or_base; exact kwargs and eligibility not approved",
        "formula_roles_denominators": "See named reviewed contract when present; otherwise pending_full_setting_source_review",
        "runtime_leaf_registry_availability": "unverified_without_upstream_imports; base/intermediate aliases not necessarily accepted by get_subclasses leaf registry",
        "actual_row_query_mia_equivalence": "not_established",
        "formal_dp": "not_established"
      },
      {
        "modality": "multi_table",
        "public_alias": "BNLogLikelihood",
        "source": "sources/SDMetrics-0.29.0/sdmetrics/multi_table/multi_single_table.py",
        "source_sha256": "87b82d7c82565f8767589ce260cae4332fb0b57e85de02336205db020c58f93b",
        "line": 275,
        "family": "statistical_or_table_structure",
        "setting_status": "not_selected_optional_alias_or_base; exact kwargs and eligibility not approved",
        "formula_roles_denominators": "See named reviewed contract when present; otherwise pending_full_setting_source_review",
        "runtime_leaf_registry_availability": "unverified_without_upstream_imports; base/intermediate aliases not necessarily accepted by get_subclasses leaf registry",
        "actual_row_query_mia_equivalence": "not_established",
        "formal_dp": "not_established"
      },
      {
        "modality": "multi_table",
        "public_alias": "CSTest",
        "source": "sources/SDMetrics-0.29.0/sdmetrics/multi_table/multi_single_table.py",
        "source_sha256": "87b82d7c82565f8767589ce260cae4332fb0b57e85de02336205db020c58f93b",
        "line": 191,
        "family": "statistical_or_table_structure",
        "setting_status": "not_selected_optional_alias_or_base; exact kwargs and eligibility not approved",
        "formula_roles_denominators": "See named reviewed contract when present; otherwise pending_full_setting_source_review",
        "runtime_leaf_registry_availability": "unverified_without_upstream_imports; base/intermediate aliases not necessarily accepted by get_subclasses leaf registry",
        "actual_row_query_mia_equivalence": "not_established",
        "formal_dp": "not_established"
      },
      {
        "modality": "multi_table",
        "public_alias": "KSComplement",
        "source": "sources/SDMetrics-0.29.0/sdmetrics/multi_table/multi_single_table.py",
        "source_sha256": "87b82d7c82565f8767589ce260cae4332fb0b57e85de02336205db020c58f93b",
        "line": 197,
        "family": "statistical_or_table_structure",
        "setting_status": "not_selected_optional_alias_or_base; exact kwargs and eligibility not approved",
        "formula_roles_denominators": "See named reviewed contract when present; otherwise pending_full_setting_source_review",
        "runtime_leaf_registry_availability": "unverified_without_upstream_imports; base/intermediate aliases not necessarily accepted by get_subclasses leaf registry",
        "actual_row_query_mia_equivalence": "not_established",
        "formal_dp": "not_established"
      },
      {
        "modality": "multi_table",
        "public_alias": "LogisticDetection",
        "source": "sources/SDMetrics-0.29.0/sdmetrics/multi_table/multi_single_table.py",
        "source_sha256": "87b82d7c82565f8767589ce260cae4332fb0b57e85de02336205db020c58f93b",
        "line": 251,
        "family": "statistical_or_table_structure",
        "setting_status": "not_selected_optional_alias_or_base; exact kwargs and eligibility not approved",
        "formula_roles_denominators": "See named reviewed contract when present; otherwise pending_full_setting_source_review",
        "runtime_leaf_registry_availability": "unverified_without_upstream_imports; base/intermediate aliases not necessarily accepted by get_subclasses leaf registry",
        "actual_row_query_mia_equivalence": "not_established",
        "formal_dp": "not_established"
      },
      {
        "modality": "multi_table",
        "public_alias": "SVCDetection",
        "source": "sources/SDMetrics-0.29.0/sdmetrics/multi_table/multi_single_table.py",
        "source_sha256": "87b82d7c82565f8767589ce260cae4332fb0b57e85de02336205db020c58f93b",
        "line": 257,
        "family": "statistical_or_table_structure",
        "setting_status": "not_selected_optional_alias_or_base; exact kwargs and eligibility not approved",
        "formula_roles_denominators": "See named reviewed contract when present; otherwise pending_full_setting_source_review",
        "runtime_leaf_registry_availability": "unverified_without_upstream_imports; base/intermediate aliases not necessarily accepted by get_subclasses leaf registry",
        "actual_row_query_mia_equivalence": "not_established",
        "formal_dp": "not_established"
      },
      {
        "modality": "multi_table",
        "public_alias": "MultiSingleTableMetric",
        "source": "sources/SDMetrics-0.29.0/sdmetrics/multi_table/multi_single_table.py",
        "source_sha256": "87b82d7c82565f8767589ce260cae4332fb0b57e85de02336205db020c58f93b",
        "line": 16,
        "family": "statistical_or_table_structure",
        "setting_status": "not_selected_optional_alias_or_base; exact kwargs and eligibility not approved",
        "formula_roles_denominators": "See named reviewed contract when present; otherwise pending_full_setting_source_review",
        "runtime_leaf_registry_availability": "unverified_without_upstream_imports; base/intermediate aliases not necessarily accepted by get_subclasses leaf registry",
        "actual_row_query_mia_equivalence": "not_established",
        "formal_dp": "not_established"
      },
      {
        "modality": "multi_table",
        "public_alias": "CardinalityShapeSimilarity",
        "source": "sources/SDMetrics-0.29.0/sdmetrics/multi_table/statistical/cardinality_shape_similarity.py",
        "source_sha256": "6e3530c7ffb4a5f640f33f19698a48a922dcdd67dbe3d97477a62ba1c4466745",
        "line": 14,
        "family": "statistical_or_table_structure",
        "setting_status": "not_selected_optional_alias_or_base; exact kwargs and eligibility not approved",
        "formula_roles_denominators": "See named reviewed contract when present; otherwise pending_full_setting_source_review",
        "runtime_leaf_registry_availability": "unverified_without_upstream_imports; base/intermediate aliases not necessarily accepted by get_subclasses leaf registry",
        "actual_row_query_mia_equivalence": "not_established",
        "formal_dp": "not_established"
      },
      {
        "modality": "multi_table",
        "public_alias": "CardinalityStatisticSimilarity",
        "source": "sources/SDMetrics-0.29.0/sdmetrics/multi_table/statistical/cardinality_statistic_similarity.py",
        "source_sha256": "443f730216eeb92b7e22c3bdd33f01da3ef69236b33837cddd349737e7bc2224",
        "line": 14,
        "family": "statistical_or_table_structure",
        "setting_status": "not_selected_optional_alias_or_base; exact kwargs and eligibility not approved",
        "formula_roles_denominators": "See named reviewed contract when present; otherwise pending_full_setting_source_review",
        "runtime_leaf_registry_availability": "unverified_without_upstream_imports; base/intermediate aliases not necessarily accepted by get_subclasses leaf registry",
        "actual_row_query_mia_equivalence": "not_established",
        "formal_dp": "not_established"
      },
      {
        "modality": "multi_table",
        "public_alias": "BoundaryAdherence",
        "source": "sources/SDMetrics-0.29.0/sdmetrics/multi_table/multi_single_table.py",
        "source_sha256": "87b82d7c82565f8767589ce260cae4332fb0b57e85de02336205db020c58f93b",
        "line": 209,
        "family": "statistical_or_table_structure",
        "setting_status": "not_selected_optional_alias_or_base; exact kwargs and eligibility not approved",
        "formula_roles_denominators": "See named reviewed contract when present; otherwise pending_full_setting_source_review",
        "runtime_leaf_registry_availability": "unverified_without_upstream_imports; base/intermediate aliases not necessarily accepted by get_subclasses leaf registry",
        "actual_row_query_mia_equivalence": "not_established",
        "formal_dp": "not_established"
      },
      {
        "modality": "multi_table",
        "public_alias": "CategoryCoverage",
        "source": "sources/SDMetrics-0.29.0/sdmetrics/multi_table/multi_single_table.py",
        "source_sha256": "87b82d7c82565f8767589ce260cae4332fb0b57e85de02336205db020c58f93b",
        "line": 221,
        "family": "statistical_or_table_structure",
        "setting_status": "not_selected_optional_alias_or_base; exact kwargs and eligibility not approved",
        "formula_roles_denominators": "See named reviewed contract when present; otherwise pending_full_setting_source_review",
        "runtime_leaf_registry_availability": "unverified_without_upstream_imports; base/intermediate aliases not necessarily accepted by get_subclasses leaf registry",
        "actual_row_query_mia_equivalence": "not_established",
        "formal_dp": "not_established"
      },
      {
        "modality": "multi_table",
        "public_alias": "CorrelationSimilarity",
        "source": "sources/SDMetrics-0.29.0/sdmetrics/multi_table/multi_single_table.py",
        "source_sha256": "87b82d7c82565f8767589ce260cae4332fb0b57e85de02336205db020c58f93b",
        "line": 239,
        "family": "statistical_or_table_structure",
        "setting_status": "not_selected_optional_alias_or_base; exact kwargs and eligibility not approved",
        "formula_roles_denominators": "See named reviewed contract when present; otherwise pending_full_setting_source_review",
        "runtime_leaf_registry_availability": "unverified_without_upstream_imports; base/intermediate aliases not necessarily accepted by get_subclasses leaf registry",
        "actual_row_query_mia_equivalence": "not_established",
        "formal_dp": "not_established"
      },
      {
        "modality": "multi_table",
        "public_alias": "ContingencySimilarity",
        "source": "sources/SDMetrics-0.29.0/sdmetrics/multi_table/multi_single_table.py",
        "source_sha256": "87b82d7c82565f8767589ce260cae4332fb0b57e85de02336205db020c58f93b",
        "line": 245,
        "family": "statistical_or_table_structure",
        "setting_status": "not_selected_optional_alias_or_base; exact kwargs and eligibility not approved",
        "formula_roles_denominators": "See named reviewed contract when present; otherwise pending_full_setting_source_review",
        "runtime_leaf_registry_availability": "unverified_without_upstream_imports; base/intermediate aliases not necessarily accepted by get_subclasses leaf registry",
        "actual_row_query_mia_equivalence": "not_established",
        "formal_dp": "not_established"
      },
      {
        "modality": "multi_table",
        "public_alias": "MissingValueSimilarity",
        "source": "sources/SDMetrics-0.29.0/sdmetrics/multi_table/multi_single_table.py",
        "source_sha256": "87b82d7c82565f8767589ce260cae4332fb0b57e85de02336205db020c58f93b",
        "line": 215,
        "family": "statistical_or_table_structure",
        "setting_status": "not_selected_optional_alias_or_base; exact kwargs and eligibility not approved",
        "formula_roles_denominators": "See named reviewed contract when present; otherwise pending_full_setting_source_review",
        "runtime_leaf_registry_availability": "unverified_without_upstream_imports; base/intermediate aliases not necessarily accepted by get_subclasses leaf registry",
        "actual_row_query_mia_equivalence": "not_established",
        "formal_dp": "not_established"
      },
      {
        "modality": "multi_table",
        "public_alias": "StatisticSimilarity",
        "source": "sources/SDMetrics-0.29.0/sdmetrics/multi_table/multi_single_table.py",
        "source_sha256": "87b82d7c82565f8767589ce260cae4332fb0b57e85de02336205db020c58f93b",
        "line": 203,
        "family": "statistical_or_table_structure",
        "setting_status": "not_selected_optional_alias_or_base; exact kwargs and eligibility not approved",
        "formula_roles_denominators": "See named reviewed contract when present; otherwise pending_full_setting_source_review",
        "runtime_leaf_registry_availability": "unverified_without_upstream_imports; base/intermediate aliases not necessarily accepted by get_subclasses leaf registry",
        "actual_row_query_mia_equivalence": "not_established",
        "formal_dp": "not_established"
      },
      {
        "modality": "multi_table",
        "public_alias": "TVComplement",
        "source": "sources/SDMetrics-0.29.0/sdmetrics/multi_table/multi_single_table.py",
        "source_sha256": "87b82d7c82565f8767589ce260cae4332fb0b57e85de02336205db020c58f93b",
        "line": 227,
        "family": "statistical_or_table_structure",
        "setting_status": "not_selected_optional_alias_or_base; exact kwargs and eligibility not approved",
        "formula_roles_denominators": "See named reviewed contract when present; otherwise pending_full_setting_source_review",
        "runtime_leaf_registry_availability": "unverified_without_upstream_imports; base/intermediate aliases not necessarily accepted by get_subclasses leaf registry",
        "actual_row_query_mia_equivalence": "not_established",
        "formal_dp": "not_established"
      },
      {
        "modality": "multi_table",
        "public_alias": "RangeCoverage",
        "source": "sources/SDMetrics-0.29.0/sdmetrics/multi_table/multi_single_table.py",
        "source_sha256": "87b82d7c82565f8767589ce260cae4332fb0b57e85de02336205db020c58f93b",
        "line": 233,
        "family": "statistical_or_table_structure",
        "setting_status": "not_selected_optional_alias_or_base; exact kwargs and eligibility not approved",
        "formula_roles_denominators": "See named reviewed contract when present; otherwise pending_full_setting_source_review",
        "runtime_leaf_registry_availability": "unverified_without_upstream_imports; base/intermediate aliases not necessarily accepted by get_subclasses leaf registry",
        "actual_row_query_mia_equivalence": "not_established",
        "formal_dp": "not_established"
      },
      {
        "modality": "multi_table",
        "public_alias": "NewRowSynthesis",
        "source": "sources/SDMetrics-0.29.0/sdmetrics/multi_table/multi_single_table.py",
        "source_sha256": "87b82d7c82565f8767589ce260cae4332fb0b57e85de02336205db020c58f93b",
        "line": 269,
        "family": "statistical_or_table_structure",
        "setting_status": "not_selected_optional_alias_or_base; exact kwargs and eligibility not approved",
        "formula_roles_denominators": "See named reviewed contract when present; otherwise pending_full_setting_source_review",
        "runtime_leaf_registry_availability": "unverified_without_upstream_imports; base/intermediate aliases not necessarily accepted by get_subclasses leaf registry",
        "actual_row_query_mia_equivalence": "not_established",
        "formal_dp": "not_established"
      },
      {
        "modality": "timeseries",
        "public_alias": "TimeSeriesMetric",
        "source": "sources/SDMetrics-0.29.0/sdmetrics/timeseries/base.py",
        "source_sha256": "66a070afd28bcc9edd0193f6912b4ffa7fd0c8412fe4193fa75e9c881c41414c",
        "line": 10,
        "family": "statistical_or_table_structure",
        "setting_status": "not_selected_optional_alias_or_base; exact kwargs and eligibility not approved",
        "formula_roles_denominators": "See named reviewed contract when present; otherwise pending_full_setting_source_review",
        "runtime_leaf_registry_availability": "unverified_without_upstream_imports; base/intermediate aliases not necessarily accepted by get_subclasses leaf registry",
        "actual_row_query_mia_equivalence": "not_established",
        "formal_dp": "not_established"
      },
      {
        "modality": "timeseries",
        "public_alias": "TimeSeriesDetectionMetric",
        "source": "sources/SDMetrics-0.29.0/sdmetrics/timeseries/detection.py",
        "source_sha256": "ebe9c437a4df5f792086c02aaba446c479c4dc5be90d4ea8d16a465b5a629c9d",
        "line": 14,
        "family": "real_vs_synthetic_origin_detection",
        "setting_status": "not_selected_optional_alias_or_base; exact kwargs and eligibility not approved",
        "formula_roles_denominators": "See named reviewed contract when present; otherwise pending_full_setting_source_review",
        "runtime_leaf_registry_availability": "unverified_without_upstream_imports; base/intermediate aliases not necessarily accepted by get_subclasses leaf registry",
        "actual_row_query_mia_equivalence": "not_established",
        "formal_dp": "not_established"
      },
      {
        "modality": "timeseries",
        "public_alias": "LSTMDetection",
        "source": "sources/SDMetrics-0.29.0/sdmetrics/timeseries/detection.py",
        "source_sha256": "ebe9c437a4df5f792086c02aaba446c479c4dc5be90d4ea8d16a465b5a629c9d",
        "line": 119,
        "family": "real_vs_synthetic_origin_detection",
        "setting_status": "not_selected_optional_alias_or_base; exact kwargs and eligibility not approved",
        "formula_roles_denominators": "See named reviewed contract when present; otherwise pending_full_setting_source_review",
        "runtime_leaf_registry_availability": "unverified_without_upstream_imports; base/intermediate aliases not necessarily accepted by get_subclasses leaf registry",
        "actual_row_query_mia_equivalence": "not_established",
        "formal_dp": "not_established"
      },
      {
        "modality": "timeseries",
        "public_alias": "LSTMClassifierEfficacy",
        "source": "sources/SDMetrics-0.29.0/sdmetrics/timeseries/efficacy/classification.py",
        "source_sha256": "cf8ddf5bcc46da69adbda58313a7dc42bae87906ba32fab6b60a8c1ea03690a0",
        "line": 11,
        "family": "declared_target_prediction_efficacy",
        "setting_status": "not_selected_optional_alias_or_base; exact kwargs and eligibility not approved",
        "formula_roles_denominators": "See named reviewed contract when present; otherwise pending_full_setting_source_review",
        "runtime_leaf_registry_availability": "unverified_without_upstream_imports; base/intermediate aliases not necessarily accepted by get_subclasses leaf registry",
        "actual_row_query_mia_equivalence": "not_established",
        "formal_dp": "not_established"
      }
    ]
  },
  "sdgym_all_acquired_source_refs": {
    "schema_version": "zoo-primary-source-byte-inventory-v1",
    "interpreter": "3.11.11 (main, Mar 17 2025, 21:02:09) [Clang 20.1.0 ]",
    "ast_module": "private inspection backend locator omitted; exact bytes pinned in review evidence",
    "source_count": 206,
    "raw_archive_member_equalities": "pass2",
    "sources": [
      {
        "path": "sources/SDGym-0.15.1/DATASETS.md",
        "sha256": "1dc34616fbf65931533b3b51a22d9c9ef0a915945de39b2d3e07450f74c79f37",
        "bytes": 4829,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/DATASETS.md",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDGym-0.15.1/LICENSE",
        "sha256": "c18925cb27ffa394f92bdd02cab46d6f40a90c2a7519d5b4e000943acd6e2934",
        "bytes": 4924,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/LICENSE",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDGym-0.15.1/README.md",
        "sha256": "ff81747c94cbfe20be50bcbdb0f308c9d3e2f94198d0a73e5c1b79c8b0dc43b0",
        "bytes": 5710,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/README.md",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDGym-0.15.1/latest_requirements.txt",
        "sha256": "7b8929e85452e9a77571543529bfefee53c3fe79f36497745958cb361dc491dc",
        "bytes": 221,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/latest_requirements.txt",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDGym-0.15.1/pyproject.toml",
        "sha256": "2d48de411bf6a0692aac6e266e130902e75c3541befd65614665ca5858223a17",
        "bytes": 7150,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/pyproject.toml",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDGym-0.15.1/sdgym/__init__.py",
        "sha256": "1a9b707a26051b8edd84e43e0a38d1c2fd428e4c2b65bb8b3010056134609b79",
        "bytes": 1394,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/sdgym/__init__.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": []
      },
      {
        "path": "sources/SDGym-0.15.1/sdgym/_benchmark/__init__.py",
        "sha256": "b8e1dde3f368bd23b76cf718909cc74954c786de43bca2490c41991441345b38",
        "bytes": 42,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/sdgym/_benchmark/__init__.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": []
      },
      {
        "path": "sources/SDGym-0.15.1/sdgym/_benchmark/benchmark.py",
        "sha256": "7290b030da4343e911045f67ddbf1c47258c3acca67267ab65ca261c7d61f4c9",
        "bytes": 17582,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/sdgym/_benchmark/benchmark.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "_make_instance_name",
            "line": 26,
            "end_line": 29
          },
          {
            "name": "_get_logs_s3_uri",
            "line": 32,
            "end_line": 47
          },
          {
            "name": "_prepare_script_content",
            "line": 50,
            "end_line": 70
          },
          {
            "name": "_terminate_instance",
            "line": 73,
            "end_line": 104
          },
          {
            "name": "_gpu_wait_block",
            "line": 107,
            "end_line": 119
          },
          {
            "name": "_upload_logs",
            "line": 122,
            "end_line": 133
          },
          {
            "name": "_get_user_data_script",
            "line": 136,
            "end_line": 223
          },
          {
            "name": "_run_on_gcp",
            "line": 226,
            "end_line": 349
          },
          {
            "name": "_benchmark_compute_gcp",
            "line": 352,
            "end_line": 417
          },
          {
            "name": "_benchmark_single_table_compute_gcp",
            "line": 420,
            "end_line": 476
          },
          {
            "name": "_benchmark_multi_table_compute_gcp",
            "line": 479,
            "end_line": 532
          }
        ]
      },
      {
        "path": "sources/SDGym-0.15.1/sdgym/_benchmark/credentials_utils.py",
        "sha256": "2598dafe5f715e0dd74f35ccef30da78385dda8ccfb93ba16e4d7f917456aaa4",
        "bytes": 582,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/sdgym/_benchmark/credentials_utils.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "sdv_install_cmd",
            "line": 4,
            "end_line": 17
          }
        ]
      },
      {
        "path": "sources/SDGym-0.15.1/sdgym/_benchmark_launcher/__init__.py",
        "sha256": "989d64c10cf321c3a2a8ead067ddb6101a0c1848b8e025bf54fe80613c081f2f",
        "bytes": 232,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/sdgym/_benchmark_launcher/__init__.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": []
      },
      {
        "path": "sources/SDGym-0.15.1/sdgym/_benchmark_launcher/_instance_manager.py",
        "sha256": "aa62b777efc45af00bf59a226bd4590c0ddb9c553b51926af88334e10e4140d0",
        "bytes": 4396,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/sdgym/_benchmark_launcher/_instance_manager.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "BaseInstanceManager",
            "line": 12,
            "end_line": 25
          },
          {
            "name": "GCPInstanceManager",
            "line": 28,
            "end_line": 115
          }
        ]
      },
      {
        "path": "sources/SDGym-0.15.1/sdgym/_benchmark_launcher/_storage_manager.py",
        "sha256": "42c875e59a4b45c7293932dedc1636f5e98fa0b661ba6159278d1b24bb0f4eb0",
        "bytes": 6380,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/sdgym/_benchmark_launcher/_storage_manager.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "_validate_s3_output_destinations",
            "line": 14,
            "end_line": 21
          },
          {
            "name": "BaseStorageManager",
            "line": 24,
            "end_line": 65
          },
          {
            "name": "S3StorageManager",
            "line": 68,
            "end_line": 175
          }
        ]
      },
      {
        "path": "sources/SDGym-0.15.1/sdgym/_benchmark_launcher/_validation.py",
        "sha256": "1666717a3886a07bf67c887da5f067c3fb572f63694ce030d3fbc86402e41373",
        "bytes": 7627,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/sdgym/_benchmark_launcher/_validation.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "_as_errors",
            "line": 18,
            "end_line": 24
          },
          {
            "name": "_format_sectioned_errors",
            "line": 27,
            "end_line": 37
          },
          {
            "name": "_validate_structure",
            "line": 40,
            "end_line": 68
          },
          {
            "name": "_validate_compute_canonical",
            "line": 71,
            "end_line": 81
          },
          {
            "name": "_validate_compute",
            "line": 84,
            "end_line": 89
          },
          {
            "name": "_validate_method_params",
            "line": 92,
            "end_line": 115
          },
          {
            "name": "_validate_instance_jobs",
            "line": 118,
            "end_line": 168
          },
          {
            "name": "_validate_aws_credentials",
            "line": 171,
            "end_line": 183
          },
          {
            "name": "_validate_sdv_enterprise_credentials",
            "line": 186,
            "end_line": 202
          },
          {
            "name": "_validate_gcp_credentials",
            "line": 205,
            "end_line": 216
          },
          {
            "name": "_validate_resolved_credentials",
            "line": 219,
            "end_line": 225
          },
          {
            "name": "_validate_credentials",
            "line": 228,
            "end_line": 233
          }
        ]
      },
      {
        "path": "sources/SDGym-0.15.1/sdgym/_benchmark_launcher/benchmark_base.yaml",
        "sha256": "94b41a5658638a00fd7995d4467904c1d3247daf50cc11ecb983abbf36fe2715",
        "bytes": 392,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/sdgym/_benchmark_launcher/benchmark_base.yaml",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDGym-0.15.1/sdgym/_benchmark_launcher/benchmark_config.py",
        "sha256": "b1512e3e9cb76bf44c184a9717e631f0da84725dd80e94d3b564a56eb03f71a5",
        "bytes": 4487,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/sdgym/_benchmark_launcher/benchmark_config.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "BenchmarkConfig",
            "line": 20,
            "end_line": 120
          }
        ]
      },
      {
        "path": "sources/SDGym-0.15.1/sdgym/_benchmark_launcher/benchmark_launcher.py",
        "sha256": "83852269414d4c67ab13707629bbc2ea0b816e7edf6b549e864c39ec42d1e09c",
        "bytes": 22380,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/sdgym/_benchmark_launcher/benchmark_launcher.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "BenchmarkLauncher",
            "line": 28,
            "end_line": 531
          }
        ]
      },
      {
        "path": "sources/SDGym-0.15.1/sdgym/_benchmark_launcher/script.py",
        "sha256": "69039d2328bdf4f6a0ca4d3c6de90ad8221134c878c9dedbb7feb300e4c2770f",
        "bytes": 6476,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/sdgym/_benchmark_launcher/script.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "_parse_args",
            "line": 15,
            "end_line": 59
          },
          {
            "name": "_validate_args",
            "line": 62,
            "end_line": 93
          },
          {
            "name": "_build_instance_jobs",
            "line": 96,
            "end_line": 105
          },
          {
            "name": "_get_default_datasets_and_synthesizers",
            "line": 108,
            "end_line": 117
          },
          {
            "name": "build_dict_from_args",
            "line": 120,
            "end_line": 146
          },
          {
            "name": "build_config_from_args",
            "line": 149,
            "end_line": 155
          },
          {
            "name": "launch_from_args",
            "line": 158,
            "end_line": 189
          }
        ]
      },
      {
        "path": "sources/SDGym-0.15.1/sdgym/_benchmark_launcher/utils.py",
        "sha256": "4385c3db4d4bc41e64374445c7eafff075f3c3efd232bc1cbd0ad6b8812e1465",
        "bytes": 13042,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/sdgym/_benchmark_launcher/utils.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "_resolve_compute_gcp",
            "line": 173,
            "end_line": 180
          },
          {
            "name": "resolve_compute",
            "line": 183,
            "end_line": 189
          },
          {
            "name": "_get_modality_config",
            "line": 192,
            "end_line": 203
          },
          {
            "name": "_load_merged_modality_config",
            "line": 206,
            "end_line": 210
          },
          {
            "name": "_resolve_modality_config",
            "line": 213,
            "end_line": 216
          },
          {
            "name": "_resolve_datasets",
            "line": 219,
            "end_line": 235
          },
          {
            "name": "_load_yaml_resource",
            "line": 238,
            "end_line": 241
          },
          {
            "name": "_env",
            "line": 244,
            "end_line": 249
          },
          {
            "name": "_deep_merge",
            "line": 252,
            "end_line": 262
          },
          {
            "name": "generate_ids",
            "line": 265,
            "end_line": 280
          },
          {
            "name": "_load_json_file",
            "line": 283,
            "end_line": 286
          },
          {
            "name": "_get_gcp_credentials_from_env",
            "line": 289,
            "end_line": 299
          },
          {
            "name": "_get_env_credentials",
            "line": 302,
            "end_line": 308
          },
          {
            "name": "_lowercase_keys",
            "line": 311,
            "end_line": 315
          },
          {
            "name": "resolve_credentials",
            "line": 318,
            "end_line": 332
          },
          {
            "name": "_add_dataset_suffix",
            "line": 335,
            "end_line": 338
          },
          {
            "name": "_get_top_folder_prefix",
            "line": 341,
            "end_line": 346
          },
          {
            "name": "_get_synthetic_data_extension",
            "line": 349,
            "end_line": 351
          },
          {
            "name": "_build_s3_uri",
            "line": 354,
            "end_line": 357
          },
          {
            "name": "_build_job_artifact_keys",
            "line": 360,
            "end_line": 371
          },
          {
            "name": "_build_job_artifact_filepaths",
            "line": 374,
            "end_line": 393
          },
          {
            "name": "_build_instance_artifact_filepaths",
            "line": 396,
            "end_line": 408
          },
          {
            "name": "_build_job_output_destination",
            "line": 411,
            "end_line": 420
          },
          {
            "name": "_is_unique_string_list",
            "line": 423,
            "end_line": 428
          }
        ]
      },
      {
        "path": "sources/SDGym-0.15.1/sdgym/_dataset_utils.py",
        "sha256": "3b85def334d546776f412d118eb10cb6d53950e7f191539e520634c6070415f2",
        "bytes": 5709,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/sdgym/_dataset_utils.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "_parse_numeric_value",
            "line": 19,
            "end_line": 28
          },
          {
            "name": "_filter_columns",
            "line": 31,
            "end_line": 36
          },
          {
            "name": "_get_multi_table_dataset_subset",
            "line": 39,
            "end_line": 87
          },
          {
            "name": "_get_dataset_subset",
            "line": 90,
            "end_line": 129
          },
          {
            "name": "_read_zipped_data",
            "line": 132,
            "end_line": 143
          },
          {
            "name": "_read_csv_from_zip",
            "line": 146,
            "end_line": 149
          },
          {
            "name": "_read_metadata_json",
            "line": 152,
            "end_line": 156
          }
        ]
      },
      {
        "path": "sources/SDGym-0.15.1/sdgym/benchmark.py",
        "sha256": "d257508fcb7ceff3b0d2a1f8c33eba91a27aa07b1a9997dbce86062ea243e2cc",
        "bytes": 67621,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/sdgym/benchmark.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "DatasetInfo",
            "line": 116,
            "end_line": 123
          },
          {
            "name": "JobArgs",
            "line": 126,
            "end_line": 137
          },
          {
            "name": "_import_and_validate_synthesizers",
            "line": 140,
            "end_line": 196
          },
          {
            "name": "_get_metainfo_increment",
            "line": 199,
            "end_line": 233
          },
          {
            "name": "_setup_output_destination_aws",
            "line": 236,
            "end_line": 283
          },
          {
            "name": "_setup_output_destination",
            "line": 286,
            "end_line": 343
          },
          {
            "name": "_resolve_dataset",
            "line": 346,
            "end_line": 409
          },
          {
            "name": "_generate_job_args_list",
            "line": 412,
            "end_line": 472
          },
          {
            "name": "_synthesize",
            "line": 475,
            "end_line": 558
          },
          {
            "name": "_compute_scores",
            "line": 561,
            "end_line": 655
          },
          {
            "name": "_score",
            "line": 658,
            "end_line": 759
          },
          {
            "name": "multiprocessing_context",
            "line": 763,
            "end_line": 779
          },
          {
            "name": "_score_with_timeout",
            "line": 782,
            "end_line": 834
          },
          {
            "name": "_format_output",
            "line": 837,
            "end_line": 891
          },
          {
            "name": "_get_s3_client_from_result_writer",
            "line": 894,
            "end_line": 898
          },
          {
            "name": "_load_from_dataset_info",
            "line": 901,
            "end_line": 923
          },
          {
            "name": "_run_job",
            "line": 926,
            "end_line": 1001
          },
          {
            "name": "_run_jobs",
            "line": 1004,
            "end_line": 1023
          },
          {
            "name": "_get_empty_dataframe",
            "line": 1026,
            "end_line": 1054
          },
          {
            "name": "_check_write_permissions",
            "line": 1057,
            "end_line": 1068
          },
          {
            "name": "_validate_output_destination",
            "line": 1071,
            "end_line": 1090
          },
          {
            "name": "_write_metainfo_file",
            "line": 1093,
            "end_line": 1132
          },
          {
            "name": "_update_metainfo_file",
            "line": 1135,
            "end_line": 1139
          },
          {
            "name": "_ensure_uniform_included",
            "line": 1142,
            "end_line": 1152
          },
          {
            "name": "_fill_adjusted_scores_with_none",
            "line": 1155,
            "end_line": 1161
          },
          {
            "name": "_add_adjusted_scores",
            "line": 1164,
            "end_line": 1226
          },
          {
            "name": "benchmark_single_table",
            "line": 1229,
            "end_line": 1351
          },
          {
            "name": "_validate_aws_inputs",
            "line": 1354,
            "end_line": 1391
          },
          {
            "name": "_store_job_args_in_s3",
            "line": 1394,
            "end_line": 1415
          },
          {
            "name": "_get_s3_script_content",
            "line": 1418,
            "end_line": 1442
          },
          {
            "name": "_get_user_data_script",
            "line": 1445,
            "end_line": 1485
          },
          {
            "name": "_run_on_aws",
            "line": 1488,
            "end_line": 1542
          },
          {
            "name": "benchmark_single_table_aws",
            "line": 1545,
            "end_line": 1652
          },
          {
            "name": "benchmark_multi_table",
            "line": 1655,
            "end_line": 1767
          },
          {
            "name": "benchmark_multi_table_aws",
            "line": 1770,
            "end_line": 1865
          }
        ]
      },
      {
        "path": "sources/SDGym-0.15.1/sdgym/cli/__init__.py",
        "sha256": "48d0c231b58d10cebf50d143541ebaeacad1fba024fc728b017d949b2d8ef392",
        "bytes": 18,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/sdgym/cli/__init__.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": []
      },
      {
        "path": "sources/SDGym-0.15.1/sdgym/cli/__main__.py",
        "sha256": "73f961c1be18c10e695650f9353b9141b0a12997063810e6ff6bd7a57cbbafb1",
        "bytes": 12214,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/sdgym/cli/__main__.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "_env_setup",
            "line": 20,
            "end_line": 29
          },
          {
            "name": "_print_table",
            "line": 32,
            "end_line": 50
          },
          {
            "name": "_run",
            "line": 53,
            "end_line": 93
          },
          {
            "name": "_download_datasets",
            "line": 96,
            "end_line": 111
          },
          {
            "name": "_list_downloaded",
            "line": 114,
            "end_line": 117
          },
          {
            "name": "_list_available",
            "line": 120,
            "end_line": 124
          },
          {
            "name": "_list_synthesizers",
            "line": 127,
            "end_line": 129
          },
          {
            "name": "_collect",
            "line": 132,
            "end_line": 135
          },
          {
            "name": "_summary",
            "line": 138,
            "end_line": 144
          },
          {
            "name": "_get_parser",
            "line": 147,
            "end_line": 380
          },
          {
            "name": "main",
            "line": 383,
            "end_line": 397
          }
        ]
      },
      {
        "path": "sources/SDGym-0.15.1/sdgym/cli/collect.py",
        "sha256": "e1fe8721c7179ae8fa9234ec8a805eea595ed4ea75c8cd04bb185c479f016de6",
        "bytes": 1433,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/sdgym/cli/collect.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "collect_results",
            "line": 7,
            "end_line": 37
          }
        ]
      },
      {
        "path": "sources/SDGym-0.15.1/sdgym/cli/summary.py",
        "sha256": "0a732dac2e4c41feac5385d37ff9c8c4783e3879a491db9892ac673dd6ac3587",
        "bytes": 10702,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/sdgym/cli/summary.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "preprocess",
            "line": 29,
            "end_line": 44
          },
          {
            "name": "_coverage",
            "line": 47,
            "end_line": 52
          },
          {
            "name": "_mean_score",
            "line": 55,
            "end_line": 56
          },
          {
            "name": "_best",
            "line": 59,
            "end_line": 61
          },
          {
            "name": "_seconds",
            "line": 64,
            "end_line": 65
          },
          {
            "name": "_synthesizer_beat_baseline",
            "line": 68,
            "end_line": 71
          },
          {
            "name": "_beat_baseline",
            "line": 74,
            "end_line": 77
          },
          {
            "name": "summarize",
            "line": 80,
            "end_line": 134
          },
          {
            "name": "_error_counts",
            "line": 137,
            "end_line": 140
          },
          {
            "name": "errors_summary",
            "line": 143,
            "end_line": 169
          },
          {
            "name": "add_sheet",
            "line": 172,
            "end_line": 206
          },
          {
            "name": "_find_library",
            "line": 209,
            "end_line": 215
          },
          {
            "name": "_add_summary_libraries",
            "line": 218,
            "end_line": 221
          },
          {
            "name": "_add_summary",
            "line": 224,
            "end_line": 288
          },
          {
            "name": "make_summary_spreadsheet",
            "line": 291,
            "end_line": 326
          }
        ]
      },
      {
        "path": "sources/SDGym-0.15.1/sdgym/cli/utils.py",
        "sha256": "935a51a8387fe35425852cda99b91d428445e03661b7b7fbadc89ac5824464b2",
        "bytes": 3999,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/sdgym/cli/utils.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "read_file",
            "line": 14,
            "end_line": 40
          },
          {
            "name": "read_csv",
            "line": 43,
            "end_line": 61
          },
          {
            "name": "read_csv_from_path",
            "line": 64,
            "end_line": 101
          },
          {
            "name": "get_downloaded_datasets",
            "line": 104,
            "end_line": 120
          }
        ]
      },
      {
        "path": "sources/SDGym-0.15.1/sdgym/dataset_explorer.py",
        "sha256": "b30c1c6c181cfde191100c4f0def6f12af14b638efea5da725ffb0e83081f5cf",
        "bytes": 15916,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/sdgym/dataset_explorer.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "DatasetExplorer",
            "line": 51,
            "end_line": 422
          }
        ]
      },
      {
        "path": "sources/SDGym-0.15.1/sdgym/datasets.py",
        "sha256": "c3de431211c52a72e0e85b954d6bd1cd9a2689472647218444cae3e1f3310c80",
        "bytes": 15995,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/sdgym/datasets.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "_get_bucket_name",
            "line": 45,
            "end_line": 46
          },
          {
            "name": "_raise_dataset_not_found_error",
            "line": 49,
            "end_line": 80
          },
          {
            "name": "_download_dataset",
            "line": 83,
            "end_line": 115
          },
          {
            "name": "_path_contains_data_and_metadata",
            "line": 118,
            "end_line": 128
          },
          {
            "name": "_get_dataset_path_and_download",
            "line": 131,
            "end_line": 161
          },
          {
            "name": "_validate_modality",
            "line": 164,
            "end_line": 167
          },
          {
            "name": "get_data_and_metadata_from_path",
            "line": 170,
            "end_line": 196
          },
          {
            "name": "_genereate_dataset_info",
            "line": 199,
            "end_line": 242
          },
          {
            "name": "_get_available_datasets",
            "line": 245,
            "end_line": 260
          },
          {
            "name": "dataset_to_bucket",
            "line": 263,
            "end_line": 294
          },
          {
            "name": "_load_private_sdv_demo_dataset",
            "line": 297,
            "end_line": 313
          },
          {
            "name": "_load_sdv_demo_dataset",
            "line": 316,
            "end_line": 344
          },
          {
            "name": "load_dataset",
            "line": 347,
            "end_line": 394
          },
          {
            "name": "_load_dataset_with_client",
            "line": 397,
            "end_line": 415
          },
          {
            "name": "get_dataset_paths",
            "line": 418,
            "end_line": 478
          }
        ]
      },
      {
        "path": "sources/SDGym-0.15.1/sdgym/errors.py",
        "sha256": "89be95a05a1dbfe1305bb9a1027137d4490ffc95e546cea948506a741408867d",
        "bytes": 927,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/sdgym/errors.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "SDGymError",
            "line": 4,
            "end_line": 5
          },
          {
            "name": "UnsupportedDataset",
            "line": 8,
            "end_line": 9
          },
          {
            "name": "BenchmarkError",
            "line": 12,
            "end_line": 32
          },
          {
            "name": "BenchmarkConfigError",
            "line": 35,
            "end_line": 36
          }
        ]
      },
      {
        "path": "sources/SDGym-0.15.1/sdgym/metrics.py",
        "sha256": "0c71d997013eed94da935c874f122635d2c6a5f20d9f78d404d33a40aa6c28d1",
        "bytes": 4069,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/sdgym/metrics.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "WithKWargs",
            "line": 6,
            "end_line": 48
          },
          {
            "name": "get_metrics",
            "line": 100,
            "end_line": 143
          }
        ]
      },
      {
        "path": "sources/SDGym-0.15.1/sdgym/progress.py",
        "sha256": "de5324ee64ccf253a0b65cccbf058b722f2f0c206b4d254696bf76ee084cc993",
        "bytes": 2119,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/sdgym/progress.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "TqdmLogger",
            "line": 10,
            "end_line": 26
          },
          {
            "name": "progress",
            "line": 29,
            "end_line": 72
          }
        ]
      },
      {
        "path": "sources/SDGym-0.15.1/sdgym/result_explorer/__init__.py",
        "sha256": "ef9f3acdb3704e9015e7c0fc3d012328c1abfed519608a39b96085d97a33efca",
        "bytes": 142,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/sdgym/result_explorer/__init__.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": []
      },
      {
        "path": "sources/SDGym-0.15.1/sdgym/result_explorer/result_explorer.py",
        "sha256": "b00a2168c0ffcfccad76d63bf638437940202e8d360a01205c983f3b9a766ad4",
        "bytes": 9827,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/sdgym/result_explorer/result_explorer.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "_validate_local_path",
            "line": 18,
            "end_line": 21
          },
          {
            "name": "_resolve_effective_path",
            "line": 30,
            "end_line": 39
          },
          {
            "name": "ResultsExplorer",
            "line": 42,
            "end_line": 245
          }
        ]
      },
      {
        "path": "sources/SDGym-0.15.1/sdgym/result_explorer/result_handler.py",
        "sha256": "45aaa2f64aca9670b7b30eeb8a59278e38ef8d7d8bb80ece2717c75a91c070cf",
        "bytes": 23216,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/sdgym/result_explorer/result_handler.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "ResultsHandler",
            "line": 35,
            "end_line": 375
          },
          {
            "name": "LocalResultsHandler",
            "line": 378,
            "end_line": 431
          },
          {
            "name": "S3ResultsHandler",
            "line": 434,
            "end_line": 557
          }
        ]
      },
      {
        "path": "sources/SDGym-0.15.1/sdgym/result_writer.py",
        "sha256": "8c9c98f41302c3d48839334e6f1c53928fcc2c32d97e5947ed15b1c7685ce2c1",
        "bytes": 6290,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/sdgym/result_writer.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "ResultsWriter",
            "line": 18,
            "end_line": 34
          },
          {
            "name": "LocalResultsWriter",
            "line": 37,
            "end_line": 111
          },
          {
            "name": "S3ResultsWriter",
            "line": 114,
            "end_line": 171
          }
        ]
      },
      {
        "path": "sources/SDGym-0.15.1/sdgym/run_benchmark/__init__.py",
        "sha256": "196a3d1716999ea91b8ad448606a2c23719ae1618a0082b309946c482f39162d",
        "bytes": 50,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/sdgym/run_benchmark/__init__.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": []
      },
      {
        "path": "sources/SDGym-0.15.1/sdgym/run_benchmark/run_benchmark.py",
        "sha256": "d763a52f57e8f0c54aba1e516eff0d5ee5487c3ae156b90099d1de27187627cf",
        "bytes": 2654,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/sdgym/run_benchmark/run_benchmark.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "append_benchmark_run",
            "line": 23,
            "end_line": 48
          },
          {
            "name": "_get_config",
            "line": 51,
            "end_line": 56
          },
          {
            "name": "main",
            "line": 59,
            "end_line": 75
          }
        ]
      },
      {
        "path": "sources/SDGym-0.15.1/sdgym/run_benchmark/upload_benchmark_results.py",
        "sha256": "30a158cfdb5c7d0eb2560cdd2c44ae88e442d60fc9d30996c61478d452cb03dc",
        "bytes": 20869,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/sdgym/run_benchmark/upload_benchmark_results.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "get_latest_run_from_file",
            "line": 57,
            "end_line": 66
          },
          {
            "name": "write_uploaded_marker",
            "line": 69,
            "end_line": 75
          },
          {
            "name": "upload_already_done",
            "line": 78,
            "end_line": 89
          },
          {
            "name": "get_result_folder_name_and_s3_vars",
            "line": 92,
            "end_line": 107
          },
          {
            "name": "upload_to_drive",
            "line": 110,
            "end_line": 137
          },
          {
            "name": "get_dataset_details",
            "line": 140,
            "end_line": 201
          },
          {
            "name": "get_model_details",
            "line": 204,
            "end_line": 277
          },
          {
            "name": "update_table_aws",
            "line": 280,
            "end_line": 318
          },
          {
            "name": "update_details_files",
            "line": 321,
            "end_line": 341
          },
          {
            "name": "get_all_results",
            "line": 344,
            "end_line": 383
          },
          {
            "name": "upload_all_results",
            "line": 386,
            "end_line": 447
          },
          {
            "name": "get_result_explorer",
            "line": 450,
            "end_line": 512
          },
          {
            "name": "upload_results",
            "line": 515,
            "end_line": 580
          },
          {
            "name": "main",
            "line": 583,
            "end_line": 610
          }
        ]
      },
      {
        "path": "sources/SDGym-0.15.1/sdgym/run_benchmark/utils.py",
        "sha256": "ad766266a643e7ab428b92676aa563dcfa061ce18a29234e5cff3fb2411a1a5c",
        "bytes": 7768,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/sdgym/run_benchmark/utils.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "_get_filename_to_gdrive_link",
            "line": 54,
            "end_line": 60
          },
          {
            "name": "get_result_folder_name",
            "line": 63,
            "end_line": 70
          },
          {
            "name": "get_s3_console_link",
            "line": 73,
            "end_line": 77
          },
          {
            "name": "_get_slack_client",
            "line": 80,
            "end_line": 89
          },
          {
            "name": "post_slack_message",
            "line": 92,
            "end_line": 95
          },
          {
            "name": "post_benchmark_launch_message",
            "line": 98,
            "end_line": 107
          },
          {
            "name": "post_benchmark_uploaded_message",
            "line": 110,
            "end_line": 128
          },
          {
            "name": "_add_pareto_curve_extremity_points",
            "line": 131,
            "end_line": 156
          },
          {
            "name": "get_df_to_plot",
            "line": 159,
            "end_line": 202
          },
          {
            "name": "_parse_args",
            "line": 205,
            "end_line": 213
          },
          {
            "name": "_extract_google_file_id",
            "line": 216,
            "end_line": 226
          },
          {
            "name": "_exclude_datasets",
            "line": 229,
            "end_line": 231
          }
        ]
      },
      {
        "path": "sources/SDGym-0.15.1/sdgym/s3.py",
        "sha256": "763244c105c28b3adfdbd01de1f6e312d7e91698e19d137dc1278e23263856f1",
        "bytes": 9438,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/sdgym/s3.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "is_s3_path",
            "line": 19,
            "end_line": 30
          },
          {
            "name": "parse_s3_path",
            "line": 33,
            "end_line": 52
          },
          {
            "name": "get_s3_client",
            "line": 55,
            "end_line": 86
          },
          {
            "name": "write_file",
            "line": 89,
            "end_line": 133
          },
          {
            "name": "write_csv",
            "line": 136,
            "end_line": 159
          },
          {
            "name": "_parse_s3_paths",
            "line": 162,
            "end_line": 174
          },
          {
            "name": "_upload_pickle_to_s3",
            "line": 177,
            "end_line": 181
          },
          {
            "name": "_upload_dataframe_to_s3",
            "line": 184,
            "end_line": 200
          },
          {
            "name": "_get_s3_client",
            "line": 203,
            "end_line": 221
          },
          {
            "name": "_read_data_from_bucket_key",
            "line": 224,
            "end_line": 226
          },
          {
            "name": "_list_s3_bucket_contents",
            "line": 229,
            "end_line": 235
          },
          {
            "name": "_load_yaml_metainfo_from_s3",
            "line": 238,
            "end_line": 241
          },
          {
            "name": "_validate_s3_url",
            "line": 244,
            "end_line": 277
          },
          {
            "name": "load_pickle_from_s3",
            "line": 280,
            "end_line": 284
          },
          {
            "name": "_raise_missing_s3_object",
            "line": 287,
            "end_line": 294
          },
          {
            "name": "_read_s3_object",
            "line": 297,
            "end_line": 303
          }
        ]
      },
      {
        "path": "sources/SDGym-0.15.1/sdgym/synthesizer_descriptions.yaml",
        "sha256": "f2d18837b5e531c7e9d9a15781dbb209d1200b7f738773c2afa2c5fc6b31bea6",
        "bytes": 5127,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/sdgym/synthesizer_descriptions.yaml",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDGym-0.15.1/sdgym/synthesizers/__init__.py",
        "sha256": "5f125faed29c3f6942697ac3628f89a2f601c4d682417ad3e0b85c77b47489b9",
        "bytes": 1287,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/sdgym/synthesizers/__init__.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": []
      },
      {
        "path": "sources/SDGym-0.15.1/sdgym/synthesizers/base.py",
        "sha256": "9749e962d960ba9f142a892c919096a56a7db81e703a8e5ff6d0132eec7d1189",
        "bytes": 4783,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/sdgym/synthesizers/base.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "_is_valid_modality",
            "line": 12,
            "end_line": 13
          },
          {
            "name": "_validate_modality",
            "line": 16,
            "end_line": 20
          },
          {
            "name": "BaselineSynthesizer",
            "line": 23,
            "end_line": 136
          },
          {
            "name": "MultiTableBaselineSynthesizer",
            "line": 139,
            "end_line": 157
          }
        ]
      },
      {
        "path": "sources/SDGym-0.15.1/sdgym/synthesizers/clavaddpm.py",
        "sha256": "e78d523e1c8a4089b916f5dbaff534220fcd5b9e83d4458b71e774ef1c029bae",
        "bytes": 51977,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/sdgym/synthesizers/clavaddpm.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "calculate_days_since_earliest_date",
            "line": 43,
            "end_line": 53
          },
          {
            "name": "reconstruct_dates",
            "line": 56,
            "end_line": 68
          },
          {
            "name": "table_label_encode",
            "line": 71,
            "end_line": 79
          },
          {
            "name": "table_label_decode",
            "line": 82,
            "end_line": 87
          },
          {
            "name": "get_domain",
            "line": 90,
            "end_line": 98
          },
          {
            "name": "topological_sort",
            "line": 101,
            "end_line": 131
          },
          {
            "name": "get_group_data_dict",
            "line": 139,
            "end_line": 154
          },
          {
            "name": "get_group_data",
            "line": 157,
            "end_line": 180
          },
          {
            "name": "min_max_normalize_sklearn",
            "line": 183,
            "end_line": 195
          },
          {
            "name": "freq_to_prob",
            "line": 198,
            "end_line": 203
          },
          {
            "name": "sample_from_dict",
            "line": 206,
            "end_line": 222
          },
          {
            "name": "get_df_without_id",
            "line": 225,
            "end_line": 228
          },
          {
            "name": "convert_to_unique_indices",
            "line": 231,
            "end_line": 246
          },
          {
            "name": "match_tables",
            "line": 249,
            "end_line": 321
          },
          {
            "name": "handle_multi_parent",
            "line": 324,
            "end_line": 366
          },
          {
            "name": "aggregate_and_sample",
            "line": 374,
            "end_line": 399
          },
          {
            "name": "pair_clustering_keep_id",
            "line": 402,
            "end_line": 664
          },
          {
            "name": "_check_faiss_installed",
            "line": 670,
            "end_line": 679
          },
          {
            "name": "guess_array_datetime_format",
            "line": 682,
            "end_line": 714
          },
          {
            "name": "decode_id_values",
            "line": 717,
            "end_line": 751
          },
          {
            "name": "_sample_step",
            "line": 755,
            "end_line": 785
          },
          {
            "name": "_batched_conditional_sample",
            "line": 788,
            "end_line": 808
          },
          {
            "name": "sample_from_diffusion",
            "line": 811,
            "end_line": 840
          },
          {
            "name": "ClavaDDPM",
            "line": 843,
            "end_line": 1331
          },
          {
            "name": "ClavaDDPMSynthesizer",
            "line": 1334,
            "end_line": 1368
          }
        ]
      },
      {
        "path": "sources/SDGym-0.15.1/sdgym/synthesizers/column.py",
        "sha256": "504929a3fd6deacf4218ca975372b6316e82f9c882e77c082e03f6becc8c4130",
        "bytes": 3103,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/sdgym/synthesizers/column.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "ColumnSynthesizer",
            "line": 15,
            "end_line": 87
          }
        ]
      },
      {
        "path": "sources/SDGym-0.15.1/sdgym/synthesizers/generate.py",
        "sha256": "52d74523af2f5fbbc7961e0a2ff15498825ccba15b4a5200d053562e7e5ed944",
        "bytes": 3663,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/sdgym/synthesizers/generate.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "create_synthesizer_variant",
            "line": 11,
            "end_line": 40
          },
          {
            "name": "_create_synthesizer_class",
            "line": 43,
            "end_line": 93
          },
          {
            "name": "create_single_table_synthesizer",
            "line": 96,
            "end_line": 105
          },
          {
            "name": "create_multi_table_synthesizer",
            "line": 108,
            "end_line": 117
          }
        ]
      },
      {
        "path": "sources/SDGym-0.15.1/sdgym/synthesizers/identity.py",
        "sha256": "09e4ed6af2ec85eccfca06993a026b4064320548bb3c382dfcf7c778318bc055",
        "bytes": 1188,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/sdgym/synthesizers/identity.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "DataIdentity",
            "line": 8,
            "end_line": 44
          }
        ]
      },
      {
        "path": "sources/SDGym-0.15.1/sdgym/synthesizers/realtabformer.py",
        "sha256": "373106ded708591731d49ce44371bfc92049e4633738439b07372b7918b05d7e",
        "bytes": 1565,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/sdgym/synthesizers/realtabformer.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "prevent_tqdm_output",
            "line": 13,
            "end_line": 19
          },
          {
            "name": "RealTabFormerSynthesizer",
            "line": 22,
            "end_line": 48
          }
        ]
      },
      {
        "path": "sources/SDGym-0.15.1/sdgym/synthesizers/sdv.py",
        "sha256": "2e945303568c94b476314653431292255b6e675736504b21ad558d0ffb929429",
        "bytes": 3503,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/sdgym/synthesizers/sdv.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "_get_sdv_synthesizers",
            "line": 25,
            "end_line": 30
          },
          {
            "name": "_get_all_sdv_synthesizers",
            "line": 33,
            "end_line": 39
          },
          {
            "name": "_fit",
            "line": 42,
            "end_line": 47
          },
          {
            "name": "_sample_from_synthesizer",
            "line": 50,
            "end_line": 55
          },
          {
            "name": "_retrieve_sdv_class",
            "line": 58,
            "end_line": 65
          },
          {
            "name": "_get_modality",
            "line": 68,
            "end_line": 78
          },
          {
            "name": "_create_sdv_class",
            "line": 81,
            "end_line": 101
          },
          {
            "name": "create_sdv_synthesizer_class",
            "line": 104,
            "end_line": 109
          }
        ]
      },
      {
        "path": "sources/SDGym-0.15.1/sdgym/synthesizers/tabddpm.py",
        "sha256": "7a1c53a66ac2b36fffe5374f7f959adea2c3edb087814c387c7a0b6c0330bee0",
        "bytes": 45741,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/sdgym/synthesizers/tabddpm.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "FoundNANsError",
            "line": 30,
            "end_line": 34
          },
          {
            "name": "sum_except_batch",
            "line": 37,
            "end_line": 39
          },
          {
            "name": "mean_flat",
            "line": 42,
            "end_line": 44
          },
          {
            "name": "ohe_to_categories",
            "line": 47,
            "end_line": 54
          },
          {
            "name": "_log_1_min_a",
            "line": 57,
            "end_line": 58
          },
          {
            "name": "_log_add_exp",
            "line": 61,
            "end_line": 63
          },
          {
            "name": "_extract",
            "line": 66,
            "end_line": 72
          },
          {
            "name": "_log_categorical",
            "line": 75,
            "end_line": 76
          },
          {
            "name": "_index_to_log_onehot",
            "line": 79,
            "end_line": 86
          },
          {
            "name": "_log_sub_exp",
            "line": 89,
            "end_line": 91
          },
          {
            "name": "_sliced_logsumexp",
            "line": 94,
            "end_line": 102
          },
          {
            "name": "get_named_beta_schedule",
            "line": 105,
            "end_line": 120
          },
          {
            "name": "betas_for_alpha_bar",
            "line": 123,
            "end_line": 134
          },
          {
            "name": "update_ema",
            "line": 137,
            "end_line": 144
          },
          {
            "name": "timestep_embedding",
            "line": 147,
            "end_line": 157
          },
          {
            "name": "MLP",
            "line": 160,
            "end_line": 245
          },
          {
            "name": "MLPDiffusion",
            "line": 248,
            "end_line": 281
          },
          {
            "name": "GaussianMultinomialDiffusion",
            "line": 284,
            "end_line": 684
          },
          {
            "name": "_DataTransformer",
            "line": 687,
            "end_line": 852
          },
          {
            "name": "_FastTensorDataLoader",
            "line": 855,
            "end_line": 866
          },
          {
            "name": "Trainer",
            "line": 869,
            "end_line": 946
          },
          {
            "name": "TabDDPM",
            "line": 949,
            "end_line": 1188
          },
          {
            "name": "TabDDPMSynthesizer",
            "line": 1191,
            "end_line": 1207
          }
        ]
      },
      {
        "path": "sources/SDGym-0.15.1/sdgym/synthesizers/uniform.py",
        "sha256": "ad9e25e0067ea06df11ce07b23dab224ca00f349454c0bb202fe49f1a33e8baa",
        "bytes": 5107,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/sdgym/synthesizers/uniform.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "UniformSynthesizer",
            "line": 15,
            "end_line": 88
          },
          {
            "name": "MultiTableUniformSynthesizer",
            "line": 91,
            "end_line": 140
          }
        ]
      },
      {
        "path": "sources/SDGym-0.15.1/sdgym/synthesizers/utils.py",
        "sha256": "20536b7df151496e772fa31d7c4d512757817e3a1536ba301c7500e386a0b608",
        "bytes": 1082,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/sdgym/synthesizers/utils.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "get_available_single_table_synthesizers",
            "line": 6,
            "end_line": 13
          },
          {
            "name": "get_available_multi_table_synthesizers",
            "line": 16,
            "end_line": 23
          },
          {
            "name": "_get_supported_synthesizers",
            "line": 26,
            "end_line": 37
          }
        ]
      },
      {
        "path": "sources/SDGym-0.15.1/sdgym/utils.py",
        "sha256": "00bfc387de18389bee54f19e85713eab264ac6792ec0ae10029f661e416e4738",
        "bytes": 6066,
        "repository": "https://github.com/sdv-dev/SDGym",
        "revision": "3f8190d8b1cc9110820b271fcd29fba23e31dc30",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/sdgym/utils.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "used_memory",
            "line": 23,
            "end_line": 26
          },
          {
            "name": "format_exception",
            "line": 29,
            "end_line": 34
          },
          {
            "name": "get_synthesizers",
            "line": 37,
            "end_line": 84
          },
          {
            "name": "get_size_of",
            "line": 87,
            "end_line": 118
          },
          {
            "name": "get_duplicates",
            "line": 121,
            "end_line": 133
          },
          {
            "name": "get_num_gpus",
            "line": 136,
            "end_line": 149
          },
          {
            "name": "select_device",
            "line": 152,
            "end_line": 167
          },
          {
            "name": "get_utc_now",
            "line": 170,
            "end_line": 177
          },
          {
            "name": "calculate_score_time",
            "line": 180,
            "end_line": 192
          },
          {
            "name": "convert_metadata_to_sdmetrics",
            "line": 195,
            "end_line": 198
          },
          {
            "name": "_set_column_width",
            "line": 201,
            "end_line": 206
          },
          {
            "name": "_is_list_of_type",
            "line": 209,
            "end_line": 211
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/LICENSE",
        "sha256": "1310119ad2a00b68f05d86309aea0bf1d3853e747d4f5646b1bf60a5a07f09a8",
        "bytes": 1077,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/LICENSE",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/pyproject.toml",
        "sha256": "e0b43386e04be7bcf6a7bd36950b6897b50575787464d7c23c4c02b7db622663",
        "bytes": 6594,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/pyproject.toml",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/__init__.py",
        "sha256": "3d08afa858b87416ad1412a3894fcfbf74f22371b3dbefe29385b097eb4161db",
        "bytes": 5145,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/__init__.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "compute_metrics",
            "line": 42,
            "end_line": 89
          },
          {
            "name": "_get_addon_target",
            "line": 92,
            "end_line": 133
          },
          {
            "name": "_find_addons",
            "line": 136,
            "end_line": 171
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/_utils_metadata.py",
        "sha256": "f116a9ac94f19aea10f2c498d38b3c60f45b14b0f163ee38710e4b9a9dc2d94d",
        "bytes": 6406,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/_utils_metadata.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "_validate_metadata_dict",
            "line": 10,
            "end_line": 17
          },
          {
            "name": "_validate_columns_exist_in_single_table_metadata",
            "line": 20,
            "end_line": 27
          },
          {
            "name": "_validate_metadata",
            "line": 30,
            "end_line": 41
          },
          {
            "name": "_validate_unified_metadata",
            "line": 44,
            "end_line": 53
          },
          {
            "name": "_get_single_table_metadata",
            "line": 56,
            "end_line": 84
          },
          {
            "name": "handle_single_and_multi_table",
            "line": 87,
            "end_line": 100
          },
          {
            "name": "_convert_datetime_column",
            "line": 103,
            "end_line": 120
          },
          {
            "name": "_convert_datetime_columns",
            "line": 124,
            "end_line": 130
          },
          {
            "name": "_remove_missing_columns_metadata",
            "line": 134,
            "end_line": 160
          },
          {
            "name": "_remove_non_modelable_columns",
            "line": 164,
            "end_line": 175
          },
          {
            "name": "_process_data_with_metadata",
            "line": 178,
            "end_line": 186
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/base.py",
        "sha256": "c528aaa08a984afc844bf46985728692bddb3c285608b2b275e367b67cc8af62",
        "bytes": 3338,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/base.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "BaseMetric",
            "line": 8,
            "end_line": 108
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/column_pairs/__init__.py",
        "sha256": "a1d4489b5d06a7884756d9981b55acc233857d8595900363c2fc5bb9099c8b65",
        "bytes": 1019,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/column_pairs/__init__.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": []
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/column_pairs/base.py",
        "sha256": "ad48fa79e40e521e9834c5ad91b2a346068f1b15bd6013c78b90f5935619fa69",
        "bytes": 1867,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/column_pairs/base.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "ColumnPairsMetric",
            "line": 6,
            "end_line": 59
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/column_pairs/statistical/__init__.py",
        "sha256": "5f764603798b1a254e799b3cb983fccde6e40fad4a2ee4bc569c4be00df3dcd3",
        "bytes": 948,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/column_pairs/statistical/__init__.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": []
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/column_pairs/statistical/cardinality_boundary_adherence.py",
        "sha256": "a1919dece09650ee7939d9077b5085166cf38e562a0ff23e666ad7d04fcc2707",
        "bytes": 3270,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/column_pairs/statistical/cardinality_boundary_adherence.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "CardinalityBoundaryAdherence",
            "line": 9,
            "end_line": 80
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/column_pairs/statistical/contingency_similarity.py",
        "sha256": "ee8751c3fbdfb2554d91e5f5ef58950a84c991d45c0077ae25c868e69f6ebb26",
        "bytes": 7323,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/column_pairs/statistical/contingency_similarity.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "ContingencySimilarity",
            "line": 12,
            "end_line": 188
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/column_pairs/statistical/correlation_similarity.py",
        "sha256": "ceb4755dd7653c30158ad6ffee980a0e59c5eb5911e1022644735e82ad7ef598",
        "bytes": 6510,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/column_pairs/statistical/correlation_similarity.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "CorrelationSimilarity",
            "line": 13,
            "end_line": 170
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/column_pairs/statistical/inter_row_msas.py",
        "sha256": "c48a6ea559b999a7e51fe63244709869d16902b39cc828f6e68c40e2f478c410",
        "bytes": 5639,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/column_pairs/statistical/inter_row_msas.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "InterRowMSAS",
            "line": 13,
            "end_line": 134
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/column_pairs/statistical/kl_divergence.py",
        "sha256": "eaf9391eba338d3c037232d520b8cff222eb5d457820d246f373b1fd283ad5af",
        "bytes": 4427,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/column_pairs/statistical/kl_divergence.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "ContinuousKLDivergence",
            "line": 12,
            "end_line": 77
          },
          {
            "name": "DiscreteKLDivergence",
            "line": 80,
            "end_line": 135
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/column_pairs/statistical/referential_integrity.py",
        "sha256": "b89fdbb3592f20ea270b875492ef9d34255e74a94fc81ed2eca44a5af99146bd",
        "bytes": 4282,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/column_pairs/statistical/referential_integrity.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "ReferentialIntegrity",
            "line": 13,
            "end_line": 126
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/column_pairs/statistical/statistic_msas.py",
        "sha256": "247f7380d1f15bd7f24dd89c5013bc458ab2dbe95d1d9f9e25a5ea2ebacc0adc",
        "bytes": 3620,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/column_pairs/statistical/statistic_msas.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "StatisticMSAS",
            "line": 10,
            "end_line": 86
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/demos/multi_table/metadata.json",
        "sha256": "177a5bab98e356de0704c67ca592def65e716dd76b6578634e1f310e14a89f0e",
        "bytes": 2392,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/demos/multi_table/metadata.json",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/demos/multi_table/sessions_real.csv",
        "sha256": "ea3b5cc965f8f2ba174051b25d5c141e1f1528d96c1c2e04d2a1e45ae71ad618",
        "bytes": 195,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/demos/multi_table/sessions_real.csv",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/demos/multi_table/sessions_synthetic.csv",
        "sha256": "b313b1fd82b10afff0b519f65ba7e2476894daf8c61956414618a1ba0dc5f43a",
        "bytes": 191,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/demos/multi_table/sessions_synthetic.csv",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/demos/multi_table/transactions_real.csv",
        "sha256": "6b20361c43f8348f8623e2ea17600bdd45babd0cfd3566cec3913592264f0c51",
        "bytes": 399,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/demos/multi_table/transactions_real.csv",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/demos/multi_table/transactions_synthetic.csv",
        "sha256": "5ff1dd9d7a9b5c47cadbe17b0eb554e4c1cc750f1cfe86eccbb546dff6a648b7",
        "bytes": 398,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/demos/multi_table/transactions_synthetic.csv",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/demos/multi_table/users_real.csv",
        "sha256": "90be4db0a9f7ea7dd11c820bc798b4d42022c899f668feb2a082dca6f4b405ba",
        "bytes": 124,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/demos/multi_table/users_real.csv",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/demos/multi_table/users_synthetic.csv",
        "sha256": "83b32849e2f112e422657a72261807f5872b38ddbafa4eaec91cadde1a2818a0",
        "bytes": 126,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/demos/multi_table/users_synthetic.csv",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/demos/single_table/metadata.json",
        "sha256": "3fc4e4052e4af739f22259f006ba993287f839c9a256f54c59c7d610936e85e4",
        "bytes": 2368,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/demos/single_table/metadata.json",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/demos/single_table/student_placements_real.csv",
        "sha256": "635a3c0aeae2f6f337b529cd75870190aaac9819e5e74502fe9b02c117780fdb",
        "bytes": 21159,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/demos/single_table/student_placements_real.csv",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/demos/single_table/student_placements_synthetic.csv",
        "sha256": "cac46b2964161524fbed671a35858c549ff60124ff914584af35222dc5a6bbb0",
        "bytes": 21201,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/demos/single_table/student_placements_synthetic.csv",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/demos/timeseries/metadata.json",
        "sha256": "4f00b9ff8913cb8c3c1b319a0819dbab57d8d7f8a15d08a6fcd71487dc2581d9",
        "bytes": 999,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/demos/timeseries/metadata.json",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/demos/timeseries/timeseries_real.csv",
        "sha256": "16d10649270b7c4855055bfbc61fcb27be9516fabb4fd90443fe548cec6ccc16",
        "bytes": 28256,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/demos/timeseries/timeseries_real.csv",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/demos/timeseries/timeseries_synthetic.csv",
        "sha256": "7183606497f6ddd8e7aec727435aae670c9fa5620c33eac4b93f31ba9d7d64b2",
        "bytes": 33590,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/demos/timeseries/timeseries_synthetic.csv",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/demos.py",
        "sha256": "bf0cfe3b17603a9d31c0ba391297d22f3bfa79dd4033b1ffa2935a2d0e22c7ac",
        "bytes": 2885,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/demos.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "_load_table",
            "line": 9,
            "end_line": 15
          },
          {
            "name": "load_demo",
            "line": 18,
            "end_line": 44
          },
          {
            "name": "load_multi_table_demo",
            "line": 47,
            "end_line": 62
          },
          {
            "name": "load_single_table_demo",
            "line": 65,
            "end_line": 78
          },
          {
            "name": "load_timeseries_demo",
            "line": 81,
            "end_line": 97
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/errors.py",
        "sha256": "f45017f3dedafe0a13cb6f1dce9d233877b68c14b0463d3a520471e1995a49fe",
        "bytes": 423,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/errors.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "VisualizationUnavailableError",
            "line": 4,
            "end_line": 5
          },
          {
            "name": "IncomputableMetricError",
            "line": 8,
            "end_line": 9
          },
          {
            "name": "ConstantInputError",
            "line": 12,
            "end_line": 13
          },
          {
            "name": "InvalidDataError",
            "line": 16,
            "end_line": 17
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/goal.py",
        "sha256": "52820d3baeeaad08e5c94bc386700d734f4550c096c0331424ea4a675867e355",
        "bytes": 300,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/goal.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "Goal",
            "line": 6,
            "end_line": 15
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/multi_table/README.md",
        "sha256": "8852275783cd8ced5ca72717e5ac48e771b15230cf7de35a4cb8d422f431bb29",
        "bytes": 4347,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/multi_table/README.md",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/multi_table/__init__.py",
        "sha256": "e75ef46d052bc8393f5e4547677fe6a7b662bd620d9e89f894bbcecf3b019a52",
        "bytes": 1675,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/multi_table/__init__.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": []
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/multi_table/base.py",
        "sha256": "956f9e39e22806e1a948b6302b6a636e7f35fb0830383ae171895790d1412314",
        "bytes": 1447,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/multi_table/base.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "MultiTableMetric",
            "line": 6,
            "end_line": 44
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/multi_table/detection/__init__.py",
        "sha256": "066618fc755db024024565cfc08563b8b584af8d186eb65ac1a5d1d449d43f9c",
        "bytes": 71,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/multi_table/detection/__init__.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": []
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/multi_table/detection/base.py",
        "sha256": "6658914fa78876cdda91e4a4b66dfb10cf42ba5a23d2694ea93517bbc4938d12",
        "bytes": 2018,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/multi_table/detection/base.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "DetectionMetric",
            "line": 6,
            "end_line": 61
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/multi_table/detection/parent_child.py",
        "sha256": "8faa398065da5020ef53260a3db9e2ffecca92ceac1fd8674f1c9c774ae82107",
        "bytes": 4683,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/multi_table/detection/parent_child.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "ParentChildDetectionMetric",
            "line": 11,
            "end_line": 111
          },
          {
            "name": "LogisticParentChildDetection",
            "line": 114,
            "end_line": 117
          },
          {
            "name": "SVCParentChildDetection",
            "line": 120,
            "end_line": 123
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/multi_table/multi_single_table.py",
        "sha256": "87b82d7c82565f8767589ce260cae4332fb0b57e85de02336205db020c58f93b",
        "bytes": 10762,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/multi_table/multi_single_table.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "MultiSingleTableMetric",
            "line": 16,
            "end_line": 188
          },
          {
            "name": "CSTest",
            "line": 191,
            "end_line": 194
          },
          {
            "name": "KSComplement",
            "line": 197,
            "end_line": 200
          },
          {
            "name": "StatisticSimilarity",
            "line": 203,
            "end_line": 206
          },
          {
            "name": "BoundaryAdherence",
            "line": 209,
            "end_line": 212
          },
          {
            "name": "MissingValueSimilarity",
            "line": 215,
            "end_line": 218
          },
          {
            "name": "CategoryCoverage",
            "line": 221,
            "end_line": 224
          },
          {
            "name": "TVComplement",
            "line": 227,
            "end_line": 230
          },
          {
            "name": "RangeCoverage",
            "line": 233,
            "end_line": 236
          },
          {
            "name": "CorrelationSimilarity",
            "line": 239,
            "end_line": 242
          },
          {
            "name": "ContingencySimilarity",
            "line": 245,
            "end_line": 248
          },
          {
            "name": "LogisticDetection",
            "line": 251,
            "end_line": 254
          },
          {
            "name": "SVCDetection",
            "line": 257,
            "end_line": 260
          },
          {
            "name": "BNLikelihood",
            "line": 263,
            "end_line": 266
          },
          {
            "name": "NewRowSynthesis",
            "line": 269,
            "end_line": 272
          },
          {
            "name": "BNLogLikelihood",
            "line": 275,
            "end_line": 295
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/multi_table/statistical/__init__.py",
        "sha256": "4b97b01a80cb261dae14fc00c409fc2e501a540c33eb8846f08eb7489c9ac625",
        "bytes": 346,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/multi_table/statistical/__init__.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": []
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/multi_table/statistical/cardinality_shape_similarity.py",
        "sha256": "6e3530c7ffb4a5f640f33f19698a48a922dcdd67dbe3d97477a62ba1c4466745",
        "bytes": 4821,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/multi_table/statistical/cardinality_shape_similarity.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "CardinalityShapeSimilarity",
            "line": 14,
            "end_line": 123
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/multi_table/statistical/cardinality_statistic_similarity.py",
        "sha256": "443f730216eeb92b7e22c3bdd33f01da3ef69236b33837cddd349737e7bc2224",
        "bytes": 7350,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/multi_table/statistical/cardinality_statistic_similarity.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "CardinalityStatisticSimilarity",
            "line": 14,
            "end_line": 178
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/reports/__init__.py",
        "sha256": "ea234a9f01ce6f9b6549b44be10d876e40d0d73084ea25f81caeb89de385b43f",
        "bytes": 1198,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/reports/__init__.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "__getattr__",
            "line": 16,
            "end_line": 38
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/reports/base_report.py",
        "sha256": "660c722f4aa2683be387baafdf40db65b9ceac44585142441eaa959cdea538cb",
        "bytes": 12744,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/reports/base_report.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "BaseReport",
            "line": 22,
            "end_line": 343
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/reports/base_unified_report.py",
        "sha256": "590807076d9bbc0dcf274edfcd1d07fac3f2d69c72564162ecb6fdafba1034c7",
        "bytes": 4304,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/reports/base_unified_report.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "BaseUnifiedReport",
            "line": 9,
            "end_line": 118
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/reports/diagnostic_report.py",
        "sha256": "a8a4f822337dd73bba3d5b8a02e9475c5a71cc172e9ece53e65a61ad83e33d84",
        "bytes": 862,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/reports/diagnostic_report.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "DiagnosticReport",
            "line": 7,
            "end_line": 23
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/reports/multi_table/__init__.py",
        "sha256": "bb04b742ba70292e78230f6efdaa1936ef156e9d4d45bbf1e9ca4f1ef1568304",
        "bytes": 591,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/reports/multi_table/__init__.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "__getattr__",
            "line": 9,
            "end_line": 21
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/reports/multi_table/_properties/__init__.py",
        "sha256": "7371e9a82f1e0bc5d8fd1d0b011b14774fac8ad8166b199a43692456154f7d5e",
        "bytes": 1182,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/reports/multi_table/_properties/__init__.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": []
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/reports/multi_table/_properties/base.py",
        "sha256": "31217073691dd9a24a9ced70073c1d1130385a761af8b1a03548ef43e09a1efe",
        "bytes": 7477,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/reports/multi_table/_properties/base.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "BaseMultiTableProperty",
            "line": 9,
            "end_line": 190
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/reports/multi_table/_properties/boundary.py",
        "sha256": "2f06147b31092a011e46721f5c196c7671d70af8358f5177783c8f22e766f843",
        "bytes": 723,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/reports/multi_table/_properties/boundary.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "Boundary",
            "line": 7,
            "end_line": 17
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/reports/multi_table/_properties/cardinality.py",
        "sha256": "8f9abb257839b9f3f1048ece4a1a83949b73fc1f43397ecf7eb9c98be9f283bf",
        "bytes": 4812,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/reports/multi_table/_properties/cardinality.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "Cardinality",
            "line": 10,
            "end_line": 129
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/reports/multi_table/_properties/column_pair_trends.py",
        "sha256": "b1ed603f2c9b6647122d8a1ddb79a40ff57b27f8fefce7485c71654edad361ed",
        "bytes": 1268,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/reports/multi_table/_properties/column_pair_trends.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "ColumnPairTrends",
            "line": 9,
            "end_line": 31
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/reports/multi_table/_properties/column_shapes.py",
        "sha256": "e5ab5e845bf1af0322449f237d87198cb1168800ae161480dd81114128ec02a0",
        "bytes": 797,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/reports/multi_table/_properties/column_shapes.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "ColumnShapes",
            "line": 7,
            "end_line": 18
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/reports/multi_table/_properties/coverage.py",
        "sha256": "523235d2b6aa6c3c6e10506534333ee503e0e2753b2477bf07724963ce8709fe",
        "bytes": 777,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/reports/multi_table/_properties/coverage.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "Coverage",
            "line": 7,
            "end_line": 18
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/reports/multi_table/_properties/data_validity.py",
        "sha256": "11769949bd90091c94cd4933967bf5ef6187f6446fb7d38dae6b97d79a7aaad4",
        "bytes": 906,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/reports/multi_table/_properties/data_validity.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "DataValidity",
            "line": 7,
            "end_line": 19
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/reports/multi_table/_properties/inter_table_trends.py",
        "sha256": "6689dd86a46e83be08e3cca540c557abfb586de08dedf64fd60831c40c43a860",
        "bytes": 11898,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/reports/multi_table/_properties/inter_table_trends.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "InterTableTrends",
            "line": 17,
            "end_line": 309
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/reports/multi_table/_properties/relationship_validity.py",
        "sha256": "cf90bc5f2bfe27e60ed2027163ac7c1f1fcc59eabbdd76762f54668fdc484b57",
        "bytes": 5229,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/reports/multi_table/_properties/relationship_validity.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "RelationshipValidity",
            "line": 10,
            "end_line": 140
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/reports/multi_table/_properties/structure.py",
        "sha256": "f7c8e355ccbc5df18eee53e86f72f308e550cf91abf6ede91835bfc98315f942",
        "bytes": 2227,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/reports/multi_table/_properties/structure.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "Structure",
            "line": 11,
            "end_line": 68
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/reports/multi_table/_properties/synthesis.py",
        "sha256": "7a6d70574ee3a0c90fc3a1818f9b3a01ffad9e65267b3f654fad5110859720d2",
        "bytes": 680,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/reports/multi_table/_properties/synthesis.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "Synthesis",
            "line": 7,
            "end_line": 17
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/reports/multi_table/base_multi_table_report.py",
        "sha256": "c755cdb79eb8c80bfad9855957dc1d3c2158917acd3ba75816eb378b2a14ef90",
        "bytes": 7239,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/reports/multi_table/base_multi_table_report.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "BaseMultiTableReport",
            "line": 10,
            "end_line": 172
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/reports/multi_table/diagnostic_report.py",
        "sha256": "9e35ebd0265527952181948a37ce1c40c276c1311a15079dbef49ad2cf185baa",
        "bytes": 1037,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/reports/multi_table/diagnostic_report.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "DiagnosticReport",
            "line": 10,
            "end_line": 26
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/reports/multi_table/quality_report.py",
        "sha256": "d76ad753267904bfabfda459fd60922d69a7b9312ec6b2bed7f016c3fcc5ec4b",
        "bytes": 1176,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/reports/multi_table/quality_report.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "QualityReport",
            "line": 19,
            "end_line": 35
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/reports/quality_report.py",
        "sha256": "48a9a5aa7aab12017a561cdf4f85e2121e0da53384c0dd554c0ab04afe91df7b",
        "bytes": 901,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/reports/quality_report.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "QualityReport",
            "line": 16,
            "end_line": 28
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/reports/single_table/__init__.py",
        "sha256": "f6e213efa5ad4993625ab7d19be595fdf82bb8803ecd7e99f04cac6b3ee27757",
        "bytes": 595,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/reports/single_table/__init__.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "__getattr__",
            "line": 9,
            "end_line": 21
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/reports/single_table/_properties/__init__.py",
        "sha256": "206148c5bde4a79229eaafc77543701e950fc8582361bfd6fef811054254ffc2",
        "bytes": 857,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/reports/single_table/_properties/__init__.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": []
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/reports/single_table/_properties/base.py",
        "sha256": "058f359ab6bb588afd2353c914bd837414ff332f65cf5471c5a2d9b199ca8020",
        "bytes": 3192,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/reports/single_table/_properties/base.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "BaseSingleTableProperty",
            "line": 9,
            "end_line": 81
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/reports/single_table/_properties/boundary.py",
        "sha256": "daed299eb136b4f6f9c4bc6340464d43b7ece92929d74b27c2de2cc2aaf49049",
        "bytes": 4529,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/reports/single_table/_properties/boundary.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "Boundary",
            "line": 11,
            "end_line": 126
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/reports/single_table/_properties/column_pair_trends.py",
        "sha256": "e847ea7ec6af8aeda80f87d4da023d3b481be3081c83c17e8bd9b7339e4faa55",
        "bytes": 24886,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/reports/single_table/_properties/column_pair_trends.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "ColumnPairTrends",
            "line": 15,
            "end_line": 666
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/reports/single_table/_properties/column_shapes.py",
        "sha256": "7d415cfb7f2f14b18a1c0ddf96f9d4792dfd9e0f626e31419391e452448c3127",
        "bytes": 4054,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/reports/single_table/_properties/column_shapes.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "ColumnShapes",
            "line": 11,
            "end_line": 118
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/reports/single_table/_properties/coverage.py",
        "sha256": "018e7a42575b4d222e0152af81fad4014b11f7efaeb02924a9f9a100e266110c",
        "bytes": 4043,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/reports/single_table/_properties/coverage.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "Coverage",
            "line": 10,
            "end_line": 119
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/reports/single_table/_properties/data_validity.py",
        "sha256": "0b005fb6ba300251b2166106578f428f2e7e96d47517113e7cc82e78fcee5ed5",
        "bytes": 5110,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/reports/single_table/_properties/data_validity.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "DataValidity",
            "line": 16,
            "end_line": 143
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/reports/single_table/_properties/structure.py",
        "sha256": "23baa620eaf40eaa30671e0fbf10a3f9f3bbaf2dc99cd750e046f299b763b8df",
        "bytes": 2067,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/reports/single_table/_properties/structure.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "Structure",
            "line": 9,
            "end_line": 68
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/reports/single_table/_properties/synthesis.py",
        "sha256": "f5eb78a749f8c7434a6a896417e45d284bccac28d32d75d60695d28de782ab8e",
        "bytes": 3201,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/reports/single_table/_properties/synthesis.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "Synthesis",
            "line": 9,
            "end_line": 99
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/reports/single_table/diagnostic_report.py",
        "sha256": "0026a54aa76ec40619e42206335acc560b7b05e7f63a709619be80523daa4181",
        "bytes": 830,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/reports/single_table/diagnostic_report.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "DiagnosticReport",
            "line": 10,
            "end_line": 25
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/reports/single_table/plot_utils.py",
        "sha256": "d11fb1585c7c279a3e2890367d316e84631ce0b91d7e7fc747b42258d6160ab9",
        "bytes": 13311,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/reports/single_table/plot_utils.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "_get_column_shapes_data",
            "line": 12,
            "end_line": 35
          },
          {
            "name": "get_column_shapes_plot",
            "line": 38,
            "end_line": 85
          },
          {
            "name": "get_column_coverage_plot",
            "line": 88,
            "end_line": 136
          },
          {
            "name": "get_column_boundaries_plot",
            "line": 139,
            "end_line": 186
          },
          {
            "name": "_get_similarity_correlation_matrix",
            "line": 189,
            "end_line": 217
          },
          {
            "name": "_get_numerical_correlation_matrices",
            "line": 220,
            "end_line": 263
          },
          {
            "name": "get_column_pairs_plot",
            "line": 266,
            "end_line": 396
          },
          {
            "name": "get_synthesis_plot",
            "line": 399,
            "end_line": 431
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/reports/single_table/quality_report.py",
        "sha256": "2eeeb054d0fb881a91f224226e06fca0248420d93bd7fdb5e8ea1241635c6531",
        "bytes": 974,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/reports/single_table/quality_report.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "QualityReport",
            "line": 14,
            "end_line": 28
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/reports/utils.py",
        "sha256": "7076bf5fa09c7e4844498b3e2632e0b7a56d70735a5ffb02def015fb1f07cab2",
        "bytes": 7223,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/reports/utils.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "_warn_deprecated_report",
            "line": 25,
            "end_line": 39
          },
          {
            "name": "PlotConfig",
            "line": 42,
            "end_line": 54
          },
          {
            "name": "discretize_table_data",
            "line": 57,
            "end_line": 98
          },
          {
            "name": "_get_non_id_columns",
            "line": 101,
            "end_line": 110
          },
          {
            "name": "discretize_and_apply_metric",
            "line": 113,
            "end_line": 152
          },
          {
            "name": "aggregate_metric_results",
            "line": 155,
            "end_line": 179
          },
          {
            "name": "_validate_categorical_values",
            "line": 182,
            "end_line": 216
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_column/README.md",
        "sha256": "8a49312e9701b7011b2ee360feaac6fca21d7b5a4f049010f05a4e5896f49803",
        "bytes": 1656,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_column/README.md",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_column/__init__.py",
        "sha256": "a40f9f5045f51d77d9e9d6a635577d88d408ce5060be2e32f8ebc98fee2f6512",
        "bytes": 1600,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_column/__init__.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": []
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_column/base.py",
        "sha256": "c3a50ae067fc0c6a2554b45f137e33a865f45449c852a563080ca020f54c97db",
        "bytes": 1938,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_column/base.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "SingleColumnMetric",
            "line": 6,
            "end_line": 59
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_column/statistical/__init__.py",
        "sha256": "b833f0105386a282be4a9d4ca58120e15a8b7e9b69bf962d552b002defdd40fe",
        "bytes": 1467,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_column/statistical/__init__.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": []
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_column/statistical/boundary_adherence.py",
        "sha256": "650a9db92ce3a1862a79ad6cc1456988345bd9c0c8ac6d9132de2a4eef903e10",
        "bytes": 2244,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_column/statistical/boundary_adherence.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "BoundaryAdherence",
            "line": 10,
            "end_line": 72
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_column/statistical/category_adherence.py",
        "sha256": "918a8115ae20a45197e6f57c92365caf7ff2442fa860001a5e87219f5c14882e",
        "bytes": 1914,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_column/statistical/category_adherence.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "CategoryAdherence",
            "line": 9,
            "end_line": 64
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_column/statistical/category_coverage.py",
        "sha256": "b0e3ff59b1008b568239eee87fba3ae565752bef4c76797eb5e70387a7a1f0b5",
        "bytes": 2805,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_column/statistical/category_coverage.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "CategoryCoverage",
            "line": 9,
            "end_line": 86
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_column/statistical/cstest.py",
        "sha256": "7680c0cea9b90e6bfa154c5a1c8a5d034fc619383dff17c7fc204d2d08523970",
        "bytes": 2120,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_column/statistical/cstest.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "CSTest",
            "line": 10,
            "end_line": 68
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_column/statistical/datetime_format_adherence.py",
        "sha256": "50aeb4ab52feb216656c44fc8f5aef59f9d1806592b88a2e97b900c4cc60b7b3",
        "bytes": 4265,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_column/statistical/datetime_format_adherence.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "DatetimeFormatAdherence",
            "line": 15,
            "end_line": 120
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_column/statistical/key_uniqueness.py",
        "sha256": "b053ef4d8ea052970d69e648df3842a0024f56b662ff2e857a4ae151eb821a85",
        "bytes": 2502,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_column/statistical/key_uniqueness.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "KeyUniqueness",
            "line": 13,
            "end_line": 78
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_column/statistical/kscomplement.py",
        "sha256": "b9fa5848b983b110dad2182d309adc5fe2fd23e8c190cef51d7105c8d170714b",
        "bytes": 2867,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_column/statistical/kscomplement.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "KSComplement",
            "line": 16,
            "end_line": 89
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_column/statistical/missing_value_similarity.py",
        "sha256": "d7f213a1c4dceffb503c1c60299dc3766bbcfdde826128b659ab8bf59b1ea662",
        "bytes": 2748,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_column/statistical/missing_value_similarity.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "MissingValueSimilarity",
            "line": 9,
            "end_line": 85
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_column/statistical/range_coverage.py",
        "sha256": "6a317d6eade6e0b34924c55b843deee78c9b5caf952871529be7ce95ecb47aeb",
        "bytes": 2332,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_column/statistical/range_coverage.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "RangeCoverage",
            "line": 10,
            "end_line": 76
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_column/statistical/regex_format_adherence.py",
        "sha256": "733a5e4e6df42aaf4fe2e7aeaf989c92f2e1bd465666299c8e49e65219923080",
        "bytes": 3823,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_column/statistical/regex_format_adherence.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "RegexFormatAdherence",
            "line": 12,
            "end_line": 110
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_column/statistical/sequence_length_similarity.py",
        "sha256": "17f2a6d364b63de5cffce0c26b650a98bc9e5b98de0dc0ef20a76d7cc8841400",
        "bytes": 1945,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_column/statistical/sequence_length_similarity.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "SequenceLengthSimilarity",
            "line": 10,
            "end_line": 54
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_column/statistical/statistic_similarity.py",
        "sha256": "4ad59010e5d1c34d70183aaeebec4d4c92e1f9c3e7a55957d38c00739a559e47",
        "bytes": 3711,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_column/statistical/statistic_similarity.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "StatisticSimilarity",
            "line": 14,
            "end_line": 108
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_column/statistical/tv_complement.py",
        "sha256": "41d00bdc6d77eab486b475249e501fda0ca27d36ec8bb99c315a68ad328e75c1",
        "bytes": 2315,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_column/statistical/tv_complement.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "TVComplement",
            "line": 11,
            "end_line": 73
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_table/README.md",
        "sha256": "7a31db0b14a5a2748a56dc1e6e50bb2bc19b515ee1bcd5f01ca6a7649b7572be",
        "bytes": 10199,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_table/README.md",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_table/__init__.py",
        "sha256": "8d0e93b290f64a124a30860b07973f26eeaaa857dfd6c9425cf2b9c9b293bf45",
        "bytes": 4400,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_table/__init__.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": []
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_table/base.py",
        "sha256": "20388f995599ac2af2cebf47ea394c590064642a9a7b2d30b43e4e3adad9e1a0",
        "bytes": 8017,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_table/base.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "SingleTableMetric",
            "line": 26,
            "end_line": 222
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_table/bayesian_network.py",
        "sha256": "f938e3cc7feb60ca27d5b984bf8e3604fec8b8673a86df216c08e43e09ca43dc",
        "bytes": 9878,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_table/bayesian_network.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "BNLikelihoodBase",
            "line": 19,
            "end_line": 73
          },
          {
            "name": "BNLikelihood",
            "line": 76,
            "end_line": 155
          },
          {
            "name": "BNLogLikelihood",
            "line": 158,
            "end_line": 254
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_table/data_augmentation/__init__.py",
        "sha256": "405575594104c404a788c64f78ae06aac3683995013b977cbbe25e8fc3a8d548",
        "bytes": 402,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_table/data_augmentation/__init__.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": []
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_table/data_augmentation/base.py",
        "sha256": "f8d31c57115f68e0096099dd8bf72f32685593241b443869a22feecff74fa4d7",
        "bytes": 12427,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_table/data_augmentation/base.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "ClassifierTrainer",
            "line": 20,
            "end_line": 93
          },
          {
            "name": "BaseDataAugmentationMetric",
            "line": 96,
            "end_line": 324
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_table/data_augmentation/binary_classifier_precision_efficacy.py",
        "sha256": "4374c3327d5180a74fd84a5190aec31fb6f4c0f27ca37ae230553939ff74bdea",
        "bytes": 3022,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_table/data_augmentation/binary_classifier_precision_efficacy.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "BinaryClassifierPrecisionEfficacy",
            "line": 6,
            "end_line": 88
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_table/data_augmentation/binary_classifier_recall_efficacy.py",
        "sha256": "e5a96be3e263d66846685d3fb158882b0f6dc7fc4948448d8d4e8059f3a0c15a",
        "bytes": 3055,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_table/data_augmentation/binary_classifier_recall_efficacy.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "BinaryClassifierRecallEfficacy",
            "line": 6,
            "end_line": 89
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_table/data_augmentation/utils.py",
        "sha256": "9a4e859748886bf6970cab4575e96b7d9380210012d9c542b410d27867de4854",
        "bytes": 2321,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_table/data_augmentation/utils.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "_validate_fixed_recall_value",
            "line": 12,
            "end_line": 15
          },
          {
            "name": "_validate_parameters",
            "line": 18,
            "end_line": 32
          },
          {
            "name": "_validate_inputs",
            "line": 35,
            "end_line": 72
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_table/detection/__init__.py",
        "sha256": "a740359399d771ff506f6222310523dfde490c59f3da2eda22b353ae8ac0e6c9",
        "bytes": 203,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_table/detection/__init__.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": []
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_table/detection/base.py",
        "sha256": "7bbf6f3338a083437c3e3d750623c61c7984d6c66a02eecc8b5ef0ecf4d7f4bc",
        "bytes": 5494,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_table/detection/base.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "DetectionMetric",
            "line": 22,
            "end_line": 145
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_table/detection/sklearn.py",
        "sha256": "26a113d0fc94c629236b92d7e8201ab3b989439170f58680c575247aecb59615",
        "bytes": 2355,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_table/detection/sklearn.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "ScikitLearnClassifierDetectionMetric",
            "line": 12,
            "end_line": 37
          },
          {
            "name": "LogisticDetection",
            "line": 40,
            "end_line": 53
          },
          {
            "name": "SVCDetection",
            "line": 56,
            "end_line": 69
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_table/efficacy/__init__.py",
        "sha256": "1a09e8574c204e2151db08ef87a201a4264a349bee162601d7cf99d950263ac9",
        "bytes": 1094,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_table/efficacy/__init__.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": []
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_table/efficacy/base.py",
        "sha256": "36c7b49ed8b5c0354a78616223fbede4b25ab1a2ad2ecc1957bf7131b16337fc",
        "bytes": 5372,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_table/efficacy/base.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "MLEfficacyMetric",
            "line": 12,
            "end_line": 151
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_table/efficacy/binary.py",
        "sha256": "79b3e8c14125fe2ee4d1b564ace3650b91eeb8d88af9fcb2823eb3bec3f64f46",
        "bytes": 2979,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_table/efficacy/binary.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "BinaryEfficacyMetric",
            "line": 13,
            "end_line": 51
          },
          {
            "name": "BinaryDecisionTreeClassifier",
            "line": 54,
            "end_line": 62
          },
          {
            "name": "BinaryAdaBoostClassifier",
            "line": 65,
            "end_line": 72
          },
          {
            "name": "BinaryLogisticRegression",
            "line": 75,
            "end_line": 83
          },
          {
            "name": "BinaryMLPClassifier",
            "line": 86,
            "end_line": 94
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_table/efficacy/mlefficacy.py",
        "sha256": "a85b9e77907af1e5d98729ba289c6585a0074d33a52a2584df6050a916dcfbb6",
        "bytes": 4213,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_table/efficacy/mlefficacy.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "MLEfficacy",
            "line": 17,
            "end_line": 112
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_table/efficacy/multiclass.py",
        "sha256": "ad0f6ccaa566b97cc5e7a59909dc10a1f4675501ccf483190bf5ab766fbc8b18",
        "bytes": 1793,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_table/efficacy/multiclass.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "f1_macro",
            "line": 11,
            "end_line": 13
          },
          {
            "name": "MulticlassEfficacyMetric",
            "line": 16,
            "end_line": 37
          },
          {
            "name": "MulticlassDecisionTreeClassifier",
            "line": 40,
            "end_line": 51
          },
          {
            "name": "MulticlassMLPClassifier",
            "line": 54,
            "end_line": 62
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_table/efficacy/regression.py",
        "sha256": "9e6b77b34023b51c87114bf8cf8bbbc8cd81cf0c002d26be96324bffc3cbd2b9",
        "bytes": 1389,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_table/efficacy/regression.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "RegressionEfficacyMetric",
            "line": 11,
            "end_line": 32
          },
          {
            "name": "LinearRegression",
            "line": 35,
            "end_line": 42
          },
          {
            "name": "MLPRegressor",
            "line": 45,
            "end_line": 53
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_table/equalized_odds.py",
        "sha256": "f18cc6e9443856593a4e948661b81d5e05433de198841d7011df339aa0aa1490",
        "bytes": 17080,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_table/equalized_odds.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "EqualizedOddsImprovement",
            "line": 24,
            "end_line": 463
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_table/gaussian_mixture.py",
        "sha256": "2b255b10ef82f8b9dd865cb4aeaa83d860c693704ea692ba4fc8994e4c2b5971",
        "bytes": 6826,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_table/gaussian_mixture.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "GMLogLikelihood",
            "line": 16,
            "end_line": 188
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_table/multi_column_pairs.py",
        "sha256": "d322693c644b088bb7f4a65cc24f2aa88603519f6917160bc93a9405530ba846",
        "bytes": 9467,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_table/multi_column_pairs.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "MultiColumnPairsMetric",
            "line": 12,
            "end_line": 147
          },
          {
            "name": "ContinuousKLDivergence",
            "line": 150,
            "end_line": 173
          },
          {
            "name": "DiscreteKLDivergence",
            "line": 176,
            "end_line": 198
          },
          {
            "name": "ContingencySimilarity",
            "line": 201,
            "end_line": 223
          },
          {
            "name": "CorrelationSimilarity",
            "line": 226,
            "end_line": 248
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_table/multi_single_column.py",
        "sha256": "963ff32878d7b6300a945208d0dc742dbaccbbd9901b6739bc51d1132098a361",
        "bytes": 9109,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_table/multi_single_column.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "MultiSingleColumnMetric",
            "line": 10,
            "end_line": 164
          },
          {
            "name": "CSTest",
            "line": 167,
            "end_line": 176
          },
          {
            "name": "KSComplement",
            "line": 179,
            "end_line": 188
          },
          {
            "name": "StatisticSimilarity",
            "line": 191,
            "end_line": 198
          },
          {
            "name": "BoundaryAdherence",
            "line": 201,
            "end_line": 209
          },
          {
            "name": "MissingValueSimilarity",
            "line": 212,
            "end_line": 219
          },
          {
            "name": "CategoryCoverage",
            "line": 222,
            "end_line": 229
          },
          {
            "name": "TVComplement",
            "line": 232,
            "end_line": 239
          },
          {
            "name": "RangeCoverage",
            "line": 242,
            "end_line": 249
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_table/new_row_synthesis.py",
        "sha256": "41b029846ea061945875f697b93dc2d7b2afaa5e0ecefcce23ccbc94b32524f5",
        "bytes": 9247,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_table/new_row_synthesis.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "NewRowSynthesis",
            "line": 14,
            "end_line": 230
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_table/privacy/__init__.py",
        "sha256": "bd68158d71e5deb65047aa390028badccfbe36bc420d3af8acbdee37f25fef02",
        "bytes": 1476,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_table/privacy/__init__.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": []
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_table/privacy/base.py",
        "sha256": "22007aafc132fd7ddfcebb91f61d3d29b339edd19c6bb04f3071033274867b3f",
        "bytes": 14515,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_table/privacy/base.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "CategoricalType",
            "line": 14,
            "end_line": 21
          },
          {
            "name": "CategoricalPrivacyMetric",
            "line": 24,
            "end_line": 176
          },
          {
            "name": "NumericalPrivacyMetric",
            "line": 179,
            "end_line": 331
          },
          {
            "name": "PrivacyAttackerModel",
            "line": 334,
            "end_line": 379
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_table/privacy/cap.py",
        "sha256": "6818eeadd04213e2027c4eda3147eb0149244d398a4c852a480fd07c54dd9d2e",
        "bytes": 14636,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_table/privacy/cap.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "CAPAttacker",
            "line": 15,
            "end_line": 79
          },
          {
            "name": "CategoricalCAP",
            "line": 82,
            "end_line": 165
          },
          {
            "name": "ZeroCAPAttacker",
            "line": 168,
            "end_line": 192
          },
          {
            "name": "CategoricalZeroCAP",
            "line": 195,
            "end_line": 278
          },
          {
            "name": "GeneralizedCAPAttacker",
            "line": 281,
            "end_line": 327
          },
          {
            "name": "CategoricalGeneralizedCAP",
            "line": 330,
            "end_line": 413
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_table/privacy/categorical_sklearn.py",
        "sha256": "2b9418b8052e18fe5da34fd5475d062db6bd3b95322a0273520e694a37a84225",
        "bytes": 7988,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_table/privacy/categorical_sklearn.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "CategoricalSklearnAttacker",
            "line": 18,
            "end_line": 93
          },
          {
            "name": "SVCWrapper",
            "line": 96,
            "end_line": 133
          },
          {
            "name": "NBWrapper",
            "line": 136,
            "end_line": 171
          },
          {
            "name": "CategoricalNBAttacker",
            "line": 174,
            "end_line": 182
          },
          {
            "name": "CategoricalNB",
            "line": 185,
            "end_line": 190
          },
          {
            "name": "CategoricalKNNAttacker",
            "line": 193,
            "end_line": 201
          },
          {
            "name": "CategoricalKNN",
            "line": 204,
            "end_line": 209
          },
          {
            "name": "CategoricalRFAttacker",
            "line": 212,
            "end_line": 220
          },
          {
            "name": "CategoricalRF",
            "line": 223,
            "end_line": 228
          },
          {
            "name": "CategoricalSVMAttacker",
            "line": 231,
            "end_line": 239
          },
          {
            "name": "CategoricalSVM",
            "line": 242,
            "end_line": 247
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_table/privacy/dcr_baseline_protection.py",
        "sha256": "16980b5de40389b0b4032c527b27403a8490de78ab61f8752a986445b2d84d65",
        "bytes": 9158,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_table/privacy/dcr_baseline_protection.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "DCRBaselineProtection",
            "line": 16,
            "end_line": 241
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_table/privacy/dcr_overfitting_protection.py",
        "sha256": "50171c33b477ac5e721d8b2b281de56b17c8b87aed7e7fce0397aae24fbe3e38",
        "bytes": 8851,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_table/privacy/dcr_overfitting_protection.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "DCROverfittingProtection",
            "line": 16,
            "end_line": 215
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_table/privacy/dcr_utils.py",
        "sha256": "ee71436e46f244291b06fdb1f88e9164903c352ebe6729580275434c43dc9992",
        "bytes": 4864,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_table/privacy/dcr_utils.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "_process_dcr_chunk",
            "line": 12,
            "end_line": 52
          },
          {
            "name": "calculate_dcr",
            "line": 55,
            "end_line": 129
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_table/privacy/disclosure_protection.py",
        "sha256": "fc468a877d65f6b067507366f93841ba92669e6cce5a6595286e9fb17a5bdb1c",
        "bytes": 20620,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_table/privacy/disclosure_protection.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "DisclosureProtection",
            "line": 26,
            "end_line": 299
          },
          {
            "name": "DisclosureProtectionEstimate",
            "line": 302,
            "end_line": 528
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_table/privacy/ensemble.py",
        "sha256": "0cd921b8cda7f528e62fb2ff4caaf6781ff635940b634a6a5cc77ea7c9d18874",
        "bytes": 4569,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_table/privacy/ensemble.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "CategoricalEnsembleAttacker",
            "line": 7,
            "end_line": 43
          },
          {
            "name": "CategoricalEnsemble",
            "line": 46,
            "end_line": 121
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_table/privacy/loss.py",
        "sha256": "57984ce92fe0dea666f57cc0f2976f14235c6dfe7f933ffa57d52423ac00c267",
        "bytes": 2703,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_table/privacy/loss.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "LossFunction",
            "line": 7,
            "end_line": 29
          },
          {
            "name": "InverseCDFDistance",
            "line": 32,
            "end_line": 87
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_table/privacy/numerical_sklearn.py",
        "sha256": "cf84cedbbefc458a6b76857c570aacbe700d15588be457252b7750cd26f2f18e",
        "bytes": 4149,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_table/privacy/numerical_sklearn.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "NumericalSklearnAttacker",
            "line": 11,
            "end_line": 59
          },
          {
            "name": "SVRWrapper",
            "line": 62,
            "end_line": 98
          },
          {
            "name": "LRAttacker",
            "line": 101,
            "end_line": 104
          },
          {
            "name": "NumericalLR",
            "line": 107,
            "end_line": 111
          },
          {
            "name": "MLPAttacker",
            "line": 114,
            "end_line": 117
          },
          {
            "name": "NumericalMLP",
            "line": 120,
            "end_line": 124
          },
          {
            "name": "SVRAttacker",
            "line": 127,
            "end_line": 130
          },
          {
            "name": "NumericalSVR",
            "line": 133,
            "end_line": 137
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_table/privacy/radius_nearest_neighbor.py",
        "sha256": "4bbda9621499c2f7715586d02de2ed2b2f282d216b9ec2bd96bfbc81dd396e25",
        "bytes": 4720,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_table/privacy/radius_nearest_neighbor.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "NumericalRadiusNearestNeighborAttacker",
            "line": 9,
            "end_line": 77
          },
          {
            "name": "InverseCDFCutoff",
            "line": 80,
            "end_line": 123
          },
          {
            "name": "NumericalRadiusNearestNeighbor",
            "line": 126,
            "end_line": 134
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_table/privacy/util.py",
        "sha256": "10c0e7b82db9873794d992a62bc3ac885bb9f58641f7f421d20a6b4a16a70dfa",
        "bytes": 4661,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_table/privacy/util.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "majority",
            "line": 6,
            "end_line": 34
          },
          {
            "name": "count_frequency",
            "line": 37,
            "end_line": 55
          },
          {
            "name": "hamming_distance",
            "line": 58,
            "end_line": 80
          },
          {
            "name": "closest_neighbors",
            "line": 83,
            "end_line": 108
          },
          {
            "name": "allow_nan",
            "line": 111,
            "end_line": 129
          },
          {
            "name": "allow_nan_array",
            "line": 132,
            "end_line": 150
          },
          {
            "name": "validate_num_samples_num_iteration",
            "line": 153,
            "end_line": 173
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_table/table_structure.py",
        "sha256": "518b2d29b82200a73c93d55cdba595a0d22f02e5902c2e9dd8c9fcf39edbd03b",
        "bytes": 1997,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_table/table_structure.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "TableStructure",
            "line": 7,
            "end_line": 62
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/single_table/utils.py",
        "sha256": "e40567d3df7777bc96c3daf86abba3db1718d84ae93cd90e65e58ab4926eef48",
        "bytes": 6325,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_table/utils.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "_validate_tables",
            "line": 9,
            "end_line": 16
          },
          {
            "name": "_validate_prediction_column_name",
            "line": 19,
            "end_line": 22
          },
          {
            "name": "_validate_sensitive_column_name",
            "line": 25,
            "end_line": 28
          },
          {
            "name": "_validate_classifier",
            "line": 31,
            "end_line": 37
          },
          {
            "name": "_validate_required_columns",
            "line": 40,
            "end_line": 53
          },
          {
            "name": "_validate_column_values_exist",
            "line": 56,
            "end_line": 73
          },
          {
            "name": "_validate_column_consistency",
            "line": 76,
            "end_line": 93
          },
          {
            "name": "_validate_data_and_metadata",
            "line": 96,
            "end_line": 148
          },
          {
            "name": "_process_data_with_metadata_ml_efficacy_metrics",
            "line": 151,
            "end_line": 159
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/timeseries/README.md",
        "sha256": "8258dca83510a942d389fdd43698ddff0369a8e3e56dd4a4f2f56dec876f2286",
        "bytes": 3359,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/timeseries/README.md",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/timeseries/__init__.py",
        "sha256": "330334edba207fadb9c53a7e9011803de3e0534d6923f4d1993ffa34a2578fbb",
        "bytes": 615,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/timeseries/__init__.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": []
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/timeseries/base.py",
        "sha256": "66a070afd28bcc9edd0193f6912b4ffa7fd0c8412fe4193fa75e9c881c41414c",
        "bytes": 3758,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/timeseries/base.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "TimeSeriesMetric",
            "line": 10,
            "end_line": 103
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/timeseries/detection.py",
        "sha256": "ebe9c437a4df5f792086c02aaba446c479c4dc5be90d4ea8d16a465b5a629c9d",
        "bytes": 4532,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/timeseries/detection.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "TimeSeriesDetectionMetric",
            "line": 14,
            "end_line": 116
          },
          {
            "name": "LSTMDetection",
            "line": 119,
            "end_line": 122
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/timeseries/efficacy/__init__.py",
        "sha256": "0b166f87e62d90d82f7bcd910a8acec250973d5c1fce8abcc5e23cd5596f5210",
        "bytes": 386,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/timeseries/efficacy/__init__.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": []
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/timeseries/efficacy/base.py",
        "sha256": "943c27f9c09177d4c249bf117ce0cb766061d384accaf97d84ea3df06ce2af69",
        "bytes": 4864,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/timeseries/efficacy/base.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "TimeSeriesEfficacyMetric",
            "line": 13,
            "end_line": 128
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/timeseries/efficacy/classification.py",
        "sha256": "cf8ddf5bcc46da69adbda58313a7dc42bae87906ba32fab6b60a8c1ea03690a0",
        "bytes": 526,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/timeseries/efficacy/classification.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "TimeSeriesClassificationEfficacyMetric",
            "line": 7,
            "end_line": 8
          },
          {
            "name": "LSTMClassifierEfficacy",
            "line": 11,
            "end_line": 14
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/timeseries/ml_scorers.py",
        "sha256": "e893d449d64685456066c395f5a292d9212e15e730aeb678d518452c291cc887",
        "bytes": 2152,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/timeseries/ml_scorers.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "_stack",
            "line": 8,
            "end_line": 9
          },
          {
            "name": "_to_numpy",
            "line": 12,
            "end_line": 13
          },
          {
            "name": "_x_to_packed_sequence",
            "line": 16,
            "end_line": 25
          },
          {
            "name": "lstm_classifier",
            "line": 28,
            "end_line": 69
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/utils.py",
        "sha256": "381dc7813a2b464b9c536b41f5dde21124b3ebf711d775efa9c180c6029f1411",
        "bytes": 12028,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/utils.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "nested_attrs_meta",
            "line": 11,
            "end_line": 41
          },
          {
            "name": "get_frequencies",
            "line": 44,
            "end_line": 72
          },
          {
            "name": "get_missing_percentage",
            "line": 75,
            "end_line": 86
          },
          {
            "name": "get_cardinality_distribution",
            "line": 89,
            "end_line": 110
          },
          {
            "name": "is_datetime",
            "line": 113,
            "end_line": 128
          },
          {
            "name": "discretize_column",
            "line": 131,
            "end_line": 150
          },
          {
            "name": "HyperTransformer",
            "line": 153,
            "end_line": 253
          },
          {
            "name": "_get_table_name_from_metadata",
            "line": 256,
            "end_line": 262
          },
          {
            "name": "get_columns_from_metadata",
            "line": 265,
            "end_line": 280
          },
          {
            "name": "get_primary_key_from_metadata",
            "line": 283,
            "end_line": 298
          },
          {
            "name": "get_type_from_column_meta",
            "line": 301,
            "end_line": 312
          },
          {
            "name": "get_alternate_keys",
            "line": 315,
            "end_line": 340
          },
          {
            "name": "get_sequence_index",
            "line": 343,
            "end_line": 358
          },
          {
            "name": "get_table_data_from_dict",
            "line": 361,
            "end_line": 376
          },
          {
            "name": "strip_characters",
            "line": 379,
            "end_line": 397
          },
          {
            "name": "_cast_to_iterable",
            "line": 400,
            "end_line": 405
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/visualization.py",
        "sha256": "58b47a866b71b9e26958214a3839a6f788c257afc5d36e49ec4fc0b814f2ad0e",
        "bytes": 30419,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/visualization.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "set_plotly_config",
            "line": 17,
            "end_line": 46
          },
          {
            "name": "_generate_column_bar_plot",
            "line": 49,
            "end_line": 85
          },
          {
            "name": "_generate_heatmap_plot",
            "line": 88,
            "end_line": 121
          },
          {
            "name": "_generate_box_plot",
            "line": 124,
            "end_line": 157
          },
          {
            "name": "_generate_violin_plot",
            "line": 160,
            "end_line": 184
          },
          {
            "name": "_generate_scatter_plot",
            "line": 187,
            "end_line": 225
          },
          {
            "name": "_generate_column_distplot",
            "line": 228,
            "end_line": 270
          },
          {
            "name": "_generate_column_plot",
            "line": 273,
            "end_line": 407
          },
          {
            "name": "_get_max_between_datasets",
            "line": 410,
            "end_line": 417
          },
          {
            "name": "_get_min_between_datasets",
            "line": 420,
            "end_line": 427
          },
          {
            "name": "_generate_cardinality_plot",
            "line": 430,
            "end_line": 447
          },
          {
            "name": "_get_cardinality",
            "line": 450,
            "end_line": 469
          },
          {
            "name": "get_cardinality_plot",
            "line": 473,
            "end_line": 537
          },
          {
            "name": "get_column_plot",
            "line": 541,
            "end_line": 605
          },
          {
            "name": "get_column_pair_plot",
            "line": 609,
            "end_line": 691
          },
          {
            "name": "_generate_line_plot",
            "line": 694,
            "end_line": 795
          },
          {
            "name": "get_column_line_plot",
            "line": 798,
            "end_line": 881
          }
        ]
      },
      {
        "path": "sources/SDMetrics-0.29.0/sdmetrics/warnings.py",
        "sha256": "e16ca12d859f9b16c6f6313d4c784722f3d566dc342caa88c2df076a96e09065",
        "bytes": 296,
        "repository": "https://github.com/sdv-dev/SDMetrics",
        "revision": "c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/warnings.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "SDMetricsWarning",
            "line": 4,
            "end_line": 5
          },
          {
            "name": "ConstantInputWarning",
            "line": 8,
            "end_line": 12
          }
        ]
      },
      {
        "path": "sources/SDV-1.37.0/LICENSE",
        "sha256": "fcaa94d4732eb6af1a75ef2282e286786f3ca07e951b8e138b543fda19baf302",
        "bytes": 4818,
        "repository": "https://github.com/sdv-dev/SDV",
        "revision": "9dcaf43d14f8aee1a30408e02fb1495b7c549401",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDV/9dcaf43d14f8aee1a30408e02fb1495b7c549401/LICENSE",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDV-1.37.0/pyproject.toml",
        "sha256": "158deced0bcf8b223ec7ba02ca21868675e8ba08baa4775ef9f4ceb4b3894392",
        "bytes": 6288,
        "repository": "https://github.com/sdv-dev/SDV",
        "revision": "9dcaf43d14f8aee1a30408e02fb1495b7c549401",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDV/9dcaf43d14f8aee1a30408e02fb1495b7c549401/pyproject.toml",
        "acquisition": "archive_member_bytes"
      },
      {
        "path": "sources/SDV-1.37.0/sdv/datasets/demo.py",
        "sha256": "8b46fdc30048413ba103458971537dcee1f13d2d1a4f206159bc3768cc39d8ff",
        "bytes": 27703,
        "repository": "https://github.com/sdv-dev/SDV",
        "revision": "9dcaf43d14f8aee1a30408e02fb1495b7c549401",
        "url": "https://raw.githubusercontent.com/sdv-dev/SDV/9dcaf43d14f8aee1a30408e02fb1495b7c549401/sdv/datasets/demo.py",
        "acquisition": "archive_member_bytes",
        "top_level_symbols": [
          {
            "name": "_validate_modalities",
            "line": 31,
            "end_line": 34
          },
          {
            "name": "_validate_output_folder",
            "line": 37,
            "end_line": 42
          },
          {
            "name": "_create_s3_client",
            "line": 45,
            "end_line": 54
          },
          {
            "name": "_get_data_from_bucket",
            "line": 57,
            "end_line": 73
          },
          {
            "name": "_get_dataset_name_from_prefix",
            "line": 76,
            "end_line": 77
          },
          {
            "name": "_list_objects",
            "line": 80,
            "end_line": 117
          },
          {
            "name": "_search_contents_keys",
            "line": 120,
            "end_line": 142
          },
          {
            "name": "_find_data_zip_key",
            "line": 145,
            "end_line": 171
          },
          {
            "name": "_get_first_v1_metadata_bytes",
            "line": 174,
            "end_line": 211
          },
          {
            "name": "_download_text_file_error_message",
            "line": 214,
            "end_line": 227
          },
          {
            "name": "_download_error_message",
            "line": 230,
            "end_line": 242
          },
          {
            "name": "_list_modality_error_message",
            "line": 245,
            "end_line": 250
          },
          {
            "name": "handle_aws_client_errors",
            "line": 253,
            "end_line": 284
          },
          {
            "name": "_download",
            "line": 287,
            "end_line": 328
          },
          {
            "name": "_load_data_from_zip",
            "line": 331,
            "end_line": 391
          },
          {
            "name": "_get_metadata",
            "line": 394,
            "end_line": 433
          },
          {
            "name": "download_demo",
            "line": 437,
            "end_line": 488
          },
          {
            "name": "_iter_metainfo_yaml_entries",
            "line": 491,
            "end_line": 510
          },
          {
            "name": "_get_info_from_yaml_key",
            "line": 513,
            "end_line": 516
          },
          {
            "name": "_parse_size_mb",
            "line": 519,
            "end_line": 527
          },
          {
            "name": "_parse_num_tables",
            "line": 530,
            "end_line": 548
          },
          {
            "name": "get_available_demos",
            "line": 552,
            "end_line": 593
          },
          {
            "name": "_find_text_key",
            "line": 596,
            "end_line": 619
          },
          {
            "name": "_validate_text_file_content",
            "line": 622,
            "end_line": 631
          },
          {
            "name": "_raise_warnings",
            "line": 634,
            "end_line": 646
          },
          {
            "name": "_save_document",
            "line": 649,
            "end_line": 666
          },
          {
            "name": "_get_text_file_content",
            "line": 670,
            "end_line": 717
          },
          {
            "name": "get_source",
            "line": 721,
            "end_line": 754
          },
          {
            "name": "get_readme",
            "line": 757,
            "end_line": 790
          }
        ]
      },
      {
        "path": "sources/sdgym-benchmark-raw.py",
        "sha256": "d257508fcb7ceff3b0d2a1f8c33eba91a27aa07b1a9997dbce86062ea243e2cc",
        "bytes": 67621,
        "url": "https://raw.githubusercontent.com/sdv-dev/SDGym/3f8190d8b1cc9110820b271fcd29fba23e31dc30/sdgym/benchmark.py",
        "acquisition": "downloaded_https_bytes",
        "top_level_symbols": [
          {
            "name": "DatasetInfo",
            "line": 116,
            "end_line": 123
          },
          {
            "name": "JobArgs",
            "line": 126,
            "end_line": 137
          },
          {
            "name": "_import_and_validate_synthesizers",
            "line": 140,
            "end_line": 196
          },
          {
            "name": "_get_metainfo_increment",
            "line": 199,
            "end_line": 233
          },
          {
            "name": "_setup_output_destination_aws",
            "line": 236,
            "end_line": 283
          },
          {
            "name": "_setup_output_destination",
            "line": 286,
            "end_line": 343
          },
          {
            "name": "_resolve_dataset",
            "line": 346,
            "end_line": 409
          },
          {
            "name": "_generate_job_args_list",
            "line": 412,
            "end_line": 472
          },
          {
            "name": "_synthesize",
            "line": 475,
            "end_line": 558
          },
          {
            "name": "_compute_scores",
            "line": 561,
            "end_line": 655
          },
          {
            "name": "_score",
            "line": 658,
            "end_line": 759
          },
          {
            "name": "multiprocessing_context",
            "line": 763,
            "end_line": 779
          },
          {
            "name": "_score_with_timeout",
            "line": 782,
            "end_line": 834
          },
          {
            "name": "_format_output",
            "line": 837,
            "end_line": 891
          },
          {
            "name": "_get_s3_client_from_result_writer",
            "line": 894,
            "end_line": 898
          },
          {
            "name": "_load_from_dataset_info",
            "line": 901,
            "end_line": 923
          },
          {
            "name": "_run_job",
            "line": 926,
            "end_line": 1001
          },
          {
            "name": "_run_jobs",
            "line": 1004,
            "end_line": 1023
          },
          {
            "name": "_get_empty_dataframe",
            "line": 1026,
            "end_line": 1054
          },
          {
            "name": "_check_write_permissions",
            "line": 1057,
            "end_line": 1068
          },
          {
            "name": "_validate_output_destination",
            "line": 1071,
            "end_line": 1090
          },
          {
            "name": "_write_metainfo_file",
            "line": 1093,
            "end_line": 1132
          },
          {
            "name": "_update_metainfo_file",
            "line": 1135,
            "end_line": 1139
          },
          {
            "name": "_ensure_uniform_included",
            "line": 1142,
            "end_line": 1152
          },
          {
            "name": "_fill_adjusted_scores_with_none",
            "line": 1155,
            "end_line": 1161
          },
          {
            "name": "_add_adjusted_scores",
            "line": 1164,
            "end_line": 1226
          },
          {
            "name": "benchmark_single_table",
            "line": 1229,
            "end_line": 1351
          },
          {
            "name": "_validate_aws_inputs",
            "line": 1354,
            "end_line": 1391
          },
          {
            "name": "_store_job_args_in_s3",
            "line": 1394,
            "end_line": 1415
          },
          {
            "name": "_get_s3_script_content",
            "line": 1418,
            "end_line": 1442
          },
          {
            "name": "_get_user_data_script",
            "line": 1445,
            "end_line": 1485
          },
          {
            "name": "_run_on_aws",
            "line": 1488,
            "end_line": 1542
          },
          {
            "name": "benchmark_single_table_aws",
            "line": 1545,
            "end_line": 1652
          },
          {
            "name": "benchmark_multi_table",
            "line": 1655,
            "end_line": 1767
          },
          {
            "name": "benchmark_multi_table_aws",
            "line": 1770,
            "end_line": 1865
          }
        ]
      },
      {
        "path": "sources/sdgym-v0.15.1-ref.json",
        "sha256": "dbdebb6b0714e90e99e03b4255c89fadfa639507e2f2f0c464255d75a76a040d",
        "bytes": 376,
        "url": "https://api.github.com/repos/sdv-dev/SDGym/git/ref/tags/v0.15.1",
        "acquisition": "downloaded_https_bytes"
      },
      {
        "path": "sources/sdgym-v0.15.1-release.json",
        "sha256": "67b90d188d85a41211bb6c91527b0cf8898bd51696d2b58bc4941606755d50da",
        "bytes": 2258,
        "url": "https://api.github.com/repos/sdv-dev/SDGym/releases/tags/v0.15.1",
        "acquisition": "downloaded_https_bytes"
      },
      {
        "path": "sources/sdgym-v0.15.1.tar.gz",
        "sha256": "fa551571f1c17978067f3a86037c5a523fd673048547200e70a9266561018468",
        "bytes": 1044652,
        "url": "https://codeload.github.com/sdv-dev/SDGym/tar.gz/refs/tags/v0.15.1",
        "acquisition": "downloaded_https_bytes"
      },
      {
        "path": "sources/sdmetrics-dcr-baseline-raw.py",
        "sha256": "16980b5de40389b0b4032c527b27403a8490de78ab61f8752a986445b2d84d65",
        "bytes": 9158,
        "url": "https://raw.githubusercontent.com/sdv-dev/SDMetrics/c1d9cfdac838dcf0b5a7c40423dfc63f16d6108a/sdmetrics/single_table/privacy/dcr_baseline_protection.py",
        "acquisition": "downloaded_https_bytes",
        "top_level_symbols": [
          {
            "name": "DCRBaselineProtection",
            "line": 16,
            "end_line": 241
          }
        ]
      },
      {
        "path": "sources/sdmetrics-v0.29.0-ref.json",
        "sha256": "bae97b4bb4198e0bd99779268c3f40ea9434e8032a79743e4616757c5c130d8f",
        "bytes": 384,
        "url": "https://api.github.com/repos/sdv-dev/SDMetrics/git/ref/tags/v0.29.0",
        "acquisition": "downloaded_https_bytes"
      },
      {
        "path": "sources/sdmetrics-v0.29.0.tar.gz",
        "sha256": "8c19a4558b4686f0553444028fe0bf8286aaae9172cbc9ad97897ca4afc14350",
        "bytes": 686256,
        "url": "https://codeload.github.com/sdv-dev/SDMetrics/tar.gz/refs/tags/v0.29.0",
        "acquisition": "downloaded_https_bytes"
      },
      {
        "path": "sources/sdv-v1.37.0-ref.json",
        "sha256": "a713a1afaf4703bd347355a43da182c454acd4b2ed4936d8940b6f5dfbc94468",
        "bytes": 372,
        "url": "https://api.github.com/repos/sdv-dev/SDV/git/ref/tags/v1.37.0",
        "acquisition": "downloaded_https_bytes"
      },
      {
        "path": "sources/sdv-v1.37.0.tar.gz",
        "sha256": "4b44129973a3c514974b132e7543667f49e229b666c0bb13d07a7540067a2c72",
        "bytes": 2054158,
        "url": "https://codeload.github.com/sdv-dev/SDV/tar.gz/refs/tags/v1.37.0",
        "acquisition": "downloaded_https_bytes"
      }
    ]
  },
  "sdnist_all_acquired_source_refs": {
    "commit": "f048b1c2ca3815239982ac181ec8cd01840fc351",
    "tag": "v2.5.0",
    "sources": [
      {
        "repository_path": "README.md",
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/README.md",
        "commit": "f048b1c2ca3815239982ac181ec8cd01840fc351",
        "sha256": "476c40e19baeca5006b98506eb21055777a23a5181dcc35bfe5a3b73466ab955",
        "bytes": 18128
      },
      {
        "repository_path": "LICENSE",
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/LICENSE",
        "commit": "f048b1c2ca3815239982ac181ec8cd01840fc351",
        "sha256": "8e6833bd6bd35dadd415147ba53a8eca4c3d31c53cb589e97abba6a4efd5b953",
        "bytes": 1830
      },
      {
        "repository_path": "setup.py",
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/setup.py",
        "commit": "f048b1c2ca3815239982ac181ec8cd01840fc351",
        "sha256": "a7666d82e788e29276bf17c9ee62d9edb3fdd158e302a5dd63f13aa49d0f7359",
        "bytes": 1706
      },
      {
        "repository_path": "requirements.txt",
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/requirements.txt",
        "commit": "f048b1c2ca3815239982ac181ec8cd01840fc351",
        "sha256": "0c0b013b0921486fdfdba4f64c221d3c8ba8aa48a4b88d6b0007430e93fc5d2d",
        "bytes": 364
      },
      {
        "repository_path": "BenchmarkData/README.md",
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/BenchmarkData/README.md",
        "commit": "f048b1c2ca3815239982ac181ec8cd01840fc351",
        "sha256": "44c13520da05a04b6309f39b09ec577b0ac18f10dcedc0fa8f0f2be7da2131ab",
        "bytes": 10447
      },
      {
        "repository_path": "sdnist/__init__.py",
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/sdnist/__init__.py",
        "commit": "f048b1c2ca3815239982ac181ec8cd01840fc351",
        "sha256": "f2c4170ba17b85093eba5e49e01d193b2491422e39e8d432eb0e4fb9a5b10417",
        "bytes": 4003
      },
      {
        "repository_path": "sdnist/__main__.py",
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/sdnist/__main__.py",
        "commit": "f048b1c2ca3815239982ac181ec8cd01840fc351",
        "sha256": "2659461d5a3472bb4d8212eb9746fc1c3b353649e4191e925b9c10845f727c8a",
        "bytes": 119
      },
      {
        "repository_path": "sdnist/challenge/README.md",
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/sdnist/challenge/README.md",
        "commit": "f048b1c2ca3815239982ac181ec8cd01840fc351",
        "sha256": "7ce76639b0cb228009bacc60a51b0147de7e171d8c9dc08ae052e9fa9bb1f980",
        "bytes": 72
      },
      {
        "repository_path": "sdnist/challenge/__init__.py",
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/sdnist/challenge/__init__.py",
        "commit": "f048b1c2ca3815239982ac181ec8cd01840fc351",
        "sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
        "bytes": 0
      },
      {
        "repository_path": "sdnist/challenge/baseline.py",
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/sdnist/challenge/baseline.py",
        "commit": "f048b1c2ca3815239982ac181ec8cd01840fc351",
        "sha256": "e4dc0e6e3c2b64065a53acfee01425e4857cea00fc6f13efbebe1654e5ae9f21",
        "bytes": 1344
      },
      {
        "repository_path": "sdnist/challenge/submission.py",
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/sdnist/challenge/submission.py",
        "commit": "f048b1c2ca3815239982ac181ec8cd01840fc351",
        "sha256": "33f861ef4bbabddd1d6338e55d67a4632b0854b4bec716fc50234a203ffcd2d9",
        "bytes": 7883
      },
      {
        "repository_path": "sdnist/challenge/subsample.py",
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/sdnist/challenge/subsample.py",
        "commit": "f048b1c2ca3815239982ac181ec8cd01840fc351",
        "sha256": "65e2a76a0048f786b4fc53d9a293502437ea418df01cf7c52d441967d8edff3c",
        "bytes": 528
      },
      {
        "repository_path": "sdnist/load.py",
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/sdnist/load.py",
        "commit": "f048b1c2ca3815239982ac181ec8cd01840fc351",
        "sha256": "fc3671145a46c33d875bbf0986bb7fdc536cc5be6b3e3f72d12d60e7c18f23fa",
        "bytes": 11393
      },
      {
        "repository_path": "sdnist/metrics/__init__.py",
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/sdnist/metrics/__init__.py",
        "commit": "f048b1c2ca3815239982ac181ec8cd01840fc351",
        "sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
        "bytes": 0
      },
      {
        "repository_path": "sdnist/metrics/apparent_match_dist.py",
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/sdnist/metrics/apparent_match_dist.py",
        "commit": "f048b1c2ca3815239982ac181ec8cd01840fc351",
        "sha256": "5038571c51699483d3e4cf82453f0e0ecf44fe84022c4b7586aec25ae664deb6",
        "bytes": 2218
      },
      {
        "repository_path": "sdnist/metrics/disco.py",
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/sdnist/metrics/disco.py",
        "commit": "f048b1c2ca3815239982ac181ec8cd01840fc351",
        "sha256": "d8616eea5511f51d8f9ff4e8c2937d9476652a7d020dc7a28ec7aa2e3badc885",
        "bytes": 18769
      },
      {
        "repository_path": "sdnist/metrics/graph_edge_map.py",
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/sdnist/metrics/graph_edge_map.py",
        "commit": "f048b1c2ca3815239982ac181ec8cd01840fc351",
        "sha256": "337c3d7f50dd2e100dc0b5bb40188328f00dbd742664bdd2ba474ce10fe26905",
        "bytes": 276
      },
      {
        "repository_path": "sdnist/metrics/hoc.py",
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/sdnist/metrics/hoc.py",
        "commit": "f048b1c2ca3815239982ac181ec8cd01840fc351",
        "sha256": "cf51dcaae7c1b49082ef80f261b3a72f24c1fe9f9504911e62c5c98bd071ac3d",
        "bytes": 3518
      },
      {
        "repository_path": "sdnist/metrics/inconsistency.py",
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/sdnist/metrics/inconsistency.py",
        "commit": "f048b1c2ca3815239982ac181ec8cd01840fc351",
        "sha256": "8a4b3f30c0d3d253928e32885b0c6a886ebe5b5fbb7f6c99542879cc12d034f0",
        "bytes": 18220
      },
      {
        "repository_path": "sdnist/metrics/kmarg_old.py",
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/sdnist/metrics/kmarg_old.py",
        "commit": "f048b1c2ca3815239982ac181ec8cd01840fc351",
        "sha256": "28f3b8f910b5084e1bed7ddd609c1ef25d96a15f91bd43dda8e12c6ced4ab2ae",
        "bytes": 11971
      },
      {
        "repository_path": "sdnist/metrics/kmarginal.py",
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/sdnist/metrics/kmarginal.py",
        "commit": "f048b1c2ca3815239982ac181ec8cd01840fc351",
        "sha256": "299906d590f647902de6d6f3c31548750c797b260493f6bc678f82f315771321",
        "bytes": 6452
      },
      {
        "repository_path": "sdnist/metrics/pca.py",
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/sdnist/metrics/pca.py",
        "commit": "f048b1c2ca3815239982ac181ec8cd01840fc351",
        "sha256": "3bd4535987dde781982121b94e22382d72d969ed7cb6e1cc39224956d8d88c83",
        "bytes": 9520
      },
      {
        "repository_path": "sdnist/metrics/pearson_correlation.py",
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/sdnist/metrics/pearson_correlation.py",
        "commit": "f048b1c2ca3815239982ac181ec8cd01840fc351",
        "sha256": "a1bed7b365a6571a2337e96fd4d7a72e99b04dcf8635bfe1a68529f9fe985eec",
        "bytes": 1827
      },
      {
        "repository_path": "sdnist/metrics/propensity.py",
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/sdnist/metrics/propensity.py",
        "commit": "f048b1c2ca3815239982ac181ec8cd01840fc351",
        "sha256": "78890e42d3b5752f3ec6c53f04b4ccc032aad4e591df28f3c28a375959c16c16",
        "bytes": 3759
      },
      {
        "repository_path": "sdnist/metrics/regression.py",
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/sdnist/metrics/regression.py",
        "commit": "f048b1c2ca3815239982ac181ec8cd01840fc351",
        "sha256": "82bda437b4ff6ccb59dac680b2bdfcac39cea2dfc37c2eb00546d9eb961bc188",
        "bytes": 8857
      },
      {
        "repository_path": "sdnist/metrics/unique_exact_matches.py",
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/sdnist/metrics/unique_exact_matches.py",
        "commit": "f048b1c2ca3815239982ac181ec8cd01840fc351",
        "sha256": "51f2db16824510ab8f129e26f0cfd80e9646ad66c6226732ed52ded776238202",
        "bytes": 1711
      },
      {
        "repository_path": "sdnist/metrics/univariate.py",
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/sdnist/metrics/univariate.py",
        "commit": "f048b1c2ca3815239982ac181ec8cd01840fc351",
        "sha256": "24c4ecab42fffc5c73a30eadc4a3451611d457ff7f0a83bb7f14af2deb6bad7a",
        "bytes": 13180
      },
      {
        "repository_path": "sdnist/preprocess/README.md",
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/sdnist/preprocess/README.md",
        "commit": "f048b1c2ca3815239982ac181ec8cd01840fc351",
        "sha256": "9b2a1f36ec7ee4f053f040375238ded48704389b780b3c430abd14afdd080a3e",
        "bytes": 63
      },
      {
        "repository_path": "sdnist/preprocess/__init__.py",
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/sdnist/preprocess/__init__.py",
        "commit": "f048b1c2ca3815239982ac181ec8cd01840fc351",
        "sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
        "bytes": 0
      },
      {
        "repository_path": "sdnist/preprocess/census/__init__.py",
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/sdnist/preprocess/census/__init__.py",
        "commit": "f048b1c2ca3815239982ac181ec8cd01840fc351",
        "sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
        "bytes": 0
      },
      {
        "repository_path": "sdnist/preprocess/census/clean_data.py",
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/sdnist/preprocess/census/clean_data.py",
        "commit": "f048b1c2ca3815239982ac181ec8cd01840fc351",
        "sha256": "a75b8b624904257d29d5d8995c2e42b8e5b9abba132bd5d3d0f3ed248e9777e0",
        "bytes": 2374
      },
      {
        "repository_path": "sdnist/preprocess/census/create_parameters_and_csv_kwargs.py",
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/sdnist/preprocess/census/create_parameters_and_csv_kwargs.py",
        "commit": "f048b1c2ca3815239982ac181ec8cd01840fc351",
        "sha256": "37a7113f0962f1b840a2dc421326def9ec6059a03f19aacdec4d1da283e49b0d",
        "bytes": 3075
      },
      {
        "repository_path": "sdnist/preprocess/census/finalize_data.py",
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/sdnist/preprocess/census/finalize_data.py",
        "commit": "f048b1c2ca3815239982ac181ec8cd01840fc351",
        "sha256": "a220ddd0d2335a1a4db3d6ae22849ca1bdfc95e84d98bcddd55ac494cadcdc23",
        "bytes": 1844
      },
      {
        "repository_path": "sdnist/preprocess/census/sim_individuals.py",
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/sdnist/preprocess/census/sim_individuals.py",
        "commit": "f048b1c2ca3815239982ac181ec8cd01840fc351",
        "sha256": "ef5f63b2a34cdc03825aaec2ccc4f63c878779f882bae7439698e2dd32037be9",
        "bytes": 4310
      },
      {
        "repository_path": "sdnist/report/__init__.py",
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/sdnist/report/__init__.py",
        "commit": "f048b1c2ca3815239982ac181ec8cd01840fc351",
        "sha256": "1eb8e1262beebc7165c46a0e30a62570d28b5ad13c2a55a20e6512f4f4ce26e3",
        "bytes": 296
      },
      {
        "repository_path": "sdnist/report/__main__.py",
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/sdnist/report/__main__.py",
        "commit": "f048b1c2ca3815239982ac181ec8cd01840fc351",
        "sha256": "c47b842ea6ed047e36e1f2e3c0eccbe4436256980000dd6326c2a21fac31654c",
        "bytes": 6059
      },
      {
        "repository_path": "sdnist/report/common.py",
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/sdnist/report/common.py",
        "commit": "f048b1c2ca3815239982ac181ec8cd01840fc351",
        "sha256": "a40db6714b3ca8b85b21806c3c8b341b972bee3900382f64141a4574bc7e39fc",
        "bytes": 103
      },
      {
        "repository_path": "sdnist/report/config.json",
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/sdnist/report/config.json",
        "commit": "f048b1c2ca3815239982ac181ec8cd01840fc351",
        "sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
        "bytes": 0
      },
      {
        "repository_path": "sdnist/report/dataset/__init__.py",
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/sdnist/report/dataset/__init__.py",
        "commit": "f048b1c2ca3815239982ac181ec8cd01840fc351",
        "sha256": "55572921975c3a4a9180a8f5f8fcb45d30aa47acbac953737d3767ebe9f363eb",
        "bytes": 17960
      },
      {
        "repository_path": "sdnist/report/dataset/binning.py",
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/sdnist/report/dataset/binning.py",
        "commit": "f048b1c2ca3815239982ac181ec8cd01840fc351",
        "sha256": "5d8756f885f245a19290207173a8490193047165915ad875af0a793870cdcd1c",
        "bytes": 10041
      },
      {
        "repository_path": "sdnist/report/dataset/data_dict.py",
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/sdnist/report/dataset/data_dict.py",
        "commit": "f048b1c2ca3815239982ac181ec8cd01840fc351",
        "sha256": "b5fc51bb85bb78fbff279f6fe8e80fa043880cc60dc6c6afaff9766d41af06c1",
        "bytes": 2507
      },
      {
        "repository_path": "sdnist/report/dataset/transform.py",
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/sdnist/report/dataset/transform.py",
        "commit": "f048b1c2ca3815239982ac181ec8cd01840fc351",
        "sha256": "d9f87be714978a42b0485c36fc6849c2b05dc32fb5b2cb713d89cdffcb2bc9a4",
        "bytes": 6221
      },
      {
        "repository_path": "sdnist/report/dataset/validate.py",
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/sdnist/report/dataset/validate.py",
        "commit": "f048b1c2ca3815239982ac181ec8cd01840fc351",
        "sha256": "43e18247bac45149cf454e37d0c0c6cd2ea16919d751e0760ee0e818e5c8e096",
        "bytes": 8690
      },
      {
        "repository_path": "sdnist/report/generate.py",
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/sdnist/report/generate.py",
        "commit": "f048b1c2ca3815239982ac181ec8cd01840fc351",
        "sha256": "c324ee433c768f3e5885f3c5194da2d4dbec1c8e32d537057b2fa3772ce807b8",
        "bytes": 3471
      },
      {
        "repository_path": "sdnist/report/plots/__init__.py",
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/sdnist/report/plots/__init__.py",
        "commit": "f048b1c2ca3815239982ac181ec8cd01840fc351",
        "sha256": "9991e3f3527898e43044a6b9d213d368529f5ae18ba0376341194e4b5562224f",
        "bytes": 359
      },
      {
        "repository_path": "sdnist/report/plots/apparent_match_dist.py",
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/sdnist/report/plots/apparent_match_dist.py",
        "commit": "f048b1c2ca3815239982ac181ec8cd01840fc351",
        "sha256": "04fea8aa5ea4ef320fe0434c70aeef82c770448aaf7e39e1231d516a0ef6e83b",
        "bytes": 3138
      },
      {
        "repository_path": "sdnist/report/plots/correlation.py",
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/sdnist/report/plots/correlation.py",
        "commit": "f048b1c2ca3815239982ac181ec8cd01840fc351",
        "sha256": "6f894c837c57f97659d22753e8cc1b94c41aad217d2265535167a12e72932d58",
        "bytes": 3558
      },
      {
        "repository_path": "sdnist/report/plots/grid.py",
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/sdnist/report/plots/grid.py",
        "commit": "f048b1c2ca3815239982ac181ec8cd01840fc351",
        "sha256": "43ab59685e2920cec6e84fa0f281c468b75befa9f46cd1f4e5077eda8c95b613",
        "bytes": 4337
      },
      {
        "repository_path": "sdnist/report/plots/pearson_correlation.py",
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/sdnist/report/plots/pearson_correlation.py",
        "commit": "f048b1c2ca3815239982ac181ec8cd01840fc351",
        "sha256": "5deaebc97bef3c4a6aed7530f8db11a024cf8b0fa72366fc37e37ea24867caa1",
        "bytes": 1832
      },
      {
        "repository_path": "sdnist/report/plots/propensity.py",
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/sdnist/report/plots/propensity.py",
        "commit": "f048b1c2ca3815239982ac181ec8cd01840fc351",
        "sha256": "639f8349485ae848b818a88150b32b7ea145bc923d0791163558840b161f3cad",
        "bytes": 2816
      },
      {
        "repository_path": "sdnist/report/report_data.py",
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/sdnist/report/report_data.py",
        "commit": "f048b1c2ca3815239982ac181ec8cd01840fc351",
        "sha256": "e8fd8cdc3841877ebc1ae4435a6aaaccce55d83b67d98ef1328aceeeaa621dd3",
        "bytes": 8343
      },
      {
        "repository_path": "sdnist/report/score/__init__.py",
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/sdnist/report/score/__init__.py",
        "commit": "f048b1c2ca3815239982ac181ec8cd01840fc351",
        "sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
        "bytes": 0
      },
      {
        "repository_path": "sdnist/report/score/paragraphs.py",
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/sdnist/report/score/paragraphs.py",
        "commit": "f048b1c2ca3815239982ac181ec8cd01840fc351",
        "sha256": "42d1ef069136bf9c9c3872f359244e9516da36d9813eed4a955844207bb3998d",
        "bytes": 9692
      },
      {
        "repository_path": "sdnist/report/score/privacy.py",
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/sdnist/report/score/privacy.py",
        "commit": "f048b1c2ca3815239982ac181ec8cd01840fc351",
        "sha256": "162686a7146ead14518484009b0aa127533381e18fe4e2deb9b528fcbde35d23",
        "bytes": 8370
      },
      {
        "repository_path": "sdnist/report/score/utility/__init__.py",
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/sdnist/report/score/utility/__init__.py",
        "commit": "f048b1c2ca3815239982ac181ec8cd01840fc351",
        "sha256": "4c8080b08d71afc3330a18ed6a00ec5506b8766f71f243d570bd2953d4b5fa00",
        "bytes": 5712
      },
      {
        "repository_path": "sdnist/report/score/utility/interfaces/__init__.py",
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/sdnist/report/score/utility/interfaces/__init__.py",
        "commit": "f048b1c2ca3815239982ac181ec8cd01840fc351",
        "sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
        "bytes": 0
      },
      {
        "repository_path": "sdnist/report/score/utility/interfaces/inconsistency.py",
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/sdnist/report/score/utility/interfaces/inconsistency.py",
        "commit": "f048b1c2ca3815239982ac181ec8cd01840fc351",
        "sha256": "707bd08fe84ea5a1ede9dc108f4a091419d55fca69672fae20c7dd212033676a",
        "bytes": 5961
      },
      {
        "repository_path": "sdnist/report/score/utility/interfaces/kmarginal/__init__.py",
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/sdnist/report/score/utility/interfaces/kmarginal/__init__.py",
        "commit": "f048b1c2ca3815239982ac181ec8cd01840fc351",
        "sha256": "5d2f2bfedec9562e59d6a3e517e459687788d1c828e324770a1ece95ad947b20",
        "bytes": 13745
      },
      {
        "repository_path": "sdnist/report/score/utility/interfaces/kmarginal/detailed_breakdown.py",
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/sdnist/report/score/utility/interfaces/kmarginal/detailed_breakdown.py",
        "commit": "f048b1c2ca3815239982ac181ec8cd01840fc351",
        "sha256": "7692ff1b745b1b49aec24787dd654442b3b0db6e5d5ab0e6836a6b9546773ab8",
        "bytes": 4215
      },
      {
        "repository_path": "sdnist/report/score/utility/interfaces/kmarginal/stable_feature_scores.py",
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/sdnist/report/score/utility/interfaces/kmarginal/stable_feature_scores.py",
        "commit": "f048b1c2ca3815239982ac181ec8cd01840fc351",
        "sha256": "8b32794acf8e43458866d5726424ff920bd239713bb5411f4570cee027ba58e1",
        "bytes": 3210
      },
      {
        "repository_path": "sdnist/report/score/utility/interfaces/kmarginal/subsample_score.py",
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/sdnist/report/score/utility/interfaces/kmarginal/subsample_score.py",
        "commit": "f048b1c2ca3815239982ac181ec8cd01840fc351",
        "sha256": "cfd4dcfd23948220259fbf08d1ee1e543543deb2d85fc65bdd9c07943ca22e6e",
        "bytes": 1831
      },
      {
        "repository_path": "sdnist/report/score/utility/interfaces/linear_regression.py",
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/sdnist/report/score/utility/interfaces/linear_regression.py",
        "commit": "f048b1c2ca3815239982ac181ec8cd01840fc351",
        "sha256": "b3a22c7c7a4add91e9dac81ad8d9a12d149809b9e8016f3404efba0b8590d7ba",
        "bytes": 7136
      },
      {
        "repository_path": "sdnist/report/score/utility/interfaces/pca.py",
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/sdnist/report/score/utility/interfaces/pca.py",
        "commit": "f048b1c2ca3815239982ac181ec8cd01840fc351",
        "sha256": "b2e462b879488e6094339aa05641d7e6f6758f50189d777517782f1d8d99ea7b",
        "bytes": 7720
      },
      {
        "repository_path": "sdnist/report/score/utility/interfaces/propensity.py",
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/sdnist/report/score/utility/interfaces/propensity.py",
        "commit": "f048b1c2ca3815239982ac181ec8cd01840fc351",
        "sha256": "2a6936e8a5d28f2d6d9bfde7343941dcd150fee914bdd2d0f09d63f7010b59d5",
        "bytes": 2398
      },
      {
        "repository_path": "sdnist/report/score/utility/interfaces/univariates.py",
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/sdnist/report/score/utility/interfaces/univariates.py",
        "commit": "f048b1c2ca3815239982ac181ec8cd01840fc351",
        "sha256": "f87676f9c0793a8a73fce328ed87fbe8cdd82a66f5362569a2b35c2930a4a64a",
        "bytes": 5501
      },
      {
        "repository_path": "sdnist/report/server.py",
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/sdnist/report/server.py",
        "commit": "f048b1c2ca3815239982ac181ec8cd01840fc351",
        "sha256": "e0cfa7e4056674be2b8921ad1a6c9d63276bfa0ff55f6faa01a42fdac4ae863b",
        "bytes": 905
      },
      {
        "repository_path": "sdnist/schema.py",
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/sdnist/schema.py",
        "commit": "f048b1c2ca3815239982ac181ec8cd01840fc351",
        "sha256": "271893e398b0c268dbf49908a27cf387491cdee3dd3852929c2c7e45dd856c50",
        "bytes": 1376
      },
      {
        "repository_path": "sdnist/strs.py",
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/sdnist/strs.py",
        "commit": "f048b1c2ca3815239982ac181ec8cd01840fc351",
        "sha256": "6e875c4a592333d1757e56eeb4e306f5db0669fe1d4a96660b4003c995be14f3",
        "bytes": 1234
      },
      {
        "repository_path": "sdnist/utils.py",
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/sdnist/utils.py",
        "commit": "f048b1c2ca3815239982ac181ec8cd01840fc351",
        "sha256": "5a258c806d21505dcb6953f5a8bb51fc0bee828e1595d71bfa240b98f151a3c3",
        "bytes": 10150
      },
      {
        "repository_path": "sdnist/version.py",
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/sdnist/version.py",
        "commit": "f048b1c2ca3815239982ac181ec8cd01840fc351",
        "sha256": "95a669c965b8f2864e7727b1b6803c006a52bd02a79d8ea0e9495cb218998015",
        "bytes": 20
      },
      {
        "repository_path": "sdnist/visualizer_resources/__init__.py",
        "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/sdnist/visualizer_resources/__init__.py",
        "commit": "f048b1c2ca3815239982ac181ec8cd01840fc351",
        "sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
        "bytes": 0
      }
    ],
    "source_executed": false,
    "data_downloaded": false
  },
  "sdnist_acquired_metadata_refs": [
    {
      "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/BenchmarkData/ACSDataExcerpts/config.json",
      "sha256": "d620033cf2b37530a9d5578de249c993fb2a6313fd60b494941e78d377ae4710",
      "bytes": 580,
      "status": "acquired"
    },
    {
      "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/BenchmarkData/ACSDataExcerpts/data_dictionary.json",
      "sha256": "16a170c50b89ea15b41826ca439ac971345f1a545e17278e2bdfa891fe7b56e8",
      "bytes": 8744,
      "status": "acquired"
    },
    {
      "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/BenchmarkData/ACSDataExcerpts/mappings.json",
      "sha256": "fdfcafaa1498a48dfe67c3b37c485cc68368a579bcd5488dbbfe901e82c8ec8c",
      "bytes": 6665,
      "status": "acquired"
    },
    {
      "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/BenchmarkData/ACSDataExcerpts/massachusetts/ma2018.json",
      "sha256": "9d31e0ecdad7462ae35ef4dcd1a9a6ff2eeefc6261dac2d02d46b66bf29c27f5",
      "bytes": 10866,
      "status": "acquired"
    },
    {
      "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/BenchmarkData/ACSDataExcerpts/massachusetts/ma2019.json",
      "sha256": "5ae7498b794e7216e33e7ddd42f024f24c069b806ced2ab8c443fb963ddcac4c",
      "bytes": 11025,
      "status": "acquired"
    },
    {
      "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/BenchmarkData/ACSDataExcerpts/national/national2018.json",
      "sha256": "e4009926ac64f2fdade47d1d2281570022776a008cbed826db85442f2ea16e19",
      "bytes": 12183,
      "status": "acquired"
    },
    {
      "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/BenchmarkData/ACSDataExcerpts/national/national2019.json",
      "sha256": "67a173f0cf4dd702a1e73a480a0446372dd5f3711fc2ee32947fd862c44dafad",
      "bytes": 12352,
      "status": "acquired"
    },
    {
      "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/BenchmarkData/ACSDataExcerpts/texas/tx2018.json",
      "sha256": "149c38cbefc2007adbb5fe1dfc7444e6293ffd4a4c0f12c042aea1800023f9b4",
      "bytes": 11329,
      "status": "acquired"
    },
    {
      "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/BenchmarkData/ACSDataExcerpts/texas/tx2019.json",
      "sha256": "eee541edb697bd5571ef4748fc10050661a38acfe155c6f45c8ad2958f09c76d",
      "bytes": 11465,
      "status": "acquired"
    },
    {
      "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/BenchmarkData/SBODataExcerpts/config.json",
      "sha256": "e75e362bbc89bb6eb6080fd7ac7281d7f2be57f4753f4f58b99de2b2f7a08f4a",
      "bytes": 292,
      "status": "acquired"
    },
    {
      "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/BenchmarkData/SBODataExcerpts/data_dictionary.json",
      "sha256": "8e73381b02a075a56ca79f0b37d58df5fa536809c41fe5cc98eae0662758043d",
      "bytes": 37561,
      "status": "acquired"
    },
    {
      "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/BenchmarkData/SBODataExcerpts/mappings.json",
      "sha256": "8eb95bcbc154530931e15fc418c8b1fe991095671409552099ea1aa596999ede",
      "bytes": 3,
      "status": "acquired"
    },
    {
      "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/BenchmarkData/SBODataExcerpts/sbo_target.json",
      "sha256": "593574d5a0a5e8651115d1fbeae8461ae8ebc5254fccdee943a2dbd490dfa6f9",
      "bytes": 29547,
      "status": "acquired"
    },
    {
      "url": "https://raw.githubusercontent.com/usnistgov/SDNist/f048b1c2ca3815239982ac181ec8cd01840fc351/BenchmarkData/SBODataExcerpts/sbo_withheld.json",
      "sha256": "3c530468720331dd125761d4a0f655d6491ca9817494c53cd15c290f0b1f36db",
      "bytes": 29610,
      "status": "acquired"
    },
    {
      "url": "https://pypi.org/pypi/sdnist/2.5.0/json",
      "status": "not_acquired",
      "reason": "HTTPError"
    },
    {
      "url": "https://api.github.com/repos/usnistgov/SDNist/commits/f048b1c2ca3815239982ac181ec8cd01840fc351",
      "sha256": "d5c6076ed4f6d10b7c0afbe813932784b3a39c46d8808d9496dc515f202b2e82",
      "bytes": 9030,
      "status": "acquired"
    },
    {
      "url": "https://papers.neurips.cc/paper_files/paper/2023/file/a15032f8199511ced4d7a8e2bbb487a5-Paper-Datasets_and_Benchmarks.pdf",
      "sha256": "918386691ee52e0ab6c757ec31b71bd7653ca8557ec1f633479dd26c43035307",
      "bytes": 2989680,
      "status": "acquired"
    }
  ],
  "resource_publication_condition": "Repository sidecar lies outside the copied Zoo project; portable docs embed the same full JSON as non-executable documentation. Existing project release_audit rules stay unchanged; owner license/publication status remains pending.",
  "current_documentation_revision": {
    "scope": "source-bound successor of preserved historical document candidate; all original external metric catalog content retained",
    "previous_contract_sha256": "2ce9fc84edb53497cf15f33d3612eb0539ec71f7d54072e8ad67f46671ec915e",
    "original_work_canonical_sha256": "88cc39185353b74ddbf073d884e4e3d872487965f8e2c3e977d7534f480ad93b",
    "provider_bindings": [
      {
        "work_id": "S01-W01",
        "record": {
          "path": "manifests/pwscup2026/zoo_work_execution_20261018/records/S01-W01.json",
          "sha256": "6d5337ca74b615308763a4675591cd2361bce2cee5017a8b76951805da16e7e7",
          "bytes": 107516
        },
        "artifacts": [
          {
            "path": "pwscup/shadow-zoo/docs/utility_study.md",
            "sha256": "a6e4e82d964f9b6797c79a82a90a73e30fcf1ad5cf3a613a587b3b944b8d423e",
            "bytes": 39494
          },
          {
            "path": "manifests/pwscup2026/zoo_protocols_20261018/s01_utility_study.json",
            "sha256": "caec14dbeeb84b79c9760432276e5cc3093f92899810501d0afce0cf42af11b7",
            "bytes": 24428
          }
        ],
        "acceptance_scope": "accepted documented/provider behavior only; no new metrology method, data custody or fidelity approval"
      },
      {
        "work_id": "U07-W01",
        "record": {
          "path": "manifests/pwscup2026/zoo_work_execution_20261018/records/U07-W01.json",
          "sha256": "bfc9c0bd523fdbe97574562e6bc9cd7b352dd5e90c0d9768e0cb6f8098dd99f6",
          "bytes": 14974
        },
        "artifacts": [
          {
            "path": "pwscup/shadow-zoo/src/shadow_zoo/literature_registry.py",
            "sha256": "98f38e738ab8b4f110e494820fd07b8ecfb2e2aa56a9fd6208392d31a5d47123",
            "bytes": 14584
          },
          {
            "path": "pwscup/shadow-zoo/docs/literature_registry.md",
            "sha256": "3109d4cfc51f3a610374b84e382e876c6ebd65564192aa577b6ddf286d4aa19e",
            "bytes": 8130
          }
        ],
        "acceptance_scope": "accepted documented/provider behavior only; no new metrology method, data custody or fidelity approval"
      },
      {
        "work_id": "V01-W01",
        "record": {
          "path": "manifests/pwscup2026/zoo_work_execution_20261018/records/V01-W01.json",
          "sha256": "2ecd5b7c517fb2ba92a38e9e9fd84f0346e834c2bf639360456937dcd5424213",
          "bytes": 16219
        },
        "artifacts": [
          {
            "path": "pwscup/shadow-zoo/docs/literature_registry.json",
            "sha256": "3fc3d48cdde1617be0a311d206a77b7b9f214887e4e47e021aff4c29c5b426be",
            "bytes": 58280
          },
          {
            "path": "pwscup/shadow-zoo/docs/literature.md",
            "sha256": "c0871a5e5d148ab5590ad8edbd69014fc4f129461dd5b297539cad6cb7cb9bb9",
            "bytes": 8372
          }
        ],
        "acceptance_scope": "accepted documented/provider behavior only; no new metrology method, data custody or fidelity approval"
      }
    ],
    "current_local_source_bindings": [
      {
        "path": "pwscup/shadow-zoo/src/shadow_zoo/release_study.py",
        "sha256": "b6b47679fdf4ec1acb03f6f7fbd09c96053ed7bcb4888bbc47b23077ba1b5379",
        "bytes": 34552,
        "symbols": [
          {
            "symbol": "validate_config",
            "line": 33,
            "end_line": 75,
            "text_sha256": "f4aee129a9bf475932898bd2290da69018f5a4983e3f561d4d1b1c6bdc4ad542"
          },
          {
            "symbol": "source_accounting",
            "line": 78,
            "end_line": 94,
            "text_sha256": "59417fbda943570a14bfe8bdf0e4730c705161b01133a43dfeb78817738388ad"
          },
          {
            "symbol": "_downstream",
            "line": 97,
            "end_line": 130,
            "text_sha256": "a07929bf464108b7b5d3c0ad512b41dd9ea39afafeb716d0ceefe3cff833268c"
          },
          {
            "symbol": "run",
            "line": 133,
            "end_line": 450,
            "text_sha256": "f2d57028bfcbe7681ee5c8d04cc9560000d842301693bca94c4e85d10d0adebb"
          }
        ]
      },
      {
        "path": "pwscup/shadow-zoo/src/shadow_zoo/attribute.py",
        "sha256": "887be01e734886c5e9d1fbdab07cdae22641119264737cabdad9945900f6b45e",
        "bytes": 3612,
        "symbols": []
      },
      {
        "path": "pwscup/shadow-zoo/src/shadow_zoo/metric_definitions.py",
        "sha256": "f3a528621901f55a414825103d644e79d95230dec56e81dfe9194332a0797508",
        "bytes": 18180,
        "symbols": []
      },
      {
        "path": "pwscup/shadow-zoo/src/shadow_zoo/literature_registry.py",
        "sha256": "98f38e738ab8b4f110e494820fd07b8ecfb2e2aa56a9fd6208392d31a5d47123",
        "bytes": 14584,
        "symbols": [
          {
            "symbol": "_fields",
            "line": 45,
            "end_line": 47,
            "text_sha256": "44348bd7975147e80e61e7723d20e57ae630c1e2c69f55de553a83e19a39738a"
          },
          {
            "symbol": "_timestamp",
            "line": 69,
            "end_line": 77,
            "text_sha256": "4c021f69a44a3f02a435c8415387783f539fd6246284f73925015e5f8caac851"
          },
          {
            "symbol": "_card",
            "line": 109,
            "end_line": 194,
            "text_sha256": "61caaf9a8e0f1fba943f83dd5d4c17ebb12b516f1035a9411cb08e76f01f8fc5"
          },
          {
            "symbol": "LiteratureRegistry",
            "line": 197,
            "end_line": 342,
            "text_sha256": "1030dd5dce573e3d34120b7d5f44d4e420e24ac363f97d5de11575e54c2e83ff"
          }
        ]
      },
      {
        "path": "pwscup/shadow-zoo/docs/provenance.toml",
        "sha256": "fcbb07e7ad460ad2740b646a1096c860b952d436d96306cfd607c269874d05a8",
        "bytes": 2530,
        "symbols": []
      },
      {
        "path": "pwscup/shadow-zoo/pyproject.toml",
        "sha256": "ccc493927a1b625f979673481b89992ee3f0e4afb30cff414e1cba5bd89a86b5",
        "bytes": 834,
        "symbols": []
      },
      {
        "path": "pwscup/shadow-zoo/uv.lock",
        "sha256": "fd61aca912d66679a5daf970238bd651e1d61994ff4a81c1fde38d13a1b13b9f",
        "bytes": 66312,
        "symbols": []
      },
      {
        "path": "pwscup/shadow-zoo/src/shadow_zoo/release_audit.py",
        "sha256": "7a1fad6a37884341de2c10dea2e637288f28b00d513dd46f2df0e4544219e92a",
        "bytes": 10145,
        "symbols": [
          {
            "symbol": "_inspect",
            "line": 47,
            "end_line": 145,
            "text_sha256": "c4b7003b2c9ddb5c4ba08a062ec27bfb83990899e0e476713ec9ae662c66a591"
          }
        ]
      },
      {
        "path": "pwscup/shadow-zoo/docs/utility_study.md",
        "sha256": "a6e4e82d964f9b6797c79a82a90a73e30fcf1ad5cf3a613a587b3b944b8d423e",
        "bytes": 39494,
        "symbols": []
      },
      {
        "path": "manifests/pwscup2026/zoo_protocols_20261018/s01_utility_study.json",
        "sha256": "caec14dbeeb84b79c9760432276e5cc3093f92899810501d0afce0cf42af11b7",
        "bytes": 24428,
        "symbols": []
      },
      {
        "path": "pwscup/shadow-zoo/docs/literature_registry.md",
        "sha256": "3109d4cfc51f3a610374b84e382e876c6ebd65564192aa577b6ddf286d4aa19e",
        "bytes": 8130,
        "symbols": []
      },
      {
        "path": "pwscup/shadow-zoo/docs/literature_registry.json",
        "sha256": "3fc3d48cdde1617be0a311d206a77b7b9f214887e4e47e021aff4c29c5b426be",
        "bytes": 58280,
        "symbols": []
      },
      {
        "path": "pwscup/shadow-zoo/docs/literature.md",
        "sha256": "c0871a5e5d148ab5590ad8edbd69014fc4f129461dd5b297539cad6cb7cb9bb9",
        "bytes": 8372,
        "symbols": []
      },
      {
        "path": "manifests/pwscup2026/zoo_work_execution_20261018/records/S01-W01.json",
        "sha256": "6d5337ca74b615308763a4675591cd2361bce2cee5017a8b76951805da16e7e7",
        "bytes": 107516,
        "symbols": []
      },
      {
        "path": "manifests/pwscup2026/zoo_work_execution_20261018/records/U07-W01.json",
        "sha256": "bfc9c0bd523fdbe97574562e6bc9cd7b352dd5e90c0d9768e0cb6f8098dd99f6",
        "bytes": 14974,
        "symbols": []
      },
      {
        "path": "manifests/pwscup2026/zoo_work_execution_20261018/records/V01-W01.json",
        "sha256": "2ecd5b7c517fb2ba92a38e9e9fd84f0346e834c2bf639360456937dcd5424213",
        "bytes": 16219,
        "symbols": []
      }
    ],
    "registry_coordination": {
      "schema_version": "shadow-zoo-literature-v1",
      "actual_existing_card_ids": [
        "domias-paper-pmlr206",
        "domias-code-main-view",
        "domias-code-requested-pin",
        "gen-lra-paper-v1",
        "gen-lra-paper-v2",
        "anonymeter-paper-unversioned-history",
        "anonymeter-paper-v1",
        "anonymeter-code-inference",
        "anonymeter-code-linkability",
        "anonymeter-code-singling_out",
        "tapas-paper-v1",
        "tapas-code-attacker_knowledge",
        "tapas-code-set_classifiers",
        "lira-paper-v2",
        "lira-code-master-readme"
      ],
      "sdnist_card_id": null,
      "sdgym_card_id": null,
      "status": "pending_canonical_source_card_registration",
      "reason": "Accepted V01 cards have no SDNist2.5 or SDGym0.15.1 entry; locally verified acquisition bytes do not fabricate a registered card or primary_verified state",
      "next_condition": "Canonical V01/U07 registry owner imports these exact fixed revisions/raw hashes and permitted acquisition provenance as new cards, preserving all prior cards; this is nonblocking documentation coordination"
    },
    "S01_binding": {
      "task_arm_contract": "S01-W01 accepted source above; S01-W03 clinical spec remains separate and unfinished",
      "ordinary_utility": "S/B/B+S/real-train arms, target/X, declared objective/unit/direction/support and actual validation roles must be explicit before a claim",
      "external_metrics": "External all-data comparator/origin learner/target-driven transform is not automatically a permitted Zoo attacker or pure TSTR task",
      "clinical": "No clinical benefit or patient independence inferred from any external metric"
    }
  },
  "metric_semantic_view": [
    {
      "id": "SDNist.uem",
      "catalog_pointer": "/sdnist_metric_contract/metrics/0",
      "classification": "record_reproduction",
      "estimand": "u=#T rows with full tuple multiplicity1; r=#u tuples in deduplicated S; return r,round(100*r/u,2) if u>0 else0,u,round(100*u/n,2)",
      "input_roles": [
        "T:t_target_data",
        "S:t_synthetic_data",
        "all evaluated columns"
      ],
      "unit_scale_direction": {
        "unit": "record count and percent",
        "direction": "lower matched amount describes less exact reproduction; uniqueness has no good direction"
      },
      "normalization_and_support": [
        "matched percent: u, not n",
        "unique percent: n"
      ],
      "target_known_columns": "no target/predictor partition; full-row match",
      "purpose": "Describe record_reproduction on the exact declared external profile and inputs; not a generic downstream utility claim",
      "cost": {
        "measured": null,
        "status": "not_measured",
        "symbolic_source_description": "full-column duplicate detection and join; O((n+m)*p) expected structure",
        "next_condition": "Pin actual runtime closure/row counts/profile/resources and measure the declared fit/sample/evaluation stages in a separately reviewed run"
      },
      "version": "SDNist v2.5.0 commit f048b1c2ca3815239982ac181ec8cd01840fc351",
      "release_MIA": "not_established",
      "release_AIA": "not_established",
      "formal_guarantee": "not_established"
    },
    {
      "id": "SDNist.kmarginal.global",
      "catalog_pointer": "/sdnist_metric_contract/metrics/1",
      "classification": "fidelity",
      "estimand": "P_T=count/n,P_S=count/m; L_a=sum_cells|P_T-P_S|; score=500*(2-mean_a L_a); grouped includes group in each joint marginal",
      "input_roles": [
        "T:d_target_data",
        "S:d_synthetic_data",
        "optional one stable group column"
      ],
      "unit_scale_direction": {
        "unit": "score points nominal0..1000",
        "direction": "higher"
      },
      "normalization_and_support": [
        "n and m for whole-table joint densities",
        "q marginal pairs"
      ],
      "target_known_columns": "no prediction target; all evaluated marginal columns",
      "purpose": "Describe fidelity on the exact declared external profile and inputs; not a generic downstream utility claim",
      "cost": {
        "measured": null,
        "status": "not_measured",
        "symbolic_source_description": "q groupby passes/support unions per table; q=all pairs for<30 nongroup columns else200",
        "next_condition": "Pin actual runtime closure/row counts/profile/resources and measure the declared fit/sample/evaluation stages in a separately reviewed run"
      },
      "version": "SDNist v2.5.0 commit f048b1c2ca3815239982ac181ec8cd01840fc351",
      "release_MIA": "not_established",
      "release_AIA": "not_established",
      "formal_guarantee": "not_established"
    },
    {
      "id": "SDNist.kmarginal.group",
      "catalog_pointer": "/sdnist_metric_contract/metrics/2",
      "classification": "fidelity",
      "estimand": "w_g=n_g/n; d_ag=sum_cells_in_g|P_T-P_S|; score_g=1000*(1-mean_a min(w_g,d_ag)/w_g)",
      "input_roles": [
        "T:d_target_data",
        "S:d_synthetic_data",
        "one stable g"
      ],
      "unit_scale_direction": {
        "unit": "score points nominal0..1000 on supported target groups",
        "direction": "higher"
      },
      "normalization_and_support": [
        "whole-table n,m",
        "target group mass n_g/n",
        "q pairs"
      ],
      "target_known_columns": "group membership is reporting stratum, no target y",
      "purpose": "Describe fidelity on the exact declared external profile and inputs; not a generic downstream utility claim",
      "cost": {
        "measured": null,
        "status": "not_measured",
        "symbolic_source_description": "same q joint groupby passes and per-group support",
        "next_condition": "Pin actual runtime closure/row counts/profile/resources and measure the declared fit/sample/evaluation stages in a separately reviewed run"
      },
      "version": "SDNist v2.5.0 commit f048b1c2ca3815239982ac181ec8cd01840fc351",
      "release_MIA": "not_established",
      "release_AIA": "not_established",
      "formal_guarantee": "not_established"
    },
    {
      "id": "SDNist.kmarginal.subsample_baselines",
      "catalog_pointer": "/sdnist_metric_contract/metrics/3",
      "classification": "fidelity",
      "estimand": "KMarginal(T,T.sample(frac=f)) for f=.01,.05,.1,.2,...,.9; stable baseline mean of5 f=.4 runs; nearest int global score fraction is descriptive",
      "input_roles": [
        "T:d_target_data only",
        "same stable g settings"
      ],
      "unit_scale_direction": {
        "unit": "score points, displayed equivalent percent",
        "direction": "higher score; closest fraction has no statistical guarantee"
      },
      "normalization_and_support": [
        "per-subsample counts",
        "5 baseline replicates for stable scores"
      ],
      "target_known_columns": "no target y; sample reuse is not holdout predictive test",
      "purpose": "Describe fidelity on the exact declared external profile and inputs; not a generic downstream utility claim",
      "cost": {
        "measured": null,
        "status": "not_measured",
        "symbolic_source_description": "11+5 KMarginal calls per relevant stable profile",
        "next_condition": "Pin actual runtime closure/row counts/profile/resources and measure the declared fit/sample/evaluation stages in a separately reviewed run"
      },
      "version": "SDNist v2.5.0 commit f048b1c2ca3815239982ac181ec8cd01840fc351",
      "release_MIA": "not_established",
      "release_AIA": "not_established",
      "formal_guarantee": "not_established"
    },
    {
      "id": "SDNist.univariate",
      "catalog_pointer": "/sdnist_metric_contract/metrics/4",
      "classification": "fidelity",
      "estimand": "D_f=sum_v|count_T(v)/max_v count_T - count_S(v)/max_v count_S|; zero-max vector maps to zeros",
      "input_roles": [
        "T:d_target_data",
        "S:d_synthetic_data",
        "schema common columns excluding YEAR for CENSUS"
      ],
      "unit_scale_direction": {
        "unit": "dimensionless sum over support bins",
        "direction": "lower"
      },
      "normalization_and_support": [
        "each table own maximum bin count, not n/m",
        "no division by support cardinality"
      ],
      "target_known_columns": "one observed feature at a time; no target/predictors",
      "purpose": "Describe fidelity on the exact declared external profile and inputs; not a generic downstream utility claim",
      "cost": {
        "measured": null,
        "status": "not_measured",
        "symbolic_source_description": "O((n+m)*p) count scans +support sorting/plots",
        "next_condition": "Pin actual runtime closure/row counts/profile/resources and measure the declared fit/sample/evaluation stages in a separately reviewed run"
      },
      "version": "SDNist v2.5.0 commit f048b1c2ca3815239982ac181ec8cd01840fc351",
      "release_MIA": "not_established",
      "release_AIA": "not_established",
      "formal_guarantee": "not_established"
    },
    {
      "id": "SDNist.pearson_difference",
      "catalog_pointer": "/sdnist_metric_contract/metrics/5",
      "classification": "fidelity",
      "estimand": "signed r_S-r_T; r=scipy.stats.pearsonr; diagonal/constant pairs set0; plot abs difference",
      "input_roles": [
        "T/S:t_* selected corr_features",
        "worst-group breakdown uses d_* subsets"
      ],
      "unit_scale_direction": {
        "unit": "dimensionless coefficient difference",
        "direction": "smaller absolute difference"
      },
      "normalization_and_support": [
        "sqrt(centered sumsq X * centered sumsq Y) inside Pearson",
        "no aggregate scalar denominator"
      ],
      "target_known_columns": "feature-pair dependence; no target y or learner",
      "purpose": "Describe fidelity on the exact declared external profile and inputs; not a generic downstream utility claim",
      "cost": {
        "measured": null,
        "status": "not_measured",
        "symbolic_source_description": "O(p_corr^2*(n+m)) pair scans",
        "next_condition": "Pin actual runtime closure/row counts/profile/resources and measure the declared fit/sample/evaluation stages in a separately reviewed run"
      },
      "version": "SDNist v2.5.0 commit f048b1c2ca3815239982ac181ec8cd01840fc351",
      "release_MIA": "not_established",
      "release_AIA": "not_established",
      "formal_guarantee": "not_established"
    },
    {
      "id": "SDNist.kendall_difference",
      "catalog_pointer": "/sdnist_metric_contract/metrics/6",
      "classification": "fidelity",
      "estimand": "signed tau_S-tau_T using pandas.corr(method=kendall); diagonal/constant pairs set0; plot abs",
      "input_roles": "T/S:t_* selected corr_features",
      "unit_scale_direction": {
        "unit": "dimensionless coefficient difference",
        "direction": "smaller absolute difference"
      },
      "normalization_and_support": [
        "tau backend normalization/ties delegated pandas2.2/scipy1.13.1, no scalar aggregation"
      ],
      "target_known_columns": "feature-pair dependence; no target/predictor split",
      "purpose": "Describe fidelity on the exact declared external profile and inputs; not a generic downstream utility claim",
      "cost": {
        "measured": null,
        "status": "not_measured",
        "symbolic_source_description": "p_corr^2 Kendall backend calls",
        "next_condition": "Pin actual runtime closure/row counts/profile/resources and measure the declared fit/sample/evaluation stages in a separately reviewed run"
      },
      "version": "SDNist v2.5.0 commit f048b1c2ca3815239982ac181ec8cd01840fc351",
      "release_MIA": "not_established",
      "release_AIA": "not_established",
      "formal_guarantee": "not_established"
    },
    {
      "id": "SDNist.linear_regression_density",
      "catalog_pointer": "/sdnist_metric_contract/metrics/7",
      "classification": "fidelity",
      "estimand": "separate scipy.linregress(EDU,PINCP_DECILE) slope/intercept round2; X-row count grid normalized if row_sum>=20 else0; density diff=T-S",
      "input_roles": [
        "T:dataset.target_data subset numeric via to_num",
        "S:c_synthetic_data same selected columns",
        "all and8 RAC1P/SEX subgroups"
      ],
      "unit_scale_direction": {
        "unit": "slope y-code/x-code; intercept y-code; density fraction difference",
        "direction": "coefficient and grid proximity descriptive; no aggregate score"
      },
      "normalization_and_support": [
        "within-X row count if>=20; otherwise zero grid row",
        "no holdout loss denominator"
      ],
      "target_known_columns": "y=PINCP_DECILE;X=EDU;RAC1P,SEX select groups",
      "purpose": "Describe fidelity on the exact declared external profile and inputs; not a generic downstream utility claim",
      "cost": {
        "measured": null,
        "status": "not_measured",
        "symbolic_source_description": "per-profile scans, one-dimensional fit, Cartesian grid+plots",
        "next_condition": "Pin actual runtime closure/row counts/profile/resources and measure the declared fit/sample/evaluation stages in a separately reviewed run"
      },
      "version": "SDNist v2.5.0 commit f048b1c2ca3815239982ac181ec8cd01840fc351",
      "release_MIA": "not_established",
      "release_AIA": "not_established",
      "formal_guarantee": "not_established"
    },
    {
      "id": "SDNist.propensity_pmse",
      "catalog_pointer": "/sdnist_metric_contract/metrics/8",
      "classification": "fidelity",
      "estimand": "CART(max_depth6,random_state=None) fits concatenated T0/S1; predicts same rows; c=m/(n+m); pMSE=sum_i(p_i-c)^2/(n+m)",
      "input_roles": [
        "T/S:t_* all evaluated features"
      ],
      "unit_scale_direction": {
        "unit": "dimensionless squared probability deviation",
        "direction": "lower dataset distinguishability"
      },
      "normalization_and_support": [
        "N=n+m"
      ],
      "target_known_columns": "target=dataset-origin indicator; predictors all evaluated features; no hidden subject membership task",
      "purpose": "Describe fidelity on the exact declared external profile and inputs; not a generic downstream utility claim",
      "cost": {
        "measured": null,
        "status": "not_measured",
        "symbolic_source_description": "tree fit depth6 + O(N*depth) predict; matrixO(Np)",
        "next_condition": "Pin actual runtime closure/row counts/profile/resources and measure the declared fit/sample/evaluation stages in a separately reviewed run"
      },
      "version": "SDNist v2.5.0 commit f048b1c2ca3815239982ac181ec8cd01840fc351",
      "release_MIA": "not_established",
      "release_AIA": "not_established",
      "formal_guarantee": "not_established"
    },
    {
      "id": "SDNist.propensity_ks_internal",
      "catalog_pointer": "/sdnist_metric_contract/metrics/9",
      "classification": "fidelity",
      "estimand": "ks_2samp(p_T,p_S), stores result in ks_score",
      "input_roles": [
        "raw in-sample CART p_i from T vs S"
      ],
      "unit_scale_direction": {
        "unit": "KS statistic plus p-value in internal object only",
        "direction": "lower statistic indicates closer propensity distributions; p-value not a utility score"
      },
      "normalization_and_support": [
        "two empirical-CDF sample counts; SciPy backend exact/asymptotic rules"
      ],
      "target_known_columns": "same origin classifier as pMSE",
      "purpose": "Describe fidelity on the exact declared external profile and inputs; not a generic downstream utility claim",
      "cost": {
        "measured": null,
        "status": "not_measured",
        "symbolic_source_description": "SciPy two-sample KS backend call",
        "next_condition": "Pin actual runtime closure/row counts/profile/resources and measure the declared fit/sample/evaluation stages in a separately reviewed run"
      },
      "version": "SDNist v2.5.0 commit f048b1c2ca3815239982ac181ec8cd01840fc351",
      "release_MIA": "not_established",
      "release_AIA": "not_established",
      "formal_guarantee": "not_established"
    },
    {
      "id": "SDNist.pca_visualization",
      "catalog_pointer": "/sdnist_metric_contract/metrics/10",
      "classification": "fidelity",
      "estimand": "optional sign(x)*log1p(abs(x)); StandardScaler fitT; PCA k=min(5,p) fitT; S=scaled_S*components_T.T; display both on target min/max per component",
      "input_roles": [
        "ACS:c_* through transform_old",
        "SBO:t_*",
        "config signed log continuous false/true"
      ],
      "unit_scale_direction": {
        "unit": "loadings and plots; no scalar score",
        "direction": "no scalar good direction; compare visual shape"
      },
      "normalization_and_support": [
        "target standard deviations",
        "target component max-min for display"
      ],
      "target_known_columns": "all features enter unsupervised axes; no target label",
      "purpose": "Describe fidelity on the exact declared external profile and inputs; not a generic downstream utility claim",
      "cost": {
        "measured": null,
        "status": "not_measured",
        "symbolic_source_description": "PCA/SVD backend + O(mp*k) projection + k^2*N plotting",
        "next_condition": "Pin actual runtime closure/row counts/profile/resources and measure the declared fit/sample/evaluation stages in a separately reviewed run"
      },
      "version": "SDNist v2.5.0 commit f048b1c2ca3815239982ac181ec8cd01840fc351",
      "release_MIA": "not_established",
      "release_AIA": "not_established",
      "formal_guarantee": "not_established"
    },
    {
      "id": "SDNist.inconsistencies",
      "catalog_pointer": "/sdnist_metric_contract/metrics/11",
      "classification": "fidelity",
      "estimand": "26 named ACS rules; report individual violation lists/counts/example first row; per age/work/housing union count and round(100*union/m,1)",
      "input_roles": [
        "S:c_synthetic_data only"
      ],
      "unit_scale_direction": {
        "unit": "row count and percent",
        "direction": "lower for these specific rule checks"
      },
      "normalization_and_support": [
        "m synthetic rows for each category union"
      ],
      "target_known_columns": "no learned target; cross-column domain rules",
      "purpose": "Describe fidelity on the exact declared external profile and inputs; not a generic downstream utility claim",
      "cost": {
        "measured": null,
        "status": "not_measured",
        "symbolic_source_description": "O(m*26) condition scans +example writes",
        "next_condition": "Pin actual runtime closure/row counts/profile/resources and measure the declared fit/sample/evaluation stages in a separately reviewed run"
      },
      "version": "SDNist v2.5.0 commit f048b1c2ca3815239982ac181ec8cd01840fc351",
      "release_MIA": "not_established",
      "release_AIA": "not_established",
      "formal_guarantee": "not_established"
    },
    {
      "id": "SDNist.apparent_match_distribution",
      "catalog_pointer": "/sdnist_metric_contract/metrics/12",
      "classification": "record_reproduction",
      "estimand": "unique-QID rows in each table only; inner join Q; each pair similarity=100*matching nonQ/nonexcluded common columns / number of those columns; UI matched count/n_T",
      "input_roles": [
        "T/S:c_*",
        "QID=available ACS list SEX,MSP,RAC1P,OWN_RENT,EDU,PUMA,INDP_CAT,HISP"
      ],
      "unit_scale_direction": {
        "unit": "matched row count and percentage distribution",
        "direction": "greater match/similarity describes more reproduction, not verified person linkage"
      },
      "normalization_and_support": [
        "|nonQ common columns| for each pair similarity",
        "n_T for overall matched record percent"
      ],
      "target_known_columns": "QID known; all remaining common features compared, no single y",
      "purpose": "Describe record_reproduction on the exact declared external profile and inputs; not a generic downstream utility claim",
      "cost": {
        "measured": null,
        "status": "not_measured",
        "symbolic_source_description": "duplicate detection and join + r*|A| comparisons",
        "next_condition": "Pin actual runtime closure/row counts/profile/resources and measure the declared fit/sample/evaluation stages in a separately reviewed run"
      },
      "version": "SDNist v2.5.0 commit f048b1c2ca3815239982ac181ec8cd01840fc351",
      "release_MIA": "not_established",
      "release_AIA": "not_established",
      "formal_guarantee": "not_established"
    },
    {
      "id": "SDNist.kdisco",
      "catalog_pointer": "/sdnist_metric_contract/metrics/13",
      "classification": "attribute_disclosure_proxy",
      "estimand": "for each y and 2 additional nonstable non-y QIDs, S Q-group with nunique(y)=1 produces value; count T rows with matching Q and that y; divide by ALL T rows; average all target*Q combinations equally",
      "input_roles": "T/S:d_* copies;ACS only;stable[RAC1P,SEX];k2",
      "unit_scale_direction": {
        "unit": "fraction0..1; result CSV round4",
        "direction": "lower disclosure proxy under this Q/value rule"
      },
      "normalization_and_support": [
        "n_T, not matched T row count",
        "total target-Q result count for global average"
      ],
      "target_known_columns": "y each nonstable column;known Q=RAC1P,SEX plus2 other non-y nonstable columns",
      "purpose": "Describe attribute_disclosure_proxy on the exact declared external profile and inputs; not a generic downstream utility claim",
      "cost": {
        "measured": null,
        "status": "not_measured",
        "symbolic_source_description": "p0*C(p0-1,2) group scans, QID string cache grows combinatorially",
        "next_condition": "Pin actual runtime closure/row counts/profile/resources and measure the declared fit/sample/evaluation stages in a separately reviewed run"
      },
      "version": "SDNist v2.5.0 commit f048b1c2ca3815239982ac181ec8cd01840fc351",
      "release_MIA": "not_established",
      "release_AIA": "not_established",
      "formal_guarantee": "not_established"
    },
    {
      "id": "SDNist.dio_and_difference",
      "catalog_pointer": "/sdnist_metric_contract/metrics/14",
      "classification": "attribute_disclosure_proxy",
      "estimand": "DiO=#T rows in T Q-groups with nunique(y)=1 /n_T; difference=DiSCO-DiO; heatmap(y,q)=mean difference over Q combinations containing q",
      "input_roles": "same kDiSCO T/S/Q/y settings",
      "unit_scale_direction": {
        "unit": "fraction; signed difference nominal[-1,1]",
        "direction": "DiO intrinsic conditional determinism, no automatic good direction; smaller difference means lower excess proxy"
      },
      "normalization_and_support": [
        "n_T for DiO",
        "number of combinations containing q for each heatmap cell"
      ],
      "target_known_columns": "same target y; heatmap q axes nonstable only",
      "purpose": "Describe attribute_disclosure_proxy on the exact declared external profile and inputs; not a generic downstream utility claim",
      "cost": {
        "measured": null,
        "status": "not_measured",
        "symbolic_source_description": "same group computations + result grouping/plots",
        "next_condition": "Pin actual runtime closure/row counts/profile/resources and measure the declared fit/sample/evaluation stages in a separately reviewed run"
      },
      "version": "SDNist v2.5.0 commit f048b1c2ca3815239982ac181ec8cd01840fc351",
      "release_MIA": "not_established",
      "release_AIA": "not_established",
      "formal_guarantee": "not_established"
    },
    {
      "id": "SDGym.QualityReport.ColumnShapes.KSComplement",
      "catalog_pointer": "/sdgym_metric_contract/metric_contract_catalog/0",
      "classification": "distribution_or_dependence_fidelity",
      "estimand": "1 - sup_x |F_real(x)-F_synthetic(x)| via scipy.stats.ks_2samp statistic",
      "unknown_estimand_reason": null,
      "next_estimand_condition": null,
      "input_roles": {
        "real_data": "Same data passed to synthesizer training in benchmark _score; not independently held-out by this runner.",
        "synthetic_data": "Single table sampled n_samples=len(real_data); multi table sample scale=1.0. This source does not establish independent evaluation population, membership labels, attacker known columns or sealed prediction/truth order.",
        "target_known_columns": "Distribution/diagnostic/DCR reports have no declared prediction target or attacker-known feature set. Metadata sdtypes/key/relationship restrict participating fields. Explicit ML efficacy takes target directly or metadata target, which overrides explicit target; uses remaining table fields as X. Zoo task schema/rights/sealing must be separately declared.",
        "scope": "Similarity, validity, resource cost and backend efficacy are distinct quantities. No equivalence to official competition utility, membership/attribute-inference success, clinical benefit or formal differential privacy is established.",
        "epsilon": "No formal DP epsilon/delta is produced. get_frequencies pseudo-count1e-6, BN zero likelihood floor1e-8 and numerical tolerances are metric arithmetic, not privacy budgets."
      },
      "unit_scale_direction": "column dimensionless similarity [0,1], larger better",
      "normalization_and_support": "Each empirical CDF uses its own nonmissing column sample count.",
      "target_known_columns": "Explicit backend metric target/X only where catalog roles declare them; other fidelity/diagnostic/distance reports have no prediction target or attacker known set",
      "purpose": "Describe distribution_or_dependence_fidelity under exact backend roles; explicit efficacy is not automatically pure TSTR or a clinical task",
      "cost": {
        "measured": null,
        "status": "not_measured",
        "measurement_contract_pointer": "/sdgym_metric_contract/download_cache_cost_controls",
        "next_condition": "Choose actual backend/kwargs and row counts, retain errors/raw versus adjusted results, then measure explicit fit/sample/evaluation/total stages separately"
      },
      "version": {
        "SDGym": "0.15.1",
        "SDMetrics_static_reference": "0.29.0",
        "SDV_downloader_static_reference": "1.37.0",
        "runtime_resolution": "unresolved; dependency minimum is not a runtime lock"
      },
      "release_MIA": "not_established",
      "release_AIA": "not_established",
      "formal_guarantee": "not_established"
    },
    {
      "id": "SDGym.QualityReport.ColumnShapes.TVComplement",
      "catalog_pointer": "/sdgym_metric_contract/metric_contract_catalog/1",
      "classification": "distribution_or_dependence_fidelity",
      "estimand": "1-0.5*sum_k |p_synthetic(k)-p_real_regularized(k)|",
      "unknown_estimand_reason": null,
      "next_estimand_condition": null,
      "input_roles": {
        "real_data": "Same data passed to synthesizer training in benchmark _score; not independently held-out by this runner.",
        "synthetic_data": "Single table sampled n_samples=len(real_data); multi table sample scale=1.0. This source does not establish independent evaluation population, membership labels, attacker known columns or sealed prediction/truth order.",
        "target_known_columns": "Distribution/diagnostic/DCR reports have no declared prediction target or attacker-known feature set. Metadata sdtypes/key/relationship restrict participating fields. Explicit ML efficacy takes target directly or metadata target, which overrides explicit target; uses remaining table fields as X. Zoo task schema/rights/sealing must be separately declared.",
        "scope": "Similarity, validity, resource cost and backend efficacy are distinct quantities. No equivalence to official competition utility, membership/attribute-inference success, clinical benefit or formal differential privacy is established.",
        "epsilon": "No formal DP epsilon/delta is produced. get_frequencies pseudo-count1e-6, BN zero likelihood floor1e-8 and numerical tolerances are metric arithmetic, not privacy budgets."
      },
      "unit_scale_direction": "column dimensionless similarity [0,1], larger better",
      "normalization_and_support": "Synthetic nonmissing count and regularized real count separately",
      "target_known_columns": "Explicit backend metric target/X only where catalog roles declare them; other fidelity/diagnostic/distance reports have no prediction target or attacker known set",
      "purpose": "Describe distribution_or_dependence_fidelity under exact backend roles; explicit efficacy is not automatically pure TSTR or a clinical task",
      "cost": {
        "measured": null,
        "status": "not_measured",
        "measurement_contract_pointer": "/sdgym_metric_contract/download_cache_cost_controls",
        "next_condition": "Choose actual backend/kwargs and row counts, retain errors/raw versus adjusted results, then measure explicit fit/sample/evaluation/total stages separately"
      },
      "version": {
        "SDGym": "0.15.1",
        "SDMetrics_static_reference": "0.29.0",
        "SDV_downloader_static_reference": "1.37.0",
        "runtime_resolution": "unresolved; dependency minimum is not a runtime lock"
      },
      "release_MIA": "not_established",
      "release_AIA": "not_established",
      "formal_guarantee": "not_established"
    },
    {
      "id": "SDGym.QualityReport.ColumnPairTrends.CorrelationSimilarity",
      "catalog_pointer": "/sdgym_metric_contract/metric_contract_catalog/2",
      "classification": "distribution_or_dependence_fidelity",
      "estimand": "1-|rho_real-rho_synthetic|/2; coefficient='Pearson' default, explicit Spearman optional",
      "unknown_estimand_reason": null,
      "next_estimand_condition": null,
      "input_roles": {
        "real_data": "Same data passed to synthesizer training in benchmark _score; not independently held-out by this runner.",
        "synthetic_data": "Single table sampled n_samples=len(real_data); multi table sample scale=1.0. This source does not establish independent evaluation population, membership labels, attacker known columns or sealed prediction/truth order.",
        "target_known_columns": "Distribution/diagnostic/DCR reports have no declared prediction target or attacker-known feature set. Metadata sdtypes/key/relationship restrict participating fields. Explicit ML efficacy takes target directly or metadata target, which overrides explicit target; uses remaining table fields as X. Zoo task schema/rights/sealing must be separately declared.",
        "scope": "Similarity, validity, resource cost and backend efficacy are distinct quantities. No equivalence to official competition utility, membership/attribute-inference success, clinical benefit or formal differential privacy is established.",
        "epsilon": "No formal DP epsilon/delta is produced. get_frequencies pseudo-count1e-6, BN zero likelihood floor1e-8 and numerical tolerances are metric arithmetic, not privacy budgets."
      },
      "unit_scale_direction": "column pair similarity [0,1], larger better",
      "normalization_and_support": "Correlation per eligible complete-pair empirical sample; property denominator number of non-NaN threshold-contributing column pairs.",
      "target_known_columns": "Explicit backend metric target/X only where catalog roles declare them; other fidelity/diagnostic/distance reports have no prediction target or attacker known set",
      "purpose": "Describe distribution_or_dependence_fidelity under exact backend roles; explicit efficacy is not automatically pure TSTR or a clinical task",
      "cost": {
        "measured": null,
        "status": "not_measured",
        "measurement_contract_pointer": "/sdgym_metric_contract/download_cache_cost_controls",
        "next_condition": "Choose actual backend/kwargs and row counts, retain errors/raw versus adjusted results, then measure explicit fit/sample/evaluation/total stages separately"
      },
      "version": {
        "SDGym": "0.15.1",
        "SDMetrics_static_reference": "0.29.0",
        "SDV_downloader_static_reference": "1.37.0",
        "runtime_resolution": "unresolved; dependency minimum is not a runtime lock"
      },
      "release_MIA": "not_established",
      "release_AIA": "not_established",
      "formal_guarantee": "not_established"
    },
    {
      "id": "SDGym.QualityReport.ColumnPairTrends.ContingencySimilarity",
      "catalog_pointer": "/sdgym_metric_contract/metric_contract_catalog/3",
      "classification": "distribution_or_dependence_fidelity",
      "estimand": "1 - 0.5*sum_joint_cells |p_real-p_synthetic|; union cell index, missing retained by groupby(dropna=False).",
      "unknown_estimand_reason": null,
      "next_estimand_condition": null,
      "input_roles": {
        "real_data": "Same data passed to synthesizer training in benchmark _score; not independently held-out by this runner.",
        "synthetic_data": "Single table sampled n_samples=len(real_data); multi table sample scale=1.0. This source does not establish independent evaluation population, membership labels, attacker known columns or sealed prediction/truth order.",
        "target_known_columns": "Distribution/diagnostic/DCR reports have no declared prediction target or attacker-known feature set. Metadata sdtypes/key/relationship restrict participating fields. Explicit ML efficacy takes target directly or metadata target, which overrides explicit target; uses remaining table fields as X. Zoo task schema/rights/sealing must be separately declared.",
        "scope": "Similarity, validity, resource cost and backend efficacy are distinct quantities. No equivalence to official competition utility, membership/attribute-inference success, clinical benefit or formal differential privacy is established.",
        "epsilon": "No formal DP epsilon/delta is produced. get_frequencies pseudo-count1e-6, BN zero likelihood floor1e-8 and numerical tolerances are metric arithmetic, not privacy budgets."
      },
      "unit_scale_direction": "column pair similarity [0,1], larger better",
      "normalization_and_support": "Joint counts / own sampled dataset row count; threshold-conditioned eligible pair count for property mean.",
      "target_known_columns": "Explicit backend metric target/X only where catalog roles declare them; other fidelity/diagnostic/distance reports have no prediction target or attacker known set",
      "purpose": "Describe distribution_or_dependence_fidelity under exact backend roles; explicit efficacy is not automatically pure TSTR or a clinical task",
      "cost": {
        "measured": null,
        "status": "not_measured",
        "measurement_contract_pointer": "/sdgym_metric_contract/download_cache_cost_controls",
        "next_condition": "Choose actual backend/kwargs and row counts, retain errors/raw versus adjusted results, then measure explicit fit/sample/evaluation/total stages separately"
      },
      "version": {
        "SDGym": "0.15.1",
        "SDMetrics_static_reference": "0.29.0",
        "SDV_downloader_static_reference": "1.37.0",
        "runtime_resolution": "unresolved; dependency minimum is not a runtime lock"
      },
      "release_MIA": "not_established",
      "release_AIA": "not_established",
      "formal_guarantee": "not_established"
    },
    {
      "id": "SDGym.DiagnosticReport.DataValidity.BoundaryAdherence",
      "catalog_pointer": "/sdgym_metric_contract/metric_contract_catalog/4",
      "classification": "schema_value_relationship_validity",
      "estimand": "count(synthetic value between real min,max inclusive)/len(synthetic after conditional filtering)",
      "unknown_estimand_reason": null,
      "next_estimand_condition": null,
      "input_roles": {
        "real_data": "Same data passed to synthesizer training in benchmark _score; not independently held-out by this runner.",
        "synthetic_data": "Single table sampled n_samples=len(real_data); multi table sample scale=1.0. This source does not establish independent evaluation population, membership labels, attacker known columns or sealed prediction/truth order.",
        "target_known_columns": "Distribution/diagnostic/DCR reports have no declared prediction target or attacker-known feature set. Metadata sdtypes/key/relationship restrict participating fields. Explicit ML efficacy takes target directly or metadata target, which overrides explicit target; uses remaining table fields as X. Zoo task schema/rights/sealing must be separately declared.",
        "scope": "Similarity, validity, resource cost and backend efficacy are distinct quantities. No equivalence to official competition utility, membership/attribute-inference success, clinical benefit or formal differential privacy is established.",
        "epsilon": "No formal DP epsilon/delta is produced. get_frequencies pseudo-count1e-6, BN zero likelihood floor1e-8 and numerical tolerances are metric arithmetic, not privacy budgets."
      },
      "unit_scale_direction": "column valid fraction [0,1], larger better",
      "normalization_and_support": "Conditional synthetic row support, not real rows",
      "target_known_columns": "Explicit backend metric target/X only where catalog roles declare them; other fidelity/diagnostic/distance reports have no prediction target or attacker known set",
      "purpose": "Describe schema_value_relationship_validity under exact backend roles; explicit efficacy is not automatically pure TSTR or a clinical task",
      "cost": {
        "measured": null,
        "status": "not_measured",
        "measurement_contract_pointer": "/sdgym_metric_contract/download_cache_cost_controls",
        "next_condition": "Choose actual backend/kwargs and row counts, retain errors/raw versus adjusted results, then measure explicit fit/sample/evaluation/total stages separately"
      },
      "version": {
        "SDGym": "0.15.1",
        "SDMetrics_static_reference": "0.29.0",
        "SDV_downloader_static_reference": "1.37.0",
        "runtime_resolution": "unresolved; dependency minimum is not a runtime lock"
      },
      "release_MIA": "not_established",
      "release_AIA": "not_established",
      "formal_guarantee": "not_established"
    },
    {
      "id": "SDGym.DiagnosticReport.DataValidity.CategoryAdherence",
      "catalog_pointer": "/sdgym_metric_contract/metric_contract_catalog/5",
      "classification": "schema_value_relationship_validity",
      "estimand": "mean(synthetic.fillna(np.nan).isin(real.fillna(np.nan)))",
      "unknown_estimand_reason": null,
      "next_estimand_condition": null,
      "input_roles": {
        "real_data": "Same data passed to synthesizer training in benchmark _score; not independently held-out by this runner.",
        "synthetic_data": "Single table sampled n_samples=len(real_data); multi table sample scale=1.0. This source does not establish independent evaluation population, membership labels, attacker known columns or sealed prediction/truth order.",
        "target_known_columns": "Distribution/diagnostic/DCR reports have no declared prediction target or attacker-known feature set. Metadata sdtypes/key/relationship restrict participating fields. Explicit ML efficacy takes target directly or metadata target, which overrides explicit target; uses remaining table fields as X. Zoo task schema/rights/sealing must be separately declared.",
        "scope": "Similarity, validity, resource cost and backend efficacy are distinct quantities. No equivalence to official competition utility, membership/attribute-inference success, clinical benefit or formal differential privacy is established.",
        "epsilon": "No formal DP epsilon/delta is produced. get_frequencies pseudo-count1e-6, BN zero likelihood floor1e-8 and numerical tolerances are metric arithmetic, not privacy budgets."
      },
      "unit_scale_direction": "column category-valid fraction [0,1], larger better",
      "normalization_and_support": "All synthetic rows",
      "target_known_columns": "Explicit backend metric target/X only where catalog roles declare them; other fidelity/diagnostic/distance reports have no prediction target or attacker known set",
      "purpose": "Describe schema_value_relationship_validity under exact backend roles; explicit efficacy is not automatically pure TSTR or a clinical task",
      "cost": {
        "measured": null,
        "status": "not_measured",
        "measurement_contract_pointer": "/sdgym_metric_contract/download_cache_cost_controls",
        "next_condition": "Choose actual backend/kwargs and row counts, retain errors/raw versus adjusted results, then measure explicit fit/sample/evaluation/total stages separately"
      },
      "version": {
        "SDGym": "0.15.1",
        "SDMetrics_static_reference": "0.29.0",
        "SDV_downloader_static_reference": "1.37.0",
        "runtime_resolution": "unresolved; dependency minimum is not a runtime lock"
      },
      "release_MIA": "not_established",
      "release_AIA": "not_established",
      "formal_guarantee": "not_established"
    },
    {
      "id": "SDGym.DiagnosticReport.DataValidity.KeyUniqueness",
      "catalog_pointer": "/sdgym_metric_contract/metric_contract_catalog/6",
      "classification": "schema_value_relationship_validity",
      "estimand": "1-count(synthetic.duplicated() OR row all-null)/len(synthetic)",
      "unknown_estimand_reason": null,
      "next_estimand_condition": null,
      "input_roles": {
        "real_data": "Same data passed to synthesizer training in benchmark _score; not independently held-out by this runner.",
        "synthetic_data": "Single table sampled n_samples=len(real_data); multi table sample scale=1.0. This source does not establish independent evaluation population, membership labels, attacker known columns or sealed prediction/truth order.",
        "target_known_columns": "Distribution/diagnostic/DCR reports have no declared prediction target or attacker-known feature set. Metadata sdtypes/key/relationship restrict participating fields. Explicit ML efficacy takes target directly or metadata target, which overrides explicit target; uses remaining table fields as X. Zoo task schema/rights/sealing must be separately declared.",
        "scope": "Similarity, validity, resource cost and backend efficacy are distinct quantities. No equivalence to official competition utility, membership/attribute-inference success, clinical benefit or formal differential privacy is established.",
        "epsilon": "No formal DP epsilon/delta is produced. get_frequencies pseudo-count1e-6, BN zero likelihood floor1e-8 and numerical tolerances are metric arithmetic, not privacy budgets."
      },
      "unit_scale_direction": "key-valid fraction [0,1], larger better",
      "normalization_and_support": "All synthetic key rows, first occurrence of each nonnull key retained",
      "target_known_columns": "Explicit backend metric target/X only where catalog roles declare them; other fidelity/diagnostic/distance reports have no prediction target or attacker known set",
      "purpose": "Describe schema_value_relationship_validity under exact backend roles; explicit efficacy is not automatically pure TSTR or a clinical task",
      "cost": {
        "measured": null,
        "status": "not_measured",
        "measurement_contract_pointer": "/sdgym_metric_contract/download_cache_cost_controls",
        "next_condition": "Choose actual backend/kwargs and row counts, retain errors/raw versus adjusted results, then measure explicit fit/sample/evaluation/total stages separately"
      },
      "version": {
        "SDGym": "0.15.1",
        "SDMetrics_static_reference": "0.29.0",
        "SDV_downloader_static_reference": "1.37.0",
        "runtime_resolution": "unresolved; dependency minimum is not a runtime lock"
      },
      "release_MIA": "not_established",
      "release_AIA": "not_established",
      "formal_guarantee": "not_established"
    },
    {
      "id": "SDGym.DiagnosticReport.DataStructure.TableStructure",
      "catalog_pointer": "/sdgym_metric_contract/metric_contract_catalog/7",
      "classification": "schema_value_relationship_validity",
      "estimand": "|set((column,str(dtype)))real intersection synthetic| / |union|",
      "unknown_estimand_reason": null,
      "next_estimand_condition": null,
      "input_roles": {
        "real_data": "Same data passed to synthesizer training in benchmark _score; not independently held-out by this runner.",
        "synthetic_data": "Single table sampled n_samples=len(real_data); multi table sample scale=1.0. This source does not establish independent evaluation population, membership labels, attacker known columns or sealed prediction/truth order.",
        "target_known_columns": "Distribution/diagnostic/DCR reports have no declared prediction target or attacker-known feature set. Metadata sdtypes/key/relationship restrict participating fields. Explicit ML efficacy takes target directly or metadata target, which overrides explicit target; uses remaining table fields as X. Zoo task schema/rights/sealing must be separately declared.",
        "scope": "Similarity, validity, resource cost and backend efficacy are distinct quantities. No equivalence to official competition utility, membership/attribute-inference success, clinical benefit or formal differential privacy is established.",
        "epsilon": "No formal DP epsilon/delta is produced. get_frequencies pseudo-count1e-6, BN zero likelihood floor1e-8 and numerical tolerances are metric arithmetic, not privacy budgets."
      },
      "unit_scale_direction": "table structure similarity [0,1], larger better",
      "normalization_and_support": "Union of name/dtype pairs",
      "target_known_columns": "Explicit backend metric target/X only where catalog roles declare them; other fidelity/diagnostic/distance reports have no prediction target or attacker known set",
      "purpose": "Describe schema_value_relationship_validity under exact backend roles; explicit efficacy is not automatically pure TSTR or a clinical task",
      "cost": {
        "measured": null,
        "status": "not_measured",
        "measurement_contract_pointer": "/sdgym_metric_contract/download_cache_cost_controls",
        "next_condition": "Choose actual backend/kwargs and row counts, retain errors/raw versus adjusted results, then measure explicit fit/sample/evaluation/total stages separately"
      },
      "version": {
        "SDGym": "0.15.1",
        "SDMetrics_static_reference": "0.29.0",
        "SDV_downloader_static_reference": "1.37.0",
        "runtime_resolution": "unresolved; dependency minimum is not a runtime lock"
      },
      "release_MIA": "not_established",
      "release_AIA": "not_established",
      "formal_guarantee": "not_established"
    },
    {
      "id": "SDGym.MultiQuality.Cardinality.CardinalityShapeSimilarity",
      "catalog_pointer": "/sdgym_metric_contract/metric_contract_catalog/8",
      "classification": "distribution_or_dependence_fidelity",
      "estimand": "1 - KS_D(real child-count-per-parent distribution, synthetic child-count-per-parent distribution)",
      "unknown_estimand_reason": null,
      "next_estimand_condition": null,
      "input_roles": {
        "real_data": "Same data passed to synthesizer training in benchmark _score; not independently held-out by this runner.",
        "synthetic_data": "Single table sampled n_samples=len(real_data); multi table sample scale=1.0. This source does not establish independent evaluation population, membership labels, attacker known columns or sealed prediction/truth order.",
        "target_known_columns": "Distribution/diagnostic/DCR reports have no declared prediction target or attacker-known feature set. Metadata sdtypes/key/relationship restrict participating fields. Explicit ML efficacy takes target directly or metadata target, which overrides explicit target; uses remaining table fields as X. Zoo task schema/rights/sealing must be separately declared.",
        "scope": "Similarity, validity, resource cost and backend efficacy are distinct quantities. No equivalence to official competition utility, membership/attribute-inference success, clinical benefit or formal differential privacy is established.",
        "epsilon": "No formal DP epsilon/delta is produced. get_frequencies pseudo-count1e-6, BN zero likelihood floor1e-8 and numerical tolerances are metric arithmetic, not privacy budgets."
      },
      "unit_scale_direction": "relationship distribution similarity [0,1], larger better",
      "normalization_and_support": "Cardinality empirical CDF over own parent keys; relationship detail scores averaged, property contributes equally to other properties",
      "target_known_columns": "Explicit backend metric target/X only where catalog roles declare them; other fidelity/diagnostic/distance reports have no prediction target or attacker known set",
      "purpose": "Describe distribution_or_dependence_fidelity under exact backend roles; explicit efficacy is not automatically pure TSTR or a clinical task",
      "cost": {
        "measured": null,
        "status": "not_measured",
        "measurement_contract_pointer": "/sdgym_metric_contract/download_cache_cost_controls",
        "next_condition": "Choose actual backend/kwargs and row counts, retain errors/raw versus adjusted results, then measure explicit fit/sample/evaluation/total stages separately"
      },
      "version": {
        "SDGym": "0.15.1",
        "SDMetrics_static_reference": "0.29.0",
        "SDV_downloader_static_reference": "1.37.0",
        "runtime_resolution": "unresolved; dependency minimum is not a runtime lock"
      },
      "release_MIA": "not_established",
      "release_AIA": "not_established",
      "formal_guarantee": "not_established"
    },
    {
      "id": "SDGym.MultiDiagnostic.RelationshipValidity.ReferentialIntegrity",
      "catalog_pointer": "/sdgym_metric_contract/metric_contract_catalog/9",
      "classification": "schema_value_relationship_validity",
      "estimand": "mean(synthetic FK left-join deduplicated synthetic PK has indicator both)",
      "unknown_estimand_reason": null,
      "next_estimand_condition": null,
      "input_roles": {
        "real_data": "Same data passed to synthesizer training in benchmark _score; not independently held-out by this runner.",
        "synthetic_data": "Single table sampled n_samples=len(real_data); multi table sample scale=1.0. This source does not establish independent evaluation population, membership labels, attacker known columns or sealed prediction/truth order.",
        "target_known_columns": "Distribution/diagnostic/DCR reports have no declared prediction target or attacker-known feature set. Metadata sdtypes/key/relationship restrict participating fields. Explicit ML efficacy takes target directly or metadata target, which overrides explicit target; uses remaining table fields as X. Zoo task schema/rights/sealing must be separately declared.",
        "scope": "Similarity, validity, resource cost and backend efficacy are distinct quantities. No equivalence to official competition utility, membership/attribute-inference success, clinical benefit or formal differential privacy is established.",
        "epsilon": "No formal DP epsilon/delta is produced. get_frequencies pseudo-count1e-6, BN zero likelihood floor1e-8 and numerical tolerances are metric arithmetic, not privacy budgets."
      },
      "unit_scale_direction": "relationship valid fraction [0,1], larger better",
      "normalization_and_support": "Synthetic FK rows after conditional null handling",
      "target_known_columns": "Explicit backend metric target/X only where catalog roles declare them; other fidelity/diagnostic/distance reports have no prediction target or attacker known set",
      "purpose": "Describe schema_value_relationship_validity under exact backend roles; explicit efficacy is not automatically pure TSTR or a clinical task",
      "cost": {
        "measured": null,
        "status": "not_measured",
        "measurement_contract_pointer": "/sdgym_metric_contract/download_cache_cost_controls",
        "next_condition": "Choose actual backend/kwargs and row counts, retain errors/raw versus adjusted results, then measure explicit fit/sample/evaluation/total stages separately"
      },
      "version": {
        "SDGym": "0.15.1",
        "SDMetrics_static_reference": "0.29.0",
        "SDV_downloader_static_reference": "1.37.0",
        "runtime_resolution": "unresolved; dependency minimum is not a runtime lock"
      },
      "release_MIA": "not_established",
      "release_AIA": "not_established",
      "formal_guarantee": "not_established"
    },
    {
      "id": "SDGym.MultiDiagnostic.RelationshipValidity.CardinalityBoundaryAdherence",
      "catalog_pointer": "/sdgym_metric_contract/metric_contract_catalog/10",
      "classification": "schema_value_relationship_validity",
      "estimand": "fraction synthetic parents with child counts between real parent cardinality min,max inclusive; missing child counts filled0",
      "unknown_estimand_reason": null,
      "next_estimand_condition": null,
      "input_roles": {
        "real_data": "Same data passed to synthesizer training in benchmark _score; not independently held-out by this runner.",
        "synthetic_data": "Single table sampled n_samples=len(real_data); multi table sample scale=1.0. This source does not establish independent evaluation population, membership labels, attacker known columns or sealed prediction/truth order.",
        "target_known_columns": "Distribution/diagnostic/DCR reports have no declared prediction target or attacker-known feature set. Metadata sdtypes/key/relationship restrict participating fields. Explicit ML efficacy takes target directly or metadata target, which overrides explicit target; uses remaining table fields as X. Zoo task schema/rights/sealing must be separately declared.",
        "scope": "Similarity, validity, resource cost and backend efficacy are distinct quantities. No equivalence to official competition utility, membership/attribute-inference success, clinical benefit or formal differential privacy is established.",
        "epsilon": "No formal DP epsilon/delta is produced. get_frequencies pseudo-count1e-6, BN zero likelihood floor1e-8 and numerical tolerances are metric arithmetic, not privacy budgets."
      },
      "unit_scale_direction": "relationship valid fraction [0,1], larger better",
      "normalization_and_support": "Synthetic parent-key-indexed cardinality rows",
      "target_known_columns": "Explicit backend metric target/X only where catalog roles declare them; other fidelity/diagnostic/distance reports have no prediction target or attacker known set",
      "purpose": "Describe schema_value_relationship_validity under exact backend roles; explicit efficacy is not automatically pure TSTR or a clinical task",
      "cost": {
        "measured": null,
        "status": "not_measured",
        "measurement_contract_pointer": "/sdgym_metric_contract/download_cache_cost_controls",
        "next_condition": "Choose actual backend/kwargs and row counts, retain errors/raw versus adjusted results, then measure explicit fit/sample/evaluation/total stages separately"
      },
      "version": {
        "SDGym": "0.15.1",
        "SDMetrics_static_reference": "0.29.0",
        "SDV_downloader_static_reference": "1.37.0",
        "runtime_resolution": "unresolved; dependency minimum is not a runtime lock"
      },
      "release_MIA": "not_established",
      "release_AIA": "not_established",
      "formal_guarantee": "not_established"
    },
    {
      "id": "SDGym.Privacy_Score.DCRBaselineProtection",
      "catalog_pointer": "/sdgym_metric_contract/metric_contract_catalog/11",
      "classification": "nearest_record_distance_proxy",
      "estimand": "For each iteration min(median_i nearest-distance(synthetic_i,real_i)/median_i nearest-distance(random_i,real_i),1); arithmetic mean across2 iterations. Baseline median0 -> NaN, not protection0 or1.",
      "unknown_estimand_reason": null,
      "next_estimand_condition": null,
      "input_roles": {
        "real_data": "Same data passed to synthesizer training in benchmark _score; not independently held-out by this runner.",
        "synthetic_data": "Single table sampled n_samples=len(real_data); multi table sample scale=1.0. This source does not establish independent evaluation population, membership labels, attacker known columns or sealed prediction/truth order.",
        "target_known_columns": "Distribution/diagnostic/DCR reports have no declared prediction target or attacker-known feature set. Metadata sdtypes/key/relationship restrict participating fields. Explicit ML efficacy takes target directly or metadata target, which overrides explicit target; uses remaining table fields as X. Zoo task schema/rights/sealing must be separately declared.",
        "scope": "Similarity, validity, resource cost and backend efficacy are distinct quantities. No equivalence to official competition utility, membership/attribute-inference success, clinical benefit or formal differential privacy is established.",
        "epsilon": "No formal DP epsilon/delta is produced. get_frequencies pseudo-count1e-6, BN zero likelihood floor1e-8 and numerical tolerances are metric arithmetic, not privacy budgets."
      },
      "unit_scale_direction": "dimensionless nearest-record baseline ratio [0,1], larger is farther relative to random baseline",
      "normalization_and_support": "Distance divides by number of common statistical columns; per-iteration synthetic and random medians; ratio denominator random median; final average denominator2.",
      "target_known_columns": "Explicit backend metric target/X only where catalog roles declare them; other fidelity/diagnostic/distance reports have no prediction target or attacker known set",
      "purpose": "Describe nearest_record_distance_proxy under exact backend roles; explicit efficacy is not automatically pure TSTR or a clinical task",
      "cost": {
        "measured": null,
        "status": "not_measured",
        "measurement_contract_pointer": "/sdgym_metric_contract/download_cache_cost_controls",
        "next_condition": "Choose actual backend/kwargs and row counts, retain errors/raw versus adjusted results, then measure explicit fit/sample/evaluation/total stages separately"
      },
      "version": {
        "SDGym": "0.15.1",
        "SDMetrics_static_reference": "0.29.0",
        "SDV_downloader_static_reference": "1.37.0",
        "runtime_resolution": "unresolved; dependency minimum is not a runtime lock"
      },
      "release_MIA": "not_established",
      "release_AIA": "not_established",
      "formal_guarantee": "not_established"
    },
    {
      "id": "SDGym.Optional.NewRowSynthesis",
      "catalog_pointer": "/sdgym_metric_contract/metric_contract_catalog/12",
      "classification": "record_reproduction_proxy",
      "estimand": "num_new_rows / len(selected synthetic rows); new means no real row matches every eligible numerical/datetime/categorical/boolean field. Returns num_new_rows and num_matched_rows too.",
      "unknown_estimand_reason": null,
      "next_estimand_condition": null,
      "input_roles": {
        "real_data": "Same data passed to synthesizer training in benchmark _score; not independently held-out by this runner.",
        "synthetic_data": "Single table sampled n_samples=len(real_data); multi table sample scale=1.0. This source does not establish independent evaluation population, membership labels, attacker known columns or sealed prediction/truth order.",
        "target_known_columns": "Distribution/diagnostic/DCR reports have no declared prediction target or attacker-known feature set. Metadata sdtypes/key/relationship restrict participating fields. Explicit ML efficacy takes target directly or metadata target, which overrides explicit target; uses remaining table fields as X. Zoo task schema/rights/sealing must be separately declared.",
        "scope": "Similarity, validity, resource cost and backend efficacy are distinct quantities. No equivalence to official competition utility, membership/attribute-inference success, clinical benefit or formal differential privacy is established.",
        "epsilon": "No formal DP epsilon/delta is produced. get_frequencies pseudo-count1e-6, BN zero likelihood floor1e-8 and numerical tolerances are metric arithmetic, not privacy budgets."
      },
      "unit_scale_direction": "novel synthetic-row fraction [0,1], normalized unchanged, larger means fewer matching synthetic rows",
      "normalization_and_support": "Selected synthetic row count; each repeated synthetic row counted separately, not distinct synthetic rows, not number of unique/matching real persons. Empty or no eligible fields needs dynamic/source followup.",
      "target_known_columns": "Explicit backend metric target/X only where catalog roles declare them; other fidelity/diagnostic/distance reports have no prediction target or attacker known set",
      "purpose": "Describe record_reproduction_proxy under exact backend roles; explicit efficacy is not automatically pure TSTR or a clinical task",
      "cost": {
        "measured": null,
        "status": "not_measured",
        "measurement_contract_pointer": "/sdgym_metric_contract/download_cache_cost_controls",
        "next_condition": "Choose actual backend/kwargs and row counts, retain errors/raw versus adjusted results, then measure explicit fit/sample/evaluation/total stages separately"
      },
      "version": {
        "SDGym": "0.15.1",
        "SDMetrics_static_reference": "0.29.0",
        "SDV_downloader_static_reference": "1.37.0",
        "runtime_resolution": "unresolved; dependency minimum is not a runtime lock"
      },
      "release_MIA": "not_established",
      "release_AIA": "not_established",
      "formal_guarantee": "not_established"
    },
    {
      "id": "SDGym.Optional.TVComplement",
      "catalog_pointer": "/sdgym_metric_contract/metric_contract_catalog/13",
      "classification": "distribution_or_dependence_fidelity",
      "estimand": "Column TVComplement uses dropna, synthetic-only category adds1e-6 pseudo-count to real Counter and renormalizes real, then1-.5*L1 frequencies. Single-table nanmean over eligible categorical/boolean columns; multi-table wrapper combines underlying table scores.",
      "unknown_estimand_reason": null,
      "next_estimand_condition": null,
      "input_roles": {
        "real_data": "Same data passed to synthesizer training in benchmark _score; not independently held-out by this runner.",
        "synthetic_data": "Single table sampled n_samples=len(real_data); multi table sample scale=1.0. This source does not establish independent evaluation population, membership labels, attacker known columns or sealed prediction/truth order.",
        "target_known_columns": "Distribution/diagnostic/DCR reports have no declared prediction target or attacker-known feature set. Metadata sdtypes/key/relationship restrict participating fields. Explicit ML efficacy takes target directly or metadata target, which overrides explicit target; uses remaining table fields as X. Zoo task schema/rights/sealing must be separately declared.",
        "scope": "Similarity, validity, resource cost and backend efficacy are distinct quantities. No equivalence to official competition utility, membership/attribute-inference success, clinical benefit or formal differential privacy is established.",
        "epsilon": "No formal DP epsilon/delta is produced. get_frequencies pseudo-count1e-6, BN zero likelihood floor1e-8 and numerical tolerances are metric arithmetic, not privacy budgets."
      },
      "unit_scale_direction": "dimensionless [0,1] marginal similarity, normalized unchanged",
      "normalization_and_support": "Own nonmissing synthetic count / regularized real count; then available column/table scores",
      "target_known_columns": "Explicit backend metric target/X only where catalog roles declare them; other fidelity/diagnostic/distance reports have no prediction target or attacker known set",
      "purpose": "Describe distribution_or_dependence_fidelity under exact backend roles; explicit efficacy is not automatically pure TSTR or a clinical task",
      "cost": {
        "measured": null,
        "status": "not_measured",
        "measurement_contract_pointer": "/sdgym_metric_contract/download_cache_cost_controls",
        "next_condition": "Choose actual backend/kwargs and row counts, retain errors/raw versus adjusted results, then measure explicit fit/sample/evaluation/total stages separately"
      },
      "version": {
        "SDGym": "0.15.1",
        "SDMetrics_static_reference": "0.29.0",
        "SDV_downloader_static_reference": "1.37.0",
        "runtime_resolution": "unresolved; dependency minimum is not a runtime lock"
      },
      "release_MIA": "not_established",
      "release_AIA": "not_established",
      "formal_guarantee": "not_established"
    },
    {
      "id": "SDGym.Optional.CSTest",
      "catalog_pointer": "/sdgym_metric_contract/metric_contract_catalog/14",
      "classification": "distribution_or_dependence_fidelity",
      "estimand": "scipy chisquare(f_obs normalized synthetic frequencies, f_exp normalized real frequencies); returns p-value. One supported category ->1. get_frequencies adds1e-6 real pseudo-count for synthetic-only category.",
      "unknown_estimand_reason": null,
      "next_estimand_condition": null,
      "input_roles": "real vs synthetic marginal distribution, no target/X",
      "unit_scale_direction": "p-value, normalized unchanged, larger value indicates less evidence against equality within this construction; not probability distributions are equal",
      "normalization_and_support": "Categorical/boolean column counts normalized separately, then column nanmean; multi-table wrapper aggregates underlying table scores",
      "target_known_columns": "Explicit backend metric target/X only where catalog roles declare them; other fidelity/diagnostic/distance reports have no prediction target or attacker known set",
      "purpose": "Describe distribution_or_dependence_fidelity under exact backend roles; explicit efficacy is not automatically pure TSTR or a clinical task",
      "cost": {
        "measured": null,
        "status": "not_measured",
        "measurement_contract_pointer": "/sdgym_metric_contract/download_cache_cost_controls",
        "next_condition": "Choose actual backend/kwargs and row counts, retain errors/raw versus adjusted results, then measure explicit fit/sample/evaluation/total stages separately"
      },
      "version": {
        "SDGym": "0.15.1",
        "SDMetrics_static_reference": "0.29.0",
        "SDV_downloader_static_reference": "1.37.0",
        "runtime_resolution": "unresolved; dependency minimum is not a runtime lock"
      },
      "release_MIA": "not_established",
      "release_AIA": "not_established",
      "formal_guarantee": "not_established"
    },
    {
      "id": "SDGym.Optional.KSComplement",
      "catalog_pointer": "/sdgym_metric_contract/metric_contract_catalog/15",
      "classification": "distribution_or_dependence_fidelity",
      "estimand": "Underlying KSComplement per numerical/datetime column, column nanmean then optional multi-table wrapper",
      "unknown_estimand_reason": null,
      "next_estimand_condition": null,
      "input_roles": "real vs synthetic marginal distribution, no target/X",
      "unit_scale_direction": "normalized [0,1] similarity",
      "normalization_and_support": "Eligible non-NaN column/table scores, not record pooled average",
      "target_known_columns": "Explicit backend metric target/X only where catalog roles declare them; other fidelity/diagnostic/distance reports have no prediction target or attacker known set",
      "purpose": "Describe distribution_or_dependence_fidelity under exact backend roles; explicit efficacy is not automatically pure TSTR or a clinical task",
      "cost": {
        "measured": null,
        "status": "not_measured",
        "measurement_contract_pointer": "/sdgym_metric_contract/download_cache_cost_controls",
        "next_condition": "Choose actual backend/kwargs and row counts, retain errors/raw versus adjusted results, then measure explicit fit/sample/evaluation/total stages separately"
      },
      "version": {
        "SDGym": "0.15.1",
        "SDMetrics_static_reference": "0.29.0",
        "SDV_downloader_static_reference": "1.37.0",
        "runtime_resolution": "unresolved; dependency minimum is not a runtime lock"
      },
      "release_MIA": "not_established",
      "release_AIA": "not_established",
      "formal_guarantee": "not_established"
    },
    {
      "id": "SDGym.Optional.BinaryEfficacy",
      "catalog_pointer": "/sdgym_metric_contract/metric_contract_catalog/16",
      "classification": "backend_defined_predictive_utility",
      "estimand": "default sklearn binary F1=2TP/(2TP+FP+FN), normalized unchanged. Explicit scorer or tuple scorers can change meaning and need separate setting review.",
      "unknown_estimand_reason": null,
      "next_estimand_condition": null,
      "input_roles": "First argument real_data is test; second synthetic_data is train. target removed from each, remaining fields X. Object labels map positive to first test truth.unique()[0] including train mapping, so test labels affect fit-side label coding. Not a sealed target-blind Zoo fit contract.",
      "unit_scale_direction": "F1 [0,1], larger better",
      "normalization_and_support": "F1 class confusion count on real test rows",
      "target_known_columns": "Explicit backend metric target/X only where catalog roles declare them; other fidelity/diagnostic/distance reports have no prediction target or attacker known set",
      "purpose": "Describe backend_defined_predictive_utility under exact backend roles; explicit efficacy is not automatically pure TSTR or a clinical task",
      "cost": {
        "measured": null,
        "status": "not_measured",
        "measurement_contract_pointer": "/sdgym_metric_contract/download_cache_cost_controls",
        "next_condition": "Choose actual backend/kwargs and row counts, retain errors/raw versus adjusted results, then measure explicit fit/sample/evaluation/total stages separately"
      },
      "version": {
        "SDGym": "0.15.1",
        "SDMetrics_static_reference": "0.29.0",
        "SDV_downloader_static_reference": "1.37.0",
        "runtime_resolution": "unresolved; dependency minimum is not a runtime lock"
      },
      "release_MIA": "not_established",
      "release_AIA": "not_established",
      "formal_guarantee": "not_established"
    },
    {
      "id": "SDGym.Optional.MulticlassEfficacy",
      "catalog_pointer": "/sdgym_metric_contract/metric_contract_catalog/17",
      "classification": "backend_defined_predictive_utility",
      "estimand": "sklearn f1_score(...,average='macro')",
      "unknown_estimand_reason": null,
      "next_estimand_condition": null,
      "input_roles": "Synthetic train, real test, target explicit or metadata overrides; remaining fields X; shared train-fit preprocessing/constant fallback",
      "unit_scale_direction": "macro F1 [0,1], normalized unchanged",
      "normalization_and_support": "Backend default participating label count for macro of per-label F1; no public fixed universe declared here",
      "target_known_columns": "Explicit backend metric target/X only where catalog roles declare them; other fidelity/diagnostic/distance reports have no prediction target or attacker known set",
      "purpose": "Describe backend_defined_predictive_utility under exact backend roles; explicit efficacy is not automatically pure TSTR or a clinical task",
      "cost": {
        "measured": null,
        "status": "not_measured",
        "measurement_contract_pointer": "/sdgym_metric_contract/download_cache_cost_controls",
        "next_condition": "Choose actual backend/kwargs and row counts, retain errors/raw versus adjusted results, then measure explicit fit/sample/evaluation/total stages separately"
      },
      "version": {
        "SDGym": "0.15.1",
        "SDMetrics_static_reference": "0.29.0",
        "SDV_downloader_static_reference": "1.37.0",
        "runtime_resolution": "unresolved; dependency minimum is not a runtime lock"
      },
      "release_MIA": "not_established",
      "release_AIA": "not_established",
      "formal_guarantee": "not_established"
    },
    {
      "id": "SDGym.Optional.RegressionEfficacy",
      "catalog_pointer": "/sdgym_metric_contract/metric_contract_catalog/18",
      "classification": "backend_defined_predictive_utility",
      "estimand": "sklearn R2=1-SSE/SST; raw range(-inf,1]; BaseMetric normalized exp(raw-1), not max(0,R2) or MAE/RMSE",
      "unknown_estimand_reason": null,
      "next_estimand_condition": null,
      "input_roles": "Synthetic train real test; declared target, remaining fields X; shared train-fit pipeline, single train target value constant fallback",
      "unit_scale_direction": "dimensionless raw R2 / exponential normalized score, larger better",
      "normalization_and_support": "Real test sum centered squared deviations; backend constant-target/less-than2-row policy unresolved",
      "target_known_columns": "Explicit backend metric target/X only where catalog roles declare them; other fidelity/diagnostic/distance reports have no prediction target or attacker known set",
      "purpose": "Describe backend_defined_predictive_utility under exact backend roles; explicit efficacy is not automatically pure TSTR or a clinical task",
      "cost": {
        "measured": null,
        "status": "not_measured",
        "measurement_contract_pointer": "/sdgym_metric_contract/download_cache_cost_controls",
        "next_condition": "Choose actual backend/kwargs and row counts, retain errors/raw versus adjusted results, then measure explicit fit/sample/evaluation/total stages separately"
      },
      "version": {
        "SDGym": "0.15.1",
        "SDMetrics_static_reference": "0.29.0",
        "SDV_downloader_static_reference": "1.37.0",
        "runtime_resolution": "unresolved; dependency minimum is not a runtime lock"
      },
      "release_MIA": "not_established",
      "release_AIA": "not_established",
      "formal_guarantee": "not_established"
    },
    {
      "id": "SDGym.Optional.BNLogLikelihood",
      "catalog_pointer": "/sdgym_metric_contract/metric_contract_catalog/19",
      "classification": "distribution_or_dependence_fidelity",
      "estimand": "mean_synthetic ln p_real_fit(x), zero probabilities replaced1e-8; normalized exp(mean log p)",
      "unknown_estimand_reason": null,
      "next_estimand_condition": null,
      "input_roles": "Fit BayesianNetwork on real categorical/boolean columns; evaluate synthetic rows. Category coding uses concatenated real+synthetic category universe. No target/X split.",
      "unit_scale_direction": "raw log probability nat/row, normalized geometric mean probability",
      "normalization_and_support": "Synthetic rows (ordinary mean, NaN propagates)",
      "target_known_columns": "Explicit backend metric target/X only where catalog roles declare them; other fidelity/diagnostic/distance reports have no prediction target or attacker known set",
      "purpose": "Describe distribution_or_dependence_fidelity under exact backend roles; explicit efficacy is not automatically pure TSTR or a clinical task",
      "cost": {
        "measured": null,
        "status": "not_measured",
        "measurement_contract_pointer": "/sdgym_metric_contract/download_cache_cost_controls",
        "next_condition": "Choose actual backend/kwargs and row counts, retain errors/raw versus adjusted results, then measure explicit fit/sample/evaluation/total stages separately"
      },
      "version": {
        "SDGym": "0.15.1",
        "SDMetrics_static_reference": "0.29.0",
        "SDV_downloader_static_reference": "1.37.0",
        "runtime_resolution": "unresolved; dependency minimum is not a runtime lock"
      },
      "release_MIA": "not_established",
      "release_AIA": "not_established",
      "formal_guarantee": "not_established"
    },
    {
      "id": "SDGym.Optional.GMLogLikelihood",
      "catalog_pointer": "/sdgym_metric_contract/metric_contract_catalog/20",
      "classification": "distribution_or_dependence_fidelity",
      "estimand": "Fit GMM on real numerical fields; gmm.score(synthetic) mean log density per synthetic row, then mean successful iteration scores; normalized logistic(raw). Multiple components/covariance candidates choose lowest BIC on real before retries.",
      "unknown_estimand_reason": null,
      "next_estimand_condition": null,
      "input_roles": {
        "real_data": "Same data passed to synthesizer training in benchmark _score; not independently held-out by this runner.",
        "synthetic_data": "Single table sampled n_samples=len(real_data); multi table sample scale=1.0. This source does not establish independent evaluation population, membership labels, attacker known columns or sealed prediction/truth order.",
        "target_known_columns": "Distribution/diagnostic/DCR reports have no declared prediction target or attacker-known feature set. Metadata sdtypes/key/relationship restrict participating fields. Explicit ML efficacy takes target directly or metadata target, which overrides explicit target; uses remaining table fields as X. Zoo task schema/rights/sealing must be separately declared.",
        "scope": "Similarity, validity, resource cost and backend efficacy are distinct quantities. No equivalence to official competition utility, membership/attribute-inference success, clinical benefit or formal differential privacy is established.",
        "epsilon": "No formal DP epsilon/delta is produced. get_frequencies pseudo-count1e-6, BN zero likelihood floor1e-8 and numerical tolerances are metric arithmetic, not privacy budgets."
      },
      "unit_scale_direction": "raw log density nat/row (depends on coordinate units), normalized dimensionless logistic; larger better",
      "normalization_and_support": "Synthetic rows within model.score, then count successful GMM fits",
      "target_known_columns": "Explicit backend metric target/X only where catalog roles declare them; other fidelity/diagnostic/distance reports have no prediction target or attacker known set",
      "purpose": "Describe distribution_or_dependence_fidelity under exact backend roles; explicit efficacy is not automatically pure TSTR or a clinical task",
      "cost": {
        "measured": null,
        "status": "not_measured",
        "measurement_contract_pointer": "/sdgym_metric_contract/download_cache_cost_controls",
        "next_condition": "Choose actual backend/kwargs and row counts, retain errors/raw versus adjusted results, then measure explicit fit/sample/evaluation/total stages separately"
      },
      "version": {
        "SDGym": "0.15.1",
        "SDMetrics_static_reference": "0.29.0",
        "SDV_downloader_static_reference": "1.37.0",
        "runtime_resolution": "unresolved; dependency minimum is not a runtime lock"
      },
      "release_MIA": "not_established",
      "release_AIA": "not_established",
      "formal_guarantee": "not_established"
    },
    {
      "id": "SDGym.LegacySequential.LSTMClassifierEfficacy",
      "catalog_pointer": "/sdgym_metric_contract/metric_contract_catalog/21",
      "classification": "backend_defined_predictive_utility",
      "estimand": "synthetic-trained accuracy on real held-out entities / real-trained accuracy on same real held-out entities; raw>=0 potentially>1; normalized1-exp(-raw)",
      "unknown_estimand_reason": null,
      "next_estimand_condition": null,
      "input_roles": "HyperTransformer fit ALL real nonkey/nontarget rows before real train/test split; entity target is first group row; sequence_key and target required, metadata target overrides explicit. Not pure synthetic-only preprocessing.",
      "unit_scale_direction": "raw accuracy ratio; normalized score; documentation mentions ROC-AUC but actual lstm_classifier returns accuracy",
      "normalization_and_support": "Held-out real entity accuracy, then real-trained accuracy baseline. Baseline0 unguarded.",
      "target_known_columns": "Explicit backend metric target/X only where catalog roles declare them; other fidelity/diagnostic/distance reports have no prediction target or attacker known set",
      "purpose": "Describe backend_defined_predictive_utility under exact backend roles; explicit efficacy is not automatically pure TSTR or a clinical task",
      "cost": {
        "measured": null,
        "status": "not_measured",
        "measurement_contract_pointer": "/sdgym_metric_contract/download_cache_cost_controls",
        "next_condition": "Choose actual backend/kwargs and row counts, retain errors/raw versus adjusted results, then measure explicit fit/sample/evaluation/total stages separately"
      },
      "version": {
        "SDGym": "0.15.1",
        "SDMetrics_static_reference": "0.29.0",
        "SDV_downloader_static_reference": "1.37.0",
        "runtime_resolution": "unresolved; dependency minimum is not a runtime lock"
      },
      "release_MIA": "not_established",
      "release_AIA": "not_established",
      "formal_guarantee": "not_established"
    },
    {
      "id": "SDGym.LegacySequential.LSTMDetection",
      "catalog_pointer": "/sdgym_metric_contract/metric_contract_catalog/22",
      "classification": "dataset_origin_detection_proxy",
      "estimand": "1 - held-out origin classifier accuracy; raw[0,1], normalized unchanged, not 1-ROC-AUC despite stale class prose",
      "unknown_estimand_reason": null,
      "next_estimand_condition": null,
      "input_roles": "Real=origin0,synthetic=origin1; HyperTransformer fit real nonkey rows; entity groups converted arrays; shuffled stratified train/test on pooled entities",
      "unit_scale_direction": "inverted origin classification accuracy, larger harder to distinguish; random balanced classifier around.5, not1",
      "normalization_and_support": "Test entities count",
      "target_known_columns": "Explicit backend metric target/X only where catalog roles declare them; other fidelity/diagnostic/distance reports have no prediction target or attacker known set",
      "purpose": "Describe dataset_origin_detection_proxy under exact backend roles; explicit efficacy is not automatically pure TSTR or a clinical task",
      "cost": {
        "measured": null,
        "status": "not_measured",
        "measurement_contract_pointer": "/sdgym_metric_contract/download_cache_cost_controls",
        "next_condition": "Choose actual backend/kwargs and row counts, retain errors/raw versus adjusted results, then measure explicit fit/sample/evaluation/total stages separately"
      },
      "version": {
        "SDGym": "0.15.1",
        "SDMetrics_static_reference": "0.29.0",
        "SDV_downloader_static_reference": "1.37.0",
        "runtime_resolution": "unresolved; dependency minimum is not a runtime lock"
      },
      "release_MIA": "not_established",
      "release_AIA": "not_established",
      "formal_guarantee": "not_established"
    },
    {
      "id": "SDGym.LegacySequential.TSFClassifierEfficacy",
      "catalog_pointer": "/sdgym_metric_contract/metric_contract_catalog/23",
      "classification": "unresolved_backend_metric",
      "estimand": null,
      "unknown_estimand_reason": "declared_in_sdgym_constant_but_absent_from_sdmetrics_0.29.0_source",
      "next_estimand_condition": "Select/pin actual runtime backend and verify class source; do not substitute LSTM or another method.",
      "input_roles": {
        "real_data": "Same data passed to synthesizer training in benchmark _score; not independently held-out by this runner.",
        "synthetic_data": "Single table sampled n_samples=len(real_data); multi table sample scale=1.0. This source does not establish independent evaluation population, membership labels, attacker known columns or sealed prediction/truth order.",
        "target_known_columns": "Distribution/diagnostic/DCR reports have no declared prediction target or attacker-known feature set. Metadata sdtypes/key/relationship restrict participating fields. Explicit ML efficacy takes target directly or metadata target, which overrides explicit target; uses remaining table fields as X. Zoo task schema/rights/sealing must be separately declared.",
        "scope": "Similarity, validity, resource cost and backend efficacy are distinct quantities. No equivalence to official competition utility, membership/attribute-inference success, clinical benefit or formal differential privacy is established.",
        "epsilon": "No formal DP epsilon/delta is produced. get_frequencies pseudo-count1e-6, BN zero likelihood floor1e-8 and numerical tolerances are metric arithmetic, not privacy budgets."
      },
      "unit_scale_direction": null,
      "normalization_and_support": null,
      "target_known_columns": "Explicit backend metric target/X only where catalog roles declare them; other fidelity/diagnostic/distance reports have no prediction target or attacker known set",
      "purpose": "Describe unresolved_backend_metric under exact backend roles; explicit efficacy is not automatically pure TSTR or a clinical task",
      "cost": {
        "measured": null,
        "status": "not_measured",
        "measurement_contract_pointer": "/sdgym_metric_contract/download_cache_cost_controls",
        "next_condition": "Choose actual backend/kwargs and row counts, retain errors/raw versus adjusted results, then measure explicit fit/sample/evaluation/total stages separately"
      },
      "version": {
        "SDGym": "0.15.1",
        "SDMetrics_static_reference": "0.29.0",
        "SDV_downloader_static_reference": "1.37.0",
        "runtime_resolution": "unresolved; dependency minimum is not a runtime lock"
      },
      "release_MIA": "not_established",
      "release_AIA": "not_established",
      "formal_guarantee": "not_established"
    },
    {
      "id": "SDGym.LegacySequential.TSFCDetection",
      "catalog_pointer": "/sdgym_metric_contract/metric_contract_catalog/24",
      "classification": "unresolved_backend_metric",
      "estimand": null,
      "unknown_estimand_reason": "declared_in_sdgym_constant_but_absent_from_sdmetrics_0.29.0_source",
      "next_estimand_condition": "Select/pin actual runtime backend and verify class source; do not substitute LSTM or another method.",
      "input_roles": {
        "real_data": "Same data passed to synthesizer training in benchmark _score; not independently held-out by this runner.",
        "synthetic_data": "Single table sampled n_samples=len(real_data); multi table sample scale=1.0. This source does not establish independent evaluation population, membership labels, attacker known columns or sealed prediction/truth order.",
        "target_known_columns": "Distribution/diagnostic/DCR reports have no declared prediction target or attacker-known feature set. Metadata sdtypes/key/relationship restrict participating fields. Explicit ML efficacy takes target directly or metadata target, which overrides explicit target; uses remaining table fields as X. Zoo task schema/rights/sealing must be separately declared.",
        "scope": "Similarity, validity, resource cost and backend efficacy are distinct quantities. No equivalence to official competition utility, membership/attribute-inference success, clinical benefit or formal differential privacy is established.",
        "epsilon": "No formal DP epsilon/delta is produced. get_frequencies pseudo-count1e-6, BN zero likelihood floor1e-8 and numerical tolerances are metric arithmetic, not privacy budgets."
      },
      "unit_scale_direction": null,
      "normalization_and_support": null,
      "target_known_columns": "Explicit backend metric target/X only where catalog roles declare them; other fidelity/diagnostic/distance reports have no prediction target or attacker known set",
      "purpose": "Describe unresolved_backend_metric under exact backend roles; explicit efficacy is not automatically pure TSTR or a clinical task",
      "cost": {
        "measured": null,
        "status": "not_measured",
        "measurement_contract_pointer": "/sdgym_metric_contract/download_cache_cost_controls",
        "next_condition": "Choose actual backend/kwargs and row counts, retain errors/raw versus adjusted results, then measure explicit fit/sample/evaluation/total stages separately"
      },
      "version": {
        "SDGym": "0.15.1",
        "SDMetrics_static_reference": "0.29.0",
        "SDV_downloader_static_reference": "1.37.0",
        "runtime_resolution": "unresolved; dependency minimum is not a runtime lock"
      },
      "release_MIA": "not_established",
      "release_AIA": "not_established",
      "formal_guarantee": "not_established"
    },
    {
      "id": "SDGym.OperationalCosts",
      "catalog_pointer": "/sdgym_metric_contract/metric_contract_catalog/25",
      "classification": "operational_cost_or_adjusted_report_value",
      "estimand": "Train_Time elapsed wall seconds; Sample_Time seconds; Evaluate_Time sum report metric_time fields; Dataset_Size_MB get_size_of(data)/1e6; Synthesizer_Size_MB len(cloudpickle.dumps(fitted))/1e6; Peak_Memory_MB tracemalloc peak/1e6",
      "unknown_estimand_reason": null,
      "next_estimand_condition": null,
      "input_roles": {
        "real_data": "Same data passed to synthesizer training in benchmark _score; not independently held-out by this runner.",
        "synthetic_data": "Single table sampled n_samples=len(real_data); multi table sample scale=1.0. This source does not establish independent evaluation population, membership labels, attacker known columns or sealed prediction/truth order.",
        "target_known_columns": "Distribution/diagnostic/DCR reports have no declared prediction target or attacker-known feature set. Metadata sdtypes/key/relationship restrict participating fields. Explicit ML efficacy takes target directly or metadata target, which overrides explicit target; uses remaining table fields as X. Zoo task schema/rights/sealing must be separately declared.",
        "scope": "Similarity, validity, resource cost and backend efficacy are distinct quantities. No equivalence to official competition utility, membership/attribute-inference success, clinical benefit or formal differential privacy is established.",
        "epsilon": "No formal DP epsilon/delta is produced. get_frequencies pseudo-count1e-6, BN zero likelihood floor1e-8 and numerical tolerances are metric arithmetic, not privacy budgets."
      },
      "unit_scale_direction": "seconds / decimal MB",
      "normalization_and_support": "Job = dataset × synthesizer; MB is decimal1e6 bytes",
      "target_known_columns": "Explicit backend metric target/X only where catalog roles declare them; other fidelity/diagnostic/distance reports have no prediction target or attacker known set",
      "purpose": "Describe operational_cost_or_adjusted_report_value under exact backend roles; explicit efficacy is not automatically pure TSTR or a clinical task",
      "cost": {
        "measured": null,
        "status": "not_measured",
        "measurement_contract_pointer": "/sdgym_metric_contract/download_cache_cost_controls",
        "next_condition": "Choose actual backend/kwargs and row counts, retain errors/raw versus adjusted results, then measure explicit fit/sample/evaluation/total stages separately"
      },
      "version": {
        "SDGym": "0.15.1",
        "SDMetrics_static_reference": "0.29.0",
        "SDV_downloader_static_reference": "1.37.0",
        "runtime_resolution": "unresolved; dependency minimum is not a runtime lock"
      },
      "release_MIA": "not_established",
      "release_AIA": "not_established",
      "formal_guarantee": "not_established"
    },
    {
      "id": "SDGym.AdjustedCostsAndQuality",
      "catalog_pointer": "/sdgym_metric_contract/metric_contract_catalog/26",
      "classification": "operational_cost_or_adjusted_report_value",
      "estimand": "First same-dataset synthesizer name containing UniformSynthesizer is baseline. No error adjusted_time=base_fit+fit+sample; timeout=base_fit+timeout+base_sample; other error=base_fit+fit+sample+base_sample. adjusted_quality=baseline quality when any Error else original quality. Missing baseline times/quality ->None.",
      "unknown_estimand_reason": null,
      "next_estimand_condition": null,
      "input_roles": {
        "real_data": "Same data passed to synthesizer training in benchmark _score; not independently held-out by this runner.",
        "synthetic_data": "Single table sampled n_samples=len(real_data); multi table sample scale=1.0. This source does not establish independent evaluation population, membership labels, attacker known columns or sealed prediction/truth order.",
        "target_known_columns": "Distribution/diagnostic/DCR reports have no declared prediction target or attacker-known feature set. Metadata sdtypes/key/relationship restrict participating fields. Explicit ML efficacy takes target directly or metadata target, which overrides explicit target; uses remaining table fields as X. Zoo task schema/rights/sealing must be separately declared.",
        "scope": "Similarity, validity, resource cost and backend efficacy are distinct quantities. No equivalence to official competition utility, membership/attribute-inference success, clinical benefit or formal differential privacy is established.",
        "epsilon": "No formal DP epsilon/delta is produced. get_frequencies pseudo-count1e-6, BN zero likelihood floor1e-8 and numerical tolerances are metric arithmetic, not privacy budgets."
      },
      "unit_scale_direction": "seconds / quality score",
      "normalization_and_support": "No division, no utility effect estimate; dataset-specific baseline handling",
      "target_known_columns": "Explicit backend metric target/X only where catalog roles declare them; other fidelity/diagnostic/distance reports have no prediction target or attacker known set",
      "purpose": "Describe operational_cost_or_adjusted_report_value under exact backend roles; explicit efficacy is not automatically pure TSTR or a clinical task",
      "cost": {
        "measured": null,
        "status": "not_measured",
        "measurement_contract_pointer": "/sdgym_metric_contract/download_cache_cost_controls",
        "next_condition": "Choose actual backend/kwargs and row counts, retain errors/raw versus adjusted results, then measure explicit fit/sample/evaluation/total stages separately"
      },
      "version": {
        "SDGym": "0.15.1",
        "SDMetrics_static_reference": "0.29.0",
        "SDV_downloader_static_reference": "1.37.0",
        "runtime_resolution": "unresolved; dependency minimum is not a runtime lock"
      },
      "release_MIA": "not_established",
      "release_AIA": "not_established",
      "formal_guarantee": "not_established"
    }
  ],
  "publication_layout": {
    "logical_contract_name": "metrology_contracts.json",
    "canonical_repository_path": "manifests/pwscup2026/zoo_work_planning_20261018/metrology_contracts.json",
    "historical_candidate_path": "pwscup/shadow-zoo/docs/metrology_contracts.json",
    "reason": "Read-only metrology metadata is not an executable Zoo example. Existing release_audit rejects unapproved project JSON; S01 accepted repository-sidecar/portable-document precedent and parent instruction relocate the full unchanged historical catalog plus explicit successor metadata. No release_audit guard or allowlist changed.",
    "portable_document": "pwscup/shadow-zoo/docs/metrology.md",
    "embedded_json_fence_id": "v08-metrology-contract",
    "provenance_contract_alias": "The exact owned provenance append contract field is this logical basename, resolved by this explicit repository path and portable document, not a local executable file",
    "old_candidate_content_preserved": true,
    "old_method_audit_or_execution_transferred": false
  }
}
```
