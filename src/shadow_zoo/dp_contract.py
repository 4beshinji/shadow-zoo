"""Owner-side neighboring multisets and fixed public inputs (Zoo original).

This protocol adapts the domain/visibility requirements of DR2014 Definition
2.4 and GDP2019v3 section 2.1. It runs no mechanism, proves no DP guarantee,
and does not authenticate an owner or the real-world meaning of entity IDs.
"""

from __future__ import annotations

import copy
import hashlib
import json
import math
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Callable

from . import artifacts
from .contracts import TableSchema

PROTOCOL_VERSION = "dp-audit-v1"
PAIR_VERSION = "dp-pair-v1"
OWNER_TABLE_VERSION = "dp-owner-table-v1"
PUBLIC_INPUT_VERSION = "dp-fixed-public-input-v1"
PROVIDER_RESULT_VERSION = "dp-provider-validation-v1"
_SHA = re.compile(r"[0-9a-f]{64}\Z")
_PROTOCOL_FIELDS = {
    "schema_version",
    "game_id",
    "privacy_unit",
    "adjacency",
    "protected_source_scope",
    "public_inputs",
    "joint_transcript",
    "rng_contract",
    "event",
    "claim",
    "bindings",
}
_PUBLIC_ROLES = {"schema", "background", "query", "preprocessing_state", "hyperparameters"}


class DPContractError(ValueError):
    """A private owner diagnostic; it is never an attack input or public report."""

    def __init__(self, code: str, field: str):
        self.details = {"status": "rejected", "reason": code, "field": field}
        super().__init__(f"{code}: {field}")


def _fail(code: str, field: str) -> None:
    raise DPContractError(code, field)


def _fields(value: object, expected: set[str], field: str) -> None:
    if not isinstance(value, dict) or set(value) != expected:
        _fail("invalid_fields", field)


def _text(value: object, field: str) -> None:
    if not isinstance(value, str) or not value.strip():
        _fail("invalid_text", field)


def _sha(value: object, field: str) -> None:
    if not isinstance(value, str) or not _SHA.fullmatch(value):
        _fail("invalid_hash", field)


def _finite_number(value: object) -> bool:
    return type(value) is int or (type(value) is float and math.isfinite(value))


def _schema(value: dict, field: str) -> TableSchema:
    try:
        return TableSchema.from_dict(value)
    except (ValueError, TypeError) as error:
        raise DPContractError("invalid_schema", field) from error


def _ref(value: object, field: str) -> None:
    _fields(value, {"path", "bytes", "sha256"}, field)
    _text(value["path"], field + ".path")
    path = PurePosixPath(value["path"])
    if (
        path.is_absolute()
        or any(p in (".", "..") for p in path.parts)
        or "\\" in value["path"]
        or "\x00" in value["path"]
        or str(path) != value["path"]
    ):
        _fail("unsafe_reference", field)
    if type(value["bytes"]) is not int or value["bytes"] < 0:
        _fail("invalid_reference_size", field)
    _sha(value["sha256"], field + ".sha256")


def _native(value: object, field: str) -> bytes:
    def capture(item, ancestors):
        if item is None or type(item) in (str, bool, int):
            return item
        if type(item) is float and math.isfinite(item):
            return item
        if type(item) in (list, dict):
            identity = id(item)
            if identity in ancestors:
                _fail("not_finite_native_json", field)
            nested = ancestors | {identity}
            if type(item) is list:
                return [capture(element, nested) for element in tuple(item)]
            items = tuple(item.items())
            if all(type(key) is str for key, _ in items):
                return {key: capture(element, nested) for key, element in items}
        _fail("not_finite_native_json", field)

    # Copy only native JSON containers, without caller-defined deepcopy hooks.
    # Serialize the captured values, never a second traversal of caller state.
    return artifacts.json_bytes(capture(value, set()))


def _snapshot(value: object, field: str) -> tuple[bytes, object]:
    encoded = _native(value, field)
    return encoded, json.loads(encoded)


def _pairs(items):
    result = {}
    for key, value in items:
        if key in result:
            _fail("duplicate_json_field", key)
        result[key] = value
    return result


