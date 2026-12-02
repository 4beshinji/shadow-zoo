"""Explicit v2 game semantics with legacy v1 compatibility; no method execution."""

import copy
from dataclasses import FrozenInstanceError

import pytest

from shadow_zoo.study_contract import (
    GAME_V2_FIELDS,
    GameSignature,
    compare_game_signature,
    validate_claim,
    validate_study_contract,
)


@pytest.fixture
def game():
    return {
        "schema_version": "zoo-game-signature-v2", "game_id": "row-observational-mia",
        "split_unit": "record", "split_scope": "all_roles", "membership_unit": "record",
        "membership_inclusion": "single_record", "score_aggregation_unit": "record",
        "independent_cluster_unit": "population", "privacy_unit": "record",
        "intervention": "observational_membership", "intervention_unit": "record",
        "cardinality_policy": "fixed_records", "count_visibility": "public",
        "donor_law": "not_applicable", "query_unit": "record", "query_columns": ["x", "y"],
        "aggregation": "none", "weighting": "equal_population", "metric": "AUROC",
        "fpr_unit": "record", "target_fpr": 0.05, "fpr_policy": "higher-quantile-strict-gt-v1",
        "identity_scope": "artificial source IDs only", "entity_namespace": "fixture-v1",
        "unknown_reasons": {},
    }


def declared_claim(game):
    return {
        "claim_id": "fixture-claim", "question_id": "declared-game", "claim_type": "interface",
        "estimand": "Acceptance of explicit game metadata",
        "game_signature": copy.deepcopy(game),
        "scope": {
            "workflow": "fixture", "population": "artificial", "sampling_rule": "fixture-only",
            "corpus_revision": "fixture-v1", "generator_revision": "not_applicable",
            "calibration": "declared policy only", "primary_contrast": "same-game metadata",
            "run_anchor": "fixture-anchor", "disclosure_history": "not_opened",
        },
        "input_authority": {"actor": "evaluator", "visible_inputs": ["metadata"],
                            "hidden_inputs": ["truth"]},
        "role": "documentation", "independent_unit": "population",
        "implementation_state": "implemented", "support_state": "not_assessed",
        "evidence_state": "not_provided", "evidence_refs": [], "claim_refs": [],
        "unknown_reasons": {}, "transfer": None, "formal_guarantee": None,
    }


def test_explicit_v2_signature_is_immutable_and_round_trips(game):
    value = GameSignature.from_dict(game)
    assert set(value.as_dict()) == set(GAME_V2_FIELDS)
    assert value.as_dict() == game
    game["query_columns"].append("mutated")
    assert value.query_columns == ("x", "y")
    with pytest.raises(FrozenInstanceError):
        value.split_unit = "person"
    copied = value.as_dict()
    copied["query_columns"].append("changed-copy")
    assert value.query_columns == ("x", "y")


@pytest.mark.parametrize("kind", ["row", "row-aia", "person", "household"])
def test_four_distinct_game_examples(game, kind):
    if kind == "row-aia":
        game.update(game_id="row-replacement-aia", intervention="replace_one", metric="MAE",
                    fpr_unit="not_applicable", target_fpr=None, fpr_policy="not_applicable",
                    donor_law="one independent control record")
    elif kind == "person":
        game.update(game_id="person-all-visits", split_unit="household", membership_unit="person",
                    membership_inclusion="all_records", score_aggregation_unit="person",
                    independent_cluster_unit="facility", intervention="replace_one",
                    intervention_unit="person", cardinality_policy="fixed_membership_units",
                    metric="MAE", fpr_unit="not_applicable", target_fpr=None,
                    fpr_policy="not_applicable", aggregation="mean_record_loss",
                    donor_law="all records of declared donor person")
    elif kind == "household":
        game.update(game_id="household-membership", split_unit="household",
                    membership_unit="household", membership_inclusion="all_records",
                    score_aggregation_unit="household", intervention_unit="household",
                    cardinality_policy="variable_records", fpr_unit="household", aggregation="max")
    assert GameSignature.from_dict(game).as_dict() == game
    assert "physical_person_verified" not in game


@pytest.mark.parametrize("field,value", [
    ("split_unit", "household"), ("split_scope", "within_role"),
    ("score_aggregation_unit", "person"), ("independent_cluster_unit", "facility"),
    ("privacy_unit", "person"), ("count_visibility", "hidden"),
    ("donor_law", "different donor distribution"), ("query_unit", "person"),
    ("query_columns", ["y", "x"]), ("aggregation", "mean"),
    ("weighting", "equal_record"), ("metric", "accuracy"), ("fpr_unit", "group"),
    ("target_fpr", 0.1), ("fpr_policy", "other-policy-v1"),
    ("identity_scope", "different collection window"), ("entity_namespace", "other-source"),
])
def test_comparison_lists_exact_semantic_difference(game, field, value):
    other = copy.deepcopy(game)
    other[field] = value
    before = copy.deepcopy(game)
    comparison = compare_game_signature(game, other)
    assert not comparison["comparable"]
    assert comparison["differences"] == {field: {"left": game[field], "right": value}}
    assert comparison["unknown_fields"] == []
    assert game == before


