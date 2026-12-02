"""Zoo-original append-only research memory, separate from scientific runners.

U01 owns hypothesis specifications; A05 owns persistence; MetricDefinition owns
metric meaning. This module validates declared evidence and projects history.
Receipt byte checks do not authenticate actors or establish scientific truth.
"""

from __future__ import annotations

import hashlib
import json
import math
import stat
from dataclasses import dataclass
from pathlib import Path

from .exposure_ledger import EventLedger, canonical_event_bytes
from .hypothesis_workflow import HypothesisSpec, workflow_ledger
from .metric_definitions import MetricDefinition

VERSION = "shadow-zoo-research-memory-v1"
RECEIPT_VERSION = "shadow-zoo-research-memory-receipt-v1"
EVENT_TYPE = "research_memory"
IMPLEMENTATION_STATES = {"not_started", "reviewed", "runnable", "implementation_failure"}
EVIDENCE_STATES = {
    "unevaluated", "development_observed", "confirmation_supported",
    "confirmation_not_supported", "inconclusive",
}
HYPOTHESIS_STATES = {"active", "revised", "withdrawn"}


class ResearchMemoryError(ValueError):
    """Stable rejection code without private input in error messages."""

    def __init__(self, code: str):
        self.code = code
        super().__init__(code)


def _require(condition, code):
    if not condition:
        raise ResearchMemoryError(code)


def _fields(value, fields, code="fields_differ"):
    _require(type(value) is dict and set(value) == set(fields), code)


def _text(value):
    _require(type(value) is str and bool(value.strip()) and "\x00" not in value, "invalid_text")


def _sha(value):
    _require(type(value) is str and len(value) == 64
             and all(c in "0123456789abcdef" for c in value), "invalid_sha256")


def _number(value):
    _require(type(value) in (int, float) and math.isfinite(value), "invalid_number")


def _raw(value):
    # Use the common finite-native-JSON validation, including cycles and integer limits.
    wrapper = {"schema_version": "shadow-zoo-ledger-event-v1", "event_id": "capture",
               "event_type": EVENT_TYPE, "actor": "capture", "origin": "self_report",
               "previous_hash": None, "recorded_at_utc": "2026-10-19T00:00:00Z",
               "payload": value}
    captured = json.loads(canonical_event_bytes(wrapper))["payload"]
    return json.dumps(captured, sort_keys=True, ensure_ascii=False,
                      separators=(",", ":"), allow_nan=False).encode()


def digest(value: dict) -> str:
    """SHA256 of the canonical native-JSON object used by this contract."""
    return hashlib.sha256(_raw(value)).hexdigest()


def _ref(value):
    _fields(value, {"path", "sha256", "bytes"}, "invalid_reference")
    _text(value["path"])
    _require(not value["path"].startswith("/") and "\\" not in value["path"]
             and all(p not in ("", ".", "..") for p in value["path"].split("/")),
             "unsafe_reference")
    _sha(value["sha256"])
    _require(type(value["bytes"]) is int and value["bytes"] >= 0, "invalid_reference_size")


def _references(value):
    if type(value) is dict:
        if set(value) == {"path", "sha256", "bytes"}:
            _ref(value)
            yield value
        else:
            for item in value.values():
                yield from _references(item)
    elif type(value) is list:
        for item in value:
            yield from _references(item)


def _json(content):
    def pairs(items):
        out = {}
        for key, value in items:
            _require(key not in out, "duplicate_json_key")
            out[key] = value
        return out
    try:
        value = json.loads(content, object_pairs_hook=pairs)
    except (ValueError, UnicodeError, TypeError):
        raise ResearchMemoryError("invalid_receipt_json") from None
    _require(type(value) is dict, "invalid_receipt_json")
    _raw(value)
    return value


