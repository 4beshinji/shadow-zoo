"""Synthetic metadata fixtures only; no generator, attack, score or truth payload."""

from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path

import pytest

from shadow_zoo import hypothesis_workflow as workflow

PHASES = (
    "hypothesis_registered",
    "patch_proposed",
    "source_review_pending",
    "reviewed",
    "development_ready",
    "development_run",
    "analysis_recorded",
    "selection_sealed",
    "confirmation_predicted",
    "confirmation_opened",
    "claim_recorded",
)
KINDS = {
    "reviewed": "source_review",
    "development_run": "development_execution",
    "analysis_recorded": "development_analysis",
    "selection_sealed": "selection",
    "confirmation_predicted": "confirmation_prediction",
    "confirmation_opened": "disclosure",
    "claim_recorded": "claim",
    "implementation_failure": "implementation_failure",
    "resource_resumed": "resource_ready",
    "withdrawn": "hypothesis_decision",
}
PARENTS = {
    "reviewed": ("patch_proposed", "source_review_pending"),
    "development_run": ("reviewed", "development_ready"),
    "analysis_recorded": ("development_run",),
    "selection_sealed": ("analysis_recorded",),
    "confirmation_predicted": ("selection_sealed",),
    "confirmation_opened": ("selection_sealed", "confirmation_predicted"),
    "claim_recorded": ("selection_sealed", "confirmation_predicted", "confirmation_opened"),
    "resource_resumed": (),
    "withdrawn": (),
}
CONTEXT_KEYS = ("input_sha256", "source_sha256", "config_sha256", "dependency_sha256")


def raw(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, allow_nan=False) + "\n").encode()


def digest(value):
    return hashlib.sha256(value).hexdigest()


def reference(path, content):
    return {"path": path, "sha256": digest(content), "bytes": len(content)}


def spec(identity="h0", parents=()):
    return {
        "schema_version": "shadow-zoo-hypothesis-workflow-v1",
        "hypothesis_id": identity,
        "parent_hypothesis_ids": list(parents),
        "game": {"id": "synthetic_metadata_game", "definition": "No data or method is executed"},
        "estimand": {
            "id": "declared_difference",
            "definition": "Scoped hypothesis, not observed score",
        },
        "baseline": {"id": "unexecuted_control", "reference_sha256": "b" * 64},
        "visible_inputs": [{"role": "release/background/query", "contract_sha256": "c" * 64}],
        "roles": {
            name: {"definition": name + "-metadata-only", "contract_sha256": "d" * 64}
            for name in ("fit", "selection", "calibration", "confirmation")
        },
        "falsifier": "A declared effect fails under the explicitly reviewed comparison",
    }


class Fixture:
    def __init__(self, root: Path, identity="h0"):
        self.root, self.identity = root, identity
        self.state = workflow.WorkflowState()
        self.counter = 0
        self.events = []

    def make(self, phase, *, bindings=None, identity=None, reason=None, next_condition=None):
        identity = identity or self.identity
        entry = self.state.as_dict()["hypotheses"].get(identity)
        context = dict.fromkeys(CONTEXT_KEYS, "a" * 64) if entry is None else entry["bindings"]
        context = copy.deepcopy(context if bindings is None else bindings)
        self.counter += 1
        event_id = f"event{self.counter}"
        refs, contents = [], {}
        if phase in KINDS:
            artifact = ("Synthetic evidence for " + event_id).encode()
            artifact_ref = reference(f"evidence/{event_id}.txt", artifact)
            parent_names = (
                (entry["phase"],) if phase == "implementation_failure" else PARENTS[phase]
            )
            parents = {"transition_parent": entry["last_event_sha256"]}
            parents.update(
                {
                    name: entry["phase_events"][name]
                    for name in parent_names
                    if name in entry["phase_events"]
                }
            )
            if phase == "resource_resumed":
                parents["resource_deferred"] = entry["resource_wait"]["deferred_event_sha256"]
            body = {
                "schema_version": "shadow-zoo-hypothesis-receipt-v1",
                "kind": KINDS[phase],
                "hypothesis_id": identity,
                "spec_sha256": entry["spec_sha256"],
                "bindings": context,
                "revision_sha256": entry["revision_sha256"],
                "parents": parents,
                "evidence_ref": artifact_ref,
                "scope": (
                    "Synthetic interface evidence; no real research assertion "
                    "or identity verification"
                ),
                "outcome": "inconclusive" if phase == "claim_recorded" else None,
            }
            content = raw(body)
            receipt_ref = reference(f"receipts/{event_id}.json", content)
            refs = [receipt_ref]
            contents = {receipt_ref["path"]: content, artifact_ref["path"]: artifact}
        value = {
            "schema_version": "shadow-zoo-ledger-event-v1",
            "event_id": event_id,
            "event_type": "hypothesis_transition",
            "actor": "synthetic_fixture_owner",
            "origin": "self_report",
            "previous_hash": self.state.head,
            "recorded_at_utc": "2026-10-19T00:00:00Z",
            "payload": {
                "schema_version": "shadow-zoo-hypothesis-workflow-v1",
                "hypothesis_id": identity,
                "transition": phase,
                "bindings": context,
                "spec": spec(identity) if phase == "hypothesis_registered" else None,
                "receipt_refs": refs,
                "reason": reason,
                "next_condition": next_condition,
            },
        }
        return value, contents

    def save_contents(self, contents):
        for name, content in contents.items():
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)

    def apply(self, value, contents):
        event = workflow.TransitionEvent(value, receipt_contents=contents)
        self.save_contents(contents)
        self.state = workflow.reduce_event(self.state, event)
        self.events.append(value)
        return event

    def step(self, phase, **kwargs):
        return self.apply(*self.make(phase, **kwargs))

    def through(self, target):
        for phase in PHASES:
            self.step(phase)
            if phase == target:
                break
        return self


