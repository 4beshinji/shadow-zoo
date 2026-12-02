"""AA06 Zoo-original codec fixtures; no fit/custody or paper fidelity approval."""

import copy
import hashlib
import json
import math

import numpy as np
import pandas as pd
import pytest

from shadow_zoo.artifacts import json_bytes
from shadow_zoo.contracts import TableSchema
from shadow_zoo.learning import predict_logistic, predict_selector
from shadow_zoo.methods.generators.empirical.lifecycle import sample_empirical
from shadow_zoo.model_codec import (
    CODEC_ID,
    CODEC_VERSION,
    SAFE_INTEGER,
    ModelCodecError,
    UnsupportedCodecError,
    decode_model,
    encode_model,
    model_digest,
)


def empirical(mechanism="bootstrap"):
    state = {
        "schema": {
            "columns": ["category", "value"],
            "numeric": ["value"],
            "categorical": ["category"],
        },
        "params": {
            "mechanism": mechanism,
            "rounding": {"value": 0.5} if mechanism == "rounded_bootstrap" else {},
        },
        "seed": 7,
        "records": [
            {"value": -0.0, "category": "a"},
            {"category": "b", "value": 1.25},
            {"category": "a", "value": 3},
        ],
        "formal_privacy_guarantee": None,
    }
    if mechanism == "copula":
        state["covariance"] = [[1.0]]
    return state


def logistic(width=2):
    return {
        "kind": "logistic",
        "mean": [0.0] * width,
        "scale": [2.0] * width,
        "coefficient": [0.5] * width,
        "intercept": -0.0,
        "training_rows": 6,
        "training_worlds": 2,
        "seed": 11,
    }


def selector(tie=False):
    return {
        "kind": "visible_selector",
        "mean": [0.0, 1.0],
        "scale": [1.0, 2.0],
        "coefficient": [[0.0, 0.0], [0.0, 0.0]] if tie else [[1.0, 0.0], [-1.0, 0.0]],
        "intercept": [0.0, 0.0],
        "training_worlds": 3,
        "seed": 13,
        "tie_rule": "first_declared_feature",
        "objective": "selection_world_auc",
    }


def wire(kind="logistic"):
    state = {"logistic": logistic, "visible_selector": selector, "empirical": empirical}[kind]()
    return json.loads(encode_model(state, kind=kind))


def load(value, **kwargs):
    return decode_model(json.dumps(value, allow_nan=True).encode(), **kwargs)


@pytest.mark.parametrize(
    "kind,state",
    [
        ("empirical", empirical()),
        ("logistic", logistic(1)),
        ("logistic", logistic()),
        ("visible_selector", selector()),
        ("visible_selector", selector(True)),
    ],
)
def test_roundtrip_canonical_bytes_digest_and_no_alias(kind, state):
    before = copy.deepcopy(state)
    encoded = encode_model(state, kind=kind)
    expected = hashlib.sha256(encoded).hexdigest()
    decoded = decode_model(encoded, expected_kind=kind, expected_sha256=expected)
    assert encode_model(decoded, kind=kind) == encoded
    assert model_digest(state, kind=kind) == expected
    assert state == before
    if kind == "empirical":
        decoded["records"][0]["category"] = "changed"
        assert state["records"][0]["category"] == "a"
    else:
        decoded["mean"][0] = 100
        assert state["mean"][0] == 0.0


def test_literal_canonical_oracle_and_negative_zero_scope():
    state = logistic(1)
    expected = {
        "schema_version": "shadow-zoo-model-payload-v2",
        "codec_id": "shadow-zoo.strict-json-model",
        "codec_version": "1",
        "kind": "logistic",
        "payload": {
            "kind": "logistic",
            "mean": {"dtype": "float64", "shape": [1], "data": [0.0]},
            "scale": {"dtype": "float64", "shape": [1], "data": [2.0]},
            "coefficient": {"dtype": "float64", "shape": [1], "data": [0.5]},
            "intercept": 0.0,
            "training_rows": 6,
            "training_worlds": 2,
            "seed": 11,
        },
    }
    encoded = encode_model(state, kind="logistic")
    assert encoded == json.dumps(expected, sort_keys=True, allow_nan=False).encode()
    assert b"-0.0" not in encoded
    assert math.copysign(1.0, state["intercept"]) == -1
    assert json_bytes({"z": -0.0, "text": "日本"}) == '{"text": "日本", "z": -0.0}\n'.encode()
    assert CODEC_ID == "shadow-zoo.strict-json-model" and CODEC_VERSION == "1"


