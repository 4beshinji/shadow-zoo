"""Real local-byte tests using a Zoo-original sentinel, never paper approval."""

import copy
import hashlib
import json
import os
import socket
import urllib.request

import pytest

from shadow_zoo.audit_contracts import SEMANTIC_ITEMS
from shadow_zoo.audit_sources import SCHEMA, ReferenceArtifacts
from shadow_zoo.method_audit import MethodAudits, contract_hash


@pytest.fixture
def artifact_case(tmp_path):
    root = tmp_path / "permitted"
    root.mkdir()
    payload = b"Zoo-original test specification: sentinel VALUE = 1.\n"
    (root / "spec.txt").write_bytes(payload)
    (tmp_path / "sentinel.py").write_text("VALUE = 1\n")
    reference = {
        "reference_id": "sentinel-spec-v1", "kind": "original_spec",
        "locator": "https://example.invalid/sentinel/spec-v1", "spec_id": "sentinel",
        "revision": "v1", "sections": ["contract"], "symbols": ["VALUE"],
        "sha256": hashlib.sha256(payload).hexdigest(), "acquisition_status": "acquired",
        "artifact_integrity": {"status": "verified", "evidence_ref": "sentinel-artifact",
                               "reason": "Local test artifact; no external source claim."},
    }
    entry = {
        "reference": copy.deepcopy(reference), "url": reference["locator"], "revision": "v1",
        "retrieved_on": "2026-10-19", "byte_length": len(payload), "sha256": reference["sha256"],
        "artifact_location": {"root_id": "approved", "path": "spec.txt"},
        "viewing_scope": ["contract", "VALUE"], "status": "acquired",
        "reason": "Locally authored test-only original specification.", "parent_reference_id": None,
    }
    manifest = {"schema_version": SCHEMA, "references": {reference["reference_id"]: entry}}
    symbol = {"path": "sentinel.py", "symbol": "VALUE"}
    semantic = {
        "status": "verified", "finding": "Sentinel constant agrees with original test spec.",
        "reason": None, "reference_locators": [{"reference_id": reference["reference_id"],
                                                "location": "contract"}],
        "implementation_locators": [symbol],
    }
    contract = {"method": "sentinel", "parameters": {"value": 1}}
    review = {
        "review_id": "sentinel-review", "parent_review_id": None, "reviewer": "test reviewer",
        "reviewed_on": "2026-10-19", "claim_scope": "project_original", "scope_reason": None,
        "verdict": "first_party_original", "comparison_status": "verified",
        "primary_references": [copy.deepcopy(reference)], "implementation_symbols": [symbol],
        "semantics": {name: copy.deepcopy(semantic) for name in SEMANTIC_ITEMS},
        "runtime_sources": [{"path": "sentinel.py", "sha256": hashlib.sha256(
            (tmp_path / "sentinel.py").read_bytes()).hexdigest()}],
        "dynamic": {"required": False, "status": "not_required", "reason": "Constant sentinel.",
                    "evidence_refs": []},
    }
    audit = {"schema_version": "method-connection-audit-v2", "methods": {
        "sentinel": {"contract_sha256": contract_hash(contract), "reviews": ["sentinel-review"]}},
        "reviews": {"sentinel-review": review}}
    return root, reference, manifest, contract, audit


def store_for(case):
    root, _, manifest, _, _ = case
    return ReferenceArtifacts(manifest, {"approved": root})


def test_only_selected_bytes_are_read_without_network(artifact_case, monkeypatch):
    root, ref, manifest, contract, audit_doc = artifact_case
    unused = copy.deepcopy(manifest["references"][ref["reference_id"]])
    unused["reference"]["reference_id"] = "unused-missing"
    unused["artifact_location"]["path"] = "absent.txt"
    manifest["references"]["unused-missing"] = unused

    def no_network(*args, **kwargs):
        pytest.fail("artifact verification attempted network access")

    monkeypatch.setattr(socket, "socket", no_network)
    monkeypatch.setattr(urllib.request, "urlopen", no_network)
    store = store_for(artifact_case)
    receipt = MethodAudits(audit_doc, root.parent).require(
        {"sentinel": contract}, required_schema="v2", reference_store=store)
    assert receipt["reference_bytes_verified"] is True
    assert receipt["method_execution_approved"] is False
    assert receipt["scientific_performance_claim"] is None
    evidence = receipt["reference_artifact_evidence"]
    assert evidence["references"][ref["reference_id"]]["sha256"] == ref["sha256"]
    assert evidence["human_comparison_verified"] is evidence["issuer_authenticated"] is False
    assert str(root) not in json.dumps(evidence)
    assert list(evidence["references"]) == [ref["reference_id"]]


