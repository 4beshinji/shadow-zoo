"""Synthetic literal mapping fixtures; no paper reproduction or method execution."""

import copy
import dataclasses
import hashlib

import pytest

from shadow_zoo import artifacts
from shadow_zoo.audit_sources import ReferenceArtifacts
from shadow_zoo.hypothesis_sources import CORRESPONDENCE, SourceMappingError, SourceReviewRequest
from shadow_zoo.hypothesis_workflow import HypothesisSpec
from shadow_zoo.literature_registry import LiteratureRegistry

CONTENT = b"Synthetic public source specification: score(x)=x; not an external paper."
TIME = "2026-10-17T00:00:00Z"
CUTOFF = "2026-10-18T00:00:00Z"


def raw_fixture(mechanism="quantization_ties", *, content=CONTENT,
                uses=("world_design",), acquired=True, present=True):
    """Literal portable builder for R03; raw dictionaries only, no candidate call."""
    spec = {"schema_version": "shadow-zoo-hypothesis-workflow-v1", "hypothesis_id": "h0",
            "parent_hypothesis_ids": [], "game": {"id": "g0", "definition": "Synthetic metadata"},
            "estimand": {"id": "proposal_difference", "definition": "Not observed performance"},
            "baseline": {"id": "unexecuted_control", "reference_sha256": "b"*64},
            "visible_inputs": [{"role": "public_reference", "contract_sha256": "c"*64}],
            "roles": {role: {"definition": role+" metadata", "contract_sha256": "d"*64}
                      for role in ["fit", "selection", "calibration", "confirmation"]},
            "falsifier": "The declared difference is absent under the declared control"}
    card = {"card_id": "public-spec", "work_id": "synthetic-fixture", "title": "Synthetic spec",
            "authors": ["Fixture author"], "year": 2026,
            "url": "https://example.invalid/synthetic-spec", "source_type": "original_spec",
            "revision": "fixture-v1", "revision_status": "fixed", "commit": None,
            "published_at": TIME, "retrieved_at": TIME, "sections": ["section1", "score"],
            "content_sha256": hashlib.sha256(content).hexdigest(), "terms": "MIT",
            "acquisition_status": "imported", "import_origin": {"kind": "manual",
                "recorded_at": TIME, "evidence_ref": "Synthetic local fixture only"},
            "unknown_reasons": {"commit": "Not an original implementation"},
            "next_condition": "Independent mapping and method audit still required",
            "supersedes": [], "relationship": {"kind": "initial", "reason": None},
            "annotations": {"content_role": "public_reference", "target_contact": "none"},
            "reference_id": "public-spec"}
    if not acquired:
        for field in ["authors", "year", "revision", "commit", "published_at", "retrieved_at",
                      "content_sha256", "terms", "reference_id"]:
            card[field] = None
        card.update(revision_status="unknown", acquisition_status="not_acquired",
                    import_origin=None)
        card["unknown_reasons"] = {field: "Fixture source not obtained" for field in
                                  ["authors", "year", "revision", "commit", "published_at",
                                   "retrieved_at", "content_sha256", "terms", "reference_id"]}
    card_id = "public-spec" if present else None
    known = acquired and present
    correspondence = {key: {"card_id": card_id, "locations": ["score"] if present else [],
        "original": "Synthetic score(x)=x" if known else None,
        "proposed": "Synthetic "+key+" mapping, not an executed method",
        "difference": ("Explicit adaptation of "+key
                       if mechanism == "missingness_mechanism" else None),
        "status": "adaptation" if known and mechanism == "missingness_mechanism" else (
            "matching" if known else "unconfirmed"),
        "unconfirmed_reason": None if known else "Original source/symbol not obtained"}
        for key in sorted(CORRESPONDENCE)}
    declarations = {
        "quantization_ties": "Deterministic quantization ties may change neighbor answers",
        "missingness_mechanism": "Visible missingness indicators may change conditional prediction",
        "time_window_contrast": "Declared pre-cutoff windows may expose temporal contrast",
    }
    use = {"card_id": "public-spec", "allowed_uses": list(uses),
           "consideration_permission": "permitted", "worker_permission": "permitted",
           "worker_input": {"role": "public_reference", "contract_sha256": "c"*64}
               if set(uses)-{"world_design"} else None,
           "content_role": "public_reference", "target_contact": "none", "available_at": TIME,
           "external_background": False, "rights_basis": "Synthetic MIT fixture declaration",
           "next_condition": "Separate source/permission review before execution"}
    declaration = {"mapping_id": mechanism+"-request", "classification": "estimator_adaptation",
        "mechanism_kind": mechanism, "prediction": declarations[mechanism],
        "control": copy.deepcopy(spec["baseline"]), "falsifier": spec["falsifier"],
        "cutoff": CUTOFF, "correspondence": correspondence,
        "claims": [{"kind": "reported_fact" if known else "inference",
                    "text": "Synthetic declaration, not verified science", "card_id": card_id,
                    "locations": ["score"] if present else []},
                   {"kind": "mechanism_proposal", "text": declarations[mechanism],
                    "card_id": None, "locations": []}],
        "source_uses": [use] if present else [],
        "required_sources": [] if known else ["Acquire original source and fixed symbols"],
        "audit_starting_points": [{"card_id": card_id, "symbol": "score" if known else None,
            "unconfirmed_reason": None if known else "Original implementation not obtained",
            "next_condition": "Compare actual symbol and all settings independently"}],
        "next_condition": "Source-bound independent mapping review, then method-specific audit"}
    registry = {"schema_version": "shadow-zoo-literature-v1",
                "cards": {"public-spec": card} if present else {}}
    return spec, registry, declaration, copy.deepcopy(spec)


