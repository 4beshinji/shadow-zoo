"""Zoo-original AB05 publication metadata syntax; no rights or publication approval.

Caller-supplied bytes are checked against references without opening paths, URLs,
dependencies or runtime payloads. The v1 reader preserves historical declarations.
AB10's later status evaluator must not interpret structural validation as consent.
"""

from __future__ import annotations

import copy
import hashlib
import math
import re
import tomllib
from collections.abc import Mapping
from datetime import datetime
from pathlib import PurePosixPath
from urllib.parse import urlsplit

V1 = "shadow-zoo-provenance-v1"
V2 = "shadow-zoo-publication-records-v2"
GROUPS = ("origins", "citations", "dependencies", "owners", "evidence")
FIELDS = {
    "origins": {
        "artifact",
        "symbol",
        "source_revision",
        "contributor_declaration_ids",
        "differences",
        "permission_basis_ids",
        "citation_ids",
    },
    "citations": {
        "source_id",
        "title",
        "authors",
        "year",
        "source_url",
        "source_revision",
        "equations",
        "classification",
    },
    "dependencies": {
        "name",
        "installed_version",
        "extras",
        "role",
        "artifact_kind",
        "artifact",
        "license_metadata",
        "license_expression",
        "notices",
        "redistributed",
        "source_url",
    },
    "owners": {
        "selected_license",
        "decision_maker",
        "decided_at",
        "target_tree",
        "target_wheel",
        "license_artifact",
        "authority_basis_ids",
        "destination",
        "publication_authorized",
        "authorization_basis_id",
    },
    "evidence": {"kind", "artifact", "claimed_by", "documented_at"},
}
EVIDENCE_KINDS = {
    "permission",
    "owner_authority",
    "publication_authorization",
    "contributor_declaration",
}
REFERENCES = {
    ("origins", "permission_basis_ids"): ("evidence", "permission"),
    ("origins", "contributor_declaration_ids"): ("evidence", "contributor_declaration"),
    ("origins", "citation_ids"): ("citations", None),
    ("owners", "authority_basis_ids"): ("evidence", "owner_authority"),
    ("owners", "authorization_basis_id"): ("evidence", "publication_authorization"),
}
REF_FIELDS = {"artifact", "license_metadata", "target_tree", "target_wheel", "license_artifact"}
STRING_LISTS = {
    "authors",
    "equations",
    "extras",
    "differences",
    "permission_basis_ids",
    "contributor_declaration_ids",
    "citation_ids",
    "authority_basis_ids",
}
NONEMPTY_LISTS = {
    "authors",
    "permission_basis_ids",
    "contributor_declaration_ids",
    "authority_basis_ids",
}


def _fail(code: str) -> None:
    raise ValueError(code)


def _text(value: object) -> str:
    if type(value) is not str or not value.strip() or any(ord(c) < 32 for c in value):
        _fail("invalid_text")
    return value


def _plain(value: object) -> None:
    if type(value) in (str, bool, int) or value is None:
        return
    if type(value) is float and math.isfinite(value):
        return
    if type(value) is list:
        for item in value:
            _plain(item)
        return
    if type(value) is dict and all(type(k) is str for k in value):
        for item in value.values():
            _plain(item)
        return
    _fail("non_plain_or_nonfinite_metadata")


def _path(value: object) -> str:
    path = _text(value)
    if (
        "\\" in path
        or ":" in path
        or PurePosixPath(path).is_absolute()
        or any(part in {"", ".", ".."} for part in path.split("/"))
        or PurePosixPath(path).as_posix() != path
    ):
        _fail("unsafe_artifact_path")
    return path


def _reference(value: object) -> dict:
    if type(value) is not dict or set(value) != {"path", "sha256", "bytes"}:
        _fail("invalid_artifact_reference")
    _path(value["path"])
    if type(value["sha256"]) is not str or not re.fullmatch(r"[a-f0-9]{64}", value["sha256"]):
        _fail("invalid_artifact_sha256")
    if type(value["bytes"]) is not int or value["bytes"] < 0:
        _fail("invalid_artifact_size")
    return value


def _strings(value: object, *, nonempty: bool = False) -> list[str]:
    if type(value) is not list or (nonempty and not value):
        _fail("invalid_string_list")
    for item in value:
        _text(item)
    if len(set(value)) != len(value):
        _fail("duplicate_list_item")
    return value


