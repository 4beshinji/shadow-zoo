"""Synthetic metadata lifecycle and independent arithmetic oracles; no method run."""

import copy
import hashlib
import json
from dataclasses import FrozenInstanceError

import pytest

from shadow_zoo import research_memory as memory
from shadow_zoo.exposure_ledger import EVENT_SCHEMA, event_digest
from shadow_zoo.hypothesis_workflow import VERSION as WORKFLOW_VERSION
from shadow_zoo.metric_definitions import definition

S = "a" * 64
C = "b" * 64
GAME = {"id": "synthetic", "definition": "Metadata fixture, no performance claim"}
ESTIMAND = {"id": "contrast", "definition": "Declared fixture effect"}


def raw(value):
    return json.dumps(value, sort_keys=True).encode()


def reference(path, content):
    return {"path": path, "sha256": hashlib.sha256(content).hexdigest(), "bytes": len(content)}


def spec(identity="h0"):
    return {"schema_version": WORKFLOW_VERSION, "hypothesis_id": identity,
            "parent_hypothesis_ids": [], "game": GAME, "estimand": ESTIMAND,
            "baseline": {"id": "baseline", "reference_sha256": S},
            "visible_inputs": [{"role": "visible", "contract_sha256": S}],
            "roles": {key: {"definition": key, "contract_sha256": S}
                      for key in ("fit", "selection", "calibration", "confirmation")},
            "falsifier": "Insufficient declared evidence"}


class Fixture:
    def __init__(self, root):
        self.root = root
        self.state = memory.MemoryState()
        self.number = 0
        self.contents = {}
        self.events = []
        self.workflow_register()
        self.add("register", {"registration_sha256": self.state.head})

    @property
    def entry(self):
        return self.state.as_dict()["hypotheses"]["h0"]

    def envelope(self, event_type, payload, actor="author"):
        self.number += 1
        return {"schema_version": EVENT_SCHEMA, "event_id": f"e{self.number}",
                "event_type": event_type, "actor": actor, "origin": "self_report",
                "previous_hash": self.state.head, "recorded_at_utc": "2026-10-19T00:00:00Z",
                "payload": payload}

    def workflow_register(self, identity="h0"):
        event = self.envelope("hypothesis_transition", {
            "schema_version": WORKFLOW_VERSION, "hypothesis_id": identity,
            "transition": "hypothesis_registered", "spec": spec(identity),
            "bindings": {"input_sha256": S, "source_sha256": S,
                         "config_sha256": C, "dependency_sha256": S},
            "receipt_refs": [], "reason": None, "next_condition": None})
        typed = memory.MemoryEvent(event)
        self.state = memory.reduce_event(self.state, typed)
        self.events.append(event)
        return typed

    def blob(self, name, content=b"synthetic declared evidence"):
        self.contents[name] = content
        return reference(name, content)

    def make(self, action, data, *, kind=None, subject=None, actor="author", reviewer="reviewer"):
        refs = []
        if kind is not None:
            evidence_ref = self.blob(f"proof/{self.number + 1}")
            body = {"schema_version": memory.RECEIPT_VERSION, "kind": kind,
                    "actor": reviewer, "hypothesis_id": "h0", "data_sha256": memory.digest(data),
                    "subject_event_sha256": subject, "evidence_ref": evidence_ref}
            content = raw(body)
            refs = [self.blob(f"receipts/{self.number + 1}.json", content)]
        payload = {"schema_version": memory.VERSION, "hypothesis_id": "h0", "action": action,
                   "data": copy.deepcopy(data), "reason": "Explicit fixture decision reason",
                   "supersedes": self.entry["last_event_sha256"] if action != "register" else None,
                   "falsifier": "The declared comparison is unsupported", "receipt_refs": refs}
        event = self.envelope(memory.EVENT_TYPE, payload, actor=actor)
        needed = {ref["path"]: self.contents[ref["path"]]
                  for ref in memory._references(payload)}
        for ref in refs:
            child = json.loads(self.contents[ref["path"]])["evidence_ref"]
            needed[child["path"]] = self.contents[child["path"]]
        return memory.MemoryEvent(event, receipt_contents=needed)

    def commit(self, event):
        self.state = memory.reduce_event(self.state, event)
        self.events.append(event.as_dict())
        return event

    def add(self, action, data, **kwargs):
        return self.commit(self.make(action, data, **kwargs))

    def runnable(self):
        for status in ("reviewed", "runnable"):
            data = {"status": status, "source_sha256": self.entry["source_sha256"],
                    "settings_sha256": self.entry["settings_sha256"],
                    "contract_violation": None, "trace_ref": None}
            self.add("implementation", data, kind="source_review",
                     subject=memory.digest({"source_sha256": data["source_sha256"],
                                            "settings_sha256": data["settings_sha256"]}))

    def context(self, role="confirmation"):
        return {"game": GAME, "estimand": ESTIMAND, "role": role,
                "source_sha256": self.entry["source_sha256"],
                "settings_sha256": self.entry["settings_sha256"], "query_sha256": S,
                "metric_definition": definition("aia.point_prediction.record.accuracy",
                                                target="y", role="member", game=GAME).as_dict(),
                "independent_unit": {"id": "population", "definition": "Synthetic scope",
                                     "support": 2, "lineage_sha256": S}}

    def preregister(self, *, direction="larger_is_better", minimum=0.1, context=None):
        return self.add("preregister", {
            "context": self.context() if context is None else context,
            "effect_contract": {"comparison": "new minus baseline", "scale": "accuracy difference",
                                "direction": direction, "minimum_effect": minimum,
                                "uncertainty_rule": "Synthetic fixed interval"}})

    def observation(self, prereg, *, status="confirmation_supported", lower=0.2, effect=0.3,
                    upper=0.4):
        return {"context": self.context(), "status": status,
                "result_ref": self.blob(f"result/{self.number + 1}"),
                "opening_history_refs": [self.blob(f"opening/{self.number + 1}")],
                "preregistration_sha256": prereg.sha256,
                "minimum_effect": self.entry["preregistrations"][prereg.sha256]["effect_contract"][
                    "minimum_effect"
                ],
                "minimum_effect_reason": None, "effect": effect,
                "uncertainty": {"lower": lower, "upper": upper,
                                "rule": "Synthetic fixed interval", "reason": None}}

    def observe(self, prereg, **kwargs):
        data = self.observation(prereg, **kwargs)
        return self.add("observe", data, kind="confirmation_result", subject=prereg.sha256)

    def write_contents(self):
        for name, content in self.contents.items():
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)


