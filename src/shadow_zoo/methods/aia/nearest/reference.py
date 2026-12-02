"""Portable blocked nearest-time and covariance-density reference estimators.

Input columns, grouping keys and output targets are explicit. The clinical
profile supplies role names; there is no competition kit or data lookup.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.stats import gaussian_kde, rankdata


def blocked_nearest(
    release: pd.DataFrame,
    background: pd.DataFrame,
    query: pd.DataFrame,
    *,
    numeric: tuple[str, ...],
    block_keys: tuple[str, ...],
    target: str,
) -> np.ndarray:
    """Reference-SD RMS 1NN with full/first-key/all fallback and sorted tie mean."""
    std = background.loc[:, numeric].std().to_numpy(float)
    std = np.where(std > 0, std, 1.0)
    c = release.loc[:, numeric].to_numpy(float) / std
    q = query.loc[:, numeric].to_numpy(float) / std
    target_values = release[target].to_numpy(float)
    keys = release.loc[:, block_keys].to_numpy()
    answers = np.empty(len(query))
    for i, key in enumerate(query.loc[:, block_keys].itertuples(index=False, name=None)):
        candidates = np.flatnonzero(np.all(keys == np.asarray(key, dtype=object), axis=1))
        if not len(candidates):
            candidates = np.flatnonzero(keys[:, 0] == key[0])
        if not len(candidates):
            candidates = np.arange(len(release))
        distance = np.sqrt(np.mean(np.square(c[candidates] - q[i]), axis=1))
        tied = candidates[distance <= distance.min()]
        answers[i] = np.mean(np.sort(target_values[tied]))
    return answers


def covariance_density_confidence(
    release: pd.DataFrame,
    background: pd.DataFrame,
    query: pd.DataFrame,
    *,
    columns: tuple[str, ...],
) -> np.ndarray:
    """Covariance KDE ratio/(1+ratio), 1e-300 denominator floor, singular chance."""
    mean = background.loc[:, columns].mean().to_numpy(float)
    sd = background.loc[:, columns].std(ddof=0).to_numpy(float)
    sd = np.where(sd > 0, sd, 1.0)
    c, b, q = [
        (f.loc[:, columns].to_numpy(float) - mean) / sd for f in (release, background, query)
    ]
    try:
        gc, gb = gaussian_kde(c.T), gaussian_kde(b.T)
    except np.linalg.LinAlgError:
        return np.full(len(query), 0.5)
    ratio = gc(q.T) / np.clip(gb(q.T), 1e-300, None)
    return ratio / (1 + ratio)


def nearest_time(episode) -> np.ndarray:
    from ...common.tabular import COLUMNS

    release = episode.release.sort_values(list(COLUMNS), kind="stable").reset_index(drop=True)
    return blocked_nearest(
        release,
        episode.background,
        episode.query,
        numeric=("age", "SBP", "TG", "HDL", "ALT"),
        block_keys=("sex", "prefecture"),
        target="time",
    )


def pool_predictions(release, background, mia_query, aia_query) -> dict:
    from ...common.tabular import CATEGORICAL, COLUMNS

    mia = covariance_density_confidence(
        release.reset_index(drop=True),
        background,
        mia_query,
        columns=tuple(c for c in COLUMNS if c not in CATEGORICAL and c != "time"),
    )
    aia = blocked_nearest(
        release.reset_index(drop=True),
        background,
        aia_query,
        numeric=("age", "SBP", "TG", "HDL", "ALT"),
        block_keys=("sex", "prefecture"),
        target="time",
    )
    quantile = (rankdata(mia, method="average") - 0.5) / len(mia)
    return {
        "mia_official_kde": mia,
        "mia_kde_four_levels": np.minimum(3, np.floor(quantile * 4)) / 3,
        "aia_official_1nn": aia,
        "aia_nn_half_year": np.round(aia * 2) / 2,
        "aia_constant_ten": np.full(len(aia_query), 10.0),
        "aia_constant_half": np.full(len(aia_query), 0.5),
    }
