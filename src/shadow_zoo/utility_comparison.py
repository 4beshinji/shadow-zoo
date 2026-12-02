"""Explicit evaluator adapter for immutable, saved scalar metric evidence.

Zoo-original S02-W02 specification. Native metric evaluation belongs to its
owner; a mean of saved RMSE values is not pooled RMSE. No fit or runner API is
called. Canonical comparison eligibility belongs to study_contract.
"""

from __future__ import annotations

import copy
import hashlib
import math
import os
from fractions import Fraction
from pathlib import Path

from . import artifacts as store
from . import study_contract
from .methods.common import resampling

VERSION = "shadow-zoo-utility-comparison-v1"
SAVED_VERSION = "shadow-zoo-saved-utility-scalar-v1"
REPORT_VERSION = "shadow-zoo-utility-comparison-report-v1"
WITHIN_POLICY = "equal_query_context_then_sample_then_fit"
ACROSS_POLICY = "equal_population"
_MANIFEST_FIELDS = {
    "schema_version",
    "derivation_id",
    "comparison_contract",
    "comparison_id",
    "populations",
    "cells",
    "independence",
    "interval",
    "source_bindings",
}
_NULL_STATUSES = {"not_run", "failed", "undefined", "not_available"}


class UtilityComparisonError(ValueError):
    """Stable adapter reason code; canonical errors retain their own type/code."""

    def __init__(self, reason_code: str):
        self.reason_code = reason_code
        super().__init__(reason_code)


def _fail(code: str) -> None:
    raise UtilityComparisonError(code)


def _fields(value: object, fields: set[str]) -> None:
    if type(value) is not dict or set(value) != fields:
        _fail("unexpected_fields")


def _text(value: object) -> None:
    if type(value) is not str or not value.strip():
        _fail("nonblank_identity_required")


def _sha(value: object) -> None:
    if (
        type(value) is not str
        or len(value) != 64
        or any(c not in "0123456789abcdef" for c in value)
    ):
        _fail("sha256_required")


def _strings(value: object, *, empty: bool = False) -> None:
    if type(value) is not list or (not value and not empty):
        _fail("identity_list_required")
    for item in value:
        _text(item)
    if len(set(value)) != len(value):
        _fail("duplicate_identity")


def _fraction(value: object) -> Fraction:
    if type(value) not in (int, float):
        _fail("invalid_numeric_value")
    try:
        number = float(value)
    except (OverflowError, ValueError):
        _fail("invalid_numeric_value")
    if not math.isfinite(number):
        _fail("invalid_numeric_value")
    if type(value) is int and int(number) != value:
        _fail("lossy_native_integer")
    return Fraction(number)


def _display(value: Fraction | None, *, reason: str = "insufficient_support") -> dict:
    if value is None:
        return {"status": "undefined", "value": None, "reason": reason}
    try:
        number = float(value)
    except OverflowError:
        number = math.inf
    if not math.isfinite(number):
        return {
            "status": "numeric_failure",
            "value": None,
            "reason": "binary64_overflow",
        }
    if number == 0 and value != 0:
        return {
            "status": "numeric_failure",
            "value": None,
            "reason": "binary64_underflow",
        }
    return {"status": "computed", "value": number, "reason": None}


def _reference(value: object) -> dict:
    try:
        return store.checked_reference(value)
    except ValueError:
        _fail("invalid_source_reference")


def _result(value: object) -> Fraction | None:
    _fields(
        value,
        {"status", "value", "result_tag", "scored_support", "reason", "next_condition"},
    )
    support = value["scored_support"]
    if support is not None and (type(support) is not int or support < 0):
        _fail("invalid_support")
    if value["status"] == "computed":
        if (
            support is None
            or support == 0
            or value["reason"] is not None
            or value["next_condition"] is not None
        ):
            _fail("computed_requires_positive_support")
        if value["result_tag"] == "finite":
            return _fraction(value["value"])
        if value["result_tag"] == "positive_infinity" and value["value"] is None:
            return None
        _fail("invalid_result_tag")
    if (
        value["status"] not in _NULL_STATUSES
        or value["value"] is not None
        or value["result_tag"] is not None
    ):
        _fail("invalid_missing_result")
    _text(value["reason"])
    _text(value["next_condition"])
    return None


