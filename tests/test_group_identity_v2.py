"""M03-W02 synthetic custody cards against existing structural validators.

No issuer authentication, identity canonicalizer or new production validator is
implemented here. All references and people below are artificial fixtures.
"""

import copy
import hashlib
import json

import pandas as pd
import pytest

from shadow_zoo import datasets, groups
from shadow_zoo import group_protocol as gp
from shadow_zoo.contracts import DatasetBundle, HierarchicalDatasetBundle, TableSchema
from shadow_zoo.input_contracts import InputContractError


def _protocol():
    return {
        "schema_version": gp.VERSION,
        "game_signature": {
            "schema_version": "zoo-game-signature-v2",
            "game_id": "custody-fixture",
            "split_unit": "person",
            "split_scope": "all_roles",
            "membership_unit": "person",
            "membership_inclusion": "all_records",
            "score_aggregation_unit": "person",
            "independent_cluster_unit": "facility",
            "privacy_unit": "person",
            "intervention": "observational_membership",
            "intervention_unit": "person",
            "cardinality_policy": "fixed_membership_units",
            "count_visibility": "public",
            "donor_law": "not_applicable",
            "query_unit": "record",
            "query_columns": ["x"],
            "aggregation": "mean",
            "weighting": "equal_group_within_fold",
            "metric": "AUROC",
            "fpr_unit": "person",
            "target_fpr": 0.1,
            "fpr_policy": "higher-quantile-strict-gt-v1",
            "identity_scope": "unverified-owner-scope",
            "entity_namespace": "fixture-issuer",
            "unknown_reasons": {},
        },
        "entity_levels": ["record", "person", "household", "facility"],
        "parent_edges": [
            {"child_level": c, "parent_level": p, "edge_type": "tree_parent"}
            for c, p in [("record", "person"), ("person", "household"), ("household", "facility")]
        ],
        "level_namespaces": {
            "record": "fixture-record",
            "person": "fixture-person",
            "household": "fixture-household",
            "facility": "fixture-facility",
        },
        "identity_scope": {
            "scope_id": "unverified-owner-scope",
            "entity_namespace": "fixture-issuer",
            "issuer": "artificial issuer label, not authenticated",
            "canonicalization": "exact",
            "evidence_state": "unknown",
            "reason": "No real issuer register or crosswalk supplied",
            "evidence_refs": [],
        },
        "time_scope": {
            "scope_id": "fixture-period",
            "description": "Artificial single-time hierarchy",
            "evidence_state": "unknown",
            "reason": "No source validity interval supplied",
            "evidence_refs": [],
        },
        "budget_unit": "person",
        "budget_policy": "exact",
    }


def _bundle(partitions):
    frames, source_ids, levels = {}, {}, {}
    for partition, identities in partitions.items():
        frames[partition] = pd.DataFrame({"x": [float(i + 10) for i in range(len(identities))]})
        source_ids[partition] = [f"r-{partition}-{i}" for i in range(len(identities))]
        levels[partition] = {"record": source_ids[partition]}
        for index, level in enumerate(("person", "household", "facility")):
            levels[partition][level] = [row[index] for row in identities]
    return HierarchicalDatasetBundle(
        TableSchema(("x",), ("x",), ()),
        frames,
        source_ids,
        {"fixture_only": True, "physical_people_identity_verified": False},
        levels,
    )


def _csv(tmp_path, train, test):
    paths = {}
    for split, rows in (("train", train), ("test", test)):
        path = tmp_path / f"{split}.csv"
        pd.DataFrame(rows, columns=["person", "x"]).to_csv(path, index=False)
        paths[split] = str(path)
    return datasets.load_grouped_csv(
        {
            "partitions": paths,
            "schema": {"columns": ["x"], "numeric": ["x"], "categorical": []},
            "group_column": "person",
            "group_unit": "declared_person",
            "group_identity_scope": "synthetic-custody-card-only",
        }
    )


def test_missing_crosswalk_is_accepted_as_unknown_without_identity_attestation():
    declaration = _protocol()
    protocol = gp.GroupProtocolV2(declaration)
    bundle = _bundle({"train": [("A:7", "H:1", "F:1")]})
    rows = gp.validate_bundle(bundle, protocol)
    assert len(rows) == 1
    assert protocol.as_dict()["identity_scope"]["evidence_state"] == "unknown"
    assert protocol.as_dict()["time_scope"]["evidence_state"] == "unknown"
    assert not protocol.as_dict()["identity_scope"]["evidence_refs"]
    assert bundle.custody["physical_people_identity_verified"] is False


