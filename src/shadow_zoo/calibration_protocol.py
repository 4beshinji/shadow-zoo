"""Explicit v2 calibration routing; Zoo-original C04 permission/scope specification.

Owner evidence authenticates captured bytes and declared use, not real-world issuer
identity or population independence. Unimplemented policies remain visible and fail
before dataset generation. Existing v1 entry points are intentionally unchanged.
"""

from __future__ import annotations

import copy
import hashlib
import itertools
import math
import os
import resource
import time
from dataclasses import asdict, dataclass
from fractions import Fraction
from pathlib import Path

import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

from . import artifacts as store
from . import execution, groups, runner
from .contracts import Registry, TableSchema
from .learning import LearningRegistry, default_learning_registry
from .registry import default_registry
from .tabular import calibrate_threshold, validate

VERSION = "shadow-zoo-calibration-protocol-v2"
FIELDS = {
    "schema_version",
    "analysis_id",
    "scope",
    "policy",
    "target_fpr",
    "tail_probability",
    "confidence",
    "routing",
    "mixture",
    "calibration_unit",
    "aggregation",
    "unknown_group_action",
    "permissions",
    "assumptions",
    "claim_scope",
    "source_bindings",
}
UNKNOWN = "unknown"
POLICY_CATALOG = {
    "empirical_higher": {"available": True, "reason": None, "next_condition": None},
    "np_order": {
        "available": False,
        "reason": "C06 source-bound kernel audit pending",
        "next_condition": "C06 original paper/implementation and actual setting audit",
    },
    "conformal_order": {
        "available": False,
        "reason": "C06 source-bound kernel audit pending",
        "next_condition": "C06 original paper/implementation and setting audit",
    },
    "release_probe": {
        "available": False,
        "reason": "C07 independent probe provider pending",
        "next_condition": "C07 source separation, rights and probe audit",
    },
}


class CalibrationProtocolError(ValueError):
    """Typed refusal retaining scope failure instead of substituting an algorithm."""

    def __init__(self, code: str, details: object = None) -> None:
        self.code, self.details = code, details
        super().__init__(code)


@dataclass(frozen=True)
class PolicyResult:
    """Source/parameter-bound threshold result shared with later C03/C06 providers.

    A result records a numerical operation, never grants population assumptions or
    source audit approval. Future unavailable policies require their own review.
    """

    policy: str
    status: str
    threshold: float | None
    nonmember_support: int
    target_fpr: float
    tail_probability: float | None
    confidence: float | None
    tie_rule: str
    claim_scope: str
    claim_status: str
    parameter_sha256: str
    source_sha256: str
    reason: str | None

    def as_dict(self) -> dict:
        return asdict(self)


def evaluate_policy(protocol: dict, values: object) -> PolicyResult:
    """Use the existing empirical higher calculation; do not implement C06 here."""
    if type(protocol) is dict and protocol.get("policy") in {"np_order", "conformal_order"}:
        _fail("policy_not_implemented_or_not_audited", POLICY_CATALOG[protocol["policy"]])
    _fields(protocol, FIELDS, "calibration_fields_differ")
    if type(protocol["target_fpr"]) not in (int, float) or not 0 < protocol["target_fpr"] < 1:
        _fail("invalid_target_fpr")
    if (
        protocol["tail_probability"] is not None
        or protocol["confidence"] is not None
        or protocol["claim_scope"] != "empirical_fixed_threshold_diagnostic"
    ):
        _fail("empirical_claim_parameters_differ")
    aggregation = protocol["aggregation"]
    _fields(aggregation, {"score", "rare", "spec_sha256"}, "invalid_aggregation")
    unit = protocol["calibration_unit"]
    if (
        unit not in {"row", "group"}
        or (unit == "row" and (aggregation["score"], aggregation["rare"]) != ("identity", None))
        or (
            unit == "group"
            and (
                aggregation["score"] not in {"mean", "max"}
                or aggregation["rare"] not in {"any", "all"}
            )
        )
    ):
        _fail("unit_aggregation_differs")
    if aggregation["spec_sha256"] != store.fingerprint(
        {
            "calibration_unit": unit,
            "score": aggregation["score"],
            "rare": aggregation["rare"],
            "tie_rule": "strict_greater_than",
            "stratum": "constant_within_unit",
        }
    ):
        _fail("aggregation_spec_hash_differs")
    a = np.asarray(values)
    if a.ndim != 1 or a.dtype.kind not in "ifu" or not np.isfinite(a).all():
        _fail("invalid_policy_scores")
    if protocol["policy"] != "empirical_higher":
        _fail("policy_not_implemented_or_not_audited", POLICY_CATALOG.get(protocol["policy"]))
    parameter = {
        k: protocol[k]
        for k in (
            "policy",
            "target_fpr",
            "tail_probability",
            "confidence",
            "calibration_unit",
            "aggregation",
            "claim_scope",
        )
    }
    threshold = calibrate_threshold(a, protocol["target_fpr"]) if a.size else None
    return PolicyResult(
        policy=protocol["policy"],
        status="estimated" if a.size else "not_evaluated_zero_support",
        threshold=threshold,
        nonmember_support=int(a.size),
        target_fpr=protocol["target_fpr"],
        tail_probability=protocol["tail_probability"],
        confidence=protocol["confidence"],
        tie_rule="strict_greater_than",
        claim_scope=protocol["claim_scope"],
        claim_status="not_established",
        parameter_sha256=store.fingerprint(parameter),
        source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        reason=None if a.size else "declared_stratum_zero_nonmember_support",
    )


def _fail(code: str, details: object = None):
    raise CalibrationProtocolError(code, details)


def _fields(value, expected, code):
    if type(value) is not dict or set(value) != set(expected):
        _fail(code)


def _text(value):
    return type(value) is str and bool(value.strip())


def _token(value):
    if value is None:
        return ["null", None]
    if type(value) is bool:
        return ["boolean", value]
    if type(value) is str:
        return ["string", value]
    if type(value) is int:
        return ["integer", value]
    if type(value) is float and math.isfinite(value):
        return ["number", value]
    _fail("invalid_typed_value")


