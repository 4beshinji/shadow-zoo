"""Adaptive feedback, confirmation custody, and interrupted-run recovery."""

import copy

import numpy as np
import pytest

from shadow_zoo import artifacts as store
from shadow_zoo import bayesian_search as search
from shadow_zoo import runner
from shadow_zoo.contracts import TableSchema

from .test_configured_methods import fixture_audit, matrix_fixture, request


def search_fixture():
    matrix = matrix_fixture()
    matrix["parameters"][0]["values"] = [1, 2, 3, 4, 5]
    matrix["processing_seeds"] = [81]
    base = matrix["base"]
    schema = TableSchema.from_dict(base["dataset"]["params"]["schema"])
    settings = [request("tabular.generator.numeric_rounding",
                        {"rounding": {"age": v}, "multipliers": {}}, "release")
                for v in matrix["parameters"][0]["values"]]
    base["generator"]["params"]["static_audit"] = fixture_audit(settings, schema, "generator")
    heldout = copy.deepcopy(matrix)
    heldout["base"]["dataset"]["params"]["seed"] += 100
    return {
        "schema_version": "shadow-zoo-bayesian-search-v1",
        "development": matrix,
        "confirmation": heldout,
        "optimizer": {
            "initial_indices": [0, 4], "trial_count": 3, "transforms": ["linear"],
            "length_scale": [0.3], "signal_variance": 0.04,
            "noise_floor": 0.0001, "improvement_margin": 0.001,
        },
        "objective": {"family": "release", "method": "lra", "metric": "mean_auc",
                      "direction": "maximize"},
    }


def test_gp_proposals_change_with_feedback_and_do_not_repeat():
    opt = search_fixture()["optimizer"]
    coords = np.linspace(0, 1, 9)[:, None]
    low = [{"candidate": 0, "mean": 0.9}, {"candidate": 8, "mean": 0.3}]
    high = [{"candidate": 0, "mean": 0.3}, {"candidate": 8, "mean": 0.9}]
    a = search.propose(coords, low, opt, "maximize")
    b = search.propose(coords, high, opt, "maximize")
    assert a["strategy"] == "gp_expected_improvement"
    assert a["candidate"] not in {0, 8} and b["candidate"] not in {0, 8}
    assert a["candidate"] != b["candidate"]
    assert search.propose(coords, low, opt, "minimize")["candidate"] == b["candidate"]


def test_resume_matches_uninterrupted_and_confirmation_follows_selection(tmp_path, monkeypatch):
    config = search_fixture()
    root = tmp_path / "resumed"
    original = runner.run
    calls = []

    def guarded(config, directory, **kwargs):
        role = directory.parent.name
        stage = kwargs.get("until", "score")
        if role == "confirmation" and stage != "prepare":
            assert (root / "selection.json.anchor.json").is_file()
            assert len(list((root / "trials").glob("*-observation.json"))) == 3
        calls.append((role, stage))
        return original(config, directory, **kwargs)

    monkeypatch.setattr(runner, "run", guarded)
    partial = search.run(config, root, until="search", trial_limit=2)
    assert len(partial["trials"]) == 2
    assert not any(role == "confirmation" and stage != "prepare" for role, stage in calls)
    old = {p: p.read_bytes() for p in root.glob("development/*/tasks/*/receipt.json")}
    result = search.run(config, root, anchor=partial["search_sha256"])
    assert len({t["candidate"] for t in result["trials"]}) == 3
    assert result["declared_settings"] == 5 and result["evaluated_settings"] == 3
    assert all(p.read_bytes() == value for p, value in old.items())
    assert search.run(config, root) == result
    monkeypatch.setattr(runner, "run", original)
    fresh = search.run(config, tmp_path / "fresh")
    assert [t["candidate"] for t in fresh["trials"]] == [t["candidate"] for t in result["trials"]]
    assert [t["mean"] for t in fresh["trials"]] == [t["mean"] for t in result["trials"]]
    assert fresh["confirmation_selected_minus_baseline"] == result[
        "confirmation_selected_minus_baseline"]


