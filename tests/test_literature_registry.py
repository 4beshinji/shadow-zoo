"""Synthetic U07 source cards
    no real paper comparison or acquisition claim."""

import copy
import hashlib
import json

import pytest

from shadow_zoo.audit_sources import ReferenceArtifacts
from shadow_zoo.literature_registry import VERSION, LiteratureError, LiteratureRegistry

HASH = hashlib.sha256(b"synthetic primary fixture").hexdigest()
COMMIT = "a" * 40
TIME = "2026-10-19T01:02:03+00:00"


def card(identifier="paper-v1", kind="paper"):
    implementation = kind == "original_implementation"
    return {
        "card_id": identifier, "work_id": "fixture-work", "title": "Synthetic source",
        "authors": ["Fixture author"], "year": 2026,
        "url": "https://example.invalid/source/v1", "source_type": kind,
        "revision": COMMIT if implementation else "v1", "revision_status": "fixed",
        "commit": COMMIT if implementation else None,
        "published_at": TIME, "retrieved_at": TIME,
        "sections": ["src/fixture.py:score"] if implementation else ["section1"],
        "content_sha256": HASH, "terms": "Synthetic fixture, no external rights assertion",
        "acquisition_status": "imported",
        "import_origin": {"kind": "manual", "recorded_at": TIME,
                          "evidence_ref": "local synthetic fixture receipt"},
        "unknown_reasons": {} if implementation else {"commit": "Not a code reference"},
        "next_condition": "Independent method comparison remains separate",
        "supersedes": [], "relationship": {"kind": "initial", "reason": None},
        "annotations": {}, "reference_id": identifier,
    }


def document(*cards):
    return {"schema_version": VERSION, "cards": {c["card_id"]: c for c in cards}}


def registry(*cards, previous=None):
    return LiteratureRegistry(document(*(cards or [card()])), previous=previous)


def unresolved(kind="original_implementation"):
    value = card(kind=kind)
    for field in ("authors", "year", "revision", "commit", "published_at", "retrieved_at",
                  "content_sha256", "terms", "reference_id"):
        value[field] = None
    value["unknown_reasons"] = {k: "Required fixture metadata not yet obtained" for k in
                               ("authors", "year", "revision", "commit", "published_at",
                                "retrieved_at", "content_sha256", "terms", "reference_id")}
    value.update(revision_status="unknown", acquisition_status="not_acquired", import_origin=None,
                 next_condition="Obtain original full revision, bytes and usage terms")
    return value


def store(tmp_path, value, *, content=b"synthetic primary fixture"):
    (tmp_path / "source.txt").write_bytes(content)
    kind = value["source_type"]
    ref = {"reference_id": value["reference_id"], "kind": kind,
           "locator": value["url"], "sha256": value["content_sha256"],
           "acquisition_status": "acquired",
           "artifact_integrity": {"status": "verified", "evidence_ref": "synthetic fixture",
                                  "reason": "Synthetic declaration, verifier checks actual bytes"}}
    if kind == "paper":
        ref.update(version=value["revision"], sections=value["sections"], equations=[],
                   equations_reason="No equation in synthetic text")
    elif kind == "original_implementation":
        ref.update(commit=value["commit"], path="src/fixture.py", symbol="score")
    else:
        ref.update(spec_id="fixture-spec", revision=value["revision"],
                   sections=["section1"], symbols=["score"])
    entry = {"reference": ref, "url": value["url"], "revision": value["revision"],
             "retrieved_on": "2026-10-19", "byte_length": len(content),
             "sha256": value["content_sha256"],
             "artifact_location": {"root_id": "explicit", "path": "source.txt"},
             "viewing_scope": value["sections"], "status": "acquired",
             "reason": "Synthetic local import", "parent_reference_id": None}
    return ReferenceArtifacts({"schema_version": "method-audit-reference-store-v1",
                               "references": {value["reference_id"]: entry}},
                              {"explicit": tmp_path})


def test_literal_canonical_roundtrip_and_detached_metadata():
    value = card()
    data = document(value)
    encoded = json.dumps(data, sort_keys=True, ensure_ascii=False, allow_nan=False,
                         separators=(",", ":")).encode()
    result = LiteratureRegistry.from_bytes(encoded)
    assert result.digest == hashlib.sha256(encoded).hexdigest()
    value["title"] = "caller changed"
    result.document["cards"]["paper-v1"]["title"] = "detached changed"
    result.card("paper-v1")["sections"].append("detached")
    assert result.card("paper-v1")["title"] == "Synthetic source"
    assert result.card("paper-v1")["sections"] == ["section1"]
    assert LiteratureRegistry.from_bytes(encoded).document == result.document


def test_same_bytes_mirror_urls_and_unknown_hashes_are_distinct():
    one, mirror = card(), card("mirror")
    mirror["url"] = "https://example.invalid/mirror"
    unknown = unresolved()
    unknown["card_id"] = "unacquired"
    result = registry(one, mirror, unknown)
    assert result.same_content("paper-v1") == ("mirror", "paper-v1")
    assert result.same_content("unacquired") == ()
    assert result.status("mirror")["primary_verified"] is False