def _receipt(value):
    _fields(value, {"schema_version", "kind", "actor", "hypothesis_id", "data_sha256",
                    "subject_event_sha256", "evidence_ref"}, "invalid_receipt_fields")
    _require(value["schema_version"] == RECEIPT_VERSION, "unknown_receipt_version")
    for field in ("kind", "actor", "hypothesis_id"):
        _text(value[field])
    _sha(value["data_sha256"])
    _sha(value["subject_event_sha256"])
    _ref(value["evidence_ref"])


@dataclass(frozen=True, init=False)
class MemoryEvent:
    """Common envelope plus immutable, hash-verified supporting bytes."""

    _raw: bytes
    _receipts: tuple[bytes, ...]

    def __init__(self, value: dict, *, receipt_contents: dict[str, bytes] | None = None):
        raw = canonical_event_bytes(value)
        envelope = json.loads(raw)
        contents = {} if receipt_contents is None else dict(receipt_contents)
        receipts = []
        expected = {}
        if envelope["event_type"] == EVENT_TYPE:
            _text(envelope["actor"])
            payload = envelope["payload"]
            _fields(payload, {"schema_version", "hypothesis_id", "action", "data", "reason",
                              "supersedes", "falsifier", "receipt_refs"})
            _require(payload["schema_version"] == VERSION, "unknown_memory_version")
            for field in ("hypothesis_id", "action", "reason", "falsifier"):
                _text(payload[field])
            _require(type(payload["data"]) is dict, "invalid_data")
            if payload["supersedes"] is not None:
                _sha(payload["supersedes"])
            _require(type(payload["receipt_refs"]) is list, "invalid_receipt_refs")
            for reference in _references(payload):
                previous = expected.setdefault(reference["path"], reference)
                _require(previous == reference, "conflicting_reference")
            for reference in payload["receipt_refs"]:
                _ref(reference)
                body = _json(self._checked(reference, contents))
                _receipt(body)
                receipts.append(_raw(body))
                child = body["evidence_ref"]
                previous = expected.setdefault(child["path"], child)
                _require(previous == child, "conflicting_reference")
            _require(len({r["path"] for r in payload["receipt_refs"]})
                     == len(payload["receipt_refs"]), "duplicate_receipt")
        _require(set(contents) == set(expected), "reference_contents_differ")
        for reference in expected.values():
            self._checked(reference, contents)
        object.__setattr__(self, "_raw", raw)
        object.__setattr__(self, "_receipts", tuple(receipts))

    @staticmethod
    def _checked(reference, contents):
        content = contents.get(reference["path"])
        _require(type(content) is bytes and len(content) == reference["bytes"],
                 "reference_bytes_differ")
        _require(hashlib.sha256(content).hexdigest() == reference["sha256"],
                 "reference_hash_differs")
        return content

    def as_dict(self) -> dict:
        return json.loads(self._raw)

    @property
    def sha256(self) -> str:
        return hashlib.sha256(self._raw).hexdigest()


def _context(value):
    _fields(value, {"game", "estimand", "role", "source_sha256", "settings_sha256",
                    "query_sha256", "metric_definition", "independent_unit"})
    metric = MetricDefinition(value["metric_definition"]).as_dict()
    _require(digest(value["game"]) == digest(metric["game"]), "metric_game_differs")
    _fields(value["estimand"], {"id", "definition"})
    for item in value["estimand"].values():
        _text(item)
    _require(value["role"] in ("development", "confirmation"), "invalid_evidence_role")
    for key in ("source_sha256", "settings_sha256", "query_sha256"):
        _sha(value[key])
    _fields(value["independent_unit"], {"id", "definition", "support", "lineage_sha256"})
    for key in ("id", "definition"):
        _text(value["independent_unit"][key])
    _sha(value["independent_unit"]["lineage_sha256"])
    support = value["independent_unit"]["support"]
    _require(type(support) is int and support >= 0, "invalid_independent_support")


