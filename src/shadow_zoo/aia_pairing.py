"""Canonical Zoo-original row replacement PairSpec and private identity checks.

The original specification is docs/aia_pairing.md. Generation and evaluation are
separate consumers of this immutable contract; this module never calls a method.
"""

from __future__ import annotations

import copy
import json
from dataclasses import dataclass
from typing import Any

import pandas as pd

from . import artifacts as store
from .contracts import AttributeTask, TableSchema
from .study_contract import GameSignature, _digest, _identity, _text
from .tabular import validate

VERSION = "aia-pair-v2"
KEY_VERSION = "aia-pair-key-v2"
WEIGHTING = (
    "rng_within_donor_then_donor_within_target_then_target_within_population_then_population"
)
_CONTEXT = (
    "plan_sha256",
    "world_id",
    "population_id",
    "generator_id",
    "schema",
    "attribute",
    "game_signature",
    "sampling",
    "generator_setting",
    "attack_setting",
    "source_contract_sha256",
    "environment_sha256",
    "target_source_id",
    "donor_source_id",
    "fit_seed",
    "sample_seed",
    "release_count",
)
_ARM = (
    "records",
    "source_ids",
    "background",
    "background_ids",
    "query",
    "query_ids",
    "fit_seed",
    "sample_seed",
    "release_count",
)


class PairValidationError(ValueError):
    """A source identity, game or paired-publication invariant is not satisfied."""

    def __init__(self, field: str, message: str, code: str = "pair_identity_mismatch"):
        self.code = code
        self.field = field
        super().__init__(f"{code}: {field}: {message}")


def _fail(field: str, message: str, code: str = "pair_identity_mismatch") -> None:
    raise PairValidationError(field, message, code)


def _fields(value: Any, names: tuple[str, ...], field: str) -> None:
    if not isinstance(value, dict) or set(value) != set(names):
        _fail(field, "unexpected or missing fields")


def validate_sampling(value: dict) -> dict:
    """The opened row profile declares its P/Q law and revision explicitly."""
    _fields(value, ("schema_version", "target_population", "donor_population"), "sampling")
    if value["schema_version"] != "aia-sampling-v1":
        _fail("sampling.schema_version", "unsupported sampling contract", "unsupported_game")
    for name, rule in (
        ("target_population", "seeded_member_positions"),
        ("donor_population", "aligned_control_position"),
    ):
        law = value[name]
        _fields(law, ("definition", "revision", "selection"), "sampling." + name)
        for field in ("definition", "revision"):
            _text(law[field], "pair", "sampling." + name + "." + field)
        if law["selection"] != rule:
            _fail(
                "sampling." + name, "this donor/target adapter is not connected", "unsupported_game"
            )
    return copy.deepcopy(value)


def validate_profile(schema: TableSchema, attribute: AttributeTask, game: GameSignature) -> None:
    attribute.query_schema(schema)
    if (
        game.split_unit != "record"
        or game.split_scope != "within_fold"
        or game.intervention != "replace_one"
        or game.membership_unit != "record"
        or game.query_unit != "record"
        or game.score_aggregation_unit != "record"
        or game.aggregation != "none"
        or game.weighting != WEIGHTING
        or game.donor_law != "aligned_control_position"
        or game.fpr_policy != "not_applicable"
    ):
        _fail("game_signature", "row replacement profile is not this game", "unsupported_game")
    metric = "MAE" if attribute.target in schema.numeric else "error"
    if list(game.query_columns) != list(attribute.known_columns) or game.metric != metric:
        _fail("game_signature", "query column order or loss differs", "unsupported_game")


def _ids(ids: Any, count: int, field: str) -> None:
    if not isinstance(ids, list) or len(ids) != count:
        _fail(field, "source/row support differs")
    for value in ids:
        _text(value, "pair", field)
    if len(set(ids)) != len(ids):
        _fail(field, "source identity reused")


