"""Immutable evaluator sidecars; section calculations have independent owners."""

from __future__ import annotations

import copy
import hashlib
import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any, NoReturn

from . import artifacts, study_contract

SCHEMA_VERSION = "study-report-v1"
SECTION_NAMES = (
    "attribute_contrasts", "claim_assessment", "budget_summary", "mechanism_diagnostics",
)
REPORT_FIELDS = (
    "schema_version", "report_id", "claim_ref", "parent_refs", "derives_from",
    "independent_unit", "unique_support", "total_support", "unknown_reasons",
    "visibility_phase", "execution_state", "support_state", "sections",
)


def _fail(rid: object, field: str, message: str) -> NoReturn:
    raise ValueError(f"report {rid}: {field}: {message}")


def _reference(ref: Any, rid: object, field: str) -> None:
    # Reuse the claim contract's canonical path/hash/size rules unchanged.
    try:
        study_contract._artifact_ref(ref, rid, field)
    except ValueError as error:
        _fail(rid, field, str(error))


def validate_report_envelope(report: dict) -> dict:
    """Validate metadata only, without reading source artifacts or secret truth.

    Sections are named containers; their numerical semantics are validated by
    the respective section owner. This function does not compute any metric.
    """
    rid = report.get("report_id", "<unknown>") if isinstance(report, dict) else "<unknown>"
    if not isinstance(report, dict) or set(report) != set(REPORT_FIELDS):
        _fail(rid, "report", "unexpected or missing fields")
    try:
        study_contract._identity(rid, rid, "report_id")
    except ValueError as error:
        _fail(rid, "report_id", str(error))
    if report["schema_version"] != SCHEMA_VERSION:
        _fail(rid, "schema_version", "expected study-report-v1")
    claim = report["claim_ref"]
    if not isinstance(claim, dict) or set(claim) != {"claim_id", "artifact_ref"}:
        _fail(rid, "claim_ref", "expected claim_id and artifact_ref")
    try:
        study_contract._identity(claim["claim_id"], rid, "claim_ref.claim_id")
    except ValueError as error:
        _fail(rid, "claim_ref.claim_id", str(error))
    _reference(claim["artifact_ref"], rid, "claim_ref.artifact_ref")
    if not isinstance(report["parent_refs"], list):
        _fail(rid, "parent_refs", "expected an array")
    seen: set[str] = set()
    for ref in report["parent_refs"]:
        _reference(ref, rid, "parent_refs")
        key = artifacts.fingerprint(ref)
        if key in seen:
            _fail(rid, "parent_refs", "duplicate reference")
        seen.add(key)
    if not isinstance(report["derives_from"], list):
        _fail(rid, "derives_from", "expected an array")
    parent_ids: set[str] = set()
    for parent in report["derives_from"]:
        if not isinstance(parent, dict) or set(parent) != {"report_id", "artifact_ref"}:
            _fail(rid, "derives_from", "expected report_id and artifact_ref")
        try:
            study_contract._identity(parent["report_id"], rid, "derives_from.report_id")
        except ValueError as error:
            _fail(rid, "derives_from.report_id", str(error))
        if parent["report_id"] == rid or parent["report_id"] in parent_ids:
            _fail(rid, "derives_from.report_id", "self or duplicate parent ID")
        parent_ids.add(parent["report_id"])
        _reference(parent["artifact_ref"], rid, "derives_from.artifact_ref")
        if artifacts.fingerprint(parent["artifact_ref"]) not in seen:
            _fail(rid, "derives_from", "derived reports must also be parent_refs")
    if report["independent_unit"] not in (None, "record", "person", "group", "population"):
        _fail(rid, "independent_unit", "invalid unit")
    for field in ("unique_support", "total_support"):
        value = report[field]
        if value is not None and (type(value) is not int or value < 0):
            _fail(rid, field, "expected null or a nonnegative integer")
    if (report["unique_support"] is not None and report["total_support"] is not None
            and report["unique_support"] > report["total_support"]):
        _fail(rid, "unique_support", "unique support exceeds total support")
    reasons = report["unknown_reasons"]
    unknown = {f for f in ("independent_unit", "unique_support", "total_support")
               if report[f] is None}
    if (not isinstance(reasons, dict) or set(reasons) != unknown
            or any(not isinstance(v, str) or not v.strip() for v in reasons.values())):
        _fail(rid, "unknown_reasons", "give exactly the unknown fields and nonempty reasons")
    if report["visibility_phase"] not in (
        "development", "confirmation_sealed", "confirmation_opened", "private", "public",
    ):
        _fail(rid, "visibility_phase", "invalid visibility phase")
    if report["execution_state"] not in ("planned", "not_executed", "execution_observed"):
        _fail(rid, "execution_state", "invalid execution state")
    if report["support_state"] not in ("not_assessed", "needs_evidence", "supported", "refuted"):
        _fail(rid, "support_state", "invalid support state")
    sections = report["sections"]
    if (not isinstance(sections, dict) or set(sections) - set(SECTION_NAMES)
            or any(not isinstance(value, dict) for value in sections.values())):
        _fail(rid, "sections", "unknown section or non-object section payload")
    if (not any(sections.values()) or report["execution_state"] != "execution_observed") and (
        report["support_state"] in {"supported", "refuted"}
    ):
        _fail(rid, "support_state", "empty or unexecuted report has no assessed support")
    try:
        encoded = artifacts.json_bytes(report)
    except (TypeError, ValueError, OverflowError) as error:
        _fail(rid, "sections", f"not finite JSON: {error}")
    if json.loads(encoded) != report:
        _fail(rid, "sections", "use JSON arrays and string object keys")
    return copy.deepcopy(report)


