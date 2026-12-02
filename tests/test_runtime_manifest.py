"""Project-original declared-runtime fixtures; no trained method or private data."""

from __future__ import annotations

import copy
import importlib
import importlib.machinery
import importlib.util
import io
import json
import platform
import shutil
import sys
import zipfile
from contextlib import contextmanager
from pathlib import Path

import pytest

from shadow_zoo import artifacts
from shadow_zoo.contracts import ArtifactRef
from shadow_zoo.runtime_manifest import (
    RuntimeManifest,
    capture_runtime_manifest,
    package_module_bindings,
    restore_runtime_manifest,
    verify_active_python,
    verify_loaded_runtime,
    verify_physical_runtime,
    verify_runtime_manifest,
)


@pytest.fixture(autouse=True)
def declared_runtime_uses_source_without_ambient_bytecode(monkeypatch):
    """These exact-source fixtures do not declare generated pyc as runtime artifacts."""
    monkeypatch.setattr(sys, "dont_write_bytecode", True)
    monkeypatch.setenv("PYTHONDONTWRITEBYTECODE", "1")


def write(root, name, content):
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
    return artifacts.reference(path, root)


def wheel_bytes(source, *, name="probe-pkg", version="1.0", extra=None):
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w") as archive:
        files = {
            p.relative_to(source / "site").as_posix(): p.read_bytes()
            for p in sorted((source / "site/probe_pkg").rglob("*"))
            if p.is_file()
        }
        files["probe_pkg-1.0.dist-info/METADATA"] = (
            f"Metadata-Version: 2.1\nName: {name}\nVersion: {version}\n\n".encode()
        )
        files["probe_pkg-1.0.dist-info/WHEEL"] = (
            b"Wheel-Version: 1.0\nRoot-Is-Purelib: true\nTag: py3-none-any\n"
        )
        files.update(extra or {})
        for key, content in files.items():
            info = zipfile.ZipInfo(key, (2020, 1, 1, 0, 0, 0))
            archive.writestr(info, content)
    return stream.getvalue()


def fixture_document(root, *, custom=True, factory=False):
    write(root, "site/probe_pkg/__init__.py", b"from .helper import answer\n")
    helper = (
        b"import json\nfrom pathlib import Path\n\ndef answer():\n"
        b"    return json.loads(Path(__file__).with_name('data.json').read_text())['answer']\n"
        if custom
        else b"def answer():\n    return 17\n"
    )
    write(root, "site/probe_pkg/helper.py", helper)
    asset = write(root, "site/probe_pkg/data.json", b'{"answer":17}\n') if custom else None
    modules = package_module_bindings(root, "site/probe_pkg", "site")
    layout = {
        "schema_version": "shadow-zoo-module-layout-v2",
        "logical_root": "site",
        "module_prefix": "probe_pkg",
        "modules": [
            {k: m[k] for k in ("logical_module", "relative_path", "kind")} for m in modules
        ],
    }
    layout_ref = write(root, "metadata/layout.json", artifacts.json_bytes(layout))
    lock = write(root, "metadata/uv.lock", b"version = 1\n")
    build = write(root, "metadata/pyproject.toml", b'[project]\nname="probe-pkg"\nversion="1.0"\n')
    interpreter = write(root, "runtime/python.bin", b"nonexecuted interpreter-artifact fixture\n")
    wheel = write(root, "wheels/probe_pkg-1.0-py3-none-any.whl", wheel_bytes(root))
    assets = (
        [
            {
                "logical_id": "data",
                "relative_path": asset["path"],
                "sha256": asset["sha256"],
                "bytes": asset["bytes"],
                "media_type": "application/json",
                "visibility": "public",
            }
        ]
        if asset
        else []
    )
    factories = []
    if factory:
        params = write(root, "metadata/factory.json", b'{"mode":"fixture"}\n')
        factories = [
            {
                "factory_id": "fixture",
                "module": "probe_pkg.helper",
                "qualname": "answer",
                "params_ref": params,
                "asset_refs": [asset] if asset else [],
                "source_refs": [
                    {
                        "path": modules[1]["relative_path"],
                        "sha256": modules[1]["sha256"],
                        "bytes": modules[1]["bytes"],
                    }
                ],
                "allowed_stages": ["predict"],
            }
        ]
    return {
        "schema_version": "shadow-zoo-runtime-manifest-v2",
        "python": {
            "implementation": platform.python_implementation(),
            "version": platform.python_version(),
            "abi_tag": sys.implementation.cache_tag,
            "byteorder": sys.byteorder,
            "interpreter_ref": interpreter,
        },
        "modules": modules,
        "assets": assets,
        "dependencies": [
            {"distribution": "probe-pkg", "version": "1.0", "wheel_ref": wheel, "native_refs": []}
        ],
        "lock_ref": lock,
        "build_config_ref": build,
        "backend_factories": factories,
        "origin_policy": [
            {"logical_root": "site", "module_prefix": "probe_pkg", "layout_ref": layout_ref}
        ],
        "closure_status": "declared_closure",
    }


