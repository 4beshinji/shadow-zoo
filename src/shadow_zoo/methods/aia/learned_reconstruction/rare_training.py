"""Visible rare-aware head training and inference; caller owns data and models."""

from __future__ import annotations

import copy
import hashlib
from collections.abc import Iterable
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.spatial.distance import cdist
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor

from shadow_zoo.methods.aia.answer_objective.actions import ACTIONS
from shadow_zoo.methods.aia.answer_objective.population import population_actions
from shadow_zoo.methods.aia.learned_reconstruction.rare import (
    effective_sample_size,
    shrink_probability,
)
from shadow_zoo.methods.common.aia_contracts import VisibleAIAEpisode, validate_visible_episode
from shadow_zoo.methods.common.detector_geometry import distances
from shadow_zoo.methods.common.shadow_features import frame_hash, visible_features
from shadow_zoo.methods.common.tabular import COLUMNS, QI, encode_reference
from shadow_zoo.methods.common.time_grid import WINDOW
from shadow_zoo.methods.common.training_validation import validate_aia_truth

SCHEMA = "rare-expert-v1"

DEFAULT_SETTINGS = {"n_estimators": 48, "max_depth": 10, "min_samples_leaf": 8, "n_jobs": 1}

SOURCE_BYTES = Path(__file__).read_bytes()

SOURCE_SHA256 = hashlib.sha256(SOURCE_BYTES).hexdigest()


def _neighborhood(
    query: np.ndarray, reference: np.ndarray, frame: pd.DataFrame, detector: dict, *, neighbors: int
) -> dict[str, np.ndarray]:
    """Use the official distance threshold on reference rows, never hidden query columns."""
    rare = distances(frame.loc[:, detector["columns"]].to_numpy(float), detector)
    rare = rare >= float(detector["band"]["lo"])
    distance = cdist(query, reference, "sqeuclidean")
    chosen = np.argsort(distance, axis=1, kind="stable")[:, : min(neighbors, len(frame))]
    squared = np.take_along_axis(distance, chosen, axis=1)
    # Absolute bandwidth retains the distinction between remote and nearby data.
    weights = np.exp(-squared / 2)
    mass = weights.sum(axis=1)
    normalized = weights / np.maximum(mass[:, None], 1e-300)
    proxy_weights = weights * rare[chosen]
    proxy_mass = proxy_weights.sum(axis=1)
    proxy_normalized = proxy_weights / np.maximum(proxy_mass[:, None], 1e-300)
    hits = abs(frame.time.to_numpy(float)[chosen, None] - ACTIONS) <= WINDOW
    return {
        "rare_rate": (normalized * rare[chosen]).sum(axis=1).clip(0, 1),
        "event_rate": (normalized * frame.onset.to_numpy(float)[chosen]).sum(axis=1).clip(0, 1),
        "support": effective_sample_size(weights),
        "rare_support": effective_sample_size(proxy_weights),
        "mass": mass,
        "rare_hit": (proxy_normalized[:, :, None] * hits).sum(axis=1).clip(0, 1),
    }


