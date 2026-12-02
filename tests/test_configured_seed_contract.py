"""AD03-W01: unchanged JSON seed guard and recorded native child dispatch.

Child generation bodies are test stubs; these tests certify no clinical output,
backend profile behavior, RNG independence, paper reproduction or privacy claim.
"""

import copy

import pandas as pd
import pytest

from shadow_zoo import experiment_matrix
from shadow_zoo.contextual import GenerationContext
from shadow_zoo.contracts import TableSchema
from shadow_zoo.methods import configured, configured_clinical
from shadow_zoo.methods.common.tabular import CATEGORICAL, COLUMNS
from shadow_zoo.methods.generators.rare_survival import processing as composition
from shadow_zoo.methods.generators.structure_transport import recalibration

from .test_configured_methods import matrix_fixture

RESERVED_KEYS = ("seed", "seeds", "random_state")
LOCATIONS = ("direct", "steps_list", "base_dict", "dict_list_mixed")
ROLES = {role: f"seed_fixture_{role}" for role in COLUMNS}
SCHEMA = TableSchema(
    tuple(ROLES[role] for role in COLUMNS),
    tuple(ROLES[role] for role in COLUMNS if role not in CATEGORICAL),
    tuple(ROLES[role] for role in COLUMNS if role in CATEGORICAL),
)
STEPS = [
    {"mechanism": "identity"},
    {"mechanism": "quantization", "scope": "clinical", "width": 0.5},
    {"mechanism": "outcome_swap", "fraction": 0.5},
]
# Direct NumPy 2.4.6 primitive oracle, frozen separately before project execution.
# No expected value is calculated by calling the production derivation/helper.
CHILD_SEEDS = {
    0: [2968811710, 3964924996, 3141116543],
    81: [3363100255, 1298538147, 3781094258],
    82: [1578610759, 3464409131, 478897268],
    26100611: [2780530005, 2954812931, 1319784989],
    26100731: [3084295672, 812601467, 2144252484],
    2**32 - 1: [1992424968, 989230592, 1874926788],
}


def request(method, parameters):
    return {"id": "answer", "method": method, "parameters": parameters}


def parameters_with_key(key, location):
    parameters = {"steps": copy.deepcopy(STEPS)}
    if location == "direct":
        parameters[key] = 99
    elif location == "steps_list":
        parameters["steps"][0][key] = 99
    elif location == "base_dict":
        parameters["base"] = {"mechanism": "identity", key: 99}
    else:
        parameters["steps"][0]["nested"] = {"rows": [{"payload": [{key: 99}]}]}
    return parameters


@pytest.mark.parametrize("key", RESERVED_KEYS)
@pytest.mark.parametrize("location", LOCATIONS)
def test_reserved_keys_refuse_before_clinical_validation(monkeypatch, key, location):
    native_calls = []

    def unexpected_native(*args):
        native_calls.append(args)
        pytest.fail("native validation must not precede the recursive seed guard")

    monkeypatch.setattr(configured_clinical, "validate_parameters", unexpected_native)
    setting = request("clinical.generator.composition", parameters_with_key(key, location))
    before = copy.deepcopy(setting)
    with pytest.raises(ValueError, match="Seeds belong to the external run"):
        configured.validate_setting(setting, SCHEMA, "generator")
    assert native_calls == []
    assert setting == before


@pytest.mark.parametrize("key", [0, False, None])
@pytest.mark.parametrize("location", LOCATIONS)
def test_nonstring_dictionary_keys_refuse_before_clinical_validation(monkeypatch, key, location):
    # A malformed Python mapping is rejected; this is not a new JSON key type.
    calls = []
    monkeypatch.setattr(
        configured_clinical, "validate_parameters", lambda *args: calls.append(args)
    )
    with pytest.raises(ValueError, match="Seeds belong to the external run"):
        configured.validate_setting(
            request("clinical.generator.composition", parameters_with_key(key, location)),
            SCHEMA, "generator",
        )
    assert calls == []


def test_reserved_words_as_scalar_values_remain_legal():
    schema = TableSchema(RESERVED_KEYS, RESERVED_KEYS, ())
    setting = request("tabular.mia.distance", {"columns": list(RESERVED_KEYS)})
    configured.validate_setting(setting, schema, "mia")
    configured._no_seeds({"text": "seed", "nested": ["seeds", {"value": "random_state"}]})


@pytest.mark.parametrize("depth", [0, 1, 3, 9, 24])
@pytest.mark.parametrize("key", RESERVED_KEYS)
def test_recursive_json_depths_keep_reserved_key_refusal(monkeypatch, depth, key):
    nested = {key: 99}
    for index in range(depth):
        nested = {"child": [nested]} if index % 2 else [{"child": nested}]
    parameters = {"steps": copy.deepcopy(STEPS), "nested": nested}
    calls = []
    monkeypatch.setattr(
        configured_clinical, "validate_parameters", lambda *args: calls.append(args)
    )
    with pytest.raises(ValueError, match="Seeds belong to the external run"):
        configured.validate_setting(request("clinical.generator.composition", parameters),
                                    SCHEMA, "generator")
    assert calls == []


