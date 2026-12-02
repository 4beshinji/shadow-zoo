"""G01 first-party boundary fixtures; no production approval or performance claim."""

import copy
import hashlib
import importlib.util
import sys
from pathlib import Path

import pytest

from shadow_zoo.audit_contracts import SEMANTIC_ITEMS
from shadow_zoo.contracts import AttributeTask, TableSchema
from shadow_zoo.method_audit import contract_hash
from shadow_zoo.methods import api, backends, configured
from shadow_zoo.methods.backend_contracts import BackendBinding, data_digest

# This is the original specification of these finite boundary fixtures, not a
# substitute reference for the algorithms they call. Source-bound manual review
# and all concrete settings are separately frozen before any candidate execution.
SPEC = b'''G01-W02 original boundary fixture specification, revision1.
The adapter must bind parameters/schema/task/profile and declared services before
body execution. Renaming an output or changing a run seed preserves setting
identity. A/B services return [1,1] and [2,2], native kernels retain value/order/ties.
Undeclared services, active swaps, changed code/defaults/global constants and
unverified state/closures cannot return an audited output. v1 is not v2 approval.
'''


def _review_document(contracts, symbols=("methods/api.py", "methods/configured.py")):
    """Private fixture declarations; manual comparison evidence is a separate artifact."""
    root = Path(api.__file__).resolve().parents[1]
    locations = [{"path": path, "symbol": "G01_bound_entry"} for path in symbols]
    findings = {
        "game": "Interface-only fixture; no inference performance claim.",
        "inputs": "Only declared visible tables and native method parameters.",
        "schema_role": "Complete TableSchema, clinical role mapping and AIA task are bound.",
        "preprocessing": "Original native preprocessing policy and row order are retained.",
        "fit_sample_predict": "Native kernels unchanged; no trained method substitution.",
        "scale": "Native numeric values are returned without new score normalization.",
        "ties": "Native stable query ordering and tie rules are retained.",
        "fallback": "Missing synthesis remains an explicit dependency error.",
        "dependencies": "Source bytes and explicit descriptors are compared; "
                        "no arbitrary closure proof.",
        "differences": "Explicit v2 bank binding and fail-closed guards; "
                       "legacy raw kernels remain callable.",
    }
    files = [{"path": str(p.relative_to(root)),
              "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}
             for p in sorted(root.rglob("*.py"))]
    identifier = "g01-boundary-fixture-v2-" + contract_hash(
        {"sources": files, "settings": contracts})
    review = {
        "review_id": identifier, "parent_review_id": None,
        "reviewer": "test-only fixture declarations after separate source review",
        "reviewed_on": "2026-10-19", "claim_scope": "project_original", "scope_reason": None,
        "verdict": "first_party_original", "comparison_status": "verified",
        "primary_references": [{
            "reference_id": "boundary-spec", "kind": "original_spec", "locator": "test:SPEC",
            "sha256": hashlib.sha256(SPEC).hexdigest(), "acquisition_status": "acquired",
            "artifact_integrity": {"status": "verified", "evidence_ref": "test:SPEC-bytes",
                                   "reason": "Literal test-only original fixture spec."},
            "spec_id": "G01-boundary-fixture", "revision": "1", "sections": ["contract"],
            "symbols": ["SPEC"],
        }],
        "implementation_symbols": locations,
        "semantics": {name: {
            "status": "verified", "finding": findings[name], "reason": None,
            "reference_locators": [{"reference_id": "boundary-spec", "location": "contract"}],
            "implementation_locators": locations,
        } for name in SEMANTIC_ITEMS},
        "runtime_sources": files,
        "dynamic": {"required": False, "status": "not_required",
                    "reason": "Fixture admission metadata; dynamic results separately recorded.",
                    "evidence_refs": []},
    }
    return {
        "schema_version": "method-connection-audit-v2",
        "methods": {key: {"contract_sha256": contract_hash(value),
                          "reviews": [review["review_id"]]} for key, value in contracts.items()},
        "reviews": {review["review_id"]: review},
    }


def service_a(episode):
    return [1.0, 1.0]


def service_b(episode):
    return [2.0, 2.0]


def service_default(episode, value=1.0):
    return [value, value]


CONSTANT = 1.0


def service_global(episode):
    return [CONSTANT, CONSTANT]


def _binding(function, service="nearest_time", **changes):
    state = {"kind": "stateless", "provenance": "fixture_source", "changes": "new_review",
             "verification_status": "source_reviewed", "evidence_ref": "G01-finite-source-review"}
    declarations = {
        "dependency_manifest": {"python": "3.11.11", "fixture": "G01-original-v1"},
        "config": {}, "declared_state_digest": data_digest(state), "state_policy": state,
        "backend_id": "G01-fixture", "version": "1", "abi": "python_function",
        "allowed_roles": ("release", "background", "query"), "allowed_columns": (),
        "output_scale": "literal_fixture_value", "ties": "unchanged_order", "fallback": "none",
    }
    declarations.update(changes)
    return backends.describe_backend(service, function, **declarations)


def test_binding_is_one_data_only_type_and_defensive_snapshot():
    binding = _binding(service_a)
    value = binding.as_dict()
    value["config"]["changed"] = 1
    assert binding.as_dict()["config"] == {}
    assert type(binding) is BackendBinding
    with pytest.raises(AttributeError):
        binding._canonical = "modified"
    with pytest.raises(ValueError, match="finite"):
        _binding(service_a, config={"x": float("nan")})


def test_external_a_to_b_and_descriptor_mismatch_refuse_before_output():
    a = backends.MethodBackends(nearest_time=service_a, bindings=(_binding(service_a),))
    b = backends.MethodBackends(nearest_time=service_b, bindings=(_binding(service_b),))
    with backends.using_backends(a):
        expected = backends.backend_contract(services=("nearest_time",), audited=True)
        with backends.audited_backends(expected):
            assert backends.nearest_time(None) == [1.0, 1.0]
            with backends.using_backends(b), pytest.raises(ValueError, match="Active backend"):
                backends.nearest_time(None)
    with backends.using_backends(backends.MethodBackends(
        nearest_time=service_b, bindings=(_binding(service_a),)
    )), pytest.raises(ValueError, match="callable/descriptor"):
        backends.backend_contract(services=("nearest_time",), audited=True)


def test_unbound_external_and_undeclared_service_fail_before_body(monkeypatch):
    with backends.using_backends(backends.MethodBackends(nearest_time=service_a)):
        assert backends.nearest_time(None) == [1.0, 1.0]  # legacy direct API
        with pytest.raises(ValueError, match="Missing audited"):
            backends.backend_contract(services=("nearest_time",), audited=True)
    empty = backends.backend_contract(services=(), audited=True)
    calls = []
    monkeypatch.setattr(backends, "_native", lambda name: calls.append(name))
    with backends.audited_backends(empty), pytest.raises(ValueError, match="Undeclared"):
        backends.nearest_time(None)
    assert calls == []


@pytest.mark.parametrize("function,field,change", [
    (service_default, "__defaults__", (2.0,)),
    (service_a, "__code__", service_b.__code__),
])
def test_loaded_code_or_defaults_swap_is_detected(monkeypatch, function, field, change):
    descriptor = _binding(function)
    with backends.using_backends(backends.MethodBackends(
        nearest_time=function, bindings=(descriptor,)
    )):
        expected = backends.backend_contract(services=("nearest_time",), audited=True)
        with backends.audited_backends(expected):
            monkeypatch.setattr(function, field, change)
            with pytest.raises(ValueError, match="callable/descriptor"):
                backends.nearest_time(None)
            monkeypatch.undo()


def test_declared_global_constant_change_is_detected(monkeypatch):
    descriptor = _binding(service_global)
    with backends.using_backends(backends.MethodBackends(
        nearest_time=service_global, bindings=(descriptor,)
    )):
        expected = backends.backend_contract(services=("nearest_time",), audited=True)
        with backends.audited_backends(expected):
            monkeypatch.setattr(__import__(__name__, fromlist=["CONSTANT"]), "CONSTANT", 2.0)
            with pytest.raises(ValueError, match="callable/descriptor"):
                backends.nearest_time(None)
            monkeypatch.undo()


def test_native_identity_and_missing_synthesis_are_explicit():
    expected = backends.backend_contract(services=("nearest_time", "synthesis"), audited=True)
    assert expected["bindings"]["nearest_time"]["backend_id"] == "shadow_zoo.native.nearest_time"
    assert expected["bindings"]["synthesis"]["availability"] == "missing"
    from shadow_zoo.input_contracts import MethodDependencyError

    with backends.audited_backends(expected), pytest.raises(MethodDependencyError):
        backends.synthesis_backend()


def test_v1_cannot_authorize_configured_body(monkeypatch):
    import pandas as pd

    schema = TableSchema(("x",), ("x",), ())
    request = {"id": "output", "method": "tabular.generator.identity", "parameters": {}}
    calls = []
    monkeypatch.setattr(configured, "_generate", lambda *args: calls.append(args))
    with pytest.raises(ValueError, match="Required method audit schema"):
        configured.generate_bank(pd.DataFrame({"x": [1]}), pd.DataFrame({"x": [2]}), schema, 1,
                                 {"methods": [request], "static_audit": {
                                     "schema_version": "method-connection-audit-v1",
                                     "methods": {}, "reviews": {}}})
    assert calls == []


def test_setting_identity_labels_seeds_task_schema_and_config():
    from .test_clinical_methods import ROLES, SCHEMA

    config = {"schema": {"ranges": {}}, "population": {"age_range": [40, 74]}}
    request = {"id": "a", "mechanism": "recipe", "parameters": {"mechanism": "identity"}}
    a = api.request_contract(request, "generator", ROLES, schema=SCHEMA, config=config)
    b = api.request_contract({**request, "id": "b"}, "generator", ROLES,
                             schema=SCHEMA, config=config)
    assert a == b
    changed = copy.deepcopy(config)
    changed["population"]["age_range"] = [41, 74]
    assert a != api.request_contract(request, "generator", ROLES, schema=SCHEMA, config=changed)
    schema = TableSchema(("x", "y", "target"), ("x", "y"), ("target",))
    request = {"id": "a", "method": "tabular.aia.knn",
               "parameters": {"reference": "release", "neighbors": 1}}
    first = configured.setting_contract(request, schema, "aia",
                                        attribute=AttributeTask("target", ("x",)))
    second = configured.setting_contract(request, schema, "aia",
                                         attribute=AttributeTask("target", ("y",)))
    assert first != second
    assert first == configured.setting_contract({**request, "id": "renamed"}, schema, "aia",
                                                attribute=AttributeTask("target", ("x",)))


def test_direct_profile_entries_fail_before_body_without_v2_review(monkeypatch):
    from shadow_zoo.contextual import GenerationContext, VisibleEpisode

    from .test_clinical_methods import ROLES, SCHEMA, frame

    request = {"id": "a", "mechanism": "recipe", "parameters": {"mechanism": "identity"}}
    config = {"schema": {"ranges": {}}, "population": {"age_range": [40, 74]}}
    c, b = frame(4, 1), frame(5, 2)
    calls = []
    monkeypatch.setattr(api, "_generate_profile", lambda *a, **kw: calls.append(a))
    monkeypatch.setattr(api, "_predict_profile", lambda *a, **kw: calls.append(a))
    with pytest.raises(ValueError):
        api.generate_profile([request], GenerationContext(SCHEMA, c, b, 7, config), ROLES)
    with pytest.raises(ValueError):
        api.predict_profile([request], VisibleEpisode(SCHEMA, c, b, c, ("a", "b", "c", "d")), ROLES)
    assert calls == []


OBSERVED_STATE = {"value": 1.0}


def service_observed(episode):
    return [OBSERVED_STATE["value"], OBSERVED_STATE["value"]]


def observe_state():
    return OBSERVED_STATE.copy()


def test_state_values_do_not_change_structural_policy_but_need_verified_runtime(monkeypatch):
    policy = {"kind": "observed_state", "verification_status": "source_reviewed",
              "evidence_ref": "G01-original-observed-state-fixture",
              "observation_scope": "complete_declared_service_state",
              "observer": backends.observer_contract(observe_state)}
    first = _binding(service_observed, state_policy=policy,
                     declared_state_digest=data_digest(policy))
    monkeypatch.setitem(OBSERVED_STATE, "value", 2.0)
    second = _binding(service_observed, state_policy=policy,
                      declared_state_digest=data_digest(policy))
    assert first == second
    with backends.using_backends(backends.MethodBackends(
        nearest_time=service_observed, bindings=(second,),
        state_observers=(("nearest_time", observe_state),),
    )), pytest.raises(ValueError, match="runtime closure verification"):
        backends.backend_contract(services=("nearest_time",), audited=True)


def test_old_v2_task_or_config_binding_refuses_before_calculation(monkeypatch):
    import pandas as pd

    from .test_clinical_methods import ROLES, SCHEMA, audit_for, frame

    request = {"id": "release", "mechanism": "recipe", "parameters": {"mechanism": "identity"}}
    config = {"schema": {"ranges": {}}, "population": {"age_range": [40, 74]}}
    params = {"methods": [request], "columns": ROLES.roles, "config": config,
              "static_audit": audit_for([request], "generator", config=config)}
    params["config"]["population"]["age_range"] = [41, 74]
    calls = []
    monkeypatch.setattr(api, "_generate_profile", lambda *args: calls.append(args))
    with pytest.raises(ValueError):
        api.generate_bank(frame(4, 1), frame(5, 2), SCHEMA, 7, params)
    schema = TableSchema(("x", "y", "target"), ("x", "y"), ("target",))
    first, second = AttributeTask("target", ("x",)), AttributeTask("target", ("y",))
    r = {"id": "a", "method": "tabular.aia.knn",
         "parameters": {"reference": "release", "neighbors": 1}}
    contract = configured.setting_contract(r, schema, "aia", attribute=first)
    p = {"methods": [r],
         "static_audit": _review_document({configured.review_key(contract): contract})}
    data = pd.DataFrame({"x": [1., 2.], "y": [3., 4.], "target": ["a", "b"]})
    monkeypatch.setattr(configured, "predict_attribute_bank", lambda *args: calls.append(args))
    with pytest.raises(ValueError):
        configured.predict_aia_bank(data, data, data.loc[:, ["y"]], schema, second, p)
    assert calls == []


def test_caller_configuration_alias_cannot_change_reviewed_body(monkeypatch):
    from .test_clinical_methods import ROLES, SCHEMA, audit_for, frame

    request = {"id": "release", "mechanism": "recipe", "parameters": {"mechanism": "identity"}}
    config = {"schema": {"ranges": {}}, "population": {"age_range": [40, 74]}}
    p = {"methods": [request], "columns": ROLES.roles, "config": config,
         "static_audit": audit_for([request], "generator", config=config)}
    seen = []

    def body(requests, context, columns):
        config["population"]["age_range"] = [60, 60]
        seen.append(copy.deepcopy(context.config))
        return {"release": context.member.copy()}, {}

    monkeypatch.setattr(api, "_generate_profile", body)
    api.generate_bank(frame(4, 1), frame(5, 2), SCHEMA, 7, p)
    assert seen[0]["population"]["age_range"] == [40, 74]


def test_native_values_query_order_and_sorted_tie_mean_are_unchanged():
    import pandas as pd

    from shadow_zoo.methods.common.aia_contracts import VisibleAIAEpisode
    from shadow_zoo.methods.common.tabular import COLUMNS, QI

    release = pd.DataFrame({name: [0, 0, 0] for name in COLUMNS})
    release.loc[:, ["age", "time"]] = [[50, 2], [50, 6], [60, 9]]
    background = release.copy()
    query = release.loc[[2, 0, 2], QI].reset_index(drop=True)
    episode = VisibleAIAEpisode(release.iloc[[2, 1, 0]], background, query)
    expected = backends.backend_contract(services=("nearest_time",), audited=True)
    legacy = backends.nearest_time(episode)
    with backends.audited_backends(expected):
        actual = backends.nearest_time(episode)
    assert list(legacy) == [9.0, 4.0, 9.0]
    assert list(actual) == [9.0, 4.0, 9.0]


def test_canonical_descriptor_data_preserves_native_integers_and_numeric_identity():
    large = 2**60 + 1
    binding = _binding(service_a, config={"large": large, "numeric": 1})
    assert binding.config["large"] == large
    assert type(binding.config["large"]) is int
    assert data_digest({"numeric": 1}) != data_digest({"numeric": 1.0})
    config = binding.config
    config["numeric"] = 4
    assert binding.config["numeric"] == 1
    for value in ({1: "coerced"}, {"tuple": (1, 2)}, {"bad": float("inf")}):
        with pytest.raises(ValueError):
            _binding(service_a, config=value)


def test_declared_runtime_without_active_canonical_consumer_stops_before_reader():
    class Reader:
        def require(self, *args, **kwargs):
            pytest.fail("declared closure cannot be treated as metadata-only execution")

    with pytest.raises(ValueError, match="canonical active verification"):
        backends.require_audit(Reader(), {"setting": {"runtime_closure": {"declared": True}}})


@pytest.mark.parametrize("optimize", [0, 1, 2])
def test_audited_loaded_body_must_match_current_source(tmp_path, monkeypatch, optimize):
    module_name = "g01_loaded_source_fixture"
    source = tmp_path / (module_name + ".py")
    original = ("from __future__ import annotations\n"
                "def service(episode):\n    return [1.0, 1.0]\n")
    source.write_text(original)
    spec = importlib.util.spec_from_file_location(module_name, source)
    module = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, module_name, module)
    # Source-defined future flags and each supported optimization level are explicit.
    exec(compile(original, str(source), "exec", dont_inherit=True, optimize=optimize),
         module.__dict__)
    descriptor = _binding(module.service)
    assert descriptor.qualname == "service"
    source.write_text(original.replace("[1.0, 1.0]", "[2.0, 2.0]"))
    with backends.using_backends(backends.MethodBackends(nearest_time=module.service)):
        assert backends.backend_contract()["services"]["nearest_time"] == module_name + ".service"
    # A new descriptor is also refused: old loaded body is not the edited source.
    with pytest.raises(ValueError, match="current source"):
        _binding(module.service)
    with backends.using_backends(backends.MethodBackends(
        nearest_time=module.service, bindings=(descriptor,)
    )), pytest.raises(ValueError, match="current source"):
        backends.backend_contract(services=("nearest_time",), audited=True)
    with pytest.raises(ValueError, match="current source"):
        backends.observer_contract(module.service)


