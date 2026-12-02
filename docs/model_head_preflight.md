# AIA baseline trained head preflight

`predict_baseline_strict` と `preflight_baseline` は明示選択する新しい
`aia-baseline-head-preflight-v1` 入口です。既存 `predict_baseline` と
`ModelState`、clinical profile dispatch、v1 checkpoint は変更しません。
旧入口の custom head 利用は legacy の未検証利用として残ります。

| baseline | 必須 head | 予測前の契約 |
| --- | --- | --- |
| signed RF | signed | fitted RandomForestRegressor、predict、24 features、ACTIONS 幅 |
| two head ratio | member, control | 両方に同じ action regressor 契約 |
| population objective | groups, hit0..3 | groups は fitted RandomForestClassifier、predict_proba、24 features、classes が順に 0,1,2,3。hit は各 ACTIONS 幅 |
| fold ridge time | expert | fitted default StandardScaler → scalar Ridge の Pipeline、24 features |
| trained event prior | event_prior | 既存 validate_event_prior と fitted classifier の検査 |
| event mixture | event_prior, expert ID | 上記 event prior と既存 validate_mixture_binding、predict_mixture_weights の空 batch による固有 state 検査 |
| visible baseline 全体 | なし | 学習済み head や任意の optional backend を新たに要求しない |

24 features は既存 visible_features の先頭 14 個と QI 内の数値 5 列の
query／release mean 各 5 個です。ACTIONS の順序、既存計算の clip／ratio／argmax、
population の canonical ordering、time grid、正常な query 順序は変更しません。
forest は親と各 fitted tree の feature／output／class 幅を照合し、event prior の
RF にも既存固有 validator の後で同じ整合を確認します。Ridge は内側の feature 幅、
有限な長さ 24 の係数と scalar intercept、scaler の mean／scale／var の幅と有限性、
正の scale と非負 var を検査します。
strict roster は AA02-W01 の validate_head_roster に委譲し、追加値を置けるのは
JSON data だけの `__metadata__` 領域です。既存 checkpoint の多数の head から
必要分を取り出す場合は owner が明示して新しい artifact と digest を保持します。

欠落 checkpoint／必須 head／None／未学習は MethodDependencyError、型や
feature／class／action／output の不整合は InputContractError です。
どちらも ValueError と互換で、CLI の既存 exit 3／2 に対応します。
内部の予期しない失敗は既存の traceback を保持します。診断に含めるのは
要求 method、検証済み書式の artifact SHA256、登録 head 名、必要な fit 仕様です。
head repr、属性値、入力行、native validator の例外文は含めません。
不足 trained resource を別 algorithm で代用しません。

custom head は native type の代わりとして自動受理しません。trusted caller が
payload と別に保持した `reviewed_metadata_sha256` に対し、`head_metadata` 全体を
`json.dumps(sort_keys=True,separators=(",",":"),allow_nan=False)` の UTF-8 SHA256 で
照合します。schema_version、method、artifact_sha256、heads を含め、各 head は
完全修飾 type、実 class module の source SHA256、trained=True、features、outputs、kind、
classes を明記します。native fitted 属性が存在すれば metadata と矛盾する値は拒否します。
source／fit／意味の比較を行った監査者と、期待する digest を保持する caller が信頼境界です。
この宣言一致は署名、fit receipt、custom code の安全性、科学的妥当性や公開安全性を証明しません。
custom fit の資料不足は catalog に残し、資料と source-bound review の取得を次の条件にします。

これは Cup-original baseline と Zoo の入力契約です。signed／member／control の元実装は
attack_selectivity_exploration.fit、groups／hit は attack_gap_followthrough.fit、
scalar ridge は aia_router_nested_learned._fit_ridge です。現在の Cup facade を経由した
独立所有とはせず、実計算は Zoo methods 以下にあります。新しい preflight 自体に
無関係な原論文の名称を割り当てません。RF と Ridge の estimator backend は pinned
scikit-learn の実装を用いますが、原論文の全 pipeline 再現を主張しません。

既存 fit_capability の member teacher 必須、全欠測 imitation の停止を保持します。
未知 teacher は必須 member teacher を置換できず、現在の fit で KeyError になります。
この変更は教師の parser／権限／学習方式を拡張しません。
旧 frozen run／checkpoint／receipt は保持し、新しい source は新しい run で扱います。