def _features(
    episode: VisibleAIAEpisode, gi02_model: dict, detector: dict, *, alpha: float, neighbors: int
) -> tuple[np.ndarray, list[str], dict]:
    validate_visible_episode(episode)
    if not np.array_equal(gi02_model["groups"].classes_, np.arange(4)):
        raise ValueError("GI02 groups must cover common/rare member/control in order")
    release = episode.release.sort_values(list(COLUMNS), kind="stable").reset_index(drop=True)
    background = episode.background.sort_values(list(COLUMNS), kind="stable").reset_index(drop=True)
    base, names = visible_features(release, background, episode.query, track="aia")
    groups = np.asarray(gi02_model["groups"].predict_proba(base), dtype=float)
    if (
        groups.shape != (len(base), 4)
        or not np.isfinite(groups).all()
        or ((groups < 0).any() or not np.allclose(groups.sum(axis=1), 1))
    ):
        raise ValueError("Invalid GI02 group posterior")
    event = np.asarray(gi02_model["onset"].predict(base), dtype=float).clip(0, 1)
    if event.shape != (len(base),) or not np.isfinite(event).all():
        raise ValueError("Invalid GI02 event posterior")
    q, c, b = encode_reference(background, [episode.query, release, background], QI)
    local = {
        "release": _neighborhood(q, c, release, detector, neighbors=neighbors),
        "background": _neighborhood(q, b, background, detector, neighbors=neighbors),
    }
    prior = groups[:, 2:].sum(axis=1).clip(0, 1)
    extra, extra_names = (
        [groups, event[:, None]],
        [*(f"gi02_group{i}" for i in range(4)), "gi02_event"],
    )
    for label, values in local.items():
        rare_probability = shrink_probability(
            values["rare_rate"], prior, values["support"], alpha=alpha
        )
        event_probability = shrink_probability(
            values["event_rate"], event, values["support"], alpha=alpha
        )
        extra.extend(
            [
                rare_probability[:, None],
                event_probability[:, None],
                np.log1p(values["support"])[:, None],
                np.log1p(values["rare_support"])[:, None],
                np.log1p(values["mass"])[:, None],
            ]
        )
        extra_names.extend(
            f"{label}_{name}"
            for name in (
                "rare_probability",
                "event_probability",
                "log_support",
                "log_rare_support",
                "log_kernel_mass",
            )
        )
    matrix = np.column_stack([base, *extra])
    if not np.isfinite(matrix).all():
        raise ValueError("Nonfinite rare expert features")
    return matrix, names + extra_names, {"gi02_groups": groups, "local": local}


def fit_rare_expert(
    examples: Iterable[tuple[str, VisibleAIAEpisode, pd.DataFrame]],
    gi02_model: dict,
    detector: dict,
    *,
    seed: int = 26092201,
    alpha: float = 32.0,
    neighbors: int = 32,
    settings: dict | None = None,
    provenance: dict | None = None,
) -> dict:
    """Fit rare-aware group and conditional hit heads on declared training episodes.

    Callers own the training split; the cache runner enforces train-only cells.
    Truth is separately aligned by opaque query ID and is never added to features.
    """
    if not np.isfinite(alpha) or alpha <= 0 or type(neighbors) is not int or neighbors < 1:
        raise ValueError("Positive shrinkage alpha and neighborhood size required")
    options = {**DEFAULT_SETTINGS, **(settings or {})}
    if "random_state" in options or options["n_jobs"] != 1:
        raise ValueError("Use the explicit seed and one training thread")
    matrices, labels, hits, evidence, seen = [], [], [], [], set()
    feature_names = None
    for episode_id, episode, truth in examples:
        if not episode_id or episode_id in seen:
            raise ValueError("Unique nonempty training episode IDs required")
        seen.add(episode_id)
        validate_aia_truth(truth)
        ids = episode.query.challenge_row_id
        if set(ids) != set(truth.challenge_row_id):
            raise ValueError("Training truth/query ID mismatch")
        aligned = truth.set_index("challenge_row_id").loc[ids]
        matrix, names, _ = _features(
            episode, gi02_model, detector, alpha=alpha, neighbors=neighbors
        )
        if feature_names is not None and names != feature_names:
            raise ValueError("Training feature contract changed")
        feature_names = names
        matrices.append(matrix)
        labels.append(2 * aligned.is_rare.to_numpy(int) + aligned.label.eq("control").to_numpy(int))
        hits.append((abs(aligned.time.to_numpy(float)[:, None] - ACTIONS) <= WINDOW).astype(float))
        evidence.append(
            {
                "episode_id": episode_id,
                "release": frame_hash(episode.release),
                "background": frame_hash(episode.background),
                "query": frame_hash(episode.query),
                "truth": frame_hash(truth),
            }
        )
    if not matrices:
        raise ValueError("No training episodes")
    x, group, target = np.concatenate(matrices), np.concatenate(labels), np.concatenate(hits)
    counts = np.bincount(group, minlength=4)
    if (counts < 2).any():
        raise ValueError("Need at least two training rows in each rare/member/control group")
    model = {
        "schema": SCHEMA,
        "detector": copy.deepcopy(detector),
        "alpha": float(alpha),
        "neighbors": neighbors,
        "feature_names": feature_names,
        "groups": RandomForestClassifier(random_state=seed, **options).fit(x, group),
    }
    for i in range(4):
        selected = group == i
        model[f"hit{i}"] = RandomForestRegressor(random_state=seed + 1 + i, **options).fit(
            x[selected], target[selected]
        )
    model["provenance"] = {
        "schema": SCHEMA,
        "seed": seed,
        "settings": options,
        "training_rows": len(x),
        "group_counts": counts.tolist(),
        "training_episodes": evidence,
        "training_sources": copy.deepcopy(provenance or {}),
        "source_sha256": SOURCE_SHA256,
        "scope": "Conditional shadow training; official or population transfer unestablished",
        "detector_scope": "Mahalanobis positives are proxies, not true rare membership",
        "support_scope": "Effective neighborhood support does not establish independence",
    }
    return model


