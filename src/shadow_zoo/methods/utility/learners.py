"""Independent numeric-array utility learners; no Cup/schema/truth dependency.

Fresh backend estimators are fitted once. Model objects retain a live estimator,
not a portable artifact codec; a fingerprint catches later accidental mutation.
Caller role/source declarations are recorded, not authenticated by this API.
"""

from __future__ import annotations

import hashlib
import importlib.metadata
import json
import math
import warnings
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np

from ..common.attribute_prediction import (
    _digest,
    _name,
    canonical_prediction_bytes,
    prediction_digest,
    typed_class_key,
    validate_query_ids,
)
from ..common.prediction_metrics import (
    ARM_ROLES,
    DESCRIPTOR_VERSION,
    _numeric_array,
    _typed_keys,
    read_prediction_descriptor,
    validate_universe_source,
)


@dataclass(frozen=True)
class LinearUtilityModel:
    """Detached JSON metadata plus one fitted live backend; no deserialization API."""

    _encoded: bytes
    _estimator: Any = field(repr=False, compare=False)

    def as_dict(self) -> dict:
        return json.loads(self._encoded)

    @property
    def sha256(self) -> str:
        return hashlib.sha256(self._encoded).hexdigest()


@dataclass(frozen=True)
class UtilityPrediction:
    """Detached JSON descriptor and raw output; no probability normalization."""

    _encoded: bytes

    def as_dict(self) -> dict:
        return json.loads(self._encoded)

    @property
    def sha256(self) -> str:
        return hashlib.sha256(self._encoded).hexdigest()


def _array_hash(array: np.ndarray) -> str:
    data = np.asarray(array, dtype="<f8", order="C")
    header = canonical_prediction_bytes({"shape": list(data.shape), "dtype": "<f8"})
    return hashlib.sha256(header + b"\n" + data.tobytes(order="C")).hexdigest()


def _backend_state(estimator: Any) -> dict | None:
    if estimator is None:
        return None
    state = {"class": type(estimator).__name__, "parameters": estimator.get_params(deep=False)}
    for name in ("coef_", "intercept_", "classes_", "n_features_in_", "n_iter_", "rank_",
                 "singular_"):
        if hasattr(estimator, name):
            value = getattr(estimator, name)
            state[name] = np.asarray(value).tolist()
    canonical_prediction_bytes(state)
    return state


def _source_identity() -> dict:
    from ..common import attribute_prediction, prediction_metrics

    return {
        "source_sha256": {
            name: hashlib.sha256(Path(path).read_bytes()).hexdigest()
            for name, path in {
                "learners": __file__, "attribute_prediction": attribute_prediction.__file__,
                "prediction_metrics": prediction_metrics.__file__,
            }.items()
        },
        "backend_versions": {name: importlib.metadata.version(name)
                             for name in ("numpy", "scipy", "scikit-learn")},
    }


def _regularization(value: float, *, positive: bool, name: str) -> float:
    if type(value) not in (int, float) or not math.isfinite(value) or (
        value <= 0 if positive else value < 0
    ):
        raise ValueError(f"finite {'positive' if positive else 'nonnegative'} {name} required")
    return float(value)


