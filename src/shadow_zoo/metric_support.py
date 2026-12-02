"""Opt-in typed support and descriptors for the Zoo-original Z02-W01 spec.

Existing evaluators own metric values, group reduction, thresholds and summaries.
This module binds already computed leaves to explicit identities and describes
their weights. Only an explicitly requested pooled ratio is newly calculated.
No filesystem access, truth opening, model invocation or interval is performed.
"""

from __future__ import annotations

import hashlib
import json
import math
from collections import Counter

VERSION = "shadow-zoo-metric-support-v2"
UNITS = frozenset({"record", "group", "class_pair", "fold", "release", "population"})
SUPPORT_FIELDS = frozenset({
    "unit", "count", "record_count", "unique_queries", "extended_scores",
    "releases", "declared_populations", "independence_evidence_ref", "unavailable_reason",
})
IDENTITY_FIELDS = frozenset({
    "episode", "fold", "release", "population", "family", "method", "role", "target",
    "condition", "pair_identity",
})
POLICIES = frozenset({
    "equal_fold", "equal_group_within_fold_then_equal_fold",
    "equal_release_within_population_then_equal_population",
})


class MetricSupportError(ValueError):
    """Sanitized field/reason diagnostic without source identifiers or values."""

    def __init__(self, reason: str, field: str):
        self.reason, self.field = reason, field
        super().__init__(f"{reason}: {field}")


def _require(condition: bool, reason: str, field: str) -> None:
    if not condition:
        raise MetricSupportError(reason, field)


def _text(value: object, field: str, *, nullable: bool = False) -> None:
    _require(
        (nullable and value is None) or (type(value) is str and bool(value.strip())),
        "invalid_text", field,
    )


def _count(value: object, field: str, *, nullable: bool = False) -> None:
    _require(
        (nullable and value is None) or (type(value) is int and value >= 0),
        "invalid_count", field,
    )


def _copy(value: object):
    try:
        return json.loads(json.dumps(value, allow_nan=False, sort_keys=True))
    except (ValueError, TypeError, RecursionError):
        raise MetricSupportError("invalid_json_value", "payload") from None


def _hash(value: object) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    ).hexdigest()


def validate_support(value: dict) -> dict:
    """Validate the exact typed denominator shape; return a detached copy.

    ``unit`` describes the support denominator, not the metric's physical unit.
    Declared population counts and an evidence reference do not certify that the
    evidence is valid or that the declared populations are independent.
    """
    _require(type(value) is dict and set(value) == SUPPORT_FIELDS, "invalid_shape", "support")
    _require(type(value["unit"]) is str and value["unit"] in UNITS,
             "unsupported_unit", "unit")
    counters = SUPPORT_FIELDS - {"unit", "independence_evidence_ref", "unavailable_reason"}
    for field in sorted(counters):
        _count(value[field], field, nullable=True)
    _text(value["independence_evidence_ref"], "independence_evidence_ref", nullable=True)
    _text(value["unavailable_reason"], "unavailable_reason", nullable=True)
    _require(
        all(value[f] is not None for f in counters) or value["unavailable_reason"] is not None,
        "missing_unavailable_reason", "support",
    )
    if value["unit"] == "record" and None not in (value["count"], value["record_count"]):
        _require(value["count"] == value["record_count"], "unit_count_mismatch", "record_count")
    if value["unit"] == "group" and None not in (value["count"], value["record_count"]):
        _require(value["count"] <= value["record_count"], "unit_count_mismatch", "record_count")
    alias = {"release": "releases", "population": "declared_populations"}.get(value["unit"])
    if alias is not None and None not in (value["count"], value[alias]):
        _require(value["count"] == value[alias], "unit_count_mismatch", alias)
    return _copy(value)


def _identity(identity: dict) -> dict:
    _require(type(identity) is dict and set(identity) == IDENTITY_FIELDS,
             "invalid_shape", "identity")
    for field in sorted(IDENTITY_FIELDS - {"fold"}):
        _text(identity[field], field, nullable=field not in {"family", "method", "role"})
    _require(identity["fold"] is None or type(identity["fold"]) is int
             or (type(identity["fold"]) is str and bool(identity["fold"].strip())),
             "invalid_identity", "fold")
    _require(identity["episode"] is not None or identity["release"] is not None,
             "identity_not_recorded", "episode_or_release")
    return _copy(identity)


