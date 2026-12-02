"""Registered AIA baseline experts and their thin prediction adapters.

Each name maps to the actual callable that produced the frozen predictions; a
name is never reused for a different formula. Model-free experts read only
visible inputs. Model-based experts additionally require a fitted checkpoint and
fail explicitly when a required head is missing."""

from __future__ import annotations

import hashlib
import inspect
import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from shadow_zoo.feature_contracts import ContractMismatch, validate_head_roster
from shadow_zoo.input_contracts import InputContractError, MethodDependencyError
from shadow_zoo.methods.aia.answer_objective.actions import ACTIONS, choose_actions
from shadow_zoo.methods.aia.answer_objective.population import population_actions
from shadow_zoo.methods.aia.conditional_window.native import (
    NATIVE_EXPERTS,
    predict_native_window,
)
from shadow_zoo.methods.aia.event_survival.legacy import (
    LEGACY_EVENT_EXPERTS,
    predict_legacy_event,
)
from shadow_zoo.methods.aia.event_survival.registered import (
    EVENT_EXPERTS,
    predict_registered_event,
)
from shadow_zoo.methods.aia.event_survival.training import EXPERT_ID as TRAINED_EVENT_ID
from shadow_zoo.methods.common.aia_contracts import VisibleAIAEpisode, validate_visible_episode
from shadow_zoo.methods.common.shadow_features import visible_features
from shadow_zoo.methods.common.tabular import CATEGORICAL, COLUMNS, QI
from shadow_zoo.methods.composition.event_mixture import MIXTURE_EXPERTS

BASELINES: dict[str, dict[str, Any]] = {
    TRAINED_EVENT_ID: {
        "mechanism": "unprocessed shadow-fitted joint observed-exit prior",
        "inputs": "visible + checkpoint",
        "source": "aia_event_training.fit_event_prior/iter_event_prior v1",
        "requires_model": True,
        "model_keys": ("event_prior",),
    },
    "aia_official_1nn": {
        "mechanism": "official blocked 1NN, ties averaged",
        "inputs": "visible",
        "source": "pwscup2026.attack.aia.aia_predict (pinned final kit)",
        "requires_model": False,
        "model_keys": (),
    },
    "aia_signed_rf": {
        "mechanism": "signed hit-window random forest head",
        "inputs": "visible + checkpoint",
        "source": "attack_gap_followthrough signed RF head",
        "requires_model": True,
        "model_keys": ("signed",),
    },
    "aia_two_head_ratio": {
        "mechanism": "member/control two-head hit probabilities; maximize ratio",
        "inputs": "visible + checkpoint",
        "source": "attack_selectivity_exploration.choose_actions ratio",
        "requires_model": True,
        "model_keys": ("member", "control"),
    },
    "aia_population_objective": {
        "mechanism": "coordinate ascent over the plug-in group objective",
        "inputs": "visible + checkpoint",
        "source": "attack_gap_kernels.population_actions",
        "requires_model": True,
        "model_keys": ("groups", "hit0", "hit1", "hit2", "hit3"),
    },
    "aia_nn_half_year": {
        "mechanism": "official 1NN time rounded to half years",
        "inputs": "visible",
        "source": "shadow_method_pool aia_nn_half_year",
        "requires_model": False,
        "model_keys": (),
    },
    "aia_constant_ten": {
        "mechanism": "constant 10 years",
        "inputs": "visible",
        "source": "shadow_method_pool aia_constant_ten",
        "requires_model": False,
        "model_keys": (),
    },
    "aia_constant_half": {
        "mechanism": "constant 0.5 years",
        "inputs": "visible",
        "source": "shadow_method_pool aia_constant_half",
        "requires_model": False,
        "model_keys": (),
    },
    "aia_fold_ridge_time": {
        "mechanism": "population-fitted ridge time rounded to the frozen half-year grid",
        "inputs": "visible + checkpoint",
        "source": "aia_router_nested_learned._predict_ridge",
        "requires_model": True,
        "model_keys": ("expert",),
    },
}


for _native_name, (_source, _atoms, _version) in NATIVE_EXPERTS.items():
    BASELINES[_native_name] = {
        "mechanism": f"visible {_source} observed-time window; {_version}; atoms={_atoms}",
        "inputs": "visible",
        "source": "aia_native_window.predict_native_window v1",
        "requires_model": False,
        "model_keys": (),
    }


