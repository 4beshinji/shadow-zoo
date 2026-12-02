"""T06-W01: replay old profiles without creating a new RNG scheme.

Numerical controls are Zoo-original diagnostics, not paper/clinical certifications.
Recording clinical/attack boundaries do not certify backend numerical outputs.
"""

import copy
import hashlib
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from shadow_zoo import artifacts as store
from shadow_zoo import bayesian_search as bo
from shadow_zoo import generalization as g
from shadow_zoo import runner, tabular
from shadow_zoo.contracts import TableSchema
from shadow_zoo.learning import default_learning_registry
from shadow_zoo.method_audit import MethodAudits, contract_hash
from shadow_zoo.methods import api
from shadow_zoo.methods import configured as bank
from shadow_zoo.methods.composition import generator_dispatch
from shadow_zoo.registry import default_registry

from .test_configured_seed_contract import ROLES, clinical_inputs

SCHEMA = TableSchema(("x", "y", "cat"), ("x", "y"), ("cat",))
MEMBER = {
    "x": [0.0, 1.0, 2.0, 3.0, 4.0, 5.0],
    "y": [8.0, 3.0, 7.0, 1.0, 9.0, 2.0],
    "cat": ["a", "b", "c", "a", "b", "c"],
}
BACKGROUND = {
    "x": [10.0, 11.0, 12.0, 13.0, 14.0, 15.0, 16.0],
    "y": [2.0, 5.0, 1.0, 6.0, 3.0, 7.0, 4.0],
    "cat": ["c", "a", "b", "c", "a", "b", "c"],
}
SETTINGS = [
    {"id": "identity", "method": "tabular.generator.identity", "parameters": {}},
    {
        "id": "round",
        "method": "tabular.generator.numeric_rounding",
        "parameters": {"rounding": {"x": 2.0}, "multipliers": {"y": 0.5}},
    },
    {
        "id": "permute",
        "method": "tabular.generator.category_permutation",
        "parameters": {"columns": ["cat"]},
    },
    {
        "id": "marginals",
        "method": "tabular.generator.independent_marginals",
        "parameters": {"columns": ["x", "y", "cat"]},
    },
    {"id": "bootstrap", "method": "tabular.generator.row_bootstrap", "parameters": {}},
    {
        "id": "copula",
        "method": "tabular.generator.numeric_gaussian_copula",
        "parameters": {"columns": ["x", "y"], "covariance_jitter": 1e-6},
    },
    {"id": "null", "method": "tabular.generator.background_null", "parameters": {}},
]
EXTRA = {
    "id": "unrelated-rounding",
    "method": "tabular.generator.numeric_rounding",
    "parameters": {"rounding": {"x": 3.0}, "multipliers": {}},
}
# Frozen source identities, bound to pre-execution review; no dynamic reapproval.
HISTORICAL_SOURCE_HASHES = {
    "methods/configured.py": "f4b58b6ccb3fda70ab5220d70a460a05c5b6e8999682ba306984472154becae8",
    "methods/configured_clinical.py": (
        "2d88b4224740e50f844d0993ac7fb9134459163237734921dfd211989ec3a1ea"
    ),
    "method_audit.py": "059397e7314197158eb9855f8fd7d01e59acd68142aa3981554b7fbd0e2f2535",
    "input_contracts.py": "251a3887d58fa7ba16c9d5922836b631bfdbb29933c551878d90a78baf111f8f",
    "contextual.py": "7de740dd2b5262ad71bd18217fc931df071882cdd2da3873adace6f7f1fe74e4",
    "contracts.py": "6bf3ec78ff275c22bc14abe9ddb5d3f00796e7cc9742165108b7c12f118fe2da",
    "preprocessing.py": "926a21a2958632db129c062b64ffeb67b86d89c035e823a4c9ee95b23aa95af7",
    "tabular.py": "6e3afcb2caca867d6efa90a979d426d031b5785b3e22b06b555b96283beab33a",
}


