# 実体IDのcustodyと再利用診断

M03-W02のZoo独自仕様 `zoo-group-identity-custody-v1`。人物・世帯・施設の宣言IDと、
実世界の同一実体を対応させる証拠を分けて記録する。これは文書と独立fixtureの作業であり、
新しいvalidator、prepareの診断出力器、crosswalk解決器、method接続を実装しない。
M03-W01のcanonicalization実装や現行v1/v2の受理条件も変更しない。

## 記録票と証拠の範囲

ownerが私有側で以下の票を保持する。実ID、crosswalkの行、所属履歴はattack payloadへ
追加しない。公開側はschema、期間、件数、証拠参照のhash、statusとunknown理由を投影する。
私有pathや実個票を公開票へ写さない。hashは参照bytesの同一性を束縛するものであり、
その内容の真実性や人物独立性を証明しない。

|field|必要な内容と扱い|
|---|---|
|`schema_version`, `custody_id`, `revision`, `parent_custody_sha256`|schema名は上記。改訂票は旧票を保存し、変更理由と親を参照する。初版の親はnull。|
|`scope`|source集合、対象corpus、対象期間、timezone、期間端点の包含規則、対象level、適用するgame/episode/roleを列挙する。範囲外へ同定を外挿しない。|
|`issuer`|ID発行主体、ID台帳の版、取得元、発行・再発行・失効規則、namespaceの所有者を明示する。名称だけ分かる場合も真正性は未確認とする。|
|`levels`|record/person/household/facilityそれぞれのnamespace、raw ID参照、canonicalization policyの版、適用期間を持つ。異なるlevelの同じ文字列を同じ実体としない。|
|`evidence_state`, `unknown_reasons`|`unknown` / `declared` / `verified_within_scope`。実資料なしはunknownと具体的理由を記録して票を完成する。verifiedの範囲・根拠を別記し、他levelへ伝播しない。|
|`evidence_refs`|owner/取得元の資料名、版、取得日、権限、対象期間、確認者、参照bytesのSHA-256と長さ。実資料の内容を確認した記録をhash一致と分ける。|
|`crosswalk`|有無、方向、左右のissuer/namespace/level、版、対象期間、source間対応、関係型、対応行の参照hash。無い場合はnullと理由を明示する。|
|`identity_events`|ID別名、統合、分離、再発行、異人物への再利用、世帯転居、施設移動の履歴。発効時点、前後ID、根拠、訂正理由を保持する。|
|`unconfirmed_intervals`|未確認の期間・source・level・対応関係、欠けた根拠、次に必要なowner資料。空配列だけで全期間を確認済みと宣言しない。|
|`preprocessing`|入力と出力の参照hash、dedup等のpolicy/source版、行対応、削除理由、前後の支持数。人物支持は識別可能性に応じて宣言値と検証済み値を分ける。|

`verified_within_scope` はこの票の内容確認の状態であり、
`GroupProtocolV2.identity_scope.evidence_state="verified"` の入力形状検査とは異なる。
既存型は証拠参照の形式と非空条件を検査するが、資料を開いて人物の真正性を認証しない。
既存型へ新しいfieldやenumをそのまま渡さず、後続の明示adapterが対応を定義する。
独立性の認定も別の推論契約と実行証拠を要する。

## namespace、別名、移動、統合/分離

同一性キーは少なくとも `(level, issuer, namespace, raw_id, validity_scope)` とする。
raw文字列だけをsource横断joinに使わない。namespaceは真正性を確定する機能ではない。
例えばsource Aの`A:7`とsource Bの`B:7`は宣言キーとして別でも、同一人物かもしれない。
同じraw値をnamespaceだけで別扱いした件数と対応sourceを診断に残す。crosswalkが無ければ
この対応はunknownであり、人物の非交差・独立性をtrueにしない。

既定の文字列比較はexact。空白除去、casefold、Unicode変換や別名統合を暗黙にしない。
その実装・collision検査はM03-W01の明示policyに属する。本票はraw表現、使用policy、
変換後IDと対応証拠を記録し、旧IDのbytesを書き換えない。

|手入力fixture|証拠状態と必要な扱い|既存validatorとの対応|
|---|---|---|
|同じ人物の別名`A:007`と`B:alias`|発行主体のcrosswalkと対象期間が無ければunknown。二つの宣言IDが受理されても別人物と結論しない。|v1 loaderは非交差の文字列として受理し、`physical_people_identity_verified=False`を保持する。|
|人物`P:1`が世帯`H:old`から`H:new`へ転居|人物同一性と世帯所属の期間関係を分ける。各期間で正しい対応でも期間を無視したtreeへまとめない。|現行v2の同一time scope内でpersonの親が二つなら拒否する。期間別の独立票/別宣言、又は後続のtemporal関係仕様を要する。|
|同じ人物/世帯IDを同じscopeで相反する親へ対応|矛盾を`rejected_collision`として保持し、不足資料unknownと区別する。|`validate_bundle`の親矛盾拒否へ対応する。|
|異人物が同じraw IDを使った履歴|issuerと発行期間による再利用を明示する。権威ある訂正資料が無ければ同定unknown。|文字列から異人物を検出できるとは扱わない。親矛盾等が現れる場合の構造拒否だけを別に記録する。|
|世帯/施設のmerge又はsplit|前後の実体と発効時点、関係の多重度を保存する。人物のmergeと世帯のmergeを混同しない。|現行treeは同一childの複数親や一般の多対多関係を処理しない。自動的に一親へ変換しない。|