@pytest.mark.parametrize("fault", ["same_length_bytes", "length", "missing", "root", "escape",
                                 "absolute", "dot", "backslash", "symlink", "directory_link",
                                 "directory", "fifo"])
def test_local_artifact_boundaries_refuse(artifact_case, fault):
    root, ref, manifest, contract, audit_doc = artifact_case
    entry = manifest["references"][ref["reference_id"]]
    path = root / "spec.txt"
    if fault == "same_length_bytes":
        path.write_bytes(b"x" * entry["byte_length"])
    elif fault == "length":
        path.write_bytes(b"changed length")
    elif fault == "missing":
        path.unlink()
    elif fault == "root":
        entry["artifact_location"]["root_id"] = "unapproved"
    elif fault in {"escape", "absolute", "dot", "backslash"}:
        entry["artifact_location"]["path"] = {
            "escape": "../spec.txt", "absolute": str(path), "dot": "./spec.txt",
            "backslash": "folder\\spec.txt"}[fault]
    elif fault == "symlink":
        outside = root.parent / "outside.txt"
        path.rename(outside)
        path.symlink_to(outside)
    elif fault == "directory_link":
        (root / "linked").symlink_to(root, target_is_directory=True)
        entry["artifact_location"]["path"] = "linked/spec.txt"
    elif fault == "directory":
        path.unlink()
        path.mkdir()
    else:
        path.unlink()
        os.mkfifo(path)
    with pytest.raises(ValueError, match="reference_unverified"):
        MethodAudits(audit_doc, root.parent).require(
            {"sentinel": contract}, reference_store=store_for(artifact_case))


def test_each_admission_rechecks_bytes_and_snapshot_is_detached(artifact_case):
    root, ref, manifest, contract, audit_doc = artifact_case
    store = store_for(artifact_case)
    digest = store.digest
    manifest["references"].clear()
    store.document["references"].clear()
    audit = MethodAudits(audit_doc, root.parent)
    receipt = audit.require({"sentinel": contract}, reference_store=store)
    receipt["reference_artifact_evidence"]["references"].clear()
    assert store.verify([ref])["references"]
    assert store.digest == digest
    with pytest.raises(AttributeError):
        store.digest = "0" * 64
    (root / "spec.txt").write_bytes(b"x" * (root / "spec.txt").stat().st_size)
    with pytest.raises(ValueError, match="reference_unverified"):
        audit.require({"sentinel": contract}, reference_store=store)


@pytest.mark.parametrize("fault", ["human", "scale", "ties", "fallback", "dynamic"])
def test_matching_bytes_do_not_complete_human_or_dynamic_comparison(artifact_case, fault):
    root, ref, _, contract, document = artifact_case
    store = store_for(artifact_case)
    assert store.verify([ref])["reference_bytes_verified"]
    review = document["reviews"]["sentinel-review"]
    if fault == "human":
        review["comparison_status"] = "unverified"
    elif fault == "dynamic":
        review["dynamic"].update(required=True, status="unverified")
    else:
        review["semantics"][fault].update(status="unverified", reason="Comparison incomplete.")
    calls = []
    with pytest.raises(ValueError):
        MethodAudits(document, root.parent).require({"sentinel": contract}, reference_store=store)
        calls.append("prediction")
    assert calls == []


@pytest.mark.parametrize("field", ["locator", "revision", "spec_id", "sha256"])
def test_same_id_cannot_rebind_review_provenance(artifact_case, field):
    root, _, _, contract, document = artifact_case
    store = store_for(artifact_case)
    ref = document["reviews"]["sentinel-review"]["primary_references"][0]
    ref[field] = "0" * 64 if field == "sha256" else "changed"
    with pytest.raises(ValueError, match="reference_unverified"):
        MethodAudits(document, root.parent).require({"sentinel": contract}, reference_store=store)