def _read(root: Path, ref: dict, field: str, *, parse: bool = True):
    _ref(ref, field)
    candidate = root / ref["path"]
    if not candidate.resolve().is_relative_to(root) or not candidate.is_file():
        _fail("reference_unavailable", field)
    current = candidate
    while current != root:
        if current.is_symlink():
            _fail("symlink_reference", field)
        current = current.parent
    try:
        content = candidate.read_bytes()
    except OSError as error:
        raise DPContractError("reference_unavailable", field) from error
    if len(content) != ref["bytes"] or hashlib.sha256(content).hexdigest() != ref["sha256"]:
        _fail("reference_bytes_differ", field)
    if not parse:
        return content
    try:
        value = json.loads(
            content,
            object_pairs_hook=_pairs,
            parse_constant=lambda _: _fail("not_finite_native_json", field),
        )
    except (UnicodeError, json.JSONDecodeError) as error:
        raise DPContractError("invalid_json_artifact", field) from error
    _native(value, field)
    return value


def _binding(value: dict, field: str) -> None:
    _fields(value, {"schema_version", "artifact", "evidence_state", "reason"}, field)
    if value["evidence_state"] not in ("unknown", "declared", "reference_verified"):
        _fail("invalid_evidence_state", field)
    _text(value["reason"], field + ".reason")
    if value["artifact"] is None:
        if value["schema_version"] is not None or value["evidence_state"] != "unknown":
            _fail("missing_provider_reference", field)
    else:
        _text(value["schema_version"], field + ".schema_version")
        _ref(value["artifact"], field + ".artifact")


def _validate_protocol(value: dict) -> None:
    _fields(value, _PROTOCOL_FIELDS, "protocol")
    if value["schema_version"] != PROTOCOL_VERSION:
        _fail("unknown_schema_version", "protocol")
    _text(value["game_id"], "game_id")
    unit = value["privacy_unit"]
    _fields(unit, {"unit", "namespace", "identity_scope"}, "privacy_unit")
    for key in unit:
        _text(unit[key], "privacy_unit." + key)
    if unit["unit"].strip().casefold() in ("unknown", "not_established", "not_applicable"):
        _fail("privacy_unit_unverified", "privacy_unit.unit")
    adjacency = value["adjacency"]
    _fields(adjacency, {"kind", "direction"}, "adjacency")
    if (adjacency["kind"], adjacency["direction"]) not in {
        ("add_remove", "add"),
        ("add_remove", "remove"),
        ("replace", "replace"),
    }:
        _fail("unsupported_adjacency", "adjacency")
    scope = value["protected_source_scope"]
    _fields(scope, {"scope_id", "description", "D0", "D1"}, "protected_source_scope")
    for name in ("scope_id", "description"):
        _text(scope[name], "protected_source_scope." + name)
    for name in ("D0", "D1"):
        _ref(scope[name], "protected_source_scope." + name)
    _fields(value["public_inputs"], {"D0", "D1"}, "public_inputs")
    for side, public in value["public_inputs"].items():
        _fields(public, _PUBLIC_ROLES, "public_inputs." + side)
        for role, ref in public.items():
            _ref(ref, "public_inputs." + side + "." + role)
    transcript = value["joint_transcript"]
    _fields(transcript, {"definition", "release_role"}, "joint_transcript")
    _text(transcript["definition"], "joint_transcript.definition")
    if transcript["release_role"] != "mechanism_output_joint_transcript":
        _fail("invalid_transcript_role", "joint_transcript.release_role")
    rng = value["rng_contract"]
    _fields(rng, {"definition", "seed_visibility", "independence_status"}, "rng_contract")
    _text(rng["definition"], "rng_contract.definition")
    if rng["seed_visibility"] not in ("owner_private", "public_transcript") or rng[
        "independence_status"
    ] not in ("not_evaluated", "owner_declared"):
        _fail("invalid_rng_contract", "rng_contract")
    event = value["event"]
    _fields(event, {"role", "definition_ref"}, "event")
    if event["role"] != "event_fixed_before_confirmation":
        _fail("invalid_event_role", "event")
    _ref(event["definition_ref"], "event.definition_ref")
    claim = value["claim"]
    _fields(
        claim, {"kind", "epsilon", "delta", "evidence_refs", "scope", "unknown_reasons"}, "claim"
    )
    _text(claim["scope"], "claim.scope")
    if type(claim["unknown_reasons"]) is not list or any(
        not isinstance(reason, str) or not reason.strip() for reason in claim["unknown_reasons"]
    ):
        _fail("invalid_unknown_reasons", "claim")
    if type(claim["evidence_refs"]) is not list:
        _fail("invalid_evidence_refs", "claim")
    for ref in claim["evidence_refs"]:
        _ref(ref, "claim.evidence_refs")
    if claim["kind"] == "no_formal_guarantee":
        if claim["epsilon"] is not None or claim["delta"] is not None:
            _fail("unexpected_privacy_values", "claim")
    elif claim["kind"] == "declared_formal_upper_bound":
        for key in ("epsilon", "delta"):
            number = claim[key]
            if not _finite_number(number) or number < 0:
                _fail("invalid_privacy_value", "claim." + key)
        if claim["delta"] >= 1 or not claim["evidence_refs"]:
            _fail("invalid_privacy_claim", "claim")
    else:
        _fail("unknown_claim_kind", "claim")
    _fields(value["bindings"], {"provenance", "identity"}, "bindings")
    for name, binding in value["bindings"].items():
        _binding(binding, "bindings." + name)


