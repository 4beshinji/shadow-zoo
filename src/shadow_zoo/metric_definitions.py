"""Versioned metadata identities for point, downstream and selector metrics.

Definitions do not calculate metrics, authorize inputs or establish causal claims.
Every game and target is explicitly supplied by the evaluator. Existing numeric
outputs can be annotated without altering their values or frozen run artifacts.
"""

from __future__ import annotations

import copy
import json
import math
from dataclasses import dataclass
from types import MappingProxyType

VERSION = "shadow-zoo-metric-definition-v1"


class MetricDefinitionError(ValueError):
    """A diagnostic without metric values, targets or game contents."""

    def __init__(self, reason: str, field: str):
        self.reason, self.field = reason, field
        super().__init__(f"{reason}: {field}")


def _text(value: object, field: str) -> str:
    if type(value) is not str or not value.strip():
        raise MetricDefinitionError("invalid_definition", field)
    return value


def _game_bytes(value: object) -> bytes:
    def check(item, ancestors):
        if item is None or type(item) in (str, bool, int):
            return
        if type(item) is float:
            if not math.isfinite(item):
                raise MetricDefinitionError("invalid_definition", "game")
            return
        if type(item) not in (dict, list) or id(item) in ancestors:
            raise MetricDefinitionError("invalid_definition", "game")
        ancestors = ancestors | {id(item)}
        if type(item) is dict:
            if any(type(key) is not str for key in item):
                raise MetricDefinitionError("invalid_definition", "game")
            children = item.values()
        else:
            children = item
        for child in children:
            check(child, ancestors)

    if type(value) is not dict or not value:
        raise MetricDefinitionError("missing_context", "game")
    check(value, set())
    try:
        return json.dumps(
            value,
            sort_keys=True,
            ensure_ascii=False,
            separators=(",", ":"),
            allow_nan=False,
        ).encode("utf-8")
    except (ValueError, UnicodeError) as error:
        raise MetricDefinitionError("invalid_definition", "game") from error


@dataclass(frozen=True)
class _Template:
    metric_id: str
    revision: int
    unit: str
    weighting: str
    prediction_kind: str
    claim_scope: str
    roles: tuple[str, ...]
    formula: str