def test_normal_truth_free_idea_to_claim(tmp_path):
    f = Fixture(tmp_path).through("claim_recorded")
    entry = f.state.as_dict()["hypotheses"]["h0"]
    assert f.state.event_count == 11
    assert entry["phase"] == "claim_recorded"
    assert entry["implementation_status"] == "runnable"
    assert entry["evidence_status"] == "confirmation_observed"
    assert entry["scientific_judgment"] == "inconclusive"
    assert entry["claim"]["outcome"] == "inconclusive"
    assert len(entry["history"]) == 11
    assert (
        workflow.replay_events(tuple(f.events), receipt_root=tmp_path).as_dict()
        == f.state.as_dict()
    )
    assert all("truth" not in e["payload"] for e in f.events)


@pytest.mark.parametrize("origin", PHASES, ids=PHASES)
@pytest.mark.parametrize("destination", PHASES, ids=PHASES)
def test_complete_normal_transition_matrix(tmp_path, origin, destination):
    f = Fixture(tmp_path).through(origin)
    before = f.state.as_dict()
    legal = (PHASES.index(origin) < 10 and destination == PHASES[PHASES.index(origin) + 1]) or (
        destination == "patch_proposed" and origin not in ("confirmation_opened", "claim_recorded")
    )
    value, contents = f.make(destination)
    event = workflow.TransitionEvent(value, receipt_contents=contents)
    if legal:
        after = workflow.reduce_event(f.state, event)
        assert after.as_dict()["hypotheses"]["h0"]["phase"] == destination
        assert after.event_count == f.state.event_count + 1
    else:
        with pytest.raises(workflow.HypothesisWorkflowError):
            workflow.reduce_event(f.state, event)
    assert f.state.as_dict() == before


@pytest.mark.parametrize("key", CONTEXT_KEYS, ids=CONTEXT_KEYS)
def test_each_context_change_requires_new_review(tmp_path, key):
    f = Fixture(tmp_path).through("reviewed")
    old_review_value = copy.deepcopy(f.events[-1])
    old_contents = {
        r["path"]: (tmp_path / r["path"]).read_bytes()
        for r in old_review_value["payload"]["receipt_refs"]
    }
    old_body = json.loads(next(iter(old_contents.values())))
    evidence = old_body["evidence_ref"]
    old_contents[evidence["path"]] = (tmp_path / evidence["path"]).read_bytes()
    context = copy.deepcopy(f.state.as_dict()["hypotheses"]["h0"]["bindings"])
    context[key] = "e" * 64
    value, contents = f.make("development_ready", bindings=context)
    with pytest.raises(
        workflow.HypothesisWorkflowError, match="context_change_requires_patch_review"
    ):
        workflow.reduce_event(f.state, workflow.TransitionEvent(value, receipt_contents=contents))
    f.step("patch_proposed", bindings=context)
    f.step("source_review_pending")
    new_review, _ = f.make("reviewed")
    new_review["payload"]["receipt_refs"] = old_review_value["payload"]["receipt_refs"]
    with pytest.raises(workflow.HypothesisWorkflowError, match="receipt_context_differs"):
        workflow.reduce_event(
            f.state, workflow.TransitionEvent(new_review, receipt_contents=old_contents)
        )
    f.step("reviewed")
    f.step("development_ready")
    assert f.state.as_dict()["hypotheses"]["h0"]["bindings"][key] == "e" * 64


def test_same_context_new_patch_still_requires_fresh_revision_receipt(tmp_path):
    f = Fixture(tmp_path).through("reviewed")
    old = f.events[-1]
    r = old["payload"]["receipt_refs"][0]
    body = json.loads((tmp_path / r["path"]).read_bytes())
    evidence = body["evidence_ref"]
    contents = {
        r["path"]: (tmp_path / r["path"]).read_bytes(),
        evidence["path"]: (tmp_path / evidence["path"]).read_bytes(),
    }
    f.step("patch_proposed")
    f.step("source_review_pending")
    new, _ = f.make("reviewed")
    new["payload"]["receipt_refs"] = [r]
    with pytest.raises(workflow.HypothesisWorkflowError, match="receipt_context_differs"):
        workflow.reduce_event(f.state, workflow.TransitionEvent(new, receipt_contents=contents))


def test_idempotent_pure_replay_precedes_stale_parent_and_phase(tmp_path):
    f = Fixture(tmp_path)
    first = f.step("hypothesis_registered")
    f.step("patch_proposed")
    before = f.state.as_dict()
    assert workflow.reduce_event(f.state, first) is f.state
    assert f.state.as_dict() == before
    value = first.as_dict()
    value["actor"] = "another_declared_actor"
    with pytest.raises(workflow.HypothesisWorkflowError, match="event_id_bytes_conflict"):
        workflow.reduce_event(f.state, workflow.TransitionEvent(value))


