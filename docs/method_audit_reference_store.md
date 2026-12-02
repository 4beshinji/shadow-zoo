# 一次資料 artifact の offline 照合

G03-W02 の Zoo 独自仕様。原論文の再現機構ではなく、G03-W01 の構造化票に、
取得した一次資料の bytes を照合する検証を追加する。取得処理・network 接続・書込みは行わない。
資料の著作者や発行者の認証、人の比較判断、科学的性能、形式 privacy の証明とは別の証拠である。

## API と互換性

```python
from pathlib import Path
from shadow_zoo.audit_sources import ReferenceArtifacts
from shadow_zoo.method_audit import MethodAudits

store = ReferenceArtifacts.read(
    Path("reference-manifest.json"),
    {"primary": Path("/approved/primary-artifacts")},
)
receipt = MethodAudits.read(Path("audit-v2.json"), Path("/implementation")).require(
    contracts, required_schema="v2", reference_store=store,
)
```

許可 root は呼出側が明示する既存の絶対 directory であり、manifest の記述だけでは許可しない。
root の絶対位置は portable digest に入らない。資料の保存・閲覧・再配布権限は資料ごとに確認し、
大きい取得物や再配布できない取得物は承認された外部領域に置く。package/wheel へ資料を同梱しない。

store を渡さない v1/v2 の処理と receipt は従来どおり。v1 の digest・None field は変えない。
v1 に store を渡すと `reference_unverified` で拒否する。v1 を v2 へ自動承認しない。
v2 と store の併用時も先に既存の人の比較・semantic・dynamic・implementation source の条件を要求する。
その後、選択された review の全 reference を正確な宣言と照合し、対象 bytes のみ読む。
bytes 一致でも比較未完の review は受理しない。

成功時の `reference_bytes_verified=True` と `reference_artifact_evidence` は今回の取得物の
integrity を表す。`admission_scope=source_and_reference_bytes_bound_metadata` は metadata の範囲である。
`method_execution_approved=False` と `scientific_performance_claim=None` を維持する。
この作業は既存 adapter の接続承認や実行経路の移行を行わない。

## manifest の正規形

最上位は `schema_version="method-audit-reference-store-v1"` と `references` のみ。
`references` は reference ID から次の field を持つ entry への mapping。
未知 field・重複 JSON key を拒否する。

| field | 内容 |
| --- | --- |
| `reference` | G03-W01 の v2 `primary_references` の一要素をそのまま保存。ID、種別、locator、hash、原典の版・path・symbol・範囲と宣言 status を束縛する |
| `url` | 出所の HTTP(S) URL。credential は不可。認可時にはアクセスしない |
| `revision` | paper の `version`、原実装の完全 `commit`、独自 spec の `revision` と一致。main/master/HEAD は不可 |
| `retrieved_on` | 取得日 `YYYY-MM-DD` |
| `byte_length`, `sha256` | 正確な取得 bytes の長さと小文字 SHA-256。reference の hash とも一致 |
| `artifact_location` | `root_id` と正規相対 POSIX `path`。絶対 path、空成分、`.`、`..`、backslash を拒否 |
| `viewing_scope` | reference に宣言した節・式・symbol 全体と一致する重複のない location list |
| `status`, `reason` | `acquired` または `unverified` と具体的理由 |
| `parent_reference_id` | 初版は null。改訂は新 ID から保存された旧 ID を参照 |

未取得 row は `retrieved_on/byte_length/sha256/artifact_location=null` とする。
その reference の acquisition/integrity も未確認として記録し、catalog に残す。
取得 metadata が不足した row、正規 hash だけ記入した row は bytes の確認にならない。

`ReferenceArtifacts(new_manifest, roots, previous=old_store)` は旧 ID の全 entry の完全保存を要求する。
旧 ID の内容変更・削除、欠落 parent、循環履歴を拒否する。改訂は新 ID・新 review ID を発行し、
必要なら `parent_review_id` も使う。旧 audit、旧 manifest、凍結 run を書き換えない。
別 manifest 間の履歴を自動発見する機能はないため、更新時は必ず `previous` と旧 manifest を保存する。
取得場所の許可と改訂履歴は、実際の artifact の再読込とは別の契約である。

## 読取境界と拒否

manifest と roots は構築時に snapshot 化する。許可 root は呼出側の lexical な絶対 path のまま保存し、
`..` と二重 slash の anchor を拒否する。構築時も各成分を descriptor で検査し、`resolve()` による
symlink の消去や、事前の file 種別確認から解決処理への間の付替えで別の場所を許可しない。
認可ごとに保存した lexical path から再読込し、過去の成功を cache しない。
許可 root とその祖先、相対 path の全成分を directory descriptor と `O_NOFOLLOW` で開く。
symlink 経由は root 内へ戻るものも拒否する。leaf は read-only/nonblocking で開き、regular file
だけを扱う。FIFO/device/directory は hash 対象にしない。宣言長を超えた時点で停止し、hash、
実測長、読取前後の size/mtime/ctime を確認する。file が消失・変更した場合や権限不足、許可 root
不足、provenance 不一致は `reference_unverified` で拒否する。root 外の代替 file は探さない。
同じ reference ID が別 revision/locator/spec/symbol を表すような付替えも拒否する。

明示 roots は信頼する呼出側の権限であり、検証結果は検証時点の bytes についての証拠である。
bytes が原典か、人がその範囲を実際に読んだかは、hash 一致だけからは確定しない。

## 資料不足を区別する記録

以下は取得済み資料の宣言ではなく、G テーマの固定レビューに残る資料不足の別行である。
ここで main 閲覧を完全 commit の代替にせず、別論文や別 algorithm に置換しない。

| 資料 | 確認範囲と不足 | 次の取得・照合条件 |
| --- | --- | --- |
| DOMIAS 原実装 | 固定レビューは `9527dab320f9d41372e1f67e0d5c2b80becfdd61/src/domias/evaluator.py` の取得失敗を記録。README 閲覧はその pin の計算本体照合ではない | 指定完全 commit の正規 bytes、取得日、hash、閲覧 symbol を別 reference ID で記録し、人が比較する |
| Cup-original spec | Cup 由来 locator だけでは原 spec の取得 bytes と実際の比較が不足する | 対象方式の元 spec を特定し、完全 revision/hash/範囲を保存する。無関係の paper を由来にしない |
| official kit | 固定レビューには元 kit bytes の不足がある。backend が callable であることは元 kit との一致ではない | 権限がある公式配布物を取得し、版・bytes/hash・対象 symbol を独立 row に保存して比較する |

根拠は repository の `docs/pwscup2026/reviews/zoo_independent_20261018/G.md` の
G02/G08 と末尾の取得記録、および G03-W02 の project work specification。
この module の由来は Zoo 独自の検証仕様であり、DOMIAS や公式 kit の再現とは主張しない。

## 検証

`tests/test_audit_reference_artifacts.py` は由来を明示した局所 sentinel spec を実際に書き出して
照合する。別 bytes（長さ同一も含む）、消失、root/path/symlink/FIFO 境界、provenance 付替え、
append-only 改訂、未取得 row、人の比較未完、dynamic 未完、network 呼出禁止を検証する。
synthetic fixture の通過を、実在 paper や method の接続承認には使わない。
