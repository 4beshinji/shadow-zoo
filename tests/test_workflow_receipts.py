"""Literal legacy metadata fixtures; no runner, model or truth interpretation."""

import copy
import hashlib

import pytest

from shadow_zoo import artifacts
from shadow_zoo.exposure_ledger import event_digest
from shadow_zoo.hypothesis_workflow import replay_events, workflow_ledger
from shadow_zoo.workflow_receipts import (
    EVENT_TYPE,
    ImportContext,
    WorkflowReceiptError,
    assign_new_output,
    import_bayes_search,
    import_cross_evaluation,
    import_event,
    import_generalization,
    import_run,
    import_validator,
    import_workflow,
)

IMPORTERS = {
    "run": import_run, "bayes-search": import_bayes_search,
    "cross-evaluate": import_cross_evaluation, "generalize": import_generalization,
}
STAGES = {
    "run": ["prepare", "generate", "predict", "calibrate", "score"],
    "bayes-search": ["prepare", "prepared", "search", "selection", "confirm"],
    "cross-evaluate": ["prepare", "prepared", "search", "predict", "score"],
    "generalize": ["prepare", "generator_fit", "sample", "features", "attack_fit",
                   "predict", "calibrate", "score", "opening"],
}


def snapshot(root):
    return {str(p.relative_to(root)): (p.read_bytes(), p.stat().st_mtime_ns)
            for p in root.rglob("*") if p.is_file()}


def legacy_fixture(root, workflow):
    """Explicit shapes copied from original producers; arbitrary byte leaves stay opaque."""
    root.mkdir()
    refs, bodies = {}, {}

    def save(stage, path, body, *, anchored=True):
        artifacts.publish_json(root / path, body)
        ref = artifacts.reference(root / path, root)
        refs[stage], bodies[stage] = ref, body
        if anchored:
            artifacts.publish_json(root / (path + ".anchor.json"), ref)
        return ref

    # A truth named leaf is deliberately invalid JSON. Verification may hash it,
    # but neither the shared core nor this importer may parse its meaning.
    truth = root / "worlds/confirmation/truth.json"
    artifacts.publish(truth, b"synthetic SECRET truth, not JSON\n")
    truth_ref = artifacts.reference(truth, root)
    source_key = "path" if workflow in {"bayes-search", "cross-evaluate"} else "label"
    sources = [{source_key: "legacy-source.py", "sha256": "a" * 64, "bytes": 123}]
    versions = {"run": "shadow-zoo-mia-v1", "bayes-search": "shadow-zoo-bayesian-search-v1",
                "cross-evaluate": "shadow-zoo-cross-evaluation-v1",
                "generalize": "shadow-zoo-generalization-v1"}
    config = {"schema_version": versions[workflow]}
    environment = {"python": "historical-interpreter", "package": "historical-dependency"}
    plan = {"config": config, "environment": environment,
            "source_contract" if workflow == "run" else "sources": sources}
    if workflow == "run":
        plan.update(snapshots=[], external_sources=[], episodes=[
            {"id": role + "-0", "split": role, "leaves": [truth_ref]}
            for role in ("fit", "calibration", "evaluation")])
        pref = save("prepare", "plan.lock.json", plan, anchored=False)
        artifacts.publish_json(root / "plan.anchor.json", pref)
        save("generate", "generate-seal.json", {"plan": pref, "receipts": [], "records": []})
        pred = save("predict", "predict-seal.json", {
            "plan": pref, "receipts": [], "records": []})
        cal = save("calibrate", "calibration-seal.json", {
            "prediction_seal": pred, "thresholds": [], "fit_selected": "fixture"})
        metric = root / "evaluation-metrics.json"
        artifacts.publish_json(metric, [{"fixture_only": True}])
        save("score", "report.json", {"plan": pref, "prediction_seal": pred,
             "calibration_seal": cal, "metrics": artifacts.reference(metric, root),
             "summaries": [], "independent_population_draws": False})
        roles = ("fit", "calibration", "evaluation")
    elif workflow == "bayes-search":
        config.update(development={"base": {}}, confirmation={"base": {}})
        pref = save("prepare", "search.lock.json", plan, anchored=False)
        save("prepared", "prepared.json", {"search_sha256": pref["sha256"], "plans": []})
        search = save("search", "search-0002.json", {
            "stage": "search", "search_sha256": pref["sha256"], "trials": []})
        selection = save("selection", "selection.json", {"search": search,
            "selected_candidate": 0, "baseline_candidate": 0,
            "confirmation_candidates": [0], "selection_uses_confirmation": False})
        save("confirm", "report.json", {"stage": "confirm", "search_sha256": pref["sha256"],
             "selection": selection, "trials": [], "confirmation": {}, "official_score": False})
        roles = ("development", "confirmation")
    elif workflow == "cross-evaluate":
        config["tasks"] = [{"id": "fixture", "config": {
            "development": {"base": {}}, "confirmation": {"base": {}}}}]
        pref = save("prepare", "campaign.lock.json", plan, anchored=False)
        save("prepared", "prepared.json", {"campaign_sha256": pref["sha256"], "tasks": []})
        selection = save("search", "selections.json", {
            "campaign_sha256": pref["sha256"], "tasks": []})
        pred = save("predict", "confirmation-predictions.json", {
            "selections": selection, "tasks": []})
        save("score", "report.json", {"stage": "score", "campaign_sha256": pref["sha256"],
             "confirmation_predictions": pred, "rows": [], "official_score": False})
        roles = ("development", "confirmation")
    else:
        plan.update(snapshots=[], external_sources=[], worlds=[
            {"id": role, "role": role, "leaves": {"truth": truth_ref}}
            for role in ("fit", "selection", "calibration", "confirmation")])
        pref = save("prepare", "plan.lock.json", plan)
        for stage in ("generator_fit", "sample", "features", "attack_fit", "predict"):
            save(stage, stage + "-seal.json", {"plan": pref, "records": []})
        cal = save("calibrate", "calibrate-seal.json", {
            "inputs": [refs["predict"]], "confirmation_truth_used": False})
        save("score", "report.json", {"inputs": [refs[s] for s in
             ("sample", "attack_fit", "predict", "calibrate")], "metrics": [],
             "official_score": False, "performance_superiority_established": False})
        save("opening", "confirmation-opening.json", {"prediction": refs["predict"],
             "calibration": cal, "first_opened_at_utc": "2026-01-02T03:04:05Z"})
        roles = ("fit", "selection", "calibration", "confirmation")
    context = ImportContext(artifacts.fingerprint(sources), artifacts.fingerprint(config),
                            artifacts.fingerprint(environment), roles)
    return refs, bodies, context