def test_noncanonical_input_digest_is_canonical_not_file_digest():
    value = wire()
    canonical = encode_model(logistic(), kind="logistic")
    noncanonical = json.dumps(value, indent=3).encode()
    assert noncanonical != canonical
    digest = hashlib.sha256(canonical).hexdigest()
    assert (
        encode_model(decode_model(noncanonical, expected_sha256=digest), kind="logistic")
        == canonical
    )
    with pytest.raises(ModelCodecError):
        decode_model(noncanonical, expected_sha256=hashlib.sha256(noncanonical).hexdigest())


@pytest.mark.parametrize("mechanism", ["bootstrap", "marginals", "copula", "rounded_bootstrap"])
def test_empirical_fixed_seed_sample_preserves_values_order_and_rng(mechanism):
    state = empirical(mechanism)
    decoded = decode_model(encode_model(state, kind="empirical"))
    assert list(decoded["schema"]["columns"]) == ["category", "value"]
    assert decoded["records"] == state["records"]
    pd.testing.assert_frame_equal(
        sample_empirical(state, 17, 101), sample_empirical(decoded, 17, 101)
    )
    if mechanism != "copula":
        assert "covariance" not in decoded


def test_two_numeric_copula_roundtrip_and_order():
    state = empirical("copula")
    state["schema"] = {"columns": ["y", "x"], "numeric": ["x", "y"], "categorical": []}
    state["records"] = [{"y": 4.0, "x": 1.0}, {"y": 3.0, "x": 2.0}, {"y": 1.0, "x": 3.0}]
    state["covariance"] = [[1.0, 0.25], [0.25, 1.0]]
    decoded = decode_model(encode_model(state, kind="empirical"))
    assert TableSchema.from_dict(decoded["schema"]).numeric == ("x", "y")
    pd.testing.assert_frame_equal(
        sample_empirical(state, 11, 31), sample_empirical(decoded, 11, 31)
    )


@pytest.mark.parametrize("width", [1, 2])
def test_logistic_fixed_coefficients_match_before_after_and_formula(width):
    state = logistic(width)
    features = np.array([[0.0] * width, [2.0] * width, [-2.0] * width])
    decoded = decode_model(encode_model(state, kind="logistic"))
    before = predict_logistic(state, features, np.array([]))
    after = predict_logistic(decoded, features, np.array([]))
    np.testing.assert_array_equal(before, after)
    np.testing.assert_allclose(after, 1 / (1 + np.exp(-np.array([0.0, width * 0.5, -width * 0.5]))))


@pytest.mark.parametrize(
    "tie,descriptor,chosen",
    [(True, [5.0, 2.0], 0), (False, [5.0, 2.0], 0), (False, [-5.0, 2.0], 1)],
)
def test_selector_coefficients_feature_order_and_first_tie(tie, descriptor, chosen):
    state = selector(tie)
    features = np.array([[0.9, -4.0], [0.8, -3.0]])
    decoded = decode_model(encode_model(state, kind="visible_selector"))
    before = predict_selector(state, features, np.array(descriptor))
    after = predict_selector(decoded, features, np.array(descriptor))
    np.testing.assert_array_equal(before, after)
    np.testing.assert_array_equal(after, features[:, chosen])


@pytest.mark.parametrize("dtype", ["float64", "float32", "int64", "int32"])
def test_numeric_ndarrays_are_explicitly_normalized_to_binary64(dtype):
    state = logistic()
    for name in ["mean", "scale", "coefficient"]:
        state[name] = np.array([1, 2], dtype=dtype)
    encoded = encode_model(state, kind="logistic")
    assert json.loads(encoded)["payload"]["mean"] == {
        "dtype": "float64",
        "shape": [2],
        "data": [1.0, 2.0],
    }
    assert encode_model(decode_model(encoded), kind="logistic") == encoded