for _event_name, _event_mechanism in EVENT_EXPERTS.items():
    BASELINES[_event_name] = {
        "mechanism": f"canonical streamed observed event control: {_event_mechanism}",
        "inputs": "visible",
        "source": "aia_event_registered.predict_registered_event v2",
        "requires_model": False,
        "model_keys": (),
    }


for _mixture_name in MIXTURE_EXPERTS:
    BASELINES[_mixture_name] = {
        "mechanism": "population-fitted visible weights of prior/local/1NN time laws",
        "inputs": "visible + checkpoint",
        "source": "aia_event_mixture.iter_event_mixture v1",
        "requires_model": True,
        "model_keys": ("event_prior", _mixture_name),
    }


for _legacy_name in LEGACY_EVENT_EXPERTS:
    BASELINES[_legacy_name] = {
        "mechanism": "unchanged legacy observed event distribution and midpoint decoder",
        "inputs": "visible",
        "source": "aia_event_ablation.iter_legacy_event v1",
        "requires_model": False,
        "model_keys": (),
    }


def _sorted_release(episode: VisibleAIAEpisode) -> pd.DataFrame:
    return episode.release.sort_values(list(COLUMNS), kind="stable").reset_index(drop=True)


def _aia_features(episode: VisibleAIAEpisode) -> np.ndarray:
    return visible_features(
        _sorted_release(episode), episode.background, episode.query, track="aia"
    )[0]


def _official_1nn(episode: VisibleAIAEpisode) -> np.ndarray:
    from shadow_zoo.methods.backends import nearest_time

    return nearest_time(episode)


def _signed_rf(model: dict, episode: VisibleAIAEpisode) -> np.ndarray:
    reward = np.asarray(model["signed"].predict(_aia_features(episode)), dtype=float)
    if reward.shape != (len(episode.query), len(ACTIONS)) or not np.isfinite(reward).all():
        raise ValueError("Invalid signed action rewards")
    return ACTIONS[reward.argmax(axis=1)]


def _two_head_ratio(model: dict, episode: VisibleAIAEpisode) -> np.ndarray:
    features = _aia_features(episode)
    member = model["member"].predict(features).clip(0, 1)
    control = model["control"].predict(features).clip(0, 1)
    return choose_actions(member, control, "ratio")


def _population_objective(model: dict, episode: VisibleAIAEpisode) -> np.ndarray:
    from shadow_zoo.methods.aia.answer_objective.optimize import canonical_population_order

    features = _aia_features(episode)
    probability = np.stack(
        [model[f"hit{i}"].predict(features).clip(0, 1) for i in range(4)], axis=1
    )
    groups = model["groups"].predict_proba(features)
    order = canonical_population_order(probability, groups)
    answers, _ = population_actions(probability[order], groups[order])
    return answers[np.argsort(order)]


def _nn_half_year(episode: VisibleAIAEpisode) -> np.ndarray:
    return np.round(_official_1nn(episode) * 2) / 2


def _constant(episode: VisibleAIAEpisode, value: float) -> np.ndarray:
    return np.full(len(episode.query), value)


def _fold_ridge_time(model: dict, episode: VisibleAIAEpisode) -> np.ndarray:
    # Import lazily: the research fitter itself imports these baseline adapters.
    from shadow_zoo.methods.aia.learned_reconstruction.ridge import _predict_ridge

    return _predict_ridge(model["expert"], episode, "legacy").time_hat


def _trained_event_prior(model: dict, episode: VisibleAIAEpisode) -> np.ndarray:
    from shadow_zoo.methods.aia.event_survival.training import (
        decode_event_prior,
        iter_event_prior,
    )

    baseline = _official_1nn(episode)
    result = np.empty(len(episode.query))
    for first, batch, _ in iter_event_prior(model["event_prior"], episode):
        last = first + len(batch.query_ids)
        result[first:last] = decode_event_prior(batch, baseline[first:last])[0]
    return result