def fit_linear(
    blocks: list[dict], *, task_id: str, target: str, feature_names: list[str], arm: str,
    unit: str, task_type: str, class_axis: list | None = None,
    universe_source: dict | None = None, positive_class: Any = None,
    alpha: float = 1.0, C: float = 1.0,
) -> LinearUtilityModel:
    """Fit Ridge or L2 logistic using only explicitly supplied permitted blocks.

    A block has exact fields role/source_sha256/X/y. B+S requires both roles;
    S-only accepts S_train and never requires a B table. Numeric features must
    already be explicitly encoded; this API does not infer categorical encodings.
    alpha is Ridge's squared-error penalty; C is logistic inverse regularization.
    They are distinct parameterizations, with no automatic alpha-to-C conversion.
    """
    for value in (task_id, target, unit):
        _name(value)
    validate_query_ids(feature_names)
    if target in feature_names:
        raise ValueError("target overlaps features")
    if arm not in ARM_ROLES or task_type not in {"regression", "classification"}:
        raise ValueError("explicit arm and task type required")
    alpha = _regularization(alpha, positive=False, name="alpha")
    C = _regularization(C, positive=True, name="C")
    if task_type == "regression" and any(
        value is not None for value in (class_axis, universe_source, positive_class)
    ):
        raise ValueError("regression cannot have classification metadata")
    keys = None
    if task_type == "classification":
        keys = _typed_keys(class_axis)
        validate_universe_source(universe_source, fit_roles=ARM_ROLES[arm])
        if positive_class is not None and typed_class_key(positive_class) not in keys:
            raise ValueError("positive class outside universe")
    if type(blocks) is not list or not blocks:
        raise ValueError("nonempty training blocks required")
    arrays, labels, sources, roles = [], [], [], []
    for block in blocks:
        if type(block) is not dict or set(block) != {"role", "source_sha256", "X", "y"}:
            raise ValueError("training block fields differ")
        role = block["role"]
        if role not in ARM_ROLES[arm]:
            raise ValueError("training/preprocessing role forbidden for arm")
        _digest(block["source_sha256"])
        x = _numeric_array(block["X"], ndim=2)
        if x.shape[1] != len(feature_names):
            raise ValueError("feature dimension/order binding differs")
        y = block["y"]
        if type(y) is not list or len(y) != len(x):
            raise ValueError("training labels must align with rows")
        if not len(y):
            raise ValueError("empty training block; no substitute learner")
        if task_type == "regression":
            y = _numeric_array(y, ndim=1).tolist()
        else:
            y_keys = [typed_class_key(value) for value in y]
            if any(key not in keys for key in y_keys):
                raise ValueError("fit class outside fixed universe")
        arrays.append(x)
        labels.extend(y)
        roles.append(role)
        sources.append({"role": role, "source_sha256": block["source_sha256"],
                        "rows": len(x), "X_sha256": _array_hash(x),
                        "y_sha256": prediction_digest(y)})
    if set(roles) != set(ARM_ROLES[arm]):
        raise ValueError("required training role missing")
    if task_type == "classification" and universe_source["kind"] == "permitted_fit":
        actual_refs = [{"role": source["role"], "source_sha256": source["source_sha256"]}
                       for source in sources]
        if canonical_prediction_bytes(universe_source["input_refs"]) != (
            canonical_prediction_bytes(actual_refs)
        ):
            raise ValueError("universe source does not bind all ordered training sources")
        if set(keys) != {typed_class_key(value) for value in labels}:
            raise ValueError("fit-derived universe must equal observed fit classes")
    x = np.concatenate(arrays, axis=0)
    observed = [value for value, key in zip(class_axis, keys, strict=True)
                if key in {typed_class_key(label) for label in labels}] if keys else None
    singleton = task_type == "classification" and len(observed) == 1
    if not feature_names and not singleton:
        raise ValueError("zero-feature linear fit not supported; descriptive X=[] needs no learner")
    # Every statistic is fitted from the supplied permitted training blocks only.
    with np.errstate(over="ignore", invalid="ignore"):
        mean = np.mean(x, axis=0)
        variance = np.mean(np.square(x - mean), axis=0)
        scale = np.sqrt(variance)
    if not np.isfinite(mean).all() or not np.isfinite(scale).all():
        raise ValueError("nonfinite preprocessing state")
    constant = scale == 0
    scale[constant] = 1.0
    transformed = (x - mean) / scale
    if not np.isfinite(transformed).all():
        raise ValueError("nonfinite preprocessed training array")
    estimator = None
    parameters = None
    if not singleton:
        from sklearn.exceptions import ConvergenceWarning
        from sklearn.linear_model import LogisticRegression, Ridge

        if task_type == "regression":
            parameters = {"alpha": alpha, "solver": "svd", "fit_intercept": True,
                          "copy_X": True, "tol": 1e-4}
            estimator = Ridge(**parameters)
            response = np.asarray(labels, dtype=np.float64)
        else:
            parameters = {"C": C, "l1_ratio": 0.0, "solver": "lbfgs", "max_iter": 1000,
                          "tol": 1e-4, "fit_intercept": True, "warm_start": False,
                          "class_weight": None, "random_state": None}
            estimator = LogisticRegression(**parameters)
            response = np.asarray([keys.index(typed_class_key(value)) for value in labels],
                                  dtype=np.int64)
        with warnings.catch_warnings():
            warnings.simplefilter("error", ConvergenceWarning)
            try:
                estimator.fit(transformed, response)
            except ConvergenceWarning as error:
                raise ValueError("backend did not converge; no model published") from error
    metadata = {
        "schema_version": "utility-linear-live-model-v1", "task_id": task_id,
        "target": target, "feature_names": feature_names, "arm": arm,
        "fit_roles": ARM_ROLES[arm], "unit": unit, "task_type": task_type,
        "class_axis": class_axis, "observed_fit_classes": observed,
        "universe_source": universe_source, "positive_class": positive_class,
        "fit_sources": sources, "preprocessing": {
            "kind": "training_mean_std_ddof0", "mean": mean.tolist(), "scale": scale.tolist(),
            "constant_features": constant.tolist(), "fit_roles": ARM_ROLES[arm],
            "input_hashes": [source["X_sha256"] for source in sources],
        }, "parameters": parameters,
        "requested_regularization": {"alpha": alpha, "C": C},
        "single_class_fallback": singleton,
        "fallback_reason": "one_hot_observed_fit_class" if singleton else None,
        "probability_alignment": "backend_classes_indices_to_declared_U_with_zero_unseen_columns",
        "backend_state": _backend_state(estimator), "implementation": _source_identity(),
        "artifact_codec": None, "custody": "caller_declared_roles_and_hashes_not_authenticated",
    }
    return LinearUtilityModel(canonical_prediction_bytes(metadata), estimator)


