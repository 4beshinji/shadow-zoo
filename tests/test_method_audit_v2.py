"""Test-only metadata declarations: no real paper/method approval is issued."""

import copy
import hashlib
import json
from dataclasses import FrozenInstanceError

import pytest

from shadow_zoo.audit_contracts import SEMANTIC_ITEMS, V2, parse_v2_document
from shadow_zoo.method_audit import MethodAudits, contract_hash


@pytest.fixture
def v2_case(tmp_path):
    # This original sentinel specification and all reference claims are test data.
    # Paper/code-shaped profiles below test syntax; they are not acquired papers.
    (tmp_path / "mechanism.py").write_text("VALUE = 1\n")
    spec = b"Toy metadata fixture: VALUE=1. No scientific method or paper claim.\n"
    (tmp_path / "original-spec.txt").write_bytes(spec)
    reference = {
        "reference_id": "toy-spec",
        "kind": "original_spec",
        "locator": "toy:original-spec",
        "sha256": hashlib.sha256(spec).hexdigest(),
        "acquisition_status": "acquired",
        "artifact_integrity": {
            "status": "verified",
            "evidence_ref": "test-only:declared-check",
            "reason": "Test-only declared status, not validator byte verification.",
        },
        "spec_id": "g03-test-sentinel",
        "revision": "1",
        "sections": ["contract"],
        "symbols": ["VALUE"],
    }
    symbol = {"path": "mechanism.py", "symbol": "VALUE"}
    semantic = {
        "status": "verified",
        "finding": "Matches the test-only declared sentinel contract.",
        "reason": None,
        "reference_locators": [{"reference_id": "toy-spec", "location": "contract"}],
        "implementation_locators": [symbol],
    }
    contract = {
        "method": "toy_metadata_only",
        "parameters": {"k": 5},
        "schema": {"columns": ["x"], "numeric": ["x"], "categorical": []},
    }
    review = {
        "review_id": "review-1",
        "parent_review_id": None,
        "reviewer": "test-only reviewer",
        "reviewed_on": "2026-10-19",
        "claim_scope": "project_original",
        "scope_reason": None,
        "verdict": "first_party_original",
        "comparison_status": "verified",
        "primary_references": [reference],
        "implementation_symbols": [symbol],
        "semantics": {key: copy.deepcopy(semantic) for key in SEMANTIC_ITEMS},
        "runtime_sources": [
            {
                "path": "mechanism.py",
                "sha256": hashlib.sha256((tmp_path / "mechanism.py").read_bytes()).hexdigest(),
            }
        ],
        "dynamic": {
            "required": False,
            "status": "not_required",
            "reason": "No numerical/lifecycle behavior in metadata sentinel.",
            "evidence_refs": [],
        },
    }
    document = {
        "schema_version": V2,
        "methods": {
            "method": {"contract_sha256": contract_hash(contract), "reviews": ["review-1"]}
        },
        "reviews": {"review-1": review},
    }
    return tmp_path, contract, document


def _run_after_admission(root, contract, document, calls, *, required_schema="v2"):
    receipt = MethodAudits(document, root).require(
        {"method": contract}, required_schema=required_schema
    )
    calls.append("control sentinel callback")
    return receipt


def _paper_profile(document, scope):
    document = copy.deepcopy(document)
    review = document["reviews"]["review-1"]
    review["claim_scope"] = scope
    review["verdict"] = (
        "conforms_to_declared_contract"
        if scope == "paper_pipeline_reproduction"
        else "documented_adaptation"
    )
    common = {
        "acquisition_status": "acquired",
        "artifact_integrity": {
            "status": "verified",
            "evidence_ref": "test-only:declaration",
            "reason": "Synthetic schema input; no acquired paper/code or verified artifact claim.",
        },
    }
    review["primary_references"] = [
        {
            **copy.deepcopy(common),
            "reference_id": "toy-paper",
            "kind": "paper",
            "locator": "test-only:paper-shaped-input",
            "sha256": "1" * 64,
            "version": "test-shape-v1",
            "sections": ["section-1"],
            "equations": ["eq-1"],
            "equations_reason": None,
        },
        {
            **copy.deepcopy(common),
            "reference_id": "toy-code",
            "kind": "original_implementation",
            "locator": "test-only:code-shaped-input",
            "sha256": "2" * 64,
            "commit": "3" * 40,
            "path": "author.py",
            "symbol": "original",
        },
    ]
    for item in review["semantics"].values():
        item["reference_locators"] = [
            {"reference_id": "toy-paper", "location": "eq-1"},
            {"reference_id": "toy-code", "location": "author.py:original"},
        ]
    return document


