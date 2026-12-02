"""Explicit hierarchical groups and finite whole-entity allocation (Zoo original).

Game semantics belong to study_contract.GameSignature. This module owns hierarchy
validation, assignment and its private provenance, not a second task executor.
"""

from __future__ import annotations

import copy
import json
import random
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from . import artifacts as store
from .contracts import HierarchicalDatasetBundle, TableSchema
from .method_audit import MethodAudits, contract_hash
from .study_contract import GameSignature

VERSION = "shadow-zoo-group-protocol-v2"
CONFIG_VERSIONS = {"shadow-zoo-mia-group-v2", "shadow-zoo-aia-group-v2"}
_FIELDS = {
    "schema_version",
    "game_signature",
    "entity_levels",
    "parent_edges",
    "level_namespaces",
    "identity_scope",
    "time_scope",
    "budget_unit",
    "budget_policy",
}


class GroupProtocolError(ValueError):
    """A malformed hierarchy, unsupported relationship or proved infeasible budget."""

    def __init__(self, code: str, message: str):
        self.code = code
        super().__init__(f"{code}: {message}")


class AllocationResourceError(RuntimeError):
    """Search was not completed; this is not a proof of budget infeasibility."""

    code = "resource_unavailable"


def _error(message: str, code: str = "invalid_group_protocol") -> None:
    raise GroupProtocolError(code, message)


def _object(value: Any, fields: set[str], field: str) -> None:
    if not isinstance(value, dict) or set(value) != fields:
        _error(f"{field} fields differ")


def _name(value: Any, field: str) -> None:
    if not isinstance(value, str) or not value.strip():
        _error(f"{field} must be a nonblank string")


