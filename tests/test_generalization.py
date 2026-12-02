"""Learning permissions, held-out families, model reuse and clustered evidence."""

import copy
from pathlib import Path

import numpy as np
import pytest
from shadow_zoo import artifacts as store
from shadow_zoo import generalization as g
from shadow_zoo import runner
from shadow_zoo.learning import AttackLifecycle, default_learning_registry
from shadow_zoo.registry import default_registry


@pytest.fixture
def transfer_config():
    return store.read_json(Path(__file__).parents[1] / "examples/generalization_mia.json")


def test_learning_and_confirmation_truth_have_separate_permissions(
    transfer_config, tmp_path, monkeypatch
):
    original = store.verified_json
    root = tmp_path / "run"
    confirmation_indices = {
        i for i, w in enumerate(transfer_config["worlds"]) if w["role"] == "confirmation"
    }
    calibration_indices = {
        i for i, w in enumerate(transfer_config["worlds"]) if w["role"] == "calibration"
    }
    reads = []

    def guarded(directory, ref):
        name = ref["path"]
        if name.endswith("/truth.json"):
            index = int(name.split("/")[1])
            reads.append(index)
            if index in confirmation_indices:
                assert (root / "predict-seal.json.anchor.json").is_file()
                assert (root / "calibrate-seal.json.anchor.json").is_file()
                assert (root / "confirmation-opening.json.anchor.json").is_file()
            if index in calibration_indices:
                assert (root / "predict-seal.json.anchor.json").is_file()
        return original(directory, ref)

    monkeypatch.setattr(store, "verified_json", guarded)
    result = g.run(transfer_config, root)["result"]
    assert confirmation_indices <= set(reads)
    assert not result["calibration_truth_retuning"]
    assert result["calibration_support_sufficient"]
    assert len(result["metrics"]) == 12
    assert {s["independent_clusters"] for s in result["summaries"]} == {3}


def test_unknown_protocol_excludes_family_from_predictions_and_calibration(
    transfer_config, tmp_path
):
    config = transfer_config
    config["generators"]["heldout"] = {
        "adapter": "empirical_controls",
        "params": {"mechanism": "marginals", "rounding": {}},
    }
    for world in config["worlds"]:
        if world["role"] == "confirmation":
            world["family"] = "heldout"
            world["transfer_axis"] = "unseen_family"
    g.run(config, tmp_path)
    seal = runner._read_seal(tmp_path, "calibrate-seal.json")
    assert not seal["family_used_for_routing"]
    assert {t["scope"] for t in seal["thresholds"]} == {"global"}
    features = runner._read_seal(tmp_path, "features-seal.json")
    for record in features["records"]:
        visible = store.verified_json(tmp_path, record["features"])
        assert set(visible) == {"features", "descriptor"}
    g.validate_config(config, default_registry(), default_learning_registry())
    config["worlds"][0]["family"] = "heldout"
    with pytest.raises(ValueError, match="Held-out family"):
        g.validate_config(config, default_registry(), default_learning_registry())


def test_known_audit_uses_explicit_known_family_protocol(transfer_config, tmp_path):
    transfer_config["protocol"] = "family_known_audit"
    g.run(transfer_config, tmp_path)
    seal = runner._read_seal(tmp_path, "calibrate-seal.json")
    assert seal["family_used_for_routing"]
    assert {t["scope"] for t in seal["thresholds"]} == {"bootstrap"}


def test_completed_resume_reuses_models_without_reopening_truth(
    transfer_config, tmp_path, monkeypatch
):
    first = g.run(transfer_config, tmp_path)
    original = store.verified_json

    def forbid_truth(directory, ref):
        assert not ref["path"].endswith("/truth.json")
        return original(directory, ref)

    monkeypatch.setattr(store, "verified_json", forbid_truth)
    second = g.run(transfer_config, tmp_path, anchor=first["plan_sha256"])
    assert first["result"] == second["result"]


@pytest.mark.parametrize("stage", ["generator_fit", "sample", "attack_fit", "predict"])
def test_corrupt_model_or_prediction_rejected(transfer_config, tmp_path, stage):
    g.run(transfer_config, tmp_path, until=stage)
    seal = runner._read_seal(tmp_path, f"{stage}-seal.json")
    record = seal["records"][0]
    ref = record.get("prediction") or record.get("release") or record["model"]
    (tmp_path / ref["path"]).write_text("{}")
    with pytest.raises(ValueError, match="hash mismatch"):
        g.run(transfer_config, tmp_path)


def test_changed_dependency_and_adapter_version_reject_resume(
    transfer_config, tmp_path, monkeypatch
):
    g.run(transfer_config, tmp_path, until="attack_fit")
    learning = default_learning_registry()
    adapter = learning.attacks["score_logistic"]
    learning.attacks["score_logistic"] = AttackLifecycle(
        adapter.name, "changed-version", adapter.fit, adapter.predict
    )
    with pytest.raises(ValueError, match="changed"):
        g.run(transfer_config, tmp_path, learning=learning)
    monkeypatch.setattr(runner, "environment", lambda: {"changed": True})
    with pytest.raises(ValueError, match="changed"):
        g.run(transfer_config, tmp_path)


