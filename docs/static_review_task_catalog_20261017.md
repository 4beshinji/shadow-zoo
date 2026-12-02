# Zooの静的調査とレビューの依頼候補

2026年10月17日。独立したShadow Competition Zooの研究と開発に使う300件の依頼候補。30テーマに各10件を収録する。対象は表データの公開物に対するMIAとAIA、生成器、転移、utility、探索器、監査、実行基盤、独立配布である。大会の回答、採点、提出を扱う作業は含めない。

各項目は調査やレビューの依頼案であり、欠陥の認定や研究方針の採択ではない。研究catalogと方式は引き続き追加できる。

## 使い方

配布ZIP内の `prompts/C01.txt` などは依頼文と資料全文を一体化したファイルである。別のchatへ貼り付けるか、ファイルを添付して「この依頼を実行して」と伝える。元リポジトリへのアクセスを前提にしない。コード資料には元の行番号がある。

テーマ全体を扱う場合は `topic_requests/A.txt` と `sources/A.txt` のように同じ英字の2ファイルを渡す。X10には本候補一覧も含めた。リンク先の論文や未同梱のimport先は別途確認する資料であり、閲覧済みとは扱わない。

## 今日の着手例

A03、B01、C01、D01、E01、F01、G01、H03、I01、J02、K01、L01、M02、N01、O02、P02、Q04、R03、S01、T02、U02、V10、W06、X03、Y01、Z10、AA04、AB06、AC03、AD05。評価の妥当性、機構の発想、コード、研究基盤の使い勝手を異なる観点から扱える。以下の全件を個別の依頼として利用できる。

## 対象と資料の範囲

同梱資料は `pwscup/shadow-zoo/` 内のコード、テスト、文書、設定例である。パスにある `pwscup` は配置場所であり、研究対象はZooである。資料中の継承元や互換性に関する記述は実装来歴として保持する。

資料は現在の作業treeから採取し、未commit変更も含めてファイルごとのSHA256を記録した。過去の実験台帳や外側の大会向け研究計画を入力資料にしない。原データ、個票、query、個別予測、モデル、私有runtimeは同梱しない。設定例内の静的監査fixtureはそのまま含める。

同梱された基盤の機能とテストから、実データでの性能優越や一般化を既成事実として主張しない。研究案では確認する推定対象と必要な追加証拠を示す。

## 共通の依頼文

対象は独立した表データのプライバシー研究基盤 Shadow Competition Zoo です。方式・評価game・API・研究課題はZooのものとして検討してください。

今回は調査、静的コードレビュー、理論検討、計画案の作成です。学習や実験の実行、実装変更、外部公開は行いません。

資料に記載された実装・結果と、あなたの推論・仮説・将来案を区別してください。欠陥があると決めつけず、問題が見つからない場合も根拠を示してください。

コード指摘にはファイル、symbol、行、発火条件、誤動作の経路、影響を示してください。未同梱の依存や参照先を読んだことにせず、確定できない事項は必要な追加資料とともに示してください。

一次資料調査は原論文、著者の原実装、公式仕様を実際に確認し、題名、著者、年、版やcommit、URL、該当箇所を示してください。アクセスできない資料の内容を創作しないでください。

原著全体の再現、推定器adaptation、プロジェクト独自機構を区別してください。背景予測、個人の包含効果、所属推論、加工検出、形式的なプライバシー保証は別の主張です。

研究catalogは追加可能です。既存方式の性能を新機構の着手条件にせず、未評価案には不足情報と次の実行条件を示してください。実装failureと一設定の性能結果を区別してください。

共有query、同じsourceの再分割、seed反復を独立人口として数えないでください。開発・選択・校正・確認の役割と攻撃者の可視入力を明記してください。

将来のAgent harness、専用skill、コード自動改善、外部知識からの仮説生成は設計案として扱い、実装状態は同梱のコードとドキュメントから判断してください。

回答は日本語。主要結論、根拠付き分析、競合説明や反例、未解決点、次の具体的検証仕様の順で書いてください。発散タスクでは異なる機構の案を展開し、仮説、入力権限、予測、反証条件、原著監査の着手点を示してください。

## 分野別の依頼候補

### A 研究の主張と評価設計

依頼形式は静的レビュー。入力資料は次のとおり。

- [README.md](../README.md)
- [docs/generalization.md](generalization.md)
- [docs/cross_evaluation.md](cross_evaluation.md)

- **A01 一般化の射程**：既存評価から主張できる対象集団・生成器・攻撃gameを列挙し、主張ごとに外挿が始まる境界を示せ。

- **A02 包含ゲームの整合**：add/remove、replace-one、row、person、groupの包含定義を比較し、現在の結果を同一尺度で比較できる条件を整理せよ。

- **A03 予測と漏洩の識別**：属性予測精度、対象包含効果、所属推論、加工検出を区別する反例を作り、各研究質問に必要な対照を設計せよ。

- **A04 対照実験の不足**：背景のみ・独立公開物・同一人物の包含対応・identityの対照がそれぞれ排除できる説明と排除できない説明を一覧化せよ。

- **A05 開発と確認の開封履歴**：既知corpus、過去pilot、selection、confirmationの閲覧が研究判断へ入る経路を整理し、Zooで記録すべき開封履歴を定義せよ。

- **A06 一次比較の定義**：攻撃・生成器・コーパス・指標を横断する研究で、研究質問ごとの一次比較と探索的比較の契約案を作れ。

- **A07 失敗仮説の明文化**：主要な研究主張について、何が観測されたら支持が弱まるか、何が単なる実装失敗かを分けて定義せよ。

- **A08 公平な比較予算**：背景行数、query属性、生成件数、shadow学習、fit回数、CPU時間の違いが比較へ与える交絡を整理せよ。

- **A09 評価対象の変質**：重複除去・患者受診選択・欠損処理・希少層抽出が、推定したい集団をどう変えるか吟味せよ。

- **A10 競合する説明の図式化**：既存の良好なAUCについて、自己行一致、分布差、尺度差、包含情報という競合説明を因果図と識別条件にせよ。

### B 不確実性と標本設計

依頼形式は理論検討。入力資料は次のとおり。

- [docs/generalization.md](generalization.md)
- [src/shadow_zoo/generalization.py](../src/shadow_zoo/generalization.py)
- [docs/cross_evaluation.md](cross_evaluation.md)

- **B01 独立単位の棚卸し**：人口・corpus・release・query・人物・seedの依存構造を描き、各比較の有効な反復単位を定義せよ。

- **B02 対応差の区間推定**：同じqueryと公開物を共有する攻撃差に対して、paired bootstrap、階層bootstrap、置換の適用条件を比較せよ。

- **B03 AUCの集計意味**：release別AUC平均、queryをpoolしたAUC、corpus等重み平均が異なる結論を出す具体例を構成せよ。

- **B04 検出力と精度の設計**：効果量を仮定した検出力設計と、区間幅を指定する精度設計を比較し、仮定別の標本設計式を提示せよ。

- **B05 零FPの読み方**：FPが0件のときの片側区間と、低FPRを主張するために必要なnonmember分母を導出せよ。

- **B06 多重比較の構造**：多数の攻撃・公開処理・corpus・層別指標を報告する際の同時推論と探索的報告の設計を比較せよ。

- **B07 共通乱数の利点と限界**：同一ノイズ素材や生成seedを揃える対応実験で、分散低減と依存の扱いを数式で説明せよ。

