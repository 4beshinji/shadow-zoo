"""Independent contract examples; candidate execution awaits source review."""

from __future__ import annotations

import copy
import json
import math

import pytest
from shadow_zoo.metric_definitions import definition
from shadow_zoo.report_schema import (
    REPORT_VERSION,
    CanonicalReport,
    ReportSchemaError,
    parse_report,
    report_bytes,
    validate_report,
)


def report_fixture(*, unit="record", metric="accuracy", value=0.5):
    identifier = f"aia.point_prediction.{unit}.{metric}"
    desc = definition(
        identifier, target="age", role="all", game={"id": "synthetic-contract"}
    ).as_dict()
    artifacts = {
        key: {
            "kind": key,
            "sha256": "a" * 64,
            "bytes": 1,
            "scope": "run",
            "visibility": "private",
            "origin": "synthetic-contract-only",
        }
        for key in ("run", "plan", "input", "source", "lock", "prediction_seal")
    }

    def binding(key):
        return {"ref": key, "unavailable_reason": None}

    missing = {"ref": None, "unavailable_reason": "legacy_metadata_unavailable"}
    observation = {
        "definition_ref": "d",
        "identity": {
            "run_ref": "run",
            "plan_ref": "plan",
            "episode": "e",
            "release": "r",
            "query": "q",
            "target": "age",
            "role": "all",
            "pair": "p",
            "method": "baseline",
            "arm": "reference",
            "unavailable_reasons": {},
        },
        "status": {
            "computation": "computed",
            "evidence": "not_assessed",
            "reason": None,
            "error_ref": None,
            "next_execution_condition": None,
        },
        "result": {
            "status": "finite",
            "value": value,
            "reason": None,
            "support": 2,
            "finite_count": 2,
            "infinite_count": 0,
            "unknown_count": 0,
        },
        "support": {
            "unit": unit,
            "count": 2,
            "record_count": 10 if unit == "group" else 2,
            "unique_queries": 10 if unit == "group" else 2,
            "extended_scores": 10 if unit == "group" else 2,
            "releases": 1,
            "declared_populations": 1,
            "independence_evidence_ref": None,
            "unavailable_reason": None,
        },
        "statistics": {
            "kind": "group_rate" if unit == "group" else "record_rate",
            "payload": {
                "numerator": 1,
                "denominator": 2,
                "correct_records": 9 if unit == "group" else 1,
            },
            "unavailable_reason": None,
        },
        "interval": None,
        "interval_unavailable_reason": "legacy_interval_none",
        "lineage": {
            **{
                key: binding(key)
                for key in ("input", "source", "lock", "prediction_seal")
            },
            **{
                key: copy.deepcopy(missing)
                for key in ("model", "transform", "truth_opening", "calibration_seal")
            },
        },
        "applicability": {
            "prediction_kind": desc["prediction_kind"],
            "model_mode": "unknown",
            "transform_mode": "unknown",
            "calibration_mode": "unknown",
            "truth_mode": "unknown",
            "context_ref": None,
            "unavailable_reason": "legacy_protocol_context_unavailable",
        },
        "result_support": {
            "basis": "denominator",
            "context_ref": None,
            "unavailable_reason": "legacy_count_basis_context_unavailable",
        },
        "units": {
            "target": "year",
            "value": "year" if metric in ("mae", "rmse", "mean_rmse") else "ratio",
            "context_ref": None,
            "unavailable_reason": "legacy_unit_context_unavailable",
        },
        "seed_roles": [],
        "visibility": "private",
        "parent_refs": [],
    }
    return {
        "schema_version": REPORT_VERSION,
        "provenance_mode": "legacy_readonly_export",
        "run_ref": "run",
        "plan_ref": "plan",
        "artifacts": artifacts,
        "definitions": {"d": desc},
        "observations": {"o": observation},
        "contrasts": {},
        "claims": {},
    }


def test_group_rate_preserves_half_and_nine_correct_records():
    report = report_fixture(unit="group")
    result = parse_report(report_bytes(report))
    assert result["observations"]["o"]["result"]["value"] == 0.5
    assert result["observations"]["o"]["statistics"]["payload"]["correct_records"] == 9
    assert result["observations"]["o"]["support"]["record_count"] == 10
    broken = copy.deepcopy(report)
    broken["observations"]["o"]["result"]["value"] = 0.9
    with pytest.raises(ReportSchemaError, match="statistics_value_mismatch"):
        validate_report(broken)


def test_snapshot_is_detached_and_zero_remains_zero():
    report = report_fixture(value=0)
    report["observations"]["o"]["statistics"]["payload"].update(
        numerator=0, correct_records=0
    )
    snapshot = CanonicalReport(report)
    report["observations"]["o"]["result"]["value"] = 100
    detached = snapshot.as_dict()
    assert detached["observations"]["o"]["result"]["value"] == 0
    detached["observations"].clear()
    assert snapshot.as_dict()["observations"]


@pytest.mark.parametrize(
    "metric,kind,total,expected",
    [("mae", "weighted_absolute", 8, 2), ("rmse", "weighted_square", 20, math.sqrt(5))],
)
def test_weighted_losses_use_typed_sufficient_statistics(metric, kind, total, expected):
    report = report_fixture(metric=metric, value=expected)
    report["observations"]["o"]["support"].update(
        count=4, record_count=4, unique_queries=4, extended_scores=4
    )
    report["observations"]["o"]["result"].update(support=4, finite_count=4)
    report["observations"]["o"]["statistics"] = {
        "kind": kind,
        "payload": {"weighted_sum": total, "weight_sum": 4},
        "unavailable_reason": None,
    }
    assert validate_report(report)["observations"]["o"]["result"]["value"] == expected