def _effect(value):
    _fields(value, {"comparison", "scale", "direction", "minimum_effect", "uncertainty_rule"})
    for key in ("comparison", "scale", "uncertainty_rule"):
        _text(value[key])
    _require(value["direction"] in ("larger_is_better", "smaller_is_better"),
             "invalid_effect_direction")
    _number(value["minimum_effect"])
    _require(value["minimum_effect"] >= 0, "invalid_minimum_effect")


def _one_receipt(event, kind, subject, *, other_actor=False):
    _require(len(event._receipts) == 1, "one_receipt_required")
    body = json.loads(event._receipts[0])
    envelope = event.as_dict()
    payload = envelope["payload"]
    _require(body["kind"] == kind, "receipt_kind_differs")
    _require(body["hypothesis_id"] == payload["hypothesis_id"]
             and body["data_sha256"] == digest(payload["data"])
             and body["subject_event_sha256"] == subject, "receipt_binding_differs")
    if other_actor:
        _require(body["actor"] != envelope["actor"], "independent_review_actor_required")
    return body


@dataclass(frozen=True, init=False)
class MemoryState:
    """Immutable three-axis projection, retaining every event and evidence digest."""

    _raw: bytes

    def __init__(self):
        object.__setattr__(self, "_raw", _raw({"schema_version": VERSION, "head": None,
                                             "events": {}, "registrations": {}, "hypotheses": {}}))

    def as_dict(self) -> dict:
        return json.loads(self._raw)

    @property
    def head(self) -> str | None:
        return self.as_dict()["head"]


def _no_receipt(event):
    _require(not event._receipts, "unexpected_receipt")


