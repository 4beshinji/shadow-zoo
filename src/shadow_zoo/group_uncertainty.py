"""Trusted opt-in hierarchy uncertainty adapter for sealed group-v2 episodes.

Numerical bodies are independent methods/common kernels. Evidence bytes and
owner-reviewed assumptions are verified as declared; this does not authenticate
physical identities, independence or empirical coverage.
"""

from __future__ import annotations

import copy
import hashlib
import math
import re
from pathlib import Path

from . import artifacts as store
from . import group_protocol
from .methods.common import hierarchical_statistics as statistics

VERSION = "shadow-zoo-group-uncertainty-v2"
FRAME_VERSION = "shadow-zoo-group-sampling-frame-v1"
SPEC_SHA256 = "4ecdbaadc01eccac694e4583ca2687ffea6882e89925a1ab370f08c442ac601a"
_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]*\Z")
_SHA = re.compile(r"[0-9a-f]{64}\Z")
_LEVELS = ("facility", "household", "person", "record")
_SCHEMES = ("C", "H", "FH", "FP")
_SETTINGS = {f"{s}-{w}-{c}" for s in _SCHEMES for w in ("P", "F") for c in ("K", "R")}
_FIELDS = {
    "schema_version",
    "analysis_id",
    "spec_sha256",
    "settings",
    "metrics",
    "roles",
    "contrasts",
    "sampling_frame",
    "confidence",
    "bootstrap_seed",
    "bootstrap_draws",
    "mode",
    "max_index_cells",
    "interval_method",
    "quantile_method",
    "invalid_replicate_policy",
    "calibration_rule",
}
_PUBLIC_ANALYSIS = {
    "setting_id",
    "contrast_id",
    "metric",
    "role",
    "point_estimate",
    "point_condition",
    "interval",
    "interval_reason",
    "reasons",
    "observed_cluster_labels",
    "independent_clusters",
    "attempted_replicates",
    "invalid_replicates",
    "invalid_reason_counts",
    "calibration_uncertainty_scope",
    "estimand_weighting",
    "resampling_scheme",
}


def _fields(value: object, fields: set[str], name: str) -> None:
    if type(value) is not dict or set(value) != fields:
        raise ValueError(f"{name} fields differ")


def _text(value: object, name: str, *, public: bool = False) -> None:
    if type(value) is not str or not value.strip() or (public and not _ID.fullmatch(value)):
        raise ValueError(f"{name} identity differs")


def _finite(value: object) -> bool:
    try:
        return type(value) in (int, float) and math.isfinite(value)
    except OverflowError:
        return False


def _roster(value: object, name: str) -> list:
    if type(value) is not list or not value or any(type(x) is not str for x in value):
        raise ValueError(f"{name} requires a nonempty string roster")
    if len(set(value)) != len(value):
        raise ValueError(f"{name} roster is duplicated")
    for item in value:
        _text(item, name)
    return value


def _reference(value: object) -> None:
    _fields(value, {"path", "sha256", "bytes"}, "Uncertainty artifact reference")
    path = Path(value["path"]) if type(value["path"]) is str else None
    if path is None or path.is_absolute() or ".." in path.parts or not path.parts:
        raise ValueError("Uncertainty artifact path must remain within run root")
    if type(value["sha256"]) is not str or not _SHA.fullmatch(value["sha256"]):
        raise ValueError("Uncertainty artifact requires full SHA256")
    if type(value["bytes"]) is not int or value["bytes"] < 0:
        raise ValueError("Uncertainty artifact byte count differs")


