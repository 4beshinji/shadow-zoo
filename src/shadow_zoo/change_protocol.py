"""Zoo-original role-specific paired contrasts, with no runner or ledger writer.

Declarations and captured bytes establish local consistency, not authorization,
actual exposure history, causal identification or scientific method approval.
"""

from __future__ import annotations

import hashlib
import json
import math
from collections.abc import Callable
from dataclasses import dataclass

from .hypothesis_workflow import HypothesisSpec

VERSION = "shadow-zoo-change-v1"
ROLES = ("attack", "generator", "defense")
KINDS = ("feature", "objective", "algorithm", "composition")
RNG_WARNING = "Equal seed values across algorithms do not guarantee equal random trajectories."


class ChangeProtocolError(ValueError):
    """Stable rejection without caller data in the diagnostic."""

    def __init__(self, code: str, field: str):
        self.code, self.field = code, field
        super().__init__(f"{code}: {field}")


def _fail(code, field):
    raise ChangeProtocolError(code, field)


def _fields(value, keys, field):
    if type(value) is not dict or set(value) != set(keys):
        _fail("fields_differ", field)


def _text(value, field):
    if type(value) is not str or not value.strip() or "\x00" in value:
        _fail("invalid_text", field)


def _sha(value, field):
    if (
        type(value) is not str
        or len(value) != 64
        or any(c not in "0123456789abcdef" for c in value)
    ):
        _fail("invalid_sha256", field)


def _plain(value, ancestors=frozenset()):
    if value is None or type(value) in (bool, str, int):
        return value
    if type(value) is float:
        if not math.isfinite(value):
            _fail("nonfinite_json", "snapshot")
        return value
    if type(value) not in (dict, list) or id(value) in ancestors:
        _fail("not_native_json", "snapshot")
    ancestors = ancestors | {id(value)}
    if type(value) is list:
        return [_plain(v, ancestors) for v in value]
    if any(type(k) is not str for k in value):
        _fail("nonstring_key", "snapshot")
    return {k: _plain(v, ancestors) for k, v in value.items()}


def _bytes(value):
    try:
        return json.dumps(
            _plain(value),
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        ).encode()
    except (UnicodeError, RecursionError):
        _fail("invalid_json", "snapshot")


def _same(a, b):
    return _bytes(a) == _bytes(b)


def _hash(value):
    return hashlib.sha256(_bytes(value)).hexdigest()


def _seed(value, field):
    if type(value) is not int or value < 0:
        _fail("invalid_seed", field)


def _game(value, field):
    _fields(value, {"task", "unit", "estimand", "definition"}, field)
    combinations = {
        "MIA": {"membership_inference"},
        "AIA": {"attribute_prediction", "background_only_prediction"},
        "causal": {"inclusion_effect"},
        "downstream": {"downstream_utility"},
    }
    if type(value["task"]) is not str or value["task"] not in combinations:
        _fail("unknown_game", field)
    if (
        value["unit"] not in ("row", "group")
        or type(value["estimand"]) is not str
        or value["estimand"] not in combinations[value["task"]]
    ):
        _fail("incompatible_game", field)
    _text(value["definition"], field + ".definition")


def _artifact(value, field):
    _fields(value, {"sha256", "order_sha256", "rows"}, field)
    _sha(value["sha256"], field + ".sha256")
    _sha(value["order_sha256"], field + ".order_sha256")
    if type(value["rows"]) is not int or value["rows"] < 0:
        _fail("invalid_rows", field)


def _component(value, field):
    _fields(
        value, {"method_id", "source_sha256", "dependency_sha256", "settings", "interface"}, field
    )
    _text(value["method_id"], field + ".method_id")
    for name in ("source_sha256", "dependency_sha256"):
        _sha(value[name], field + "." + name)
    if type(value["settings"]) is not dict:
        _fail("invalid_settings", field)
    interface = value["interface"]
    _fields(
        interface,
        {
            "input_contract_sha256",
            "prediction_scale",
            "ties",
            "fallback",
            "fit_roles",
            "predict_roles",
        },
        field + ".interface",
    )
    _sha(interface["input_contract_sha256"], field + ".interface.input_contract_sha256")
    for name in ("prediction_scale", "ties", "fallback"):
        _text(interface[name], field + ".interface." + name)
    for name in ("fit_roles", "predict_roles"):
        _strings(interface[name], field + ".interface." + name, nonempty=False)


def _strings(value, field, *, nonempty=True):
    if type(value) is not list or (nonempty and not value):
        _fail("invalid_list", field)
    for item in value:
        _text(item, field)
    if len(set(value)) != len(value):
        _fail("duplicate_entry", field)


