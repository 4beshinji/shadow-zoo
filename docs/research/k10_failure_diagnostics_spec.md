# K10 原因介入 fixture 契約

K10-W01 の Zoo 独自仕様 `k10-failure-diagnostics-fixture-spec-v1`。
これは評価者専用の設計文書であり、既存の generator、attack、診断 reader を変更・登録する
実装ではない。以下の有限例は公開した手計算資料なので、blind な確認性能の標本には数えない。
原因付きの確認 dataset、実装済み診断器、診断感度・誤警報・検出力は現時点で未確認である。

## 介入、可視情報、truth

C は公開 release、B は許可された背景、q は順序付き query、schema は宣言列・型・単位である。
攻撃の fit/predict payload の最上位キーは厳密に `C,B,q,schema` の4個とする。
C/B/q は schema の可視列だけを持つ。method の source、parameter、前処理の fit role、
乱数契約は実行前に別の contract として固定し、私有の原因や確認結果による routing は加えない。
追加の入力を必要とする方式は、その入力権限を明示した別の接続契約として扱う。
この文書で既存 v1 API の許可入力を変更するものではない。

| 情報・field | attack fit/predict | 評価者での用途・開封条件 |
|---|---|---|
| C/B/q/schema の値・列順・公開 hash | 可視 | 改変・順序対応の検査 |
| method/source/environment、宣言前処理契約 | 事前固定した実行条件 | source と state の照合。原因による選択をしない |
| `cause_truth`、factor level、copy component の割当 | 渡さない | 評価者 private cause leaf。確認診断を seal した後に開封 |
| `membership_truth`、training/source ID、非公開 family/人口 ID | 渡さない | 別の private membership leaf。確認予測と閾値の seal 後に採点用に開封 |
| query の inclusion probability、母集団 frame、私有選抜層 | 渡さない | 評価者だけが補正対象と positivity を判定 |
| 開発の診断 label と診断 threshold の選択記録 | 渡さない | 評価者側の開発専用。確認へ持ち込む rule/hash を固定 |

private leaf は公開 payload から参照できる path、cell 名、列、descriptor に埋め込まない。
公開 row の位置と評価者の source ID の対応は private roster に置く。値の一致を人物同一性や
membership truth と見なさず、共有 source・重複度・公開 query 順の hash を別に記録する。
[PairSpec](../aia_pairing.md)の source/順序/乱数/人口支持を分ける原則を参照するが、
この4 factor 設計を包含対応 AIA の replace-one game と同一視しない。
実装時には leaf のアクセス権と callable への引数を両方検証する。本書は OS 隔離の実装証拠ではない。

`cause_truth` は評価者が投入した介入割当の記録である。その介入が攻撃失敗の十分原因だった
という全知の label ではない。`membership_truth` は宣言した保護 unit の source roster から
作り、C と training data の exact match や score の高低から逆算しない。
公開する手例の truth と、将来の非公開確認 truth を混ぜない。

## 独立に設定する4 factor

他の軸を固定した対照を作り、軸間の交互作用も別に保持する。全セルの結果を一因子の効果へ
まとめない。次は具体的な設計 profile であり、実験を開始する run lock ではない。

| factor | 宣言する level と固定条件 | 評価者に必要な記録 |
|---|---|---|
| copy component | `mode=fixed_count,m=8,lambda∈{0,1/4,3/4}`。意図的 copy 行数は0/2/6。T の行を replacement ありで参照し、残りは宣言した base law Q0 | 予定 lambda、実現 copy draw/元 ID、`n_copy/m`、Q0/law/source hash。観測 exact-match 率は別欄 |
| 可逆単位 | `z'=a*z+b`、level は `(a,b)=(1,0),(1000,0),(2,3)`。C/B/q と校正値を同じ座標変換へ移す | 列・単位・順序、変換前後の schema/state/reference hash、`mu'=a*mu+b,s'=a*s` の対応 |
| calibration population | 他の入力と attack を固定し、校正非memberの law を P0/P1 で変える。手例は P0=[-1,0,0,1]、P1=[0,1,1,2]、固定 score 関数 g(z)=z | 校正 population/law/source と支持、higher quantile、target FPR。確認 truth を再校正に使わない |
| query 選抜 | 全件、既知で正の pi、pi 不明、対象 frame 内に pi=0 がある場合を区別 | 対象 frame/estimand、実際の inclusion law、pi、選抜 source、重複・支持分母 |

この3×3×2×4=72 profile は factor の直積を明示するためのもの。
具体的な law/data、source ancestry、role 分割、乱数結合、parameter、metric、weight と hash を
各セルへ束縛してから将来の実装・検証へ渡す。未取得の law/data を既存 run から推測しない。
開発・確認の source を分け、同じ人口の行・seed・release 反復を独立人口の件数へ加算しない。
72 はこの設計 profile のセル数であり、研究 catalog の件数制限ではない。

