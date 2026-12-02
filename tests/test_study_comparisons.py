"""Finite metadata comparison oracles; no producer, metric, dataset or model run."""

from __future__ import annotations

import ast
import copy
import hashlib
from pathlib import Path

import pytest

from shadow_zoo import artifacts
from shadow_zoo import study_contract as study

_BASELINE_BYTES = 22343
_BASELINE_SHA = "66acde33cbfa77d17d0ee4221d7cb9bf3db7231239095b3de555032dd48d7e8f"
_CROSS_GUARD_SOURCE_SHA = "7f72f121f44a58a58beae1f636db5ce57647e246edf5a5d980076917f7d07183"
_TWO_ARM = {
    "schema_version": "study-comparisons-v1",
    "study_contract_schema_version": "study-contract-v1",
    "study_report_schema_version": "study-report-v1",
    "contract_id": "fixture.selected-contract",
    "batch_id": "fixture.batch-0",
    "phase": "registered",
    "registered_contract_sha256": (
        "a422735a1357fd19b934e88f56b6c150"
        "858cb0471d3a1093f76c01a478912efe"
    ),
    "opening_ref": None,
    "derived_exploratory_from": None,
    "comparisons": [
        {
            "comparison_id": "selected-minus-baseline",
            "question_id": "within-corpus-selection",
            "analysis_role": "primary",
            "question_signature": {
                "kind": "selected_baseline",
                "comparison_type": "fixed_release",
                "corpus_scope": "within_corpus",
                "game_signature": {
                    "schema_version": "zoo-game-signature-v2",
                    "game_id": "fixture-game",
                    "split_unit": "record",
                    "split_scope": "all_roles",
                    "membership_unit": "record",
                    "membership_inclusion": "single_record",
                    "score_aggregation_unit": "record",
                    "independent_cluster_unit": "population",
                    "privacy_unit": "record",
                    "intervention": "observational_membership",
                    "intervention_unit": "record",
                    "cardinality_policy": "fixed_records",
                    "count_visibility": "public",
                    "donor_law": "not_applicable",
                    "query_unit": "record",
                    "query_columns": ["x"],
                    "aggregation": "equal_record",
                    "weighting": "equal_record",
                    "metric": "mia.membership.record.auroc",
                    "fpr_unit": "not_applicable",
                    "target_fpr": None,
                    "fpr_policy": "not_applicable",
                    "identity_scope": "synthetic_fixture_declaration",
                    "entity_namespace": "fixture",
                    "unknown_reasons": {},
                },
                "metric": {
                    "semantic_id": "mia.membership.record.auroc",
                    "direction": "maximize",
                    "role": "all",
                    "unit": "dimensionless",
                },
                "target": "membership",
                "known_columns": ["x"],
            },
            "arms": [
                {
                    "arm_id": "baseline",
                    "game_signature": {
                        "schema_version": "zoo-game-signature-v2",
                        "game_id": "fixture-game",
                        "split_unit": "record",
                        "split_scope": "all_roles",
                        "membership_unit": "record",
                        "membership_inclusion": "single_record",
                        "score_aggregation_unit": "record",
                        "independent_cluster_unit": "population",
                        "privacy_unit": "record",
                        "intervention": "observational_membership",
                        "intervention_unit": "record",
                        "cardinality_policy": "fixed_records",
                        "count_visibility": "public",
                        "donor_law": "not_applicable",
                        "query_unit": "record",
                        "query_columns": ["x"],
                        "aggregation": "equal_record",
                        "weighting": "equal_record",
                        "metric": "mia.membership.record.auroc",
                        "fpr_unit": "not_applicable",
                        "target_fpr": None,
                        "fpr_policy": "not_applicable",
                        "identity_scope": "synthetic_fixture_declaration",
                        "entity_namespace": "fixture",
                        "unknown_reasons": {},
                    },
                    "metric": {
                        "semantic_id": "mia.membership.record.auroc",
                        "direction": "maximize",
                        "role": "all",
                        "unit": "dimensionless",
                    },
                    "target": "membership",
                    "known_columns": ["x"],
                    "query_binding": {
                        "ordered_query_sha256": "a" * 64,
                        "truth_binding_sha256": "b" * 64,
                        "unknown_reasons": {},
                    },
                    "bindings": {
                        "release": {
                            "state": "known",
                            "value": "c" * 64,
                            "reason": None,
                        },
                        "training_source": {
                            "state": "known",
                            "value": "d" * 64,
                            "reason": None,
                        },
                        "background_source": {
                            "state": "known",
                            "value": "e" * 64,
                            "reason": None,
                        },
                        "evaluation_source": {
                            "state": "known",
                            "value": "f" * 64,
                            "reason": None,
                        },
                        "information_budget": {
                            "state": "known",
                            "value": {
                                "allowed_inputs": ["B", "S", "query_K"],
                                "development_label_count": 0,
                                "generator_knowledge": "declared_equal",
                            },
                            "reason": None,
                        },
                        "compute_budget": {
                            "state": "known",
                            "value": {
                                "fit_calls": 1,
                                "sample_calls": 0,
                                "policy": "fixed_declared_budget",
                            },
                            "reason": None,
                        },
                        "publication_quantity": {
                            "state": "known",
                            "value": {
                                "constraint": "rows_fixed",
                                "amount": 10,
                                "unit": "record",
                                "serialization": "declared_UTF8_csv",
                            },
                            "reason": None,
                        },
                    },
                },
                {
                    "arm_id": "selected",
                    "game_signature": {
                        "schema_version": "zoo-game-signature-v2",
                        "game_id": "fixture-game",
                        "split_unit": "record",
                        "split_scope": "all_roles",
                        "membership_unit": "record",
                        "membership_inclusion": "single_record",
                        "score_aggregation_unit": "record",
                        "independent_cluster_unit": "population",
                        "privacy_unit": "record",
                        "intervention": "observational_membership",
                        "intervention_unit": "record",
                        "cardinality_policy": "fixed_records",
                        "count_visibility": "public",
                        "donor_law": "not_applicable",
                        "query_unit": "record",
                        "query_columns": ["x"],
                        "aggregation": "equal_record",
                        "weighting": "equal_record",
                        "metric": "mia.membership.record.auroc",
                        "fpr_unit": "not_applicable",
                        "target_fpr": None,
                        "fpr_policy": "not_applicable",
                        "identity_scope": "synthetic_fixture_declaration",
                        "entity_namespace": "fixture",
                        "unknown_reasons": {},
                    },
                    "metric": {
                        "semantic_id": "mia.membership.record.auroc",
                        "direction": "maximize",
                        "role": "all",
                        "unit": "dimensionless",
                    },
                    "target": "membership",
                    "known_columns": ["x"],
                    "query_binding": {
                        "ordered_query_sha256": "a" * 64,
                        "truth_binding_sha256": "b" * 64,
                        "unknown_reasons": {},
                    },
                    "bindings": {
                        "release": {
                            "state": "known",
                            "value": "c" * 64,
                            "reason": None,
                        },
                        "training_source": {
                            "state": "known",
                            "value": "d" * 64,
                            "reason": None,
                        },
                        "background_source": {
                            "state": "known",
                            "value": "e" * 64,
                            "reason": None,
                        },
                        "evaluation_source": {
                            "state": "known",
                            "value": "f" * 64,
                            "reason": None,
                        },
                        "information_budget": {
                            "state": "known",
                            "value": {
                                "allowed_inputs": ["B", "S", "query_K"],
                                "development_label_count": 0,
                                "generator_knowledge": "declared_equal",
                            },
                            "reason": None,
                        },
                        "compute_budget": {
                            "state": "known",
                            "value": {
                                "fit_calls": 1,
                                "sample_calls": 0,
                                "policy": "fixed_declared_budget",
                            },
                            "reason": None,
                        },
                        "publication_quantity": {
                            "state": "known",
                            "value": {
                                "constraint": "rows_fixed",
                                "amount": 10,
                                "unit": "record",
                                "serialization": "declared_UTF8_csv",
                            },
                            "reason": None,
                        },
                    },
                },
            ],
            "baseline_arm_id": "baseline",
            "weights": {
                "arm_coefficients": {"baseline": -1, "selected": 1},
                "within_population": "equal_complete_paired_metric_units",
                "across_populations": "equal_population",
            },
            "delta": {"value": 0.01, "unit": "dimensionless"},
            "multiplicity": {
                "family_id": "primary-family",
                "scope": ["selected-minus-baseline"],
                "method": None,
                "unknown_reason": "simultaneous_interval_method_not_yet_selected",
            },
            "population": {
                "unit": "population",
                "planned_ids": ["p0", "p1"],
                "independence_evidence_ref": None,
                "unknown_reasons": {
                    "independence_evidence_ref": "population_independence_not_verified_here"
                },
            },
            "missing": {
                "policy": "retain_planned_missing_null",
                "paired_auxiliary": "none",
                "scope_change_reason": None,
            },
            "axis_dispositions": {
                "release": {
                    "mode": "equal",
                    "reason": "Same predeclared fixed-release paired condition.",
                },
                "training_source": {
                    "mode": "equal",
                    "reason": "Same predeclared fixed-release paired condition.",
                },
                "background_source": {
                    "mode": "equal",
                    "reason": "Same predeclared fixed-release paired condition.",
                },
                "evaluation_source": {
                    "mode": "equal",
                    "reason": "Same predeclared fixed-release paired condition.",
                },
                "information_budget": {
                    "mode": "equal",
                    "reason": "Same predeclared fixed-release paired condition.",
                },
                "compute_budget": {
                    "mode": "equal",
                    "reason": "Same predeclared fixed-release paired condition.",
                },
                "publication_quantity": {
                    "mode": "equal",
                    "reason": "Same predeclared fixed-release paired condition.",
                },
            },
            "scope": "Synthetic metadata declaration of within-corpus selected versus "
            "baseline, conditional on fixed release and registered inputs.",
            "unknown_reasons": {},
        }
    ],
    "catalog": [],
}