def _templates() -> dict:
    result = {}
    for unit in ("record", "group"):
        weighting = (
            "equal_record"
            if unit == "record"
            else "equal_group_then_record_within_group"
        )
        formulas = {
            "accuracy": "mean_i(1[pred_i=truth_i])"
            if unit == "record"
            else "mean_g(mean_i_in_g(1[pred_i=truth_i]))",
            "error": "1-accuracy",
            "mae": "mean_i(abs(pred_i-truth_i))"
            if unit == "record"
            else "mean_g(mean_i_in_g(abs(pred_i-truth_i)))",
            "rmse": "sqrt(mean_i((pred_i-truth_i)^2))"
            if unit == "record"
            else "sqrt(mean_g(mean_i_in_g((pred_i-truth_i)^2)))",
        }
        for nonmember in (False, True):
            prefix = "aia.nonmember_prediction" if nonmember else "aia.point_prediction"
            roles = (
                ("nonmember", "rare_nonmember")
                if nonmember
                else ("all", "member", "rare_member")
            )
            for name, formula in formulas.items():
                identifier = f"{prefix}.{unit}.{name}"
                result[identifier, 1] = _Template(
                    identifier,
                    1,
                    unit,
                    weighting,
                    "point",
                    "attribute_prediction",
                    roles,
                    formula,
                )
    # Z10 requires mean-of-root estimates to have a distinct estimand identity.
    # Existing RMSE definitions above retain sqrt-after-weighted-square semantics.
    for unit in ("record", "group"):
        for nonmember in (False, True):
            prefix = "aia.nonmember_prediction" if nonmember else "aia.point_prediction"
            roles = (
                ("nonmember", "rare_nonmember")
                if nonmember
                else ("all", "member", "rare_member")
            )
            identifier = f"{prefix}.{unit}.mean_rmse"
            formula = (
                "mean_r(sqrt(mean_i_in_r((pred_i-truth_i)^2)))"
                if unit == "record"
                else "mean_g(sqrt(mean_i_in_g((pred_i-truth_i)^2)))"
            )
            result[identifier, 1] = _Template(
                identifier,
                1,
                unit,
                "equal_release_then_record"
                if unit == "record"
                else "equal_group_then_root_of_record_mse",
                "point",
                "attribute_prediction",
                roles,
                formula,
            )
    for name in ("accuracy", "error", "mae", "rmse"):
        identifier = f"utility.downstream_control.record.{name}"
        formula = result[f"aia.point_prediction.record.{name}", 1].formula
        result[identifier, 1] = _Template(
            identifier,
            1,
            "record",
            "equal_record",
            "downstream_point",
            "downstream_control_prediction",
            ("control",),
            formula,
        )
    # Raw categorical log loss and the S01 utility clipped policy are distinct.
    # These metadata entries do not implement or authorize a probability scorer.
    for nonmember in (False, True):
        prefix = (
            "aia.nonmember_categorical_probability"
            if nonmember
            else "aia.categorical_probability"
        )
        identifier = f"{prefix}.record.log_loss_raw"
        roles = (
            ("nonmember", "rare_nonmember")
            if nonmember
            else ("all", "member", "rare_member")
        )
        result[identifier, 1] = _Template(
            identifier,
            1,
            "record",
            "equal_record",
            "categorical_probability",
            "attribute_distribution_prediction",
            roles,
            "mean_i(-ln(p_i[truth_i]));natural_log;unclipped;"
            "p_truth=0:positive_infinity;unknown_truth:unknown_class;"
            "probability_range=[0,1];row_sum_atol=1e-12;rtol=0;no_normalization",
        )
    identifier = "utility.class_probability.record.log_loss_clip_eps1e_15"
    result[identifier, 1] = _Template(
        identifier,
        1,
        "record",
        "equal_record",
        "class_probability",
        "downstream_control_prediction",
        ("control",),
        "mean_i(-ln(clip(p_i[truth_i],1e-15,1-1e-15)));natural_log;"
        "float64;validate_before_loss_clip;raw_probabilities_retained;"
        "probability_range=[0,1];row_sum_atol=1e-12;rtol=0;no_normalization;"
        "unknown_truth:whole_batch_unscored;single_class_universe:unscored",
    )
    # Existing tabular.membership_metrics on row scores or declared group scores.
    # Game context preserves the actual score reducer/calibration; no person claim.
    for unit in ("record", "group"):
        prefix = f"mia.membership.{unit}"
        scope = (
            "row_membership_inference"
            if unit == "record"
            else "declared_group_membership_inference"
        )
        formulas = {
            "auroc": "P(score_member>score_nonmember)+0.5*P(score_member=score_nonmember)",
            "tpr": "sum(1[score>sealed_threshold] within member_role)/support(member_role)",
            "fpr": "sum(1[score>sealed_threshold] within nonmember_role)/support(nonmember_role)",
        }
        for metric, formula in formulas.items():
            roles = (
                ("all",)
                if metric == "auroc"
                else (
                    ("member", "rare_member")
                    if metric == "tpr"
                    else ("nonmember", "rare_nonmember")
                )
            )
            kind = "membership_score" if metric == "auroc" else "membership_decision"
            weighting = (
                "equal_member_nonmember_pair"
                if metric == "auroc"
                else f"equal_{unit}_within_role"
            )
            identifier = f"{prefix}.{metric}"
            result[identifier, 1] = _Template(
                identifier, 1, unit, weighting, kind, scope, roles, formula
            )
            summary_role = (
                ("all",)
                if metric == "auroc"
                else (("member",) if metric == "tpr" else ("nonmember",))
            )
            identifier = f"{prefix}.mean_fold_{metric}"
            result[identifier, 1] = _Template(
                identifier,
                1,
                unit,
                "equal_fold",
                kind,
                scope,
                summary_role,
                f"mean_fold({formula} evaluated separately within each fold)",
            )
            if unit == "record":
                identifier = f"{prefix}.mean_population_{metric}"
                result[identifier, 1] = _Template(
                    identifier,
                    1,
                    unit,
                    "equal_release_within_population_then_equal_population",
                    kind,
                    scope,
                    summary_role,
                    f"mean_declared_population(mean_observed_release({formula}))",
                )
    # Legacy attribute_evaluation mean_loss averages the selected fold loss.
    for unit in ("record", "group"):
        for nonmember in (False, True):
            prefix = "aia.nonmember_prediction" if nonmember else "aia.point_prediction"
            roles = ("nonmember",) if nonmember else ("member",)
            for metric in ("mae", "rmse", "error"):
                identifier = f"{prefix}.{unit}.mean_fold_{metric}"
                source_formula = result[f"{prefix}.{unit}.{metric}", 1].formula
                result[identifier, 1] = _Template(
                    identifier,
                    1,
                    unit,
                    "equal_fold",
                    "point",
                    "attribute_prediction",
                    roles,
                    f"mean_fold({source_formula} evaluated separately within each fold)",
                )
    identifier = "selector.selection_world_auroc"
    result[identifier, 1] = _Template(
        identifier,
        1,
        "selection_world_query_pair",
        "equal_positive_negative_pair_within_world",
        "membership_score",
        "selector_training_target",
        ("selection",),
        "P(score_member>score_nonmember)+0.5*P(score_member=score_nonmember),within_selection_world",
    )
    return result