@dataclass(frozen=True, init=False)
class GroupProtocolV2:
    """An immutable serialized declaration; properties return independent copies."""

    _encoded: bytes

    def __init__(self, value: dict):
        _object(value, _FIELDS, "group_protocol")
        if value["schema_version"] != VERSION:
            _error("group_protocol version differs")
        game = GameSignature.from_dict(value["game_signature"])
        levels = value["entity_levels"]
        if not isinstance(levels, list) or not levels:
            _error("entity_levels must be a nonempty array")
        for level in levels:
            _name(level, "entity_levels")
        if len(set(levels)) != len(levels) or "record" not in levels:
            _error("entity_levels must be unique and include record")
        for field in (
            "split_unit",
            "membership_unit",
            "score_aggregation_unit",
            "privacy_unit",
            "independent_cluster_unit",
        ):
            unit = getattr(game, field)
            if unit is not None and unit not in levels:
                _error(f"{field} is not a declared entity level")
        if value["budget_unit"] not in levels or value["budget_policy"] not in (
            "exact",
            "at_least",
        ):
            _error("budget unit/policy differs")
        edges = value["parent_edges"]
        if not isinstance(edges, list):
            _error("parent_edges must be an array")
        parents = {}
        for edge in edges:
            _object(edge, {"child_level", "parent_level", "edge_type"}, "parent_edges")
            if edge["edge_type"] != "tree_parent":
                _error("edge needs a supported typed relationship", "unsupported_relationship")
            child, parent = edge["child_level"], edge["parent_level"]
            if child not in levels or parent not in levels or child == parent or child in parents:
                _error("parent edge has undefined/repeated child or self edge")
            parents[child] = parent
        for start in levels:
            seen, current = set(), start
            while current in parents:
                if current in seen:
                    _error("cyclic entity-level parents")
                seen.add(current)
                current = parents[current]
        ancestry, current = {"record"}, "record"
        while current in parents:
            current = parents[current]
            ancestry.add(current)
        if ancestry != set(levels):
            _error("tree profile requires connected record ancestry", "unsupported_relationship")
        _object(value["level_namespaces"], set(levels), "level_namespaces")
        for namespace in value["level_namespaces"].values():
            _name(namespace, "level_namespaces")
        identity = value["identity_scope"]
        _object(
            identity,
            {
                "scope_id",
                "entity_namespace",
                "issuer",
                "canonicalization",
                "evidence_state",
                "reason",
                "evidence_refs",
            },
            "identity_scope",
        )
        for field in ("scope_id", "entity_namespace", "issuer"):
            _name(identity[field], f"identity_scope.{field}")
        if (
            identity["scope_id"] != game.identity_scope
            or identity["entity_namespace"] != game.entity_namespace
        ):
            _error("identity scope/namespace differs from game signature")
        if identity["canonicalization"] != "exact":
            from .groups import IdentityPolicyV2, IdentityV2Error

            try:
                policy = IdentityPolicyV2(identity["canonicalization"])
            except IdentityV2Error as error:
                _error(str(error), "unsupported_canonicalization")
            if (
                policy.as_dict()["namespace"] != identity["entity_namespace"]
                or policy.as_dict()["scope_id"] != identity["scope_id"]
            ):
                _error("canonicalization namespace/scope differs")
        self._evidence(identity, "identity_scope")
        if not isinstance(identity["evidence_refs"], list):
            _error("identity_scope.evidence_refs must be an array")
        from .study_contract import _artifact_ref

        for ref in identity["evidence_refs"]:
            _artifact_ref(ref, game.game_id, "identity_scope.evidence_refs")
        if identity["evidence_state"] == "verified" and not identity["evidence_refs"]:
            _error("claimed verified identity needs owner evidence references")
        time = value["time_scope"]
        _object(
            time,
            {"scope_id", "description", "evidence_state", "reason", "evidence_refs"},
            "time_scope",
        )
        for field in ("scope_id", "description"):
            _name(time[field], f"time_scope.{field}")
        self._evidence(time, "time_scope")
        if not isinstance(time["evidence_refs"], list):
            _error("time_scope.evidence_refs must be an array")
        for ref in time["evidence_refs"]:
            _artifact_ref(ref, game.game_id, "time_scope.evidence_refs")
        if time["evidence_state"] == "verified" and not time["evidence_refs"]:
            _error("claimed verified time scope needs owner evidence references")
        try:
            encoded = store.json_bytes(value)
        except (ValueError, TypeError) as error:
            _error(f"protocol is not finite JSON: {error}")
        if json.loads(encoded) != value:
            _error("protocol must use native JSON values and string keys")
        object.__setattr__(self, "_encoded", encoded)

    @staticmethod
    def _evidence(value: dict, field: str) -> None:
        if value["evidence_state"] not in ("declared", "verified", "unknown"):
            _error(f"{field}.evidence_state differs")
        if not isinstance(value["reason"], str) or (
            value["evidence_state"] == "unknown" and not value["reason"].strip()
        ):
            _error(f"{field}.reason required for unknown evidence")

    @classmethod
    def from_dict(cls, value: dict) -> GroupProtocolV2:
        return cls(value)

    def as_dict(self) -> dict:
        return json.loads(self._encoded)

    @property
    def game(self) -> GameSignature:
        return GameSignature.from_dict(self.as_dict()["game_signature"])

    @property
    def levels(self) -> tuple[str, ...]:
        return tuple(self.as_dict()["entity_levels"])

    @property
    def sha256(self) -> str:
        return store.fingerprint(self.as_dict())


@dataclass(frozen=True)
class RowIdentity:
    partition: str
    index: int
    source_id: str
    level_ids: tuple[str, ...]


