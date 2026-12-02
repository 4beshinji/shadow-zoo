"""Finite hierarchy oracles and synthetic canaries for the Zoo-original v2 adapter.

Canary review bindings are test fixtures, never scientific method approvals.
"""

import copy
import hashlib
from dataclasses import FrozenInstanceError
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from shadow_zoo import artifacts as store
from shadow_zoo import group_protocol as gp
from shadow_zoo import groups, runner
from shadow_zoo.contracts import Adapter, HierarchicalDatasetBundle, Registry, TableSchema
from shadow_zoo.method_audit import contract_hash


def declaration(task="mia", score="record", aggregation="mean", scope="all_roles"):
    game = {
        "schema_version": "zoo-game-signature-v2",
        "game_id": "hierarchical-canary-" + task,
        "split_unit": "household",
        "split_scope": scope,
        "membership_unit": "person",
        "membership_inclusion": "all_records",
        "score_aggregation_unit": score,
        "independent_cluster_unit": "facility",
        "privacy_unit": "person",
        "intervention": "observational_membership",
        "intervention_unit": "person",
        "cardinality_policy": "fixed_membership_units",
        "count_visibility": "public",
        "donor_law": "not_applicable",
        "query_unit": "record",
        "query_columns": ["x", "y"] if task == "mia" else ["x"],
        "aggregation": aggregation if task == "mia" else "mean_record_loss",
        "weighting": "equal_group_within_fold",
        "metric": "AUROC" if task == "mia" else "MAE",
        "fpr_unit": score if task == "mia" else "not_applicable",
        "target_fpr": 0.1 if task == "mia" else None,
        "fpr_policy": "higher-quantile-strict-gt-v1" if task == "mia" else "not_applicable",
        "identity_scope": "synthetic-only",
        "entity_namespace": "fixture-v2",
        "unknown_reasons": {},
    }
    levels = ["record", "person", "household", "facility"]
    return {
        "schema_version": gp.VERSION,
        "game_signature": game,
        "entity_levels": levels,
        "parent_edges": [
            {"child_level": a, "parent_level": b, "edge_type": "tree_parent"}
            for a, b in zip(levels, levels[1:])
        ],
        "level_namespaces": {level: "fixture-" + level for level in levels},
        "identity_scope": {
            "scope_id": "synthetic-only",
            "entity_namespace": "fixture-v2",
            "issuer": "artificial fixture",
            "canonicalization": "exact",
            "evidence_state": "declared",
            "reason": "",
            "evidence_refs": [],
        },
        "time_scope": {
            "scope_id": "fixture-time",
            "description": "one artificial snapshot",
            "evidence_state": "declared",
            "reason": "",
            "evidence_refs": [],
        },
        "budget_unit": "person",
        "budget_policy": "exact",
    }


def bundle_for_blocks(sizes, visits=1):
    rows, maps = [], {level: [] for level in ("record", "person", "household", "facility")}
    for h, size in enumerate(sizes):
        for p in range(size):
            for v in range(visits):
                rid = f"r-{h}-{p}-{v}"
                rows.append({"x": float(h + p), "y": float(v + 1)})
                for level, value in (
                    ("record", rid),
                    ("person", f"p-{h}-{p}"),
                    ("household", f"h-{h}"),
                    ("facility", "f-shared"),
                ):
                    maps[level].append(value)
    return HierarchicalDatasetBundle(
        TableSchema(("x", "y"), ("x", "y"), ()),
        {"train": pd.DataFrame(rows)},
        {"train": maps["record"]},
        {"fixture": True},
        {"train": maps},
    )


def slot(role, count, arm="member", fold=0, partition="train"):
    return {"role": role, "fold": fold, "arm": arm, "partition": partition, "requested": count}


def test_protocol_round_trip_immutable_and_distinct_units():
    value = declaration()
    protocol = gp.GroupProtocolV2(value)
    assert protocol.as_dict() == value
    value["entity_levels"].append("changed")
    assert protocol.levels == ("record", "person", "household", "facility")
    with pytest.raises(FrozenInstanceError):
        protocol._encoded = b"{}"
    copied = protocol.as_dict()
    copied["time_scope"]["scope_id"] = "changed"
    assert protocol.as_dict()["time_scope"]["scope_id"] == "fixture-time"
    assert (
        protocol.game.split_unit,
        protocol.game.membership_unit,
        protocol.game.score_aggregation_unit,
    ) == ("household", "person", "record")