def _rows(rows: Any, schema: TableSchema, field: str) -> None:
    if (
        not isinstance(rows, list)
        or not rows
        or any(not isinstance(row, dict) or set(row) != set(schema.columns) for row in rows)
    ):
        _fail(field, "nonempty visible rows must match the declared schema")
    validate(pd.DataFrame(rows, columns=schema.columns), schema)


def _same(a: Any, b: Any, field: str) -> None:
    if store.json_bytes(a) != store.json_bytes(b):
        _fail(field, "paired values or order differ")


def _validated_payload(value: dict) -> tuple[dict, dict, dict]:
    _fields(value, ("schema_version", "context", "included", "excluded", "key"), "pair")
    if value["schema_version"] != VERSION:
        _fail("schema_version", "unsupported pair version", "unsupported_game")
    context = value["context"]
    _fields(context, _CONTEXT, "context")
    for name in ("world_id", "generator_id"):
        _identity(context[name], "pair", name)
    for name in ("population_id", "target_source_id", "donor_source_id"):
        _text(context[name], "pair", name)
    for name in ("plan_sha256", "source_contract_sha256", "environment_sha256"):
        _digest(context[name], "pair", name)
    for name in ("fit_seed", "sample_seed", "release_count"):
        minimum = 1 if name == "release_count" else 0
        if type(context[name]) is not int or context[name] < minimum:
            _fail("context." + name, "expected an integer in the declared range")
    validate_sampling(context["sampling"])
    schema = TableSchema.from_dict(context["schema"])
    task = AttributeTask.from_dict(context["attribute"])
    game = GameSignature.from_dict(context["game_signature"])
    validate_profile(schema, task, game)
    for kind in ("generator", "attack"):
        setting = context[kind + "_setting"]
        fields = ("adapter", "params") if kind == "generator" else ("adapter", "params", "outputs")
        _fields(setting, fields, kind + "_setting")
        _text(setting["adapter"], "pair", kind + ".adapter")
        if not isinstance(setting["params"], dict):
            _fail(kind + ".params", "expected an explicit parameter object")
        if kind == "attack":
            names = setting["outputs"]
            if not isinstance(names, list) or not names:
                _fail("attack.outputs", "explicit method identities required")
            for name in names:
                _text(name, "pair", "attack.outputs")
            if len(set(names)) != len(names):
                _fail("attack.outputs", "duplicate output identity")
    included, excluded = value["included"], value["excluded"]
    query_schema = task.query_schema(schema)
    for label, arm in (("included", included), ("excluded", excluded)):
        _fields(arm, _ARM, label)
        _rows(arm["records"], schema, label + ".records")
        _rows(arm["background"], schema, label + ".background")
        _rows(arm["query"], query_schema, label + ".query")
        for rows, ids in (
            ("records", "source_ids"),
            ("background", "background_ids"),
            ("query", "query_ids"),
        ):
            _ids(arm[ids], len(arm[rows]), label + "." + ids)
        if set(arm["source_ids"]) & set(arm["background_ids"]):
            _fail(label, "background and training sources overlap")
        for column in schema.columns:
            if all(
                isinstance(row[column], str) and row[column] == sid
                for row, sid in zip(arm["records"], arm["source_ids"], strict=True)
            ):
                _fail(label, "private source identities are in a visible column")
        for name in ("fit_seed", "sample_seed", "release_count"):
            if type(arm[name]) is not int or arm[name] != context[name]:
                _fail(label + "." + name, "RNG/count coupling differs")
    if len(included["records"]) != len(excluded["records"]):
        _fail("cardinality", "row replacement requires equal training counts")
    for name in ("background", "background_ids", "query", "query_ids"):
        _same(included[name], excluded[name], name)
    target, donor = context["target_source_id"], context["donor_source_id"]
    if (
        target == donor
        or target not in included["source_ids"]
        or target in excluded["source_ids"]
        or donor not in excluded["source_ids"]
        or donor in included["source_ids"]
        or donor in included["background_ids"]
    ):
        _fail("target/donor", "replacement must use distinct, disjoint sources")
    i, j = included["source_ids"].index(target), excluded["source_ids"].index(donor)
    if i != j:
        _fail("target/donor", "replacement position changed")
    for name in ("records", "source_ids"):
        _same(
            included[name][:i] + included[name][i + 1 :],
            excluded[name][:j] + excluded[name][j + 1 :],
            "other_training." + name,
        )
    expected_query = [{column: included["records"][i][column] for column in task.known_columns}]
    _same(included["query"], expected_query, "target_query")
    _same(included["query_ids"], [target], "target_query_ids")
    if json.loads(store.json_bytes(value)) != value:
        _fail("pair", "native finite JSON values required")
    return context, included, excluded


