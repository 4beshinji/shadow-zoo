"""Opt-in claim metadata and explicit, evaluator-owned evidence verification.

This Zoo-original contract does not infer scientific support, authenticate a
signer, execute a method, or read any artifact during metadata validation.
"""

from __future__ import annotations

import copy
import math
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any, NoReturn

from . import artifacts

SCHEMA_VERSION = "study-contract-v1"
SCHEMA_VERSION_V2 = "study-contract-v2"
GAME_SCHEMA_VERSION = "zoo-game-signature-v2"
CLAIM_TYPES = (
    "fixture", "interface", "registered_condition", "transfer", "official", "formal_guarantee",
)
EVIDENCE_KINDS = (
    "source_static", "test_defined", "execution_observed", "empirical_confirmed", "planned",
)
EVIDENCE_CATEGORIES = (
    "source", "test", "execution", "official_result", "dp_proof", "dp_accounting",
)
SCOPE_FIELDS = (
    "workflow", "population", "sampling_rule", "corpus_revision", "generator_revision",
    "calibration", "primary_contrast", "run_anchor", "disclosure_history",
)
GAME_FIELDS = (
    "split_unit", "membership_unit", "score_unit", "intervention", "count_visibility",
    "donor_law", "query_columns", "aggregation", "weighting", "metric",
)
GAME_V2_FIELDS = (
    "schema_version", "game_id", "split_unit", "split_scope", "membership_unit",
    "membership_inclusion", "score_aggregation_unit", "independent_cluster_unit",
    "privacy_unit", "intervention", "intervention_unit", "cardinality_policy",
    "count_visibility", "donor_law", "query_unit", "query_columns", "aggregation",
    "weighting", "metric", "fpr_unit", "target_fpr", "fpr_policy", "identity_scope",
    "entity_namespace", "unknown_reasons",
)
CLAIM_FIELDS = (
    "claim_id", "question_id", "claim_type", "estimand", "game_signature", "scope",
    "input_authority", "role", "independent_unit", "implementation_state", "support_state",
    "evidence_state", "evidence_refs", "claim_refs", "unknown_reasons", "transfer",
    "formal_guarantee",
)
_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]*\Z")
_SHA = re.compile(r"[a-f0-9]{64}\Z")
_OBSERVED = {"execution_observed", "empirical_confirmed"}


def _fail(claim_id: object, field: str, message: str) -> NoReturn:
    raise ValueError(f"claim {claim_id}: {field}: {message}")


def _fields(value: Any, expected: Sequence[str], cid: object, field: str) -> None:
    if not isinstance(value, dict):
        _fail(cid, field, f"expected exactly {', '.join(expected)}")
    if set(value) != set(expected):
        missing = sorted(set(expected) - set(value))
        extra = sorted(str(key) for key in set(value) - set(expected))
        _fail(cid, field, f"missing fields {missing}; unknown fields {extra}")


def _text(value: Any, cid: object, field: str) -> None:
    if not isinstance(value, str) or not value.strip():
        _fail(cid, field, "expected nonempty text")


def _identity(value: Any, cid: object, field: str) -> None:
    if not isinstance(value, str) or not _ID.fullmatch(value):
        _fail(cid, field, "invalid ID")


def _enum(value: Any, choices: Sequence[Any], cid: object, field: str) -> None:
    if value not in choices:
        _fail(cid, field, f"expected one of {choices}")


def _strings(value: Any, cid: object, field: str, *, ids: bool = False) -> None:
    if not isinstance(value, list):
        _fail(cid, field, "expected an array")
    for item in value:
        (_identity if ids else _text)(item, cid, field)
    if len(set(value)) != len(value):
        _fail(cid, field, "duplicate values")


def _digest(value: Any, cid: object, field: str) -> None:
    if not isinstance(value, str) or not _SHA.fullmatch(value):
        _fail(cid, field, "expected full lowercase SHA256")