- **B08 欠測セルの推定対象**：希少層不足、backend失敗、メモリ不足による欠測がmacro平均と比較対象をどう変えるか検討せよ。

- **B09 コーパス差と母集団差**：公開4コーパス内の再分割と新しい母集団への確認を区別し、ランダム効果モデルの仮定を吟味せよ。

- **B10 逐次閲覧による変化**：結果を見ながら試行や仮説を追加する研究で、開発系列と確認系列を維持する運用案を作れ。

### C 低FPR校正の重点レビュー

依頼形式は理論検討。入力資料は次のとおり。

- [src/shadow_zoo/runner.py](../src/shadow_zoo/runner.py)
- [src/shadow_zoo/generalization.py](../src/shadow_zoo/generalization.py)
- [docs/generalization.md](generalization.md)

- **C01 release間の閾値移送**：同じ攻撃で公開物ごとに校正FPRと確認FPRがずれる説明を、標本誤差、生成乱数、分布shiftへ分け、Zooの校正契約を吟味せよ。

- **C02 分位点と同点**：higher分位点とstrict-greaterの組合せが、有限標本・離散score・大量同点で達成するFPRを導出せよ。

- **C03 目標FPRの分解能**：校正nonmember数を変えたときの閾値の粒度と目標FPRの関係を導出し、必要人数をZooの設定で検証する仕様を作れ。

- **C04 条件付き校正**：release、生成器family、希少層ごとの条件付き校正と全体校正の違いを整理し、必要な可視情報を示せ。

- **C05 順位と絶対値の分離**：AUCが改善してFPRが悪化するscore分布の具体例を作り、現在の主張に必要な追加指標を提案せよ。

- **C06 保証付き閾値の候補**：順序統計、Neyman Pearson型校正、conformal型手順を一次資料調査の論点と仮定に分解せよ。

- **C07 背景のみの閾値適応**：確認labelを使わず可視backgroundやreleaseで閾値を適応する方式を考え、仮定破れの反例を示せ。

- **C08 希少群の校正精度**：希少群TPRとFPRの分母、事後的な群選択、全体と群別閾値のtradeoffを設計せよ。

- **C09 低FPR比較の報告票**：TP、FP、分母、閾値規則、区間、release数、校正権限を含む論文用報告テンプレートを作れ。

- **C10 校正失敗の識別計画**：score位置shift、分散shift、tail変化、前処理shift、同点率のどれかを区別する次の診断計画を作れ。

### D ベイズ探索の数式とコード

依頼形式はコード静的レビュー。入力資料は次のとおり。

- [src/shadow_zoo/bayesian_search.py](../src/shadow_zoo/bayesian_search.py)
- [tests/test_bayesian_search.py](../tests/test_bayesian_search.py)
- [docs/bayesian_search.md](bayesian_search.md)

- **D01 EI数式の独立導出**：最大化方向、平均中心化、改善余裕、標準偏差0の極限を導出し、proposeの実装と対応させよ。

- **D02 GPのnoise解釈**：固定noise floorが観測誤差と数値安定性のどちらを表すか調べ、seed平均目的への適合性を吟味せよ。

- **D03 探索座標の変換**：linearとlogの変換、単一値軸、極端な値、重複座標に対する検証経路を静的に追え。

- **D04 初期点と比較基準**：initial_indicesの先頭をbaselineにする設計が比較差へ与える影響と、宣言順依存を検討せよ。

- **D05 無効観測の扱い**：NaN、無限、欠測metric、片方のclass不足がGPのfitや選択へ流入する経路を調べよ。

- **D06 再開時の提案再現**：停止境界、既存観測、候補順、anchor検証から、再開で別候補を選ぶ可能性を静的に検討せよ。

- **D07 設定とsourceの結合**：未監査値、入力変更、依存版変更が探索途中に混ざる経路と拒否処理を追跡せよ。

- **D08 開発と確認の境界**：searchからselection、confirmationへ進む制御とtruthアクセスを追い、早期開封の反例を探せ。

- **D09 テストの盲点**：既存テストが共有する計算やfixtureを調べ、EIや監査の誤りを見逃す具体的な変異例を提案せよ。

- **D10 BO実装の責務**：候補生成、評価、最適化、監査、集計の境界を見直し、現APIのまま保てる分離案を作れ。

### E 探索方式を比較する研究設計

依頼形式は発散的計画。入力資料は次のとおり。

- [docs/bayesian_search.md](bayesian_search.md)
- [docs/cross_evaluation.md](cross_evaluation.md)
- [examples/bayesian_mia.json](../examples/bayesian_mia.json)

- **E01 BOの追加価値**：BO、ランダム、宣言順、空間充填、全評価を、同じ観測予算で比較する実験を設計せよ。

- **E02 初期設定への依存**：初期点が弱いと改善量が大きくなる問題を検討し、初期点の選定規則と複数開始の比較を設計せよ。

- **E03 探索費用の比較**：trial数、wall time、fit回数、生成物再利用、監査費用を含めた探索コストの比較契約を作れ。

- **E04 目的関数の代案**：AUROC、低FPRのTPR、FPR超過への制約、worst-group、utilityを探索目的にする案を展開せよ。

- **E05 異分散な目的値**：設定でseed分散や評価費用が変わる場合のsurrogateと反復配分の研究案を作れ。

- **E06 条件付き探索空間**：カテゴリ機構、条件付きparameter、無効な組合せを含む探索を、設定監査と接続する案を考えよ。

- **E07 複数corpus間の探索転移**：以前のcorpusで得た知識を初期点やpriorへ使うとき、情報予算と確認対象を定義せよ。

- **E08 多目的探索**：攻撃力、utility、計算費用を同時に扱い、Pareto集合の不確実性を評価する研究計画を作れ。

- **E09 候補集合の感度**：帯域候補の範囲、間隔、log変換を変えたとき、探索器の優位に見える差を識別する比較を設計せよ。

- **E10 探索の負結果の価値**：BOが改善しない、悪化する、不安定になる結果を想定し、区別できる仮説とZooが残すべきtraceを整理せよ。

### F 横断実行と状態遷移

依頼形式はコード静的レビュー。入力資料は次のとおり。

- [src/shadow_zoo/cross_evaluation.py](../src/shadow_zoo/cross_evaluation.py)
- [tests/test_cross_evaluation.py](../tests/test_cross_evaluation.py)
- [docs/cross_evaluation.md](cross_evaluation.md)

- **F01 全条件sealの保証**：全選択、全確認予測、確認採点の順序をstate machineとして再構成し、抜け道を検討せよ。

- **F02 同じ公開物の保証**：攻撃間のrelease hash照合が、値・順序・schema・生成条件のどこまで同一性を保証するか追え。

- **F03 query対応の保証**：query IDと予測配列の順序、role、episodeがずれた場合の検出経路を調べよ。

- **F04 部分失敗と再開**：一部taskの失敗、途中生成物、既存receiptが混在する場合の再開規則を静的に監査せよ。

- **F05 固定方式とBOの対称性**：fixedとbayesianでbaseline、確認予測、集計分母、監査の扱いが揃っているか確認せよ。

- **F06 タスクIDと参照解決**：重複ID、path、相対artifact参照、別taskへの参照が誤集計を起こす条件を調べよ。

- **F07 目的方向とmacro集計**：maximizeや符号、初期値との差、corpus重みが全経路で整合するか追え。

- **F08 監査票の供給境界**：campaign builderとrunnerの責務を調べ、計画作成が監査の自動承認になる経路がないか検討せよ。