@pytest.mark.parametrize("workflow,stop", [(w, s) for w, stages in STAGES.items() for s in stages])
def test_every_native_stop_preserves_bytes_and_historical_scope(tmp_path, workflow, stop):
    root = tmp_path / "legacy"
    refs, _, context = legacy_fixture(root, workflow)
    selected = {k: refs[k] for k in STAGES[workflow][:STAGES[workflow].index(stop) + 1]}
    before = snapshot(root)
    requested = "score" if workflow == "generalize" else STAGES[workflow][-1]
    imported = IMPORTERS[workflow](root, expected_seals=selected, context=context,
                                   requested_until=requested)
    value = imported.as_dict()
    assert value["scope"] == "historical/imported"
    assert value["attained_stage"] == ("score" if stop == "opening" else stop)
    assert value["plan_ref"] == refs["prepare"]
    assert value["stage_refs"] == selected
    assert value["native_declared_roles"] == sorted(context.roles)
    assert value["claim_completed"] is False
    assert value["hypothesis_preregistration_established"] is False
    assert value["human_first_view_established"] is False
    assert value["independent_population_established"] is False
    assert "SECRET" not in str(value)
    if "predict" not in selected:
        assert value["prediction_state"] == "pending_or_not_verified"
    if stop == "opening":
        assert value["confirmation_state"] == "runner_opening_recorded"
        assert value["runner_opening_at_utc"] == "2026-01-02T03:04:05Z"
    elif "report.json" in {r["path"] for r in selected.values()}:
        assert value["confirmation_state"] == "historical_report_opening_unestablished"
        assert value["runner_opening_at_utc"] is None
    else:
        assert value["confirmation_state"] == "confirmation_pending_or_not_verified"
    value["stage_refs"].clear()
    assert imported.as_dict()["stage_refs"] == selected
    assert imported.sha256 == hashlib.sha256(imported.raw_bytes).hexdigest()
    assert snapshot(root) == before


