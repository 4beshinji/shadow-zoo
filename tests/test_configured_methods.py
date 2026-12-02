"""External method parameters, independent RNG streams and staged experimental axes."""

import copy
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from shadow_zoo import artifacts as store
from shadow_zoo import experiment_matrix, tabular
from shadow_zoo.attribute import predict_attribute_bank
from shadow_zoo.contextual import GenerationContext
from shadow_zoo.contracts import AttributeTask, TableSchema
from shadow_zoo.methods import configured as bank

SCHEMA = TableSchema(("x", "y", "target"), ("x", "y"), ("target",))


def frame(n, seed):
    rng = np.random.default_rng(seed)
    return pd.DataFrame(
        {"x": rng.normal(size=n), "y": rng.normal(size=n), "target": rng.choice(["a", "b"], n)}
    )


def request(method, parameters, label="answer"):
    return {"id": label, "method": method, "parameters": parameters}


def fixture_audit(requests, schema, track, *, attribute=None, profile=None):
    from .test_audit_backend_binding import _review_document

    contracts = [bank.setting_contract(r, schema, track, attribute=attribute, profile=profile)
                 for r in requests]
    return _review_document({bank.review_key(c): c for c in contracts})


def params(requests, track, schema=SCHEMA, **kwargs):
    return {"methods": requests, "static_audit": fixture_audit(requests, schema, track, **kwargs)}


def test_method_catalog_has_no_grid_or_seed_replicas():
    methods = bank.definitions()
    assert "tabular.mia.local_influence" in methods
    assert not any("k1" in name or "k10" in name for name in methods)
    assert all(not {"seed", "seeds", "grid"} & set(d["parameter_names"]) for d in methods.values())
    assert methods["tabular.generator.identity"]["seed_source"] == "unused"


@pytest.mark.parametrize(
    "parameters",
    [
        {"columns": ["x"], "neighbors": True, "bandwidth": 0.5},
        {"columns": ["x"], "neighbors": 3, "bandwidth": 0},
        {"columns": ["missing"], "neighbors": 3, "bandwidth": 0.5},
        {"columns": ["x"], "neighbors": 3, "bandwidth": 0.5, "seed": 4},
    ],
)
def test_invalid_parameters_are_rejected(parameters):
    with pytest.raises(ValueError):
        bank.validate_setting(request("tabular.mia.local_influence", parameters), SCHEMA, "mia")


def test_nested_seed_is_not_allowed_to_override_the_run():
    from .test_clinical_methods import SCHEMA as CLINICAL_SCHEMA

    r = request(
        "clinical.generator.composition",
        {"steps": [{"mechanism": "identity", "seed": 99}, {"mechanism": "identity"}]},
    )
    with pytest.raises(ValueError, match="Seeds belong"):
        bank.validate_setting(r, CLINICAL_SCHEMA, "generator")


def test_parent_validation_preserves_native_parameter_domains():
    from .test_clinical_methods import SCHEMA as CLINICAL_SCHEMA

    valid = request(
        "clinical.parent.nonrare_mixup", {"neighbors": 2, "strength": 0.2, "columns": ["BMI"]}
    )
    bank.validate_setting(valid, CLINICAL_SCHEMA, "generator")
    bad = [
        request("clinical.parent.graph_subsample", {"neighbors": 2, "strength": 0.2}),
        request(
            "clinical.parent.nonrare_mixup", {"neighbors": 2, "strength": 1, "columns": ["BMI"]}
        ),
        request(
            "clinical.parent.nonrare_mixup", {"neighbors": 2, "strength": 0.2, "columns": ["time"]}
        ),
        request("clinical.parent.risk_time_exchange", {"risk_bins": 65, "fraction": 0.2}),
    ]
    for r in bad:
        with pytest.raises(ValueError):
            bank.validate_setting(r, CLINICAL_SCHEMA, "generator")


