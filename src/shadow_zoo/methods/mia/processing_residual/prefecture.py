"""Shared numerical-QI versus prefecture processing traces, without labels.

The raw mismatch difference is shared by the existing MIA probe and AIA's
visible fingerprint. This module reads only age/SBP/TG/HDL/ALT and prefecture;
sex is an observable reference-content tie key. BMI/FPG are never accessed."""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.spatial.distance import cdist

NUMERIC_QI = ("age", "SBP", "TG", "HDL", "ALT")


TRACE_NEIGHBORS = (5, 10)


QI_PREF_TRACES = (
    "qi_pref_mismatch5",
    "qi_pref_mismatch10",
    "qi_pref_release_shortage5",
    "qi_pref_background_shortage5",
    "qi_pref_release_shortage10",
    "qi_pref_background_shortage10",
)


def prefecture_mismatch_difference(
    query_prefecture: np.ndarray,
    release_prefecture: np.ndarray,
    background_prefecture: np.ndarray,
    release_order: np.ndarray,
    background_order: np.ndarray,
    *,
    neighbors: int,
) -> np.ndarray:
    """Difference of mismatching fractions in each observed nearest-QI prefix."""
    query, release, background = (
        np.asarray(values)
        for values in (query_prefecture, release_prefecture, background_prefecture)
    )
    orders = (np.asarray(release_order), np.asarray(background_order))
    if (
        type(neighbors) is not int
        or neighbors < 1
        or query.ndim != 1
        or not len(query)
        or release.ndim != 1
        or not len(release)
        or background.ndim != 1
        or not len(background)
        or any(
            order.ndim != 2
            or order.shape[0] != len(query)
            or order.shape[1] == 0
            or not np.issubdtype(order.dtype, np.integer)
            for order in orders
        )
        or any(
            (order < 0).any() or (order >= len(reference)).any()
            for order, reference in zip(orders, (release, background), strict=True)
        )
    ):
        raise ValueError("Invalid prefecture mismatch neighborhood")
    mismatch = [
        (query[:, None] != reference[order[:, :neighbors]]).mean(axis=1)
        for order, reference in zip(orders, (release, background), strict=True)
    ]
    return mismatch[0] - mismatch[1]


def numeric_qi_prefecture_traces(
    release: pd.DataFrame,
    background: pd.DataFrame,
    query: pd.DataFrame,
    *,
    chunk_size: int = 128,
) -> np.ndarray:
    """Return query-ordered raw differences and observed small-reference indicators.

    Distance is Euclidean numerical QI divided by background population SD,
    with unit scale for constant coordinates. Equal distances use canonical
    observable reference content, excluding IDs and hidden query attributes.
    Prefix means use all available rows up to k, with separate shortage flags.
    """
    required = [*NUMERIC_QI, "sex", "prefecture"]
    if (
        type(chunk_size) is not int
        or chunk_size < 1
        or any(
            not len(frame) or not set(required) <= set(frame)
            for frame in (release, background, query)
        )
        or any(
            not np.isfinite(frame[list(NUMERIC_QI)].to_numpy(float)).all()
            or frame[["sex", "prefecture"]].isna().any().any()
            or frame[["sex", "prefecture"]].astype(str).eq("").any().any()
            for frame in (release, background, query)
        )
    ):
        raise ValueError("Invalid visible QI trace inputs")
    c, b = (
        frame.sort_values(required, kind="stable").reset_index(drop=True)
        for frame in (release, background)
    )
    scale = b[list(NUMERIC_QI)].std(ddof=0).to_numpy(float)
    scale = np.where(scale > 0, scale, 1.0)
    c_numeric, b_numeric = (frame[list(NUMERIC_QI)].to_numpy(float) / scale for frame in (c, b))
    parts = []
    maximum = max(TRACE_NEIGHBORS)
    for start in range(0, len(query), chunk_size):
        current = query.iloc[start : start + chunk_size]
        q_numeric = current[list(NUMERIC_QI)].to_numpy(float) / scale
        orders = [
            np.argsort(cdist(q_numeric, values, "sqeuclidean"), axis=1, kind="stable")[
                :, : min(maximum, len(values))
            ]
            for values in (c_numeric, b_numeric)
        ]
        raw = [
            prefecture_mismatch_difference(
                current.prefecture.to_numpy(),
                c.prefecture.to_numpy(),
                b.prefecture.to_numpy(),
                *orders,
                neighbors=count,
            )
            for count in TRACE_NEIGHBORS
        ]
        flags = [
            np.full(len(current), len(frame) < count, dtype=float)
            for count in TRACE_NEIGHBORS
            for frame in (c, b)
        ]
        parts.append(np.column_stack([*raw, *flags]))
    result = np.concatenate(parts)
    if result.shape != (len(query), len(QI_PREF_TRACES)) or not np.isfinite(result).all():
        raise ValueError("Nonfinite visible QI processing trace")
    return result
