"""Evaluator-owned identity inventory and read-only legacy lineage.

This Zoo-original contract records declared identities and shared ancestors. It
does not authenticate people, establish population independence, execute a
method, change an old report, or calculate a population interval.
"""

from __future__ import annotations

import copy
import hashlib
import json
import re
from collections import defaultdict, deque
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from . import artifacts as store

VERSION = "shadow-zoo-inference-contract-v1"
KINDS = (
    "collection_cluster",
    "corpus",
    "population",
    "person",
    "record",
    "draw",
    "fit",
    "sample",
    "query",
    "background",
    "attack_fit",
)
ROLES = {"fit", "selection", "calibration", "confirmation"}
RELATIONS = {"derived_from", "member_of", "identifies"}
_SHA = re.compile(r"[0-9a-f]{64}\Z")
_PUBLIC_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]*\Z")
_ROOT = {
    "schema_version",
    "analysis_id",
    "trusted_inputs",
    "estimand",
    "target_law",
    "conditional_on",
    "nodes",
    "source_rosters",
    "relationships",
    "observations",
    "independence_evidence",
}


def _fields(value: Any, expected: set[str], name: str) -> None:
    if not isinstance(value, dict) or set(value) != expected:
        raise ValueError(f"{name}: unexpected or missing fields")


def _text(value: Any, name: str) -> None:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name}: nonblank text required")


def _digest(value: Any, name: str) -> None:
    if not isinstance(value, str) or not _SHA.fullmatch(value):
        raise ValueError(f"{name}: full lowercase SHA256 required")


def _key(value: dict) -> tuple[str, str, str]:
    _fields(value, {"kind", "namespace", "id"}, "node key")
    for k in ("kind", "namespace", "id"):
        _text(value[k], "node key." + k)
    if value["kind"] not in KINDS:
        raise ValueError("Unsupported node kind")
    return value["kind"], value["namespace"], value["id"]


def _reference(value: dict) -> None:
    _fields(value, {"path", "sha256", "bytes"}, "artifact reference")
    _text(value["path"], "artifact path")
    path = Path(value["path"])
    if path.is_absolute() or ".." in path.parts or "\\" in value["path"]:
        raise ValueError("Unsafe artifact reference")
    _digest(value["sha256"], "artifact SHA")
    if type(value["bytes"]) is not int or value["bytes"] < 0:
        raise ValueError("Artifact byte count must be nonnegative")


def _evidence(value: dict) -> None:
    _fields(value, {"locator", "sha256"}, "owner evidence")
    _text(value["locator"], "owner evidence locator")
    _digest(value["sha256"], "owner evidence SHA")


def _native_json(value: Any) -> None:
    pending, active = [(value, False)], set()
    while pending:
        item, leaving = pending.pop()
        if leaving:
            active.remove(id(item))
            continue
        if type(item) in (dict, list):
            if id(item) in active:
                raise ValueError("Cyclic JSON metadata")
            active.add(id(item))
            pending.append((item, True))
        if type(item) is dict:
            if any(type(key) is not str for key in item):
                raise ValueError("JSON object keys must be strings")
            pending.extend((v, False) for v in item.values())
        elif type(item) is list:
            pending.extend((v, False) for v in item)
        elif item is not None and type(item) not in (str, bool, int, float):
            raise ValueError("Native JSON values required")


class _Graph:
    def __init__(self, value: dict):
        self.nodes, self.parents = {}, defaultdict(set)
        if not isinstance(value["nodes"], list):
            raise ValueError("Explicit node list required")
        for node in value["nodes"]:
            _fields(node, {"key", "definition_sha256", "details"}, "node")
            key = _key(node["key"])
            if key in self.nodes:
                raise ValueError("Duplicate or contradictory identity in the same namespace")
            if node["definition_sha256"] is not None:
                _digest(node["definition_sha256"], "node definition")
            if not isinstance(node["details"], dict):
                raise ValueError("Node details must be private JSON metadata")
            self.nodes[key] = node
        if not isinstance(value["relationships"], list):
            raise ValueError("Explicit relationship list required")
        edges = set()
        self.identities = defaultdict(set)
        for edge in value["relationships"]:
            _fields(edge, {"child", "parent", "relation"}, "relationship")
            child, parent = _key(edge["child"]), _key(edge["parent"])
            if child not in self.nodes or parent not in self.nodes:
                raise ValueError("Relationship references a missing ancestor")
            if not isinstance(edge["relation"], str) or edge["relation"] not in RELATIONS:
                raise ValueError("Unknown relationship")
            identity = child, parent, edge["relation"]
            if identity in edges:
                raise ValueError("Duplicate relationship")
            edges.add(identity)
            self.parents[child].add(parent)
            if edge["relation"] == "identifies":
                if child[0] != "record" or parent[0] != "person":
                    raise ValueError("Identity mapping must explicitly connect record to person")
                self.identities[child].add(parent)
        if any(len(persons) != 1 for persons in self.identities.values()):
            raise ValueError("A record has contradictory person identities")
        remaining = {key: len(self.parents[key]) for key in self.nodes}
        children = defaultdict(set)
        for child, parents in self.parents.items():
            for parent in parents:
                children[parent].add(child)
        ready = deque(key for key, n in remaining.items() if n == 0)
        visited = 0
        while ready:
            key = ready.popleft()
            visited += 1
            for child in children[key]:
                remaining[child] -= 1
                if remaining[child] == 0:
                    ready.append(child)
        if visited != len(self.nodes):
            raise ValueError("Ancestry graph contains a cycle")
        self.ancestors = _Ancestors(self)

    def walk(self, keys: set[tuple]) -> set[tuple]:
        result, pending = set(), list(keys)
        while pending:
            key = pending.pop()
            if key not in result:
                result.add(key)
                pending.extend(self.parents[key])
        return result

    def refs(self, refs: Any, kind: str | None = None) -> set[tuple]:
        if not isinstance(refs, list):
            raise ValueError("Unit references must be an explicit list")
        keys = [_key(ref) for ref in refs]
        if len(set(keys)) != len(keys) or any(k not in self.nodes for k in keys):
            raise ValueError("Repeated or missing unit reference")
        if kind and any(k[0] != kind for k in keys):
            raise ValueError("Unit kind differs from its field")
        return set(keys)


