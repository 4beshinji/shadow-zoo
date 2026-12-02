"""Finite metadata-only oracles derived from the native artifact writer layouts.

Fixture construction uses only local JSON/bytes/SHA helpers. It never imports a
runner, method, registry, search, matrix expander, or existing repository test.
Candidate imports happen only when this proposal is explicitly executed after
source and harness review. Scores are descriptive fixture constants.
"""

from __future__ import annotations

import copy
import hashlib
import json
import os
import signal
import sys
from contextlib import contextmanager
from pathlib import Path

import pytest
import shadow_zoo
from shadow_zoo import artifacts, cross_report, evidence_verification, report_readers

PROJECT = Path(__file__).resolve().parents[1]


def _bytes(value):
    return (json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False) + "\n").encode()


def _ref(path, content):
    return {"path": path, "sha256": hashlib.sha256(content).hexdigest(), "bytes": len(content)}


def _put(root, path, value, *, raw=False):
    content = value if raw else _bytes(value)
    destination = root / path
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(content)
    return _ref(path, content)


def _seal(root, path, value, *, anchor_name=None):
    ref = _put(root, path, value)
    _put(root, anchor_name or path + ".anchor.json", ref)
    return ref


def _read(root, path):
    return json.loads((root / path).read_bytes())


def _tree(root):
    return {
        p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(root.rglob("*"))
        if p.is_file() and not p.is_symlink()
    }


def _walk(value):
    if isinstance(value, dict):
        yield value
        for child in value.values():
            yield from _walk(child)
    elif isinstance(value, list):
        for child in value:
            yield from _walk(child)


def _strict_refs(value):
    return [item for item in _walk(value) if set(item) == {"path", "sha256", "bytes"}]


def _error(call, code=None):
    with pytest.raises(report_readers.ReportReadError) as caught:
        call()
    error = caught.value
    assert isinstance(error.code, str) and error.code
    assert str(error) == error.code
    assert "/" not in str(error) and "PRIVATE_SENTINEL" not in str(error)
    if code is not None:
        assert error.code == code
    return error.code


