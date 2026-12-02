"""Visible-only MIA candidates for defense processing mechanisms."""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.stats import rankdata

from shadow_zoo.methods.common.tabular import COLUMNS, validate_visible
from shadow_zoo.methods.mia.distance_matching.panel import _distances

FPG_CONDITION_NUMERIC = ("age", "BMI", "SBP", "TG", "HDL", "ALT")


FPG_CONDITION_CATEGORICAL = ("sex", "smoking")


CLINICAL_CONDITION_NUMERIC = ("age", "time")


CLINICAL_CONDITION_CATEGORICAL = ("sex", "prefecture", "smoking", "onset", "death")


CLINICAL_RESIDUAL_NUMERIC = ("BMI", "SBP", "TG", "HDL", "ALT", "FPG")


RISK_TIME_CONDITION_NUMERIC = ("age", "BMI", "SBP", "TG", "HDL", "ALT", "FPG")


RISK_TIME_CONDITION_CATEGORICAL = ("sex", "smoking")


FULL_NUMERIC = ("age", "BMI", "SBP", "TG", "HDL", "ALT", "FPG", "time")


FULL_CATEGORICAL = ("sex", "prefecture", "smoking", "onset", "death")


METHODS = (
    "fpg_conditional_ratio5",
    "clinical_block_ratio5",
    "risk_time_ratio5",
    "donor_adjusted_full1",
    "jitter_boundary_full1",
)


NEIGHBORS = 5


def _nearest(
    query: pd.DataFrame,
    reference: pd.DataFrame,
    background: pd.DataFrame,
    numeric: tuple[str, ...],
    categorical: tuple[str, ...],
    count: int,
) -> tuple[np.ndarray, np.ndarray]:
    """Break distance ties with visible row contents, independent of row order."""
    if count < 1 or len(reference) < count:
        raise ValueError("Too few visible reference rows")
    distance = _distances(query, reference, background, numeric, categorical)
    if distance.shape != (len(query), len(reference)) or not np.isfinite(distance).all():
        raise ValueError("Invalid visible mechanism distance")
    row_hash = pd.util.hash_pandas_object(reference.loc[:, COLUMNS], index=False).to_numpy(
        np.uint64
    )
    order = np.lexsort((np.broadcast_to(row_hash, distance.shape), distance), axis=1)
    chosen = order[:, :count]
    return np.take_along_axis(distance, chosen, axis=1), chosen


def _single_residual(
    query: pd.DataFrame,
    reference: pd.DataFrame,
    indices: np.ndarray,
    column: str,
    scale: float,
) -> np.ndarray:
    values = reference[column].to_numpy(float)[indices]
    return np.mean(np.abs(query[column].to_numpy(float)[:, None] - values) / scale, axis=1)


def _clinical_residual(
    query: pd.DataFrame,
    reference: pd.DataFrame,
    indices: np.ndarray,
    scale: np.ndarray,
) -> np.ndarray:
    query_values = query.loc[:, CLINICAL_RESIDUAL_NUMERIC].to_numpy(float)
    reference_values = reference.loc[:, CLINICAL_RESIDUAL_NUMERIC].to_numpy(float)
    difference = (query_values[:, None, :] - reference_values[indices]) / scale
    return np.sqrt(np.mean(difference**2, axis=2)).mean(axis=1)


