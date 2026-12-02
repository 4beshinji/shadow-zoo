# 経験controlと表形式AIAの独自計算契約

L01-W02で使用する計算の原典は既存のZoo独自sourceと本仕様である。
最初の保存sourceは2026-10-13のsynthetic release study snapshot、移設直前のsourceは
2026-10-18のworkspace bytesとして、設定別監査票へhashを保持する。
論文pipelineの再現や形式privacyの認定は行わない。

再利用する計算本体は次を正本とする。

- methods/generators/empirical/lifecycle.py: _empirical_params、fit_empirical、sample_empirical。
- methods/aia/tabular/point.py: prepare_attribute_inputs、_mode、predict_attribute_bank。

learning.pyとattribute.pyは同じsignatureを持つ互換facadeを保持する。
設定名・通常値・metadata・入力拒否を維持し、登録されたCallableの名前も保持する。
移設直前との比較では、5関数のASTが一致し、prepare_attribute_inputsは相対importの
解決先をshadow_zoo.input_contractsへ保つ変更を除いて一致する。
初期sourceから加わった入力契約・前処理保存との違いも設定別票で区別する。

## 経験control lifecycle

fitは許可されたD、schema、fit seed、paramsを受ける。
paramsはmechanismとrounding。mechanismにはbootstrap/marginals/copula/rounded_bootstrapがある。
private stateはschema、params、fit seed、Dのrecords、formal_privacy_guarantee=Noneを持つ。
現在のfitはこの4controlとも乱数を消費せず、fit seedは来歴として保存する。

sampleは保存済みstate、正整数count、sample seedを受け、fitを呼ばない。
NumPy default_rng(sample seed)を使用し、全controlで最初にn行からcount件の復元抽出を行う。

|mechanism|その後の処理|native scaleと依存|
|---|---|---|
|bootstrap|初期の同時行抽出を返す|元の可視列の値|
|marginals|schema順に各列を別々の復元抽出で置き換える|各列の経験周辺分布|
|copula|数値列だけrank Gaussian covarianceと経験inverse CDFを使う|数値列の経験分位点。カテゴリは初期同時行抽出|
|rounded_bootstrap|指定数値列にround(value/step)*stepを適用|指定した正の有限step、NumPyの同点丸め|

copula fitは数値列についてz=Φ⁻¹(rank/(n+1))、
Σ=cov(z, ddof=1)+10⁻⁶Iを保存する。sampleは初期行抽出後の同じRNGから多変量正規を引き、
各数値列へ経験inverse CDF（inverted_cdf）を適用する。
非数値列を含むこのcontrolの意味を、別のcopula実装の意味へ読み替えない。
列挙して接続するsettingではn・次元・covarianceのfinite/shape/PSDを照合する。
低水準の一行copula等の追加guardはO10の作業として保持し、当該caseを認定しない。

roundingの列はschema.numeric、stepは正の有限実数とする。
保存stateのfield・schema・covarianceのshape/対称性/PSD・公開行数も検査する。
欠落backendや入力不適合を別mechanismへ代用しない。
NumPy/SciPy/pandasとlockの版、private stateのserializationを監査票へ結ぶ。

## 表形式point bank

予測入力は可視reference、合法な背景B、query X_K、schema、AttributeTask、paramsである。
queryには順序付きknown columnsだけを渡し、query Y・source ID・family/population IDを含めない。
referenceとBに含まれる合法なtarget列は利用できる。

前処理はBのknown列からfitし、queryや公開物をfitへ加えない。
数値列はpopulation SDで標準化し、SD=0なら1を使う。
カテゴリはBの辞書と明示unknown binへone-hot化する。
保存した前処理はschema/known列順/Bの値hash・件数へ結び付け、別Bへの再bindを拒否する。

|出力|reference|回答|
|---|---|---|
|background_constant|B|数値targetは平均、カテゴリtargetはmode|
|background_knn|B|encoded squared Euclidean距離のk近傍から平均/mode|
|release_knn|呼出者が明示した可視reference|同じk近傍の平均/mode|

AIA v2のwith_releaseはB+Cをreferenceにし、background viewはBをreferenceにする。
最少件数はconstantで1、knnでk。超過kの切り捨て・補充は行わない。
欠測、複素数、bool、非有限数値、列内の文字列/数値カテゴリ混在を入力契約で拒否する。
未知queryカテゴリはunknown binで扱い、秘密Yを使って辞書を作らない。

距離同点はreferenceを(encoded vector, targetの型名, repr(target))で正準化し、stable argsortで
先のk件を取る。mode同点はtargetの型名/repr順で先の値を返す。
このtargetはreference側の合法な値であり、query Yを参照しない。
数値回答はnative target単位、カテゴリ回答はpoint label。確率回答やposterior calibrationではない。
前処理、近傍数、同点、利用role、metadataを原実装と設定ごとに照合する。

## 接続と証拠

移設は計算所有権と呼出先の変更である。原sourceとの差と公開facadeの回帰、
設定別の静的比較、必要な数値/backend/lifecycle auditを経て当該settingを接続する。
元runは元sourceで保持し、新bytesの監査を旧監査hashへ転記しない。
独立copy/wheelからCupと親repoを参照できない状態でもfit/sample/predictを確認する。

controlやpoint bankの受理は性能、独立人口、実人物同定、privacy保証の証拠ではない。
method catalogは保持し、開いた検証batchと今後実装・監査するmechanismを区別する。