def _interval_spec(spec: object) -> None:
    _fields(spec, {"mode", "confidence", "draws", "seed", "max_index_cells"})
    if spec["mode"] not in ("random", "exhaustive"):
        _fail("unsupported_interval_mode")
    confidence = _fraction(spec["confidence"])
    if not 0 < confidence < 1:
        _fail("invalid_confidence")
    for key, lower in (("draws", 1), ("seed", 0), ("max_index_cells", 1)):
        if type(spec[key]) is not int or spec[key] < lower:
            _fail("invalid_resampling_budget")


def validate_comparison(manifest: dict, *, previous: dict | None = None) -> dict:
    """Validate the adapter structure and call canonical eligibility once.

    The returned canonical assessment is retained unchanged. This wrapper does
    not infer custody, population independence or execution permission.
    """
    _fields(manifest, _MANIFEST_FIELDS)
    # Detach native finite metadata before retaining any caller-owned objects.
    try:
        value = store.parse_checked_json(store.json_bytes(manifest))
    except (TypeError, ValueError):
        _fail("finite_native_JSON_required")
    if value["schema_version"] != VERSION:
        _fail("unsupported_version")
    _text(value["derivation_id"])
    _text(value["comparison_id"])
    canonical = study_contract.validate_comparisons(value["comparison_contract"], previous=previous)
    comparisons = [
        c
        for c in canonical["contract"]["comparisons"]
        if c["comparison_id"] == value["comparison_id"]
    ]
    assessments = [
        a for a in canonical["assessments"] if a["comparison_id"] == value["comparison_id"]
    ]
    if len(comparisons) != 1 or len(assessments) != 1:
        _fail("unknown_comparison")
    comparison, assessment = comparisons[0], assessments[0]
    weights = comparison["weights"]
    if weights is not None and (
        weights["within_population"] != WITHIN_POLICY
        or weights["across_populations"] != ACROSS_POLICY
    ):
        _fail("aggregation_policy_not_connected")
    if comparison["population"] is not None and comparison["population"]["unit"] != "population":
        _fail("population_unit_not_connected")
    if type(value["populations"]) is not list:
        _fail("population_roster_required")
    populations = {}
    for population in value["populations"]:
        _fields(population, {"population_id", "source_ids", "source_evidence"})
        pid = population["population_id"]
        _text(pid)
        if pid in populations:
            _fail("duplicate_identity")
        if population["source_ids"] is not None:
            _strings(population["source_ids"])
        if type(population["source_evidence"]) is not list:
            _fail("source_evidence_list_required")
        for reference in population["source_evidence"]:
            _reference(reference)
        populations[pid] = population
    declared = (
        comparison["population"]["planned_ids"] if comparison["population"] is not None else None
    )
    if declared is not None and list(populations) != declared:
        _fail("population_roster_binding_mismatch")
    if declared is None and populations:
        _fail("unknown_population_roster")
    _fields(value["independence"], {"status", "evidence_refs", "reason", "next_condition"})
    independence = value["independence"]
    if independence["status"] not in (
        "declared_independent_components",
        "not_established",
    ):
        _fail("invalid_independence_state")
    if type(independence["evidence_refs"]) is not list:
        _fail("independence_evidence_required")
    for reference in independence["evidence_refs"]:
        _reference(reference)
    if independence["status"] == "declared_independent_components":
        if (
            not independence["evidence_refs"]
            or independence["reason"] is not None
            or independence["next_condition"] is not None
        ):
            _fail("independence_assumption_requires_evidence")
    else:
        _text(independence["reason"])
        _text(independence["next_condition"])
    _interval_spec(value["interval"])
    _fields(value["source_bindings"], {"implementation_sha256", "settings_sha256"})
    for digest in value["source_bindings"].values():
        _sha(digest)
    arm_ids = [a["arm_id"] for a in comparison["arms"]]
    arms = {a["arm_id"]: a for a in comparison["arms"]}
    if type(value["cells"]) is not list:
        _fail("cell_roster_required")
    seen_ids, seen_units = set(), set()
    for cell in value["cells"]:
        _fields(
            cell,
            {
                "cell_id",
                "population_id",
                "fit_id",
                "sample_id",
                "query_context_id",
                "query_binding",
                "records",
            },
        )
        for name in (
            "cell_id",
            "population_id",
            "fit_id",
            "sample_id",
            "query_context_id",
        ):
            _text(cell[name])
        unit = tuple(
            cell[name] for name in ("population_id", "fit_id", "sample_id", "query_context_id")
        )
        if cell["cell_id"] in seen_ids or unit in seen_units:
            _fail("duplicate_identity")
        seen_ids.add(cell["cell_id"])
        seen_units.add(unit)
        if cell["population_id"] not in populations:
            _fail("unknown_population")
        _fields(cell["query_binding"], {"ordered_query_sha256", "truth_binding_sha256"})
        for digest in cell["query_binding"].values():
            _sha(digest)
        if (
            type(cell["records"]) is not list
            or [r.get("arm_id") for r in cell["records"] if type(r) is dict] != arm_ids
        ):
            _fail("all_registered_arms_required")
        for record in cell["records"]:
            _fields(
                record,
                {
                    "arm_id",
                    "metric_ref",
                    "prediction_ref",
                    "descriptor_sha256",
                    "missing",
                },
            )
            expected = arms[record["arm_id"]]["query_binding"]
            for key in cell["query_binding"]:
                # Bind observations to the primitive's already validated declaration.
                if expected[key] is not None and cell["query_binding"][key] != expected[key]:
                    _fail("cell_query_binding_mismatch")
            if record["missing"] is not None:
                if any(
                    record[k] is not None
                    for k in ("metric_ref", "prediction_ref", "descriptor_sha256")
                ):
                    _fail("missing_record_has_payload")
                _result(record["missing"])
                if record["missing"]["status"] == "computed":
                    _fail("missing_record_marked_computed")
            else:
                _reference(record["metric_ref"])
                _reference(record["prediction_ref"])
                _sha(record["descriptor_sha256"])
    return {
        "manifest": value,
        "canonical": canonical,
        "comparison": comparison,
        "assessment": assessment,
    }