@pytest.fixture
def document(tmp_path):
    return fixture_document(tmp_path)


@contextmanager
def loaded(root):
    assert not any(n == "probe_pkg" or n.startswith("probe_pkg.") for n in sys.modules)
    original = list(sys.path)
    sys.path.insert(0, str(root / "site"))
    importlib.invalidate_caches()
    try:
        module = importlib.import_module("probe_pkg")
        yield module
    finally:
        sys.path[:] = original
        for name in list(sys.modules):
            if name == "probe_pkg" or name.startswith("probe_pkg."):
                del sys.modules[name]
        importlib.invalidate_caches()


@pytest.mark.parametrize("path", ["/a", "../a", "a/../b", "a//b", "./a", "a\\b", "a/", ""])
def test_artifact_ref_rejects_unsafe_path(path):
    with pytest.raises(ValueError):
        ArtifactRef(path, "0" * 64, 1)


@pytest.mark.parametrize(
    "value",
    [
        {"path": "a", "sha256": "0" * 64, "bytes": True},
        {"path": "a", "sha256": "A" * 64, "bytes": 1},
        {"path": "a", "sha256": "0" * 64, "bytes": -1},
        {"path": "a", "sha256": "0" * 64, "bytes": 1, "origin": "extra"},
    ],
)
def test_artifact_ref_closed_wire_and_size(value):
    with pytest.raises(ValueError):
        ArtifactRef.from_dict(value)


def test_frozen_manifest_and_common_ref_are_detached(document):
    manifest = RuntimeManifest.from_dict(document)
    original = manifest.digest
    document["modules"][0]["bytes"] = 0
    detached = manifest.as_dict()
    detached["python"]["version"] = "mutated"
    assert manifest.digest == original
    assert RuntimeManifest.from_dict(manifest.as_dict()).digest == original
    ref = manifest.references()[0]
    assert type(ref) is ArtifactRef
    assert ArtifactRef.from_dict(ref.as_dict()) == ref
    with pytest.raises(AttributeError):
        ref.path = "changed"


@pytest.mark.parametrize("change", ["unknown_field", "schema", "closure", "missing_field"])
def test_manifest_unknown_schema_fields_fail(document, change):
    if change == "unknown_field":
        document["extra"] = True
    elif change == "schema":
        document["schema_version"] = "v1"
    elif change == "closure":
        document["closure_status"] = "complete_automatic"
    else:
        del document["lock_ref"]
    with pytest.raises(ValueError):
        RuntimeManifest.from_dict(document)


@pytest.mark.parametrize(
    "custom", [False, True], ids=["pure_builtin_fixture", "helper_json_custom"]
)
def test_capture_restore_and_real_import_without_original_fixture_source(tmp_path, custom):
    source = tmp_path / "original"
    manifest = RuntimeManifest.from_dict(fixture_document(source, custom=custom))
    snapshot, restored = tmp_path / "snapshot", tmp_path / "restored"
    result = capture_runtime_manifest(manifest, source, snapshot)
    assert not result["automatic_import_closure"]
    assert not result["origins_verified"] and not result["active_interpreter_verified"]
    shutil.rmtree(source)
    assert not source.exists()
    restore_runtime_manifest(manifest, snapshot, restored)
    with loaded(restored) as module:
        assert module.answer() == 17
        observed = verify_loaded_runtime(manifest, restored)
        assert observed["origins_verified"]
        assert observed["origin_observation_source"] == "sys.modules_spec_file_and_package_path"
        assert set(observed["module_distributions"]) == {"probe_pkg", "probe_pkg.helper"}


