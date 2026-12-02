"""AA08 native saved-state rejection and preserved finite control calculations.

All records are invented; this is not a fitted privacy guarantee or a benchmark.
The manual oracle owns its PCG64 draws and empirical inverse-CDF calculation.
"""

import copy
import json

import numpy as np
import pandas as pd
import pytest
from scipy.stats import norm

from shadow_zoo import learning
from shadow_zoo.contracts import TableSchema
from shadow_zoo.input_contracts import InputContractError
from shadow_zoo.methods.generators.empirical import lifecycle as core

MECHANISMS = ("bootstrap", "marginals", "copula", "rounded_bootstrap")
ENTRIES = ("canonical", "facade")
SCHEMA = {"columns": ["category", "x", "z"], "numeric": ["x", "z"], "categorical": ["category"]}
RECORDS = [
    {"category": "a", "x": 0.0, "z": 2.0},
    {"category": "b", "x": 0.0, "z": 5.0},
    {"category": "a", "x": 3.0, "z": 2.0},
    {"category": "c", "x": 6.0, "z": 1.0},
]
SAMPLE_FAULTS = (
    "unknown",
    "missing_mechanism",
    "missing_rounding",
    "missing_schema",
    "missing_params",
    "missing_records",
    "missing_seed",
    "missing_formal",
    "extra_field",
    "params_none",
    "schema_none",
    "schema_extra",
    "schema_missing",
    "schema_duplicate",
    "schema_wrong_role",
    "schema_scalar",
    "rounding_none",
    "rounding_unknown_column",
    "rounding_category",
    "rounding_bool",
    "rounding_string",
    "rounding_zero",
    "rounding_negative",
    "rounding_nan",
    "rounding_inf",
    "rounding_huge",
    "records_none",
    "records_empty",
    "record_not_object",
    "record_missing",
    "record_extra",
    "record_nested",
    "record_nan",
    "record_nonnumeric",
    "record_category_mixed",
    "formal_nonnull",
    "missing_covariance",
    "covariance_none",
    "covariance_nonnumeric",
    "covariance_numeric_string",
    "covariance_shape",
    "covariance_nan",
    "covariance_inf",
    "covariance_asymmetric",
    "covariance_nonPSD",
    "covariance_huge",
    "covariance_no_numeric",
    "unexpected_covariance",
)
FIT_FAULTS = (
    "unknown",
    "missing_mechanism",
    "missing_rounding",
    "params_none",
    "rounding_none",
    "rounding_unknown_column",
    "rounding_category",
    "rounding_bool",
    "rounding_string",
    "rounding_zero",
    "rounding_negative",
    "rounding_nan",
    "rounding_inf",
    "rounding_huge",
)
HOOK_FAULTS = (
    "model_dict_subclass",
    "params_dict_subclass",
    "mechanism_str_subclass",
    "params_key_subclass",
    "rounding_dict_subclass",
    "records_list_subclass",
    "record_dict_subclass",
    "record_scalar_object",
    "covariance_array_hook",
    "covariance_row_subclass",
    "schema_column_subclass",
    "rounding_metaclass_equality",
    "record_metaclass_equality",
    "covariance_metaclass_equality",
)


def _model(mechanism="bootstrap"):
    result = {
        "schema": copy.deepcopy(SCHEMA),
        "params": {"mechanism": mechanism, "rounding": {"x": 2.0}},
        "seed": 31,
        "records": copy.deepcopy(RECORDS),
        "formal_privacy_guarantee": None,
    }
    if mechanism == "copula":
        result["covariance"] = [[1.0, 0.25], [0.25, 1.5]]
    return result


def _entry(name, operation="sample"):
    module = core if name == "canonical" else learning
    return getattr(module, f"{operation}_empirical")