def fixture() -> dict:
    return copy.deepcopy(_TWO_ARM)


def reseal(value: dict) -> dict:
    value["registered_contract_sha256"] = study.comparison_contract_hash(value)
    return value


def assessment(value: dict) -> dict:
    return study.validate_comparisons(value)["assessments"][0]


def opened(value: dict | None = None) -> dict:
    value = fixture() if value is None else copy.deepcopy(value)
    value["phase"] = "opened"
    value["opening_ref"] = {"event_id": "opening-0", "sha256": "9" * 64}
    return value


def question(kind: str) -> dict:
    value = fixture()
    comparison = value["comparisons"][0]
    signature = comparison["question_signature"]
    signature["kind"] = kind
    comparison["question_id"] = "question-" + kind
    if kind in ("aia_inclusion", "learning_transfer", "downstream_utility"):
        signature["comparison_type"] = "generator_process"
        comparison["axis_dispositions"]["release"]["mode"] = "intentional_treatment"
        comparison["arms"][1]["bindings"]["release"]["value"] = "1" * 64
    if kind == "aia_inclusion":
        signature["game_signature"]["intervention"] = "replace_one"
        signature["game_signature"]["donor_law"] = "predeclared_fixture_donor"
        comparison["axis_dispositions"]["training_source"]["mode"] = "intentional_treatment"
        comparison["arms"][1]["bindings"]["training_source"]["value"] = "2" * 64
        signature["metric"] = {
            "semantic_id": "aia.point_prediction.record.mae",
            "direction": "minimize",
            "role": "member",
            "unit": "attribute_unit",
        }
        signature["target"] = "attribute"
    elif kind in ("learning_transfer", "downstream_utility"):
        signature["metric"] = {
            "semantic_id": "utility.downstream_control.record.rmse",
            "direction": "minimize",
            "role": "nonmember",
            "unit": "attribute_unit",
        }
        signature["target"] = "outcome"
    elif kind == "other_corpus":
        signature["corpus_scope"] = "other_corpus_without_target_tuning"
    signature["game_signature"]["metric"] = signature["metric"]["semantic_id"]
    comparison["delta"]["unit"] = signature["metric"]["unit"]
    for arm in comparison["arms"]:
        arm["game_signature"] = copy.deepcopy(signature["game_signature"])
        arm["metric"] = copy.deepcopy(signature["metric"])
        arm["target"] = signature["target"]
    return reseal(value)