def _arm(value, field):
    _fields(
        value,
        {
            "arm_id",
            "components",
            "game",
            "visible_inputs",
            "calibration_contract",
            "artifacts",
            "seeds",
            "rng_mapping",
        },
        field,
    )
    _text(value["arm_id"], field + ".arm_id")
    _fields(value["components"], ROLES, field + ".components")
    for role in ROLES:
        _component(value["components"][role], field + ".components." + role)
    _game(value["game"], field + ".game")
    if type(value["visible_inputs"]) is not dict or not value["visible_inputs"]:
        _fail("invalid_visible_inputs", field)
    for role, contract in value["visible_inputs"].items():
        _text(role, field + ".visible_inputs.role")
        _sha(contract, field + ".visible_inputs.contract")
    calibration = value["calibration_contract"]
    _fields(
        calibration,
        {"id", "source_sha256", "settings", "input_contract_sha256"},
        field + ".calibration_contract",
    )
    _text(calibration["id"], field + ".calibration_contract.id")
    for name in ("source_sha256", "input_contract_sha256"):
        _sha(calibration[name], field + ".calibration_contract." + name)
    if type(calibration["settings"]) is not dict:
        _fail("invalid_settings", field + ".calibration_contract.settings")
    _fields(value["artifacts"], {"member", "background", "query", "release"}, field + ".artifacts")
    for role, artifact in value["artifacts"].items():
        _artifact(artifact, field + ".artifacts." + role)
    _fields(value["seeds"], {"split", "processing"}, field + ".seeds")
    _seed(value["seeds"]["split"], field + ".seeds.split")
    _fields(value["seeds"]["processing"], ROLES, field + ".seeds.processing")
    _fields(value["rng_mapping"], ROLES, field + ".rng_mapping")
    for role in ROLES:
        _seed(value["seeds"]["processing"][role], field + ".seeds.processing." + role)
        rng = value["rng_mapping"][role]
        _fields(
            rng,
            {"algorithm", "stream_id", "seed", "correspondence_key"},
            field + ".rng_mapping." + role,
        )
        for name in ("algorithm", "stream_id", "correspondence_key"):
            _text(rng[name], field + ".rng_mapping." + role + "." + name)
        _seed(rng["seed"], field + ".rng_mapping." + role + ".seed")
        if rng["seed"] != value["seeds"]["processing"][role]:
            _fail("rng_seed_differs", field + ".rng_mapping." + role)


def _metric(value, kind, game):
    _fields(
        value,
        {
            "semantic_id",
            "game",
            "target",
            "role",
            "unit",
            "weighting",
            "scale",
            "formula",
            "direction",
        },
        "metric",
    )
    for name in ("semantic_id", "target", "role", "weighting", "scale", "formula"):
        _text(value[name], "metric." + name)
    _game(value["game"], "metric.game")
    if value["unit"] != value["game"]["unit"]:
        _fail("metric_unit_differs", "metric.unit")
    if value["direction"] not in ("higher_is_better", "lower_is_better"):
        _fail("invalid_direction", "metric.direction")
    if kind == "privacy":
        if not _same(value["game"], game) or game["task"] == "downstream":
            _fail("metric_game_differs", "metric.game")
    elif value["game"]["task"] != "downstream":
        _fail("utility_game_required", "metric.game")


def _record(value, hypothesis):
    _fields(
        value,
        {
            "schema_version",
            "change_id",
            "hypothesis_ref",
            "parent",
            "child",
            "changed_sides",
            "changes",
            "expected_action",
            "baseline_reason",
            "comparison",
            "metrics",
        },
        "record",
    )
    if value["schema_version"] != VERSION:
        _fail("unsupported_version", "record")
    for name in ("change_id", "expected_action", "baseline_reason"):
        _text(value[name], name)
    _fields(value["hypothesis_ref"], {"hypothesis_id", "spec_sha256"}, "hypothesis_ref")
    if type(hypothesis) is not HypothesisSpec or value["hypothesis_ref"] != {
        "hypothesis_id": hypothesis.as_dict()["hypothesis_id"],
        "spec_sha256": hypothesis.sha256,
    }:
        _fail("hypothesis_binding_differs", "hypothesis_ref")
    _strings(value["changed_sides"], "changed_sides")
    if not set(value["changed_sides"]) <= set(ROLES):
        _fail("unknown_side", "changed_sides")
    changes = value["changes"]
    if type(changes) is not list or not changes:
        _fail("invalid_changes", "changes")
    for change in changes:
        _fields(change, {"kind", "symbols", "expected_action", "details"}, "changes")
        if type(change["kind"]) is not str or change["kind"] not in KINDS:
            _fail("unknown_change_kind", "changes")
        _strings(change["symbols"], "changes.symbols")
        _text(change["expected_action"], "changes.expected_action")
        if type(change["details"]) is not dict or not change["details"]:
            _fail("missing_change_details", "changes.details")
    if len({c["kind"] for c in changes}) != len(changes):
        _fail("duplicate_change_kind", "changes")
    comparison = value["comparison"]
    _fields(comparison, {"kind", "ablation"}, "comparison")
    if comparison["kind"] not in ("single", "bundle", "ablation"):
        _fail("unknown_comparison_kind", "comparison")
    if comparison["kind"] == "single" and (len(changes) != 1 or len(value["changed_sides"]) != 1):
        _fail("bundle_required", "comparison")
    if comparison["kind"] == "ablation":
        _fields(
            comparison["ablation"],
            {"reference_bundle_sha256", "component", "definition"},
            "comparison.ablation",
        )
        _sha(comparison["ablation"]["reference_bundle_sha256"], "comparison.ablation")
        for name in ("component", "definition"):
            _text(comparison["ablation"][name], "comparison.ablation." + name)
    elif comparison["ablation"] is not None:
        _fail("unexpected_ablation", "comparison")
    for name in ("parent", "child"):
        _arm(value[name], name)
    if value["parent"]["arm_id"] == value["child"]["arm_id"]:
        _fail("duplicate_arm_id", "arm_id")
    _fields(value["metrics"], {"privacy", "utility"}, "metrics")
    seen = set()
    for kind, metrics in value["metrics"].items():
        if type(metrics) is not list or (kind == "privacy" and not metrics):
            _fail("invalid_metric_vector", "metrics." + kind)
        for metric in metrics:
            _metric(metric, kind, value["parent"]["game"])
            if metric["semantic_id"] in seen:
                _fail("duplicate_semantic_id", "metrics")
            seen.add(metric["semantic_id"])


