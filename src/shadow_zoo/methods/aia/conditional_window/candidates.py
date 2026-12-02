"""Generate initial fixed-target answers from sealed, truth-free observations.

These settings probe distance, shell direction, partial-column preservation and
local observed-time windows. Local window mass is not the member/control attack
objective or an official score. All settings remain unselected candidates."""

from __future__ import annotations

import numpy as np
import pandas as pd

import shadow_zoo.methods.common.observations as observations
from shadow_zoo.methods.common.observations import feature_spaces


def window8(times: np.ndarray) -> np.ndarray:
    """Maximize exact closed ±0.5 windows over eight public donor times per row.

    Endpoints and their adjacent floats are candidate centers. Earliest center
    breaks equal masses. This estimates only a local empirical observed-time law.
    """
    times = np.asarray(times, dtype=float)
    if times.ndim != 2 or times.shape[1] != 8 or not np.isfinite(times).all():
        raise ValueError("Invalid local donor times")
    result = np.empty(len(times))
    for index, values in enumerate(times):
        endpoints = np.concatenate((values, values - 0.5, values + 0.5))
        candidates = np.unique(
            np.maximum(
                0,
                np.concatenate(
                    (endpoints, np.nextafter(endpoints, -np.inf), np.nextafter(endpoints, np.inf))
                ),
            )
        )
        hits = np.sum(np.abs(values[None, :] - candidates[:, None]) <= 0.5, axis=1)
        result[index] = candidates[int(hits.argmax())]
    return result


def predict_aia(features: pd.DataFrame, donors: dict) -> pd.DataFrame:
    """Use only canonical public C times and AIA-QI neighbor indices."""
    result = {"challenge_row_id": features.challenge_row_id.to_numpy()}
    times = donors["canonical_release"][:, observations.COLUMNS.index("time")].astype(float)
    for space in feature_spaces("aia"):
        indices = donors[f"indices__{space}"]
        if indices.shape != (len(features), 8):
            raise ValueError("AIA donor shape differs")
        values = times[indices]
        for transform, answers in (
            ("nearest_canonical", values[:, 0]),
            ("mean8", values.mean(axis=1)),
            ("window8", window8(values)),
        ):
            name = f"aia:conditional_window_candidates:{space}:{transform}"
            result[name] = np.maximum(0, answers)
    return pd.DataFrame(result)
