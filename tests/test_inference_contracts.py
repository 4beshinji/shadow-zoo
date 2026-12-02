"""Finite owner identities and sealed metadata, with no fitted method execution."""

import copy
import json
from pathlib import Path

import pytest

from shadow_zoo import artifacts as a
from shadow_zoo import inference_contracts as ic


def save(root, name, value):
    a.publish_json(root / name, value)
    return a.reference(root / name, root)


def seal(root, name, value):
    ref = save(root, name, value)
    save(root, name + ".anchor.json", ref)
    return ref


def fixture_run(root, *, lifecycle=True, extra_release=False):
    """Construct v1-shaped lineage only. Dummy state is never loaded by a method."""
    definitions, worlds = [], []
    roles = ["fit", "fit", "selection", "calibration", "confirmation"]
    if extra_release:
        roles.append("fit")
    for index, role in enumerate(roles):
        group = 0 if index in (0, 1, 5) else index
        definition = {
            "id": f"private-world-{index}",
            "role": role,
            "population": f"private-population-{index}",
            "transfer_axis": "development",
            "dataset": {"adapter": "metadata_fixture_only", "params": {"alias": index}},
            "family": "g",
            "seed": index + 31,
        }
        definitions.append(definition)
        records = [{"x": group * 10 + i} for i in range(3)]
        ids = [f"private-source-{group}-{i}" for i in range(3)]
        prefix = f"worlds/{index}"
        leaves = {
            k: save(root, f"{prefix}/{k}.json", rows)
            for k, rows in (
                ("member", records[:1]),
                ("control", records[1:2]),
                ("background", records[2:]),
                ("query", records[1::-1]),
            )
        }
        leaves["truth"] = save(
            root,
            f"{prefix}/truth.json",
            {
                "query_ids": ids[1::-1],
                "labels": [0, 1],
                "rare": [False, False],
            },
        )
        worlds.append(
            {
                **definition,
                "index": index,
                "source_ids": ids,
                "leaves": leaves,
                "custody": {"metadata_fixture": True},
            }
        )
    snapshot = save(root, "source_snapshot/fixture.json", {"origin": "metadata fixture only"})
    config = {
        "schema_version": "shadow-zoo-generalization-v1",
        "protocol": "family_unknown_transfer",
        "worlds": definitions,
        "member_count": 1,
        "background_count": 1,
        "release_count": 2,
        "generators": {"g": {"adapter": "metadata_fixture_only", "params": {}}},
        "seed": 9,
    }
    plan = {
        "config": config,
        "schema": {"columns": ["x"], "numeric": ["x"], "categorical": []},
        "worlds": worlds,
        "snapshots": [snapshot],
        "external_sources": [],
        "attacker_visible": ["release", "background", "query", "schema"],
    }
    plan_ref = seal(root, "plan.lock.json", plan)

    def task(stage, identity, inputs, payload):
        prefix = f"tasks/{stage}-{identity}"
        output = save(root, prefix + "/artifact.json", payload)
        seal(
            root,
            prefix + "/receipt.json",
            {
                "key": {"stage": stage, "identity": str(identity), "plan": plan_ref},
                "inputs": [plan_ref, *inputs],
                "outputs": [output],
            },
        )
        return output

    report_inputs = []
    if lifecycle:
        fits, samples, features = [], [], []
        for w in worlds:
            index = w["index"]
            model = task(
                "generator_fit",
                str(index),
                [w["leaves"]["member"]],
                {"dummy_state_not_executable": True, "seed": w["seed"]},
            )
            release = task("sample", str(index), [model], [{"x": index}] * 2)
            feature = task(
                "features",
                str(index),
                [release, w["leaves"]["background"], w["leaves"]["query"]],
                {"features": [[0.0], [1.0]], "descriptor": [0.0]},
            )
            fits.append({"index": index, "model": model, "fit_count": 1})
            samples.append(
                {
                    "index": index,
                    "model": model,
                    "release": release,
                    "fit_count": 1,
                    "sampling_count": 1,
                    "generated_rows": 2,
                }
            )
            features.append({"index": index, "features": feature})
        for stage, records in (
            ("generator_fit", fits),
            ("sample", samples),
            ("features", features),
        ):
            report_inputs.append(
                seal(root, stage + "-seal.json", {"plan": plan_ref, "records": records})
            )
        attacks = []
        for arm in ("single_world", "multi_world", "learned_selector"):
            role = "selection" if arm == "learned_selector" else "fit"
            indices = [w["index"] for w in worlds if w["role"] == role]
            if arm == "single_world":
                indices = indices[:1]
            inputs = [
                ref
                for i in indices
                for ref in (features[i]["features"], worlds[i]["leaves"]["truth"])
            ]
            model = task("attack_fit", arm, inputs, {"dummy_state_not_executable": True})
            attacks.append(
                {
                    "arm": arm,
                    "adapter": "metadata_fixture_only",
                    "training_world_indices": indices,
                    "model": model,
                }
            )
        report_inputs.append(
            seal(root, "attack_fit-seal.json", {"plan": plan_ref, "records": attacks})
        )
    report_ref = seal(
        root,
        "report.json",
        {"protocol": config["protocol"], "inputs": report_inputs, "metrics": [], "summaries": []},
    )
    return plan_ref, report_ref, worlds