@pytest.mark.parametrize(
    "scope", ["project_original", "paper_pipeline_reproduction", "estimator_adaptation"]
)
@pytest.mark.parametrize("required_schema", [None, "v2", V2])
def test_v2_declared_profiles_are_usable_metadata_only(v2_case, scope, required_schema):
    root, contract, document = v2_case
    if scope != "project_original":
        document = _paper_profile(document, scope)
    calls = []
    receipt = _run_after_admission(root, contract, document, calls, required_schema=required_schema)
    assert calls == ["control sentinel callback"]
    assert receipt["schema_version"] == "method-connection-audit-receipt-v2"
    assert receipt["audit_schema_version"] == V2
    assert receipt["review_ids"] == ["review-1"]
    assert receipt["method_ids"] == ["method"]
    assert receipt["verified_source_files"] == 1
    assert receipt["reference_bytes_verified"] is False
    assert receipt["method_execution_approved"] is False
    assert receipt["admission_scope"] == "source_bound_metadata_only"
    assert receipt["scientific_performance_claim"] is None
    assert (
        receipt["audit_sha256"]
        == hashlib.sha256(
            json.dumps(document, sort_keys=True, allow_nan=False).encode()
        ).hexdigest()
    )


@pytest.mark.parametrize("item", SEMANTIC_ITEMS)
@pytest.mark.parametrize(
    "fault",
    [
        "missing",
        "unverified",
        "unsupported",
        "no_reference",
        "no_implementation",
        "unknown_reference",
        "unknown_location",
        "unknown_symbol",
        "empty_finding",
    ],
)
def test_each_required_semantic_item_refuses_before_callback(v2_case, item, fault):
    root, contract, document = v2_case
    row = document["reviews"]["review-1"]["semantics"][item]
    if fault == "missing":
        del document["reviews"]["review-1"]["semantics"][item]
    elif fault == "unverified":
        row.update(status="unverified", reason="Not yet compared")
    elif fault == "unsupported":
        row["status"] = "complete"
    elif fault == "no_reference":
        row["reference_locators"] = []
    elif fault == "no_implementation":
        row["implementation_locators"] = []
    elif fault == "unknown_reference":
        row["reference_locators"][0]["reference_id"] = "absent"
    elif fault == "unknown_location":
        row["reference_locators"][0]["location"] = "not-in-reference"
    elif fault == "unknown_symbol":
        row["implementation_locators"][0]["symbol"] = "not-declared"
    else:
        row["finding"] = " "
    calls = []
    with pytest.raises(ValueError):
        _run_after_admission(root, contract, document, calls)
    assert calls == []


@pytest.mark.parametrize("reason", [None, "", " "])
def test_not_applicable_requires_reason(v2_case, reason):
    root, contract, document = v2_case
    document["reviews"]["review-1"]["semantics"]["preprocessing"].update(
        status="not_applicable", reason=reason
    )
    calls = []
    with pytest.raises(ValueError):
        _run_after_admission(root, contract, document, calls)
    assert not calls