def test_external_full_fixture_hash_and_unchanged_detached_return():
    value = fixture()
    assert value["registered_contract_sha256"] == (
        "a422735a1357fd19b934e88f56b6c150858cb0471d3a1093f76c01a478912efe"
    )
    result = study.validate_comparisons(value)
    assert result["contract"] == value
    assert result["contract_sha256"] == value["registered_contract_sha256"]
    assert result["assessments"][0]["point_estimation_allowed"] is True
    assert result["assessments"][0]["equal_information_ranking"] is True
    result["contract"]["comparisons"][0]["arms"][0]["metric"]["unit"] = "changed"
    assert value["comparisons"][0]["arms"][0]["metric"]["unit"] == "dimensionless"


@pytest.mark.parametrize("kind", study.COMPARISON_QUESTION_KINDS)
def test_all_six_question_signatures_have_explicit_game_and_conditioning(kind):
    value = question(kind)
    result = assessment(value)
    assert result["point_estimation_allowed"] is True
    assert result["independent_inference_status"] == "not_established"
    expected_ranking = value["comparisons"][0]["question_signature"]["comparison_type"] == (
        "fixed_release"
    )
    assert result["equal_information_ranking"] is expected_ranking


def test_same_corpus_selection_and_other_corpus_transfer_are_distinct_questions():
    selected = fixture()
    transfer = question("other_corpus")
    a = selected["comparisons"][0]
    b = transfer["comparisons"][0]
    b["comparison_id"] = "transfer-comparison"
    b["question_id"] = "untuned-other-corpus"
    roster = [a["comparison_id"], b["comparison_id"]]
    a["multiplicity"]["scope"] = roster.copy()
    b["multiplicity"]["scope"] = roster.copy()
    selected["comparisons"].append(b)
    results = study.validate_comparisons(reseal(selected))["assessments"]
    assert len(results) == 2
    assert results[0]["question_signature_sha256"] != results[1]["question_signature_sha256"]
    b["question_id"] = a["question_id"]
    with pytest.raises(study.ComparisonValidationError) as error:
        study.validate_comparisons(reseal(selected))
    assert error.value.reason_code == "question_signature_mismatch"


