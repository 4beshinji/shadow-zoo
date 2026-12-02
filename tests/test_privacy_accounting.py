"""Handmade evidence/cost oracles; synthetic approvals do not certify a mechanism."""

import copy
import hashlib
import json
import math
from dataclasses import FrozenInstanceError
from decimal import Decimal, localcontext

import pytest

from shadow_zoo.dp_contract import PROTOCOL_VERSION, DPProtocol
from shadow_zoo.methods.common.privacy_accounting import compose_epsilon_delta
from shadow_zoo.privacy_accounting import (
    EVENT_VERSION,
    REVIEW_VERSION,
    STATE_VERSION,
    PrivacyAccountingError,
    PrivacyEvent,
    PrivacyLedger,
    compose_basic,
    compose_parallel,
)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


def save(root, name, value):
    content = value if type(value) is bytes else canonical(value)
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
    return {"path": name, "bytes": len(content), "sha256": hashlib.sha256(content).hexdigest()}


def protocol(root, owner, epsilon, delta, unit):
    d0 = save(root, f"{owner}/D0.json", {"synthetic_persons": [owner + "-one"]})
    d1 = save(root, f"{owner}/D1.json", {"synthetic_persons": [owner + "-one", owner + "-two"]})
    fixed = save(root, "fixed.json", {"public": "fixed synthetic context"})
    definition = save(root, "definition.json", {"event": "fixed synthetic contract"})
    claim = save(root, "claim.txt", b"Synthetic evidence only; not a mathematical DP proof")
    pending = {
        "schema_version": None,
        "artifact": None,
        "evidence_state": "unknown",
        "reason": "synthetic contract; actual owner proof requires trusted review",
    }
    return {
        "schema_version": PROTOCOL_VERSION,
        "game_id": "synthetic-contract",
        "privacy_unit": {"unit": unit, "namespace": "handmade", "identity_scope": "toy"},
        "adjacency": {"kind": "add_remove", "direction": "add"},
        "protected_source_scope": {
            "scope_id": owner,
            "description": "handmade population",
            "D0": d0,
            "D1": d1,
        },
        "public_inputs": {
            side: {
                name: fixed
                for name in (
                    "schema",
                    "background",
                    "query",
                    "preprocessing_state",
                    "hyperparameters",
                )
            }
            for side in ("D0", "D1")
        },
        "joint_transcript": {
            "definition": "all declared outputs and exposed randomness",
            "release_role": "mechanism_output_joint_transcript",
        },
        "rng_contract": {
            "definition": "synthetic interface; actual conditional proof external",
            "seed_visibility": "owner_private",
            "independence_status": "not_evaluated",
        },
        "event": {"role": "event_fixed_before_confirmation", "definition_ref": definition},
        "claim": {
            "kind": "declared_formal_upper_bound",
            "epsilon": epsilon,
            "delta": delta,
            "scope": "conditional-on-history synthetic contract",
            "evidence_refs": [claim],
            "unknown_reasons": [],
        },
        "bindings": {"identity": copy.deepcopy(pending), "provenance": copy.deepcopy(pending)},
    }