@pytest.mark.parametrize("workflow", list(IMPORTERS))
@pytest.mark.parametrize("field", ["source_sha256", "config_sha256", "dependency_sha256", "roles"])
def test_external_context_and_role_mismatch_rejected(tmp_path, workflow, field):
    root = tmp_path / "legacy"
    refs, _, context = legacy_fixture(root, workflow)
    values = {name: getattr(context, name) for name in
              ("source_sha256", "config_sha256", "dependency_sha256", "roles")}
    values[field] = ("wrong_role",) if field == "roles" else "f" * 64
    before = snapshot(root)
    with pytest.raises(WorkflowReceiptError, match="legacy_roles_differ|legacy_context_differs"):
        IMPORTERS[workflow](root, expected_seals={"prepare": refs["prepare"]},
                            context=ImportContext(**values))
    assert snapshot(root) == before


@pytest.mark.parametrize("workflow", list(IMPORTERS))
def test_local_anchors_cannot_replace_external_expectation(tmp_path, workflow):
    root = tmp_path / "legacy"
    refs, plan, context = legacy_fixture(root, workflow)
    path = root / refs["prepare"]["path"]
    changed = copy.deepcopy(plan["prepare"])
    changed["environment"]["secret"] = "SECRET altered"
    path.write_bytes(artifacts.json_bytes(changed))
    # Even every local root anchor can be recomputed; external ref stays authoritative.
    for anchor in root.glob("*anchor.json"):
        if anchor.name in {"plan.anchor.json", "plan.lock.json.anchor.json"}:
            anchor.write_bytes(artifacts.json_bytes(artifacts.reference(path, root)))
    before = snapshot(root)
    with pytest.raises(ValueError) as error:
        IMPORTERS[workflow](root, expected_seals={"prepare": refs["prepare"]}, context=context)
    assert "SECRET" not in str(error.value)
    assert snapshot(root) == before


@pytest.mark.parametrize("workflow", list(IMPORTERS))
def test_modified_stage_and_bad_role_lineage_fail_without_writes(tmp_path, workflow):
    root = tmp_path / "legacy"
    refs, bodies, context = legacy_fixture(root, workflow)
    stage = "selection" if workflow == "bayes-search" else "predict"
    reference = refs[stage]
    path = root / reference["path"]
    path.write_bytes(path.read_bytes() + b" ")
    before = snapshot(root)
    with pytest.raises(ValueError):
        IMPORTERS[workflow](root, expected_seals={"prepare": refs["prepare"], stage: reference},
                            context=context)
    assert snapshot(root) == before
    body = copy.deepcopy(bodies[stage])
    if workflow == "bayes-search":
        body["selection_uses_confirmation"] = True
    elif workflow == "cross-evaluate":
        body["selections"] = {**refs["search"], "sha256": "f" * 64}
    else:
        body["plan"] = {**refs["prepare"], "sha256": "f" * 64}
    path.write_bytes(artifacts.json_bytes(body))
    changed = artifacts.reference(path, root)
    chosen = {"prepare": refs["prepare"], stage: changed}
    if workflow == "cross-evaluate":
        chosen["search"] = refs["search"]
    before = snapshot(root)
    with pytest.raises(ValueError):
        IMPORTERS[workflow](root, expected_seals=chosen, context=context)
    assert snapshot(root) == before


@pytest.mark.parametrize("workflow", list(IMPORTERS))
def test_existing_later_files_do_not_invent_reached_stage(tmp_path, workflow):
    root = tmp_path / "legacy"
    refs, _, context = legacy_fixture(root, workflow)
    requested = "score" if workflow == "generalize" else STAGES[workflow][-1]
    result = IMPORTERS[workflow](root, expected_seals={"prepare": refs["prepare"]},
                                context=context, requested_until=requested).as_dict()
    assert result["verified_stages"] == ["prepare"]
    assert result["attained_stage"] == "prepare"
    assert result["runner_opening_at_utc"] is None
    assert result["claim_completed"] is False