@pytest.mark.parametrize(
    "field,new",
    [
        ("direction", "minimize"),
        ("role", "nonmember"),
        ("unit", "person"),
        ("semantic_id", "fixture.other_metric"),
    ],
)
def test_arm_metric_semantic_id_direction_role_and_unit_cannot_change(field, new):
    value = fixture()
    value["comparisons"][0]["arms"][1]["metric"][field] = new
    with pytest.raises(study.ComparisonValidationError) as error:
        study.validate_comparisons(reseal(value))
    assert error.value.reason_code == "metric_identity_mismatch"


@pytest.mark.parametrize(
    "field,new,code",
    [
        ("target", "other_target", "paired_semantic_mismatch"),
        ("known_columns", ["other", "x"], "paired_semantic_mismatch"),
    ],
)
def test_target_and_ordered_known_columns_do_not_join_by_shape(field, new, code):
    value = fixture()
    value["comparisons"][0]["arms"][1][field] = new
    with pytest.raises(study.ComparisonValidationError) as error:
        study.validate_comparisons(reseal(value))
    assert error.value.reason_code == code


@pytest.mark.parametrize(
    "field,code",
    [
        ("ordered_query_sha256", "ordered_query_mismatch"),
        ("truth_binding_sha256", "truth_binding_mismatch"),
    ],
)
def test_paired_query_order_and_truth_binding_mismatch_refuse(field, code):
    value = fixture()
    value["comparisons"][0]["arms"][1]["query_binding"][field] = "3" * 64
    with pytest.raises(study.ComparisonValidationError) as error:
        study.validate_comparisons(reseal(value))
    assert error.value.reason_code == code