_PREDICTORS = {
    TRAINED_EVENT_ID: _trained_event_prior,
    "aia_official_1nn": _official_1nn,
    "aia_signed_rf": _signed_rf,
    "aia_two_head_ratio": _two_head_ratio,
    "aia_population_objective": _population_objective,
    "aia_nn_half_year": _nn_half_year,
    "aia_constant_ten": lambda episode: _constant(episode, 10.0),
    "aia_constant_half": lambda episode: _constant(episode, 0.5),
    "aia_fold_ridge_time": _fold_ridge_time,
}


for _native_name in NATIVE_EXPERTS:
    _PREDICTORS[_native_name] = lambda episode, name=_native_name: predict_native_window(
        name, episode
    )[0]


for _event_name in EVENT_EXPERTS:
    _PREDICTORS[_event_name] = lambda episode, name=_event_name: predict_registered_event(
        name, episode
    )


for _legacy_name in LEGACY_EVENT_EXPERTS:
    _PREDICTORS[_legacy_name] = lambda episode, name=_legacy_name: predict_legacy_event(
        name, episode
    )


def _mixture_prediction(model: dict, episode: VisibleAIAEpisode, name: str) -> np.ndarray:
    from shadow_zoo.methods.aia.event_survival.training import decode_event_prior
    from shadow_zoo.methods.composition.event_mixture import (
        iter_event_mixture,
        validate_mixture_binding,
    )

    validate_mixture_binding(name, model[name])
    baseline = _official_1nn(episode)
    result = np.empty(len(episode.query))
    for first, batch, _, _ in iter_event_mixture(
        model["event_prior"], model[name], episode, baseline
    ):
        last = first + len(batch.query_ids)
        result[first:last] = decode_event_prior(batch, baseline[first:last])[0]
    return result


for _mixture_name in MIXTURE_EXPERTS:
    _PREDICTORS[_mixture_name] = lambda model, episode, name=_mixture_name: _mixture_prediction(
        model, episode, name
    )


def require_model_keys(name: str, model: dict) -> None:
    missing = [key for key in BASELINES[name]["model_keys"] if key not in model]
    if missing:
        raise ValueError(f"Checkpoint missing heads for {name}: {missing}")


def predict_baseline(
    name: str, episode: VisibleAIAEpisode, model: dict | None = None
) -> np.ndarray:
    """Return nominal answers for one baseline without touching evaluation truth."""
    if name not in BASELINES:
        raise ValueError(f"Unknown AIA baseline: {name}")
    validate_visible_episode(episode)
    if BASELINES[name]["requires_model"]:
        if model is None:
            raise ValueError(f"{name} requires a fitted checkpoint")
        require_model_keys(name, model)
    answers = (
        _PREDICTORS[name](model, episode)
        if BASELINES[name]["requires_model"]
        else (_PREDICTORS[name](episode))
    )
    answers = np.asarray(answers, dtype=float)
    if answers.shape != (len(episode.query),) or not np.isfinite(answers).all():
        raise ValueError(f"{name} produced invalid answers")
    return answers


# A separate opt-in contract; the legacy entry above is intentionally unchanged.
HEAD_PREFLIGHT_SCHEMA = "aia-baseline-head-preflight-v1"
AIA_FEATURE_COUNT = 14 + 2 * len(set(QI) - CATEGORICAL)
HEAD_REQUIREMENTS = {
    name: {key: {"kind": "delegate"} for key in row["model_keys"]}
    for name, row in BASELINES.items()
}
for _name, _keys in (
    ("aia_signed_rf", ("signed",)),
    ("aia_two_head_ratio", ("member", "control")),
    ("aia_population_objective", ("hit0", "hit1", "hit2", "hit3")),
):
    for _key in _keys:
        HEAD_REQUIREMENTS[_name][_key] = {"kind": "action_regressor", "outputs": len(ACTIONS)}
HEAD_REQUIREMENTS["aia_population_objective"]["groups"] = {
    "kind": "group_classifier", "outputs": 1, "classes": (0, 1, 2, 3)
}
HEAD_REQUIREMENTS["aia_fold_ridge_time"]["expert"] = {"kind": "ridge_time", "outputs": 1}


def _preflight_error(name, digest, head, requirement, *, missing=False):
    # No object repr, attribute values, query rows, or original exception messages.
    safe = f"artifact={digest}; head={head}; required_fit={requirement}"
    if missing:
        raise MethodDependencyError(name, safe) from None
    raise InputContractError(name, "checkpoint", safe) from None