class _Ancestors:
    """Cache requested ownership/lifecycle closures, never every query closure."""

    def __init__(self, graph: _Graph):
        self.graph, self.cache = graph, {}

    def __getitem__(self, key: tuple) -> set[tuple]:
        if key not in self.cache:
            self.cache[key] = self.graph.walk({key})
        return self.cache[key]


def validate_contract(value: dict) -> dict:
    """Validate metadata only; all IDs and owner evidence remain private."""
    _fields(value, _ROOT, "InferenceContract")
    _native_json(value)
    try:
        encoded = store.json_bytes(value)
    except (ValueError, TypeError, OverflowError) as error:
        raise ValueError("InferenceContract requires finite native JSON") from error
    if value["schema_version"] != VERSION:
        raise ValueError("Unsupported inference contract version")
    if not isinstance(value["analysis_id"], str) or not _PUBLIC_ID.fullmatch(value["analysis_id"]):
        raise ValueError("A public analysis ID is required")
    for name in ("estimand", "target_law"):
        _text(value[name], name)
    _fields(value["trusted_inputs"], {"plan", "report"}, "trusted inputs")
    for reference in value["trusted_inputs"].values():
        _reference(reference)
    graph = _Graph(value)
    graph.refs(value["conditional_on"])
    if not isinstance(value["source_rosters"], dict):
        raise ValueError("Explicit content-bound source roster index required")
    rosters = {}
    for digest, refs in value["source_rosters"].items():
        _digest(digest, "source roster hash")
        if store.fingerprint(refs) != digest:
            raise ValueError("Source roster content differs from its hash")
        rosters[digest] = frozenset(graph.refs(refs, "record"))
    observations = value["observations"]
    if not isinstance(observations, list):
        raise ValueError("Explicit observation list required")
    ids, roles, worlds, coverage, used_rosters = set(), defaultdict(set), {}, {}, set()
    for row in observations:
        _fields(
            row,
            {"id", "world_id", "role", "units", "source_roster", "unknown_reasons"},
            "observation",
        )
        for name in ("id", "world_id"):
            _text(row[name], "observation." + name)
        if row["id"] in ids or not isinstance(row["role"], str) or row["role"] not in ROLES:
            raise ValueError("Duplicate observation or unknown role")
        ids.add(row["id"])
        _fields(row["units"], set(KINDS), "observation units")
        missing = set()
        for kind, refs in row["units"].items():
            keys = graph.refs(refs, kind)
            if not keys:
                missing.add(kind)
            if kind == "query":
                if len(keys) != 1:
                    raise ValueError("One query unit per observation required")
                for key in keys:
                    roles[key].add(row["role"])
        _digest(row["source_roster"], "observation source roster")
        if row["source_roster"] not in rosters:
            raise ValueError("Observation source roster is missing")
        records = rosters[row["source_roster"]]
        used_rosters.add(row["source_roster"])
        if not records or not graph.refs(row["units"]["record"], "record") <= records:
            raise ValueError("Query records must belong to the explicit source roster")
        query = next(iter(graph.refs(row["units"]["query"], "query")))
        for refs in row["units"].values():
            if not graph.refs(refs) <= graph.parents[query] | {query}:
                raise ValueError("Observation units differ from the query ancestry")
        world = (
            row["role"],
            row["source_roster"],
            *(
                frozenset(graph.refs(row["units"][kind]))
                for kind in ("population", "draw", "fit", "sample", "background", "attack_fit")
            ),
        )
        if row["world_id"] in worlds and worlds[row["world_id"]] != world:
            raise ValueError(
                "One world identity has contradictory role/source/lifecycle definitions"
            )
        if row["world_id"] not in worlds:
            for record in records:
                roles[record].add(row["role"])
                for person in graph.identities[record]:
                    roles[person].add(row["role"])
            branches = frozenset().union(
                *(
                    graph.refs(row["units"][kind])
                    for kind in ("draw", "background", "fit", "sample")
                )
            )
            if branches not in coverage:
                coverage[branches] = graph.walk(set(branches))
            if not records <= coverage[branches] | graph.parents[query]:
                raise ValueError("Source roster differs from the query ancestry")
        worlds[row["world_id"]] = world
        if not isinstance(row["unknown_reasons"], dict) or set(row["unknown_reasons"]) != missing:
            raise ValueError("Every missing unit requires its actual unknown reason")
        for reason in row["unknown_reasons"].values():
            _text(reason, "unknown reason")
        expected_people = set().union(
            *(graph.identities[key] for key in graph.refs(row["units"]["record"], "record"))
        )
        if graph.refs(row["units"]["person"], "person") != expected_people:
            raise ValueError("Person units require the explicit record identity mapping")
    if any(len(r) > 1 for r in roles.values()):
        raise ValueError("Query/source record/person crosses experiment roles")
    if used_rosters != set(rosters):
        raise ValueError("Source roster index contains unused observations")
    evidence = value["independence_evidence"]
    _fields(
        evidence,
        {"unit", "scope", "state", "authority", "revision", "references", "reason"},
        "independence evidence",
    )
    if (
        evidence["unit"] not in KINDS
        or not isinstance(evidence["state"], str)
        or evidence["state"] not in {"known", "unconfirmed"}
    ):
        raise ValueError("Unknown independence evidence unit/state")
    _text(evidence["scope"], "independence scope")
    if not isinstance(evidence["references"], list):
        raise ValueError("Explicit evidence reference list required")
    for ref in evidence["references"]:
        _evidence(ref)
    if evidence["state"] == "known":
        for name in ("authority", "revision"):
            _text(evidence[name], "evidence." + name)
        if not evidence["references"] or evidence["reason"] is not None:
            raise ValueError("Known evidence requires pinned references and no missing reason")
    else:
        _text(evidence["reason"], "unconfirmed evidence reason")
        for name in ("authority", "revision"):
            if evidence[name] is not None:
                _text(evidence[name], "evidence." + name)
    return json.loads(encoded)


