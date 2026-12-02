"""One visible-input task per fresh process; JSON output includes measured resources."""

from __future__ import annotations

import argparse
import importlib
import importlib.util
import resource
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

from . import artifacts as store
from .contracts import AttributeTask, TableSchema


def compute(payload: dict, function) -> dict:
    schema = TableSchema.from_dict(payload["schema"])
    background = pd.DataFrame(payload["background"], columns=schema.columns)
    if payload["stage"] == "generate":
        outputs, metadata = function(
            pd.DataFrame(payload["member"], columns=schema.columns), background,
            schema, payload["seed"], payload["params"],
        )
        outputs = {k: v.to_dict("records") for k, v in outputs.items()}
    else:
        task = AttributeTask.from_dict(payload["attribute"]) if "attribute" in payload else None
        query_schema = task.query_schema(schema) if task else schema
        arguments = (
            pd.DataFrame(payload["release"], columns=schema.columns), background,
            pd.DataFrame(payload["query"], columns=query_schema.columns), schema,
        )
        if task:
            arguments += (task,)
        outputs, metadata = function(*arguments, payload["params"])
        outputs = {k: np.asarray(v, dtype=object if task else None).tolist()
                   for k, v in outputs.items()}
    return {"outputs": outputs, "output_order": list(outputs), "metadata": metadata}


def resolve_function(spec: dict):
    name = "_shadow_zoo_external_adapter" if spec["module"] == "__main__" else spec["module"]
    if "." in name:
        importlib.import_module(name.rpartition(".")[0])
    module_spec = importlib.util.spec_from_file_location(name, spec["file"])
    if module_spec is None or module_spec.loader is None:
        raise ValueError("Worker adapter source cannot be loaded")
    module = importlib.util.module_from_spec(module_spec)
    # Use the declared module name so relative imports keep their package context.
    sys.modules[name] = module
    module_spec.loader.exec_module(module)
    function = module
    for part in spec["qualname"].split("."):
        function = getattr(function, part)
    return function


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    payload = store.read_json(args.input)
    function = resolve_function(payload["adapter"])
    started, cpu = time.perf_counter(), time.process_time()
    with threadpool_limits(limits=1):
        if payload.get("operation") == "cross_evaluation":
            result = {"value": function(payload["task"], Path(payload["root"]), payload["stage"])}
        else:
            result = compute(payload, function)
    result["resources"] = {
        "wall_seconds": time.perf_counter() - started,
        "cpu_seconds": time.process_time() - cpu,
        "peak_rss_mib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024,
        "rss_scope": "fresh_process_peak_including_imports",
        "threads_per_worker": 1,
    }
    store.publish_json(args.output, result)


if __name__ == "__main__":
    main()
