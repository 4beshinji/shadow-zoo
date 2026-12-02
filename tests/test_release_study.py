"""Original source accounting, fixed-target interventions and hidden-target utility."""

from pathlib import Path

import numpy as np
import pytest

from shadow_zoo import artifacts as store
from shadow_zoo import release_study as s
from shadow_zoo import runner


@pytest.fixture
def study_config():
    value = store.read_json(Path(__file__).parents[1] / "examples/release_study.json")
    value["base"]["worlds"] = [
        w for w in value["base"]["worlds"] if w["role"] != "confirmation"
    ] + [value["base"]["worlds"][-1]]
    return value


def test_same_fit_sampling_refit_and_different_training_accounting(study_config, tmp_path):
    report = s.run(study_config, tmp_path)["result"]
    records = [m for m in report["metrics"] if m["kind"] == "sources"]
    by_scenario = {m["scenario"]: m for m in records}
    additional = by_scenario["additional_sampling"]["accounting"]
    refit = by_scenario["independent_refit"]["accounting"]
    different = by_scenario["different_training"]["accounting"]
    assert additional["generator_fit_count"] == 1
    assert additional["sampling_calls"] == 2
    assert additional["additional_sampling_calls"] == 1
    assert additional["unique_original_records"] == 16
    assert refit["generator_fit_count"] == 2
    assert refit["unique_original_records"] == 16
    assert different["generator_fit_count"] == 2
    assert different["unique_original_records"] == 32
    assert different["source_overlap_matrix"][0][1] == 0
    assert all(r["accounting"]["background_overlap"] == 0 for r in records)
    assert all(not r["other_training_source_contains_nonmember_queries"] for r in records)


def test_inclusion_pairs_change_one_same_target_and_keep_rng(study_config, tmp_path):
    s.run(study_config, tmp_path, until="predict")
    seal = runner._read_seal(tmp_path, "study-predict-seal.json")
    pairs = [r for r in seal["records"] if r["kind"] == "inclusion_pair"]
    assert len(pairs) == study_config["pair_targets"]
    for pair in pairs:
        included = store.verified_json(tmp_path, pair["included"]["model"])
        excluded = store.verified_json(tmp_path, pair["excluded"]["model"])
        i = pair["target_position"]
        assert included["training_source_ids"][i] not in excluded["training_source_ids"]
        assert (
            len(set(included["training_source_ids"]) & set(excluded["training_source_ids"])) == 15
        )
        assert included["seed"] == excluded["seed"]
        ri = store.verified_json(tmp_path, pair["included"]["release"])
        re = store.verified_json(tmp_path, pair["excluded"]["release"])
        assert ri["seed"] == re["seed"]
        assert pair["unchanged_training_records"] == 15


def test_aia_and_utility_functions_never_receive_hidden_query_target(
    study_config, tmp_path, monkeypatch
):
    aia, downstream = s.predict_attribute_bank, s._downstream

    def guarded_aia(release, background, query, schema, task, params):
        assert task.target not in query
        assert tuple(query.columns) == task.known_columns
        return aia(release, background, query, schema, task, params)

    def guarded_utility(reference, background, query, schema, spec):
        assert spec["target"] not in query
        assert list(query.columns) == spec["known_columns"]
        return downstream(reference, background, query, schema, spec)

    monkeypatch.setattr(s, "predict_attribute_bank", guarded_aia)
    monkeypatch.setattr(s, "_downstream", guarded_utility)
    report = s.run(study_config, tmp_path)["result"]
    assert report["utility_task"]["evaluation_population"] == "nonmember_control"
    assert all(
        m["utility"]["background_only"]["support"] == 16
        for m in report["metrics"]
        if m["kind"] == "sources"
    )


def test_targets_read_for_scoring_only_after_study_prediction_seal(
    study_config, tmp_path, monkeypatch
):
    original = store.verified_json

    def guard(root, ref):
        if ref["path"].endswith("/truth.json"):
            assert (tmp_path / "study-predict-seal.json.anchor.json").is_file()
        return original(root, ref)

    monkeypatch.setattr(store, "verified_json", guard)
    s.run(study_config, tmp_path)


def test_study_resume_verifies_model_artifacts(study_config, tmp_path):
    first = s.run(study_config, tmp_path)
    assert s.run(study_config, tmp_path, anchor=first["study_sha256"])["result"] == first["result"]
    seal = runner._read_seal(tmp_path, "study-predict-seal.json")
    model = seal["records"][0]["sources"][0]["model"]
    (tmp_path / model["path"]).write_text("{}")
    with pytest.raises(ValueError, match="hash mismatch"):
        s.run(study_config, tmp_path)


def test_numeric_downstream_uses_regression_and_reports_errors(study_config, tmp_path):
    study_config["utility"].update(
        {
            "target": "hours_per_week",
            "known_columns": ["age", "sex"],
            "learner": "ridge",
            "purpose": "predict weekly work hours",
        }
    )
    report = s.run(study_config, tmp_path)["result"]
    records = [m for m in report["metrics"] if m["kind"] == "sources"]
    assert all(np.isfinite(m["utility"]["background_plus_release"]["mae"]) for m in records)