_REGISTRY = MappingProxyType(_templates())
# Display/API aliases are explicit and versioned; bare accuracy/utility are ambiguous.
ALIASES = MappingProxyType(
    {"selection_world_auc": ("selector.selection_world_auroc", 1)}
)
_FIELDS = {
    "schema_version",
    "metric_id",
    "revision",
    "target",
    "role",
    "prediction_kind",
    "unit",
    "weighting",
    "game",
    "claim_scope",
    "formula",
}


@dataclass(frozen=True, init=False)
class MetricDefinition:
    """An immutable canonical snapshot with no inferred target or game context."""

    _payload: bytes

    def __init__(self, value: dict):
        if type(value) is not dict or set(value) != _FIELDS:
            raise MetricDefinitionError("invalid_definition", "fields")
        if value["schema_version"] != VERSION:
            raise MetricDefinitionError("unsupported_definition", "schema_version")
        identifier = _text(value["metric_id"], "metric_id")
        if type(value["revision"]) is not int or value["revision"] < 1:
            raise MetricDefinitionError("unsupported_definition", "revision")
        template = _REGISTRY.get((identifier, value["revision"]))
        if template is None:
            raise MetricDefinitionError(
                "unsupported_definition", "metric_id_or_revision"
            )
        _text(value["target"], "target")
        if value["role"] not in template.roles:
            raise MetricDefinitionError("invalid_definition", "role")
        for field in ("unit", "weighting", "prediction_kind", "claim_scope", "formula"):
            if type(value[field]) is not str or value[field] != getattr(
                template, field
            ):
                raise MetricDefinitionError("invalid_definition", field)
        game = json.loads(_game_bytes(value["game"]))
        detached = {**value, "game": game}
        object.__setattr__(
            self,
            "_payload",
            json.dumps(
                detached,
                sort_keys=True,
                ensure_ascii=False,
                separators=(",", ":"),
                allow_nan=False,
            ).encode("utf-8"),
        )

    def as_dict(self) -> dict:
        return json.loads(self._payload)


