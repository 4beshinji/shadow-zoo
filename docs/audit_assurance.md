# 監査の保証五層と信頼主体

この G09-W01 は Zoo 独自の保証説明です。実装・文書・既存 test の静的対応を記録し、method の接続、学習、予測、採点、隔離 probe は実行しません。以下の「実装」は末尾の source 版で存在する API の意味であり、この文書から任意設定の実行承認は発行しません。

## 保証五層

五層は証拠を交換可能な強さ順に並べた認証階級ではありません。上の行の成功から下の行を導きません。E は親 evaluator / loader、W は生成・攻撃 worker、R は比較する人、P は配布者です。E は truth の作成・保管・採点を担う信頼主体で、独立した第三者であるとは自動認定しません。

| 層 | 主張・実装上の証拠 | 信頼する主体と未確認範囲 | 保証しないこと・追加で必要な証拠 | 入力権限 / game の接続 |
| --- | --- | --- | --- | --- |
| 1 hash / bytes | `MethodAudits.require` が選択した contract / review と申告 runtime source の hash を照合する。任意の明示的 v2 `reference_store` は選択原典の実 bytes を別照合する | E が実行する検証器、期待 digest を保持する者、許可した root と filesystem。申告外の依存、実メモリの変更、発行者の真偽は未確認 | 範囲内の drift 検出であり、正しい論文を選んだこと、人物独立性、意味の正しさは証明しない。期待値を事前に別主体が保管する証拠、必要なら署名・ACL・時刻の別設計が必要 | [版別の範囲](#版別の範囲)、[権限と封印](#入力権限と封印) |
| 2 reviewer / 発行主体 | v1 の非空比較文、v2 の semantic item / `comparison_status` / verdict は人の比較判断の申告を受理する | R が原典と実装・設定を実際に比較し、E / P がその判断と許可を正しく結ぶことを信頼する。氏名・所属・独立性の認証は未実装 | hash や review ID は誰が独立に比較したかを証明しない。担当者・利益関係・レビュー対象・判断日・保管権限の別証拠が必要。署名基盤の新設は本単位の必須実装ではない | [信頼モデル](trust_model.md) の actor / expected anchor、[負例](#形式受理と人の却下) |
| 3 原著忠実性 | 原論文、原実装又は Zoo 独自 spec の版と bytes、対象 symbol と呼出先、全具体 setting の比較。数式・前処理・fit/predict role・尺度・ties・fallback・依存・相違を記録する | R が引用の関連性と比較内容を判断する。metadata の完備又は取得 bytes の一致から比較の真実性を機械認定しない | 一部推定器の適応を原著 pipeline 全再現へ読み替えない。未解決の数値/backend/lifecycle/interface は質問を固定した動的証拠と再レビューが必要。未取得資材を別 algorithm で埋めない | [三分類](method_claim_scope.md)、[setting と run](method_audit.md)、[configured setting](external_settings.md) |
| 4 科学的有効性 / 性能 | 独立確認の設計・実測・支持単位・推定対象・不確実性を別 evidence として提示する。監査 receipt の `scientific_performance_claim` は `None` | E と研究者による対象人口 / corpus / split / calibration / disclosure history の正しい申告と採点を信頼する。実人物や独立人口の同一性は ID / seed / hash から分からない | accepted review、fixture、AUROC 一値から一般化、優位性、公式得点を認定しない。固定 corpus 条件付きの結果と独立 corpus の確認を区別し、事前固定した一次比較と必要な実測を追加する | [主張契約](study_contracts.md)、[権限と封印](#入力権限と封印) |
| 5 形式 privacy | runner の report と一部生成 metadata の `formal_privacy_guarantee` は `None`。別の DP 機構には隣接関係、保護単位、機構と乱数の仮定、証明、合成会計及び実装適合の証拠が必要 | 数学的証明を審査する人と、その仮定・実装・データ来歴を結ぶ責任者を信頼する | 攻撃失敗、低 AUROC、処理 control、rounding、hash、監査成功は DP 証明ではない。一般の処理に epsilon を割り当てない | [主張契約の formal_guarantee](study_contracts.md)、[出力 field](#既存の非主張-field) |

T01 の `bytes_integrity / creator_authenticity / evaluation_independence / source_dependency_closure / computation_correctness` は別の五つの claim 次元です。本表の reviewer・原著忠実性・性能・形式 privacy と一対一対応させず、必要な次元と証拠を併記します。[trust_model.md](trust_model.md) が actor と外部期待 anchor の補助説明です。

## 既存の非主張 field

JSON では下記の Python `None` は `null` です。field がないことと `null` は区別します。新 field を旧 receipt へ加えたり、値を成功 flag へ変えたりしません。

| 出力 / writer | 保持する値 | この文書の確認範囲 |
| --- | --- | --- |
| v1 audit receipt / `MethodAudits._require_v1` | `scientific_performance_claim: None` | `tests/test_method_audit.py::test_original_comparison_receipt`、`test_snapshot_legacy_digest_receipt_and_repeated_require`、`test_explicit_v1_schema_keeps_complete_legacy_receipt` の定義を静的照合 |
| v2 audit receipt / `MethodAudits._require_v2` | `scientific_performance_claim: None`, `method_execution_approved: False`。初期値 `reference_bytes_verified: False` | `tests/test_method_audit_v2.py::test_v2_declared_profiles_are_usable_metadata_only` と実 writer。実 bytes の明示照合後も実行承認と性能主張へ変わらない |
| runner membership report / `runner.score` | `formal_privacy_guarantee: None`, `official_score: False`, `external_submission: False`, `physical_people_identity_verified: False`, `independent_population_draws: False` | 対象 report の dict を静的照合。AIA 等への delegation を一律にこの dict と同一視しない |
| generalization report / `generalization.score`、configured generation metadata / `methods.configured.generate_context` | 各 `formal_privacy_guarantee: None` | それぞれの writer の field を静的照合。audit receipt にこの field が存在するとは主張しない |

既存 test の定義を読む証拠は `test_defined` です。この単位で pytest を実行した証拠ではありません。元票の「後日 `test_method_audit.py` を uv runner で確認」は、対応 source / 設定を再固定した後の実行条件として残します。数値出力・API・receipt の変更はありません。

## 版別の範囲

| 版 / 操作 | 保証する範囲と残る条件 |
| --- | --- |
| 修理前 v1 | caller が渡す dict を不変に保つ前提の歴史版。後のコピー保護を古い source / receipt に遡及しない。旧 run は記録した source snapshot と環境で再生する |
| 今回照合した v1 / v2 `MethodAudits` | constructor の `deepcopy`、private snapshot と cached digest、公開 `document/methods/reviews` の detached copy、公開 `root/digest` の setter 不在。caller の元 dict や公開 copy の変更では当該 object の require 判定を再束縛しない。`_document/_reviews/_root` 等の private 属性に同一 process の Python が触ることや monkeypatch を隔離する仕組みではない |
| v1 canonical digest | `json.dumps(document, sort_keys=True, allow_nan=False).encode()` の既存形式。default escaping / separators を維持し、末尾 newline を足さない。digest は文書内容を束縛し、絶対 root と呼出者の filesystem 権限は含まない。同文書が別の許可 root にあること自体を認証しない |
| v1 source 照合 | 選択 review の宣言 runtime path と bytes を検査する。legacy の resolve / read による照合を、攻撃的 filesystem 競合に対する descriptor 保持や全 dependency closure の証明へ拡張しない |
| v2 metadata | `audit_contracts.parse_v2_document/require_review` と `MethodAudits.require(..., required_schema="v2")`。paper / original implementation / original spec と semantic items の宣言を検査する。v1 の accepted を自動移行しない。`admission_scope=source_bound_metadata_only` は全 method 実行の admission ではない |
| v2 + G03 原典 bytes | 実際の canonical `ReferenceArtifacts` instance を明示する別入口。許可 root、regular file、symlink / descriptor / length / hash / 読取前後の identity を検査する。`reference_bytes_verified=True`、`admission_scope=source_and_reference_bytes_bound_metadata` でも `method_execution_approved=False`。発行者認証と比較文の真実性は別 |
| T04 の現 runtime manifest | `RuntimeManifest`、`verify_runtime_manifest`、`capture_runtime_manifest/restore_runtime_manifest` は申告 physical bytes / layout の照合と新しい root へのコピー。import・実行・新規 package install はしない。`verify_physical_runtime` は loaded physical origin を観測するが `namespace_coverage_verified=False`, `in_memory_code_authenticated=False`, `stdlib_closure_verified=False`, `native_libraries_loaded_verified=False`。`verify_loaded_runtime` は未分類 namespace を拒否する別 wrapper で、全 live state の正しさを証明しない |
| G01 / G05 の未完了接続 | 採取した root の `backend_contract` は importable service function と宣言 helper file を収集する。private 開発中の live function / globals / state guard 又は `AuditedRuntimeClosure` の合成検証を、現 `MethodAudits.require` に統合済みとは扱わない。完全な実 stack / namespace / state / observer と正本 provider の最終 source review・独立 review・接続 fixture が次条件。T04 physical evidence で代用しない |

current_delta の旧 `method_audit.py` hash は歴史証拠です。末尾の今回 hash は別採取版です。旧文書の「v2 将来設計」「root/digest 代入可能」等はその記録版の説明であり、現在の source API は上表で区別します。元文書を上書きして過去の保証を強めません。source が変われば、同じ式でも新 bytes と全具体設定の再比較を要します。

## 入力権限と封印

| 境界 | 実装の対応 | 残る信頼 / 次の証拠 |
| --- | --- | --- |
| game / setting | [method_audit.md](method_audit.md) の schema / task / profile / backend / preprocessing / seed policy。AIA の known query columns と hidden target を分ける。原典の game と Zoo の入力権限を比較する | input role 名だけで入力が実際に公知・許可済みとは証明しない。owner の許可、来歴、dataset / model state / worker に見える bytes を別確認 |
| generator / attack | `runner.prepare` が generator へ member/background、attack へ background と query を渡す。`worker.compute` の generator と predict の引数を区別する。AIA の query は宣言列への射影。generator は full member/background を受ける | E / loader は private truth を持つ。worker に truth 引数を渡さないことと E 自身が truth を見ないことを混同しない。汎用 Python に対するアクセス制御は別 |
| 調整 / 確認 | `runner._verified_predictions` が coverage・plan・入力出力 refs・query alignment と要求した隔離 receipt を検査し、calibrate / score がそれを先に呼ぶ。確認 truth の採点より前に予測 seal を確定する | fit / selection の許可 label と確認 truth の権限を区別する。予測後の開示や選択履歴は研究者の宣言と別の evidence が必要。local seal は外部時刻証明ではない |
| run lock / resumption | `runner.prepare` は config/source/environment/adapter の変更を拒否し、新 run を要求する。`execution.exclusive_run` は同 root への協調 invocation を flock で排他。local plan / predict anchor と期待 digest を照合する | flock は reviewer / 発行者の認証や非協調 actor の制御ではない。攻撃者が期待 anchor も再計算できる状況に耐えるには、別主体が前もって保持した期待参照が必要。古い source / checkpoint / receipt / anchor を更新して通さない |
| 通常実行 / OS | default `function_arguments_only` は引数分離。fresh process のみで OS 隔離とはしない。明示 `bubblewrap` は worker の readonly allowlist、network / PID namespace 等を要求し、probe / invocation 失敗時に通常実行へ黙って切替えない | kernel、bwrap binary、filesystem 管理者、E / loader / evaluator を信頼する。親を含む任意コード隔離、side channel 排除、科学的正しさ、DP は保証しない。今回 probe を実行しておらず、host 上の実利用可能性は未確認 |

現在又は将来の K、学習済み資材、外部 service を role 名から許可しません。実 bytes・cutoff・terms・抽出・公開権限・fit/predict role を正本契約と接続 review に束縛し、不足は理由と次条件を残します。研究 catalog は開いたまま、開いた評価 batch の入力と仮説だけを固定します。新機構の検討・開発を既存機構の性能不成立待ちにはしません。

## 形式受理と人の却下

次の N1 / N2 は実 method や論文の評価ではなく、閉じた人工 metadata の反例です。外部取得、`MethodAudits.require`、method callback、学習・採点をこの例で実行しません。formal-pass は「残りの構造・hash・status 要件も満たす場合に、その検査だけでは虚偽を識別できない」という静的帰結で、今回の実行成功 receipt ではありません。

| ID | 固定入力 | 形式上の検査で分かること | 独立した意味 oracle / 人の判断 |
| --- | --- | --- | --- |
| N1 | 人工 spec `output = input + 1`、人工実装 `return input - 1`、非空比較文 `同じ式である`。両方の locator と正しい各 bytes hash、accepted verdict / static / dynamic 宣言を与える。他の必須 metadata も完備すると仮定 | v1 の比較文は非空であり locator/hash があり得る。真の数式同値を検証する実装ではないので、この虚偽だけを理由に形式拒否する保証はない | 入力 0 の spec は 1、実装は -1。等価主張は false。R は却下し、適応又は相違の説明と設定別再レビューを要求する |
| N2 | 期待する原典 `topic=A` に対し、別の人工文書 bytes `topic=B\n` とその実 SHA-256 を宣言し、locator の非空条件等を満たす。他の必須 metadata も完備すると仮定 | その bytes と宣言 hash の一致は検査できる。v2 + store でも宣言した別文書の取得 bytes 一致と関連性判断は別。origin の宣言型をそろえても科学的関連性は生まれない | 原典の主題が違うため R は却下する。正しい hash のままなので、hash を変えるだけの修理は不十分。実際の関連原典を取得し、式・役割・版を比較する |

N1 は静的な整数の手計算、N2 は literal bytes の SHA 計算のみを有限検証します。人の却下という期待値は metadata を検査して作った approval ではなく、上記の不一致を先に固定した判断です。

## 既存拒否と証拠の読み方

`test_missing_or_changed_audit_stops` の contract / dynamic / static / verdict / reference / locator / review / duplicate / source / escape / unknown の既存拒否を弱めません。snapshot の caller / public copy 変更、root の公開再代入、読取後の原文書置換、receipt の変更を扱う test 定義もそのままです。v2 は semantic item 不足・未取得原典・不適合 schema 等を拒否し、G03 は未取得 / root escape / symlink / 不一致 bytes を拒否します。拒否することと原著忠実性・性能を人が認めることは別です。

package の順序は [主張契約](study_contracts.md) と [三分類](method_claim_scope.md) を先に参照し、W01 の claim 軸と W03 の evidence 層にこの保証 view を付けるものです。source_static / test_defined / execution_observed / empirical_confirmed / planned を別に保持し、未実施 command を実行済みへ変えません。G09 は R10 / X05 / X08 / X10 等の adapter・workflow やその局所依存を完了させません。全 ordered step と原票・current_delta の対応は別添の全項 mapping に保存します。公開 claim は manuscript 担当とこの範囲をそろえ、DP 契約は独立の証明条件を参照します。

## 静的照合版

以下はこの文書が比較した source bytes の識別子です。hash はこの文書の人による判断を認証しません。採取後の shared tree の変更に旧 hash の承認を転用せず、新 source review を行います。`runner.source_files` が収集するのは package の Python `*.py` と申告 adapter / helper source であり、通常の文書はその収集対象外です。文書だけの変更が必ず native run の `source_contract` を変えたり再開を拒否させたりするとは主張しません。full project / doc snapshot は文書変更を反映し、README を readme にする配布物では METADATA / wheel bytes も変わり得ます。実際の再開可否は当該 runner が比較する config / source / environment / adapter と artifact の一致で決まり、古い root を新しい source に合わせて更新しません。

| source / 対象 symbol | SHA-256 |
| --- | --- |
| `method_audit.py`（上記各節の対象） | `059397e7314197158eb9855f8fd7d01e59acd68142aa3981554b7fbd0e2f2535` |
| `audit_contracts.py`（上記各節の対象） | `5456ab7de126df6b37fd108055157aff023b98ee545b91d8256cc8838dda1ca9` |
| `audit_sources.py`（上記各節の対象） | `ab5146dc29ebe4788ac5da48c082f0a1443840ea25ccd1ee664c30e8025f6292` |
| `runtime_manifest.py`（上記各節の対象） | `b8ffe379040c55994eb5236d03762531d8e56975d2af6d2c29026ca826572ebc` |
| `contracts.py`（上記各節の対象） | `7534215476d667fb2bc023683d26f7b13111bf8d1a3997e4d770797350d2e805` |
| `runner.py`（上記各節の対象） | `bf00c7a2add4586fd24a9bd5417b64e4cd392fce3ee7719cd009e47931948e9c` |
| `execution.py`（上記各節の対象） | `11fab28183af4d2dc4a8ec2bf5a286d6f07098b1ad131ab3bfc32e8862f63ab6` |
| `isolation.py`（上記各節の対象） | `ad3b87230686e9ce921b428f41ffad31d77da81fabe94e068cbd59f07eeda4ee` |
| `worker.py`（上記各節の対象） | `4f5686a1d8bf062bd3f7abeaf056d4e7e0c473bf5e408bd30e60a92edd5fd2cf` |
| `generalization.py`（上記各節の対象） | `a6cc2d80cd837f35742cf19bd72972ddb85b8b95664c64ad79d31e99418e876d` |
| `methods/backends.py`（上記各節の対象） | `e095ba869e8cd485f8bfe514b1efc504d0434036cdee09d4e068eb90a35011c1` |
| `methods/configured.py`（上記各節の対象） | `f4b58b6ccb3fda70ab5220d70a460a05c5b6e8999682ba306984472154becae8` |
| `study_contract.py`（上記各節の対象） | `66acde33cbfa77d17d0ee4221d7cb9bf3db7231239095b3de555032dd48d7e8f` |

G09 の有限 metadata 検証、全原票 mapping、dirty prefix 保全と patch は private handoff の証拠です。ここには新たな performance / formal privacy / method-execution approval を含めません。
