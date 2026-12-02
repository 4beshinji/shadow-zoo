"""C04 v2 actual lifecycle routing and independent sorted-value/count oracles."""

import copy
import hashlib
import itertools
from pathlib import Path

import numpy as np
import pytest

from shadow_zoo import artifacts as store
from shadow_zoo import calibration_protocol as c
from shadow_zoo import generalization as g
from shadow_zoo import runner
from shadow_zoo.contracts import Adapter
from shadow_zoo.datasets import load_grouped_synthetic
from shadow_zoo.registry import default_registry

SCOPES = [
    ("global", "stop"),
    ("family_known", "stop"),
    ("family_known", "global_fallback"),
    ("visible_group", "stop"),
    ("visible_group", "global_fallback"),
]
UNITS = [
    ("row", "identity", None),
    *[("group", a, r) for a, r in itertools.product(("mean", "max"), ("any", "all"))],
]


def routing_dataset(params):
    """Public invented repeated-record fixture; no physical identity assertion."""
    args = copy.deepcopy(params)
    grouped = args.pop("grouped")
    vary = args.pop("vary_within_group", False)
    bundle = load_grouped_synthetic(args)
    for split, frame in bundle.partitions.items():
        frame["sex"] = [
            "even" if int(x.rsplit("-", 1)[1]) % 2 == 0 else "odd" for x in bundle.group_ids[split]
        ]
        if vary:
            frame["sex"] = ["even" if i % 2 == 0 else "odd" for i in range(len(frame))]
    if not grouped:
        bundle.group_ids = None
        bundle.group_unit = None
    return bundle


def fixture_config(
    tmp_path, scope="visible_group", action="stop", unit="row", score="identity", rare=None
):
    config = store.read_json(Path(__file__).parents[1] / "examples/generalization_mia.json")
    config["schema_version"] = "shadow-zoo-generalization-v2"
    config["protocol"] = (
        "family_known_audit" if scope == "family_known" else "family_unknown_transfer"
    )
    config["member_count"], config["background_count"], config["release_count"] = 12, 4, 16
    config["target_fpr"], config["rare"] = 0.5, {"column": "sex", "equals": "odd"}
    config["features"] = ["full_distance", "numeric_distance"]
    config["direct"] = "numeric_distance"
    config["worlds"] = [config["worlds"][i] for i in (0, 3, 6, 9)]
    for i, world in enumerate(config["worlds"]):
        world.update(
            id=f"w{i}",
            role=("fit", "selection", "calibration", "confirmation")[i],
            population=f"p{i}",
            transfer_axis="new_draw" if i == 3 else "development",
            seed=400 + i,
        )
        world["dataset"] = {
            "adapter": "routing_fixture",
            "params": {
                "seed": 600 + i,
                "schema": world["dataset"]["params"]["schema"],
                "train_groups": 48,
                "test_groups": 48,
                "rows_per_group": 2,
                "grouped": unit == "group",
            },
        }
    column = {
        "visibility": "public",
        "source_role": "visible_query_feature",
        "dtype_and_vocabulary": {
            "type": "string",
            "values": ["even", "odd", "absent"],
            "allow_unknown": True,
            "allow_missing": True,
        },
        "derivation_parents": [],
    }
    evidence = {
        "schema_version": "shadow-zoo-routing-owner-evidence-v1",
        "authority": "invented-fixture-owner",
        "revision": "1",
        "visible_columns": {"sex": column},
        "calibration_nonmembership": True,
        "public_families": {
            w["id"]: {
                "value": "published-generator",
                "dataset_sha256": store.fingerprint(w["dataset"]),
                "generator_sha256": store.fingerprint(config["generators"][w["family"]]),
            }
            for w in config["worlds"]
        },
    }
    path = tmp_path / "owner.json"
    store.publish_json(path, evidence)
    ref = store.reference(path, path.parent)
    aggregation = {
        "score": score,
        "rare": rare,
        "spec_sha256": store.fingerprint(
            {
                "calibration_unit": unit,
                "score": score,
                "rare": rare,
                "tie_rule": "strict_greater_than",
                "stratum": "constant_within_unit",
            }
        ),
    }
    config["calibration"] = {
        "schema_version": c.VERSION,
        "analysis_id": "fixture-c04",
        "scope": scope,
        "policy": "empirical_higher",
        "target_fpr": 0.5,
        "tail_probability": None,
        "confidence": None,
        "routing": {
            "columns": {"sex": column} if scope == "visible_group" else {},
            "strata": [
                {"key": x, "predicate": {"op": "eq", "column": "sex", "value": x}}
                for x in ("even", "odd", "absent")
            ]
            if scope == "visible_group"
            else [],
            "families": ["published-generator", "absent"] if scope == "family_known" else [],
        },
        "mixture": {
            k: {
                "weights": None,
                "unknown_reason": "not inferred from visible query mixture",
                "unit": unit,
                "phase": "precalibration",
                "evidence": [],
            }
            for k in ("calibration", "target")
        },
        "calibration_unit": unit,
        "aggregation": aggregation,
        "unknown_group_action": action,
        "permissions": {
            "owner_evidence": "owner",
            "authority": evidence["authority"],
            "revision": "1",
        },
        "assumptions": [],
        "claim_scope": "empirical_fixed_threshold_diagnostic",
        "source_bindings": [
            {
                "name": "owner",
                "path": str(path.resolve()),
                "sha256": ref["sha256"],
                "bytes": ref["bytes"],
            }
        ],
    }
    registry = default_registry()
    registry.register("dataset", Adapter("routing_fixture", "fixture-1", routing_dataset))
    return config, registry


