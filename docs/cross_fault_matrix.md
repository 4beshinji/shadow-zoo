# Cross fault matrix

F10-W01 の Zoo 独自受入仕様。原 `themes/F.json` の F10 全文、修正済レビュー、
WP-pipeline_seals-02 の段階契約を根拠とする。外部論文の再現ではない。
この文書は静的 protocol であり、以下の fault injection・計算・テストは未実行である。
既存 test 名は実ソース内での存在と読解を示し、今回の PASS を意味しない。
F10-W02 の実装、他 work、package 全体の完了は認定しない。

## 観測語彙と有効性対照

`C_cal` / `C_score` は confirmation task/cell 内の `runner.calibrate` /
`runner.score` が truth ref に対して呼ぶ **`store.verified_json` の呼出し数**。
開始/終了/成功/失敗、caller/task/cell/root/ref/split をログへ残す。
calibrate は fit/calibration、score は evaluation の truth を対象にする。
`D_cal` / `D_score` は development の同じ呼出しを別に数える。
`verified_json` で prediction や seal を読むことは truth 件数ではない。
呼出試行数と成功 parse 数を別 field にし、hash 拒否した truth 呼出しを隠さない。

prepare が truth を作成・保存する行為、resume の byte hash 検証は `B_hash` 等の
byte I/O として別計数する。trusted controller は truth を構成できるため、これは
OS 隔離の証明ではない。現 `verified_json` は verify 後 read_json の二読経路であり、
別 API の single-capture 性質をこの reader に付与しない。

zero は明記した入口と counter 開始点以降だけの期待値である。cross resume の
search は development 採点を再訪できる。既に完了した確認 score や development
prefix を消して「全 truth 0」としない。例外後の新しい後続 event 0 と区別する。

全 row は、同じ schema・params・source bytes・seed・entry・until の変更前 control
を独立した私有 root で受理し、狙う境界への到達を確認してから一要素を変える。
例外の型だけでなく、最初の symbol、message、event prefix が一致しなければ不合格。
別の不正 config/hash で偶然止まった case はその row の成功にならない。

| control | 有効な元 fixture と必要到達点 |
|---|---|
| C-fresh / C-prepare / C-search / C-completed | 自己完結 synthetic fixed/BO campaign。元 config を validate、各 until を成功させてから copy。既存 `campaign_fixture` は参照仕様として使い、新 test 間短名 import は増やさない。 |
| C-before-prepare/search/predict | 上の正常 campaign に event handshake を一つだけ置く。対応 stage の一 task が完了していないこと、他 task が到達したことを確認する。 |
| C-CSV-prepare | CSV provenance を明示した自己完結 fixture と source/package copy。元 CSV を読み prepare が成功した copy だけを変更する。workspace source を test から書換えない。 |
| L-selection | 正常 task-local selection body + anchor。direct `_selection` の正常読取を確認。 |
| L-predict / L-calibration | 正常 runner root を until=predict / calibration 完了まで作る。fresh calibration/score control で正の truth 呼出しを実測し、cache による 0 で fault を隠さない。 |
| L-receipt / L-leaf-no-receipt | receipt lookup 直前、又は leaf 後 receipt 前の指定 hook で得た private copy。完成 stage seal の先行 hash 拒否と混ぜない。 |
| C-boundary | 正常 campaign を各境界で一回だけ止める hook。注入なし完走と同条件再開を対照にする。 |
| L-predict-diagnostic | 正常 L-predict の別 copy。変更対象以外の意味と元期待 plan を固定し、test 内だけで局所 ref/anchor を再生成する。 |
| Q-oracle | test-only score adapter は許可 query の一列から一意に定まる既知 score を返す。元行順の手書き期待配列が成功する control を先に置く。 |

具体 fixture 台帳: 現 `campaign_fixture` は local BO と distance fixed の二 task、
同一 synthetic schema `amount,age,region`、member 4/background 8、fit/calibration/
evaluation 各 1 fold、rare=null、target_fpr=.01、partition_seeds=[71]、
processing_seeds=[81]、development dataset seed=26101201、confirmation は +100。
BO neighbors=[1,2,3]、initial_indices=[0,2]、trial_count=3、linear transform、
length_scale=[.3]、signal_variance=.04、noise_floor=.0001、improvement_margin=.001。
fixed は distance baseline/attack、parameter_axes=[]、BO は local_influence と
numeric_rounding の既存 test-only audit fixture に由来する。
今後 F10-W02 では原レビューの反復を明示する自己完結版を用い、例として
partition_seeds=[71,72] と processing_seeds=[81,82] を宣言する。
これは現在の一 seed fixture を実行したとの主張ではない。seed が違うことだけで
独立人口とせず、実 source IDs の dev/confirmation 非交差を prepare control で確認する。
全構成の audit は test-only。新しい bytes と設定は実行前に fresh source-bound review を要する。

