"""Explicit services with optional source-bound v2 use guards; no host registration."""

from __future__ import annotations

import dis
import hashlib
import inspect
import marshal
import sys
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from pathlib import Path
from types import CodeType, FunctionType, ModuleType
from typing import Callable, Iterator

from .backend_contracts import SERVICES, BackendBinding, canonical_data, data_digest


@dataclass(frozen=True)
class MethodBackends:
    nearest_time: Callable | None = None
    pool: Callable | None = None
    activate: Callable | None = None
    generate_release: Callable | None = None
    synthesis: Callable | None = None
    source_files: tuple[Path, ...] = ()
    bindings: tuple[BackendBinding, ...] = ()
    # Actual permitted fitted state uses canonical per-run ArtifactRefs in using_audited_runtime.
    state_observers: tuple[tuple[str, Callable], ...] = ()


_BACKENDS: ContextVar[MethodBackends | None] = ContextVar("method_backends", default=None)
_AUTHORIZED: ContextVar[dict | None] = ContextVar("authorized_backend_bindings", default=None)
_RUNTIME: ContextVar[tuple | None] = ContextVar("audited_runtime_closure", default=None)



def _direct_globals(function) -> dict:
    """Actual global-load names, including nested code; attribute names are not loads.

    inspect.getclosurevars treats all co_names as possible globals, including a
    dict.copy attribute named like a module global. Bytecode loads distinguish
    those names without invoking properties, helpers, or any service body.
    """
    _function_metadata(function)

    def names(code):
        found = {item.argval for item in dis.get_instructions(code)
                 if item.opname in {"LOAD_GLOBAL", "LOAD_NAME"}}
        for value in code.co_consts:
            if type(value) is CodeType:
                found.update(names(value))
        return found

    return {name: function.__globals__[name] for name in sorted(names(function.__code__))
            if name in function.__globals__}


def _code_digest(function, *, observed_state: bool = False) -> str:
    _function_metadata(function)

    def normalize(code):
        return code.replace(
            co_filename=function.__module__,
            co_consts=tuple(normalize(v) if type(v) is CodeType else v for v in code.co_consts),
        )

    globals_contract = {}
    for name, value in _direct_globals(function).items():
        if type(value) is ModuleType:
            namespace = _module_namespace(value)
            globals_contract[name] = {"module": _literal_name(namespace.get("__name__"))}
        elif type(value) is FunctionType:
            _function_metadata(value)
            globals_contract[name] = {
                "function": f"{value.__module__}.{value.__qualname__}",
                "code": hashlib.sha256(marshal.dumps(normalize(value.__code__))).hexdigest(),
            }
        elif type(value) is type:
            namespace = type.__getattribute__(value, "__dict__")
            module = _literal_name(namespace.get("__module__"))
            qualname = _literal_name(type.__getattribute__(value, "__qualname__"))
            globals_contract[name] = {"class": f"{module}.{qualname}"}
        else:
            globals_contract[name] = (
                {"observed_state_type": _observed_data_type(value)}
                if observed_state else _immutable_literal(value)
            )
    code = marshal.dumps(normalize(function.__code__))
    defaults = canonical_data({
        "defaults": [_immutable_literal(v) for v in (function.__defaults__ or ())],
        "kwdefaults": {k: _immutable_literal(v)
                       for k, v in (function.__kwdefaults__ or {}).items()},
        "direct_globals": globals_contract,
    }).encode()
    return hashlib.sha256(code + defaults).hexdigest()


def _verify_loaded_source(function, source: Path) -> None:
    """Match the direct loaded body to current source without executing/importing it.

    Compile with this interpreter's optimization and source-declared future flags.
    Transformed/decorated bodies without an exact unique source match stay unverified.
    Defaults and live state are checked separately; this is no transitive-state proof.
    """
    _function_metadata(function)
    source = _source_path(source)
    try:
        compiled = compile(source.read_bytes(), str(source), "exec", dont_inherit=True,
                           optimize=sys.flags.optimize)
    except (OSError, SyntaxError, ValueError) as error:
        raise ValueError("Backend callable/descriptor source correspondence unverified") from error

    _compiler_code(compiled)

    def matching(code):
        found = [code] if code.co_qualname == function.__qualname__ else []
        for value in code.co_consts:
            if type(value) is CodeType:
                found.extend(matching(value))
        return found

    def normalize(code):
        return code.replace(
            co_filename=function.__module__,
            co_consts=tuple(normalize(v) if type(v) is CodeType else v for v in code.co_consts),
        )

    matches = matching(compiled)
    if len(matches) != 1 or normalize(matches[0]) != normalize(function.__code__):
        raise ValueError("Backend callable/descriptor differs from current source code")