def test_unreviewed_candidate_is_rejected_before_execution(tmp_path, monkeypatch):
    config = search_fixture()
    for role in ("development", "confirmation"):
        config[role]["parameters"][0]["values"][-1] = 9
    def no_compute(*args, **kwargs):
        raise AssertionError("An unreviewed pool must not execute")
    monkeypatch.setattr(search, "_evaluate", no_compute)
    with pytest.raises(ValueError, match="no static audit"):
        search.run(config, tmp_path)


def test_source_overlap_is_rejected_before_feedback(tmp_path, monkeypatch):
    config = search_fixture()
    config["confirmation"] = copy.deepcopy(config["development"])
    monkeypatch.setattr(search, "_evaluate", lambda *a: pytest.fail("overlapping roles executed"))
    with pytest.raises(ValueError, match="source records overlap"):
        search.run(config, tmp_path)


@pytest.mark.parametrize("leaf", ["search.lock.json", "trials/0000-proposal.json",
                                  "trials/0000-observation.json", "selection.json", "report.json"])
def test_changed_search_artifact_fails_closed(tmp_path, leaf):
    config = search_fixture()
    search.run(config, tmp_path)
    (tmp_path / leaf).write_text("{}")
    with pytest.raises(ValueError, match="differs|hash mismatch"):
        search.run(config, tmp_path)


def test_configuration_changes_and_bad_anchor_are_rejected(tmp_path):
    config = search_fixture()
    search.run(config, tmp_path, until="prepare")
    with pytest.raises(ValueError, match="anchor differs"):
        search.run(config, tmp_path, anchor="0" * 64)
    config["optimizer"]["noise_floor"] *= 2
    with pytest.raises(ValueError, match="Immutable artifact differs"):
        search.run(config, tmp_path)


def test_bad_coordinates_and_nonadaptive_budget_are_rejected():
    config = search_fixture()
    config["optimizer"]["trial_count"] = 2
    with pytest.raises(ValueError, match="GP proposals"):
        search.validate_config(config)
    config = search_fixture()
    config["optimizer"]["transforms"] = ["log"]
    for role in ("development", "confirmation"):
        config[role]["parameters"][0]["values"][0] = 0
    with pytest.raises(ValueError, match="must be positive"):
        search.validate_config(config)


def test_objective_and_confirmation_configuration_cannot_drift():
    config = search_fixture()
    config["confirmation"]["base"]["member_count"] += 1
    with pytest.raises(ValueError, match="Only datasets"):
        search.validate_config(config)
    config = search_fixture()
    config["objective"]["metric"] = "undocumented_score"
    with pytest.raises(ValueError, match="supported family"):
        search.validate_config(config)


def test_selection_ignores_confirmation_scores(tmp_path, monkeypatch):
    config = search_fixture()
    original = search._evaluate
    selected = []

    def replaced(root, role, settings, objective):
        if role == "confirmation":
            selection = store.read_json(root / "selection.json")
            selected.append(selection["selected_candidate"])
        return original(root, role, settings, objective)

    monkeypatch.setattr(search, "_evaluate", replaced)
    result = search.run(config, tmp_path)
    best = max(result["trials"], key=lambda t: t["mean"])
    assert selected == [best["candidate"]] == [result["selected_candidate"]]


def test_pilot_bandwidths_match_independent_gaussian_mixture_formula():
    from scipy.special import logsumexp
    from scipy.stats import norm

    from shadow_zoo.methods import configured
    from shadow_zoo.tabular import encode

    from .test_configured_methods import SCHEMA, frame, params

    release, background, query = frame(16, 11), frame(24, 12), frame(8, 13)
    c, b, q = encode(background, [release, background, query], SCHEMA, SCHEMA.numeric)
    bandwidths = [0.05, 0.075, 0.11, 0.16, 0.23, 0.33, 0.47, 0.67, 0.95, 1.35, 1.9, 2.7, 3.8]
    settings = [request("tabular.mia.gaussian_logratio",
                        {"columns": list(SCHEMA.numeric), "bandwidth": h}, str(h))
                for h in bandwidths]
    actual, _ = configured.predict_mia_bank(release, background, query, SCHEMA,
                                           params(settings, "mia"))
    for h in bandwidths:
        def density(reference):
            components = norm.logpdf(q[:, None, :], loc=reference[None, :, :], scale=h).sum(2)
            return logsumexp(components, axis=1) - np.log(len(reference))
        np.testing.assert_allclose(actual[str(h)], density(c) - density(b), rtol=1e-12, atol=1e-10)