def _oracle(model, count, seed):
    frame = pd.DataFrame(model["records"], columns=SCHEMA["columns"])
    generator = np.random.Generator(np.random.PCG64(seed))
    indices = generator.integers(0, 4, count)
    expected = frame.take(indices).reset_index(drop=True)
    mechanism = model["params"]["mechanism"]
    if mechanism == "marginals":
        for column in SCHEMA["columns"]:
            expected[column] = frame[column].to_numpy()[generator.integers(0, 4, count)]
    elif mechanism == "copula":
        latent = generator.multivariate_normal([0.0, 0.0], model["covariance"], count)
        for index, column in enumerate(SCHEMA["numeric"]):
            q = norm.cdf(latent[:, index])
            locations = np.maximum(np.ceil(4 * q).astype(int) - 1, 0)
            expected[column] = np.sort(frame[column].to_numpy())[locations]
    elif mechanism == "rounded_bootstrap":
        for column, step in model["params"]["rounding"].items():
            expected[column] = np.rint(expected[column] / step) * step
    return expected


def _mutate(model, fault):
    if fault == "unknown":
        model["params"]["mechanism"] = "unknown"
    elif fault.startswith("missing_"):
        key = fault.removeprefix("missing_")
        del (model["params"] if key in ("mechanism", "rounding") else model)[
            "formal_privacy_guarantee" if key == "formal" else key
        ]
    elif fault == "extra_field":
        model["unknown"] = "not a fallback algorithm"
    elif fault == "params_none":
        model["params"] = None
    elif fault == "schema_none":
        model["schema"] = None
    elif fault == "schema_extra":
        model["schema"]["hidden"] = []
    elif fault == "schema_missing":
        del model["schema"]["numeric"]
    elif fault == "schema_duplicate":
        model["schema"]["columns"][1] = "category"
    elif fault == "schema_wrong_role":
        model["schema"]["numeric"] = ["unknown"]
    elif fault == "schema_scalar":
        model["schema"]["columns"] = "category,x,z"
    elif fault == "rounding_none":
        model["params"]["rounding"] = None
    elif fault in ("rounding_unknown_column", "rounding_category"):
        model["params"]["rounding"] = {"hidden" if fault.endswith("column") else "category": 1}
    elif fault.startswith("rounding_"):
        model["params"]["rounding"] = {
            "x": {
                "bool": True,
                "string": "2",
                "zero": 0,
                "negative": -1,
                "nan": float("nan"),
                "inf": float("inf"),
                "huge": 10**1000,
            }[fault.removeprefix("rounding_")]
        }
    elif fault == "records_none":
        model["records"] = None
    elif fault == "records_empty":
        model["records"] = []
    elif fault == "record_not_object":
        model["records"][0] = []
    elif fault == "record_missing":
        del model["records"][0]["x"]
    elif fault == "record_extra":
        model["records"][0]["hidden"] = 1
    elif fault == "record_nested":
        model["records"][0]["x"] = []
    elif fault == "record_nan":
        model["records"][0]["x"] = float("nan")
    elif fault == "record_nonnumeric":
        model["records"][0]["x"] = "3"
    elif fault == "record_category_mixed":
        model["records"][0]["category"] = 1
    elif fault == "formal_nonnull":
        model["formal_privacy_guarantee"] = {"epsilon": 0}
    elif fault == "unexpected_covariance":
        model["covariance"] = [[1.0]]
    elif fault == "covariance_no_numeric":
        model["schema"]["numeric"] = []
        model["schema"]["categorical"] = list(SCHEMA["columns"])
        model["params"]["rounding"] = {}
    elif fault.startswith("covariance_"):
        model["covariance"] = {
            "none": None,
            "nonnumeric": [["not-a-number", 0], [0, 1]],
            "numeric_string": [["1", 0], [0, 1]],
            "shape": [[1.0]],
            "nan": [[float("nan"), 0], [0, 1]],
            "inf": [[float("inf"), 0], [0, 1]],
            "asymmetric": [[1.0, 0.9], [0.0, 1.0]],
            "nonPSD": [[1.0, 2.0], [2.0, 1.0]],
            "huge": [[10**1000, 0], [0, 1]],
        }[fault.removeprefix("covariance_")]
    else:
        raise AssertionError(fault)


