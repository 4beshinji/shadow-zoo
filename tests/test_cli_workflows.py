"""Read-only CLI contracts against native sources, literal grammar and import sentinels."""

import ast
import json
import os
import subprocess
import sys
import types
from pathlib import Path

import pytest

from shadow_zoo import __main__ as cli
from shadow_zoo.workflow_descriptions import describe_workflows, workflow_names

# Literal oracle from the reviewed native writers; no experiments execute here.
CONTRACTS = (
    (
        "run",
        "run",
        ("prepare", "generate", "predict", "calibrate", "score"),
        "score",
        "plan.lock.json",
    ),
    (
        "matrix",
        "matrix",
        ("prepare", "generate", "predict", "calibrate", "score"),
        "score",
        "matrix.lock.json",
    ),
    (
        "generalize",
        "generalize",
        (
            "prepare",
            "generator_fit",
            "sample",
            "features",
            "attack_fit",
            "predict",
            "calibrate",
            "score",
        ),
        "score",
        "plan.lock.json",
    ),
    ("study", "release-study", ("prepare", "predict", "score"), "score", "study.lock.json"),
    (
        "bayes",
        "bayes-search",
        ("prepare", "search", "selection", "confirm"),
        "confirm",
        "search.lock.json",
    ),
    (
        "cross",
        "cross-evaluate",
        ("prepare", "search", "predict", "score"),
        "score",
        "campaign.lock.json",
    ),
)


def _subparsers(parser):
    return next(
        a for a in parser._actions if hasattr(a, "choices") and isinstance(a.choices, dict)
    ).choices


@pytest.mark.parametrize("name,command,stages,default,anchor", CONTRACTS)
def test_literal_contract_and_native_parser(name, command, stages, default, anchor):
    row = describe_workflows(name)["workflows"][0]
    assert row["name"] == name and row["command"] == command
    assert tuple(row["stages"]) == stages
    assert row["default_until"] == default and row["anchor_artifact"] == anchor
    assert describe_workflows(command) == describe_workflows(name)
    parser = cli._parser()
    actions = {a.dest: a for a in _subparsers(parser)[command]._actions}
    assert tuple(actions["until"].choices) == stages
    assert actions["until"].default == default
    assert actions["config"].required and actions["output"].required
    assert actions["anchor"].default is None
    assert anchor in actions["anchor"].help and "complete" in actions["anchor"].help
    args = parser.parse_args([command, "--config", "c.json", "--output", "out"])
    assert args.until == default and args.anchor is None
    for stage in stages:
        args = parser.parse_args(
            [command, "--config", "c.json", "--output", "out", "--until", stage]
        )
        assert args.until == stage


def test_detached_schema_order_and_child_mappings():
    result = describe_workflows()
    assert result["schema_version"] == "shadow-zoo-workflows-v1"
    assert workflow_names() == ("run", "matrix", "generalize", "study", "bayes", "cross")
    assert [len(row["stages"]) for row in result["workflows"]] == [5, 5, 8, 3, 4, 4]
    cross = describe_workflows("cross")["workflows"][0]
    assert "bayes.selection" in cross["child_stage_mapping"]["search"]
    assert "selections.json" in cross["child_stage_mapping"]["search"]
    assert "confirmation-predictions.json" in cross["child_stage_mapping"]["predict"]
    assert (
        "publish predictions.json"
        in describe_workflows("matrix")["workflows"][0]["child_stage_mapping"]["score"]
    )
    assert "total observation count" in describe_workflows("bayes")["workflows"][0]["notes"][0]
    result["workflows"][0]["stages"].append("invented")
    result["workflows"][0]["anchor_payload"].clear()
    cross["child_stage_mapping"].clear()
    assert describe_workflows()["workflows"][0]["stages"][-1] == "score"
    assert describe_workflows()["workflows"][0]["anchor_payload"]
    assert describe_workflows("cross")["workflows"][0]["child_stage_mapping"]
    with pytest.raises(ValueError, match="Unknown workflow"):
        describe_workflows("unknown")


