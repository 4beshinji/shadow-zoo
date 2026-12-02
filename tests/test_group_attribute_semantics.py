"""Hand-calculated row-event AIA oracles; artificial group labels only.

Metric expectations are literal arithmetic, independent of production helpers.
The report fixture seals handwritten predictions; it fits no model.
"""

import copy
import math

import numpy as np
import pytest

from shadow_zoo import artifacts as store
from shadow_zoo import attribute_evaluation, groups, runner
from shadow_zoo import group_protocol as gp
from shadow_zoo.attribute import attribute_metrics as row_metrics
from shadow_zoo.contracts import AttributeTask, TableSchema


def _protocol_declaration(task="mia", score="record", aggregation="mean", scope="all_roles"):
    game = {
        "schema_version": "zoo-game-signature-v2",
        "game_id": "hierarchical-canary-" + task,
        "split_unit": "household",
        "split_scope": scope,
        "membership_unit": "person",
        "membership_inclusion": "all_records",
        "score_aggregation_unit": score,
        "independent_cluster_unit": "facility",
        "privacy_unit": "person",
        "intervention": "observational_membership",
        "intervention_unit": "person",
        "cardinality_policy": "fixed_membership_units",
        "count_visibility": "public",
        "donor_law": "not_applicable",
        "query_unit": "record",
        "query_columns": ["x", "y"] if task == "mia" else ["x"],
        "aggregation": aggregation if task == "mia" else "mean_record_loss",
        "weighting": "equal_group_within_fold",
        "metric": "AUROC" if task == "mia" else "MAE",
        "fpr_unit": score if task == "mia" else "not_applicable",
        "target_fpr": 0.1 if task == "mia" else None,
        "fpr_policy": "higher-quantile-strict-gt-v1" if task == "mia" else "not_applicable",
        "identity_scope": "synthetic-only",
        "entity_namespace": "fixture-v2",
        "unknown_reasons": {},
    }
    levels = ["record", "person", "household", "facility"]
    return {
        "schema_version": gp.VERSION,
        "game_signature": game,
        "entity_levels": levels,
        "parent_edges": [
            {"child_level": a, "parent_level": b, "edge_type": "tree_parent"}
            for a, b in zip(levels, levels[1:])
        ],
        "level_namespaces": {level: "fixture-" + level for level in levels},
        "identity_scope": {
            "scope_id": "synthetic-only",
            "entity_namespace": "fixture-v2",
            "issuer": "artificial fixture",
            "canonicalization": "exact",
            "evidence_state": "declared",
            "reason": "",
            "evidence_refs": [],
        },
        "time_scope": {
            "scope_id": "fixture-time",
            "description": "one artificial snapshot",
            "evidence_state": "declared",
            "reason": "",
            "evidence_refs": [],
        },
        "budget_unit": "person",
        "budget_policy": "exact",
    }

@pytest.mark.parametrize("numeric,target,prediction,expected", [
    (True, [0, 10], [0, 0], {"mae": 5, "rmse": math.sqrt(50)}),
    (False, ["x", "y"], ["x", "x"],
     {"accuracy": 0.5, "error": 0.5, "correct_records": 1}),
])
def test_mixed_target_is_row_event_not_entity_invariant(numeric, target, prediction, expected):
    schema = TableSchema(("known", "target"),
                         ("known", "target") if numeric else ("known",),
                         () if numeric else ("target",))
    task = AttributeTask("target", ("known",))
    assert task.query_schema(schema).columns == ("known",)
    actual = groups.attribute_metrics(np.array(prediction), np.array(target), ["a", "a"], numeric)
    assert actual == {"support": 1, "record_support": 2, **expected}
    assert row_metrics(prediction, target, numeric)["support"] == 2


def test_rmse_averages_group_squared_error_before_square_root():
    # Group a MSE=0, group b MSE=16: sqrt((0+16)/2)=sqrt(8).
    actual = groups.attribute_metrics(np.array([0, 0, 0, 4]), np.zeros(4),
                                      ["a", "a", "a", "b"], True)
    assert actual == {"support": 2, "record_support": 4, "mae": 2, "rmse": math.sqrt(8)}
    mean_group_rmse = (0 + 4) / 2
    assert mean_group_rmse == 2
    assert actual["rmse"] != mean_group_rmse
    assert actual["rmse"] != row_metrics([0, 0, 0, 4], [0, 0, 0, 0], True)["rmse"]