def predict_panel(
    release: pd.DataFrame,
    background: pd.DataFrame,
    query: pd.DataFrame,
) -> pd.DataFrame:
    """Predict five mechanism probes from allowed MIA-visible columns only."""
    validate_visible(release, COLUMNS)
    validate_visible(background, COLUMNS, key="record_id")
    validate_visible(query, COLUMNS, key="record_id")
    if len(release) < NEIGHBORS or len(background) < NEIGHBORS:
        raise ValueError("MIA mechanism bank needs five reference rows")

    fpg_c_distance, fpg_c_index = _nearest(
        query, release, background, FPG_CONDITION_NUMERIC, FPG_CONDITION_CATEGORICAL, NEIGHBORS
    )
    fpg_b_distance, fpg_b_index = _nearest(
        query, background, background, FPG_CONDITION_NUMERIC, FPG_CONDITION_CATEGORICAL, NEIGHBORS
    )
    fpg_sd = float(background.FPG.std(ddof=0))
    fpg_sd = fpg_sd if fpg_sd > 0 else 1.0
    fpg_c = _single_residual(query, release, fpg_c_index, "FPG", fpg_sd)
    fpg_b = _single_residual(query, background, fpg_b_index, "FPG", fpg_sd)
    fpg_ratio = np.log((fpg_b + 0.05) / (fpg_c + 0.05))

    _, clinical_c_index = _nearest(
        query,
        release,
        background,
        CLINICAL_CONDITION_NUMERIC,
        CLINICAL_CONDITION_CATEGORICAL,
        NEIGHBORS,
    )
    _, clinical_b_index = _nearest(
        query,
        background,
        background,
        CLINICAL_CONDITION_NUMERIC,
        CLINICAL_CONDITION_CATEGORICAL,
        NEIGHBORS,
    )
    clinical_scale = background.loc[:, CLINICAL_RESIDUAL_NUMERIC].std(ddof=0).to_numpy(float)
    clinical_scale = np.where(clinical_scale > 0, clinical_scale, 1.0)
    clinical_c = _clinical_residual(query, release, clinical_c_index, clinical_scale)
    clinical_b = _clinical_residual(query, background, clinical_b_index, clinical_scale)
    clinical_ratio = np.log((clinical_b + 0.05) / (clinical_c + 0.05))

    _, risk_c_index = _nearest(
        query,
        release,
        background,
        RISK_TIME_CONDITION_NUMERIC,
        RISK_TIME_CONDITION_CATEGORICAL,
        NEIGHBORS,
    )
    _, risk_b_index = _nearest(
        query,
        background,
        background,
        RISK_TIME_CONDITION_NUMERIC,
        RISK_TIME_CONDITION_CATEGORICAL,
        NEIGHBORS,
    )
    risk_c = _single_residual(query, release, risk_c_index, "time", 1.0)
    risk_b = _single_residual(query, background, risk_b_index, "time", 1.0)
    risk_ratio = np.log((risk_b + 0.5) / (risk_c + 0.5))

    full_c_distance, full_c_index = _nearest(
        query, release, background, FULL_NUMERIC, FULL_CATEGORICAL, 1
    )
    full_b_distance, _ = _nearest(query, background, background, FULL_NUMERIC, FULL_CATEGORICAL, 1)
    full_ratio = np.log((full_b_distance[:, 0] + 0.01) / (full_c_distance[:, 0] + 0.01))
    donor_distance = _distances(
        release, background, background, FULL_NUMERIC, FULL_CATEGORICAL
    ).min(axis=1)
    if donor_distance.shape != (len(release),) or not np.isfinite(donor_distance).all():
        raise ValueError("Invalid background donor distance")
    donor_weight = np.clip(donor_distance[full_c_index[:, 0]] / 0.5, 0, 1)
    donor_adjusted = full_ratio * donor_weight

    proxy = fpg_b_distance[:, 0]
    threshold = float(np.quantile(proxy, 0.975))
    band = max(0.1 * threshold, 0.01)
    boundary_weight = np.exp(-np.abs(proxy - threshold) / band)
    jitter_boundary = full_ratio * boundary_weight
    raw = {
        "fpg_conditional_ratio5": fpg_ratio,
        "clinical_block_ratio5": clinical_ratio,
        "risk_time_ratio5": risk_ratio,
        "donor_adjusted_full1": donor_adjusted,
        "jitter_boundary_full1": jitter_boundary,
    }
    if set(raw) != set(METHODS) or any(
        vector.shape != (len(query),) or not np.isfinite(vector).all() for vector in raw.values()
    ):
        raise ValueError("Invalid MIA mechanism candidate")
    result = {"record_id": query.record_id.to_numpy()}
    result.update({name: rankdata(raw[name], method="average") / len(query) for name in METHODS})
    return pd.DataFrame(result)
