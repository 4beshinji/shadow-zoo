"""Synthetic owner multisets and payload boundaries; no mechanism is fitted."""

import copy
import csv
import hashlib
import importlib
import importlib.util
import io
import json
import math
import os
import sys
import zipfile
from pathlib import Path

import pytest

from shadow_zoo import artifacts
from shadow_zoo import dp_contract as dp

SCHEMA = {"columns": ["x", "label"], "numeric": ["x"], "categorical": ["label"]}
QUERY_SCHEMA = {"columns": ["label"], "numeric": [], "categorical": ["label"]}


def save(root, name, value):
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(artifacts.json_bytes(value))
    return artifacts.reference(path, root)


def table(records, ids, units):
    return {
        "schema_version": dp.OWNER_TABLE_VERSION,
        "schema": copy.deepcopy(SCHEMA),
        "records": records,
        "occurrence_ids": ids,
        "unit_ids": units,
    }


def fixture(
    root, *, operation="add", unit="record", same_unit=False, empty_base=False, degenerate=False
):
    base = (
        []
        if empty_base
        else [{"x": 1, "label": "a"}, {"x": 1, "label": "a"}, {"x": 3, "label": "b"}]
    )
    base_ids = [f"private-base-{i}" for i in range(len(base))]
    base_units = [f"private-base-unit-{i}" for i in range(len(base))]
    old_count, new_count = (1, 1) if unit == "record" else (2, 3)
    old = [{"x": 5, "label": "a"} for _ in range(old_count)] if operation != "add" else []
    new = [{"x": 1, "label": "a"} for _ in range(new_count)] if operation != "remove" else []
    if degenerate:
        new = copy.deepcopy(old)
    old_ids = [f"private-old-{i}" for i in range(len(old))]
    new_ids = [f"private-new-{i}" for i in range(len(new))]
    old_unit = "private-old-unit" if old else None
    new_unit = (old_unit if same_unit else "private-new-unit") if new else None
    bodies = {
        "Dbase": table(base, base_ids, base_units),
        "D0": table(base + old, base_ids + old_ids, base_units + [old_unit] * len(old)),
        "D1": table(base + new, base_ids + new_ids, base_units + [new_unit] * len(new)),
    }
    refs = {name: save(root, f"owner/{name}.json", body) for name, body in bodies.items()}
    universe = {
        side: save(root, f"owner/universe-{side}.json", bodies[side]) for side in ("D0", "D1")
    }
    contributions = {
        "D0": save(root, "owner/old.json", table(old, old_ids, [old_unit] * len(old)))
        if old
        else None,
        "D1": save(root, "owner/new.json", table(new, new_ids, [new_unit] * len(new)))
        if new
        else None,
    }
    values = {
        "schema": SCHEMA,
        "background": {"schema": SCHEMA, "records": [{"x": 9, "label": "b"}]},
        "query": {"schema": QUERY_SCHEMA, "records": [{"label": "a"}]},
        "preprocessing_state": {"mean_x": 2.0},
        "hyperparameters": {"output_records": 4},
    }
    public = {
        role: save(
            root,
            f"public/{role}.json",
            {
                "schema_version": dp.PUBLIC_INPUT_VERSION,
                "role": role,
                "origin": "fixed_public_auxiliary",
                "payload": value,
            },
        )
        for role, value in values.items()
    }
    event = save(
        root,
        "event.json",
        {
            "schema_version": "dp-event-declaration-v1",
            "role": "event_fixed_before_confirmation",
            "definition": "fixed test-only statistic",
        },
    )
    pending = {
        "schema_version": None,
        "artifact": None,
        "evidence_state": "unknown",
        "reason": "provider_validation_pending",
    }
    protocol = {
        "schema_version": dp.PROTOCOL_VERSION,
        "game_id": "test-fixed-pair",
        "privacy_unit": {
            "unit": unit,
            "namespace": "private-test-namespace",
            "identity_scope": "fixture",
        },
        "adjacency": {
            "kind": "replace" if operation == "replace" else "add_remove",
            "direction": operation,
        },
        "protected_source_scope": {
            "scope_id": "fixture-owned-domain",
            "description": "all fixture contributions",
            **universe,
        },
        "public_inputs": {"D0": copy.deepcopy(public), "D1": copy.deepcopy(public)},
        "joint_transcript": {
            "definition": "full declared test-only release",
            "release_role": "mechanism_output_joint_transcript",
        },
        "rng_contract": {
            "definition": "not executed",
            "seed_visibility": "owner_private",
            "independence_status": "not_evaluated",
        },
        "event": {"role": "event_fixed_before_confirmation", "definition_ref": event},
        "claim": {
            "kind": "no_formal_guarantee",
            "epsilon": None,
            "delta": None,
            "evidence_refs": [],
            "scope": "interface fixture",
            "unknown_reasons": ["no_mechanism_execution"],
        },
        "bindings": {"identity": copy.deepcopy(pending), "provenance": copy.deepcopy(pending)},
    }
    pair = {
        "schema_version": dp.PAIR_VERSION,
        "protocol_sha256": dp.DPProtocol(protocol).sha256,
        "owner_inputs": refs,
        "target_units": {"D0": old_unit, "D1": new_unit},
        "contribution_refs": contributions,
    }
    return protocol, pair


def bind(protocol, pair):
    pair["protocol_sha256"] = dp.DPProtocol(protocol).sha256


def read(root, ref):
    return artifacts.read_json(root / ref["path"])


def validate(root, protocol, pair, **kwargs):
    return dp.validate_neighbor_pair(protocol, pair, owner_root=root, **kwargs)


@pytest.mark.parametrize("operation", ["add", "remove", "replace"])
@pytest.mark.parametrize("unit", ["record", "person", "household", "declared_group"])
def test_full_unit_operations_preserve_multiplicity_and_actual_owner_counts(
    tmp_path, operation, unit
):
    protocol, pair = fixture(tmp_path, operation=operation, unit=unit)
    result = validate(tmp_path, protocol, pair)
    diagnostic = result.owner_diagnostic()
    old, new = (1, 1) if unit == "record" else (2, 3)
    old = old if operation != "add" else 0
    new = new if operation != "remove" else 0
    assert diagnostic["record_counts"] == {"Dbase": 3, "D0": 3 + old, "D1": 3 + new}
    assert diagnostic["contribution_counts"] == {"D0": old, "D1": new}
    assert diagnostic["row_multiset_l1_distance"] == old + new
    assert diagnostic["declared_unit_operations"] == 1
    assert not diagnostic["physical_identity_authenticated"]
    assert diagnostic["formal_privacy_guarantee"] is None
    assert diagnostic["mechanism_trials_executed"] == 0
    assert not diagnostic["provider_validation_complete"]
    with pytest.raises(dp.DPContractError, match="external_validation_pending"):
        result.require_execution_ready()


