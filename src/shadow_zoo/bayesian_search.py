"""Sequential GP/EI search over externally declared, individually audited settings.

Zoo evaluation folds used by this search are development information. Confirmation
uses disjoint source records and starts only after the selection has been sealed.
This trusted in-process controller is not an isolation boundary for coding agents.
"""

from __future__ import annotations

import copy
from pathlib import Path

import numpy as np
from scipy.stats import norm
from sklearn.gaussian_process import GaussianProcessRegressor
from sklearn.gaussian_process.kernels import ConstantKernel, Matern
from threadpoolctl import threadpool_limits

from . import artifacts as store
from . import execution, experiment_matrix, runner


def _number(value: object, *, positive: bool = True) -> bool:
    return (
        type(value) in (int, float)
        and np.isfinite(value)
        and (value > 0 if positive else value >= 0)
    )


def candidates(matrix: dict) -> list[dict]:
    """Group paired seed repetitions without counting them as new settings."""
    grouped = {}
    for cell in experiment_matrix.expand(matrix):
        key = store.fingerprint(cell["parameter_values"])
        grouped.setdefault(key, {"values": cell["parameter_values"], "cells": []})
        grouped[key]["cells"].append(cell)
    return list(grouped.values())


def validate_config(config: dict) -> tuple[list[dict], list[dict], np.ndarray]:
    """Validate the finite numeric proposal pool and the separate confirmation contract."""
    if (
        set(config) != {"schema_version", "development", "confirmation", "optimizer", "objective"}
        or config["schema_version"] != "shadow-zoo-bayesian-search-v1"
    ):
        raise ValueError("Unknown Bayesian search fields/version")
    dev, confirmation = config["development"], config["confirmation"]
    if dev["parameters"] != confirmation["parameters"] or not dev["parameters"]:
        raise ValueError("Development and confirmation need identical nonempty parameter axes")
    if (
        {k: v for k, v in dev["base"].items() if k != "dataset"}
        != {k: v for k, v in confirmation["base"].items() if k != "dataset"}
    ):
        raise ValueError("Only datasets and external seeds may differ between evaluation roles")
    base = dev["base"]
    if (
        base["task"] != "release_mia_row"
        or base["generator"]["adapter"] != "configured_processing"
        or base["attack"]["adapter"] != "configured_mia"
        or base.get("execution", {}).get("backend", "serial") != "serial"
    ):
        raise ValueError("Pilot search requires audited configured row MIA with serial execution")
    objective, opt = config["objective"], config["optimizer"]
    if (
        set(objective) != {"family", "method", "metric", "direction"}
        or objective["family"] not in base["generator"]["outputs"]
        or objective["method"] not in base["attack"]["outputs"]
        or objective["metric"] not in {"mean_auc", "mean_tpr", "mean_fpr"}
        or objective["direction"] not in {"maximize", "minimize"}
    ):
        raise ValueError("Declare one supported family/method/metric and optimization direction")
    dimensions = len(dev["parameters"])
    if (
        set(opt) != {"initial_indices", "trial_count", "transforms", "length_scale",
                    "signal_variance", "noise_floor", "improvement_margin"}
        or not isinstance(opt["transforms"], list)
        or len(opt["transforms"]) != dimensions
        or any(t not in {"linear", "log"} for t in opt["transforms"])
        or not isinstance(opt["length_scale"], list)
        or len(opt["length_scale"]) != dimensions
        or not all(_number(v) for v in opt["length_scale"])
        or not all(_number(opt[k]) for k in ("signal_variance", "noise_floor"))
        or not _number(opt["improvement_margin"], positive=False)
    ):
        raise ValueError("Declare numeric GP/EI parameters and one transform per axis")
    development, heldout = candidates(dev), candidates(confirmation)
    count, initial = len(development), opt["initial_indices"]
    if (
        type(opt["trial_count"]) is not int
        or not isinstance(initial, list)
        or len(initial) < 2
        or any(type(i) is not int or not 0 <= i < count for i in initial)
        or len(set(initial)) != len(initial)
        or not len(initial) < opt["trial_count"] <= count
    ):
        raise ValueError("Declare distinct initial indices and a budget including GP proposals")
    for axis in dev["parameters"]:
        if len(axis["values"]) < 2 or not all(
            type(v) in (int, float) and np.isfinite(v) for v in axis["values"]
        ):
            raise ValueError("Pilot parameter axes require at least two distinct numeric values")
    coordinates = np.array([c["values"] for c in development], dtype=float)
    for j, transform in enumerate(opt["transforms"]):
        if transform == "log":
            if np.any(coordinates[:, j] <= 0):
                raise ValueError("Log-transformed coordinates must be positive")
            coordinates[:, j] = np.log(coordinates[:, j])
    coordinates = (coordinates - coordinates.min(axis=0)) / np.ptp(coordinates, axis=0)
    if not np.isfinite(coordinates).all() or len(np.unique(coordinates, axis=0)) != count:
        raise ValueError("Parameter coordinates must be finite and distinct after transformation")
    return development, heldout, coordinates