def test_corrupted_global_parent_never_changes_projection(tmp_path):
    f = Fixture(tmp_path).through("patch_proposed")
    value, contents = f.make("source_review_pending")
    value["previous_hash"] = "f" * 64
    before = f.state.as_dict()
    with pytest.raises(workflow.HypothesisWorkflowError, match="global_parent_differs"):
        workflow.reduce_event(f.state, workflow.TransitionEvent(value, receipt_contents=contents))
    assert f.state.as_dict() == before


def test_new_hypothesis_does_not_wait_for_existing_failure_or_score(tmp_path):
    f = Fixture(tmp_path).through("reviewed")
    f.step(
        "resource_deferred",
        reason="dependency not yet available",
        next_condition="supply actual dependency bytes",
    )
    old = copy.deepcopy(f.state.as_dict()["hypotheses"]["h0"])
    for index in range(40):
        value, contents = f.make("hypothesis_registered", identity=f"independent{index}")
        f.apply(value, contents)
    assert len(f.state.as_dict()["hypotheses"]) == 41
    assert f.state.as_dict()["hypotheses"]["h0"] == old
    assert (
        old["scientific_judgment"] == "active"
        and old["evidence_status"] == "unevaluated_current_revision"
    )


def test_resource_deferral_and_resume_do_not_invent_scientific_non_support(tmp_path):
    f = Fixture(tmp_path).through("development_ready")
    f.step(
        "resource_deferred",
        reason="synthetic queue wait",
        next_condition="an explicit resource slot is available",
    )
    deferred = f.state.as_dict()["hypotheses"]["h0"]
    assert deferred["phase"] == "development_ready" and deferred["scientific_judgment"] == "active"
    value, contents = f.make("development_run")
    with pytest.raises(workflow.HypothesisWorkflowError, match="resources_not_resumed"):
        workflow.reduce_event(f.state, workflow.TransitionEvent(value, receipt_contents=contents))
    f.step("resource_resumed")
    f.step("development_run")
    assert f.state.as_dict()["hypotheses"]["h0"]["scientific_judgment"] == "active"


def test_implementation_failure_requires_trace_and_fresh_patch_review(tmp_path):
    f = Fixture(tmp_path).through("development_ready")
    f.step(
        "implementation_failure",
        reason="synthetic exception trace",
        next_condition="repair source then obtain fresh review",
    )
    failed = f.state.as_dict()["hypotheses"]["h0"]
    assert failed["implementation_status"] == "implementation_failure"
    assert failed["scientific_judgment"] == "active"
    with pytest.raises(workflow.HypothesisWorkflowError):
        f.step("development_run")
    f.step("patch_proposed")
    f.step("source_review_pending")
    f.step("reviewed")
    f.step("development_ready")
    f.step("development_run")
    assert len(f.state.as_dict()["hypotheses"]["h0"]["history"]) == 11


def test_recorded_low_analysis_cannot_be_relabelled_implementation_failure(tmp_path):
    f = Fixture(tmp_path).through("analysis_recorded")
    before = f.state.as_dict()
    value, contents = f.make(
        "implementation_failure",
        reason="a low score is not a trace",
        next_condition="different condition",
    )
    with pytest.raises(workflow.HypothesisWorkflowError, match="failure_requires_execution_stage"):
        workflow.reduce_event(f.state, workflow.TransitionEvent(value, receipt_contents=contents))
    assert f.state.as_dict() == before


def test_disclosed_revision_needs_new_hypothesis_id_and_keeps_parent(tmp_path):
    f = Fixture(tmp_path).through("claim_recorded")
    before = copy.deepcopy(f.state.as_dict()["hypotheses"]["h0"])
    value, contents = f.make("patch_proposed")
    with pytest.raises(workflow.HypothesisWorkflowError, match="new_hypothesis_id_required"):
        workflow.reduce_event(f.state, workflow.TransitionEvent(value, receipt_contents=contents))
    value, contents = f.make("hypothesis_registered", identity="child")
    value["payload"]["spec"] = spec("child", ("h0",))
    f.apply(value, contents)
    assert f.state.as_dict()["hypotheses"]["child"]["spec"]["parent_hypothesis_ids"] == ["h0"]
    assert f.state.as_dict()["hypotheses"]["h0"] == before


@pytest.mark.parametrize(
    "field",
    [
        "game",
        "estimand",
        "baseline",
        "visible_inputs",
        "roles",
        "falsifier",
        "parent_hypothesis_ids",
    ],
    ids=lambda x: x,
)
def test_spec_requires_original_contract_fields(field):
    value = spec()
    del value[field]
    with pytest.raises(workflow.HypothesisWorkflowError, match="fields_differ"):
        workflow.HypothesisSpec(value)


@pytest.mark.parametrize(
    "role", ["fit", "selection", "calibration", "confirmation"], ids=lambda x: x
)
def test_spec_requires_all_four_roles(role):
    value = spec()
    del value["roles"][role]
    with pytest.raises(workflow.HypothesisWorkflowError, match="fields_differ"):
        workflow.HypothesisSpec(value)


