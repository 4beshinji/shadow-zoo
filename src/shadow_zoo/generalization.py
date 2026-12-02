"""World learning, sealed transfer calibration and population-paired diagnostics.

The evaluator owns world definitions and truth. Trusted attack adapters see only
visible score features/descriptors and explicitly permitted development labels.
This runner is a function-argument boundary, not an OS isolation claim.
"""

from __future__ import annotations

import copy
import os
import resource
import time
from pathlib import Path
from typing import Callable

import numpy as np
import pandas as pd
from scipy.stats import norm
from threadpoolctl import threadpool_limits

from . import artifacts as store
from . import execution, runner
from .contracts import Registry, TableSchema
from .learning import LearningRegistry, default_learning_registry, visible_features
from .registry import default_registry
from .tabular import ATTACKS, calibrate_threshold, membership_metrics, validate

STAGES = (
    "prepare",
    "generator_fit",
    "sample",
    "features",
    "attack_fit",
    "predict",
    "calibrate",
    "score",
)
ARMS = ("direct", "single_world", "multi_world", "learned_selector")
AXES = {"new_draw", "distribution_shift", "unseen_family", "other_corpus"}
ROLES = {"fit", "selection", "calibration", "confirmation"}
PERMISSION = {
    "fit": ["membership"],
    "selection": ["membership"],
    "calibration": ["nonmembership"],
    "confirmation": [],
}


def validate_config(config: dict, registry: Registry, learning: LearningRegistry) -> None:
    required = {
        "schema_version",
        "protocol",
        "worlds",
        "generators",
        "features",
        "direct",
        "learner",
        "selector",
        "training_permission",
        "member_count",
        "background_count",
        "release_count",
        "target_fpr",
        "rare",
        "seed",
        "statistics",
    }
    if set(config) != required or config["schema_version"] != "shadow-zoo-generalization-v1":
        raise ValueError("Generalization configuration fields/version differ")
    if config["protocol"] not in {"family_known_audit", "family_unknown_transfer"}:
        raise ValueError("Unknown calibration protocol")
    if config["training_permission"] != PERMISSION:
        raise ValueError("Training permission must separate confirmation truth")
    for name in ("member_count", "background_count", "release_count"):
        if type(config[name]) is not int or config[name] < 2:
            raise ValueError("Positive role/sample counts of at least two required")
    if type(config["seed"]) is not int or config["seed"] < 0:
        raise ValueError("Invalid model seed")
    fpr = config["target_fpr"]
    if isinstance(fpr, bool) or not isinstance(fpr, (int, float)) or not 0 < fpr < 1:
        raise ValueError("Invalid target FPR")
    methods = config["features"]
    if (
        not isinstance(methods, list)
        or not methods
        or len(set(methods)) != len(methods)
        or set(methods) - set(ATTACKS)
        or config["direct"] not in methods
    ):
        raise ValueError("Visible feature/direct identities differ")
    for field in ("learner", "selector"):
        spec = config[field]
        if set(spec) != {"adapter", "params"} or spec["adapter"] not in learning.attacks:
            raise ValueError("Unknown attack lifecycle")
    if not isinstance(config["generators"], dict) or not config["generators"]:
        raise ValueError("Generator lifecycles required")
    for spec in config["generators"].values():
        if set(spec) != {"adapter", "params"} or spec["adapter"] not in learning.generators:
            raise ValueError("Unknown generator lifecycle")
    if config["rare"] is not None and set(config["rare"]) != {"column", "equals"}:
        raise ValueError("Invalid visible rare predicate")
    stats = config["statistics"]
    if (
        set(stats)
        != {
            "independent_unit",
            "confidence",
            "bootstrap_draws",
            "minimum_clusters",
            "minimum_calibration_nonmembers",
            "minimum_rare_support",
            "maximum_interval_width",
        }
        or stats["independent_unit"] != "population"
        or not 0 < stats["confidence"] < 1
        or not 0 < stats["maximum_interval_width"] <= 2
        or any(
            type(stats[k]) is not int or stats[k] < 1
            for k in (
                "bootstrap_draws",
                "minimum_clusters",
                "minimum_calibration_nonmembers",
                "minimum_rare_support",
            )
        )
    ):
        raise ValueError("Explicit independent-unit/support/precision contract required")
    worlds = config["worlds"]
    if not isinstance(worlds, list) or not worlds:
        raise ValueError("World definitions required")
    identities, populations, roles = set(), {}, set()
    for w in worlds:
        if set(w) != {"id", "role", "population", "transfer_axis", "dataset", "family", "seed"}:
            raise ValueError("World definition fields differ")
        if any(not isinstance(w[k], str) or not w[k] for k in ("id", "population", "family")):
            raise ValueError("World identities required")
        if (
            w["id"] in identities
            or w["role"] not in ROLES
            or w["family"] not in config["generators"]
        ):
            raise ValueError("Duplicate world/unknown role/family")
        if type(w["seed"]) is not int or w["seed"] < 0:
            raise ValueError("Invalid world seed")
        if w["transfer_axis"] not in AXES | {"development"} or (
            (w["role"] == "confirmation") == (w["transfer_axis"] == "development")
        ):
            raise ValueError("Confirmation transfer axis required")
        spec = w["dataset"]
        if set(spec) != {"adapter", "params"}:
            raise ValueError("Dataset world specification differs")
        registry.get("dataset", spec["adapter"])
        # Repeated releases of one population cannot be relabelled as fresh populations.
        draw = store.fingerprint(spec)
        if draw in populations and populations[draw] != w["population"]:
            raise ValueError("Same dataset draw cannot count as independent populations")
        if w["population"] in populations and populations[w["population"]] != draw:
            raise ValueError("Population identity maps to different dataset draws")
        populations[draw], populations[w["population"]] = w["population"], draw
        identities.add(w["id"])
        roles.add(w["role"])
    if roles != ROLES:
        raise ValueError("Disjoint fit, selection, calibration, confirmation worlds required")
    development = {w["family"] for w in worlds if w["role"] != "confirmation"}
    calibration = {w["family"] for w in worlds if w["role"] == "calibration"}
    for w in worlds:
        if w["role"] != "confirmation":
            continue
        if w["transfer_axis"] == "unseen_family" and w["family"] in development:
            raise ValueError("Held-out family present in learning/selection/calibration")
        if w["transfer_axis"] == "new_draw" and w["family"] not in development:
            raise ValueError("New-draw axis requires a known development family")
        if config["protocol"] == "family_known_audit" and w["family"] not in calibration:
            raise ValueError("Known-family audit needs family calibration; use unknown protocol")


