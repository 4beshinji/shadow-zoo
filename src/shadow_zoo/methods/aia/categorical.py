"""Zoo-original visible-reference categorical count/neighbor probability methods.

Symmetric count smoothing and deterministic ties are explicit estimator choices.
No fitted/calibrated classifier is substituted by this module.
"""

from __future__ import annotations

import copy
import math
from fractions import Fraction

from ..common.attribute_prediction import (
    AttributePredictionBatchV2,
    typed_class_key,
    validate_query_ids,
)

METHOD_VERSION = "categorical-count-probability-v2"


def _classes(values: list) -> list[bytes]:
    if type(values) is not list or not values:
        raise ValueError("nonempty prespecified class values required")
    keys = [typed_class_key(v) for v in values]
    if len(set(keys)) != len(keys):
        raise ValueError("duplicate typed class value")
    return keys


def _alpha(value: float) -> Fraction:
    try:
        valid = type(value) in (int, float) and math.isfinite(value) and value >= 0
    except OverflowError:
        valid = False
    if not valid:
        raise ValueError("finite nonnegative alpha required")
    return Fraction(value)


def _counts(values: list, classes: list, unknown_policy: str) -> list[int]:
    keys = _classes(classes)
    if type(values) is not list or not values or unknown_policy != "reject":
        raise ValueError("nonempty visible reference and explicit reject-unknown policy required")
    counts = [0] * len(keys)
    for value in values:
        key = typed_class_key(value)
        if key not in keys:
            raise ValueError("reference class outside prespecified ontology")
        counts[keys.index(key)] += 1
    return counts


def _smooth(counts: list[int], alpha: float) -> list[float]:
    prior = _alpha(alpha)
    denominator = sum(counts) + len(counts) * prior
    if not denominator:
        raise ValueError("empty unsmoothed support")
    exact = [(count + prior) / denominator for count in counts]
    values = [float(p) for p in exact]
    if any(p > 0 and value == 0 for p, value in zip(exact, values, strict=True)):
        raise FloatingPointError("positive_probability_not_representable")
    if abs(math.fsum(values) - 1) > 1e-12:
        raise FloatingPointError("probability_sum_not_representable")
    return values


def marginal_probability(
    reference_values: list, class_values: list, *, alpha: float, unknown_policy: str = "reject",
) -> dict:
    """Explicit typed-class counts plus symmetric alpha, in the declared class order."""
    counts = _counts(reference_values, class_values, unknown_policy)
    return {"schema_version": METHOD_VERSION, "class_values": list(class_values),
            "reference_support": len(reference_values), "counts": counts,
            "alpha": alpha, "unknown_policy": unknown_policy,
            "probability": _smooth(counts, alpha)}


def _features(values: list, *, width: int | None = None) -> int:
    if type(values) is not list:
        raise ValueError("feature rows must be a list")
    for row in values:
        if type(row) is not list:
            raise ValueError("feature row must be a list")
        if width is None:
            width = len(row)
        if len(row) != width:
            raise ValueError("feature widths differ")
        for value in row:
            try:
                finite = type(value) in (int, float) and math.isfinite(value)
            except OverflowError:
                finite = False
            if not finite:
                raise ValueError("finite numeric features required")
    return 0 if width is None else width


def neighbor_probability(
    reference_features: list[list[float]], reference_values: list,
    query_features: list[list[float]], class_values: list, *, neighbors: int,
    alpha: float, unknown_policy: str = "reject",
) -> dict:
    """Uniform k counts, exact squared-distance order, then canonical donor/label ties."""
    _counts(reference_values, class_values, unknown_policy)
    _alpha(alpha)
    if type(neighbors) is not int or not 1 <= neighbors <= len(reference_values):
        raise ValueError("neighbors must be integer within reference row support")
    if len(reference_features) != len(reference_values):
        raise ValueError("reference feature/target alignment differs")
    width = _features(reference_features)
    _features(query_features, width=width)
    counts, probabilities = [], []
    for query in query_features:
        def key(index: int) -> tuple:
            feature = reference_features[index]
            distance = sum((Fraction(a) - Fraction(b)) ** 2 for a, b in zip(query, feature))
            target = reference_values[index]
            return (distance, *feature, type(target).__name__, repr(target))

        chosen = sorted(range(len(reference_values)), key=key)[:neighbors]
        values = [reference_values[i] for i in chosen]
        row_counts = _counts(values, class_values, unknown_policy)
        counts.append(row_counts)
        probabilities.append(_smooth(row_counts, alpha))
    return {"schema_version": METHOD_VERSION, "class_values": list(class_values),
            "reference_support": len(reference_values), "neighbors": neighbors,
            "alpha": alpha, "unknown_policy": unknown_policy, "counts": counts,
            "probability": probabilities,
            "distance_policy": "exact_binary64_squared_euclidean",
            "distance_ties": "canonical_encoded_donor_then_target_type_repr"}


def point_from_probability(probabilities: list[list[float]], class_values: list) -> list:
    """Argmax followed by target type/repr ties; never infer probability from a point."""
    _classes(class_values)
    if type(probabilities) is not list:
        raise ValueError("probability rows must be a list")
    order = sorted(range(len(class_values)),
                   key=lambda i: (type(class_values[i]).__name__, repr(class_values[i])))
    result = []
    for row in probabilities:
        if type(row) is not list or len(row) != len(class_values) or any(
            type(p) not in (int, float) or not math.isfinite(p) or not 0 <= p <= 1 for p in row
        ) or abs(math.fsum(row) - 1) > 1e-12:
            raise ValueError("valid finite class probabilities required")
        chosen = max(order, key=lambda i: row[i])
        result.append(class_values[chosen])
    return result


