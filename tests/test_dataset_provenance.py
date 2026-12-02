"""Independent lineage, role and privacy-boundary fixtures for Q08-W01."""

from __future__ import annotations

import copy
import hashlib
import json

import pytest

from shadow_zoo import artifacts as store
from shadow_zoo.dataset_provenance import (
    ProvenanceError,
    load_provenance,
    provenance_schema,
    schema_path,
    validate_provenance,
)


def fact(value=None, state="unknown"):
    return {
        "state": state,
        "value": value,
        "reason": "not supplied by source owner",
        "evidence_refs": [],
    }


@pytest.fixture
def manifest_case(tmp_path):
    contents = {
        "archive": b"diagnostic archive bytes",
        "member": b"x,person\n1,P01\n1,P01\n",
        "normalized": b"x,person\n100,P01\n100,P01\n",
        "id_separated": b"x\n100\n100\n",
        "loaded": b"x\n100\n",
        "dictionary": b'{"x":{"type":"numeric","unit":"cm"}}',
        "rowmap": b'{"private-person-P01":[0,1]}',
        "identities": b'{"private-person-P01":"private-person-P01"}',
        "source": b"# independently specified stateless transform source\n",
        "helper": b"# helper dependency bytes\n",
    }
    for key, data in contents.items():
        (tmp_path / (key + ".bin")).write_bytes(data)

    def reference(key):
        return {
            "root_id": "fixture-root",
            "path": key + ".bin",
            "sha256": hashlib.sha256(contents[key]).hexdigest(),
            "bytes": len(contents[key]),
        }

    kinds = {
        "archive": "archive",
        "member": "member",
        "dictionary": "schema_dictionary",
        "rowmap": "row_map",
        "identities": "identity_map",
    }
    artifacts = [
        {
            "artifact_id": key,
            "kind": kinds.get(key, "data"),
            "role": "private_map"
            if key in {"rowmap", "identities"}
            else "metadata"
            if key == "dictionary"
            else "source",
            "reference": reference(key),
        }
        for key in contents
        if key not in {"source", "helper"}
    ]
    pipeline = [
        ("archive_extract", "archive", "member"),
        ("unit_conversion", "member", "normalized"),
        ("identity_separation", "normalized", "id_separated"),
        ("split", "id_separated", "loaded"),
    ]
    transformations = [
        {
            "transformation_id": f"t{i}",
            "ordinal": i,
            "kind": kind,
            "inputs": [left],
            "outputs": [right],
            "implementation": {
                "revision": "fixture-v1",
                "source_refs": [reference("source")],
                "helper_refs": [reference("helper")],
            },
            "fit_role": "none",
            "seed": None,
            "private_row_map_id": "rowmap",
        }
        for i, (kind, left, right) in enumerate(pipeline)
    ]
    value = {
        "schema_version": "dataset-provenance-v1",
        "dataset_id": "private-owner-dataset-P01",
        "distribution": {
            k: fact() for k in ["distributor", "doi", "url", "release_id", "retrieved_at_utc"]
        },
        "artifacts": artifacts,
        "origin": {
            "state": "unknown",
            "reason": "distribution archive identity not verified",
            "artifact_ids": ["archive"],
            "evidence_refs": [],
        },
        "transformations": transformations,
        "loaded": [{"role": "train", "artifact_id": "loaded"}],
        "schema_dictionary_ids": ["dictionary"],
        "sampling": fact(),
        "group_identity": {
            "unit": "person",
            "namespace": "private-patient-namespace",
            "mapping_artifact_id": "identities",
            "state": "unknown",
            "reason": "synthetic declared IDs do not verify people",
            "evidence_refs": [],
        },
        "rights": {
            "license_artifact_id": None,
            "readme_artifact_id": None,
            "attribution": "private attribution P01",
            "rights_state": "unknown",
            "consent_state": "unknown",
            "evidence_refs": [],
            "unknown_reason": "owner records not supplied",
        },
    }
    return value, {"fixture-root": tmp_path}, {"train": contents["loaded"]}, contents


def validate(case):
    value, roots, loaded, _ = case
    return validate_provenance(value, roots=roots, loaded_csv=loaded)