def validate_config(value: dict, config: dict) -> None:
    """Validate the opt-in without opening evaluator-private evidence or truth."""
    if config.get("schema_version") not in group_protocol.CONFIG_VERSIONS:
        raise ValueError("Group uncertainty requires an explicit group-v2 task")
    _fields(value, _FIELDS, "Group uncertainty")
    if value["schema_version"] != VERSION or value["spec_sha256"] != SPEC_SHA256:
        raise ValueError("Group uncertainty registered specification/version differs")
    _text(value["analysis_id"], "Uncertainty analysis", public=True)
    for field in ("settings", "metrics", "roles"):
        _roster(value[field], field)
    if set(value["settings"]) - _SETTINGS:
        raise ValueError("Unknown group uncertainty setting")
    mia = config["task"].startswith("release_mia")
    metric_set = {"auc", "tpr", "fpr"} if mia else {"mae", "rmse", "accuracy", "error"}
    role_set = (
        {"all", "rare"}
        if mia
        else {
            "member",
            "nonmember",
            "rare_member",
            "rare_nonmember",
        }
    )
    if set(value["metrics"]) - metric_set or set(value["roles"]) - role_set:
        raise ValueError("Uncertainty metric/role is incompatible with task")
    if not _finite(value["confidence"]) or not 0 < value["confidence"] < 1:
        raise ValueError("Finite confidence must be strictly between zero and one")
    for name, lower in (("bootstrap_seed", 0), ("bootstrap_draws", 1), ("max_index_cells", 1)):
        if type(value[name]) is not int or value[name] < lower:
            raise ValueError(f"{name} must be an integer >= {lower}")
    if value["mode"] not in ("random", "exhaustive"):
        raise ValueError("Unknown hierarchy draw mode")
    if (value["interval_method"], value["quantile_method"], value["invalid_replicate_policy"]) != (
        "percentile",
        "linear",
        "fail_interval",
    ):
        raise ValueError("Uncertainty interval policy is not registered")
    if value["calibration_rule"] != "higher-quantile-strict-gt-person-v1":
        raise ValueError("Unknown uncertainty calibration rule")
    if value["sampling_frame"] is not None:
        _reference(value["sampling_frame"])
    contrasts = value["contrasts"]
    if type(contrasts) is not list or not contrasts:
        raise ValueError("Explicit uncertainty contrasts required")
    identifiers, bindings = set(), {}
    for contrast in contrasts:
        _fields(contrast, {"id", "kind", "direction", "arms"}, "Uncertainty contrast")
        _text(contrast["id"], "Contrast", public=True)
        _text(contrast["direction"], "Contrast direction")
        if contrast["id"] in identifiers:
            raise ValueError("Duplicate uncertainty contrast")
        identifiers.add(contrast["id"])
        if contrast["kind"] != "observational_method_contrast":
            raise ValueError("Native run does not establish neighboring-dataset contrasts")
        if type(contrast["arms"]) is not list or len(contrast["arms"]) < 2:
            raise ValueError("A contrast requires at least two explicit arms")
        local = set()
        for arm in contrast["arms"]:
            _fields(arm, {"arm", "family", "method", "coefficient"}, "Contrast arm")
            _text(arm["arm"], "Arm", public=True)
            if arm["arm"] in local or not _finite(arm["coefficient"]):
                raise ValueError("Duplicate arm or nonfinite contrast coefficient")
            local.add(arm["arm"])
            binding = arm["family"], arm["method"]
            if (
                arm["family"] not in config["generator"]["outputs"]
                or arm["method"] not in config["attack"]["outputs"]
            ):
                raise ValueError("Uncertainty arm is not a declared output")
            if arm["arm"] in bindings and bindings[arm["arm"]] != binding:
                raise ValueError("One uncertainty arm has contradictory source bindings")
            bindings[arm["arm"]] = binding


def _verify_current_source(root: Path, plan: dict) -> dict:
    package = Path(__file__).parent
    locked = {
        x["label"]: x["sha256"]
        for x in plan["source_contract"]
        if x["label"].startswith("shadow_zoo/")
    }
    actual = {
        "shadow_zoo/" + str(path.relative_to(package)): hashlib.sha256(
            path.read_bytes()
        ).hexdigest()
        for path in package.rglob("*.py")
    }
    if actual != locked:
        raise ValueError("Uncertainty package source closure changed; use a new reviewed run")
    store.verify(root, plan["snapshots"])
    return actual