def _inventory(value: dict) -> tuple[_Graph, dict, list[dict]]:
    graph, worlds = _Graph(value), {}
    rosters = {
        digest: graph.refs(refs, "record") for digest, refs in value["source_rosters"].items()
    }
    for row in value["observations"]:
        world = worlds.setdefault(
            row["world_id"], {"source_records": rosters[row["source_roster"]], "units": set()}
        )
        for refs in row["units"].values():
            world["units"].update(graph.refs(refs))
    for world in worlds.values():
        world["ancestors"] = graph.walk(world["units"] | world["source_records"])
    names, matrix = sorted(worlds), []
    for i, left in enumerate(names):
        for right in names[i + 1 :]:
            records = worlds[left]["source_records"] & worlds[right]["source_records"]
            ancestors = worlds[left]["ancestors"] & worlds[right]["ancestors"]
            # A nearest common node represents its full upstream ancestry in
            # the private contract DAG; do not duplicate a shared model's
            # training roster in every query and every world-pair output.
            upstream = set().union(*(graph.parents[key] for key in ancestors))
            basis = ancestors - upstream
            matrix.append(
                {
                    "left_world": left,
                    "right_world": right,
                    "shared_sources": [graph.nodes[k]["key"] for k in sorted(records)],
                    "shared_ancestors": [graph.nodes[k]["key"] for k in sorted(basis)],
                    "shared_ancestor_support": len(ancestors),
                }
            )
    return graph, worlds, matrix


@dataclass(frozen=True)
class InferenceContract:
    """Immutable private contract; public output is an explicit count/hash projection."""

    _encoded: bytes

    def __post_init__(self) -> None:
        object.__setattr__(
            self, "_encoded", store.json_bytes(validate_contract(json.loads(self._encoded)))
        )

    @classmethod
    def from_dict(cls, value: dict) -> InferenceContract:
        _native_json(value)
        return cls(store.json_bytes(value))

    def as_dict(self) -> dict:
        return json.loads(self._encoded)

    @property
    def sha256(self) -> str:
        return hashlib.sha256(self._encoded).hexdigest()

    def private_inventory(self) -> dict:
        """ID-bearing overlap matrix; never an attack payload or public summary."""
        _, _, matrix = _inventory(self.as_dict())
        return self._private_projection(matrix)

    def _private_projection(self, matrix: list[dict]) -> dict:
        return {
            "contract_sha256": self.sha256,
            "world_overlap": matrix,
            "shared_ancestor_representation": "nearest_common_ancestor_antichain",
            "ancestor_expansion": "Follow the private contract DAG from each basis node",
        }

    def public_summary(self) -> dict:
        """Only typed counts, hashes and constant reasons, never arbitrary owner text."""
        value = self.as_dict()
        graph, worlds, matrix = _inventory(value)
        return self._public_projection(value, graph, worlds, matrix)

    def projections(self) -> dict:
        """Compute public and private views in one traversal without persistent caches."""
        value = self.as_dict()
        graph, worlds, matrix = _inventory(value)
        return {
            "public": self._public_projection(value, graph, worlds, matrix),
            "private": self._private_projection(matrix),
        }

    def _public_projection(
        self, value: dict, graph: _Graph, worlds: dict, matrix: list[dict]
    ) -> dict:
        rows = value["observations"]
        direct = {
            kind: set().union(*(graph.refs(r["units"][kind]) for r in rows)) for kind in KINDS
        }
        sources = set().union(*(w["source_records"] for w in worlds.values()))
        declared = {
            k: len(v) if rows and all(r["units"][k] for r in rows) else None
            for k, v in direct.items()
        }
        lower, reasons = {k: len(v) for k, v in direct.items()}, []
        declared["record"] = len(sources)
        lower["record"] = len(sources)
        for kind in ("person", "corpus", "collection_cluster"):
            per_record = [
                graph.identities[r]
                if kind == "person"
                else {k for k in graph.ancestors[r] if k[0] == kind}
                for r in sources
            ]
            count = len(set().union(*per_record))
            lower[kind] = count
            declared[kind] = count if sources and all(per_record) else None
            if declared[kind] is None:
                reasons.append(kind + "_custody_not_complete")
        if any(item["shared_sources"] for item in matrix):
            reasons.append("source_shared_between_worlds")
        fixed = graph.refs(value["conditional_on"])
        if any(any(_key(ref) not in fixed for ref in item["shared_ancestors"]) for item in matrix):
            reasons.append("unfixed_shared_ancestors")
        if value["independence_evidence"]["state"] != "known":
            reasons.append("independence_evidence_unconfirmed")
        reasons.append("population_confirmation_inference_not_evaluated_by_inventory")
        return {
            "schema_version": "shadow-zoo-inference-inventory-v1",
            "analysis_id": value["analysis_id"],
            "contract_sha256": self.sha256,
            "input_hashes": {k: v["sha256"] for k, v in value["trusted_inputs"].items()},
            "estimand_sha256": store.fingerprint(value["estimand"]),
            "target_law_sha256": store.fingerprint(value["target_law"]),
            "conditional_on_sha256": store.fingerprint(value["conditional_on"]),
            "observation_support": len(rows),
            "query_source_record_support": len(direct["record"]),
            "world_support": len(worlds),
            "declared_counts": declared,
            "observed_identity_counts": lower,
            "count_scope": "registered_identity_labels_not_authenticated_people",
            "verified_independent_clusters": None,
            "independence_evidence_state": value["independence_evidence"]["state"],
            "population_generalization": "not_established",
            "interval": None,
            "reasons": reasons,
            "point_estimate_reading_allowed": True,
            "missing_reason": None if rows else "no_observations",
        }


