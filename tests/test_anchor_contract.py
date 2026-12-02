"""Finite source-bound metadata fixtures; no real method or secret data execution."""

import hashlib
import json
from dataclasses import FrozenInstanceError
from pathlib import Path

import pytest

from shadow_zoo import artifacts as a
from shadow_zoo import evidence_verification as e

SECRET = "DO_NOT_OUTPUT_PRIVATE_TRUTH"


def write(root, name, value, *, raw=False):
    # Synthetic lock fixtures declare an actual supported writer version explicitly.
    if not raw and name.endswith(".lock.json") and type(value) is dict:
        kind = Path(name).name
        version = (
            "shadow-zoo-bayesian-search-v1"
            if kind == "search.lock.json"
            else "shadow-zoo-cross-evaluation-v1"
            if kind == "campaign.lock.json"
            else "shadow-zoo-generalization-v1"
            if "worlds" in value
            else "shadow-zoo-mia-v1"
        )
        value = {**value, "config": {"schema_version": version, **value.get("config", {})}}
    content = value if raw else (json.dumps(value, sort_keys=True) + "\n").encode()
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
    return {"path": name, "bytes": len(content), "sha256": hashlib.sha256(content).hexdigest()}


def fixture(root):
    truth = write(root, "episodes/0/truth.json", SECRET.encode(), raw=True)
    query = write(root, "episodes/0/query.json", [{"x": 1}])
    source = write(root, "source_snapshot/source.py", b"# synthetic\n", raw=True)
    plan = write(
        root,
        "plan.lock.json",
        {
            "config": {"private_marker": SECRET},
            "snapshots": [source],
            "episodes": [{"leaves": [query, truth]}],
            "sources": [{"path": "/external/not-read", "sha256": "a" * 64, "bytes": 1}],
        },
    )
    prediction = write(root, "tasks/0/prediction.json", {"scores": [0.25, 0.75]})
    receipt = write(
        root,
        "tasks/0/receipt.json",
        {
            "inputs": [plan, query],
            "outputs": [prediction],
        },
    )
    predict = write(
        root,
        "predict-seal.json",
        {
            "plan": plan,
            "receipts": [receipt],
            "records": [{"prediction": prediction}],
        },
    )
    calibration = write(root, "calibration-seal.json", {"prediction_seal": predict})
    metric = write(root, "evaluation-metrics.json", {"value": 0.8})
    report = write(
        root,
        "report.json",
        {
            "plan": plan,
            "prediction_seal": predict,
            "calibration_seal": calibration,
            "metrics": metric,
        },
    )
    write(root, "plan.anchor.json", plan)
    write(root, "predict-seal.json.anchor.json", predict)
    return {"plan": plan, "predict": predict, "report": report}, prediction


def snapshot(root):
    return {
        str(p.relative_to(root)): (p.stat().st_mtime_ns, hashlib.sha256(p.read_bytes()).hexdigest())
        for p in root.rglob("*")
        if p.is_file()
    }


def test_predict_closure_accepts_and_run_bytes_and_mtimes_are_unchanged(tmp_path):
    refs, _ = fixture(tmp_path)
    before = snapshot(tmp_path)
    result = e.verify_evidence(tmp_path, {"plan": refs["plan"], "predict": refs["predict"]})
    assert snapshot(tmp_path) == before
    summary = result.as_dict()
    assert summary["status"] == "sealed_verified"
    assert summary["prediction_seal_externally_expected"]
    assert summary["opaque_files"] >= 1
    assert not summary["prediction_precommitment_established"]
    assert not summary["independent_evaluation_established"]
    assert SECRET not in json.dumps(summary)
    assert result.json_document("predict-seal.json")["plan"] == refs["plan"]
    assert len(result.references()) == summary["verified_files"]


def test_predict_only_does_not_invent_prepare_time_plan_holding(tmp_path):
    refs, _ = fixture(tmp_path)
    result = e.verify_evidence(tmp_path, {"predict": refs["predict"]})
    assert result.as_dict()["externally_expected_stages"] == ["predict"]
    assert result.reference("plan.lock.json") == refs["plan"]


def test_plan_only_does_not_verify_future_predictions(tmp_path):
    refs, _ = fixture(tmp_path)
    result = e.verify_evidence(tmp_path, {"plan": refs["plan"]})
    assert not result.as_dict()["prediction_seal_externally_expected"]
    with pytest.raises(e.EvidenceVerificationError, match="uncaptured_reference"):
        result.reference("predict-seal.json")


