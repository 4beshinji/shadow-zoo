"""O10-W02 local fit/sample guards on invented tables and fixture adapters.

Fake adapters exercise count/seal contracts only; they certify no trained method.
"""

import copy
import hashlib
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from scipy.stats import norm, rankdata

from shadow_zoo import artifacts as store
from shadow_zoo import generalization as g
from shadow_zoo import learning, release_study
from shadow_zoo.contracts import TableSchema
from shadow_zoo.input_contracts import InputContractError
from shadow_zoo.methods.generators.empirical import lifecycle as core

ENTRIES = ("canonical", "facade")
NONCOPULA = ("bootstrap", "marginals", "rounded_bootstrap")
VALID_TABLES = {
    "constant": {"schema": {"columns": ["x"], "numeric": ["x"], "categorical": []},
                 "records": [{"x": 3.0}, {"x": 3.0}]},
    "single": {"schema": {"columns": ["x"], "numeric": ["x"], "categorical": []},
               "records": [{"x": 0.0}, {"x": 1.0}]},
    "multiple": {"schema": {"columns": ["category", "x", "y"],
                             "numeric": ["x", "y"], "categorical": ["category"]},
                 "records": [{"category": "a", "x": 0.0, "y": 2.0},
                             {"category": "b", "x": 1.0, "y": 5.0}]},
}
COVARIANCE_FAULTS = ("nan", "inf", "wrong_square", "nonsquare", "nonnumeric", "jitter_inf")
PATHS = ("generalization", "release_study")
COUNT_DELTAS = (-1, 0, 1)


def _entry(entry):
    return core if entry == "canonical" else learning


@pytest.mark.parametrize("entry", ENTRIES)
@pytest.mark.parametrize("case", ["one_numeric", "one_categorical", "two_categorical"])
def test_copula_minimum_and_numeric_guard_precedes_covariance_and_records(
    entry, case, monkeypatch
):
    numeric = case == "one_numeric"
    rows = 2 if case == "two_categorical" else 1
    schema = TableSchema(("x",), ("x",) if numeric else (), () if numeric else ("x",))
    member = pd.DataFrame({"x": [1.0] * rows if numeric else ["a"] * rows})
    calls = []

    def forbidden(*args, **kwargs):
        calls.append("calculation_or_records")
        raise AssertionError("invalid copula fit must stop before covariance/serialization")

    monkeypatch.setattr(core.np, "cov", forbidden)
    monkeypatch.setattr(type(member), "to_dict", forbidden)
    with pytest.raises(InputContractError) as caught:
        _entry(entry).fit_empirical(member, schema, 31, {"mechanism": "copula", "rounding": {}})
    details = caught.value.details
    assert details["method"] == "empirical_controls"
    assert details["role"] == "fit_member"
    assert details["observed"] == {
        "rows": rows, "minimum_rows": 2, "numeric_dimensions": int(numeric),
    }
    assert calls == []


@pytest.mark.parametrize("entry", ENTRIES)
@pytest.mark.parametrize("mechanism", NONCOPULA)
def test_single_row_noncopula_fit_remains_valid(entry, mechanism, monkeypatch):
    calls = []
    monkeypatch.setattr(core.np, "cov", lambda *a, **k: calls.append("cov"))
    member = pd.DataFrame({"x": [3.0]})
    module = _entry(entry)
    model = module.fit_empirical(member, TableSchema(("x",), ("x",), ()), 31,
                                 {"mechanism": mechanism, "rounding": {"x": 2.0}})
    expected = [4.0] * 5 if mechanism == "rounded_bootstrap" else [3.0] * 5
    assert module.sample_empirical(model, 5, 11).x.tolist() == expected
    assert "covariance" not in model
    assert calls == []


