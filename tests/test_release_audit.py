"""Known private artifacts and host dependencies are refused; license holds remain explicit."""

import shutil
from pathlib import Path

import pytest

from shadow_zoo.release_audit import audit


@pytest.fixture
def public_copy(tmp_path):
    source = Path(__file__).parents[1]
    target = tmp_path / "public"
    runtime_ignore = shutil.ignore_patterns(
        ".venv", "__pycache__", ".pytest_cache", ".ruff_cache", "*.egg-info", "build", "dist",
    )

    def public_source_ignore(directory, names):
        ignored = runtime_ignore(directory, names)
        # The release manifest forbids the workspace runtime root in an export.
        # audit() still rejects such files if they reach a public tree.
        if Path(directory) == source:
            ignored.add(".local")
        return ignored

    shutil.copytree(source, target, ignore=public_source_ignore)
    return target


def test_public_tree_has_no_known_artifacts_and_retains_license_hold(public_copy):
    result = audit(public_copy)
    assert result["technical_tree_check_passed"]
    assert not result["publication_ready"]
    assert result["owner_license_status"] == "pending_owner_decision"
    assert result["publication_hold"] == ["owner_license_decision_and_LICENSE_required"]


def test_document_permission_is_bound_to_reviewed_bytes(public_copy):
    path = public_copy / "docs/static_review_tasks_20261017.json"
    path.write_text('{"rows": [{"private": "unreviewed"}]}')
    assert {"path": "docs/static_review_tasks_20261017.json",
            "reason": "unapproved_document_bytes"} in audit(public_copy)["findings"]


@pytest.mark.parametrize("name,content,reason", [
    ("truth.json", "{}", "runtime_or_truth_artifact"),
    ("rows.csv", "x\n1\n", "unapproved_artifact_type"),
    ("src/shadow_zoo/host.py", "import pwscup.cup2026\n", "competition_host_import"),
    ("examples/private.json", '{"rows": [1]}', "example_contains_unrecognized_data"),
    ("key.txt", "sk-" + "a" * 48, "secret_key_pattern"),
])
def test_private_artifact_or_host_import_fails_audit(public_copy, name, content, reason):
    path = public_copy / name
    path.write_text(content)
    result = audit(public_copy)
    assert not result["technical_tree_check_passed"]
    assert any(r["path"] == name and r["reason"] == reason for r in result["findings"])


def test_symlink_to_private_file_fails_audit(public_copy, tmp_path):
    secret = tmp_path / "outside.txt"
    secret.write_text("private fixture")
    (public_copy / "external.txt").symlink_to(secret)
    assert any(r["reason"] == "symlink" for r in audit(public_copy)["findings"])


def test_wheel_metadata_is_checked_for_private_payload(public_copy, tmp_path):
    import zipfile

    wheel = tmp_path / "invalid.whl"
    with zipfile.ZipFile(wheel, "w") as archive:
        archive.writestr("example.dist-info/raw.csv", "x\n1\n")
        archive.writestr("example.dist-info/METADATA", "sk-" + "a" * 48)
    result = audit(public_copy, wheel)
    assert not result["technical_tree_check_passed"]
    assert {f["reason"] for f in result["findings"]} >= {
        "unrecognized_wheel_metadata", "secret_key_pattern",
    }


@pytest.mark.parametrize("field", ["trial_count", "metric", "member_count"])
def test_bayesian_example_checks_search_and_nested_runner_contracts(public_copy, field):
    import json

    path = public_copy / "examples/bayesian_mia.json"
    config = json.loads(path.read_text())
    if field == "trial_count":
        config["optimizer"][field] = 0
    elif field == "metric":
        config["objective"][field] = "unknown_metric"
    else:
        for role in ("development", "confirmation"):
            config[role]["base"][field] = -1
    path.write_text(json.dumps(config))
    assert {"path": "examples/bayesian_mia.json", "reason": "example_contract_invalid"} in audit(
        public_copy
    )["findings"]