def test_same_population_cannot_be_counted_twice(transfer_config):
    config = transfer_config
    config["worlds"][1]["dataset"] = copy.deepcopy(config["worlds"][0]["dataset"])
    with pytest.raises(ValueError, match="independent populations"):
        g.validate_config(config, default_registry(), default_learning_registry())


def test_same_records_cannot_cross_training_confirmation_roles(transfer_config, tmp_path):
    # Independent labels cannot turn a reused source into confirmation evidence.
    config = transfer_config
    config["worlds"][3]["dataset"] = copy.deepcopy(config["worlds"][0]["dataset"])
    config["worlds"][3]["population"] = config["worlds"][0]["population"]
    config["worlds"][3]["seed"] = config["worlds"][0]["seed"]
    with pytest.raises(ValueError, match="crosses"):
        g.run(config, tmp_path)


def test_confirmation_permission_is_rejected(transfer_config):
    transfer_config["training_permission"]["confirmation"] = ["membership"]
    with pytest.raises(ValueError, match="permission"):
        g.validate_config(transfer_config, default_registry(), default_learning_registry())


def test_repeated_releases_are_averaged_inside_population(transfer_config):
    rows = [
        {
            "transfer_axis": "new_draw",
            "family": "bootstrap",
            "population": p,
            "arm": a,
            "auc": 0.5 + (0.1 if a != "direct" else 0),
            "tpr": 0.2,
            "fpr": 0.1,
        }
        for p in ["p0", "p1", "p2"]
        for _ in range(4)
        for a in g.ARMS
    ]
    summary = g.paired_summary(rows, transfer_config)
    assert {s["independent_clusters"] for s in summary} == {3}
    assert {s["release_count"] for s in summary} == {12}
    assert summary[1]["contrasts"]["auc"]["paired_minus_direct"] == pytest.approx(0.1)
    assert all("interval_semantics" not in contrast
               for row in summary for contrast in row["contrasts"].values())


def test_ties_and_empty_rare_support_remain_explicit():
    from shadow_zoo.tabular import calibrate_threshold, membership_metrics

    values = np.array([1.0, 1.0, 1.0, 1.0])
    threshold = calibrate_threshold(values, 0.1)
    metrics = membership_metrics(values, np.array([0, 0, 1, 1]), threshold, np.zeros(4, dtype=bool))
    assert metrics["fpr"] == metrics["tpr"] == 0
    assert g.rate_interval(0, 0, 0.95) is None


@pytest.mark.parametrize("boundary", ["artifact.json", "receipt.json", "confirmation-opening.json"])
def test_atomic_leaf_interruptions_resume_without_changed_artifacts(
    transfer_config, tmp_path, monkeypatch, boundary
):
    original = runner._save
    interrupted = False

    def save(root, name, value):
        nonlocal interrupted
        ref = original(root, name, value)
        if not interrupted and name.endswith(boundary):
            interrupted = True
            raise RuntimeError("atomic leaf interruption")
        return ref

    monkeypatch.setattr(runner, "_save", save)
    with pytest.raises(RuntimeError, match="atomic leaf"):
        g.run(transfer_config, tmp_path)
    before = {p: p.read_bytes() for p in tmp_path.rglob("*.json")}
    monkeypatch.setattr(runner, "_save", original)
    g.run(transfer_config, tmp_path)
    assert all(p.read_bytes() == content for p, content in before.items())


def test_evaluator_family_identity_does_not_change_unknown_predictions(transfer_config, tmp_path):
    g.run(transfer_config, tmp_path, until="predict")
    plan = runner._read_seal(tmp_path, "plan.lock.json")
    features = runner._read_seal(tmp_path, "features-seal.json")
    models = runner._read_seal(tmp_path, "attack_fit-seal.json")
    before = runner._read_seal(tmp_path, "predict-seal.json")
    for w in plan["worlds"]:
        w["family"] = "evaluator_private_family_changed"
        w["population"] = "evaluator_private_population_changed"
    after = g.predict(tmp_path, plan, features, models, default_learning_registry())
    assert before == after
    calibration = g.calibrate(tmp_path, plan, after)
    assert {t["scope"] for t in calibration["thresholds"]} == {"global"}


def test_rebinding_callable_in_same_source_requires_new_plan(transfer_config, tmp_path):
    from shadow_zoo.learning import fit_selector

    g.run(transfer_config, tmp_path, until="prepare")
    learning = default_learning_registry()
    a = learning.attacks["score_logistic"]
    learning.attacks["score_logistic"] = AttackLifecycle(a.name, a.version, fit_selector, a.predict)
    with pytest.raises(ValueError, match="changed"):
        g.run(transfer_config, tmp_path, learning=learning)
