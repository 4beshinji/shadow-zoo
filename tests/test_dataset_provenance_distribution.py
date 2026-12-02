"""Only the reviewed canonical schema and its built resource may be public JSON."""

import hashlib
import zipfile
from pathlib import Path

import pytest

from shadow_zoo.release_audit import (
    PROVENANCE_SCHEMA_SHA256,
    audit,
)


@pytest.fixture
def schema_bytes():
    content = (Path(__file__).parents[1] / "schemas/dataset_provenance_v1.json").read_bytes()
    assert hashlib.sha256(content).hexdigest() == PROVENANCE_SCHEMA_SHA256
    return content


@pytest.fixture
def project(tmp_path):
    root = tmp_path / "public"
    (root / "docs").mkdir(parents=True)
    (root / "docs/provenance.toml").write_text(
        '[project]\nowner_license_status = "pending_owner_decision"\n'
    )
    return root


def test_canonical_schema_passes_without_authorizing_license(project, schema_bytes):
    (project / "schemas").mkdir()
    (project / "schemas/dataset_provenance_v1.json").write_bytes(schema_bytes)
    result = audit(project)
    assert result["technical_tree_check_passed"]
    assert not result["publication_ready"]
    assert result["publication_hold"] == ["owner_license_decision_and_LICENSE_required"]


@pytest.mark.parametrize("replacement", [b'{"private_rows":[1]}', b"not JSON", b"{}"])
def test_schema_name_never_approves_changed_or_malformed_bytes(project, replacement):
    (project / "schemas").mkdir()
    (project / "schemas/dataset_provenance_v1.json").write_bytes(replacement)
    result = audit(project)
    assert not result["technical_tree_check_passed"]
    assert {"path": "schemas/dataset_provenance_v1.json", "reason": "unapproved_schema_bytes"} in (
        result["findings"]
    )


@pytest.mark.parametrize("name", ["schemas/other.json", "elsewhere/dataset_provenance_v1.json"])
def test_identical_schema_bytes_do_not_authorize_another_public_path(project, schema_bytes, name):
    target = project / name
    target.parent.mkdir(parents=True)
    target.write_bytes(schema_bytes)
    assert {"path": name, "reason": "unapproved_JSON_artifact"} in audit(project)["findings"]


def test_byte_identical_wheel_resource_passes(project, schema_bytes, tmp_path):
    wheel = tmp_path / "valid.whl"
    with zipfile.ZipFile(wheel, "w") as archive:
        archive.writestr("shadow_zoo/_schemas/dataset_provenance_v1.json", schema_bytes)
    result = audit(project, wheel)
    assert result["technical_tree_check_passed"]
    assert not result["publication_ready"]


def test_changed_wheel_schema_resource_is_rejected(project, tmp_path):
    wheel = tmp_path / "changed.whl"
    name = "shadow_zoo/_schemas/dataset_provenance_v1.json"
    with zipfile.ZipFile(wheel, "w") as archive:
        archive.writestr(name, b"{}")
    assert {"path": name, "reason": "unapproved_schema_bytes"} in audit(project, wheel)["findings"]


def test_other_wheel_json_and_data_payload_stay_rejected(project, schema_bytes, tmp_path):
    wheel = tmp_path / "unexpected.whl"
    with zipfile.ZipFile(wheel, "w") as archive:
        archive.writestr("shadow_zoo/_schemas/other.json", schema_bytes)
        archive.writestr("pkg.data/data/schemas/dataset_provenance_v1.json", schema_bytes)
    result = audit(project, wheel)
    assert {r["reason"] for r in result["findings"]} >= {
        "unapproved_JSON_artifact", "unrecognized_wheel_payload",
    }


@pytest.mark.parametrize("name", [
    "shadow_zoo/_schemas/dataset_provenance_v1.json", "pkg.dist-info/METADATA",
])
def test_duplicate_zip_entry_checks_each_payload_and_refuses_ambiguity(
    project, schema_bytes, tmp_path, name,
):
    wheel = tmp_path / "duplicate.whl"
    with zipfile.ZipFile(wheel, "w") as archive:
        archive.writestr(name, b"sk-" + b"a" * 48)
        with pytest.warns(UserWarning, match="Duplicate name"):
            archive.writestr(name, schema_bytes if name.endswith(".json") else b"public metadata")
    result = audit(project, wheel)
    reasons = {r["reason"] for r in result["findings"]}
    assert not result["technical_tree_check_passed"]
    assert reasons >= {"wheel_duplicate_path", "secret_key_pattern"}
    if name.endswith(".json"):
        assert "unapproved_schema_bytes" in reasons
