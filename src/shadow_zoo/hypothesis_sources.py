"""U07-W02 Zoo-original source-card -> canonical HypothesisSpec review requests.

This module is the original mapping specification, not a scientific method or a
paper reproduction. It owns no HypothesisSpec, literature card, artifact reader,
ledger, controller, signer, network acquisition, method approval or score.

The explicit constructor binds a proposed and current U01 HypothesisSpec, U07
LiteratureRegistry, and a closed declaration. Claims distinguish reported_fact,
inference and mechanism_proposal; all are unconfirmed caller declarations.
Nine correspondence items retain original/proposed semantics, source locations,
differences and unknowns. Source uses separate consideration permission from
worker permission. Eligible uses are declarations for downstream checks, never
execution authorization. Research-only content cannot gain attack permission.

Adding external background or changing input/role contracts requires a different
hypothesis ID, parent linkage and a different game ID. Confirmation/evaluator
content, source-role relabeling and post-cutoff information remain a game-change
request, even if a caller writes permitted or renames a role. Missing cards and
original symbols stay visible with actual reasons and next conditions. A new
review request always remains review_pending or input_game_change_required.

verify_primary delegates actual-byte verification to LiteratureRegistry/G03. Its
result is detached, does not certify viewing or semantic comparison, and does
not change the request. These declarations cannot authenticate people, input
rights, historical availability or truthful labels. Independent comparison and
setting-specific MethodAudits remain separate before any method connection.
New requests use new artifacts/plan/source bindings; frozen runs are untouched.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
from dataclasses import dataclass
from datetime import datetime

from . import artifacts
from .audit_sources import ReferenceArtifacts
from .hypothesis_workflow import HypothesisSpec
from .literature_registry import LiteratureRegistry

VERSION = "shadow-zoo-source-review-request-v1"
CORRESPONDENCE = frozenset({
    "estimand", "game", "preprocessing", "formula", "fit_predict_roles",
    "scale", "ties", "fallback", "dependencies",
})
USES = frozenset({"world_design", "attack_fit", "attack_predict"})
MECHANISMS = frozenset({
    "quantization_ties", "missingness_mechanism", "time_window_contrast", "other",
})
DECLARATION_FIELDS = frozenset({
    "mapping_id", "classification", "mechanism_kind", "prediction", "control", "falsifier",
    "cutoff", "correspondence", "claims", "source_uses", "required_sources",
    "audit_starting_points", "next_condition",
})


class SourceMappingError(ValueError):
    """Stable metadata rejection without echoing private source text or paths."""

    def __init__(self, code: str, field: str):
        self.code, self.field = code, field
        super().__init__(f"{code}: {field}")


def _fail(code, field):
    raise SourceMappingError(code, field)


def _fields(v, fields, name):
    if type(v) is not dict or set(v) != set(fields):
        _fail("fields_differ", name)


def _text(v, name):
    if type(v) is not str or not v.strip() or "\x00" in v:
        _fail("invalid_text", name)


def _strings(v, name, *, nonempty=True):
    if type(v) is not list or (nonempty and not v):
        _fail("invalid_list", name)
    for item in v:
        _text(item, name)
    if len(set(v)) != len(v):
        _fail("duplicate_entry", name)


def _sha(v, name):
    if type(v) is not str or re.fullmatch(r"[0-9a-f]{64}", v) is None:
        _fail("invalid_sha256", name)


def _time(v, name):
    _text(v, name)
    try:
        parsed = datetime.fromisoformat(v)
    except ValueError:
        _fail("invalid_timestamp", name)
    if "T" not in v or parsed.tzinfo is None or parsed.utcoffset() is None:
        _fail("timezone_required", name)
    return parsed


def _native(v, seen=frozenset()):
    if v is None or type(v) in (bool, int, str):
        return
    if type(v) is float:
        if not math.isfinite(v):
            _fail("nonfinite_json", "declaration")
        return
    if type(v) not in (list, dict) or id(v) in seen:
        _fail("native_json_required", "declaration")
    seen = seen | {id(v)}
    if type(v) is dict and any(type(k) is not str for k in v):
        _fail("native_json_required", "declaration")
    for item in v.values() if type(v) is dict else v:
        _native(item, seen)


def _snapshot(v):
    try:
        _native(v)
        return artifacts.parse_checked_json(artifacts.json_bytes(v))
    except (ValueError, TypeError, UnicodeError, RecursionError):
        _fail("invalid_json", "declaration")


def _card_location(registry, card_id, locations, name):
    _strings(locations, name, nonempty=card_id is not None)
    if card_id is None:
        if locations:
            _fail("location_without_card", name)
    else:
        card = registry.card(card_id)
        if set(locations) - set(card["sections"]):
            _fail("location_outside_card_scope", name)


def _declaration(spec, registry, d):
    _fields(d, DECLARATION_FIELDS, "declaration")
    for key in ("mapping_id", "prediction", "next_condition"):
        _text(d[key], key)
    if type(d["classification"]) is not str or type(d["mechanism_kind"]) is not str or (
        d["classification"] not in {
        "paper_pipeline_reproduction", "estimator_adaptation", "project_original"
    } or d["mechanism_kind"] not in MECHANISMS
    ):
        _fail("unsupported_classification", "classification")
    if d["control"] != spec["baseline"] or d["falsifier"] != spec["falsifier"]:
        _fail("hypothesis_correspondence_differs", "control_or_falsifier")
    _time(d["cutoff"], "cutoff")
    _strings(d["required_sources"], "required_sources", nonempty=False)
    _fields(d["correspondence"], CORRESPONDENCE, "correspondence")
    for key, row in d["correspondence"].items():
        _fields(row, {"card_id", "locations", "original", "proposed", "difference",
                      "status", "unconfirmed_reason"}, key)
        _card_location(registry, row["card_id"], row["locations"], key)
        _text(row["proposed"], key)
        for field in ("original", "difference", "unconfirmed_reason"):
            if row[field] is not None:
                _text(row[field], key + "." + field)
        if type(row["status"]) is not str or row["status"] not in {
            "unconfirmed", "matching", "adaptation", "project_original"
        }:
            _fail("unsupported_comparison", key)
        if row["status"] == "unconfirmed" and row["unconfirmed_reason"] is None:
            _fail("unknown_reason_required", key)
        if row["status"] == "adaptation" and row["difference"] is None:
            _fail("adaptation_difference_required", key)
        if row["status"] == "matching" and (row["original"] is None or row["card_id"] is None):
            _fail("original_required", key)
        if row["card_id"] is not None and registry.card(row["card_id"])[
            "acquisition_status"
        ] != "imported" and row["status"] != "unconfirmed":
            _fail("source_unconfirmed", key)
        if row["card_id"] is None and row["original"] is not None:
            _fail("original_without_card", key)
    if type(d["claims"]) is not list or not d["claims"]:
        _fail("claims_required", "claims")
    for claim in d["claims"]:
        _fields(claim, {"kind", "text", "card_id", "locations"}, "claim")
        if type(claim["kind"]) is not str or claim["kind"] not in {
            "reported_fact", "inference", "mechanism_proposal"
        }:
            _fail("unsupported_claim_kind", "claim")
        _text(claim["text"], "claim")
        _card_location(registry, claim["card_id"], claim["locations"], "claim.locations")
        if claim["kind"] == "reported_fact" and claim["card_id"] is None:
            _fail("reported_fact_requires_card", "claim")
    if type(d["audit_starting_points"]) is not list or not d["audit_starting_points"]:
        _fail("audit_start_required", "audit_starting_points")
    for point in d["audit_starting_points"]:
        _fields(point, {"card_id", "symbol", "unconfirmed_reason", "next_condition"}, "audit_start")
        _text(point["next_condition"], "audit_start.next_condition")
        if point["card_id"] is not None:
            registry.card(point["card_id"])
        if point["symbol"] is not None:
            _text(point["symbol"], "audit_start.symbol")
            if point["card_id"] is not None and point["symbol"] not in registry.card(
                point["card_id"]
            )["sections"]:
                _fail("symbol_outside_card_scope", "audit_start.symbol")
        if point["symbol"] is None or point["card_id"] is None:
            _text(point["unconfirmed_reason"], "audit_start.unconfirmed_reason")
    if type(d["source_uses"]) is not list:
        _fail("invalid_list", "source_uses")
    ids = []
    for use in d["source_uses"]:
        _fields(use, {"card_id", "allowed_uses", "consideration_permission", "worker_permission",
                      "worker_input", "content_role", "target_contact", "available_at",
                      "external_background", "rights_basis", "next_condition"}, "source_use")
        registry.card(use["card_id"])
        ids.append(use["card_id"])
        _strings(use["allowed_uses"], "allowed_uses")
        if set(use["allowed_uses"]) - USES:
            _fail("unsupported_use", "allowed_uses")
        for name in ("consideration_permission", "worker_permission"):
            if type(use[name]) is not str or use[name] not in {
                "permitted", "unverified", "prohibited"
            }:
                _fail("unsupported_permission", name)
        if type(use["content_role"]) is not str or type(use["target_contact"]) is not str or (
            use["content_role"] not in {
            "public_reference", "development_background", "research_only",
            "confirmation_truth", "evaluator_metadata", "unknown",
        } or use["target_contact"] not in {"none", "current_confirmation", "unknown"}
        ):
            _fail("unsupported_content_role", "source_use")
        if type(use["external_background"]) is not bool:
            _fail("boolean_required", "external_background")
        if use["available_at"] is not None:
            _time(use["available_at"], "available_at")
        for field in ("rights_basis", "next_condition"):
            _text(use[field], field)
        attack = set(use["allowed_uses"]) - {"world_design"}
        if attack or use["worker_input"] is not None:
            _fields(use["worker_input"], {"role", "contract_sha256"}, "worker_input")
            _text(use["worker_input"]["role"], "worker_input.role")
            _sha(use["worker_input"]["contract_sha256"], "worker_input.contract_sha256")
        if use["external_background"] and not attack:
            _fail("background_requires_worker_use", "external_background")
    if len(set(ids)) != len(ids):
        _fail("duplicate_source_use", "source_uses")
    referenced = {x["card_id"] for x in d["claims"] if x["card_id"] is not None}
    referenced |= {x["card_id"] for x in d["correspondence"].values() if x["card_id"] is not None}
    referenced |= {x["card_id"] for x in d["audit_starting_points"] if x["card_id"] is not None}
    if referenced - set(ids):
        _fail("source_use_required", "source_uses")
    if not ids and not d["required_sources"]:
        _fail("missing_source_condition", "required_sources")


def _project(spec, current, registry, d):
    reasons, conditions, permissions = [], [d["next_condition"], *d["required_sources"]], {}
    game_change = False

    def pending(code, card_id=None, *, change=False):
        nonlocal game_change
        reasons.append({"code": code, "card_id": card_id})
        game_change |= change

    new_game = (spec["hypothesis_id"] != current["hypothesis_id"]
                and spec["game"]["id"] != current["game"]["id"]
                and current["hypothesis_id"] in spec["parent_hypothesis_ids"])
    if spec["hypothesis_id"] == current["hypothesis_id"] and spec != current:
        pending("new_hypothesis_id_required", change=True)
    def role_contracts(s):
        return {k: v["contract_sha256"] for k, v in s["roles"].items()}
    if (spec["visible_inputs"] != current["visible_inputs"] or role_contracts(spec) != (
        role_contracts(current)
    )) and not new_game:
        pending("new_input_game_required", change=True)
    visible = {v["role"]: v["contract_sha256"] for v in spec["visible_inputs"]}
    for use in d["source_uses"]:
        identifier = use["card_id"]
        card = registry.card(identifier)
        status = registry.status(identifier)
        conditions.append(use["next_condition"])
        for code in status["pending"]:
            pending(code, identifier)
        if status["pending"]:
            conditions.append(status["next_condition"])
        eligible = set(use["allowed_uses"])
        if status["pending"]:
            eligible.clear()
        if use["consideration_permission"] != "permitted":
            eligible.discard("world_design")
            pending("consideration_permission_pending", identifier)
        if use["worker_permission"] != "permitted":
            eligible -= {"attack_fit", "attack_predict"}
            if set(use["allowed_uses"]) - {"world_design"}:
                pending("worker_permission_pending", identifier)
        restricted = use["content_role"] in {"confirmation_truth", "evaluator_metadata"} or (
            use["target_contact"] == "current_confirmation"
            or card["annotations"].get("target_contact") == "current_confirmation"
        )
        annotated = card["annotations"].get("content_role")
        if annotated is not None and annotated != use["content_role"]:
            restricted = True
            pending("source_role_differs", identifier, change=True)
        if restricted:
            eligible.clear()
            pending("confirmation_or_evaluator_content", identifier, change=True)
        if use["content_role"] == "research_only":
            eligible -= {"attack_fit", "attack_predict"}
            if set(use["allowed_uses"]) - {"world_design"}:
                pending("research_only_not_worker_input", identifier, change=True)
        if (use["content_role"] == "unknown" or use["target_contact"] == "unknown"
                or card["annotations"].get("target_contact") == "unknown"):
            # An explicit source-card unknown cannot be overwritten by a use declaration.
            eligible.clear()
            pending("content_role_unverified", identifier)
        times = [use["available_at"], card["published_at"], card["retrieved_at"]]
        if any(t is None for t in times):
            eligible.clear()
            pending("availability_unverified", identifier)
        elif any(_time(t, "availability") > _time(d["cutoff"], "cutoff") for t in times):
            eligible.clear()
            pending("post_cutoff_information", identifier, change=True)
        worker = use["worker_input"]
        if worker is not None and visible.get(worker["role"]) != worker["contract_sha256"]:
            eligible -= {"attack_fit", "attack_predict"}
            pending("worker_contract_outside_game", identifier, change=True)
        if use["external_background"] and not new_game:
            eligible -= {"attack_fit", "attack_predict"}
            pending("new_input_game_required", identifier, change=True)
        permissions[identifier] = {
            "declared_allowed_uses": list(use["allowed_uses"]), "eligible_uses": sorted(eligible),
            "consideration_permission": use["consideration_permission"],
            "worker_permission": use["worker_permission"], "worker_input": worker,
            "content_role": use["content_role"], "target_contact": use["target_contact"],
            "rights_basis": use["rights_basis"], "worker_input_authorized": False,
        }
    if game_change:
        for permission in permissions.values():
            permission["eligible_uses"] = sorted(
                set(permission["eligible_uses"]) - {"attack_fit", "attack_predict"}
            )
    if d["required_sources"]:
        pending("required_sources_pending")
    pending("independent_mapping_review_required")
    return {"status": "input_game_change_required" if game_change else "review_pending",
            "reasons": reasons, "next_conditions": list(dict.fromkeys(conditions)),
            "card_permissions": permissions, "mapping_comparison_status": "review_pending",
            "method_connection_approved": False, "performance_support": False,
            "worker_input_authorized": False, "claim_verification": "unconfirmed_declaration"}


@dataclass(frozen=True, init=False)
class SourceReviewRequest:
    """Lossless, immutable mapping sidecar; the embedded U01 type stays canonical."""

    _raw: bytes

    def __init__(self, hypothesis_spec: HypothesisSpec, registry: LiteratureRegistry,
                 declaration: dict, *, current_spec: HypothesisSpec):
        if type(hypothesis_spec) is not HypothesisSpec or type(current_spec) is not HypothesisSpec:
            _fail("typed_hypothesis_required", "hypothesis_spec")
        if type(registry) is not LiteratureRegistry:
            _fail("typed_registry_required", "registry")
        registry = LiteratureRegistry(registry.document)
        d = _snapshot(declaration)
        spec, current = hypothesis_spec.as_dict(), current_spec.as_dict()
        _declaration(spec, registry, d)
        value = {"schema_version": VERSION, "hypothesis_spec": spec,
                 "hypothesis_spec_sha256": hypothesis_spec.sha256,
                 "current_hypothesis_spec": current,
                 "current_hypothesis_spec_sha256": current_spec.sha256,
                 "literature_registry": registry.document,
                 "literature_registry_sha256": registry.digest,
                 "declaration": d, **_project(spec, current, registry, d)}
        object.__setattr__(self, "_raw", artifacts.json_bytes(value))

    def as_dict(self) -> dict:
        return json.loads(self._raw)

    @property
    def sha256(self) -> str:
        return hashlib.sha256(self._raw).hexdigest()

    @property
    def hypothesis_spec(self) -> HypothesisSpec:
        return HypothesisSpec(self.as_dict()["hypothesis_spec"])

    @property
    def registry(self) -> LiteratureRegistry:
        return LiteratureRegistry(self.as_dict()["literature_registry"])

    @property
    def card_permissions(self) -> dict:
        return self.as_dict()["card_permissions"]

    def source_card(self, card_id: str) -> dict:
        _text(card_id, "card_id")
        if card_id not in self.card_permissions:
            _fail("source_not_bound_to_request", "card_id")
        return self.registry.card(card_id)

    @classmethod
    def from_dict(cls, value: dict) -> SourceReviewRequest:
        value = _snapshot(value)
        try:
            result = cls(HypothesisSpec(value["hypothesis_spec"]),
                         LiteratureRegistry(value["literature_registry"]), value["declaration"],
                         current_spec=HypothesisSpec(value["current_hypothesis_spec"]))
        except (KeyError, TypeError):
            _fail("invalid_request", "document")
        if artifacts.json_bytes(result.as_dict()) != artifacts.json_bytes(value):
            _fail("derived_binding_differs", "document")
        return result

    def verify_primary(self, store: ReferenceArtifacts) -> dict:
        """Fresh G03 byte checks only; unresolved sources stay visibly pending."""
        if type(store) is not ReferenceArtifacts:
            _fail("typed_reference_store_required", "store")
        registry, evidence, pending = self.registry, {}, {}
        for card_id in self.card_permissions:
            status = registry.status(card_id)
            if status["pending"]:
                pending[card_id] = status
            else:
                evidence[card_id] = registry.verify_primary(card_id, store)
        return {"request_sha256": self.sha256, "per_card": evidence, "pending_sources": pending,
                "all_sources_verified": bool(evidence) and not pending and not (
                    self.as_dict()["declaration"]["required_sources"]),
                "human_comparison_verified": False, "method_connection_approved": False,
                "performance_support": False, "issuer_authenticated": False}
