"""Independent rare-head fit, checkpoint and visible-only inference."""

import pickle

import numpy as np
import pandas as pd
import pytest

from shadow_zoo.methods.aia.learned_reconstruction.rare_training import (
    _features,
    fit_rare_expert,
    predict_rare_expert,
)
from shadow_zoo.methods.common.aia_contracts import VisibleAIAEpisode
from shadow_zoo.methods.common.tabular import COLUMNS, QI


class GroupPrior:
    classes_ = np.arange(4)

    def predict_proba(self, features):
        return np.tile([.4, .4, .1, .1], (len(features), 1))


class EventPrior:
    def predict(self, features):
        return np.full(len(features), .2)


def example(seed=5):
    rng = np.random.default_rng(seed)
    frame = pd.DataFrame({column: rng.uniform(1, 3, 64) for column in COLUMNS})
    for column in ("sex", "smoking", "onset", "death"):
        frame[column] = rng.integers(2, size=len(frame))
    frame["prefecture"] = rng.integers(1, 4, size=len(frame))
    frame["time"] = rng.choice([1., 3., 5., 10.], size=len(frame))
    background = frame.copy()
    background.insert(0, "record_id", [f"b{i}" for i in range(len(frame))])
    query = frame.loc[:31, QI].copy()
    query.insert(0, "challenge_row_id", [f"q{i:02d}" for i in range(len(query))])
    truth = pd.DataFrame({"challenge_row_id": query.challenge_row_id,
                          "label": np.tile(["member", "control"], 16),
                          "is_rare": np.tile([0, 0, 1, 1], 8),
                          "onset": frame.onset.iloc[:32].to_numpy(),
                          "time": frame.time.iloc[:32].to_numpy()})
    detector = {"columns": ["age", "BMI", "SBP", "TG", "HDL", "ALT", "FPG"],
                "mu": [2.] * 7, "sigma": np.eye(7).tolist(), "band": {"lo": 1.5}}
    return VisibleAIAEpisode(frame, background, query), truth, detector


@pytest.fixture
def fitted():
    episode, truth, detector = example()
    gi02 = {"groups": GroupPrior(), "onset": EventPrior()}
    model = fit_rare_expert([("training-world-1", episode, truth)], gi02, detector,
                            settings={"n_estimators": 8, "min_samples_leaf": 2})
    return episode, truth, gi02, model


def test_real_heads_fit_and_checkpoint_replay(fitted):
    episode, _, gi02, model = fitted
    assert model["groups"].n_features_in_ == len(model["feature_names"])
    assert model["provenance"]["group_counts"] == [8, 8, 8, 8]
    assert all(hasattr(model[f"hit{i}"], "estimators_") for i in range(4))
    first = predict_rare_expert(episode, gi02, model)
    restored = pickle.loads(pickle.dumps(model))
    np.testing.assert_array_equal(first, predict_rare_expert(episode, gi02, restored))
    assert first.shape == (len(episode.query),)
    assert np.isfinite(first).all() and (first >= 0).all()


def test_training_truth_is_id_aligned_and_never_in_feature_names(fitted):
    episode, truth, gi02, model = fitted
    reordered = fit_rare_expert([("training-world-1", episode, truth.iloc[::-1])], gi02,
                                model["detector"],
                                settings={"n_estimators": 8, "min_samples_leaf": 2})
    np.testing.assert_array_equal(predict_rare_expert(episode, gi02, model),
                                  predict_rare_expert(episode, gi02, reordered))
    assert not {"is_rare", "label", "time", "onset"}.intersection(model["feature_names"])
    with pytest.raises(ValueError, match="ID mismatch"):
        fit_rare_expert([("bad", episode, truth.iloc[1:])], gi02, model["detector"])


@pytest.mark.parametrize("column", ["is_rare", "time", "label"])
def test_prediction_rejects_hidden_query_truth(fitted, column):
    episode, _, gi02, model = fitted
    bad = VisibleAIAEpisode(episode.release, episode.background,
                            episode.query.assign(**{column: 0}))
    with pytest.raises(ValueError, match="allowlist"):
        predict_rare_expert(bad, gi02, model)


def test_no_local_rare_support_retains_nonzero_prior(fitted):
    episode, _, gi02, model = fitted
    model["detector"]["band"]["lo"] = 1e6
    _, audit = predict_rare_expert(episode, gi02, model, return_audit=True)
    np.testing.assert_array_equal(audit["rare_support"], np.zeros(len(episode.query)))
    np.testing.assert_allclose(audit["rare_probability"], .2)


def test_prediction_permutation_and_fresh_release_features(fitted):
    episode, _, gi02, model = fitted
    expected = predict_rare_expert(episode, gi02, model)
    reversed_episode = VisibleAIAEpisode(episode.release.iloc[::-1], episode.background,
                                         episode.query.iloc[::-1])
    np.testing.assert_array_equal(expected[::-1],
                                  predict_rare_expert(reversed_episode, gi02, model))
    old, names, _ = _features(episode, gi02, model["detector"], alpha=32, neighbors=32)
    altered = VisibleAIAEpisode(episode.release.assign(time=0., onset=0), episode.background,
                                episode.query)
    new, new_names, _ = _features(altered, gi02, model["detector"], alpha=32, neighbors=32)
    assert names == new_names
    assert not np.array_equal(old, new)


def test_missing_group_training_is_rejected():
    episode, truth, detector = example()
    with pytest.raises(ValueError, match="at least two"):
        fit_rare_expert([("train", episode, truth.assign(is_rare=0))],
                        {"groups": GroupPrior(), "onset": EventPrior()}, detector)
