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
- 変更後の package source closure digest は `5ee5f8660f5144c2d30217c1d8314506c2ab9b6be05b3e2852da78c4a9a14338` です。旧 digest は `HISTORICAL_PACKAGE_SOURCES_SHA256` に残します。
- 10月20日の記録は当時のソースに対する記録であり、そのまま残します。