def validate_bundle(bundle: HierarchicalDatasetBundle, protocol: GroupProtocolV2) -> tuple:
    """Validate row/source alignment, tree parents and private identity separation."""
    if not isinstance(bundle, HierarchicalDatasetBundle):
        _error("v2 requires HierarchicalDatasetBundle")
    if not isinstance(bundle.identity_columns, (tuple, list)):
        _error("identity_columns must be explicit private column names")
    for name in bundle.identity_columns:
        _name(name, "identity_columns")
    if set(bundle.partitions) != set(bundle.source_ids) or set(bundle.partitions) != set(
        bundle.level_ids
    ):
        _error("hierarchy partitions/source IDs differ")
    if set(bundle.identity_columns) & set(bundle.schema.columns):
        _error("private identity column is in visible schema")
    if set(protocol.levels) & set(bundle.schema.columns) or {
        f"{level}_id" for level in protocol.levels
    } & set(bundle.schema.columns):
        _error("entity ID column is in visible schema")
    identity_policy = protocol.as_dict()["identity_scope"]["canonicalization"]
    if "identity_v2" in bundle.custody and not isinstance(identity_policy, dict):
        _error(
            "canonical custody requires its versioned identity policy", "invalid_identity_custody"
        )
    if isinstance(identity_policy, dict):
        from .groups import IdentityPolicyV2, verify_identity_custody_v2

        if bundle.custody.get("physical_people_identity_verified") is not False:
            from .groups import IdentityV2Error

            raise IdentityV2Error(
                "invalid_custody", "v2 labels do not establish physical authenticity"
            )
        custody = bundle.custody.get("identity_v2")
        if not isinstance(custody, dict):
            from .groups import IdentityV2Error

            raise IdentityV2Error("invalid_custody", "raw identity custody required")
        verify_identity_custody_v2(
            bundle.level_ids, custody, IdentityPolicyV2(identity_policy),
            source_sha256=identity_source_binding_v2(bundle, protocol, custody.get("raw_ids")),
        )
    source_ids, rows, parent_values = set(), [], {}
    declared = protocol.as_dict()
    for split in sorted(bundle.partitions):
        frame, ids, levels = (
            bundle.partitions[split],
            bundle.source_ids[split],
            bundle.level_ids[split],
        )
        _object(levels, set(protocol.levels), "level_ids")
        if not isinstance(ids, (list, tuple)) or not len(frame) or len(ids) != len(frame):
            _error("source IDs/rows differ or partition is empty")
        for level, names in levels.items():
            if not isinstance(names, (tuple, list)) or len(names) != len(frame):
                _error("level IDs must align with every source row")
            for name in names:
                _name(name, f"level_ids.{level}")
            for column in frame.columns:
                if all(
                    isinstance(v, str) and v == name
                    for v, name in zip(frame[column].tolist(), names, strict=True)
                ):
                    _error("aligned private entity IDs are exposed as a visible column")
        if list(levels["record"]) != list(ids):
            _error("record level must match ordered source IDs")
        for i, sid in enumerate(ids):
            _name(sid, "source_ids")
            if sid in source_ids:
                _error("source record identity reused")
            source_ids.add(sid)
            rows.append(
                RowIdentity(split, i, sid, tuple(levels[level][i] for level in protocol.levels))
            )
        for edge in declared["parent_edges"]:
            child, parent = edge["child_level"], edge["parent_level"]
            for a, b in zip(levels[child], levels[parent], strict=True):
                key = (child, a)
                if key in parent_values and parent_values[key] != b:
                    _error("an entity has conflicting parents in the declared time scope")
                parent_values[key] = b
    return tuple(rows)


def dataset_binding(bundle: HierarchicalDatasetBundle, protocol: GroupProtocolV2) -> str:
    """Bind actual visible data, ordered identity maps and custody, not just parameters."""
    validate_bundle(bundle, protocol)
    return store.fingerprint(
        {
            "schema": bundle.schema.as_dict(),
            "source_ids": bundle.source_ids,
            "level_ids": bundle.level_ids,
            "custody": bundle.custody,
            "identity_columns": list(bundle.identity_columns),
            "tables": {k: v.to_dict("records") for k, v in bundle.partitions.items()},
        }
    )


def connection_contract(config: dict, schema: TableSchema, sources: list[dict]) -> dict:
    """Setting-specific group connection; method/extension source closure is bound."""
    result = {
        "schema_version": "group-v2-connection-v1",
        "schema": schema.as_dict(),
        "source_contract": copy.deepcopy(sources),
        "settings": {
            k: copy.deepcopy(config[k])
            for k in (
                "schema_version",
                "task",
                "dataset",
                "generator",
                "attack",
                "group",
                "group_protocol",
                "allocation",
                "member_count",
                "background_count",
                "fold_counts",
                "rare",
                "baseline",
            )
        },
        "attribute": copy.deepcopy(config.get("attribute")),
        "background_source": config.get("background_source", "episode"),
        "target_fpr": config.get("target_fpr"),
        "execution": copy.deepcopy(config.get("execution")),
    }

    if "group_uncertainty" in config:
        result["settings"]["group_uncertainty"] = copy.deepcopy(config["group_uncertainty"])
    return result