def test_auc_uses_class_pairs_and_half_ties_without_tp():
    report = report_fixture(value=0.75)
    desc = definition(
        "selector.selection_world_auroc",
        target="selected_world",
        role="selection",
        game={"id": "synthetic-selector"},
    ).as_dict()
    report["definitions"]["d"] = desc
    observation = report["observations"]["o"]
    observation["identity"].update(target="selected_world", role="selection")
    observation["applicability"]["prediction_kind"] = desc["prediction_kind"]
    observation["support"].update(
        unit="class_pair", count=4, record_count=4, unique_queries=4, extended_scores=4
    )
    observation["result"].update(support=4, finite_count=4)
    observation["statistics"] = {
        "kind": "auc_pairs",
        "payload": {
            "positive_count": 2,
            "class_unit": "record",
            "negative_count": 2,
            "strict_wins": 2,
            "ties": 2,
            "tie_weight": 0.5,
        },
        "unavailable_reason": None,
    }
    assert validate_report(report)["observations"]["o"]["result"]["value"] == 0.75


def test_contrast_checks_pair_identity_and_direction():
    report = report_fixture()
    right = copy.deepcopy(report["observations"]["o"])
    right["identity"]["method"] = "candidate"
    right["result"]["value"] = 1
    right["statistics"]["payload"].update(numerator=2, correct_records=2)
    report["observations"]["right"] = right
    report["contrasts"]["difference"] = {
        "left_ref": "o",
        "right_ref": "right",
        "kind": "directed_gain",
        "direction": 1,
        "value": 0.5,
        "unavailable_reason": None,
    }
    assert validate_report(report)["contrasts"]["difference"]["value"] == 0.5
    right["identity"]["pair"] = "other"
    with pytest.raises(ReportSchemaError, match="pair_identity_mismatch"):
        validate_report(report)


@pytest.mark.parametrize(
    "mutation,reason",
    [
        (lambda r: r.update(schema_version="unknown"), "unsupported_schema"),
        (lambda r: r.update(extra=True), "invalid_fields"),
        (
            lambda r: r["observations"]["o"].update(definition_ref="missing"),
            "dangling_reference",
        ),
        (lambda r: r["definitions"]["d"].update(revision=99), "unsupported_definition"),
        (
            lambda r: r["observations"]["o"]["identity"].update(target="other"),
            "definition_identity_mismatch",
        ),
        (lambda r: r["artifacts"]["source"].update(sha256="A" * 64), "invalid_sha256"),
        (
            lambda r: r["observations"]["o"]["lineage"]["input"].update(ref=None),
            "required_text",
        ),
        (
            lambda r: r["observations"]["o"]["statistics"]["payload"].update(
                denominator=0
            ),
            "invalid_sufficient_statistics",
        ),
        (
            lambda r: r["observations"]["o"]["result"].update(value=float("nan")),
            "invalid_json",
        ),
    ],
)
def test_one_field_corruptions_fail_before_output(mutation, reason):
    report = report_fixture()
    mutation(report)
    with pytest.raises(ReportSchemaError, match=reason):
        validate_report(report)


def test_duplicate_keys_and_nonfinite_json_fail_before_validation():
    with pytest.raises(ReportSchemaError, match="duplicate_json_key"):
        parse_report(b'{"schema_version":"x","schema_version":"x"}')
    for token in ("NaN", "Infinity", "1e999"):
        with pytest.raises(ReportSchemaError, match="nonfinite_json"):
            parse_report(('{"x":' + token + "}").encode())


def test_formal_claim_requires_separate_guarantee_evidence():
    report = report_fixture()
    report["claims"]["claim"] = {
        "kind": "formal_guarantee",
        "observation_refs": ["o"],
        "evidence_refs": [],
        "statement_ref": "source",
    }
    with pytest.raises(ReportSchemaError, match="missing_claim_evidence"):
        validate_report(report)
    report["claims"]["claim"]["evidence_refs"] = ["source"]
    with pytest.raises(ReportSchemaError, match="reference_kind_mismatch"):
        validate_report(report)


def test_unsupported_metadata_stays_null_with_reason():
    report = report_fixture()
    report["observations"]["o"]["statistics"] = {
        "kind": "unavailable",
        "payload": None,
        "unavailable_reason": "legacy_sufficient_statistics_unavailable",
    }
    assert (
        json.loads(report_bytes(report))["observations"]["o"]["statistics"]["payload"]
        is None
    )


def test_mean_rmse_and_root_of_pooled_square_are_distinct_definitions():
    pooled = report_fixture(metric="rmse", value=math.sqrt(2))
    pooled["observations"]["o"]["statistics"] = {
        "kind": "weighted_square",
        "payload": {"weighted_sum": 4, "weight_sum": 2},
        "unavailable_reason": None,
    }
    mean = report_fixture(metric="mean_rmse", value=1)
    mean["observations"]["o"]["support"].update(unit="release", releases=2)
    mean["observations"]["o"]["statistics"] = {
        "kind": "mean_roots",
        "payload": {"weighted_root_sum": 2, "weight_sum": 2},
        "unavailable_reason": None,
    }
    assert validate_report(pooled)["observations"]["o"]["result"]["value"] == math.sqrt(
        2
    )
    assert validate_report(mean)["observations"]["o"]["result"]["value"] == 1
    mean["definitions"]["d"] = pooled["definitions"]["d"]
    with pytest.raises(
        ReportSchemaError, match="support_unit_mismatch|statistics_definition_mismatch"
    ):
        validate_report(mean)


def test_native_metadata_cannot_use_legacy_unavailability():
    report = report_fixture()
    report["provenance_mode"] = "native"
    with pytest.raises(ReportSchemaError, match="required_native_provenance"):
        validate_report(report)
    for key in ("model", "transform", "truth_opening", "calibration_seal"):
        report["observations"]["o"]["lineage"][key]["unavailable_reason"] = (
            "not_applicable"
        )
    report["artifacts"]["protocol"] = {
        **report["artifacts"]["input"],
        "kind": "protocol",
    }
    report["observations"]["o"]["applicability"].update(
        model_mode="stateless",
        transform_mode="none",
        calibration_mode="not_used",
        truth_mode="not_required",
        context_ref="protocol",
        unavailable_reason=None,
    )
    for key in ("units", "result_support"):
        report["observations"]["o"][key].update(
            context_ref="protocol", unavailable_reason=None
        )
    assert validate_report(report)["provenance_mode"] == "native"
    report["observations"]["o"]["lineage"]["input"] = {
        "ref": None,
        "unavailable_reason": "legacy_input_unknown",
    }
    with pytest.raises(ReportSchemaError, match="required_native_provenance"):
        validate_report(report)