@pytest.mark.parametrize(
    "kind",
    [
        "cycle",
        "self",
        "duplicate",
        "undefined",
        "disconnected",
        "edge_type",
        "namespace",
        "identity",
        "canonicalization",
        "verified",
        "unknown",
        "blank_level",
        "budget",
        "extra",
    ],
)
def test_invalid_declarations(kind):
    v = declaration()
    if kind == "cycle":
        v["parent_edges"].append(
            {"child_level": "facility", "parent_level": "person", "edge_type": "tree_parent"}
        )
    elif kind == "self":
        v["parent_edges"][0]["parent_level"] = "record"
    elif kind == "duplicate":
        v["parent_edges"].append(copy.deepcopy(v["parent_edges"][0]))
    elif kind == "undefined":
        v["parent_edges"][0]["parent_level"] = "unknown"
    elif kind == "disconnected":
        v["parent_edges"].pop()
    elif kind == "edge_type":
        v["parent_edges"][0]["edge_type"] = "temporal_parent"
    elif kind == "namespace":
        v["level_namespaces"].pop("person")
    elif kind == "identity":
        v["identity_scope"]["scope_id"] = "other"
    elif kind == "canonicalization":
        v["identity_scope"]["canonicalization"] = "lowercase"
    elif kind == "verified":
        v["identity_scope"]["evidence_state"] = "verified"
    elif kind == "unknown":
        v["time_scope"]["evidence_state"] = "unknown"
    elif kind == "blank_level":
        v["entity_levels"][1] = " "
    elif kind == "budget":
        v["budget_policy"] = "greedy"
    else:
        v["extra"] = 1
    with pytest.raises(ValueError):
        gp.GroupProtocolV2(v)


@pytest.mark.parametrize(
    "kind",
    [
        "parent_conflict",
        "source_reuse",
        "record_map",
        "length",
        "missing_level",
        "partition",
        "blank",
        "id_column",
        "aligned_alias",
        "private_column",
        "empty",
    ],
)
def test_invalid_bundle(kind):
    bundle = bundle_for_blocks([2, 1], visits=2)
    maps = bundle.level_ids["train"]
    if kind == "parent_conflict":
        maps["household"][1] = "different-parent"
    elif kind == "source_reuse":
        maps["record"][1] = maps["record"][0]
    elif kind == "record_map":
        maps["record"] = list(reversed(maps["record"]))
    elif kind == "length":
        maps["person"].pop()
    elif kind == "missing_level":
        maps.pop("person")
    elif kind == "partition":
        bundle.level_ids["test"] = maps
    elif kind == "blank":
        maps["person"][0] = "  "
    elif kind in {"id_column", "aligned_alias", "private_column"}:
        column = {
            "id_column": "person_id",
            "aligned_alias": "alias",
            "private_column": "source_key",
        }[kind]
        bundle.schema = TableSchema((column, "y"), ("y",), (column,))
        bundle.partitions["train"] = pd.DataFrame({column: maps["person"], "y": 1})
        if kind == "private_column":
            bundle.identity_columns = (column,)
    else:
        bundle.partitions["train"] = bundle.partitions["train"].iloc[:0]
    with pytest.raises(gp.GroupProtocolError):
        gp.validate_bundle(bundle, gp.GroupProtocolV2(declaration()))


def test_parent_identity_is_checked_across_partitions():
    bundle = bundle_for_blocks([2], visits=2)
    bundle.partitions["test"] = bundle.partitions["train"].iloc[:1].copy()
    bundle.source_ids["test"] = ["new-r"]
    bundle.level_ids["test"] = {level: [ids[0]] for level, ids in bundle.level_ids["train"].items()}
    bundle.level_ids["test"]["record"] = ["new-r"]
    bundle.level_ids["test"]["household"] = ["other-household"]
    with pytest.raises(ValueError, match="conflicting parents"):
        gp.validate_bundle(bundle, gp.GroupProtocolV2(declaration()))


@pytest.mark.parametrize("seed", range(8))
def test_exact_infeasibility_is_not_a_greedy_or_seed_failure(seed):
    bundle = bundle_for_blocks([2, 1], visits=2)
    protocol = gp.GroupProtocolV2(declaration())
    with pytest.raises(gp.GroupProtocolError) as error:
        gp.allocate(
            bundle, protocol, [slot("fit", 1), slot("evaluation", 1)], seed=seed, max_states=1000
        )
    assert error.value.code == "budget_unsatisfied"
    feasible = gp.allocate(
        bundle, protocol, [slot("fit", 2), slot("evaluation", 1)], seed=seed, max_states=1000
    )
    assert [s["achieved"] for s in feasible["slots"]] == [2, 1]
    assert feasible["slots"][0]["unit_support"] == {
        "record": 4,
        "person": 2,
        "household": 1,
        "facility": 1,
    }


