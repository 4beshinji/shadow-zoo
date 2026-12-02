"""Pure person-copy statistics for the Zoo-original M09 hierarchical design.

This module validates numerical correspondence; it neither opens evidence files
nor authenticates physical independence. ``available`` independence is a caller
assumption whose evidence must be verified by the owning evaluator.
"""

from __future__ import annotations

import json
import math
from collections import Counter, defaultdict
from fractions import Fraction

import numpy as np

from . import hierarchical_resampling as sampler
from .resampling import finite_mean, percentile_interval

SCHEMA_VERSION = "shadow-zoo-group-uncertainty-v2"
_LEVELS = ("facility", "household", "person", "record")
_SETTINGS = {f"{s}-{w}-{c}" for s in ("C", "H", "FH", "FP") for w in "PF" for c in "KR"}
_OBS_FIELDS = {
    "world_id",
    "release_id",
    "seed_id",
    "arm",
    "query_ids",
    "levels",
    "labels",
    "rare",
    "values",
    "targets",
    "threshold",
}
_CAL_FIELDS = {
    "for_release_id",
    "for_seed_id",
    "arm",
    "calibration_id",
    "query_ids",
    "levels",
    "labels",
    "rare",
    "values",
}
_SPEC_FIELDS = {
    "task",
    "numeric",
    "settings",
    "metrics",
    "roles",
    "contrasts",
    "arms",
    "rare_rule",
    "score_aggregation",
    "score_unit",
    "confidence",
    "bootstrap_seed",
    "bootstrap_draws",
    "mode",
    "max_index_cells",
    "interval_method",
    "quantile_method",
    "invalid_replicate_policy",
    "target_fpr",
    "calibration_rule",
    "independence",
}


def _string(value: object, name: str) -> str:
    if type(value) is not str or not value.strip():
        raise ValueError(f"{name} must be a native nonblank string")
    return value


def _number(value: object, name: str) -> int | float:
    if type(value) not in (int, float):
        raise ValueError(f"{name} must be a native finite number")
    try:
        finite = math.isfinite(value)
    except OverflowError:
        finite = False
    if not finite:
        raise ValueError(f"{name} must be a native finite number")
    return value


def _names(value: object, name: str, allowed: set | None = None) -> list:
    if type(value) is not list or not value:
        raise ValueError(f"{name} must be a nonempty native list")
    for item in value:
        _string(item, name)
    if len(set(value)) != len(value) or (allowed is not None and not set(value) <= allowed):
        raise ValueError(f"Invalid or duplicate {name}")
    return value