def service_helper(episode):
    return service_a(episode)


def service_nested_helper(episode):
    return [service_a(episode) for _ in (0,)]


@pytest.mark.parametrize("function", [service_helper, service_nested_helper])
@pytest.mark.parametrize("kind", ["stateless", "observed_state"])
def test_state_observation_is_not_transitive_code_authentication(kind, function):
    policy = {"kind": kind, "provenance": "fixture_source", "changes": "new_review",
              "verification_status": "source_reviewed", "evidence_ref": "G01-finite-source-review",
              "scope": "complete_declared_service_state"}
    descriptor = _binding(function, state_policy=policy,
                          declared_state_digest=data_digest(policy))
    with backends.using_backends(backends.MethodBackends(
        nearest_time=function, bindings=(descriptor,)
    )), pytest.raises(ValueError, match="transitive code remains unverified"):
        backends.backend_contract(services=("nearest_time",), audited=True)
    with pytest.raises(ValueError, match="observer transitive code"):
        backends.observer_contract(function)


def test_native_explicit_helper_code_change_refuses_before_output(monkeypatch):
    from shadow_zoo.methods.aia.nearest import reference

    expected = backends.backend_contract(services=("nearest_time",), audited=True)
    policy = expected["bindings"]["nearest_time"]["config"]["native_symbol_policy"]
    assert [row["qualname"] for row in policy["symbols"]] == ["nearest_time", "blocked_nearest"]
    with backends.audited_backends(expected):
        monkeypatch.setattr(reference.blocked_nearest, "__code__", service_a.__code__)
        with pytest.raises(ValueError, match="current source"):
            backends.nearest_time(None)
        monkeypatch.undo()


