"""Exact finite policy and explicit fake-runner custody fixtures.

The fake runner is an original-plan stage observer, not a replacement generator,
attack, accepted MethodAudits provider or real-data performance experiment.
"""

from __future__ import annotations

import copy
from pathlib import Path

import numpy as np
import pytest

from shadow_zoo import artifacts as store
from shadow_zoo import bayesian_search as legacy
from shadow_zoo import comparative_search as search
from shadow_zoo import search_execution as engine
from shadow_zoo.methods.search import Policy

IDS = ["p0", "p1", "p2", "p3", "p4"]
OPT = {"transforms": ["linear"], "length_scale": [0.4], "signal_variance": 1.0,
       "noise_floor": 0.001, "improvement_margin": 0.01}
DEV = [0.2, 0.9, 0.5, 0.7, 0.8]
CONFIRM = [0.4, 0.6, 0.3, 0.1, 0.2]


def fixture_config():
    base = {
        "schema_version": "shadow-zoo-mia-v1", "task": "release_mia_row",
        "dataset": {"adapter": "synthetic", "params": {
            "seed": 11, "train_rows": 20, "test_rows": 20,
            "schema": {"columns": ["x"], "numeric": ["x"], "categorical": []}}},
        "generator": {"adapter": "configured_processing", "outputs": ["release"],
                      "params": {"methods": [{"id": "release",
                          "method": "tabular.generator.numeric_rounding",
                          "parameters": {"rounding": {"x": 1}, "multipliers": {}}}]}},
        "attack": {"adapter": "configured_mia", "outputs": ["score"], "params": {
            "methods": [{"id": "score", "method": "tabular.mia.gaussian_logratio",
                         "parameters": {"columns": ["x"], "bandwidth": 0.75}}]}},
        "member_count": 2, "background_count": 2,
        "fold_counts": {"calibration": 1, "evaluation": 1},
        "baseline": "release", "rare": None, "target_fpr": 0.1,
    }
    matrix = {"schema_version": "shadow-zoo-matrix-v1", "base": base,
              "parameters": [{"path": ["generator", "params", "methods", 0,
                                       "parameters", "rounding", "x"],
                              "values": [1, 2, 3, 4, 5]}],
              "partition_seeds": [31], "processing_seeds": [81]}
    confirmation = copy.deepcopy(matrix)
    confirmation["base"]["dataset"]["params"]["seed"] = 22
    return {
        "schema_version": search.VERSION, "development": matrix, "confirmation": confirmation,
        "optimizer": copy.deepcopy(OPT),
        "objective": {"family": "release", "method": "score", "metric": "mean_auc",
                      "direction": "maximize"},
        "comparison": {"candidate_ids": IDS.copy(), "initial_ids": ["p0", "p4"],
                       "budgets": [2, 5], "seed_block_id": "literal-block-81",
                       "budget_mode": "unique_setting", "ties": "declaration_order",
                       "policies": [
                           {"id": "bo", "kind": "bo", "rng": None},
                           {"id": "random", "kind": "random_without_replacement",
                            "rng": {"bit_generator": "PCG64", "seed": 17}},
                           {"id": "declared", "kind": "declared", "rng": None},
                           {"id": "maximin", "kind": "maximin", "rng": None},
                           {"id": "reference", "kind": "full_enumeration", "rng": None}]},
        "protocol": {"question_id": "E01-W02-literal-five", "hypothesis": "finite policy path",
                     "practical_delta": 0.02, "delta_unit": "AUROC_difference",
                     "controls": ["declared", "random"],
                     "primary_contrast": {"left": "bo", "right": "random", "q": 5},
                     "negative_interpretation": "Retain below-delta/negative outcomes; "
                                                "failure is not a zero score",
                     "acknowledgement": "Explicit test-only stage-oracle acknowledgement"},
    }


def measurement_history(order=("p0", "p4"), means=(0.2, 0.8)):
    return [{"setting_id": sid, "seed_block_id": "block", "scores": [value], "mean": value,
             "receipt": {"path": f"literal/{sid}.json", "sha256": "0" * 64, "bytes": 0}}
            for sid, value in zip(order, means, strict=True)]


