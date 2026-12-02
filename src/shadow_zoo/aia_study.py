"""Explicit audited v2 row-paired AIA study controller (Zoo original).

Pair semantics are owned by aia_pairing, signed outcomes by aia_evaluation, and
reusable generation/prediction calculations by methods. This trusted CPU runner
passes permitted tables through Python arguments; it claims no OS isolation.
"""

from __future__ import annotations

import copy
import os
import time
from pathlib import Path

import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

from . import aia_evaluation as evaluation
from . import aia_pairing as pairing
from . import artifacts as store
from . import execution, runner
from . import generalization as tasks
from .contracts import AttributeTask, DatasetBundle, Registry, TableSchema
from .learning import LearningRegistry, default_learning_registry
from .method_audit import MethodAudits, contract_hash
from .registry import default_registry
from .study_contract import GameSignature, _identity, _text
from .tabular import validate

VERSION = "shadow-zoo-release-study-v2"
_FIELDS = {
    "schema_version",
    "worlds",
    "generators",
    "attack",
    "attribute",
    "game_signature",
    "sampling",
    "member_count",
    "background_count",
    "release_count",
    "pair_targets",
    "statistics",
    "audit",
}
_WORLD = {
    "id",
    "population",
    "dataset",
    "partition",
    "generator",
    "partition_seed",
    "fit_seed",
    "sample_seed",
}
_MARKER = "aia-study-v2.json"


def validate_config(
    config: dict,
    registry: Registry | None = None,
    learning: LearningRegistry | None = None,
) -> None:
    registry = registry or default_registry()
    learning = learning or default_learning_registry()
    if (
        not isinstance(config, dict)
        or set(config) != _FIELDS
        or config["schema_version"] != VERSION
    ):
        raise ValueError("AIA study requires explicit shadow-zoo-release-study-v2 fields/version")
    AttributeTask.from_dict(config["attribute"])
    GameSignature.from_dict(config["game_signature"])
    if config["game_signature"]["metric"] not in {"MAE", "error"}:
        raise ValueError("AIA v2 requires a declared MAE/error point loss")
    pairing.validate_sampling(config["sampling"])
    evaluation.validate_statistics(config["statistics"])
    if not isinstance(config["audit"], dict):
        raise ValueError("Explicit setting-specific method audit required")
    for key in ("member_count", "background_count", "release_count", "pair_targets"):
        if type(config[key]) is not int or config[key] < 1:
            raise ValueError("AIA counts must be positive integers")
    if config["pair_targets"] > config["member_count"]:
        raise ValueError("Pair target budget exceeds the registered member records")
    if not isinstance(config["generators"], dict) or not config["generators"]:
        raise ValueError("Explicit generator catalog required")
    for name, spec in config["generators"].items():
        _identity(name, "aia_study", "generator")
        if (
            not isinstance(spec, dict)
            or set(spec) != {"adapter", "params"}
            or not isinstance(spec["params"], dict)
            or spec["adapter"] not in learning.generators
        ):
            raise ValueError("Unregistered or invalid generator lifecycle")
    attack = config["attack"]
    if (
        not isinstance(attack, dict)
        or set(attack) != {"adapter", "params", "outputs"}
        or not isinstance(attack["params"], dict)
        or not isinstance(attack["outputs"], list)
        or not attack["outputs"]
    ):
        raise ValueError("Explicit attribute attack bank/outputs required")
    registry.get("attack", attack["adapter"])
    for name in attack["outputs"]:
        _text(name, "aia_study", "attack.outputs")
    if len(set(attack["outputs"])) != len(attack["outputs"]):
        raise ValueError("Duplicate attack output identity")
    worlds = config["worlds"]
    if not isinstance(worlds, list) or not worlds:
        raise ValueError("Registered evaluation worlds required")
    ids, populations, draws = set(), {}, {}
    for world in worlds:
        if not isinstance(world, dict) or set(world) != _WORLD:
            raise ValueError("AIA world fields differ")
        _identity(world["id"], "aia_study", "world.id")
        _text(world["population"], "aia_study", "world.population")
        if world["id"] in ids or world["generator"] not in config["generators"]:
            raise ValueError("Duplicate world or unknown generator identity")
        ids.add(world["id"])
        for key in ("partition_seed", "fit_seed", "sample_seed"):
            if type(world[key]) is not int or world[key] < 0:
                raise ValueError("AIA world seeds must be nonnegative integers")
        dataset = world["dataset"]
        if (
            not isinstance(dataset, dict)
            or set(dataset) != {"adapter", "params"}
            or not isinstance(dataset["params"], dict)
            or world["partition"] not in {"train", "test"}
        ):
            raise ValueError("Explicit row dataset partition required")
        registry.get("dataset", dataset["adapter"])
        draw = store.fingerprint({"dataset": dataset, "partition": world["partition"]})
        pop = world["population"]
        if pop in populations and populations[pop] != draw or draw in draws and draws[draw] != pop:
            raise ValueError("Population ID and dataset draw mapping is inconsistent")
        populations[pop], draws[draw] = draw, pop