def test_public_capture_rejects_private_but_explicit_readonly_audit_can_verify(document, tmp_path):
    document["assets"][0]["visibility"] = "private"
    manifest = RuntimeManifest.from_dict(document)  # T08 parse permits private declaration
    with pytest.raises(ValueError, match="private_assets"):
        verify_runtime_manifest(manifest, tmp_path)
    assert (
        verify_runtime_manifest(manifest, tmp_path, visibility="private")["visibility_scope"]
        == "private"
    )
    with pytest.raises(ValueError, match="private_assets"):
        capture_runtime_manifest(manifest, tmp_path, tmp_path / "new")
    assert not (tmp_path / "new").exists()


@pytest.mark.parametrize("target", ["asset", "wheel", "lock", "build", "interpreter", "module"])
def test_exact_byte_identity_rejects_mutation_even_same_wheel_version(document, tmp_path, target):
    manifest = RuntimeManifest.from_dict(document)
    path = {
        "asset": document["assets"][0]["relative_path"],
        "wheel": document["dependencies"][0]["wheel_ref"]["path"],
        "lock": document["lock_ref"]["path"],
        "build": document["build_config_ref"]["path"],
        "interpreter": document["python"]["interpreter_ref"]["path"],
        "module": document["modules"][1]["relative_path"],
    }[target]
    p = tmp_path / path
    data = p.read_bytes()
    p.write_bytes(bytes([data[0] ^ 1]) + data[1:])  # same byte length
    with pytest.raises(ValueError):
        verify_runtime_manifest(manifest, tmp_path)


@pytest.mark.parametrize("change", ["name", "version"])
def test_actual_wheel_metadata_identity_not_only_file_name(document, tmp_path, change):
    content = wheel_bytes(
        tmp_path,
        name="other" if change == "name" else "probe-pkg",
        version="9.0" if change == "version" else "1.0",
    )
    document["dependencies"][0]["wheel_ref"] = write(tmp_path, "wheels/other.whl", content)
    with pytest.raises(ValueError, match="wheel_distribution_identity"):
        verify_runtime_manifest(RuntimeManifest(document), tmp_path)


def test_same_version_new_wheel_requires_new_manifest_identity(document, tmp_path):
    old = RuntimeManifest(document)
    new_wheel = wheel_bytes(tmp_path, extra={"probe_pkg/unused.txt": b"new build bytes"})
    document["dependencies"][0]["wheel_ref"] = write(tmp_path, "wheels/new-build.whl", new_wheel)
    new = RuntimeManifest(document)
    assert new.digest != old.digest
    assert new.as_dict()["dependencies"][0]["version"] == "1.0"
    verify_runtime_manifest(new, tmp_path)


@pytest.mark.parametrize("change", ["logical", "path", "parent", "traversal"])
def test_module_duplicate_layout_and_missing_parent_rejected(document, tmp_path, change):
    if change == "logical":
        document["modules"].append(copy.deepcopy(document["modules"][0]))
    elif change == "path":
        document["modules"][1]["relative_path"] = document["modules"][0]["relative_path"]
    elif change == "parent":
        document["modules"] = document["modules"][1:]
    else:
        document["modules"][0]["relative_path"] = "site/../private.py"
    with pytest.raises(ValueError):
        if change == "parent":
            # Missing physical ancestor is not invented; oldlayout stilldeclaresit.
            verify_runtime_manifest(RuntimeManifest(document), tmp_path)
        else:
            RuntimeManifest(document)


def test_declared_layout_roster_must_match_actual_binding_order(document, tmp_path):
    layout = artifacts.parse_checked_json((tmp_path / "metadata/layout.json").read_bytes())
    layout["modules"].reverse()
    document["origin_policy"][0]["layout_ref"] = write(
        tmp_path, "metadata/layout2.json", artifacts.json_bytes(layout)
    )
    with pytest.raises(ValueError, match="layout_roster"):
        verify_runtime_manifest(RuntimeManifest(document), tmp_path)


