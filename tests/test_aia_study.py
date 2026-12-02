"""Coding canaries for the explicit paired controller; not method approval tooling."""

import copy
import hashlib
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from shadow_zoo import aia_study as study
from shadow_zoo import artifacts as a
from shadow_zoo import release_study
from shadow_zoo.contracts import Adapter, DatasetBundle, Registry, TableSchema
from shadow_zoo.learning import GeneratorLifecycle, LearningRegistry
from shadow_zoo.method_audit import contract_hash

EVENTS = []
FAULT = {}


def source(params):
    seed, categorical = params["seed"], params.get("categorical", False)
    schema = TableSchema(
        ("x", "y"), ("x",) if categorical else ("x", "y"), ("y",) if categorical else ()
    )
    frames, ids = {}, {}
    for partition in ("train", "test"):
        values = [
            {
                "x": float(i + 10 * seed),
                "y": ("a" if i % 2 else "b") if categorical else float(i + 1),
            }
            for i in range(20)
        ]
        frames[partition] = pd.DataFrame(values)
        ids[partition] = [f"source-{seed}-{partition}-{i}" for i in range(20)]
    return DatasetBundle(schema, frames, ids, {"scope": "artificial canary"})


def fit(member, schema, seed, params):
    EVENTS.append(("fit", seed))
    assert tuple(member.columns) == schema.columns == ("x", "y")
    assert params == {}
    return {"records": member.to_dict("records"), "schema": schema.as_dict()}


def sample(model, count, seed):
    EVENTS.append(("sample", seed))
    if FAULT.get("sample_call") == sum(kind == "sample" for kind, _ in EVENTS):
        FAULT.pop("sample_call")
        raise RuntimeError("Injected transient sampling failure")
    records = model["records"]
    indices = np.random.default_rng(seed).integers(len(records), size=count)
    return pd.DataFrame([records[i] for i in indices], columns=model["schema"]["columns"])


def point(reference, background, query, schema, task, params):
    EVENTS.append(("predict", len(query)))
    assert tuple(query.columns) == task.known_columns == ("x",)
    assert task.target == "y" and task.target not in query
    assert tuple(reference.columns) == tuple(background.columns) == schema.columns == ("x", "y")
    assert params == {}
    values = reference[task.target]
    answer = (
        float(values.mean()) if task.target in schema.numeric else sorted(values.mode().tolist())[0]
    )
    return {"point": np.repeat(answer, len(query))}, {"query_target_visible": False}


def registries():
    registry, learning = Registry(), LearningRegistry()
    registry.register("dataset", Adapter("canary", "1", source))
    registry.register("attack", Adapter("canary", "1", point))
    learning.register_generator(GeneratorLifecycle("canary", "1", fit, sample))
    return registry, learning


def configuration(payload, categorical=False):
    context = payload[0]
    game = copy.deepcopy(context["game_signature"])
    game["metric"] = "error" if categorical else "MAE"
    worlds = [
        {
            "id": "w0",
            "population": "p0",
            "dataset": {"adapter": "canary", "params": {"seed": 0, "categorical": categorical}},
            "partition": "test",
            "generator": "g",
            "partition_seed": 1,
            "fit_seed": 2,
            "sample_seed": 3,
        },
        {
            "id": "w1",
            "population": "p0",
            "dataset": {"adapter": "canary", "params": {"seed": 0, "categorical": categorical}},
            "partition": "test",
            "generator": "g",
            "partition_seed": 1,
            "fit_seed": 2,
            "sample_seed": 4,
        },
        {
            "id": "w2",
            "population": "p1",
            "dataset": {"adapter": "canary", "params": {"seed": 1, "categorical": categorical}},
            "partition": "test",
            "generator": "g",
            "partition_seed": 7,
            "fit_seed": 8,
            "sample_seed": 9,
        },
    ]
    return {
        "schema_version": study.VERSION,
        "worlds": worlds,
        "generators": {"g": {"adapter": "canary", "params": {}}},
        "attack": {"adapter": "canary", "params": {}, "outputs": ["point"]},
        "attribute": copy.deepcopy(context["attribute"]),
        "game_signature": game,
        "sampling": copy.deepcopy(context["sampling"]),
        "member_count": 3,
        "background_count": 2,
        "release_count": 4,
        "pair_targets": 2,
        "statistics": {"confidence": 0.95, "minimum_clusters": 2},
        "audit": {"schema_version": "method-connection-audit-v1", "methods": {}, "reviews": {}},
    }


