# 一次資料 source card と訂正履歴

U07-W01 の Zoo 独自仕様である。`LiteratureRegistry` は
`shadow-zoo-literature-v1` の source card/schema/version/supersedes の正本 reader。
統合 package WP-literature_registry-01 の旧予定名 `literature-registry-v1` は同じ将来
manifest を指す文書上の呼称であり、別 version として暗黙受理しない。
V01 の `docs/literature_registry.json` はこの reader の manifest、文献表はその説明 view
とする。V01 の五原典群の登録や game 比較表は別作業である。

G03 の `audit_sources.ReferenceArtifacts` は明示許可 root の offline bytes 照合を所有する。
この reader はファイル探索や取得処理を重複実装しない。URL は出典の文字列として扱い、
HTTP、任意コード、shell、確認用秘密 store の検索を行わない。外部取得は利用者の手動
取得または承認された読取 tool の出力を受け取り、JSON dict 又は明示 bytes を import する。
承認や取得者の真正性を registry が認証することはない。

## 明示入口と保存形式

`LiteratureRegistry(document, previous=old)` 又は
`LiteratureRegistry.from_bytes(utf8_bytes, previous=old)` を使う。
root は `schema_version` と `cards` のみ。cards は card ID から下記 card への map。
空 registry から開始でき、card 数に上限は設けない。bytes reader は重複 JSON key、
非有限値、非 UTF-8、非 bytes、過深 nesting を拒否する。原生 JSON のみを複写し、
循環、任意 object、非文字列 key、無効 Unicode を拒否する。
canonical 表現は UTF-8、sort_keys、ensure_ascii=False、compact separators、改行なし。
`digest` はこの snapshot の SHA-256。`document` と `card(id)` は独立した複写を返す。

card は次の全 field を持ち、未知 field を拒否する。

| field | 契約 |
|---|---|
| card_id / work_id / title | 非空文字列。card_id は map key と一致。work_id は版をまたぐ資料の系譜 ID |
| authors / year | 著者の重複しない非空 list、整数年 1–9999。bool は年でない。未確認なら null |
| url | 認証情報を含まない HTTP(S) 出典。文字列だけを保存しアクセスしない |
| source_type | paper / original_implementation / original_spec / secondary。二次ニュースは secondary |
| revision / revision_status | fixed / mutable / unknown。unknown だけ revision=null。main/master/HEAD/latest は fixed にできない |
| commit | 原実装の完全な lowercase 40 又は 64 桁 commit。fixed 原実装では必須で revision と一致。他種別は null |
| published_at / retrieved_at | timezone と T を持つ ISO8601 時刻。分からない公開時刻を日付の午前0時へ補完しない |
| sections | 実際に対象とする節・式・path:symbol 等の重複しない非空文字列 list |
| content_sha256 | 資料の取得 bytes SHA-256。未取得なら null。registry 自体は資料 bytes を受け取らない |
| terms | 利用・保存・再配布条件の記録。未確認は null。権利を推測しない |
| acquisition_status | not_acquired / imported。imported は hash/取得時刻/import_origin を要求。not_acquired はそれらを null に保つ |
| import_origin | imported では kind(manual / approved_read_tool)、recorded_at、evidence_ref。tool 出力又は手動記録の参照であり、自動的に開かない |
| unknown_reasons | nullable field が null となる key ちょうどの map。各値は非空の不足理由又は非該当理由 |
| next_condition | 必須の非空取得・照合・次作業条件。未取得や不明を評価失敗へ置き換えない |
| supersedes / relationship | 旧 card ID list と kind/reason。initial は空 list/reason=null。new_version/correction/metadata_update は非空の既存 parent と理由を要求 |
| annotations | 後続 V01 の game・可視入力等の宣言を保存する JSON object。内容の科学的正しさや worker 権限を自動承認しない |
| reference_id | G03 の同じ原典 reference ID。未接続又は二次資料では null と理由を記録できる |

nullable field は authors/year/revision/commit/published_at/retrieved_at/content_sha256/
terms/reference_id。既知値への unknown 理由の付与も拒否する。import_origin=null の意味は
not_acquired で固定している。取得済み資料についても未固定版・不明権利を残せる。

## 内容・版・訂正の不変性

`same_content(id)` は同じ既知 content_sha256 を宣言した全 card ID を sorted tuple で返す。
別 URL の同一 bytes を関係付けるが、hash 宣言だけで実際の取得を検証したとは言わない。
hash=null の card 同士は同一内容として結ばない。

版更新、訂正、取得情報の追加は新しい card ID にする。`previous=old` を渡すと旧 card の
削除・変更を拒否する。同じ work_id の parent だけを許し、欠落 parent と循環を拒否する。
複数 parent や共通祖先を保てる。`correction` は理由付きの関係として旧 card と hash を
残す。旧資料の科学的主張を訂正済みと自動判断する機能ではない。previous を渡さず作った
別 snapshot との履歴連続性や、署名者・保管者の真正性は証明しない。

## 取得状態と G03 への接続

`status(id)` は not_acquired、revision_unpinned、rights_unknown、authors/year/
published_at_unknown、secondary_source、reference_binding_pending を不足に応じて返す。
次条件を保持し、常に primary_verified=False とする。資料未取得・版未固定・ライセンス
不明の source card はそのまま catalog に残せる。これを他資料の登録開始条件にはしない。

`verify_primary(id, reference_store)` は不足のない primary card に限る明示入口。
実際の `ReferenceArtifacts` instance を要求する。reference ID で選択した G03 entry の
kind、URL、revision、content hash、viewing scope、取得日が card と一致するか照合し、
同じ entry の宣言を `store.verify([reference])` へ渡す。G03 が許可 root 内の実 bytes を
新たに読む。別 bytes、未取得、不許可 root 等の失敗は reference_unverified としてそのまま
停止する。card の取得 timezone での暦日と G03 の retrieved_on を合わせる。

成功時の primary_verified は「宣言した一次資料の版・参照と、選択した offline bytes の
局所照合」の範囲だけを持つ。不明権利や時点を補う機能ではない。人による原著比較、
著者の真正性、MethodAudits の合格、fit/predict 接続、性能支持、DP 保証を与えない。
戻り値は human_comparison_verified=False / method_connection_approved=False /
issuer_authenticated=False を明示する。二次ニュースはこの入口で拒否し、未取得の原実装を
別資料の bytes で代用しない。成功 evidence を得ても status は再照合前の宣言状態を表示し、
次回の verify_primary は G03 で実 bytes を再読する。

## 互換性と検証範囲

新しい明示 schema と新 run 用の入口のみを追加する。既存 run/bayes-search/
cross-evaluate/generalize/release-study/Contextual API は変更しない。追加 Python が全 source
hash を変えるため、凍結 run は元 snapshot/lock/環境で再開する。過去 receipt/checkpoint/
入力 hash の再署名・再採点や、欠落した時点・権利・版の推測移行を行わない。

fixture は全 source 種別、訂正前後、同内容別 URL、main 閲覧と完全 commit、欠測時点・権利、
不変履歴、原典参照の不一致と G03 実 bytes 破損を扱う。実論文の収集・比較・方式接続を
完了した証拠ではない。U07-W02 の仮説 mapping と V01 の実文献 catalog は別作業である。
LLM 事前知識の全出典を追跡できるとは主張しない。