def test_archive_to_loaded_chain_unknown_rights_and_independent_public_projection(manifest_case):
    value, _, _, _ = manifest_case
    saved = copy.deepcopy(value)
    result = validate(manifest_case)
    summary = result.public_summary()
    assert value == saved and result.as_dict() == value
    assert summary["artifact_count"] == 8
    assert summary["transformation_count"] == 4
    assert summary["loaded_csv_count"] == 1
    assert summary["byte_reproducibility"] == "verified_current_inputs"
    assert summary["rights_status"] == "needs_evidence"
    assert summary["origin_declared_state"] == "unknown"
    assert summary["origin_authenticity"] == "not_established_by_validator"
    assert summary["physical_people_identity"] == "not_established_by_validator"
    public = json.dumps(summary)
    for private in [
        "P01",
        "private-owner",
        "private-patient",
        "archive.bin",
        "rowmap",
        "fixture-root",
    ]:
        assert private not in public
    summary["artifacts"].clear()
    result.as_dict()["transformations"].clear()
    assert len(result.public_summary()["artifacts"]) == 8
    assert len(result.as_dict()["transformations"]) == 4
    assert result.sha256 == hashlib.sha256(store.json_bytes(value)).hexdigest()


@pytest.mark.parametrize("edge", range(4))
def test_break_each_chain_edge(manifest_case, edge):
    manifest_case[0]["transformations"][edge]["inputs"] = ["dictionary"]
    with pytest.raises(ProvenanceError, match="undefined_data_artifact"):
        validate(manifest_case)


@pytest.mark.parametrize("which", ["source", "helper", "archive", "loaded", "dictionary", "rowmap"])
def test_every_material_reference_is_verified(manifest_case, which):
    root = manifest_case[1]["fixture-root"]
    (root / (which + ".bin")).write_bytes(b"changed")
    with pytest.raises(ProvenanceError, match="artifact_mismatch"):
        validate(manifest_case)


@pytest.mark.parametrize(
    "case",
    [
        "cycle",
        "disconnected",
        "order",
        "duplicate_artifact",
        "duplicate_transform",
        "unknown_version",
        "malformed_hash",
        "unknown_field",
        "undefined_artifact",
        "multiple_producer",
        "duplicate_loaded",
        "wrong_dictionary",
        "wrong_identity",
        "wrong_rowmap",
        "bool_seed",
        "bool_bytes",
        "nonfinite",
    ],
)
def test_structural_and_graph_failures(manifest_case, case):
    value = manifest_case[0]
    if case == "cycle":
        value["transformations"][0]["inputs"] = ["loaded"]
    elif case == "disconnected":
        value["transformations"] = value["transformations"][:-1]
        value["loaded"][0]["artifact_id"] = "archive"
    elif case == "order":
        value["transformations"][1]["ordinal"] = 0
    elif case == "duplicate_artifact":
        value["artifacts"].append(copy.deepcopy(value["artifacts"][0]))
    elif case == "duplicate_transform":
        value["transformations"][1]["transformation_id"] = "t0"
    elif case == "unknown_version":
        value["schema_version"] = "dataset-provenance-v999"
    elif case == "malformed_hash":
        value["artifacts"][0]["reference"]["sha256"] = "bad"
    elif case == "unknown_field":
        value["silent_fallback"] = True
    elif case == "undefined_artifact":
        value["transformations"][1]["inputs"] = ["nonexistent"]
    elif case == "multiple_producer":
        value["transformations"][1]["outputs"] = ["member"]
    elif case == "duplicate_loaded":
        value["loaded"].append(copy.deepcopy(value["loaded"][0]))
    elif case == "wrong_dictionary":
        value["schema_dictionary_ids"] = ["loaded"]
    elif case == "wrong_identity":
        value["group_identity"]["mapping_artifact_id"] = "loaded"
    elif case == "wrong_rowmap":
        value["transformations"][0]["private_row_map_id"] = "loaded"
    elif case == "bool_seed":
        value["transformations"][0]["seed"] = True
    elif case == "bool_bytes":
        value["artifacts"][0]["reference"]["bytes"] = True
    else:
        value["transformations"][0]["seed"] = float("nan")
    with pytest.raises(ProvenanceError):
        validate(manifest_case)