def owner_map(worlds):
    ids = sorted({i for w in worlds for i in w["source_ids"]})
    return {
        "schema_version": "zoo-identity-map-v1",
        "authority": "private-owner-name",
        "revision": "fixture-v1",
        "scope": "artificial fixture inventory",
        "references": [{"locator": "private-custody-reference", "sha256": "b" * 64}],
        "records": [
            {
                "source_id": identifier,
                "person": {"namespace": "private-people", "id": "person:" + identifier},
                "corpus": {"namespace": "private-corpora", "id": "same-corpus"},
                "collection_cluster": {"namespace": "private-clusters", "id": "same-collection"},
            }
            for identifier in ids
        ],
    }


def read(root, plan, report, **kwargs):
    return ic.from_v1_run(
        root,
        plan_sha256=plan["sha256"],
        report_sha256=report["sha256"],
        analysis_id="fixture-analysis",
        estimand="private-estimand-description",
        target_law="private-target-law-description",
        **kwargs,
    )


def tree_bytes(root):
    return {str(p.relative_to(root)): p.read_bytes() for p in root.rglob("*") if p.is_file()}


@pytest.fixture
def legacy(tmp_path):
    return tmp_path, *fixture_run(tmp_path)


def test_alias_draws_share_source_and_ancestors_without_proving_people(legacy):
    root, plan, report, _ = legacy
    original = tree_bytes(root)
    contract = read(root, plan, report)
    overlap = contract.private_inventory()["world_overlap"]
    pair = next(
        r
        for r in overlap
        if (r["left_world"], r["right_world"]) == ("private-world-0", "private-world-1")
    )
    assert len(pair["shared_sources"]) == 3
    assert {r["kind"] for r in pair["shared_ancestors"]} >= {"record", "background"}
    summary = contract.public_summary()
    assert summary["declared_counts"]["record"] == 12
    assert summary["observed_identity_counts"]["record"] == 12
    assert summary["query_source_record_support"] == 8
    assert summary["declared_counts"]["person"] is None
    assert summary["declared_counts"]["corpus"] is None
    assert summary["declared_counts"]["fit"] == summary["declared_counts"]["sample"] == 5
    assert summary["declared_counts"]["attack_fit"] is None
    assert summary["observed_identity_counts"]["attack_fit"] == 3
    assert summary["population_generalization"] == "not_established"
    assert summary["verified_independent_clusters"] is summary["interval"] is None
    assert "source_shared_between_worlds" in summary["reasons"]
    assert tree_bytes(root) == original


def test_full_and_partial_owner_maps_are_private_inventory_only(legacy):
    root, plan, report, worlds = legacy
    mapping = owner_map(worlds)
    mapping["records"][1]["person"] = copy.deepcopy(mapping["records"][0]["person"])
    contract = read(root, plan, report, identity_map=mapping)
    summary = contract.public_summary()
    assert summary["declared_counts"]["person"] == 11
    assert summary["declared_counts"]["corpus"] == 1
    assert summary["declared_counts"]["collection_cluster"] == 1
    assert summary["verified_independent_clusters"] is None
    encoded = json.dumps(summary)
    assert "private-" not in encoded and "same-corpus" not in encoded and "person:" not in encoded
    partial = copy.deepcopy(mapping)
    partial["records"].pop()
    missing = read(root, plan, report, identity_map=partial).public_summary()
    assert missing["declared_counts"]["person"] is None
    assert missing["observed_identity_counts"]["person"] == 10