def test_add_of_a_value_already_present_is_not_erased_by_set_comparison(tmp_path):
    protocol, pair = fixture(tmp_path)
    result = validate(tmp_path, protocol, pair)
    assert result.owner_diagnostic()["row_multiset_l1_distance"] == 1
    actual = read(tmp_path, pair["owner_inputs"]["D1"])
    assert sum(row == {"x": 1, "label": "a"} for row in actual["records"]) == 3


def test_all_contribution_replace_can_change_record_count_for_the_same_person(tmp_path):
    protocol, pair = fixture(tmp_path, operation="replace", unit="person", same_unit=True)
    result = validate(tmp_path, protocol, pair)
    assert pair["target_units"]["D0"] == pair["target_units"]["D1"]
    assert result.owner_diagnostic()["contribution_counts"] == {"D0": 2, "D1": 3}


@pytest.mark.parametrize("operation", ["add", "remove", "replace"])
def test_empty_base_is_schema_valid_without_executing_a_generator(tmp_path, operation):
    protocol, pair = fixture(tmp_path, operation=operation, empty_base=True)
    result = validate(tmp_path, protocol, pair)
    assert result.owner_diagnostic()["record_counts"]["Dbase"] == 0


def test_equal_visible_multisets_are_a_recorded_degenerate_pair(tmp_path):
    protocol, pair = fixture(tmp_path, operation="replace", degenerate=True)
    diagnostic = validate(tmp_path, protocol, pair).owner_diagnostic()
    assert diagnostic["degenerate_visible_pair"]
    assert diagnostic["row_multiset_l1_distance"] == 0
    assert diagnostic["declared_unit_operations"] == 1


def test_partial_person_contribution_is_not_accepted_from_an_aligned_subset(tmp_path):
    protocol, pair = fixture(tmp_path, unit="person")
    universe = read(tmp_path, protocol["protected_source_scope"]["D1"])
    universe["records"].append({"x": 10, "label": "c"})
    universe["occurrence_ids"].append("private-extra-target-row")
    universe["unit_ids"].append(pair["target_units"]["D1"])
    protocol["protected_source_scope"]["D1"] = save(tmp_path, "extra-universe.json", universe)
    bind(protocol, pair)
    with pytest.raises(dp.DPContractError, match="partial_target_contribution"):
        validate(tmp_path, protocol, pair)


def test_other_unit_change_is_rejected_before_a_prediction_or_report(tmp_path):
    protocol, pair = fixture(tmp_path)
    body = read(tmp_path, pair["owner_inputs"]["D1"])
    body["records"][0]["x"] = 7
    pair["owner_inputs"]["D1"] = save(tmp_path, "changed-other.json", body)
    catalog = [{"method": "retained-test-candidate", "status": "not_audited"}]
    catalog_before = copy.deepcopy(catalog)
    files_before = {
        str(p): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in tmp_path.rglob("*")
        if p.is_file()
    }
    calls = []
    with pytest.raises(dp.DPContractError):
        valid = validate(tmp_path, protocol, pair)
        calls.append(valid.attack_payload({"records": []}))
    assert calls == [] and catalog == catalog_before
    assert files_before == {
        str(p): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in tmp_path.rglob("*")
        if p.is_file()
    }
    assert not (tmp_path / "predictions").exists()
    assert not (tmp_path / "dp-lower-bound-report.json").exists()


@pytest.mark.parametrize(
    "role", ["background", "query", "schema", "preprocessing_state", "hyperparameters"]
)
def test_actual_fixed_public_bytes_must_agree_across_sides(tmp_path, role):
    protocol, pair = fixture(tmp_path)
    body = read(tmp_path, protocol["public_inputs"]["D1"][role])
    body["payload"] = {"different": True}
    protocol["public_inputs"]["D1"][role] = save(tmp_path, f"changed-{role}.json", body)
    bind(protocol, pair)
    with pytest.raises(dp.DPContractError, match="public_input_differs"):
        validate(tmp_path, protocol, pair)


def test_same_public_bytes_at_distinct_paths_are_still_identical_fixed_inputs(tmp_path):
    protocol, pair = fixture(tmp_path)
    ref = protocol["public_inputs"]["D0"]["query"]
    protocol["public_inputs"]["D1"]["query"] = save(
        tmp_path, "alias-query.json", read(tmp_path, ref)
    )
    bind(protocol, pair)
    validate(tmp_path, protocol, pair)


@pytest.mark.parametrize("origin", ["owner_truth", "hypothesis_label", "private_training_data"])
def test_fixed_bytes_do_not_authorize_an_owner_truth_query(tmp_path, origin):
    protocol, pair = fixture(tmp_path)
    query = read(tmp_path, protocol["public_inputs"]["D0"]["query"])
    query["origin"] = origin
    ref = save(tmp_path, "forbidden-query.json", query)
    for side in ("D0", "D1"):
        protocol["public_inputs"][side]["query"] = ref
    bind(protocol, pair)
    with pytest.raises(dp.DPContractError, match="private_or_hypothesis_input"):
        validate(tmp_path, protocol, pair)


def test_attack_callable_captures_only_public_inputs_including_known_class_label(tmp_path):
    protocol, pair = fixture(tmp_path, operation="replace")
    valid = validate(tmp_path, protocol, pair)
    release = {"records": [{"x": 8, "label": "b"}]}
    calls = []

    def spy(**payload):
        calls.append(payload)
        assert set(payload) == {
            "release",
            "schema",
            "background",
            "query",
            "preprocessing_state",
            "hyperparameters",
        }
        assert payload["query"]["records"] == [{"label": "a"}]
        assert "private-" not in json.dumps(payload)
        assert not {
            "source_ids",
            "unit_ids",
            "target_units",
            "truth",
            "hypothesis",
            "D0",
            "D1",
        } & set(payload)
        return 1

    assert spy(**valid.attack_payload(release)) == 1
    assert len(calls) == 1
    calls[0]["query"]["records"][0]["label"] = "changed"
    calls[0]["release"]["records"][0]["x"] = -1
    assert valid.attack_payload(release)["query"]["records"] == [{"label": "a"}]
    assert release["records"][0]["x"] == 8