def _capture(reference: dict, captured: dict[str, bytes], cache: dict) -> bytes:
    checked = _reference(reference)
    key = checked["sha256"]
    if key not in captured or type(captured[key]) is not bytes:
        _fail("captured_source_unavailable")
    raw = captured[key]
    if len(raw) != checked["bytes"]:
        _fail("source_size_mismatch")
    if hashlib.sha256(raw).hexdigest() != key:
        _fail("source_hash_mismatch")
    identity = (checked["path"], key, checked["bytes"])
    cache[identity] = copy.deepcopy(checked)
    return raw


def _load_cells(validated: dict, captured: dict[str, bytes]) -> tuple[dict, list[dict]]:
    if type(captured) is not dict:
        _fail("captured_source_mapping_required")
    comparison = validated["comparison"]
    expected_metric = comparison["question_signature"]["metric"]
    observations, cache = {}, {}
    for population in validated["manifest"]["populations"]:
        for reference in population["source_evidence"]:
            _capture(reference, captured, cache)
    for reference in validated["manifest"]["independence"]["evidence_refs"]:
        _capture(reference, captured, cache)
    for cell in validated["manifest"]["cells"]:
        records = {}
        for record in cell["records"]:
            if record["missing"] is not None:
                result = copy.deepcopy(record["missing"])
            else:
                raw = _capture(record["metric_ref"], captured, cache)
                # Prediction bytes are verified opaque evidence, never model input.
                _capture(record["prediction_ref"], captured, cache)
                try:
                    saved = store.parse_checked_json(raw)
                except ValueError:
                    _fail("invalid_saved_metric_JSON")
                _fields(
                    saved,
                    {
                        "schema_version",
                        "cell_id",
                        "arm_id",
                        "descriptor_sha256",
                        "metric",
                        "query_binding",
                        "prediction_ref",
                        "result",
                    },
                )
                if (
                    saved["schema_version"] != SAVED_VERSION
                    or saved["cell_id"] != cell["cell_id"]
                    or saved["arm_id"] != record["arm_id"]
                    or saved["descriptor_sha256"] != record["descriptor_sha256"]
                    or saved["metric"] != expected_metric
                    or saved["query_binding"] != cell["query_binding"]
                    or saved["prediction_ref"] != record["prediction_ref"]
                ):
                    _fail("saved_metric_binding_mismatch")
                result = copy.deepcopy(saved["result"])
            number = _result(result)
            records[record["arm_id"]] = {"result": result, "finite": number}
        observations[cell["cell_id"]] = {"cell": cell, "records": records}
    return observations, [cache[key] for key in sorted(cache)]


