"""Project-original read-only bridge from legacy seals to outer workflow events.

The canonical evidence_verification core owns all artifact reads and verification.
Historical imports never register a hypothesis or supply a scientific acceptance
receipt. Captured byte consistency does not authenticate actors or hidden access.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from . import artifacts
from .evidence_verification import verify_evidence
from .exposure_ledger import EVENT_SCHEMA, canonical_event_bytes

VERSION = "shadow-zoo-workflow-receipt-import-v1"
EVENT_TYPE = "workflow_receipt_imported"
FORMATS = {
    "run": {
        "prepare": "plan.lock.json", "generate": "generate-seal.json",
        "predict": "predict-seal.json", "calibrate": "calibration-seal.json",
        "score": "report.json",
    },
    "bayes-search": {
        "prepare": "search.lock.json", "prepared": "prepared.json",
        "selection": "selection.json", "confirm": "report.json",
    },
    "cross-evaluate": {
        "prepare": "campaign.lock.json", "prepared": "prepared.json",
        "search": "selections.json", "predict": "confirmation-predictions.json",
        "score": "report.json",
    },
    "generalize": {
        "prepare": "plan.lock.json", "generator_fit": "generator_fit-seal.json",
        "sample": "sample-seal.json", "features": "features-seal.json",
        "attack_fit": "attack_fit-seal.json", "predict": "predict-seal.json",
        "calibrate": "calibrate-seal.json", "score": "report.json",
        "opening": "confirmation-opening.json",
    },
}


class WorkflowReceiptError(ValueError):
    """Stable diagnostic without private artifact contents or caller values."""

    def __init__(self, code: str, field: str):
        self.code, self.field = code, field
        super().__init__(f"{code}: {field}")


def _require(condition: bool, code: str, field: str) -> None:
    if not condition:
        raise WorkflowReceiptError(code, field)


def _sha(value: object, field: str) -> None:
    _require(type(value) is str and len(value) == 64 and
             all(c in "0123456789abcdef" for c in value), "invalid_sha256", field)


def _canonical(value: object) -> bytes:
    return artifacts.json_bytes(value)


@dataclass(frozen=True)
class ImportContext:
    """External expectations for the historical lock, never current source defaults.

    Digests use artifacts.fingerprint on the recorded source_contract (run) or
    sources (other workflows), config, and environment respectively. Native role
    names are retained exactly; evaluation is not renamed to unseen confirmation.
    """

    source_sha256: str
    config_sha256: str
    dependency_sha256: str
    roles: tuple[str, ...]

    def __post_init__(self) -> None:
        for field in ("source_sha256", "config_sha256", "dependency_sha256"):
            _sha(getattr(self, field), field)
        _require(type(self.roles) is tuple and bool(self.roles) and
                 all(type(v) is str and bool(v.strip()) for v in self.roles) and
                 len(set(self.roles)) == len(self.roles), "invalid_roles", "context.roles")


@dataclass(frozen=True, init=False)
class ImportedWorkflow:
    """Detached immutable metadata captured after actual core verification."""

    _raw: bytes

    def as_dict(self) -> dict:
        return json.loads(self._raw)

    @property
    def raw_bytes(self) -> bytes:
        return self._raw

    @property
    def sha256(self) -> str:
        return hashlib.sha256(self._raw).hexdigest()


def _roles(workflow: str, plan: dict) -> list[str]:
    if workflow == "run":
        rows, field = plan.get("episodes"), "split"
    elif workflow == "generalize":
        rows, field = plan.get("worlds"), "role"
    else:
        config = plan["config"]
        if workflow == "cross-evaluate":
            tasks = config.get("tasks")
            _require(type(tasks) is list and bool(tasks) and
                     all(type(task) is dict for task in tasks),
                     "legacy_roles_missing", "plan.config.tasks")
            configs = [task.get("config") for task in tasks]
        else:
            configs = [config]
        _require(bool(configs) and all(type(c) is dict and
                 {"development", "confirmation"} <= set(c) and
                 all(type(c[name]) is dict for name in ("development", "confirmation"))
                 for c in configs),
                 "legacy_roles_missing", "plan.config")
        return ["confirmation", "development"]
    _require(type(rows) is list and bool(rows) and
             all(type(row) is dict and type(row.get(field)) is str and row[field].strip()
                 for row in rows), "legacy_roles_missing", "plan.roles")
    return sorted({row[field] for row in rows})


def _link(document: dict, field: str, reference: dict) -> None:
    _require(document.get(field) == reference, "legacy_lineage_differs", field)


def _lineage(workflow: str, stage: str, document: dict, plan_ref: dict,
             stage_refs: dict[str, dict]) -> None:
    """Check actual legacy metadata shapes, without rereading any bytes."""
    if stage == "prepare":
        return
    mandatory_refs = {
        "run": {"calibrate": ("prediction_seal",),
                "score": ("prediction_seal", "calibration_seal", "metrics")},
        "bayes-search": {"selection": ("search",), "confirm": ("selection",)},
        "cross-evaluate": {"predict": ("selections",),
                           "score": ("confirmation_predictions",)},
        "generalize": {},
    }
    for field in mandatory_refs[workflow].get(stage, ()):
        artifacts.checked_reference(document.get(field))
    if (workflow == "bayes-search" and stage in {"search", "confirm"}) or (
        workflow == "cross-evaluate" and stage == "score"
    ):
        _require(document.get("stage") == stage, "legacy_stage_differs", "stage")
    if workflow == "run":
        if stage in {"generate", "predict", "score"}:
            _link(document, "plan", plan_ref)
        if stage == "calibrate" and "predict" in stage_refs:
            _link(document, "prediction_seal", stage_refs["predict"])
        if stage == "score":
            for key, name in (("prediction_seal", "predict"), ("calibration_seal", "calibrate")):
                if name in stage_refs:
                    _link(document, key, stage_refs[name])
    elif workflow == "bayes-search":
        if stage in {"prepared", "search", "confirm"}:
            _require(document.get("search_sha256") == plan_ref["sha256"],
                     "legacy_lineage_differs", "search_sha256")
        if stage == "selection":
            _require(document.get("selection_uses_confirmation") is False,
                     "unsafe_selection_role", "selection_uses_confirmation")
            if "search" in stage_refs:
                _link(document, "search", stage_refs["search"])
        if stage == "confirm" and "selection" in stage_refs:
            _link(document, "selection", stage_refs["selection"])
    elif workflow == "cross-evaluate":
        if stage in {"prepared", "search", "score"}:
            _require(document.get("campaign_sha256") == plan_ref["sha256"],
                     "legacy_lineage_differs", "campaign_sha256")
        if stage == "predict" and "search" in stage_refs:
            _link(document, "selections", stage_refs["search"])
        if stage == "score" and "predict" in stage_refs:
            _link(document, "confirmation_predictions", stage_refs["predict"])
    else:
        if stage not in {"score", "calibrate", "opening"}:
            _link(document, "plan", plan_ref)
        if stage in {"calibrate", "score"}:
            inputs = document.get("inputs")
            _require(type(inputs) is list, "legacy_lineage_missing", "inputs")
            required = (("predict",) if stage == "calibrate" else
                        ("sample", "attack_fit", "predict", "calibrate"))
            for name in required:
                if name in stage_refs:
                    _require(stage_refs[name] in inputs, "legacy_lineage_differs", "inputs")
        if stage == "opening":
            for field, name in (("prediction", "predict"), ("calibration", "calibrate")):
                _require(name in stage_refs, "opening_stage_required", name)
                _link(document, field, stage_refs[name])
            value = document.get("first_opened_at_utc")
            _require(type(value) is str and re.fullmatch(
                r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,6})?(?:Z|\+00:00)", value
            ) is not None, "opening_timestamp_invalid", "first_opened_at_utc")
            try:
                parsed = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
            except ValueError:
                raise WorkflowReceiptError(
                    "opening_timestamp_invalid", "first_opened_at_utc"
                ) from None
            _require(parsed.utcoffset() == dt.timedelta(0), "opening_timestamp_invalid",
                     "first_opened_at_utc")


def import_workflow(
    root: Path, *, workflow: str, expected_seals: dict[str, dict], context: ImportContext,
    requested_until: str | None = None,
) -> ImportedWorkflow:
    """Verify external historical seals and return a historical/imported sidecar.

    Keys are native stage names in FORMATS; prepare is mandatory. Bayesian search
    also accepts search -> search-NNNN.json. Only explicitly expected stages count
    as attained; files merely present on disk do not create stage/history claims.
    Unknown or missing evidence is not proof that a stage or access never occurred.
    """
    _require(type(workflow) is str and workflow in FORMATS, "unsupported_workflow", "workflow")
    _require(type(context) is ImportContext, "typed_context_required", "context")
    _require(type(expected_seals) is dict and "prepare" in expected_seals,
             "external_plan_required", "expected_seals")
    paths = dict(FORMATS[workflow])
    if workflow == "bayes-search" and "search" in expected_seals:
        _require(type(expected_seals["search"]) is dict, "stage_reference_fields", "search")
        path = expected_seals["search"].get("path")
        _require(type(path) is str and re.fullmatch(r"search-[0-9]{4,}\.json", path) is not None,
                 "unsupported_search_path", "expected_seals.search")
        paths["search"] = path
    _require(set(expected_seals) <= set(paths), "unsupported_stage", "expected_seals")
    requested_stages = (set(paths) - {"prepared", "opening"}) | (
        {"search"} if workflow == "bayes-search" else set()
    )
    _require(requested_until is None or
             (type(requested_until) is str and requested_until in requested_stages),
             "unsupported_stage", "requested_until")
    captured = json.loads(_canonical(expected_seals))
    for stage, reference in captured.items():
        _require(type(reference) is dict and reference.get("path") == paths[stage],
                 "stage_path_differs", "expected_seals")
    # The core uses its canonical plan key for root-to-descendant lineage checks.
    core_expected = {"plan": captured["prepare"],
                     **{key: value for key, value in captured.items() if key != "prepare"}}
    verified = verify_evidence(root, core_expected)
    plan_ref = verified.reference(paths["prepare"])
    plan = verified.json_document(plan_ref["path"])
    _require(type(plan) is dict and type(plan.get("config")) is dict and
             type(plan.get("environment")) is dict, "legacy_plan_fields", "plan")
    source_field = "source_contract" if workflow == "run" else "sources"
    _require(type(plan.get(source_field)) is list and bool(plan[source_field]),
             "legacy_sources_missing", "plan.sources")
    identity = "path" if workflow in {"bayes-search", "cross-evaluate"} else "label"
    names = []
    for record in plan[source_field]:
        _require(type(record) is dict and set(record) == {identity, "sha256", "bytes"},
                 "legacy_source_fields", "plan.sources")
        _require(type(record[identity]) is str and bool(record[identity].strip()) and
                 type(record["bytes"]) is int and record["bytes"] >= 0,
                 "legacy_source_fields", "plan.sources")
        _sha(record["sha256"], "plan.sources.sha256")
        names.append(record[identity])
    _require(len(set(names)) == len(names), "duplicate_legacy_source", "plan.sources")
    for field, value in (("source_sha256", plan[source_field]),
                         ("config_sha256", plan["config"]),
                         ("dependency_sha256", plan["environment"])):
        _require(artifacts.fingerprint(value) == getattr(context, field),
                 "legacy_context_differs", field)
    roles = _roles(workflow, plan)
    _require(roles == sorted(context.roles), "legacy_roles_differ", "roles")
    stage_refs = {stage: verified.reference(paths[stage]) for stage in captured}
    for stage, reference in stage_refs.items():
        document = verified.json_document(reference["path"])
        _require(type(document) is dict, "legacy_metadata_fields", stage)
        _lineage(workflow, stage, document, plan_ref, stage_refs)
    order = list(FORMATS[workflow])
    if "search" in stage_refs and workflow == "bayes-search":
        order.insert(order.index("selection"), "search")
    stages = [stage for stage in order if stage in stage_refs and stage != "opening"]
    predicted = "predict" in stage_refs
    selected = ("selection" in stage_refs if workflow == "bayes-search" else
                "search" in stage_refs if workflow == "cross-evaluate" else False)
    report_stage = "confirm" if workflow == "bayes-search" else "score"
    report = report_stage in stage_refs
    opening = (verified.json_document(paths["opening"]) if "opening" in stage_refs else None)
    result = {
        "schema_version": VERSION, "scope": "historical/imported", "workflow": workflow,
        "legacy_root": str(Path(root).absolute()), "requested_until": requested_until,
        "attained_stage": stages[-1], "verified_stages": stages, "stage_refs": stage_refs,
        "stage_coverage_basis": "explicit_external_expected_seals",
        "historical_precommitment_established": False,
        "plan_ref": plan_ref, "reference_closure": list(verified.references()),
        "reference_closure_namespace": "legacy_root", "original_stage_bytes_rewritten": False,
        "native_declared_roles": roles,
        "bindings": {"source_sha256": context.source_sha256,
                     "config_sha256": context.config_sha256,
                     "dependency_sha256": context.dependency_sha256},
        "prediction_state": "sealed_verified" if predicted else "pending_or_not_verified",
        "selection_state": "sealed_verified" if selected else "not_separately_verified",
        "confirmation_state": ("runner_opening_recorded" if opening else
                               "historical_report_opening_unestablished" if report else
                               "confirmation_pending_or_not_verified"),
        "runner_opening_at_utc": None if opening is None else opening["first_opened_at_utc"],
        "claim_completed": False, "execution_success_inferred": False,
        "hypothesis_preregistration_established": False,
        "human_first_view_established": False, "independent_population_established": False,
        "verification": verified.as_dict(),
    }
    imported = object.__new__(ImportedWorkflow)
    object.__setattr__(imported, "_raw", _canonical(result))
    return imported


def import_run(root: Path, *, expected_seals: dict[str, dict], context: ImportContext,
               requested_until: str | None = None) -> ImportedWorkflow:
    return import_workflow(root, workflow="run", expected_seals=expected_seals,
                           context=context, requested_until=requested_until)


def import_bayes_search(root: Path, *, expected_seals: dict[str, dict], context: ImportContext,
                        requested_until: str | None = None) -> ImportedWorkflow:
    return import_workflow(root, workflow="bayes-search", expected_seals=expected_seals,
                           context=context, requested_until=requested_until)


def import_cross_evaluation(root: Path, *, expected_seals: dict[str, dict], context: ImportContext,
                            requested_until: str | None = None) -> ImportedWorkflow:
    return import_workflow(root, workflow="cross-evaluate", expected_seals=expected_seals,
                           context=context, requested_until=requested_until)


def import_generalization(root: Path, *, expected_seals: dict[str, dict], context: ImportContext,
                          requested_until: str | None = None) -> ImportedWorkflow:
    return import_workflow(root, workflow="generalize", expected_seals=expected_seals,
                           context=context, requested_until=requested_until)


def import_event(imported: ImportedWorkflow, *, event_id: str, actor: str | None,
                 recorded_at_utc: str, previous_hash: str | None) -> dict:
    """Build other-kind metadata; never create an accepting hypothesis transition."""
    _require(type(imported) is ImportedWorkflow, "typed_import_required", "imported")
    event = {"schema_version": EVENT_SCHEMA, "event_id": event_id, "actor": actor,
             "origin": "machine", "event_type": EVENT_TYPE, "previous_hash": previous_hash,
             "recorded_at_utc": recorded_at_utc, "payload": imported.as_dict()}
    return json.loads(canonical_event_bytes(event))


def import_validator(*imports: ImportedWorkflow) -> Callable[[tuple[dict, ...], dict], None]:
    """Validate the captured import payload for a shared writer's explicit registry.

    This binds explicitly supplied verified snapshots, not live filesystem state.
    Supply every prior import when reopening a ledger and all intended new imports.
    It authenticates no actor and does not approve any scientific phase transition.
    """
    _require(bool(imports) and all(type(item) is ImportedWorkflow for item in imports),
             "typed_import_required", "imports")
    accepted = frozenset(item.raw_bytes for item in imports)

    def validate(history: tuple[dict, ...], event: dict) -> None:
        _require(event["event_type"] == EVENT_TYPE and _canonical(event["payload"]) in accepted,
                 "import_payload_differs", "event.payload")

    return validate


def assign_new_output(imported: ImportedWorkflow, output: Path, *, source_sha256: str,
                      config_sha256: str) -> dict:
    """Return a new-output assignment without creating or resuming a run."""
    _require(type(imported) is ImportedWorkflow, "typed_import_required", "imported")
    _sha(source_sha256, "source_sha256")
    _sha(config_sha256, "config_sha256")
    old = Path(imported.as_dict()["legacy_root"]).resolve()
    proposed = Path(output).absolute()
    _require(not any(p.is_symlink() for p in (proposed, *proposed.parents)),
             "unsafe_output", "output")
    new = proposed.resolve()
    _require(not new.exists() and not new.is_relative_to(old) and not old.is_relative_to(new),
             "new_output_required", "output")
    return {"schema_version": "shadow-zoo-workflow-new-output-v1", "output": str(new),
            "previous_import_sha256": imported.sha256,
            "previous_plan_ref": imported.as_dict()["plan_ref"],
            "source_sha256": source_sha256, "config_sha256": config_sha256,
            "resume_authorized": False, "output_created": False}
