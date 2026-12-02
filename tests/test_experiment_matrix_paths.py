"""AD01-W01 path validation, deterministic cells and pre-publication failures."""

import copy
import itertools
from pathlib import Path

import pytest

from shadow_zoo import artifacts as store
from shadow_zoo import experiment_matrix
from shadow_zoo.methods import configured as bank

from .test_configured_methods import matrix_fixture

PATH = ["attack", "params", "methods", 0, "parameters", "columns"]


def matrix():
    # Expansion has no data or audit side effects; actual execution retains prepare checks.
    return {
        "schema_version": "shadow-zoo-matrix-v1",
        "base": {
            "attack": {
                "params": {
                    "methods": [{"parameters": {"columns": ["x"], "nested": {"key": 1}}}]
                }
            },
            "fold_counts": {"fit": 1, "calibration": 1, "evaluation": 1},
            "private_table_marker": "not-for-diagnostics",
        },
        "parameters": [{"path": PATH, "values": [["x"], ["y"]]}],
        "partition_seeds": [71, 72],
        "processing_seeds": [81, 82],
    }


@pytest.mark.parametrize(
    "path",
    [
        PATH + [-1], PATH + [True], PATH + [1], PATH + ["0"],
        PATH + [0, "scalar"],
        PATH[:-1] + ["missing"], PATH[:-1] + [0],
        ["attack", "params", "methods", -1, "parameters", "columns"],
        ["attack", "params", "methods", True, "parameters", "columns"],
        ["attack", "params", "methods", 1, "parameters", "columns"],
    ],
)
def test_invalid_paths_name_path_and_stop_before_lock_or_generation(tmp_path, monkeypatch, path):
    config = matrix()
    config["parameters"] = [{"path": path, "values": ["x", "y"]}]
    generated = []
    monkeypatch.setattr(bank, "_generate", lambda *args: generated.append(args))
    with pytest.raises(ValueError) as error:
        experiment_matrix.run(config, tmp_path / "new")
    assert repr(path) in str(error.value)
    assert not generated
    assert not (tmp_path / "new").exists()


@pytest.mark.parametrize(
    "container, path",
    [
        ({"a": {0: "x"}}, ["a", 0]),
        ({"a": {False: "x"}}, ["a", False]),
        ({"a": {"x": 1}}, ["a", "missing"]),
        ({"a": []}, ["a", 0]),
        ({"a": [1]}, ["a", False]),
        ({"a": [1]}, ["a", -1]),
        ({"a": [1]}, ["a", 0, "x"]),
        ({"a": 1}, ["a", "x"]),
        ({"a": 1}, []),
    ],
)
def test_assign_checks_each_actual_container(container, path):
    before = copy.deepcopy(container)
    with pytest.raises(ValueError, match="Invalid explicit parameter axis path") as error:
        experiment_matrix._assign(container, path, "changed")
    assert repr(path) in str(error.value)
    assert container == before


def test_assign_accepts_nested_dict_list_and_copies_the_value():
    config = {"a": [{"b": [1, 2]}]}
    value = {"new": [3]}
    experiment_matrix._assign(config, ["a", 0, "b", 1], value)
    value["new"].append(4)
    assert config == {"a": [{"b": [1, {"new": [3]}]}]}


def test_zero_negative_one_alias_stops_before_any_publication(tmp_path, monkeypatch):
    config = matrix()
    config["parameters"] = [
        {"path": PATH + [index], "values": ["x", "y"]} for index in [0, -1]
    ]
    generated, publications = [], []
    monkeypatch.setattr(bank, "_generate", lambda *args: generated.append(args))
    monkeypatch.setattr(store, "publish_json", lambda *args: publications.append(args))
    # A pre-existing artifact must remain byte-identical after malformed input.
    lock = tmp_path / "matrix.lock.json"
    lock.write_bytes(b"previous-lock\n")
    with pytest.raises(ValueError) as error:
        experiment_matrix.run(config, tmp_path)
    assert repr(PATH + [-1]) in str(error.value)
    assert generated == publications == []
    assert lock.read_bytes() == b"previous-lock\n"


def test_cells_keep_parameter_partition_processing_order_hashes_and_input():
    config = matrix()
    before = copy.deepcopy(config)
    cells = experiment_matrix.expand(config)
    expected = []
    for columns, partition, processing in itertools.product(
        [["x"], ["y"]], [71, 72], [81, 82]
    ):
        cell = copy.deepcopy(before["base"])
        cell["attack"]["params"]["methods"][0]["parameters"]["columns"] = columns
        cell.update(partition_seed=partition, processing_seed=processing)
        expected.append({"config": cell, "sha256": store.fingerprint(cell),
                         "parameter_values": [columns], "partition_seed": partition,
                         "processing_seed": processing})
    assert cells == expected
    assert len({cell["sha256"] for cell in cells}) == 8
    assert config == before
    cells[0]["config"]["attack"]["params"]["methods"][0]["parameters"]["columns"].append("z")
    assert config == before
    assert cells[1] == expected[1]