def test_constructor_captures_one_snapshot_before_semantic_validation(monkeypatch):
    value = spec()
    original = workflow._spec

    def mutate(snapshot):
        value["falsifier"] = None
        original(snapshot)

    monkeypatch.setattr(workflow, "_spec", mutate)
    wrapper = workflow.HypothesisSpec(value)
    assert (
        wrapper.as_dict()["falsifier"]
        == "A declared effect fails under the explicitly reviewed comparison"
    )
    copied = wrapper.as_dict()
    copied["roles"]["fit"]["definition"] = "mutated"
    assert wrapper.as_dict()["roles"]["fit"]["definition"] == "fit-metadata-only"


def test_actual_receipt_and_evidence_bytes_are_verified(tmp_path):
    f = Fixture(tmp_path).through("source_review_pending")
    value, contents = f.make("reviewed")
    f.save_contents(contents)
    assert workflow.load_transition(value, receipt_root=tmp_path).as_dict() == value
    r = value["payload"]["receipt_refs"][0]
    receipt_path = tmp_path / r["path"]
    receipt_path.write_bytes(receipt_path.read_bytes() + b" ")
    with pytest.raises(workflow.HypothesisWorkflowError, match="receipt_bytes_differ"):
        workflow.load_transition(value, receipt_root=tmp_path)
    f.save_contents(contents)
    body = json.loads(contents[r["path"]])
    (tmp_path / body["evidence_ref"]["path"]).write_bytes(b"tampered")
    with pytest.raises(workflow.HypothesisWorkflowError, match="receipt_bytes_differ"):
        workflow.load_transition(value, receipt_root=tmp_path)


@pytest.mark.parametrize(
    "purpose", ["kind", "spec_sha256", "revision_sha256", "parents"], ids=lambda x: x
)
def test_receipt_content_scope_must_match_transition(tmp_path, purpose):
    f = Fixture(tmp_path).through("source_review_pending")
    value, contents = f.make("reviewed")
    r = value["payload"]["receipt_refs"][0]
    body = json.loads(contents[r["path"]])
    body[purpose] = (
        {"wrong_parent": "f" * 64}
        if purpose == "parents"
        else ("selection" if purpose == "kind" else "f" * 64)
    )
    content = raw(body)
    contents[r["path"]] = content
    value["payload"]["receipt_refs"] = [reference(r["path"], content)]
    before = f.state.as_dict()
    with pytest.raises(workflow.HypothesisWorkflowError):
        workflow.reduce_event(f.state, workflow.TransitionEvent(value, receipt_contents=contents))
    assert f.state.as_dict() == before


@pytest.mark.parametrize(
    "replacement,code",
    [
        (None, "invalid_text"),
        (False, "invalid_text"),
        (float("nan"), "nonfinite_json"),
        (float("inf"), "nonfinite_json"),
        (complex(1, 2), "not_finite_native_json"),
    ],
    ids=["null", "bool", "nan", "infinity", "complex"],
)
def test_invalid_spec_values_have_finite_error_details(replacement, code):
    value = spec()
    value["falsifier"] = replacement
    with pytest.raises(workflow.HypothesisWorkflowError) as captured:
        workflow.HypothesisSpec(value)
    assert captured.value.code == code
    assert captured.value.details == {
        "status": "rejected",
        "code": code,
        "field": "snapshot"
        if code in ("nonfinite_json", "not_finite_native_json")
        else "spec.falsifier",
    }
    json.dumps(captured.value.details, allow_nan=False)


@pytest.mark.parametrize(
    "role", ["fit", "selection", "calibration", "confirmation"], ids=lambda x: x
)
def test_mutable_input_cannot_change_captured_role_contract(role):
    value = spec()
    captured = workflow.HypothesisSpec(value)
    value["roles"][role]["definition"] = "changed caller input"
    assert captured.as_dict()["roles"][role]["definition"] == role + "-metadata-only"


@pytest.mark.parametrize(
    "name",
    ["../escape", "/absolute", "back\\slash", "bad\x00path"],
    ids=["parent", "absolute", "backslash", "nul"],
)
def test_unsafe_receipt_references_are_rejected_before_lookup(tmp_path, name):
    f = Fixture(tmp_path).through("source_review_pending")
    value, _ = f.make("reviewed")
    value["payload"]["receipt_refs"] = [{"path": name, "sha256": "a" * 64, "bytes": 1}]
    with pytest.raises(workflow.HypothesisWorkflowError) as captured:
        workflow.TransitionEvent(value)
    assert captured.value.code in {"unsafe_reference", "invalid_text"}


def test_missing_and_symlink_receipt_files_reject_without_mutation(tmp_path):
    f = Fixture(tmp_path).through("source_review_pending")
    value, contents = f.make("reviewed")
    before = f.state.as_dict()
    with pytest.raises(workflow.HypothesisWorkflowError, match="missing_receipt_reference"):
        workflow.load_transition(value, receipt_root=tmp_path)
    f.save_contents(contents)
    r = value["payload"]["receipt_refs"][0]
    path = tmp_path / r["path"]
    original = path.read_bytes()
    target = tmp_path / "same_bytes.json"
    target.write_bytes(original)
    path.unlink()
    path.symlink_to(target)
    with pytest.raises(workflow.HypothesisWorkflowError, match="symlink_receipt_reference"):
        workflow.load_transition(value, receipt_root=tmp_path)
    assert f.state.as_dict() == before