def make_event(
    root,
    name,
    epsilon=0.25,
    delta=0,
    *,
    owner="population-a",
    unit="person",
    profile=None,
    case="reviewed",
    exposure="exposed",
):
    p = protocol(root, owner, epsilon, delta, unit)
    profile = (
        {"kind": "epsilon_delta", "epsilon": epsilon, "delta": delta}
        if profile is None
        else profile
    )
    model = save(root, "same-model-payload.json", {"synthetic_dp_parameter": 7})
    state = {
        "schema_version": STATE_VERSION,
        "event_id": name,
        "protocol_sha256": DPProtocol(p).sha256,
        "formal_privacy_guarantee": profile,
        "public_state_refs": [],
        "private_state_refs": [model],
        "retained_raw_state_refs": [],
    }
    evidence = {
        role: save(
            root, f"evidence/{name}-{role}.json", {"synthetic_contract_only": True, "case": case}
        )
        for role in ("owner", "mechanism", "rng")
    }
    return PrivacyEvent(
        {
            "schema_version": EVENT_VERSION,
            "event_id": name,
            "kind": "private_access",
            "owner_scope": owner,
            "protocol": p,
            "fit_parent": None,
            "state_ref": save(root, f"states/{name}.json", state),
            "private_refs": [p["protected_source_scope"]["D0"]],
            "public_refs": [],
            "profile": profile,
            "accountant": {
                "name": "handmade-contract",
                "version": "v1",
                "source_refs": [save(root, "mechanism.py.txt", b"# not an executed mechanism\n")],
            },
            "exposure": {
                "status": exposure,
                "transcript_refs": [model] if exposure == "exposed" else [],
            },
            "evidence": evidence,
        }
    )


def postprocess(root, name, parent, *, case="reviewed"):
    e = parent.as_dict()
    e.update(
        event_id=name,
        kind="postprocessing",
        fit_parent=e["event_id"],
        private_refs=[],
        profile=None,
    )
    e["evidence"] = {
        role: save(
            root, f"evidence/{name}-{role}.json", {"synthetic_contract_only": True, "case": case}
        )
        for role in ("owner", "mechanism", "rng")
    }
    e["exposure"] = {"status": "exposed", "transcript_refs": [save(root, f"{name}.json", [7])]}
    return PrivacyEvent(e)


def test_only_reviewer(content, context, blobs):
    """Trusted synthetic stub; deliberately not a verifier of actual DP."""
    proof = json.loads(content)
    assert proof["synthetic_contract_only"] is True
    assert {k: hashlib.sha256(v).hexdigest() for k, v in blobs.items()} == context[
        "materialized_sha256"
    ]
    role, case = context["review_role"], proof["case"]
    if case == "marginal_only" and role == "mechanism":
        status, reason = "unknown", "marginal_DP_does_not_establish_conditional_joint_DP"
    elif case == "shared_seed_unreviewed" and role in ("rng", "postprocessing"):
        status, reason = "unsupported", "private_seed_or_noise_correlation_not_reviewed"
    elif case in ("intersecting", "partition_noise_reveals_other") and role == "disjoint":
        status, reason = "unsupported", "people_intersect_or_partition_joint_noise_channel_invalid"
    else:
        status, reason = "verified", "synthetic interface approval only"
    return {
        "schema_version": REVIEW_VERSION,
        "role": role,
        "artifact_sha256": hashlib.sha256(content).hexdigest(),
        "context_sha256": hashlib.sha256(canonical(context)).hexdigest(),
        "status": status,
        "claim": context["required_claim"],
        "reason": reason,
    }


# pytest must not collect the trusted stub as a test requiring arbitrary fixtures.
test_only_reviewer.__test__ = False
VERIFIERS = {
    role: test_only_reviewer for role in ("owner", "mechanism", "postprocessing", "rng", "disjoint")
}


def result(root, *events, verifiers=VERIFIERS):
    return compose_basic(PrivacyLedger(tuple(events)), root, verifiers=verifiers)


def disjoint(root, case="reviewed"):
    return save(root, "disjoint.json", {"synthetic_contract_only": True, "case": case})


def test_one_fit_three_samples_counts_one_cost_and_two_fits_count_two(tmp_path):
    first = make_event(tmp_path, "fit-1", 0.25, 0.125)
    samples = [postprocess(tmp_path, f"sample-{i}", first) for i in range(3)]
    one = result(tmp_path, first, *samples)
    assert (one["status"], one["epsilon"], one["delta"]) == ("conditional_bound", 0.25, 0.125)
    assert one["cost_event_ids"] == ["fit-1"]
    assert one["postprocessing_event_ids"] == ["sample-0", "sample-1", "sample-2"]
    second = make_event(tmp_path, "fit-2", 0.5, 0.0625)
    # Even identical model payload hashes do not identify a single private access.
    a = json.loads((tmp_path / first.as_dict()["state_ref"]["path"]).read_bytes())
    b = json.loads((tmp_path / second.as_dict()["state_ref"]["path"]).read_bytes())
    assert a["private_state_refs"] == b["private_state_refs"]
    both = result(tmp_path, first, *samples, second)
    assert (both["epsilon"], both["delta"], both["cost_event_ids"]) == (
        0.75,
        0.1875,
        ["fit-1", "fit-2"],
    )