def _unverified_code_dependencies(function) -> tuple[str, ...]:
    """Name direct globals whose transitive code/opaque state is not authenticated.

    Direct immutable constants and exact JSON containers have no user-defined
    attribute/call dispatch. A fresh complete observer is still required for mutable
    values. Arbitrary helper/module/class/instance code needs a future source-bound
    loaded/source/ABI policy; an artifact or state-observer receipt is insufficient.
    """
    def data_only(value):
        if type(value) is tuple:
            return all(data_only(item) for item in value)
        try:
            canonical_data(value)
            return True
        except (TypeError, ValueError):
            return False

    return tuple(sorted(name for name, value in _direct_globals(function).items()
                        if not data_only(value)))


def _function_source(function, *, verify_loaded_source: bool = False) -> Path:
    if type(verify_loaded_source) is not bool:
        raise ValueError("Source verification requires an explicit boolean flag")
    if not verify_loaded_source:
        # Preserve the legacy collector, including its original reflection rules.
        if (
            not inspect.isfunction(function) or function.__closure__
            or function.__module__ == "__main__" or "<" in function.__qualname__
        ):
            raise ValueError("Audited backends require importable Python functions")
        module = sys.modules.get(function.__module__)
        resolved = module
        for part in function.__qualname__.split("."):
            resolved = getattr(resolved, part, None)
        source = inspect.getsourcefile(function)
        if resolved is not function or source is None:
            raise ValueError("Audited backend symbol/source differs")
        return Path(source).resolve()

    _function_metadata(function)
    if (function.__closure__ is not None or function.__module__ == "__main__"
            or "<" in function.__qualname__):
        raise ValueError("Audited backends require importable Python functions")
    if "." in function.__qualname__:
        raise ValueError(
            "Dotted backend symbol remains unverified; "
            "requires reviewed static namespace resolution"
        )
    module = sys.modules.get(function.__module__)
    namespace = _module_namespace(module)
    if (_literal_name(namespace.get("__name__")) != function.__module__
            or namespace.get(function.__qualname__) is not function):
        raise ValueError("Audited backend symbol/source differs")
    if function.__globals__ is not namespace:
        raise ValueError("Backend callable globals differ from canonical module namespace")
    interpreter_builtins = _module_namespace(sys.modules.get("builtins"))
    if function.__builtins__ is not interpreter_builtins:
        raise ValueError("Backend callable builtins differ from canonical interpreter namespace")
    source_name = namespace.get("__file__")
    if type(source_name) is not str:
        raise ValueError("Audited backend requires a literal module Python source path")
    source = _source_path(source_name)
    if source.suffix != ".py":
        raise ValueError("Audited backend requires a current module Python source file")
    _verify_loaded_source(function, source)
    return source


def describe_backend(service: str, function: Callable, **declarations) -> BackendBinding:
    """Capture direct function bytes plus explicit caller declarations; no approval.

    Helper dependencies, ABI, semantics and state policy still require a source
    comparison. This does not infer or authenticate arbitrary global/host state.
    """
    state_policy = declarations.get("state_policy", {})
    if type(state_policy) is not dict:
        raise ValueError("Explicit backend state policy object required")
    canonical_data(state_policy)
    source = _function_source(function, verify_loaded_source=True)
    return BackendBinding(
        service, function.__module__, function.__qualname__,
        hashlib.sha256(source.read_bytes()).hexdigest(),
        loaded_code_digest=_code_digest(
            function, observed_state=state_policy.get("kind") == "observed_state"
        ), **declarations,
    )



def __getattr__(name):
    # Preserve the historical re-export without importing table dependencies just
    # to describe a data-only backend. The canonical exception type is unchanged.
    if name == "MethodDependencyError":
        from shadow_zoo.input_contracts import MethodDependencyError

        return MethodDependencyError
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def _native_activate() -> None:
    return None


def _missing_generate_release(*args):
    from shadow_zoo.input_contracts import MethodDependencyError

    raise MethodDependencyError(
        "reference_generator", "requires an explicit external synthesis backend"
    )


def _missing_synthesis():
    from shadow_zoo.input_contracts import MethodDependencyError

    raise MethodDependencyError("reference_copula", "requires an explicit synthesis backend")


def _native(service):
    if service in {"nearest_time", "pool"}:
        from .aia.nearest import reference

        return reference.nearest_time if service == "nearest_time" else reference.pool_predictions
    if service == "activate":
        return _native_activate
    return _missing_generate_release if service == "generate_release" else _missing_synthesis



