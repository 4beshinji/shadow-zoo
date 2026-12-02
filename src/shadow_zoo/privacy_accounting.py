"""Versioned privacy-event declarations and evidence-gated elementary accounting.

This Cup/Zoo-original integration implements the sums of DR2014 Theorem3.16
and the parent-only condition of Proposition2.1. AppendixB.1 requires DP for
every fixed prior output; individual marginal guarantees do not establish this.
Trusted owner callbacks must review the actual mechanism, source and randomness
against the full history. Hash checks authenticate bytes, not those mathematical
claims. Synthetic callbacks in tests establish only this interface contract.

The ledger is immutable metadata, not a durable execution/exposure transaction
manager. No existing model, runner, fit count or audit is implicitly connected.
RDP conversion, advanced composition and adaptive partition selection are absent.
"""

from __future__ import annotations

import hashlib
import inspect
import json
import marshal
import math
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Callable

from .dp_contract import DPProtocol
from .methods.common.privacy_accounting import compose_epsilon_delta

EVENT_VERSION = "zoo-privacy-event-v1"
LEDGER_VERSION = "zoo-privacy-ledger-v1"
STATE_VERSION = "zoo-dp-state-provenance-v1"
REVIEW_VERSION = "zoo-privacy-evidence-review-v1"
_EVENT_FIELDS = {
    "schema_version",
    "event_id",
    "kind",
    "owner_scope",
    "protocol",
    "fit_parent",
    "state_ref",
    "private_refs",
    "public_refs",
    "profile",
    "accountant",
    "exposure",
    "evidence",
}
_REVIEW_CLAIMS = {
    "owner": "unit_adjacency_owner_scope_verified",
    "mechanism": "uniform_conditional_dp_for_every_fixed_prior_history",
    "postprocessing": "data_independent_kernel_of_parent_dp_state_and_fixed_public_inputs_only",
    "rng": "randomness_valid_for_conditional_joint_claim",
    "disjoint": "fixed_person_disjoint_partition_with_partition_local_joint_DP_verified",
}
Verifier = Callable[[bytes, dict, dict[str, bytes]], dict]


class PrivacyAccountingError(ValueError):
    """A malformed or byte-inconsistent declaration, with a stable error code."""

    def __init__(self, code: str, field: str):
        self.code, self.field = code, field
        super().__init__(f"{code}: {field}")


def _fail(code: str, field: str) -> None:
    raise PrivacyAccountingError(code, field)


def _fields(value: object, keys: set[str], field: str) -> None:
    if type(value) is not dict or set(value) != keys:
        _fail("fields_differ", field)


def _text(value: object, field: str) -> None:
    if type(value) is not str or not value.strip():
        _fail("invalid_text", field)


def _native(value: object, field: str) -> bytes:
    """Capture native JSON once, rejecting custom mappings, cycles and NaN."""

    def capture(item, ancestors):
        if item is None or type(item) in (str, bool, int):
            return item
        if type(item) is float:
            if not math.isfinite(item):
                _fail("nonfinite_json", field)
            return item
        if type(item) not in (dict, list):
            _fail("not_native_json", field)
        if id(item) in ancestors:
            _fail("cyclic_json", field)
        ancestors = ancestors | {id(item)}
        if type(item) is list:
            return [capture(child, ancestors) for child in item]
        if any(type(k) is not str for k in item):
            _fail("nonstring_json_key", field)
        return {k: capture(child, ancestors) for k, child in item.items()}

    captured = capture(value, set())
    return json.dumps(
        captured, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
    ).encode("utf-8")


def _digest(value: object) -> str:
    return hashlib.sha256(_native(value, "fingerprint")).hexdigest()


