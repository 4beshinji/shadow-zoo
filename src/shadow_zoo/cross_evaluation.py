"""Paired cross-dataset MIA evaluation with per-condition search and global seals.

Each external task declares an audited fixed setting or a Bayesian search. All
selections, then all confirmation predictions, precede any confirmation scoring.
The process scheduler measures fresh-worker RSS and enforces the live reserve.
"""

from __future__ import annotations

import copy
import re
import resource
import time
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_limits

from . import artifacts as store
from . import bayesian_search as search
from . import execution, experiment_matrix, runner
from .registry import default_registry

STAGES = ("prepare", "search", "predict", "score")


def task_settings(task: dict, role: str) -> list[dict]:
    """Return concrete settings with paired external seed repetitions."""
    return search.candidates(task["config"][role])


def validate_config(config: dict) -> None:
    """Check identities, role contracts, and common source/seed assignments within datasets."""
    if (
        set(config) != {"schema_version", "tasks", "deferred", "execution"}
        or config["schema_version"] != "shadow-zoo-cross-evaluation-v1"
        or not isinstance(config["tasks"], list)
        or not config["tasks"]
        or not isinstance(config["deferred"], list)
    ):
        raise ValueError("Unknown cross-evaluation fields/version or empty task roster")
    execution.validate(config["execution"])
    if config["execution"].get("isolation", "none") != "none":
        raise ValueError(
            "The cross-evaluation controller is a trusted worker, without OS isolation"
        )
    identities, conditions, assignments = set(), set(), {}
    registry = default_registry()
    for task in config["tasks"]:
        if (
            set(task) != {"id", "dataset", "release", "method", "mode", "config"}
            or any(
                not isinstance(task[k], str) or not task[k]
                for k in ("id", "dataset", "release", "method")
            )
            or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", task["id"])
            or task["mode"] not in {"bayesian", "fixed"}
        ):
            raise ValueError(
                "Declare a safe unique task ID, condition identities and evaluation mode"
            )
        condition = (task["dataset"], task["release"], task["method"])
        if task["id"] in identities or condition in conditions:
            raise ValueError("Duplicate task ID or dataset/release/method condition")
        identities.add(task["id"])
        conditions.add(condition)
        spec = task["config"]
        if task["mode"] == "bayesian":
            search.validate_config(spec)
            if any(a["path"][0] != "attack" for a in spec["development"]["parameters"]):
                raise ValueError("Cross-evaluation currently tunes attack parameters")
        elif (
            set(spec) != {"schema_version", "development", "confirmation", "objective"}
            or spec["schema_version"] != "shadow-zoo-fixed-evaluation-v1"
            or any(spec[r]["parameters"] for r in ("development", "confirmation"))
        ):
            raise ValueError(
                "Fixed tasks require empty parameter axes and explicit evaluation roles"
            )
        base = spec["development"]["base"]
        other = spec["confirmation"]["base"]
        if {k: v for k, v in base.items() if k != "dataset"} != {
            k: v for k, v in other.items() if k != "dataset"
        }:
            raise ValueError("Only dataset and external seed roles may change before confirmation")
        objective = spec["objective"]
        if (
            set(objective) != {"family", "method", "metric", "direction"}
            or objective["metric"] != "mean_auc"
            or objective["direction"] != "maximize"
            or base["task"] != "release_mia_row"
            or base["generator"]["adapter"] != "configured_processing"
            or base["attack"]["adapter"] != "configured_mia"
            or base["generator"]["outputs"] != [objective["family"]]
            or base["attack"]["outputs"] != [objective["method"]]
            or base["generator"]["params"]["methods"][0]["method"] != task["release"]
            or base["attack"]["params"]["methods"][0]["method"] != task["method"]
        ):
            raise ValueError("Tasks declare one audited row-MIA condition and a mean-AUC objective")
        for role in ("development", "confirmation"):
            matrix = spec[role]
            for cell in experiment_matrix.expand(matrix):
                runner.validate_config(cell["config"], registry)
                if cell["config"].get("execution", {}).get("backend", "serial") != "serial":
                    raise ValueError("Nested process workers are not supported")
            ds = matrix["base"]["dataset"]
            if ds["adapter"] not in {"csv", "synthetic"}:
                raise ValueError(
                    "Pilot cross-evaluation supports explicit csv/synthetic source contracts"
                )
            fixed = {
                k: v
                for k, v in matrix["base"].items()
                if k not in {"generator", "attack", "baseline"}
            }
            binding = {
                "base": fixed,
                "partition_seeds": matrix["partition_seeds"],
                "processing_seeds": matrix["processing_seeds"],
            }
            key = (task["dataset"], role)
            if key in assignments and assignments[key] != binding:
                raise ValueError(
                    "A dataset's tasks must share source, split, seed and scoring contracts"
                )
            assignments[key] = binding
    for deferred in config["deferred"]:
        if (
            set(deferred) != {"id", "reason", "next_execution_condition"}
            or any(not isinstance(v, str) or not v for v in deferred.values())
            or deferred["id"] in identities
        ):
            raise ValueError(
                "Deferred entries retain unique identity, reason and next execution condition"
            )
        identities.add(deferred["id"])