def _source(source_ref: dict | None) -> dict | None:
    if source_ref is None:
        return None
    _require(type(source_ref) is dict and set(source_ref) == {"artifact", "pointer"},
             "invalid_shape", "source_ref")
    record = source_ref["artifact"]
    _require(type(record) is dict and set(record) == {"path", "sha256", "bytes"},
             "invalid_shape", "source_ref.artifact")
    _text(record["path"], "source_ref.path")
    _require(not record["path"].startswith("/") and "\\" not in record["path"]
             and "\x00" not in record["path"]
             and all(part not in {"", ".", ".."} for part in record["path"].split("/")),
             "unsafe_reference", "source_ref.path")
    _count(record["bytes"], "source_ref.bytes")
    digest = record["sha256"]
    _require(type(digest) is str and len(digest) == 64
             and all(c in "0123456789abcdef" for c in digest),
             "invalid_reference", "source_ref.sha256")
    _require(type(source_ref["pointer"]) is str
             and (source_ref["pointer"] == "" or source_ref["pointer"].startswith("/")),
             "invalid_reference", "source_ref.pointer")
    return _copy(source_ref)


def describe_leaf(
    metrics: dict, *, identity: dict, unit: str, count: int, record_count: int | None,
    query_ids: list[str] | None, query_scope: str, source_ref: dict | None,
    weighting: str, numerator: int | None = None, extended_scores: int | None = None,
    independence_evidence_ref: str | None = None,
) -> dict:
    """Bind a computed metric leaf to caller-held identity and provenance.

    Query IDs identify source queries within the explicitly supplied scope. Their
    hashes permit deduplication across releases without exposing the raw roster.
    A population/release not recorded in the input stays unavailable.
    """
    identity, source_ref = _identity(identity), _source(source_ref)
    _require(type(metrics) is dict and bool(metrics), "invalid_shape", "metrics")
    copied = _copy(metrics)
    for field, value in copied.items():
        _text(field, "metric_name")
        _require(value is None or (type(value) in {int, float} and math.isfinite(value)),
                 "invalid_metric_value", "metrics")
    _text(query_scope, "query_scope")
    _text(weighting, "weighting")
    tokens = None
    if query_ids is not None:
        _require(type(query_ids) is list, "invalid_shape", "query_ids")
        for query in query_ids:
            _text(query, "query_ids")
        _require(len(query_ids) == len(set(query_ids)), "duplicate_identity", "query_ids")
        tokens = sorted(_hash([query_scope, query]) for query in query_ids)
        if record_count is not None:
            _require(record_count == len(query_ids), "identity_count_mismatch", "record_count")
    _count(numerator, "numerator", nullable=True)
    _count(count, "count")
    _require(numerator is None or numerator <= count, "invalid_numerator", "numerator")
    reasons = []
    if tokens is None:
        reasons.append("query_identity_not_recorded")
    if record_count is None:
        reasons.append("record_count_not_recorded")
    if identity["release"] is None:
        reasons.append("release_identity_not_recorded")
    if identity["population"] is None:
        reasons.append("population_identity_not_recorded")
    support = validate_support({
        "unit": unit, "count": count, "record_count": record_count,
        "unique_queries": None if tokens is None else len(tokens),
        "extended_scores": count if extended_scores is None else extended_scores,
        "releases": None if identity["release"] is None else 1,
        "declared_populations": None if identity["population"] is None else 1,
        "independence_evidence_ref": independence_evidence_ref,
        "unavailable_reason": ";".join(reasons) or None,
    })
    return {
        "schema_version": VERSION, "kind": "leaf", "identity": identity,
        "leaf_key": _hash([identity, sorted(copied), source_ref]),
        "source_ref": source_ref,
        "source_unavailable_reason": (
            "source_reference_not_recorded" if source_ref is None else None
        ),
        "metrics": copied, "support": support, "weighting": weighting,
        "numerator": numerator, "query_identity_tokens": tokens,
        "independence_established": False,
    }


def describe_membership_leaf(
    metrics: dict, *, identity: dict, unit: str, record_count: int | None,
    query_ids: list[str] | None, query_scope: str, source_ref: dict | None,
) -> dict:
    """Bind the original role-specific rate/count fields after row/group reduction."""
    identity = _identity(identity)
    _require(type(metrics) is dict, "invalid_shape", "metrics")
    role = identity.get("role")
    _require(role in {"member", "nonmember", "rare_member", "rare_nonmember"},
             "unsupported_role", "role")
    _require(type(unit) is str and unit in {"record", "group"}, "unsupported_unit", "unit")
    fields = [f"{role}_{suffix}" for suffix in ("support", "positives", "rate")]
    _require(all(f in metrics for f in fields), "missing_metric_leaf", "metrics")
    name = {"member": "tpr", "nonmember": "fpr",
            "rare_member": "rare_tpr", "rare_nonmember": "rare_fpr"}[role]
    return describe_leaf(
        {name: metrics[fields[2]]}, identity=identity, unit=unit,
        count=metrics[fields[0]], numerator=metrics[fields[1]], record_count=record_count,
        query_ids=query_ids, query_scope=query_scope, source_ref=source_ref,
        weighting="equal_record" if unit == "record" else "one_aggregated_score_per_group",
    )