def _reference(value: object, field: str) -> None:
    _fields(value, {"path", "sha256", "bytes"}, field)
    _text(value["path"], field)
    p = PurePosixPath(value["path"])
    if (
        p.is_absolute()
        or str(p) != value["path"]
        or "\\" in value["path"]
        or "\x00" in value["path"]
        or any(x in (".", "..") for x in p.parts)
    ):
        _fail("unsafe_reference", field)
    if type(value["bytes"]) is not int or value["bytes"] < 0:
        _fail("invalid_reference_size", field)
    s = value["sha256"]
    if type(s) is not str or len(s) != 64 or any(x not in "0123456789abcdef" for x in s):
        _fail("invalid_sha256", field)


def _refs(value: object, field: str) -> None:
    if type(value) is not list:
        _fail("invalid_reference_list", field)
    for r in value:
        _reference(r, field)


def _profile(value: object, field: str) -> None:
    if type(value) is not dict or "kind" not in value:
        _fail("invalid_profile", field)
    if value["kind"] == "epsilon_delta":
        _fields(value, {"kind", "epsilon", "delta"}, field)
        for key in ("epsilon", "delta"):
            n = value[key]
            if type(n) not in (int, float) or (type(n) is float and not math.isfinite(n)) or n < 0:
                _fail("invalid_privacy_value", field + "." + key)
        if value["delta"] >= 1:
            _fail("invalid_delta", field)
    elif value["kind"] in ("rdp", "unknown"):
        keys = (
            {"kind", "description", "profile_ref"}
            if value["kind"] == "rdp"
            else {"kind", "description"}
        )
        _fields(value, keys, field)
        _text(value["description"], field)
        if value["kind"] == "rdp":
            _reference(value["profile_ref"], field + ".profile_ref")
    else:
        _fail("unknown_profile", field)


def _event(value: dict) -> None:
    _fields(value, _EVENT_FIELDS, "event")
    if value["schema_version"] != EVENT_VERSION:
        _fail("unknown_event_version", "event")
    _text(value["event_id"], "event_id")
    if value["kind"] not in ("private_access", "postprocessing"):
        _fail("unknown_event_kind", "kind")
    if value["owner_scope"] is not None:
        _text(value["owner_scope"], "owner_scope")
    if value["protocol"] is not None:
        DPProtocol(value["protocol"])
    if value["fit_parent"] is not None:
        _text(value["fit_parent"], "fit_parent")
    _reference(value["state_ref"], "state_ref")
    for name in ("private_refs", "public_refs"):
        _refs(value[name], name)
    if value["kind"] == "postprocessing":
        if value["fit_parent"] is None or value["private_refs"] or value["profile"] is not None:
            _fail("postprocessing_private_access_or_profile", "event")
    else:
        _profile(value["profile"], "profile")
    accountant = value["accountant"]
    _fields(accountant, {"name", "version", "source_refs"}, "accountant")
    for key in ("name", "version"):
        _text(accountant[key], "accountant." + key)
    _refs(accountant["source_refs"], "accountant.source_refs")
    if not accountant["source_refs"]:
        _fail("accountant_source_missing", "accountant")
    exposure = value["exposure"]
    _fields(exposure, {"status", "transcript_refs"}, "exposure")
    if exposure["status"] not in ("private", "exposed", "unknown"):
        _fail("invalid_exposure", "exposure")
    _refs(exposure["transcript_refs"], "exposure.transcript_refs")
    if exposure["status"] == "exposed" and not exposure["transcript_refs"]:
        _fail("exposed_transcript_missing", "exposure")
    _fields(value["evidence"], {"owner", "mechanism", "rng"}, "evidence")
    for name, r in value["evidence"].items():
        if r is not None:
            _reference(r, "evidence." + name)


@dataclass(frozen=True, init=False)
class PrivacyEvent:
    """Immutable declaration; constructing it does not authenticate DP evidence."""

    _json: bytes

    def __init__(self, value: dict):
        captured = _native(value, "event")
        _event(json.loads(captured))
        object.__setattr__(self, "_json", captured)

    def as_dict(self) -> dict:
        return json.loads(self._json)

    @property
    def sha256(self) -> str:
        return hashlib.sha256(self._json).hexdigest()