def test_receipt_same_length_alteration_rejects_hash_not_size(tmp_path):
    f = Fixture(tmp_path).through("source_review_pending")
    value, contents = f.make("reviewed")
    f.save_contents(contents)
    body = json.loads(contents[value["payload"]["receipt_refs"][0]["path"]])
    evidence = body["evidence_ref"]
    content = contents[evidence["path"]]
    (tmp_path / evidence["path"]).write_bytes(b"X" + content[1:])
    with pytest.raises(workflow.HypothesisWorkflowError, match="receipt_hash_differs"):
        workflow.load_transition(value, receipt_root=tmp_path)


def test_pure_reducer_does_not_reopen_mutable_receipt_files(tmp_path, monkeypatch):
    f = Fixture(tmp_path).through("source_review_pending")
    value, contents = f.make("reviewed")
    event = workflow.TransitionEvent(value, receipt_contents=contents)

    def forbidden(*args, **kwargs):
        raise AssertionError("Pure reducer tried filesystem I/O")

    with monkeypatch.context() as context:
        context.setattr(Path, "read_bytes", forbidden)
        after = workflow.reduce_event(f.state, event)
    assert after.as_dict()["hypotheses"]["h0"]["phase"] == "reviewed"


def test_new_registration_parent_must_exist_and_id_cannot_be_redefined(tmp_path):
    f = Fixture(tmp_path).through("hypothesis_registered")
    before = f.state.as_dict()
    value, contents = f.make("hypothesis_registered", identity="child")
    value["payload"]["spec"] = spec("child", ("unregistered",))
    with pytest.raises(workflow.HypothesisWorkflowError, match="unknown_parent_hypothesis"):
        workflow.reduce_event(f.state, workflow.TransitionEvent(value, receipt_contents=contents))
    value, contents = f.make("hypothesis_registered")
    value["payload"]["spec"]["falsifier"] = "new scientific hypothesis under used ID"
    with pytest.raises(workflow.HypothesisWorkflowError, match="hypothesis_id_already_used"):
        workflow.reduce_event(f.state, workflow.TransitionEvent(value, receipt_contents=contents))
    assert f.state.as_dict() == before


def test_other_kind_global_event_advances_head_without_scientific_change(tmp_path):
    f = Fixture(tmp_path).through("hypothesis_registered")
    before = copy.deepcopy(f.state.as_dict()["hypotheses"])
    envelope = {
        "schema_version": "shadow-zoo-ledger-event-v1",
        "event_id": "foreign1",
        "event_type": "synthetic_other_domain",
        "actor": None,
        "origin": "unknown",
        "previous_hash": f.state.head,
        "recorded_at_utc": "2026-10-19T00:00:00Z",
        "payload": {},
    }
    f.state = workflow.reduce_event(f.state, workflow.TransitionEvent(envelope))
    assert f.state.event_count == 2
    assert f.state.as_dict()["hypotheses"] == before
    f.step("patch_proposed")
    assert f.state.event_count == 3


def test_actual_actor_authentication_is_not_claimed_for_declared_name(tmp_path):
    f = Fixture(tmp_path)
    value, contents = f.make("hypothesis_registered")
    value["actor"] = None
    with pytest.raises(workflow.HypothesisWorkflowError, match="invalid_text"):
        workflow.TransitionEvent(value, receipt_contents=contents)
    value["actor"] = "unverified_declared_name"
    event = workflow.TransitionEvent(value, receipt_contents=contents)
    assert event.as_dict()["actor"] == "unverified_declared_name"


def ledger_bytes(root):
    return {
        str(path.relative_to(root)): path.read_bytes() for path in root.rglob("*") if path.is_file()
    }


def commit_fixture(f, ledger, phase, **kwargs):
    value, contents = f.make(phase, **kwargs)
    f.save_contents(contents)
    receipt = workflow.append_transition(ledger, value, expected_head=f.state.head)
    f.state = workflow.replay_events(ledger.read_committed(), receipt_root=f.root)
    f.events.append(value)
    assert receipt.head == f.state.head
    return receipt, value


def test_actual_commonwriter_normal_trace_and_restart(tmp_path):
    from shadow_zoo.exposure_ledger import canonical_event_bytes, event_digest

    f = Fixture(tmp_path / "receipts")
    store_root = tmp_path / "ledger"
    ledger = workflow.workflow_ledger(store_root, receipt_root=f.root)
    receipts = []
    for phase in PHASES:
        receipt, value = commit_fixture(f, ledger, phase)
        receipts.append(receipt)
        assert receipt.sequence == len(receipts)
        assert receipt.event_ref.event_id == value["event_id"]
        assert receipt.event_ref.sha256 == event_digest(value)
        assert (
            store_root / "events" / (value["event_id"] + ".json")
        ).read_bytes() == canonical_event_bytes(value)
    before = ledger_bytes(store_root)
    restarted = workflow.workflow_ledger(store_root, receipt_root=f.root)
    snapshot = restarted.inspect()
    assert snapshot.head == receipts[-1].head and snapshot.pending_event_ids == ()
    assert len(snapshot.events) == 11
    assert (
        workflow.replay_events(restarted.read_committed(), receipt_root=f.root).as_dict()
        == f.state.as_dict()
    )
    replay = workflow.append_transition(restarted, f.events[0], expected_head=None)
    assert replay == receipts[0]
    assert restarted.inspect().head == receipts[-1].head
    assert ledger_bytes(store_root) == before


