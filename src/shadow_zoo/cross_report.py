"""Read-only anchored views of native fixed/BO cross-evaluation campaigns.

The captured graph establishes declared local reference integrity. The campaign
anchor binds input contract bytes, not output authorship, time or correct math.
No runner, registry, search optimizer, method, or original dataset is invoked.
"""

from __future__ import annotations

import copy
import json
import re
from dataclasses import dataclass
from pathlib import Path

from . import artifacts as store
from .report_readers import ReportReader, ReportReadError, ReportScope, write_new_export

VERSION = "shadow-zoo-cross-report-view-v1"
CAMPAIGN_VERSION = "shadow-zoo-cross-evaluation-v1"
_HEX = re.compile(r"[0-9a-f]{64}")
_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]*")


def _need(condition: bool, code: str = "invalid_campaign_structure") -> None:
    if not condition:
        raise ReportReadError(code)


def _object(value: object) -> dict:
    _need(type(value) is dict)
    return value


def _list(value: object) -> list:
    _need(type(value) is list)
    return value


def _ref(value: object) -> dict:
    try:
        return store.checked_reference(value)
    except store.ArtifactReadError as error:
        raise ReportReadError(error.code) from None


def _legacy(value: object) -> dict:
    body = _object(value)
    # Native metadata in this v1 adapter has no explicit metadata schema field.
    # A new explicit version requires a separate reader profile.
    _need("schema_version" not in body, "unsupported_metadata_version")
    return body


def _same(left: object, right: object) -> bool:
    """JSON equality retains native bool/int and list/order distinctions."""
    return store.json_bytes(left) == store.json_bytes(right)


def _at(value: object, path: list) -> object:
    for part in path:
        _need(
            (type(value) is dict and type(part) is str and part in value)
            or (type(value) is list and type(part) is int and 0 <= part < len(value)),
            "invalid_matrix_axis",
        )
        value = value[part]
    return value


class _MatrixContract:
    """Inverse declarative projection of native matrix metadata, without execution.

    This reproduces only experiment_matrix.expand's explicit assignment/seed/
    fingerprint contract and bayesian_search.candidates' grouping order. It does
    not validate a method implementation, optimize, create runs or infer values.
    Candidate grids are not eagerly expanded by this reader.
    """

    def __init__(self, matrix: object):
        matrix = _object(matrix)
        _need(
            set(matrix)
            == {"schema_version", "base", "parameters", "partition_seeds", "processing_seeds"}
            and matrix["schema_version"] == "shadow-zoo-matrix-v1",
            "invalid_matrix_contract",
        )
        self.base = copy.deepcopy(_object(matrix["base"]))
        _need(
            not ({"partition_seed", "processing_seed"} & set(self.base)), "invalid_matrix_contract"
        )
        self.seeds = []
        for name in ("partition_seeds", "processing_seeds"):
            seeds = _list(matrix[name])
            _need(
                bool(seeds)
                and all(type(s) is int and 0 <= s < 2**32 for s in seeds)
                and len(set(seeds)) == len(seeds),
                "invalid_matrix_seeds",
            )
            self.seeds.append(seeds)
        self.axes, self.count = [], 1
        for axis in _list(matrix["parameters"]):
            axis = _object(axis)
            _need(set(axis) == {"path", "values"}, "invalid_matrix_axis")
            path, values = _list(axis["path"]), _list(axis["values"])
            _need(
                len(path) >= 6
                and path[:2] in (["generator", "params"], ["attack", "params"])
                and path[2] == "methods"
                and type(path[3]) is int
                and path[3] >= 0
                and path[4] == "parameters"
                and all(type(p) in (int, str) and (type(p) is not int or p >= 0) for p in path)
                and bool(values),
                "invalid_matrix_axis",
            )
            _at(self.base, path)
            _need(
                all(path[: len(p)] != p and p[: len(path)] != path for p, _ in self.axes),
                "invalid_matrix_axis",
            )
            _need(len({store.fingerprint(v) for v in values}) == len(values), "invalid_matrix_axis")
            self.axes.append((path, values))
            self.count *= len(values)
        self.repetitions = len(self.seeds[0]) * len(self.seeds[1])

    def values(self, candidate: object) -> list:
        _need(
            type(candidate) is int and 0 <= candidate < self.count, "candidate_index_out_of_range"
        )
        result = []
        for _, values in reversed(self.axes):
            candidate, index = divmod(candidate, len(values))
            result.append(copy.deepcopy(values[index]))
        return list(reversed(result))

    def identify(self, config: object, cell_id: str) -> tuple[int, int]:
        config = _object(config)
        expected, candidate = copy.deepcopy(self.base), 0
        for path, values in self.axes:
            actual = _at(config, path)
            matching = [i for i, value in enumerate(values) if _same(actual, value)]
            _need(len(matching) == 1, "cell_contract_mismatch")
            candidate = candidate * len(values) + matching[0]
            parent = _at(expected, path[:-1])
            parent[path[-1]] = copy.deepcopy(actual)
        positions = []
        for key, seeds in zip(("partition_seed", "processing_seed"), self.seeds, strict=True):
            actual = config.get(key)
            _need(type(actual) is int and actual in seeds, "cell_contract_mismatch")
            positions.append(seeds.index(actual))
            expected[key] = actual
        _need(_same(config, expected), "cell_contract_mismatch")
        # The native directory identity is the fingerprint of this exact config.
        _need(store.fingerprint(config) == cell_id, "cell_contract_mismatch")
        counts = config.get("fold_counts")
        if counts is not None:
            counts = _object(counts)
            _need(all(type(n) is int and n >= 0 for n in counts.values()), "cell_contract_mismatch")
            _need(
                config["processing_seed"] + sum(counts.values()) - 1 < 2**32,
                "cell_contract_mismatch",
            )
        return candidate, positions[0] * len(self.seeds[1]) + positions[1]