def unit_audit(config, registry, learning):
    """Test-only source binding; actual connections need separately recorded reviews."""
    contract = study.describe_connection(config, registry=registry, learning=learning)
    digest = contract_hash(contract)
    spec = Path(__file__).parents[1] / "docs/aia_pairing.md"
    config["audit"] = {
        "schema_version": "method-connection-audit-v1",
        "methods": {
            "aia-study-v2:" + digest: {"contract_sha256": digest, "reviews": ["coding-canary"]}
        },
        "reviews": {
            "coding-canary": {
                "verdict": "first_party_original",
                "static_comparison_completed": True,
                "implementation_symbols": [
                    "aia_pairing",
                    "aia_study",
                    "aia_evaluation",
                    "test_aia_study.source/fit/sample/point",
                ],
                "primary_references": [
                    {
                        "locator": "docs/aia_pairing.md",
                        "sha256": hashlib.sha256(spec.read_bytes()).hexdigest(),
                    }
                ],
                "comparisons": [
                    {
                        "reference_locator": "PairSpec row replacement",
                        "implementation_locator": "aia_pairing.validate_pair/aia_study",
                        "finding": "Private IDs, same S/B/K/seeds, global answer barrier.",
                    }
                ],
                "differences": [
                    "Artificial test-only resampling/mean canary; no real method claim."
                ],
                "runtime_sources": [
                    {"path": r["label"].removeprefix("shadow_zoo/"), "sha256": r["sha256"]}
                    for r in contract["source_contract"]
                    if r["label"].startswith("shadow_zoo/")
                ],
                "dynamic_required": False,
                "scope": "coding unit canary, no production approval",
            }
        },
    }
    return config


@pytest.mark.parametrize("categorical", [False, True])
def test_v2_prepare_predict_score_and_resume_have_coupled_private_inputs(
    aia_pair_payload, tmp_path, monkeypatch, categorical
):
    config = configuration(aia_pair_payload, categorical)
    registry, learning = registries()
    unit_audit(config, registry, learning)
    EVENTS.clear()
    root = tmp_path / "run"
    original = a.verified_json

    def guard(directory, ref):
        if ref["path"].endswith("/truth.json"):
            assert (root / "aia-predict-seal.json.anchor.json").exists()
        return original(directory, ref)

    monkeypatch.setattr(a, "verified_json", guard)
    first = study.run(config, root, until="predict", registry=registry, learning=learning)
    calls = list(EVENTS)
    assert sum(kind == "fit" for kind, _ in calls) == 6
    assert sum(kind == "sample" for kind, _ in calls) == 9
    assert sum(kind == "predict" for kind, _ in calls) == 24
    before = {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}
    final = study.run(
        config, root, anchor=first["plan_sha256"], registry=registry, learning=learning
    )
    assert EVENTS == calls
    report = final["result"]
    (condition,) = report["aggregate"]["conditions"]
    assert condition["declared_population_clusters"] == 2
    assert condition["independent_clusters"] is None and condition["interval"] is None
    assert report["OS_isolation"] is report["truth_argument_passed"] is False
    assert report["official_score"] is False
    metrics = original(root, report["metrics"])
    assert len(metrics) == 6
    assert all(row["hit_gain"] in (-1, 0, 1) for row in metrics)
    assert all(p.read_bytes() == data for p, data in before.items())
    assert (
        study.run(config, root, anchor=first["plan_sha256"], registry=registry, learning=learning)[
            "result"
        ]
        == report
    )
    assert EVENTS == calls


