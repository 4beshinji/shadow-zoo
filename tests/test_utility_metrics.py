"""Literal S01-W01 numerical oracles and independent backend boundary fixtures."""

import copy
import math

import numpy as np
import pytest
from shadow_zoo.aia_evaluation import categorical_raw_log_loss_v2
from shadow_zoo.methods.common.attribute_prediction import (
    AttributePredictionBatchV2,
    prediction_digest,
)
from shadow_zoo.methods.common.prediction_metrics import (
    CLASS_IDS,
    METRIC_DEFINITIONS,
    POINT_IDS,
    classification_metrics,
    point_metrics,
    read_prediction_descriptor,
    statistic_metric,
)
from shadow_zoo.methods.utility import metrics
from shadow_zoo.methods.utility.learners import fit_linear, predict_linear

HASH = "a" * 64


def descriptor(n, *, axis=None, observed=None, kind="class_probability", game="utility"):
    axis = [0, 1] if axis is None and kind != "point" else axis
    identifiers = [f"opaque-{i}" for i in range(n)]
    return {
        "schema_version": "prediction-metric-descriptor-v1", "game_id": game,
        "task_id": f"{game}.toy", "target": "y", "known_columns": ["x"],
        "arm": "S" if game == "utility" else "reference_B",
        "fit_roles": ["S_train"] if game == "utility" else ["B"], "query_ids": identifiers,
        "query_order_hash": prediction_digest(identifiers), "unit": "toy_unit",
        "output_kind": kind, "class_axis": axis,
        "positive_class": 1 if axis == [0, 1] else None,
        "observed_fit_classes": (axis if observed is None else observed),
        "universe_source": None if kind == "point" else {
            "kind": "public_schema", "role": "public_schema_metadata", "source_sha256": HASH},
        "decision_rule": "none" if kind == "point" else "argmax_first_in_U",
        "probability_atol": 1e-12, "clip_policy": "loss_only_eps_1e-15_raw_predictions_unchanged",
        "model_sha256": HASH,
    }


def score(payload, truth, binding=None):
    binding = descriptor(len(truth)) if binding is None else binding
    return classification_metrics(payload, truth, descriptor=binding, expected=binding)


def values(rows):
    return {row["metric_id"]: row["value"] for row in rows}


def block(X, y, role="S_train"):
    return {"role": role, "source_sha256": HASH, "X": X, "y": y}


def fit(blocks, **kwargs):
    return fit_linear(blocks, task_id="utility.toy", target="y", feature_names=["x"],
                      arm="S", unit="toy_unit", **kwargs)


def universe_source():
    return {"kind": "public_schema", "role": "public_schema_metadata", "source_sha256": HASH}


def test_authoritative_ids_units_directions_and_single_body():
    assert len(METRIC_DEFINITIONS) == 11
    assert METRIC_DEFINITIONS[CLASS_IDS[1]]["direction"] == "maximize"
    assert METRIC_DEFINITIONS[CLASS_IDS[4]]["unit_rule"] == "nat"
    assert metrics.classification_metrics is classification_metrics
    assert metrics.point_metrics is point_metrics
    assert metrics.statistic_metric is statistic_metric


def test_original_regression_and_probability_oracles():
    binding = descriptor(2, kind="point")
    rows = point_metrics([1, 1], [0, 2], descriptor=binding, expected=binding)
    assert values(rows) == {POINT_IDS[0]: 1.0, POINT_IDS[1]: 1.0}
    assert all(row["scored_support"] == 2 and row["unit"] == "toy_unit" for row in rows)
    rows = score([[0.25, 0.75]], [1])
    result = values(rows)
    assert result[CLASS_IDS[2]] == 0.0625
    assert result[CLASS_IDS[3]] == 0.125
    assert result[CLASS_IDS[4]] == pytest.approx(-math.log(0.75))


@pytest.mark.parametrize("payload,reason", [
    ([[0.6, 0.6]], "sum"), ([[-0.1, 1.1]], "[0,1]"),
    ([[float("nan"), 1]], "finite"), ([[float("inf"), 0]], "finite"),
    ([[0.5, 0.500000000005]], "sum"), ([[0.5]], "shape"),
    ([[True, False]], "nonboolean"), ([["0", "1"]], "numeric"),
])
def test_invalid_probability_before_any_loss(payload, reason):
    rows = score(payload, [1])
    assert all(row["status"] == "invalid_prediction" and row["value"] is None and
               row["scored_support"] == 0 and row["total_support"] == 1 for row in rows)
    assert reason in rows[0]["reason"]


