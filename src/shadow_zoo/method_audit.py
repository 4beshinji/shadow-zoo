"""Source-bound static review requirements for external method connections.

The receipt records a reviewer's comparison with a primary specification/source;
it is not a machine proof of scientific correctness. Hash checks detect drift
since that review. Original algorithms and adaptations have distinct verdicts.
"""

from __future__ import annotations

import hashlib
import json
import re
from copy import deepcopy
from pathlib import Path
from typing import TYPE_CHECKING, Iterable

if TYPE_CHECKING:
    from .audit_sources import ReferenceArtifacts

ACCEPTED = frozenset(
    {"first_party_original", "conforms_to_declared_contract", "documented_adaptation"}
)


def _canonical_bytes(value: dict) -> bytes:
    """Preserve the v1 JSON encoding, including default spacing and ASCII escapes."""
    return json.dumps(value, sort_keys=True, allow_nan=False).encode()


def contract_hash(value: dict) -> str:
    return hashlib.sha256(_canonical_bytes(value)).hexdigest()


class MethodAudits:
    """Require a method-specific comparison and verify its implementation closure."""

    def __init__(self, document: dict, root: Path):
        if document.get("schema_version") not in (
            "method-connection-audit-v1",
            "method-connection-audit-v2",
        ):
            raise ValueError("Unsupported method audit schema")
        self._root = Path(root).resolve()
        self._document = deepcopy(document)
        self._methods = self._document["methods"]
        self._reviews = self._document["reviews"]
        if not isinstance(self._methods, dict) or not isinstance(self._reviews, dict):
            raise ValueError("Method audit indexes must be mappings")
        self._v2 = None
        if self._document["schema_version"] == "method-connection-audit-v2":
            from .audit_contracts import parse_v2_document

            self._v2 = parse_v2_document(self._document)
        self._snapshot_bytes = _canonical_bytes(self._document)
        self._digest = hashlib.sha256(self._snapshot_bytes).hexdigest()

    @property
    def root(self) -> Path:
        return self._root

    @property
    def digest(self) -> str:
        return self._digest

    @property
    def document(self) -> dict:
        return deepcopy(self._document)

    @property
    def methods(self) -> dict:
        return deepcopy(self._methods)

    @property
    def reviews(self) -> dict:
        return deepcopy(self._reviews)

    @classmethod
    def read(cls, path: Path, root: Path) -> MethodAudits:
        text = Path(path).read_text()
        document = json.loads(text)
        if (
            isinstance(document, dict)
            and document.get("schema_version") == "method-connection-audit-v2"
        ):

            def unique_pairs(pairs):
                result = {}
                for key, value in pairs:
                    if key in result:
                        raise ValueError("Duplicate JSON key in v2 audit")
                    result[key] = value
                return result

            document = json.loads(text, object_pairs_hook=unique_pairs)
        return cls(document, root)

    def require(
        self, contracts: dict[str, dict], *, required_schema: str | None = None,
        reference_store: ReferenceArtifacts | None = None,
    ) -> dict:
        """Dispatch legacy validation or explicit v2 metadata admission.

        Explicit ``reference_store`` additionally verifies primary artifact bytes.
        Metadata admission and byte integrity do not issue execution approval.
        """
        aliases = {
            "v1": "method-connection-audit-v1",
            "v2": "method-connection-audit-v2",
            "method-connection-audit-v1": "method-connection-audit-v1",
            "method-connection-audit-v2": "method-connection-audit-v2",
        }
        if required_schema is not None:
            if not isinstance(required_schema, str) or required_schema not in aliases:
                raise ValueError("Unsupported required method audit schema")
            if self._document["schema_version"] != aliases[required_schema]:
                raise ValueError("Required method audit schema differs from document")
        if self._v2 is not None:
            receipt = self._require_v2(contracts)
            if reference_store is not None:
                from .audit_sources import ReferenceArtifacts

                if type(reference_store) is not ReferenceArtifacts:
                    raise ValueError("reference_unverified: explicit ReferenceArtifacts required")
                selected = {}
                for review_id in receipt["review_ids"]:
                    for reference in self._reviews[review_id]["primary_references"]:
                        selected[reference["reference_id"]] = reference
                evidence = reference_store.verify(list(selected.values()))
                receipt.update(
                    reference_bytes_verified=True,
                    reference_artifact_evidence=evidence,
                    admission_scope="source_and_reference_bytes_bound_metadata",
                )
            return receipt
        if reference_store is not None:
            raise ValueError("reference_unverified: offline artifact verification requires v2")
        return self._require_v1(contracts)

    def _require_v1(self, contracts: dict[str, dict]) -> dict:
        if not contracts:
            raise ValueError("An explicit nonempty method roster is required")
        reviewed, files = {}, {}
        for identifier, contract in contracts.items():
            if identifier not in self._methods:
                raise ValueError(f"Method has no static audit: {identifier}")
            binding = self._methods[identifier]
            if binding.get("contract_sha256") != contract_hash(contract):
                raise ValueError(f"Audited method contract changed: {identifier}")
            units = binding.get("reviews")
            if not isinstance(units, list) or not units or len(set(units)) != len(units):
                raise ValueError(f"Method has no distinct review units: {identifier}")
            for key in units:
                review = self._reviews.get(key, {})
                if (
                    review.get("verdict") not in ACCEPTED
                    or review.get("static_comparison_completed") is not True
                    or not review.get("implementation_symbols")
                    or not review.get("primary_references")
                    or not review.get("comparisons")
                    or not review.get("differences")
                    or not review.get("runtime_sources")
                ):
                    raise ValueError(f"Static comparison is incomplete: {key}")
                if review.get("dynamic_required") and review.get("dynamic_status") != "passed":
                    raise ValueError(f"Required dynamic audit is incomplete: {key}")
                for comparison in review["comparisons"]:
                    if not all(
                        comparison.get(k)
                        for k in ("reference_locator", "implementation_locator", "finding")
                    ):
                        raise ValueError(f"Comparison lacks a source locator: {key}")
                for reference in review["primary_references"]:
                    if not reference.get("locator") or not re.fullmatch(
                        r"[0-9a-f]{64}", str(reference.get("sha256", ""))
                    ):
                        raise ValueError(f"Primary reference is not pinned: {key}")
                for source in review["runtime_sources"]:
                    name, digest = source["path"], source["sha256"]
                    if name in files and files[name] != digest:
                        raise ValueError("Conflicting source hashes in method review")
                    files[name] = digest
                reviewed[key] = review["verdict"]
        for name, digest in sorted(files.items()):
            path = (self.root / name).resolve()
            if not path.is_relative_to(self.root) or not path.is_file():
                raise ValueError(f"Audited implementation source is unavailable: {name}")
            if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
                raise ValueError(f"Audited implementation source changed: {name}")
        return {
            "audit_sha256": self.digest,
            "method_ids": list(contracts),
            "static_reviews": reviewed,
            "verified_source_files": len(files),
            "scientific_performance_claim": None,
        }
    def _require_v2(self, contracts: dict[str, dict]) -> dict:
        from .audit_contracts import require_review

        if type(contracts) is not dict or not contracts:
            raise ValueError("An explicit nonempty method roster is required")
        bindings, reviews = dict(self._v2.methods), dict(self._v2.reviews)
        reviewed, files, declarations, reference_claims = {}, {}, {}, {}
        for identifier, contract in contracts.items():
            if not isinstance(identifier, str) or identifier not in bindings:
                raise ValueError(f"Method has no static audit: {identifier}")
            if type(contract) is not dict:
                raise ValueError("Method contract must be a mapping")
            binding = bindings[identifier]
            if binding.contract_sha256 != contract_hash(contract):
                raise ValueError(f"Audited method contract changed: {identifier}")
            for review_id in binding.review_ids:
                review = reviews[review_id]
                require_review(review)
                for name, digest in review.runtime_sources:
                    if name in files and files[name] != digest:
                        raise ValueError("Conflicting source hashes in method review")
                    files[name] = digest
                for reference in self._reviews[review_id]["primary_references"]:
                    reference_id = reference["reference_id"]
                    if (
                        reference_id in reference_claims
                        and reference_claims[reference_id] != reference
                    ):
                        raise ValueError("Conflicting primary reference declarations")
                    reference_claims[reference_id] = reference
                reviewed[review_id] = review.verdict
                declarations[review_id] = [
                    {
                        "reference_id": ref.reference_id,
                        "acquisition_status": ref.acquisition_status,
                        "artifact_integrity_status": ref.artifact_status,
                    }
                    for ref in review.references
                ]
        for name, digest in sorted(files.items()):
            path = (self.root / name).resolve()
            if not path.is_relative_to(self.root) or not path.is_file():
                raise ValueError(f"Audited implementation source is unavailable: {name}")
            if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
                raise ValueError(f"Audited implementation source changed: {name}")
        return {
            "schema_version": "method-connection-audit-receipt-v2",
            "audit_schema_version": "method-connection-audit-v2",
            "audit_sha256": self.digest,
            "method_ids": list(contracts),
            "review_ids": list(reviewed),
            "static_reviews": reviewed,
            "verified_source_files": len(files),
            "reference_declarations": declarations,
            "reference_bytes_verified": False,
            "admission_scope": "source_bound_metadata_only",
            "method_execution_approved": False,
            "scientific_performance_claim": None,
        }

    def source_files(self, method_ids: Iterable[str]) -> tuple[Path, ...]:
        paths = set()
        if self._v2 is not None:
            bindings, reviews = dict(self._v2.methods), dict(self._v2.reviews)
            for name in method_ids:
                for key in bindings[name].review_ids:
                    paths.update(self.root / path for path, _ in reviews[key].runtime_sources)
            return tuple(sorted(paths))
        for name in method_ids:
            for key in self._methods[name]["reviews"]:
                paths.update(self.root / r["path"] for r in self._reviews[key]["runtime_sources"])
        return tuple(sorted(paths))