def require_connection_audit(config: dict, schema: TableSchema, sources: list[dict]) -> dict:
    contract = connection_contract(config, schema, sources)
    key = "group-v2:" + contract_hash(contract)
    return MethodAudits(config["group_audit"], Path(__file__).parent).require({key: contract})


def validate_setting(config: dict, schema: TableSchema | None = None) -> GroupProtocolV2:
    """Bind semantics to this observational row-prediction/group-scoring adapter."""
    protocol = GroupProtocolV2(config["group_protocol"])
    game = protocol.game
    if game.intervention != "observational_membership" or game.query_unit != "record":
        _error("runner v2 supports observational membership and row queries", "unsupported_game")
    mia = config["task"] == "release_mia_group"
    expected = "shadow-zoo-mia-group-v2" if mia else "shadow-zoo-aia-group-v2"
    if config["schema_version"] != expected:
        _error("task and v2 schema differ")
    _object(config["allocation"], {"max_states"}, "allocation")
    limit = config["allocation"]["max_states"]
    if type(limit) is not int or limit < 1:
        _error("allocation.max_states must be a positive resource budget")
    if game.weighting != "equal_group_within_fold":
        _error("declared score weighting differs from this adapter", "unsupported_metric")
    expected_aggregation = config["group"]["aggregation"] if mia else "mean_record_loss"
    if game.aggregation != expected_aggregation:
        _error("declared aggregation differs from executed score/loss aggregation")
    if mia:
        if (
            game.metric != "AUROC"
            or game.fpr_unit != game.score_aggregation_unit
            or game.target_fpr != config["target_fpr"]
            or game.fpr_policy != "higher-quantile-strict-gt-v1"
        ):
            _error("MIA metric/FPR policy differs from this adapter", "unsupported_metric")
    elif game.fpr_policy != "not_applicable":
        _error("AIA does not execute an FPR policy", "unsupported_metric")
    if schema is not None:
        columns = config["attribute"]["known_columns"] if not mia else list(schema.columns)
        if list(game.query_columns) != columns:
            _error("declared query column order differs")
        if not mia:
            metric = "MAE" if config["attribute"]["target"] in schema.numeric else "error"
            if game.metric != metric:
                _error("declared AIA loss differs from executed loss", "unsupported_metric")
    return protocol


def _scope(game: GameSignature, slot: dict) -> tuple:
    if game.split_scope == "all_roles":
        return ()
    if game.split_scope == "within_role":
        return (slot["role"],)
    return (slot["role"], slot["fold"])


def _blocks(rows: tuple[RowIdentity, ...], protocol: GroupProtocolV2) -> list[tuple]:
    """Connected membership/split blocks; no complete entity can be partly used."""
    game, levels = protocol.game, protocol.levels
    indices = {level: i for i, level in enumerate(levels)}
    owners, parent = {}, list(range(len(rows)))

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    merge_levels = [game.membership_unit]
    if game.split_scope == "all_roles":
        merge_levels.append(game.split_unit)
    for i, row in enumerate(rows):
        for level in merge_levels:
            key = (level, row.level_ids[indices[level]])
            if key in owners:
                parent[root(i)] = root(owners[key])
            else:
                owners[key] = i
    result = {}
    for i, row in enumerate(rows):
        result.setdefault(root(i), []).append(row)
    return [tuple(sorted(block, key=lambda r: r.source_id)) for block in result.values()]