def _nested(cells: list[dict], values: dict[str, Fraction]) -> dict[str, Fraction]:
    """Equal query-context, sample and fit means inside each population."""
    groups = {}
    for cell in cells:
        cid = cell["cell_id"]
        if cid not in values:
            continue
        groups.setdefault(cell["population_id"], {}).setdefault(cell["fit_id"], {}).setdefault(
            cell["sample_id"], []
        ).append(values[cid])
    result = {}
    for population, fits in groups.items():
        fit_means = []
        for samples in fits.values():
            sample_means = [sum(numbers, Fraction()) / len(numbers) for numbers in samples.values()]
            fit_means.append(sum(sample_means, Fraction()) / len(sample_means))
        result[population] = sum(fit_means, Fraction()) / len(fit_means)
    return result


def _components(populations: list[dict]) -> tuple[list[list[str]], bool]:
    parents = {p["population_id"]: p["population_id"] for p in populations}

    def find(node):
        while parents[node] != node:
            node = parents[node]
        return node

    owners = {}
    known = True
    for population in populations:
        sources = population["source_ids"]
        if sources is None or not population["source_evidence"]:
            known = False
        if sources is None:
            continue
        for source in sources:
            pid = population["population_id"]
            if source in owners:
                left, right = find(pid), find(owners[source])
                parents[max(left, right)] = min(left, right)
            else:
                owners[source] = pid
    groups = {}
    for pid in parents:
        groups.setdefault(find(pid), []).append(pid)
    return sorted(sorted(group) for group in groups.values()), known


def _population_interval(
    values: dict[str, Fraction],
    validated: dict,
    components: list[list[str]],
    known: bool,
) -> dict:
    manifest = validated["manifest"]
    projected = [[pid for pid in group if pid in values] for group in components]
    projected = [group for group in projected if group]
    count = len(projected)
    result = {
        "value": None,
        "status": "undefined",
        "reason": None,
        "next_condition": None,
        "population_count": len(values),
        "outer_component_count": count,
        "scope": "conditional_component_percentile_bootstrap_mean_saved_metric",
        "simultaneous_family_coverage": "not_established",
        "resampling": None,
    }
    if count < 2:
        result.update(
            reason="insufficient_support",
            next_condition="obtain_additional_independent_outer_support",
        )
        return result
    if (
        not known
        or any(
            "independent_cluster_unit" in row["result"]["unknown_fields"]
            for row in validated["assessment"]["game_comparisons"]
        )
        or manifest["independence"]["status"] != "declared_independent_components"
    ):
        result.update(
            reason="independence_not_established",
            next_condition="supply_reviewed_source_coverage_and_conditional_component_independence",
        )
        return result
    spec = manifest["interval"]
    draws = spec["draws"]
    if spec["mode"] == "exhaustive":
        draws = 1
        for _ in range(count):
            draws *= count
            if draws * count > spec["max_index_cells"]:
                break
    if draws * count > spec["max_index_cells"]:
        result.update(
            status="not_run",
            reason="resampling_allocation_budget",
            next_condition="measure_resources_and_choose_an_explicit_new_resampling_budget",
        )
        return result
    indices = resampling.bootstrap_indices(
        count,
        draws=spec["draws"],
        seed=spec["seed"],
        mode=spec["mode"],
        max_index_cells=spec["max_index_cells"],
    )
    samples = []
    for index_row in indices:
        occurrences = [pid for index in index_row for pid in projected[int(index)]]
        statistic = _display(
            sum((values[pid] for pid in occurrences), Fraction()) / len(occurrences)
        )
        if statistic["status"] != "computed":
            result.update(
                status="numeric_failure",
                reason=statistic["reason"],
                next_condition="review_numeric_representation_for_this_setting",
            )
            return result
        samples.append(statistic["value"])
    endpoints = resampling.percentile_interval(samples, spec["confidence"])
    # Percentile interpolation uses the primitive's binary64 rounding contract.
    # A valid endpoint may round to zero, including mixed-sign subnormal samples.
    # Exact nonzero-to-zero diagnosis above applies only to replicate means.
    result.update(
        status="computed",
        value=endpoints,
        resampling={
            "mode": spec["mode"],
            "seed": spec["seed"],
            "draws": len(samples),
            "index_matrix_sha256": resampling.index_matrix_sha256(indices),
            "replicate_values": samples,
            "projected_components": projected,
        },
    )
    return result