class Graph:
    """Independent plain metadata writer with explicit bottom-up resealing."""

    def __init__(self, root, mode="fixed", task_ids=("task-a",), history=False):
        self.root = root
        self.mode = mode
        self.task_ids = tuple(task_ids)
        self.history = history
        self.edits = {}
        self.locations = {}
        self.anchor = None
        self.report_ref = None
        self.cells = {}

    def alter(self, location, edit):
        self.edits[location] = edit
        return self

    def value(self, location, value):
        value = copy.deepcopy(value)
        if location in self.edits:
            replacement = self.edits[location](value)
            if replacement is not None:
                value = replacement
        return value

    def sealed(self, root, location, path, value, anchor_name=None):
        value = self.value(location, value)
        self.locations[location] = (root, path)
        return _seal(root, path, value, anchor_name=anchor_name), value

    def cell(self, task_root, task, candidate, role="confirmation", score=0.5):
        task_id = task["id"]
        local = f"{task_id}:{role}:candidate-{candidate}"
        matrix = task["config"][role]
        # This fixture has one explicit k axis for BO and no axis for fixed.
        # It does not call the native matrix expander or any candidate module.
        config = copy.deepcopy(matrix["base"])
        if self.mode == "bayesian":
            config["attack"]["params"]["methods"][0]["parameters"]["k"] = matrix["parameters"][0][
                "values"
            ][candidate]
        config.update(
            partition_seed=matrix["partition_seeds"][0],
            processing_seed=matrix["processing_seeds"][0],
        )
        config = self.value(local + ":cell-contract", config)
        # Exact native artifacts.json_bytes codec, including its trailing newline.
        cell_id = hashlib.sha256(_bytes(config)).hexdigest()
        prefix = f"{role}/" + ("cells/" if self.mode == "fixed" else "") + cell_id
        root = task_root / prefix
        source = _put(
            root, "source_snapshot/historical.py", b"# historical fixture bytes\n", raw=True
        )
        leaves = [
            _put(root, "episodes/evaluation-0/" + name + ".json", [{"x": number}])
            for number, name in enumerate(("member", "background", "query"))
        ]
        # Invalid JSON deliberately proves opaque truth is never parsed.
        truth = _put(
            root, "episodes/evaluation-0/truth.json", b"PRIVATE_SENTINEL opaque truth\n", raw=True
        )
        leaves.append(truth)
        generator_inputs = _put(
            root, "episodes/evaluation-0/generator-inputs.json", {"ready": True}
        )
        attack_inputs = _put(root, "episodes/evaluation-0/attack-inputs.json", {"ready": True})
        dataset_ref = _ref("missing-dataset.csv", b"not locally retained\n")
        episode = {
            "id": "evaluation-0",
            "split": "evaluation",
            "fold": 0,
            "seed": config["processing_seed"] + 2,
            "source_split": "test",
            "source_ids": [role + "-a", role + "-b"],
            "query_ids": [role + "-a", role + "-b"],
            "leaves": leaves,
            "input_preparation": {"generator": generator_inputs, "attack": attack_inputs},
        }
        plan, _ = self.sealed(
            root,
            local + ":plan",
            "plan.lock.json",
            {
                "config": config,
                "schema": {"columns": ["x"]},
                "custody": {},
                "source_contract": [
                    {"label": "historical.py", "sha256": source["sha256"], "bytes": source["bytes"]}
                ],
                "snapshots": [source],
                "environment": {"python": "historical" if self.history else "fixture"},
                "external_sources": [
                    {
                        "absolute_path": "/PRIVATE_SENTINEL/not-retained.csv",
                        "reference": dataset_ref,
                    }
                ],
                "episodes": [episode],
                "adapters": {},
                "membership_unit": "record",
                "split_unit": "record",
                "score_aggregation_unit": "record",
                "isolation": "function_arguments_only",
            },
            anchor_name="plan.anchor.json",
        )
        release = _put(root, "tasks/release/release.json", [{"x": 0}])
        prediction = _put(
            root,
            "tasks/prediction/prediction.json",
            {
                "scores": {"distance": [0.7, 0.2]},
                "truth_argument_passed": False,
                "query_ids": episode["query_ids"],
            },
        )
        generated_record = {"episode": "evaluation-0", "family": "release", "release": release}
        _put(root, "tasks/release/other-release.json", [{"x": 1}])
        predicted_record = self.value(
            local + ":predicted-record", {**generated_record, "prediction": prediction}
        )
        receipts = {}
        for stage, inputs, outputs, record in (
            ("generate", [plan, *leaves[:2], generator_inputs], [release], generated_record),
            (
                "predict",
                [plan, predicted_record["release"], *leaves[1:3], attack_inputs],
                [prediction],
                predicted_record,
            ),
        ):
            key = {"plan_sha256": plan["sha256"], "stage": stage, "episode": "evaluation-0"}
            if stage == "predict":
                key["family"] = "release"
            name = "tasks/" + hashlib.sha256(_bytes(key)).hexdigest() + "/receipt.json"
            receipts[stage], _ = self.sealed(
                root,
                local + ":" + stage + "-receipt",
                name,
                {
                    "key": key,
                    "inputs": inputs,
                    "outputs": outputs,
                    "records": [record],
                    "metadata": {},
                    "wall_seconds": 0.0,
                    "resources": {"threads_per_worker": 1},
                },
            )
        generated, _ = self.sealed(
            root,
            local + ":generate",
            "generate-seal.json",
            {"plan": plan, "receipts": [receipts["generate"]], "records": [generated_record]},
        )
        predicted, _ = self.sealed(
            root,
            local + ":predict",
            "predict-seal.json",
            {"plan": plan, "receipts": [receipts["predict"]], "records": [predicted_record]},
        )
        calibrated, _ = self.sealed(
            root,
            local + ":calibration",
            "calibration-seal.json",
            {
                "prediction_seal": predicted,
                "baseline": "distance",
                "fit_selected": "distance",
                "mean_fit_auc": {"distance": 0.5},
                "thresholds": [{"family": "release", "method": "distance", "threshold": 0.5}],
                "target_fpr": 0.1,
                "tie_rule": "strict_greater_than",
                "scope": "family_known_research_calibration",
                "evaluation_truth_opened": False,
            },
        )
        metric = _put(
            root,
            "evaluation-metrics.json",
            [{"family": "release", "method": "distance", "auc": score}],
        )
        summary = {
            "family": "release",
            "method": "distance",
            "mean_auc": score,
            "mean_tpr": 0.5,
            "mean_fpr": 0.0,
        }
        report, _ = self.sealed(
            root,
            local + ":report",
            "report.json",
            {
                "plan": plan,
                "prediction_seal": predicted,
                "calibration_seal": calibrated,
                "metrics": metric,
                "summaries": [summary],
                "fit_selected": "distance",
                "baseline": "distance",
                "episode_count": 1,
                "method_count": 1,
                "official_score": False,
                "formal_privacy_guarantee": None,
                "independent_population_draws": False,
            },
        )
        result = {
            "cell_id": cell_id,
            "config": config,
            "root": root,
            "prefix": prefix,
            "plan": {**plan, "path": prefix + "/" + plan["path"]},
            "report": {**report, "path": prefix + "/" + report["path"]},
            "predict": {**predicted, "path": prefix + "/" + predicted["path"]},
            "release": release,
            "generated": generated,
            "truth": truth,
            "summary": summary,
        }
        self.cells[(task_id, role, candidate)] = result
        return result

    def cell_root(self, task_id="task-a", role="confirmation", candidate=0):
        return self.cells[(task_id, role, candidate)]["root"]

    def build(self):
        tasks = []
        for task_id in self.task_ids:
            matrix = {
                "schema_version": "shadow-zoo-matrix-v1",
                "base": {
                    "schema_version": "shadow-zoo-mia-v1",
                    "task": "release_mia_row",
                    "target_fpr": 0.1,
                    "baseline": "distance",
                    "member_count": 2,
                    "background_count": 2,
                    "fold_counts": {"fit": 1, "calibration": 1, "evaluation": 1},
                    "rare": None,
                    "dataset": {"adapter": "synthetic", "params": {}},
                    "attack": {
                        "adapter": "configured_mia",
                        "outputs": ["distance"],
                        "params": {"methods": [{"method": "distance", "parameters": {"k": 1}}]},
                    },
                    "generator": {
                        "adapter": "configured_processing",
                        "outputs": ["release"],
                        "params": {"methods": [{"method": "identity", "parameters": {}}]},
                    },
                },
                "parameters": []
                if self.mode == "fixed"
                else [
                    {
                        "path": ["attack", "params", "methods", 0, "parameters", "k"],
                        "values": [1, 2, 3],
                    }
                ],
                "partition_seeds": [1],
                "processing_seeds": [7],
            }
            spec = {
                "schema_version": "shadow-zoo-fixed-evaluation-v1"
                if self.mode == "fixed"
                else "shadow-zoo-bayesian-search-v1",
                "development": matrix,
                "confirmation": copy.deepcopy(matrix),
                "objective": {
                    "family": "release",
                    "method": "distance",
                    "metric": "mean_auc",
                    "direction": "maximize",
                },
            }
            # Confirmation uses separate explicit seed roles and source identities.
            spec["confirmation"]["partition_seeds"] = [11]
            spec["confirmation"]["processing_seeds"] = [17]
            if self.mode == "bayesian":
                spec["optimizer"] = {
                    "initial_indices": [0, 1],
                    "trial_count": 3,
                    "transforms": ["linear"],
                    "length_scale": [1.0],
                    "signal_variance": 1.0,
                    "noise_floor": 0.01,
                    "improvement_margin": 0.0,
                }
            tasks.append(
                {
                    "id": task_id,
                    "dataset": task_id + "-dataset",
                    "release": "identity",
                    "method": "distance",
                    "mode": self.mode,
                    "config": spec,
                }
            )
        lock_value = {
            "config": {
                "schema_version": "shadow-zoo-cross-evaluation-v1",
                "tasks": tasks,
                "deferred": [],
                "execution": {"backend": "serial"},
            },
            "inputs": {},
            "sources": [_ref("historical_module.py", b"# retained historical source\n")],
            "environment": {"python": "historical"},
            "threads_per_worker": 1,
        }
        self.anchor = _put(self.root, "campaign.lock.json", self.value("lock", lock_value))
        prepared_rows, selected_rows, prediction_rows, report_rows = [], [], [], []
        for task in tasks:
            task_id = task["id"]
            task_root = self.root / "tasks" / task_id
            cells = [self.cell(task_root, task, 0)]
            if self.mode == "bayesian":
                cells.append(self.cell(task_root, task, 1))
            else:
                self.cell(task_root, task, 0, "development")
            selected_index = len(cells) - 1
            selection = {
                "baseline_candidate": 0,
                "selected_candidate": selected_index,
                "confirmation_candidates": list(range(len(cells))),
                "selection_uses_confirmation": False,
            }
            if self.mode == "fixed":
                selection["mode"] = "fixed"
            else:
                development_cells = [
                    self.cell(task_root, task, candidate, "development", score)
                    for candidate, score in enumerate((0.4, 0.6, 0.5))
                ]
                unselected_confirmation = self.cell(task_root, task, 2)
                search_lock = _put(
                    task_root,
                    "search.lock.json",
                    {
                        "config": task["config"],
                        "environment": {"python": "historical"},
                        "sources": [],
                        "effective_workers": 1,
                        "threads_per_worker": 1,
                        "memory_reserve_gib": 8,
                    },
                )
                prepared, _ = self.sealed(
                    task_root,
                    task_id + ":bo-prepared",
                    "prepared.json",
                    {
                        "search_sha256": search_lock["sha256"],
                        "plans": [
                            *[c["plan"] for c in development_cells],
                            *[c["plan"] for c in cells],
                            unselected_confirmation["plan"],
                        ],
                    },
                )
                observations = []
                previous = prepared
                for trial, candidate in enumerate((0, 1, 2)):
                    proposal, _ = self.sealed(
                        task_root,
                        task_id + f":bo-proposal-{trial}",
                        f"trials/{trial:04d}-proposal.json",
                        {
                            "search_sha256": search_lock["sha256"],
                            "previous": previous,
                            "candidate": candidate,
                            "strategy": "initial" if trial < 2 else "gp_expected_improvement",
                            **(
                                {
                                    "posterior": [
                                        {
                                            "candidate": 2,
                                            "oriented_mean": 0.5,
                                            "std": 0.1,
                                            "expected_improvement": 0.01,
                                        }
                                    ]
                                }
                                if trial == 2
                                else {}
                            ),
                        },
                    )
                    measured = {
                        "candidate": candidate,
                        "values": [candidate + 1],
                        "scores": [[0.4, 0.6, 0.5][candidate]],
                        "mean": [0.4, 0.6, 0.5][candidate],
                        "repetition_std": 0.0,
                        "reports": [development_cells[candidate]["report"]],
                        "repetitions_are_independent_populations": False,
                    }
                    measured = self.value(task_id + f":bo-measured-{trial}", measured)
                    previous, _ = self.sealed(
                        task_root,
                        task_id + f":bo-observation-{trial}",
                        f"trials/{trial:04d}-observation.json",
                        {"proposal": proposal, **measured},
                    )
                    observations.append(measured)
                search, _ = self.sealed(
                    task_root,
                    task_id + ":bo-search",
                    "search-0003.json",
                    {
                        "stage": "search",
                        "search_sha256": search_lock["sha256"],
                        "trials": observations,
                    },
                )
                selection["search"] = search
                bo_report = {
                    "stage": "confirm",
                    "search_sha256": search_lock["sha256"],
                    "trials": observations,
                    "selected_candidate": selected_index,
                    "baseline_candidate": 0,
                    "confirmation": {
                        str(i): {
                            "values": [i + 1],
                            "scores": [0.5],
                            "mean": 0.5,
                            "repetition_std": 0.0,
                            "reports": [cell["report"]],
                            "repetitions_are_independent_populations": False,
                        }
                        for i, cell in enumerate(cells)
                    },
                }
            selection_ref, _ = self.sealed(
                task_root, task_id + ":selection", "selection.json", selection
            )
            if self.mode == "bayesian":
                self.sealed(
                    task_root,
                    task_id + ":bo-report",
                    "report.json",
                    {**bo_report, "selection": selection_ref},
                )
            prepared_row = {
                "id": task_id,
                "artifact_root": "tasks/" + task_id,
                "alignment": {
                    (
                        f"{role}/{task['config'][role]['partition_seeds'][0]}/"
                        f"{task['config'][role]['processing_seeds'][0]}"
                    ): hashlib.sha256(
                        _bytes(
                            [
                                {
                                    "id": "evaluation-0",
                                    "seed": task["config"][role]["processing_seeds"][0] + 2,
                                    "source_ids": [role + "-a", role + "-b"],
                                    "query_ids": [role + "-a", role + "-b"],
                                }
                            ]
                        )
                    ).hexdigest()
                    for role in ("development", "confirmation")
                },
            }
            search_row = {"id": task_id, "selection": selection_ref}
            prediction_row = {
                "id": task_id,
                "predictions": [cell["predict"] for cell in cells],
                "release_hashes": {"11/17": {"evaluation-0": cells[0]["release"]["sha256"]}},
            }
            row = {k: task[k] for k in ("id", "dataset", "release", "method", "mode")}
            for label, index in (("baseline", 0), ("selected", selected_index)):
                row[label] = {
                    "parameters": [] if self.mode == "fixed" else [index + 1],
                    "reports": [cells[index]["report"]],
                    "mean_auc": 0.5,
                    "mean_tpr": 0.5,
                    "mean_fpr": 0.0,
                }
            row.update(auc_delta=0.0, target_fpr=0.1)
            prepared_rows.append(self.value(task_id + ":prepared-row", prepared_row))
            selected_rows.append(self.value(task_id + ":search-row", search_row))
            prediction_rows.append(self.value(task_id + ":predict-row", prediction_row))
            report_rows.append(self.value(task_id + ":score-row", row))
        for stage, rows in (
            ("prepare", prepared_rows),
            ("search", selected_rows),
            ("predict", prediction_rows),
            ("score", report_rows),
        ):
            for task_id, row in zip(self.task_ids, rows, strict=True):
                self.sealed(self.root, stage + ":" + task_id, f"stages/{stage}/{task_id}.json", row)
        self.sealed(
            self.root,
            "prepared",
            "prepared.json",
            {"campaign_sha256": self.anchor["sha256"], "tasks": prepared_rows},
        )
        selections, _ = self.sealed(
            self.root,
            "selections",
            "selections.json",
            {"campaign_sha256": self.anchor["sha256"], "tasks": selected_rows},
        )
        predictions, _ = self.sealed(
            self.root,
            "confirmation-predictions",
            "confirmation-predictions.json",
            {"selections": selections, "tasks": prediction_rows},
        )
        self.report_ref, _ = self.sealed(
            self.root,
            "report",
            "report.json",
            {
                "stage": "score",
                "campaign_sha256": self.anchor["sha256"],
                "rows": report_rows,
                "macro": [
                    {
                        "release": "identity",
                        "method": "distance",
                        "datasets": len(tasks),
                        "baseline_auc": 0.5,
                        "selected_auc": 0.5,
                    }
                ],
                "deferred": [],
                "confirmation_predictions": predictions,
                "selection_uses_confirmation": False,
                "dataset_transfer_evaluated": False,
                "independent_populations_established": False,
                "official_score": False,
            },
        )
        return self

    def load(self, **kwargs):
        return cross_report.load_campaign_report(self.root, campaign_anchor=self.anchor, **kwargs)