@dataclass(frozen=True, init=False)
class PrivacyLedger:
    """Ordered immutable event manifest, with new events producing a new ledger."""

    _events: tuple[PrivacyEvent, ...]

    def __init__(self, events: tuple[PrivacyEvent, ...] = ()):
        if type(events) is not tuple or any(type(e) is not PrivacyEvent for e in events):
            _fail("invalid_ledger_events", "ledger")
        prior = {}
        for event in events:
            e = event.as_dict()
            if e["event_id"] in prior:
                _fail("duplicate_event_id", "event_id")
            parent = e["fit_parent"]
            if parent is not None and parent not in prior:
                _fail("parent_not_prior", "fit_parent")
            if e["kind"] == "postprocessing":
                p = prior[parent]
                if (
                    e["state_ref"] != p["state_ref"]
                    or e["protocol"] != p["protocol"]
                    or e["owner_scope"] != p["owner_scope"]
                ):
                    _fail("postprocessing_parent_differs", "fit_parent")
            prior[e["event_id"]] = e
        object.__setattr__(self, "_events", events)

    @classmethod
    def from_dict(cls, value: dict) -> PrivacyLedger:
        captured = json.loads(_native(value, "ledger"))
        _fields(captured, {"schema_version", "events"}, "ledger")
        if captured["schema_version"] != LEDGER_VERSION:
            _fail("unknown_ledger_version", "ledger")
        if type(captured["events"]) is not list:
            _fail("invalid_ledger_events", "ledger")
        return cls(tuple(PrivacyEvent(e) for e in captured["events"]))

    def append(self, event: PrivacyEvent) -> PrivacyLedger:
        return PrivacyLedger(self._events + (event,))

    def as_dict(self) -> dict:
        return {"schema_version": LEDGER_VERSION, "events": [e.as_dict() for e in self._events]}

    @property
    def sha256(self) -> str:
        return _digest(self.as_dict())


Ledger = PrivacyLedger


def _read(root: Path, r: dict, field: str) -> bytes:
    _reference(r, field)
    p = root / r["path"]
    if not p.resolve().is_relative_to(root) or not p.is_file():
        _fail("reference_unavailable", field)
    for current in (p, *p.parents):
        if current == root:
            break
        if current.is_symlink():
            _fail("symlink_reference", field)
    try:
        content = p.read_bytes()
    except OSError as error:
        raise PrivacyAccountingError("reference_unavailable", field) from error
    if len(content) != r["bytes"] or hashlib.sha256(content).hexdigest() != r["sha256"]:
        _fail("reference_bytes_differ", field)
    return content


def _pairs(items):
    result = {}
    for k, v in items:
        if k in result:
            _fail("duplicate_json_key", k)
        result[k] = v
    return result


def _state(content: bytes, event: dict) -> dict:
    try:
        state = json.loads(
            content,
            object_pairs_hook=_pairs,
            parse_constant=lambda _: _fail("nonfinite_json", "state"),
        )
    except (ValueError, UnicodeError) as error:
        if isinstance(error, PrivacyAccountingError):
            raise
        raise PrivacyAccountingError("invalid_state_json", "state") from error
    _native(state, "state")
    _fields(
        state,
        {
            "schema_version",
            "event_id",
            "protocol_sha256",
            "formal_privacy_guarantee",
            "public_state_refs",
            "private_state_refs",
            "retained_raw_state_refs",
        },
        "state",
    )
    if state["schema_version"] != STATE_VERSION:
        _fail("unknown_state_version", "state")
    if state["formal_privacy_guarantee"] is None or state["retained_raw_state_refs"] != []:
        _fail("raw_or_nonformal_state", "state")
    expected = None if event["protocol"] is None else DPProtocol(event["protocol"]).sha256
    if state["event_id"] != event["event_id"] or state["protocol_sha256"] != expected:
        _fail("state_event_binding_differs", "state")
    _profile(state["formal_privacy_guarantee"], "state.formal_privacy_guarantee")
    if state["formal_privacy_guarantee"] != event["profile"]:
        _fail("state_profile_differs", "state")
    for name in ("public_state_refs", "private_state_refs"):
        _refs(state[name], "state." + name)
    if not state["public_state_refs"] and not state["private_state_refs"]:
        _fail("state_payload_missing", "state")
    return state