@pytest.mark.parametrize("field,value", [
    ("QI", ("age",)),
    ("COLUMNS", ("age",)),
    ("CATEGORICAL", {"sex"}),
])
def test_native_explicit_clinical_values_change_refuses_before_output(monkeypatch, field, value):
    from shadow_zoo.methods.common import tabular

    expected = backends.backend_contract(services=("nearest_time",), audited=True)
    with backends.audited_backends(expected):
        monkeypatch.setattr(tabular, field, value)
        with pytest.raises(ValueError, match="Active backend"):
            backends.nearest_time(None)
        monkeypatch.undo()


def test_lazy_dependency_error_preserves_canonical_reexport_and_missing_messages():
    from shadow_zoo.input_contracts import MethodDependencyError

    assert backends.MethodDependencyError is MethodDependencyError
    for function, method, requirement in [
        (backends._missing_generate_release, "reference_generator",
         "requires an explicit external synthesis backend"),
        (backends._missing_synthesis, "reference_copula", "requires an explicit synthesis backend"),
    ]:
        with pytest.raises(MethodDependencyError) as caught:
            function()
        assert type(caught.value) is MethodDependencyError
        assert str(caught.value) == method + ": " + requirement
        assert caught.value.details["method"] == method


@pytest.mark.parametrize("mode", ["wrong_version", "missing_distribution"])
def test_native_dependency_metadata_change_refuses_before_output(monkeypatch, mode):
    from importlib import metadata

    expected = backends.backend_contract(services=("nearest_time",), audited=True)
    actual_version = metadata.version

    def changed_version(distribution):
        if distribution == "numpy":
            if mode == "missing_distribution":
                raise metadata.PackageNotFoundError(distribution)
            return "unreviewed-version"
        return actual_version(distribution)

    with backends.audited_backends(expected):
        monkeypatch.setattr(metadata, "version", changed_version)
        with pytest.raises(ValueError, match="Native audited dependency"):
            backends.nearest_time(None)
        monkeypatch.undo()