def test_report_closure_includes_expected_prediction_but_no_prior_holding_claim(tmp_path):
    refs, _ = fixture(tmp_path)
    result = e.verify_evidence(tmp_path, {"report": refs["report"]})
    assert result.reference("predict-seal.json") == refs["predict"]
    assert not result.as_dict()["prediction_seal_externally_expected"]
    assert not result.as_dict()["creation_time_verified"]


def test_changed_prediction_leaf_rejects_without_private_diagnostics(tmp_path):
    refs, pred = fixture(tmp_path)
    (tmp_path / pred["path"]).write_bytes(b"x" * pred["bytes"])
    with pytest.raises(e.EvidenceVerificationError) as error:
        e.verify_evidence(tmp_path, {"predict": refs["predict"]})
    assert error.value.code == "hash_mismatch"
    assert SECRET not in str(error.value) and pred["path"] not in str(error.value)


def test_all_local_anchors_recomputed_cannot_replace_external_expected_seal(tmp_path):
    refs, pred = fixture(tmp_path)
    changed = write(tmp_path, pred["path"], {"scores": [0.9, 0.1]})
    new = write(
        tmp_path, "predict-seal.json", {"plan": refs["plan"], "records": [{"prediction": changed}]}
    )
    write(tmp_path, "predict-seal.json.anchor.json", new)
    with pytest.raises(e.EvidenceVerificationError):
        e.verify_evidence(tmp_path, {"predict": refs["predict"]})


def test_distinct_plan_reference_is_rejected_even_when_both_files_match(tmp_path):
    refs, _ = fixture(tmp_path)
    other = write(tmp_path, "other/plan.lock.json", {})
    predict = write(tmp_path, "predict-seal.json", {"plan": other, "records": []})
    with pytest.raises(e.EvidenceVerificationError, match="plan_reference_mismatch"):
        e.verify_evidence(tmp_path, {"plan": refs["plan"], "predict": predict})


@pytest.mark.parametrize(
    "bad", ["", "../secret", "/tmp/secret", "./x", "x//y", "x/../y", "x\\y", "x\x00y"]
)
def test_unsafe_path_rejected_without_echo(tmp_path, bad):
    with pytest.raises(e.EvidenceVerificationError) as error:
        e.verify_evidence(tmp_path, {"plan": {"path": bad, "sha256": "a" * 64, "bytes": 1}})
    assert error.value.code == "unsafe_reference"
    assert str(error.value) == "unsafe_reference"


@pytest.mark.parametrize(
    "expectations",
    [
        None,
        {},
        [],
        {"plan": {"path": "x", "sha256": "a" * 64}},
        {"plan": {"path": "x", "sha256": "g" * 64, "bytes": 1}},
        {"plan": {"path": "x", "sha256": "a" * 64, "bytes": True}},
    ],
)
def test_missing_or_invalid_external_expectations_are_not_local_fallback(tmp_path, expectations):
    fixture(tmp_path)
    with pytest.raises(e.EvidenceVerificationError):
        e.verify_evidence(tmp_path, expectations)


def test_parent_and_leaf_symlinks_are_rejected(tmp_path):
    other = tmp_path / "outside"
    other.mkdir()
    ref = write(other, "plan.lock.json", {})
    root = tmp_path / "root"
    root.mkdir()
    (root / "plan.lock.json").symlink_to(other / "plan.lock.json")
    with pytest.raises(e.EvidenceVerificationError):
        e.verify_evidence(root, {"plan": ref})
    (root / "plan.lock.json").unlink()
    (root / "nested").symlink_to(other, target_is_directory=True)
    with pytest.raises(e.EvidenceVerificationError):
        e.verify_evidence(root, {"plan": {**ref, "path": "nested/plan.lock.json"}})


def test_truth_bytes_are_hash_checked_but_never_parsed(tmp_path, monkeypatch):
    refs, _ = fixture(tmp_path)
    real = e.parse_checked_json
    seen = []

    def parse(content):
        assert SECRET.encode() != content
        seen.append(content)
        return real(content)

    monkeypatch.setattr(e, "parse_checked_json", parse)
    result = e.verify_evidence(tmp_path, {"predict": refs["predict"]})
    assert (
        result.reference("episodes/0/truth.json")["sha256"]
        == hashlib.sha256(SECRET.encode()).hexdigest()
    )
    with pytest.raises(e.EvidenceVerificationError, match="opaque_bytes_not_exported"):
        result.raw_bytes("episodes/0/truth.json")
    with pytest.raises(e.EvidenceVerificationError, match="not_declared_metadata"):
        result.json_document("episodes/0/truth.json")
    assert seen


