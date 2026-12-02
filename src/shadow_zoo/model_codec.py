"""Opt-in Zoo-original strict JSON payload codec, separate from fit authentication."""

from __future__ import annotations

import hashlib
import json
import math
import re

import numpy as np

from .contracts import TableSchema

SCHEMA_VERSION = "shadow-zoo-model-payload-v2"
CODEC_ID = "shadow-zoo.strict-json-model"
CODEC_VERSION = "1"
SAFE_INTEGER = 2**53 - 1
KINDS = ("empirical", "logistic", "visible_selector")


class ModelCodecError(ValueError):
    """The payload violates the selected data-only codec contract."""

    code = "invalid_model_codec"


class UnsupportedCodecError(ModelCodecError):
    """No audited JSON codec exists for the requested kind or native object."""

    code = "unsupported_codec"


def _fail(field: str) -> None:
    raise ModelCodecError(f"Invalid model codec field: {field}")


def _object(value: object, fields: set[str], field: str) -> dict:
    if type(value) is not dict or set(value) != fields:
        _fail(field)
    return value


def _integer(value: object, field: str, minimum: int = -SAFE_INTEGER) -> int:
    if type(value) is not int or not minimum <= value <= SAFE_INTEGER:
        _fail(field)
    return value


def _number(value: object, field: str) -> float:
    if type(value) is int:
        _integer(value, field)
    elif type(value) is not float or not math.isfinite(value):
        _fail(field)
    return 0.0 if value == 0 else float(value)


def _plain(value: object) -> object:
    if value is None or type(value) in (str, bool):
        return value
    if type(value) is int:
        return _integer(value, "plain integer")
    if type(value) is float:
        return _number(value, "plain number")
    if type(value) in (list, tuple):
        return [_plain(item) for item in value]
    if type(value) is dict and all(type(key) is str for key in value):
        return {key: _plain(item) for key, item in value.items()}
    _fail("plain value type")


def _array(value: object, rank: int, field: str) -> dict:
    if type(value) is np.ndarray:
        if value.dtype.name not in ("float64", "float32", "int64", "int32"):
            _fail(field + ".dtype")
        value = value.tolist()
    if type(value) not in (list, tuple) or not value:
        _fail(field + ".shape")
    if rank == 1:
        shape = [len(value)]
        data = [_number(item, field) for item in value]
    else:
        if any(type(row) not in (list, tuple) or not row for row in value):
            _fail(field + ".shape")
        width = len(value[0])
        if any(len(row) != width for row in value):
            _fail(field + ".shape")
        shape = [len(value), width]
        data = [_number(item, field) for row in value for item in row]
    return {"dtype": "float64", "shape": shape, "data": data}


def _unarray(value: object, rank: int, field: str) -> list:
    value = _object(value, {"dtype", "shape", "data"}, field)
    shape, data = value["shape"], value["data"]
    if value["dtype"] != "float64" or type(shape) is not list or len(shape) != rank:
        _fail(field + ".dtype/shape")
    for size in shape:
        _integer(size, field + ".shape", 1)
    if type(data) is not list or len(data) != math.prod(shape):
        _fail(field + ".data")
    if any(type(item) is not float for item in data):
        _fail(field + ".binary64")
    data = [_number(item, field) for item in data]
    return data if rank == 1 else [data[i : i + shape[1]] for i in range(0, len(data), shape[1])]


def _schema(value: object) -> TableSchema:
    value = _object(value, {"columns", "numeric", "categorical"}, "schema")
    if any(type(v) not in (list, tuple) for v in value.values()):
        _fail("schema ordered arrays")
    if any(type(c) is not str or not c for v in value.values() for c in v):
        _fail("schema column")
    try:
        return TableSchema.from_dict(value)
    except ValueError:
        _fail("schema classification")


