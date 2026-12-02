"""Zoo-original immutable source cards; acquisition and method review stay separate.

No URL is fetched and no artifact path is interpreted here. Explicit primary-byte
verification delegates to the existing permitted-root ReferenceArtifacts store.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
from datetime import datetime
from urllib.parse import urlsplit

from .audit_sources import ReferenceArtifacts

VERSION = "shadow-zoo-literature-v1"
SOURCE_TYPES = ("paper", "original_implementation", "original_spec", "secondary")
NULLABLE = frozenset({
    "authors", "year", "revision", "commit", "published_at", "retrieved_at",
    "content_sha256", "terms", "reference_id",
})
FIELDS = frozenset({
    "card_id", "work_id", "title", "authors", "year", "url", "source_type",
    "revision", "revision_status", "commit", "published_at", "retrieved_at",
    "sections", "content_sha256", "terms", "acquisition_status", "import_origin",
    "unknown_reasons", "next_condition", "supersedes", "relationship", "annotations",
    "reference_id",
})


class LiteratureError(ValueError):
    """Stable source-card rejection; no source text or file content is echoed."""

    def __init__(self, code: str, field: str):
        self.code, self.field = code, field
        super().__init__(f"{code}: {field}")


def _fail(code: str, field: str) -> None:
    raise LiteratureError(code, field)


def _fields(value: object, fields: set | frozenset, field: str) -> None:
    if type(value) is not dict or set(value) != fields:
        _fail("fields_differ", field)


def _text(value: object, field: str) -> None:
    if type(value) is not str or not value.strip() or "\x00" in value:
        _fail("invalid_text", field)


def _strings(value: object, field: str, *, nonempty: bool = True) -> None:
    if type(value) is not list or (nonempty and not value):
        _fail("invalid_list", field)
    for item in value:
        _text(item, field)
    if len(set(value)) != len(value):
        _fail("duplicate_entry", field)


def _sha(value: object, field: str) -> None:
    if type(value) is not str or re.fullmatch(r"[0-9a-f]{64}", value) is None:
        _fail("invalid_sha256", field)


def _timestamp(value: object, field: str) -> datetime:
    _text(value, field)
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        _fail("invalid_timestamp", field)
    if "T" not in value or parsed.tzinfo is None or parsed.utcoffset() is None:
        _fail("timezone_required", field)
    return parsed


def _plain(value: object, ancestors: frozenset = frozenset()) -> object:
    if value is None or type(value) in (bool, int, str):
        return value
    if type(value) is float:
        if not math.isfinite(value):
            _fail("nonfinite_json", "document")
        return value
    if type(value) not in (dict, list) or id(value) in ancestors:
        _fail("not_native_json", "document")
    ancestors = ancestors | {id(value)}
    if type(value) is list:
        return [_plain(item, ancestors) for item in value]
    if any(type(k) is not str for k in value):
        _fail("nonstring_key", "document")
    return {k: _plain(v, ancestors) for k, v in value.items()}


def _bytes(value: object) -> bytes:
    try:
        return json.dumps(
            _plain(value), sort_keys=True, ensure_ascii=False, allow_nan=False,
            separators=(",", ":"),
        ).encode("utf-8")
    except (UnicodeError, RecursionError, ValueError) as error:
        if isinstance(error, LiteratureError):
            raise
        _fail("invalid_json", "document")


def _card(identifier: str, card: object) -> None:
    _fields(card, FIELDS, "card")
    for field in ("card_id", "work_id", "title", "next_condition"):
        _text(card[field], field)
    if card["card_id"] != identifier:
        _fail("card_id_differs", "card_id")
    if card["source_type"] not in SOURCE_TYPES:
        _fail("unknown_source_type", "source_type")
    missing = {key for key in NULLABLE if card[key] is None}
    _fields(card["unknown_reasons"], missing, "unknown_reasons")
    for reason in card["unknown_reasons"].values():
        _text(reason, "unknown_reasons")
    if card["authors"] is not None:
        _strings(card["authors"], "authors")
    if card["year"] is not None and (
        type(card["year"]) is not int or not 1 <= card["year"] <= 9999
    ):
        _fail("invalid_year", "year")
    _text(card["url"], "url")
    try:
        url = urlsplit(card["url"])
        valid = url.scheme in ("http", "https") and url.netloc and not (
            url.username or url.password
        )
    except ValueError:
        valid = False
    if not valid:
        _fail("invalid_url", "url")
    status = card["revision_status"]
    if status not in ("fixed", "mutable", "unknown"):
        _fail("unknown_revision_status", "revision_status")
    if (status == "unknown") != (card["revision"] is None):
        _fail("revision_status_differs", "revision")
    if card["revision"] is not None:
        _text(card["revision"], "revision")
        if status == "fixed" and card["revision"].lower() in ("main", "master", "head", "latest"):
            _fail("moving_revision", "revision")
    if card["commit"] is not None and (
        type(card["commit"]) is not str
        or re.fullmatch(r"(?:[0-9a-f]{40}|[0-9a-f]{64})", card["commit"]) is None
    ):
        _fail("invalid_commit", "commit")
    if card["source_type"] == "original_implementation":
        if status == "fixed" and (
            card["commit"] is None or card["revision"] != card["commit"]
        ):
            _fail("fixed_commit_required", "commit")
    elif card["commit"] is not None:
        _fail("unexpected_commit", "commit")
    for key in ("published_at", "retrieved_at"):
        if card[key] is not None:
            _timestamp(card[key], key)
    _strings(card["sections"], "sections")
    for key in ("terms", "reference_id"):
        if card[key] is not None:
            _text(card[key], key)
    if card["content_sha256"] is not None:
        _sha(card["content_sha256"], "content_sha256")
    acquired = card["acquisition_status"]
    if acquired not in ("not_acquired", "imported"):
        _fail("unknown_acquisition_status", "acquisition_status")
    if acquired == "not_acquired":
        if any(card[k] is not None for k in ("content_sha256", "retrieved_at", "import_origin")):
            _fail("unacquired_metadata", "acquisition_status")
    else:
        if card["content_sha256"] is None or card["retrieved_at"] is None:
            _fail("import_metadata_required", "acquisition_status")
        origin = card["import_origin"]
        _fields(origin, {"kind", "recorded_at", "evidence_ref"}, "import_origin")
        if origin["kind"] not in ("manual", "approved_read_tool"):
            _fail("unsupported_import_origin", "import_origin.kind")
        _timestamp(origin["recorded_at"], "import_origin.recorded_at")
        _text(origin["evidence_ref"], "import_origin.evidence_ref")
    _strings(card["supersedes"], "supersedes", nonempty=False)
    relation = card["relationship"]
    _fields(relation, {"kind", "reason"}, "relationship")
    if relation["kind"] not in ("initial", "new_version", "correction", "metadata_update"):
        _fail("unknown_relationship", "relationship")
    if card["supersedes"]:
        if relation["kind"] == "initial":
            _fail("relationship_parent_required", "relationship")
        _text(relation["reason"], "relationship.reason")
    elif relation != {"kind": "initial", "reason": None}:
        _fail("relationship_parent_required", "relationship")
    if type(card["annotations"]) is not dict:
        _fail("invalid_annotations", "annotations")


class LiteratureRegistry:
    """Immutable canonical source-card snapshot, optionally extending prior cards.

    Annotations preserve caller declarations for later V01 game-table views;
    neither their correctness nor worker input permissions are inferred here.
    """

    def __init__(self, document: dict, *, previous: LiteratureRegistry | None = None):
        raw = _bytes(document)
        data = json.loads(raw)
        _fields(data, {"schema_version", "cards"}, "document")
        if data["schema_version"] != VERSION:
            _fail("unsupported_version", "schema_version")
        cards = data["cards"]
        if type(cards) is not dict:
            _fail("invalid_cards", "cards")
        for identifier, card in cards.items():
            _text(identifier, "card_id")
            _card(identifier, card)
        for card in cards.values():
            for parent in card["supersedes"]:
                if parent not in cards:
                    _fail("missing_parent", "supersedes")
                if cards[parent]["work_id"] != card["work_id"]:
                    _fail("different_work_parent", "supersedes")
        colors = {}
        for identifier in cards:
            stack = [(identifier, False)]
            while stack:
                node, leaving = stack.pop()
                if leaving:
                    colors[node] = "done"
                elif colors.get(node) == "visiting":
                    _fail("cyclic_history", "supersedes")
                elif colors.get(node) != "done":
                    colors[node] = "visiting"
                    stack.append((node, True))
                    stack.extend((parent, False) for parent in cards[node]["supersedes"])
        if previous is not None:
            if type(previous) is not LiteratureRegistry:
                _fail("typed_previous_required", "previous")
            old = previous.document["cards"]
            if any(identifier not in cards or _bytes(cards[identifier]) != _bytes(card)
                   for identifier, card in old.items()):
                _fail("immutable_card_changed", "previous")
        self._raw = raw

    @classmethod
    def from_bytes(
        cls, data: bytes, *, previous: LiteratureRegistry | None = None,
    ) -> LiteratureRegistry:
        """Import explicitly supplied UTF-8 JSON; reject duplicate object keys."""
        if type(data) is not bytes:
            _fail("bytes_required", "document")

        def unique(pairs):
            result = {}
            for key, value in pairs:
                if key in result:
                    _fail("duplicate_key", "document")
                result[key] = value
            return result

        def constant(_):
            _fail("nonfinite_json", "document")

        try:
            document = json.loads(data.decode("utf-8"), object_pairs_hook=unique,
                                  parse_constant=constant)
        except (UnicodeError, ValueError, RecursionError) as error:
            if isinstance(error, LiteratureError):
                raise
            _fail("invalid_json", "document")
        return cls(document, previous=previous)

    @property
    def document(self) -> dict:
        return json.loads(self._raw)

    @property
    def digest(self) -> str:
        return hashlib.sha256(self._raw).hexdigest()

    def card(self, identifier: str) -> dict:
        """Detached card; unknown IDs fail without scanning files or URLs."""
        _text(identifier, "card_id")
        if identifier not in self.document["cards"]:
            _fail("unknown_card", "card_id")
        return self.document["cards"][identifier]

    def same_content(self, identifier: str) -> tuple[str, ...]:
        """Declared content identity only; unknown hashes never match each other."""
        digest = self.card(identifier)["content_sha256"]
        return tuple(sorted(k for k, card in self.document["cards"].items()
                            if digest is not None and card["content_sha256"] == digest))

    def status(self, identifier: str) -> dict:
        """Report acquisition/revision/rights gaps without inventing verification."""
        card = self.card(identifier)
        pending = []
        if card["acquisition_status"] != "imported":
            pending.append("not_acquired")
        if card["revision_status"] != "fixed":
            pending.append("revision_unpinned")
        if card["terms"] is None:
            pending.append("rights_unknown")
        for key in ("authors", "year", "published_at"):
            if card[key] is None:
                pending.append(key + "_unknown")
        if card["source_type"] == "secondary":
            pending.append("secondary_source")
        elif card["reference_id"] is None:
            pending.append("reference_binding_pending")
        return {"card_id": identifier, "pending": pending,
                "next_condition": card["next_condition"], "primary_verified": False,
                "method_connection_approved": False, "human_comparison_verified": False}

    def verify_primary(self, identifier: str, store: ReferenceArtifacts) -> dict:
        """Verify explicit primary bytes through G03; never authorize a method.

        No URL lookup, artifact-file parser, path discovery or human-comparison
        validator is implemented a second time in the literature reader.
        """
        card = self.card(identifier)
        if self.status(identifier)["pending"]:
            _fail("source_unresolved", "card_id")
        if type(store) is not ReferenceArtifacts:
            _fail("typed_reference_store_required", "store")
        entry = store.document["references"].get(card["reference_id"])
        if entry is None:
            _fail("missing_reference", "reference_id")
        if any(entry[key] != card[other] for key, other in (
            ("url", "url"), ("revision", "revision"), ("sha256", "content_sha256")
        )) or entry["reference"]["kind"] != card["source_type"]:
            _fail("reference_provenance_differs", "reference_id")
        if set(entry["viewing_scope"]) != set(card["sections"]):
            _fail("reference_scope_differs", "sections")
        date = _timestamp(card["retrieved_at"], "retrieved_at").date().isoformat()
        if entry["retrieved_on"] != date:
            _fail("reference_retrieval_differs", "retrieved_at")
        evidence = store.verify([entry["reference"]])
        return {"card_id": identifier, "card_sha256": hashlib.sha256(_bytes(card)).hexdigest(),
                "registry_sha256": self.digest, "primary_verified": True,
                "verification_scope": "declared_primary_reference_and_selected_offline_bytes",
                "byte_evidence": evidence, "method_connection_approved": False,
                "human_comparison_verified": False, "issuer_authenticated": False}
