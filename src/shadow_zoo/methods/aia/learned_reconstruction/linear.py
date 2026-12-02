"""Visible-input mechanisms for the capability-gap follow-through experiment.

These are Cup adapters. Paper identities and solver parity are audited separately."""

from __future__ import annotations

import numpy as np
from scipy.optimize import linprog


def reconstruct_l1(design: np.ndarray, counts: np.ndarray) -> np.ndarray:
    """Paper-style L1 aggregate reconstruction with [0,1] unknown secret bits.

    HiGHS replaces the author's Gurobi solver; the linear program is identical.
    """
    if (
        design.ndim != 2
        or counts.shape != (len(design),)
        or not np.isfinite(design).all()
        or not np.isfinite(counts).all()
    ):
        raise ValueError("Invalid reconstruction inputs")
    m, n = design.shape
    identity = np.eye(m)
    result = linprog(
        np.r_[np.zeros(n), np.ones(m)],
        A_ub=np.vstack([np.c_[design, -identity], np.c_[-design, -identity]]),
        b_ub=np.r_[counts, -counts],
        bounds=[(0, 1)] * n + [(0, None)] * m,
        method="highs",
        options={"threads": 1},
    )
    if not result.success:
        raise RuntimeError(result.message)
    return result.x[:n]
