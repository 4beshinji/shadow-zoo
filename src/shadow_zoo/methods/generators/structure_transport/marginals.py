"""Submission-side utility interventions, independent of SC implementation."""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.optimize import linear_sum_assignment
from scipy.spatial.distance import cdist

from shadow_zoo.methods.common.tabular import COLUMNS, validate_visible
from shadow_zoo.methods.generators.forest.submission import NUMERIC, OUTCOMES


def match_marginals(
    release: pd.DataFrame,
    member: pd.DataFrame,
    strength: float,
) -> pd.DataFrame:
    """Move continuous rank marginals toward B; preserve each column's ordering."""
    if not 0 <= strength <= 1 or len(release) != len(member):
        raise ValueError("Expected equal-size frames and strength in [0, 1]")
    out = release.copy()
    for c in NUMERIC:
        values = out[c].to_numpy(float)
        ranks = np.argsort(values, kind="stable")
        values[ranks] = (1 - strength) * values[ranks] + strength * np.sort(
            member[c].to_numpy(float)
        )
        out[c] = values.round().astype(int) if c == "age" else values
    return out


def transport_outcomes(release: pd.DataFrame, member: pd.DataFrame) -> pd.DataFrame:
    """Assign B outcome tuples by one-to-one covariate distance, with no truth queries.

    Copying event tuples may aid AIA. Every resulting C needs fresh attack vectors.
    This deliberately optimizes the competition cohort, without a privacy claim.
    """
    validate_visible(release, COLUMNS)
    validate_visible(member, COLUMNS)
    if len(release) != len(member):
        raise ValueError("Outcome transport requires equal row counts")
    columns = (*NUMERIC, "sex", "smoking")
    left, right = release.loc[:, columns].copy(), member.loc[:, columns].copy()
    for c in ("TG", "ALT"):
        left[c], right[c] = np.log(left[c]), np.log(right[c])
    scale = right.std(ddof=0).replace(0, 1).to_numpy()
    cost = cdist(left.to_numpy() / scale, right.to_numpy() / scale, metric="sqeuclidean")
    target, source = linear_sum_assignment(cost)
    out = release.copy()
    out.loc[out.index[target], list(OUTCOMES)] = member.iloc[source].loc[:, OUTCOMES].to_numpy()
    return out