def _sources(config: dict, registry: Registry, learning: LearningRegistry) -> dict[str, Path]:
    paths = {
        f"shadow_zoo/{p.relative_to(Path(__file__).parent)}": p
        for p in sorted(Path(__file__).parent.rglob("*.py"))
    }
    adapters = [registry.get("dataset", w["dataset"]["adapter"]) for w in config["worlds"]]
    adapters += [learning.generators[s["adapter"]] for s in config["generators"].values()]
    adapters += [learning.attacks[config[f]["adapter"]] for f in ("learner", "selector")]
    for a in adapters:
        functions = (
            [a.function]
            if hasattr(a, "function")
            else [a.fit, getattr(a, "sample", None), getattr(a, "predict", None)]
        )
        files = [Path(f.__code__.co_filename) for f in functions if f is not None]
        for p in [*files, *a.source_files]:
            p = Path(p)
            if p.resolve() not in {q.resolve() for q in paths.values()}:
                paths[f"extensions/{a.name}/{len(paths)}-{p.name}"] = p
    return paths


def _identities(config: dict, registry: Registry, learning: LearningRegistry) -> dict:
    result = {}

    def identity(adapter, functions):
        return {
            "version": adapter.version,
            "callables": [f"{f.__module__}.{f.__qualname__}" for f in functions],
        }

    for w in config["worlds"]:
        a = registry.get("dataset", w["dataset"]["adapter"])
        result[f"dataset/{a.name}"] = identity(a, [a.function])
    for s in config["generators"].values():
        a = learning.generators[s["adapter"]]
        result[f"generator/{a.name}"] = identity(a, [a.fit, a.sample])
    for f in ("learner", "selector"):
        a = learning.attacks[config[f]["adapter"]]
        result[f"attack/{a.name}"] = identity(a, [a.fit, a.predict])
    return result