def rejected(fixture, action, data, code, **kwargs):
    before = fixture.state.as_dict()
    with pytest.raises(memory.ResearchMemoryError) as error:
        fixture.add(action, data, **kwargs)
    assert error.value.code == code
    assert fixture.state.as_dict() == before


def test_original_lifecycle_retains_three_axes_and_every_original_hash(tmp_path):
    f = Fixture(tmp_path)
    assert (f.entry["implementation_status"], f.entry["evidence_status"],
            f.entry["hypothesis_status"]) == ("not_started", "unevaluated", "active")
    f.add("defer", {"missing_input": "RAM reservation", "execution_condition": "Reserve memory"})
    assert f.entry["evidence_status"] == "unevaluated"
    trace = f.blob("traces/exception.txt", b"Synthetic ContractError: output dimension mismatch")
    f.add("implementation", {"status": "implementation_failure", "source_sha256": S,
                             "settings_sha256": C, "contract_violation": "Wrong output dimensions",
                             "trace_ref": trace}, kind="implementation_failure_review",
          subject=f.entry["last_event_sha256"])
    assert f.entry["evidence_status"] == "unevaluated"
    f.runnable()
    development = {"context": f.context("development"), "status": "development_observed",
                   "result_ref": f.blob("results/low-score", b"Synthetic low score"),
                   "opening_history_refs": [], "preregistration_sha256": None, "effect": None,
                   "minimum_effect": None, "minimum_effect_reason": "Descriptive development",
                   "uncertainty": {"lower": None, "upper": None, "rule": "Descriptive only",
                                   "reason": "Confirmation not conducted"}}
    dev = f.add("observe", development, kind="development_result",
                subject=f.entry["last_event_sha256"])
    assert f.entry["implementation_status"] == "runnable"
    prereg = f.preregister()
    negative = f.observe(prereg, status="confirmation_not_supported", lower=-0.4,
                         effect=-0.3, upper=-0.2)
    assert f.entry["implementation_status"] == "runnable"
    positive = f.observe(prereg)
    before = f.entry
    f.add("decision", {"status": "withdrawn", "successor_hypothesis_id": None})
    f.add("source_revision", {"source_sha256": "c" * 64, "settings_sha256": C})
    after = f.entry
    assert after["hypothesis_status"] == "withdrawn"
    assert after["evidence_status"] == "unevaluated"
    assert after["latest_evidence_sha256"] is None
    assert after["implementation_status"] == "not_started"
    assert after["hypothesis_sha256"] == before["hypothesis_sha256"]
    assert after["evidence"] == before["evidence"]
    assert set(after["evidence"]) == {dev.sha256, negative.sha256, positive.sha256}
    assert len(after["invalidation_edges"]) == 3
    assert {edge["kind"] for edge in after["invalidation_edges"]} == {"not_applicable_to_revision"}
    assert len(f.state.as_dict()["events"]) == len(f.events)