@dataclass(frozen=True, init=False)
class DPProtocol:
    """Strict immutable declaration; parsing authenticates no evidence."""

    _encoded: bytes

    def __init__(self, value: dict):
        encoded, value = _snapshot(value, "protocol")
        _validate_protocol(value)
        object.__setattr__(self, "_encoded", encoded)

    @classmethod
    def from_dict(cls, value: dict) -> DPProtocol:
        return cls(value)

    def as_dict(self) -> dict:
        return json.loads(self._encoded)

    @property
    def sha256(self) -> str:
        return hashlib.sha256(self._encoded).hexdigest()


@dataclass(frozen=True, init=False)
class NeighborPair:
    """Private references only; actual adjacency requires owner-byte validation."""

    _encoded: bytes

    def __init__(self, value: dict):
        encoded, value = _snapshot(value, "pair")
        _fields(
            value,
            {
                "schema_version",
                "protocol_sha256",
                "owner_inputs",
                "target_units",
                "contribution_refs",
            },
            "pair",
        )
        if value["schema_version"] != PAIR_VERSION:
            _fail("unknown_schema_version", "pair")
        _sha(value["protocol_sha256"], "pair.protocol_sha256")
        _fields(value["owner_inputs"], {"Dbase", "D0", "D1"}, "pair.owner_inputs")
        for name, ref in value["owner_inputs"].items():
            _ref(ref, "pair.owner_inputs." + name)
        for field in ("target_units", "contribution_refs"):
            _fields(value[field], {"D0", "D1"}, "pair." + field)
        for side in ("D0", "D1"):
            unit, ref = value["target_units"][side], value["contribution_refs"][side]
            if unit is None:
                if ref is not None:
                    _fail("target_reference_mismatch", "pair." + side)
            else:
                _text(unit, "pair.target_units." + side)
                _ref(ref, "pair.contribution_refs." + side)
        object.__setattr__(self, "_encoded", encoded)

    @classmethod
    def from_dict(cls, value: dict) -> NeighborPair:
        return cls(value)

    def as_dict(self) -> dict:
        return json.loads(self._encoded)

    @property
    def sha256(self) -> str:
        return hashlib.sha256(self._encoded).hexdigest()


def _rows(value: object, schema: TableSchema, field: str) -> tuple[bytes, ...]:
    if type(value) is not list:
        _fail("invalid_table_rows", field)
    kinds = {name: set() for name in schema.categorical}
    rows = []
    for row in value:
        _fields(row, set(schema.columns), field)
        for column in schema.columns:
            item = row[column]
            if column in schema.numeric:
                if not _finite_number(item):
                    _fail("invalid_numeric_value", field)
            elif type(item) is str:
                kinds[column].add("string")
            elif _finite_number(item):
                kinds[column].add("number")
            else:
                _fail("invalid_category_value", field)
        rows.append(_native([row[name] for name in schema.columns], field))
    if any(len(values) > 1 for values in kinds.values()):
        _fail("mixed_category_types", field)
    return tuple(rows)