@pytest.fixture(autouse=True)
def private_import_origin():
    package_root = Path(shadow_zoo.__file__).resolve().parent
    for module in (artifacts, evidence_verification, cross_report, report_readers):
        assert Path(module.__file__).resolve().parent == package_root
    expected = os.environ.get("F06_EXPECTED_PACKAGE_ROOT")
    if expected is not None:
        assert package_root == Path(expected).resolve()
        assert not any(name == "pwscup" or name.startswith("pwscup.") for name in sys.modules)
        for module, key in (
            (artifacts, "F06_EXPECTED_ARTIFACTS_SHA256"),
            (evidence_verification, "F06_EXPECTED_EVIDENCE_SHA256"),
        ):
            assert hashlib.sha256(Path(module.__file__).read_bytes()).hexdigest() == os.environ[key]


@pytest.mark.parametrize("mode", ["fixed", "bayesian"])
@pytest.mark.parametrize("history", [False, True])
def test_full_campaign_scopes_and_source_tree_unchanged(tmp_path, mode, history):
    graph = Graph(tmp_path / "run", mode, history=history).build()
    before = _tree(graph.root)
    report = graph.load()
    view = report.as_dict()
    assert view["schema_version"] == "shadow-zoo-cross-report-view-v1"
    assert view["campaign_sha256"] == graph.anchor["sha256"]
    assert view["tasks"] and view["documents"] and view["references"]
    for entry in view["references"]:
        assert {
            "scope",
            "scope_root",
            "task_id",
            "cell_id",
            "ref",
            "global_ref",
            "role",
            "verification_status",
            "reason",
            "externally_expected",
        } <= entry.keys()
    cells = [entry for entry in view["references"] if entry["scope"] == "cell"]
    assert cells and all(entry["task_id"] == "task-a" for entry in cells)
    assert any(
        entry["cell_id"] == graph.cells[("task-a", "confirmation", 0)]["cell_id"] for entry in cells
    )
    assert any(
        entry["role"] == "external_dataset" and entry["verification_status"] == "reference_only"
        for entry in view["references"]
    )
    report.as_dict()["tasks"].clear()
    assert report.as_dict()["tasks"]
    assert _tree(graph.root) == before


def test_anchor_required_hash_and_external_report_expectation(tmp_path):
    graph = Graph(tmp_path / "run").build()
    _error(
        lambda: cross_report.load_campaign_report(graph.root, campaign_anchor=None),
        "external_campaign_anchor_required",
    )
    _error(
        lambda: cross_report.load_campaign_report(graph.root, campaign_anchor="0" * 64),
        "hash_mismatch",
    )
    assert (
        cross_report.load_campaign_report(
            graph.root, campaign_anchor=graph.anchor["sha256"]
        ).as_dict()["campaign_sha256"]
        == graph.anchor["sha256"]
    )
    original = copy.deepcopy(graph.report_ref)
    payload = _read(graph.root, "report.json")
    payload["macro"][0]["baseline_auc"] = 0.25
    _seal(graph.root, "report.json", payload)
    graph.load()  # Locally resealed output is integrity-checked, not authenticated.
    _error(lambda: graph.load(expected_seals={"report.json": original}), "external_seal_mismatch")


@pytest.mark.parametrize("location", ["prepared", "selections", "report"])
def test_global_campaign_binding_resealed_at_target_layer(tmp_path, location):
    graph = (
        Graph(tmp_path / "run")
        .alter(location, lambda value: value.update(campaign_sha256="0" * 64))
        .build()
    )
    _error(graph.load)


def test_selection_reference_binding_resealed_at_target_layer(tmp_path):
    def bad(value):
        value["selections"] = {**value["selections"], "sha256": "0" * 64}

    graph = Graph(tmp_path / "run").alter("confirmation-predictions", bad).build()
    _error(graph.load)


@pytest.mark.parametrize("field", ["id", "dataset", "release", "method", "mode"])
def test_row_identity_must_match_lock_with_stage_also_resealed(tmp_path, field):
    graph = (
        Graph(tmp_path / "run")
        .alter("task-a:score-row", lambda value: value.update({field: "unexpected"}))
        .build()
    )
    _error(graph.load)


@pytest.mark.parametrize("change", ["missing", "duplicate", "unknown"])
def test_exact_task_roster(tmp_path, change):
    def bad(value):
        if change == "missing":
            value["rows"] = []
        elif change == "duplicate":
            value["rows"].append(copy.deepcopy(value["rows"][0]))
        else:
            value["rows"][0]["id"] = "undeclared"

    _error(Graph(tmp_path / "run").alter("report", bad).build().load)


@pytest.mark.parametrize("stage", ["prepare", "search", "predict", "score"])
def test_global_rows_must_equal_sealed_stage(tmp_path, stage):
    graph = (
        Graph(tmp_path / "run")
        .alter(stage + ":task-a", lambda value: value.update(id="wrong-stage-id"))
        .build()
    )
    _error(graph.load)


@pytest.mark.parametrize(
    "path", ["../task-b/selection.json", "/tmp/PRIVATE_SENTINEL", "tasks/task-b/selection.json"]
)
def test_task_reference_scope_refuses_cross_task(tmp_path, path):
    def bad(value):
        value["selection"]["path"] = path

    graph = (
        Graph(tmp_path / "run", task_ids=("task-a", "task-b"))
        .alter("task-a:search-row", bad)
        .build()
    )
    _error(graph.load)


@pytest.mark.parametrize("mode", ["fixed", "bayesian"])
def test_mode_specific_cell_root_shape(tmp_path, mode):
    def bad(value):
        for label in ("baseline", "selected"):
            path = value[label]["reports"][0]["path"]
            value[label]["reports"][0]["path"] = (
                path.replace("confirmation/cells/", "confirmation/")
                if mode == "fixed"
                else path.replace("confirmation/", "confirmation/cells/")
            )

    _error(Graph(tmp_path / "run", mode).alter("task-a:score-row", bad).build().load)


def test_prediction_cell_coverage_is_exact(tmp_path):
    def missing(value):
        value["predictions"].pop()

    graph = Graph(tmp_path / "run", "bayesian").alter("task-a:predict-row", missing).build()
    _error(graph.load)


@pytest.mark.parametrize(
    "leaf",
    [
        "plan.lock.json",
        "predict-seal.json",
        "calibration-seal.json",
        "evaluation-metrics.json",
        "generate-seal.json",
    ],
)
def test_required_nested_chain_missing_is_not_ignored(tmp_path, leaf):
    graph = Graph(tmp_path / "run").build()
    (graph.cell_root() / leaf).unlink()
    _error(graph.load)


def test_runner_prediction_plan_binding_resealed(tmp_path):
    location = "task-a:confirmation:candidate-0:predict"

    def bad(value):
        value["plan"]["sha256"] = "0" * 64

    _error(Graph(tmp_path / "run").alter(location, bad).build().load)


def test_receipt_outputs_cannot_dangle_even_if_seals_match(tmp_path):
    location = "task-a:confirmation:candidate-0:predict-receipt"

    def bad(value):
        value["outputs"][0]["path"] = "tasks/missing/prediction.json"

    _error(Graph(tmp_path / "run").alter(location, bad).build().load)


def test_snapshot_bytes_are_checked_without_loading_current_source(tmp_path):
    graph = Graph(tmp_path / "run", history=True).build()
    source = graph.cell_root() / "source_snapshot/historical.py"
    source.write_bytes(b"# changed historical fixture bytes\n")
    _error(graph.load)


def test_full_truth_is_hashed_as_opaque_and_export_does_not_open_it(tmp_path, monkeypatch):
    graph = Graph(tmp_path / "run").build()
    full = graph.load().as_dict()
    truth_entries = [entry for entry in full["references"] if entry["role"] == "truth"]
    assert truth_entries and all(
        entry["verification_status"] != "reference_only" for entry in truth_entries
    )
    truth_path = graph.cell_root() / "episodes/evaluation-0/truth.json"
    truth_path.unlink()  # Missing declared truth is tolerated only for the export purpose.
    original = os.open

    def guarded(path, *args, **kwargs):
        assert os.fspath(path) != "truth.json", "declared truth opened in report_export"
        return original(path, *args, **kwargs)

    monkeypatch.setattr(os, "open", guarded)
    exported = graph.load(purpose="report_export").as_dict()
    entries = [entry for entry in exported["references"] if entry["role"] == "truth"]
    assert entries and all(entry["verification_status"] == "reference_only" for entry in entries)
    assert exported["verification_scope"] != full["verification_scope"]


@pytest.mark.parametrize("purpose", ["campaign_full", "report_export"])
def test_nontruth_prediction_chain_is_required_for_each_purpose(tmp_path, purpose):
    graph = Graph(tmp_path / "run").build()
    path = graph.cell_root() / "tasks/prediction/prediction.json"
    path.unlink()
    _error(lambda: graph.load(purpose=purpose))


def test_unknown_workflow_version_in_lock_rejected_after_rebinding(tmp_path):
    def bad(value):
        value["config"]["schema_version"] = "unknown-version"

    _error(Graph(tmp_path / "run").alter("lock", bad).build().load)