## 保持条件

`P`: mutation 対象以外の既存 leaf/receipt/seal/lock bytes と hash を保持し、破損した
対象も自動修復・上書きしない。新しい calibration/report seal は不正経路で作らない。
`R`: 成功 receipt がある task は fresh compute 0。receipt 前は決定的再計算を許し、
同 bytes を再利用する。異 bytes は immutable conflict。成功 leaf/receipt/predict seal
を保存し、task 行の重複、無関係 artifact の削除を認めない。
`D`: 正常 fixture は別 root に保持。再 seal 診断 copy のみ改変し、元の外部 expected
anchor は付け替えない。状態ログ・実行時間・status は動き得るため全 file/mtime 一致は
要求せず、保全対象 payload/ref を列挙して byte 比較する。

## ID 付き fault case

各 row の observed exception/readcount/event/artifact hash は未取得（null）。
以下は予測された契約であり、最初の失敗を実行で確認した記録ではない。

### F10-S01 — regular

- 正常対照: `L-selection`。変更一要素: task selection.json 本体1byte、旧anchor保持。
- 入口: `cross._selection`。最初の層: runner._read_seal → artifacts.verify。
- 期待例外/診断: `ValueError: Artifact hash mismatch: selection.json`。
- truth: 当該入口以降 C_cal=C_score=D_cal=D_score=0。B_hashは別。 後続 event: 最初の拒否後、この呼出しの後続compute/calibrate/score開始0。
- 保持: `P`。担当: F10-W02。状態: **未実行**。

### F10-S02 — regular

- 正常対照: `C-search`。変更一要素: global selections.json 本体だけ{}へ。
- 入口: `cross.run resume`。最初の層: search再dispatch後 _seal → artifacts.publish。
- 期待例外/診断: `ValueError: Immutable artifact differs: selections.json`。
- truth: 当該入口以降 C_cal=C_score=0。D prefixは別記録。 後続 event: 確認generate/predict/calibrate/score開始0。D prefixを0としない。
- 保持: `P`。担当: F10-W02。状態: **未実行**。

### F10-A01 — regular

- 正常対照: `C-prepare`。変更一要素: caller campaign anchorだけ別digestへ。
- 入口: `cross.run(anchor=wrong)`。最初の層: campaign.lock caller照合、_dispatch前。
- 期待例外/診断: `ValueError: Caller campaign anchor differs`。
- truth: 当該入口以降 C_cal=C_score=D_cal=D_score=0。B_hashは別。 後続 event: 最初の拒否後、この呼出しの後続compute/calibrate/score開始0。
- 保持: `P`。担当: F10-W02（既存関連T3）。状態: **未実行**。

### F10-A02 — regular

- 正常対照: `L-selection`。変更一要素: selection.json.anchor.json のsha256だけ別digestへ。
- 入口: `cross._selection`。最初の層: runner._read_seal → artifacts.verify。
- 期待例外/診断: `ValueError: Artifact hash mismatch: selection.json`。
- truth: 当該入口以降 C_cal=C_score=D_cal=D_score=0。B_hashは別。 後続 event: 最初の拒否後、この呼出しの後続compute/calibrate/score開始0。
- 保持: `P`。担当: F10-W02。状態: **未実行**。

### F10-P01 — regular

- 正常対照: `L-predict`。変更一要素: prediction leaf 1byte、receipt/seal旧ref保持。
- 入口: `runner.calibrate`。最初の層: _verified_predictions receipt outputs hash。
- 期待例外/診断: `ValueError: Artifact hash mismatch: <changed relative path>`。
- truth: 当該入口以降 C_cal=C_score=D_cal=D_score=0。B_hashは別。 後続 event: 最初の拒否後、この呼出しの後続compute/calibrate/score開始0。
- 保持: `P`。担当: F10-W02（既存T4を再利用）。状態: **未実行**。

### F10-P02 — regular

- 正常対照: `L-calibration`。変更一要素: prediction leaf 1byte、receipt/seal旧ref保持。
- 入口: `runner.score`。最初の層: _verified_predictions receipt outputs hash。
- 期待例外/診断: `ValueError: Artifact hash mismatch: <changed relative path>`。
- truth: 当該入口以降 C_cal=C_score=D_cal=D_score=0。B_hashは別。 後続 event: 最初の拒否後、この呼出しの後続compute/calibrate/score開始0。
- 保持: `P`。担当: F10-W02。状態: **未実行**。