def _frame(root: Path, plan: dict, reference: dict | None) -> tuple[dict, list[dict]]:
    unknown = {
        scheme: {"state": "unknown", "reason": "sampling_frame_missing"} for scheme in _SCHEMES
    }
    if reference is None:
        return unknown, []
    _reference(reference)
    frame = store.verified_json(root, reference)
    _fields(
        frame,
        {
            "schema_version",
            "frame_id",
            "dataset_sha256",
            "group_protocol_sha256",
            "sampling_design",
            "independence_evidence",
            "unit_rosters",
            "unknown_reasons",
        },
        "Sampling frame",
    )
    if (
        frame["schema_version"] != FRAME_VERSION
        or frame["dataset_sha256"] != plan["dataset_sha256"]
        or frame["group_protocol_sha256"] != plan["group_protocol_sha256"]
    ):
        raise ValueError("Sampling frame dataset/protocol binding differs")
    _text(frame["frame_id"], "Sampling frame")
    assignment = store.verified_json(root, plan["group_assignment"])
    if (
        assignment["dataset_sha256"] != plan["dataset_sha256"]
        or assignment["protocol_sha256"] != plan["group_protocol_sha256"]
    ):
        raise ValueError("Sampling frame assignment binding differs")
    _fields(frame["unit_rosters"], set(plan["group_protocol"]["entity_levels"]), "Frame roster")
    for level, roster in frame["unit_rosters"].items():
        _roster(roster, "Frame " + level)
        actual = {r["level_ids"][level] for s in assignment["slots"] for r in s["rows"]}
        if set(roster) != actual:
            raise ValueError("Sampling frame is not the actual assigned source roster")
    _fields(frame["sampling_design"], set(_SCHEMES), "Sampling designs")
    _fields(frame["independence_evidence"], set(_SCHEMES), "Frame independence evidence")
    if type(frame["unknown_reasons"]) is not list or any(
        type(x) is not str or not x for x in frame["unknown_reasons"]
    ):
        raise ValueError("Sampling frame unknown reasons differ")
    refs, result = [reference], {}
    for scheme in _SCHEMES:
        unit = "facility" if scheme in ("C", "H") else ("household" if scheme == "FH" else "person")
        conditioning = "none" if scheme in ("C", "H") else "fixed_facility"
        design = frame["sampling_design"][scheme]
        _fields(design, {"unit", "conditional_on", "resample_levels"}, "Frame design")
        expected_levels = {
            "C": ["facility"],
            "H": ["facility", "household", "person"],
            "FH": ["household"],
            "FP": ["person"],
        }[scheme]
        if design != {
            "unit": unit,
            "conditional_on": conditioning,
            "resample_levels": expected_levels,
        }:
            raise ValueError("Sampling design contradicts the registered scheme")
        evidence = frame["independence_evidence"][scheme]
        _fields(
            evidence,
            {"state", "reason", "evidence_refs", "source_roster_sha256"},
            "Independence evidence",
        )
        if evidence["source_roster_sha256"] != store.fingerprint(frame["unit_rosters"]):
            raise ValueError("Independence evidence source roster differs")
        if evidence["state"] not in ("unknown", "declared", "owner_reviewed"):
            raise ValueError("Unknown independence evidence state")
        if type(evidence["reason"]) is not str or not evidence["reason"].strip():
            raise ValueError("Independence evidence requires its actual reason")
        if type(evidence["evidence_refs"]) is not list:
            raise ValueError("Independence evidence refs must be explicit")
        for ref in evidence["evidence_refs"]:
            _reference(ref)
            store.verify(root, [ref])
            refs.append(ref)
        available = evidence["state"] == "owner_reviewed" and bool(evidence["evidence_refs"])
        result[scheme] = {
            "state": "available" if available else "unknown",
            "reason": evidence["reason"],
        }
    return result, refs


def _batch(
    root: Path, plan: dict, record: dict, episode: dict, method: str, threshold: float | None
) -> dict:
    truth = store.verified_json(root, episode["leaves"][3])
    prediction = store.verified_json(root, record["prediction"])
    if truth["query_ids"] != prediction["query_ids"] or truth["query_ids"] != episode["query_ids"]:
        raise ValueError("Uncertainty private query/truth/prediction alignment differs")
    mia = "attribute" not in plan["config"]
    levels = truth.get("query_level_ids")
    if levels is not None and type(levels) is not dict:
        raise ValueError("Uncertainty hierarchy must be an explicit map or unknown")
    if levels is not None and (
        set(levels) != set(plan["group_protocol"]["entity_levels"])
        or any(
            type(values) is not list or len(values) != len(truth["query_ids"])
            for values in levels.values()
        )
    ):
        raise ValueError("Uncertainty hierarchy level roster/alignment differs")
    # A missing hierarchy does not authorize changed source roles or labels.
    if truth.get("group_assignment_sha256") != plan["group_assignment_sha256"]:
        raise ValueError("Uncertainty truth assignment reference differs")
    assignment = store.verified_json(root, plan["group_assignment"])
    rows = {
        row["source_id"]: (slot["arm"], row["level_ids"])
        for slot in assignment["slots"]
        if slot["role"] == episode["split"] and slot["fold"] == episode["fold"]
        for row in slot["rows"]
        if slot["arm"] in ("member", "control")
    }
    if (
        set(rows) != set(truth["query_ids"])
        or len(truth["query_ids"]) != len(rows)
        or type(truth["labels"]) is not list
        or len(truth["labels"]) != len(truth["query_ids"])
    ):
        raise ValueError("Uncertainty query source roster differs from assignment")
    for index, query in enumerate(truth["query_ids"]):
        arm, actual = rows[query]
        if (
            type(truth["labels"][index]) is not int
            or truth["labels"][index] != int(arm == "member")
            or (
                levels is not None
                and any(levels[level][index] != actual[level] for level in actual)
            )
        ):
            raise ValueError("Uncertainty private hierarchy/label differs from assignment")
    if levels is not None:
        # patient is not inferred as person; partial recognized metadata stays
        # available for an honest unknown_hierarchy result.
        levels = {key: values for key, values in levels.items() if key in _LEVELS}
    return {
        "world_id": episode["id"],
        "release_id": record["family"],
        "seed_id": str(episode["seed"]),
        "arm": method,
        "query_ids": copy.deepcopy(truth["query_ids"]),
        "levels": copy.deepcopy(levels),
        "labels": copy.deepcopy(truth["labels"]),
        "rare": copy.deepcopy(truth["rare"]),
        "values": copy.deepcopy(prediction["scores" if mia else "predictions"][method]),
        "targets": None if mia else copy.deepcopy(truth["targets"]),
        "threshold": threshold,
    }


