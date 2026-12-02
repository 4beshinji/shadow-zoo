"""Supervised tournament attacks; public teachers and hidden evaluation inputs differ."""

from __future__ import annotations

import numpy as np
from sklearn.ensemble import (
    HistGradientBoostingClassifier,
    RandomForestClassifier,
    RandomForestRegressor,
)

from shadow_zoo.methods.aia.answer_objective.actions import ACTIONS, choose_actions
from shadow_zoo.methods.aia.answer_objective.finalize import finalize_aia_answers
from shadow_zoo.methods.aia.answer_objective.optimize import optimize_policy
from shadow_zoo.methods.common.aia_contracts import CandidateBatch
from shadow_zoo.methods.common.time_grid import HORIZON, WINDOW

MIA_METHODS = ("learned_mia_hgb", "learned_mia_tail", "learned_mia_imitation")


AIA_METHODS = (
    "learned_aia_signed",
    "learned_aia_ratio",
    "learned_aia_group",
    "learned_aia_imitation",
)


def _forest(seed: int, classifier: bool = False):
    cls = RandomForestClassifier if classifier else RandomForestRegressor
    return cls(n_estimators=64, max_depth=12, min_samples_leaf=20, n_jobs=1, random_state=seed)


def fit_capability(
    features: dict[str, np.ndarray],
    teachers: dict,
    masks: dict[str, np.ndarray],
    *,
    seed: int,
) -> dict:
    """Fit actual models to registered labels; masks implement grouped cross-fitting.

    Membership/rare/time are training teachers, never prediction arguments.
    Imitation teachers contain NaN only where public F was not observed; those rows
    are omitted from that fit and never fabricated from other people's answers.
    """
    models = {
        "seed": seed,
        "training_counts": {},
        "teacher_roles": [
            "public_truth_and_conditional_sc_truth",
            "published_F_weighted_teacher",
        ],
    }
    for track in ("mia", "aia"):
        x = np.asarray(features[track], float)[masks[track]]
        t = {k: np.asarray(v)[masks[track]] for k, v in teachers[track].items()}
        if not len(x) or not np.isfinite(x).all():
            raise ValueError("Empty or nonfinite training features")
        y = t["member"].astype(int)
        if set(y) != {0, 1}:
            raise ValueError("Both training membership classes required")
        models["training_counts"][track] = len(x)
        if track == "mia":
            settings = dict(
                max_iter=100,
                max_leaf_nodes=15,
                min_samples_leaf=20,
                early_stopping=False,
                random_state=seed,
            )
            ordinary = HistGradientBoostingClassifier(**settings).fit(x, y)
            scores = ordinary.predict_proba(x)[:, 1]
            threshold = np.quantile(scores[y == 0], 0.95)
            weight = np.where((y == 0) & (scores >= threshold), 20.0, 1.0)
            models["hgb"] = ordinary
            models["tail"] = HistGradientBoostingClassifier(**settings).fit(
                x,
                y,
                sample_weight=weight,
            )
        else:
            hits = (abs(t["time"][:, None] - ACTIONS) <= WINDOW).astype(float)
            sign = np.where(y == 1, 1 / y.mean(), -1 / (1 - y.mean()))
            models["signed"] = _forest(seed).fit(x, hits * sign[:, None])
            groups = 2 * t["rare"].astype(int) + (1 - y)
            if set(groups) != {0, 1, 2, 3}:
                raise ValueError("All common/rare member/control training groups required")
            models["groups"] = _forest(seed, classifier=True).fit(x, groups)
            for group in range(4):
                rows = groups == group
                models[f"hit{group}"] = _forest(seed + group).fit(x[rows], hits[rows])
        observed = np.isfinite(t["imitation"])
        if observed.ndim == 2:
            observed = observed.all(axis=1)
        if not observed.any():
            raise ValueError("No observed public imitation teachers")
        models[f"{track}_imitation"] = _forest(seed).fit(x[observed], t["imitation"][observed])
        models["training_counts"][f"{track}_imitation"] = int(observed.sum())
    return models


def predict_models(models: dict, features: dict, *, background_max: float) -> dict:
    """Produce answers using fitted models and visible features only."""
    xm, xa = features["mia"], features["aia"]
    mia = {
        "learned_mia_hgb": models["hgb"].predict_proba(xm)[:, 1],
        "learned_mia_tail": models["tail"].predict_proba(xm)[:, 1],
        "learned_mia_imitation": models["mia_imitation"].predict(xm).clip(0, 1),
    }
    p = np.stack([models[f"hit{i}"].predict(xa).clip(0, 1) for i in range(4)], axis=1)
    g = np.zeros((len(xa), 4))
    g[:, models["groups"].classes_.astype(int)] = models["groups"].predict_proba(xa)
    signed = models["signed"].predict(xa).argmax(axis=1)
    # Both heads include the rare subpopulation rather than discarding it.
    member = (p[:, 0] * g[:, 0, None] + p[:, 2] * g[:, 2, None]) / np.maximum(
        g[:, [0, 2]].sum(axis=1, keepdims=True),
        1e-12,
    )
    control = (p[:, 1] * g[:, 1, None] + p[:, 3] * g[:, 3, None]) / np.maximum(
        g[:, [1, 3]].sum(axis=1, keepdims=True),
        1e-12,
    )
    ratio = choose_actions(member.clip(0, 1), control.clip(0, 1), "ratio")
    group_answers, audit = optimize_group_answers(p, g, ACTIONS[signed], ratio)
    aia = {
        "learned_aia_signed": ACTIONS[signed],
        "learned_aia_ratio": ratio,
        "learned_aia_group": group_answers,
        "learned_aia_imitation": ACTIONS[models["aia_imitation"].predict(xa).argmax(axis=1)],
    }
    adjusted = finalize_aia_answers({f"aia_{k}": v for k, v in aia.items()}, background_max)
    aia = {k.removeprefix("aia_"): v for k, v in adjusted.items()}
    return {"mia": mia, "aia": aia, "group_surrogate": audit, "p": p, "g": g}


def optimize_group_answers(p, g, signed, ratio) -> tuple[np.ndarray, dict]:
    """Optimize a complete query batch, including when its probabilities are OOF."""
    n = len(p)
    signed_index = np.argmin(abs(np.asarray(signed)[:, None] - ACTIONS), axis=1)
    candidates = CandidateBatch(
        tuple(str(i) for i in range(n)),
        np.tile(ACTIONS, (n, 1)),
        np.ones((n, len(ACTIONS)), bool),
        signed_index,
    )
    starts = [
        signed_index,
        np.argmin(abs(np.asarray(ratio)[:, None] - ACTIONS), axis=1),
        np.full(n, int(np.argmin(abs(ACTIONS - HORIZON)))),
    ]
    indices, audit = optimize_policy(p, g, candidates, starts)
    for _ in range(2):
        indices, audit = optimize_policy(p, g, candidates, [indices])
    return ACTIONS[indices], audit