@pytest.mark.parametrize("workflow", list(IMPORTERS))
def test_outer_event_uses_shared_writer_and_does_not_advance_hypothesis_state(tmp_path, workflow):
    root = tmp_path / "legacy"
    refs, _, context = legacy_fixture(root, workflow)
    imported = IMPORTERS[workflow](root, expected_seals={"prepare": refs["prepare"]},
                                   context=context)
    before = snapshot(root)
    envelope = import_event(imported, event_id="legacy_import", actor=None,
                            recorded_at_utc="2026-10-19T00:00:00Z", previous_hash=None)
    ledger = workflow_ledger(tmp_path / "ledger", receipt_root=tmp_path / "receipts",
                             validators={EVENT_TYPE: import_validator(imported)})
    receipt = ledger.append_event(envelope, expected_head=None)
    assert ledger.append_event(envelope, expected_head=None) == receipt
    state = replay_events(ledger.read_committed(), receipt_root=tmp_path / "receipts").as_dict()
    assert state["hypotheses"] == {}
    assert state["head"] == event_digest(envelope)
    assert state["event_count"] == 1
    forged = copy.deepcopy(envelope)
    forged["event_id"] = "forged"
    forged["previous_hash"] = receipt.head
    forged["payload"]["claim_completed"] = True
    with pytest.raises(WorkflowReceiptError, match="import_payload_differs"):
        ledger.append_event(forged, expected_head=receipt.head)
    assert len(ledger.read_committed()) == 1
    assert snapshot(root) == before


@pytest.mark.parametrize("change", ["source", "config", "both"])
def test_changed_context_requires_new_disjoint_nonexistent_output(tmp_path, change):
    root = tmp_path / "legacy"
    refs, _, context = legacy_fixture(root, "run")
    imported = import_run(root, expected_seals={"prepare": refs["prepare"]}, context=context)
    source = "b" * 64 if change in {"source", "both"} else context.source_sha256
    config = "c" * 64 if change in {"config", "both"} else context.config_sha256
    before = snapshot(root)
    for unsafe in (root, root / "child", tmp_path):
        with pytest.raises(WorkflowReceiptError, match="new_output_required"):
            assign_new_output(imported, unsafe, source_sha256=source, config_sha256=config)
    linked = tmp_path / "linked"
    linked.symlink_to(root, target_is_directory=True)
    with pytest.raises(WorkflowReceiptError, match="unsafe_output"):
        assign_new_output(imported, linked / "child", source_sha256=source, config_sha256=config)
    new = tmp_path / "new-output"
    result = assign_new_output(imported, new, source_sha256=source, config_sha256=config)
    assert result["previous_plan_ref"] == refs["prepare"]
    assert result["previous_import_sha256"] == imported.sha256
    assert result["source_sha256"] == source
    assert result["config_sha256"] == config
    assert result["resume_authorized"] is False
    assert result["output_created"] is False
    assert not new.exists()
    assert snapshot(root) == before


@pytest.mark.parametrize("kind", ["missing_plan", "wrong_stage_path", "unknown_workflow",
                                  "unknown_stage", "malformed_search_ref"])
def test_invalid_external_contract_rejected(tmp_path, kind):
    root = tmp_path / "legacy"
    refs, _, context = legacy_fixture(root, "bayes-search")
    chosen = {"prepare": refs["prepare"]}
    workflow = "bayes-search"
    if kind == "missing_plan":
        chosen.clear()
    elif kind == "wrong_stage_path":
        chosen["prepare"] = refs["selection"]
    elif kind == "unknown_workflow":
        workflow = "unknown"
    elif kind == "unknown_stage":
        chosen["invented"] = refs["selection"]
    else:
        chosen["search"] = []
    before = snapshot(root)
    with pytest.raises(WorkflowReceiptError):
        import_workflow(root, workflow=workflow, expected_seals=chosen, context=context)
    assert snapshot(root) == before


