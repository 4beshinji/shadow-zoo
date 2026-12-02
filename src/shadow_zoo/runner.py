"""Fixed single-worker release privacy stages with verified task reuse."""

from __future__ import annotations

import copy
import importlib.metadata
import os
import platform
import resource
import shutil
import time
from pathlib import Path

import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

from . import artifacts as store
from . import attribute_evaluation, execution, group_protocol, groups, isolation, worker
from .attribute import validate_predictions
from .contracts import AttributeTask, Registry, TableSchema
from .registry import default_registry
from .tabular import calibrate_threshold, membership_metrics, validate

STAGES = ("prepare", "generate", "predict", "calibrate", "score")
THREAD_VARIABLES = (
    "OPENBLAS_NUM_THREADS",
    "OMP_NUM_THREADS",
    "MKL_NUM_THREADS",
    "NUMEXPR_NUM_THREADS",
    "VECLIB_MAXIMUM_THREADS",
    "BLIS_NUM_THREADS",
)


def validate_config(config: dict, registry: Registry) -> None:
    task = config.get("task")
    versions = {
        "release_mia_row": "shadow-zoo-mia-v1", "release_aia_row": "shadow-zoo-aia-v1",
        "release_mia_group": "shadow-zoo-mia-group-v1",
        "release_aia_group": "shadow-zoo-aia-group-v1",
    }
    if task not in versions:
        raise ValueError("Runner supports row/group release MIA and AIA")
    v2 = config.get("schema_version") in group_protocol.CONFIG_VERSIONS
    if v2 and task.endswith("_group"):
        versions[task] = versions[task].replace("-v1", "-v2")
    mia, grouped = task.startswith("release_mia"), task.endswith("_group")
    required = {
        "schema_version",
        "task",
        "dataset",
        "generator",
        "attack",
        "member_count",
        "background_count",
        "fold_counts",
        "partition_seed",
        "processing_seed",
        "baseline",
        "rare",
    }
    required |= {"target_fpr"} if mia else {"attribute", "background_source"}
    if grouped:
        required |= {"group"}
    if v2:
        required |= {"group_protocol", "group_audit", "allocation"}
    if "group_uncertainty" in config:
        if not v2:
            raise ValueError("Group uncertainty requires explicit group-v2 opt-in")
        required.add("group_uncertainty")
    if "execution" in config:
        required |= {"execution"}
        execution.validate(config["execution"])
    if set(config) != required or config["schema_version"] != versions[task]:
        raise ValueError("Experiment configuration fields/version differ")
    if grouped:
        policy = config["group"]
        if (
            not isinstance(policy, dict) or set(policy) != {"aggregation", "rare_aggregation"}
            or policy["aggregation"] not in ({"mean", "max"} if mia else {"mean"})
            or policy["rare_aggregation"] not in {"any", "all"}
        ):
            raise ValueError("Group aggregation contract differs")
    if not mia:
        AttributeTask.from_dict(config["attribute"])
        if config["background_source"] not in {"episode", "separate"}:
            raise ValueError("Background source must be episode or separate")
    for kind in ("dataset", "generator", "attack"):
        spec = config[kind]
        keys = {"adapter", "params"} if kind == "dataset" else {"adapter", "params", "outputs"}
        if not isinstance(spec, dict) or set(spec) != keys or not isinstance(spec["params"], dict):
            raise ValueError("Adapter specification differs")
        registry.get(kind, spec["adapter"])
        if kind != "dataset":
            names = spec["outputs"]
            if (
                not isinstance(names, list)
                or not names
                or any(not isinstance(n, str) or not n for n in names)
                or len(set(names)) != len(names)
            ):
                raise ValueError("Bank outputs must have unique nonempty identities")
    if config["baseline"] not in config["attack"]["outputs"]:
        raise ValueError("Baseline must be a declared attack output")
    for key in ("member_count", "background_count"):
        if type(config[key]) is not int or config[key] < 2:
            raise ValueError("Role row counts must be integers of at least two")
    for key in ("partition_seed", "processing_seed"):
        if type(config[key]) is not int or config[key] < 0:
            raise ValueError("Experiment seeds must be nonnegative integers")
    counts = config["fold_counts"]
    if set(counts) != {"fit", "calibration", "evaluation"} or any(
        type(n) is not int or n < 1 for n in counts.values()
    ):
        raise ValueError("Nonempty fit/calibration/evaluation folds required")
    if mia and (
        isinstance(config["target_fpr"], bool)
        or not isinstance(config["target_fpr"], (int, float))
        or not 0 < config["target_fpr"] < 1
    ):
        raise ValueError("Target FPR must be between zero and one")
    if config["rare"] is not None and (
        not isinstance(config["rare"], dict) or set(config["rare"]) != {"column", "equals"}
    ):
        raise ValueError("Initial rare proxy supports visible column equality")

    if v2:
        group_protocol.validate_setting(config)
        if "group_uncertainty" in config:
            from .group_uncertainty import validate_config as validate_uncertainty

            validate_uncertainty(config["group_uncertainty"], config)


