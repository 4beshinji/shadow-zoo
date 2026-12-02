"""Finite AB05 metadata oracles; fixture declarations confer no actual permission."""

from __future__ import annotations

import copy
import hashlib
import socket
import urllib.request
from pathlib import Path

import pytest
from shadow_zoo.publication_records import read_publication_records, validate_publication_records

V2 = "shadow-zoo-publication-records-v2"
GROUPS = ("origins", "citations", "dependencies", "owners", "evidence")
CORE_GROUPS = GROUPS[:4]


def _pending(field: str) -> dict:
    return {
        "field": field,
        "reason": "Diagnostic fixture has no acquired document for this field",
        "acquisition_source": "Fixture evidence custodian",
        "next_condition": "Acquire the identified document and create a new record version",
    }


def _fixture() -> tuple[dict, dict[str, bytes]]:
    """All declarations describe synthetic fixture records, never real legal findings."""
    materials = {
        "src/fixture.py": b"fixture source\n",
        "dependency/fixture.whl": b"fixture wheel\n",
        "dependency/METADATA": b"Name: fixture\n",
        "dependency/NOTICE": b"fixture notice\n",
        "release/tree.json": b"fixture tree\n",
        "release/zoo.whl": b"fixture project wheel\n",
        "release/LICENSE": b"fixture selected license text\n",
        "evidence/contributor.txt": b"fixture contributor declaration\n",
        "evidence/permission.txt": b"fixture permission declaration\n",
        "evidence/authority.txt": b"fixture authority declaration\n",
        "evidence/authorization.txt": b"fixture publication declaration\n",
    }

    def ref(path: str) -> dict:
        raw = materials[path]
        return {"path": path, "sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw)}

    value = {
        "schema_version": V2,
        "origins": [
            {
                "id": "origin-fixture",
                "status": "complete",
                "pending": [],
                "artifact": ref("src/fixture.py"),
                "symbol": "fixture_function",
                "source_revision": "fixture-source-revision-1",
                "contributor_declaration_ids": ["contributor-fixture"],
                "differences": ["Fixture adaptation records a declared interface difference"],
                "permission_basis_ids": ["permission-fixture"],
                "citation_ids": ["citation-fixture"],
            }
        ],
        "citations": [
            {
                "id": "citation-fixture",
                "status": "complete",
                "pending": [],
                "source_id": "fixture-original-source",
                "title": "Synthetic reference fixture",
                "authors": ["Fixture Author"],
                "year": 2026,
                "source_url": "https://example.invalid/reference",
                "source_revision": "fixture-reference-revision-1",
                "equations": ["Fixture equation 1"],
                "classification": "adaptation",
            }
        ],
        "dependencies": [
            {
                "id": "dependency-fixture",
                "status": "complete",
                "pending": [],
                "name": "fixture-dependency",
                "installed_version": "1.0",
                "extras": ["fixture-extra"],
                "role": "transitive",
                "artifact_kind": "wheel",
                "artifact": ref("dependency/fixture.whl"),
                "license_metadata": ref("dependency/METADATA"),
                "license_expression": "Fixture-License",
                "notices": [ref("dependency/NOTICE")],
                "redistributed": True,
                "source_url": "https://example.invalid/dependency",
            }
        ],
        "owners": [
            {
                "id": "owner-fixture",
                "status": "complete",
                "pending": [],
                "selected_license": "Fixture-License",
                "decision_maker": "Fixture custodian",
                "decided_at": "2026-10-20T12:00:00+09:00",
                "target_tree": ref("release/tree.json"),
                "target_wheel": ref("release/zoo.whl"),
                "license_artifact": ref("release/LICENSE"),
                "authority_basis_ids": ["authority-fixture"],
                "destination": "https://example.invalid/releases",
                "publication_authorized": True,
                "authorization_basis_id": "authorization-fixture",
            }
        ],
        "evidence": [
            {
                "id": identity,
                "status": "complete",
                "pending": [],
                "kind": kind,
                "artifact": ref(path),
                "claimed_by": "Fixture custodian",
                "documented_at": "2026-10-20T03:00:00Z",
            }
            for identity, kind, path in [
                ("contributor-fixture", "contributor_declaration", "evidence/contributor.txt"),
                ("permission-fixture", "permission", "evidence/permission.txt"),
                ("authority-fixture", "owner_authority", "evidence/authority.txt"),
                (
                    "authorization-fixture",
                    "publication_authorization",
                    "evidence/authorization.txt",
                ),
            ]
        ],
    }
    return value, materials


def _assert_no_approval(result: dict) -> None:
    assert result["publication_ready"] is False
    assert result["publication_evaluation"] == "not_performed"
    assert result["rights_status"] == "unverified"
    assert result["owner_authority_status"] == "unverified"
    assert result["publication_authorization_status"] == "unverified"


def test_complete_v2_checks_bytes_without_issuing_approval():
    value, materials = _fixture()
    result = validate_publication_records(value, artifact_bytes=materials)
    assert result["input_schema_version"] == V2
    assert result["historical"] is False
    assert result["syntactically_valid"] is True
    assert result["v2_validation_performed"] is True
    assert result["records"] == value
    assert result["pending_items"] == []
    assert {entry["path"] for entry in result["artifact_checks"]} == set(materials)
    assert {entry["verification_status"] for entry in result["artifact_checks"]} == {
        "supplied_bytes_match"
    }
    assert len(result["record_validation_statuses"]) == 8
    assert {entry["status"] for entry in result["record_validation_statuses"]} == {
        "syntax_and_supplied_bytes_complete"
    }
    _assert_no_approval(result)


@pytest.mark.parametrize(
    "category", CORE_GROUPS, ids=["origins", "citations", "dependencies", "owners"]
)
def test_each_empty_category_stays_independently_pending(category):
    value, materials = _fixture()
    value[category] = []
    # Remove outgoing origin citation links when the citation category is absent.
    if category == "citations":
        value["origins"][0]["citation_ids"] = []
    result = validate_publication_records(value, artifact_bytes=materials)
    missing = [p for p in result["pending_items"] if p["reason"] == "missing_independent_category"]
    assert len(missing) == 1
    assert missing[0]["category"] == category
    assert missing[0]["field"] == "category"
    assert missing[0]["acquisition_source"] and missing[0]["next_condition"]
    _assert_no_approval(result)


def test_citation_only_cannot_supply_origin_dependency_owner_or_rights():
    value, materials = _fixture()
    value.update(origins=[], dependencies=[], owners=[], evidence=[])
    result = validate_publication_records(value, artifact_bytes=materials)
    assert {p["category"] for p in result["pending_items"]} == {"origins", "dependencies", "owners"}
    assert result["syntactically_valid"] is True
    _assert_no_approval(result)


def test_exact_declared_unknown_is_preserved_without_fake_value():
    value, materials = _fixture()
    citation = value["citations"][0]
    del citation["source_url"]
    citation.update(status="pending", pending=[_pending("source_url")])
    result = validate_publication_records(value, artifact_bytes=materials)
    assert "source_url" not in result["records"]["citations"][0]
    assert {"category": "citations", "record_id": "citation-fixture", **_pending("source_url")} in (
        result["pending_items"]
    )
    assert any(
        p["record_id"] == "origin-fixture"
        and p["field"] == "citation_ids"
        and p["reason"] == "referenced_evidence_pending"
        for p in result["pending_items"]
    )
    _assert_no_approval(result)


# Independently enumerated original AB05 field families; no candidate constants are imported.
REQUIRED_FIELDS = {
    "origins": (
        "artifact",
        "symbol",
        "source_revision",
        "contributor_declaration_ids",
        "differences",
        "permission_basis_ids",
        "citation_ids",
    ),
    "citations": (
        "source_id",
        "title",
        "authors",
        "year",
        "source_url",
        "source_revision",
        "equations",
        "classification",
    ),
    "dependencies": (
        "name",
        "installed_version",
        "extras",
        "role",
        "artifact_kind",
        "artifact",
        "license_metadata",
        "license_expression",
        "notices",
        "redistributed",
        "source_url",
    ),
    "owners": (
        "selected_license",
        "decision_maker",
        "decided_at",
        "target_tree",
        "target_wheel",
        "license_artifact",
        "authority_basis_ids",
        "destination",
        "publication_authorized",
        "authorization_basis_id",
    ),
    "evidence": ("artifact", "claimed_by", "documented_at"),
}
MISSING_FIELDS = [(group, field) for group, fields in REQUIRED_FIELDS.items() for field in fields]


@pytest.mark.parametrize(
    "category,field", MISSING_FIELDS, ids=[f"{group}-{field}" for group, field in MISSING_FIELDS]
)
def test_each_required_field_requires_its_own_pending_explanation(category, field):
    value, materials = _fixture()
    item = value[category][0]
    del item[field]
    with pytest.raises(ValueError):
        validate_publication_records(value, artifact_bytes=materials)
    item.update(status="pending", pending=[_pending(field)])
    result = validate_publication_records(value, artifact_bytes=materials)
    assert {"category": category, "record_id": item["id"], **_pending(field)} in (
        result["pending_items"]
    )
    _assert_no_approval(result)


@pytest.mark.parametrize(
    "field",
    ["field", "reason", "acquisition_source", "next_condition"],
    ids=["field", "reason", "acquisition-source", "next-condition"],
)
def test_pending_explanation_rejects_missing_or_empty_part(field):
    value, materials = _fixture()
    item = value["citations"][0]
    del item["source_url"]
    item.update(status="pending", pending=[_pending("source_url")])
    del item["pending"][0][field]
    with pytest.raises(ValueError):
        validate_publication_records(value, artifact_bytes=materials)
    item["pending"][0][field] = ""
    with pytest.raises(ValueError):
        validate_publication_records(value, artifact_bytes=materials)


@pytest.mark.parametrize(
    "case",
    ["duplicate", "present", "unknown", "complete", "empty"],
    ids=["duplicate", "present", "unknown", "complete", "empty"],
)
def test_pending_cannot_conflict_with_values_or_status(case):
    value, materials = _fixture()
    item = value["citations"][0]
    if case != "present":
        del item["source_url"]
    item.update(status="pending", pending=[_pending("source_url")])
    if case == "duplicate":
        item["pending"].append(_pending("source_url"))
    elif case == "unknown":
        item["pending"][0]["field"] = "not_a_field"
    elif case == "complete":
        item["status"] = "complete"
    elif case == "empty":
        item["pending"] = []
    with pytest.raises(ValueError):
        validate_publication_records(value, artifact_bytes=materials)


@pytest.mark.parametrize(
    "category", GROUPS, ids=["origins", "citations", "dependencies", "owners", "evidence"]
)
def test_unknown_record_field_is_rejected_in_every_category(category):
    value, materials = _fixture()
    value[category][0]["rights_cleared"] = True
    with pytest.raises(ValueError):
        validate_publication_records(value, artifact_bytes=materials)


@pytest.mark.parametrize(
    "case", ["top", "reference", "pending"], ids=["top", "reference", "pending"]
)
def test_unknown_nested_and_top_level_fields_are_rejected(case):
    value, materials = _fixture()
    if case == "top":
        value["rights_cleared"] = True
    elif case == "reference":
        value["origins"][0]["artifact"]["rights_cleared"] = True
    else:
        item = value["citations"][0]
        del item["source_url"]
        item.update(status="pending", pending=[{**_pending("source_url"), "approved": True}])
    with pytest.raises(ValueError):
        validate_publication_records(value, artifact_bytes=materials)


@pytest.mark.parametrize(
    "version",
    [None, "v2", "shadow-zoo-publication-records-v3", 2, True],
    ids=["missing", "short-alias", "future", "integer", "boolean"],
)
def test_unknown_schema_version_is_rejected(version):
    value, materials = _fixture()
    value["schema_version"] = version
    with pytest.raises(ValueError):
        validate_publication_records(value, artifact_bytes=materials)


@pytest.mark.parametrize(
    "category", GROUPS, ids=["origins", "citations", "dependencies", "owners", "evidence"]
)
def test_omitted_top_level_array_is_not_an_empty_category(category):
    value, materials = _fixture()
    del value[category]
    with pytest.raises(ValueError):
        validate_publication_records(value, artifact_bytes=materials)


@pytest.mark.parametrize(
    "category", GROUPS, ids=["origins", "citations", "dependencies", "owners", "evidence"]
)
def test_global_record_ids_cannot_be_duplicated(category):
    value, materials = _fixture()
    value[category].append(copy.deepcopy(value[category][0]))
    with pytest.raises(ValueError):
        validate_publication_records(value, artifact_bytes=materials)


def test_record_id_cannot_be_reused_across_categories():
    value, materials = _fixture()
    value["dependencies"][0]["id"] = "citation-fixture"
    with pytest.raises(ValueError):
        validate_publication_records(value, artifact_bytes=materials)


LINKS = [
    ("origins", "permission_basis_ids", True),
    ("origins", "contributor_declaration_ids", True),
    ("origins", "citation_ids", True),
    ("owners", "authority_basis_ids", True),
    ("owners", "authorization_basis_id", False),
]


@pytest.mark.parametrize(
    "category,field,is_list",
    LINKS,
    ids=[
        "origin-permission",
        "origin-contributor",
        "origin-citation",
        "owner-authority",
        "owner-authorization",
    ],
)
def test_every_typed_link_rejects_missing_target(category, field, is_list):
    value, materials = _fixture()
    value[category][0][field] = ["missing-record"] if is_list else "missing-record"
    with pytest.raises(ValueError):
        validate_publication_records(value, artifact_bytes=materials)


@pytest.mark.parametrize(
    "category,field,target,is_list",
    [
        ("origins", "permission_basis_ids", "citation-fixture", True),
        ("origins", "permission_basis_ids", "authority-fixture", True),
        ("origins", "contributor_declaration_ids", "permission-fixture", True),
        ("origins", "citation_ids", "permission-fixture", True),
        ("owners", "authority_basis_ids", "permission-fixture", True),
        ("owners", "authorization_basis_id", "authority-fixture", False),
    ],
    ids=[
        "citation-as-permission",
        "authority-as-permission",
        "permission-as-contributor",
        "permission-as-citation",
        "permission-as-authority",
        "authority-as-authorization",
    ],
)
def test_existing_wrong_kind_record_cannot_supply_evidence(category, field, target, is_list):
    value, materials = _fixture()
    value[category][0][field] = [target] if is_list else target
    with pytest.raises(ValueError):
        validate_publication_records(value, artifact_bytes=materials)


@pytest.mark.parametrize(
    "evidence_id,path,owner_id,link",
    [
        ("permission-fixture", "evidence/permission.txt", "origin-fixture", "permission_basis_ids"),
        (
            "contributor-fixture",
            "evidence/contributor.txt",
            "origin-fixture",
            "contributor_declaration_ids",
        ),
        ("authority-fixture", "evidence/authority.txt", "owner-fixture", "authority_basis_ids"),
        (
            "authorization-fixture",
            "evidence/authorization.txt",
            "owner-fixture",
            "authorization_basis_id",
        ),
    ],
    ids=["permission", "contributor", "authority", "authorization"],
)
def test_unavailable_evidence_bytes_propagate_to_referencing_record(
    evidence_id, path, owner_id, link
):
    value, materials = _fixture()
    del materials[path]
    result = validate_publication_records(value, artifact_bytes=materials)
    assert any(
        p["record_id"] == evidence_id
        and p["field"] == "artifact"
        and p["reason"] == "artifact_bytes_not_supplied"
        for p in result["pending_items"]
    )
    assert any(
        p["record_id"] == owner_id
        and p["field"] == link
        and p["reason"] == "referenced_evidence_pending"
        for p in result["pending_items"]
    )
    statuses = {r["record_id"]: r["status"] for r in result["record_validation_statuses"]}
    assert statuses[evidence_id] == statuses[owner_id] == "pending"
    _assert_no_approval(result)


def test_absent_byte_map_is_pending_instead_of_inventing_hash_verification():
    value, materials = _fixture()
    result = validate_publication_records(value)
    assert len(result["artifact_checks"]) == len(materials)
    assert {c["verification_status"] for c in result["artifact_checks"]} == {"not_supplied"}
    assert {p["reason"] for p in result["pending_items"]} == {
        "artifact_bytes_not_supplied",
        "referenced_evidence_pending",
    }
    _assert_no_approval(result)


@pytest.mark.parametrize(
    "case",
    ["same_size_wrong_bytes", "different_size", "wrong_digest"],
    ids=["same-size-wrong-bytes", "wrong-size", "wrong-digest"],
)
def test_supplied_bytes_must_match_exact_digest_and_size(case):
    value, materials = _fixture()
    if case == "same_size_wrong_bytes":
        materials["src/fixture.py"] = b"FIXTURE source\n"
    elif case == "different_size":
        materials["src/fixture.py"] += b"extra"
    else:
        value["origins"][0]["artifact"]["sha256"] = "0" * 64
    with pytest.raises(ValueError):
        validate_publication_records(value, artifact_bytes=materials)


def test_same_path_cannot_claim_two_distinct_artifact_hashes_without_bytes():
    value, _ = _fixture()
    second = copy.deepcopy(value["origins"][0])
    second["id"] = "second-origin"
    second["artifact"]["sha256"] = "0" * 64
    value["origins"].append(second)
    with pytest.raises(ValueError):
        validate_publication_records(value)


@pytest.mark.parametrize(
    "path",
    ["/abs", "../escape", "a/../b", "./a", "a//b", "a/", "a\\b", "C:drive", "", "a/./b"],
    ids=[
        "absolute",
        "parent",
        "embedded-parent",
        "dot-prefix",
        "double-slash",
        "trailing-slash",
        "backslash",
        "colon",
        "empty",
        "embedded-dot",
    ],
)
def test_artifact_reference_requires_canonical_relative_posix_path(path):
    value, materials = _fixture()
    value["origins"][0]["artifact"]["path"] = path
    with pytest.raises(ValueError):
        validate_publication_records(value, artifact_bytes=materials)


@pytest.mark.parametrize(
    "path",
    ["/abs", "../escape", "a//b", "a\\b"],
    ids=["absolute", "parent", "double-slash", "backslash"],
)
def test_caller_byte_map_keys_obey_the_same_path_contract(path):
    value, materials = _fixture()
    materials[path] = b"unused fixture bytes"
    with pytest.raises(ValueError):
        validate_publication_records(value, artifact_bytes=materials)


@pytest.mark.parametrize(
    "field,bad",
    [
        ("sha256", "A" * 64),
        ("sha256", "a" * 63),
        ("sha256", "g" * 64),
        ("sha256", None),
        ("bytes", -1),
        ("bytes", True),
        ("bytes", 1.0),
    ],
    ids=[
        "uppercase-hash",
        "short-hash",
        "nonhex-hash",
        "missing-hash",
        "negative-size",
        "boolean-size",
        "float-size",
    ],
)
def test_artifact_reference_rejects_malformed_hash_and_size(field, bad):
    value, materials = _fixture()
    value["origins"][0]["artifact"][field] = bad
    with pytest.raises(ValueError):
        validate_publication_records(value, artifact_bytes=materials)


@pytest.mark.parametrize(
    "bad",
    ["fixture source\n", bytearray(b"fixture source\n"), None],
    ids=["text", "mutable-bytearray", "missing"],
)
def test_byte_map_values_must_be_bytes(bad):
    value, materials = _fixture()
    materials["src/fixture.py"] = bad
    with pytest.raises(ValueError):
        validate_publication_records(value, artifact_bytes=materials)


@pytest.mark.parametrize(
    "category,field,bad",
    [
        ("citations", "classification", "paper-equivalent"),
        ("citations", "year", True),
        ("citations", "year", 0),
        ("citations", "authors", []),
        ("citations", "authors", ["Author", "Author"]),
        ("dependencies", "role", "approved"),
        ("dependencies", "artifact_kind", "source"),
        ("dependencies", "redistributed", "false"),
        ("owners", "publication_authorized", 1),
        ("owners", "decided_at", "2026-10-20T12:00:00"),
        ("evidence", "kind", "citation"),
        ("evidence", "documented_at", "yesterday"),
        ("citations", "source_url", "file:///tmp/reference"),
        ("citations", "source_url", "https://user:password@example.invalid/reference"),
        ("origins", "symbol", "two\nlines"),
        ("owners", "decision_maker", " "),
    ],
    ids=[
        "classification",
        "boolean-year",
        "zero-year",
        "empty-authors",
        "duplicate-authors",
        "dependency-role",
        "artifact-kind",
        "redistribution-text",
        "authorization-integer",
        "timezone-missing",
        "evidence-kind",
        "invalid-time",
        "file-url",
        "credential-url",
        "control-character",
        "empty-decision-maker",
    ],
)
def test_structural_types_and_declared_enums_reject_contradictions(category, field, bad):
    value, materials = _fixture()
    value[category][0][field] = bad
    with pytest.raises(ValueError):
        validate_publication_records(value, artifact_bytes=materials)


@pytest.mark.parametrize(
    "classification",
    ["reproduction", "adaptation", "original"],
    ids=["reproduction", "adaptation", "original"],
)
def test_citation_classification_is_not_a_rights_or_fidelity_decision(classification):
    value, materials = _fixture()
    value["citations"][0]["classification"] = classification
    result = validate_publication_records(value, artifact_bytes=materials)
    assert result["records"]["citations"][0]["classification"] == classification
    _assert_no_approval(result)


def test_redistribution_true_cannot_use_empty_notice_list():
    value, materials = _fixture()
    value["dependencies"][0]["notices"] = []
    with pytest.raises(ValueError):
        validate_publication_records(value, artifact_bytes=materials)
    value["dependencies"][0]["redistributed"] = False
    result = validate_publication_records(value, artifact_bytes=materials)
    assert result["records"]["dependencies"][0]["redistributed"] is False
    _assert_no_approval(result)


@pytest.mark.parametrize(
    "role,artifact_kind",
    [("direct", "wheel"), ("system", "system_binary")],
    ids=["direct-wheel", "system-binary"],
)
def test_direct_distribution_and_system_binary_records_remain_distinct(role, artifact_kind):
    value, materials = _fixture()
    item = value["dependencies"][0]
    item.update(role=role, artifact_kind=artifact_kind)
    if role == "system":
        raw = materials.pop("dependency/fixture.whl")
        materials["system/fixture-tool"] = raw
        item["artifact"]["path"] = "system/fixture-tool"
        item["extras"] = []
    result = validate_publication_records(value, artifact_bytes=materials)
    dependency = result["records"]["dependencies"][0]
    assert dependency["role"] == role
    assert dependency["artifact_kind"] == artifact_kind
    assert result["pending_items"] == []
    _assert_no_approval(result)


def test_validator_preserves_inputs_and_returns_independent_metadata():
    value, materials = _fixture()
    original, original_materials = copy.deepcopy(value), copy.deepcopy(materials)
    first = validate_publication_records(value, artifact_bytes=materials)
    second = validate_publication_records(value, artifact_bytes=materials)
    assert first == second
    assert value == original and materials == original_materials
    first["records"]["origins"][0]["differences"].append("result-only fixture mutation")
    assert value == original and second["records"] == original


@pytest.mark.parametrize(
    "bad",
    [float("nan"), float("inf"), float("-inf")],
    ids=["nan", "positive-infinity", "negative-infinity"],
)
def test_nonfinite_metadata_is_rejected_before_any_complete_status(bad):
    value, materials = _fixture()
    value["citations"][0]["year"] = bad
    with pytest.raises(ValueError):
        validate_publication_records(value, artifact_bytes=materials)


@pytest.mark.parametrize(
    "category", GROUPS, ids=["origins", "citations", "dependencies", "owners", "evidence"]
)
def test_record_group_must_be_an_array(category):
    value, materials = _fixture()
    value[category] = {}
    with pytest.raises(ValueError):
        validate_publication_records(value, artifact_bytes=materials)


def test_unknown_evidence_kind_cannot_be_deferred_into_an_untyped_record():
    value, materials = _fixture()
    item = value["evidence"][0]
    del item["kind"]
    item.update(status="pending", pending=[_pending("kind")])
    with pytest.raises(ValueError):
        validate_publication_records(value, artifact_bytes=materials)


@pytest.mark.parametrize("field", ["id", "status", "pending"], ids=["id", "status", "pending"])
def test_every_record_requires_its_identity_status_and_pending_list(field):
    value, materials = _fixture()
    del value["citations"][0][field]
    with pytest.raises(ValueError):
        validate_publication_records(value, artifact_bytes=materials)


def test_pending_status_requires_an_actual_unknown_field():
    value, materials = _fixture()
    value["citations"][0]["status"] = "pending"
    with pytest.raises(ValueError):
        validate_publication_records(value, artifact_bytes=materials)


@pytest.mark.parametrize(
    "category,field",
    [
        ("origins", "permission_basis_ids"),
        ("origins", "contributor_declaration_ids"),
        ("owners", "authority_basis_ids"),
    ],
    ids=["permission", "contributor", "authority"],
)
def test_required_evidence_arrays_cannot_claim_known_empty(category, field):
    value, materials = _fixture()
    value[category][0][field] = []
    with pytest.raises(ValueError):
        validate_publication_records(value, artifact_bytes=materials)


def test_notice_references_cannot_repeat_the_same_path():
    value, materials = _fixture()
    notices = value["dependencies"][0]["notices"]
    notices.append(copy.deepcopy(notices[0]))
    with pytest.raises(ValueError):
        validate_publication_records(value, artifact_bytes=materials)


def test_validation_needs_no_file_or_url_open(monkeypatch):
    value, materials = _fixture()

    def forbidden(*args, **kwargs):
        pytest.fail("Metadata validation attempted file or network I/O")

    with monkeypatch.context() as context:
        context.setattr("builtins.open", forbidden)
        context.setattr(Path, "open", forbidden)
        context.setattr(urllib.request, "urlopen", forbidden)
        context.setattr(socket, "create_connection", forbidden)
        context.setattr(socket, "socket", forbidden)
        result = validate_publication_records(value, artifact_bytes=materials)
    assert result["pending_items"] == []
    _assert_no_approval(result)


def test_v1_validation_returns_independent_copy_and_preserves_unknown_legacy_fields():
    legacy = {
        "schema_version": "shadow-zoo-provenance-v1",
        "historical_extension": {"declaration": ["Unverified historical fixture"]},
    }
    before = copy.deepcopy(legacy)
    result = validate_publication_records(legacy)
    assert result["records"] == before
    result["records"]["historical_extension"]["declaration"].append("result-only mutation")
    assert legacy == before
    assert result["v2_validation_performed"] is False
    _assert_no_approval(result)


def test_v1_reader_preserves_historical_declarations_without_v2_promotion():
    raw = b"""schema_version = "shadow-zoo-provenance-v1"
[project]
name = "Historical fixture"
owner_license_status = "pending_owner_decision"
external_publication_authorized = false
[[implementation]]
files = ["legacy.py"]
origin = "Historical source fixture"
upstream_pipeline_reproduction = false
"""
    result = read_publication_records(raw)
    assert result["input_schema_version"] == "shadow-zoo-provenance-v1"
    assert result["historical"] is True
    assert result["syntactically_valid"] is None
    assert result["v2_validation_performed"] is False
    assert result["records"] == {
        "schema_version": "shadow-zoo-provenance-v1",
        "project": {
            "name": "Historical fixture",
            "owner_license_status": "pending_owner_decision",
            "external_publication_authorized": False,
        },
        "implementation": [
            {
                "files": ["legacy.py"],
                "origin": "Historical source fixture",
                "upstream_pipeline_reproduction": False,
            }
        ],
    }
    assert result["pending_items"][0]["reason"] == "historical_only_no_promotion"
    assert result["artifact_checks"] == []
    assert result["record_validation_statuses"] == []
    _assert_no_approval(result)


def test_v2_toml_reader_requires_explicit_new_schema_and_keeps_four_empty_categories_pending():
    raw = b"""schema_version = "shadow-zoo-publication-records-v2"
origins = []
citations = []
dependencies = []
owners = []
evidence = []
"""
    result = read_publication_records(raw)
    assert result["syntactically_valid"] is True
    assert {p["category"] for p in result["pending_items"]} == set(CORE_GROUPS)
    assert {p["reason"] for p in result["pending_items"]} == {"missing_independent_category"}
    _assert_no_approval(result)


@pytest.mark.parametrize(
    "raw",
    [b"schema_version = ", b"\xff", b"a = 1\na = 2\n"],
    ids=["incomplete", "non-utf8", "duplicate-key"],
)
def test_toml_reader_rejects_malformed_or_non_utf8_bytes(raw):
    with pytest.raises(ValueError):
        read_publication_records(raw)


@pytest.mark.parametrize(
    "raw",
    ["schema_version = 'shadow-zoo-provenance-v1'", None, bytearray()],
    ids=["text", "none", "mutable-bytearray"],
)
def test_toml_reader_rejects_non_bytes_inputs(raw):
    with pytest.raises(ValueError):
        read_publication_records(raw)
