"""Opt-in evaluator statistics conditional on fixed fitted models/calibration.

This Zoo-original estimator adaptation operates on matched release summaries.
It neither refits nor resamples queries, persons, releases or calibration. All
IDs, labels and detailed receipts stay in the private projection.
"""

from __future__ import annotations

import copy
import hashlib
import math
import re
from pathlib import Path

import numpy as np

from . import artifacts as store
from .inference_contracts import InferenceContract
from .methods.common import resampling as rs

VERSION = "shadow-zoo-paired-population-v1"
_SHA = re.compile(r"[0-9a-f]{64}\Z")
_ROW_FIELDS = {
    "population",
    "world_id",
    "release_id",
    "occurrence_id",
    "arm",
    "query_ids",
    "metrics",
}


def _text(value: object) -> None:
    if type(value) is not str or not value.strip():
        raise ValueError("Nonblank identity required")


def _ref(value: object) -> tuple[str, str, str]:
    if type(value) is not dict or set(value) != {"kind", "namespace", "id"}:
        raise ValueError("Explicit kind/namespace/id reference required")
    for item in value.values():
        _text(item)
    return value["kind"], value["namespace"], value["id"]


def _labels(values: object, name: str) -> list[str]:
    if type(values) is not list or not values:
        raise ValueError(f"Explicit nonempty {name} list required")
    for value in values:
        _text(value)
    if len(set(values)) != len(values):
        raise ValueError(f"Repeated {name}")
    return sorted(values)


def _condition(value: dict, nodes: dict, observations: list[dict]) -> dict:
    if type(value) is not dict or set(value) != {"fit_model_hashes", "calibration_seal"}:
        raise ValueError("Explicit fixed fit hashes and calibration seal required")
    hashes = value["fit_model_hashes"]
    if (
        type(hashes) is not list
        or any(type(h) is not str for h in hashes)
        or len(set(hashes)) != len(hashes)
    ):
        raise ValueError("Explicit unique fit model hash list required")
    for digest in hashes:
        if type(digest) is not str or not _SHA.fullmatch(digest):
            raise ValueError("Full lowercase model SHA256 required")
    required = set()
    for row in observations:
        if not row["units"]["fit"]:
            raise ValueError("Confirmation generator fit is unknown")
        for kind in ("fit", "attack_fit"):
            for ref in row["units"][kind]:
                digest = nodes[_ref(ref)]["definition_sha256"]
                if digest is None:
                    raise ValueError("Fixed fit model content hash is unknown")
                required.add(digest)
    if set(hashes) != required:
        raise ValueError("Fixed model hashes differ from confirmation fit ancestry")
    seal = value["calibration_seal"]
    if type(seal) is not dict or set(seal) != {"path", "sha256", "bytes"}:
        raise ValueError("Explicit calibration seal artifact reference required")
    _text(seal["path"])
    if (
        Path(seal["path"]).is_absolute()
        or ".." in Path(seal["path"]).parts
        or "\\" in seal["path"]
        or type(seal["sha256"]) is not str
        or not _SHA.fullmatch(seal["sha256"])
        or type(seal["bytes"]) is not int
        or seal["bytes"] < 0
    ):
        raise ValueError("Invalid calibration seal artifact reference")
    return {"fit_model_hashes": sorted(hashes), "calibration_seal": copy.deepcopy(seal)}