def environment() -> dict:
    from .methods.backends import backend_contract

    return {
        "python": platform.python_version(),
        "method_backends": backend_contract(),
        "packages": {
            name: importlib.metadata.version(name)
            for name in (
                "numpy",
                "pandas",
                "scipy",
                "scikit-learn",
                "threadpoolctl",
                "joblib",
                "narwhals",
                "python-dateutil",
                "pytz",
                "tzdata",
                "six",
            )
        },
    }


def source_files(registry: Registry, config: dict) -> dict[str, Path]:
    package = Path(__file__).parent
    result = {f"shadow_zoo/{p.relative_to(package)}": p for p in sorted(package.rglob("*.py"))}
    for kind in ("dataset", "generator", "attack"):
        adapter = registry.get(kind, config[kind]["adapter"])
        paths = (Path(adapter.function.__code__.co_filename), *adapter.source_files,
                 *((Path(adapter.prepare_inputs.__code__.co_filename),)
                   if adapter.prepare_inputs else ()))
        for index, path in enumerate(paths):
            path = Path(path)
            if path.resolve() not in {p.resolve() for p in result.values()}:
                result[f"extensions/{kind}/{index}-{path.name}"] = path
    return result


def source_contract(paths: dict[str, Path]) -> list[dict]:
    records = []
    for label, path in sorted(paths.items()):
        ref = store.reference(path, path.parent)
        records.append({"label": label, "sha256": ref["sha256"], "bytes": ref["bytes"]})
    return records


def adapter_contract(registry: Registry, config: dict) -> dict:
    result = {}
    for kind in ("dataset", "generator", "attack"):
        adapter = registry.get(kind, config[kind]["adapter"])
        result[kind] = {
            "name": adapter.name,
            "version": adapter.version,
            "callable": f"{adapter.function.__module__}.{adapter.function.__qualname__}",
            "input_preparation": (
                f"{adapter.prepare_inputs.__module__}.{adapter.prepare_inputs.__qualname__}"
                if adapter.prepare_inputs else None
            ),
        }
    return result


def admission(root: Path) -> dict:
    memory = None
    if Path("/proc/meminfo").exists():
        for line in Path("/proc/meminfo").read_text().splitlines():
            if line.startswith("MemAvailable:"):
                memory = int(line.split()[1]) / 1024**2
    if memory is None:
        raise RuntimeError("Initial resource admission requires Linux MemAvailable")
    if memory < 8.5 or shutil.disk_usage(root.parent).free < 2 * 1024**3:
        raise RuntimeError("Single-worker admission requires memory/disk headroom")
    return {
        "available_memory_gib": memory,
        "reserve_gib": 8,
        "effective_workers": 1,
        "threads_per_worker": 1,
        "gpu_used": False,
        "memory_scope": "entry_preflight_not_dynamic_workload_memory_enforcement",
    }


def _save(root: Path, name: str, value: object) -> dict:
    path = root / name
    store.publish_json(path, value)
    return store.reference(path, root)


def _seal(root: Path, name: str, value: object) -> dict:
    ref = _save(root, name, value)
    store.publish_json(root / f"{name}.anchor.json", ref)
    return ref


def _read_seal(root: Path, name: str) -> dict:
    anchor = store.read_json(root / f"{name}.anchor.json")
    return store.verified_json(root, anchor)