def _same(a, b):
    return _token(a) == _token(b)


def _source(binding):
    _fields(binding, {"name", "path", "sha256", "bytes"}, "invalid_source_binding")
    if not _text(binding["name"]) or not _text(binding["path"]):
        _fail("invalid_source_binding")
    path = Path(binding["path"])
    store.checked_reference(
        {"path": path.name, "sha256": binding["sha256"], "bytes": binding["bytes"]}
    )
    if not path.is_absolute():
        _fail("absolute_owner_evidence_path_required")
    try:
        actual = store.reference(path, path.parent)
    except (OSError, ValueError):
        _fail("owner_evidence_unavailable")
    if actual != {"path": path.name, "sha256": binding["sha256"], "bytes": binding["bytes"]}:
        _fail("owner_evidence_hash_mismatch")
    return path


def _owner(protocol):
    bindings = protocol["source_bindings"]
    if type(bindings) is not list or not bindings:
        _fail("owner_evidence_required")
    paths = {}
    for binding in bindings:
        path = _source(binding)
        if binding["name"] in paths:
            _fail("duplicate_source_binding")
        paths[binding["name"]] = path
    permission = protocol["permissions"]
    _fields(permission, {"owner_evidence", "authority", "revision"}, "invalid_permission")
    if (
        not all(_text(permission[x]) for x in permission)
        or permission["owner_evidence"] not in paths
    ):
        _fail("owner_evidence_required")
    binding = next(b for b in bindings if b["name"] == permission["owner_evidence"])
    path = paths[permission["owner_evidence"]]
    evidence = store.verified_json_once(
        path.parent, {"path": path.name, "sha256": binding["sha256"], "bytes": binding["bytes"]}
    )
    _fields(
        evidence,
        {
            "schema_version",
            "authority",
            "revision",
            "visible_columns",
            "public_families",
            "calibration_nonmembership",
        },
        "invalid_owner_evidence",
    )
    if (
        evidence["schema_version"] != "shadow-zoo-routing-owner-evidence-v1"
        or any(evidence[x] != permission[x] for x in ("authority", "revision"))
        or evidence["calibration_nonmembership"] is not True
    ):
        _fail("permission_evidence_differs")
    if (
        type(evidence["visible_columns"]) is not dict
        or type(evidence["public_families"]) is not dict
    ):
        _fail("invalid_owner_evidence")
    return evidence


def _column(spec):
    _fields(
        spec,
        {"visibility", "source_role", "dtype_and_vocabulary", "derivation_parents"},
        "invalid_column_permission",
    )
    if spec["visibility"] != "public" or spec["source_role"] != "visible_query_feature":
        _fail("forbidden_routing_provenance")
    vocabulary = spec["dtype_and_vocabulary"]
    _fields(vocabulary, {"type", "values", "allow_unknown", "allow_missing"}, "invalid_vocabulary")
    if (
        vocabulary["type"] not in {"string", "integer", "number", "boolean"}
        or type(vocabulary["values"]) is not list
        or type(vocabulary["allow_unknown"]) is not bool
        or type(vocabulary["allow_missing"]) is not bool
    ):
        _fail("invalid_vocabulary")
    seen = []
    for value in vocabulary["values"]:
        _check_type(value, vocabulary)
        token = _token(value)
        if token in seen:
            _fail("duplicate_vocabulary")
        seen.append(token)
    if type(spec["derivation_parents"]) is not list:
        _fail("invalid_derivation_ancestry")
    for parent in spec["derivation_parents"]:
        _column(parent)


def _check_type(value, vocabulary):
    if value is None:
        if not vocabulary["allow_missing"]:
            _fail("missing_visible_value_forbidden")
        return
    kind = vocabulary["type"]
    valid = (
        kind == "string"
        and type(value) is str
        or kind == "integer"
        and type(value) is int
        or kind == "boolean"
        and type(value) is bool
        or kind == "number"
        and type(value) in (int, float)
        and math.isfinite(value)
    )
    if not valid:
        _fail("visible_value_type_differs")


def _predicate(ast, columns):
    if type(ast) is not dict or "op" not in ast:
        _fail("invalid_predicate")
    op = ast["op"]
    if op in {"and", "or"}:
        _fields(ast, {"op", "args"}, "invalid_predicate")
        if type(ast["args"]) is not list or not ast["args"]:
            _fail("invalid_predicate")
        for arg in ast["args"]:
            _predicate(arg, columns)
    elif op == "not":
        _fields(ast, {"op", "arg"}, "invalid_predicate")
        _predicate(ast["arg"], columns)
    elif op in {"eq", "in", "is_missing"}:
        fields = {"op", "column"} | (
            {"value"} if op == "eq" else {"values"} if op == "in" else set()
        )
        _fields(ast, fields, "invalid_predicate")
        if ast["column"] not in columns:
            _fail("undeclared_or_private_predicate_column")
        if op != "is_missing":
            values = [ast["value"]] if op == "eq" else ast["values"]
            if type(values) is not list or not values:
                _fail("invalid_predicate")
            for value in values:
                _check_type(value, columns[ast["column"]]["dtype_and_vocabulary"])
    else:
        _fail("unsupported_predicate_operator")


def _evaluate(ast, row):
    op = ast["op"]
    if op == "and":
        return all(_evaluate(x, row) for x in ast["args"])
    if op == "or":
        return any(_evaluate(x, row) for x in ast["args"])
    if op == "not":
        return not _evaluate(ast["arg"], row)
    value = row[ast["column"]]
    if op == "is_missing":
        return value is None
    return any(_same(value, v) for v in ([ast["value"]] if op == "eq" else ast["values"]))


def _predicate_literals(ast, result):
    """Enumerate equality classes for the finite C04 predicate language."""
    if ast["op"] in {"and", "or"}:
        for item in ast["args"]:
            _predicate_literals(item, result)
    elif ast["op"] == "not":
        _predicate_literals(ast["arg"], result)
    elif ast["op"] in {"eq", "in"}:
        result[ast["column"]].extend([ast["value"]] if ast["op"] == "eq" else ast["values"])