@pytest.mark.parametrize("where", ["leaf", "ancestor"])
def test_symlinks_never_followed(document, tmp_path, where):
    if where == "leaf":
        leaf = tmp_path / document["assets"][0]["relative_path"]
        outside = tmp_path / "outside.json"
        leaf.rename(outside)
        leaf.symlink_to(outside)
    else:
        package = tmp_path / "site/probe_pkg"
        package.rename(tmp_path / "outside")
        package.symlink_to(tmp_path / "outside", target_is_directory=True)
    with pytest.raises(ValueError):
        verify_runtime_manifest(RuntimeManifest(document), tmp_path)


def test_missing_asset_stops_before_any_destination_is_created(document, tmp_path):
    (tmp_path / document["assets"][0]["relative_path"]).unlink()
    destination = tmp_path / "new"
    with pytest.raises(ValueError):
        capture_runtime_manifest(RuntimeManifest(document), tmp_path, destination)
    assert not destination.exists()


def test_existing_destination_and_symlink_parent_are_not_written(document, tmp_path):
    manifest = RuntimeManifest(document)
    destination = tmp_path / "existing"
    destination.mkdir()
    with pytest.raises(FileExistsError):
        capture_runtime_manifest(manifest, tmp_path, destination)
    (tmp_path / "link").symlink_to(destination, target_is_directory=True)
    with pytest.raises(ValueError, match="destination_ancestor"):
        capture_runtime_manifest(manifest, tmp_path, tmp_path / "link/child")
    assert list(destination.iterdir()) == []


def test_caller_supplied_origin_map_is_not_claimed_as_actual_import(document, tmp_path):
    origins = {m["logical_module"]: tmp_path / m["relative_path"] for m in document["modules"]}
    result = verify_runtime_manifest(RuntimeManifest(document), tmp_path, observed_origins=origins)
    assert result["supplied_origin_paths_matched"] and not result["origins_verified"]
    assert result["origin_observation_source"] == "caller_supplied_paths"
    origins["probe_pkg.unknown"] = tmp_path / "site/probe_pkg/unknown.py"
    with pytest.raises(ValueError, match="observed_module"):
        verify_runtime_manifest(RuntimeManifest(document), tmp_path, observed_origins=origins)


@pytest.mark.parametrize("change", ["spec", "file", "parent_path", "missing", "extra_helper"])
def test_real_loaded_module_origin_and_undeclared_helper_fail_closed(document, tmp_path, change):
    manifest = RuntimeManifest(document)
    with loaded(tmp_path) as module:
        helper = sys.modules["probe_pkg.helper"]
        if change == "spec":
            helper.__spec__.origin = str(tmp_path / "other.py")
        elif change == "file":
            helper.__file__ = str(tmp_path / "other.py")
        elif change == "parent_path":
            module.__path__.append(str(tmp_path / "other"))
        elif change == "missing":
            del sys.modules["probe_pkg.helper"]
        else:
            write(tmp_path, "site/probe_pkg/extra.py", b"value = 'undeclared helper'\n")
            importlib.import_module("probe_pkg.extra")
        with pytest.raises(ValueError):
            verify_loaded_runtime(manifest, tmp_path)


@pytest.mark.parametrize("change", ["unknown_source", "unknown_asset", "stage", "params"])
def test_factory_declarations_never_infer_or_substitute_missing_dependencies(tmp_path, change):
    document = fixture_document(tmp_path, factory=True)
    factory = document["backend_factories"][0]
    if change == "unknown_source":
        factory["source_refs"][0] = dict(factory["source_refs"][0], path="site/unknown.py")
    elif change == "unknown_asset":
        factory["asset_refs"][0] = dict(factory["asset_refs"][0], path="unknown.json")
    elif change == "stage":
        factory["allowed_stages"] = ["unknown_stage"]
    else:
        factory["params_ref"] = write(tmp_path, "metadata/invalid-params.json", b"[]\n")
    with pytest.raises(ValueError):
        verify_runtime_manifest(RuntimeManifest(document), tmp_path)


def test_valid_factory_is_byte_bound_but_never_executed(tmp_path):
    manifest = RuntimeManifest(fixture_document(tmp_path, factory=True))
    assert verify_runtime_manifest(manifest, tmp_path)["closure_status"] == "declared_closure"
    assert "probe_pkg" not in sys.modules