def prepare(
    root: Path,
    config: dict,
    registry: Registry,
    learning: LearningRegistry,
    anchor: str | None = None,
) -> dict:
    validate_config(config, registry, learning)
    paths = _sources(config, registry, learning)
    contract = {
        "config": config,
        "sources": runner.source_contract(paths),
        "environment": runner.environment(),
        "adapters": _identities(config, registry, learning),
    }
    if (root / "plan.lock.json.anchor.json").exists():
        ref = store.read_json(root / "plan.lock.json.anchor.json")
        if anchor is not None and ref["sha256"] != anchor:
            raise ValueError("Caller plan anchor differs")
        plan = store.verified_json(root, ref)
        if any(plan[k] != v for k, v in contract.items()):
            raise ValueError("Generalization inputs/code/environment changed; use a new run")
        for e in plan["external_sources"]:
            if store.reference(Path(e["path"]), Path(e["path"]).parent) != e["reference"]:
                raise ValueError("External dataset hash mismatch")
        store.verify(
            root, plan["snapshots"] + [r for w in plan["worlds"] for r in w["leaves"].values()]
        )
        return plan
    if anchor is not None:
        raise ValueError("Anchor requires prepared run")
    worlds, external, schemas, source_roles, snapshots = [], [], [], {}, []
    for label, p in paths.items():
        store.publish(root / "source_snapshot" / label, p.read_bytes())
        snapshots.append(store.reference(root / "source_snapshot" / label, root))
    for i, definition in enumerate(config["worlds"]):
        spec = definition["dataset"]
        bundle = registry.get("dataset", spec["adapter"]).function(copy.deepcopy(spec["params"]))
        if bundle.group_ids is not None or set(bundle.partitions) != {"train", "test"}:
            raise ValueError("Generalization v1 requires row train/test dataset")
        schema = bundle.schema
        schemas.append(schema.as_dict())
        for p in bundle.source_files:
            ref = store.reference(p, p.parent)
            if (
                bundle.custody.get("loaded_source_hashes", {}).get(str(p.resolve()))
                != ref["sha256"]
            ):
                raise ValueError("Dataset loaded byte custody differs")
            external.append({"path": str(p.resolve()), "reference": ref})
        split = "test" if definition["role"] == "confirmation" else "train"
        frame = bundle.partitions[split]
        validate(frame, schema)
        n, b = config["member_count"], config["background_count"]
        if len(frame) < 2 * n + b or len(bundle.source_ids[split]) != len(frame):
            raise ValueError("Insufficient world rows/source IDs")
        order = np.random.default_rng(definition["seed"]).permutation(len(frame))[: 2 * n + b]
        data = frame.iloc[order].reset_index(drop=True)
        member, control, background = data.iloc[:n], data.iloc[n : 2 * n], data.iloc[2 * n :]
        ids = [bundle.source_ids[split][j] for j in order]
        if len(set(ids)) != len(ids):
            raise ValueError("Repeated source identity within world")
        for identifier in ids:
            if identifier in source_roles and source_roles[identifier] != definition["role"]:
                raise ValueError(
                    "Source record crosses training/selection/calibration/confirmation"
                )
            source_roles[identifier] = definition["role"]
        shuffle = np.random.default_rng(definition["seed"] + 1).permutation(2 * n)
        query = pd.concat([member, control], ignore_index=True).iloc[shuffle].reset_index(drop=True)
        rare = config["rare"]
        if rare and rare["column"] not in schema.columns:
            raise ValueError("Unknown rare column")
        prefix = f"worlds/{i}"
        leaves = {
            k: runner._save(root, f"{prefix}/{k}.json", f.to_dict("records"))
            for k, f in (
                ("member", member),
                ("control", control),
                ("background", background),
                ("query", query),
            )
        }
        leaves["truth"] = runner._save(
            root,
            f"{prefix}/truth.json",
            {
                "labels": np.r_[np.ones(n, int), np.zeros(n, int)][shuffle].tolist(),
                "rare": (query[rare["column"]] == rare["equals"]).tolist()
                if rare
                else [False] * (2 * n),
                "query_ids": [ids[j] for j in shuffle],
            },
        )
        worlds.append(
            {
                **definition,
                "index": i,
                "leaves": leaves,
                "source_ids": ids,
                "custody": bundle.custody,
            }
        )
    if any(s != schemas[0] for s in schemas):
        raise ValueError("Transfer worlds require identical visible schema")
    if runner.source_contract(paths) != contract["sources"]:
        raise ValueError("Code changed during source capture")
    plan = {
        **contract,
        "schema": schemas[0],
        "worlds": worlds,
        "snapshots": snapshots,
        "external_sources": external,
        "information_boundary": "trusted_function_arguments",
        "attacker_visible": ["release", "background", "query", "schema", "fixed_feature_names"],
        "evaluator_only": ["world_id", "family", "population", "source_ids", "confirmation_truth"],
    }
    runner._seal(root, "plan.lock.json", plan)
    return plan


