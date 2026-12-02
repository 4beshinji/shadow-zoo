"""Static review admission rejects changed identities, sources and unfinished audits."""

import copy
import hashlib
import json

import pytest

from shadow_zoo.method_audit import MethodAudits, contract_hash


@pytest.fixture
def audited(tmp_path):
    (tmp_path / "mechanism.py").write_text("x = 1\n")
    contract = {"parameters": {"k": 5}, "id": "method"}
    review = {
        "verdict": "documented_adaptation",
        "static_comparison_completed": True,
        "implementation_symbols": ["mechanism.x"],
        "primary_references": [{"locator": "git:original:mechanism.py", "sha256": "a" * 64}],
        "comparisons": [
            {
                "reference_locator": "git:original:mechanism.py",
                "implementation_locator": "mechanism.py:x",
                "finding": "Original k-neighbor statistic; changed score normalization declared.",
            }
        ],
        "differences": ["Score is normalized by query-panel ranks."],
        "runtime_sources": [
            {
                "path": "mechanism.py",
                "sha256": hashlib.sha256((tmp_path / "mechanism.py").read_bytes()).hexdigest(),
            }
        ],
        "dynamic_required": True,
        "dynamic_status": "passed",
    }
    doc = {
        "schema_version": "method-connection-audit-v1",
        "methods": {"method": {"contract_sha256": contract_hash(contract), "reviews": ["review"]}},
        "reviews": {"review": review},
    }
    return tmp_path, contract, doc


def test_original_comparison_receipt(audited):
    root, contract, doc = audited
    receipt = MethodAudits(doc, root).require({"method": contract})
    assert receipt["verified_source_files"] == 1
    assert receipt["scientific_performance_claim"] is None
    assert MethodAudits(doc, root).source_files(["method"]) == (root / "mechanism.py",)


@pytest.mark.parametrize(
    "fault",
    [
        "unknown",
        "contract",
        "dynamic",
        "static",
        "verdict",
        "reference",
        "locator",
        "review",
        "duplicate",
        "source",
        "escape",
    ],
)
def test_missing_or_changed_audit_stops(audited, fault):
    root, contract, doc = audited
    contract, doc = copy.deepcopy(contract), copy.deepcopy(doc)
    review = doc["reviews"]["review"]
    if fault == "unknown":
        doc["methods"] = {}
    elif fault == "contract":
        contract["parameters"]["k"] = 10
    elif fault == "dynamic":
        review["dynamic_status"] = "pending"
    elif fault == "static":
        review["static_comparison_completed"] = False
    elif fault == "verdict":
        review["verdict"] = "repair_required"
    elif fault == "reference":
        review["primary_references"][0]["sha256"] = "unpinned"
    elif fault == "locator":
        review["comparisons"][0]["reference_locator"] = ""
    elif fault == "review":
        doc["reviews"] = {}
    elif fault == "duplicate":
        doc["methods"]["method"]["reviews"] = ["review", "review"]
    elif fault == "source":
        (root / "mechanism.py").write_text("x = 2\n")
    else:
        review["runtime_sources"][0]["path"] = "../mechanism.py"
    with pytest.raises(ValueError):
        MethodAudits(doc, root).require({"method": contract})


def test_snapshot_preserves_literal_v1_json_encoding():
    value = {"z": [1, {"quote": 'a"b'}], "a": "日本語"}
    literal = b'{"a": "\\u65e5\\u672c\\u8a9e", "z": [1, {"quote": "a\\"b"}]}'
    assert contract_hash(value) == hashlib.sha256(literal).hexdigest()


def test_snapshot_legacy_digest_receipt_and_repeated_require(audited):
    root, contract, doc = audited
    original = copy.deepcopy(doc)
    expected_digest = hashlib.sha256(
        json.dumps(original, sort_keys=True, allow_nan=False).encode()
    ).hexdigest()
    audit = MethodAudits(doc, root)
    expected = {
        "audit_sha256": expected_digest,
        "method_ids": ["method"],
        "static_reviews": {"review": "documented_adaptation"},
        "verified_source_files": 1,
        "scientific_performance_claim": None,
    }
    for _ in range(3):
        assert audit.require({"method": contract}) == expected
        assert audit.source_files(["method"]) == (root / "mechanism.py",)
        assert audit.document == original
        assert audit.digest == expected_digest


