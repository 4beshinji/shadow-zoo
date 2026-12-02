# O10-W02 empirical lifecycle guards

`methods/generators/empirical/lifecycle.py` の implementation revision を 1.0.2、`default_learning_registry()` の empirical_controls adapter version を 2 とする。互換 facade の計算と Z03 追記は維持し、learning.py では registry の一行だけを変更する。AA08 の implementation 1.0.1 / adapter 1 は当時の source、fixture、review に保存する。

copula fit は既存の schema/table 検査後、numeric 列があり、member が二行以上あることを np.cov と records 抽出より前に検査する。不成立は InputContractError の method=empirical_controls、role=fit_member と rows/minimum_rows/numeric_dimensions で説明する。計算した covariance は square shape と有限値を確認し、既存の jitter を加えた後も有限値を確認してから model を構築する。不成立は role=fit_covariance と rows/numeric_dimensions 情報を返し、raw covariance の検査では shape も診断に含める。後者の説明に従い、エラー診断は検査段階に対応する情報を返す。n=1 bootstrap/marginals/rounded_bootstrap の有効入力は維持する。

通常 n>=2 の rank/(n+1)、normal 変換、np.cov、既存 jitter、保存 state の key と値、sample の乱数順序、経験 inverted_cdf と rounding は維持する。既存 sample の構造/covariance 検査を再実装せず、計算済み model を安全な別方式へ置換する処理も追加しない。学習済み head を追加する修正ではない。

release_study は adapter の出力を table validate した後、要求件数と実件数を比較する。不一致は requested_count/actual_count 付き InputContractError で停止し、records、成功 receipt、公開 study prediction seal を作らない。generalization._sample の既存 count check はそのまま保持する。上位 config の一行人数・bool count は既存 prepare/preflight 検査で fit/sample 前に拒否する。低水準 empirical sample の bool count 拒否も維持する。private helper を前提外の呼出しで使う場合まで新しい入力型契約を保証するものではない。

旧 state の形式を自動書換せず、有効な旧 model dict は新しい source の新 run でも sample できる。旧 run/checkpoint/receipt/anchor は保存 source/lock で再開し、新 source/version には新 root/anchor を使う。旧 seal を通すため source/hash guard を弱めたり、receipt を再発行したりしない。

検証は人工 fixture の契約、finite covariance、値/順序/RNG、保存前の停止と再開境界に関するもの。production campaign、原著再現、DP/privacy、性能を承認する記録ではない。今回の copied project は実測171 modules と artifacts025a の snapshot に結ぶ。後の Z08/D184 等を含む tree はその source closure に再結合する。
