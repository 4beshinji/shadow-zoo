"""Read-only native workflow contracts; importing this module performs no I/O."""

from __future__ import annotations

from dataclasses import asdict, dataclass

SCHEMA_VERSION = "shadow-zoo-workflows-v1"


@dataclass(frozen=True)
class WorkflowDescription:
    """A static description, never a run status or an authorization to execute."""

    name: str
    command: str
    stages: tuple[str, ...]
    default_until: str
    anchor_artifact: str
    hash_target: str
    anchor_payload: tuple[str, ...]
    resume: str
    child_stage_mapping: tuple[tuple[str, str], ...] = ()
    notes: tuple[str, ...] = ()

    def as_dict(self) -> dict:
        """Return detached, JSON-compatible metadata."""
        value = asdict(self)
        value["stages"] = list(self.stages)
        value["anchor_payload"] = list(self.anchor_payload)
        value["child_stage_mapping"] = dict(self.child_stage_mapping)
        value["notes"] = list(self.notes)
        return value


_RUN_STAGES = ("prepare", "generate", "predict", "calibrate", "score")
_DESCRIPTIONS = (
    WorkflowDescription(
        "run",
        "run",
        _RUN_STAGES,
        "score",
        "plan.lock.json",
        "SHA-256 of the complete plan.lock.json file bytes",
        (
            "config/schema/custody",
            "source_contract/snapshots/environment/adapters",
            "external_sources/episodes and their leaf references",
            "native task-specific information, identity and group protocol bindings when present",
        ),
        "Rerun the same config/output through --until; retained plan, inputs, source, "
        "environment and immutable receipts must agree. --anchor requires an existing plan.",
    ),
    WorkflowDescription(
        "matrix",
        "matrix",
        _RUN_STAGES,
        "score",
        "matrix.lock.json",
        "SHA-256 of the complete matrix.lock.json file bytes",
        (
            "config and expanded cells",
            "driver source reference",
            "effective_outer_workers",
            "seed_policy/validation_contract/method_count_is_not_cell_count",
        ),
        "Rerun the same config/output; the matrix binding and each child run are verified. "
        "--anchor requires an existing matrix lock.",
        (
            ("prepare", "all cells -> run.prepare"),
            ("generate", "all cells -> run.prepare, then all -> run.generate"),
            ("predict", "all cells -> run.prepare, then all -> run.predict"),
            (
                "calibrate",
                "all cells -> run.predict, publish predictions.json, then all -> run.calibrate",
            ),
            ("score", "all cells -> run.predict, publish predictions.json, then all -> run.score"),
        ),
    ),
    WorkflowDescription(
        "generalize",
        "generalize",
        (
            "prepare",
            "generator_fit",
            "sample",
            "features",
            "attack_fit",
            "predict",
            "calibrate",
            "score",
        ),
        "score",
        "plan.lock.json",
        "SHA-256 of the complete plan.lock.json file bytes",
        (
            "config/sources/environment/adapters",
            "worlds and leaf references",
            "schema/external_sources/snapshots/information-boundary metadata",
        ),
        "Rerun the same config/output; the plan contract, input leaves and task receipts "
        "must agree. --anchor requires an existing prepared plan.",
    ),
    WorkflowDescription(
        "study",
        "release-study",
        ("prepare", "predict", "score"),
        "score",
        "study.lock.json",
        "SHA-256 of the complete study.lock.json file bytes",
        ("config", "reference to the underlying generalization plan.lock.json"),
        "Rerun the same config/output; prepare verifies the underlying generalization "
        "plan and seals the study binding; retained prediction/report seals are verified. "
        "The caller anchor is compared after preparation and study sealing.",
        (("prepare", "generalize.prepare"),),
        (
            "A completed study report can be returned by a later predict invocation; "
            "the requested outer stage is still predict.",
        ),
    ),
    WorkflowDescription(
        "bayes",
        "bayes-search",
        ("prepare", "search", "selection", "confirm"),
        "confirm",
        "search.lock.json",
        "SHA-256 of the complete search.lock.json file bytes",
        (
            "config/environment",
            "references to all package Python sources",
            "effective_workers/threads_per_worker/memory_reserve_gib",
        ),
        "Rerun the same config/output; immutable proposals/observations and child runs "
        "must agree. --anchor requires an existing search lock.",
        (
            ("prepare", "all development and confirmation cells -> run.prepare"),
            (
                "search",
                "sequential development evaluation through the requested total observation count",
            ),
            ("selection", "full development budget, then selection.json"),
            ("confirm", "selection, then selected/baseline confirmation evaluation"),
        ),
        (
            "--trial-limit is a total observation count, only valid with --until search; "
            "it must be an integer from 1 through optimizer.trial_count. "
            "Resuming 3 -> 5 requests five total observations, not five additional observations.",
        ),
    ),
    WorkflowDescription(
        "cross",
        "cross-evaluate",
        ("prepare", "search", "predict", "score"),
        "score",
        "campaign.lock.json",
        "SHA-256 of the complete campaign.lock.json file bytes",
        (
            "config and CSV train/test input references",
            "references to all package Python sources",
            "environment/threads_per_worker",
        ),
        "Rerun the same config/output; the campaign binding and child artifacts must agree. "
        "--anchor requires an existing campaign lock.",
        (
            ("prepare", "bayesian task -> bayes.prepare; fixed task -> both matrices.prepare"),
            (
                "search",
                "bayesian task -> bayes.selection; fixed task -> development matrix.score "
                "and fixed selection.json; seal all selections.json",
            ),
            (
                "predict",
                "all selected/baseline confirmation cells -> run.predict; "
                "seal confirmation-predictions.json",
            ),
            ("score", "bayesian task -> bayes.confirm; fixed task -> confirmation matrix.score"),
        ),
        (
            "search finishes every child selection and seals selections.json; "
            "it is not the child Bayesian search-only stage.",
            "All selections and confirmation predictions are sealed before confirmation scoring.",
        ),
    ),
)


def workflow_names() -> tuple[str, ...]:
    """Return logical names in the public listing order."""
    return tuple(item.name for item in _DESCRIPTIONS)


def describe_workflows(name: str | None = None) -> dict:
    """Describe all workflows or one logical/CLI name without inspecting a run."""
    selected = _DESCRIPTIONS
    if name is not None:
        selected = tuple(item for item in selected if name in (item.name, item.command))
        if not selected:
            raise ValueError(f"Unknown workflow: {name}")
    return {"schema_version": SCHEMA_VERSION, "workflows": [item.as_dict() for item in selected]}
