# 一次資料・game・権限の文献台帳

V01-W01 の文書・読取検証用 catalog であり、方式接続や原著再現の合格票ではない。
[manifest](literature_registry.json) は U07 の
[shadow-zoo-literature-v1 source card](literature_registry.md) を唯一の reader とする。
旧予定呼称 literature-registry-v1 を別 reader として実装しない。
`LiteratureCatalog(LiteratureRegistry(...))` は card の annotations にある game 比較 view を
読むだけで、取得・履歴・source schema の二重実装はしない。

2026-10-19 に下記一次資料の web view を再確認した。web view を原 artifact の保存 bytes
と混同しない。今回の全 card の content_sha256/retrieved_at は null、acquisition_status は
not_acquired のままである。取得日時を閲覧日の午前0時へ補完せず、権利や commit も推測しない。
viewing_history は閲覧の記録であり G03 による実 bytes 照合ではない。文書の schema 完成と
原資料取得の完了を分ける。未取得や未監査を方式性能の否定にしない。

## 原典群ごとの境界

| family | 原典・節 | 可視入力と game | 生成器・shadow label | Zoo との対応と不足 |
|---|---|---|---|---|
| DOMIAS | [PMLR206 paper](https://proceedings.mlr.press/v206/breugel23a/breugel23a.pdf) §2–3, Eq.2 | 固定 release、全属性 query、独立 reference から所属 score を構成 | 目的の生成器の再学習・内部情報は不要。攻撃用の所属 label を直接 score へ要求しない | 現在の KDE 比は estimator_adaptation。原論文の BNAF・前処理・評価全体の再現ではない |
| Gen-LRA | [v1](https://arxiv.org/html/2508.21146v1) Algorithm1 と [v2](https://arxiv.org/html/2508.21146v2) §2.2/§4.4/AppendixA.2 を別 card に保持 | release/query/reference、reference に query を追加する surrogate の局所尤度 | 対象 generator の呼出し権限と reference surrogate の fit を分ける。直接 score に真の所属 bit を渡さない | 固定 bandwidth の式対応と著者 pipeline は別。原著 code の locator/commit/bytes は未取得 |
| Anonymeter | [arXiv2211.10459v1](https://arxiv.org/html/2211.10459v1) §4–5 | singling_out/linkability/attribute_inference を独立 profile とし、control を伴う成功と risk を表す | synthetic data と対象の補助知識を使用。control の採点を worker 可視入力の承認へ読み替えない | 現在の Cup three-block Jaccard MIA 信号は project_original の別 game。元の三 risk の再現ではない |
| TAPAS | [arXiv2211.06550v1](https://arxiv.org/html/2211.06550v1) §3.1–3.4 | 補助人口又は別途宣言した exact-neighbor、固定標的の dataset-level membership | no/black/uncertain/white の4 profile を分ける。black では任意 dataset への既知 generator 呼出しと synthetic membership label が必要 | 現在の Zoo row-score learner は targeted set-feature API の単純な置換ではない。完全 author commit は未取得 |
| LiRA | [arXiv2112.03570v2](https://arxiv.org/html/2112.03570v2) §III–IV | classifier model の confidence、query と class label を使う model_mia | shadow classifier fit と、online の in/out bit 又は offline の exclusion を明示 | 固定合成表だけで model confidence がない条件は incomparable。release density を代用しない |

ここでの comparison_classification は、記録した Zoo 側の対応・差の区分である。
原論文そのものを Zoo 独自と呼ぶものではない。metadata の一致を原著準拠・性能・DP 保証と
表示しない。DOMIAS の原著比と実装の関係、Gen-LRA の代数的対応、Anonymeter の異なる game、
TAPAS の特徴表現差、LiRA の未接続状態をそのまま残す。

## 版・取得状態と次条件

- DOMIAS は [main evaluator](https://raw.githubusercontent.com/vanderschaarlab/DOMIAS/main/src/domias/evaluator.py)
  の web view と、指定 commit `9527dab320f9d41372e1f67e0d5c2b80becfdd61` の取得失敗を別 card にする。
  main の閲覧で指定 commit や loader/BNAF/helper 一式を取得したことにはしない。
- Gen-LRA は v1/v2 の別 ID と supersedes を持つ。著者原実装の場所が未確認なので、推測 URL の
  original_implementation card は作らない。paper card の次条件に locator/full commit/bytes の取得を残す。
- Anonymeter は従来の版未確定 PDF view を残し、今回の明示 v1 view を別 ID で関連付ける。
  [v1 submission metadata](https://arxiv.org/abs/2211.10459v1) は 2022-11-18 のため v1 card の year は 2022。
  従来の 2023 表記は版未確定の履歴 card に保持し、v1 の年へ転用しない。
  [inference v1.0.0](https://raw.githubusercontent.com/statice/anonymeter/v1.0.0/src/anonymeter/evaluators/inference_evaluator.py)
  と [linkability main](https://raw.githubusercontent.com/statice/anonymeter/main/src/anonymeter/evaluators/linkability_evaluator.py)
  等は同一 commit の実装と見なさない。evaluator/neighbors/stats と control サイズ補正を同じ版で取得する。
- TAPAS は [attacker knowledge main](https://raw.githubusercontent.com/alan-turing-institute/tapas/main/tapas/threat_models/attacker_knowledge.py)
  と set-classifier の閲覧記録を残す。完全 commit、全前処理、report の取得後に個別比較する。
- LiRA の原論文 footnote にある著者配布先は
  [mi_lira_2021 README](https://raw.githubusercontent.com/tensorflow/privacy/master/research/mi_lira_2021/README.md)。
  README の閲覧は train/scoring source 一式の取得ではない。失敗した旧 mi_lira URL を原 pin の証拠にしない。

`literature.*` と `literature.comparison.*` は未接続の研究・比較 catalog ID で、既存の method ID ではない。
実際の比較元は reviewed_symbols の path/symbol/hash で示す。この台帳は method 接続を追加・更新しない。新 family、追加文献、版、profile を登録でき、保持数を制限しない。
訂正は U07 の別 card ID と previous/supersedes によって旧 hash/未取得理由を保持する。

## 読取検証 API と全設定

manifest を明示的に読み、U07 reader に渡した後に `LiteratureCatalog` を作る。URL を探索しない。
各 annotation は family_id、catalog_ids、比較区分、実際に静的閲覧した local symbol/hash、
実装 card ID、不足と次条件、view 履歴と profiles を持つ。local hash は原典 bytes hash の代用ではない。

profile は profile_id/game/visible_inputs/background_visibility/generator_capabilities/
shadow_label_permissions/target_model_outputs/output_target/source_card_ids/note を全て持つ。
初期 manifest には DOMIAS、Gen-LRA v1/v2、Anonymeter 三 game、TAPAS 四知識、LiRA online/offline の
各宣言がある。必要 family の被覆チェックは文書検証に限り、catalog の将来の範囲を固定しない。

`assess(profile_id, available, requested_claim=...)` は game、可視入力、generator capabilities、
shadow label permissions、model outputs を個別に照合する。不一致は incomparable と理由を返す。
LiRA を release-only 条件へ割り当てると game_mismatch/target_model_outputs_required 等が残る。
一致でも permissions_match_metadata_only であり、実行許可ではない。
DOMIAS KDE を paper_pipeline_reproduction として要求すると比較 scope の不一致を残す。
全 pipeline 再現には別の原典・実装比較が必要である。

原資料の状態は同じ U07 registry.status へ問い合わせ、未取得・版未固定・権利不明を表示する。
source bytes の取得後もこの view だけで original_implementation_conformance_established、
pipeline_reproduction_claimed、method_connection_approved、performance_supported を True にしない。
元資料の忠実性、実行権限、performance/DP は別の監査・実験に属する。

新 metadata validator は計算 API や既定値を変更しない。追加 source を旧 run の lock へ当てはめず、
凍結 run は元 snapshot/環境で再開する。旧 artifact の推測補完・再署名・再採点を行わない。