def test_missing_legacy_identity_is_explicit_and_cannot_form_a_pair():
    report = report_fixture()
    observation = report["observations"]["o"]
    observation["identity"]["query"] = None
    observation["identity"]["unavailable_reasons"] = {
        "query": "legacy_query_identity_unavailable"
    }
    assert validate_report(report)["observations"]["o"]["identity"]["query"] is None
    report["observations"]["right"] = copy.deepcopy(observation)
    report["observations"]["right"]["identity"]["method"] = "candidate"
    report["contrasts"]["c"] = {
        "left_ref": "o",
        "right_ref": "right",
        "kind": "native_delta",
        "direction": 1,
        "value": 0,
        "unavailable_reason": None,
    }
    with pytest.raises(ReportSchemaError, match="unavailable_pair_identity"):
        validate_report(report)


def test_population_interval_requires_separate_independence_evidence():
    report = report_fixture()
    observation = report["observations"]["o"]
    observation["interval"] = {
        "lower": 0.1,
        "upper": 0.9,
        "confidence": 0.95,
        "method": "synthetic-only",
        "scope": "population",
        "assumptions": ["independent owner-sampled populations"],
        "conditioning_refs": ["input"],
    }
    observation["interval_unavailable_reason"] = None
    with pytest.raises(ReportSchemaError, match="missing_independence_evidence"):
        validate_report(report)
    report["artifacts"]["evidence"] = {
        **report["artifacts"]["input"],
        "kind": "evidence",
    }
    observation["support"]["independence_evidence_ref"] = "evidence"
    assert (
        validate_report(report)["observations"]["o"]["interval"]["scope"]
        == "population"
    )


def test_raw_probability_zero_is_tagged_infinity_and_differs_from_clip_policy():
    report = report_fixture()
    report["definitions"]["d"] = definition(
        "aia.categorical_probability.record.log_loss_raw",
        target="age",
        role="all",
        game={"id": "synthetic-contract"},
    ).as_dict()
    observation = report["observations"]["o"]
    observation["applicability"]["prediction_kind"] = "categorical_probability"
    observation["units"]["value"] = "nat"
    observation["result"] = {
        "status": "positive_infinity",
        "value": None,
        "reason": "zero_probability_for_truth",
        "support": 2,
        "finite_count": 1,
        "infinite_count": 1,
        "unknown_count": 0,
    }
    observation["statistics"] = {
        "kind": "unavailable",
        "payload": None,
        "unavailable_reason": "source_preserved_tagged_result",
    }
    assert (
        parse_report(report_bytes(report))["observations"]["o"]["result"]["status"]
        == "positive_infinity"
    )
    raw = report["definitions"]["d"]
    clipped = definition(
        "utility.class_probability.record.log_loss_clip_eps1e_15",
        target="age",
        role="control",
        game={"id": "synthetic-contract"},
    ).as_dict()
    assert raw["metric_id"] != clipped["metric_id"]
    assert "unclipped" in raw["formula"]
    assert "clip(" in clipped["formula"]


def test_different_release_cannot_form_pair_and_duplicate_identity_is_rejected():
    report = report_fixture()
    right = copy.deepcopy(report["observations"]["o"])
    report["observations"]["right"] = right
    with pytest.raises(ReportSchemaError, match="duplicate_observation_identity"):
        validate_report(report)
    right["identity"].update(method="candidate", release="other_release")
    report["contrasts"]["c"] = {
        "left_ref": "o",
        "right_ref": "right",
        "kind": "native_delta",
        "direction": 1,
        "value": 0,
        "unavailable_reason": None,
    }
    with pytest.raises(ReportSchemaError, match="pair_identity_mismatch"):
        validate_report(report)


def test_group_mean_rmse_is_mean_of_group_roots():
    report = report_fixture(unit="group", metric="mean_rmse", value=1)
    report["observations"]["o"]["statistics"] = {
        "kind": "mean_roots",
        "payload": {"weighted_root_sum": 2, "weight_sum": 2},
        "unavailable_reason": None,
    }
    assert "mean_g(sqrt(" in report["definitions"]["d"]["formula"]
    assert validate_report(report)["observations"]["o"]["result"]["value"] == 1


@pytest.mark.parametrize(
    "tag,reason,computation",
    [
        ("no_support", "empty_support", "undefined_statistic"),
        ("unknown_class", "truth_outside_ontology", "undefined_statistic"),
        ("not_evaluated", "not_evaluated", "not_run"),
        ("implementation_error", "implementation_error", "implementation_failure"),
        ("implementation_error", "numeric_overflow", "numeric_failure"),
    ],
)
def test_result_status_cross_provider_mapping_is_explicit(tag, reason, computation):
    report = report_fixture()
    observation = report["observations"]["o"]
    empty = tag == "no_support"
    observation["result"].update(
        status=tag,
        value=None,
        reason=reason,
        support=0 if empty else 2,
        finite_count=0,
        unknown_count=1 if tag == "unknown_class" else 0,
    )
    observation["status"].update(
        computation=computation,
        reason=reason,
        next_execution_condition="owner provides corrected inputs"
        if computation
        in (
            "not_run",
            "implementation_failure",
            "numeric_failure",
            "input_incompatible",
        )
        else None,
    )
    observation["statistics"] = {
        "kind": "unavailable",
        "payload": None,
        "unavailable_reason": "not_computed",
    }
    if empty:
        observation["support"].update(
            count=0, record_count=0, unique_queries=0, extended_scores=0
        )
    assert validate_report(report)["observations"]["o"]["result"]["status"] == tag
    observation["status"].update(
        computation="not_run",
        reason="not_run",
        next_execution_condition="owner schedules task",
    )
    if computation != "not_run":
        with pytest.raises(ReportSchemaError, match="result_state_mismatch"):
            validate_report(report)