def _validate_spec(spec: dict) -> None:
    if type(spec) is not dict or set(spec) != _SPEC_FIELDS:
        raise ValueError("spec fields must exactly match the pure API")
    if spec["task"] not in ("mia", "aia") or type(spec["numeric"]) is not bool:
        raise ValueError("Invalid task or numeric declaration")
    _names(spec["settings"], "settings", _SETTINGS)
    _names(spec["arms"], "arms")
    mia = spec["task"] == "mia"
    metrics = (
        {"auc", "tpr", "fpr"}
        if mia
        else ({"mae", "rmse"} if spec["numeric"] else {"accuracy", "error"})
    )
    roles = {"all", "rare"} if mia else {"member", "nonmember", "rare_member", "rare_nonmember"}
    _names(spec["metrics"], "metrics", metrics)
    _names(spec["roles"], "roles", roles)
    if type(spec["contrasts"]) is not list or not spec["contrasts"]:
        raise ValueError("Nonempty contrasts required")
    ids = []
    for contrast in spec["contrasts"]:
        if type(contrast) is not dict or set(contrast) != {"id", "arms"}:
            raise ValueError("Invalid contrast fields")
        ids.append(_string(contrast["id"], "contrast id"))
        if type(contrast["arms"]) is not list or not contrast["arms"]:
            raise ValueError("Nonempty contrast arms required")
        arms = []
        for term in contrast["arms"]:
            if type(term) is not dict or set(term) != {"arm", "coefficient"}:
                raise ValueError("Invalid contrast term")
            arms.append(_string(term["arm"], "contrast arm"))
            _number(term["coefficient"], "contrast coefficient")
        if len(set(arms)) != len(arms) or not set(arms) <= set(spec["arms"]):
            raise ValueError("Contrast arm roster mismatch")
    if len(set(ids)) != len(ids):
        raise ValueError("Duplicate contrast id")
    for name, permitted in (
        ("rare_rule", ("any", "all")),
        ("score_aggregation", ("mean", "max")),
        ("mode", ("random", "exhaustive")),
        ("interval_method", ("percentile",)),
        ("quantile_method", ("linear",)),
        ("invalid_replicate_policy", ("fail_interval",)),
        ("calibration_rule", ("higher-quantile-strict-gt-person-v1",)),
    ):
        if spec[name] not in permitted:
            raise ValueError(f"Unsupported {name}")
    _string(spec["score_unit"], "score_unit")
    confidence = _number(spec["confidence"], "confidence")
    if not 0 < confidence < 1:
        raise ValueError("confidence must lie strictly between zero and one")
    for name, lower in (("bootstrap_seed", 0), ("bootstrap_draws", 1), ("max_index_cells", 1)):
        if type(spec[name]) is not int or spec[name] < lower:
            raise ValueError(f"{name} must be a native integer >= {lower}")
    if mia:
        if not 0 < _number(spec["target_fpr"], "target_fpr") < 1:
            raise ValueError("target_fpr must lie strictly between zero and one")
    elif spec["target_fpr"] is not None:
        raise ValueError("AIA target_fpr must be None")
    evidence = spec["independence"]
    if type(evidence) is not dict or set(evidence) - {"C", "H", "FH", "FP"}:
        raise ValueError("Invalid independence evidence mapping")
    for item in evidence.values():
        if type(item) is not dict or set(item) != {"state", "reason"}:
            raise ValueError("Invalid independence entry")
        if item["state"] not in ("available", "unknown"):
            raise ValueError("Invalid independence state")
        _string(item["reason"], "independence reason")


def _categorical(value: object) -> None:
    if value is None or type(value) in (str, bool):
        return
    _number(value, "categorical scalar")


def _validate_batch(batch: dict, spec: dict, *, calibration: bool) -> bool:
    fields = _CAL_FIELDS if calibration else _OBS_FIELDS
    if type(batch) is not dict or set(batch) != fields:
        raise ValueError("Batch fields must exactly match the pure API")
    identifiers = (
        ("for_release_id", "for_seed_id", "arm", "calibration_id")
        if calibration
        else ("world_id", "release_id", "seed_id", "arm")
    )
    for name in identifiers:
        _string(batch[name], name)
    query_ids = _names(batch["query_ids"], "query_ids")
    count = len(query_ids)
    levels = batch["levels"]
    if levels is None:
        levels = {}
    if type(levels) is not dict or set(levels) - set(_LEVELS):
        raise ValueError("Invalid hierarchy level names")
    for name, values in levels.items():
        if values is None:
            continue
        if type(values) is not list or len(values) != count:
            raise ValueError(f"Invalid aligned {name} roster")
        for value in values:
            _string(value, name)
    record = levels.get("record")
    if record is not None and record != query_ids:
        raise ValueError("record roster must equal the ordered query_ids")
    # Validate every provided parent relation even when another level is unknown.
    for index, child in enumerate(_LEVELS):
        if levels.get(child) is None:
            continue
        parents = [p for p in _LEVELS[:index] if levels.get(p) is not None]
        assignments = {}
        for i, value in enumerate(levels[child]):
            parent = tuple(levels[p][i] for p in parents)
            if value in assignments and assignments[value] != parent:
                raise ValueError(f"Contradictory {child} parent")
            assignments[value] = parent
    for name in ("labels", "rare", "values"):
        if type(batch[name]) is not list or len(batch[name]) != count:
            raise ValueError(f"Invalid aligned {name}")
    if any(type(v) is not int or v not in (0, 1) for v in batch["labels"]):
        raise ValueError("labels must be native integer zero or one")
    if any(type(v) is not bool for v in batch["rare"]):
        raise ValueError("rare must contain native booleans")
    persons = levels.get("person")
    if persons is not None:
        labels = {}
        for person, label in zip(persons, batch["labels"], strict=True):
            if person in labels and labels[person] != label:
                raise ValueError("A person's membership labels must be uniform")
            labels[person] = label
    numerical = spec["task"] == "mia" or spec["numeric"]
    for value in batch["values"]:
        _number(value, "value") if numerical else _categorical(value)
    if not calibration:
        if spec["task"] == "mia":
            if batch["targets"] is not None:
                raise ValueError("MIA targets must be None")
            _number(batch["threshold"], "threshold")
        else:
            if batch["threshold"] is not None:
                raise ValueError("AIA threshold must be None")
            if type(batch["targets"]) is not list or len(batch["targets"]) != count:
                raise ValueError("AIA targets must align with query_ids")
            for value in batch["targets"]:
                _number(value, "target") if spec["numeric"] else _categorical(value)
    complete = all(levels.get(name) is not None for name in _LEVELS)
    if complete:
        sampler.tree_rows(levels)
    return complete


