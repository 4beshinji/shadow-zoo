# 包含対応AIA v2 workflow

L01-W02のZoo独自controller。対の意味・P/Q・許可入力・符号・乱数結合・pair keyの正本は
[PairSpec](aia_pairing.md)、game意味型は[GameSignature](game_signatures.md)である。
階層の割当は[group v2仕様](group_protocol_v2.md)へ接続する後続adapterで扱う。

## 明示入口とsetting

`aia_study.run(config, output, *, until="score", anchor=None, registry=None, learning=None)`と
`validate_config`を使用する。schema_versionはshadow-zoo-release-study-v2。
untilはprepare/predict/score。旧release_study.runへ暗黙dispatchせず、新しいoutput rootを要求する。
v1の通常値・signature・設定guard・点回答を保持する。凍結runは元sourceと依存lockで再開する。

[設定例](../examples/aia_study_v2.json)はsynthetic worldの宣言であり、auditは空のままである。
各具体settingの静的比較と必要な動的監査を終えたMethodAudits票を与えてからrunする。
`describe_connection(config, *, registry=None, learning=None)`はレビュー用のschema・source・
環境・設定・実入力hashを返す評価者入口で、generatorやpredictorを実行しない。
これだけで接続を認定するものではない。

|config field|宣言|
|---|---|
|worlds|id, population, dataset(adapter/params), partition, generator, partition_seed, fit_seed, sample_seed|
|generators|setting ID→GeneratorLifecycleのadapter/params|
|attack|AttributeTask用bankのadapter/params/outputs。複数出力は同順で固定|
|attribute|target/known_columns|
|game_signature|明示v2署名。現在のrow adapterはrecord置換、within_fold、query/score=record、aggregation=none|
|sampling|aia-sampling-v1のtarget_population/donor_population。各lawはdefinition/revision/selection|
|member_count/background_count/release_count/pair_targets|開いたbatchの正整数予算|
|statistics|confidence、minimum_clusters（2以上）|
|audit|全設定・source closure・実入力に結び付くMethodAudits票|

現在のPはseeded_member_positions、Qはaligned_control_position。
source frameのseed付き順序からmember/control/Bを非交差に確保し、同位置のcontrolをdonorにする。
別Q・whole-person remove・同長donor exchangeはそれぞれの後続adapterで実装・監査する対象で、
未対応gameは実行前にunsupported_gameで停止する。新しい方法を既存方法の失敗待ちにはしない。

## plan、PairSpec、cache

prepareは実tableとordered source ID、custody、外部入力bytes、schema、全source、環境を固定する。
plan.lock.jsonを最初に封印し、そのhashから別のpair-roster.jsonへPairSpec keyを作る。
循環するhashを作らず、operator anchorはplan.lock.jsonのSHA-256を使う。
各pairは他のn−1行・ID、両腕件数、B/K/query・target/donor・P/Q・fit/sample seedと公開件数を持つ。

rootはaia-study-v2.jsonの所有markerへ結び付ける。既存v1/別workflowのrootには書かない。
再開時は現在source/環境/設定/auditだけでなく、loaderが返した実入力hashを再照合する。
同じIDで異なる入力・変更された他行・異B/K/query/seedを受理しない。
失敗receiptにはstage、予定対数、失敗pair、完了予測数と実際の理由を保持する。

fit cacheはschema・実Dの値/IDs・generator設定・fit seed・source/環境に結ぶ。
同じDを使う包含armや共通fit seedの反復ではfitを再利用できる。
sample cacheは保存model・sample seed・countに結び、sampleからfitを呼ばない。
各receiptはplan/upstream/outputとanchorを検査し、別sourceのstateへ付け替えない。
部分成功も保持し、同anchor再開で成功済みfit/sample/予測を実行し直さない。

## 可視境界と全予測barrier

生成器ownerは合法なD全列でfitし、保存stateからCをsampleする。
攻撃bankはB、B+C、query X_K、schema、AttributeTask、宣言paramsだけを受ける。
source ID、target/donor ID、world/family/population metadata、query Yをcallbackへ注入しない。
背景回答は各armで同じBから別に取得して一致を検査し、公開依存回答と分ける。
再利用計算は[diagnostic methods](diagnostic_methods.md)のmethods配下に所有する。

全pairの両armを予測し、global aia-predict-seal.jsonを封印した後に採点用truthを読む。
AIAに架空の閾値を作らない。query ID・key・出力名/順・有限値・B-only整合性を検査する。
一つのpairで失敗すれば完了barrierを作らず、truth採点前に停止して失敗receiptを残す。
このrunnerの境界はtrusted_function_argumentsで、OS_isolation=falseを返す。
任意Python callbackのfilesystem権限分離やprocess attestationを認定しない。

## 符号と人口集約

各targetで、hit差H+−H−と誤差改善L−−L+、背景との差L_B−L+を返す。
数値targetはnative単位のMAE、カテゴリtargetは0/1誤分類。hitはexact point一致の0/1である。
逆方向・0・donor依存も保存する。target/donor/seedのIDは私有出力だけに保持する。

事前weightはrng→donor→target→宣言人口の等重み平均。
同じ実入力とRNGをworld名だけ変えても同じRNG cellとし、重複によって平均を再加重しない。
同cellで異なる結果は整合性未確認として拒否する。
query/対/固有RNG/donor/target/宣言人口の支持を別に表示する。

declared_population_clustersは宣言IDの件数、independent_clustersは証拠未提供ならnullである。
人口custodyと共通cluster uncertainty engineは後続の共通契約へ委譲し、現時点ではinterval=nullと
実際の理由を返す。人口支持がminimum_clusters未満なら支持不足理由も追加する。
seedやreleaseの反復数を独立人口数に加えない。平均のscopeは登録P/Q/乱数rosterの条件付き平均で、
未見人口への転移、形式privacy、臨床的因果効果、独立controlの一般utilityを認定しない。

新規・変更adapterの具体settingは原典/原実装またはZoo独自specへ照合し、数値/backend/lifecycle/
interfaceの未解決点を動的監査してから接続する。過去の監査票、source snapshot、checkpoint、
回答値を変更せず、別のhash付きreportとして来歴を残す。
