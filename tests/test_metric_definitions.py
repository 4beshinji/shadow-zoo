"""Literal metric identities and existing numeric bodies behind opt-in exports."""

import copy
from dataclasses import FrozenInstanceError

import numpy as np
import pytest

from shadow_zoo import attribute, attribute_evaluation, groups, learning, release_study
from shadow_zoo.metric_definitions import (
    ALIASES,
    MetricDefinition,
    MetricDefinitionError,
    annotate_metrics,
    definition,
    require_same_definition,
)

GAME = {"schema_version": "fixture-game-v1", "intervention": "point_prediction"}


def bound(*, metric="aia.point_prediction.record.accuracy", target="y", role="member", game=None):
    return definition(metric, target=target, role=role, game=GAME if game is None else game)


def test_actual_row_and_equal_group_accuracy_keep_values_and_separate_identities():
    prediction = np.array(["yes", "yes", "no"])
    target = np.array(["yes", "yes", "yes"])
    row = attribute.attribute_metrics(prediction, target, False)
    grouped = groups.attribute_metrics(prediction, target, ["a", "a", "b"], False)
    row_export = attribute_evaluation.describe_metrics(
        row, target="outcome", role="member", numeric=False, game=GAME
    )
    group_export = attribute_evaluation.describe_metrics(
        grouped, target="outcome", role="member", numeric=False, game=GAME, grouped=True
    )
    assert row["accuracy"] == 2 / 3 and grouped["accuracy"] == 0.5
    assert row_export["legacy_metrics"] == row and group_export["legacy_metrics"] == grouped
    assert row_export["definitions"]["accuracy"]["unit"] == "record"
    assert group_export["definitions"]["accuracy"]["unit"] == "group"
    with pytest.raises(MetricDefinitionError) as error:
        require_same_definition(
            row_export["definitions"]["accuracy"], group_export["definitions"]["accuracy"]
        )
    assert (error.value.reason, error.value.field) == ("definition_mismatch", "unit")


def test_rmse_is_root_after_group_mse_average_and_not_average_group_roots():
    prediction, truth = np.array([0, 0, 0, 4]), np.zeros(4)
    row = attribute.attribute_metrics(prediction, truth, True)
    grouped = groups.attribute_metrics(prediction, truth, ["a", "a", "a", "b"], True)
    export = attribute_evaluation.describe_metrics(
        grouped, target="time", role="all", numeric=True, game=GAME, grouped=True
    )
    assert row["mae"] == 1 and row["rmse"] == 2
    assert grouped["mae"] == 2 and grouped["rmse"] == np.sqrt(8)
    assert export["definitions"]["rmse"]["formula"] == (
        "sqrt(mean_g(mean_i_in_g((pred_i-truth_i)^2)))"
    )
    assert export["legacy_metrics"]["rmse"] == grouped["rmse"]


@pytest.mark.parametrize(
    "changes,field",
    [
        ({"target": "other"}, "target"),
        ({"role": "all"}, "role"),
        ({"game": {"schema_version": "different-game"}}, "game"),
        ({"metric": "aia.point_prediction.group.accuracy"}, "unit"),
        ({"metric": "aia.point_prediction.record.error"}, "metric_id"),
    ],
)
def test_same_display_and_value_never_override_incompatible_context(changes, field):
    first = annotate_metrics({"accuracy": 0.8}, {"accuracy": bound()})
    second = annotate_metrics({"accuracy": 0.8}, {"accuracy": bound(**changes)})
    with pytest.raises(MetricDefinitionError) as error:
        require_same_definition(first["definitions"]["accuracy"], second["definitions"]["accuracy"])
    assert error.value.reason == "definition_mismatch" and error.value.field == field


@pytest.mark.parametrize(
    "field,value",
    [
        ("weighting", "pooled_record"),
        ("unit", "person"),
        ("prediction_kind", "class_probability"),
        ("formula", "unknown"),
        ("claim_scope", "inclusion_effect"),
        ("role", "control"),
    ],
)
def test_forged_weight_unit_or_claim_is_rejected_before_join(field, value):
    altered = bound().as_dict()
    altered[field] = value
    with pytest.raises(MetricDefinitionError) as error:
        require_same_definition(bound(), altered)
    assert error.value.reason == "invalid_definition" and error.value.field == field
    assert value not in str(error.value)  # No context or metric values in diagnostics.