def test_explicit_truth_metadata_request_is_rejected(tmp_path):
    refs, _ = fixture(tmp_path)
    with pytest.raises(e.EvidenceVerificationError, match="truth_is_opaque"):
        e.verify_evidence(tmp_path, {"plan": refs["plan"]}, json_paths=("episodes/0/truth.json",))


def test_json_parse_uses_the_exact_hash_checked_snapshot(tmp_path, monkeypatch):
    refs, pred = fixture(tmp_path)
    original = (tmp_path / pred["path"]).read_bytes()
    real = e.verified_bytes_once

    def read(root, ref):
        value = real(root, ref)
        if ref["path"] == pred["path"]:
            assert value == original
        return value

    monkeypatch.setattr(e, "verified_bytes_once", read)
    result = e.verify_evidence(
        tmp_path, {"predict": refs["predict"]}, json_paths=("predict-seal.json",)
    )
    assert result.json_document("predict-seal.json")["plan"] == refs["plan"]
    (tmp_path / pred["path"]).write_bytes(b"LIVE_FILE_CHANGED")
    assert result.json_document("predict-seal.json")["plan"] == refs["plan"]


def test_low_level_json_function_reads_once_and_does_not_call_legacy_verify(tmp_path, monkeypatch):
    ref = write(tmp_path, "x.json", {"fixed": [1]})
    real = a.verified_bytes_once
    calls = []

    def read(root, record):
        calls.append(record["path"])
        return real(root, record)

    monkeypatch.setattr(a, "verified_bytes_once", read)
    monkeypatch.setattr(a, "verify", lambda *args: pytest.fail("legacy verify called"))
    monkeypatch.setattr(a, "read_json", lambda *args: pytest.fail("legacy second read called"))
    assert a.verified_json_once(tmp_path, ref) == {"fixed": [1]}
    assert calls == ["x.json"]


@pytest.mark.parametrize(
    "content,code",
    [
        (b'{"x":1,"x":2}', "duplicate_json_key"),
        (b'{"x":NaN}', "nonfinite_json"),
        (b'{"x":1e999}', "nonfinite_json"),
        (b"not JSON " + SECRET.encode(), "invalid_json"),
    ],
)
def test_invalid_json_is_sanitized(tmp_path, content, code):
    ref = write(tmp_path, "plan.lock.json", content, raw=True)
    with pytest.raises(e.EvidenceVerificationError) as error:
        e.verify_evidence(tmp_path, {"plan": ref})
    assert error.value.code == code and SECRET not in str(error.value)


def test_concurrent_change_detected_by_final_reference_rescan(tmp_path, monkeypatch):
    refs, pred = fixture(tmp_path)
    real = e.verified_bytes_once
    modified = False

    def read(root, ref):
        nonlocal modified
        value = real(root, ref)
        if ref["path"] == pred["path"] and not modified:
            modified = True
            (root / ref["path"]).write_bytes(b"changed")
        return value

    monkeypatch.setattr(e, "verified_bytes_once", read)
    with pytest.raises(e.EvidenceVerificationError) as error:
        e.verify_evidence(tmp_path, {"predict": refs["predict"]})
    assert error.value.details == {"status": "changing", "code": "reference_changed"}


def test_conflicting_same_path_reference_rejects(tmp_path):
    refs, pred = fixture(tmp_path)
    predict = write(
        tmp_path,
        "predict-seal.json",
        {
            "plan": refs["plan"],
            "records": [{"prediction": pred}, {"prediction": {**pred, "sha256": "b" * 64}}],
        },
    )
    with pytest.raises(e.EvidenceVerificationError, match="conflicting_reference"):
        e.verify_evidence(tmp_path, {"predict": predict})


def test_private_accessors_return_detached_documents_and_refs(tmp_path):
    refs, _ = fixture(tmp_path)
    result = e.verify_evidence(tmp_path, {"predict": refs["predict"]})
    body = result.json_document("predict-seal.json")
    body["records"].clear()
    ref = result.reference("predict-seal.json")
    ref["sha256"] = "b" * 64
    assert result.json_document("predict-seal.json")["records"]
    assert result.reference("predict-seal.json") == refs["predict"]
    with pytest.raises(FrozenInstanceError):
        result._summary = b"changed"