def _panel(
    cells: list[dict],
    observations: dict,
    validated: dict,
    *,
    common: bool,
    components: list[list[str]],
    known: bool,
) -> dict:
    comparison = validated["comparison"]
    arm_ids = [a["arm_id"] for a in comparison["arms"]]
    baseline = comparison["baseline_arm_id"]
    planned = [p["population_id"] for p in validated["manifest"]["populations"]]
    eligible_cells = cells
    if common:
        eligible_cells = [
            cell
            for cell in cells
            if all(
                observations[cell["cell_id"]]["records"][arm]["finite"] is not None
                for arm in arm_ids
            )
        ]
    expected_per_population = {
        pid: {c["cell_id"] for c in eligible_cells if c["population_id"] == pid} for pid in planned
    }
    arm_values, absolute = {}, {}

    def unavailable_reason(needed, population_id=None):
        if any(
            observations[cell["cell_id"]]["records"][arm]["result"]["result_tag"]
            == "positive_infinity"
            for cell in eligible_cells
            if population_id is None or cell["population_id"] == population_id
            for arm in needed
        ):
            return "typed_infinite_metric_not_supported_by_finite_mean"
        return "insufficient_support" if common else "incomplete_registered_support"

    for arm in arm_ids:
        finite = {
            c["cell_id"]: observations[c["cell_id"]]["records"][arm]["finite"]
            for c in eligible_cells
            if observations[c["cell_id"]]["records"][arm]["finite"] is not None
        }
        nested = _nested(eligible_cells, finite)
        complete = {
            pid: value
            for pid, value in nested.items()
            if expected_per_population[pid] and expected_per_population[pid] <= finite.keys()
        }
        arm_values[arm] = complete
        all_complete = bool(planned) and set(complete) == set(planned)
        chosen = complete if common or all_complete else {}
        mean = sum(chosen.values(), Fraction()) / len(chosen) if chosen else None
        absolute[arm] = {
            **_display(mean, reason=unavailable_reason([arm])),
            "population_values": [
                {
                    "population_id": pid,
                    **_display(
                        complete.get(pid),
                        reason="no_all_arm_common_support"
                        if common
                        else unavailable_reason([arm], population_id=pid),
                    ),
                }
                for pid in planned
            ],
            "planned_populations": len(planned),
            "retained_populations": len(complete),
        }
    direction = comparison["question_signature"]["metric"]["direction"]
    sign = -1 if direction == "minimize" else 1
    contrasts = {}
    for arm in arm_ids:
        if arm == baseline:
            continue
        values = {
            pid: sign * (arm_values[arm][pid] - arm_values[baseline][pid])
            for pid in planned
            if pid in arm_values[arm] and pid in arm_values[baseline]
        }
        use = values if common or (bool(planned) and set(values) == set(planned)) else {}
        number = sum(use.values(), Fraction()) / len(use) if use else None
        contrasts[arm] = {
            **_display(number, reason=unavailable_reason([baseline, arm])),
            "population_values": [
                {
                    "population_id": pid,
                    **_display(
                        values.get(pid),
                        reason="no_all_arm_common_support"
                        if common
                        else unavailable_reason([baseline, arm], population_id=pid),
                    ),
                }
                for pid in planned
            ],
            "interval": _population_interval(use, validated, components, known),
        }
    coefficients = comparison["weights"]["arm_coefficients"]
    required_arms = [arm for arm in arm_ids if coefficients[arm] != 0]
    weighted = {}
    for pid in planned:
        if all(pid in arm_values[arm] for arm in required_arms):
            weighted[pid] = sign * sum(
                (_fraction(coefficients[arm]) * arm_values[arm][pid] for arm in required_arms),
                Fraction(),
            )
    use = weighted if common or (bool(planned) and set(weighted) == set(planned)) else {}
    number = sum(use.values(), Fraction()) / len(use) if use else None
    return {
        "scope": "all_arm_common_complete_saved_metric_contexts"
        if common
        else "all_registered_saved_metric_contexts",
        "conditional_subset": common,
        "absolute": absolute,
        "baseline_contrasts": contrasts,
        "coverage_by_arm": {
            arm: {
                "computed_finite_contexts": sum(
                    observations[c["cell_id"]]["records"][arm]["finite"] is not None
                    for c in eligible_cells
                ),
                "known_scored_support_sum": sum(
                    observations[c["cell_id"]]["records"][arm]["result"]["scored_support"]
                    for c in eligible_cells
                    if observations[c["cell_id"]]["records"][arm]["result"]["scored_support"]
                    is not None
                ),
                "unknown_scored_support_contexts": sum(
                    observations[c["cell_id"]]["records"][arm]["result"]["scored_support"] is None
                    for c in eligible_cells
                ),
                "support_scope": "summed_inner_scored_support_not_unique_population_support",
            }
            for arm in arm_ids
        },
        "declared_weighted_contrast": {
            **_display(number, reason=unavailable_reason(required_arms)),
            "population_values": [
                {
                    "population_id": pid,
                    **_display(
                        weighted.get(pid),
                        reason="no_all_arm_common_support"
                        if common
                        else unavailable_reason(required_arms, population_id=pid),
                    ),
                }
                for pid in planned
            ],
            "interval": _population_interval(use, validated, components, known),
        },
        "planned_context_count": len(cells),
        "retained_context_count": len(eligible_cells),
        "retained_cell_ids": [c["cell_id"] for c in eligible_cells],
        "planned_population_count": len(planned),
        "retained_population_count": len({c["population_id"] for c in eligible_cells}),
    }


