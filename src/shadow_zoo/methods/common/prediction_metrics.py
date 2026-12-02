"""Canonical schema-general prediction reader and explicit numerical policies.

Utility policies originate in the S01-W01 Zoo specification. Raw AIA loss uses
its existing separate no-clipping policy. No permission or timing authentication
is inferred from caller-supplied descriptors or hashes.
"""

from __future__ import annotations

import json
import math
from typing import Any

import numpy as np

from .attribute_prediction import (
    NORMALIZATION_ATOL,
    _digest,
    _name,
    _probabilities,
    canonical_prediction_bytes,
    prediction_digest,
    typed_class_key,
    validate_query_ids,
)

DESCRIPTOR_VERSION = "prediction-metric-descriptor-v1"
LOGLOSS_EPSILON = 1e-15
ARM_ROLES = {"B": ["B"], "S": ["S_train"], "B+S": ["B", "S_train"],
             "real-train": ["real_train"]}
GAME_ARM_ROLES = {"utility": ARM_ROLES,
                  "aia": {"reference_B": ["B"], "reference_C": ["C"]}}
POINT_IDS = ("utility.protocol.point.mae.v1", "utility.protocol.point.rmse.v1")
CLASS_IDS = (
    "utility.protocol.class.error.v1", "utility.protocol.class.accuracy.v1",
    "utility.protocol.class.binary_brier.v1", "utility.protocol.class.multiclass_brier.v1",
    "utility.protocol.class.clipped_logloss_eps_1e-15.v1",
)
STATISTIC_IDS = (
    "utility.protocol.distribution.frequency_l1.v1",
    "utility.protocol.distribution.quantile_abs_gap.v1",
    "utility.protocol.dependence.covariance_abs_gap.v1",
    "utility.protocol.dependence.interaction_abs_gap.v1",
)
METRIC_DEFINITIONS = {
    **{identifier: {"semantic_id": identifier, "direction": "minimize",
                    "unit_rule": "target_unit"} for identifier in POINT_IDS},
    **{identifier: {"semantic_id": identifier,
                    "direction": "maximize" if identifier == CLASS_IDS[1] else "minimize",
                    "unit_rule": "nat" if identifier == CLASS_IDS[4] else "dimensionless"}
       for identifier in CLASS_IDS},
    **{identifier: {"semantic_id": identifier, "direction": "minimize",
                    "unit_rule": "dimensionless" if identifier == STATISTIC_IDS[0]
                    else "target_unit" if identifier == STATISTIC_IDS[1]
                    else "x_unit*y_unit" if identifier == STATISTIC_IDS[2]
                    else "declared_h_unit"} for identifier in STATISTIC_IDS},
}
DESCRIPTOR_FIELDS = {
    "schema_version", "game_id", "task_id", "target", "known_columns", "arm", "fit_roles",
    "query_ids", "query_order_hash", "unit", "output_kind", "class_axis", "positive_class",
    "observed_fit_classes", "universe_source", "decision_rule", "probability_atol",
    "clip_policy", "model_sha256",
}


def _typed_keys(values: list) -> list[bytes]:
    if type(values) is not list or not values:
        raise ValueError("nonempty ordered typed class universe required")
    keys = [typed_class_key(value) for value in values]
    if len(set(keys)) != len(keys):
        raise ValueError("duplicate typed class")
    return keys


