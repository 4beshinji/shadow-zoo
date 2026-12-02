"""Exact report-schema resources add no general JSON or publication permission."""

import hashlib
import zipfile
from pathlib import Path

import pytest

from shadow_zoo.release_audit import REPORT_SCHEMA_SHA256, audit

EXPECTED_REPORT_SHA256 = "7bc21ec154b7acaee2d8b074297e33f2a7a8888b0529f98e22db4d282500a733"
SOURCE_PATH = "src/shadow_zoo/schemas/report_v2.json"
WHEEL_PATH = "shadow_zoo/schemas/report_v2.json"
PROVENANCE_SHA256 = "d3264b870300d7ae5f0fcd39d956d382acb6f74989bb4be42b6e59849a7974b2"
# Exact bibliographic revision reviewed in docs/fixture_review_20261020.md.
CATALOG_SHA256 = "5ebc7aec9411843fc1583ee6ed1f1c450c7c72fc6cf4f76543007fb60f99c8a8"


@pytest.fixture
def schema_bytes():
    content = (Path(__file__).parents[1] / SOURCE_PATH).read_bytes()
    assert REPORT_SCHEMA_SHA256 == EXPECTED_REPORT_SHA256
    assert hashlib.sha256(content).hexdigest() == EXPECTED_REPORT_SHA256
    return content


@pytest.fixture
def project(tmp_path):
    root = tmp_path / "public"
    (root / "docs").mkdir(parents=True)
    (root / "docs/provenance.toml").write_text(
        '[project]\nowner_license_status = "pending_owner_decision"\n'
    )
    return root


def write_resource(project, name, content):
    target = project / name
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(content)


def test_report_source_schema_passes_with_owner_license_hold(project, schema_bytes):
    write_resource(project, SOURCE_PATH, schema_bytes)
    result = audit(project)
    assert result["technical_tree_check_passed"]
    assert result["owner_license_status"] == "pending_owner_decision"
    assert not result["publication_ready"]
    assert result["publication_hold"] == ["owner_license_decision_and_LICENSE_required"]


@pytest.mark.parametrize("context", ["source", "wheel"])
@pytest.mark.parametrize("replacement", [b"{}", b"not JSON", b'{"private_rows":[1]}'])
def test_report_schema_name_never_approves_replacement(
    project, tmp_path, context, replacement,
):
    name = SOURCE_PATH if context == "source" else WHEEL_PATH
    wheel = None
    if context == "source":
        write_resource(project, name, replacement)
    else:
        wheel = tmp_path / "changed.whl"
        with zipfile.ZipFile(wheel, "w") as archive:
            archive.writestr(name, replacement)
    result = audit(project, wheel)
    assert not result["technical_tree_check_passed"]
    assert {"path": name, "reason": "unapproved_schema_bytes"} in result["findings"]


def test_report_whitespace_change_is_rejected(project, schema_bytes):
    write_resource(project, SOURCE_PATH, schema_bytes + b"\n")
    assert {"path": SOURCE_PATH, "reason": "unapproved_schema_bytes"} in audit(project)[
        "findings"
    ]


@pytest.mark.parametrize("name", [
    "schemas/report_v2.json", "docs/report_v2.json", "src/shadow_zoo/schemas/other.json",
    "src/shadow_zoo/schemas/Report_v2.json", "shadow_zoo/_schemas/report_v2.json",
])
def test_report_bytes_do_not_approve_another_path(project, schema_bytes, name):
    write_resource(project, name, schema_bytes)
    assert {"path": name, "reason": "unapproved_JSON_artifact"} in audit(project)["findings"]


def test_report_hand_created_wheel_resource_passes_with_license_hold(
    project, schema_bytes, tmp_path,
):
    wheel = tmp_path / "resource-only.whl"
    with zipfile.ZipFile(wheel, "w") as archive:
        archive.writestr(WHEEL_PATH, schema_bytes)
    result = audit(project, wheel)
    assert result["technical_tree_check_passed"]
    assert not result["publication_ready"]
    assert result["publication_hold"] == ["owner_license_decision_and_LICENSE_required"]


def test_report_wheel_refuses_extra_json_and_source_namespace(
    project, schema_bytes, tmp_path,
):
    wheel = tmp_path / "extra.whl"
    with zipfile.ZipFile(wheel, "w") as archive:
        archive.writestr(WHEEL_PATH, schema_bytes)
        archive.writestr("shadow_zoo/schemas/other.json", schema_bytes)
        archive.writestr(SOURCE_PATH, schema_bytes)
    result = audit(project, wheel)
    assert not result["technical_tree_check_passed"]
    assert {"path": "shadow_zoo/schemas/other.json", "reason": "unapproved_JSON_artifact"} in (
        result["findings"]
    )
    assert {"path": SOURCE_PATH, "reason": "unrecognized_wheel_payload"} in result["findings"]


def test_report_schema_permission_preserves_secret_and_duplicate_guards(project, tmp_path):
    wheel = tmp_path / "duplicate.whl"
    with zipfile.ZipFile(wheel, "w") as archive:
        archive.writestr(WHEEL_PATH, b"sk-" + b"a" * 48)
        with pytest.warns(UserWarning, match="Duplicate name"):
            archive.writestr(WHEEL_PATH, b"{}")
    reasons = {entry["reason"] for entry in audit(project, wheel)["findings"]}
    assert reasons >= {"wheel_duplicate_path", "secret_key_pattern", "unapproved_schema_bytes"}


def test_old_provenance_and_public_catalog_permissions_remain_exact(
    project, schema_bytes, tmp_path,
):
    source = Path(__file__).parents[1]
    provenance = (source / "schemas/dataset_provenance_v1.json").read_bytes()
    catalog = (source / "docs/literature_registry.json").read_bytes()
    assert hashlib.sha256(provenance).hexdigest() == PROVENANCE_SHA256
    assert hashlib.sha256(catalog).hexdigest() == CATALOG_SHA256
    write_resource(project, "schemas/dataset_provenance_v1.json", provenance)
    write_resource(project, "docs/literature_registry.json", catalog)
    write_resource(project, SOURCE_PATH, schema_bytes)
    wheel = tmp_path / "both-resources.whl"
    with zipfile.ZipFile(wheel, "w") as archive:
        archive.writestr("shadow_zoo/_schemas/dataset_provenance_v1.json", provenance)
        archive.writestr(WHEEL_PATH, schema_bytes)
    result = audit(project, wheel)
    assert result["technical_tree_check_passed"]
    assert not result["publication_ready"]
    write_resource(project, "schemas/dataset_provenance_v1.json", b"{}")
    write_resource(project, "docs/literature_registry.json", b"{}")
    findings = audit(project, wheel)["findings"]
    assert {"path": "schemas/dataset_provenance_v1.json", "reason": "unapproved_schema_bytes"} in (
        findings
    )
    assert {"path": "docs/literature_registry.json", "reason": "unapproved_document_bytes"} in (
        findings
    )