def test_reasoned_not_applicable_and_passed_dynamic(v2_case):
    root, contract, document = v2_case
    review = document["reviews"]["review-1"]
    review["semantics"]["preprocessing"].update(
        status="not_applicable",
        finding=None,
        reason="The test-only scalar sentinel has no fitted preprocessing.",
    )
    review["dynamic"].update(
        required=True, status="passed", evidence_refs=["test-only:sentinel-result"]
    )
    assert _run_after_admission(root, contract, document, [])["review_ids"] == ["review-1"]


@pytest.mark.parametrize(
    "fault",
    [
        "unknown_top",
        "review_id",
        "parent_self",
        "date",
        "empty_reviewer",
        "unknown_scope",
        "accepted_unknown_scope",
        "comparison",
        "empty_symbol",
        "blank_symbol",
        "missing_symbol_source",
        "source_duplicate",
        "source_escape",
        "source_absolute",
        "source_dot",
        "source_backslash",
        "source_hash",
        "duplicate_reference",
        "no_original_spec",
        "acquisition",
        "integrity",
        "integrity_evidence",
        "missing_spec_hash",
        "dynamic_bool",
        "dynamic_pending",
        "dynamic_evidence",
        "unknown_dynamic",
        "unknown_semantic_field",
        "unknown_binding",
        "binding_review",
        "binding_duplicate",
        "binding_hash",
        "empty_review_roster",
        "empty_contracts",
        "wrong_required_schema",
        "unknown_required_schema",
        "list_required_schema",
        "changed_contract",
        "changed_source",
        "missing_source",
    ],
)
def test_v2_strict_refusals_keep_callback_zero(v2_case, fault):
    root, contract, document = v2_case
    review = document["reviews"]["review-1"]
    reference = review["primary_references"][0]
    source = review["runtime_sources"][0]
    binding = document["methods"]["method"]
    requested = "v2"
    if fault == "unknown_top":
        document["extra"] = True
    elif fault == "review_id":
        review["review_id"] = "other"
    elif fault == "parent_self":
        review["parent_review_id"] = "review-1"
    elif fault == "date":
        review["reviewed_on"] = "2026-02-30"
    elif fault == "empty_reviewer":
        review["reviewer"] = " "
    elif fault == "unknown_scope":
        review["claim_scope"] = "automatic_proof"
    elif fault == "accepted_unknown_scope":
        review.update(claim_scope="unknown", scope_reason="Unavailable")
    elif fault == "comparison":
        review["comparison_status"] = "unverified"
    elif fault == "empty_symbol":
        review["implementation_symbols"] = []
    elif fault == "blank_symbol":
        review["implementation_symbols"][0]["symbol"] = " "
    elif fault == "missing_symbol_source":
        source["path"] = "different.py"
    elif fault == "source_duplicate":
        review["runtime_sources"].append(copy.deepcopy(source))
    elif fault == "source_escape":
        source["path"] = "../mechanism.py"
    elif fault == "source_absolute":
        source["path"] = str(root / "mechanism.py")
    elif fault == "source_dot":
        source["path"] = "./mechanism.py"
    elif fault == "source_backslash":
        source["path"] = "dir\\mechanism.py"
    elif fault == "source_hash":
        source["sha256"] = "z" * 64
    elif fault == "duplicate_reference":
        review["primary_references"].append(copy.deepcopy(reference))
    elif fault == "no_original_spec":
        document = _paper_profile(document, "paper_pipeline_reproduction")
        document["reviews"]["review-1"]["claim_scope"] = "project_original"
    elif fault == "acquisition":
        reference["acquisition_status"] = "unverified"
        reference["artifact_integrity"]["status"] = "unverified"
    elif fault == "integrity":
        reference["artifact_integrity"]["status"] = "unverified"
    elif fault == "integrity_evidence":
        reference["artifact_integrity"]["evidence_ref"] = None
    elif fault == "missing_spec_hash":
        reference["sha256"] = None
    elif fault == "dynamic_bool":
        review["dynamic"]["required"] = 1
    elif fault == "dynamic_pending":
        review["dynamic"].update(required=True, status="unverified")
    elif fault == "dynamic_evidence":
        review["dynamic"].update(required=True, status="passed", evidence_refs=[])
    elif fault == "unknown_dynamic":
        review["dynamic"]["status"] = "maybe"
    elif fault == "unknown_semantic_field":
        review["semantics"]["other"] = {}
    elif fault == "unknown_binding":
        binding["extra"] = None
    elif fault == "binding_review":
        binding["reviews"] = ["absent"]
    elif fault == "binding_duplicate":
        binding["reviews"].append("review-1")
    elif fault == "binding_hash":
        binding["contract_sha256"] = 1
    elif fault == "empty_review_roster":
        binding["reviews"] = []
    elif fault == "wrong_required_schema":
        requested = "v1"
    elif fault == "unknown_required_schema":
        requested = "v3"
    elif fault == "list_required_schema":
        requested = []
    elif fault == "changed_contract":
        contract["parameters"]["k"] = 7
    elif fault == "changed_source":
        (root / "mechanism.py").write_text("VALUE = 2\n")
    elif fault == "missing_source":
        (root / "mechanism.py").unlink()
    calls = []
    with pytest.raises(ValueError):
        audit = MethodAudits(document, root)
        if fault == "empty_contracts":
            audit.require({}, required_schema=requested)
        else:
            _run_after_admission(root, contract, document, calls, required_schema=requested)
    assert calls == []