def test_cross_evaluation_example_is_validated_without_approving_unknown_contracts(public_copy):
    import json

    spec = json.loads((public_copy / "examples/bayesian_mia.json").read_text())
    value = {
        "schema_version": "shadow-zoo-cross-evaluation-v1",
        "tasks": [{"id": "fixture", "dataset": "fixture",
                   "release": "tabular.generator.row_bootstrap",
                   "method": "tabular.mia.gaussian_logratio", "mode": "bayesian",
                   "config": spec}],
        "execution": {"backend": "serial", "max_workers": 1,
                      "memory_reserve_gib": 8, "rss_safety_factor": 1.5},
        "deferred": [],
    }
    path = public_copy / "examples/cross.json"
    path.write_text(json.dumps(value))
    assert audit(public_copy)["technical_tree_check_passed"]
    value["tasks"][0]["config"]["optimizer"]["trial_count"] = 0
    path.write_text(json.dumps(value))
    assert {"path": "examples/cross.json", "reason": "example_contract_invalid"} in audit(
        public_copy)["findings"]


@pytest.mark.parametrize("field", ["member_count", "metric", "outputs"])
def test_aia_v2_example_checks_explicit_contract_without_method_execution(
    public_copy, field, monkeypatch
):
    import json

    from shadow_zoo import aia_study

    monkeypatch.setattr(
        aia_study, "run", lambda *a, **k: pytest.fail("Metadata audit must not execute methods")
    )
    path = public_copy / "examples/aia_study_v2.json"
    value = json.loads(path.read_text())
    assert value["audit"]["methods"] == {}
    assert audit(public_copy)["technical_tree_check_passed"]
    if field == "member_count":
        value[field] = -1
    elif field == "metric":
        value["game_signature"][field] = "unknown_metric"
    else:
        value["attack"][field] = []
    path.write_text(json.dumps(value))
    assert {"path": "examples/aia_study_v2.json", "reason": "example_contract_invalid"} in audit(
        public_copy
    )["findings"]


def test_reviewed_public_literature_catalog_is_allowed_at_exact_document_path(public_copy):
    import hashlib

    from shadow_zoo.release_audit import _inspect

    raw = (public_copy / "docs/literature_registry.json").read_bytes()
    assert hashlib.sha256(raw).hexdigest() == (
        "30f2f54ef651433224619d8cc0897fe8e4712bffc37392ee26c59b7396e02a03"
    )
    assert _inspect("docs/literature_registry.json", raw) == []


@pytest.mark.parametrize("change", ["whitespace", "bibliographic_field", "runtime_payload"])
def test_catalog_permission_never_approves_changed_bytes(public_copy, change):
    import json

    from shadow_zoo.release_audit import _inspect

    raw = (public_copy / "docs/literature_registry.json").read_bytes()
    if change == "whitespace":
        changed = raw + b"\n"
    elif change == "bibliographic_field":
        value = json.loads(raw)
        value["cards"]["domias-paper-pmlr206"]["title"] = "Unreviewed replacement"
        changed = json.dumps(value).encode()
    else:
        changed = b'{"rows": [{"fixture_member": true}]}'
    assert "unapproved_document_bytes" in _inspect("docs/literature_registry.json", changed)


@pytest.mark.parametrize("name", [
    "docs/unreviewed_literature.json", "docs/nested/literature_registry.json",
    "literature_registry.json", "shadow_zoo/literature_registry.json",
    "docs/Literature_registry.json",
])
def test_catalog_permission_never_approves_other_paths_or_wheel_payload(public_copy, name):
    from shadow_zoo.release_audit import _inspect

    raw = (public_copy / "docs/literature_registry.json").read_bytes()
    assert "unapproved_JSON_artifact" in _inspect(name, raw)


def test_catalog_permission_keeps_secret_pattern_rejection():
    import json

    from shadow_zoo.release_audit import _inspect

    raw = json.dumps({"notes": "sk-" + "b" * 48}).encode()
    assert set(_inspect("docs/literature_registry.json", raw)) >= {
        "secret_key_pattern", "unapproved_document_bytes",
    }


def test_audit_still_rejects_workspace_runtime_context_in_public_tree(public_copy):
    relative = Path(".local") / "pytest-cache" / "v/cache/nodeids"
    path = public_copy / relative
    path.parent.mkdir(parents=True)
    path.write_text('["synthetic-test-id"]')
    result = audit(public_copy)
    assert not result["technical_tree_check_passed"]
    assert {"path": str(relative),
            "reason": "unapproved_artifact_type"} in result["findings"]


