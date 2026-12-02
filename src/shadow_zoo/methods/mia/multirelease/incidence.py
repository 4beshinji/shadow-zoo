"""Visible-input mechanisms for the capability-gap follow-through experiment.

These are Cup adapters. Paper identities and solver parity are audited separately."""

from __future__ import annotations

import numpy as np
from scipy.special import logsumexp


def joint_membership(log_likelihood: np.ndarray, prior: np.ndarray) -> np.ndarray:
    """Posterior over observed cohorts and an unobserved/private bucket.

    A query person in our B has at most one other owner under the registered
    30-cohort incidence model. The last prior is the unobserved/private bucket.
    Inputs are learned log likelihood ratios, not raw probability logits with
    an unaccounted training prior. No true identities enter prediction.
    """
    if (
        log_likelihood.ndim != 2
        or prior.shape != (log_likelihood.shape[1] + 1,)
        or not np.isfinite(log_likelihood).all()
        or not np.isfinite(prior).all()
        or (prior <= 0).any()
        or not np.isclose(prior.sum(), 1)
    ):
        raise ValueError("Invalid joint incidence inputs")
    logits = np.column_stack([log_likelihood, np.zeros(len(log_likelihood))]) + np.log(prior)
    return np.exp(logits - logsumexp(logits, axis=1)[:, None])[:, :-1]
