"""Reassign synthetic prefectures with balanced conditional matching.

Only the caller's member and parent release are used. Each assignment retains
the exact prefecture multiset while reducing linkage to the nearest member's
prefecture in visible clinical space."""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.optimize import linear_sum_assignment
from sklearn.neighbors import NearestNeighbors

from shadow_zoo.methods.common.tabular import COLUMNS, validate_visible
from shadow_zoo.methods.generators.copula.lifecycle import _inputs
from shadow_zoo.methods.generators.forest.submission import NUMERIC, detected_rare


def method_specs() -> dict[str, dict]:
    return {
        "golden_prefecture_assignment_b00_p10": {
            "kind": "prefecture_assignment",
            "age_band": 0,
            "fraction": 0.10,
        },
        "golden_prefecture_assignment_b00_p30": {
            "kind": "prefecture_assignment",
            "age_band": 0,
            "fraction": 0.30,
        },
        "golden_prefecture_assignment_b10_p10": {
            "kind": "prefecture_assignment",
            "age_band": 10,
            "fraction": 0.10,
        },
        "golden_prefecture_assignment_b10_p30": {
            "kind": "prefecture_assignment",
            "age_band": 10,
            "fraction": 0.30,
        },
    }


def _clinical(data: pd.DataFrame, center: np.ndarray, scale: np.ndarray) -> np.ndarray:
    columns = (*NUMERIC, "time")
    return (data.loc[:, columns].to_numpy(float) - center) / scale


def transform(release: pd.DataFrame, inputs: dict, recipe: dict) -> tuple[pd.DataFrame, dict]:
    """Assign the selected prefecture multiset within outcome/category strata."""
    member, _, _, _, schema = _inputs(inputs)
    validate_visible(release, COLUMNS)
    if len(release) != len(member):
        raise ValueError("Release/member row count mismatch")
    if recipe.get("kind") != "prefecture_assignment":
        raise ValueError("Unknown prefecture assignment mechanism")
    age_band, fraction, seed = (
        int(recipe["age_band"]),
        float(recipe["fraction"]),
        int(recipe["seed"]),
    )
    if age_band not in {0, 10} or not np.isfinite(fraction) or not 0 < fraction <= 1:
        raise ValueError("Invalid prefecture assignment configuration")
    if not 0 <= seed < 2**32:
        raise ValueError("seed must be uint32")
    original = release.loc[:, COLUMNS].reset_index(drop=True)
    rare = detected_rare(original, schema["rare_detector"])
    columns = (*NUMERIC, "time")
    reference = member.loc[:, columns]
    center = reference.median().to_numpy(float)
    scale = np.maximum((reference.quantile(0.75) - reference.quantile(0.25)).to_numpy(float), 1e-6)
    member_vector = _clinical(member, center, scale)
    release_vector = _clinical(original, center, scale)
    distance, neighbor = (
        NearestNeighbors(n_neighbors=1).fit(member_vector).kneighbors(release_vector)
    )
    nearest_prefecture = member.prefecture.to_numpy()[neighbor[:, 0]]
    original_prefecture = original.prefecture.to_numpy()
    result_prefecture = original_prefecture.copy()
    keys = original.loc[:, ["onset", "death", "sex", "smoking"]].copy()
    keys["rare"] = rare
    keys["age_band"] = 0 if age_band == 0 else original.age.to_numpy() // age_band
    rng = np.random.default_rng(seed)
    selected_count = 0
    for key, positions in keys.groupby(list(keys), sort=True).indices.items():
        if key[4] or len(positions) < 2:
            continue
        count = min(len(positions), max(2, round(fraction * len(positions))))
        pool = positions[
            np.argsort(distance[positions, 0], kind="stable")[
                : min(
                    len(positions),
                    2 * count,
                )
            ]
        ]
        selected = rng.choice(pool, count, replace=False)
        values = original_prefecture[selected]
        cost = 10.0 * (values[None, :] == nearest_prefecture[selected, None])
        cost += 1.0 * (values[None, :] == original_prefecture[selected, None])
        local_distance = release_vector[selected]
        cost += 0.01 * np.linalg.norm(
            local_distance[:, None, :] - local_distance[None, :, :],
            axis=2,
        )
        cost += 0.01 * rng.gumbel(size=cost.shape)
        recipients, donors = linear_sum_assignment(cost)
        result_prefecture[selected[recipients]] = values[donors]
        selected_count += count
    out = original.copy()
    out["prefecture"] = result_prefecture
    validate_visible(out, COLUMNS)
    if not np.array_equal(detected_rare(out, schema["rare_detector"]), rare):
        raise ValueError("Detected rare state changed during prefecture assignment")
    return out, {
        "kind": recipe["kind"],
        "age_band": age_band,
        "fraction": fraction,
        "seed": seed,
        "selected_rows": selected_count,
        "changed_prefecture_rows": int(np.count_nonzero(result_prefecture != original_prefecture)),
        "nearest_member_prefecture_matches_before": int(
            np.count_nonzero(original_prefecture == nearest_prefecture)
        ),
        "nearest_member_prefecture_matches_after": int(
            np.count_nonzero(result_prefecture == nearest_prefecture)
        ),
        "detected_rare": int(rare.sum()),
    }