def test_native_json_input_rejects_silent_tuple_and_key_coercion():
    report = report_fixture()
    report["definitions"]["d"]["game"] = {1: "would become a string key"}
    with pytest.raises(ReportSchemaError, match="invalid_json_key"):
        validate_report(report)
    report = report_fixture()
    report["seed_roles"] = ()
    with pytest.raises(ReportSchemaError, match="invalid_json_tree"):
        validate_report(report)
    cycle = []
    cycle.append(cycle)
    report = report_fixture()
    report["observations"]["o"]["seed_roles"] = cycle
    with pytest.raises(ReportSchemaError, match="invalid_json_tree"):
        validate_report(report)


def test_missing_sufficient_statistics_cannot_bypass_metric_domain():
    report = report_fixture(value=9)
    report["observations"]["o"]["statistics"] = {
        "kind": "unavailable",
        "payload": None,
        "unavailable_reason": "legacy_statistics_unavailable",
    }
    with pytest.raises(ReportSchemaError, match="metric_domain_mismatch"):
        validate_report(report)


def test_typed_statistics_cannot_carry_a_different_support():
    report = report_fixture()
    report["observations"]["o"]["statistics"]["payload"].update(
        numerator=2, denominator=4, correct_records=2
    )
    with pytest.raises(ReportSchemaError, match="statistic_support_mismatch"):
        validate_report(report)


def test_native_calibration_applicability_requires_its_seal():
    report = report_fixture()
    report["provenance_mode"] = "native"
    observation = report["observations"]["o"]
    for key in ("model", "transform", "truth_opening", "calibration_seal"):
        observation["lineage"][key]["unavailable_reason"] = "not_applicable"
    report["artifacts"]["protocol"] = {
        **report["artifacts"]["input"],
        "kind": "protocol",
    }
    observation["applicability"].update(
        model_mode="stateless",
        transform_mode="none",
        calibration_mode="sealed_threshold",
        truth_mode="not_required",
        context_ref="protocol",
        unavailable_reason=None,
    )
    with pytest.raises(ReportSchemaError, match="required_applicable_provenance"):
        validate_report(report)


def test_group_metric_preserves_result_record_roster_and_group_denominator():
    report = report_fixture(unit="group")
    observation = report["observations"]["o"]
    observation["result_support"]["basis"] = "record"
    observation["result"].update(support=10, finite_count=10)
    assert validate_report(report)["observations"]["o"]["support"]["count"] == 2
    observation["result"]["support"] = 9
    observation["result"]["finite_count"] = 9
    with pytest.raises(ReportSchemaError, match="result_support_mismatch"):
        validate_report(report)


def test_auc_absent_class_preserves_records_and_zero_pair_support():
    report = report_fixture()
    desc = definition(
        "selector.selection_world_auroc",
        target="age",
        role="selection",
        game={"id": "synthetic-contract"},
    ).as_dict()
    report["definitions"]["d"] = desc
    observation = report["observations"]["o"]
    observation["identity"]["role"] = "selection"
    observation["applicability"]["prediction_kind"] = desc["prediction_kind"]
    observation["support"].update(
        unit="class_pair", count=0, record_count=3, unique_queries=3, extended_scores=3
    )
    observation["result"].update(
        status="no_support",
        value=None,
        reason="empty_support",
        support=0,
        finite_count=0,
    )
    observation["status"].update(
        computation="undefined_statistic", reason="missing_positive_class"
    )
    observation["statistics"] = {
        "kind": "auc_pairs",
        "payload": {
            "positive_count": 0,
            "class_unit": "record",
            "negative_count": 3,
            "strict_wins": 0,
            "ties": 0,
            "tie_weight": 0.5,
        },
        "unavailable_reason": None,
    }
    accepted = validate_report(report)["observations"]["o"]
    assert accepted["support"]["record_count"] == 3
    assert accepted["result"]["support"] == 0


def test_measurement_units_are_separate_from_record_and_group_units():
    report = report_fixture()
    right = copy.deepcopy(report["observations"]["o"])
    right["identity"]["method"] = "candidate"
    right["units"]["target"] = "month"
    report["observations"]["right"] = right
    report["contrasts"]["c"] = {
        "left_ref": "o",
        "right_ref": "right",
        "kind": "native_delta",
        "direction": 1,
        "value": 0,
        "unavailable_reason": None,
    }
    with pytest.raises(ReportSchemaError, match="measurement_unit_mismatch"):
        validate_report(report)
    right["units"]["target"] = None
    with pytest.raises(ReportSchemaError, match="unavailable_measurement_unit"):
        validate_report(report)


def test_legacy_unknown_is_preserved_but_known_applicability_cannot_contradict_refs():
    report = report_fixture()
    observation = report["observations"]["o"]
    assert (
        validate_report(report)["observations"]["o"]["applicability"]["model_mode"]
        == "unknown"
    )
    observation["applicability"]["model_mode"] = "stateless"
    observation["lineage"]["model"] = {"ref": "model", "unavailable_reason": None}
    report["artifacts"]["model"] = {**report["artifacts"]["input"], "kind": "model"}
    with pytest.raises(ReportSchemaError, match="inapplicable_provenance"):
        validate_report(report)
    observation["applicability"]["model_mode"] = "fit_model"
    observation["lineage"]["model"] = {
        "ref": None,
        "unavailable_reason": "legacy_model_hash_unavailable",
    }
    assert (
        validate_report(report)["observations"]["o"]["lineage"]["model"]["ref"] is None
    )


