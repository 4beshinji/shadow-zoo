"""A5 candidate generation and fixed-width CandidateBatch construction.

Candidates are finite, nonnegative answer coordinates. The baseline answer is
always included and marked valid; padding is a finite sentinel with ``valid``
false, never a NaN."""

from __future__ import annotations

import numpy as np

from shadow_zoo.methods.aia.conditional_window.distribution import support_candidates
from shadow_zoo.methods.common.aia_contracts import CandidateBatch, validate_candidate_batch

PADDING = 0.0


def generate_candidates(
    support_times: np.ndarray,
    baseline: np.ndarray,
    *,
    modes: np.ndarray | None = None,
    tau: float = 0.5,
) -> np.ndarray:
    """Baseline, support edges/midpoints/nextafter and optional visible modes."""
    base = support_candidates(support_times, baseline, tau=tau)
    if modes is None:
        return base
    additional = np.asarray(modes, dtype=float).reshape(-1)
    if not np.isfinite(additional).all() or (additional < 0).any():
        raise ValueError("Invalid visible mode")
    return np.unique(np.r_[base, additional])


def build_candidate_batch(
    query_ids,
    candidates: list[np.ndarray],
    baselines: np.ndarray,
) -> CandidateBatch:
    """Pad to equal width; each row keeps a valid baseline at ``baseline_index``."""
    n = len(query_ids)
    if n != len(candidates) or n != len(baselines):
        raise ValueError("Candidate/query/baseline coverage mismatch")
    width = max(len(np.unique(np.asarray(c, dtype=float))) for c in candidates)
    values = np.full((n, width), PADDING, dtype=float)
    valid = np.zeros((n, width), dtype=bool)
    baseline_index = np.zeros(n, dtype=np.int64)
    for i, (row, baseline) in enumerate(zip(candidates, baselines, strict=True)):
        row = np.unique(np.asarray(row, dtype=float))
        if not np.isfinite(row).all() or (row < 0).any():
            raise ValueError("Invalid candidate values")
        values[i, : len(row)] = row
        valid[i, : len(row)] = True
        matches = np.flatnonzero(row == float(baseline))
        if len(matches) != 1:
            raise ValueError("Baseline must be a unique candidate")
        baseline_index[i] = matches[0]
    batch = CandidateBatch(tuple(query_ids), values, valid, baseline_index)
    validate_candidate_batch(batch)
    return batch
