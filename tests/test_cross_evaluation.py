"""Global confirmation barriers, paired conditions, fixed arms and campaign custody."""

import copy

import pytest

from shadow_zoo import artifacts as store
from shadow_zoo import cross_evaluation as cross
from shadow_zoo.contracts import TableSchema

from .test_bayesian_search import search_fixture
from .test_configured_methods import fixture_audit, request


def campaign_fixture():
    config = search_fixture()
    schema = TableSchema.from_dict(config["development"]["base"]["dataset"]["params"]["schema"])
    local = [request("tabular.mia.local_influence", {
        "columns": list(schema.columns), "neighbors": k, "bandwidth": "normal_reference"
    }, "lra") for k in (1, 2, 3)]
    for role in ("development", "confirmation"):
        matrix = config[role]
        matrix["parameters"] = [{
            "path": ["attack", "params", "methods", 0, "parameters", "neighbors"],
            "values": [1, 2, 3],
        }]
        matrix["base"]["attack"]["params"] = {
            "methods": [local[0]], "static_audit": fixture_audit(local, schema, "mia")}
    config["optimizer"]["initial_indices"] = [0, 2]
    fixed = copy.deepcopy(config)
    fixed.pop("optimizer")
    fixed["schema_version"] = "shadow-zoo-fixed-evaluation-v1"
    distance = request("tabular.mia.distance", {"columns": list(schema.columns)}, "distance")
    for role in ("development", "confirmation"):
        fixed[role]["parameters"] = []
        base = fixed[role]["base"]
        base["attack"] = {"adapter": "configured_mia", "outputs": ["distance"],
                          "params": {"methods": [distance],
                                     "static_audit": fixture_audit([distance], schema, "mia")}}
        base["baseline"] = "distance"
    fixed["objective"]["method"] = "distance"
    return {
        "schema_version": "shadow-zoo-cross-evaluation-v1",
        "tasks": [
            {"id": "local", "dataset": "fixture", "release": "tabular.generator.numeric_rounding",
             "method": "tabular.mia.local_influence", "mode": "bayesian", "config": config},
            {"id": "distance", "dataset": "fixture",
             "release": "tabular.generator.numeric_rounding",
             "method": "tabular.mia.distance", "mode": "fixed", "config": fixed},
        ],
        "deferred": [{"id": "aia", "reason": "requires attribute objective connection",
                      "next_execution_condition": "declare target/known columns and objective"}],
        "execution": {"backend": "serial", "max_workers": 1,
                      "memory_reserve_gib": 8, "rss_safety_factor": 1.5},
    }


def test_all_selections_and_predictions_precede_confirmation_truth(tmp_path, monkeypatch):
    config = campaign_fixture()
    original = store.verified_json

    def guard(root, record):
        if "confirmation" in root.parts and record["path"].endswith("truth.json"):
            assert (tmp_path / "selections.json.anchor.json").is_file()
            assert (tmp_path / "confirmation-predictions.json.anchor.json").is_file()
        return original(root, record)

    monkeypatch.setattr(store, "verified_json", guard)
    first = cross.run(config, tmp_path, until="search")
    assert (tmp_path / "selections.json").is_file()
    assert not list(tmp_path.glob("tasks/*/confirmation/**/evaluation-metrics.json"))
    result = cross.run(config, tmp_path, anchor=first["campaign_sha256"])
    assert len(result["rows"]) == 2 and len(result["macro"]) == 2
    distance = next(r for r in result["rows"] if r["mode"] == "fixed")
    assert distance["auc_delta"] == 0
    assert result["deferred"] == config["deferred"]
    report = (tmp_path / "report.json").read_bytes()
    assert cross.run(config, tmp_path) == result
    assert (tmp_path / "report.json").read_bytes() == report
    (tmp_path / "selections.json").write_text("{}")
    with pytest.raises(ValueError, match="differs|hash mismatch"):
        cross.run(config, tmp_path)


@pytest.mark.parametrize("change", ["seed", "source", "rows", "target_fpr"])
def test_unpaired_comparisons_are_rejected(change):
    config = campaign_fixture()
    task = config["tasks"][1]
    for role in ("development", "confirmation"):
        m = task["config"][role]
        if change == "seed":
            m["processing_seeds"] = [999]
        elif change == "source":
            m["base"]["dataset"]["params"]["seed"] += 1
        elif change == "rows":
            m["base"]["member_count"] += 1
        else:
            m["base"]["target_fpr"] = 0.2
    with pytest.raises(ValueError, match="share source"):
        cross.validate_config(config)


@pytest.mark.parametrize("identity", ["../outside", "/outside", ".", ""])
def test_unsafe_task_paths_are_rejected(identity):
    config = campaign_fixture()
    config["tasks"][0]["id"] = identity
    with pytest.raises(ValueError, match="safe unique"):
        cross.validate_config(config)


def test_nested_parallelism_and_duplicate_conditions_are_rejected():
    config = campaign_fixture()
    config["tasks"].append(copy.deepcopy(config["tasks"][0]))
    with pytest.raises(ValueError, match="Duplicate"):
        cross.validate_config(config)
    config = campaign_fixture()
    for role in ("development", "confirmation"):
        config["tasks"][1]["config"][role]["base"]["execution"] = {
            "backend": "process", "max_workers": 2,
            "memory_reserve_gib": 8, "rss_safety_factor": 1.5}
    with pytest.raises(ValueError, match="Nested process"):
        cross.validate_config(config)