def _predicate_domain(vocabulary, literals):
    """Cover every legal eq/in/not/is_missing outcome, including unknown values.

    All values absent from the predicate's literal constants have the same truth
    vector. One fresh representative therefore covers that residual class; bool
    has a finite domain and needs no invented third value. This does not change
    what unknown observations are permitted at runtime.
    """
    domain = []
    candidates = vocabulary["values"] + ([None] if vocabulary["allow_missing"] else [])
    if vocabulary["allow_unknown"]:
        candidates += literals
    for value in candidates:
        if not any(_same(value, old) for old in domain):
            domain.append(value)
    if vocabulary["allow_unknown"]:
        if vocabulary["type"] == "boolean":
            for value in (False, True):
                if not any(_same(value, old) for old in domain):
                    domain.append(value)
        else:
            value = "__shadow_zoo_other__" if vocabulary["type"] == "string" else 0
            while any(_same(value, old) for old in domain):
                value = value + "_" if type(value) is str else value + 1
            domain.append(value)
    return domain


def validate_calibration_protocol(protocol: dict) -> dict:
    """Validate the complete C04 block and actual immutable owner evidence bytes."""
    _fields(protocol, FIELDS, "calibration_fields_differ")
    if protocol["schema_version"] != VERSION or not _text(protocol["analysis_id"]):
        _fail("calibration_version_or_analysis_differs")
    scope, policy = protocol["scope"], protocol["policy"]
    if scope not in {"global", "family_known", "visible_group", "release_probe"}:
        _fail("unknown_scope")
    if policy not in {"empirical_higher", "np_order", "conformal_order"}:
        _fail("unknown_policy")
    if type(protocol["target_fpr"]) not in (int, float) or not 0 < protocol["target_fpr"] < 1:
        _fail("invalid_target_fpr")
    if protocol["unknown_group_action"] not in {"stop", "global_fallback"}:
        _fail("unknown_group_action")
    if scope in {"global", "release_probe"} and protocol["unknown_group_action"] != "stop":
        _fail("fallback_scope_forbidden")
    evidence = _owner(protocol)
    aggregation = protocol["aggregation"]
    _fields(aggregation, {"score", "rare", "spec_sha256"}, "invalid_aggregation")
    unit = protocol["calibration_unit"]
    if (
        unit not in {"row", "group"}
        or (unit == "row" and (aggregation["score"], aggregation["rare"]) != ("identity", None))
        or (
            unit == "group"
            and (
                aggregation["score"] not in {"mean", "max"}
                or aggregation["rare"] not in {"any", "all"}
            )
        )
    ):
        _fail("unit_aggregation_differs")
    if aggregation["spec_sha256"] != store.fingerprint(
        {
            "calibration_unit": unit,
            "score": aggregation["score"],
            "rare": aggregation["rare"],
            "tie_rule": "strict_greater_than",
            "stratum": "constant_within_unit",
        }
    ):
        _fail("aggregation_spec_hash_differs")
    routing = protocol["routing"]
    _fields(routing, {"columns", "strata", "families"}, "invalid_routing_fields")
    if (
        type(routing["columns"]) is not dict
        or type(routing["strata"]) is not list
        or type(routing["families"]) is not list
    ):
        _fail("invalid_routing_fields")
    if scope != "visible_group" and (routing["columns"] or routing["strata"]):
        _fail("scope_forbids_predicates")
    if scope != "family_known" and routing["families"]:
        _fail("scope_forbids_family_routing")
    if scope == "visible_group":
        if not routing["columns"] or not routing["strata"]:
            _fail("visible_predicate_required")
        for name, column in routing["columns"].items():
            if not _text(name) or evidence["visible_columns"].get(name) != column:
                _fail("column_permission_evidence_differs")
            _column(column)
        keys = []
        for stratum in routing["strata"]:
            _fields(stratum, {"key", "predicate"}, "invalid_stratum")
            token = _token(stratum["key"])
            if token in keys or stratum["key"] is None:
                _fail("duplicate_or_null_stratum")
            keys.append(token)
            _predicate(stratum["predicate"], routing["columns"])
        literals = {name: [] for name in routing["columns"]}
        for stratum in routing["strata"]:
            _predicate_literals(stratum["predicate"], literals)
        domains = [
            _predicate_domain(column["dtype_and_vocabulary"], literals[name])
            for name, column in routing["columns"].items()
        ]
        for values in itertools.product(*domains):
            row = dict(zip(routing["columns"], values, strict=True))
            if sum(_evaluate(s["predicate"], row) for s in routing["strata"]) > 1:
                _fail("overlapping_strata")
    if scope == "family_known":
        if not routing["families"] or any(not _text(x) for x in routing["families"]):
            _fail("public_family_roster_required")
        if len(set(routing["families"])) != len(routing["families"]):
            _fail("duplicate_family")
    for which in ("calibration", "target"):
        mixture = protocol["mixture"]
        _fields(mixture, {"calibration", "target"}, "invalid_mixture")
        item = mixture[which]
        _fields(item, {"weights", "unknown_reason", "unit", "phase", "evidence"}, "invalid_mixture")
        if item["unit"] != unit or not _text(item["phase"]):
            _fail("mixture_unit_or_phase_differs")
        if item["weights"] is None:
            if not _text(item["unknown_reason"]):
                _fail("unknown_mixture_reason_required")
        else:
            if type(item["weights"]) is not dict or not item["weights"] or not item["evidence"]:
                _fail("mixture_evidence_required")
            try:
                weights = [Fraction(x) for x in item["weights"].values() if type(x) is str]
                if len(weights) != len(item["weights"]) or min(weights) < 0 or sum(weights) != 1:
                    _fail("invalid_mixture_weights")
            except (ValueError, ZeroDivisionError):
                _fail("invalid_mixture_weights")
        if which == "target" and item["phase"] == "confirmation_truth":
            _fail("confirmation_mixture_forbidden_for_threshold")
    if type(protocol["assumptions"]) is not list:
        _fail("invalid_assumptions")
    for item in protocol["assumptions"]:
        _fields(
            item,
            {"id", "status", "authority", "revision", "evidence", "unknown_reason"},
            "invalid_assumptions",
        )
        if item["status"] not in {"unconfirmed", "declared"} or not _text(item["id"]):
            _fail("invalid_assumptions")
        if item["status"] == "unconfirmed" and not _text(item["unknown_reason"]):
            _fail("assumption_unknown_reason_required")
        if item["status"] == "declared" and not all(
            item[k] for k in ("authority", "revision", "evidence")
        ):
            _fail("assumption_evidence_required")
    if scope == "release_probe":
        _fail("release_probe_unavailable", POLICY_CATALOG["release_probe"])
    if policy != "empirical_higher":
        _fail("policy_not_implemented_or_not_audited", POLICY_CATALOG[policy])
    if (
        protocol["tail_probability"] is not None
        or protocol["confidence"] is not None
        or protocol["claim_scope"] != "empirical_fixed_threshold_diagnostic"
    ):
        _fail("empirical_claim_parameters_differ")
    return copy.deepcopy(evidence)