def _hash_ref(root: Path, name: str, digest: str) -> dict:
    """Expected SHA is supplied; size discovery conveys no trust or data values."""
    _need(type(digest) is str and _HEX.fullmatch(digest) is not None, "invalid_expected_hash")
    _ref({"path": name, "sha256": digest, "bytes": 0})
    try:
        size = (root / name).lstat().st_size
    except OSError:
        raise ReportReadError("unreadable_or_unsafe_reference") from None
    return {"path": name, "sha256": digest, "bytes": size}


@dataclass(frozen=True, init=False)
class CampaignReport:
    """Detached private view; serialized accessors never reopen original files."""

    _root: Path
    _content: bytes

    def __init__(self, root: Path, value: dict):
        _need(type(value) is dict and value.get("schema_version") == VERSION, "invalid_view_schema")
        task_ids = [_object(task).get("id") for task in _list(value.get("tasks"))]
        _need(
            all(type(task_id) is str and _ID.fullmatch(task_id) for task_id in task_ids)
            and len(set(task_ids)) == len(task_ids),
            "view_task_roster_mismatch",
        )

        def check_scopes(node, expected_task=None):
            if type(node) is dict:
                fields = {"scope", "scope_root", "task_id", "cell_id"}
                if fields <= set(node):
                    _need(
                        expected_task is None or node["task_id"] == expected_task,
                        "view_reference_task_mismatch",
                    )
                    if node["scope"] == "external_provenance":
                        _need("ref" in node, "invalid_external_provenance")
                        _ref(node["ref"])
                        _need(
                            node["scope_root"] is None
                            and node.get("global_ref") is None
                            and node.get("role") in {"external_dataset", "external_source_contract"}
                            and node.get("verification_status") == "reference_only"
                            and (
                                node["cell_id"] is None
                                or (
                                    type(node["cell_id"]) is str
                                    and _HEX.fullmatch(node["cell_id"])
                                    and node["task_id"] is not None
                                )
                            ),
                            "invalid_external_provenance",
                        )
                        _need(
                            node["task_id"] is None or node["task_id"] in task_ids,
                            "unknown_task",
                        )
                    else:
                        scope = ReportScope(
                            node["scope"],
                            "" if node["scope_root"] == "." else node["scope_root"],
                            node["task_id"],
                            node["cell_id"],
                        )
                        _need(scope.task_id is None or scope.task_id in task_ids, "unknown_task")
                        rebased = scope.rebase(_ref(node["ref"])) if "ref" in node else None
                        if "global_ref" in node:
                            _need(
                                rebased == _ref(node["global_ref"]),
                                "view_reference_scope_mismatch",
                            )
                for child in node.values():
                    check_scopes(child, expected_task)
            elif type(node) is list:
                for child in node:
                    check_scopes(child, expected_task)

        def check_document(document):
            document = _object(document)
            _need(set(document) == {"source", "value_scope", "value"}, "invalid_view_document")
            source, payload = _object(document["source"]), _object(document["value_scope"])
            fields = {"scope", "scope_root", "task_id", "cell_id"}
            _need(fields <= set(source) and "ref" in source, "invalid_view_document")
            _need(set(payload) == fields, "invalid_view_document")
            check_scopes(source)
            check_scopes(payload)
            source_scope = ReportScope(
                source["scope"],
                "" if source["scope_root"] == "." else source["scope_root"],
                source["task_id"],
                source["cell_id"],
            )
            value_scope = ReportScope(
                payload["scope"],
                "" if payload["scope_root"] == "." else payload["scope_root"],
                payload["task_id"],
                payload["cell_id"],
            )
            source_path = source_scope.rebase(_ref(source["ref"]))["path"]
            stage = re.fullmatch(
                r"stages/(prepare|search|predict|score)/([A-Za-z0-9][A-Za-z0-9_.-]*)\.json",
                source_path,
            )
            if source_scope.kind == "campaign":
                if stage is not None:
                    owner = stage[2]
                    _need(owner in task_ids, "unknown_task")
                    compatible = value_scope == ReportScope("task", f"tasks/{owner}", owner)
                else:
                    compatible = value_scope == source_scope
            elif source_scope.kind == "task":
                native_cell = re.match(
                    r"(development|confirmation)/(?:cells/)?([0-9a-f]{64})/",
                    source["ref"]["path"],
                )
                if native_cell is None:
                    compatible = value_scope == source_scope
                else:
                    cell_prefix = source_scope.prefix + "/" + native_cell[0].rstrip("/")
                    compatible = value_scope == ReportScope(
                        "cell", cell_prefix, source_scope.task_id, native_cell[2]
                    )
            elif source_scope.kind == "cell":
                compatible = value_scope == source_scope
            else:
                compatible = False
            _need(compatible, "document_scope_mismatch")
            body = document["value"]
            if stage is not None and source_scope.kind == "campaign":
                _need(
                    _object(body).get("id") == value_scope.task_id,
                    "document_payload_owner_mismatch",
                )
            check_scopes(body, value_scope.task_id)
            # Only native global task-row positions declare new owner context.
            rows = None
            if source_scope.kind == "campaign" and value_scope.kind == "campaign":
                body = _object(body)
                if source_path == "report.json":
                    rows = body.get("rows")
                elif source_path in {
                    "prepared.json",
                    "selections.json",
                    "confirmation-predictions.json",
                }:
                    rows = body.get("tasks")
                elif source_path == "campaign.lock.json":
                    rows = _object(body.get("config")).get("tasks")
                if rows is not None:
                    rows = _list(rows)
                    _need(
                        [_object(row).get("id") for row in rows] == task_ids,
                        "document_payload_owner_mismatch",
                    )
                    for row in rows:
                        check_scopes(row, row["id"])

        # Check declared view scopes without source reads or caller authentication.
        for key, child in value.items():
            if key == "tasks":
                for task in child:
                    check_scopes(task, task["id"])
            elif key == "documents":
                for document in _list(child):
                    check_document(document)
            else:
                check_scopes(child)
        object.__setattr__(self, "_root", root)
        object.__setattr__(self, "_content", store.json_bytes(value))

    def as_dict(self) -> dict:
        return json.loads(self._content)