def test_export_is_detached_scoped_and_only_writes_new_view(tmp_path):
    graph = Graph(tmp_path / "run").build()
    before = _tree(graph.root)
    view = graph.load()
    output = tmp_path / "export"
    ref = cross_report.export_view(view, output=output)
    assert ref == _ref("view.json", (output / "view.json").read_bytes())
    assert list(_tree(output)) == ["view.json"]
    assert _read(output, "view.json") == view.as_dict()
    assert _tree(graph.root) == before


@pytest.mark.parametrize(
    "destination", ["inside", "ancestor", "existing", "symlink", "symlink-parent"]
)
def test_export_rejects_overlap_and_existing_paths_without_source_changes(tmp_path, destination):
    graph = Graph(tmp_path / "container/run").build()
    view = graph.load()
    before = _tree(graph.root)
    if destination == "inside":
        output = graph.root / "export"
    elif destination == "ancestor":
        output = graph.root.parent
    elif destination == "existing":
        output = tmp_path / "existing"
        output.mkdir()
        (output / "sentinel").write_text("keep")
    else:
        actual = tmp_path / "actual"
        actual.mkdir()
        link = tmp_path / "link"
        link.symlink_to(actual, target_is_directory=True)
        output = link if destination == "symlink" else link / "new"
    _error(lambda: cross_report.export_view(view, output=output))
    assert _tree(graph.root) == before
    if destination == "inside":
        assert not output.exists()
    if destination == "existing":
        assert (output / "sentinel").read_text() == "keep"


def test_reader_one_capture_cache_is_detached_and_conflicting_ref_rejected(tmp_path, monkeypatch):
    root = tmp_path / "reader"
    root.mkdir()
    ref = _put(root, "document.json", {"nested": [1, 2]})
    reader = report_readers.ReportReader(root)
    assert reader.root == root.absolute()
    original = os.open
    captured = []

    def counted(path, *args, **kwargs):
        if os.fspath(path) == "document.json":
            captured.append(path)
        return original(path, *args, **kwargs)

    monkeypatch.setattr(os, "open", counted)
    first = reader.read_json(ref)
    first["nested"].clear()
    (root / "document.json").write_text('{"changed":true}')
    assert reader.read_json(ref) == {"nested": [1, 2]}
    assert len(captured) == 1
    assert reader.reference("document.json") == ref
    _error(lambda: reader.read_json({**ref, "sha256": "0" * 64}))
    assert len(captured) == 1
    evidence = reader.evidence()
    evidence.clear()
    assert reader.evidence()


def test_reader_same_relative_names_in_two_tasks_have_distinct_cache(tmp_path):
    root = tmp_path / "reader"
    first = _put(root, "tasks/a/item.json", {"task": "a"})
    second = _put(root, "tasks/b/item.json", {"task": "b"})
    reader = report_readers.ReportReader(root)
    for name, ref in (("a", first), ("b", second)):
        scope = report_readers.ReportScope(kind="task", prefix="tasks/" + name, task_id=name)
        local = {**ref, "path": "item.json"}
        assert reader.read_json(local, scope=scope) == {"task": name}
        assert reader.reference("item.json", scope=scope) == local
    entries = reader.evidence()
    assert {entry["global_ref"]["path"] for entry in entries} == {
        "tasks/a/item.json",
        "tasks/b/item.json",
    }


@pytest.mark.parametrize(
    "path",
    ["", ".", "..", "../outside.json", "/PRIVATE_SENTINEL.json", "a/../b", "a//b", "a/./b", "a\\b"],
)
def test_reader_path_grammar_is_checked_before_open(tmp_path, monkeypatch, path):
    root = tmp_path / "reader"
    root.mkdir()
    reader = report_readers.ReportReader(root)

    def no_open(*args, **kwargs):
        pytest.fail("invalid reference attempted filesystem read")

    monkeypatch.setattr(os, "open", no_open)
    _error(lambda: reader.read_json({"path": path, "sha256": "0" * 64, "bytes": 0}))


@pytest.mark.parametrize(
    "payload,code",
    [
        (b'{"a":1,"a":2}', "duplicate_json_key"),
        (b'{"a":NaN}', "nonfinite_json"),
        (b'{"a":Infinity}', "nonfinite_json"),
        (b'{"a":1e999}', "nonfinite_json"),
        (b'{"PRIVATE_SENTINEL":', None),
    ],
)
def test_reader_strict_json_uses_exact_verified_bytes(tmp_path, payload, code):
    root = tmp_path / "reader"
    ref = _put(root, "document.json", payload, raw=True)
    reader = report_readers.ReportReader(root)
    _error(lambda: reader.read_json(ref), code)


def test_reader_unknown_explicit_version_rejected(tmp_path):
    root = tmp_path / "reader"
    ref = _put(root, "document.json", {"schema_version": "unexpected"})
    _error(lambda: report_readers.ReportReader(root).read_json(ref, versions={"known"}))


@pytest.mark.parametrize(
    "field,replacement,code", [("bytes", 0, "size_mismatch"), ("sha256", "0" * 64, "hash_mismatch")]
)
def test_reader_checks_size_and_hash(tmp_path, field, replacement, code):
    root = tmp_path / "reader"
    ref = _put(root, "document.json", {"a": 1})
    _error(lambda: report_readers.ReportReader(root).read_json({**ref, field: replacement}), code)


@pytest.mark.parametrize("placement", ["file", "directory", "root", "root-ancestor"])
def test_reader_no_symlink_component(tmp_path, placement):
    real = tmp_path / "real"
    ref = _put(real, "directory/document.json", {"a": 1})
    if placement == "file":
        (real / "directory/link.json").symlink_to(real / ref["path"])
        root, ref = real, {**ref, "path": "directory/link.json"}
    elif placement == "directory":
        (real / "linked").symlink_to(real / "directory", target_is_directory=True)
        root, ref = real, {**ref, "path": "linked/document.json"}
    else:
        link = tmp_path / "link"
        link.symlink_to(real, target_is_directory=True)
        root = link if placement == "root" else link / "directory"
        if placement == "root-ancestor":
            ref = {**ref, "path": "document.json"}
    _error(lambda: report_readers.ReportReader(root).read_json(ref))


@contextmanager
def _deadline(seconds=2):
    def expired(*_):
        raise TimeoutError("FIFO read blocked")

    old = signal.signal(signal.SIGALRM, expired)
    signal.setitimer(signal.ITIMER_REAL, seconds)
    try:
        yield
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, old)


def test_reader_fifo_is_rejected_without_blocking(tmp_path):
    root = tmp_path / "reader"
    root.mkdir()
    os.mkfifo(root / "document.json")
    with _deadline():
        _error(
            lambda: report_readers.ReportReader(root).read_json(
                {"path": "document.json", "sha256": hashlib.sha256(b"").hexdigest(), "bytes": 0}
            ),
            "not_regular_file",
        )


def test_reader_reference_is_cache_only(tmp_path, monkeypatch):
    root = tmp_path / "reader"
    ref = _put(root, "document.json", {"a": 1})
    reader = report_readers.ReportReader(root)

    def no_open(*args, **kwargs):
        pytest.fail("cache-only reference attempted filesystem read")

    monkeypatch.setattr(os, "open", no_open)
    _error(lambda: reader.reference(ref["path"]))


@pytest.mark.parametrize("order", ["truth-first", "metadata-first"])
def test_reader_truth_alias_never_acquires_metadata_authority(tmp_path, order):
    root = tmp_path / "reader"
    ref = _put(root, "payload.json", {"labels": [1, 0]})
    reader = report_readers.ReportReader(root, purpose="report_export")
    if order == "truth-first":
        reader.preserve_reference(ref, role="truth", reason="declared_truth_not_opened")
        _error(lambda: reader.read_json(ref, role="metadata"))
    else:
        reader.read_json(ref)
        _error(
            lambda: reader.preserve_reference(ref, role="truth", reason="declared_truth_not_opened")
        )


def test_reader_external_source_is_reference_only_no_io(tmp_path, monkeypatch):
    root = tmp_path / "reader"
    root.mkdir()
    reader = report_readers.ReportReader(root)
    ref = _ref("missing.csv", b"not retained")

    def no_open(*args, **kwargs):
        pytest.fail("provenance-only reference attempted filesystem read")

    monkeypatch.setattr(os, "open", no_open)
    entry = reader.preserve_reference(
        ref, role="external_dataset", reason="external_input_not_reverified"
    )
    assert entry["verification_status"] == "reference_only"
    assert entry["reason"] == "external_input_not_reverified"


def test_reader_opaque_hashes_without_json_parse(tmp_path):
    root = tmp_path / "reader"
    ref = _put(root, "binary.bin", b"\xffPRIVATE_SENTINEL\x00", raw=True)
    entry = report_readers.ReportReader(root).verify_opaque(ref)
    assert entry["verification_status"] != "reference_only"
    assert entry["ref"] == ref


def test_reader_seal_external_expectation_is_separate_from_local_anchor(tmp_path):
    root = tmp_path / "reader"
    old = _seal(root, "sealed.json", {"value": 1})
    current = _seal(root, "sealed.json", {"value": 2})
    reader = report_readers.ReportReader(root)
    ref, payload = reader.read_seal("sealed.json")
    assert ref == current and payload == {"value": 2}
    assert not any(entry["externally_expected"] for entry in reader.evidence())
    _error(
        lambda: report_readers.ReportReader(root).read_seal("sealed.json", expected=old),
        "external_seal_mismatch",
    )
    externally_bound = report_readers.ReportReader(root)
    externally_bound.read_seal("sealed.json", expected=current)
    assert any(entry["externally_expected"] for entry in externally_bound.evidence())