@dataclass(frozen=True)
class GameSignature:
    """Declared game semantics, separate from entity custody and backend support.

    This new v2 type is opt-in. Legacy v1 game dictionaries retain their exact
    fields and interpretation. Entity IDs and seed counts prove no identity or
    independence. Hierarchy/assignment validation belongs to group_protocol.
    """

    game_id: str
    split_unit: str
    split_scope: str
    membership_unit: str
    membership_inclusion: str
    score_aggregation_unit: str
    independent_cluster_unit: str | None
    privacy_unit: str
    intervention: str
    intervention_unit: str
    cardinality_policy: str
    count_visibility: str
    donor_law: str
    query_unit: str
    query_columns: tuple[str, ...]
    aggregation: str
    weighting: str
    metric: str
    fpr_unit: str
    target_fpr: float | None
    fpr_policy: str
    identity_scope: str
    entity_namespace: str
    unknown_reasons: tuple[tuple[str, str], ...] = ()
    schema_version: str = GAME_SCHEMA_VERSION

    def __post_init__(self) -> None:
        gid = self.game_id
        _identity(gid, gid, "game_id")
        _enum(self.schema_version, (GAME_SCHEMA_VERSION,), gid, "schema_version")
        if not isinstance(self.query_columns, (list, tuple)):
            _fail(gid, "query_columns", "expected ordered columns")
        _strings(list(self.query_columns), gid, "query_columns")
        object.__setattr__(self, "query_columns", tuple(self.query_columns))
        for field in (
            "split_unit", "membership_unit", "score_aggregation_unit", "privacy_unit",
            "intervention_unit", "query_unit", "fpr_unit",
        ):
            _identity(getattr(self, field), gid, field)
        for field in ("donor_law", "aggregation", "weighting", "metric", "fpr_policy",
                      "identity_scope", "entity_namespace"):
            _text(getattr(self, field), gid, field)
        _enum(self.split_scope, ("all_roles", "within_role", "within_fold"), gid, "split_scope")
        _enum(self.membership_inclusion, ("single_record", "all_records"),
              gid, "membership_inclusion")
        if (self.membership_unit == "record") != (self.membership_inclusion == "single_record"):
            _fail(gid, "membership_inclusion", "record is single_record; entities need all_records")
        _enum(self.intervention, ("observational_membership", "replace_one", "add_remove"),
              gid, "intervention")
        if self.intervention_unit != self.membership_unit:
            _fail(gid, "intervention_unit", "must identify the declared membership unit")
        _enum(self.cardinality_policy,
              ("fixed_records", "fixed_membership_units", "variable_records"),
              gid, "cardinality_policy")
        if self.intervention == "add_remove" and self.cardinality_policy != "variable_records":
            _fail(gid, "cardinality_policy", "add/remove changes record count")
        if self.intervention == "replace_one" and self.membership_unit == "record":
            if self.cardinality_policy != "fixed_records":
                _fail(gid, "cardinality_policy", "single-record replacement fixes record count")
        _enum(self.count_visibility, ("public", "hidden"), gid, "count_visibility")
        reasons = self.unknown_reasons
        if isinstance(reasons, Mapping):
            reasons = tuple(reasons.items())
        if not isinstance(reasons, tuple) or any(
            not isinstance(pair, tuple) or len(pair) != 2 for pair in reasons
        ):
            _fail(gid, "unknown_reasons", "expected named unknown reasons")
        names = []
        for field, reason in reasons:
            _text(field, gid, "unknown_reasons")
            _text(reason, gid, f"unknown_reasons.{field}")
            names.append(field)
        unknown = {"independent_cluster_unit"} if self.independent_cluster_unit is None else set()
        if len(set(names)) != len(names) or set(names) != unknown:
            _fail(gid, "unknown_reasons", "give exactly the unknown independent_cluster_unit")
        object.__setattr__(self, "unknown_reasons", tuple(sorted(reasons)))
        if self.independent_cluster_unit is not None:
            _identity(self.independent_cluster_unit, gid, "independent_cluster_unit")
        if self.fpr_policy == "not_applicable":
            if self.fpr_unit != "not_applicable" or self.target_fpr is not None:
                _fail(gid, "target_fpr",
                      "fpr_policy=not_applicable requires not_applicable unit and null target")
        elif (self.fpr_unit == "not_applicable" or type(self.target_fpr) not in (int, float)
              or not 0 <= self.target_fpr <= 1 or not math.isfinite(self.target_fpr)):
            _fail(gid, "target_fpr", "FPR policy needs an explicit unit and finite target in [0,1]")

    @classmethod
    def from_dict(cls, value: dict) -> GameSignature:
        """Parse all v2 fields strictly, without guessing missing legacy fields."""
        gid = value.get("game_id", "<unknown>") if isinstance(value, dict) else "<unknown>"
        _fields(value, GAME_V2_FIELDS, gid, "game_signature")
        if not isinstance(value["query_columns"], list):
            _fail(gid, "query_columns", "expected a JSON array")
        if not isinstance(value["unknown_reasons"], dict):
            _fail(gid, "unknown_reasons", "expected a JSON object")
        return cls(**value)

    def as_dict(self) -> dict:
        """Return independent finite metadata; IDs are labels, not evidence."""
        result = {field: getattr(self, field) for field in GAME_V2_FIELDS}
        result["query_columns"] = list(self.query_columns)
        result["unknown_reasons"] = dict(self.unknown_reasons)
        return result


def compare_game_signature(left: GameSignature | dict, right: GameSignature | dict) -> dict:
    """List semantic differences; unknown units cannot establish comparability.

    A renamed game_id is an alias, not a different independent experiment.
    The comparison requires explicit v2 metadata; it cannot upgrade a v1 game.
    """
    a = left if isinstance(left, GameSignature) else GameSignature.from_dict(left)
    b = right if isinstance(right, GameSignature) else GameSignature.from_dict(right)
    av, bv = a.as_dict(), b.as_dict()
    ignored = {"game_id", "unknown_reasons"}
    differences = {
        field: {"left": av[field], "right": bv[field]}
        for field in GAME_V2_FIELDS if field not in ignored
        and artifacts.fingerprint(av[field]) != artifacts.fingerprint(bv[field])
    }
    unknown = sorted(set(dict(a.unknown_reasons)) | set(dict(b.unknown_reasons)))
    return {"comparable": not differences and not unknown, "differences": differences,
            "unknown_fields": unknown, "game_ids": [a.game_id, b.game_id]}


def _artifact_ref(value: Any, cid: object, field: str) -> None:
    _fields(value, ("run_id", "artifact"), cid, field)
    _identity(value["run_id"], cid, f"{field}.run_id")
    record = value["artifact"]
    _fields(record, ("path", "sha256", "bytes"), cid, f"{field}.artifact")
    name = record["path"]
    _text(name, cid, f"{field}.artifact.path")
    path = PurePosixPath(name)
    if (
        path.is_absolute() or ".." in path.parts or "\\" in name or "\x00" in name
        or path.as_posix() != name or name == "."
    ):
        _fail(cid, f"{field}.artifact.path", "unsafe or noncanonical path")
    _digest(record["sha256"], cid, f"{field}.artifact.sha256")
    if type(record["bytes"]) is not int or record["bytes"] < 0:
        _fail(cid, f"{field}.artifact.bytes", "expected a nonnegative integer")