def test_more_draws_fits_and_releases_do_not_create_people_or_corpora(tmp_path):
    values = []
    for extra in (False, True):
        root = tmp_path / str(extra)
        plan, report, worlds = fixture_run(root, extra_release=extra)
        values.append(read(root, plan, report, identity_map=owner_map(worlds)).public_summary())
    before, after = values
    for kind in ("record", "person", "corpus", "collection_cluster"):
        assert after["declared_counts"][kind] == before["declared_counts"][kind]
    for kind in ("draw", "fit", "sample"):
        assert after["declared_counts"][kind] == before["declared_counts"][kind] + 1
    assert after["observation_support"] == before["observation_support"] + 2
    assert after["verified_independent_clusters"] is None


def test_same_person_across_roles_requires_explicit_mapping_to_detect(legacy):
    root, plan, report, worlds = legacy
    assert read(root, plan, report).public_summary()["declared_counts"]["person"] is None
    mapping = owner_map(worlds)
    first = mapping["records"][0]["person"]
    mapping["records"][-1]["person"] = copy.deepcopy(first)
    with pytest.raises(ValueError, match="crosses experiment roles"):
        read(root, plan, report, identity_map=mapping)


@pytest.mark.parametrize("kind", ["cycle", "ancestor", "namespace", "role", "unit", "world"])
def test_invalid_graphs_and_inconsistent_identity_fail(legacy, kind):
    root, plan, report, _ = legacy
    value = read(root, plan, report).as_dict()
    row = value["observations"][0]
    if kind == "cycle":
        edge = copy.deepcopy(value["relationships"][0])
        edge["child"], edge["parent"] = edge["parent"], edge["child"]
        value["relationships"].append(edge)
    elif kind == "ancestor":
        value["relationships"][0]["parent"]["id"] = "missing-ancestor"
    elif kind == "namespace":
        node = copy.deepcopy(value["nodes"][0])
        node["definition_sha256"] = "0" * 64
        value["nodes"].append(node)
    elif kind == "role":
        for observation in value["observations"]:
            if observation["world_id"] == "private-world-1":
                observation["role"] = "confirmation"
    elif kind == "unit":
        row["units"]["fit"] = value["observations"][-1]["units"]["fit"]
    else:
        value["observations"][1]["units"]["draw"] = value["observations"][-1]["units"]["draw"]
    with pytest.raises(ValueError):
        ic.InferenceContract.from_dict(value)


def test_missing_lifecycle_is_unknown_and_does_not_execute(tmp_path, monkeypatch):
    from shadow_zoo import generalization

    plan, report, _ = fixture_run(tmp_path, lifecycle=False)
    monkeypatch.setattr(generalization, "run", lambda *a, **k: pytest.fail("No method execution"))
    summary = read(tmp_path, plan, report).public_summary()
    assert summary["declared_counts"]["fit"] is summary["declared_counts"]["sample"] is None
    assert summary["observed_identity_counts"]["fit"] == 0
    assert summary["point_estimate_reading_allowed"]


def reseal_fixture(root, name, value):
    (root / name).write_bytes(a.json_bytes(value))
    (root / (name + ".anchor.json")).write_bytes(a.json_bytes(a.reference(root / name, root)))


@pytest.mark.parametrize("kind", ["anchor", "member", "receipt", "feature_receipt", "release"])
def test_legacy_anchor_bytes_and_lifecycle_lineage_are_verified(legacy, kind):
    root, plan, report, _ = legacy
    if kind == "anchor":
        plan = {**plan, "sha256": "0" * 64}
    elif kind == "member":
        (root / "worlds/0/member.json").write_text("[]")
    elif kind in {"receipt", "feature_receipt"}:
        stage = "generator_fit" if kind == "receipt" else "features"
        name = f"tasks/{stage}-0/receipt.json"
        value = a.read_json(root / name)
        if kind == "receipt":
            value["key"]["stage"] = "different_stage"
        else:
            value["inputs"][1] = value["inputs"][2]
        reseal_fixture(root, name, value)
    else:
        (root / "tasks/sample-0/artifact.json").write_text("[]")
    corrupted = tree_bytes(root)
    with pytest.raises(ValueError):
        read(root, plan, report)
    assert tree_bytes(root) == corrupted


