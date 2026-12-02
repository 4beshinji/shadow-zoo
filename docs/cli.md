# CLI workflow contracts

`shadow-zoo workflows [--name NAME]` returns versioned JSON
(`shadow-zoo-workflows-v1`) describing native workflows. It reads no dataset or
run directory, creates no output, and calls no generation, fit, prediction or
scoring function. `--name` accepts a logical name or the existing CLI command
name. Unknown names exit with status 2. `--help` and workflow subcommand help
also work without importing scientific workflow implementations, including
argparse-accepted help prefixes such as `--h`, `--he` and `--hel`.

| Logical name | Existing command | Ordered `--until` choices | Default | `--anchor` file |
|---|---|---|---|---|
| run | run | prepare → generate → predict → calibrate → score | score | plan.lock.json |
| matrix | matrix | prepare → generate → predict → calibrate → score | score | matrix.lock.json |
| generalize | generalize | prepare → generator_fit → sample → features → attack_fit → predict → calibrate → score | score | plan.lock.json |
| study | release-study | prepare → predict → score | score | study.lock.json |
| bayes | bayes-search | prepare → search → selection → confirm | confirm | search.lock.json |
| cross | cross-evaluate | prepare → search → predict → score | score | campaign.lock.json |

The existing execution commands still require `--config` and `--output`.
`--until` requests execution through the named native stage, inclusive; stage
names describe different games and are preserved. The listing describes the
contract, not the observed state of any run.

Each `--anchor` value is the SHA-256 of the **complete file bytes** of the lock
named above, not a configuration digest, anchor-sidecar digest or report digest.
Lock contents bind the following material (and any additional native fields):

- `run`: config, schema/custody, source contract, snapshots, environment, adapters,
  external inputs and episode leaf references; task-specific visibility and
  identity/group protocol bindings when applicable.
- `matrix`: config, expanded cells, driver source reference, effective outer
  workers, seed policy, validation contract and method/cell-count distinction.
- `generalize`: config, sources, environment, adapters, schema, world leaf
  references, external inputs, snapshots and information-boundary metadata.
- `study`: study config and a reference to its underlying generalization plan.
- `bayes`: config, environment, references to all package Python sources, effective
  workers, numerical threads and memory reserve.
- `cross`: config, CSV train/test input references, references to all package
  Python sources, environment and numerical thread count.

Resume uses the same config and output directory with the requested `--until`.
Native source/input/environment checks and immutable publication reject
inconsistent retained artifacts. `run`, `matrix`, `generalize`, `bayes` and
`cross` require an existing respective lock when a caller supplies `--anchor`.
`study` first prepares/verifies the underlying generalization plan and seals the
study binding, then compares the caller's study anchor. It is not an early,
write-free anchor check. An already completed study report can also be returned
by a subsequent `--until predict` invocation while retaining the requested outer
stage. Old runs must resume with their saved source and dependency environment;
changed Python bytes belong to a new run. This feature does not rewrite frozen
plans, receipts, predictions or anchors.

`matrix` prepares all cells first. For `calibrate` or `score`, it brings every
cell through `predict`, publishes `predictions.json`, and only then advances
cells to the requested stage. Other stages retain the all-cell prepare barrier.

`bayes-search --until search --trial-limit N` requests **N total observations**,
not N additional observations. N must be between 1 and the configured
`optimizer.trial_count`; the option is accepted only for `search`. Resuming
3 → 5 preserves the immutable first three proposals/observations and requests
five total observations. `selection` finishes the full development budget and
seals `selection.json`; `confirm` then evaluates the selected and baseline
candidates on confirmation data. This read-only feature does not itself execute
or certify those resumptions; stage/receipt integration validation is Y01-W02.

`cross --until search` refers to the logical workflow; invoke it as
`shadow-zoo cross-evaluate --until search ...`. It completes every child
selection and seals `selections.json`. Bayesian children reach `selection`,
while fixed children evaluate their development matrix and seal a fixed
selection. `predict` seals all selected/baseline confirmation predictions in
`confirmation-predictions.json` before `score` starts confirmation scoring.
Bayesian scoring delegates to `confirm`; fixed scoring delegates to the
confirmation matrix. The JSON listing includes these child-stage mappings.

The new JSON schema is independent of existing catalog/methods JSON and run
outputs. It neither migrates their schemas nor changes their success lines.
Listing/help introduce no model or method connection approval. Broader CLI
error-codec integration and process/inline fault classification remain separate
work in the platform UX package.


## Configuration reader map

[Configuration schemas and compatibility](configuration.md) maps the native input tags,
required/optional fields, child JSON pointers and every bundled example to its actual reader.
It distinguishes CLI workflows from Python-only AIA study v2 and contract-only policy metadata.
The planned Y02 recursive validate entry is not implemented in this snapshot; an outer parser
acceptance does not certify its children or authorize method execution.