def _native_symbol_policy(service) -> dict:
    """Finite reviewed native calculation symbols, separate from dependency ABI proof.

    This enumerates the actual Zoo helper bodies used by the existing native
    services. It does not infer arbitrary library or external backend closures.
    """
    from .common import tabular

    functions = [_native(service)]
    if service in {"nearest_time", "pool"}:
        from .aia.nearest import reference

        functions.append(reference.blocked_nearest)
        if service == "pool":
            functions.append(reference.covariance_density_confidence)
    symbols = []
    for function in functions:
        source = _function_source(function, verify_loaded_source=True)
        symbols.append({"module": function.__module__, "qualname": function.__qualname__,
                        "source_artifact_digest": hashlib.sha256(source.read_bytes()).hexdigest(),
                        "loaded_code_digest": _code_digest(function, observed_state=True)})
    return {"symbols": symbols,
            "clinical_columns": list(tabular.COLUMNS),
            "clinical_categorical": sorted(tabular.CATEGORICAL),
            "clinical_QI": list(tabular.QI),
            "clinical_schema_source_sha256": hashlib.sha256(
                Path(tabular.__file__).read_bytes()).hexdigest(),
            "dependency_scope": "pinned_numpy_pandas_scipy_ABI_and_runtime_artifacts_separate",
            "automatic_transitive_code_proof": False}



def _native_dependencies() -> dict:
    """Check actual installed versions; loaded bytes/origin/ABI need T04/G05 evidence."""
    from importlib import metadata

    actual = {}
    for name, expected in (("numpy", "2.4.6"), ("pandas", "2.3.3"), ("scipy", "1.17.1")):
        try:
            found = metadata.version(name)
        except metadata.PackageNotFoundError as error:
            raise ValueError(f"Native audited dependency missing: {name}") from error
        if found != expected:
            raise ValueError(f"Native audited dependency version differs: {name}")
        actual[name] = found
    return {"package": "shadow-competition-zoo", "version": "0.2.0",
            "python_abi": sys.implementation.cache_tag, "requirements": actual,
            "verification_scope": "installed_versions_only_loaded_code_origin_ABI_separate"}


def _native_binding(service):
    from .common.tabular import CATEGORICAL, COLUMNS

    function = _native(service)
    policy = {"kind": "stateless", "provenance": "package_source", "changes": "new_review",
              "verification_status": "source_reviewed",
              "evidence_ref": f"shadow_zoo.native.{service}.v2"}
    config = {"native_symbol_policy": _native_symbol_policy(service)}
    roles, columns = (), ()
    output, ties, fallback = "none", "not_applicable", "no_operation"
    if service in {"nearest_time", "pool"}:
        config.update(numeric=["age", "SBP", "TG", "HDL", "ALT"],
                      block_keys=["sex", "prefecture"], target="time",
                      reference_scale="background_sample_std_ddof1", constant_scale=1.0)
        roles, columns = ("release", "background", "query"), COLUMNS
        output = "absolute_time_in_native_time_units"
        ties, fallback = "sorted_target_mean_at_minimum_RMS", "full_block_first_key_all_rows"
        if service == "pool":
            config["density_columns"] = [c for c in COLUMNS if c not in CATEGORICAL and c != "time"]
            config["density_scale"] = "background_population_std_ddof0"
            config["density_denominator_floor"] = 1e-300
            output = "native_density_confidence_fourlevel_rank_time_and_fixed_constants"
            ties += ";density_average_ranks"
            fallback += ";singular_covariance_confidence_one_half"
    elif service in {"generate_release", "synthesis"}:
        output, fallback = "no_output", "explicit_dependency_error"
    return describe_backend(
        service, function, dependency_manifest=_native_dependencies(), config=config,
        declared_state_digest=data_digest(policy),
        backend_id=f"shadow_zoo.native.{service}", version="2", abi="python_function",
        allowed_roles=roles, allowed_columns=columns, output_scale=output,
        ties=ties, fallback=fallback, state_policy=policy,
        availability="missing" if service in {"generate_release", "synthesis"} else "available",
    )