def validate_universe_source(value: dict, *, fit_roles: list[str]) -> None:
    """Check declared provenance shape, never establish external authorization."""
    if type(value) is not dict:
        raise ValueError("explicit universe source/role/hash required")
    if value.get("kind") == "public_schema":
        if set(value) != {"kind", "role", "source_sha256"} or (
            value["role"] != "public_schema_metadata"
        ):
            raise ValueError("public universe role differs")
        _digest(value["source_sha256"])
    elif value.get("kind") == "permitted_fit":
        if set(value) != {"kind", "role", "source_sha256", "input_refs"} or (
            value["role"] != "permitted_fit_inputs"
        ):
            raise ValueError("explicit permitted fit input references required")
        refs = value["input_refs"]
        if type(refs) is not list or not refs:
            raise ValueError("nonempty ordered universe input references required")
        for ref in refs:
            if type(ref) is not dict or set(ref) != {"role", "source_sha256"} or (
                ref["role"] not in fit_roles
            ):
                raise ValueError("universe cannot originate from evaluation truth")
            _digest(ref["source_sha256"])
        if value["source_sha256"] != prediction_digest(refs):
            raise ValueError("universe input-reference manifest hash differs")
    else:
        raise ValueError("unknown universe source")


def read_prediction_descriptor(value: dict, *, expected: dict) -> dict:
    """Read one detached descriptor against an independently held exact binding.

    The expected value must come from the caller's registered task/model/query
    contract. Passing the received descriptor as its own expectation authenticates
    nothing. AIA and utility may use this reader with distinct game/task IDs.
    """
    if type(value) is not dict or set(value) != DESCRIPTOR_FIELDS:
        raise ValueError("descriptor fields differ")
    if canonical_prediction_bytes(value) != canonical_prediction_bytes(expected):
        raise ValueError("prediction descriptor differs from expected binding")
    if value["schema_version"] != DESCRIPTOR_VERSION:
        raise ValueError("descriptor version differs")
    for field in ("game_id", "task_id", "target", "unit"):
        _name(value[field])
    if value["game_id"] not in {"utility", "aia"}:
        raise ValueError("explicit utility or AIA game required")
    validate_query_ids(value["known_columns"])
    if value["target"] in value["known_columns"]:
        raise ValueError("target overlaps known columns")
    permitted = GAME_ARM_ROLES[value["game_id"]]
    if value["arm"] not in permitted or value["fit_roles"] != permitted[value["arm"]]:
        raise ValueError("game/arm/fit roles differ")
    validate_query_ids(value["query_ids"])
    if value["query_order_hash"] != prediction_digest(value["query_ids"]):
        raise ValueError("query order hash differs")
    _digest(value["model_sha256"])
    if type(value["probability_atol"]) is not float or (
        value["probability_atol"] != NORMALIZATION_ATOL
    ) or value["clip_policy"] != "loss_only_eps_1e-15_raw_predictions_unchanged":
        raise ValueError("probability policy differs")
    kind = value["output_kind"]
    if kind == "point":
        if any(value[field] is not None for field in (
            "class_axis", "positive_class", "observed_fit_classes", "universe_source"
        )) or value["decision_rule"] != "none":
            raise ValueError("point descriptor cannot have classification metadata")
    elif kind in {"hard_label", "class_probability"}:
        keys = _typed_keys(value["class_axis"])
        observed = _typed_keys(value["observed_fit_classes"])
        if any(key not in keys for key in observed) or observed != [
            key for key in keys if key in observed
        ]:
            raise ValueError("observed fit classes must follow declared universe order")
        if value["positive_class"] is not None and typed_class_key(
            value["positive_class"]
        ) not in keys:
            raise ValueError("positive class outside universe")
        validate_universe_source(value["universe_source"], fit_roles=value["fit_roles"])
        if value["decision_rule"] != "argmax_first_in_U":
            raise ValueError("explicit first-in-U decision rule required")
    else:
        raise ValueError("unknown output kind")
    return json.loads(canonical_prediction_bytes(value))


def negative_log_probability(probability: float, *, policy: str) -> float:
    """One natural-log body; raw AIA and clipped utility are explicit policies."""
    if type(probability) not in (int, float) or not math.isfinite(probability) or not (
        0 <= probability <= 1
    ):
        raise ValueError("finite probability in [0,1] required")
    if policy == "utility_eps_1e-15":
        probability = min(max(probability, LOGLOSS_EPSILON), 1 - LOGLOSS_EPSILON)
    elif policy != "aia_raw_log_loss_v1":
        raise ValueError("unknown log-loss policy")
    if probability == 0:
        return math.inf  # Caller represents infinity as a tagged result, never JSON Infinity.
    return -math.log(probability)


