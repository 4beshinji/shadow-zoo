"""Generate initial fixed-target answers from sealed, truth-free observations.

These settings probe distance, shell direction, partial-column preservation and
local observed-time windows. Local window mass is not the member/control attack
objective or an official score. All settings remain unselected candidates."""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.stats import rankdata

from shadow_zoo.methods.composition.candidate_catalog import MIA_TRANSFORMS, candidate_catalog


def predict_mia(features: pd.DataFrame) -> pd.DataFrame:
    """Map visible probe values to normalized ranks, preserving exact ties."""
    result = {"record_id": features.record_id.to_numpy()}
    for entry in candidate_catalog():
        if entry["track"] != "mia":
            continue
        column, sign = MIA_TRANSFORMS[entry["transform"]]
        values = sign * features[f"{entry['space']}:{column}"].to_numpy(float)
        if not np.isfinite(values).all() or len(values) == 0:
            raise ValueError("Invalid MIA observation values")
        result[entry["id"]] = rankdata(values, method="average") / len(values)
    return pd.DataFrame(result)
