"""Pure envelope tests, independent of all section calculation implementations."""

import copy
import itertools
import json
from pathlib import Path

import pytest

from shadow_zoo import artifacts
from shadow_zoo import study_report as reports


@pytest.fixture
def claim():
    """A separate interface declaration; it makes no performance assertion."""
    return {
        "claim_id": "fixture-claim", "question_id": "report-envelope", "claim_type": "interface",
        "estimand": "Metadata envelope behavior on a finite fixture",
        "game_signature": {
            "split_unit": "record", "membership_unit": "record", "score_unit": "record",
            "intervention": "observational_membership", "count_visibility": "public",
            "donor_law": "not_applicable", "query_columns": ["x"],
            "aggregation": "none", "weighting": "equal_record", "metric": "not_applicable",
        },
        "scope": {
            "workflow": "fixture", "population": "artificial table", "sampling_rule": "none",
            "corpus_revision": "fixture-v1", "generator_revision": "not_applicable",
            "calibration": "not_applicable", "primary_contrast": "metadata acceptance",
            "run_anchor": "fixture-anchor", "disclosure_history": "fixture-only",
        },
        "input_authority": {"actor": "evaluator", "visible_inputs": ["metadata"],
                            "hidden_inputs": ["truth"]},
        "role": "evaluator", "independent_unit": None, "implementation_state": "implemented",
        "support_state": "not_assessed", "evidence_state": "not_provided",
        "evidence_refs": [], "claim_refs": [],
        "unknown_reasons": {"independent_unit": "Not established by metadata"},
        "transfer": None, "formal_guarantee": None,
    }


@pytest.fixture
def envelope(claim, tmp_path):
    artifacts.publish_json(tmp_path / "claim.json", {
        "schema_version": "study-contract-v1", "claims": [claim], "evidence": [],
    })
    return {
        "schema_version": "study-report-v1", "report_id": "initial",
        "claim_ref": {"claim_id": claim["claim_id"], "artifact_ref": {
            "run_id": "run-1", "artifact": artifacts.reference(tmp_path / "claim.json", tmp_path),
        }},
        "parent_refs": [], "derives_from": [], "independent_unit": None,
        "unique_support": 0, "total_support": 0,
        "unknown_reasons": {"independent_unit": "No independent population evidence supplied"},
        "visibility_phase": "private", "execution_state": "not_executed",
        "support_state": "not_assessed", "sections": {},
    }


def build(envelope, tmp_path):
    return reports.build_study_report(
        envelope, run_roots={"run-1": tmp_path}, output_root=tmp_path / "reports",
    )


def test_metadata_validation_is_truth_free_and_returns_independent_copy(envelope, monkeypatch):
    original = copy.deepcopy(envelope)

    def forbidden(*a, **kw):
        pytest.fail("Metadata validator read files")

    monkeypatch.setattr(Path, "open", forbidden)
    monkeypatch.setattr(Path, "read_bytes", forbidden)
    monkeypatch.setattr(Path, "read_text", forbidden)
    result = reports.validate_report_envelope(envelope)
    result["sections"]["budget_summary"] = {}
    assert envelope == original


@pytest.mark.parametrize("mask", list(itertools.product([False, True], repeat=4)))
def test_all_section_subsets_work_without_any_section_calculators(envelope, tmp_path, mask):
    envelope["sections"] = {
        name: {"status": "not_provided"}
        for name, present in zip(reports.SECTION_NAMES, mask, strict=True) if present
    }
    assert build(envelope, tmp_path) == envelope
    saved = (tmp_path / "reports/initial.json").read_bytes()
    assert reports.parse_report_envelope(saved) == envelope


def test_same_id_same_bytes_is_idempotent_and_different_bytes_rejected(envelope, tmp_path):
    build(envelope, tmp_path)
    path = tmp_path / "reports/initial.json"
    before = path.read_bytes()
    assert build(envelope, tmp_path) == envelope
    envelope["sections"] = {"mechanism_diagnostics": {"status": "not_provided"}}
    with pytest.raises(ValueError, match="Immutable artifact differs"):
        build(envelope, tmp_path)
    assert path.read_bytes() == before


def test_new_section_uses_new_id_and_hash_bound_parent(envelope, tmp_path):
    build(envelope, tmp_path)
    old = tmp_path / "reports/initial.json"
    old_bytes = old.read_bytes()
    artifacts.publish_json(tmp_path / "seal.json", {"sealed": True})
    seal_bytes = (tmp_path / "seal.json").read_bytes()
    derived = copy.deepcopy(envelope)
    parent = {"run_id": "run-1", "artifact": artifacts.reference(old, tmp_path)}
    derived.update(report_id="extended", sections={"budget_summary": {"status": "not_provided"}},
                   parent_refs=[parent, {"run_id": "run-1", "artifact": artifacts.reference(
                       tmp_path / "seal.json", tmp_path)}],
                   derives_from=[{"report_id": "initial", "artifact_ref": parent}])
    assert build(derived, tmp_path) == derived
    assert old.read_bytes() == old_bytes
    assert (tmp_path / "seal.json").read_bytes() == seal_bytes
    assert (tmp_path / "reports/extended.json").exists()


@pytest.mark.parametrize("change", ["self_parent", "not_in_parents", "wrong_id", "wrong_claim",
                                    "tamper", "hash", "run", "duplicate"])