def _adapters(config: dict, registry: Registry, learning: LearningRegistry) -> dict:
    selected = {"attack": registry.get("attack", config["attack"]["adapter"])}
    for world in config["worlds"]:
        selected["dataset/" + world["dataset"]["adapter"]] = registry.get(
            "dataset", world["dataset"]["adapter"]
        )
    for name, spec in config["generators"].items():
        selected["generator/" + name] = learning.generators[spec["adapter"]]
    return selected


def _functions(adapter) -> list:
    if hasattr(adapter, "function"):
        return [adapter.function, *([adapter.prepare_inputs] if adapter.prepare_inputs else [])]
    return [adapter.fit, adapter.sample]


def _source_files(adapters: dict) -> dict[str, Path]:
    package = Path(__file__).parent
    files = {
        "shadow_zoo/" + p.relative_to(package).as_posix(): p for p in sorted(package.rglob("*.py"))
    }
    for _, adapter in sorted(adapters.items()):
        for function in _functions(adapter):
            if not hasattr(function, "__code__"):
                raise ValueError("A source-bound Python lifecycle wrapper is required")
        paths = [Path(fn.__code__.co_filename) for fn in _functions(adapter)]
        for path in [*paths, *adapter.source_files]:
            path = Path(path)
            if path.resolve() not in {p.resolve() for p in files.values()}:
                files[f"extensions/{len(files):04d}-{path.name}"] = path
    return files


def _adapter_ids(adapters: dict) -> dict:
    return {
        key: {
            "name": a.name,
            "version": a.version,
            "functions": [fn.__module__ + "." + fn.__qualname__ for fn in _functions(a)],
        }
        for key, a in sorted(adapters.items())
    }