def _expected_error(fault, *, fit=False):
    role, requirement, observed = "model", "model fields differ", {}
    if fault == "unknown":
        role, requirement, observed = (
            "model_params",
            "Unknown empirical control mechanism",
            {"field": "mechanism"},
        )
    elif fault.startswith("missing_"):
        key = fault.removeprefix("missing_")
        if key in ("mechanism", "rounding"):
            role = "model_params"
        observed = {
            "missing_fields": ["formal_privacy_guarantee" if key == "formal" else key],
            "extra_field_count": 0,
        }
    elif fault in ("extra_field", "unexpected_covariance"):
        observed = {"missing_fields": [], "extra_field_count": 1}
    elif fault == "params_none":
        role, requirement = "model_params", "requires native object fields"
    elif fault == "schema_none":
        role, requirement = "schema", "requires native object fields"
    elif fault in ("schema_extra", "schema_missing"):
        role = "schema"
        observed = {
            "missing_fields": ["numeric"] if fault.endswith("missing") else [],
            "extra_field_count": int(fault.endswith("extra")),
        }
    elif fault in ("schema_duplicate", "schema_wrong_role"):
        role, requirement = "schema", "invalid visible schema"
    elif fault == "schema_scalar":
        role, requirement = "schema", "requires native column arrays"
    elif fault.startswith("rounding_"):
        role, requirement, observed = "model_params", "Invalid rounding step", {"field": "rounding"}
    elif fault == "records_none":
        role, requirement = "model_records", "requires native record array"
    elif fault == "record_not_object":
        role, requirement = "model_records", "requires native object fields"
    elif fault in ("record_missing", "record_extra"):
        role = "model_records"
        observed = {
            "missing_fields": ["x"] if fault.endswith("missing") else [],
            "extra_field_count": int(fault.endswith("extra")),
        }
    elif fault == "record_nested":
        role, requirement = "model_records", "requires native record scalars"
    elif fault.startswith("record"):
        role, requirement = "model_records", "records violate visible schema"
    elif fault == "formal_nonnull":
        requirement = "empirical state has no formal guarantee"
    elif fault.startswith("covariance_"):
        role, requirement = "model_covariance", "Invalid empirical copula covariance"
    else:
        raise AssertionError(fault)
    if fit:
        assert role == "model_params"
        role = "fit_params"
    return {
        "status": "input_incompatible",
        "method": "empirical_controls",
        "role": role,
        "requirement": requirement,
        "observed": observed,
    }


@pytest.mark.parametrize("entry", ENTRIES)
@pytest.mark.parametrize("mechanism", MECHANISMS)
@pytest.mark.parametrize("seed", [0, 17])
@pytest.mark.parametrize("count", [1, 11])
def test_four_valid_controls_preserve_values_columns_rows_and_rng_order(
    entry, mechanism, seed, count
):
    model = _model(mechanism)
    before = copy.deepcopy(model)
    actual = _entry(entry)(model, count, seed)
    pd.testing.assert_frame_equal(actual, _oracle(model, count, seed), check_exact=True)
    assert list(actual) == ["category", "x", "z"] and len(actual) == count
    assert model == before


@pytest.mark.parametrize("entry", ENTRIES)
@pytest.mark.parametrize("rounding", [{}, {"z": 3.0, "x": 2.0}])
def test_empty_or_multicolumn_rounding_retains_requested_order(entry, rounding):
    model = _model("rounded_bootstrap")
    model["params"]["rounding"] = rounding
    pd.testing.assert_frame_equal(
        _entry(entry)(model, 13, 21), _oracle(model, 13, 21), check_exact=True
    )


