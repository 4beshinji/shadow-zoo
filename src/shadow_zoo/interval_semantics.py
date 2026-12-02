"""Explicit metadata for existing intervals; no interval estimation kernels.

These declarations describe a read-only export. References and assumptions are
recorded, never verified as population independence or coverage guarantees here.
"""

from __future__ import annotations

import copy
import math

SCHEMA_VERSION = "shadow-zoo-interval-semantics-v1"
QUERY_ASSUMPTIONS = frozenset({"fixed_finite_census", "iid_bernoulli_model", "unknown"})


def _query_assumptions(value: str) -> dict:
    if not isinstance(value, str) or value not in QUERY_ASSUMPTIONS:
        raise ValueError("Explicit query sampling assumption required")
    return {
        "declaration": value,
        "verified_here": False,
        "wilson_interpretation": (
            "reference_interval_for_fixed_finite_queries"
            if value == "fixed_finite_census"
            else "conditional_binomial_model_interval_if_iid_assumption_holds"
            if value == "iid_bernoulli_model"
            else "query_sampling_model_not_established"
        ),
        "independence_from_query_ids_alone": False,
    }


def _confidence(value: float) -> None:
    if type(value) not in (int, float) or not 0 < value < 1:
        raise ValueError("Confidence must be finite and strictly between zero and one")


def _interval(value: list[float] | None) -> list[float] | None:
    if value is None:
        return None
    if (
        not isinstance(value, list)
        or len(value) != 2
        or any(type(v) is not float or not math.isfinite(v) for v in value)
        or value[0] > value[1]
    ):
        raise ValueError("Existing interval must contain two ordered finite float endpoints")
    return list(value)


def _population_evidence(reference: dict | None) -> dict | None:
    if reference is None:
        return None
    if (
        not isinstance(reference, dict)
        or set(reference) != {"path", "sha256", "bytes"}
        or not isinstance(reference["path"], str)
        or not reference["path"]
        or not isinstance(reference["sha256"], str)
        or len(reference["sha256"]) != 64
        or any(c not in "0123456789abcdef" for c in reference["sha256"])
        or type(reference["bytes"]) is not int
        or reference["bytes"] < 0
    ):
        raise ValueError("Population evidence must be an explicit path/hash/bytes reference")
    return copy.deepcopy(reference)


def rate_metadata(
    interval: list[float] | None,
    *,
    positives: int,
    support: int,
    confidence: float,
    query_assumption: str,
    release: dict,
    threshold: dict,
) -> dict:
    """Describe an already-computed conditional Wilson interval without re-estimating it."""
    _confidence(confidence)
    if type(support) is not int or type(positives) is not int or not 0 <= positives <= support:
        raise ValueError("Nonnegative integer query counts with positives <= support required")
    value = _interval(interval)
    if (support == 0) != (value is None):
        raise ValueError("Zero query support and unavailable Wilson interval must agree")
    return {
        "schema_version": SCHEMA_VERSION,
        "method": "conditional_wilson",
        "interval": value,
        "confidence": confidence,
        "confidence_interpretation": "nominal_model_level_not_verified_coverage",
        "conditioned_on": {
            "release": copy.deepcopy(release),
            "threshold": copy.deepcopy(threshold),
            "fitted_attack_and_calibration": "fixed_as_reported",
        },
        "resampling_unit": None,
        "cluster_count": None,
        "declared_population_ids": [],
        "population_independence_evidence_ref": None,
        "population_independence_verified_here": False,
        "query_support": support,
        "query_positives": positives,
        "query_sampling_assumptions": _query_assumptions(query_assumption),
        "included_uncertainty": (
            ["binomial_query_sampling_under_declared_model_only"]
            if query_assumption == "iid_bernoulli_model" else []
        ),
        "model_uncertainty_if_assumptions_hold": ["binomial_query_sampling"],
        "excluded_uncertainty": [
            "threshold_reestimation", "attack_refitting", "release_regeneration",
            "population_resampling", "population_independence_establishment",
        ],
        "reason_code": "insufficient_support" if support == 0 else "conditional_reference_interval",
        "reason_detail": (
            "zero_query_support" if support == 0 else "interpretation_requires_query_assumptions"
        ),
        "formal_privacy_or_unknown_population_guarantee": False,
    }