@pytest.mark.parametrize("field", ["identity_scope", "time_scope"])
def test_claiming_verified_without_even_a_reference_is_structurally_rejected(field):
    declaration = _protocol()
    declaration[field]["evidence_state"] = "verified"
    with pytest.raises(gp.GroupProtocolError, match="needs owner evidence references"):
        gp.GroupProtocolV2(declaration)


def test_hash_reference_shape_is_not_authentication_or_file_content_verification():
    declaration = _protocol()
    declaration["identity_scope"].update(
        evidence_state="verified",
        evidence_refs=[
            {
                "run_id": "synthetic-only",
                "artifact": {
                    "path": "issuer-crosswalk.json",
                    "sha256": "a" * 64,
                    "bytes": 123,
                },
            }
        ],
    )
    # No such file is created. Existing protocol validation checks reference
    # shape, not issuer truth. Acceptance must never become physical attestation.
    protocol = gp.GroupProtocolV2(declaration)
    bundle = _bundle({"train": [("A:7", "H:1", "F:1")]})
    assert len(gp.validate_bundle(bundle, protocol)) == 1
    assert bundle.custody["physical_people_identity_verified"] is False


@pytest.mark.parametrize("ids", [("A:007", "B:alias"), ("A:7", "B:7"), ("7", "7 ")])
def test_alias_or_namespace_disjointness_does_not_establish_distinct_people(tmp_path, ids):
    bundle = _csv(tmp_path, [(ids[0], 10)], [(ids[1], 10)])
    groups.validate_groups(bundle, True)
    assert bundle.group_ids == {"train": [ids[0]], "test": [ids[1]]}
    assert set(bundle.group_ids["train"]).isdisjoint(bundle.group_ids["test"])
    assert bundle.custody["physical_people_identity_verified"] is False
    # Equal visible records across distinct declared groups survive dedup.
    assert len(bundle.partitions["train"]) == len(bundle.partitions["test"]) == 1


def test_v1_raw_group_reuse_is_rejected_instead_of_silently_namespacing_sources(tmp_path):
    with pytest.raises(ValueError, match="group crosses source partitions"):
        _csv(tmp_path, [("7", 10)], [("7", 20)])


@pytest.mark.parametrize(
    "identities",
    [
        [("P:1", "H:old", "F:1"), ("P:1", "H:new", "F:1")],
        [("P:1", "H:1", "F:old"), ("P:2", "H:1", "F:new")],
    ],
    ids=["person-move-or-person-id-collision", "facility-move-or-household-id-collision"],
)
def test_same_time_scope_conflicting_parents_are_rejected_not_unknown(identities):
    bundle = _bundle({"train": [identities[0]], "test": [identities[1]]})
    with pytest.raises(gp.GroupProtocolError, match="conflicting parents"):
        gp.validate_bundle(bundle, gp.GroupProtocolV2(_protocol()))


def test_moving_person_can_be_recorded_in_separate_periods_without_erasing_person_identity():
    validated = []
    for period, household in [("before", "H:old"), ("after", "H:new")]:
        declaration = _protocol()
        declaration["time_scope"]["scope_id"] = period
        bundle = _bundle({period: [("P:1", household, "F:1")]})
        rows = gp.validate_bundle(bundle, gp.GroupProtocolV2(declaration))
        validated.append(rows[0].level_ids)
    assert validated[0][1] == validated[1][1] == "P:1"
    assert validated[0][2] != validated[1][2]
    # Separate declarations make two structural checks possible. They neither
    # verify the move nor authorize an independent-person comparison.


def test_structural_v2_acceptance_keeps_source_episode_role_person_reuse_visible():
    bundle = _bundle({"train": [("P:1", "H:1", "F:1")], "test": [("P:1", "H:1", "F:1")]})
    rows = gp.validate_bundle(bundle, gp.GroupProtocolV2(_protocol()))
    by_source = {row.partition: row for row in rows}
    assert by_source["train"].source_id != by_source["test"].source_id
    assert by_source["train"].level_ids[1] == by_source["test"].level_ids[1] == "P:1"
    # Manual prepare-output fixture: same source entity appears in two episodes
    # and roles. This is an oracle, not a new prepare diagnostics implementation.
    appearances = [
        {
            "source": "train",
            "episode": "fit-0",
            "role": "fit",
            "person": by_source["train"].level_ids[1],
        },
        {
            "source": "test",
            "episode": "confirm-0",
            "role": "confirmation",
            "person": by_source["test"].level_ids[1],
        },
    ]
    assert len({x["source"] for x in appearances}) == 2
    assert len({x["episode"] for x in appearances}) == 2
    assert len({x["role"] for x in appearances}) == 2
    assert {x["person"] for x in appearances} == {"P:1"}