class _Builder:
    def __init__(self):
        self.nodes, self.edges = {}, {}

    def node(
        self,
        kind: str,
        namespace: str,
        identifier: str,
        details: dict,
        definition: str | None = None,
    ) -> dict:
        ref = {"kind": kind, "namespace": namespace, "id": identifier}
        key = _key(ref)
        node = {"key": ref, "definition_sha256": definition, "details": copy.deepcopy(details)}
        if key in self.nodes and self.nodes[key] != node:
            raise ValueError("Same namespace/source identity has contradictory values or metadata")
        self.nodes[key] = node
        return ref

    def edge(self, child: dict, parent: dict, relation: str = "derived_from") -> None:
        edge = {"child": child, "parent": parent, "relation": relation}
        self.edges[store.fingerprint(edge)] = edge


def _sealed(root: Path, name: str, expected_sha256: str | None = None) -> tuple[dict, dict]:
    ref = store.read_json(root / (name + ".anchor.json"))
    _reference(ref)
    if ref["path"] != name or expected_sha256 is not None and ref["sha256"] != expected_sha256:
        raise ValueError("Operator anchor or sealed artifact identity differs")
    return store.verified_json(root, ref), ref


def _task(
    root: Path, ref: dict, plan_ref: dict, stage: str, identity: str, inputs: list[dict]
) -> None:
    _reference(ref)
    receipt, _ = _sealed(root, str(Path(ref["path"]).parent / "receipt.json"))
    if (
        receipt.get("key") != {"stage": stage, "identity": identity, "plan": plan_ref}
        or receipt.get("inputs") != [plan_ref, *inputs]
        or receipt.get("outputs") != [ref]
    ):
        raise ValueError("Legacy lifecycle receipt plan/stage/input lineage differs")
    store.verify(root, receipt["inputs"] + receipt["outputs"])


def _identity_map(builder: _Builder, records: dict[str, dict], value: dict | None) -> None:
    if value is None:
        return
    _fields(
        value,
        {"schema_version", "authority", "revision", "scope", "references", "records"},
        "identity map",
    )
    if value["schema_version"] != "zoo-identity-map-v1":
        raise ValueError("Unsupported owner identity map")
    for k in ("authority", "revision", "scope"):
        _text(value[k], "identity map." + k)
    if not isinstance(value["references"], list) or not value["references"]:
        raise ValueError("Owner identity mapping requires pinned custody references")
    for ref in value["references"]:
        _evidence(ref)
    if not isinstance(value["records"], list):
        raise ValueError("Owner record mappings must be explicit")
    seen = set()
    for row in value["records"]:
        _fields(row, {"source_id", "person", "corpus", "collection_cluster"}, "identity row")
        identifier = row["source_id"]
        if not isinstance(identifier, str) or identifier not in records or identifier in seen:
            raise ValueError("Repeated or out-of-scope owner source identity")
        seen.add(identifier)
        for kind in ("person", "corpus", "collection_cluster"):
            ref = row[kind]
            if ref is None:
                continue
            _fields(ref, {"namespace", "id"}, "owner unit")
            details = {
                k: copy.deepcopy(value[k]) for k in ("authority", "revision", "scope", "references")
            }
            unit = builder.node(kind, ref["namespace"], ref["id"], details)
            builder.edge(
                records[identifier], unit, "identifies" if kind == "person" else "member_of"
            )


