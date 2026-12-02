"""AA10 configuration ownership on invented empirical and clinical fixtures.

The native numerical fixture exercises background_mixture. The official-fit
sentinel checks model identity only; it does not certify an official backend.
"""

import copy
import hashlib
import json
from collections import UserDict
from types import MappingProxyType

import numpy as np
import pandas as pd
import pytest
from scipy.stats import norm, rankdata

from shadow_zoo import learning
from shadow_zoo.contracts import TableSchema
from shadow_zoo.input_contracts import InputContractError
from shadow_zoo.methods.common.tabular import COLUMNS
from shadow_zoo.methods.generators.copula import lifecycle as native
from shadow_zoo.methods.generators.empirical import lifecycle as empirical

MECHANISMS = ("bootstrap", "marginals", "copula", "rounded_bootstrap")
ENTRIES = ("canonical", "facade")
EMPIRICAL_RECORDS = [{"x": 0.0, "y": 0.0}, {"x": 1.0, "y": 1.0}]
EMPIRICAL_SCHEMA = {"columns": ["x", "y"], "numeric": ["x", "y"], "categorical": []}
NATIVE_RECORDS = [
    {"age": 40, "sex": 0, "prefecture": "a", "BMI": 20.0, "SBP": 110.0,
     "TG": 100.0, "HDL": 40.0, "ALT": 15.0, "smoking": 0, "FPG": 80.0,
     "time": 1.0, "onset": 0, "death": 0},
    {"age": 45, "sex": 1, "prefecture": "b", "BMI": 21.0, "SBP": 115.0,
     "TG": 110.0, "HDL": 42.0, "ALT": 20.0, "smoking": 1, "FPG": 85.0,
     "time": 2.0, "onset": 1, "death": 0},
    {"age": 50, "sex": 0, "prefecture": "a", "BMI": 22.0, "SBP": 120.0,
     "TG": 120.0, "HDL": 44.0, "ALT": 25.0, "smoking": 0, "FPG": 90.0,
     "time": 3.0, "onset": 0, "death": 1},
    {"age": 55, "sex": 1, "prefecture": "b", "BMI": 23.0, "SBP": 125.0,
     "TG": 130.0, "HDL": 46.0, "ALT": 30.0, "smoking": 1, "FPG": 95.0,
     "time": 4.0, "onset": 0, "death": 0},
    {"age": 60, "sex": 0, "prefecture": "a", "BMI": 24.0, "SBP": 130.0,
     "TG": 140.0, "HDL": 48.0, "ALT": 35.0, "smoking": 0, "FPG": 100.0,
     "time": 5.0, "onset": 1, "death": 0},
    {"age": 65, "sex": 1, "prefecture": "b", "BMI": 25.0, "SBP": 135.0,
     "TG": 150.0, "HDL": 50.0, "ALT": 40.0, "smoking": 1, "FPG": 105.0,
     "time": 6.0, "onset": 0, "death": 1},
]
NATIVE_CONFIG = {"onset": {"horizon_years": 10.0}, "metadata": {"labels": ["owned", None]}}
NATIVE_SCHEMA = {
    "age_range": [0, 120],
    "ranges": {"BMI": [0, 100], "SBP": [0, 300], "TG": [0, 500],
               "HDL": [0, 200], "ALT": [0, 200], "FPG": [0, 300]},
    "rare_detector": {"columns": ["BMI"], "mu": [22.5], "precision": [[1.0]]},
}
NATIVE_RECIPE = {
    "mechanism": "background_mixture", "member_weight": 0.5,
    "metadata": {"steps": [{"name": "ownership", "values": [1, 2.5, True, None, -0.0]}]},
}
# Frozen independent NumPy2.4.6 integer/permutation primitive results, never
# calculated by the production fit/sample functions to produce an expectation.
MIXTURE_CASES = [
    {"seed": 17, "count": 1, "weight": 0.0, "indices": [10]},
    {"seed": 17, "count": 1, "weight": 0.5, "indices": [10]},
    {"seed": 17, "count": 1, "weight": 1.0, "indices": [4]},
    {"seed": 17, "count": 9, "weight": 0.0, "indices": [6, 10, 6, 8, 9, 8, 6, 11, 10]},
    {"seed": 17, "count": 9, "weight": 0.5, "indices": [0, 10, 0, 8, 9, 8, 6, 5, 4]},
    {"seed": 17, "count": 9, "weight": 1.0, "indices": [0, 4, 0, 2, 3, 2, 0, 5, 4]},
    {"seed": 23, "count": 1, "weight": 0.0, "indices": [6]},
    {"seed": 23, "count": 1, "weight": 0.5, "indices": [6]},
    {"seed": 23, "count": 1, "weight": 1.0, "indices": [0]},
    {"seed": 23, "count": 9, "weight": 0.0, "indices": [9, 10, 6, 8, 6, 6, 7, 6, 9]},
    {"seed": 23, "count": 9, "weight": 0.5, "indices": [3, 4, 6, 2, 6, 6, 7, 0, 9]},
    {"seed": 23, "count": 9, "weight": 1.0, "indices": [3, 4, 0, 2, 0, 0, 1, 0, 3]},
]
CONFIG_ROLES = ("config", "schema", "recipe")
CONFIG_FAULTS = ("object", "hook", "array", "tuple", "set", "numpy_scalar", "nan", "inf",
                 "nonstring_key", "dict_subclass", "list_subclass", "cycle", "metaclass_equality")


