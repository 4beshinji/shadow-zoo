"""Finite synthetic metadata cases; concrete_settings() imports no candidate code."""

from __future__ import annotations

import copy
import hashlib
import json

import pytest


def _bytes(value):
    return (json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False) + "\n").encode()


def _fact():
    return {"state": "unknown", "value": None, "reason": "synthetic fixture", "evidence_refs": []}


def _case(name="record_only", *, game="record_disjoint", arm="S", mutation=None):
    roles = [
        "D",
        "B",
        "V_u",
        "V_g",
        "S_train",
        "S_validation",
        "real_train",
        "real_validation",
        "fit",
        "selection",
        "calibration",
        "replacement_control",
        "T",
    ]
    records = {
        role: [
            {
                "record_id": f"record-{role}",
                "entity_id": f"person-{role}",
                "facility_id": "same-facility",
                "observed_at": "2020-01-01T00:00:00Z",
                "available_at": "2020-01-02T00:00:00Z",
            }
        ]
        for role in roles
    }
    records["T"][0].update(observed_at="2020-02-01T00:00:00Z", available_at="2020-02-02T00:00:00Z")
    dictionary = {
        "columns": {
            "x": {"role": "feature", "copy_of": None, "available_at": "2020-01-02T00:00:00Z"},
            "y": {"role": "target", "copy_of": None, "available_at": "2020-02-01T00:00:00Z"},
        }
    }
    manifest = {
        "schema_version": "utility-split-v1",
        "game": game,
        "arm": arm,
        "provenance_sha256": "",
        "record_namespace": "synthetic-records-exact",
        "custody_artifact_id": "custody",
        "dictionary_artifact_id": "dictionary",
        "roles": {},
        "preprocessing_reference": ["S_train"] if arm == "S" else ["B", "S_train"],
        "universe_reference": ["S_train"] if arm == "S" else ["B", "S_train"],
        "target": "y",
        "features": ["x"],
        "prediction_at": "2020-01-15T00:00:00Z",
        "endpoint_at": "2020-02-01T00:00:00Z",
    }
    context = {
        "records": records,
        "dictionary": dictionary,
        "manifest": manifest,
        "identity_state": "declared",
        "authority_change": None,
    }
    if mutation is not None:
        mutation(context)
    files = {
        "custody.json": _bytes(
            {"record_namespace": manifest["record_namespace"], "roles": records}
        ),
        "dictionary.json": _bytes(dictionary),
        "identity.json": _bytes(
            {
                "namespace": "synthetic-persons-exact",
                "record_entities": {
                    row["record_id"]: row["entity_id"] for rows in records.values() for row in rows
                },
            }
        ),
    }
    files.update({f"{role}.csv": f"x,y\n{index},0\n".encode() for index, role in enumerate(roles)})

    def ref(path):
        content = files[path]
        return {
            "root_id": "fixture-root",
            "path": path,
            "sha256": hashlib.sha256(content).hexdigest(),
            "bytes": len(content),
        }

    artifacts = [
        {"artifact_id": role, "kind": "data", "role": "source", "reference": ref(f"{role}.csv")}
        for role in roles
    ]
    artifacts += [
        {"artifact_id": key, "kind": kind, "role": role, "reference": ref(key + ".json")}
        for key, kind, role in [
            ("custody", "row_map", "private_map"),
            ("dictionary", "schema_dictionary", "metadata"),
            ("identity", "identity_map", "private_map"),
        ]
    ]
    provenance = {
        "schema_version": "dataset-provenance-v1",
        "dataset_id": "synthetic-owner-declaration",
        "distribution": {
            key: _fact() for key in ["distributor", "doi", "url", "release_id", "retrieved_at_utc"]
        },
        "artifacts": artifacts,
        "origin": {
            "state": "unknown",
            "reason": "synthetic bytes, no factual owner assertion",
            "artifact_ids": roles,
            "evidence_refs": [],
        },
        "transformations": [],
        "loaded": [{"role": role, "artifact_id": role} for role in roles],
        "schema_dictionary_ids": ["dictionary"],
        "sampling": _fact(),
        "group_identity": {
            "unit": "person",
            "namespace": "synthetic-persons-exact",
            "mapping_artifact_id": "identity",
            "state": context["identity_state"],
            "reason": "invented toy IDs, no physical identity certification",
            "evidence_refs": [],
        },
        "rights": {
            "license_artifact_id": None,
            "readme_artifact_id": None,
            "attribution": "synthetic fixture",
            "rights_state": "unknown",
            "consent_state": "unknown",
            "evidence_refs": [],
            "unknown_reason": "no real participants or ownership assertion",
        },
    }
    authority = {}
    for role in roles:
        purposes = (
            ["evaluation"]
            if role == "T"
            else ["replacement_control"]
            if role == "replacement_control"
            else ["source"]
            if role == "D"
            else ["selection"]
            if role in {"V_u", "V_g", "selection", "S_validation", "real_validation"}
            else ["calibration"]
            if role == "calibration"
            else ["fit"]
        )
        source = ref(f"{role}.csv")["sha256"]
        manifest["roles"][role] = {
            "provenance_role": role,
            "source_artifact_id": role,
            "source_sha256": source,
            "purposes": purposes,
            "records": records[role],
        }
        authority[role] = {
            "provenance_role": role,
            "source_sha256": source,
            "purposes": copy.deepcopy(purposes),
        }
    manifest["provenance_sha256"] = hashlib.sha256(_bytes(provenance)).hexdigest()
    if context["authority_change"] is not None:
        context["authority_change"](authority)
    return {
        "id": name,
        "manifest": manifest,
        "authority": authority,
        "provenance_manifest": provenance,
        "files_hex": {path: content.hex() for path, content in files.items()},
        "loaded_csv_hex": {role: files[f"{role}.csv"].hex() for role in roles},
        "root_binding": "fresh fixture-root contains files_hex; existing validate_provenance first",
        "expected": "accepted",
    }