def prepare(root: Path, config: dict, registry: Registry, anchor: str | None = None) -> dict:
    """Bind sources and inputs; create deterministic episodes or verify a prepared run."""
    validate_config(config, registry)
    paths, env = source_files(registry, config), environment()
    if config.get("execution", {}).get("isolation") == "bubblewrap":
        env["isolation_backend"] = isolation.backend_contract()
    sources = source_contract(paths)
    adapters = adapter_contract(registry, config)
    if (root / "plan.lock.json").exists() and (root / "plan.anchor.json").exists():
        local_anchor = store.read_json(root / "plan.anchor.json")
        if anchor is not None and local_anchor["sha256"] != anchor:
            raise ValueError("Caller plan anchor differs")
        plan = store.verified_json(root, local_anchor)
        if (
            plan["config"] != config
            or plan["source_contract"] != sources
            or plan["environment"] != env
            or plan["adapters"] != adapters
        ):
            raise ValueError("Experiment inputs/code/environment changed; use a new run")
        for record in plan["external_sources"]:
            path = Path(record["absolute_path"])
            if store.reference(path, path.parent) != record["reference"]:
                raise ValueError("External dataset hash mismatch")
        store.verify(root, plan["snapshots"] + [
            r for e in plan["episodes"]
            for r in [*e["leaves"], *e.get("input_preparation", {}).values()]
        ])
        if config["schema_version"] in group_protocol.CONFIG_VERSIONS:
            bundle = registry.get("dataset", config["dataset"]["adapter"]).function(
                copy.deepcopy(config["dataset"]["params"])
            )
            protocol = group_protocol.validate_setting(config, bundle.schema)
            if group_protocol.dataset_binding(bundle, protocol) != plan["dataset_sha256"]:
                raise ValueError("Hierarchical dataset/identity mapping changed; use a new run")
            group_protocol.require_connection_audit(config, bundle.schema, sources)
            assignment = store.verified_json(root, plan["group_assignment"])
            group_protocol.validate_assignment(
                assignment, bundle, protocol, group_protocol.runner_slots(config)
            )
        return plan
    if anchor is not None:
        raise ValueError("Caller anchor requires an existing prepared run")
    bundle = registry.get("dataset", config["dataset"]["adapter"]).function(
        copy.deepcopy(config["dataset"]["params"])
    )
    schema = bundle.schema
    separate = config.get("background_source") == "separate"
    expected_partitions = {"train", "test", "background"} if separate else {"train", "test"}
    if (
        set(bundle.partitions) != expected_partitions
        or set(bundle.source_ids) != expected_partitions
    ):
        raise ValueError("Dataset partitions/source IDs differ from the background source contract")
    attribute = AttributeTask.from_dict(config["attribute"]) if "attribute" in config else None
    query_schema = attribute.query_schema(schema) if attribute else schema
    grouped = "group" in config
    v2 = config["schema_version"] in group_protocol.CONFIG_VERSIONS
    protocol = group_protocol.validate_setting(config, schema) if v2 else None
    if not v2:
        groups.validate_groups(bundle, grouped)
    group_positions = (
        {split: groups.positions(ids) for split, ids in bundle.group_ids.items()}
        if grouped and not v2 else {}
    )
    unit_counts = {
        split: len(group_positions[split]) if grouped and not v2 else len(frame)
        for split, frame in bundle.partitions.items()
    }
    all_ids = []
    for split, frame in bundle.partitions.items():
        validate(frame, schema)
        ids = bundle.source_ids[split]
        if len(ids) != len(frame) or any(not isinstance(i, str) or not i for i in ids):
            raise ValueError("Dataset source identities differ")
        all_ids.extend(ids)
    if len(set(all_ids)) != len(all_ids):
        raise ValueError("Source record identity reused across dataset partitions")
    rare_spec = config["rare"]
    if rare_spec and rare_spec["column"] not in schema.columns:
        raise ValueError("Rare proxy column is not visible")
    n, background_n, counts = (
        config["member_count"],
        config["background_count"],
        config["fold_counts"],
    )
    budget = 2 * n + (0 if separate else background_n)
    if not v2 and (
        unit_counts["train"] < (counts["fit"] + counts["calibration"]) * budget
        or unit_counts["test"] < counts["evaluation"] * budget
    ):
        raise ValueError("Insufficient disjoint source rows for role budgets")
    if not v2 and separate and unit_counts["background"] < sum(counts.values()) * background_n:
        raise ValueError("Insufficient disjoint background source rows")
    assignment, group_audit = None, None
    if v2:
        group_protocol.validate_bundle(bundle, protocol)
        group_audit = group_protocol.require_connection_audit(config, schema, sources)
        assignment = group_protocol.allocate(
            bundle, protocol, group_protocol.runner_slots(config),
            seed=config["partition_seed"], max_states=config["allocation"]["max_states"],
        )
        group_protocol.validate_cardinality(assignment, protocol)
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    root.chmod(0o700)
    external = [
        {"absolute_path": str(path.resolve()), "reference": store.reference(path, path.parent)}
        for path in bundle.source_files
    ]
    for record in external:
        loaded = bundle.custody.get("loaded_source_hashes", {}).get(record["absolute_path"])
        if loaded is None or loaded != record["reference"]["sha256"]:
            raise ValueError("Dataset must bind the bytes it loaded to its source hash")
    snapshots = []
    for label, path in paths.items():
        destination = root / "source_snapshot" / label
        store.publish(destination, path.read_bytes())
        snapshots.append(store.reference(destination, root))
    if source_contract(paths) != sources:
        raise ValueError("Code changed during source capture")
    assignment_ref = _save(root, "group-assignment.json", assignment) if v2 else None
    assigned = {(s["role"], s["fold"], s["arm"]): s for s in assignment["slots"]} if v2 else {}
    order = {
        split: np.random.default_rng(config["partition_seed"] + index).permutation(
            list(group_positions[split]) if grouped and not v2 else len(frame)
        )
        for index, (split, frame) in enumerate(
            (split, bundle.partitions[split])
            for split in ("train", "test", "background") if split in bundle.partitions
        )
    }
    positions, episodes = dict.fromkeys(bundle.partitions, 0), []

    def row_indices(source_split: str, units: np.ndarray) -> list[int]:
        return (
            [i for g in units for i in group_positions[source_split][g]]
            if grouped else units.tolist()
        )

    for split in ("fit", "calibration", "evaluation"):
        source_split = "test" if split == "evaluation" else "train"
        for fold in range(counts[split]):
            if v2:
                member_indices, control_indices, background_indices = (
                    [r["index"] for r in assigned[(split, fold, arm)]["rows"]]
                    for arm in ("member", "control", "background")
                )
                if separate:
                    background_indices = []
            else:
                units = order[source_split][
                    positions[source_split] : positions[source_split] + budget
                ]
                positions[source_split] += budget
                member_indices = row_indices(source_split, units[:n])
                control_indices = row_indices(source_split, units[n:2 * n])
                background_indices = row_indices(source_split, units[2 * n:])
            indices = member_indices + control_indices + background_indices
            data = bundle.partitions[source_split].iloc[indices].reset_index(drop=True)
            member_n, control_n = len(member_indices), len(control_indices)
            member, control, background = (
                data.iloc[:member_n], data.iloc[member_n:member_n + control_n],
                data.iloc[member_n + control_n:],
            )
            seed = config["processing_seed"] + len(episodes)
            shuffle = np.random.default_rng(seed).permutation(member_n + control_n)
            query = (
                pd.concat([member, control], ignore_index=True).iloc[shuffle].reset_index(drop=True)
            )
            ids = [bundle.source_ids[source_split][index] for index in indices]
            if separate:
                if v2:
                    background_indices = [r["index"] for r in
                                          assigned[(split, fold, "background")]["rows"]]
                else:
                    background_units = order["background"][
                        positions["background"] : positions["background"] + background_n
                    ]
                    positions["background"] += background_n
                    background_indices = row_indices("background", background_units)
                background = bundle.partitions["background"].iloc[background_indices]
                background = background.reset_index(drop=True)
                ids.extend(bundle.source_ids["background"][i] for i in background_indices)
            prefix = f"episodes/{split}-{fold}"
            prepared_inputs = {}
            for kind, tables in (
                ("generator", {"member": member, "background": background}),
                ("attack", {"background": background,
                            "query": query.loc[:, query_schema.columns]}),
            ):
                spec = config[kind]
                adapter = registry.get(kind, spec["adapter"])
                if adapter.prepare_inputs is not None:
                    prepared = adapter.prepare_inputs(
                        tables, schema, copy.deepcopy(spec["params"]), attribute
                    )
                    prepared_inputs[kind] = _save(root, f"{prefix}/{kind}-inputs.json", prepared)
            leaves = [
                _save(root, f"{prefix}/{role}.json", frame.to_dict("records"))
                for role, frame in (
                    ("member", member),
                    ("background", background),
                    ("query", query.loc[:, query_schema.columns]),
                )
            ]
            rare = (
                (query[rare_spec["column"]] == rare_spec["equals"]).tolist()
                if rare_spec
                else [False] * (member_n + control_n)
            )
            leaves.append(
                _save(
                    root,
                    f"{prefix}/truth.json",
                    {
                        "labels": np.r_[np.ones(member_n, int), np.zeros(control_n, int)][
                            shuffle
                        ].tolist(),
                        "rare": rare,
                        "query_ids": [ids[index] for index in shuffle],
                        **({"targets": query[attribute.target].tolist()} if attribute else {}),
                        **(group_protocol.truth_metadata(
                            bundle, protocol, source_split, [indices[i] for i in shuffle],
                            assignment_ref,
                        ) if v2 else {"query_groups": [
                            bundle.group_ids[source_split][indices[i]] for i in shuffle
                        ]} if grouped else {}),
                    },
                )
            )
            episodes.append(
                {
                    "id": f"{split}-{fold}",
                    "split": split,
                    "fold": fold,
                    "seed": seed,
                    "source_split": source_split,
                    "source_ids": ids,
                    "query_ids": [ids[index] for index in shuffle],
                    **({"background_source_split": "background"} if separate else {}),
                    **(group_protocol.episode_metadata(
                        protocol, [assigned[(split, fold, arm)]
                                   for arm in ("member", "control", "background")], assignment_ref,
                    ) if v2 else {"source_groups": list(units) + (
                        list(background_units) if separate else []
                    )} if grouped else {}),
                    "leaves": leaves,
                    "input_preparation": prepared_inputs,
                }
            )
    plan = {
        "config": config,
        "schema": schema.as_dict(),
        "custody": bundle.custody,
        "source_contract": sources,
        "snapshots": snapshots,
        "environment": env,
        "external_sources": external,
        "episodes": episodes,
        "adapters": adapters,
        **({k: getattr(protocol.game, k) for k in (
            "membership_unit", "split_unit", "score_aggregation_unit", "independent_cluster_unit"
        )} if v2 else {k: bundle.group_unit if grouped else "record" for k in (
            "membership_unit", "split_unit", "score_aggregation_unit"
        )}),
        "isolation": isolation.SCOPE if config.get("execution", {}).get("isolation")
        == "bubblewrap" else "function_arguments_only",
    }
    if v2:
        plan.update(
            group_protocol=protocol.as_dict(), group_protocol_sha256=protocol.sha256,
            dataset_sha256=assignment["dataset_sha256"], group_assignment=assignment_ref,
            group_assignment_sha256=assignment_ref["sha256"], group_audit=group_audit,
            budget_unit=protocol.as_dict()["budget_unit"],
        )
    if attribute:
        plan["information_budget"] = {
            "query_columns": list(attribute.known_columns),
            "hidden_query_columns": [c for c in schema.columns if c not in attribute.known_columns],
            "release_columns": list(schema.columns),
            "background_columns": list(schema.columns),
            "query_target_visible": False,
            "query_source_ids_visible": False,
            "query_membership_visible": False,
            "background_source": config["background_source"],
        }
    plan_ref = _save(root, "plan.lock.json", plan)
    store.publish_json(root / "plan.anchor.json", plan_ref)
    return plan


