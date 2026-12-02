# 生成器比較と許可入力の契約（O01-W01）

`input_contract=zoo.generator_roles.v1` の決定記録。既存の `ContextGeneratorLifecycle` と `ContextualRegistry` を再利用し、明示 adapter 名で選ぶ。新しい public class/registry は作らない。この文書と対の JSON は仕様であり、adapter 登録、runtime preflight、保存 reader、学習・sample・export を実装した記録ではない。数値性能、DP、OS 隔離の成立も主張しない。

## 1. 比較対象と現実装

| 経路 | fit / sample | 必須入力と個数 | state / provenance / 保存 |
|---|---|---|---|
| legacy learning | `fit_empirical(member,schema,seed,params)` / `sample_empirical(model,count,seed)` | member のみ。sample は正の count | 私有 dict に records/schema/params/seed。汎用 provenance envelope はない。`GeneratorLifecycle` に `source_files` があるが Callable の具体署名は強制しない |
| legacy context | `GenerationContext(schema,member,background,seed,config,parent=None,owner_labels={},owner_schema={})` / `generate_context(context,params)->(outputs,metadata)` | member と B が必須。一括生成で各出力 m=n | context class は fit 済み state 型を定めない。optional parent は n、各 label は shape(n,) を検査。意味や権限の認証ではない |
| legacy clinical | `fit_generator(member,background,rare_mask,config,schema,recipe,fit_seed)` / `sample_generator(fitted,rows,sample_seed,*,outcome_seed=None,prefecture_seed=None)` | 明示 clinical 入力、rare_mask と機構固有 RNG | `FittedGenerator(mechanism,recipe,schema,config,model,audit)`。dataclass は汎用 safe 保存形式ではない |
| 新 role 契約 | `fit(tables,schema,seed,params)->private_payload` / `sample(private_payload,count,seed)->DataFrame` | adapter ごと required=allowed、独立 count | 既存私有 `ModelState` / `TrainingProvenance` を再利用。O10 envelope は追加検査への設計対応で未実装 |

現在の learning facade の `default_learning_registry` は `empirical_controls` version **2**、canonical empirical の `IMPLEMENTATION_REVISION` は **1.0.2**。原計画の旧通常 v1 や旧 snapshot を上書きしない。実体は `methods/generators/empirical/lifecycle.py`、configured は `methods/configured.py`、clinical は `methods/generators/copula/lifecycle.py` にある。数値 body の新規監査合格をこの署名比較から導かない。

`ContextualRegistry.register_generator` は name/version/input_contract、callable と重複を調べるが、fit の署名・役割・fit 済み状態を保証しない。`ContextGeneratorLifecycle` に `source_files` はない。既存 runner の source inventory を参考に、O10 が adapter、実 function/helper/native 依存、個別 params と spec の実 bytes を source-bound manifest に閉じる。別 registry で補わない。

sample 単独性も経路ごとに区別する。empirical sample は保存 dict を読み、`fit_empirical` を呼ばないという静的観察であり fresh-process 検証ではない。configured は split sample を持たない。clinical は一様な独立 sample ではなく、機構ごとに保存した state から標本を生成する。各分岐は cached state を使うが helper/backend の動的検査は未実施。`arf30` は内部 `forge(2*rows)` 後に trim するため公開 m と内部 draw を分ける。新 v1 の no-refit/payload-only は将来要件で、既存 clinical 全体が適合済みとはしない。

## 2. 役割と前処理の決定

`tables` は adapter が宣言した role の写像で、`required_roles == allowed_roles` とする。role の省略は本当に key がない状態であり、`None`、wildcard、全権限指定とは異なる。必須 role の欠落、余分 role、null、空 dummy table を fit 前に拒否する。`params` へ隠し table、truth、callback、path loader を運び込まない。

| 仕様 profile（未登録） | required = allowed | sample count |
|---|---|---|
| identity_member_v1 | `{member}` | fit n と完全一致。部分抽出は別名 |
| bootstrap_member_v1 | `{member}` | 正の native int m。n と独立 |
| background_null_v1 | `{background}` | 明示された正の m。member を補わない |
| declared_member_background_v1 | `{member,background}` | 正の m。機構の実装・監査は別途 |

全 profile の parent/owner_labels/owner_schema 権限は空。別名 profile が権限、型、用途、source を明示した場合に限り拡張を検討する。現在の clinical rare_mask 経路はその既存の明示 profile として維持し、汎用 role へ rare 真値を移送しない。