def test_person_disjoint_rosters_can_still_share_household_and_facility():
    bundle = _bundle({"train": [("P:1", "H:1", "F:1")], "test": [("P:2", "H:1", "F:1")]})
    rows = gp.validate_bundle(bundle, gp.GroupProtocolV2(_protocol()))
    a, b = rows
    assert a.level_ids[1] != b.level_ids[1]
    assert a.level_ids[2:] == b.level_ids[2:] == ("H:1", "F:1")


def test_dedup_correspondence_keeps_record_and_declared_person_support_distinct(tmp_path):
    original = [("P1", 10), ("P1", 10), ("P1", 20), ("P2", 10)]
    bundle = _csv(tmp_path, original, [("P3", 10)])
    profile = bundle.custody["profiles"]["train"]
    assert profile == {
        "raw_rows": 4,
        "retained_rows": 3,
        "removed_within_group_exact_records": 1,
        "original_source_positions": [0, 2, 3],
    }
    assert bundle.partitions["train"]["x"].tolist() == [10, 20, 10]
    assert bundle.group_ids["train"] == ["P1", "P1", "P2"]
    assert len({row[0] for row in original}) == len(set(bundle.group_ids["train"])) == 2
    assert bundle.custody["physical_people_identity_verified"] is False
    assert len(bundle.source_ids["train"]) == len(set(bundle.source_ids["train"])) == 3
    assert bundle.custody["deduplication"] == "same_declared_group_and_complete_record"


def test_source_record_reuse_rejects_even_when_people_are_declared_different():
    bundle = _bundle({"train": [("P:1", "H:1", "F:1")], "test": [("P:2", "H:1", "F:1")]})
    bundle.source_ids["test"][0] = bundle.source_ids["train"][0]
    with pytest.raises(gp.GroupProtocolError, match="source record identity reused"):
        gp.validate_bundle(bundle, gp.GroupProtocolV2(_protocol()))


def test_unknown_reason_is_required_and_card_objects_remain_unmodified():
    declaration = _protocol()
    before = copy.deepcopy(declaration)
    gp.GroupProtocolV2(declaration)
    assert declaration == before
    declaration["identity_scope"]["reason"] = " "
    with pytest.raises(gp.GroupProtocolError, match="reason required for unknown"):
        gp.GroupProtocolV2(declaration)


@pytest.mark.parametrize("edge_type", ["temporal_parent", "merge_relation", "split_relation"])
def test_temporal_merge_split_relations_are_not_silently_converted_to_tree(edge_type):
    declaration = _protocol()
    declaration["parent_edges"][1]["edge_type"] = edge_type
    with pytest.raises(gp.GroupProtocolError) as caught:
        gp.GroupProtocolV2(declaration)
    assert caught.value.code == "unsupported_relationship"


def test_equal_raw_values_at_different_entity_levels_do_not_collapse_level_identity():
    bundle = _bundle({"train": [("7", "7", "7")]})
    rows = gp.validate_bundle(bundle, gp.GroupProtocolV2(_protocol()))
    assert rows[0].level_ids[1:] == ("7", "7", "7")
    assert gp.GroupProtocolV2(_protocol()).levels == ("record", "person", "household", "facility")


def test_empty_v2_partition_is_rejected_not_counted_as_verified_zero_people():
    bundle = _bundle({"train": []})
    with pytest.raises(gp.GroupProtocolError, match="partition is empty"):
        gp.validate_bundle(bundle, gp.GroupProtocolV2(_protocol()))


def test_empty_grouped_csv_partition_does_not_fall_back_to_another_source(tmp_path):
    with pytest.raises(InputContractError) as caught:
        _csv(tmp_path, [], [("P3", 10)])
    assert caught.value.details["status"] == "input_incompatible"
    assert caught.value.details["observed"]["rows"] == 0


# M03-W01 opt-in identity adapters. The M03-W02 fixtures above remain unchanged.


def _policy(transforms=None):
    return groups.IdentityPolicyV2(
        {
            "schema_version": groups.IDENTITY_VERSION,
            "namespace": "fixture-issuer",
            "scope_id": "unverified-owner-scope",
            "transforms": transforms or [],
        }
    )