def _review(
    role: str,
    r: dict | None,
    root: Path,
    context: dict,
    blobs: dict[str, bytes],
    verifiers: dict[str, Verifier],
) -> dict:
    if r is None:
        return {"status": "unknown", "reason": "evidence_missing", "role": role}
    content = _read(root, r, "evidence." + role)
    if role not in verifiers:
        return {
            "status": "unknown",
            "reason": "trusted_review_missing",
            "role": role,
            "reference_verified": True,
        }
    callback = verifiers[role]
    if not inspect.isfunction(callback):
        _fail("reviewer_must_be_explicit_python_function", role)
    source = inspect.getsourcefile(callback)
    if source is None or not Path(source).is_file():
        _fail("reviewer_source_unavailable", role)
    identity = {
        "module": callback.__module__,
        "qualname": callback.__qualname__,
        "source_file_sha256": hashlib.sha256(Path(source).read_bytes()).hexdigest(),
        "code_sha256": hashlib.sha256(marshal.dumps(callback.__code__)).hexdigest(),
    }
    request = {
        **context,
        "review_role": role,
        "evidence_ref": r,
        "required_claim": _REVIEW_CLAIMS[role],
        "reviewer_identity": identity,
    }
    captured = _native(request, "review_context")
    # These are fresh copies; no hook can rewrite the ledger or another hook's view.
    answer = callback(content, json.loads(captured), dict(blobs))
    answer = json.loads(_native(answer, "review_result"))
    _fields(
        answer,
        {
            "schema_version",
            "role",
            "artifact_sha256",
            "context_sha256",
            "status",
            "claim",
            "reason",
        },
        "review_result",
    )
    if (
        answer["schema_version"] != REVIEW_VERSION
        or answer["role"] != role
        or answer["artifact_sha256"] != r["sha256"]
        or answer["context_sha256"] != hashlib.sha256(captured).hexdigest()
    ):
        _fail("review_not_bound", role)
    if answer["status"] not in ("verified", "unknown", "unsupported"):
        _fail("invalid_review_status", role)
    _text(answer["reason"], "review.reason")
    if answer["status"] == "verified" and answer["claim"] != _REVIEW_CLAIMS[role]:
        _fail("review_claim_differs", role)
    return {**answer, "reviewer_identity": identity, "reference_verified": True}


def _scope(e: dict, *, parallel: bool) -> dict | None:
    p = e["protocol"]
    if (
        p is None
        or e["owner_scope"] is None
        or e["owner_scope"].casefold().strip() in {"unknown", "not_established", "not_applicable"}
    ):
        return None
    s = {"privacy_unit": p["privacy_unit"], "adjacency": p["adjacency"]}
    if not parallel:
        s.update(owner_scope=e["owner_scope"], protected_source_scope=p["protected_source_scope"])
    return s