def paired_population_interval(
    rows: list[dict],
    *,
    contract: InferenceContract,
    arms: list[str],
    metrics: list[str],
    baseline_arm: str,
    conditional_on: dict,
    seed: int = 0,
    draws: int = 2000,
    confidence: float = 0.95,
    mode: str = "random",
    max_index_cells: int = 2_000_000,
) -> dict:
    """Return private receipts/distributions and an allowlisted public summary.

    The owner supplies content-bound fixed-condition anchors; this pure function
    does not open or authenticate their files. Use the sealed-input verifier
    before invoking it. Declared population IDs do not establish independence.
    """
    if not isinstance(contract, InferenceContract):
        raise ValueError("Validated evaluator InferenceContract required")
    arms, metrics = _labels(arms, "arms"), _labels(metrics, "metrics")
    if type(baseline_arm) is not str or baseline_arm not in arms:
        raise ValueError("Baseline must be a declared arm")
    rs.percentile_interval([0.0], confidence)
    if type(rows) is not list:
        raise ValueError("Explicit release summary list required")
    value = contract.as_dict()
    nodes = {_ref(node["key"]): node for node in value["nodes"]}
    observations = [o for o in value["observations"] if o["role"] == "confirmation"]
    worlds = {}
    for observation in observations:
        world = observation["world_id"]
        pop = observation["units"]["population"]
        if len(pop) != 1:
            raise ValueError("One known population per confirmation query required")
        entry = worlds.setdefault(world, {"population": pop[0], "queries": []})
        if entry["population"] != pop[0]:
            raise ValueError("World population identity differs")
        entry["queries"].append(observation["units"]["query"][0])
    conditioned = _condition(conditional_on, nodes, observations)
    seen, groups, base_payloads, world_releases = set(), {}, {}, {}
    for row in rows:
        if type(row) is not dict or set(row) != _ROW_FIELDS:
            raise ValueError("Unexpected or missing release summary fields")
        for name in ("world_id", "release_id", "occurrence_id", "arm"):
            _text(row[name])
        population = _ref(row["population"])
        if population[0] != "population" or population not in nodes:
            raise ValueError("Unknown population identity")
        world = worlds.get(row["world_id"])
        if type(row["query_ids"]) is not list:
            raise ValueError("Ordered query reference list required")
        for query in row["query_ids"]:
            _ref(query)
        if (
            world is None
            or row["population"] != world["population"]
            or row["query_ids"] != world["queries"]
        ):
            raise ValueError("Role/population/ordered query correspondence differs from contract")
        if (
            row["arm"] not in arms
            or type(row["metrics"]) is not dict
            or set(row["metrics"]) != set(metrics)
        ):
            raise ValueError("Arm or metric roster differs")
        for number in row["metrics"].values():
            try:
                valid = type(number) in (float, int) and math.isfinite(number)
            except OverflowError:
                valid = False
            if not valid:
                raise ValueError("Finite native numeric metric values required")
        release = population, row["release_id"]
        key = *release, row["occurrence_id"], row["arm"]
        if key in seen:
            raise ValueError("Duplicate population/release/occurrence/arm")
        seen.add(key)
        if row["world_id"] in world_releases and world_releases[row["world_id"]] != release:
            raise ValueError("One world cannot be relabelled as multiple releases")
        world_releases[row["world_id"]] = release
        payload = {k: v for k, v in row.items() if k != "occurrence_id"}
        base_key = *release, row["arm"]
        if base_key in base_payloads and base_payloads[base_key] != payload:
            raise ValueError("Repeated release occurrence differs from original values/identity")
        base_payloads[base_key] = copy.deepcopy(payload)
        occurrence = groups.setdefault(population, {}).setdefault(row["release_id"], {})
        occurrence.setdefault(row["occurrence_id"], {})[row["arm"]] = row
    if set(world_releases) != set(worlds):
        raise ValueError("Confirmation world coverage differs")
    for releases in groups.values():
        occurrence_sets = []
        for occurrences in releases.values():
            occurrence_sets.append(set(occurrences))
            for matched in occurrences.values():
                if set(matched) != set(arms) or len({r["world_id"] for r in matched.values()}) != 1:
                    raise ValueError("Incomplete arm pairing or mismatched release world")
        if any(s != occurrence_sets[0] for s in occurrence_sets):
            raise ValueError(
                "Explicit replication must cover every release equally within population"
            )
    cluster_order = sorted(groups)
    result, population_values = [], []
    prepared = []
    for arm in arms:
        for metric in metrics:
            differences, values = [], []
            for population in cluster_order:
                releases = sorted(groups[population])
                a = [
                    float(base_payloads[(population, release, arm)]["metrics"][metric])
                    for release in releases
                ]
                b = [
                    float(base_payloads[(population, release, baseline_arm)]["metrics"][metric])
                    for release in releases
                ]
                mean_a, mean_b = rs.finite_mean(a), rs.finite_mean(b)
                difference = mean_a - mean_b
                if not math.isfinite(difference):
                    raise ValueError("Nonfinite population contrast")
                values.append(mean_a)
                differences.append(difference)
            prepared.append((arm, metric, values, differences))
    indices = rs.bootstrap_indices(
        len(cluster_order), draws=draws, seed=seed, mode=mode, max_index_cells=max_index_cells
    )
    for arm, metric, values, differences in prepared:
        boot = [rs.finite_mean([differences[int(i)] for i in index]) for index in indices]
        interval = rs.percentile_interval(boot, confidence) if len(cluster_order) >= 2 else None
        degenerate = interval is not None and interval[0] == interval[1]
        entry = {
            "arm": arm,
            "metric": metric,
            "mean": rs.finite_mean(values) if values else None,
            "paired_minus_baseline": rs.finite_mean(differences) if differences else None,
            "interval": interval,
            "bootstrap_distribution": boot,
            "state": "no_observations"
            if not values
            else "insufficient_support"
            if len(cluster_order) < 2
            else "degenerate_diagnostic"
            if degenerate
            else "diagnostic",
            "degenerate_diagnostic": degenerate,
        }
        result.append(entry)
        population_values.append({"arm": arm, "metric": metric, "differences": differences})
    # This receipt is private: cluster/arm/metric IDs and seal paths can identify owners.
    receipt = {
        "schema_version": VERSION,
        "analysis_id": value["analysis_id"],
        "contract_sha256": contract.sha256,
        "rows_sha256": store.fingerprint(rows),
        "arm_order": arms,
        "metric_order": metrics,
        "baseline_arm": baseline_arm,
        "cluster_order": [dict(zip(("kind", "namespace", "id"), p)) for p in cluster_order],
        "cluster_count": len(cluster_order),
        "release_count": sum(map(len, groups.values())),
        "release_occurrence_count": sum(len(o) for r in groups.values() for o in r.values()),
        "mode": mode,
        "seed": seed,
        "requested_draws": draws,
        "draw_count": len(indices),
        "index_matrix_sha256": rs.index_matrix_sha256(indices),
        "index_shape": list(indices.shape),
        "index_encoding": "zoo-index-v1:shape:<i8:C",
        "confidence": float(confidence),
        "quantile_method": "linear",
        "resampling_unit": "declared_population",
        "resample_levels": ["population"],
        "within_population": "equal_unique_release_mean",
        "population_weight": "equal",
        "estimand": "equal_population_mean_of_release_mean_difference",
        "declared_estimand_sha256": store.fingerprint(value["estimand"]),
        "sampling_frame_sha256": store.fingerprint(value["target_law"]),
        "hierarchy": ["population", "release", "query"],
        "pairing": "population_release_occurrence_arm_ordered_queries",
        "contract_unknown_units": sorted(
            {kind for o in observations for kind, refs in o["units"].items() if not refs}
        ),
        "invalid_policy": "reject_before_resampling",
        "conditional_on": conditioned,
        "conditional_on_sha256": store.fingerprint(conditioned),
        "calibration_scope": "fixed_sealed_thresholds_no_recalibration",
        "fit_scope": "fixed_fitted_models_no_refit",
        "rng": "numpy.PCG64",
        "numpy_version": np.__version__,
        "independence_evidence_state": value["independence_evidence"]["state"],
        "population_confirmation": "not_established",
        "interval_interpretation": "conditional_percentile_diagnostic",
        "anchor_verification": "owner_declared_references_not_file_verification",
        "source_sha256": {
            "inference_statistics": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "resampling": hashlib.sha256(Path(rs.__file__).read_bytes()).hexdigest(),
        },
    }
    public_results = []
    for entry in result:
        public_results.append(
            {
                "arm_sha256": store.fingerprint(entry["arm"]),
                "metric_sha256": store.fingerprint(entry["metric"]),
                **{
                    key: copy.deepcopy(entry[key])
                    for key in (
                        "mean",
                        "paired_minus_baseline",
                        "interval",
                        "state",
                        "degenerate_diagnostic",
                    )
                },
            }
        )
    return {
        "private": {
            "receipt": receipt,
            "index_matrix": indices.tolist(),
            "population_differences": population_values,
            "results": result,
        },
        "public": {
            "schema_version": VERSION,
            "analysis_id": value["analysis_id"],
            "contract_sha256": contract.sha256,
            "receipt_sha256": store.fingerprint(receipt),
            "cluster_count": len(cluster_order),
            "release_count": receipt["release_count"],
            "draw_count": len(indices),
            "index_matrix_sha256": receipt["index_matrix_sha256"],
            "conditional_on_sha256": receipt["conditional_on_sha256"],
            "confidence": float(confidence),
            "quantile_method": "linear",
            "resampling_unit": "declared_population",
            "population_confirmation": "not_established",
            "interval_interpretation": "conditional_percentile_diagnostic",
            "results": public_results,
        },
    }