def _empirical(state: dict) -> dict:
    fields = {"schema", "params", "seed", "records", "formal_privacy_guarantee"}
    if type(state.get("params")) is dict and state["params"].get("mechanism") == "copula":
        fields.add("covariance")
    _object(state, fields, "empirical payload")
    schema = _schema(state["schema"])
    params = _object(state["params"], {"mechanism", "rounding"}, "params")
    if params["mechanism"] not in ("bootstrap", "marginals", "copula", "rounded_bootstrap"):
        _fail("mechanism")
    rounding = params["rounding"]
    if type(rounding) is not dict or any(
        type(c) is not str or c not in schema.numeric for c in rounding
    ):
        _fail("rounding")
    for step in rounding.values():
        if _number(step, "rounding step") <= 0:
            _fail("rounding step")
    _integer(state["seed"], "seed", 0)
    if state["formal_privacy_guarantee"] is not None:
        _fail("formal_privacy_guarantee")
    records = state["records"]
    if type(records) not in (list, tuple) or not records:
        _fail("records")
    records = [_plain(_object(row, set(schema.columns), "record columns")) for row in records]
    for column in schema.columns:
        values = [row[column] for row in records]
        if column in schema.numeric:
            for value in values:
                _number(value, "numeric record")
        elif not all(type(value) is str for value in values):
            for value in values:
                _number(value, "categorical record")
    result = {
        "schema": schema.as_dict(),
        "params": _plain(params),
        "seed": state["seed"],
        "records": records,
        "formal_privacy_guarantee": None,
    }
    if "covariance" in fields:
        if not schema.numeric:
            _fail("copula numeric schema")
        array = _array(state["covariance"], 2, "covariance")
        if array["shape"] != [len(schema.numeric)] * 2:
            _fail("covariance shape")
        matrix = np.array(array["data"], dtype=float).reshape(array["shape"])
        try:
            with np.errstate(all="raise"):
                eigenvalues = np.linalg.eigvalsh(matrix)
                valid = (
                    np.allclose(matrix, matrix.T)
                    and np.isfinite(eigenvalues).all()
                    and eigenvalues.min() >= 0
                )
            if not valid:
                _fail("covariance symmetry/PSD")
        except (np.linalg.LinAlgError, FloatingPointError):
            _fail("covariance spectrum")
        result["covariance"] = array
    return result


def _learner(state: dict, kind: str) -> dict:
    fields = {"kind", "mean", "scale", "coefficient", "intercept", "training_worlds", "seed"}
    fields |= {"training_rows"} if kind == "logistic" else {"tie_rule", "objective"}
    _object(state, fields, "learner payload")
    if state["kind"] != kind:
        _fail("learner kind")
    mean = _array(state["mean"], 1, "mean")
    scale = _array(state["scale"], 1, "scale")
    coefficient = _array(state["coefficient"], 1 if kind == "logistic" else 2, "coefficient")
    if mean["shape"] != scale["shape"] or any(value <= 0 for value in scale["data"]):
        _fail("scale")
    _integer(state["seed"], "seed", 0)
    _integer(state["training_worlds"], "training_worlds", 1)
    result = {
        "kind": kind,
        "mean": mean,
        "scale": scale,
        "coefficient": coefficient,
        "training_worlds": state["training_worlds"],
        "seed": state["seed"],
    }
    if kind == "logistic":
        if coefficient["shape"] != mean["shape"]:
            _fail("coefficient dimension")
        _integer(state["training_rows"], "training_rows", 1)
        if state["training_worlds"] > state["training_rows"]:
            _fail("training counts")
        result.update(
            intercept=_number(state["intercept"], "intercept"), training_rows=state["training_rows"]
        )
    else:
        intercept = _array(state["intercept"], 1, "intercept")
        if (
            coefficient["shape"][1:] != mean["shape"]
            or intercept["shape"] != coefficient["shape"][:1]
        ):
            _fail("selector dimension")
        if (
            state["tie_rule"] != "first_declared_feature"
            or state["objective"] != "selection_world_auc"
        ):
            _fail("selector tie/objective")
        result.update(intercept=intercept, tie_rule=state["tie_rule"], objective=state["objective"])
    return result