def describe_attribute_leaf(
    metrics: dict, *, identity: dict, numeric: bool, grouped: bool,
    query_ids: list[str] | None, query_scope: str, source_ref: dict | None,
) -> dict:
    """Bind original point metrics; group correct_records is never a rate numerator."""
    _require(type(metrics) is dict, "invalid_shape", "metrics")
    _require(type(numeric) is bool and type(grouped) is bool, "invalid_flag", "target_kind")
    fields = ("mae", "rmse") if numeric else ("accuracy", "error")
    _require(all(f in metrics for f in (*fields, "support")), "missing_metric_leaf", "metrics")
    records = metrics.get("record_support") if grouped else metrics["support"]
    leaf = describe_leaf(
        {f: metrics[f] for f in fields}, identity=identity,
        unit="group" if grouped else "record", count=metrics["support"], record_count=records,
        query_ids=query_ids, query_scope=query_scope, source_ref=source_ref,
        weighting="equal_group_then_record_within_group" if grouped else "equal_record",
    )
    leaf["record_correct_metadata"] = metrics.get("correct_records" if grouped else "correct")
    leaf["metric_formulas"] = {
        "mae": (
            "group_mean_of_within_group_mean_absolute_error" if grouped else "mean_absolute_error"
        ),
        "rmse": (
            "sqrt_group_mean_of_within_group_mean_squared_error"
            if grouped else "root_mean_squared_error"
        ),
    } if numeric else {
        "accuracy": "group_mean_of_within_group_record_accuracy" if grouped else "record_accuracy",
        "error": "one_minus_accuracy",
    }
    return leaf


def _leaves(values: list[dict], metric: str | None = None) -> list[dict]:
    _require(type(values) is list and bool(values), "empty_leaves", "leaves")
    copied, keys = _copy(values), set()
    for leaf in copied:
        _require(type(leaf) is dict and leaf.get("schema_version") == VERSION
                 and leaf.get("kind") == "leaf",
                 "unsupported_version", "leaf")
        identity = _identity(leaf["identity"])
        _source(leaf["source_ref"])
        validate_support(leaf["support"])
        expected_key = _hash([identity, sorted(leaf["metrics"]), leaf["source_ref"]])
        _require(leaf["leaf_key"] == expected_key, "identity_mismatch", "leaf_key")
        _require(expected_key not in keys, "duplicate_leaf_key", "leaf_key")
        keys.add(expected_key)
        if metric is not None:
            _require(metric in leaf["metrics"], "missing_metric_leaf", "metric")
    scope_fields = ("family", "method", "role", "target", "condition")

    def scope(leaf):
        return [leaf["identity"][f] for f in scope_fields] + [
            leaf["support"]["unit"], leaf["weighting"], sorted(leaf["metrics"]),
        ]

    _require(all(scope(leaf) == scope(copied[0]) for leaf in copied),
             "incompatible_leaf_scope", "leaves")
    return sorted(copied, key=lambda leaf: leaf["leaf_key"])


def _combined_support(leaves: list[dict]) -> dict:
    def total(field):
        values = [leaf["support"][field] for leaf in leaves]
        return None if None in values else sum(values)

    tokens = [leaf["query_identity_tokens"] for leaf in leaves]
    releases = [leaf["identity"]["release"] for leaf in leaves]
    populations = [leaf["identity"]["population"] for leaf in leaves]
    support = {
        "unit": leaves[0]["support"]["unit"], "count": total("count"),
        "record_count": total("record_count"),
        "unique_queries": None if None in tokens else len(set().union(*map(set, tokens))),
        "extended_scores": total("extended_scores"),
        "releases": None if None in releases else len(set(zip(populations, releases, strict=True))),
        "declared_populations": None if None in populations else len(set(populations)),
        "independence_evidence_ref": None,
        "unavailable_reason": "incomplete_source_identity_or_support" if any(
            leaf["support"]["unavailable_reason"] is not None for leaf in leaves
        ) else None,
    }
    return validate_support(support)