def propose(coordinates: np.ndarray, observations: list[dict], optimizer: dict,
            direction: str) -> dict:
    """Fixed Matérn 5/2 GP and analytic EI; ties use the first declared pool index."""
    step = len(observations)
    if step < len(optimizer["initial_indices"]):
        return {"candidate": optimizer["initial_indices"][step], "strategy": "initial"}
    used = [o["candidate"] for o in observations]
    remaining = [i for i in range(len(coordinates)) if i not in used]
    if not remaining:
        raise ValueError("No unevaluated settings remain")
    sign = 1 if direction == "maximize" else -1
    y = sign * np.array([o["mean"] for o in observations])
    # Reused source records make repetition variance descriptive, not an iid SE.
    # The explicit floor is regularization; this pilot does not infer noise from repeats.
    kernel = ConstantKernel(optimizer["signal_variance"], constant_value_bounds="fixed") * Matern(
        length_scale=optimizer["length_scale"], length_scale_bounds="fixed", nu=2.5
    )
    model = GaussianProcessRegressor(
        kernel=kernel, alpha=optimizer["noise_floor"], optimizer=None, normalize_y=False
    ).fit(coordinates[used], y - y.mean())
    mean, std = model.predict(coordinates[remaining], return_std=True)
    mean += y.mean()
    delta = mean - y.max() - optimizer["improvement_margin"]
    z = np.divide(delta, std, out=np.zeros_like(delta), where=std > 0)
    ei = np.where(std > 0, delta * norm.cdf(z) + std * norm.pdf(z), np.maximum(delta, 0))
    if not np.isfinite(np.r_[mean, std, ei]).all():
        raise ValueError("Nonfinite GP posterior or acquisition value")
    return {
        "candidate": remaining[int(np.argmax(ei))],
        "strategy": "gp_expected_improvement",
        "posterior": [
            {"candidate": i, "oriented_mean": float(m), "std": float(s),
             "expected_improvement": float(e)}
            for i, m, s, e in zip(remaining, mean, std, ei, strict=True)
        ],
    }


def _cell_root(root: Path, role: str, cell: dict) -> Path:
    return root / role / cell["sha256"]


def _evaluate(root: Path, role: str, settings: list[dict], objective: dict) -> list[dict]:
    # Even the two final confirmation arms seal all predictions before either is scored.
    for setting in settings:
        for cell in setting["cells"]:
            runner.run(cell["config"], _cell_root(root, role, cell), until="predict")
    results = []
    for setting in settings:
        scores, reports = [], []
        for cell in setting["cells"]:
            directory = _cell_root(root, role, cell)
            report = runner.run(cell["config"], directory)["result"]
            summary = next(s for s in report["summaries"] if
                           s["family"] == objective["family"] and
                           s["method"] == objective["method"])
            score = summary[objective["metric"]]
            if not _number(score, positive=False):
                raise ValueError("Objective must be finite and nonnegative")
            scores.append(score)
            reports.append(store.reference(directory / "report.json", root))
        results.append({
            "values": setting["values"], "scores": scores, "mean": float(np.mean(scores)),
            "repetition_std": float(np.std(scores)), "reports": reports,
            "repetitions_are_independent_populations": False,
        })
    return results