@pytest.mark.parametrize("scope", ["paper_pipeline_reproduction", "estimator_adaptation"])
@pytest.mark.parametrize(
    "fault",
    [
        "no_code",
        "short_commit",
        "empty_original_symbol",
        "paper_version",
        "section",
        "equation_reason",
    ],
)
def test_paper_and_author_code_are_separate_strict_declarations(v2_case, scope, fault):
    root, contract, document = v2_case
    document = _paper_profile(document, scope)
    review = document["reviews"]["review-1"]
    paper, code = review["primary_references"]
    if fault == "no_code":
        review["primary_references"].pop()
        for row in review["semantics"].values():
            row["reference_locators"].pop()
    elif fault == "short_commit":
        code["commit"] = "abc123"
    elif fault == "empty_original_symbol":
        code["symbol"] = ""
    elif fault == "paper_version":
        paper["version"] = ""
    elif fault == "section":
        paper["sections"] = []
    else:
        paper["equations"] = []
        for row in review["semantics"].values():
            row["reference_locators"][0]["location"] = "section-1"
    calls = []
    with pytest.raises(ValueError):
        _run_after_admission(root, contract, document, calls)
    assert not calls


def test_catalog_unknown_and_unverified_are_retained_but_not_admitted(v2_case):
    root, contract, document = v2_case
    review = document["reviews"]["review-1"]
    review.update(
        claim_scope="unknown",
        scope_reason="Original materials not yet obtained.",
        verdict="unverified",
        comparison_status="unverified",
    )
    review["semantics"]["scale"].update(status="unverified", reason="Scale not compared.")
    audit = MethodAudits(document, root)
    assert audit.document == document
    assert audit.source_files(["method"]) == (root / "mechanism.py",)
    with pytest.raises(ValueError):
        audit.require({"method": contract}, required_schema="v2")


def test_v2_snapshot_and_receipt_are_detached_and_read_only(v2_case):
    root, contract, document = v2_case
    audit = MethodAudits(document, root)
    expected = audit.require({"method": contract}, required_schema="v2")
    document["reviews"]["review-1"]["semantics"]["scale"]["finding"] = "changed caller"
    exposed = audit.document
    exposed["reviews"].clear()
    audit.reviews.clear()
    audit.methods.clear()
    receipt = audit.require({"method": contract})
    receipt["reference_declarations"]["review-1"][0]["artifact_integrity_status"] = "changed"
    receipt["review_ids"].append("other")
    assert audit.require({"method": contract}) == expected
    for name in ["root", "digest", "document", "reviews", "methods"]:
        with pytest.raises(AttributeError):
            setattr(audit, name, None)
    parsed = parse_v2_document(audit.document)
    with pytest.raises(FrozenInstanceError):
        parsed.methods = ()
    with pytest.raises(FrozenInstanceError):
        parsed.reviews[0][1].verdict = "other"