def test_v1_rejects_v2_and_old_output_root_is_untouched(aia_pair_payload, tmp_path):
    config = configuration(aia_pair_payload)
    with pytest.raises(ValueError, match="fields/version"):
        release_study.validate_config(config)
    root = tmp_path / "old"
    root.mkdir()
    (root / "plan.lock.json").write_text('{"config":{"schema_version":"v1"}}')
    original = {p.name: p.read_bytes() for p in root.iterdir()}
    registry, learning = registries()
    with pytest.raises(ValueError, match="new output root"):
        study.run(config, root, registry=registry, learning=learning)
    assert {p.name: p.read_bytes() for p in root.iterdir()} == original


def test_missing_or_changed_setting_audit_precedes_fit(aia_pair_payload, tmp_path):
    config = configuration(aia_pair_payload)
    registry, learning = registries()
    EVENTS.clear()
    with pytest.raises(ValueError, match="no static audit"):
        study.run(config, tmp_path / "missing", registry=registry, learning=learning)
    assert not EVENTS and not (tmp_path / "missing").exists()
    unit_audit(config, registry, learning)
    config["worlds"][0]["sample_seed"] += 1
    with pytest.raises(ValueError, match="no static audit"):
        study.run(config, tmp_path / "changed", registry=registry, learning=learning)
    assert not EVENTS


@pytest.mark.parametrize("kind", ["other_row", "background", "key"])
def test_pair_drift_records_failure_before_any_prediction(aia_pair_payload, tmp_path, kind):
    config = configuration(aia_pair_payload)
    registry, learning = registries()
    unit_audit(config, registry, learning)
    root = tmp_path / "run"
    prepared = study.run(config, root, until="prepare", registry=registry, learning=learning)
    item = prepared["result"]["records"][0]
    pair = a.verified_json(root, item["pair"])
    if kind == "other_row":
        pair["excluded"]["records"][2]["y"] = 999
    elif kind == "background":
        pair["excluded"]["background"][0]["y"] = 999
    else:
        pair["key"]["other_training_sha256"] = "0" * 64
    path = root / item["pair"]["path"]
    path.write_bytes(a.json_bytes(pair))
    EVENTS.clear()
    with pytest.raises(ValueError):
        study.run(config, root, registry=registry, learning=learning)
    assert not EVENTS and not (root / "aia-predict-seal.json").exists()
    failures = list((root / "failures").glob("*.json"))
    assert len(failures) == 1
    failure = a.read_json(failures[0])
    assert failure["stage"] == "prepare" and failure["planned_pairs"] == 6
    assert failure["prediction_sealed"] is False


def test_anchor_cannot_create_a_new_run(aia_pair_payload, tmp_path):
    config = configuration(aia_pair_payload)
    registry, learning = registries()
    with pytest.raises(ValueError, match="existing prepared"):
        study.run(config, tmp_path / "new", anchor="0" * 64, registry=registry, learning=learning)
    assert not (tmp_path / "new").exists()


def test_partial_prediction_failure_resumes_cached_fits_samples_and_answers(
    aia_pair_payload, tmp_path
):
    config = configuration(aia_pair_payload)
    registry, learning = registries()
    unit_audit(config, registry, learning)
    root = tmp_path / "run"
    EVENTS.clear()
    FAULT["sample_call"] = 3
    try:
        with pytest.raises(RuntimeError, match="transient sampling"):
            study.run(config, root, registry=registry, learning=learning)
        assert not (root / "aia-predict-seal.json").exists()
        (failure,) = [a.read_json(p) for p in (root / "failures").glob("*.json")]
        assert failure["stage"] == "predict"
        assert failure["completed_prediction_tasks"] == 1
        assert failure["failed_pair_id"].startswith("pair-")
        partial = {p: p.read_bytes() for p in (root / "tasks").rglob("*") if p.is_file()}
        result = study.run(config, root, registry=registry, learning=learning)
        assert result["stage"] == "score"
        assert sum(kind == "fit" for kind, _ in EVENTS) == 6
        assert sum(kind == "sample" for kind, _ in EVENTS) == 10  # 9 successful + 1 failed attempt.
        assert sum(kind == "predict" for kind, _ in EVENTS) == 24
        assert all(p.read_bytes() == data for p, data in partial.items())
    finally:
        FAULT.clear()