def _url(value: object) -> None:
    url = urlsplit(_text(value))
    if url.scheme not in {"https", "http"} or not url.netloc or url.username or url.password:
        _fail("invalid_source_url")


def _timestamp(value: object) -> None:
    try:
        stamp = datetime.fromisoformat(_text(value))
    except ValueError:
        _fail("invalid_timestamp")
    if stamp.tzinfo is None or stamp.utcoffset() is None:
        _fail("timestamp_requires_timezone")


def _field(group: str, name: str, value: object) -> None:
    if name in REF_FIELDS:
        _reference(value)
    elif name == "notices":
        if type(value) is not list:
            _fail("invalid_notice_list")
        for item in value:
            _reference(item)
        if len({item["path"] for item in value}) != len(value):
            _fail("duplicate_notice_path")
    elif name in STRING_LISTS:
        _strings(value, nonempty=name in NONEMPTY_LISTS)
    elif name in {"redistributed", "publication_authorized"}:
        if type(value) is not bool:
            _fail("invalid_boolean")
    elif name == "year":
        if type(value) is not int or not 1 <= value <= 9999:
            _fail("invalid_citation_year")
    elif name in {"source_url", "destination"}:
        _url(value)
    elif name in {"decided_at", "documented_at"}:
        _timestamp(value)
    else:
        _text(value)
    enums = {
        ("citations", "classification"): {"reproduction", "adaptation", "original"},
        ("dependencies", "role"): {"direct", "transitive", "system"},
        ("dependencies", "artifact_kind"): {"wheel", "system_binary"},
        ("evidence", "kind"): EVIDENCE_KINDS,
    }
    if (group, name) in enums and value not in enums[group, name]:
        _fail("invalid_record_enum")


def _record(group: str, item: object) -> list[dict]:
    if type(item) is not dict or not {"id", "status", "pending"} <= set(item):
        _fail("invalid_record")
    fields = FIELDS[group]
    if set(item) - fields - {"id", "status", "pending"}:
        _fail("unknown_record_field")
    _text(item["id"])
    if type(item["status"]) is not str or item["status"] not in {"pending", "complete"}:
        _fail("invalid_record_status")
    if type(item["pending"]) is not list:
        _fail("invalid_pending_list")
    unknown = set()
    result = []
    for pending in item["pending"]:
        if type(pending) is not dict or set(pending) != {
            "field",
            "reason",
            "acquisition_source",
            "next_condition",
        }:
            _fail("invalid_pending_item")
        for value in pending.values():
            _text(value)
        field = pending["field"]
        if field not in fields or field in unknown or field in item:
            _fail("pending_field_conflict")
        unknown.add(field)
        result.append({"category": group, "record_id": item["id"], **pending})
    if (set(item) - {"id", "status", "pending"}) | unknown != fields:
        _fail("missing_required_field_without_pending")
    if (item["status"] == "pending") != bool(unknown):
        _fail("status_pending_mismatch")
    for name in fields & set(item):
        _field(group, name, item[name])
    if group == "evidence" and "kind" not in item:
        _fail("evidence_kind_required")
    if group == "dependencies" and item.get("redistributed") is True and item.get("notices") == []:
        _fail("redistributed_notice_required")
    return result


def _hold(category: str, record_id: str, field: str, reason: str, source: str) -> dict:
    return {
        "category": category,
        "record_id": record_id,
        "field": field,
        "reason": reason,
        "acquisition_source": source,
        "next_condition": "Acquire the specific missing evidence and validate a new record version",
    }