def allocate(
    bundle: HierarchicalDatasetBundle,
    protocol: GroupProtocolV2,
    slots: list[dict],
    *,
    seed: int,
    max_states: int,
) -> dict:
    """Find a feasible exact or minimum-overfill whole-block assignment.

    Complete finite search distinguishes proven infeasibility from resource
    exhaustion. Seed changes deterministic tie ordering, not feasibility.
    """
    rows = validate_bundle(bundle, protocol)
    if type(seed) is not int or seed < 0 or type(max_states) is not int or max_states < 1:
        _error("allocation seed/resource limit differs")
    if not isinstance(slots, list) or not slots:
        _error("allocation needs explicit slots")
    slot_keys = set()
    for slot in slots:
        _object(slot, {"role", "fold", "arm", "partition", "requested"}, "slot")
        for name in ("role", "arm", "partition"):
            _name(slot[name], f"slot.{name}")
        if (
            type(slot["fold"]) is not int
            or slot["fold"] < 0
            or type(slot["requested"]) is not int
            or slot["requested"] < 1
            or slot["partition"] not in bundle.partitions
        ):
            _error("slot fold/budget/partition differs")
        key = (slot["role"], slot["fold"], slot["arm"])
        if key in slot_keys:
            _error("duplicate slot")
        slot_keys.add(key)
    slots = copy.deepcopy(slots)
    game, declared = protocol.game, protocol.as_dict()
    pos = {level: i for i, level in enumerate(protocol.levels)}
    blocks = sorted(_blocks(rows, protocol), key=lambda block: tuple(r.source_id for r in block))
    rng = random.Random(seed)
    rng.shuffle(blocks)
    choices = []
    for block in blocks:
        candidates = [
            i
            for i, slot in enumerate(slots)
            if all(row.partition == slot["partition"] for row in block)
        ]
        rng.shuffle(candidates)
        choices.append(candidates + [-1])
    target = tuple(slot["requested"] for slot in slots)
    # State has next block, per-slot row groups, scope owners, score-label owners.
    stack = [(0, tuple(() for _ in slots), {}, {})]
    best, best_overfill, visited = None, None, 0
    while stack:
        visited += 1
        if visited > max_states:
            raise AllocationResourceError(
                "resource_unavailable: allocation search incomplete; increase declared search "
                "resources or use a separately reviewed solver; infeasibility not established"
            )
        offset, assigned, split_owners, score_labels = stack.pop()
        support = tuple(
            len({r.level_ids[pos[declared["budget_unit"]]] for r in group}) for group in assigned
        )
        if declared["budget_policy"] == "exact" and any(a > b for a, b in zip(support, target)):
            continue
        if (
            best_overfill is not None
            and sum(max(0, a - b) for a, b in zip(support, target)) > best_overfill
        ):
            continue
        if all(a >= b for a, b in zip(support, target)):
            overfill = sum(a - b for a, b in zip(support, target))
            if best_overfill is None or overfill < best_overfill:
                best, best_overfill = assigned, overfill
                if overfill == 0:
                    break  # Zero is a proved global lower bound on overfill.
            continue
        if offset == len(blocks):
            continue
        # A cheap safe upper bound avoids exhaustive tails with missing capacity.
        remaining = blocks[offset:]
        if any(
            len(
                {r.level_ids[pos[declared["budget_unit"]]] for r in assigned[i]}
                | {
                    r.level_ids[pos[declared["budget_unit"]]]
                    for block in remaining
                    for r in block
                    if all(x.partition == slot["partition"] for x in block)
                }
            )
            < target[i]
            for i, slot in enumerate(slots)
        ):
            continue
        block = blocks[offset]
        children = []
        for i in choices[offset]:
            if i == -1:
                children.append((offset + 1, assigned, split_owners, score_labels))
                continue
            slot = slots[i]
            scope_ids = {(r.level_ids[pos[game.split_unit]], _scope(game, slot)) for r in block}
            if any(key in split_owners and split_owners[key] != i for key in scope_ids):
                continue
            labels = score_labels.copy()
            valid = True
            if slot["arm"] in {"member", "control"}:
                label = slot["arm"] == "member"
                for row in block:
                    key = (
                        slot["role"],
                        slot["fold"],
                        row.level_ids[pos[game.score_aggregation_unit]],
                    )
                    if key in labels and labels[key] != label:
                        valid = False
                        break
                    labels[key] = label
            if not valid:
                continue
            updated = list(assigned)
            updated[i] = (*updated[i], *block)
            children.append(
                (
                    offset + 1,
                    tuple(updated),
                    {**split_owners, **dict.fromkeys(scope_ids, i)},
                    labels,
                )
            )
        stack.extend(reversed(children))
    if best is None:
        _error(
            "no complete-block assignment satisfies the declared budgets and scope",
            "budget_unsatisfied",
        )
    result = {
        "schema_version": "shadow-zoo-group-assignment-v2",
        "protocol_sha256": protocol.sha256,
        "dataset_sha256": dataset_binding(bundle, protocol),
        "seed": seed,
        "slots": [
            {
                **slot,
                "rows": [
                    {
                        "partition": r.partition,
                        "index": r.index,
                        "source_id": r.source_id,
                        "level_ids": dict(zip(protocol.levels, r.level_ids, strict=True)),
                    }
                    for r in group
                ],
                "achieved": len({r.level_ids[pos[declared["budget_unit"]]] for r in group}),
                "unit_support": {
                    level: len({r.level_ids[j] for r in group})
                    for j, level in enumerate(protocol.levels)
                },
            }
            for slot, group in zip(slots, best, strict=True)
        ],
        "search": {
            "visited_states": visited,
            "optimal_overfill": best_overfill,
            "optimality_established": True,
        },
    }
    validate_assignment(result, bundle, protocol, slots)
    return result