def parse_report_envelope(content: bytes | str) -> dict:
    """Parse finite JSON, rejecting duplicate keys before dictionary conversion."""
    def pairs(items: list[tuple[str, Any]]) -> dict:
        result = {}
        for key, value in items:
            if key in result:
                _fail("<serialized>", key, "duplicate JSON field")
            result[key] = value
        return result

    def nonfinite(value: str) -> NoReturn:
        _fail("<serialized>", "report", f"nonfinite JSON: {value}")

    try:
        report = json.loads(content, object_pairs_hook=pairs, parse_constant=nonfinite)
    except (json.JSONDecodeError, UnicodeDecodeError) as error:
        _fail("<serialized>", "report", f"invalid JSON: {error}")
    return validate_report_envelope(report)


def _verified_bytes(ref: dict, roots: Mapping[str, Path], rid: str, field: str) -> bytes:
    if ref["run_id"] not in roots:
        _fail(rid, field, "run root not supplied by evaluator")
    root = Path(roots[ref["run_id"]])
    try:
        artifacts.verify(root, [ref["artifact"]])
        content = (root / ref["artifact"]["path"]).read_bytes()
        if (len(content) != ref["artifact"]["bytes"]
                or hashlib.sha256(content).hexdigest() != ref["artifact"]["sha256"]):
            _fail(rid, field, "artifact changed before metadata parsing")
        return content
    except (OSError, ValueError, RuntimeError) as error:
        _fail(rid, field, str(error))


def build_study_report(
    report: dict, *, run_roots: Mapping[str, Path], output_root: Path,
) -> dict:
    """Verify declared claim/parent artifacts and publish <report_id>.json once.

    output_root is the evaluator-owned ID namespace. Reusing an ID with
    different canonical bytes is an error. Extension creates a new report ID
    with the prior report hash in derives_from and parent_refs.
    """
    value = validate_report_envelope(report)
    rid = value["report_id"]
    claim_bytes = _verified_bytes(value["claim_ref"]["artifact_ref"], run_roots, rid, "claim_ref")
    try:
        # Claim metadata parsing also rejects duplicate fields and nonfinite numbers.
        def pairs(items: list[tuple[str, Any]]) -> dict:
            result = {}
            for key, item in items:
                if key in result:
                    _fail(rid, "claim_ref", f"duplicate JSON field: {key}")
                result[key] = item
            return result

        claim_contract = study_contract.validate_study_contract(json.loads(
            claim_bytes, object_pairs_hook=pairs,
            parse_constant=lambda x: _fail(rid, "claim_ref", f"nonfinite JSON: {x}"),
        ))
    except (ValueError, UnicodeDecodeError) as error:
        _fail(rid, "claim_ref", str(error))
    claims = {c["claim_id"]: c for c in claim_contract["claims"]}
    cid = value["claim_ref"]["claim_id"]
    if cid not in claims:
        _fail(rid, "claim_ref.claim_id", "claim is absent from the referenced contract")
    if value["independent_unit"] != claims[cid]["independent_unit"]:
        _fail(rid, "independent_unit", "does not match referenced claim")
    parents = {}
    for ref in value["parent_refs"]:
        parents[artifacts.fingerprint(ref)] = _verified_bytes(ref, run_roots, rid, "parent_refs")
    for ref in value["derives_from"]:
        parent = parse_report_envelope(parents[artifacts.fingerprint(ref["artifact_ref"])])
        if parent["report_id"] != ref["report_id"]:
            _fail(rid, "derives_from.report_id", "does not match parent artifact")
        if parent["claim_ref"] != value["claim_ref"]:
            _fail(rid, "derives_from.claim_ref", "report extension changed the claim binding")
    artifacts.publish_json(Path(output_root) / f"{rid}.json", value)
    return value