def test_known_evidence_is_a_documented_statement_not_a_confirmation_engine(legacy):
    root, plan, report, _ = legacy
    value = read(root, plan, report).as_dict()
    value["independence_evidence"].update(
        state="known",
        authority="private-authority",
        revision="review-v1",
        reason=None,
        references=[{"locator": "private-reference", "sha256": "c" * 64}],
    )
    contract = ic.InferenceContract.from_dict(value)
    assert contract.public_summary()["independence_evidence_state"] == "known"
    assert contract.public_summary()["population_generalization"] == "not_established"
    changed = contract.as_dict()
    changed["observations"].clear()
    assert contract.as_dict()["observations"]
    assert ic.InferenceContract.from_dict(value).sha256 == contract.sha256


@pytest.mark.parametrize("kind", ["nan", "integer_key", "cycle", "missing_reason"])
def test_contract_requires_finite_explicit_native_json(legacy, kind):
    root, plan, report, _ = legacy
    value = read(root, plan, report).as_dict()
    if kind == "nan":
        value["nodes"][0]["details"]["bad"] = float("nan")
    elif kind == "integer_key":
        value["nodes"][0]["details"][1] = "converted key is forbidden"
    elif kind == "cycle":
        value["nodes"][0]["details"]["cycle"] = value
    else:
        value["observations"][0]["unknown_reasons"].pop("person")
    with pytest.raises(ValueError):
        ic.InferenceContract.from_dict(value)


def test_common_ancestor_basis_expands_to_complete_hand_traversed_intersections(legacy):
    root, plan, report, _ = legacy
    contract = read(root, plan, report)
    value = contract.as_dict()
    parents = {}

    def key(ref):
        return ref["kind"], ref["namespace"], ref["id"]

    for edge in value["relationships"]:
        parents.setdefault(key(edge["child"]), set()).add(key(edge["parent"]))

    def closure(keys):
        found, todo = set(), list(keys)
        while todo:
            item = todo.pop()
            if item not in found:
                found.add(item)
                todo.extend(parents.get(item, ()))
        return found

    world_units = {}
    for row in value["observations"]:
        units = world_units.setdefault(row["world_id"], set())
        units.update(key(ref) for refs in row["units"].values() for ref in refs)
        units.update(key(ref) for ref in value["source_rosters"][row["source_roster"]])
    inventory = contract.private_inventory()
    assert inventory["shared_ancestor_representation"] == "nearest_common_ancestor_antichain"
    for pair in inventory["world_overlap"]:
        expected = closure(world_units[pair["left_world"]]) & closure(
            world_units[pair["right_world"]]
        )
        assert closure(key(ref) for ref in pair["shared_ancestors"]) == expected
        assert pair["shared_ancestor_support"] == len(expected)
    # Three shared trained attack events remain visible on disjoint held-out sources.
    heldout = next(
        pair
        for pair in inventory["world_overlap"]
        if pair["left_world"] == "private-world-3" and pair["right_world"] == "private-world-4"
    )
    assert not heldout["shared_sources"]
    assert {ref["kind"] for ref in heldout["shared_ancestors"]} == {"attack_fit"}


def test_equal_person_labels_in_distinct_namespaces_are_not_merged(legacy):
    root, plan, report, worlds = legacy
    mapping = owner_map(worlds)
    for row in mapping["records"]:
        row["person"] = {"namespace": "owner:" + row["source_id"], "id": "same-person-label"}
    summary = read(root, plan, report, identity_map=mapping).public_summary()
    assert summary["declared_counts"]["person"] == 12
    assert summary["count_scope"] == "registered_identity_labels_not_authenticated_people"
    assert summary["population_generalization"] == "not_established"