def test_tuples_normalize_in_order_and_plain_numeric_types_stay_distinct():
    state = logistic()
    state["mean"] = (0.0, 1.0)
    assert decode_model(encode_model(state, kind="logistic"))["mean"] == [0.0, 1.0]
    one, other = empirical(), empirical()
    one["records"][0]["value"] = 1
    other["records"][0]["value"] = 1.0
    assert encode_model(one, kind="empirical") != encode_model(other, kind="empirical")
    one["records"] = tuple(one["records"])
    one["schema"]["columns"] = tuple(one["schema"]["columns"])
    assert isinstance(decode_model(encode_model(one, kind="empirical"))["records"], list)


@pytest.mark.parametrize(
    "payload",
    [
        b"NaN",
        b"Infinity",
        b"-Infinity",
        b"1e400",
        b'{"a":[1e400]}',
        b'{"x":1,"x":2}',
        b'{"outer":{"x":1,"x":2}}',
        b"\xff",
        b"{bad",
        b"[" * 2000 + b"0" + b"]" * 2000,
        b"1" * 6000,
    ],
)
def test_parse_failures_are_explicit_and_never_reach_consumer(payload):
    calls = []
    with pytest.raises(ModelCodecError) as caught:
        state = decode_model(payload)
        calls.append(state)
    assert caught.value.code == "invalid_model_codec"
    assert not calls


@pytest.mark.parametrize("bad", [None, "{}", bytearray(b"{}"), {}, 1])
def test_loader_requires_utf8_bytes(bad):
    with pytest.raises(ModelCodecError):
        decode_model(bad)


@pytest.mark.parametrize(
    "field,value",
    [
        ("schema_version", "unknown"),
        ("codec_id", "pickle"),
        ("codec_version", "2"),
        ("codec_version", True),
        ("kind", "rf"),
        ("kind", []),
        ("payload", None),
    ],
)
def test_unknown_root_version_kind_or_type(field, value):
    document = wire()
    document[field] = value
    with pytest.raises(ModelCodecError):
        load(document)


@pytest.mark.parametrize(
    "field", ["schema_version", "codec_id", "codec_version", "kind", "payload"]
)
def test_all_root_fields_required_and_no_extras(field):
    document = wire()
    del document[field]
    with pytest.raises(ModelCodecError):
        load(document)
    document = wire()
    document["extra"] = 1
    with pytest.raises(ModelCodecError):
        load(document)


@pytest.mark.parametrize("kind", ["empirical", "logistic", "visible_selector"])
def test_exact_kind_payload_fields_and_missing_each_field(kind):
    document = wire(kind)
    for field in list(document["payload"]):
        malformed = copy.deepcopy(document)
        del malformed["payload"][field]
        with pytest.raises(ModelCodecError):
            load(malformed)
    document["payload"]["extra"] = None
    with pytest.raises(ModelCodecError):
        load(document)


@pytest.mark.parametrize(
    "field,value",
    [
        ("seed", True),
        ("seed", 1.0),
        ("seed", -1),
        ("seed", SAFE_INTEGER + 1),
        ("training_rows", False),
        ("training_rows", 0),
        ("training_worlds", 0),
        ("training_worlds", 7),
        ("intercept", True),
        ("intercept", float("nan")),
        ("intercept", float("inf")),
        ("kind", "visible_selector"),
    ],
)
def test_logistic_scalar_counts_and_kind_load_refusals(field, value):
    document = wire()
    document["payload"][field] = value
    with pytest.raises(ModelCodecError):
        load(document)


@pytest.mark.parametrize("field", ["mean", "scale", "coefficient"])
@pytest.mark.parametrize(
    "fault",
    [
        "bool_shape",
        "float_shape",
        "zero_shape",
        "wrong_length",
        "rank",
        "dtype",
        "extra",
        "bool_data",
        "integer_data",
        "nan",
        "infinity",
    ],
)
def test_numeric_array_wire_type_finite_shape_refusals(field, fault):
    document = wire()
    array = document["payload"][field]
    if fault == "bool_shape":
        array["shape"] = [True]
    elif fault == "float_shape":
        array["shape"] = [2.0]
    elif fault == "zero_shape":
        array["shape"] = [0]
    elif fault == "wrong_length":
        array["shape"] = [3]
    elif fault == "rank":
        array["shape"] = [1, 2]
    elif fault == "dtype":
        array["dtype"] = "float128"
    elif fault == "extra":
        array["extra"] = None
    else:
        array["data"][0] = {
            "bool_data": True,
            "integer_data": 1,
            "nan": float("nan"),
            "infinity": float("inf"),
        }[fault]
    with pytest.raises(ModelCodecError):
        load(document)