def test_actual_sharedwriter_interleaves_A05_and_other_hypothesis_without_second_chain(tmp_path):
    from shadow_zoo.exposure_ledger import exposure_validators

    f = Fixture(tmp_path / "receipts")
    store_root = tmp_path / "ledger"
    ledger = workflow.workflow_ledger(
        store_root, receipt_root=f.root, validators=exposure_validators({})
    )
    first, first_value = commit_fixture(f, ledger, "hypothesis_registered")
    h0 = copy.deepcopy(f.state.as_dict()["hypotheses"]["h0"])
    exposure = {
        "schema_version": "shadow-zoo-ledger-event-v1",
        "event_id": "declared_exposure",
        "event_type": "exposure",
        "actor": "synthetic_owner",
        "origin": "self_report",
        "previous_hash": f.state.head,
        "recorded_at_utc": "2026-10-19T00:00:00Z",
        "payload": {
            "schema_version": "exposure-ledger-v1",
            "previous_event_hash": f.state.head,
            "artifact_sha256": digest(b"unverified historical declaration"),
            "artifact_ref": None,
            "granularity": "summary",
            "role": "development",
            "corpus": {
                "corpus_id": "fixture",
                "source_family": "synthetic",
                "revision": "r1",
                "unknown_reasons": {},
            },
            "observed_at_utc": None,
            "purpose": "Synthetic declaration; no actual human observation proof",
            "import_record": None,
        },
    }
    ledger.append_event(exposure, expected_head=f.state.head)
    f.state = workflow.replay_events(ledger.read_committed(), receipt_root=f.root)
    assert f.state.as_dict()["hypotheses"]["h0"] == h0
    commit_fixture(f, ledger, "hypothesis_registered", identity="h1")
    commit_fixture(f, ledger, "patch_proposed")
    current = ledger.inspect()
    assert len(current.events) == f.state.event_count == 4
    assert f.state.head == current.head
    before = ledger_bytes(store_root)
    assert workflow.append_transition(ledger, first_value, expected_head=None) == first
    assert ledger.inspect().head == current.head
    assert ledger_bytes(store_root) == before
    assert len(list((store_root / "events").glob("*.json"))) == 4
    assert len(list((store_root / "sequence").glob("*.json"))) == 4
    assert not (store_root / "hypothesis_head.json").exists()


def test_actual_commonwriter_stale_CAS_conflict_and_broken_parent_preserve_bytes(tmp_path):
    from shadow_zoo.exposure_ledger import HeadConflict, LedgerError

    f = Fixture(tmp_path / "receipts")
    store_root = tmp_path / "ledger"
    ledger = workflow.workflow_ledger(store_root, receipt_root=f.root)
    first, first_value = commit_fixture(f, ledger, "hypothesis_registered")
    commit_fixture(f, ledger, "patch_proposed")
    other = workflow.workflow_ledger(store_root, receipt_root=f.root)
    value, contents = f.make("source_review_pending")
    f.save_contents(contents)
    before = ledger_bytes(store_root)
    with pytest.raises(HeadConflict, match="append.expected_head"):
        workflow.append_transition(other, value, expected_head=first.head)
    assert ledger_bytes(store_root) == before
    broken = copy.deepcopy(value)
    broken["previous_hash"] = "f" * 64
    with pytest.raises(LedgerError, match="append.previous_hash"):
        workflow.append_transition(ledger, broken, expected_head=f.state.head)
    assert ledger_bytes(store_root) == before
    conflict = copy.deepcopy(first_value)
    conflict["actor"] = "changed_declared_actor"
    with pytest.raises(LedgerError, match="append.event_id_conflict"):
        workflow.append_transition(ledger, conflict, expected_head=f.state.head)
    assert ledger_bytes(store_root) == before