def test_reviewed_agent_harness_contract_example_is_not_a_deployed_runtime_config(public_copy):
    import hashlib
    import json

    from shadow_zoo.release_audit import _inspect

    raw = (public_copy / "examples/agent_harness_policy.json").read_bytes()
    assert hashlib.sha256(raw).hexdigest() == (
        "32db2e5ff4bdeb5505f9e4b38b4b0bef81fa75940aab387d97d8b01005a35df2"
    )
    value = json.loads(raw)
    assert value["status"] == "not_deployed" and value["claim_scope"] == "contract_only"
    assert value["secure_ready"] is False
    assert _inspect("examples/agent_harness_policy.json", raw) == []


@pytest.mark.parametrize("change", ["whitespace", "deployment_claim", "access_cell", "rows"])
def test_agent_harness_example_permission_is_bound_to_exact_reviewed_bytes(public_copy, change):
    import json

    from shadow_zoo.release_audit import _inspect

    raw = (public_copy / "examples/agent_harness_policy.json").read_bytes()
    if change == "whitespace":
        changed = raw + b"\n"
    else:
        value = json.loads(raw)
        if change == "deployment_claim":
            value.update(status="deployed", secure_ready=True)
        elif change == "access_cell":
            value["resource_access"]["confirmation_truth"]["access"]["agent"] = "r"
        else:
            value["rows"] = [{"fixture_member": True}]
        changed = json.dumps(value).encode()
    assert "unapproved_document_bytes" in _inspect("examples/agent_harness_policy.json", changed)


@pytest.mark.parametrize("name,reason", [
    ("examples/unreviewed_policy.json", "example_contains_unrecognized_data"),
    ("examples/nested/agent_harness_policy.json", "example_contains_unrecognized_data"),
    ("examples/Agent_harness_policy.json", "example_contains_unrecognized_data"),
    ("docs/agent_harness_policy.json", "unapproved_JSON_artifact"),
    ("shadow_zoo/examples/agent_harness_policy.json", "unapproved_JSON_artifact"),
    ("agent_harness_policy.json", "unapproved_JSON_artifact"),
    ("examples/truth.json", "runtime_or_truth_artifact"),
])
def test_agent_harness_example_permission_does_not_extend_to_other_paths(public_copy, name, reason):
    from shadow_zoo.release_audit import _inspect

    raw = (public_copy / "examples/agent_harness_policy.json").read_bytes()
    assert reason in _inspect(name, raw)


@pytest.mark.parametrize("entry,reason", [
    ("shadow_zoo/examples/agent_harness_policy.json", "unapproved_JSON_artifact"),
    ("examples/agent_harness_policy.json", "unrecognized_wheel_payload"),
])
def test_agent_harness_source_example_does_not_approve_wheel_payload(
    public_copy, tmp_path, entry, reason
):
    import zipfile

    raw = (public_copy / "examples/agent_harness_policy.json").read_bytes()
    wheel = tmp_path / "unapproved-contract.whl"
    with zipfile.ZipFile(wheel, "w") as archive:
        archive.writestr(entry, raw)
    assert {"path": entry, "reason": reason} in audit(public_copy, wheel)["findings"]


def test_agent_harness_example_permission_keeps_global_secret_rejection(public_copy):
    import json

    from shadow_zoo.release_audit import _inspect

    value = json.loads((public_copy / "examples/agent_harness_policy.json").read_bytes())
    value["notes"] = "sk-" + "c" * 48
    findings = _inspect("examples/agent_harness_policy.json", json.dumps(value).encode())
    assert set(findings) >= {"secret_key_pattern", "unapproved_document_bytes"}


@pytest.mark.parametrize("marker", [
    str(Path("/") / "home" / "private" / "fixture"),
    str(Path(".local") / "private" / "fixture"),
])
def test_reviewed_contract_document_keeps_private_source_path_rejection(marker):
    import json

    from shadow_zoo.release_audit import _inspect

    findings = _inspect("examples/agent_harness_policy.json", json.dumps({"note": marker}).encode())
    assert {"unapproved_document_bytes", "example_contains_private_source_path"} <= set(findings)


