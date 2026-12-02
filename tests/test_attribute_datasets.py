"""Separate-source budgets, record custody and clinical CSV intake contracts."""

import copy
import hashlib

import numpy as np
import pandas as pd
import pytest

from shadow_zoo import artifacts as store
from shadow_zoo import runner
from shadow_zoo.datasets import (
    HEART_CATEGORICAL,
    HEART_COLUMNS,
    load_heart_failure,
    load_multisource_csv,
)


@pytest.fixture
def multiple_sources(config, tmp_path):
    schema = config["dataset"]["params"]["schema"]
    sources = {}
    for role, offset in (("train", 0), ("test", 1000), ("background", 2000)):
        sources[role] = []
        for part in range(2):
            start = offset + part * 64
            frame = pd.DataFrame({
                "amount": np.arange(start, start + 64, dtype=float),
                "age": np.arange(start, start + 64, dtype=float) + 20,
                "region": ["a"] * 64,
            })
            path = tmp_path / f"{role}-{part}.csv"
            frame.to_csv(path, index=False)
            sources[role].append({"name": f"{role}-{part}", "path": str(path)})
    return {"sources": sources, "schema": schema}


def test_multisource_deduplication_preserves_origin_and_bytes(multiple_sources):
    params = multiple_sources
    train_path = params["sources"]["train"][0]["path"]
    background_path = params["sources"]["background"][0]["path"]
    frame = pd.read_csv(background_path)
    frame = pd.concat([pd.read_csv(train_path).iloc[:1], frame], ignore_index=True)
    frame.to_csv(background_path, index=False)
    bundle = load_multisource_csv(params)
    assert bundle.custody["profiles"]["background"]["removed_exact_records"] == 1
    assert bundle.custody["retained_record_origins"]["background"][0] == {
        "source": "background-0", "row": 1,
    }
    ids = sum(bundle.source_ids.values(), [])
    assert len(ids) == len(set(ids))
    for path in bundle.source_files:
        assert bundle.custody["loaded_source_hashes"][str(path)] == hashlib.sha256(
            path.read_bytes()
        ).hexdigest()


@pytest.mark.parametrize("bad", ["missing_role", "repeated_name", "repeated_file"])
def test_multisource_invalid_source_contract_rejected(multiple_sources, bad):
    params = copy.deepcopy(multiple_sources)
    if bad == "missing_role":
        del params["sources"]["background"]
    elif bad == "repeated_name":
        params["sources"]["test"][0]["name"] = params["sources"]["train"][0]["name"]
    else:
        params["sources"]["test"][0]["path"] = params["sources"]["train"][0]["path"]
    with pytest.raises(ValueError, match="roles|identities|multiple sources"):
        load_multisource_csv(params)


def test_separate_background_episodes_are_disjoint(config, multiple_sources, tmp_path):
    config.update(
        schema_version="shadow-zoo-aia-v1", task="release_aia_row",
        attribute={"target": "age", "known_columns": ["amount", "region"]},
        background_source="separate", baseline="background_constant",
    )
    config.pop("target_fpr")
    config["dataset"] = {"adapter": "multisource_csv", "params": multiple_sources}
    config["attack"] = {
        "adapter": "tabular_aia", "outputs": ["background_constant", "release_knn"],
        "params": {"methods": ["background_constant", "release_knn"], "neighbors": 1},
    }
    root = tmp_path / "run"
    result = runner.run(config, root)
    plan = store.read_json(root / "plan.lock.json")
    bundle = load_multisource_csv(multiple_sources)
    all_ids = sum((episode["source_ids"] for episode in plan["episodes"]), [])
    assert len(all_ids) == len(set(all_ids))
    for episode in plan["episodes"]:
        assert episode["background_source_split"] == "background"
        assert set(episode["source_ids"][-config["background_count"]:]) <= set(
            bundle.source_ids["background"]
        )
        assert len(episode["query_ids"]) == 2 * config["member_count"]
        query = store.verified_json(root, episode["leaves"][2])
        assert all(row["amount"] < 2000 for row in query)
        background = store.verified_json(root, episode["leaves"][1])
        assert all(row["amount"] >= 2000 for row in background)
    assert result["result"]["used_disjoint_source_records"] == len(all_ids)
    config["background_source"] = "episode"
    with pytest.raises(ValueError, match="changed"):
        runner.run(config, root)
    config["background_source"] = "separate"
    path = bundle.source_files[-1]
    path.write_bytes(path.read_bytes() + b"\n")
    with pytest.raises(ValueError, match="External dataset hash mismatch"):
        runner.run(config, root)


def test_separate_background_budget_shortage_rejected(config, multiple_sources, tmp_path):
    config.update(
        schema_version="shadow-zoo-aia-v1", task="release_aia_row",
        attribute={"target": "age", "known_columns": ["amount"]},
        background_source="separate", baseline="background_constant",
        background_count=100,
    )
    config.pop("target_fpr")
    config["dataset"] = {"adapter": "multisource_csv", "params": multiple_sources}
    config["attack"] = {
        "adapter": "tabular_aia", "outputs": ["background_constant"],
        "params": {"methods": ["background_constant"], "neighbors": 1},
    }
    with pytest.raises(ValueError, match="Insufficient disjoint background"):
        runner.run(config, tmp_path / "run")


@pytest.fixture
def heart_csv(tmp_path):
    frame = pd.DataFrame({
        c: np.arange(80) % 2 if c in HEART_CATEGORICAL else np.arange(80) + 20
        for c in HEART_COLUMNS
    })
    frame = pd.concat([frame, frame.iloc[:2]], ignore_index=True)
    path = tmp_path / "heart.csv"
    frame.to_csv(path, index=False)
    return {"csv": str(path), "split_seed": 26101301, "test_fraction": 0.4}


def test_heart_intake_split_custody_and_schema(heart_csv):
    bundle = load_heart_failure(heart_csv)
    again = load_heart_failure(heart_csv)
    assert bundle.custody["raw_rows"] == 82
    assert bundle.custody["removed_exact_records_before_split"] == 2
    assert len(bundle.partitions["train"]) == 48
    assert len(bundle.partitions["test"]) == 32
    assert bundle.schema.categorical == HEART_CATEGORICAL
    assert bundle.source_ids == again.source_ids
    assert not set(bundle.source_ids["train"]) & set(bundle.source_ids["test"])
    assert not bundle.custody["clinical_validation"]
    positions = sum(bundle.custody["retained_original_source_positions"].values(), [])
    assert set(positions) == set(range(80))


@pytest.mark.parametrize("bad", ["missing", "binary", "nonfinite", "fraction", "seed"])
def test_heart_intake_quality_failure(heart_csv, bad):
    frame = pd.read_csv(heart_csv["csv"])
    if bad == "missing":
        frame = frame.drop(columns="DEATH_EVENT")
    elif bad == "binary":
        frame.loc[0, "DEATH_EVENT"] = 2
    elif bad == "nonfinite":
        frame["age"] = frame["age"].astype(float)
        frame.loc[0, "age"] = np.inf
    elif bad == "fraction":
        heart_csv["test_fraction"] = 1
    else:
        heart_csv["split_seed"] = True
    frame.to_csv(heart_csv["csv"], index=False)
    with pytest.raises(ValueError):
        load_heart_failure(heart_csv)