def _core_spec(spec: dict, plan: dict, independence: dict, bindings: dict) -> dict:
    config = plan["config"]
    mia = "attribute" not in config
    numeric = not mia and config["attribute"]["target"] in plan["schema"]["numeric"]
    if not mia and set(spec["metrics"]) - ({"mae", "rmse"} if numeric else {"accuracy", "error"}):
        raise ValueError("Uncertainty metric does not match the actual target type")
    return {
        "task": "mia" if mia else "aia",
        "numeric": numeric,
        "settings": copy.deepcopy(spec["settings"]),
        "metrics": copy.deepcopy(spec["metrics"]),
        "roles": copy.deepcopy(spec["roles"]),
        "contrasts": [
            {
                "id": c["id"],
                "arms": [{"arm": a["arm"], "coefficient": a["coefficient"]} for a in c["arms"]],
            }
            for c in spec["contrasts"]
        ],
        "arms": list(bindings),
        "rare_rule": config["group"]["rare_aggregation"],
        "score_aggregation": config["group"]["aggregation"],
        "score_unit": plan.get("score_aggregation_unit"),
        **{
            key: copy.deepcopy(spec[key])
            for key in (
                "confidence",
                "bootstrap_seed",
                "bootstrap_draws",
                "mode",
                "max_index_cells",
                "interval_method",
                "quantile_method",
                "invalid_replicate_policy",
                "calibration_rule",
            )
        },
        "target_fpr": config["target_fpr"] if mia else None,
        "independence": copy.deepcopy(independence),
    }