schema は許可された可視列とその順序を定め、`validate_table` による値・shape 検査も適用する。列名の変更で private truth を可視化しない。schema/値検査は入力所有者の認証ではない。新契約の seed は native `int` で `0 <= seed < 2**32`、count は native `int >= 1`、bool は拒否する。旧 clinical の int/NumPy int の振る舞いを変更したとは主張しない。返却行数は count と一致しなければ seal 前に拒否する。

旧 context を橋渡しに使うなら、まず `context.validate()` で実 member+B、parent/label の行整合を検査し、その後に宣言 tables だけを owned copy する。context 全体や labels を自動展開しない。member-only/B-only の直接 fit に旧 context は必要なく、dummy を挿さない。`generate_context` の B donor 方式も member の n を使う一括生成であり、新 B-only lifecycle と同一視しない。自動 API 移行や旧 `GenerationContext.validate` の緩和はない。

対の JSON の有限判定表は member-only、B-only、member+B、欠落、null、余分 member/B/rare_mask/owner_labels/parent/owner_schema、dummy、schema、seed、count、旧 context の行整合を列挙する。これは型付き descriptor の仕様例で、DataFrame や実 adapter の検査結果ではない。

## 3. game と可視入力

三つは version 付き protocol ID であり、既存 CLI/registry に追加済みの ID ではない。

| game_id | 攻撃へ渡せる入力 | evaluator / owner に残す情報 |
|---|---|---|
| row_release_mia | 公開 S、許可 B、許可 query 属性 Q、可視 schema、公開機構知識、fresh opaque 整列 token | member、membership 答え、私有 state/weights/provenance、source/population/lineage ID、rare/confirmation truth |
| known_column_aia | S/B、known_columns だけの Q、公開 target 名と task/schema/機構知識、整列 token | Q の hidden target、membership/rare/confirmation truth、私有 state/provenance/ID |
| model_public | 宣言 task の S/B/Q/schema と、別途審査した model projection 又は query API のみ | owner 私有 records/provenance/ID と evaluator truth。projection 未定義なら export しない |

公開 B/S の許可 target 値や、明示的に許可された開発 fit label は、対象 query の hidden answer や confirmation truth と別である。predict 時に fit label sidecar を再送しない。生成器には adapter の fit roles/schema/seed/params のみを渡し、Q や evaluator truth の権限を自動追加しない。private source ID、rare 真値、confirmation truth は tables、params、payload、metadata、log、filename のどこにも迂回させない。既存 query_id の文字列検査だけでは匿名性を証明しない。token と private mapping の所有・切離しを実行前に確認する。

identity は意図的な row disclosure の比較端点であり、privacy の弱い推定器という一般順位を作らない。同一 record が複数ある場合、exact match だけで個人 membership は確定しない。model exposure が異なる game の score を同一推定対象の証拠として混ぜない。

## 4. 私有 wrapper と O10 の対応

既存 `ModelState(method_id,payload,provenance,schema)` と `TrainingProvenance(input_hashes,population_ids,lineage_ids,role,source_contract)` を runner 内で再利用して validate する。現 validation は非空・hash 形式・ID 重複・role 列挙、method/schema の一致を確認する。実 table hash、権限、issuer、fit 実施、population と lineage の意味関係、payload 型、依存/source/params/fitseed/status は保証しない。frozen dataclass も payload の深い不変性を保証しない。

新 fit では provenance.role=`fit`、source_contract=`zoo.generator_roles.v1`、input_hashes の key は許可 role と完全一致。ordered fit table の observation は canonicalization_id/version、schema hash、行数、table hash を独立に保持した期待値へ対応させる。列順、型、missingness、行順、raw file と parsed table の差を残す。record identity/multiset hash を ordered fit hash に置換しない。ここで新 canonicalizer は実装しない。

population/lineage ID と provenance は runner 私有。sample callable の引数は **payload/count/seed** だけで、wrapper や ID を渡さない。payload に機構上必要な私有 records があることは認め、そのまま owner_private とする。ID/answer truth を payload に隠すことは認めない。sample は保存済み payload だけから生成し、fit table/file/network の再読取や refit をしない、という将来実装の要件である。fresh process 検証済みの主張ではない。

| 現行型の検査 | O10 model-envelope-v1 が追加する設計要件 |
|---|---|
| provenance hash の形式、role、非空 ID/重複 | role/source_contract の厳密一致、独立した許可 fit observation、issuer と期待 population/lineage の照合 |
| method_id/schema の一致 | adapter/version、source/helper/native 依存/spec、canonical params、fitseed、schema/role binding |
| payload: Any | 明示 kind/codec/version、完全な fitted status、payload size/hash、kind 固有 shape、sample 前拒否 |