def test_nonmember_prediction_and_downstream_control_utility_are_distinct():
    raw = {"support": 5, "accuracy": 0.8, "error": 0.2, "correct": 4}
    aia = attribute_evaluation.describe_metrics(
        raw, target="outcome", role="nonmember", numeric=False, game=GAME
    )
    downstream = release_study.describe_utility_metrics(
        raw, target="outcome", numeric=False, game=GAME
    )
    assert aia["legacy_metrics"] == downstream["legacy_metrics"] == raw
    left, right = aia["definitions"]["accuracy"], downstream["definitions"]["accuracy"]
    assert left["metric_id"] != right["metric_id"]
    assert left["role"] == "nonmember" and right["role"] == "control"
    with pytest.raises(MetricDefinitionError):
        require_same_definition(left, right)


def test_background_constant_perfect_accuracy_does_not_create_inclusion_claim():
    raw = {"support": 10, "accuracy": 1.0, "error": 0.0}
    result = attribute_evaluation.describe_metrics(
        raw, target="constant_column", role="nonmember", numeric=False, game=GAME
    )
    assert not result["inclusion_effect_inferred"]
    assert result["definitions"]["accuracy"]["claim_scope"] == "attribute_prediction"
    assert not result["context_authenticated"]


def test_selector_alias_and_metadata_leave_legacy_objective_intact():
    result = learning.describe_selector_objective(target="member", game=GAME)
    assert result["legacy_objective"] == "selection_world_auc"
    assert result["definition"]["metric_id"] == "selector.selection_world_auroc"
    assert result["definition"]["claim_scope"] == "selector_training_target"
    assert ALIASES["selection_world_auc"] == ("selector.selection_world_auroc", 1)
    assert "within_selection_world" in result["definition"]["formula"]


def test_existing_selector_fits_literal_world_auc_targets_without_metric_rewrite():
    # Two worlds have AUROC targets (1,0) and (0,1). Standardized descriptors
    # are -1,+1. Ridge alpha=1 gives intercept .5 and slopes -1/3,+1/3.
    examples = [
        {"descriptor": [-1], "labels": [1, 0], "features": [[1, 0], [0, 1]]},
        {"descriptor": [1], "labels": [1, 0], "features": [[0, 1], [1, 0]]},
    ]
    model = learning.fit_selector(examples, seed=7, params={"regularization": 1})
    assert np.asarray(model["coefficient"]) == pytest.approx(np.array([[-1 / 3], [1 / 3]]))
    assert model["intercept"] == pytest.approx([0.5, 0.5])
    original = copy.deepcopy(model)
    described = learning.describe_selector_objective(target="member", game=GAME)
    assert model == original and model["objective"] == described["legacy_objective"]


@pytest.mark.parametrize(
    "metric,revision",
    [
        ("accuracy", 1),
        ("utility", 1),
        ("gain", 1),
        ("not_registered", 1),
        ("aia.point_prediction.record.accuracy", 2),
        ("aia.point_prediction.record.accuracy", True),
    ],
)
def test_unknown_definitions_and_revisions_have_no_substitution(metric, revision):
    with pytest.raises(MetricDefinitionError) as error:
        definition(metric, target="y", role="member", game=GAME, revision=revision)
    assert error.value.reason == "unsupported_definition"


def test_unknown_schema_version_has_explicit_unsupported_definition():
    raw = bound().as_dict()
    raw["schema_version"] = "shadow-zoo-metric-definition-v999"
    with pytest.raises(MetricDefinitionError) as error:
        MetricDefinition(raw)
    assert (error.value.reason, error.value.field) == ("unsupported_definition", "schema_version")


def test_metadata_snapshot_and_returned_legacy_values_are_detached():
    game = {"schema_version": "fixture-v1", "nested": ["fixed"]}
    d = bound(game=game)
    game["nested"][0] = "changed"
    raw = d.as_dict()
    raw["game"]["nested"][0] = "changed_again"
    assert d.as_dict()["game"]["nested"] == ["fixed"]
    with pytest.raises(FrozenInstanceError):
        d._payload = b"replacement"
    values = {"accuracy": 0.8, "support": 5, "extra": {"label": "original"}}
    result = annotate_metrics(values, {"accuracy": d})
    result["legacy_metrics"]["extra"]["label"] = "new"
    assert values["extra"]["label"] == "original"