# New source-bound fixture review: docs/fixture_review_20261020.md.
SOURCE_HASHES = {
    "methods/configured.py": "2baa29e1301c106447d3b7b1caae0dc9d3c05ad5aac488313e3b97d47e30a5bd",
    "methods/configured_clinical.py": (
        "2d88b4224740e50f844d0993ac7fb9134459163237734921dfd211989ec3a1ea"
    ),
    "method_audit.py": "059397e7314197158eb9855f8fd7d01e59acd68142aa3981554b7fbd0e2f2535",
    "input_contracts.py": "7029f15f2a00c097ed7e9cc7ba167748520c1488fab5fee008ad8bd5694afcbd",
    "contextual.py": "7de740dd2b5262ad71bd18217fc931df071882cdd2da3873adace6f7f1fe74e4",
    "contracts.py": "7534215476d667fb2bc023683d26f7b13111bf8d1a3997e4d770797350d2e805",
    "preprocessing.py": "926a21a2958632db129c062b64ffeb67b86d89c035e823a4c9ee95b23aa95af7",
    "tabular.py": "6e3afcb2caca867d6efa90a979d426d031b5785b3e22b06b555b96283beab33a",
}


SEED_REVIEW_SPEC = b"""Zoo-original T06 finite seed fixture, revision 20261020-v2.
The exact SETTINGS/EXTRA, MEMBER/BACKGROUND/SCHEMA and seeds in this module are
reviewed before execution. Each configured generator receives its context seed
without label/order-dependent RNG changes; legacy shared-bank consumption stays
separate. V2 schema/task/backend/source admission must precede native computation.
This is a finite seed/values diagnostic, not a paper reproduction or clinical claim.
"""


def parameters(settings):
    """Current v2 fixture admission after the 2026-10-20 source comparison."""
    from .test_configured_methods import fixture_audit

    package = Path(bank.__file__).resolve().parents[1]
    for name, digest in SOURCE_HASHES.items():
        assert hashlib.sha256((package / name).read_bytes()).hexdigest() == digest
    from .fixture_v2_review import source_inventory

    source_inventory(package)
    document = fixture_audit(settings, SCHEMA, "generator")
    review = next(iter(document["reviews"].values()))
    review["review_id"] = "T06-test-only"
    review["reviewed_on"] = "2026-10-20"
    review["reviewer"] = "2026-10-20 fixed-source seed fixture review"
    review["primary_references"] = [
        {
            "reference_id": "seed-spec",
            "kind": "original_spec",
            "locator": "tests/test_seed_profile_compatibility.py:SEED_REVIEW_SPEC",
            "sha256": hashlib.sha256(SEED_REVIEW_SPEC).hexdigest(),
            "acquisition_status": "acquired",
            "artifact_integrity": {
                "status": "verified",
                "evidence_ref": "literal:SEED_REVIEW_SPEC",
                "reason": "Literal Zoo-original finite seed specification.",
            },
            "spec_id": "T06-seed-fixture",
            "revision": "20261020-v2",
            "sections": ["finite_seed_contract"],
            "symbols": ["SETTINGS", "MEMBER", "BACKGROUND"],
        }
    ]
    locations = [
        {"path": "methods/configured.py", "symbol": name}
        for name in ("_generate", "_generate_context", "generate_context")
    ]
    review["implementation_symbols"] = locations
    for item in review["semantics"].values():
        item["reference_locators"] = [
            {"reference_id": "seed-spec", "location": "finite_seed_contract"}
        ]
        item["implementation_locators"] = locations
    review["semantics"]["differences"]["finding"] = (
        "V2 structural admission, deep copies and scoped backend declarations replace v1; "
        "_generate calculation AST is unchanged. Fixed source/seed/value assertions remain."
    )
    document["reviews"] = {"T06-test-only": review}
    for item in document["methods"].values():
        item["reviews"] = ["T06-test-only"]
    return {"methods": copy.deepcopy(settings), "static_audit": document}


