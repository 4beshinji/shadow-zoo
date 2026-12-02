"""Literal role/pairing/capture fixtures for the project-original U03 protocol."""

import copy
import hashlib

import pytest

from shadow_zoo.change_protocol import (
    RNG_WARNING,
    VERSION,
    ChangeProtocolError,
    ChangeRecord,
    metric_identity,
    plan_contrast,
    require_same_estimand,
    seal_predictions,
)
from shadow_zoo.hypothesis_workflow import HypothesisSpec

H = "a" * 64
ORDER_HASH = "b" * 64
J = "c" * 64


def hypothesis():
    return HypothesisSpec(
        {
            "schema_version": "shadow-zoo-hypothesis-workflow-v1",
            "hypothesis_id": "h1",
            "parent_hypothesis_ids": [],
            "game": {"id": "MIA", "definition": "balanced fixed tournament membership game"},
            "estimand": {"id": "paired-MIA", "definition": "child-parent metric difference"},
            "baseline": {"id": "parent", "reference_sha256": H},
            "visible_inputs": [{"role": "release", "contract_sha256": H}],
            "roles": {
                k: {"definition": k, "contract_sha256": H}
                for k in ("fit", "selection", "calibration", "confirmation")
            },
            "falsifier": "not improved on the declared confirmation metric",
        }
    )


def game(task="MIA", unit="row", estimand="membership_inference"):
    return {"task": task, "unit": unit, "estimand": estimand, "definition": "fixed game v1"}


def metric():
    return {
        "semantic_id": "auroc",
        "game": game(),
        "target": "membership",
        "role": "confirmation",
        "unit": "row",
        "weighting": "equal positive-negative pair",
        "scale": "probability",
        "formula": "P(pos>neg)+0.5*P(pos=neg)",
        "direction": "higher_is_better",
    }


def utility_metric():
    m = metric()
    m.update(
        semantic_id="downstream_accuracy",
        game=game("downstream", "row", "downstream_utility"),
        target="declared control task",
        role="control",
        formula="mean(pred=truth)",
        weighting="equal row",
    )
    return m


def arm(identity):
    return {
        "arm_id": identity,
        "components": {
            k: {
                "method_id": k + "0",
                "source_sha256": H,
                "dependency_sha256": ORDER_HASH,
                "settings": {"numeric": 1, "category": "x", "NA": None, "columns": ["x"]},
                "interface": {
                    "input_contract_sha256": H,
                    "prediction_scale": "native-score",
                    "ties": "half credit",
                    "fallback": "explicit error",
                    "fit_roles": ["fit"],
                    "predict_roles": ["query"],
                },
            }
            for k in ("attack", "generator", "defense")
        },
        "game": game(),
        "visible_inputs": {"release": H, "background": H, "query": H},
        "calibration_contract": {
            "id": "identity-v1",
            "source_sha256": H,
            "settings": {},
            "input_contract_sha256": ORDER_HASH,
        },
        "artifacts": {
            k: {"sha256": H, "order_sha256": ORDER_HASH, "rows": 2}
            for k in ("member", "background", "query", "release")
        },
        "seeds": {"split": 7, "processing": {k: 9 for k in ("attack", "generator", "defense")}},
        "rng_mapping": {
            k: {
                "algorithm": "PCG64",
                "stream_id": k + "/episode1",
                "seed": 9,
                "correspondence_key": k + "/episode1",
            }
            for k in ("attack", "generator", "defense")
        },
    }


def record(side="attack", *, utility=False):
    hyp = hypothesis()
    value = {
        "schema_version": VERSION,
        "change_id": "change1",
        "hypothesis_ref": {"hypothesis_id": "h1", "spec_sha256": hyp.sha256},
        "parent": arm("parent"),
        "child": arm("child"),
        "changed_sides": [side],
        "changes": [
            {
                "kind": "feature",
                "symbols": ["predict.features"],
                "expected_action": "test the added column",
                "details": {
                    "before": ["x"],
                    "after": ["x", "y"],
                    "NA": "explicit missing category",
                    "fit_statistics_role": "fit",
                },
            }
        ],
        "expected_action": "paired hypothesis",
        "baseline_reason": "declared parent baseline",
        "comparison": {"kind": "single", "ablation": None},
        "metrics": {"privacy": [metric()], "utility": [utility_metric()] if utility else []},
    }
    value["child"]["components"][side]["settings"]["columns"].append("y")
    return value


def typed(value):
    return ChangeRecord(value, hypothesis=hypothesis())


def plan(value=None):
    return plan_contrast(typed(record() if value is None else value))


def sealed(value=None):
    return seal_predictions(plan(value), {"parent": b"0.1\n0.4\n", "child": b"0.2\n0.8\n"})


def assert_rejected(value, code):
    with pytest.raises(ChangeProtocolError) as error:
        plan(value)
    assert error.value.code == code