def predict_attribute_probability_v2(
    release: object, background: object, query: object, schema: object, task: object,
    *, params: dict, query_ids: list[str], expected: dict,
) -> tuple[dict, dict]:
    """Explicit schema adapter; fit encoding on visible B, query K only, fixed ontology."""
    from shadow_zoo import artifacts
    from shadow_zoo.input_contracts import validate_table
    from shadow_zoo.preprocessing import fitted

    required = {"method", "reference_role", "alpha", "neighbors", "unknown_policy",
                "ontology_provenance"}
    if type(params) is not dict or set(params) != required or params["method"] not in {
        "marginal_probability", "neighbor_probability"
    } or params["reference_role"] not in {"background", "release"}:
        raise ValueError("explicit categorical probability setting required")
    if task.target not in schema.categorical:
        raise ValueError("categorical target required")
    validate_query_ids(query_ids)
    if len(query_ids) != len(query):
        raise ValueError("query ID/row alignment differs")
    for role, table in (("release", release), ("background", background), ("query", query)):
        validate_table(table, task.query_schema(schema) if role == "query" else schema,
                       method=METHOD_VERSION, role=role)
    if not len(background):
        raise ValueError("visible B preprocessing reference cannot be empty")
    authority = params["ontology_provenance"]
    if type(authority) is not dict or set(authority) != {"kind", "source_sha256"} or (
        authority["kind"] not in {"public_schema_metadata", "development_B", "visible_C"}
    ) or type(authority["source_sha256"]) is not str or len(authority["source_sha256"]) != 64 or (
        set(authority["source_sha256"]) - set("0123456789abcdef")
    ):
        raise ValueError("prespecified permitted ontology provenance required")
    if expected.get("target") != task.target or expected.get("known_columns") != list(
        task.known_columns
    ) or expected.get("output_scale") != "probability" or expected.get("domain", {}).get(
        "kind"
    ) != "category":
        raise ValueError("expected probability task contract differs")
    reference = background if params["reference_role"] == "background" else release
    target_values = reference[task.target].to_numpy().tolist()
    classes = expected["domain"]["values"]
    _counts(target_values, classes, params["unknown_policy"])
    _alpha(params["alpha"])
    origin = {"kind": "development_B" if params["reference_role"] == "background" else "visible_C",
              "source_sha256": artifacts.fingerprint({
                  "reference": reference.to_dict("records"),
                  "visible_B": background.to_dict("records")}),
              "setting_sha256": artifacts.fingerprint(params)}
    header = {"schema_version": "attribute-prediction-batch-v2", "tag": "categorical_probability",
              **expected, "query_ids": [], "origin": origin, "payload": []}
    # Empty tagged batch validates the fixed output metadata before any neighbor calculation.
    AttributePredictionBatchV2(header, expected=expected)
    if params["method"] == "marginal_probability":
        if params["neighbors"] is not None:
            raise ValueError("marginal setting requires neighbors=null")
        computed = marginal_probability(target_values, classes, alpha=params["alpha"],
                                        unknown_policy=params["unknown_policy"])
        probabilities = [list(computed["probability"]) for _ in query_ids]
        encoding = None
    else:
        rows = background.to_dict("records")
        canonical_B = background.iloc[sorted(
            range(len(background)), key=lambda i: tuple(
                (type(rows[i][column]).__name__, repr(rows[i][column]))
                for column in schema.columns
            ),
        )].reset_index(drop=True)
        state = fitted(canonical_B, schema, task.known_columns)
        computed = neighbor_probability(
            state.transform(reference).tolist(), target_values, state.transform(query).tolist(),
            classes, neighbors=params["neighbors"], alpha=params["alpha"],
            unknown_policy=params["unknown_policy"],
        )
        probabilities = computed["probability"]
        encoding = state.as_dict()
    points = point_from_probability(probabilities, classes)
    raw = {**header, "query_ids": list(query_ids), "payload": probabilities}
    probability_batch = AttributePredictionBatchV2(raw, expected=expected)
    point_expected = {key: value for key, value in expected.items()
                      if key not in {"ontology_sha256", "class_order"}}
    point_expected["output_scale"] = "target_value"
    point_raw = {"schema_version": "attribute-prediction-batch-v2", "tag": "point",
                 **point_expected, "query_ids": list(query_ids),
                 "origin": origin, "payload": points}
    point_batch = AttributePredictionBatchV2(point_raw, expected=point_expected)
    return {"probability": probability_batch, "point": point_batch}, {
        "method_version": METHOD_VERSION, "setting": copy.deepcopy(params),
        "fit_scope": "visible_reference_only_no_query_truth",
        "ontology_provenance": copy.deepcopy(authority), "query_target_visible": False,
        "encoding_row_order_policy": "canonical_visible_B_rows",
        "preprocessing": encoding, "count_result": computed,
        "point_ties": "maximum_probability_then_target_type_repr",
        "calibrated_classifier_used": False,
    }