### F10-P03 — regular

- 正常対照: `L-predict`。変更一要素: prediction leaf 1byte、receipt/seal旧ref保持。
- 入口: `runner.run(until=predict) resume`。最初の層: _stage → _receipt outputs hash。
- 期待例外/診断: `ValueError: Artifact hash mismatch: <changed relative path>`。
- truth: 当該入口以降 C_cal=C_score=D_cal=D_score=0。B_hashは別。 後続 event: 最初の拒否後、この呼出しの後続compute/calibrate/score開始0。
- 保持: `P`。担当: F04-W01/F10-W02。状態: **未実行**。

### F10-C01 — regular

- 正常対照: `C-CSV-prepare`。変更一要素: copy内package source一file 1byte。
- 入口: `cross.run resume`。最初の層: 新source/input refs → campaign.lock immutable publish、_dispatch前。
- 期待例外/診断: `ValueError: Immutable artifact differs: campaign.lock.json`。
- truth: 当該入口以降 C_cal=C_score=D_cal=D_score=0。B_hashは別。 後続 event: 最初の拒否後、この呼出しの後続compute/calibrate/score開始0。
- 保持: `P`。担当: F10-W02（関連T5、同一cross fixtureは予定）。状態: **未実行**。

### F10-C02 — regular

- 正常対照: `C-CSV-prepare`。変更一要素: copy内source CSV一cell、同locator。
- 入口: `cross.run resume`。最初の層: 新source/input refs → campaign.lock immutable publish、_dispatch前。
- 期待例外/診断: `ValueError: Immutable artifact differs: campaign.lock.json`。
- truth: 当該入口以降 C_cal=C_score=D_cal=D_score=0。B_hashは別。 後続 event: 最初の拒否後、この呼出しの後続compute/calibrate/score開始0。
- 保持: `P`。担当: F10-W02（関連T5、同一cross fixtureは予定）。状態: **未実行**。

### F10-M01 — regular

- 正常対照: `C-fresh`。変更一要素: 一taskの両roleのtarget_fprだけ同じ別値へ。
- 入口: `cross.validate_config`。最初の層: dataset×role assignment照合。
- 期待例外/診断: `ValueError: A dataset's tasks must share source, split, seed and scoring contracts`。
- truth: 当該入口以降 C_cal=C_score=D_cal=D_score=0。B_hashは別。 後続 event: output作成/dispatch開始0。
- 保持: `P`。担当: F10-W02（既存T2を再利用）。状態: **未実行**。
- 境界: 一roleだけの差は別のrole不整合errorを先に起こすため、このcaseの代用不可。

### F10-M02 — regular

- 正常対照: `C-fresh`。変更一要素: 一taskの両roleのpartition_seedsだけ同じ別値へ。
- 入口: `cross.validate_config`。最初の層: dataset×role assignment照合。
- 期待例外/診断: `ValueError: A dataset's tasks must share source, split, seed and scoring contracts`。
- truth: 当該入口以降 C_cal=C_score=D_cal=D_score=0。B_hashは別。 後続 event: output作成/dispatch開始0。
- 保持: `P`。担当: F10-W02（既存T2を再利用）。状態: **未実行**。
- 境界: 一roleだけの差は別のrole不整合errorを先に起こすため、このcaseの代用不可。

### F10-U01 — regular

- 正常対照: `C-prepare`。変更一要素: 全task両roleのtarget_fprを同じ別値へ。
- 入口: `cross.run(changed, oldroot, anchor=original)`。最初の層: mixed/role preflight通過後 campaign.lock immutable publish。
- 期待例外/診断: `ValueError: Immutable artifact differs: campaign.lock.json`。
- truth: 当該入口以降 C_cal=C_score=D_cal=D_score=0。B_hashは別。 後続 event: 最初の拒否後、この呼出しの後続compute/calibrate/score開始0。
- 保持: `P`。担当: F10-W02。状態: **未実行**。
- 境界: 新config単独のvalidate成功も対照に含む。旧caller anchorは旧lockに正しく一致。

### F10-U02 — regular

- 正常対照: `C-prepare`。変更一要素: 全task両roleのpartition_seedsを同じ別値へ。
- 入口: `cross.run(changed, oldroot, anchor=original)`。最初の層: mixed/role preflight通過後 campaign.lock immutable publish。
- 期待例外/診断: `ValueError: Immutable artifact differs: campaign.lock.json`。
- truth: 当該入口以降 C_cal=C_score=D_cal=D_score=0。B_hashは別。 後続 event: 最初の拒否後、この呼出しの後続compute/calibrate/score開始0。
- 保持: `P`。担当: F10-W02。状態: **未実行**。
- 境界: 新config単独のvalidate成功も対照に含む。旧caller anchorは旧lockに正しく一致。