def validate_publication_records(
    value: dict, *, artifact_bytes: Mapping[str, bytes] | None = None
) -> dict:
    """Validate v2 structure and supplied byte identities; never issue permission.

    Missing materials remain explicit pending items. Supplied contradictory bytes
    are errors. Paths are identifiers in a caller-captured byte map, never opened
    here. A full tree inventory, signature, authority or rights decision is not
    established by this function or by an artifact digest.
    """
    if type(value) is not dict:
        _fail("records_must_be_object")
    value = copy.deepcopy(value)
    version = value.get("schema_version")
    if version == V1:
        return {
            "input_schema_version": V1,
            "historical": True,
            "records": value,
            "syntactically_valid": None,
            "v2_validation_performed": False,
            "pending_items": [
                _hold(
                    "legacy",
                    "v1",
                    "v2_records",
                    "historical_only_no_promotion",
                    "Original declarations and independent v2 evidence",
                )
            ],
            "artifact_checks": [],
            "record_validation_statuses": [],
            "publication_evaluation": "not_performed",
            "publication_ready": False,
            "rights_status": "unverified",
            "owner_authority_status": "unverified",
            "publication_authorization_status": "unverified",
        }
    if version != V2:
        _fail("unsupported_publication_schema")
    if set(value) != {"schema_version", *GROUPS}:
        _fail("unknown_or_missing_top_level_field")
    _plain(value)
    supplied = {} if artifact_bytes is None else dict(artifact_bytes)
    for path, raw in supplied.items():
        _path(path)
        if type(raw) is not bytes:
            _fail("artifact_bytes_required")
    pending, records, kinds = [], {}, {}
    for group in GROUPS:
        if type(value[group]) is not list:
            _fail("record_group_must_be_list")
        if group != "evidence" and not value[group]:
            pending.append(
                _hold(
                    group,
                    "",
                    "category",
                    "missing_independent_category",
                    "Collect this category's own evidence",
                )
            )
        for item in value[group]:
            pending.extend(_record(group, item))
            identity = item["id"]
            if identity in records:
                _fail("duplicate_record_id")
            records[identity] = (group, item)
            if group == "evidence":
                kinds[identity] = item["kind"]
    links = []
    for identity, (group, item) in records.items():
        for (source_group, field), (target_group, kind) in REFERENCES.items():
            if source_group != group or field not in item:
                continue
            identifiers = item[field] if type(item[field]) is list else [item[field]]
            for target in identifiers:
                if target not in records:
                    _fail("broken_record_reference")
                if records[target][0] != target_group or (kind and kinds.get(target) != kind):
                    _fail("record_reference_kind_mismatch")
                links.append((group, identity, field, target))
    expected, digests, checks = {}, {}, {}
    for identity, (group, item) in records.items():
        references = [(field, item[field]) for field in REF_FIELDS & set(item)]
        references += [("notices", r) for r in item.get("notices", [])]
        for field, reference in references:
            path = reference["path"]
            if path in expected and expected[path] != reference:
                _fail("path_hash_reference_conflict")
            expected[path] = reference
            if path not in supplied:
                pending.append(_hold(group, identity, field, "artifact_bytes_not_supplied", path))
                checks[path] = {**reference, "verification_status": "not_supplied"}
                continue
            if path not in digests:
                digests[path] = (len(supplied[path]), hashlib.sha256(supplied[path]).hexdigest())
            if digests[path] != (reference["bytes"], reference["sha256"]):
                _fail("artifact_path_hash_mismatch")
            checks[path] = {**reference, "verification_status": "supplied_bytes_match"}
    # Typed links terminate at citations/evidence (which have no outgoing links).
    # Both declared unknowns and absent byte verification therefore propagate.
    unresolved_ids = {p["record_id"] for p in pending}
    for group, identity, field, target in links:
        if target in unresolved_ids:
            pending.append(_hold(group, identity, field, "referenced_evidence_pending", target))
    statuses = [
        {
            "category": group,
            "record_id": identity,
            "status": "pending"
            if any(p["record_id"] == identity for p in pending)
            else "syntax_and_supplied_bytes_complete",
        }
        for identity, (group, _) in records.items()
    ]
    return {
        "input_schema_version": V2,
        "historical": False,
        "records": value,
        "syntactically_valid": True,
        "v2_validation_performed": True,
        "pending_items": pending,
        "artifact_checks": list(checks.values()),
        "record_validation_statuses": statuses,
        "publication_evaluation": "not_performed",
        "publication_ready": False,
        "rights_status": "unverified",
        "owner_authority_status": "unverified",
        "publication_authorization_status": "unverified",
    }


def read_publication_records(
    raw: bytes, *, artifact_bytes: Mapping[str, bytes] | None = None
) -> dict:
    """Parse explicit TOML bytes; preserve v1 as history and validate explicit v2."""
    if type(raw) is not bytes:
        _fail("toml_bytes_required")
    return validate_publication_records(
        tomllib.loads(raw.decode("utf-8")), artifact_bytes=artifact_bytes
    )