def _claim_metadata(value: Any, *, game_version: int = 1) -> None:
    cid = value.get("claim_id", "<unknown>") if isinstance(value, dict) else "<unknown>"
    _fields(value, CLAIM_FIELDS, cid, "claim")
    for field in ("claim_id", "question_id"):
        _identity(value[field], cid, field)
    _enum(value["claim_type"], CLAIM_TYPES, cid, "claim_type")
    _text(value["estimand"], cid, "estimand")
    if game_version == 1:
        _fields(value["game_signature"], GAME_FIELDS, cid, "game_signature")
        for field, item in value["game_signature"].items():
            (_strings if field == "query_columns" else _text)(item, cid, f"game_signature.{field}")
    else:
        try:
            GameSignature.from_dict(value["game_signature"])
        except ValueError as error:
            _fail(cid, "game_signature", str(error))
    _fields(value["scope"], SCOPE_FIELDS, cid, "scope")
    _enum(value["independent_unit"], (None, "record", "person", "group", "population"),
          cid, "independent_unit")
    reasons = value["unknown_reasons"]
    if not isinstance(reasons, dict):
        _fail(cid, "unknown_reasons", "expected an object")
    unknown = {f"scope.{k}" for k, v in value["scope"].items() if v is None}
    if value["independent_unit"] is None:
        unknown.add("independent_unit")
    if set(reasons) != unknown:
        _fail(cid, "unknown_reasons", "must give exactly the unknown fields")
    for field, reason in reasons.items():
        _text(reason, cid, f"unknown_reasons.{field}")
    for field, item in value["scope"].items():
        if item is not None or field == "workflow":
            _text(item, cid, f"scope.{field}")
    _fields(value["input_authority"], ("actor", "visible_inputs", "hidden_inputs"),
            cid, "input_authority")
    authority = value["input_authority"]
    _identity(authority["actor"], cid, "input_authority.actor")
    for field in ("visible_inputs", "hidden_inputs"):
        _strings(authority[field], cid, f"input_authority.{field}")
    if set(authority["visible_inputs"]) & set(authority["hidden_inputs"]):
        _fail(cid, "input_authority", "visible and hidden inputs overlap")
    _enum(value["role"], ("fit", "selection", "calibration", "confirmation", "evaluator",
                          "documentation"), cid, "role")
    _enum(value["implementation_state"], ("planned", "implemented", "not_applicable"),
          cid, "implementation_state")
    _enum(value["support_state"], ("not_assessed", "needs_evidence", "supported", "refuted"),
          cid, "support_state")
    _enum(value["evidence_state"], ("not_provided", "provided"), cid, "evidence_state")
    _strings(value["evidence_refs"], cid, "evidence_refs", ids=True)
    _strings(value["claim_refs"], cid, "claim_refs", ids=True)
    provided = value["evidence_state"] == "provided"
    if provided != bool(value["evidence_refs"]):
        _fail(cid, "evidence_refs", "must agree with evidence_state")
    if not provided and value["support_state"] in {"supported", "refuted"}:
        _fail(cid, "support_state", "no evidence provided")
    if value["claim_type"] == "transfer":
        transfer = value["transfer"]
        _fields(transfer, ("mode", "setting_sha256", "selection_scope"), cid, "transfer")
        _enum(transfer["mode"], ("without_target_tuning",), cid, "transfer.mode")
        _digest(transfer["setting_sha256"], cid, "transfer.setting_sha256")
        _text(transfer["selection_scope"], cid, "transfer.selection_scope")
    elif value["transfer"] is not None:
        _fail(cid, "transfer", "only transfer claims carry this field")
    if value["claim_type"] == "formal_guarantee":
        formal = value["formal_guarantee"]
        _fields(formal, ("assumptions", "proof_refs", "accounting_refs"), cid,
                "formal_guarantee")
        _text(formal["assumptions"], cid, "formal_guarantee.assumptions")
        for field in ("proof_refs", "accounting_refs"):
            _strings(formal[field], cid, f"formal_guarantee.{field}", ids=True)
            if not formal[field] or set(formal[field]) - set(value["evidence_refs"]):
                _fail(cid, f"formal_guarantee.{field}", "nonempty claim evidence subset required")
    elif value["formal_guarantee"] is not None:
        _fail(cid, "formal_guarantee", "only formal guarantee claims carry this field")


