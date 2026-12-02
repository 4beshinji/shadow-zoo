"""Serializable fit/sampling and attack learning contracts over permitted inputs.

These trusted adapters receive no evaluator world/family identity. Models use JSON,
not executable deserialization. Custom lifecycle adapters declare their source files.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import numpy as np
import pandas as pd
from scipy.special import expit
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.metrics import roc_auc_score

from .contracts import TableSchema
from .methods.label_contracts import binary_label_values
from .tabular import predict_bank


@dataclass(frozen=True)
class GeneratorLifecycle:
    name: str
    version: str
    fit: Callable
    sample: Callable
    source_files: tuple[Path, ...] = ()


@dataclass(frozen=True)
class AttackLifecycle:
    name: str
    version: str
    fit: Callable
    predict: Callable
    source_files: tuple[Path, ...] = ()


class LearningRegistry:
    """Open lifecycle catalogs, separate from legacy one-call method banks."""

    def __init__(self) -> None:
        self.generators: dict[str, GeneratorLifecycle] = {}
        self.attacks: dict[str, AttackLifecycle] = {}

    def register_generator(self, adapter: GeneratorLifecycle) -> None:
        if not adapter.name or not adapter.version or adapter.name in self.generators:
            raise ValueError("Invalid or duplicate generator lifecycle")
        self.generators[adapter.name] = adapter

    def register_attack(self, adapter: AttackLifecycle) -> None:
        if not adapter.name or not adapter.version or adapter.name in self.attacks:
            raise ValueError("Invalid or duplicate attack lifecycle")
        self.attacks[adapter.name] = adapter


def _empirical_params(params: dict, schema: TableSchema) -> None:
    """Compatibility facade for the canonical empirical method calculation."""
    from .methods.generators.empirical.lifecycle import _empirical_params as implementation

    return implementation(params, schema)


def fit_empirical(
    member: pd.DataFrame,
    schema: TableSchema,
    seed: int,
    params: dict,
) -> dict:
    """Compatibility facade for the canonical empirical method calculation."""
    from .methods.generators.empirical.lifecycle import fit_empirical as implementation

    return implementation(member, schema, seed, params)


def sample_empirical(model: dict, count: int, seed: int) -> pd.DataFrame:
    """Compatibility facade for the canonical empirical method calculation."""
    from .methods.generators.empirical.lifecycle import sample_empirical as implementation

    return implementation(model, count, seed)


def visible_features(
    release: pd.DataFrame,
    background: pd.DataFrame,
    query: pd.DataFrame,
    schema: TableSchema,
    methods: list[str],
) -> tuple[np.ndarray, np.ndarray]:
    """Query score features and release descriptors derived from visible tables only."""
    scores, _ = predict_bank(release, background, query, schema, {"methods": methods})
    features = np.column_stack([scores[m] for m in methods])
    # These descriptors do not depend on the evaluation query distribution or labels.
    probe, _ = predict_bank(release, background, background, schema, {"methods": methods})
    descriptor = np.array(
        [v for m in methods for v in (float(np.mean(probe[m])), float(np.std(probe[m])))]
    )
    return features, descriptor


def _training_arrays(examples: list[dict]) -> tuple[np.ndarray, np.ndarray]:
    if not isinstance(examples, list) or not examples:
        raise ValueError("Nonempty permitted training examples required")
    features, labels = [], []
    for example in examples:
        x = np.asarray(example["features"], float)
        if (
            x.ndim != 2 or not len(x) or not x.shape[1]
            or not np.isfinite(x).all()
        ):
            raise ValueError("Invalid permitted training examples")
        y = binary_label_values(example["labels"], row_count=len(x))
        features.append(x)
        labels.append(y)
    x, y = np.concatenate(features), np.concatenate(labels)
    if set(y) != {0, 1}:
        raise ValueError("Invalid permitted training examples")
    return x, y.astype(int)


def fit_logistic(examples: list[dict], seed: int, params: dict) -> dict:
    """Fit labelled shadow scores supplied under a separate training permission."""
    if set(params) != {"regularization"} or params["regularization"] <= 0:
        raise ValueError("Positive logistic regularization required")
    x, y = _training_arrays(examples)
    mean, scale = x.mean(axis=0), x.std(axis=0)
    scale[scale == 0] = 1
    learner = LogisticRegression(C=params["regularization"], random_state=seed, max_iter=1000).fit(
        (x - mean) / scale, y
    )
    return {
        "kind": "logistic",
        "mean": mean.tolist(),
        "scale": scale.tolist(),
        "coefficient": learner.coef_[0].tolist(),
        "intercept": float(learner.intercept_[0]),
        "training_rows": len(y),
        "training_worlds": len(examples),
        "seed": seed,
    }


def predict_logistic(model: dict, features: np.ndarray, descriptor: np.ndarray) -> np.ndarray:
    del descriptor
    normalized = (features - model["mean"]) / model["scale"]
    return expit(normalized @ np.asarray(model["coefficient"]) + model["intercept"])


def fit_selector(examples: list[dict], seed: int, params: dict) -> dict:
    """Learn visible-descriptor to method-utility mapping on selection worlds."""
    if set(params) != {"regularization"} or params["regularization"] <= 0:
        raise ValueError("Positive ridge regularization required")
    if not isinstance(examples, list) or not examples:
        raise ValueError("Nonempty permitted selection worlds required")
    worlds = []
    for example in examples:
        features = np.asarray(example["features"])
        if features.ndim != 2 or not len(features) or not features.shape[1]:
            raise ValueError("Invalid permitted selection world features")
        labels = binary_label_values(example["labels"], row_count=len(features))
        if set(labels) != {0, 1}:
            raise ValueError("Each permitted selector world requires both binary classes")
        worlds.append((features, labels.astype(int)))
    x = np.array([e["descriptor"] for e in examples], float)
    utilities = np.array(
        [
            [roc_auc_score(labels, features[:, i]) for i in range(features.shape[1])]
            for features, labels in worlds
        ]
    )
    mean, scale = x.mean(axis=0), x.std(axis=0)
    scale[scale == 0] = 1
    learner = Ridge(alpha=params["regularization"]).fit((x - mean) / scale, utilities)
    return {
        "kind": "visible_selector",
        "mean": mean.tolist(),
        "scale": scale.tolist(),
        "coefficient": learner.coef_.tolist(),
        "intercept": learner.intercept_.tolist(),
        "training_worlds": len(examples),
        "seed": seed,
        "tie_rule": "first_declared_feature",
        "objective": "selection_world_auc",
    }


def predict_selector(model: dict, features: np.ndarray, descriptor: np.ndarray) -> np.ndarray:
    utilities = (
        np.asarray(model["coefficient"]) @ ((descriptor - model["mean"]) / model["scale"])
        + model["intercept"]
    )
    return features[:, int(np.argmax(utilities))]


def default_learning_registry() -> LearningRegistry:
    registry = LearningRegistry()
    registry.register_generator(
        GeneratorLifecycle("empirical_controls", "2", fit_empirical, sample_empirical)
    )
    registry.register_attack(AttackLifecycle("score_logistic", "2", fit_logistic, predict_logistic))
    registry.register_attack(
        AttackLifecycle("visible_selector", "2", fit_selector, predict_selector)
    )
    return registry


def describe_selector_objective(*, target: str, game: dict) -> dict:
    """Opt-in selector target identity; no model values or objective names are changed."""
    from .metric_definitions import selector_metadata

    return selector_metadata(target=target, game=game)