def predict_linear(
    model: LinearUtilityModel, X: Any, *, feature_names: list[str], query_ids: list[str],
    output_kind: str | None = None,
) -> UtilityPrediction:
    """Apply saved preprocessing without fit; no evaluation truth argument exists."""
    if type(model) is not LinearUtilityModel:
        raise ValueError("utility live model required")
    metadata = model.as_dict()
    if feature_names != metadata["feature_names"]:
        raise ValueError("ordered feature schema differs")
    validate_query_ids(query_ids)
    x = _numeric_array(X, ndim=2)
    if x.shape != (len(query_ids), len(feature_names)):
        raise ValueError("query shape differs")
    state = metadata["preprocessing"]
    with np.errstate(over="ignore", invalid="ignore"):
        transformed = (x - np.asarray(state["mean"])) / np.asarray(state["scale"])
    if not np.isfinite(transformed).all():
        raise ValueError("nonfinite transformed query")
    if canonical_prediction_bytes(_backend_state(model._estimator)) != canonical_prediction_bytes(
        metadata["backend_state"]
    ):
        raise ValueError("fitted backend was mutated")
    classification = metadata["task_type"] == "classification"
    output_kind = output_kind or ("class_probability" if classification else "point")
    if output_kind not in ({"class_probability", "hard_label"} if classification else {"point"}):
        raise ValueError("output kind differs from fitted task")
    backend_classes = []
    if classification:
        classes = metadata["class_axis"]
        probabilities = np.zeros((len(x), len(classes)), dtype=np.float64)
        if metadata["single_class_fallback"]:
            keys = _typed_keys(classes)
            column = keys.index(typed_class_key(metadata["observed_fit_classes"][0]))
            probabilities[:, column] = 1.0
        else:
            backend_classes = model._estimator.classes_.tolist()
            if len(x):
                raw = model._estimator.predict_proba(transformed)
                probabilities[:, backend_classes] = raw
        payload = probabilities.tolist() if output_kind == "class_probability" else [
            classes[int(index)] for index in np.argmax(probabilities, axis=1)
        ] if len(x) else []
        # Empty probability batches preserve N x K via the descriptor, not fabricated rows.
    else:
        payload = model._estimator.predict(transformed).tolist() if len(x) else []
    if canonical_prediction_bytes(_backend_state(model._estimator)) != canonical_prediction_bytes(
        metadata["backend_state"]
    ):
        raise ValueError("prediction mutated fitted backend")
    descriptor = {
        "schema_version": DESCRIPTOR_VERSION, "game_id": "utility", "task_id": metadata["task_id"],
        "target": metadata["target"], "known_columns": metadata["feature_names"],
        "arm": metadata["arm"], "fit_roles": metadata["fit_roles"], "query_ids": query_ids,
        "query_order_hash": prediction_digest(query_ids), "unit": metadata["unit"],
        "output_kind": output_kind, "class_axis": metadata["class_axis"],
        "positive_class": metadata["positive_class"],
        "observed_fit_classes": metadata["observed_fit_classes"],
        "universe_source": metadata["universe_source"],
        "decision_rule": "argmax_first_in_U" if classification else "none",
        "probability_atol": 1e-12,
        "clip_policy": "loss_only_eps_1e-15_raw_predictions_unchanged",
        "model_sha256": model.sha256,
    }
    read_prediction_descriptor(descriptor, expected=descriptor)
    return UtilityPrediction(canonical_prediction_bytes({
        "schema_version": "utility-prediction-v1", "descriptor": descriptor, "payload": payload,
        "provenance": {"model_sha256": model.sha256, "query_X_sha256": _array_hash(x),
                       "backend_classes_indices": backend_classes,
                       "probability_alignment": metadata["probability_alignment"],
                       "single_class_fallback": metadata["single_class_fallback"],
                       "normalization": "none", "prediction_seal": None,
                       "truth_access_time": "unknown_outside_this_array_api"},
    }))
