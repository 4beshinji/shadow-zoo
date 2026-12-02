"""Dataset custody, immutable publication and schema capability checks."""

from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pytest

from shadow_zoo import artifacts as store
from shadow_zoo.contracts import Adapter, TableSchema
from shadow_zoo.datasets import load_csv, load_synthetic
from shadow_zoo.registry import default_registry
from shadow_zoo.tabular import encode, generate_bank, predict_bank


def test_atomic_publication_and_hash_reference_reject_conflict_and_escape(tmp_path):
    path = tmp_path / "leaf.json"
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(lambda _: store.publish_json(path, {"value": 1}), range(12)))
    ref = store.reference(path, tmp_path)
    assert path.stat().st_mode & 0o777 == 0o600
    store.verify(tmp_path, [ref])
    with pytest.raises(ValueError, match="differs"):
        store.publish_json(path, {"value": 2})
    with pytest.raises(ValueError, match="Nonfinite"):
        store.read_json(_nan_file(tmp_path))
    with pytest.raises(ValueError, match="Unsafe"):
        store.verify(tmp_path, [{**ref, "path": "../leaf.json"}])


def _nan_file(root):
    path = root / "bad.json"
    path.write_text("NaN")
    return path


def test_csv_records_are_deduplicated_across_source_partitions(config, tmp_path):
    bundle = load_synthetic(config["dataset"]["params"])
    train, test = bundle.partitions["train"], bundle.partitions["test"]
    duplicated = test.copy()
    duplicated.iloc[0] = train.iloc[0]
    train.to_csv(tmp_path / "train.csv", index=False)
    duplicated.to_csv(tmp_path / "test.csv", index=False)
    loaded = load_csv(
        {
            "train": str(tmp_path / "train.csv"),
            "test": str(tmp_path / "test.csv"),
            "schema": bundle.schema.as_dict(),
        }
    )
    assert len(loaded.partitions["test"]) == len(test) - 1
    assert not set(loaded.source_ids["train"]) & set(loaded.source_ids["test"])
    assert not loaded.custody["physical_people_identity_verified"]


def test_numeric_single_column_copula_and_unknown_category(config):
    params = config["dataset"]["params"]
    params["schema"] = {"columns": ["x", "region"], "numeric": ["x"], "categorical": ["region"]}
    bundle = load_synthetic(params)
    member, background = bundle.partitions["train"].iloc[:16], bundle.partitions["test"].iloc[:32]
    query = member.copy()
    query["region"] = "unseen"
    generated, _ = generate_bank(
        member,
        background,
        bundle.schema,
        4,
        {
            "families": ["numeric_gaussian_copula"],
            "rounding": {},
            "multipliers": {},
        },
    )
    assert len(generated["numeric_gaussian_copula"]) == 16
    (encoded,) = encode(background, [query], bundle.schema, ("region",))
    assert np.all(encoded[:, -1] == 1)


def test_constant_numeric_covariance_fallback_is_recorded(config):
    bundle = load_synthetic(config["dataset"]["params"])
    frames = [
        bundle.partitions["train"].iloc[:16].copy(),
        bundle.partitions["test"].iloc[:32].copy(),
        bundle.partitions["test"].iloc[32:48].copy(),
    ]
    for frame in frames:
        frame["amount"] = 0
    values, metadata = predict_bank(
        *frames, bundle.schema, {"methods": ["domias_numeric_covariance"]}
    )
    assert metadata["DOMIAS_covariance_fallback"]
    assert np.isfinite(values["domias_numeric_covariance"]).all()


def test_schema_and_registration_reject_conflicts():
    with pytest.raises(ValueError, match="exactly once"):
        TableSchema(("x",), ("x",), ("x",))
    registry = default_registry()
    with pytest.raises(ValueError, match="already registered"):
        registry.register("dataset", Adapter("csv", "2", load_csv))