def test_game_mismatch_uses_canonical_provider_and_game_id_alias_does_not_add_evidence():
    value = fixture()
    value["comparisons"][0]["arms"][1]["game_signature"]["game_id"] = "renamed-game"
    result = assessment(reseal(value))
    assert result["point_estimation_allowed"] is True
    value["comparisons"][0]["arms"][1]["game_signature"]["weighting"] = "equal_group"
    with pytest.raises(study.ComparisonValidationError) as error:
        study.validate_comparisons(reseal(value))
    assert error.value.reason_code == "game_signature_mismatch"


def test_fixed_release_refuses_changed_S_but_process_preserves_treatment_D_and_S():
    value = fixture()
    value["comparisons"][0]["arms"][1]["bindings"]["release"]["value"] = "4" * 64
    with pytest.raises(study.ComparisonValidationError) as error:
        study.validate_comparisons(reseal(value))
    assert error.value.reason_code == "fixed_release_mismatch"
    for kind in ("aia_inclusion", "downstream_utility"):
        result = assessment(question(kind))
        assert result["point_estimation_allowed"] is True
        assert result["equal_information_ranking"] is False


@pytest.mark.parametrize("axis", ["training_source", "background_source", "evaluation_source"])
def test_generator_process_cannot_silently_change_common_D_B_or_T(axis):
    value = question("downstream_utility")
    value["comparisons"][0]["arms"][1]["bindings"][axis]["value"] = "5" * 64
    with pytest.raises(study.ComparisonValidationError) as error:
        study.validate_comparisons(reseal(value))
    assert error.value.reason_code == "source_binding_mismatch"


@pytest.mark.parametrize("axis", ["information_budget", "compute_budget", "publication_quantity"])
def test_unknown_budget_is_retained_and_never_a_numeric_comparison(axis):
    value = fixture()
    binding = value["comparisons"][0]["arms"][1]["bindings"][axis]
    binding.update(state="unknown", value=None, reason="Actual declaration not yet supplied")
    result = assessment(reseal(value))
    assert result["point_estimation_allowed"] is False
    assert result["equal_information_ranking"] is False
    assert f"arms.selected.bindings.{axis}" in result["unknown_fields"]
    assert value["comparisons"][0]["arms"][1]["bindings"][axis]["value"] is None


def test_explicit_unequal_budget_is_conditional_contrast_and_never_equal_information_rank():
    value = fixture()
    c = value["comparisons"][0]
    c["arms"][1]["bindings"]["compute_budget"]["value"]["fit_calls"] = 2
    c["axis_dispositions"]["compute_budget"] = {
        "mode": "explicit_contrast",
        "reason": "Registered different adaptation budget",
    }
    result = assessment(reseal(value))
    assert result["point_estimation_allowed"] is True
    assert result["equal_information_ranking"] is False
    assert "explicit_contrast_not_equal_information_ranking" in result["reason_codes"]
    c["axis_dispositions"]["compute_budget"]["mode"] = "equal"
    with pytest.raises(study.ComparisonValidationError):
        study.validate_comparisons(reseal(value))