def _collect(config: dict, registry: Registry, learning: LearningRegistry) -> tuple:
    """Owner-side input capture only; no generator or predictor executes here."""
    adapters = _adapters(config, registry, learning)
    paths = _source_files(adapters)
    sources, env = runner.source_contract(paths), runner.environment()
    worlds, schema, population_data = [], None, {}
    for world in config["worlds"]:
        if execution.available_memory_mib() < 8 * 1024 + 512:
            raise RuntimeError("Insufficient memory headroom for AIA owner input preparation")
        spec = world["dataset"]
        bundle = registry.get("dataset", spec["adapter"]).function(copy.deepcopy(spec["params"]))
        if (
            not isinstance(bundle, DatasetBundle)
            or bundle.group_ids is not None
            or bundle.group_unit is not None
            or world["partition"] not in bundle.partitions
            or set(bundle.partitions) != set(bundle.source_ids)
        ):
            raise ValueError("This AIA profile requires an explicit row DatasetBundle")
        if schema is not None and bundle.schema.as_dict() != schema.as_dict():
            raise ValueError("AIA worlds must share the declared visible schema")
        schema = bundle.schema
        task = AttributeTask.from_dict(config["attribute"])
        pairing.validate_profile(schema, task, GameSignature.from_dict(config["game_signature"]))
        frame, ids = bundle.partitions[world["partition"]], bundle.source_ids[world["partition"]]
        validate(frame, schema)
        if (
            not isinstance(ids, list)
            or len(ids) != len(frame)
            or any(not isinstance(s, str) or not s.strip() for s in ids)
            or len(set(ids)) != len(ids)
        ):
            raise ValueError("Dataset source record identity/alignment differs")
        source_hash = store.fingerprint(
            {
                "schema": schema.as_dict(),
                "rows": frame.to_dict("records"),
                "source_ids": ids,
                "custody": bundle.custody,
            }
        )
        pop = world["population"]
        if pop in population_data and population_data[pop] != source_hash:
            raise ValueError("Same declared population returned different source bytes/identities")
        population_data[pop] = source_hash
        external = []
        for path in bundle.source_files:
            path = Path(path)
            ref = store.reference(path, path.parent)
            if (
                bundle.custody.get("loaded_source_hashes", {}).get(str(path.resolve()))
                != ref["sha256"]
            ):
                raise ValueError("Dataset did not bind the external source bytes it loaded")
            external.append({"path": str(path.resolve()), "reference": ref})
        n, b = config["member_count"], config["background_count"]
        if len(frame) < 2 * n + b:
            raise ValueError("Insufficient disjoint member/control/background source records")
        order = np.random.default_rng(world["partition_seed"]).permutation(len(frame))[: 2 * n + b]
        records = frame.iloc[order].reset_index(drop=True).to_dict("records")
        selected_ids = [ids[i] for i in order]
        worlds.append(
            {
                "definition": copy.deepcopy(world),
                "source_sha256": source_hash,
                "schema": schema.as_dict(),
                "custody": copy.deepcopy(bundle.custody),
                "member": records[:n],
                "control": records[n : 2 * n],
                "background": records[2 * n :],
                "member_ids": selected_ids[:n],
                "control_ids": selected_ids[n : 2 * n],
                "background_ids": selected_ids[2 * n :],
                "external_sources": external,
            }
        )
    if runner.source_contract(paths) != sources:
        raise ValueError("Source code changed during AIA input preparation")
    contract = {
        "schema_version": "aia-study-connection-v2",
        "schema": schema.as_dict(),
        "settings": {k: copy.deepcopy(v) for k, v in config.items() if k != "audit"},
        "source_contract": sources,
        "environment": env,
        "adapters": _adapter_ids(adapters),
        "world_inputs": [
            {
                "world": w["definition"]["id"],
                "source_sha256": w["source_sha256"],
                "selected_sha256": store.fingerprint(
                    {
                        k: w[k]
                        for k in (
                            "member",
                            "control",
                            "background",
                            "member_ids",
                            "control_ids",
                            "background_ids",
                        )
                    }
                ),
            }
            for w in worlds
        ],
    }
    return worlds, contract, paths


def describe_connection(
    config: dict,
    *,
    registry: Registry | None = None,
    learning: LearningRegistry | None = None,
) -> dict:
    """Describe exact owner inputs/settings for a reviewer; this grants no audit approval."""
    registry, learning = registry or default_registry(), learning or default_learning_registry()
    validate_config(config, registry, learning)
    return _collect(config, registry, learning)[1]


def _root_profile(root: Path, *, locked: bool = False) -> None:
    if not root.exists():
        return
    marker = root / _MARKER
    if (root / "plan.lock.json").exists():
        if store.read_json(root / "plan.lock.json").get("schema_version") != VERSION:
            raise ValueError("AIA v2 requires a new output root; existing v1 run is preserved")
    if not marker.exists():
        names = {p.name for p in root.iterdir()}
        if locked:
            names.discard(".execution.lock")
        if names:
            raise ValueError("AIA v2 requires a new or already-owned v2 output root")
    elif store.read_json(marker).get("schema_version") != VERSION:
        raise ValueError("Output root belongs to another workflow")