@pytest.mark.parametrize("kind", ["protocol", "pair"])
def test_wrapper_immutability_and_exact_fields(tmp_path, kind):
    protocol, pair = fixture(tmp_path)
    value, cls = (protocol, dp.DPProtocol) if kind == "protocol" else (pair, dp.NeighborPair)
    parsed = cls.from_dict(value)
    before = parsed.sha256
    result = parsed.as_dict()
    result["schema_version"] = "changed"
    assert parsed.sha256 == before
    extra = copy.deepcopy(value)
    extra["unexpected"] = True
    with pytest.raises(dp.DPContractError, match="invalid_fields"):
        cls(extra)
    for field in value:
        missing = {k: v for k, v in value.items() if k != field}
        with pytest.raises(dp.DPContractError):
            cls(missing)


@pytest.mark.parametrize("unit", [None, "", "   ", "unknown", "not_established"])
def test_unknown_or_blank_privacy_unit_stops_before_owner_execution(tmp_path, unit):
    protocol, _ = fixture(tmp_path)
    protocol["privacy_unit"]["unit"] = unit
    with pytest.raises(dp.DPContractError):
        dp.DPProtocol(protocol)


@pytest.mark.parametrize("value", [math.nan, math.inf, -math.inf, True, -1])
def test_nonfinite_or_invalid_formal_claim_is_rejected(tmp_path, value):
    protocol, _ = fixture(tmp_path)
    protocol["claim"].update(
        kind="declared_formal_upper_bound",
        epsilon=value,
        delta=0,
        evidence_refs=[protocol["event"]["definition_ref"]],
    )
    with pytest.raises(dp.DPContractError):
        dp.DPProtocol(protocol)


@pytest.mark.parametrize("field", ["records", "occurrence_ids", "unit_ids"])
def test_owner_alignment_and_duplicate_occurrence_conflicts_are_rejected(tmp_path, field):
    protocol, pair = fixture(tmp_path)
    body = read(tmp_path, pair["owner_inputs"]["D1"])
    if field == "records":
        body[field][0]["x"] = math.nan
        path = tmp_path / "invalid-owner.json"
        path.write_text(json.dumps(body))
        pair["owner_inputs"]["D1"] = artifacts.reference(path, tmp_path)
    else:
        body[field] = body[field][:-1]
        pair["owner_inputs"]["D1"] = save(tmp_path, "invalid-owner.json", body)
    with pytest.raises(dp.DPContractError):
        validate(tmp_path, protocol, pair)


def test_duplicate_visible_rows_require_distinct_private_occurrences(tmp_path):
    protocol, pair = fixture(tmp_path)
    body = read(tmp_path, pair["owner_inputs"]["Dbase"])
    body["occurrence_ids"][1] = body["occurrence_ids"][0]
    pair["owner_inputs"]["Dbase"] = save(tmp_path, "reused-occurrence.json", body)
    with pytest.raises(dp.DPContractError, match="source_occurrence_reused"):
        validate(tmp_path, protocol, pair)


def test_changed_owner_bytes_are_not_accepted_via_a_stale_reference(tmp_path):
    protocol, pair = fixture(tmp_path)
    path = tmp_path / pair["owner_inputs"]["D1"]["path"]
    path.write_bytes(path.read_bytes() + b" ")
    with pytest.raises(dp.DPContractError, match="reference_bytes_differ"):
        validate(tmp_path, protocol, pair)


@pytest.mark.parametrize(
    "path", ["../escape.json", "/tmp/escape.json", "a/../escape.json", "a\\b.json", "a//b.json"]
)
def test_unsafe_or_noncanonical_reference_is_rejected(tmp_path, path):
    protocol, pair = fixture(tmp_path)
    pair["owner_inputs"]["D1"]["path"] = path
    with pytest.raises(dp.DPContractError, match="unsafe_reference"):
        dp.NeighborPair(pair)


def test_symlinked_input_is_rejected(tmp_path):
    protocol, pair = fixture(tmp_path)
    original = tmp_path / pair["owner_inputs"]["D1"]["path"]
    alias = tmp_path / "owner-alias.json"
    alias.symlink_to(original)
    pair["owner_inputs"]["D1"]["path"] = "owner-alias.json"
    with pytest.raises(dp.DPContractError, match="symlink_reference"):
        validate(tmp_path, protocol, pair)


def test_duplicate_artifact_json_keys_are_not_silently_overwritten(tmp_path):
    protocol, pair = fixture(tmp_path)
    path = tmp_path / "duplicate-key.json"
    path.write_text('{"schema_version":"ignored","schema_version":"dp-owner-table-v1"}')
    pair["owner_inputs"]["D1"] = artifacts.reference(path, tmp_path)
    with pytest.raises(dp.DPContractError, match="duplicate_json_field"):
        validate(tmp_path, protocol, pair)


def test_provider_reference_bytes_do_not_upgrade_self_declared_evidence(tmp_path):
    protocol, pair = fixture(tmp_path)
    for name in ("identity", "provenance"):
        ref = save(tmp_path, f"test-only-{name}.json", {"schema_version": "test-only-provider-v1"})
        protocol["bindings"][name] = {
            "schema_version": "test-only-provider-v1",
            "artifact": ref,
            "evidence_state": "reference_verified",
            "reason": "test-only bytes",
        }
    bind(protocol, pair)
    valid = validate(tmp_path, protocol, pair)
    for result in valid.owner_diagnostic()["provider_results"].values():
        assert result["reference_verified"] and result["status"] == "unknown"
        assert result["reason"] == "provider_validation_not_performed"
    with pytest.raises(dp.DPContractError, match="external_validation_pending"):
        valid.require_execution_ready()