AUC_VERSION = "shadow-zoo-auc-aggregation-v1"
_AUC_ESTIMANDS = {"release_macro", "population_macro", "corpus_macro", "explicit_pool"}


def _auc_identity(value: object) -> bool:
    return (
        type(value) is str
        and bool(value.strip())
        and value.strip().casefold() not in {"unknown", "unverified", "unspecified"}
    )


def _auc_fingerprint(value: object) -> str | None:
    try:
        return store.fingerprint(value)
    except (ValueError, TypeError, OverflowError):
        return None


def aggregate_auc(
    rows: list[dict],
    *,
    analysis_id: str,
    estimand: str,
    corpus_map: dict[str, str],
    weights: dict[str, int | float] | None = None,
) -> dict:
    """Evaluate one arm's explicitly declared AUC estimand, without fitting.

    Summaries suffice for macros. Pool requires aligned raw query incidences and
    equal *declared* game/scale IDs, which do not authenticate scale validity.
    Invalid data return a fixed refusal reason; no row or unknown is omitted.
    """
    from fractions import Fraction

    from .methods.common import auc_aggregation as kernel

    source = {
        "inference_statistics": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "auc_aggregation": hashlib.sha256(Path(kernel.__file__).read_bytes()).hexdigest(),
    }
    result = {
        "schema_version": AUC_VERSION,
        "analysis_id": analysis_id if type(analysis_id) is str else None,
        "estimand": estimand if type(estimand) is str and estimand in _AUC_ESTIMANDS else None,
        "status": "rejected",
        "reason": None,
        "auc": None,
        "counts": {},
        "input_rows_sha256": _auc_fingerprint(rows),
        "source_sha256": source,
        "identity_authentication": "not_established",
        "score_scale_validity": "owner_declaration_not_authenticated",
        "population_confirmation": "not_established",
    }
    try:
        if not _auc_identity(analysis_id):
            raise kernel.AggregationError("invalid_analysis_id")
        if type(estimand) is not str or estimand not in _AUC_ESTIMANDS:
            raise kernel.AggregationError("unknown_estimand")
        if type(rows) is not list or not rows:
            raise kernel.AggregationError("empty_or_missing_releases")
        if type(corpus_map) is not dict or not all(
            _auc_identity(k) and _auc_identity(v) for k, v in corpus_map.items()
        ):
            raise kernel.AggregationError("invalid_corpus_map")
        canonical, datasets = {}, set()
        fields = {"release_id", "population_id", "dataset_id", "auc", "raw"}
        raw_fields = {
            "query_ids",
            "score_query_ids",
            "labels",
            "scores",
            "game_id",
            "score_scale_id",
            "score_direction",
        }
        for original in rows:
            if type(original) is not dict or set(original) != fields:
                raise kernel.AggregationError("invalid_release_schema")
            row = copy.deepcopy(original)
            if not all(
                _auc_identity(row[k]) for k in ("release_id", "population_id", "dataset_id")
            ):
                raise kernel.AggregationError("unknown_release_identity")
            dataset = row["dataset_id"]
            datasets.add(dataset)
            if dataset not in corpus_map:
                raise kernel.AggregationError("missing_corpus_mapping")
            if row["auc"] is not None:
                kernel.numeric(row["auc"], "invalid_auc")
                if not 0 <= row["auc"] <= 1:
                    raise kernel.AggregationError("invalid_auc")
            raw = row["raw"]
            pair = None
            consistency = {"status": "raw_not_supplied"}
            if raw is not None:
                if type(raw) is not dict or set(raw) != raw_fields:
                    raise kernel.AggregationError("incomplete_raw_fields")
                queries, score_queries = raw["query_ids"], raw["score_query_ids"]
                if (
                    type(queries) is not list
                    or not queries
                    or not all(_auc_identity(q) for q in queries)
                    or len(set(queries)) != len(queries)
                ):
                    raise kernel.AggregationError("invalid_query_roster")
                if type(score_queries) is not list or score_queries != queries:
                    raise kernel.AggregationError("ordered_query_alignment_mismatch")
                if type(raw["labels"]) is not list or len(queries) != len(raw["labels"]):
                    raise kernel.AggregationError("raw_length_mismatch")
                if raw["score_direction"] != "higher_is_positive":
                    raise kernel.AggregationError("unknown_or_unsupported_score_direction")
                pair = kernel.pair_count_auc(raw["labels"], raw["scores"])
                consistency = kernel.summary_consistency(row["auc"], pair["auc"])
            payload = {k: v for k, v in row.items() if k != "dataset_id"}
            release = row["release_id"]
            if release in canonical:
                old = canonical[release]
                if dataset in old["datasets"]:
                    raise kernel.AggregationError("duplicate_release_dataset")
                if old["payload"] != payload or old["corpus_id"] != corpus_map[dataset]:
                    raise kernel.AggregationError("conflicting_release_alias")
                old["datasets"].append(dataset)
            else:
                canonical[release] = {
                    "payload": payload,
                    "datasets": [dataset],
                    "corpus_id": corpus_map[dataset],
                    "pair": pair,
                    "summary_raw_consistency": consistency,
                }
        if set(corpus_map) != datasets:
            raise kernel.AggregationError("corpus_map_roster_mismatch")
        releases = sorted(canonical)
        populations = sorted({v["payload"]["population_id"] for v in canonical.values()})
        corpora = sorted({v["corpus_id"] for v in canonical.values()})
        result["counts"] = {
            "input_release_rows": len(rows),
            "unique_releases": len(releases),
            "dataset_ids": len(datasets),
            "corpora": len(corpora),
            "populations": len(populations),
            "coalesced_alias_rows": len(rows) - len(releases),
        }
        result["corpus_map"] = copy.deepcopy(corpus_map)
        result["release_details"] = [
            {
                "release_id": r,
                "population_id": canonical[r]["payload"]["population_id"],
                "dataset_ids": sorted(canonical[r]["datasets"]),
                "corpus_id": canonical[r]["corpus_id"],
                "summary_auc": canonical[r]["payload"]["auc"],
                "pair_counts": canonical[r]["pair"],
                "summary_raw_consistency": canonical[r]["summary_raw_consistency"],
            }
            for r in releases
        ]
        if estimand == "explicit_pool":
            raw_rows = [canonical[r]["payload"]["raw"] for r in releases]
            if any(raw is None for raw in raw_rows):
                raise kernel.AggregationError("pool_requires_raw_scores")
            if not all(_auc_identity(raw["game_id"]) for raw in raw_rows):
                raise kernel.AggregationError("unknown_pool_game")
            if len({raw["game_id"] for raw in raw_rows}) != 1:
                raise kernel.AggregationError("mixed_pool_games")
            if not all(_auc_identity(raw["score_scale_id"]) for raw in raw_rows):
                raise kernel.AggregationError("unknown_pool_score_scale")
            if len({raw["score_scale_id"] for raw in raw_rows}) != 1:
                raise kernel.AggregationError("mixed_pool_score_scales")
            outer, receipt = kernel.normalized_weights(
                releases,
                {r: len(raw["labels"]) for r, raw in zip(releases, raw_rows, strict=True)}
                if weights is None
                else weights,
            )
            receipt["provided_weights"] = weights is not None
            receipt["default_rule"] = "one_per_query_incidence" if weights is None else None
            query_weights, labels, scores = [], [], []
            for raw, mass in zip(raw_rows, outer, strict=True):
                labels.extend(raw["labels"])
                scores.extend(raw["scores"])
                query_weights.extend(
                    [Fraction(1) if weights is None else mass / len(raw["labels"])]
                    * len(raw["labels"])
                )
            pair = kernel.pair_count_auc(labels, scores, weights=query_weights)
            result["weights"] = receipt
            result["weight_unit"] = "query_incidence" if weights is None else "release_mixture_mass"
            result["pool_pair_counts"] = pair
            result["counts"]["query_incidences"] = len(labels)
            if pair["auc"] is None:
                raise kernel.AggregationError(pair["reason"])
            result["auc"] = pair["auc"]
            result["pool_declarations"] = {
                "game_id": raw_rows[0]["game_id"],
                "score_scale_id": raw_rows[0]["score_scale_id"],
                "score_direction": "higher_is_positive",
            }
        else:
            if any(canonical[r]["payload"]["auc"] is None for r in releases):
                raise kernel.AggregationError("missing_release_auc")
            grouped = {}
            for release in releases:
                item = canonical[release]
                unit = (
                    release
                    if estimand == "release_macro"
                    else item["payload"]["population_id"]
                    if estimand == "population_macro"
                    else item["corpus_id"]
                )
                grouped.setdefault(unit, []).append(release)
            units = sorted(grouped)
            outer, receipt = kernel.normalized_weights(units, weights)
            unit_exact = [
                kernel.weighted_mean_exact(
                    [canonical[r]["payload"]["auc"] for r in grouped[unit]],
                    [Fraction(1, len(grouped[unit])) for _ in grouped[unit]],
                )
                for unit in units
            ]
            result["auc"] = float(kernel.weighted_mean_exact(unit_exact, outer))
            unit_values = [float(value) for value in unit_exact]
            result["weights"] = receipt
            result["weight_unit"] = estimand.removesuffix("_macro")
            result["macro_units"] = [
                {
                    "id": unit,
                    "release_count": len(grouped[unit]),
                    "release_ids": grouped[unit],
                    "auc": value,
                    "within_release_weight": {"numerator": 1, "denominator": len(grouped[unit])},
                }
                for unit, value in zip(units, unit_values, strict=True)
            ]
        result["status"] = "complete"
    except kernel.AggregationError as error:
        result["reason"] = str(error)
        result["auc"] = None
    public = {
        k: copy.deepcopy(result[k])
        for k in (
            "schema_version",
            "estimand",
            "status",
            "reason",
            "auc",
            "counts",
            "identity_authentication",
            "score_scale_validity",
            "population_confirmation",
        )
    }
    public["analysis_id_sha256"] = _auc_fingerprint(analysis_id)
    public["weights_sha256"] = _auc_fingerprint(result.get("weights"))
    public["private_sha256"] = _auc_fingerprint(result)
    return {"private": copy.deepcopy(result), "public": public}


# B05: zero-event arithmetic facades; trial independence belongs to the caller.
def zero_fp_upper(fp_count: int, n: int, alpha: float) -> float:
    """One-sided zero-FP endpoint with an explicit one-tail alpha.

    Counts accept non-boolean Integral values. Probabilities accept actual open
    Real values only when losslessly representable as binary64; other valid
    Real values raise BinomialNumericalError. This does not certify independence.
    """
    from .methods.common.binomial_inputs import zero_fp_upper as implementation

    return implementation(fp_count, n, alpha)


def required_zero_fp_support(q: float, alpha: float) -> int:
    """Least independent-trial denominator for the declared zero-FP target.

    The returned count is an arithmetic requirement under the Bernoulli model,
    not an assertion that observed rows constitute that many independent trials.
    Invalid domains raise BinomialInputError; representational or certification
    failures raise BinomialNumericalError, both from methods.common.binomial.
    """
    from .methods.common.binomial_inputs import required_zero_fp_support as implementation

    return implementation(q, alpha)