def describe_aggregation(
    leaves: list[dict], *, metric: str, observed_value: float | None,
    policy: str, summary_source_ref: dict | None,
) -> dict:
    """Describe keyed weights, retaining the supplied original summary value.

    No mean, RMSE, AUC or confidence interval is recalculated here. A null input
    metric is not dropped; its coverage is retained beside the original result.
    """
    leaves = _leaves(leaves, metric)
    _require(type(policy) is str and policy in POLICIES, "unsupported_policy", "policy")
    _require(observed_value is None or (type(observed_value) in {int, float}
             and math.isfinite(observed_value)), "invalid_metric_value", "observed_value")
    source = _source(summary_source_ref)
    weights = []
    if policy == "equal_release_within_population_then_equal_population":
        _require(all(leaf["identity"]["population"] is not None
                     and leaf["identity"]["release"] is not None for leaf in leaves),
                 "identity_not_recorded", "population_release")
        by_population = Counter(leaf["identity"]["population"] for leaf in leaves)
        identities = [(leaf["identity"]["population"], leaf["identity"]["release"])
                      for leaf in leaves]
        _require(len(set(identities)) == len(leaves), "duplicate_release", "leaves")
        for leaf in leaves:
            weights.append({"leaf_key": leaf["leaf_key"], "numerator": 1,
                            "denominator": len(by_population)
                            * by_population[leaf["identity"]["population"]]})
    else:
        folds = [leaf["identity"]["fold"] for leaf in leaves]
        _require(None not in folds and len(set(folds)) == len(leaves),
                 "duplicate_or_missing_fold", "leaves")
        if policy == "equal_group_within_fold_then_equal_fold":
            _require(leaves[0]["support"]["unit"] == "group",
                     "unit_count_mismatch", "policy")
        weights = [{"leaf_key": leaf["leaf_key"], "numerator": 1,
                    "denominator": len(leaves)} for leaf in leaves]
    return {
        "schema_version": VERSION, "kind": "aggregation",
        "metric_id": f"{VERSION}:{policy}:{leaves[0]['support']['unit']}:{metric}",
        "metric": metric, "value": observed_value, "policy": policy,
        "value_origin": "caller_supplied_existing_summary_not_recomputed",
        "summary_source_ref": source,
        "source_unavailable_reason": "summary_reference_not_recorded" if source is None else None,
        "support": _combined_support(leaves), "weights": weights,
        "leaf_values": [{"leaf_key": leaf["leaf_key"], "value": leaf["metrics"][metric],
                         "identity": leaf["identity"], "source_ref": leaf["source_ref"]}
                        for leaf in leaves],
        "coverage": {"requested": len(leaves), "non_null": sum(
            leaf["metrics"][metric] is not None for leaf in leaves)},
        "independence_established": False,
    }


def requested_pooled_rate(
    leaves: list[dict], *, metric: str, requested: bool = False,
) -> dict | None:
    """Compute a separate pooled ratio only from explicitly supplied integer counts."""
    _require(type(requested) is bool, "invalid_flag", "requested")
    if not requested:
        return None
    leaves = _leaves(leaves, metric)
    _require(all(type(leaf["numerator"]) is int and leaf["support"]["count"] is not None
                 for leaf in leaves), "numerator_not_available", "leaves")
    numerator = sum(leaf["numerator"] for leaf in leaves)
    denominator = sum(leaf["support"]["count"] for leaf in leaves)
    _require(all(0 <= leaf["numerator"] <= leaf["support"]["count"] for leaf in leaves),
             "invalid_numerator", "numerator")
    return {
        "schema_version": VERSION, "kind": "explicit_pooled_rate",
        "metric_id": f"{VERSION}:explicit_pool:{leaves[0]['support']['unit']}:{metric}",
        "metric": metric, "value": numerator / denominator if denominator else None,
        "numerator": numerator, "denominator": denominator,
        "unavailable_reason": "zero_support" if denominator == 0 else None,
        "support": _combined_support(leaves),
        "leaf_keys": [leaf["leaf_key"] for leaf in leaves],
        "independence_established": False,
    }


def describe_calibration_pool(leaves: list[dict]) -> dict:
    """Describe existing extended-score mixing; never fit or change a threshold."""
    leaves = _leaves(leaves)
    _require(leaves[0]["identity"]["role"] == "nonmember", "unsupported_role", "role")
    sizes = [leaf["support"]["extended_scores"] for leaf in leaves]
    _require(None not in sizes, "score_count_not_available", "extended_scores")
    total = sum(sizes)
    populations = [leaf["identity"]["population"] for leaf in leaves]
    population_rows = None
    if None not in populations:
        population_rows = []
        for population in sorted(set(populations)):
            subset = [leaf for leaf in leaves if leaf["identity"]["population"] == population]
            releases = [leaf["identity"]["release"] for leaf in subset]
            scores = sum(leaf["support"]["extended_scores"] for leaf in subset)
            population_rows.append({
                "population": population, "extended_scores": scores,
                "release_count": None if None in releases else len(set(releases)),
                "mixture_weight": scores / total if total else None,
            })
    return {
        "schema_version": VERSION, "kind": "calibration_pool",
        "weighting": "existing_extended_score_equal_weight",
        "support": _combined_support(leaves), "population_mixture": population_rows,
        "leaf_weights": [{"leaf_key": leaf["leaf_key"], "extended_scores": size,
                          "mixture_weight": size / total if total else None}
                         for leaf, size in zip(leaves, sizes, strict=True)],
        "threshold_recomputed": False, "population_reweighting_applied": False,
        "independence_established": False,
    }