@pytest.mark.parametrize("seed", [0, 81, 82])
def test_all_tabular_controls_preserve_values_under_label_order_and_addition(seed):
    member, background = pd.DataFrame(MEMBER), pd.DataFrame(BACKGROUND)
    base, metadata = bank.generate_bank(member, background, SCHEMA, seed, parameters(SETTINGS))
    renamed = [{**r, "id": "renamed-" + r["id"]} for r in SETTINGS]
    variants = [
        renamed,
        list(reversed(SETTINGS)),
        [*SETTINGS, {**SETTINGS[4], "id": "unrelated-copy"}],
        [*SETTINGS, EXTRA],
    ]
    for requests in variants:
        outputs, details = bank.generate_bank(
            member, background, SCHEMA, seed, parameters(requests)
        )
        assert list(outputs) == [r["id"] for r in requests]
        for request in requests:
            original = request["id"].removeprefix("renamed-")
            original = "bootstrap" if original == "unrelated-copy" else original
            if request["id"] == "unrelated-rounding":
                expected = member.copy(deep=True)
                expected["x"] = [0.0, 0.0, 3.0, 3.0, 3.0, 6.0]
            else:
                expected = base[original]
            pd.testing.assert_frame_equal(outputs[request["id"]], expected)
            assert details["methods"][request["id"]]["run_seed"] == seed
    assert list(base) == [r["id"] for r in SETTINGS]
    assert metadata["methods"]["identity"]["effective_seed"] is None
    assert metadata["methods"]["bootstrap"]["effective_seed"] == seed
    assert member.to_dict("list") == MEMBER
    assert background.to_dict("list") == BACKGROUND


def test_configured_seed_literal_and_shared_bank_consumption_history_are_distinct():
    member, background = pd.DataFrame(MEMBER), pd.DataFrame(BACKGROUND)
    params = {
        "families": list(tabular.GENERATORS),
        "rounding": {"x": 2.0},
        "multipliers": {"y": 0.5},
    }
    outputs, detail = tabular.generate_bank(member, background, SCHEMA, 81, params)
    pd.testing.assert_frame_equal(
        outputs["row_bootstrap"], member.iloc[[0, 2, 0, 5, 4, 1]].reset_index(drop=True)
    )
    assert outputs["category_permutation"]["cat"].tolist() == ["b", "a", "c", "c", "a", "b"]
    assert outputs["independent_marginals"].to_dict("list") == {
        "x": [2.0, 3.0, 1.0, 2.0, 2.0, 3.0],
        "y": [3.0, 7.0, 9.0, 8.0, 1.0, 3.0],
        "cat": ["c", "a", "a", "c", "b", "b"],
    }
    reverse, _ = tabular.generate_bank(
        member, background, SCHEMA, 81, {**params, "families": list(reversed(tabular.GENERATORS))}
    )
    assert list(reverse) == list(reversed(tabular.GENERATORS))
    for name in outputs:
        pd.testing.assert_frame_equal(outputs[name], reverse[name])
    configured, _ = bank.generate_bank(member, background, SCHEMA, 81, parameters([SETTINGS[4]]))
    pd.testing.assert_frame_equal(
        configured["bootstrap"], member.iloc[[0, 2, 0, 1, 3, 5]].reset_index(drop=True)
    )
    assert not configured["bootstrap"].equals(outputs["row_bootstrap"])
    assert detail["rng_convention"] == "shared_bank_order_Adult_pilot_v1"