def _task(root: Path, stage: str, identity: str, inputs: list[dict], compute: Callable) -> dict:
    """Cache one fitted model or sample with its full plan and upstream lineage."""
    plan = store.reference(root / "plan.lock.json", root)
    key = {"stage": stage, "identity": identity, "plan": plan}
    path, receipt = runner._receipt(root, key, [plan, *inputs])
    if receipt is not None:
        # Receipt itself is anchored; output hashes alone do not bind its lineage.
        if not Path(f"{path}.anchor.json").exists():
            runner._seal(root, str(path.relative_to(root)), receipt)
        sealed = runner._read_seal(root, str(path.relative_to(root)))
        if sealed != receipt:
            raise ValueError("Task receipt differs")
        return receipt["outputs"][0]
    if execution.available_memory_mib() < 8 * 1024 + 512:
        raise RuntimeError("Insufficient headroom for single-worker research task")
    started = time.perf_counter()
    result = compute()
    if execution.available_memory_mib() < 8 * 1024:
        raise RuntimeError("Live memory reserve breached before task sealing")
    ref = runner._save(root, str(path.parent.relative_to(root) / "artifact.json"), result)
    runner._seal(
        root, str(path.relative_to(root)), {"key": key, "inputs": [plan, *inputs], "outputs": [ref]}
    )
    store.publish_json(
        root / "execution_status" / f"{time.time_ns()}.json",
        {
            "stage": stage,
            "identity": identity,
            "artifact": ref,
            "wall_seconds": time.perf_counter() - started,
            "process_peak_rss_mib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024,
            "effective_workers": 1,
            "threads_per_worker": 1,
            "rss_scope": "cumulative_process_peak_not_incremental_task_allocation",
        },
    )
    return ref


def _seal_stage(root: Path, stage: str, records: list[dict]) -> dict:
    value = {"plan": store.reference(root / "plan.lock.json", root), "records": records}
    runner._seal(root, f"{stage}-seal.json", value)
    return value


def generate(root: Path, plan: dict, learning: LearningRegistry, *, sample: bool) -> dict:
    config, schema = plan["config"], TableSchema.from_dict(plan["schema"])
    records = []
    for w in plan["worlds"]:
        spec = config["generators"][w["family"]]
        adapter = learning.generators[spec["adapter"]]
        ref = _task(
            root,
            "generator_fit",
            str(w["index"]),
            [w["leaves"]["member"]],
            lambda w=w, spec=spec, adapter=adapter: adapter.fit(
                runner._table(root, w["leaves"]["member"], schema),
                schema,
                w["seed"],
                copy.deepcopy(spec["params"]),
            ),
        )
        if sample:
            sample_ref = _task(
                root,
                "sample",
                str(w["index"]),
                [ref],
                lambda ref=ref, w=w, adapter=adapter: _sample(
                    root, ref, adapter, schema, config["release_count"], w["seed"] + 2
                ),
            )
            records.append(
                {
                    "index": w["index"],
                    "model": ref,
                    "release": sample_ref,
                    "fit_count": 1,
                    "sampling_count": 1,
                    "generated_rows": config["release_count"],
                }
            )
        else:
            records.append({"index": w["index"], "model": ref, "fit_count": 1})
    return _seal_stage(root, "sample" if sample else "generator_fit", records)


def _sample(root, model_ref, adapter, schema, count, seed) -> list:
    release = adapter.sample(store.verified_json(root, model_ref), count, seed)
    validate(release, schema)
    if len(release) != count:
        raise ValueError("Sampling row count differs")
    return release.to_dict("records")


def features(root: Path, plan: dict, sampled: dict) -> dict:
    schema, config = TableSchema.from_dict(plan["schema"]), plan["config"]
    records = []
    for r in sampled["records"]:
        w = plan["worlds"][r["index"]]
        inputs = [r["release"], w["leaves"]["background"], w["leaves"]["query"]]

        def compute(inputs=inputs):
            f, d = visible_features(
                *(runner._table(root, x, schema) for x in inputs), schema, config["features"]
            )
            if not np.isfinite(f).all() or not np.isfinite(d).all():
                raise ValueError("Nonfinite visible features")
            return {"features": f.tolist(), "descriptor": d.tolist()}

        records.append(
            {
                "index": w["index"],
                "features": _task(root, "features", str(w["index"]), inputs, compute),
            }
        )
    return _seal_stage(root, "features", records)


def fit_attacks(root: Path, plan: dict, feature_seal: dict, learning: LearningRegistry) -> dict:
    config = plan["config"]
    models = []
    for arm, role, field in (
        ("single_world", "fit", "learner"),
        ("multi_world", "fit", "learner"),
        ("learned_selector", "selection", "selector"),
    ):
        selected = [
            r for r in feature_seal["records"] if plan["worlds"][r["index"]]["role"] == role
        ]
        if arm == "single_world":
            selected = selected[:1]
        spec = config[field]
        inputs = [
            ref
            for r in selected
            for ref in (r["features"], plan["worlds"][r["index"]]["leaves"]["truth"])
        ]

        def compute(selected=selected, spec=spec):
            examples = []
            for r in selected:
                visible = store.verified_json(root, r["features"])
                truth = store.verified_json(root, plan["worlds"][r["index"]]["leaves"]["truth"])
                examples.append({**visible, "labels": truth["labels"]})
            return learning.attacks[spec["adapter"]].fit(
                examples, config["seed"], copy.deepcopy(spec["params"])
            )

        models.append(
            {
                "arm": arm,
                "adapter": spec["adapter"],
                "training_world_indices": [r["index"] for r in selected],
                "model": _task(root, "attack_fit", arm, inputs, compute),
            }
        )
    return _seal_stage(root, "attack_fit", models)