def test_attack_literal_fixed_conditions_and_immutable_snapshots():
    value = record()
    contract = typed(value)
    before = contract.sha256
    value["child"]["components"]["attack"]["settings"]["columns"].append("z")
    assert contract.sha256 == before
    planned = plan_contrast(contract)
    assert planned.as_dict()["fixed_artifacts"] == ["release", "background", "query"]
    assert planned.as_dict()["release_is_treatment"] is False
    detached = planned.as_dict()
    detached["record"]["baseline_reason"] = "changed"
    assert planned.as_dict()["record"]["baseline_reason"] == "declared parent baseline"


@pytest.mark.parametrize("role", ["release", "background", "query"])
@pytest.mark.parametrize("field,replacement", [("sha256", J), ("order_sha256", J), ("rows", 3)])
def test_attack_fixed_hash_order_and_row_count(role, field, replacement):
    value = record()
    value["child"]["artifacts"][role][field] = replacement
    assert_rejected(value, "paired_artifact_differs")


@pytest.mark.parametrize("side", ["generator", "defense"])
def test_release_difference_is_accepted_as_treatment(side):
    value = record(side)
    value["child"]["artifacts"]["release"] = {"sha256": J, "order_sha256": J, "rows": 3}
    result = plan(value).as_dict()
    assert result["fixed_artifacts"] == ["member", "background", "query"]
    assert result["release_is_treatment"] is True
    assert result["record"]["parent"]["artifacts"]["release"]["sha256"] == H
    assert result["record"]["child"]["artifacts"]["release"]["sha256"] == J


@pytest.mark.parametrize("side", ["generator", "defense"])
@pytest.mark.parametrize("role", ["member", "background", "query"])
@pytest.mark.parametrize("field,replacement", [("sha256", J), ("order_sha256", J), ("rows", 3)])
def test_release_treatment_fixed_input_correspondence(side, role, field, replacement):
    value = record(side)
    value["child"]["artifacts"][role][field] = replacement
    assert_rejected(value, "paired_artifact_differs")


@pytest.mark.parametrize("side", ["generator", "defense"])
@pytest.mark.parametrize("role", ["split", "attack", "generator", "defense"])
def test_defense_split_and_processing_seeds_correspond(side, role):
    value = record(side)
    if role == "split":
        value["child"]["seeds"]["split"] += 1
    else:
        # Alter both to retain the per-arm seed binding, isolating the pair check.
        value["child"]["seeds"]["processing"][role] += 1
        value["child"]["rng_mapping"][role]["seed"] += 1
    with pytest.raises(ChangeProtocolError) as error:
        plan(value)
    assert error.value.code in ("paired_seed_differs", "unchanged_rng_differs")


def test_equal_seeds_do_not_assert_equal_algorithm_trajectories():
    value = record("generator")
    value["child"]["rng_mapping"]["generator"]["algorithm"] = "Philox"
    value["child"]["rng_mapping"]["generator"]["stream_id"] = "other-native-stream"
    result = plan(value).as_dict()
    assert result["rng_warning"] == RNG_WARNING
    assert result["record"]["child"]["rng_mapping"]["generator"]["algorithm"] == "Philox"
    value["child"]["rng_mapping"]["generator"]["correspondence_key"] = "other-episode"
    assert_rejected(value, "rng_correspondence_differs")


@pytest.mark.parametrize("field", ["game", "visible_inputs", "calibration_contract"])
def test_same_input_and_predeclared_calibration_contract(field):
    value = record()
    if field == "game":
        value["child"][field]["definition"] = "other game"
    elif field == "visible_inputs":
        value["child"][field]["query"] = J
    else:
        value["child"][field]["settings"]["threshold"] = 0.5
    assert_rejected(value, "paired_contract_differs")


def test_both_sides_and_bundle_preserve_scope():
    value = record("generator", utility=True)
    value["changed_sides"].append("attack")
    value["child"]["components"]["attack"]["source_sha256"] = J
    value["changes"].append(
        {
            "kind": "algorithm",
            "symbols": ["predict"],
            "expected_action": "test new estimator",
            "details": {"origin": "own"},
        }
    )
    value["comparison"]["kind"] = "bundle"
    value["child"]["artifacts"]["release"]["sha256"] = J
    result = sealed(value).evaluate(
        lambda arm_id, *_: {
            "auroc": 0.25 if arm_id == "parent" else 0.75,
            "downstream_accuracy": 0.75 if arm_id == "parent" else 0.5,
        }
    )
    assert result["differences"]["privacy"][0]["child_minus_parent"] == 0.5
    assert result["differences"]["utility"][0]["child_minus_parent"] == -0.25
    assert result["utility_status"] == "utility_evaluated"
    assert result["component_causal_effects_inferred"] is False
    assert result["effect_scope"] == "bundle_contrast"
    assert result["utility_superiority_claimed"] is False
    value["comparison"]["kind"] = "single"
    assert_rejected(value, "bundle_required")