def scope_key(
    protocol: dict, *, visible_row: dict | None = None, public_family: str | None = None
) -> str:
    """Route only explicit visible inputs; no truth/private-ID argument exists."""
    scope = protocol["scope"]
    if scope == "global":
        if visible_row is not None or public_family is not None:
            _fail("global_private_or_extra_routing_input")
        return "global"
    if scope == "family_known":
        if visible_row is not None or not _text(public_family):
            _fail("public_family_required")
        return "family:" + store.fingerprint(_token(public_family))
    if scope != "visible_group" or public_family is not None:
        _fail("unsupported_scope_input")
    columns = protocol["routing"]["columns"]
    if type(visible_row) is not dict or set(visible_row) != set(columns):
        _fail("visible_routing_columns_differ")
    for name, value in visible_row.items():
        v = columns[name]["dtype_and_vocabulary"]
        _check_type(value, v)
        if (
            value is not None
            and not v["allow_unknown"]
            and not any(_same(value, x) for x in v["values"])
        ):
            _fail("undeclared_visible_value")
    matched = [s for s in protocol["routing"]["strata"] if _evaluate(s["predicate"], visible_row)]
    if len(matched) > 1:
        _fail("overlapping_strata")
    return "group:" + store.fingerprint(_token(matched[0]["key"])) if matched else UNKNOWN


def _legacy_config(config):
    result = copy.deepcopy(config)
    result.pop("calibration", None)
    result["schema_version"] = "shadow-zoo-generalization-v1"
    return result


def validate_config_v2(config: dict, registry: Registry, learning: LearningRegistry) -> dict:
    from . import generalization as g

    if type(config) is not dict or config.get("schema_version") != "shadow-zoo-generalization-v2":
        _fail("explicit_v2_schema_required")
    if "calibration" not in config:
        _fail("calibration_block_required")
    evidence = validate_calibration_protocol(config["calibration"])
    g.validate_config(_legacy_config(config), registry, learning)
    protocol = config["calibration"]
    if config["target_fpr"] != protocol["target_fpr"]:
        _fail("root_calibration_target_differs")
    if protocol["scope"] == "family_known":
        if config["protocol"] != "family_known_audit":
            _fail("unknown_family_cannot_route_known_family")
        for world in config["worlds"]:
            public = evidence["public_families"].get(world["id"])
            _fields(
                public,
                {"value", "dataset_sha256", "generator_sha256"},
                "public_family_permission_missing",
            )
            if (
                not _text(public["value"])
                or public["dataset_sha256"] != store.fingerprint(world["dataset"])
                or public["generator_sha256"]
                != store.fingerprint(config["generators"][world["family"]])
            ):
                _fail("public_family_origin_differs")
    return evidence


def _allocate(bundle, definition, config):
    protocol = config["calibration"]
    grouped = protocol["calibration_unit"] == "group"
    groups.validate_groups(bundle, grouped)
    split = "test" if definition["role"] == "confirmation" else "train"
    frame = bundle.partitions[split]
    n, b = config["member_count"], config["background_count"]
    if len(bundle.source_ids[split]) != len(frame):
        _fail("source_ids_unaligned")
    positions = groups.positions(bundle.group_ids[split]) if grouped else None
    units = list(positions) if grouped else list(range(len(frame)))
    if len(units) < 2 * n + b:
        _fail("insufficient_world_units")
    order = np.random.default_rng(definition["seed"]).permutation(len(units))[: 2 * n + b]
    selected = [
        [j for i in indices for j in positions[units[i]]] if grouped else indices.tolist()
        for indices in (order[:n], order[n : 2 * n], order[2 * n :])
    ]
    member, control, background = [frame.iloc[x].reset_index(drop=True) for x in selected]
    member_indices, control_indices, background_indices = selected
    query_indices = member_indices + control_indices
    shuffle = np.random.default_rng(definition["seed"] + 1).permutation(len(query_indices))
    query = pd.concat([member, control], ignore_index=True).iloc[shuffle].reset_index(drop=True)
    ids = [
        bundle.source_ids[split][j] for j in member_indices + control_indices + background_indices
    ]
    truth = {
        "labels": ([1] * len(member) + [0] * len(control)),
        "query_ids": [bundle.source_ids[split][j] for j in query_indices],
    }
    truth = {k: [values[int(i)] for i in shuffle] for k, values in truth.items()}
    if grouped:
        truth["query_groups"] = [bundle.group_ids[split][query_indices[int(i)]] for i in shuffle]
    return member, control, background, query, ids, truth