def test_manifest_immutability_and_append_are_detached_from_callers(tmp_path):
    original = make_event(tmp_path, "first")
    value = original.as_dict()
    captured = PrivacyEvent(value)
    value["protocol"]["privacy_unit"]["unit"] = "mutated"
    assert captured.sha256 == original.sha256
    ledger = PrivacyLedger().append(captured)
    detached = ledger.as_dict()
    detached["events"][0]["event_id"] = "changed"
    assert ledger.as_dict()["events"][0]["event_id"] == "first"
    assert PrivacyLedger().as_dict()["events"] == []
    with pytest.raises(FrozenInstanceError):
        captured._json = b"{}"
    with pytest.raises(PrivacyAccountingError, match="duplicate_event_id"):
        ledger.append(original)


@pytest.mark.parametrize("which", ["missing", "future", "self"])
def test_postprocessing_requires_prior_exact_parent(tmp_path, which):
    first = make_event(tmp_path, "fit")
    child = postprocess(tmp_path, "sample", first).as_dict()
    child["fit_parent"] = {"missing": "absent", "future": "later", "self": "sample"}[which]
    with pytest.raises(PrivacyAccountingError, match="parent_not_prior"):
        PrivacyLedger((first, PrivacyEvent(child)))


@pytest.mark.parametrize("field", ["owner_scope", "protocol", "state_ref"])
def test_parent_substitution_is_rejected(tmp_path, field):
    first, second = make_event(tmp_path, "fit"), make_event(tmp_path, "other", owner="other")
    child = postprocess(tmp_path, "sample", first).as_dict()
    child[field] = second.as_dict()[field]
    with pytest.raises(PrivacyAccountingError, match="postprocessing_parent_differs"):
        PrivacyLedger((first, second, PrivacyEvent(child)))


def test_additional_raw_access_and_private_seed_are_not_postprocessing(tmp_path):
    first = make_event(tmp_path, "fit")
    child = postprocess(tmp_path, "sample", first).as_dict()
    child["private_refs"] = [save(tmp_path, "private-seed.json", {"seed": 123})]
    with pytest.raises(PrivacyAccountingError, match="postprocessing_private_access_or_profile"):
        PrivacyEvent(child)
    correlated = postprocess(tmp_path, "correlated", first, case="shared_seed_unreviewed")
    r = result(tmp_path, first, correlated)
    assert r["status"] == "unsupported" and r["epsilon"] is None and r["delta"] is None


@pytest.mark.parametrize(
    "mutation",
    ["records", "nonformal", "raw_refs", "wrong_event", "wrong_protocol", "wrong_profile"],
)
def test_empirical_nonformal_raw_or_unbound_state_is_not_validated(tmp_path, mutation):
    first = make_event(tmp_path, "fit")
    e = first.as_dict()
    path = e["state_ref"]["path"]
    state = json.loads((tmp_path / path).read_bytes())
    if mutation == "records":
        state = {"records": [[1]], "formal_privacy_guarantee": None}
    elif mutation == "nonformal":
        state["formal_privacy_guarantee"] = None
    elif mutation == "raw_refs":
        state["retained_raw_state_refs"] = e["private_refs"]
    elif mutation == "wrong_event":
        state["event_id"] = "another-fit"
    elif mutation == "wrong_protocol":
        state["protocol_sha256"] = "0" * 64
    else:
        state["formal_privacy_guarantee"]["epsilon"] = 0.5
    e["state_ref"] = save(tmp_path, path, state)
    with pytest.raises(PrivacyAccountingError):
        result(tmp_path, PrivacyEvent(e))