def test_duplicate_key_json_and_conflicting_reference_alias_rejected(document, tmp_path):
    ref = write(tmp_path, "metadata/duplicate.json", b'{"schema_version":1,"schema_version":2}')
    with pytest.raises(ValueError, match="duplicate_json_key"):
        RuntimeManifest.read(tmp_path, ref)
    document["lock_ref"] = dict(document["build_config_ref"], sha256="0" * 64)
    with pytest.raises(ValueError, match="conflicting_reference_alias"):
        RuntimeManifest(document)


def test_native_used_file_must_match_owning_wheel(document, tmp_path):
    name = "site/probe_pkg/native" + importlib.machinery.EXTENSION_SUFFIXES[0]
    native = write(tmp_path, name, b"opaque nonexecuted native-file fixture\n")
    document["dependencies"][0]["native_refs"] = [native]
    document["dependencies"][0]["wheel_ref"] = write(
        tmp_path, "wheels/native.whl", wheel_bytes(tmp_path)
    )
    assert verify_runtime_manifest(RuntimeManifest(document), tmp_path)["dependency_count"] == 1
    changed = copy.deepcopy(document)
    changed["dependencies"][0]["wheel_ref"] = write(
        tmp_path,
        "wheels/native-other.whl",
        wheel_bytes(tmp_path, extra={name[5:]: b"different native bytes"}),
    )
    with pytest.raises(ValueError, match="native_artifact"):
        verify_runtime_manifest(RuntimeManifest(changed), tmp_path)


def test_full_package_collection_keeps_helpers_and_same_basename_distinct(tmp_path):
    fixture_document(tmp_path)
    write(tmp_path, "site/other_pkg/__init__.py", b"value=31\n")
    first = package_module_bindings(tmp_path, "site/probe_pkg", "site")
    second = package_module_bindings(tmp_path, "site/other_pkg", "site")
    assert [m["logical_module"] for m in first] == ["probe_pkg", "probe_pkg.helper"]
    assert second[0]["logical_module"] == "other_pkg"
    assert first[0]["relative_path"] != second[0]["relative_path"]


def test_active_interpreter_requires_actual_binary_not_only_matching_version(document, tmp_path):
    manifest = RuntimeManifest(document)
    with pytest.raises(ValueError, match="interpreter_bytes"):
        verify_active_python(manifest)
    executable = Path(sys._base_executable)
    ref = artifacts.reference(executable, executable.parent)
    document["python"]["interpreter_ref"] = dict(ref, path="runtime/python.bin")
    assert verify_active_python(RuntimeManifest(document))["active_interpreter_verified"]
    document["python"]["version"] = "0.0.0"
    with pytest.raises(ValueError, match="python_identity"):
        verify_active_python(RuntimeManifest(document))


def test_direct_optin_runner_and_distribution_wrappers(document, tmp_path, monkeypatch, capsys):
    from shadow_zoo import runner

    manifest = RuntimeManifest(document)
    ref = write(tmp_path, "runtime-manifest.json", artifacts.json_bytes(manifest.as_dict()))
    assert runner.verify_runtime_v2(tmp_path, ref)["module_count"] == 2
    # runtime-manifest.json is metadata, not recursively captured as an input ref.
    assert runner.capture_runtime_v2(tmp_path, ref, tmp_path / "captured")["captured"]
    import os

    script = Path(os.environ.get(
        "T04_DISTRIBUTION_SCRIPT", Path(__file__).parents[1] / "scripts/verify_distribution.py"
    ))
    spec = importlib.util.spec_from_file_location("t04_distribution", script)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module.verify_runtime_snapshot(tmp_path, ref)["module_count"] == 2
    monkeypatch.setattr(
        sys,
        "argv",
        [
            str(script),
            "--runtime-snapshot-root",
            str(tmp_path),
            "--runtime-manifest-ref",
            json.dumps(ref),
        ],
    )
    module.main()
    assert json.loads(capsys.readouterr().out)["automatic_import_closure"] is False
    bad_ref = dict(ref, sha256="0" * 64)
    for call in (runner.verify_runtime_v2, module.verify_runtime_snapshot):
        with pytest.raises(ValueError):
            call(tmp_path, bad_ref)




