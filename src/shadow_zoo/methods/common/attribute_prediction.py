"""Schema-general immutable prediction data; no evaluation/truth dependency."""

from __future__ import annotations

import hashlib
import json
import math
import struct
from dataclasses import dataclass

PREDICTION_VERSION = "attribute-prediction-batch-v2"
NORMALIZATION_ATOL = 1e-12


def canonical_prediction_bytes(value: object) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
                      allow_nan=False).encode()


def prediction_digest(value: object) -> str:
    return hashlib.sha256(canonical_prediction_bytes(value)).hexdigest()


def _name(value: object) -> None:
    if type(value) is not str or not value.strip():
        raise ValueError("nonblank text required")


def _digest(value: object) -> None:
    if type(value) is not str or len(value) != 64 or set(value) - set("0123456789abcdef"):
        raise ValueError("lowercase SHA-256 required")


def _number(value: object) -> bool:
    try:
        return type(value) in (int, float) and math.isfinite(value)
    except OverflowError:
        return False


def _scalar(value: object) -> bool:
    return type(value) in (str, int) or type(value) is float and math.isfinite(value)


def typed_class_key(value: object) -> bytes:
    """Z04 typed scalar codec, including arbitrary integers and canonical float zero."""
    if type(value) is str:
        token = {"type": "string", "value": value}
    elif type(value) is int:
        token = {"type": "integer", "value": str(value)}
    elif type(value) is float and math.isfinite(value):
        token = {"type": "float64", "value": struct.pack(">d", 0.0 if value == 0 else value).hex()}
    else:
        raise ValueError("unsupported typed class scalar")
    return canonical_prediction_bytes(token)


def validate_query_ids(query_ids: list[str]) -> None:
    """Opaque unique string IDs, including a legitimate empty batch."""
    if type(query_ids) is not list:
        raise ValueError("query IDs must be a list")
    for identifier in query_ids:
        _name(identifier)
    if len(set(query_ids)) != len(query_ids):
        raise ValueError("duplicate query ID")


def query_join_indices(actual_ids: list[str], requested_ids: list[str]) -> list[int]:
    """Explicit bijective ID join, never a shape-only permutation."""
    validate_query_ids(actual_ids)
    validate_query_ids(requested_ids)
    if set(actual_ids) != set(requested_ids):
        raise ValueError("query ID universe differs")
    positions = {identifier: i for i, identifier in enumerate(actual_ids)}
    return [positions[identifier] for identifier in requested_ids]


def _domain(domain: dict) -> None:
    if type(domain) is not dict or domain.get("kind") not in {"real", "integer", "category"}:
        raise ValueError("unknown domain")
    if domain["kind"] == "category":
        if set(domain) != {"kind", "values"} or type(domain["values"]) is not list:
            raise ValueError("declared categorical domain required")
        values = domain["values"]
        if not values or any(not _scalar(v) for v in values):
            raise ValueError("nonempty finite typed category values required")
        if len({typed_class_key(v) for v in values}) != len(values):
            raise ValueError("duplicate category values")
    elif set(domain) != {"kind", "bounds"} or not (
        domain["bounds"] is None or type(domain["bounds"]) is list
        and len(domain["bounds"]) == 2 and all(_number(v) for v in domain["bounds"])
        and domain["bounds"][0] <= domain["bounds"][1]
    ):
        raise ValueError("explicit numeric bounds or null required")


def _in_domain(value: object, domain: dict) -> bool:
    if domain["kind"] == "category":
        return _scalar(value) and typed_class_key(value) in {
            typed_class_key(v) for v in domain["values"]
        }
    if not _number(value) or domain["kind"] == "integer" and type(value) is not int:
        return False
    bounds = domain["bounds"]
    return bounds is None or bounds[0] <= value <= bounds[1]


def _probabilities(values: object, size: int, *, upper_one: bool = True) -> float:
    if type(values) is not list or len(values) != size or not values:
        raise ValueError("nonempty aligned probability vector required")
    if any(not _number(p) or p < 0 or upper_one and p > 1 for p in values):
        raise ValueError("finite probabilities in [0,1] required")
    try:
        total = math.fsum(values)
    except OverflowError:
        raise ValueError("probability sum outside absolute tolerance") from None
    if abs(total - 1) > NORMALIZATION_ATOL:
        raise ValueError("probability sum outside absolute tolerance")
    return total