- **F09 並列実行の順序依存**：task順、worker完了順、再開順が科学的artifactや集計値へ影響する可能性を調べよ。

- **F10 状態遷移テスト案**：壊れたseal、古いsource、混在config、遅延taskを使って意味のある回帰検査案を作れ。

### G 原著と実装を結ぶ監査

依頼形式は監査設計。入力資料は次のとおり。

- [src/shadow_zoo/method_audit.py](../src/shadow_zoo/method_audit.py)
- [tests/test_method_audit.py](../tests/test_method_audit.py)
- [docs/methods.md](methods.md)
- [docs/external_settings.md](external_settings.md)

- **G01 監査契約の抜け**：parameter、schema、role、source closure、backend、依存版が契約hashへ入る経路を整理せよ。

- **G02 再現と適応の区別**：原著再現、推定器adaptation、プロジェクト独自機構の区分を実例で定義し、誤表記の判定規則を作れ。

- **G03 一次資料票の仕様**：論文版、原実装commit、確認symbol、数式、前処理、fit/predict、scale、ties、fallbackを記録する票を設計せよ。

- **G04 共有計算の設定監査**：同じ関数を使う異なるparameterやschemaの監査を共有できる範囲と、各設定で必要な記録を示せ。

- **G05 source変更の失効**：推移依存やbackendのbytes変更が監査を失効させるべき条件を整理し、現在の検査と比較せよ。

- **G06 動的監査の着手条件**：静的レビューで未解決となる数値、backend、lifecycle、interfaceの具体例と動的確認項目を作れ。

- **G07 循環した正しさの証明**：実装と同じhelperを使うoracleやsnapshot比較が数式誤りを見逃す例を示し、独立検証を設計せよ。

- **G08 fallbackの意味変化**：数値fallbackと別アルゴリズムへの置換の境界を定義し、結果のscaleと研究主張への影響を検討せよ。

- **G09 監査の信頼境界**：hash一致、監査者の判断、論文への忠実性、科学的有効性をそれぞれ分けた保証表を作れ。

- **G10 監査記録の改善案**：方式追加者とreviewerが誤解しない監査例、要修理例、未確認例と再レビュー条件を作れ。

### H Zoo独立性と所有境界

依頼形式はコード静的レビュー。入力資料は次のとおり。

- [src/shadow_zoo/methods/api.py](../src/shadow_zoo/methods/api.py)
- [src/shadow_zoo/methods/backends.py](../src/shadow_zoo/methods/backends.py)
- [docs/methods.md](methods.md)
- [docs/extending.md](extending.md)

- **H01 独立packageの成立条件**：親repository、作業directory、editable install、cacheへの暗黙依存を分類し、Zoo単独のwheelで確認すべき条件を整理せよ。

- **H02 計算本体の所有判定**：Zoo本体のkernel、schema binding、外部backend、互換facadeの責務を定義し、独立したlibraryとしての境界違反を検討せよ。

- **H03 backendの動的scope**：ContextVarとgeneratorのyield、例外、入れ子呼出し、並行taskでbackendが漏れる可能性を調べよ。

- **H04 臨床role対応の妥当性**：全単射な列名対応だけでは保証できない単位・censor・domain意味を整理し、追加契約を提案せよ。

- **H05 保存モデルの互換契約**：class名、module名、依存版、モデルschemaが変わる場合の互換性を静的に検討し、Zooの保存・移行方針を提案せよ。

- **H06 省略時の挙動**：backendやtrained artifactがない場合の停止、依存遅延読込、fallbackの契約を点検せよ。

- **H07 APIの最小可視入力**：任意配列kernelとclinical profileの引数を比較し、過剰な情報を要求する箇所を探せ。

- **H08 設定と方式の区別**：stable method ID、設定hash、seed、出力ラベル、run IDを混同するAPI例を探し、修正方針を示せ。

- **H09 domain固有規則の明示**：clinical profileに固有の単位、時刻、列roleを汎用配列kernelへ混ぜる誤用を整理し、型・API・例の改善案を作れ。

- **H10 配布確認の反例設計**：editable install、残留PYTHONPATH、既存cacheが独立性確認を誤って通す状況を設計せよ。

### I 表データと前処理の契約

依頼形式はコード静的レビュー。入力資料は次のとおり。

- [src/shadow_zoo/csv_reading.py](../src/shadow_zoo/csv_reading.py)
- [src/shadow_zoo/input_contracts.py](../src/shadow_zoo/input_contracts.py)
- [src/shadow_zoo/preprocessing.py](../src/shadow_zoo/preprocessing.py)
- [tests/test_input_contracts.py](../tests/test_input_contracts.py)

- **I01 NA解釈の静的監査**：None、N、unknown、疑問符、空文字がreaderからencodingまでどう扱われるか追跡せよ。

- **I02 背景のみのfit**：scale、カテゴリ辞書、欠損処理がbackground以外を参照する経路を調べ、fit/predict境界を示せ。

- **I03 定数列と極端な値**：全欠損、定数、極小分散、巨大値が距離や密度へ与える影響と現在の処理を調べよ。

- **I04 未知カテゴリの意味**：未知binやone-hotがmembership signalを作る条件と、正当な可視情報との差を吟味せよ。

- **I05 列順とdtypeの変化**：CSV再保存、文字列数値、整数から浮動小数、列並べ替えでcontractやscoreが変わる経路を調べよ。

- **I06 ID列の混入**：行ID、患者ID、調査weight、targetを特徴に使う経路を分類し、意図したgameごとの扱いを設計せよ。

- **I07 正規化前後の重複**：丸め、欠損符号統合、カテゴリ変換による重複と、分割前後の除去順序の影響を検討せよ。

- **I08 schema検証の完全性**：余分な列、不足列、重複列名、文字encoding、非有限値に対する検証漏れを探せ。

- **I09 疎表現と距離**：one-hot次元とカテゴリ数がユークリッド距離やKDEを支配する条件を数式と反例で示せ。

- **I10 前処理の監査記録**：学習role、学習統計、schema、出力次元、未知値規則をどこへ保存すべきか設計せよ。

### J 密度比と局所影響の検討

依頼形式は数式とコード照合。入力資料は次のとおり。

- [src/shadow_zoo/methods/mia/density_ratio/gaussian.py](../src/shadow_zoo/methods/mia/density_ratio/gaussian.py)
- [src/shadow_zoo/methods/mia/density_ratio/covariance.py](../src/shadow_zoo/methods/mia/density_ratio/covariance.py)
- [src/shadow_zoo/methods/mia/local_influence/kde.py](../src/shadow_zoo/methods/mia/local_influence/kde.py)
- [src/shadow_zoo/tabular.py](../src/shadow_zoo/tabular.py)

- **J01 密度比scoreの定義**：KDE比、対数比、差、query相対rankの違いと単調変換の成立条件を整理し、各実装へ対応させよ。

- **J02 局所影響の導出**：add-one前後で共通帯域を使う局所影響の式を導出し、原著との差を検討する論点を作れ。

- **J03 背景分母の役割**：密度比分母が母集団、非member、backgroundを表すときの仮定と、background overlapの反例を示せ。

- **J04 共分散の特異性**：低標本高次元、定数列、強相関におけるKDE共分散の退化とfallbackの意味を調べよ。

- **J05 数値安定性とtail**：logsumexp、density floor、underflow、clipがtail順位と校正へ与える影響を検討せよ。