def test_explicit_undeclared_local_helper_stops_before_use_without_substitution(document, tmp_path):
    write(
        tmp_path,
        "site/probe_pkg/helper.py",
        b"import probe_pkg.unknown\ndef answer():\n    return 17\n",
    )
    document["modules"] = package_module_bindings(tmp_path, "site/probe_pkg", "site")
    document["dependencies"][0]["wheel_ref"] = write(
        tmp_path, "wheels/with-unknown.whl", wheel_bytes(tmp_path)
    )
    # Names/layout are unchanged; the source digest is intentionally a new setting.
    # Declared capture is not import completeness. G05 owns source-bound applicability.
    snapshot = tmp_path / "snapshot"
    capture_runtime_manifest(RuntimeManifest(document), tmp_path, snapshot)
    shutil.rmtree(tmp_path / "site")
    with pytest.raises(ModuleNotFoundError) as error:
        with loaded(snapshot):
            pytest.fail("Unknown needed helper must stop before any method use")
    assert error.value.name == "probe_pkg.unknown"


def test_undeclared_external_helper_is_unavailable_after_source_removal(tmp_path):
    source = tmp_path / "original"
    document = fixture_document(source, custom=False)
    write(source, "site/outside_helper.py", b"value=17\n")
    write(
        source,
        "site/probe_pkg/helper.py",
        b"from outside_helper import value\ndef answer():\n    return value\n",
    )
    document["modules"] = package_module_bindings(source, "site/probe_pkg", "site")
    document["dependencies"][0]["wheel_ref"] = write(
        source, "wheels/with-outside.whl", wheel_bytes(source)
    )
    manifest = RuntimeManifest(document)
    snapshot = tmp_path / "snapshot"
    capture_runtime_manifest(manifest, source, snapshot)
    shutil.rmtree(source)
    assert not source.exists() and not (snapshot / "site/outside_helper.py").exists()
    with pytest.raises(ModuleNotFoundError, match="outside_helper"):
        with loaded(snapshot):
            pytest.fail("missing dependency must stop; no alternative method")


def test_cached_bytecode_not_promoted_to_source_execution_proof(document, tmp_path):
    manifest = RuntimeManifest(document)
    with loaded(tmp_path):
        helper = sys.modules["probe_pkg.helper"]
        cached = Path(helper.__cached__)
        cached.parent.mkdir(exist_ok=True)
        cached.write_bytes(b"unbound bytecode")
        with pytest.raises(ValueError, match="cached_bytecode"):
            verify_loaded_runtime(manifest, tmp_path)


@pytest.mark.parametrize("changed", ["module", "asset", "native", "unloaded"])
def test_explicit_actual_runtime_roots_bind_loaded_bytes_not_just_captured_wheel(tmp_path, changed):
    source = tmp_path / "actual"
    document = fixture_document(source)
    write(source, "site/probe_pkg/unused.py", b"value=43\n")
    document["modules"] = package_module_bindings(source, "site/probe_pkg", "site")
    layout = {
        "schema_version": "shadow-zoo-module-layout-v2",
        "logical_root": "site",
        "module_prefix": "probe_pkg",
        "modules": [
            {k: m[k] for k in ("logical_module", "relative_path", "kind")}
            for m in document["modules"]
        ],
    }
    document["origin_policy"][0]["layout_ref"] = write(
        source, "metadata/lazy-layout.json", artifacts.json_bytes(layout)
    )
    native = write(
        source, "site/probe_pkg/linked-library.so", b"opaque nonloaded native dependency bytes\n"
    )
    document["dependencies"][0]["native_refs"] = [native]
    document["dependencies"][0]["wheel_ref"] = write(
        source, "wheels/with-native.whl", wheel_bytes(source)
    )
    manifest = RuntimeManifest(document)
    snapshot = tmp_path / "snapshot"
    capture_runtime_manifest(manifest, source, snapshot)
    with loaded(source):
        roots = {"site": source / "site"}
        result = verify_loaded_runtime(
            manifest,
            snapshot,
            origin_roots=roots,
            required_modules=("probe_pkg", "probe_pkg.helper"),
        )
        assert result["active_module_bytes_verified"] and result["origins_verified"]
        assert not result["stdlib_closure_verified"]
        assert result["active_asset_ids"] == ["data"]
        assert result["active_native_file_count"] == 1
        assert not result["native_libraries_loaded_verified"]
        relative = {
            "module": "site/probe_pkg/helper.py",
            "asset": "site/probe_pkg/data.json",
            "native": "site/probe_pkg/linked-library.so",
            "unloaded": "site/probe_pkg/unused.py",
        }[changed]
        path = source / relative
        data = path.read_bytes()
        path.write_bytes(bytes([data[0] ^ 1]) + data[1:])
        with pytest.raises(ValueError):
            verify_loaded_runtime(
                manifest,
                snapshot,
                origin_roots=roots,
                required_modules=("probe_pkg", "probe_pkg.helper"),
            )


