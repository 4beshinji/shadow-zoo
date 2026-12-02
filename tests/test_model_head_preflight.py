"""Finite head-contract fixtures, using synthetic non-secret fitted heads only."""
from __future__ import annotations

import hashlib
import inspect
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from shadow_zoo import __main__ as cli
from shadow_zoo.input_contracts import InputContractError, MethodDependencyError
from shadow_zoo.methods.aia.answer_objective.actions import ACTIONS
from shadow_zoo.methods.common.aia_contracts import VisibleAIAEpisode
from shadow_zoo.methods.common.tabular import CATEGORICAL, COLUMNS, QI
from shadow_zoo.methods.composition import aia_baselines as baseline

DIGEST = "a" * 64
TRAINED = tuple(name for name, row in baseline.BASELINES.items() if row["requires_model"])
ACTIONS_METHODS = ("aia_signed_rf", "aia_two_head_ratio", "aia_population_objective")


@pytest.fixture
def episode():
    frame = pd.DataFrame({
        c: (["a", "b", "a", "b"] if c in CATEGORICAL else [1., 2., 3., 4.])
        for c in COLUMNS
    })
    frame["onset"], frame["death"] = [1, 0, 0, 0], [0, 1, 0, 0]
    background = frame.assign(record_id=["b0", "b1", "b2", "b3"])
    query = frame.loc[[3, 0], QI].assign(challenge_row_id=["q3", "q0"])
    return VisibleAIAEpisode(frame, background, query)


def regressor(outputs=len(ACTIONS), width=baseline.AIA_FEATURE_COUNT):
    x = np.arange(8 * width).reshape(8, width) / 100
    y = np.tile(np.arange(outputs), (8, 1)) / max(outputs, 1)
    if outputs == 1:
        y = y[:, 0]
    return RandomForestRegressor(n_estimators=2, n_jobs=1, random_state=7).fit(x, y)


def classifier(classes=(0, 1, 2, 3), width=baseline.AIA_FEATURE_COUNT):
    x = np.arange(8 * width).reshape(8, width) / 100
    y = np.resize(classes, len(x))
    return RandomForestClassifier(n_estimators=2, n_jobs=1, random_state=7).fit(x, y)


def model_for(name):
    if name == "aia_fold_ridge_time":
        x = np.arange(8 * baseline.AIA_FEATURE_COUNT).reshape(8, -1) / 100
        return {"expert": make_pipeline(StandardScaler(), Ridge()).fit(x, np.arange(8) / 2)}
    return {key: (classifier() if key == "groups" else regressor())
            for key in baseline.HEAD_REQUIREMENTS[name]}


def never_predict(*args, **kwargs):
    pytest.fail("Prediction entered before complete head preflight")


@pytest.mark.parametrize("name", TRAINED)
def test_all_registered_trained_rosters_reject_absent_checkpoint_before_prediction(
    name, episode, monkeypatch
):
    monkeypatch.setitem(baseline._PREDICTORS, name, never_predict)
    with pytest.raises(MethodDependencyError) as caught:
        baseline.predict_baseline_strict(name, episode, artifact_sha256=DIGEST)
    assert isinstance(caught.value, ValueError)
    assert caught.value.details["status"] == "dependency_unavailable"
    assert caught.value.details["method"] == name
    assert DIGEST in caught.value.details["requirement"]


@pytest.mark.parametrize("name", ACTIONS_METHODS + ("aia_fold_ridge_time",))
@pytest.mark.parametrize("mode", ("absent", "none", "unfitted", "width", "type", "output"))
def test_head_failures_never_enter_any_predictor(name, mode, episode, monkeypatch):
    model = model_for(name)
    key = next(iter(model))
    if mode == "absent":
        del model[key]
    elif mode == "none":
        model[key] = None
    elif mode == "unfitted":
        model[key] = (make_pipeline(StandardScaler(), Ridge()) if key == "expert"
                      else (RandomForestClassifier() if key == "groups"
                            else RandomForestRegressor()))
    elif mode == "width":
        if key == "expert":
            model[key] = make_pipeline(StandardScaler(), Ridge()).fit(np.ones((8, 2)), np.arange(8))
        else:
            model[key] = classifier(width=2) if key == "groups" else regressor(width=2)
    elif mode == "type":
        model[key] = regressor() if key == "groups" else classifier()
    elif mode == "output":
        if key == "expert":
            x = np.ones((8, baseline.AIA_FEATURE_COUNT))
            model[key] = make_pipeline(StandardScaler(), Ridge()).fit(x, np.ones((8, 2)))
        elif key == "groups":
            model[key].n_outputs_ = 2
        else:
            model[key] = regressor(outputs=2)
    for native in model.values():
        if native is not None:
            for ability in ("predict", "predict_proba"):
                if hasattr(native, ability):
                    monkeypatch.setattr(native, ability, never_predict)
    monkeypatch.setitem(baseline._PREDICTORS, name, never_predict)
    expected = (MethodDependencyError if mode in {"absent", "none", "unfitted"}
                else InputContractError)
    with pytest.raises(expected):
        baseline.predict_baseline_strict(name, episode, model, artifact_sha256=DIGEST)