@pytest.mark.parametrize(
    "location,field",
    [
        ("task-a:confirmation:candidate-0:calibration", "prediction_seal"),
        ("task-a:confirmation:candidate-0:report", "plan"),
        ("task-a:confirmation:candidate-0:report", "prediction_seal"),
        ("task-a:confirmation:candidate-0:report", "calibration_seal"),
    ],
)
def test_cell_required_bindings_are_verified_after_ancestor_resealing(tmp_path, location, field):
    def bad(value):
        value[field]["sha256"] = "0" * 64

    _error(Graph(tmp_path / "run").alter(location, bad).build().load)


@pytest.mark.parametrize(
    "location", ["task-a:bo-prepared", "task-a:bo-proposal-0", "task-a:bo-search"]
)
def test_bo_chain_search_binding_is_checked(tmp_path, location):
    def bad(value):
        value["search_sha256"] = "0" * 64

    _error(Graph(tmp_path / "run", "bayesian").alter(location, bad).build().load)


def test_bo_selected_parameters_agree_with_confirmation_records(tmp_path):
    def bad(value):
        value["selected"]["parameters"] = [999]

    _error(Graph(tmp_path / "run", "bayesian").alter("task-a:score-row", bad).build().load)


@pytest.mark.parametrize(
    "ref",
    [
        {"path": "a", "sha256": "0" * 64, "bytes": True},
        {"path": "a", "sha256": "0" * 64, "bytes": -1},
        {"path": "a", "sha256": "A" * 64, "bytes": 0},
        {"path": "a", "sha256": "0" * 63, "bytes": 0},
        {"path": "a", "sha256": "0" * 64, "bytes": 0, "extra": 1},
        {"path": "a", "sha256": "0" * 64},
        1,
    ],
)
def test_reader_reference_shape_rejected_without_filesystem_io(tmp_path, monkeypatch, ref):
    root = tmp_path / "reader"
    root.mkdir()
    reader = report_readers.ReportReader(root)

    def no_open(*args, **kwargs):
        pytest.fail("malformed ref attempted filesystem read")

    monkeypatch.setattr(os, "open", no_open)
    _error(lambda: reader.read_json(ref), "invalid_reference")


def test_reader_declared_nonlexical_truth_stays_unopened_across_roles(tmp_path, monkeypatch):
    root = tmp_path / "reader"
    root.mkdir()
    ref = _ref("private/hidden.json", b"PRIVATE_SENTINEL unavailable truth")
    reader = report_readers.ReportReader(root, purpose="report_export")
    reader.preserve_reference(ref, role="truth", reason="declared_truth_not_opened")

    def forbidden_capture(*args, **kwargs):
        pytest.fail("declared nonlexical truth reached verified_bytes_once")

    monkeypatch.setattr(report_readers.store, "verified_bytes_once", forbidden_capture)
    retained = reader.verify_opaque(ref, role="native_chain_leaf")
    assert retained["verification_status"] == "reference_only"
    assert retained["ref"] == ref
    for role in ("metadata", "truth", "targets", "labels"):
        _error(lambda: reader.read_json(ref, role=role))
    _error(lambda: reader.read_bytes(ref))
    retained_again = reader.verify_opaque(ref, role="truth")
    assert retained_again["verification_status"] == "reference_only"
    assert all(entry["verification_status"] == "reference_only" for entry in reader.evidence())


@pytest.mark.parametrize("truth_role", ["truth", "targets", "labels"])
def test_reader_captured_metadata_cannot_be_reclassified_as_unopened_truth(
    tmp_path, monkeypatch, truth_role
):
    root = tmp_path / "reader"
    payload = {"labels": [1, 0]}
    ref = _put(root, "private/hidden.json", payload)
    reader = report_readers.ReportReader(root, purpose="report_export")
    assert reader.read_json(ref) == payload

    def forbidden_capture(*args, **kwargs):
        pytest.fail("cached metadata was reopened during role contradiction check")

    monkeypatch.setattr(report_readers.store, "verified_bytes_once", forbidden_capture)
    _error(
        lambda: reader.preserve_reference(ref, role=truth_role, reason="declared_truth_not_opened")
    )
    _error(lambda: reader.read_json(ref))
    _error(lambda: reader.read_bytes(ref))
    _error(lambda: reader.verify_opaque(ref, role="native_chain_leaf"))
    _error(reader.documents)
    summary = reader.verification_summary()
    assert summary["status"] == "invalid"
    assert summary["truth_byte_reads"] == 1 and summary["truth_json_parses"] == 1
    entries = reader.evidence()
    assert entries and all(entry["role_conflict"] for entry in entries)
    assert all(entry["verification_status"] != "reference_only" for entry in entries)


def test_task_identity_truth_does_not_change_native_stage_role(tmp_path):
    graph = Graph(tmp_path / "run", task_ids=("truth",)).build()
    result = graph.load(purpose="report_export").as_dict()
    assert result["tasks"][0]["id"] == "truth"
    assert result["verification_scope"]["truth_byte_reads"] == 0


def test_required_source_named_labels_is_opaque_verified_for_export(tmp_path):
    root = tmp_path / "reader"
    ref = _put(
        root, "source_snapshot/labels.py", b"# source bytes, not evaluator truth\n", raw=True
    )
    reader = report_readers.ReportReader(root, purpose="report_export")
    entry = reader.verify_opaque(ref, role="source_snapshot")
    assert entry["verification_status"] == "hash_verified_opaque"
    assert reader.verification_summary()["truth_byte_reads"] == 0
    _error(lambda: reader.read_json(ref))


def test_oversized_local_anchor_refused_before_payload_or_parse(tmp_path):
    root = tmp_path / "reader"
    _put(root, "sample.json.anchor.json", b" " * 65537, raw=True)
    _error(
        lambda: report_readers.ReportReader(root).read_seal("sample.json"),
        "local_pointer_too_large",
    )


@pytest.mark.parametrize("mode", ["fixed", "bayesian"])
@pytest.mark.parametrize(
    "change", ["method", "base", "parameter", "partition_seed", "processing_seed"]
)
def test_self_consistent_cell_cannot_replace_declared_contract(tmp_path, mode, change):
    def wrong_config(config):
        if change == "method":
            config["attack"]["params"]["methods"][0]["method"] = "different_method"
        elif change == "base":
            config["dataset"] = {"adapter": "csv", "params": {"train": "missing.csv"}}
        elif change == "parameter":
            config["attack"]["params"]["methods"][0]["parameters"]["k"] = 999
        elif change == "partition_seed":
            config["partition_seed"] = 999
        else:
            config["processing_seed"] = 999

    # Hash/path and every descendant seal are constructed from the altered config.
    # Only the externally anchored campaign declaration remains the original.
    graph = (
        Graph(tmp_path / "run", mode)
        .alter("task-a:confirmation:candidate-0:cell-contract", wrong_config)
        .build()
    )
    _error(graph.load, "cell_contract_mismatch")


@pytest.mark.parametrize("index", [-1, 3, True])
def test_self_consistent_bo_selection_candidate_is_in_declared_range(tmp_path, index):
    def wrong_selection(value):
        value["selected_candidate"] = index
        value["confirmation_candidates"] = [0, index]

    graph = Graph(tmp_path / "run", "bayesian").alter("task-a:selection", wrong_selection).build()
    _error(graph.load, "candidate_index_out_of_range")


def test_bo_trial_values_cannot_redefine_declared_candidate(tmp_path):
    def wrong_values(value):
        value["values"] = [999]

    # The observation, search trials and task report trials all agree locally.
    graph = Graph(tmp_path / "run", "bayesian").alter("task-a:bo-measured-1", wrong_values).build()
    _error(graph.load, "candidate_contract_mismatch")


def test_bo_confirmation_values_cannot_redefine_declared_candidate(tmp_path):
    def wrong_report(value):
        value["confirmation"]["1"]["values"] = [999]

    def wrong_row(value):
        value["selected"]["parameters"] = [999]

    graph = (
        Graph(tmp_path / "run", "bayesian")
        .alter("task-a:bo-report", wrong_report)
        .alter("task-a:score-row", wrong_row)
        .build()
    )
    _error(graph.load, "candidate_contract_mismatch")


@pytest.mark.parametrize("mode", ["fixed", "bayesian"])
def test_prediction_record_cannot_substitute_another_verified_release(tmp_path, mode):
    def substitute(value):
        value["release"] = _ref("tasks/release/other-release.json", _bytes([{"x": 1}]))

    # The prediction receipt's inputs/records and predict seal agree on this
    # existing alternate release. The generation seal still declares the first.
    graph = (
        Graph(tmp_path / "run", mode)
        .alter("task-a:confirmation:candidate-0:predicted-record", substitute)
        .build()
    )
    _error(graph.load, "generation_prediction_mismatch")


@pytest.mark.parametrize("stage", ["generate", "predict"])
def test_receipt_outputs_must_include_its_record_payload(tmp_path, stage):
    graph = (
        Graph(tmp_path / "run")
        .alter(
            "task-a:confirmation:candidate-0:" + stage + "-receipt",
            lambda value: value.update(outputs=[]),
        )
        .build()
    )
    _error(graph.load, "receipt_output_record_mismatch")


def test_prediction_receipt_input_release_must_match_its_record(tmp_path):
    def wrong_input(value):
        # The background is a valid, verified, locally scoped reference.
        value["inputs"][1] = copy.deepcopy(value["inputs"][2])

    graph = (
        Graph(tmp_path / "run")
        .alter("task-a:confirmation:candidate-0:predict-receipt", wrong_input)
        .build()
    )
    _error(graph.load, "receipt_release_mismatch")