def test_correction_and_version_append_preserve_old_card_and_hash():
    first = registry()
    old_hash = first.digest
    corrected = card("paper-v2")
    corrected.update(revision="v2", content_sha256="b" * 64, supersedes=["paper-v1"],
                     relationship={"kind": "correction", "reason": "Corrected original text"})
    following = registry(card(), corrected, previous=first)
    assert following.card("paper-v1") == first.card("paper-v1")
    assert following.card("paper-v2")["content_sha256"] == "b" * 64
    assert first.digest == old_hash and following.digest != old_hash
    changed = card()
    changed["revision"] = "v2"
    with pytest.raises(LiteratureError, match="immutable_card_changed"):
        registry(changed, previous=first)
    with pytest.raises(LiteratureError, match="immutable_card_changed"):
        LiteratureRegistry(document(), previous=first)


@pytest.mark.parametrize("relationship", ["new_version", "correction", "metadata_update"])
def test_all_relationships_and_shared_ancestor_history(relationship):
    a, b, c, d = card("a"), card("b"), card("c"), card("d")
    for value, parents in [(b, ["a"]), (c, ["a"]), (d, ["b", "c"])]:
        value.update(supersedes=parents, relationship={"kind": relationship, "reason": "Explicit"})
    result = registry(a, b, c, d)
    assert set(result.document["cards"]) == {"a", "b", "c", "d"}
    assert result.card("d")["supersedes"] == ["b", "c"]


@pytest.mark.parametrize("fault", ["missing", "cycle", "self", "other_work"])
def test_invalid_history_rejected(fault):
    a, b = card("a"), card("b")
    b.update(supersedes=["a"], relationship={"kind": "correction", "reason": "Correction"})
    if fault == "missing":
        b["supersedes"] = ["missing"]
    elif fault == "cycle":
        a.update(supersedes=["b"], relationship={"kind": "new_version", "reason": "Cycle"})
    elif fault == "self":
        b["supersedes"] = ["b"]
    else:
        b["work_id"] = "another work"
    with pytest.raises(LiteratureError):
        registry(a, b)


def test_unknowns_and_next_condition_remain_visible_without_fake_acquisition():
    value = unresolved()
    result = registry(value)
    status = result.status(value["card_id"])
    assert status["pending"] == ["not_acquired", "revision_unpinned", "rights_unknown",
                                 "authors_unknown", "year_unknown", "published_at_unknown",
                                 "reference_binding_pending"]
    assert status["next_condition"] == "Obtain original full revision, bytes and usage terms"
    assert not status["primary_verified"] and not status["method_connection_approved"]
    assert result.card(value["card_id"])["content_sha256"] is None


@pytest.mark.parametrize("kind", ["paper", "original_implementation", "original_spec"])
def test_primary_verification_delegates_actual_byte_checks(tmp_path, kind):
    value = card(kind=kind)
    if kind == "original_spec":
        value["sections"] = ["section1", "score"]
    result = registry(value)
    source = store(tmp_path, value)
    evidence = result.verify_primary(value["card_id"], source)
    assert evidence["primary_verified"] is True
    assert evidence["byte_evidence"]["reference_bytes_verified"] is True
    assert evidence["byte_evidence"]["references"][value["reference_id"]]["sha256"] == HASH
    assert not evidence["human_comparison_verified"]
    assert not evidence["method_connection_approved"] and not evidence["issuer_authenticated"]
    assert result.status(value["card_id"])["primary_verified"] is False
    (tmp_path / "source.txt").write_bytes(b"different artifact bytes")
    with pytest.raises(ValueError, match="reference_unverified"):
        result.verify_primary(value["card_id"], source)


def test_secondary_news_never_becomes_primary_or_approves_missing_original(tmp_path):
    value = card("news", "secondary")
    result = registry(value, unresolved())
    assert result.status("news")["pending"] == ["secondary_source"]
    with pytest.raises(LiteratureError, match="source_unresolved"):
        result.verify_primary("news", store(tmp_path, card()))
    assert result.status("paper-v1")["primary_verified"] is False
    assert result.status("paper-v1")["method_connection_approved"] is False


def test_mutable_repository_requires_new_fixed_commit_card(tmp_path):
    moving = card("repo-main", "original_implementation")
    moving.update(revision="main", revision_status="mutable", commit=None)
    moving["unknown_reasons"]["commit"] = "Branch viewed, full commit not obtained"
    first = registry(moving)
    assert first.status("repo-main")["pending"] == ["revision_unpinned"]
    with pytest.raises(LiteratureError, match="source_unresolved"):
        first.verify_primary("repo-main", store(tmp_path, card()))
    pinned = card("repo-commit", "original_implementation")
    pinned.update(supersedes=["repo-main"],
                  relationship={"kind": "metadata_update", "reason": "Full commit obtained"})
    following = registry(moving, pinned, previous=first)
    assert following.card("repo-main")["revision"] == "main"
    assert following.verify_primary("repo-commit", store(tmp_path, pinned))["primary_verified"]


