"""Explicit T08-v2 runtime capture, layout and byte verification.

This public producer verifies a declared closure. It does not discover arbitrary
imports, authorize private assets, execute factories, or implement record-v2 runs.
"""

from __future__ import annotations

import io
import os
import platform
import re
import sys
import zipfile
from dataclasses import dataclass
from email.parser import BytesParser
from importlib.machinery import EXTENSION_SUFFIXES
from pathlib import Path

from . import artifacts as store
from .contracts import ArtifactRef

SCHEMA = "shadow-zoo-runtime-manifest-v2"
LAYOUT_SCHEMA = "shadow-zoo-module-layout-v2"
_FIELDS = {
    "schema_version",
    "python",
    "modules",
    "assets",
    "dependencies",
    "lock_ref",
    "build_config_ref",
    "backend_factories",
    "origin_policy",
    "closure_status",
}
_MODULE = {"logical_module", "relative_path", "sha256", "bytes", "kind"}
_ASSET = {"logical_id", "relative_path", "sha256", "bytes", "media_type", "visibility"}
_PYTHON = {"implementation", "version", "abi_tag", "byteorder", "interpreter_ref"}
_DEPENDENCY = {"distribution", "version", "wheel_ref", "native_refs"}
_FACTORY = {
    "factory_id",
    "module",
    "qualname",
    "params_ref",
    "asset_refs",
    "source_refs",
    "allowed_stages",
}
_ORIGIN = {"logical_root", "module_prefix", "layout_ref"}
_STAGES = {
    "prepare",
    "generate",
    "predict",
    "calibrate",
    "score",
    "generator_fit",
    "sample",
    "features",
    "attack_fit",
    "fit",
    "selection",
    "calibration",
    "confirmation",
}


def _fail(code: str) -> ValueError:
    return ValueError("runtime_manifest: " + code)


def _fields(value: object, fields: set[str]) -> dict:
    if type(value) is not dict or set(value) != fields:
        raise _fail("closed_fields")
    return value


def _text(value: object) -> str:
    if type(value) is not str or not value or value.strip() != value or "\x00" in value:
        raise _fail("invalid_text")
    return value


def _module(value: object) -> str:
    name = _text(value)
    if any(not part.isidentifier() for part in name.split(".")):
        raise _fail("invalid_module")
    return name


def _path(value: object) -> str:
    return ArtifactRef(value, "0" * 64, 0).path


def _list(value: object) -> list:
    if type(value) is not list:
        raise _fail("list_required")
    return value


def _refs(value: object) -> list[dict]:
    refs = [ArtifactRef.from_dict(x).as_dict() for x in _list(value)]
    if len({r["path"] for r in refs}) != len(refs):
        raise _fail("duplicate_reference")
    return refs


def _binding_ref(binding: dict) -> ArtifactRef:
    return ArtifactRef(binding["relative_path"], binding["sha256"], binding["bytes"])


def _is_package(module: dict) -> bool:
    filename = module["relative_path"].rsplit("/", 1)[-1]
    return filename == "__init__.py" or (
        module["kind"] == "native_extension"
        and any(filename == "__init__" + suffix for suffix in EXTENSION_SUFFIXES)
    )


def _owner(module: dict, rules: list[dict]) -> dict:
    owners = [
        r
        for r in rules
        if module["logical_module"] == r["module_prefix"]
        or module["logical_module"].startswith(r["module_prefix"] + ".")
    ]
    if len(owners) != 1:
        raise _fail("ambiguous_or_missing_origin_rule")
    rule = owners[0]
    name = module["logical_module"].replace(".", "/")
    base = rule["logical_root"] + "/" + name
    path = module["relative_path"]
    if module["kind"] == "python":
        if path not in {base + ".py", base + "/__init__.py"}:
            raise _fail("module_layout_mismatch")
    elif not any(
        path in {base + suffix, base + "/__init__" + suffix} for suffix in EXTENSION_SUFFIXES
    ):
        raise _fail("native_module_layout_mismatch")
    return rule