def _table(root: Path, ref: dict, schema: TableSchema) -> pd.DataFrame:
    # Validate raw keys before DataFrame construction can silently drop extra columns.
    rows = store.verified_json(root, ref)
    if any(set(row) != set(schema.columns) for row in rows):
        raise ValueError("Stored visible schema differs")
    frame = pd.DataFrame(rows, columns=schema.columns)
    validate(frame, schema)
    return frame


def _receipt(root: Path, key: dict, inputs: list[dict]) -> tuple[Path, dict | None]:
    store.verify(root, inputs)
    path = root / "tasks" / store.fingerprint(key) / "receipt.json"
    if path.exists():
        receipt = store.read_json(path)
        if receipt["key"] != key or receipt["inputs"] != inputs:
            raise ValueError("Task receipt contract differs")
        store.verify(root, receipt["outputs"])
        return path, receipt
    return path, None


def _stage(root: Path, name: str, plan: dict, registry: Registry, prior: dict | None) -> dict:
    config, schema = plan["config"], TableSchema.from_dict(plan["schema"])
    plan_ref = store.read_json(root / "plan.anchor.json")
    receipts, records, jobs = [], [], []
    items = plan["episodes"] if name == "generate" else prior["records"]
    completed = {}
    for index, item in enumerate(items):
        if name == "generate":
            episode = item
            inputs = [plan_ref, *episode["leaves"][:2]]
        else:
            episode = next(e for e in plan["episodes"] if e["id"] == item["episode"])
            inputs = [plan_ref, item["release"], *episode["leaves"][1:3]]
        preparation = episode.get("input_preparation", {}).get(
            "generator" if name == "generate" else "attack"
        )
        if preparation:
            inputs.append(preparation)
        key = {"plan_sha256": plan_ref["sha256"], "stage": name, "episode": episode["id"]}
        if name == "predict":
            key["family"] = item["family"]
        path, receipt = _receipt(root, key, inputs)
        job = {"index": index, "item": item, "episode": episode, "inputs": inputs,
               "key": key, "path": path, "weight": sum(r["bytes"] for r in inputs[1:])}
        if receipt is None:
            jobs.append(job)
        else:
            completed[index] = (path, receipt)
    kind = "generator" if name == "generate" else "attack"
    adapter = registry.get(kind, config[kind]["adapter"])
    attribute = AttributeTask.from_dict(config["attribute"]) if "attribute" in config else None

    def payload_for(job: dict) -> dict:
        episode = job["episode"]
        background = _table(root, episode["leaves"][1], schema)
        payload = {
            "stage": name, "schema": schema.as_dict(),
            "background": background.to_dict("records"),
            "params": copy.deepcopy(config[kind]["params"]),
            "adapter": {"file": str(Path(adapter.function.__code__.co_filename).resolve()),
                        "module": adapter.function.__module__,
                        "qualname": adapter.function.__qualname__},
            "helper_files": [str(Path(p).resolve()) for p in adapter.source_files],
            "helper_roots": [str(Path(p).resolve().parent) for p in adapter.source_files],
        }
        preparation = episode.get("input_preparation", {}).get(kind)
        if preparation:
            prepared = store.verified_json(root, preparation)
            if "preprocessing" in prepared:
                payload["params"]["preprocessing"] = prepared["preprocessing"]
        if "isolation_backend" in plan["environment"]:
            payload["isolation_backend"] = plan["environment"]["isolation_backend"]
        if name == "generate":
            payload["member"] = _table(root, episode["leaves"][0], schema).to_dict("records")
            payload["seed"] = episode["seed"]
        else:
            query_schema = attribute.query_schema(schema) if attribute else schema
            query = _table(root, episode["leaves"][2], query_schema)
            validate(query, query_schema)
            payload["release"] = _table(root, job["item"]["release"], schema).to_dict("records")
            payload["query"] = query.to_dict("records")
            if attribute:
                payload["attribute"] = config["attribute"]
        return payload

    def publish(job: dict, result: dict) -> None:
        episode, path, item = job["episode"], job["path"], job["item"]
        names = result["output_order"]
        if names != config[kind]["outputs"] or set(result["outputs"]) != set(names):
            raise ValueError("Bank outputs differ from the frozen contract")
        outputs = {key: result["outputs"][key] for key in names}
        prefix = str(path.parent.relative_to(root))
        if name == "generate":
            task_records = []
            for family, rows in outputs.items():
                frame = pd.DataFrame(rows)
                validate(frame, schema)
                leaf = _save(root, f"{prefix}/{len(task_records)}.json", rows)
                task_records.append({"episode": episode["id"], "family": family, "release": leaf})
            leaves = [r["release"] for r in task_records]
        else:
            count = len(episode["query_ids"])
            for values in outputs.values():
                if attribute:
                    validate_predictions(values, count, schema, attribute)
                elif np.asarray(values).shape != (count,) or not np.isfinite(values).all():
                    raise ValueError("Invalid attack score identities, shape or finite values")
            leaf = _save(
                root, f"{prefix}/prediction.json",
                {"predictions" if attribute else "scores": outputs,
                 "truth_argument_passed": False, "query_ids": episode["query_ids"]},
            )
            task_records, leaves = [{**item, "prediction": leaf}], [leaf]
        receipt = {
            "key": job["key"], "inputs": job["inputs"], "outputs": leaves,
            "records": task_records, "metadata": result["metadata"],
            "wall_seconds": result["resources"]["wall_seconds"],
            "resources": result["resources"],
        }
        store.publish_json(path, receipt)
        completed[job["index"]] = (path, receipt)

    spec = config.get("execution", {"backend": "serial"})
    if spec["backend"] == "process":
        execution.process_tasks(jobs, root, spec, payload_for, publish)
    else:
        for job in jobs:
            started, cpu = time.perf_counter(), time.process_time()
            result = worker.compute(payload_for(job), adapter.function)
            result["resources"] = {
                "wall_seconds": time.perf_counter() - started,
                "cpu_seconds": time.process_time() - cpu,
                "peak_rss_mib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024,
                "rss_scope": "controller_cumulative_process_peak", "threads_per_worker": 1,
            }
            publish(job, result)
    for index in range(len(items)):
        path, receipt = completed[index]
        receipts.append(store.reference(path, root))
        records.extend(receipt["records"])
    value = {"plan": plan_ref, "receipts": receipts, "records": records}
    _seal(root, f"{name}-seal.json", value)
    return value