def _numeric_array(value: Any, *, ndim: int) -> np.ndarray:
    if any(isinstance(item, (bool, np.bool_)) for item in np.asarray(value, dtype=object).flat):
        raise ValueError("numeric nonboolean array required")
    raw = np.asarray(value)
    if raw.dtype.kind not in "iuf" or raw.dtype.kind == "b":
        raise ValueError("numeric nonboolean array required")
    result = np.asarray(value, dtype=np.float64)
    if result.ndim != ndim:
        raise ValueError("array shape differs")
    if not np.isfinite(result).all():
        raise ValueError("finite array required")
    return result


def _metric(metric_id: str, value: float | None, *, descriptor: dict, status: str,
            reason: str | None, counts: dict, unit: str = "dimensionless") -> dict:
    scored = counts["total_support"] if status == "finite" else 0
    result = {
        "metric_id": metric_id, "task_id": descriptor["task_id"],
        "game_id": descriptor["game_id"], "query_order_hash": descriptor["query_order_hash"],
        "target": descriptor["target"], "output_kind": descriptor["output_kind"],
        "class_axis": descriptor["class_axis"], "positive_class": descriptor["positive_class"],
        "decision_rule": descriptor["decision_rule"],
        "probability_atol": descriptor["probability_atol"],
        "clip_policy": descriptor["clip_policy"],
        "descriptor_sha256": prediction_digest(descriptor),
        "unit": unit, "loss_direction": METRIC_DEFINITIONS[metric_id]["direction"],
        "status": status, "reason": reason, "value": value, "scored_support": scored, **counts,
    }
    if value is not None and not math.isfinite(value):
        result.update(value=None, status="numeric_overflow", reason="nonfinite metric arithmetic",
                      scored_support=0)
    return result


