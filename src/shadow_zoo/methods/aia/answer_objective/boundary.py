"""Visible-input kernels distinct from paper reproduction."""

from __future__ import annotations

import numpy as np


def boundary_answers(baseline: np.ndarray, keep: np.ndarray, answer: float) -> np.ndarray:
    """This policy changes the low-confidence answer while keeping the visible gate fixed."""
    if baseline.shape != keep.shape or keep.dtype != bool:
        raise ValueError("Gate shape/type mismatch")
    if not np.isfinite(answer) or answer < 0 or not np.isfinite(baseline).all():
        raise ValueError("Nonfinite or negative answer")
    return np.where(keep, baseline, answer)