@pytest.mark.parametrize("alias", ["root", "ancestor"])
def test_shared_export_source_root_alias_cannot_disguise_input_overlap(tmp_path, alias):
    source = tmp_path / "real" / "run"
    _put(source, "sentinel.json", {"keep": True})
    before = _tree(source)
    link = tmp_path / "alias"
    link.symlink_to(source if alias == "root" else source.parent, target_is_directory=True)
    declared = link if alias == "root" else link / "run"
    output = source / "new-export"
    _error(
        lambda: report_readers.write_new_export(
            {"value": "private"}, source_roots=(declared,), output=output
        ),
        "unsafe_source_root",
    )
    assert _tree(source) == before
    assert not output.exists()


@pytest.mark.parametrize(
    "role",
    [
        "opaque",
        "source_snapshot",
        "episode_data",
        "input_preparation",
        "receipt_input",
        "receipt_output",
        "release",
        "prediction",
        "native_chain_leaf",
    ],
)
def test_opaque_only_role_cannot_authorize_json_parsing(tmp_path, monkeypatch, role):
    root = tmp_path / "reader"
    root.mkdir()
    ref = _ref("truth.json", _bytes({"labels": [1, 0]}))
    reader = report_readers.ReportReader(root, purpose="report_export")

    def forbidden_capture(*args, **kwargs):
        pytest.fail("opaque-only role attempted artifact capture for JSON parsing")

    monkeypatch.setattr(report_readers.store, "verified_bytes_once", forbidden_capture)
    _error(lambda: reader.read_json(ref, role=role), "opaque_role_not_metadata")
    assert reader.verification_summary()["payloads_read"] == 0


# F06-W02: consumer-only additions to the immutable accepted W01 fixture source.
def _w02_export(
    graph,
    output,
    monkeypatch,
    *,
    purpose,
    expected_code=None,
    root=None,
    other_roots=(),
    mutate_view=None,
):
    """Exercise load then export; preserve every monitored source on all exits."""
    roots = (graph.root, *other_roots)
    before = [(source, _tree(source)) for source in roots]
    assert not output.exists()
    original_capture = artifacts.verified_bytes_once

    def capture_without_truth(source_root, reference):
        assert Path(reference["path"]).name != "truth.json", "report_export opened truth"
        return original_capture(source_root, reference)

    try:
        with monkeypatch.context() as scoped_patch:
            if purpose == "report_export":
                scoped_patch.setattr(artifacts, "verified_bytes_once", capture_without_truth)

            def consume():
                view = cross_report.load_campaign_report(
                    graph.root if root is None else root,
                    campaign_anchor=graph.anchor,
                    purpose=purpose,
                )
                if mutate_view is not None:
                    changed = view.as_dict()
                    mutate_view(changed)
                    view = cross_report.CampaignReport(graph.root, changed)
                exported = cross_report.export_view(view, output=output)
                return view, exported

            if expected_code is None:
                view, exported = consume()
                content = view.as_dict()
                assert output.is_dir()
                assert _read(output, "view.json") == content
                assert exported == _ref("view.json", (output / "view.json").read_bytes())
                if purpose == "report_export":
                    assert content["verification_scope"]["truth_byte_reads"] == 0
                return view, exported
            with pytest.raises(report_readers.ReportReadError) as caught:
                consume()
            assert caught.value.code == expected_code
            assert caught.value.details == {"status": "invalid", "code": expected_code}
            assert str(caught.value) == expected_code
    finally:
        for source, snapshot in before:
            assert _tree(source) == snapshot
        if expected_code is not None:
            assert not output.exists()


def _w02_distinct_scoped_plans(root, mode="fixed"):
    graph = Graph(root, mode=mode, task_ids=("task-a", "task-b"))

    def task_b_environment(plan):
        plan["environment"]["python"] = "fixture-task-b"

    for role in ("development", "confirmation"):
        graph.alter(f"task-b:{role}:candidate-0:plan", task_b_environment)
    return graph.build()


def _w02_deferred_graph(root, rows):
    def lock_rows(lock):
        lock["config"]["deferred"] = copy.deepcopy(rows)

    def report_rows(report):
        report["deferred"] = copy.deepcopy(rows)

    return Graph(root).alter("lock", lock_rows).alter("report", report_rows).build()


@pytest.mark.parametrize("purpose", ["campaign_full", "report_export"])
@pytest.mark.parametrize("mode", ["fixed", "bayesian"])
def test_w02_distinct_plan_bytes_same_task_relative_path(tmp_path, monkeypatch, purpose, mode):
    graph = _w02_distinct_scoped_plans(tmp_path / "run", mode)
    first = graph.cell_root("task-a") / "plan.lock.json"
    second = graph.cell_root("task-b") / "plan.lock.json"
    first_relative = first.relative_to(graph.root / "tasks/task-a").as_posix()
    second_relative = second.relative_to(graph.root / "tasks/task-b").as_posix()
    assert first_relative == second_relative
    assert first.read_bytes() != second.read_bytes()
    assert (
        _read(first.parent, first.name)["environment"]["python"]
        != _read(second.parent, second.name)["environment"]["python"]
    )
    view, exported = _w02_export(graph, tmp_path / "export", monkeypatch, purpose=purpose)
    content = view.as_dict()
    plans = {
        entry["task_id"]: entry
        for entry in content["references"]
        if entry["scope"] == "cell"
        and entry["ref"]["path"] == "plan.lock.json"
        and "/confirmation/" in entry["scope_root"]
        and entry["cell_id"] == graph.cells[("task-a", "confirmation", 0)]["cell_id"]
    }
    assert set(plans) == {"task-a", "task-b"}
    assert plans["task-a"]["cell_id"] == plans["task-b"]["cell_id"]
    assert plans["task-a"]["ref"]["sha256"] != plans["task-b"]["ref"]["sha256"]
    for task_id, path in (("task-a", first), ("task-b", second)):
        entry = plans[task_id]
        assert entry["scope_root"].startswith(f"tasks/{task_id}/confirmation/")
        assert entry["global_ref"] == _ref(
            path.relative_to(graph.root).as_posix(), path.read_bytes()
        )
    for task_id, path, expected_python in (
        ("task-a", first, "fixture"),
        ("task-b", second, "fixture-task-b"),
    ):
        expected_scope = {
            "scope": "cell",
            "scope_root": path.parent.relative_to(graph.root).as_posix(),
            "task_id": task_id,
            "cell_id": graph.cells[(task_id, "confirmation", 0)]["cell_id"],
        }
        document = next(
            value
            for value in content["documents"]
            if value["source"]["task_id"] == task_id
            and value["source"]["scope"] == "cell"
            and value["source"]["ref"]["path"] == "plan.lock.json"
            and value["source"]["scope_root"] == expected_scope["scope_root"]
        )
        assert document["source"] == {
            **expected_scope,
            "ref": _ref("plan.lock.json", path.read_bytes()),
        }
        assert document["value_scope"] == expected_scope
        assert document["value"]["environment"]["python"] == expected_python
    metrics_documents = [
        value
        for value in content["documents"]
        if Path(value["source"]["ref"]["path"]).name == "evaluation-metrics.json"
    ]
    assert metrics_documents
    assert all(isinstance(document["value"], list) for document in metrics_documents)
    # These mixed source/payload scopes are actually emitted by the native loader.
    stage_documents = [
        value
        for value in content["documents"]
        if value["source"]["ref"]["path"].startswith("stages/")
    ]
    assert len(stage_documents) == 8
    for document in stage_documents:
        source = document["source"]
        task_id = Path(source["ref"]["path"]).stem
        assert source["scope"] == "campaign" and source["scope_root"] == "."
        assert source["task_id"] is None and source["cell_id"] is None
        assert document["value_scope"] == {
            "scope": "task",
            "scope_root": f"tasks/{task_id}",
            "task_id": task_id,
            "cell_id": None,
        }
        assert document["value"]["id"] == task_id
    external = [entry for entry in content["references"] if entry["scope"] == "external_provenance"]
    assert external
    assert all(
        entry["scope_root"] is None
        and entry["global_ref"] is None
        and entry["verification_status"] == "reference_only"
        for entry in external
    )
    assert exported == _ref("view.json", (tmp_path / "export/view.json").read_bytes())
    assert _read(tmp_path / "export", "view.json") == content
    if purpose == "report_export":
        assert content["verification_scope"]["truth_byte_reads"] == 0
        assert all(
            entry["verification_status"] == "reference_only"
            for entry in content["references"]
            if entry["role"] == "truth"
        )


@pytest.mark.parametrize("purpose", ["campaign_full", "report_export"])
@pytest.mark.parametrize(
    "duplicate,code",
    [("id", "invalid_task_identity"), ("condition", "duplicate_task_condition")],
)
def test_w02_duplicate_task_identity_or_condition(tmp_path, monkeypatch, purpose, duplicate, code):
    def duplicate_lock(lock):
        first, second = lock["config"]["tasks"]
        if duplicate == "id":
            second["id"] = first["id"]
        else:
            for field in ("dataset", "release", "method"):
                second[field] = first[field]

    graph = Graph(tmp_path / "run", task_ids=("task-a", "task-b"))
    graph.alter("lock", duplicate_lock).build()
    _w02_export(graph, tmp_path / "export", monkeypatch, purpose=purpose, expected_code=code)