def validate_study_contract(contract: dict) -> dict:
    """Validate a closed metadata graph without reading files; return a deep copy.

    Support states are declarations. Neither this API nor byte verification
    establishes scientific validity, physical independence or a privacy proof.
    """
    _fields(contract, ("schema_version", "claims", "evidence"), "<contract>", "contract")
    _enum(contract["schema_version"], (SCHEMA_VERSION, SCHEMA_VERSION_V2),
          "<contract>", "schema_version")
    game_version = 1 if contract["schema_version"] == SCHEMA_VERSION else 2
    if not isinstance(contract["claims"], list) or not contract["claims"]:
        _fail("<contract>", "claims", "expected a nonempty array")
    if not isinstance(contract["evidence"], list):
        _fail("<contract>", "evidence", "expected an array")
    claims: dict[str, dict] = {}
    contrasts: dict[tuple[str, str], dict] = {}
    for claim in contract["claims"]:
        _claim_metadata(claim, game_version=game_version)
        cid = claim["claim_id"]
        if cid in claims:
            _fail(cid, "claim_id", "duplicate ID")
        claims[cid] = claim
        key = (claim["question_id"], claim["estimand"])
        if key in contrasts:
            previous = contrasts[key]
            comparable = (previous == claim["game_signature"] if game_version == 1 else
                          compare_game_signature(previous, claim["game_signature"])["comparable"])
            if not comparable:
                if game_version == 1:
                    _fail(cid, "game_signature", "different games in the same primary contrast")
                difference = compare_game_signature(previous, claim["game_signature"])
                _fail(cid, "game_signature", f"incomparable primary contrast: {difference}")
        contrasts[key] = claim["game_signature"]
    evidence: dict[str, dict] = {}
    for node in contract["evidence"]:
        eid = node.get("evidence_id", "<unknown>") if isinstance(node, dict) else "<unknown>"
        owners = [c["claim_id"] for c in claims.values() if eid in c["evidence_refs"]]
        cid = ",".join(owners) or "<unreferenced>"
        field = f"evidence.{eid}"
        _fields(node, ("evidence_id", "kind", "category", "artifact_ref"), cid, field)
        _identity(eid, cid, f"{field}.evidence_id")
        if eid in evidence:
            _fail(cid, field, "duplicate ID")
        _enum(node["kind"], EVIDENCE_KINDS, cid, f"{field}.kind")
        _enum(node["category"], EVIDENCE_CATEGORIES, cid, f"{field}.category")
        if node["artifact_ref"] is not None:
            _artifact_ref(node["artifact_ref"], cid, f"{field}.artifact_ref")
        elif node["kind"] in _OBSERVED:
            _fail(cid, f"{field}.artifact_ref", "observed evidence requires an artifact")
        evidence[eid] = node
    for cid, claim in claims.items():
        for field, catalog in (("claim_refs", claims), ("evidence_refs", evidence)):
            if set(claim[field]) - set(catalog):
                _fail(cid, field, "unresolved ID")
        nodes = [evidence[eid] for eid in claim["evidence_refs"]]
        if claim["support_state"] in {"supported", "refuted"}:
            if claim["claim_type"] in {"registered_condition", "transfer", "official"}:
                category = "official_result" if claim["claim_type"] == "official" else "execution"
                if not any(n["kind"] in _OBSERVED and n["category"] == category for n in nodes):
                    _fail(cid, "support_state", f"requires observed {category} evidence")
            if all(n["kind"] == "planned" for n in nodes):
                _fail(cid, "support_state", "planned evidence is not support")
        if claim["claim_type"] == "formal_guarantee":
            for field, category in (("proof_refs", "dp_proof"),
                                    ("accounting_refs", "dp_accounting")):
                for eid in claim["formal_guarantee"][field]:
                    node = evidence[eid]
                    if (node["category"] != category or node["artifact_ref"] is None
                            or node["kind"] == "planned"):
                        _fail(cid, f"formal_guarantee.{field}", f"requires {category} artifact")
    # Iterative depth-first traversal also handles long research lineages.
    done: set[str] = set()
    for start in claims:
        active: set[str] = set()
        stack = [(start, False)]
        while stack:
            cid, leaving = stack.pop()
            if leaving:
                active.remove(cid)
                done.add(cid)
            elif cid in active:
                _fail(cid, "claim_refs", "cyclic claim graph")
            elif cid not in done:
                active.add(cid)
                stack.append((cid, True))
                stack.extend((parent, False) for parent in reversed(claims[cid]["claim_refs"]))
    return copy.deepcopy(contract)


def validate_claim(
    claim: dict, *, claims: Sequence[dict] = (), evidence: Sequence[dict] = (),
    schema_version: str = SCHEMA_VERSION,
) -> dict:
    """Validate one claim plus its explicitly supplied peer/evidence closure."""
    contract = {"schema_version": schema_version, "claims": [claim, *claims],
                "evidence": list(evidence)}
    return validate_study_contract(contract)["claims"][0]


def verify_evidence_refs(contract: dict, *, run_roots: Mapping[str, Path]) -> list[dict]:
    """Hash only declared artifacts in evaluator-selected roots; never edit them.

    The mapping is a trusted evaluator input, not a path supplied by a claim.
    Returns verified references, without promoting any declared support state.
    """
    checked = validate_study_contract(contract)
    verified = []
    referenced = {eid for claim in checked["claims"] for eid in claim["evidence_refs"]}
    for node in checked["evidence"]:
        if node["evidence_id"] not in referenced or node["artifact_ref"] is None:
            continue
        ref = node["artifact_ref"]
        owners = ",".join(c["claim_id"] for c in checked["claims"]
                          if node["evidence_id"] in c["evidence_refs"])
        field = f"evidence.{node['evidence_id']}.artifact_ref"
        if ref["run_id"] not in run_roots:
            _fail(owners, f"{field}.run_id", "run root not supplied by evaluator")
        try:
            artifacts.verify(Path(run_roots[ref["run_id"]]), [ref["artifact"]])
        except (OSError, ValueError, RuntimeError) as error:
            _fail(owners, field, str(error))
        verified.append(ref)
    return verified


# A06-W01: opt-in evaluator comparison declarations. The preceding claim APIs
# retain their exact schemas. This section reads no files or observations.
COMPARISON_SCHEMA_VERSION = "study-comparisons-v1"
COMPARISON_QUESTION_KINDS = (
    "aia_inclusion", "same_release_mia", "learning_transfer", "selected_baseline",
    "other_corpus", "downstream_utility",
)
_COMPARISON_FIELDS = (
    "schema_version", "study_contract_schema_version", "study_report_schema_version",
    "contract_id", "batch_id", "phase", "registered_contract_sha256", "opening_ref",
    "derived_exploratory_from", "comparisons", "catalog",
)
_COMPARISON_HASH_FIELDS = (
    "schema_version", "study_contract_schema_version", "study_report_schema_version",
    "contract_id", "batch_id", "derived_exploratory_from", "comparisons",
)
_COMPARISON_AXES = (
    "release", "training_source", "background_source", "evaluation_source",
    "information_budget", "compute_budget", "publication_quantity",
)


class ComparisonValidationError(ValueError):
    """A structural declaration or paired-identity refusal, not a score result."""

    def __init__(self, reason_code: str, field: str) -> None:
        self.reason_code = reason_code
        self.field = field
        super().__init__(f"comparison {field}: {reason_code}")


def _comparison_fail(code: str, field: str) -> NoReturn:
    raise ComparisonValidationError(code, field)


def _comparison_fields(value: Any, fields: Sequence[str], path: str) -> None:
    if type(value) is not dict or set(value) != set(fields):
        _comparison_fail("invalid_metadata", path)


def _comparison_text(value: Any, path: str) -> None:
    if type(value) is not str or not value.strip():
        _comparison_fail("invalid_metadata", path)


def _comparison_id(value: Any, path: str) -> None:
    if type(value) is not str or not _ID.fullmatch(value):
        _comparison_fail("invalid_metadata", path)


def _comparison_sha(value: Any, path: str) -> None:
    if type(value) is not str or not _SHA.fullmatch(value):
        _comparison_fail("invalid_metadata", path)


