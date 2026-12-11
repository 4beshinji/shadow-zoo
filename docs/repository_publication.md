# リポジトリ公開記録 — 2026-10-20

所有者は Zoo だけを新しいリポジトリとして公開し、ライセンスは未設定にすることを指定しました。
公開先は https://github.com/4beshinji/shadow-zoo です。LICENSE ファイルと
`project.license` は追加しません。PyPI 公開やリリースタグの作成はこの切り出しに含めません。

親ワークスペースの `pwscup/shadow-zoo/` の現在の作業ツリーを抽出しました。
基点の親コミットは `35309966698045090a8b7459b0590e068d64fc32` ですが、
同ディレクトリの未コミット変更と新規ファイルも含むため、そのコミットだけの内容ではありません。
新しい Git 履歴はこのスナップショットから開始し、親リポジトリの履歴は移しません。

実装・テスト・設定例・文書・スキーマ・検証スクリプトと uv の固定依存を含めます。
親 Cup パッケージ、実データ、個票、実験出力、学習済みモデル、大会キット、認証情報、
`.local/`、仮想環境、キャッシュ、build 出力は公開対象から除外します。
実装の計算本体と既存の方式接続条件はこの切り出しでは変更しません。
親ワークスペースにある根拠資料へのリンクは、未同梱の参照先名として残します。
この切り出しで根拠資料の独立公開や方式の追加承認を行ったとは扱いません。

`provenance.toml`、`publication_records.toml`、`distribution_manifest.toml` の
旧ライセンス判断・公開承認欄は切り出し前の監査記録です。今回の直接指定を
それらの構文検証 API による権利証明や方式監査の更新へ転用しません。
`release-audit` は技術検査と、LICENSE を要求する従来の公開準備条件を別々に返します。
ライセンス未設定の今回の公開では後者の `publication_ready=false` と
`owner_license_decision_and_LICENSE_required` が残ります。
この値を通すための架空の LICENSE や所有者承認は追加しません。

実行は Python 3.11 と uv を使い、`uv sync --locked --group dev` で依存を準備します。
配布検証は `scripts/verify_distribution.py` で、親パッケージを import path に置かずに
コピー先・インストール済み wheel のテスト、合成例、固定 source からの再開を確認します。
この確認は配布と実行の検証であり、実データ上の攻撃性能の証拠ではありません。

公開前に [単独 wheel 実験の実行確認](standalone_verification_20261020.md)を行いました。

## ライセンス決定 — 2026-12-10

所有者は Zoo のライセンスを PolyForm Noncommercial License 1.0.0 に決定しました。
非商用の利用・改変・再配布を認めます。これは OSI の定義するオープンソースのライセンスではありません。
Zoo のコミットはすべて所有者によるもので、サードパーティのコードは収録していません
（SDNist・SDGym は比較のための参照で、コードは含みません）。

この決定に伴い、`LICENSE`（公式全文と Required Notice）と `project.license` を追加し、
`provenance.toml` と `distribution_manifest.toml` の `owner_license_status` を `approved` にしました。
`release-audit` は `publication_ready=true` を返し、`owner_license_decision_and_LICENSE_required` は残りません。
公開とライセンスの適用について、PWS Cup 2026 に参加したチームメイトからも許可を得ており、
`provenance.toml` の `external_publication_authorized` を `true` にしました。
上記の 2026-10-20 の記述は、当時の指定の記録として保持します。

## 論文の証跡の添付 — 2026-12-12

SCIS 2027の予稿で用いた事前評価の記録と照合資料を、GitHubのリリースに添付して公開します。
上記で公開対象から除外した実験出力の方針は、大会用実装を一般化して公開するためのものです。
論文の証跡はこの方針の範囲外として扱い、リポジトリとwheelには含めません。
内容と検証方法は[SCIS 2027予稿の事前評価記録](scis2027_provenance.md)に記載しています。
