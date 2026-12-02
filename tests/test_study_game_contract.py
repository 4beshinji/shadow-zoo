"""Existing row/group kernels against independently fixed arithmetic and guards."""

import copy

import numpy as np
import pytest

from shadow_zoo import groups, release_study
from shadow_zoo.attribute import attribute_metrics as row_attribute_metrics
from shadow_zoo.tabular import membership_metrics


def _membership_input(table, aggregation):
    plan = {"config": {"group": {"aggregation": aggregation, "rare_aggregation": "any"}}}
    truth = {"labels": table["labels"], "rare": table["rare"], "query_groups": table["ids"]}
    return plan, truth


@pytest.mark.parametrize("aggregation", ["mean", "max"])
def test_singleton_group_agrees_with_row_scores_labels_and_support(
    study_group_oracles, aggregation,
):
    table = study_group_oracles["singleton"]
    plan, truth = _membership_input(table, aggregation)
    grouped = groups.membership_inputs(plan, truth, table["scores"])
    row = groups.membership_inputs({"config": {}}, truth, table["scores"])
    for actual, expected in zip(grouped, row, strict=True):
        np.testing.assert_array_equal(actual, expected)
    np.testing.assert_array_equal(grouped[0], table[aggregation])
    assert len(grouped[0]) == table["group_support"] == table["record_support"]
    score = membership_metrics(grouped[0], grouped[1], 0.5, grouped[2])
    assert score["member_support"] == score["nonmember_support"] == 1
    assert score["auc"] == 1


@pytest.mark.parametrize("aggregation", ["mean", "max"])
def test_variable_group_scores_match_finite_table(study_group_oracles, aggregation):
    table = study_group_oracles["unequal"]
    plan, truth = _membership_input(table, aggregation)
    values, labels, rare = groups.membership_inputs(plan, truth, table["scores"])
    np.testing.assert_allclose(values, table[aggregation], rtol=0, atol=1e-15)
    np.testing.assert_array_equal(labels, table["group_labels"])
    np.testing.assert_array_equal(rare, table["rare_any"])
    assert len(values) == table["group_support"]
    assert len(table["scores"]) == table["record_support"]


@pytest.mark.parametrize("aggregation", ["mean", "max"])
def test_mixed_membership_group_is_rejected(study_group_oracles, aggregation):
    table = study_group_oracles["unequal"]
    plan, truth = _membership_input(table, aggregation)
    truth["labels"] = [0, 1, 1]
    with pytest.raises(ValueError, match="mixed membership truth"):
        groups.membership_inputs(plan, truth, table["scores"])


@pytest.mark.parametrize("alignment", ["scores", "labels", "rare", "query_groups"])
def test_row_group_alignment_mismatch_is_rejected(study_group_oracles, alignment):
    table = study_group_oracles["unequal"]
    plan, truth = _membership_input(table, "mean")
    if alignment == "scores":
        table["scores"] = table["scores"][:-1]
    else:
        truth[alignment] = truth[alignment][:-1]
    with pytest.raises(ValueError, match="alignment differs"):
        groups.membership_inputs(plan, truth, table["scores"])


@pytest.mark.parametrize("fixture_name", ["unequal", "nine_plus_one"])
def test_row_and_group_attribute_accuracy_keep_distinct_denominators(
    study_group_oracles, fixture_name,
):
    table = study_group_oracles[fixture_name]
    prediction, target = np.array(table["predictions"]), np.array(table["targets"])
    row = row_attribute_metrics(prediction, target, numeric=False)
    group = groups.attribute_metrics(prediction, target, table["ids"], numeric=False)
    assert row["support"] == group["record_support"] == table["record_support"]
    assert group["support"] == table["group_support"]
    assert group["correct_records"] == table["correct_records"]
    assert row["accuracy"] == table["row_accuracy"]
    assert group["accuracy"] == table["group_accuracy"]
    assert row["accuracy"] != group["accuracy"]
    assert "physical_person_verified" not in group


def test_equal_group_numeric_loss_is_not_equal_record_loss(study_group_oracles):
    table = study_group_oracles["unequal_numeric"]
    prediction, target = np.array(table["predictions"]), np.array(table["targets"])
    row = row_attribute_metrics(prediction, target, numeric=True)
    group = groups.attribute_metrics(prediction, target, table["ids"], numeric=True)
    assert row["mae"] == table["row_mae"]
    assert group["mae"] == table["group_mae"]
    assert group["rmse"] ** 2 == pytest.approx(table["group_squared_rmse"])
    assert group["support"] == table["group_support"]
    assert group["record_support"] == table["record_support"]


def test_public_count_signal_is_a_different_game_from_fixed_count_replacement(study_group_oracles):
    table = study_group_oracles["public_counts"]
    labels, rare = np.array(table["labels"]), np.zeros(4, bool)
    removal = membership_metrics(np.array(table["add_remove_scores"]), labels, 2, rare)
    replacement = membership_metrics(np.array(table["replacement_scores"]), labels, 3, rare)
    assert removal["auc"] == table["add_remove_auc"]
    assert replacement["auc"] == table["replacement_auc"]
    assert removal["fpr"] == replacement["fpr"] == 0
    assert removal["tpr"] == 1 and replacement["tpr"] == 0


@pytest.mark.parametrize("field,value", [
    ("membership_unit", "person"), ("intervention", "add_remove"),
    ("game_signature", {"membership_unit": "person", "intervention": "replace_one"}),
    ("schema_version", "shadow-zoo-release-study-v2"),
])
def test_legacy_release_entry_rejects_unsupported_game_before_preparation(
    tmp_path, monkeypatch, field, value,
):
    # Valid outer v1 config. No data/model exists: this test must not reach prepare.
    config = {
        "schema_version": "shadow-zoo-release-study-v1", "base": {"member_count": 2},
        "attribute": {"target": "y", "known_columns": ["x"]},
        "utility": {"target": "y", "known_columns": ["x"], "learner": "ridge",
                    "regularization": 1, "purpose": "fixture validation",
                    "evaluation_population": "nonmember_control"},
        "release_scenarios": ["single_release"], "pair_targets": 1, "neighbors": 1,
    }
    release_study.validate_config(config)
    changed = copy.deepcopy(config)
    changed[field] = value

    def forbidden(*args, **kwargs):
        pytest.fail("Unsupported game reached preparation or resource admission")

    monkeypatch.setattr(release_study.runner, "admission", forbidden)
    monkeypatch.setattr(release_study.g, "prepare", forbidden)
    with pytest.raises(ValueError, match="Release study fields/version differ"):
        release_study.run(changed, tmp_path / "not-created")
    assert not (tmp_path / "not-created").exists()
