"""Expand caller-defined parameter/seed axes into immutable, staged Zoo runs."""

from __future__ import annotations

import copy
import itertools
from pathlib import Path

from . import artifacts as store
from . import runner

VALIDATION_CONTRACT = "checked_parameter_paths_v2"


def _seeds(values: object) -> list[int]:
    if not isinstance(values, list) or not values:
        raise ValueError("Declare unique uint32 seeds as a separate external axis")
    if any(type(v) is not int or not 0 <= v < 2**32 for v in values):
        raise ValueError("Declare unique uint32 seeds as a separate external axis")
    if len(set(values)) != len(values):
        raise ValueError("Declare unique uint32 seeds as a separate external axis")
    return values


def _assign(config: dict, path: list, value: object) -> None:
    if not isinstance(path, list) or not path:
        raise ValueError(f"Invalid explicit parameter axis path: {path!r}")
    target = config
    for index, part in enumerate(path):
        if isinstance(target, dict):
            valid = type(part) is str and part in target
        elif isinstance(target, list):
            valid = type(part) is int and 0 <= part < len(target)
        else:
            valid = False
        if not valid:
            raise ValueError(f"Invalid explicit parameter axis path: {path!r}")
        if index == len(path) - 1:
            target[part] = copy.deepcopy(value)
        else:
            target = target[part]


def expand(config: dict) -> list[dict]:
    """No default grids, seed generation, registration mutation or stochastic expansion."""
    if (
        set(config)
        != {"schema_version", "base", "parameters", "partition_seeds", "processing_seeds"}
        or config["schema_version"] != "shadow-zoo-matrix-v1"
    ):
        raise ValueError("Unknown experiment matrix fields/version")
    base = config["base"]
    if (
        not isinstance(base, dict)
        or {"partition_seed", "processing_seed"} & set(base)
        or not isinstance(config["parameters"], list)
    ):
        raise ValueError("Base excludes seeds; parameter axes must be an explicit list")
    split_seeds, generation_seeds = (
        _seeds(config["partition_seeds"]),
        _seeds(config["processing_seeds"]),
    )
    paths, values = [], []
    for axis in config["parameters"]:
        if not isinstance(axis, dict) or set(axis) != {"path", "values"}:
            raise ValueError("Parameter axis requires an exact path and explicit values")
        path = axis["path"]
        if (
            not isinstance(path, list)
            or len(path) < 6
            or path[:2] not in (["generator", "params"], ["attack", "params"])
            or path[2] != "methods"
            or type(path[3]) is not int
            or path[3] < 0
            or path[4] != "parameters"
            or any(type(k) not in (int, str) for k in path)
            or any(type(k) is int and k < 0 for k in path)
        ):
            raise ValueError(
                f"Axes must address method parameters; seeds have their own axes: {path!r}"
            )
        if any(path[: len(p)] == p or p[: len(path)] == path for p in paths):
            raise ValueError("Duplicate or overlapping parameter axis paths")
        candidates = axis["values"]
        if (
            not isinstance(candidates, list)
            or not candidates
            or len({store.fingerprint(v) for v in candidates}) != len(candidates)
        ):
            raise ValueError("Declare distinct explicit parameter values")
        # Verify every path before producing a partially expanded campaign.
        _assign(copy.deepcopy(base), path, candidates[0])
        paths.append(path)
        values.append(candidates)
    cells = []
    for combination in itertools.product(*values):
        for partition_seed, processing_seed in itertools.product(split_seeds, generation_seeds):
            cell = copy.deepcopy(base)
            for path, value in zip(paths, combination, strict=True):
                _assign(cell, path, value)
            cell.update(partition_seed=partition_seed, processing_seed=processing_seed)
            if processing_seed + sum(cell["fold_counts"].values()) - 1 >= 2**32:
                raise ValueError("Episode seeds would overflow uint32")
            digest = store.fingerprint(cell)
            cells.append(
                {
                    "config": cell,
                    "sha256": digest,
                    "parameter_values": list(combination),
                    "partition_seed": partition_seed,
                    "processing_seed": processing_seed,
                }
            )
    seen = {}
    for cell in cells:
        digest = cell["sha256"]
        if digest in seen:
            first = seen[digest]
            fields = ("parameter_values", "partition_seed", "processing_seed")
            raise ValueError(
                f"Parameter axes produce duplicate experiment configurations: sha256={digest}; "
                f"first={ {key: first[key] for key in fields}!r}; "
                f"second={ {key: cell[key] for key in fields}!r}"
            )
        seen[digest] = cell
    return cells


def run(config: dict, output: Path, *, until: str = "score", anchor: str | None = None) -> dict:
    """Review/prepare all cells before execution; seal all predictions before scoring."""
    if until not in runner.STAGES:
        raise ValueError("Unknown experiment matrix stage")
    root = Path(output).resolve()
    cells = expand(config)
    binding = {
        "config": copy.deepcopy(config),
        "cells": cells,
        "driver": store.reference(Path(__file__), Path(__file__).parent),
        "effective_outer_workers": 1,
        "seed_policy": "runner_seed_plus_episode_index",
        "validation_contract": VALIDATION_CONTRACT,
        "method_count_is_not_cell_count": True,
    }
    lock = root / "matrix.lock.json"
    if anchor is not None and (
        not lock.exists() or store.reference(lock, root)["sha256"] != anchor
    ):
        raise ValueError("Matrix anchor differs")
    store.publish_json(lock, binding)
    digest = store.reference(lock, root)["sha256"]
    for cell in cells:
        runner.run(cell["config"], root / "cells" / cell["sha256"], until="prepare")
    first_stage = "predict" if until in {"calibrate", "score"} else until
    runs = []
    for cell in cells:
        result = runner.run(cell["config"], root / "cells" / cell["sha256"], until=first_stage)
        runs.append({"config_sha256": cell["sha256"], "plan_sha256": result["plan_sha256"]})
    if until in {"calibrate", "score"}:
        store.publish_json(
            root / "predictions.json",
            {
                "matrix_sha256": digest,
                "records": [
                    store.reference(root / "cells" / c["sha256"] / "predict-seal.json", root)
                    for c in cells
                ],
            },
        )
        for cell in cells:
            runner.run(cell["config"], root / "cells" / cell["sha256"], until=until)
    receipt = {"stage": until, "matrix_sha256": digest, "runs": runs}
    store.publish_json(root / f"{until}-receipt.json", receipt)
    return receipt