@pytest.mark.parametrize("entry", ["service", "observer"])
def test_same_code_copied_globals_refuses_audited_identity(monkeypatch, entry):
    from types import FunctionType

    original = service_global if entry == "service" else observe_state
    separate_globals = dict(original.__globals__)
    separate_globals["CONSTANT"] = 2.0
    separate_globals["OBSERVED_STATE"] = {"value": 2.0}
    clone = FunctionType(original.__code__, separate_globals, original.__name__,
                         original.__defaults__)
    clone.__qualname__ = original.__qualname__
    clone.__kwdefaults__ = original.__kwdefaults__
    module = sys.modules[original.__module__]
    monkeypatch.setattr(module, original.__name__, clone)
    assert clone.__code__ is original.__code__
    assert clone.__globals__ is not vars(module)
    # Preserve the low-level legacy source collector; audited constructors must
    # reject this direct source/state namespace mismatch without calling a body.
    assert backends._function_source(clone).is_file()
    with pytest.raises(ValueError, match="globals differ from canonical module"):
        if entry == "service":
            _binding(clone)
        else:
            backends.observer_contract(clone)


def service_builtin(episode):
    return [len(episode), len(episode)]


def observe_builtin_state():
    return dict(OBSERVED_STATE)


@pytest.mark.parametrize("entry", ["service", "observer"])
def test_same_code_canonical_globals_alternate_builtins_refuses(monkeypatch, entry):
    from types import FunctionType

    original = service_builtin if entry == "service" else observe_builtin_state
    # Positive constructors use the actual interpreter namespace, without
    # invoking either calculation or observer body.
    if entry == "service":
        _binding(original)
    else:
        backends.observer_contract(original)
    module = sys.modules[original.__module__]
    alternate = dict(original.__builtins__)
    alternate.update({"len": int, "dict": str})
    with monkeypatch.context() as creation:
        creation.setitem(vars(module), "__builtins__", alternate)
        clone = FunctionType(original.__code__, vars(module), original.__name__,
                             original.__defaults__)
    clone.__qualname__ = original.__qualname__
    clone.__kwdefaults__ = original.__kwdefaults__
    monkeypatch.setattr(module, original.__name__, clone)
    assert clone.__code__ is original.__code__
    assert clone.__globals__ is vars(module)
    assert clone.__builtins__ is alternate
    assert backends._function_source(clone).is_file()
    with pytest.raises(ValueError, match="builtins differ from canonical interpreter"):
        if entry == "service":
            _binding(clone)
        else:
            backends.observer_contract(clone)


@pytest.mark.parametrize("false_backend", [False, True])
@pytest.mark.parametrize("service", ["nearest_time", "pool", "activate",
                                     "generate_release", "synthesis"])
def test_raw_falsey_callable_and_backend_preserve_legacy_dispatch(
    monkeypatch, service, false_backend
):
    from shadow_zoo.methods.aia.nearest import reference

    events = []

    class FalseCallable:
        def __bool__(self):
            events.append("callable_bool")
            return False

        def __call__(self, *args):
            events.append(("explicit", args))
            return ("explicit", args)

    class FalseBackends(backends.MethodBackends):
        def __bool__(self):
            events.append("backend_bool")
            return False

    def native(*args):
        events.append(("native", args))
        return ("native", args)

    monkeypatch.setattr(reference, "nearest_time", native)
    monkeypatch.setattr(reference, "pool_predictions", native)
    backend_type = FalseBackends if false_backend else backends.MethodBackends
    backend = backend_type(**{service: FalseCallable()})
    functions = {
        "nearest_time": (backends.nearest_time, ("episode",)),
        "pool": (backends.pool_predictions, ("release", "background", "mia", "aia")),
        "activate": (backends.activate_reference, ()),
        "generate_release": (backends.generate_reference_release,
                             ("member", "background", "recipe", "config")),
        "synthesis": (backends.synthesis_backend, ()),
    }
    function, args = functions[service]
    with backends.using_backends(backend):
        answer = function(*args)
    if service in ("nearest_time", "pool", "activate"):
        prefix = ["backend_bool"] if false_backend else ["callable_bool"]
        assert answer == (None if service == "activate" else ("native", args))
        assert events == prefix + ([] if service == "activate" else [("native", args)])
    else:
        assert answer == ("explicit", args)
        assert events == [("explicit", args)]