def _roster(batch: dict, *, calibration: bool = False) -> str:
    fields = ("query_ids", "levels", "labels", "rare") + (() if calibration else ("targets",))
    # Type-sensitive canonical equality rejects bool/int and numeric/string swaps.
    return json.dumps(
        {k: batch[k] for k in fields},
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    )


def _cross_role_parents(evaluation: dict, calibration: dict) -> None:
    left, right = evaluation["levels"] or {}, calibration["levels"] or {}
    for index, child in enumerate(_LEVELS):
        if left.get(child) is None or right.get(child) is None:
            continue
        parents = [
            p for p in _LEVELS[:index] if left.get(p) is not None and right.get(p) is not None
        ]
        assignments = {}
        for levels in (left, right):
            for i, value in enumerate(levels[child]):
                parent = tuple(levels[p][i] for p in parents)
                if value in assignments and assignments[value] != parent:
                    raise ValueError("Contradictory cross-role hierarchy parent")
                assignments[value] = parent


def _validate_inputs(observations: list, calibration: list | None, spec: dict) -> dict:
    if type(observations) is not list or not observations:
        raise ValueError("Nonempty observation batches required")
    complete = [_validate_batch(b, spec, calibration=False) for b in observations]
    if len({b["world_id"] for b in observations}) != 1:
        raise ValueError("One world is required per analysis")
    reference = _roster(observations[0])
    batches = {}
    release_seeds = defaultdict(set)
    for batch in observations:
        if _roster(batch) != reference:
            raise ValueError("Main batch ordered roster mismatch")
        key = (batch["release_id"], batch["seed_id"], batch["arm"])
        if key in batches or batch["arm"] not in spec["arms"]:
            raise ValueError("Duplicate batch key or undeclared arm")
        batches[key] = batch
        release_seeds[key[0]].add(key[1])
    expected = {
        (r, s, a) for r, seeds in release_seeds.items() for s in seeds for a in spec["arms"]
    }
    if set(batches) != expected:
        raise ValueError("Unmatched release/seed/arm roster")
    if calibration is not None and type(calibration) is not list:
        raise ValueError("calibration must be a native list or None")
    calibrators = {}
    cal_complete = True
    cal_roster = None
    for batch in calibration or []:
        cal_complete = _validate_batch(batch, spec, calibration=True) and cal_complete
        key = (batch["for_release_id"], batch["for_seed_id"], batch["arm"])
        if key not in expected or key in calibrators:
            raise ValueError("Contradictory calibration application target")
        current = _roster(batch, calibration=True)
        if cal_roster is not None and current != cal_roster:
            raise ValueError("Calibration batch ordered roster mismatch")
        cal_roster = current
        calibrators[key] = batch
        _cross_role_parents(observations[0], batch)
    return {
        "batches": batches,
        "calibrators": calibrators,
        "release_seeds": dict(release_seeds),
        "complete": all(complete),
        "calibration_complete": cal_complete,
        "calibration_matched": set(calibrators) == expected,
        "roster_sha256": sampler.transcript_digest(json.loads(reference)),
        "calibration_roster_sha256": None
        if cal_roster is None
        else sampler.transcript_digest(json.loads(cal_roster)),
    }