@pytest.mark.parametrize(
    "module,name",
    [("runner", "run"), ("generalization", "generalize"), ("cross_evaluation", "cross")],
)
def test_actual_stage_constants_without_importing_workflows(module, name):
    tree = ast.parse(Path(cli.__file__).with_name(module + ".py").read_text())
    stage_assignment = next(
        node
        for node in tree.body
        if isinstance(node, ast.Assign)
        and any(isinstance(t, ast.Name) and t.id == "STAGES" for t in node.targets)
    )
    assert ast.literal_eval(stage_assignment.value) == tuple(
        describe_workflows(name)["workflows"][0]["stages"]
    )


def test_workflow_coverage_and_legacy_nonworkflow_options():
    commands = _subparsers(cli._parser())
    assert set(commands) == {
        "catalog",
        "methods",
        "isolation-check",
        "release-audit",
        "workflows",
        "run",
        "matrix",
        "generalize",
        "release-study",
        "bayes-search",
        "cross-evaluate",
    }
    execution = {
        name for name, parser in commands.items() if any(a.dest == "until" for a in parser._actions)
    }
    assert execution == {row[1] for row in CONTRACTS}
    audit = {a.dest: a for a in commands["release-audit"]._actions}
    assert audit["project"].required and not audit["wheel"].required
    bayes = {a.dest: a for a in commands["bayes-search"]._actions}
    assert bayes["trial_limit"].type is int and bayes["trial_limit"].default is None
    assert "total observation count" in bayes["trial_limit"].help
    assert "only valid with --until search" in bayes["trial_limit"].help


# Isolated subprocess rejects method/scientific imports and run I/O before CLI entry.
PROBE = r"""
import importlib.abc, json, pathlib, sys
sys.path.insert(0, sys.argv.pop(1))
allowed = {"shadow_zoo", "shadow_zoo.__main__", "shadow_zoo.artifacts",
           "shadow_zoo.workflow_descriptions"}
class Guard(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, *args):
        if (fullname.split(".")[0] in {"pwscup", "numpy", "pandas", "scipy", "sklearn",
                                     "lifelines", "arfpy"}
                or fullname.startswith("shadow_zoo.") and fullname not in allowed):
            raise AssertionError("Forbidden import: " + fullname)
sys.meta_path.insert(0, Guard())
from shadow_zoo import __main__ as cli
def forbidden(*args, **kwargs):
    raise AssertionError("Run I/O or scientific function called")
cli.read_json = forbidden
pathlib.Path.mkdir = forbidden
sys.argv = ["shadow-zoo", *json.loads(sys.argv[1])]
cli.main()
"""


@pytest.mark.parametrize(
    "args,exit_code",
    [
        (["workflows"], 0),
        *[
            (["workflows", "--name", name], 0)
            for row in CONTRACTS
            for name in dict.fromkeys(row[:2])
        ],
        (["workflows", "--name", "unknown"], 2),
        (["--help"], 0),
        *[([prefix], 0) for prefix in ("--h", "--he", "--hel")],
        *[([row[1], prefix], 0) for row in CONTRACTS for prefix in ("--h", "--he", "--hel")],
        (["workflows", "--help"], 0),
        *[([row[1], "--help"], 0) for row in CONTRACTS],
        ([], 2),
    ],
)
def test_readonly_listing_and_help_with_import_and_io_guards(tmp_path, args, exit_code):
    source = str(Path(cli.__file__).resolve().parents[1])
    env = {
        key: value for key, value in os.environ.items() if key not in {"PYTHONPATH", "PYTHONHOME"}
    }
    result = subprocess.run(
        [sys.executable, "-I", "-S", "-B", "-c", PROBE, source, json.dumps(args)],
        cwd=tmp_path,
        env=env,
        text=True,
        capture_output=True,
        check=False,
    )
    assert result.returncode == exit_code, result.stderr
    assert not list(tmp_path.iterdir())
    assert "Forbidden import" not in result.stderr and "AssertionError" not in result.stderr
    if args[:1] == ["workflows"] and "--help" not in args and exit_code == 0:
        assert json.loads(result.stdout) == describe_workflows(args[2] if len(args) == 3 else None)
        assert not result.stderr
    elif any(arg in {"--help", "--h", "--he", "--hel"} for arg in args):
        assert "usage:" in result.stdout
    elif args:
        assert "invalid choice" in result.stderr