def test_label_alias_does_not_create_another_game_or_independent_unit(game):
    other = copy.deepcopy(game)
    other["game_id"] = "renamed"
    result = compare_game_signature(game, other)
    assert result["comparable"]
    assert not result["differences"]
    assert result["game_ids"] == [game["game_id"], "renamed"]
    assert "physical_person_verified" not in result


def test_unknown_cluster_is_preserved_without_certifying_comparability(game):
    game.update(independent_cluster_unit=None,
                unknown_reasons={"independent_cluster_unit": "Owner evidence not supplied"})
    result = compare_game_signature(GameSignature.from_dict(game), game)
    assert not result["comparable"]
    assert result["differences"] == {}
    assert result["unknown_fields"] == ["independent_cluster_unit"]


@pytest.mark.parametrize("field,value", [
    ("schema_version", "v1"), ("game_id", "../unsafe"), ("query_columns", ["x", "x"]),
    ("query_columns", "xy"), ("query_columns", ("x", "y")),
    ("membership_inclusion", "all_records"), ("intervention_unit", "person"),
    ("split_scope", "implicit"), ("count_visibility", "inferred"),
    ("independent_cluster_unit", None), ("unknown_reasons", {"other": "unknown"}),
    ("target_fpr", True), ("target_fpr", -0.1), ("target_fpr", 1.1),
    ("target_fpr", float("nan")), ("target_fpr", float("inf")),
    ("target_fpr", 10 ** 400), ("target_fpr", None),
    ("fpr_policy", "not_applicable"), ("fpr_unit", "not_applicable"),
])
def test_invalid_declarations_are_rejected_with_field(game, field, value):
    game[field] = value
    with pytest.raises(ValueError, match=field if field != "fpr_unit" else "target_fpr"):
        GameSignature.from_dict(game)


def test_extra_fields_are_not_identity_certificates(game):
    game["physical_person_verified"] = True
    with pytest.raises(ValueError, match="unknown fields.*physical_person_verified"):
        GameSignature.from_dict(game)


@pytest.mark.parametrize("target", [0, 0.0, 1, 1.0])
def test_fpr_endpoints_are_explicit_finite_targets(game, target):
    game["target_fpr"] = target
    assert GameSignature.from_dict(game).target_fpr == target


def test_add_remove_cannot_claim_fixed_record_count(game):
    game["intervention"] = "add_remove"
    with pytest.raises(ValueError, match="cardinality_policy"):
        GameSignature.from_dict(game)
    game["cardinality_policy"] = "variable_records"
    assert GameSignature.from_dict(game).intervention == "add_remove"
    game.update(intervention="replace_one")
    with pytest.raises(ValueError, match="cardinality_policy"):
        GameSignature.from_dict(game)


def test_v2_claims_require_explicit_version_and_keep_v1_strict(game):
    claim = declared_claim(game)
    assert validate_claim(claim, schema_version="study-contract-v2") == claim
    with pytest.raises(ValueError, match="game_signature"):
        validate_claim(claim)
    old = {k: game[k] for k in (
        "split_unit", "membership_unit", "intervention", "count_visibility", "donor_law",
        "query_columns", "aggregation", "weighting", "metric",
    )}
    old["score_unit"] = "record"
    claim["game_signature"] = old
    assert validate_claim(claim) == claim
    with pytest.raises(ValueError, match="game_signature"):
        validate_claim(claim, schema_version="study-contract-v2")
    with pytest.raises(ValueError, match="game_signature"):
        compare_game_signature(old, old)


def test_primary_contrast_uses_complete_v2_signature(game):
    first = declared_claim(game)
    second = copy.deepcopy(first)
    second.update(claim_id="second")
    second["game_signature"]["game_id"] = "alias"
    contract = {"schema_version": "study-contract-v2", "claims": [first, second], "evidence": []}
    assert validate_study_contract(contract) == contract
    second["game_signature"]["target_fpr"] = 0.1
    with pytest.raises(ValueError, match="second: game_signature"):
        validate_study_contract(contract)
    second["question_id"] = "different-question"
    assert validate_study_contract(contract) == contract