def request(raw):
    spec, registry, declaration, current = raw
    return SourceReviewRequest(HypothesisSpec(spec), LiteratureRegistry(registry), declaration,
                               current_spec=HypothesisSpec(current))


def primary_store(tmp_path, raw, *, content=CONTENT):
    card = raw[1]["cards"]["public-spec"]
    (tmp_path/"source.txt").write_bytes(content)
    reference = {"reference_id": "public-spec", "kind": "original_spec", "locator": card["url"],
        "sha256": card["content_sha256"], "acquisition_status": "acquired",
        "artifact_integrity": {"status": "verified", "evidence_ref": "Synthetic declaration",
                               "reason": "Existing G03 checks actual fixture bytes"},
        "spec_id": "synthetic-only", "revision": "fixture-v1", "sections": ["section1"],
        "symbols": ["score"]}
    entry = {"reference": reference, "url": card["url"], "revision": card["revision"],
        "retrieved_on": "2026-10-17", "byte_length": len(CONTENT),
        "sha256": card["content_sha256"], "artifact_location": {"root_id": "fixture",
        "path": "source.txt"}, "viewing_scope": card["sections"], "status": "acquired",
        "reason": "Synthetic local fixture; not an original paper", "parent_reference_id": None}
    return ReferenceArtifacts({"schema_version": "method-audit-reference-store-v1",
                               "references": {"public-spec": entry}}, {"fixture": tmp_path})


@pytest.mark.parametrize("mechanism", ["quantization_ties", "missingness_mechanism",
                                      "time_window_contrast"])
def test_three_literal_mechanisms_keep_prediction_control_falsifier_and_unknowns(mechanism):
    raw = raw_fixture(mechanism)
    result = request(raw)
    value = result.as_dict()
    assert type(result.hypothesis_spec) is HypothesisSpec
    assert result.hypothesis_spec.as_dict() == raw[0]
    assert value["hypothesis_spec_sha256"] == HypothesisSpec(raw[0]).sha256
    assert value["literature_registry_sha256"] == LiteratureRegistry(raw[1]).digest
    assert value["declaration"]["prediction"] == raw[2]["prediction"]
    assert value["declaration"]["control"] == raw[0]["baseline"]
    assert value["declaration"]["falsifier"] == raw[0]["falsifier"]
    assert set(value["declaration"]["correspondence"]) == set(CORRESPONDENCE)
    assert value["status"] == "review_pending"
    assert value["mapping_comparison_status"] == "review_pending"
    assert not value["method_connection_approved"] and not value["performance_support"]
    assert not value["worker_input_authorized"]
    assert value["claim_verification"] == "unconfirmed_declaration"
    if mechanism == "missingness_mechanism":
        assert value["declaration"]["correspondence"]["preprocessing"]["status"] == "adaptation"
        assert value["declaration"]["correspondence"]["preprocessing"]["difference"] is not None