def _integer_equal(value, expected):
    return (isinstance(value, (int, np.integer))
            and not isinstance(value, bool) and value == expected)


def _digest_string(value):
    return type(value) is str and len(value) == 64 and not set(value) - set("0123456789abcdef")


def _reviewed_head_metadata(name, digest, metadata, reviewed_sha256):
    if metadata is None and reviewed_sha256 is None:
        return {}
    try:
        encoded = json.dumps(metadata, sort_keys=True, separators=(",", ":"), allow_nan=False)
        valid = (
            _digest_string(reviewed_sha256)
            and hashlib.sha256(encoded.encode()).hexdigest() == reviewed_sha256
            and type(metadata) is dict
            and set(metadata) == {"schema_version", "method", "artifact_sha256", "heads"}
            and metadata["schema_version"] == HEAD_PREFLIGHT_SCHEMA
            and metadata["method"] == name and metadata["artifact_sha256"] == digest
            and type(metadata["heads"]) is dict
            and set(metadata["heads"]) <= set(HEAD_REQUIREMENTS[name])
        )
    except (TypeError, ValueError):
        valid = False
    if not valid:
        _preflight_error(name, digest, "metadata",
                         "separately reviewed metadata digest and binding")
    return metadata["heads"]


def _validate_custom_head(name, digest, key, head, requirement, metadata):
    if metadata is None:
        _preflight_error(name, digest, key, "audited custom head metadata", missing=True)
    try:
        source = inspect.getsourcefile(type(head))
        valid = (
            type(metadata) is dict
            and set(metadata) == {"type", "source_sha256", "trained", "features", "outputs",
                                  "kind", "classes"}
            and metadata["type"] == type(head).__module__ + "." + type(head).__qualname__
            and source is not None
            and metadata["source_sha256"] == hashlib.sha256(Path(source).read_bytes()).hexdigest()
            and metadata["trained"] is True
            and type(metadata["features"]) is int and metadata["features"] == AIA_FEATURE_COUNT
            and type(metadata["outputs"]) is int
            and metadata["outputs"] == requirement["outputs"]
            and metadata["kind"] == requirement["kind"]
            and metadata["classes"] == list(requirement.get("classes", ()))
        )
    except (TypeError, ValueError, OSError):
        valid = False
    if not valid:
        _preflight_error(name, digest, key, "source-bound custom fit/feature/class/action metadata")
    # If native attributes exist, declarations cannot override contradictory state.
    for attribute, expected in (("n_features_in_", AIA_FEATURE_COUNT),
                                ("n_outputs_", requirement["outputs"])):
        if hasattr(head, attribute) and not _integer_equal(getattr(head, attribute), expected):
            _preflight_error(name, digest, key, "native fitted attributes match reviewed metadata")
    if hasattr(head, "classes_") and not np.array_equal(
        head.classes_, requirement.get("classes", ())
    ):
        _preflight_error(name, digest, key, "ordered group classes 0,1,2,3")


def _validate_forest_trees(name, digest, key, head, features, outputs, classes=None):
    from sklearn.tree import DecisionTreeClassifier, DecisionTreeRegressor
    from sklearn.utils.validation import check_is_fitted

    if not (_integer_equal(head.n_features_in_, features)
            and _integer_equal(head.n_outputs_, outputs)):
        _preflight_error(name, digest, key, "fitted forest feature and output widths")
    if classes is not None and not _integer_equal(head.n_classes_, classes):
        _preflight_error(name, digest, key, "fitted classifier class width")
    if not head.estimators_:
        _preflight_error(name, digest, key, "fitted forest trees", missing=True)
    if len(head.estimators_) != head.n_estimators:
        _preflight_error(name, digest, key, "consistent fitted forest tree count")
    tree_type = DecisionTreeClassifier if classes is not None else DecisionTreeRegressor
    for tree in head.estimators_:
        if type(tree) is not tree_type:
            _preflight_error(name, digest, key, "native fitted forest tree type")
        check_is_fitted(tree, attributes=["tree_"])
        if not all(_integer_equal(value, expected) for value, expected in (
            (tree.n_features_in_, features), (tree.tree_.n_features, features),
            (tree.n_outputs_, outputs), (tree.tree_.n_outputs, outputs),
        )):
            _preflight_error(name, digest, key, "fitted forest/tree feature and output widths")
        if classes is not None and (
            not _integer_equal(tree.n_classes_, classes)
            or not np.array_equal(tree.tree_.n_classes, (classes,))
        ):
            _preflight_error(name, digest, key, "fitted classifier tree class width")


