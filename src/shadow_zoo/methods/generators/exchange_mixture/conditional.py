"""Conditional block exchange for Golden and SC population releases.

Only caller-owned generation inputs enter this module. Numeric covariates move
as a block within detected-rare and outcome strata, preserving their multiset."""

from __future__ import annotations

import numpy as np
import pandas as pd

from shadow_zoo.methods.common.tabular import COLUMNS, validate_visible
from shadow_zoo.methods.generators.copula.lifecycle import _inputs
from shadow_zoo.methods.generators.forest.submission import NUMERIC, detected_rare


def method_specs() -> dict[str, dict]:
    return {
        "golden_conditional_exchange_k04": {"kind": "conditional_exchange", "window": 4},
        "golden_conditional_exchange_k08": {"kind": "conditional_exchange", "window": 8},
    }


def transform(release: pd.DataFrame, inputs: dict, recipe: dict) -> tuple[pd.DataFrame, dict]:
    """Cyclically exchange intact numeric profiles in local outcome strata."""
    member, _, _, _, schema = _inputs(inputs)
    validate_visible(release, COLUMNS)
    if len(release) != len(member):
        raise ValueError("Release/member row count mismatch")
    if recipe.get("kind") != "conditional_exchange":
        raise ValueError("Unknown conditional exchange mechanism")
    window = int(recipe["window"])
    if window < 2:
        raise ValueError("window must be at least two")
    seed = int(recipe["seed"])
    if not 0 <= seed < 2**32:
        raise ValueError("seed must be uint32")
    rng = np.random.default_rng(seed)
    original = release.reset_index(drop=True)
    rare = detected_rare(original, schema["rare_detector"])
    donor = np.arange(len(original))
    moved_groups = 0
    group_keys = pd.DataFrame(
        {
            "rare": rare.astype(int),
            "onset": original.onset.to_numpy(),
            "death": original.death.to_numpy(),
            "sex": original.sex.to_numpy(),
            "smoking": original.smoking.to_numpy(),
        }
    )
    for _, positions in group_keys.groupby(list(group_keys), sort=True).indices.items():
        ordered = positions[np.argsort(original.time.to_numpy()[positions], kind="stable")]
        # Offset varies the boundary of otherwise deterministic time neighborhoods.
        offset = int(rng.integers(window))
        ordered = np.roll(ordered, offset)
        for start in range(0, len(ordered), window):
            chunk = ordered[start : start + window]
            if len(chunk) < 2:
                continue
            shift = int(rng.integers(1, len(chunk)))
            donor[chunk] = np.roll(chunk, shift)
            moved_groups += 1
    out = original.copy()
    out.loc[:, NUMERIC] = original.loc[donor, NUMERIC].to_numpy()
    out = out.loc[:, COLUMNS]
    validate_visible(out, COLUMNS)
    result_rare = detected_rare(out, schema["rare_detector"])
    if not np.array_equal(result_rare, rare):
        raise ValueError("Detected rare state changed during conditional exchange")
    return out, {
        "kind": recipe["kind"],
        "window": window,
        "seed": seed,
        "moved_rows": int(np.count_nonzero(donor != np.arange(len(donor)))),
        "exchange_groups": moved_groups,
        "detected_rare": int(rare.sum()),
    }
