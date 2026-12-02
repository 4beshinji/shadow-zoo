"""Private same-target hit/loss contrasts and prespecified population aggregation.

This Zoo-original evaluator implements docs/aia_pairing.md; it never calls a
predictor and never treats seed or release repetitions as fresh populations.
"""

from __future__ import annotations

import copy
import math
from collections import defaultdict

from . import aia_pairing as pairing
from . import artifacts as store
from .study_contract import _digest, _text

METRICS = ("prediction_gain", "inclusion_gain", "hit_gain")
_ROW_FIELDS = {
    "condition",
    "plan_sha256",
    "world_id",
    "population_id",
    "target_source_id",
    "donor_source_id",
    "rng_sha256",
    "pair_key_sha256",
    "loss_background",
    "loss_included",
    "loss_excluded",
    "hit_background",
    "hit_included",
    "hit_excluded",
    "prediction_gain",
    "inclusion_gain",
    "hit_gain",
}


def validate_statistics(value: dict) -> None:
    if (
        not isinstance(value, dict)
        or set(value) != {"confidence", "minimum_clusters"}
        or type(value["confidence"]) not in (int, float)
        or not math.isfinite(value["confidence"])
        or not 0 < value["confidence"] < 1
        or type(value["minimum_clusters"]) is not int
        or value["minimum_clusters"] < 2
    ):
        raise ValueError(
            "Population statistics require confidence in (0,1) and minimum_clusters>=2"
        )


def _scalar(value: object) -> bool:
    try:
        return isinstance(value, str) or type(value) in (int, float) and math.isfinite(value)
    except OverflowError:
        return False


def _outcome(predicted: object, target: object, numeric: bool) -> tuple[float, int]:
    if not _scalar(predicted) or not _scalar(target):
        raise ValueError("Paired outcomes require nonmissing supported finite scalars")
    if numeric and (type(predicted) not in (int, float) or type(target) not in (int, float)):
        raise ValueError("Numeric paired loss requires numeric predictions and targets")
    loss = abs(predicted - target) if numeric else float(predicted != target)
    if not math.isfinite(loss):
        raise ValueError("Paired loss is nonfinite")
    return float(loss), int(predicted == target)


def validate_answers(pair: dict, predictions: dict) -> dict:
    """Validate identity/coverage/B controls without opening a scoring truth leaf."""
    pair = pairing.validate_pair(pair)
    context, key = pair["context"], pair["key"]
    key_sha = store.fingerprint(key)
    fields = {"schema_version", "plan_sha256", "pair_key_sha256", "query_ids", "arms"}
    if (
        not isinstance(predictions, dict)
        or set(predictions) != fields
        or predictions["schema_version"] != "aia-predictions-v2"
        or predictions["plan_sha256"] != context["plan_sha256"]
        or predictions["pair_key_sha256"] != key_sha
        or predictions["query_ids"] != pair["included"]["query_ids"]
    ):
        raise ValueError("Paired prediction plan/key/query identity differs")
    outputs = context["attack_setting"]["outputs"]
    if not isinstance(predictions["arms"], dict) or set(predictions["arms"]) != {
        "included",
        "excluded",
    }:
        raise ValueError("Paired prediction arm coverage differs")
    for arm in predictions["arms"].values():
        if not isinstance(arm, dict) or set(arm) != {"background", "with_release"}:
            raise ValueError("Paired background/reference view differs")
        for bank in arm.values():
            if (
                not isinstance(bank, dict)
                or set(bank) != set(outputs)
                or any(not isinstance(v, list) or len(v) != 1 for v in bank.values())
            ):
                raise ValueError("Paired method/query coverage differs")
    plus, minus = predictions["arms"]["included"], predictions["arms"]["excluded"]
    if store.json_bytes(plus["background"]) != store.json_bytes(minus["background"]):
        raise ValueError("Background-only answers differ across inclusion arms")
    numeric = context["attribute"]["target"] in context["schema"]["numeric"]
    for arm in predictions["arms"].values():
        for bank in arm.values():
            for values in bank.values():
                value = values[0]
                if not _scalar(value) or numeric and type(value) not in (int, float):
                    raise ValueError("Invalid paired point prediction")
    return copy.deepcopy(predictions)