@pytest.mark.parametrize("entry", ["contract", "active_services", "runtime",
                                   "audited_context", "guarded_dispatch"])
def test_audited_container_hooks_refuse_before_bool_fields_or_external_body(entry):
    calls = []

    class FalseBackends(backends.MethodBackends):
        def __bool__(self):
            calls.append("bool")
            return False

        def __getattribute__(self, name):
            if name in {"nearest_time", "pool", "activate", "generate_release", "synthesis",
                        "bindings", "state_observers", "source_files"}:
                calls.append(("field", name))
            return super().__getattribute__(name)

    def unbound(episode):
        calls.append(("body", episode))
        return [2.0, 2.0, 2.0]

    native = backends.backend_contract(services=("nearest_time",), audited=True)
    with backends.using_backends(FalseBackends(nearest_time=unbound)):
        with pytest.raises(ValueError, match="Canonical MethodBackends container required"):
            if entry == "contract":
                backends.backend_contract(services=("nearest_time",), audited=True)
            elif entry == "active_services":
                backends._active_external_services()
            elif entry == "runtime":
                token = backends._RUNTIME.set((object(), {}))
                try:
                    backends._runtime_evidence()
                finally:
                    backends._RUNTIME.reset(token)
            elif entry == "audited_context":
                with backends.audited_backends(native):
                    backends.nearest_time(None)
            else:
                token = backends._AUTHORIZED.set(native)
                try:
                    backends.nearest_time(None)
                finally:
                    backends._AUTHORIZED.reset(token)
    assert calls == []


# Consolidated direct metadata boundaries: first-party literal zero-hook fixtures.
ENTRY_POINTS = ("contract", "active_services", "runtime", "audited_context", "dispatch")
MALFORMED_CASES = (
    "bindings_list", "bindings_tuple_subclass", "binding_proxy", "binding_subclass",
    "observers_list", "observers_tuple_subclass", "pair_proxy", "pair_tuple_subclass",
    "pair_length_one", "pair_length_three", "name_str_subclass", "name_integer",
    "observer_function_proxy", "source_files_list", "source_files_tuple_subclass",
    "source_fspath_proxy", "source_native_path_subclass",
)
SERVICE_CASES = (
    ("contract", "nearest_time"), ("audited_context", "nearest_time"),
    ("dispatch", "nearest_time"),
    ("active_services", "nearest_time"), ("active_services", "pool"),
    ("active_services", "activate"), ("active_services", "generate_release"),
    ("active_services", "synthesis"),
    ("runtime", "nearest_time"), ("runtime", "pool"), ("runtime", "activate"),
    ("runtime", "generate_release"), ("runtime", "synthesis"),
)
SOURCE_LITERAL = __file__


def canonical_service(episode):
    return [1.0, 1.0]


def canonical_observer():
    return {"value": 1.0}


class FunctionSpoof:
    """Old inspect.isfunction may ask __class__; exact type must not ask."""

    def __init__(self, calls):
        object.__setattr__(self, "_calls", calls)

    @property
    def __class__(self):
        from types import FunctionType

        object.__getattribute__(self, "_calls").append("function.__class__")
        return FunctionType

    def __getattribute__(self, name):
        if name == "__class__":
            return object.__getattribute__(self, name)
        object.__getattribute__(self, "_calls").append(("function.attribute", name))
        raise AssertionError("No proxy attribute access is permitted")

    def __call__(self, *args, **kwargs):
        object.__getattribute__(self, "_calls").append("function.body")
        raise AssertionError("No proxy body is permitted")


class BindingProbe:
    def __init__(self, calls):
        self.calls = calls

    @property
    def service(self):
        self.calls.append("binding.service")
        return "nearest_time"

    def as_dict(self):
        self.calls.append("binding.as_dict")
        raise AssertionError("No fake descriptor method is permitted")


class TupleProbe(tuple):
    def __new__(cls, values, calls):
        result = tuple.__new__(cls, values)
        result.calls = calls
        return result

    def __iter__(self):
        self.calls.append("tuple.iter")
        return tuple.__iter__(self)

    def __len__(self):
        self.calls.append("tuple.len")
        return tuple.__len__(self)

    def __getitem__(self, key):
        self.calls.append(("tuple.getitem", key))
        return tuple.__getitem__(self, key)


class PairProbe:
    def __init__(self, values, calls):
        self.values, self.calls = values, calls

    def __iter__(self):
        self.calls.append("pair.iter")
        return iter(self.values)

    def __len__(self):
        self.calls.append("pair.len")
        return len(self.values)

    def __getitem__(self, key):
        self.calls.append(("pair.getitem", key))
        return self.values[key]


class NameProbe(str):
    def __new__(cls, value, calls):
        result = str.__new__(cls, value)
        result.calls = calls
        return result

    def __hash__(self):
        self.calls.append("name.hash")
        return str.__hash__(self)

    def __eq__(self, other):
        self.calls.append("name.eq")
        return str.__eq__(self, other)

    def __str__(self):
        self.calls.append("name.str")
        return str.__str__(self)


class PathProbe:
    def __init__(self, calls):
        self.calls = calls

    def __fspath__(self):
        self.calls.append("path.fspath")
        return "/tmp/g01-typed-boundary-unopened-source.py"


def _binding_and_contract():
    from shadow_zoo.methods import backends
    from shadow_zoo.methods.backend_contracts import data_digest

    # First-party descriptor declarations; source-bound static review is separate.
    state = {
        "kind": "stateless", "provenance": "fixture_source", "changes": "new_review",
        "verification_status": "source_reviewed",
        "evidence_ref": "source-bound-review.r17.json#typed-metadata-fixtures",
    }
    binding = backends.describe_backend(
        "nearest_time", canonical_service,
        dependency_manifest={
            "python": "3.11.11", "fixture": "G01-first-party-typed-metadata-boundary",
        },
        config={}, declared_state_digest=data_digest(state), state_policy=state,
        backend_id="G01-first-party-typed-metadata-boundary", version="1", abi="python_function",
        allowed_roles=(), allowed_columns=(), output_scale="literal_fixture_value",
        ties="unchanged_order", fallback="none",
    )
    with backends.using_backends(backends.MethodBackends(
        nearest_time=canonical_service, bindings=(binding,),
    )):
        contract = backends.backend_contract(services=("nearest_time",), audited=True)
    return backends, binding, contract