def _flat(ids):
    return DatasetBundle(
        TableSchema(("x",), ("x",), ()),
        {p: pd.DataFrame({"x": [1.0] * len(v)}) for p, v in ids.items()},
        {p: [f"{p}-r{i}" for i in range(len(v))] for p, v in ids.items()},
        {
            "group_identity_scope": "unverified-owner-scope",
            "physical_people_identity_verified": False,
        },
        group_ids=ids,
        group_unit="person",
    )


def _approval(raw, policy, source=None):
    try:
        groups.canonicalize_identity_maps_v2(raw, policy)
    except groups.IdentityV2Error as error:
        collisions = error.collisions
    else:
        collisions = []
    return json.dumps(
        {
            "schema_version": "shadow-zoo-identity-crosswalk-v2",
            "raw_sha256": groups._identity_hash(raw),
            "source_sha256": source or groups._identity_hash(raw),
            "policy_sha256": policy.sha256,
            "namespace": policy.as_dict()["namespace"],
            "scope_id": policy.as_dict()["scope_id"],
            "approved_collisions": collisions,
            "approver": "fixture owner declaration",
            "reason": "synthetic alias fixture",
        },
        ensure_ascii=False,
    ).encode()


@pytest.mark.parametrize("bad", ["", " ", "\t\n", None, float("nan"), 1, True])
def test_opt_in_custom_rejects_empty_blank_and_nonstring_ids(bad):
    with pytest.raises(groups.IdentityV2Error, match="nonblank"):
        groups.canonicalize_group_bundle_v2(_flat({"train": [bad]}), _policy())


@pytest.mark.parametrize("bad", ["", " ", "\t", None])
def test_opt_in_csv_rejects_missing_blank_ids(tmp_path, bad):
    paths = {}
    for split, identity in [("train", bad), ("test", "P2")]:
        path = tmp_path / f"{split}.csv"
        pd.DataFrame({"person": [identity], "x": [1]}).to_csv(path, index=False)
        paths[split] = str(path)
    with pytest.raises(ValueError):
        datasets.load_grouped_csv_v2(
            {
                "partitions": paths,
                "schema": {"columns": ["x"], "numeric": ["x"], "categorical": []},
                "group_column": "person",
                "group_unit": "person",
                "group_identity_scope": "unverified-owner-scope",
                "identity_policy": _policy().as_dict(),
            }
        )


def test_exact_opt_in_keeps_case_unicode_raw_and_v1_hashes():
    original = _flat({"train": ["P01", "p01", "é", "e\u0301", "P01 "]})
    before = copy.deepcopy(original)
    canonical = groups.canonicalize_group_bundle_v2(original, _policy())
    assert canonical.group_ids == before.group_ids
    assert canonical.source_ids == before.source_ids
    assert canonical.partitions["train"].equals(before.partitions["train"])
    assert original.custody == before.custody
    assert "identity_v2" not in original.custody
    receipt = canonical.custody["identity_v2"]
    assert receipt["raw_ids"] == {"train": {"group": before.group_ids["train"]}}
    assert receipt["collision_count"] == 0
    assert receipt["crosswalk_sha256"] is None
    assert receipt["physical_people_identity_verified"] is False


@pytest.mark.parametrize(
    "transforms,raw,target",
    [
        (["strip"], ["P01", "P01 "], "P01"),
        (["casefold"], ["P01", "p01"], "p01"),
        (["NFC"], ["é", "e\u0301"], "é"),
        (["NFD"], ["é", "e\u0301"], "e\u0301"),
        (["NFKC"], ["Ａ", "A"], "A"),
        (["NFKD"], ["Ａ", "A"], "A"),
        (["strip", "casefold", "NFC"], ["É ", "e\u0301"], "é"),
    ],
)
def test_every_transform_requires_actual_source_bound_collision_approval(
    transforms, raw, target
):
    policy = _policy(transforms)
    maps = {"train": {"group": raw}}
    with pytest.raises(groups.IdentityV2Error) as caught:
        groups.canonicalize_identity_maps_v2(maps, policy)
    assert caught.value.code == "unapproved_collision"
    assert caught.value.collisions == [
        {"level": "group", "canonical": target, "raw_ids": sorted(raw)}
    ]
    actual = _approval(maps, policy)
    canonical, receipt = groups.canonicalize_identity_maps_v2(
        maps, policy, crosswalk=actual
    )
    assert canonical["train"]["group"] == [target, target]
    assert receipt["crosswalk_sha256"] == hashlib.sha256(actual).hexdigest()
    assert receipt["collision_count"] == 1
    groups.verify_identity_custody_v2(canonical, receipt, policy)
    assert receipt["physical_people_identity_verified"] is False