def backend_contract(*, services: tuple[str, ...] | None = None, audited: bool = False) -> dict:
    """Adapt the existing direct-source collector to the one BackendBinding type.

    The no-argument legacy collector preserves runner scope. Audited v2 selection
    requires an explicit reachable service roster and external descriptors.
    """
    if type(audited) is not bool:
        raise ValueError("Backend contract collection requires an explicit boolean audit flag")
    selected = SERVICES if services is None else services
    if (
        type(selected) is not tuple or any(type(name) is not str for name in selected)
        or len(set(selected)) != len(selected)
        or set(selected) - set(SERVICES)
    ):
        raise ValueError("Explicit unique known backend services required")
    if audited and services is None:
        raise ValueError("Audited backend service roster is required")
    backend = _audited_backend(services=selected) if audited else _BACKENDS.get()
    symbols, sources, bindings = {}, set(), {}
    declared = {}
    if backend is not None and audited:
        for binding in backend.bindings:
            value = _binding_data(binding)
            if value["service"] in declared:
                raise ValueError("Unique BackendBinding declarations required")
            declared[value["service"]] = value
    for name in selected:
        function = getattr(backend, name) if backend else None
        if function is not None:
            source = _function_source(function, verify_loaded_source=audited)
            symbols[name] = f"{function.__module__}.{function.__qualname__}"
            sources.add(source)
            if audited:
                value = declared.get(name)
                if value is None:
                    raise ValueError(f"Missing audited backend binding: {name}")
                policy = value["state_policy"]
                if (
                    policy.get("verification_status") != "source_reviewed"
                    or not isinstance(policy.get("evidence_ref"), str)
                    or not policy["evidence_ref"].strip()
                ):
                    raise ValueError("Audited backend state contract remains unverified")
                observed = policy.get("kind") == "observed_state"
                unresolved = _unverified_code_dependencies(function)
                if unresolved:
                    raise ValueError(
                        "External transitive code remains unverified: " + ", ".join(unresolved)
                        + "; requires source-bound loaded/source/ABI verification"
                    )
                if observed:
                    if _RUNTIME.get() is None:
                        raise ValueError(
                            "External backend transitive state requires "
                            "runtime closure verification"
                        )
                    _runtime_evidence()
                elif policy.get("kind") != "stateless":
                    raise ValueError("Audited backend state contract remains unverified")
                if name == "synthesis":
                    raise ValueError(
                        "Audited synthesis returned-object lifecycle is unverified"
                    )
                if (
                    value["module"] != function.__module__
                    or value["qualname"] != function.__qualname__
                    or value["source_artifact_digest"] !=
                    hashlib.sha256(source.read_bytes()).hexdigest()
                    or value["loaded_code_digest"] !=
                    _code_digest(function, observed_state=observed)
                    or value["availability"] != "available"
                ):
                    raise ValueError(f"Backend callable/descriptor differs: {name}")
                bindings[name] = value
        elif audited:
            if name in declared:
                raise ValueError(f"Backend descriptor has no callable: {name}")
            binding = _native_binding(name)
            bindings[name] = _binding_data(binding)
            sources.add(_function_source(_native(name)))
    if backend:
        sources.update(Path(path).resolve() for path in backend.source_files)
    result = {
        "services": symbols,
        "sources": sorted(
            ({"name": path.name, "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
             for path in sources), key=lambda row: (row["name"], row["sha256"]),
        ),
        "dependency_scope": "service_modules_and_explicit_helper_files",
    }
    if audited:
        result.update(schema_version="backend-bindings-v2", bindings=bindings)
    return result


def observer_contract(function: Callable) -> dict:
    """Source/code identity of a caller-reviewed zero-argument state observer.

    The observer body, its relation to the service state, and coverage of every
    permitted state field require a separate source-bound comparison. We do not
    hash actual observed values into this structural declaration.
    """
    source = _function_source(function, verify_loaded_source=True)
    if _unverified_code_dependencies(function):
        raise ValueError("State observer transitive code remains unverified")
    code = function.__code__
    if (code.co_argcount or code.co_kwonlyargcount
            or code.co_flags & (inspect.CO_VARARGS | inspect.CO_VARKEYWORDS)):
        raise ValueError("State observer must have no arguments")
    return {"module": function.__module__, "qualname": function.__qualname__,
            "source_artifact_digest": hashlib.sha256(source.read_bytes()).hexdigest(),
            "loaded_code_digest": _code_digest(function, observed_state=True)}


def _active_external_services() -> tuple[str, ...]:
    backend = _audited_backend(services=SERVICES)
    return tuple(name for name in SERVICES
                 if backend is not None and getattr(backend, name) is not None)


def _runtime_evidence() -> dict:
    """Use the canonical G05/T04 verifier and compare fresh declared live-state JSON."""
    active, entry_lock = _runtime_context()
    if active is None:
        raise ValueError("Explicit verified runtime closure required")
    closure, run_state = active
    services = _active_external_services()
    result = _canonical_runtime_type().verify(
        closure, active_service_ids=services, run_state=run_state, require_active=True,
    )
    _require_runtime_context(active, entry_lock)
    verified_state_hash = _verified_run_state_hash(result)
    if entry_lock[2] is None:
        entry_lock = (active, closure, verified_state_hash, _run_state_snapshot(run_state))
        _RUNTIME_LOCK.set(entry_lock)
    elif verified_state_hash != entry_lock[2]:
        raise ValueError("Active runtime run-state identity differs from context entry")
    _require_runtime_context(active, entry_lock)
    if result.get("active_identity_verified") is not True:
        raise ValueError("Active runtime identity remains unverified")
    if set(result.get("verified_service_ids", ())) != set(services):
        raise ValueError("Observed runtime services differ")
    backend = _audited_backend(services=services)
    descriptors = {}
    if backend is not None:
        for binding in backend.bindings:
            descriptor = _binding_data(binding)
            if descriptor["service"] in descriptors:
                raise ValueError("Unique BackendBinding declarations required")
            descriptors[descriptor["service"]] = descriptor
    if backend and any(_unverified_code_dependencies(getattr(backend, name)) for name in services):
        raise ValueError("External transitive code remains unverified before state observation")
    observers = dict(backend.state_observers) if backend else {}
    if backend and len(observers) != len(backend.state_observers):
        raise ValueError("Unique state observers required")
    stateful = {
        name for name in services
        if descriptors.get(name, {}).get("state_policy", {}).get("kind") == "observed_state"
    }
    if set(closure.policy["stateful_service_ids"]) != stateful or set(observers) != stateful:
        raise ValueError("Stateful service/observer roster differs from reviewed closure")
    modules = result["verified_module_refs"]
    manifest_dependencies = closure.manifest.as_dict()["dependencies"]
    factories = result["verified_factory_bindings"]
    live = {}
    from shadow_zoo.artifacts import json_bytes

    for name in services:
        descriptor = descriptors.get(name)
        if descriptor is None:
            raise ValueError("Runtime service lacks BackendBinding")
        factory = factories.get(name, {})
        if (factory.get("module"), factory.get("qualname")) != (
            descriptor["module"], descriptor["qualname"]
        ):
            raise ValueError("Runtime factory/service symbol differs")
        parameter_bytes = json_bytes(descriptor)
        if (factory.get("params_ref", {}).get("sha256"),
                factory.get("params_ref", {}).get("bytes")) != (
                    hashlib.sha256(parameter_bytes).hexdigest(), len(parameter_bytes)):
            raise ValueError("Runtime factory parameters differ from BackendBinding")
        if descriptor["dependency_manifest"] != {"runtime_dependencies": manifest_dependencies}:
            raise ValueError("Backend dependency manifest differs from verified runtime")
        source = modules.get(descriptor["module"], {})
        if source not in factory.get("source_refs", []):
            raise ValueError("Runtime factory lacks its service source reference")
        if source.get("sha256") != descriptor["source_artifact_digest"]:
            raise ValueError("Runtime service source differs from descriptor")
        if name in stateful:
            policy = descriptor["state_policy"]
            if policy.get("observation_scope") != "complete_declared_service_state":
                raise ValueError("Complete declared state observation remains unverified")
            observer = observer_contract(observers[name])
            if observer != policy.get("observer"):
                raise ValueError("State observer identity differs")
            if (modules.get(observer["module"], {}).get("sha256")
                    != observer["source_artifact_digest"]):
                raise ValueError("Runtime observer source differs")
            value = observers[name]()
            canonical_data(value)  # Do not let json_bytes coerce key/container types.
            content = json_bytes(value)
            reference = result["run_state_refs"][name]
            if (hashlib.sha256(content).hexdigest(), len(content)) != (
                reference["sha256"], reference["bytes"]
            ):
                raise ValueError("Fresh live state differs from verified run-state artifact")
            live[name] = reference
    _require_runtime_context(active, entry_lock)
    return {**result, "live_state_observation_verified": True, "observed_state_refs": live}


@contextmanager
def using_audited_runtime(closure, *, run_state: dict | None = None) -> Iterator[None]:
    """Bind canonical runtime custody, separate from the structural setting hash.

    The copied reference mapping stays fixed inside this context, including its
    immutable reference objects. Fresh and restored nested contexts may reuse
    equivalent references; their wire hashes do not include object identities.
    """
    _validate_run_state(run_state)
    _audited_backend(services=SERVICES)
    if type(closure) is not _canonical_runtime_type():
        raise ValueError("Canonical AuditedRuntimeClosure required")
    # ArtifactRef is canonical/immutable; copy the mapping, never payload values.
    state = None if run_state is None else dict(run_state)
    active = (closure, state)
    entry_lock = (active, closure, None, None)
    token = _RUNTIME.set(active)
    lock_token = _RUNTIME_LOCK.set(entry_lock)
    try:
        evidence = _runtime_evidence()
        current, entry_lock = _runtime_context()
        if current is not active or entry_lock[2] != _verified_run_state_hash(evidence):
            raise ValueError("Runtime entry custody differs from verified context")
        yield
        _require_runtime_context(active, entry_lock)
        _runtime_evidence()
        _require_runtime_context(active, entry_lock)
    finally:
        _RUNTIME_LOCK.reset(lock_token)
        _RUNTIME.reset(token)


def runtime_binding() -> dict | None:
    active, entry_lock = _runtime_context()
    if active is None:
        return None
    binding = active[0].binding
    _require_runtime_context(active, entry_lock)
    return binding


def require_audit(audit, contracts: dict) -> dict:
    """Pass real active-service observations to the canonical closure consumer."""
    if type(contracts) is not dict:
        raise ValueError("Explicit audited contract objects required")
    canonical_data(contracts)
    if any(type(contract) is not dict for contract in contracts.values()):
        raise ValueError("Explicit audited contract objects required")
    active, entry_lock = _runtime_context()
    if active is None:
        if any(contract.get("runtime_closure") is not None for contract in contracts.values()):
            raise ValueError("Declared runtime closure requires canonical active verification")
        return audit.require(contracts, required_schema="v2")
    evidence = _runtime_evidence()
    receipt = audit.require(
        contracts, required_schema="v2", runtime_closure=active[0], run_state=active[1],
        active_service_ids=_active_external_services(), require_active_runtime=True,
    )
    _require_runtime_context(active, entry_lock)
    return {**receipt, "runtime_observation": evidence}


@contextmanager
def using_backends(backends: MethodBackends) -> Iterator[None]:
    token = _BACKENDS.set(backends)
    try:
        yield
    finally:
        _BACKENDS.reset(token)


def _check_active(expected):
    if _runtime_context()[0] is not None:
        _runtime_evidence()
    current = backend_contract(services=tuple(expected["bindings"]), audited=True)
    if canonical_data(current) != canonical_data(expected):
        raise ValueError("Active backend binding differs from authorized binding")


@contextmanager
def audited_backends(contract: dict) -> Iterator[None]:
    """Guard already reviewed declarations during one bank/profile invocation."""
    if type(contract) is not dict:
        raise ValueError("Explicit v2 backend contract object required")
    canonical = canonical_data(contract)
    if contract.get("schema_version") != "backend-bindings-v2":
        raise ValueError("Explicit v2 backend contract required")
    # Copy prevents mutable caller metadata from changing a live authorization.
    import json

    expected = json.loads(canonical)
    _check_active(expected)
    token = _AUTHORIZED.set(expected)
    try:
        yield
        _check_active(expected)
    finally:
        _AUTHORIZED.reset(token)


def _audited_backend(*, services: tuple[str, ...] = ()) -> MethodBackends | None:
    """Admit exact container fields before audited iteration, reflection or bool."""
    backend = _BACKENDS.get()
    if backend is not None and type(backend) is not MethodBackends:
        raise ValueError("Canonical MethodBackends container required for audited use")
    if backend is None:
        return None
    if type(backend.bindings) is not tuple:
        raise ValueError("Canonical BackendBinding tuple required for audited use")
    if any(type(item) is not BackendBinding for item in backend.bindings):
        raise ValueError("Canonical BackendBinding tuple required for audited use")
    for binding in backend.bindings:
        _binding_data(binding)
    if type(backend.state_observers) is not tuple:
        raise ValueError("Explicit state observer tuple required for audited use")
    for pair in backend.state_observers:
        if (type(pair) is not tuple or len(pair) != 2 or type(pair[0]) is not str
                or type(pair[1]) is not FunctionType):
            raise ValueError("Explicit service/function observer pairs required for audited use")
    if type(backend.source_files) is not tuple:
        raise ValueError("Explicit source path tuple required for audited use")
    for path in backend.source_files:
        _source_path_type(path)
    for name in services:
        function = getattr(backend, name)
        if function is not None and type(function) is not FunctionType:
            raise ValueError("Audited backends require exact Python functions")
    return backend


def _dispatch(service, *args):
    expected = _AUTHORIZED.get()
    if expected is not None:
        if service not in expected["bindings"]:
            raise ValueError(f"Undeclared backend service: {service}")
        _check_active(expected)
    backend = _audited_backend(services=(service,)) if expected is not None else _BACKENDS.get()
    if expected is not None:
        # Select the same active callable as the audited contract collector.
        function = getattr(backend, service) if backend else None
    elif service in ("nearest_time", "pool", "activate"):
        # Preserve both legacy attribute reads and the selected branch, even
        # when the second read differs or returns None. Raw hooks are legacy.
        if backend and getattr(backend, service):
            return getattr(backend, service)(*args)
        return _native(service)(*args)
    else:
        if backend is None or getattr(backend, service) is None:
            return _native(service)(*args)
        return getattr(backend, service)(*args)
    if function is None:
        function = _native(service)
    config_snapshot = None
    if expected is not None and service == "generate_release":
        config_snapshot = canonical_data({"recipe": args[-2], "config": args[-1]})
    call_runtime = _runtime_context() if expected is not None else None
    answer = function(*args)
    if call_runtime is not None:
        _require_runtime_context(*call_runtime)
    if config_snapshot is not None and config_snapshot != canonical_data(
        {"recipe": args[-2], "config": args[-1]}
    ):
        raise ValueError("Backend modified the reviewed recipe/configuration")
    if expected is not None:
        _check_active(expected)
        _require_runtime_context(*call_runtime)
    return answer


def nearest_time(episode):
    return _dispatch("nearest_time", episode)


def pool_predictions(release, background, mia_query, aia_query):
    return _dispatch("pool", release, background, mia_query, aia_query)


def activate_reference() -> None:
    _dispatch("activate")


def generate_reference_release(member, background, recipe, config):
    return _dispatch("generate_release", member, background, recipe, config)


def synthesis_backend():
    return _dispatch("synthesis")


def merge_backend_contracts(contracts: list[dict]) -> dict:
    """Combine already bound settings without recollecting a changed active backend."""
    if type(contracts) is not list:
        raise ValueError("Explicit backend contract list required")
    canonical_data(contracts)
    result = {"services": {}, "sources": [],
              "dependency_scope": "service_modules_and_explicit_helper_files",
              "schema_version": "backend-bindings-v2", "bindings": {}}
    sources = set()
    for contract in contracts:
        if type(contract) is not dict:
            raise ValueError("Explicit v2 backend contract object required")
        canonical_data(contract)
        if contract.get("schema_version") != "backend-bindings-v2":
            raise ValueError("Explicit v2 backend contract required")
        for field in ("services", "bindings"):
            for key, value in contract[field].items():
                if (key in result[field]
                        and canonical_data(result[field][key]) != canonical_data(value)):
                    raise ValueError("Conflicting backend requirements across settings")
                result[field][key] = value
        sources.update((row["name"], row["sha256"]) for row in contract["sources"])
    result["bindings"] = dict(sorted(result["bindings"].items()))
    result["services"] = dict(sorted(result["services"].items()))
    result["sources"] = [{"name": name, "sha256": sha} for name, sha in sorted(sources)]
    return result


_CONCRETE_PATH_TYPE = type(Path())
_RUNTIME_LOCK: ContextVar[tuple | None] = ContextVar("audited_runtime_entry_lock", default=None)


def _literal_name(value) -> str:
    if type(value) is not str or not value:
        raise ValueError("Audited symbol metadata requires literal strings")
    return value


def _module_namespace(module) -> dict:
    if type(module) is not ModuleType:
        raise ValueError("Audited backend requires an exact canonical Python module")
    namespace = ModuleType.__getattribute__(module, "__dict__")
    if type(namespace) is not dict:
        raise ValueError("Audited module namespace remains unverified")
    return namespace


def _source_path_type(value) -> None:
    if type(value) is not str and type(value) is not _CONCRETE_PATH_TYPE:
        raise ValueError("Audited source paths require literal strings or concrete native Paths")


def _source_path(value) -> Path:
    _source_path_type(value)
    return Path(value).resolve()


def _immutable_literal(value):
    if type(value) is tuple:
        return [_immutable_literal(item) for item in value]
    if (value is None or type(value) is str or type(value) is bool
            or type(value) is int or type(value) is float):
        canonical_data(value)
        return value
    raise ValueError("Audited stateless functions cannot reference mutable state")


def _observed_data_type(value) -> str:
    def data_only(item):
        if type(item) is tuple:
            for child in item:
                data_only(child)
        else:
            canonical_data(item)

    try:
        data_only(value)
    except (TypeError, ValueError) as error:
        raise ValueError(
            "Opaque observed state remains unverified; "
            "requires reviewed source-bound state policy"
        ) from error
    if value is None:
        return "builtins.NoneType"
    if type(value) is str:
        return "builtins.str"
    if type(value) is bool:
        return "builtins.bool"
    if type(value) is int:
        return "builtins.int"
    if type(value) is float:
        return "builtins.float"
    if type(value) is list:
        return "builtins.list"
    if type(value) is dict:
        return "builtins.dict"
    if type(value) is tuple:
        return "builtins.tuple"
    raise ValueError(
        "Opaque observed state remains unverified; requires reviewed source-bound state policy"
    )


def _compiler_code(code) -> None:
    """Reject opaque compiler metadata before disassembly, equality or marshal."""
    def constant(value):
        if type(value) is CodeType:
            _compiler_code(value)
        elif type(value) is tuple or type(value) is frozenset:
            for item in value:
                constant(item)
        elif (value is not None and value is not Ellipsis and type(value) is not str
              and type(value) is not bytes and type(value) is not bool
              and type(value) is not int and type(value) is not float
              and type(value) is not complex):
            raise ValueError("Audited code requires exact compiler-literal constants")

    if type(code) is not CodeType:
        raise ValueError("Audited functions require exact Python code objects")
    for name in (code.co_name, code.co_qualname, code.co_filename):
        if type(name) is not str:
            raise ValueError("Audited code names and filenames require literal strings")
    for names in (code.co_names, code.co_varnames, code.co_freevars, code.co_cellvars):
        if type(names) is not tuple or any(type(name) is not str for name in names):
            raise ValueError("Audited code name rosters require exact string tuples")
    if type(code.co_consts) is not tuple:
        raise ValueError("Audited code constants require an exact tuple")
    for value in code.co_consts:
        constant(value)


def _function_metadata(function) -> None:
    """Admit direct function metadata without following user metadata attributes."""
    if type(function) is not FunctionType:
        raise ValueError("Audited backends require exact Python functions")
    for value in (function.__module__, function.__qualname__, function.__name__):
        _literal_name(value)
    _compiler_code(function.__code__)
    defaults = function.__defaults__
    if defaults is not None:
        if type(defaults) is not tuple:
            raise ValueError("Audited function defaults require an exact tuple")
        for value in defaults:
            _immutable_literal(value)
    kwdefaults = function.__kwdefaults__
    if kwdefaults is not None:
        if type(kwdefaults) is not dict or any(type(key) is not str for key in kwdefaults):
            raise ValueError("Audited keyword defaults require an exact string-keyed dict")
        for value in kwdefaults.values():
            _immutable_literal(value)


def _binding_data(binding) -> dict:
    """Read canonical storage through the trusted class, ignoring instance methods."""
    if type(binding) is not BackendBinding:
        raise ValueError("Canonical BackendBinding declarations required")
    canonical = object.__getattribute__(binding, "_canonical")
    if type(canonical) is not str:
        raise ValueError("BackendBinding canonical storage requires an exact string")
    document = BackendBinding.as_dict(binding)
    if type(document) is not dict or canonical_data(document) != canonical:
        raise ValueError("BackendBinding canonical storage differs from canonical JSON")
    service = document.get("service")
    if type(service) is not str or service not in SERVICES:
        raise ValueError("BackendBinding canonical storage requires a known literal service")
    return document


def _validate_run_state(run_state) -> None:
    if run_state is not None:
        if type(run_state) is not dict or any(type(name) is not str for name in run_state):
            raise ValueError("Run-state references require an exact string-keyed dict")


def _canonical_runtime_type():
    from shadow_zoo.audit_sources import AuditedRuntimeClosure

    return AuditedRuntimeClosure


def _run_state_hash(value) -> str:
    if (type(value) is not str or len(value) != 64
            or any(character not in "0123456789abcdef" for character in value)):
        raise ValueError("Canonical runtime verification requires an explicit run-state SHA-256")
    return value


def _verified_run_state_hash(evidence) -> str:
    if type(evidence) is not dict:
        raise ValueError("Canonical runtime verification requires an evidence object")
    return _run_state_hash(evidence.get("run_state_sha256"))


def _run_state_snapshot(run_state) -> tuple:
    """Keep G05-verified immutable ref members stable without reflecting on refs."""
    _validate_run_state(run_state)
    return () if run_state is None else tuple(run_state.items())


def _require_run_state_snapshot(run_state, snapshot) -> None:
    _validate_run_state(run_state)
    if type(snapshot) is not tuple:
        raise ValueError("Runtime reference custody snapshot requires an exact tuple")
    for pair in snapshot:
        if type(pair) is not tuple or len(pair) != 2 or type(pair[0]) is not str:
            raise ValueError("Runtime reference custody requires literal service/ref pairs")
    names = tuple(pair[0] for pair in snapshot)
    if len(set(names)) != len(names):
        raise ValueError("Runtime reference custody requires unique services")
    current = {} if run_state is None else run_state
    if (len(current) != len(snapshot)
            or any(name not in current or current[name] is not reference
                   for name, reference in snapshot)):
        raise ValueError("Active runtime reference custody differs from context entry")


def _runtime_context() -> tuple:
    """Recheck active custody before reading canonical closure fields or methods."""
    active = _RUNTIME.get()
    entry_lock = _RUNTIME_LOCK.get()
    if active is None:
        if entry_lock is not None:
            raise ValueError("Active runtime context differs from context entry")
        return None, None
    if type(active) is not tuple or len(active) != 2:
        raise ValueError("Active runtime requires an exact closure/state tuple")
    closure, run_state = active
    _validate_run_state(run_state)
    _audited_backend(services=SERVICES)
    if (type(entry_lock) is not tuple or len(entry_lock) != 4
            or entry_lock[0] is not active or entry_lock[1] is not closure):
        raise ValueError("Active runtime context differs from context entry")
    if entry_lock[2] is not None:
        _run_state_hash(entry_lock[2])
        _require_run_state_snapshot(run_state, entry_lock[3])
    elif entry_lock[3] is not None:
        raise ValueError("Runtime reference custody snapshot precedes canonical verification")
    if type(closure) is not _canonical_runtime_type():
        raise ValueError("Canonical AuditedRuntimeClosure required")
    return active, entry_lock


def _require_runtime_context(active, entry_lock) -> None:
    current, current_lock = _runtime_context()
    if current is not active or current_lock is not entry_lock:
        raise ValueError("Active runtime context differs from verified context")