def from_v1_run(
    root: Path,
    *,
    plan_sha256: str,
    report_sha256: str,
    analysis_id: str,
    estimand: str,
    target_law: str,
    identity_map: dict | None = None,
) -> InferenceContract:
    """Read anchored v1 generalization inputs/receipts without running old code.

    The adapter verifies available lineage but does not attest that the producer
    executed correctly. Missing optional custody/lifecycle metadata stays unknown.
    No old file, anchor, runtime status or lock is written.
    """
    root = Path(root).resolve()
    _digest(plan_sha256, "operator plan anchor")
    _digest(report_sha256, "operator report anchor")
    plan, plan_ref = _sealed(root, "plan.lock.json", plan_sha256)
    report, report_ref = _sealed(root, "report.json", report_sha256)
    config = plan["config"]
    if config.get("schema_version") != "shadow-zoo-generalization-v1":
        raise ValueError("Read-only adapter requires a v1 generalization plan")
    if report["protocol"] != config["protocol"]:
        raise ValueError("Legacy report/plan protocol differs")
    store.verify(root, report["inputs"] + plan["snapshots"])
    if not isinstance(config["worlds"], list) or not config["worlds"]:
        raise ValueError("Legacy world declarations required")
    for name in ("member_count", "background_count", "release_count"):
        if type(config[name]) is not int or config[name] < 1:
            raise ValueError("Legacy counts must be positive integers")
    builder, source_refs, worlds = _Builder(), {}, {}
    namespace = "legacy-plan:" + plan_sha256
    for w in plan["worlds"]:
        index = w["index"]
        if (
            type(index) is not int
            or not 0 <= index < len(config["worlds"])
            or index in worlds
            or config["worlds"][index] != {k: w[k] for k in config["worlds"][index]}
        ):
            raise ValueError("Legacy world definition/index differs from config")
        n, b = config["member_count"], config["background_count"]
        ids = w["source_ids"]
        if (
            not isinstance(ids, list)
            or len(ids) != 2 * n + b
            or any(not isinstance(i, str) or not i.strip() for i in ids)
            or len(set(ids)) != len(ids)
        ):
            raise ValueError("Legacy source roster support differs")
        leaves = {k: store.verified_json(root, v) for k, v in w["leaves"].items()}
        if any(
            len(leaves[k]) != count
            for k, count in (("member", n), ("control", n), ("background", b), ("query", 2 * n))
        ):
            raise ValueError("Legacy row counts differ")
        rows = leaves["member"] + leaves["control"] + leaves["background"]
        local = []
        for identifier, row in zip(ids, rows, strict=True):
            if not isinstance(row, dict) or set(row) != set(plan["schema"]["columns"]):
                raise ValueError("Legacy row schema differs")
            definition = store.fingerprint({"schema": plan["schema"], "row": row})
            ref = builder.node("record", namespace, identifier, {}, definition)
            source_refs[identifier] = ref
            local.append(ref)
        truth = leaves["truth"]
        if (
            len(truth["query_ids"]) != 2 * n
            or set(truth["query_ids"]) != set(ids[: 2 * n])
            or len(truth["rare"]) != 2 * n
        ):
            raise ValueError("Legacy query/source identity or support differs")
        lookup = {
            identifier: (row, int(i < n))
            for i, (identifier, row) in enumerate(zip(ids[: 2 * n], rows[: 2 * n], strict=True))
        }
        if leaves["query"] != [lookup[i][0] for i in truth["query_ids"]] or truth["labels"] != [
            lookup[i][1] for i in truth["query_ids"]
        ]:
            raise ValueError("Legacy query values/labels/source order differs")
        pop = builder.node("population", namespace, w["population"], {})
        draw = builder.node(
            "draw",
            namespace,
            "world:" + w["id"],
            {"dataset_spec_sha256": store.fingerprint(w["dataset"]), "partition_seed": w["seed"]},
        )
        builder.edge(draw, pop, "member_of")
        for ref in local:
            builder.edge(draw, ref)
        background = builder.node("background", namespace, store.fingerprint(local[2 * n :]), {})
        for ref in local[2 * n :]:
            builder.edge(background, ref)
        worlds[index] = {
            "definition": w,
            "truth": truth,
            "records": local,
            "draw": draw,
            "population": pop,
            "background": background,
            "fit": [],
            "sample": [],
            "attack_fit": [],
            "release_ref": None,
        }
    if set(worlds) != set(range(len(config["worlds"]))):
        raise ValueError("Legacy world coverage differs")
    _identity_map(builder, source_refs, identity_map)
    lifecycle = {}
    for stage in ("generator_fit", "sample"):
        if not (root / (stage + "-seal.json")).exists():
            continue
        seal, _ = _sealed(root, stage + "-seal.json")
        if seal["plan"] != plan_ref or {r["index"] for r in seal["records"]} != set(worlds):
            raise ValueError("Legacy lifecycle plan/world coverage differs")
        if len(seal["records"]) != len(worlds):
            raise ValueError("Repeated legacy lifecycle world")
        for record in seal["records"]:
            index = record["index"]
            world, model = worlds[index], record["model"]
            w = world["definition"]
            _task(root, model, plan_ref, "generator_fit", str(index), [w["leaves"]["member"]])
            fit = builder.node(
                "fit",
                namespace,
                store.fingerprint(model),
                {
                    "fit_seed": w["seed"],
                    "setting_sha256": store.fingerprint(config["generators"][w["family"]]),
                },
                model["sha256"],
            )
            for ref in world["records"][: config["member_count"]]:
                builder.edge(fit, ref)
            world["fit"] = [fit]
            if index in lifecycle and lifecycle[index] != model:
                raise ValueError("Fit/sample seals disagree about the trained model")
            lifecycle[index] = model
            if stage == "sample":
                release = record["release"]
                _task(root, release, plan_ref, "sample", str(index), [model])
                generated = store.verified_json(root, release)
                if len(generated) != config["release_count"]:
                    raise ValueError("Legacy release row count differs")
                sample = builder.node(
                    "sample",
                    namespace,
                    store.fingerprint(release),
                    {"sample_seed": w["seed"] + 2, "release_count": config["release_count"]},
                    release["sha256"],
                )
                builder.edge(sample, fit)
                world["sample"] = [sample]
                world["release_ref"] = release
    attack_path = root / "attack_fit-seal.json"
    if attack_path.exists():
        attacks, _ = _sealed(root, attack_path.name)
        features, _ = _sealed(root, "features-seal.json")
        if attacks["plan"] != plan_ref or features["plan"] != plan_ref:
            raise ValueError("Legacy attack/features plan differs")
        feature_records = {r["index"]: r for r in features["records"]}
        if set(feature_records) != set(worlds) or len(feature_records) != len(features["records"]):
            raise ValueError("Legacy feature world coverage differs")
        for r in features["records"]:
            w = worlds[r["index"]]["definition"]
            receipt, _ = _sealed(root, str(Path(r["features"]["path"]).parent / "receipt.json"))
            if len(receipt["inputs"]) != 4:
                raise ValueError("Legacy features input coverage differs")
            release_ref = worlds[r["index"]]["release_ref"] or receipt["inputs"][1]
            _task(
                root,
                r["features"],
                plan_ref,
                "features",
                str(r["index"]),
                [release_ref, w["leaves"]["background"], w["leaves"]["query"]],
            )
        if [r["arm"] for r in attacks["records"]] != [
            "single_world",
            "multi_world",
            "learned_selector",
        ]:
            raise ValueError("Legacy attack model roster differs")
        for model in attacks["records"]:
            selected = model["training_world_indices"]
            role = "selection" if model["arm"] == "learned_selector" else "fit"
            expected = [i for i, w in worlds.items() if w["definition"]["role"] == role]
            if model["arm"] == "single_world":
                expected = expected[:1]
            if selected != expected:
                raise ValueError("Legacy attack training-world lineage differs")
            inputs = [
                ref
                for i in selected
                for ref in (
                    feature_records[i]["features"],
                    worlds[i]["definition"]["leaves"]["truth"],
                )
            ]
            _task(root, model["model"], plan_ref, "attack_fit", model["arm"], inputs)
            attack = builder.node(
                "attack_fit",
                namespace,
                store.fingerprint(model["model"]),
                {"arm": model["arm"], "fit_seed": config["seed"]},
                model["model"]["sha256"],
            )
            for i in selected:
                builder.edge(attack, worlds[i]["draw"])
                for parent in worlds[i]["sample"]:
                    builder.edge(attack, parent)
            for world in worlds.values():
                if world["definition"]["role"] in {"calibration", "confirmation"}:
                    world["attack_fit"].append(attack)
    graph = _Graph(
        {"nodes": list(builder.nodes.values()), "relationships": list(builder.edges.values())}
    )
    observations, source_rosters = [], {}
    for index, world in sorted(worlds.items()):
        w = world["definition"]
        roster_hash = store.fingerprint(world["records"])
        source_rosters[roster_hash] = world["records"]
        for position, identifier in enumerate(world["truth"]["query_ids"]):
            query = builder.node("query", namespace, f"{w['id']}:{position}", {})
            units = {kind: [] for kind in KINDS}
            record = source_refs[identifier]
            units.update(
                record=[record],
                query=[query],
                population=[world["population"]],
                draw=[world["draw"]],
                background=[world["background"]],
            )
            for kind in ("person", "corpus", "collection_cluster"):
                keys = (
                    graph.identities[_key(record)]
                    if kind == "person"
                    else {k for k in graph.ancestors[_key(record)] if k[0] == kind}
                )
                units[kind] = [dict(zip(("kind", "namespace", "id"), k)) for k in sorted(keys)]
            for kind in ("fit", "sample", "attack_fit"):
                units[kind] = world[kind]
            for refs in units.values():
                for ref in refs:
                    if ref != query:
                        builder.edge(query, ref)
            observations.append(
                {
                    "id": f"{index}:{position}",
                    "world_id": w["id"],
                    "role": w["role"],
                    "units": units,
                    "source_roster": roster_hash,
                    "unknown_reasons": {
                        kind: "No verified legacy metadata for " + kind
                        for kind, refs in units.items()
                        if not refs
                    },
                }
            )
    return InferenceContract.from_dict(
        {
            "schema_version": VERSION,
            "analysis_id": analysis_id,
            "trusted_inputs": {"plan": plan_ref, "report": report_ref},
            "estimand": estimand,
            "target_law": target_law,
            "conditional_on": [],
            "nodes": list(builder.nodes.values()),
            "relationships": list(builder.edges.values()),
            "source_rosters": source_rosters,
            "observations": observations,
            "independence_evidence": {
                "unit": "collection_cluster",
                "scope": "registered v1 worlds",
                "state": "unconfirmed",
                "authority": None,
                "revision": None,
                "references": [],
                "reason": "Plan/source identities do not prove population independence",
            },
        }
    )


