"""Interpolate nonrare profiles within outcome strata of a Golden or SC release.

This adapts mixup to synthetic-release postprocessing. It does not claim the
learning or privacy guarantees of mixup; the effect is measured empirically."""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.neighbors import NearestNeighbors

from shadow_zoo.methods.common.tabular import COLUMNS, validate_visible
from shadow_zoo.methods.generators.copula.lifecycle import _inputs
from shadow_zoo.methods.generators.forest.submission import NUMERIC, detected_rare


def method_specs() -> dict[str, dict]:
    return {
        "golden_nonrare_mixup_all_a02": {
            "kind": "nonrare_mixup",
            "neighbors": 12,
            "strength": 0.02,
            "columns": list(NUMERIC),
        },
        "golden_nonrare_mixup_agefixed_a10": {
            "kind": "nonrare_mixup",
            "neighbors": 12,
            "strength": 0.10,
            "columns": [column for column in NUMERIC if column != "age"],
        },
        "golden_nonrare_mixup_sparse_a30": {
            "kind": "nonrare_mixup",
            "neighbors": 12,
            "strength": 0.30,
            "columns": ["SBP", "TG", "HDL"],
        },
        "golden_nonrare_mixup_all_a15": {
            "kind": "nonrare_mixup",
            "neighbors": 12,
            "strength": 0.15,
            "columns": list(NUMERIC),
        },
    }


def transform(release: pd.DataFrame, inputs: dict, recipe: dict) -> tuple[pd.DataFrame, dict]:
    """Mix nearby nonrare numeric profiles while keeping rare rows intact."""
    member, _, _, _, schema = _inputs(inputs)
    validate_visible(release, COLUMNS)
    if len(release) != len(member):
        raise ValueError("Release/member row count mismatch")
    if recipe.get("kind") != "nonrare_mixup":
        raise ValueError("Unknown nonrare mixup mechanism")
    neighbors = int(recipe["neighbors"])
    strength = float(recipe["strength"])
    seed = int(recipe["seed"])
    if neighbors < 2 or not np.isfinite(strength) or not 0 < strength < 1:
        raise ValueError("Invalid mixup configuration")
    if not 0 <= seed < 2**32:
        raise ValueError("seed must be uint32")
    columns = tuple(recipe.get("columns", NUMERIC))
    if not columns or len(columns) != len(set(columns)) or not set(columns) <= set(NUMERIC):
        raise ValueError("Invalid mixup column set")
    active = [list(NUMERIC).index(column) for column in columns]
    rng = np.random.default_rng(seed)
    original = release.loc[:, COLUMNS].reset_index(drop=True)
    rare = detected_rare(original, schema["rare_detector"])
    source = original.loc[:, NUMERIC].to_numpy(float)
    reference = member.loc[:, NUMERIC].to_numpy(float)
    center = np.median(reference, axis=0)
    spread = np.maximum(np.subtract(*np.percentile(reference, [75, 25], axis=0)), 1e-6)
    scaled = (source - center) / spread
    time = original.time.to_numpy(float)
    time_scale = max(float(np.subtract(*np.percentile(time, [75, 25]))), 1e-6)
    changed = source.copy()
    selected = np.zeros(len(original), dtype=bool)
    group_keys = original.loc[:, ["onset", "death", "sex", "smoking"]].copy()
    group_keys["rare"] = rare.astype(int)
    for key, positions in group_keys.groupby(list(group_keys), sort=True).indices.items():
        if key[-1] or len(positions) < 3:
            continue
        vector = np.column_stack((scaled[positions], 0.25 * time[positions] / time_scale))
        count = min(neighbors, len(positions) - 1)
        near = NearestNeighbors(n_neighbors=count + 1).fit(vector).kneighbors(vector)[1]
        # Draw across the outer half of a local neighborhood to create a
        # measurable displacement without crossing outcome/category strata.
        lower = max(1, count // 2)
        rank = rng.integers(lower, count + 1, size=len(positions))
        donor = positions[near[np.arange(len(positions)), rank]]
        blended = (1 - strength) * source[positions] + strength * source[donor]
        changed[np.ix_(positions, active)] = blended[:, active]
        selected[positions] = True
    out = original.copy()
    for index, column in enumerate(NUMERIC):
        if column in columns:
            out[column] = changed[:, index]
    if "age" in columns:
        out["age"] = out.age.round().clip(*schema["age_range"]).astype(int)
    proposed_rare = detected_rare(out, schema["rare_detector"])
    reverted = selected & proposed_rare
    if reverted.any():
        for column in columns:
            out.loc[reverted, column] = original.loc[reverted, column].to_numpy()
    result_rare = detected_rare(out, schema["rare_detector"])
    if not np.array_equal(result_rare, rare):
        raise ValueError("Detected rare state changed during nonrare mixup")
    out = out.loc[:, COLUMNS]
    validate_visible(out, COLUMNS)
    return out, {
        "kind": recipe["kind"],
        "neighbors": neighbors,
        "strength": strength,
        "seed": seed,
        "columns": list(columns),
        "source_detected_rare": int(rare.sum()),
        "proposed_rows": int(selected.sum()),
        "reverted_boundary_rows": int(reverted.sum()),
        "changed_numeric_cells": int(
            (out.loc[:, NUMERIC] != original.loc[:, NUMERIC]).to_numpy().sum()
        ),
    }