@pytest.mark.parametrize(
    "kind",
    [
        "archive_extract",
        "normalize",
        "unit_conversion",
        "identity_separation",
        "split",
        "projection",
        "deduplicate",
        "selection",
        "custom",
    ],
)
@pytest.mark.parametrize(
    "role",
    ["none", "public_fit", "background_fit", "training_fit", "query_apply", "confirmation_apply"],
)
def test_declared_transform_kinds_and_safe_fit_roles(manifest_case, kind, role):
    value = manifest_case[0]
    value["transformations"][1].update(kind=kind, fit_role=role, seed=17)
    assert validate(manifest_case).public_summary()["transformation_count"] == 4


@pytest.mark.parametrize(
    "role", ["query_fit", "confirmation_fit", "query_truth_fit", "confirmation_truth_fit"]
)
def test_truth_and_query_fit_roles_are_rejected(manifest_case, role):
    manifest_case[0]["transformations"][1]["fit_role"] = role
    with pytest.raises(ProvenanceError, match="forbidden_fit_role"):
        validate(manifest_case)


@pytest.mark.parametrize(
    "source_role", ["query", "confirmation", "query_truth", "confirmation_truth"]
)
@pytest.mark.parametrize("fit_role", ["public_fit", "background_fit", "training_fit"])
def test_private_role_taint_survives_stateless_intermediate_steps(
    manifest_case, source_role, fit_role
):
    value = manifest_case[0]
    value["artifacts"][0]["role"] = source_role
    value["transformations"][-1]["fit_role"] = fit_role
    with pytest.raises(ProvenanceError, match="forbidden_fit_role"):
        validate(manifest_case)


@pytest.mark.parametrize("mode", ["mismatched_bytes", "missing_role", "extra_role", "not_bytes"])
def test_actual_loader_bytes_are_required(manifest_case, mode):
    loaded = manifest_case[2]
    if mode == "mismatched_bytes":
        loaded["train"] += b"\n"
    elif mode == "missing_role":
        loaded.clear()
    elif mode == "extra_role":
        loaded["evaluation"] = loaded["train"]
    else:
        loaded["train"] = loaded["train"].decode()
    with pytest.raises(ProvenanceError, match="loaded_"):
        validate(manifest_case)


@pytest.mark.parametrize(
    "path",
    [
        "../archive.bin",
        "/archive.bin",
        "a/../archive.bin",
        "./archive.bin",
        "archive\\file",
        "archive\x00.bin",
    ],
)
def test_untrusted_path_references_rejected(manifest_case, path):
    manifest_case[0]["artifacts"][0]["reference"]["path"] = path
    with pytest.raises(ProvenanceError, match="unsafe_reference"):
        validate(manifest_case)


def test_root_authority_and_symlink_parent_rejected(manifest_case):
    value, roots, _, _ = manifest_case
    saved = copy.deepcopy(value)
    value["artifacts"][0]["reference"]["root_id"] = "unapproved"
    with pytest.raises(ProvenanceError, match="missing_root_authority"):
        validate(manifest_case)
    value.clear()
    value.update(saved)
    root = roots["fixture-root"]
    link = root / "link"
    link.symlink_to(root, target_is_directory=True)
    value["artifacts"][0]["reference"]["path"] = "link/archive.bin"
    with pytest.raises(ProvenanceError, match="symlink_reference"):
        validate(manifest_case)


@pytest.mark.parametrize("field", ["origin", "sampling", "group_identity"])
def test_unknown_requires_actual_reason_and_verified_requires_evidence(manifest_case, field):
    value = manifest_case[0][field]
    value["reason"] = " "
    with pytest.raises(ProvenanceError, match="unknown_reason_required"):
        validate(manifest_case)
    value["state"] = "verified"
    with pytest.raises(ProvenanceError, match="verification_evidence_required"):
        validate(manifest_case)


def test_release_state_is_independent_of_saved_bytes(manifest_case):
    value, roots, _, _ = manifest_case
    value["distribution"]["release_id"] = fact("2026-10-19", "declared")
    result = validate(manifest_case)
    assert result.public_summary()["origin_authenticity"] == "not_established_by_validator"
    path = roots["fixture-root"] / "manifest.json"
    path.write_bytes(store.json_bytes(value))
    assert load_provenance(path, roots=roots, loaded_csv=manifest_case[2]).sha256 == result.sha256