def validate_assignment(
    value: dict,
    bundle: HierarchicalDatasetBundle,
    protocol: GroupProtocolV2,
    slots: list[dict],
) -> None:
    """Verify actual rows, entity completeness, scope and mixed score-group labels."""
    rows = validate_bundle(bundle, protocol)
    if (
        value["schema_version"] != "shadow-zoo-group-assignment-v2"
        or value["protocol_sha256"] != protocol.sha256
        or value["dataset_sha256"] != dataset_binding(bundle, protocol)
        or len(value["slots"]) != len(slots)
    ):
        _error("assignment binding differs")
    lookup = {row.source_id: row for row in rows}
    game, levels = protocol.game, protocol.levels
    ix = {level: i for i, level in enumerate(levels)}
    members = {}
    for row in rows:
        members.setdefault(row.level_ids[ix[game.membership_unit]], set()).add(row.source_id)
    used, split_owners, memberships, score_labels = set(), {}, {}, {}
    for i, (actual, expected) in enumerate(zip(value["slots"], slots, strict=True)):
        if any(actual[k] != v for k, v in expected.items()):
            _error("slot identity or requested budget changed")
        selected = set()
        for entry in actual["rows"]:
            sid = entry["source_id"]
            row = lookup.get(sid)
            if row is None or sid in used or row.partition != expected["partition"]:
                _error("assigned source row is unknown/reused/ineligible")
            if (
                entry["index"] != row.index
                or entry["partition"] != row.partition
                or entry["level_ids"] != dict(zip(levels, row.level_ids, strict=True))
            ):
                _error("assigned row/level map differs")
            used.add(sid)
            selected.add(sid)
            mid = row.level_ids[ix[game.membership_unit]]
            if mid in memberships and memberships[mid] != i:
                _error("membership entity is split across slots")
            memberships[mid] = i
            key = (row.level_ids[ix[game.split_unit]], _scope(game, expected))
            if key in split_owners and split_owners[key] != i:
                _error("split-unit identity reused across the declared scope")
            split_owners[key] = i
            if expected["arm"] in {"member", "control"}:
                key = (
                    expected["role"],
                    expected["fold"],
                    row.level_ids[ix[game.score_aggregation_unit]],
                )
                label = expected["arm"] == "member"
                if key in score_labels and score_labels[key] != label:
                    _error("a score group has mixed membership truth")
                score_labels[key] = label
        for mid in {lookup[s].level_ids[ix[game.membership_unit]] for s in selected}:
            if not members[mid] <= selected:
                _error("membership entity is only partly included")
        if game.split_scope == "all_roles":
            for block in _blocks(rows, protocol):
                block_ids = {r.source_id for r in block}
                if block_ids & selected and not block_ids <= selected:
                    _error("split block is only partly included")
        supports = {
            level: len({lookup[s].level_ids[j] for s in selected}) for j, level in enumerate(levels)
        }
        achieved = supports[protocol.as_dict()["budget_unit"]]
        if actual["unit_support"] != supports or actual["achieved"] != achieved:
            _error("reported unit support differs from actual assignment")
        if achieved < expected["requested"] or (
            protocol.as_dict()["budget_policy"] == "exact" and achieved != expected["requested"]
        ):
            _error("actual assignment does not meet the declared budget")


