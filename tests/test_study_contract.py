"""Independent finite metadata examples; no method execution or scientific claims."""

import copy
import hashlib
from pathlib import Path

import pytest

from shadow_zoo import artifacts
from shadow_zoo import study_contract as study


@pytest.fixture
def claim():
    return {
        "claim_id": "row-transfer", "question_id": "new-draw", "claim_type": "transfer",
        "estimand": "AUROC difference on the declared row game",
        "game_signature": {
            "split_unit": "record", "membership_unit": "record", "score_unit": "record",
            "intervention": "observational_membership", "count_visibility": "public",
            "donor_law": "not_applicable", "query_columns": ["x"],
            "aggregation": "none", "weighting": "equal_population", "metric": "AUROC",
        },
        "scope": {
            "workflow": "generalize-row-same-schema", "population": "finite artificial law",
            "sampling_rule": "independent synthetic draws", "corpus_revision": None,
            "generator_revision": "empirical-control-v1", "calibration": "pooled nonmembers",
            "primary_contrast": "fixed settings on a new draw", "run_anchor": None,
            "disclosure_history": None,
        },
        "input_authority": {"actor": "method-worker", "visible_inputs": ["release", "query"],
                            "hidden_inputs": ["confirmation_truth"]},
        "role": "documentation", "independent_unit": None,
        "implementation_state": "planned", "support_state": "not_assessed",
        "evidence_state": "not_provided", "evidence_refs": [], "claim_refs": [],
        "unknown_reasons": {"scope.corpus_revision": "No corpus used in this artificial example",
                            "scope.run_anchor": "No run supplied",
                            "scope.disclosure_history": "No disclosure history supplied",
                            "independent_unit": "No actual population evidence supplied"},
        "transfer": {"mode": "without_target_tuning", "setting_sha256": "a" * 64,
                     "selection_scope": "development draws only"},
        "formal_guarantee": None,
    }


def contract(claim, evidence=(), peers=()):
    return {"schema_version": "study-contract-v1", "claims": [claim, *peers],
            "evidence": list(evidence)}


def evidence(claim, tmp_path, *, category="execution", kind="execution_observed"):
    # This file contains no empirical observation: it is a byte-verification fixture.
    report = tmp_path / "report.json"
    report.write_bytes(b'{"fixture":true}\n')
    node = {"evidence_id": "report", "kind": kind, "category": category,
            "artifact_ref": {"run_id": "run-1", "artifact": {
                "path": "report.json", "sha256": hashlib.sha256(report.read_bytes()).hexdigest(),
                "bytes": len(report.read_bytes()),
            }}}
    claim.update(evidence_state="provided", evidence_refs=["report"])
    return node


def test_missing_evidence_is_valid_without_support_or_mutation(claim, monkeypatch):
    original = copy.deepcopy(claim)

    def forbidden(*args, **kwargs):
        pytest.fail("Metadata validation attempted filesystem access")

    monkeypatch.setattr(Path, "open", forbidden)
    monkeypatch.setattr(Path, "read_bytes", forbidden)
    monkeypatch.setattr(Path, "read_text", forbidden)
    monkeypatch.setattr(artifacts, "verify", forbidden)
    result = study.validate_claim(claim)
    assert result == original
    assert result["evidence_state"] == "not_provided"
    assert result["support_state"] == "not_assessed"
    result["scope"]["population"] = "changed copy"
    assert claim == original


@pytest.mark.parametrize("kind", ["fixture", "interface", "registered_condition", "transfer",
                                  "official", "formal_guarantee"])
def test_six_claim_scopes(claim, tmp_path, kind):
    claim["claim_type"] = kind
    if kind != "transfer":
        claim["transfer"] = None
    nodes = []
    if kind == "registered_condition":
        claim["scope"]["workflow"] = "cross-evaluate-dataset-tuned"
    if kind == "formal_guarantee":
        proof = evidence(claim, tmp_path, category="dp_proof", kind="source_static")
        accounting = copy.deepcopy(proof)
        accounting.update(evidence_id="accountant", category="dp_accounting")
        claim["evidence_refs"].append("accountant")
        claim["formal_guarantee"] = {
            "assumptions": "Artificial metadata only; proof contents are not validated",
            "proof_refs": ["report"], "accounting_refs": ["accountant"],
        }
        nodes = [proof, accounting]
    assert study.validate_claim(claim, evidence=nodes) == claim


