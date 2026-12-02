"""Canonical sealed ask/tell stages for the opt-in comparative workflow.

Runner preparation retains its existing per-setting method audit and source guards.
This controller does not create method approvals or replace missing mechanisms.
The v1 facade extraction is owned by D10; its existing controller stays unchanged.
"""

from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_limits

from . import artifacts as store
from . import execution, runner
from .methods.search.policies import Policy

STAGES = {"prepare", "search", "selection", "predict", "confirm"}


def _seal(root: Path, name: str, value: object) -> dict:
    return runner._seal(root, name, value)


def _read(root: Path, name: str) -> tuple[dict, dict]:
    anchor = root / (name + ".anchor.json")
    if not anchor.is_file():
        raise ValueError(f"Required sealed barrier/receipt missing: {name}")
    ref = store.parse_checked_json(store.verified_bytes_once(root, store.reference(anchor, root)))
    ref = store.checked_reference(ref)
    if ref["path"] != name:
        raise ValueError("Sealed reference path differs")
    return store.parse_checked_json(store.verified_bytes_once(root, ref)), ref


def _live_binding(config: dict) -> dict:
    package = Path(__file__).parent
    return {
        "config": config, "environment": runner.environment(),
        "sources": [store.reference(p, package) for p in sorted(package.rglob("*.py"))],
        "effective_workers": 1, "threads_per_worker": 1,
        "budget_unit": "setting_seed_block_disclosure", "memory_reserve_gib": 8,
    }


def _verify_binding(root: Path, config: dict) -> dict:
    binding, ref = _read(root, "search.lock.json")
    if store.fingerprint(binding) != store.fingerprint(_live_binding(config)):
        raise ValueError("Comparison configuration/source/environment changed; use a new run")
    return ref


def _cell_root(root: Path, role: str, cell: dict) -> Path:
    return root / role / cell["sha256"]


def _signature(plan: dict) -> dict:
    return {
        "schema": plan["schema"],
        "episodes": [
            {"id": e["id"], "split": e["split"], "seed": e["seed"],
             "source_ids": e["source_ids"], "query_ids": e["query_ids"],
             "visible_input_hashes": [r["sha256"] for r in e["leaves"][:3]]}
            for e in plan["episodes"]
        ],
    }


def _prepare_all(root: Path, config: dict, development: list[dict],
                 confirmation: list[dict]) -> dict:
    plans, signatures, source_ids = [], {}, {}
    for role, settings in (("development", development), ("confirmation", confirmation)):
        reference = None
        source_ids[role] = set()
        for setting in settings:
            seed_signatures = []
            for cell in setting["cells"]:
                directory = _cell_root(root, role, cell)
                # Never infer audit acceptance from a config flag: the actual
                # runner's prepare validates every concrete tuple and sources.
                plan = runner.run(cell["config"], directory, until="prepare")["result"]
                source_ids[role].update(i for e in plan["episodes"] for i in e["source_ids"])
                seed_signatures.append(_signature(plan))
                plans.append(store.reference(directory / "plan.lock.json", root))
            if reference is None:
                reference = seed_signatures
            elif store.fingerprint(seed_signatures) != store.fingerprint(reference):
                raise ValueError(
                    "Candidate source/query order or visible inputs differ within role"
                )
        signatures[role] = store.fingerprint(reference)
    if source_ids["development"] & source_ids["confirmation"]:
        raise ValueError("Development and confirmation source records overlap")
    return _seal(root, "prepared.json", {
        "search": _verify_binding(root, config), "plans": plans,
        "role_input_signatures": signatures,
        "source_record_disjointness_is_not_population_independence": True,
    })


def _objective_value(report: dict, objective: dict) -> float:
    matches = [s for s in report["summaries"] if s["family"] == objective["family"]
               and s["method"] == objective["method"]]
    if len(matches) != 1:
        raise ValueError("Objective summary is missing or ambiguous")
    score = matches[0][objective["metric"]]
    if type(score) not in (int, float) or not np.isfinite(score) or score < 0:
        raise ValueError("Incomplete/nonfinite objective block; no score substitution")
    return float(score)