def prepare_v2(
    root: Path,
    config: dict,
    registry: Registry,
    learning: LearningRegistry,
    anchor: str | None = None,
) -> dict:
    from . import generalization as g

    evidence = validate_config_v2(config, registry, learning)
    paths = g._sources(config, registry, learning)
    contract = {
        "config": config,
        "sources": runner.source_contract(paths),
        "environment": runner.environment(),
        "adapters": g._identities(config, registry, learning),
        "calibration_protocol_sha256": store.fingerprint(config["calibration"]),
        "routing_owner_evidence": evidence,
    }
    if (root / "plan.lock.json.anchor.json").exists():
        ref = store.read_json(root / "plan.lock.json.anchor.json")
        if anchor is not None and ref["sha256"] != anchor:
            raise ValueError("Caller plan anchor differs")
        plan = store.verified_json(root, ref)
        if any(plan[k] != v for k, v in contract.items()):
            raise ValueError("Generalization inputs/code/environment changed; use a new run")
        for e in plan["external_sources"]:
            if store.reference(Path(e["path"]), Path(e["path"]).parent) != e["reference"]:
                raise ValueError("External dataset hash mismatch")
        store.verify(
            root, plan["snapshots"] + [r for w in plan["worlds"] for r in w["leaves"].values()]
        )
        return plan
    if anchor is not None:
        raise ValueError("Anchor requires prepared run")
    worlds, external, schemas, source_roles, snapshots = [], [], [], {}, []
    for binding in config["calibration"]["source_bindings"]:
        p = _source(binding)
        external.append({"path": str(p), "reference": store.reference(p, p.parent)})
    for label, p in paths.items():
        store.publish(root / "source_snapshot" / label, p.read_bytes())
        snapshots.append(store.reference(root / "source_snapshot" / label, root))
    for i, definition in enumerate(config["worlds"]):
        spec = definition["dataset"]
        bundle = registry.get("dataset", spec["adapter"]).function(copy.deepcopy(spec["params"]))
        if set(bundle.partitions) != {"train", "test"}:
            raise ValueError("Generalization v2 requires train/test partitions")
        schema = bundle.schema
        schemas.append(schema.as_dict())
        for p in bundle.source_files:
            ref = store.reference(p, p.parent)
            if (
                bundle.custody.get("loaded_source_hashes", {}).get(str(p.resolve()))
                != ref["sha256"]
            ):
                raise ValueError("Dataset loaded byte custody differs")
            external.append({"path": str(p.resolve()), "reference": ref})
        split = "test" if definition["role"] == "confirmation" else "train"
        frame = bundle.partitions[split]
        validate(frame, schema)
        member, control, background, query, ids, truth = _allocate(bundle, definition, config)
        if len(set(ids)) != len(ids):
            raise ValueError("Repeated source identity within world")
        for identifier in ids:
            if identifier in source_roles and source_roles[identifier] != definition["role"]:
                raise ValueError(
                    "Source record crosses training/selection/calibration/confirmation"
                )
            source_roles[identifier] = definition["role"]
        rare = config["rare"]
        if rare and rare["column"] not in schema.columns:
            raise ValueError("Unknown rare column")
        for name in config["calibration"]["routing"]["columns"]:
            if name not in schema.columns:
                _fail("routing_column_not_in_visible_schema")
        # Route visible rows before generator fit; never use truth for stratum assignment.
        row_keys = _route_rows(config["calibration"], query, evidence, definition)
        if config["calibration"]["calibration_unit"] == "group":
            _unit_scope_keys(truth["query_groups"], row_keys)
        prefix = f"worlds/{i}"
        leaves = {
            k: runner._save(root, f"{prefix}/{k}.json", f.to_dict("records"))
            for k, f in (
                ("member", member),
                ("control", control),
                ("background", background),
                ("query", query),
            )
        }
        if config["calibration"]["calibration_unit"] == "group":
            leaves["query_units"] = runner._save(
                root,
                f"{prefix}/query_units.json",
                {
                    "schema_version": "shadow-zoo-query-units-v2",
                    "calibration_unit": "group",
                    "ids": truth["query_groups"],
                },
            )
        leaves["truth"] = runner._save(
            root,
            f"{prefix}/truth.json",
            {
                **truth,
                "rare": (query[rare["column"]] == rare["equals"]).tolist()
                if rare
                else [False] * len(query),
            },
        )
        worlds.append(
            {
                **definition,
                "index": i,
                "leaves": leaves,
                "source_ids": ids,
                "custody": bundle.custody,
            }
        )
    if any(s != schemas[0] for s in schemas):
        raise ValueError("Transfer worlds require identical visible schema")
    if runner.source_contract(paths) != contract["sources"]:
        raise ValueError("Code changed during source capture")
    plan = {
        **contract,
        "schema": schemas[0],
        "worlds": worlds,
        "snapshots": snapshots,
        "external_sources": external,
        "information_boundary": "trusted_function_arguments",
        "attacker_visible": ["release", "background", "query", "schema", "fixed_feature_names"],
        "evaluator_only": [
            "world_id",
            "family",
            "population",
            "source_ids",
            "query_unit_ids",
            "calibration_truth",
            "confirmation_truth",
        ],
    }
    runner._seal(root, "plan.lock.json", plan)
    return plan


def _route_rows(protocol, query, evidence, world):
    if protocol["scope"] == "family_known":
        public = evidence["public_families"][world["id"]]["value"]
        return [scope_key(protocol, public_family=public)] * len(query)
    if protocol["scope"] == "global":
        return [scope_key(protocol)] * len(query)
    return [
        scope_key(
            protocol, visible_row={name: row[name] for name in protocol["routing"]["columns"]}
        )
        for row in query.to_dict("records")
    ]


def _unit_scope_keys(ids, row_keys):
    """Check evaluator unit metadata without accepting any membership labels."""
    if type(ids) is not list or len(ids) != len(row_keys) or any(not _text(x) for x in ids):
        _fail("group_ids_missing_or_unaligned")
    for indices in groups.positions(ids).values():
        if len({row_keys[i] for i in indices}) != 1:
            _fail("stratum_conflicts_within_unit")


