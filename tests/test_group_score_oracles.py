"""Hand oracles for the existing group-v1 estimands; no sum method is connected."""

from fractions import Fraction

import numpy as np
import pytest

from shadow_zoo import groups, runner
from shadow_zoo.registry import default_registry
from shadow_zoo.tabular import calibrate_threshold, membership_metrics


def _config(aggregation: str, rare_rule: str, task: str = "mia") -> dict:
    """A complete public configuration: aggregation is checked before execution."""
    config = {
        "schema_version": f"shadow-zoo-{task}-group-v1",
        "task": f"release_{task}_group",
        "dataset": {"adapter": "grouped_synthetic", "params": {}},
        "generator": {"adapter": "tabular_controls", "params": {}, "outputs": ["identity"]},
        "attack": {"adapter": f"tabular_{task}", "params": {}, "outputs": ["baseline"]},
        "member_count": 2,
        "background_count": 2,
        "fold_counts": {"fit": 1, "calibration": 1, "evaluation": 1},
        "partition_seed": 0,
        "processing_seed": 1,
        "baseline": "baseline",
        "rare": None,
        "group": {"aggregation": aggregation, "rare_aggregation": rare_rule},
    }
    if task == "mia":
        config["target_fpr"] = 0.1
    else:
        config["attribute"] = {"target": "y", "known_columns": ["x"]}
        config["background_source"] = "episode"
    return config


def _aggregate(a: list[float], b: list[float], aggregation: str, rare_rule: str) -> tuple:
    truth = {
        "query_groups": ["A"] * len(a) + ["B"] * len(b),
        "labels": [1] * len(a) + [0] * len(b),
        "rare": [True] + [False] * (len(a) - 1) + [False] * len(b),
    }
    plan = {"config": _config(aggregation, rare_rule)}
    return groups.membership_inputs(plan, truth, a + b)


@pytest.mark.parametrize("rare_rule", ["any", "all"])
@pytest.mark.parametrize(
    ("a", "b", "aggregation", "expected", "greater"),
    [
        ([0.6], [0.4, 0.4, 0.4], "mean", [0.6, 0.4], True),
        ([0.6], [0.4, 0.4, 0.4], "max", [0.6, 0.4], True),
        ([0.5, 0.5], [0.0, 0.8], "mean", [0.5, 0.4], True),
        ([0.5, 0.5], [0.0, 0.8], "max", [0.5, 0.8], False),
    ],
)
def test_hand_computed_group_rankings(a, b, aggregation, expected, greater, rare_rule):
    scores, labels, _ = _aggregate(a, b, aggregation, rare_rule)
    np.testing.assert_allclose(scores, expected, rtol=0, atol=1e-15)
    np.testing.assert_array_equal(labels, [1, 0])
    assert bool(scores[0] > scores[1]) is greater


def test_sum_reference_has_different_unequal_length_ranking():
    # Exact rational hand arithmetic is test-side only, never an aggregation setting.
    a = [Fraction(3, 5)]
    b = [Fraction(2, 5)] * 3
    assert sum(a) == Fraction(3, 5)
    assert sum(b) == Fraction(6, 5)
    assert sum(a) < sum(b)
    second_a = [Fraction(1, 2), Fraction(1, 2)]
    second_b = [Fraction(0), Fraction(4, 5)]
    assert sum(second_a) == 1
    assert sum(second_b) == Fraction(4, 5)
    assert sum(second_a) > sum(second_b)


@pytest.mark.parametrize("rare_rule", ["any", "all"])
@pytest.mark.parametrize("aggregation", ["mean", "max"])
@pytest.mark.parametrize("shift", [-2.0, 0.0, 0.25, 4.0])
def test_native_score_translation_moves_mean_and_max_by_same_constant(
    aggregation, rare_rule, shift,
):
    a, b = [0.5, 0.5], [0.0, 0.8]
    original, labels, rare = _aggregate(a, b, aggregation, rare_rule)
    shifted, shifted_labels, shifted_rare = _aggregate(
        [x + shift for x in a], [x + shift for x in b], aggregation, rare_rule,
    )
    np.testing.assert_allclose(shifted - original, [shift, shift], rtol=0, atol=1e-15)
    np.testing.assert_array_equal(labels, shifted_labels)
    np.testing.assert_array_equal(rare, shifted_rare)