COMPARISON_FAMILY_VERSION = "shadow-zoo-comparison-family-v1"
_COMPARISON_FIELDS = {
    "comparison_id", "estimand", "arm", "control", "direction", "metric", "stratum"
}


def _family_time(value: object):
    from datetime import datetime, timezone

    if type(value) is not str:
        raise ValueError("Explicit timezone-aware family time required")
    try:
        instant = datetime.fromisoformat(value)
    except ValueError as error:
        raise ValueError("Invalid family time") from error
    if instant.tzinfo is None or instant.utcoffset() is None:
        raise ValueError("Timezone-aware family time required")
    return instant.astimezone(timezone.utc)


def _family_probability(value: object, name: str) -> None:
    if type(value) not in (int, float) or not 0 < value < 1:
        raise ValueError(f"{name}: open native probability required")


def validate_comparison(value: dict) -> dict:
    """Private declarative contrast identity; generator labels do not define families."""
    _fields(value, _COMPARISON_FIELDS, "comparison")
    _native_json(value)
    for name, item in value.items():
        _text(item, "comparison." + name)
    if not _PUBLIC_ID.fullmatch(value["comparison_id"]):
        raise ValueError("Public-safe comparison ID required")
    if value["direction"] not in {"greater", "less", "two_sided"}:
        raise ValueError("Declared greater/less/two_sided direction required")
    return copy.deepcopy(value)


def comparison_semantic_digest(value: dict) -> str:
    """Same declared contrast excluding ID; does not infer aliases from labels."""
    value = validate_comparison(value)
    return store.fingerprint({k: v for k, v in value.items() if k != "comparison_id"})