@pytest.mark.parametrize("seed", range(8))
def test_at_least_proves_minimum_overfill_and_retains_actual_support(seed):
    v = declaration()
    v["budget_policy"] = "at_least"
    assignment = gp.allocate(
        bundle_for_blocks([2, 1], visits=2),
        gp.GroupProtocolV2(v),
        [slot("fit", 1), slot("evaluation", 1)],
        seed=seed,
        max_states=1000,
    )
    assert sorted(s["achieved"] for s in assignment["slots"]) == [1, 2]
    assert assignment["search"]["optimal_overfill"] == 1
    assert assignment["search"]["optimality_established"] is True
    assert sum(s["unit_support"]["record"] for s in assignment["slots"]) == 6


def test_exhausted_search_does_not_claim_infeasibility():
    with pytest.raises(gp.AllocationResourceError, match="infeasibility not established"):
        gp.allocate(
            bundle_for_blocks([2, 1]),
            gp.GroupProtocolV2(declaration()),
            [slot("fit", 1), slot("evaluation", 1)],
            seed=0,
            max_states=1,
        )


@pytest.mark.parametrize(
    "scope,roles,possible",
    [
        ("all_roles", [("fit", 0), ("evaluation", 0)], False),
        ("within_role", [("fit", 0), ("evaluation", 0)], True),
        ("within_role", [("fit", 0), ("fit", 1)], False),
        ("within_fold", [("fit", 0), ("fit", 1)], True),
        ("within_fold", [("fit", 0), ("fit", 0)], False),
    ],
)
def test_narrow_scope_does_not_override_entity_completeness(scope, roles, possible):
    protocol = gp.GroupProtocolV2(declaration(scope=scope))
    slots = [
        slot(role, 1, arm=arm, fold=fold)
        for (role, fold), arm in zip(roles, ("member", "control"), strict=True)
    ]
    if possible:
        assignment = gp.allocate(
            bundle_for_blocks([2], visits=2), protocol, slots, seed=3, max_states=1000
        )
        assert [s["unit_support"]["record"] for s in assignment["slots"]] == [2, 2]
    else:
        with pytest.raises(ValueError, match="budget_unsatisfied"):
            gp.allocate(bundle_for_blocks([2], visits=2), protocol, slots, seed=3, max_states=1000)


def test_score_group_cannot_mix_person_truth():
    protocol = gp.GroupProtocolV2(declaration(score="household", scope="within_role"))
    # Different roles allow shared split blocks; same episode mixed score truth does not.
    slots = [slot("fit", 1), slot("fit", 1, "control")]
    v = protocol.as_dict()
    v["game_signature"]["split_unit"] = "person"
    protocol = gp.GroupProtocolV2(v)
    with pytest.raises(ValueError, match="budget_unsatisfied"):
        gp.allocate(bundle_for_blocks([2], visits=2), protocol, slots, seed=0, max_states=1000)


@pytest.mark.parametrize("kind", ["reuse", "partial", "row_map", "support", "binding"])
def test_assignment_revalidates_actual_private_map(kind):
    bundle, protocol = bundle_for_blocks([2, 1], visits=2), gp.GroupProtocolV2(declaration())
    slots = [slot("fit", 2), slot("evaluation", 1)]
    value = gp.allocate(bundle, protocol, slots, seed=0, max_states=1000)
    if kind == "reuse":
        value["slots"][1]["rows"].append(value["slots"][0]["rows"][0])
    elif kind == "partial":
        value["slots"][0]["rows"].pop()
    elif kind == "row_map":
        value["slots"][0]["rows"][0]["level_ids"]["person"] = "wrong"
    elif kind == "support":
        value["slots"][0]["achieved"] = 300
    else:
        value["dataset_sha256"] = "0" * 64
    with pytest.raises(ValueError):
        gp.validate_assignment(value, bundle, protocol, slots)