def test_y01_total_trial_limit_three_to_five_preserves_first_three_observation_bytes(tmp_path):
    config = search_fixture()
    config["optimizer"]["trial_count"] = 5
    partial = search.run(config, tmp_path, until="search", trial_limit=3)
    assert len(partial["trials"]) == 3
    original = {
        path: path.read_bytes()
        for path in (tmp_path / "trials").glob("*.json")
    }
    original[tmp_path / "search-0003.json"] = (tmp_path / "search-0003.json").read_bytes()
    final = search.run(config, tmp_path, until="search", trial_limit=5,
                       anchor=partial["search_sha256"])
    assert final["stage"] == "search" and len(final["trials"]) == 5
    assert len({row["candidate"] for row in final["trials"]}) == 5
    observations = sorted((tmp_path / "trials").glob("*-observation.json"))
    assert [path.name for path in observations] == [
        f"{index:04d}-observation.json" for index in range(5)
    ]
    assert all(path.read_bytes() == content for path, content in original.items())
    assert not (tmp_path / "selection.json").exists()
    assert not list(tmp_path.glob("confirmation/**/evaluation-metrics.json"))


@pytest.mark.parametrize("stage,limit", [
    ("search", 0), ("search", 6), ("search", -1), ("search", True), ("search", 3.0),
    ("prepare", 3), ("selection", 3), ("confirm", 3),
])
def test_y01_invalid_trial_limits_stop_before_output_or_execution(
    tmp_path, monkeypatch, stage, limit
):
    config = search_fixture()
    config["optimizer"]["trial_count"] = 5
    monkeypatch.setattr(search, "_evaluate", lambda *a: pytest.fail("invalid trial limit executed"))
    root = tmp_path / "must-not-exist"
    with pytest.raises(ValueError, match="Partial trial limits"):
        search.run(config, root, until=stage, trial_limit=limit)
    assert not root.exists()


def test_y01_corrupt_observation_resume_keeps_bad_leaf_and_creates_no_later_seals(tmp_path):
    from .test_cli_workflows import _y01_snapshot

    config = search_fixture()
    config["optimizer"]["trial_count"] = 5
    partial = search.run(config, tmp_path, until="search", trial_limit=3)
    victim = tmp_path / "trials/0001-observation.json"
    victim.write_text("{}\n")
    before = _y01_snapshot(tmp_path)
    with pytest.raises(ValueError, match="differs|hash mismatch"):
        search.run(config, tmp_path, until="search", trial_limit=5,
                   anchor=partial["search_sha256"])
    assert _y01_snapshot(tmp_path) == before
    assert victim.read_bytes() == b"{}\n"
    assert not (tmp_path / "search-0005.json").exists()
    assert not (tmp_path / "selection.json").exists()
    assert not (tmp_path / "report.json").exists()


# D03-W01: coordinate characterization; existing runtime and test prefix are retained.
D03_COORDINATE_REJECTIONS = [
    ("single_value", [2], "linear", [3, 5, 7], ValueError, "at least two", "axis_domain"),
    ("equal_int_float", [1, 1.0, 2], "linear", None, ValueError,
     "finite and distinct", "transformed_coordinates"),
    ("false_bool", [False, 1, 2], "linear", None, ValueError,
     "at least two", "axis_domain"),
    ("true_bool", [True, 2, 3], "linear", None, ValueError,
     "at least two", "axis_domain"),
    ("nan", [1, float("nan"), 3], "linear", None, ValueError,
     "Out of range float values", "strict_json_fingerprint"),
    ("positive_inf", [1, float("inf"), 3], "linear", None, ValueError,
     "Out of range float values", "strict_json_fingerprint"),
    ("negative_inf", [1, -float("inf"), 3], "linear", None, ValueError,
     "Out of range float values", "strict_json_fingerprint"),
    ("log_zero", [0, 1, 10], "log", None, ValueError,
     "must be positive", "log_domain"),
    ("log_negative", [-1, 1, 10], "log", None, ValueError,
     "must be positive", "log_domain"),
    ("integer_float_collision", [2**53, 2**53 + 1, 2**53 + 2], "linear", None,
     ValueError, "finite and distinct", "transformed_coordinates"),
    ("log_float_collision", [1e100, 1.0000000000000002e100, 1e101], "log", None,
     ValueError, "finite and distinct", "transformed_coordinates"),
    ("endpoint_difference_overflow", [-1e308, 0, 1e308], "linear", None,
     ValueError, "finite and distinct", "transformed_coordinates"),
]