def _digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, allow_nan=False).encode()).hexdigest()


def _empirical_oracle(mechanism, count, seed):
    frame = pd.DataFrame(EMPIRICAL_RECORDS)
    generator = np.random.Generator(np.random.PCG64(seed))
    result = frame.take(generator.integers(0, 2, count)).reset_index(drop=True)
    if mechanism == "marginals":
        for column in ("x", "y"):
            result[column] = frame[column].to_numpy()[generator.integers(0, 2, count)]
    elif mechanism == "rounded_bootstrap":
        result = np.rint(result / 2.0) * 2.0
    elif mechanism == "copula":
        z = norm.ppf(np.column_stack([rankdata(frame[c]) / 3 for c in ("x", "y")]))
        covariance = np.cov(z, rowvar=False) + np.eye(2) * 1e-6
        latent = generator.multivariate_normal([0.0, 0.0], covariance, count)
        # The two-point empirical inverted-CDF is zero through q=1/2.
        result.loc[:, ["x", "y"]] = (norm.cdf(latent) > 0.5).astype(float)
    return result


@pytest.mark.parametrize("entry", ENTRIES)
@pytest.mark.parametrize("mechanism", MECHANISMS)
def test_empirical_owns_params_records_and_metadata_without_changing_draws(entry, mechanism):
    module = empirical if entry == "canonical" else learning
    member = pd.DataFrame(EMPIRICAL_RECORDS)
    params = {"mechanism": mechanism, "rounding": {"x": 2.0, "y": 2.0}}
    model = module.fit_empirical(member, TableSchema.from_dict(EMPIRICAL_SCHEMA), 31, params)
    original = copy.deepcopy(model)
    digest = _digest(model)
    assert model["params"] is not params
    assert model["params"]["rounding"] is not params["rounding"]
    params["mechanism"] = "marginals"
    params["rounding"]["x"] = 100.0
    params["rounding"]["y"] = 50.0
    member.loc[:, ["x", "y"]] = -99.0
    assert model == original
    assert _digest(model) == digest
    expected = _empirical_oracle(mechanism, 8, 2)
    for _ in range(2):
        pd.testing.assert_frame_equal(module.sample_empirical(model, 8, 2), expected)
        assert model == original
        assert _digest(model) == digest
    if mechanism == "bootstrap":
        assert expected.x.tolist() == expected.y.tolist() == [1., 0., 0., 0., 0., 1., 0., 0.]


def _native_inputs(weight=0.5):
    member = pd.DataFrame(NATIVE_RECORDS).loc[:, COLUMNS]
    background = member.copy()
    background["BMI"] += 10.0
    background["time"] += 0.5
    recipe = copy.deepcopy(NATIVE_RECIPE)
    recipe["member_weight"] = weight
    return dict(member=member, background=background,
                rare_mask=np.array([True, True, True, False, False, False]),
                config=copy.deepcopy(NATIVE_CONFIG), schema=copy.deepcopy(NATIVE_SCHEMA),
                recipe=recipe, fit_seed=31)


def _native_metadata(fitted):
    fields = ("mechanism", "recipe", "schema", "config", "audit")
    return {name: getattr(fitted, name) for name in fields}