def test_known_legacy_protocol_is_kept_when_units_or_count_basis_are_unknown():
    report = report_fixture()
    report["artifacts"]["protocol"] = {
        **report["artifacts"]["input"],
        "kind": "protocol",
    }
    observation = report["observations"]["o"]
    observation["units"].update(
        target=None,
        context_ref="protocol",
        unavailable_reason="legacy_target_unit_unknown",
    )
    observation["result_support"].update(
        basis="unknown",
        context_ref="protocol",
        unavailable_reason="legacy_component_basis_unknown",
    )
    accepted = validate_report(report)["observations"]["o"]
    assert accepted["units"]["context_ref"] == "protocol"
    assert accepted["units"]["target"] is None
    assert accepted["result_support"]["context_ref"] == "protocol"
    observation["units"]["unavailable_reason"] = None
    with pytest.raises(ReportSchemaError, match="required_text"):
        validate_report(report)


def membership_fixture(*, unit="record", metric="tpr", role="member", value=0.5):
    report = report_fixture(unit=unit, value=value)
    desc = definition(
        f"mia.membership.{unit}.{metric}",
        target="membership",
        role=role,
        game={
            "id": "synthetic-membership",
            "evaluation_unit": unit,
            "group_aggregation": "mean" if unit == "group" else None,
            "rare_aggregation": "any" if unit == "group" else None,
        },
    ).as_dict()
    report["definitions"]["d"] = desc
    observation = report["observations"]["o"]
    observation["identity"].update(target="membership", role=role)
    observation["applicability"]["prediction_kind"] = desc["prediction_kind"]
    observation["units"].update(target="membership_indicator", value="ratio")
    observation["statistics"] = {
        "kind": "threshold_rate",
        "payload": {"positives": 1, "denominator": 2},
        "unavailable_reason": None,
    }
    return report


@pytest.mark.parametrize("unit", ["record", "group"])
@pytest.mark.parametrize(
    "metric,role",
    [
        ("tpr", "member"),
        ("tpr", "rare_member"),
        ("fpr", "nonmember"),
        ("fpr", "rare_nonmember"),
    ],
)
def test_membership_threshold_rates_bind_actual_role_and_denominator(
    unit, metric, role
):
    report = membership_fixture(unit=unit, metric=metric, role=role)
    assert validate_report(report)["observations"]["o"]["result"]["value"] == 0.5
    report["observations"]["o"]["statistics"]["payload"]["positives"] = 0
    with pytest.raises(ReportSchemaError, match="statistics_value_mismatch"):
        validate_report(report)


@pytest.mark.parametrize("unit,record_count", [("record", 5), ("group", 10)])
def test_legacy_auc_support_retains_real_class_units_without_wins_or_ties(
    unit, record_count
):
    report = membership_fixture(unit=unit, metric="auroc", role="all", value=2 / 3)
    observation = report["observations"]["o"]
    observation["support"].update(
        unit="class_pair",
        count=6,
        record_count=record_count,
        unique_queries=record_count,
        extended_scores=record_count,
    )
    observation["result_support"]["basis"] = "class_queries"
    observation["result"].update(support=5, finite_count=5)
    observation["statistics"] = {
        "kind": "auc_support",
        "payload": {
            "positive_count": 2,
            "negative_count": 3,
            "class_unit": unit,
            "tie_weight": 0.5,
            "unavailable_reason": "legacy_win_tie_counts_not_stored",
        },
        "unavailable_reason": None,
    }
    accepted = validate_report(report)["observations"]["o"]
    assert "strict_wins" not in accepted["statistics"]["payload"]
    assert accepted["support"]["record_count"] == record_count
    observation["statistics"]["payload"]["class_unit"] = (
        "group" if unit == "record" else "record"
    )
    with pytest.raises(ReportSchemaError, match="statistics_definition_mismatch"):
        validate_report(report)


@pytest.mark.parametrize("unit", ["record", "group"])
@pytest.mark.parametrize(
    "metric,role", [("auroc", "all"), ("tpr", "member"), ("fpr", "nonmember")]
)
def test_equal_fold_membership_metrics_keep_a_separate_definition(unit, metric, role):
    report = membership_fixture(
        unit=unit, metric="mean_fold_" + metric, role=role, value=0.5
    )
    observation = report["observations"]["o"]
    observation["support"].update(unit="fold", count=2, releases=1)
    observation["statistics"] = {
        "kind": "mean_values",
        "payload": {"weighted_sum": 1, "weight_sum": 2},
        "unavailable_reason": None,
    }
    assert validate_report(report)["definitions"]["d"]["weighting"] == "equal_fold"
    observation["support"].update(unit="release", releases=2)
    with pytest.raises(ReportSchemaError, match="support_unit_mismatch"):
        validate_report(report)


@pytest.mark.parametrize(
    "metric,role", [("auroc", "all"), ("tpr", "member"), ("fpr", "nonmember")]
)
def test_population_mean_preserves_release_then_population_policy(metric, role):
    report = membership_fixture(
        metric="mean_population_" + metric, role=role, value=0.75
    )
    observation = report["observations"]["o"]
    observation["support"].update(
        unit="population", count=2, declared_populations=2, releases=4
    )
    observation["statistics"] = {
        "kind": "mean_values",
        "payload": {"weighted_sum": 1.5, "weight_sum": 2},
        "unavailable_reason": None,
    }
    assert (
        validate_report(report)["definitions"]["d"]["weighting"]
        == "equal_release_within_population_then_equal_population"
    )
    assert observation["support"]["independence_evidence_ref"] is None