def test_audit_identity_changes_are_separate_from_configured_display_labels():
    original = bank.setting_contract(SETTINGS[4], SCHEMA, "generator")
    renamed = bank.setting_contract({**SETTINGS[4], "id": "new-label"}, SCHEMA, "generator")
    assert original == renamed
    assert bank.review_key(original) == bank.review_key(renamed)
    # Current v2 clinical contracts exclude display labels and bind schema/profile.
    columns = api.ClinicalColumns(ROLES)
    request = {"id": "old", "mechanism": "recipe", "parameters": {"mechanism": "identity"}}
    context, _, _ = clinical_inputs(81)
    kwargs = {
        "schema": context.schema,
        "config": context.config,
        "owner_schema": context.owner_schema,
    }
    old = api.request_contract(request, "generator", columns, **kwargs)
    new = api.request_contract({**request, "id": "new"}, "generator", columns, **kwargs)
    assert contract_hash(old) == contract_hash(new)
    doc = parameters([SETTINGS[4]])["static_audit"]
    doc["methods"] = {"old": {"contract_sha256": contract_hash(old), "reviews": ["T06-test-only"]}}
    with pytest.raises(ValueError, match="no static audit: new"):
        MethodAudits(doc, Path(bank.__file__).resolve().parents[1]).require({"new": new})
    changed = {**SETTINGS[1], "parameters": {"rounding": {"x": 3.0}, "multipliers": {"y": 0.5}}}
    params = parameters([SETTINGS[1]])
    params["methods"] = [changed]
    with pytest.raises(ValueError, match="no static audit"):
        bank.generate_bank(pd.DataFrame(MEMBER), pd.DataFrame(BACKGROUND), SCHEMA, 81, params)


@pytest.mark.parametrize("root", [81, 82])
@pytest.mark.parametrize("explicit", [None, 17])
def test_direct_recipe_requires_current_audit_before_dispatch(
    monkeypatch, root, explicit
):
    context, native, reference = clinical_inputs(root)
    recipe = {"mechanism": "identity"}
    if explicit is not None:
        recipe["seed"] = explicit
    calls = []

    def record(member, background, config, actual):
        pd.testing.assert_frame_equal(member, native)
        pd.testing.assert_frame_equal(background, reference)
        assert config == context.config
        calls.append(copy.deepcopy(actual))
        return member.copy(deep=True), {"recording_only": True}

    monkeypatch.setattr(generator_dispatch, "generate_recipe", record)
    for label in ["old", "renamed"]:
        with pytest.raises(ValueError, match="Explicit v2 static audit required"):
            api.generate_profile(
                [{"id": label, "mechanism": "recipe", "parameters": recipe}],
                context,
                api.ClinicalColumns(ROLES),
            )
    assert calls == []


@pytest.mark.parametrize("processing", [81, 82])
def test_runner_old_episode_seed_replay_does_not_create_independent_populations(
    config, tmp_path, processing
):
    config["processing_seed"] = processing
    result = runner.run(config, tmp_path)
    plan = store.read_json(tmp_path / "plan.lock.json")
    assert [e["seed"] for e in plan["episodes"]] == list(range(processing, processing + 3))
    report = result["result"]
    assert report["independent_population_draws"] is False
    assert report["episode_count"] == 6  # 3 episodes x 2 release families; not 6 populations.
    assert all(s["interval"] is None for s in report["summaries"])