@pytest.mark.parametrize("head", ("member", "control", "hit0", "hit1", "hit2", "hit3"))
def test_each_ratio_and_population_head_required_before_any_prediction(head, episode, monkeypatch):
    name = "aia_two_head_ratio" if head in {"member", "control"} else "aia_population_objective"
    model = model_for(name)
    model[head] = None
    for native in model.values():
        if native is not None:
            monkeypatch.setattr(native, "predict", never_predict)
    with pytest.raises(MethodDependencyError):
        baseline.predict_baseline_strict(name, episode, model, artifact_sha256=DIGEST)


@pytest.mark.parametrize("classes", ((0, 1), (1, 0, 2, 3), (0, 1, 2, 4)))
def test_group_class_meaning_and_order_checked_before_regressor_prediction(
    classes, episode, monkeypatch
):
    model = model_for("aia_population_objective")
    model["groups"].classes_ = np.array(classes)
    for native in model.values():
        monkeypatch.setattr(native, "predict", never_predict)
    monkeypatch.setattr(model["groups"], "predict_proba", never_predict)
    with pytest.raises(InputContractError):
        baseline.predict_baseline_strict(
            "aia_population_objective", episode, model, artifact_sha256=DIGEST
        )


@pytest.mark.parametrize("name", ACTIONS_METHODS + ("aia_fold_ridge_time",))
def test_valid_native_heads_preserve_exact_legacy_values_and_query_order(name, episode):
    model = model_for(name)
    expected = baseline.predict_baseline(name, episode, model)
    actual = baseline.predict_baseline_strict(name, episode, model, artifact_sha256=DIGEST)
    np.testing.assert_array_equal(actual, expected)
    reversed_episode = VisibleAIAEpisode(
        episode.release, episode.background, episode.query.iloc[::-1])
    reverse = baseline.predict_baseline_strict(
        name, reversed_episode, model, artifact_sha256=DIGEST)
    np.testing.assert_array_equal(reverse, actual[::-1])
    assert baseline._aia_features(episode).shape[1] == baseline.AIA_FEATURE_COUNT


class CustomHead:
    def predict(self, features):
        return np.tile(np.arange(len(ACTIONS)), (len(features), 1))


def metadata_for(head):
    return {"schema_version": baseline.HEAD_PREFLIGHT_SCHEMA, "method": "aia_signed_rf",
            "artifact_sha256": DIGEST, "heads": {"signed": {
                "type": type(head).__module__ + "." + type(head).__qualname__,
                "source_sha256": hashlib.sha256(
                    Path(inspect.getsourcefile(type(head))).read_bytes())
                .hexdigest(), "trained": True, "features": baseline.AIA_FEATURE_COUNT,
                "outputs": len(ACTIONS), "kind": "action_regressor", "classes": []}}}


def metadata_digest(metadata):
    return hashlib.sha256(json.dumps(metadata, sort_keys=True, separators=(",", ":"),
                                     allow_nan=False).encode()).hexdigest()


def test_custom_head_is_legacy_unverified_until_source_bound_metadata_is_explicit(episode):
    head = CustomHead()
    legacy = baseline.predict_baseline("aia_signed_rf", episode, {"signed": head})
    with pytest.raises(MethodDependencyError, match="audited custom"):
        baseline.predict_baseline_strict("aia_signed_rf", episode, {"signed": head},
                                         artifact_sha256=DIGEST)
    metadata = metadata_for(head)
    actual = baseline.predict_baseline_strict(
        "aia_signed_rf", episode, {"signed": head}, artifact_sha256=DIGEST,
        head_metadata=metadata, reviewed_metadata_sha256=metadata_digest(metadata)
    )
    np.testing.assert_array_equal(actual, legacy)