def _apply(state, event):
    envelope = event.as_dict()
    p, sha = envelope["payload"], event.sha256
    identity, action, data = p["hypothesis_id"], p["action"], p["data"]
    entries = state["hypotheses"]
    if action == "register":
        _fields(data, {"registration_sha256"})
        _no_receipt(event)
        _require(identity not in entries, "hypothesis_already_registered")
        registration = state["registrations"].get(identity)
        _require(registration is not None and registration["sha256"] == data["registration_sha256"],
                 "workflow_registration_required")
        _require(p["supersedes"] is None, "unexpected_supersedes")
        entries[identity] = {"hypothesis": registration["spec"],
                             "hypothesis_sha256": registration["spec_sha256"],
                             "registration_sha256": registration["sha256"],
                             "hypothesis_status": "active", "implementation_status": "not_started",
                             "evidence_status": "unevaluated",
                             "source_sha256": registration["source"],
                             "settings_sha256": registration["settings"], "evidence": {},
                             "preregistrations": {}, "invalidation_edges": [], "decisions": [],
                             "next_action": {"reason": p["reason"], "execution_condition":
                                             "complete_source_review"}, "history": [sha],
                             "last_event_sha256": sha, "latest_evidence_sha256": None}
        return
    _require(identity in entries, "hypothesis_not_registered")
    entry = entries[identity]
    _require(p["supersedes"] == entry["last_event_sha256"], "supersedes_differs")
    if action == "implementation":
        _fields(data, {"status", "source_sha256", "settings_sha256",
                       "contract_violation", "trace_ref"})
        _require(data["status"] in IMPLEMENTATION_STATES, "invalid_implementation_status")
        _require(data["source_sha256"] == entry["source_sha256"]
                 and data["settings_sha256"] == entry["settings_sha256"], "revision_differs")
        status = data["status"]
        if status == "implementation_failure":
            _require(not any(e["status"] == "retained"
                             and e["data"]["context"]["source_sha256"] == entry["source_sha256"]
                             and e["data"]["context"]["settings_sha256"] == entry["settings_sha256"]
                             for e in entry["evidence"].values()), "evidence_invalidation_required")
            _text(data["contract_violation"])
            _ref(data["trace_ref"])
            _one_receipt(event, "implementation_failure_review", entry["last_event_sha256"],
                         other_actor=True)
        else:
            _require(data["contract_violation"] is None and data["trace_ref"] is None,
                     "unexpected_failure_fields")
            if status in ("reviewed", "runnable"):
                _one_receipt(
                    event, "source_review",
                    digest({"source_sha256": entry["source_sha256"],
                            "settings_sha256": entry["settings_sha256"]}),
                )
            else:
                _no_receipt(event)
            if status == "runnable":
                _require(entry["implementation_status"] == "reviewed", "review_before_runnable")
            if status == "not_started":
                _require(entry["implementation_status"] == "not_started",
                         "revision_required_for_reset")
        entry["implementation_status"] = status
    elif action == "preregister":
        _fields(data, {"context", "effect_contract"})
        _no_receipt(event)
        _context(data["context"])
        _effect(data["effect_contract"])
        _require(data["context"]["role"] == "confirmation", "confirmation_role_required")
        _require(data["context"]["source_sha256"] == entry["source_sha256"]
                 and data["context"]["settings_sha256"] == entry["settings_sha256"],
                 "revision_differs")
        _require(not any(e["data"]["context"]["role"] == "confirmation"
                         and digest(e["data"]["context"]) == digest(data["context"])
                         for e in entry["evidence"].values()), "confirmation_already_observed")
        entry["preregistrations"][sha] = data
    elif action == "observe":
        _fields(data, {"context", "status", "result_ref", "opening_history_refs",
                       "preregistration_sha256", "minimum_effect", "minimum_effect_reason",
                       "effect", "uncertainty"})
        _context(data["context"])
        _require(entry["implementation_status"] == "runnable", "runnable_required")
        context, status = data["context"], data["status"]
        _require(context["source_sha256"] == entry["source_sha256"]
                 and context["settings_sha256"] == entry["settings_sha256"], "revision_differs")
        _require(context["estimand"] == entry["hypothesis"]["estimand"], "estimand_differs")
        _require(digest(context["game"]) == digest(entry["hypothesis"]["game"]),
                 "hypothesis_game_differs")
        _ref(data["result_ref"])
        _require(type(data["opening_history_refs"]) is list, "opening_refs_required")
        for ref in data["opening_history_refs"]:
            _ref(ref)
        _fields(data["uncertainty"], {"lower", "upper", "rule", "reason"})
        if status == "development_observed":
            _require(context["role"] == "development", "development_role_required")
            _require(data["preregistration_sha256"] is None, "unexpected_preregistration")
            _require(data["minimum_effect"] is None, "unexpected_minimum_effect")
            _text(data["minimum_effect_reason"])
            _require(data["effect"] is None and data["uncertainty"]["lower"] is None
                     and data["uncertainty"]["upper"] is None, "unexpected_confirmation_effect")
            _text(data["uncertainty"]["rule"])
            _text(data["uncertainty"]["reason"])
            _one_receipt(event, "development_result", entry["last_event_sha256"])
        else:
            _require(status in EVIDENCE_STATES - {"unevaluated", "development_observed"},
                     "invalid_evidence_status")
            _require(context["role"] == "confirmation", "confirmation_role_required")
            _require(context["independent_unit"]["support"] > 0, "confirmation_support_required")
            prereg = entry["preregistrations"].get(data["preregistration_sha256"])
            _require(prereg is not None and digest(prereg["context"]) == digest(context),
                     "preregistration_differs")
            _require(data["opening_history_refs"], "confirmation_opening_refs_required")
            effect = prereg["effect_contract"]
            _number(data["minimum_effect"])
            _require(data["minimum_effect"] == effect["minimum_effect"]
                     and data["minimum_effect_reason"] is None, "minimum_effect_contract_differs")
            uncertainty = data["uncertainty"]
            _number(data["effect"])
            for key in ("lower", "upper"):
                _number(uncertainty[key])
            _require(uncertainty["lower"] <= data["effect"] <= uncertainty["upper"],
                     "invalid_uncertainty_interval")
            _require(uncertainty["rule"] == effect["uncertainty_rule"]
                     and uncertainty["reason"] is None, "uncertainty_contract_differs")
            lower, upper = uncertainty["lower"], uncertainty["upper"]
            if effect["direction"] == "smaller_is_better":
                lower, upper = -upper, -lower
            expected = ("confirmation_supported" if lower > effect["minimum_effect"] else
                        "confirmation_not_supported" if upper < effect["minimum_effect"] else
                        "inconclusive")
            _require(status == expected, "effect_decision_differs")
            _one_receipt(event, "confirmation_result", data["preregistration_sha256"])
        entry["evidence"][sha] = {"data": data, "status": "retained", "invalidated_reason": None,
                                   "invalidation_event_sha256": None}
        # Scoped state is stored per source/role/metric/query; no cross-context merge exists.
        entry["evidence_status"] = status
        entry["latest_evidence_sha256"] = sha
    elif action == "invalidate":
        _fields(data, {"evidence_sha256", "contract_violation", "trace_ref"})
        _text(data["contract_violation"])
        _ref(data["trace_ref"])
        evidence = entry["evidence"].get(data["evidence_sha256"])
        _require(evidence is not None and evidence["status"] == "retained", "unknown_live_evidence")
        review = _one_receipt(event, "implementation_failure_review", data["evidence_sha256"],
                              other_actor=True)
        original = next(e["envelope"] for e in state["events"].values()
                        if e["sha256"] == data["evidence_sha256"])
        _require(review["actor"] != original["actor"], "original_author_review_forbidden")
        evidence.update(status="invalidated", invalidated_reason=p["reason"],
                        invalidation_event_sha256=sha)
        context = evidence["data"]["context"]
        if (context["source_sha256"], context["settings_sha256"]) == (
                entry["source_sha256"], entry["settings_sha256"]):
            entry["implementation_status"] = "implementation_failure"
        entry["invalidation_edges"].append({"from": sha, "to": data["evidence_sha256"],
                                             "kind": "contract_violation", "reason": p["reason"]})
        # Evidence result/status is historical; invalidation is an additional axis.
    elif action == "source_revision":
        _fields(data, {"source_sha256", "settings_sha256"})
        _no_receipt(event)
        for key in data:
            _sha(data[key])
        _require((data["source_sha256"], data["settings_sha256"]) !=
                 (entry["source_sha256"], entry["settings_sha256"]), "revision_unchanged")
        for evidence_sha, evidence in entry["evidence"].items():
            context = evidence["data"]["context"]
            if (context["source_sha256"], context["settings_sha256"]) != (
                    data["source_sha256"], data["settings_sha256"]):
                entry["invalidation_edges"].append({"from": sha, "to": evidence_sha,
                                                     "kind": "not_applicable_to_revision",
                                                     "reason": p["reason"], "revision": data})
        entry.update(source_sha256=data["source_sha256"], settings_sha256=data["settings_sha256"],
                     implementation_status="not_started", evidence_status="unevaluated",
                     latest_evidence_sha256=None)
    elif action == "decision":
        _fields(data, {"status", "successor_hypothesis_id"})
        _no_receipt(event)
        _require(data["status"] in HYPOTHESIS_STATES, "invalid_hypothesis_status")
        successor = data["successor_hypothesis_id"]
        if data["status"] == "revised":
            _require(successor in state["registrations"] and successor != identity,
                     "new_successor_required")
        elif successor is not None:
            _require(successor in state["registrations"] and successor != identity,
                     "unknown_successor")
        entry["hypothesis_status"] = data["status"]
        entry["decisions"].append({"event_sha256": sha, "actor": envelope["actor"], **p})
    elif action == "defer":
        _fields(data, {"missing_input", "execution_condition"})
        _no_receipt(event)
        for value in data.values():
            _text(value)
        entry["next_action"] = {"reason": p["reason"], **data}
    else:
        raise ResearchMemoryError("unknown_action")
    entry["history"].append(sha)
    entry["last_event_sha256"] = sha