@pytest.mark.parametrize("acquired,present", [(False, True), (True, False)])
def test_missing_card_or_original_bytes_remains_catalogued(acquired, present):
    result = request(raw_fixture(acquired=acquired, present=present))
    value = result.as_dict()
    assert value["status"] == "review_pending"
    assert value["declaration"]["required_sources"]
    assert value["next_conditions"]
    assert not any(v["eligible_uses"] for v in result.card_permissions.values())
    assert not value["method_connection_approved"]
    assert value["declaration"]["audit_starting_points"][0]["unconfirmed_reason"]


@pytest.mark.parametrize("uses", [("world_design",), ("world_design", "attack_fit"),
                                  ("world_design", "attack_fit", "attack_predict")])
def test_permissions_are_explicit_declarations_separate_from_method_approval(uses):
    result = request(raw_fixture(uses=uses))
    permission = result.card_permissions["public-spec"]
    assert permission["declared_allowed_uses"] == list(uses)
    assert permission["eligible_uses"] == sorted(uses)
    assert permission["worker_input_authorized"] is False
    assert result.as_dict()["status"] == "review_pending"
    assert result.source_card("public-spec")["terms"] == "MIT"


@pytest.mark.parametrize("fault", ["confirmation_truth", "evaluator_metadata", "target_contact",
    "relabelled_truth", "card_target_contact", "future_available", "future_publication",
    "future_retrieval", "outside_role", "outside_contract", "external_background_old_game",
    "role_contract_changed", "same_ID_changed_spec", "research_only_attack"])
def test_input_game_violations_remain_requests_and_do_not_authorize_existing_game(fault):
    raw = raw_fixture(uses=("world_design", "attack_fit", "attack_predict"))
    spec, registry, declaration, _ = raw
    use = declaration["source_uses"][0]
    card = registry["cards"]["public-spec"]
    if fault in {"confirmation_truth", "evaluator_metadata"}:
        use["content_role"] = card["annotations"]["content_role"] = fault
    elif fault == "target_contact":
        use["target_contact"] = "current_confirmation"
    elif fault == "relabelled_truth":
        card["annotations"]["content_role"] = "confirmation_truth"
    elif fault == "card_target_contact":
        card["annotations"]["target_contact"] = "current_confirmation"
    elif fault.startswith("future_"):
        target, key = (use, "available_at") if fault == "future_available" else (
            card, "published_at" if fault == "future_publication" else "retrieved_at")
        target[key] = "2026-10-18T00:00:01Z"
    elif fault == "outside_role":
        use["worker_input"]["role"] = "hidden_confirmation"
    elif fault == "outside_contract":
        use["worker_input"]["contract_sha256"] = "f"*64
    elif fault == "external_background_old_game":
        use["external_background"] = True
    elif fault == "role_contract_changed":
        spec["roles"]["fit"]["contract_sha256"] = "f"*64
    elif fault == "same_ID_changed_spec":
        spec["estimand"]["definition"] = "Changed under reused ID"
    else:
        use["content_role"] = card["annotations"]["content_role"] = "research_only"
    result = request(raw)
    assert result.as_dict()["status"] == "input_game_change_required"
    assert not set(result.card_permissions["public-spec"]["eligible_uses"])-{"world_design"}
    assert not result.as_dict()["worker_input_authorized"]


@pytest.mark.parametrize("new_id,new_game,parent", [(False, True, True), (True, False, True),
    (True, True, False), (True, True, True)])
def test_external_background_requires_new_hypothesis_game_and_explicit_parent(
    new_id, new_game, parent,
):
    raw = raw_fixture(uses=("world_design", "attack_fit"))
    spec, _, declaration, _ = raw
    spec["hypothesis_id"] = "h1" if new_id else "h0"
    spec["game"]["id"] = "g1" if new_game else "g0"
    spec["parent_hypothesis_ids"] = ["h0"] if parent and new_id else []
    declaration["source_uses"][0]["external_background"] = True
    result = request(raw)
    assert result.as_dict()["status"] == ("review_pending" if new_id and new_game and parent else (
        "input_game_change_required"))
    assert result.as_dict()["method_connection_approved"] is False


