# 現在のリポジトリ公開方針

2026-12-10 に所有者がライセンスを [PolyForm Noncommercial License 1.0.0](../LICENSE) に決定しました（[ライセンス決定の記録](repository_publication.md#ライセンス決定--2026-12-10)）。
以下の 2026-10-20 時点の記述と、ライセンス未設定・pending の記述は履歴として保持します。

2026-10-20 に所有者から Zoo の切り出し・公開とライセンス未設定の指定を受けました。
公開対象は `4beshinji/shadow-zoo` です。[リポジトリ公開記録](repository_publication.md)が
この指定の記録です。以下は切り出し前の配布・権利確認の設計記録で、当時の pending や
公開保留の記述は履歴として保持します。ライセンスを要求する従来の監査結果を
ライセンス承認済みへ変更するものではありません。

## 切り出し前の公開準備と来歴

独立projectの実装・受入と、所有者による公開license決定・外部公開は別工程です。
現状のowner_license_statusはpending_owner_decisionで、LICENSEを設定していません。
配布名の公開先での衝突確認と実際の外部公開も未実施です。

[provenance.toml](provenance.toml)に、既存Adult pilot由来の数式・RNG conventionsと、
Zooの契約/実行基盤、合成fixtureの来歴を記録しています。原著学習pipelineの再現とは
表現しません。repository sourceのhashは所有権や権利付与を認証するものではありません。

[dependency_inventory.json](dependency_inventory.json)は固定環境で観測したruntime依存の
version、license metadata、license file hashと出典linkを保持します。依存は別途installし、
このprojectのwheelに第三者のlibrary source/binaryを同梱しません。依存wheelを別途
再配布する際は、その配布物のnotice・licenseを確認してください。
bubblewrapはsystem/userがinstallする外部toolであり、binaryを同梱しません。

公開treeはcode、合成fixture、一般化した設定例と文書です。実データ、個票、source ID、
予測、truth、run receipt、runtime、認証情報を含めません。Adult/Heart Failure等は利用者の
指定pathから読み、原配布の利用条件・出典を保持します。

## 配布artifactごとの内容

[distribution_manifest.toml](distribution_manifest.toml)が収録契約です。
code wheelは`shadow_zoo`の計算moduleと通常のdistribution metadata、CLI entry pointを収めます。
rootの`examples/`、`tests/`、`docs/`、`uv.lock`、検証scriptの同梱は約束しません。
wheel利用者は依存をinstallし、自分の外部configを`shadow-zoo run --config /path/to/config.json`
へ渡します。configに指定するデータと私有outputは利用者が管理します。

再検証用source bundleは`src/`、`tests/`、`examples/`、`docs/`、`pyproject.toml`、
`uv.lock`、`.python-version`、`README.md`、`scripts/verify_distribution.py`を含みます。
READMEの`examples/...`や`uv run pytest`、検証scriptは、このbundleを展開したprojectで使います。
docs内の実データ名は利用者が用意する入力の説明であり、データ本体を収録しません。
setuptoolsのsdistがこのbundleと同じ内容かは実archiveを開く後続検証で確認します。
manifestの存在は、wheel・sdist・source bundleの全payload照合が完了した証拠にはなりません。

private run outputは配布対象ではありません。入力・個票・source ID・truth・予測・モデル・
checkpoint・開封履歴・runtime・receipt・大会kit・認証情報をpublic treeへ移しません。
`.git/`、環境、build cacheもsource bundleの入力にしません。新namespaceやdata resourceを
加える場合はmanifestの明示変更と収録検査が必要です。方法の監査は設定ごとに別途必要です。
LICENSEは所有者判断待ちです。選択前のlicense本文や許諾を作成しません。

```sh
uv run shadow-zoo release-audit --project . --wheel /path/to/built.whl
```

auditは既知artifact名・型、親repo import、private path literal、秘密key形式、symlinkと
wheel payloadを検査します。任意の個人情報や権利関係を意味解析で証明する検査ではありません。
technical_tree_check_passedとpublication_readyを分け、未決定のlicenseを自動承認しません。
所有者がlicenseを選んだ後、LICENSE・来歴票を更新して再検査します。
このCLIや配布検証scriptに外部公開機能はありません。


## anchor保持者と主張の範囲（T01-W01）

[trust_model.md](trust_model.md) はbytes整合、作成者、評価独立性、source/依存閉包、
計算正当性を別の主張に分け、四つの保持設定とplan/predict/reportの確定段階を対応付けます。
local anchorだけの自己整合から独立評価を導かず、外部保持していないsealを保持済みとしません。
`run --anchor` は既存planの照合であり、署名・ACL・時刻証明や汎用の外部seal照合APIの実装ではありません。
PII・所有権・licenseの保証は別証拠が必要で、上記の公開license未決定状態を維持します。

## 来歴・引用・依存・所有者の独立 record（AB05-W01）

[publication_records.toml](publication_records.toml) は明示 v2 の新規資料であり、
既存 provenance-v1 を更新・承認済みへ変換するものではありません。
`shadow_zoo.publication_records.read_publication_records(raw, artifact_bytes=...)` と
`validate_publication_records(value, artifact_bytes=...)` が構文検証の正本です。
origin は対象 path/symbol/revision/hash・寄与者申告・差分・許諾根拠、citation は
題名/著者/年/原典版/式/reproduction-adaptation-original の分類、dependency は
extra/直接・推移役割/実 artifact/metadata/notice/再配布有無、owner は対象 tree/wheel・
選択 license・決定者/日時/権限・公開先/公開承認を、それぞれ独立 ID で記します。

許諾、寄与者申告、所有者権限、公開承認は別 kind の証拠 ID を要求し、引用 ID では代用できません。
未知 version/field、重複 ID、壊れた参照、危険な path、同 path の hash 不整合、提供 bytes の
不一致は拒否します。未取得 field は理由・取得元・次条件を持つ pending として保持し、
一 category の記入を別 category の確認へ転用しません。

この API は呼出側が取得した path→bytes の対応表を検証し、file/URL を開きません。
byte 未提供は未検証として残り、参照先 evidence の不足も参照元へ伝わります。
`syntactically_valid` と `v2_validation_performed` は構文検証結果です。
`publication_evaluation=not_performed`、`publication_ready=false` は公開状態評価の未実施を示し、
構文不合格の代用ではありません。hash は所有権や本人性、引用は許諾を認証しません。
後続 AB10 の状態評価・実際の公開判断は別工程で、ここに送信機能はありません。
現行 owner pending、LICENSE 未決定、外部公開保留を維持します。
旧 receipt/run/wheel/snapshot は再生成せず、変更 source の接続には新しい全 setting review が必要です。