@pytest.mark.parametrize("shift", [Fraction(-2), Fraction(0), Fraction(1, 4), Fraction(4)])
def test_sum_reference_translation_depends_on_row_count(shift):
    a, b = [Fraction(3, 5)], [Fraction(2, 5)] * 3
    assert sum(x + shift for x in a) - sum(a) == shift
    assert sum(x + shift for x in b) - sum(b) == 3 * shift


@pytest.mark.parametrize("rare_rule", ["any", "all"])
@pytest.mark.parametrize("aggregation", ["mean", "max"])
@pytest.mark.parametrize("copies", [2, 3])
def test_whole_group_row_duplication_preserves_mean_and_max(aggregation, rare_rule, copies):
    a, b = [0.5, 0.5], [0.0, 0.8]
    original, _, _ = _aggregate(a, b, aggregation, rare_rule)
    duplicated, labels, _ = _aggregate(a * copies, b * copies, aggregation, rare_rule)
    np.testing.assert_allclose(duplicated, original, rtol=0, atol=1e-15)
    np.testing.assert_array_equal(labels, [1, 0])


@pytest.mark.parametrize("rare_rule", ["any", "all"])
@pytest.mark.parametrize("aggregation", ["mean", "max"])
def test_group_metadata_uses_first_seen_order_and_declared_rare_rule(aggregation, rare_rule):
    scores, labels, rare = _aggregate([0.5, 0.5], [0.0, 0.8], aggregation, rare_rule)
    assert len(scores) == 2  # One score per declared group, not per source row.
    np.testing.assert_array_equal(labels, [1, 0])
    np.testing.assert_array_equal(rare, [rare_rule == "any", False])


@pytest.mark.parametrize("rare_rule", ["any", "all"])
@pytest.mark.parametrize("aggregation", ["mean", "max"])
def test_public_v1_mia_configuration_accepts_existing_aggregations(aggregation, rare_rule):
    runner.validate_config(_config(aggregation, rare_rule), default_registry())


@pytest.mark.parametrize("task", ["mia", "aia"])
@pytest.mark.parametrize("rare_rule", ["any", "all"])
def test_public_v1_configuration_rejects_sum_before_execution(task, rare_rule):
    # Calling membership_inputs directly bypasses config validation and is not the public entry.
    with pytest.raises(ValueError, match="Group aggregation contract differs"):
        runner.validate_config(_config("sum", rare_rule, task), default_registry())


@pytest.mark.parametrize("rare_rule", ["any", "all"])
@pytest.mark.parametrize("aggregation", ["mean", "max"])
def test_equal_group_scores_remain_tied_and_threshold_equality_is_negative(
    aggregation, rare_rule,
):
    scores, labels, rare = _aggregate([0.5], [0.5, 0.5], aggregation, rare_rule)
    np.testing.assert_array_equal(scores, [0.5, 0.5])
    threshold = calibrate_threshold(np.array([0.5, 0.5]), 0.1)
    metrics = membership_metrics(scores, labels, threshold, rare)
    assert metrics["auc"] == 0.5
    assert metrics["member_positives"] == metrics["nonmember_positives"] == 0


@pytest.mark.parametrize("rare_rule", ["any", "all"])
@pytest.mark.parametrize("aggregation", ["mean", "max"])
def test_empty_query_has_no_invented_group_or_calibration_fallback(aggregation, rare_rule):
    truth = {"query_groups": [], "labels": [], "rare": []}
    result = groups.membership_inputs({"config": _config(aggregation, rare_rule)}, truth, [])
    assert all(array.size == 0 for array in result)
    with pytest.raises(ValueError, match="Invalid calibration scores"):
        calibrate_threshold(result[0], 0.1)


@pytest.mark.parametrize("n", [1, 10])
def test_independent_bernoulli_max_positive_probability_closed_form(n):
    # Independence is a model assumption, not a claim about records of a real person.
    p = Fraction(1, 10)
    positive_probability = 1 - (1 - p) ** n
    expected = Fraction(1, 10) if n == 1 else 1 - Fraction(9, 10) ** 10
    assert positive_probability == expected
    assert float(positive_probability) == pytest.approx(0.1 if n == 1 else 0.6513215599)