def _original_copies(batch: dict) -> list[dict] | None:
    levels = batch["levels"] or {}
    if levels.get("person") is None:
        return None
    return [
        {
            "source_index": i,
            "person_copy": [levels["person"][i]],
            "facility_copy": [] if levels.get("facility") is None else [levels["facility"][i]],
        }
        for i in range(len(batch["query_ids"]))
    ]


def _key(path: list) -> str:
    return json.dumps(
        path, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
    )


def _persons(
    batch: dict, copies: list[dict], spec: dict, weighting: str, *, calibration: bool = False
) -> list[dict]:
    groups = {}
    for copy in copies:
        person_key = _key(copy["person_copy"])
        facility_key = _key(copy["facility_copy"])
        if person_key not in groups:
            groups[person_key] = {"indices": [], "facility": facility_key}
        elif groups[person_key]["facility"] != facility_key:
            raise ValueError("Person copy has contradictory facility-copy ancestry")
        groups[person_key]["indices"].append(copy["source_index"])
    # Full-tree person-instance weights precede every role/rare/class selection.
    sizes = Counter(g["facility"] for g in groups.values())
    result = []
    for group in groups.values():
        indices = group["indices"]
        rare_values = [batch["rare"][i] for i in indices]
        item = {
            "label": batch["labels"][indices[0]],
            "rare": (any if spec["rare_rule"] == "any" else all)(rare_values),
            "weight": Fraction(1) if weighting == "P" else Fraction(1, sizes[group["facility"]]),
        }
        if calibration or spec["task"] == "mia":
            scores = [batch["values"][i] for i in indices]
            item["score"] = (
                finite_mean(scores) if spec["score_aggregation"] == "mean" else max(scores)
            )
        elif spec["numeric"]:
            differences = [
                Fraction(batch["values"][i]) - Fraction(batch["targets"][i]) for i in indices
            ]
            item["mae"] = sum(map(abs, differences), Fraction()) / len(indices)
            item["mse"] = sum((d * d for d in differences), Fraction()) / len(indices)
        else:
            equal = [batch["values"][i] == batch["targets"][i] for i in indices]
            item["accuracy"] = Fraction(sum(equal), len(indices))
        result.append(item)
    return result


def _to_float(value: Fraction) -> float | None:
    try:
        result = float(value)
    except OverflowError:
        return None
    return result if math.isfinite(result) else None


def _sqrt_fraction(value: Fraction) -> float | None:
    if value == 0:
        return 0.0
    # Normalize the exact MSE before conversion: representable RMSE need not have
    # a representable float square (including tiny and near-maximum inputs).
    exponent = (value.numerator.bit_length() - value.denominator.bit_length()) // 2
    normalized = value / (Fraction(2) ** (2 * exponent))
    try:
        result = math.ldexp(math.sqrt(float(normalized)), exponent)
    except OverflowError:
        return None
    return result if math.isfinite(result) else None