@pytest.mark.parametrize(
    "field", ["baseline_arm_id", "weights", "delta", "multiplicity", "population"]
)
def test_missing_primary_spec_refuses_even_with_reason_and_exploratory_keeps_scope(field):
    value = fixture()
    c = value["comparisons"][0]
    c[field] = None
    c["unknown_reasons"] = {field: "Not predeclared in this exploratory analysis"}
    with pytest.raises(study.ComparisonValidationError) as error:
        study.validate_comparisons(reseal(value))
    assert error.value.reason_code == "primary_spec_missing"
    c["analysis_role"] = "exploratory"
    result = study.validate_comparisons(reseal(value))
    assert result["contract"]["comparisons"][0][field] is None
    assert result["contract"]["comparisons"][0]["scope"] == c["scope"]
    assert result["assessments"][0]["independent_inference_status"] == "not_established"
    assert result["assessments"][0]["point_estimation_allowed"] is (
        field in ("delta", "multiplicity")
    )


@pytest.mark.parametrize("value", [True, -0.1, 10**400])
def test_delta_numeric_and_unit_guards_do_not_accept_bool_negative_or_float_overflow(value):
    contract = fixture()
    contract["comparisons"][0]["delta"]["value"] = value
    with pytest.raises(study.ComparisonValidationError) as error:
        study.validate_comparisons(reseal(contract))
    assert error.value.reason_code == "delta_invalid"


@pytest.mark.parametrize("value", [True, -1, 0.4, 10**400])
def test_contrast_weights_are_declared_finite_and_never_silently_normalized(value):
    contract = fixture()
    contract["comparisons"][0]["weights"]["arm_coefficients"]["selected"] = value
    with pytest.raises(study.ComparisonValidationError) as error:
        study.validate_comparisons(reseal(contract))
    assert error.value.reason_code == "weights_invalid"


def test_zero_weight_arm_is_retained_and_still_requires_paired_bindings():
    value = fixture()
    c = value["comparisons"][0]
    extra = copy.deepcopy(c["arms"][1])
    extra["arm_id"] = "declared_zero"
    c["arms"].append(extra)
    c["weights"]["arm_coefficients"]["declared_zero"] = 0
    result = study.validate_comparisons(reseal(value))
    assert len(result["contract"]["comparisons"][0]["arms"]) == 3
    extra["query_binding"]["truth_binding_sha256"] = "7" * 64
    with pytest.raises(study.ComparisonValidationError):
        study.validate_comparisons(reseal(value))


def test_multiplicity_scope_is_a_closed_declared_family_and_does_not_invent_joint_CI():
    value = fixture()
    value["comparisons"][0]["multiplicity"]["scope"] = ["unknown-comparison"]
    with pytest.raises(study.ComparisonValidationError) as error:
        study.validate_comparisons(reseal(value))
    assert error.value.reason_code == "multiplicity_scope_mismatch"
    valid = assessment(fixture())
    assert "multiplicity.method" in valid["unknown_fields"]
    assert valid["point_estimation_allowed"] is True
    assert valid["independent_inference_status"] == "not_established"


def test_registered_hash_is_independent_of_opening_phase_and_catalog_not_comparison_content():
    before = fixture()
    after = opened(before)
    assert study.comparison_contract_hash(before) == study.comparison_contract_hash(after)
    result = study.validate_comparisons(after, previous=before)
    assert result["contract_sha256"] == before["registered_contract_sha256"]
    after["comparisons"][0]["delta"]["value"] = 0.02
    with pytest.raises(study.ComparisonValidationError) as error:
        study.validate_comparisons(after, previous=before)
    assert error.value.reason_code == "registered_hash_mismatch"


def test_opening_transition_cannot_replace_the_supplied_preopening_hash_after_rehash():
    before = fixture()
    after = opened(before)
    after["comparisons"][0]["delta"]["value"] = 0.02
    with pytest.raises(study.ComparisonValidationError) as error:
        study.validate_comparisons(reseal(after), previous=before)
    assert error.value.reason_code == "opening_registration_mismatch"


