# Backend binding v2 — package 0.2.0

G01-W02の新bankは`setting-contract-v2`を使い、`MethodAudits.require(...,
required_schema="v2")`を必須とする破壊的変更です。v1票は読み取り互換を持つ別形式で、
新bankの実行を認めません。古いrunは元のsource/dependency/plan snapshotで再生します。
旧checkpoint、receipt、source、plan anchorを書き換えず、新sourceでは新runを作ります。

| Registry adapter | 新版 |
|---|---:|
| clinical_processing | 2 |
| clinical_mia | 3 |
| clinical_aia | 2 |
| configured_processing | 2 |
| configured_mia | 2 |
| configured_aia | 2 |

## 実設定をreviewへ結ぶ

現在のclinical builderは次のsignatureです。

```python
api.request_contract(
    request, track, columns, *, schema,
    attribute=None, config=None, owner_schema=None, runtime_closure=None,
)
```

`columns`はClinicalColumns、`schema`は実際のTableSchemaです。generatorでは実行する
configとowner_schemaを渡し、schema.ranges/population.age_rangeも実値へ照合します。
MIAは全属性query、AIAはAttributeTaskのtarget/known_columnsと出力意味を結びます。
clinical profileの全role対応、前処理、parameter、到達するserviceをreview前に固定します。
config/task/backendだけを変更して旧票を使うと、計算本体又はservice使用前に拒否します。
caller-owned dictは入口でsnapshotし、reviewした設定と実行値のaliasを残しません。

configured側は次のsignatureです。

```python
configured.setting_contract(
    setting, schema, track, *, attribute=None, profile=None, runtime_closure=None,
)
```

clinical settingのprofileは`columns/config/owner_schema`を含めます。schema-generalな
array kernelとclinical profileは別です。method parameterへseedを埋め込まず、実行seedは
runnerへ渡します。output labelと実行seedはsetting hashを変えず、runの設定とplan lockは
変わります。独立RNG streamと元のquery順・同点規則・raw尺度を保ちます。
到達しないserviceはsetting identityへ含めません。runnerのlegacy backend環境契約は
全contextを保持し、backend変更後の旧run再開は拒否します。

## 直接profile入口

```python
api.generate_profile(requests, context, columns, *, static_audit=None)
api.predict_profile(
    requests, episode, columns, *, models=None, auxiliary_releases=None,
    metadata=None, static_audit=None, config=None, owner_schema=None,
)
```

これらもpublicな監査入口です。static_auditの省略又はv1票では本体へ進みません。
予測側はepisode.schema/attributeと実configを同じreviewへ結びます。生成側はcontextの
config/owner_schemaをsnapshotします。低水準のpure kernelと`using_backends`のraw APIは
維持します。raw APIを呼べることは監査接続の承認を意味しません。

## 一つのBackendBinding

型の正本は`methods/backend_contracts.py::BackendBinding`です。service/module/qualname、
source_artifact_digest、dependency_manifest、config、declared_state_digestに加え、
backend ID/version/ABI、入力role/column、出力尺度、ties/fallback、state_policy、
loaded_code_digest、availabilityを持つdata-only宣言です。callableやpayloadは格納しません。
source hash、module名又は宣言文字列だけで任意closureを証明したとは扱いません。

`describe_backend(service, function, **declarations)`は実体のmetadataを捕捉します。
監査時は実関数とobserverの`__globals__`がcanonical moduleの実辞書であることを確認します。
同じsource/codeでも別globals辞書を読む関数は、状態観測との対応が未確認なので拒否します。
関数の`__builtins__`もcanonical interpreterの実辞書と同一であることを確認し、別辞書を
保持した関数を拒否します。interpreterのbuiltins内容自体の任意改変を認証したとは扱いません。
その上でsource bytesを実行せずcompileし、一意な同qualnameのCodeTypeとactual loaded bodyを
照合します。sourceのfuture directive、実interpreterのoptimization、dont_inherit=Trueを
使い、filenameだけ再帰的に正規化します。古いloaded bodyと書き換えた新sourceから
新descriptorを作る場合も拒否します。defaults/stateは別照合です。decorator/AST変換等で
対応不明な場合は接続未確認とし、具体的な変換来歴とloaded/source照合policyを次条件に残します。

`backend_contract(services=(...), audited=True)`は明示したserviceだけを宣言し、
`audited_backends(contract)`は認可時snapshotをentry/使用直前/使用直後/exitへ照合します。
未宣言service、bindingのない外部関数、途中のContextVar/実体/設定差替えは出力前に停止します。
no-argument `backend_contract()`とraw `using_backends`のlegacy意味を保持します。

nativeはnearest_time/pool/activateと、欠落generate_release/synthesisを明示identityで結びます。
nearest_time/blocked_nearest、pool_predictions/covariance_density_confidence等の実Zoo symbolを
個別source/loadedCode policyに記録し、COLUMNS/CATEGORICAL/QIの実値とsourceも結びます。
数値式を変更せずhelper単体のcode交換やschema定数変更を旧bindingで通しません。
native collectorはNumPy/pandas/SciPyのactual installed distribution versionを読み、
reviewed pinとの相違・欠落を使用前に拒否します。記録するversionも照合済み実値です。
installed metadataの照合と、実loaded code・artifact/origin/ABIの証拠は別層です。
任意native memoryの認証ではありません。data-only外部backend記述へこのimportを追加しません。

