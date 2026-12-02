"""Explicit, read-only paired metric contrasts (Zoo-original reporting contract).

No fitting, truth access, aggregation, input authorization or causal certification
occurs here. Consumers must authenticate their supplied definitions and lineage.
"""

from __future__ import annotations

import copy
import json
import math
import re

from .metric_definitions import MetricDefinition, require_same_definition

VERSION = "shadow-zoo-metric-contrasts-v1"
KEY_FIELDS = ("episode", "release", "query", "target", "role")


class MetricContrastError(ValueError):
    """A reason and field, without values or private identifiers."""

    def __init__(self, reason: str, field: str):
        self.reason, self.field = reason, field
        super().__init__(f"{reason}: {field}")


def _text(value: object, field: str) -> str:
    if type(value) is not str or not value.strip():
        raise MetricContrastError("invalid_context", field)
    return value


def _json(value: object, field: str) -> object:
    def check(item: object, ancestors: set[int]) -> None:
        if item is None or type(item) in (str, bool, int):
            return
        if type(item) is float and math.isfinite(item):
            return
        if type(item) not in (list, dict) or id(item) in ancestors:
            raise MetricContrastError("invalid_context", field)
        ancestors = ancestors | {id(item)}
        if type(item) is dict and any(type(k) is not str for k in item):
            raise MetricContrastError("invalid_context", field)
        for child in item.values() if type(item) is dict else item:
            check(child, ancestors)

    check(value, set())
    return json.loads(json.dumps(value, sort_keys=True, allow_nan=False))


def _hash(value: object, field: str) -> str:
    if type(value) is not str or re.fullmatch(r"[0-9a-f]{64}", value) is None:
        raise MetricContrastError("invalid_context", field)
    return value


def _number(value: object, field: str) -> int | float:
    if type(value) not in (int, float):
        raise MetricContrastError("invalid_value", field)
    try:
        result = float(value)
    except (OverflowError, ValueError) as error:
        raise MetricContrastError("invalid_value", field) from error
    if not math.isfinite(result):
        raise MetricContrastError("invalid_value", field)
    if type(value) is int:
        if int(result) != value:
            raise MetricContrastError("unrepresentable_integer", field)
        return value
    return result


def _key(value: object) -> tuple[str, ...]:
    if type(value) is not dict or set(value) != set(KEY_FIELDS):
        raise MetricContrastError("invalid_identity", "identity")
    return tuple(_text(value[f], f) for f in KEY_FIELDS)


def _source(value: object) -> dict:
    if type(value) is not dict or set(value) != {
        "method_id",
        "revision",
        "artifact_sha256",
        "information_budget",
    }:
        raise MetricContrastError("invalid_context", "source")
    _text(value["method_id"], "method_id")
    _text(value["revision"], "source_revision")
    _hash(value["artifact_sha256"], "source_artifact_sha256")
    if type(value["information_budget"]) is not dict or not value["information_budget"]:
        raise MetricContrastError("missing_context", "information_budget")
    return _json(value, "source")


def _observations(values: list[dict]) -> dict:
    if type(values) is not list:
        raise MetricContrastError("invalid_observation", "observations")
    indexed: dict = {}
    for row in values:
        fields = {
            "identity",
            "definition",
            "value",
            "state",
            "reason",
            "value_unit",
            "source",
        }
        if type(row) is not dict or set(row) not in (fields, fields | {"inclusion"}):
            raise MetricContrastError("invalid_observation", "fields")
        key = _key(row["identity"])
        definition = MetricDefinition(row["definition"]).as_dict()
        if definition["target"] != key[3] or definition["role"] != key[4]:
            raise MetricContrastError("definition_mismatch", "identity_target_or_role")
        _text(row["value_unit"], "value_unit")
        if row["state"] == "computed":
            _number(row["value"], "value")
            if row["reason"] is not None:
                raise MetricContrastError("invalid_state", "reason")
        elif row["state"] == "unavailable":
            if row["value"] is not None:
                raise MetricContrastError("invalid_state", "value")
            _text(row["reason"], "reason")
        else:
            raise MetricContrastError("invalid_state", "state")
        clean = _json(row, "observation")
        clean["definition"] = definition
        clean["source"] = _source(row["source"])
        indexed.setdefault(key, []).append(clean)
    return {
        key: sorted(rows, key=lambda row: json.dumps(row, sort_keys=True))
        for key, rows in indexed.items()
    }