def reduce_event(state: MemoryState, event: MemoryEvent) -> MemoryState:
    """Pure global-stream projection; exact event retries preserve object and head."""
    _require(type(state) is MemoryState and type(event) is MemoryEvent,
             "typed_state_event_required")
    result, envelope = state.as_dict(), event.as_dict()
    previous = result["events"].get(envelope["event_id"])
    if previous is not None:
        _require(previous["sha256"] == event.sha256, "event_id_bytes_conflict")
        return state
    _require(envelope["previous_hash"] == state.head, "global_parent_differs")
    if envelope["event_type"] == "hypothesis_transition":
        p = envelope["payload"]
        if p.get("transition") == "hypothesis_registered":
            spec = HypothesisSpec(p["spec"])
            identity = spec.as_dict()["hypothesis_id"]
            _require(identity == p["hypothesis_id"] and identity not in result["registrations"],
                     "workflow_registration_conflict")
            result["registrations"][identity] = {
                "sha256": event.sha256, "spec": spec.as_dict(), "spec_sha256": spec.sha256,
                "source": p["bindings"]["source_sha256"],
                "settings": p["bindings"]["config_sha256"]}
    elif envelope["event_type"] == EVENT_TYPE:
        _apply(result, event)
    result["events"][envelope["event_id"]] = {"sha256": event.sha256, "envelope": envelope}
    result["head"] = event.sha256
    out = object.__new__(MemoryState)
    object.__setattr__(out, "_raw", _raw(result))
    return out


