"""Nested A1 router ablation with a truly outer-excluded learned expert.

For every population-by-family outer cell, the ridge expert is refit for each
inner OOF teacher episode using only other training populations and families.
Outer predictions and router decisions are sealed before outer truth scoring."""

from __future__ import annotations

import numpy as np
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from shadow_zoo.methods.aia.learned_reconstruction.grid import ACTIONS_VALID
from shadow_zoo.methods.common.aia_contracts import AIAPrediction
from shadow_zoo.methods.composition.aia_baselines import _aia_features

LEARNED = "aia_fold_ridge_time"


def _fit_ridge(
    fit_ids: list[str],
    x_cache: dict[str, np.ndarray],
    y_cache: dict[str, np.ndarray],
    alpha: float,
):
    x = np.concatenate([x_cache[key] for key in fit_ids])
    y = np.concatenate([y_cache[key] for key in fit_ids])
    model = make_pipeline(StandardScaler(), Ridge(alpha=alpha))
    model.fit(x, y)
    return model, len(y)


def _predict_ridge(model, episode, boundary_policy: str) -> AIAPrediction:
    raw = np.asarray(model.predict(_aia_features(episode)), dtype=float)
    if raw.shape != (len(episode.query),) or not np.isfinite(raw).all():
        raise ValueError("Invalid nested ridge prediction")
    values = ACTIONS_VALID[np.abs(raw[:, None] - ACTIONS_VALID[None, :]).argmin(axis=1)]
    ids = tuple(episode.query.challenge_row_id.astype(str))
    return AIAPrediction(ids, values, LEARNED, boundary_policy)