@pytest.mark.parametrize("scale", [0.0, -1.0])
@pytest.mark.parametrize("kind", ["logistic", "visible_selector"])
def test_nonpositive_scales_refused_at_load(kind, scale):
    document = wire(kind)
    document["payload"]["scale"]["data"][0] = scale
    with pytest.raises(ModelCodecError):
        load(document)


@pytest.mark.parametrize(
    "fault", ["coefficient_width", "intercept_width", "tie", "objective", "bool_worlds"]
)
def test_selector_dimensions_and_declared_semantics(fault):
    document = wire("visible_selector")
    state = document["payload"]
    if fault == "coefficient_width":
        state["coefficient"]["shape"] = [1, 4]
    elif fault == "intercept_width":
        state["intercept"] = {"dtype": "float64", "shape": [1], "data": [0.0]}
    elif fault == "tie":
        state["tie_rule"] = "last"
    elif fault == "objective":
        state["objective"] = "probability"
    else:
        state["training_worlds"] = True
    with pytest.raises(ModelCodecError):
        load(document)


@pytest.mark.parametrize(
    "fault",
    [
        "empty",
        "missing_column",
        "extra_column",
        "null",
        "bool_numeric",
        "mixed_category",
        "unsafe_int",
        "nan",
        "unknown_mechanism",
        "unknown_param",
        "bad_rounding",
        "guarantee",
        "bool_seed",
        "schema_overlap",
        "schema_field",
        "covariance_unneeded",
    ],
)
def test_empirical_rows_schema_and_params(fault):
    document = wire("empirical")
    state = document["payload"]
    if fault == "empty":
        state["records"] = []
    elif fault == "missing_column":
        del state["records"][1]["category"]
    elif fault == "extra_column":
        state["records"][1]["extra"] = 1
    elif fault in ("null", "bool_numeric", "unsafe_int", "nan"):
        state["records"][1]["value"] = {
            "null": None,
            "bool_numeric": True,
            "unsafe_int": SAFE_INTEGER + 1,
            "nan": float("nan"),
        }[fault]
    elif fault == "mixed_category":
        state["records"][1]["category"] = 3
    elif fault == "unknown_mechanism":
        state["params"]["mechanism"] = "native"
    elif fault == "unknown_param":
        state["params"]["extra"] = 1
    elif fault == "bad_rounding":
        state["params"]["rounding"] = {"category": 1}
    elif fault == "guarantee":
        state["formal_privacy_guarantee"] = 1.0
    elif fault == "bool_seed":
        state["seed"] = False
    elif fault == "schema_overlap":
        state["schema"]["categorical"].append("value")
    elif fault == "schema_field":
        state["schema"]["extra"] = []
    else:
        state["covariance"] = {"dtype": "float64", "shape": [1, 1], "data": [1.0]}
    with pytest.raises(ModelCodecError):
        load(document)


@pytest.mark.parametrize("covariance", [None, [], [[1.0, 0.0]], [[-1.0]], [[float("nan")]]])
def test_copula_covariance_required_and_load_time_checked(covariance):
    document = json.loads(encode_model(empirical("copula"), kind="empirical"))
    if covariance is None:
        del document["payload"]["covariance"]
        with pytest.raises(ModelCodecError):
            load(document)
    else:
        rows = len(covariance)
        columns = len(covariance[0]) if rows else 0
        document["payload"]["covariance"] = {
            "dtype": "float64",
            "shape": [rows, columns],
            "data": [value for row in covariance for value in row],
        }
        with pytest.raises(ModelCodecError):
            load(document)


@pytest.mark.parametrize("matrix", [[[1.0, 2.0], [0.0, 1.0]], [[1.0, 2.0], [2.0, 1.0]]])
def test_covariance_asymmetry_and_indefiniteness_fail_at_load(matrix):
    state = empirical("copula")
    state["schema"] = {"columns": ["x", "y"], "numeric": ["x", "y"], "categorical": []}
    state["records"] = [{"x": 1.0, "y": 2.0}]
    state["covariance"] = [[1.0, 0.0], [0.0, 1.0]]
    document = json.loads(encode_model(state, kind="empirical"))
    document["payload"]["covariance"]["data"] = [value for row in matrix for value in row]
    with pytest.raises(ModelCodecError):
        load(document)