def test_hash_checked_evidence_or_formal_declaration_alone_never_authenticates_dp(tmp_path):
    first = make_event(tmp_path, "fit", 0, 0)
    for hooks in (None, {}, {"owner": test_only_reviewer}):
        r = result(tmp_path, first, verifiers=hooks)
        assert r["status"] == "unknown" and r["epsilon"] is None and r["delta"] is None
    known = result(tmp_path, first)
    assert (known["status"], known["epsilon"], known["delta"]) == ("conditional_bound", 0, 0)


@pytest.mark.parametrize("role", ["owner", "mechanism", "rng"])
def test_missing_required_review_does_not_become_zero(tmp_path, role):
    e = make_event(tmp_path, "fit").as_dict()
    e["evidence"][role] = None
    r = result(tmp_path, PrivacyEvent(e))
    assert r["status"] == "unknown" and r["epsilon"] is None and r["delta"] is None


@pytest.mark.parametrize("kind", ["rdp", "unknown"])
def test_unsupported_or_unknown_profiles_are_preserved_without_conversion(tmp_path, kind):
    profile = {"kind": kind, "description": "unconverted profile"}
    if kind == "rdp":
        profile["profile_ref"] = save(
            tmp_path,
            "rdp.json",
            {"owner_profile_version": "toy-v1", "orders": [2, 4], "epsilon_values": [0.5, 0.25]},
        )
    e = make_event(tmp_path, "fit", profile=profile)
    r = result(tmp_path, e)
    assert r["status"] == ("unsupported" if kind == "rdp" else "unknown")
    assert r["epsilon"] is None and r["delta"] is None


@pytest.mark.parametrize("field", ["owner_scope", "protocol", "exposure"])
def test_unknown_scope_and_exposure_are_not_zero(tmp_path, field):
    e = make_event(tmp_path, "fit").as_dict()
    if field == "exposure":
        e[field] = {"status": "unknown", "transcript_refs": []}
    else:
        e[field] = None
    if field == "protocol":
        state = json.loads((tmp_path / e["state_ref"]["path"]).read_bytes())
        state["protocol_sha256"] = None
        e["state_ref"] = save(tmp_path, e["state_ref"]["path"], state)
    r = result(tmp_path, PrivacyEvent(e))
    assert r["status"] == "unknown" and r["epsilon"] is None and r["delta"] is None


@pytest.mark.parametrize("change", ["owner", "unit", "adjacency", "namespace", "identity_scope"])
def test_basic_rejects_cross_scope_or_heterogeneous_unit(tmp_path, change):
    first = make_event(tmp_path, "first")
    second = make_event(
        tmp_path,
        "second",
        owner="other" if change == "owner" else "population-a",
        unit="record" if change == "unit" else "person",
    ).as_dict()
    if change in ("adjacency", "namespace", "identity_scope"):
        p = second["protocol"]
        if change == "adjacency":
            p["adjacency"] = {"kind": "replace", "direction": "replace"}
        else:
            p["privacy_unit"][change] = "different"
        state = json.loads((tmp_path / second["state_ref"]["path"]).read_bytes())
        state["protocol_sha256"] = DPProtocol(p).sha256
        second["state_ref"] = save(tmp_path, second["state_ref"]["path"], state)
    r = result(tmp_path, first, PrivacyEvent(second))
    assert r["status"] == "unsupported" and r["epsilon"] is None and r["delta"] is None


