"""Independent cross-campaign recovery boundaries; synthetic protocol evidence only."""

import copy
import hashlib
import json
import os
from collections import Counter
from pathlib import Path

import pytest

from shadow_zoo import artifacts as store
from shadow_zoo import cross_evaluation as cross
from shadow_zoo import runner


class Interrupted(RuntimeError):
    """A test-only stop after a specified immutable publication boundary."""


def _digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, allow_nan=False).encode()).hexdigest()


def campaign(package):
    """Handwritten settings, independent of production contract/review helpers."""
    schema = {"columns": ["x"], "numeric": ["x"], "categorical": []}

    def adapter(method, parameters, track, label, name):
        from .fixture_v2_review import document

        preprocessing = (
            {"kind": "not_applicable"}
            if track == "generator"
            else {
                "kind": "tabular-preprocessor-v1",
                "fit_roles": ["background"],
                "columns": ["x"],
                "numeric": {
                    "centering": "background_mean",
                    "scale": "background_std",
                    "ddof": 0,
                    "constant_column_scale": 1.0,
                },
                "categorical": {"levels": "sorted_background", "unknown": "separate_bin"},
                "reference_binding": "exact_background_table_hash",
                "state_values": "run_only",
            }
        )
        contract = {
            "schema_version": "setting-contract-v2",
            "method": method,
            "version": "2",
            "track": track,
            "parameters": parameters,
            "schema": schema,
            "task": None
            if track == "generator"
            else {
                "kind": "full_attributes",
                "columns": ["x"],
                "output": "one_membership_score_per_query_in_input_order",
            },
            "clinical_profile": None,
            "preprocessing_policy": preprocessing,
            "backend_requirements": {
                "services": {},
                "sources": [],
                "dependency_scope": "service_modules_and_explicit_helper_files",
                "schema_version": "backend-bindings-v2",
                "bindings": {},
            },
            "seed_policy": {"source": "unused", "actual_seed_values": "run_only"},
        }
        # Structural v2 retains the original default-spaced contract hash encoding.
        digest = _digest(contract)
        audit = document(
            {"setting:" + digest: contract},
            package,
            specification=Path(__file__).read_bytes(),
            spec_id="F04-finite-cross-recovery",
            locations=[
                {"path": "methods/configured.py", "symbol": "generate_bank"},
                {"path": "methods/configured.py", "symbol": "predict_mia_bank"},
            ],
            finding="Hand-written v2 structural contracts replace hand-written v1; identity, "
            "distance, interruption boundaries and immutable recovery checks are unchanged.",
        )
        return {
            "adapter": name,
            "outputs": [label],
            "params": {
                "methods": [{"id": label, "method": method, "parameters": parameters}],
                "static_audit": audit,
            },
        }

    generator = adapter(
        "tabular.generator.identity", {}, "generator", "release", "configured_processing"
    )
    attack = adapter(
        "tabular.mia.distance", {"columns": ["x"]}, "mia", "distance", "configured_mia"
    )
    tasks = []
    for index, label in enumerate(("north", "south")):
        matrices = {}
        for role, offset in (("development", 0), ("confirmation", 100)):
            base = {
                "schema_version": "shadow-zoo-mia-v1",
                "task": "release_mia_row",
                "dataset": {
                    "adapter": "synthetic",
                    "params": {
                        "seed": 3501 + 1000 * index + offset,
                        "train_rows": 64,
                        "test_rows": 48,
                        "schema": schema,
                    },
                },
                "generator": copy.deepcopy(generator),
                "attack": copy.deepcopy(attack),
                "member_count": 4,
                "background_count": 8,
                "fold_counts": {"fit": 1, "calibration": 1, "evaluation": 1},
                "target_fpr": 0.25,
                "baseline": "distance",
                "rare": None,
            }
            matrices[role] = {
                "schema_version": "shadow-zoo-matrix-v1",
                "base": base,
                "parameters": [],
                "partition_seeds": [71],
                "processing_seeds": [81],
            }
        tasks.append(
            {
                "id": label,
                "dataset": label,
                "release": "tabular.generator.identity",
                "method": "tabular.mia.distance",
                "mode": "fixed",
                "config": {
                    "schema_version": "shadow-zoo-fixed-evaluation-v1",
                    **matrices,
                    "objective": {
                        "family": "release",
                        "method": "distance",
                        "metric": "mean_auc",
                        "direction": "maximize",
                    },
                },
            }
        )
    return {
        "schema_version": "shadow-zoo-cross-evaluation-v1",
        "tasks": tasks,
        "deferred": [],
        "execution": {
            "backend": "serial",
            "max_workers": 1,
            "memory_reserve_gib": 8,
            "rss_safety_factor": 1.5,
        },
    }


def _event(kind, value):
    location = os.environ.get("F04_JOURNAL")
    if location:
        with Path(location).open("a", encoding="utf-8") as stream:
            stream.write(json.dumps({"kind": kind, "value": value}, sort_keys=True) + "\n")
            stream.flush()
            os.fsync(stream.fileno())


def _run(config, root, **kwargs):
    _event("cross.run.before", {"config": config, "root": str(root), "kwargs": kwargs})
    return cross.run(config, root, **kwargs)


@pytest.fixture
def config():
    return campaign(Path(runner.__file__).resolve().parent)


@pytest.fixture
def computations(monkeypatch):
    original = runner.worker.compute
    calls = []

    def count(payload, function):
        _event("worker.compute.before", payload)
        calls.append((payload["stage"], _digest(payload)))
        return original(payload, function)

    monkeypatch.setattr(runner.worker, "compute", count)
    return calls


def _snapshot(root):
    return {
        p.relative_to(root).as_posix(): p.read_bytes()
        for p in root.rglob("*.json")
        if "invocations" not in p.parts
    }


