# 研究メモリ v1（U04-W01）

これは Zoo 独自の履歴 projection と宣言検査である。原仕様は
`manifests/pwscup2026/zoo_work_planning_20261018/themes/U.json` の U04-W01、
補助仕様は `docs/pwscup2026/reviews/zoo_independent_20261018/U.md` の U04。
論文再現、方式の接続承認、科学的性能の証明ではない。

`research_memory.memory_ledger` は既存 U01 `workflow_ledger` と A05 `EventLedger`
へ callback を追加する明示 opt-in 入口。共通 event envelope、連番、head CAS、
同 ID 同 bytes の冪等性、未確定 leaf の復旧は A05 が所有する。
別の head・event 保存器は設けない。`MemoryState` / `MemoryEvent` と
`reduce_event` は純粋で、`load_event` / `replay_events` は検証した参照を読む。
独自 event_type は `research_memory`、schema は `shadow-zoo-research-memory-v1`。
全 global event を順に投影する。U01 の登録は実際の `HypothesisSpec` で検査し、
その event hash と specification hash を保持する。U01 の他遷移の合法性は U01 callback の責務。
未検証の任意 history を `replay_events` に渡しても、過去の U01 遷移監査を代替しない。

三軸を分ける。

| 軸 | 状態 |
|---|---|
| implementation_status | not_started / reviewed / runnable / implementation_failure |
| evidence_status | unevaluated / development_observed / confirmation_supported / confirmation_not_supported / inconclusive |
| hypothesis_status | active / revised / withdrawn |

`evidence_status` は最新 observation の表示値で、`latest_evidence_sha256` と対になる。
異なる source・settings・role・query・metric を集計する機能はない。各 evidence の全 context
と結果 hash を保存し、履歴上の判断と失効フラグを別 field に持つ。source 改訂時は現在軸を
not_started / unevaluated へ移し、最新 observation の参照を null にする。
資源待ち `defer` は理由・不足入力・次の実行条件を残し、三軸を変更しない。
新仮説の登録に他の方式の成績を要求しない。未評価案は保持される。

全 memory payload は `schema_version,hypothesis_id,action,data,reason,supersedes,falsifier,receipt_refs`
の閉じた schema。reason、actor、反証条件は空にできない。登録後の supersedes はその仮説の
直前 event hash を要求する。共通 envelope の previous_hash は全体の直前 event hash。
両方を検査し、同じ ID の異 bytes は拒否する。as_dict は独立した snapshot を返す。

| action | data の field と処理 |
|---|---|
| register | registration_sha256。先行する実際の U01 登録が必要。同仮説 ID は再使用できない |
| implementation | status,source_sha256,settings_sha256,contract_violation,trace_ref。reviewed/runnable は source_review receipt が必要。runnable へは reviewed から進む |
| preregister | context,effect_contract。確認結果より先に append される確認契約 |
| observe | context,status,result_ref,opening_history_refs,preregistration_sha256,minimum_effect,minimum_effect_reason,effect,uncertainty |
| invalidate | evidence_sha256,contract_violation,trace_ref。具体的違反、hash 検証した trace、別 actor の implementation_failure_review を要求 |
| source_revision | source_sha256,settings_sha256。実際に source/settings が変わることを要求 |
| decision | status,successor_hypothesis_id。revised は別 ID の実際の U01 登録を必要とする |
| defer | missing_input,execution_condition。明示理由と次条件を保持 |

context は game,estimand,role,source_sha256,settings_sha256,query_sha256,
metric_definition,independent_unit。role は development / confirmation。
metric_definition は共通 `metric_definitions.MetricDefinition` の実際の codec で検査する。
式・単位・metric version の別 schema は増やさない。metric 内の member/nonmember 等の role と
研究段階の role は区別する。game と estimand は登録した仮説へ照合し、source/settings は現在改訂に照合する。
independent_unit は id,definition,support,lineage_sha256 を持つ。support は整数、確認では正。
これらは宣言であり、独立人口の実証や OS 権限の検証は行わない。