# H02-W01: metadata content schema is tested separately; format permission is not approval.
def test_method_metadata_tables_preserve_technical_pass_and_owner_hold(public_copy):
    from .test_method_metadata import read_metadata

    ownership = public_copy / "docs/method_ownership.toml"
    read_metadata(ownership, public_copy)
    # Synthetic coexistence example only. Actual H07 source-demand coverage remains H07-W01.
    demand = public_copy / "docs/method_input_demands.toml"
    source = ownership.read_text().split("[[entries]]", 1)[0].split("[[sources]]", 2)
    first_source = "[[sources]]" + source[1]
    source_id = first_source.split('source_id = "', 1)[1].split('"', 1)[0]
    demand.write_text(
        'schema_version = "shadow-zoo-method-metadata-v1"\ntable_kind = "input_demands"\n'
        + first_source
        + '\n[[entries]]\nsetting_id = "fixture.demand"\noperation = "fixture"\n'
        'classification = "repository_original"\nreview_status = "source_static_only"\n'
        'reason = "Synthetic schema coexistence fixture; no actual H07 coverage"\n'
        'next_condition = "H07-W01 source-traces all actual demand rows"\n'
        f'source_ids = ["{source_id}"]\nrequired_roles = ["background"]\n'
        'calculation_columns = ["feature"]\ntie_order_columns = []\nfit_reference = "background"\n'
        'uses_query_batch = false\nneeds_model = false\nneeds_auxiliary = false\n'
        'output_identity = "ordered_query"\npanel_scope = "individual"\n'
        'fixture_conditions = ["required column absent"]\n'
        'oracle_expectations = ["H07-W02 will reject before execution"]\n'
    )
    read_metadata(demand, public_copy)
    result = audit(public_copy)
    assert result["technical_tree_check_passed"]
    assert not result["publication_ready"]
    assert result["owner_license_status"] == "pending_owner_decision"
    assert result["publication_hold"] == ["owner_license_decision_and_LICENSE_required"]


def test_method_metadata_does_not_create_json_format_exception(public_copy):
    path = public_copy / "docs/unknown.json"
    path.write_text('{"schema_version": "shadow-zoo-method-metadata-v1"}')
    assert {"path": "docs/unknown.json", "reason": "unapproved_JSON_artifact"} in audit(
        public_copy
    )["findings"]


def test_exact_reviewed_json_cannot_be_renamed_to_gain_approval(public_copy):
    source = public_copy / "docs/static_review_tasks_20261017.json"
    (public_copy / "docs/renamed_catalog.json").write_bytes(source.read_bytes())
    assert {"path": "docs/renamed_catalog.json", "reason": "unapproved_JSON_artifact"} in audit(
        public_copy
    )["findings"]


# AB04-W02: literal corrupt inputs; errors never echo source lines or exception messages.
_AB04_BAD_FILES = [
    ("broken.py", b"\xff", "python_decode_error", "UnicodeDecodeError"),
    ("broken.py", b"def (\n", "python_parse_error", "SyntaxError"),
    ("broken.py", b"  x = 1\n", "python_parse_error", "IndentationError"),
    ("broken.json", b"\xff", "json_decode_error", "UnicodeDecodeError"),
    ("broken.json", b"{", "json_parse_error", "JSONDecodeError"),
    ("broken.json", b"1" * 5000, "json_parse_error", "ValueError"),
    ("broken.toml", b"\xff", "toml_decode_error", "UnicodeDecodeError"),
    ("broken.toml", b"[broken", "toml_parse_error", "TOMLDecodeError"),
]


def _ab04_tree(tmp_path):
    root = tmp_path / "tree"
    (root / "docs").mkdir(parents=True)
    (root / "docs/provenance.toml").write_bytes(
        b'[project]\nowner_license_status = "pending_owner_decision"\n'
    )
    (root / "z-secret.txt").write_bytes(b"sk-" + b"q" * 48)
    return root


def _ab04_findings(result, path):
    return [f for f in result["findings"] if f["path"] == path]


@pytest.mark.parametrize("name,content,reason,kind", _AB04_BAD_FILES)
def test_ab04_parse_failure_keeps_independent_secret(tmp_path, name, content, reason, kind):
    from shadow_zoo.release_audit import _inspect

    root = _ab04_tree(tmp_path)
    (root / name).write_bytes(content)
    result = audit(root)
    assert {"path": name, "reason": reason, "error_type": kind} in result["findings"]
    assert {"path": "z-secret.txt", "reason": "secret_key_pattern"} in result["findings"]
    assert not result["technical_tree_check_passed"] and not result["publication_ready"]
    assert reason in _inspect(name, content)
    assert all(type(item) is str for item in _inspect(name, content))