- **J06 帯域と包含信号**：小帯域での自己行一致と大帯域での分布差を区別し、帯域依存の理論的な仮説を作れ。

- **J07 近傍数kの解釈**：局所影響のkが密度推定と対象追加にどう関わるか追い、k変更の効果を説明する反例を作れ。

- **J08 離散混合データの密度**：連続KDEをone-hotへ適用する際の測度・距離・ゼロ密度の問題を整理し、適応案を考えよ。

- **J09 モデル学習と推論の役割**：固定推定器とtrained density modelを同じ原著名で扱う危険を整理し、比較契約を提案せよ。

- **J10 数式の独立oracle**：Zooの実装helperに依存しない微小fixtureの期待値、極限、対称性を使った密度比と局所影響の検証仕様を作れ。

### K 新しいMIA機構の発想

依頼形式は発散的計画。入力資料は次のとおり。

- [docs/methods.md](methods.md)
- [src/shadow_zoo/tabular.py](../src/shadow_zoo/tabular.py)
- [docs/generalization.md](generalization.md)

- **K01 局所分布の対比**：query周辺のreleaseとbackgroundの密度・近傍・方向差から、既存scoreと異なる機構を提案せよ。

- **K02 多尺度の所属信号**：帯域や近傍数にまたがる安定性・変化率を使う攻撃を考え、過学習を避ける学習契約を示せ。

- **K03 加工痕跡からの所属推論**：丸め格子、ノイズ方向、donor構造を所属推論へ使う案と、加工検出に留まる反例を考えよ。

- **K04 混合型の幾何**：数値・カテゴリ・欠損の情報を個別に扱う距離やkernelを発想し、可視入力と尺度選定を示せ。

- **K05 生成器非依存の攻撃**：生成器familyを知らずに使うscoreと、family推定を別段階にする方式を比較設計せよ。

- **K06 複数releaseの情報**：同じfitからの再sampling、独立refit、部分重複sourceで所属信号を結合する機構を考えよ。

- **K07 group所属の攻撃**：人物の複数行、世帯、施設を単位とするscore集約を発想し、行数自体のsignalと分けよ。

- **K08 希少性への適応**：可視backgroundから定義した希少性を利用する攻撃を考え、群別校正と評価人数を指定せよ。

- **K09 学習されたscoreの代案**：density-ratio estimation、判別学習、表現学習による攻撃を提案し、shadow labelの権限を定めよ。

- **K10 攻撃失敗の説明モデル**：信号なし、尺度不整合、校正shift、query選抜の影響を区別する診断器の研究案を作れ。

### L AIAの背景情報と包含効果

依頼形式は理論と計画レビュー。入力資料は次のとおり。

- [src/shadow_zoo/release_study.py](../src/shadow_zoo/release_study.py)
- [tests/test_release_study.py](../tests/test_release_study.py)
- [docs/generalization.md](generalization.md)

- **L01 包含効果の推定対象**：同一人物のhit差と誤差差が何を推定するか、donor選択と干渉の仮定を明記して定式化せよ。

- **L02 背景予測力の位置付け**：background-onlyの高精度がプライバシー研究で持つ意味と、releaseの寄与と区別する評価を設計せよ。

- **L03 公開物の追加効果**：背景のみ、本人なし公開物、本人あり公開物の比較を用い、各差の解釈と非加法性を検討せよ。

- **L04 donor置換の交絡**：希少性・発症型・性・年齢のmatchingが効果の推定対象と分散へ与える影響を吟味せよ。

- **L05 所属gateと属性推定**：MIA的gateでAIA得点が上がる場合に、属性値の復元能力と所属選別の寄与を区別せよ。

- **L06 カテゴリAIAの拡張**：多数決、kNN、確率出力、class imbalance、構造的非該当を含むAIA比較を設計せよ。

- **L07 数値AIAの目的関数**：MAE、窓命中、分位点、proper scoringの違いを整理し、回答方策への影響を反例で示せ。

- **L08 複数sourceのAIA**：source数、unique情報量、fit回数、背景重複を統制して複数公開物を使う攻撃案を考えよ。

- **L09 可視queryと秘密の境界**：既知属性の組合せを変えたAIAで、情報追加と攻撃器改善を区別する実験を作れ。

- **L10 AIA探索器への接続**：target、known列、背景基準、目的方向、包含対応をBOへ接続する設計案と監査項目を作れ。

### M group単位の所属と属性評価

依頼形式はコードと評価契約レビュー。入力資料は次のとおり。

- [src/shadow_zoo/groups.py](../src/shadow_zoo/groups.py)
- [src/shadow_zoo/contracts.py](../src/shadow_zoo/contracts.py)
- [tests/test_groups.py](../tests/test_groups.py)
- [docs/extending.md](extending.md)

- **M01 groupの三つの単位**：split_unit、membership_unit、score_aggregation_unitを分け、人物・世帯・施設ごとの意味と必要なschemaを整理せよ。

- **M02 可変行数の所属推論**：groupごとの行数が違うとき、max・mean・sumによるscore集約が所属と行数のsignalをどう混ぜるか反例を作れ。

- **M03 groupの分割境界**：同じ人物や世帯がsource roleを横断する経路を静的に追い、ID欠損・衝突・別名による検出限界を示せ。

- **M04 group属性の整合**：同一group内でtargetが一致しない場合に、人物AIAと行AIAをどう定義するか、現在の検証と比較せよ。

- **M05 希少groupの規則**：any・all等のgroup rare判定と行数の関係を検討し、希少群比較の推定対象と支持人数を定義せよ。

- **M06 group単位の校正**：行scoreからgroup scoreを作る順序と閾値校正の単位を照合し、FPRの分母を取り違える反例を作れ。

- **M07 複数行queryの可視性**：group IDや行の対応が攻撃者に見える条件と見えない条件で、Zooが提供すべきgameを分けよ。

- **M08 groupの包含対応**：人物の全行を含む公開物と除く公開物を対応させるAIA研究案を作り、単一行置換との差を示せ。

- **M09 cluster区間の仕様**：人物・世帯・施設が入れ子の場合の区間推定とbootstrap単位を、設定可能な契約として提案せよ。

- **M10 group評価の反例集**：同じ行集合でもgroup割当を変えると結論が変わる例を作り、Zooの意味のある回帰検査を設計せよ。

### N ノイズ処理と非単調性の研究

依頼形式は機構レビュー。入力資料は次のとおり。

- [src/shadow_zoo/tabular.py](../src/shadow_zoo/tabular.py)
- [src/shadow_zoo/learning.py](../src/shadow_zoo/learning.py)
- [docs/generalization.md](generalization.md)

- **N01 非単調性の機構**：ノイズ増加で攻撃性能が上がる説明を、尺度、最近傍切替、密度、校正、選抜へ分けて考えよ。

- **N02 MIAからAIAへの外挿**：MIAで非単調性が観測されたと仮定したとき、AIAへ同じ機構を外挿できる条件と、別に確認すべき条件を示せ。

- **N03 最近傍切替の理論**：ノイズ強度を連続に変えたときの最近傍境界と回答の不連続性を簡単な例で導出せよ。

- **N04 共有素材の実験**：同じノイズ素材を拡大する設計と独立ノイズを引く設計で、推定する効果がどう違うか整理せよ。

- **N05 rank変換の意味**：rank変換前後の尺度、同点、背景依存がGaussianノイズとの比較へ与える影響を検討し、Zooへ追加する場合の契約を作れ。

- **N06 自己行保持と復元**：希少行保持、clip、復元、丸めが非単調性の説明へ与える寄与を介入案にせよ。