def policy(kind, *, initial=None, ids=None, direction="maximize"):
    return Policy(IDS.copy() if ids is None else ids, np.linspace(0, 1, 5)[:, None],
                  ["p0", "p4"] if initial is None else initial,
                  {"id": "test", "kind": kind, "rng": {
                      "bit_generator": "PCG64", "seed": 17
                  } if kind == "random_without_replacement" else None},
                  OPT, direction, "block")


class FakeRunner:
    """Literal stage observer. Its reviewed_values are not production approvals."""

    def __init__(self, root: Path):
        self.root, self.calls = root, []
        self.reviewed_values = {1, 2, 3, 4, 5}
        self.confirmation_scores = CONFIRM.copy()
        self.bad_query_value = self.interrupt_confirmation_value = self.nonfinite_value = None

    def run(self, config, directory, *, until="score"):
        directory = Path(directory)
        role = directory.parent.name
        value = config["generator"]["params"]["methods"][0]["parameters"]["rounding"]["x"]
        self.calls.append((role, value, until))
        seed = config["dataset"]["params"]["seed"]
        if until == "prepare":
            if value not in self.reviewed_values:
                raise ValueError("Literal fixture has no reviewed tuple")
            leaves = []
            for name in ["member", "background", "query"]:
                content = ({"member": [{"x": 1}, {"x": 2}],
                            "background": [{"x": 5}, {"x": 6}],
                            "query": [{"x": 1}, {"x": 2}, {"x": 3}, {"x": 4}]}[name])
                if value == self.bad_query_value and name == "query":
                    content = [{"x": 99}, {"x": 2}, {"x": 3}, {"x": 4}]
                path = directory / f"{name}.json"
                store.publish_json(path, content)
                leaves.append(store.reference(path, directory))
            plan = {"schema": config["dataset"]["params"]["schema"],
                    "config_sha256": store.fingerprint(config),
                    "episodes": [{"id": "evaluation-0", "split": "evaluation",
                                  "seed": config["processing_seed"],
                                  "source_ids": [f"source-{seed}-{i}" for i in range(6)],
                                  "query_ids": [f"source-{seed}-{i}" for i in range(4)],
                                  "leaves": leaves}]}
            store.publish_json(directory / "plan.lock.json", plan)
            return {"result": plan}
        assert (directory / "plan.lock.json").exists(), "compute before prepare"
        if role == "confirmation":
            assert (self.root / "all-selections.json.anchor.json").exists()
            if until == "score":
                assert (self.root / "all-confirmation-predictions.json.anchor.json").exists()
        if until == "predict":
            if role == "confirmation" and value == self.interrupt_confirmation_value:
                raise RuntimeError("Explicit simulated interruption, not a method performance loss")
            store.publish_json(directory / "predict-seal.json", {
                "plan": store.reference(directory / "plan.lock.json", directory),
                "literal_predicted_value": value,
            })
            store.publish_json(directory / "task-receipt.json", {"value": value})
            return {"result": {"predicted": True}}
        assert until == "score" and (directory / "predict-seal.json").exists()
        score = (DEV if role == "development" else self.confirmation_scores)[int(value) - 1]
        score += (config["processing_seed"] - 81) / 100
        if role == "development" and value == self.nonfinite_value:
            return {"result": {"summaries": [{"family": "release", "method": "score",
                                                "mean_auc": float("nan")}]}}
        result = {"summaries": [{"family": "release", "method": "score", "mean_auc": score}]}
        store.publish_json(directory / "report.json", result)
        return {"result": result}


def install_fake(monkeypatch, root):
    fake = FakeRunner(root)
    monkeypatch.setattr(engine.runner, "run", fake.run)
    return fake


def ids_of(history):
    return [r["setting_id"] for r in history]


@pytest.mark.parametrize("kind,expected", [
    ("declared", ["p0", "p4", "p1", "p2", "p3"]),
    ("full_enumeration", ["p0", "p4", "p1", "p2", "p3"]),
    ("maximin", ["p0", "p4", "p2", "p1", "p3"]),
])
def test_literal_policy_paths_and_ties(kind, expected):
    p, history = policy(kind), []
    for _ in IDS:
        proposal = p.ask(history)
        history = p.tell(history, proposal, [0.5], {
            "path": "literal/block.json", "sha256": "0" * 64, "bytes": 0})
    assert ids_of(history) == expected
    with pytest.raises(ValueError, match="No undisclosed"):
        p.ask(history)