def _verified_predictions(root: Path, plan: dict) -> dict:
    # The generated and prediction seals are checked against their recorded leaves.
    seal = _read_seal(root, "predict-seal.json")
    if seal["plan"] != store.read_json(root / "plan.anchor.json"):
        raise ValueError("Prediction seal plan differs")
    expected = [
        (e["id"], f) for e in plan["episodes"] for f in plan["config"]["generator"]["outputs"]
    ]
    if [(r["episode"], r["family"]) for r in seal["records"]] != expected:
        raise ValueError("Prediction coverage differs")
    store.verify(root, seal["receipts"])
    for ref in seal["receipts"]:
        receipt = store.verified_json(root, ref)
        store.verify(root, receipt["inputs"] + receipt["outputs"])
        if (
            plan["isolation"] == isolation.SCOPE
            and receipt.get("resources", {}).get("isolation") != isolation.SCOPE
        ):
            raise ValueError("Requested worker isolation receipt differs")
    for record in seal["records"]:
        store.verify(root, [record["release"], record["prediction"]])
        episode = next(e for e in plan["episodes"] if e["id"] == record["episode"])
        if store.verified_json(root, record["prediction"])["query_ids"] != episode["query_ids"]:
            raise ValueError("Prediction query alignment differs")
    return seal