### F10-D01 — delay

- 正常対照: `C-before-prepare`。変更一要素: prepare一taskの完了eventだけ保留。
- 入口: `cross.run → _dispatch`。最初の層: 全task結果待ちのbarrier（拒否ではない）。
- 期待例外/診断: `None: event待機→解放後完了`。
- truth: 当該入口以降 C_cal=C_score=0。D prefixは別記録。 後続 event: global prepared seal/search開始0
- 保持: `P`。担当: F01-W02（既存T1/T6正常barrierから拡張）。状態: **未実行**。
- 境界: sleep時間を合否にせずevent handshake。解放後正常同config再開対照。

### F10-D02 — delay

- 正常対照: `C-before-search`。変更一要素: search一taskの完了eventだけ保留。
- 入口: `cross.run → _dispatch`。最初の層: 全task結果待ちのbarrier（拒否ではない）。
- 期待例外/診断: `None: event待機→解放後完了`。
- truth: 当該入口以降 C_cal=C_score=0。D prefixは別記録。 後続 event: global selections seal/確認generate/predict開始0
- 保持: `P`。担当: F01-W02（既存T1/T6正常barrierから拡張）。状態: **未実行**。
- 境界: sleep時間を合否にせずevent handshake。解放後正常同config再開対照。

### F10-D03 — delay

- 正常対照: `C-before-predict`。変更一要素: predict一taskの完了eventだけ保留。
- 入口: `cross.run → _dispatch`。最初の層: 全task結果待ちのbarrier（拒否ではない）。
- 期待例外/診断: `None: event待機→解放後完了`。
- truth: 当該入口以降 C_cal=C_score=0。D prefixは別記録。 後続 event: global confirmation predictions seal/C_cal/C_score開始0
- 保持: `P`。担当: F01-W02（既存T1/T6正常barrierから拡張）。状態: **未実行**。
- 境界: sleep時間を合否にせずevent handshake。解放後正常同config再開対照。

### F10-R01 — regular

- 正常対照: `C-boundary`。変更一要素: prediction leaf publish後/receipt前 で一回だけ中断。
- 入口: `runner._stage.publish / cross._dispatch.publish / cross.run`。最初の層: 指定hookに到達した注入例外、別のpreflight失敗では不可。
- 期待例外/診断: `RuntimeError: injected:<case-id>（test専用）`。
- truth: 中断前のC/D既読prefixを記録し、停止後追加read0。R04は既読C_scoreを消さない。 後続 event: 最初の拒否後、この呼出しの後続compute/calibrate/score開始0。 再開は成功receipt fresh compute0、receipt前は決定的再compute可。
- 保持: `R`。担当: F04-W01/F10-W02（既存T7/T8関連）。状態: **未実行**。

### F10-R02 — regular

- 正常対照: `C-boundary`。変更一要素: receipt publish後/completed map登録前 で一回だけ中断。
- 入口: `runner._stage.publish / cross._dispatch.publish / cross.run`。最初の層: 指定hookに到達した注入例外、別のpreflight失敗では不可。
- 期待例外/診断: `RuntimeError: injected:<case-id>（test専用）`。
- truth: 中断前のC/D既読prefixを記録し、停止後追加read0。R04は既読C_scoreを消さない。 後続 event: 最初の拒否後、この呼出しの後続compute/calibrate/score開始0。 再開は成功receipt fresh compute0、receipt前は決定的再compute可。
- 保持: `R`。担当: F04-W01/F10-W02（既存T7/T8関連）。状態: **未実行**。

### F10-R03 — regular

- 正常対照: `C-boundary`。変更一要素: 全local stage receipt後/global seal前 で一回だけ中断。
- 入口: `runner._stage.publish / cross._dispatch.publish / cross.run`。最初の層: 指定hookに到達した注入例外、別のpreflight失敗では不可。
- 期待例外/診断: `RuntimeError: injected:<case-id>（test専用）`。
- truth: 中断前のC/D既読prefixを記録し、停止後追加read0。R04は既読C_scoreを消さない。 後続 event: 最初の拒否後、この呼出しの後続compute/calibrate/score開始0。 再開は成功receipt fresh compute0、receipt前は決定的再compute可。
- 保持: `R`。担当: F04-W01/F10-W02（既存T7/T8関連）。状態: **未実行**。

### F10-R04 — regular

