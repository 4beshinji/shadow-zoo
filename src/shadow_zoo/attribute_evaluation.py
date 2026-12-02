"""AIA selection and paired utility scoring after visible predictions are sealed."""

from __future__ import annotations

from pathlib import Path

import numpy as np

from . import artifacts as store
from . import groups, isolation
from .attribute import attribute_metrics


def _metrics(root: Path, plan: dict, record: dict) -> dict:
    episode = next(e for e in plan["episodes"] if e["id"] == record["episode"])
    truth = store.verified_json(root, episode["leaves"][3])
    prediction = store.verified_json(root, record["prediction"])
    if prediction["query_ids"] != truth["query_ids"]:
        raise ValueError("Attribute truth/query alignment differs")
    labels, rare = np.asarray(truth["labels"]), np.asarray(truth["rare"], bool)
    numeric = plan["config"]["attribute"]["target"] in plan["schema"]["numeric"]
    target = np.asarray(truth["targets"], dtype=float if numeric else object)
    if target.shape != labels.shape or rare.shape != labels.shape:
        raise ValueError("Attribute truth support differs")
    grouped = "group" in plan["config"]
    if grouped:
        rare = groups.rare_mask(
            truth["query_groups"], rare, plan["config"]["group"]["rare_aggregation"]
        )
    result = {}
    for method, values in prediction["predictions"].items():
        values = np.asarray(values, dtype=float if numeric else object)
        result[method] = {
            role: (
                groups.attribute_metrics(
                    values[mask], target[mask],
                    np.asarray(truth["query_groups"])[mask].tolist(), numeric,
                ) if grouped else attribute_metrics(values[mask], target[mask], numeric)
            )
            for role, mask in (
                ("member", labels == 1),
                ("nonmember", labels == 0),
                ("rare_member", (labels == 1) & rare),
                ("rare_nonmember", (labels == 0) & rare),
            )
        }
    return result


def calibrate(root: Path, plan: dict, seal: dict) -> dict:
    # Local import keeps the shared artifact/seal implementation in the stage runner.
    from .runner import _read_seal, _seal

    prediction_ref = store.reference(root / "predict-seal.json", root)
    if (root / "calibration-seal.json.anchor.json").exists():
        result = _read_seal(root, "calibration-seal.json")
        if result["prediction_seal"] != prediction_ref:
            raise ValueError("Attribute selection prediction reference differs")
        return result
    config = plan["config"]
    loss = "mae" if config["attribute"]["target"] in plan["schema"]["numeric"] else "error"
    fit, diagnostics = {}, []
    for record in seal["records"]:
        episode = next(e for e in plan["episodes"] if e["id"] == record["episode"])
        if episode["split"] == "evaluation":
            continue
        metrics = _metrics(root, plan, record)
        if episode["split"] == "fit":
            for method, roles in metrics.items():
                fit.setdefault(method, []).append(roles["member"][loss])
        else:
            diagnostics.append(
                {"episode": episode["id"], "family": record["family"], "metrics": metrics}
            )
    means = {method: float(np.mean(values)) for method, values in fit.items()}
    result = {
        "prediction_seal": prediction_ref,
        "baseline": config["baseline"],
        "fit_selected": min(config["attack"]["outputs"], key=lambda m: means[m]),
        "mean_fit_member_loss": means,
        "primary_loss": loss,
        "selection_ties": "declared_output_order",
        "calibration_diagnostics": diagnostics,
        "scope": "fit_member_loss_selection_calibration_diagnostics_no_threshold_tuning",
        "evaluation_truth_opened": False,
    }
    _seal(root, "calibration-seal.json", result)
    return result