def runner_slots(config: dict) -> list[dict]:
    """Map the existing release runner roles to explicit allocation budgets."""
    return [
        {
            "role": role,
            "fold": fold,
            "arm": arm,
            "partition": "background"
            if arm == "background" and config.get("background_source") == "separate"
            else "test"
            if role == "evaluation"
            else "train",
            "requested": config["background_count"]
            if arm == "background"
            else config["member_count"],
        }
        for role in ("fit", "calibration", "evaluation")
        for fold in range(config["fold_counts"][role])
        for arm in ("member", "control", "background")
    ]


def validate_cardinality(assignment: dict, protocol: GroupProtocolV2) -> None:
    """Fixed cardinality is a declared cross-release property, not the budget unit."""
    game = protocol.game
    unit = {"fixed_records": "record", "fixed_membership_units": game.membership_unit}.get(
        game.cardinality_policy
    )
    if unit is not None:
        counts = {s["unit_support"][unit] for s in assignment["slots"] if s["arm"] == "member"}
        if len(counts) != 1:
            _error("achieved member releases violate the declared fixed cardinality")


def truth_metadata(
    bundle: HierarchicalDatasetBundle,
    protocol: GroupProtocolV2,
    partition: str,
    indices: list[int],
    assignment_ref: dict,
) -> dict:
    levels = {
        level: [bundle.level_ids[partition][level][i] for i in indices] for level in protocol.levels
    }
    return {
        "group_protocol_sha256": protocol.sha256,
        "group_assignment_sha256": assignment_ref["sha256"],
        **{
            k: getattr(protocol.game, k)
            for k in (
                "split_unit",
                "membership_unit",
                "score_aggregation_unit",
                "independent_cluster_unit",
            )
        },
        "query_level_ids": levels,
        "query_groups": levels[protocol.game.score_aggregation_unit],
    }


def episode_metadata(protocol: GroupProtocolV2, slots: list[dict], assignment_ref: dict) -> dict:
    levels = {
        level: [r["level_ids"][level] for slot in slots for r in slot["rows"]]
        for level in protocol.levels
    }
    return {
        "group_protocol_sha256": protocol.sha256,
        "group_assignment_sha256": assignment_ref["sha256"],
        "source_level_ids": levels,
        "source_groups": sorted(set(levels[protocol.game.split_unit])),
        "allocation_budgets": [
            {k: s[k] for k in ("arm", "requested", "achieved", "unit_support")} for s in slots
        ],
    }