@pytest.mark.parametrize("key", ["search_sha256", "campaign_sha256"])
def test_hash_only_lock_binding_compares_external_expected_plan(tmp_path, key):
    plan = write(tmp_path, "search.lock.json", {"config": {}})
    stage = write(tmp_path, "selection.json", {key: "b" * 64})
    with pytest.raises(e.EvidenceVerificationError, match="plan_reference_mismatch"):
        e.verify_evidence(tmp_path, {"plan": plan, "selection": stage})


def test_nested_subrun_plan_is_not_compared_to_outer_plan(tmp_path):
    outer = write(tmp_path, "search.lock.json", {})
    child = write(tmp_path, "cells/x/plan.lock.json", {})
    report = write(tmp_path, "cells/x/report.json", {"plan": {**child, "path": "plan.lock.json"}})
    stage = write(
        tmp_path,
        "report.json",
        {
            "search_sha256": outer["sha256"],
            "confirmation": {
                "reports": [report],
            },
        },
    )
    result = e.verify_evidence(tmp_path, {"plan": outer, "report": stage})
    assert result.reference(child["path"]) == child


def test_cli_success_and_failure_are_sanitized_and_read_only(tmp_path, capsys):
    refs, _ = fixture(tmp_path / "run")
    bundle = tmp_path / "expected.json"
    bundle.write_text(
        json.dumps(
            {
                "schema_version": e.EXPECTED_VERSION,
                "seals": {"predict": refs["predict"]},
                "json_paths": [],
            }
        )
    )
    before = snapshot(tmp_path / "run")
    e.main(["--root", str(tmp_path / "run"), "--expected-seals", str(bundle)])
    result = capsys.readouterr()
    assert json.loads(result.out)["status"] == "sealed_verified"
    assert SECRET not in result.out and snapshot(tmp_path / "run") == before
    bundle.write_text(SECRET)
    with pytest.raises(SystemExit) as error:
        e.main(["--root", str(tmp_path / "run"), "--expected-seals", str(bundle)])
    result = capsys.readouterr()
    assert error.value.code == 2 and SECRET not in result.err
    assert json.loads(result.err)["status"] == "invalid"