@pytest.mark.parametrize("name,digest_reason", [
    ("docs/literature_registry.json", "unapproved_document_bytes"),
    ("docs/static_review_tasks_20261017.json", "unapproved_document_bytes"),
    ("examples/agent_harness_policy.json", "unapproved_document_bytes"),
    ("schemas/dataset_provenance_v1.json", "unapproved_schema_bytes"),
])
def test_ab04_malformed_permitted_name_keeps_digest_and_secret_guards(
    tmp_path, name, digest_reason
):
    import json

    root = _ab04_tree(tmp_path)
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b'{"secret": "sk-' + b"r" * 48 + b'",')
    result = audit(root)
    reasons = {item["reason"] for item in _ab04_findings(result, name)}
    assert {digest_reason, "json_parse_error", "secret_key_pattern"} <= reasons
    assert "sk-" + "r" * 48 not in json.dumps(result)


@pytest.mark.parametrize("boundary,kind,reason", [
    ("reference", "PermissionError", "file_reference_error"),
    ("reference_guard", "ValueError", "file_reference_error"),
    ("read", "PermissionError", "file_read_error"),
    ("read", "FileNotFoundError", "file_read_error"),
])
def test_ab04_expected_reader_error_is_safe_and_does_not_invent_inventory(
    tmp_path, monkeypatch, boundary, kind, reason
):
    import builtins
    import json

    from shadow_zoo import release_audit

    root = _ab04_tree(tmp_path)
    (root / "a.txt").write_bytes(b"ordinary")
    private_message = "sk-" + "s" * 48
    exception = getattr(builtins, kind)
    if boundary.startswith("reference"):
        original = release_audit.store.reference

        def failing(path, base):
            if path.name == "a.txt":
                raise exception(private_message)
            return original(path, base)

        monkeypatch.setattr(release_audit.store, "reference", failing)
    else:
        original = Path.read_bytes

        def failing(path):
            if path.name == "a.txt":
                raise exception(private_message)
            return original(path)

        monkeypatch.setattr(Path, "read_bytes", failing)
    result = audit(root)
    assert {"path": "a.txt", "reason": reason, "error_type": kind} in result["findings"]
    assert not any(r["path"] == "a.txt" for r in result["source_inventory"])
    assert {"path": "z-secret.txt", "reason": "secret_key_pattern"} in result["findings"]
    assert private_message not in json.dumps(result)


def test_ab04_changed_read_cannot_become_a_reference(tmp_path, monkeypatch):
    from shadow_zoo import release_audit

    root = _ab04_tree(tmp_path)
    (root / "a.txt").write_bytes(b"ordinary")
    original = release_audit.store.reference

    def changed(path, base):
        ref = original(path, base)
        if path.name == "a.txt":
            ref["sha256"] = "0" * 64
        return ref

    monkeypatch.setattr(release_audit.store, "reference", changed)
    result = audit(root)
    assert {"path": "a.txt", "reason": "file_changed_during_audit"} in result["findings"]
    assert not any(r["path"] == "a.txt" for r in result["source_inventory"])


@pytest.mark.parametrize("variant", [
    "missing", "syntax", "decode", "empty", "project_type", "owner_type", "owner_empty",
    "unreadable", "symlink",
])
def test_ab04_unavailable_provenance_means_unknown_owner_and_hold(
    tmp_path, monkeypatch, variant
):
    root = _ab04_tree(tmp_path)
    path = root / "docs/provenance.toml"
    values = {
        "syntax": b"[broken", "decode": b"\xff", "empty": b"",
        "project_type": b'project = "approved"\n',
        "owner_type": b"[project]\nowner_license_status = 1\n",
        "owner_empty": b'[project]\nowner_license_status = ""\n',
    }
    if variant == "missing":
        path.unlink()
    elif variant in values:
        path.write_bytes(values[variant])
    elif variant == "unreadable":
        original = Path.read_bytes

        def unreadable(value):
            if value == path:
                raise PermissionError("unreported private details")
            return original(value)

        monkeypatch.setattr(Path, "read_bytes", unreadable)
    else:
        path.unlink()
        outside = tmp_path / "outside.toml"
        outside.write_bytes(b'[project]\nowner_license_status = "approved"\n')
        path.symlink_to(outside)
    (root / "LICENSE").write_bytes(b"Synthetic permission fixture")
    result = audit(root)
    assert result["owner_license_status"] == "unknown"
    assert not result["technical_tree_check_passed"] and not result["publication_ready"]
    assert "provenance_verification_required" in result["publication_hold"]
    assert _ab04_findings(result, "docs/provenance.toml")
    assert {"path": "z-secret.txt", "reason": "secret_key_pattern"} in result["findings"]