def cell_root(root: Path, task: dict, role: str, cell: dict) -> Path:
    directory = root / role
    return (
        directory / cell["sha256"]
        if task["mode"] == "bayesian"
        else (directory / "cells" / cell["sha256"])
    )


def _alignment(root: Path, task: dict) -> dict:
    records, source_ids = {}, {}
    for role in ("development", "confirmation"):
        source_ids[role] = set()
        for setting in task_settings(task, role):
            for cell in setting["cells"]:
                directory = cell_root(root, task, role, cell)
                plan = store.verified_json(
                    directory, store.read_json(directory / "plan.anchor.json")
                )
                value = [
                    {k: e[k] for k in ("id", "seed", "source_ids", "query_ids")}
                    for e in plan["episodes"]
                ]
                key = f"{role}/{cell['partition_seed']}/{cell['processing_seed']}"
                digest = store.fingerprint(value)
                if key in records and records[key] != digest:
                    raise ValueError("Parameter settings changed source/query assignments")
                records[key] = digest
                source_ids[role].update(i for e in plan["episodes"] for i in e["source_ids"])
    if source_ids["development"] & source_ids["confirmation"]:
        raise ValueError("Development and confirmation source records overlap")
    return records


def _selection(root: Path, task: dict) -> dict:
    return runner._read_seal(root, "selection.json")


def _confirmation_refs(root: Path, task: dict) -> tuple[list[dict], dict]:
    selection = _selection(root, task)
    settings = task_settings(task, "confirmation")
    refs, releases = [], {}
    for index in selection["confirmation_candidates"]:
        for cell in settings[index]["cells"]:
            directory = cell_root(root, task, "confirmation", cell)
            runner.run(cell["config"], directory, until="predict")
            refs.append(store.reference(directory / "predict-seal.json", root))
            generated = runner._read_seal(directory, "generate-seal.json")
            key = f"{cell['partition_seed']}/{cell['processing_seed']}"
            hashes = {r["episode"]: r["release"]["sha256"] for r in generated["records"]}
            if key in releases and releases[key] != hashes:
                raise ValueError("Attack settings changed the generated release")
            releases[key] = hashes
    return refs, releases


def _summary(root: Path, task: dict) -> dict:
    selection = _selection(root, task)
    rows = {}
    for label, index in (
        ("baseline", selection["baseline_candidate"]),
        ("selected", selection["selected_candidate"]),
    ):
        metrics, reports = [], []
        setting = task_settings(task, "confirmation")[index]
        for cell in setting["cells"]:
            directory = cell_root(root, task, "confirmation", cell)
            report = runner._read_seal(directory, "report.json")
            store.verify(
                directory,
                [report[k] for k in ("plan", "prediction_seal", "calibration_seal", "metrics")],
            )
            metrics.append(report["summaries"][0])
            reports.append(store.reference(directory / "report.json", root))
        rows[label] = {
            "parameters": setting["values"],
            "reports": reports,
            **{
                k: float(np.mean([m[k] for m in metrics]))
                for k in ("mean_auc", "mean_tpr", "mean_fpr")
            },
        }
    return {
        "id": task["id"],
        "dataset": task["dataset"],
        "release": task["release"],
        "method": task["method"],
        "mode": task["mode"],
        **rows,
        "auc_delta": rows["selected"]["mean_auc"] - rows["baseline"]["mean_auc"],
        "target_fpr": task["config"]["confirmation"]["base"]["target_fpr"],
    }


def run_task(task: dict, root: Path, stage: str) -> dict:
    """Trusted fresh-worker entry point; nested experiments always execute serially."""
    spec = task["config"]
    if task["mode"] == "bayesian":
        if stage in {"prepare", "search", "score"}:
            search.run(
                spec,
                root,
                until={"prepare": "prepare", "search": "selection", "score": "confirm"}[stage],
            )
    else:
        for role in ("development", "confirmation"):
            experiment_matrix.run(spec[role], root / role, until="prepare")
        if stage == "search":
            experiment_matrix.run(spec["development"], root / "development")
            runner._seal(
                root,
                "selection.json",
                {
                    "baseline_candidate": 0,
                    "selected_candidate": 0,
                    "confirmation_candidates": [0],
                    "selection_uses_confirmation": False,
                    "mode": "fixed",
                },
            )
        elif stage == "score":
            experiment_matrix.run(spec["confirmation"], root / "confirmation")
    if stage == "prepare":
        return {
            "id": task["id"],
            "artifact_root": f"tasks/{task['id']}",
            "alignment": _alignment(root, task),
        }
    if stage == "search":
        return {"id": task["id"], "selection": store.reference(root / "selection.json", root)}
    if stage == "predict":
        refs, releases = _confirmation_refs(root, task)
        return {"id": task["id"], "predictions": refs, "release_hashes": releases}
    return _summary(root, task)