@pytest.mark.parametrize("change", ("source", "width", "action", "trained", "digest", "artifact"))
def test_custom_metadata_cannot_override_review_or_native_state(change, episode, monkeypatch):
    head = CustomHead()
    metadata = metadata_for(head)
    if change == "source":
        metadata["heads"]["signed"]["source_sha256"] = "b" * 64
    elif change == "width":
        metadata["heads"]["signed"]["features"] = 2
    elif change == "action":
        metadata["heads"]["signed"]["outputs"] = 2
    elif change == "trained":
        metadata["heads"]["signed"]["trained"] = False
    elif change == "artifact":
        metadata["artifact_sha256"] = "b" * 64
    digest = "b" * 64 if change == "digest" else metadata_digest(metadata)
    monkeypatch.setattr(head, "predict", never_predict)
    with pytest.raises(InputContractError):
        baseline.predict_baseline_strict("aia_signed_rf", episode, {"signed": head},
                                         artifact_sha256=DIGEST, head_metadata=metadata,
                                         reviewed_metadata_sha256=digest)


def test_unknown_roster_rejected_without_private_repr(episode):
    class Private:
        def __repr__(self):
            raise AssertionError("private repr was used")
    model = model_for("aia_signed_rf") | {"private_secret_head": Private()}
    with pytest.raises(InputContractError) as caught:
        baseline.predict_baseline_strict("aia_signed_rf", episode, model, artifact_sha256=DIGEST)
    assert "private_secret_head" not in str(caught.value)


@pytest.mark.parametrize("name", ("aia_constant_ten", "aia_constant_half"))
def test_model_free_baselines_need_no_optional_head_or_extra_dependency(name, episode):
    np.testing.assert_array_equal(
        baseline.predict_baseline_strict(name, episode, artifact_sha256=DIGEST),
        baseline.predict_baseline(name, episode)
    )


@pytest.mark.parametrize("failure,exit_code", (("missing", 3), ("invalid", 2), ("bug", None)))
def test_existing_cli_safe_error_exit_mapping_keeps_internal_traceback(failure, exit_code,
                                                                    monkeypatch, capsys):
    def run():
        if failure == "bug":
            raise RuntimeError("non-secret fixture implementation failure")
        if failure == "missing":
            baseline.preflight_baseline("aia_signed_rf", None, artifact_sha256=DIGEST)
        else:
            baseline.preflight_baseline("aia_signed_rf", {"signed": classifier()},
                                        artifact_sha256=DIGEST)
    monkeypatch.setattr(cli, "_main", run)
    if exit_code:
        with pytest.raises(SystemExit) as caught:
            cli.main()
        assert caught.value.code == exit_code
        assert isinstance(caught.value.__cause__, ValueError)
    else:
        with pytest.raises(RuntimeError, match="implementation failure"):
            cli.main()
    details = json.loads(capsys.readouterr().err)
    assert details["status"] == {"missing": "dependency_unavailable",
                                 "invalid": "input_incompatible",
                                 "bug": "implementation_error"}[failure]


@pytest.fixture
def event_prior(episode):
    from shadow_zoo.methods.aia.event_survival.training import (
        TRAIN_COLUMNS,
        EventPriorConfig,
        fit_event_prior,
    )
    frame = episode.release.loc[:, TRAIN_COLUMNS].copy()
    frame["onset"], frame["death"] = [1, 0, 1, 0], [0, 1, 0, 0]
    frame["time"] = [1., 2., 3., 10.]
    return fit_event_prior(
        [{"population_id": "synthetic-fit", "lineage_id": "synthetic-lineage", "frame": frame}],
        config=EventPriorConfig(n_estimators=2, min_samples_leaf=1)
    )


def test_native_event_validator_runs_before_official_baseline(event_prior, episode, monkeypatch):
    from shadow_zoo.methods.aia.event_survival import training
    calls = []
    original = training.validate_event_prior
    def check(value):
        calls.append("native_validator")
        return original(value)
    monkeypatch.setattr(training, "validate_event_prior", check)
    baseline.preflight_baseline(baseline.TRAINED_EVENT_ID, {"event_prior": event_prior},
                                artifact_sha256=DIGEST)
    assert calls == ["native_validator"]
    event_prior.feature_names = ()
    monkeypatch.setattr(baseline, "_reference_1nn", never_predict)
    monkeypatch.setattr(event_prior.classifier, "predict_proba", never_predict)
    with pytest.raises(InputContractError):
        baseline.predict_baseline_strict(baseline.TRAINED_EVENT_ID, episode,
                                         {"event_prior": event_prior}, artifact_sha256=DIGEST)