def test_absolute_tolerance_accepts_raw_values_without_normalization():
    payload = [[0.5, 0.5000000000005]]
    preserved = copy.deepcopy(payload)
    rows = score(payload, [1])
    assert all(row["status"] == "finite" for row in rows)
    assert values(rows)[CLASS_IDS[2]] == (payload[0][1] - 1) ** 2
    assert payload == preserved


def test_axis_mismatch_against_independently_held_expected_is_rejected():
    expected = descriptor(1)
    actual = copy.deepcopy(expected)
    actual["class_axis"] = [1, 0]
    rows = classification_metrics([[0.75, 0.25]], [1], descriptor=actual, expected=expected)
    assert all(row["status"] == "invalid_prediction" for row in rows)
    # Altered values with the same declared axis are different valid predictions;
    # metadata cannot discover a caller lying about unseen column semantics.
    assert score([[0.75, 0.25]], [1])[0]["status"] == "finite"


def test_tie_uses_first_declared_U_and_typed_classes_remain_distinct():
    binding = descriptor(1, axis=["z", "a"])
    rows = score([[0.5, 0.5]], ["z"], binding)
    assert values(rows)[CLASS_IDS[1]] == 1
    binding = descriptor(2, axis=[1, 1.0])
    rows = score([[1, 0], [0, 1]], [1, 1.0], binding)
    assert values(rows)[CLASS_IDS[1]] == 1
    invalid = descriptor(1, axis=[True, 1])
    with pytest.raises(ValueError, match="typed"):
        read_prediction_descriptor(invalid, expected=invalid)


@pytest.mark.parametrize("axis,observed,truth,in_u,unknown,unseen", [
    ([0, 1], [0], [1], 1, 0, 1),
    ([0], [0], [1], 0, 1, 0),
    ([0, 1], [0, 1], [0, 2], 1, 1, 0),
])
def test_fit_unseen_and_unknown_truth_are_different(axis, observed, truth, in_u, unknown, unseen):
    binding = descriptor(len(truth), axis=axis, observed=observed)
    payload = [[1] + [0] * (len(axis) - 1) for _ in truth]
    rows = score(payload, truth, binding)
    for row in rows:
        assert row["total_support"] == len(truth)
        assert row["in_universe_support"] == in_u
        assert row["unknown_truth_support"] == unknown
        assert row["fit_unseen_in_universe_support"] == unseen
        if unknown:
            assert row["status"] == "truth_outside_declared_universe"
            assert row["value"] is None and row["scored_support"] == 0
    if not unknown:
        assert values(rows)[CLASS_IDS[1]] == 0
        assert values(rows)[CLASS_IDS[2]] == 1
        assert values(rows)[CLASS_IDS[4]] == pytest.approx(-math.log(1e-15))


def test_hard_only_and_singleton_and_empty():
    binding = descriptor(2, kind="hard_label")
    rows = score([1, 0], [1, 1], binding)
    assert values(rows)[CLASS_IDS[0]] == values(rows)[CLASS_IDS[1]] == 0.5
    assert all(row["status"] == "probability_required" and row["scored_support"] == 0
               for row in rows[2:])
    binding = descriptor(1, axis=[0])
    rows = score([[1]], [0], binding)
    assert values(rows)[CLASS_IDS[1]] == 1
    assert all(row["status"] == "degenerate_class_universe" for row in rows[2:])
    rows = score([], [], descriptor(0))
    assert all(row["status"] == "empty_support" and row["value"] is None and
               row["total_support"] == row["scored_support"] == 0 for row in rows)
    rows = score([2], [0], descriptor(1, kind="hard_label"))
    assert all(row["status"] == "invalid_prediction" for row in rows)