@dataclass(frozen=True)
class ComparisonFamily:
    """Separate opt-in comparison registry; the old inference v1 fields are unchanged."""

    _encoded: bytes

    def __post_init__(self) -> None:
        from fractions import Fraction

        value = json.loads(self._encoded)
        _fields(value, {
            "schema_version", "comparison_family_id", "batch_id", "estimand", "comparisons",
            "alpha", "allocation", "corpus_weights", "source_hashes", "model_hashes",
            "threshold_hashes", "registered_at", "opening_refs"
        }, "comparison family")
        _native_json(value)
        if value["schema_version"] != COMPARISON_FAMILY_VERSION:
            raise ValueError("Unknown comparison family version")
        for name in ("comparison_family_id", "batch_id"):
            if type(value[name]) is not str or not _PUBLIC_ID.fullmatch(value[name]):
                raise ValueError("Public-safe family and batch IDs required")
        _text(value["estimand"], "family estimand")
        _family_probability(value["alpha"], "family alpha")
        _family_time(value["registered_at"])
        comparisons = value["comparisons"]
        if type(comparisons) is not list or not comparisons:
            raise ValueError("Explicit nonempty comparison list required")
        ids = []
        for row in comparisons:
            ids.append(validate_comparison(row)["comparison_id"])
        if len(set(ids)) != len(ids):
            raise ValueError("Duplicate comparison ID")
        allocation = value["allocation"]
        if type(allocation) is not dict or set(allocation) != set(ids):
            raise ValueError("Every planned comparison needs an explicit alpha allocation")
        for number in allocation.values():
            _family_probability(number, "comparison alpha allocation")
        if sum(Fraction(x) for x in allocation.values()) > Fraction(value["alpha"]):
            raise ValueError("Exact binary-value alpha allocation exceeds family alpha")
        weights = value["corpus_weights"]
        if type(weights) is not dict or not weights:
            raise ValueError("Explicit corpus weights required")
        for corpus, weight in weights.items():
            _text(corpus, "corpus")
            if type(weight) not in (int, float) or not 0 < weight <= 1:
                raise ValueError("Positive finite corpus weights required")
        if abs(sum(Fraction(x) for x in weights.values()) - 1) > Fraction(1, 10**12):
            raise ValueError("Corpus weights must sum to one within1e-12; no normalization")
        for name in ("source_hashes", "model_hashes", "threshold_hashes"):
            hashes = value[name]
            if (type(hashes) is not list or not hashes
                    or any(type(h) is not str for h in hashes)
                    or len(set(hashes)) != len(hashes)):
                raise ValueError("Explicit unique source/model/threshold hash lists required")
            for digest in hashes:
                _digest(digest, name)
        if type(value["opening_refs"]) is not list:
            raise ValueError("Explicit prior opening reference list required")
        for reference in value["opening_refs"]:
            _reference(reference)
        object.__setattr__(self, "_encoded", store.json_bytes(value))

    @classmethod
    def from_dict(cls, value: dict) -> ComparisonFamily:
        _native_json(value)
        return cls(store.json_bytes(value))

    def as_dict(self) -> dict:
        return json.loads(self._encoded)

    @property
    def sha256(self) -> str:
        return hashlib.sha256(self._encoded).hexdigest()

    def duplicate_warnings(self) -> list[dict]:
        groups = defaultdict(list)
        for row in self.as_dict()["comparisons"]:
            groups[comparison_semantic_digest(row)].append(row["comparison_id"])
        return [{"reason": "same_declared_contrast_different_ids", "semantic_sha256": digest,
                 "comparison_ids": sorted(ids)} for digest, ids in sorted(groups.items())
                if len(ids) > 1]


def _family_regular(path: Path) -> Path:
    path = Path(path).absolute()
    if any(p.is_symlink() for p in (path, *path.parents)):
        raise ValueError("Comparison family paths must not traverse symlinks")
    return path.resolve()


def _family_leaf(root: Path, family_id: str, name: str) -> Path:
    if type(family_id) is not str or not _PUBLIC_ID.fullmatch(family_id):
        raise ValueError("Public-safe family ID required")
    return _family_regular(_family_regular(root) / "comparison_families" / family_id / name)


def _family_write(root: Path, path: Path, value: dict) -> dict:
    store.publish_json(path, value)
    ref = store.reference(path, _family_regular(root))
    store.publish_json(_family_regular(path.with_name(path.name + ".anchor.json")), ref)
    return ref


def _family_read(root: Path, path: Path) -> tuple[dict, dict]:
    anchor = _family_regular(path.with_name(path.name + ".anchor.json"))
    if not path.is_file() or not anchor.is_file():
        raise ValueError("Comparison family leaf/anchor is missing")
    reference = store.read_json(anchor)
    _reference(reference)
    if reference["path"] != path.relative_to(_family_regular(root)).as_posix():
        raise ValueError("Comparison family anchor path differs")
    store.verify(_family_regular(root), [reference])
    return store.read_json(path), reference


def _register_comparison_family(root: Path, family: ComparisonFamily) -> dict:
    """Immutable registration; another family/batch can always be added separately."""
    if not isinstance(family, ComparisonFamily):
        raise ValueError("Validated ComparisonFamily required")
    value = family.as_dict()
    for reference in value["opening_refs"]:
        path = _family_regular(_family_regular(root) / reference["path"])
        if not path.is_relative_to(_family_regular(root)):
            raise ValueError("Prior opening reference escaped the registry root")
        store.verify(_family_regular(root), [reference])
    leaf = _family_leaf(root, value["comparison_family_id"], "registration.json")
    context_path = _family_leaf(root, value["comparison_family_id"], "registration-context.json")
    if leaf.exists() and context_path.exists():
        registered = read_comparison_family(root, value["comparison_family_id"])
        if registered["family"] != value:
            raise ValueError("Immutable comparison family differs")
        return registered["registration"]
    batch_ref = _family_batch_opening(root, value["batch_id"])
    reference = _family_write(root, leaf, value)
    _family_write(root, context_path, {
        "registration": reference, "batch_opening_at_registration": batch_ref,
    })
    return reference


