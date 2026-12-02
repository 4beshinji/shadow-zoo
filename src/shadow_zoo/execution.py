"""Measured fresh-process admission with a live memory reserve and deterministic receipts."""

from __future__ import annotations

import contextlib
import fcntl
import math
import os
import shutil
import subprocess
import sys
import time
import uuid
from pathlib import Path

from . import artifacts as store
from . import isolation

THREAD_VARIABLES = (
    "OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS",
    "VECLIB_MAXIMUM_THREADS", "BLIS_NUM_THREADS",
)


def validate(spec: dict) -> None:
    if (
        not isinstance(spec, dict)
        or set(spec) - {"backend", "max_workers", "memory_reserve_gib", "rss_safety_factor",
                        "isolation"}
        or not {"backend", "max_workers", "memory_reserve_gib", "rss_safety_factor"} <= set(spec)
        or spec.get("isolation", "none") not in {"none", "bubblewrap"}
        or spec.get("isolation") == "bubblewrap" and spec["backend"] != "process"
        or spec["backend"] not in {"serial", "process"}
        or type(spec["max_workers"]) is not int or not 1 <= spec["max_workers"] <= 30
        or isinstance(spec["memory_reserve_gib"], bool)
        or not isinstance(spec["memory_reserve_gib"], (int, float))
        or not math.isfinite(spec["memory_reserve_gib"]) or spec["memory_reserve_gib"] < 8
        or isinstance(spec["rss_safety_factor"], bool)
        or not isinstance(spec["rss_safety_factor"], (int, float))
        or not math.isfinite(spec["rss_safety_factor"]) or spec["rss_safety_factor"] < 1.5
    ):
        raise ValueError(
            "Execution requires CPU workers 1..30, reserve >=8 GiB and RSS factor >=1.5"
        )


def available_memory_mib() -> float:
    for line in Path("/proc/meminfo").read_text().splitlines():
        if line.startswith("MemAvailable:"):
            return int(line.split()[1]) / 1024
    raise RuntimeError("Resource admission requires Linux MemAvailable")


def worker_capacity(spec: dict, peak_rss_mib: float, task_count: int, available_mib: float) -> int:
    if not math.isfinite(peak_rss_mib) or peak_rss_mib <= 0:
        raise ValueError("Worker RSS estimate must be positive and finite")
    budget = available_mib - spec["memory_reserve_gib"] * 1024
    memory_workers = max(0, math.floor(budget / (peak_rss_mib * spec["rss_safety_factor"])))
    return min(spec["max_workers"], os.cpu_count() or 1, task_count, memory_workers)


@contextlib.contextmanager
def exclusive_run(root: Path):
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    root.chmod(0o700)
    with (root / ".execution.lock").open("a") as handle:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise RuntimeError("Another invocation owns this run") from None
        try:
            yield
        finally:
            fcntl.flock(handle, fcntl.LOCK_UN)