@pytest.mark.parametrize("direction,lower,effect,upper,status", [
    ("larger_is_better", 0.2, 0.3, 0.4, "confirmation_supported"),
    ("larger_is_better", -0.3, -0.2, 0.0, "confirmation_not_supported"),
    ("larger_is_better", 0.1, 0.2, 0.3, "inconclusive"),
    ("larger_is_better", -0.1, 0.0, 0.1, "inconclusive"),
    ("smaller_is_better", -0.4, -0.3, -0.2, "confirmation_supported"),
    ("smaller_is_better", 0.2, 0.3, 0.4, "confirmation_not_supported"),
    ("smaller_is_better", -0.3, -0.2, -0.1, "inconclusive"),
])
def test_independent_interval_classification_oracles(
    tmp_path, direction, lower, effect, upper, status
):
    f = Fixture(tmp_path)
    f.runnable()
    pre = f.preregister(direction=direction)
    f.observe(pre, lower=lower, effect=effect, upper=upper, status=status)
    assert f.entry["evidence_status"] == status


@pytest.mark.parametrize("field,value,code", [
    ("preregistration_sha256", "f" * 64, "preregistration_differs"),
    ("status", "confirmation_not_supported", "effect_decision_differs"),
    ("status", "unevaluated", "invalid_evidence_status"),
    ("opening_history_refs", [], "confirmation_opening_refs_required"),
    ("uncertainty", {"lower": 0.2, "upper": 0.4, "rule": "Changed", "reason": None},
     "uncertainty_contract_differs"),
    ("uncertainty", {"lower": 0.2, "upper": 0.4, "rule": "Synthetic fixed interval", "reason": "x"},
     "uncertainty_contract_differs"),
    ("uncertainty", {"lower": 0.4, "upper": 0.2,
                     "rule": "Synthetic fixed interval", "reason": None},
     "invalid_uncertainty_interval"),
    ("effect", True, "invalid_number"),
])
def test_confirmation_contract_and_receipts_are_required(tmp_path, field, value, code):
    f = Fixture(tmp_path)
    f.runnable()
    pre = f.preregister()
    data = f.observation(pre)
    data[field] = value
    rejected(f, "observe", data, code, kind="confirmation_result", subject=pre.sha256)


@pytest.mark.parametrize("field,value,code", [
    ("source_sha256", "d" * 64, "revision_differs"),
    ("settings_sha256", "d" * 64, "revision_differs"),
    ("role", "development", "confirmation_role_required"),
    ("query_sha256", "d" * 64, "preregistration_differs"),
    ("estimand", {"id": "other", "definition": "other"}, "estimand_differs"),
    ("independent_unit", {"id": "p", "definition": "other", "support": 0,
                          "lineage_sha256": S}, "confirmation_support_required"),
])
def test_source_role_query_and_independent_unit_never_merge(tmp_path, field, value, code):
    f = Fixture(tmp_path)
    f.runnable()
    pre = f.preregister()
    data = f.observation(pre)
    data["context"][field] = value
    rejected(f, "observe", data, code, kind="confirmation_result", subject=pre.sha256)