@pytest.mark.parametrize("rights_state", ["unknown", "owner_attested", "reviewed"])
@pytest.mark.parametrize("consent_state", ["unknown", "owner_attested", "reviewed"])
def test_license_hash_does_not_generate_rights_or_consent(
    manifest_case, rights_state, consent_state
):
    value, roots, _, _ = manifest_case
    root = roots["fixture-root"]
    license_bytes = b"diagnostic owner license text; not an actual data license"
    (root / "license.txt").write_bytes(license_bytes)
    ref = {
        "root_id": "fixture-root",
        "path": "license.txt",
        "sha256": hashlib.sha256(license_bytes).hexdigest(),
        "bytes": len(license_bytes),
    }
    value["artifacts"].append(
        {"artifact_id": "license", "kind": "license", "role": "metadata", "reference": ref}
    )
    rights = value["rights"]
    rights.update(
        license_artifact_id="license",
        rights_state=rights_state,
        consent_state=consent_state,
        evidence_refs=[ref],
    )
    summary = validate(manifest_case).public_summary()
    assert summary["rights_status"] == (
        "needs_evidence" if rights_state == "unknown" else rights_state
    )
    assert summary["consent_declared_state"] == consent_state
    assert summary["rights_authenticity"] == "not_established_by_validator"


def test_claimed_rights_without_license_or_evidence_rejected(manifest_case):
    value = manifest_case[0]
    value["rights"]["rights_state"] = "reviewed"
    with pytest.raises(ProvenanceError, match="missing_license_evidence"):
        validate(manifest_case)


def test_single_canonical_schema_resource():
    schema = provenance_schema()
    assert schema["properties"]["schema_version"]["const"] == "dataset-provenance-v1"
    assert schema_path().name == "dataset_provenance_v1.json"
    schema["properties"].clear()
    assert provenance_schema()["properties"]


@pytest.mark.parametrize(
    "alteration", ["keyword", "type", "reference", "ref_sibling", "object", "draft"]
)
def test_schema_vocabulary_changes_never_silently_weaken_validation(
    tmp_path, monkeypatch, alteration
):
    import shadow_zoo.dataset_provenance as provenance

    schema = provenance_schema()
    if alteration == "keyword":
        schema["properties"]["dataset_id"]["unsupportedConstraint"] = True
    elif alteration == "type":
        schema["properties"]["dataset_id"]["type"] = "number"
    elif alteration == "reference":
        schema["properties"]["sampling"] = {"$ref": "https://untrusted.example/schema"}
    elif alteration == "ref_sibling":
        schema["properties"]["sampling"]["minLength"] = 7
    elif alteration == "object":
        schema["additionalProperties"] = True
    else:
        schema["$schema"] = "https://json-schema.org/draft/future/schema"
    path = tmp_path / "schema.json"
    path.write_bytes(store.json_bytes(schema))
    monkeypatch.setattr(provenance, "schema_path", lambda: path)
    with pytest.raises(ProvenanceError, match="unsupported_schema_"):
        provenance.provenance_schema()


def test_orphan_data_artifact_is_not_metadata(manifest_case):
    value = manifest_case[0]
    artifact = copy.deepcopy(value["artifacts"][0])
    artifact.update(artifact_id="orphan", kind="data")
    value["artifacts"].append(artifact)
    with pytest.raises(ProvenanceError, match="disconnected_data_artifact"):
        validate(manifest_case)


@pytest.mark.parametrize("timestamp", ["2026-10-19T01:02:03Z", "2026-10-19T01:02:03+00:00"])
def test_retrieved_timestamp_is_explicit_utc(manifest_case, timestamp):
    manifest_case[0]["distribution"]["retrieved_at_utc"] = fact(timestamp, "declared")
    assert (
        validate(manifest_case).public_summary()["origin_authenticity"]
        == "not_established_by_validator"
    )


@pytest.mark.parametrize(
    "timestamp", ["yesterday", "2026-10-19T01:02:03", "2026-10-19T01:02:03+09:00"]
)
def test_invalid_or_non_utc_retrieved_timestamp_rejected(manifest_case, timestamp):
    manifest_case[0]["distribution"]["retrieved_at_utc"] = fact(timestamp, "declared")
    with pytest.raises(ProvenanceError, match="timestamp"):
        validate(manifest_case)


