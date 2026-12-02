"""Learn public F outputs from visible releases and queries, separately from capability.

These decision-tree/GBDT adapters are original Zoo implementations. They do not
identify a team's mechanism or certify transfer from public data to new releases."""

from __future__ import annotations

import hashlib

import numpy as np
import pandas as pd
from scipy.spatial.distance import cdist

from shadow_zoo.methods.common.tabular import (
    CATEGORICAL,
    COLUMNS,
    QI,
    encode_reference,
    validate_visible,
)


def frame_hash(frame: pd.DataFrame) -> str:
    """Bind exact column order, row order and serialized visible values."""
    return hashlib.sha256(frame.to_csv(index=False, float_format="%.17g").encode()).hexdigest()


def visible_features(
    release: pd.DataFrame,
    background: pd.DataFrame,
    query: pd.DataFrame,
    *,
    track: str,
) -> tuple[np.ndarray, list[str]]:
    """Build fixed-width neighborhood features after rejecting evaluation columns."""
    if track not in {"mia", "aia"}:
        raise ValueError("Unknown attack track")
    columns, key = (QI, "challenge_row_id") if track == "aia" else (COLUMNS, "record_id")
    validate_visible(release, COLUMNS)
    validate_visible(background, COLUMNS, "record_id")
    validate_visible(query, columns, key)
    c, q, bg = encode_reference(background, [release, query, background], columns)
    rows = []
    k = min(10, len(c))
    for offset in range(0, len(q), 128):
        block = q[offset : offset + 128]
        distances = cdist(block, c)
        nearest = np.argsort(distances, axis=1, kind="stable")[:, :k]
        near_distances = np.take_along_axis(distances, nearest, axis=1)
        background_distance = cdist(block, bg).min(axis=1)
        outcomes = release.loc[:, ["time", "onset", "death"]].to_numpy()[nearest]
        features = np.column_stack(
            [
                near_distances[:, 0],
                near_distances.mean(axis=1),
                near_distances[:, -1],
                background_distance,
                (distances == 0).mean(axis=1),
                outcomes[:, 0, :],
                outcomes.mean(axis=1),
                outcomes.std(axis=1),
            ]
        )
        rows.append(features)
    names = [
        "nearest_distance",
        "mean_10_distance",
        "last_10_distance",
        "background_distance",
        "exact_match_fraction",
    ]
    names += [
        f"{prefix}_{col}"
        for prefix in ("nearest", "mean_10", "sd_10")
        for col in ("time", "onset", "death")
    ]
    numeric = [col for col in columns if col not in CATEGORICAL]
    means = background[numeric].mean()
    scales = background[numeric].std(ddof=0).replace(0, 1)
    query_numeric = ((query[numeric] - means) / scales).to_numpy(dtype=float)
    release_summary = ((release[numeric].mean() - means) / scales).to_numpy(dtype=float)
    matrix = np.column_stack(
        [np.concatenate(rows), query_numeric, np.tile(release_summary, (len(query), 1))]
    )
    names += [f"query_{col}" for col in numeric] + [f"release_mean_{col}" for col in numeric]
    return matrix, names