def test_trusted_binding_hook_is_explicit_and_bound_to_actual_reference(tmp_path):
    protocol, pair = fixture(tmp_path)
    calls = []
    hooks = {}
    for name in ("identity", "provenance"):
        ref = save(
            tmp_path, f"bridge-test-{name}.json", {"schema_version": "test-only-provider-v1"}
        )
        protocol["bindings"][name] = {
            "schema_version": "test-only-provider-v1",
            "artifact": ref,
            "evidence_state": "declared",
            "reason": "test-only bridge fixture",
        }

        def hook(actual, binding, owner_context, provider=name):
            calls.append((provider, actual))
            return {
                "schema_version": dp.PROVIDER_RESULT_VERSION,
                "provider": provider,
                "artifact_sha256": binding["artifact"]["sha256"],
                "validator_source_sha256": "f" * 64,
                "status": "verified",
                "reason": "bridge interface fixture, no real provider approval",
                "evidence_summary": {"scope": "test-only fixture", "physical_identity": "unknown"},
                "owner_binding_sha256": artifacts.fingerprint(owner_context),
            }

        hooks[name] = hook
    bind(protocol, pair)
    valid = validate(tmp_path, protocol, pair, binding_verifiers=hooks)
    assert {name for name, _ in calls} == {"identity", "provenance"}
    valid.require_execution_ready()
    assert not valid.owner_diagnostic()["physical_identity_authenticated"]


def test_provider_schema_and_byte_drift_reject_before_hook(tmp_path):
    protocol, pair = fixture(tmp_path)
    ref = save(tmp_path, "provider.json", {"schema_version": "test-only-actual-v1"})
    protocol["bindings"]["identity"] = {
        "schema_version": "different-version",
        "artifact": ref,
        "evidence_state": "declared",
        "reason": "test-only",
    }
    bind(protocol, pair)
    with pytest.raises(dp.DPContractError, match="provider_schema_differs"):
        validate(
            tmp_path,
            protocol,
            pair,
            binding_verifiers={"identity": lambda *a: pytest.fail("wrong schema")},
        )


def test_extra_changed_unit_is_rejected_even_when_all_rows_are_in_owner_scope(tmp_path):
    protocol, pair = fixture(tmp_path)
    body = read(tmp_path, pair["owner_inputs"]["D1"])
    body["records"].append({"x": 12, "label": "other"})
    body["occurrence_ids"].append("private-other-change")
    body["unit_ids"].append("private-other-unit")
    pair["owner_inputs"]["D1"] = save(tmp_path, "two-unit-arm.json", body)
    protocol["protected_source_scope"]["D1"] = save(tmp_path, "two-unit-scope.json", body)
    bind(protocol, pair)
    with pytest.raises(dp.DPContractError, match="not_declared_neighbor"):
        validate(tmp_path, protocol, pair)


def test_hypothesis_side_label_in_query_is_rejected_even_with_public_origin_declaration(tmp_path):
    protocol, pair = fixture(tmp_path)
    for side, label in (("D0", "H0"), ("D1", "H1")):
        body = read(tmp_path, protocol["public_inputs"][side]["query"])
        body["payload"]["records"] = [{"label": label}]
        protocol["public_inputs"][side]["query"] = save(tmp_path, f"side-query-{side}.json", body)
    bind(protocol, pair)
    with pytest.raises(dp.DPContractError, match="public_input_differs"):
        validate(tmp_path, protocol, pair)


def test_hypothesis_dependent_raw_background_is_not_release_only_postprocessing(tmp_path):
    protocol, pair = fixture(tmp_path)
    for side in ("D0", "D1"):
        body = read(tmp_path, protocol["public_inputs"][side]["background"])
        body["payload"]["records"] = read(tmp_path, pair["owner_inputs"][side])["records"]
        protocol["public_inputs"][side]["background"] = save(
            tmp_path, f"raw-background-{side}.json", body
        )
    bind(protocol, pair)
    with pytest.raises(dp.DPContractError, match="public_input_differs"):
        validate(tmp_path, protocol, pair)


def test_query_column_classification_must_match_the_training_schema(tmp_path):
    protocol, pair = fixture(tmp_path)
    body = read(tmp_path, protocol["public_inputs"]["D0"]["query"])
    body["payload"] = {
        "schema": {"columns": ["label"], "numeric": ["label"], "categorical": []},
        "records": [{"label": 1}],
    }
    ref = save(tmp_path, "reclassified-query.json", body)
    for side in ("D0", "D1"):
        protocol["public_inputs"][side]["query"] = ref
    bind(protocol, pair)
    with pytest.raises(dp.DPContractError, match="public_schema_classification_differs"):
        validate(tmp_path, protocol, pair)


def test_declared_finite_upper_claim_does_not_become_an_authenticated_guarantee(tmp_path):
    protocol, pair = fixture(tmp_path)
    protocol["claim"].update(
        kind="declared_formal_upper_bound",
        epsilon=0.3,
        delta=1e-5,
        evidence_refs=[protocol["event"]["definition_ref"]],
    )
    bind(protocol, pair)
    diagnostic = validate(tmp_path, protocol, pair).owner_diagnostic()
    assert diagnostic["formal_privacy_guarantee"] is None


def test_bad_provider_receipt_cannot_certify_an_unrelated_artifact(tmp_path):
    protocol, pair = fixture(tmp_path)
    ref = save(tmp_path, "bridge-binding.json", {"schema_version": "test-only-provider-v1"})
    protocol["bindings"]["identity"] = {
        "schema_version": "test-only-provider-v1",
        "artifact": ref,
        "evidence_state": "declared",
        "reason": "test only",
    }
    bind(protocol, pair)

    def wrong_binding(actual, binding, owner_context):
        return {
            "schema_version": dp.PROVIDER_RESULT_VERSION,
            "provider": "identity",
            "artifact_sha256": "0" * 64,
            "validator_source_sha256": "f" * 64,
            "status": "verified",
            "reason": "test only",
            "evidence_summary": {"scope": "test-only fixture", "physical_identity": "unknown"},
            "owner_binding_sha256": artifacts.fingerprint(owner_context),
        }

    with pytest.raises(dp.DPContractError, match="provider_result_not_bound"):
        validate(tmp_path, protocol, pair, binding_verifiers={"identity": wrong_binding})


def _real_provenance_provider():
    """Use the real Q08 API, optionally from an explicitly pinned private snapshot."""
    try:
        return importlib.import_module("shadow_zoo.dataset_provenance")
    except ModuleNotFoundError as error:
        if error.name != "shadow_zoo.dataset_provenance":
            raise
    path = os.environ.get("P01_Q08_PROVIDER_SOURCE")
    if path is None:
        pytest.skip("Q08 provider not yet installed; explicit integration snapshot required")
    name = "shadow_zoo._dp_q08_fixture_provider"
    if name not in sys.modules:
        spec = importlib.util.spec_from_file_location(name, Path(path))
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
    return sys.modules[name]