def run(config: dict, output: Path, *, until: str = "confirm", trial_limit: int | None = None,
        anchor: str | None = None) -> dict:
    """Prepare reviewed settings, ask/evaluate/tell sequentially, then confirm selection."""
    config = copy.deepcopy(config)
    development, confirmation, coordinates = validate_config(config)
    if until not in {"prepare", "search", "selection", "confirm"}:
        raise ValueError("Unknown Bayesian search stage")
    budget = config["optimizer"]["trial_count"]
    if trial_limit is not None and (
        type(trial_limit) is not int or not 1 <= trial_limit <= budget or until != "search"
    ):
        raise ValueError("Partial trial limits require search stage and fit the declared budget")
    root = Path(output).resolve()
    root.parent.mkdir(parents=True, exist_ok=True)
    runner.admission(root)
    with execution.exclusive_run(root), threadpool_limits(limits=1):
        # A lock binds even candidates not selected. Source changes require a new run.
        package = Path(__file__).parent
        binding = {
            "config": config, "environment": runner.environment(),
            "sources": [store.reference(p, package) for p in sorted(package.rglob("*.py"))],
            "effective_workers": 1, "threads_per_worker": 1, "memory_reserve_gib": 8,
        }
        lock = root / "search.lock.json"
        if anchor is not None and (
            not lock.exists() or store.reference(lock, root)["sha256"] != anchor
        ):
            raise ValueError("Caller search anchor differs")
        store.publish_json(lock, binding)
        digest = store.reference(lock, root)["sha256"]
        source_ids, plans = {}, []
        # Static audit of every concrete setting precedes any generator execution.
        for role, settings in (("development", development), ("confirmation", confirmation)):
            source_ids[role] = set()
            for setting in settings:
                for cell in setting["cells"]:
                    directory = _cell_root(root, role, cell)
                    plan = runner.run(cell["config"], directory, until="prepare")["result"]
                    source_ids[role].update(i for e in plan["episodes"] for i in e["source_ids"])
                    plans.append(store.reference(directory / "plan.lock.json", root))
        if source_ids["development"] & source_ids["confirmation"]:
            raise ValueError("Development and confirmation source records overlap")
        runner._seal(root, "prepared.json", {"search_sha256": digest, "plans": plans})
        if until == "prepare":
            return {"stage": until, "search_sha256": digest}
        observations, previous = [], store.reference(root / "prepared.json", root)
        for step in range(trial_limit or budget):
            proposal = propose(coordinates, observations, config["optimizer"],
                               config["objective"]["direction"])
            name = f"trials/{step:04d}"
            runner._seal(root, name + "-proposal.json", {
                "search_sha256": digest, "previous": previous, **proposal,
            })
            index = proposal["candidate"]
            measured = _evaluate(root, "development", [development[index]], config["objective"])[0]
            observation = {"candidate": index, **measured}
            previous = runner._seal(root, name + "-observation.json", {
                "proposal": store.reference(root / (name + "-proposal.json"), root), **observation,
            })
            observations.append(observation)
        result = {"stage": "search", "search_sha256": digest, "trials": observations}
        runner._seal(root, f"search-{len(observations):04d}.json", result)
        if until == "search":
            return result
        sign = 1 if config["objective"]["direction"] == "maximize" else -1
        winner = max(observations, key=lambda o: sign * o["mean"])
        baseline = config["optimizer"]["initial_indices"][0]
        indices = list(dict.fromkeys([baseline, winner["candidate"]]))
        runner._seal(root, "selection.json", {
            "search": store.reference(root / f"search-{budget:04d}.json", root),
            "selected_candidate": winner["candidate"], "baseline_candidate": baseline,
            "confirmation_candidates": indices, "selection_uses_confirmation": False,
        })
        if until == "selection":
            return {"stage": until, "search_sha256": digest,
                    "selection": store.reference(root / "selection.json", root)}
        measurements = _evaluate(root, "confirmation", [confirmation[i] for i in indices],
                                 config["objective"])
        paired = dict(zip(indices, measurements, strict=True))
        selected, reference = paired[winner["candidate"]], paired[baseline]
        result = {
            **result, "stage": "confirm", "selected_candidate": winner["candidate"],
            "baseline_candidate": baseline, "confirmation": paired,
            "confirmation_selected_minus_baseline": float(selected["mean"] - reference["mean"]),
            "confirmation_paired_differences": [
                a - b for a, b in zip(selected["scores"], reference["scores"], strict=True)
            ],
            "selection": store.reference(root / "selection.json", root),
            "evaluated_settings": len(observations), "declared_settings": len(development),
            "scope": "finite_reviewed_pool_fixed_gp_ei_synthetic_or_declared_corpus",
            "official_score": False, "formal_privacy_guarantee": None,
            "agent_code_improvement_implemented": False,
        }
        runner._seal(root, "report.json", result)
        return store.read_json(root / "report.json")