- **N07 事後発火帯の扱い**：細密化や最高帯域を事後選択する診断と、実行可能な選択器の性能評価を分けて設計せよ。

- **N08 人物単位の感度**：平均値が隠す人物の入替・命中窓の境界通過を報告する統計量と図を提案せよ。

- **N09 反例からの理論化**：非単調性が出る玩具分布と出ない玩具分布を構成し、必要条件と十分条件の候補を整理せよ。

- **N10 非単調性の研究構想**：ノイズ強度と攻撃力の非単調性について、Zooで実施できる理論・control・確認実験の研究構想を展開せよ。

### O 公開処理と生成器の研究拡張

依頼形式は発散的計画。入力資料は次のとおり。

- [src/shadow_zoo/learning.py](../src/shadow_zoo/learning.py)
- [src/shadow_zoo/tabular.py](../src/shadow_zoo/tabular.py)
- [docs/generalization.md](generalization.md)

- **O01 controlと学習生成器**：identityやbootstrap controlとtrained synthesizerを比較する際、fit・sample・情報予算の契約を設計せよ。

- **O02 donor由来の漏洩**：数値copulaとカテゴリdonorの組合せが保持する情報を分解し、追加対照を考えよ。

- **O03 列シャッフルの機構**：カテゴリ列をシャッフルして数値の行情報を保持するcontrolに対し、各攻撃が成功・失敗する条件を仮説として整理せよ。

- **O04 生成件数と学習人数**：公開行数と学習行数を独立に変え、sampling効果と学習記憶を分ける評価を設計せよ。

- **O05 fitとsampleの乱数**：独立refitと同じfitの再samplingで分散成分を分け、必要なseed契約を示せ。

- **O06 学習生成器の追加調査**：表データ生成器の追加候補について、原論文・原実装・学習入力・依存・出力制約を調査する票を作れ。

- **O07 制約付き合成**：臨床整合、カテゴリ依存、時刻順序を保つ生成器案を発散し、utilityと漏洩の両方の仮説を示せ。

- **O08 希少群の生成品質**：希少群のcoverage、memorization、欠落、utilityを同時に測る評価案を作れ。

- **O09 分布保存と個票保存**：周辺分布、相関、局所密度、自己行一致の保持を別軸で動かすcontrol群を考えよ。

- **O10 生成器lifecycle監査**：trained state、schema、学習入力hash、fit seed、sample seed、再開を監査する契約を設計せよ。

### P DPと経験的プライバシー評価

依頼形式は一次資料調査。入力資料は次のとおり。

- [README.md](../README.md)
- [docs/generalization.md](generalization.md)
- [docs/methods.md](methods.md)

- **P01 DP保証と攻撃評価**：DPの隣接関係・privacy unitと経験的MIAを結ぶための仮定を一次資料で整理せよ。

- **P02 攻撃からの下界**：経験的な攻撃成功からprivacy parameterの下界を述べる際の検定、区間、適応条件を調査せよ。

- **P03 学習とsamplingの会計**：一度のDP fitから複数公開物を出す場合と再fitを繰り返す場合の会計を一次資料で比較せよ。

- **P04 前処理の保証**：データ依存のscale、カテゴリ辞書、clip閾値、希少群選択が保証へ入る条件を調査せよ。

- **P05 人物単位DP**：複数行を持つ人物や世帯に対するDPとrow-level評価の対応と不対応を整理せよ。

- **P06 非DP controlの表記**：jitter、rounding、bootstrapにDP保証を付けず、経験的結果を正確に説明する論文表記案を作れ。

- **P07 DP生成器の接続調査**：追加候補の原実装から、privacy accountant、乱数、隣接関係、依存、監査項目を確認せよ。

- **P08 utilityを揃えた比較**：epsilonが異なる生成器をutility条件付きで比較する研究案と、保証の比較限界を示せ。

- **P09 反復監査の適応性**：同じ秘密データへ繰り返し攻撃やparameter探索を行う場合、保証と経験的推論を区別して調査せよ。

- **P10 攻撃失敗の解釈**：攻撃がchance水準でも安全性を結論できない理由を、検出力と攻撃surfaceの具体例で説明せよ。

### Q データセットの品質と外的妥当性

依頼形式は資料調査と計画。入力資料は次のとおり。

- [src/shadow_zoo/datasets.py](../src/shadow_zoo/datasets.py)
- [tests/test_attribute_datasets.py](../tests/test_attribute_datasets.py)
- [docs/extending.md](extending.md)

- **Q01 CSV readerの型契約**：CSV列型、NA値、encoding、重複列名、target型をdataset schemaへ結び付ける経路を静的に点検せよ。

- **Q02 Adult loaderの意味**：Adultの公式分割、正規化、カテゴリ、重複とIDをloaderがどう扱うか確認し、利用者が誤解しやすい点を示せ。

- **Q03 synthetic worldの多様性**：合成worldが変える母集団lawとseed反復を区別し、依存・欠損・希少性を追加する研究案を考えよ。

- **Q04 複数sourceの整合**：train、test、backgroundを別CSVから読むloaderで、schema、ID、重複、属性意味の整合検証を追え。

- **Q05 Heart Failureのtask定義**：臨床データloaderのtarget、既知列、時刻、event、予測時点を点検し、AIAと下流予測のgameを区別せよ。

- **Q06 新しい外部corpus**：Zooの一般CSVとgroup・clinical契約へ接続するデータ候補を、一次配布元、schema、利用条件、想定taskから調査せよ。

- **Q07 重複除去の推定対象**：正規化後の重複除去が分割、背景、所属gameをどう変えるか、datasetsの実装と反例で検討せよ。

- **Q08 取得版と変換の来歴**：原配布版、取得時点、hash、変換、利用条件を利用者指定datasetへ結び付けるmetadata仕様を作れ。

- **Q09 group IDなしの評価**：人物・世帯・施設のIDがないCSVで、row-level評価から言える範囲と利用者へ求める宣言を整理せよ。

- **Q10 規模拡張の評価設計**：Zooのdataset人数・次元・カテゴリ数・group行数を動かし、統計精度と実行費用を別々に評価する計画を作れ。

### R Shadowと未知条件への転移

依頼形式は計画妥当性レビュー。入力資料は次のとおり。

- [src/shadow_zoo/generalization.py](../src/shadow_zoo/generalization.py)
- [src/shadow_zoo/learning.py](../src/shadow_zoo/learning.py)
- [docs/generalization.md](generalization.md)

- **R01 未知familyの定義**：生成器family、実装、parameter、学習人数、母集団のどれを未知にするか分け、転移軸を定義せよ。

- **R02 Shadow worldの多様性**：母集団law、相関、欠損、希少性、生成器を変えるworld設計と、その多様性の測定を考えよ。

- **R03 公開情報の追加価値**：公開情報を使うShadow学習を将来追加する案について、情報なしとの公平な比較、取得時点、可視性、確認条件を設計せよ。

- **R04 情報取得と攻撃入力**：研究仮説に使う論文知識、対象公開情報、攻撃queryの権限を分けた可視性表を作れ。

- **R05 routerの学習と確認**：selectorやrouterの学習labelと対象familyの確認truthが混ざる経路を列挙し、分割契約を作れ。

- **R06 事後oracleとの差**：oracle最大値、開発で選んだ方式、固定方式、直接攻撃の比較が意味するものを整理せよ。

