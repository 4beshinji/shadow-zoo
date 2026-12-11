# Shadow Competition Zoo

**このプロジェクトはベータ版です。** 機能・設定形式・APIは今後変更される可能性があります。

表形式データの加工・合成データ生成に対して、どのような情報が推測され得るかを比較するための
Python製の実験ツールです。データセット、加工・生成方式、攻撃方式を組み合わせ、
予測・校正・評価結果を保存しながら、同じ条件で実験を再開できます。

## 目的とできること

データの公開方法を検討する研究や、プライバシー攻撃・防御手法の比較実験に使います。

- **所属推論（MIA）**：あるレコードが公開データの元となったデータに含まれていたかを推測し、識別性能を評価します。
- **属性推論（AIA）**：既知の列から未公開の属性を推測し、数値・カテゴリ属性の予測誤差を評価します。
- **加工・生成方式の比較**：丸め、再標本化、合成データ生成などに対する攻撃結果を比較します。
- **実験の保存と再開**：設定、入力の来歴、予測、評価結果を保存し、途中の段階から再開します。
- **実験の拡張**：独自のデータセットや方式を登録し、複数設定の一括評価やベイズ探索を行えます。

レコード単位に加えて、宣言したグループ単位の所属・評価にも対応します。
攻撃成績は指定したデータ・条件での経験的な評価であり、差分プライバシー（DP）の保証を与えるものではありません。

## 実行