@pytest.mark.parametrize("correct_in_first", [3, 9])
def test_correct_records_is_row_count_and_accuracy_is_equal_group(correct_in_first):
    actual = groups.attribute_metrics(np.array(["x"] * correct_in_first + ["y"]),
                                      np.array(["x"] * (correct_in_first + 1)),
                                      ["a"] * correct_in_first + ["b"], False)
    assert actual == {"support": 2, "record_support": correct_in_first + 1,
                      "correct_records": correct_in_first, "accuracy": 0.5, "error": 0.5}
    assert actual["accuracy"] != actual["correct_records"] / actual["record_support"]


@pytest.mark.parametrize("numeric", [True, False])
def test_no_supported_group_has_null_loss_without_substitution(numeric):
    actual = groups.attribute_metrics(np.array([]), np.array([]), [], numeric)
    expected = {"mae": None, "rmse": None} if numeric else {
        "correct_records": 0, "accuracy": None, "error": None}
    assert actual == {"support": 0, "record_support": 0, **expected}


@pytest.mark.parametrize("ids,prediction,target", [
    (["a"], [0, 0], [0, 10]), (["a", "a"], [0], [0, 10]),
])
def test_alignment_error_has_no_repair_or_fallback(ids, prediction, target):
    with pytest.raises(ValueError, match="alignment differs"):
        groups.attribute_metrics(np.array(prediction), np.array(target), ids, True)


def test_tied_categorical_predictions_are_independent_row_comparisons():
    # There is no majority vote, target reducer or tie breaker in this game.
    assert groups.attribute_metrics(np.array(["x", "y"]), np.array(["y", "x"]),
                                   ["a", "a"], False) == {
        "support": 1, "record_support": 2, "correct_records": 0,
        "accuracy": 0.0, "error": 1.0,
    }


def _sealed_fixture(root, *, numeric, version, rare_rule="any"):
    root.mkdir(exist_ok=True)
    targets = [0, 10, 0, 10] if numeric else ["x", "y", "x", "y"]
    predictions = [0, 0, 0, 0] if numeric else ["x"] * 4
    query_ids = ["m0", "m1", "n0", "n1"]
    truth = {"labels": [1, 1, 0, 0], "rare": [True, False, False, False],
             "targets": targets, "query_ids": query_ids,
             "query_groups": ["a", "a", "b", "b"]}
    truth_ref = runner._save(root, "truth.json", truth)
    prediction_ref = runner._save(root, "prediction.json", {
        "query_ids": query_ids, "predictions": {"fixture": predictions}})
    group = {"aggregation": "mean_record_loss", "rare_aggregation": rare_rule}
    config = {"schema_version": version, "task": "release_aia_group",
              "attribute": {"target": "y", "known_columns": ["x"]},
              "group": group, "generator": {"outputs": ["fixture"]},
              "attack": {"outputs": ["fixture"]}, "baseline": "fixture",
              "member_count": 1, "fold_counts": {"evaluation": 1}}
    episode = {"id": "eval", "split": "evaluation", "fold": 0,
               "leaves": [None, None, None, truth_ref], "query_ids": query_ids,
               "source_ids": query_ids, "source_groups": ["a", "b"]}
    plan = {"config": config, "schema": {"numeric": ["x", "y"] if numeric else ["x"]},
            "episodes": [episode], "membership_unit": "person",
            "custody": {"group_identity_scope": "synthetic-only"},
            "information_budget": {"query_target_visible": False, "query_columns": ["x"]},
            "isolation": "fixture_no_worker"}
    record = {"episode": "eval", "family": "fixture", "prediction": prediction_ref}
    seal = {"records": [record]}
    pred_seal = runner._seal(root, "predict-seal.json", seal)
    # _seal returns the value's reference; calibration binds actual on-disk bytes.
    assert pred_seal == store.reference(root / "predict-seal.json", root)
    runner._seal(root, "calibration-seal.json", {
        "prediction_seal": pred_seal, "primary_loss": "mae" if numeric else "error",
        "fit_selected": "fixture"})
    plan_ref = runner._save(root, "plan.lock.json", {"fixture_only": True})
    runner._save(root, "plan.anchor.json", plan_ref)
    if version in gp.CONFIG_VERSIONS:
        declaration = _protocol_declaration(task="aia", score="person")
        declaration["game_signature"]["metric"] = "MAE" if numeric else "error"
        protocol = gp.GroupProtocolV2(declaration)
        config.update(group_protocol=protocol.as_dict(), allocation={"max_states": 1})
        schema = TableSchema(("x", "y"), ("x", "y") if numeric else ("x",),
                             () if numeric else ("y",))
        gp.validate_setting(config, schema)
        slots = []
        for arm, start, group_id in (("member", 0, "a"), ("control", 2, "b")):
            slots.append({"role": "evaluation", "fold": 0, "arm": arm,
                          "requested": 1, "achieved": 1,
                          "unit_support": {"record": 2, "person": 1,
                                           "household": 1, "facility": 1},
                          "rows": [{"level_ids": {"record": query_ids[i], "person": group_id,
                                                  "household": "h-" + group_id,
                                                  "facility": "f-" + group_id}}
                                   for i in (start, start + 1)]})
        assignment_ref = runner._save(root, "assignment.json", {
            "protocol_sha256": protocol.sha256, "dataset_sha256": "d" * 64, "slots": slots})
        plan.update(group_protocol=protocol.as_dict(), group_protocol_sha256=protocol.sha256,
                    group_assignment=assignment_ref,
                    group_assignment_sha256=assignment_ref["sha256"],
                    dataset_sha256="d" * 64)
    return plan, seal, record