- **R07 転移失敗の識別**：母集団shift、生成器shift、前処理shift、閾値shiftを分ける段階的な診断案を作れ。

- **R08 少量の対象適応**：可視backgroundだけで対象へ適応する案と、対象labelを必要とする案を区別して設計せよ。

- **R09 Shadow数と情報量**：world数、生成物数、unique学習行数、fit回数を揃える比較条件を整理せよ。

- **R10 転移主張への反証**：既知corpusや同一法の新drawで良い結果が出ても未知worldへの転移を示さない反例を作れ。

### S Utilityと防御の評価

依頼形式は発散的計画。入力資料は次のとおり。

- [src/shadow_zoo/release_study.py](../src/shadow_zoo/release_study.py)
- [docs/generalization.md](generalization.md)
- [README.md](../README.md)

- **S01 utilityの定義拡張**：現在の同じ属性予測以外に、分類、回帰、依存構造、分布、臨床用途のutilityを分けて提案せよ。

- **S02 privacy utilityの推定対象**：同じ公開物に対する攻撃比較と、生成器のprivacy utility比較で固定すべきものを整理せよ。

- **S03 下流taskの分割**：合成データで学習し独立実データで評価する場合のtrain、validation、testとtarget漏れを設計せよ。

- **S04 utilityを揃える方法**：utilityを条件に公開処理を比較する方法と、事後選択・不確実性が生む問題を検討せよ。

- **S05 希少群の損失**：平均utilityの維持と希少群の悪化を同時に示す指標と可視化を設計せよ。

- **S06 防御側の目的関数**：攻撃器の失敗を防御改善と誤認しないminimax、複数攻撃、外部確認の研究案を作れ。

- **S07 防御と背景依存**：背景の予測力が高い秘密に対し、公開物の追加情報を減らす目標の意味と限界を検討せよ。

- **S08 再識別以外のリスク**：所属、属性、singling out、linkabilityを同じ防御上で比べる際のgameの違いを整理せよ。

- **S09 複数公開の防御評価**：再sampling、再fit、継続公開のutilityと累積リスクを比較する設計を作れ。

- **S10 防御の負結果の論文化**：utilityを保っても攻撃が強い、攻撃が弱くてもutilityが失われる条件を研究質問へ整理せよ。

### T 再現性と評価者の信頼境界

依頼形式はコード静的レビュー。入力資料は次のとおり。

- [src/shadow_zoo/artifacts.py](../src/shadow_zoo/artifacts.py)
- [src/shadow_zoo/isolation.py](../src/shadow_zoo/isolation.py)
- [src/shadow_zoo/execution.py](../src/shadow_zoo/execution.py)
- [docs/publication.md](publication.md)

- **T01 hashが証明する範囲**：bytes同一性、作成者、独立性、完全性、正しさを分け、anchorの保持者ごとの保証を整理せよ。

- **T02 truthの到達経路**：通常process、worker、filesystem、環境変数、log、cacheから攻撃器へtruthが届く経路を検討せよ。

- **T03 隔離実行の限界**：bubblewrapのfilesystem、network、PID境界と、親runnerやloaderを信頼する範囲を整理せよ。

- **T04 source snapshotの閉包**：動的import、外部backend、依存wheel、設定、非Python資産が再現に必要となる条件を点検せよ。

- **T05 receipt再利用の安全性**：途中artifactやsource変更を古いreceiptで再利用する経路を追い、検証の十分性を吟味せよ。

- **T06 seedの分離**：partition、fit、sample、processing、query、optimizer seedの役割と、設定ラベル依存の混入を整理せよ。

- **T07 資源schedulerの静的監査**：RSS pilot、safety factor、可用メモリ監視、thread数、入れ子並列の検証経路を調べよ。

- **T08 科学的結果と実行状態**：wall time、worker数、再開時刻と、設定・予測・集計のimmutable性を両立する記録案を作れ。

- **T09 公開物の監査範囲**：release-auditが検出できるartifact、秘密、親repo依存と、検出できない条件を整理せよ。

- **T10 再現性の受入仕様**：コピーproject、wheel、親repositoryなしのimport、凍結sourceからの再開で、それぞれ検証する契約を具体化せよ。

### U 自動改善ループの将来設計

依頼形式は構想レビュー。入力資料は次のとおり。

- [README.md](../README.md)
- [docs/bayesian_search.md](bayesian_search.md)
- [docs/cross_evaluation.md](cross_evaluation.md)
- [src/shadow_zoo/contextual.py](../src/shadow_zoo/contextual.py)

- **U01 改善ループの状態モデル**：仮説、実装変更、source review、実験、解析、次仮説をつなぐ将来state machineを設計せよ。

- **U02 Agentと評価者の分離**：任意コードを書けるAgentが確認truthやmetricへ適応できる経路を整理し、harnessの境界案を作れ。

- **U03 変更案の比較単位**：特徴量、目的関数、アルゴリズム、構成変更を区別し、変更ごとの監査と証拠を設計せよ。

- **U04 研究メモリの更新**：成功、失敗、未評価、仮説撤回、実装failureを混同しない知識記録のschema案を作れ。

- **U05 開封履歴と新確認**：loopが確認結果を読んだ後に変更する場合、次の未開封episodeを割り当てる設計を示せ。

- **U06 攻防の交互更新**：攻撃と防御が互いの固定相手へ過適応する問題を、league、保留相手、転移確認で検討せよ。

- **U07 外部知識からの仮説**：論文、ニュース、背景知識を仮説へ変換するとき、出典・時点・可視入力を保つ将来工程を考えよ。

- **U08 専用skillの要件**：将来skillに必要な入力、出力、失敗処理、監査、再開、ユーザー判断の項目を設計せよ。

- **U09 loop自身の評価**：自動化が研究の発見率、再現性、費用、誤主張へ与える影響を比較する研究計画を作れ。

- **U10 暴走と形骸化の検出**：scoreの取り違え、評価器への適応、同一案の反復、監査の自己承認を検出する設計を考えよ。

### V 関連研究の一次資料調査

依頼形式は一次資料調査。入力資料は次のとおり。

- [README.md](../README.md)
- [docs/methods.md](methods.md)
- [docs/generalization.md](generalization.md)

- **V01 release MIAの系譜**：公開合成表データへのMIAを、脅威モデル、背景情報、生成器知識、低FPR評価で比較する文献表を作れ。

- **V02 DOMIASの照合**：原論文と原実装を確認し、密度モデル、標準化、分母、学習入力と現在のadaptationの差を表にせよ。

- **V03 Gen LRAの照合**：原論文の局所影響の定義、近傍、密度、追加操作、学習pipelineを確認し、接続との差を整理せよ。

- **V04 AIA評価の系譜**：合成データの属性推論を、背景予測力、control、対象包含、打切りの扱いから整理せよ。

- **V05 Anonymeterとの対比**：原論文と原実装からsingling out、linkability、inferenceのgameとcontrolを調べ、Zooとの対応を作れ。

- **V06 TAPASとの対比**：原論文と原実装からthreat model、shadow学習、attack feature、報告指標を調べ、移植可能性を整理せよ。

- **V07 低FPR MIAの文献**：model MIAとrelease MIAを区別し、校正、tail、分母、区間の知見を一次資料から整理せよ。

- **V08 合成データの監査基盤**：SDNist、SDGym等の公式資料と論文から、utility、privacy、provenanceの役割を比較せよ。

- **V09 Agentic実験の先行研究**：自動仮説生成・コード変更・BO・確認評価を含む研究を調べ、評価者への適応を扱う設計を比較せよ。