Python 3.11と[uv](https://docs.astral.sh/uv/)を使用します。
以下はリポジトリを取得し、同梱の合成データで実験する手順です。

```sh
git clone https://github.com/4beshinji/shadow-zoo.git
cd shadow-zoo
export UV_PYTHON_PREFERENCE=managed
uv sync --locked --group dev

uv run shadow-zoo run \
  --config examples/synthetic_mia.json \
  --output /tmp/shadow-zoo-mia
```

`--config`には実験条件を記したJSON、`--output`には結果の保存先を指定します。
この例では外部データの用意は不要です。7種類の加工・生成方式と7種類の攻撃方式を組み合わせ、
所属推論の予測から採点までを実行します。

同梱例は入出力・保存・再開の動作を確認するための小規模な合成データです。
実人物への攻撃性能を示すものではありません。

## 使い方

### 属性推論を試す

数値属性の例では、既知の`amount`・`region`から`age`を予測します。
カテゴリ属性の例では、既知の`amount`・`age`から`region`を予測します。

```sh
uv run shadow-zoo run \
  --config examples/synthetic_aia_numeric.json \
  --output /tmp/shadow-zoo-aia-numeric

uv run shadow-zoo run \
  --config examples/synthetic_aia_categorical.json \
  --output /tmp/shadow-zoo-aia-categorical
```

### 途中で止める・再開する

`run`は`prepare → generate → predict → calibrate → score`の順に進みます。
`--until`で到達段階を指定できます。

```sh
# 予測の保存まで実行する
uv run shadow-zoo run \
  --config examples/synthetic_mia.json \
  --output /tmp/shadow-zoo-mia-staged \
  --until predict

# 同じ設定・保存先で校正と採点まで進める
uv run shadow-zoo run \
  --config examples/synthetic_mia.json \
  --output /tmp/shadow-zoo-mia-staged
```

保存済みの成果物や実行条件に不整合がある場合は再開を拒否します。
設定・入力・ソースを変更した実験には、新しい保存先を指定してください。
旧実験の再開には、その実験で保存したソースと依存環境を使います。

### 結果を確認する

`run`で採点まで完了すると、保存先に次のファイルが作られます。

| ファイル | 内容 |
| --- | --- |
| `report.json` | 実験全体の集計。MIAでは方式ごとの平均AUC・TPR・FPRなど、AIAでは属性予測の評価を確認します。 |
| `evaluation-metrics.json` | 評価用の各分割・方式の指標。集計前の結果を確認できます。 |
| `plan.lock.json` | 設定、入力、ソース、環境などを結び付けた実行計画。再開時の照合に使います。 |

MIAでは識別性能とともに、校正・評価に使った非メンバー数を確認してください。
最初のMIA例は各加工・攻撃の組合せで校正非メンバーが32件です。
仮にその32件中1件を誤検知と数えれば3.125%となり、設定の`target_fpr=0.01`だけから
母集団での誤検知率1%以下を保証することはできません。

AIAではメンバーと非メンバーの誤差を分けて読みます。
非メンバー上の`utility`は、同じ既知列から同じ属性を予測する性能です。
結果の解釈や評価件数の詳細は[例の目的と結果の読み方](docs/example_interpretation.md)を参照してください。

### 自分のデータで実験する

1. データ形式に近い設定例をコピーします。
2. 入力ファイルのパス、列の型、加工・生成方式、攻撃方式、件数、seedを設定します。AIAでは既知列と推測対象の属性も指定します。
3. 新しい保存先で実行し、`report.json`と各評価指標を確認します。

```sh
uv run shadow-zoo run \
  --config /path/to/config.json \
  --output /path/to/private-run
```

| 入力・評価の種類 | 設定例 |
| --- | --- |
| AdultデータのZIP | [`adult_mia.json`](examples/adult_mia.json) |
| Heart FailureデータのCSV | [`heart_failure_aia.json`](examples/heart_failure_aia.json) |
| 別々のtrain・test・background CSV | [`multisource_aia.json`](examples/multisource_aia.json) |
| グループ単位のMIA / AIA | [`synthetic_mia_group.json`](examples/synthetic_mia_group.json) / [`synthetic_aia_group.json`](examples/synthetic_aia_group.json) |

実データは同梱していません。利用条件を確認したデータを用意し、設定例のパスを変更してください。
出力には個票・予測などが保存されるため、実人物のデータを扱う場合は私有ディレクトリを指定します。
設定項目は[設定schemaと互換性](docs/configuration.md)、CSVの読込方法や独自方式の登録は
[データと方式の追加](docs/extending.md)を参照してください。

## 発展的な使い方

利用可能な方式とワークフローはCLIで確認できます。

```sh
uv run shadow-zoo catalog
uv run shadow-zoo methods
uv run shadow-zoo workflows
uv run shadow-zoo run --help
```

| やりたいこと | コマンド・案内 |
| --- | --- |
| 複数パラメータ・seedを一括評価する | `matrix`：[外部設定と一括実行](docs/external_settings.md) |
| 学習・生成を含む実験を行う | `generalize`：[汎用化の研究契約](docs/generalization.md) |
| 公開データへの包含と属性予測の関係を調べる | `release-study`：[公開データ研究](docs/study_contracts.md) |
| 設定候補をベイズ探索し、選択後に別データで確認する | `bayes-search`：[実行と再開](docs/bayesian_search.md) |
| データセット・公開処理・攻撃を横断評価する | `cross-evaluate`：[横断実行](docs/cross_evaluation.md) |
| 並列実行を設定する | [`synthetic_mia_parallel.json`](examples/synthetic_mia_parallel.json) |
| Linuxのbubblewrapで生成・攻撃workerを隔離する | [`synthetic_mia_isolated.json`](examples/synthetic_mia_isolated.json)、`isolation-check` |

隔離実行は対応するOS環境が必要です。隔離backendが利用できない場合は実行を拒否します。
各コマンドの段階・再開条件は[CLIガイド](docs/cli.md)を参照してください。

## 評価の範囲と詳細資料

通常実行では、攻撃器に渡す関数引数を通じて可視情報を制限します。
親runner・loader・評価者はtruthを扱う信頼対象です。
原著由来の方式名があっても、推定器の数式を適応した実装と原著pipeline全体の再現は区別します。

- [手法案内](docs/methods.md)・[原著との対応と主張の範囲](docs/method_claim_scope.md)
- [プライバシー評価の表記](docs/privacy_reporting.md)・[DP専用の研究契約](docs/differential_privacy.md)
- [方式の接続監査](docs/method_audit.md)・[監査が示す範囲](docs/audit_assurance.md)
- [単独配布・実行・テストの検証記録](docs/standalone_verification_20261020.md)
- [SCIS 2027予稿の事前評価記録と検証方法](docs/scis2027_provenance.md)（論文の証跡。資料はリリースに添付）

開発用のテストは`uv run pytest -q`で実行できます。
wheelには計算モジュールとCLIを収録し、`examples/`・`docs/`・`tests/`はソース側で提供します。
配布内容は[公開準備と収録範囲](docs/publication.md)を参照してください。

本ソフトウェアは[PolyForm Noncommercial License 1.0.0](LICENSE)で提供します（非商用の利用・改変・再配布を許可）。公開の経緯は[リポジトリ公開記録](docs/repository_publication.md)、
ソースや依存関係の来歴は[来歴票](docs/provenance.toml)に記載しています。