def _normal_distribution(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def _validate(value: dict) -> dict:
    _fields(value, _FIELDS)
    if value["schema_version"] != SCHEMA or value["closure_status"] != "declared_closure":
        raise _fail("unsupported_schema_or_closure")
    python = _fields(value["python"], _PYTHON)
    for key in ("implementation", "version", "abi_tag"):
        _text(python[key])
    if python["byteorder"] not in {"little", "big"}:
        raise _fail("invalid_byteorder")
    ArtifactRef.from_dict(python["interpreter_ref"])
    for key in ("lock_ref", "build_config_ref"):
        ArtifactRef.from_dict(value[key])
    modules, assets, dependencies = (_list(value[k]) for k in ("modules", "assets", "dependencies"))
    rules = _list(value["origin_policy"])
    if not modules or not rules:
        raise _fail("explicit_nonempty_modules_and_origins_required")
    for rule in rules:
        _fields(rule, _ORIGIN)
        _path(rule["logical_root"])
        _module(rule["module_prefix"])
        ArtifactRef.from_dict(rule["layout_ref"])
    for i, rule in enumerate(rules):
        for other in rules[:i]:
            roots = (rule["logical_root"], other["logical_root"])
            prefixes = (rule["module_prefix"], other["module_prefix"])
            if roots[0] != roots[1] and (
                roots[0].startswith(roots[1] + "/") or roots[1].startswith(roots[0] + "/")
            ):
                raise _fail("overlapping_origin_roots")
            if (
                prefixes[0] == prefixes[1]
                or prefixes[0].startswith(prefixes[1] + ".")
                or prefixes[1].startswith(prefixes[0] + ".")
            ):
                raise _fail("overlapping_module_prefixes")
    logical, paths = set(), set()
    for binding in modules:
        _fields(binding, _MODULE)
        _module(binding["logical_module"])
        _binding_ref(binding)
        if binding["kind"] not in {"python", "native_extension"}:
            raise _fail("invalid_module_kind")
        if binding["logical_module"] in logical or binding["relative_path"] in paths:
            raise _fail("duplicate_logical_module_or_layout")
        logical.add(binding["logical_module"])
        paths.add(binding["relative_path"])
        _owner(binding, rules)
    # Declared physical parents must be packages. Missing ancestors are UNKNOWN,
    # never inferred physical identities; the strict active guard rejects them.
    for name in logical:
        parents = name.split(".")[:-1]
        for i in range(1, len(parents) + 1):
            parent = ".".join(parents[:i])
            if parent not in logical:
                continue
            parent_binding = next(m for m in modules if m["logical_module"] == parent)
            if not _is_package(parent_binding):
                raise _fail("parent_is_not_package")
    identifiers = set()
    for asset in assets:
        _fields(asset, _ASSET)
        _text(asset["logical_id"])
        _text(asset["media_type"])
        _binding_ref(asset)
        if asset["visibility"] not in {"private", "public"}:
            raise _fail("invalid_visibility")
        if asset["logical_id"] in identifiers or asset["relative_path"] in paths:
            raise _fail("duplicate_asset_or_layout")
        identifiers.add(asset["logical_id"])
        paths.add(asset["relative_path"])
    distributions = set()
    for dep in dependencies:
        _fields(dep, _DEPENDENCY)
        name = _normal_distribution(_text(dep["distribution"]))
        _text(dep["version"])
        ArtifactRef.from_dict(dep["wheel_ref"])
        _refs(dep["native_refs"])
        if name in distributions:
            raise _fail("duplicate_distribution")
        distributions.add(name)
    factories = set()
    module_refs = {tuple(sorted(_binding_ref(m).as_dict().items())) for m in modules}
    asset_refs = {tuple(sorted(_binding_ref(a).as_dict().items())) for a in assets}
    for factory in _list(value["backend_factories"]):
        _fields(factory, _FACTORY)
        _text(factory["factory_id"])
        if factory["factory_id"] in factories or _module(factory["module"]) not in logical:
            raise _fail("duplicate_factory_or_undeclared_module")
        factories.add(factory["factory_id"])
        _module(factory["qualname"])
        ArtifactRef.from_dict(factory["params_ref"])
        sources, resources = _refs(factory["source_refs"]), _refs(factory["asset_refs"])
        if not sources or any(tuple(sorted(r.items())) not in module_refs for r in sources):
            raise _fail("undeclared_factory_source")
        if any(tuple(sorted(r.items())) not in asset_refs for r in resources):
            raise _fail("undeclared_factory_asset")
        own = next(m for m in modules if m["logical_module"] == factory["module"])
        if _binding_ref(own).as_dict() not in sources:
            raise _fail("missing_factory_module_source")
        stages = _list(factory["allowed_stages"])
        if not stages or len(set(stages)) != len(stages) or any(s not in _STAGES for s in stages):
            raise _fail("invalid_factory_stages")
    # Ref aliases may have several semantic roles only when bytes are identical.
    _all_references(value)
    return value


def _all_references(value: dict) -> tuple[ArtifactRef, ...]:
    refs = [_binding_ref(x) for key in ("modules", "assets") for x in value[key]]
    refs += [ArtifactRef.from_dict(value["python"]["interpreter_ref"])]
    refs += [ArtifactRef.from_dict(value[k]) for k in ("lock_ref", "build_config_ref")]
    for dep in value["dependencies"]:
        refs.append(ArtifactRef.from_dict(dep["wheel_ref"]))
        refs.extend(ArtifactRef.from_dict(r) for r in dep["native_refs"])
    for factory in value["backend_factories"]:
        refs.append(ArtifactRef.from_dict(factory["params_ref"]))
        refs.extend(
            ArtifactRef.from_dict(r) for k in ("asset_refs", "source_refs") for r in factory[k]
        )
    refs.extend(ArtifactRef.from_dict(r["layout_ref"]) for r in value["origin_policy"])
    result = {}
    for ref in refs:
        if ref.path in result and result[ref.path] != ref:
            raise _fail("conflicting_reference_alias")
        result[ref.path] = ref
    return tuple(result.values())


@dataclass(frozen=True, init=False)
class RuntimeManifest:
    """Detached validated T08 wire snapshot; mutation cannot change its digest."""

    _content: bytes

    def __init__(self, value: dict):
        # JSON roundtrip takes ownership and rejects non-JSON/nonfinite values.
        try:
            copied = store.parse_checked_json(store.json_bytes(value))
            object.__setattr__(self, "_content", store.json_bytes(_validate(copied)))
        except (TypeError, KeyError, OverflowError, RecursionError) as error:
            raise _fail("invalid_manifest_value") from error

    @classmethod
    def from_dict(cls, value: dict) -> RuntimeManifest:
        return cls(value)

    @classmethod
    def read(cls, root: Path, reference: ArtifactRef | dict) -> RuntimeManifest:
        ref = reference if type(reference) is ArtifactRef else ArtifactRef.from_dict(reference)
        return cls(store.parse_checked_json(store.verified_bytes_once(root, ref.as_dict())))

    def as_dict(self) -> dict:
        return store.parse_checked_json(self._content)

    @property
    def digest(self) -> str:
        return store.fingerprint(self.as_dict())

    def references(self) -> tuple[ArtifactRef, ...]:
        return _all_references(self.as_dict())


def _captured(
    manifest: RuntimeManifest, root: Path, visibility: str = "public"
) -> dict[str, bytes]:
    if type(manifest) is not RuntimeManifest:
        raise _fail("typed_manifest_required")
    value = manifest.as_dict()
    if visibility not in {"public", "private"}:
        raise _fail("explicit_visibility_required")
    if visibility == "public" and any(a["visibility"] != "public" for a in value["assets"]):
        raise _fail("private_assets_not_supported_by_public_capture")
    for ref in manifest.references():
        reserved = {".git", ".local", ".venv", "__pycache__", "execution_status", "invocations"}
        if visibility == "public":
            reserved.add("private")
        if ref.path == "runtime-manifest.json" or any(p in reserved for p in ref.path.split("/")):
            raise _fail("private_runtime_reference")
    return {r.path: store.verified_bytes_once(root, r.as_dict()) for r in manifest.references()}


def _wheel_members(content: bytes, dep: dict) -> dict[str, bytes]:
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            names, files = set(), {}
            for info in archive.infolist():
                name = info.filename[:-1] if info.is_dir() else info.filename
                _path(name)
                if name in names or (info.external_attr >> 16) & 0o170000 == 0o120000:
                    raise _fail("unsafe_or_duplicate_wheel_member")
                names.add(name)
                if not info.is_dir():
                    files[name] = archive.read(info)
        metadata = [name for name in files if name.endswith(".dist-info/METADATA")]
        if len(metadata) != 1:
            raise _fail("wheel_metadata_missing_or_ambiguous")
        document = BytesParser().parsebytes(files[metadata[0]])
        if (
            len(document.get_all("Name", [])) != 1
            or len(document.get_all("Version", [])) != 1
            or _normal_distribution(document["Name"]) != _normal_distribution(dep["distribution"])
            or document["Version"] != dep["version"]
        ):
            raise _fail("wheel_distribution_identity_mismatch")
        return files
    except (zipfile.BadZipFile, RuntimeError, OSError, KeyError) as error:
        raise _fail("invalid_wheel") from error


def _validate_capture(manifest: RuntimeManifest, captured: dict[str, bytes]) -> dict:
    value = manifest.as_dict()
    for rule in value["origin_policy"]:
        document = store.parse_checked_json(captured[rule["layout_ref"]["path"]])
        expected = {
            "schema_version": LAYOUT_SCHEMA,
            "logical_root": rule["logical_root"],
            "module_prefix": rule["module_prefix"],
            "modules": [
                {key: m[key] for key in ("logical_module", "relative_path", "kind")}
                for m in value["modules"]
                if _owner(m, value["origin_policy"]) == rule
            ],
        }
        if document != expected:
            raise _fail("layout_roster_mismatch")
    for factory in value["backend_factories"]:
        if type(store.parse_checked_json(captured[factory["params_ref"]["path"]])) is not dict:
            raise _fail("factory_params_not_object")
    module_distributions, asset_distributions = {}, {}
    for dep in value["dependencies"]:
        wheel = _wheel_members(captured[dep["wheel_ref"]["path"]], dep)
        for module in value["modules"]:
            rule = _owner(module, value["origin_policy"])
            member = module["relative_path"][len(rule["logical_root"]) + 1 :]
            if member in wheel:
                if wheel[member] != captured[module["relative_path"]]:
                    raise _fail("wheel_module_bytes_mismatch")
                if module["logical_module"] in module_distributions:
                    raise _fail("ambiguous_module_distribution")
                module_distributions[module["logical_module"]] = {
                    "distribution": dep["distribution"],
                    "version": dep["version"],
                    "wheel_ref": dict(dep["wheel_ref"]),
                    "member": member,
                }
        for asset in value["assets"]:
            members = {
                asset["relative_path"][len(rule["logical_root"]) + 1 :]
                for rule in value["origin_policy"]
                if asset["relative_path"].startswith(rule["logical_root"] + "/")
            }
            for member in members & wheel.keys():
                if wheel[member] != captured[asset["relative_path"]]:
                    raise _fail("wheel_asset_bytes_mismatch")
                if asset["logical_id"] in asset_distributions:
                    raise _fail("ambiguous_asset_distribution")
                asset_distributions[asset["logical_id"]] = {
                    "distribution": dep["distribution"],
                    "version": dep["version"],
                    "wheel_ref": dict(dep["wheel_ref"]),
                    "member": member,
                }
        for native in dep["native_refs"]:
            candidates = {
                native["path"][len(rule["logical_root"]) + 1 :]
                for rule in value["origin_policy"]
                if native["path"].startswith(rule["logical_root"] + "/")
            }
            if (
                len(candidates) != 1
                or wheel.get(next(iter(candidates))) != captured[native["path"]]
            ):
                raise _fail("native_artifact_wheel_mismatch")
    return {
        "schema_version": "shadow-zoo-runtime-verification-v2",
        "runtime_manifest_sha256": manifest.digest,
        "closure_status": "declared_closure",
        "module_count": len(value["modules"]),
        "asset_count": len(value["assets"]),
        "dependency_count": len(value["dependencies"]),
        "verified_files": len(captured),
        "module_distributions": module_distributions,
        "asset_distributions": asset_distributions,
        "origins_verified": False,
        "active_interpreter_verified": False,
        "automatic_import_closure": False,
    }


def verify_runtime_manifest(
    manifest: RuntimeManifest,
    root: Path,
    *,
    observed_origins: dict[str, Path] | None = None,
    visibility: str = "public",
) -> dict:
    """Verify declared bytes; optional complete observed origins are checked without import."""
    result = _validate_capture(manifest, _captured(manifest, root, visibility))
    result["visibility_scope"] = visibility
    result["origin_observation_source"] = "not_supplied"
    if observed_origins is not None:
        modules = manifest.as_dict()["modules"]
        if type(observed_origins) is not dict or set(observed_origins) != {
            m["logical_module"] for m in modules
        }:
            raise _fail("undeclared_or_missing_observed_module")
        absolute_root = Path(os.path.abspath(root))
        for module in modules:
            origin = Path(observed_origins[module["logical_module"]])
            if (
                not origin.is_absolute()
                or ".." in origin.parts
                or origin != absolute_root / module["relative_path"]
            ):
                raise _fail("observed_module_origin_mismatch")
        result["supplied_origin_paths_matched"] = True
        result["origin_observation_source"] = "caller_supplied_paths"
    return result


def verify_physical_runtime(
    manifest: RuntimeManifest,
    root: Path,
    *,
    visibility: str = "public",
    origin_roots: dict[str, Path] | None = None,
    required_modules: tuple[str, ...] | None = None,
) -> dict:
    """Partial physical evidence, never namespace admission or method authorization.

    Every declared actual disk file is verified without forcing imports. Loaded
    physical modules are observed; unclassified namespace entries are reported in
    full for a separately source-bound G05 policy. This trusted-process observation
    is not authentication against forged Python objects. No module is imported.
    """
    from types import ModuleType

    if type(manifest) is not RuntimeManifest:
        raise _fail("typed_manifest_required")
    value = manifest.as_dict()
    declared = {m["logical_module"]: m for m in value["modules"]}
    prefixes = [r["module_prefix"] for r in value["origin_policy"]]
    ancestors = {
        ".".join(name.split(".")[:i]) for name in declared for i in range(1, len(name.split(".")))
    }
    namespace_loaded = {
        name
        for name in sys.modules
        if name in ancestors
        or any(name == prefix or name.startswith(prefix + ".") for prefix in prefixes)
    }
    loaded = namespace_loaded & set(declared)
    if required_modules is None:
        required = set(declared)
    else:
        if type(required_modules) is not tuple or not required_modules:
            raise _fail("explicit_nonempty_required_modules_tuple")
        required = set(_module(name) for name in required_modules)
        if len(required) != len(required_modules) or not required <= set(declared):
            raise _fail("duplicate_or_undeclared_required_module")
    if not required <= loaded:
        raise _fail("undeclared_or_missing_loaded_module")
    logical_roots = {r["logical_root"] for r in value["origin_policy"]}
    if origin_roots is None:
        runtime_roots = {key: Path(os.path.abspath(root)) / key for key in logical_roots}
    else:
        if type(origin_roots) is not dict or set(origin_roots) != logical_roots:
            raise _fail("explicit_origin_root_mapping_required")
        runtime_roots = {key: Path(path) for key, path in origin_roots.items()}
        if any(not path.is_absolute() or ".." in path.parts for path in runtime_roots.values()):
            raise _fail("unsafe_runtime_origin_root")
    for name, binding in declared.items():
        rule = _owner(binding, value["origin_policy"])
        member = binding["relative_path"][len(rule["logical_root"]) + 1 :]
        runtime_root = runtime_roots[rule["logical_root"]]
        actual_ref = {"path": member, "sha256": binding["sha256"], "bytes": binding["bytes"]}
        store.verified_bytes_once(runtime_root, actual_ref)
        if name not in loaded:
            continue
        module = sys.modules[name]
        if not isinstance(module, ModuleType):
            raise _fail("invalid_loaded_module")
        specification = getattr(module, "__spec__", None)
        file = getattr(module, "__file__", None)
        if specification is None or specification.name != name or specification.origin != file:
            raise _fail("module_spec_origin_mismatch")
        rule = _owner(binding, value["origin_policy"])
        member = binding["relative_path"][len(rule["logical_root"]) + 1 :]
        runtime_root = runtime_roots[rule["logical_root"]]
        expected = runtime_root / member
        if not isinstance(file, str) or Path(file) != expected:
            raise _fail("loaded_module_origin_mismatch")
        if _is_package(binding):
            expected_path = [str(expected.parent)]
            if (
                list(getattr(module, "__path__", ())) != expected_path
                or list(specification.submodule_search_locations or ()) != expected_path
            ):
                raise _fail("package_search_path_mismatch")
        elif specification.submodule_search_locations is not None or hasattr(module, "__path__"):
            raise _fail("unexpected_package_search_path")
        cached = getattr(module, "__cached__", None)
        if cached is not None and Path(cached).exists():
            raise _fail("unbound_cached_bytecode")
    active_assets, unmapped_assets = [], []
    active_native_files = set()
    runtime_refs = []
    for asset in value["assets"]:
        roots = [key for key in runtime_roots if asset["relative_path"].startswith(key + "/")]
        if len(roots) != 1:
            unmapped_assets.append(asset["logical_id"])
            continue
        runtime_refs.append((roots[0], asset["relative_path"], asset["sha256"], asset["bytes"]))
        active_assets.append(asset["logical_id"])
    for dep in value["dependencies"]:
        for ref in dep["native_refs"]:
            roots = [key for key in runtime_roots if ref["path"].startswith(key + "/")]
            if len(roots) != 1:
                raise _fail("unmapped_native_runtime_file")
            runtime_refs.append((roots[0], ref["path"], ref["sha256"], ref["bytes"]))
            active_native_files.add(ref["path"])
    for key, path, digest, size in set(runtime_refs):
        actual_ref = {"path": path[len(key) + 1 :], "sha256": digest, "bytes": size}
        store.verified_bytes_once(runtime_roots[key], actual_ref)
    result = verify_runtime_manifest(manifest, root, visibility=visibility)
    result["active_asset_ids"] = active_assets
    result["unmapped_asset_ids"] = unmapped_assets
    result["active_native_file_count"] = len(active_native_files)
    result["native_libraries_loaded_verified"] = False
    result["origins_verified"] = False
    result["physical_origins_verified"] = True
    result["namespace_coverage_verified"] = False
    result["unclassified_loaded_modules"] = sorted(namespace_loaded - set(declared))
    result["observed_namespace_modules"] = sorted(namespace_loaded)
    result["declared_module_names"] = sorted(declared)
    result["namespace_scope"] = "declared_prefixes_and_all_dotted_ancestors"
    result["origin_observation_source"] = "sys.modules_spec_file_and_package_path"
    result["active_module_bytes_verified"] = True
    result["active_module_count"] = len(loaded)
    result["actual_declared_module_files_verified"] = len(declared)
    result["required_modules"] = sorted(required)
    result["all_declared_modules_loaded"] = loaded == set(declared)
    result["stdlib_closure_verified"] = False
    result["in_memory_code_authenticated"] = False
    return result


def verify_loaded_runtime(
    manifest: RuntimeManifest,
    root: Path,
    *,
    visibility: str = "public",
    origin_roots: dict[str, Path] | None = None,
    required_modules: tuple[str, ...] | None = None,
) -> dict:
    """Strict namespace guard; unclassified entries always stop this API.

    Consumers needing derived-module semantics must compose the explicitly partial
    verify_physical_runtime evidence with their own complete source-bound policy.
    This wrapper never admits extra names or changes sys.modules.
    """
    result = verify_physical_runtime(
        manifest,
        root,
        visibility=visibility,
        origin_roots=origin_roots,
        required_modules=required_modules,
    )
    if result["unclassified_loaded_modules"]:
        raise _fail("undeclared_or_missing_loaded_module")
    result["namespace_coverage_verified"] = True
    result["origins_verified"] = True
    return result


def _copy_declared(manifest: RuntimeManifest, source: Path, destination: Path) -> dict:
    captured = _captured(manifest, source)
    result = _validate_capture(manifest, captured)
    destination = Path(destination)
    # A new private root only. Existing trees and their files are never overwritten.
    absolute = Path(os.path.abspath(destination))
    for parent in (absolute.parent, *absolute.parents):
        if parent.is_symlink():
            raise _fail("unsafe_destination_ancestor")
    absolute.mkdir(parents=True, exist_ok=False, mode=0o700)
    for name, content in captured.items():
        store.publish(absolute / name, content)
    store.publish_json(absolute / "runtime-manifest.json", manifest.as_dict())
    result["captured"] = True
    return result


def capture_runtime_manifest(
    manifest: RuntimeManifest, source_root: Path, destination_root: Path
) -> dict:
    """Capture explicitly declared already-hash-bound files into a fresh root."""
    return _copy_declared(manifest, source_root, destination_root)


def restore_runtime_manifest(
    manifest: RuntimeManifest, snapshot_root: Path, destination_root: Path
) -> dict:
    """Restore exact declared relative layout, never execute/import restored code."""
    return _copy_declared(manifest, snapshot_root, destination_root)


def package_module_bindings(source_root: Path, package_path: str, logical_root: str) -> list[dict]:
    """Existing hash collector over every package *.py; explicit helpers stay separate."""
    package_path, logical_root = _path(package_path), _path(logical_root)
    root = Path(source_root)
    package = root / package_path
    if not package.is_dir():
        raise _fail("package_directory_missing")
    bindings = []
    for source in sorted(package.rglob("*.py")):
        relative = source.relative_to(root).as_posix()
        if source.is_symlink() or any(p.is_symlink() for p in source.parents if p != root.parent):
            raise _fail("unsafe_package_source")
        record = store.reference(source, root)
        store.verified_bytes_once(root, record)
        if not relative.startswith(logical_root + "/"):
            raise _fail("package_not_inside_logical_root")
        stem = relative[len(logical_root) + 1 : -3]
        if stem.endswith("/__init__"):
            stem = stem[: -len("/__init__")]
        bindings.append(
            {
                "logical_module": stem.replace("/", "."),
                "relative_path": relative,
                "sha256": record["sha256"],
                "bytes": record["bytes"],
                "kind": "python",
            }
        )
    if not bindings:
        raise _fail("empty_package")
    return bindings


def verify_active_python(manifest: RuntimeManifest) -> dict:
    """Compare explicit active interpreter bytes; lock/metadata alone cannot do this."""
    if type(manifest) is not RuntimeManifest:
        raise _fail("typed_manifest_required")
    expected = manifest.as_dict()["python"]
    actual = {
        "implementation": platform.python_implementation(),
        "version": platform.python_version(),
        "abi_tag": sys.implementation.cache_tag,
        "byteorder": sys.byteorder,
    }
    if any(actual[k] != expected[k] for k in actual):
        raise _fail("active_python_identity_mismatch")
    # Linux reports the running executable, independent of a uv launcher alias.
    # This trusted observation is not resolution of a caller-supplied artifact path.
    executable = Path("/proc/self/exe").resolve(strict=True)
    reference = store.reference(executable, executable.parent)
    store.verified_bytes_once(executable.parent, reference)
    if any(reference[k] != expected["interpreter_ref"][k] for k in ("sha256", "bytes")):
        raise _fail("active_interpreter_bytes_mismatch")
    return {
        "active_interpreter_verified": True,
        "stdlib_closure_verified": False,
        "in_memory_code_authenticated": False,
        **actual,
    }