def classification_metrics(prediction: Any, truth: list, *, descriptor: dict,
                           expected: dict) -> list[dict]:
    """Whole-batch typed fixed-universe policy; no backend scoring or normalization."""
    binding_error = None
    try:
        read_prediction_descriptor(descriptor, expected=expected)
    except (TypeError, ValueError, OverflowError) as error:
        # The independently held binding supplies row/axis semantics after rejection.
        binding_error = str(error)
    contract = read_prediction_descriptor(expected, expected=expected)
    if contract["output_kind"] not in {"hard_label", "class_probability"}:
        raise ValueError("classification descriptor required")
    n = len(contract["query_ids"])
    if type(truth) is not list or len(truth) != n:
        raise ValueError("truth must align exactly with declared query IDs")
    keys = _typed_keys(contract["class_axis"])
    fit_keys = _typed_keys(contract["observed_fit_classes"])
    truth_keys = []
    for value in truth:
        try:
            truth_keys.append(typed_class_key(value))
        except ValueError:
            truth_keys.append(None)
    in_u = sum(key in keys for key in truth_keys)
    counts = {"total_support": n, "in_universe_support": in_u,
              "unknown_truth_support": n - in_u,
              "fit_unseen_in_universe_support": sum(
                  key in keys and key not in fit_keys for key in truth_keys
              )}
    invalid = binding_error
    probabilities = None
    hard_keys = []
    if invalid is None:
        try:
            if contract["output_kind"] == "class_probability":
                probabilities = _numeric_array(prediction, ndim=2)
                if probabilities.shape != (n, len(keys)):
                    raise ValueError("probability shape differs from N by class axis")
                for row in probabilities.tolist():
                    _probabilities(row, len(keys))
                hard_keys = [keys[int(i)] for i in np.argmax(probabilities, axis=1)] if n else []
            else:
                if type(prediction) is not list or len(prediction) != n:
                    raise ValueError("hard label shape differs")
                hard_keys = [typed_class_key(value) for value in prediction]
                if any(key not in keys for key in hard_keys):
                    raise ValueError("hard label outside declared universe")
        except (TypeError, ValueError, OverflowError) as error:
            invalid = str(error)
    values: list[float | None] = [None] * len(CLASS_IDS)
    status, reason = "finite", None
    if not n:
        status, reason = "empty_support", "empty evaluation batch"
    elif counts["unknown_truth_support"]:
        status, reason = "truth_outside_declared_universe", "whole batch contains unknown truth"
    elif invalid is not None:
        status, reason = "invalid_prediction", invalid
    else:
        accuracy = math.fsum(a == b for a, b in zip(hard_keys, truth_keys, strict=True)) / n
        values[0:2] = [1 - accuracy, accuracy]
        if probabilities is not None and len(keys) > 1:
            indices = [keys.index(key) for key in truth_keys]
            one_hot = np.eye(len(keys), dtype=np.float64)[indices]
            values[3] = float(np.mean(np.sum(np.square(probabilities - one_hot), axis=1)))
            values[4] = math.fsum(negative_log_probability(
                float(probabilities[i, index]), policy="utility_eps_1e-15"
            ) for i, index in enumerate(indices)) / n
            if len(keys) == 2 and contract["positive_class"] is not None:
                positive = keys.index(typed_class_key(contract["positive_class"]))
                values[2] = float(np.mean(np.square(
                    probabilities[:, positive] - one_hot[:, positive]
                )))
    output = []
    for index, (metric_id, value) in enumerate(zip(CLASS_IDS, values, strict=True)):
        metric_status, metric_reason = status, reason
        if status == "finite" and index >= 2:
            if probabilities is None:
                metric_status = "probability_required"
                metric_reason = "hard labels do not define probabilities"
            elif len(keys) == 1:
                metric_status = "degenerate_class_universe"
                metric_reason = "probability loss needs multiple classes"
            elif index == 2 and (len(keys) != 2 or contract["positive_class"] is None):
                metric_status = "binary_positive_class_required"
                metric_reason = "binary U and declared positive class required"
        output.append(_metric(metric_id, value, descriptor=contract, status=metric_status,
                              reason=metric_reason, counts=counts,
                              unit="nat" if index == 4 else "dimensionless"))
    return output


def point_metrics(prediction: Any, truth: Any, *, descriptor: dict, expected: dict) -> list[dict]:
    contract = read_prediction_descriptor(expected, expected=expected)
    if contract["output_kind"] != "point":
        raise ValueError("point descriptor required")
    actual = _numeric_array(truth, ndim=1)
    n = len(contract["query_ids"])
    if len(actual) != n:
        raise ValueError("truth shape differs")
    counts = {"total_support": n, "in_universe_support": n, "unknown_truth_support": 0,
              "fit_unseen_in_universe_support": 0}
    status, reason, values = "finite", None, [None, None]
    try:
        read_prediction_descriptor(descriptor, expected=expected)
        predicted = _numeric_array(prediction, ndim=1)
        if len(predicted) != n:
            raise ValueError("point prediction shape differs")
        if n:
            with np.errstate(over="ignore", invalid="ignore"):
                errors = predicted - actual
                values = [float(np.mean(np.abs(errors))), float(np.sqrt(np.mean(errors ** 2)))]
    except (TypeError, ValueError, OverflowError) as error:
        status, reason = "invalid_prediction", str(error)
    if not n:
        status, reason = "empty_support", "empty evaluation batch"
    return [_metric(metric_id, value, descriptor=contract, status=status, reason=reason,
                    counts=counts, unit=contract["unit"])
            for metric_id, value in zip(POINT_IDS, values, strict=True)]