@pytest.mark.parametrize("value", ["unknown", "2026-99-99T00:00:00Z",
                                  "2026-01-01T00:00:00+09:00", None])
def test_opening_timestamp_is_preserved_only_when_explicit_utc(tmp_path, value):
    root = tmp_path / "legacy"
    refs, bodies, context = legacy_fixture(root, "generalize")
    opening = copy.deepcopy(bodies["opening"])
    opening["first_opened_at_utc"] = value
    path = root / refs["opening"]["path"]
    path.write_bytes(artifacts.json_bytes(opening))
    chosen = {name: refs[name] for name in ("prepare", "predict", "calibrate")}
    chosen["opening"] = artifacts.reference(path, root)
    before = snapshot(root)
    with pytest.raises(WorkflowReceiptError, match="opening_timestamp_invalid"):
        import_generalization(root, expected_seals=chosen, context=context)
    assert snapshot(root) == before


def nested_legacy_fixture(root, workflow):
    """Actual outer/task/cell relative-reference namespaces from old producers."""
    refs, bodies, context = legacy_fixture(root, workflow)
    task = root / "tasks/fixture" if workflow == "cross-evaluate" else root
    cell = task / "confirmation" / ("cells" if workflow == "cross-evaluate" else "") / ("b" * 64)
    cell.parent.mkdir(parents=True, exist_ok=True)
    child_refs, _, _ = legacy_fixture(cell, "run")

    def replace(stage, body):
        path = root / refs[stage]["path"]
        path.write_bytes(artifacts.json_bytes(body))
        refs[stage] = artifacts.reference(path, root)
        return refs[stage]

    if workflow == "bayes-search":
        replace("prepared", {"search_sha256": refs["prepare"]["sha256"], "plans": [
            artifacts.reference(cell / "plan.lock.json", root)]})
        observations = [{"candidate": 0,
                         "reports": [artifacts.reference(cell / "report.json", root)],
                         "mean": 0.5, "scores": [0.5]}]
        search = replace("search", {"stage": "search", "search_sha256": refs["prepare"]["sha256"],
                                    "trials": observations})
        selection = replace("selection", {**bodies["selection"], "search": search})
        replace("confirm", {**bodies["confirm"], "selection": selection, "trials": observations,
                            "confirmation": {"0": {"reports": observations[0]["reports"]}}})
    else:
        artifacts.publish_json(task / "selection.json", {"baseline_candidate": 0,
            "selected_candidate": 0, "confirmation_candidates": [0],
            "selection_uses_confirmation": False, "mode": "fixed"})
        replace("prepared", {"campaign_sha256": refs["prepare"]["sha256"], "tasks": [
            {"id": "fixture", "artifact_root": "tasks/fixture", "alignment": {}}]})
        selection = replace("search", {"campaign_sha256": refs["prepare"]["sha256"],
            "tasks": [{"id": "fixture", "selection": artifacts.reference(task / "selection.json",
                                                                            task)}]})
        predict = replace("predict", {"selections": selection, "tasks": [{"id": "fixture",
            "predictions": [artifacts.reference(cell / "predict-seal.json", task)],
            "release_hashes": {}}]})
        reports = [artifacts.reference(cell / "report.json", task)]
        replace("score", {**bodies["score"], "confirmation_predictions": predict,
            "rows": [{"id": "fixture", "baseline": {"reports": reports},
                      "selected": {"reports": reports}}]})
    return refs, context, cell, child_refs