def test_bo_reuses_real_fixed_kernel_against_independent_two_by_two_oracle():
    result = policy("bo").ask(measurement_history())
    assert result["setting_id"] == "p2"
    np.testing.assert_allclose([r["expected_improvement"] for r in result["posterior"]],
                               [0.08202019296, 0.20424469660, 0.20150986708],
                               rtol=0, atol=7e-11)


def test_new_bo_posterior_canonicalizes_stable_ids_without_changing_v1():
    forward = policy("bo").ask(measurement_history())
    reverse = policy("bo", initial=["p4", "p0"]).ask(
        measurement_history(("p4", "p0"), (0.8, 0.2)))
    assert forward["posterior"] == reverse["posterior"]
    assert forward["setting_id"] == reverse["setting_id"]


def test_random_has_one_explicit_permutation_state_and_no_global_rng_effect():
    np.random.seed(1901)
    before = copy.deepcopy(np.random.get_state())
    p, other = policy("random_without_replacement"), policy("random_without_replacement")
    assert p.state() == other.state()
    history = measurement_history()
    for _ in range(3):
        a, b = p.ask(history), other.ask(history)
        assert a == b
        history = p.tell(history, a, [0.5], {
            "path": "literal/block.json", "sha256": "0" * 64, "bytes": 0})
    assert len(set(ids_of(history))) == 5
    assert ids_of(history)[2:] == p.state()["remaining_order"]
    after = np.random.get_state()
    assert before[0] == after[0] and before[2:] == after[2:]
    np.testing.assert_array_equal(before[1], after[1])
    state = p.state()
    state["remaining_order"].reverse()
    assert p.state() == other.state()


@pytest.mark.parametrize("change", ["unknown", "duplicate", "wrong_block", "wrong_mean"])
def test_policy_rejects_invalid_disclosed_history(change):
    history = measurement_history()
    if change == "unknown":
        history[0]["setting_id"] = "not-declared"
    elif change == "duplicate":
        history[1]["setting_id"] = history[0]["setting_id"]
    elif change == "wrong_block":
        history[0]["seed_block_id"] = "other"
    else:
        history[0]["mean"] = 0.99
    with pytest.raises(ValueError):
        policy("declared").ask(history)


def test_initial_only_stop_is_new_api_and_v1_still_requires_adaptation(tmp_path, monkeypatch):
    config = fixture_config()
    config["comparison"]["budgets"] = [2]
    config["protocol"]["primary_contrast"]["q"] = 2
    fake = install_fake(monkeypatch, tmp_path)
    monkeypatch.setattr(legacy, "propose", lambda *a: pytest.fail("Initial-only stop called GP"))
    result = search.run(config, tmp_path, until="selection")
    assert all(len(h) == 2 for h in result["histories"].values())
    assert not result["full_reference_complete"]
    assert not any(role == "confirmation" and stage != "prepare" for role, _, stage in fake.calls)
    old = {k: copy.deepcopy(config[k]) for k in ["development", "confirmation", "objective"]}
    old.update(schema_version="shadow-zoo-bayesian-search-v1", optimizer={
        **config["optimizer"], "initial_indices": [0, 4], "trial_count": 2})
    with pytest.raises(ValueError, match="GP proposals"):
        legacy.validate_config(old)


def test_all_policies_share_complete_set_and_full_reference_is_same_trace(tmp_path, monkeypatch):
    install_fake(monkeypatch, tmp_path)
    result = search.run(fixture_config(), tmp_path, until="selection")
    assert result["full_reference_complete"]
    assert all(set(ids_of(h)) == set(IDS) for h in result["histories"].values())
    assert ids_of(result["histories"]["declared"]) == ["p0", "p4", "p1", "p2", "p3"]
    assert ids_of(result["histories"]["maximin"]) == ["p0", "p4", "p2", "p1", "p3"]
    assert result["full_enumeration_references"] == {"reference": "declared"}
    assert "reference" not in result["histories"]
    assert [r["setting_id"] for r in result["candidate_catalog"]] == IDS


def test_partial_resume_replays_same_state_receipts_and_frozen_early_selection(
    tmp_path, monkeypatch
):
    install_fake(monkeypatch, tmp_path)
    config = fixture_config()
    partial = search.run(config, tmp_path, until="search", trial_limit=2)
    assert not partial["full_reference_complete"]
    prior = {p: p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()}
    result = search.run(config, tmp_path, anchor=partial["search_sha256"])
    assert all(p.read_bytes() == data for p, data in prior.items())
    early = store.read_json(tmp_path / "selections/declared/q-0002.json")
    later = store.read_json(tmp_path / "selections/declared/q-0005.json")
    assert early["selected_setting_id"] == "p4" and later["selected_setting_id"] == "p1"
    assert search.run(config, tmp_path) == result