@pytest.mark.parametrize("name", tuple(baseline.MIXTURE_EXPERTS))
def test_mixture_delegates_gate_validation_before_any_prediction(name, event_prior, episode,
                                                               monkeypatch):
    from shadow_zoo.methods.composition import event_mixture
    calls = []
    def validate(expert, gate):
        calls.append((expert, gate))
        raise ValueError("synthetic invalid native gate; not exposed")
    monkeypatch.setattr(event_mixture, "validate_mixture_binding", validate)
    monkeypatch.setattr(baseline, "_reference_1nn", never_predict)
    monkeypatch.setattr(event_prior.classifier, "predict_proba", never_predict)
    with pytest.raises(InputContractError) as caught:
        baseline.predict_baseline_strict(
            name, episode, {"event_prior": event_prior, name: object()},
                                         artifact_sha256=DIGEST)
    assert calls[0][0] == name
    assert "synthetic invalid" not in str(caught.value)


def test_all_missing_imitation_and_unknown_teacher_remain_fit_errors(monkeypatch):
    from shadow_zoo.methods.composition import tournament_learning
    class TinyFit:
        def fit(self, x, y, **kwargs):
            return self
        def predict_proba(self, x):
            return np.tile([.5, .5], (len(x), 1))
    monkeypatch.setattr(tournament_learning, "HistGradientBoostingClassifier",
                        lambda **kw: TinyFit())
    features = {track: np.ones((8, 2)) for track in ("mia", "aia")}
    teachers = {track: {"member": np.tile([0, 1], 4), "imitation": np.full(8, np.nan)}
                for track in features}
    masks = {track: np.ones(8, bool) for track in features}
    with pytest.raises(ValueError, match="No observed public imitation teachers"):
        tournament_learning.fit_capability(features, teachers, masks, seed=1)
    # Unknown teacher names cannot replace the required member teacher; existing
    # fitter raises KeyError before any model fit (there is no new teacher parser).
    teachers["mia"] = {"unknown_teacher": np.ones(8)}
    with pytest.raises(KeyError, match="member"):
        tournament_learning.fit_capability(features, teachers, masks, seed=1)


@pytest.mark.parametrize("name", tuple(baseline.MIXTURE_EXPERTS))
def test_valid_mixture_gate_delegation_and_event_preserve_values(name, event_prior, episode):
    from shadow_zoo.methods.composition.event_mixture import (
        CDF_THRESHOLDS,
        FEATURES,
        FittedMixtureGate,
    )
    count, sources = len(FEATURES), baseline.MIXTURE_EXPERTS[name]
    gate = FittedMixtureGate(
        sources, CDF_THRESHOLDS.copy(), FEATURES, np.zeros(count), np.ones(count),
        np.full(count, -1e6), np.full(count, 1e6), np.zeros((count + 1, len(sources))),
        np.full(len(sources), 1 / len(sources)), ("synthetic-fit",), ("synthetic-lineage",),
        ("synthetic-family",), 1., 0., 1,
    )
    model = {"event_prior": event_prior, name: gate}
    np.testing.assert_array_equal(
        baseline.predict_baseline_strict(name, episode, model, artifact_sha256=DIGEST),
        baseline.predict_baseline(name, episode, model)
    )
    event_model = {"event_prior": event_prior}
    np.testing.assert_array_equal(
        baseline.predict_baseline_strict(baseline.TRAINED_EVENT_ID, episode, event_model,
                                         artifact_sha256=DIGEST),
        baseline.predict_baseline(baseline.TRAINED_EVENT_ID, episode, event_model)
    )


def test_roster_is_complete_data_only_and_retains_model_free_experts():
    assert set(baseline.HEAD_REQUIREMENTS) == set(baseline.BASELINES)
    for name, row in baseline.BASELINES.items():
        assert tuple(baseline.HEAD_REQUIREMENTS[name]) == row["model_keys"]
        if not row["requires_model"]:
            result = baseline.preflight_baseline(name, None, artifact_sha256=DIGEST)
            assert result["head_names"] == []


@pytest.mark.parametrize("attribute", ("n_features_in_", "n_outputs_"))
def test_native_head_corrupt_attribute_types_are_safe_contract_errors(
    attribute, episode, monkeypatch
):
    model = model_for("aia_signed_rf")
    setattr(model["signed"], attribute, np.array(["private-value", "private-value"]))
    monkeypatch.setattr(model["signed"], "predict", never_predict)
    with pytest.raises(InputContractError) as caught:
        baseline.predict_baseline_strict("aia_signed_rf", episode, model, artifact_sha256=DIGEST)
    assert "private-value" not in str(caught.value)