def test_shared_reader_keeps_distinct_AIA_and_utility_game_bindings():
    u, a = descriptor(1), descriptor(1, game="aia")
    assert read_prediction_descriptor(a, expected=a)["game_id"] == "aia"
    assert read_prediction_descriptor(u, expected=u)["game_id"] == "utility"
    with pytest.raises(ValueError, match="expected"):
        read_prediction_descriptor(a, expected=u)
    assert [row["status"] for row in score([[0, 1]], [1], u)] == [
        row["status"] for row in score([[0, 1]], [1], a)]


def test_distribution_and_dependence_are_separate_original_numerical_oracles():
    t, s = [[0, 0], [1, 1]], [[0, 1], [1, 0]]
    frequency = statistic_metric("frequency_l1", [row[0] for row in s],
                                 [row[0] for row in t], task_id="distribution.x", unit="x",
                                 universe=[0, 1, 2])
    covariance = statistic_metric("covariance_abs_gap", s, t, task_id="dependence.xy", unit="x*y")
    interaction = statistic_metric("interaction_abs_gap", s, t, task_id="interaction.xy",
                                  unit="x*y", interaction="x*y")
    quantile = statistic_metric("quantile_abs_gap", [0, 1, 1, 2], [0, 0, 2, 2],
                               task_id="distribution.x", unit="x", q=0.5)
    assert frequency["value"] == 0
    assert covariance["value"] == interaction["value"] == 0.5
    assert quantile["value"] == 1
    assert len({row["metric_id"] for row in [frequency, covariance, interaction, quantile]}) == 4
    assert covariance["sample_support"] == covariance["truth_support"] == 2


@pytest.mark.parametrize("kind,s,t,kwargs", [
    ("frequency_l1", [0, 2], [0], {"universe": [0, 1]}),
    ("quantile_abs_gap", [float("nan")], [0], {"q": 0.5}),
    ("covariance_abs_gap", [[1]], [[1, 2]], {}),
    ("interaction_abs_gap", [[1, float("inf")]], [[1, 2]], {"interaction": "x*y"}),
])
def test_statistic_invalid_rows_not_silently_dropped(kind, s, t, kwargs):
    row = statistic_metric(kind, s, t, task_id="stat", unit="declared", **kwargs)
    assert row["status"] == "invalid_input" and row["value"] is None
    assert row["sample_support"] == len(s) and row["truth_support"] == len(t)
    assert row["scored_sample_support"] == row["scored_truth_support"] == 0


def test_quantile_inverse_endpoint_and_empty_support():
    row = statistic_metric("quantile_abs_gap", [0, 1], [0, 2], task_id="quantile", unit="x", q=1)
    assert row["value"] == 1
    row = statistic_metric("frequency_l1", [], [0], task_id="frequency", unit="x", universe=[0])
    assert row["status"] == "empty_support" and row["value"] is None
    with pytest.raises(ValueError, match="0 < q"):
        statistic_metric("quantile_abs_gap", [0], [0], task_id="q", unit="x", q=0)


@pytest.mark.parametrize("alpha,expected", [(0.0, [0.0, 1.0, 2.0]),
                                           (1.0, [1 / 3, 1.0, 5 / 3])])
def test_ridge_hand_solution_saved_S_only_preprocessing_and_no_query_refit(alpha, expected):
    model = fit([block([[0], [2]], [0, 2])], task_type="regression", alpha=alpha)
    state = model.as_dict()
    assert state["preprocessing"]["mean"] == [1.0]
    assert state["preprocessing"]["scale"] == [1.0]
    assert state["fit_roles"] == ["S_train"]
    before = model.sha256
    result = predict_linear(model, [[0], [1], [2]], feature_names=["x"], query_ids=["a", "b", "c"])
    assert result.as_dict()["payload"] == pytest.approx(expected, abs=1e-12)
    permuted = predict_linear(model, [[2], [0]], feature_names=["x"], query_ids=["c", "a"])
    assert permuted.as_dict()["payload"] == pytest.approx([expected[2], expected[0]], abs=1e-12)
    assert model.sha256 == before
    assert predict_linear(model, np.empty((0, 1)), feature_names=["x"], query_ids=[]).as_dict()[
        "payload"] == []
    with pytest.raises(ValueError, match="ordered feature"):
        predict_linear(model, [[0]], feature_names=["other"], query_ids=["a"])