@pytest.mark.parametrize(
    "field", ["distributor", "doi", "url", "release_id", "retrieved_at_utc", "sampling"]
)
@pytest.mark.parametrize("state", ["unknown", "declared", "verified", "not_applicable"])
def test_all_fact_states_keep_assertions_separate_from_authentication(manifest_case, field, state):
    value = manifest_case[0]
    content = "2026-10-19T01:02:03Z" if field == "retrieved_at_utc" else "private-fact"
    declared = fact(content if state in {"declared", "verified"} else None, state)
    if state == "verified":
        declared["evidence_refs"] = [value["artifacts"][0]["reference"]]
    if field == "sampling":
        value[field] = declared
    else:
        value["distribution"][field] = declared
    result = validate(manifest_case).public_summary()
    assert result["origin_authenticity"] == "not_established_by_validator"
    assert "private-fact" not in json.dumps(result)


@pytest.mark.parametrize("field", ["origin", "group_identity"])
@pytest.mark.parametrize("state", ["declared", "verified"])
def test_owner_evidence_state_is_preserved_without_proving_identity(manifest_case, field, state):
    value = manifest_case[0]
    value[field]["state"] = state
    if state == "verified":
        value[field]["evidence_refs"] = [value["artifacts"][0]["reference"]]
    summary = validate(manifest_case).public_summary()
    assert summary["physical_people_identity"] == "not_established_by_validator"
    assert summary["origin_authenticity"] == "not_established_by_validator"


def test_validation_uses_one_canonical_snapshot_of_caller_metadata(manifest_case, monkeypatch):
    import shadow_zoo.dataset_provenance as provenance

    original = provenance._structural
    value = manifest_case[0]
    expected = copy.deepcopy(value)

    def mutate_caller(snapshot, spec, schema, field):
        if field == "manifest":
            assert snapshot is not value
            value["dataset_id"] = "changed after canonical snapshot"
        return original(snapshot, spec, schema, field)

    monkeypatch.setattr(provenance, "_structural", mutate_caller)
    result = validate(manifest_case)
    assert result.as_dict() == expected
    assert result.sha256 == hashlib.sha256(store.json_bytes(expected)).hexdigest()


@pytest.mark.parametrize(
    "loaded_role", ["query", "confirmation", "query_truth", "confirmation_truth"]
)
@pytest.mark.parametrize("fit_role", ["public_fit", "background_fit", "training_fit"])
def test_caller_loaded_private_roles_taint_intermediate_artifacts(
    manifest_case, loaded_role, fit_role
):
    value, _, loaded, contents = manifest_case
    value["loaded"].append({"role": loaded_role, "artifact_id": "id_separated"})
    loaded[loaded_role] = contents["id_separated"]
    value["transformations"][-1]["fit_role"] = fit_role
    with pytest.raises(ProvenanceError, match="forbidden_fit_role"):
        validate(manifest_case)


def truth_alias_case(case, mode):
    value, roots, loaded, contents = case
    truth = next(a for a in value["artifacts"] if a["artifact_id"] == "id_separated")
    value["loaded"].append({"role": "confirmation_truth", "artifact_id": "id_separated"})
    loaded["confirmation_truth"] = contents["id_separated"]
    alias = copy.deepcopy(truth)
    alias["artifact_id"] = "renamed-truth-alias"
    root = roots["fixture-root"]
    if mode == "root_alias":
        roots["other-authorized-root"] = root
        alias["reference"]["root_id"] = "other-authorized-root"
    elif mode == "nested_root_alias":
        roots["parent-root"] = root.parent
        alias["reference"].update(root_id="parent-root", path=root.name + "/id_separated.bin")
    elif mode == "hardlink":
        (root / "alias.bin").hardlink_to(root / "id_separated.bin")
        alias["reference"]["path"] = "alias.bin"
    elif mode == "independent_copy":
        (root / "alias.bin").write_bytes(contents["id_separated"])
        alias["reference"]["path"] = "alias.bin"
    value["artifacts"].append(alias)
    value["transformations"][2]["outputs"].append(alias["artifact_id"])
    value["transformations"][-1].update(inputs=[alias["artifact_id"]], fit_role="training_fit")
    return alias