def test_generator_rng_is_reproducible_label_and_order_independent():
    c, b = frame(32, 1), frame(40, 2)
    a = request("tabular.generator.row_bootstrap", {}, "bootstrap")
    other = request("tabular.generator.category_permutation", {"columns": ["target"]}, "shuffle")
    p = params([a, other], "generator")
    first, metadata = bank.generate_bank(c, b, SCHEMA, 17, p)
    p["methods"].reverse()
    again, _ = bank.generate_bank(c, b, SCHEMA, 17, p)
    changed, _ = bank.generate_bank(c, b, SCHEMA, 18, p)
    pd.testing.assert_frame_equal(first["bootstrap"], again["bootstrap"])
    assert not changed["bootstrap"].equals(first["bootstrap"])
    p["methods"] = [{**a, "id": "renamed"}]
    renamed, _ = bank.generate_bank(c, b, SCHEMA, 17, p)
    pd.testing.assert_frame_equal(first["bootstrap"], renamed["renamed"])
    assert metadata["methods"]["bootstrap"]["effective_seed"] == 17


def test_a_parameter_change_requires_its_own_review():
    r = request(
        "tabular.mia.local_influence",
        {"columns": ["x", "y"], "neighbors": 1, "bandwidth": "normal_reference"},
    )
    p = params([r], "mia")
    p["methods"][0]["parameters"]["neighbors"] = 3
    with pytest.raises(ValueError, match="no static audit"):
        bank.predict_mia_bank(frame(12, 1), frame(16, 2), frame(4, 3), SCHEMA, p)


def test_configured_mia_preserves_all_seven_original_default_calculations():
    c, b, q = frame(24, 1), frame(32, 2), frame(9, 3)
    cases = [
        ("full_distance", "distance", {"columns": list(SCHEMA.columns)}),
        ("numeric_distance", "distance", {"columns": list(SCHEMA.numeric)}),
        ("full_density", "gaussian_logratio", {"columns": list(SCHEMA.columns), "bandwidth": 0.75}),
        (
            "numeric_logratio",
            "gaussian_logratio",
            {"columns": list(SCHEMA.numeric), "bandwidth": 0.75},
        ),
        (
            "gen_lra_onehot_k1",
            "local_influence",
            {"columns": list(SCHEMA.columns), "neighbors": 1, "bandwidth": "normal_reference"},
        ),
        (
            "gen_lra_onehot_k10",
            "local_influence",
            {"columns": list(SCHEMA.columns), "neighbors": 10, "bandwidth": "normal_reference"},
        ),
        (
            "domias_numeric_covariance",
            "covariance_logratio",
            {
                "columns": list(SCHEMA.numeric),
                "bandwidth": "scott",
                "denominator_floor": 1e-10,
                "fallback_bandwidth": 0.75,
            },
        ),
    ]
    requests = [request("tabular.mia." + method, p, old) for old, method, p in cases]
    expected, _ = tabular.predict_bank(c, b, q, SCHEMA, {"methods": list(tabular.ATTACKS)})
    actual, _ = bank.predict_mia_bank(c, b, q, SCHEMA, params(requests, "mia"))
    for label in expected:
        np.testing.assert_array_equal(actual[label], expected[label])


def test_neighbors_and_bandwidth_are_actual_runtime_parameters():
    c, b, q = frame(24, 1), frame(32, 2), frame(9, 3)
    requests = [
        request(
            "tabular.mia.local_influence",
            {"columns": ["x", "y"], "neighbors": k, "bandwidth": h},
            f"k{k}-h{h}",
        )
        for k, h in [(3, 0.5), (5, 0.5), (3, 1.25)]
    ]
    actual, _ = bank.predict_mia_bank(c, b, q, SCHEMA, params(requests, "mia"))
    assert not np.array_equal(actual["k3-h0.5"], actual["k5-h0.5"])
    assert not np.array_equal(actual["k3-h0.5"], actual["k3-h1.25"])