def _comparison_list(value: Any, path: str, *, nonempty: bool = False) -> None:
    if type(value) is not list or (nonempty and not value):
        _comparison_fail("invalid_metadata", path)
    for item in value:
        _comparison_id(item, path)
    if len(set(value)) != len(value):
        _comparison_fail("invalid_metadata", path)


def _comparison_enum(value: Any, choices: Sequence[str], path: str) -> None:
    if type(value) is not str or value not in choices:
        _comparison_fail("invalid_metadata", path)


def _comparison_columns(value: Any, path: str) -> None:
    if type(value) is not list:
        _comparison_fail("invalid_metadata", path)
    for name in value:
        _comparison_text(name, path)
    if len(set(value)) != len(value):
        _comparison_fail("invalid_metadata", path)


def _comparison_finite_number(value: Any) -> bool:
    if type(value) not in (int, float):
        return False
    try:
        return math.isfinite(value)
    except OverflowError:
        return False


def _comparison_plain(value: Any, active: set[int] | None = None) -> None:
    """Require plain finite JSON metadata, including inside budget declarations."""
    if value is None or type(value) in (str, bool, int):
        return
    if type(value) is float:
        if not math.isfinite(value):
            _comparison_fail("invalid_metadata", "nonfinite_json")
        return
    if type(value) not in (dict, list):
        _comparison_fail("invalid_metadata", "plain_json")
    active = set() if active is None else active
    if id(value) in active:
        _comparison_fail("invalid_metadata", "cyclic_json")
    active.add(id(value))
    if type(value) is dict:
        if any(type(key) is not str for key in value):
            _comparison_fail("invalid_metadata", "json_object_key")
        children = value.values()
    else:
        children = value
    for child in children:
        _comparison_plain(child, active)
    active.remove(id(value))


def comparison_contract_hash(comparison_dict: dict) -> str:
    """Hash declared batch inputs/hypotheses, excluding opening state and catalog.

    This hash helper performs no comparison decision or filesystem verification.
    Call it before registration, then declare the returned hash explicitly.
    """
    _comparison_plain(comparison_dict)
    _comparison_fields(comparison_dict, _COMPARISON_FIELDS, "contract")
    return artifacts.fingerprint({key: comparison_dict[key] for key in _COMPARISON_HASH_FIELDS})


def _comparison_reasons(value: Any, fields: set[str], path: str) -> None:
    if type(value) is not dict or set(value) != fields:
        _comparison_fail("invalid_metadata", path)
    for reason in value.values():
        _comparison_text(reason, path)


def _comparison_game(value: dict, path: str) -> GameSignature:
    try:
        return GameSignature.from_dict(value)
    except (TypeError, ValueError, KeyError):
        _comparison_fail("game_signature_mismatch", path)


def _comparison_metric(value: Any, path: str) -> None:
    _comparison_fields(value, ("semantic_id", "direction", "role", "unit"), path)
    for key in ("semantic_id", "role", "unit"):
        _comparison_text(value[key], f"{path}.{key}")
    _comparison_enum(value["direction"], ("maximize", "minimize"), f"{path}.direction")


def _comparison_signature(value: Any, path: str) -> tuple[GameSignature, str]:
    _comparison_fields(value, (
        "kind", "comparison_type", "corpus_scope", "game_signature", "metric", "target",
        "known_columns",
    ), path)
    _comparison_enum(value["kind"], COMPARISON_QUESTION_KINDS, f"{path}.kind")
    _comparison_enum(value["comparison_type"], ("fixed_release", "generator_process"), path)
    _comparison_enum(value["corpus_scope"], (
        "within_corpus", "other_corpus_without_target_tuning",
    ), path)
    _comparison_metric(value["metric"], f"{path}.metric")
    _comparison_text(value["target"], f"{path}.target")
    _comparison_columns(value["known_columns"], f"{path}.known_columns")
    game = _comparison_game(value["game_signature"], f"{path}.game_signature")
    if (game.metric != value["metric"]["semantic_id"]
            or list(game.query_columns) != value["known_columns"]):
        _comparison_fail("paired_semantic_mismatch", path)
    if value["kind"] in ("same_release_mia", "selected_baseline"):
        if (value["comparison_type"] != "fixed_release"
                or value["corpus_scope"] != "within_corpus"):
            _comparison_fail("question_signature_mismatch", path)
    if value["kind"] == "same_release_mia" and game.intervention != "observational_membership":
        _comparison_fail("question_signature_mismatch", path)
    if value["kind"] == "aia_inclusion":
        if (value["comparison_type"] != "generator_process"
                or game.intervention not in ("replace_one", "add_remove")):
            _comparison_fail("question_signature_mismatch", path)
    other = value["kind"] == "other_corpus"
    if other != (value["corpus_scope"] == "other_corpus_without_target_tuning"):
        _comparison_fail("question_signature_mismatch", path)
    semantic = copy.deepcopy(value)
    semantic["game_signature"].pop("game_id")
    return game, artifacts.fingerprint(semantic)


