"""Applicability, explicit CSV semantics, sealed preprocessing and RNG regressions."""

import copy
import json

import numpy as np
import pandas as pd
import pytest

from shadow_zoo import artifacts as store
from shadow_zoo import runner
from shadow_zoo.contracts import TableSchema
from shadow_zoo.datasets import load_csv, load_synthetic
from shadow_zoo.input_contracts import InputContractError, MethodDependencyError
from shadow_zoo.preprocessing import TabularPreprocessor
from shadow_zoo.tabular import GENERATORS, generate_bank, predict_bank, validate


def test_mixed_categories_are_rejected_with_column_dtype_and_method(config):
    bundle = load_synthetic(config["dataset"]["params"])
    c, b, q = [bundle.partitions["train"].iloc[:24].copy() for _ in range(3)]
    b.loc[0, "region"] = 1
    with pytest.raises(InputContractError) as caught:
        predict_bank(c, b, q, bundle.schema, {"methods": ["full_distance"]})
    assert caught.value.details["method"] == "full_distance"
    assert caught.value.details["role"] == "background"
    assert caught.value.details["observed"]["column"] == "region"
    assert caught.value.details["observed"]["value_kinds"] == ["number", "string"]


@pytest.mark.parametrize("bad", ["numeric_string", "missing", "infinity", "complex"])
def test_real_numeric_dtype_and_finite_contracts(bad):
    schema = TableSchema(("x",), ("x",), ())
    values = {
        "numeric_string": ["1", "2"],
        "missing": [1.0, np.nan],
        "infinity": [1.0, np.inf],
        "complex": [1 + 2j, 3 + 4j],
    }
    with pytest.raises(InputContractError) as caught:
        validate(pd.DataFrame({"x": values[bad]}), schema)
    assert caught.value.details["observed"]["column"] == "x"


def test_numeric_singleton_identity_does_not_compute_unused_copula():
    schema = TableSchema(("x",), ("x",), ())
    member, background = pd.DataFrame({"x": [2.0]}), pd.DataFrame({"x": [4.0, 5.0]})
    params = {"families": ["identity", "background_null"], "rounding": {}, "multipliers": {}}
    outputs, _ = generate_bank(member, background, schema, 71, params)
    pd.testing.assert_frame_equal(outputs["identity"], member)
    assert len(outputs["background_null"]) == 1
    with pytest.raises(InputContractError, match="at least 2"):
        generate_bank(
            member, background, schema, 71, {**params, "families": ["numeric_gaussian_copula"]}
        )


def test_generator_shared_rng_is_unchanged_when_requesting_one_family(config):
    bundle = load_synthetic(config["dataset"]["params"])
    member, background = bundle.partitions["train"].iloc[:24], bundle.partitions["test"].iloc[:32]
    params = {"families": list(GENERATORS), "rounding": {"age": 5}, "multipliers": {}}
    all_values, _ = generate_bank(member, background, bundle.schema, 71, params)
    for family in GENERATORS:
        one, _ = generate_bank(
            member, background, bundle.schema, 71, {**params, "families": [family]}
        )
        pd.testing.assert_frame_equal(one[family], all_values[family])


def test_covariance_kde_reports_rows_dimensions_without_switching_estimator():
    schema = TableSchema(("x", "y", "z"), ("x", "y", "z"), ())
    source = pd.DataFrame(np.random.default_rng(17).normal(size=(20, 3)), columns=schema.columns)
    with pytest.raises(InputContractError) as caught:
        predict_bank(
            source.iloc[:2],
            source,
            source.iloc[:4],
            schema,
            {"methods": ["domias_numeric_covariance"]},
        )
    assert caught.value.details["observed"]["rows"] == 2
    assert caught.value.details["observed"]["numeric_dimensions"] == 3
    values, meta = predict_bank(
        source.iloc[:2], source, source.iloc[:4], schema, {"methods": ["full_density"]}
    )
    assert np.isfinite(values["full_density"]).all()
    assert not meta["DOMIAS_covariance_fallback"]