def _inclusion(method: dict, baseline: dict) -> dict:
    definition = method["definition"]
    if (
        definition["unit"] != "record"
        or definition["claim_scope"] != "attribute_prediction"
        or definition["weighting"] != "equal_record"
        or definition["prediction_kind"] != "point"
    ):
        raise MetricContrastError("invalid_inclusion_pair", "definition_scope")
    if definition["game"].get("membership_game") != "fixed_size_replace_one":
        raise MetricContrastError("invalid_inclusion_pair", "definition_game")
    fields = {
        "pair_id",
        "person_id",
        "game",
        "unchanged_training_sha256",
        "rng_coupling_sha256",
        "custody_sha256",
        "arm",
    }
    a, b = method.get("inclusion"), baseline.get("inclusion")
    if any(type(x) is not dict or set(x) != fields for x in (a, b)):
        raise MetricContrastError("missing_inclusion_evidence", "inclusion")
    if a["arm"] != "included" or b["arm"] != "excluded":
        raise MetricContrastError("invalid_inclusion_pair", "arm")
    if a["game"] != "fixed_size_replace_one" or b["game"] != a["game"]:
        raise MetricContrastError("invalid_inclusion_pair", "game")
    for field in ("pair_id", "person_id"):
        _text(a[field], field)
    for field in ("unchanged_training_sha256", "rng_coupling_sha256", "custody_sha256"):
        _hash(a[field], field)
    for field in sorted(fields - {"arm"}):
        if a[field] != b[field]:
            raise MetricContrastError("invalid_inclusion_pair", field)
    return {"declared_pair": copy.deepcopy(a), "lineage_authenticated": False}