@pytest.mark.parametrize(
    "field",
    [
        "raw_sha256",
        "policy_sha256",
        "namespace",
        "scope_id",
        "approved_collisions",
        "approver",
        "reason",
        "schema_version",
    ],
)
def test_crosswalk_rejects_stale_wrong_scope_or_incomplete_approval(field):
    policy = _policy(["strip"])
    maps = {"train": {"group": ["P", "P "]}}
    approval = json.loads(_approval(maps, policy))
    approval[field] = [] if field == "approved_collisions" else ""
    with pytest.raises(groups.IdentityV2Error, match="approval"):
        groups.canonicalize_identity_maps_v2(
            maps, policy, crosswalk=json.dumps(approval).encode()
        )


@pytest.mark.parametrize(
    "value",
    [{}, "hash-only", b'{"schema_version":1,"schema_version":2}', b"null", b"\xff"],
)
def test_crosswalk_requires_actual_unambiguous_json_object_bytes(value):
    with pytest.raises(groups.IdentityV2Error):
        groups.canonicalize_identity_maps_v2(
            {"train": {"group": ["P"]}}, _policy(), crosswalk=value
        )


def test_approved_alias_merge_cannot_cross_flat_source_partitions():
    bundle = _flat({"train": ["P"], "test": ["P "]})
    policy = _policy(["strip"])
    maps = {p: {"group": v} for p, v in bundle.group_ids.items()}
    with pytest.raises(ValueError, match="crosses source partitions"):
        groups.canonicalize_group_bundle_v2(
            bundle,
            policy,
            crosswalk=_approval(
                maps, policy, groups.identity_source_hash_v2(bundle, maps)
            ),
        )


def test_approved_flat_merge_preserves_distinct_visible_records_and_source_hashes():
    bundle = _flat({"train": ["P", "P ", "OTHER"]})
    policy = _policy(["strip"])
    result = groups.canonicalize_group_bundle_v2(
        bundle,
        policy,
        crosswalk=_approval(
            {"train": {"group": bundle.group_ids["train"]}},
            policy,
            groups.identity_source_hash_v2(
                bundle, {"train": {"group": bundle.group_ids["train"]}}
            ),
        ),
    )
    assert result.group_ids["train"] == ["P", "P", "OTHER"]
    assert len(result.partitions["train"]) == 3
    assert result.source_ids == bundle.source_ids


@pytest.mark.parametrize(
    "field",
    [
        "raw_sha256",
        "canonical_sha256",
        "policy_sha256",
        "crosswalk_sha256",
        "collision_count",
        "independence_scope",
        "physical_people_identity_verified",
    ],
)
def test_flat_validation_rechecks_custody_instead_of_trusting_hash_labels(field):
    result = groups.canonicalize_group_bundle_v2(_flat({"train": ["P"]}), _policy())
    result.custody["identity_v2"][field] = "tampered"
    with pytest.raises(groups.IdentityV2Error, match="binding"):
        groups.validate_groups(result, True)


def _canonical_protocol(transforms):
    value = _protocol()
    value["identity_scope"]["canonicalization"] = _policy(transforms).as_dict()
    return gp.GroupProtocolV2(value)


def test_hierarchical_adapter_binds_raw_and_canonical_maps_without_modifying_original():
    bundle = _bundle({"train": [("P ", "H ", "F ")]})
    original = copy.deepcopy(bundle)
    protocol = _canonical_protocol(["strip"])
    result = gp.canonicalize_bundle_v2(bundle, protocol)
    assert result.level_ids["train"]["person"] == ["P"]
    assert gp.validate_bundle(result, protocol)[0].level_ids[1:] == ("P", "H", "F")
    assert bundle.level_ids == original.level_ids
    assert bundle.source_ids == original.source_ids
    assert result.custody["identity_v2"]["raw_ids"] == original.level_ids
    assert not result.custody["physical_people_identity_verified"]
    result.level_ids["train"]["person"][0] = "different"
    with pytest.raises(groups.IdentityV2Error, match="binding"):
        gp.validate_bundle(result, protocol)