def report_metadata(root: Path, plan: dict) -> dict:
    """Count actual private identities; ID support does not prove independence."""
    protocol = GroupProtocolV2(plan["group_protocol"])
    assignment = store.verified_json(root, plan["group_assignment"])
    if (
        protocol.sha256 != plan["group_protocol_sha256"]
        or plan["group_assignment_sha256"] != plan["group_assignment"]["sha256"]
        or assignment["protocol_sha256"] != protocol.sha256
        or assignment["dataset_sha256"] != plan["dataset_sha256"]
    ):
        _error("report assignment/protocol binding differs")
    roles = ("fit", "calibration", "evaluation")
    ids = {
        role: {
            level: {
                r["level_ids"][level]
                for s in assignment["slots"]
                if s["role"] == role
                for r in s["rows"]
            }
            for level in protocol.levels
        }
        for role in roles
    }
    query_ids = {
        r["level_ids"][protocol.game.score_aggregation_unit]
        for s in assignment["slots"]
        if s["role"] == "evaluation" and s["arm"] in {"member", "control"}
        for r in s["rows"]
    }
    return {
        "unit": protocol.game.score_aggregation_unit,
        "policy": plan["config"]["group"],
        "score_aggregation_unit": protocol.game.score_aggregation_unit,
        "membership_unit": protocol.game.membership_unit,
        "split_unit": protocol.game.split_unit,
        "independent_cluster_unit": protocol.game.independent_cluster_unit,
        "budget_unit": protocol.as_dict()["budget_unit"],
        "split_scope": protocol.game.split_scope,
        "identity_scope": protocol.as_dict()["identity_scope"],
        "group_protocol_sha256": protocol.sha256,
        "group_assignment": plan["group_assignment"],
        "group_assignment_sha256": plan["group_assignment_sha256"],
        "dataset_sha256": plan["dataset_sha256"],
        "unique_evaluation_query_groups": len(query_ids),
        "unit_support": {
            level: len(set.union(*(ids[role][level] for role in roles)))
            for level in protocol.levels
        },
        "role_unit_support": {
            role: {level: len(v) for level, v in ids[role].items()} for role in roles
        },
        "shared_ancestor_support": [
            {"roles": [a, b], "level": level, "support": len(ids[a][level] & ids[b][level])}
            for i, a in enumerate(roles)
            for b in roles[i + 1 :]
            for level in protocol.levels
        ],
        "allocation_budgets": [
            {k: s[k] for k in ("role", "fold", "arm", "requested", "achieved", "unit_support")}
            for s in assignment["slots"]
        ],
        "identity_authenticity_established": False,
        "independence_established": False,
        "loss_weighting": "equal_group_weight_within_fold",
    }


def canonicalize_bundle_v2(
    bundle: HierarchicalDatasetBundle,
    protocol: GroupProtocolV2,
    *,
    crosswalk: bytes | None = None,
) -> HierarchicalDatasetBundle:
    """Create an explicit canonical hierarchy, preserving the raw roster privately.

    Source records are transformed together with the record level. Subsequent
    validate_bundle and validate_assignment apply the existing game-specific
    parent/split/role/ancestor rules to canonical IDs. Shared ancestors permitted
    by the GameSignature are retained; this is not evidence of independent people.
    """
    from .groups import IdentityPolicyV2, canonicalize_identity_maps_v2

    declaration = protocol.as_dict()["identity_scope"]["canonicalization"]
    if not isinstance(declaration, dict):
        _error("canonical adapter requires an explicit versioned identity policy")
    if not isinstance(bundle, HierarchicalDatasetBundle):
        _error("v2 requires HierarchicalDatasetBundle")
    # Validate raw alignment and hierarchy before an approved merge can hide it.
    raw_protocol = protocol.as_dict()
    raw_protocol["identity_scope"]["canonicalization"] = "exact"
    validate_bundle(bundle, GroupProtocolV2(raw_protocol))
    canonical, receipt = canonicalize_identity_maps_v2(
        bundle.level_ids,
        IdentityPolicyV2(declaration),
        crosswalk=crosswalk,
        source_sha256=identity_source_binding_v2(bundle, protocol, bundle.level_ids),
    )
    result = copy.deepcopy(bundle)
    result.level_ids = canonical
    result.source_ids = {p: list(levels["record"]) for p, levels in canonical.items()}
    result.custody["identity_v2"] = receipt
    result.custody["physical_people_identity_verified"] = False
    validate_bundle(result, protocol)
    return result


def identity_source_binding_v2(
    bundle: HierarchicalDatasetBundle,
    protocol: GroupProtocolV2,
    raw_maps: dict | None = None,
) -> str:
    """Bind collision approval to source data plus complete hierarchy/game/time scope."""
    from .groups import identity_source_hash_v2

    return identity_source_hash_v2(
        bundle,
        bundle.level_ids if raw_maps is None else raw_maps,
        context={"group_protocol_sha256": protocol.sha256},
    )
