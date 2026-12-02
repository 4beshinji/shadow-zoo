"""Visible-input kernels for the PV15 resource pilot, distinct from paper reproduction."""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.spatial.distance import cdist

from shadow_zoo.methods.common.tabular import BLOCKS, encode_reference


def subspace_linkage(
    release: pd.DataFrame, reference: pd.DataFrame, query: pd.DataFrame, neighbors: tuple[int, ...]
) -> dict[int, np.ndarray]:
    """PM03 Cup adapter: mean pairwise Jaccard of neighbor sets, minus reference value.

    Every row tied at the k-th distance belongs to the set. This is an MIA signal,
    not Anonymeter's calibrated linkability risk estimate.
    """
    if not neighbors or min(neighbors) < 1 or max(neighbors) > min(len(release), len(reference)):
        raise ValueError("Invalid subspace locality")
    results = []
    for source in (release, reference):
        distances = []
        for columns in BLOCKS:
            q, r = encode_reference(reference, [query, source], columns)
            distances.append(cdist(q, r, "sqeuclidean"))
        values = {}
        for k in neighbors:
            sets = [d <= np.partition(d, k - 1, axis=1)[:, k - 1, None] for d in distances]
            ratios = [
                np.sum(sets[a] & sets[b], axis=1) / np.sum(sets[a] | sets[b], axis=1)
                for a, b in ((0, 1), (0, 2), (1, 2))
            ]
            values[k] = np.mean(ratios, axis=0)
        results.append(values)
    return {k: results[0][k] - results[1][k] for k in neighbors}
