# 有限 fixture のソース差分確認 — 2026-12-03

既定の乱数シードと1つの生成機構を除いた変更に伴い、source closure の固定値を更新しました。
所有者の指示による変更で、差分の確認は Claude Code が行いました。**方式の科学的監査、
論文忠実性、性能の新しい承認ではありません。**

| source | 旧 SHA256 | 現行 SHA256 | 差分 |
|---|---|---|---|
| `methods/generators/forest/submission.py` | `e2bb3747cb33eb041365c90901403fdcdeb9a5e68e9f7e2a6d5dac7fca7e3575` | `5c5f8795b6bbcc2d98a4571efcd1c2c1fe931a7a345118faa9892bd438a0c141` | 既定シードと、その機構だけが使う2関数を削除。`fit_arf` の seed を必須引数に変更。他の定義の AST は同一（docstring を除く） |
| `methods/generators/copula/lifecycle.py` | `0c1e53ded63c7c25dfe040862e9a1ee90c51fe594812535fb03e4d2e5bb9d94e` | `5102db647c9a660b8b577426ea0197f2ea4fefad2e6528d282fc1800d5930f16` | 1機構の分岐、`MECHANISMS` の項目、import を削除。`fit_generator` と `sample_generator` 以外の関数の AST は同一（docstring を除く） |

- `method_input_demands.toml` から、削除した機構の2エントリと1 source を除きました。H07 の先頭 batch は456件から454件になり、残りの ID と順序は同じです。
- 2つの台帳の source hash と行番号を現行ソースに合わせました。
- `examples/` と `constrained_synthesis.md` の監査記録は過去の監査対象の記録なので、変更していません。以前から現行ソースとは一致していません。
- この変更の時点の package source closure digest は `5ee5f8660f5144c2d30217c1d8314506c2ab9b6be05b3e2852da78c4a9a14338` です。旧 digest は `HISTORICAL_PACKAGE_SOURCES_SHA256` に残します。
- 10月20日の記録は当時のソースに対する記録であり、そのまま残します。

## 追加の変更（同日）

- `prefecture` 役割を `region` に、`official_*` の参照実装名を `reference_*` に改名しました。設定名から `golden_` を除きました。
- 行数の基準を `target_count` と `reference_rows` に分け、登録済み設定の基準を1,000行にしました。該当は8設定で、うち7設定は名前も変わります。希少行数は生成行数によって変わる場合があります。
- 追跡期間、命中窓、回答の刻みを `methods/common/time_grid.py` に集めました。`ConditionalEvents` の打切り日数は可視データの最大時刻から求めます。
- 人工データ（400行、打切り3,652日）で変更前と比べ、名前が変わる7設定を除く40ケースの出力が一致しました。全方式の比較ではありません。
- 2つの台帳の行番号と source hash、H07 の ID 列の固定値、`test_seed_profile_compatibility.py` の source hash を更新しました。
- `literature_registry.json` の source hash と、density mutation の固定値を更新しました。対象ソースは docstring を除く AST が同一です。
- 現行の package source closure digest は `beef8d066de112bdab3d23b7ada0c0e1d980a7a27be57ead40883dceca4f64d5` です。