def statistic_metric(kind: str, sample: Any, truth: Any, *, task_id: str, unit: str,
                     universe: list | None = None, q: float | None = None,
                     interaction: str | None = None) -> dict:
    """Declared fixed-statistic comparisons; every S/T row remains accounted for."""
    if kind not in {
        "frequency_l1", "quantile_abs_gap", "covariance_abs_gap", "interaction_abs_gap"
    }:
        raise ValueError("unknown statistic")
    _name(task_id)
    _name(unit)
    sample_support, truth_support = len(sample), len(truth)
    status, reason, value = "finite", None, None
    # Validate settings even for empty data, so missing settings never become acceptance.
    if kind == "frequency_l1":
        keys = _typed_keys(universe)
    elif kind == "quantile_abs_gap":
        if type(q) not in (int, float) or not math.isfinite(q) or not 0 < q <= 1:
            raise ValueError("left-inverse quantile needs 0 < q <= 1")
    elif kind == "interaction_abs_gap" and interaction != "x*y":
        raise ValueError("only explicitly declared h(x,y)=x*y is implemented")
    try:
        if kind == "frequency_l1":
            s_keys = [typed_class_key(x) for x in sample]
            t_keys = [typed_class_key(x) for x in truth]
            if any(key not in keys for key in s_keys + t_keys):
                raise ValueError("value outside declared frequency universe; no rows dropped")
            if sample_support and truth_support:
                value = math.fsum(abs(s_keys.count(key) / sample_support -
                                      t_keys.count(key) / truth_support) for key in keys)
        else:
            ndim = 1 if kind == "quantile_abs_gap" else 2
            s, t = _numeric_array(sample, ndim=ndim), _numeric_array(truth, ndim=ndim)
            if ndim == 2 and (s.shape[1:] != (2,) or t.shape[1:] != (2,)):
                raise ValueError("declared x,y pair shape required")
            if sample_support and truth_support:
                with np.errstate(over="ignore", invalid="ignore"):
                    if kind == "quantile_abs_gap":
                        numerator, denominator = q.as_integer_ratio()
                        s_rank = (numerator * len(s) + denominator - 1) // denominator
                        t_rank = (numerator * len(t) + denominator - 1) // denominator
                        value = abs(float(np.sort(s)[s_rank - 1]) -
                                    float(np.sort(t)[t_rank - 1]))
                    elif kind == "covariance_abs_gap":
                        s_centered, t_centered = s - np.mean(s, axis=0), t - np.mean(t, axis=0)
                        value = abs(float(np.mean(s_centered[:, 0] * s_centered[:, 1])) -
                                    float(np.mean(t_centered[:, 0] * t_centered[:, 1])))
                    else:
                        value = abs(float(np.mean(s[:, 0] * s[:, 1])) -
                                    float(np.mean(t[:, 0] * t[:, 1])))
    except (TypeError, ValueError, OverflowError) as error:
        status, reason = "invalid_input", str(error)
    if not sample_support or not truth_support:
        status, reason, value = "empty_support", "empty sample or truth; no row removal", None
    if value is not None and not math.isfinite(value):
        status, reason, value = "numeric_overflow", "nonfinite statistic arithmetic", None
    prefix = "distribution" if kind in {"frequency_l1", "quantile_abs_gap"} else "dependence"
    metric_id = f"utility.protocol.{prefix}.{kind}.v1"
    return {"metric_id": metric_id, "task_id": task_id,
            "unit": "dimensionless" if kind == "frequency_l1" else unit,
            "loss_direction": METRIC_DEFINITIONS[metric_id]["direction"],
            "status": status, "reason": reason, "value": value,
            "sample_support": sample_support, "truth_support": truth_support,
            "scored_sample_support": sample_support if status == "finite" else 0,
            "scored_truth_support": truth_support if status == "finite" else 0,
            "q": q, "interaction": interaction, "ddof": 0 if kind == "covariance_abs_gap" else None}