def _comparison_assess(value: dict) -> dict:
    path = value.get("comparison_id", "<unknown>") if type(value) is dict else "<unknown>"
    _comparison_fields(value, (
        "comparison_id", "question_id", "analysis_role", "question_signature", "arms",
        "baseline_arm_id", "weights", "delta", "multiplicity", "population", "missing",
        "axis_dispositions", "scope", "unknown_reasons",
    ), path)
    _comparison_id(value["comparison_id"], path)
    _comparison_id(value["question_id"], f"{path}.question_id")
    _comparison_enum(value["analysis_role"], ("primary", "exploratory"), path)
    _comparison_text(value["scope"], f"{path}.scope")
    optional = ("baseline_arm_id", "weights", "delta", "multiplicity", "population")
    absent = {key for key in optional if value[key] is None}
    if absent and value["analysis_role"] == "primary":
        _comparison_fail("primary_spec_missing", path)
    _comparison_reasons(value["unknown_reasons"], absent, f"{path}.unknown_reasons")
    signature = value["question_signature"]
    game, signature_hash = _comparison_signature(signature, f"{path}.question_signature")
    unknown = set(absent)
    reasons: set[str] = set()
    point = not bool(absent & {"baseline_arm_id", "weights", "population"})
    ranking = True
    game_comparisons = []
    if absent:
        reasons.add("exploratory_spec_unavailable")
    if type(value["arms"]) is not list or len(value["arms"]) < 2:
        _comparison_fail("invalid_metadata", f"{path}.arms")
    arms: dict[str, dict] = {}
    for arm in value["arms"]:
        _comparison_fields(arm, (
            "arm_id", "game_signature", "metric", "target", "known_columns", "query_binding",
            "bindings",
        ), f"{path}.arms")
        aid = arm["arm_id"]
        _comparison_id(aid, f"{path}.arm_id")
        if aid in arms:
            _comparison_fail("invalid_metadata", f"{path}.duplicate_arm")
        arms[aid] = arm
        actual_game = _comparison_game(arm["game_signature"], f"{path}.{aid}.game_signature")
        difference = compare_game_signature(game, actual_game)
        game_comparisons.append({"arm_id": aid, "result": copy.deepcopy(difference)})
        if difference["differences"]:
            _comparison_fail("game_signature_mismatch", f"{path}.{aid}")
        for field in difference["unknown_fields"]:
            unknown.add(f"arms.{aid}.game_signature.{field}")
            # A02's full comparability result remains false and is returned
            # verbatim. An unknown outer independent unit alone does not erase
            # a descriptive same-target point contrast with known query/score
            # bindings. It never establishes population inference eligibility.
            if field != "independent_cluster_unit":
                point = False
        _comparison_metric(arm["metric"], f"{path}.{aid}.metric")
        if artifacts.fingerprint(arm["metric"]) != artifacts.fingerprint(signature["metric"]):
            _comparison_fail("metric_identity_mismatch", f"{path}.{aid}.metric")
        if (arm["target"] != signature["target"]
                or arm["known_columns"] != signature["known_columns"]):
            _comparison_fail("paired_semantic_mismatch", f"{path}.{aid}")
        query = arm["query_binding"]
        _comparison_fields(query, (
            "ordered_query_sha256", "truth_binding_sha256", "unknown_reasons",
        ), f"{path}.{aid}.query_binding")
        missing_query = {key for key in ("ordered_query_sha256", "truth_binding_sha256")
                         if query[key] is None}
        _comparison_reasons(query["unknown_reasons"], missing_query, f"{path}.{aid}.query")
        for key in ("ordered_query_sha256", "truth_binding_sha256"):
            if query[key] is None:
                unknown.add(f"arms.{aid}.query_binding.{key}")
                point = False
            else:
                _comparison_sha(query[key], f"{path}.{aid}.{key}")
        _comparison_fields(arm["bindings"], _COMPARISON_AXES, f"{path}.{aid}.bindings")
        for axis, binding in arm["bindings"].items():
            _comparison_fields(binding, ("state", "value", "reason"), f"{path}.{aid}.{axis}")
            _comparison_enum(binding["state"], ("known", "unknown", "not_applicable"), path)
            if binding["state"] == "known":
                if binding["reason"] is not None:
                    _comparison_fail("invalid_metadata", f"{path}.{aid}.{axis}.reason")
                if axis in _COMPARISON_AXES[:4]:
                    _comparison_sha(binding["value"], f"{path}.{aid}.{axis}.value")
                elif type(binding["value"]) is not dict or not binding["value"]:
                    _comparison_fail("invalid_metadata", f"{path}.{aid}.{axis}.value")
            else:
                if binding["value"] is not None:
                    _comparison_fail("invalid_metadata", f"{path}.{aid}.{axis}.value")
                _comparison_text(binding["reason"], f"{path}.{aid}.{axis}.reason")
                if binding["state"] == "unknown":
                    unknown.add(f"arms.{aid}.bindings.{axis}")
                    point = False
    if value["baseline_arm_id"] is not None:
        _comparison_id(value["baseline_arm_id"], f"{path}.baseline_arm_id")
        if value["baseline_arm_id"] not in arms:
            _comparison_fail("invalid_metadata", f"{path}.baseline_arm_id")
    for key, code in (("ordered_query_sha256", "ordered_query_mismatch"),
                      ("truth_binding_sha256", "truth_binding_mismatch")):
        known = {arm["query_binding"][key] for arm in arms.values()
                 if arm["query_binding"][key] is not None}
        if len(known) > 1:
            _comparison_fail(code, path)
    _comparison_fields(value["axis_dispositions"], _COMPARISON_AXES, path)
    process = signature["comparison_type"] == "generator_process"
    inclusion = signature["kind"] == "aia_inclusion"
    for axis, disposition in value["axis_dispositions"].items():
        _comparison_fields(disposition, ("mode", "reason"), f"{path}.{axis}")
        mode = disposition["mode"]
        _comparison_enum(mode, (
            "equal", "explicit_contrast", "intentional_treatment", "not_applicable",
        ), f"{path}.{axis}.mode")
        _comparison_text(disposition["reason"], f"{path}.{axis}.reason")
        if axis == "release":
            required = "intentional_treatment" if process else "equal"
            if mode != required:
                _comparison_fail("question_signature_mismatch", f"{path}.{axis}")
        elif inclusion and axis == "training_source":
            if mode != "intentional_treatment":
                _comparison_fail("source_binding_mismatch", f"{path}.{axis}")
        elif axis == "evaluation_source" or (process and axis in _COMPARISON_AXES[1:4]):
            if mode != "equal":
                _comparison_fail("source_binding_mismatch", f"{path}.{axis}")
        elif mode == "intentional_treatment":
            _comparison_fail("invalid_metadata", f"{path}.{axis}")
        bindings = [arm["bindings"][axis] for arm in arms.values()]
        if mode == "not_applicable":
            if (process or axis != "training_source"
                    or any(b["state"] != "not_applicable" for b in bindings)):
                _comparison_fail("source_binding_mismatch", f"{path}.{axis}")
        elif any(b["state"] == "not_applicable" for b in bindings):
            _comparison_fail("source_binding_mismatch", f"{path}.{axis}")
        if mode == "equal":
            known_values = {artifacts.fingerprint(b["value"]) for b in bindings
                            if b["state"] == "known"}
            if len(known_values) > 1:
                code = "fixed_release_mismatch" if axis == "release" else "source_binding_mismatch"
                _comparison_fail(code, f"{path}.{axis}")
        if mode == "explicit_contrast":
            ranking = False
            reasons.add("explicit_contrast_not_equal_information_ranking")
        elif mode == "intentional_treatment":
            ranking = False
            reasons.add("intentional_treatment_not_equal_information_ranking")
    weights = value["weights"]
    if weights is not None:
        _comparison_fields(weights, (
            "arm_coefficients", "within_population", "across_populations",
        ), f"{path}.weights")
        for key in ("within_population", "across_populations"):
            _comparison_text(weights[key], f"{path}.weights.{key}")
        coefficients = weights["arm_coefficients"]
        baseline = value["baseline_arm_id"]
        if (type(coefficients) is not dict or set(coefficients) != set(arms)
                or any(not _comparison_finite_number(w) for w in coefficients.values())):
            _comparison_fail("weights_invalid", f"{path}.weights")
        # An exploratory unknown baseline is retained without inferring it from
        # coefficient signs. Its assessment already prohibits a paired effect.
        if baseline is not None:
            if (coefficients[baseline] != -1
                    or any(w < 0 for aid, w in coefficients.items() if aid != baseline)):
                _comparison_fail("weights_invalid", f"{path}.weights")
            try:
                total = math.fsum(w for aid, w in coefficients.items() if aid != baseline)
            except OverflowError:
                _comparison_fail("weights_invalid", f"{path}.weights")
            if not math.isclose(total, 1, rel_tol=0, abs_tol=1e-12):
                _comparison_fail("weights_invalid", f"{path}.weights")
    delta = value["delta"]
    if delta is not None:
        _comparison_fields(delta, ("value", "unit"), f"{path}.delta")
        if (not _comparison_finite_number(delta["value"])
                or delta["value"] < 0 or delta["unit"] != signature["metric"]["unit"]):
            _comparison_fail("delta_invalid", f"{path}.delta")
    multiplicity = value["multiplicity"]
    if multiplicity is not None:
        _comparison_fields(multiplicity, (
            "family_id", "scope", "method", "unknown_reason",
        ), f"{path}.multiplicity")
        _comparison_id(multiplicity["family_id"], f"{path}.multiplicity.family_id")
        _comparison_list(multiplicity["scope"], path, nonempty=True)
        if multiplicity["method"] is None:
            _comparison_text(multiplicity["unknown_reason"], f"{path}.multiplicity")
            unknown.add("multiplicity.method")
        else:
            _comparison_text(multiplicity["method"], f"{path}.multiplicity.method")
            if multiplicity["unknown_reason"] is not None:
                _comparison_fail("invalid_metadata", f"{path}.multiplicity")
    population = value["population"]
    if population is not None:
        _comparison_fields(population, (
            "unit", "planned_ids", "independence_evidence_ref", "unknown_reasons",
        ), f"{path}.population")
        _comparison_enum(population["unit"], (
            "population", "source_component", "corpus_partition",
        ), f"{path}.population.unit")
        missing_population = {key for key in ("planned_ids", "independence_evidence_ref")
                              if population[key] is None}
        _comparison_reasons(population["unknown_reasons"], missing_population, path)
        unknown.update(f"population.{key}" for key in missing_population)
        if population["planned_ids"] is None:
            point = False
        else:
            _comparison_list(population["planned_ids"], path, nonempty=True)
        if population["independence_evidence_ref"] is not None:
            try:
                _artifact_ref(population["independence_evidence_ref"], path, "population")
            except ValueError:
                _comparison_fail("invalid_metadata", f"{path}.population.evidence_ref")
    _comparison_fields(value["missing"], (
        "policy", "paired_auxiliary", "scope_change_reason",
    ), f"{path}.missing")
    missing = value["missing"]
    _comparison_enum(missing["policy"], ("retain_planned_missing_null",), path)
    _comparison_enum(missing["paired_auxiliary"], (
        "none", "all_arm_common_complete_pairs",
    ), path)
    if missing["paired_auxiliary"] == "none":
        if missing["scope_change_reason"] is not None:
            _comparison_fail("invalid_metadata", f"{path}.missing")
    else:
        _comparison_text(missing["scope_change_reason"], f"{path}.missing")
    if not point:
        reasons.add("paired_estimation_not_established")
    else:
        reasons.add("declared_bindings_coherent")
    reasons.add("population_independence_not_verified_here")
    return {
        "comparison_id": value["comparison_id"], "question_id": value["question_id"],
        "question_signature_sha256": signature_hash, "point_estimation_allowed": point,
        "descriptive_point_status": "eligible_from_declared_bindings" if point
        else "not_established",
        "game_comparisons": game_comparisons,
        "equal_information_ranking": point and ranking,
        "independent_inference_status": "not_established", "population_interval": None,
        "reason_codes": sorted(reasons),
        "unknown_fields": sorted(unknown),
    }