def test_package_cli_dispatch_uses_core_without_loading_method_controllers(tmp_path):
    import subprocess
    import sys

    refs, _ = fixture(tmp_path / "run")
    bundle = tmp_path / "expected.json"
    bundle.write_text(
        json.dumps(
            {
                "schema_version": e.EXPECTED_VERSION,
                "seals": {"predict": refs["predict"]},
                "json_paths": [],
            }
        )
    )
    before = snapshot(tmp_path / "run")
    source = str(Path(e.__file__).parents[1])
    script = (
        "import sys,runpy;sys.path.insert(0,sys.argv.pop(1));"
        "sys.argv[0]='shadow-zoo';runpy.run_module('shadow_zoo',run_name='__main__');"
        "assert not any(n.startswith(('shadow_zoo.runner','shadow_zoo.registry','pwscup')) "
        "for n in sys.modules)"
    )
    result = subprocess.run(
        [
            sys.executable,
            "-I",
            "-S",
            "-B",
            "-c",
            script,
            source,
            "verify-evidence",
            "--root",
            str(tmp_path / "run"),
            "--expected-seals",
            str(bundle),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0 and not result.stderr
    assert json.loads(result.stdout)["status"] == "sealed_verified"
    assert SECRET not in result.stdout and snapshot(tmp_path / "run") == before


def test_actual_nested_BO_child_run_relative_references_are_rebased(tmp_path):
    plan = write(tmp_path, "search.lock.json", {"config": {}})
    prefix = "confirmation/cell-a/"
    truth = write(tmp_path, prefix + "episodes/0/truth.json", b"PRIVATE", raw=True)
    local_truth = {**truth, "path": "episodes/0/truth.json"}
    child = write(tmp_path, prefix + "plan.lock.json", {"episodes": [{"leaves": [local_truth]}]})
    local_child = {**child, "path": "plan.lock.json"}
    prediction = write(tmp_path, prefix + "predict-seal.json", {"plan": local_child, "records": []})
    report = write(
        tmp_path,
        prefix + "report.json",
        {
            "plan": local_child,
            "prediction_seal": {**prediction, "path": "predict-seal.json"},
        },
    )
    outer = write(
        tmp_path,
        "report.json",
        {"search_sha256": plan["sha256"], "confirmation": {"reports": [report]}},
    )
    result = e.verify_evidence(tmp_path, {"plan": plan, "report": outer})
    assert result.reference(truth["path"]) == truth
    assert result.reference(child["path"]) == child


def test_actual_cross_task_and_child_run_reference_namespaces(tmp_path):
    plan = write(tmp_path, "campaign.lock.json", {"config": {}})
    selection = write(tmp_path, "tasks/t/selection.json", {"mode": "fixed"})
    selections = write(
        tmp_path,
        "selections.json",
        {
            "campaign_sha256": plan["sha256"],
            "tasks": [
                {"id": "t", "selection": {**selection, "path": "selection.json"}},
            ],
        },
    )
    prefix = "tasks/t/confirmation/cells/a/"
    truth = write(tmp_path, prefix + "truth.json", b"PRIVATE", raw=True)
    child = write(
        tmp_path,
        prefix + "plan.lock.json",
        {
            "worlds": [
                {
                    "leaves": {
                        "truth": {**truth, "path": "truth.json"},
                    }
                }
            ]
        },
    )
    prediction = write(
        tmp_path,
        prefix + "predict-seal.json",
        {
            "plan": {**child, "path": "plan.lock.json"},
            "records": [],
        },
    )
    seal = write(
        tmp_path,
        "confirmation-predictions.json",
        {
            "selections": selections,
            "tasks": [
                {
                    "id": "t",
                    "predictions": [
                        {**prediction, "path": "confirmation/cells/a/predict-seal.json"}
                    ],
                },
            ],
        },
    )
    result = e.verify_evidence(tmp_path, {"plan": plan, "predict": seal})
    assert result.reference(truth["path"]) == truth
    assert result.reference(selection["path"]) == selection


@pytest.mark.parametrize("truth_first", [False, True])
def test_metadata_truth_alias_is_rejected_before_child_parse(tmp_path, monkeypatch, truth_first):
    private = write(tmp_path, "tasks/x/receipt.json", {"private": SECRET})
    # Insertion order is retained by this explicit raw JSON fixture.
    body = (
        {"truth": private, "receipts": [private]}
        if truth_first
        else {"receipts": [private], "truth": private}
    )
    content = json.dumps(body).encode()
    seal = write(tmp_path, "predict-seal.json", content, raw=True)
    real = e.parse_checked_json

    def parse(value):
        assert value != (tmp_path / "tasks/x/receipt.json").read_bytes()
        return real(value)

    monkeypatch.setattr(e, "parse_checked_json", parse)
    with pytest.raises(e.EvidenceVerificationError, match="opaque_metadata_request"):
        e.verify_evidence(tmp_path, {"predict": seal})


def test_novel_seal_suffix_does_not_grant_metadata_authority(tmp_path, monkeypatch):
    refs, _ = fixture(tmp_path)
    novel = write(tmp_path, "novel-seal.json", {"private": SECRET})
    seal = write(
        tmp_path, "predict-seal.json", {"plan": refs["plan"], "records": [{"prediction": novel}]}
    )
    real = e.parse_checked_json

    def parse(value):
        assert value != (tmp_path / novel["path"]).read_bytes()
        return real(value)

    monkeypatch.setattr(e, "parse_checked_json", parse)
    result = e.verify_evidence(tmp_path, {"predict": seal})
    assert result.reference(novel["path"]) == novel
    with pytest.raises(e.EvidenceVerificationError, match="opaque_bytes_not_exported"):
        result.raw_bytes(novel["path"])
    with pytest.raises(e.EvidenceVerificationError, match="not_declared_metadata"):
        result.json_document(novel["path"])


def test_json_paths_cannot_promote_opaque_prediction_data(tmp_path):
    refs, prediction = fixture(tmp_path)
    with pytest.raises(e.EvidenceVerificationError, match="opaque_metadata_request"):
        e.verify_evidence(tmp_path, {"predict": refs["predict"]}, json_paths=(prediction["path"],))


def test_arbitrary_nested_labels_and_contradictory_roles_do_not_authorize_parse(tmp_path):
    child = write(tmp_path, "report.json", {"private": SECRET})
    novel = write(tmp_path, "predict-seal.json", {"unexpected": {"plan": child}})
    with pytest.raises(e.EvidenceVerificationError, match="unsupported_reference_role"):
        e.verify_evidence(tmp_path, {"predict": novel})
    contradictory = write(tmp_path, "predict-seal.json", {"plan": child})
    with pytest.raises(e.EvidenceVerificationError, match="contradictory_reference_role"):
        e.verify_evidence(tmp_path, {"predict": contradictory})


def test_authoritative_plan_truth_alias_blocks_receipt_parse_even_when_receipt_listed_first(
    tmp_path, monkeypatch
):
    private = write(tmp_path, "tasks/x/receipt.json", {"private": SECRET})
    plan = write(tmp_path, "plan.lock.json", {"worlds": [{"leaves": {"truth": private}}]})
    content = json.dumps({"receipts": [private], "plan": plan, "records": []}).encode()
    seal = write(tmp_path, "predict-seal.json", content, raw=True)
    real = e.parse_checked_json

    def parse(value):
        assert value != (tmp_path / private["path"]).read_bytes()
        return real(value)

    monkeypatch.setattr(e, "parse_checked_json", parse)
    with pytest.raises(e.EvidenceVerificationError, match="opaque_metadata_request"):
        e.verify_evidence(tmp_path, {"predict": seal})


@pytest.mark.parametrize("role", ["prediction", "inputs", "calibration"])
def test_data_roles_do_not_promote_an_arbitrary_known_metadata_filename(
    tmp_path, monkeypatch, role
):
    sensitive = write(tmp_path, "report.json", {"private": SECRET})
    value = [sensitive] if role == "inputs" else sensitive
    seal = write(tmp_path, "predict-seal.json", {"records": [{role: value}]})
    real = e.parse_checked_json

    def parse(content):
        assert content != (tmp_path / sensitive["path"]).read_bytes()
        return real(content)

    monkeypatch.setattr(e, "parse_checked_json", parse)
    if role == "inputs":
        with pytest.raises(e.EvidenceVerificationError, match="unsupported_reference_role"):
            e.verify_evidence(tmp_path, {"predict": seal})
    else:
        result = e.verify_evidence(tmp_path, {"predict": seal})
        with pytest.raises(e.EvidenceVerificationError, match="opaque_bytes_not_exported"):
            result.raw_bytes(sensitive["path"])


@pytest.mark.parametrize("wrapped", ["dictionary", "list", "scalar"])
def test_singular_metadata_roles_reject_wrappers_and_wrong_shapes(tmp_path, wrapped):
    plan = write(tmp_path, "plan.lock.json", {})
    value = (
        {"unexpected": plan} if wrapped == "dictionary" else [plan] if wrapped == "list" else "plan"
    )
    seal = write(tmp_path, "predict-seal.json", {"plan": value})
    with pytest.raises(e.EvidenceVerificationError, match="unsupported_reference_shape"):
        e.verify_evidence(tmp_path, {"predict": seal})


@pytest.mark.parametrize("version", ["shadow-zoo-mia-group-v2", "unknown", None])
def test_unreviewed_or_missing_workflow_versions_are_explicitly_unsupported(tmp_path, version):
    content = json.dumps(
        {
            "config": {"schema_version": version},
            "group_assignment": {"path": "not-read", "sha256": "a" * 64, "bytes": 1},
        }
    ).encode()
    plan = write(tmp_path, "plan.lock.json", content, raw=True)
    with pytest.raises(e.EvidenceVerificationError, match="unsupported_workflow_version"):
        e.verify_evidence(tmp_path, {"plan": plan})


@pytest.mark.parametrize("stage", ["plan", "predict", "prediction"])
def test_external_stage_label_cannot_mislabel_a_report_as_plan_or_prediction(tmp_path, stage):
    report = write(tmp_path, "report.json", {})
    with pytest.raises(e.EvidenceVerificationError, match="contradictory_external_stage"):
        e.verify_evidence(tmp_path, {stage: report})


def test_nonmetadata_input_and_metadata_expected_alias_is_rejected(tmp_path):
    data = write(tmp_path, "report.json", {"private": SECRET})
    receipt = write(tmp_path, "tasks/x/receipt.json", {"inputs": [data], "outputs": []})
    with pytest.raises(e.EvidenceVerificationError, match="opaque_metadata_request"):
        e.verify_evidence(tmp_path, {"receipt": receipt, "report": data})
