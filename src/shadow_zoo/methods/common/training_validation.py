"""Explicit training-teacher validation, separate from any official scoring."""

from __future__ import annotations

import numpy as np
import pandas as pd

from shadow_zoo.methods.common.aia_contracts import AIA_TRUTH_COLUMNS


def validate_aia_truth(truth: pd.DataFrame) -> None:
    """Require the complete evaluation schema; no silent defaulting of masks."""
    if set(truth.columns) != set(AIA_TRUTH_COLUMNS):
        raise ValueError("Invalid AIA truth schema")
    key = truth["challenge_row_id"]
    if key.isna().any() or key.duplicated().any():
        raise ValueError("Invalid truth IDs")
    if set(truth["label"]) != {"member", "control"}:
        raise ValueError("Both member and control rows are required")
    times = truth["time"].to_numpy(dtype=float)
    if not np.isfinite(times).all() or np.any(times < 0):
        raise ValueError("Truth times must be finite and nonnegative")
    if not truth["onset"].isin([0, 1]).all() or not truth["is_rare"].isin([0, 1]).all():
        raise ValueError("Truth masks must be binary")
