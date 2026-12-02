"""Zoo-original dataset-provenance-v1 metadata validation.

The distributed JSON schema owns structural fields and enums. This module adds
artifact verification, lineage and role semantics. It executes no transformations,
loads no dataset adapters, and does not authenticate people, consent or ownership.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import stat
from collections import deque
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime, timezone
from importlib.resources import files
from importlib.resources.abc import Traversable
from pathlib import Path, PurePosixPath
from typing import Any

from . import artifacts as store

VERSION = "dataset-provenance-v1"
_SCHEMA_NAME = "dataset_provenance_v1.json"
_DATA_KINDS = {"archive", "member", "data", "row_map", "identity_map"}
_PRIVATE_ROLES = {"query", "confirmation", "query_truth", "confirmation_truth"}
_FIT_ROLES = {"public_fit", "background_fit", "training_fit"}
_FORBIDDEN_FIT = {"query_fit", "confirmation_fit", "query_truth_fit", "confirmation_truth_fit"}


class ProvenanceError(ValueError):
    """A reason-coded metadata, artifact or lineage failure."""

    def __init__(self, reason: str, field: str):
        self.reason, self.field = reason, field
        super().__init__(f"{reason}: {field}")


def _fail(reason: str, field: str) -> None:
    raise ProvenanceError(reason, field)


def schema_path() -> Traversable:
    """Locate the source canonical schema or the identical wheel package resource."""
    project = Path(__file__).resolve().parents[2]
    if (project / "pyproject.toml").is_file() and (project / "src/shadow_zoo").is_dir():
        path = project / "schemas" / _SCHEMA_NAME
    else:
        path = files("shadow_zoo").joinpath("_schemas", _SCHEMA_NAME)
    if not path.is_file():
        _fail("schema_resource_missing", "schema")
    if isinstance(path, Path) and path.is_symlink():
        _fail("schema_resource_symlink", "schema")
    return path


def _vocabulary(spec: dict, root: dict) -> None:
    supported = {
        "$schema",
        "$id",
        "title",
        "description",
        "$defs",
        "$ref",
        "type",
        "properties",
        "required",
        "additionalProperties",
        "items",
        "minItems",
        "uniqueItems",
        "minLength",
        "pattern",
        "minimum",
        "const",
        "enum",
    }
    if set(spec) - supported:
        _fail("unsupported_schema_keyword", "schema")
    if "$ref" in spec:
        name = spec["$ref"]
        if not name.startswith("#/$defs/") or name.removeprefix("#/$defs/") not in root["$defs"]:
            _fail("unsupported_schema_reference", "schema")
        if set(spec) != {"$ref"}:
            _fail("unsupported_schema_reference_siblings", "schema")
    types = spec.get("type", [])
    types = [types] if isinstance(types, str) else types
    if set(types) - {"object", "array", "string", "integer", "null"}:
        _fail("unsupported_schema_type", "schema")
    if "object" in types and (
        spec.get("additionalProperties") is not False
        or set(spec.get("required", [])) != set(spec.get("properties", {}))
    ):
        _fail("unsupported_schema_object", "schema")
    if "array" in types and "items" not in spec:
        _fail("unsupported_schema_array", "schema")
    for group in ("properties", "$defs"):
        for child in spec.get(group, {}).values():
            _vocabulary(child, root)
    if "items" in spec:
        _vocabulary(spec["items"], root)


def provenance_schema() -> dict:
    """Read our finite schema vocabulary; unknown constraints fail closed.

    This is a validator for the explicitly enumerated vocabulary above, not a
    general JSON Schema implementation. Structural constraints have one resource.
    """
    schema = store.read_json(schema_path())
    if (
        schema.get("$schema") != "https://json-schema.org/draft/2020-12/schema"
        or schema.get("properties", {}).get("schema_version", {}).get("const") != VERSION
    ):
        _fail("unsupported_schema_resource", "schema")
    _vocabulary(schema, schema)
    return schema


def _structural(value: Any, spec: dict, schema: dict, field: str) -> None:
    """Interpret only the JSON-schema vocabulary actually used by our resource."""
    if "$ref" in spec:
        key = spec["$ref"].removeprefix("#/$defs/")
        return _structural(value, schema["$defs"][key], schema, field)
    if "const" in spec and value != spec["const"]:
        _fail("unsupported_schema_version", field)
    if "enum" in spec and value not in spec["enum"]:
        _fail("invalid_enum", field)
    types = spec.get("type", [])
    types = [types] if isinstance(types, str) else types
    checks = {
        "object": lambda x: type(x) is dict,
        "array": lambda x: type(x) is list,
        "string": lambda x: type(x) is str,
        "integer": lambda x: type(x) is int,
        "null": lambda x: x is None,
    }
    if types and not any(checks[t](value) for t in types):
        _fail("invalid_type", field)
    if isinstance(value, dict):
        if set(value) != set(spec["required"]):
            _fail("fields_differ", field)
        for key, child in spec["properties"].items():
            _structural(value[key], child, schema, field + "." + key)
    elif isinstance(value, list):
        if len(value) < spec.get("minItems", 0):
            _fail("insufficient_items", field)
        if spec.get("uniqueItems") and len({store.fingerprint(x) for x in value}) != len(value):
            _fail("duplicate_value", field)
        for i, child in enumerate(value):
            _structural(child, spec["items"], schema, f"{field}[{i}]")
    elif isinstance(value, str):
        if len(value) < spec.get("minLength", 0):
            _fail("empty_value", field)
        if "pattern" in spec and re.fullmatch(spec["pattern"], value) is None:
            _fail("invalid_digest", field)
    elif type(value) is int and value < spec.get("minimum", value):
        _fail("invalid_integer", field)


def _reference(ref: dict, roots: Mapping[str, Path]) -> tuple[int, int]:
    name = ref["path"]
    path = PurePosixPath(name)
    if (
        path.is_absolute()
        or ".." in path.parts
        or "\\" in name
        or "\x00" in name
        or path.as_posix() != name
        or name == "."
    ):
        _fail("unsafe_reference", "reference.path")
    if ref["root_id"] not in roots:
        _fail("missing_root_authority", "reference.root_id")
    root = Path(roots[ref["root_id"]]).absolute()
    candidate = root / name
    if any(p.is_symlink() for p in (candidate, *candidate.parents)):
        _fail("symlink_reference", "reference.path")
    resolved = candidate.resolve()
    if not resolved.is_relative_to(root.resolve()):
        _fail("unsafe_reference", "reference.path")
    # Verify bytes and physical alias identity through the SAME open file. A
    # digest match at different paths/inodes is not physical-reference evidence.
    try:
        descriptor = os.open(candidate, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(descriptor, "rb") as stream:
            before = os.fstat(stream.fileno())
            if not stat.S_ISREG(before.st_mode):
                _fail("artifact_mismatch", "reference")
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
            after = os.fstat(stream.fileno())
            current = candidate.stat(follow_symlinks=False)
        if (
            digest != ref["sha256"]
            or before.st_size != ref["bytes"]
            or (
                before.st_dev,
                before.st_ino,
                before.st_size,
                before.st_mtime_ns,
                before.st_ctime_ns,
            )
            != (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns)
            or (current.st_dev, current.st_ino) != (after.st_dev, after.st_ino)
            or not stat.S_ISREG(current.st_mode)
        ):
            _fail("artifact_mismatch", "reference")
    except (OSError, ValueError, RuntimeError) as error:
        if isinstance(error, ProvenanceError):
            raise
        raise ProvenanceError("artifact_mismatch", "reference") from error
    return before.st_dev, before.st_ino


def _state(value: dict, field: str) -> None:
    state, reason = value["state"], value["reason"]
    if state == "unknown" and not reason.strip():
        _fail("unknown_reason_required", field)
    if state == "verified" and not value["evidence_refs"]:
        _fail("verification_evidence_required", field)
    if "value" in value:
        if state in {"unknown", "not_applicable"}:
            if value["value"] is not None:
                _fail("unknown_value_must_be_null", field)
        elif not isinstance(value["value"], str) or not value["value"].strip():
            _fail("declared_value_required", field)


def _all_references(value: Any):
    if isinstance(value, dict):
        if set(value) == {"root_id", "path", "sha256", "bytes"}:
            yield value
        else:
            for child in value.values():
                yield from _all_references(child)
    elif isinstance(value, list):
        for child in value:
            yield from _all_references(child)


def _graph(
    value: dict, verified_identities: Mapping[str, tuple[int, int]]
) -> tuple[dict, dict, dict]:
    artifacts = {}
    for node in value["artifacts"]:
        key = node["artifact_id"]
        if key in artifacts:
            _fail("duplicate_artifact_id", "artifacts")
        artifacts[key] = node
    origins = set(value["origin"]["artifact_ids"])
    if any(key not in artifacts or artifacts[key]["kind"] not in _DATA_KINDS for key in origins):
        _fail("invalid_origin", "origin.artifact_ids")
    producer, transforms, parents = {}, {}, {}
    for transform in value["transformations"]:
        tid = transform["transformation_id"]
        if tid in transforms:
            _fail("duplicate_transformation_id", "transformations")
        transforms[tid] = transform
        for key in (*transform["inputs"], *transform["outputs"]):
            if key not in artifacts or artifacts[key]["kind"] not in _DATA_KINDS:
                _fail("undefined_data_artifact", "transformations")
        for key in transform["outputs"]:
            if key in producer or key in origins:
                _fail("multiple_producers", "transformations.outputs")
            producer[key], parents[key] = tid, transform["inputs"]
    if any(
        node["kind"] in {"archive", "member", "data"} and key not in origins and key not in producer
        for key, node in artifacts.items()
    ):
        _fail("disconnected_data_artifact", "artifacts")
    # Iterative DFS: malformed long chains do not exhaust the Python call stack.
    colors = {}
    for key in artifacts:
        stack = [(key, False)]
        while stack:
            current, exiting = stack.pop()
            if exiting:
                colors[current] = 2
                continue
            if colors.get(current) == 1:
                _fail("cyclic_transformations", "transformations")
            if colors.get(current) == 2:
                continue
            colors[current] = 1
            stack.append((current, True))
            stack.extend((p, False) for p in reversed(parents.get(current, [])))
    # Use only verified physical data-reference aliases. Same hash at different
    # files does not imply an alias. Metadata refs remain freely reusable.
    all_classes = {
        key: verified_identities[store.fingerprint(node["reference"])]
        for key, node in artifacts.items()
    }
    classes = {
        key: identity
        for key, identity in all_classes.items()
        if artifacts[key]["kind"] in _DATA_KINDS
    }
    taints = {identity: set() for identity in all_classes.values()}
    successors = {identity: set() for identity in all_classes.values()}
    # A metadata kind is not a way to hide a KNOWN private role on the same
    # actual data file. Ordinary role=metadata sharing contributes no taint.
    for key, identity in all_classes.items():
        if artifacts[key]["role"] in _PRIVATE_ROLES:
            taints[identity].add(artifacts[key]["role"])
    for item in value["loaded"]:
        if item["role"] in _PRIVATE_ROLES and item["artifact_id"] in all_classes:
            taints[all_classes[item["artifact_id"]]].add(item["role"])
    for transform in transforms.values():
        for source in transform["inputs"]:
            successors[classes[source]].update(classes[x] for x in transform["outputs"])
    # Compute the complete closure BEFORE validating any fits. An alias can be
    # declared later in the file/graph, including as an output with private ancestry.
    pending = deque(identity for identity, roles in taints.items() if roles)
    while pending:
        identity = pending.popleft()
        for child in successors[identity]:
            if taints[identity] - taints[child]:
                taints[child].update(taints[identity])
                pending.append(child)
    available = set(origins)
    for i, transform in enumerate(value["transformations"]):
        if transform["ordinal"] != i:
            _fail("transformation_order", "transformations.ordinal")
        if not set(transform["inputs"]) <= available:
            _fail("disconnected_transform", "transformations.inputs")
        role = transform["fit_role"]
        inherited = set.union(*(taints[classes[k]] for k in transform["inputs"]))
        if role in _FORBIDDEN_FIT or (role in _FIT_ROLES and inherited & _PRIVATE_ROLES):
            _fail("forbidden_fit_role", "transformations.fit_role")
        rowmap = transform["private_row_map_id"]
        if rowmap is not None and (
            rowmap not in artifacts
            or artifacts[rowmap]["kind"] != "row_map"
            or artifacts[rowmap]["role"] != "private_map"
        ):
            _fail("invalid_private_row_map", "transformations.private_row_map_id")
        for key in transform["outputs"]:
            available.add(key)
    loaded = {}
    for item in value["loaded"]:
        role, key = item["role"], item["artifact_id"]
        if role in loaded:
            _fail("duplicate_loaded_role", "loaded")
        if key not in available or artifacts[key]["kind"] != "data":
            _fail("invalid_loaded_artifact", "loaded")
        loaded[role] = key
    # Every data transformation participates in a declared terminal lineage.
    needed = set(loaded.values())
    needed.update(
        t["private_row_map_id"] for t in transforms.values() if t["private_row_map_id"] is not None
    )
    identity_map = value["group_identity"]["mapping_artifact_id"]
    if identity_map is not None:
        needed.add(identity_map)
    pending = list(needed)
    while pending:
        for key in parents.get(pending.pop(), []):
            if key not in needed:
                needed.add(key)
                pending.append(key)
    if not origins <= needed or any(not set(t["outputs"]) & needed for t in transforms.values()):
        _fail("disconnected_transform", "transformations")
    for key, kind in [(x, "schema_dictionary") for x in value["schema_dictionary_ids"]]:
        if key not in artifacts or artifacts[key]["kind"] != kind:
            _fail("invalid_schema_dictionary", "schema_dictionary_ids")
    identity = value["group_identity"]["mapping_artifact_id"]
    if identity is not None and (
        identity not in artifacts
        or artifacts[identity]["kind"] != "identity_map"
        or artifacts[identity]["role"] != "private_map"
    ):
        _fail("invalid_identity_map", "group_identity.mapping_artifact_id")
    for field, kind in (("license_artifact_id", "license"), ("readme_artifact_id", "readme")):
        key = value["rights"][field]
        if key is not None and (key not in artifacts or artifacts[key]["kind"] != kind):
            _fail("invalid_rights_artifact", "rights." + field)
    return artifacts, transforms, loaded


@dataclass(frozen=True, init=False)
class ValidatedProvenance:
    """Immutable metadata result. Verification of bytes does not establish its claims."""

    _encoded: bytes
    _summary: bytes

    def as_dict(self) -> dict:
        return json.loads(self._encoded)

    def public_summary(self) -> dict:
        return json.loads(self._summary)

    @property
    def sha256(self) -> str:
        return hashlib.sha256(self._encoded).hexdigest()


def validate_provenance(
    value: dict, *, roots: Mapping[str, Path], loaded_csv: Mapping[str, bytes]
) -> ValidatedProvenance:
    """Validate a manifest against evaluator-authorized roots and actually read CSV bytes.

    ``loaded_csv`` maps the exact declared roles to bytes already read by the
    caller's loader. This validator neither loads adapters nor dispatches code.
    Keep the full result private; publish only ``public_summary()``.
    """
    if not isinstance(roots, Mapping) or not isinstance(loaded_csv, Mapping):
        _fail("trusted_mapping_required", "roots/loaded_csv")
    schema = provenance_schema()
    try:
        encoded = store.json_bytes(value)
    except (TypeError, ValueError) as error:
        raise ProvenanceError("nonfinite_or_nonnative_json", "manifest") from error
    snapshot = json.loads(encoded)
    if snapshot != value:
        _fail("nonnative_json", "manifest")
    value = snapshot
    _structural(value, schema, schema, "manifest")
    for key, fact in value["distribution"].items():
        _state(fact, "distribution." + key)
    for key in ("origin", "sampling", "group_identity"):
        _state(value[key], key)
    retrieved = value["distribution"]["retrieved_at_utc"]
    if retrieved["state"] in {"declared", "verified"}:
        try:
            timestamp = datetime.fromisoformat(retrieved["value"].replace("Z", "+00:00"))
        except ValueError:
            _fail("invalid_retrieval_timestamp", "distribution.retrieved_at_utc")
        if timestamp.tzinfo is None or timestamp.utcoffset() != timezone.utc.utcoffset(timestamp):
            _fail("retrieval_timestamp_not_utc", "distribution.retrieved_at_utc")
    # Verify every distinct data/code/evidence ref before deriving alias groups
    # or a summary. Cache exact references, not content digests at different files.
    refs = list(_all_references(value))
    verified_identities = {}
    for ref in refs:
        key = store.fingerprint(ref)
        if key not in verified_identities:
            verified_identities[key] = _reference(ref, roots)
    artifacts, transforms, loaded = _graph(value, verified_identities)
    rights = value["rights"]
    if rights["license_artifact_id"] is None and rights["rights_state"] != "unknown":
        _fail("missing_license_evidence", "rights")
    if rights["rights_state"] == "unknown" or rights["consent_state"] == "unknown":
        if not rights["unknown_reason"].strip():
            _fail("unknown_reason_required", "rights")
    if any(rights[k] != "unknown" for k in ("rights_state", "consent_state")):
        if not rights["evidence_refs"]:
            _fail("rights_evidence_required", "rights")
    if set(loaded_csv) != set(loaded):
        _fail("loaded_roles_differ", "loaded_csv")
    for role, key in loaded.items():
        content = loaded_csv[role]
        if type(content) is not bytes:
            _fail("loaded_bytes_required", "loaded_csv")
        ref = artifacts[key]["reference"]
        if len(content) != ref["bytes"] or hashlib.sha256(content).hexdigest() != ref["sha256"]:
            _fail("loaded_csv_mismatch", "loaded_csv")
    summary = {
        "schema_version": VERSION,
        "manifest_sha256": hashlib.sha256(encoded).hexdigest(),
        "schema_canonical_sha256": hashlib.sha256(store.json_bytes(schema)).hexdigest(),
        "dataset_id_sha256": store.fingerprint(value["dataset_id"]),
        "artifact_count": len(artifacts),
        "transformation_count": len(transforms),
        "loaded_csv_count": len(loaded),
        "verified_reference_count": len({store.fingerprint(r) for r in refs}),
        "byte_reproducibility": "verified_current_inputs",
        "origin_declared_state": value["origin"]["state"],
        "origin_authenticity": "not_established_by_validator",
        "physical_people_identity": "not_established_by_validator",
        "rights_status": "needs_evidence"
        if rights["rights_state"] == "unknown"
        else rights["rights_state"],
        "consent_declared_state": rights["consent_state"],
        "rights_authenticity": "not_established_by_validator",
        "artifacts": [
            {k: node["reference"][k] for k in ("sha256", "bytes")} | {"kind": node["kind"]}
            for node in value["artifacts"]
        ],
    }
    result = object.__new__(ValidatedProvenance)
    object.__setattr__(result, "_encoded", encoded)
    object.__setattr__(result, "_summary", store.json_bytes(summary))
    return result


def load_provenance(
    path: Path, *, roots: Mapping[str, Path], loaded_csv: Mapping[str, bytes]
) -> ValidatedProvenance:
    """Read finite JSON with the existing artifact reader, then validate it."""
    return validate_provenance(store.read_json(path), roots=roots, loaded_csv=loaded_csv)