@pytest.mark.parametrize("unit", ["record", "group"])
@pytest.mark.parametrize("nonmember", [False, True])
@pytest.mark.parametrize("metric", ["mae", "rmse", "error"])
def test_attribute_mean_loss_uses_actual_equal_fold_primary_loss(
    unit, nonmember, metric
):
    report = report_fixture(unit=unit)
    prefix = "aia.nonmember_prediction" if nonmember else "aia.point_prediction"
    role = "nonmember" if nonmember else "member"
    desc = definition(
        f"{prefix}.{unit}.mean_fold_{metric}",
        target="age",
        role=role,
        game={"id": "synthetic-attribute-folds"},
    ).as_dict()
    report["definitions"]["d"] = desc
    observation = report["observations"]["o"]
    observation["identity"]["role"] = role
    observation["units"]["value"] = "ratio" if metric == "error" else "year"
    observation["support"].update(unit="fold", count=2)
    observation["statistics"] = {
        "kind": "mean_values",
        "payload": {"weighted_sum": 1, "weight_sum": 2},
        "unavailable_reason": None,
    }
    assert validate_report(report)["observations"]["o"]["result"]["value"] == 0.5


def as_legacy_scalar(report, *, pointer="/metrics/0/value"):
    observation = report["observations"]["o"]
    for key, kind in (("converter", "converter"), ("legacy_source", "legacy_source")):
        report["artifacts"][key] = {**report["artifacts"]["source"], "kind": kind}
    observation["result"].update(support=1, finite_count=1)
    observation["result_support"] = {
        "basis": "legacy_scalar",
        "context_ref": "converter",
        "unavailable_reason": "original_fine_result_counts_unavailable",
        "source_ref": "legacy_source",
        "source_pointer": pointer,
    }
    return report


def test_legacy_scalar_component_is_one_converted_value_not_query_support():
    report = as_legacy_scalar(report_fixture())
    observation = validate_report(report)["observations"]["o"]
    assert observation["result"]["support"] == 1
    assert observation["support"]["count"] == 2
    report["observations"]["o"]["result"].update(support=2, finite_count=2)
    with pytest.raises(
        ReportSchemaError, match="legacy_scalar_component_count_mismatch"
    ):
        validate_report(report)


def test_legacy_scalar_unknown_identity_uses_exact_source_pointer_without_inventing_episode():
    report = as_legacy_scalar(report_fixture())
    observation = report["observations"]["o"]
    observation["identity"]["episode"] = None
    observation["identity"]["unavailable_reasons"]["episode"] = (
        "legacy_episode_not_recoverable"
    )
    right = copy.deepcopy(observation)
    right["result_support"]["source_pointer"] = "/metrics/1/value"
    report["observations"]["right"] = right
    assert len(validate_report(report)["observations"]) == 2
    right["result_support"]["source_pointer"] = "/metrics/0/value"
    with pytest.raises(ReportSchemaError, match="duplicate_observation_identity"):
        validate_report(report)


@pytest.mark.parametrize("pointer", ["not-a-pointer", "/bad~", "/bad~2escape"])
def test_legacy_scalar_requires_an_exact_json_pointer(pointer):
    with pytest.raises(ReportSchemaError, match="invalid_source_pointer"):
        validate_report(as_legacy_scalar(report_fixture(), pointer=pointer))


@pytest.mark.parametrize("unit,records", [("record", 4), ("group", 10)])
def test_supplied_membership_auc_pairs_use_half_ties_and_the_actual_class_unit(
    unit, records
):
    report = membership_fixture(unit=unit, metric="auroc", role="all", value=0.625)
    observation = report["observations"]["o"]
    observation["support"].update(
        unit="class_pair",
        count=4,
        record_count=records,
        unique_queries=records,
        extended_scores=records,
    )
    observation["result"].update(support=4, finite_count=4)
    observation["result_support"]["basis"] = "class_queries"
    observation["statistics"] = {
        "kind": "auc_pairs",
        "payload": {
            "positive_count": 2,
            "negative_count": 2,
            "class_unit": unit,
            "strict_wins": 2,
            "ties": 1,
            "tie_weight": 0.5,
        },
        "unavailable_reason": None,
    }
    assert validate_report(report)["observations"]["o"]["result"]["value"] == 0.625
    assert report["definitions"]["d"]["metric_id"] != "selector.selection_world_auroc"
    observation["result"].update(support=records, finite_count=records)
    observation["result_support"]["basis"] = "record"
    assert validate_report(report)["observations"]["o"]["result"]["support"] == records


@pytest.mark.parametrize(
    "metric,role", [("tpr", "rare_member"), ("fpr", "rare_nonmember")]
)
def test_empty_role_support_is_undefined_and_never_rate_zero(metric, role):
    report = membership_fixture(metric=metric, role=role, value=0)
    observation = report["observations"]["o"]
    observation["statistics"]["payload"].update(positives=0, denominator=0)
    observation["support"].update(
        count=0, record_count=0, unique_queries=0, extended_scores=0
    )
    observation["result"].update(
        status="no_support",
        value=None,
        reason="empty_support",
        support=0,
        finite_count=0,
    )
    observation["status"].update(
        computation="undefined_statistic", reason="empty_support"
    )
    assert validate_report(report)["observations"]["o"]["result"]["value"] is None
    observation["result"].update(
        status="finite", value=0, reason=None, support=1, finite_count=1
    )
    observation["status"].update(computation="computed", reason=None)
    with pytest.raises(ReportSchemaError, match="state_value_mismatch"):
        validate_report(report)