@pytest.mark.parametrize("command", [row[1] for row in CONTRACTS])
@pytest.mark.parametrize("provided", [[], ["--config", "c.json"], ["--output", "out"]])
def test_required_options_remain_parser_errors(command, provided):
    with pytest.raises(SystemExit) as error:
        cli._parser().parse_args([command, *provided])
    assert error.value.code == 2


@pytest.mark.parametrize("name,command,stages,default,anchor", CONTRACTS)
def test_legacy_success_lines_and_arguments_with_stub_handlers(
    monkeypatch, capsys, name, command, stages, default, anchor
):
    calls = []
    key = {
        "run": "plan",
        "matrix": "matrix",
        "generalize": "plan",
        "study": "study",
        "bayes": "search",
        "cross": "campaign",
    }[name] + "_sha256"

    def handler(config, output, **kwargs):
        calls.append((config, output, kwargs))
        return {"stage": kwargs["until"], key: "literal-sha"}

    module = {
        "run": "runner",
        "matrix": "experiment_matrix",
        "generalize": "generalization",
        "study": "release_study",
        "bayes": "bayesian_search",
        "cross": "cross_evaluation",
    }[name]
    fake = types.ModuleType("shadow_zoo." + module)
    fake.run = handler
    monkeypatch.setitem(sys.modules, fake.__name__, fake)
    monkeypatch.setattr(sys.modules["shadow_zoo"], module, fake, raising=False)
    monkeypatch.setattr(cli, "read_json", lambda path: {"literal": str(path)})
    monkeypatch.setattr(
        sys,
        "argv",
        ["shadow-zoo", command, "--config", "c.json", "--output", "out", "--anchor", "caller-sha"],
    )
    cli._main()
    assert calls == [
        (
            {"literal": "c.json"},
            Path("out"),
            {
                "until": default,
                "anchor": "caller-sha",
                **({"trial_limit": None} if name == "bayes" else {}),
            },
        )
    ]
    assert capsys.readouterr().out == f"Shadow Zoo: {default} complete; {key}=literal-sha\n"


def test_catalog_and_methods_payloads_unchanged_with_stubs(monkeypatch, capsys):
    registry = types.ModuleType("shadow_zoo.registry")
    registry.default_registry = lambda: types.SimpleNamespace(
        catalogs={"dataset": {"literal": types.SimpleNamespace(version="1")}}
    )
    monkeypatch.setitem(sys.modules, registry.__name__, registry)
    monkeypatch.setattr(sys, "argv", ["shadow-zoo", "catalog"])
    cli._main()
    assert json.loads(capsys.readouterr().out) == {"dataset": {"literal": "1"}}
    configured = types.ModuleType("shadow_zoo.methods.configured")
    configured.definitions = lambda: {"literal": [1, 2]}
    monkeypatch.setitem(sys.modules, configured.__name__, configured)
    monkeypatch.setattr(sys, "argv", ["shadow-zoo", "methods"])
    cli._main()
    assert json.loads(capsys.readouterr().out) == {"literal": [1, 2]}


# Y01-W02: literal stage artifacts, actual visible-input workflows and scoring reads.
# These fixtures inspect custody/order, never require a high or low score.
Y01_STAGE_FILES = {
    "run": ("plan.lock.json", "generate-seal.json", "predict-seal.json",
            "calibration-seal.json", "report.json"),
    "matrix": ("matrix.lock.json",),
    "generalize": ("plan.lock.json", "generator_fit-seal.json", "sample-seal.json",
                   "features-seal.json", "attack_fit-seal.json", "predict-seal.json",
                   "calibrate-seal.json", "report.json"),
    "study": ("study.lock.json", "study-predict-seal.json", "study-report.json"),
    "bayes": ("search.lock.json", "prepared.json", "search-0003.json", "selection.json",
              "report.json"),
    "cross": ("campaign.lock.json", "prepared.json", "selections.json",
              "confirmation-predictions.json", "report.json"),
}