@pytest.mark.parametrize(
    "dtype", [object, bool, complex, "float16", "uint64", "U2", "datetime64[D]"]
)
def test_unsupported_ndarray_dtypes_are_not_silently_cast(dtype):
    state = logistic()
    state["mean"] = np.array([1, 2], dtype=dtype)
    with pytest.raises(ModelCodecError):
        encode_model(state, kind="logistic")


@pytest.mark.parametrize(
    "bad",
    [
        [],
        [[1.0]],
        [True, 2.0],
        [object(), 2.0],
        [1.0, float("inf")],
        np.array(1.0),
        np.ones((1, 1, 1)),
        [[1.0], [2.0, 3.0]],
    ],
)
def test_raw_ragged_or_wrong_numeric_rank_refuses(bad):
    state = logistic()
    state["coefficient"] = bad
    with pytest.raises(ModelCodecError):
        encode_model(state, kind="logistic")


@pytest.mark.parametrize("bad", [object(), np.array([1.0]), None])
def test_native_model_is_unsupported_without_pickle(bad):
    with pytest.raises(UnsupportedCodecError) as caught:
        encode_model(bad, kind="empirical")
    assert caught.value.code == "unsupported_codec"


@pytest.mark.parametrize(
    "options",
    [
        {"kind": "rf"},
        {"kind": "logistic", "codec_id": "pickle"},
        {"kind": "logistic", "codec_version": 2},
        {"kind": "logistic", "codec_id": []},
    ],
)
def test_unsupported_dispatch(options):
    with pytest.raises(UnsupportedCodecError):
        encode_model(logistic(), **options)


@pytest.mark.parametrize("digest", ["0" * 64, "A" * 64, "f" * 63, True])
def test_wrong_or_malformed_expected_digest_stops_consumer(digest):
    calls = []
    with pytest.raises(ModelCodecError):
        calls.append(
            decode_model(encode_model(logistic(), kind="logistic"), expected_sha256=digest)
        )
    assert not calls


def test_wrong_expected_kind_and_full_provenance_envelope_not_accepted():
    with pytest.raises(ModelCodecError):
        decode_model(encode_model(logistic(), kind="logistic"), expected_kind="empirical")
    document = wire()
    document["schema_version"] = "shadow-zoo-model-state-v2"
    with pytest.raises(ModelCodecError):
        load(document)


def test_cycles_nonstring_keys_and_native_plain_scalars_fail_without_aliasing():
    for value in [np.float64(1.0), np.int64(1), object(), [1, 2], {1: "x"}]:
        state = empirical()
        state["records"][0]["value"] = value
        with pytest.raises(ModelCodecError):
            encode_model(state, kind="empirical")
    state = empirical()
    state["records"][0]["value"] = state
    with pytest.raises(ModelCodecError):
        encode_model(state, kind="empirical")


@pytest.mark.parametrize("number", [-SAFE_INTEGER, SAFE_INTEGER])
def test_safe_plain_integer_endpoints_preserved(number):
    state = empirical()
    state["records"][0]["value"] = number
    assert decode_model(encode_model(state, kind="empirical"))["records"][0]["value"] == number


@pytest.mark.parametrize("mechanism", ["bootstrap", "marginals", "rounded_bootstrap"])
def test_all_categorical_schema_has_no_numeric_requirement(mechanism):
    state = empirical(mechanism)
    state["schema"] = {"columns": ["category"], "numeric": [], "categorical": ["category"]}
    state["records"] = [{"category": "b"}, {"category": "a"}]
    state["params"]["rounding"] = {}
    decoded = decode_model(encode_model(state, kind="empirical"))
    pd.testing.assert_frame_equal(sample_empirical(state, 7, 41), sample_empirical(decoded, 7, 41))


def test_all_categorical_copula_fails_explicitly():
    state = empirical("copula")
    state["schema"] = {"columns": ["category"], "numeric": [], "categorical": ["category"]}
    state["records"] = [{"category": "b"}]
    with pytest.raises(ModelCodecError):
        encode_model(state, kind="empirical")