@pytest.mark.parametrize("target", ["caller", "document", "methods", "reviews"])
def test_snapshot_nested_mutation_does_not_change_admission(audited, target):
    root, contract, doc = audited
    audit = MethodAudits(doc, root)
    before = audit.require({"method": contract})
    expected_doc = copy.deepcopy(doc)
    exposed = doc if target == "caller" else getattr(audit, target)
    if target in ("caller", "document"):
        exposed["reviews"]["review"]["runtime_sources"][0]["sha256"] = "0" * 64
        exposed["reviews"]["review"]["comparisons"][0]["finding"] = "changed"
        exposed["methods"]["method"]["reviews"].append("unreviewed")
    elif target == "methods":
        exposed["method"]["contract_sha256"] = "0" * 64
        exposed["method"]["reviews"].append("unreviewed")
    else:
        exposed["review"]["dynamic_status"] = "pending"
        exposed["review"]["primary_references"][0]["sha256"] = "0" * 64
        exposed["review"]["runtime_sources"][0]["path"] = "../escape.py"
    assert audit.document == expected_doc
    assert audit.methods == expected_doc["methods"]
    assert audit.reviews == expected_doc["reviews"]
    assert audit.require({"method": contract}) == before
    assert audit.source_files(["method"]) == (root / "mechanism.py",)


@pytest.mark.parametrize("attribute", ["root", "digest", "document", "methods", "reviews"])
def test_snapshot_public_properties_are_read_only(audited, tmp_path, attribute):
    root, contract, doc = audited
    audit = MethodAudits(doc, root)
    before = audit.require({"method": contract})
    values = {
        "root": tmp_path / "elsewhere",
        "digest": "f" * 64,
        "document": {},
        "methods": {},
        "reviews": {},
    }
    with pytest.raises(AttributeError):
        setattr(audit, attribute, values[attribute])
    with pytest.raises(AttributeError):
        delattr(audit, attribute)
    assert audit.root == root.resolve()
    assert audit.require({"method": contract}) == before


def test_snapshot_receipt_mutation_is_detached(audited):
    root, contract, doc = audited
    audit = MethodAudits(doc, root)
    receipt = audit.require({"method": contract})
    expected = copy.deepcopy(receipt)
    receipt["audit_sha256"] = "0" * 64
    receipt["method_ids"].append("unreviewed")
    receipt["static_reviews"]["review"] = "not_accepted"
    receipt["verified_source_files"] = 99
    receipt["scientific_performance_claim"] = "unfounded"
    assert audit.require({"method": contract}) == expected
    assert audit.digest == expected["audit_sha256"]


def test_snapshot_source_and_caller_hash_change_cannot_rebind_old_object(audited):
    root, contract, doc = audited
    audit = MethodAudits(doc, root)
    digest = audit.digest
    (root / "mechanism.py").write_text("x = 2\n")
    doc["reviews"]["review"]["runtime_sources"][0]["sha256"] = hashlib.sha256(
        (root / "mechanism.py").read_bytes()
    ).hexdigest()
    doc["reviews"]["review"]["comparisons"][0]["finding"] = "caller revised text"
    assert audit.digest == digest
    assert audit.document != doc
    assert audit.source_files(["method"]) == (root / "mechanism.py",)
    with pytest.raises(ValueError, match="source changed"):
        audit.require({"method": contract})
    # A new object is required for intentionally different metadata. This toy
    # fixture acceptance is not scientific reapproval of any real method.
    assert MethodAudits(doc, root).require({"method": contract})["audit_sha256"] != digest


def test_snapshot_root_cannot_redirect_verification(audited, tmp_path):
    root, contract, doc = audited
    alternate = tmp_path / "alternate"
    alternate.mkdir()
    (alternate / "mechanism.py").write_text("x = 1\n")
    audit = MethodAudits(doc, root)
    with pytest.raises(AttributeError):
        audit.root = alternate
    (root / "mechanism.py").write_text("x = 2\n")
    with pytest.raises(ValueError, match="source changed"):
        audit.require({"method": contract})