def test_v2_reference_bytes_are_explicitly_not_authenticated(v2_case):
    root, contract, document = v2_case
    audit = MethodAudits(document, root)
    before = audit.require({"method": contract})
    (root / "original-spec.txt").write_text("Different bytes. G03-W02 must detect this later.\n")
    after = audit.require({"method": contract})
    assert after == before
    assert after["reference_bytes_verified"] is False
    assert after["method_execution_approved"] is False


def test_v2_conflicting_selected_source_and_reference_declarations_refuse(v2_case):
    root, contract, document = v2_case
    review = copy.deepcopy(document["reviews"]["review-1"])
    review["review_id"] = "review-2"
    document["reviews"]["review-2"] = review
    document["methods"]["method"]["reviews"].append("review-2")
    assert MethodAudits(document, root).require({"method": contract})["review_ids"] == [
        "review-1",
        "review-2",
    ]
    review["primary_references"][0]["revision"] = "different"
    with pytest.raises(ValueError, match="Conflicting primary"):
        MethodAudits(document, root).require({"method": contract})
    review["primary_references"][0]["revision"] = "1"
    review["runtime_sources"][0]["sha256"] = "0" * 64
    with pytest.raises(ValueError, match="Conflicting source"):
        MethodAudits(document, root).require({"method": contract})


def test_v2_read_rejects_duplicate_json_keys_without_changing_v1_reader(v2_case):
    root, contract, document = v2_case
    path = root / "review.json"
    raw = json.dumps(document).replace(
        '"schema_version":', '"schema_version": "ignored", "schema_version":', 1
    )
    path.write_text(raw)
    with pytest.raises(ValueError, match="Duplicate JSON key"):
        MethodAudits.read(path, root)
    path.write_text(json.dumps(document))
    assert MethodAudits.read(path, root).require({"method": contract})["audit_schema_version"] == V2


def test_v2_parent_history_cycles_refuse_and_external_parent_is_preserved(v2_case):
    root, contract, document = v2_case
    review = document["reviews"]["review-1"]
    review["parent_review_id"] = "historical-review-0"
    assert MethodAudits(document, root).require({"method": contract})["review_ids"] == ["review-1"]
    other = copy.deepcopy(review)
    other.update(review_id="historical-review-0", parent_review_id="review-1")
    document["reviews"]["historical-review-0"] = other
    with pytest.raises(ValueError, match="Cyclic"):
        MethodAudits(document, root)


@pytest.mark.parametrize(
    "scope", ["project_original", "paper_pipeline_reproduction", "estimator_adaptation"]
)
def test_required_origin_cannot_be_present_but_unused(v2_case, scope):
    root, contract, document = v2_case
    original_spec = copy.deepcopy(document["reviews"]["review-1"]["primary_references"][0])
    document = _paper_profile(document, "paper_pipeline_reproduction")
    review = document["reviews"]["review-1"]
    review["primary_references"].append(original_spec)
    review["claim_scope"] = scope
    if scope != "project_original":
        for item in review["semantics"].values():
            item["reference_locators"] = [{"reference_id": "toy-spec", "location": "contract"}]
    calls = []
    with pytest.raises(ValueError, match="lack comparison locators"):
        _run_after_admission(root, contract, document, calls)
    assert not calls


@pytest.mark.parametrize("schema", [{}, [], None, 1, True, "method-connection-audit-v3"])
def test_invalid_schema_types_preserve_value_error_refusal(v2_case, schema):
    root, contract, document = v2_case
    document["schema_version"] = schema
    calls = []
    with pytest.raises(ValueError, match="Unsupported method audit schema"):
        _run_after_admission(root, contract, document, calls)
    assert not calls