def test_actual_commonwriter_interrupted_head_stop_idempotent_retry_then_explicit_recovery(
    tmp_path, monkeypatch
):
    from shadow_zoo.exposure_ledger import EventLedger, LedgerError, UncommittedTail

    f = Fixture(tmp_path / "receipts")
    store_root = tmp_path / "ledger"
    ledger = workflow.workflow_ledger(store_root, receipt_root=f.root)
    first, first_value = commit_fixture(f, ledger, "hypothesis_registered")
    pending, contents = f.make("patch_proposed")
    f.save_contents(contents)

    def fail_before_head(*args, **kwargs):
        raise RuntimeError("synthetic interruption before head CAS")

    with monkeypatch.context() as context:
        context.setattr(EventLedger, "_write_head", fail_before_head)
        with pytest.raises(RuntimeError, match="synthetic interruption"):
            workflow.append_transition(ledger, pending, expected_head=first.head)
    snapshot = ledger.inspect()
    assert len(snapshot.events) == 1 and snapshot.head == first.head
    assert snapshot.pending_event_ids == (pending["event_id"],)
    with pytest.raises(UncommittedTail):
        ledger.read_committed()
    before = ledger_bytes(store_root)
    # Exact already-committed retry must precede pending-tail and stale-head checks.
    assert workflow.append_transition(ledger, first_value, expected_head=None) == first
    assert ledger_bytes(store_root) == before
    new, _ = f.make("patch_proposed")
    with pytest.raises(UncommittedTail):
        workflow.append_transition(ledger, new, expected_head=first.head)
    assert ledger_bytes(store_root) == before
    changed = copy.deepcopy(pending)
    changed["actor"] = "different_actor_bytes"
    with pytest.raises(LedgerError, match="append.recovery_conflict"):
        workflow.append_transition(
            ledger, changed, expected_head=first.head, recover_uncommitted=True
        )
    assert ledger_bytes(store_root) == before
    recovered = workflow.append_transition(
        ledger, pending, expected_head=first.head, recover_uncommitted=True
    )
    assert recovered.sequence == 2 and recovered.event_ref.event_id == pending["event_id"]
    assert ledger.inspect().pending_event_ids == ()
    projected = workflow.replay_events(ledger.read_committed(), receipt_root=f.root)
    assert projected.event_count == 2 and projected.head == recovered.head
    assert projected.as_dict()["hypotheses"]["h0"]["phase"] == "patch_proposed"


def test_actual_writer_domain_rejection_does_not_publish_new_event(tmp_path):
    f = Fixture(tmp_path / "receipts")
    store_root = tmp_path / "ledger"
    ledger = workflow.workflow_ledger(store_root, receipt_root=f.root)
    commit_fixture(f, ledger, "hypothesis_registered")
    value, contents = f.make("development_run")
    f.save_contents(contents)
    before = ledger_bytes(store_root)
    with pytest.raises(workflow.HypothesisWorkflowError, match="illegal_transition"):
        workflow.append_transition(ledger, value, expected_head=f.state.head)
    assert ledger_bytes(store_root) == before
    assert len(ledger.read_committed()) == 1


def test_actual_writer_replay_rechecks_changed_receipt_bytes(tmp_path):
    f = Fixture(tmp_path / "receipts")
    store_root = tmp_path / "ledger"
    ledger = workflow.workflow_ledger(store_root, receipt_root=f.root)
    for phase in PHASES[:4]:
        commit_fixture(f, ledger, phase)
    before = ledger_bytes(store_root)
    receipt_ref = f.events[-1]["payload"]["receipt_refs"][0]
    path = f.root / receipt_ref["path"]
    path.write_bytes(path.read_bytes() + b" ")
    with pytest.raises(workflow.HypothesisWorkflowError, match="receipt_bytes_differ"):
        ledger.read_committed()
    assert ledger_bytes(store_root) == before


def test_factory_rejects_U01_validator_replacement_before_new_root(tmp_path):
    root = tmp_path / "must_not_exist"
    with pytest.raises(workflow.HypothesisWorkflowError, match="hypothesis_validator_replacement"):
        workflow.workflow_ledger(
            root,
            receipt_root=tmp_path,
            validators={"hypothesis_transition": lambda history, event: None},
        )
    assert not root.exists()


@pytest.mark.parametrize(
    "phase", ["source_review_pending", "implementation_failure"], ids=lambda x: x
)
def test_resource_resume_preserves_phase_reason_and_next_condition(tmp_path, phase):
    f = Fixture(tmp_path)
    if phase == "implementation_failure":
        f.through("development_ready")
        f.step(
            "implementation_failure",
            reason="synthetic broken output trace",
            next_condition="repair then obtain new source review",
        )
    else:
        f.through(phase)
    before = copy.deepcopy(f.state.as_dict()["hypotheses"]["h0"])
    deferred = f.step(
        "resource_deferred",
        reason="synthetic resource slot wait",
        next_condition="owner confirms actual available slot",
    )
    waiting = f.state.as_dict()["hypotheses"]["h0"]
    assert waiting["unmeasured_reason"] == before["unmeasured_reason"]
    assert waiting["next_condition"] == before["next_condition"]
    assert waiting["resource_wait"] == {
        "reason": "synthetic resource slot wait",
        "next_condition": "owner confirms actual available slot",
        "deferred_event_sha256": deferred.sha256,
        "phase_at_deferral": phase,
        "bindings_at_deferral": before["bindings"],
        "revision_sha256_at_deferral": before["revision_sha256"],
    }
    f.step("resource_resumed")
    after = f.state.as_dict()["hypotheses"]["h0"]
    assert after["resource_wait"] is None and after["operational_status"] == "active"
    for key in (
        "phase",
        "implementation_status",
        "evidence_status",
        "scientific_judgment",
        "unmeasured_reason",
        "next_condition",
    ):
        assert after[key] == before[key]
    assert any(ref["sha256"] == deferred.sha256 for ref in after["history"])