def population_metadata(
    interval: list[float] | None,
    *,
    confidence: float,
    minimum_clusters: int,
    maximum_interval_width: float,
    population_ids: list[str],
    observed_releases: list[dict],
    query_assumption: str,
    independence_evidence_ref: dict | None = None,
) -> dict:
    """Describe bootstrap of equal-weight observed population mean contrasts.

    Observed releases are fixed. Their realized noise can contribute to the
    observed population deltas; no separate inner resampling/decomposition occurs.
    """
    _confidence(confidence)
    if type(minimum_clusters) is not int or minimum_clusters < 1:
        raise ValueError("Positive minimum cluster count required")
    if type(maximum_interval_width) not in (int, float) or not 0 < maximum_interval_width <= 2:
        raise ValueError("Positive finite maximum interval width of at most two required")
    if (
        not isinstance(population_ids, list)
        or any(not isinstance(p, str) or not p for p in population_ids)
        or len(set(population_ids)) != len(population_ids)
    ):
        raise ValueError("Distinct declared population identities required")
    value = _interval(interval)
    count = len(population_ids)
    if (
        not isinstance(observed_releases, list)
        or any(
            not isinstance(row, dict)
            or set(row) != {"world", "population", "arm", "threshold"}
            or row["population"] not in population_ids
            or any(not isinstance(row[k], str) or not row[k] for k in ("world", "arm"))
            for row in observed_releases
        )
        or {row["population"] for row in observed_releases} != set(population_ids)
    ):
        raise ValueError("Observed rows must retain declared world/population/arm/threshold")
    if count < 2 and value is not None:
        raise ValueError("Population interval requires at least two declared clusters")
    supported = count >= minimum_clusters and value is not None
    precise = value[1] - value[0] <= maximum_interval_width if supported else None
    reason = (
        "insufficient_support" if not supported
        else "insufficient_precision" if not precise
        else "sufficient_support_and_precision"
    )
    return {
        "schema_version": SCHEMA_VERSION,
        "method": "paired_population_percentile_bootstrap",
        "interval": value,
        "confidence": confidence,
        "confidence_interpretation": "nominal_percentile_level_not_verified_coverage",
        "conditioned_on": {
            "release": "fixed_observed_release_collection_and_per_population_means",
            "observed_releases": copy.deepcopy(observed_releases),
            "threshold": "fixed_as_reported_for_each_release_and_arm",
            "fitted_attack_and_calibration": "fixed_as_reported",
        },
        "resampling_unit": "declared_population_mean_contrast",
        "cluster_count": count,
        "declared_population_ids": list(population_ids),
        "population_independence_evidence_ref": _population_evidence(independence_evidence_ref),
        "population_independence_verified_here": False,
        "population_independence_status": "not_established_by_declared_population_ids",
        "population_weighting": "equal_population_means",
        "within_population_weighting": "equal_observed_release_incidence",
        "observed_release_counts_by_population_and_arm": {
            p: {
                arm: sum(row["population"] == p and row["arm"] == arm for row in observed_releases)
                for arm in sorted({row["arm"] for row in observed_releases})
            }
            for p in population_ids
        },
        "query_sampling_assumptions": _query_assumptions(query_assumption),
        "included_uncertainty": ["variation_across_observed_population_mean_contrasts"],
        "realized_release_noise_may_contribute_to_observed_population_variation": True,
        "release_noise_component_separately_estimated": False,
        "excluded_uncertainty": [
            "threshold_reestimation", "attack_refitting", "inner_population_release_regeneration",
            "nested_population_release_variance_decomposition",
            "population_independence_establishment",
        ],
        "minimum_clusters": minimum_clusters,
        "maximum_interval_width": maximum_interval_width,
        "support_sufficient": supported,
        "precision_sufficient": precise,
        "reason_code": reason,
        "formal_privacy_or_unknown_population_guarantee": False,
    }


def partition_metadata(*, fold_count: int, query_assumption: str) -> dict:
    """Map the legacy AIA null reason without treating folds as population draws."""
    if type(fold_count) is not int or fold_count < 0:
        raise ValueError("Nonnegative record partition count required")
    return {
        "schema_version": SCHEMA_VERSION,
        "method": "unavailable_record_partitions",
        "interval": None,
        "confidence": None,
        "conditioned_on": {
            "release": "fixed_reported_predictions",
            "threshold": "not_applicable_legacy_attribute_loss_selection",
            "fitted_attack_and_calibration": "fixed_as_reported",
        },
        "resampling_unit": None,
        "cluster_count": None,
        "declared_population_ids": [],
        "population_independence_evidence_ref": None,
        "population_independence_verified_here": False,
        "record_partition_count": fold_count,
        "query_sampling_assumptions": _query_assumptions(query_assumption),
        "included_uncertainty": [],
        "excluded_uncertainty": ["independent_population_sampling", "release_regeneration"],
        "reason_code": "insufficient_support",
        "reason_detail": "record_partitions_not_independent_populations",
        "formal_privacy_or_unknown_population_guarantee": False,
    }