@pytest.mark.parametrize("workflow", ["bayes-search", "cross-evaluate"])
@pytest.mark.parametrize("tamper", [False, True])
def test_nested_namespaces_verify_without_fallback(tmp_path, workflow, tamper):
    root = tmp_path / "legacy"
    refs, context, cell, _ = nested_legacy_fixture(root, workflow)
    if tamper:
        path = cell / "worlds/confirmation/truth.json"
        path.write_bytes(b"altered SECRET truth\n")
    before = snapshot(root)
    if tamper:
        with pytest.raises(ValueError) as error:
            IMPORTERS[workflow](root, expected_seals=refs, context=context)
        assert "SECRET" not in str(error.value)
    else:
        result = IMPORTERS[workflow](root, expected_seals=refs, context=context).as_dict()
        assert result["scope"] == "historical/imported"
        assert result["claim_completed"] is False
        closure = {row["path"] for row in result["reference_closure"]}
        assert (cell / "plan.lock.json").relative_to(root).as_posix() in closure
        assert (cell / "worlds/confirmation/truth.json").relative_to(root).as_posix() in closure
        assert result["reference_closure_namespace"] == "legacy_root"
        assert result["original_stage_bytes_rewritten"] is False
    assert snapshot(root) == before


@pytest.mark.parametrize("workflow", list(IMPORTERS))
def test_malformed_native_report_cannot_be_imported_as_completed_execution(tmp_path, workflow):
    root = tmp_path / "legacy"
    refs, bodies, context = legacy_fixture(root, workflow)
    stage = "confirm" if workflow == "bayes-search" else "score"
    body = copy.deepcopy(bodies[stage])
    field = {"run": "prediction_seal", "bayes-search": "selection",
             "cross-evaluate": "confirmation_predictions", "generalize": "inputs"}[workflow]
    body.pop(field)
    path = root / refs[stage]["path"]
    path.write_bytes(artifacts.json_bytes(body))
    chosen = {"prepare": refs["prepare"], stage: artifacts.reference(path, root)}
    before = snapshot(root)
    with pytest.raises(ValueError):
        IMPORTERS[workflow](root, expected_seals=chosen, context=context)
    assert snapshot(root) == before


def test_multiple_imports_replay_in_one_shared_ledger_without_replacing_old_validator(tmp_path):
    imports = []
    for index in range(2):
        root = tmp_path / f"legacy-{index}"
        refs, _, context = legacy_fixture(root, "run")
        imports.append(import_run(root, expected_seals={"prepare": refs["prepare"]},
                                  context=context))
    registry = {EVENT_TYPE: import_validator(*imports)}
    ledger = workflow_ledger(tmp_path / "ledger", receipt_root=tmp_path / "receipts",
                             validators=registry)
    head = None
    for index, imported in enumerate(imports):
        envelope = import_event(imported, event_id=f"import-{index}", actor=None,
                                recorded_at_utc="2026-10-19T00:00:00Z", previous_hash=head)
        head = ledger.append_event(envelope, expected_head=head).head
    reopened = workflow_ledger(tmp_path / "ledger", receipt_root=tmp_path / "receipts",
                               validators={EVENT_TYPE: import_validator(*imports)})
    state = replay_events(reopened.read_committed(), receipt_root=tmp_path / "receipts").as_dict()
    assert state["event_count"] == 2
    assert state["head"] == head
    assert state["hypotheses"] == {}


@pytest.mark.parametrize("name", ["search-0002.json", "search-10000.json"])
def test_search_filename_preserves_native_minimum_width_without_numeric_ceiling(tmp_path, name):
    root = tmp_path / "legacy"
    refs, bodies, context = legacy_fixture(root, "bayes-search")
    path = root / name
    if not path.exists():
        artifacts.publish_json(path, bodies["search"])
    expected = {"prepare": refs["prepare"], "search": artifacts.reference(path, root)}
    before = snapshot(root)
    result = import_bayes_search(root, expected_seals=expected, context=context,
                                 requested_until="search").as_dict()
    assert result["attained_stage"] == "search"
    assert result["stage_refs"]["search"]["path"] == name
    assert result["claim_completed"] is False
    assert snapshot(root) == before


def test_internal_artifact_stage_is_not_a_native_requested_until(tmp_path):
    root = tmp_path / "legacy"
    refs, _, context = legacy_fixture(root, "bayes-search")
    before = snapshot(root)
    with pytest.raises(WorkflowReceiptError, match="unsupported_stage"):
        import_bayes_search(root, expected_seals={"prepare": refs["prepare"]},
                            context=context, requested_until="prepared")
    assert snapshot(root) == before