def _key(context: dict, included: dict, excluded: dict) -> dict:
    i = included["source_ids"].index(context["target_source_id"])
    return {
        "schema_version": KEY_VERSION,
        **{
            field: context[field]
            for field in (
                "plan_sha256",
                "world_id",
                "population_id",
                "generator_id",
                "target_source_id",
                "donor_source_id",
                "fit_seed",
                "sample_seed",
                "release_count",
                "source_contract_sha256",
                "environment_sha256",
            )
        },
        "game_signature_sha256": store.fingerprint(context["game_signature"]),
        "sampling_sha256": store.fingerprint(context["sampling"]),
        "schema_sha256": store.fingerprint(context["schema"]),
        "attribute_sha256": store.fingerprint(context["attribute"]),
        "generator_setting_sha256": store.fingerprint(context["generator_setting"]),
        "attack_setting_sha256": store.fingerprint(context["attack_setting"]),
        "included_training_sha256": store.fingerprint(
            {
                "records": included["records"],
                "ids": included["source_ids"],
            }
        ),
        "excluded_training_sha256": store.fingerprint(
            {
                "records": excluded["records"],
                "ids": excluded["source_ids"],
            }
        ),
        "other_training_sha256": store.fingerprint(
            {
                "records": included["records"][:i] + included["records"][i + 1 :],
                "ids": included["source_ids"][:i] + included["source_ids"][i + 1 :],
            }
        ),
        "background_sha256": store.fingerprint(
            {
                "records": included["background"],
                "ids": included["background_ids"],
            }
        ),
        "known_columns_sha256": store.fingerprint(context["attribute"]["known_columns"]),
        "query_sha256": store.fingerprint(
            {
                "records": included["query"],
                "ids": included["query_ids"],
            }
        ),
        "target_row_sha256": store.fingerprint(included["records"][i]),
        "donor_row_sha256": store.fingerprint(excluded["records"][i]),
        "weighting": WEIGHTING,
        "loss_direction": "excluded_minus_included",
        "hit_direction": "included_minus_excluded",
    }


def make_pair(context: dict, included: dict, excluded: dict) -> dict:
    """Validate a new private pair and bind every identity field to its exact key."""
    value = copy.deepcopy(
        {
            "schema_version": VERSION,
            "context": context,
            "included": included,
            "excluded": excluded,
            "key": {},
        }
    )
    actual = _validated_payload(value)
    value["key"] = _key(*actual)
    return value


def validate_pair(value: dict, *, plan_sha256: str | None = None) -> dict:
    """Reject input/seed/key drift before any downstream prediction or score."""
    actual = _validated_payload(value)
    if plan_sha256 is not None and actual[0]["plan_sha256"] != plan_sha256:
        _fail("plan_sha256", "pair belongs to another plan")
    _same(value["key"], _key(*actual), "pair_key")
    return copy.deepcopy(value)


@dataclass(frozen=True, init=False)
class PairSpec:
    """Immutable native JSON pair; reading it returns independent copies."""

    _encoded: bytes

    def __init__(self, value: dict):
        object.__setattr__(self, "_encoded", store.json_bytes(validate_pair(value)))

    def as_dict(self) -> dict:
        return json.loads(self._encoded)

    @property
    def key_sha256(self) -> str:
        return store.fingerprint(self.as_dict()["key"])