def score_pair(pair: dict, predictions: dict, truth: dict) -> list[dict]:
    """Score sealed answers after the controller's global prediction barrier."""
    pair = pairing.validate_pair(pair)
    predictions = validate_answers(pair, predictions)
    context, key = pair["context"], pair["key"]
    key_sha = store.fingerprint(key)
    expected_truth = {
        "schema_version": "aia-truth-v2",
        "pair_key_sha256": key_sha,
        "query_ids": pair["included"]["query_ids"],
        "target": context["attribute"]["target"],
        "values": [
            pair["included"]["records"][
                pair["included"]["source_ids"].index(context["target_source_id"])
            ][context["attribute"]["target"]]
        ],
    }
    if store.json_bytes(truth) != store.json_bytes(expected_truth):
        raise ValueError("Paired target truth/value/order differs")
    outputs = context["attack_setting"]["outputs"]
    plus, minus = predictions["arms"]["included"], predictions["arms"]["excluded"]
    numeric = context["attribute"]["target"] in context["schema"]["numeric"]
    target, results = truth["values"][0], []
    # Identical inputs/seeds with a renamed world are the same registered RNG
    # cell. Exact duplicate observations cannot reweight its donor/target mean.
    rng_key = {k: v for k, v in key.items() if k != "world_id"}
    for method in outputs:
        b, bp, bm = (
            _outcome(bank[method][0], target, numeric)
            for bank in (
                plus["background"],
                plus["with_release"],
                minus["with_release"],
            )
        )
        condition = {
            "generator_id": context["generator_id"],
            "method": method,
            "generator_setting_sha256": key["generator_setting_sha256"],
            "attack_setting_sha256": key["attack_setting_sha256"],
            "game_signature_sha256": key["game_signature_sha256"],
            "target": context["attribute"]["target"],
            "loss": "MAE" if numeric else "error",
        }
        results.append(
            {
                "condition": condition,
                **{
                    k: context[k]
                    for k in (
                        "plan_sha256",
                        "world_id",
                        "population_id",
                        "target_source_id",
                        "donor_source_id",
                    )
                },
                "rng_sha256": store.fingerprint(rng_key),
                "pair_key_sha256": key_sha,
                "loss_background": b[0],
                "loss_included": bp[0],
                "loss_excluded": bm[0],
                "hit_background": b[1],
                "hit_included": bp[1],
                "hit_excluded": bm[1],
                "prediction_gain": b[0] - bp[0],
                "inclusion_gain": bm[0] - bp[0],
                "hit_gain": bp[1] - bm[1],
            }
        )
    return results


def _mean(rows: list[dict]) -> dict:
    return {metric: math.fsum(r[metric] / len(rows) for r in rows) for metric in METRICS}