def test_marginal_zero_dp_outputs_can_jointly_reveal_a_bit_and_are_not_assumed_composable(tmp_path):
    # R and R xor D each have the same uniform marginal for D=0 and D=1.
    joint = {d: [(r, r ^ d) for r in (0, 1)] for d in (0, 1)}
    for coordinate in (0, 1):
        assert sorted(x[coordinate] for x in joint[0]) == sorted(x[coordinate] for x in joint[1])
    assert set(joint[0]).isdisjoint(joint[1])
    first = make_event(tmp_path, "first", 0, 0)
    second = make_event(tmp_path, "second", 0, 0, case="marginal_only")
    r = result(tmp_path, first, second)
    assert r["status"] == "unknown" and r["epsilon"] is None
    assert any("conditional_joint" in why for why in r["reasons"])


def test_fresh_history_and_all_actual_bytes_are_supplied_to_trusted_callbacks(tmp_path):
    first, second = make_event(tmp_path, "first"), make_event(tmp_path, "second")
    seen = []

    def reviewer(content, context, blobs):
        seen.append(
            (context["event"]["event_id"], [e["event_id"] for e in context["prior_events"]])
        )
        assert b"# not an executed mechanism\n" in blobs.values()
        context["event"]["event_id"] = "caller-copy-mutated"
        # Return against the original request; mutating callback context cannot rewrite ledger.
        context["event"]["event_id"] = seen[-1][0]
        return test_only_reviewer(content, context, blobs)

    r = result(tmp_path, first, second, verifiers={k: reviewer for k in VERIFIERS})
    assert r["status"] == "conditional_bound"
    assert seen == [("first", [])] * 3 + [("second", ["first"])] * 3
    assert first.as_dict()["event_id"] == "first"


@pytest.mark.parametrize("bad", ["artifact", "context", "claim", "bool_status", "extra"])
def test_review_answers_must_be_bound_to_actual_evidence_and_context(tmp_path, bad):
    first = make_event(tmp_path, "fit")

    def reviewer(content, context, blobs):
        answer = test_only_reviewer(content, context, blobs)
        if bad == "artifact":
            answer["artifact_sha256"] = "0" * 64
        elif bad == "context":
            answer["context_sha256"] = "0" * 64
        elif bad == "claim":
            answer["claim"] = "individual_marginal_dp_only"
        elif bad == "bool_status":
            answer["status"] = True
        else:
            answer["self_certified"] = True
        return answer

    with pytest.raises(PrivacyAccountingError):
        result(tmp_path, first, verifiers={k: reviewer for k in VERIFIERS})


@pytest.mark.parametrize(
    "artifact", ["state", "model", "source", "evidence", "private", "transcript"]
)
def test_changed_actual_artifact_bytes_reject_before_cost(tmp_path, artifact):
    event = make_event(tmp_path, "fit")
    e = event.as_dict()
    state = json.loads((tmp_path / e["state_ref"]["path"]).read_bytes())
    r = {
        "state": e["state_ref"],
        "model": state["private_state_refs"][0],
        "source": e["accountant"]["source_refs"][0],
        "evidence": e["evidence"]["mechanism"],
        "private": e["private_refs"][0],
        "transcript": e["exposure"]["transcript_refs"][0],
    }[artifact]
    (tmp_path / r["path"]).write_bytes(b"changed")
    with pytest.raises(PrivacyAccountingError, match="reference_bytes_differ"):
        result(tmp_path, event)


def test_duplicate_json_keys_and_symlinked_state_are_rejected(tmp_path):
    event = make_event(tmp_path, "fit")
    e = event.as_dict()
    e["state_ref"] = save(tmp_path, "duplicate.json", b'{"event_id":"a","event_id":"b"}')
    with pytest.raises(PrivacyAccountingError, match="duplicate_json_key"):
        result(tmp_path, PrivacyEvent(e))
    e = event.as_dict()
    original = tmp_path / e["state_ref"]["path"]
    link = tmp_path / "linked.json"
    link.symlink_to(original)
    e["state_ref"]["path"] = "linked.json"
    with pytest.raises(PrivacyAccountingError, match="symlink_reference"):
        result(tmp_path, PrivacyEvent(e))