@dataclass(frozen=True, init=False)
class AttributePredictionBatchV2:
    """Only validated construction; stores detached normalized data and input hash."""

    _encoded: bytes

    def __init__(self, value: dict, *, expected: dict):
        canonical_prediction_bytes(value)  # Reject nonfinite JSON even in provenance.
        if type(value) is not dict or type(expected) is not dict:
            raise ValueError("prediction and expected contract objects required")
        fields = {"schema_version", "tag", "target", "known_columns", "query_ids", "unit",
                  "domain", "output_scale", "origin", "payload"}
        tag = value.get("tag")
        if tag == "categorical_probability":
            fields |= {"ontology_sha256", "class_order"}
        if set(value) != fields or value["schema_version"] != PREDICTION_VERSION:
            raise ValueError("prediction fields/version differ")
        if tag not in {"point", "categorical_probability", "numeric_discrete_distribution"}:
            raise ValueError("unknown prediction tag")
        contract_fields = {"target", "known_columns", "unit", "domain", "output_scale"}
        if tag == "categorical_probability":
            contract_fields |= {"ontology_sha256", "class_order"}
        if set(expected) != contract_fields or any(
            canonical_prediction_bytes(value[k]) != canonical_prediction_bytes(expected[k])
            for k in expected
        ):
            raise ValueError("prediction target/K/domain/unit/scale/ontology contract differs")
        for field in ("target", "unit", "output_scale"):
            _name(value[field])
        known = value["known_columns"]
        validate_query_ids(known)
        if value["target"] in known:
            raise ValueError("target cannot be a known query column")
        validate_query_ids(value["query_ids"])
        _domain(value["domain"])
        origin = value["origin"]
        if type(origin) is not dict or set(origin) != {"kind", "source_sha256", "setting_sha256"}:
            raise ValueError("explicit permitted input provenance required")
        if origin["kind"] not in {"public_schema_metadata", "development_B", "visible_C"}:
            raise ValueError("prediction cannot originate from query truth")
        _digest(origin["source_sha256"])
        _digest(origin["setting_sha256"])
        payload = value["payload"]
        if type(payload) is not list or len(payload) != len(value["query_ids"]):
            raise ValueError("prediction row shape differs")
        normalized = json.loads(canonical_prediction_bytes(value))
        if tag == "point":
            if value["output_scale"] != "target_value" or any(
                not _in_domain(v, value["domain"]) for v in payload
            ):
                raise ValueError("invalid point prediction")
        elif tag == "categorical_probability":
            if value["domain"]["kind"] != "category" or value["output_scale"] != "probability":
                raise ValueError("categorical probability domain/scale differs")
            _digest(value["ontology_sha256"])
            classes = value["class_order"]
            validate_query_ids(classes)
            if len(classes) != len(value["domain"]["values"]):
                raise ValueError("class axis/domain cardinality differs")
            for probabilities in payload:
                _probabilities(probabilities, len(classes))
            # Categorical raw values retained; numeric mass normalization is not applied.
        else:
            if value["domain"]["kind"] not in {"real", "integer"} or (
                value["output_scale"] != "probability_mass"
            ):
                raise ValueError("numeric distribution domain/scale differs")
            for index, row in enumerate(payload):
                if type(row) is not dict or set(row) != {"support", "probability"}:
                    raise ValueError("numeric support/probability row required")
                support = row["support"]
                if type(support) is not list or not support or any(
                    not _in_domain(x, value["domain"]) for x in support
                ) or any(a >= b for a, b in zip(support, support[1:])):
                    raise ValueError(
                        "support must be finite strictly increasing unique domain values"
                    )
                total = _probabilities(row["probability"], len(support), upper_one=False)
                normalized["payload"][index]["probability"] = [
                    p / total for p in row["probability"]
                ]
        normalized["input_sha256"] = prediction_digest(value)
        normalized["normalization_policy"] = (
            "divide_by_accepted_row_sum_atol_1e-12_rtol_0" if tag == "numeric_discrete_distribution"
            else "none_raw_payload_preserved"
        )
        object.__setattr__(self, "_encoded", canonical_prediction_bytes(normalized))

    @classmethod
    def from_dict(
        cls, value: dict, *, expected: dict, original_input: dict
    ) -> AttributePredictionBatchV2:
        result = cls(original_input, expected=expected)
        if canonical_prediction_bytes(value) != result._encoded:
            raise ValueError("saved payload/input hash binding differs")
        return result

    def as_dict(self) -> dict:
        return json.loads(self._encoded)

    @property
    def sha256(self) -> str:
        return hashlib.sha256(self._encoded).hexdigest()

    def align(self, query_ids: list[str]) -> list:
        """Return detached payload in an explicitly joined ID order."""
        value = self.as_dict()
        return [value["payload"][i] for i in query_join_indices(value["query_ids"], query_ids)]


def validate_prediction_batch(value: dict, *, expected: dict) -> AttributePredictionBatchV2:
    return AttributePredictionBatchV2(value, expected=expected)