- **V10 新規性の差分表**：現在の研究機構を先行研究の具体的な式・実験・監査機能へ対応させ、未確認点を含む差分表を作れ。

### W Zooの論文化と基盤評価

依頼形式は原稿構想。入力資料は次のとおり。

- [README.md](../README.md)
- [docs/generalization.md](generalization.md)
- [docs/cross_evaluation.md](cross_evaluation.md)
- [docs/publication.md](publication.md)

- **W01 Zoo論文の中心主張案**：再現基盤、原著監査、包含AIA、転移評価、探索器という異なる軸から、Zooの論文構成案と必要な証拠を展開せよ。

- **W02 査読者の強い反論**：脅威モデル、独立性、原著忠実性、baseline、統計、費用について、具体的な反論と必要な証拠を列挙せよ。

- **W03 主張と実装の対応**：Zooの候補主張を実装機能、テスト、経験的性能評価、未実施の研究へ対応させ、必要な証拠を分けよ。

- **W04 機構を示す図**：平均AUC表に加えて、近傍切替、score分布、校正shift、包含効果を説明する図の設計を作れ。

- **W05 結果表の設計**：macro平均、条件別差、低FPR、seed、分母、費用、負結果を読みやすく示す表を設計せよ。

- **W06 基盤の有用性を測る**：基盤を実装した事実に加え、誤り検出、再現成功、追加方法の接続費用、研究判断への効果を評価する計画を作れ。

- **W07 主張を弱める証拠**：基盤の保証不足、攻撃の負結果、校正不安定、転移失敗を想定し、論文主張と適用範囲へ反映する構成を考えよ。

- **W08 再現artifactの計画**：コード、設定、監査票、データ取得手順、hash、aggregateの公開単位と私有artifactの境界を整理せよ。

- **W09 別の論文への展開**：同じ資産から生まれる方法論、実証、基盤の研究案を考え、証拠の重複と各貢献を整理せよ。

- **W10 英文要旨と主張の校正**：異なる中心主張のabstract案を作り、未実施の評価を既成事実にしない表現へ整えよ。

### X 前提を崩す発想と意思決定

依頼形式は発散的計画。入力資料は次のとおり。

- [README.md](../README.md)
- [docs/generalization.md](generalization.md)
- [docs/external_settings.md](external_settings.md)

- **X01 現計画の前提反転**：背景が代表的でない、生成器が未知、queryが選抜済み等の前提を反転し、新しい研究質問を発想せよ。

- **X02 同じ観測の別解釈**：Zooで観測する攻撃性能差を説明する競合理論を作り、予測が食い違う観測と必要な追加記録を示せ。

- **X03 意外な接続**：two sample testing、domain adaptation、causal inference、robust statisticsとの接点を具体的な式や実験へ落とせ。

- **X04 価値のある負結果**：安全性の証明にせず、攻撃が失敗する条件や評価法の破綻を研究成果へする構想を展開せよ。

- **X05 研究ポートフォリオ**：理論、静的監査、実証、データ拡張、基盤を並行に進める作業案と相互依存を可視化せよ。

- **X06 次の観測の情報価値**：研究仮説の間で予測が異なる観測を挙げ、各観測がどの判断を更新するか整理せよ。

- **X07 玩具問題からの発見**：解析可能な一次元・離散・混合分布で、包含、属性、校正、jitterを研究する課題を発想せよ。

- **X08 一般性の反例集**：一つのcorpusや方式で成功した主張が破れる反例を体系化し、評価catalogの追加案を作れ。

- **X09 Zooの長期研究構想**：Zooを基盤に半年程度で進める理論、攻撃、防御、監査、基盤評価の研究を複数構想し、問いと成果物を示せ。

- **X10 全候補の二次レビュー**：このタスク一覧を別途入力として、重複、抜けた研究軸、曖昧な完了条件を点検し追加候補を作れ。

### Y CLIと設定の使いやすさ

依頼形式はコード静的レビュー。入力資料は次のとおり。

- [src/shadow_zoo/__main__.py](../src/shadow_zoo/__main__.py)
- [docs/extending.md](extending.md)
- [README.md](../README.md)

- **Y01 command間の一貫性**：run、matrix、generalize、release-study、bayes-search、cross-evaluateのoption・停止段階・再開の意味を比較せよ。

- **Y02 誤った設定の診断**：未知key、型違い、不足parameter、無効pathで、利用者が原因と修正方法を理解できるか検討せよ。

- **Y03 設定schemaの版管理**：各workflowのschema_versionと互換性を整理し、設定を移行する際の仕様案を作れ。

- **Y04 生成と攻撃の選び方**：method定義、設定、出力ラベルを初めての利用者が選ぶ工程を追い、誤用しやすい箇所を示せ。

- **Y05 停止段階の可視化**：until指定で何が生成され何が未開封か、利用者が理解できる状態表示の案を作れ。

- **Y06 runの比較導線**：異なるrunの設定・監査・予測・metricを比較するとき、必要な情報と読み取り専用command案を考えよ。

- **Y07 pathと再現可能性**：相対path、実行directory、移動した入力、別machineでの設定再利用の契約を吟味せよ。

- **Y08 例の研究的誤用**：合成fixtureの成功を性能benchmarkや安全性保証と誤解する経路を整理し、説明と例を改善する案を出せ。

- **Y09 初回利用の手順**：独立packageの取得からdataset準備、監査、実行、結果解釈までのtutorial構成案を作れ。

- **Y10 API利用とCLI利用**：Python API利用者とCLI利用者で検証・監査・再開の保証が異なる経路を調べよ。

### Z 指標と報告の意味

依頼形式は数式とコード照合。入力資料は次のとおり。

- [src/shadow_zoo/attribute_evaluation.py](../src/shadow_zoo/attribute_evaluation.py)
- [src/shadow_zoo/attribute.py](../src/shadow_zoo/attribute.py)
- [src/shadow_zoo/groups.py](../src/shadow_zoo/groups.py)
- [docs/generalization.md](generalization.md)

- **Z01 AIA指標の実装**：数値・カテゴリAIAの予測検証とmetricを追い、定義、欠損、shape、classの扱いを照合せよ。

- **Z02 所属推論の分母**：episode、release、group、seedでTPとFPを集約する際の分母と重みの仕様を整理せよ。

- **Z03 metric名の曖昧さ**：同じaccuracy、utility、gainという語が別の推定対象を指す経路を探し、命名を提案せよ。

- **Z04 不均衡classへの対応**：macro、micro、balanced accuracy、log lossをAIAへ追加する案と必要な確率出力契約を示せ。

- **Z05 native scoreの保持**：rankや標準化で失う情報を整理し、raw score、方向、変換履歴を報告する仕様を作れ。

- **Z06 差分の符号規則**：誤差減少と精度増加をgainとして扱う場合の符号、baseline、目的方向を全workflowで統一する案を作れ。

- **Z07 区間の解釈**：release条件付き区間と人口を反復する区間が答える問いの違いを、利用者向けの報告例で示せ。

- **Z08 失敗値と欠測値**：未計算、適用不能、実装failure、支持不足を0やNaNへ潰さず報告するschemaを設計せよ。

- **Z09 plotでの誤解予防**：AUC heatmap、FPR曲線、Pareto図、包含対応図を設計し、色や平均が隠す条件を示せ。

- **Z10 研究報告のmachine schema**：結果を他の解析器へ渡すためのmetric定義、単位、分母、scope、来歴のschema案を作れ。