def test_aia_uses_external_reference_and_k_and_saved_preprocessing():
    c, b, q = frame(24, 1), frame(32, 2), frame(9, 3).drop(columns="target")
    task = AttributeTask("target", ("x", "y"))
    requests = [
        request("tabular.aia.knn", {"reference": ref, "neighbors": 3}, ref)
        for ref in ["release", "background"]
    ]
    p = params(requests, "aia", attribute=task)
    prepared = bank.prepare_aia({"background": b, "query": q}, SCHEMA, p, task)
    p["preprocessing"] = prepared["preprocessing"]
    actual, _ = bank.predict_aia_bank(c, b, q, SCHEMA, task, p)
    for ref in ["release", "background"]:
        expected, _ = predict_attribute_bank(
            c, b, q, SCHEMA, task, {"methods": [ref + "_knn"], "neighbors": 3}
        )
        np.testing.assert_array_equal(actual[ref], expected[ref + "_knn"])


def test_clinical_recipe_uses_external_seed_and_unregistered_scale():
    from shadow_zoo.methods.composition.generator_dispatch import generate_recipe

    from .test_clinical_methods import ROLES
    from .test_clinical_methods import SCHEMA as CLINICAL_SCHEMA
    from .test_clinical_methods import frame as clinical_frame

    c, b = clinical_frame(24, 1), clinical_frame(32, 2)
    r = request("clinical.generator.gaussian_noise", {"scale": 0.017, "scope": "clinical"})
    config = {"schema": {"ranges": {}}, "population": {"age_range": [40, 74]}}
    profile = {"columns": ROLES.roles, "config": config, "owner_schema": {}}
    p = params([r], "generator", CLINICAL_SCHEMA, profile=profile)
    p.update(columns=ROLES.roles, config=config)
    actual, _ = bank.generate_bank(c, b, CLINICAL_SCHEMA, 91, p)
    expected, _ = generate_recipe(
        ROLES.normalize(c),
        ROLES.normalize(b),
        ROLES.configuration(config),
        {"mechanism": "gaussian_noise", **r["parameters"], "seed": 91},
    )
    pd.testing.assert_frame_equal(actual["answer"], ROLES.restore(expected))
    changed, _ = bank.generate_bank(c, b, CLINICAL_SCHEMA, 92, p)
    assert not actual["answer"].equals(changed["answer"])
    with pytest.raises(ValueError, match="Execution context differs"):
        bank.generate_context(GenerationContext(CLINICAL_SCHEMA, c, b, 91, {}), p)


def matrix_fixture():
    base = store.read_json(Path(__file__).parents[1] / "examples/synthetic_mia.json")
    base.update(
        member_count=4,
        background_count=8,
        fold_counts={"fit": 1, "calibration": 1, "evaluation": 1},
        rare=None,
    )
    schema = TableSchema.from_dict(base["dataset"]["params"]["schema"])
    g = [
        request(
            "tabular.generator.numeric_rounding",
            {"rounding": {"age": width}, "multipliers": {}},
            "release",
        )
        for width in [1, 5]
    ]
    a = [
        request(
            "tabular.mia.local_influence",
            {"columns": list(schema.columns), "neighbors": 3, "bandwidth": "normal_reference"},
            "lra",
        )
    ]
    base["generator"] = {
        "adapter": "configured_processing",
        "outputs": ["release"],
        "params": {"methods": [g[0]], "static_audit": fixture_audit(g, schema, "generator")},
    }
    base["attack"] = {
        "adapter": "configured_mia",
        "outputs": ["lra"],
        "params": params(a, "mia", schema),
    }
    base["baseline"] = "lra"
    del base["partition_seed"], base["processing_seed"]
    return {
        "schema_version": "shadow-zoo-matrix-v1",
        "base": base,
        "parameters": [
            {
                "path": ["generator", "params", "methods", 0, "parameters", "rounding", "age"],
                "values": [1, 5],
            }
        ],
        "partition_seeds": [71],
        "processing_seeds": [81, 82],
    }


def test_matrix_changes_only_explicit_axes_and_reuses_source_assignments(tmp_path):
    config = matrix_fixture()
    cells = experiment_matrix.expand(config)
    assert len(cells) == 4 and len({r["sha256"] for r in cells}) == 4
    result = experiment_matrix.run(config, tmp_path, until="score")
    plans = [store.read_json(tmp_path / "cells" / r["sha256"] / "plan.lock.json") for r in cells]
    assert all(
        [e["source_ids"] for e in p["episodes"]] == [e["source_ids"] for e in plans[0]["episodes"]]
        for p in plans
    )
    assert experiment_matrix.run(config, tmp_path, anchor=result["matrix_sha256"]) == result
    assert (tmp_path / "predictions.json").exists()
    changed = copy.deepcopy(config)
    changed["processing_seeds"] = [99]
    with pytest.raises(ValueError, match="Immutable artifact differs"):
        experiment_matrix.run(changed, tmp_path)