def _comparison_checked(contract: dict) -> dict:
    _comparison_plain(contract)
    _comparison_fields(contract, _COMPARISON_FIELDS, "contract")
    for key, allowed in (("schema_version", COMPARISON_SCHEMA_VERSION),
                         ("study_contract_schema_version", SCHEMA_VERSION),
                         ("study_report_schema_version", "study-report-v1")):
        _comparison_enum(contract[key], (allowed,), key)
    for key in ("contract_id", "batch_id"):
        _comparison_id(contract[key], key)
    _comparison_enum(contract["phase"], ("registered", "opened"), "phase")
    _comparison_sha(contract["registered_contract_sha256"], "registered_contract_sha256")
    parent = contract["derived_exploratory_from"]
    if parent is not None:
        _comparison_fields(parent, ("contract_id", "batch_id", "contract_sha256"), "parent")
        for key in ("contract_id", "batch_id"):
            _comparison_id(parent[key], f"parent.{key}")
            if parent[key] == contract[key]:
                _comparison_fail("opened_batch_change", f"parent.{key}")
        _comparison_sha(parent["contract_sha256"], "parent.contract_sha256")
    if contract["phase"] == "opened":
        from .exposure_ledger import EventRef

        _comparison_fields(contract["opening_ref"], ("event_id", "sha256"), "opening_ref")
        try:
            EventRef(**contract["opening_ref"])
        except ValueError:
            _comparison_fail("invalid_metadata", "opening_ref")
    elif contract["opening_ref"] is not None:
        _comparison_fail("invalid_metadata", "opening_ref")
    if type(contract["comparisons"]) is not list or not contract["comparisons"]:
        _comparison_fail("invalid_metadata", "comparisons")
    assessments, ids, signatures = [], set(), {}
    families: dict[str, list[dict]] = {}
    for comparison in contract["comparisons"]:
        assessment = _comparison_assess(comparison)
        if parent is not None and comparison["analysis_role"] != "exploratory":
            _comparison_fail("derived_analysis_must_be_exploratory", "comparisons")
        cid, qid = assessment["comparison_id"], assessment["question_id"]
        if cid in ids:
            _comparison_fail("invalid_metadata", "duplicate_comparison_id")
        ids.add(cid)
        if qid in signatures and signatures[qid] != assessment["question_signature_sha256"]:
            _comparison_fail("question_signature_mismatch", qid)
        signatures[qid] = assessment["question_signature_sha256"]
        assessments.append(assessment)
        if comparison["multiplicity"] is not None:
            family = comparison["multiplicity"]["family_id"]
            families.setdefault(family, []).append(comparison)
    for family, comparisons in families.items():
        roster = {c["comparison_id"] for c in comparisons}
        policies = set()
        for comparison in comparisons:
            m = comparison["multiplicity"]
            if set(m["scope"]) != roster:
                _comparison_fail("multiplicity_scope_mismatch", family)
            policies.add(artifacts.fingerprint([m["method"], m["unknown_reason"]]))
        if len(policies) > 1:
            _comparison_fail("multiplicity_scope_mismatch", family)
    if type(contract["catalog"]) is not list:
        _comparison_fail("invalid_metadata", "catalog")
    catalog_ids = set()
    for entry in contract["catalog"]:
        _comparison_fields(entry, (
            "entry_id", "description", "deferral_reason", "next_condition",
        ), "catalog")
        _comparison_id(entry["entry_id"], "catalog.entry_id")
        if entry["entry_id"] in catalog_ids:
            _comparison_fail("invalid_metadata", "catalog.duplicate_entry")
        catalog_ids.add(entry["entry_id"])
        for key in ("description", "deferral_reason", "next_condition"):
            _comparison_text(entry[key], f"catalog.{key}")
    digest = comparison_contract_hash(contract)
    if digest != contract["registered_contract_sha256"]:
        _comparison_fail("registered_hash_mismatch", "registered_contract_sha256")
    return {"contract": copy.deepcopy(contract), "contract_sha256": digest,
            "assessments": assessments}