def aggregate_pairs(rows: list[dict], statistics: dict) -> dict:
    """RNG→donor→target→declared population; no unsupported population interval.

    Population custody and the common cluster uncertainty engine are external
    coordination work. Their absence is explicit rather than an iid bootstrap
    over seed/target rows. Point means are conditional on the registered roster.
    """
    validate_statistics(statistics)
    if not isinstance(rows, list):
        raise ValueError("Paired aggregate requires an explicit observation list")
    conditions, plan_ids = {}, set()
    for row in rows:
        if not isinstance(row, dict) or set(row) != _ROW_FIELDS:
            raise ValueError("Unexpected or missing paired observation fields")
        condition = row["condition"]
        fields = {
            "generator_id",
            "method",
            "generator_setting_sha256",
            "attack_setting_sha256",
            "game_signature_sha256",
            "target",
            "loss",
        }
        if (
            not isinstance(condition, dict)
            or set(condition) != fields
            or condition["loss"] not in {"MAE", "error"}
        ):
            raise ValueError("Paired condition/metric fields differ")
        for key in ("generator_id", "method", "target"):
            _text(condition[key], "paired_aggregate", key)
        for key in ("generator_setting_sha256", "attack_setting_sha256", "game_signature_sha256"):
            _digest(condition[key], "paired_aggregate", key)
        for key in ("plan_sha256", "pair_key_sha256", "rng_sha256"):
            _digest(row[key], "paired_aggregate", key)
        for key in ("population_id", "target_source_id", "donor_source_id", "world_id"):
            if not isinstance(row[key], str) or not row[key].strip():
                raise ValueError("Paired source identities must be nonblank")
        for key in ("loss_background", "loss_included", "loss_excluded"):
            if type(row[key]) not in (int, float) or not math.isfinite(row[key]) or row[key] < 0:
                raise ValueError("Paired losses must be finite and nonnegative")
        for key in ("hit_background", "hit_included", "hit_excluded"):
            if type(row[key]) is not int or row[key] not in (0, 1):
                raise ValueError("Paired hit indicators must be 0 or 1")
        for arm in ("background", "included", "excluded"):
            loss, hit = row["loss_" + arm], row["hit_" + arm]
            if hit != int(loss == 0) or condition["loss"] == "error" and loss not in (0, 1):
                raise ValueError("Paired loss/hit semantics differ")
        for metric in ("prediction_gain", "inclusion_gain"):
            if type(row[metric]) not in (int, float) or not math.isfinite(row[metric]):
                raise ValueError("Paired loss gain must be a finite real scalar")
        if type(row["hit_gain"]) is not int:
            raise ValueError("Paired hit gain must be an integer")
        expected = {
            "prediction_gain": row["loss_background"] - row["loss_included"],
            "inclusion_gain": row["loss_excluded"] - row["loss_included"],
            "hit_gain": row["hit_included"] - row["hit_excluded"],
        }
        if any(row[k] != v or not math.isfinite(row[k]) for k, v in expected.items()):
            raise ValueError("Signed paired contrast differs from its arm outcomes")
        plan_ids.add(row["plan_sha256"])
        condition_key = store.fingerprint(row["condition"])
        conditions.setdefault(condition_key, (row["condition"], []))[1].append(row)
    if len(plan_ids) > 1:
        raise ValueError("One paired aggregate cannot silently combine different plans")
    output = []
    for _, (condition, subset) in sorted(conditions.items()):
        cells = defaultdict(list)
        for row in subset:
            cells[
                row["population_id"],
                row["target_source_id"],
                row["donor_source_id"],
                row["rng_sha256"],
            ].append(row)
        donors = defaultdict(list)
        for (pop, target, donor, _), repeats in cells.items():
            if any(any(r[m] != repeats[0][m] for m in METRICS) for r in repeats[1:]):
                raise ValueError("Same registered RNG cell has inconsistent outcomes")
            donors[pop, target, donor].append(_mean(repeats))
        targets = defaultdict(list)
        donor_means = []
        for (pop, target, donor), values in sorted(donors.items()):
            average = _mean(values)
            donor_means.append(
                {
                    "population_id": pop,
                    "target_source_id": target,
                    "donor_source_id": donor,
                    "rng_support": len(values),
                    **average,
                }
            )
            targets[pop, target].append(average)
        populations, target_means = defaultdict(list), []
        for (pop, target), values in sorted(targets.items()):
            average = _mean(values)
            target_means.append(
                {
                    "population_id": pop,
                    "target_source_id": target,
                    "donor_support": len(values),
                    **average,
                }
            )
            populations[pop].append(average)
        pop_means = [
            {"population_id": pop, "target_support": len(values), **_mean(values)}
            for pop, values in sorted(populations.items())
        ]
        reasons = [
            "independent_population_custody_not_provided",
            "common_cluster_engine_not_connected",
        ]
        if len(pop_means) < statistics["minimum_clusters"]:
            reasons.append("insufficient_declared_population_clusters")
        output.append(
            {
                "condition": copy.deepcopy(condition),
                **_mean(pop_means),
                "observation_support": len(subset),
                "unique_rng_support": len(cells),
                "donor_support": len(donors),
                "target_support": len(targets),
                "declared_population_clusters": len(populations),
                "independent_clusters": None,
                "independence_established": False,
                "interval": None,
                "interval_reasons": reasons,
                "donor_means": donor_means,
                "target_means": target_means,
                "population_means": pop_means,
            }
        )
    return {
        "schema_version": "aia-aggregate-v2",
        "weighting": pairing.WEIGHTING,
        "statistics": copy.deepcopy(statistics),
        "conditions": output,
        "missing_reason": None if rows else "no_paired_observations",
        "estimand": "conditional_mean_over_registered_target_donor_rng_roster",
    }


