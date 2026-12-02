"""Visible-input kernels for the PV15 resource pilot, distinct from paper reproduction."""

from __future__ import annotations

import numpy as np
from scipy.spatial.distance import cdist

from shadow_zoo.methods.mia.density_ratio.gaussian import gaussian_log_density


def local_influence(
    reference: np.ndarray,
    release: np.ndarray,
    query: np.ndarray,
    neighbors: tuple[int, ...],
    bandwidth: float,
) -> dict[int, np.ndarray]:
    """PM02 adapter: sum log KDE(R+x)/KDE(R) near x with the same bandwidth.

    Tied distances are ordered lexicographically by encoded feature values.
    The unchanged reference KDE is evaluated once for each release row.
    """
    if not neighbors or min(neighbors) < 1 or max(neighbors) > len(release):
        raise ValueError("Invalid locality")
    release = release[np.lexsort(release.T[::-1])]
    base = gaussian_log_density(release, reference, bandwidth)
    normalizer = release.shape[1] * np.log(bandwidth * np.sqrt(2 * np.pi))
    result = {k: [] for k in neighbors}
    for start in range(0, len(query), 128):
        distance = cdist(query[start : start + 128], release, "sqeuclidean")
        selected = np.argsort(distance, axis=1, kind="stable")[:, : max(neighbors)]
        kernel = -np.take_along_axis(distance, selected, axis=1) / (2 * bandwidth**2)
        kernel -= normalizer
        # Algebraically identical to refitting R+x with fixed kernel parameters.
        change = np.logaddexp(np.log(len(reference)), kernel - base[selected])
        change -= np.log(len(reference) + 1)
        cumulative = np.cumsum(change, axis=1)
        for k in neighbors:
            result[k].append(cumulative[:, k - 1])
    return {k: np.concatenate(parts) for k, parts in result.items()}