def load_event(value: dict, *, receipt_root: Path) -> MemoryEvent:
    """Load explicit regular-file references beneath the evaluator's receipt root."""
    envelope = json.loads(canonical_event_bytes(value))
    contents = {}
    if envelope["event_type"] == EVENT_TYPE:
        root = Path(receipt_root).absolute()

        def read(ref):
            _ref(ref)
            path = root / ref["path"]
            _require(not any(p.is_symlink() for p in (path, *path.parents)), "symlink_reference")
            _require(path.resolve().is_relative_to(root.resolve()), "reference_outside_root")
            _require(stat.S_ISREG(path.stat().st_mode), "regular_reference_required")
            content = path.read_bytes()
            previous = contents.setdefault(ref["path"], content)
            _require(previous == content, "reference_changed")
            return content

        for ref in _references(envelope["payload"]):
            read(ref)
        for ref in envelope["payload"].get("receipt_refs", []):
            body = _json(MemoryEvent._checked(ref, contents))
            _receipt(body)
            read(body["evidence_ref"])
    return MemoryEvent(envelope, receipt_contents=contents)


def replay_events(events: tuple[dict, ...], *, receipt_root: Path) -> MemoryState:
    """Project committed common-ledger history; pending leaves are never read here."""
    state = MemoryState()
    for value in events:
        state = reduce_event(state, load_event(value, receipt_root=receipt_root))
    return state


def memory_validator(*, receipt_root: Path):
    """Domain callback; all storage and global head/CAS rules remain in A05."""
    def validate(history, value):
        _require(value["event_type"] == EVENT_TYPE, "unexpected_event_type")
        reduce_event(replay_events(history, receipt_root=receipt_root),
                     load_event(value, receipt_root=receipt_root))
    return validate


def memory_ledger(root: Path, *, receipt_root: Path, validators: dict | None = None,
                  profile: str = "cas", writer_id: str | None = None) -> EventLedger:
    """Opt-in U01+A05 ledger; no second writer, history or method runner is created."""
    registry = {} if validators is None else dict(validators)
    _require(EVENT_TYPE not in registry, "memory_validator_replacement")
    registry[EVENT_TYPE] = memory_validator(receipt_root=receipt_root)
    return workflow_ledger(root, receipt_root=receipt_root, validators=registry,
                           profile=profile, writer_id=writer_id)