def test_ablation_keeps_reference_and_declared_component_without_causal_attribution():
    value = record()
    value["comparison"] = {
        "kind": "ablation",
        "ablation": {
            "reference_bundle_sha256": J,
            "component": "feature y",
            "definition": "contrast with y removed from fixed bundle",
        },
    }
    result = sealed(value).evaluate(lambda *_: {"auroc": 0.5})
    assert result["effect_scope"] == "ablation_contrast"
    assert result["component_causal_effects_inferred"] is False
    assert plan(value).as_dict()["record"]["comparison"]["ablation"]["reference_bundle_sha256"] == J


@pytest.mark.parametrize("kind", ["feature", "objective", "algorithm", "composition"])
def test_all_change_kinds_capture_symbols_full_settings_na_and_contracts(kind):
    value = record()
    value["changes"][0]["kind"] = kind
    result = plan(value).as_dict()["record"]
    assert result["changes"][0]["kind"] == kind
    assert result["changes"][0]["symbols"] == ["predict.features"]
    assert result["child"]["components"]["attack"]["settings"]["NA"] is None
    assert result["child"]["components"]["attack"]["settings"]["columns"] == ["x", "y"]


@pytest.mark.parametrize("side", ["attack", "generator", "defense"])
def test_undeclared_or_falsely_declared_changes_rejected(side):
    value = record()
    if side == "attack":
        value["child"]["components"][side] = copy.deepcopy(value["parent"]["components"][side])
    else:
        value["child"]["components"][side]["source_sha256"] = J
    assert_rejected(value, "changed_side_differs")


def test_all_seals_exist_before_first_scoring_and_capture_bytes_and_query_order():
    contents = {"parent": b"a", "child": b"b"}
    captured = seal_predictions(plan(), contents)
    contents["child"] = b"tampered"
    calls = []

    def score(arm_id, raw, reference):
        assert captured.as_dict()["all_arms_sealed"] is True
        assert set(captured.as_dict()["arms"]) == {"parent", "child"}
        assert reference["prediction_sha256"] == hashlib.sha256(raw).hexdigest()
        assert reference["query"]["order_sha256"] == ORDER_HASH
        assert raw == {"parent": b"a", "child": b"b"}[arm_id]
        calls.append(arm_id)
        reference["query"]["rows"] = 99
        return {"auroc": 0.5}

    result = captured.evaluate(score)
    assert calls == ["parent", "child"]
    assert result["differences"]["privacy"][0]["child_minus_parent"] == 0.0
    assert captured.as_dict()["arms"]["parent"]["query"]["rows"] == 2
    assert result["seal"]["ordering_scope"] == "local_capture_before_scorer_callback"


@pytest.mark.parametrize(
    "contents", [{}, {"parent": b"a"}, {"parent": b"a", "child": b"b", "extra": b"c"}]
)
def test_missing_or_extra_arm_cannot_be_sealed(contents):
    with pytest.raises(ChangeProtocolError, match="all_arm_predictions_required"):
        seal_predictions(plan(), contents)


@pytest.mark.parametrize("bad", [b"", "a", bytearray(b"a"), None])
def test_prediction_capture_requires_nonempty_immutable_bytes(bad):
    with pytest.raises(ChangeProtocolError, match="nonempty_prediction_bytes_required"):
        seal_predictions(plan(), {"parent": b"a", "child": bad})


def test_defense_without_utility_retains_privacy_and_reports_not_evaluated():
    result = sealed(record("defense")).evaluate(
        lambda arm_id, *_: {"auroc": 0.25 if arm_id == "parent" else 0.75}
    )
    assert result["differences"]["privacy"][0]["child_minus_parent"] == 0.5
    assert result["differences"]["utility"] == []
    assert result["utility_status"] == "utility_not_evaluated"
    assert result["utility_superiority_claimed"] is False


@pytest.mark.parametrize("missing", ["parent", "child"])
def test_missing_metric_value_not_zero_or_dominance(missing):
    result = sealed(record("defense", utility=True)).evaluate(
        lambda arm_id, *_: {
            "auroc": 0.5,
            "downstream_accuracy": None if arm_id == missing else 0.75,
        }
    )
    assert result["differences"]["privacy"][0]["status"] == "evaluated"
    assert result["differences"]["utility"][0]["status"] == "not_evaluated"
    assert result["utility_status"] == "utility_not_evaluated"


@pytest.mark.parametrize("bad", [{}, {"auc": 0.5}, {"auroc": 0.5, "extra": 1}, []])
def test_scorer_metric_ids_must_be_exact(bad):
    with pytest.raises(ChangeProtocolError, match="metric_ids_differ"):
        sealed().evaluate(lambda *_: bad)