def literal_units(plan, truth, scores, query):
    # Independent oracle: direct Python grouping/sum/max, no production aggregator/router.
    unit = plan["config"]["calibration"]["calibration_unit"]
    groups = {}
    for i in range(len(scores)):
        groups.setdefault(truth["query_groups"][i] if unit == "group" else i, []).append(i)
    result = []
    for indices in groups.values():
        values = [scores[i] for i in indices]
        aggregation = plan["config"]["calibration"]["aggregation"]
        value = (
            sum(values) / len(values)
            if aggregation["score"] == "mean"
            else max(values)
            if aggregation["score"] == "max"
            else values[0]
        )
        result.append((value, truth["labels"][indices[0]], query[indices[0]]["sex"]))
    return result


@pytest.mark.parametrize("scope,action", SCOPES)
@pytest.mark.parametrize("unit,aggregation,rare", UNITS)
def test_actual_pipeline_all_connected_settings(
    tmp_path, monkeypatch, scope, action, unit, aggregation, rare
):
    config, registry = fixture_config(tmp_path, scope, action, unit, aggregation, rare)
    root = tmp_path / "run"
    original = store.verified_json
    reads = []

    def guarded(directory, reference):
        if reference["path"].endswith("/truth.json"):
            index = int(reference["path"].split("/")[1])
            if index == 2:
                assert (root / "predict-seal.json.anchor.json").is_file()
            if index == 3:
                assert (root / "calibrate-seal.json.anchor.json").is_file()
                assert (root / "confirmation-opening.json.anchor.json").is_file()
            reads.append(index)
        return original(directory, reference)

    monkeypatch.setattr(store, "verified_json", guarded)
    result = g.run_v2(config, root, registry=registry)["result"]
    assert 2 in reads and 3 in reads
    monkeypatch.setattr(store, "verified_json", original)
    plan = runner._read_seal(root, "plan.lock.json")
    predictions = runner._read_seal(root, "predict-seal.json")
    calibration = runner._read_seal(root, "calibrate-seal.json")
    assert result["claim_status"] == "not_established"
    assert not result["calibration_truth_retuning"]
    cal_record = next(r for r in predictions["records"] if r["index"] == 2)
    world = plan["worlds"][2]
    truth = original(root, world["leaves"]["truth"])
    query = original(root, world["leaves"]["query"])
    for arm in g.ARMS:
        values = original(root, cal_record["prediction"])["scores"][arm]
        units = literal_units(plan, truth, values, query)
        pooled = sorted(value for value, label, _ in units if label == 0)
        # alpha=.5: NumPy higher selects ceiling((n-1)/2), independently in integer arithmetic.
        expected = pooled[len(pooled) // 2]
        global_entry = next(
            t for t in calibration["thresholds"] if t["scope_key"] == "global" and t["arm"] == arm
        )
        assert global_entry["threshold"] == expected
        assert global_entry["nonmember_support"] == config["member_count"]
        assert (
            global_entry["policy_result"]["source_sha256"]
            == hashlib.sha256(Path(c.__file__).read_bytes()).hexdigest()
        )
        if scope == "visible_group":
            for name in ("even", "odd"):
                local = sorted(
                    value for value, label, group in units if label == 0 and group == name
                )
                key = "group:" + store.fingerprint(["string", name])
                entry = next(
                    t
                    for t in calibration["thresholds"]
                    if t["scope_key"] == key and t["arm"] == arm
                )
                assert entry["threshold"] == local[len(local) // 2]
        for overall in (x for x in result["overall"] if x["arm"] == arm):
            matching = [
                r for r in result["metrics"] if r["arm"] == arm and r["world"] == overall["world"]
            ]
            for name in ("member", "nonmember"):
                assert overall[name + "_support"] == sum(r[name + "_support"] for r in matching)
                assert overall[name + "_positives"] == sum(r[name + "_positives"] for r in matching)
                assert (
                    overall[name + "_rate"]
                    == overall[name + "_positives"] / overall[name + "_support"]
                )
    before = {p: p.read_bytes() for p in root.rglob("*.json")}
    second = g.run_v2(config, root, registry=registry)
    assert second["result"] == result
    assert all(p.read_bytes() == content for p, content in before.items())


@pytest.mark.parametrize("mode", ["unknown", "empty"])
@pytest.mark.parametrize("action", ["stop", "global_fallback"])
def test_unknown_and_empty_routes_before_truth(tmp_path, monkeypatch, mode, action):
    config, registry = fixture_config(tmp_path, action=action)
    # Authorized public family differs between calibration and confirmation.
    config["calibration"]["scope"] = "family_known"
    config["protocol"] = "family_known_audit"
    config["calibration"]["routing"] = {
        "columns": {},
        "strata": [],
        "families": ["published-generator", "absent"]
        if mode == "empty"
        else ["published-generator"],
    }
    owner_path = Path(config["calibration"]["source_bindings"][0]["path"])
    evidence = store.read_json(owner_path)
    evidence["public_families"]["w3"]["value"] = (
        "absent" if mode == "empty" else "new-public-family"
    )
    owner_path.unlink()
    store.publish_json(owner_path, evidence)
    ref = store.reference(owner_path, owner_path.parent)
    config["calibration"]["source_bindings"][0].update(sha256=ref["sha256"], bytes=ref["bytes"])
    root = tmp_path / "run"
    g.run_v2(config, root, until="calibrate", registry=registry)
    original = store.verified_json
    opened = []

    def guarded(directory, reference):
        if reference["path"] == "worlds/3/truth.json":
            opened.append(True)
        return original(directory, reference)

    monkeypatch.setattr(store, "verified_json", guarded)
    if action == "stop":
        with pytest.raises(c.CalibrationProtocolError, match="routing_support_missing"):
            g.run_v2(config, root, registry=registry)
        assert not opened
        assert not (root / "confirmation-opening.json").exists()
    else:
        report = g.run_v2(config, root, registry=registry)["result"]
        assert opened
        assert all(
            r["fallback_used"] and r["effective_scope"] == "global" for r in report["metrics"]
        )
        assert {r["fallback_reason"] for r in report["metrics"]} == {
            "declared_stratum_zero_nonmember_support"
            if mode == "empty"
            else "authorized_observation_key_absent_from_calibration"
        }
        assert all(r["conditional_claim_status"] == "not_established" for r in report["metrics"])


@pytest.mark.parametrize(
    "mutation,code",
    [
        ("extra", "calibration_fields_differ"),
        ("secret", "column_permission_evidence_differs"),
        ("alias", "forbidden_routing_provenance"),
        ("permission", "permission_evidence_differs"),
        ("overlap", "overlapping_strata"),
        ("unit", "aggregation_spec_hash_differs"),
        ("np", "policy_not_implemented_or_not_audited"),
        ("conformal", "policy_not_implemented_or_not_audited"),
        ("probe", "release_probe_unavailable"),
        ("unknown_family", "unknown_family_cannot_route_known_family"),
        ("targetmix", "confirmation_mixture_forbidden_for_threshold"),
    ],
)
def test_invalid_configuration_refuses_before_generation(tmp_path, monkeypatch, mutation, code):
    config, registry = fixture_config(tmp_path)
    p = config["calibration"]
    if mutation == "extra":
        p["confirmation_truth"] = [0, 1]
    elif mutation == "secret":
        p["routing"]["columns"]["truth_alias"] = p["routing"]["columns"].pop("sex")
    elif mutation == "alias":
        p["routing"]["columns"]["sex"]["derivation_parents"] = [
            {**copy.deepcopy(p["routing"]["columns"]["sex"]), "source_role": "private_person_id"}
        ]
        # Even owner-declared public aliases retain private ancestry restrictions.
        path = Path(p["source_bindings"][0]["path"])
        evidence = store.read_json(path)
        evidence["visible_columns"] = copy.deepcopy(p["routing"]["columns"])
        path.unlink()
        store.publish_json(path, evidence)
        ref = store.reference(path, path.parent)
        p["source_bindings"][0].update(sha256=ref["sha256"], bytes=ref["bytes"])
    elif mutation == "permission":
        p["permissions"]["authority"] = "forged-authority"
    elif mutation == "overlap":
        p["routing"]["strata"][1]["predicate"] = copy.deepcopy(
            p["routing"]["strata"][0]["predicate"]
        )
    elif mutation == "unit":
        p["aggregation"]["spec_sha256"] = "0" * 64
    elif mutation in {"np", "conformal"}:
        p["policy"] = "np_order" if mutation == "np" else "conformal_order"
    elif mutation == "probe":
        p["scope"] = "release_probe"
        p["routing"] = {"columns": {}, "strata": [], "families": []}
    elif mutation == "unknown_family":
        p["scope"] = "family_known"
        p["routing"] = {"columns": {}, "strata": [], "families": ["published-generator"]}
    elif mutation == "targetmix":
        p["mixture"]["target"]["phase"] = "confirmation_truth"
    monkeypatch.setattr(g, "generate", lambda *a, **k: pytest.fail("generation before rejection"))
    with pytest.raises(c.CalibrationProtocolError, match=code):
        g.run_v2(config, tmp_path / "run", registry=registry)
    assert not (tmp_path / "run").exists()


def test_public_predicate_operators_and_typed_keys(tmp_path):
    config, _ = fixture_config(tmp_path)
    p = config["calibration"]
    p["routing"]["strata"] = [
        {
            "key": 1,
            "predicate": {
                "op": "and",
                "args": [
                    {"op": "in", "column": "sex", "values": ["even", "odd"]},
                    {"op": "not", "arg": {"op": "eq", "column": "sex", "value": "odd"}},
                ],
            },
        },
        {
            "key": "1",
            "predicate": {
                "op": "or",
                "args": [
                    {"op": "is_missing", "column": "sex"},
                    {"op": "eq", "column": "sex", "value": "odd"},
                ],
            },
        },
    ]
    c.validate_calibration_protocol(p)
    integer = c.scope_key(p, visible_row={"sex": "even"})
    string = c.scope_key(p, visible_row={"sex": "odd"})
    assert integer != string
    assert string == c.scope_key(p, visible_row={"sex": None})
    assert c.scope_key(p, visible_row={"sex": "new"}) == c.UNKNOWN
    with pytest.raises(c.CalibrationProtocolError, match="visible_routing_columns_differ"):
        c.scope_key(p, visible_row={"sex": "even", "private_population": "p0"})


def test_seal_and_permission_mutations_refuse_resume(tmp_path):
    config, registry = fixture_config(tmp_path)
    root = tmp_path / "run"
    g.run_v2(config, root, until="calibrate", registry=registry)
    before = {p: p.read_bytes() for p in root.rglob("*.json")}
    changed = copy.deepcopy(config)
    changed["calibration"]["analysis_id"] = "new-analysis"
    with pytest.raises(ValueError, match="changed"):
        g.run_v2(changed, root, registry=registry)
    assert all(p.read_bytes() == content for p, content in before.items())
    (root / "predict-seal.json").write_bytes(b"{}\n")
    with pytest.raises(ValueError):
        g.run_v2(config, root, registry=registry)
    assert not (root / "confirmation-opening.json").exists()


def test_unknown_scope_keys_do_not_accept_private_ids(tmp_path):
    config, _ = fixture_config(tmp_path, scope="global")
    p = config["calibration"]
    assert c.scope_key(p) == "global"
    with pytest.raises(c.CalibrationProtocolError, match="global_private_or_extra_routing_input"):
        c.scope_key(p, public_family="private-family-changed")
    with pytest.raises(TypeError):
        c.scope_key(p, population="private-population")


def test_v1_entry_point_refuses_v2_and_v1_body_is_unchanged(tmp_path):
    config, registry = fixture_config(tmp_path)
    with pytest.raises(ValueError, match="fields/version"):
        g.run(config, tmp_path / "v1", registry=registry)


@pytest.mark.parametrize("aggregate,expected", [("mean", 9), ("max", 10)])
def test_group_109_rows_have_ten_calibration_units(tmp_path, aggregate, expected):
    config, _ = fixture_config(tmp_path, scope="global", unit="group", score=aggregate, rare="any")
    truth = {
        "labels": [0] * 109,
        "rare": [False] * 109,
        "query_ids": [str(i) for i in range(109)],
        "query_groups": ["large"] * 100 + [str(i) for i in range(9)],
    }
    values = [1.0] + [0.0] * 99 + [1.0] * 9
    scores, labels, rare, keys, identifiers = c._units(
        {"config": config}, {}, truth, values, ["global"] * 109
    )
    assert len(scores) == len(labels) == len(rare) == len(keys) == len(identifiers) == 10
    assert int((scores > 0.5).sum()) == expected
    assert sum(v > 0.5 for v in values) == 10
    policy = c.evaluate_policy(config["calibration"], scores)
    assert policy.nonmember_support == 10


@pytest.mark.parametrize("bad", ["stratum", "labels"])
def test_group_inconsistent_keys_or_labels_refuse(tmp_path, bad):
    config, _ = fixture_config(tmp_path, unit="group", score="mean", rare="any")
    truth = {
        "labels": [0, 0],
        "rare": [False, False],
        "query_ids": ["r0", "r1"],
        "query_groups": ["u", "u"],
    }
    keys = ["common", "common"]
    if bad == "stratum":
        keys[1] = "rare"
    else:
        truth["labels"][1] = 1
    with pytest.raises(ValueError):
        c._units({"config": config}, {}, truth, [0.0, 1.0], keys)


def test_zero_support_policy_result_remains_missing(tmp_path):
    config, _ = fixture_config(tmp_path)
    result = c.evaluate_policy(config["calibration"], np.array([], float))
    assert result.threshold is None
    assert result.status == "not_evaluated_zero_support"
    assert result.nonmember_support == 0
    assert result.as_dict()["threshold"] is None
    store.json_bytes(result.as_dict())


def test_evidence_parse_uses_checked_single_read(tmp_path, monkeypatch):
    config, _ = fixture_config(tmp_path)
    monkeypatch.setattr(store, "read_json", lambda *a, **k: pytest.fail("unchecked second read"))
    c.validate_calibration_protocol(config["calibration"])


@pytest.mark.parametrize(
    "policy,claim,tail,confidence",
    [
        ("np_order", "class0_exceedance_probability", 0.05, 0.95),
        ("conformal_order", "marginal_nonmember_probability", None, None),
    ],
)
def test_unavailable_policy_keeps_actual_reason(tmp_path, policy, claim, tail, confidence):
    config, _ = fixture_config(tmp_path)
    p = config["calibration"]
    p.update(policy=policy, claim_scope=claim, tail_probability=tail, confidence=confidence)
    with pytest.raises(c.CalibrationProtocolError) as caught:
        c.evaluate_policy(p, np.array([], float))
    assert caught.value.code == "policy_not_implemented_or_not_audited"
    assert caught.value.details["next_condition"]


@pytest.mark.parametrize("target", [0.0, 1.0, float("nan"), 2.0, True])
def test_empty_policy_still_validates_target(tmp_path, target):
    config, _ = fixture_config(tmp_path)
    config["calibration"]["target_fpr"] = target
    with pytest.raises(c.CalibrationProtocolError, match="invalid_target_fpr"):
        c.evaluate_policy(config["calibration"], np.array([], float))


def test_private_evaluator_names_do_not_change_v2_scores_or_keys(tmp_path):
    config, registry = fixture_config(tmp_path, scope="global")
    first = tmp_path / "first"
    g.run_v2(config, first, registry=registry)
    changed = copy.deepcopy(config)
    changed["generators"]["new-private-family"] = changed["generators"].pop("bootstrap")
    for i, world in enumerate(changed["worlds"]):
        world.update(
            id=f"renamed-world-{i}",
            population=f"renamed-population-{i}",
            family="new-private-family",
        )
    second = tmp_path / "second"
    g.run_v2(changed, second, registry=registry)
    before = runner._read_seal(first, "predict-seal.json")
    after = runner._read_seal(second, "predict-seal.json")
    assert [store.verified_json(first, r["prediction"]) for r in before["records"]] == [
        store.verified_json(second, r["prediction"]) for r in after["records"]
    ]
    a = runner._read_seal(first, "calibrate-seal.json")
    b = runner._read_seal(second, "calibrate-seal.json")
    assert a["thresholds"] == b["thresholds"]
    private_world = {
        "id": "private-world",
        "family": "private-family",
        "population": "private-population",
        "source_ids": ["private-source"],
    }
    plan = runner._read_seal(first, "plan.lock.json")
    query = runner._table(
        first, plan["worlds"][3]["leaves"]["query"], g.TableSchema.from_dict(plan["schema"])
    )
    assert c._route_rows(
        config["calibration"], query, plan["routing_owner_evidence"], private_world
    ) == ["global"] * len(query)


@pytest.mark.parametrize(
    "predicate",
    [
        {"op": "eq", "column": "sex", "value": "novel"},
        {"op": "in", "column": "sex", "values": ["novel", "other"]},
        {"op": "not", "arg": {"op": "in", "column": "sex", "values": ["even", "odd", "absent"]}},
    ],
)
def test_overlap_over_legal_unknown_domain_refuses_before_generation(
    tmp_path, monkeypatch, predicate
):
    config, registry = fixture_config(tmp_path)
    config["calibration"]["routing"]["strata"] = [
        {"key": "a", "predicate": copy.deepcopy(predicate)},
        {"key": "b", "predicate": copy.deepcopy(predicate)},
    ]
    monkeypatch.setattr(
        g, "generate", lambda *a, **k: pytest.fail("generation before overlap refusal")
    )
    with pytest.raises(c.CalibrationProtocolError, match="overlapping_strata"):
        g.run_v2(config, tmp_path / "run", registry=registry)
    assert not (tmp_path / "run").exists()


def test_nonoverlapping_unknown_and_residual_classes_remain_legal(tmp_path):
    config, _ = fixture_config(tmp_path)
    protocol = config["calibration"]
    protocol["routing"]["strata"] = [
        {"key": "literal", "predicate": {"op": "eq", "column": "sex", "value": "novel"}},
        {
            "key": "residual",
            "predicate": {
                "op": "not",
                "arg": {
                    "op": "in",
                    "column": "sex",
                    "values": ["novel", "even", "odd", "absent", None],
                },
            },
        },
    ]
    c.validate_calibration_protocol(protocol)
    literal = c.scope_key(protocol, visible_row={"sex": "novel"})
    residual = c.scope_key(protocol, visible_row={"sex": "another-new-value"})
    assert literal != residual
    assert literal != c.UNKNOWN and residual != c.UNKNOWN


@pytest.mark.parametrize(
    "numeric_type,values,literals,expected",
    [
        ("boolean", [True], [True], [True, False]),
        ("integer", [0], [1], [0, 1, 2]),
        ("number", [0], [0.0], [0, 0.0, 1]),
    ],
)
def test_domain_classes_preserve_scalar_types(numeric_type, values, literals, expected):
    domain = c._predicate_domain(
        {"type": numeric_type, "values": values, "allow_unknown": True, "allow_missing": False},
        literals,
    )
    assert [c._token(x) for x in domain] == [c._token(x) for x in expected]


def test_group_stratum_conflict_refuses_before_generation(tmp_path, monkeypatch):
    config, registry = fixture_config(tmp_path, unit="group", score="mean", rare="any")
    for world in config["worlds"]:
        world["dataset"]["params"]["vary_within_group"] = True
    monkeypatch.setattr(
        g, "generate", lambda *a, **k: pytest.fail("generation before unit validation")
    )
    with pytest.raises(c.CalibrationProtocolError, match="stratum_conflicts_within_unit"):
        g.run_v2(config, tmp_path / "run", registry=registry)
    assert not (tmp_path / "run" / "generator_fit-seal.json").exists()


def test_label_free_unit_seal_is_verified_before_confirmation_truth(tmp_path, monkeypatch):
    config, registry = fixture_config(tmp_path, unit="group", score="max", rare="all")
    root = tmp_path / "run"
    g.run_v2(config, root, until="calibrate", registry=registry)
    plan = runner._read_seal(root, "plan.lock.json")
    packet = store.verified_json(root, plan["worlds"][3]["leaves"]["query_units"])
    assert set(packet) == {"schema_version", "calibration_unit", "ids"}
    assert "labels" not in packet and "rare" not in packet
    original = store.verified_json
    reads = []

    def guarded(directory, reference):
        name = reference["path"]
        if name == "worlds/3/query_units.json":
            reads.append("units")
        if name == "worlds/3/truth.json":
            assert "units" in reads
            assert (root / "confirmation-opening.json.anchor.json").is_file()
            reads.append("labels")
        return original(directory, reference)

    monkeypatch.setattr(store, "verified_json", guarded)
    g.run_v2(config, root, registry=registry)
    assert reads.index("units") < reads.index("labels")
    with pytest.raises(c.CalibrationProtocolError, match="truth_query_unit_mapping_differs"):
        c._require_truth_units(config["calibration"], {"query_groups": ["a", "b"]}, ["b", "a"])