- 正常対照: `C-boundary`。変更一要素: 最初の確認score task publish後/残task前 で一回だけ中断。
- 入口: `runner._stage.publish / cross._dispatch.publish / cross.run`。最初の層: 指定hookに到達した注入例外、別のpreflight失敗では不可。
- 期待例外/診断: `RuntimeError: injected:<case-id>（test専用）`。
- truth: 中断前のC/D既読prefixを記録し、停止後追加read0。R04は既読C_scoreを消さない。 後続 event: 最初の拒否後、この呼出しの後続compute/calibrate/score開始0。 再開は成功receipt fresh compute0、receipt前は決定的再compute可。
- 保持: `R`。担当: F04-W01/F10-W02（既存T7/T8関連）。状態: **未実行**。

### F10-R05 — regular

- 正常対照: `L-receipt`。変更一要素: 未seal又はreceipt lookup直前copyのreceipt key一field。
- 入口: `runner._receipt direct / _stage resume`。最初の層: _receipt key/inputs比較。
- 期待例外/診断: `ValueError: Task receipt contract differs`。
- truth: 当該入口以降 C_cal=C_score=D_cal=D_score=0。B_hashは別。 後続 event: 最初の拒否後、この呼出しの後続compute/calibrate/score開始0。
- 保持: `P`。担当: F04-W01。状態: **未実行**。
- 境界: 完成stage sealを先に検証する入口ならhashが先。このrowはlookup入口を固定。

### F10-R06 — regular

- 正常対照: `L-receipt`。変更一要素: 未seal又はreceipt lookup直前copyのreceipt inputs一field。
- 入口: `runner._receipt direct / _stage resume`。最初の層: _receipt key/inputs比較。
- 期待例外/診断: `ValueError: Task receipt contract differs`。
- truth: 当該入口以降 C_cal=C_score=D_cal=D_score=0。B_hashは別。 後続 event: 最初の拒否後、この呼出しの後続compute/calibrate/score開始0。
- 保持: `P`。担当: F04-W01。状態: **未実行**。
- 境界: 完成stage sealを先に検証する入口ならhashが先。このrowはlookup入口を固定。

### F10-R07 — regular

- 正常対照: `L-receipt`。変更一要素: receipt参照output leafだけ変更。
- 入口: `runner._receipt direct`。最初の層: _receipt → artifacts.verify outputs。
- 期待例外/診断: `ValueError: Artifact hash mismatch: <changed relative path>`。
- truth: 当該入口以降 C_cal=C_score=D_cal=D_score=0。B_hashは別。 後続 event: 最初の拒否後、この呼出しの後続compute/calibrate/score開始0。
- 保持: `P`。担当: F04-W01。状態: **未実行**。

### F10-R08 — regular

- 正常対照: `L-leaf-no-receipt`。変更一要素: retry compute結果だけ別byteへ。
- 入口: `runner._stage resume`。最初の層: 再compute後 artifacts.publish既存leaf比較。
- 期待例外/診断: `ValueError: Immutable artifact differs: <existing leaf>`。
- truth: 当該入口以降 C_cal=C_score=D_cal=D_score=0。B_hashは別。 後続 event: 最初の拒否後、この呼出しの後続compute/calibrate/score開始0。
- 保持: `R`。担当: F04-W01。状態: **未実行**。
- 境界: 元retryは同byteなら成功する対照。receiptを手動削除して正常修復したとはしない。

### F10-Q01 — regular

- 正常対照: `L-predict`。変更一要素: prediction.query_ids 順序だけ逆転、旧ref保持。
- 入口: `runner.calibrate`。最初の層: _verified_predictions → artifacts.verify。
- 期待例外/診断: `ValueError: Artifact hash mismatch: <changed relative path>`。
- truth: 当該入口以降 C_cal=C_score=D_cal=D_score=0。B_hashは別。 後続 event: 最初の拒否後、この呼出しの後続compute/calibrate/score開始0。
- 保持: `P`。担当: F03-W01/F10-W02。状態: **未実行**。

### F10-Q02 — test_only_resealed

- 正常対照: `L-predict-diagnostic`。変更一要素: query_ids 順序 一意味要素（局所参照を整合再seal）。
- 入口: `runner.calibrate`。最初の層: _verified_predictions ordered query_ids比較。
- 期待例外/診断: `ValueError: Prediction query alignment differs`。
- truth: 当該入口以降 C_cal=C_score=D_cal=D_score=0。B_hashは別。 後続 event: 最初の拒否後、この呼出しの後続compute/calibrate/score開始0。
- 保持: `D`。担当: F03-W01。状態: **未実行**。
- 境界: 構文/byte refsを再sealする準備は同一意味mutationの派生処理。元期待plan保持。

### F10-Q03 — test_only_resealed