def _malformed_backend(case, backends, binding, calls):
    from pathlib import Path

    fields = {"nearest_time": canonical_service, "bindings": (binding,)}
    pair = ("nearest_time", canonical_observer)
    if case == "bindings_list":
        fields["bindings"] = [BindingProbe(calls)]
    elif case == "bindings_tuple_subclass":
        fields["bindings"] = TupleProbe((binding,), calls)
    elif case == "binding_proxy":
        fields["bindings"] = (BindingProbe(calls),)
    elif case == "binding_subclass":
        from shadow_zoo.methods.backend_contracts import BackendBinding

        class BindingSubclass(BackendBinding):
            @property
            def service(self):
                calls.append("binding_subclass.service")
                return "nearest_time"

            def as_dict(self):
                calls.append("binding_subclass.as_dict")
                raise AssertionError("No descriptor subclass method is permitted")

        value = object.__new__(BindingSubclass)
        object.__setattr__(value, "_canonical", binding._canonical)
        fields["bindings"] = (value,)
    elif case == "observers_list":
        fields["state_observers"] = [PairProbe(pair, calls)]
    elif case == "observers_tuple_subclass":
        fields["state_observers"] = TupleProbe((pair,), calls)
    elif case == "pair_proxy":
        fields["state_observers"] = (PairProbe(pair, calls),)
    elif case == "pair_tuple_subclass":
        fields["state_observers"] = (TupleProbe(pair, calls),)
    elif case == "pair_length_one":
        fields["state_observers"] = (("nearest_time",),)
    elif case == "pair_length_three":
        fields["state_observers"] = (("nearest_time", canonical_observer, None),)
    elif case == "name_str_subclass":
        fields["state_observers"] = ((NameProbe("nearest_time", calls), canonical_observer),)
    elif case == "name_integer":
        fields["state_observers"] = ((7, canonical_observer),)
    elif case == "observer_function_proxy":
        fields["state_observers"] = (("nearest_time", FunctionSpoof(calls)),)
    elif case == "source_files_list":
        fields["source_files"] = [PathProbe(calls)]
    elif case == "source_files_tuple_subclass":
        fields["source_files"] = TupleProbe((Path(SOURCE_LITERAL),), calls)
    elif case == "source_fspath_proxy":
        fields["source_files"] = (PathProbe(calls),)
    elif case == "source_native_path_subclass":
        native_path = type(Path())

        class NativePathSubclass(native_path):
            def __fspath__(self):
                calls.append("native_path_subclass.fspath")
                raise AssertionError("No path subclass conversion is permitted")

            def resolve(self, *args, **kwargs):
                calls.append("native_path_subclass.resolve")
                raise AssertionError("No path subclass method is permitted")

        fields["source_files"] = (NativePathSubclass(SOURCE_LITERAL),)
    else:
        raise AssertionError("Unknown literal malformed case")
    return backends.MethodBackends(**fields)


def _assert_refuses(entry, backend, backends, contract, calls):
    """Only invalid-runtime tests install a sentinel; it is never canonical."""
    entered = False
    with backends.using_backends(backend):
        if entry == "runtime":
            # An omitted early guard reaches object.verify -> AttributeError and
            # fails this ValueError assertion. No fake closure is ever admitted.
            token = backends._RUNTIME.set((object(), {}))
            try:
                with pytest.raises(ValueError):
                    backends._runtime_evidence()
            finally:
                backends._RUNTIME.reset(token)
        elif entry == "contract":
            with pytest.raises(ValueError):
                backends.backend_contract(services=("nearest_time",), audited=True)
        elif entry == "active_services":
            with pytest.raises(ValueError):
                backends._active_external_services()
        elif entry == "audited_context":
            with pytest.raises(ValueError):
                with backends.audited_backends(contract):
                    entered = True
            assert not entered
        elif entry == "dispatch":
            token = backends._AUTHORIZED.set(contract)
            try:
                with pytest.raises(ValueError):
                    backends.nearest_time(None)
            finally:
                backends._AUTHORIZED.reset(token)
        else:
            raise AssertionError("Unknown literal audited entry")
    assert calls == []


@pytest.mark.parametrize("entry", ("source", "describe", "observer"))
def test_exact_function_refuses_inspect_class_spoof_without_any_attribute(entry):
    from shadow_zoo.methods import backends

    calls = []
    function = FunctionSpoof(calls)
    with pytest.raises(ValueError):
        if entry == "source":
            backends._function_source(function, verify_loaded_source=True)
        elif entry == "describe":
            backends.describe_backend("nearest_time", function)
        else:
            backends.observer_contract(function)
    assert calls == []


@pytest.mark.parametrize("entry", ENTRY_POINTS)
@pytest.mark.parametrize("case", MALFORMED_CASES)
def test_exact_typed_metadata_refuses_before_hooks_or_consumer(entry, case):
    backends, binding, contract = _binding_and_contract()
    calls = []
    backend = _malformed_backend(case, backends, binding, calls)
    _assert_refuses(entry, backend, backends, contract, calls)


@pytest.mark.parametrize("entry,field", SERVICE_CASES)
def test_selected_or_runtime_service_field_rejects_proxy_before_attributes(entry, field):
    backends, binding, contract = _binding_and_contract()
    calls = []
    fields = {"nearest_time": canonical_service, "bindings": (binding,)}
    fields[field] = FunctionSpoof(calls)
    _assert_refuses(entry, backends.MethodBackends(**fields), backends, contract, calls)


def test_positive_exact_functions_tuples_binding_and_native_path_keep_static_contract():
    from pathlib import Path
    from types import FunctionType

    backends, binding, contract = _binding_and_contract()
    assert type(canonical_service) is FunctionType
    assert type(canonical_observer) is FunctionType
    with backends.using_backends(backends.MethodBackends(
        nearest_time=canonical_service, bindings=(binding,),
        source_files=(Path(SOURCE_LITERAL),),
    )):
        actual = backends.backend_contract(services=("nearest_time",), audited=True)
        assert actual == contract  # Same source file already present as callable source.
        assert backends._active_external_services() == ("nearest_time",)
        with backends.audited_backends(contract):
            assert backends.nearest_time(None) == [1.0, 1.0]
    assert backends.observer_contract(canonical_observer)["qualname"] == "canonical_observer"