O10 は AA01 `model_state_contract.md` の共通 state/binding/status と AA06 strict payload codec に対応させる。`model-envelope-v1` はこの決定時点では reader 未実装。現 codec `shadow-zoo-model-payload-v2` は empirical/logistic/visible_selector の明示 payload を検査するもので、汎用 authenticated envelope でも公開許可でもない。未知 codec、欠落/不完全/failed state、source/依存/params/fitseed/schema/role/hash/size/issuer 不一致は sample 前に拒否する。別手法への代替、暗黙 refit、旧 metadata の推測、pickle/任意 object 復元をしない。clinical FittedGenerator の保存は専用 kind codec と別監査が必要である。

## 5. 情報予算、計算予算、格納

情報予算は game、actor/stage ごとの役割、n/B の行数と許可された人数・重なり観測、外部事前学習の artifact hash/由来/入力許可、公開 schema、model/gradient/query access、release m/累積公開 M/回数と link 方針を宣言する。外部事前学習なしは明示 `none`、不明は unknown と理由・次条件を残す。hash は認証、独立人口、入力許可の証明ではない。

計算予算は別欄に fit/sample 呼出し数、cache reuse、optimizer epoch/step、内部生成/棄却/trim 行数、worker/BLAS、実測 RSS/時間/device/backend を記録する。公表 m と内部 draw を同一視しない。未実測は null と理由、optimizer なしは not_applicable とする。仕様算術例の fit 1回・sample 2回・m=[2,4]・M=6 は実行測定ではない。n/m が同じでも情報・計算が等しいとは限らず、計算費用は方法の研究価値や catalog 掲載可否を決めない。

owner_private には fit table、raw private payload/records/weights、wrapper/provenance/ID mapping と期待 binding を置く。row-release 公開物は S、許可 schema/機構説明、private ID/truth/state を除いた receipt。identity の S への値公開は明示した端点だが、私有 state dump を追加許可しない。model_public の projection は別 game の別判断であり、codec 合格による自動公開はない。実格納先・owner・権限は未配置で、実行/export 前に確認する。

## 6. fit・選択・calibration・confirmation と seal

1. source fit は宣言された owner 許可 role のみ。設定別 source/spec/依存/params/観測と権限を実行前に固定する。
2. 開発/選択は専用に許可されたデータと label のみ。開いた batch の input/仮説/arm を固定し、将来の catalog は開いたままにする。
3. 全予定 arm/world の prediction、coverage、plan/source receipt を検証してから、専用 calibrator が known-nonmember calibration truth を使う。attack/generator へ truth を渡さない。
4. calibration 後に threshold policy/scope/unit/aggregation/predicate/permission/source を seal する。threshold receipt を calibration より前に要求する循環は作らない。
5. 全 prediction と threshold seal の検証後に evaluator が confirmation truth を開き採点する。変更・結果への適応は新 version/batch の development として記録し、旧 seal を書き換えない。

欠落 state や未確認権限は owning boundary で拒否し、実際の理由と次実行条件を残す。この仕様は新 exception class や CLI code、OS 分離、鍵配置を実装した証拠ではない。旧 API/source/lock/receipt は維持し、変更 bytes で旧 run を再開せず新 output を用いる。旧 export は hash 付き read-only とし、欠損項目を推測しない。

## 7. 根拠と受入範囲

原 `themes/O.json` の O01-W01 全8 steps、4 acceptance と静的 validation を対の JSON に原文・canonical hash・対応表で保持した。backlog/integration/current delta と独立 review の修正を参照し、旧 V2 別 registry 案は採用しない。contract/class の判断と methods の原著照合・実装監査は別である。接続予定の各設定はその params、依存、実 source bytes と監査 revision を実行前に結び、静的判断に残る数値/backend/RNG/serializer/lifecycle/interface はその後に有限 dynamic audit を行う。未接続の方法は不足理由と次条件を残す。

source snapshot と symbol 行範囲は対の JSON `source_bindings`。AST inventory は場所を示す補助で、全 symbol の意味や数値 body を承認した一覧ではない。監査範囲は `reviewed_scope` の署名/roles/state/権限差に限る。source binding は captured HEAD の bytes に対するもので、以降の共有 source の同一性を主張しない。