def _ab04_wheel(path):
    import zipfile

    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr(zipfile.ZipInfo("shadow_zoo/a.py"), b"x = 1\n")
        archive.writestr(zipfile.ZipInfo("shadow_zoo/z.txt"), b"sk-" + b"t" * 48)


@pytest.mark.parametrize("variant,reason,kind", [
    ("crc", "wheel_member_read_error", "BadZipFile"),
    ("unsupported", "wheel_member_read_error", "NotImplementedError"),
    ("encrypted", "wheel_encrypted_entry", None),
])
def test_ab04_real_bad_archive_member_does_not_erase_later_member(
    tmp_path, variant, reason, kind
):
    import struct
    import zipfile

    root = _ab04_tree(tmp_path)
    wheel = tmp_path / "fixture.whl"
    _ab04_wheel(wheel)
    content = bytearray(wheel.read_bytes())
    central = content.index(b"PK\x01\x02")
    if variant == "crc":
        with zipfile.ZipFile(wheel) as archive:
            first = archive.infolist()[0]
            offset = first.header_offset + 30 + len(first.filename.encode()) + len(first.extra)
        content[offset] ^= 1
    elif variant == "unsupported":
        content[8:10] = struct.pack("<H", 99)
        content[central + 10:central + 12] = struct.pack("<H", 99)
    else:
        content[6:8] = struct.pack("<H", 1)
        content[central + 8:central + 10] = struct.pack("<H", 1)
    wheel.write_bytes(content)
    result = audit(root, wheel)
    finding = {"path": "shadow_zoo/a.py", "reason": reason}
    if kind:
        finding["error_type"] = kind
    assert finding in result["findings"]
    assert {"path": "shadow_zoo/z.txt", "reason": "secret_key_pattern"} in result["findings"]
    assert not any(item["path"] == "shadow_zoo/a.py" for item in result["wheel_inventory"])
    assert not result["technical_tree_check_passed"]


@pytest.mark.parametrize("kind", ["PermissionError", "EOFError", "NotImplementedError",
                                  "zlib.error", "lzma.LZMAError"])
def test_ab04_expected_archive_reader_failures_preserve_other_entries(tmp_path, monkeypatch, kind):
    import builtins
    import lzma
    import zipfile
    import zlib

    root = _ab04_tree(tmp_path)
    wheel = tmp_path / "fixture.whl"
    _ab04_wheel(wheel)
    errors = {"zlib.error": zlib.error, "lzma.LZMAError": lzma.LZMAError}
    error = errors[kind] if kind in errors else getattr(builtins, kind)
    original = zipfile.ZipFile.read

    def failing(archive, member, *args, **kwargs):
        if member.filename == "shadow_zoo/a.py":
            raise error("unreported private details")
        return original(archive, member, *args, **kwargs)

    monkeypatch.setattr(zipfile.ZipFile, "read", failing)
    result = audit(root, wheel)
    assert {"path": "shadow_zoo/a.py", "reason": "wheel_member_read_error",
            "error_type": error.__name__} in result["findings"]
    assert {"path": "shadow_zoo/z.txt", "reason": "secret_key_pattern"} in result["findings"]


@pytest.mark.parametrize("variant,kind", [("missing", "FileNotFoundError"),
                                         ("corrupt", "BadZipFile")])
def test_ab04_archive_open_error_preserves_source_findings(tmp_path, variant, kind):
    root = _ab04_tree(tmp_path)
    wheel = tmp_path / "fixture.whl"
    if variant == "corrupt":
        wheel.write_bytes(b"not a zip")
    result = audit(root, wheel)
    assert {"path": str(wheel), "reason": "wheel_read_error", "error_type": kind} in result[
        "findings"
    ]
    assert {"path": "z-secret.txt", "reason": "secret_key_pattern"} in result["findings"]
    assert not result["technical_tree_check_passed"]