def test_new_reference_id_retains_append_only_history(artifact_case):
    root, ref, manifest, _, _ = artifact_case
    previous = store_for(artifact_case)
    revised = copy.deepcopy(manifest)
    old_id = ref["reference_id"]
    new_id = "sentinel-spec-v2"
    entry = copy.deepcopy(revised["references"][old_id])
    entry["reference"].update(reference_id=new_id, revision="v2")
    entry.update(revision="v2", parent_reference_id=old_id)
    revised["references"][new_id] = entry
    current = ReferenceArtifacts(revised, {"approved": root}, previous=previous)
    assert current.verify([ref])["references"][old_id]
    assert current.verify([entry["reference"]])["references"][new_id]
    assert previous.document == manifest
    revised["references"][old_id]["revision"] = "v2"
    revised["references"][old_id]["reference"]["revision"] = "v2"
    with pytest.raises(ValueError, match="new reference ID"):
        ReferenceArtifacts(revised, {"approved": root}, previous=previous)
    revised = current.document
    del revised["references"][old_id]
    with pytest.raises(ValueError):
        ReferenceArtifacts(revised, {"approved": root}, previous=previous)


@pytest.mark.parametrize("fault", ["date", "byte_bool", "digest", "scope", "moving", "url",
                                 "extra", "duplicate_scope", "parent_cycle"])
def test_manifest_has_strict_provenance(artifact_case, fault):
    _, ref, manifest, _, _ = artifact_case
    entry = manifest["references"][ref["reference_id"]]
    if fault == "date":
        entry["retrieved_on"] = "2026-02-30"
    elif fault == "byte_bool":
        entry["byte_length"] = True
    elif fault == "digest":
        entry["sha256"] = "0" * 64
    elif fault == "scope":
        entry["viewing_scope"] = ["contract"]
    elif fault == "moving":
        entry["revision"] = entry["reference"]["revision"] = "main"
    elif fault == "url":
        entry["url"] = "https://user:password@example.invalid/spec"
    elif fault == "extra":
        entry["ignored"] = True
    elif fault == "duplicate_scope":
        entry["viewing_scope"].append("contract")
    else:
        entry["parent_reference_id"] = ref["reference_id"]
    with pytest.raises(ValueError, match="reference_unverified"):
        store_for(artifact_case)


def test_unacquired_rows_remain_visible_and_refuse(artifact_case):
    root, ref, manifest, _, _ = artifact_case
    entry = manifest["references"][ref["reference_id"]]
    entry.update(status="unverified", retrieved_on=None, byte_length=None, sha256=None,
                 artifact_location=None, reason="Original artifact not acquired.")
    entry["reference"].update(acquisition_status="unverified", sha256=None)
    entry["reference"]["artifact_integrity"].update(status="unverified", evidence_ref=None)
    store = ReferenceArtifacts(manifest, {"approved": root})
    assert store.document["references"][ref["reference_id"]]["reason"]
    with pytest.raises(ValueError, match="missing acquired artifact"):
        store.verify([entry["reference"]])


def test_manifest_reader_rejects_duplicate_keys(artifact_case, tmp_path):
    root, _, manifest, _, _ = artifact_case
    path = tmp_path / "store.json"
    path.write_text(json.dumps(manifest))
    loaded = ReferenceArtifacts.read(path, {"approved": root})
    assert loaded.digest == store_for(artifact_case).digest
    path.write_text(json.dumps(manifest).replace('"schema_version":',
                   '"schema_version": "ignored", "schema_version":', 1))
    with pytest.raises(ValueError, match="duplicate JSON key"):
        ReferenceArtifacts.read(path, {"approved": root})


@pytest.mark.parametrize("store", [{}, object(), True])
def test_audit_requires_real_store_instance(artifact_case, store):
    root, _, _, contract, document = artifact_case
    with pytest.raises(ValueError, match="reference_unverified"):
        MethodAudits(document, root.parent).require({"sentinel": contract}, reference_store=store)