def _compose(
    ledger: PrivacyLedger,
    root: Path,
    verifiers: dict[str, Verifier] | None,
    *,
    parallel: bool,
    disjoint_evidence: dict | None,
) -> dict:
    if type(ledger) is not PrivacyLedger:
        _fail("invalid_ledger", "ledger")
    if verifiers is None:
        verifiers = {}
    if type(verifiers) is not dict or set(verifiers) - set(_REVIEW_CLAIMS):
        _fail("unknown_verifier_role", "verifiers")
    verifiers = dict(verifiers)
    root = Path(root).resolve()
    events = ledger.as_dict()["events"]
    rule = "fixed_disjoint_parallel_basic" if parallel else "same_scope_basic"
    checks, reasons, groups, states, validated, all_blobs = [], [], {}, {}, {}, {}
    scope = None
    unsupported = False
    for i, e in enumerate(events):
        event_id = e["event_id"]
        blobs = {"state": _read(root, e["state_ref"], "state_ref")}
        lists = {
            "private": e["private_refs"],
            "public": e["public_refs"],
            "accountant_source": e["accountant"]["source_refs"],
            "transcript": e["exposure"]["transcript_refs"],
        }
        p = e["protocol"]
        if p is not None:
            lists["protocol_claim_evidence"] = p["claim"]["evidence_refs"]
            lists["protocol_event_definition"] = [p["event"]["definition_ref"]]
            lists["protocol_binding_artifacts"] = [
                binding["artifact"]
                for binding in p["bindings"].values()
                if binding["artifact"] is not None
            ]
            lists["protected_source"] = [p["protected_source_scope"][side] for side in ("D0", "D1")]
            lists["fixed_public_inputs"] = [
                r for public in p["public_inputs"].values() for r in public.values()
            ]
        if e["kind"] == "private_access":
            state = _state(blobs["state"], e)
            states[event_id] = state
            if e["profile"]["kind"] == "rdp":
                lists["unsupported_rdp_profile"] = [e["profile"]["profile_ref"]]
            lists["dp_public_state"] = state["public_state_refs"]
            lists["dp_private_state"] = state["private_state_refs"]
        else:
            # Constructor required this exact state ref and protocol on a prior parent.
            state = states[e["fit_parent"]]
            states[event_id] = state
            lists["dp_public_state"] = state["public_state_refs"]
            lists["dp_private_state"] = state["private_state_refs"]
        for name, refs in lists.items():
            for j, r in enumerate(refs):
                blobs[f"{name}:{j}"] = _read(root, r, name)
        context = {
            "schema_version": LEDGER_VERSION,
            "rule": rule,
            "ledger_sha256": ledger.sha256,
            "event": e,
            "prior_events": events[:i],
            "state_provenance": state,
            "materialized_sha256": {k: hashlib.sha256(v).hexdigest() for k, v in blobs.items()},
        }
        results = {}
        for role in ("owner", "mechanism", "rng"):
            review_role = (
                "postprocessing" if role == "mechanism" and e["kind"] == "postprocessing" else role
            )
            results[role] = _review(
                review_role, e["evidence"][role], root, context, blobs, verifiers
            )
        event_reasons = [
            f"{role}:{r['reason']}" for role, r in results.items() if r["status"] != "verified"
        ]
        unsupported |= any(r["status"] == "unsupported" for r in results.values())
        if _scope(e, parallel=parallel) is None:
            event_reasons.append("scope_unknown")
        elif scope is None:
            scope = _scope(e, parallel=parallel)
        elif _scope(e, parallel=parallel) != scope:
            event_reasons.append("heterogeneous_scope_unit_or_adjacency")
            unsupported = True
        if e["exposure"]["status"] == "unknown":
            event_reasons.append("exposure_unknown")
        if e["kind"] == "private_access":
            profile = e["profile"]
            if profile["kind"] != "epsilon_delta":
                event_reasons.append("profile_" + profile["kind"])
                unsupported |= profile["kind"] == "rdp"
            elif p is None or p["claim"]["kind"] != "declared_formal_upper_bound":
                event_reasons.append("protocol_formal_claim_unknown")
            elif (
                p["claim"]["epsilon"] != profile["epsilon"]
                or p["claim"]["delta"] != profile["delta"]
            ):
                _fail("protocol_profile_differs", event_id)
            if p is not None and p["claim"]["unknown_reasons"]:
                event_reasons.append("protocol_claim_has_unknown_reasons")
            if profile["kind"] == "epsilon_delta":
                key = e["owner_scope"] if parallel else "all"
                group_scope = _scope(e, parallel=False)
                group = groups.setdefault(key, {"costs": [], "scope": group_scope, "event_ids": []})
                if group["scope"] != group_scope:
                    event_reasons.append("same_partition_scope_differs")
                    unsupported = True
                group["costs"].append((profile["epsilon"], profile["delta"]))
                group["event_ids"].append(event_id)
        elif not validated[e["fit_parent"]]:
            event_reasons.append("parent_not_validated")
        validated[event_id] = not event_reasons
        checks.append(
            {
                "event_id": event_id,
                "kind": e["kind"],
                "reviews": results,
                "status": "validated_contract" if not event_reasons else "unresolved",
                "reasons": event_reasons,
            }
        )
        reasons.extend(f"{event_id}:{x}" for x in event_reasons)
        all_blobs.update({f"{event_id}:{k}": v for k, v in blobs.items()})
    disjoint_result = None
    if parallel:
        group_context = {
            "schema_version": LEDGER_VERSION,
            "rule": rule,
            "ledger_sha256": ledger.sha256,
            "events": events,
            "partitions": [
                {"owner_scope": key, "scope": g["scope"], "event_ids": g["event_ids"]}
                for key, g in groups.items()
            ],
            "materialized_sha256": {k: hashlib.sha256(v).hexdigest() for k, v in all_blobs.items()},
        }
        disjoint_result = _review(
            "disjoint", disjoint_evidence, root, group_context, all_blobs, verifiers
        )
        if disjoint_result["status"] != "verified":
            reasons.append("parallel:" + disjoint_result["reason"])
            unsupported |= disjoint_result["status"] == "unsupported"
    if not events or not groups:
        reasons.append("no_supported_private_access_events")
    result = {
        "schema_version": "zoo-privacy-composition-v1",
        "rule": rule,
        "ledger_sha256": ledger.sha256,
        "status": "unsupported" if unsupported else "unknown",
        "epsilon": None,
        "delta": None,
        "reasons": reasons,
        "scope": scope,
        "cost_event_ids": [e["event_id"] for e in events if e["kind"] == "private_access"],
        "postprocessing_event_ids": [
            e["event_id"] for e in events if e["kind"] == "postprocessing"
        ],
        "event_checks": checks,
        "disjoint_review": disjoint_result,
        "authority": "conditional bound given trusted owner reviews; byte checks do not certify DP",
    }
    if reasons:
        return result
    result.update(compose_epsilon_delta([g["costs"] for g in groups.values()]))
    return result