def test_policies_receive_only_their_already_disclosed_vectors(tmp_path, monkeypatch):
    install_fake(monkeypatch, tmp_path)
    actual = Policy.ask
    sizes = []
    def recorded(self, history):
        assert all(set(r) == {"setting_id", "seed_block_id", "scores", "mean", "receipt"}
                   for r in history)
        assert len({r["setting_id"] for r in history}) == len(history)
        sizes.append(len(history))
        return actual(self, history)
    monkeypatch.setattr(Policy, "ask", recorded)
    search.run(fixture_config(), tmp_path, until="search")
    assert sizes == [0, 1, 2, 3, 4] * 4


def test_duplicate_proposal_rejected_before_repeated_computation(tmp_path, monkeypatch):
    fake = install_fake(monkeypatch, tmp_path)
    actual = Policy.ask
    def repeated(self, history):
        proposal = actual(self, history)
        if len(history) == 2:
            proposal["setting_id"] = history[0]["setting_id"]
        return proposal
    monkeypatch.setattr(Policy, "ask", repeated)
    with pytest.raises(ValueError, match="Duplicate"):
        search.run(fixture_config(), tmp_path)
    assert {v for role, v, stage in fake.calls if role == "development" and stage == "predict"} == {
        1, 5}


@pytest.mark.parametrize("fault", ["unreviewed", "role_overlap", "query_drift"])
def test_prepare_rejects_every_bad_candidate_before_any_compute(tmp_path, monkeypatch, fault):
    fake = install_fake(monkeypatch, tmp_path)
    config = fixture_config()
    if fault == "unreviewed":
        for role in ("development", "confirmation"):
            config[role]["parameters"][0]["values"][-1] = 9
    elif fault == "role_overlap":
        config["confirmation"] = copy.deepcopy(config["development"])
    else:
        fake.bad_query_value = 3
    with pytest.raises(ValueError):
        search.run(config, tmp_path)
    assert all(stage == "prepare" for _, _, stage in fake.calls)


def test_both_global_barriers_precede_confirmation_generation_and_truth(tmp_path, monkeypatch):
    fake = install_fake(monkeypatch, tmp_path)
    config = fixture_config()
    search.run(config, tmp_path, until="search", trial_limit=2)
    _, confirmation, _ = search.validate_config(config)
    with pytest.raises(ValueError, match="barrier/receipt missing"):
        engine._predict_confirmation(tmp_path, config, confirmation)
    search.run(config, tmp_path, until="selection")
    with pytest.raises(ValueError, match="barrier/receipt missing"):
        engine._score_confirmation(tmp_path, config, confirmation)
    assert not any(r == "confirmation" and s != "prepare" for r, _, s in fake.calls)
    search.run(config, tmp_path, until="predict")
    assert not any(r == "confirmation" and s == "score" for r, _, s in fake.calls)
    result = search.run(config, tmp_path)
    assert result["stage"] == "confirm"
    assert result["confirmation_does_not_modify_selection"]


def test_partial_confirmation_interruption_preserves_receipts_and_never_scores_early(
    tmp_path, monkeypatch
):
    fake = install_fake(monkeypatch, tmp_path)
    fake.interrupt_confirmation_value = 2
    config = fixture_config()
    with pytest.raises(RuntimeError, match="simulated interruption"):
        search.run(config, tmp_path)
    assert not (tmp_path / "all-confirmation-predictions.json").exists()
    assert not any(r == "confirmation" and s == "score" for r, _, s in fake.calls)
    saved = {p: p.read_bytes() for p in tmp_path.glob("confirmation/*/predict-seal.json")}
    fake.interrupt_confirmation_value = None
    result = search.run(config, tmp_path)
    assert result["stage"] == "confirm"
    assert all(p.read_bytes() == data for p, data in saved.items())