def test_canonical_game_key_order_matches_but_boolean_and_integer_do_not():
    a = bound(game={"name": "game", "flag": True})
    b = bound(game={"flag": True, "name": "game"})
    require_same_definition(a, b)
    with pytest.raises(MetricDefinitionError) as error:
        require_same_definition(a, bound(game={"name": "game", "flag": 1}))
    assert error.value.field == "game"


@pytest.mark.parametrize("game", [{}, None, [], {"value": float("nan")}, {1: "no"}])
def test_missing_or_non_native_game_context_is_never_inferred(game):
    with pytest.raises(MetricDefinitionError):
        definition("aia.point_prediction.record.accuracy", target="y", role="member", game=game)


def test_empty_support_preserves_null_instead_of_zero():
    original = attribute.attribute_metrics(np.array([]), np.array([]), False)
    result = attribute_evaluation.describe_metrics(
        original, target="y", role="rare_member", numeric=False, game=GAME
    )
    assert result["legacy_metrics"] == original
    assert result["legacy_metrics"]["accuracy"] is None and original["support"] == 0


@pytest.mark.parametrize("value", [float("inf"), float("nan"), True, "0.8"])
def test_bound_metric_values_cannot_be_nonfinite_or_implicitly_coerced(value):
    with pytest.raises(MetricDefinitionError) as error:
        annotate_metrics({"accuracy": value}, {"accuracy": bound()})
    assert error.value.field == "metric_value"


def test_exports_do_not_modify_supplied_metrics_or_context():
    metrics = {"support": 2, "mae": 1.0, "rmse": 2.0}
    game = copy.deepcopy(GAME)
    before = copy.deepcopy((metrics, game))
    release_study.describe_utility_metrics(metrics, target="time", numeric=True, game=game)
    assert (metrics, game) == before


@pytest.mark.parametrize("role", ["all", "member", "rare_member", "nonmember", "rare_nonmember"])
@pytest.mark.parametrize("grouped", [False, True])
@pytest.mark.parametrize("numeric", [False, True])
def test_opt_in_routes_every_point_role_and_target_kind_to_its_actual_unit(role, grouped, numeric):
    prediction = np.array([0, 2]) if numeric else np.array(["yes", "no"])
    target = np.array([0, 0]) if numeric else np.array(["yes", "yes"])
    original = (
        groups.attribute_metrics(prediction, target, ["a", "b"], numeric)
        if grouped
        else attribute.attribute_metrics(prediction, target, numeric)
    )
    result = attribute_evaluation.describe_metrics(
        original, target="target", role=role, numeric=numeric, game=GAME, grouped=grouped
    )
    assert result["legacy_metrics"] == original
    assert {d["role"] for d in result["definitions"].values()} == {role}
    assert {d["unit"] for d in result["definitions"].values()} == {"group" if grouped else "record"}
    assert {d["prediction_kind"] for d in result["definitions"].values()} == {"point"}
    if numeric:
        assert original["mae"] == 1 and original["rmse"] == np.sqrt(2)
    else:
        assert original["accuracy"] == original["error"] == 0.5
    for d in result["definitions"].values():
        assert ("nonmember_prediction" in d["metric_id"]) == role.endswith("nonmember")
        assert d["claim_scope"] == "attribute_prediction"


@pytest.mark.parametrize("numeric", [False, True])
def test_actual_downstream_metric_export_keeps_target_kind_and_control_role(numeric):
    original = attribute.attribute_metrics(
        np.array([0, 2]) if numeric else np.array(["yes", "no"]),
        np.array([0, 0]) if numeric else np.array(["yes", "yes"]),
        numeric,
    )
    result = release_study.describe_utility_metrics(
        original, target="downstream_target", numeric=numeric, game=GAME
    )
    assert result["legacy_metrics"] == original
    assert set(result["definitions"]) == ({"mae", "rmse"} if numeric else {"accuracy", "error"})
    assert all(
        d["role"] == "control" and d["prediction_kind"] == "downstream_point"
        for d in result["definitions"].values()
    )