### AA モデル状態と来歴の契約

依頼形式はコード静的レビュー。入力資料は次のとおり。

- [src/shadow_zoo/contextual.py](../src/shadow_zoo/contextual.py)
- [src/shadow_zoo/learning.py](../src/shadow_zoo/learning.py)
- [tests/test_contextual.py](../tests/test_contextual.py)
- [docs/methods.md](methods.md)

- **AA01 学習状態の識別**：ModelStateがmethod、schema、入力role、学習source、parameterをどう束縛するか静的に追え。

- **AA02 fit predictの整合**：学習時と推論時で列、前処理、head、出力scaleが変わる場合の検出経路を調べよ。

- **AA03 fit sampleの整合**：生成モデルのschema、学習集合、fit seed、sample seedと出力を結ぶ契約を吟味せよ。

- **AA04 誤ったモデルの再利用**：別dataset、別target、別featureで学習したモデルを渡す反例と拒否条件を設計せよ。

- **AA05 学習labelの権限**：shadow所属labelや教師値を許可するfitと、確認truthを隠すpredictの境界を追跡せよ。

- **AA06 モデルserialization**：JSONで保存するstateの型、浮動小数、version、未知field、移行の仕様を検討せよ。

- **AA07 source由来の情報**：モデル状態にsource IDや秘密列が残り、予測経路から参照される可能性を整理せよ。

- **AA08 trained artifactの不足**：必要なheadや教師がない場合に別手法を代用せず停止する条件と利用者への診断を設計せよ。

- **AA09 学習費用の計上**：fit、再fit、cache再利用、sample、predictの回数とCPU費用を重複なく記録する契約を作れ。

- **AA10 モデルstateの不変性**：呼出しごとのstate変更や共有objectによる順序依存を防ぐ設計と静的確認項目を作れ。

### AB 配布と公開準備

依頼形式は配布静的レビュー。入力資料は次のとおり。

- [pyproject.toml](../pyproject.toml)
- [docs/publication.md](publication.md)
- [docs/provenance.toml](provenance.toml)
- [scripts/verify_distribution.py](../scripts/verify_distribution.py)
- [src/shadow_zoo/release_audit.py](../src/shadow_zoo/release_audit.py)

- **AB01 wheelの内容**：package discovery、data、test、example、文書の同梱範囲を調べ、独立利用に必要な構成を提案せよ。

- **AB02 依存の責務**：base、clinical、forest、system toolの依存境界と、不要な重いimportが起きる条件を検討せよ。

- **AB03 Python互換性**：pinしたPythonとlibrary版がAPIや再現性へ与える意味を整理し、将来更新の検証計画を作れ。

- **AB04 technical auditの限界**：release-auditの検知対象、false positive、false negativeを調べ、意味解析の保証と混同しない報告を作れ。

- **AB05 来歴と引用の分離**：source由来、原著への引用、依存license、所有者のlicense決定が別の情報であることを示す仕様を作れ。

- **AB06 独立installの検査**：repoがimportできない環境でwheelを検証する手順を静的に追い、隠れた依存が残る反例を探せ。

- **AB07 配布名とversionの運用**：package名、module名、CLI名、API版の関係を整理し、研究runの再現を壊さない運用案を作れ。

- **AB08 private artifactの混入**：個票、予測、truth、runtime、秘密を配布へ混ぜる経路と、現在の検査で検出できる範囲を調べよ。

- **AB09 公開ドキュメントの整合**：README、手法案内、拡張案内、CLI例が同じ保証と機能を記述するか、静的な確認表を作れ。

- **AB10 公開前の受入票**：技術的受入、権利確認、所有者判断、実際の公開を区別するチェック項目と証拠を設計せよ。

### AC 学習攻撃と選択器

依頼形式はコードと研究設計。入力資料は次のとおり。

- [src/shadow_zoo/learning.py](../src/shadow_zoo/learning.py)
- [src/shadow_zoo/generalization.py](../src/shadow_zoo/generalization.py)
- [tests/test_generalization.py](../tests/test_generalization.py)
- [docs/generalization.md](generalization.md)

- **AC01 直接scoreと学習攻撃**：fixed score、単一world logistic、多world logisticで使う入力と学習予算の違いを整理せよ。

- **AC02 release descriptorの可視性**：descriptorに含める統計が攻撃時に計算可能か、familyや真値を暗黙に表す経路がないか調べよ。

- **AC03 ridge選択器の目的**：release descriptorから攻撃を選ぶ学習の教師、損失、選択単位と確認指標の整合を検討せよ。

- **AC04 featureの出力契約**：基礎scoreの順序、名称、方向、欠測、scaleがfitとpredictで一致する検証経路を追え。

- **AC05 world数と予算**：worldの数、unique学習行数、生成件数、label数、CPU時間を揃える学習攻撃比較を設計せよ。

- **AC06 未知familyの失敗**：family未知時に学習攻撃が直接攻撃より悪化する説明と、それを識別する診断を考えよ。

- **AC07 可視特徴の追加案**：局所密度、距離比、欠損、release適合度を組み合わせる特徴を発想し、監査と確認の契約を示せ。

- **AC08 事後oracleとの比較**：選択器、固定攻撃、開発最大、確認oracleを分け、それぞれが示す問いを整理せよ。

- **AC09 外挿する選択器**：既知worldの補間と未知母集団・生成器への外挿を区別し、必要な保留軸を設計せよ。

- **AC10 学習攻撃の反例fixture**：label反転、特徴並替え、descriptor定数、完全同点を使い、意味のある回帰検査を提案せよ。

### AD 外部設定matrixと乱数統制

依頼形式はコード静的レビュー。入力資料は次のとおり。

- [src/shadow_zoo/experiment_matrix.py](../src/shadow_zoo/experiment_matrix.py)
- [src/shadow_zoo/methods/configured.py](../src/shadow_zoo/methods/configured.py)
- [tests/test_configured_methods.py](../tests/test_configured_methods.py)
- [docs/external_settings.md](external_settings.md)

- **AD01 matrixの直積展開**：parameter pathと値、partition seed、processing seedからcellを作る順序と重複検知を追え。

- **AD02 methodと設定の識別**：方式ID、parameter hash、seed反復、出力ラベル、run IDのどれが同じ計算設定を表すか確認せよ。

- **AD03 入れ子parameterのseed**：recipe内部を含むseedやrandom_stateの拒否がどこまで適用されるか静的に調べよ。

- **AD04 独立RNGの保証**：設定の追加・並替え・renameで乱数列が変わらない契約を、生成経路と微小反例で点検せよ。

- **AD05 query順序との結合**：processing seedが生成とquery順序の双方に影響する設計の意味を整理し、別軸化する案を比較せよ。

- **AD06 全cell監査の順序**：全cellのprepareと監査が生成より前に済み、全予測が採点より前にsealされる制御を追え。

- **AD07 parameter型と値**：boolを数値と誤認する条件、非有限値、空列、無効k、帯域を検証する経路を調べよ。

- **AD08 同等設定の重複**：異なる出力ラベルやJSON順序で同じparameter設定が重複する場合の計算・集計・hashの契約を考えよ。

- **AD09 監査済み設定の拡張**：新しいparameter値、schema、targetを追加する際に必要なsource-bound reviewと新runの記録を設計せよ。

- **AD10 matrix結果の比較**：同じpartitionを共有するcell間差とseed反復を、独立人数へ換算せず解析する報告仕様を作れ。