# The numerical section owns this explicit evaluator artifact protocol. It does
# not add score behavior to any generator, predictor, or legacy workflow.
ATTRIBUTE_INPUT_VERSION = "attribute-contrast-inputs-v1"
ATTRIBUTE_PAIR_VERSION = "attribute-contrast-pair-v1"
ATTRIBUTE_WEIGHTING = "release_within_target_then_target_within_population_then_equal_population"
_ATTRIBUTE_ARMS = ("background", "included", "excluded")
_ANALYSIS_FIELDS = (
    "game_signature", "attribute_task", "loss", "method_id", "weighting",
    "generator_setting_sha256", "attack_setting_sha256",
)
_BINDING_FIELDS = (
    "analysis_sha256", "population_id", "release_id", "target_ids", "query_ref", "background_ref",
    "truth_ref", "fit_seed", "sample_seed", "provenance",
)
_PROVENANCE_FIELDS = (
    "source_contract_sha256", "pair_plan_sha256", "other_training_sha256",
    "donor_identity_sha256", "included_release_sha256", "excluded_release_sha256",
)


def _contrast_fields(value: Any, fields: tuple[str, ...], rid: str, label: str) -> None:
    if not isinstance(value, dict) or set(value) != set(fields):
        _fail(rid, label, "unexpected or missing fields")


def _contrast_json(ref: dict, roots: Mapping[str, Path], rid: str, field: str) -> Any:
    """Strict parsing after source-bound verification; available to read-only adapters."""
    _reference(ref, rid, field)
    content = _verified_bytes(ref, roots, rid, field)

    def pairs(items):
        out = {}
        for key, value in items:
            if key in out:
                _fail(rid, field, f"duplicate JSON field: {key}")
            out[key] = value
        return out

    try:
        return json.loads(
            content, object_pairs_hook=pairs,
            parse_constant=lambda v: _fail(rid, field, f"nonfinite JSON: {v}"),
        )
    except (json.JSONDecodeError, UnicodeDecodeError) as error:
        _fail(rid, field, f"invalid JSON: {error}")


def validate_attribute_analysis(value: dict) -> dict:
    """Validate the currently implemented row-replacement loss contrast profile."""
    from .contracts import AttributeTask

    rid = "attribute_contrasts"
    _contrast_fields(value, _ANALYSIS_FIELDS, rid, "analysis")
    task = AttributeTask.from_dict(value["attribute_task"])
    game = study_contract.GameSignature.from_dict(value["game_signature"])
    if (game.intervention != "replace_one" or game.membership_unit != "record"
            or game.score_aggregation_unit != "record" or game.query_unit != "record"
            or game.aggregation != "none" or game.fpr_policy != "not_applicable"):
        _fail(rid, "analysis.game_signature", "unsupported contrast game")
    if list(game.query_columns) != list(task.known_columns):
        _fail(rid, "analysis.attribute_task", "known column order differs from game signature")
    if (value["weighting"] != ATTRIBUTE_WEIGHTING or game.weighting != ATTRIBUTE_WEIGHTING):
        _fail(rid, "analysis.weighting", "unsupported weighting policy")
    expected = {"absolute_error": "MAE", "zero_one": "error"}
    if (not isinstance(value["loss"], str) or value["loss"] not in expected
            or game.metric != expected[value["loss"]]):
        _fail(rid, "analysis.loss", "loss differs from game metric")
    study_contract._text(value["method_id"], rid, "analysis.method_id")
    for field in ("generator_setting_sha256", "attack_setting_sha256"):
        study_contract._digest(value[field], rid, "analysis." + field)
    # No non-native or nonfinite metadata is admitted to a bound analysis key.
    if json.loads(artifacts.json_bytes(value)) != value:
        _fail(rid, "analysis", "expected native finite JSON")
    return copy.deepcopy(value)


def _attribute_mean(values: list[float]) -> float | None:
    import math

    # Divide before summing to avoid overflowing a finite mean of large values.
    return math.fsum(v / len(values) for v in values) if values else None