- 正常対照: `L-predict-diagnostic`。変更一要素: predict seal record episode ID 一意味要素（局所参照を整合再seal）。
- 入口: `runner.calibrate`。最初の層: _verified_predictions exact coverage比較。
- 期待例外/診断: `ValueError: Prediction coverage differs`。
- truth: 当該入口以降 C_cal=C_score=D_cal=D_score=0。B_hashは別。 後続 event: 最初の拒否後、この呼出しの後続compute/calibrate/score開始0。
- 保持: `D`。担当: F03-W01。状態: **未実行**。
- 境界: 構文/byte refsを再sealする準備は同一意味mutationの派生処理。元期待plan保持。

### F10-Q04 — test_only_resealed

- 正常対照: `L-predict-diagnostic`。変更一要素: predict seal record family 一意味要素（局所参照を整合再seal）。
- 入口: `runner.calibrate`。最初の層: _verified_predictions exact coverage比較。
- 期待例外/診断: `ValueError: Prediction coverage differs`。
- truth: 当該入口以降 C_cal=C_score=D_cal=D_score=0。B_hashは別。 後続 event: 最初の拒否後、この呼出しの後続compute/calibrate/score開始0。
- 保持: `D`。担当: F03-W01。状態: **未実行**。
- 境界: 構文/byte refsを再sealする準備は同一意味mutationの派生処理。元期待plan保持。

### F10-Q05 — test_only_resealed

- 正常対照: `L-predict-diagnostic`。変更一要素: predict seal plan reference 一意味要素（局所参照を整合再seal）。
- 入口: `runner.calibrate`。最初の層: _verified_predictions plan ref比較。
- 期待例外/診断: `ValueError: Prediction seal plan differs`。
- truth: 当該入口以降 C_cal=C_score=D_cal=D_score=0。B_hashは別。 後続 event: 最初の拒否後、この呼出しの後続compute/calibrate/score開始0。
- 保持: `D`。担当: F03-W01。状態: **未実行**。
- 境界: 構文/byte refsを再sealする準備は同一意味mutationの派生処理。元期待plan保持。

### F10-Q06 — test_only_resealed

- 正常対照: `L-predict-diagnostic`。変更一要素: plan episode split/roleだけ差替え、局所整合再seal。
- 入口: `test-only role oracle / optional verified reader`。最初の層: runtime一般role authority検査は未実装、test oracleが宣言roleと比較。
- 期待例外/診断: `AssertionError: role oracle differs（test専用、runtime拒否を捏造しない）`。
- truth: oracleをcalibrate前に置く対照でC_cal=C_score=0。通常runtimeへ続けた件数は未観測。 後続 event: oracle不一致で次stageへ進めないtest制御。
- 保持: `D`。担当: F03-W01。状態: **未実行**。
- 境界: cross._alignment比較dictはsplitを含まない。reader cell_role_mismatchはpath role scopeだけ。

### F10-Q07 — semantic_negative_control

- 正常対照: `Q-oracle`。変更一要素: finite同長score値だけ逆順、IDs/出力名は元のまま。
- 入口: `worker.compute → runner._stage.publish / test oracle`。最初の層: runtime shape/finite/custodyは受理し得る。query列由来の独立oracleで意味照合。
- 期待例外/診断: `AssertionError: score oracle differs（test専用）`。
- truth: oracleをscoring前に置けばC_cal=C_score=0。runtime自動停止の主張ではない。 後続 event: 元oracle対照成功後、意味不一致でtest後段を止める。
- 保持: `P`。担当: F03-W01。状態: **未実行**。

### F10-O01 — regular

- 正常対照: `C-completed`。変更一要素: 同run rootのtask宣言順だけ逆転。
- 入口: `cross.run resume`。最初の層: campaign.lock immutable publish。
- 期待例外/診断: `ValueError: Immutable artifact differs: campaign.lock.json`。
- truth: 当該入口以降 C_cal=C_score=D_cal=D_score=0。B_hashは別。 後続 event: 最初の拒否後、この呼出しの後続compute/calibrate/score開始0。
- 保持: `P`。担当: F09-W02/F10-W02。状態: **未実行**。
- 境界: 別rootの順序不変性対照とは別case。

### F10-R09 — regular

- 正常対照: `L-calibration-leaf`。変更一要素: calibration-seal.json leaf保存後/anchor保存前で一回だけ中断。
- 入口: `runner.calibrate → _seal`。最初の層: 指定leaf保存直後hook。
- 期待例外/診断: `RuntimeError: injected:F10-R09（test専用）`。
- truth: fit/calibration truthは既読。C_cal prefixを保持し、停止後追加read0。 後続 event: score開始0。再開のcache/再計算はanchor有無とsourceに従って別計数。
- 保持: `R`。担当: F04-W01（既存T7関連）。状態: **未実行**。
- 境界: fit/calibration各1fold、family2のlocal controlなら既読4calls。これは未実行手算で、一般campaign全体の固定値ではない。