def predict(
    root: Path, plan: dict, feature_seal: dict, models: dict, learning: LearningRegistry
) -> dict:
    config, records = plan["config"], []
    for r in feature_seal["records"]:
        w = plan["worlds"][r["index"]]
        if w["role"] not in {"calibration", "confirmation"}:
            continue
        inputs = [r["features"], *[m["model"] for m in models["records"]]]

        def compute(r=r):
            visible = store.verified_json(root, r["features"])
            f, d = np.array(visible["features"]), np.array(visible["descriptor"])
            scores = {"direct": f[:, config["features"].index(config["direct"])].tolist()}
            for m in models["records"]:
                model = store.verified_json(root, m["model"])
                values = np.asarray(
                    learning.attacks[m["adapter"]].predict(model, f.copy(), d.copy())
                )
                if values.shape != (len(f),) or not np.isfinite(values).all():
                    raise ValueError("Learned prediction shape/value differs")
                scores[m["arm"]] = values.tolist()
            return {"scores": scores}

        records.append(
            {
                "index": w["index"],
                "prediction": _task(root, "predict", str(w["index"]), inputs, compute),
            }
        )
    return _seal_stage(root, "predict", records)


def calibrate(root: Path, plan: dict, predictions: dict) -> dict:
    config = plan["config"]
    if (root / "calibrate-seal.json.anchor.json").exists():
        seal = runner._read_seal(root, "calibrate-seal.json")
        store.verify(root, seal["inputs"])
        return seal
    pooled, unique_ids, populations = {}, {}, {}
    inputs = [store.reference(root / "predict-seal.json", root)]
    for r in predictions["records"]:
        w = plan["worlds"][r["index"]]
        if w["role"] != "calibration":
            continue
        inputs.extend([r["prediction"], w["leaves"]["truth"]])
        truth = store.verified_json(root, w["leaves"]["truth"])
        labels = np.array(truth["labels"])
        scores = store.verified_json(root, r["prediction"])["scores"]
        scope = w["family"] if config["protocol"] == "family_known_audit" else "global"
        for arm in ARMS:
            pooled.setdefault((scope, arm), []).extend(np.array(scores[arm])[labels == 0].tolist())
            unique_ids.setdefault((scope, arm), set()).update(
                identifier
                for identifier, label in zip(truth["query_ids"], labels, strict=True)
                if label == 0
            )
            populations.setdefault((scope, arm), set()).add(w["population"])
    result = {
        "inputs": inputs,
        "protocol": config["protocol"],
        "target_fpr": config["target_fpr"],
        "tie_rule": "strict_greater_than",
        "quantile": "higher",
        "thresholds": [
            {
                "scope": scope,
                "arm": arm,
                "nonmember_support": len(v),
                "unique_nonmember_records": len(unique_ids[scope, arm]),
                "population_clusters": len(populations[scope, arm]),
                "threshold": calibrate_threshold(np.array(v), config["target_fpr"]),
            }
            for (scope, arm), v in pooled.items()
        ],
        "confirmation_truth_used": False,
        "family_used_for_routing": config["protocol"] == "family_known_audit",
    }
    runner._seal(root, "calibrate-seal.json", result)
    return result


def rate_interval(positives: int, support: int, confidence: float) -> list[float] | None:
    """Wilson interval conditional on one release; population bootstrap is separate."""
    if support == 0:
        return None
    z = norm.ppf((1 + confidence) / 2)
    p = positives / support
    denominator = 1 + z**2 / support
    center = (p + z**2 / (2 * support)) / denominator
    width = z * np.sqrt(p * (1 - p) / support + z**2 / (4 * support**2)) / denominator
    return [float(max(0, center - width)), float(min(1, center + width))]


