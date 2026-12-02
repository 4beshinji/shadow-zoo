# 例の目的と結果の読み方

ここでいうfixtureは、宣言した有限入力でI/O・来歴・封印・再開・集計の契約を確認する例です。
表の「期待する記録」は、有効な入力・依存環境と現在のsourceに束縛した監査がそろった場合の
到達目標です。Y08-W01でこれらのcommandを実行した事実や、AUC/FPRの観測値を表すものではありません。
入力不足、監査/source差、隔離backend不足による拒否を、成績として記録しません。
既存JSONのschema・人数・seed・flagsは保持します。

## commandを選ぶときの案内

[READMEの実行例](../README.md#実行)と[外部設定のmatrix command](external_settings.md)から参照できます。
source bundleのproject内で、例のschemaに対応する入口を選びます。
`.spec.md`とharness policyは実験configではありません。

| 収録例（`examples/`） | purpose | 期待するI/O・確認対象とsupportの読み方 |
| --- | --- | --- |
| `synthetic_mia.json` | interface / custody | `run`でplan・receipt・prediction/calibration seal・reportを保存する経路。member16、calibration2foldで非member32。詳細は次節。 |
| `synthetic_aia_numeric.json` | AIA / interface | `run`で既知`amount,region`から`age`を予測する契約。memberとnonmemberのlossを分け、各roleのsupportを読む。 |
| `synthetic_aia_categorical.json` | AIA / interface | `run`で既知`amount,age`から`region`を予測する契約。target型・known列・supportとカテゴリ予測のmetricsを読む。 |
| `synthetic_mia_group.json` | row-group | `run`の所属・採点単位は宣言group。member8group、3row/group、calibration2foldなら非member16group。48行を48groupとして数えない。 |
| `synthetic_aia_group.json` | row-group / AIA | `run`で宣言groupの平均row lossを集約する例。group/row supportと既知列・targetを別々に読む。人工group IDは実人物の認証ではない。 |
| `synthetic_mia_parallel.json` | parallel | `run`のprocess scheduling・RSS記録・receipt再利用。worker設定値は実際の同時実行数の保証ではなく、並列化も独立なsource人口を増やさない。 |
| `synthetic_mia_isolated.json` | custody / isolation | `run`のgenerate/predict workerのbubblewrap境界。利用不能なら拒否する。親loader/evaluatorのtruth権限と分けて読む。 |
| `adult_mia.json` | external input / custody | 利用者が用意する`adult.zip`のloader・schema・source来歴を`run`で結ぶ例。利用条件と実際の入力件数が前提で、データ取得も実行も本票では行わない。 |
| `heart_failure_aia.json` | AIA / external input | `run`で利用者CSVの`time`を宣言known列から予測する契約。nonmember属性lossから臨床的有効性を導かない。 |
| `multisource_aia.json` | custody / AIA | `run`で別train/test/background CSVとroleを結ぶ。pathを用意し、source共有と各role supportを確認する。ファイル名が異なるだけで独立性を認定しない。 |
| `configured_mia_matrix.json` | interface / audit | `matrix`で明示parameter2値×processing seed2値の4cellを用意する。calibration非memberは各cell16。監査の照合・全予測seal・同partition共有を読む。 |
| `bayesian_mia.json` | selection / custody | `bayes-search`で開発観測・選択seal・別確認を分ける。候補数、観測trial数、query/source支持は別の数。全宣言settingに現在sourceへの監査が必要。 |
| `generalization_mia.json` | role / transfer | `generalize`でfit/selection/calibration/confirmationのworld権限とsealを確認する。`inference_scope`と校正unique supportを読み、宣言人口IDから独立人口を認証しない。 |
| `release_study.json` | release study / AIA | `release-study`のv1契約で包含対応と属性loss等の診断を分けて保存する。各sectionの単位・support・可視入力を読む。 |
| `aia_study_v2.json` | AIA / paired study | `aia_study.run`の明示v2 APIでrecord置換pair・抽出・weightingを区別する例。このcaptureの`release-study` CLIはv1へ委譲するため、このJSONをCLIに渡す案内にはしない。v1のfold分母を流用せず、宣言unitと実supportを読む。 |
| `agent_harness_policy.json` | trust / contract | `not_deployed`・`secure_ready=false`の権限仕様。実行configとして渡さず、記述だけで安全な配備や隔離の成功を認定しない。 |
| `calibration_protocol_v2.spec.md` | protocol locator | 人向け研究台帳の所在案内。実行用JSONではなく、校正実行・性能の証拠でもない。 |
| `calibration_transfer_study.spec.md` | protocol locator | 人向け移送研究台帳の所在案内。台帳を読み終えたことと実行・移送支持を分ける。 |

## MIA commandの直近で確認する32件の算術

READMEの `run --config examples/synthetic_mia.json` は、member数16、calibration fold数2、
`target_fpr=0.01`を宣言します。row-MIAの各foldはmember16とcontrol非member16を持ちます。
`runner.calibrate`はcalibration splitのlabel=0を **family×methodごと** にpoolするため、
校正非memberは `16 × 2 = 32` 件です。fit2foldはmethod選択用で、この分母に加えません。

仮に32件の非member中1件をFPと数えるなら、経験率は `1/32 = 0.03125 = 3.125%` です。
設定値1%に対応する件数は `32 × 0.01 = 0.32` 件であり、整数1件を1%刻みとして観測できません。
これは有限分母の手計算で、例を実行して1件のFPを観測したという記述ではありません。
閾値は有限scoreのhigher分位点、判定はstrict `score > threshold`です。同点はpositiveに数えません。
この32件・α=.01ではhigher分位点が校正最大scoreになり、その校正配列上のFPは0になりますが、
確認側や別人口のFPRの上限を与える結論ではありません。
[校正のscope・同点・移送条件](calibration_contract.md)を併せて参照してください。

この例には7familyと7methodがあります。49組を採点しても、同じ校正queryを各組で
再採点したscore行数と、独立な校正個体数は別です。`49 × 32`を新しい独立非member数としません。
評価foldも別のroleとして数え、各foldのFPR、poolした率、fold平均を同じ推定量とみなしません。
rare subsetの支持ゼロは件数0・率null（空支持）として残し、率0と置き換えません。

確認側の`evaluation-metrics.json`はepisode/leafごとの非member16件を採点するため、
そのleafで1 FPなら `1/16 = 0.0625` です。2foldが同じ分母で、一方のfoldだけに1 FPがあると
仮定した算術では、`mean_fpr=(1/16+0/16)/2=1/32` になります。校正pool32件、
確認1leaf16件、2fold平均を別に読み、未実行の確認FPRを例示したものとは扱いません。

## 五つの解釈問題と回答理由

1. **identityの出力がmember行と一致した。実人物への攻撃性能を示せるか。**
   identityは入力行をコピーする対照なので、可視releaseとqueryの一致が所属信号になり得ます。
   重複・丸め・可視列・controlの分布によって識別可能性は変わります。有限人工例の一致だけから、
   実人物、別corpusや別の情報予算の性能を推定できません。まずそのgameのmember/controlと
   可視入力、各supportを示します。ここに実測AUCは置きません。
2. **ある攻撃が識別できなかった。DPや安全性が得られたか。**
   その攻撃・設定・情報予算での不検出だけでは判断できません。形式DPには隣接関係、確率的機構、
   証明の仮定と会計の根拠が必要です。通常reportの`formal_privacy_guarantee=null`を保持し、
   攻撃成績から保証を付与しません。[controlとprivacyの表記](privacy_reporting.md)を参照してください。
3. **AIAのnonmember utilityが良かった。下流taskや臨床判断も有効か。**
   `utility.scope=same_known_columns_target_prediction_on_nonmembers`は、同じknown列から同じ
   targetを予測するnonmember上のlossです。member lossと別に読みます。下流taskや臨床的有効性には、
   そのtask・対象・label・学習/確認role・metric・独立単位を明示した別の評価が必要です。
   [utility研究の契約](utility_study.md)へ進み、属性予測の数値を別taskの成績へ移しません。
4. **原著に由来するmethod名で実行できた。原著pipelineを再現したか。**
   推定器の数式適応と、原著の入力・前処理・generator学習・fit/predict権限・score尺度・
   同点/fallback・依存環境まで照合したpipeline再現は、比較対象が異なります。
   [method claim scope](method_claim_scope.md)と個別の原典/source-bound比較を確認します。
   I/O成功やhash一致だけでは忠実性や性能を認定しません。project独自specにはその原sourceを記します。
5. **seedを共有した複数method/cellやseed反復は、独立人口の反復か。**
   seed整数の同異だけでは独立性を示せません。旧runnerでは`partition_seed`が所属roleを割り当て、
   `processing_seed + episode index`が生成とquery順序に関係します。configured生成はsettingごとの
   RNG初期化を持ち、旧bankの共有streamと区別します。これらをfit/sampleの独立分離とも読み替えません。
   source/corpus/queryの共有と抽出単位・roleを先に棚卸しし、独立性の根拠がない項目はunknownとします。
   人数やseed数を増やすことだけで、別人口への一般化が成立するとは判断しません。

## reportとY05/Y06を読む入口

現在のrow-MIA/AIA reportは`physical_people_identity_verified=false`、
`independent_population_draws=false`、`official_score=false`、`formal_privacy_guarantee=null`を
宣言します。これらはsource上のfieldとscopeの説明であり、本票で得た実行結果ではありません。
AIAの`utility.scope`、groupの`group_evaluation.identity_scope`、generalizeの`inference_scope`も
対象に合わせて読みます。hashは内容/来歴照合で、物理的人物・人口の独立性の認証ではありません。

Y05の予定status readerでは、`requested_until`と`verified_completed_stages`を区別し、
`truth_files_present`、`confirmation_evaluation_record`、`boundary`を別々に確認する契約です。
truth fileの存在やopening記録の欠落だけから「未開封」を断定しません。scopeを読む際は
workflowと子run pathを確認します。例えばcrossの`tasks/<task>/confirmation/`配下には、
fixedの`cells/<cell>/`とbayesの`<cell>/`という異なる子scopeがあります。
Y06の予定比較はsource byte hash/custody、query ID/順序の一致、release hash、role、unit、
AIA target/known列、seedとaudit binding、coverageを照合してsource共有を表示する契約です。
表示はhash・件数・一致booleanで行い、raw ID/truthを転記しません。同query/releaseを確認した
対比較と、別dataset・row/group・target差を分け、共有sourceから独立人口のCIを作りません。

この静的captureには`run_inspection.py`/`run_comparison.py`と`status`/`compare` CLIは未収録です。
上記Y05/Y06は導入予定の読取契約として案内し、実装済みcommandや得られたstatusを装いません。
現行の実行入口は[CLI契約](cli.md)を参照し、Y05/Y06の導入後はその版のreader契約を確認してください。

実研究は、許諾された入力・可視/秘密情報・fit/selection/calibration/confirmation role、
推定対象、source共有と独立単位を明示した別計画に登録します。未確認の独立性やtransferはunknownを
残し、例を通せたことから自動付与しません。新しい方式・仮説は個別の根拠と設定で追加できます。
既存の小規模fixtureと凍結runはその目的のまま保持し、旧receipt/anchorを変換しません。

## 静的照合に用いたsource bytes

次表はY08-W01のcapture時のSHA-256です。実行sourceへの新しいmethod監査や、例の実行済み認定を
発行する表ではありません。source/settingが変わる実行は実際のbytesへのレビューと新rootへ束縛し、
旧runの再開には保存されたsource・依存環境を使います。例全18ファイル（JSON16・所在案内Markdown2）と全package sourceの
不変性は作業証跡で照合します。

| path（project root相対） | SHA-256 |
| --- | --- |
| `examples/synthetic_mia.json` | `2e58a64a742a25dfee96da53159179108194a4a743bd33883ebf4d1780cabcaf` |
| `examples/configured_mia_matrix.json` | `6a27607d2afe6c1ab2a4cca3aa07c1f007e32dd7f55780268f159ea1b8843f28` |
| `src/shadow_zoo/runner.py` | `bf00c7a2add4586fd24a9bd5417b64e4cd392fce3ee7719cd009e47931948e9c` |
| `src/shadow_zoo/tabular.py` | `6e3afcb2caca867d6efa90a979d426d031b5785b3e22b06b555b96283beab33a` |
| `src/shadow_zoo/attribute_evaluation.py` | `ec6ef490782a495ef0175bf3765012cc8f5f3a767e07fe8b9417bdf123a00692` |
| `src/shadow_zoo/groups.py` | `16ff2c3392f02e798586989f8cb59f3a9905347e221fe321605fb319da48987d` |
| `src/shadow_zoo/methods/configured.py` | `f4b58b6ccb3fda70ab5220d70a460a05c5b6e8999682ba306984472154becae8` |
| `src/shadow_zoo/generalization.py` | `a6cc2d80cd837f35742cf19bd72972ddb85b8b95664c64ad79d31e99418e876d` |
| `src/shadow_zoo/cross_evaluation.py` | `862b2ad1bbbef59437e28ce1a320f28d810ab4d2a6be7766c01f923e9c5fbd9e` |
| `src/shadow_zoo/__main__.py` | `fcecbbf0c86a84cca0eb9d6dc14a9f61587592655e3312cb63ebba281b225308` |
| `src/shadow_zoo/release_study.py` | `b6b47679fdf4ec1acb03f6f7fbd09c96053ed7bcb4888bbc47b23077ba1b5379` |
| `src/shadow_zoo/aia_study.py` | `834ed2f953c99f4e6c2101fbdb53cdf0f221ee201f56c0866d72cdb801cdaf25` |
| `docs/calibration_contract.md` | `1a6e388dbaaa4cda798b44ab788f7d900c7567125515cb18ae795d41a2288c2b` |
| `docs/method_claim_scope.md` | `25f353deeef3747fe6581ceff928c1be88431efab9c39b25a252c141eba7802a` |