def paired_contrasts(
    method_observations: list[dict],
    baseline_observations: list[dict],
    *,
    objective_perspective: str,
    direction: int,
    objective_registration: dict,
    contrast_kind: str = "method_baseline",
    delta_intervals: list[dict] | None = None,
) -> dict:
    """Join by five explicit keys; preserve every missing or ambiguous key.

    direction is the *registered metric-level objective*, not an inference from
    FPR, a method name or observed success. Supplied intervals are intervals of
    the paired native delta, never a subtraction of marginal endpoint bounds.
    No overall attack, privacy or inclusion-effect claim is generated.
    """
    if objective_perspective not in ("attacker", "data_user", "defender"):
        raise MetricContrastError("invalid_objective", "objective_perspective")
    if type(direction) is not int or direction not in (-1, 1):
        raise MetricContrastError("invalid_objective", "direction")
    if contrast_kind not in ("method_baseline", "individual_inclusion"):
        raise MetricContrastError("invalid_context", "contrast_kind")
    fields = {"analysis_id", "plan_sha256", "direction_reason", "registration_stage"}
    if (
        type(objective_registration) is not dict
        or set(objective_registration) != fields
    ):
        raise MetricContrastError("invalid_objective", "objective_registration")
    registration = _json(objective_registration, "objective_registration")
    for field in ("analysis_id", "direction_reason"):
        _text(registration[field], field)
    _hash(registration["plan_sha256"], "objective_plan_sha256")
    if registration["registration_stage"] != "pre_confirmation":
        raise MetricContrastError("invalid_objective", "registration_stage")
    methods, baselines = (
        _observations(method_observations),
        _observations(baseline_observations),
    )
    intervals = {}
    if delta_intervals is not None:
        if type(delta_intervals) is not list:
            raise MetricContrastError("invalid_interval", "delta_intervals")
        for interval in delta_intervals:
            if type(interval) is not dict or set(interval) != {
                "identity",
                "bounds",
                "scope",
            }:
                raise MetricContrastError("invalid_interval", "fields")
            key = _key(interval["identity"])
            if (
                key in intervals
                or len(methods.get(key, [])) != 1
                or len(baselines.get(key, [])) != 1
            ):
                raise MetricContrastError("invalid_interval", "pair_coverage")
            bounds = interval["bounds"]
            if type(bounds) is not list or len(bounds) != 2:
                raise MetricContrastError("invalid_interval", "bounds")
            low, high = (_number(x, "bounds") for x in bounds)
            if (
                low > high
                or type(interval["scope"]) is not dict
                or not interval["scope"]
            ):
                raise MetricContrastError("invalid_interval", "scope_or_order")
            if interval["scope"].get("estimand") != "paired_delta":
                raise MetricContrastError("invalid_interval", "estimand")
            _hash(interval["scope"].get("artifact_sha256"), "interval_artifact_sha256")
            intervals[key] = {
                "bounds": [low, high],
                "scope": _json(interval["scope"], "scope"),
            }
    rows, counts = (
        [],
        {
            "paired_keys": 0,
            "computed_pairs": 0,
            "missing_method": 0,
            "missing_baseline": 0,
            "duplicate_pair": 0,
            "unavailable_value": 0,
        },
    )
    for key in sorted(methods.keys() | baselines.keys()):
        a, b = methods.get(key, []), baselines.get(key, [])
        out = {
            "identity": dict(zip(KEY_FIELDS, key, strict=True)),
            "method_observations": a,
            "baseline_observations": b,
            "delta_native": None,
            "gain": None,
            "relative_delta": None,
            "relative_gain": None,
            "relative_reason": None,
            "delta_interval": None,
            "gain_interval": None,
        }
        if len(a) > 1 or len(b) > 1:
            state = "duplicate_pair"
        elif not a or not b:
            other = baselines if not b else methods
            if any(k[:3] == key[:3] and k[3:] != key[3:] for k in other):
                raise MetricContrastError("identity_mismatch", "target_or_role")
            state = "missing_method" if not a else "missing_baseline"
        else:
            counts["paired_keys"] += 1
            av, bv = a[0], b[0]
            require_same_definition(av["definition"], bv["definition"])
            if av["value_unit"] != bv["value_unit"]:
                raise MetricContrastError("unit_mismatch", "value_unit")
            out["definition"] = av["definition"]
            out["value_unit"] = av["value_unit"]
            if contrast_kind == "individual_inclusion":
                out["inclusion"] = _inclusion(av, bv)
            elif "inclusion" in av or "inclusion" in bv:
                raise MetricContrastError("invalid_context", "contrast_kind")
            if av["state"] != "computed" or bv["state"] != "computed":
                state = "unavailable_value"
                if key in intervals:
                    raise MetricContrastError("invalid_interval", "unavailable_value")
            else:
                state = "computed_pairs"
                delta = _number(
                    _number(av["value"], "value") - _number(bv["value"], "value"),
                    "delta_native",
                )
                out.update(delta_native=delta, gain=direction * delta)
                denominator = _number(bv["value"], "baseline_value")
                if denominator == 0:
                    out["relative_reason"] = "undefined_zero_baseline"
                else:
                    out["relative_delta"] = _number(
                        delta / denominator, "relative_delta"
                    )
                    out["relative_gain"] = direction * out["relative_delta"]
                if key in intervals:
                    interval = intervals[key]
                    low, high = interval["bounds"]
                    out["delta_interval"] = interval
                    out["gain_interval"] = {
                        **interval,
                        "bounds": [low, high] if direction == 1 else [-high, -low],
                    }
        counts[state] += 1
        out["state"] = "computed" if state == "computed_pairs" else state
        out["reason_code"] = None if state == "computed_pairs" else state
        rows.append(out)
    return {
        "schema_version": VERSION,
        "key_fields": list(KEY_FIELDS),
        "contrast_kind": contrast_kind,
        "objective_perspective": objective_perspective,
        "direction": direction,
        "objective_registration": registration,
        "context_authenticated": False,
        "pairing_complete": bool(rows)
        and not any(
            counts[x] for x in ("missing_method", "missing_baseline", "duplicate_pair")
        ),
        "coverage": {
            "method_observations": len(method_observations),
            "baseline_observations": len(baseline_observations),
            "union_keys": len(rows),
            **counts,
        },
        "contrasts": rows,
        "overall_attack_improved": None,
        "formal_privacy_guarantee": None,
        "inclusion_effect_established": False,
        "aggregation_performed": False,
    }