def _validate_measurement(root: Path, value: dict, role: str, sid: str,
                          setting: dict, objective: dict) -> None:
    cells = setting["cells"]
    keys = value.get("seed_keys")
    if (not isinstance(keys, list) or any(
        not isinstance(pair, list) or len(pair) != 2
        or any(type(seed) is not int or not 0 <= seed < 2**32 for seed in pair)
        for pair in keys
    )):
        raise ValueError("Seed block requires native uint32 seed key pairs")
    if (set(value) != {"setting_id", "role", "scores", "reports", "seed_keys",
                       "actual_seed_scores", "independent_populations_established"}
            or value["setting_id"] != sid or value["role"] != role
            or value["seed_keys"] != [[c["partition_seed"], c["processing_seed"]] for c in cells]
            or type(value["actual_seed_scores"]) is not int
            or value["actual_seed_scores"] != len(cells)
            or not isinstance(value["scores"], list) or len(value["scores"]) != len(cells)
            or not isinstance(value["reports"], list) or len(value["reports"]) != len(cells)
            or value["independent_populations_established"] is not False):
        raise ValueError("Incomplete/mismatched seed block receipt")
    for cell, score, report_ref in zip(cells, value["scores"], value["reports"], strict=True):
        ref = store.checked_reference(report_ref)
        if ref["path"] != f"{role}/{cell['sha256']}/report.json":
            raise ValueError("Seed block report/cell binding differs")
        report = store.parse_checked_json(store.verified_bytes_once(root, ref))
        if type(score) not in (int, float) or score != _objective_value(report, objective):
            raise ValueError("Seed block score differs from verified report")


def _measure(root: Path, role: str, sid: str, setting: dict, objective: dict) -> tuple:
    name = f"blocks/{role}/{sid}.json"
    if (root / name).exists():
        saved, ref = _read(root, name)
        _validate_measurement(root, saved, role, sid, setting, objective)
        return saved, ref, False
    for cell in setting["cells"]:
        runner.run(cell["config"], _cell_root(root, role, cell), until="predict")
    scores, reports = [], []
    for cell in setting["cells"]:
        directory = _cell_root(root, role, cell)
        report = runner.run(cell["config"], directory, until="score")["result"]
        scores.append(_objective_value(report, objective))
        reports.append(store.reference(directory / "report.json", root))
    value = {"setting_id": sid, "role": role, "scores": scores, "reports": reports,
             "seed_keys": [[c["partition_seed"], c["processing_seed"]]
                           for c in setting["cells"]],
             "actual_seed_scores": len(scores), "independent_populations_established": False}
    _validate_measurement(root, value, role, sid, setting, objective)
    return value, _seal(root, name, value), True


def _recommend(history: list[dict], ids: list[str], direction: str) -> str:
    sign = 1 if direction == "maximize" else -1
    return max(history, key=lambda r: (sign * r["mean"], -ids.index(r["setting_id"])))['setting_id']


def _policies(config: dict) -> tuple[list[dict], dict]:
    specs = config["comparison"]["policies"]
    declared = next((s["id"] for s in specs if s["kind"] == "declared"), None)
    aliases = {s["id"]: declared for s in specs if s["kind"] == "full_enumeration"}
    return [s for s in specs if s["kind"] != "full_enumeration"], aliases


def _selection_names(config: dict) -> list[str]:
    specs, _ = _policies(config)
    return [f"selections/{s['id']}/q-{q:04d}.json" for s in specs
            for q in config["comparison"]["budgets"]]


def _selection_barrier(root: Path, config: dict) -> tuple[dict, dict]:
    search = _verify_binding(root, config)
    barrier, ref = _read(root, "all-selections.json")
    if barrier["search"] != search or [r["path"] for r in barrier["selections"]] != (
        _selection_names(config)
    ):
        raise ValueError("All-policy/all-budget selection barrier differs")
    if barrier["reference_aliases"] != _policies(config)[1]:
        raise ValueError("Reference aliases differ")
    prepared, _ = _read(root, "prepared.json")
    for plan in prepared["plans"]:
        store.verified_bytes_once(root, plan)
    specs, _ = _policies(config)
    expected = [(spec["id"], q) for spec in specs for q in config["comparison"]["budgets"]]
    ids, initial = config["comparison"]["candidate_ids"], config["comparison"]["initial_ids"]
    for selection, (pid, q) in zip(barrier["selections"], expected, strict=True):
        value = store.parse_checked_json(store.verified_bytes_once(root, selection))
        observed = value["observed_setting_ids"]
        if (value["uses_confirmation"] is not False or value["policy_id"] != pid
                or type(value["q"]) is not int or value["q"] != q
                or len(observed) != q or len(set(observed)) != q
                or any(s not in ids for s in observed)
                or value["selected_setting_id"] not in observed
                or value["baseline_setting_id"] != initial[0]
                or value["history"]["path"] != f"trials/{pid}/{q - 1:04d}-observation.json"):
            raise ValueError("Selection policy/budget/history/authority differs")
        store.verified_bytes_once(root, value["history"])
    return barrier, ref