def summarize_comparison(
    manifest: dict, *, captured_sources: dict[str, bytes], previous: dict | None = None
) -> dict:
    """Build a new versioned private/public derived artifact without I/O or refit.

    ``captured_sources`` maps content SHA256 to immutable exact bytes held by
    the authorized evaluator. Prediction bytes are opaque verified evidence;
    no native S01 prediction codec or scorer is invoked by this adapter.
    """
    validated = validate_comparison(manifest, previous=previous)
    value, comparison = validated["manifest"], validated["comparison"]
    observations, source_refs = _load_cells(validated, captured_sources)
    components, known = _components(value["populations"])
    assessment = validated["assessment"]
    registered = common = None
    if assessment["point_estimation_allowed"]:
        registered = _panel(
            value["cells"],
            observations,
            validated,
            common=False,
            components=components,
            known=known,
        )
        if comparison["missing"]["paired_auxiliary"] == "all_arm_common_complete_pairs":
            common = _panel(
                value["cells"],
                observations,
                validated,
                common=True,
                components=components,
                known=known,
            )
    raw_results = [
        {
            "cell_id": cid,
            "population_id": row["cell"]["population_id"],
            "fit_id": row["cell"]["fit_id"],
            "sample_id": row["cell"]["sample_id"],
            "query_context_id": row["cell"]["query_context_id"],
            "arms": {arm: copy.deepcopy(entry["result"]) for arm, entry in row["records"].items()},
        }
        for cid, row in observations.items()
    ]
    private = {
        "all_registered_results": raw_results,
        "populations": copy.deepcopy(value["populations"]),
        "source_components": components,
        "registered": registered,
        "common_support_auxiliary": common,
        "canonical_assessment": copy.deepcopy(assessment),
        "verified_sources": source_refs,
        "conditioning": {
            "native_metric_evaluation": "source_owner_not_recomputed",
            "aggregation": "mean_saved_metric",
            "saved_fits_samples_predictions_calibration": "fixed_not_refitted_or_recalibrated",
            "descriptor_binding": (
                "independently_declared_expected_metadata;prediction_bytes_opaque"
            ),
            "independence": copy.deepcopy(value["independence"]),
            "interval_spec": copy.deepcopy(value["interval"]),
            "source_bindings": copy.deepcopy(value["source_bindings"]),
        },
    }

    def public_panel(panel):
        if panel is None:
            return None

        def scalar(row):
            return {key: row[key] for key in ("status", "value", "reason")}

        def effect(row):
            interval = row["interval"]
            return {
                **scalar(row),
                "interval": {
                    key: interval[key]
                    for key in (
                        "status",
                        "value",
                        "reason",
                        "next_condition",
                        "population_count",
                        "outer_component_count",
                        "scope",
                        "simultaneous_family_coverage",
                    )
                },
            }

        return {
            "scope": panel["scope"],
            "conditional_subset": panel["conditional_subset"],
            "absolute": {
                arm: {
                    **scalar(row),
                    "planned_populations": row["planned_populations"],
                    "retained_populations": row["retained_populations"],
                }
                for arm, row in panel["absolute"].items()
            },
            "coverage_by_arm": copy.deepcopy(panel["coverage_by_arm"]),
            "baseline_contrasts": {
                arm: effect(row) for arm, row in panel["baseline_contrasts"].items()
            },
            "declared_weighted_contrast": effect(panel["declared_weighted_contrast"]),
            "planned_context_count": panel["planned_context_count"],
            "retained_context_count": panel["retained_context_count"],
            "planned_population_count": panel["planned_population_count"],
            "retained_population_count": panel["retained_population_count"],
        }

    public = {
        "comparison_id": comparison["comparison_id"],
        "point_estimation_allowed": assessment["point_estimation_allowed"],
        "equal_information_ranking": assessment["equal_information_ranking"],
        "independent_inference_from_canonical_metadata": assessment["independent_inference_status"],
        "canonical_reason_codes": list(assessment["reason_codes"]),
        "registered": public_panel(registered),
        "common_support_auxiliary": public_panel(common),
        "registered_result_count": len(raw_results),
        "failed_or_nonfinite_record_count": sum(
            entry["result"]["status"] != "computed" or entry["result"]["result_tag"] != "finite"
            for row in observations.values()
            for entry in row["records"].values()
        ),
        "verified_source_digests": [
            {"sha256": r["sha256"], "bytes": r["bytes"]} for r in source_refs
        ],
        "scope": (
            "mean_saved_metric_not_pooled_native_metric;"
            "conditional_intervals_not_coverage_certification"
        ),
    }
    return {
        "schema_version": REPORT_VERSION,
        "derivation_id": value["derivation_id"],
        "manifest_sha256": store.fingerprint(value),
        "comparison_contract_sha256": validated["canonical"]["contract_sha256"],
        "parent_source_refs": copy.deepcopy(source_refs),
        "source_bindings": copy.deepcopy(value["source_bindings"]),
        "private": private,
        "public": public,
    }