def definition(
    metric_id: str, *, target: str, role: str, game: dict, revision: int = 1
) -> MetricDefinition:
    """Resolve a registered ID and revision; aliases require an explicit lookup."""
    if type(metric_id) is not str or type(revision) is not int:
        raise MetricDefinitionError("unsupported_definition", "metric_id_or_revision")
    template = _REGISTRY.get((metric_id, revision))
    if template is None:
        raise MetricDefinitionError("unsupported_definition", "metric_id_or_revision")
    return MetricDefinition(
        {
            "schema_version": VERSION,
            "metric_id": metric_id,
            "revision": revision,
            "target": target,
            "role": role,
            "game": game,
            **{
                field: getattr(template, field)
                for field in (
                    "prediction_kind",
                    "unit",
                    "weighting",
                    "claim_scope",
                    "formula",
                )
            },
        }
    )


def require_same_definition(
    left: MetricDefinition | dict, right: MetricDefinition | dict
) -> None:
    """Reject incompatible joins before looking at values or display labels."""
    a = left if type(left) is MetricDefinition else MetricDefinition(left)
    b = right if type(right) is MetricDefinition else MetricDefinition(right)
    av, bv = a.as_dict(), b.as_dict()
    for field in (
        "target",
        "role",
        "unit",
        "weighting",
        "prediction_kind",
        "game",
        "metric_id",
        "revision",
        "claim_scope",
        "formula",
    ):
        # JSON comparison distinguishes native booleans/numbers in game context.
        if json.dumps(av[field], sort_keys=True) != json.dumps(
            bv[field], sort_keys=True
        ):
            raise MetricDefinitionError("definition_mismatch", field)


def annotate_metrics(values: dict, definitions: dict[str, MetricDefinition]) -> dict:
    """Return an explicit opt-in metadata envelope, retaining legacy values."""
    if type(values) is not dict or type(definitions) is not dict or not definitions:
        raise MetricDefinitionError("invalid_metric_envelope", "fields")
    for field, binding in definitions.items():
        if field not in values or type(binding) is not MetricDefinition:
            raise MetricDefinitionError(
                "invalid_metric_envelope", "definition_bindings"
            )
        value = values[field]
        if value is not None:
            try:
                valid = type(value) in (int, float) and math.isfinite(value)
            except OverflowError:
                valid = False
            if not valid:
                raise MetricDefinitionError("invalid_metric_envelope", "metric_value")
    return {
        "schema_version": "shadow-zoo-defined-metrics-v1",
        "legacy_metrics": copy.deepcopy(values),
        "definitions": {key: value.as_dict() for key, value in definitions.items()},
        "inclusion_effect_inferred": False,
        "context_authenticated": False,
    }


def attribute_metadata(
    values: dict, *, target: str, role: str, numeric: bool, unit: str, game: dict
) -> dict:
    """Describe row or equal-group point losses, including nonmember predictions."""
    if type(numeric) is not bool or unit not in ("record", "group"):
        raise MetricDefinitionError("unsupported_definition", "unit_or_target_kind")
    prefix = (
        "aia.nonmember_prediction"
        if role in ("nonmember", "rare_nonmember")
        else ("aia.point_prediction")
    )
    fields = ("mae", "rmse") if numeric else ("accuracy", "error")
    return annotate_metrics(
        values,
        {
            name: definition(
                f"{prefix}.{unit}.{name}", target=target, role=role, game=game
            )
            for name in fields
        },
    )


def downstream_metadata(
    values: dict, *, target: str, numeric: bool, game: dict
) -> dict:
    """Describe actual downstream control predictions, separate from AIA utility."""
    if type(numeric) is not bool:
        raise MetricDefinitionError("unsupported_definition", "target_kind")
    fields = ("mae", "rmse") if numeric else ("accuracy", "error")
    return annotate_metrics(
        values,
        {
            name: definition(
                f"utility.downstream_control.record.{name}",
                target=target,
                role="control",
                game=game,
            )
            for name in fields
        },
    )


def selector_metadata(*, target: str, game: dict) -> dict:
    """Expose the existing selector target without changing Ridge training values."""
    return {
        "schema_version": "shadow-zoo-selector-objective-definition-v1",
        "legacy_objective": "selection_world_auc",
        "definition": definition(
            "selector.selection_world_auroc", target=target, role="selection", game=game
        ).as_dict(),
        "inclusion_effect_inferred": False,
    }