@pytest.mark.parametrize("entry", ENTRIES)
@pytest.mark.parametrize("mechanism", MECHANISMS)
def test_sampling_draw_trace_is_the_declared_legacy_sequence(entry, mechanism, monkeypatch):
    trace = []

    class Generator:
        def __init__(self, seed):
            trace.append(("constructor", seed))
            self.generator = np.random.Generator(np.random.PCG64(seed))

        def integers(self, low, high, size):
            trace.append(("integers", low, high, size))
            return self.generator.integers(low, high, size)

        def multivariate_normal(self, mean, covariance, size):
            trace.append(("multivariate_normal", list(mean), covariance, size))
            return self.generator.multivariate_normal(mean, covariance, size)

    monkeypatch.setattr(core.np.random, "default_rng", Generator)
    _entry(entry)(_model(mechanism), 5, 7)
    expected = [("constructor", 7), ("integers", 0, 4, 5)]
    if mechanism == "marginals":
        expected += [("integers", 0, 4, 5)] * 3
    elif mechanism == "copula":
        expected += [("multivariate_normal", [0.0, 0.0], [[1.0, 0.25], [0.25, 1.5]], 5)]
    assert trace == expected


@pytest.mark.parametrize("entry", ENTRIES)
def test_unknown_mechanism_precedes_even_input_frame_construction(entry, monkeypatch):
    model = _model()
    model["params"]["mechanism"] = "unknown"
    calls = []

    def forbidden(*args, **kwargs):
        calls.append("callback")
        raise AssertionError("callback preceded mechanism rejection")

    monkeypatch.setattr(core.pd, "DataFrame", forbidden)
    monkeypatch.setattr(core.np.random, "default_rng", forbidden)
    monkeypatch.setattr(core, "fit_empirical", forbidden)
    monkeypatch.setattr(learning, "fit_empirical", forbidden)
    with pytest.raises(InputContractError) as caught:
        _entry(entry)(model, 3, 17)
    assert caught.value.details == _expected_error("unknown")
    assert calls == []


@pytest.mark.parametrize("entry", ENTRIES)
@pytest.mark.parametrize("fault", SAMPLE_FAULTS)
def test_invalid_saved_state_is_typed_before_rng_row_extraction_or_fit(entry, fault, monkeypatch):
    model = _model(
        "copula" if "covariance" in fault and fault != "unexpected_covariance" else "bootstrap"
    )
    _mutate(model, fault)
    calls = {"rng": 0, "rows": 0, "fit": 0}

    def forbidden(name):
        def callback(*args, **kwargs):
            calls[name] += 1
            raise AssertionError(f"unexpected {name}")

        return callback

    monkeypatch.setattr(core.np.random, "default_rng", forbidden("rng"))
    monkeypatch.setattr(pd.core.indexing._iLocIndexer, "__getitem__", forbidden("rows"))
    monkeypatch.setattr(core, "fit_empirical", forbidden("fit"))
    monkeypatch.setattr(learning, "fit_empirical", forbidden("fit"))
    sentinel = object()
    result = sentinel
    with pytest.raises(InputContractError) as caught:
        result = _entry(entry)(model, 3, 71)
    assert isinstance(caught.value, ValueError)
    assert caught.value.details == _expected_error(fault)
    assert result is sentinel and calls == {"rng": 0, "rows": 0, "fit": 0}


@pytest.mark.parametrize("entry", ENTRIES)
@pytest.mark.parametrize("fault", FIT_FAULTS)
def test_invalid_fit_params_precede_table_serialization_covariance_and_rng(
    entry, fault, monkeypatch
):
    model = _model()
    _mutate(model, fault)
    member = pd.DataFrame(RECORDS, columns=SCHEMA["columns"])
    calls = []

    def forbidden(*args, **kwargs):
        calls.append("called")
        raise AssertionError("calculation entered before rejection")

    monkeypatch.setattr(core, "validate", forbidden)
    monkeypatch.setattr(core.np, "cov", forbidden)
    monkeypatch.setattr(core.np.random, "default_rng", forbidden)
    monkeypatch.setattr(pd.DataFrame, "to_dict", forbidden)
    with pytest.raises(InputContractError) as caught:
        _entry(entry, "fit")(member, TableSchema.from_dict(SCHEMA), 13, model["params"])
    assert caught.value.details == _expected_error(fault, fit=True)
    assert calls == []