@pytest.mark.parametrize("mode", ["same_reference", "root_alias", "nested_root_alias", "hardlink"])
@pytest.mark.parametrize("fit_role", ["public_fit", "background_fit", "training_fit"])
def test_same_actual_data_reference_shares_private_roles_across_artifact_aliases(
    manifest_case, mode, fit_role
):
    truth_alias_case(manifest_case, mode)
    manifest_case[0]["transformations"][-1]["fit_role"] = fit_role
    with pytest.raises(ProvenanceError, match="forbidden_fit_role"):
        validate(manifest_case)


def test_equal_hash_at_distinct_physical_files_does_not_imply_role_identity(manifest_case):
    truth_alias_case(manifest_case, "independent_copy")
    assert validate(manifest_case).public_summary()["transformation_count"] == 4


def test_later_alias_private_ancestry_reaches_an_earlier_fit(manifest_case):
    value = manifest_case[0]
    archive = copy.deepcopy(value["artifacts"][0])
    archive["artifact_id"] = "later-archive-alias"
    value["artifacts"].append(archive)
    value["transformations"][2]["outputs"].append("later-archive-alias")
    value["artifacts"][1]["role"] = "query_truth"
    value["transformations"][0]["fit_role"] = "training_fit"
    with pytest.raises(ProvenanceError, match="forbidden_fit_role"):
        validate(manifest_case)


def test_public_data_and_metadata_reference_reuse_is_legal(manifest_case):
    value = manifest_case[0]
    alias = copy.deepcopy(next(a for a in value["artifacts"] if a["artifact_id"] == "dictionary"))
    alias.update(artifact_id="license-document", kind="license")
    value["artifacts"].append(alias)
    value["rights"]["license_artifact_id"] = "license-document"
    data = copy.deepcopy(next(a for a in value["artifacts"] if a["artifact_id"] == "loaded"))
    data["artifact_id"] = "public-output-alias"
    value["artifacts"].append(data)
    value["transformations"][-1]["outputs"].append("public-output-alias")
    value["loaded"].append({"role": "another-partition", "artifact_id": "public-output-alias"})
    manifest_case[2]["another-partition"] = manifest_case[2]["train"]
    assert validate(manifest_case).public_summary()["loaded_csv_count"] == 2


def test_private_identity_mapping_is_a_legitimate_generated_terminal(manifest_case):
    value = manifest_case[0]
    producer = copy.deepcopy(value["transformations"][0])
    producer.update(
        transformation_id="identity-map-stage",
        ordinal=4,
        kind="identity_separation",
        inputs=["archive"],
        outputs=["identities"],
    )
    value["transformations"].append(producer)
    assert validate(manifest_case).public_summary()["transformation_count"] == 5


@pytest.mark.parametrize("kind", ["schema_dictionary", "license", "readme"])
@pytest.mark.parametrize(
    "private_role", ["query", "confirmation", "query_truth", "confirmation_truth"]
)
@pytest.mark.parametrize("fit_role", ["public_fit", "background_fit", "training_fit"])
def test_known_private_role_on_metadata_alias_is_not_hidden_by_its_kind(
    manifest_case, kind, private_role, fit_role
):
    value = manifest_case[0]
    data = next(a for a in value["artifacts"] if a["artifact_id"] == "id_separated")
    alias = copy.deepcopy(data)
    alias.update(artifact_id="metadata-kind-alias", kind=kind, role=private_role)
    value["artifacts"].append(alias)
    value["transformations"][-1]["fit_role"] = fit_role
    with pytest.raises(ProvenanceError, match="forbidden_fit_role"):
        validate(manifest_case)


def test_private_metadata_equal_hash_in_distinct_file_does_not_taint_data(manifest_case):
    value, roots, _, contents = manifest_case
    (roots["fixture-root"] / "independent-metadata.bin").write_bytes(contents["id_separated"])
    alias = copy.deepcopy(next(a for a in value["artifacts"] if a["artifact_id"] == "id_separated"))
    alias.update(artifact_id="independent-metadata", kind="readme", role="confirmation_truth")
    alias["reference"]["path"] = "independent-metadata.bin"
    value["artifacts"].append(alias)
    value["transformations"][-1]["fit_role"] = "training_fit"
    assert validate(manifest_case).public_summary()["transformation_count"] == 4