@pytest.mark.parametrize("case", MIXTURE_CASES)
def test_native_owned_configuration_keeps_literal_output_and_no_sample_history(case):
    inputs = _native_inputs(case["weight"])
    expected = pd.concat([inputs["member"], inputs["background"]], ignore_index=True)
    expected = expected.iloc[case["indices"]].reset_index(drop=True)
    before_rng = np.random.get_state()
    fitted = native.fit_generator(**inputs)
    snapshot = copy.deepcopy(_native_metadata(fitted))
    digest = _digest(snapshot)
    model_member = fitted.model["member"].copy()
    model_background = fitted.model["background"].copy()
    for field in CONFIG_ROLES:
        assert getattr(fitted, field) == inputs[field]
        assert getattr(fitted, field) is not inputs[field]
    inputs["config"]["onset"]["horizon_years"] = 0.01
    inputs["config"]["metadata"]["labels"].clear()
    inputs["schema"]["age_range"][:] = [1, 2]
    inputs["schema"]["ranges"]["BMI"][:] = [1, 2]
    inputs["schema"]["rare_detector"]["precision"][0][0] = 100.0
    inputs["recipe"]["mechanism"] = "arf30"
    inputs["recipe"]["member_weight"] = 0.0
    inputs["recipe"]["metadata"]["steps"][0]["values"].clear()
    inputs["member"].loc[:, "BMI"] = -999.0
    inputs["background"].loc[:, "BMI"] = -999.0
    for _ in range(2):
        pd.testing.assert_frame_equal(native.sample_generator(fitted, case["count"], case["seed"]),
                                      expected)
        assert _native_metadata(fitted) == snapshot
        assert _digest(_native_metadata(fitted)) == digest
        pd.testing.assert_frame_equal(fitted.model["member"], model_member)
        pd.testing.assert_frame_equal(fitted.model["background"], model_background)
    after_rng = np.random.get_state()
    assert before_rng[0] == after_rng[0]
    np.testing.assert_array_equal(before_rng[1], after_rng[1])
    assert before_rng[2:] == after_rng[2:]


def test_native_repeated_fits_and_cross_field_aliases_own_separate_settings():
    inputs = _native_inputs()
    shared = {"child": [{"values": [1, 2, 3]}]}
    for role in CONFIG_ROLES:
        inputs[role]["shared"] = shared
    first = native.fit_generator(**inputs)
    second = native.fit_generator(**inputs)
    shared["child"][0]["values"].clear()
    assert first.config["shared"]["child"][0]["values"] == [1, 2, 3]
    first.config["shared"]["child"][0]["values"].append(4)
    assert second.config["shared"]["child"][0]["values"] == [1, 2, 3]
    assert first.schema["shared"]["child"][0]["values"] == [1, 2, 3]
    assert first.recipe["shared"]["child"][0]["values"] == [1, 2, 3]


def test_native_recipe_mapping_interface_and_scalar_values_preserved():
    inputs = _native_inputs()
    inputs["recipe"] = MappingProxyType(inputs["recipe"])
    fitted = native.fit_generator(**inputs)
    assert fitted.recipe == NATIVE_RECIPE
    assert np.signbit(fitted.recipe["metadata"]["steps"][0]["values"][-1])


@pytest.mark.parametrize("role", CONFIG_ROLES)
@pytest.mark.parametrize("fault", CONFIG_FAULTS)
def test_native_invalid_configuration_rejects_before_fit_or_copy_hooks(monkeypatch, role, fault):
    calls = []

    class Hook:
        def __deepcopy__(self, memo):
            calls.append("deepcopy")
            raise AssertionError("unsupported object must not be copied")

        def __array__(self, *args, **kwargs):
            calls.append("array")
            raise AssertionError("unsupported object must not be converted")

        def __str__(self):
            calls.append("string")
            raise AssertionError("unsupported object must not be formatted")

    class NativeTypeMeta(type):
        def __eq__(cls, other):
            calls.append("type_equality")
            raise AssertionError("native type checks must use identity")

    class NativeTypePretender(metaclass=NativeTypeMeta):
        pass

    class DictSubclass(dict):
        pass

    class ListSubclass(list):
        pass

    bad = {"object": object(), "hook": Hook(), "array": np.array([object()], dtype=object),
           "tuple": (object(), 2),
           "set": {1, 2}, "numpy_scalar": np.complex128(1 + 2j), "nan": float("nan"),
           "inf": float("inf"), "nonstring_key": {1: "value"},
           "dict_subclass": DictSubclass(x=object()),
           "list_subclass": ListSubclass([object()]), "metaclass_equality": NativeTypePretender(),
           "cycle": []}[fault]
    if fault == "cycle":
        bad.append(bad)
    inputs = _native_inputs()
    inputs["recipe"]["mechanism"] = "official_copula"
    inputs[role]["invalid"] = {"nested": [bad]}

    def unexpected_fit(*args):
        calls.append("fit")
        raise AssertionError("invalid configuration must precede backend fit")

    monkeypatch.setattr(native, "_fit_official_copula", unexpected_fit)
    with pytest.raises(ValueError, match=role):
        native.fit_generator(**inputs)
    assert calls == []