def _attribute_release_key(binding: dict) -> str:
    """Bind a paired draw to its actual sources and RNG, not a renamed world label."""
    return artifacts.fingerprint({
        "provenance": binding["provenance"], "fit_seed": binding["fit_seed"],
        "sample_seed": binding["sample_seed"],
        "background_sha256": binding["background_ref"]["artifact"]["sha256"],
    })


def _attribute_pair(
    pair: dict, analysis: dict, roots: Mapping[str, Path], rid: str,
) -> tuple[dict, dict, list[dict]]:
    """Validate every prediction/identity before opening the separate truth leaf."""
    _contrast_fields(pair, ("schema_version", "pair_id", "arms"), rid, "pair")
    if pair["schema_version"] != ATTRIBUTE_PAIR_VERSION:
        _fail(rid, "pair.schema_version", "unsupported pair artifact")
    study_contract._identity(pair["pair_id"], rid, "pair.pair_id")
    _contrast_fields(pair["arms"], _ATTRIBUTE_ARMS, rid, "pair.arms")
    binding, length = None, None
    for arm in _ATTRIBUTE_ARMS:
        item = pair["arms"][arm]
        _contrast_fields(item, ("binding", "predictions"), rid, "pair." + arm)
        if binding is None:
            binding = item["binding"]
        elif artifacts.json_bytes(item["binding"]) != artifacts.json_bytes(binding):
            _fail(rid, "pair.binding", "query/target/background/seed/intervention binding differs")
        if not isinstance(item["predictions"], list) or not item["predictions"]:
            _fail(rid, "pair.predictions", "empty or unaligned predictions")
        if length is None:
            length = len(item["predictions"])
        elif len(item["predictions"]) != length:
            _fail(rid, "pair.predictions", "arm prediction lengths differ")
    _contrast_fields(binding, _BINDING_FIELDS, rid, "pair.binding")
    if binding["analysis_sha256"] != artifacts.fingerprint(analysis):
        _fail(rid, "pair.binding.analysis_sha256", "target/loss/game/setting differs")
    for field in ("population_id", "release_id"):
        study_contract._text(binding[field], rid, "pair.binding." + field)
    study_contract._strings(binding["target_ids"], rid, "pair.binding.target_ids")
    for field in ("fit_seed", "sample_seed"):
        if type(binding[field]) is not int or binding[field] < 0:
            _fail(rid, "pair.binding." + field, "expected nonnegative integer seed")
    _contrast_fields(binding["provenance"], _PROVENANCE_FIELDS, rid, "pair.provenance")
    for key, value in binding["provenance"].items():
        study_contract._digest(value, rid, "pair.provenance." + key)
    refs = [binding[key] for key in ("query_ref", "background_ref", "truth_ref")]
    for ref in refs:
        _reference(ref, rid, "pair.binding.artifact")
    if binding["release_id"] != _attribute_release_key(binding):
        _fail(rid, "pair.binding.release_id", "release identity differs from source/seed binding")
    query = _contrast_json(binding["query_ref"], roots, rid, "pair.query")
    _contrast_fields(query, ("query_ids", "columns", "rows"), rid, "pair.query")
    study_contract._strings(query["query_ids"], rid, "pair.query.query_ids")
    columns = analysis["attribute_task"]["known_columns"]
    if (query["columns"] != columns or query["query_ids"] != binding["target_ids"]
            or len(query["query_ids"]) != length
            or not isinstance(query["rows"], list) or len(query["rows"]) != length
            or any(not isinstance(row, dict) or set(row) != set(columns) for row in query["rows"])):
        _fail(rid, "pair.query", "query order, columns or row support differs")
    for arm in _ATTRIBUTE_ARMS:
        for predicted in pair["arms"][arm]["predictions"]:
            _contrast_fields(predicted, ("query_id", "value"), rid, "pair.predictions")
        if [p["query_id"] for p in pair["arms"][arm]["predictions"]] != query["query_ids"]:
            _fail(rid, "pair.predictions", "prediction query order differs")
    # The exact reference binds the background used by the predictor. Its schema
    # and fitting authority belong to the source workflow, not a second executor.
    _verified_bytes(binding["background_ref"], roots, rid, "pair.background")
    return binding, query, refs