@pytest.mark.parametrize("field,value", [
    ("claim_id", "bad/id"), ("claim_id", ""), ("claim_type", "universal"),
    ("role", "secret-owner"), ("implementation_state", "supported"),
    ("support_state", "official"), ("evidence_state", "unknown"),
    ("independent_unit", "seed"), ("claim_refs", ["missing"]),
    ("evidence_refs", ["missing"]), ("evidence_refs", "report"),
    ("support_state", "supported"), ("support_state", "refuted"),
    ("unknown_reasons", {}), ("transfer", None),
])
def test_bad_declarations_fail_with_claim_and_field(claim, field, value):
    claim[field] = value
    with pytest.raises(ValueError, match=f"claim .*: {field}"):
        study.validate_claim(claim)


@pytest.mark.parametrize("where", ["claim", "scope", "game_signature", "input_authority"])
def test_unknown_and_missing_fields(claim, where):
    target = claim if where == "claim" else claim[where]
    target["unregistered"] = True
    with pytest.raises(ValueError, match=f"row-transfer: {where}"):
        study.validate_claim(claim)
    del target["unregistered"]
    del target[next(iter(target))]
    with pytest.raises(ValueError):
        study.validate_claim(claim)


@pytest.mark.parametrize("change", ["duplicate_claim", "self_cycle", "cycle", "game",
                                    "query_order", "metric"])
def test_graph_identity_cycles_and_incompatible_contrasts(claim, change):
    second = copy.deepcopy(claim)
    second["claim_id"] = "second"
    if change == "duplicate_claim":
        second["claim_id"] = claim["claim_id"]
    elif change == "self_cycle":
        claim["claim_refs"] = [claim["claim_id"]]
    elif change == "cycle":
        claim["claim_refs"] = [second["claim_id"]]
        second["claim_refs"] = [claim["claim_id"]]
    elif change == "game":
        second["game_signature"]["intervention"] = "replace_one"
    elif change == "query_order":
        claim["game_signature"]["query_columns"] = ["x", "y"]
        second["game_signature"]["query_columns"] = ["y", "x"]
    else:
        second["game_signature"]["metric"] = "MAE"
    with pytest.raises(ValueError, match="claim .*: (claim_id|claim_refs|game_signature)"):
        study.validate_study_contract(contract(claim, peers=[second]))


def test_distinct_games_can_remain_linked_as_different_questions(claim):
    second = copy.deepcopy(claim)
    second.update(claim_id="other-game", question_id="other-question",
                  claim_refs=[claim["claim_id"]])
    second["game_signature"]["intervention"] = "replace_one"
    assert study.validate_claim(second, claims=[claim]) == second


def test_diamond_and_long_lineages_do_not_require_recursion(claim):
    peers = []
    for i in range(1200):
        peer = copy.deepcopy(claim)
        peer.update(claim_id=f"c{i}", claim_refs=([f"c{i - 1}"] if i else []))
        peers.append(peer)
    claim["claim_refs"] = ["c1199", "c1198"]
    assert study.validate_claim(claim, claims=peers) == claim


def test_target_retuning_cannot_be_a_no_tuning_transfer(claim):
    claim["transfer"]["mode"] = "target_retuned"
    with pytest.raises(ValueError, match="row-transfer: transfer.mode"):
        study.validate_claim(claim)


def test_hash_only_verification_reads_only_the_declared_file(claim, tmp_path, monkeypatch):
    node = evidence(claim, tmp_path)
    (tmp_path / "truth.json").write_text('{"secret":true}')
    before = {p.name: p.read_bytes() for p in tmp_path.iterdir()}
    opened = []
    original = Path.open

    def track(path, *args, **kwargs):
        opened.append(path.name)
        return original(path, *args, **kwargs)

    monkeypatch.setattr(Path, "open", track)
    c = contract(claim, [node])
    result = study.verify_evidence_refs(c, run_roots={"run-1": tmp_path})
    assert result == [node["artifact_ref"]]
    assert opened == ["report.json"]
    assert claim["support_state"] == "not_assessed"
    assert {p.name: p.read_bytes() for p in tmp_path.iterdir()} == before


@pytest.mark.parametrize("path", ["/tmp/report.json", "../report.json", "a/../../report.json",
                                 "a/../report.json", "./report.json", "a//report.json",
                                 "a\\report.json", "report.json/", ".", "\x00bad"])