def _y01_fixture(name):
    from shadow_zoo import artifacts as store

    from .test_bayesian_search import search_fixture
    from .test_configured_methods import matrix_fixture
    from .test_cross_evaluation import campaign_fixture

    examples = Path(__file__).parents[1] / "examples"
    if name == "matrix":
        return matrix_fixture()
    if name == "bayes":
        return search_fixture()
    if name == "cross":
        return campaign_fixture()
    if name == "generalize":
        return store.read_json(examples / "generalization_mia.json")
    if name == "study":
        value = store.read_json(examples / "release_study.json")
        value["base"]["worlds"] = [
            w for w in value["base"]["worlds"] if w["role"] != "confirmation"
        ] + [value["base"]["worlds"][-1]]
        return value
    value = store.read_json(examples / "synthetic_mia.json")
    value["fold_counts"] = {"fit": 1, "calibration": 1, "evaluation": 1}
    value["generator"]["outputs"] = ["identity", "background_null"]
    value["generator"]["params"]["families"] = ["identity", "background_null"]
    value["attack"]["outputs"] = ["full_distance", "numeric_distance"]
    value["attack"]["params"]["methods"] = ["full_distance", "numeric_distance"]
    return value


def _y01_run(name, config, output, **kwargs):
    from shadow_zoo import (
        bayesian_search,
        cross_evaluation,
        experiment_matrix,
        generalization,
        release_study,
        runner,
    )

    module = {"run": runner, "matrix": experiment_matrix, "generalize": generalization,
              "study": release_study, "bayes": bayesian_search, "cross": cross_evaluation}[name]
    return module.run(config, output, **kwargs)


def _y01_snapshot(root):
    return {
        str(p.relative_to(root)): p.read_bytes()
        for p in root.rglob("*") if p.is_file()
        and not {"invocations", "execution_status"} & set(p.relative_to(root).parts)
    }


def _y01_confirmation_truth(name, config, root, directory, record):
    path = (directory / record["path"]).relative_to(root).as_posix()
    if not path.endswith("/truth.json"):
        return False
    if name in {"run", "matrix"}:
        return "/evaluation-" in path
    if name in {"bayes", "cross"}:
        return "/confirmation/" in "/" + path and "/evaluation-" in path
    worlds = config["base"]["worlds"] if name == "study" else config["worlds"]
    return any(path == f"worlds/{index}/truth.json" and world["role"] == "confirmation"
               for index, world in enumerate(worlds))