@pytest.mark.parametrize("entry", ENTRIES)
@pytest.mark.parametrize("mechanism", MECHANISMS)
def test_fit_retains_native_model_shape_copy_and_copula_formula(entry, mechanism, monkeypatch):
    params = {"mechanism": mechanism, "rounding": {"x": 2.0}}
    member = pd.DataFrame(RECORDS, columns=SCHEMA["columns"])

    def no_rng(*args, **kwargs):
        raise AssertionError("fit consumed RNG")

    monkeypatch.setattr(core.np.random, "default_rng", no_rng)
    actual = _entry(entry, "fit")(member, TableSchema.from_dict(SCHEMA), 31, params)
    assert actual["records"] == RECORDS and actual["schema"] == SCHEMA
    assert actual["seed"] == 31 and actual["formal_privacy_guarantee"] is None
    assert set(actual) == set(_model(mechanism))
    if mechanism == "copula":
        # Independently specified average ranks include the tied values in both columns.
        latent = norm.ppf(np.array([[1.5, 2.5], [1.5, 4.0], [3.0, 2.5], [4.0, 1.0]]) / 5)
        centered = latent - latent.mean(axis=0)
        expected = centered.T @ centered / 3 + np.eye(2) * 1e-6
        np.testing.assert_allclose(actual["covariance"], expected, rtol=0, atol=2e-16)
    params["mechanism"] = "unknown"
    params["rounding"]["x"] = 99.0
    assert actual["params"] == {"mechanism": mechanism, "rounding": {"x": 2.0}}


@pytest.mark.parametrize("mechanism", MECHANISMS)
def test_json_v1_reload_preserves_valid_sample(mechanism):
    model = _model(mechanism)
    restored = json.loads(json.dumps(model, allow_nan=False))
    pd.testing.assert_frame_equal(
        core.sample_empirical(restored, 7, 19), _oracle(model, 7, 19), check_exact=True
    )


@pytest.mark.parametrize("entry", ENTRIES)
@pytest.mark.parametrize("mechanism", MECHANISMS)
def test_legacy_numpy_string_category_fit_output_remains_sampleable(entry, mechanism):
    member = pd.DataFrame(RECORDS, columns=SCHEMA["columns"])
    member["category"] = pd.Series([np.str_(row["category"]) for row in RECORDS], dtype=object)
    model = _entry(entry, "fit")(
        member,
        TableSchema.from_dict(SCHEMA),
        31,
        {"mechanism": mechanism, "rounding": {"x": 2.0}},
    )
    assert all(type(row["category"]) is np.str_ for row in model["records"])
    pd.testing.assert_frame_equal(
        _entry(entry)(model, 11, 17), _oracle(model, 11, 17), check_exact=True
    )


@pytest.mark.parametrize("entry", ENTRIES)
@pytest.mark.parametrize("count", [True, False, 0, -1, 1.0, None])
def test_count_rejection_is_typed_before_rng(entry, count, monkeypatch):
    calls = []

    def forbidden(*args, **kwargs):
        calls.append("rng")
        raise AssertionError("invalid count reached RNG")

    monkeypatch.setattr(core.np.random, "default_rng", forbidden)
    with pytest.raises(InputContractError) as caught:
        _entry(entry)(_model(), count, 3)
    assert caught.value.details == {
        "status": "input_incompatible",
        "method": "empirical_controls",
        "role": "sample_count",
        "requirement": "Positive sampling count required",
        "observed": {},
    }
    assert calls == []


