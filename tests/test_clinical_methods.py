"""Standalone clinical method connections, with dataset-owned column names and reviews."""

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from shadow_zoo import runner
from shadow_zoo.contextual import VisibleEpisode
from shadow_zoo.contracts import AttributeTask, TableSchema
from shadow_zoo.methods import api
from shadow_zoo.methods.common.tabular import CATEGORICAL, COLUMNS, QI
from shadow_zoo.registry import default_registry

PRIMARY_REFERENCES = [
    {
        "locator": "git:10852fc:pwscup/cup2026/methods/generators/noise_rounding/processing.py",
        "sha256": "aa20fb7122f7cbebe5fe092542e387e63666ecfba022efe41db545286590f5e8",
    },
    {
        "locator": "git:10852fc:pwscup/cup2026/methods/mia/density_ratio/covariance.py",
        "sha256": "4d6084140b34403ddf3e750ae6b16b6dde44d24038589d56ba65113bfe6d4476",
    },
    {
        "locator": "git:10852fc:pwscup/cup2026/methods/aia/conditional_window/candidates.py",
        "sha256": "190ff284710591e378a77b9e78d8cc97f06eb092ef31ed5e91242f0a727b9c48",
    },
    {
        "locator": "https://github.com/vanderschaarlab/DOMIAS/blob/9527dab320f9d41372e1f67e0d5c2b80becfdd61/src/domias/evaluator.py",
        "sha256": "d455600f448f8cf072def8dd8790b22c95f6316a69626311a35adfbc0d7b5f8c",
    },
    {
        "locator": "https://arxiv.org/html/2508.21146v2",
        "sha256": "765fd46072d4d03680ea2ea86690304b77a3cd753d1ee09dd037f7ac303dbbec",
    },
    {
        "locator": "official-kit:main-attack-20260928/attack/aia.py",
        "sha256": "f1cfa55c491f5d3447192c381179a69358602091f68bdaf0fbbf10d35f08048a",
    },
]

ROLES = api.ClinicalColumns({r: f"field_{i}" for i, r in enumerate(COLUMNS)})
SCHEMA = TableSchema(
    tuple(ROLES.roles[r] for r in COLUMNS),
    tuple(ROLES.roles[r] for r in COLUMNS if r not in CATEGORICAL),
    tuple(ROLES.roles[r] for r in COLUMNS if r in CATEGORICAL),
)


def frame(rows, seed):
    rng = np.random.default_rng(seed)
    data = {r: rng.normal(i + 20, 2, rows) for i, r in enumerate(COLUMNS) if r not in CATEGORICAL}
    data["age"] = rng.integers(40, 75, rows)
    data["time"] = rng.uniform(0.1, 10, rows)
    for c in ("sex", "smoking"):
        data[c] = rng.integers(0, 2, rows)
    data["prefecture"] = rng.choice(["a", "b"], rows)
    event = rng.integers(0, 3, rows)
    data["onset"] = (event == 1).astype(int)
    data["death"] = (event == 2).astype(int)
    return pd.DataFrame(data).loc[:, COLUMNS].rename(columns=ROLES.roles)


def audit_for(requests, track, *, config=None, attribute=None):
    from .test_audit_backend_binding import _review_document

    if track == "aia" and attribute is None:
        attribute = AttributeTask(ROLES.roles["time"], tuple(ROLES.roles[c] for c in QI))
    contracts = [api.request_contract(r, track, ROLES, schema=SCHEMA, attribute=attribute,
                                      config=config) for r in requests]
    return _review_document({api.review_key(c): c for c in contracts})


def params(requests, track, *, config=None):
    result = {
        "methods": requests, "columns": ROLES.roles,
        "static_audit": audit_for(requests, track, config=config),
    }
    if config is not None:
        result["config"] = config
    return result