def _metric(
    persons: list[dict], metric: str, role: str, threshold: float | None, spec: dict
) -> tuple[float | None, str | None]:
    selected = [
        p
        for p in persons
        if (not role.startswith("rare") or p["rare"])
        and (spec["task"] == "mia" or p["label"] == (0 if role.endswith("nonmember") else 1))
    ]
    if not selected:
        return None, "rare_support_zero" if role.startswith("rare") else "role_support_zero"
    if spec["task"] == "mia":
        if metric == "auc":
            if {p["label"] for p in selected} != {0, 1}:
                return None, "auc_one_class"
            positive_weight = sum((p["weight"] for p in selected if p["label"] == 1), Fraction())
            negative_weight = sum((p["weight"] for p in selected if p["label"] == 0), Fraction())
            groups = defaultdict(lambda: [Fraction(), Fraction()])
            for person in selected:
                groups[person["score"]][person["label"]] += person["weight"]
            numerator = Fraction()
            negative_before = Fraction()
            for score in sorted(groups):
                negative, positive = groups[score]
                numerator += positive * (negative_before + negative / 2)
                negative_before += negative
            value = numerator / (positive_weight * negative_weight)
        else:
            selected = [p for p in selected if p["label"] == (1 if metric == "tpr" else 0)]
            if not selected:
                return None, "positive_support_zero" if metric == "tpr" else "negative_support_zero"
            value = sum(
                (p["weight"] * (p["score"] > threshold) for p in selected), Fraction()
            ) / sum((p["weight"] for p in selected), Fraction())
    else:
        key = "mse" if metric == "rmse" else ("accuracy" if metric == "error" else metric)
        value = sum((p["weight"] * p[key] for p in selected), Fraction()) / sum(
            (p["weight"] for p in selected), Fraction()
        )
        if metric == "error":
            value = 1 - value
        if metric == "rmse":
            result = _sqrt_fraction(value)
            return result, None if result is not None else "nonfinite_metric"
    result = _to_float(value)
    return result, None if result is not None else "nonfinite_metric"


def _threshold(batch: dict, copies: list, spec: dict) -> tuple[float | None, str | None]:
    persons = _persons(batch, copies, spec, "P", calibration=True)
    nonmembers = [p["score"] for p in persons if p["label"] == 0]
    if not nonmembers:
        return None, "calibration_nonmember_support_zero"
    threshold = float(np.quantile(nonmembers, 1 - spec["target_fpr"], method="higher"))
    return (
        (threshold, None) if math.isfinite(threshold) else (None, "nonfinite_calibration_threshold")
    )


def _contrast_value(
    state: dict,
    spec: dict,
    contrast: dict,
    metric: str,
    role: str,
    weighting: str,
    transcript: dict | None,
    recalibrate: bool,
) -> tuple[float | None, list[dict]]:
    failures = []
    release_values = []
    for release in sorted(state["release_seeds"]):
        seed_values = []
        for seed in sorted(state["release_seeds"][release]):
            arm_values = []
            seed_failed = False
            for term in contrast["arms"]:
                arm = term["arm"]
                key = (release, seed, arm)
                batch = state["batches"][key]
                copies = _original_copies(batch) if transcript is None else transcript["evaluation"]
                reason = None
                value = None
                levels = batch["levels"] or {}
                if copies is None or (weighting == "F" and levels.get("facility") is None):
                    reason = "unknown_hierarchy"
                elif spec["score_unit"] != "person":
                    reason = "unsupported_score_unit"
                else:
                    threshold = batch["threshold"]
                    if recalibrate:
                        threshold, reason = _threshold(
                            state["calibrators"][key], transcript["calibration"], spec
                        )
                    if reason is None:
                        persons = _persons(batch, copies, spec, weighting)
                        value, reason = _metric(persons, metric, role, threshold, spec)
                if reason is not None:
                    seed_failed = True
                    failures.append(
                        {"reason": reason, "release_id": release, "seed_id": seed, "arm": arm}
                    )
                else:
                    arm_values.append(Fraction(value) * Fraction(term["coefficient"]))
            if not seed_failed:
                value = _to_float(sum(arm_values, Fraction()))
                if value is None:
                    failures.append(
                        {"reason": "nonfinite_contrast", "release_id": release, "seed_id": seed}
                    )
                else:
                    seed_values.append(value)
        if len(seed_values) == len(state["release_seeds"][release]):
            release_values.append(finite_mean(seed_values))
    return (None, failures) if failures else (finite_mean(release_values), [])