def compose_basic(
    ledger: PrivacyLedger, root: Path, *, verifiers: dict[str, Verifier] | None = None
) -> dict:
    """Sum all private accesses on one owner/unit/adjacency scope, conservatively.

    All events, including unexposed fits, are counted. Bound output requires an
    owner, conditional-mechanism and RNG review for each event; parent-only
    postprocessing also needs its source/RNG reviews. Missing proof returns
    unknown, never a numeric zero. Malformed or altered actual artifacts raise.
    Binary64 outputs round upward from exact represented input values; delta
    bounds rounding to one produce an explicitly vacuous bound with delta one.
    """
    return _compose(ledger, root, verifiers, parallel=False, disjoint_evidence=None)


def compose_parallel(
    ledger: PrivacyLedger,
    root: Path,
    *,
    disjoint_evidence: dict | None,
    verifiers: dict[str, Verifier] | None = None,
) -> dict:
    """Sum within owner partitions, then max across reviewed fixed disjoint people.

    A trusted disjoint review must establish actual nonintersecting people and
    protected units, fixed partitioning compatible with adjacency, and the
    conditional joint mechanism/RNG requirements, including absence of hidden
    cross-partition private-state/noise channels. The review covers every actual
    source/state blob in the joint ledger, not just nonintersection of IDs.
    A self-declared partition or
    different owner IDs do not prove disjointness. Intersecting/unknown scopes
    are unsupported/unknown, with no max or zero-cost inference.
    """
    return _compose(ledger, root, verifiers, parallel=True, disjoint_evidence=disjoint_evidence)
