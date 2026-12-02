"""Opt-in canonical report representation; no execution, I/O or claim inference.

Zoo-original contract: Z10-W01 and integration_reports WP-report_schema-01.
Content hashes identify declared bytes. Verification and trust belong to readers.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass

from .artifacts import ArtifactReadError, parse_checked_json
from .metric_definitions import (
    MetricDefinition,
    MetricDefinitionError,
    require_same_definition,
)

REPORT_VERSION = "shadow-zoo-canonical-report-v2"


class ReportSchemaError(ValueError):
    """Sanitized structural/semantic failure, without target or private values."""

    def __init__(self, reason: str, field: str):
        self.reason, self.field = reason, field
        super().__init__(f"{reason}: {field}")


def _fail(reason: str, field: str) -> None:
    raise ReportSchemaError(reason, field)


def _json_tree(value: object, ancestors: set[int]) -> None:
    if value is None or type(value) in (str, bool, int):
        return
    if type(value) is float:
        if not math.isfinite(value):
            _fail("invalid_json", "root")
        return
    if type(value) not in (dict, list) or id(value) in ancestors:
        _fail("invalid_json_tree", "root")
    if type(value) is dict and any(type(key) is not str for key in value):
        _fail("invalid_json_key", "root")
    for child in value.values() if type(value) is dict else value:
        _json_tree(child, ancestors | {id(value)})


def _metric_kind(definition: dict) -> str:
    name = definition["metric_id"].rsplit(".", 1)[-1]
    for prefix in ("mean_fold_", "mean_population_"):
        if name.startswith(prefix):
            return name[len(prefix) :]
    return "rmse" if name == "mean_rmse" else name


def _metric_domain(result: dict, definition: dict) -> None:
    if result["status"] != "finite":
        return
    value, name = result["value"], _metric_kind(definition)
    if (
        name in ("accuracy", "error", "selection_world_auroc", "auroc", "tpr", "fpr")
        and not 0 <= value <= 1
    ):
        _fail("metric_domain_mismatch", "observations.result.value")
    if (
        name in ("mae", "rmse", "mean_rmse", "log_loss_raw", "log_loss_clip_eps1e_15")
        and value < 0
    ):
        _fail("metric_domain_mismatch", "observations.result.value")
    if name == "log_loss_clip_eps1e_15" and value > -math.log(1e-15):
        _fail("metric_domain_mismatch", "observations.result.value")


def _fields(value: object, fields: set[str], field: str) -> dict:
    if type(value) is not dict or set(value) != fields:
        _fail("invalid_fields", field)
    return value


def _text(value: object, field: str) -> str:
    if type(value) is not str or not value.strip():
        _fail("required_text", field)
    return value


def _number(value: object, field: str, *, minimum: float | None = None) -> float:
    try:
        valid = type(value) in (int, float) and math.isfinite(value)
    except OverflowError:
        valid = False
    if not valid or (minimum is not None and value < minimum):
        _fail("invalid_finite_number", field)
    return value


def _count(value: object, field: str) -> int:
    if type(value) is not int or value < 0:
        _fail("invalid_count", field)
    return value


def _list(value: object, field: str) -> list:
    if type(value) is not list:
        _fail("invalid_list", field)
    return value


def _table(value: object, field: str) -> dict:
    if type(value) is not dict:
        _fail("invalid_table", field)
    for key in value:
        _text(key, field)
    return value


def _reference(identifier: object, table: dict, field: str) -> dict:
    if type(identifier) is not str or identifier not in table:
        _fail("dangling_reference", field)
    return table[identifier]


def _binding(value: object, artifacts: dict, field: str, kinds: set[str]) -> None:
    item = _fields(value, {"ref", "unavailable_reason"}, field)
    if item["ref"] is None:
        _text(item["unavailable_reason"], field + ".unavailable_reason")
    else:
        if item["unavailable_reason"] is not None:
            _fail("contradictory_availability", field)
        artifact = _reference(item["ref"], artifacts, field)
        if artifact["kind"] not in kinds:
            _fail("reference_kind_mismatch", field)


def _artifact(value: object) -> None:
    item = _fields(
        value, {"kind", "sha256", "bytes", "scope", "visibility", "origin"}, "artifacts"
    )
    _text(item["kind"], "artifacts.kind")
    digest = item["sha256"]
    if (
        type(digest) is not str
        or len(digest) != 64
        or any(c not in "0123456789abcdef" for c in digest)
    ):
        _fail("invalid_sha256", "artifacts.sha256")
    _count(item["bytes"], "artifacts.bytes")
    if item["scope"] not in ("campaign", "task", "cell", "run", "external"):
        _fail("unsupported_scope", "artifacts.scope")
    if item["visibility"] not in ("private", "public_aggregate", "public"):
        _fail("unsupported_visibility", "artifacts.visibility")
    _text(item["origin"], "artifacts.origin")


def _interval(value: object, artifacts: dict) -> None:
    if value is None:
        return
    item = _fields(
        value,
        {
            "lower",
            "upper",
            "confidence",
            "method",
            "scope",
            "assumptions",
            "conditioning_refs",
        },
        "interval",
    )
    lower, upper = (
        _number(item["lower"], "interval.lower"),
        _number(item["upper"], "interval.upper"),
    )
    confidence = _number(item["confidence"], "interval.confidence")
    if lower > upper or not 0 < confidence < 1:
        _fail("invalid_interval", "interval")
    _text(item["method"], "interval.method")
    if item["scope"] not in (
        "conditional_query",
        "conditional_release",
        "conditional_declared_populations",
        "population",
        "corpus",
        "mechanism_trial",
    ):
        _fail("unsupported_interval_scope", "interval.scope")
    assumptions = _list(item["assumptions"], "interval.assumptions")
    if not assumptions:
        _fail("missing_interval_assumptions", "interval.assumptions")
    for assumption in assumptions:
        _text(assumption, "interval.assumptions")
    for ref in _list(item["conditioning_refs"], "interval.conditioning_refs"):
        _reference(ref, artifacts, "interval.conditioning_refs")


def _statistics(value: object, definition: dict, metric: dict) -> None:
    item = _fields(value, {"kind", "payload", "unavailable_reason"}, "statistics")
    if item["kind"] == "unavailable":
        if item["payload"] is not None:
            _fail("contradictory_availability", "statistics")
        _text(item["unavailable_reason"], "statistics.unavailable_reason")
        return
    if item["unavailable_reason"] is not None:
        _fail("contradictory_availability", "statistics")
    kind, payload = item["kind"], item["payload"]
    name = definition["metric_id"].rsplit(".", 1)[-1]
    aggregate = name.startswith(("mean_fold_", "mean_population_"))
    expected = None
    if kind in ("record_rate", "group_rate"):
        _fields(
            payload,
            {"numerator", "denominator", "correct_records"},
            "statistics.payload",
        )
        numerator = _number(payload["numerator"], "statistics.numerator", minimum=0)
        denominator = _count(payload["denominator"], "statistics.denominator")
        _count(payload["correct_records"], "statistics.correct_records")
        if (
            aggregate
            or name not in ("accuracy", "error")
            or definition["unit"] != ("record" if kind == "record_rate" else "group")
        ):
            _fail("statistics_definition_mismatch", "statistics.kind")
        if kind == "record_rate":
            _count(payload["numerator"], "statistics.numerator")
            expected_correct = (
                numerator if name == "accuracy" else denominator - numerator
            )
            if payload["correct_records"] != expected_correct:
                _fail("record_numerator_mismatch", "statistics.correct_records")
        if numerator > denominator:
            _fail("invalid_sufficient_statistics", "statistics.numerator")
        if denominator:
            expected = numerator / denominator
    elif kind in ("weighted_absolute", "weighted_square"):
        _fields(payload, {"weighted_sum", "weight_sum"}, "statistics.payload")
        numerator = _number(
            payload["weighted_sum"], "statistics.weighted_sum", minimum=0
        )
        denominator = _number(payload["weight_sum"], "statistics.weight_sum", minimum=0)
        if aggregate or name != ("mae" if kind == "weighted_absolute" else "rmse"):
            _fail("statistics_definition_mismatch", "statistics.kind")
        if denominator:
            expected = numerator / denominator
            if kind == "weighted_square":
                expected = math.sqrt(expected)
    elif kind in ("auc_pairs", "auc_support"):
        fields = {"positive_count", "negative_count", "class_unit", "tie_weight"}
        fields |= (
            {"strict_wins", "ties"} if kind == "auc_pairs" else {"unavailable_reason"}
        )
        _fields(payload, fields, "statistics.payload")
        pos, neg = (
            _count(payload[k], "statistics." + k)
            for k in ("positive_count", "negative_count")
        )
        class_unit = (
            "record"
            if definition["unit"] == "selection_world_query_pair"
            else definition["unit"]
        )
        if (
            aggregate
            or name not in ("selection_world_auroc", "auroc")
            or payload["class_unit"] != class_unit
            or payload["tie_weight"] != 0.5
            or type(payload["tie_weight"]) is bool
        ):
            _fail("statistics_definition_mismatch", "statistics.kind")
        if kind == "auc_pairs":
            wins, ties = (
                _count(payload[k], "statistics." + k) for k in ("strict_wins", "ties")
            )
            if wins + ties > pos * neg:
                _fail("invalid_sufficient_statistics", "statistics.auc_pairs")
            if pos and neg:
                expected = (2 * wins + ties) / (2 * pos * neg)
        else:
            _text(payload["unavailable_reason"], "statistics.unavailable_reason")
            if metric["status"] == "finite" and (not pos or not neg):
                _fail("zero_denominator", "statistics")
            # Legacy class supports do not reveal wins/ties. Preserve the value.
            return
    elif kind == "threshold_rate":
        _fields(payload, {"positives", "denominator"}, "statistics.payload")
        positives = _count(payload["positives"], "statistics.positives")
        denominator = _count(payload["denominator"], "statistics.denominator")
        if aggregate or name not in ("tpr", "fpr"):
            _fail("statistics_definition_mismatch", "statistics.kind")
        if positives > denominator:
            _fail("invalid_sufficient_statistics", "statistics.positives")
        if denominator:
            expected = positives / denominator
    elif kind == "mean_values":
        _fields(payload, {"weighted_sum", "weight_sum"}, "statistics.payload")
        total = _number(payload["weighted_sum"], "statistics.weighted_sum", minimum=0)
        weight = _number(payload["weight_sum"], "statistics.weight_sum", minimum=0)
        if not aggregate:
            _fail("statistics_definition_mismatch", "statistics.kind")
        if weight:
            expected = total / weight
    elif kind == "mean_roots":
        _fields(payload, {"weighted_root_sum", "weight_sum"}, "statistics.payload")
        numerator = _number(
            payload["weighted_root_sum"], "statistics.weighted_root_sum", minimum=0
        )
        denominator = _number(payload["weight_sum"], "statistics.weight_sum", minimum=0)
        if name != "mean_rmse":
            _fail("statistics_definition_mismatch", "statistics.kind")
        if denominator:
            expected = numerator / denominator
    else:
        _fail("unsupported_statistics", "statistics.kind")
    if metric["status"] == "finite":
        if expected is None:
            _fail("zero_denominator", "statistics")
        if not math.isclose(metric["value"], expected, rel_tol=1e-12, abs_tol=1e-12):
            _fail("statistics_value_mismatch", "statistics")


def _result_state(result: dict, status: dict) -> None:
    computation = status["computation"]
    tag, reason = result["status"], result["reason"]
    if tag in ("finite", "positive_infinity"):
        allowed = {"computed"}
    elif (
        tag in ("no_support", "unknown_class")
        or reason == "required_component_no_support"
    ):
        allowed = {"undefined_statistic"}
    elif tag == "not_evaluated":
        allowed = {
            "not_run",
            "not_applicable",
            "input_incompatible",
            "dependency_unavailable",
        }
    elif reason == "numeric_overflow":
        allowed = {"numeric_failure"}
    else:
        allowed = {"implementation_failure"}
    if computation not in allowed:
        _fail("result_state_mismatch", "observations.result")


def _support_statistics(statistics: dict, support: dict, result: dict) -> None:
    """Bind the statistic denominator; L06 result counts have a separate basis."""
    count, kind, payload = support["count"], statistics["kind"], statistics["payload"]
    if kind == "unavailable":
        return
    if kind in ("auc_pairs", "auc_support"):
        pairs = payload["positive_count"] * payload["negative_count"]
        records = payload["positive_count"] + payload["negative_count"]
        if count is not None and count != pairs:
            _fail("class_pair_support_mismatch", "observations.support.count")
        if support["record_count"] is not None:
            if payload["class_unit"] == "record" and support["record_count"] != records:
                _fail("record_support_mismatch", "observations.support.record_count")
            if payload["class_unit"] == "group" and support["record_count"] < records:
                _fail("record_support_mismatch", "observations.support.record_count")
        if pairs == 0 and result["status"] != "no_support":
            _fail("class_support_requires_undefined", "observations.result")
    else:
        denominator = (
            payload["denominator"]
            if kind in ("record_rate", "group_rate", "threshold_rate")
            else payload["weight_sum"]
        )
        if count is not None and denominator != count:
            _fail("statistic_support_mismatch", "observations.statistics")
        if denominator == 0 and result["status"] != "no_support":
            _fail("zero_denominator_state_mismatch", "observations.result")


def _context(
    ref: object, reason: object, artifacts: dict, mode: str, field: str
) -> None:
    if ref is None:
        if mode == "native":
            _fail("required_native_context", field)
        _text(reason, field + ".unavailable_reason")
    else:
        if reason is not None:
            _fail("contradictory_availability", field)
        if _reference(ref, artifacts, field + ".context_ref")["kind"] != "protocol":
            _fail("reference_kind_mismatch", field + ".context_ref")


def _result_support(
    value: object,
    result: dict,
    support: dict,
    statistics: dict,
    artifacts: dict,
    mode: str,
) -> None:
    if type(value) is not dict:
        _fail("invalid_fields", "result_support")
    fields = {"basis", "context_ref", "unavailable_reason"}
    if value.get("basis") == "legacy_scalar":
        fields |= {"source_ref", "source_pointer"}
    item = _fields(value, fields, "result_support")
    if item["basis"] not in (
        "record",
        "denominator",
        "class_queries",
        "unknown",
        "legacy_scalar",
    ):
        _fail("unsupported_result_support_basis", "result_support.basis")
    if item["basis"] == "legacy_scalar":
        if mode != "legacy_readonly_export":
            _fail("legacy_scalar_requires_legacy_mode", "result_support")
        if (
            _reference(item["context_ref"], artifacts, "result_support.context_ref")[
                "kind"
            ]
            != "converter"
        ):
            _fail("reference_kind_mismatch", "result_support.context_ref")
        if (
            _reference(item["source_ref"], artifacts, "result_support.source_ref")[
                "kind"
            ]
            != "legacy_source"
        ):
            _fail("reference_kind_mismatch", "result_support.source_ref")
        if item["unavailable_reason"] != "original_fine_result_counts_unavailable":
            _fail("missing_original_count_reason", "result_support")
        pointer = item["source_pointer"]
        if (
            type(pointer) is not str
            or (pointer != "" and not pointer.startswith("/"))
            or any(
                character == "~"
                and (index + 1 == len(pointer) or pointer[index + 1] not in "01")
                for index, character in enumerate(pointer)
            )
        ):
            _fail("invalid_source_pointer", "result_support.source_pointer")
        expected = {
            "support": 1,
            "finite_count": 1,
            "infinite_count": 0,
            "unknown_count": 0,
        }
        if result["status"] == "no_support" and result["reason"] == "empty_support":
            if support["count"] != 0:
                _fail("legacy_empty_support_requires_known_zero", "result_support")
            expected.update(support=0, finite_count=0)
        elif result["status"] == "not_evaluated":
            expected["finite_count"] = 0
        elif result["status"] != "finite":
            _fail("unsupported_legacy_scalar_result", "result_support")
        if any(result[key] != count for key, count in expected.items()):
            _fail("legacy_scalar_component_count_mismatch", "result_support")
        return
    if item["basis"] == "unknown":
        if mode == "native":
            _fail("unknown_result_support_basis", "result_support")
        _text(item["unavailable_reason"], "result_support.unavailable_reason")
        if item["context_ref"] is not None:
            if (
                _reference(
                    item["context_ref"], artifacts, "result_support.context_ref"
                )["kind"]
                != "protocol"
            ):
                _fail("reference_kind_mismatch", "result_support.context_ref")
        return
    _context(
        item["context_ref"],
        item["unavailable_reason"],
        artifacts,
        mode,
        "result_support",
    )
    if item["basis"] == "class_queries":
        if statistics["kind"] not in ("auc_pairs", "auc_support"):
            _fail("missing_class_query_counts", "result_support")
        expected = (
            statistics["payload"]["positive_count"]
            + statistics["payload"]["negative_count"]
        )
        field = "class_queries"
    else:
        field = "record_count" if item["basis"] == "record" else "count"
        expected = support[field]
    if expected is not None and result["support"] != expected:
        _fail("result_support_mismatch", "result_support." + field)
    if (
        expected is None
        and mode == "native"
        and result["status"] in ("finite", "positive_infinity")
    ):
        _fail("required_native_support", "result_support." + field)


def _units(value: object, definition: dict, artifacts: dict, mode: str) -> None:
    item = _fields(
        value, {"target", "value", "context_ref", "unavailable_reason"}, "units"
    )
    missing = any(item[key] is None for key in ("target", "value", "context_ref"))
    if missing:
        if mode == "native":
            _fail("required_measurement_unit", "units")
        _text(item["unavailable_reason"], "units.unavailable_reason")
    elif item["unavailable_reason"] is not None:
        _fail("contradictory_availability", "units")
    if item["context_ref"] is not None:
        if (
            _reference(item["context_ref"], artifacts, "units.context_ref")["kind"]
            != "protocol"
        ):
            _fail("reference_kind_mismatch", "units.context_ref")
    for key in ("target", "value"):
        if item[key] is None:
            if mode == "native" or item["unavailable_reason"] is None:
                _fail("required_measurement_unit", "units." + key)
        else:
            _text(item[key], "units." + key)
    name = _metric_kind(definition)
    if name in (
        "accuracy",
        "error",
        "selection_world_auroc",
        "auroc",
        "tpr",
        "fpr",
    ) and item["value"] not in (
        None,
        "ratio",
    ):
        _fail("metric_value_unit_mismatch", "units.value")
    if name in ("log_loss_raw", "log_loss_clip_eps1e_15") and item["value"] not in (
        None,
        "nat",
    ):
        _fail("metric_value_unit_mismatch", "units.value")
    if (
        name in ("mae", "rmse", "mean_rmse")
        and None not in (item["target"], item["value"])
        and item["value"] != item["target"]
    ):
        _fail("metric_value_unit_mismatch", "units.value")


def _applicability(
    value: object, lineage: dict, artifacts: dict, mode: str, definition: dict
) -> None:
    item = _fields(
        value,
        {
            "prediction_kind",
            "model_mode",
            "transform_mode",
            "calibration_mode",
            "truth_mode",
            "context_ref",
            "unavailable_reason",
        },
        "applicability",
    )
    if item["prediction_kind"] != definition["prediction_kind"]:
        _fail("prediction_kind_mismatch", "applicability.prediction_kind")
    specifications = {
        "model": ("model_mode", {"fit_model", "stateless", "unknown"}, "fit_model"),
        "transform": ("transform_mode", {"fitted", "none", "unknown"}, "fitted"),
        "calibration_seal": (
            "calibration_mode",
            {"sealed_threshold", "not_used", "unknown"},
            "sealed_threshold",
        ),
        "truth_opening": (
            "truth_mode",
            {"opened", "not_required", "unknown"},
            "opened",
        ),
    }
    for key, (field, choices, required_mode) in specifications.items():
        if type(item[field]) is not str or item[field] not in choices:
            _fail("unsupported_applicability", "applicability." + field)
        binding = lineage[key]
        if item[field] == "unknown":
            if mode == "native":
                _fail("required_native_applicability", "applicability." + field)
        else:
            if (
                mode == "native"
                and item[field] == required_mode
                and binding["ref"] is None
            ):
                _fail("required_applicable_provenance", "lineage." + key)
            if item[field] != required_mode and (
                binding["ref"] is not None
                or binding["unavailable_reason"] != "not_applicable"
            ):
                _fail("inapplicable_provenance", "lineage." + key)
    if (
        mode == "native"
        and definition["metric_id"].startswith("mia.membership.")
        and _metric_kind(definition) in ("tpr", "fpr")
        and item["calibration_mode"] != "sealed_threshold"
    ):
        _fail("threshold_definition_requires_seal", "applicability.calibration_mode")
    if item["context_ref"] is None:
        if mode == "native":
            _fail("required_native_applicability_context", "applicability.context_ref")
        _text(item["unavailable_reason"], "applicability.unavailable_reason")
    else:
        if item["unavailable_reason"] is not None:
            _fail("contradictory_availability", "applicability")
        if (
            _reference(item["context_ref"], artifacts, "applicability.context_ref")[
                "kind"
            ]
            != "protocol"
        ):
            _fail("reference_kind_mismatch", "applicability.context_ref")


def _observation(
    value: object,
    definitions: dict,
    artifacts: dict,
    run_ref: str,
    plan_ref: str,
    provenance_mode: str,
) -> None:
    item = _fields(
        value,
        {
            "definition_ref",
            "identity",
            "status",
            "result",
            "support",
            "statistics",
            "interval",
            "interval_unavailable_reason",
            "lineage",
            "seed_roles",
            "visibility",
            "parent_refs",
            "applicability",
            "result_support",
            "units",
        },
        "observations",
    )
    definition = _reference(
        item["definition_ref"], definitions, "observations.definition_ref"
    )
    identity = _fields(
        item["identity"],
        {
            "run_ref",
            "plan_ref",
            "episode",
            "release",
            "query",
            "target",
            "role",
            "pair",
            "method",
            "arm",
            "unavailable_reasons",
        },
        "observations.identity",
    )
    if provenance_mode == "native" and any(
        identity[key] is None
        for key in ("episode", "release", "query", "pair", "method", "arm")
    ):
        _fail("required_native_identity", "observations.identity")
    if identity["run_ref"] != run_ref or identity["plan_ref"] != plan_ref:
        _fail("identity_mismatch", "observations.identity")
    reasons = _table(
        identity["unavailable_reasons"], "observations.identity.unavailable_reasons"
    )
    missing_keys = {
        key
        for key in ("episode", "release", "query", "pair", "method", "arm")
        if identity[key] is None
    }
    if set(reasons) != missing_keys:
        _fail("missing_identity_reason", "observations.identity.unavailable_reasons")
    for field in ("episode", "release", "query", "pair", "method", "arm"):
        _text(
            reasons[field] if identity[field] is None else identity[field],
            "observations.identity." + field,
        )
    for field in ("target", "role"):
        if identity[field] != definition[field]:
            _fail("definition_identity_mismatch", "observations.identity." + field)
    # Canonical providers own these representations and status/count truth tables.
    from .aia_evaluation import MetricResultV2
    from .metric_status_v2 import (
        MetricStatusError,
        validate_metric_observation,
        validate_status,
    )
    from .metric_support import validate_support

    try:
        status = validate_status(item["status"])
    except (MetricStatusError, TypeError):
        _fail("invalid_metric_status", "observations.status")
    try:
        result = MetricResultV2.from_dict(item["result"]).as_dict()
    except (ValueError, TypeError):
        _fail("invalid_metric_result", "observations.result")
    try:
        support = validate_support(item["support"])
    except (ValueError, TypeError):
        _fail("invalid_metric_support", "observations.support")
    _metric_domain(result, definition)
    _result_state(result, status)
    result_tag = (
        result["status"]
        if result["status"] in ("finite", "positive_infinity")
        else "none"
    )
    try:
        validate_metric_observation(
            result["value"], support["count"], status, result_tag=result_tag
        )
    except MetricStatusError:
        _fail("state_value_mismatch", "observations.status")
    if status["error_ref"] is not None:
        if (
            _reference(status["error_ref"], artifacts, "status.error_ref")["kind"]
            != "error"
        ):
            _fail("reference_kind_mismatch", "status.error_ref")
    expected_unit = (
        "class_pair"
        if definition["unit"] == "selection_world_query_pair"
        else definition["unit"]
    )
    name = definition["metric_id"].rsplit(".", 1)[-1]
    if name == "auroc":
        expected_unit = "class_pair"
    elif name.startswith("mean_fold_"):
        expected_unit = "fold"
    elif name.startswith("mean_population_"):
        expected_unit = "population"
    elif name == "mean_rmse":
        expected_unit = "release" if definition["unit"] == "record" else "group"
    if support["unit"] != expected_unit:
        _fail("support_unit_mismatch", "observations.support")
    evidence = support["independence_evidence_ref"]
    if evidence is not None:
        if (
            _reference(evidence, artifacts, "support.independence_evidence_ref")["kind"]
            != "evidence"
        ):
            _fail("reference_kind_mismatch", "support.independence_evidence_ref")
    if result["status"] == "positive_infinity" and not definition["metric_id"].endswith(
        ".log_loss_raw"
    ):
        _fail("undefined_infinite_result_policy", "observations.result")
    _statistics(item["statistics"], definition, result)
    _support_statistics(item["statistics"], support, result)
    if item["statistics"]["kind"] in ("record_rate", "group_rate"):
        records = support["record_count"]
        correct = item["statistics"]["payload"]["correct_records"]
        if records is not None and correct > records:
            _fail("record_support_mismatch", "observations.statistics")
    _interval(item["interval"], artifacts)
    if item["interval"] is None:
        _text(item["interval_unavailable_reason"], "interval_unavailable_reason")
    elif item["interval_unavailable_reason"] is not None:
        _fail("contradictory_availability", "interval_unavailable_reason")
    if (
        item["interval"] is not None
        and item["interval"]["scope"] == "population"
        and evidence is None
    ):
        _fail("missing_independence_evidence", "interval.scope")
    lineage = _fields(
        item["lineage"],
        {
            "input",
            "source",
            "lock",
            "model",
            "transform",
            "prediction_seal",
            "truth_opening",
            "calibration_seal",
        },
        "lineage",
    )
    for key, binding in lineage.items():
        _binding(binding, artifacts, "lineage." + key, {key})
        if provenance_mode == "native" and binding["ref"] is None:
            if (
                key in ("input", "source", "lock", "prediction_seal")
                or binding["unavailable_reason"] != "not_applicable"
            ):
                _fail("required_native_provenance", "lineage." + key)
    _applicability(
        item["applicability"], lineage, artifacts, provenance_mode, definition
    )
    _result_support(
        item["result_support"],
        result,
        support,
        item["statistics"],
        artifacts,
        provenance_mode,
    )
    _units(item["units"], definition, artifacts, provenance_mode)
    for seed in _list(item["seed_roles"], "seed_roles"):
        _fields(seed, {"role", "seed", "artifact_ref"}, "seed_roles")
        _text(seed["role"], "seed_roles.role")
        _count(seed["seed"], "seed_roles.seed")
        _reference(seed["artifact_ref"], artifacts, "seed_roles.artifact_ref")
    if item["visibility"] not in ("private", "public_aggregate", "public"):
        _fail("unsupported_visibility", "observations.visibility")
    for ref in _list(item["parent_refs"], "parent_refs"):
        _reference(ref, artifacts, "parent_refs")


def require_compatible_observations(report: dict, left_id: str, right_id: str) -> None:
    """Check full definition and pair identity before joining any observed values."""
    observations, definitions = report["observations"], report["definitions"]
    left = _reference(left_id, observations, "contrast.left_ref")
    right = _reference(right_id, observations, "contrast.right_ref")
    try:
        require_same_definition(
            definitions[left["definition_ref"]], definitions[right["definition_ref"]]
        )
    except MetricDefinitionError as error:
        _fail(error.reason, "contrast.definition." + error.field)
    for key in ("target", "value"):
        if left["units"][key] is None or right["units"][key] is None:
            _fail("unavailable_measurement_unit", "contrast.units." + key)
        if left["units"][key] != right["units"][key]:
            _fail("measurement_unit_mismatch", "contrast.units." + key)
    for key in (
        "run_ref",
        "plan_ref",
        "episode",
        "release",
        "query",
        "target",
        "role",
        "pair",
    ):
        if left["identity"][key] is None or right["identity"][key] is None:
            _fail("unavailable_pair_identity", "contrast.identity." + key)
        if left["identity"][key] != right["identity"][key]:
            _fail("pair_identity_mismatch", "contrast.identity." + key)


def validate_report(value: object) -> dict:
    """Validate and return a detached JSON-safe representation without reading files."""
    try:
        _json_tree(value, set())
    except RecursionError:
        _fail("invalid_json_tree", "root")
    try:
        content = json.dumps(
            value, allow_nan=False, sort_keys=True, ensure_ascii=False
        ).encode()
        report = parse_checked_json(content)
    except (ValueError, TypeError, UnicodeError, RecursionError):
        _fail("invalid_json", "root")
    _fields(
        report,
        {
            "schema_version",
            "provenance_mode",
            "run_ref",
            "plan_ref",
            "artifacts",
            "definitions",
            "observations",
            "contrasts",
            "claims",
        },
        "root",
    )
    if report["schema_version"] != REPORT_VERSION:
        _fail("unsupported_schema", "schema_version")
    if report["provenance_mode"] not in ("native", "legacy_readonly_export"):
        _fail("unsupported_provenance_mode", "provenance_mode")
    artifacts = _table(report["artifacts"], "artifacts")
    for artifact in artifacts.values():
        _artifact(artifact)
    for key, kind in (("run_ref", "run"), ("plan_ref", "plan")):
        if _reference(report[key], artifacts, key)["kind"] != kind:
            _fail("reference_kind_mismatch", key)
    definitions = _table(report["definitions"], "definitions")
    for definition in definitions.values():
        try:
            MetricDefinition(definition)
        except MetricDefinitionError as error:
            _fail(error.reason, "definitions." + error.field)
    observations = _table(report["observations"], "observations")
    seen_identities = set()
    for observation in observations.values():
        _observation(
            observation,
            definitions,
            artifacts,
            report["run_ref"],
            report["plan_ref"],
            report["provenance_mode"],
        )
        identity_payload = {
            "identity": {
                key: value
                for key, value in observation["identity"].items()
                if key != "unavailable_reasons"
            },
            "definition": definitions[observation["definition_ref"]],
            "units": {key: observation["units"][key] for key in ("target", "value")},
        }
        if observation["result_support"]["basis"] == "legacy_scalar" and any(
            observation["identity"][key] is None
            for key in ("episode", "release", "query", "pair", "method", "arm")
        ):
            source = artifacts[observation["result_support"]["source_ref"]]
            identity_payload["legacy_source"] = {
                "artifact": {
                    key: source[key] for key in ("sha256", "bytes", "scope", "origin")
                },
                "pointer": observation["result_support"]["source_pointer"],
            }
        identity_key = json.dumps(
            identity_payload,
            sort_keys=True,
            separators=(",", ":"),
        )
        if identity_key in seen_identities:
            _fail("duplicate_observation_identity", "observations.identity")
        seen_identities.add(identity_key)
    for contrast in _table(report["contrasts"], "contrasts").values():
        _fields(
            contrast,
            {
                "left_ref",
                "right_ref",
                "kind",
                "direction",
                "value",
                "unavailable_reason",
            },
            "contrasts",
        )
        require_compatible_observations(
            report, contrast["left_ref"], contrast["right_ref"]
        )
        if contrast["kind"] not in ("native_delta", "directed_gain"):
            _fail("unsupported_contrast", "contrasts.kind")
        direction = contrast["direction"]
        if (
            type(direction) is not int
            or direction not in (-1, 1)
            or (contrast["kind"] == "native_delta" and direction != 1)
        ):
            _fail("invalid_direction", "contrasts.direction")
        left, right = (
            observations[contrast[k]]["result"] for k in ("left_ref", "right_ref")
        )
        if left["status"] == right["status"] == "finite":
            actual = _number(contrast["value"], "contrasts.value")
            if contrast["unavailable_reason"] is not None or not math.isclose(
                actual,
                direction * (right["value"] - left["value"]),
                rel_tol=1e-12,
                abs_tol=1e-12,
            ):
                _fail("contrast_value_mismatch", "contrasts")
        elif (
            contrast["value"] is not None
            or type(contrast["unavailable_reason"]) is not str
            or not contrast["unavailable_reason"].strip()
        ):
            _fail("state_value_mismatch", "contrasts")
    for claim in _table(report["claims"], "claims").values():
        _fields(
            claim,
            {"kind", "observation_refs", "evidence_refs", "statement_ref"},
            "claims",
        )
        if claim["kind"] not in (
            "empirical_observation",
            "formal_guarantee",
            "paper_fidelity",
            "official_score",
            "generalization",
        ):
            _fail("unsupported_claim", "claims.kind")
        for ref in _list(claim["observation_refs"], "claims.observation_refs"):
            _reference(ref, observations, "claims.observation_refs")
        _reference(claim["statement_ref"], artifacts, "claims.statement_ref")
        evidence_refs = _list(claim["evidence_refs"], "claims.evidence_refs")
        if claim["kind"] != "empirical_observation" and not evidence_refs:
            _fail("missing_claim_evidence", "claims.evidence_refs")
        expected_kind = (
            "guarantee_evidence" if claim["kind"] == "formal_guarantee" else "evidence"
        )
        for ref in evidence_refs:
            if (
                _reference(ref, artifacts, "claims.evidence_refs")["kind"]
                != expected_kind
            ):
                _fail("reference_kind_mismatch", "claims.evidence_refs")
    return report


def parse_report(content: bytes) -> dict:
    """Reject duplicate keys and nonfinite numbers before semantic validation."""
    try:
        parsed = parse_checked_json(content)
    except ArtifactReadError as error:
        raise ReportSchemaError(error.code, "root") from None
    return validate_report(parsed)


def report_bytes(value: object) -> bytes:
    """Serialize validated data canonically; this does not seal or authenticate it."""
    return (
        json.dumps(
            validate_report(value),
            sort_keys=True,
            ensure_ascii=False,
            allow_nan=False,
            separators=(",", ":"),
        )
        + "\n"
    ).encode()


@dataclass(frozen=True, init=False)
class CanonicalReport:
    """Immutable snapshot; callers receive detached dictionaries."""

    _payload: bytes

    def __init__(self, value: dict):
        object.__setattr__(self, "_payload", report_bytes(value))

    def as_dict(self) -> dict:
        return json.loads(self._payload)
