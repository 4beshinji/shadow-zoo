"""Fixed-source v2 admission for the 2026-10-20 finite acceptance fixtures only."""

import hashlib
import json

from shadow_zoo.audit_contracts import SEMANTIC_ITEMS
from shadow_zoo.method_audit import contract_hash

HISTORICAL_PACKAGE_SOURCES_SHA256 = (
    "de658cb38b221f828e91712c7bfd788936e110e71f0b6e01c6c4ab446dec6e2b"
)
# Renewed source review: docs/fixture_review_20261203.md.
PACKAGE_SOURCES_SHA256 = "5ee5f8660f5144c2d30217c1d8314506c2ab9b6be05b3e2852da78c4a9a14338"


def source_inventory(package):
    files = {
        p.relative_to(package).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(package.rglob("*.py"))
    }
    digest = hashlib.sha256(
        json.dumps(files, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    if digest != PACKAGE_SOURCES_SHA256:
        raise ValueError("2026-12-03 fixture source closure changed; renewed review required")
    return [{"path": path, "sha256": sha} for path, sha in files.items()]


def document(contracts, package, *, specification, spec_id, locations, finding):
    files = source_inventory(package)
    reference = {
        "reference_id": "finite-spec",
        "kind": "original_spec",
        "locator": spec_id,
        "sha256": hashlib.sha256(specification).hexdigest(),
        "acquisition_status": "acquired",
        "artifact_integrity": {
            "status": "verified",
            "evidence_ref": spec_id,
            "reason": "Literal finite fixture specification bytes.",
        },
        "spec_id": spec_id,
        "revision": "20261020-v2",
        "sections": ["finite_contract"],
        "symbols": ["fixture"],
    }
    findings = {
        "game": "Finite acceptance fixture; no tournament, clinical or privacy claim.",
        "inputs": "Exactly the visible arrays and declared parameters in the fixture.",
        "schema_role": "Ordered schema, background/release/query roles and task stay explicit.",
        "preprocessing": "Original B-only centering/scaling and feature order are retained.",
        "fit_sample_predict": "Native unchanged calculations; only v2 admission metadata changes.",
        "scale": "Raw native score values are checked by the existing independent assertions.",
        "ties": "Existing native tie and stable ordering rules are retained.",
        "fallback": "Original fallback or refusal stays observable; no algorithm substitution.",
        "dependencies": "Whole package source closure is fixed before fixture execution.",
        "differences": finding,
    }
    review = {
        "review_id": spec_id,
        "parent_review_id": None,
        "reviewer": "2026-10-20 source-bound finite fixture review",
        "reviewed_on": "2026-10-20",
        "claim_scope": "project_original",
        "scope_reason": None,
        "verdict": "first_party_original",
        "comparison_status": "verified",
        "primary_references": [reference],
        "implementation_symbols": locations,
        "semantics": {
            name: {
                "status": "verified",
                "finding": findings[name],
                "reason": None,
                "reference_locators": [
                    {"reference_id": "finite-spec", "location": "finite_contract"}
                ],
                "implementation_locators": locations,
            }
            for name in SEMANTIC_ITEMS
        },
        "runtime_sources": files,
        "dynamic": {
            "required": False,
            "status": "not_required",
            "reason": "Static finite admission; dynamic acceptance results are separate.",
            "evidence_refs": [],
        },
    }
    return {
        "schema_version": "method-connection-audit-v2",
        "methods": {
            key: {"contract_sha256": contract_hash(value), "reviews": [spec_id]}
            for key, value in contracts.items()
        },
        "reviews": {spec_id: review},
    }