copy の lambda はこの profile では固定割当率であり、Bernoulli mixture の確率とは別である。
Bernoulli 版を使う場合は mode、確率 lambda、実現 draw と実現率を別 profile に記録する。
lambda=0 は「意図的 copy component の割当0」を意味する。Q0 の出力や離散値の衝突で
training 行と同値になる可能性を消さず、観測 exact-match 率0、所属信号不存在、DP を意味しない。

本 profile は a>0 に限定する。負の a を別 profile に含める場合は SD に |a| を用い、
標準化の符号反転と metric の対応も別に宣言する。
単位対照の手例は B=[0,2]、mean=1、scale=1、q=3。正しい対応 scale なら標準化値は2であり、
(1000,0)では `(3000-1000)/1000=2`、(2,3)では `(9-5)/2=2` となる。
raw 距離や raw 帯域を使う方式では、それらの単位対応も宣言する。既存 state を黙って書き換えない。
実装の定数列 scale fallback=1 を含む全入力で、この非定数列の不変性が成立するとは主張しない。
state 対応・列・metric が検証できなければ、尺度比較は未計算にして理由を残す。
古い scale を誤って使う対照は、正常な単位変更と別の misconfiguration fixture である。

校正 P0/P1 は有限 score-level の手例であり、実データの population shift を実証した値ではない。
g(z)=z もここで定義する算術例であり、新しい Zoo attack を実装・接続したものではない。
将来は feature law と audited attack を別に固定し、score CDF の違いを原因ラベルへ直結させない。

## 開発固定と確認の順序

1. 評価者が開発/確認の law、source、保護 unit、factor、可視 payload を固定する。
   原因と membership の private leaf を公開入力から分離し、全 contract を hash で束縛する。
2. 開発 fixture だけで診断 rule、候補特徴、threshold、欠測規則と tie rule を決めて seal する。
   手例の診断閾値は d=1/4、比較は strict `|contrast|>d` と明示する。実際の選択法と
   開発支持を別記し、この手例を学習済み診断器の性能へ換算しない。
3. 確認の attack source/parameter/score 列を固定し、全予測を seal する。
   校正非memberと事前宣言した higher quantile から attack threshold tau を作って seal する。
   d は診断 rule の閾値、tau は membership score の閾値であり混同しない。
4. prediction/threshold/開発 rule の lineage を検証して確認 membership leaf を評価者が開封する。
   採点統計を使う診断であっても cause leaf はまだ入力にせず、固定 rule の診断出力を seal する。
5. cause leaf を開封し、投入介入との confusion、誤警報、unknown/multiple と効果を評価する。
   確認後に score、前処理、診断閾値、方式選択を変えるなら、旧確認は開発情報となる。
   変更内容・依存した確認結果・新しい source を記した次の確認 batch を登録し、新しい確認資料で評価する。

既存 [generalization](../generalization.md) の開発 label 利用や v1 入口はその契約のまま保持する。
この新設計の攻撃 payload を4 field とすることは、既存 supervised lifecycle の暗黙変更ではない。

## 有限手計算と補正の分母

member score=[2,3]、nonmember score=[0,1]、判定を strict `score>tau` とする。
AUC は4個の正負対が全て正順なので1。

| tau | FP/support | FPR | TP/support | TPR |
|---|---|---|---|---|
| 0 | 1/2 | 1/2 | 2/2 | 1 |
| 1 | 0/2 | 0 | 2/2 | 1 |
| 1/4 | 1/2 | 1/2 | 2/2 | 1 |
| 3/4 | 1/2 | 1/2 | 2/2 | 1 |
| 2 | 0/2 | 0 | 1/2 | 1/2 |

P0/P1 の target FPR=1/2 と higher quantile は tau=0/1 を与える。
tau0→1 は FPR を1/2→0へ変えるが、1/4→3/4 は FPR を変えない。
閾値と同じ score は negative である。観測 FPR 変化だけで calibration shift を一意に認定しない。

query 選抜の手例は既知の nonmember target frame 5件、positive indicator=[1,0,1,0,0]。
pi=[1/2,1,1/2,1,1/2]、実現 sample は位置[0,1,3]、indicator=[1,0,0]とする。
Horvitz–Thompson positive total は2、既知の target nonmember 分母5で割る率は2/5。
同じ sample の未補正率は1/3、weighted support 4を分母にする Hájek ratio は1/2であり、
3つは別の推定量である。この実現値が full-frame の率2/5と一致するのは手例の性質であり、
毎回の完全補正を保証しない。設計に基づく分散には joint inclusion probability または
宣言した反復設計が必要であり、この1例から区間や実人口の一般化性能を出さない。

pi 不明なら `status=not_available,reason=selection_probability_unknown,value=null`。
target frame 内の pi=0 なら `reason=positivity_violation` とし、全 target への補正率は未計算。
選抜された行だけを別の target に取り替えて、欠けた支持を黙って正規化し直さない。
未補正の観測率を出す場合は、その選抜 sample の分母を併記する。