def test_empty_parameters_keeps_the_seed_product():
    config = matrix()
    config["parameters"] = []
    cells = experiment_matrix.expand(config)
    assert [(c["parameter_values"], c["partition_seed"], c["processing_seed"]) for c in cells] == [
        ([], 71, 81), ([], 71, 82), ([], 72, 81), ([], 72, 82)
    ]
    assert len({cell["sha256"] for cell in cells}) == 4


@pytest.mark.parametrize("field", ["partition_seeds", "processing_seeds"])
@pytest.mark.parametrize("values", [[], None, [True], [-1], [2**32], [{}], [[]], [1, 1]])
def test_invalid_seed_axes_are_value_errors(field, values):
    config = matrix()
    config[field] = values
    with pytest.raises(ValueError, match="Declare unique uint32 seeds"):
        experiment_matrix.expand(config)


def test_final_episode_seed_uint32_boundary_is_checked_for_every_cell():
    config = matrix()
    config["partition_seeds"] = [0, 2**32 - 1]
    config["processing_seeds"] = [0, 2**32 - 3]
    cells = experiment_matrix.expand(config)
    assert len(cells) == 8
    assert max(c["processing_seed"] + 2 for c in cells) == 2**32 - 1
    config["processing_seeds"].append(2**32 - 2)
    with pytest.raises(ValueError, match="Episode seeds would overflow uint32"):
        experiment_matrix.expand(config)


@pytest.mark.parametrize("path", [PATH, PATH + [0]])
def test_duplicate_and_prefix_paths_remain_rejected(path):
    config = matrix()
    config["parameters"].append({"path": path, "values": ["x", "y"]})
    with pytest.raises(ValueError, match="Duplicate or overlapping parameter axis paths"):
        experiment_matrix.expand(config)


@pytest.mark.parametrize("values", [[["x"], ["x"]], [{"x": 1, "y": 2}, {"y": 2, "x": 1}]])
def test_canonical_candidate_fingerprint_duplicates_remain_rejected(values):
    config = matrix()
    config["parameters"][0]["values"] = values
    with pytest.raises(ValueError, match="Declare distinct explicit parameter values"):
        experiment_matrix.expand(config)


@pytest.mark.parametrize("different_parameters", [False, True])
def test_final_hash_collision_reports_both_combinations_and_seeds_before_lock(
    tmp_path, monkeypatch, different_parameters
):
    config = matrix()
    if different_parameters:
        config["partition_seeds"] = [71]
        config["processing_seeds"] = [81]
    fingerprint = store.fingerprint
    monkeypatch.setattr(
        store, "fingerprint",
        lambda value: "c" * 64 if isinstance(value, dict) and "fold_counts" in value
        else fingerprint(value),
    )
    publications, generated = [], []
    monkeypatch.setattr(store, "publish_json", lambda *args: publications.append(args))
    monkeypatch.setattr(bank, "_generate", lambda *args: generated.append(args))
    with pytest.raises(ValueError, match="duplicate experiment configurations") as error:
        experiment_matrix.run(config, tmp_path)
    message = str(error.value)
    assert "sha256=" + "c" * 64 in message
    first = {"parameter_values": [["x"]], "partition_seed": 71, "processing_seed": 81}
    assert f"first={first!r}" in message
    second_values, second_seed = ([["y"]], 81) if different_parameters else ([["x"]], 82)
    second = {"parameter_values": second_values, "partition_seed": 71,
              "processing_seed": second_seed}
    assert f"second={second!r}" in message
    assert "not-for-diagnostics" not in message
    assert publications == generated == []
    assert not (tmp_path / "matrix.lock.json").exists()


def test_lock_names_new_validation_contract_and_keeps_driver_binding(tmp_path):
    # Existing source-bound test fixture; not an approval record for a real method run.
    config = matrix_fixture()
    experiment_matrix.run(config, tmp_path, until="prepare")
    lock = store.read_json(tmp_path / "matrix.lock.json")
    assert lock["validation_contract"] == "checked_parameter_paths_v2"
    assert lock["driver"] == store.reference(
        Path(experiment_matrix.__file__),
        Path(experiment_matrix.__file__).parent,
    )
    assert lock["cells"] == experiment_matrix.expand(config)
    assert lock["seed_policy"] == "runner_seed_plus_episode_index"