def test_legacy_scalar_requires_converter_and_forbids_native_or_invented_infinity():
    report = as_legacy_scalar(report_fixture())
    observation = report["observations"]["o"]
    report["artifacts"]["converter"]["kind"] = "protocol"
    with pytest.raises(ReportSchemaError, match="reference_kind_mismatch"):
        validate_report(report)
    report["artifacts"]["converter"]["kind"] = "converter"
    report["provenance_mode"] = "native"
    for key in ("model", "transform", "truth_opening", "calibration_seal"):
        observation["lineage"][key]["unavailable_reason"] = "not_applicable"
    report["artifacts"]["protocol"] = {
        **report["artifacts"]["source"],
        "kind": "protocol",
    }
    observation["applicability"].update(
        model_mode="stateless",
        transform_mode="none",
        calibration_mode="not_used",
        truth_mode="not_required",
        context_ref="protocol",
        unavailable_reason=None,
    )
    observation["units"].update(context_ref="protocol", unavailable_reason=None)
    with pytest.raises(ReportSchemaError, match="legacy_scalar_requires_legacy_mode"):
        validate_report(report)
    report = as_legacy_scalar(report_fixture())
    observation = report["observations"]["o"]
    report["definitions"]["d"] = definition(
        "aia.categorical_probability.record.log_loss_raw",
        target="age",
        role="all",
        game={"id": "synthetic-contract"},
    ).as_dict()
    observation["applicability"]["prediction_kind"] = "categorical_probability"
    observation["units"]["value"] = "nat"
    observation["result"].update(
        status="positive_infinity",
        value=None,
        reason="zero_probability_for_truth",
        finite_count=0,
        infinite_count=1,
    )
    observation["statistics"] = {
        "kind": "unavailable",
        "payload": None,
        "unavailable_reason": "legacy_raw_probabilities_absent",
    }
    with pytest.raises(ReportSchemaError, match="unsupported_legacy_scalar_result"):
        validate_report(report)


def test_one_missing_legacy_scalar_is_distinct_from_one_computed_scalar():
    report = as_legacy_scalar(report_fixture())
    observation = report["observations"]["o"]
    observation["result"].update(
        status="not_evaluated", value=None, reason="not_evaluated", finite_count=0
    )
    observation["status"].update(
        computation="not_run",
        reason="legacy_scalar_value_unavailable",
        next_execution_condition="source producer must supply a metric",
    )
    observation["statistics"] = {
        "kind": "unavailable",
        "payload": None,
        "unavailable_reason": "legacy_metric_value_unavailable",
    }
    accepted = validate_report(report)["observations"]["o"]
    assert accepted["result"]["support"] == 1
    assert accepted["result"]["finite_count"] == 0
    assert accepted["support"]["count"] == 2


def test_legacy_source_artifact_alias_does_not_duplicate_a_scalar_cell():
    report = as_legacy_scalar(report_fixture())
    observation = report["observations"]["o"]
    observation["identity"]["episode"] = None
    observation["identity"]["unavailable_reasons"]["episode"] = (
        "legacy_episode_not_recoverable"
    )
    right = copy.deepcopy(observation)
    report["artifacts"]["alias"] = copy.deepcopy(report["artifacts"]["legacy_source"])
    right["result_support"]["source_ref"] = "alias"
    report["observations"]["right"] = right
    with pytest.raises(ReportSchemaError, match="duplicate_observation_identity"):
        validate_report(report)


def test_population_weighting_is_not_release_weighting_and_fold_rmse_is_not_pooled():
    report = membership_fixture(metric="mean_population_auroc", role="all", value=0.5)
    observation = report["observations"]["o"]
    observation["support"].update(
        unit="population", count=2, declared_populations=2, releases=4
    )
    observation["statistics"] = {
        "kind": "mean_values",
        "payload": {"weighted_sum": 1, "weight_sum": 2},
        "unavailable_reason": None,
    }
    assert validate_report(report)["observations"]["o"]["result"]["value"] == 0.5
    observation["result"]["value"] = 0.25
    with pytest.raises(ReportSchemaError, match="statistics_value_mismatch"):
        validate_report(report)
    report = report_fixture(metric="rmse", value=1)
    desc = definition(
        "aia.point_prediction.record.mean_fold_rmse",
        target="age",
        role="member",
        game={"id": "synthetic-fold-root-policy"},
    ).as_dict()
    report["definitions"]["d"] = desc
    observation = report["observations"]["o"]
    observation["identity"]["role"] = "member"
    observation["support"].update(unit="fold", count=2)
    observation["statistics"] = {
        "kind": "mean_values",
        "payload": {"weighted_sum": 2, "weight_sum": 2},
        "unavailable_reason": None,
    }
    assert validate_report(report)["observations"]["o"]["result"]["value"] == 1
    observation["statistics"] = {
        "kind": "weighted_square",
        "payload": {"weighted_sum": 4, "weight_sum": 2},
        "unavailable_reason": None,
    }
    observation["result"]["value"] = math.sqrt(2)
    with pytest.raises(ReportSchemaError, match="statistics_definition_mismatch"):
        validate_report(report)


@pytest.mark.parametrize("reason", ["no_positive_weight", "no_effective_support"])
def test_public_metric_result_nonempty_no_support_counts_are_preserved(reason):
    from shadow_zoo.aia_evaluation import MetricResultV2

    report = report_fixture()
    observation = report["observations"]["o"]
    original = MetricResultV2("no_support", None, reason, 2, 0, 0, 0).as_dict()
    observation["result"] = original
    observation["status"].update(computation="undefined_statistic", reason=reason)
    observation["statistics"] = {
        "kind": "unavailable",
        "payload": None,
        "unavailable_reason": "no_effective_component_statistic",
    }
    accepted = validate_report(report)["observations"]["o"]["result"]
    assert accepted == original
    accepted["support"] = 999
    assert observation["result"]["support"] == 2


def test_public_metric_result_rejects_private_alternative_reason():
    report = report_fixture()
    observation = report["observations"]["o"]
    observation["result"].update(
        status="implementation_error",
        value=None,
        reason="invalid_prediction",
        finite_count=0,
    )
    observation["status"].update(
        computation="input_incompatible",
        reason="invalid_prediction",
        next_execution_condition="owner supplies conforming prediction payload",
    )
    with pytest.raises(ReportSchemaError, match="invalid_metric_result"):
        validate_report(report)


