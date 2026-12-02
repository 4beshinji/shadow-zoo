"""O05-W01 owner-side seed roles, persistence and execution-order regression."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from multiprocessing import get_context

import pytest

from shadow_zoo import study_seeds as seeds


def key(**changes):
    return replace(seeds.SeedKey(123, "p0", 1, "setting", 0, 0, "fit"), **changes)


def task(name="task", **changes):
    return seeds.SeedTask(name, key(), "normal-f64-C-shape2-v1", **changes)


def _worker(item):
    task_id, seed_key = item
    return task_id, seeds.derive_seed(seed_key)


def test_typed_canonical_tuple_and_fixed_vector():
    value = key()
    assert value.canonical_tuple() == [
        "zoo-study-seeds-v1", ["int", "123"], ["str", "p0"], ["int", "1"],
        ["str", "setting"], ["int", "0"], ["int", "0"], ["str", "fit"],
    ]
    # Fixed reference: SHA-256 of the literal compact ASCII JSON above.
    assert seeds.derive_seed(value) == 2764623145
    assert seeds.derive_seed(key(draw="1")) != seeds.derive_seed(value)
    assert seeds.derive_seed(key(population=1)) != seeds.derive_seed(key(population="1"))


def test_all_coordinates_and_stages_are_distinct_in_fixture():
    baseline = key()
    variants = [baseline, key(root=124), key(population="p1"), key(draw=2),
                key(setting="other"), key(fit_replica=1), key(sample_replica=1)]
    variants += [key(stage=stage) for stage in seeds.STAGES if stage != "fit"]
    lock = seeds.SeedLock([
        seeds.SeedTask(str(i), value, "fixture-v1") for i, value in enumerate(variants)
    ])
    assert len({lock.seed(str(i)) for i in range(len(variants))}) == len(variants)
    assert seeds.STAGES == ("draw", "fit", "preprocess", "sample", "attack", "bootstrap")


@pytest.mark.parametrize("field,value", [
    ("root", True), ("root", -1), ("root", 2**64), ("root", 1.0), ("root", "1"),
    ("population", False), ("draw", True), ("setting", False), ("population", ""),
    ("draw", None), ("setting", 1.0), ("fit_replica", True), ("fit_replica", -1),
    ("sample_replica", 2**64), ("sample_replica", 1.0),
    ("stage", "unknown"), ("stage", "Fit"), ("stage", None),
])
def test_bad_key_rejected(field, value):
    with pytest.raises(ValueError):
        key(**{field: value})


def test_seed_boundaries_and_arbitrary_typed_ids():
    for root in (0, 2**64 - 1):
        value = key(root=root, population=-(2**80), draw="人口/\N{SNOWMAN}")
        assert 0 <= seeds.derive_seed(value) <= 2**32 - 1
    with pytest.raises(ValueError, match="SeedKey"):
        seeds.derive_seed({})


def test_setting_key_binds_order_type_and_material_semantics():
    kwargs = {"columns": ["x", "y"], "material_contract": "normal-f64-C-shape2-v1"}
    bound = seeds.bind_setting("s", **kwargs)
    assert bound == seeds.bind_setting("s", **{**kwargs, "columns": ("x", "y")})
    assert bound != seeds.bind_setting("s", **{**kwargs, "columns": ["y", "x"]})
    assert bound != seeds.bind_setting("s", **{**kwargs, "material_contract": "float32-v1"})
    assert seeds.bind_setting(1, **kwargs) != seeds.bind_setting("1", **kwargs)
    assert seeds.derive_seed(key(setting=bound)) != seeds.derive_seed(key(setting="s"))


@pytest.mark.parametrize("columns", [[], ["x", "x"], [""], [1], "xy", {"x", "y"}])
def test_setting_requires_explicit_column_order(columns):
    with pytest.raises(ValueError):
        seeds.bind_setting("s", columns=columns, material_contract="v1")


def test_lock_detects_finite_seed_collision(monkeypatch):
    # Deliberate collision injection: production hash is not altered to avoid it.
    monkeypatch.setattr(seeds, "derive_seed", lambda _: 17)
    with pytest.raises(ValueError, match="collision.*redesign"):
        seeds.SeedLock([task("a"), replace(task("b"), key=key(stage="sample"))])


def test_real_sha256_prefix_collision_is_rejected():
    left, right = key(fit_replica=59557), key(fit_replica=101474)
    assert left != right
    assert seeds.derive_seed(left) == seeds.derive_seed(right) == 2516959536
    with pytest.raises(ValueError, match="collision.*redesign"):
        seeds.SeedLock([seeds.SeedTask("left", left, "v1"),
                        seeds.SeedTask("right", right, "v1")])


def test_lock_rejects_duplicate_id_and_inconsistent_role_contract():
    with pytest.raises(ValueError, match="Duplicate task ID"):
        seeds.SeedLock([task(), replace(task(), key=key(sample_replica=1))])
    with pytest.raises(ValueError, match="different material contracts"):
        seeds.SeedLock([task("a"), replace(task("b"), material_contract="other")])
    with pytest.raises(ValueError, match="nonempty"):
        seeds.SeedLock([])


@pytest.mark.parametrize("changes", [
    {"task_id": ""}, {"task_id": 1}, {"material_contract": ""}, {"key": {}},
    {"pair_id": ""}, {"pair_id": True}, {"material_sha256": "A" * 64},
    {"material_sha256": True}, {"material_sha256": "f" * 63},
])
def test_bad_task_rejected(changes):
    with pytest.raises(ValueError):
        replace(task(), **changes)


@pytest.mark.parametrize("stage", seeds.STAGES)
def test_pair_shares_roles_and_requires_actual_hashes_for_material_evidence(tmp_path, stage):
    # Hashes of actual bytes are distinct from a repeated seed. The declared
    # material contract supplies dtype/shape/order interpretation of those bytes.
    material = bytes.fromhex("000000000000f03f0000000000000040")
    digest = hashlib.sha256(material).hexdigest()
    pair = [replace(task("member", pair_id="replace1", material_sha256=digest),
                    key=key(stage=stage)),
            replace(task("replacement", pair_id="replace1", material_sha256=digest),
                    key=key(stage=stage))]
    lock = seeds.SeedLock(pair)
    assert lock.seed("member") == lock.seed("replacement")
    path = tmp_path / "pair.json"
    lock.write_private(path)
    assert seeds.SeedLock.read_private(path).as_private_dict() == lock.as_private_dict()
    assert all(t["material_sha256"] == digest for t in lock.as_private_dict()["tasks"])
    unverified = seeds.SeedLock([replace(t, material_sha256=None) for t in pair])
    assert all(t["material_sha256"] is None for t in unverified.as_private_dict()["tasks"])
    assert unverified.seed("member") == lock.seed("member")
    for change in ({"material_sha256": "f" * 64}, {"material_sha256": None},
                   {"material_contract": "other"}, {"key": key(fit_replica=1)}):
        with pytest.raises(ValueError, match="pair|contract"):
            seeds.SeedLock([pair[0], replace(pair[1], **change)])
    with pytest.raises(ValueError, match="exactly two"):
        seeds.SeedLock(pair[:1])
    with pytest.raises(ValueError, match="exactly two"):
        seeds.SeedLock([*pair, replace(pair[1], task_id="third")])


def test_pool_order_partition_and_worker_count_do_not_change_seed():
    items = [(str(i), key(fit_replica=i // 3, sample_replica=i % 3, stage=stage))
             for i, stage in enumerate(seeds.STAGES * 3)]
    expected = dict(map(_worker, items))
    for workers in (1, 2):
        with ProcessPoolExecutor(workers, mp_context=get_context("spawn")) as pool:
            ordered = list(reversed(items))
            values = pool.map(seeds.derive_seed, [seed_key for _, seed_key in ordered], chunksize=2)
            assert dict(zip([task_id for task_id, _ in ordered], values)) == expected
    partitions = (items[::2], items[1::2])
    assert dict(_worker(item) for part in partitions for item in part) == expected
    forward = seeds.SeedLock([seeds.SeedTask(i, k, "v1") for i, k in items])
    reverse = seeds.SeedLock([seeds.SeedTask(i, k, "v1") for i, k in reversed(items)])
    assert forward.as_private_dict() == reverse.as_private_dict()


def test_private_lock_reload_hashseed_and_callable_boundary(tmp_path):
    lock = seeds.SeedLock([task("private-task-id")])
    path = tmp_path / "private.json"
    lock.write_private(path)
    assert path.stat().st_mode & 0o777 == 0o600
    original = path.read_bytes()
    with pytest.raises(FileExistsError):
        lock.write_private(path)
    assert path.read_bytes() == original
    for hashseed in ("0", "123456"):
        code = (
            "import json,sys;from shadow_zoo.study_seeds import SeedLock;"
            "x=SeedLock.read_private(sys.argv[1]);"
            "print(json.dumps(x.callable_kwargs('private-task-id')))"
        )
        result = subprocess.run([sys.executable, "-c", code, str(path)], cwd=tmp_path,
                                env={**os.environ, "PYTHONHASHSEED": hashseed},
                                check=True, capture_output=True, text=True)
        assert json.loads(result.stdout) == {"seed": lock.seed("private-task-id")}
    received = []

    def attack(*, seed):
        received.append(seed)

    attack(**lock.callable_kwargs("private-task-id"))
    assert received == [seeds.derive_seed(key())]
    assert set(lock.callable_kwargs("private-task-id")) == {"seed"}


@pytest.mark.parametrize("mutation", [
    lambda d: d.update(schema_version="old"),
    lambda d: d.update(visibility="public"),
    lambda d: d.update(extra="not allowed"),
    lambda d: d["tasks"][0].update(seed=0),
    lambda d: d["tasks"][0].update(seed=True),
    lambda d: d["tasks"][0].update(seed=2764623145.0),
    lambda d: d["tasks"][0].update(extra="not allowed"),
    lambda d: d["tasks"][0]["tuple"][1].__setitem__(1, "0123"),
    lambda d: d["tasks"][0]["tuple"][1].__setitem__(0, "str"),
    lambda d: d["tasks"][0]["tuple"][2].__setitem__(0, "unknown"),
    lambda d: d["tasks"].append(d["tasks"][0]),
    lambda d: d["tasks"][0].pop("material_contract"),
])
def test_private_lock_rejects_tampering(tmp_path, mutation):
    path = tmp_path / "private.json"
    lock = seeds.SeedLock([task()])
    lock.write_private(path)
    value = lock.as_private_dict()
    mutation(value)
    path.write_text(json.dumps(value), encoding="ascii")
    with pytest.raises(ValueError):
        seeds.SeedLock.read_private(path)


def test_private_lock_rejects_duplicate_json_fields_and_public_permissions(tmp_path):
    path = tmp_path / "private.json"
    lock = seeds.SeedLock([task()])
    lock.write_private(path)
    original = path.read_text()
    path.write_text(original.replace('"visibility":"private"',
                                     '"visibility":"private","visibility":"private"'))
    with pytest.raises(ValueError, match="Duplicate JSON"):
        seeds.SeedLock.read_private(path)
    path.write_text(original)
    path.chmod(0o644)
    with pytest.raises(ValueError, match="permissions"):
        seeds.SeedLock.read_private(path)