### F10-X01 — regular

- 正常対照: `C-search-delayed-control`。変更一要素: 遅延searchを含む正常resume copyのglobal selections本体だけ変更。
- 入口: `cross.run resume`。最初の層: 全search待機→selections immutable publish。
- 期待例外/診断: `ValueError: Immutable artifact differs: selections.json`。
- truth: 当該入口以降 C_cal=C_score=0。D prefixは別記録。 後続 event: 保留中と拒否後の確認generate/predict/calibrate/score開始0。
- 保持: `P`。担当: F10-W02（F01 event語彙を再利用）。状態: **未実行**。
- 境界: event delayは元validcontrolに共通。解放後fault first rejectを確認。

### F10-X02 — regular

- 正常対照: `C-predict-delayed-control`。変更一要素: 一predict保留の正常copyで完了済task prediction leafだけ変更。
- 入口: `cross.run resume / completed runner._stage resume`。最初の層: 完了済task _receipt outputs hash（entry eventで先行到達を固定）。
- 期待例外/診断: `ValueError: Artifact hash mismatch: <changed relative path>`。
- truth: 当該入口以降 C_cal=C_score=0。D prefixは別記録。 後続 event: controllerの次global seal/calibrate/score開始0。既にactiveなworker prefixは別記録。
- 保持: `P`。担当: F10-W02（F04 receipt語彙を再利用）。状態: **未実行**。
- 境界: 正常delay controlを解放すれば成功。fault時は必ずfinallyでevent解放/worker回収。全並行workerの過去eventや任意外部副作用0を主張しない。

## 正規 hash と診断再 seal

S/P/Q01 等の正規破損では保存済 ref を保持し、hash が先に止まることを検査する。
Q02–Q06 は深い alignment/role oracle の条件を調べる test-only 診断であり、関連
局所 ref を整える操作を含む。全 anchor を再生成できる者への外部認証証拠ではない。
元 external expected seal を与えた reader はその不一致を別に拒否する。
任意 role 改変を現 runtime が一般的に検出するとはしない。`cross._alignment` は
id/seed/source_ids/query_ids を比較するが split をその比較 dict に含めない。
G03 reader の `cell_role_mismatch` は reader path role scope の検査である。
同長 finite score の順番は metadata の一致だけでは認証できない。Q07 がその負対照。

## F05 正常 mode と F09 順序対照（fault row と区別）

F05-W01 は fixed、BO baseline=winner、BO baseline≠winner の三つを固定する。
`R=partition反復×processing反復`、`E=fit+calibration+evaluation folds`、
`A=一意確認candidate数`（fixed/same winner は1、different winner は2）。
predict cell seal は A×R、prediction receipt と fresh attack compute は A×R×E。
元手算例 R=2,E=3 では fixed/same winner が2/6/6、different winner が4/12/12。
二つの表示 label があることは A=2 を意味しない。再開と score の fresh compute は0、
runner.run callback 呼出しは role/stage/cell/until 別に別計数する。baseline/selected
の seed平均分母は R、macro は dataset 単位であり A/E/label 数へ変えない。
fixed auc_delta=0 は同一予測由来の恒等対照であり攻撃性能の結論ではない。
BO baseline は initial_indices[0]、winner tie 規則と宣言順を記録し、cost一致としない。
これらは F05 の未実行手算受入例で、F10 が重複実装しない。

F09-W01 の将来 semantic view は verified chain を先に検査し、query/release/prediction/
selection/cell metric/source/environment を保持する。明示した timing/root/外側宣言順
だけを派生比較から外す。現 G03 verified reader を、この semantic view 完成とはしない。
F09-W02 は二つの新 root の task 宣言順逆転、event による完了順逆転、serial/process、
中断再開を task ID で対応づける。receipt に resource/timing が入るので raw全byte一致は
要求しない。macro の加算順差は宣言 tolerance、semantic coverage は exact key 集合。
同 root config 変更の O01 拒否と、この新 root 比較を区別する。BO tie の候補宣言順まで
不変と主張しない。CPU/BLAS/RAM 実測は将来実行前に束縛し、GPU 実行を仮定しない。

## 既存 source/test と予定担当