def _support(batch: dict, scheme: str, complete: bool) -> dict:
    if complete:
        return sampler.support_profile(sampler.tree_rows(batch["levels"]), scheme)
    level = {"C": "facility", "H": "facility", "FH": "household", "FP": "person"}[scheme]
    levels = batch["levels"] or {}
    values = levels.get(level)
    strata = {}
    if scheme in ("FH", "FP") and values is not None and levels.get("facility") is not None:
        for facility, value in zip(levels["facility"], values, strict=True):
            strata.setdefault(facility, set()).add(value)
    stratum_support = {facility: len(units) for facility, units in sorted(strata.items())}
    return {
        "observed_cluster_labels": None if values is None else len(set(values)),
        "independent_unit": level,
        "stratum_support": stratum_support,
        "insufficient_strata": [f for f, count in stratum_support.items() if count < 2],
    }


def _draw_support(transcript: dict) -> dict:
    summary = {"draw": transcript["draw"]}
    for role in ("evaluation", "calibration"):
        copies = transcript[role]
        summary[role] = {
            "unique_origin_counts": {
                level: len({copy["origin"][level] for copy in copies}) for level in _LEVELS
            },
            "copy_counts": {
                "facility": len({_key(copy["facility_copy"]) for copy in copies}),
                "person": len({_key(copy["person_copy"]) for copy in copies}),
                "record": len(copies),
            },
        }
    return summary