def test_seed_vector_is_one_disclosure_and_shared_computation_is_not_free_information(
    tmp_path, monkeypatch
):
    install_fake(monkeypatch, tmp_path)
    config = fixture_config()
    for role in ("development", "confirmation"):
        config[role]["processing_seeds"] = [81, 82]
    result = search.run(config, tmp_path, until="selection")
    assert result["disclosure_counts"] == {k: 5 for k in result["histories"]}
    assert all(len(r["scores"]) == 2 for h in result["histories"].values() for r in h)
    block_names = {p.name for p in tmp_path.glob("blocks/development/*.json")
                   if not p.name.endswith(".anchor.json")}
    assert block_names == {sid + ".json" for sid in IDS}
    observations = [store.read_json(p) for p in tmp_path.glob("trials/*/*-observation.json")]
    assert sum(o["disclosure_cost"] for o in observations) == 20
    assert sum(not o["reused_computation"] for o in observations) == 5


def test_confirmation_negative_result_is_retained_without_reselection(tmp_path, monkeypatch):
    fake = install_fake(monkeypatch, tmp_path)
    fake.confirmation_scores = [0.9, 0.1, 0.2, 0.3, 0.4]
    result = search.run(fixture_config(), tmp_path)
    final = next(c for c in result["contrasts"] if c["policy_id"] == "declared" and c["q"] == 5)
    assert final["selected_setting_id"] == "p1"
    assert final["raw_mean_difference"] == pytest.approx(-0.8)
    assert final["selected_scores"] == [0.1] and final["baseline_scores"] == [0.9]


def test_nonfinite_attempt_is_not_a_zero_score_and_same_run_fails_closed(tmp_path, monkeypatch):
    fake = install_fake(monkeypatch, tmp_path)
    fake.nonfinite_value = 1
    with pytest.raises(ValueError, match="no score substitution"):
        search.run(fixture_config(), tmp_path)
    assert not list(tmp_path.glob("trials/*/*-observation.json"))
    assert list(tmp_path.glob("trials/*/*-failure.json"))
    with pytest.raises(ValueError, match="failed attempt"):
        search.run(fixture_config(), tmp_path)


@pytest.mark.parametrize("leaf", ["search.lock.json", "prepared.json", "policies/bo.json",
    "trials/bo/0000-proposal.json", "trials/bo/0000-observation.json",
    "blocks/development/p0.json", "selections/bo/q-0002.json", "all-selections.json",
    "all-confirmation-predictions.json", "report.json"])
def test_changed_immutable_artifact_stops_without_overwriting(tmp_path, monkeypatch, leaf):
    install_fake(monkeypatch, tmp_path)
    config = fixture_config()
    search.run(config, tmp_path)
    path = tmp_path / leaf
    path.write_text("{}")
    with pytest.raises((ValueError, KeyError)):
        search.run(config, tmp_path)
    assert path.read_text() == "{}"


def test_changed_anchor_config_or_declared_source_stops_before_compute(tmp_path, monkeypatch):
    fake = install_fake(monkeypatch, tmp_path)
    config = fixture_config()
    prepared = search.run(config, tmp_path, until="prepare")
    with pytest.raises(ValueError, match="anchor differs"):
        search.run(config, tmp_path, anchor="0" * 64)
    changed = copy.deepcopy(config)
    changed["optimizer"]["noise_floor"] = 0.002
    with pytest.raises(ValueError, match="Immutable artifact differs"):
        search.run(changed, tmp_path, anchor=prepared["search_sha256"])
    original = engine._live_binding
    def source_changed(c):
        value = original(c)
        value["sources"] = [{"path": "explicit-fixture-helper.py", "sha256": "f" * 64,
                             "bytes": 19}]
        return value
    monkeypatch.setattr(engine, "_live_binding", source_changed)
    with pytest.raises(ValueError, match="Immutable artifact differs"):
        search.run(config, tmp_path)
    assert all(stage == "prepare" for _, _, stage in fake.calls)


@pytest.mark.parametrize("fault", ["policy", "rng_bool", "duplicate_id", "duplicate_q",
    "small_q", "unsafe_id", "noise_zero", "negative_margin", "bad_objective", "role_drift",
    "log_zero", "duplicate_numeric", "primary_q", "unacknowledged"])