@pytest.mark.parametrize("entry", ENTRIES)
@pytest.mark.parametrize("fault", COVARIANCE_FAULTS)
def test_invalid_calculated_covariance_rejects_before_model_records(entry, fault, monkeypatch):
    spec = VALID_TABLES["multiple"]
    member = pd.DataFrame(spec["records"])
    covariance = {
        "nan": np.full((2, 2), np.nan), "inf": np.full((2, 2), np.inf),
        "wrong_square": np.eye(3), "nonsquare": np.ones((2, 3)),
        "nonnumeric": np.array([["x", "x"], ["x", "x"]]), "jitter_inf": np.eye(2),
    }[fault]
    calls = []

    def observed_cov(*args, **kwargs):
        calls.append("cov")
        return covariance

    def forbidden_records(*args, **kwargs):
        calls.append("records")
        raise AssertionError("invalid covariance must not become model records")

    monkeypatch.setattr(core.np, "cov", observed_cov)
    monkeypatch.setattr(type(member), "to_dict", forbidden_records)
    if fault == "jitter_inf":
        monkeypatch.setattr(
            core.np, "eye", lambda dimension: np.full((dimension, dimension), np.inf)
        )
    with pytest.raises(InputContractError) as caught:
        _entry(entry).fit_empirical(member, TableSchema.from_dict(spec["schema"]), 31,
                                   {"mechanism": "copula", "rounding": {}})
    details = caught.value.details
    assert details["method"] == "empirical_controls"
    assert details["role"] == "fit_covariance"
    assert details["observed"]["rows"] == 2
    assert details["observed"]["numeric_dimensions"] == 2
    assert calls == ["cov"]


@pytest.mark.parametrize("entry", ENTRIES)
@pytest.mark.parametrize("case", tuple(VALID_TABLES))
def test_normal_copula_state_and_sample_formula_remain_exact(entry, case):
    spec = VALID_TABLES[case]
    frame = pd.DataFrame(spec["records"])
    schema = TableSchema.from_dict(spec["schema"])
    module = _entry(entry)
    params = {"mechanism": "copula", "rounding": {}}
    model = module.fit_empirical(frame, schema, 31, params)
    z = np.column_stack([norm.ppf(rankdata(frame[c]) / 3) for c in schema.numeric])
    covariance = np.atleast_2d(np.cov(z, rowvar=False)) + np.eye(len(schema.numeric)) * 1e-6
    assert model == {"schema": spec["schema"], "params": params, "seed": 31,
                     "records": spec["records"], "formal_privacy_guarantee": None,
                     "covariance": covariance.tolist()}
    rng = np.random.Generator(np.random.PCG64(11))
    expected = frame.take(rng.integers(0, 2, 5)).reset_index(drop=True)
    latent = rng.multivariate_normal(np.zeros(len(schema.numeric)), covariance, 5)
    for j, column in enumerate(schema.numeric):
        support = np.sort(frame[column].to_numpy())
        positions = np.maximum(np.ceil(2 * norm.cdf(latent[:, j])).astype(int) - 1, 0)
        expected[column] = support[positions]
    before = copy.deepcopy(model)
    pd.testing.assert_frame_equal(module.sample_empirical(model, 5, 11), expected)
    assert model == before


def _config():
    path = Path(__file__).parents[1] / "examples/release_study.json"
    value = store.read_json(path)
    worlds = value["base"]["worlds"]
    value["base"]["worlds"] = [
        next(w for w in worlds if w["role"] == role)
        for role in ("fit", "selection", "calibration", "confirmation")
    ]
    value["base"].update(member_count=2, background_count=2, release_count=3)
    value.update(pair_targets=1, neighbors=1, release_scenarios=["single_release"])
    return value


def _fake_registry(delta, calls):
    registry = learning.default_learning_registry()
    original = registry.generators["empirical_controls"]

    def sample(model, count, seed):
        actual = count + delta
        calls.append((count, actual))
        frame = pd.DataFrame(model["records"])
        return frame.iloc[np.arange(actual) % len(frame)].reset_index(drop=True)

    registry.generators[original.name] = learning.GeneratorLifecycle(
        original.name, "count-fixture-v1", original.fit, sample
    )
    return registry