def test_valid_different_metric_role_is_not_a_matching_confirmation(tmp_path):
    f = Fixture(tmp_path)
    f.runnable()
    pre = f.preregister()
    data = f.observation(pre)
    data["context"]["metric_definition"]["role"] = "all"
    rejected(f, "observe", data, "preregistration_differs", kind="confirmation_result",
             subject=pre.sha256)


def test_confirmation_receipt_missing_or_misbound_is_rejected(tmp_path):
    f = Fixture(tmp_path)
    f.runnable()
    pre = f.preregister()
    data = f.observation(pre)
    rejected(f, "observe", data, "one_receipt_required")
    rejected(f, "observe", data, "receipt_binding_differs", kind="confirmation_result", subject=S)
    rejected(f, "observe", data, "receipt_kind_differs",
             kind="development_result", subject=pre.sha256)


@pytest.mark.parametrize("reviewer,code", [("author", "independent_review_actor_required"),
                                           ("original", "original_author_review_forbidden")])
def test_failure_relabel_requires_separate_review_actor(tmp_path, reviewer, code):
    f = Fixture(tmp_path)
    f.runnable()
    pre = f.preregister()
    data = f.observation(pre)
    evidence = f.add("observe", data, kind="confirmation_result",
                     subject=pre.sha256, actor="original")
    invalidate = {"evidence_sha256": evidence.sha256, "contract_violation": "Wrong query order",
                  "trace_ref": f.blob("trace/order")}
    rejected(f, "invalidate", invalidate, code, kind="implementation_failure_review",
             subject=evidence.sha256, reviewer=reviewer)


def test_reviewed_failure_keeps_low_result_and_propagates_revision_edges(tmp_path):
    f = Fixture(tmp_path)
    f.runnable()
    pre = f.preregister()
    evidence = f.observe(pre, status="confirmation_not_supported",
                         lower=-0.4, effect=-0.3, upper=-0.2)
    old = copy.deepcopy(f.entry["evidence"][evidence.sha256]["data"])
    data = {"evidence_sha256": evidence.sha256, "contract_violation": "Reproduced reversed query",
            "trace_ref": f.blob("trace/query-order")}
    invalidation = f.add("invalidate", data, kind="implementation_failure_review",
                         subject=evidence.sha256)
    result = f.entry["evidence"][evidence.sha256]
    assert result["data"] == old
    assert result["status"] == "invalidated" and result["invalidated_reason"]
    assert result["invalidation_event_sha256"] == invalidation.sha256
    assert f.entry["implementation_status"] == "implementation_failure"
    assert f.entry["evidence_status"] == "confirmation_not_supported"
    f.add("source_revision", {"source_sha256": "c" * 64, "settings_sha256": C})
    assert [edge["kind"] for edge in f.entry["invalidation_edges"]] == [
        "contract_violation", "not_applicable_to_revision"]


@pytest.mark.parametrize("change,code", [
    ({"contract_violation": ""}, "invalid_text"),
    ({"trace_ref": None}, "invalid_reference"),
    ({"evidence_sha256": "f" * 64}, "unknown_live_evidence"),
])
def test_failure_relabel_without_trace_or_actual_result_is_rejected(tmp_path, change, code):
    f = Fixture(tmp_path)
    f.runnable()
    pre = f.preregister()
    evidence = f.observe(pre)
    data = {"evidence_sha256": evidence.sha256, "contract_violation": "Wrong query",
            "trace_ref": f.blob("trace/fixture")}
    data.update(change)
    rejected(f, "invalidate", data, code, kind="implementation_failure_review",
             subject=evidence.sha256)