@pytest.mark.parametrize("purpose", ["campaign_full", "report_export"])
@pytest.mark.parametrize("duplicate", ["deferred", "active_task"])
def test_w02_hash_valid_coordinated_deferred_duplicate(tmp_path, monkeypatch, purpose, duplicate):
    row = {
        "id": "future-task",
        "reason": "input metadata unavailable",
        "next_execution_condition": "source metadata supplied",
    }
    if duplicate == "deferred":
        rows = [row, copy.deepcopy(row)]
    else:
        rows = [{**row, "id": "task-a"}]
    graph = _w02_deferred_graph(tmp_path / "run", rows)
    assert _read(graph.root, "campaign.lock.json")["config"]["deferred"] == rows
    assert _read(graph.root, "report.json")["deferred"] == rows
    _w02_export(
        graph,
        tmp_path / "export",
        monkeypatch,
        purpose=purpose,
        expected_code="invalid_deferred_identity",
    )


@pytest.mark.parametrize("purpose", ["campaign_full", "report_export"])
@pytest.mark.parametrize("defect", ["missing_field", "extra_field", "empty_value", "wrong_type"])
def test_w02_hash_valid_coordinated_deferred_contract(tmp_path, monkeypatch, purpose, defect):
    row = {
        "id": "future-task",
        "reason": "input metadata unavailable",
        "next_execution_condition": "source metadata supplied",
    }
    if defect == "missing_field":
        del row["next_execution_condition"]
    elif defect == "extra_field":
        row["unexpected"] = "metadata"
    elif defect == "empty_value":
        row["reason"] = ""
    else:
        row["next_execution_condition"] = 1
    graph = _w02_deferred_graph(tmp_path / "run", [row])
    assert _read(graph.root, "campaign.lock.json")["config"]["deferred"] == [row]
    assert _read(graph.root, "report.json")["deferred"] == [row]
    _w02_export(
        graph,
        tmp_path / "export",
        monkeypatch,
        purpose=purpose,
        expected_code="invalid_deferred_contract",
    )


@pytest.mark.parametrize("purpose", ["campaign_full", "report_export"])
def test_w02_native_deferred_identifier_is_not_a_path_rule(tmp_path, monkeypatch, purpose):
    row = {
        "id": "future method / metadata",
        "reason": "input metadata unavailable",
        "next_execution_condition": "source metadata supplied",
    }
    graph = _w02_deferred_graph(tmp_path / "run", [row])
    view, _ = _w02_export(graph, tmp_path / "export", monkeypatch, purpose=purpose)
    documents = view.as_dict()["documents"]
    report = next(
        document for document in documents if document["source"]["ref"]["path"] == "report.json"
    )
    assert report["value"]["deferred"] == [row]


@pytest.mark.parametrize("purpose", ["campaign_full", "report_export"])
@pytest.mark.parametrize(
    "path,code",
    [
        ("../task-b/selection.json", "unsafe_reference"),
        ("/PRIVATE_SENTINEL/selection.json", "unsafe_reference"),
        ("tasks/task-b/selection.json", "unsupported_selection_path"),
    ],
)
def test_w02_bad_task_reference_never_exports(tmp_path, monkeypatch, purpose, path, code):
    def foreign_selection(row):
        row["selection"]["path"] = path

    graph = Graph(tmp_path / "run", task_ids=("task-a", "task-b"))
    graph.alter("task-a:search-row", foreign_selection).build()
    if path == "tasks/task-b/selection.json":
        foreign = graph.root / path
        declaration = _read(graph.root, "selections.json")["tasks"][0]["selection"]
        assert declaration["sha256"] == _ref(path, foreign.read_bytes())["sha256"]
        assert declaration["bytes"] == foreign.stat().st_size
    _w02_export(graph, tmp_path / "export", monkeypatch, purpose=purpose, expected_code=code)


@pytest.mark.parametrize("purpose", ["campaign_full", "report_export"])
def test_w02_hash_valid_task_scope_contradiction(tmp_path, monkeypatch, purpose):
    def wrong_task_root(row):
        row["artifact_root"] = "tasks/task-b"

    graph = Graph(tmp_path / "run", task_ids=("task-a", "task-b"))
    graph.alter("task-a:prepared-row", wrong_task_root).build()
    prepared = _read(graph.root, "prepared.json")
    assert prepared["tasks"][0] == _read(graph.root, "stages/prepare/task-a.json")
    assert prepared["tasks"][0]["id"] == "task-a"
    assert prepared["tasks"][0]["artifact_root"] == "tasks/task-b"
    _w02_export(
        graph, tmp_path / "export", monkeypatch, purpose=purpose, expected_code="task_root_mismatch"
    )


@pytest.mark.parametrize("purpose", ["campaign_full", "report_export"])
def test_w02_wrong_root_same_name_and_size_does_not_satisfy_anchor(tmp_path, monkeypatch, purpose):
    graph = Graph(tmp_path / "correct", task_ids=("task-a",)).build()
    wrong = Graph(tmp_path / "wrong", task_ids=("task-z",)).build()
    correct_lock = graph.root / "campaign.lock.json"
    wrong_lock = wrong.root / "campaign.lock.json"
    assert correct_lock.name == wrong_lock.name
    assert correct_lock.stat().st_size == wrong_lock.stat().st_size
    assert correct_lock.read_bytes() != wrong_lock.read_bytes()
    # Both independently anchored roots must succeed before the crossed request.
    correct_view, _ = _w02_export(graph, tmp_path / "correct-export", monkeypatch, purpose=purpose)
    wrong_view, _ = _w02_export(wrong, tmp_path / "wrong-export", monkeypatch, purpose=purpose)
    assert correct_view.as_dict()["campaign_sha256"] == graph.anchor["sha256"]
    assert wrong_view.as_dict()["campaign_sha256"] == wrong.anchor["sha256"]
    assert correct_view.as_dict()["tasks"][0]["id"] == "task-a"
    assert wrong_view.as_dict()["tasks"][0]["id"] == "task-z"
    _w02_export(
        graph,
        tmp_path / "export",
        monkeypatch,
        purpose=purpose,
        root=wrong.root,
        other_roots=(wrong.root,),
        expected_code="hash_mismatch",
    )


@pytest.mark.parametrize("purpose", ["campaign_full", "report_export"])
def test_w02_parent_symlink_is_refused_without_source_changes(tmp_path, monkeypatch, purpose):
    graph = Graph(tmp_path / "real/run").build()
    parent_alias = tmp_path / "alias"
    parent_alias.symlink_to(graph.root.parent, target_is_directory=True)
    target = parent_alias.readlink()
    _w02_export(
        graph,
        tmp_path / "export",
        monkeypatch,
        purpose=purpose,
        root=parent_alias / "run",
        expected_code="unreadable_or_unsafe_reference",
    )
    assert parent_alias.is_symlink() and parent_alias.readlink() == target


@pytest.mark.parametrize(
    "contradiction,code",
    [
        ("existing_task", "cell_scope_mismatch"),
        ("task_wrapper", "task_scope_mismatch"),
        ("global_ref", "view_reference_scope_mismatch"),
        ("unknown_task", "unknown_task"),
        ("external_global", "invalid_external_provenance"),
        ("coherent_task_arm", "view_reference_task_mismatch"),
        ("value_scope", "cell_scope_mismatch"),
    ],
)
def test_w02_view_scope_contradiction_refuses_export(tmp_path, monkeypatch, contradiction, code):
    graph = _w02_distinct_scoped_plans(tmp_path / "run")

    def contradictory_view(content):
        if contradiction == "coherent_task_arm":
            first = next(row for row in content["tasks"] if row["id"] == "task-a")
            second = next(row for row in content["tasks"] if row["id"] == "task-b")
            first["baseline"]["reports"][0] = copy.deepcopy(second["baseline"]["reports"][0])
            assert first["baseline"]["reports"][0]["task_id"] == "task-b"
            return
        if contradiction == "value_scope":
            descriptor = next(
                document["value_scope"]
                for document in content["documents"]
                if document["value_scope"]["scope"] == "cell"
                and document["value_scope"]["task_id"] == "task-a"
            )
            assert "ref" not in descriptor
            descriptor["task_id"] = "task-b"
            return
        if contradiction == "external_global":
            entry = next(
                value for value in content["references"] if value["scope"] == "external_provenance"
            )
            entry["global_ref"] = dict(graph.anchor)
            return
        if contradiction == "task_wrapper":
            entry = next(
                value
                for value in content["references"]
                if value["scope"] == "task"
                and value["task_id"] == "task-a"
                and value["ref"]["path"] == "selection.json"
            )
            entry["task_id"] = "task-b"
            return
        entry = next(
            value
            for value in content["references"]
            if value["scope"] == "cell"
            and value["task_id"] == "task-a"
            and value["role"] == "episode_data"
            and value["ref"]["path"] == "episodes/evaluation-0/member.json"
            and "/confirmation/" in value["scope_root"]
        )
        if contradiction == "existing_task":
            entry["task_id"] = "task-b"
        elif contradiction == "global_ref":
            old_ref = dict(entry["global_ref"])
            changed_path = old_ref["path"].replace("tasks/task-a/", "tasks/task-b/", 1)
            entry["global_ref"]["path"] = changed_path
            # Both tasks have the same nontruth leaf bytes; this is not a bad digest.
            assert (
                _ref(changed_path, (graph.root / changed_path).read_bytes()) == entry["global_ref"]
            )
        else:
            entry["task_id"] = "undeclared-task"
            entry["scope_root"] = entry["scope_root"].replace(
                "tasks/task-a/", "tasks/undeclared-task/", 1
            )
            entry["global_ref"]["path"] = entry["global_ref"]["path"].replace(
                "tasks/task-a/", "tasks/undeclared-task/", 1
            )

    _w02_export(
        graph,
        tmp_path / "export",
        monkeypatch,
        purpose="report_export",
        mutate_view=contradictory_view,
        expected_code=code,
    )