@dataclass(frozen=True)
class _OwnerTable:
    schema: TableSchema
    entries: tuple[tuple[str, str, bytes], ...]

    @property
    def multiset(self) -> Counter:
        return Counter(row for _, _, row in self.entries)


def _owner_table(value: dict, field: str) -> _OwnerTable:
    _fields(value, {"schema_version", "schema", "records", "occurrence_ids", "unit_ids"}, field)
    if value["schema_version"] != OWNER_TABLE_VERSION:
        _fail("unknown_schema_version", field)
    schema = _schema(value["schema"], field)
    rows = _rows(value["records"], schema, field)
    for name in ("occurrence_ids", "unit_ids"):
        ids = value[name]
        if type(ids) is not list or len(ids) != len(rows):
            _fail("owner_identity_alignment", field)
        for identity in ids:
            _text(identity, field + "." + name)
    if len(set(value["occurrence_ids"])) != len(rows):
        _fail("source_occurrence_reused", field)
    return _OwnerTable(schema, tuple(zip(value["occurrence_ids"], value["unit_ids"], rows)))


def _public_input(value: dict, role: str):
    _fields(value, {"schema_version", "role", "origin", "payload"}, "public." + role)
    if value["schema_version"] != PUBLIC_INPUT_VERSION:
        _fail("unknown_schema_version", "public." + role)
    if value["role"] != role or value["origin"] != "fixed_public_auxiliary":
        _fail("private_or_hypothesis_input", "public." + role)
    return value["payload"]


def _provider_results(
    protocol: dict, root: Path, verifiers: dict[str, Callable] | None, owner_context: dict
) -> dict:
    verifiers = {} if verifiers is None else verifiers
    if not isinstance(verifiers, dict) or set(verifiers) - {"provenance", "identity"}:
        _fail("unknown_provider_hook", "binding_verifiers")
    verifiers = dict(verifiers)
    results = {}
    for name, binding in protocol["bindings"].items():
        if binding["artifact"] is None:
            results[name] = {
                "status": "unknown",
                "reason": binding["reason"],
                "reference_verified": False,
                "evidence_summary": None,
            }
            continue
        actual = _read(root, binding["artifact"], "bindings." + name)
        if (
            not isinstance(actual, dict)
            or actual.get("schema_version") != binding["schema_version"]
        ):
            _fail("provider_schema_differs", "bindings." + name)
        if name not in verifiers:
            results[name] = {
                "status": "unknown",
                "reason": "provider_validation_not_performed",
                "reference_verified": True,
                "evidence_summary": None,
            }
            continue
        if not callable(verifiers[name]):
            _fail("invalid_provider_hook", name)
        # The hook is trusted owner code, never an import named by metadata.
        # Real Q08/M03 adapters will bind their actual schemas/results here.
        result = verifiers[name](
            copy.deepcopy(actual), copy.deepcopy(binding), copy.deepcopy(owner_context)
        )
        _, result = _snapshot(result, "provider_result")
        _fields(
            result,
            {
                "schema_version",
                "provider",
                "artifact_sha256",
                "validator_source_sha256",
                "status",
                "reason",
                "evidence_summary",
                "owner_binding_sha256",
            },
            "provider_result." + name,
        )
        if result["schema_version"] != PROVIDER_RESULT_VERSION or result["provider"] != name:
            _fail("invalid_provider_result", name)
        if result["artifact_sha256"] != binding["artifact"]["sha256"]:
            _fail("provider_result_not_bound", name)
        if result["owner_binding_sha256"] != artifacts.fingerprint(owner_context):
            _fail("provider_owner_binding_differs", name)
        _sha(result["validator_source_sha256"], "provider_result.source")
        if result["status"] not in ("verified", "unknown"):
            _fail("invalid_provider_result", name)
        _text(result["reason"], "provider_result.reason")
        if not isinstance(result["evidence_summary"], dict):
            _fail("invalid_provider_evidence_summary", name)
        results[name] = {**result, "reference_verified": True}
    return results