@pytest.mark.parametrize("kind", ["unbound_person", "duplicate_mapping", "out_of_scope"])
def test_owner_mapping_cannot_be_invented_or_duplicated(legacy, kind):
    root, plan, report, worlds = legacy
    mapping = owner_map(worlds)
    if kind == "duplicate_mapping":
        mapping["records"].append(copy.deepcopy(mapping["records"][0]))
    elif kind == "out_of_scope":
        mapping["records"][0]["source_id"] = "unregistered-private-source"
    else:
        value = read(root, plan, report).as_dict()
        row = value["observations"][0]
        person = {"kind": "person", "namespace": "invented", "id": "unsupported-person"}
        value["nodes"].append({"key": person, "definition_sha256": None, "details": {}})
        row["units"]["person"] = [person]
        row["unknown_reasons"].pop("person")
        value["relationships"].append(
            {"child": row["units"]["query"][0], "parent": person, "relation": "derived_from"}
        )
        with pytest.raises(ValueError, match="explicit record identity mapping"):
            ic.InferenceContract.from_dict(value)
        return
    with pytest.raises(ValueError, match="owner source identity"):
        read(root, plan, report, identity_map=mapping)


def test_metadata_validation_does_not_read_evidence_files_and_summary_omits_private_text(
    legacy, monkeypatch
):
    root, plan, report, _ = legacy
    value = read(root, plan, report).as_dict()
    value["observations"][0]["unknown_reasons"]["person"] = "private-specific-missing-person"
    monkeypatch.setattr(a, "read_json", lambda *args: pytest.fail("Metadata must not read files"))
    contract = ic.InferenceContract.from_dict(value)
    assert "private-" not in json.dumps(contract.public_summary())


def test_contradictory_actual_rows_under_same_source_identity_are_rejected(legacy):
    root, plan, report, _ = legacy
    value = a.read_json(root / "plan.lock.json")
    member = save(root, "adversarial-member.json", [{"x": 999}])
    query = save(root, "adversarial-query.json", [{"x": 1}, {"x": 999}])
    value["worlds"][1]["leaves"].update(member=member, query=query)
    reseal_fixture(root, "plan.lock.json", value)
    changed_plan = a.reference(root / "plan.lock.json", root)
    with pytest.raises(ValueError, match="contradictory values"):
        read(root, changed_plan, report)


def test_direct_immutable_constructor_also_validates():
    with pytest.raises(ValueError):
        ic.InferenceContract(b"{}")


@pytest.mark.parametrize("kind", ["content_hash", "missing", "rebound", "unused"])
def test_source_rosters_are_content_bound_and_not_copied_per_query(legacy, kind):
    root, plan, report, _ = legacy
    value = read(root, plan, report).as_dict()
    assert len(value["source_rosters"]) == 4
    assert len(value["observations"]) == 10
    first = value["observations"][0]
    if kind == "content_hash":
        value["source_rosters"][first["source_roster"]].reverse()
    elif kind == "missing":
        first["source_roster"] = "0" * 64
    elif kind == "rebound":
        first["source_roster"] = value["observations"][-1]["source_roster"]
    else:
        roster = [value["source_rosters"][first["source_roster"]][0]]
        value["source_rosters"][a.fingerprint(roster)] = roster
    with pytest.raises(ValueError):
        ic.InferenceContract.from_dict(value)


def test_legacy_generalization_still_rejects_group_datasets_before_method_execution(tmp_path):
    from shadow_zoo import generalization as g
    from shadow_zoo.contracts import Adapter
    from shadow_zoo.learning import default_learning_registry
    from shadow_zoo.registry import default_registry

    config = a.read_json(Path(__file__).parents[1] / "examples/generalization_mia.json")
    registry = default_registry()
    original = registry.get("dataset", "synthetic_world").function

    def grouped(params):
        bundle = original(params)
        bundle.group_ids = {
            name: ["artificial-group"] * len(frame) for name, frame in bundle.partitions.items()
        }
        bundle.group_unit = "artificial_group"
        return bundle

    registry.register("dataset", Adapter("group_inventory_fixture", "1", grouped))
    for world in config["worlds"]:
        world["dataset"]["adapter"] = "group_inventory_fixture"
    with pytest.raises(ValueError, match="requires row train/test dataset"):
        g.prepare(tmp_path, config, registry, default_learning_registry())