def _csv_bytes(fields, rows):
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=fields, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return stream.getvalue().encode()


def _make_real_csv_bridge(root, *, unit="record"):
    """Execute the recorded CSV/ID-separation helper, preserving every occurrence."""
    provider = _real_provenance_provider()
    protocol, pair = fixture(root, operation="replace", unit=unit)
    by_id = {}
    for side in ("D0", "D1"):
        body = read(root, pair["owner_inputs"][side])
        for row, occurrence, owner in zip(
            body["records"], body["occurrence_ids"], body["unit_ids"]
        ):
            by_id[occurrence] = {"occurrence": occurrence, "unit": owner, **row}
    source_rows = list(by_id.values())
    ids = [row["occurrence"] for row in source_rows]
    member = _csv_bytes(["occurrence", "unit", "x", "label"], source_rows)
    visible = _csv_bytes(
        ["x", "label"], [{k: row[k] for k in ("x", "label")} for row in source_rows]
    )
    archive_stream = io.BytesIO()
    with zipfile.ZipFile(archive_stream, "w") as archive:
        archive.writestr(zipfile.ZipInfo("source.csv", (2026, 10, 19, 0, 0, 0)), member)
    views = {
        name: [ids.index(sid) for sid in read(root, ref)["occurrence_ids"]]
        for name, ref in pair["owner_inputs"].items()
    }
    universes = {
        side: [
            ids.index(sid)
            for sid in read(root, protocol["protected_source_scope"][side])["occurrence_ids"]
        ]
        for side in ("D0", "D1")
    }
    rowmap = {
        "schema_version": "dp-fixture-rowmap-v1",
        "view_positions": views,
        "universe_positions": universes,
    }
    contents = {
        "archive": archive_stream.getvalue(),
        "member": member,
        "visible": visible,
        "rowmap": artifacts.json_bytes(rowmap),
        "identities": artifacts.json_bytes({row["occurrence"]: row["unit"] for row in source_rows}),
        "dictionary": artifacts.json_bytes({"x": {"type": "integer"}, "label": {"type": "string"}}),
        "helper": Path(__file__).read_bytes(),
        "contract": Path(dp.__file__).read_bytes(),
    }
    paths = {
        key: "provider/" + {"member": "source.csv", "visible": "visible.csv"}.get(key, key + ".bin")
        for key in contents
    }
    for key, payload in contents.items():
        path = root / paths[key]
        path.parent.mkdir(exist_ok=True)
        path.write_bytes(payload)

    def ref(key):
        return {"root_id": "fixture-root", **artifacts.reference(root / paths[key], root)}

    kinds = {
        "archive": "archive",
        "member": "member",
        "rowmap": "row_map",
        "identities": "identity_map",
        "dictionary": "schema_dictionary",
        "visible": "data",
    }
    nodes = [
        {
            "artifact_id": key,
            "kind": kind,
            "role": "private_map"
            if key in {"rowmap", "identities"}
            else "metadata"
            if key == "dictionary"
            else "source",
            "reference": ref(key),
        }
        for key, kind in kinds.items()
    ]

    def fact():
        return {
            "state": "unknown",
            "value": None,
            "reason": "synthetic owner source",
            "evidence_refs": [],
        }

    manifest = {
        "schema_version": "dataset-provenance-v1",
        "dataset_id": "private-csv-owner-fixture",
        "distribution": {
            key: fact() for key in ("distributor", "doi", "url", "release_id", "retrieved_at_utc")
        },
        "artifacts": nodes,
        "origin": {
            "state": "unknown",
            "reason": "synthetic archive",
            "artifact_ids": ["archive"],
            "evidence_refs": [],
        },
        "transformations": [
            {
                "transformation_id": f"step-{index}",
                "ordinal": index,
                "kind": kind,
                "inputs": [left],
                "outputs": [right],
                "implementation": {
                    "revision": "dp-csv-owner-bridge-fixture-v1",
                    "source_refs": [ref("helper")],
                    "helper_refs": [ref("contract")],
                },
                "fit_role": "none",
                "seed": None,
                "private_row_map_id": "rowmap",
            }
            for index, (kind, left, right) in enumerate(
                [
                    ("archive_extract", "archive", "member"),
                    ("identity_separation", "member", "visible"),
                ]
            )
        ],
        "loaded": [{"role": "train", "artifact_id": "visible"}],
        "schema_dictionary_ids": ["dictionary"],
        "sampling": fact(),
        "group_identity": {
            "unit": unit,
            "namespace": protocol["privacy_unit"]["namespace"],
            "mapping_artifact_id": "identities",
            "state": "unknown",
            "reason": "synthetic identities",
            "evidence_refs": [],
        },
        "rights": {
            "license_artifact_id": None,
            "readme_artifact_id": None,
            "attribution": "synthetic test",
            "rights_state": "unknown",
            "consent_state": "unknown",
            "evidence_refs": [],
            "unknown_reason": "no owner evidence",
        },
    }
    custody = {
        "schema_version": "zoo-group-identity-custody-v1",
        "custody_id": "fixture-custody",
        "revision": "fixture-v1",
        "parent_custody_sha256": None,
        "scope": {
            "protected_scope": protocol["protected_source_scope"]["scope_id"],
            "source_sha256": ref("member")["sha256"],
            "unit": unit,
            "time_scope": "synthetic-fixed-time",
        },
        "issuer": {"name": "synthetic fixture", "authenticity": "unknown"},
        "levels": {
            unit: {"namespace": protocol["privacy_unit"]["namespace"], "canonicalization": "exact"}
        },
        "evidence_state": "unknown",
        "unknown_reasons": ["no_real_people_evidence"],
        "evidence_refs": [],
        "crosswalk": None,
        "identity_events": [],
        "unconfirmed_intervals": [{"scope": "all_fixture", "reason": "synthetic owner IDs"}],
        "preprocessing": {
            "rowmap_reference": ref("rowmap"),
            "deduplication": "none",
            "rows_before": len(source_rows),
            "rows_after": len(source_rows),
            "declared_unit_support": len({row["unit"] for row in source_rows}),
            "physical_people_support": None,
        },
    }
    protocol["bindings"]["provenance"] = {
        "schema_version": "dataset-provenance-v1",
        "artifact": save(root, "provider/manifest.json", manifest),
        "evidence_state": "declared",
        "reason": "actual CSV bridge fixture",
    }
    protocol["bindings"]["identity"] = {
        "schema_version": "zoo-group-identity-custody-v1",
        "artifact": save(root, "provider/custody.json", custody),
        "evidence_state": "declared",
        "reason": "M03 document content review fixture",
    }
    bind(protocol, pair)
    receipts = {}

    def receipt(name, binding, context, summary):
        result = {
            "schema_version": dp.PROVIDER_RESULT_VERSION,
            "provider": name,
            "artifact_sha256": binding["artifact"]["sha256"],
            "validator_source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "owner_binding_sha256": artifacts.fingerprint(context),
            "status": "verified",
            "reason": "test fixture content verification only",
            "evidence_summary": summary,
        }
        receipts[name] = copy.deepcopy(result)
        return result

    def provenance_hook(actual, binding, context):
        checked = provider.validate_provenance(
            actual,
            roots={"fixture-root": root},
            loaded_csv={"train": (root / paths["visible"]).read_bytes()},
        )
        source = list(csv.DictReader(io.StringIO((root / paths["member"]).read_text())))
        visible_rows = list(csv.DictReader(io.StringIO((root / paths["visible"]).read_text())))
        assert [{k: row[k] for k in ("x", "label")} for row in source] == visible_rows
        mapping = artifacts.read_json(root / paths["rowmap"])

        def owner_at(positions):
            selected = [source[index] for index in positions]
            return table(
                [{"x": int(row["x"]), "label": row["label"]} for row in selected],
                [row["occurrence"] for row in selected],
                [row["unit"] for row in selected],
            )

        for name, owner_ref in context["owner_inputs"].items():
            artifacts.verify(root, [owner_ref])
            if artifacts.json_bytes(read(root, owner_ref)) != artifacts.json_bytes(
                owner_at(mapping["view_positions"][name])
            ):
                raise dp.DPContractError("owner_csv_rowmap_mismatch", name)
        for side in ("D0", "D1"):
            owner_ref = context["protected_source_scope"][side]
            artifacts.verify(root, [owner_ref])
            actual_owner = read(root, owner_ref)
            if artifacts.json_bytes(actual_owner) != artifacts.json_bytes(
                owner_at(mapping["universe_positions"][side])
            ):
                raise dp.DPContractError("owner_csv_rowmap_mismatch", "universe." + side)
            target = context["target_units"][side]
            all_occurrences = {row["occurrence"] for row in source if row["unit"] == target}
            owned = {
                sid
                for sid, owner in zip(actual_owner["occurrence_ids"], actual_owner["unit_ids"])
                if owner == target
            }
            if owned != all_occurrences:
                raise dp.DPContractError("owner_csv_target_contribution_incomplete", side)
        summary = checked.public_summary()
        summary["provider_source_sha256"] = hashlib.sha256(
            Path(provider.__file__).read_bytes()
        ).hexdigest()
        summary["actual_owner_tables_compared_to_csv_rowmap"] = True
        return receipt("provenance", binding, context, summary)

    def identity_hook(actual, binding, context):
        # A trusted fixture-specific reading of the completed M03 document.
        # This is deliberately not a claimed M03 production validator API.
        assert actual["schema_version"] == "zoo-group-identity-custody-v1"
        assert actual["scope"]["protected_scope"] == context["protected_source_scope"]["scope_id"]
        assert (
            actual["scope"]["source_sha256"]
            == hashlib.sha256((root / paths["member"]).read_bytes()).hexdigest()
        )
        assert actual["scope"]["unit"] == context["privacy_unit"]["unit"]
        assert actual["levels"][unit]["namespace"] == context["privacy_unit"]["namespace"]
        assert actual["levels"][unit]["canonicalization"] == "exact"
        assert actual["scope"]["time_scope"] and actual["issuer"]["authenticity"] == "unknown"
        assert actual["evidence_state"] == "unknown" and actual["unknown_reasons"]
        assert actual["unconfirmed_intervals"] and not actual["evidence_refs"]
        rowmap_ref = actual["preprocessing"]["rowmap_reference"]
        assert rowmap_ref["root_id"] == "fixture-root"
        artifacts.verify(root, [{key: rowmap_ref[key] for key in ("path", "bytes", "sha256")}])
        assert actual["preprocessing"]["rows_before"] == len(source_rows)
        assert actual["preprocessing"]["rows_after"] == len(source_rows)
        assert actual["preprocessing"]["physical_people_support"] is None
        return receipt(
            "identity",
            binding,
            context,
            {
                "custody_schema_version": actual["schema_version"],
                "content_review": "fixture_scope_checked",
                "entity_evidence_state": "unknown",
                "unit_scope_state": "unknown",
                "unknown_reasons": actual["unknown_reasons"],
                "physical_identity_authenticated": False,
            },
        )

    return (
        protocol,
        pair,
        {"provenance": provenance_hook, "identity": identity_hook},
        manifest,
        receipts,
    )


