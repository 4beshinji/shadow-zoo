"""Zoo-original utility-split-v1 metadata preparation; no learner or loader dispatch.

Call dataset_provenance.validate_provenance with evaluator-authorized roots and
actually loaded CSV bytes first. This API checks the supplied, hash-bound metadata;
it does not authenticate its owner, physical people, timestamps or clinical meaning.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from . import artifacts as store
from .dataset_provenance import ValidatedProvenance

VERSION = "utility-split-v1"
ROLES = frozenset(
    {
        "D",
        "B",
        "V_u",
        "V_g",
        "T",
        "replacement_control",
        "S_train",
        "S_validation",
        "real_train",
        "real_validation",
        "fit",
        "selection",
        "calibration",
    }
)
PURPOSES = frozenset(
    {"source", "fit", "selection", "calibration", "replacement_control", "evaluation"}
)


class UtilityContractError(ValueError):
    """A finite, reason-coded preparation failure."""

    def __init__(self, reason: str, field: str):
        self.reason, self.field = reason, field
        super().__init__(f"{reason}: {field}")


def _fail(reason: str, field: str) -> None:
    raise UtilityContractError(reason, field)


def _fields(value: Any, keys: set[str], field: str) -> None:
    if type(value) is not dict or set(value) != keys:
        _fail("fields_differ", field)


def _text(value: Any, field: str) -> None:
    if type(value) is not str or not value.strip():
        _fail("nonempty_exact_string_required", field)


def _digest(value: Any, field: str) -> None:
    if type(value) is not str or re.fullmatch("[a-f0-9]{64}", value) is None:
        _fail("invalid_digest", field)


def _time(value: Any, field: str) -> datetime:
    _text(value, field)
    try:
        result = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        _fail("invalid_timestamp", field)
    if result.tzinfo is None or result.utcoffset() != timezone.utc.utcoffset(result):
        _fail("utc_timestamp_required", field)
    return result


def _json(content: bytes, field: str) -> Any:
    if type(content) is not bytes:
        _fail("metadata_bytes_required", field)

    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                _fail("duplicate_json_key", field)
            result[key] = value
        return result

    def reject(_):
        _fail("nonfinite_json", field)

    try:
        value = json.loads(content, object_pairs_hook=pairs, parse_constant=reject)
        store.json_bytes(value)
    except (ValueError, TypeError, UnicodeError) as error:
        if isinstance(error, UtilityContractError):
            raise
        raise UtilityContractError("invalid_metadata_json", field) from error
    return value


def _bound_metadata(content: bytes, key: str, kind: str, artifacts: dict, field: str) -> Any:
    if key not in artifacts or artifacts[key]["kind"] != kind:
        _fail("metadata_artifact_kind", field)
    ref = artifacts[key]["reference"]
    if type(content) is not bytes or (
        hashlib.sha256(content).hexdigest() != ref["sha256"] or len(content) != ref["bytes"]
    ):
        _fail("metadata_source_mismatch", field)
    return _json(content, field)


@dataclass(frozen=True, init=False)
class UtilitySplitManifest:
    """Prepared private metadata with a deliberately limited public projection."""

    _encoded: bytes
    _summary: bytes

    def as_dict(self) -> dict:
        return json.loads(self._encoded)

    def public_summary(self) -> dict:
        return json.loads(self._summary)

    @property
    def sha256(self) -> str:
        return hashlib.sha256(self._encoded).hexdigest()


def prepare_utility_split(
    value: dict,
    *,
    provenance: ValidatedProvenance,
    authority: Mapping[str, dict],
    custody_bytes: bytes,
    dictionary_bytes: bytes,
    identity_bytes: bytes | None = None,
) -> UtilitySplitManifest:
    """Prepare explicit split metadata against independently supplied role authority.

    ``authority`` is evaluator-owned input, never extracted from ``value``. Each
    role binds provenance role, source SHA256 and allowed purposes. The provenance
    result binds authorized roots and the loader's actual CSV bytes; custody maps
    bind record/entity/facility/timing declarations to verified metadata artifacts.
    Such a binding establishes consistency, not factual independence or permissions.
    Exact strings are compared without stripping, case folding or Unicode changes.
    """
    if not isinstance(provenance, ValidatedProvenance):
        _fail("validated_provenance_required", "provenance")
    if not isinstance(authority, Mapping):
        _fail("independent_role_authority_required", "authority")
    try:
        encoded = store.json_bytes(value)
        snapshot = _json(encoded, "manifest")
        if snapshot != value:
            _fail("native_finite_json_required", "manifest")
        value = snapshot
    except (TypeError, ValueError) as error:
        if isinstance(error, UtilityContractError):
            raise
        raise UtilityContractError("native_finite_json_required", "manifest") from error
    _fields(
        value,
        {
            "schema_version",
            "game",
            "arm",
            "provenance_sha256",
            "record_namespace",
            "custody_artifact_id",
            "dictionary_artifact_id",
            "roles",
            "preprocessing_reference",
            "universe_reference",
            "target",
            "features",
            "prediction_at",
            "endpoint_at",
        },
        "manifest",
    )
    if value["schema_version"] != VERSION:
        _fail("unsupported_schema_version", "schema_version")
    for field in ("game", "arm", "custody_artifact_id", "dictionary_artifact_id"):
        _text(value[field], field)
    if value["game"] not in {"record_disjoint", "independent_patient", "future_visit"}:
        _fail("unsupported_game", "game")
    if value["arm"] not in {"S", "B", "B+S", "real-train"}:
        _fail("unsupported_arm", "arm")
    _digest(value["provenance_sha256"], "provenance_sha256")
    if value["provenance_sha256"] != provenance.sha256:
        _fail("provenance_binding_mismatch", "provenance_sha256")
    _text(value["record_namespace"], "record_namespace")
    p = provenance.as_dict()
    artifacts = {item["artifact_id"]: item for item in p["artifacts"]}
    loaded = {item["role"]: item["artifact_id"] for item in p["loaded"]}
    custody = _bound_metadata(
        custody_bytes, value["custody_artifact_id"], "row_map", artifacts, "custody"
    )
    _fields(custody, {"record_namespace", "roles"}, "custody")
    if custody["record_namespace"] != value["record_namespace"]:
        _fail("record_namespace_mismatch", "custody")
    dictionary_key = value["dictionary_artifact_id"]
    if dictionary_key not in p["schema_dictionary_ids"]:
        _fail("undeclared_dictionary", "dictionary_artifact_id")
    dictionary = _bound_metadata(
        dictionary_bytes, dictionary_key, "schema_dictionary", artifacts, "dictionary"
    )
    _fields(dictionary, {"columns"}, "dictionary")
    if type(dictionary["columns"]) is not dict:
        _fail("dictionary_columns_required", "dictionary")
    prediction = _time(value["prediction_at"], "prediction_at")
    endpoint = _time(value["endpoint_at"], "endpoint_at")
    if endpoint < prediction:
        _fail("endpoint_precedes_prediction", "endpoint_at")
    _text(value["target"], "target")
    features = value["features"]
    if (
        type(features) is not list
        or any(type(x) is not str for x in features)
        or len(features) != len(set(features))
    ):
        _fail("unique_features_required", "features")
    for key in [value["target"], *features]:
        _text(key, "column")
        if key not in dictionary["columns"]:
            _fail("missing_dictionary_column", "dictionary")
    for key, column in dictionary["columns"].items():
        _text(key, "dictionary.column")
        _fields(column, {"role", "copy_of", "available_at"}, "dictionary.column")
        if column["role"] not in {"feature", "target", "identifier", "endpoint"}:
            _fail("unknown_dictionary_role", "dictionary.column")
        if column["copy_of"] is not None:
            _text(column["copy_of"], "dictionary.copy_of")
            if column["copy_of"] not in dictionary["columns"]:
                _fail("unknown_copy_source", "dictionary.copy_of")
        _time(column["available_at"], "dictionary.available_at")
    if dictionary["columns"][value["target"]]["role"] != "target":
        _fail("target_role_required", "target")
    for feature in features:
        seen, current = set(), feature
        while current is not None:
            if current in seen:
                _fail("dictionary_copy_cycle", "features")
            seen.add(current)
            column = dictionary["columns"][current]
            if current == value["target"] or column["role"] in {"target", "endpoint"}:
                _fail("target_or_endpoint_feature", "features")
            if _time(column["available_at"], "dictionary.available_at") > prediction:
                _fail("feature_unavailable_at_prediction", "features")
            current = column["copy_of"]
        if dictionary["columns"][feature]["role"] != "feature":
            _fail("feature_role_required", "features")
    roles = value["roles"]
    if type(roles) is not dict or not roles or "T" not in roles or set(roles) - ROLES:
        _fail("invalid_roles", "roles")
    if type(custody["roles"]) is not dict or set(custody["roles"]) != set(roles):
        _fail("custody_roles_differ", "custody")
    rows = {}
    for role, item in roles.items():
        _fields(
            item,
            {"provenance_role", "source_artifact_id", "source_sha256", "purposes", "records"},
            "role",
        )
        if role not in authority:
            _fail("missing_role_authority", "authority")
        allowed = authority[role]
        _fields(allowed, {"provenance_role", "source_sha256", "purposes"}, "authority.role")
        _digest(item["source_sha256"], "role.source_sha256")
        _text(item["source_artifact_id"], "role.source_artifact_id")
        _text(item["provenance_role"], "role.provenance_role")
        key = item["source_artifact_id"]
        if loaded.get(item["provenance_role"]) != key or key not in artifacts:
            _fail("loaded_source_binding_mismatch", "role")
        if artifacts[key]["reference"]["sha256"] != item["source_sha256"] or any(
            allowed[k] != item[k] for k in ("provenance_role", "source_sha256")
        ):
            _fail("role_authority_source_mismatch", "role")
        for purposes in [item["purposes"], allowed["purposes"]]:
            if (
                type(purposes) is not list
                or not purposes
                or any(type(x) is not str for x in purposes)
                or len(purposes) != len(set(purposes))
                or set(purposes) - PURPOSES
            ):
                _fail("invalid_purposes", "role.purposes")
        if not set(item["purposes"]) <= set(allowed["purposes"]):
            _fail("insufficient_role_authority", "role")
        if (role == "T" and item["purposes"] != ["evaluation"]) or (
            role != "T" and "evaluation" in item["purposes"]
        ):
            _fail("evaluation_role_violation", "role")
        if role == "replacement_control" and item["purposes"] != ["replacement_control"]:
            _fail("replacement_control_purpose", "role")
        records = item["records"]
        if type(records) is not list or records != custody["roles"][role]:
            _fail("custody_records_mismatch", "role.records")
        rows[role] = {}
        for row in records:
            _fields(
                row,
                {"record_id", "entity_id", "facility_id", "observed_at", "available_at"},
                "record",
            )
            _text(row["record_id"], "record.record_id")
            for field in ("entity_id", "facility_id"):
                if row[field] is not None:
                    _text(row[field], "record." + field)
            if row["record_id"] in rows[role]:
                _fail("duplicate_record", "record")
            observed = None if row["observed_at"] is None else _time(row["observed_at"], "record")
            available = (
                None if row["available_at"] is None else _time(row["available_at"], "record")
            )
            if observed is not None and available is not None and available < observed:
                _fail("availability_precedes_observation", "record")
            if role != "T" and available is not None and available > prediction:
                _fail("fit_record_unavailable_at_prediction", "record")
            rows[role][row["record_id"]] = row
    if not rows["T"]:
        _fail("evaluation_records_required", "T")
    for role in set(rows) - {"T"}:
        if set(rows[role]) & set(rows["T"]):
            _fail("evaluation_record_overlap", role)
    for field in ("preprocessing_reference", "universe_reference"):
        refs = value[field]
        if (
            type(refs) is not list
            or not refs
            or any(type(x) is not str for x in refs)
            or len(refs) != len(set(refs))
            or set(refs) - set(roles)
            or "T" in refs
        ):
            _fail("invalid_fit_reference", field)
        permitted = {
            "S": {"S_train"},
            "B": {"B"},
            "B+S": {"B", "S_train"},
            "real-train": {"real_train"},
        }[value["arm"]]
        if not set(refs) <= permitted or (value["arm"] != "B+S" and set(refs) != permitted):
            _fail("arm_reference_violation", field)
        if any("fit" not in roles[role]["purposes"] for role in refs):
            _fail("reference_not_fit_authorized", field)
    entity_scope = "not_established_record_only"
    if value["game"] != "record_disjoint":
        identity = p["group_identity"]
        if identity["state"] not in {"declared", "verified"} or identity["unit"] != "person":
            _fail("missing_entity_lineage", "group_identity")
        _text(identity["namespace"], "group_identity.namespace")
        mapping = _bound_metadata(
            identity_bytes, identity["mapping_artifact_id"], "identity_map", artifacts, "identity"
        )
        _fields(mapping, {"namespace", "record_entities"}, "identity")
        if (
            mapping["namespace"] != identity["namespace"]
            or type(mapping["record_entities"]) is not dict
        ):
            _fail("entity_namespace_mismatch", "identity")
        for role_rows in rows.values():
            for record_id, row in role_rows.items():
                if (
                    row["entity_id"] is None
                    or mapping["record_entities"].get(record_id) != row["entity_id"]
                ):
                    _fail("missing_entity_lineage", "record")
        t_entities = {row["entity_id"] for row in rows["T"].values()}
        for role in set(rows) - {"T"}:
            for row in rows[role].values():
                if row["entity_id"] not in t_entities:
                    continue
                if value["game"] == "independent_patient":
                    _fail("evaluation_entity_overlap", role)
                earlier = _time(row["observed_at"], "future_visit.observed_at")
                visible = _time(row["available_at"], "future_visit.available_at")
                for target in rows["T"].values():
                    if target["entity_id"] == row["entity_id"] and (
                        earlier >= _time(target["observed_at"], "future_visit.T.observed_at")
                        or visible > prediction
                        or visible > _time(target["observed_at"], "future_visit.T")
                    ):
                        _fail("future_visit_order_violation", role)
        if value["game"] == "future_visit":
            for row in (row for records in rows.values() for row in records.values()):
                _time(row["observed_at"], "future_visit.observed_at")
                _time(row["available_at"], "future_visit.available_at")
        entity_scope = "declared_lineage_checked_not_authenticated"
    summary = {
        "schema_version": VERSION,
        "manifest_sha256": hashlib.sha256(encoded).hexdigest(),
        "provenance_sha256": provenance.sha256,
        "game": value["game"],
        "arm": value["arm"],
        "role_record_counts": {role: len(records) for role, records in rows.items()},
        "record_disjointness": "checked_against_declared_custody",
        "entity_scope": entity_scope,
        "physical_people_independence": "not_established_by_validator",
        "source_authenticity": "not_established_by_validator",
        "runtime_connected": False,
        "authority_sha256": store.fingerprint(dict(authority)),
    }
    result = object.__new__(UtilitySplitManifest)
    object.__setattr__(result, "_encoded", encoded)
    object.__setattr__(result, "_summary", store.json_bytes(summary))
    return result