@pytest.mark.parametrize("change", ["delta", "direction", "arm", "phase", "opening"])
def test_opened_primary_cannot_be_rewritten_under_same_batch_even_after_rehash(change):
    previous = opened()
    value = copy.deepcopy(previous)
    c = value["comparisons"][0]
    if change == "delta":
        c["delta"]["value"] = 0.02
    elif change == "direction":
        c["question_signature"]["metric"]["direction"] = "minimize"
        for arm in c["arms"]:
            arm["metric"]["direction"] = "minimize"
    elif change == "arm":
        c["arms"][1]["bindings"]["compute_budget"]["value"]["fit_calls"] = 2
        c["axis_dispositions"]["compute_budget"]["mode"] = "explicit_contrast"
    elif change == "phase":
        value["phase"], value["opening_ref"] = "registered", None
    else:
        value["opening_ref"]["event_id"] = "different-opening"
    with pytest.raises(study.ComparisonValidationError) as error:
        study.validate_comparisons(reseal(value), previous=previous)
    assert error.value.reason_code == "opened_batch_change"


def test_postopening_change_needs_exact_parent_new_batch_and_exploratory_status():
    previous = opened()
    value = fixture()
    value["contract_id"], value["batch_id"] = "derived-contract", "derived-batch"
    value["derived_exploratory_from"] = {
        "contract_id": previous["contract_id"],
        "batch_id": previous["batch_id"],
        "contract_sha256": previous["registered_contract_sha256"],
    }
    with pytest.raises(study.ComparisonValidationError) as error:
        study.validate_comparisons(reseal(value), previous=previous)
    assert error.value.reason_code == "derived_analysis_must_be_exploratory"
    value["comparisons"][0]["analysis_role"] = "exploratory"
    result = study.validate_comparisons(reseal(value), previous=previous)
    assert result["contract"]["derived_exploratory_from"] == value["derived_exploratory_from"]
    value["derived_exploratory_from"]["contract_sha256"] = "8" * 64
    with pytest.raises(study.ComparisonValidationError) as error:
        study.validate_comparisons(reseal(value), previous=previous)
    assert error.value.reason_code == "opened_batch_change"


def test_opened_batch_accepts_catalog_additions_and_new_view_deferral_revision():
    previous = opened()
    previous["catalog"] = [
        {
            "entry_id": "future-1",
            "description": "Unevaluated mechanism",
            "deferral_reason": "Implementation pending",
            "next_condition": "Bind actual source and settings",
        }
    ]
    value = copy.deepcopy(previous)
    value["catalog"][0]["deferral_reason"] = "Actual source now awaiting independent review"
    value["catalog"].append(
        {
            "entry_id": "future-2",
            "description": "Another mechanism",
            "deferral_reason": "Backend not yet measured",
            "next_condition": "Measure declared backend and memory",
        }
    )
    result = study.validate_comparisons(value, previous=previous)
    assert result["contract_sha256"] == previous["registered_contract_sha256"]
    assert len(result["contract"]["catalog"]) == 2
    assert previous["catalog"][0]["deferral_reason"] == "Implementation pending"


def test_unknown_query_blocks_pair_while_unknown_outer_unit_keeps_descriptive_status_separate():
    for context in ("query", "game"):
        value = fixture()
        c = value["comparisons"][0]
        if context == "query":
            for arm in c["arms"]:
                arm["query_binding"]["ordered_query_sha256"] = None
                arm["query_binding"]["unknown_reasons"] = {
                    "ordered_query_sha256": "Original ordered query binding unavailable",
                }
        else:
            for game in [
                c["question_signature"]["game_signature"],
                *[a["game_signature"] for a in c["arms"]],
            ]:
                game["independent_cluster_unit"] = None
                game["unknown_reasons"] = {"independent_cluster_unit": "Unestablished cluster"}
        result = assessment(reseal(value))
        assert result["point_estimation_allowed"] is (context == "game")
        assert result["unknown_fields"]
        assert result["independent_inference_status"] == "not_established"
        assert result["population_interval"] is None
        if context == "game":
            assert result["descriptive_point_status"] == "eligible_from_declared_bindings"
            for comparison in result["game_comparisons"]:
                assert comparison["result"]["comparable"] is False
                assert comparison["result"]["unknown_fields"] == ["independent_cluster_unit"]
                assert comparison["result"]["differences"] == {}


