"""Release provenance, same-target replacement AIA and explicit downstream utility.

The evaluator constructs paired training sets. Trusted prediction functions receive
only declared query columns. All predictions are sealed before target scoring.
"""

from __future__ import annotations

import copy
import os
import resource
import time
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression, Ridge
from threadpoolctl import threadpool_limits

from . import artifacts as store
from . import execution, runner
from . import generalization as g
from .attribute import attribute_metrics, predict_attribute_bank
from .contracts import AttributeTask, TableSchema
from .input_contracts import InputContractError
from .learning import default_learning_registry
from .registry import default_registry
from .tabular import encode, validate

SCENARIOS = {"single_release", "additional_sampling", "independent_refit", "different_training"}


def validate_config(config: dict) -> None:
    if (
        set(config)
        != {
            "schema_version",
            "base",
            "attribute",
            "utility",
            "release_scenarios",
            "pair_targets",
            "neighbors",
        }
        or config["schema_version"] != "shadow-zoo-release-study-v1"
    ):
        raise ValueError("Release study fields/version differ")
    AttributeTask.from_dict(config["attribute"])
    utility = config["utility"]
    if (
        set(utility)
        != {
            "target",
            "known_columns",
            "learner",
            "regularization",
            "purpose",
            "evaluation_population",
        }
        or utility["learner"] not in {"ridge", "logistic"}
        or utility["regularization"] <= 0
        or not utility["purpose"]
        or utility["evaluation_population"] != "nonmember_control"
    ):
        raise ValueError("Explicit downstream utility contract required")
    AttributeTask(utility["target"], tuple(utility["known_columns"]))
    if (
        not isinstance(config["release_scenarios"], list)
        or not config["release_scenarios"]
        or set(config["release_scenarios"]) - SCENARIOS
        or len(set(config["release_scenarios"])) != len(config["release_scenarios"])
        or any(type(config[k]) is not int or config[k] < 1 for k in ("pair_targets", "neighbors"))
        or config["pair_targets"] > config["base"]["member_count"]
    ):
        raise ValueError("Invalid release scenarios/paired target budget")


def source_accounting(sources: list[dict], background_ids: list[str]) -> dict:
    """Count unique original records, distinct fits and sampling calls independently."""
    sets = [set(s["training_source_ids"]) for s in sources]
    unique = set().union(*sets)
    return {
        "release_sources": len(sources),
        "unique_original_records": len(unique),
        "source_overlap_matrix": [[len(a & b) for b in sets] for a in sets],
        "background_overlap": len(unique & set(background_ids)),
        "background_original_records": len(set(background_ids)),
        "total_unique_visible_original_records": len(unique | set(background_ids)),
        "generator_fit_count": len({s["model"]["sha256"] for s in sources}),
        "sampling_calls": len(sources),
        "additional_sampling_calls": len(sources) - len({s["model"]["sha256"] for s in sources}),
        "total_generated_rows": sum(s["rows"] for s in sources),
        "original_information_unit": "source_record_not_generated_row_or_person",
    }


def _downstream(
    reference: pd.DataFrame,
    background: pd.DataFrame,
    query: pd.DataFrame,
    schema: TableSchema,
    spec: dict,
) -> tuple[list, dict]:
    task = AttributeTask(spec["target"], tuple(spec["known_columns"]))
    validate(reference, schema)
    validate(background, schema)
    validate(query, task.query_schema(schema))
    x, q = encode(background, [reference, query], schema, task.known_columns)
    y = reference[task.target].to_numpy()
    if spec["learner"] == "ridge":
        if task.target not in schema.numeric:
            raise ValueError("Ridge utility needs numeric target")
        model = Ridge(alpha=spec["regularization"]).fit(x, y.astype(float))
        predictions = model.predict(q).tolist()
    else:
        if task.target not in schema.categorical:
            raise ValueError("Logistic utility needs categorical target")
        levels = sorted(set(y.tolist()), key=lambda v: (type(v).__name__, repr(v)))
        if len(levels) == 1:
            return [levels[0]] * len(q), {"single_class_fallback": True, "training_rows": len(y)}
        encoded_y = np.array([levels.index(v) for v in y])
        model = LogisticRegression(C=spec["regularization"], max_iter=1000).fit(x, encoded_y)
        predictions = [levels[i] for i in model.predict(q)]
    return predictions, {
        "training_rows": len(y),
        "coefficient": model.coef_.tolist(),
        "intercept": np.asarray(model.intercept_).tolist(),
        "encoding": "background_only_known_columns",
        "single_class_fallback": False,
    }