def _validate_estimator_head(name, digest, key, head, requirement, metadata):
    from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
    from sklearn.exceptions import NotFittedError
    from sklearn.linear_model import Ridge
    from sklearn.pipeline import Pipeline
    from sklearn.preprocessing import StandardScaler
    from sklearn.utils.validation import check_is_fitted

    kind = requirement["kind"]
    method = "predict_proba" if kind == "group_classifier" else "predict"
    if not callable(getattr(head, method, None)):
        _preflight_error(name, digest, key, "callable " + method)
    expected_type = {"action_regressor": RandomForestRegressor,
                     "group_classifier": RandomForestClassifier, "ridge_time": Pipeline}[kind]
    if type(head) is not expected_type:
        if type(head) in (RandomForestRegressor, RandomForestClassifier, Pipeline, Ridge):
            _preflight_error(name, digest, key, "method-specific estimator type")
        _validate_custom_head(name, digest, key, head, requirement, metadata)
        return
    try:
        if kind == "ridge_time":
            if (len(head.steps) != 2 or type(head.steps[0][1]) is not StandardScaler
                    or type(head.steps[1][1]) is not Ridge):
                _preflight_error(name, digest, key, "StandardScaler then scalar Ridge")
            scaler = head.steps[0][1]
            check_is_fitted(scaler)
            check_is_fitted(head.steps[1][1])
            if (scaler.with_mean is not True or scaler.with_std is not True
                    or any(value.shape != (AIA_FEATURE_COUNT,) or not np.isfinite(value).all()
                           for value in (scaler.mean_, scaler.scale_, scaler.var_))
                    or (scaler.scale_ <= 0).any() or (scaler.var_ < 0).any()):
                _preflight_error(name, digest, key, "fitted default scaler feature state")
            ridge = head.steps[1][1]
            if not _integer_equal(ridge.n_features_in_, AIA_FEATURE_COUNT):
                _preflight_error(name, digest, key, "fitted Ridge feature width")
            if (ridge.coef_.shape != (AIA_FEATURE_COUNT,) or not np.isfinite(ridge.coef_).all()
                    or np.asarray(ridge.intercept_).shape != ()
                    or not np.isfinite(ridge.intercept_)):
                _preflight_error(name, digest, key, "finite scalar Ridge output")
        else:
            check_is_fitted(head, attributes=["estimators_"])
            if not head.estimators_:
                _preflight_error(name, digest, key, "fitted forest trees", missing=True)
            if len(head.estimators_) != head.n_estimators:
                _preflight_error(name, digest, key, "consistent fitted forest tree count")
            _validate_forest_trees(name, digest, key, head, AIA_FEATURE_COUNT,
                                   requirement["outputs"],
                                   4 if kind == "group_classifier" else None)
    except NotFittedError:
        _preflight_error(name, digest, key, "fitted " + kind, missing=True)
    except (AttributeError, TypeError, ValueError) as error:
        if isinstance(error, (InputContractError, MethodDependencyError)):
            raise
        _preflight_error(name, digest, key, "native fitted estimator state")
    if not _integer_equal(getattr(head, "n_features_in_", None), AIA_FEATURE_COUNT):
        _preflight_error(name, digest, key, "visible AIA feature width")
    if kind != "ridge_time" and not _integer_equal(
        getattr(head, "n_outputs_", None), requirement["outputs"]
    ):
        _preflight_error(name, digest, key, "trained action/output width")
    if kind == "group_classifier" and not np.array_equal(head.classes_, (0, 1, 2, 3)):
        _preflight_error(name, digest, key, "ordered group classes 0,1,2,3")


