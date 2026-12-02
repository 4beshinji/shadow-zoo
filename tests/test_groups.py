"""Whole-entity splitting, declared identity custody and unequal-size group scoring."""

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from shadow_zoo import artifacts as store
from shadow_zoo import groups, runner
from shadow_zoo.contracts import Adapter
from shadow_zoo.datasets import load_grouped_csv, load_grouped_synthetic
from shadow_zoo.registry import default_registry


def uneven_dataset(params):
    bundle = load_grouped_synthetic(params)
    for split, frame in bundle.partitions.items():
        keep = [i for i in range(len(frame)) if i % 3 or (i // 3) % 2]
        bundle.partitions[split] = frame.iloc[keep].reset_index(drop=True)
        bundle.source_ids[split] = [bundle.source_ids[split][i] for i in keep]
        bundle.group_ids[split] = [bundle.group_ids[split][i] for i in keep]
    return bundle


@pytest.mark.parametrize("task", ["mia", "aia"])
def test_group_pipeline_whole_roles_hidden_ids_and_resume(tmp_path, monkeypatch, task):
    config = store.read_json(Path(__file__).parents[1] / f"examples/synthetic_{task}_group.json")
    registry = default_registry()
    registry.register("dataset", Adapter("uneven", "1", uneven_dataset))
    config["dataset"]["adapter"] = "uneven"
    root = tmp_path / "run"
    original = store.verified_json

    def track(directory, ref):
        if ref["path"].endswith("truth.json"):
            assert (root / "predict-seal.json.anchor.json").exists()
            if "evaluation-" in ref["path"]:
                assert (root / "calibration-seal.json.anchor.json").exists()
        return original(directory, ref)

    monkeypatch.setattr(store, "verified_json", track)
    result = runner.run(config, root, registry=registry)
    plan = store.read_json(root / "plan.lock.json")
    assert plan["membership_unit"] == plan["split_unit"] == "fixture_entity"
    all_groups = [g for e in plan["episodes"] for g in e["source_groups"]]
    assert len(all_groups) == len(set(all_groups))
    for episode in plan["episodes"]:
        truth = store.verified_json(root, episode["leaves"][3])
        for indices in groups.positions(truth["query_groups"]).values():
            assert len(set(np.asarray(truth["labels"])[indices])) == 1
        query = store.verified_json(root, episode["leaves"][2])
        assert all("group_id" not in row for row in query)
    report = result["result"]
    assert report["group_evaluation"]["unique_evaluation_query_groups"] == 32
    assert report["used_disjoint_source_records"] == sum(
        len(e["source_ids"]) for e in plan["episodes"]
    )
    metrics = store.verified_json(root, report["metrics"])
    if task == "mia":
        assert all(r["member_support"] == 8 and r["nonmember_support"] == 8 for r in metrics)
    else:
        assert all(r["member"]["support"] == 8 for r in metrics)
        assert all(r["member"]["record_support"] > 8 for r in metrics)
    assert runner.run(config, root, registry=registry, anchor=result["plan_sha256"])[
        "result"
    ] == report


def test_group_membership_aggregation_and_rare_rule():
    plan = {"config": {"group": {"aggregation": "mean", "rare_aggregation": "any"}}}
    truth = {"labels": [1, 1, 0], "rare": [True, False, False], "query_groups": ["a", "a", "b"]}
    scores, labels, rare = groups.membership_inputs(plan, truth, [0, 2, 3])
    np.testing.assert_array_equal(scores, [1, 3])
    np.testing.assert_array_equal(labels, [1, 0])
    np.testing.assert_array_equal(rare, [True, False])
    plan["config"]["group"] = {"aggregation": "max", "rare_aggregation": "all"}
    scores, _, rare = groups.membership_inputs(plan, truth, [0, 2, 3])
    np.testing.assert_array_equal(scores, [2, 3])
    np.testing.assert_array_equal(rare, [False, False])
    truth["labels"][1] = 0
    with pytest.raises(ValueError, match="mixed membership"):
        groups.membership_inputs(plan, truth, [0, 2, 3])


def test_unequal_group_attribute_metrics_use_equal_group_weight():
    metric = groups.attribute_metrics(np.array([0, 0, 0, 4]), np.zeros(4), ["a"] * 3 + ["b"], True)
    assert metric == {"support": 2, "record_support": 4, "mae": 2, "rmse": np.sqrt(8)}
    metric = groups.attribute_metrics(
        np.array(["x", "x", "x", "y"]), np.array(["x"] * 4), ["a"] * 3 + ["b"], False,
    )
    assert metric["accuracy"] == 0.5
    assert metric["correct_records"] == 3
    assert groups.attribute_metrics(np.array([]), np.array([]), [], False)["accuracy"] is None


@pytest.fixture
def grouped_params(tmp_path):
    schema = {"columns": ["x", "y"], "numeric": ["x", "y"], "categorical": []}
    partitions = {}
    for split in ("train", "test", "background"):
        frame = pd.DataFrame({
            "entity": [f"{split}-{i // 2}" for i in range(40)],
            "x": np.arange(40), "y": np.arange(40) + 1,
        })
        path = tmp_path / f"{split}.csv"
        frame.to_csv(path, index=False)
        partitions[split] = str(path)
    return {
        "partitions": partitions, "schema": schema, "group_column": "entity",
        "group_unit": "household", "group_identity_scope": "declared source household identifiers",
    }


def test_grouped_csv_retains_equal_records_from_different_entities(grouped_params):
    path = grouped_params["partitions"]["train"]
    frame = pd.read_csv(path)
    frame.loc[2, ["x", "y"]] = frame.loc[0, ["x", "y"]].to_numpy()
    frame = pd.concat([frame, frame.iloc[:1]], ignore_index=True)
    frame.to_csv(path, index=False)
    bundle = load_grouped_csv(grouped_params)
    assert len(bundle.partitions["train"]) == 40
    assert bundle.custody["profiles"]["train"]["removed_within_group_exact_records"] == 1
    assert bundle.source_ids["train"][0] != bundle.source_ids["train"][2]
    assert list(bundle.partitions["train"]) == ["x", "y"]
    groups.validate_groups(bundle, True)
    with pytest.raises(ValueError, match="row split"):
        groups.validate_groups(bundle, False)


@pytest.mark.parametrize("bad", ["cross_partition", "missing", "visible_id"])
def test_grouped_csv_invalid_identity_contract(grouped_params, bad):
    path = grouped_params["partitions"]["test"]
    frame = pd.read_csv(path)
    if bad == "cross_partition":
        frame.loc[0, "entity"] = "train-0"
    elif bad == "missing":
        frame.loc[0, "entity"] = ""
    else:
        grouped_params["group_column"] = "x"
    frame.to_csv(path, index=False)
    with pytest.raises(ValueError, match="group|Group"):
        load_grouped_csv(grouped_params)


def test_group_separate_background_full_pipeline(grouped_params, tmp_path):
    config = store.read_json(Path(__file__).parents[1] / "examples/synthetic_aia_group.json")
    config["dataset"] = {"adapter": "grouped_csv", "params": grouped_params}
    config["attribute"] = {"target": "y", "known_columns": ["x"]}
    config["background_source"] = "separate"
    config["member_count"], config["background_count"] = 2, 3
    config["fold_counts"] = {"fit": 1, "calibration": 1, "evaluation": 1}
    config["generator"]["params"]["rounding"] = {}
    config["rare"] = None
    report = runner.run(config, tmp_path / "run")["result"]
    assert report["group_evaluation"]["unit"] == "household"
    assert report["group_evaluation"]["used_disjoint_groups"] == 21
    assert report["used_disjoint_source_records"] == 42


# Z01-W01: independent row-event arithmetic, preserving equal-group weighting.
def test_z01_group_numeric_mse_is_averaged_before_square_root():
    # g0 has errors [1, 3]: MAE2/MSE5. g1 has [4]: MAE4/MSE16.
    # Equal-group MAE3; RMSEsqrt((5 + 16)/2), neither pooled nor mean group RMSE.
    result = groups.attribute_metrics(
        np.array([1, 3, 4]), np.zeros(3), ["g0", "g0", "g1"], True,
    )
    assert result == {
        "support": 2, "record_support": 3, "mae": 3.0, "rmse": 10.5 ** 0.5,
    }
    assert result["rmse"] != pytest.approx((26 / 3) ** 0.5)
    assert result["rmse"] != pytest.approx((5 ** 0.5 + 4) / 2)


def test_z01_nine_correct_plus_one_wrong_group_keeps_group_denominator(study_group_oracles):
    case = study_group_oracles["nine_plus_one"]
    result = groups.attribute_metrics(
        np.array(case["predictions"]), np.array(case["targets"]), case["ids"], False,
    )
    assert result == {
        "support": 2, "record_support": 10, "correct_records": 9,
        "accuracy": 0.5, "error": 0.5,
    }
    assert result["correct_records"] / result["record_support"] == 0.9
    assert result["accuracy"] != 0.9
    assert groups.attribute_metrics(np.array([]), np.array([]), [], False) == {
        "support": 0, "record_support": 0, "correct_records": 0,
        "accuracy": None, "error": None,
    }