@dataclass(frozen=True, init=False)
class ValidatedNeighborPair:
    """A private validation snapshot, not an attestation or execution engine."""

    _encoded: bytes
    _public: bytes

    def __init__(self, diagnostic: dict, public: dict):
        _, snapshot = _snapshot({"diagnostic": diagnostic, "public": public}, "validated_pair")
        object.__setattr__(self, "_encoded", _native(snapshot["diagnostic"], "diagnostic"))
        object.__setattr__(self, "_public", _native(snapshot["public"], "public_payload"))

    def owner_diagnostic(self) -> dict:
        return json.loads(self._encoded)

    def require_execution_ready(self) -> None:
        diagnostic = self.owner_diagnostic()
        if not diagnostic["provider_validation_complete"]:
            _fail("external_validation_pending", "bindings")
        if not diagnostic["owner_unit_scope_confirmed"]:
            _fail("owner_unit_scope_unverified", "privacy_unit")

    def attack_payload(self, release: object) -> dict:
        """Build visible inputs only; it does not execute or authorize an attack.

        ``release`` is the complete declared public mechanism transcript. The
        audited workflow must call require_execution_ready before mechanism runs.
        """
        _, transcript = _snapshot(release, "public_transcript")
        return {"release": transcript, **json.loads(self._public)}