@pytest.mark.parametrize("key", RESERVED_KEYS)
def test_legal_matrix_path_expands_then_seed_guard_stops_prepare_before_audit_or_generation(
    tmp_path, monkeypatch, key
):
    config = matrix_fixture()
    config["parameters"][0] = {
        "path": ["generator", "params", "methods", 0, "parameters", "rounding"],
        "values": [{"age": 1, key: 99}],
    }
    config["processing_seeds"] = [81]
    cells = experiment_matrix.expand(config)
    assert len(cells) == 1
    assert cells[0]["config"]["generator"]["params"]["methods"][0]["parameters"]["rounding"][
        key] == 99
    generation_calls, audit_calls = [], []

    def unexpected_generation(*args, **kwargs):
        generation_calls.append((args, kwargs))
        pytest.fail("generation must not run after an invalid method parameter")

    def unexpected_audit(*args, **kwargs):
        audit_calls.append((args, kwargs))
        pytest.fail("the recursive seed guard must precede missing setting audit lookup")

    monkeypatch.setattr(configured, "_generate", unexpected_generation)
    monkeypatch.setattr(configured_clinical, "generate", unexpected_generation)
    monkeypatch.setattr(configured, "MethodAudits", unexpected_audit)
    with pytest.raises(ValueError, match="Seeds belong to the external run"):
        experiment_matrix.run(config, tmp_path, until="prepare")
    assert audit_calls == generation_calls == []
    # Legal paths publish the matrix lock before cell preparation; AD01 differs.
    assert (tmp_path / "matrix.lock.json").is_file()
    assert not list(tmp_path.rglob("generate-seal.json"))


def clinical_inputs(root):
    values = {
        "age": [45, 50, 55, 60], "sex": [0, 1, 0, 1],
        "prefecture": ["a", "b", "a", "b"], "BMI": [20.0, 21.0, 22.0, 23.0],
        "SBP": [110.0, 120.0, 130.0, 140.0], "TG": [100.0, 110.0, 120.0, 130.0],
        "HDL": [40.0, 45.0, 50.0, 55.0], "ALT": [15.0, 20.0, 25.0, 30.0],
        "smoking": [0, 0, 1, 1], "FPG": [80.0, 90.0, 100.0, 110.0],
        "time": [1.0, 2.0, 3.0, 4.0], "onset": [0, 1, 0, 0], "death": [0, 0, 1, 0],
    }
    native = pd.DataFrame(values).loc[:, COLUMNS]
    background = native.copy(deep=True)
    background["SBP"] += 5
    config = {"schema": {"ranges": {}}, "population": {"age_range": [40, 74]}}
    context = GenerationContext(SCHEMA, native.rename(columns=ROLES),
                                background.rename(columns=ROLES), root, config)
    context.validate()
    return context, native, background


@pytest.mark.parametrize("root", list(CHILD_SEEDS))
def test_composition_forwards_root_and_three_literal_child_seeds_in_step_order(monkeypatch, root):
    context, native, reference = clinical_inputs(root)
    parameters = {"steps": copy.deepcopy(STEPS)}
    before = copy.deepcopy(parameters)
    configured.validate_setting(request("clinical.generator.composition", parameters),
                                SCHEMA, "generator")
    original_generate = composition.bank.generate
    calls = []

    def record_children(member, background, config, recipe):
        if recipe["mechanism"] == "composition":
            assert recipe["seed"] == root
            return original_generate(member, background, config, recipe)
        pd.testing.assert_frame_equal(background, reference)
        assert config == context.config
        expected = native.copy(deep=True)
        expected["BMI"] += sum(range(1, len(calls) + 1))
        pd.testing.assert_frame_equal(member, expected)
        calls.append(copy.deepcopy(recipe))
        result = member.copy(deep=True)
        result["BMI"] += len(calls)
        return result, {"recording_stub_step": len(calls)}

    monkeypatch.setattr(composition.bank, "generate", record_children)
    output, detail = configured_clinical.generate(
        context, ROLES, "clinical.generator.composition", parameters
    )
    assert calls == [{**step, "seed": seed} for step, seed in zip(
        STEPS, CHILD_SEEDS[root], strict=True)]
    expected = native.copy(deep=True)
    expected["BMI"] += 6
    pd.testing.assert_frame_equal(output, expected.rename(columns=ROLES))
    assert detail["recipe"]["seed"] == root
    assert detail["mechanism_audit"]["steps"] == [
        {"recording_stub_step": 1}, {"recording_stub_step": 2}, {"recording_stub_step": 3}
    ]
    assert parameters == before