@pytest.mark.parametrize("unit", ["record", "person"])
def test_real_csv_rowmap_q08_api_and_m03_content_review_preserve_unknowns(tmp_path, unit):
    protocol, pair, hooks, _, _ = _make_real_csv_bridge(tmp_path, unit=unit)
    result = validate(tmp_path, protocol, pair, binding_verifiers=hooks)
    diagnostic = result.owner_diagnostic()
    assert diagnostic["provider_validation_complete"]
    assert diagnostic["owner_binding"]["owner_inputs"] == pair["owner_inputs"]
    assert diagnostic["owner_binding_sha256"] == artifacts.fingerprint(diagnostic["owner_binding"])
    assert diagnostic["provider_results"]["provenance"]["evidence_summary"][
        "actual_owner_tables_compared_to_csv_rowmap"
    ]
    assert (
        diagnostic["provider_results"]["provenance"]["evidence_summary"]["rights_status"]
        == "needs_evidence"
    )
    assert (
        diagnostic["provider_results"]["identity"]["evidence_summary"]["entity_evidence_state"]
        == "unknown"
    )
    assert not diagnostic["physical_identity_authenticated"]
    if unit == "record":
        result.require_execution_ready()
    else:
        assert not diagnostic["owner_unit_scope_confirmed"]
        with pytest.raises(dp.DPContractError, match="owner_unit_scope_unverified"):
            result.require_execution_ready()