def test_hierarchical_opt_in_requires_custody_not_just_policy_declaration():
    with pytest.raises(groups.IdentityV2Error, match="custody"):
        gp.validate_bundle(
            _bundle({"train": [("P", "H", "F")]}), _canonical_protocol([])
        )


def test_canonical_aliases_recheck_parent_ancestry_after_approval():
    bundle = _bundle({"train": [("P", "H1", "F"), ("P ", "H2", "F")]})
    policy = _policy(["strip"])
    with pytest.raises(gp.GroupProtocolError, match="conflicting parents"):
        gp.canonicalize_bundle_v2(
            bundle,
            _canonical_protocol(["strip"]),
            crosswalk=_approval(
                bundle.level_ids,
                policy,
                gp.identity_source_binding_v2(bundle, _canonical_protocol(["strip"])),
            ),
        )


def test_canonical_levels_remain_separate_and_permitted_ancestor_sharing_survives():
    bundle = _bundle({"train": [("7 ", "7 ", "7 ")], "test": [("8 ", "7 ", "7 ")]})
    result = gp.canonicalize_bundle_v2(bundle, _canonical_protocol(["strip"]))
    rows = gp.validate_bundle(result, _canonical_protocol(["strip"]))
    assert rows[0].level_ids[1:] == ("8", "7", "7") or rows[1].level_ids[1:] == (
        "8",
        "7",
        "7",
    )
    assert len(rows) == 2


@pytest.mark.parametrize(
    "transforms", [["unknown"], ["strip", "strip"], ["NFC", "NFD"], "strip", [1]]
)
def test_unsupported_or_ambiguous_transform_policy_rejected(transforms):
    value = _policy().as_dict()
    value["transforms"] = transforms
    with pytest.raises(groups.IdentityV2Error):
        groups.IdentityPolicyV2(value)


def test_policy_snapshot_immutable_and_scope_bound_to_group_protocol():
    value = _policy(["strip"]).as_dict()
    policy = groups.IdentityPolicyV2(value)
    value["transforms"].append("casefold")
    assert policy.as_dict()["transforms"] == ["strip"]
    declaration = _protocol()
    value = policy.as_dict()
    value["scope_id"] = "wrong"
    declaration["identity_scope"]["canonicalization"] = value
    with pytest.raises(gp.GroupProtocolError, match="namespace/scope"):
        gp.GroupProtocolV2(declaration)


def test_v1_custom_blank_behavior_is_preserved_outside_opt_in():
    legacy = _flat({"train": [" "]})
    groups.validate_groups(legacy, True)
    assert legacy.group_ids["train"] == [" "]
    assert "identity_v2" not in legacy.custody


def test_csv_exact_opt_in_preserves_legacy_raw_hashes_and_visible_records(tmp_path):
    paths = {}
    for split, ids in [("train", ["P01", "p01", "P01 "]), ("test", ["OTHER"])]:
        path = tmp_path / f"{split}.csv"
        pd.DataFrame({"person": ids, "x": [1] * len(ids)}).to_csv(path, index=False)
        paths[split] = str(path)
    parameters = {
        "partitions": paths,
        "schema": {"columns": ["x"], "numeric": ["x"], "categorical": []},
        "group_column": "person",
        "group_unit": "person",
        "group_identity_scope": "unverified-owner-scope",
    }
    legacy = datasets.load_grouped_csv(parameters)
    result = datasets.load_grouped_csv_v2(
        {**parameters, "identity_policy": _policy().as_dict()}
    )
    assert result.group_ids == legacy.group_ids
    assert result.source_ids == legacy.source_ids
    assert result.source_files == legacy.source_files
    for partition in legacy.partitions:
        assert result.partitions[partition].equals(legacy.partitions[partition])
        assert datasets.record_hashes(
            result.partitions[partition], result.schema
        ) == datasets.record_hashes(legacy.partitions[partition], legacy.schema)
    assert {
        k: v for k, v in result.custody.items() if k != "identity_v2"
    } == legacy.custody


