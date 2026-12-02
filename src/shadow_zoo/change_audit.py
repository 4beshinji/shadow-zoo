"""Zoo-original pending review requests; no reviewer or admission controller.

ChangeRecord owns comparison semantics, audit_contracts owns v2 declarations,
MethodAudits owns contract hashes, and artifacts owns actual byte verification.
The explicit source roster is not an inferred complete dependency graph, nor are
caller-supplied provenance declarations authenticated by this producer.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType

from . import artifacts
from .audit_contracts import (
    CLAIM_SCOPES,
    SEMANTIC_ITEMS,
    V2,
    _choice,
    _object,
    _path,
    _reference,
    _text,
    parse_v2_document,
)
from .change_protocol import ROLES, ChangeRecord, _bytes, plan_contrast
from .method_audit import contract_hash

VERSION = "shadow-zoo-change-review-request-v1"
CHECKLISTS = MappingProxyType(
    {
        "feature": ("column_roles", "NA_policy", "fit_statistics_sources"),
        "objective": ("objective_formula", "label_roles", "weights"),
        "algorithm": ("primary_origin", "original_implementation", "algorithm_formula"),
        "composition": ("components", "checkpoints", "router", "selection_history"),
    }
)
COMMON_ITEMS = (
    "runtime_source_closure",
    "backend_services",
    "backend_helper_bytes",
    "backend_collector",
    "environment_record",
    "implementation_vs_performance_failure",
)
_SETTING_FIELDS = {
    "setting_id",
    "arm",
    "side",
    "contract",
    "source_path",
    "runtime_sources",
    "implementation_symbols",
    "environment",
    "backend",
    "claim_scope",
    "primary_references",
    "origin_gaps",
    "trained_artifacts",
    "dynamic",
}


class ChangeAuditError(ValueError):
    """Stable field-level metadata rejection without private values or paths."""

    def __init__(self, code: str):
        self.code = code
        super().__init__(code)


def _fail(code: str) -> None:
    raise ChangeAuditError(code)


def _verified(root: Path, reference: dict) -> dict:
    # The accepted primitive rejects path escape, symlinks, nonregular files and
    # length/hash drift. Never replace it with comparison of caller declarations.
    ref = artifacts.checked_reference(reference)
    artifacts.verified_bytes_once(root, ref)
    return ref


def _gap(value: dict) -> dict:
    _object(value, {"reason", "next_execution_condition"}, "dependency gap")
    for key in value:
        _text(value[key], key)
    return value


def _origins(setting: dict) -> tuple[list[dict], list[dict], list[dict]]:
    if type(setting["primary_references"]) is not list:
        _fail("invalid_primary_references")
    references = setting["primary_references"]
    parsed = [_reference(value) for value in references]
    if len({ref.reference_id for ref in parsed}) != len(parsed):
        _fail("duplicate_primary_reference")
    scope = _choice(setting["claim_scope"], CLAIM_SCOPES, "claim scope")
    required = {
        "original_implementation",
        "original_spec" if scope == "project_original" else "paper",
    }
    gaps = setting["origin_gaps"]
    if type(gaps) is not dict or not set(gaps) <= required:
        _fail("invalid_origin_gaps")
    for gap in gaps.values():
        _gap(gap)
    declared_ready = {
        ref.kind
        for ref in parsed
        if ref.acquisition_status == "acquired" and ref.artifact_status == "verified"
    }
    missing = required - declared_ready
    if missing != set(gaps):
        _fail("missing_origin_reason_and_next_condition")
    # No commit is fabricated from a source SHA when first implementation history
    # is unavailable. original_implementation must satisfy the canonical v2 type.
    pending = [
        {
            "dependency": kind,
            "status": "dependency_missing",
            "evidence_basis": "caller_declaration_not_authenticated",
            **gaps[kind],
        }
        for kind in sorted(missing)
    ]
    # Presence/declared integrity never establish actual material availability.
    # Existing ReferenceArtifacts, outside this request producer, owns that check.
    material = [
        {
            "reference_id": ref.reference_id,
            "declared_acquisition_status": ref.acquisition_status,
            "declared_artifact_status": ref.artifact_status,
            "producer_material_availability": "unknown",
            "reference_bytes_verified": False,
            "reason": "Primary artifact bytes are not read by this request producer.",
            "next_execution_condition": (
                "Verify exact primary bytes with ReferenceArtifacts, then compare sources."
            ),
        }
        for ref in parsed
    ]
    return references, pending, material


def _setting(
    value: dict,
    record: dict,
    root: Path,
    requested_on: str,
) -> tuple[dict, dict]:
    _object(value, _SETTING_FIELDS, "change audit setting")
    identifier = _text(value["setting_id"], "setting ID")
    arm = _choice(value["arm"], {"parent", "child"}, "arm")
    side = _choice(value["side"], set(ROLES), "side")
    component = record[arm]["components"][side]
    if type(value["contract"]) is not dict or not value["contract"]:
        _fail("explicit_method_contract_required")
    # This opt-in contract is passed unchanged to MethodAudits.contract_hash.
    # It must explicitly contain the component's concrete method/settings/interface;
    # optional native-provider metadata remains in the same full contract object.
    contract = value["contract"]
    for field, component_field in (
        ("method", "method_id"),
        ("parameters", "settings"),
        ("interface", "interface"),
    ):
        if field not in contract or _bytes(contract[field]) != _bytes(component[component_field]):
            _fail("component_contract_binding_differs")
    sources = value["runtime_sources"]
    if type(sources) is not list or not sources:
        _fail("explicit_runtime_closure_required")
    verified = [_verified(root, reference) for reference in sources]
    by_path = {ref["path"]: ref for ref in verified}
    if len(by_path) != len(verified):
        _fail("duplicate_runtime_source")
    source_path = _path(value["source_path"])
    if source_path not in by_path or by_path[source_path]["sha256"] != component["source_sha256"]:
        _fail("component_source_binding_differs")
    environment = _verified(root, value["environment"])
    if environment["sha256"] != component["dependency_sha256"]:
        _fail("component_environment_binding_differs")
    backend = _object(value["backend"], {"services", "helper_paths", "collector_paths"}, "backend")
    if type(backend["services"]) is not dict:
        _fail("explicit_backend_services_required")
    for key in ("helper_paths", "collector_paths"):
        paths = backend[key]
        if type(paths) is not list:
            _fail("invalid_backend_source_roster")
        paths = [_path(path) for path in paths]
        if len(set(paths)) != len(paths):
            _fail("invalid_backend_source_roster")
        if any(path not in by_path for path in paths):
            _fail("backend_source_not_in_runtime_closure")
    references, pending, material = _origins(value)
    trained = value["trained_artifacts"]
    if type(trained) is not list:
        _fail("explicit_trained_artifacts_required")
    artifact_ids = set()
    for artifact in trained:
        _object(
            artifact,
            {"artifact_id", "status", "reference", "reason", "next_execution_condition"},
            "trained artifact",
        )
        key = _text(artifact["artifact_id"], "trained artifact ID")
        if key in artifact_ids:
            _fail("duplicate_trained_artifact")
        artifact_ids.add(key)
        status = _choice(
            artifact["status"],
            {"available", "dependency_missing", "not_applicable"},
            "trained artifact status",
        )
        for name in ("reason", "next_execution_condition"):
            _text(artifact[name], name)
        if status == "available":
            _verified(root, artifact["reference"])
        elif artifact["reference"] is not None:
            _fail("unavailable_artifact_has_reference")
        if status == "dependency_missing":
            pending.append(
                {
                    "dependency": key,
                    "status": status,
                    "reason": artifact["reason"],
                    "next_execution_condition": artifact["next_execution_condition"],
                }
            )
    dynamic = _object(value["dynamic"], {"required", "reason"}, "dynamic request")
    if type(dynamic["required"]) is not bool:
        _fail("dynamic_required_must_be_bool")
    _text(dynamic["reason"], "dynamic reason")
    review = {
        "review_id": identifier,
        "parent_review_id": None,
        "reviewer": "unassigned request; no human comparison declared",
        "reviewed_on": requested_on,  # Pending draft date, not a completed human review.
        "claim_scope": value["claim_scope"],
        "scope_reason": None,
        "verdict": "unverified",
        "comparison_status": "unverified",
        "primary_references": references,
        "implementation_symbols": value["implementation_symbols"],
        "semantics": {
            item: {
                "status": "unverified",
                "finding": None,
                "reason": "Human source comparison pending.",
                "reference_locators": [],
                "implementation_locators": [],
            }
            for item in SEMANTIC_ITEMS
        },
        "runtime_sources": [{"path": ref["path"], "sha256": ref["sha256"]} for ref in verified],
        "dynamic": {
            "required": dynamic["required"],
            "status": "unverified" if dynamic["required"] else "not_required",
            "reason": dynamic["reason"],
            "evidence_refs": [],
        },
    }
    binding = {
        "setting_id": identifier,
        "arm": arm,
        "side": side,
        "contract": value["contract"],
        "contract_sha256": contract_hash(value["contract"]),
        "source_path": source_path,
        "component_sha256": contract_hash(component),
        "runtime_sources": verified,
        "environment": environment,
        "backend": backend,
        "trained_artifacts": trained,
        "dependencies": pending,
        "reference_bytes_verified": False,
        "primary_material": material,
        "source_verification_scope": "declared_files_only_not_inferred_dependency_completeness",
    }
    return binding, review


@dataclass(frozen=True, init=False)
class ReviewRequest:
    """Captured pending request; detached projections cannot alter its bindings."""

    _raw: bytes

    def as_dict(self) -> dict:
        return json.loads(self._raw)

    @property
    def sha256(self) -> str:
        return hashlib.sha256(self._raw).hexdigest()

    def require_current(self, change: ChangeRecord, settings: list[dict], *, root: Path) -> None:
        """Reverify actual bytes and reject reuse after any captured input drift.

        Success establishes only this request's unchanged binding, never review
        approval. Human responses must explicitly identify this request digest.
        """
        data = self.as_dict()
        current = build_review_request(
            change,
            settings,
            root=root,
            request_id=data["request_id"],
            requested_on=data["requested_on"],
        )
        if current._raw != self._raw:
            _fail("review_request_binding_drift")


def build_review_request(
    change: ChangeRecord,
    settings: list[dict],
    *,
    root: Path,
    request_id: str,
    requested_on: str,
) -> ReviewRequest:
    """Create a nonadmitted v2 draft for every explicit concrete setting.

    No source discovery, primary-source acquisition, import of method factories,
    trained-method substitution, event write or accepted verdict occurs here.
    Sources and optional trained artifact bytes are read through the canonical
    verifier. Root permissions are deliberately absent from the portable digest.
    """
    if type(change) is not ChangeRecord:
        _fail("typed_change_record_required")
    _text(request_id, "request ID")
    _text(requested_on, "request date")
    plan = plan_contrast(change)
    data = change.as_dict()
    # Reuse the accepted ChangeRecord finite native-JSON snapshot calculation.
    captured = json.loads(_bytes(settings))
    if type(captured) is not list or not captured:
        _fail("explicit_settings_required")
    bindings, reviews, methods = [], {}, {}
    for setting in captured:
        binding, review = _setting(setting, data, root, requested_on)
        identifier = binding["setting_id"]
        if identifier in reviews:
            _fail("duplicate_setting_id")
        bindings.append(binding)
        reviews[identifier] = review
        methods[identifier] = {
            "contract_sha256": binding["contract_sha256"],
            "reviews": [identifier],
        }
    if {(item["arm"], item["side"]) for item in bindings} != {
        (arm, side) for arm in ("parent", "child") for side in ROLES
    }:
        _fail("all_arm_component_settings_required")
    audit_document = {"schema_version": V2, "methods": methods, "reviews": reviews}
    parse_v2_document(audit_document)
    result = object.__new__(ReviewRequest)
    object.__setattr__(
        result,
        "_raw",
        _bytes(
            {
                "schema_version": VERSION,
                "request_id": request_id,
                "requested_on": requested_on,
                "change_sha256": change.sha256,
                "contrast_plan_sha256": plan.sha256,
                "change": data,
                "status": "review_pending",
                "method_execution_approved": False,
                "checklists": {
                    item["kind"]: list(CHECKLISTS[item["kind"]]) for item in data["changes"]
                },
                "common_comparisons": list(COMMON_ITEMS),
                "settings": bindings,
                "audit_document": audit_document,
                "primary_comparison_completed": False,
                "performance_failure_inferred": False,
                "new_method_identity_inferred": False,
            }
        ),
    )
    return result