def predict_rare_expert(
    episode: VisibleAIAEpisode, gi02_model: dict, rare_model: dict, *, return_audit: bool = False
) -> np.ndarray | tuple[np.ndarray, dict]:
    """Predict using fresh C-dependent features, trained heads and local rare support."""
    if rare_model.get("schema") != SCHEMA:
        raise ValueError("Unrecognized rare expert checkpoint")
    if not np.array_equal(rare_model["groups"].classes_, np.arange(4)):
        raise ValueError("Rare expert checkpoint has incomplete group heads")
    x, names, context = _features(
        episode,
        gi02_model,
        rare_model["detector"],
        alpha=rare_model["alpha"],
        neighbors=rare_model["neighbors"],
    )
    if names != rare_model["feature_names"]:
        raise ValueError("Rare expert feature contract mismatch")
    learned = rare_model["groups"].predict_proba(x)
    prior = context["gi02_groups"]
    local = context["local"]
    support = (local["release"]["rare_support"] + local["background"]["rare_support"]) / 2
    rare = shrink_probability(
        learned[:, 2:].sum(axis=1).clip(0, 1),
        prior[:, 2:].sum(axis=1).clip(0, 1),
        support,
        alpha=rare_model["alpha"],
    )
    # Preserve the learned within-rare and within-common membership contrasts.
    groups = learned.copy()
    for start, total in ((0, 1 - rare), (2, rare)):
        denominator = learned[:, start : start + 2].sum(axis=1)
        conditional = np.divide(
            learned[:, start : start + 2],
            denominator[:, None],
            out=np.full((len(x), 2), 0.5),
            where=denominator[:, None] > 0,
        )
        groups[:, start : start + 2] = conditional * total[:, None]
    probability = np.stack([rare_model[f"hit{i}"].predict(x).clip(0, 1) for i in range(4)], axis=1)
    for group, source in ((2, "release"), (3, "background")):
        neighborhood = local[source]
        probability[:, group] = shrink_probability(
            neighborhood["rare_hit"],
            probability[:, group],
            neighborhood["rare_support"][:, None],
            alpha=rare_model["alpha"],
        )
    order = np.argsort(episode.query.challenge_row_id.to_numpy(), kind="stable")
    answers, objective = population_actions(probability[order], groups[order])
    answers = answers[np.argsort(order)]
    audit = {
        "rare_probability": rare.tolist(),
        "rare_support": support.tolist(),
        "release_rare_support": local["release"]["rare_support"].tolist(),
        "background_rare_support": local["background"]["rare_support"].tolist(),
        "objective": objective,
        "release_sha256": frame_hash(episode.release),
    }
    return (answers, audit) if return_audit else answers