def _check_public(value: object) -> None:
    """Reject extra fields/types before writing any default public projection."""
    _fields(
        value,
        {
            "comparison_id",
            "point_estimation_allowed",
            "equal_information_ranking",
            "independent_inference_from_canonical_metadata",
            "canonical_reason_codes",
            "registered",
            "common_support_auxiliary",
            "registered_result_count",
            "failed_or_nonfinite_record_count",
            "verified_source_digests",
            "scope",
        },
    )
    for key in ("point_estimation_allowed", "equal_information_ranking"):
        if type(value[key]) is not bool:
            _fail("invalid_public_projection")
    for key in (
        "comparison_id",
        "independent_inference_from_canonical_metadata",
        "scope",
    ):
        _text(value[key])
    for key in ("registered_result_count", "failed_or_nonfinite_record_count"):
        if type(value[key]) is not int or value[key] < 0:
            _fail("invalid_public_projection")
    _strings(value["canonical_reason_codes"], empty=True)
    for reference in value["verified_source_digests"]:
        _fields(reference, {"sha256", "bytes"})
        _sha(reference["sha256"])
        if type(reference["bytes"]) is not int or reference["bytes"] < 0:
            _fail("invalid_public_projection")
    for panel in (value["registered"], value["common_support_auxiliary"]):
        if panel is None:
            continue
        _fields(
            panel,
            {
                "scope",
                "conditional_subset",
                "absolute",
                "coverage_by_arm",
                "baseline_contrasts",
                "declared_weighted_contrast",
                "planned_context_count",
                "retained_context_count",
                "planned_population_count",
                "retained_population_count",
            },
        )
        _text(panel["scope"])
        if type(panel["conditional_subset"]) is not bool:
            _fail("invalid_public_projection")
        for key in (
            "planned_context_count",
            "retained_context_count",
            "planned_population_count",
            "retained_population_count",
        ):
            if type(panel[key]) is not int or panel[key] < 0:
                _fail("invalid_public_projection")
        for row in panel["coverage_by_arm"].values():
            _fields(
                row,
                {
                    "computed_finite_contexts",
                    "known_scored_support_sum",
                    "unknown_scored_support_contexts",
                    "support_scope",
                },
            )
            _text(row["support_scope"])
            for key in (
                "computed_finite_contexts",
                "known_scored_support_sum",
                "unknown_scored_support_contexts",
            ):
                if type(row[key]) is not int or row[key] < 0:
                    _fail("invalid_public_projection")
        for row in panel["absolute"].values():
            _fields(
                row,
                {
                    "status",
                    "value",
                    "reason",
                    "planned_populations",
                    "retained_populations",
                },
            )
            if row["value"] is not None:
                _fraction(row["value"])
            _text(row["status"])
            if row["reason"] is not None:
                _text(row["reason"])
            for key in ("planned_populations", "retained_populations"):
                if type(row[key]) is not int or row[key] < 0:
                    _fail("invalid_public_projection")
        for row in [
            *panel["baseline_contrasts"].values(),
            panel["declared_weighted_contrast"],
        ]:
            _fields(row, {"status", "value", "reason", "interval"})
            if row["value"] is not None:
                _fraction(row["value"])
            _text(row["status"])
            if row["reason"] is not None:
                _text(row["reason"])
            interval = row["interval"]
            _fields(
                interval,
                {
                    "status",
                    "value",
                    "reason",
                    "next_condition",
                    "population_count",
                    "outer_component_count",
                    "scope",
                    "simultaneous_family_coverage",
                },
            )
            for key in ("status", "scope", "simultaneous_family_coverage"):
                _text(interval[key])
            for key in ("reason", "next_condition"):
                if interval[key] is not None:
                    _text(interval[key])
            for key in ("population_count", "outer_component_count"):
                if type(interval[key]) is not int or interval[key] < 0:
                    _fail("invalid_public_projection")
            if interval["value"] is not None:
                if type(interval["value"]) is not list or len(interval["value"]) != 2:
                    _fail("invalid_public_projection")
                for endpoint in interval["value"]:
                    _fraction(endpoint)