@pytest.mark.parametrize("field", ["authors", "year", "published_at", "terms", "reference_id"])
def test_known_missing_citation_or_rights_keeps_reason_and_next_condition(field, tmp_path):
    value = card()
    value[field] = None
    value["unknown_reasons"][field] = "Not yet verified"
    result = registry(value)
    assert result.status("paper-v1")["pending"]
    with pytest.raises(LiteratureError, match="source_unresolved"):
        result.verify_primary("paper-v1", store(tmp_path, card()))


@pytest.mark.parametrize("change,code", [
    (lambda c: c.update(extra=1), "fields_differ"),
    (lambda c: c.update(card_id="different"), "card_id_differs"),
    (lambda c: c.update(year=True), "invalid_year"),
    (lambda c: c.update(source_type="news-as-paper"), "unknown_source_type"),
    (lambda c: c.update(revision_status="fixed", revision="main"), "moving_revision"),
    (lambda c: c.update(url="file:///private/confirmation"), "invalid_url"),
    (lambda c: c.update(url="https://user:secret@example.invalid"), "invalid_url"),
    (lambda c: c.update(published_at="2026-10-19"), "timezone_required"),
    (lambda c: c.update(retrieved_at="bad date"), "invalid_timestamp"),
    (lambda c: c.update(content_sha256="g" * 64), "invalid_sha256"),
    (lambda c: c.update(next_condition=""), "invalid_text"),
    (lambda c: c.update(annotations=[]), "invalid_annotations"),
    (lambda c: c.update(acquisition_status="primary_verified"), "unknown_acquisition_status"),
    (lambda c: c["import_origin"].update(kind="runtime_url_fetch"), "unsupported_import_origin"),
])
def test_closed_card_and_specific_invalid_fields(change, code):
    value = card()
    change(value)
    with pytest.raises(LiteratureError, match=code):
        LiteratureRegistry({"schema_version": VERSION, "cards": {"paper-v1": value}})


@pytest.mark.parametrize("fault", ["missing_reason", "invented_reason", "missing_import",
                                    "unacquired_hash", "missing_commit", "invalid_commit"])
def test_cross_field_unknown_import_and_revision_rules(fault):
    value = card()
    if fault == "missing_reason":
        value["unknown_reasons"] = {}
    elif fault == "invented_reason":
        value["unknown_reasons"]["title"] = "Actually known"
    elif fault == "missing_import":
        value["import_origin"] = None
    elif fault == "unacquired_hash":
        value["acquisition_status"] = "not_acquired"
    else:
        value = card(kind="original_implementation")
        value["commit"] = None if fault == "missing_commit" else "abc123"
        if value["commit"] is None:
            value["unknown_reasons"]["commit"] = "No full pin"
    with pytest.raises(LiteratureError):
        registry(value)


@pytest.mark.parametrize("field,replacement", [("url", "https://example.invalid/other"),
    ("revision", "v2"), ("content_sha256", "c" * 64), ("source_type", "original_spec"),
    ("sections", ["other section"]), ("retrieved_at", "2026-10-20T00:00:00Z")])
def test_g03_reference_binding_cannot_borrow_other_provenance(tmp_path, field, replacement):
    original = card()
    changed = copy.deepcopy(original)
    changed[field] = replacement
    with pytest.raises(LiteratureError, match="reference_(provenance|scope|retrieval)_differs"):
        registry(changed).verify_primary("paper-v1", store(tmp_path, original))


def test_input_output_metadata_not_worker_permissions_and_no_network(monkeypatch, tmp_path):
    import socket
    monkeypatch.setattr(socket, "create_connection", lambda *_: pytest.fail("Unexpected network"))
    value = card()
    value["annotations"] = {"game": "owner declaration", "worker_input_authorized": False}
    result = registry(value)
    evidence = result.verify_primary("paper-v1", store(tmp_path, value))
    assert evidence["method_connection_approved"] is False
    assert result.card("paper-v1")["annotations"]["worker_input_authorized"] is False


@pytest.mark.parametrize("data", [b'{"schema_version":"a","schema_version":"b"}',
    b'{"cards":{"same":0,"same":1}}', b'{"x": NaN}', b'{"x":1e400}', b'\xff',
    b'[' * 2000 + b'0' + b']' * 2000, "{}", {}])
def test_import_parser_refuses_duplicate_keys_nonfinite_invalid_or_nonbytes(data):
    with pytest.raises(LiteratureError):
        LiteratureRegistry.from_bytes(data)


def test_unknown_typed_arguments_and_non_native_cycles():
    result = registry()
    with pytest.raises(LiteratureError, match="unknown_card"):
        result.card("missing")
    with pytest.raises(LiteratureError, match="typed_previous_required"):
        registry(previous={})
    with pytest.raises(LiteratureError, match="typed_reference_store_required"):
        result.verify_primary("paper-v1", {})
    value = card()
    value["annotations"]["self"] = value
    with pytest.raises(LiteratureError, match="not_native_json"):
        registry(value)
    for bad in (set(), object(), "\ud800"):
        value = card()
        value["annotations"]["bad"] = bad
        with pytest.raises(LiteratureError):
            registry(value)