def _predict_confirmation(root: Path, config: dict, confirmation: list[dict]) -> dict:
    barrier, selection_ref = _selection_barrier(root, config)
    ids = config["comparison"]["candidate_ids"]
    required = set()
    for ref in barrier["selections"]:
        s = store.parse_checked_json(store.verified_bytes_once(root, ref))
        required.update((s["selected_setting_id"], s["baseline_setting_id"]))
    predictions = []
    for sid in ids:
        if sid not in required:
            continue
        for cell in confirmation[ids.index(sid)]["cells"]:
            directory = _cell_root(root, "confirmation", cell)
            runner.run(cell["config"], directory, until="predict")
            predictions.append({"setting_id": sid, "cell_sha256": cell["sha256"],
                                "predict_seal": store.reference(
                                    directory / "predict-seal.json", root)})
    return _seal(root, "all-confirmation-predictions.json", {
        "selection_barrier": selection_ref,
        "required_setting_ids": [s for s in ids if s in required],
        "predictions": predictions, "truth_opened_by_comparison": False,
    })


def _score_confirmation(root: Path, config: dict, confirmation: list[dict]) -> dict:
    selections, selection_ref = _selection_barrier(root, config)
    barrier, prediction_ref = _read(root, "all-confirmation-predictions.json")
    if barrier["selection_barrier"] != selection_ref:
        raise ValueError("Confirmation predictions bind a different selection barrier")
    ids = config["comparison"]["candidate_ids"]
    required = set()
    for ref in selections["selections"]:
        value = store.parse_checked_json(store.verified_bytes_once(root, ref))
        required.update((value["selected_setting_id"], value["baseline_setting_id"]))
    if barrier["required_setting_ids"] != [sid for sid in ids if sid in required]:
        raise ValueError("Confirmation roster must cover every sealed selection/baseline")
    expected = [(sid, cell["sha256"]) for sid in ids if sid in required
                for cell in confirmation[ids.index(sid)]["cells"]]
    if [(r["setting_id"], r["cell_sha256"]) for r in barrier["predictions"]] != expected:
        raise ValueError("All confirmation prediction cells must be sealed before scoring")
    for row in barrier["predictions"]:
        store.verified_bytes_once(root, row["predict_seal"])
    # _measure's predict calls can now only replay/verify existing prediction
    # receipts; every required candidate already crossed the global barrier.
    return {sid: _measure(root, "confirmation", sid, confirmation[ids.index(sid)],
                          config["objective"])[0] for sid in ids if sid in required}, prediction_ref


