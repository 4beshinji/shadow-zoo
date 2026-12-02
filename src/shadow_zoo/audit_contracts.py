"""Strict metadata contracts for source-bound review declarations.

This Zoo-original validator checks structure and reviewer declarations. It does
not authenticate the reviewer, establish scientific truth, or read primary-source
artifacts. Offline primary-byte verification is a separate responsibility.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date

V1 = "method-connection-audit-v1"
V2 = "method-connection-audit-v2"
CLAIM_SCOPES = frozenset(
    {"paper_pipeline_reproduction", "estimator_adaptation", "project_original"}
)
ACCEPTED_VERDICTS = frozenset(
    {"first_party_original", "conforms_to_declared_contract", "documented_adaptation"}
)
SEMANTIC_ITEMS = (
    "game",
    "inputs",
    "schema_role",
    "preprocessing",
    "fit_sample_predict",
    "scale",
    "ties",
    "fallback",
    "dependencies",
    "differences",
)


def _object(value: object, fields: set[str], label: str) -> dict:
    if type(value) is not dict or set(value) != fields:
        raise ValueError(f"Invalid {label} fields")
    return value


def _text(value: object, label: str) -> str:
    if not isinstance(value, str) or not value.strip() or value != value.strip():
        raise ValueError(f"Invalid {label}: nonempty canonical text required")
    return value


def _optional_text(value: object, label: str) -> str | None:
    return None if value is None else _text(value, label)


def _choice(value: object, choices: set | frozenset, label: str) -> str:
    value = _text(value, label)
    if value not in choices:
        raise ValueError(f"Unsupported {label}: {value}")
    return value


def _list(value: object, label: str, *, nonempty: bool = True) -> list:
    if type(value) is not list or nonempty and not value:
        raise ValueError(f"Invalid {label}: explicit list required")
    return value


def _texts(value: object, label: str, *, nonempty: bool = True) -> tuple[str, ...]:
    result = tuple(_text(v, label) for v in _list(value, label, nonempty=nonempty))
    if len(set(result)) != len(result):
        raise ValueError(f"Duplicate {label}")
    return result


def _sha(value: object, label: str) -> str:
    if not isinstance(value, str) or re.fullmatch(r"[0-9a-f]{64}", value) is None:
        raise ValueError(f"Invalid {label}: lowercase SHA-256 required")
    return value


def _path(value: object) -> str:
    value = _text(value, "source path")
    if (
        value.startswith("/")
        or "\\" in value
        or "\x00" in value
        or ":" in value
        or any(part in {"", ".", ".."} for part in value.split("/"))
    ):
        raise ValueError("Source path must be a canonical relative POSIX path")
    return value


def _symbol(value: object) -> tuple[str, str]:
    value = _object(value, {"path", "symbol"}, "implementation locator")
    return _path(value["path"]), _text(value["symbol"], "implementation symbol")


def _symbols(value: object, label: str, *, nonempty: bool = True) -> tuple[tuple[str, str], ...]:
    result = tuple(_symbol(v) for v in _list(value, label, nonempty=nonempty))
    if len(set(result)) != len(result):
        raise ValueError(f"Duplicate {label}")
    return result


@dataclass(frozen=True)
class PrimaryReference:
    reference_id: str
    kind: str
    sha256: str | None
    locations: tuple[str, ...]
    acquisition_status: str
    artifact_status: str
    artifact_evidence_ref: str | None


@dataclass(frozen=True)
class SemanticComparison:
    item: str
    status: str
    finding: str | None
    reason: str | None
    references: tuple[tuple[str, str], ...]
    implementations: tuple[tuple[str, str], ...]


@dataclass(frozen=True)
class ReviewContract:
    review_id: str
    parent_review_id: str | None
    claim_scope: str
    verdict: str
    comparison_status: str
    references: tuple[PrimaryReference, ...]
    semantic_items: tuple[SemanticComparison, ...]
    runtime_sources: tuple[tuple[str, str], ...]
    dynamic_required: bool
    dynamic_status: str
    dynamic_evidence: tuple[str, ...]


@dataclass(frozen=True)
class SettingBinding:
    contract_sha256: str
    review_ids: tuple[str, ...]


@dataclass(frozen=True)
class AuditDocumentV2:
    methods: tuple[tuple[str, SettingBinding], ...]
    reviews: tuple[tuple[str, ReviewContract], ...]


def _reference(value: object) -> PrimaryReference:
    if type(value) is not dict:
        raise ValueError("Primary reference must be a mapping")
    common = {
        "reference_id",
        "kind",
        "locator",
        "sha256",
        "acquisition_status",
        "artifact_integrity",
    }
    kind = _choice(
        value.get("kind"), {"paper", "original_implementation", "original_spec"}, "reference kind"
    )
    extra = {
        "paper": {"version", "sections", "equations", "equations_reason"},
        "original_implementation": {"commit", "path", "symbol"},
        "original_spec": {"spec_id", "revision", "sections", "symbols"},
    }[kind]
    value = _object(value, common | extra, "primary reference")
    identifier = _text(value["reference_id"], "reference ID")
    _text(value["locator"], "reference locator")
    acquired = _choice(
        value["acquisition_status"], {"acquired", "unverified"}, "acquisition status"
    )
    digest = _sha(value["sha256"], "reference hash") if value["sha256"] is not None else None
    if acquired == "acquired" and digest is None:
        raise ValueError("Acquired reference requires its hash")
    integrity = _object(
        value["artifact_integrity"], {"status", "evidence_ref", "reason"}, "artifact integrity"
    )
    artifact_status = _choice(
        integrity["status"], {"verified", "unverified"}, "artifact integrity status"
    )
    evidence = _optional_text(integrity["evidence_ref"], "artifact evidence")
    _text(integrity["reason"], "artifact status reason")
    if artifact_status == "verified" and (evidence is None or acquired != "acquired"):
        raise ValueError("Declared verified artifact requires acquisition and evidence reference")
    if kind == "paper":
        _text(value["version"], "paper version")
        sections = _texts(value["sections"], "paper sections")
        equations = _texts(value["equations"], "paper equations", nonempty=False)
        equation_reason = _optional_text(value["equations_reason"], "equation reason")
        if not equations and equation_reason is None:
            raise ValueError("Paper without equations requires an explicit reason")
        locations = sections + equations
    elif kind == "original_implementation":
        commit = value["commit"]
        if (
            not isinstance(commit, str)
            or re.fullmatch(r"(?:[0-9a-f]{40}|[0-9a-f]{64})", commit) is None
        ):
            raise ValueError("Original implementation requires a full commit")
        locations = (_path(value["path"]) + ":" + _text(value["symbol"], "original symbol"),)
    else:
        _text(value["spec_id"], "original spec ID")
        _text(value["revision"], "original spec revision")
        locations = _texts(value["sections"], "spec sections") + _texts(
            value["symbols"], "spec symbols"
        )
    return PrimaryReference(
        identifier, kind, digest, locations, acquired, artifact_status, evidence
    )


def _review(identifier: str, value: object) -> ReviewContract:
    value = _object(
        value,
        {
            "review_id",
            "parent_review_id",
            "reviewer",
            "reviewed_on",
            "claim_scope",
            "scope_reason",
            "verdict",
            "comparison_status",
            "primary_references",
            "implementation_symbols",
            "semantics",
            "runtime_sources",
            "dynamic",
        },
        "v2 review",
    )
    if _text(value["review_id"], "review ID") != identifier:
        raise ValueError("Review index key differs from review_id")
    parent = _optional_text(value["parent_review_id"], "parent review ID")
    if parent == identifier:
        raise ValueError("Review cannot name itself as parent")
    _text(value["reviewer"], "reviewer declaration")
    reviewed_on = _text(value["reviewed_on"], "review date")
    try:
        parsed_date = date.fromisoformat(reviewed_on)
    except ValueError:
        raise ValueError("Invalid review date") from None
    if parsed_date.isoformat() != reviewed_on:
        raise ValueError("Review date must be YYYY-MM-DD")
    scope = _choice(value["claim_scope"], CLAIM_SCOPES | {"unknown"}, "claim scope")
    scope_reason = _optional_text(value["scope_reason"], "scope reason")
    verdict = _choice(
        value["verdict"], ACCEPTED_VERDICTS | {"unverified", "repair_required"}, "review verdict"
    )
    if scope == "unknown" and (scope_reason is None or verdict in ACCEPTED_VERDICTS):
        raise ValueError("Unknown claim scope requires a reason and a nonaccepted verdict")
    comparison = _choice(
        value["comparison_status"], {"verified", "unverified"}, "human comparison status"
    )
    references = tuple(
        _reference(v)
        for v in _list(value["primary_references"], "primary references", nonempty=False)
    )
    by_id = {ref.reference_id: ref for ref in references}
    if len(by_id) != len(references):
        raise ValueError("Duplicate primary reference ID")
    symbols = _symbols(value["implementation_symbols"], "implementation symbols")
    sources = []
    for item in _list(value["runtime_sources"], "runtime sources"):
        item = _object(item, {"path", "sha256"}, "runtime source")
        sources.append((_path(item["path"]), _sha(item["sha256"], "source hash")))
    if len({path for path, _ in sources}) != len(sources):
        raise ValueError("Duplicate runtime source path")
    if any(path not in {p for p, _ in sources} for path, _ in symbols):
        raise ValueError("Implementation symbol lacks declared runtime source")
    semantic_map = _object(value["semantics"], set(SEMANTIC_ITEMS), "semantic items")
    semantic_items = []
    for name in SEMANTIC_ITEMS:
        item = _object(
            semantic_map[name],
            {"status", "finding", "reason", "reference_locators", "implementation_locators"},
            "semantic comparison",
        )
        status = _choice(
            item["status"], {"verified", "not_applicable", "unverified"}, "semantic status"
        )
        finding = _optional_text(item["finding"], "comparison finding")
        reason = _optional_text(item["reason"], "comparison reason")
        locators = []
        for locator in _list(item["reference_locators"], "reference locators", nonempty=False):
            locator = _object(locator, {"reference_id", "location"}, "reference locator")
            ref_id = _text(locator["reference_id"], "reference ID")
            location = _text(locator["location"], "reference location")
            if ref_id not in by_id or location not in by_id[ref_id].locations:
                raise ValueError("Semantic reference locator is not declared")
            locators.append((ref_id, location))
        if len(set(locators)) != len(locators):
            raise ValueError("Duplicate semantic reference locator")
        implementations = _symbols(
            item["implementation_locators"], "semantic implementation locators", nonempty=False
        )
        if any(symbol not in symbols for symbol in implementations):
            raise ValueError("Semantic implementation locator is not declared")
        if status in {"verified", "not_applicable"} and (not locators or not implementations):
            raise ValueError("Completed semantic comparison requires both source locators")
        if status == "verified" and finding is None:
            raise ValueError("Verified semantic comparison requires a finding")
        if status in {"not_applicable", "unverified"} and reason is None:
            raise ValueError("Semantic status requires a reason")
        semantic_items.append(
            SemanticComparison(name, status, finding, reason, tuple(locators), implementations)
        )
    dynamic = _object(
        value["dynamic"], {"required", "status", "reason", "evidence_refs"}, "dynamic audit"
    )
    if type(dynamic["required"]) is not bool:
        raise ValueError("Dynamic required must be a bool")
    dynamic_status = _choice(
        dynamic["status"], {"passed", "failed", "unverified", "not_required"}, "dynamic status"
    )
    _text(dynamic["reason"], "dynamic reason")
    evidence = _texts(dynamic["evidence_refs"], "dynamic evidence", nonempty=False)
    if not dynamic["required"] and dynamic_status != "not_required":
        raise ValueError("Unnecessary dynamic audit must declare not_required")
    if dynamic["required"] and dynamic_status == "not_required":
        raise ValueError("Required dynamic audit cannot declare not_required")
    if dynamic_status == "passed" and not evidence:
        raise ValueError("Passed dynamic audit requires evidence references")
    return ReviewContract(
        identifier,
        parent,
        scope,
        verdict,
        comparison,
        references,
        tuple(semantic_items),
        tuple(sources),
        dynamic["required"],
        dynamic_status,
        evidence,
    )


def parse_v2_document(value: object) -> AuditDocumentV2:
    """Parse explicit declarations, including well-formed unapproved catalog drafts."""
    value = _object(value, {"schema_version", "methods", "reviews"}, "v2 document")
    if value["schema_version"] != V2:
        raise ValueError("Unsupported v2 audit schema")
    if type(value["methods"]) is not dict or type(value["reviews"]) is not dict:
        raise ValueError("Method audit indexes must be mappings")
    reviews = tuple(
        (_text(key, "review index key"), _review(key, item))
        for key, item in value["reviews"].items()
    )
    review_map = dict(reviews)
    for identifier, review in reviews:
        visited = {identifier}
        parent = review.parent_review_id
        while parent in review_map:
            if parent in visited:
                raise ValueError("Cyclic parent review history")
            visited.add(parent)
            parent = review_map[parent].parent_review_id
    methods = []
    for key, binding in value["methods"].items():
        _text(key, "method ID")
        binding = _object(binding, {"contract_sha256", "reviews"}, "method binding")
        units = _texts(binding["reviews"], "review units")
        if any(unit not in review_map for unit in units):
            raise ValueError("Method binding references an unknown review ID")
        methods.append(
            (key, SettingBinding(_sha(binding["contract_sha256"], "contract hash"), units))
        )
    return AuditDocumentV2(tuple(methods), reviews)


def require_review(review: ReviewContract) -> None:
    """Require complete declared comparisons; primary artifact bytes remain unchecked."""
    if review.claim_scope not in CLAIM_SCOPES or review.verdict not in ACCEPTED_VERDICTS:
        raise ValueError(f"Review is not admitted: {review.review_id}")
    if review.comparison_status != "verified":
        raise ValueError(f"Human comparison is incomplete: {review.review_id}")
    kinds = {ref.kind for ref in review.references}
    needed = (
        {"original_spec"}
        if review.claim_scope == "project_original"
        else {"paper", "original_implementation"}
    )
    if not needed <= kinds:
        raise ValueError(f"Primary origin references are incomplete: {review.review_id}")
    compared_reference_ids = {
        reference_id for item in review.semantic_items for reference_id, _ in item.references
    }
    compared_kinds = {
        ref.kind for ref in review.references if ref.reference_id in compared_reference_ids
    }
    if not needed <= compared_kinds:
        raise ValueError(f"Primary origin references lack comparison locators: {review.review_id}")
    for ref in review.references:
        if ref.acquisition_status != "acquired" or ref.artifact_status != "verified":
            raise ValueError(f"Primary reference remains unverified: {ref.reference_id}")
    for item in review.semantic_items:
        if item.status == "unverified":
            raise ValueError(f"Unverified semantic item: {item.item}")
    if review.dynamic_required and review.dynamic_status != "passed":
        raise ValueError(f"Required dynamic audit is incomplete: {review.review_id}")