転居や施設移動で人物が変わるわけではなく、同じ世帯名が長期間同じ構成員を意味する
わけでもない。多対多の居住履歴をone-timeの階層へ押し込めない。必要な期間・crosswalkの
訂正資料が提供された時点で `split_scope` と同定票を再検討する。資料待ちでもunknown票と
合法なrecord gameのpoint estimateは記録できる。

## prepare由来の交差一覧の仕様

この節は後続の出力器が満たす契約である。現在のprepareが以下の全fieldを出力すると
宣言しない。旧prepare/plan/reportから派生させる場合は読み取り専用で参照を検証し、
新しい別rootへ保存する。元artifactや旧reportに同定情報を補完しない。

私有診断の各行は `level`, `namespace`, `identity_scope`, `time_scope`,
`left` / `right`（source、episode、role、ordered roster参照）、比較policy、
宣言ID共通集合の参照と件数、crosswalk参照、実体対応の状態、判定理由を持つ。
source/episode/roleの三軸を別々に示し、source非交差でepisode間再利用を隠さない。
共通rosterの母数と左右それぞれのsupportも保存する。

|診断status|意味|
|---|---|
|`declared_disjoint`|明示したlevel/namespace/scopeの宣言ID集合の交差が空。実人物の非交差や独立性は未認定。|
|`declared_overlap`|同じ宣言キーが複数source/episode/roleに現れる。共通件数と許可/不適合のgame規則を別に記す。|
|`unknown_entity_correspondence`|crosswalk、対象期間、発行主体又は所属履歴の証拠が足りない。数値0やfalseの交差へ変換しない。|
|`rejected_collision`|同一scope内の相反する親、対応長不一致、source record再利用等、対応validatorが実際に拒否した不整合。validator名・error・入力参照を残す。|
|`not_comparable_scope`|level、期間、namespaceの対応関係が未定義で同じ母数へ比較できない。|

構造拒否と証拠不足を一つのstatusで上書きしない。例えば宣言上disjointでも、実体対応は
同時にunknownであり得る。主statusだけでなく `declared_intersection_status` と
`entity_evidence_state` を独立fieldとして残す。交差があるという観測と、禁止された再利用と、
独立性の未確立は別の結果である。既存v1はsource partitionを跨ぐgroup文字列を拒否するが、
v2の構造検証が同じpersonを複数partitionで受理する場合もある。game別のsplit/role制約を
構造検証だけで代替しない。許可されたtemporal共有を一律の失敗にしない。

公開投影は各levelの件数・型付きstatusとhashだけを保持し、宣言ID、所有対応、任意のowner
文面を漏らさない。未知の実人物支持はnullとunknown理由で示し、宣言group数を転記しない。

## 同group完全record除去と支持数

現行 `datasets.load_grouped_csv` は同じ宣言groupと同じ可視完全recordの組をdedupする。
異なるgroupの同値recordは保持し、同groupの反復受診が同じ可視値なら一行に減り得る。
日時や受診IDがschema外なら元データで異なる受診だったことをこの処理から復元できない。
別人の同値recordを消したと推測することもできない。

入力4行 `[P1:10, P1:10, P1:20, P2:10]` は3行 `[P1:10, P1:20, P2:10]` となる。
宣言person支持は前後2だが、実人物支持は証拠が無ければ双方null。観測行の支持は
4から3へ変わり、元の分母を使うestimandと同じではない。元の4行が異なる実受診だったかは
別の来歴がなければ不明である。`original_source_positions=[0,2,3]`
と削除行1→保持行0の対応を、入力hash・policy/source版とともに記録する。
既存loaderはraw/retained/removed行数と保持位置を出し、人物支持や削除行の完全対応票は
この仕様に従う後続consumerで追加する。現行の出力fieldを実装済み以上に説明しない。

sourceごと・各levelごとに、前後の行数、宣言ID支持、実体支持又はunknown、
重複除去の単位、保持位置、削除理由、source ID生成policyを対応させる。
同じhashになったことだけで反復受診が同一イベントだったとは認定しない。
重複除去が不要な別estimandは別policyとして設計し、旧loaderの処理を本作業で変更しない。

## 検証と変更境界

新しい `tests/test_group_identity_v2.py` は架空の票・CSV・階層だけを用い、現行の
`load_grouped_csv`, `groups.validate_groups`, `GroupProtocolV2`, `validate_bundle` を
手入力の期待値へ照合する。資料不在unknown、別名、namespaceだけの分離、転居の親矛盾、
明示source/episode/role再利用、dedup前後の支持を別settingとして記録する。
本票のschema全体やowner資料の真実性を検査するproduction validatorは追加しない。

元仕様は計画M03-W02およびintegration_dataのWP-dataset_identity-03。
Cup-original/Zoo-originalの文書契約であり、無関係な論文を原典にしない。
各settingをこの仕様と参照した実装・テスト・依存lockのhashへ束縛する独立reviewを残す。
これは既存method監査の更新認定ではなく、method実行・接続も行わない。
旧row/group v1のAPI・値・field、source再開、checkpoint/receipt/anchorを保持し、
v2の新しい意味は明示opt-inと新schema/runへ対応させる。