def test_prefix_paths_are_rejected_in_reverse_order():
    config = matrix()
    config["parameters"] = [
        {"path": PATH + [0], "values": ["x", "y"]},
        {"path": PATH, "values": [["x"], ["y"]]},
    ]
    with pytest.raises(ValueError, match="Duplicate or overlapping parameter axis paths"):
        experiment_matrix.expand(config)


def test_shared_object_alias_collision_retains_both_explicit_parameter_combinations():
    config = matrix()
    shared = ["x"]
    config["base"]["attack"]["params"]["methods"] = [
        {"parameters": {"columns": shared}}, {"parameters": {"columns": shared}},
    ]
    config["partition_seeds"] = [71]
    config["processing_seeds"] = [81]
    other_path = ["attack", "params", "methods", 1, "parameters", "columns", 0]
    config["parameters"] = [
        {"path": PATH + [0], "values": ["x", "y"]},
        {"path": other_path, "values": ["x", "y"]},
    ]
    with pytest.raises(ValueError, match="duplicate experiment configurations") as error:
        experiment_matrix.expand(config)
    message = str(error.value)
    assert "first={'parameter_values': ['x', 'x'], 'partition_seed': 71" in message
    assert "second={'parameter_values': ['y', 'x'], 'partition_seed': 71" in message
    assert "not-for-diagnostics" not in message


# Static hand calculation for original experiment_matrix.py SHA-256
# be6dad5aea48cf534d91ca56180e34917ca740de29f71f1bcde5e927914d9646:
# on a one-element list, the later -1 axis overwrites the earlier 0 axis.
# This table is historical evidence, not a success expectation for current run().
AD01W02_LEGACY_ALIAS_TABLE = (
    (("x", "x"), ("x",)),
    (("x", "y"), ("y",)),
    (("y", "x"), ("x",)),
    (("y", "y"), ("y",)),
)


def test_ad01w02_historical_alias_table_maps_four_combinations_to_two_configs():
    from .test_configured_methods import _ad01w02_distance_xy_matrix

    config = _ad01w02_distance_xy_matrix()
    hashes = {}
    for column in ("x", "y"):
        final = copy.deepcopy(config["base"])
        final["attack"]["params"]["methods"][0]["parameters"]["columns"] = [column]
        final.update(partition_seed=71, processing_seed=81)
        hashes[(column,)] = store.fingerprint(final)
    assert [row[0] for row in AD01W02_LEGACY_ALIAS_TABLE] == list(
        itertools.product(("x", "y"), repeat=2)
    )
    assert [hashes[columns] for _, columns in AD01W02_LEGACY_ALIAS_TABLE] == [
        hashes[("x",)], hashes[("y",)], hashes[("x",)], hashes[("y",)]
    ]
    assert len({hashes[columns] for _, columns in AD01W02_LEGACY_ALIAS_TABLE}) == 2
    # No old runtime is executed or restored to active imports by this fixture.


@pytest.mark.parametrize("audit_state", ["both", "one", "absent"])
def test_ad01w02_alias_rejected_before_prepare_regardless_of_audits(
    tmp_path, monkeypatch, audit_state
):
    from .test_configured_methods import _ad01w02_distance_xy_matrix

    config = _ad01w02_distance_xy_matrix()
    audit = config["base"]["attack"]["params"]["static_audit"]
    if audit_state == "one":
        audit["methods"].pop(next(reversed(audit["methods"])))
    elif audit_state == "absent":
        del config["base"]["attack"]["params"]["static_audit"]
    config["parameters"] = [{"path": PATH + [index], "values": ["x", "y"]}
                            for index in (0, -1)]
    with pytest.raises(ValueError, match="Axes must address method parameters") as expanded:
        experiment_matrix.expand(config)
    assert repr(PATH + [-1]) in str(expanded.value)
    prepared, generated, publications = [], [], []
    monkeypatch.setattr(experiment_matrix.runner, "run", lambda *a, **k: prepared.append(a))
    monkeypatch.setattr(bank, "_generate", lambda *a, **k: generated.append(a))
    monkeypatch.setattr(store, "publish_json", lambda *a, **k: publications.append(a))
    root = tmp_path / "new-run"
    with pytest.raises(ValueError) as running:
        experiment_matrix.run(config, root)
    assert str(running.value) == str(expanded.value)
    assert prepared == generated == publications == []
    assert not root.exists()