@dataclass(frozen=True, init=False)
class ChangeRecord:
    """Immutable full configuration record bound to a validated U01 hypothesis."""

    _raw: bytes

    def __init__(self, value: dict, *, hypothesis: HypothesisSpec):
        raw = _bytes(value)
        _record(json.loads(raw), hypothesis)
        object.__setattr__(self, "_raw", raw)

    def as_dict(self) -> dict:
        return json.loads(self._raw)

    @property
    def sha256(self) -> str:
        return hashlib.sha256(self._raw).hexdigest()


@dataclass(frozen=True, init=False)
class ContrastPlan:
    """Validated paired design. Construct with plan_contrast, not a new runner."""

    _raw: bytes

    def as_dict(self) -> dict:
        return json.loads(self._raw)

    @property
    def sha256(self) -> str:
        return hashlib.sha256(self._raw).hexdigest()


def plan_contrast(record: ChangeRecord) -> ContrastPlan:
    """Apply role-specific fixed inputs and preserve release as a treatment."""
    if type(record) is not ChangeRecord:
        _fail("typed_record_required", "record")
    data = record.as_dict()
    parent, child = data["parent"], data["child"]
    sides = set(data["changed_sides"])
    for field in ("game", "visible_inputs", "calibration_contract"):
        if not _same(parent[field], child[field]):
            _fail("paired_contract_differs", field)
    for role in ROLES:
        changed = not _same(parent["components"][role], child["components"][role])
        if changed != (role in sides):
            _fail("changed_side_differs", "components." + role)
        if role not in sides and not _same(parent["rng_mapping"][role], child["rng_mapping"][role]):
            _fail("unchanged_rng_differs", "rng_mapping." + role)
    release_treatment = bool(sides & {"generator", "defense"})
    fixed = (
        ("member", "background", "query")
        if release_treatment
        else ("release", "background", "query")
    )
    for role in fixed:
        if not _same(parent["artifacts"][role], child["artifacts"][role]):
            _fail("paired_artifact_differs", "artifacts." + role)
    if release_treatment:
        if not _same(parent["seeds"], child["seeds"]):
            _fail("paired_seed_differs", "seeds")
        for role in ROLES:
            if (
                parent["rng_mapping"][role]["correspondence_key"]
                != child["rng_mapping"][role]["correspondence_key"]
            ):
                _fail("rng_correspondence_differs", "rng_mapping." + role)
    result = object.__new__(ContrastPlan)
    object.__setattr__(
        result,
        "_raw",
        _bytes(
            {
                "schema_version": VERSION,
                "record_sha256": record.sha256,
                "record": data,
                "fixed_artifacts": list(fixed),
                "release_is_treatment": release_treatment,
                "rng_warning": RNG_WARNING,
                "component_causal_effects_inferred": False,
                "method_connections_approved": False,
                "context_authenticated": False,
            }
        ),
    )
    return result