def test_matrix_checks_all_static_settings_before_any_generator_runs(tmp_path, monkeypatch):
    config = matrix_fixture()
    config["parameters"][0]["values"] = [1, 7]
    called = []
    monkeypatch.setattr(bank, "_generate", lambda *a: called.append(a))
    with pytest.raises(ValueError, match="no static audit"):
        experiment_matrix.run(config, tmp_path)
    assert not called


def test_configured_aia_runner_uses_same_generation_review_at_prepare_and_execute(tmp_path):
    config = matrix_fixture()
    config["parameters"] = []
    config["processing_seeds"] = [81]
    base = config["base"]
    schema = TableSchema.from_dict(base["dataset"]["params"]["schema"])
    task = AttributeTask("region", ("amount", "age"))
    attack = request("tabular.aia.knn", {"reference": "release", "neighbors": 3}, "aia")
    base.update(
        schema_version="shadow-zoo-aia-v1", task="release_aia_row",
        attribute={"target": task.target, "known_columns": list(task.known_columns)},
        background_source="episode", baseline="aia",
        attack={"adapter": "configured_aia", "outputs": ["aia"],
                "params": params([attack], "aia", schema, attribute=task)},
    )
    del base["target_fpr"]
    result = experiment_matrix.run(config, tmp_path)
    assert result["stage"] == "score"
    cell = experiment_matrix.expand(config)[0]
    root = tmp_path / "cells" / cell["sha256"]
    seal = store.read_json(root / "predict-seal.json")
    assert len(seal["records"]) == 3
    for record in seal["records"]:
        prediction = store.verified_json(root, record["prediction"])
        assert prediction["truth_argument_passed"] is False
        assert set(prediction["predictions"]) == {"aia"}


@pytest.mark.parametrize("seed", [True, -1, 2**32])
def test_matrix_rejects_invalid_seed_axes(seed):
    config = matrix_fixture()
    config["processing_seeds"] = [seed]
    with pytest.raises(ValueError, match="uint32"):
        experiment_matrix.expand(config)


def _ad01w02_distance_xy_matrix():
    """Private test fixture, not a production review or an audit approval helper."""
    schema = TableSchema(("x", "y"), ("x", "y"), ())
    generator = request("tabular.generator.identity", {}, "release")
    attacks = [request("tabular.mia.distance", {"columns": [c]}, "distance") for c in ("x", "y")]
    def fixture_parameters(requests, track):
        return {"methods": [requests[0]],
                "static_audit": fixture_audit(requests, schema, track)}

    base = store.read_json(Path(__file__).parents[1] / "examples/synthetic_mia.json")
    base.update(member_count=4, background_count=8,
                fold_counts={"fit": 1, "calibration": 1, "evaluation": 1}, rare=None,
                baseline="distance")
    base["dataset"]["params"].update(schema=schema.as_dict(), train_rows=32, test_rows=16)
    base["generator"] = {"adapter": "configured_processing", "outputs": ["release"],
                         "params": fixture_parameters([generator], "generator")}
    base["attack"] = {"adapter": "configured_mia", "outputs": ["distance"],
                      "params": fixture_parameters(attacks, "mia")}
    del base["partition_seed"], base["processing_seed"]
    return {
        "schema_version": "shadow-zoo-matrix-v1", "base": base,
        "parameters": [{"path": ["attack", "params", "methods", 0, "parameters", "columns"],
                        "values": [["x"], ["y"]]}],
        "partition_seeds": [71], "processing_seeds": [81],
    }