@pytest.mark.parametrize("key", CONTEXT_KEYS, ids=CONTEXT_KEYS)
def test_wait_survives_context_revision_and_requires_current_resource_receipt(tmp_path, key):
    f = Fixture(tmp_path).through("development_ready")
    deferred = f.step(
        "resource_deferred",
        reason="resource slot pending",
        next_condition="review current resource availability",
    )
    before_wait = copy.deepcopy(f.state.as_dict()["hypotheses"]["h0"]["resource_wait"])
    old_ready, old_contents = f.make("resource_resumed")
    context = copy.deepcopy(f.state.as_dict()["hypotheses"]["h0"]["bindings"])
    context[key] = "e" * 64
    f.step("patch_proposed", bindings=context)
    f.step("source_review_pending")
    f.step("reviewed")
    f.step("development_ready")
    current = f.state.as_dict()["hypotheses"]["h0"]
    assert (
        current["operational_status"] == "resource_deferred"
        and current["resource_wait"] == before_wait
    )
    assert current["resource_wait"]["deferred_event_sha256"] == deferred.sha256
    assert current["resource_wait"]["bindings_at_deferral"][key] == "a" * 64
    assert current["bindings"][key] == "e" * 64
    value, _ = f.make("resource_resumed")
    value["payload"]["receipt_refs"] = old_ready["payload"]["receipt_refs"]
    with pytest.raises(workflow.HypothesisWorkflowError, match="receipt_context_differs"):
        workflow.reduce_event(
            f.state, workflow.TransitionEvent(value, receipt_contents=old_contents)
        )
    f.step("resource_resumed")
    f.step("development_run")
    assert f.state.as_dict()["hypotheses"]["h0"]["resource_wait"] is None


@pytest.mark.parametrize(
    "transition", ["development_run", "confirmation_predicted"], ids=lambda x: x
)
def test_resource_wait_blocks_only_required_execution_transitions(tmp_path, transition):
    preceding = "development_ready" if transition == "development_run" else "selection_sealed"
    f = Fixture(tmp_path).through(preceding)
    f.step(
        "resource_deferred",
        reason="synthetic scheduling wait",
        next_condition="current resource-ready evidence",
    )
    value, contents = f.make(transition)
    before = f.state.as_dict()
    with pytest.raises(workflow.HypothesisWorkflowError, match="resources_not_resumed"):
        workflow.reduce_event(f.state, workflow.TransitionEvent(value, receipt_contents=contents))
    assert f.state.as_dict() == before
    f.step("resource_resumed")
    f.step(transition)
    assert f.state.as_dict()["hypotheses"]["h0"]["phase"] == transition


def test_wait_permits_analysis_and_selection_of_prior_execution(tmp_path):
    f = Fixture(tmp_path).through("development_run")
    f.step(
        "resource_deferred",
        reason="future confirmation compute pending",
        next_condition="allocate reviewed current-context resource",
    )
    waiting = copy.deepcopy(f.state.as_dict()["hypotheses"]["h0"]["resource_wait"])
    f.step("analysis_recorded")
    f.step("selection_sealed")
    entry = f.state.as_dict()["hypotheses"]["h0"]
    assert entry["phase"] == "selection_sealed" and entry["resource_wait"] == waiting
    assert (
        entry["scientific_judgment"] == "active"
        and entry["evidence_status"] == "development_observed"
    )


def test_duplicate_resource_deferral_cannot_replace_wait_reason(tmp_path):
    f = Fixture(tmp_path).through("development_ready")
    f.step(
        "resource_deferred",
        reason="original actual wait reason",
        next_condition="original next condition",
    )
    before = f.state.as_dict()
    value, contents = f.make("resource_deferred", reason="replacement", next_condition="different")
    with pytest.raises(workflow.HypothesisWorkflowError, match="already_resource_deferred"):
        workflow.reduce_event(f.state, workflow.TransitionEvent(value, receipt_contents=contents))
    assert f.state.as_dict() == before


def test_withdrawal_from_wait_retains_event_provenance_and_reason(tmp_path):
    f = Fixture(tmp_path).through("development_ready")
    deferred = f.step(
        "resource_deferred", reason="unfinished wait", next_condition="available resource"
    )
    f.step("withdrawn", reason="explicit scoped human withdrawal")
    entry = f.state.as_dict()["hypotheses"]["h0"]
    assert entry["scientific_judgment"] == "withdrawn" and entry["resource_wait"] is None
    assert entry["unmeasured_reason"] == "explicit scoped human withdrawal"
    assert any(ref["sha256"] == deferred.sha256 for ref in entry["history"])


def test_completed_review_has_actual_remaining_reason_through_defer_resume(tmp_path):
    f = Fixture(tmp_path).through("reviewed")
    entry = f.state.as_dict()["hypotheses"]["h0"]
    assert entry["implementation_status"] == "reviewed"
    assert entry["unmeasured_reason"] == "development_readiness_pending"
    assert entry["next_condition"] == "record_development_ready_for_reviewed_context"
    f.step(
        "resource_deferred",
        reason="synthetic scheduling wait",
        next_condition="owner resource readiness",
    )
    f.step("resource_resumed")
    after = f.state.as_dict()["hypotheses"]["h0"]
    assert after["unmeasured_reason"] == entry["unmeasured_reason"]
    assert after["next_condition"] == entry["next_condition"]
    f.step("development_ready")
    ready = f.state.as_dict()["hypotheses"]["h0"]
    assert ready["unmeasured_reason"] is None and ready["next_condition"] is None