def concrete_settings():
    """All concrete arguments, byte inputs and expected reason codes; metadata only."""
    cases = [
        _case(),
        _case("independent", game="independent_patient"),
        _case("augmented", arm="B+S"),
    ]

    def add(name, reason, mutation, game="record_disjoint"):
        case = _case(name, game=game, mutation=mutation)
        case["expected"] = reason
        cases.append(case)

    for role in [
        "D",
        "B",
        "V_u",
        "V_g",
        "fit",
        "selection",
        "calibration",
        "replacement_control",
        "S_train",
        "S_validation",
        "real_train",
        "real_validation",
    ]:
        add(
            "record_overlap_" + role,
            "evaluation_record_overlap",
            lambda c, role=role: c["records"][role][0].update(record_id="record-T"),
        )
        add(
            "entity_overlap_" + role,
            "evaluation_entity_overlap",
            lambda c, role=role: c["records"][role][0].update(entity_id="person-T"),
            "independent_patient",
        )
    add(
        "future_prior_same_person",
        "accepted",
        lambda c: c["records"]["D"][0].update(entity_id="person-T"),
        "future_visit",
    )
    add(
        "record_scope_allows_same_entity",
        "accepted",
        lambda c: c["records"]["D"][0].update(entity_id="person-T"),
    )
    add(
        "future_order",
        "future_visit_order_violation",
        lambda c: c["records"]["D"][0].update(
            entity_id="person-T",
            observed_at="2020-02-01T00:00:00Z",
            available_at="2020-02-01T00:00:00Z",
        ),
        "future_visit",
    )
    # The earlier generic availability guard intentionally precedes game-specific order.
    cases[-1]["expected"] = "fit_record_unavailable_at_prediction"
    add(
        "future_unknown_time",
        "nonempty_exact_string_required",
        lambda c: c["records"]["D"][0].update(observed_at=None),
        "future_visit",
    )
    add(
        "missing_entity",
        "missing_entity_lineage",
        lambda c: c["records"]["D"][0].update(entity_id=None),
        "independent_patient",
    )
    add(
        "unknown_identity",
        "missing_entity_lineage",
        lambda c: c.update(identity_state="unknown"),
        "independent_patient",
    )
    add(
        "target_direct",
        "target_or_endpoint_feature",
        lambda c: c["manifest"].update(features=["x", "y"]),
    )
    add(
        "target_copy",
        "target_or_endpoint_feature",
        lambda c: c["dictionary"]["columns"]["x"].update(copy_of="y"),
    )
    add(
        "endpoint_role",
        "target_or_endpoint_feature",
        lambda c: c["dictionary"]["columns"]["x"].update(role="endpoint"),
    )
    add(
        "future_feature",
        "feature_unavailable_at_prediction",
        lambda c: c["dictionary"]["columns"]["x"].update(available_at="2020-03-01T00:00:00Z"),
    )
    add(
        "invalid_time",
        "invalid_timestamp",
        lambda c: c["records"]["B"][0].update(observed_at="yesterday"),
    )
    add(
        "naive_time",
        "utc_timestamp_required",
        lambda c: c["manifest"].update(prediction_at="2020-01-15"),
    )
    add(
        "insufficient_authority",
        "insufficient_role_authority",
        lambda c: c.update(authority_change=lambda a: a["B"].update(purposes=["source"])),
    )
    add(
        "missing_authority",
        "missing_role_authority",
        lambda c: c.update(authority_change=lambda a: a.pop("B")),
    )
    add(
        "s_only_background_reference",
        "arm_reference_violation",
        lambda c: c["manifest"].update(preprocessing_reference=["B"]),
    )
    add(
        "t_scaling",
        "invalid_fit_reference",
        lambda c: c["manifest"].update(preprocessing_reference=["T"]),
    )
    add(
        "t_universe",
        "invalid_fit_reference",
        lambda c: c["manifest"].update(universe_reference=["T"]),
    )
    add(
        "copy_cycle",
        "dictionary_copy_cycle",
        lambda c: c["dictionary"]["columns"]["x"].update(copy_of="x"),
    )
    add(
        "unknown_version",
        "unsupported_schema_version",
        lambda c: c["manifest"].update(schema_version="utility-split-v999"),
    )
    add(
        "duplicate_record",
        "duplicate_record",
        lambda c: c["records"]["D"].append(copy.deepcopy(c["records"]["D"][0])),
    )
    # Exact strings deliberately differ even within a common facility/source namespace.
    add(
        "exact_entity_case",
        "accepted",
        lambda c: c["records"]["D"][0].update(entity_id="PERSON-T"),
        "independent_patient",
    )
    add(
        "future_equal_visit_order",
        "future_visit_order_violation",
        lambda c: (
            c["records"]["D"][0].update(entity_id="person-T"),
            c["records"]["T"][0].update(
                observed_at="2020-01-01T00:00:00Z", available_at="2020-01-02T00:00:00Z"
            ),
        ),
        "future_visit",
    )
    for name, reason, field, replacement in [
        ("custody_bytes_changed", "metadata_source_mismatch", "custody_bytes", b"{}"),
        ("dictionary_bytes_changed", "metadata_source_mismatch", "dictionary_bytes", b"{}"),
        ("identity_bytes_changed", "metadata_source_mismatch", "identity_bytes", b"{}"),
    ]:
        case = _case(name, game="independent_patient")
        case.update(expected=reason, override_bytes_hex={field: replacement.hex()})
        cases.append(case)
    for name, reason, mutate in [
        (
            "wrong_provenance_hash",
            "provenance_binding_mismatch",
            lambda v: v.update(provenance_sha256="0" * 64),
        ),
        (
            "wrong_loaded_role",
            "loaded_source_binding_mismatch",
            lambda v: v["roles"]["B"].update(provenance_role="no-such-role"),
        ),
        (
            "wrong_source_hash",
            "role_authority_source_mismatch",
            lambda v: v["roles"]["B"].update(source_sha256="0" * 64),
        ),
        (
            "t_fit_purpose",
            "insufficient_role_authority",
            lambda v: v["roles"]["T"].update(purposes=["fit"]),
        ),
        (
            "custody_rows_changed",
            "custody_records_mismatch",
            lambda v: v["roles"]["B"].update(records=[]),
        ),
    ]:
        case = _case(name)
        mutate(case["manifest"])
        case["expected"] = reason
        cases.append(case)
    return cases