def test_logistic_symmetric_hand_stationarity_not_backend_self_comparison():
    model = fit([block([[-1], [1]], [0, 1])], task_type="classification",
                class_axis=[0, 1], universe_source=universe_source(), positive_class=1, C=1.0)
    # For C=1,n=2: derivative sum-loss + w is w - 2/(1+exp(w)).
    lo, hi = 0.0, 2.0
    for _ in range(80):
        mid = (lo + hi) / 2
        if mid - 2 / (1 + math.exp(mid)) < 0:
            lo = mid
        else:
            hi = mid
    w = (lo + hi) / 2
    rows = predict_linear(model, [[-1], [0], [1]], feature_names=["x"],
                          query_ids=["a", "b", "c"]).as_dict()["payload"]
    assert np.asarray(rows)[:, 1] == pytest.approx(
        [1 / (1 + math.exp(w)), 0.5, 1 / (1 + math.exp(-w))], abs=2e-4)


def test_logistic_constant_features_unseen_columns_and_U_order_ties():
    model = fit([block([[7], [7]], ["z", "a"])], task_type="classification",
                class_axis=["z", "unseen", "a"], universe_source=universe_source())
    state = model.as_dict()
    assert state["preprocessing"]["constant_features"] == [True]
    assert state["observed_fit_classes"] == ["z", "a"]
    result = predict_linear(model, [[7]], feature_names=["x"], query_ids=["q"]).as_dict()
    assert result["payload"] == [[0.5, 0.0, 0.5]]
    assert result["provenance"]["backend_classes_indices"] == [0, 2]
    assert predict_linear(model, [[7]], feature_names=["x"], query_ids=["q"],
                          output_kind="hard_label").as_dict()["payload"] == ["z"]


def test_single_class_mandated_fallback_even_without_feature_columns():
    model = fit_linear([block([[], []], [0, 0])], task_id="utility.singleton", target="y",
                       feature_names=[], arm="S", unit="class", task_type="classification",
                       class_axis=[0, 1], universe_source=universe_source(), positive_class=1)
    assert model.as_dict()["single_class_fallback"] is True
    result = predict_linear(model, [[]], feature_names=[], query_ids=["q"]).as_dict()
    assert result["payload"] == [[1.0, 0.0]]
    rows = classification_metrics(result["payload"], [1], descriptor=result["descriptor"],
                                  expected=result["descriptor"])
    assert values(rows)[CLASS_IDS[2]] == 1 and rows[0]["fit_unseen_in_universe_support"] == 1


@pytest.mark.parametrize("role", ["B", "T.truth", "T.X", "S_validation"])
def test_S_only_fit_refuses_other_roles(role):
    with pytest.raises(ValueError, match="role"):
        fit([block([[0]], [0], role)], task_type="regression")


@pytest.mark.parametrize("arm,roles", [("B", ["B"]), ("B+S", ["B", "S_train"]),
                                      ("real-train", ["real_train"])])
def test_other_permitted_arms_use_explicit_complete_fit_roles(arm, roles):
    blocks = [block([[0], [2]], [0, 2], role) for role in roles]
    model = fit_linear(blocks, task_id="utility.roles", target="y", feature_names=["x"],
                       arm=arm, unit="y", task_type="regression")
    assert model.as_dict()["fit_roles"] == roles
    assert [source["role"] for source in model.as_dict()["fit_sources"]] == roles


def test_empty_training_zero_feature_and_nonfinite_fail_without_another_algorithm():
    for blocks in ([block(np.empty((0, 1)), [])], [block([[float("nan")]], [0])]):
        with pytest.raises(ValueError):
            fit(blocks, task_type="regression")
    with pytest.raises(ValueError, match="zero-feature"):
        fit_linear([block([[]], [0])], task_id="empty.X", target="y", feature_names=[],
                   arm="S", unit="y", task_type="regression")
    with pytest.raises(ValueError, match="overlaps"):
        fit_linear([block([[0]], [0])], task_id="overlap", target="y", feature_names=["y"],
                   arm="S", unit="y", task_type="regression")