def test_parallel_sums_within_each_proven_partition_before_taking_max(tmp_path):
    a1 = make_event(tmp_path, "a1", 0.25, 0.125)
    a2 = make_event(tmp_path, "a2", 0.5, 0.125)
    b = make_event(tmp_path, "b", 0.625, 0.375, owner="population-b")
    r = compose_parallel(
        PrivacyLedger((a1, a2, b)),
        tmp_path,
        disjoint_evidence=disjoint(tmp_path),
        verifiers=VERIFIERS,
    )
    assert (r["status"], r["epsilon"], r["delta"]) == ("conditional_bound", 0.75, 0.375)
    assert r["cost_event_ids"] == ["a1", "a2", "b"]


@pytest.mark.parametrize("case", ["missing", "no_hook", "intersecting", "unit_differs"])
def test_parallel_max_requires_actual_disjoint_people_review(tmp_path, case):
    a = make_event(tmp_path, "a")
    b = make_event(
        tmp_path, "b", owner="population-b", unit="record" if case == "unit_differs" else "person"
    )
    hooks = dict(VERIFIERS)
    if case == "no_hook":
        hooks.pop("disjoint")
    proof = None if case == "missing" else disjoint(tmp_path, case)
    r = compose_parallel(PrivacyLedger((a, b)), tmp_path, disjoint_evidence=proof, verifiers=hooks)
    assert r["status"] == ("unsupported" if case in ("intersecting", "unit_differs") else "unknown")
    assert r["epsilon"] is None and r["delta"] is None


def test_empty_ledger_and_unknown_parent_do_not_create_zero_cost(tmp_path):
    empty = result(tmp_path)
    assert empty["status"] == "unknown" and empty["epsilon"] is None
    parent = make_event(tmp_path, "fit", case="marginal_only")
    child = postprocess(tmp_path, "sample", parent)
    r = result(tmp_path, parent, child)
    assert r["epsilon"] is None and "sample:parent_not_validated" in r["reasons"]


def test_private_unexposed_fit_still_counts_and_delta_sum_one_is_vacuous(tmp_path):
    a = make_event(tmp_path, "a", 0.25, 0.5, exposure="private")
    b = make_event(tmp_path, "b", 0.5, 0.5)
    r = result(tmp_path, a, b)
    assert (r["status"], r["epsilon"], r["delta"]) == ("vacuous", 0.75, 1)


@pytest.mark.parametrize(
    "costs",
    [
        [[(0, 0)]],
        [[(0.1, 0.1), (0.2, 0.2)]],
        [[(0.25, 0), (0.5, 0)]],
        [[(5e-324, 5e-324), (5e-324, 0)]],
        [[(1e100, 0), (1e-100, 0)]],
        [[(0.25, 0.125), (0.5, 0.125)], [(0.625, 0.375)]],
        [[(1, 0.75), (2, 0.75)]],
    ],
)
def test_numeric_bounds_match_independent_high_precision_decimal_sums(costs):
    with localcontext() as context:
        context.prec = 1200

        def exact(n):
            return Decimal(n) if type(n) is int else Decimal.from_float(n)

        epsilon = max(sum((exact(e) for e, _ in part), Decimal(0)) for part in costs)
        delta = min(Decimal(1), max(sum((exact(d) for _, d in part), Decimal(0)) for part in costs))
        r = compose_epsilon_delta(costs)
        assert r["status"] in ("conditional_bound", "vacuous")
        for key, target in (("epsilon", epsilon), ("delta", delta)):
            returned = Decimal.from_float(r[key])
            assert returned >= target
            if target != 0:
                assert Decimal.from_float(math.nextafter(r[key], -math.inf)) < target