@pytest.mark.parametrize("entry", ENTRIES)
@pytest.mark.parametrize("fault", HOOK_FAULTS)
def test_non_native_metadata_never_invokes_conversion_or_diagnostic_hooks(
    entry, fault, monkeypatch
):
    calls = []

    def forbidden(*args, **kwargs):
        calls.append("hook")
        raise AssertionError("caller hook invoked")

    class Object:
        __repr__ = __str__ = __array__ = forbidden

    class Meta(type):
        __eq__ = forbidden

    class MetaclassObject(metaclass=Meta):
        pass

    class Mapping(dict):
        __iter__ = items = __repr__ = __len__ = forbidden

    class Sequence(list):
        __iter__ = __repr__ = __len__ = forbidden

    class String(str):
        __repr__ = __str__ = __eq__ = forbidden

        def __hash__(self):
            calls.append("hash")
            return str.__hash__(self)

    model = _model("copula" if fault.startswith("covariance") else "bootstrap")
    if fault == "model_dict_subclass":
        model = Mapping(model)
    elif fault == "params_dict_subclass":
        model["params"] = Mapping(model["params"])
    elif fault == "mechanism_str_subclass":
        model["params"]["mechanism"] = String("bootstrap")
    elif fault == "params_key_subclass":
        model["params"] = {String("mechanism"): "bootstrap", "rounding": {}}
    elif fault == "rounding_dict_subclass":
        model["params"]["rounding"] = Mapping()
    elif fault == "records_list_subclass":
        model["records"] = Sequence(RECORDS)
    elif fault == "record_dict_subclass":
        model["records"][0] = Mapping(RECORDS[0])
    elif fault == "record_scalar_object":
        model["records"][0]["x"] = Object()
    elif fault == "covariance_array_hook":
        model["covariance"] = Object()
    elif fault == "covariance_row_subclass":
        model["covariance"][0] = Sequence([1, 0])
    elif fault == "schema_column_subclass":
        model["schema"]["columns"][0] = String("category")
    elif fault == "rounding_metaclass_equality":
        model["params"]["rounding"]["x"] = MetaclassObject()
    elif fault == "record_metaclass_equality":
        model["records"][0]["x"] = MetaclassObject()
    elif fault == "covariance_metaclass_equality":
        model["covariance"][0][0] = MetaclassObject()
    calls.clear()  # Construction is outside the entry point under examination.
    monkeypatch.setattr(core.np.random, "default_rng", forbidden)
    with pytest.raises(InputContractError) as caught:
        _entry(entry)(model, 3, 5)
    assert caught.value.details["status"] == "input_incompatible"
    assert calls == []


def test_canonical_patch_revision_and_unchanged_facade_registry_are_explicit():
    registry = learning.default_learning_registry()
    assert core.IMPLEMENTATION_REVISION == "1.0.2"
    # AA08 retained implementation1.0.1/registry1 in its frozen source.
    # O10 advances only the owned registry line; facade/Z03 bodies stay unchanged.
    assert registry.generators["empirical_controls"].version == "2"
    assert registry.generators["empirical_controls"].fit is learning.fit_empirical
    assert registry.generators["empirical_controls"].sample is learning.sample_empirical
    # AC10 advances both attack adapters; empirical facade checks above are unchanged.
    assert {name: adapter.version for name, adapter in registry.attacks.items()} == {
        "score_logistic": "2",
        "visible_selector": "2",
    }


@pytest.mark.parametrize("entry", ENTRIES)
@pytest.mark.parametrize("mechanism", [[], {}, None, True, 7, 1.5])
def test_nonstring_mechanism_rejects_before_hashing_rng_frames_or_fit_calculation(
    entry, mechanism, monkeypatch
):
    model = _model()
    model["params"]["mechanism"] = mechanism
    schema = TableSchema.from_dict(SCHEMA)
    member = pd.DataFrame(RECORDS, columns=SCHEMA["columns"])
    calls = []

    def forbidden(*args, **kwargs):
        calls.append("calculation")
        raise AssertionError("Malformed mechanism reached sampling or fit calculation")

    monkeypatch.setattr(core.np.random, "default_rng", forbidden)
    monkeypatch.setattr(core.np, "cov", forbidden)
    monkeypatch.setattr(core.pd, "DataFrame", forbidden)
    monkeypatch.setattr(type(member), "to_dict", forbidden)
    for operation, args in (
        ("sample", (model, 3, 5)),
        ("fit", (member, schema, 31, model["params"])),
    ):
        with pytest.raises(InputContractError) as caught:
            _entry(entry, operation)(*args)
        assert caught.value.details["status"] == "input_incompatible"
        assert caught.value.details["method"] == "empirical_controls"
        assert caught.value.details["observed"] == {"field": "mechanism"}
    assert calls == []
