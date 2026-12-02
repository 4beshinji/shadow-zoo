"""Visible-input kernels for the PV15 resource pilot, distinct from paper reproduction."""

from __future__ import annotations

import numpy as np
from scipy.spatial.distance import cdist
from scipy.special import logsumexp


def gaussian_log_density(
    query: np.ndarray, reference: np.ndarray, bandwidth: float, chunk_rows: int = 128
) -> np.ndarray:
    """Isotropic Gaussian KDE, evaluated in log space without a density floor."""
    if bandwidth <= 0 or not np.isfinite(bandwidth) or len(reference) == 0:
        raise ValueError("Invalid KDE bandwidth/reference")
    if query.ndim != 2 or reference.ndim != 2 or query.shape[1] != reference.shape[1]:
        raise ValueError("KDE dimension mismatch")
    if not np.isfinite(query).all() or not np.isfinite(reference).all():
        raise ValueError("Nonfinite KDE input")
    normalizer = query.shape[1] * np.log(bandwidth * np.sqrt(2 * np.pi))
    return np.concatenate(
        [
            logsumexp(
                -cdist(query[i : i + chunk_rows], reference, "sqeuclidean") / (2 * bandwidth**2),
                axis=1,
            )
            - np.log(len(reference))
            - normalizer
            for i in range(0, len(query), chunk_rows)
        ]
    )