## 非識別性と4軸の出力

同じ観測へ複数の介入割当が適合し得る。公開した論理例として、C/B/q の全可視値が0で、
base law Q0 も0を返す場合を考える。m=8 の意図的 copy 割当0行と6行は、private source の
由来が違っても同じ可視値を作れる。宣言した定数 score g=0 も両者で同じである。
原因割当を C と T の一致から復元することはできない。この例は観測同値の証人であり、
有限 attack の非検出から一般の信号不存在や DP を認定する手続きではない。

診断結果は `identified`、`unknown`、`multiple` を区別する。
複数候補は `compatible_assignments` に残し、`identified_cause=null` とする。
情報不足や候補が整合しない場合は unknown と具体理由を残し、単一原因へ強制しない。
上の2個の公開手例を両方 multiple とした算術例では、未識別数2/support2、率1となる。
これは実装済み診断器の error rate ではない。

4軸それぞれに `effect`、`unknown_count`、`multiple_count`、`eligible_support`、
`unidentified_rate` と `reason` を返す設計とする。
`effect` は方向・対照・固定した他因子・metric/weight/source を持つ。
未識別率は `(unknown_count+multiple_count)/eligible_support`。
支持0や原因 truth 未取得では value=null とし、0や成功へ置き換えない。
軸別の条件付き効果、交互作用、全体の unknown/multiple 率を別の量として扱う。
投入介入の検出/誤警報の分母、診断出力の支持、membership 指標の支持も分ける。
`signal_absence` と `differential_privacy` の claim は `not_established` とし、真の field を作らない。

近傍変化、fallback、finite 状態は検証済み trace/metadata がある項目だけを報告する。
既存 scores-only run の近傍変化は `status=not_available,reason=neighbor_trace_missing,value=null`。
trace をscoreや距離差から推測しない。K10-W04 の任意の独立再構成は observed と
reconstructed を区別した別入力であり、K10-W02 reader の自動起動依存にはしない。

## 根拠、未確認事項、互換性

既存 source は control、前処理 state、score seal、higher/strict、確認開封 lineage の根拠である。
それらは原因診断器、copy provenance の逆推定器、診断感度の測定器ではない。
根拠の現在 bytes と原票 bytes の区別は次の表と対応レビューへ固定する。

| 根拠 | 現在 SHA-256 / 比較対象 | 確認した役割 |
|---|---|---|
| `src/shadow_zoo/tabular.py` | `6e3afcb2caca867d6efa90a979d426d031b5785b3e22b06b555b96283beab33a`。原票 snapshot と同一 | generate_bank identity/background_null、predict_bank native/fallback、calibrate_threshold higher と strict metrics |
| `src/shadow_zoo/preprocessing.py` | `926a21a2958632db129c062b64ffeb67b86d89c035e823a4c9ee95b23aa95af7`。原票 snapshot と同一 | background fit mean/population SD・辞書・reference hash・定数列 fallback |
| `src/shadow_zoo/generalization.py` | `a6cc2d80cd837f35742cf19bd72972ddb85b8b95664c64ad79d31e99418e876d`。原票 `60111f703eb4bb0127f6ad94e031a1670012f2b3c0357896b3717135ba6e7cc9` と別 bytes | predict scores-only、calibrate seal、score confirmation-opening lineage |
| `docs/generalization.md` | `2b5bde45c59196ee88917293222d07aa2dc9ddbd89c528681b87bf534def423a`。原票 `85c54991f32bd7ea25c870aa5564170ab350576c1a88fb4706c01967d1e23683` と別 bytes | 現在の可視/私有 role、人口支持、確認後の新 batch |
| `docs/aia_pairing.md` | `817efae5beb4208bb53185dcab23ab989b26e2b273e75d84f9045f1f573017db`。追加の現在資料（元 snapshot に対応ファイルなし） | source/順序/乱数/支持を分ける PairSpec、別 game の保持 |

本 spec の原典は K10-W01 とこの first-party 契約であり、別論文の実装再現を代用しない。
原因 truth 付き blind dataset、生成 law/ancestry/非公開乱数の検証済み資材、診断 rule の実装、
感度・特異度・power、既存 run の近傍 trace は未確認である。
次条件は、各資材の実 bytes/hash・可視権限・独立支持・各 factor の設定を取得し、
K10-W02 reader と K10-W03 評価の順で source-bound review と必要な動的検証を完了すること。
この文書と Fraction の手例検算は、原因推定、学習、性能評価、監査接続承認を行わない。

将来の実装は明示 version/adapter を選択し、既存 v1 score 列・閾値規則を保持する。
過去 config/model/receipt を書き換えず、source hash が違う現行 code で旧 run を再開しない。
変換が必要なら原物を保存した新 output に input/model/feature hash と変換元を再固定し、
変更 method は新たに監査する。catalog の他の方式や設定は、それぞれの要件・次条件とともに保持する。