def _verified_unit_keys(root, plan, world, row_keys):
    if plan["config"]["calibration"]["calibration_unit"] == "row":
        return None
    reference = world["leaves"].get("query_units")
    if reference is None:
        _fail("query_units_missing")
    packet = store.verified_json(root, reference)
    _fields(packet, {"schema_version", "calibration_unit", "ids"}, "query_unit_fields_differ")
    if (
        packet["schema_version"] != "shadow-zoo-query-units-v2"
        or packet["calibration_unit"] != "group"
    ):
        _fail("query_unit_schema_differs")
    _unit_scope_keys(packet["ids"], row_keys)
    return packet["ids"]


def _require_truth_units(protocol, truth, expected_ids):
    if protocol["calibration_unit"] == "group" and truth.get("query_groups") != expected_ids:
        _fail("truth_query_unit_mapping_differs")


def _check_plan(root, plan, registry=None, learning=None):
    from . import generalization as g

    sealed = runner._read_seal(root, "plan.lock.json")
    if sealed != plan or sealed.get("calibration_protocol_sha256") != store.fingerprint(
        plan["config"]["calibration"]
    ):
        _fail("plan_or_protocol_seal_differs")
    # Active source checks are separate from frozen snapshot integrity.
    if (
        runner.source_contract(
            g._sources(
                plan["config"],
                registry or default_registry(),
                learning or default_learning_registry(),
            )
        )
        != plan["sources"]
    ):
        _fail("active_source_contract_differs")
    if (
        g._identities(
            plan["config"], registry or default_registry(), learning or default_learning_registry()
        )
        != plan["adapters"]
    ):
        _fail("active_adapter_identity_differs")
    if runner.environment() != plan["environment"]:
        _fail("active_environment_differs")
    for source in plan["external_sources"]:
        if (
            store.reference(Path(source["path"]), Path(source["path"]).parent)
            != source["reference"]
        ):
            _fail("external_source_changed")
    store.verify(root, plan["snapshots"])
    if (
        validate_calibration_protocol(plan["config"]["calibration"])
        != plan["routing_owner_evidence"]
    ):
        _fail("routing_owner_evidence_changed")


def _prediction_barrier(root, plan, predictions, registry=None, learning=None):
    from . import generalization as g

    _check_plan(root, plan, registry, learning)
    sealed = runner._read_seal(root, "predict-seal.json")
    plan_ref = store.reference(root / "plan.lock.json", root)
    if predictions != sealed or sealed["plan"] != plan_ref:
        _fail("prediction_seal_differs")
    expected = [w["index"] for w in plan["worlds"] if w["role"] in {"calibration", "confirmation"}]
    if [r["index"] for r in sealed["records"]] != expected:
        _fail("prediction_coverage_differs")
    feature_seal = runner._read_seal(root, "features-seal.json")
    models = runner._read_seal(root, "attack_fit-seal.json")
    if feature_seal["plan"] != plan_ref or models["plan"] != plan_ref:
        _fail("upstream_plan_differs")
    if [r["index"] for r in feature_seal["records"]] != list(range(len(plan["worlds"]))):
        _fail("feature_coverage_differs")
    if [m["arm"] for m in models["records"]] != list(g.ARMS[1:]):
        _fail("model_coverage_differs")
    features = {r["index"]: r for r in feature_seal["records"]}
    for r in sealed["records"]:
        inputs = [features[r["index"]]["features"], *[m["model"] for m in models["records"]]]
        key = {"stage": "predict", "identity": str(r["index"]), "plan": plan_ref}
        path, receipt = runner._receipt(root, key, [plan_ref, *inputs])
        if receipt is None or runner._read_seal(root, str(path.relative_to(root))) != receipt:
            _fail("prediction_receipt_missing_or_changed")
        if receipt["outputs"] != [r["prediction"]]:
            _fail("prediction_leaf_receipt_differs")
        world = plan["worlds"][r["index"]]
        query = store.verified_json(root, world["leaves"]["query"])
        row_keys = _route_rows(
            plan["config"]["calibration"],
            pd.DataFrame(query),
            plan["routing_owner_evidence"],
            world,
        )
        _verified_unit_keys(root, plan, world, row_keys)
        scores = store.verified_json(root, r["prediction"])
        _fields(scores, {"scores"}, "prediction_fields_differ")
        _fields(scores["scores"], g.ARMS, "prediction_arms_differ")
        for values in scores["scores"].values():
            a = np.asarray(values)
            if a.shape != (len(query),) or a.dtype.kind not in "ifu" or not np.isfinite(a).all():
                _fail("prediction_shape_or_value_differs")
    return store.reference(root / "predict-seal.json", root)


def _units(plan, world, truth, values, keys):
    protocol = plan["config"]["calibration"]
    labels, rare = np.asarray(truth["labels"]), np.asarray(truth["rare"])
    values = np.asarray(values)
    if (
        labels.shape != values.shape
        or rare.shape != values.shape
        or len(keys) != len(values)
        or len(truth["query_ids"]) != len(values)
        or labels.dtype.kind not in "iu"
        or not np.isin(labels, [0, 1]).all()
        or rare.dtype.kind != "b"
    ):
        _fail("truth_score_alignment_or_labels_differ")
    if protocol["calibration_unit"] == "row":
        return values, labels, rare, keys, truth["query_ids"]
    if (
        type(truth.get("query_groups")) is not list
        or len(truth["query_groups"]) != len(values)
        or any(not _text(x) for x in truth["query_groups"])
    ):
        _fail("group_ids_missing_or_unaligned")
    positions = groups.positions(truth["query_groups"])
    for indices in positions.values():
        if len({keys[i] for i in indices}) != 1:
            _fail("stratum_conflicts_within_unit")
    group_plan = {
        "config": {
            "group": {
                "aggregation": protocol["aggregation"]["score"],
                "rare_aggregation": protocol["aggregation"]["rare"],
            }
        }
    }
    score_values, unit_labels, unit_rare = groups.membership_inputs(group_plan, truth, values)
    return (
        score_values,
        unit_labels,
        unit_rare,
        [keys[i[0]] for i in positions.values()],
        list(positions),
    )