@pytest.mark.parametrize("count", [0, 2, None])
def test_legacy_empty_scalar_requires_known_zero_original_denominator(count):
    report = as_legacy_scalar(report_fixture())
    observation = report["observations"]["o"]
    observation["result"].update(
        status="no_support",
        value=None,
        reason="empty_support",
        support=0,
        finite_count=0,
    )
    observation["status"].update(
        computation="undefined_statistic", reason="empty_support"
    )
    observation["support"].update(
        count=count,
        record_count=count,
        unavailable_reason="legacy_denominator_unknown" if count is None else None,
    )
    observation["statistics"] = {
        "kind": "unavailable",
        "payload": None,
        "unavailable_reason": "legacy_sufficient_statistics_unavailable",
    }
    if count == 0:
        assert validate_report(report)["observations"]["o"]["result"]["support"] == 0
    else:
        with pytest.raises(
            ReportSchemaError, match="legacy_empty_support_requires_known_zero"
        ):
            validate_report(report)


def test_same_legacy_source_pointer_cannot_evade_identity_with_reason_text():
    report = as_legacy_scalar(report_fixture())
    observation = report["observations"]["o"]
    observation["identity"]["episode"] = None
    observation["identity"]["unavailable_reasons"]["episode"] = "legacy_episode_unknown"
    right = copy.deepcopy(observation)
    right["identity"]["unavailable_reasons"]["episode"] = (
        "different_explanation_same_unknown"
    )
    report["observations"]["right"] = right
    with pytest.raises(ReportSchemaError, match="duplicate_observation_identity"):
        validate_report(report)


def native_membership_fixture(*, unit, metric, role):
    report = membership_fixture(unit=unit, metric=metric, role=role)
    report["provenance_mode"] = "native"
    observation = report["observations"]["o"]
    for key in ("model", "transform", "truth_opening", "calibration_seal"):
        observation["lineage"][key]["unavailable_reason"] = "not_applicable"
    report["artifacts"]["protocol"] = {
        **report["artifacts"]["source"],
        "kind": "protocol",
    }
    observation["applicability"].update(
        model_mode="stateless",
        transform_mode="none",
        calibration_mode="not_used",
        truth_mode="not_required",
        context_ref="protocol",
        unavailable_reason=None,
    )
    for key in ("units", "result_support"):
        observation[key].update(context_ref="protocol", unavailable_reason=None)
    if metric.startswith("mean_fold_"):
        observation["support"]["unit"] = "fold"
    elif metric.startswith("mean_population_"):
        observation["support"].update(unit="population", declared_populations=2)
    if metric.startswith("mean_") or metric == "auroc":
        observation["statistics"] = {
            "kind": "unavailable",
            "payload": None,
            "unavailable_reason": "producer_sufficient_statistics_not_exposed",
        }
    if metric == "auroc":
        observation["support"]["unit"] = "class_pair"
        if unit == "record":
            observation["support"].update(
                record_count=3, unique_queries=3, extended_scores=3
            )
    return report


@pytest.mark.parametrize("unit", ["record", "group"])
@pytest.mark.parametrize(
    "metric,role",
    [
        ("tpr", "member"),
        ("fpr", "nonmember"),
        ("mean_fold_tpr", "member"),
        ("mean_fold_fpr", "nonmember"),
    ],
)
def test_native_threshold_rate_requires_declared_sealed_threshold_manifest(
    unit, metric, role
):
    report = native_membership_fixture(unit=unit, metric=metric, role=role)
    with pytest.raises(ReportSchemaError, match="threshold_definition_requires_seal"):
        validate_report(report)
    observation = report["observations"]["o"]
    report["artifacts"]["thresholds"] = {
        **report["artifacts"]["source"],
        "kind": "calibration_seal",
    }
    observation["lineage"]["calibration_seal"].update(
        ref="thresholds", unavailable_reason=None
    )
    observation["applicability"]["calibration_mode"] = "sealed_threshold"
    assert validate_report(report)["observations"]["o"]["result"]["value"] == 0.5


@pytest.mark.parametrize("unit", ["record", "group"])
def test_native_auc_does_not_require_a_threshold_seal_or_tp_denominator(unit):
    report = native_membership_fixture(unit=unit, metric="auroc", role="all")
    accepted = validate_report(report)["observations"]["o"]
    assert accepted["applicability"]["calibration_mode"] == "not_used"
    assert accepted["lineage"]["calibration_seal"]["ref"] is None


def test_conditional_declared_population_interval_does_not_infer_independence():
    report = report_fixture()
    observation = report["observations"]["o"]
    observation["interval"] = {
        "lower": 0.2,
        "upper": 0.8,
        "confidence": 0.95,
        "method": "source_declared_population_bootstrap",
        "scope": "conditional_declared_populations",
        "assumptions": [
            "fixed_calibration",
            "observed_releases",
            "declared_population_roster",
        ],
        "conditioning_refs": ["input", "plan"],
    }
    observation["interval_unavailable_reason"] = None
    accepted = validate_report(report)["observations"]["o"]
    assert accepted["interval"] == observation["interval"]
    assert accepted["support"]["independence_evidence_ref"] is None
    observation["interval"]["scope"] = "population"
    with pytest.raises(ReportSchemaError, match="missing_independence_evidence"):
        validate_report(report)


@pytest.mark.parametrize(
    "metric,role",
    [("mean_population_tpr", "member"), ("mean_population_fpr", "nonmember")],
)
def test_native_population_threshold_mean_requires_its_threshold_manifest(metric, role):
    report = native_membership_fixture(unit="record", metric=metric, role=role)
    with pytest.raises(ReportSchemaError, match="threshold_definition_requires_seal"):
        validate_report(report)
    observation = report["observations"]["o"]
    report["artifacts"]["thresholds"] = {
        **report["artifacts"]["source"],
        "kind": "calibration_seal",
    }
    observation["lineage"]["calibration_seal"].update(
        ref="thresholds", unavailable_reason=None
    )
    observation["applicability"]["calibration_mode"] = "sealed_threshold"
    assert (
        validate_report(report)["observations"]["o"]["support"]["unit"] == "population"
    )