def hierarchy_dataset(params):
    bundle = bundle_for_blocks([2] * (9 if not params.get("separate") else 6), visits=2)
    maps, frame = bundle.level_ids["train"], bundle.partitions["train"]
    # Train has six complete households; evaluation three, or separate B three more.
    cuts = {"train": (0, 24), "test": (24, 36)}
    if params.get("separate"):
        bundle = bundle_for_blocks([2] * 9, visits=2)
        maps, frame = bundle.level_ids["train"], bundle.partitions["train"]
        cuts = {"train": (0, 16), "test": (16, 24), "background": (24, 36)}
    bundle.partitions = {p: frame.iloc[a:b].reset_index(drop=True) for p, (a, b) in cuts.items()}
    bundle.level_ids = {
        p: {level: ids[a:b] for level, ids in maps.items()} for p, (a, b) in cuts.items()
    }
    bundle.source_ids = {p: levels["record"] for p, levels in bundle.level_ids.items()}
    if params.get("changed_map"):
        for levels in bundle.level_ids.values():
            levels["person"] = ["renamed-" + p for p in levels["person"]]
    return bundle


def canary_generator(member, background, schema, seed, params):
    assert tuple(member.columns) == tuple(background.columns) == schema.columns == ("x", "y")
    return {"identity": member.copy()}, {"test_only": True}


def canary_attack(release, background, query, schema, *args):
    attribute = args[0] if len(args) == 2 else None
    assert tuple(release.columns) == tuple(background.columns) == schema.columns == ("x", "y")
    assert tuple(query.columns) == (("x",) if attribute else ("x", "y"))
    return {"zero": np.zeros(len(query))}, {"test_only": True}


def configuration(task="mia", score="record", aggregation="mean", separate=False):
    value = {
        "schema_version": f"shadow-zoo-{task}-group-v2",
        "task": f"release_{task}_group",
        "dataset": {"adapter": "hierarchy_canary", "params": {"separate": separate}},
        "generator": {"adapter": "identity_canary", "params": {}, "outputs": ["identity"]},
        "attack": {"adapter": "zero_canary", "params": {}, "outputs": ["zero"]},
        "member_count": 2,
        "background_count": 2,
        "fold_counts": {"fit": 1, "calibration": 1, "evaluation": 1},
        "partition_seed": 4,
        "processing_seed": 9,
        "baseline": "zero",
        "rare": None,
        "group": {
            "aggregation": aggregation if task == "mia" else "mean",
            "rare_aggregation": "any",
        },
        "group_protocol": declaration(task, score, aggregation),
        "allocation": {"max_states": 20000},
        "group_audit": {
            "schema_version": "method-connection-audit-v1",
            "methods": {},
            "reviews": {},
        },
    }
    if task == "mia":
        value["target_fpr"] = 0.1
    else:
        value.update(
            attribute={"target": "y", "known_columns": ["x"]},
            background_source="separate" if separate else "episode",
        )
    return value


def canary_registry():
    registry = Registry()
    for kind, name, function in (
        ("dataset", "hierarchy_canary", hierarchy_dataset),
        ("generator", "identity_canary", canary_generator),
        ("attack", "zero_canary", canary_attack),
    ):
        registry.register(kind, Adapter(name, "canary-v2", function))
    return registry


def unit_test_audit(config, registry):
    """Test-only binding after finite calculation tests; not a production authorizer.

    Audited integration settings receive a separately recorded source-bound review.
    This fixture declares no performance or real-person identity claim.
    """
    sources = runner.source_contract(runner.source_files(registry, config))
    contract = gp.connection_contract(
        config, hierarchy_dataset(config["dataset"]["params"]).schema, sources
    )
    digest = contract_hash(contract)
    reference = Path(__file__).parents[1] / "docs/group_protocol_v2.md"
    runtime = [
        {"path": r["label"].removeprefix("shadow_zoo/"), "sha256": r["sha256"]}
        for r in sources
        if r["label"].startswith("shadow_zoo/")
    ]
    config["group_audit"] = {
        "schema_version": "method-connection-audit-v1",
        "methods": {"group-v2:" + digest: {"contract_sha256": digest, "reviews": ["test-canary"]}},
        "reviews": {
            "test-canary": {
                "verdict": "first_party_original",
                "static_comparison_completed": True,
                "implementation_symbols": ["group_protocol", "runner.prepare", "groups"],
                "primary_references": [
                    {
                        "locator": "docs/group_protocol_v2.md",
                        "sha256": hashlib.sha256(reference.read_bytes()).hexdigest(),
                    }
                ],
                "comparisons": [
                    {
                        "reference_locator": "group_protocol_v2.md 全block割当",
                        "implementation_locator": "group_protocol.allocate/validate_assignment",
                        "finding": "Finite whole-entity search, scoped ownership, actual support.",
                    }
                ],
                "differences": ["Synthetic constant canaries; no trained or external algorithm."],
                "runtime_sources": runtime,
                "dynamic_required": False,
                "dynamic_scope": "test-only canary; finite numerical tests run separately",
            }
        },
    }
    return config