def test_resource_wait_withdrawal_and_new_hypothesis_are_not_performance_failures(tmp_path):
    f = Fixture(tmp_path)
    for reason in ("dependency unavailable", "rights review needed", "memory reservation"):
        f.add("defer", {"missing_input": reason, "execution_condition": "Resolve " + reason})
        assert f.entry["evidence_status"] == "unevaluated"
    original = f.entry["hypothesis_sha256"]
    f.workflow_register("h1")
    f.add("decision", {"status": "revised", "successor_hypothesis_id": "h1"})
    assert f.entry["hypothesis_sha256"] == original
    assert f.entry["hypothesis_status"] == "revised"
    assert f.entry["decisions"][-1]["actor"] == "author"
    assert f.entry["decisions"][-1]["supersedes"]
    rejected(f, "decision", {"status": "revised", "successor_hypothesis_id": "h0"},
             "new_successor_required")


def test_duplicate_event_id_stale_parent_and_snapshot_mutation(tmp_path):
    f = Fixture(tmp_path)
    e = f.make("defer", {"missing_input": "dependency", "execution_condition": "Install"})
    before = f.state
    f.commit(e)
    assert memory.reduce_event(f.state, e) is f.state
    changed = e.as_dict()
    changed["payload"]["reason"] = "different"
    with pytest.raises(memory.ResearchMemoryError, match="event_id_bytes_conflict"):
        memory.reduce_event(f.state, memory.MemoryEvent(changed))
    snapshot = f.state.as_dict()
    snapshot["hypotheses"].clear()
    assert f.entry["hypothesis_status"] == "active"
    with pytest.raises(FrozenInstanceError):
        f.state._raw = b"broken"
    with pytest.raises(memory.ResearchMemoryError, match="global_parent_differs"):
        memory.reduce_event(
            before, f.make("defer", {"missing_input": "x", "execution_condition": "y"})
        )


def test_exact_bytes_receipt_integrity_and_real_common_ledger(tmp_path):
    root = tmp_path / "receipts"
    f = Fixture(root)
    f.runnable()
    pre = f.preregister()
    f.observe(pre)
    f.write_contents()
    projected = memory.replay_events(tuple(f.events), receipt_root=root)
    assert projected.as_dict() == f.state.as_dict()
    ledger = memory.memory_ledger(tmp_path / "ledger", receipt_root=root)
    for event in f.events:
        receipt = ledger.append_event(event, expected_head=event["previous_hash"])
        assert receipt.head == event_digest(event)
    replay = memory.replay_events(ledger.read_committed(), receipt_root=root)
    assert replay.as_dict() == f.state.as_dict()
    last = ledger.append_event(f.events[-1], expected_head=f.events[-1]["previous_hash"])
    assert last.head == f.state.head
    ref = f.events[-1]["payload"]["data"]["result_ref"]
    (root / ref["path"]).write_bytes(b"Changed bytes")
    with pytest.raises(
        memory.ResearchMemoryError, match="reference_bytes_differ|reference_hash_differs"
    ):
        memory.replay_events(tuple(f.events), receipt_root=root)


@pytest.mark.parametrize("path", ["../escape", "/absolute", "x//y", "x/./y", "x\\y"])
def test_unsafe_reference_never_reads_outside_root(tmp_path, path):
    f = Fixture(tmp_path)
    value = f.make("defer", {"missing_input": "resource", "execution_condition": "wait"}).as_dict()
    value["payload"]["data"]["missing_input"] = reference(path, b"secret")
    with pytest.raises(memory.ResearchMemoryError, match="unsafe_reference"):
        memory.load_event(value, receipt_root=tmp_path)


def test_symlink_and_fifo_reference_are_rejected_before_read(tmp_path):
    f = Fixture(tmp_path / "root")
    f.runnable()
    pre = f.preregister()
    value = f.make("observe", f.observation(pre), kind="confirmation_result", subject=pre.sha256)
    f.write_contents()
    ref = value.as_dict()["payload"]["data"]["result_ref"]
    path = f.root / ref["path"]
    path.unlink()
    secret = tmp_path / "outside"
    secret.write_text("private")
    path.symlink_to(secret)
    with pytest.raises(memory.ResearchMemoryError, match="symlink_reference"):
        memory.load_event(value.as_dict(), receipt_root=f.root)
    path.unlink()
    import os
    os.mkfifo(path)
    with pytest.raises(memory.ResearchMemoryError, match="regular_reference_required"):
        memory.load_event(value.as_dict(), receipt_root=f.root)