class _CampaignLoader:
    def __init__(self, root: Path, purpose: str, expected_seals: dict | None):
        self.reader = ReportReader(root, purpose=purpose)
        self.campaign = ReportScope("campaign")
        self._expected = {}
        if expected_seals is not None:
            _need(type(expected_seals) is dict, "invalid_expected_seals")
            aliases = {
                "prepared": "prepared.json",
                "selections": "selections.json",
                "predict": "confirmation-predictions.json",
                "prediction": "confirmation-predictions.json",
                "confirmation_predictions": "confirmation-predictions.json",
                "report": "report.json",
                "report.json": "report.json",
                "prepared.json": "prepared.json",
                "selections.json": "selections.json",
                "confirmation-predictions.json": "confirmation-predictions.json",
            }
            for key, value in expected_seals.items():
                _need(key in aliases, "unsupported_expected_stage")
                ref = _ref(value)
                _need(ref["path"] == aliases[key], "external_stage_target_mismatch")
                old = self._expected.get(ref["path"])
                _need(old is None or old == ref, "conflicting_external_expectation")
                self._expected[ref["path"]] = ref
        self.tasks: dict[str, dict] = {}
        self._sources: dict[str, tuple[ReportScope, dict]] = {}
        self._payload_scopes: dict[str, ReportScope] = {}
        self._plans: dict[str, tuple[dict, dict]] = {}
        self._reports: dict[str, dict] = {}
        self._prepared_plans: dict[str, set[str]] = {}
        self._matrices: dict[str, dict[str, _MatrixContract]] = {}
        self._plan_coordinates: dict[str, tuple[str, int, int]] = {}

    def _register(self, scope: ReportScope, ref: dict, *, payload_scope=None) -> None:
        path = scope.rebase(ref)["path"]
        self._sources[path] = (scope, ref)
        self._payload_scopes[path] = payload_scope or scope

    def _json(self, scope: ReportScope, ref: dict, *, role: str = "metadata"):
        value = self.reader.read_json(ref, scope=scope, role=role)
        self._register(scope, ref)
        return value

    def _seal(
        self,
        scope: ReportScope,
        name: str,
        *,
        ref: dict | None = None,
        anchor_name: str | None = None,
        payload_scope=None,
    ) -> tuple[dict, dict]:
        expected = self._expected.get(name) if scope.kind == "campaign" else None
        checked, value = self.reader.read_seal(
            name, scope=scope, expected=expected, anchor_name=anchor_name
        )
        if ref is not None:
            _need(checked == _ref(ref), "seal_reference_mismatch")
        self._register(scope, checked, payload_scope=payload_scope)
        return checked, _legacy(value)

    def _external(self, ref: dict, scope: ReportScope, role: str) -> None:
        self.reader.preserve_reference(
            ref,
            scope=scope,
            role=role,
            reason="external_provenance_only_original_bytes_not_reverified",
        )

    def _contract_references(self, value, scope: ReportScope) -> None:
        """Input config literals are not authority to open arbitrary artifact paths."""
        if type(value) is dict:
            if set(value) == {"path", "sha256", "bytes"}:
                self._external(_ref(value), scope, "external_source_contract")
            else:
                child_scope = scope
                if scope.kind == "campaign" and value.get("id") in self.tasks:
                    child_scope = self._task_scope(value["id"])
                for child in value.values():
                    self._contract_references(child, child_scope)
        elif type(value) is list:
            for child in value:
                self._contract_references(child, scope)

    def _lock_provenance(self, body: dict, scope: ReportScope) -> None:
        self._contract_references(body.get("config", {}), scope)
        for ref in _list(body.get("sources", [])):
            self._external(_ref(ref), scope, "external_source_contract")
        inputs = body.get("inputs", {})
        _need(type(inputs) is dict)
        for absolute, ref in inputs.items():
            _need(type(absolute) is str)
            self._external(_ref(ref), scope, "external_dataset")

    def _roster(self, values: object) -> dict[str, dict]:
        rows = _list(values)
        expected = list(self.tasks)
        _need([_object(v).get("id") for v in rows] == expected, "task_roster_mismatch")
        return {value["id"]: value for value in rows}

    def _task_scope(self, identifier: str) -> ReportScope:
        _need(identifier in self.tasks, "unknown_task")
        return ReportScope("task", f"tasks/{identifier}", identifier)

    def _cell(
        self, task: dict, ref: dict, *, filename: str, role: str | None = None
    ) -> ReportScope:
        ref = _ref(ref)
        bits = ref["path"].split("/")
        expected = 4 if task["mode"] == "fixed" else 3
        _need(
            len(bits) == expected
            and bits[0] in {"development", "confirmation"}
            and bits[-1] == filename,
            "cell_scope_mismatch",
        )
        _need(role is None or bits[0] == role, "cell_role_mismatch")
        if task["mode"] == "fixed":
            _need(bits[1] == "cells", "cell_scope_mismatch")
        cell_id = bits[-2]
        _need(_HEX.fullmatch(cell_id) is not None, "invalid_cell_identity")
        return ReportScope("cell", f"tasks/{task['id']}/{'/'.join(bits[:-1])}", task["id"], cell_id)

    def _plan(self, task: dict, ref: dict) -> tuple[ReportScope, dict, dict]:
        task_scope = self._task_scope(task["id"])
        cell = self._cell(task, ref, filename="plan.lock.json")
        # Record the task-relative alias; payload references themselves are cell-relative.
        value = self._json(task_scope, ref, role="plan")
        local = {**_ref(ref), "path": "plan.lock.json"}
        path = cell.rebase(local)["path"]
        if path in self._plans:
            self._register(cell, local)
            return cell, local, copy.deepcopy(self._plans[path][1])
        checked, sealed = self._seal(
            cell, "plan.lock.json", ref=local, anchor_name="plan.anchor.json"
        )
        _need(sealed == value, "plan_alias_mismatch")
        config = _object(sealed.get("config"))
        role = ref["path"].split("/")[0]
        candidate, repetition = self._matrices[task["id"]][role].identify(config, cell.cell_id)
        self._plan_coordinates[path] = (role, candidate, repetition)
        self._contract_references(config, cell)
        _need(config.get("schema_version") == "shadow-zoo-mia-v1", "unsupported_workflow_version")
        _need(type(sealed.get("episodes")) is list and sealed["episodes"], "invalid_plan")
        # Classify every truth sibling before any later stage metadata is parsed.
        for episode in sealed["episodes"]:
            episode = _object(episode)
            _need(type(episode.get("id")) is str)
            leaves = _list(episode.get("leaves"))
            _need(len(leaves) == 4, "unsupported_episode_leaf_layout")
            for index, leaf in enumerate(leaves):
                self.reader.verify_opaque(
                    leaf, scope=cell, role="truth" if index == 3 else "episode_data"
                )
            prep = _object(episode.get("input_preparation", {}))
            for leaf in prep.values():
                self.reader.verify_opaque(leaf, scope=cell, role="input_preparation")
        for leaf in _list(sealed.get("snapshots", [])):
            self.reader.verify_opaque(leaf, scope=cell, role="source_snapshot")
        for source in _list(sealed.get("external_sources", [])):
            source = _object(source)
            _need(type(source.get("absolute_path")) is str, "invalid_external_provenance")
            self._external(_ref(source["reference"]), cell, "external_dataset")
        self._plans[path] = (checked, copy.deepcopy(sealed))
        return cell, checked, sealed

    def _runner_stage(
        self, cell: ReportScope, name: str, plan_ref: dict, expected_ref: dict | None = None
    ) -> tuple[dict, dict]:
        ref, body = self._seal(cell, name, ref=expected_ref)
        _need(_ref(body["plan"]) == plan_ref, "stage_plan_mismatch")
        records = _list(body.get("records"))
        all_records = []
        stage = "generate" if name == "generate-seal.json" else "predict"
        plan = self._plans[cell.rebase(plan_ref)["path"]][1]
        episodes = {episode["id"]: episode for episode in plan["episodes"]}
        _need(len(episodes) == len(plan["episodes"]), "invalid_plan")
        for receipt_ref in _list(body.get("receipts")):
            checked = _ref(receipt_ref)
            _need(
                re.fullmatch(r"tasks/[0-9a-f]{64}/receipt\.json", checked["path"]) is not None,
                "unsupported_receipt_path",
            )
            receipt = _legacy(self._json(cell, checked, role="receipt"))
            key = _object(receipt.get("key"))
            _need(
                key.get("plan_sha256") == plan_ref["sha256"] and key.get("stage") == stage,
                "receipt_key_mismatch",
            )
            _need(
                set(key)
                == (
                    {"plan_sha256", "stage", "episode"}
                    | ({"family"} if stage == "predict" else set())
                )
                and type(key.get("episode")) is str
                and key["episode"] in episodes
                and checked["path"] == f"tasks/{store.fingerprint(key)}/receipt.json",
                "receipt_key_mismatch",
            )
            inputs = _list(receipt.get("inputs"))
            _need(inputs and _ref(inputs[0]) == plan_ref, "receipt_plan_mismatch")
            for item in inputs:
                item = _ref(item)
                if item["path"] == "plan.lock.json":
                    _need(item == plan_ref, "receipt_plan_mismatch")
                    self._json(cell, item, role="plan")
                else:
                    self.reader.verify_opaque(item, scope=cell, role="receipt_input")
            outputs = [_ref(item) for item in _list(receipt.get("outputs"))]
            for item in outputs:
                self.reader.verify_opaque(item, scope=cell, role="receipt_output")
            receipt_records = _list(receipt.get("records"))
            expected_outputs = []
            for record in receipt_records:
                record = _object(record)
                _need(record.get("episode") == key.get("episode"), "receipt_key_mismatch")
                if stage == "predict":
                    _need(record.get("family") == key.get("family"), "receipt_key_mismatch")
                    _need(
                        len(inputs) >= 2 and _ref(inputs[1]) == _ref(record["release"]),
                        "receipt_release_mismatch",
                    )
                expected_outputs.append(
                    _ref(record["release" if stage == "generate" else "prediction"])
                )
            _need(outputs == expected_outputs, "receipt_output_record_mismatch")
            episode = episodes[key["episode"]]
            expected_inputs = [plan_ref]
            if stage == "generate":
                expected_inputs.extend(episode["leaves"][:2])
            else:
                _need(len(receipt_records) == 1, "receipt_record_coverage_mismatch")
                expected_inputs.extend([receipt_records[0]["release"], *episode["leaves"][1:3]])
            preparation = episode.get("input_preparation", {}).get(
                "generator" if stage == "generate" else "attack"
            )
            if preparation:
                expected_inputs.append(preparation)
            _need(inputs == expected_inputs, "receipt_input_contract_mismatch")
            all_records.extend(receipt_records)
            for record in receipt_records:
                self._record_leaves(cell, _object(record))
        _need(all_records == records, "receipt_record_coverage_mismatch")
        for record in records:
            self._record_leaves(cell, _object(record))
        return ref, body

    def _record_leaves(self, cell: ReportScope, record: dict) -> None:
        _need(
            type(record.get("episode")) is str and type(record.get("family")) is str,
            "invalid_stage_record",
        )
        self.reader.verify_opaque(record["release"], scope=cell, role="release")
        if "prediction" in record:
            self.reader.verify_opaque(record["prediction"], scope=cell, role="prediction")

    def _cell_report(self, task: dict, ref: dict, *, role: str | None = None) -> dict:
        task_scope = self._task_scope(task["id"])
        cell = self._cell(task, ref, filename="report.json", role=role)
        value = self._json(task_scope, ref, role="cell_report")
        local_report = {**_ref(ref), "path": "report.json"}
        path = cell.rebase(local_report)["path"]
        if path in self._reports:
            self._register(cell, local_report)
            return copy.deepcopy(self._reports[path])
        _, report = self._seal(cell, "report.json", ref=local_report)
        _need(report == value, "report_alias_mismatch")
        plan_ref = _ref(report["plan"])
        _need(plan_ref["path"] == "plan.lock.json", "unsupported_plan_path")
        task_plan_ref = {**plan_ref, "path": str(Path(ref["path"]).parent / "plan.lock.json")}
        _, checked_plan, plan = self._plan(task, task_plan_ref)
        if task["mode"] == "bayesian" and task["id"] in self._prepared_plans:
            _need(
                task_scope.rebase(task_plan_ref)["path"] in self._prepared_plans[task["id"]],
                "unprepared_cell",
            )
        _need(checked_plan == plan_ref, "report_plan_mismatch")
        prediction_ref = _ref(report["prediction_seal"])
        calibration_ref = _ref(report["calibration_seal"])
        _need(
            prediction_ref["path"] == "predict-seal.json"
            and calibration_ref["path"] == "calibration-seal.json",
            "stage_path_mismatch",
        )
        _, generated = self._runner_stage(cell, "generate-seal.json", plan_ref)
        _, predicted = self._runner_stage(cell, "predict-seal.json", plan_ref, prediction_ref)
        expected_records = [
            (e["id"], f) for e in plan["episodes"] for f in plan["config"]["generator"]["outputs"]
        ]
        _need(
            [(r["episode"], r["family"]) for r in generated["records"]] == expected_records
            and [(r["episode"], r["family"]) for r in predicted["records"]] == expected_records,
            "prediction_coverage_mismatch",
        )
        _need(
            all(
                _ref(before["release"]) == _ref(after["release"])
                for before, after in zip(generated["records"], predicted["records"], strict=True)
            ),
            "generation_prediction_mismatch",
        )
        _, calibration = self._seal(cell, "calibration-seal.json", ref=calibration_ref)
        _need(
            _ref(calibration["prediction_seal"]) == prediction_ref,
            "calibration_prediction_mismatch",
        )
        # The native calibration profile has no other artifact refs.
        metric_ref = _ref(report["metrics"])
        _need(metric_ref["path"] == "evaluation-metrics.json", "unsupported_metric_path")
        _list(self._json(cell, metric_ref, role="metrics"))
        self._reports[path] = copy.deepcopy(report)
        return report

    def _candidate_reports(
        self, task: dict, role: str, candidate: object, values: object, reports: object
    ) -> None:
        contract = self._matrices[task["id"]][role]
        expected_values = contract.values(candidate)
        _need(_same(values, expected_values), "candidate_contract_mismatch")
        refs = [_ref(ref) for ref in _list(reports)]
        _need(len(refs) == contract.repetitions, "candidate_contract_mismatch")
        scope = self._task_scope(task["id"])
        for repetition, report_ref in enumerate(refs):
            self._cell_report(task, report_ref, role=role)
            plan_path = str(Path(report_ref["path"]).parent / "plan.lock.json")
            global_path = scope.rebase({**report_ref, "path": plan_path})["path"]
            _need(
                self._plan_coordinates[global_path] == (role, candidate, repetition),
                "candidate_contract_mismatch",
            )

    def _bo(self, task: dict, selection: dict, row: dict) -> None:
        scope = self._task_scope(task["id"])
        prepared_ref, prepared = self._seal(scope, "prepared.json")
        lock_ref = _hash_ref(
            self.reader.root / scope.prefix, "search.lock.json", prepared["search_sha256"]
        )
        lock = _legacy(self._json(scope, lock_ref, role="search_lock"))
        _need(lock.get("config") == task["config"], "search_contract_mismatch")
        self._lock_provenance(lock, scope)
        plans = _list(prepared["plans"])
        self._prepared_plans[task["id"]] = {scope.rebase(_ref(p))["path"] for p in plans}
        _need(len(self._prepared_plans[task["id"]]) == len(plans), "duplicate_prepared_plan")
        for plan_ref in plans:
            self._plan(task, plan_ref)
        expected_count = sum(c.count * c.repetitions for c in self._matrices[task["id"]].values())
        coordinates = [self._plan_coordinates[scope.rebase(_ref(ref))["path"]] for ref in plans]
        _need(
            len(coordinates) == expected_count and len(set(coordinates)) == expected_count,
            "prepared_candidate_coverage_mismatch",
        )
        search_ref = _ref(selection["search"])
        budget = task["config"]["optimizer"]["trial_count"]
        declared = self._matrices[task["id"]]["development"]
        _need(type(budget) is int and 0 < budget <= declared.count, "invalid_search_budget")
        _need(search_ref["path"] == f"search-{budget:04d}.json", "search_reference_mismatch")
        _, searched = self._seal(scope, search_ref["path"], ref=search_ref)
        _need(
            searched.get("search_sha256") == lock_ref["sha256"]
            and searched.get("stage") == "search",
            "search_lock_mismatch",
        )
        trials = _list(searched["trials"])
        _need(len(trials) == budget, "search_trial_coverage_mismatch")
        previous = prepared_ref
        for index, trial in enumerate(trials):
            prefix = f"trials/{index:04d}"
            proposal_ref, proposal = self._seal(scope, prefix + "-proposal.json")
            _need(
                proposal.get("search_sha256") == lock_ref["sha256"]
                and _ref(proposal["previous"]) == previous,
                "proposal_chain_mismatch",
            )
            observation_ref, observation = self._seal(scope, prefix + "-observation.json")
            _need(_ref(observation["proposal"]) == proposal_ref, "observation_proposal_mismatch")
            _need(
                {k: v for k, v in observation.items() if k != "proposal"} == trial
                and proposal.get("candidate") == trial.get("candidate"),
                "observation_trial_mismatch",
            )
            self._candidate_reports(
                task,
                "development",
                trial.get("candidate"),
                trial.get("values"),
                trial.get("reports"),
            )
            previous = observation_ref
        observed = {trial["candidate"] for trial in trials}
        _need(len(observed) == len(trials), "duplicate_trial_candidate")
        _need(selection["selected_candidate"] in observed, "selection_not_observed")
        initial = task["config"]["optimizer"]["initial_indices"]
        _need(type(initial) is list and bool(initial), "baseline_contract_mismatch")
        for index in initial:
            declared.values(index)
        _need(len(set(initial)) == len(initial), "baseline_contract_mismatch")
        _need(
            type(initial) is list and initial and selection["baseline_candidate"] == initial[0],
            "baseline_contract_mismatch",
        )
        _, completed = self._seal(scope, "report.json")
        _need(
            completed.get("stage") == "confirm"
            and completed.get("search_sha256") == lock_ref["sha256"]
            and completed.get("trials") == trials,
            "task_report_search_mismatch",
        )
        _need(
            _ref(completed["selection"]) == self.reader.reference("selection.json", scope=scope),
            "task_selection_mismatch",
        )
        for arm, key in (("baseline", "baseline_candidate"), ("selected", "selected_candidate")):
            _need(completed.get(key) == selection[key], "task_selection_mismatch")
            item = _object(completed["confirmation"][str(selection[key])])
            _need(
                item["values"] == row[arm]["parameters"] and item["reports"] == row[arm]["reports"],
                "confirmation_arm_mismatch",
            )

    def _task(self, task: dict, row: dict, selection_record: dict, predicted_record: dict) -> None:
        scope = self._task_scope(task["id"])
        for key in ("id", "dataset", "release", "method", "mode"):
            _need(row.get(key) == task[key], "task_identity_mismatch")
        selection_ref = _ref(selection_record["selection"])
        _need(selection_ref["path"] == "selection.json", "unsupported_selection_path")
        _, selection = self._seal(scope, "selection.json", ref=selection_ref)
        for key in ("selected_candidate", "baseline_candidate"):
            self._matrices[task["id"]]["confirmation"].values(selection.get(key))
        indices = list(
            dict.fromkeys([selection["baseline_candidate"], selection["selected_candidate"]])
        )
        _need(
            selection.get("confirmation_candidates") == indices
            and selection.get("selection_uses_confirmation") is False,
            "invalid_selection",
        )
        if task["mode"] == "fixed":
            _need(indices == [0] and selection.get("mode") == "fixed", "invalid_fixed_selection")
        else:
            self._bo(task, selection, row)
        prediction_refs = [_ref(r) for r in _list(predicted_record["predictions"])]
        _need(
            len({r["path"] for r in prediction_refs}) == len(prediction_refs),
            "duplicate_confirmation_prediction",
        )
        expected_predictions = {}
        for arm in ("baseline", "selected"):
            refs = [_ref(r) for r in _list(_object(row[arm])["reports"])]
            _need(
                refs and len({r["path"] for r in refs}) == len(refs),
                "duplicate_or_empty_arm_reports",
            )
            self._candidate_reports(
                task,
                "confirmation",
                selection[arm + "_candidate"],
                row[arm].get("parameters"),
                refs,
            )
            for report_ref in refs:
                report = self._cell_report(task, report_ref, role="confirmation")
                prediction = _ref(report["prediction_seal"])
                prefix = Path(report_ref["path"]).parent.as_posix()
                task_relative = {**prediction, "path": prefix + "/" + prediction["path"]}
                if task_relative["path"] in expected_predictions:
                    _need(
                        expected_predictions[task_relative["path"]] == task_relative,
                        "conflicting_confirmation_prediction",
                    )
                expected_predictions[task_relative["path"]] = task_relative
        _need(
            {r["path"]: r for r in prediction_refs} == expected_predictions,
            "confirmation_prediction_coverage_mismatch",
        )
        for ref in prediction_refs:
            # Register task-relative aliases; payload references remain cell-relative.
            self.reader.read_json(ref, scope=scope, role="prediction_seal")
        if len(indices) == 1:
            _need(row["baseline"] == row["selected"], "same_selection_arm_mismatch")

    def _project(
        self, value, scope: ReportScope, *, profile: str, external_role: str | None = None
    ):
        if type(value) is dict:
            if set(value) == {"path", "sha256", "bytes"}:
                ref = _ref(value)
                identity = (ref["path"], ref["sha256"], ref["bytes"])
                if external_role is not None:
                    key = (scope.task_id, scope.cell_id, external_role, *identity)
                    matched = self._external_projection.get(key)
                else:
                    # Scope prefix is part of the lookup, even for byte-identical leaves.
                    scope.rebase(ref)
                    key = (scope.prefix or ".", *identity)
                    matched = self._local_projection.get(key)
                _need(matched is not None, "unverified_reference_in_projection")
                return copy.deepcopy(matched)
            child_scope = scope
            if scope.kind == "campaign" and value.get("id") in self.tasks:
                child_scope = self._task_scope(value["id"])
            result = {}
            for key, child in value.items():
                next_external = external_role
                if (
                    profile in {"campaign.lock.json", "search.lock.json", "plan.lock.json"}
                    and key == "config"
                ):
                    next_external = "external_source_contract"
                if profile in {"campaign.lock.json", "search.lock.json"}:
                    if key == "sources":
                        next_external = "external_source_contract"
                    elif key == "inputs":
                        next_external = "external_dataset"
                elif profile == "plan.lock.json" and key == "external_sources":
                    next_external = "external_dataset"
                result[key] = self._project(
                    child, child_scope, profile=profile, external_role=next_external
                )
            return result
        if type(value) is list:
            return [
                self._project(x, scope, profile=profile, external_role=external_role) for x in value
            ]
        return copy.deepcopy(value)

    def load(self, campaign_anchor: str | dict | None) -> CampaignReport:
        _need(campaign_anchor is not None, "external_campaign_anchor_required")
        if type(campaign_anchor) is str:
            lock_ref = _hash_ref(self.reader.root, "campaign.lock.json", campaign_anchor)
        else:
            lock_ref = _ref(campaign_anchor)
            _need(lock_ref["path"] == "campaign.lock.json", "external_campaign_target_mismatch")
        self.reader.expect(lock_ref, scope=self.campaign)
        lock = _legacy(self._json(self.campaign, lock_ref, role="campaign_lock"))
        config = _object(lock.get("config"))
        _need(config.get("schema_version") == CAMPAIGN_VERSION, "unsupported_workflow_version")
        tasks = _list(config.get("tasks"))
        _need(bool(tasks), "task_roster_mismatch")
        conditions = set()
        for task in tasks:
            task = _object(task)
            _need(
                set(task) == {"id", "dataset", "release", "method", "mode", "config"},
                "task_contract_mismatch",
            )
            _need(
                all(
                    type(task.get(k)) is str and task[k]
                    for k in ("id", "dataset", "release", "method")
                ),
                "task_identity_mismatch",
            )
            _need(
                _ID.fullmatch(task["id"]) is not None and task["id"] not in self.tasks,
                "invalid_task_identity",
            )
            _need(task["mode"] in {"fixed", "bayesian"}, "unsupported_task_mode")
            condition = (task["dataset"], task["release"], task["method"])
            _need(condition not in conditions, "duplicate_task_condition")
            conditions.add(condition)
            spec = _object(task["config"])
            expected_version = (
                "shadow-zoo-fixed-evaluation-v1"
                if task["mode"] == "fixed"
                else "shadow-zoo-bayesian-search-v1"
            )
            _need(spec.get("schema_version") == expected_version, "unsupported_workflow_version")
            for role in ("development", "confirmation"):
                _need(
                    _object(spec.get(role)).get("schema_version") == "shadow-zoo-matrix-v1",
                    "unsupported_workflow_version",
                )
            contracts = {
                role: _MatrixContract(spec[role]) for role in ("development", "confirmation")
            }
            _need(
                _same(spec["development"]["parameters"], spec["confirmation"]["parameters"])
                and _same(
                    {k: v for k, v in contracts["development"].base.items() if k != "dataset"},
                    {k: v for k, v in contracts["confirmation"].base.items() if k != "dataset"},
                ),
                "task_contract_mismatch",
            )
            _need(
                (not contracts["development"].axes) == (task["mode"] == "fixed"),
                "task_contract_mismatch",
            )
            base, objective = contracts["development"].base, _object(spec.get("objective"))
            generator, attack = _object(base.get("generator")), _object(base.get("attack"))
            generator_methods = _list(_object(generator.get("params")).get("methods"))
            attack_methods = _list(_object(attack.get("params")).get("methods"))
            _need(
                base.get("task") == "release_mia_row"
                and generator.get("adapter") == "configured_processing"
                and attack.get("adapter") == "configured_mia"
                and bool(generator_methods)
                and bool(attack_methods)
                and _object(generator_methods[0]).get("method") == task["release"]
                and _object(attack_methods[0]).get("method") == task["method"]
                and generator.get("outputs") == [objective.get("family")]
                and attack.get("outputs") == [objective.get("method")]
                and objective.get("metric") == "mean_auc"
                and objective.get("direction") == "maximize",
                "task_contract_mismatch",
            )
            self._matrices[task["id"]] = contracts
            self.tasks[task["id"]] = task
        # Preserve native cross_evaluation.validate_config deferred identity semantics.
        # This is metadata validation only: do not invoke a registry or old runner.
        identities = set(self.tasks)
        for deferred in _list(config.get("deferred")):
            deferred = _object(deferred)
            _need(
                set(deferred) == {"id", "reason", "next_execution_condition"}
                and all(type(value) is str and value for value in deferred.values()),
                "invalid_deferred_contract",
            )
            _need(deferred["id"] not in identities, "invalid_deferred_identity")
            identities.add(deferred["id"])
        self._lock_provenance(lock, self.campaign)
        prepared_ref, prepared = self._seal(self.campaign, "prepared.json")
        selections_ref, selections = self._seal(self.campaign, "selections.json")
        _, predictions = self._seal(self.campaign, "confirmation-predictions.json")
        report_ref, report = self._seal(self.campaign, "report.json")
        for body in (prepared, selections, report):
            _need(body.get("campaign_sha256") == lock_ref["sha256"], "campaign_binding_mismatch")
        _need(_ref(predictions["selections"]) == selections_ref, "global_selection_mismatch")
        prediction_ref = self.reader.reference("confirmation-predictions.json", scope=self.campaign)
        _need(
            _ref(report["confirmation_predictions"]) == prediction_ref, "global_prediction_mismatch"
        )
        _need(
            report.get("stage") == "score" and report.get("selection_uses_confirmation") is False,
            "invalid_campaign_report",
        )
        _need(report.get("deferred") == config.get("deferred"), "deferred_roster_mismatch")
        prepared_rows = self._roster(prepared["tasks"])
        selected_rows = self._roster(selections["tasks"])
        predicted_rows = self._roster(predictions["tasks"])
        result_rows = self._roster(report["rows"])
        for identifier, task in self.tasks.items():
            _need(
                prepared_rows[identifier].get("artifact_root") == f"tasks/{identifier}",
                "task_root_mismatch",
            )
            scope = self._task_scope(identifier)
            for stage, row in (
                ("prepare", prepared_rows[identifier]),
                ("search", selected_rows[identifier]),
                ("predict", predicted_rows[identifier]),
                ("score", result_rows[identifier]),
            ):
                _, sealed = self._seal(
                    self.campaign, f"stages/{stage}/{identifier}.json", payload_scope=scope
                )
                _need(sealed == row, "stage_result_mismatch")
            self._task(
                task, result_rows[identifier], selected_rows[identifier], predicted_rows[identifier]
            )
        evidence = self.reader.evidence()
        self._local_projection, self._external_projection = {}, {}
        for entry in evidence:
            ref = entry["ref"]
            identity = (ref["path"], ref["sha256"], ref["bytes"])
            if entry["scope"] == "external_provenance":
                key = (entry["task_id"], entry["cell_id"], entry["role"], *identity)
                self._external_projection[key] = entry
            else:
                self._local_projection[(entry["scope_root"], *identity)] = entry
        documents = []
        for document in self.reader.documents():
            path = document["global_ref"]["path"]
            _need(path in self._sources, "unregistered_metadata_scope")
            source_scope, source_ref = self._sources[path]
            payload_scope = self._payload_scopes[path]
            documents.append(
                {
                    "source": {**source_scope.as_dict(), "ref": source_ref},
                    "value_scope": payload_scope.as_dict(),
                    "value": self._project(
                        document["value"], payload_scope, profile=Path(path).name
                    ),
                }
            )
        view = {
            "schema_version": VERSION,
            "campaign_sha256": lock_ref["sha256"],
            "campaign_ref": {**self.campaign.as_dict(), "ref": lock_ref},
            "report_ref": {**self.campaign.as_dict(), "ref": report_ref},
            "tasks": self._project(report["rows"], self.campaign, profile="report.json"),
            "documents": documents,
            "references": evidence,
            "verification_scope": {
                **self.reader.verification_summary(),
                "required_chain_profile": "native_cross_evaluation_v1_fixed_or_bayesian",
                "required_local_chains_verified": True,
                "declarative_matrix_config_seed_and_cell_identity_verified": True,
                "generation_prediction_receipt_reference_joins_verified": True,
                "method_contract_or_output_semantics_recomputed": False,
                "unreferenced_files_verified": False,
                "original_dataset_paths_auto_opened": False,
            },
            "external_inputs": {
                "status": "not_reverified",
                "reason": "original_absolute_dataset_paths_are_provenance_only",
            },
            "method_execution": False,
            "numeric_aggregation_recomputed": False,
            "scientific_performance_claim": None,
            "private_view": True,
            "publication_authorized": False,
        }
        return CampaignReport(self.reader.root, view)


def load_campaign_report(
    root: Path,
    *,
    campaign_anchor: str | dict | None = None,
    expected_seals: dict | None = None,
    purpose: str = "campaign_full",
) -> CampaignReport:
    """Require an external campaign lock SHA/ref and validate native local chains.

    Optional expected_seals binds separately held global stage/report payload refs.
    Without those, local anchors remain local integrity, never output attestation.
    """
    try:
        return _CampaignLoader(root, purpose, expected_seals).load(campaign_anchor)
    except ReportReadError:
        raise
    except (KeyError, TypeError, IndexError, AttributeError, RecursionError, OSError):
        raise ReportReadError("invalid_campaign_structure") from None


def export_view(view: CampaignReport, *, output: Path) -> dict:
    """Save a captured private view to a new directory outside the source tree."""
    _need(type(view) is CampaignReport, "verified_campaign_view_required")
    return write_new_export(view.as_dict(), source_roots=(view._root,), output=output)