def calibrate(root: Path, plan: dict) -> dict:
    seal = _verified_predictions(root, plan)
    if "attribute" in plan["config"]:
        return attribute_evaluation.calibrate(root, plan, seal)
    prediction_ref = store.reference(root / "predict-seal.json", root)
    if (root / "calibration-seal.json.anchor.json").exists():
        result = _read_seal(root, "calibration-seal.json")
        if result["prediction_seal"] != prediction_ref:
            raise ValueError("Calibration prediction reference differs")
        return result
    config, fit, scores = plan["config"], {}, {}
    for record in seal["records"]:
        episode = next(e for e in plan["episodes"] if e["id"] == record["episode"])
        if episode["split"] == "evaluation":
            continue
        truth = store.verified_json(root, episode["leaves"][3])
        prediction = store.verified_json(root, record["prediction"])
        for method, values in prediction["scores"].items():
            values, labels, rare = groups.membership_inputs(plan, truth, values)
            if episode["split"] == "fit":
                fit.setdefault(method, []).append(
                    membership_metrics(values, labels, 0, rare)["auc"]
                )
            else:
                scores.setdefault((record["family"], method), []).extend(values[labels == 0])
    result = {
        "prediction_seal": prediction_ref,
        "baseline": config["baseline"],
        "fit_selected": max(config["attack"]["outputs"], key=lambda k: np.mean(fit[k])),
        "mean_fit_auc": {k: float(np.mean(v)) for k, v in fit.items()},
        "thresholds": [
            {
                "family": f,
                "method": m,
                "threshold": calibrate_threshold(np.asarray(v), config["target_fpr"]),
            }
            for (f, m), v in scores.items()
        ],
        "target_fpr": config["target_fpr"],
        "tie_rule": "strict_greater_than",
        "scope": "family_known_research_calibration",
        "evaluation_truth_opened": False,
    }
    _seal(root, "calibration-seal.json", result)
    return result