@dataclass(frozen=True, init=False)
class SealedContrast:
    """All prediction bytes captured before an evaluator callback can run.

    This is a process-local ordering guarantee. It neither knows prior external
    observations nor authenticates the scorer, artifacts or supplied declarations.
    """

    _plan: ContrastPlan
    _predictions: tuple[tuple[str, bytes], ...]
    _raw: bytes

    def as_dict(self) -> dict:
        return json.loads(self._raw)

    def evaluate(self, scorer: Callable[[str, bytes, dict], dict]) -> dict:
        """Score every captured arm, then report child-parent per semantic ID.

        The trusted evaluator owns labels and metric calculations. It receives
        immutable prediction bytes and a detached seal reference, never a method
        worker. No values of different definitions/scales are combined.
        """
        if not callable(scorer):
            _fail("scorer_required", "scorer")
        plan = self._plan.as_dict()
        record = plan["record"]
        definitions = record["metrics"]["privacy"] + record["metrics"]["utility"]
        ids = {m["semantic_id"] for m in definitions}
        scores = {}
        for arm_id, content in self._predictions:
            scored = scorer(arm_id, content, self.as_dict()["arms"][arm_id])
            if type(scored) is not dict or set(scored) != ids:
                _fail("metric_ids_differ", "scorer")
            captured = json.loads(_bytes(scored))
            for value in captured.values():
                if value is not None:
                    try:
                        finite = type(value) in (int, float) and math.isfinite(value)
                    except OverflowError:
                        finite = False
                    if not finite:
                        _fail("invalid_metric_value", "scorer")
            scores[arm_id] = captured
        parent, child = record["parent"]["arm_id"], record["child"]["arm_id"]
        differences = {"privacy": [], "utility": []}
        for kind in differences:
            for metric in record["metrics"][kind]:
                identifier = metric["semantic_id"]
                a, b = scores[parent][identifier], scores[child][identifier]
                difference = None if a is None or b is None else b - a
                if difference is not None:
                    try:
                        finite = math.isfinite(difference)
                    except OverflowError:
                        finite = False
                    if not finite:
                        _fail("nonfinite_difference", "metric")
                differences[kind].append(
                    {
                        "semantic_id": identifier,
                        "semantic_sha256": _hash(metric),
                        "estimand_id": metric_identity(metric),
                        "definition": metric,
                        "parent": a,
                        "child": b,
                        "child_minus_parent": difference,
                        "status": "not_evaluated" if difference is None else "evaluated",
                    }
                )
        utility_evaluated = bool(differences["utility"]) and all(
            m["status"] == "evaluated" for m in differences["utility"]
        )
        return {
            "schema_version": VERSION,
            "plan_sha256": self._plan.sha256,
            "seal": self.as_dict(),
            "differences": differences,
            "utility_status": "utility_evaluated" if utility_evaluated else "utility_not_evaluated",
            "utility_superiority_claimed": False,
            "effect_scope": record["comparison"]["kind"] + "_contrast",
            "component_causal_effects_inferred": False,
            "context_authenticated": False,
        }


def seal_predictions(plan: ContrastPlan, contents: dict[str, bytes]) -> SealedContrast:
    """Capture both complete arms with their planned query order before scoring."""
    if type(plan) is not ContrastPlan:
        _fail("typed_plan_required", "plan")
    record = plan.as_dict()["record"]
    arms = (record["parent"], record["child"])
    if type(contents) is not dict or set(contents) != {a["arm_id"] for a in arms}:
        _fail("all_arm_predictions_required", "contents")
    captured = []
    references = {}
    for arm in arms:
        identity = arm["arm_id"]
        content = contents[identity]
        if type(content) is not bytes or not content:
            _fail("nonempty_prediction_bytes_required", "contents")
        captured.append((identity, content))
        references[identity] = {
            "prediction_sha256": hashlib.sha256(content).hexdigest(),
            "bytes": len(content),
            "query": arm["artifacts"]["query"],
            "plan_sha256": plan.sha256,
        }
    result = object.__new__(SealedContrast)
    object.__setattr__(result, "_plan", plan)
    object.__setattr__(result, "_predictions", tuple(captured))
    object.__setattr__(
        result,
        "_raw",
        _bytes(
            {
                "schema_version": VERSION,
                "plan_sha256": plan.sha256,
                "all_arms_sealed": True,
                "arms": references,
                "ordering_scope": "local_capture_before_scorer_callback",
            }
        ),
    )
    return result


def metric_identity(metric: dict) -> str:
    """Context-bound identity: display names alone are never an estimand ID."""
    snapshot = json.loads(_bytes(metric))
    if type(snapshot) is not dict or "game" not in snapshot:
        _fail("invalid_metric", "metric")
    _game(snapshot["game"], "metric.game")
    kind = "utility" if snapshot["game"]["task"] == "downstream" else "privacy"
    _metric(snapshot, kind, snapshot["game"])
    return "shadow-zoo-change-estimand-v1:" + _hash(snapshot)


def require_same_estimand(left: dict, right: dict) -> None:
    """Reject joins across metric, game, unit, role, target or scale changes."""
    if metric_identity(left) != metric_identity(right):
        _fail("estimand_differs", "metric")