@pytest.mark.parametrize(
    "costs",
    [
        [],
        [[]],
        [[(True, 0)]],
        [[(-1, 0)]],
        [[(1, -1)]],
        [[(math.inf, 0)]],
        [[(math.nan, 0)]],
        [[(1, 1)]],
        [[(1, True)]],
    ],
)
def test_numeric_invalid_profiles_do_not_return_a_bound(costs):
    with pytest.raises(ValueError):
        compose_epsilon_delta(costs)


@pytest.mark.parametrize(
    "costs", [[[(10**309, 0)]], [[(float.fromhex("0x1.fffffffffffffp+1023"), 0), (5e-324, 0)]]]
)
def test_numerically_unrepresentable_bound_is_unsupported_not_zero(costs):
    r = compose_epsilon_delta(costs)
    assert r == {
        "status": "unsupported",
        "epsilon": None,
        "delta": None,
        "reasons": ["binary64_composition_overflow"],
    }


def test_versioned_ledger_roundtrip_and_version_rejection(tmp_path):
    event = make_event(tmp_path, "first")
    original = PrivacyLedger((event,))
    assert PrivacyLedger.from_dict(original.as_dict()).sha256 == original.sha256
    data = original.as_dict()
    data["schema_version"] = "unrecognized"
    with pytest.raises(PrivacyAccountingError, match="unknown_ledger_version"):
        PrivacyLedger.from_dict(data)


def test_postprocessing_chain_uses_the_same_original_dp_parent_state(tmp_path):
    parent = make_event(tmp_path, "fit", 0.5, 0)
    sample = postprocess(tmp_path, "sample", parent)
    derived = postprocess(tmp_path, "derived", sample)
    r = result(tmp_path, parent, sample, derived)
    assert (r["status"], r["epsilon"], r["delta"], r["cost_event_ids"]) == (
        "conditional_bound",
        0.5,
        0,
        ["fit"],
    )


def test_new_private_access_after_parent_charges_a_new_event(tmp_path):
    parent = make_event(tmp_path, "fit", 0.5, 0)
    second = make_event(tmp_path, "again", 0.25, 0).as_dict()
    second["fit_parent"] = "fit"
    r = result(tmp_path, parent, PrivacyEvent(second))
    assert (r["epsilon"], r["delta"], r["cost_event_ids"]) == (0.75, 0, ["fit", "again"])


def test_protocol_claim_and_state_profile_cannot_disagree(tmp_path):
    e = make_event(tmp_path, "fit").as_dict()
    e["protocol"]["claim"]["epsilon"] = 0.5
    state = json.loads((tmp_path / e["state_ref"]["path"]).read_bytes())
    state["protocol_sha256"] = DPProtocol(e["protocol"]).sha256
    e["state_ref"] = save(tmp_path, e["state_ref"]["path"], state)
    with pytest.raises(PrivacyAccountingError, match="protocol_profile_differs"):
        result(tmp_path, PrivacyEvent(e))


@pytest.mark.parametrize("kind", ["definition", "binding"])
def test_protocol_event_definition_and_binding_artifacts_are_actual_byte_checked(tmp_path, kind):
    e = make_event(tmp_path, "fit").as_dict()
    definition = e["protocol"]["event"]["definition_ref"]
    if kind == "binding":
        definition = save(tmp_path, "provider-binding.json", {"schema_version": "synthetic-v1"})
        e["protocol"]["bindings"]["identity"] = {
            "schema_version": "synthetic-v1",
            "artifact": definition,
            "evidence_state": "declared",
            "reason": "synthetic provider artifact",
        }
        state = json.loads((tmp_path / e["state_ref"]["path"]).read_bytes())
        state["protocol_sha256"] = DPProtocol(e["protocol"]).sha256
        e["state_ref"] = save(tmp_path, e["state_ref"]["path"], state)
    (tmp_path / definition["path"]).write_bytes(b"changed actual protocol artifact")
    with pytest.raises(PrivacyAccountingError, match="reference_bytes_differ"):
        result(tmp_path, PrivacyEvent(e))