def validate_neighbor_pair(
    protocol: DPProtocol | dict,
    pair: NeighborPair | dict,
    *,
    owner_root: Path,
    binding_verifiers: dict[str, Callable] | None = None,
) -> ValidatedNeighborPair:
    """Read and validate the actual owner multisets before any prediction.

    Missing provider validation remains explicit and blocks execution readiness.
    This validator neither mutates owner files nor writes predictions/reports.
    """
    protocol = protocol if isinstance(protocol, DPProtocol) else DPProtocol(protocol)
    pair = pair if isinstance(pair, NeighborPair) else NeighborPair(pair)
    p, n = protocol.as_dict(), pair.as_dict()
    if n["protocol_sha256"] != protocol.sha256:
        _fail("protocol_hash_differs", "pair.protocol_sha256")
    root = Path(owner_root).resolve()
    if not root.is_dir():
        _fail("owner_root_unavailable", "owner_root")
    tables = {
        name: _owner_table(_read(root, ref, "owner_inputs." + name), "owner_inputs." + name)
        for name, ref in n["owner_inputs"].items()
    }
    universes = {
        side: _owner_table(
            _read(root, p["protected_source_scope"][side], "universe." + side), "universe." + side
        )
        for side in ("D0", "D1")
    }
    schema = tables["Dbase"].schema
    targets = n["target_units"]
    expected_target_presence = {
        "add": (False, True),
        "remove": (True, False),
        "replace": (True, True),
    }[p["adjacency"]["direction"]]
    if tuple(targets[s] is not None for s in ("D0", "D1")) != expected_target_presence:
        _fail("target_adjacency_differs", "target_units")
    contributions = {}
    for side, ref in n["contribution_refs"].items():
        contributions[side] = (
            _OwnerTable(schema, ())
            if ref is None
            else _owner_table(_read(root, ref, "contributions." + side), "contributions." + side)
        )
    all_tables = [*tables.values(), *universes.values(), *contributions.values()]
    identities = {}
    for table in all_tables:
        if table.schema != schema:
            _fail("owner_schema_differs", "owner_inputs")
        for occurrence, unit, row in table.entries:
            identity = (unit, row)
            if occurrence in identities and identities[occurrence] != identity:
                _fail("source_identity_conflict", "owner_inputs")
            identities[occurrence] = identity
        if p["privacy_unit"]["unit"] == "record" and any(
            count != 1 for count in Counter(unit for _, unit, _ in table.entries).values()
        ):
            _fail("record_unit_has_multiple_occurrences", "owner_inputs")
    if any(
        unit in {u for u in targets.values() if u is not None}
        for _, unit, _ in tables["Dbase"].entries
    ):
        _fail("target_contribution_in_base", "Dbase")
    for side in ("D0", "D1"):
        universe = set(universes[side].entries)
        if (
            not set(tables[side].entries) <= universe
            or not set(tables["Dbase"].entries) <= universe
        ):
            _fail("owner_input_outside_scope", side)
        target_rows = tuple(row for row in universes[side].entries if row[1] == targets[side])
        if targets[side] is not None and not target_rows:
            _fail("target_unit_unknown", side)
        if set(contributions[side].entries) != set(target_rows):
            _fail("partial_target_contribution", side)
        expected = tables["Dbase"].entries + contributions[side].entries
        if len({row[0] for row in expected}) != len(expected):
            _fail("source_occurrence_reused", side)
        if set(tables[side].entries) != set(expected):
            _fail("not_declared_neighbor", side)
        if tables[side].multiset != tables["Dbase"].multiset + contributions[side].multiset:
            _fail("not_neighbor_multiset", side)
    public = {}
    for role in sorted(_PUBLIC_ROLES):
        refs = [p["public_inputs"][side][role] for side in ("D0", "D1")]
        values = [_read(root, ref, "public." + role) for ref in refs]
        if (refs[0]["sha256"], refs[0]["bytes"]) != (refs[1]["sha256"], refs[1]["bytes"]):
            _fail("public_input_differs", role)
        if _native(values[0], role) != _native(values[1], role):
            _fail("public_input_differs", role)
        public[role] = _public_input(values[0], role)
    if _schema(public["schema"], "public.schema") != schema:
        _fail("public_schema_differs", "schema")
    for role in ("background", "query"):
        _fields(public[role], {"schema", "records"}, "public." + role)
        table_schema = _schema(public[role]["schema"], "public." + role)
        if role == "background" and table_schema != schema:
            _fail("public_schema_differs", role)
        if any(column not in schema.columns for column in table_schema.columns):
            _fail("public_query_column_unknown", role)
        if (
            tuple(c for c in table_schema.columns if c in schema.numeric) != table_schema.numeric
            or tuple(c for c in table_schema.columns if c in schema.categorical)
            != table_schema.categorical
        ):
            _fail("public_schema_classification_differs", role)
        _rows(public[role]["records"], table_schema, "public." + role)
    event = _read(root, p["event"]["definition_ref"], "event")
    _fields(event, {"schema_version", "role", "definition"}, "event")
    if event["schema_version"] != "dp-event-declaration-v1" or event["role"] != p["event"]["role"]:
        _fail("event_role_differs", "event")
    _text(event["definition"], "event.definition")
    for ref in p["claim"]["evidence_refs"]:
        _read(root, ref, "claim.evidence_refs", parse=False)
    owner_context = {
        "schema_version": "dp-owner-binding-v1",
        "protocol_sha256": protocol.sha256,
        "pair_sha256": pair.sha256,
        "privacy_unit": p["privacy_unit"],
        "owner_inputs": n["owner_inputs"],
        "protected_source_scope": p["protected_source_scope"],
        "contribution_refs": n["contribution_refs"],
        "target_units": n["target_units"],
    }
    providers = _provider_results(p, root, binding_verifiers, owner_context)
    identity_summary = providers["identity"]["evidence_summary"] or {}
    unit_scope_confirmed = (
        p["privacy_unit"]["unit"] == "record"
        or identity_summary.get("unit_scope_state") == "verified_within_scope"
    )
    delta = tables["D1"].multiset.copy()
    delta.subtract(tables["D0"].multiset)
    row_distance = sum(abs(count) for count in delta.values())
    diagnostic = {
        "schema_version": "dp-pair-validation-v1",
        "status": "structurally_valid",
        "protocol_sha256": protocol.sha256,
        "pair_sha256": pair.sha256,
        "privacy_unit": p["privacy_unit"],
        "adjacency": p["adjacency"],
        "record_counts": {key: len(table.entries) for key, table in tables.items()},
        "contribution_counts": {key: len(table.entries) for key, table in contributions.items()},
        "row_multiset_l1_distance": row_distance,
        "degenerate_visible_pair": row_distance == 0,
        "declared_unit_operations": 1,
        "provider_results": providers,
        "provider_validation_complete": all(r["status"] == "verified" for r in providers.values()),
        "owner_binding": owner_context,
        "owner_binding_sha256": artifacts.fingerprint(owner_context),
        "owner_unit_scope_confirmed": unit_scope_confirmed,
        "owner_unit_scope_reason": "record_occurrences_checked"
        if p["privacy_unit"]["unit"] == "record"
        else "owner_scope_reviewed"
        if unit_scope_confirmed
        else "entity_scope_evidence_unknown",
        "physical_identity_authenticated": False,
        "mechanism_trials_executed": 0,
        "formal_privacy_guarantee": None,
    }
    return ValidatedNeighborPair(diagnostic, public)