def run(config: dict, output: Path, *, until: str = "score", anchor: str | None = None) -> dict:
    """Fit/sample separate sources, seal AIA/utility predictions, then evaluate targets."""
    if until not in {"prepare", "predict", "score"}:
        raise ValueError("Unknown release study stage")
    validate_config(config)
    config = copy.deepcopy(config)
    root = Path(output).resolve()
    root.parent.mkdir(parents=True, exist_ok=True)
    resources = runner.admission(root)
    for variable in runner.THREAD_VARIABLES:
        os.environ[variable] = "1"
    started = time.perf_counter()
    registry, learning = default_registry(), default_learning_registry()
    with threadpool_limits(limits=1), execution.exclusive_run(root):
        plan = g.prepare(root, config["base"], registry, learning)
        binding = {"config": config, "plan": store.reference(root / "plan.lock.json", root)}
        runner._seal(root, "study.lock.json", binding)
        study_ref = store.reference(root / "study.lock.json", root)
        if anchor is not None and anchor != study_ref["sha256"]:
            raise ValueError("Caller study anchor differs")
        if until == "prepare":
            return {"stage": until, "study_sha256": study_ref["sha256"]}
        if (root / "study-report.json.anchor.json").exists():
            report = runner._read_seal(root, "study-report.json")
            store.verify(root, report["inputs"])
            return {"stage": until, "study_sha256": study_ref["sha256"], "result": report}
        schema = TableSchema.from_dict(plan["schema"])
        task = AttributeTask.from_dict(config["attribute"])
        task.query_schema(schema)
        utility = config["utility"]
        utility_task = AttributeTask(utility["target"], tuple(utility["known_columns"]))
        utility_task.query_schema(schema)
        records = []
        for w in plan["worlds"]:
            if w["role"] != "confirmation":
                continue
            n = config["base"]["member_count"]
            member = runner._table(root, w["leaves"]["member"], schema)
            control = runner._table(root, w["leaves"]["control"], schema)
            background = runner._table(root, w["leaves"]["background"], schema)
            query = runner._table(root, w["leaves"]["query"], schema)
            spec = config["base"]["generators"][w["family"]]
            adapter = learning.generators[spec["adapter"]]
            prefix = f"{study_ref['sha256']}-{w['index']}"

            def fit(name, table, ids, seed):
                table_ref = runner._save(
                    root, f"study-inputs/{prefix}/{name}.json", table.to_dict("records")
                )
                ref = g._task(
                    root,
                    "study_generator_fit",
                    f"{prefix}-{name}",
                    [study_ref, table_ref],
                    lambda: {
                        "state": adapter.fit(table, schema, seed, spec["params"]),
                        "training_source_ids": ids,
                        "seed": seed,
                    },
                )
                return ref

            def sample(name, model, seed):
                def compute():
                    fitted = store.verified_json(root, model)
                    release = adapter.sample(fitted["state"], config["base"]["release_count"], seed)
                    validate(release, schema)
                    requested = config["base"]["release_count"]
                    if len(release) != requested:
                        raise InputContractError(
                            adapter.name, "study_sample", "Sampling row count differs",
                            requested_count=requested, actual_count=len(release),
                        )
                    return {"records": release.to_dict("records"), "seed": seed}

                ref = g._task(root, "study_sample", f"{prefix}-{name}", [study_ref, model], compute)
                fitted = store.verified_json(root, model)
                rows = store.verified_json(root, ref)["records"]
                return {
                    "model": model,
                    "release": ref,
                    "rows": len(rows),
                    "training_source_ids": fitted["training_source_ids"],
                }

            def release_table(sources):
                return pd.DataFrame(
                    [
                        row
                        for s in sources
                        for row in store.verified_json(root, s["release"])["records"]
                    ],
                    columns=schema.columns,
                )

            original_ids = w["source_ids"][:n]
            background_ids = w["source_ids"][2 * n :]
            model = fit("original", member, original_ids, w["seed"])
            first = sample("first", model, w["seed"] + 2)
            scenarios = {}
            for scenario in config["release_scenarios"]:
                sources = [first]
                if scenario == "additional_sampling":
                    sources += [sample("extra", model, w["seed"] + 3)]
                elif scenario == "independent_refit":
                    refit = fit("refit", member, original_ids, w["seed"] + 4)
                    sources += [sample("refit", refit, w["seed"] + 5)]
                elif scenario == "different_training":
                    bundle = registry.get("dataset", w["dataset"]["adapter"]).function(
                        copy.deepcopy(w["dataset"]["params"])
                    )
                    ids = bundle.source_ids["test"]
                    unused = [
                        j
                        for j, identifier in enumerate(ids)
                        if identifier not in set(w["source_ids"])
                    ]
                    if len(unused) < n:
                        raise ValueError("Different-training release needs unused source records")
                    indices = unused[:n]
                    other_table = bundle.partitions["test"].iloc[indices].reset_index(drop=True)
                    other = fit("other", other_table, [ids[j] for j in indices], w["seed"] + 4)
                    sources += [sample("other", other, w["seed"] + 5)]
                scenarios[scenario] = sources
            for scenario, sources in scenarios.items():
                # AIA reference and utility reference each include B in both arms.
                release = release_table(sources)
                pooled = pd.concat([background, release], ignore_index=True)
                inputs = [
                    study_ref,
                    w["leaves"]["background"],
                    w["leaves"]["query"],
                    w["leaves"]["control"],
                    *[s["release"] for s in sources],
                ]

                def predictions(pooled=pooled):
                    aia, _ = predict_attribute_bank(
                        pooled,
                        background,
                        query.loc[:, task.known_columns],
                        schema,
                        task,
                        {
                            "methods": ["background_knn", "release_knn"],
                            "neighbors": config["neighbors"],
                        },
                    )
                    uq = control.loc[:, utility_task.known_columns]
                    u0, m0 = _downstream(background, background, uq, schema, utility)
                    u1, m1 = _downstream(pooled, background, uq, schema, utility)
                    return {
                        "aia": {k: v.tolist() for k, v in aia.items()},
                        "utility": {"background_only": u0, "background_plus_release": u1},
                        "utility_models": [m0, m1],
                    }

                pred = g._task(root, "study_predict", f"{prefix}-{scenario}", inputs, predictions)
                records.append(
                    {
                        "world_index": w["index"],
                        "scenario": scenario,
                        "kind": "sources",
                        "sources": sources,
                        "prediction": pred,
                        "accounting": source_accounting(sources, background_ids),
                    }
                )
            # Same target, same other training rows, fixed-size replacement and common sample RNG.
            for i in range(config["pair_targets"]):
                without = member.copy()
                without.iloc[i] = control.iloc[i]
                ids = original_ids.copy()
                ids[i] = w["source_ids"][n + i]
                removed = fit(f"replace-{i}", without, ids, w["seed"])
                paired = sample(f"replace-{i}", removed, w["seed"] + 2)
                inputs = [
                    study_ref,
                    first["release"],
                    paired["release"],
                    w["leaves"]["background"],
                    w["leaves"]["member"],
                ]

                def pair_predictions(i=i, paired=paired):
                    q = member.iloc[[i]].loc[:, task.known_columns]
                    out = {}
                    for label, sources in [("included", [first]), ("excluded", [paired])]:
                        pooled = pd.concat([background, release_table(sources)], ignore_index=True)
                        p, _ = predict_attribute_bank(
                            pooled,
                            background,
                            q,
                            schema,
                            task,
                            {
                                "methods": ["background_knn", "release_knn"],
                                "neighbors": config["neighbors"],
                            },
                        )
                        out[label] = {k: v.tolist() for k, v in p.items()}
                    return out

                pred = g._task(
                    root, "study_pair_predict", f"{prefix}-{i}", inputs, pair_predictions
                )
                records.append(
                    {
                        "world_index": w["index"],
                        "target_position": i,
                        "kind": "inclusion_pair",
                        "prediction": pred,
                        "included": first,
                        "excluded": paired,
                        "unchanged_training_records": n - 1,
                        "membership_game": "fixed_size_replace_one",
                    }
                )
        prediction_seal = g._seal_stage(root, "study-predict", records)
        if until == "predict":
            return {"stage": until, "study_sha256": study_ref["sha256"], "result": prediction_seal}
        metrics = []
        for r in records:
            w = plan["worlds"][r["world_index"]]
            prediction = store.verified_json(root, r["prediction"])
            identity = {
                "world": w["id"],
                "population": w["population"],
                "family": w["family"],
                "kind": r["kind"],
            }
            if r["kind"] == "sources":
                query = runner._table(root, w["leaves"]["query"], schema)
                labels = np.array(store.verified_json(root, w["leaves"]["truth"])["labels"])
                aia = {
                    role: {
                        name: attribute_metrics(
                            np.array(v)[mask],
                            query[task.target].to_numpy()[mask],
                            task.target in schema.numeric,
                        )
                        for name, v in prediction["aia"].items()
                    }
                    for role, mask in [("member", labels == 1), ("nonmember", labels == 0)]
                }
                control = runner._table(root, w["leaves"]["control"], schema)
                um = {
                    name: attribute_metrics(
                        v, control[utility_task.target], utility_task.target in schema.numeric
                    )
                    for name, v in prediction["utility"].items()
                }
                metrics.append(
                    {
                        **identity,
                        "scenario": r["scenario"],
                        "aia": aia,
                        "utility": um,
                        "accounting": r["accounting"],
                        "inclusion_effect_claim": False,
                        "other_training_source_contains_nonmember_queries": False,
                    }
                )
            else:
                member = runner._table(root, w["leaves"]["member"], schema)
                truth = [member.iloc[r["target_position"]][task.target]]
                paired_metrics = {
                    label: {
                        name: attribute_metrics(v, truth, task.target in schema.numeric)
                        for name, v in pred.items()
                    }
                    for label, pred in prediction.items()
                }
                metrics.append(
                    {
                        **identity,
                        "target_position": r["target_position"],
                        "paired_aia": paired_metrics,
                        "membership_game": r["membership_game"],
                        "unchanged_training_records": r["unchanged_training_records"],
                    }
                )
        report = {
            "inputs": [
                study_ref,
                store.reference(root / "study-predict-seal.json", root),
                *[r["prediction"] for r in records],
                *[
                    ref
                    for r in records
                    for s in (
                        r["sources"] if r["kind"] == "sources" else [r["included"], r["excluded"]]
                    )
                    for ref in (s["model"], s["release"])
                ],
            ],
            "metrics": metrics,
            "attribute_task": config["attribute"],
            "utility_task": utility,
            "comparison": "same_query_background_neighbors; added_release_budget_recorded",
            "inclusion_intervention": "replace_one_other_rows_unchanged_common_sampling_rng",
            "scientific_scope": "registered_worlds; paired_targets_clustered_by_population",
            "official_score": False,
            "formal_privacy_guarantee": None,
            "OS_isolation": False,
        }
        runner._seal(root, "study-report.json", report)
        store.publish_json(
            root / "invocations" / f"{time.time_ns()}.json",
            {
                "stage": until,
                "resources": resources,
                "wall_seconds": time.perf_counter() - started,
                "peak_rss_mib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024,
                "study_sha256": study_ref["sha256"],
            },
        )
        return {"stage": until, "study_sha256": study_ref["sha256"], "result": report}