@pytest.mark.parametrize("boundary", ["python", "json", "toml", "read", "reference",
                                     "archive_open", "archive_read"])
def test_ab04_unknown_implementation_errors_propagate(tmp_path, monkeypatch, boundary):
    import ast
    import json
    import tomllib
    import zipfile

    from shadow_zoo import release_audit

    root = _ab04_tree(tmp_path)
    wheel = None

    def bug(*args, **kwargs):
        raise RuntimeError("synthetic programming bug")

    if boundary == "python":
        (root / "a.py").write_bytes(b"x = 1\n")
        monkeypatch.setattr(ast, "parse", bug)
    elif boundary == "json":
        (root / "a.json").write_bytes(b"{}")
        monkeypatch.setattr(json, "loads", bug)
    elif boundary == "toml":
        monkeypatch.setattr(tomllib, "loads", bug)
    elif boundary == "read":
        monkeypatch.setattr(Path, "read_bytes", bug)
    elif boundary == "reference":
        monkeypatch.setattr(release_audit.store, "reference", bug)
    else:
        wheel = tmp_path / "fixture.whl"
        _ab04_wheel(wheel)
        if boundary == "archive_open":
            monkeypatch.setattr(zipfile, "ZipFile", bug)
        else:
            monkeypatch.setattr(zipfile.ZipFile, "read", bug)
    with pytest.raises(RuntimeError, match="synthetic programming bug"):
        audit(root, wheel)


def test_ab04_cli_failed_audit_is_structured_exit_two_and_writes_no_receipt(
    tmp_path, monkeypatch, capsys
):
    import json
    import sys

    from shadow_zoo.__main__ import main

    root = _ab04_tree(tmp_path)
    (root / "a.json").write_bytes(b"{")
    (root / "docs/provenance.toml").unlink()
    before = {p.relative_to(root): p.read_bytes() for p in root.rglob("*") if p.is_file()}
    monkeypatch.setattr(sys, "argv", ["shadow-zoo", "release-audit", "--project", str(root)])
    with pytest.raises(SystemExit) as error:
        main()
    assert error.value.code == 2
    captured = capsys.readouterr()
    result = json.loads(captured.out)
    assert captured.err == ""
    assert not result["technical_tree_check_passed"]
    assert result["owner_license_status"] == "unknown" and not result["publication_ready"]
    assert {p.relative_to(root): p.read_bytes() for p in root.rglob("*") if p.is_file()} == before
    assert not list(root.rglob("*receipt*"))
    assert "sk-" + "q" * 48 not in captured.out


def test_ab04_valid_owner_license_and_readable_tree_preserve_existing_success_contract(tmp_path):
    root = _ab04_tree(tmp_path)
    (root / "z-secret.txt").unlink()
    (root / "docs/provenance.toml").write_bytes(b'[project]\nowner_license_status = "approved"\n')
    (root / "LICENSE").write_bytes(b"Synthetic owner permission fixture, no real approval")
    result = audit(root)
    assert result["technical_tree_check_passed"] and result["publication_ready"]
    assert result["publication_hold"] == [] and result["owner_license_status"] == "approved"


def test_actual_input_demands_coexist_with_ownership_and_retain_publication_hold(public_copy):
    from .test_method_metadata import read_metadata

    owner = read_metadata(public_copy / "docs/method_ownership.toml", public_copy)
    demand = read_metadata(public_copy / "docs/method_input_demands.toml", public_copy)
    assert {entry["setting_id"] for entry in owner["entries"]} <= {
        entry["setting_id"] for entry in demand["entries"]
    }
    result = audit(public_copy)
    assert result["technical_tree_check_passed"]
    assert not result["publication_ready"]
    assert result["owner_license_status"] == "pending_owner_decision"
    assert result["publication_hold"] == ["owner_license_decision_and_LICENSE_required"]


def test_input_demands_add_no_json_or_private_payload_permission(public_copy):
    unknown = public_copy / "docs/input_demand_payload.json"
    unknown.write_text('{"schema_version":"shadow-zoo-method-metadata-v1"}')
    assert {"path": "docs/input_demand_payload.json", "reason": "unapproved_JSON_artifact"} in (
        audit(public_copy)["findings"]
    )