def _declared_keys(protocol):
    if protocol["scope"] == "global":
        return ["global"]
    if protocol["scope"] == "family_known":
        return [
            scope_key(protocol, public_family=value) for value in protocol["routing"]["families"]
        ]
    return ["group:" + store.fingerprint(_token(s["key"])) for s in protocol["routing"]["strata"]]


def calibrate_v2(
    root: Path,
    plan: dict,
    predictions: dict,
    *,
    registry: Registry | None = None,
    learning: LearningRegistry | None = None,
) -> dict:
    """Read calibration truth only after complete prediction coverage verification."""
    from . import generalization as g

    prediction_ref = _prediction_barrier(root, plan, predictions, registry, learning)
    protocol = plan["config"]["calibration"]
    if (root / "calibrate-seal.json.anchor.json").exists():
        result = runner._read_seal(root, "calibrate-seal.json")
        if result["prediction"] != prediction_ref or result["protocol_sha256"] != store.fingerprint(
            protocol
        ):
            _fail("threshold_protocol_or_prediction_differs")
        store.verify(root, result["inputs"])
        return result
    keys = _declared_keys(protocol)
    pools = {(key, arm): [] for key in dict.fromkeys([*keys, "global"]) for arm in g.ARMS}
    unique, populations = {k: set() for k in pools}, {k: set() for k in pools}
    inputs = [store.reference(root / "plan.lock.json", root), prediction_ref]
    for record in predictions["records"]:
        world = plan["worlds"][record["index"]]
        if world["role"] != "calibration":
            continue
        query = runner._table(root, world["leaves"]["query"], TableSchema.from_dict(plan["schema"]))
        row_keys = _route_rows(protocol, query, plan["routing_owner_evidence"], world)
        unit_ids = _verified_unit_keys(root, plan, world, row_keys)
        truth = store.verified_json(root, world["leaves"]["truth"])
        _require_truth_units(protocol, truth, unit_ids)
        scores = store.verified_json(root, record["prediction"])["scores"]
        inputs.extend([record["prediction"], world["leaves"]["query"], world["leaves"]["truth"]])
        for arm in g.ARMS:
            values, labels, _, unit_keys, ids = _units(plan, world, truth, scores[arm], row_keys)
            for value, label, key, identifier in zip(values, labels, unit_keys, ids, strict=True):
                if label != 0:
                    continue
                for effective in dict.fromkeys([key, "global"]):
                    if (effective, arm) not in pools:
                        continue  # Authorized unknown observations enter only the global pool.
                    pair = effective, arm
                    pools[pair].append(float(value))
                    unique[pair].add(identifier)
                    populations[pair].add(world["population"])
    thresholds = []
    for pair, values in pools.items():
        key, arm = pair
        policy_result = evaluate_policy(protocol, np.asarray(values))
        threshold = policy_result.threshold
        thresholds.append(
            {
                "policy_result": policy_result.as_dict(),
                "scope_key": key,
                "arm": arm,
                "threshold": threshold,
                "status": "estimated" if values else "not_evaluated_zero_support",
                "nonmember_support": len(values),
                "unique_unit_ids": len(unique[pair]),
                "declared_population_clusters": len(populations[pair]),
                "calibration_positives": sum(v > threshold for v in values) if values else None,
                "threshold_ties": sum(v == threshold for v in values) if values else None,
            }
        )
    if any(t["threshold"] is None for t in thresholds if t["scope_key"] == "global"):
        _fail("global_support_empty", thresholds)
    result = {
        "schema_version": "shadow-zoo-calibration-seal-v2",
        "inputs": inputs,
        "prediction": prediction_ref,
        "protocol": protocol,
        "protocol_sha256": store.fingerprint(protocol),
        "thresholds": thresholds,
        "tie_rule": "strict_greater_than",
        "confirmation_truth_used": False,
        "claim_status": "not_established",
        "owner_identity_authenticated": False,
    }
    runner._seal(root, "calibrate-seal.json", result)
    return result


def _threshold(protocol, thresholds, key, arm):
    local = thresholds.get((key, arm))
    if local is not None and local["status"] == "estimated":
        return local, {
            "fallback_used": False,
            "requested_scope": key,
            "effective_scope": key,
            "fallback_reason": None,
            "conditional_claim_status": "not_established",
        }
    reason = (
        "declared_stratum_zero_nonmember_support"
        if local is not None
        else "authorized_observation_key_absent_from_calibration"
    )
    if protocol["unknown_group_action"] != "global_fallback":
        _fail(
            "routing_support_missing",
            {
                "reason": reason,
                "scope_key": key,
                "arm": arm,
                "status": "not_estimated",
                "threshold": None,
            },
        )
    global_threshold = thresholds.get(("global", arm))
    if global_threshold is None or global_threshold["status"] != "estimated":
        _fail("global_support_empty")
    return global_threshold, {
        "fallback_used": True,
        "requested_scope": key,
        "effective_scope": "global",
        "fallback_reason": reason,
        "conditional_claim_status": "not_established",
    }


def _counts(values, labels, rare, predicted):
    result = {}
    for name, mask in (
        ("member", labels == 1),
        ("nonmember", labels == 0),
        ("rare_member", (labels == 1) & rare),
        ("rare_nonmember", (labels == 0) & rare),
    ):
        support, positives = int(mask.sum()), int(predicted[mask].sum())
        result.update(
            {
                name + "_support": support,
                name + "_positives": positives,
                name + "_rate": positives / support if support else None,
            }
        )
    result.update(tpr=result["member_rate"], fpr=result["nonmember_rate"])
    return result