def test_replaced_root_or_ancestor_symlink_is_not_followed(artifact_case):
    root, ref, _, _, _ = artifact_case
    store = store_for(artifact_case)
    moved = root.with_name("moved")
    root.rename(moved)
    root.symlink_to(moved, target_is_directory=True)
    with pytest.raises(ValueError, match="reference_unverified"):
        store.verify([ref])


def test_artifact_change_during_streaming_is_detected(artifact_case, monkeypatch):
    root, ref, _, _, _ = artifact_case
    store = store_for(artifact_case)
    original_read = os.read
    changed = False

    def changing_read(descriptor, length):
        nonlocal changed
        result = original_read(descriptor, length)
        if result and not changed:
            changed = True
            with (root / "spec.txt").open("ab") as stream:
                stream.write(b"changed")
        return result

    monkeypatch.setattr(os, "read", changing_read)
    with pytest.raises(ValueError, match="reference_unverified"):
        store.verify([ref])


@pytest.mark.parametrize("selection", [[], {}, None])
def test_explicit_reference_selection_is_required(artifact_case, selection):
    with pytest.raises(ValueError, match="reference_unverified"):
        store_for(artifact_case).verify(selection)


def test_duplicate_selected_reference_is_rejected(artifact_case):
    _, ref, _, _, _ = artifact_case
    with pytest.raises(ValueError, match="duplicate selected"):
        store_for(artifact_case).verify([ref, ref])


def test_allowed_roots_do_not_enter_portable_manifest_digest(artifact_case, tmp_path):
    root, ref, manifest, _, _ = artifact_case
    alternative = tmp_path / "other-root"
    alternative.mkdir()
    (alternative / "spec.txt").write_bytes((root / "spec.txt").read_bytes())
    first = store_for(artifact_case)
    second = ReferenceArtifacts(manifest, {"approved": alternative})
    assert first.digest == second.digest
    assert first.verify([ref]) == second.verify([ref])


def test_constructor_rejects_initial_ancestor_symlink(artifact_case):
    root, _, manifest, _, _ = artifact_case
    ancestor = root.parent / "ancestor-link"
    ancestor.symlink_to(root.parent, target_is_directory=True)
    with pytest.raises(ValueError, match="reference_unverified"):
        ReferenceArtifacts(manifest, {"approved": ancestor / root.name})


@pytest.mark.parametrize("swap_after_open", [False, True])
def test_constructor_interleaving_never_redirects_lexical_root(
    artifact_case, monkeypatch, swap_after_open
):
    from shadow_zoo import audit_sources

    root, ref, manifest, _, _ = artifact_case
    outside = root.parent / "outside-declared-boundary"
    outside.mkdir()
    (outside / "spec.txt").write_bytes((root / "spec.txt").read_bytes())
    parked = root.parent / "original-root"
    open_directory = audit_sources._open_directory
    triggered = False

    def swap_root(path):
        nonlocal triggered
        if path == root and not triggered:
            triggered = True
            if swap_after_open:
                descriptor = open_directory(path)
            root.rename(parked)
            root.symlink_to(outside, target_is_directory=True)
            if swap_after_open:
                return descriptor
        return open_directory(path)

    monkeypatch.setattr(audit_sources, "_open_directory", swap_root)
    with pytest.raises(ValueError, match="reference_unverified"):
        store = ReferenceArtifacts(manifest, {"approved": root})
        store.verify([ref])
    assert triggered


def test_constructor_never_resolves_caller_root(artifact_case, monkeypatch):
    from pathlib import Path

    _, ref, _, _, _ = artifact_case

    def forbidden_resolve(*args, **kwargs):
        pytest.fail("caller permission boundary must not be symlink-resolved")

    monkeypatch.setattr(Path, "resolve", forbidden_resolve)
    assert store_for(artifact_case).verify([ref])["reference_bytes_verified"]


@pytest.mark.parametrize("root_form", ["relative", "parent", "double_anchor"])
def test_constructor_rejects_ambiguous_root_forms(artifact_case, root_form):
    from pathlib import Path

    root, _, manifest, _, _ = artifact_case
    value = {
        "relative": Path("relative/permitted"),
        "parent": root / ".." / root.name,
        "double_anchor": Path("/" + str(root)),
    }[root_form]
    with pytest.raises(ValueError, match="reference_unverified"):
        ReferenceArtifacts(manifest, {"approved": value})
