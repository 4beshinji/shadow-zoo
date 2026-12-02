"""Explicit comparison schema facade; sealed stages live in search_execution.

The five-point fixture is a Zoo protocol oracle, not method performance evidence.
The existing bayesian-search-v1/cross-evaluation-v1 APIs are not converted.
"""

from __future__ import annotations

import copy
import re
from pathlib import Path

import numpy as np

from . import artifacts as store
from . import bayesian_search
from .methods.search.policies import KINDS

VERSION = "shadow-zoo-comparative-search-v1"
_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]*\Z")


def _id(value: object) -> bool:
    return isinstance(value, str) and bool(_ID.fullmatch(value))


def validate_config(config: dict) -> tuple[list[dict], list[dict], np.ndarray]:
    """Validate one unique-setting disclosure variant; no inferred defaults/grid."""
    if (
        type(config) is not dict
        or set(config) != {"schema_version", "development", "confirmation", "optimizer",
                          "objective", "comparison", "protocol"}
        or config["schema_version"] != VERSION
    ):
        raise ValueError("Unknown comparative search fields/version")
    dev, con = config["development"], config["confirmation"]
    if dev["parameters"] != con["parameters"] or not dev["parameters"]:
        raise ValueError("Roles require identical nonempty candidate axes")
    if {k: v for k, v in dev["base"].items() if k != "dataset"} != {
        k: v for k, v in con["base"].items() if k != "dataset"
    }:
        raise ValueError("Only datasets/external seeds may differ between roles")
    base, obj = dev["base"], config["objective"]
    opt, comp = config["optimizer"], config["comparison"]
    if (
        base["task"] != "release_mia_row"
        or base["generator"]["adapter"] != "configured_processing"
        or base["attack"]["adapter"] != "configured_mia"
        or base.get("execution", {}).get("backend", "serial") != "serial"
        or set(obj) != {"family", "method", "metric", "direction"}
        or obj["family"] not in base["generator"]["outputs"]
        or obj["method"] not in base["attack"]["outputs"]
        or obj["metric"] not in {"mean_auc", "mean_tpr", "mean_fpr"}
        or obj["direction"] not in {"maximize", "minimize"}
    ):
        raise ValueError("Declare supported audited serial row-MIA objective")
    dimensions = len(dev["parameters"])
    if (
        set(opt) != {"transforms", "length_scale", "signal_variance", "noise_floor",
                     "improvement_margin"}
        or not isinstance(opt["transforms"], list) or len(opt["transforms"]) != dimensions
        or any(t not in {"linear", "log"} for t in opt["transforms"])
        or not isinstance(opt["length_scale"], list) or len(opt["length_scale"]) != dimensions
        or not all(bayesian_search._number(v) for v in opt["length_scale"])
        or not all(bayesian_search._number(opt[k]) for k in ("signal_variance", "noise_floor"))
        or not bayesian_search._number(opt["improvement_margin"], positive=False)
    ):
        raise ValueError("Explicit fixed GP/EI and coordinate parameters required")
    development, confirmation = bayesian_search.candidates(dev), bayesian_search.candidates(con)
    n = len(development)
    if set(comp) != {"candidate_ids", "initial_ids", "budgets", "policies", "seed_block_id",
                      "budget_mode", "ties"}:
        raise ValueError("Unknown comparison contract fields")
    ids, initial, budgets, specs = (comp[k] for k in (
        "candidate_ids", "initial_ids", "budgets", "policies"
    ))
    if (
        not isinstance(ids, list) or len(ids) != n or len(confirmation) != n
        or any(not _id(x) for x in ids) or len(set(ids)) != n
        or not isinstance(initial, list) or len(initial) < 2 or len(set(initial)) != len(initial)
        or any(x not in ids for x in initial)
        or not isinstance(budgets, list) or not budgets
        or any(type(q) is not int or not len(initial) <= q <= n for q in budgets)
        or budgets != sorted(set(budgets))
        or not _id(comp["seed_block_id"]) or comp["budget_mode"] != "unique_setting"
        or comp["ties"] != "declaration_order"
        or not isinstance(specs, list) or not specs
    ):
        raise ValueError("Declare unique IDs, shared initial keys, explicit q and ties")
    policy_ids = []
    for spec in specs:
        if (
            type(spec) is not dict or set(spec) != {"id", "kind", "rng"}
            or not _id(spec["id"]) or spec["id"] in policy_ids or spec["kind"] not in KINDS
        ):
            raise ValueError("Unknown/duplicate policy")
        policy_ids.append(spec["id"])
        rng = spec["rng"]
        if spec["kind"] == "random_without_replacement":
            if (
                type(rng) is not dict or set(rng) != {"bit_generator", "seed"}
                or rng["bit_generator"] != "PCG64" or type(rng["seed"]) is not int
                or not 0 <= rng["seed"] < 2**64
            ):
                raise ValueError("Random policy requires explicit Generator/PCG64/uint64 seed")
        elif rng is not None:
            raise ValueError("Non-random policies do not consume an RNG")
    if any(p["kind"] == "full_enumeration" for p in specs) and not any(
        p["kind"] == "declared" for p in specs
    ):
        raise ValueError("Full enumeration reference needs its declared-order trace")
    if len([p for p in specs if p["kind"] == "declared"]) > 1:
        raise ValueError("One canonical declared-order trace per comparison")
    protocol = config["protocol"]
    if (
        type(protocol) is not dict
        or set(protocol) != {"question_id", "hypothesis", "practical_delta", "delta_unit",
                             "controls", "primary_contrast", "negative_interpretation",
                             "acknowledgement"}
        or not _id(protocol["question_id"])
        or not isinstance(protocol["hypothesis"], str) or not protocol["hypothesis"].strip()
        or not isinstance(protocol["acknowledgement"], str)
        or not protocol["acknowledgement"].strip()
        or not bayesian_search._number(protocol["practical_delta"], positive=False)
        or not isinstance(protocol["controls"], list) or not protocol["controls"]
        or any(c not in policy_ids for c in protocol["controls"])
        or len(set(protocol["controls"])) != len(protocol["controls"])
        or protocol["delta_unit"] != {
            "mean_auc": "AUROC_difference", "mean_tpr": "TPR_difference",
            "mean_fpr": "FPR_difference"
        }[obj["metric"]]
        or not isinstance(protocol["negative_interpretation"], str)
        or not protocol["negative_interpretation"].strip()
        or type(protocol["primary_contrast"]) is not dict
        or set(protocol["primary_contrast"]) != {"left", "right", "q"}
        or protocol["primary_contrast"]["left"] not in policy_ids
        or protocol["primary_contrast"]["right"] not in protocol["controls"]
        or protocol["primary_contrast"]["left"] == protocol["primary_contrast"]["right"]
        or type(protocol["primary_contrast"]["q"]) is not int
        or protocol["primary_contrast"]["q"] not in budgets
    ):
        raise ValueError("Pre-score hypothesis/controls/delta/governed acknowledgement required")
    for axis in dev["parameters"]:
        if len(axis["values"]) < 2 or any(
            type(v) not in (int, float) or not np.isfinite(v) for v in axis["values"]
        ):
            raise ValueError("Finite numeric axes with at least two distinct values required")
    coordinates = np.array([s["values"] for s in development], dtype=float)
    for j, transform in enumerate(opt["transforms"]):
        if transform == "log":
            if np.any(coordinates[:, j] <= 0):
                raise ValueError("Log coordinates must be positive")
            coordinates[:, j] = np.log(coordinates[:, j])
    width = np.ptp(coordinates, axis=0)
    if np.any(width == 0):
        raise ValueError("Coordinate axes need nonzero width")
    coordinates = (coordinates - coordinates.min(axis=0)) / width
    if not np.isfinite(coordinates).all() or len(np.unique(coordinates, axis=0)) != n:
        raise ValueError("Coordinates must be finite and distinct")
    store.json_bytes(config)
    return development, confirmation, coordinates


def run(config: dict, output: Path, *, until: str = "confirm", trial_limit: int | None = None,
        anchor: str | None = None) -> dict:
    """Opt-in facade; the original v1 controller is never invoked or migrated."""
    from .search_execution import run_comparison

    config = copy.deepcopy(config)
    development, confirmation, coordinates = validate_config(config)
    return run_comparison(config, output, development, confirmation, coordinates,
                          until=until, trial_limit=trial_limit, anchor=anchor)