def test_bad_parent_binding_fails_without_publishing(envelope, tmp_path, change):
    build(envelope, tmp_path)
    parent_file = tmp_path / "reports/initial.json"
    parent = {"run_id": "run-1", "artifact": artifacts.reference(parent_file, tmp_path)}
    derived = copy.deepcopy(envelope)
    derived.update(report_id="extended", parent_refs=[parent],
                   derives_from=[{"report_id": "initial", "artifact_ref": parent}])
    if change == "self_parent":
        derived["derives_from"][0]["report_id"] = "extended"
    elif change == "not_in_parents":
        derived["parent_refs"] = []
    elif change == "wrong_id":
        derived["derives_from"][0]["report_id"] = "nonexistent"
    elif change == "wrong_claim":
        value = json.loads((tmp_path / "claim.json").read_text())
        value["claims"][0]["claim_id"] = "other-claim"
        artifacts.publish_json(tmp_path / "other-claim.json", value)
        derived["claim_ref"] = {"claim_id": "other-claim", "artifact_ref": {
            "run_id": "run-1", "artifact": artifacts.reference(
                tmp_path / "other-claim.json", tmp_path),
        }}
    elif change == "tamper":
        parent_file.write_text('{}')
    elif change == "hash":
        parent["artifact"]["sha256"] = "0" * 64
    elif change == "run":
        parent["run_id"] = "not-approved"
    else:
        derived["parent_refs"].append(copy.deepcopy(parent))
    with pytest.raises(ValueError):
        build(derived, tmp_path)
    assert not (tmp_path / "reports/extended.json").exists()


@pytest.mark.parametrize("field,value", [
    ("report_id", "../outside"), ("schema_version", "v2"), ("parent_refs", None),
    ("derives_from", None), ("unique_support", -1), ("total_support", True),
    ("unique_support", 1), ("independent_unit", "seed"), ("visibility_phase", "universal"),
    ("execution_state", "passed"), ("support_state", "supported"),
    ("sections", {"unknown": {}}), ("sections", {"budget_summary": 0}),
])
def test_bad_envelope_fields(envelope, field, value):
    envelope[field] = value
    with pytest.raises(ValueError, match=f"report .*: {field}"):
        reports.validate_report_envelope(envelope)


def test_unknown_support_and_zero_support_are_distinct(envelope):
    assert reports.validate_report_envelope(envelope)["unique_support"] == 0
    envelope["unique_support"] = None
    with pytest.raises(ValueError, match="unknown_reasons"):
        reports.validate_report_envelope(envelope)
    envelope["unknown_reasons"]["unique_support"] = "Not measured"
    assert reports.validate_report_envelope(envelope)["unique_support"] is None


def test_empty_or_unexecuted_sections_are_not_support(envelope):
    envelope.update(execution_state="execution_observed", support_state="supported")
    for sections in ({}, {"claim_assessment": {}}):
        envelope["sections"] = sections
        with pytest.raises(ValueError, match="support_state"):
            reports.validate_report_envelope(envelope)
    envelope.update(execution_state="not_executed",
                    sections={"claim_assessment": {"status": "not_provided"}})
    with pytest.raises(ValueError, match="support_state"):
        reports.validate_report_envelope(envelope)


def test_unknown_report_keys_and_nonfinite_section_payload_are_rejected(envelope):
    envelope["unknown"] = True
    with pytest.raises(ValueError, match="report"):
        reports.validate_report_envelope(envelope)
    del envelope["unknown"]
    envelope["sections"] = {"budget_summary": {"value": float("nan")}}
    with pytest.raises(ValueError, match="sections"):
        reports.validate_report_envelope(envelope)


@pytest.mark.parametrize("payload", [{1: "value"}, {"rows": (1, 2)}, {"rows": {1, 2}}])
def test_section_payloads_must_be_native_json_objects(envelope, payload):
    envelope["sections"] = {"budget_summary": payload}
    with pytest.raises(ValueError, match="sections"):
        reports.validate_report_envelope(envelope)


@pytest.mark.parametrize("bad", [
    '{"budget_summary":{},"budget_summary":{}}',
    '{"budget_summary":{"status":1,"status":2}}',
    '{"budget_summary":{"value":NaN}}',
    '{"budget_summary":{"value":Infinity}}',
])
def test_duplicate_section_keys_and_nonfinite_serialized_values_rejected(envelope, bad):
    content = json.dumps(envelope).replace('"sections": {}', '"sections": ' + bad)
    with pytest.raises(ValueError, match="duplicate|nonfinite"):
        reports.parse_report_envelope(content)


def test_builder_never_opens_undeclared_truth(envelope, tmp_path, monkeypatch):
    (tmp_path / "truth.json").write_text('{"secret":true}')
    original = Path.open
    opened = []

    def guarded(path, *args, **kwargs):
        assert path.name != "truth.json"
        opened.append(path.name)
        return original(path, *args, **kwargs)

    monkeypatch.setattr(Path, "open", guarded)
    build(envelope, tmp_path)
    assert opened == ["claim.json", "claim.json"]


@pytest.mark.parametrize("change", ["run", "claim_id", "hash", "unit", "parse_race"])
def test_wrong_claim_reference_cannot_publish(envelope, tmp_path, monkeypatch, change):
    if change == "run":
        envelope["claim_ref"]["artifact_ref"]["run_id"] = "unknown-run"
    elif change == "claim_id":
        envelope["claim_ref"]["claim_id"] = "not-in-contract"
    elif change == "hash":
        envelope["claim_ref"]["artifact_ref"]["artifact"]["sha256"] = "0" * 64
    elif change == "unit":
        envelope["independent_unit"] = "person"
        del envelope["unknown_reasons"]["independent_unit"]
    else:
        original = artifacts.verify

        def substitute(*args, **kwargs):
            original(*args, **kwargs)
            (tmp_path / "claim.json").write_text('{}')

        monkeypatch.setattr(artifacts, "verify", substitute)
    with pytest.raises(ValueError, match="claim_ref|independent_unit"):
        build(envelope, tmp_path)
    assert not (tmp_path / "reports/initial.json").exists()