@pytest.mark.parametrize("bad", [True, "0.5", [], {}, float("nan"), float("inf"), 10**1000])
def test_invalid_metric_values_rejected_without_echo(bad):
    with pytest.raises(ChangeProtocolError) as error:
        sealed().evaluate(lambda *_: {"auroc": bad})
    assert str(bad) not in str(error.value)


def test_finite_values_that_overflow_difference_rejected():
    with pytest.raises(ChangeProtocolError, match="nonfinite_difference"):
        sealed().evaluate(lambda arm_id, *_: {"auroc": -1e308 if arm_id == "parent" else 1e308})


@pytest.mark.parametrize(
    "change", ["task", "unit", "role", "scale", "target", "formula", "weighting"]
)
def test_metric_identity_prevents_incompatible_estimand_join(change):
    left, right = metric(), metric()
    if change == "task":
        right["game"] = game("AIA", "row", "attribute_prediction")
    elif change == "unit":
        right["game"]["unit"] = right["unit"] = "group"
    else:
        right[change] += " other"
    # Direction must be a valid literal; all other declarations remain distinct.
    assert left["semantic_id"] == right["semantic_id"]
    assert metric_identity(left) != metric_identity(right)
    with pytest.raises(ChangeProtocolError, match="estimand_differs"):
        require_same_estimand(left, right)


def test_background_only_prediction_and_inclusion_effect_are_separate():
    attributes = metric()
    attributes["game"] = game("AIA", "row", "attribute_prediction")
    background = copy.deepcopy(attributes)
    background["game"]["estimand"] = "background_only_prediction"
    causal = copy.deepcopy(attributes)
    causal["game"] = game("causal", "row", "inclusion_effect")
    ids = {metric_identity(m) for m in (attributes, background, causal)}
    assert len(ids) == 3
    require_same_estimand(attributes, copy.deepcopy(attributes))


def test_metric_game_mismatch_and_reused_display_semantic_id_rejected_in_vector():
    value = record()
    value["metrics"]["privacy"][0]["game"] = game("AIA", "row", "attribute_prediction")
    assert_rejected(value, "metric_game_differs")
    value = record(utility=True)
    value["metrics"]["utility"][0]["semantic_id"] = "auroc"
    assert_rejected(value, "duplicate_semantic_id")


def test_hypothesis_spec_binding_is_checked_without_new_writer():
    value = record()
    value["hypothesis_ref"]["spec_sha256"] = J
    assert_rejected(value, "hypothesis_binding_differs")
    with pytest.raises(ChangeProtocolError, match="typed_record_required"):
        plan_contrast({})
    with pytest.raises(ChangeProtocolError, match="typed_plan_required"):
        seal_predictions({}, {})


@pytest.mark.parametrize("bad", [True, -1, 1.0, "7"])
def test_seeds_reject_boolean_negative_float_and_string(bad):
    value = record()
    value["parent"]["seeds"]["split"] = bad
    assert_rejected(value, "invalid_seed")


@pytest.mark.parametrize(
    "mutation,code",
    [
        (lambda v: v.update(schema_version="unknown"), "unsupported_version"),
        (lambda v: v.update(extra=True), "fields_differ"),
        (lambda v: v["changes"][0].update(kind="unknown"), "unknown_change_kind"),
        (lambda v: v["changes"][0].update(symbols=[]), "invalid_list"),
        (lambda v: v["changes"][0].update(details={}), "missing_change_details"),
        (lambda v: v["child"].update(arm_id="parent"), "duplicate_arm_id"),
        (lambda v: v["parent"]["artifacts"]["query"].update(sha256="G" * 64), "invalid_sha256"),
        (lambda v: v["parent"]["artifacts"]["query"].update(rows=True), "invalid_rows"),
        (lambda v: v["parent"]["game"].update(task="unknown"), "unknown_game"),
        (lambda v: v["parent"]["game"].update(estimand="inclusion_effect"), "incompatible_game"),
        (lambda v: v["child"]["rng_mapping"]["attack"].update(seed=10), "rng_seed_differs"),
        (lambda v: v.update(baseline_reason=""), "invalid_text"),
    ],
)
def test_closed_schema_and_required_provenance(mutation, code):
    value = record()
    mutation(value)
    assert_rejected(value, code)


def test_non_native_cycle_nonfinite_and_unicode_are_rejected():
    for bad in (set(), float("nan"), "\ud800"):
        value = record()
        value["child"]["components"]["attack"]["settings"]["bad"] = bad
        with pytest.raises(ChangeProtocolError):
            typed(value)
    value = record()
    value["child"]["components"]["attack"]["settings"]["cycle"] = value
    with pytest.raises(ChangeProtocolError, match="not_native_json"):
        typed(value)