def _pair_from_world(plan: dict, plan_ref: dict, world: dict, index: int) -> dict:
    config, definition = plan["config"], world["definition"]
    target, donor = world["member_ids"][index], world["control_ids"][index]
    attribute = AttributeTask.from_dict(config["attribute"])
    plus = {
        "records": copy.deepcopy(world["member"]),
        "source_ids": list(world["member_ids"]),
        "background": copy.deepcopy(world["background"]),
        "background_ids": list(world["background_ids"]),
        "query": [{k: world["member"][index][k] for k in attribute.known_columns}],
        "query_ids": [target],
        **{k: definition[k] for k in ("fit_seed", "sample_seed")},
        "release_count": config["release_count"],
    }
    minus = copy.deepcopy(plus)
    minus["records"][index] = copy.deepcopy(world["control"][index])
    minus["source_ids"][index] = donor
    context = {
        "plan_sha256": plan_ref["sha256"],
        "world_id": definition["id"],
        "population_id": definition["population"],
        "generator_id": definition["generator"],
        "schema": plan["schema"],
        "attribute": config["attribute"],
        "game_signature": config["game_signature"],
        "sampling": config["sampling"],
        "generator_setting": config["generators"][definition["generator"]],
        "attack_setting": config["attack"],
        "target_source_id": target,
        "donor_source_id": donor,
        "source_contract_sha256": store.fingerprint(plan["contract"]["source_contract"]),
        "environment_sha256": store.fingerprint(plan["contract"]["environment"]),
        **{k: definition[k] for k in ("fit_seed", "sample_seed")},
        "release_count": config["release_count"],
    }
    return pairing.make_pair(context, plus, minus)


def _roster(root: Path, plan: dict, plan_ref: dict) -> dict:
    records = []
    for item in plan["worlds"]:
        world = store.verified_json(root, item["input"])
        for index in range(plan["config"]["pair_targets"]):
            pair = _pair_from_world(plan, plan_ref, world, index)
            pair_id = (
                "pair-"
                + store.fingerprint({"world": world["definition"]["id"], "target_position": index})[
                    :32
                ]
            )
            pair_ref = runner._save(root, f"pairs/{pair_id}/pair.json", pair)
            truth = {
                "schema_version": "aia-truth-v2",
                "pair_key_sha256": store.fingerprint(pair["key"]),
                "query_ids": pair["included"]["query_ids"],
                "target": plan["config"]["attribute"]["target"],
                "values": [world["member"][index][plan["config"]["attribute"]["target"]]],
            }
            truth_path = root / f"pairs/{pair_id}/truth.json"
            if not truth_path.exists():
                runner._save(root, str(truth_path.relative_to(root)), truth)
            # Truth is published during trusted preparation, but not parsed again
            # during prediction. Its hash is the prepared expected byte identity.
            truth_ref = {
                "path": truth_path.relative_to(root).as_posix(),
                "sha256": store.fingerprint(truth),
                "bytes": len(store.json_bytes(truth)),
            }
            records.append(
                {
                    "id": pair_id,
                    "pair": pair_ref,
                    "truth": truth_ref,
                    "key_sha256": store.fingerprint(pair["key"]),
                }
            )
    value = {"schema_version": "aia-pair-roster-v2", "plan": plan_ref, "records": records}
    if (root / "pair-roster.json.anchor.json").exists():
        if runner._read_seal(root, "pair-roster.json") != value:
            raise ValueError("Prepared pair roster differs from its plan inputs")
    else:
        runner._seal(root, "pair-roster.json", value)
    return value


