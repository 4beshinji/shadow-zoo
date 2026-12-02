"""Command-line access to catalog inspection and staged experiments."""

import argparse
import json
import sys
from pathlib import Path

from .artifacts import read_json


def _main() -> None:
    if sys.argv[1:2] == ["verify-evidence"]:
        from .evidence_verification import main as verify_main

        verify_main(sys.argv[2:])
        return
    args = _parser().parse_args()
    _dispatch(args)


def _parser() -> argparse.ArgumentParser:
    from .workflow_descriptions import describe_workflows

    descriptions = describe_workflows()["workflows"]
    contracts = {row["name"]: row for row in descriptions}

    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("catalog")
    commands.add_parser("methods")
    commands.add_parser("isolation-check")
    workflows = commands.add_parser(
        "workflows", help="Describe native workflow contracts without running them"
    )
    workflows.add_argument(
        "--name", choices=tuple(dict.fromkeys(
            name for row in descriptions for name in (row["name"], row["command"])
        )), help="Logical workflow name or existing CLI command",
    )
    release = commands.add_parser("release-audit")
    release.add_argument("--project", type=Path, required=True)
    release.add_argument("--wheel", type=Path)
    experiment = commands.add_parser("run")
    experiment.add_argument("--config", type=Path, required=True)
    experiment.add_argument("--output", type=Path, required=True)
    experiment.add_argument("--until", choices=contracts["run"]["stages"], default="score")
    experiment.add_argument("--anchor", help="Previously retained plan SHA-256")
    transfer = commands.add_parser("generalize")
    transfer.add_argument("--config", type=Path, required=True)
    transfer.add_argument("--output", type=Path, required=True)
    transfer.add_argument("--until", choices=contracts["generalize"]["stages"], default="score")
    transfer.add_argument("--anchor")
    study = commands.add_parser("release-study")
    study.add_argument("--config", type=Path, required=True)
    study.add_argument("--output", type=Path, required=True)
    study.add_argument("--until", choices=("prepare", "predict", "score"), default="score")
    study.add_argument("--anchor")
    matrix = commands.add_parser("matrix")
    matrix.add_argument("--config", type=Path, required=True)
    matrix.add_argument("--output", type=Path, required=True)
    matrix.add_argument("--until", choices=contracts["matrix"]["stages"], default="score")
    matrix.add_argument("--anchor")
    search = commands.add_parser("bayes-search")
    search.add_argument("--config", type=Path, required=True)
    search.add_argument("--output", type=Path, required=True)
    search.add_argument("--until", choices=("prepare", "search", "selection", "confirm"),
                        default="confirm")
    search.add_argument("--trial-limit", type=int)
    search.add_argument("--anchor")
    cross = commands.add_parser("cross-evaluate")
    cross.add_argument("--config", type=Path, required=True)
    cross.add_argument("--output", type=Path, required=True)
    cross.add_argument("--until", choices=("prepare", "search", "predict", "score"),
                       default="score")
    cross.add_argument("--anchor")
    for command, name in ((experiment, "run"), (transfer, "generalize"), (study, "study"),
                          (matrix, "matrix"), (search, "bayes"), (cross, "cross")):
        contract = contracts[name]
        for action in command._actions:
            if action.dest == "anchor":
                action.help = contract["hash_target"] + ". " + contract["resume"]
            elif action.dest == "until":
                action.help = ("Run through this native stage (inclusive); default: "
                               + contract["default_until"] + ".")
                if name == "cross":
                    action.help += (" search seals all child selections "
                                    "(Bayesian children reach selection).")
        if name == "bayes":
            for action in command._actions:
                if action.dest == "trial_limit":
                    action.help = contract["notes"][0]
    return parser


def _dispatch(args: argparse.Namespace) -> None:
    if args.command == "workflows":
        from .workflow_descriptions import describe_workflows

        print(json.dumps(describe_workflows(args.name), indent=2))
    elif args.command == "catalog":
        from .registry import default_registry

        print(
            json.dumps(
                {
                    kind: {name: adapter.version for name, adapter in catalog.items()}
                    for kind, catalog in default_registry().catalogs.items()
                },
                indent=2,
            )
        )
    elif args.command == "methods":
        from .methods.configured import definitions

        print(json.dumps(definitions(), indent=2))
    elif args.command == "cross-evaluate":
        from .cross_evaluation import run as run_cross

        result = run_cross(read_json(args.config), args.output,
                           until=args.until, anchor=args.anchor)
        print(f"Shadow Zoo: {result['stage']} complete; "
              f"campaign_sha256={result['campaign_sha256']}")
    elif args.command == "bayes-search":
        from .bayesian_search import run as run_search

        result = run_search(read_json(args.config), args.output, until=args.until,
                            trial_limit=args.trial_limit, anchor=args.anchor)
        print(f"Shadow Zoo: {result['stage']} complete; search_sha256={result['search_sha256']}")
    elif args.command == "matrix":
        from .experiment_matrix import run as run_matrix

        result = run_matrix(read_json(args.config), args.output,
                            until=args.until, anchor=args.anchor)
        print(f"Shadow Zoo: {result['stage']} complete; matrix_sha256={result['matrix_sha256']}")
    elif args.command == "isolation-check":
        from .isolation import probe

        result = probe()
        print(json.dumps(result, indent=2))
        if not result["available"]:
            raise SystemExit(2)
    elif args.command == "release-audit":
        from .release_audit import audit

        result = audit(args.project, args.wheel)
        print(json.dumps(result, indent=2))
        if not result["technical_tree_check_passed"]:
            raise SystemExit(2)
    elif args.command == "release-study":
        from .release_study import run as run_study

        result = run_study(
            read_json(args.config), args.output, until=args.until, anchor=args.anchor
        )
        print(f"Shadow Zoo: {result['stage']} complete; study_sha256={result['study_sha256']}")
    elif args.command == "generalize":
        from . import generalization

        result = generalization.run(
            read_json(args.config), args.output, until=args.until, anchor=args.anchor
        )
        print(f"Shadow Zoo: {result['stage']} complete; plan_sha256={result['plan_sha256']}")
    else:
        from .runner import run

        result = run(read_json(args.config), args.output, until=args.until, anchor=args.anchor)
        print(f"Shadow Zoo: {result['stage']} complete; plan_sha256={result['plan_sha256']}")


def main() -> None:
    if sys.argv[1:2] == ["verify-evidence"]:
        _main()
        return
    try:
        _main()
    except Exception as error:
        # Parser help exits before exception types or scientific handlers are imported.
        from .input_contracts import InputContractError, MethodDependencyError

        if isinstance(error, InputContractError):
            print(json.dumps(error.details), file=sys.stderr)
            raise SystemExit(2) from error
        if isinstance(error, (ImportError, MethodDependencyError)):
            details = getattr(
                error, "details", {"status": "dependency_unavailable", "error": str(error)}
            )
            print(json.dumps(details), file=sys.stderr)
            raise SystemExit(3) from error
        # Unexpected failures keep their traceback and nonzero exit status.
        print(json.dumps({"status": "implementation_error", "error_type": type(error).__name__,
                          "error": str(error)}), file=sys.stderr)
        raise


if __name__ == "__main__":
    main()