| owner | 現在参照できるもの（存在の静読） | 残る担当／重複の扱い |
|---|---|---|
| F01 | T1/T6、cross.run/_dispatch の全件 barrier | test_cross_state_machine.py の event 遅延・全 until 再開。既存正常 guard を再実装せず event を追加。run_task 単独は campaign barrier を保証しない。 |
| F03 | runner._verified_predictions の plan/coverage/ordered IDs、shape/finite guard | test_cross_query_identity.py の診断再 seal と query oracle。runtime に無い score/role 意味認証を捏造しない。 |
| F04 | T7/T8、runner._receipt と immutable publish | test_cross_resume.py の campaign 境界、key/inputs/outputs、非決定的 retry、score prefix。基礎 leaf test は参照再利用。 |
| F05 | T1 fixed auc_delta==0、BO resume/selection test、cross._confirmation_refs dedup | test_cross_modes.py の三 mode/正確な A,R,E counter。F10 は composite fault 中の値流用を防ぐだけ。 |
| F09 | execution serial/process task復元、G03 verified reader | test_cross_ordering.py と semantic view は別の未完了要件。reader 単体の整合 test を再作成しない。 |
| F10 | 本台帳と上記 guard | test_cross_faults.py で delay+fault、first reject、停止後 event、leaf/receipt 保全を同じ fixture で照合。上記 owner の単体を複製しない。 |

- T1: `tests/test_cross_evaluation.py::test_all_selections_and_predictions_precede_confirmation_truth`
- T2: 同 `test_unpaired_comparisons_are_rejected[seed|source|rows|target_fpr]`
- T3: 同 `test_source_overlap_and_config_drift_fail_before_scoring`
- T4: `tests/test_runner.py::test_modified_prediction_is_rejected_before_truth_read`
- T5: 同 `test_source_snapshot_modified_is_rejected`、`tests/test_attribute_datasets.py::test_separate_background_episodes_are_disjoint`
- T6: `tests/test_cross_evaluation.py::test_y01_cross_global_seals_precede_each_actual_confirmation_score_read`
- T7: `tests/test_runner.py::test_crash_after_leaf_before_receipt_can_resume`、`test_interruption_reuses_completed_tasks_and_finishes_pending_tasks`
- T8: `tests/test_execution.py::test_parallel_crash_after_prediction_leaf_resumes_completed_receipts`、`test_process_failure_leaves_no_prediction_seal_or_truth_opening`

G03/F06 の `tests/test_cross_report.py` 内 `test_runner_prediction_plan_binding_resealed`、
`test_receipt_outputs_cannot_dangle_even_if_seals_match`、
`test_full_truth_is_hashed_as_opaque_and_export_does_not_open_it`、
`test_reader_seal_external_expectation_is_separate_from_local_anchor`、
`test_cell_required_bindings_are_verified_after_ancestor_resealing`、
`test_prediction_record_cannot_substitute_another_verified_release`、
`test_receipt_outputs_must_include_its_record_payload`、
`test_prediction_receipt_input_release_must_match_its_record` は reader 単体の既存検査。
opaque truth の hash と意味読取を分ける点を再利用し、runtime global barrier や F09
派生比較の実行証拠には読み替えない。

## 原要件・再開・実行への引渡し

F10 の3 step は全 ID、各対照/一要素/first layer/counter/保持/owner、正規/診断区分に
対応する。3 acceptance は対照と厳密 first reject、C/D/B 分離、owner 表で静的照合する。
validation は全 row と実 symbol/current test/予定 test の結合であり、fault は未実行。
本 work の hard dependency は空、F10-W02 は F10-W01/F01-W02/F03-W01/F04-W01/
F05-W01 に依存する。未作成 test は担当の実装後に fresh source/設定束縛して実行する。
WP-pipeline_seals-02 の全7 members、D08/AD06/R05/Y01 の固有条件は省略せず別 work に
保持し、本台帳だけでは package を閉じない。

公開 API/通常計算を変更しない。旧 frozen run/checkpoint/receipt/anchor は元 wheel/
source と依存で再開し、新 hash を過去 artifact に付け替えない。将来実装変更が必要なら
当該 bytes/helper/backend/schema/params/seed/expected を新 review へ束縛する。
source変更は新出力先を使い、receipt 手動削除や一括再 anchor を通常修復にしない。
本原 work の audit.required=false は文書/test-only の区分であり、本番 method 承認を
免除するものではない。未解決の参照/backend/数値/再開/順序は将来必要な動的監査へ
残す。新手法は既存性能を待つ条件を置かず、未実行理由と次の実行条件を記録する。
方法 catalog に件数上限を設けない。本台帳は独立人口、任意 adversary 耐性、実験性能を
示さない。exact source bytes/実 CPython AST と各設定の静的照合票は F10-W01 の
非公開監査資料に保存し、publication 時の current source とは別に来歴を保持する。