def _prepare(
    root: Path, config: dict, worlds: list, contract: dict, paths: dict, audit: dict
) -> dict:
    request_sha = store.fingerprint({"contract": contract, "audit_sha256": audit["audit_sha256"]})
    marker = {"schema_version": VERSION, "request_sha256": request_sha}
    store.publish_json(root / _MARKER, marker)
    if (root / "plan.lock.json.anchor.json").exists():
        plan = runner._read_seal(root, "plan.lock.json")
        if plan["contract"] != contract or plan["config"] != config or plan["audit"] != audit:
            raise ValueError("AIA study inputs/code/environment/audit changed; use a new run")
        store.verify(root, plan["snapshots"] + [w["input"] for w in plan["worlds"]])
        return plan
    snapshots = []
    for label, path in paths.items():
        destination = root / "source_snapshot" / label
        store.publish(destination, path.read_bytes())
        snapshots.append(store.reference(destination, root))
    if runner.source_contract(paths) != contract["source_contract"]:
        raise ValueError("AIA code changed during source capture")
    inputs = [
        {
            "id": w["definition"]["id"],
            "input": runner._save(root, f"worlds/{i}/owner-inputs.json", w),
        }
        for i, w in enumerate(worlds)
    ]
    plan = {
        "schema_version": VERSION,
        "config": copy.deepcopy(config),
        "contract": contract,
        "schema": contract["schema"],
        "audit": audit,
        "worlds": inputs,
        "snapshots": snapshots,
        "resources": runner.admission(root),
        "information_boundary": "trusted_function_arguments",
    }
    runner._seal(root, "plan.lock.json", plan)
    return plan


def _task_verify(
    root: Path,
    ref: dict,
    plan_ref: dict,
    stage: str,
    expected_inputs: list[dict],
) -> None:
    path = str(Path(ref["path"]).parent / "receipt.json")
    receipt = runner._read_seal(root, path)
    if (
        receipt["outputs"] != [ref]
        or receipt["key"]["plan"] != plan_ref
        or receipt["key"]["stage"] != stage
        or receipt["inputs"] != [plan_ref, *expected_inputs]
    ):
        raise ValueError("AIA task receipt lineage/stage differs")
    store.verify(root, receipt["inputs"] + receipt["outputs"])


def _fit_input(pair: dict, arm: str) -> dict:
    context, pane = pair["context"], pair[arm]
    return {
        "schema": context["schema"],
        "generator": context["generator_setting"],
        "records": pane["records"],
        "source_ids": pane["source_ids"],
        "fit_seed": context["fit_seed"],
        "source_contract_sha256": context["source_contract_sha256"],
        "environment_sha256": context["environment_sha256"],
    }


def _fit_sample(root: Path, pair: dict, arm: str, learning: LearningRegistry) -> tuple:
    context, pane = pair["context"], pair[arm]
    schema = TableSchema.from_dict(context["schema"])
    setting = context["generator_setting"]
    adapter = learning.generators[setting["adapter"]]
    fit_input = _fit_input(pair, arm)
    fit_ref = runner._save(root, "fit-inputs/" + store.fingerprint(fit_input) + ".json", fit_input)

    def fit():
        state = adapter.fit(
            pd.DataFrame(copy.deepcopy(pane["records"]), columns=schema.columns),
            schema,
            context["fit_seed"],
            copy.deepcopy(setting["params"]),
        )
        return {
            "schema_version": "aia-generator-model-v2",
            "input": fit_ref,
            "fit_seed": context["fit_seed"],
            "state": state,
        }

    model = tasks._task(root, "aia-fit-v2", store.fingerprint(fit_input), [fit_ref], fit)
    fitted = store.verified_json(root, model)
    if (
        fitted["schema_version"] != "aia-generator-model-v2"
        or fitted["input"] != fit_ref
        or fitted["fit_seed"] != context["fit_seed"]
    ):
        raise ValueError("Fitted model source/seed identity differs")

    def sample():
        frame = adapter.sample(
            copy.deepcopy(fitted["state"]), context["release_count"], context["sample_seed"]
        )
        validate(frame, schema)
        if len(frame) != context["release_count"]:
            raise ValueError("Generator returned a different release count")
        return {
            "schema_version": "aia-release-v2",
            "model": model,
            "sample_seed": context["sample_seed"],
            "records": frame.to_dict("records"),
        }

    sample_id = store.fingerprint(
        {"model": model, "count": context["release_count"], "sample_seed": context["sample_seed"]}
    )
    release = tasks._task(root, "aia-sample-v2", sample_id, [model], sample)
    value = store.verified_json(root, release)
    if (
        value["schema_version"] != "aia-release-v2"
        or value["model"] != model
        or value["sample_seed"] != context["sample_seed"]
        or len(value["records"]) != context["release_count"]
    ):
        raise ValueError("Sample model/count/RNG identity differs")
    validate(pd.DataFrame(value["records"], columns=schema.columns), schema)
    return model, release