def test_same_source_root_can_hold_disjoint_module_prefixes(tmp_path):
    document = fixture_document(tmp_path)
    write(tmp_path, "site/other_pkg/__init__.py", b"value=31\n")
    other = package_module_bindings(tmp_path, "site/other_pkg", "site")
    document["modules"].extend(other)
    layout = {
        "schema_version": "shadow-zoo-module-layout-v2",
        "logical_root": "site",
        "module_prefix": "other_pkg",
        "modules": [{k: m[k] for k in ("logical_module", "relative_path", "kind")} for m in other],
    }
    document["origin_policy"].append(
        {
            "logical_root": "site",
            "module_prefix": "other_pkg",
            "layout_ref": write(tmp_path, "metadata/other.json", artifacts.json_bytes(layout)),
        }
    )
    assert verify_runtime_manifest(RuntimeManifest(document), tmp_path)["module_count"] == 3


def test_partial_active_roster_never_shrinks_full_declared_file_verification(tmp_path):
    document = fixture_document(tmp_path)
    write(tmp_path, "site/probe_pkg/unused.py", b"value=43\n")
    document["modules"] = package_module_bindings(tmp_path, "site/probe_pkg", "site")
    layout = {
        "schema_version": "shadow-zoo-module-layout-v2",
        "logical_root": "site",
        "module_prefix": "probe_pkg",
        "modules": [
            {k: m[k] for k in ("logical_module", "relative_path", "kind")}
            for m in document["modules"]
        ],
    }
    document["origin_policy"][0]["layout_ref"] = write(
        tmp_path, "metadata/all.json", artifacts.json_bytes(layout)
    )
    document["dependencies"][0]["wheel_ref"] = write(
        tmp_path, "wheels/all.whl", wheel_bytes(tmp_path)
    )
    manifest = RuntimeManifest(document)
    with loaded(tmp_path):
        with pytest.raises(ValueError, match="missing_loaded_module"):
            verify_loaded_runtime(manifest, tmp_path)
        result = verify_loaded_runtime(
            manifest, tmp_path, required_modules=("probe_pkg", "probe_pkg.helper")
        )
        assert result["active_module_count"] == 2 and result["module_count"] == 3
        assert not result["all_declared_modules_loaded"]
        write(tmp_path, "site/probe_pkg/unused.py", b"changed unused file\n")
        with pytest.raises(ValueError):
            verify_loaded_runtime(
                manifest, tmp_path, required_modules=("probe_pkg", "probe_pkg.helper")
            )


@pytest.mark.parametrize("required", [(), ("probe_pkg", "probe_pkg"), ("unknown",)])
def test_active_required_roster_is_explicit_unique_and_declared(document, tmp_path, required):
    with loaded(tmp_path):
        with pytest.raises(ValueError):
            verify_loaded_runtime(RuntimeManifest(document), tmp_path, required_modules=required)


@pytest.mark.parametrize("directory", ["invocations", "execution_status"])
def test_known_execution_observations_are_not_runtime_science_inputs(document, tmp_path, directory):
    reference = write(tmp_path, directory + "/event.json", b'{"wall_seconds":1}\n')
    document["build_config_ref"] = reference
    with pytest.raises(ValueError, match="private_runtime_reference"):
        verify_runtime_manifest(RuntimeManifest(document), tmp_path)