def test_unsafe_paths_are_rejected_before_read(claim, tmp_path, path, monkeypatch):
    node = evidence(claim, tmp_path)
    node["artifact_ref"]["artifact"]["path"] = path
    monkeypatch.setattr(artifacts, "verify", lambda *a: pytest.fail("unsafe read"))
    with pytest.raises(
        ValueError, match="row-transfer: evidence.report.artifact_ref.artifact.path",
    ):
        study.verify_evidence_refs(contract(claim, [node]), run_roots={"run-1": tmp_path})


@pytest.mark.parametrize("change", ["hash", "bytes", "run", "missing", "symlink",
                                    "parent_symlink", "tamper"])
def test_reference_corruption_and_cross_run_fail(claim, tmp_path, change):
    node = evidence(claim, tmp_path)
    record = node["artifact_ref"]["artifact"]
    if change == "hash":
        record["sha256"] = "0" * 64
    elif change == "bytes":
        record["bytes"] += 1
    elif change == "run":
        node["artifact_ref"]["run_id"] = "unapproved-run"
    elif change == "missing":
        (tmp_path / "report.json").unlink()
    elif change in {"symlink", "parent_symlink"}:
        root = tmp_path / "root"
        root.mkdir()
        if change == "symlink":
            (root / "report.json").symlink_to(tmp_path / "report.json")
        else:
            (root / "escape").symlink_to(tmp_path, target_is_directory=True)
            record["path"] = "escape/report.json"
        tmp_path = root
    else:
        (tmp_path / "report.json").write_bytes(b'{"tampered":true}')
    with pytest.raises(ValueError, match="row-transfer: evidence.report.artifact_ref"):
        study.verify_evidence_refs(contract(claim, [node]), run_roots={"run-1": tmp_path})


@pytest.mark.parametrize("value", [True, -1, 1.0, "1"])
def test_artifact_size_is_strict_integer(claim, tmp_path, value):
    node = evidence(claim, tmp_path)
    node["artifact_ref"]["artifact"]["bytes"] = value
    with pytest.raises(ValueError, match="artifact.bytes"):
        study.validate_claim(claim, evidence=[node])


def test_evidence_ids_and_executed_artifacts_are_required(claim, tmp_path):
    node = evidence(claim, tmp_path)
    with pytest.raises(ValueError, match="duplicate ID"):
        study.validate_claim(claim, evidence=[node, copy.deepcopy(node)])
    node["artifact_ref"] = None
    with pytest.raises(ValueError, match="observed evidence requires an artifact"):
        study.validate_claim(claim, evidence=[node])


@pytest.mark.parametrize("kind", ["planned", "test_defined", "source_static"])
def test_unexecuted_evidence_cannot_support_performance(claim, tmp_path, kind):
    node = evidence(claim, tmp_path, kind=kind)
    claim["support_state"] = "supported"
    with pytest.raises(ValueError, match="support_state"):
        study.validate_claim(claim, evidence=[node])


def test_official_claim_requires_official_result(claim, tmp_path):
    node = evidence(claim, tmp_path)
    claim.update(claim_type="official", transfer=None, support_state="supported")
    with pytest.raises(ValueError, match="requires observed official_result"):
        study.validate_claim(claim, evidence=[node])
    node["category"] = "official_result"
    assert study.validate_claim(claim, evidence=[node]) == claim


@pytest.mark.parametrize("change", ["auroc_only", "missing_proof", "missing_accounting",
                                    "planned_proof", "absent_artifact"])
def test_formal_guarantee_needs_both_typed_references(claim, tmp_path, change):
    node = evidence(claim, tmp_path)
    claim.update(claim_type="formal_guarantee", transfer=None, formal_guarantee={
        "assumptions": "declared adjacency and release accounting",
        "proof_refs": ["report"], "accounting_refs": ["report"],
    })
    if change != "auroc_only":
        node.update(category="dp_proof", kind="source_static")
        accountant = copy.deepcopy(node)
        accountant.update(evidence_id="accountant", category="dp_accounting")
        claim["evidence_refs"].append("accountant")
        claim["formal_guarantee"]["accounting_refs"] = ["accountant"]
        nodes = [node, accountant]
        if change == "missing_proof":
            claim["formal_guarantee"]["proof_refs"] = []
        elif change == "missing_accounting":
            claim["formal_guarantee"]["accounting_refs"] = []
        elif change == "planned_proof":
            node["kind"] = "planned"
        else:
            node["artifact_ref"] = None
    else:
        nodes = [node]
    with pytest.raises(ValueError, match="row-transfer: formal_guarantee"):
        study.validate_claim(claim, evidence=nodes)