def score_v2(
    root: Path,
    plan: dict,
    predictions: dict,
    calibration: dict,
    *,
    registry: Registry | None = None,
    learning: LearningRegistry | None = None,
) -> dict:
    """Resolve every route and verify thresholds before opening confirmation labels."""
    from . import generalization as g

    prediction_ref = _prediction_barrier(root, plan, predictions, registry, learning)
    sealed = runner._read_seal(root, "calibrate-seal.json")
    protocol = plan["config"]["calibration"]
    if (
        sealed != calibration
        or sealed["prediction"] != prediction_ref
        or sealed["protocol_sha256"] != store.fingerprint(protocol)
        or sealed["protocol"] != protocol
    ):
        _fail("threshold_protocol_or_prediction_differs")
    store.verify(root, sealed["inputs"])
    calibration_ref = store.reference(root / "calibrate-seal.json", root)
    if (root / "report.json.anchor.json").exists():
        report = runner._read_seal(root, "report.json")
        if report["prediction"] != prediction_ref or report["calibration"] != calibration_ref:
            _fail("report_parent_differs")
        store.verify(root, report["inputs"])
        return report
    thresholds = {(t["scope_key"], t["arm"]): t for t in sealed["thresholds"]}
    resolved = []
    for record in predictions["records"]:
        world = plan["worlds"][record["index"]]
        if world["role"] != "confirmation":
            continue
        query = runner._table(root, world["leaves"]["query"], TableSchema.from_dict(plan["schema"]))
        row_keys = _route_rows(protocol, query, plan["routing_owner_evidence"], world)
        routes = {
            (key, arm): _threshold(protocol, thresholds, key, arm)
            for key in dict.fromkeys(row_keys)
            for arm in g.ARMS
        }
        unit_ids = _verified_unit_keys(root, plan, world, row_keys)
        resolved.append((record, world, row_keys, routes, unit_ids))
    opening = {
        "prediction": prediction_ref,
        "calibration": calibration_ref,
        "protocol_sha256": store.fingerprint(protocol),
    }
    runner._seal(root, "confirmation-opening.json", opening)
    rows, overall, inputs = [], [], [prediction_ref, calibration_ref]
    for record, world, row_keys, routes, unit_ids in resolved:
        truth = store.verified_json(root, world["leaves"]["truth"])
        _require_truth_units(protocol, truth, unit_ids)
        scores = store.verified_json(root, record["prediction"])["scores"]
        inputs.extend([record["prediction"], world["leaves"]["query"], world["leaves"]["truth"]])
        for arm in g.ARMS:
            values, labels, rare, keys, _ = _units(plan, world, truth, scores[arm], row_keys)
            chosen = [routes[key, arm][0]["threshold"] for key in keys]
            predicted = values > np.asarray(chosen)
            common = {
                "world": world["id"],
                "population": world["population"],
                "arm": arm,
                "calibration_unit": protocol["calibration_unit"],
            }
            overall.append(
                {
                    **common,
                    **_counts(values, labels, rare, predicted),
                    "threshold_type": "routed_per_unit",
                }
            )
            for key in dict.fromkeys(keys):
                mask = np.asarray([x == key for x in keys])
                threshold, routing = routes[key, arm]
                rows.append(
                    {
                        **common,
                        "scope_key": key,
                        **routing,
                        "threshold": threshold["threshold"],
                        "threshold_reference": {
                            "seal": calibration_ref,
                            "scope_key": threshold["scope_key"],
                            "arm": arm,
                        },
                        "calibration_nonmember_support": threshold["nonmember_support"],
                        **_counts(values[mask], labels[mask], rare[mask], predicted[mask]),
                    }
                )
    report = {
        "schema_version": "shadow-zoo-generalization-report-v2",
        "inputs": inputs,
        "prediction": prediction_ref,
        "calibration": calibration_ref,
        "protocol": protocol,
        "protocol_sha256": store.fingerprint(protocol),
        "metrics": rows,
        "overall": overall,
        "calibration_truth_retuning": False,
        "claim_status": "not_established",
        "official_score": False,
        "formal_privacy_guarantee": None,
        "OS_isolation": False,
        "inference_scope": "declared unit rates; no verified population independence",
    }
    runner._seal(root, "report.json", report)
    return report


def run_v2(
    config: dict,
    output: Path,
    *,
    until: str = "score",
    anchor: str | None = None,
    registry: Registry | None = None,
    learning: LearningRegistry | None = None,
) -> dict:
    """Run explicit v2 in a new root; v1 artifacts and entry points stay unchanged."""
    from . import generalization as g

    if until not in g.STAGES:
        _fail("unknown_generalization_stage")
    config = copy.deepcopy(config)
    root = Path(output).resolve()
    registry, learning = registry or default_registry(), learning or default_learning_registry()
    validate_config_v2(
        config, registry, learning
    )  # Reject permissions before generation/admission.
    root.parent.mkdir(parents=True, exist_ok=True)
    resources = runner.admission(root)
    for variable in runner.THREAD_VARIABLES:
        os.environ[variable] = "1"
    started = time.perf_counter()
    with threadpool_limits(limits=1), execution.exclusive_run(root):
        plan = prepare_v2(root, config, registry, learning, anchor)
        value = plan
        if until != "prepare":
            value = g.generate(root, plan, learning, sample=False)
        if g.STAGES.index(until) >= g.STAGES.index("sample"):
            value = sampled = g.generate(root, plan, learning, sample=True)
        if g.STAGES.index(until) >= g.STAGES.index("features"):
            value = feature_seal = g.features(root, plan, sampled)
        if g.STAGES.index(until) >= g.STAGES.index("attack_fit"):
            value = models = g.fit_attacks(root, plan, feature_seal, learning)
        if g.STAGES.index(until) >= g.STAGES.index("predict"):
            value = predictions = g.predict(root, plan, feature_seal, models, learning)
        if g.STAGES.index(until) >= g.STAGES.index("calibrate"):
            value = calibration = calibrate_v2(
                root, plan, predictions, registry=registry, learning=learning
            )
        if until == "score":
            value = score_v2(
                root, plan, predictions, calibration, registry=registry, learning=learning
            )
    invocation = {
        "stage": until,
        "resources": resources,
        "wall_seconds": time.perf_counter() - started,
        "peak_rss_mib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024,
        "effective_workers": 1,
        "threads_per_worker": 1,
        "plan_sha256": store.reference(root / "plan.lock.json", root)["sha256"],
    }
    store.publish_json(root / "invocations" / f"{time.time_ns()}.json", invocation)
    return {"stage": until, "plan_sha256": invocation["plan_sha256"], "result": value}