def d03_coordinate_config(values, transform="linear", companion_values=None):
    """Replace both role axes identically; no processing/attack method is executed."""
    config = search_fixture()
    for role in ("development", "confirmation"):
        config[role]["parameters"][0]["values"] = copy.deepcopy(values)
        if companion_values is not None:
            config[role]["parameters"].append({
                "path": ["attack", "params", "methods", 0, "parameters", "neighbors"],
                "values": copy.deepcopy(companion_values),
            })
    dimensions = 1 if companion_values is None else 2
    config["optimizer"].update(
        initial_indices=[0, 2], trial_count=3,
        transforms=[transform] + ["linear"] * (dimensions - 1),
        length_scale=[0.3] * dimensions,
    )
    return config


def d03_assert_coordinate_rejection(
    tmp_path, monkeypatch, record_property, config, error, message, stage
):
    """Observe the actual guard and fail if proposal, GP, or evaluation is reached."""
    import json
    import warnings

    calls = {"evaluate": 0, "propose": 0, "gp": 0}
    expanded_counts = []
    original_candidates = search.candidates

    def captured_candidates(matrix):
        result = original_candidates(matrix)
        expanded_counts.append(len(result))
        return result

    def denied(name):
        def fail(*args, **kwargs):
            calls[name] += 1
            pytest.fail(f"invalid coordinates reached {name}")
        return fail

    monkeypatch.setattr(search, "candidates", captured_candidates)
    monkeypatch.setattr(search, "_evaluate", denied("evaluate"))
    monkeypatch.setattr(search, "propose", denied("propose"))
    monkeypatch.setattr(search, "GaussianProcessRegressor", denied("gp"))
    output = tmp_path / "invalid-coordinate-output"
    with warnings.catch_warnings(record=True) as observed:
        warnings.simplefilter("always")
        with pytest.raises(error, match=message) as caught:
            search.run(config, output)
    assert calls == {"evaluate": 0, "propose": 0, "gp": 0}
    assert not output.exists()
    if stage == "strict_json_fingerprint":
        assert expanded_counts == []
    else:
        assert len(expanded_counts) == 2
        assert expanded_counts[0] == expanded_counts[1] >= 3
        initial = config["optimizer"]["initial_indices"]
        assert len(initial) == len(set(initial)) == 2
        assert all(0 <= i < expanded_counts[0] for i in initial)
        assert len(initial) < config["optimizer"]["trial_count"] <= expanded_counts[0]
    record_property("exception_class", type(caught.value).__name__)
    record_property("exception_message", str(caught.value))
    record_property("guard_stage", stage)
    record_property("expanded_candidate_counts", json.dumps(expanded_counts))
    record_property("downstream_calls", json.dumps(calls, sort_keys=True))
    record_property("warnings", json.dumps([
        {"category": w.category.__name__, "message": str(w.message)} for w in observed
    ]))


@pytest.mark.parametrize(
    "case,values,transform,companion,error,message,stage",
    D03_COORDINATE_REJECTIONS,
    ids=[case[0] for case in D03_COORDINATE_REJECTIONS],
)
def test_d03_coordinates_rejected_before_gp_or_evaluate(
    tmp_path, monkeypatch, record_property, case, values, transform, companion,
    error, message, stage
):
    config = d03_coordinate_config(values, transform, companion)
    d03_assert_coordinate_rejection(
        tmp_path, monkeypatch, record_property, config, error, message, stage
    )


def test_d03_coordinates_huge_integer_exception_is_separate_diagnostic(
    tmp_path, monkeypatch, record_property
):
    # A dependency-specific diagnostic, not a claim that the mathematical value is invalid.
    config = d03_coordinate_config([1, 2, 10**100])
    d03_assert_coordinate_rejection(
        tmp_path, monkeypatch, record_property, config, TypeError, "isfinite", "axis_domain"
    )