# L06-W01: new explicitly invoked metric states; legacy evaluator prefix is unchanged.
class MetricResultV2:
    """Immutable evaluator-only seven-field result; no raw nonfinite JSON numbers."""

    __slots__ = ("_encoded",)
    _REASONS = {
        "finite": {None},
        "positive_infinity": {"zero_probability_for_truth"},
        "no_support": {"empty_support", "no_positive_weight", "no_effective_support"},
        "unknown_class": {"truth_outside_ontology"},
        "not_evaluated": {"not_evaluated", "required_component_no_support"},
        "implementation_error": {"implementation_error", "numeric_overflow"},
    }

    def __init__(self, status: str, value: float | None, reason: str | None,
                 support: int, finite_count: int, infinite_count: int, unknown_count: int):
        if type(status) is not str or status not in self._REASONS:
            raise ValueError("unknown metric status")
        if (reason is not None and type(reason) is not str) or reason not in self._REASONS[status]:
            raise ValueError("invalid metric reason for status")
        counts = (support, finite_count, infinite_count, unknown_count)
        if any(type(v) is not int or v < 0 for v in counts) or sum(counts[1:]) > support:
            raise ValueError("invalid metric counts")
        if status == "finite":
            if type(value) not in (int, float):
                raise ValueError("finite metric requires finite number")
            try:
                valid = math.isfinite(value)
            except OverflowError:
                valid = False
            if not valid or finite_count == 0:
                raise ValueError("finite metric requires finite value and support")
        elif value is not None:
            raise ValueError("nonfinite metric status requires value=null")
        if status == "no_support" and reason == "empty_support" and support != 0:
            raise ValueError("empty_support requires zero raw support")
        if status == "positive_infinity" and infinite_count == 0:
            raise ValueError("positive infinity requires infinite count")
        if status == "unknown_class" and unknown_count == 0:
            raise ValueError("unknown class requires unknown count")
        payload = dict(status=status, value=value, reason=reason, support=support,
                       finite_count=finite_count, infinite_count=infinite_count,
                       unknown_count=unknown_count)
        object.__setattr__(self, "_encoded", store.json_bytes(payload))

    def __setattr__(self, name: str, value: object) -> None:
        raise AttributeError("MetricResultV2 is immutable")

    @classmethod
    def from_dict(cls, value: dict) -> MetricResultV2:
        fields = {"status", "value", "reason", "support", "finite_count", "infinite_count",
                  "unknown_count"}
        if type(value) is not dict or set(value) != fields:
            raise ValueError("metric result fields differ")
        return cls(**value)

    def as_dict(self) -> dict:
        import json

        return json.loads(self._encoded)

    @property
    def sha256(self) -> str:
        return store.fingerprint(self.as_dict())

    def __getattr__(self, name: str) -> object:
        if name in {"status", "value", "reason", "support", "finite_count", "infinite_count",
                    "unknown_count"}:
            return self.as_dict()[name]
        raise AttributeError(name)


def metric_weight_plan(weights: list[float], required: list[bool]) -> dict:
    """Declare/hash before scoring; a digest is not proof of declaration timing."""
    if type(weights) is not list or type(required) is not list or len(weights) != len(required):
        raise ValueError("aligned prespecified weights/required flags required")
    for weight in weights:
        try:
            valid = type(weight) in (int, float) and math.isfinite(weight) and weight >= 0
        except OverflowError:
            valid = False
        if not valid:
            raise ValueError("finite nonnegative prespecified weights required")
    if any(type(v) is not bool for v in required):
        raise ValueError("required flags must be boolean")
    return {"schema_version": "metric-weight-plan-v2", "weights": list(weights),
            "required": list(required)}


def aggregate_metric_results(
    results: list[MetricResultV2], *, weights: list[float], required: list[bool],
    weight_plan_sha256: str,
) -> MetricResultV2:
    """Keep every count; never average only the finite part of a required result."""
    plan = metric_weight_plan(weights, required)
    if type(results) is not list or len(results) != len(weights) or any(
        type(r) is not MetricResultV2 for r in results
    ):
        raise ValueError("aligned canonical metric results required")
    if weight_plan_sha256 != store.fingerprint(plan):
        raise ValueError("prespecified weight plan hash differs")
    counts = {name: sum(getattr(r, name) for r in results) for name in (
        "support", "finite_count", "infinite_count", "unknown_count"
    )}
    active = [(r, needed) for r, w, needed in zip(results, weights, required, strict=True) if w > 0]
    if not active:
        return MetricResultV2("no_support", None, "no_positive_weight", **counts)
    for result, _ in active:
        if result.status == "implementation_error":
            return MetricResultV2("implementation_error", None, result.reason, **counts)
    if any(r.status == "no_support" and needed for r, needed in active):
        return MetricResultV2("not_evaluated", None, "required_component_no_support", **counts)
    for result, _ in active:
        if result.status == "not_evaluated":
            return MetricResultV2("not_evaluated", None, result.reason, **counts)
    for status in ("unknown_class", "positive_infinity"):
        if any(r.status == status for r, _ in active):
            reason = "truth_outside_ontology" if status == "unknown_class" else (
                "zero_probability_for_truth"
            )
            return MetricResultV2(status, None, reason, **counts)
    finite = [(r, w) for r, w in zip(results, weights, strict=True)
              if w > 0 and r.status == "finite"]
    if not finite:
        reason = "empty_support" if counts["support"] == 0 else "no_effective_support"
        return MetricResultV2("no_support", None, reason, **counts)
    # Scale weights first to avoid overflow of a valid finite weighted mean.
    scale = max(w for _, w in finite)
    try:
        denominator = math.fsum(w / scale for _, w in finite)
        value = math.fsum((w / scale / denominator) * r.value for r, w in finite)
    except (OverflowError, ValueError):
        value = float("nan")
    if not math.isfinite(value):
        return MetricResultV2("implementation_error", None, "numeric_overflow", **counts)
    return MetricResultV2("finite", value, None, **counts)