def score(root: Path, plan: dict, seal: dict) -> dict:
    from .runner import _read_seal, _save, _seal

    calibration = _read_seal(root, "calibration-seal.json")
    prediction_ref = store.reference(root / "predict-seal.json", root)
    if calibration["prediction_seal"] != prediction_ref:
        raise ValueError("Attribute selection prediction seal differs")
    if (root / "report.json.anchor.json").exists():
        report = _read_seal(root, "report.json")
        store.verify(
            root, [report[k] for k in ("plan", "prediction_seal", "calibration_seal", "metrics")]
        )
        if report["calibration_seal"] != store.reference(root / "calibration-seal.json", root):
            raise ValueError("Attribute report selection reference differs")
        if "group_uncertainty" in plan["config"]:
            from .group_uncertainty import verify_report

            verify_report(root, plan, report)
        return report
    config, rows = plan["config"], []
    loss = calibration["primary_loss"]
    for record in seal["records"]:
        episode = next(e for e in plan["episodes"] if e["id"] == record["episode"])
        if episode["split"] != "evaluation":
            continue
        for method, roles in _metrics(root, plan, record).items():
            rows.append(
                {"fold": episode["fold"], "family": record["family"], "method": method, **roles}
            )
    metric_ref = _save(root, "evaluation-metrics.json", rows)
    summaries, utility = [], []
    for family in config["generator"]["outputs"]:
        baseline = [r for r in rows if r["family"] == family and r["method"] == config["baseline"]]
        for method in config["attack"]["outputs"]:
            values = [r for r in rows if r["family"] == family and r["method"] == method]
            for role, destination in (("member", summaries), ("nonmember", utility)):
                destination.append(
                    {
                        "family": family,
                        "method": method,
                        "query_role": role,
                        "primary_loss": loss,
                        "mean_loss": float(np.mean([r[role][loss] for r in values])),
                        "support": sum(r[role]["support"] for r in values),
                        "paired_loss_minus_baseline": [
                            r[role][loss] - b[role][loss]
                            for r, b in zip(values, baseline, strict=True)
                        ],
                        "interval": None,
                        "interval_reason": "record_partitions_not_independent_populations",
                    }
                )
    report = {
        "task": config["task"],
        "attribute": config["attribute"],
        "information_budget": plan["information_budget"],
        "plan": store.read_json(root / "plan.anchor.json"),
        "prediction_seal": prediction_ref,
        "calibration_seal": store.reference(root / "calibration-seal.json", root),
        "metrics": metric_ref,
        "summaries": summaries,
        "utility": {
            "scope": "same_known_columns_target_prediction_on_nonmembers",
            "model_training": "method_specific_release_or_background_reference",
            "summaries": utility,
        },
        "fit_selected": calibration["fit_selected"],
        "baseline": config["baseline"],
        "episode_count": len(seal["records"]),
        "method_count": len(config["attack"]["outputs"]),
        "unique_evaluation_query_source_records": sum(
            len(e["query_ids"]) for e in plan["episodes"] if e["split"] == "evaluation"
        ),
        "used_disjoint_source_records": sum(len(e["source_ids"]) for e in plan["episodes"]),
        "physical_people_identity_verified": False,
        "independent_population_draws": False,
        "formal_privacy_guarantee": None,
        "OS_isolation": plan["isolation"] == isolation.SCOPE,
        "official_score": False,
        "external_submission": False,
    }
    from . import group_protocol

    if config["schema_version"] in group_protocol.CONFIG_VERSIONS:
        report["group_evaluation"] = group_protocol.report_metadata(root, plan)
        report["group_evaluation"].update(
            target_semantics="row_event", loss_weighting="equal_group_mean_row",
        )
    elif "group" in config:
        report["group_evaluation"] = {
            "unit": plan["membership_unit"], "policy": config["group"],
            "identity_scope": plan["custody"]["group_identity_scope"],
            "used_disjoint_groups": sum(len(e["source_groups"]) for e in plan["episodes"]),
            "unique_evaluation_query_groups": 2 * config["member_count"]
            * config["fold_counts"]["evaluation"],
            "loss_weighting": "equal_group_weight_within_fold",
        }
    if "group_uncertainty" in config:
        from .group_uncertainty import evaluate_report

        report["group_uncertainty"] = evaluate_report(root, plan, seal, calibration)
    if report["OS_isolation"]:
        report["isolation_scope"] = "generate_predict_workers_parent_loader_evaluator_trusted"
    _seal(root, "report.json", report)
    return report


def describe_metrics(
    metrics: dict, *, target: str, role: str, numeric: bool, game: dict, grouped: bool = False
) -> dict:
    """Opt-in metric identities; callers supply actual context, old reports stay intact."""
    from .metric_definitions import attribute_metadata

    if type(grouped) is not bool:
        raise ValueError("grouped must be an explicit boolean")
    return attribute_metadata(
        metrics, target=target, role=role, numeric=numeric,
        unit="group" if grouped else "record", game=game,
    )


def describe_attribute_support_v2(
    metrics: dict, *, identity: dict, numeric: bool, grouped: bool,
    query_ids: list[str] | None, query_scope: str, source_ref: dict | None,
) -> dict:
    """Bind already computed per-role point metrics without opening truth."""
    from .metric_support import describe_attribute_leaf

    return describe_attribute_leaf(
        metrics, identity=identity, numeric=numeric, grouped=grouped,
        query_ids=query_ids, query_scope=query_scope, source_ref=source_ref,
    )


def describe_fold_aggregation_v2(
    leaves: list[dict], *, metric: str, observed_value: float | None, grouped: bool,
    summary_source_ref: dict | None,
) -> dict:
    """Describe existing group-within-fold and fold weights, retaining the value."""
    from .metric_support import MetricSupportError, describe_aggregation

    if type(grouped) is not bool:
        raise MetricSupportError("invalid_flag", "grouped")
    return describe_aggregation(
        leaves, metric=metric, observed_value=observed_value,
        policy="equal_group_within_fold_then_equal_fold" if grouped else "equal_fold",
        summary_source_ref=summary_source_ref,
    )


def with_interval_semantics(report: dict, *, query_assumption: str) -> dict:
    """Read-only metadata export retaining the legacy AIA null interval/reason."""
    import copy

    from . import interval_semantics as semantics

    if not isinstance(query_assumption, str) or query_assumption not in semantics.QUERY_ASSUMPTIONS:
        raise ValueError("Explicit query sampling assumption required")
    if "interval_semantics_export" in report:
        raise ValueError("Report already has an interval semantics export")
    result = copy.deepcopy(report)
    rows = result["summaries"] + result["utility"]["summaries"]
    for row in rows:
        if row["interval"] is not None or row["interval_reason"] != (
            "record_partitions_not_independent_populations"
        ):
            raise ValueError("Only the explicit legacy record-partition null interval is supported")
        row["interval_semantics"] = semantics.partition_metadata(
            fold_count=len(row["paired_loss_minus_baseline"]), query_assumption=query_assumption,
        )
    result["interval_semantics_export"] = {
        "schema_version": semantics.SCHEMA_VERSION,
        "scope": "read_only_explicit_metadata_export",
        "intervals_or_legacy_assessments_recomputed": False,
        "seals_or_source_report_modified": False,
        "population_independence_verified_here": False,
    }
    return result