def test_fit_derived_universe_cannot_silently_add_classes_or_wrong_source():
    refs = [{"role": "S_train", "source_sha256": HASH}]
    source = {"kind": "permitted_fit", "role": "permitted_fit_inputs",
              "input_refs": refs, "source_sha256": prediction_digest(refs)}
    model = fit([block([[0]], [0])], task_type="classification", class_axis=[0],
                universe_source=source)
    assert model.as_dict()["class_axis"] == [0]
    with pytest.raises(ValueError, match="observed"):
        fit([block([[0]], [0])], task_type="classification", class_axis=[0, 1],
            universe_source=source)
    with pytest.raises(ValueError, match="evaluation truth"):
        fit([block([[0]], [0])], task_type="classification", class_axis=[0],
            universe_source={**source, "input_refs": [{"role": "T.truth", "source_sha256": HASH}]})


def test_live_backend_mutation_is_detected_and_metadata_is_detached():
    model = fit([block([[0], [2]], [0, 2])], task_type="regression")
    detached = model.as_dict()
    detached["preprocessing"]["mean"][0] = 999
    assert model.as_dict()["preprocessing"]["mean"] == [1.0]
    model._estimator.coef_[0] += 1
    with pytest.raises(ValueError, match="mutated"):
        predict_linear(model, [[0]], feature_names=["x"], query_ids=["q"])


def test_existing_AIA_raw_loss_keeps_infinity_unknown_and_finite_results():
    expected = {"target": "y", "known_columns": ["x"], "unit": "class",
                "domain": {"kind": "category", "values": [0, 1]},
                "output_scale": "probability", "ontology_sha256": HASH,
                "class_order": ["zero", "one"]}
    batch = AttributePredictionBatchV2({
        "schema_version": "attribute-prediction-batch-v2", "tag": "categorical_probability",
        **expected, "query_ids": ["q0", "q1", "q2"],
        "origin": {"kind": "public_schema_metadata", "source_sha256": HASH,
                   "setting_sha256": HASH}, "payload": [[1, 0], [0.25, 0.75], [1, 0]],
    }, expected=expected)
    results = categorical_raw_log_loss_v2(batch, {"q0": 1, "q1": 1, "q2": 2})
    assert [result.status for result in results] == ["positive_infinity", "finite", "unknown_class"]
    assert results[1].value == -math.log(0.75)
    assert all(result.support == 1 for result in results)


def test_convergence_failure_publishes_no_replacement_learner(monkeypatch):
    from sklearn.exceptions import ConvergenceWarning
    from sklearn.linear_model import LogisticRegression

    def no_convergence(self, X, y):
        raise ConvergenceWarning("literal controlled convergence failure")

    monkeypatch.setattr(LogisticRegression, "fit", no_convergence)
    with pytest.raises(ValueError, match="no model published"):
        fit([block([[-1], [1]], [0, 1])], task_type="classification",
            class_axis=[0, 1], universe_source=universe_source(), positive_class=1)


def test_multinomial_backend_balanced_constant_reference_and_unhalved_brier():
    model = fit([block([[4], [4], [4]], ["z", "a", "m"])], task_type="classification",
                class_axis=["z", "a", "m"], universe_source=universe_source())
    result = predict_linear(model, [[4]], feature_names=["x"], query_ids=["q"]).as_dict()
    assert result["payload"][0] == pytest.approx([1 / 3, 1 / 3, 1 / 3], abs=1e-15)
    rows = classification_metrics(result["payload"], ["a"], descriptor=result["descriptor"],
                                  expected=result["descriptor"])
    assert values(rows)[CLASS_IDS[3]] == pytest.approx(2 / 3)
    assert values(rows)[CLASS_IDS[4]] == pytest.approx(math.log(3))
    assert rows[2]["status"] == "binary_positive_class_required"


def test_quantile_uses_exact_supplied_binary64_q_at_rounded_product_boundary():
    # q is just above 1/3. Floating 3*q rounds to 1; exact rank is 2.
    q = float.fromhex("0x1.5555555555556p-2")
    row = statistic_metric("quantile_abs_gap", [0, 10, 20], [0, 0, 0],
                           task_id="quantile.exact.q", unit="x", q=q)
    assert row["value"] == 10
    assert row["sample_support"] == row["truth_support"] == 3