def score(root: Path, plan: dict) -> dict:
    seal = _verified_predictions(root, plan)
    if "attribute" in plan["config"]:
        return attribute_evaluation.score(root, plan, seal)
    calibration = _read_seal(root, "calibration-seal.json")
    store.verify(root, [calibration["prediction_seal"]])
    if calibration["prediction_seal"] != store.reference(root / "predict-seal.json", root):
        raise ValueError("Calibration prediction seal differs")
    if (root / "report.json.anchor.json").exists():
        report = _read_seal(root, "report.json")
        store.verify(
            root, [report[k] for k in ("plan", "prediction_seal", "calibration_seal", "metrics")]
        )
        if report["calibration_seal"] != store.reference(root / "calibration-seal.json", root):
            raise ValueError("Report calibration reference differs")
        if "group_uncertainty" in plan["config"]:
            from .group_uncertainty import verify_report

            verify_report(root, plan, report)
        return report
    thresholds = {(r["family"], r["method"]): r["threshold"] for r in calibration["thresholds"]}
    rows = []
    for record in seal["records"]:
        episode = next(e for e in plan["episodes"] if e["id"] == record["episode"])
        if episode["split"] != "evaluation":
            continue
        truth = store.verified_json(root, episode["leaves"][3])
        predictions = store.verified_json(root, record["prediction"])
        for method, values in predictions["scores"].items():
            values, labels, rare = groups.membership_inputs(plan, truth, values)
            rows.append(
                {
                    "fold": episode["fold"],
                    "family": record["family"],
                    "method": method,
                    **membership_metrics(
                        values,
                        labels,
                        thresholds[record["family"], method],
                        rare,
                    ),
                }
            )
    metric_ref = _save(root, "evaluation-metrics.json", rows)
    summaries = []
    config = plan["config"]
    for family in config["generator"]["outputs"]:
        baseline = [r for r in rows if r["family"] == family and r["method"] == config["baseline"]]
        for method in config["attack"]["outputs"]:
            values = [r for r in rows if r["family"] == family and r["method"] == method]
            summaries.append(
                {
                    "family": family,
                    "method": method,
                    **{
                        f"mean_{k}": float(np.mean([r[k] for r in values]))
                        for k in ("auc", "tpr", "fpr")
                    },
                    "paired_auc_minus_baseline": [
                        r["auc"] - b["auc"] for r, b in zip(values, baseline, strict=True)
                    ],
                    "interval": None,
                    "interval_reason": "record_partitions_not_independent_populations",
                }
            )
    report = {
        "plan": store.read_json(root / "plan.anchor.json"),
        "prediction_seal": store.reference(root / "predict-seal.json", root),
        "calibration_seal": store.reference(root / "calibration-seal.json", root),
        "metrics": metric_ref,
        "summaries": summaries,
        "fit_selected": calibration["fit_selected"],
        "baseline": config["baseline"],
        "episode_count": len(seal["records"]),
        "method_count": len(config["attack"]["outputs"]),
        "unique_evaluation_query_source_records": sum(
            len(e["query_ids"]) for e in plan["episodes"] if e["split"] == "evaluation"
        ),
        "used_disjoint_source_records": sum(len(e["source_ids"]) for e in plan["episodes"]),
        "physical_people_identity_verified": False,
        "independent_population_draws": False,
        "formal_privacy_guarantee": None,
        "OS_isolation": plan["isolation"] == isolation.SCOPE,
        "official_score": False,
        "external_submission": False,
    }
    if config["schema_version"] in group_protocol.CONFIG_VERSIONS:
        report["group_evaluation"] = group_protocol.report_metadata(root, plan)
    elif "group" in config:
        report["group_evaluation"] = {
            "unit": plan["membership_unit"], "policy": config["group"],
            "identity_scope": plan["custody"]["group_identity_scope"],
            "used_disjoint_groups": sum(len(e["source_groups"]) for e in plan["episodes"]),
            "unique_evaluation_query_groups": 2 * config["member_count"]
            * config["fold_counts"]["evaluation"],
        }
    if "group_uncertainty" in config:
        from .group_uncertainty import evaluate_report

        report["group_uncertainty"] = evaluate_report(root, plan, seal, calibration)
    if report["OS_isolation"]:
        report["isolation_scope"] = "generate_predict_workers_parent_loader_evaluator_trusted"
    _seal(root, "report.json", report)
    return report