@pytest.mark.parametrize("change", ("inner_width", "inner_output"))
def test_ridge_inner_fitted_contract_is_checked_before_pipeline_predict(
    change, episode, monkeypatch
):
    model = model_for("aia_fold_ridge_time")
    ridge = model["expert"].steps[1][1]
    if change == "inner_width":
        ridge.n_features_in_ = 2
    else:
        ridge.coef_ = np.ones((2, baseline.AIA_FEATURE_COUNT))
    monkeypatch.setattr(model["expert"], "predict", never_predict)
    with pytest.raises(InputContractError):
        baseline.predict_baseline_strict("aia_fold_ridge_time", episode, model,
                                         artifact_sha256=DIGEST)


@pytest.mark.parametrize("change", ("none", "untrained", "unknown_custom"))
def test_event_classifier_resource_and_type_precede_any_prediction(change, event_prior, episode,
                                                                  monkeypatch):
    event_prior.classifier = {"none": None, "untrained": RandomForestClassifier(),
                              "unknown_custom": CustomHead()}[change]
    monkeypatch.setattr(baseline, "_reference_1nn", never_predict)
    expected = InputContractError if change == "unknown_custom" else MethodDependencyError
    with pytest.raises(expected):
        baseline.predict_baseline_strict(baseline.TRAINED_EVENT_ID, episode,
                                         {"event_prior": event_prior}, artifact_sha256=DIGEST)


@pytest.mark.parametrize("name,change", (("aia_signed_rf", "width"), ("aia_signed_rf", "outputs"),
                                      ("aia_population_objective", "width"),
                                      ("aia_population_objective", "classes")))
def test_native_forest_tree_consistency_precedes_predict(name, change, episode, monkeypatch):
    model = model_for(name)
    key = "groups" if name == "aia_population_objective" else "signed"
    if key == "groups":
        other = classifier(width=2) if change == "width" else classifier(classes=(0, 1))
    else:
        other = regressor(width=2) if change == "width" else regressor(outputs=2)
    model[key].estimators_[0] = other.estimators_[0]
    for head in model.values():
        for ability in ("predict", "predict_proba"):
            if hasattr(head, ability):
                monkeypatch.setattr(head, ability, never_predict)
    with pytest.raises(InputContractError):
        baseline.predict_baseline_strict(name, episode, model, artifact_sha256=DIGEST)


def test_event_forest_inner_width_is_checked_before_any_head_call(
    event_prior, episode, monkeypatch
):
    event_prior.classifier.estimators_[0] = classifier(width=2).estimators_[0]
    monkeypatch.setattr(event_prior.classifier, "predict_proba", never_predict)
    monkeypatch.setattr(baseline, "_reference_1nn", never_predict)
    with pytest.raises(InputContractError):
        baseline.predict_baseline_strict(baseline.TRAINED_EVENT_ID, episode,
                                         {"event_prior": event_prior}, artifact_sha256=DIGEST)


def test_group_parent_class_width_is_checked_before_predict(episode, monkeypatch):
    model = model_for("aia_population_objective")
    model["groups"].n_classes_ = 2
    monkeypatch.setattr(model["groups"], "predict_proba", never_predict)
    with pytest.raises(InputContractError):
        baseline.predict_baseline_strict("aia_population_objective", episode, model,
                                         artifact_sha256=DIGEST)


@pytest.mark.parametrize("attribute", ("mean_", "scale_", "var_"))
def test_scaler_actual_feature_arrays_precede_predict(attribute, episode, monkeypatch):
    model = model_for("aia_fold_ridge_time")
    setattr(model["expert"].steps[0][1], attribute, np.ones(2))
    monkeypatch.setattr(model["expert"], "predict", never_predict)
    with pytest.raises(InputContractError):
        baseline.predict_baseline_strict("aia_fold_ridge_time", episode, model,
                                         artifact_sha256=DIGEST)


@pytest.mark.parametrize("change", ("nonfinite_mean", "zero_scale"))
def test_scaler_finite_and_scale_conditions_precede_predict(change, episode, monkeypatch):
    model = model_for("aia_fold_ridge_time")
    scaler = model["expert"].steps[0][1]
    if change == "nonfinite_mean":
        scaler.mean_[0] = np.nan
    else:
        scaler.scale_[0] = 0
    monkeypatch.setattr(model["expert"], "predict", never_predict)
    with pytest.raises(InputContractError):
        baseline.predict_baseline_strict("aia_fold_ridge_time", episode, model,
                                         artifact_sha256=DIGEST)