def paired_summary(rows: list[dict], config: dict) -> list[dict]:
    """Average repeated releases inside population before paired resampling."""
    stats, outputs = config["statistics"], []
    conditions = sorted({(r["transfer_axis"], r["family"]) for r in rows})
    for axis, family in conditions:
        subset = [r for r in rows if (r["transfer_axis"], r["family"]) == (axis, family)]
        populations = sorted({r["population"] for r in subset})
        for arm in ARMS:
            out = {
                "transfer_axis": axis,
                "family": family,
                "arm": arm,
                "independent_clusters": len(populations),
                "release_count": len(subset) // len(ARMS),
                "cluster_unit": "declared_population",
                "contrasts": {},
            }
            for metric in ("auc", "tpr", "fpr"):
                deltas, values = [], []
                for population in populations:
                    a = [
                        r[metric]
                        for r in subset
                        if r["population"] == population and r["arm"] == arm
                    ]
                    b = [
                        r[metric]
                        for r in subset
                        if r["population"] == population and r["arm"] == "direct"
                    ]
                    values.append(float(np.mean(a)))
                    deltas.append(float(np.mean(a) - np.mean(b)))
                interval = None
                if len(populations) >= 2:
                    rng = np.random.default_rng(config["seed"])
                    boot = np.asarray(deltas)[
                        rng.integers(0, len(deltas), (stats["bootstrap_draws"], len(deltas)))
                    ].mean(1)
                    tail = (1 - stats["confidence"]) / 2
                    interval = np.quantile(boot, [tail, 1 - tail]).tolist()
                status = "insufficient_support"
                supported = len(populations) >= stats["minimum_clusters"] and interval is not None
                if supported and interval[1] - interval[0] <= stats["maximum_interval_width"]:
                    direction = -1 if metric == "fpr" else 1
                    status = (
                        "improved"
                        if direction * interval[0] > 0 and direction * interval[1] > 0
                        else "worsened"
                        if direction * interval[0] < 0 and direction * interval[1] < 0
                        else "inconclusive"
                    )
                out["contrasts"][metric] = {
                    "mean": float(np.mean(values)),
                    "paired_minus_direct": float(np.mean(deltas)),
                    "interval": interval,
                    "assessment": status,
                    "fpr_direction": "lower_is_better" if metric == "fpr" else None,
                }
            outputs.append(out)
    return outputs