def _attribute_losses(predictions: list, targets: list, loss: str, rid: str) -> list[float]:
    import math

    def scalar(value):
        if isinstance(value, str):
            return True
        try:
            return type(value) in (int, float) and math.isfinite(value)
        except OverflowError:
            return False

    result = []
    for predicted, target in zip(predictions, targets, strict=True):
        if not scalar(predicted) or not scalar(target):
            _fail(rid, "pair.values", "expected nonmissing finite scalar target and prediction")
        if loss == "absolute_error":
            if type(predicted) not in (int, float) or type(target) not in (int, float):
                _fail(rid, "pair.values", "absolute error requires numeric values")
            value = abs(predicted - target)
        else:
            value = float(predicted != target)
        if not math.isfinite(value):
            _fail(rid, "pair.loss", "nonfinite realized loss")
        result.append(float(value))
    return result


def attribute_contrasts(
    report: dict, inputs_ref: dict, *, run_roots: Mapping[str, Path], output_root: Path,
) -> dict:
    """Publish a private evaluator section from completed, sealed paired answers.

    This reads no callable and never fits, predicts, selects a method, or updates
    old scores. Source workflows export this explicit loss/identity protocol.
    """
    value = validate_report_envelope(report)
    rid = value["report_id"]
    if value["visibility_phase"] != "private":
        _fail(rid, "visibility_phase", "attribute details require a private evaluator report")
    if value["sections"].get("attribute_contrasts"):
        _fail(rid, "sections.attribute_contrasts", "use a new report ID for another calculation")
    inputs = _contrast_json(inputs_ref, run_roots, rid, "attribute_inputs")
    _contrast_fields(inputs, ("schema_version", "analysis", "source_report", "prediction_seal"),
                     rid, "attribute_inputs")
    if inputs["schema_version"] != ATTRIBUTE_INPUT_VERSION:
        _fail(rid, "attribute_inputs.schema_version", "unsupported input artifact")
    analysis = validate_attribute_analysis(inputs["analysis"])
    claim_contract = study_contract.validate_study_contract(_contrast_json(
        value["claim_ref"]["artifact_ref"], run_roots, rid, "claim_ref"
    ))
    claims = {c["claim_id"]: c for c in claim_contract["claims"]}
    claim = claims.get(value["claim_ref"]["claim_id"])
    if claim is None or claim["independent_unit"] != value["independent_unit"]:
        _fail(rid, "claim_ref", "claim identity or independent unit differs")
    game = analysis["game_signature"]
    if claim_contract["schema_version"] == "study-contract-v2":
        expected_game = game
    else:
        expected_game = {key: game["score_aggregation_unit" if key == "score_unit" else key]
                         for key in study_contract.GAME_FIELDS}
    if artifacts.json_bytes(claim["game_signature"]) != artifacts.json_bytes(expected_game):
        _fail(rid, "claim_ref.game_signature", "claim and attribute analysis games differ")
    # Both gates precede every prediction/truth read; their exact references and
    # roster are the authority, not the mere existence of a file named 'seal'.
    source = _contrast_json(inputs["source_report"], run_roots, rid, "source_report")
    seal = _contrast_json(inputs["prediction_seal"], run_roots, rid, "prediction_seal")
    _contrast_fields(source, ("schema_version", "prediction_seal", "source_refs", "state"),
                     rid, "source_report")
    _contrast_fields(seal, ("schema_version", "analysis_sha256", "pairs"), rid, "prediction_seal")
    if (source["schema_version"] != "attribute-contrast-source-report-v1"
            or source["state"] != "scored" or source["prediction_seal"] != inputs["prediction_seal"]
            or seal["schema_version"] != "attribute-contrast-prediction-seal-v1"
            or seal["analysis_sha256"] != artifacts.fingerprint(analysis)):
        _fail(rid, "source_report", "report/prediction seal or analysis binding differs")
    if not isinstance(source["source_refs"], list) or not source["source_refs"]:
        _fail(rid, "source_report.source_refs", "explicit original source artifacts required")
    parents = [inputs_ref, inputs["source_report"], inputs["prediction_seal"],
               *source["source_refs"]]
    if not isinstance(seal["pairs"], list):
        _fail(rid, "prediction_seal.pairs", "expected sealed pair roster")
    checked, pair_ids, draws, target_queries = [], set(), set(), {}
    for ref in seal["pairs"]:
        pair = _contrast_json(ref, run_roots, rid, "prediction_seal.pairs")
        binding, query, refs = _attribute_pair(pair, analysis, run_roots, rid)
        if pair["pair_id"] in pair_ids:
            _fail(rid, "pair", "duplicate pair ID")
        pair_ids.add(pair["pair_id"])
        for target, row in zip(binding["target_ids"], query["rows"], strict=True):
            draw = (binding["population_id"], target, binding["release_id"])
            if draw in draws:
                _fail(rid, "pair", "duplicate target/release draw")
            draws.add(draw)
            key = (binding["population_id"], target)
            digest = artifacts.fingerprint(row)
            if key in target_queries and target_queries[key] != digest:
                _fail(rid, "pair.query", "same target ID has different known values")
            target_queries[key] = digest
        parents.extend([ref, *refs])
        checked.append((pair, binding, query))
    # Verify all declared provenance before any truth is parsed.
    for ref in parents:
        _reference(ref, rid, "attribute_inputs.parents")
        _verified_bytes(ref, run_roots, rid, "attribute_inputs.parents")
    rows, target_truths = [], {}
    for pair, binding, query in checked:
        truth = _contrast_json(binding["truth_ref"], run_roots, rid, "pair.truth")
        _contrast_fields(truth, ("query_ids", "target_column", "values"), rid, "pair.truth")
        if (truth["query_ids"] != query["query_ids"]
                or truth["target_column"] != analysis["attribute_task"]["target"]
                or not isinstance(truth["values"], list)
                or len(truth["values"]) != len(query["query_ids"])):
            _fail(rid, "pair.truth", "query order, target or support differs")
        losses = {arm: _attribute_losses(
            [p["value"] for p in pair["arms"][arm]["predictions"]], truth["values"],
            analysis["loss"], rid,
        ) for arm in _ATTRIBUTE_ARMS}
        for i, target in enumerate(binding["target_ids"]):
            key = (binding["population_id"], target)
            digest = artifacts.fingerprint(truth["values"][i])
            if key in target_truths and target_truths[key] != digest:
                _fail(rid, "pair.truth", "same target ID has different target values")
            target_truths[key] = digest
            realized = {arm: losses[arm][i] for arm in _ATTRIBUTE_ARMS}
            rows.append({
                "pair_id": pair["pair_id"], "population_id": binding["population_id"],
                "release_id": binding["release_id"], "target_id": target,
                "query_id": query["query_ids"][i], "losses": realized,
                "prediction_gain": realized["background"] - realized["included"],
                "inclusion_gain": realized["excluded"] - realized["included"],
            })
    targets = {}
    for row in rows:
        key = (row["population_id"], row["target_id"])
        targets.setdefault(key, []).append(row)
    target_means = [{"population_id": pop, "target_id": target, "release_support": len(items),
                     **{gain: _attribute_mean([r[gain] for r in items])
                        for gain in ("prediction_gain", "inclusion_gain")}}
                    for (pop, target), items in sorted(targets.items())]
    populations = {}
    for row in target_means:
        populations.setdefault(row["population_id"], []).append(row)
    population_means = [{"population_id_sha256": artifacts.fingerprint(pop),
                         "target_support": len(items),
                         **{gain: _attribute_mean([r[gain] for r in items])
                            for gain in ("prediction_gain", "inclusion_gain")}}
                        for pop, items in sorted(populations.items())]
    detail = {"schema_version": "attribute-contrast-targets-v1", "analysis": analysis,
              "pairs": rows, "targets": target_means}
    # Check scalar subtraction/aggregation overflow before publishing any output.
    artifacts.json_bytes(detail)
    directory = Path(output_root)
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    directory.chmod(0o700)
    detail_path = directory / f"{rid}.attribute-targets.json"
    artifacts.publish_json(detail_path, detail)
    value["sections"]["attribute_contrasts"] = {
        "schema_version": "attribute-contrasts-v1", "analysis": analysis,
        "inputs_ref": inputs_ref, "private_targets": artifacts.reference(detail_path, directory),
        "pair_support": len(checked), "target_support": len(targets),
        "query_support": len(rows),
        "declared_population_support": len(populations), "population_means": population_means,
        **{gain: _attribute_mean([r[gain] for r in population_means])
           for gain in ("prediction_gain", "inclusion_gain")},
        "missing_reason": None if rows else "no_paired_targets",
        "confidence_interval": None,
        "interval_reason": "Independent population custody and uncertainty engine are not supplied",
        "independence_established": False, "inclusion_effect_scope": "declared_paired_publication",
    }
    by_ref = {artifacts.fingerprint(ref): ref for ref in [*value["parent_refs"], *parents]}
    value["parent_refs"] = list(by_ref.values())
    value["execution_state"] = "execution_observed"
    return build_study_report(value, run_roots=run_roots, output_root=directory)