@pytest.mark.parametrize("path", PATHS)
@pytest.mark.parametrize("delta", COUNT_DELTAS)
def test_both_sample_paths_count_before_records_and_success_receipt(
    path, delta, tmp_path, monkeypatch
):
    config, calls, events = _config(), [], []
    registry = _fake_registry(delta, calls)
    active = [False]
    task = g._task
    to_dict = pd.DataFrame.to_dict
    module = g if path == "generalization" else release_study
    validate = module.validate

    def checked_validate(frame, schema):
        if active[0]:
            events.append("validate")
        return validate(frame, schema)

    def checked_records(frame, *args, **kwargs):
        if active[0]:
            events.append("records")
            assert delta == 0, "count mismatch serialized records before rejection"
        return to_dict(frame, *args, **kwargs)

    def counted_task(root, stage, identity, inputs, compute):
        def checked_compute():
            active[0] = stage in {"sample", "study_sample"}
            try:
                return compute()
            finally:
                active[0] = False
        return task(root, stage, identity, inputs, checked_compute)

    monkeypatch.setattr(g, "_task", counted_task)
    monkeypatch.setattr(module, "validate", checked_validate)
    monkeypatch.setattr(pd.DataFrame, "to_dict", checked_records)
    monkeypatch.setattr(release_study, "default_learning_registry", lambda: registry)

    def execute():
        if path == "generalization":
            return g.run(config["base"], tmp_path, until="sample", learning=registry)
        return release_study.run(config, tmp_path, until="predict")

    if delta:
        with pytest.raises(ValueError, match="Sampling row count differs") as caught:
            execute()
        if path == "release_study":
            assert caught.value.details["observed"] == {
                "requested_count": 3, "actual_count": 3 + delta,
            }
        assert calls == [(3, 3 + delta)]
        assert events == ["validate"]
        assert not (tmp_path / "sample-seal.json").exists()
        assert not (tmp_path / "study-predict-seal.json").exists()
        for receipt in tmp_path.rglob("receipt.json"):
            assert store.read_json(receipt)["key"]["stage"] not in {"sample", "study_sample"}
    else:
        execute()
        assert calls and all(pair == (3, 3) for pair in calls)
        assert events.count("validate") == events.count("records") > 0
        seal = "sample-seal.json" if path == "generalization" else "study-predict-seal.json"
        assert (tmp_path / seal).is_file()


@pytest.mark.parametrize("path", PATHS)
@pytest.mark.parametrize("field", ["member_count", "background_count", "release_count"])
@pytest.mark.parametrize("count", [1, True, False])
def test_upper_minimum_and_bool_counts_reject_at_prepare(path, field, count, tmp_path, monkeypatch):
    config, calls = _config(), []
    config["base"][field] = count
    registry = _fake_registry(0, calls)
    monkeypatch.setattr(release_study, "default_learning_registry", lambda: registry)
    with pytest.raises(ValueError, match="counts of at least two|paired target budget"):
        if path == "generalization":
            g.run(config["base"], tmp_path, until="sample", learning=registry)
        else:
            release_study.run(config, tmp_path, until="predict")
    assert calls == []
    assert not (tmp_path / "plan.lock.json").exists()
    assert not list(tmp_path.rglob("receipt.json"))


@pytest.mark.parametrize("entry", ENTRIES)
@pytest.mark.parametrize("count", [True, False])
def test_low_level_bool_count_stops_before_rng(entry, count, monkeypatch):
    model = {"unused": "bool count must stop before model parsing"}
    calls = []
    monkeypatch.setattr(core.np.random, "default_rng", lambda *a: calls.append("rng"))
    with pytest.raises(InputContractError) as caught:
        _entry(entry).sample_empirical(model, count, 11)
    assert caught.value.details["role"] == "sample_count"
    assert calls == []


def test_new_adapter_revision_rejects_existing_plan_without_rewriting_it(tmp_path):
    config = _config()["base"]
    old_registry = learning.default_learning_registry()
    current = old_registry.generators["empirical_controls"]
    assert current.version == "2"
    assert core.IMPLEMENTATION_REVISION == "1.0.2"
    old_registry.generators[current.name] = learning.GeneratorLifecycle(
        current.name, "1", current.fit, current.sample
    )
    g.run(config, tmp_path, until="prepare", learning=old_registry)
    plan = tmp_path / "plan.lock.json"
    before = hashlib.sha256(plan.read_bytes()).hexdigest()
    with pytest.raises(ValueError, match="changed"):
        g.run(config, tmp_path, until="prepare")
    assert hashlib.sha256(plan.read_bytes()).hexdigest() == before
    assert not list(tmp_path.rglob("receipt.json"))