def read_comparison_family(root: Path, family_id: str) -> dict:
    """Verify own registration/opening bytes; external viewing is not authenticated."""
    value, reference = _family_read(root, _family_leaf(root, family_id, "registration.json"))
    family = ComparisonFamily.from_dict(value)
    if value["comparison_family_id"] != family_id:
        raise ValueError("Comparison family identity differs")
    for ref in value["opening_refs"]:
        path = _family_regular(_family_regular(root) / ref["path"])
        if not path.is_relative_to(_family_regular(root)):
            raise ValueError("Prior opening reference escaped registry root")
        store.verify(_family_regular(root), [ref])
    context, _ = _family_read(root, _family_leaf(root, family_id, "registration-context.json"))
    _fields(context, {"registration", "batch_opening_at_registration"}, "registration context")
    if context["registration"] != reference:
        raise ValueError("Registration context differs")
    batch_ref = context["batch_opening_at_registration"]
    if batch_ref is not None and batch_ref != _family_batch_opening(root, value["batch_id"]):
        raise ValueError("Registered batch opening history differs")
    opening_path = _family_leaf(root, family_id, "opening.json")
    opening, opening_ref = None, None
    if opening_path.exists():
        opening, opening_ref = _family_read(root, opening_path)
        _fields(opening, {"schema_version", "registration", "opened_at", "opening_refs"},
                "comparison family opening")
        if (opening["schema_version"] != "shadow-zoo-comparison-family-opening-v1"
                or opening["registration"] != reference
                or _family_time(opening["opened_at"]) <= _family_time(value["registered_at"])):
            raise ValueError("Opening differs from the prior registration")
        if type(opening["opening_refs"]) is not list or not opening["opening_refs"]:
            raise ValueError("Opening evidence references required")
        for ref in opening["opening_refs"]:
            _reference(ref)
            path = _family_regular(_family_regular(root) / ref["path"])
            if not path.is_relative_to(_family_regular(root)):
                raise ValueError("Opening reference escaped registry root")
            store.verify(_family_regular(root), [ref])
    return {"family": family.as_dict(), "registration": reference, "opening": opening,
            "opening_reference": opening_ref, "duplicate_warnings": family.duplicate_warnings(),
            "registration_state": "post_opening_exploratory" if value["opening_refs"] or batch_ref
                                  else "recorded_before_opening",
            "batch_opening_at_registration": batch_ref,
            "time_scope": "evaluator_recorded_history_not_external_viewing_attestation"}


def _open_comparison_family(
    root: Path, family_id: str, *, opened_at: str, opening_refs: list[dict]
) -> dict:
    """Record one immutable opening epoch against its exact prior registration."""
    registered = read_comparison_family(root, family_id)
    if _family_time(opened_at) <= _family_time(registered["family"]["registered_at"]):
        raise ValueError("Opening must follow family registration")
    if type(opening_refs) is not list or not opening_refs:
        raise ValueError("Explicit opening evidence required")
    for reference in opening_refs:
        _reference(reference)
        path = _family_regular(_family_regular(root) / reference["path"])
        if not path.is_relative_to(_family_regular(root)):
            raise ValueError("Opening reference escaped registry root")
        store.verify(_family_regular(root), [reference])
    batch_path = _family_regular(_family_regular(root) / "comparison_batches" /
                                 registered["family"]["batch_id"] / "opening.json")
    if _family_batch_opening(root, registered["family"]["batch_id"]) is None:
        _family_write(root, batch_path, {
            "schema_version": "shadow-zoo-comparison-batch-opening-v1",
            "batch_id": registered["family"]["batch_id"],
            "first_registration": registered["registration"], "opened_at": opened_at,
            "opening_refs": opening_refs,
        })
    return _family_write(root, _family_leaf(root, family_id, "opening.json"), {
        "schema_version": "shadow-zoo-comparison-family-opening-v1",
        "registration": registered["registration"], "opened_at": opened_at,
        "opening_refs": opening_refs,
    })


def _family_batch_opening(root: Path, batch_id: str) -> dict | None:
    path = _family_regular(_family_regular(root) / "comparison_batches" / batch_id / "opening.json")
    if not path.exists():
        return None
    body, reference = _family_read(root, path)
    _fields(body, {"schema_version", "batch_id", "first_registration", "opened_at",
                   "opening_refs"}, "batch opening")
    if (body["schema_version"] != "shadow-zoo-comparison-batch-opening-v1"
            or body["batch_id"] != batch_id):
        raise ValueError("Batch opening identity differs")
    _family_time(body["opened_at"])
    _reference(body["first_registration"])
    store.verify(_family_regular(root), [body["first_registration"]])
    if type(body["opening_refs"]) is not list or not body["opening_refs"]:
        raise ValueError("Batch opening evidence required")
    for ref in body["opening_refs"]:
        _reference(ref)
        actual = _family_regular(_family_regular(root) / ref["path"])
        if not actual.is_relative_to(_family_regular(root)):
            raise ValueError("Batch opening reference escaped root")
        store.verify(_family_regular(root), [ref])
    return reference


def _family_lock(root: Path):
    from contextlib import contextmanager

    @contextmanager
    def locked():
        import fcntl

        root_path = _family_regular(root)
        if any((root_path / name).exists() for name in (
            "plan.lock.json", "campaign.lock.json", "search.lock.json"
        )):
            raise ValueError("Use separate evaluator sidecar root; legacy run is read-only")
        path = _family_regular(root_path / ".comparison-registry.lock")
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a+b") as stream:
            fcntl.flock(stream, fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(stream, fcntl.LOCK_UN)
    return locked()


def register_comparison_family(root: Path, family: ComparisonFamily) -> dict:
    """Serialize registration with batch opening; all committed leaves are immutable."""
    with _family_lock(root):
        return _register_comparison_family(root, family)


def open_comparison_family(
    root: Path, family_id: str, *, opened_at: str, opening_refs: list[dict]
) -> dict:
    """Serialize one opening with registrations in this explicit local registry."""
    with _family_lock(root):
        return _open_comparison_family(root, family_id, opened_at=opened_at,
                                       opening_refs=opening_refs)