def run_comparison(config: dict, output: Path, development: list[dict],
                   confirmation: list[dict], coordinates: np.ndarray, *, until: str,
                   trial_limit: int | None, anchor: str | None) -> dict:
    if until not in STAGES:
        raise ValueError("Unknown comparative search stage")
    comp, objective = config["comparison"], config["objective"]
    budget = max(comp["budgets"])
    if trial_limit is not None and (
        until != "search" or type(trial_limit) is not int or not 1 <= trial_limit <= budget
    ):
        raise ValueError("Partial trial limit requires search and fits the declared budget")
    root = Path(output).resolve()
    root.parent.mkdir(parents=True, exist_ok=True)
    runner.admission(root)
    with execution.exclusive_run(root), threadpool_limits(limits=1):
        lock = root / "search.lock.json"
        if anchor is not None and (not lock.exists() or store.reference(lock, root)["sha256"]
                                   != anchor):
            raise ValueError("Caller comparison anchor differs")
        lock_ref = _seal(root, "search.lock.json", _live_binding(config))
        prepared = _prepare_all(root, config, development, confirmation)
        content = {"search": lock_ref, "prepared": prepared, "protocol": config["protocol"],
                   "acknowledgement_is_not_identity_authentication": True}
        canonical = json.dumps(content, sort_keys=True, ensure_ascii=False,
                               allow_nan=False, separators=(",", ":")).encode("utf-8")
        commitment = _seal(root, "pre-score-commitment.json", {
            "content": content, "pre_score_commitment": {
                "sha256": hashlib.sha256(canonical).hexdigest(),
                "canonicalization": "UTF-8 sorted-key compact finite JSON, no newline",
            },
        })
        if until == "prepare":
            return {"stage": until, "search_sha256": lock_ref["sha256"]}
        ids, initial = comp["candidate_ids"], comp["initial_ids"]
        specs, aliases = _policies(config)
        all_history = {}
        for spec in specs:
            policy = Policy(ids, coordinates, initial, spec, config["optimizer"],
                            objective["direction"], comp["seed_block_id"])
            state_ref = _seal(root, f"policies/{spec['id']}.json", policy.state())
            history, previous = [], commitment
            for step in range(trial_limit or budget):
                prefix = f"trials/{spec['id']}/{step:04d}"
                if (root / (prefix + "-failure.json")).exists():
                    raise ValueError("A failed attempt is retained; open an explicitly new run")
                proposal = policy.ask(copy.deepcopy(history))
                # Reject duplicate proposals before any computation or block lookup.
                policy.validate_proposal(history, proposal)
                proposal_ref = _seal(root, prefix + "-proposal.json", {
                    "search": lock_ref, "previous": previous, "policy_state": state_ref,
                    "proposal": proposal, "reserved_disclosure_slot": step + 1,
                })
                sid = proposal["setting_id"]
                try:
                    measured, receipt, computed = _measure(
                        root, "development", sid, development[ids.index(sid)], objective
                    )
                except Exception as error:
                    _seal(root, prefix + "-failure.json", {
                        "proposal": proposal_ref, "phase": "development_observation",
                        "error_type": type(error).__name__, "completed_disclosures": len(history),
                        "disclosure_completed": False, "reserved_slot": step + 1,
                    })
                    raise
                new_history = policy.tell(history, proposal, measured["scores"], receipt)
                value = {"proposal": proposal_ref, "previous": previous,
                         "observation": new_history[-1], "disclosure_cost": 1,
                         "reused_computation": not computed}
                obs_name = prefix + "-observation.json"
                if (root / obs_name).exists():
                    saved, _ = _read(root, obs_name)
                    if type(saved.get("reused_computation")) is not bool:
                        raise ValueError("Observation computation cost metadata differs")
                    value["reused_computation"] = saved["reused_computation"]
                previous = _seal(root, obs_name, value)
                history = new_history
                q = len(history)
                if q in comp["budgets"]:
                    _seal(root, f"selections/{spec['id']}/q-{q:04d}.json", {
                        "policy_id": spec["id"], "q": q, "history": previous,
                        "selected_setting_id": _recommend(history, ids, objective["direction"]),
                        "baseline_setting_id": initial[0], "uses_confirmation": False,
                        "observed_setting_ids": [r["setting_id"] for r in history],
                    })
            all_history[spec["id"]] = history
        result = {
            "stage": "search", "search_sha256": lock_ref["sha256"], "histories": all_history,
            "full_enumeration_references": aliases,
            "full_reference_complete": bool(aliases) and all(
                len(history) == len(ids) for history in all_history.values()
            ),
            "candidate_catalog": [{"setting_id": sid, "parameters": setting["values"]}
                                  for sid, setting in zip(ids, development, strict=True)],
            "disclosure_counts": {p: len(h) for p, h in all_history.items()},
            "policy_observation_status": {
                pid: [{"setting_id": sid, "observed": sid in {r["setting_id"] for r in history},
                       "reason": None if sid in {r["setting_id"] for r in history}
                       else "not_selected_within_declared_disclosure_budget",
                       "next_condition": None if sid in {r["setting_id"] for r in history}
                       else "declare_new_budget_or_separate_reference_with_reviewed_inputs"}
                      for sid in ids] for pid, history in all_history.items()
            },
            "confirmation_does_not_modify_selection": True,
            "scope": "finite_declared_pool_not_population_or_privacy_guarantee",
        }
        _seal(root, f"search-{trial_limit or budget:04d}.json", result)
        if until == "search":
            return result
        selections = [_read(root, name)[1] for name in _selection_names(config)]
        _seal(root, "all-selections.json", {
            "search": lock_ref, "selections": selections, "reference_aliases": aliases,
        })
        if until == "selection":
            return {**result, "stage": until, "selection_barrier": _read(
                root, "all-selections.json")[1]}
        _predict_confirmation(root, config, confirmation)
        if until == "predict":
            return {**result, "stage": until}
        confirmed, predictions = _score_confirmation(root, config, confirmation)
        contrasts = []
        for ref in selections:
            s = store.parse_checked_json(store.verified_bytes_once(root, ref))
            chosen, base = confirmed[s["selected_setting_id"]], confirmed[s["baseline_setting_id"]]
            differences = [a - b for a, b in zip(chosen["scores"], base["scores"], strict=True)]
            contrasts.append({"policy_id": s["policy_id"], "q": s["q"],
                              "selected_setting_id": s["selected_setting_id"],
                              "baseline_setting_id": s["baseline_setting_id"],
                              "selected_scores": chosen["scores"],
                              "baseline_scores": base["scores"],
                              "raw_paired_differences": differences,
                              "raw_mean_difference": float(np.mean(differences)),
                              "oriented_mean_advantage": (1 if objective["direction"] == "maximize"
                                                          else -1) * float(np.mean(differences))})
        report = {**result, "stage": "confirm", "confirmation": confirmed,
                  "confirmation_predictions": predictions, "contrasts": contrasts,
                  "independent_populations_established": False}
        _seal(root, "report.json", report)
        return report