@pytest.mark.parametrize(
    "task,score,aggregation,separate",
    [
        ("mia", "record", "mean", False),
        ("mia", "person", "max", False),
        ("mia", "household", "mean", False),
        ("aia", "person", "mean", False),
        ("aia", "record", "mean", True),
    ],
)
def test_v2_canary_pipeline_and_resume(tmp_path, task, score, aggregation, separate):
    registry = canary_registry()
    config = unit_test_audit(configuration(task, score, aggregation, separate), registry)
    root = tmp_path / "run"
    result = runner.run(config, root, registry=registry)
    plan = store.read_json(root / "plan.lock.json")
    assignment = store.verified_json(root, plan["group_assignment"])
    all_ids = [r["source_id"] for s in assignment["slots"] for r in s["rows"]]
    assert len(all_ids) == len(set(all_ids)) == 36
    assert plan["split_unit"] == "household"
    assert plan["membership_unit"] == "person"
    assert plan["score_aggregation_unit"] == score
    for episode in plan["episodes"]:
        truth = store.verified_json(root, episode["leaves"][3])
        assert truth["group_assignment_sha256"] == plan["group_assignment_sha256"]
        assert truth["query_level_ids"]["record"] == truth["query_ids"]
        assert truth["query_groups"] == truth["query_level_ids"][score]
        for level in ("person", score):
            for positions in groups.positions(truth["query_level_ids"][level]).values():
                assert len({truth["labels"][i] for i in positions}) == 1
        assert {key for row in store.verified_json(root, episode["leaves"][2]) for key in row} == (
            {"x", "y"} if task == "mia" else {"x"}
        )
    metrics = store.verified_json(root, result["result"]["metrics"])
    if task == "mia":
        assert all(m["auc"] == 0.5 and m["tpr"] == m["fpr"] == 0.0 for m in metrics)
    else:
        assert all(m["member"]["mae"] == m["nonmember"]["mae"] == 1.5 for m in metrics)
    report = result["result"]["group_evaluation"]
    assert report["unit_support"] == {"record": 36, "person": 18, "household": 9, "facility": 1}
    assert report["independence_established"] is False
    assert report["identity_authenticity_established"] is False
    assert (
        report["unique_evaluation_query_groups"]
        == {"record": 8, "person": 4, "household": 2}[score]
    )
    assert any(
        r["level"] == "facility" and r["support"] == 1 for r in report["shared_ancestor_support"]
    )
    leaf_hashes = [r["sha256"] for e in plan["episodes"] for r in e["leaves"]]
    assert (
        runner.run(config, root, registry=registry, anchor=result["plan_sha256"])["result"]
        == result["result"]
    )
    assert leaf_hashes == [
        r["sha256"] for e in runner.prepare(root, config, registry)["episodes"] for r in e["leaves"]
    ]


def test_missing_setting_audit_rejects_before_method_input_preparation(tmp_path, monkeypatch):
    config, registry = configuration(), canary_registry()
    monkeypatch.setattr(gp, "allocate", lambda *a, **k: pytest.fail("unaudited allocation"))
    with pytest.raises(ValueError, match="no static audit"):
        runner.prepare(tmp_path / "run", config, registry)
    assert not (tmp_path / "run").exists()


@pytest.mark.parametrize("kind", ["setting", "source", "dynamic"])
def test_changed_setting_source_or_unresolved_audit_is_rejected(tmp_path, kind):
    config, registry = configuration(), canary_registry()
    unit_test_audit(config, registry)
    if kind == "setting":
        config["allocation"]["max_states"] += 1
    elif kind == "source":
        config["group_audit"]["reviews"]["test-canary"]["runtime_sources"][0]["sha256"] = "0" * 64
    else:
        config["group_audit"]["reviews"]["test-canary"].update(
            dynamic_required=True, dynamic_status="not_run"
        )
    with pytest.raises(ValueError, match="static audit|source changed|dynamic audit"):
        runner.prepare(tmp_path / "run", config, registry)