@pytest.mark.parametrize("root", list(CHILD_SEEDS))
@pytest.mark.parametrize("kind", ["recalibrated_marginal", "recalibrated_covariance",
                                  "recalibrated_pipeline"])
def test_recalibration_records_literal_base_seed_before_child_body(monkeypatch, root, kind):
    context, native, reference = clinical_inputs(root)
    parameters = {"base": {"mechanism": "identity"}, "tail_quantile": None}
    if kind == "recalibrated_pipeline":
        parameters["steps"] = ["marginal"]
    before = copy.deepcopy(parameters)
    configured.validate_setting(request("clinical.generator." + kind, parameters),
                                SCHEMA, "generator")
    calls = []

    class ChildBoundaryObserved(Exception):
        pass

    def record_base(member, background, config, recipe):
        pd.testing.assert_frame_equal(member, native)
        pd.testing.assert_frame_equal(background, reference)
        assert config == context.config
        calls.append(copy.deepcopy(recipe))
        # Stop before the child body/calibration; this tests dispatch, not its output.
        raise ChildBoundaryObserved

    monkeypatch.setattr(recalibration.bank, "generate", record_base)
    with pytest.raises(ChildBoundaryObserved):
        configured_clinical.generate(context, ROLES, "clinical.generator." + kind, parameters)
    assert calls == [{"mechanism": "identity", "seed": CHILD_SEEDS[root][0]}]
    assert parameters == before


@pytest.mark.parametrize("native", ["composition", "recalibration"])
def test_native_validators_keep_explicit_child_seed_forbidden(native):
    if native == "composition":
        recipe = {"mechanism": "composition", "steps": copy.deepcopy(STEPS), "seed": 81}
        recipe["steps"][0]["seed"] = 99
        with pytest.raises(ValueError, match="explicit step seed"):
            composition.validate_recipe(recipe)
    else:
        recipe = {"mechanism": "recalibrated_marginal", "seed": 81,
                  "base": {"mechanism": "identity", "seed": 99}, "tail_quantile": None}
        with pytest.raises(ValueError, match="derived seed"):
            recalibration.validate_recipe(recipe)


def test_tuple_steps_remain_outside_the_json_recipe_contract():
    setting = request("clinical.generator.composition", {"steps": tuple(copy.deepcopy(STEPS))})
    with pytest.raises(ValueError, match="at least two steps"):
        configured.validate_setting(setting, SCHEMA, "generator")


@pytest.mark.parametrize("field", ["config", "owner_schema", "preprocessing"])
def test_profile_fields_are_outside_parameter_recursion_but_do_not_approve_a_run(
    monkeypatch, field
):
    marker = {"seed": 7, "seeds": [8], "random_state": 9}
    params = {"methods": [request("clinical.generator.identity", {})], "columns": ROLES,
              "config": {"schema": {"ranges": {}},
                         "population": {"age_range": [40, 74]}},
              "owner_schema": {}, "preprocessing": {},
              "static_audit": {"test_only": "required review boundary"}}
    if field == "preprocessing":
        params[field] = {"answer": marker}
    elif field == "config":
        params[field].update(marker)
    else:
        params[field] = marker
    captured = []

    class ReviewBoundaryObserved(Exception):
        pass

    class RequiredReview:
        def __init__(self, document, root):
            assert document == params["static_audit"]

        def require(self, contracts, *, required_schema):
            assert required_schema == "v2"
            captured.append(copy.deepcopy(contracts))
            raise ReviewBoundaryObserved

    monkeypatch.setattr(configured, "MethodAudits", RequiredReview)
    with pytest.raises(ReviewBoundaryObserved):
        configured.prepare_inputs({}, SCHEMA, params, track="generator")
    assert len(captured) == 1
    contract = next(iter(captured[0].values()))
    assert contract["parameters"] == {}
    assert contract["clinical_profile"]["config"] == params["config"]
    assert contract["clinical_profile"]["owner_schema"] == params["owner_schema"]
    # Reaching required review is not acceptance by audit, preprocessing or backend.


def test_existing_recipe_seed_defaults_and_method_seed_namespace_are_preserved():
    assert composition.recipes.__defaults__ == ((26100611, 26100612),)
    assert recalibration.recipes.__defaults__ == ((26100731, 26100732),)
    definitions = configured.definitions()
    for kind in ("composition", "recalibrated_marginal", "recalibrated_covariance",
                 "recalibrated_pipeline"):
        definition = definitions["clinical.generator." + kind]
        assert definition["seed_source"] == "runner_generation_seed"