## 宣言stateと実run state

`declared_state_digest`はstate schema/provenance/change policyの構造identityです。
実際のfitted state、観測値、seedはこのhashへ混ぜません。純JSON global stateを扱う接続は
全stateを覆うsource-pinned zero-argument observerを別にreviewします。
`state_policy.observation_scope="complete_declared_service_state"`と実`observer_contract(...)`
全dictを結びます。設計文書の説明文字列はそのdictの代用になりません。

`using_audited_runtime(closure, *, run_state=None)`ではcanonical G05 AuditedRuntimeClosureと
T04のRuntimeManifest/ArtifactRefと、そのmanifest内のcanonical FactoryBinding wireを
再利用します。独立したFactoryBinding classを新設しません。run_stateはserviceから
canonical ArtifactRefへのmappingです。G01がfresh observerの厳密finite JSONを既存
artifacts.json_bytesで符号化し、実run artifactのSHA/bytesへ照合します。構造contractには
closure.binding、factoryのparams_refにはBackendBindingの実canonical bytesを結びます。
source/observer/依存manifestとactual service rosterも検査します。G05/T04のartifact receipt単独は
live stateの観測を保証せず、G01のfresh照合と区別します。

監査付きの接続では、active backend containerは`None`又はexactな`MethodBackends`型を
要求します。service収集、runtimeのservice/state収集、dispatchより前に型を検査し、
未検証subclassの`__bool__`や`__getattribute__`を実行しません。rawな`using_backends`では
旧subclassの動作を保ちます。rawのnearest/pool/activateはbackendとserviceのtruthiness、
generate/synthesisは`None`による欠落判定という元の規則を保ちます。
独自containerのcode/stateは確認済みとは扱いません。catalogから削除せず、実hookの
source/loaded-code/state対応を検証できる明示policyと比較reviewを接続の次条件とします。

binding、observer pair、source path、run-state mappingは、明示された組込みのdata型と
canonical型を確認してから参照・変換します。関数はexactなPython関数とし、名前、既定引数、
直接CodeTypeのcompiler literalを検査してからsource比較やdisassemblyを行います。
observerのzero-argument条件は実CodeTypeの引数情報で確認し、`__signature__`等で置換しません。
監査用sourceのownerはcanonical moduleの静的namespaceと現在の`.py`を使います。
未対応のdotted descriptorやloader/型hookは、実source/loaded-code/stateを結ぶ次のreview条件を
catalogに記録し、暗黙の呼出しで確認済みとは扱いません。raw collectorの既存動作は保ちます。

runtime contextは、入口で受け入れたtuple/closureと最初のverified run-state hashを別に保持します。
各使用時と出力前に照合し、observer後にもcontextと参照mappingの変更を検査します。
context内の参照の私的な差替えは受け入れず、stateを変える場合は新しい明示contextを使います。
復元されるnested contextと、同じbytesを参照する新contextは利用できます。
object identityはこのcustody検査にだけ使い、setting hashやrun-state hashには混ぜません。

外部service/observerがhelper/module/class/opaque instance経由の未確認codeへ到達する場合、
state observerがあっても接続を停止します。実global loadはLOAD_GLOBAL/LOAD_NAMEと入れ子
CodeTypeから確認し、dict.copy等の属性名を同名module globalと誤認しません。
任意dynamic globalやPython全体のclosure証明を主張しません。候補はcatalogへ残し、
具体的なhelper/class/moduleのloaded/source/ABI対応を結ぶpolicyと比較reviewを次条件とします。
trained backendを別方式へ置換しません。synthesis factoryの返却object・fit/sample lifecycleは
別の未確認範囲で、具体的なlifecycle/state observerと原実装比較が揃うまで監査経由は停止します。
欠落synthesisは元のdependency errorを保ちます。

## 移行と証拠

移行時は旧source/票を保持し、新schema/task/profile/configと実backendごとに新しい
review IDを発行します。元のCup source/spec又は原論文・原実装のrevision/hash、実symbol、
入力/前処理/式/fit-predict/尺度/同点/fallback/依存/差分を全settingへ結びます。
未取得・未確認欄をacceptedで埋めません。sourceが変われば実行前にreviewを更新します。

G03のmetadata receiptの`method_execution_approved=False`とsource-bound metadataの範囲を
保ちます。metadata構文検査、原典忠実性、runtime artifact/loaded-code/stateの照合、科学的
性能・privacy保証は別の証拠です。この移行仕様や有限boundary fixtureから、実データの
性能・真正なtrained fit・任意runtime隔離・privacy保証を導きません。

Raw API の legacy subclass では、条件判定と実呼出の二度の service 属性読取も旧実装どおりに保つ。二度目が別 callable ならその callable を呼び、None なら旧 TypeError を維持する。audited API の exact container 条件を緩めるものではない。
