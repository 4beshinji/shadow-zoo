"""Visible-input kernels for the PV15 resource pilot, distinct from paper reproduction."""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.spatial.distance import cdist

from shadow_zoo.methods.common.tabular import QI


def blocked_distance(
    release: pd.DataFrame,
    reference: pd.DataFrame,
    query: pd.DataFrame,
    *,
    leave_self_out: bool = False,
) -> np.ndarray:
    """Official A0 metric and block fallback, with reference LOO for gate calibration."""
    if leave_self_out and not release.reset_index(drop=True).equals(query.reset_index(drop=True)):
        raise ValueError("LOO requires identical ordered frames")
    continuous = list(QI[:5])
    scale = reference[continuous].std().to_numpy()
    scale = np.where(scale > 0, scale, 1.0)
    distances = cdist(
        query[continuous].to_numpy() / scale, release[continuous].to_numpy() / scale
    ) / np.sqrt(5)
    same_sex = query.sex.to_numpy()[:, None] == release.sex.to_numpy()[None, :]
    same_pref = query.prefecture.to_numpy()[:, None] == release.prefecture.to_numpy()[None, :]
    if leave_self_out:
        np.fill_diagonal(same_sex, False)
    full = same_sex & same_pref
    allowed = np.where(full.any(axis=1)[:, None], full, same_sex)
    all_rows = np.ones_like(allowed)
    if leave_self_out:
        np.fill_diagonal(all_rows, False)
    allowed = np.where(allowed.any(axis=1)[:, None], allowed, all_rows)
    return np.min(np.where(allowed, distances, np.inf), axis=1)
