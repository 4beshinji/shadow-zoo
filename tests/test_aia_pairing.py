"""Source-value/ID, B/K/query/RNG and immutable key oracles for PairSpec v2."""

import copy
from dataclasses import FrozenInstanceError

import pytest

from shadow_zoo import aia_pairing as p
from shadow_zoo import artifacts as a


def test_row_pair_retains_n_and_exact_other_n_minus_one(aia_pair_payload):
    context, plus, minus = aia_pair_payload
    pair = p.make_pair(context, plus, minus)
    assert len(pair["included"]["records"]) == len(pair["excluded"]["records"]) == 3
    assert plus["records"][1:] == minus["records"][1:]
    assert pair["key"]["other_training_sha256"] == a.fingerprint(
        {
            "records": plus["records"][1:],
            "ids": ["s1", "s2"],
        }
    )
    assert pair["key"]["background_sha256"] == a.fingerprint(
        {
            "records": plus["background"],
            "ids": plus["background_ids"],
        }
    )
    assert p.validate_pair(pair, plan_sha256="a" * 64) == pair
    spec = p.PairSpec(pair)
    pair["included"]["records"][0]["y"] = 999
    assert spec.as_dict()["included"]["records"][0]["y"] == 1.0
    with pytest.raises(FrozenInstanceError):
        spec._encoded = b"{}"


@pytest.mark.parametrize(
    "kind",
    [
        "other_value",
        "other_id",
        "count",
        "background",
        "background_id",
        "query",
        "query_id",
        "fit_seed",
        "sample_seed",
        "release_count",
        "same_donor",
        "position",
        "private_id",
    ],
)
def test_invalid_pair_rejected_before_prediction(aia_pair_payload, kind):
    context, plus, minus = aia_pair_payload
    if kind == "other_value":
        minus["records"][1]["y"] += 1
    elif kind == "other_id":
        minus["source_ids"][1] = "different"
    elif kind == "count":
        minus["records"].pop()
        minus["source_ids"].pop()
    elif kind == "background":
        minus["background"][0]["y"] += 1
    elif kind == "background_id":
        minus["background_ids"][0] = "different"
    elif kind == "query":
        minus["query"][0]["x"] += 1
    elif kind == "query_id":
        minus["query_ids"][0] = "different"
    elif kind in {"fit_seed", "sample_seed", "release_count"}:
        minus[kind] += 1
    elif kind == "same_donor":
        context["donor_source_id"] = "t"
    elif kind == "position":
        minus["source_ids"].reverse()
        minus["records"].reverse()
    else:
        for arm in (plus, minus):
            for row, sid in zip(arm["records"], arm["source_ids"], strict=True):
                row["x"] = sid
        context["schema"]["numeric"] = ["y"]
        context["schema"]["categorical"] = ["x"]
        plus["query"] = minus["query"] = [{"x": "t"}]
    with pytest.raises(ValueError):
        p.make_pair(context, plus, minus)


@pytest.mark.parametrize("field", ["plan_sha256", "source_contract_sha256", "environment_sha256"])
def test_context_or_key_rebinding_is_rejected(aia_pair_payload, field):
    pair = p.make_pair(*aia_pair_payload)
    pair["context"][field] = "d" * 64
    with pytest.raises(ValueError, match="pair_key"):
        p.validate_pair(pair)


def test_game_known_column_order_and_target_identity(aia_pair_payload):
    context, plus, minus = aia_pair_payload
    context["game_signature"]["query_columns"] = ["y"]
    with pytest.raises(ValueError):
        p.make_pair(context, plus, minus)
    context["game_signature"]["query_columns"] = ["x"]
    pair = p.make_pair(context, plus, minus)
    pair["key"]["target_row_sha256"] = "0" * 64
    with pytest.raises(ValueError, match="pair_key"):
        p.validate_pair(pair)


def test_metadata_and_inputs_are_copied(aia_pair_payload):
    original = copy.deepcopy(aia_pair_payload)
    pair = p.make_pair(*aia_pair_payload)
    pair["context"]["sampling"]["target_population"]["definition"] = "changed"
    assert aia_pair_payload == original