def evaluate_report(root: Path, plan: dict, seal: dict, calibration: dict) -> dict:
    """Analyze actual sealed native episode worlds without changing old summaries."""
    from .runner import _read_seal, _save, _verified_predictions

    root = Path(root).resolve()
    config, spec = plan["config"], plan["config"]["group_uncertainty"]
    validate_config(spec, config)
    anchor = store.read_json(root / "plan.anchor.json")
    if store.verified_json(root, anchor) != plan:
        raise ValueError("Uncertainty plan is not the sealed actual plan")
    if _verified_predictions(root, plan) != seal:
        raise ValueError("Uncertainty prediction seal differs")
    if _read_seal(root, "calibration-seal.json") != calibration:
        raise ValueError("Uncertainty calibration seal differs")
    store.verify(root, [anchor, calibration["prediction_seal"]])
    source = _verify_current_source(root, plan)
    from .contracts import TableSchema

    connection_review = group_protocol.require_connection_audit(
        config,
        TableSchema.from_dict(plan["schema"]),
        plan["source_contract"],
    )
    independence, evidence_refs = _frame(root, plan, spec["sampling_frame"])
    bindings = {}
    for contrast in spec["contrasts"]:
        for arm in contrast["arms"]:
            bindings.setdefault(arm["arm"], (arm["family"], arm["method"]))
    core_spec = _core_spec(spec, plan, independence, bindings)
    thresholds = {
        (x["family"], x["method"]): x["threshold"] for x in calibration.get("thresholds", [])
    }
    records = {(x["episode"], x["family"]): x for x in seal["records"]}
    analyses, private_worlds, input_refs = [], [], []
    for episode in plan["episodes"]:
        if episode["split"] != "evaluation":
            continue
        observations, calibration_batches = [], []
        for name, (family, method) in bindings.items():
            record = records[episode["id"], family]
            batch = _batch(root, plan, record, episode, method, thresholds.get((family, method)))
            # All families are arm values in this actual native world; one observed
            # release/seed only, not fabricated repeated query-cohort releases.
            batch.update(arm=name, release_id="native-release")
            observations.append(batch)
            input_refs.extend([record["release"], record["prediction"], episode["leaves"][3]])
            if core_spec["task"] == "mia" and any(s.endswith("-R") for s in spec["settings"]):
                pool = {
                    "for_release_id": "native-release",
                    "for_seed_id": batch["seed_id"],
                    "arm": name,
                    "calibration_id": "native-pool-" + family,
                    "query_ids": [],
                    "levels": None,
                    "labels": [],
                    "rare": [],
                    "values": [],
                }
                for cal_episode in plan["episodes"]:
                    if cal_episode["split"] != "calibration":
                        continue
                    cal_record = records[cal_episode["id"], family]
                    original = _batch(
                        root,
                        plan,
                        cal_record,
                        cal_episode,
                        method,
                        thresholds.get((family, method)),
                    )
                    for key in ("query_ids", "labels", "rare", "values"):
                        pool[key].extend(original[key])
                    if original["levels"] is not None:
                        if pool["levels"] is None:
                            pool["levels"] = {k: [] for k in original["levels"]}
                        for key, values in original["levels"].items():
                            pool["levels"][key].extend(values)
                    input_refs.extend(
                        [cal_record["release"], cal_record["prediction"], cal_episode["leaves"][3]]
                    )
                calibration_batches.append(pool)
        result = statistics.analyze(
            observations, spec=core_spec, calibration=calibration_batches or None
        )
        private_worlds.append(
            {
                "world_id": episode["id"],
                "result": result,
                "actual_sources": [
                    {"arm": name, "family": f, "method": m, "record": records[episode["id"], f]}
                    for name, (f, m) in bindings.items()
                ],
            }
        )
        for row in result["analyses"]:
            public = {key: copy.deepcopy(row[key]) for key in _PUBLIC_ANALYSIS if key in row}
            public["world_id"] = episode["id"]
            analyses.append(public)
    unique_refs = {store.fingerprint(ref): ref for ref in input_refs + evidence_refs}
    store.verify(root, list(unique_refs.values()))
    receipt = {
        "schema_version": VERSION,
        "analysis_id": spec["analysis_id"],
        "spec_sha256": SPEC_SHA256,
        "config": copy.deepcopy(spec),
        "plan": anchor,
        "prediction_seal": store.reference(root / "predict-seal.json", root),
        "calibration_seal": store.reference(root / "calibration-seal.json", root),
        "group_assignment": plan["group_assignment"],
        "dataset_sha256": plan["dataset_sha256"],
        "group_protocol_sha256": plan["group_protocol_sha256"],
        "source_contract": source,
        "connection_review": connection_review,
        "input_references": list(unique_refs.values()),
        "worlds": private_worlds,
        "coverage_validated": False,
        "physical_independence_authenticated": False,
        "fixed_condition": (
            "sealed predictions, observed releases and recorded method inputs; no refit"
        ),
    }
    reference = _save(root, f"group-uncertainty/{spec['analysis_id']}/receipt.json", receipt)
    return {
        "schema_version": VERSION,
        "analysis_id": spec["analysis_id"],
        "spec_sha256": SPEC_SHA256,
        "analyses": analyses,
        "private_receipt": reference,
        "coverage_validated": False,
        "physical_independence_authenticated": False,
        "world_scope": "separate_actual_native_episode_cohorts",
        "old_summary_estimand_changed": False,
    }


def verify_report(root: Path, plan: dict, report: dict) -> None:
    """Verify the new private receipt on resume, preserving existing sealed bytes."""
    spec = plan["config"]["group_uncertainty"]
    validate_config(spec, plan["config"])
    value = report.get("group_uncertainty")
    if type(value) is not dict or value.get("spec_sha256") != SPEC_SHA256:
        raise ValueError("Uncertainty report/spec binding differs")
    receipt = store.verified_json(root, value["private_receipt"])
    if receipt["config"] != spec or receipt["spec_sha256"] != SPEC_SHA256:
        raise ValueError("Uncertainty receipt configuration differs")
    if receipt["plan"] != store.read_json(root / "plan.anchor.json"):
        raise ValueError("Uncertainty receipt plan differs")
    if receipt["source_contract"] != _verify_current_source(root, plan):
        raise ValueError("Uncertainty receipt source closure differs")
    refs = [
        receipt[key] for key in ("plan", "prediction_seal", "calibration_seal", "group_assignment")
    ]
    store.verify(root, refs + receipt["input_references"])
    if receipt["prediction_seal"] != report["prediction_seal"] or (
        receipt["calibration_seal"] != report["calibration_seal"]
    ):
        raise ValueError("Uncertainty report lifecycle binding differs")