def write_derived_comparison(output: Path, report: dict, *, source_roots: list[Path]) -> dict:
    """Write a fresh public aggregate artifact outside every declared old run.

    Output parents must already exist. Supplied source roots are an explicit
    caller custody boundary, not an inferred list of all possible old runs.
    """
    _fields(
        report,
        {
            "schema_version",
            "derivation_id",
            "manifest_sha256",
            "comparison_contract_sha256",
            "parent_source_refs",
            "source_bindings",
            "private",
            "public",
        },
    )
    if report["schema_version"] != REPORT_VERSION:
        _fail("unsupported_report")
    _text(report["derivation_id"])
    _sha(report["manifest_sha256"])
    _sha(report["comparison_contract_sha256"])
    _fields(report["source_bindings"], {"implementation_sha256", "settings_sha256"})
    for digest in report["source_bindings"].values():
        _sha(digest)
    _check_public(report["public"])
    if type(source_roots) is not list or not source_roots:
        _fail("explicit_source_roots_required")
    output = Path(output).absolute()
    for ancestor in (output, *output.parents):
        if ancestor.is_symlink():
            _fail("symlink_output")
    destination = output.resolve()
    for root in source_roots:
        root = Path(root)
        if not root.is_dir():
            _fail("source_root_required")
        for ancestor in (root, *root.absolute().parents):
            if ancestor.is_symlink():
                _fail("symlink_source_root")
        resolved = root.resolve()
        if destination.is_relative_to(resolved) or resolved.is_relative_to(destination):
            _fail("source_output_overlap")
    content = store.json_bytes(
        {
            key: copy.deepcopy(report[key])
            for key in (
                "schema_version",
                "derivation_id",
                "manifest_sha256",
                "comparison_contract_sha256",
                "source_bindings",
                "public",
            )
        }
    )
    if not output.parent.is_dir():
        _fail("existing_output_parent_required")
    try:
        descriptor = os.open(output, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    except FileExistsError:
        _fail("output_already_exists")
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
    except BaseException:
        output.unlink(missing_ok=True)
        raise
    return {
        "schema_version": REPORT_VERSION,
        "sha256": hashlib.sha256(content).hexdigest(),
        "bytes": len(content),
    }