effect_contract は comparison,scale,direction,minimum_effect,uncertainty_rule。
minimum_effect は非負の有限数、direction は larger_is_better / smaller_is_better。
比較の effect の単位と uncertainty 計算は事前契約と検証済み result artifact の責務。
この層はその数値を計算・再採点せず、receipt と一致した宣言 interval の分類だけ検査する。
uncertainty は lower,upper,rule,reason。確認では有限な lower <= effect <= upper、
rule の事前契約一致、reason=null が必要。方向を統一した interval の下限が最小効果を
厳密に超えれば supported、上限が最小効果を厳密に下回れば not_supported、他は inconclusive。
境界一致は inconclusive。確認 context 全体を事前契約へ bytes 単位の canonical identity で照合し、
開封履歴 ref を要求する。確認 receipt は当該 preregister event hash へ結ぶ。
開封履歴の存在・hash と事前登録順を確認するが、未開封割当の認可工程は U05 の別接続範囲。
全 observation に minimum_effect / minimum_effect_reason を要求する。確認では事前契約の
minimum_effect と一致する有限値、reason=null を要求する。開発では minimum_effect=null と
非適用の具体的 reason を保存する。開発 observation は effect/lower/upper/preregistration=null と
uncertainty の rule/reason が必要。
低い観測値から implementation_failure を自動生成する処理はない。
現在改訂に未失効の結果がある場合、implementation action による failure への直接付替えを拒否し、
invalidate を要求する。同じ確認 context の既知観測後は事前契約を新設できない。

Receipt schema は `shadow-zoo-research-memory-receipt-v1`。
field は schema_version,kind,actor,hypothesis_id,data_sha256,subject_event_sha256,evidence_ref。
data_sha256 は当該 event.data の canonical digest。source_review の subject は
`{source_sha256,settings_sha256}` の digest、確認結果は preregistration hash、
開発結果・実装例外は直前の memory event hash、invalidate は対象 evidence event hash。
receipt 自体と evidence_ref が指す文書の bytes/長さ/hash を検査する。
implementation_failure_review の reviewer は判断 actor と別で、invalidate では元結果 author とも別。
主体の文字列相違は認証ではない。署名 trust root / 独立 reviewer の実認証は U02/U10 の範囲である。

全 result/trace/opening/receipt ref は path,sha256,bytes の閉じた型。相対 path のみ、
`.` / `..` / 空要素 / symlink を拒否し、regular file を読む。明示 root 外を読まない。
MemoryEvent は注入した bytes を検査・捕捉し、未知の追加 bytes も拒否する。

invalidate は元 observation を書換えず、status=invalidated、理由、失効 event hash と edge を追記する。
元 performance status と result hash は残る。
対象 evidence の source/settings が現在改訂と一致するときだけ現在 implementation 軸を failure へ
変更する。旧 source の欠陥判明によって、別 source の現在実装を failure に付け替えない。新 source/settings は各旧 observation に
not_applicable_to_revision edge を付ける。旧 source の観測を無効だと断定せず保持する。
withdrawn でも仮説・specification hash・証拠・判断 event を削除しない。
失効した evidence の status を最新表示から独立に検査する必要がある。

従来 CLI / Contextual callable / report / receipt / frozen lock を変更しない。
追加 source は全 package hash を変えるため、旧 run は元 snapshot/環境で再開する。
旧成果物の再署名・再採点は行わない。U04-W02 importer、U01-W02 receipt bridge、
U05 の情報流工程、U09 collector、U10 attestation は別作業であり本 API は実行しない。
MetricObservation の共通 codec が接続される際はその正本を使う。ここに別の計算式は導入しない。

テストは同じ method/hypothesis に未実行→例外→開発観測→確認不支持→確認支持→撤回→source 改訂を
入力し、事前契約欠落、role/source/query/metric 混同、自己 review、trace/hash 改変を拒否する。
結果は metadata/lifecycle の検証であり、公式得点・独立データへの汎化・科学的監査の代用ではない。