def test_snapshot_read_file_does_not_follow_later_document_replacement(audited):
    root, contract, doc = audited
    path = root / "audit.json"
    path.write_text(json.dumps(doc))
    audit = MethodAudits.read(path, root)
    before = audit.require({"method": contract})
    doc["reviews"]["review"]["dynamic_status"] = "pending"
    path.write_text(json.dumps(doc))
    assert audit.require({"method": contract}) == before
    with pytest.raises(ValueError, match="dynamic audit is incomplete"):
        MethodAudits.read(path, root).require({"method": contract})


def test_snapshot_multiple_methods_preserve_roster_order_and_shared_sources(audited):
    root, contract, doc = audited
    doc["methods"]["second"] = copy.deepcopy(doc["methods"]["method"])
    audit = MethodAudits(doc, root)
    first = audit.require({"second": contract, "method": contract})
    second = audit.require({"method": contract, "second": contract})
    assert first["method_ids"] == ["second", "method"]
    assert second["method_ids"] == ["method", "second"]
    assert (
        first["static_reviews"] == second["static_reviews"] == {"review": "documented_adaptation"}
    )
    assert first["verified_source_files"] == second["verified_source_files"] == 1
    assert audit.source_files(["second", "method"]) == (root / "mechanism.py",)


@pytest.mark.parametrize("invalid", [float("nan"), float("inf"), float("-inf")])
def test_snapshot_v1_nonfinite_canonical_json_rejection(audited, invalid):
    root, _, doc = audited
    doc["annotation"] = invalid
    with pytest.raises(ValueError):
        MethodAudits(doc, root)
    with pytest.raises(ValueError):
        contract_hash(doc)


@pytest.mark.parametrize(
    "verdict", ["first_party_original", "conforms_to_declared_contract", "documented_adaptation"]
)
@pytest.mark.parametrize("dynamic_required", [False, True])
def test_snapshot_accepted_metadata_profiles_keep_v1_receipts(audited, verdict, dynamic_required):
    root, contract, doc = audited
    doc["reviews"]["review"]["verdict"] = verdict
    doc["reviews"]["review"]["dynamic_required"] = dynamic_required
    if not dynamic_required:
        doc["reviews"]["review"]["dynamic_status"] = "not_run_not_required"
    audit = MethodAudits(doc, root)
    receipt = audit.require({"method": contract})
    assert receipt == {
        "audit_sha256": hashlib.sha256(
            json.dumps(doc, sort_keys=True, allow_nan=False).encode()
        ).hexdigest(),
        "method_ids": ["method"],
        "static_reviews": {"review": verdict},
        "verified_source_files": 1,
        "scientific_performance_claim": None,
    }


@pytest.mark.parametrize("required_schema", [None, "v1", "method-connection-audit-v1"])
def test_explicit_v1_schema_keeps_complete_legacy_receipt(audited, required_schema):
    root, contract, doc = audited
    audit = MethodAudits(doc, root)
    expected = audit.require({"method": contract})
    assert audit.require({"method": contract}, required_schema=required_schema) == expected
    assert set(expected) == {
        "audit_sha256",
        "method_ids",
        "static_reviews",
        "verified_source_files",
        "scientific_performance_claim",
    }
    assert expected["scientific_performance_claim"] is None


@pytest.mark.parametrize("required_schema", ["v2", "method-connection-audit-v2", "v3"])
def test_v1_cannot_be_used_as_required_v2(audited, required_schema):
    root, contract, doc = audited
    with pytest.raises(ValueError):
        MethodAudits(doc, root).require({"method": contract}, required_schema=required_schema)


def test_v1_reference_store_cannot_be_misrepresented_as_byte_verification(audited):
    from shadow_zoo.audit_sources import SCHEMA, ReferenceArtifacts

    root, contract, doc = audited
    audit = MethodAudits(doc, root)
    before = audit.require({"method": contract})
    store = ReferenceArtifacts({"schema_version": SCHEMA, "references": {}}, {})
    with pytest.raises(ValueError, match="reference_unverified.*requires v2"):
        audit.require({"method": contract}, reference_store=store)
    assert audit.require({"method": contract}) == before