def test_generalization_world_fit_sample_and_attack_seed_roles(tmp_path, monkeypatch):
    config = store.read_json(Path(__file__).parents[1] / "examples/generalization_mia.json")
    config["worlds"] = [copy.deepcopy(config["worlds"][i]) for i in [0, 3, 6, 9]]
    config["member_count"] = config["background_count"] = 4
    config["release_count"] = 6
    for world, seed in zip(config["worlds"], [81, 82, 83, 84], strict=True):
        world["seed"] = seed
    learning = default_learning_registry()
    adapter = learning.generators["empirical_controls"]
    observed = {"fit": [], "sample": [], "attack": []}

    def fit(member, schema, seed, params):
        observed["fit"].append((seed, copy.deepcopy(params), len(member)))
        return adapter.fit(member, schema, seed, params)

    def sample(model, count, seed):
        observed["sample"].append((model["seed"], count, seed))
        return adapter.sample(model, count, seed)

    def attack(examples, seed, params):
        observed["attack"].append((seed, copy.deepcopy(params), len(examples)))
        return {"recording_only": True}

    learning.generators["empirical_controls"] = replace(adapter, fit=fit, sample=sample)
    for name, existing in list(learning.attacks.items()):
        learning.attacks[name] = replace(existing, fit=attack)
    plan = g.prepare(tmp_path, config, default_registry(), learning)
    seal = g.generate(tmp_path, plan, learning, sample=True)
    assert observed["fit"] == [
        (s, {"mechanism": "bootstrap", "rounding": {}}, 4) for s in [81, 82, 83, 84]
    ]
    assert observed["sample"] == [(81, 6, 83), (82, 6, 84), (83, 6, 85), (84, 6, 86)]
    assert len(seal["records"]) == 4
    # World81 query uses82, colliding with world82 partition/fit in the old profile.
    calls = []
    original_rng = np.random.default_rng

    def record_rng(seed):
        calls.append(seed)
        return original_rng(seed)

    monkeypatch.setattr(g.np.random, "default_rng", record_rng)
    other = tmp_path / "replay"
    replay = g.prepare(other, config, default_registry(), learning)
    # Synthetic dataset seeds precede each literal partition/query seed pair.
    assert [s for s in calls if s < 1000] == [81, 82, 82, 83, 83, 84, 84, 85]
    for first, second in zip(plan["worlds"], replay["worlds"], strict=True):
        pd.testing.assert_frame_equal(
            runner._table(
                tmp_path, first["leaves"]["query"], TableSchema.from_dict(plan["schema"])
            ),
            runner._table(other, second["leaves"]["query"], TableSchema.from_dict(plan["schema"])),
        )
    feature_records = []
    for w in plan["worlds"]:
        ref = runner._save(
            tmp_path,
            f"fixtures/{w['index']}.json",
            {"features": [[0.0], [1.0]] * 4, "descriptor": [0.0, 1.0]},
        )
        feature_records.append({"index": w["index"], "features": ref})
    g.fit_attacks(tmp_path, plan, {"records": feature_records}, learning)
    assert observed["attack"] == [(261013, {"regularization": 1.0}, 1)] * 3


def test_population_summary_averages_repeated_seed_releases_before_counting():
    config = {
        "seed": 81,
        "statistics": {
            "bootstrap_draws": 10,
            "confidence": 0.95,
            "minimum_clusters": 2,
            "maximum_interval_width": 0.5,
        },
    }
    rows = [
        {
            "transfer_axis": "new_draw",
            "family": "bootstrap",
            "population": "one",
            "seed": seed,
            "arm": arm,
            "auc": 0.5,
            "tpr": 0.25,
            "fpr": 0.1,
        }
        for seed in [81, 82, 83]
        for arm in g.ARMS
    ]
    result = g.paired_summary(rows, config)
    assert {r["independent_clusters"] for r in result} == {1}
    assert {r["release_count"] for r in result} == {3}
    assert all(r["contrasts"]["auc"]["interval"] is None for r in result)


def test_bo_uses_fixed_gp_without_optimizer_or_random_state_knobs(monkeypatch):
    calls = []
    original = bo.GaussianProcessRegressor

    def record(**kwargs):
        calls.append(kwargs)
        return original(**kwargs)

    monkeypatch.setattr(bo, "GaussianProcessRegressor", record)
    optimizer = {
        "initial_indices": [0, 1],
        "length_scale": [1.0],
        "signal_variance": 1.0,
        "noise_floor": 1e-6,
        "improvement_margin": 0.0,
    }
    coordinates = np.array([[0.0], [1.0], [0.25], [0.75]])
    observations = [{"candidate": 0, "mean": 0.5}, {"candidate": 1, "mean": 0.5}]
    first = bo.propose(coordinates, observations, optimizer, "maximize")
    second = bo.propose(coordinates, observations, optimizer, "maximize")
    assert first == second
    assert first["candidate"] == 2
    assert all(c["optimizer"] is None and "random_state" not in c for c in calls)