def _predict_pair(root: Path, pair: dict, registry: Registry, releases: dict) -> dict:
    context = pair["context"]
    schema = TableSchema.from_dict(context["schema"])
    task = AttributeTask.from_dict(context["attribute"])
    setting = context["attack_setting"]
    adapter = registry.get("attack", setting["adapter"])
    banks, metadata = {}, {}
    for label in ("included", "excluded"):
        pane = pair[label]
        background = pd.DataFrame(copy.deepcopy(pane["background"]), columns=schema.columns)
        query = pd.DataFrame(copy.deepcopy(pane["query"]), columns=task.known_columns)
        release = store.verified_json(root, releases[label])["records"]
        banks[label], metadata[label] = {}, {}
        for view in ("background", "with_release"):
            reference = (
                background.copy()
                if view == "background"
                else pd.concat(
                    [background, pd.DataFrame(release, columns=schema.columns)], ignore_index=True
                )
            )
            params = copy.deepcopy(setting["params"])
            if adapter.prepare_inputs is not None:
                prepared = adapter.prepare_inputs(
                    {
                        "release": reference.copy(),
                        "background": background.copy(),
                        "query": query.copy(),
                    },
                    schema,
                    params,
                    task,
                )
                if "preprocessing" in prepared:
                    params["preprocessing"] = prepared["preprocessing"]
            outputs, info = adapter.function(
                reference.copy(), background.copy(), query.copy(), schema, task, params
            )
            if list(outputs) != setting["outputs"]:
                raise ValueError("Attribute bank output identity/order differs")
            banks[label][view] = {
                name: np.asarray(values).tolist() for name, values in outputs.items()
            }
            metadata[label][view] = info
    answers = {
        "schema_version": "aia-predictions-v2",
        "plan_sha256": context["plan_sha256"],
        "pair_key_sha256": store.fingerprint(pair["key"]),
        "query_ids": pair["included"]["query_ids"],
        "arms": banks,
    }
    evaluation.validate_answers(pair, answers)
    return {
        "schema_version": "aia-prediction-task-v2",
        "answers": answers,
        "method_metadata": metadata,
    }


def _predictions(root: Path, plan: dict, plan_ref: dict, roster: dict, registry, learning) -> dict:
    records = []
    for item in roster["records"]:
        try:
            pair = pairing.validate_pair(
                store.verified_json(root, item["pair"]), plan_sha256=plan_ref["sha256"]
            )
            models, releases = {}, {}
            for arm in ("included", "excluded"):
                models[arm], releases[arm] = _fit_sample(root, pair, arm, learning)
            ref = tasks._task(
                root,
                "aia-predict-v2",
                item["key_sha256"],
                [item["pair"], releases["included"], releases["excluded"]],
                lambda pair=pair, releases=releases: _predict_pair(root, pair, registry, releases),
            )
            records.append(
                {
                    "id": item["id"],
                    "pair": item["pair"],
                    "key_sha256": item["key_sha256"],
                    "models": models,
                    "releases": releases,
                    "prediction": ref,
                }
            )
        except Exception as error:
            try:
                error.aia_pair_id = item["id"]
            except (AttributeError, TypeError):
                pass  # Preserve backend exception types that disallow annotations.
            raise
    value = {
        "schema_version": "aia-predict-seal-v2",
        "plan": plan_ref,
        "roster": store.reference(root / "pair-roster.json", root),
        "records": records,
    }
    runner._seal(root, "aia-predict-seal.json", value)
    return value