def attribute_contrast_inputs(
    root: Path, *, family: str, report_sha256: str, source_run_id: str,
    output_root: Path, output_run_id: str,
) -> dict:
    """Read a completed v1 study into the explicit private contrast protocol.

    The caller supplies its trusted report hash and run-root names. No run stage,
    generator, predictor, old report, metric or seal is executed or rewritten.
    """
    import ast

    from . import study_contract, study_report

    root, output = Path(root), Path(output_root)
    for value in (source_run_id, output_run_id):
        study_contract._identity(value, "attribute_export", "run_id")
    if source_run_id == output_run_id or root.resolve() == output.resolve():
        raise ValueError("Attribute export requires distinct source/output roots and run IDs")
    report_ref = store.reference(root / "study-report.json", root)
    if report_ref["sha256"] != report_sha256:
        raise ValueError("Caller study report anchor differs")
    report = runner._read_seal(root, "study-report.json")
    seal_ref = store.reference(root / "study-predict-seal.json", root)
    seal = runner._read_seal(root, "study-predict-seal.json")
    binding_ref = store.reference(root / "study.lock.json", root)
    binding = runner._read_seal(root, "study.lock.json")
    if (seal_ref not in report["inputs"] or binding_ref not in report["inputs"]
            or report["inclusion_intervention"] !=
            "replace_one_other_rows_unchanged_common_sampling_rng"):
        raise ValueError("Completed study report/prediction seal binding differs")
    store.verify(root, report["inputs"])
    plan = store.verified_json(root, binding["plan"])
    if seal["plan"] != binding["plan"]:
        raise ValueError("Prediction seal belongs to another plan")
    config = binding["config"]
    if config["schema_version"] != "shadow-zoo-release-study-v1":
        raise ValueError("Unsupported source study profile")
    if family not in config["base"]["generators"]:
        raise ValueError("Unknown source generator family")
    if report["attribute_task"] != config["attribute"]:
        raise ValueError("Source report attribute task differs")
    # Read-only reconstruction is supported for this exact v1 run calculation.
    # The whole source snapshot remains bound; matching this AST proves no
    # attestation or original-paper fidelity for the process that created it.
    name = "source_snapshot/shadow_zoo/release_study.py"
    revisions = [ref for ref in plan["snapshots"] if ref["path"] == name]
    if len(revisions) != 1:
        raise ValueError("Reviewed v1 source snapshot is unavailable")
    store.verify(root, revisions)

    def run_ast(content):
        tree = ast.parse(content)
        functions = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "run"]
        if len(functions) != 1:
            raise ValueError("Unsupported v1 source calculation")
        return ast.dump(functions[0], include_attributes=False)

    if run_ast((root / name).read_text()) != run_ast(Path(__file__).read_text()):
        raise ValueError("Source v1 run calculation differs from the reviewed reader profile")
    schema = TableSchema.from_dict(plan["schema"])
    task = AttributeTask.from_dict(config["attribute"])
    task.query_schema(schema)
    numeric = task.target in schema.numeric
    game = {
        "schema_version": "zoo-game-signature-v2", "game_id": "legacy-v1-row-replacement-readout",
        "split_unit": "record", "split_scope": "within_fold", "membership_unit": "record",
        "membership_inclusion": "single_record", "score_aggregation_unit": "record",
        "independent_cluster_unit": None, "privacy_unit": "record",
        "intervention": "replace_one", "intervention_unit": "record",
        "cardinality_policy": "fixed_records", "count_visibility": "public",
        "donor_law": "same_world_control_position", "query_unit": "record",
        "query_columns": list(task.known_columns), "aggregation": "none",
        "weighting": study_report.ATTRIBUTE_WEIGHTING, "metric": "MAE" if numeric else "error",
        "fpr_unit": "not_applicable", "target_fpr": None, "fpr_policy": "not_applicable",
        "identity_scope": "declared_source_ids_within_registered_population",
        "entity_namespace": "legacy-release-study-source-ids",
        "unknown_reasons": {
            "independent_cluster_unit": "No independent population custody supplied",
        },
    }
    analysis = study_report.validate_attribute_analysis({
        "game_signature": game, "attribute_task": config["attribute"],
        "loss": "absolute_error" if numeric else "zero_one", "method_id": "release_knn",
        "weighting": study_report.ATTRIBUTE_WEIGHTING,
        "generator_setting_sha256": store.fingerprint(config["base"]["generators"][family]),
        "attack_setting_sha256": store.fingerprint({
            "methods": ["background_knn", "release_knn"], "neighbors": config["neighbors"],
            "release_reference": "background_plus_release",
        }),
    })
    output.mkdir(parents=True, exist_ok=True, mode=0o700)
    output.chmod(0o700)
    prefix = "attribute-readout/" + store.fingerprint({
        "report": report_ref, "family": family, "analysis": analysis,
    })
    source_refs = [report_ref, seal_ref, binding_ref, binding["plan"], *revisions]

    def original(ref):
        source_refs.append(ref)
        return store.verified_json(root, ref)

    def source_ref(ref):
        return {"run_id": source_run_id, "artifact": ref}

    def save(name, value):
        return {"run_id": output_run_id,
                "artifact": runner._save(output, f"{prefix}/{name}", value)}

    pair_refs = []
    for record in seal["records"]:
        if record["kind"] != "inclusion_pair":
            continue
        world = plan["worlds"][record["world_index"]]
        if world["family"] != family:
            continue
        if world["role"] != "confirmation" or record["prediction"] not in report["inputs"]:
            raise ValueError("Paired prediction is not in the completed report")
        n, i = config["base"]["member_count"], record["target_position"]
        if (type(i) is not int or not 0 <= i < n
                or record["membership_game"] != "fixed_size_replace_one"
                or record["unchanged_training_records"] != n - 1):
            raise ValueError("Invalid source replacement intervention")
        prediction_receipt_path = str(Path(record["prediction"]["path"]).parent / "receipt.json")
        prediction_receipt = runner._read_seal(root, prediction_receipt_path)
        source_refs.append(store.reference(root / prediction_receipt_path, root))
        expected_inputs = [binding["plan"], binding_ref, record["included"]["release"],
                           record["excluded"]["release"], world["leaves"]["background"],
                           world["leaves"]["member"]]
        if (prediction_receipt["outputs"] != [record["prediction"]]
                or prediction_receipt["key"]["stage"] != "study_pair_predict"
                or prediction_receipt["key"]["plan"] != binding["plan"]
                or prediction_receipt["inputs"] != expected_inputs):
            raise ValueError("Source paired prediction query/release lineage differs")
        prediction = original(record["prediction"])
        if set(prediction) != {"included", "excluded"} or any(
            set(arm) != {"background_knn", "release_knn"} for arm in prediction.values()
        ):
            raise ValueError("Source pair prediction roster differs")
        if prediction["included"]["background_knn"] != prediction["excluded"]["background_knn"]:
            raise ValueError("Background-only predictions differ across inclusion arms")
        member = original(world["leaves"]["member"])
        control = original(world["leaves"]["control"])
        background = original(world["leaves"]["background"])
        if len(member) != n or len(control) != n or not background:
            raise ValueError("Source member/control/background support differs")
        original_ids = world["source_ids"][:n]
        replacement_ids = original_ids.copy()
        replacement_ids[i] = world["source_ids"][n + i]
        replacement = copy.deepcopy(member)
        replacement[i] = control[i]
        if (len(world["source_ids"]) != 2 * n + len(background)
                or any(not isinstance(sid, str) or not sid.strip() for sid in world["source_ids"])
                or len(set(world["source_ids"])) != len(world["source_ids"])):
            raise ValueError("Source identity alignment/reuse differs within the paired world")
        for arm, ids, table in (("included", original_ids, member),
                                ("excluded", replacement_ids, replacement)):
            source = record[arm]
            fitted, release = original(source["model"]), original(source["release"])
            receipt_path = str(Path(source["model"]["path"]).parent / "receipt.json")
            receipt = runner._read_seal(root, receipt_path)
            receipt_ref = store.reference(root / receipt_path, root)
            source_refs.append(receipt_ref)
            if (receipt["outputs"] != [source["model"]]
                    or receipt["key"]["stage"] != "study_generator_fit"
                    or receipt["key"]["plan"] != binding["plan"]
                    or len(receipt["inputs"]) != 3
                    or receipt["inputs"][:2] != [binding["plan"], binding_ref]):
                raise ValueError("Source fit receipt lineage differs")
            sample_path = str(Path(source["release"]["path"]).parent / "receipt.json")
            sample_receipt = runner._read_seal(root, sample_path)
            source_refs.append(store.reference(root / sample_path, root))
            if (sample_receipt["outputs"] != [source["release"]]
                    or sample_receipt["key"]["stage"] != "study_sample"
                    or sample_receipt["key"]["plan"] != binding["plan"]
                    or sample_receipt["inputs"] != [binding["plan"], binding_ref, source["model"]]):
                raise ValueError("Source sample model/seed lineage differs")
            actual_table = original(receipt["inputs"][-1])
            if (store.json_bytes(actual_table) != store.json_bytes(table)
                    or fitted["training_source_ids"] != ids
                    or source["training_source_ids"] != ids or fitted["seed"] != world["seed"]
                    or release["seed"] != world["seed"] + 2
                    or len(release["records"]) != config["base"]["release_count"]):
                raise ValueError("Source pair table, source IDs, seeds or release count differs")
        target_id = original_ids[i]
        pair_id = "pair-" + store.fingerprint({"world": world["id"], "target": i})[:32]
        query = {"query_ids": [target_id], "columns": list(task.known_columns),
                 "rows": [{c: member[i][c] for c in task.known_columns}]}
        truth = {"query_ids": [target_id], "target_column": task.target,
                 "values": [member[i][task.target]]}
        pair_binding = {
            "analysis_sha256": store.fingerprint(analysis), "population_id": world["population"],
            "release_id": "pending-source-binding",
            "target_ids": [target_id], "query_ref": save(f"{pair_id}-query.json", query),
            "truth_ref": save(f"{pair_id}-truth.json", truth),
            "background_ref": source_ref(world["leaves"]["background"]),
            "fit_seed": world["seed"], "sample_seed": world["seed"] + 2,
            "provenance": {
                "source_contract_sha256": store.fingerprint(plan["sources"]),
                "pair_plan_sha256": binding_ref["sha256"],
                "other_training_sha256": store.fingerprint({
                    "rows": member[:i] + member[i + 1:],
                    "ids": original_ids[:i] + original_ids[i + 1:],
                }),
                "donor_identity_sha256": store.fingerprint({
                    "id": replacement_ids[i], "row": control[i],
                }),
                "included_release_sha256": record["included"]["release"]["sha256"],
                "excluded_release_sha256": record["excluded"]["release"]["sha256"],
            },
        }
        pair_binding["release_id"] = study_report._attribute_release_key(pair_binding)
        arms = {"background": prediction["included"]["background_knn"],
                "included": prediction["included"]["release_knn"],
                "excluded": prediction["excluded"]["release_knn"]}
        if any(not isinstance(values, list) or len(values) != 1 for values in arms.values()):
            raise ValueError("Source target prediction support differs")
        pair_refs.append(save(f"{pair_id}.json", {
            "schema_version": study_report.ATTRIBUTE_PAIR_VERSION, "pair_id": pair_id,
            "arms": {arm: {"binding": pair_binding,
                            "predictions": [{"query_id": target_id, "value": values[0]}]}
                     for arm, values in arms.items()},
        }))
    # New, derived seals contain the complete selected-family roster. Old report
    # and all original prediction/fit/sample artifacts remain byte-for-byte intact.
    seal_ref = save("predictions.json", {
        "schema_version": "attribute-contrast-prediction-seal-v1",
        "analysis_sha256": store.fingerprint(analysis), "pairs": pair_refs,
    })
    refs = {store.fingerprint(ref): source_ref(ref) for ref in source_refs}
    completed = save("source-report.json", {
        "schema_version": "attribute-contrast-source-report-v1", "prediction_seal": seal_ref,
        "source_refs": list(refs.values()), "state": "scored",
    })
    return save("inputs.json", {
        "schema_version": study_report.ATTRIBUTE_INPUT_VERSION, "analysis": analysis,
        "source_report": completed, "prediction_seal": seal_ref,
    })


def describe_utility_metrics(metrics: dict, *, target: str, numeric: bool, game: dict) -> dict:
    """Opt-in definitions for downstream control utility, separate from AIA utility."""
    from .metric_definitions import downstream_metadata

    return downstream_metadata(metrics, target=target, numeric=numeric, game=game)
