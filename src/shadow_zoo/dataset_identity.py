"""Opt-in record identity diagnostics; no adapter/legacy loader is changed.

All canonical value calculations are owned by record_identity. The result holds
private records/IDs/references; only public_summary() is an export projection.
Counts describe supplied in-memory rows, never inferred original multiplicity.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field

import pandas as pd

from .contracts import TableSchema
from .record_identity import (
    RECORD_IDENTITY_POLICY,
    RecordIdentityError,
    RecordIdentityPolicy,
    _group_record_sha256,
    binding_sha256,
    canonical_json_bytes,
    identity_binding,
    native_scalar,
    record_sha256,
)


@dataclass(frozen=True)
class RecordHashes:
    """Bound private IDs; raw legacy digest lists are not accepted by these APIs."""

    digests: tuple[str, ...] = field(repr=False)
    _binding: bytes = field(repr=False)

    @property
    def binding_sha256(self) -> str:
        return hashlib.sha256(self._binding).hexdigest()

    @property
    def private_binding(self) -> dict:
        return json.loads(self._binding)

    def require_binding(self, schema: TableSchema, policy: RecordIdentityPolicy) -> None:
        if self._binding != canonical_json_bytes(identity_binding(schema, policy)):
            raise RecordIdentityError("identity_binding_mismatch")


def record_hashes_v2(
    frame: pd.DataFrame, schema: TableSchema, policy: RecordIdentityPolicy
) -> RecordHashes:
    """Hash observed scalars without dtype conversion, string parsing or rounding."""
    binding = canonical_json_bytes(identity_binding(schema, policy))
    if (
        type(frame) is not pd.DataFrame
        or frame.empty
        or len(frame.columns) != len(schema.columns)
        or set(frame.columns) != set(schema.columns)
    ):
        raise RecordIdentityError("invalid_visible_table")
    # One captured table/row sequence supplies both validation and hashing.
    # Exact DataFrame and concrete numeric scalar types avoid subclass hooks
    # changing a value between the two stages. This is not a concurrent-write
    # transaction over caller memory; the validated/hash inputs are the rows
    # actually captured, without a second read of the live caller table.
    captured = frame.copy(deep=True)
    rows = tuple(captured.loc[:, schema.columns].itertuples(index=False, name=None))
    # Match the existing category contract, while permitting exact native
    # arbitrary-size numeric integers in object columns for this new helper.
    for index, column in enumerate(schema.columns):
        if column in schema.categorical:
            kinds = {
                "string" if type(native_scalar(row[index])) is str else "number" for row in rows
            }
            if len(kinds) != 1:
                raise RecordIdentityError("mixed_category_kinds")
    digests = tuple(record_sha256(row, schema, policy) for row in rows)
    return RecordHashes(digests, binding)


@dataclass(frozen=True, init=False)
class IdentityDedupResult:
    """Captured private result; mutable accessors return independent copies."""

    _frames: dict = field(repr=False)
    _ids: bytes = field(repr=False)
    _groups: bytes = field(repr=False)
    _diagnostics: bytes = field(repr=False)
    _public: bytes = field(repr=False)

    @property
    def partitions(self) -> dict[str, pd.DataFrame]:
        return {role: frame.copy(deep=True) for role, frame in self._frames.items()}

    @property
    def source_ids(self) -> dict[str, list[str]]:
        return json.loads(self._ids)

    @property
    def group_ids(self) -> dict[str, list[str]] | None:
        return json.loads(self._groups)

    @property
    def private_diagnostics(self) -> dict:
        return json.loads(self._diagnostics)

    def public_summary(self) -> dict:
        """Fixed count/binding projection; no rows, per-row digests or raw names."""
        return json.loads(self._public)


def _roles(partitions: dict, role_order: tuple | list) -> tuple[str, ...]:
    if (
        type(partitions) is not dict
        or (type(role_order) is not tuple and type(role_order) is not list)
        or not role_order
    ):
        raise RecordIdentityError("invalid_role_order")
    if any(type(role) is not str or not role.strip() for role in role_order):
        raise RecordIdentityError("invalid_role_order")
    order = tuple(role_order)
    if len(set(order)) != len(order) or set(order) != set(partitions):
        raise RecordIdentityError("invalid_role_order")
    return order


def _group_roster(
    group_ids: dict | None, group_scope: str | None, order: tuple, frames: dict
) -> dict[str, tuple[str, ...]] | None:
    if group_ids is None:
        if group_scope is not None:
            raise RecordIdentityError("group_scope_without_roster")
        return None
    if (
        type(group_ids) is not dict
        or set(group_ids) != set(order)
        or type(group_scope) is not str
        or not group_scope.strip()
    ):
        raise RecordIdentityError("invalid_group_scope_or_roster")
    result, all_seen = {}, set()
    for role in order:
        ids = group_ids[role]
        if (type(ids) is not tuple and type(ids) is not list) or len(ids) != len(frames[role]):
            raise RecordIdentityError("group_row_alignment")
        if any(type(value) is not str or not value.strip() for value in ids):
            raise RecordIdentityError("invalid_group_identity")
        if all_seen.intersection(ids):
            raise RecordIdentityError("group_crosses_roles")
        all_seen.update(ids)
        result[role] = tuple(ids)
    return result


def deduplicate_v2(
    partitions: dict[str, pd.DataFrame],
    schema: TableSchema,
    policy: RecordIdentityPolicy,
    *,
    role_order: tuple[str, ...] | list[str],
    group_ids: dict[str, tuple[str, ...] | list[str]] | None = None,
    group_scope: str | None = None,
) -> IdentityDedupResult:
    """Retain first value/group-value, with exact private removal references.

    Shared groups across roles are rejected as in the existing grouped loader.
    Scope/roster declarations are not person or event authenticity evidence.
    A fully removed role fails atomically; no alternative sampling is performed.
    """
    order = _roles(partitions, role_order)
    # Hash all inputs before allocating outputs. Capture frames/groups so later
    # caller edits cannot modify the returned diagnostic or export projection.
    batches, frames = {}, {}
    for role in order:
        frame = partitions[role]
        if type(frame) is not pd.DataFrame:
            raise RecordIdentityError("invalid_visible_table")
        frames[role] = frame.copy(deep=True)
        batches[role] = record_hashes_v2(frames[role], schema, policy)
        frames[role] = frames[role].loc[:, schema.columns]
    groups = _group_roster(group_ids, group_scope, order, frames)
    value_binding = binding_sha256(schema, policy)
    dedup_binding = {
        "domain": "shadow-zoo/record-dedup",
        "policy": RECORD_IDENTITY_POLICY,
        "record_binding_sha256": value_binding,
        "role_order": list(order),
        "mode": "complete_record" if groups is None else "same_group_complete_record",
        "group_scope": group_scope,
    }
    seen, kept, ids, retained_groups, profiles, removals = {}, {}, {}, {}, {}, []
    for role in order:
        keep, retained_ids = [], []
        for position, digest in enumerate(batches[role].digests):
            key = (
                digest
                if groups is None
                else _group_record_sha256(
                    digest,
                    record_binding=value_binding,
                    group_id=groups[role][position],
                    group_scope=group_scope,
                )
            )
            source_ref = {"role": role, "position": position}
            if key in seen:
                removals.append({"removed_ref": source_ref, "retained_ref": dict(seen[key])})
            else:
                seen[key] = source_ref
                keep.append(position)
                retained_ids.append(key)
        if not keep:
            raise RecordIdentityError("all_rows_removed")
        kept[role] = frames[role].iloc[keep].reset_index(drop=True)
        ids[role] = retained_ids
        if groups is not None:
            retained_groups[role] = [groups[role][i] for i in keep]
        profiles[role] = {
            "raw_rows": len(frames[role]),
            "retained_rows": len(keep),
            "removed_rows": len(frames[role]) - len(keep),
            "original_source_positions": keep,
        }
    binding_digest = hashlib.sha256(canonical_json_bytes(dedup_binding)).hexdigest()
    diagnostics = {
        "schema_version": "record-dedup-private-v2",
        "identity_binding": identity_binding(schema, policy),
        "dedup_binding": dedup_binding,
        "profiles": profiles,
        "removed_to_retained": removals,
        "input_scope": "observed_in_memory_rows_not_inferred_raw_corpus",
        "physical_people_identity_verified": False,
        "event_identity_verified": False,
    }
    # Build from generated integer counters, never a caller-provided diagnostics
    # dictionary. Role ordinals avoid exposing arbitrary private role names.
    public = {
        "schema_version": "record-dedup-public-v2",
        "policy": RECORD_IDENTITY_POLICY,
        "identity_binding_sha256": value_binding,
        "dedup_binding_sha256": binding_digest,
        "totals": {
            key: sum(profile[key] for profile in profiles.values())
            for key in ("raw_rows", "retained_rows", "removed_rows")
        },
        "roles": [
            {
                "role_index": i,
                **{
                    key: profiles[role][key]
                    for key in ("raw_rows", "retained_rows", "removed_rows")
                },
            }
            for i, role in enumerate(order)
        ],
        "physical_people_identity_verified": False,
        "event_identity_verified": False,
    }
    result = object.__new__(IdentityDedupResult)
    for name, value in {
        "_frames": kept,
        "_ids": canonical_json_bytes(ids),
        "_groups": canonical_json_bytes(retained_groups) if groups is not None else b"null",
        "_diagnostics": canonical_json_bytes(diagnostics),
        "_public": canonical_json_bytes(public),
    }.items():
        object.__setattr__(result, name, value)
    return result