def preflight_baseline(
    name: str, model: dict | None, *, artifact_sha256: str,
    head_metadata: dict | None = None, reviewed_metadata_sha256: str | None = None,
) -> dict:
    """Validate native heads without predicting; custom metadata requires a held audit digest.

    The caller holds the artifact digest and reviewed metadata digest outside the
    untrusted payload. These bind review evidence; they are not signatures or a
    proof that arbitrary custom code is safe. No legacy checkpoint is auto-upgraded.
    """
    if name not in HEAD_REQUIREMENTS:
        raise InputContractError("aia-baseline-preflight", "method", "registered baseline required")
    if not _digest_string(artifact_sha256):
        raise InputContractError(name, "checkpoint", "artifact SHA256 required")
    digest = artifact_sha256
    requirements = HEAD_REQUIREMENTS[name]
    if model is None:
        if requirements:
            _preflight_error(name, digest, "checkpoint", "fitted checkpoint", missing=True)
        model = {}
    if type(model) is not dict:
        _preflight_error(name, digest, "checkpoint", "head mapping")
    for key in requirements:
        if key not in model or model[key] is None:
            _preflight_error(name, digest, key, requirements[key]["kind"], missing=True)
    try:
        validate_head_roster(model, tuple(requirements))
    except ContractMismatch:
        _preflight_error(name, digest, "roster", "exact registered heads; data-only __metadata__")
    metadata = _reviewed_head_metadata(name, digest, head_metadata, reviewed_metadata_sha256)
    for key, requirement in requirements.items():
        if requirement["kind"] != "delegate":
            _validate_estimator_head(name, digest, key, model[key], requirement, metadata.get(key))
    if "event_prior" in requirements:
        from sklearn.ensemble import RandomForestClassifier
        from sklearn.exceptions import NotFittedError
        from sklearn.utils.validation import check_is_fitted

        from shadow_zoo.methods.aia.event_survival.training import (
            FittedEventPrior,
            validate_event_prior,
        )

        try:
            if not isinstance(model["event_prior"], FittedEventPrior):
                _preflight_error(name, digest, "event_prior", "native event prior checkpoint")
            classifier = model["event_prior"].classifier
            if classifier is None:
                _preflight_error(name, digest, "event_prior", "fitted event prior", missing=True)
            if type(classifier) is not RandomForestClassifier:
                _preflight_error(name, digest, "event_prior", "native event classifier type")
            check_is_fitted(classifier, attributes=["estimators_", "n_features_in_", "classes_"])
            validate_event_prior(model["event_prior"])
            _validate_forest_trees(name, digest, "event_prior", classifier,
                                   len(model["event_prior"].feature_names), 1,
                                   len(classifier.classes_))
        except NotFittedError:
            _preflight_error(name, digest, "event_prior", "fitted event prior", missing=True)
        except (AttributeError, TypeError, ValueError) as error:
            if isinstance(error, (InputContractError, MethodDependencyError)):
                raise
            _preflight_error(name, digest, "event_prior", "native event prior contract")
    if name in MIXTURE_EXPERTS:
        from shadow_zoo.methods.composition.event_mixture import (
            FEATURES,
            predict_mixture_weights,
            validate_mixture_binding,
        )

        try:
            validate_mixture_binding(name, model[name])
            # Existing gate validator accepts an empty visible batch: validate
            # fitted state without a query, any head prediction, or new formula.
            predict_mixture_weights(model[name], np.empty((0, len(FEATURES))))
        except (AttributeError, TypeError, ValueError):
            _preflight_error(name, digest, name, "native mixture gate contract")
    return {"schema_version": HEAD_PREFLIGHT_SCHEMA, "method": name,
            "artifact_sha256": digest, "head_names": list(requirements),
            "validation": "strict_native_or_source_bound_metadata"}


def predict_baseline_strict(
    name: str, episode: VisibleAIAEpisode, model: dict | None = None, *,
    artifact_sha256: str, head_metadata: dict | None = None,
    reviewed_metadata_sha256: str | None = None,
) -> np.ndarray:
    """Explicit strict entry; preserve the legacy prediction calculation and order."""
    preflight_baseline(name, model, artifact_sha256=artifact_sha256,
                       head_metadata=head_metadata,
                       reviewed_metadata_sha256=reviewed_metadata_sha256)
    return predict_baseline(name, episode, model)
