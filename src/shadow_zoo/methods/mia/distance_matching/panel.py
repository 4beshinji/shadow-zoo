"""Test a sealed defense ZIP with fixed nearest-neighbor MIA probes.

Prediction reads only the ZIP, public attack background, and visible queries.
Scoring reads saved predictions and panel truth in a separate invocation."""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.spatial.distance import cdist
from scipy.stats import rankdata

FEATURES = {
    "cont7": (("age", "BMI", "SBP", "TG", "HDL", "ALT", "FPG"), ()),
    "cont8": (("age", "BMI", "SBP", "TG", "HDL", "ALT", "FPG", "time"), ()),
    "qi": (("age", "SBP", "TG", "HDL", "ALT"), ("sex", "prefecture")),
    "full": (
        ("age", "BMI", "SBP", "TG", "HDL", "ALT", "FPG", "time"),
        ("sex", "prefecture", "smoking", "onset", "death"),
    ),
}


DISTANCE_WEIGHTS = {"sex": 1.0, "prefecture": 1.0, "smoking": 0.5, "onset": 1.0, "death": 1.0}


METHODS = tuple(
    f"{feature}_{method}"
    for feature in FEATURES
    for method in ("nearest1", "nearest5", "ratio1", "ratio5")
)


def _distances(
    query: pd.DataFrame,
    reference: pd.DataFrame,
    background: pd.DataFrame,
    numeric: tuple[str, ...],
    categorical: tuple[str, ...],
) -> np.ndarray:
    scale = background[list(numeric)].std(ddof=0).to_numpy(float)
    scale = np.where(scale > 0, scale, 1.0)
    distance = cdist(
        query[list(numeric)].to_numpy(float) / scale,
        reference[list(numeric)].to_numpy(float) / scale,
        "sqeuclidean",
    )
    for column in categorical:
        distance += DISTANCE_WEIGHTS[column] * (
            query[column].to_numpy()[:, None] != reference[column].to_numpy()[None, :]
        )
    return np.sqrt(distance)


def predict_panel(
    release: pd.DataFrame, background: pd.DataFrame, query: pd.DataFrame
) -> pd.DataFrame:
    """Return fixed, truth-free MIA confidence ranks in query order."""
    if len(release) < 5 or len(background) < 5 or query.record_id.duplicated().any():
        raise ValueError("Invalid attack inputs")
    result: dict[str, np.ndarray] = {"record_id": query.record_id.to_numpy()}
    for feature, (numeric, categorical) in FEATURES.items():
        dc = _distances(query, release, background, numeric, categorical)
        da = _distances(query, background, background, numeric, categorical)
        c = np.partition(dc, (0, 4), axis=1)[:, [0, 4]]
        a = np.partition(da, (0, 4), axis=1)[:, [0, 4]]
        for k, index in ((1, 0), (5, 1)):
            for name, raw in (
                (f"nearest{k}", -c[:, index]),
                (f"ratio{k}", np.log((a[:, index] + 0.01) / (c[:, index] + 0.01))),
            ):
                result[f"{feature}_{name}"] = rankdata(raw) / len(query)
    if set(result) != {"record_id", *METHODS}:
        raise ValueError("Incomplete method roster")
    return pd.DataFrame(result)