def test_csv_strip_collision_is_rejected_then_approved_without_losing_rows(tmp_path):
    paths = {}
    for split, ids in [("train", ["P", "P "]), ("test", ["OTHER"])]:
        path = tmp_path / f"{split}.csv"
        pd.DataFrame({"person": ids, "x": [1] * len(ids)}).to_csv(path, index=False)
        paths[split] = str(path)
    policy = _policy(["strip"])
    parameters = {
        "partitions": paths,
        "schema": {"columns": ["x"], "numeric": ["x"], "categorical": []},
        "group_column": "person",
        "group_unit": "person",
        "group_identity_scope": "unverified-owner-scope",
        "identity_policy": policy.as_dict(),
    }
    with pytest.raises(groups.IdentityV2Error, match="unapproved_collision"):
        datasets.load_grouped_csv_v2(parameters)
    raw = {"train": {"group": ["P", "P "]}, "test": {"group": ["OTHER"]}}
    result = datasets.load_grouped_csv_v2(
        {
            **parameters,
            "identity_crosswalk": _approval(
                raw,
                policy,
                groups.identity_source_hash_v2(
                    datasets.load_grouped_csv(
                        {k: v for k, v in parameters.items() if k != "identity_policy"}
                    ),
                    raw,
                ),
            ),
        }
    )
    assert result.group_ids["train"] == ["P", "P"]
    assert len(result.partitions["train"]) == 2


def test_canonical_role_scope_does_not_allow_approved_aliases_to_separate_person():
    bundle = _bundle({"train": [("P", "H", "F")], "test": [("P ", "H", "F")]})
    policy = _policy(["strip"])
    protocol = _canonical_protocol(["strip"])
    result = gp.canonicalize_bundle_v2(
        bundle,
        protocol,
        crosswalk=_approval(
            bundle.level_ids,
            policy,
            gp.identity_source_binding_v2(bundle, _canonical_protocol(["strip"])),
        ),
    )
    slots = [
        {
            "role": "fit",
            "fold": 0,
            "arm": "member",
            "partition": "train",
            "requested": 1,
        },
        {
            "role": "confirmation",
            "fold": 0,
            "arm": "control",
            "partition": "test",
            "requested": 1,
        },
    ]
    with pytest.raises(gp.GroupProtocolError) as caught:
        gp.allocate(result, protocol, slots, seed=1, max_states=100)
    assert caught.value.code == "budget_unsatisfied"


def test_distinct_canonical_people_with_shared_household_can_allocate_when_person_is_split_unit():
    bundle = _bundle({"train": [("P1 ", "H ", "F ")], "test": [("P2 ", "H ", "F ")]})
    protocol = _canonical_protocol(["strip"])
    result = gp.canonicalize_bundle_v2(bundle, protocol)
    slots = [
        {
            "role": "fit",
            "fold": 0,
            "arm": "member",
            "partition": "train",
            "requested": 1,
        },
        {
            "role": "confirmation",
            "fold": 0,
            "arm": "control",
            "partition": "test",
            "requested": 1,
        },
    ]
    assignment = gp.allocate(result, protocol, slots, seed=1, max_states=100)
    gp.validate_assignment(assignment, result, protocol, slots)
    assert [slot["achieved"] for slot in assignment["slots"]] == [1, 1]


def test_record_canonical_collision_cannot_merge_distinct_source_records_even_with_approval():
    bundle = _bundle({"train": [("P1", "H", "F"), ("P2", "H", "F")]})
    bundle.source_ids["train"] = ["r1", "r1 "]
    bundle.level_ids["train"]["record"] = ["r1", "r1 "]
    policy = _policy(["strip"])
    with pytest.raises(gp.GroupProtocolError, match="source record identity reused"):
        gp.canonicalize_bundle_v2(
            bundle,
            _canonical_protocol(["strip"]),
            crosswalk=_approval(
                bundle.level_ids,
                policy,
                gp.identity_source_binding_v2(bundle, _canonical_protocol(["strip"])),
            ),
        )


@pytest.mark.parametrize(
    "field", ["visible_values", "source_ids", "loaded_source_hashes"]
)
def test_source_bound_approval_cannot_be_reused_for_another_flat_dataset(field):
    bundle = _flat({"train": ["P", "P "]})
    maps = {"train": {"group": bundle.group_ids["train"]}}
    policy = _policy(["strip"])
    approval = _approval(maps, policy, groups.identity_source_hash_v2(bundle, maps))
    changed = copy.deepcopy(bundle)
    if field == "visible_values":
        changed.partitions["train"].loc[0, "x"] = 99.0
    elif field == "source_ids":
        changed.source_ids["train"][0] = "other-source-row"
    else:
        changed.custody["loaded_source_hashes"] = {"source.csv": "a" * 64}
    with pytest.raises(groups.IdentityV2Error, match="approval"):
        groups.canonicalize_group_bundle_v2(changed, policy, crosswalk=approval)