@pytest.mark.parametrize("numeric", [True, False])
@pytest.mark.parametrize("rare_rule", ["any", "all"])
def test_v1_role_metrics_accept_mixed_targets_and_respect_declared_rare_rule(
    tmp_path, numeric, rare_rule,
):
    plan, _, record = _sealed_fixture(tmp_path, numeric=numeric,
                                     version="shadow-zoo-aia-group-v1", rare_rule=rare_rule)
    before = copy.deepcopy(plan)
    actual = attribute_evaluation._metrics(tmp_path, plan, record)["fixture"]
    loss = {"mae": 5, "rmse": math.sqrt(50)} if numeric else {
        "correct_records": 1, "accuracy": 0.5, "error": 0.5}
    for role in ("member", "nonmember"):
        assert actual[role] == {"support": 1, "record_support": 2, **loss}
    assert actual["rare_nonmember"]["support"] == 0
    assert actual["rare_nonmember"]["record_support"] == 0
    assert actual["rare_member"]["support"] == (1 if rare_rule == "any" else 0)
    assert actual["rare_member"]["record_support"] == (2 if rare_rule == "any" else 0)
    assert plan == before


@pytest.mark.parametrize("numeric", [True, False])
@pytest.mark.parametrize("version", ["shadow-zoo-aia-group-v1", "shadow-zoo-aia-group-v2"])
def test_sealed_report_declares_v2_row_event_and_preserves_v1_fields(tmp_path, numeric, version):
    plan, seal, _ = _sealed_fixture(tmp_path, numeric=numeric, version=version)
    report = attribute_evaluation.score(tmp_path, plan, seal)
    metadata = report["group_evaluation"]
    if version == "shadow-zoo-aia-group-v2":
        assert metadata["target_semantics"] == "row_event"
        assert metadata["loss_weighting"] == "equal_group_mean_row"
        # Shared metadata remains generic; MIA and v1 did not acquire AIA labels.
        generic = gp.report_metadata(tmp_path, plan)
        assert generic["loss_weighting"] == "equal_group_weight_within_fold"
        assert "target_semantics" not in generic
        assert metadata["identity_authenticity_established"] is False
    else:
        assert metadata == {"unit": "person", "policy": plan["config"]["group"],
                            "identity_scope": "synthetic-only", "used_disjoint_groups": 2,
                            "unique_evaluation_query_groups": 2,
                            "loss_weighting": "equal_group_weight_within_fold"}
    assert report["summaries"][0]["mean_loss"] == (5 if numeric else 0.5)
    assert report["summaries"][0]["support"] == 1
    assert report["utility"]["summaries"][0]["mean_loss"] == (5 if numeric else 0.5)
    rows = store.verified_json(tmp_path, report["metrics"])
    assert rows[0]["member"]["record_support"] == 2
    assert report["physical_people_identity_verified"] is False
    assert report["independent_population_draws"] is False
    assert report["formal_privacy_guarantee"] is None
    # Existing report/anchor is read and verified without rewriting it on resume.
    sealed = {p.name: p.read_bytes() for p in tmp_path.iterdir() if p.is_file()}
    assert attribute_evaluation.score(tmp_path, plan, seal) == report
    assert {p.name: p.read_bytes() for p in tmp_path.iterdir() if p.is_file()} == sealed