@pytest.mark.parametrize("field", ["game", "estimand", "role", "source_sha256", "settings_sha256",
                                   "query_sha256", "metric_definition", "independent_unit"])
def test_evidence_context_fields_are_all_required(tmp_path, field):
    f = Fixture(tmp_path)
    f.runnable()
    pre = f.preregister()
    data = f.observation(pre)
    del data["context"][field]
    rejected(f, "observe", data, "fields_differ", kind="confirmation_result", subject=pre.sha256)


def test_source_change_requires_new_review_and_preserves_original_source_result(tmp_path):
    f = Fixture(tmp_path)
    f.runnable()
    pre = f.preregister()
    old = f.observe(pre)
    f.add("source_revision", {"source_sha256": "d" * 64, "settings_sha256": C})
    data = f.observation(pre)
    rejected(f, "observe", data, "runnable_required",
             kind="confirmation_result", subject=pre.sha256)
    review_data = {"status": "reviewed", "source_sha256": "d" * 64, "settings_sha256": C,
                   "contract_violation": None, "trace_ref": None}
    rejected(f, "implementation", review_data, "receipt_binding_differs", kind="source_review",
             subject=memory.digest({"source_sha256": S, "settings_sha256": C}))
    f.runnable()
    rejected(f, "observe", data, "preregistration_differs",
             kind="confirmation_result", subject=pre.sha256)
    assert f.entry["evidence"][old.sha256]["data"]["context"]["source_sha256"] == S


def test_unknown_versions_extra_fields_and_unregistered_memory_are_rejected(tmp_path):
    f = Fixture(tmp_path)
    value = f.make(
        "defer", {"missing_input": "dependency", "execution_condition": "Resolve"}
    ).as_dict()
    for key, val in (("schema_version", "unknown"), ("extra", "unknown")):
        changed = copy.deepcopy(value)
        changed["payload"][key] = val
        with pytest.raises(memory.ResearchMemoryError):
            memory.MemoryEvent(changed)
    value["payload"]["hypothesis_id"] = "unknown"
    with pytest.raises(memory.ResearchMemoryError, match="hypothesis_not_registered"):
        memory.reduce_event(f.state, memory.MemoryEvent(value))


def test_direct_implementation_failure_cannot_bypass_original_result_invalidation(tmp_path):
    f = Fixture(tmp_path)
    f.runnable()
    pre = f.preregister()
    f.observe(pre, status="confirmation_not_supported", lower=-0.4, effect=-0.3, upper=-0.2)
    data = {"status": "implementation_failure", "source_sha256": S, "settings_sha256": C,
            "contract_violation": "Claimed exception", "trace_ref": f.blob("trace/attempt")}
    rejected(f, "implementation", data, "evidence_invalidation_required",
             kind="implementation_failure_review", subject=f.entry["last_event_sha256"])
    with pytest.raises(memory.ResearchMemoryError, match="confirmation_already_observed"):
        f.preregister(minimum=0)


@pytest.mark.parametrize("field,value", [("minimum_effect", -0.1), ("minimum_effect", True),
                                        ("direction", "ambiguous"), ("uncertainty_rule", "")])
def test_invalid_preregister_effect_contract_is_rejected(tmp_path, field, value):
    f = Fixture(tmp_path)
    pre_data = {"context": f.context(), "effect_contract": {
        "comparison": "new minus baseline", "scale": "accuracy difference",
        "direction": "larger_is_better", "minimum_effect": 0.1,
        "uncertainty_rule": "Fixed interval"}}
    pre_data["effect_contract"][field] = value
    with pytest.raises(memory.ResearchMemoryError):
        f.add("preregister", pre_data)
    assert not f.entry["preregistrations"]