def test_revalidation_binds_actual_hierarchical_visible_values_to_source():
    bundle = _bundle({"train": [("P ", "H ", "F ")]})
    protocol = _canonical_protocol(["strip"])
    canonical = gp.canonicalize_bundle_v2(bundle, protocol)
    canonical.partitions["train"].loc[0, "x"] = 999.0
    with pytest.raises(groups.IdentityV2Error, match="binding"):
        gp.validate_bundle(canonical, protocol)


def test_crosswalk_from_different_namespace_is_rejected_even_for_equal_raw_labels():
    maps = {"train": {"group": ["P", "P "]}}
    original = _policy(["strip"])
    other = original.as_dict()
    other["namespace"] = "other-issuer"
    with pytest.raises(groups.IdentityV2Error, match="approval"):
        groups.canonicalize_identity_maps_v2(
            maps, groups.IdentityPolicyV2(other), crosswalk=_approval(maps, original)
        )


@pytest.mark.parametrize("change", ["person_namespace", "time_scope", "split_scope"])
def test_hierarchical_custody_binds_level_namespaces_time_and_game_scope(change):
    protocol = _canonical_protocol(["strip"])
    canonical = gp.canonicalize_bundle_v2(
        _bundle({"train": [("P ", "H ", "F ")]}), protocol
    )
    value = protocol.as_dict()
    if change == "person_namespace":
        value["level_namespaces"]["person"] = "another-issuer-person"
    elif change == "time_scope":
        value["time_scope"]["scope_id"] = "different-period"
    else:
        value["game_signature"]["split_scope"] = "within_role"
    with pytest.raises(groups.IdentityV2Error, match="binding"):
        gp.validate_bundle(canonical, gp.GroupProtocolV2(value))


def test_transform_order_remains_explicit_when_unicode_and_casefold_do_not_commute():
    assert _policy(["casefold", "NFKC"]).canonical("ϒ") == "Υ"
    assert _policy(["NFKC", "casefold"]).canonical("ϒ") == "υ"


@pytest.mark.parametrize(
    "field", ["group_unit", "group_identity_scope", "physical_people_identity_verified"]
)
def test_flat_canonical_revalidation_refuses_outer_identity_semantics_tampering(field):
    result = groups.canonicalize_group_bundle_v2(_flat({"train": ["P"]}), _policy())
    if field == "group_unit":
        result.group_unit = "household"
    elif field == "group_identity_scope":
        result.custody[field] = "another-period"
    else:
        result.custody[field] = True
    with pytest.raises(groups.IdentityV2Error):
        groups.validate_groups(result, True)


def test_flat_crosswalk_source_binding_prevents_replay_for_different_entity_unit():
    bundle = _flat({"train": ["P", "P "]})
    maps = {"train": {"group": bundle.group_ids["train"]}}
    policy = _policy(["strip"])
    approval = _approval(maps, policy, groups.identity_source_hash_v2(bundle, maps))
    bundle.group_unit = "household"
    with pytest.raises(groups.IdentityV2Error, match="approval"):
        groups.canonicalize_group_bundle_v2(bundle, policy, crosswalk=approval)


def test_hierarchical_canonical_revalidation_refuses_outer_authenticity_tampering():
    protocol = _canonical_protocol(["strip"])
    canonical = gp.canonicalize_bundle_v2(_bundle({"train": [("P ", "H ", "F ")]}), protocol)
    canonical.custody["physical_people_identity_verified"] = True
    with pytest.raises(groups.IdentityV2Error, match="authenticity"):
        gp.validate_bundle(canonical, protocol)


@pytest.mark.parametrize("tamper", ["none", "time_scope", "raw_ids"])
def test_canonical_hierarchy_cannot_downgrade_to_legacy_exact_and_skip_custody(tamper):
    protocol = _canonical_protocol(["strip"])
    canonical = gp.canonicalize_bundle_v2(_bundle({"train": [("P ", "H ", "F ")]}), protocol)
    value = protocol.as_dict()
    value["identity_scope"]["canonicalization"] = "exact"
    if tamper == "time_scope":
        value["time_scope"]["scope_id"] = "different-period"
    elif tamper == "raw_ids":
        canonical.custody["identity_v2"]["raw_ids"]["train"]["person"][0] = "forged-raw"
    with pytest.raises(gp.GroupProtocolError, match="requires its versioned identity policy"):
        gp.validate_bundle(canonical, gp.GroupProtocolV2(value))