def test_metadata_has_no_declared_artifact_IO_and_refs_do_not_verify_independence(monkeypatch):
    value = opened()
    value["comparisons"][0]["population"]["independence_evidence_ref"] = {
        "run_id": "evaluator-held-run",
        "artifact": {
            "path": "private/truth.json",
            "sha256": "6" * 64,
            "bytes": 10,
        },
    }
    value["comparisons"][0]["population"]["unknown_reasons"] = {}
    value = reseal(value)

    def forbidden(*args, **kwargs):
        pytest.fail("Metadata validation attempted artifact IO")

    monkeypatch.setattr(artifacts, "verify", forbidden)
    monkeypatch.setattr(artifacts, "read_json", forbidden)
    monkeypatch.setattr(artifacts, "publish", forbidden)
    monkeypatch.setattr(Path, "read_bytes", forbidden)
    monkeypatch.setattr(Path, "read_text", forbidden)
    result = assessment(value)
    assert result["point_estimation_allowed"] is True
    assert result["independent_inference_status"] == "not_established"
    assert "population_independence_not_verified_here" in result["reason_codes"]


@pytest.mark.parametrize(
    "case",
    ["extra", "missing", "nonfinite", "cycle", "duplicate", "malformed_hash", "wrong_version"],
)
def test_strict_plain_metadata_refuses_before_any_semantic_result(case):
    value = fixture()
    if case == "extra":
        value["extra"] = 1
    elif case == "missing":
        value.pop("comparisons")
    elif case == "nonfinite":
        value["comparisons"][0]["delta"]["value"] = float("inf")
    elif case == "cycle":
        value["catalog"].append(value)
    elif case == "duplicate":
        value["comparisons"].append(copy.deepcopy(value["comparisons"][0]))
    elif case == "malformed_hash":
        value["registered_contract_sha256"] = "short"
    else:
        value["schema_version"] = "study-contract-v1"
    with pytest.raises(study.ComparisonValidationError):
        study.validate_comparisons(value)


def test_column_names_remain_nonempty_text_rather_than_identifier_restricted():
    value = fixture()
    c = value["comparisons"][0]
    c["question_signature"]["known_columns"] = ["column with spaces", "測定値"]
    c["question_signature"]["game_signature"]["query_columns"] = ["column with spaces", "測定値"]
    for arm in c["arms"]:
        arm["known_columns"] = ["column with spaces", "測定値"]
        arm["game_signature"]["query_columns"] = ["column with spaces", "測定値"]
    assert assessment(reseal(value))["point_estimation_allowed"] is True


def test_all_legacy_source_prefix_and_existing_cross_objective_guard_stay_exact():
    source = Path(study.__file__).read_bytes()
    assert hashlib.sha256(source[:_BASELINE_BYTES]).hexdigest() == _BASELINE_SHA
    tree = ast.parse(source.decode())
    names = [n.name for n in tree.body if isinstance(n, (ast.FunctionDef, ast.ClassDef))]
    assert len(names) == len(set(names))
    cross = Path(study.__file__).with_name("cross_evaluation.py").read_text()
    guard = next(
        n
        for n in ast.parse(cross).body
        if isinstance(n, ast.FunctionDef) and n.name == "validate_config"
    )
    segment = ast.get_source_segment(cross, guard)
    assert hashlib.sha256(segment.encode()).hexdigest() == _CROSS_GUARD_SOURCE_SHA
    assert 'objective["metric"] != "mean_auc"' in segment
    assert 'objective["direction"] != "maximize"' in segment