def analyze(observations: list[dict], *, spec: dict, calibration: list[dict] | None = None) -> dict:
    """Return original points and fail-whole-interval paired percentile analyses.

    Structural errors propagate as ValueError; sampler resource failures propagate
    unchanged. Only numerical metric/calibrator undefinedness is a replicate
    failure. No draws are dropped, replaced, or inferred from other settings.
    """
    _validate_spec(spec)
    state = _validate_inputs(observations, calibration, spec)
    original = observations[0]
    cal_original = next(iter(state["calibrators"].values()), None)
    analyses = []
    draws_by_setting = {}
    sampler_cache = {}
    for setting in spec["settings"]:
        scheme, weighting, scope = setting.split("-")
        support = _support(original, scheme, state["complete"])
        evidence = spec["independence"].get(scheme)
        available = evidence is not None and evidence["state"] == "available"
        independent = support["observed_cluster_labels"] if available else None
        common_reasons = []
        if not state["complete"]:
            common_reasons.append("unknown_hierarchy")
        if spec["score_unit"] != "person":
            common_reasons.append("unsupported_score_unit")
        if not available:
            common_reasons.append("independent_cluster_evidence_unknown")
        if independent is not None and independent < 2:
            common_reasons.append("insufficient_independent_clusters")
        if support["insufficient_strata"]:
            common_reasons.append("insufficient_support")
        calibration_support = None
        if scope == "R":
            if spec["task"] == "aia":
                common_reasons.append("calibration_rule_unavailable")
            elif not state["calibration_matched"] or not state["calibration_complete"]:
                common_reasons.append("calibration_design_unavailable")
            else:
                evaluation_facilities = (
                    set(original["levels"]["facility"]) if state["complete"] else None
                )
                if evaluation_facilities is not None and evaluation_facilities != set(
                    cal_original["levels"]["facility"]
                ):
                    common_reasons.append("calibration_design_unavailable")
                calibration_support = _support(cal_original, scheme, True)
                if (
                    calibration_support["observed_cluster_labels"] < 2
                    or calibration_support["insufficient_strata"]
                ):
                    common_reasons.append("insufficient_support")
        priority = (
            "unknown_hierarchy",
            "unsupported_score_unit",
            "independent_cluster_evidence_unknown",
            "insufficient_independent_clusters",
            "insufficient_support",
            "calibration_design_unavailable",
            "calibration_rule_unavailable",
        )
        common_reasons = [reason for reason in priority if reason in common_reasons]
        for contrast in spec["contrasts"]:
            for metric in spec["metrics"]:
                for role in spec["roles"]:
                    point, original_failures = _contrast_value(
                        state, spec, contrast, metric, role, weighting, None, False
                    )
                    reasons = (
                        ["original_metric_undefined"] if original_failures else []
                    ) + common_reasons
                    analysis = {
                        "setting_id": setting,
                        "contrast_id": contrast["id"],
                        "metric": metric,
                        "role": role,
                        "point_estimate": point,
                        "point_condition": "original_observed_tree_fixed_supplied_threshold"
                        if spec["task"] == "mia"
                        else "original_observed_tree_fixed_supplied_predictions",
                        "interval": None,
                        "interval_reason": reasons[0] if reasons else None,
                        "reasons": reasons,
                        "observed_cluster_labels": support["observed_cluster_labels"],
                        "independent_clusters": independent,
                        "attempted_replicates": 0,
                        "invalid_replicates": 0,
                        "invalid_reason_counts": {},
                        "invalid_details": [],
                        "distribution": [],
                        "draw_support": [],
                        "original_metric_reasons": original_failures,
                        "calibration_uncertainty_scope": "fixed_threshold"
                        if scope == "K"
                        else "resample_and_recalibrate",
                        "estimand_weighting": "person_equal"
                        if weighting == "P"
                        else "facility_equal",
                        "resampling_scheme": scheme,
                        "support_profile": support,
                        "calibration_support_profile": calibration_support,
                        "independence_assumption": {
                            "state": "unknown",
                            "reason": "evidence_not_supplied",
                        }
                        if evidence is None
                        else dict(evidence),
                        "evidence_boundary": (
                            "caller_assumption_only_not_authenticated_by_numerical_API"
                        ),
                    }
                    if not reasons:
                        cache_key = (scheme, scope)
                        if cache_key not in sampler_cache:
                            sampler_cache[cache_key] = sampler.make_transcripts(
                                sampler.tree_rows(original["levels"]),
                                scheme=scheme,
                                draws=spec["bootstrap_draws"],
                                seed=spec["bootstrap_seed"],
                                mode=spec["mode"],
                                calibration_rows=None
                                if scope == "K"
                                else sampler.tree_rows(cal_original["levels"]),
                                max_index_cells=spec["max_index_cells"],
                            )
                        draws = sampler_cache[cache_key]
                        draws_by_setting[setting] = draws
                        invalid_counts = Counter()
                        for transcript in draws["transcripts"]:
                            value, failures = _contrast_value(
                                state,
                                spec,
                                contrast,
                                metric,
                                role,
                                weighting,
                                transcript,
                                scope == "R",
                            )
                            analysis["attempted_replicates"] += 1
                            analysis["distribution"].append(value)
                            analysis["draw_support"].append(_draw_support(transcript))
                            if failures:
                                analysis["invalid_replicates"] += 1
                                invalid_counts[failures[0]["reason"]] += 1
                                analysis["invalid_details"].append(
                                    {"draw": transcript["draw"], "failures": failures}
                                )
                        analysis["invalid_reason_counts"] = dict(invalid_counts)
                        if analysis["attempted_replicates"] != spec["bootstrap_draws"]:
                            raise ValueError(
                                "Sampler did not produce the complete planned draw roster"
                            )
                        if analysis["invalid_replicates"]:
                            analysis["interval_reason"] = "invalid_replicate"
                            analysis["reasons"] = ["invalid_replicate"]
                        else:
                            analysis["interval"] = percentile_interval(
                                analysis["distribution"], spec["confidence"]
                            )
                    analyses.append(analysis)
    return {
        "schema_version": SCHEMA_VERSION,
        "analyses": analyses,
        "draws_by_setting": draws_by_setting,
        "validated_rosters": {
            "world_id": original["world_id"],
            "query_roster_sha256": state["roster_sha256"],
            "calibration_roster_sha256": state["calibration_roster_sha256"],
            "releases": {
                release: sorted(seeds) for release, seeds in sorted(state["release_seeds"].items())
            },
            "arms": list(spec["arms"]),
            "hierarchy_complete": state["complete"],
            "calibration_application_targets_complete": state["calibration_matched"],
            "original_hierarchy_counts": {
                level: (
                    None
                    if (original["levels"] or {}).get(level) is None
                    else len(set(original["levels"][level]))
                )
                for level in _LEVELS
            },
        },
    }