@pytest.mark.parametrize("name,stage", [(row[0], stage) for row in CONTRACTS for stage in row[2]])
def test_y01_each_native_until_has_literal_seals_and_separate_truth_read_trace(
    name, stage, tmp_path, monkeypatch
):
    from shadow_zoo import artifacts as store

    config = _y01_fixture(name)
    root = tmp_path / name
    reads = []
    original = store.verified_json

    def trace(directory, record):
        if _y01_confirmation_truth(name, config, root, directory, record):
            reads.append({"path": str((directory / record["path"]).relative_to(root)),
                          "truth_existed": (directory / record["path"]).is_file()})
            if name in {"run", "matrix", "bayes", "cross"}:
                assert (directory / "predict-seal.json.anchor.json").is_file()
                assert (directory / "calibration-seal.json.anchor.json").is_file()
            if name == "generalize":
                assert (root / "predict-seal.json.anchor.json").is_file()
                assert (root / "calibrate-seal.json.anchor.json").is_file()
                assert (root / "confirmation-opening.json.anchor.json").is_file()
            if name == "study":
                assert (root / "study-predict-seal.json.anchor.json").is_file()
            if name == "bayes":
                assert (root / "selection.json.anchor.json").is_file()
            if name == "matrix":
                assert (root / "predictions.json").is_file()
                assert len(list(root.glob("cells/*/predict-seal.json.anchor.json"))) == 4
            if name == "cross":
                assert (root / "selections.json.anchor.json").is_file()
                assert (root / "confirmation-predictions.json.anchor.json").is_file()
        return original(directory, record)

    monkeypatch.setattr(store, "verified_json", trace)
    result = _y01_run(name, config, root, until=stage)
    assert result["stage"] == stage
    stages = next(row[2] for row in CONTRACTS if row[0] == name)
    position = stages.index(stage)
    truth_paths = [str(path.relative_to(root)) for path in root.rglob("truth.json")
                   if _y01_confirmation_truth(name, config, root, root,
                                              {"path": str(path.relative_to(root))})]
    assert truth_paths  # prepare stores confirmation truth without evaluation reading it.
    assert bool(reads) == (stage == stages[-1])
    assert all(row["truth_existed"] for row in reads)
    files = Y01_STAGE_FILES[name]
    if name == "matrix":
        assert (root / files[0]).is_file()
        assert (root / f"{stage}-receipt.json").is_file()
        assert (root / "predictions.json").is_file() == (position >= 3)
        for cell in (root / "cells").iterdir():
            for index, leaf in enumerate(Y01_STAGE_FILES["run"]):
                assert (cell / leaf).is_file() == (index <= position)
    else:
        count = position + 1 + (name in {"bayes", "cross"})
        for index, leaf in enumerate(files):
            assert (root / leaf).is_file() == (index < count), (name, stage, leaf)
    # Diagnostic fixture trace is separate from scientific run output/seals.
    (tmp_path / "truth-trace.json").write_text(json.dumps({
        "workflow": name, "until": stage, "confirmation_truth_files": truth_paths,
        "confirmation_json_reads": reads,
    }, sort_keys=True))


@pytest.mark.parametrize("name", [row[0] for row in CONTRACTS])
@pytest.mark.parametrize("violation", ["wrong_anchor", "other_workflow_anchor", "source", "leaf"])
def test_y01_resume_rejects_anchor_source_or_leaf_drift_without_new_scientific_artifacts(
    name, violation, tmp_path, monkeypatch
):
    from shadow_zoo import runner

    config = _y01_fixture(name)
    root = tmp_path / "existing"
    source = tmp_path / "declared-helper.py"
    source.write_text("# source fixture revision1\n")
    original_contract = runner.source_contract

    def declared(paths):
        return original_contract({**paths, "extensions/y01-declared-helper.py": source})

    monkeypatch.setattr(runner, "source_contract", declared)
    prepared = _y01_run(name, config, root, until="prepare")
    anchor = next(value for key, value in prepared.items() if key.endswith("_sha256"))
    if violation == "wrong_anchor":
        anchor = "0" * 64
    elif violation == "other_workflow_anchor":
        alternate = "run" if name != "run" else "study"
        other = _y01_run(alternate, _y01_fixture(alternate), tmp_path / "other", until="prepare")
        anchor = next(value for key, value in other.items() if key.endswith("_sha256"))
    elif violation == "source":
        source.write_text("# source fixture revision2\n")
    else:
        # A known source snapshot is an immutable leaf verified before any later stage.
        victim = next(root.rglob("source_snapshot/**/*.py"))
        victim.write_text("# corrupt fixture snapshot\n")
    before = _y01_snapshot(root)
    with pytest.raises(ValueError, match="anchor|changed|hash mismatch|differs"):
        _y01_run(name, config, root, anchor=anchor)
    assert _y01_snapshot(root) == before
    assert not list(root.rglob("report.json"))
    assert not list(root.rglob("study-report.json"))
    assert not list(root.rglob("evaluation-metrics.json"))
    assert not list(root.rglob("predict-seal.json"))