def test_native_configuration_copy_does_not_copy_trained_model(monkeypatch):
    class Head:
        def __deepcopy__(self, memo):
            raise AssertionError("trained model ownership belongs to AA10-W02")

    head = Head()
    monkeypatch.setattr(native, "_fit_official_copula", lambda member: head)
    inputs = _native_inputs()
    inputs["recipe"]["mechanism"] = "official_copula"
    fitted = native.fit_generator(**inputs)
    assert fitted.model is head
    assert fitted.audit["fit_deterministic"]
    assert fitted.recipe is not inputs["recipe"]


def test_empirical_rejects_arbitrary_record_object_without_copying_it():
    calls = []

    class RecordValue:
        def __deepcopy__(self, memo):
            calls.append("deepcopy")
            return "not safe because copying succeeded"

    member = pd.DataFrame({"category": [RecordValue()]})
    with pytest.raises(InputContractError, match="categorical"):
        empirical.fit_empirical(member, TableSchema(("category",), (), ("category",)),
                                31, {"mechanism": "bootstrap", "rounding": {}})
    assert calls == []


COMPATIBILITY_CASES = ("weight_numpy", "horizon_numpy", "age_tuple", "age_array",
                       "ranges_proxy", "onset_userdict", "ranges_numpy_keys")


def _configuration_state(value):
    # Typed test-only representation: no production normalization or provenance.
    if isinstance(value, np.ndarray):
        return ("ndarray", str(value.dtype), value.shape, value.tobytes())
    if isinstance(value, np.generic):
        return (type(value).__name__, value.dtype.str, value.tobytes())
    if isinstance(value, (dict, MappingProxyType, UserDict)):
        return {key: _configuration_state(part) for key, part in value.items()}
    if isinstance(value, (list, tuple)):
        return (type(value).__name__, [_configuration_state(part) for part in value])
    return value


@pytest.mark.parametrize("case", COMPATIBILITY_CASES)
def test_existing_numpy_tuple_and_mapping_settings_keep_values_and_owned_state(case):
    inputs = _native_inputs(0.25)
    if case == "weight_numpy":
        inputs["recipe"]["member_weight"] = np.float64(0.25)
    elif case == "horizon_numpy":
        inputs["config"]["onset"]["horizon_years"] = np.float64(10.0)
    elif case == "age_tuple":
        inputs["schema"]["age_range"] = (0, 120)
    elif case == "age_array":
        inputs["schema"]["age_range"] = np.array([0, 120], dtype=np.int64)
    elif case == "ranges_proxy":
        inputs["schema"]["ranges"] = MappingProxyType(inputs["schema"]["ranges"])
    elif case == "ranges_numpy_keys":
        inputs["schema"]["ranges"] = {
            np.str_(key): value for key, value in inputs["schema"]["ranges"].items()
        }
    else:
        inputs["config"]["onset"] = UserDict(inputs["config"]["onset"])
    expected = pd.concat([inputs["member"], inputs["background"]], ignore_index=True)
    # Frozen independent PCG64(seed19), member count2 then background count5.
    expected = expected.iloc[[7, 2, 8, 3, 11, 8, 11]].reset_index(drop=True)
    fitted = native.fit_generator(**inputs)
    before = _configuration_state(_native_metadata(fitted))
    assert before == _configuration_state({
        **_native_metadata(fitted),
        **{key: inputs[key] for key in CONFIG_ROLES},
    })
    if case == "weight_numpy":
        assert type(fitted.recipe["member_weight"]) is np.float64
    elif case == "horizon_numpy":
        assert type(fitted.config["onset"]["horizon_years"]) is np.float64
    elif case == "age_tuple":
        assert type(fitted.schema["age_range"]) is tuple
    elif case == "age_array":
        assert fitted.schema["age_range"].dtype == np.dtype("int64")
        assert not np.shares_memory(fitted.schema["age_range"], inputs["schema"]["age_range"])
    elif case == "ranges_proxy":
        assert type(fitted.schema["ranges"]) is MappingProxyType
    elif case == "ranges_numpy_keys":
        assert all(type(key) is np.str_ for key in fitted.schema["ranges"])
    else:
        # Materialize the Mapping interface; never invoke its constructor/copy hook.
        assert type(fitted.config["onset"]) is dict
    inputs["schema"]["ranges"]["BMI"][0] = 90
    if case == "age_array":
        inputs["schema"]["age_range"][0] = 90
    inputs["config"]["onset"]["horizon_years"] = 0.01
    inputs["recipe"]["member_weight"] = 1.0
    pd.testing.assert_frame_equal(native.sample_generator(fitted, 7, 19), expected)
    assert _configuration_state(_native_metadata(fitted)) == before