def _w02_confirmation_plan_document(content, graph, task_id):
    cell = graph.cells[(task_id, "confirmation", 0)]
    return next(
        document
        for document in content["documents"]
        if document["source"]["scope"] == "cell"
        and document["source"]["task_id"] == task_id
        and document["source"]["cell_id"] == cell["cell_id"]
        and document["source"]["ref"]["path"] == "plan.lock.json"
        and "/confirmation/" in document["source"]["scope_root"]
    )


@pytest.mark.parametrize("mode", ["fixed", "bayesian"])
@pytest.mark.parametrize("purpose", ["campaign_full", "report_export"])
@pytest.mark.parametrize(
    "join,code",
    [
        ("document_value_scope", "document_scope_mismatch"),
        ("native_global_row", "view_reference_task_mismatch"),
        ("native_stage_id", "document_payload_owner_mismatch"),
    ],
)
def test_w02_typed_document_owner_joins_refuse_consistent_foreign_subtrees(
    tmp_path, monkeypatch, mode, purpose, join, code
):
    graph = _w02_distinct_scoped_plans(tmp_path / "run", mode)

    def foreign_document(content):
        if join == "document_value_scope":
            first = _w02_confirmation_plan_document(content, graph, "task-a")
            second = _w02_confirmation_plan_document(content, graph, "task-b")
            source = copy.deepcopy(first["source"])
            first["value_scope"] = copy.deepcopy(second["value_scope"])
            first["value"] = copy.deepcopy(second["value"])
            assert first["source"] == source and source["task_id"] == "task-a"
            assert first["value_scope"]["task_id"] == "task-b"
            assert first["value"]["environment"]["python"] == "fixture-task-b"
        elif join == "native_global_row":
            document = next(
                value
                for value in content["documents"]
                if value["source"]["scope"] == "campaign"
                and value["source"]["ref"]["path"] == "report.json"
            )
            source = copy.deepcopy(document["source"])
            value_scope = copy.deepcopy(document["value_scope"])
            first = next(row for row in document["value"]["rows"] if row["id"] == "task-a")
            second = next(row for row in document["value"]["rows"] if row["id"] == "task-b")
            for arm in ("baseline", "selected"):
                first[arm]["reports"] = copy.deepcopy(second[arm]["reports"])
                assert all(ref["task_id"] == "task-b" for ref in first[arm]["reports"])
            assert first["id"] == "task-a"
            assert document["source"] == source and document["value_scope"] == value_scope
        else:
            document = next(
                value
                for value in content["documents"]
                if value["source"]["scope"] == "campaign"
                and value["source"]["ref"]["path"] == "stages/score/task-a.json"
            )
            assert document["value_scope"]["task_id"] == "task-a"
            document["value"]["id"] = "task-b"

    _w02_export(
        graph,
        tmp_path / "export",
        monkeypatch,
        purpose=purpose,
        mutate_view=foreign_document,
        expected_code=code,
    )


@pytest.mark.parametrize("mode", ["fixed", "bayesian"])
@pytest.mark.parametrize("purpose", ["campaign_full", "report_export"])
def test_w02_legitimate_task_source_cell_payload_alias_preserves_native_source(
    tmp_path, monkeypatch, mode, purpose
):
    graph = _w02_distinct_scoped_plans(tmp_path / "run", mode)
    expected_global = (
        (graph.cell_root("task-a") / "plan.lock.json").relative_to(graph.root).as_posix()
    )

    def same_source_alias(content):
        document = _w02_task_cell_alias(content, graph, "task-a")
        assert (
            document["source"]["scope_root"] + "/" + document["source"]["ref"]["path"]
            == expected_global
        )
        assert document["value_scope"]["scope"] == "cell"
        assert document["value_scope"]["task_id"] == "task-a"

    view, exported = _w02_export(
        graph, tmp_path / "export", monkeypatch, purpose=purpose, mutate_view=same_source_alias
    )
    content = view.as_dict()
    document = next(
        value
        for value in content["documents"]
        if value["source"]["scope"] == "task"
        and value["source"]["scope_root"] + "/" + value["source"]["ref"]["path"] == expected_global
    )
    assert document["value"]["environment"]["python"] == "fixture"
    assert document["value_scope"]["scope_root"] == str(Path(expected_global).parent)
    assert _read(tmp_path / "export", "view.json") == content
    assert exported == _ref("view.json", (tmp_path / "export/view.json").read_bytes())


def _w02_native_foreign_cell_case(root):
    a_control = Graph(root / "a-control", mode="fixed", task_ids=("task-a",)).build()

    def declare_b(lock):
        for role in ("development", "confirmation"):
            lock["config"]["tasks"][0]["config"][role]["base"]["attack"]["params"]["methods"][0][
                "parameters"
            ]["k"] = 2

    def configure_b(config):
        config["attack"]["params"]["methods"][0]["parameters"]["k"] = 2

    b_control = Graph(root / "b-control", mode="fixed", task_ids=("task-b",))
    b_control.alter("lock", declare_b)
    for role in ("development", "confirmation"):
        b_control.alter(f"task-b:{role}:candidate-0:cell-contract", configure_b)
    b_control.build()
    b_config = copy.deepcopy(b_control.cells[("task-b", "confirmation", 0)]["config"])
    forged_a = Graph(root / "forged-a", mode="fixed", task_ids=("task-a",))
    forged_a.alter(
        "task-a:confirmation:candidate-0:cell-contract", lambda _config: copy.deepcopy(b_config)
    )
    forged_a.build()
    return a_control, b_control, forged_a


@pytest.mark.parametrize("purpose", ["campaign_full", "report_export"])
def test_w02_native_foreign_cell_with_valid_hashes_refuses_anchored_config(
    tmp_path, monkeypatch, purpose
):
    a_control, b_control, forged_a = _w02_native_foreign_cell_case(tmp_path / "graphs")
    a_cell = a_control.cells[("task-a", "confirmation", 0)]
    b_cell = b_control.cells[("task-b", "confirmation", 0)]
    foreign_cell = forged_a.cells[("task-a", "confirmation", 0)]
    assert a_control.anchor == forged_a.anchor
    assert a_cell["cell_id"] != b_cell["cell_id"] == foreign_cell["cell_id"]
    assert b_cell["root"].relative_to(b_control.root / "tasks/task-b") == foreign_cell[
        "root"
    ].relative_to(forged_a.root / "tasks/task-a")
    assert _tree(b_cell["root"]) == _tree(foreign_cell["root"])
    for graph, task_id, k, destination in (
        (a_control, "task-a", 1, tmp_path / "a-export"),
        (b_control, "task-b", 2, tmp_path / "b-export"),
    ):
        view, exported = _w02_export(graph, destination, monkeypatch, purpose=purpose)
        content = view.as_dict()
        assert content["tasks"][0]["id"] == task_id
        document = _w02_confirmation_plan_document(content, graph, task_id)
        assert document["value"]["config"]["attack"]["params"]["methods"][0]["parameters"]["k"] == k
        assert _read(destination, "view.json") == content
        assert exported == _ref("view.json", (destination / "view.json").read_bytes())
    _w02_export(
        forged_a,
        tmp_path / "foreign-export",
        monkeypatch,
        purpose=purpose,
        other_roots=(a_control.root, b_control.root),
        expected_code="cell_contract_mismatch",
    )


def _w02_task_cell_alias(content, graph, task_id):
    document = _w02_confirmation_plan_document(content, graph, task_id)
    old = document["source"]
    original_ref = dict(old["ref"])
    global_path = old["scope_root"] + "/" + old["ref"]["path"]
    document["source"] = {
        "scope": "task",
        "scope_root": f"tasks/{task_id}",
        "task_id": task_id,
        "cell_id": None,
        "ref": {
            **original_ref,
            "path": Path(global_path).relative_to(f"tasks/{task_id}").as_posix(),
        },
    }
    assert document["source"]["scope_root"] + "/" + document["source"]["ref"]["path"] == global_path
    assert document["source"]["ref"]["sha256"] == original_ref["sha256"]
    assert document["source"]["ref"]["bytes"] == original_ref["bytes"]
    return document


@pytest.mark.parametrize("mode", ["fixed", "bayesian"])
@pytest.mark.parametrize("purpose", ["campaign_full", "report_export"])
@pytest.mark.parametrize("payload_scope", ["task", "other_cell"])
def test_w02_native_cell_task_alias_cannot_lose_its_exact_cell_payload_scope(
    tmp_path, monkeypatch, mode, purpose, payload_scope
):
    graph = _w02_distinct_scoped_plans(tmp_path / "run", mode)

    def wrong_alias_scope(content):
        document = _w02_task_cell_alias(content, graph, "task-a")
        original = dict(document["value_scope"])
        if payload_scope == "task":
            document["value_scope"] = {
                "scope": "task",
                "scope_root": "tasks/task-a",
                "task_id": "task-a",
                "cell_id": None,
            }
        else:
            other = graph.cells[("task-a", "development", 0)]
            document["value_scope"] = {
                "scope": "cell",
                "scope_root": other["root"].relative_to(graph.root).as_posix(),
                "task_id": "task-a",
                "cell_id": other["cell_id"],
            }
        assert document["value_scope"] != original
        assert document["value_scope"]["task_id"] == original["task_id"] == "task-a"

    _w02_export(
        graph,
        tmp_path / "export",
        monkeypatch,
        purpose=purpose,
        mutate_view=wrong_alias_scope,
        expected_code="document_scope_mismatch",
    )
