# DP候補の前処理と公開metadataのinventory

この文書はP04-W01の公開仕様です。既存の攻撃用`TabularPreprocessor`を維持し、
DP候補に必要な入力scope、公開先、隣接差の伝播、会計根拠を整理します。
前処理validator、DP辞書・clip推定器、公開serializer、機構接続を追加したものではありません。
個別機構の形式保証、原論文再現、原実装との一致を認定する文書でもありません。

保護unit、全寄与、add/removeとreplace、固定公開入力、joint transcriptの意味は
[DP game契約](differential_privacy.md)に従います。`background`、`public=true`などの
宣言、実体hashの一致、実行者が信頼するownerの受領票は、それだけで公開性、
人物の真正性、全寄与又はDPを証明しません。未取得の実世界根拠は`unknown`です。

## 固定した一次資料と適用範囲

| 資料 | 固定版・取得日 | PDF bytes / SHA-256 | 確認箇所とこのinventoryでの用途 |
| --- | --- | --- | --- |
| [Near, Darais, Lefkovitz, Howarth, NIST SP 800-226](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-226.pdf) | March 2025 final、2026-10-19取得 | 3506553 / `36568d5056587186bcaffc7cd47a81a0b6634fc227e70bbba5787de3744e193f` | §2.4.2のunit、§2.5の保証比較、§2.7の経験的監査、§3.2のutility、§3.4.2のclip、Appendix Aのclipping parameter。PDFページ31–32、35–36、38、41、53、81 |
| [Wilsonほか、人物の全寄与を扱うDP SQL論文](https://arxiv.org/pdf/1909.01917v3) | arXiv:1909.01917v3、2019-11-25、2026-10-19取得 | 1084521 / `01e23f1d87d6b3deca6be6397aa3d5baf5f170ea6aff084e6a1e64499d32bfe6` | §1.3のmultisetと人物の全寄与、§2.1–2.2の寄与と公開key、§3.6のuser-level条件。PDFページ3–4、9–10 |

NISTのclip説明は、秘密表から閾値を決める際にもprivacy根拠が必要であることを示します。
Wilson §2.2の固有key反例は、数値へnoiseを付けても公開されるカテゴリ名から差が残ることを
示します。この文書のtoyへの適用はZoo独自の仕様上の導出です。SQL機構やその著者実装を
Zooへ移植したものではなく、著者コードの同等性・依存closure監査は本作業の対象外です。
経験的な攻撃非検出やutilityの改善を、前処理込みのDP証明として使いません。

## 攻撃用と秘密生成器用の情報流

| 経路 | fitで読む実体 | transform/sampleで読む実体 | 到達先と主張の範囲 |
| --- | --- | --- | --- |
| 既存の攻撃用 | 許可された可視背景B、schema、順序付きfeature columns | B由来stateと可視release C / B / query | 攻撃callable、ownerの入力準備artifact・prediction receipt。Bが当該gameで固定公開なら可視入力の計算。背景の法的公開性や保護scope外であることは別のowner根拠が必要 |
| 現在のempirical生成control | 秘密member、schema、params、研究seed | 生recordsを含む保存model、sample count・seed | 私有modelからreleaseを生成。`formal_privacy_guarantee=None`を維持し、DP学習stateと扱わない |
| 将来のDP候補 | 固定公開state又は根拠付きDP学習state又は前処理全体の証明、秘密member | DP学習stateだけの後処理と主張するsampleは、そのstateと固定公開入力だけを読む。秘密member再参照は別event又は全体証明へ含める | 公開release、公開model/state、metadata、件数、hash、失敗・停止・選択結果をjoint transcriptへ列挙。具体的接続と保証は未実装・未承認 |

既存の`prepare_mia_inputs`は`full=schema.columns`、対象methodが数値列を必要とするときは
`numeric=schema.numeric`のstateをBからfit又は再検証します。数値平均と標準偏差は`ddof=0`、
標準偏差が正でない場合のscaleは1、カテゴリは観測値をsortしたlevelsと末尾のunknown binです。
`transform`は既存stateを読むだけで、辞書を拡張せず、数値へclippingを行いません。

明示許可された`fit_role=member/fit`も`TabularPreprocessor.fit`の既存APIでは可能です。
これは入力権限の契約です。DP候補へ接続できるという承認や、生成器がこのpreprocessorを
現在使っているという意味を持ちません。ここでその既存APIを変更しません。

## state全keyとserializerの四軸inventory

「公開先」はDP候補についての分類です。下表のowner用保存は私有運用の要求であり、
既存runnerにOSのアクセス制御や外部公開防止が実装されているという主張ではありません。
現在のrun output全体をそのまま公開してよいとは判断しません。

| key / field | private access・入力scope | public output・公開先 | 隣接差の伝播 | accounting・公開根拠 |
| --- | --- | --- | --- | --- |
| `state.schema_version` | ソフトウェア定数 | 固定版名は公開候補 | 定数なら変化しない | 秘密表に依存しない定数であることをsourceへbinding |
| `state.schema.columns` | 呼出元のschema。列名の抽出元は別途owner確認 | 固定公開schemaの場合のみ公開候補 | 秘密表から列名を選ぶとkey集合・出力順・次元が変わる | 公開pin、DP選択event又は全体証明が必要。role宣言だけならunknown |
| `state.schema.numeric` | 呼出元の列型分類 | 固定公開schemaの場合のみ公開候補 | 秘密型推定に依存すると計算枝が変わる | 同上。現TableSchemaの型整合検査は公開根拠の検査ではない |
| `state.schema.categorical` | 呼出元の列型分類 | 固定公開schemaの場合のみ公開候補 | 秘密型推定に依存すると辞書・次元が変わる | 同上 |
| `state.columns` | 呼出元の順序付きfeature選択 | 固定公開featureの場合のみ公開候補 | 秘密選択なら可視列・順・次元を通して差が残る | 選択根拠と公開eventを別に確認 |
| `state.fit_role` | 呼出元の宣言 | 公開が必要ならrole名自体のscopeを確認 | 秘密情報でroleを切替えると枝・metadataが変わる | 許可roleは入力権限でありDP根拠ではない |
| `state.allowed_fit_roles` | 呼出元の許可集合 | 公開が必要なら固定許可集合のみ候補 | データ依存の許可変更を出力へ伝播し得る | 権限情報とprivacy costを別管理 |
| `state.reference_sha256` | schema全列のreference行を順序付きrecordsへ直しdigest | 原則owner私有。公知referenceの再計算可能hashは別途公開根拠を確認 | 内容・並び・件数の変更でhashが変わり得る。衝突耐性はDPではない | 秘密hashの公開を無償と認定しない。公開pin又はその公開を含む別根拠が必要 |
| `state.reference_rows` | referenceの行数`len(reference)` | 原則owner私有。公開が必要な件数は個別根拠 | reference自身が秘密入力ならadd/removeで変化。replaceでもunit全寄与の行数が異なれば変化し得る | 保護表から独立な固定公開referenceの件数不変と、秘密入力に対する固定行数の隣接定義を区別して根拠を記す。一般に0 costへ置換しない |
| `state.parameters[column].kind` | schemaの列分類 | 固定公開schemaに従う場合のみ候補 | 型推定/列選択が秘密依存なら枝が変わる | schemaと一緒に根拠を結合 |
| `state.parameters[column].mean` | referenceの数値列全行 | raw member由来はowner私有 | 1unit変更で共有meanが変わり、残る多数行の変換値へ伝播 | 固定公開reference、DP推定event又はend-to-end証明が必要 |
| `state.parameters[column].scale` | referenceの数値列全行。正の標準偏差又は定数列fallbackの1 | raw member由来はowner私有 | 全行の分母・fallback枝が変わる。固定clip値ではない | 同上。数値有限性やscale>0の検証は感度証明ではない |
| `state.parameters[column].levels` | referenceのカテゴリ集合をsort | raw member由来はowner私有 | 固有カテゴリの有無でkey・one-hot次元が変わる | 公開domain又はDP辞書event又は全体証明が必要 |
| `state.parameters[column].unknown` | 実装定数`separate_bin` | 固定policyは公開候補 | levels固定時は辞書未収載値が同じ末尾binへ。levelsの漏洩は修復しない | 固定policy・domainを同一settingへbinding |
| `as_dict().state` | 上の全8 top-level keyを複製 | owner用のportable state。公開allowlistではない | 秘密平均・辞書・hash・件数を丸ごと含み得る | raw `as_dict()`全転送を将来のDP public exportへ採用しない |
| `as_dict().sha256` | 上のstate全体のJSON digest | 原則owner私有。公開state自体が承認済みならそのhashも別に列挙 | private keyを削除せずstateをhashしても秘密依存は残る | 内容照合用でありprivacy eventや保証を置換しない |

`schema_version/schema/columns/fit_role/allowed_fit_roles/reference_sha256/reference_rows/parameters`
がstateの全8 top-level keyです。`parameters`は各数値列の`kind/mean/scale`、
各カテゴリ列の`kind/levels/unknown`、schemaは`columns/numeric/categorical`の全keyを上表に
対応させています。`from_dict`のfield/hash/有限値検査と`check_reference`のschema/列順/role/
reference hashの検査は保存stateの再利用契約です。現実の公開性、人物の交差やprivacy eventの
検証へ置き換えません。`check_reference`は`reference_rows`自体を行数と再比較していないため、
そのfieldを単独の行数証明とすることもできません。

## 未実装のDP候補settingと必要な公開allowlist

以下は後続P04-W02へ渡す仕様分類です。新しいvalidator APIや既存stateのschema拡張を
実装済みとして扱いません。candidateを増やすときはそのsettingの行を追加し、根拠を記録します。

| setting | 入力scope / private state | 公開するfieldと公開先 | 隣接差・後段成立条件 | cost根拠と現在のgap |
| --- | --- | --- | --- | --- |
| A 固定公開domain・scale・clip | 保護表に依存せず固定したschema/列順/domain/scale/clip/unknown policy。秘密memberはそのstateで変換 | 公開model/releaseに必要な固定fieldだけ。参照表が既に公知ならその公開pinを別途列挙 | 各rowに同じ固定写像を適用。rowのadd/remove又はreplaceを保つ範囲、人物の全寄与、後段が必要とする寄与・感度の条件を個別に確認。一律の寄与数上限を要求しない | 当該保護scopeに対し追加秘密依存がないことの証拠が必要。公開性/権利/時点/memberとの重複のowner資料はunknown |
| B DP学習state | 秘密memberから平均・scale・辞書・clip/rare選択をDP推定。raw値とnoise seedはowner私有 | 承認済みDP出力だけをstateとして公開。raw reference hash/件数を追加しない | 学習stateの各可能な出力で後段の隣接/感度と条件付き保証が成立するか確認。単にnoiseを足したとの宣言で済ませない | source/params/入力scope/公開transcriptを結ぶP03 eventと合成根拠が必要。推定器、accountant、必要なclip/寄与制約は未採用・unknown |
| C 前処理込みの個別証明 | 秘密表から共有stateを学ぶことも含む全合成写像 | 証明に含まれるrelease/state/metadataだけ | `M(T(D))`を実際のD0/D1で比較し、Tにより何row・何unitが変わるか、追加公開stateも含めて証明 | 後段MだけのDPから自動継承しない。証明source/設定/domain/隣接/失敗枝/会計を固定する必要。具体的証明は未取得 |
| D raw member state | 生mean/scale/levels、秘密clip/rareリスト、元records、reference hash/件数 | owner私有保存。無保護の公開を承認しない | stateを非公開にしてもTを通るreleaseへ差が残り得る | DP claimはunknown。raw stateを0-cost event又はDPモデルとしない |

P01の`public_inputs.preprocessing_state`はD0/D1で同じbytesを持つ固定公開入力です。
Aの固定stateはこの参照へ結びます。B/CでD0/D1ごとに秘密表から作るstateは、機構の内部又は
公開joint transcriptの一部として扱い、両側で異なるstateを固定公開入力へ入れてP01の一致検査を
緩めません。以前公開したDP stateを固定入力とする別protocolでは、そのstate参照と親event、
総transcript/costを保持し、固定stateに条件付けた評価と全体の保証を区別します。

clipの上下限、選択された希少群とその選択閾値・群名・支持数、出力dimension、総公開行数、
fit/sample回数、処理成功/拒否/停止理由も公開transcriptの確認欄です。
現在のTabularPreprocessorにはclip・希少群選択のfieldや計算はありません。
将来の設定に追加したときは、入力scope、公開先、差の伝播、根拠の四欄を追加します。
raw生統計・owner ID・crosswalk・秘密truth・私有entropy/seedをpublic serializerへ流しません。
研究seedを公開してよいという既存controlの運用から、DP noise seedの公開許可は導きません。

同一保護scopeで追加秘密依存がない固定公開stateは、適用条件を満たす場合に追加のprivacy
costを生じない計算として説明できます。元の公開referenceやDP stateの作成costまで消すものでは
ありません。DP学習stateのsampleがraw memberを再参照するなら、DP出力だけの後処理では
ありません。複数sample、再fit、再開、retry、選択の各公開をP03/P09側で別途追跡します。

## ownerレビュー用の隣接反例

表のD0/D1は人工のrow multisetで、replaceする1row以外を固定します。
機構を実行した経験的結果ではなく、式と出力fieldの手計算です。
person単位へ使うときはその人物の全寄与を差とする別の対応が必要です。

| case | 隣接入力 | どの出力に差が残るか | 公開先の判定・必要資料 |
| --- | --- | --- | --- |
| E1 定数列と共有scale | D0=`[0,0]`、D1=`[0,1]`。meanは0→1/2、scaleは定数列fallback 1→1/2 | 同じままの最初の0も変換値0→−1となり、変換表は`[0,0]`→`[-1,1]`。平均・scale・state hashにも差が生じ得る | raw stateはowner私有。非公開でも後段へ1row差をそのまま仮定できない。固定公開scale又は全体感度/DP学習根拠が必要 |
| E2 固有カテゴリ | D0=`[a,a]`、D1=`[a,z]`。sorted levelsは`[a]`→`[a,z]` | 辞書名z、one-hot+unknown次元2→3。数値scoreだけへnoiseを足しても辞書公開の差は残る | 生levelsを公開しない。公開domain `[a,z]`を両側で固定するなら次元3は不変。未収載値はunknownへ写し、自動辞書拡張しない |
| E3 極端値とclip選択 | D0=`[0,2,3]`、D1=`[0,2,10]`。上限を秘密max/2、下限を0とする提案では上限3/2→5 | clip閾値自体が異なり、同じままの2のclip結果も3/2→2となる。変更row以外への伝播と後段noiseの較正を点検する必要がある | 秘密max/2方式は現実装ではないtoy。clipを秘密から決めるなら、その公開/内部利用を含む根拠が必要。NIST §3.4.2に対応 |
| E4 群名だけの公開 | D0=`[a,a]`、D1=`[a,z]`で「出現数1の群名だけ」を公表する提案 | rare listは空→`[a,z]`。群名zの公開イベントは0→1で、countを隠しても区別できる | 群名/支持数/選択bitを全て公開欄へ。後段の数値集計だけの保証へ含めたことにしない。Wilson §2.2に対応 |

E2/E4の決定的な公開fieldだけをそのまま出力するtoyでは、zが現れるイベントの確率が
0と1です。このtoyの隣接関係で有限epsilon・delta<1を持つとの主張とは両立しません。
実候補が同じfieldを公開するか、別のrandomizationや公開domainを使うかは設定ごとに確認します。

追加のmetadata点検として、add/removeの`[a]`と`[a,a]`では行数1→2です。
両表のraw digestが異なることを実bytesで確認した場合、そのdigest公開イベントも区別します。
hashが常に異なるという数学的主張はしません。固定行数のreplaceで行数が同じでも、
値・順序・辞書由来hashには別の根拠が必要です。群名をhashへ置換しても同じ公開点検を行います。

ownerが各caseへ記入する欄は`setting_id / unit / adjacency / protected_source_scope /
public_reference_pin / private_state / export_fields / consumer / propagation /
proof_or_privacy_event / source_sha256 / parameters / status / missing_evidence`です。
上表は公開toyの静的点検済みです。実owner資料、実candidateの保証、実世界の人物scopeは
未提供の欄をunknownとして保持します。hashやIDの一致を人物の独立性へ読み替えません。

## 保存・再開・公開の境界

| stage | 現在確認できる動作 / 後続候補の要求 | 未確定条件 |
| --- | --- | --- |
| 宣言・prepare | schema/role/参照hashの来歴を確認。現runnerは入力準備artifactへstateを保存する | ownerの公開性、権利、同意、人物/施設/期間の重複は実資料待ち |
| fit | 秘密統計の計算と公開stateの生成を区別。DP学習を使うならevent/source/paramsを結ぶ | DP前処理推定器・noise/RNG・会計は未実装 |
| transform/sample | fixed stateを読み、raw再fit・辞書拡張・秘密品質補正の有無を点検 | 実DP candidateの全runtime closureと後段の感度証明が必要 |
| 保存・再開 | v1 stateはhash/参照bindingで再利用する。新DP stateは別schemaと根拠参照を持つ後続設計 | crash/retryでの再fit・公開済みtranscript・event重複/欠落を防ぐP03実装と動的監査が必要 |
| export | 現`predict_bank`のmetadataへstateが入り、runnerはmetadataをreceiptへ保存する。DP候補は公開先別allowlistを設ける必要 | 現run outputの実ACLと外部露出は本静的レビューで認証していない。公開summaryを実装済みとしない |

公開allowlistを将来作る際は、定数policyと承認済み公開stateを列挙して新しいdictを構成し、
raw stateやreceiptからprivate keyを推測して削る方式へ頼りません。
秘密reference hash、raw件数、owner資料参照、保護IDは私有receiptへ残します。
公開するhashは承認済み公開payloadのhashであることを明示します。

## source bindingと後続の受入

2026-10-19に静的確認した実装は以下です。行番号は閲覧の目安であり、SHA-256がbytesの識別子です。

| 正本・symbol | 確認内容 | SHA-256 |
| --- | --- | --- |
| `src/shadow_zoo/preprocessing.py` `reference_hash / TabularPreprocessor.fit/as_dict/from_dict/check_reference/transform / fitted` | role、全state key、sd/辞書/unknown、digest、再利用 | `926a21a2958632db129c062b64ffeb67b86d89c035e823a4c9ee95b23aa95af7` |
| `src/shadow_zoo/tabular.py` `prepare_mia_inputs / predict_bank / generate_bank` | full/numeric背景state、metadataの転送、非DPcontrolとの境界 | `6e3afcb2caca867d6efa90a979d426d031b5785b3e22b06b555b96283beab33a` |
| `src/shadow_zoo/contracts.py` `TableSchema` | 順序付き列、numeric/categoricalの全分類 | `6bf3ec78ff275c22bc14abe9ddb5d3f00796e7cc9742165108b7c12f118fe2da` |
| `src/shadow_zoo/dp_contract.py` `_validate_protocol / validate_neighbor_pair` | P01固定公開stateの宣言とD0/D1一致。今回source変更なし | `5995ae0c891c93822512be5d8c24ceb91cfbefaef95447caf03332b379d09c8d` |
| `src/shadow_zoo/input_contracts.py` `validate_table / mia_contracts / check_contracts` | 非空表、有限数値・カテゴリ型、method別入力条件。公開性やDPの検査ではない | `251a3887d58fa7ba16c9d5922836b631bfdbb29933c551878d90a78baf111f8f` |
| `src/shadow_zoo/runner.py` `_save / prepare / _stage` | prepare artifact保存、callable paramsへの転送、receipt metadata保存 | `f482e549483812dbd0fa6a804fb579a525cf14a313d704581f6fb9b96caa7607` |
| `src/shadow_zoo/artifacts.py` `json_bytes / publish_json / publish / reference / verified_json` | JSON、immutable leaf、path/hash照合。公開allowlistを実装する関数ではない | `834e11b41b805533e59fe7f5c1ef3a6bfc4dc6bf54a96c706643cfcc8195cb2b` |
| `src/shadow_zoo/learning.py` `fit_empirical / sample_empirical` | 現在は計算正本へのfacade | `9298c54f88cfc686e11e6f0278f226d2803053dd913c8a71db6a46945c2c563b` |
| `src/shadow_zoo/methods/generators/empirical/lifecycle.py` `fit_empirical / sample_empirical` | 現正本は生recordsを保存し、sampleで再参照。保証None | `20c600094315e2572b8aa276915a340edb4645bf0dd78a8192d5fbd9097df912` |

P04-W01の受入対応は、全fieldの入力scope/公開先がstate inventory、攻撃/生成器の区別が
情報流表、未証明の根拠と次条件がcandidate表・owner反例表です。
state全keyとserializer wrapperの一対一対応、全setting分類、4反例を静的に確認します。
文書とsource hashを結ぶ私有reviewを保持し、原典PDFのbytesとrender目視記録をそこへ結びます。

P04-W02はこのinventoryから新規の`validate_dp_preprocessing`と公開serializerを作る別workです。
公開pinなしのmember state、未監査DP辞書、参照hash不一致を受理せず、P01の固定公開stateと
P03 eventへbindingする必要があります。本作業はそれらを実装又は完了したことにしません。
新source・setting・export先・clip/domain・群選択へ変更するときは新しいsource-bound reviewを
作り、必要な数値・lifecycle・公開payloadの動的監査後に個別の接続を判断します。