def validate_comparisons(comparison_dict: dict, *, previous: dict | None = None) -> dict:
    """Validate explicit comparison declarations, without IO or numeric estimates.

    Structural point eligibility and equal-information ranking are separate from
    independent inference, which this metadata API never certifies. ``previous``
    must be an evaluator-held prior envelope; a self-declared hash/opening label
    cannot prove actual timing, input permissions, source custody or authenticity.
    """
    checked = _comparison_checked(comparison_dict)
    if previous is not None:
        prior = _comparison_checked(previous)
        old = prior["contract"]
        if old["phase"] == "registered" and comparison_dict["phase"] == "opened":
            if (comparison_dict["batch_id"] != old["batch_id"]
                    or comparison_dict["contract_id"] != old["contract_id"]
                    or checked["contract_sha256"] != prior["contract_sha256"]):
                _comparison_fail("opening_registration_mismatch", "registered_contract_sha256")
        if old["phase"] == "opened":
            same_batch = old["batch_id"] == comparison_dict["batch_id"]
            if same_batch:
                if (comparison_dict["phase"] != "opened"
                        or comparison_dict["contract_id"] != old["contract_id"]
                        or checked["contract_sha256"] != prior["contract_sha256"]
                        or comparison_dict["opening_ref"] != old["opening_ref"]):
                    _comparison_fail("opened_batch_change", "batch_id")
                old_catalog = {e["entry_id"] for e in old["catalog"]}
                new_catalog = {e["entry_id"] for e in comparison_dict["catalog"]}
                # Future catalog descriptions/deferral reasons may evolve in a
                # new sidecar. Retain IDs rather than silently hide entries.
                if not old_catalog <= new_catalog:
                    _comparison_fail("opened_batch_change", "catalog")
            else:
                expected = {"contract_id": old["contract_id"], "batch_id": old["batch_id"],
                            "contract_sha256": prior["contract_sha256"]}
                if (comparison_dict["contract_id"] == old["contract_id"]
                        or comparison_dict["derived_exploratory_from"] != expected):
                    _comparison_fail("opened_batch_change", "derived_exploratory_from")
                if any(c["analysis_role"] != "exploratory"
                       for c in comparison_dict["comparisons"]):
                    _comparison_fail("derived_analysis_must_be_exploratory", "comparisons")
    return checked