def run(
    config: dict,
    output: Path,
    *,
    until: str = "score",
    registry: Registry | None = None,
    anchor: str | None = None,
) -> dict:
    """Run through a requested stage; preserve validated task receipts on resume."""
    if until not in STAGES:
        raise ValueError("Unknown requested stage")
    registry, root = registry or default_registry(), Path(output).resolve()
    config = copy.deepcopy(config)
    root.parent.mkdir(parents=True, exist_ok=True)
    resources = admission(root)
    for key in THREAD_VARIABLES:
        os.environ[key] = "1"
    started = time.perf_counter()
    previous_status = set(root.glob("execution_status/*.json"))
    with threadpool_limits(limits=1), execution.exclusive_run(root):
        plan = prepare(root, config, registry, anchor)
        value = plan
        if until != "prepare":
            generated = _stage(root, "generate", plan, registry, None)
            value = generated
            if until != "generate":
                value = _stage(root, "predict", plan, registry, generated)
                if until not in {"generate", "predict"}:
                    value = calibrate(root, plan)
                    if until == "score":
                        value = score(root, plan)
    # Mutable invocation status is separate from immutable scientific artifacts.
    execution_refs = [
        store.reference(p, root)
        for p in sorted(set(root.glob("execution_status/*.json")) - previous_status)
    ]
    if config.get("execution", {}).get("backend") == "process":
        resources["effective_workers"] = max(
            (store.verified_json(root, r)["peak_concurrent_workers"] for r in execution_refs),
            default=0,
        )
        resources["memory_scope"] = "measured_process_RSS_estimate_with_live_reserve_guard"
    invocation = {
        "stage": until,
        "resources": resources,
        "wall_seconds": time.perf_counter() - started,
        "peak_rss_mib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024,
        "plan_sha256": store.reference(root / "plan.lock.json", root)["sha256"],
        "execution_status": execution_refs,
    }
    receipt = root / "invocations" / f"{time.time_ns()}.json"
    store.publish_json(receipt, invocation)
    return {"stage": until, "plan_sha256": invocation["plan_sha256"], "result": value}


def describe_membership_support_v2(
    metrics: dict, *, identity: dict, grouped: bool, record_count: int | None,
    query_ids: list[str] | None, query_scope: str, source_ref: dict | None,
) -> dict:
    """Opt-in descriptor of a computed role leaf; does not open or score a run."""
    from .metric_support import MetricSupportError, describe_membership_leaf

    if type(grouped) is not bool:
        raise MetricSupportError("invalid_flag", "grouped")
    return describe_membership_leaf(
        metrics, identity=identity, unit="group" if grouped else "record",
        record_count=record_count, query_ids=query_ids, query_scope=query_scope,
        source_ref=source_ref,
    )


def describe_fold_aggregation_v2(
    leaves: list[dict], *, metric: str, observed_value: float | None,
    summary_source_ref: dict | None,
) -> dict:
    """Describe the existing equal-fold summary without recalculating its value."""
    from .metric_support import describe_aggregation

    return describe_aggregation(
        leaves, metric=metric, observed_value=observed_value, policy="equal_fold",
        summary_source_ref=summary_source_ref,
    )


def describe_calibration_support_v2(leaves: list[dict]) -> dict:
    """Describe existing score-pool weights; thresholds and selection stay intact."""
    from .metric_support import describe_calibration_pool

    return describe_calibration_pool(leaves)


def verify_runtime_v2(
    root: Path, reference: dict, *, check_loaded: bool = False
) -> dict:
    """Explicit v2 snapshot verification; never enter or migrate a v1 run."""
    from .runtime_manifest import RuntimeManifest, verify_loaded_runtime, verify_runtime_manifest

    manifest = RuntimeManifest.read(root, reference)
    if check_loaded:
        return verify_loaded_runtime(manifest, root)
    return verify_runtime_manifest(manifest, root)


def capture_runtime_v2(root: Path, reference: dict, destination: Path) -> dict:
    """Explicit declared capture into a new root, separate from prepare/source_contract."""
    from .runtime_manifest import RuntimeManifest, capture_runtime_manifest

    manifest = RuntimeManifest.read(root, reference)
    return capture_runtime_manifest(manifest, root, destination)
