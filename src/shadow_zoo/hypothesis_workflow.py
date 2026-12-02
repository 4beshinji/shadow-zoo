"""Zoo-original hypothesis/version reducer, separate from scientific execution.

Domain code only. The common exposure_ledger is the sole persistence owner.
Typed declarations and byte consistency do not authenticate people, certify
science, enforce an OS boundary, or approve a method connection.
"""

from __future__ import annotations

import hashlib
import json
import math
from dataclasses import dataclass
from pathlib import Path

from .exposure_ledger import EventLedger, canonical_event_bytes

VERSION = "shadow-zoo-hypothesis-workflow-v1"
RECEIPT_VERSION = "shadow-zoo-hypothesis-receipt-v1"
BINDING_FIELDS = {"input_sha256", "source_sha256", "config_sha256", "dependency_sha256"}
ROLES = {"fit", "selection", "calibration", "confirmation"}
NORMAL_PHASES = (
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
NEXT_PHASE = dict(zip(NORMAL_PHASES, NORMAL_PHASES[1:]))
PAYLOAD_FIELDS = {
    "schema_version",
    "hypothesis_id",
    "transition",
    "bindings",
    "spec",
    "receipt_refs",
    "reason",
    "next_condition",
}
SPEC_FIELDS = {
    "schema_version",
    "hypothesis_id",
    "parent_hypothesis_ids",
    "game",
    "estimand",
    "baseline",
    "visible_inputs",
    "roles",
    "falsifier",
}


class HypothesisWorkflowError(ValueError):
    """Stable rejection without echoing private or nonfinite caller input."""

    def __init__(self, code: str, field: str):
        self.code, self.field = code, field
        self.details = {"status": "rejected", "code": code, "field": field}
        super().__init__(f"{code}: {field}")


def _fail(code: str, field: str) -> None:
    raise HypothesisWorkflowError(code, field)


def _fields(value, expected, field):
    if type(value) is not dict or set(value) != set(expected):
        _fail("fields_differ", field)


def _text(value, field):
    if type(value) is not str or not value.strip() or "\x00" in value:
        _fail("invalid_text", field)


def _sha(value, field):
    if (
        type(value) is not str
        or len(value) != 64
        or any(c not in "0123456789abcdef" for c in value)
    ):
        _fail("invalid_sha256", field)


def _capture(value, ancestors=frozenset()):
    if value is None or type(value) in (str, bool, int):
        return value
    if type(value) is float:
        if not math.isfinite(value):
            _fail("nonfinite_json", "snapshot")
        return value
    if type(value) not in (dict, list) or id(value) in ancestors:
        _fail("not_finite_native_json", "snapshot")
    ancestors = ancestors | {id(value)}
    if type(value) is list:
        return [_capture(v, ancestors) for v in value]
    if any(type(k) is not str for k in value):
        _fail("nonstring_json_key", "snapshot")
    return {k: _capture(v, ancestors) for k, v in value.items()}


def _canonical(value):
    return json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode()


def _snapshot(value):
    try:
        raw = _canonical(_capture(value))
    except UnicodeError:
        _fail("invalid_unicode", "snapshot")
    return raw, json.loads(raw)


def _reference(value, field):
    _fields(value, {"path", "sha256", "bytes"}, field)
    path = value["path"]
    _text(path, field + ".path")
    if path.startswith("/") or "\\" in path or any(p in ("", ".", "..") for p in path.split("/")):
        _fail("unsafe_reference", field)
    _sha(value["sha256"], field + ".sha256")
    if type(value["bytes"]) is not int or value["bytes"] < 0:
        _fail("invalid_byte_count", field)


def _bindings(value):
    _fields(value, BINDING_FIELDS, "bindings")
    for key in BINDING_FIELDS:
        _sha(value[key], "bindings." + key)


def _spec(value):
    _fields(value, SPEC_FIELDS, "spec")
    if value["schema_version"] != VERSION:
        _fail("unknown_version", "spec")
    for key in ("hypothesis_id", "falsifier"):
        _text(value[key], "spec." + key)
    parents = value["parent_hypothesis_ids"]
    if type(parents) is not list:
        _fail("invalid_parent_ids", "spec")
    for parent in parents:
        _text(parent, "spec.parent_hypothesis_ids")
    if len(set(parents)) != len(parents) or value["hypothesis_id"] in parents:
        _fail("invalid_parent_ids", "spec")
    for name in ("game", "estimand"):
        _fields(value[name], {"id", "definition"}, "spec." + name)
        for item in value[name].values():
            _text(item, "spec." + name)
    _fields(value["baseline"], {"id", "reference_sha256"}, "spec.baseline")
    _text(value["baseline"]["id"], "spec.baseline")
    _sha(value["baseline"]["reference_sha256"], "spec.baseline")
    visible = value["visible_inputs"]
    if type(visible) is not list or not visible:
        _fail("invalid_visible_inputs", "spec")
    for item in visible:
        _fields(item, {"role", "contract_sha256"}, "spec.visible_inputs")
        _text(item["role"], "spec.visible_inputs.role")
        _sha(item["contract_sha256"], "spec.visible_inputs.contract_sha256")
    if len({x["role"] for x in visible}) != len(visible):
        _fail("duplicate_visible_role", "spec")
    _fields(value["roles"], ROLES, "spec.roles")
    for name, role in value["roles"].items():
        _fields(role, {"definition", "contract_sha256"}, "spec.roles." + name)
        _text(role["definition"], "spec.roles." + name)
        _sha(role["contract_sha256"], "spec.roles." + name)


@dataclass(frozen=True, init=False)
class HypothesisSpec:
    """Immutable canonical snapshot of one new scientific hypothesis contract."""

    _raw: bytes

    def __init__(self, value: dict):
        raw, snapshot = _snapshot(value)
        _spec(snapshot)
        object.__setattr__(self, "_raw", raw)

    def as_dict(self) -> dict:
        return json.loads(self._raw)

    @property
    def sha256(self) -> str:
        return hashlib.sha256(self._raw).hexdigest()


def _payload(value):
    _fields(value, PAYLOAD_FIELDS, "transition_payload")
    if value["schema_version"] != VERSION:
        _fail("unknown_version", "transition_payload")
    _text(value["hypothesis_id"], "hypothesis_id")
    if type(value["transition"]) is not str or value["transition"] not in {
        *NORMAL_PHASES,
        "implementation_failure",
        "resource_deferred",
        "resource_resumed",
        "withdrawn",
    }:
        _fail("unknown_transition", "transition")
    _bindings(value["bindings"])
    if value["transition"] == "hypothesis_registered":
        _spec(value["spec"])
        if value["spec"]["hypothesis_id"] != value["hypothesis_id"]:
            _fail("hypothesis_id_differs", "spec")
    elif value["spec"] is not None:
        _fail("unexpected_spec", "spec")
    if type(value["receipt_refs"]) is not list:
        _fail("invalid_receipt_refs", "receipt_refs")
    for item in value["receipt_refs"]:
        _reference(item, "receipt_refs")
    if len({x["path"] for x in value["receipt_refs"]}) != len(value["receipt_refs"]):
        _fail("duplicate_receipt_path", "receipt_refs")
    for name in ("reason", "next_condition"):
        if value[name] is not None:
            _text(value[name], name)
    special = value["transition"] in ("implementation_failure", "resource_deferred", "withdrawn")
    if special and value["reason"] is None:
        _fail("reason_required", "reason")
    if (
        value["transition"] in ("resource_deferred", "implementation_failure")
        and value["next_condition"] is None
    ):
        _fail("next_condition_required", "next_condition")
    if (
        value["transition"] not in ("resource_deferred", "implementation_failure")
        and value["next_condition"] is not None
    ):
        _fail("unexpected_next_condition", "next_condition")


RECEIPT_FIELDS = {
    "schema_version",
    "kind",
    "hypothesis_id",
    "spec_sha256",
    "bindings",
    "revision_sha256",
    "parents",
    "evidence_ref",
    "scope",
    "outcome",
}
RECEIPT_KIND = {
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


def _receipt_body(value):
    _fields(value, RECEIPT_FIELDS, "receipt")
    if value["schema_version"] != RECEIPT_VERSION:
        _fail("unknown_receipt_version", "receipt")
    if type(value["kind"]) is not str or value["kind"] not in set(RECEIPT_KIND.values()):
        _fail("unknown_receipt_kind", "receipt.kind")
    _text(value["hypothesis_id"], "receipt.hypothesis_id")
    _sha(value["spec_sha256"], "receipt.spec_sha256")
    _bindings(value["bindings"])
    _sha(value["revision_sha256"], "receipt.revision_sha256")
    parents = value["parents"]
    if type(parents) is not dict or not parents:
        _fail("invalid_receipt_parents", "receipt.parents")
    for name, digest in parents.items():
        _text(name, "receipt.parents")
        _sha(digest, "receipt.parents")
    _reference(value["evidence_ref"], "receipt.evidence_ref")
    if value["evidence_ref"]["bytes"] == 0:
        _fail("empty_receipt_evidence", "receipt.evidence_ref")
    _text(value["scope"], "receipt.scope")
    if value["kind"] == "claim":
        if type(value["outcome"]) is not str or value["outcome"] not in {
            "supported_within_scope",
            "not_supported_within_scope",
            "inconclusive",
        }:
            _fail("invalid_claim_outcome", "receipt.outcome")
    elif value["outcome"] is not None:
        _fail("unexpected_research_outcome", "receipt.outcome")


def _pairs(items):
    value = {}
    for key, item in items:
        if key in value:
            _fail("duplicate_json_key", "receipt")
        value[key] = item
    return value


def _decode_receipt(content):
    if type(content) is not bytes:
        _fail("receipt_bytes_required", "receipt")
    try:
        value = json.loads(content, object_pairs_hook=_pairs)
    except (UnicodeError, ValueError, TypeError) as error:
        if isinstance(error, HypothesisWorkflowError):
            raise
        _fail("invalid_receipt_json", "receipt")
    _, snapshot = _snapshot(value)
    _receipt_body(snapshot)
    return snapshot


def _checked_content(reference, content):
    if type(content) is not bytes or len(content) != reference["bytes"]:
        _fail("receipt_bytes_differ", "receipt")
    if hashlib.sha256(content).hexdigest() != reference["sha256"]:
        _fail("receipt_hash_differs", "receipt")
    return content


def _capture_receipts(payload, contents):
    if type(contents) is not dict or any(
        type(k) is not str or type(v) is not bytes for k, v in contents.items()
    ):
        _fail("invalid_receipt_contents", "receipt_contents")
    captured = dict(contents)
    expected = set()
    bodies = []
    for reference in payload["receipt_refs"]:
        path = reference["path"]
        expected.add(path)
        if path not in captured:
            _fail("missing_receipt_bytes", "receipt_contents")
        body = _decode_receipt(_checked_content(reference, captured[path]))
        evidence = body["evidence_ref"]
        expected.add(evidence["path"])
        if evidence["path"] not in captured:
            _fail("missing_evidence_bytes", "receipt_contents")
        _checked_content(evidence, captured[evidence["path"]])
        bodies.append(body)
    if set(captured) != expected:
        _fail("unexpected_receipt_contents", "receipt_contents")
    return tuple(_canonical(body) for body in bodies)


@dataclass(frozen=True, init=False)
class TransitionEvent:
    """One common envelope and captured, actually hash-checked receipt bytes.

    Receipt content has a closed metadata schema. External review conclusions
    remain trusted declarations; checking their bytes is not authentication.
    """

    _raw: bytes
    _receipt_bodies: tuple[bytes, ...]

    def __init__(self, value: dict, *, receipt_contents: dict[str, bytes] | None = None):
        raw = canonical_event_bytes(value)
        snapshot = json.loads(raw)
        contents = {} if receipt_contents is None else receipt_contents
        if snapshot["event_type"] == "hypothesis_transition":
            _text(snapshot["actor"], "actor")
            _payload(snapshot["payload"])
            bodies = _capture_receipts(snapshot["payload"], contents)
        else:
            if contents:
                _fail("unexpected_receipt_contents", "receipt_contents")
            bodies = ()
        object.__setattr__(self, "_raw", raw)
        object.__setattr__(self, "_receipt_bodies", bodies)

    def as_dict(self) -> dict:
        return json.loads(self._raw)

    @property
    def sha256(self) -> str:
        return hashlib.sha256(self._raw).hexdigest()

    @property
    def previous_hash(self) -> str | None:
        return self.as_dict()["previous_hash"]


def _read_reference(root: Path, reference: dict) -> bytes:
    _reference(reference, "receipt_reference")
    try:
        root = Path(root).resolve()
        path = root / reference["path"]
        if any(p.is_symlink() for p in (path, *path.parents) if p != root.parent):
            _fail("symlink_receipt_reference", "receipt_reference")
        resolved = path.resolve()
        if not resolved.is_relative_to(root) or not resolved.is_file():
            _fail("missing_receipt_reference", "receipt_reference")
        content = resolved.read_bytes()
    except (OSError, ValueError, RuntimeError) as error:
        if isinstance(error, HypothesisWorkflowError):
            raise
        _fail("unreadable_receipt_reference", "receipt_reference")
    return _checked_content(reference, content)


def load_transition(value: dict, *, receipt_root: Path) -> TransitionEvent:
    """Read only explicit receipt/evidence references from an evaluator root."""
    raw = canonical_event_bytes(value)
    snapshot = json.loads(raw)
    contents = {}
    if snapshot["event_type"] == "hypothesis_transition":
        _payload(snapshot["payload"])
        for reference in snapshot["payload"]["receipt_refs"]:
            content = _read_reference(receipt_root, reference)
            contents[reference["path"]] = content
            body = _decode_receipt(content)
            evidence = body["evidence_ref"]
            evidence_content = _read_reference(receipt_root, evidence)
            if evidence["path"] in contents and contents[evidence["path"]] != evidence_content:
                _fail("conflicting_receipt_path", "receipt_reference")
            contents[evidence["path"]] = evidence_content
    return TransitionEvent(snapshot, receipt_contents=contents)


@dataclass(frozen=True, init=False)
class WorkflowState:
    """Immutable projection, not a second persisted scientific event chain."""

    _raw: bytes

    def __init__(self):
        object.__setattr__(
            self,
            "_raw",
            _canonical(
                {
                    "schema_version": VERSION,
                    "head": None,
                    "event_count": 0,
                    "hypotheses": {},
                    "seen_events": {},
                }
            ),
        )

    def as_dict(self) -> dict:
        return json.loads(self._raw)

    @property
    def head(self) -> str | None:
        return self.as_dict()["head"]

    @property
    def event_count(self) -> int:
        return self.as_dict()["event_count"]


def _receipt(event, entry, transition):
    bodies = [json.loads(raw) for raw in event._receipt_bodies]
    kind = RECEIPT_KIND.get(transition)
    if kind is None:
        if bodies:
            _fail("unexpected_transition_receipt", "receipt_refs")
        return None
    if len(bodies) != 1:
        _fail("transition_receipt_required", "receipt_refs")
    body = bodies[0]
    if body["kind"] != kind:
        _fail("receipt_kind_differs", "receipt.kind")
    value = event.as_dict()["payload"]
    if (
        body["hypothesis_id"] != value["hypothesis_id"]
        or body["spec_sha256"] != entry["spec_sha256"]
    ):
        _fail("receipt_hypothesis_differs", "receipt")
    if body["bindings"] != value["bindings"] or body["revision_sha256"] != entry["revision_sha256"]:
        _fail("receipt_context_differs", "receipt")
    required = {"transition_parent": entry["last_event_sha256"]}
    phase_events = entry["phase_events"]
    requirements = {
        "reviewed": ("patch_proposed", "source_review_pending"),
        "development_run": ("reviewed", "development_ready"),
        "analysis_recorded": ("development_run",),
        "selection_sealed": ("analysis_recorded",),
        "confirmation_predicted": ("selection_sealed",),
        "confirmation_opened": ("selection_sealed", "confirmation_predicted"),
        "claim_recorded": ("selection_sealed", "confirmation_predicted", "confirmation_opened"),
        "implementation_failure": (entry["phase"],),
        "resource_resumed": (),
        "withdrawn": (),
    }
    for phase in requirements[transition]:
        if phase not in phase_events:
            _fail("receipt_parent_stage_missing", "receipt.parents")
        required[phase] = phase_events[phase]
    if transition == "resource_resumed":
        required["resource_deferred"] = entry["resource_wait"]["deferred_event_sha256"]
    if body["parents"] != required:
        _fail("receipt_parents_differ", "receipt.parents")
    return body


def _apply_payload(projection, event):
    value = event.as_dict()["payload"]
    identity, transition = value["hypothesis_id"], value["transition"]
    hypotheses = projection["hypotheses"]
    digest = event.sha256
    if transition == "hypothesis_registered":
        if identity in hypotheses:
            _fail("hypothesis_id_already_used", "hypothesis_id")
        spec = HypothesisSpec(value["spec"])
        if any(parent not in hypotheses for parent in value["spec"]["parent_hypothesis_ids"]):
            _fail("unknown_parent_hypothesis", "spec.parent_hypothesis_ids")
        if event._receipt_bodies:
            _fail("unexpected_transition_receipt", "receipt_refs")
        hypotheses[identity] = {
            "spec": spec.as_dict(),
            "spec_sha256": spec.sha256,
            "phase": transition,
            "bindings": value["bindings"],
            "revision_sha256": digest,
            "last_event_sha256": digest,
            "phase_events": {transition: digest},
            "implementation_status": "not_started",
            "evidence_status": "unevaluated",
            "scientific_judgment": "active",
            "claim": None,
            "operational_status": "active",
            "resource_wait": None,
            "unmeasured_reason": "registered_not_executed",
            "next_condition": "propose_source_and_complete_review",
            "history": [{"event_id": event.as_dict()["event_id"], "sha256": digest}],
        }
        return
    if identity not in hypotheses:
        _fail("hypothesis_not_registered", "hypothesis_id")
    entry = hypotheses[identity]
    phase = entry["phase"]
    if entry["operational_status"] == "resource_deferred" and transition in {
        "development_run",
        "confirmation_predicted",
    }:
        _fail("resources_not_resumed", "transition")
    if transition != "patch_proposed" and value["bindings"] != entry["bindings"]:
        _fail("context_change_requires_patch_review", "bindings")
    if transition == "patch_proposed":
        if phase in {"confirmation_opened", "claim_recorded", "withdrawn"}:
            _fail("new_hypothesis_id_required", "transition")
        _receipt(event, entry, transition)
        entry.update(
            phase=transition,
            bindings=value["bindings"],
            revision_sha256=digest,
            phase_events={transition: digest},
            implementation_status="review_pending",
            evidence_status="unevaluated_current_revision",
            unmeasured_reason="source_review_pending",
            next_condition="complete_new_source_context_review",
        )
    elif transition == "resource_deferred":
        if entry["operational_status"] == "resource_deferred":
            _fail("already_resource_deferred", "transition")
        if phase in {"confirmation_opened", "claim_recorded", "withdrawn"}:
            _fail("illegal_transition", "transition")
        _receipt(event, entry, transition)
        entry.update(
            operational_status="resource_deferred",
            resource_wait={
                "reason": value["reason"],
                "next_condition": value["next_condition"],
                "deferred_event_sha256": digest,
                "phase_at_deferral": phase,
                "bindings_at_deferral": value["bindings"],
                "revision_sha256_at_deferral": entry["revision_sha256"],
            },
        )
    elif transition == "resource_resumed":
        if entry["operational_status"] != "resource_deferred":
            _fail("not_resource_deferred", "transition")
        _receipt(event, entry, transition)
        entry.update(operational_status="active", resource_wait=None)
    elif transition == "implementation_failure":
        if phase not in {"development_ready", "development_run"}:
            _fail("failure_requires_execution_stage", "transition")
        _receipt(event, entry, transition)
        entry.update(
            phase=transition,
            implementation_status="implementation_failure",
            unmeasured_reason=value["reason"],
            next_condition=value["next_condition"],
        )
        entry["phase_events"][transition] = digest
    elif transition == "withdrawn":
        if phase == "withdrawn":
            _fail("illegal_transition", "transition")
        _receipt(event, entry, transition)
        entry.update(
            phase=transition,
            scientific_judgment="withdrawn",
            operational_status="active",
            resource_wait=None,
            unmeasured_reason=value["reason"],
            next_condition=None,
        )
        entry["phase_events"][transition] = digest
    else:
        if NEXT_PHASE.get(phase) != transition:
            _fail("illegal_transition", "transition")
        body = _receipt(event, entry, transition)
        entry["phase"] = transition
        entry["phase_events"][transition] = digest
        if transition == "source_review_pending":
            entry["implementation_status"] = "review_pending"
        elif transition == "reviewed":
            entry["implementation_status"] = "reviewed"
            entry["unmeasured_reason"] = "development_readiness_pending"
            entry["next_condition"] = "record_development_ready_for_reviewed_context"
        elif transition == "development_ready":
            entry["implementation_status"] = "runnable"
            entry["unmeasured_reason"], entry["next_condition"] = None, None
        elif transition == "analysis_recorded":
            entry["evidence_status"] = "development_observed"
        elif transition == "confirmation_opened":
            entry["evidence_status"] = "confirmation_observed"
        elif transition == "claim_recorded":
            entry["scientific_judgment"] = body["outcome"]
            entry["claim"] = {
                "outcome": body["outcome"],
                "scope": body["scope"],
                "receipt_ref": value["receipt_refs"][0],
            }
    entry["last_event_sha256"] = digest
    entry["history"].append({"event_id": event.as_dict()["event_id"], "sha256": digest})


def reduce_event(state: WorkflowState, event: TransitionEvent) -> WorkflowState:
    """Project a common event with no filesystem, clock, method or process I/O.

    All global events must be replayed, including other kinds/hypotheses. Exact
    duplicate recognition precedes stale-phase/global-parent rejection. The
    common writer owns persistence, receipt sequence and committed CAS checks.
    """
    if type(state) is not WorkflowState or type(event) is not TransitionEvent:
        _fail("typed_state_event_required", "reduce_event")
    projection, envelope = state.as_dict(), event.as_dict()
    identity, digest = envelope["event_id"], event.sha256
    known = projection["seen_events"].get(identity)
    if known is not None:
        if known != digest:
            _fail("event_id_bytes_conflict", "event_id")
        return state
    if envelope["previous_hash"] != projection["head"]:
        _fail("global_parent_differs", "previous_hash")
    if envelope["event_type"] == "hypothesis_transition":
        _apply_payload(projection, event)
    projection["seen_events"][identity] = digest
    projection["event_count"] += 1
    projection["head"] = digest
    result = object.__new__(WorkflowState)
    object.__setattr__(result, "_raw", _canonical(projection))
    return result


def replay_events(events: tuple[dict, ...], *, receipt_root: Path) -> WorkflowState:
    """Project the commonwriter committed stream; never promotes pending leaves."""
    state = WorkflowState()
    for envelope in events:
        state = reduce_event(state, load_transition(envelope, receipt_root=receipt_root))
    return state


def hypothesis_validator(*, receipt_root: Path):
    """Domain callback for the common EventLedger type registry, not a writer."""

    def validate(history: tuple[dict, ...], envelope: dict) -> None:
        if envelope["event_type"] != "hypothesis_transition":
            _fail("unexpected_event_type", "event_type")
        state = replay_events(history, receipt_root=receipt_root)
        reduce_event(state, load_transition(envelope, receipt_root=receipt_root))

    return validate


def append_transition(
    ledger: EventLedger,
    value: dict,
    *,
    expected_head: str | None,
    recover_uncommitted: bool = False,
):
    """Delegate all persistence/idempotence/CAS/recovery to the commonwriter.

    The supplied ledger must register hypothesis_validator for this event type.
    Source-bound callback inspection/actor authorization belongs to the owner,
    not this forwarding function. No independent chain or head file is created.
    """
    snapshot = json.loads(canonical_event_bytes(value))
    if snapshot["event_type"] != "hypothesis_transition":
        _fail("unexpected_event_type", "event_type")
    return ledger.append_event(
        snapshot,
        expected_head=expected_head,
        recover_uncommitted=recover_uncommitted,
    )


def workflow_ledger(
    root: Path,
    *,
    receipt_root: Path,
    validators: dict | None = None,
    profile: str = "cas",
    writer_id: str | None = None,
) -> EventLedger:
    """Create the commonwriter with the U01 validator and explicit other types.

    This opt-in adapter does not create a separate history or scientific runner.
    The owner supplies additional source-reviewed domain callbacks and chooses
    the existing root's storage profile. No actor authentication is inferred.
    """
    registry = {} if validators is None else dict(validators)
    if "hypothesis_transition" in registry:
        _fail("hypothesis_validator_replacement", "validators")
    registry["hypothesis_transition"] = hypothesis_validator(receipt_root=receipt_root)
    return EventLedger(root, validators=registry, profile=profile, writer_id=writer_id)