def _unchanged(root, saved):
    for relative, content in saved.items():
        assert (root / relative).read_bytes() == content, relative


def _counts(calls):
    return Counter(stage for stage, _ in calls)


def _scientific(result):
    rows = copy.deepcopy(result["rows"])
    for row in rows:
        for arm in ("baseline", "selected"):
            row[arm].pop("reports")
    return {"rows": rows, "macro": result["macro"], "deferred": result["deferred"]}


def _install_stop(monkeypatch, root, boundary):
    save, seal, publish = runner._save, runner._seal, store.publish_json
    fired = []

    def trip():
        fired.append(boundary)
        raise Interrupted(boundary)

    def save_after(directory, name, value):
        result = save(directory, name, value)
        if not fired and boundary == "leaf" and name.startswith("tasks/"):
            if name.endswith("/0.json"):
                trip()
        return result

    def receipt_after(path, value):
        result = publish(path, value)
        if not fired and boundary == "receipt" and path.name == "receipt.json":
            trip()
        return result

    def seal_boundary(directory, name, value):
        if directory == root and not fired and boundary == "global":
            if name == "confirmation-predictions.json":
                trip()
        result = seal(directory, name, value)
        if directory == root and not fired and boundary == "score":
            if name == "stages/score/north.json":
                trip()
        return result

    monkeypatch.setattr(runner, "_save", save_after)
    monkeypatch.setattr(store, "publish_json", receipt_after)
    monkeypatch.setattr(runner, "_seal", seal_boundary)
    return fired


@pytest.mark.parametrize("boundary", ["leaf", "receipt", "global", "score"])
def test_resume_publication_boundaries(config, tmp_path, monkeypatch, computations, boundary):
    root = tmp_path / boundary
    with monkeypatch.context() as stopping:
        fired = _install_stop(stopping, root, boundary)
        with pytest.raises(Interrupted, match=boundary):
            _run(config, root)
        assert fired == [boundary]
    saved = _snapshot(root)
    before = list(computations)
    if boundary == "leaf":
        assert _counts(before) == {"generate": 1}
        assert not list(root.rglob("receipt.json"))
    elif boundary == "receipt":
        assert _counts(before) == {"generate": 1}
        assert len(list(root.rglob("receipt.json"))) == 1
    else:
        assert _counts(before) == {"generate": 12, "predict": 12}
        assert (root / "confirmation-predictions.json").exists() == (boundary == "score")
    if boundary == "score":
        assert sorted(p.name for p in (root / "stages/score").glob("*.json")) == [
            "north.json",
            "north.json.anchor.json",
        ]
    result = _run(config, root)
    _unchanged(root, saved)
    assert _counts(computations) == {"generate": 12 + (boundary == "leaf"), "predict": 12}
    # Twelve distinct generation payloads and twelve prediction payloads; only a
    # pre-receipt generation may repeat. Receipted payloads are never recomputed.
    frequencies = Counter(computations)
    assert sorted(frequencies.values()) == [1] * (23 if boundary == "leaf" else 24) + (
        [2] if boundary == "leaf" else []
    )
    assert [r["id"] for r in result["rows"]] == ["north", "south"]
    assert len({r["id"] for r in result["rows"]}) == 2
    for row in result["rows"]:
        assert row["auc_delta"] == 0
    complete = _snapshot(root)
    after = len(computations)
    assert _run(config, root) == result
    assert len(computations) == after
    _unchanged(root, complete)
    fresh = _run(config, tmp_path / "fresh")
    assert _scientific(fresh) == _scientific(result)
    assert _counts(computations[after:]) == {"generate": 12, "predict": 12}


def test_pre_receipt_nondeterminism_preserves_original_leaf(
    config,
    tmp_path,
    monkeypatch,
    computations,
):
    root = tmp_path / "nondeterministic"
    with monkeypatch.context() as stopping:
        _install_stop(stopping, root, "leaf")
        with pytest.raises(Interrupted):
            _run(config, root)
    saved = _snapshot(root)
    original = runner.worker.compute

    def changed(payload, function):
        result = original(payload, function)
        if payload["stage"] == "generate":
            result["outputs"]["release"][0]["x"] += 1
        return result

    monkeypatch.setattr(runner.worker, "compute", changed)
    with pytest.raises(ValueError, match="Immutable artifact differs: 0.json"):
        _run(config, root)
    _unchanged(root, saved)
    assert _counts(computations) == {"generate": 2}
    assert not list(root.rglob("receipt.json"))


@pytest.mark.parametrize("corruption", ["key", "inputs", "outputs", "leaf"])
def test_receipt_and_leaf_corruption_refuse_without_callbacks(
    config,
    tmp_path,
    computations,
    corruption,
):
    root = tmp_path / corruption
    _run(config, root, until="predict")
    assert _counts(computations) == {"generate": 12, "predict": 12}
    receipt_path = sorted(root.rglob("receipt.json"))[0]
    receipt = json.loads(receipt_path.read_text())
    if corruption == "key":
        receipt["key"]["stage"] = "altered"
    elif corruption in {"inputs", "outputs"}:
        receipt[corruption][0]["sha256"] = "0" * 64
    else:
        cell = receipt_path.parents[2]
        leaf = cell / receipt["outputs"][0]["path"]
        leaf.write_bytes(leaf.read_bytes() + b" ")
    if corruption != "leaf":
        receipt_path.write_text(json.dumps(receipt))
    saved = _snapshot(root)
    count = len(computations)
    reason = "Task receipt contract differs" if corruption in {"key", "inputs"} else "hash mismatch"
    with pytest.raises(ValueError, match=reason):
        _run(config, root)
    assert len(computations) == count
    _unchanged(root, saved)