def test_joint_projections_preserve_separate_views_and_do_not_cache_caller_mutation(legacy):
    root, plan, report, _ = legacy
    contract = read(root, plan, report)
    separate_public, separate_private = contract.public_summary(), contract.private_inventory()
    together = contract.projections()
    assert together == {"public": separate_public, "private": separate_private}
    together["private"]["world_overlap"][0]["shared_sources"].clear()
    together["public"]["declared_counts"]["record"] = -1
    assert contract.projections() == {"public": separate_public, "private": separate_private}


_B06_VALID_K = [1, 3, 100]
_B06_INVALID_FAMILY = ["id", "batch", "version", "duplicate_id", "allocation_missing",
                       "allocation_excess", "allocation_subnormal_excess", "alpha_bool",
                       "alpha_nan", "alpha_one", "weight_sum", "weight_nan", "hash_missing",
                       "hash_bad_type", "direction", "time", "ref_escape", "empty"]
_B06_LIFECYCLES = ["normal", "same_direction", "same_alpha", "same_roster",
                   "new_same_batch_after", "new_other_batch", "prior_opening_ref",
                   "early_opening", "opening_tamper", "registration_tamper", "context_tamper",
                   "root_symlink", "two_families_before_opening"]


def _b06_value(k=3, family_id="family-one", batch="batch-one"):
    return {
        "schema_version": "shadow-zoo-comparison-family-v1",
        "comparison_family_id": family_id, "batch_id": batch,
        "estimand": "synthetic fixed comparison family",
        "comparisons": [{"comparison_id": "c" + str(i), "estimand": "synthetic contrast",
                         "arm": "arm" + str(i), "control": "reference", "direction": "greater",
                         "metric": "synthetic_estimate", "stratum": "all"} for i in range(k)],
        "alpha": .05, "allocation": {"c" + str(i): .05 / k for i in range(k)},
        "corpus_weights": {"synthetic-corpus": 1.0},
        "source_hashes": ["a" * 64], "model_hashes": ["b" * 64],
        "threshold_hashes": ["c" * 64], "registered_at": "2026-01-01T00:00:00+00:00",
        "opening_refs": [],
    }


@pytest.mark.parametrize("k", _B06_VALID_K)
def test_b06_family_valid(k):
    value = _b06_value(k)
    family = ic.ComparisonFamily.from_dict(value)
    assert family.as_dict() == value
    assert len(family.as_dict()["comparisons"]) == k
    snapshot = family.as_dict()
    snapshot["alpha"] = .99
    assert family.as_dict()["alpha"] == .05
    assert family.duplicate_warnings() == []


@pytest.mark.parametrize("fault", _B06_INVALID_FAMILY)
def test_b06_family_invalid(fault):
    value = _b06_value(2)
    if fault == "id":
        value["comparison_family_id"] = "../outside"
    elif fault == "batch":
        value["batch_id"] = "../outside"
    elif fault == "version":
        value["schema_version"] = "unknown"
    elif fault == "duplicate_id":
        value["comparisons"][1]["comparison_id"] = "c0"
    elif fault == "allocation_missing":
        del value["allocation"]["c1"]
    elif fault == "allocation_excess":
        value["allocation"] = {"c0": .05, "c1": .05}
    elif fault == "allocation_subnormal_excess":
        value["allocation"] = {"c0": .05, "c1": float.fromhex("0x0.0000000000001p-1022")}
    elif fault == "alpha_bool":
        value["alpha"] = True
    elif fault == "alpha_nan":
        value["alpha"] = float("nan")
    elif fault == "alpha_one":
        value["alpha"] = 1
    elif fault == "weight_sum":
        value["corpus_weights"] = {"synthetic-corpus": .5}
    elif fault == "weight_nan":
        value["corpus_weights"] = {"synthetic-corpus": float("nan")}
    elif fault == "hash_missing":
        value["model_hashes"] = []
    elif fault == "hash_bad_type":
        value["source_hashes"] = [{}]
    elif fault == "direction":
        value["comparisons"][0]["direction"] = "automatic"
    elif fault == "time":
        value["registered_at"] = "2026-01-01"
    elif fault == "ref_escape":
        value["opening_refs"] = [{"path": "../outside", "sha256": "a" * 64, "bytes": 0}]
    elif fault == "empty":
        value["comparisons"] = []
    with pytest.raises(ValueError):
        ic.ComparisonFamily.from_dict(value)