def test_independent_registry_runs_renamed_generator_and_mia_aia(tmp_path):
    registry = default_registry()
    c, b, q = frame(24, 1), frame(32, 2), frame(6, 3)
    requests = [
        {
            "id": "unchanged",
            "mechanism": "recipe",
            "parameters": {"mechanism": "identity"},
        }
    ]
    p = params(requests, "generator", config={
        "schema": {"ranges": {}}, "population": {"age_range": [40, 74]},
    })
    generated, _ = registry.get("generator", "clinical_processing").function(c, b, SCHEMA, 91, p)
    assert tuple(generated["unchanged"]) == SCHEMA.columns
    assert sorted(map(tuple, generated["unchanged"].to_numpy())) == sorted(map(tuple, c.to_numpy()))
    # Use the same independent source partitions for normal Zoo scoring and resume.
    for name, seed in [("train", 100), ("test", 200)]:
        frame(160, seed).to_csv(tmp_path / (name + ".csv"), index=False)
    from shadow_zoo.artifacts import read_json

    config = read_json(Path(__file__).parents[1] / "examples/synthetic_mia.json")
    config.update(
        dataset={
            "adapter": "csv",
            "params": {
                "train": str(tmp_path / "train.csv"),
                "test": str(tmp_path / "test.csv"),
                "schema": SCHEMA.as_dict(),
            },
        },
        member_count=16,
        background_count=32,
        fold_counts={"fit": 1, "calibration": 1, "evaluation": 1},
        rare={"column": ROLES.roles["sex"], "equals": 0},
    )
    config["generator"] = {"adapter": "clinical_processing", "outputs": ["unchanged"], "params": p}
    request = [
        {
            "id": "density",
            "mechanism": "density",
            "parameters": {"setting": "mia_domias_continuous"},
        }
    ]
    config["attack"] = {
        "adapter": "clinical_mia",
        "outputs": ["density"],
        "params": params(request, "mia"),
    }
    config["baseline"] = "density"
    report = runner.run(config, tmp_path / "mia", registry=registry)
    assert report["result"]["method_count"] == 1
    assert (
        runner.run(config, tmp_path / "mia", registry=registry, anchor=report["plan_sha256"])[
            "result"
        ]
        == report["result"]
    )
    task = AttributeTask(ROLES.roles["time"], tuple(ROLES.roles[c] for c in QI))
    req = [
        {"id": "nearest", "mechanism": "baseline", "parameters": {"setting": "aia_official_1nn"}}
    ]
    values, _ = registry.get("attack", "clinical_aia").function(
        c, b, q.loc[:, task.known_columns], SCHEMA, task, params(req, "aia")
    )
    assert values["nearest"].shape == (len(q),)
    assert np.isfinite(values["nearest"]).all()


def test_missing_review_changed_role_mapping_and_hidden_aia_fields_stop():
    c, b, q = frame(24, 1), frame(32, 2), frame(6, 3)
    req = [{"id": "half", "mechanism": "baseline", "parameters": {"setting": "aia_constant_half"}}]
    p = params(req, "aia")
    task = AttributeTask(ROLES.roles["time"], tuple(ROLES.roles[c] for c in QI))
    with pytest.raises(ValueError):
        api.predict_aia_bank(c, b, q, SCHEMA, task, p)
    changed = params(req, "aia")
    changed["methods"][0]["parameters"]["setting"] = "aia_constant_ten"
    with pytest.raises(ValueError, match="no static audit"):
        api.predict_aia_bank(c, b, q.loc[:, task.known_columns], SCHEMA, task, changed)
    wrong = dict(ROLES.roles)
    wrong["age"] = wrong["SBP"]
    with pytest.raises(ValueError):
        api.ClinicalColumns(wrong)


def test_array_kernels_are_not_tied_to_clinical_schema():
    from shadow_zoo.methods.mia.density_ratio.gaussian import gaussian_log_density
    from shadow_zoo.methods.mia.local_influence.kde import local_influence

    rng = np.random.default_rng(80)
    for dimensions in (2, 7):
        b, c, q = [rng.normal(size=(n, dimensions)) for n in (30, 20, 6)]
        assert gaussian_log_density(q, b, 0.7).shape == (6,)
        assert local_influence(b, c, q, (1, 5), 0.7)[5].shape == (6,)