def test_saved_preprocessing_keeps_background_scales_and_unknown_bin():
    schema = TableSchema(("x", "region"), ("x",), ("region",))
    reference = pd.DataFrame({"x": [0.0, 2.0], "region": ["a", "b"]})
    original = reference.copy(deep=True)
    state = TabularPreprocessor.fit(reference, schema, schema.columns)
    restored = TabularPreprocessor.from_dict(json.loads(json.dumps(state.as_dict())))
    query = pd.DataFrame({"region": ["z"], "x": [100.0]}, index=[99])
    np.testing.assert_array_equal(restored.transform(query), [[99.0, 0.0, 0.0, 1.0]])
    np.testing.assert_array_equal(restored.transform(reference), state.transform(reference))
    pd.testing.assert_frame_equal(reference, original)
    changed = state.as_dict()
    changed["state"]["parameters"]["x"]["mean"] = 999
    with pytest.raises(InputContractError, match="hash differs"):
        TabularPreprocessor.from_dict(changed)
    with pytest.raises(InputContractError, match="binding differs"):
        restored.check_reference(reference.iloc[::-1], schema, schema.columns)
    with pytest.raises(InputContractError, match="role is not permitted"):
        TabularPreprocessor.fit(reference, schema, schema.columns, fit_role="confirmation")


def test_runner_seals_reuses_preprocessing_without_refit(config, tmp_path, monkeypatch):
    root = tmp_path / "run"
    runner.run(config, root, until="prepare")
    plan = store.read_json(root / "plan.lock.json")
    assert all(e["input_preparation"]["attack"] for e in plan["episodes"])

    def forbidden(*args, **kwargs):
        raise AssertionError("Prediction refitted sealed preprocessing")

    monkeypatch.setattr(TabularPreprocessor, "fit", forbidden)
    first = runner.run(config, root)
    assert runner.run(config, root, anchor=first["plan_sha256"])["result"] == first["result"]
    prep = plan["episodes"][0]["input_preparation"]["attack"]
    (root / prep["path"]).write_text("{}")
    with pytest.raises(ValueError, match="hash mismatch"):
        runner.run(config, root)


def test_csv_explicit_tokens_dtype_delimiter_and_custody(tmp_path):
    schema = TableSchema(("value", "region"), ("value",), ("region",))
    for split, offset in (("train", 0), ("test", 10)):
        (tmp_path / f"{split}.csv").write_text(f"value;region\n{offset + 1};NA\n{offset + 2};b\n")
    params = {
        "schema": schema.as_dict(),
        **{split: str(tmp_path / f"{split}.csv") for split in ("train", "test")},
        "read_options": {
            "sep": ";",
            "keep_default_na": False,
            "dtype": {"value": "float64", "region": "string"},
        },
    }
    bundle = load_csv(params)
    assert bundle.partitions["train"].region.tolist() == ["NA", "b"]
    assert bundle.custody["read_options"]["on_bad_lines"] == "error"
    changed = copy.deepcopy(params)
    changed["read_options"]["keep_default_na"] = True
    with pytest.raises(InputContractError, match="missing values"):
        load_csv(changed)
    changed["read_options"]["on_bad_lines"] = "skip"
    with pytest.raises(InputContractError, match="unsupported read_options"):
        load_csv(changed)


def test_cli_classifies_input_dependency_and_unexpected_failures(monkeypatch, capsys):
    from shadow_zoo import __main__ as cli

    for error, status, code in (
        (
            InputContractError("probe", "release", "requires rows > dimensions"),
            "input_incompatible",
            2,
        ),
        (ModuleNotFoundError("explicit optional backend absent"), "dependency_unavailable", 3),
        (
            MethodDependencyError("reference_copula", "explicit backend absent"),
            "dependency_unavailable",
            3,
        ),
    ):

        def fail(error=error):
            raise error

        monkeypatch.setattr(cli, "_main", fail)
        with pytest.raises(SystemExit) as caught:
            cli.main()
        assert caught.value.code == code
        assert json.loads(capsys.readouterr().err)["status"] == status

    def broken():
        raise IndexError("unexpected implementation failure")

    monkeypatch.setattr(cli, "_main", broken)
    with pytest.raises(IndexError):
        cli.main()
    assert json.loads(capsys.readouterr().err)["status"] == "implementation_error"


def test_reference_backend_dependency_is_explicit_and_keeps_value_error_compatibility():
    from shadow_zoo.methods.backends import MethodBackends, synthesis_backend, using_backends

    with using_backends(MethodBackends()):
        with pytest.raises(MethodDependencyError, match="explicit synthesis backend") as caught:
            synthesis_backend()
    assert isinstance(caught.value, ValueError)
    assert caught.value.details["status"] == "dependency_unavailable"


def test_contextual_table_errors_identify_method_and_role():
    from shadow_zoo.contextual import VisibleEpisode

    schema = TableSchema(("x",), ("x",), ())
    valid = pd.DataFrame({"x": [1.0, 2.0]})
    episode = VisibleEpisode(schema, valid, valid, pd.DataFrame({"x": [np.nan]}), ("q",))
    with pytest.raises(InputContractError) as caught:
        episode.validate(method="audited-setting")
    assert caught.value.details["method"] == "audited-setting"
    assert caught.value.details["role"] == "query"