@pytest.mark.parametrize("kind", ["mapping", "visible", "assignment"])
def test_resume_revalidates_actual_dataset_and_assignment(tmp_path, monkeypatch, kind):
    config, registry = configuration(), canary_registry()
    unit_test_audit(config, registry)
    root = tmp_path / "run"
    runner.prepare(root, config, registry)
    if kind == "assignment":
        path = root / "group-assignment.json"
        path.write_text(path.read_text() + " ")
    else:

        def changed(params):
            bundle = hierarchy_dataset(params)
            if kind == "mapping":
                bundle.level_ids["train"]["person"] = [
                    "new-" + p for p in bundle.level_ids["train"]["person"]
                ]
            else:
                bundle.partitions["train"].loc[0, "x"] += 1
            return bundle

        # Keep adapter identity/source contract stable while changing the loader's returned data.
        monkeypatch.setattr(
            runner,
            "source_files",
            lambda *a: {
                r["label"]: root / "source_snapshot" / r["label"]
                for r in store.read_json(root / "plan.lock.json")["source_contract"]
            },
        )
        original = registry.get

        def get(kind, name):
            adapter = original(kind, name)
            return Adapter(adapter.name, adapter.version, changed) if kind == "dataset" else adapter

        monkeypatch.setattr(registry, "get", get)
        monkeypatch.setattr(
            runner,
            "adapter_contract",
            lambda *a: store.read_json(root / "plan.lock.json")["adapters"],
        )
    with pytest.raises(ValueError, match="dataset/identity mapping|hash mismatch"):
        runner.prepare(root, config, registry)


def test_hierarchical_bundle_cannot_silently_enter_legacy_api():
    for grouped in (False, True):
        with pytest.raises(ValueError, match="explicit v2"):
            groups.validate_groups(bundle_for_blocks([2]), grouped)


@pytest.mark.parametrize("sizes", [(1, 1, 1), (2, 1, 1), (3, 2, 1), (2, 2, 1, 1)])
def test_allocator_matches_independent_exhaustive_integer_oracle(sizes):
    from itertools import product

    bundle = bundle_for_blocks(sizes)
    for requested in ((1, 1), (2, 1), (2, 2), (3, 2)):
        # Independent oracle enumerates only integer block costs; no production helpers.
        supports = [
            tuple(
                sum(size for size, choice in zip(sizes, assignment, strict=True) if choice == side)
                for side in (0, 1)
            )
            for assignment in product((-1, 0, 1), repeat=len(sizes))
        ]
        for policy in ("exact", "at_least"):
            feasible = [
                s
                for s in supports
                if all(
                    a == b if policy == "exact" else a >= b
                    for a, b in zip(s, requested, strict=True)
                )
            ]
            v = declaration()
            v["budget_policy"] = policy
            protocol = gp.GroupProtocolV2(v)
            slots = [slot("fit", requested[0]), slot("evaluation", requested[1])]
            if not feasible:
                with pytest.raises(gp.GroupProtocolError, match="budget_unsatisfied"):
                    gp.allocate(bundle, protocol, slots, seed=5, max_states=10000)
            else:
                actual = gp.allocate(bundle, protocol, slots, seed=5, max_states=10000)
                costs = tuple(s["achieved"] for s in actual["slots"])
                assert costs in feasible
                assert actual["search"]["optimal_overfill"] == min(
                    sum(s) - sum(requested) for s in feasible
                )


def test_fixed_cardinality_is_checked_separately_from_person_budget():
    v = declaration()
    v["game_signature"]["cardinality_policy"] = "fixed_records"
    protocol = gp.GroupProtocolV2(v)
    # Equal person budgets do not imply equal visit counts.
    assignment = {
        "slots": [{"arm": "member", "unit_support": {"record": n, "person": 2}} for n in (3, 4)]
    }
    with pytest.raises(ValueError, match="fixed cardinality"):
        gp.validate_cardinality(assignment, protocol)


@pytest.mark.parametrize(
    "field,value",
    [
        ("intervention", "replace_one"),
        ("query_unit", "person"),
        ("weighting", "equal_record"),
        ("metric", "accuracy"),
        ("aggregation", "max"),
        ("query_columns", ["y", "x"]),
    ],
)
def test_runner_rejects_game_semantics_it_does_not_execute(field, value):
    config = configuration()
    config["group_protocol"]["game_signature"][field] = value
    with pytest.raises(ValueError):
        gp.validate_setting(config, hierarchy_dataset({}).schema)