def test_real_q08_verified_metadata_does_not_certify_wrong_owner_row_values(tmp_path):
    protocol, pair, hooks, _, _ = _make_real_csv_bridge(tmp_path)
    # Keep every owner reference self-consistent while contradicting the actual
    # source CSV. A metadata-only provenance receipt cannot detect this for P01.
    for group in (pair["owner_inputs"], protocol["protected_source_scope"]):
        for name in ("Dbase", "D0", "D1") if "Dbase" in group else ("D0", "D1"):
            body = read(tmp_path, group[name])
            body["records"][body["occurrence_ids"].index("private-base-0")]["x"] = 99
            group[name] = save(
                tmp_path, f"wrong-owner-{len(list(tmp_path.glob('wrong*')))}.json", body
            )
    bind(protocol, pair)
    with pytest.raises(dp.DPContractError, match="owner_csv_rowmap_mismatch"):
        validate(tmp_path, protocol, pair, binding_verifiers=hooks)


def _rebind_changed_rowmap(root, protocol, manifest):
    reference = {
        "root_id": "fixture-root",
        **artifacts.reference(root / "provider/rowmap.bin", root),
    }
    for node in manifest["artifacts"]:
        if node["artifact_id"] == "rowmap":
            node["reference"] = reference
    protocol["bindings"]["provenance"]["artifact"] = save(root, "updated-manifest.json", manifest)
    custody = read(root, protocol["bindings"]["identity"]["artifact"])
    custody["preprocessing"]["rowmap_reference"] = reference
    protocol["bindings"]["identity"]["artifact"] = save(root, "updated-custody.json", custody)


def test_real_q08_rowmap_bytes_can_be_valid_but_semantically_misaligned(tmp_path):
    protocol, pair, hooks, manifest, _ = _make_real_csv_bridge(tmp_path)
    rowmap = artifacts.read_json(tmp_path / "provider/rowmap.bin")
    rowmap["view_positions"]["Dbase"][0] = rowmap["view_positions"]["D1"][-1]
    (tmp_path / "provider/rowmap.bin").write_bytes(artifacts.json_bytes(rowmap))
    _rebind_changed_rowmap(tmp_path, protocol, manifest)
    bind(protocol, pair)
    with pytest.raises(dp.DPContractError, match="owner_csv_rowmap_mismatch"):
        validate(tmp_path, protocol, pair, binding_verifiers=hooks)


def test_a_bound_provider_receipt_cannot_be_replayed_for_another_pair_context(tmp_path):
    protocol, pair, hooks, _, receipts = _make_real_csv_bridge(tmp_path)
    validate(tmp_path, protocol, pair, binding_verifiers=hooks)
    old = copy.deepcopy(receipts["provenance"])
    protocol["game_id"] = "another-opened-pair-context"
    bind(protocol, pair)
    replay = {**hooks, "provenance": lambda *args: old}
    with pytest.raises(dp.DPContractError, match="provider_owner_binding_differs"):
        validate(tmp_path, protocol, pair, binding_verifiers=replay)


def test_actual_csv_full_person_contribution_cannot_be_hidden_by_valid_owner_references(tmp_path):
    protocol, pair, hooks, manifest, _ = _make_real_csv_bridge(tmp_path, unit="person")
    drop = "private-new-0"
    for group in (
        pair["owner_inputs"],
        pair["contribution_refs"],
        protocol["protected_source_scope"],
    ):
        body = read(tmp_path, group["D1"])
        position = body["occurrence_ids"].index(drop)
        for name in ("records", "occurrence_ids", "unit_ids"):
            body[name].pop(position)
        group["D1"] = save(tmp_path, f"partial-{len(list(tmp_path.glob('partial*')))}.json", body)
    source = list(csv.DictReader(io.StringIO((tmp_path / "provider/source.csv").read_text())))
    drop_position = next(i for i, row in enumerate(source) if row["occurrence"] == drop)
    rowmap = artifacts.read_json(tmp_path / "provider/rowmap.bin")
    rowmap["view_positions"]["D1"].remove(drop_position)
    rowmap["universe_positions"]["D1"].remove(drop_position)
    (tmp_path / "provider/rowmap.bin").write_bytes(artifacts.json_bytes(rowmap))
    _rebind_changed_rowmap(tmp_path, protocol, manifest)
    bind(protocol, pair)
    with pytest.raises(dp.DPContractError, match="owner_csv_target_contribution_incomplete"):
        validate(tmp_path, protocol, pair, binding_verifiers=hooks)


def test_verified_synthetic_owner_domain_does_not_authenticate_real_people(tmp_path):
    protocol, pair, hooks, _, _ = _make_real_csv_bridge(tmp_path, unit="person")
    original = hooks["identity"]

    def synthetic_domain_review(actual, binding, context):
        result = original(actual, binding, context)
        result["evidence_summary"].update(
            unit_scope_state="verified_within_scope",
            confirmed_domain="synthetic_fixture_ownership_only",
            entity_evidence_state="unknown",
        )
        result["reason"] = "all synthetic owner contributions checked, no real people evidence"
        return result

    hooks["identity"] = synthetic_domain_review
    result = validate(tmp_path, protocol, pair, binding_verifiers=hooks)
    result.require_execution_ready()
    diagnostic = result.owner_diagnostic()
    assert diagnostic["owner_unit_scope_confirmed"]
    assert not diagnostic["physical_identity_authenticated"]
    assert diagnostic["formal_privacy_guarantee"] is None
    summary = diagnostic["provider_results"]["identity"]["evidence_summary"]
    assert summary["entity_evidence_state"] == "unknown"
    assert summary["confirmed_domain"] == "synthetic_fixture_ownership_only"


def test_protocol_semantic_validation_and_storage_use_one_snapshot(tmp_path, monkeypatch):
    protocol, pair = fixture(tmp_path)
    expected = copy.deepcopy(protocol)
    original = dp._validate_protocol

    def validate_and_mutate_caller(value):
        original(value)
        protocol["privacy_unit"]["unit"] = "unknown"

    monkeypatch.setattr(dp, "_validate_protocol", validate_and_mutate_caller)
    parsed = dp.DPProtocol(protocol)
    assert protocol["privacy_unit"]["unit"] == "unknown"
    assert parsed.as_dict() == expected
    assert dp.DPProtocol(parsed.as_dict()).sha256 == parsed.sha256
    pair["protocol_sha256"] = parsed.sha256
    diagnostic = validate(tmp_path, parsed, pair).owner_diagnostic()
    assert diagnostic["privacy_unit"]["unit"] == "record"
    assert diagnostic["owner_unit_scope_confirmed"]


