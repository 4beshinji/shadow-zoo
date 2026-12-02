# Recorded LLM CSV source v1

LLM CSV追加軸のうち、schema一般のparserと記録済み応答を保存するadapterを実装した。
API呼出しbackend、実生成、registry接続、性能評価は未実施である。
計算本体は `methods/generators/llm_csv/`、私有artifact保存は `llm_csv_source.py` が所有する。
`validate_csv` は全行を受理した場合だけ `rows` を返し、失敗時は `rows=None` と理由を返す。
`save_recorded_attempt` は失敗した応答も別attemptとして保存し、同じIDを上書きしない。

Zoo project-original specification, 2026-10-19. This implementation is not a reproduction of CLLM or another paper. It implements the llm_csv_source axis input-validation and recorded-response portion only. No LLM API backend, registry connection, fit, privacy guarantee or performance improvement is established.

The pure core owns Column/CSVSpec, explicit integer/number/string types, native integer or binary64 storage, scalar bounds, optional string vocabulary and an explicit null token. UTF-8 is strict; Python csv excel dialect uses strict=True. Headers must match the entire declared ordered roster. Blank logical records, malformed widths, NUL, invalid encoding, syntax errors and nonnumeric numeric tokens invalidate the whole response. No fences or commentary are extracted and no whitespace or rows are removed. A trailing record terminator does not add a record. Embedded quoted newlines are valid. The parser has the Python CSV field-size limit of its recorded environment; changing that global limit is not performed here.

Numeric grammar uses ASCII digits and optional signs; integer tokens cannot contain a decimal point or exponent. Number conversion rejects infinity and nonzero-to-zero underflow; finite binary64 rounding is accepted. Bounds apply to the resulting native value. Categorical values, including leading zeroes, spaces, NA and empty strings, are preserved unless the exact declared null token applies. A null token cannot also be a vocabulary member. Duplicate count uses parsed tuple equality; preserve retains all rows, reject invalidates the entire attempt. There is no deduplication or implicit replacement.

observed_rows is the complete logical data-record count when CSV syntax can be parsed. It remains null when byte/encoding/syntax failure prevents that determination. record_number counts logical CSV records including the header. A scalar/width failure returns no accepted table. The row-count check never truncates or fills. max_bytes and requested_rows are explicit positive native integers. Resource limits are parser settings and do not restrict the research catalog.

The adapter accepts a recorded prompt, declared visible input bytes/role/authority, raw text response, optional provider envelope, provider/model revision, call ID, generation parameters, usage and externally supplied API wall time. Text bytes are the candidate CSV without transformation. It does not call any provider. Every invocation creates a fresh private attempt directory, records all supplied bytes and a canonical request before validation, then records valid or invalid metadata. Existing attempt IDs are never overwritten. Retry/repair are external new attempts with distinct IDs and their original records retained. Source-bound provider review and explicit execution configuration are required before real API integration; failed network calls and their provenance require a future provider adapter.

None call ID/usage/time/envelope means unavailable, not zero. Provider and input-authority declarations are unverified caller metadata. No inference from a file hash to source authenticity is made. Mutable JSON metadata is snapshotted into finite acyclic native JSON; nonstring keys, tuple coercions and nonfinite values are rejected. Request and byte artifacts have SHA-256/byte counts. Files use mode0600 and attempt directories0700. Partial I/O failures retain an incomplete directory without a receipt; this is not an accepted attempt. Metadata is evaluator-private and may contain raw column names. No public release/export is performed.

Reviewed settings for finite audits: integer+literal-code strings; number type with minimum=0 and maximum=2; nullable categorical vocabulary; preserve/reject parsed duplicates; known/unknown provider metadata; exact/fenced/malformed/wrong-count/invalid-encoding responses; fresh/reused attempt IDs; strict JSON and filesystem boundaries. Test values are synthetic. Independent literal expected integers, quoted strings and malformed record counts are used. An isolated copy and installed wheel must work without Cup or repository imports. No model performance or interval coverage is measured.


## Explicit row constraints (2026-10-19 addendum)

This project-original extension declares ordered `row_constraints` on CSVSpec.
Each RowConstraint has a unique NUL-free name, a Comparison conclusion, optional
single Comparison antecedent, and null_policy reject (default) or skip. Comparison
uses a column name on the left, an explicit right_kind column or literal, and
operator eq/ne/lt/le/gt/ge. Numeric column kinds may compare to each other or
finite native int/float literals. String columns compare only to strings with
eq/ne; string ordering, numeric/string coercion, booleans, null literals,
callables, expression evaluation and inferred constraints are unsupported.
Names are literal exact schema names, including punctuation. Literal strings
retain every character. Empty strings are permitted literals.

Comparisons use parsed native int/binary64 values without an intermediate cast,
subtraction, tolerance or aggregate. Python int/float comparison preserves large
integer distinctions against the actual binary64 value. Number-token rounding
still follows the v1 parser contract. If either operand is null, the predicate is
unknown. An absent antecedent means true; a false antecedent satisfies the
implication without evaluating its conclusion. An unknown antecedent makes the
constraint unknown; a true antecedent yields its conclusion. Unknown invalidates
the whole response under reject, or satisfies that constraint under skip. Skip
never removes a row, cell or constraint from the recorded specification.

Constraints run after scalar parsing of each row, in record then declaration
order, before row-count/duplicate checks. The first false/unknown-reject result
returns row_constraint_failed/row_constraint_null, logical record number and
constraint name; rows remains null and accepted_rows=0. Other validation precedence
is preserved. A valid response retains every row. These are within-row comparisons
across declared columns; uniqueness, dataset-level functional dependencies,
aggregation and unrestricted logical expressions remain unsupported.

Empty constraints preserve v1 as_dict and validation metadata exactly. Nonempty
constraints use schema_version shadow-zoo-llm-csv-v2 plus constraint_semantics
native-comparison-implication-unknown-v1 and complete ordered declarative settings.
The existing adapter already records these canonical spec bytes, spec_sha256,
request hash and implementation hashes per attempt, including failures. No adapter
change, provider invocation, registry connection or performance claim is added.
