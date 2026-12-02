"""Execute Golden feedback on sealed SC populations with separate stage processes.

This integration batch reopens development populations. It regenerates attacks,
fits population-weighted fixed selectors on training populations, and evaluates
the original and expanded candidate banks with the full participant roster."""

from __future__ import annotations

import numpy as np
import pandas as pd

from shadow_zoo.methods.composition.divergent_attacks import batch_time_rank, pair_enrichment

DIVERGENT_ATTACKS = {
    "mia": (
        "div_pair_max",
        "div_pair_top3",
        "div_pair_top10",
        "div_pair_mean",
    ),
    "aia": (
        "div_background_rf",
        "div_quota_release",
        "div_quota_background",
        "div_quota_release_event_rank",
        "div_quota_background_event_rank",
    ),
}


def divergent_predictions(
    release: pd.DataFrame, background: pd.DataFrame, mq: pd.DataFrame, aq: pd.DataFrame
) -> dict[str, dict[str, np.ndarray]]:
    """Map the registered visible-input probes into the SC attack namespace."""
    outputs = {
        "mia": {
            f"div_{name}": value for name, value in pair_enrichment(release, background, mq).items()
        },
        "aia": {
            f"div_{name}": value for name, value in batch_time_rank(release, background, aq).items()
        },
    }
    if any(set(outputs[track]) != set(DIVERGENT_ATTACKS[track]) for track in outputs):
        raise ValueError("Divergent attack registry mismatch")
    return outputs