def test_domias_does_not_execute_unrequested_k10_and_reports_fallback():
    c, b, q = frame(9, 1), frame(32, 2), frame(6, 3)
    request = [{"id": "density", "mechanism": "density",
                "parameters": {"setting": "mia_domias_continuous"}}]
    values, metadata = api.predict_mia_bank(c, b, q, SCHEMA, params(request, "mia"))
    assert np.isfinite(values["density"]).all()
    assert metadata["methods"]["density"]["domias_covariance_fallback"] is False
    for column in SCHEMA.numeric:
        c[column] = 1.0
    _, metadata = api.predict_mia_bank(c, b, q, SCHEMA, params(request, "mia"))
    assert metadata["methods"]["density"]["domias_covariance_fallback"] is True


def test_gen_lra_k1_runs_below_covariance_dimension_and_k10_requirement():
    from shadow_zoo.input_contracts import InputContractError
    from shadow_zoo.methods.mia.density_ratio.covariance import density_attacks

    c, b, q = [ROLES.normalize(f) for f in (frame(2, 1), frame(32, 2), frame(6, 3))]
    outputs, metadata = density_attacks(c, b, q, methods=["mia_gen_lra_onehot_k1"])
    assert np.isfinite(outputs["mia_gen_lra_onehot_k1"]).all()
    assert metadata["domias_covariance_fallback"] is None
    with pytest.raises(InputContractError, match="neighbor count exceeds"):
        density_attacks(c, b, q, methods=["mia_gen_lra_onehot_k10"])


def test_backend_context_is_scoped_and_not_registered_globally():
    from shadow_zoo.methods.backends import MethodBackends, nearest_time, using_backends
    from shadow_zoo.methods.common.aia_contracts import VisibleAIAEpisode

    c, b, q = [ROLES.normalize(f) for f in (frame(24, 1), frame(32, 2), frame(6, 3))]
    b.insert(0, "record_id", [str(i) for i in range(len(b))])
    q = q.loc[:, QI]
    q.insert(0, "challenge_row_id", [str(i) for i in range(len(q))])
    episode = VisibleAIAEpisode(c, b, q)
    original = nearest_time(episode)
    with using_backends(MethodBackends(nearest_time=lambda _: np.full(len(q), 123))):
        np.testing.assert_array_equal(nearest_time(episode), np.full(len(q), 123))
    np.testing.assert_array_equal(nearest_time(episode), original)


def test_event_prior_fits_and_predicts_without_any_host():
    from shadow_zoo.contextual import ModelState, TrainingProvenance
    from shadow_zoo.methods.aia.event_survival.training import (
        EXPERT_ID,
        TRAIN_COLUMNS,
        EventPriorConfig,
        fit_event_prior,
    )

    raw = frame(40, 30)
    canonical = ROLES.normalize(raw)
    canonical.loc[canonical.onset.add(canonical.death) == 0, "time"] = 10.0
    fitted = fit_event_prior(
        [
            {
                "population_id": "fit-pop",
                "lineage_id": "fit-lineage",
                "frame": canonical.loc[:, TRAIN_COLUMNS],
            }
        ],
        config=EventPriorConfig(n_estimators=3, min_samples_leaf=1),
    )
    provenance = TrainingProvenance(
        {"training": "a" * 64},
        ("fit-pop",),
        ("fit-lineage",),
        "fit",
        "event_survival.training.fit_event_prior",
    )
    state = ModelState(EXPERT_ID, {"event_prior": fitted}, provenance, SCHEMA)
    task = AttributeTask(ROLES.roles["time"], tuple(ROLES.roles[c] for c in QI))
    query = raw.iloc[:3].loc[:, task.known_columns]
    episode = VisibleEpisode(SCHEMA, raw, frame(60, 40), query, ("a", "b", "c"), task)
    result = api.predict_profile(
        [{"id": "event", "mechanism": "baseline", "parameters": {"setting": EXPERT_ID}}],
        episode,
        ROLES,
        models={EXPERT_ID: state},
        static_audit=audit_for(
            [{"id": "event", "mechanism": "baseline", "parameters": {"setting": EXPERT_ID}}],
            "aia", attribute=task),
    )
    assert np.isfinite(result["event"]).all()