def process_tasks(jobs: list[dict], root: Path, spec: dict, payload_for, publish):
    """Pilot the largest input, then publish completed tasks and retain ordered results."""
    validate(spec)
    if not jobs:
        return
    pending = sorted(jobs, key=lambda job: (-job["weight"], job["index"]))
    active, profiles = {}, []
    peak, effective, peak_concurrency = None, 1, 0
    identifier = f"{time.time_ns()}-{uuid.uuid4().hex}"
    scratch = root / "worker_io" / identifier
    scratch.mkdir(parents=True, mode=0o700)
    status = {"stage": jobs[0]["key"]["stage"], "requested_workers": spec["max_workers"],
              "threads_per_worker": 1, "reserve_gib": spec["memory_reserve_gib"],
              "rss_safety_factor": spec["rss_safety_factor"],
              "pilot": "largest_visible_input_bytes",
              "profile_scope": "measured_process_RSS_estimate_with_live_reserve_guard",
              "effective_workers": 1, "peak_concurrent_workers": 0, "profiles": profiles}
    error = None
    try:
        while pending or active:
            available = available_memory_mib()
            status["minimum_observed_available_mib"] = min(
                status.get("minimum_observed_available_mib", available), available
            )
            if available < spec["memory_reserve_gib"] * 1024:
                raise RuntimeError("Live memory reserve breached; workers stopped before sealing")
            if peak is not None:
                # Reserve a full estimated RSS for each active worker, including startup growth.
                additional = worker_capacity(
                    spec, peak, len(pending),
                    available - len(active) * peak * spec["rss_safety_factor"],
                )
                effective = min(spec["max_workers"], os.cpu_count() or 1,
                                len(active) + additional)
            while pending and len(active) < effective:
                current_available = available_memory_mib()
                if peak is not None and worker_capacity(
                    spec, peak, 1,
                    current_available - len(active) * peak * spec["rss_safety_factor"],
                ) == 0:
                    break
                if peak is None and current_available < spec["memory_reserve_gib"] * 1024 + 512:
                    raise RuntimeError("Insufficient headroom for fresh-process resource pilot")
                if peak is None and active:
                    break
                job = pending.pop(0)
                directory = scratch / str(job["index"])
                directory.mkdir(mode=0o700)
                payload = payload_for(job)
                adapter = payload["adapter"]
                if "<locals>" in adapter["qualname"]:
                    raise ValueError("Process backend requires importable adapter functions")
                result_directory = directory / "result"
                result_directory.mkdir(mode=0o700)
                input_path = directory / "input.json"
                output_path = result_directory / "output.json"
                store.publish_json(input_path, payload)
                env = {**os.environ, **dict.fromkeys(THREAD_VARIABLES, "1"),
                       "PYTHONDONTWRITEBYTECODE": "1"}
                roots = [str(Path(__file__).parent.parent), str(Path(adapter["file"]).parent)]
                roots.append(str(Path(adapter["file"]).parents[adapter["module"].count(".")]))
                roots += payload.get("helper_roots", [])
                roots += [str(Path(p).parent.parent) for p in payload.get("helper_files", [])
                          if Path(p).name == "__init__.py"]
                env["PYTHONPATH"] = os.pathsep.join(roots)
                env["PYTHONNOUSERSITE"] = "1"
                command = [sys.executable, "-m", "shadow_zoo.worker", "--input", str(input_path),
                           "--output", str(output_path)]
                if spec.get("isolation") == "bubblewrap":
                    command = isolation.command(
                        payload, input_path, result_directory, root, env,
                        [sys.executable, "-m", "shadow_zoo.worker", "--input", "/input/task.json",
                         "--output", "/output/output.json"],
                    )
                log = (directory / "stderr.log").open("wb")
                process = subprocess.Popen(
                    command, env=env, stdin=subprocess.DEVNULL, stdout=log, stderr=log,
                    start_new_session=True,
                )
                active[process.pid] = (process, job, directory, log, time.perf_counter())
                peak_concurrency = max(peak_concurrency, len(active))
                status["effective_workers"] = max(status["effective_workers"], len(active))
                # Re-read before launching each new child; startup memory may change admission.
                if peak is not None:
                    if worker_capacity(spec, peak, 1, available_memory_mib()) == 0:
                        break
                else:
                    break
            if not active and pending:
                raise RuntimeError(
                    "Measured task RSS cannot fit while retaining the memory reserve"
                )
            for pid, (process, job, directory, log, started) in list(active.items()):
                returncode = process.poll()
                if returncode is None:
                    continue
                log.close()
                del active[pid]
                if returncode:
                    raise RuntimeError(
                        f"Worker failed (exit {returncode}); log: {directory / 'stderr.log'}"
                    )
                result = store.read_json(directory / "result/output.json")
                measured = result["resources"]["peak_rss_mib"]
                if not math.isfinite(measured) or measured <= 0:
                    raise ValueError("Invalid worker RSS measurement")
                peak = max(peak or 0, measured)
                result["resources"]["process_wall_seconds"] = time.perf_counter() - started
                result["resources"]["isolation"] = (
                    isolation.SCOPE if spec.get("isolation") == "bubblewrap" else "none"
                )
                profiles.append({"task": job["key"], **result["resources"]})
                publish(job, result)
            if active:
                time.sleep(0.02)
        status["completed"] = True
    except BaseException as exception:
        error = exception
        status["completed"] = False
        status["error_type"] = type(exception).__name__
        raise
    finally:
        for process, _, _, log, _ in active.values():
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()
            log.close()
        status["peak_concurrent_workers"] = peak_concurrency
        status["measured_peak_rss_mib"] = peak
        store.publish_json(root / "execution_status" / f"{identifier}.json", status)
        if error is None:
            shutil.rmtree(scratch)