def _dispatch(config: dict, root: Path, stage: str) -> list[dict]:
    tasks = config["tasks"]
    results = {}

    def publish(job, output):
        value = output["value"]
        runner._seal(root, f"stages/{stage}/{tasks[job['index']]['id']}.json", value)
        results[job["index"]] = value

    jobs = [
        {"index": i, "key": {"stage": stage, "task": t["id"]}, "weight": len(store.json_bytes(t))}
        for i, t in enumerate(tasks)
    ]
    if config["execution"]["backend"] == "process":

        def payload(job):
            task = tasks[job["index"]]
            return {
                "operation": "cross_evaluation",
                "stage": stage,
                "task": task,
                "root": str(root / "tasks" / task["id"]),
                "adapter": {
                    "file": str(Path(__file__).resolve()),
                    "module": __name__,
                    "qualname": "run_task",
                },
            }

        execution.process_tasks(jobs, root, config["execution"], payload, publish)
    else:
        for job in jobs:
            task = tasks[job["index"]]
            publish(job, {"value": run_task(task, root / "tasks" / task["id"], stage)})
    return [results[i] for i in range(len(tasks))]


def run(config: dict, output: Path, *, until: str = "score", anchor: str | None = None) -> dict:
    """Run all preparation, all selection, all prediction, then confirmation scoring."""
    config = copy.deepcopy(config)
    validate_config(config)
    if until not in STAGES:
        raise ValueError("Unknown cross-evaluation stage")
    root = Path(output).resolve()
    root.parent.mkdir(parents=True, exist_ok=True)
    runner.admission(root)
    started = time.perf_counter()
    with execution.exclusive_run(root), threadpool_limits(limits=1):
        package = Path(__file__).parent
        inputs = {}
        for task in config["tasks"]:
            for role in ("development", "confirmation"):
                ds = task["config"][role]["base"]["dataset"]
                if ds["adapter"] == "csv":
                    for k in ("train", "test"):
                        p = Path(ds["params"][k]).resolve()
                        inputs[str(p)] = store.reference(p, p.parent)
        lock = root / "campaign.lock.json"
        if anchor is not None and (
            not lock.exists() or store.reference(lock, root)["sha256"] != anchor
        ):
            raise ValueError("Caller campaign anchor differs")
        store.publish_json(
            lock,
            {
                "config": config,
                "inputs": inputs,
                "sources": [store.reference(p, package) for p in sorted(package.rglob("*.py"))],
                "environment": runner.environment(),
                "threads_per_worker": 1,
            },
        )
        digest = store.reference(lock, root)["sha256"]
        prepared = _dispatch(config, root, "prepare")
        seen = {}
        for task, value in zip(config["tasks"], prepared, strict=True):
            ds = task["dataset"]
            if ds in seen and seen[ds] != value["alignment"]:
                raise ValueError("Methods/releases did not use paired source/query assignments")
            seen[ds] = value["alignment"]
        runner._seal(root, "prepared.json", {"campaign_sha256": digest, "tasks": prepared})
        if until == "prepare":
            return {"stage": until, "campaign_sha256": digest}
        selected = _dispatch(config, root, "search")
        runner._seal(root, "selections.json", {"campaign_sha256": digest, "tasks": selected})
        if until == "search":
            return {"stage": until, "campaign_sha256": digest}
        predictions = _dispatch(config, root, "predict")
        seen = {}
        for task, value in zip(config["tasks"], predictions, strict=True):
            key = (task["dataset"], task["release"])
            if key in seen and seen[key] != value["release_hashes"]:
                raise ValueError("Methods did not receive identical confirmation releases")
            seen[key] = value["release_hashes"]
        runner._seal(
            root,
            "confirmation-predictions.json",
            {"selections": store.reference(root / "selections.json", root), "tasks": predictions},
        )
        if until == "predict":
            return {"stage": until, "campaign_sha256": digest}
        rows = _dispatch(config, root, "score")
        # Report every condition. Dataset macro means do not pool record denominators.
        macro = []
        for release, method in sorted({(r["release"], r["method"]) for r in rows}):
            values = [r for r in rows if (r["release"], r["method"]) == (release, method)]
            macro.append(
                {
                    "release": release,
                    "method": method,
                    "datasets": len(values),
                    **{
                        key + "_auc": float(np.mean([r[key]["mean_auc"] for r in values]))
                        for key in ("baseline", "selected")
                    },
                }
            )
        report = {
            "stage": until,
            "campaign_sha256": digest,
            "rows": rows,
            "macro": macro,
            "deferred": config["deferred"],
            "confirmation_predictions": store.reference(
                root / "confirmation-predictions.json", root
            ),
            "selection_uses_confirmation": False,
            "dataset_transfer_evaluated": False,
            "independent_populations_established": False,
            "official_score": False,
        }
        runner._seal(root, "report.json", report)
    store.publish_json(
        root / "invocations" / f"{time.time_ns()}.json",
        {
            "wall_seconds": time.perf_counter() - started,
            "controller_peak_rss_mib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024,
            "campaign_sha256": digest,
        },
    )
    return store.read_json(root / "report.json")