def test_same_partition_different_owner_source_scope_is_not_accepted_by_parallel(tmp_path):
    a = make_event(tmp_path, "a")
    b = make_event(tmp_path, "b").as_dict()
    b["protocol"]["protected_source_scope"]["scope_id"] = "another-with-same-owner-label"
    state = json.loads((tmp_path / b["state_ref"]["path"]).read_bytes())
    state["protocol_sha256"] = DPProtocol(b["protocol"]).sha256
    b["state_ref"] = save(tmp_path, b["state_ref"]["path"], state)
    r = compose_parallel(
        PrivacyLedger((a, PrivacyEvent(b))),
        tmp_path,
        disjoint_evidence=disjoint(tmp_path),
        verifiers=VERIFIERS,
    )
    assert r["status"] == "unsupported" and r["epsilon"] is None


@pytest.mark.parametrize(
    "field,value",
    [
        ("epsilon", True),
        ("epsilon", -1),
        ("epsilon", math.inf),
        ("delta", -0.1),
        ("delta", 1),
        ("delta", math.nan),
    ],
)
def test_event_profile_rejects_invalid_native_costs(tmp_path, field, value):
    event = make_event(tmp_path, "fit").as_dict()
    event["profile"][field] = value
    with pytest.raises(PrivacyAccountingError):
        PrivacyEvent(event)


def test_disjoint_people_alone_do_not_establish_parallel_joint_dp_with_shared_noise(tmp_path):
    # Partition A's output is A xor R; another disjoint partition exposes R.
    # Each marginal is0-DP for its own input, but their pair reveals A.
    for private_a in (0, 1):
        assert [((private_a ^ r) ^ r) for r in (0, 1)] == [private_a, private_a]
    a = make_event(tmp_path, "a", 0, 0)
    b = make_event(tmp_path, "b", 0, 0, owner="population-b")
    r = compose_parallel(
        PrivacyLedger((a, b)),
        tmp_path,
        disjoint_evidence=disjoint(tmp_path, "partition_noise_reveals_other"),
        verifiers=VERIFIERS,
    )
    assert r["status"] == "unsupported" and r["epsilon"] is None and r["delta"] is None


def test_delta_rounded_up_to_one_is_vacuous_even_when_exact_sum_is_below_one():
    below_one = math.nextafter(1.0, 0.0)
    r = compose_epsilon_delta([[(0, below_one), (0, 5e-324)]])
    with localcontext() as context:
        context.prec = 1200
        exact_sum = Decimal.from_float(below_one) + Decimal.from_float(5e-324)
        assert exact_sum < Decimal(1)
        assert Decimal.from_float(below_one) < exact_sum
    assert r == {"status": "vacuous", "epsilon": 0.0, "delta": 1.0, "reasons": []}


def test_contract_labels_rounded_delta_one_as_vacuous(tmp_path):
    a = make_event(tmp_path, "a", 0, math.nextafter(1.0, 0.0))
    b = make_event(tmp_path, "b", 0, 5e-324)
    r = result(tmp_path, a, b)
    assert (r["status"], r["epsilon"], r["delta"]) == ("vacuous", 0.0, 1.0)


def test_unsupported_rdp_profile_preserves_and_checks_actual_owner_bytes(tmp_path):
    profile_ref = save(
        tmp_path,
        "rdp-profile.json",
        {"owner_profile_version": "toy-v1", "orders": [2, 4], "epsilon_values": [0.5, 0.25]},
    )
    event = make_event(
        tmp_path,
        "fit",
        profile={
            "kind": "rdp",
            "description": "opaque unconverted profile",
            "profile_ref": profile_ref,
        },
    )
    assert event.as_dict()["profile"]["profile_ref"] == profile_ref
    (tmp_path / profile_ref["path"]).write_bytes(b"changed profile")
    with pytest.raises(PrivacyAccountingError, match="reference_bytes_differ"):
        result(tmp_path, event)