@pytest.mark.parametrize("permission", ["consideration_permission", "worker_permission"])
def test_no_permission_is_inferred_from_a_source_card(permission):
    raw = raw_fixture(uses=("world_design", "attack_fit"))
    raw[2]["source_uses"][0][permission] = "unverified"
    result = request(raw)
    assert result.as_dict()["status"] == "review_pending"
    forbidden = "world_design" if permission == "consideration_permission" else "attack_fit"
    assert forbidden not in result.card_permissions["public-spec"]["eligible_uses"]


@pytest.mark.parametrize("fault", [
    "missing_time", "unknown_contact", "unknown_role", "rights_unknown", "card_unknown_contact",
])
def test_unverified_availability_role_rights_stay_pending_without_eligible_uses(fault):
    raw = raw_fixture(uses=("world_design", "attack_fit"))
    use = raw[2]["source_uses"][0]
    if fault == "missing_time":
        use["available_at"] = None
    elif fault == "unknown_contact":
        use["target_contact"] = "unknown"
    elif fault == "card_unknown_contact":
        raw[1]["cards"]["public-spec"]["annotations"]["target_contact"] = "unknown"
    elif fault == "unknown_role":
        use["content_role"] = "unknown"
        raw[1]["cards"]["public-spec"]["annotations"] = {}
    else:
        card = raw[1]["cards"]["public-spec"]
        card["terms"] = None
        card["unknown_reasons"]["terms"] = "Not obtained"
    result = request(raw)
    assert result.as_dict()["status"] == "review_pending"
    assert result.card_permissions["public-spec"]["eligible_uses"] == []


def test_literal_primary_byte_verification_is_separate_and_detects_later_byte_drift(tmp_path):
    raw = raw_fixture()
    result = request(raw)
    before = result.as_dict()
    evidence = result.verify_primary(primary_store(tmp_path, raw))
    assert evidence["all_sources_verified"] is True
    assert evidence["per_card"]["public-spec"]["byte_evidence"]["reference_bytes_verified"] is True
    assert not evidence["human_comparison_verified"] and not evidence["method_connection_approved"]
    assert not evidence["performance_support"] and not evidence["issuer_authenticated"]
    assert result.as_dict() == before
    (tmp_path/"source.txt").write_bytes(b"changed primary bytes")
    with pytest.raises(ValueError, match="reference_unverified"):
        result.verify_primary(primary_store(tmp_path, raw, content=b"changed primary bytes"))


def test_unacquired_primary_stays_pending_and_empty_set_is_not_verified(tmp_path):
    empty = ReferenceArtifacts({"schema_version": "method-audit-reference-store-v1",
                               "references": {}}, {"fixture": tmp_path})
    for raw in [raw_fixture(acquired=False), raw_fixture(present=False)]:
        result = request(raw)
        evidence = result.verify_primary(empty)
        assert not evidence["all_sources_verified"] and not evidence["per_card"]
        assert result.as_dict()["status"] == "review_pending"


@pytest.mark.parametrize("field,value", [
    ("status", "validated"), ("method_connection_approved", True),
    ("method_connection_approved", 0), ("performance_support", True),
    ("worker_input_authorized", True), ("hypothesis_spec_sha256", "0"*64),
    ("literature_registry_sha256", "0"*64), ("mapping_comparison_status", "accepted")])
def test_serialized_request_cannot_promote_status_or_borrow_other_binding(field, value):
    raw = request(raw_fixture()).as_dict()
    raw[field] = value
    with pytest.raises(SourceMappingError, match="derived_binding_differs"):
        SourceReviewRequest.from_dict(raw)


def test_canonical_roundtrip_hash_detachment_and_no_secondary_persistence(tmp_path, monkeypatch):
    import socket

    monkeypatch.setattr(socket, "create_connection", lambda *_: pytest.fail("Unexpected network"))
    raw = raw_fixture()
    result = request(raw)
    digest = result.sha256
    assert digest == artifacts.fingerprint(result.as_dict())
    raw[2]["prediction"] = "Caller mutated"
    result.as_dict()["declaration"]["prediction"] = "Detached mutated"
    result.source_card("public-spec")["terms"] = "Detached mutated"
    result.registry._raw = b"{}"  # The property returns a fresh actual canonical type.
    assert result.sha256 == digest and result.source_card("public-spec")["terms"] == "MIT"
    assert SourceReviewRequest.from_dict(result.as_dict()).sha256 == digest
    artifacts.publish_json(tmp_path/"request.json", result.as_dict())
    restored = SourceReviewRequest.from_dict(artifacts.read_json(tmp_path/"request.json"))
    assert restored.sha256 == digest
    with pytest.raises(dataclasses.FrozenInstanceError):
        result._raw = b"changed"