def test_malformed_extra_and_modified_receipt_contents_rejected(tmp_path):
    f = Fixture(tmp_path)
    f.runnable()
    pre = f.preregister()
    event = f.make("observe", f.observation(pre), kind="confirmation_result", subject=pre.sha256)
    value = event.as_dict()
    needed = {ref["path"]: f.contents[ref["path"]] for ref in memory._references(value["payload"])}
    receipt_ref = value["payload"]["receipt_refs"][0]
    child = json.loads(needed[receipt_ref["path"]])["evidence_ref"]
    needed[child["path"]] = f.contents[child["path"]]
    changed = dict(needed)
    changed[child["path"]] = b"x" * child["bytes"]
    with pytest.raises(memory.ResearchMemoryError, match="reference_hash_differs"):
        memory.MemoryEvent(value, receipt_contents=changed)
    changed = dict(needed)
    changed["extra"] = b"unrequested"
    with pytest.raises(memory.ResearchMemoryError, match="reference_contents_differ"):
        memory.MemoryEvent(value, receipt_contents=changed)
    changed = dict(needed)
    changed[receipt_ref["path"]] = b"not json"
    with pytest.raises(memory.ResearchMemoryError, match="reference_bytes_differ"):
        memory.MemoryEvent(value, receipt_contents=changed)


def test_game_mismatch_preserves_registered_scope(tmp_path):
    f = Fixture(tmp_path)
    f.runnable()
    pre = f.preregister()
    data = f.observation(pre)
    game = {"id": "unrelated", "definition": "Different population game"}
    data["context"]["game"] = game
    data["context"]["metric_definition"]["game"] = game
    rejected(f, "observe", data, "hypothesis_game_differs", kind="confirmation_result",
             subject=pre.sha256)


def test_registry_override_and_runnable_without_review_are_rejected(tmp_path):
    f = Fixture(tmp_path)
    with pytest.raises(memory.ResearchMemoryError, match="memory_validator_replacement"):
        memory.memory_ledger(tmp_path / "ledger", receipt_root=tmp_path,
                             validators={memory.EVENT_TYPE: lambda history, value: None})
    data = {"status": "runnable", "source_sha256": S, "settings_sha256": C,
            "contract_violation": None, "trace_ref": None}
    rejected(f, "implementation", data, "review_before_runnable", kind="source_review",
             subject=memory.digest({"source_sha256": S, "settings_sha256": C}))


@pytest.mark.parametrize("revision", [{"source_sha256": "d" * 64, "settings_sha256": C},
                                      {"source_sha256": S, "settings_sha256": "d" * 64}])
def test_old_revision_invalidation_does_not_mark_current_revision_failed(tmp_path, revision):
    f = Fixture(tmp_path)
    f.runnable()
    prereg = f.preregister()
    old = f.observe(prereg)
    f.add("source_revision", revision)
    f.runnable()
    data = {"evidence_sha256": old.sha256, "contract_violation": "Old revision query mismatch",
            "trace_ref": f.blob("trace/old-revision")}
    f.add("invalidate", data, kind="implementation_failure_review", subject=old.sha256)
    assert f.entry["implementation_status"] == "runnable"
    assert f.entry["evidence_status"] == "unevaluated"
    assert f.entry["latest_evidence_sha256"] is None
    assert f.entry["evidence"][old.sha256]["status"] == "invalidated"
    assert f.entry["source_sha256"] == revision["source_sha256"]
    assert f.entry["settings_sha256"] == revision["settings_sha256"]


@pytest.mark.parametrize("changes,code", [
    ({"minimum_effect": 0}, "minimum_effect_contract_differs"),
    ({"minimum_effect": None}, "invalid_number"),
    ({"minimum_effect": True}, "invalid_number"),
    ({"minimum_effect_reason": "Changed after opening"}, "minimum_effect_contract_differs"),
])
def test_confirmation_minimum_effect_is_explicit_and_matches_prior_contract(
    tmp_path, changes, code
):
    f = Fixture(tmp_path)
    f.runnable()
    pre = f.preregister()
    data = f.observation(pre)
    data.update(changes)
    rejected(f, "observe", data, code, kind="confirmation_result", subject=pre.sha256)


def test_missing_minimum_effect_field_is_not_silently_inferred(tmp_path):
    f = Fixture(tmp_path)
    f.runnable()
    pre = f.preregister()
    data = f.observation(pre)
    del data["minimum_effect"]
    rejected(f, "observe", data, "fields_differ", kind="confirmation_result", subject=pre.sha256)