def _dispatch(kind: object, codec_id: object, codec_version: object) -> None:
    if (
        type(kind) is not str
        or kind not in KINDS
        or type(codec_id) is not str
        or codec_id != CODEC_ID
        or type(codec_version) is not str
        or codec_version != CODEC_VERSION
    ):
        raise UnsupportedCodecError("Unsupported model codec/kind/version")


def _bytes(document: dict) -> bytes:
    return json.dumps(document, sort_keys=True, allow_nan=False).encode("utf-8")


def encode_model(
    state: dict,
    *,
    kind: str,
    codec_id: str = CODEC_ID,
    codec_version: str = CODEC_VERSION,
) -> bytes:
    """Serialize only the selected typed payload, never a full provenance binding."""
    _dispatch(kind, codec_id, codec_version)
    if type(state) is not dict:
        raise UnsupportedCodecError("Native model has no selected JSON state codec")
    try:
        payload = _empirical(state) if kind == "empirical" else _learner(state, kind)
        return _bytes(
            {
                "schema_version": SCHEMA_VERSION,
                "codec_id": CODEC_ID,
                "codec_version": CODEC_VERSION,
                "kind": kind,
                "payload": payload,
            }
        )
    except ModelCodecError:
        raise
    except (RecursionError, OverflowError, TypeError, ValueError, FloatingPointError):
        _fail("payload structure")


def _pairs(pairs: list[tuple[str, object]]) -> dict:
    result = {}
    for key, value in pairs:
        if key in result:
            _fail("duplicate JSON key")
        result[key] = value
    return result


def _constant(value: str) -> None:
    _fail("nonfinite JSON constant")


def _float(value: str) -> float:
    return _number(float(value), "JSON binary64")


def decode_model(
    data: bytes,
    *,
    expected_kind: str | None = None,
    expected_sha256: str | None = None,
) -> dict:
    """Load data-only state; an expected SHA refers to canonical model bytes."""
    if type(data) is not bytes:
        _fail("UTF8 bytes")
    try:
        document = json.loads(
            data.decode("utf-8"),
            object_pairs_hook=_pairs,
            parse_constant=_constant,
            parse_float=_float,
        )
        _plain(document)  # Finite/safe scalar checks also cover subsequently rejected fields.
        document = _object(
            document, {"schema_version", "codec_id", "codec_version", "kind", "payload"}, "root"
        )
        if document["schema_version"] != SCHEMA_VERSION:
            _fail("schema_version")
        kind = document["kind"]
        _dispatch(kind, document["codec_id"], document["codec_version"])
        if expected_kind is not None:
            _dispatch(expected_kind, CODEC_ID, CODEC_VERSION)
            if expected_kind != kind:
                _fail("expected_kind")
        payload = document["payload"]
        if type(payload) is not dict:
            _fail("payload")
        arrays = (
            {"covariance": 2}
            if kind == "empirical"
            else {
                "mean": 1,
                "scale": 1,
                "coefficient": 1 if kind == "logistic" else 2,
            }
        )
        if kind == "visible_selector":
            arrays["intercept"] = 1
        state = {
            key: _unarray(value, arrays[key], key) if key in arrays else value
            for key, value in payload.items()
        }
        canonical = encode_model(state, kind=kind)
        if expected_sha256 is not None:
            if (
                type(expected_sha256) is not str
                or re.fullmatch(r"[0-9a-f]{64}", expected_sha256) is None
            ):
                _fail("expected_sha256")
            if hashlib.sha256(canonical).hexdigest() != expected_sha256:
                _fail("canonical digest mismatch")
        return state
    except ModelCodecError:
        raise
    except (UnicodeError, ValueError, TypeError, RecursionError, OverflowError):
        _fail("JSON structure")


def model_digest(state: dict, *, kind: str) -> str:
    """SHA256 of the canonical typed model bytes, distinct from binding/file SHA."""
    return hashlib.sha256(encode_model(state, kind=kind)).hexdigest()