def test_bad_deferred_record_is_not_silently_omitted():
    config = campaign_fixture()
    config["deferred"][0]["next_execution_condition"] = ""
    with pytest.raises(ValueError, match="Deferred entries"):
        cross.validate_config(config)


def test_all_audits_are_checked_before_search(tmp_path, monkeypatch):
    config = campaign_fixture()
    for role in ("development", "confirmation"):
        config["tasks"][0]["config"][role]["parameters"][0]["values"][-1] = 7
    original = cross._dispatch

    def guard(config, root, stage):
        assert stage == "prepare"
        return original(config, root, stage)

    monkeypatch.setattr(cross, "_dispatch", guard)
    with pytest.raises(ValueError, match="no static audit"):
        cross.run(config, tmp_path)


def test_source_overlap_and_config_drift_fail_before_scoring(tmp_path):
    config = campaign_fixture()
    for task in config["tasks"]:
        task["config"]["confirmation"] = copy.deepcopy(task["config"]["development"])
    with pytest.raises(ValueError, match="source records overlap"):
        cross.run(config, tmp_path)
    changed = campaign_fixture()
    with pytest.raises(ValueError, match="anchor differs"):
        cross.run(changed, tmp_path, anchor="0" * 64)
    with pytest.raises(ValueError, match="Immutable artifact differs"):
        cross.run(changed, tmp_path)


def test_locality_candidates_match_explicit_add_one_gaussian_density():
    import numpy as np
    from scipy.spatial.distance import cdist
    from scipy.special import logsumexp
    from scipy.stats import norm

    from shadow_zoo.methods import configured
    from shadow_zoo.tabular import encode

    from .test_configured_methods import SCHEMA, frame, params

    release, background, query = frame(32, 11), frame(48, 12), frame(7, 13)
    c, b, q = encode(background, [release, background, query], SCHEMA, SCHEMA.numeric)
    c = c[np.lexsort(c.T[::-1])]
    h = (len(b) * (b.shape[1] + 2) / 4) ** (-1 / (b.shape[1] + 4))
    ks = [1, 2, 4, 8, 16]
    requests = [request("tabular.mia.local_influence", {
        "columns": list(SCHEMA.numeric), "neighbors": k, "bandwidth": "normal_reference"
    }, str(k)) for k in ks]
    actual, _ = configured.predict_mia_bank(release, background, query, SCHEMA,
                                           params(requests, "mia"))
    base = logsumexp(norm.logpdf(c[:, None, :], loc=b[None, :, :], scale=h).sum(2), axis=1)
    base -= np.log(len(b))
    expected = {k: [] for k in ks}
    for point in q:
        augmented = np.vstack([b, point])
        density = logsumexp(norm.logpdf(c[:, None, :], loc=augmented[None, :, :],
                                       scale=h).sum(2), axis=1) - np.log(len(augmented))
        order = np.argsort(cdist(point[None, :], c, "sqeuclidean")[0], kind="stable")
        for k in ks:
            expected[k].append(float((density - base)[order[:k]].sum()))
    for k in ks:
        np.testing.assert_allclose(actual[str(k)], expected[k], rtol=1e-11, atol=1e-10)


def test_y01_cross_global_seals_precede_each_actual_confirmation_score_read(tmp_path, monkeypatch):
    config = campaign_fixture()
    seen = []
    original = store.verified_json

    def guarded(directory, record):
        if "confirmation" in directory.parts:
            if record["path"].endswith("/truth.json"):
                assert (tmp_path / "selections.json.anchor.json").is_file()
                assert (tmp_path / "confirmation-predictions.json.anchor.json").is_file()
                selections = original(
                    tmp_path, store.reference(tmp_path / "selections.json", tmp_path)
                )
                predictions = original(tmp_path, store.reference(
                    tmp_path / "confirmation-predictions.json", tmp_path))
                assert len(selections["tasks"]) == len(predictions["tasks"]) == 2
                assert {task["id"] for task in selections["tasks"]} == {"local", "distance"}
                for task in selections["tasks"]:
                    task_root = tmp_path / "tasks" / task["id"]
                    assert task["selection"]["path"] == "selection.json"
                    selected = original(task_root, task["selection"])
                    assert selected["confirmation_candidates"]
                    path = task_root / task["selection"]["path"]
                    assert path.with_name(path.name + ".anchor.json").is_file()
                assert {task["id"] for task in predictions["tasks"]} == {"local", "distance"}
                for task in predictions["tasks"]:
                    task_root = tmp_path / "tasks" / task["id"]
                    assert task["predictions"]
                    for prediction_ref in task["predictions"]:
                        assert prediction_ref["path"].endswith("/predict-seal.json")
                        sealed = original(task_root, prediction_ref)
                        assert set(sealed) == {"plan", "receipts", "records"}
                        path = task_root / prediction_ref["path"]
                        assert path.with_name(path.name + ".anchor.json").is_file()
                seen.append((str(directory.relative_to(tmp_path)), record["path"]))
        return original(directory, record)

    monkeypatch.setattr(store, "verified_json", guarded)
    result = cross.run(config, tmp_path)
    assert result["stage"] == "score"
    assert seen and {parts[0].split("/")[1] for parts in seen} == {"local", "distance"}