def _verify_predictions(root: Path, plan_ref: dict, roster: dict) -> dict:
    seal = runner._read_seal(root, "aia-predict-seal.json")
    if (
        seal["schema_version"] != "aia-predict-seal-v2"
        or seal["plan"] != plan_ref
        or seal["roster"] != store.reference(root / "pair-roster.json", root)
        or [(r["id"], r["pair"], r["key_sha256"]) for r in seal["records"]]
        != [(r["id"], r["pair"], r["key_sha256"]) for r in roster["records"]]
    ):
        raise ValueError("Global prediction seal plan/roster/coverage differs")
    for record in seal["records"]:
        pair = pairing.validate_pair(
            store.verified_json(root, record["pair"]), plan_sha256=plan_ref["sha256"]
        )
        for arm in ("included", "excluded"):
            fit_input = _fit_input(pair, arm)
            fit_ref = {
                "path": "fit-inputs/" + store.fingerprint(fit_input) + ".json",
                "sha256": store.fingerprint(fit_input),
                "bytes": len(store.json_bytes(fit_input)),
            }
            model_ref, release_ref = record["models"][arm], record["releases"][arm]
            _task_verify(root, model_ref, plan_ref, "aia-fit-v2", [fit_ref])
            model = store.verified_json(root, model_ref)
            if (
                model["schema_version"] != "aia-generator-model-v2"
                or model["input"] != fit_ref
                or model["fit_seed"] != pair["context"]["fit_seed"]
            ):
                raise ValueError("Sealed model table/source/fit seed differs")
            _task_verify(root, release_ref, plan_ref, "aia-sample-v2", [model_ref])
            release = store.verified_json(root, release_ref)
            if (
                release["schema_version"] != "aia-release-v2"
                or release["model"] != model_ref
                or release["sample_seed"] != pair["context"]["sample_seed"]
                or len(release["records"]) != pair["context"]["release_count"]
            ):
                raise ValueError("Sealed release model/count/sample RNG differs")
            schema = TableSchema.from_dict(pair["context"]["schema"])
            if any(set(row) != set(schema.columns) for row in release["records"]):
                raise ValueError("Sealed release visible columns differ")
            validate(pd.DataFrame(release["records"], columns=schema.columns), schema)
        _task_verify(
            root,
            record["prediction"],
            plan_ref,
            "aia-predict-v2",
            [record["pair"], record["releases"]["included"], record["releases"]["excluded"]],
        )
        value = store.verified_json(root, record["prediction"])
        if value["schema_version"] != "aia-prediction-task-v2":
            raise ValueError("Unexpected prediction task version")
        evaluation.validate_answers(pair, value["answers"])
    return seal


def _score(root: Path, plan: dict, plan_ref: dict, roster: dict) -> dict:
    seal = _verify_predictions(root, plan_ref, roster)
    rows = []
    for record, item in zip(seal["records"], roster["records"], strict=True):
        pair = store.verified_json(root, item["pair"])
        predictions = store.verified_json(root, record["prediction"])["answers"]
        truth = store.verified_json(root, item["truth"])
        rows.extend(evaluation.score_pair(pair, predictions, truth))
    metrics = runner._save(root, "paired-metrics.json", rows)
    summary = evaluation.aggregate_pairs(rows, plan["config"]["statistics"])
    report = {
        "schema_version": "aia-study-report-v2",
        "plan": plan_ref,
        "roster": store.reference(root / "pair-roster.json", root),
        "prediction_seal": store.reference(root / "aia-predict-seal.json", root),
        "metrics": metrics,
        "aggregate": summary,
        "resources": plan["resources"],
        "information_boundary": "trusted_function_arguments",
        "truth_argument_passed": False,
        "OS_isolation": False,
        "official_score": False,
        "formal_privacy_guarantee": None,
        "inclusion_intervention": "row_replace_one_common_fit_sample_seed",
    }
    runner._seal(root, "aia-report.json", report)
    return report