def test_positive_exact_observer_pair_passes_only_typed_roster_boundary():
    backends, binding, _ = _binding_and_contract()
    backend = backends.MethodBackends(
        nearest_time=canonical_service, bindings=(binding,),
        state_observers=(("nearest_time", canonical_observer),),
    )
    with backends.using_backends(backend):
        assert backends._active_external_services() == ("nearest_time",)
    # No observed-state semantic claim or canonical live runtime is constructed.


class TextProbe(NameProbe):
    def strip(self, *args, **kwargs):
        self.calls.append("text.strip")
        return str.strip(self, *args, **kwargs)


class PolicyProbe:
    def __init__(self, calls):
        self.calls = calls

    def get(self, key, default=None):
        self.calls.append(("policy.get", key))
        return default


class PolicyDictProbe(dict):
    def __init__(self, values, calls):
        dict.__init__(self, values)
        self.calls = calls

    def get(self, key, default=None):
        self.calls.append(("policy_dict.get", key))
        return dict.get(self, key, default)


class ConstantProbe:
    def __init__(self, calls):
        self.calls = calls

    def __repr__(self):
        self.calls.append("constant.repr")
        return "unverified_constant"

    def __eq__(self, other):
        self.calls.append("constant.eq")
        return False

    def __hash__(self):
        self.calls.append("constant.hash")
        return object.__hash__(self)


class SignatureProbe:
    def __init__(self, calls):
        object.__setattr__(self, "_calls", calls)

    def __getattribute__(self, name):
        object.__getattribute__(self, "_calls").append(("signature.attribute", name))
        raise AssertionError("Fake signature metadata must not be interpreted")

    def __repr__(self):
        object.__getattribute__(self, "_calls").append("signature.repr")
        return "unverified_signature"


def canonical_one_argument_observer(argument):
    return {"value": 1.0}


def canonical_optional_observer(value=1.0):
    return {"value": value}


def canonical_keyword_observer(*, value=1.0):
    return {"value": value}


def canonical_variadic_observer(*args, **kwargs):
    return {"value": 1.0}


def _binding_arguments(binding):
    values = binding.as_dict()
    values.pop("schema_version")
    values["allowed_roles"] = tuple(values["allowed_roles"])
    values["allowed_columns"] = tuple(values["allowed_columns"])
    return values


def test_roster_string_subclass_rejects_before_hash_or_equality_hooks():
    backends, binding, _ = _binding_and_contract()
    calls = []
    with backends.using_backends(backends.MethodBackends(
        nearest_time=canonical_service, bindings=(binding,),
    )):
        with pytest.raises(ValueError):
            backends.backend_contract(services=(NameProbe("nearest_time", calls),), audited=True)
    assert calls == []


@pytest.mark.parametrize("field", (
    "service", "availability", "allowed_roles", "allowed_columns", "declared_state_digest",
    "roles_tuple_subclass", "columns_tuple_subclass",
))
def test_binding_text_and_rosters_reject_before_equality_hash_strip_hooks(field):
    from shadow_zoo.methods.backend_contracts import BackendBinding

    _, binding, _ = _binding_and_contract()
    values = _binding_arguments(binding)
    calls = []
    if field == "allowed_roles":
        values[field] = (TextProbe("release", calls),)
    elif field == "allowed_columns":
        values[field] = (TextProbe("time", calls),)
    elif field == "roles_tuple_subclass":
        values["allowed_roles"] = TupleProbe(("release",), calls)
    elif field == "columns_tuple_subclass":
        values["allowed_columns"] = TupleProbe(("time",), calls)
    else:
        values[field] = TextProbe(values[field], calls)
    with pytest.raises(ValueError):
        BackendBinding(**values)
    assert calls == []


def test_canonical_data_rejects_custom_type_without_metaclass_equality_or_hash():
    from shadow_zoo.methods.backend_contracts import canonical_data

    calls = []

    class EqualityMeta(type):
        def __eq__(cls, other):
            calls.append("metaclass.eq")
            return False

        def __hash__(cls):
            calls.append("metaclass.hash")
            return type.__hash__(cls)

    class UnverifiedValue(metaclass=EqualityMeta):
        pass

    value = UnverifiedValue()
    with pytest.raises(ValueError):
        canonical_data(value)
    assert calls == []


@pytest.mark.parametrize("entry", ("binding", "describe"))
@pytest.mark.parametrize("kind", ("opaque", "dict_subclass"))
def test_state_policy_type_rejects_before_custom_get(entry, kind):
    from shadow_zoo.methods.backend_contracts import BackendBinding

    backends, binding, _ = _binding_and_contract()
    values = _binding_arguments(binding)
    calls = []
    values["state_policy"] = (
        PolicyProbe(calls) if kind == "opaque"
        else PolicyDictProbe(values["state_policy"], calls)
    )
    with pytest.raises(ValueError):
        if entry == "binding":
            BackendBinding(**values)
        else:
            for key in ("service", "module", "qualname", "source_artifact_digest",
                        "loaded_code_digest"):
                values.pop(key)
            backends.describe_backend("nearest_time", canonical_service, **values)
    assert calls == []


@pytest.mark.parametrize("entry", ("source", "digest", "describe", "observer"))
def test_code_constants_reject_custom_object_without_repr_or_equality(entry):
    from shadow_zoo.methods import backends

    calls = []
    function = canonical_observer if entry == "observer" else canonical_service
    original = function.__code__
    constants = list(original.co_consts)
    assert type(constants[-1]) is float and constants[-1] == 1.0
    constants[-1] = ConstantProbe(calls)
    function.__code__ = original.replace(co_consts=tuple(constants))
    try:
        with pytest.raises(ValueError):
            if entry == "source":
                backends._function_source(function, verify_loaded_source=True)
            elif entry == "digest":
                backends._code_digest(function)
            elif entry == "describe":
                backends.describe_backend("nearest_time", function)
            else:
                backends.observer_contract(function)
    finally:
        function.__code__ = original
    assert calls == []
    assert function.__code__ is original