def test_b06_family_semantic_duplicates():
    value = _b06_value(3)
    value["comparisons"][1] = {**value["comparisons"][0], "comparison_id": "c1"}
    family = ic.ComparisonFamily.from_dict(value)
    warnings = family.duplicate_warnings()
    assert len(warnings) == 1
    assert warnings[0]["comparison_ids"] == ["c0", "c1"]
    assert warnings[0]["reason"] == "same_declared_contrast_different_ids"


@pytest.mark.parametrize("case", _B06_LIFECYCLES)
def test_b06_family_lifecycle(tmp_path, case):
    evidence = save(tmp_path, "opening-evidence.json", {"synthetic_opened_result": True})
    value = _b06_value()
    if case == "prior_opening_ref":
        value["opening_refs"] = [evidence]
    if case == "root_symlink":
        real = tmp_path / "real"
        real.mkdir()
        (tmp_path / "link").symlink_to(real, target_is_directory=True)
        with pytest.raises(ValueError):
            ic.register_comparison_family(tmp_path / "link", ic.ComparisonFamily.from_dict(value))
        return
    family = ic.ComparisonFamily.from_dict(value)
    reference = ic.register_comparison_family(tmp_path, family)
    assert ic.register_comparison_family(tmp_path, family) == reference
    before = tree_bytes(tmp_path)
    if case in ("same_direction", "same_alpha", "same_roster"):
        changed = copy.deepcopy(value)
        if case == "same_direction":
            changed["comparisons"][0]["direction"] = "less"
        elif case == "same_alpha":
            changed["alpha"] = .06
        else:
            changed["comparisons"].pop()
            changed["allocation"].pop("c2")
        replacement = ic.ComparisonFamily.from_dict(changed)
        # Verify immutability after opening too, rather than only before it.
        ic.open_comparison_family(tmp_path, "family-one",
                                  opened_at="2026-01-02T00:00:00+00:00", opening_refs=[evidence])
        opened = tree_bytes(tmp_path)
        with pytest.raises(ValueError):
            ic.register_comparison_family(tmp_path, replacement)
        assert tree_bytes(tmp_path) == opened
        return
    if case == "two_families_before_opening":
        other = ic.ComparisonFamily.from_dict(_b06_value(family_id="family-two"))
        ic.register_comparison_family(tmp_path, other)
    if case == "early_opening":
        with pytest.raises(ValueError):
            ic.open_comparison_family(tmp_path, "family-one",
                                      opened_at="2025-12-31T00:00:00+00:00",
                                      opening_refs=[evidence])
        assert tree_bytes(tmp_path) == before
        return
    ic.open_comparison_family(tmp_path, "family-one",
                              opened_at="2026-01-02T00:00:00+00:00", opening_refs=[evidence])
    state = ic.read_comparison_family(tmp_path, "family-one")
    assert state["family"] == value
    assert state["registration_state"] == (
        "post_opening_exploratory" if case == "prior_opening_ref" else "recorded_before_opening"
    )
    if case.startswith("new_"):
        next_value = _b06_value(family_id="family-two",
                                batch="batch-two" if case == "new_other_batch" else "batch-one")
        next_value["registered_at"] = "2026-01-03T00:00:00+00:00"
        ic.register_comparison_family(tmp_path, ic.ComparisonFamily.from_dict(next_value))
        ic.open_comparison_family(tmp_path, "family-two",
                                  opened_at="2026-01-04T00:00:00+00:00", opening_refs=[evidence])
        state = ic.read_comparison_family(tmp_path, "family-two")
        assert state["registration_state"] == (
            "post_opening_exploratory" if case == "new_same_batch_after"
            else "recorded_before_opening"
        )
    elif case == "two_families_before_opening":
        ic.open_comparison_family(tmp_path, "family-two",
                                  opened_at="2026-01-04T00:00:00+00:00", opening_refs=[evidence])
        assert ic.read_comparison_family(tmp_path, "family-two")["registration_state"] == (
            "recorded_before_opening"
        )
    elif case.endswith("tamper"):
        name = {"opening_tamper": "opening.json", "registration_tamper": "registration.json",
                "context_tamper": "registration-context.json"}[case]
        (tmp_path / "comparison_families/family-one" / name).write_text("{}")
        with pytest.raises(ValueError):
            ic.read_comparison_family(tmp_path, "family-one")