@pytest.mark.parametrize(
    "package", [False, True], ids=["native_module_bytes", "native_package_bytes"]
)
def test_native_binding_layout_and_wheel_identity_without_loading_extension(tmp_path, package):
    document = fixture_document(tmp_path)
    suffix = importlib.machinery.EXTENSION_SUFFIXES[0]
    relative = "site/probe_pkg/native" + ("/__init__" if package else "") + suffix
    reference = write(
        tmp_path, relative, b"opaque extension bytes; no executable backend claimed\n"
    )
    document["modules"].append(
        {
            "logical_module": "probe_pkg.native",
            "relative_path": relative,
            "sha256": reference["sha256"],
            "bytes": reference["bytes"],
            "kind": "native_extension",
        }
    )
    layout = {
        "schema_version": "shadow-zoo-module-layout-v2",
        "logical_root": "site",
        "module_prefix": "probe_pkg",
        "modules": [
            {k: m[k] for k in ("logical_module", "relative_path", "kind")}
            for m in document["modules"]
        ],
    }
    document["origin_policy"][0]["layout_ref"] = write(
        tmp_path, "metadata/native-layout.json", artifacts.json_bytes(layout)
    )
    document["dependencies"][0]["native_refs"] = [reference]
    document["dependencies"][0]["wheel_ref"] = write(
        tmp_path, "wheels/native-layout.whl", wheel_bytes(tmp_path)
    )
    result = verify_runtime_manifest(RuntimeManifest(document), tmp_path)
    assert result["module_distributions"]["probe_pkg.native"]["distribution"] == "probe-pkg"
    assert not result["origins_verified"]  # no extension import/ELF/backend fidelity claim


def test_physical_observer_reports_every_unclassified_name_without_admitting_it(document, tmp_path):
    manifest = RuntimeManifest(document)
    with loaded(tmp_path):
        write(tmp_path, "site/probe_pkg/extra.py", b"value = 'unclassified'\n")
        write(tmp_path, "site/probe_pkg/another.py", b"value = 'also unclassified'\n")
        importlib.import_module("probe_pkg.extra")
        importlib.import_module("probe_pkg.another")
        result = verify_physical_runtime(manifest, tmp_path)
        assert result["physical_origins_verified"]
        assert not result["namespace_coverage_verified"] and not result["origins_verified"]
        assert result["unclassified_loaded_modules"] == ["probe_pkg.another", "probe_pkg.extra"]
        assert result["actual_declared_module_files_verified"] == 2
        assert result["declared_module_names"] == ["probe_pkg", "probe_pkg.helper"]
        assert "probe_pkg.extra" in sys.modules  # observer neverfilters/mutatesnamespace
        with pytest.raises(ValueError, match="undeclared_or_missing_loaded_module"):
            verify_loaded_runtime(manifest, tmp_path)


def test_real_namespace_ancestor_remains_unclassified_not_fake_physical_binding(tmp_path):
    document = fixture_document(tmp_path)
    write(tmp_path, "site/probe_pkg/ns/child.py", b"value=29\n")
    document["modules"] = package_module_bindings(tmp_path, "site/probe_pkg", "site")
    assert "probe_pkg.ns" not in {m["logical_module"] for m in document["modules"]}
    layout = {
        "schema_version": "shadow-zoo-module-layout-v2",
        "logical_root": "site",
        "module_prefix": "probe_pkg",
        "modules": [
            {k: m[k] for k in ("logical_module", "relative_path", "kind")}
            for m in document["modules"]
        ],
    }
    document["origin_policy"][0]["layout_ref"] = write(
        tmp_path, "metadata/namespace.json", artifacts.json_bytes(layout)
    )
    document["dependencies"][0]["wheel_ref"] = write(
        tmp_path, "wheels/namespace.whl", wheel_bytes(tmp_path)
    )
    manifest = RuntimeManifest(document)
    with loaded(tmp_path):
        child = importlib.import_module("probe_pkg.ns.child")
        assert child.value == 29 and sys.modules["probe_pkg.ns"].__file__ is None
        result = verify_physical_runtime(manifest, tmp_path)
        assert result["unclassified_loaded_modules"] == ["probe_pkg.ns"]
        assert result["physical_origins_verified"] and not result["namespace_coverage_verified"]
        with pytest.raises(ValueError, match="undeclared_or_missing_loaded_module"):
            verify_loaded_runtime(manifest, tmp_path)