def test_ad01w02_regular_xy_axis_prepares_both_settings_before_generation(tmp_path, monkeypatch):
    config = _ad01w02_distance_xy_matrix()
    cells = experiment_matrix.expand(config)
    assert len(cells) == len({c["sha256"] for c in cells}) == 2
    schema = TableSchema.from_dict(config["base"]["dataset"]["params"]["schema"])
    assert schema == TableSchema(("x", "y"), ("x", "y"), ())
    keys = [bank.review_key(bank.setting_contract(
        c["config"]["attack"]["params"]["methods"][0], schema, "mia"
    )) for c in cells]
    assert len(set(keys)) == 2
    assert set(config["base"]["attack"]["params"]["static_audit"]["methods"]) == set(keys)
    actual_run, actual_generate = experiment_matrix.runner.run, bank._generate
    prepared, events, generated = [], [], []

    def observed_run(cell, output, **kwargs):
        column = cell["attack"]["params"]["methods"][0]["parameters"]["columns"][0]
        stage = kwargs.get("until", "score")
        events.append(("run", stage, column))
        result = actual_run(cell, output, **kwargs)
        if stage == "prepare":
            prepared.append(column)
            events.append(("prepared", column))
        return result

    def observed_generate(*args, **kwargs):
        assert prepared == ["x", "y"]
        generated.append(args)
        return actual_generate(*args, **kwargs)

    monkeypatch.setattr(experiment_matrix.runner, "run", observed_run)
    monkeypatch.setattr(bank, "_generate", observed_generate)
    result = experiment_matrix.run(config, tmp_path)
    assert events[:4] == [("run", "prepare", "x"), ("prepared", "x"),
                          ("run", "prepare", "y"), ("prepared", "y")]
    assert len(generated) == 6  # Two cells, each with fit/calibration/evaluation episodes.
    assert result["stage"] == "score"
    refs = result["runs"]
    assert len(refs) == len({r["config_sha256"] for r in refs}) == 2
    assert [r["config_sha256"] for r in refs] == [c["sha256"] for c in cells]
    predictions = store.read_json(tmp_path / "predictions.json")["records"]
    assert len(predictions) == len({r["path"] for r in predictions}) == 2
    assert [r["path"] for r in predictions] == [
        f"cells/{c['sha256']}/predict-seal.json" for c in cells
    ]


@pytest.mark.parametrize("missing_column", ["x", "y"])
def test_ad01w02_valid_xy_axis_missing_review_stops_at_prepare_without_generation(
    tmp_path, monkeypatch, missing_column
):
    config = _ad01w02_distance_xy_matrix()
    base = config["base"]
    schema = TableSchema.from_dict(base["dataset"]["params"]["schema"])
    settings = [request("tabular.mia.distance", {"columns": [c]}, "distance") for c in ("x", "y")]
    # Both settings pass the schema/parameter contract; only one source-bound
    # review is missing. This is independent of malformed-path rejection.
    assert all(bank.validate_setting(r, schema, "mia") for r in settings)
    keys = {r["parameters"]["columns"][0]: bank.review_key(
        bank.setting_contract(r, schema, "mia")
    ) for r in settings}
    audit = base["attack"]["params"]["static_audit"]
    del audit["methods"][keys[missing_column]]
    assert len(audit["methods"]) == 1
    cells = experiment_matrix.expand(config)
    assert len(cells) == len({c["sha256"] for c in cells}) == 2
    generated = []
    monkeypatch.setattr(bank, "_generate", lambda *a, **k: generated.append(a))
    with pytest.raises(ValueError, match="Method has no static audit") as error:
        experiment_matrix.run(config, tmp_path)
    assert str(error.value) == f"Method has no static audit: {keys[missing_column]}"
    assert generated == []
    assert (tmp_path / "matrix.lock.json").exists()  # Valid expansion reached prepare.
    assert not (tmp_path / "predictions.json").exists()
    assert not (tmp_path / "score-receipt.json").exists()
    assert not list(tmp_path.glob("cells/*/generate-seal.json"))
    failed = cells[0 if missing_column == "x" else 1]
    assert not (tmp_path / "cells" / failed["sha256"] / "plan.lock.json").exists()
    if missing_column == "y":
        assert (tmp_path / "cells" / cells[0]["sha256"] / "plan.lock.json").exists()