@pytest.mark.parametrize("fault", ["unknown_field", "missing_correspondence", "unsupported_kind",
    "unsupported_classification", "control", "falsifier", "cutoff_no_tz", "bad_cutoff",
    "location", "unknown_reason", "adaptation_difference", "original_without_card",
    "bad_claim", "reported_fact_without_card", "symbol", "missing_audit_start",
    "unsupported_use", "duplicate_use", "bad_worker_hash", "bool_background",
    "unknown_permission", "unknown_role", "unhashable_kind", "unhashable_classification"])
def test_closed_mapping_and_malformed_contract_reject(fault):
    raw = raw_fixture()
    d = raw[2]
    if fault == "unknown_field":
        d["extra"] = True
    elif fault == "missing_correspondence":
        d["correspondence"].pop("ties")
    elif fault == "unsupported_kind":
        d["mechanism_kind"] = "trained_model_substitute"
    elif fault == "unsupported_classification":
        d["classification"] = "accepted_paper"
    elif fault == "control":
        d["control"]["id"] = "other"
    elif fault == "falsifier":
        d["falsifier"] = "Not the canonical hypothesis"
    elif fault == "cutoff_no_tz":
        d["cutoff"] = "2026-10-18T00:00:00"
    elif fault == "bad_cutoff":
        d["cutoff"] = "not a date"
    elif fault == "location":
        d["correspondence"]["formula"]["locations"] = ["not viewed"]
    elif fault == "unknown_reason":
        d["correspondence"]["formula"].update(status="unconfirmed", unconfirmed_reason=None)
    elif fault == "adaptation_difference":
        d["correspondence"]["formula"].update(status="adaptation", difference=None)
    elif fault == "original_without_card":
        d["correspondence"]["formula"].update(card_id=None, locations=[])
    elif fault == "bad_claim":
        d["claims"][0]["kind"] = "performance_supported"
    elif fault == "reported_fact_without_card":
        d["claims"][0].update(card_id=None, locations=[])
    elif fault == "symbol":
        d["audit_starting_points"][0]["symbol"] = "unknown original symbol"
    elif fault == "missing_audit_start":
        d["audit_starting_points"] = []
    elif fault == "unsupported_use":
        d["source_uses"][0]["allowed_uses"] = ["confirmation_truth"]
    elif fault == "duplicate_use":
        d["source_uses"].append(copy.deepcopy(d["source_uses"][0]))
    elif fault == "bad_worker_hash":
        d["source_uses"][0]["worker_input"] = {"role": "public_reference", "contract_sha256": "bad"}
    elif fault == "bool_background":
        d["source_uses"][0]["external_background"] = 1
    elif fault == "unknown_permission":
        d["source_uses"][0]["worker_permission"] = "automatic"
    elif fault == "unknown_role":
        d["source_uses"][0]["content_role"] = "private_truth_renamed"
    elif fault == "unhashable_kind":
        d["mechanism_kind"] = []
    else:
        d["classification"] = {}
    with pytest.raises(ValueError):
        request(raw)


@pytest.mark.parametrize("value", [float("nan"), float("inf"), (), {1: "bad"}, b"bad"])
def test_nonfinite_or_non_native_declarations_are_not_coerced(value):
    raw = raw_fixture()
    raw[2]["prediction"] = value
    with pytest.raises(SourceMappingError):
        request(raw)


def test_typed_providers_not_replaced_and_unbound_card_not_borrowed(tmp_path):
    raw = raw_fixture()
    with pytest.raises(SourceMappingError, match="typed_hypothesis_required"):
        SourceReviewRequest(raw[0], LiteratureRegistry(raw[1]), raw[2],
                            current_spec=HypothesisSpec(raw[3]))
    with pytest.raises(SourceMappingError, match="typed_registry_required"):
        SourceReviewRequest(HypothesisSpec(raw[0]), raw[1], raw[2],
                            current_spec=HypothesisSpec(raw[3]))
    result = request(raw)
    with pytest.raises(SourceMappingError, match="typed_reference_store_required"):
        result.verify_primary({})
    with pytest.raises(SourceMappingError, match="source_not_bound_to_request"):
        result.source_card("other-card")