def test_pair_semantic_validation_and_storage_use_one_snapshot(tmp_path, monkeypatch):
    _, pair = fixture(tmp_path)
    expected = copy.deepcopy(pair)
    original = dp._sha

    def validate_hash_and_mutate_caller(value, field):
        original(value, field)
        if field == "pair.protocol_sha256":
            pair["target_units"]["D1"] = None

    monkeypatch.setattr(dp, "_sha", validate_hash_and_mutate_caller)
    parsed = dp.NeighborPair(pair)
    assert pair["target_units"]["D1"] is None
    assert parsed.as_dict() == expected
    assert dp.NeighborPair(parsed.as_dict()).sha256 == parsed.sha256


@pytest.mark.parametrize(
    "unit", [" unknown ", "UNKNOWN\t", " not_applicable ", " Not_Established\n"]
)
def test_whitespace_and_case_cannot_hide_an_unverified_unit(tmp_path, unit):
    protocol, _ = fixture(tmp_path)
    protocol["privacy_unit"]["unit"] = unit
    with pytest.raises(dp.DPContractError) as error:
        dp.DPProtocol(protocol)
    assert error.value.details == {
        "status": "rejected",
        "reason": "privacy_unit_unverified",
        "field": "privacy_unit.unit",
    }


@pytest.mark.parametrize("kind", ["protocol", "pair"])
def test_nul_reference_is_rejected_by_the_contract_boundary(tmp_path, kind):
    protocol, pair = fixture(tmp_path)
    if kind == "protocol":
        protocol["event"]["definition_ref"]["path"] = "bad\x00path.json"
        value, cls = protocol, dp.DPProtocol
    else:
        pair["owner_inputs"]["D1"]["path"] = "bad\x00path.json"
        value, cls = pair, dp.NeighborPair
    with pytest.raises(dp.DPContractError) as error:
        cls(value)
    assert error.value.details["reason"] == "unsafe_reference"
    assert error.value.details["status"] == "rejected"


def test_public_transcript_returns_the_finite_snapshot_that_was_checked(tmp_path, monkeypatch):
    protocol, pair = fixture(tmp_path)
    checked = validate(tmp_path, protocol, pair)
    release = {"visible_statistic": 0, "complete_transcript": [1, {"label": "a"}]}
    expected = copy.deepcopy(release)
    original = dp._native
    fired = []

    def mutate_after_encoding(value, field):
        encoded = original(value, field)
        if field == "public_transcript":
            release["visible_statistic"] = math.nan
            release["complete_transcript"].append("later caller state")
            fired.append(True)
        return encoded

    monkeypatch.setattr(dp, "_native", mutate_after_encoding)
    payload = checked.attack_payload(release)
    assert fired == [True]
    assert payload["release"] == expected
    json.dumps(payload, allow_nan=False)


def test_real_provider_receipt_stores_the_bound_snapshot_not_later_caller_state(
    tmp_path, monkeypatch
):
    protocol, pair, hooks, _, _ = _make_real_csv_bridge(tmp_path)
    original = dp._native
    changed = []

    def mutate_after_encoding(value, field):
        encoded = original(value, field)
        if field == "provider_result":
            value["owner_binding_sha256"] = "0" * 64
            value["evidence_summary"]["late_mutation"] = math.nan
            changed.append(value)
        return encoded

    monkeypatch.setattr(dp, "_native", mutate_after_encoding)
    checked = validate(tmp_path, protocol, pair, binding_verifiers=hooks)
    diagnostic = checked.owner_diagnostic()
    assert len(changed) == 2
    assert diagnostic["provider_validation_complete"]
    for receipt in diagnostic["provider_results"].values():
        assert receipt["owner_binding_sha256"] == diagnostic["owner_binding_sha256"]
        assert "late_mutation" not in receipt["evidence_summary"]
    json.dumps(diagnostic, allow_nan=False)
    checked.require_execution_ready()


def test_finite_capture_precedes_serialization_of_caller_containers(monkeypatch):
    value = {"nested": [{"number": 3.0}]}
    original = artifacts.json_bytes

    def mutate_before_serialization(captured):
        value["nested"][0]["number"] = math.nan
        return original(captured)

    monkeypatch.setattr(artifacts, "json_bytes", mutate_before_serialization)
    assert json.loads(dp._native(value, "capture")) == {"nested": [{"number": 3.0}]}


@pytest.mark.parametrize("kind", ["dict", "list"])
def test_cyclic_native_containers_have_a_structured_rejection(kind):
    value = {} if kind == "dict" else []
    if kind == "dict":
        value["cycle"] = value
    else:
        value.append(value)
    with pytest.raises(dp.DPContractError, match="not_finite_native_json"):
        dp._native(value, "cycle")


def test_shared_native_children_are_copied_without_merging_or_rejecting_them():
    child = {"number": 3}
    assert json.loads(dp._native([child, child], "shared")) == [child, child]


def test_invalid_objects_do_not_invoke_deepcopy_hooks():
    calls = []

    class Invalid:
        def __deepcopy__(self, memo):
            calls.append(True)
            return {}

    with pytest.raises(dp.DPContractError, match="not_finite_native_json"):
        dp.ValidatedNeighborPair({}, {"invalid": Invalid()})
    assert calls == []


def test_validation_diagnostic_and_public_payload_share_one_capture(monkeypatch):
    diagnostic = {"owner_state": {"value": 1}}
    public = {"query": {"records": [{"label": "a"}]}}
    original = dp._native
    fired = []

    def mutate_after_first_encoding(value, field):
        encoded = original(value, field)
        if not fired:
            fired.append(True)
            diagnostic["owner_state"]["value"] = math.nan
            public["query"]["records"][0]["label"] = "later caller state"
        return encoded

    monkeypatch.setattr(dp, "_native", mutate_after_first_encoding)
    checked = dp.ValidatedNeighborPair(diagnostic, public)
    assert checked.owner_diagnostic() == {"owner_state": {"value": 1}}
    assert checked.attack_payload({"released": True}) == {
        "release": {"released": True},
        "query": {"records": [{"label": "a"}]},
    }
    json.dumps(checked.owner_diagnostic(), allow_nan=False)