def _completed_prediction_tasks(root: Path, plan_ref: dict | None) -> int:
    if plan_ref is None:
        return 0
    count = 0
    for path in (root / "tasks").glob("*/receipt.json.anchor.json"):
        try:
            receipt = runner._read_seal(root, str(path.relative_to(root))[: -len(".anchor.json")])
            if receipt["key"]["stage"] == "aia-predict-v2" and receipt["key"]["plan"] == plan_ref:
                store.verify(root, receipt["inputs"] + receipt["outputs"])
                count += 1
        except (OSError, ValueError, KeyError):
            continue
    return count


def run(
    config: dict,
    output: Path,
    *,
    until: str = "score",
    anchor: str | None = None,
    registry: Registry | None = None,
    learning: LearningRegistry | None = None,
) -> dict:
    """Prepare a new v2 plan, seal every paired answer, then evaluate private truth."""
    if until not in {"prepare", "predict", "score"}:
        raise ValueError("Unknown paired AIA study stage")
    registry, learning = registry or default_registry(), learning or default_learning_registry()
    config, root = copy.deepcopy(config), Path(output).resolve()
    validate_config(config, registry, learning)
    _root_profile(root)
    if anchor is not None and not (root / "plan.lock.json.anchor.json").exists():
        raise ValueError("Caller anchor requires an existing prepared AIA v2 run")
    for variable in runner.THREAD_VARIABLES:
        os.environ[variable] = "1"
    root.parent.mkdir(parents=True, exist_ok=True)
    runner.admission(root)
    worlds, contract, paths = _collect(config, registry, learning)
    key = "aia-study-v2:" + contract_hash(contract)
    audit = MethodAudits(config["audit"], Path(__file__).parent).require({key: contract})
    expected_request = store.fingerprint(
        {"contract": contract, "audit_sha256": audit["audit_sha256"]}
    )
    with execution.exclusive_run(root), threadpool_limits(limits=1):
        _root_profile(root, locked=True)
        stage, plan_ref = "prepare", None
        try:
            plan = _prepare(root, config, worlds, contract, paths, audit)
            plan_ref = store.reference(root / "plan.lock.json", root)
            if anchor is not None and anchor != plan_ref["sha256"]:
                raise ValueError("Caller AIA v2 plan anchor differs")
            roster = _roster(root, plan, plan_ref)
            if until == "prepare":
                return {"stage": until, "plan_sha256": plan_ref["sha256"], "result": roster}
            stage = "predict"
            if not (root / "aia-predict-seal.json.anchor.json").exists():
                _predictions(root, plan, plan_ref, roster, registry, learning)
            seal = _verify_predictions(root, plan_ref, roster)
            if until == "predict":
                return {"stage": until, "plan_sha256": plan_ref["sha256"], "result": seal}
            stage = "score"
            report = _score(root, plan, plan_ref, roster)
            return {"stage": until, "plan_sha256": plan_ref["sha256"], "result": report}
        except Exception as error:
            if (root / _MARKER).exists() and store.read_json(root / _MARKER).get(
                "request_sha256"
            ) == expected_request:
                runner._save(
                    root,
                    f"failures/{time.time_ns()}.json",
                    {
                        "schema_version": "aia-failure-v2",
                        "stage": stage,
                        "error_type": type(error).__name__,
                        "code": getattr(error, "code", "stage_failed"),
                        "message": str(error),
                        "request_sha256": expected_request,
                        "planned_pairs": len(config["worlds"]) * config["pair_targets"],
                        "failed_pair_id": getattr(error, "aia_pair_id", None),
                        "completed_prediction_tasks": _completed_prediction_tasks(root, plan_ref),
                        "prediction_sealed": (root / "aia-predict-seal.json.anchor.json").exists(),
                        "original_artifacts_overwritten": False,
                    },
                )
            raise