def test_invalid_new_schema_fails_before_filesystem_or_compute(tmp_path, monkeypatch, fault):
    config = fixture_config()
    if fault == "policy":
        config["comparison"]["policies"][0]["kind"] = "not-a-policy"
    elif fault == "rng_bool":
        config["comparison"]["policies"][1]["rng"]["seed"] = True
    elif fault == "duplicate_id":
        config["comparison"]["candidate_ids"][1] = "p0"
    elif fault == "duplicate_q":
        config["comparison"]["budgets"] = [2, 2]
    elif fault == "small_q":
        config["comparison"]["budgets"] = [1]
    elif fault == "unsafe_id":
        config["comparison"]["candidate_ids"][0] = "../p0"
    elif fault == "noise_zero":
        config["optimizer"]["noise_floor"] = 0
    elif fault == "negative_margin":
        config["optimizer"]["improvement_margin"] = -1
    elif fault == "bad_objective":
        config["objective"]["metric"] = "unknown"
    elif fault == "role_drift":
        config["confirmation"]["base"]["member_count"] = 3
    elif fault == "log_zero":
        config["optimizer"]["transforms"] = ["log"]
        for role in ("development", "confirmation"):
            config[role]["parameters"][0]["values"][0] = 0
    elif fault == "duplicate_numeric":
        for role in ("development", "confirmation"):
            config[role]["parameters"][0]["values"][1] = 1.0
    elif fault == "primary_q":
        config["protocol"]["primary_contrast"]["q"] = 4
    else:
        config["protocol"]["acknowledgement"] = ""
    monkeypatch.setattr(engine.runner, "run",
                        lambda *a, **k: pytest.fail("Invalid schema computed"))
    with pytest.raises(ValueError):
        search.run(config, tmp_path / "not-created")
    assert not (tmp_path / "not-created").exists()


@pytest.mark.parametrize("coordinates", [
    [[0.0], [0.25], [0.5], [0.75], [1e308]],
    [[-0.1], [0.25], [0.5], [0.75], [1.0]],
])
def test_standalone_policy_rejects_outside_its_normalized_coordinate_domain(coordinates):
    with pytest.raises(ValueError, match="normalized coordinates"):
        Policy(IDS, np.array(coordinates), ["p0", "p4"],
               {"id": "test", "kind": "maximin", "rng": None}, OPT, "maximize", "block")


@pytest.mark.parametrize("fault", [
    "length", "seedkeys", "seed_bool", "seed_float", "report", "score"
])
def test_cached_full_seed_vector_is_bound_to_all_actual_cell_reports(tmp_path, monkeypatch, fault):
    install_fake(monkeypatch, tmp_path)
    config = fixture_config()
    for role in ("development", "confirmation"):
        config[role]["processing_seeds"] = [81, 82]
    search.run(config, tmp_path, until="prepare")
    development, _, _ = search.validate_config(config)
    value, _, _ = engine._measure(tmp_path, "development", "p0", development[0],
                                  config["objective"])
    if fault == "length":
        value["scores"] = value["scores"][:1]
    elif fault == "seedkeys":
        value["seed_keys"].reverse()
    elif fault == "seed_bool":
        value["seed_keys"][0][0] = True
    elif fault == "seed_float":
        value["seed_keys"][0][0] = 31.0
    elif fault == "report":
        value["reports"][1] = value["reports"][0]
    else:
        value["scores"][0] = 0.99
    path = tmp_path / "blocks/development/p0.json"
    path.write_bytes(store.json_bytes(value))
    Path(str(path) + ".anchor.json").write_bytes(store.json_bytes(store.reference(path, tmp_path)))
    with pytest.raises(ValueError, match="seed block|Seed block"):
        engine._measure(tmp_path, "development", "p0", development[0], config["objective"])


def test_actual_runner_rejects_missing_static_review_before_method_stage(tmp_path, monkeypatch):
    # This uses the real configured preparation boundary. Dataset fixture loading
    # is allowed; no generator/attack numerical stage may be reached.
    monkeypatch.setattr(engine.runner, "_stage",
                        lambda *a, **k: pytest.fail("Unreviewed method reached numerical stage"))
    config = fixture_config()
    for role in ("development", "confirmation"):
        config[role]["base"]["baseline"] = "score"
        config[role]["base"]["fold_counts"] = {"fit": 1, "calibration": 1, "evaluation": 1}
    with pytest.raises(ValueError, match="missing static review"):
        search.run(config, tmp_path, until="prepare")
    assert not list(tmp_path.rglob("predict-seal.json"))
    assert not list(tmp_path.rglob("report.json"))
    assert not list(tmp_path.rglob("plan.lock.json"))