def display_metric_result(result: MetricResultV2) -> str:
    if type(result) is not MetricResultV2:
        raise ValueError("canonical MetricResultV2 required")
    if result.status == "finite":
        return str(result.value)
    if result.status == "positive_infinity":
        return "+∞（真値に確率0）"
    return f"NA [{result.status}: {result.reason}]"


class MetricSearchObservationError(ValueError):
    """Receipt is retained before stopping an unusable objective; never call GP."""

    def __init__(self, receipt: dict):
        self.code = "unusable_objective"
        self.receipt = copy.deepcopy(receipt)
        super().__init__(self.code)


def metric_to_search_observation(
    result: MetricResultV2, *, output_root: object, plan_sha256: str,
) -> float:
    """Write a versioned result receipt to a new/dedicated root before finite gating."""
    from pathlib import Path

    if type(result) is not MetricResultV2:
        raise ValueError("canonical MetricResultV2 required")
    _digest(plan_sha256, "metric-search-v2", "plan_sha256")
    root = Path(output_root)
    if root.is_symlink() or root.exists() and (not root.is_dir() or any(
        p.name != "metric-search-v2.json" for p in root.iterdir()
    )):
        raise ValueError("new or dedicated v2 output root required")
    evaluation_status = (
        "completed" if result.status == "finite" else "completed_nonfinite_objective"
        if result.status == "positive_infinity" else result.status
    )
    receipt = {"schema_version": "metric-search-observation-v2", "plan_sha256": plan_sha256,
               "evaluation_status": evaluation_status, "metric_result": result.as_dict(),
               "metric_result_sha256": result.sha256,
               "search_status": "usable" if result.status == "finite" else "unusable_objective"}
    store.publish_json(root / "metric-search-v2.json", receipt)
    if result.status != "finite":
        raise MetricSearchObservationError(receipt)
    return float(result.value)


def categorical_raw_log_loss_v2(
    prediction: object, truth_by_query_id: dict, *, policy: str = "aia_raw_log_loss_v1",
) -> list[MetricResultV2]:
    """Small evaluator bridge for L06 state fixtures; no truth-derived ontology/fit.

    Z04 dtype-epsilon clipping and utility epsilon1e-15 are distinct policies,
    deliberately refused here. Full class metrics belong to subsequent work.
    """
    from .methods.common.attribute_prediction import AttributePredictionBatchV2
    from .methods.common.prediction_metrics import negative_log_probability

    if type(prediction) is not AttributePredictionBatchV2 or policy != "aia_raw_log_loss_v1":
        raise ValueError("canonical batch and explicit raw AIA policy required")
    batch = prediction.as_dict()
    if batch["tag"] != "categorical_probability":
        raise ValueError("categorical probability required; point is not implicit probability")
    if type(truth_by_query_id) is not dict or set(truth_by_query_id) != set(batch["query_ids"]):
        raise ValueError("truth must join exactly by opaque query ID")
    from .methods.common.attribute_prediction import typed_class_key

    keys = [typed_class_key(v) for v in batch["domain"]["values"]]
    results = []
    for identifier, probabilities in zip(batch["query_ids"], batch["payload"], strict=True):
        try:
            key = typed_class_key(truth_by_query_id[identifier])
        except (TypeError, ValueError):
            raise ValueError("finite typed truth required") from None
        if key not in keys:
            results.append(MetricResultV2("unknown_class", None, "truth_outside_ontology",
                                          1, 0, 0, 1))
            continue
        probability = probabilities[keys.index(key)]
        if probability == 0:
            results.append(MetricResultV2("positive_infinity", None, "zero_probability_for_truth",
                                          1, 0, 1, 0))
        else:
            results.append(MetricResultV2("finite", negative_log_probability(
                probability, policy=policy), None, 1, 1, 0, 0))
    return results