@pytest.mark.parametrize("case", ("zero", "one", "optional", "keyword", "variadic"))
def test_observer_uses_actual_zero_argument_abi_and_ignores_fake_signature(case):
    from shadow_zoo.methods import backends

    function = {
        "zero": canonical_observer, "one": canonical_one_argument_observer,
        "optional": canonical_optional_observer, "keyword": canonical_keyword_observer,
        "variadic": canonical_variadic_observer,
    }[case]
    baseline = backends.observer_contract(function) if case == "zero" else None
    calls = []
    absent = object()
    original = function.__dict__.get("__signature__", absent)
    function.__signature__ = SignatureProbe(calls)
    try:
        if case == "zero":
            assert backends.observer_contract(function) == baseline
        else:
            with pytest.raises(ValueError):
                backends.observer_contract(function)
    finally:
        if original is absent:
            del function.__signature__
        else:
            function.__signature__ = original
    assert calls == []


def _run_state_probe(kind, calls):
    from collections.abc import Mapping

    class MappingProbe(Mapping):
        def __iter__(self):
            calls.append("run_state.iter")
            return iter(("nearest_time",))

        def __len__(self):
            calls.append("run_state.len")
            return 1

        def __getitem__(self, key):
            calls.append(("run_state.getitem", key))
            return None

        def copy(self):
            calls.append("run_state.copy")
            return {"nearest_time": None}

    class DictProbe(dict):
        def __iter__(self):
            calls.append("run_state_dict.iter")
            return dict.__iter__(self)

        def keys(self):
            calls.append("run_state_dict.keys")
            return dict.keys(self)

        def copy(self):
            calls.append("run_state_dict.copy")
            return dict.copy(self)

    return MappingProbe() if kind == "mapping" else DictProbe({"nearest_time": None})


@pytest.mark.parametrize("kind", ("mapping", "dict_subclass"))
def test_run_state_rejects_custom_mapping_before_copy_iter_or_consumer(kind):
    backends, binding, _ = _binding_and_contract()
    calls = []
    run_state = _run_state_probe(kind, calls)
    with backends.using_backends(backends.MethodBackends(
        nearest_time=canonical_service, bindings=(binding,),
    )):
        # Negative-only sentinel: any object.verify access fails with AttributeError.
        # This sentinel must refuse at run-state admission before consumer access.
        token = backends._RUNTIME.set((object(), run_state))
        try:
            with pytest.raises(ValueError, match="(?i)run.?state"):
                backends._runtime_evidence()
        finally:
            backends._RUNTIME.reset(token)
    assert calls == []


@pytest.mark.parametrize("field", ("pool", "activate", "generate_release", "synthesis"))
def test_explicit_collector_does_not_inspect_unselected_service_proxy(field):
    backends, binding, contract = _binding_and_contract()
    calls = []
    fields = {"nearest_time": canonical_service, "bindings": (binding,)}
    fields[field] = FunctionSpoof(calls)
    with backends.using_backends(backends.MethodBackends(**fields)):
        assert backends.backend_contract(services=("nearest_time",), audited=True) == contract
    assert calls == []
    # This controls explicit collector scope, not all-active runtime admission.


@pytest.mark.parametrize("entry", ("source", "digest", "describe"))
def test_function_default_tuple_subclass_refuses_without_iteration_hooks(entry):
    from shadow_zoo.methods import backends

    calls = []
    original = canonical_optional_observer.__defaults__
    assert original == (1.0,)
    canonical_optional_observer.__defaults__ = TupleProbe((1.0,), calls)
    try:
        with pytest.raises(ValueError):
            if entry == "source":
                backends._function_source(canonical_optional_observer, verify_loaded_source=True)
            elif entry == "digest":
                backends._code_digest(canonical_optional_observer)
            else:
                backends.describe_backend("nearest_time", canonical_optional_observer)
    finally:
        canonical_optional_observer.__defaults__ = original
    assert calls == []
    assert canonical_optional_observer.__defaults__ is original


def test_exact_binding_instance_shadow_is_not_called():
    from shadow_zoo.methods.backend_contracts import BackendBinding

    backends, binding, contract = _binding_and_contract()
    assert type(binding) is BackendBinding
    calls = []

    def shadow():
        calls.append("instance.as_dict")
        raise AssertionError("Do not call instance-shadowed descriptor method")

    object.__setattr__(binding, "as_dict", shadow)
    try:
        with backends.using_backends(backends.MethodBackends(
            nearest_time=canonical_service, bindings=(binding,),
        )):
            actual = backends.backend_contract(services=("nearest_time",), audited=True)
            assert actual == contract
    finally:
        object.__delattr__(binding, "as_dict")
    assert calls == []


@pytest.mark.parametrize("service", ["nearest_time", "pool", "activate",
                                     "generate_release", "synthesis"])
@pytest.mark.parametrize("false_backend", [False, True])
@pytest.mark.parametrize("second_none", [False, True])
def test_raw_getter_sequence_preserves_original_branch_and_two_reads(
    monkeypatch, service, false_backend, second_none
):
    from shadow_zoo.methods.aia.nearest import reference

    events = []
    reads = []

    def first(*args):
        events.append(("first_body", args))
        raise AssertionError("The original raw branch calls the second attribute value")

    def second(*args):
        events.append(("second_body", args))
        return ("second", args)

    def native(*args):
        events.append(("native", args))
        return ("native", args)

    class GetterBackends(backends.MethodBackends):
        def __bool__(self):
            events.append("backend_bool")
            return not false_backend

        def __getattribute__(self, name):
            if name == service:
                reads.append(name)
                if len(reads) == 1:
                    return first
                return None if second_none else second
            return super().__getattribute__(name)

    monkeypatch.setattr(reference, "nearest_time", native)
    monkeypatch.setattr(reference, "pool_predictions", native)
    functions = {
        "nearest_time": (backends.nearest_time, ("episode",)),
        "pool": (backends.pool_predictions, ("release", "background", "mia", "aia")),
        "activate": (backends.activate_reference, ()),
        "generate_release": (backends.generate_reference_release,
                             ("member", "background", "recipe", "config")),
        "synthesis": (backends.synthesis_backend, ()),
    }
    function, args = functions[service]
    raw_three = service in ("nearest_time", "pool", "activate")
    with backends.using_backends(GetterBackends()):
        if raw_three and false_backend:
            answer = function(*args)
            assert answer == (None if service == "activate" else ("native", args))
        elif second_none:
            with pytest.raises(TypeError):
                function(*args)
        else:
            answer = function(*args)
            assert answer == (None if service == "activate" else ("second", args))
    if raw_three and false_backend:
        assert reads == []
        assert events == ["backend_bool"] + (
            [] if service == "activate" else [("native", args)]
        )
    else:
        assert reads == [service, service]
        assert events == (["backend_bool"] if raw_three else []) + (
            [] if second_none else [("second_body", args)]
        )