def execute_setting(setting, root):
    """Actual top-level preparation wrapper, invoked only after source/settings approval."""
    from shadow_zoo.dataset_provenance import validate_provenance
    from shadow_zoo.utility_contracts import prepare_utility_split

    for path, content in setting["files_hex"].items():
        (root / path).write_bytes(bytes.fromhex(content))
    provenance = validate_provenance(
        setting["provenance_manifest"],
        roots={"fixture-root": root},
        loaded_csv={
            role: bytes.fromhex(content) for role, content in setting["loaded_csv_hex"].items()
        },
    )
    metadata = {
        "custody_bytes": (root / "custody.json").read_bytes(),
        "dictionary_bytes": (root / "dictionary.json").read_bytes(),
        "identity_bytes": (root / "identity.json").read_bytes(),
    }
    metadata.update(
        {
            key: bytes.fromhex(content)
            for key, content in setting.get("override_bytes_hex", {}).items()
        }
    )
    return prepare_utility_split(
        setting["manifest"],
        provenance=provenance,
        authority=setting["authority"],
        **metadata,
    )


@pytest.mark.parametrize("setting", concrete_settings(), ids=lambda item: item["id"])
def test_all_registered_split_cases(setting, tmp_path):
    from shadow_zoo.utility_contracts import UtilityContractError

    saved = copy.deepcopy(setting)
    if setting["expected"] == "accepted":
        result = execute_setting(setting, tmp_path)
        assert result.public_summary()["runtime_connected"] is False
        assert (
            result.public_summary()["physical_people_independence"]
            == "not_established_by_validator"
        )
        projected = json.dumps(result.public_summary())
        assert "person-T" not in projected and "record-T" not in projected
        result.as_dict()["roles"].clear()
        result.public_summary()["role_record_counts"].clear()
        assert result.as_dict() == setting["manifest"]
        assert result.public_summary()["role_record_counts"]["T"] == 1
    else:
        with pytest.raises(UtilityContractError) as caught:
            execute_setting(setting, tmp_path)
        assert caught.value.reason == setting["expected"]
    assert setting == saved
