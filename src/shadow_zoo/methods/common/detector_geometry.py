"""Clinical-profile Mahalanobis geometry; no population simulation or artifacts."""

from __future__ import annotations

import numpy as np

LABS = ("BMI", "SBP", "TG", "HDL", "ALT", "FPG")
RARE_COLUMNS = ("age", *LABS)


def distances(values: np.ndarray, detector: dict) -> np.ndarray:
    if list(detector["columns"]) != list(RARE_COLUMNS):
        raise ValueError("Unexpected detector variable order")
    delta = values - np.asarray(detector["mu"])
    covariance = np.asarray(detector["sigma"])
    if np.linalg.eigvalsh(covariance).min() <= 0:
        raise ValueError("Nonpositive detector covariance")
    return np.sqrt(np.maximum(0, np.einsum("ij,jk,ik->i", delta, np.linalg.inv(covariance), delta)))
