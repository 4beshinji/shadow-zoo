"""Visible-input probes for pair enrichment and batch time-rank allocation."""

from __future__ import annotations

from itertools import combinations

import numpy as np
import pandas as pd
from scipy.spatial.distance import cdist
from scipy.special import expit
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor

from shadow_zoo.methods.common.observations import canonical_rows
from shadow_zoo.methods.common.tabular import (
    CATEGORICAL,
    COLUMNS,
    QI,
    encode_reference,
    validate_visible,
)


def _bin_frame(frame: pd.DataFrame, background: pd.DataFrame) -> pd.DataFrame:
    result = pd.DataFrame(index=frame.index)
    for column in COLUMNS:
        if column in CATEGORICAL:
            result[column] = frame[column].astype(str).to_numpy()
        else:
            edges = np.unique(background[column].quantile([0.25, 0.5, 0.75]))
            result[column] = np.searchsorted(edges, frame[column].to_numpy(), side="right")
    return result


def pair_enrichment(
    release: pd.DataFrame, background: pd.DataFrame, query: pd.DataFrame
) -> dict[str, np.ndarray]:
    """Scan fixed two-column cells across all visible attributes, including outcomes.

    The half-count prior makes empty cells finite. Both statistics use the same
    registered 78 pairs for every query, without selecting pairs using labels.
    """
    validate_visible(release, COLUMNS)
    validate_visible(background, COLUMNS, "record_id")
    validate_visible(query, COLUMNS, "record_id")
    c, b, q = (_bin_frame(frame, background) for frame in (release, background, query))
    contrasts = []
    for left, right in combinations(COLUMNS, 2):
        columns = [left, right]
        c_count = c.groupby(columns, dropna=False).size()
        b_count = b.groupby(columns, dropna=False).size()
        keys = pd.MultiIndex.from_frame(q[columns])
        nc = c_count.reindex(keys, fill_value=0).to_numpy(float)
        nb = b_count.reindex(keys, fill_value=0).to_numpy(float)
        log_ratio = np.log((nc + 0.5) / (nb + 0.5)) + np.log(len(b) / len(c))
        contrasts.append(log_ratio)
    matrix = np.stack(contrasts, axis=1)
    top = np.sort(matrix, axis=1)[:, -3:]
    return {
        "pair_max": expit(top[:, -1]),
        "pair_top3": expit(top.mean(axis=1)),
        "pair_top10": expit(np.sort(matrix, axis=1)[:, -10:].mean(axis=1)),
        "pair_mean": expit(matrix.mean(axis=1)),
    }


def batch_time_rank(
    release: pd.DataFrame, background: pd.DataFrame, query: pd.DataFrame, *, seed: int = 241
) -> dict[str, np.ndarray]:
    """Learn a background QI rank, then impose C or background time marginals."""
    validate_visible(release, COLUMNS)
    validate_visible(background, COLUMNS, "record_id")
    validate_visible(query, QI, "challenge_row_id")
    background = canonical_rows(background)
    xb, xq = encode_reference(background, [background, query], QI)
    model = RandomForestRegressor(
        n_estimators=64, max_depth=12, min_samples_leaf=10, n_jobs=1, random_state=seed
    )
    model.fit(xb, background.time.to_numpy(float))
    rank = model.predict(xq)
    event_model = RandomForestClassifier(
        n_estimators=64, max_depth=12, min_samples_leaf=10, n_jobs=1, random_state=seed
    )
    event_model.fit(xb, background.onset.to_numpy(int))
    event_column = np.flatnonzero(event_model.classes_ == 1)
    event_rank = (
        -event_model.predict_proba(xq)[:, event_column[0]]
        if len(event_column)
        else np.zeros(len(query))
    )
    result = {"background_rf": rank}
    positions = (np.arange(len(query)) + 0.5) / len(query)
    for name, source in (("quota_release", release), ("quota_background", background)):
        quantiles = np.quantile(source.time.to_numpy(float), positions, method="inverted_cdf")
        result[name] = _visible_quota(rank, xq, quantiles)
        result[f"{name}_event_rank"] = _visible_quota(event_rank, xq, quantiles)
    return result


def _visible_quota(rank: np.ndarray, features: np.ndarray, quantiles: np.ndarray) -> np.ndarray:
    """Traverse visible content; indistinguishable queries receive equal quota means."""
    keys = np.column_stack([rank, features])
    order = np.lexsort(keys.T[::-1])
    ordered = keys[order]
    boundaries = np.r_[
        0, 1 + np.flatnonzero(np.any(ordered[1:] != ordered[:-1], axis=1)), len(order)
    ]
    result = np.empty(len(order), float)
    for first, last in zip(boundaries[:-1], boundaries[1:], strict=True):
        result[order[first:last]] = quantiles[first:last].mean()
    return result


def distance_control(
    release: pd.DataFrame, background: pd.DataFrame, query: pd.DataFrame
) -> np.ndarray:
    """Existing visible nearest-distance MIA control on the same query rows."""
    q, c, b = encode_reference(background, [query, release, background], COLUMNS)
    dc = cdist(q, c).min(axis=1)
    db = cdist(q, b).min(axis=1)
    return expit(db - dc)