def score(root: Path, plan: dict, predictions: dict, calibration: dict) -> dict:
    if (root / "report.json.anchor.json").exists():
        report = runner._read_seal(root, "report.json")
        store.verify(root, report["inputs"])
        return report
    config, rows = plan["config"], []
    thresholds = {(t["scope"], t["arm"]): t for t in calibration["thresholds"]}
    inputs = [
        store.reference(root / f"{s}-seal.json", root)
        for s in ("sample", "attack_fit", "predict", "calibrate")
    ]
    # Record opening after every prediction and threshold has been sealed.
    if (root / "confirmation-opening.json").exists():
        opening = store.read_json(root / "confirmation-opening.json")
        if opening["prediction"] != inputs[2] or opening["calibration"] != inputs[3]:
            raise ValueError("Confirmation opening lineage differs")
    else:
        opening = {
            "prediction": inputs[2],
            "calibration": inputs[3],
            "first_opened_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        }
    runner._seal(root, "confirmation-opening.json", opening)
    for r in predictions["records"]:
        w = plan["worlds"][r["index"]]
        if w["role"] != "confirmation":
            continue
        inputs.extend([r["prediction"], w["leaves"]["truth"]])
        truth = store.verified_json(root, w["leaves"]["truth"])
        labels, rare = np.array(truth["labels"]), np.array(truth["rare"])
        scores = store.verified_json(root, r["prediction"])["scores"]
        scope = w["family"] if config["protocol"] == "family_known_audit" else "global"
        for arm in ARMS:
            threshold = thresholds[scope, arm]
            metrics = membership_metrics(
                np.array(scores[arm]), labels, threshold["threshold"], rare
            )
            intervals = {
                k: rate_interval(
                    metrics[f"{k}_positives"],
                    metrics[f"{k}_support"],
                    config["statistics"]["confidence"],
                )
                for k in ("member", "nonmember", "rare_member", "rare_nonmember")
            }
            rows.append(
                {
                    "world": w["id"],
                    "population": w["population"],
                    "family": w["family"],
                    "transfer_axis": w["transfer_axis"],
                    "arm": arm,
                    **metrics,
                    "threshold": threshold["threshold"],
                    "target_fpr": config["target_fpr"],
                    "calibration_nonmembers": threshold["nonmember_support"],
                    "observed_fpr_above_target": metrics["fpr"] > config["target_fpr"],
                    "conditional_wilson_intervals": intervals,
                    "rare_support_sufficient": min(
                        metrics["rare_member_support"], metrics["rare_nonmember_support"]
                    )
                    >= config["statistics"]["minimum_rare_support"],
                    "release_fidelity": _fidelity(root, plan, w),
                    "interval_scope": "conditional_on_release_not_independent_population_evidence",
                }
            )
    report = {
        "inputs": inputs,
        "protocol": config["protocol"],
        "metrics": rows,
        "summaries": paired_summary(rows, config),
        "target_fpr": config["target_fpr"],
        "tie_rule": "strict_greater_than",
        "calibration_truth_retuning": False,
        "calibration_support_sufficient": all(
            t["unique_nonmember_records"] >= config["statistics"]["minimum_calibration_nonmembers"]
            for t in calibration["thresholds"]
        ),
        "arms": list(ARMS),
        "information_and_compute": {
            "same_release_background_query_features": True,
            "direct": "visible_features_no_labelled_shadow_training",
            "single_world": "first_fit_world_labelled_scores",
            "multi_world": "all_fit_worlds_labelled_scores",
            "learned_selector": "selection_world_labels_visible_release_descriptors",
            "budget_equalized": False,
            "cost_receipts": "lifecycle_artifacts_and_invocation_RSS_wall_time",
        },
        "official_score": False,
        "formal_privacy_guarantee": None,
        "OS_isolation": False,
        "performance_superiority_established": False,
        "inference_scope": "registered_conditions_only; corpus_partitions_not_independent_people",
    }
    runner._seal(root, "report.json", report)
    return report


def _fidelity(root: Path, plan: dict, world: dict) -> dict:
    schema = TableSchema.from_dict(plan["schema"])
    records = runner._read_seal(root, "sample-seal.json")["records"]
    ref = next(r["release"] for r in records if r["index"] == world["index"])
    release = runner._table(root, ref, schema)
    background = runner._table(root, world["leaves"]["background"], schema)
    return {
        "numeric_standardized_mean_gap": {
            c: float(
                abs(release[c].mean() - background[c].mean())
                / max(float(background[c].std(ddof=0)), 1e-12)
            )
            for c in schema.numeric
        },
        "scope": "visible_release_background_fidelity_separate_from_membership_discrimination",
    }


def run(
    config: dict,
    output: Path,
    *,
    until: str = "score",
    anchor: str | None = None,
    registry: Registry | None = None,
    learning: LearningRegistry | None = None,
) -> dict:
    """Run or resume lifecycle stages with fixed sources, dependencies and model lineage."""
    if until not in STAGES:
        raise ValueError("Unknown generalization stage")
    root, registry, learning = (
        Path(output).resolve(),
        registry or default_registry(),
        learning or default_learning_registry(),
    )
    config = copy.deepcopy(config)
    root.parent.mkdir(parents=True, exist_ok=True)
    resources = runner.admission(root)
    for variable in runner.THREAD_VARIABLES:
        os.environ[variable] = "1"
    started = time.perf_counter()
    with threadpool_limits(limits=1), execution.exclusive_run(root):
        plan = prepare(root, config, registry, learning, anchor)
        value = plan
        if until != "prepare":
            value = generate(root, plan, learning, sample=False)
        if STAGES.index(until) >= STAGES.index("sample"):
            value = sampled = generate(root, plan, learning, sample=True)
        if STAGES.index(until) >= STAGES.index("features"):
            value = feature_seal = features(root, plan, sampled)
        if STAGES.index(until) >= STAGES.index("attack_fit"):
            value = models = fit_attacks(root, plan, feature_seal, learning)
        if STAGES.index(until) >= STAGES.index("predict"):
            value = predictions = predict(root, plan, feature_seal, models, learning)
        if STAGES.index(until) >= STAGES.index("calibrate"):
            value = calibration = calibrate(root, plan, predictions)
        if until == "score":
            value = score(root, plan, predictions, calibration)
    invocation = {
        "stage": until,
        "resources": resources,
        "wall_seconds": time.perf_counter() - started,
        "peak_rss_mib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024,
        "plan_sha256": store.reference(root / "plan.lock.json", root)["sha256"],
    }
    store.publish_json(root / "invocations" / f"{time.time_ns()}.json", invocation)
    return {"stage": until, "plan_sha256": invocation["plan_sha256"], "result": value}


def describe_membership_support_v2(
    metrics: dict, *, identity: dict, record_count: int | None,
    query_ids: list[str] | None, query_scope: str, source_ref: dict | None,
) -> dict:
    """Bind an existing world/arm/role leaf with explicit release/population IDs."""
    from .metric_support import describe_membership_leaf

    return describe_membership_leaf(
        metrics, identity=identity, unit="record", record_count=record_count,
        query_ids=query_ids, query_scope=query_scope, source_ref=source_ref,
    )


def describe_population_aggregation_v2(
    leaves: list[dict], *, metric: str, observed_value: float | None,
    summary_source_ref: dict | None,
) -> dict:
    """Describe observed-release means then population-equal weights; no bootstrap."""
    from .metric_support import describe_aggregation

    return describe_aggregation(
        leaves, metric=metric, observed_value=observed_value,
        policy="equal_release_within_population_then_equal_population",
        summary_source_ref=summary_source_ref,
    )


def describe_calibration_support_v2(leaves: list[dict]) -> dict:
    """Report existing extended-score mixing, independently of summary weights."""
    from .metric_support import describe_calibration_pool

    return describe_calibration_pool(leaves)


def with_interval_semantics(
    report: dict,
    statistics: dict,
    *,
    query_assumption: str,
    independence_evidence_ref: dict | None = None,
) -> dict:
    """Read-only opt-in metadata export; preserve existing interval/assessment values.

    Statistics and evidence references are explicit caller declarations. This API
    does not reopen seals, verify external evidence, estimate intervals or write artifacts.
    """
    from . import interval_semantics as semantics

    if not isinstance(query_assumption, str) or query_assumption not in semantics.QUERY_ASSUMPTIONS:
        raise ValueError("Explicit query sampling assumption required")
    if "interval_semantics_export" in report:
        raise ValueError("Report already has an interval semantics export")
    result = copy.deepcopy(report)
    for row in result["metrics"]:
        row["conditional_interval_semantics"] = {
            role: semantics.rate_metadata(
                interval,
                positives=row[f"{role}_positives"],
                support=row[f"{role}_support"],
                confidence=statistics["confidence"],
                query_assumption=query_assumption,
                release={"reported_world": row["world"], "reported_population": row["population"],
                         "artifact_bytes_verified_here": False},
                threshold={"value": row["threshold"], "fixed": True,
                           "calibration_reestimated_here": False},
            )
            for role, interval in row["conditional_wilson_intervals"].items()
        }
    for summary in result["summaries"]:
        rows = [row for row in report["metrics"]
                if row["transfer_axis"] == summary["transfer_axis"]
                and row["family"] == summary["family"]
                and row["arm"] in {summary["arm"], "direct"}]
        populations = sorted({row["population"] for row in rows})
        if len(populations) != summary["independent_clusters"]:
            raise ValueError("Reported population cluster count differs from metric rows")
        observed = [{key: row[key] for key in ("world", "population", "arm", "threshold")}
                    for row in rows]
        for contrast in summary["contrasts"].values():
            contrast["interval_semantics"] = semantics.population_metadata(
                contrast["interval"],
                confidence=statistics["confidence"],
                minimum_clusters=statistics["minimum_clusters"],
                maximum_interval_width=statistics["maximum_interval_width"],
                population_ids=populations,
                observed_releases=observed,
                query_assumption=query_assumption,
                independence_evidence_ref=independence_evidence_ref,
            )
    result["interval_semantics_export"] = {
        "schema_version": semantics.SCHEMA_VERSION,
        "scope": "read_only_explicit_metadata_export",
        "statistics_origin": "explicit_caller_supplied_not_verified_against_artifacts_here",
        "intervals_or_legacy_assessments_recomputed": False,
        "seals_or_source_report_modified": False,
        "population_independence_verified_here": False,
    }
    return result


# C04-W02: explicit v2 entry points; all v1 symbols above retain their bodies.
def validate_calibration_config_v2(
    config: dict, registry: Registry, learning: LearningRegistry
) -> dict:
    """Validate the explicit v2 schema and actual owner evidence."""
    from .calibration_protocol import validate_config_v2

    return validate_config_v2(config, registry, learning)


def prepare_calibration_v2(
    root: Path, config: dict, registry: Registry, learning: LearningRegistry,
    anchor: str | None = None,
) -> dict:
    """Prepare a new explicit v2 plan without converting old run artifacts."""
    from .calibration_protocol import prepare_v2

    return prepare_v2(root, config, registry, learning, anchor)


def calibrate_v2(root: Path, plan: dict, predictions: dict, **kwargs: object) -> dict:
    """Calibrate using only permitted known nonmembership after prediction seals."""
    from .calibration_protocol import calibrate_v2 as implementation

    return implementation(root, plan, predictions, **kwargs)


def score_v2(
    root: Path, plan: dict, predictions: dict, calibration: dict, **kwargs: object
) -> dict:
    """Open confirmation truth only after v2 routing and threshold verification."""
    from .calibration_protocol import score_v2 as implementation

    return implementation(root, plan, predictions, calibration, **kwargs)


def run_v2(config: dict, output: Path, **kwargs: object) -> dict:
    """Run explicitly selected shadow-zoo-generalization-v2 in a new root."""
    from .calibration_protocol import run_v2 as implementation

    return implementation(config, output, **kwargs)
