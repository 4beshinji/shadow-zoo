"""Zoo-original finite policies around the unchanged fixed Matérn/EI kernel.

Only the supplied disclosed history is available to ask/tell. This trusted API is
not an isolation boundary for arbitrary Python code. Full enumeration is the
same declared-order path and is labelled as a reference by the workflow facade.
"""

from __future__ import annotations

import copy

import numpy as np

from ... import artifacts as store

KINDS = {"bo", "random_without_replacement", "declared", "maximin", "full_enumeration"}


class Policy:
    """Reconstructible policy state with one fixed random permutation per run."""

    def __init__(self, ids: list[str], coordinates: np.ndarray, initial: list[str],
                 spec: dict, optimizer: dict, direction: str, seed_block_id: str):
        if (not isinstance(ids, list) or not ids or len(set(ids)) != len(ids)
                or any(not isinstance(s, str) or not s for s in ids)
                or not isinstance(initial, list) or len(initial) < 2
                or len(set(initial)) != len(initial) or any(s not in ids for s in initial)
                or direction not in {"maximize", "minimize"}
                or not isinstance(seed_block_id, str) or not seed_block_id
                or type(spec) is not dict or set(spec) != {"id", "kind", "rng"}
                or spec["kind"] not in KINDS):
            raise ValueError("Invalid explicit policy contract")
        if spec["kind"] == "random_without_replacement":
            rng_spec = spec["rng"]
            if (type(rng_spec) is not dict or set(rng_spec) != {"bit_generator", "seed"}
                    or rng_spec["bit_generator"] != "PCG64"
                    or type(rng_spec["seed"]) is not int
                    or not 0 <= rng_spec["seed"] < 2**64):
                raise ValueError("Random policy requires explicit PCG64 seed")
        elif spec["rng"] is not None:
            raise ValueError("Unexpected policy RNG")
        self._ids = tuple(ids)
        self._coordinates = np.array(coordinates, dtype=float, copy=True)
        if (self._coordinates.ndim != 2 or len(self._coordinates) != len(ids)
                or self._coordinates.shape[1] == 0 or not np.isfinite(self._coordinates).all()
                or np.any(self._coordinates < 0) or np.any(self._coordinates > 1)
                or len(np.unique(self._coordinates, axis=0)) != len(ids)):
            raise ValueError("Finite distinct normalized coordinates in [0,1] required")
        self._coordinates.setflags(write=False)
        self._initial = tuple(initial)
        self._spec, self._optimizer = copy.deepcopy(spec), copy.deepcopy(optimizer)
        self._direction, self._block = direction, seed_block_id
        if spec.get("kind") not in KINDS:
            raise ValueError("Unknown comparative policy")
        remaining = [sid for sid in ids if sid not in initial]
        before = after = None
        if spec["kind"] == "random_without_replacement":
            rng = np.random.Generator(np.random.PCG64(spec["rng"]["seed"]))
            before = copy.deepcopy(rng.bit_generator.state)
            remaining = [remaining[int(i)] for i in rng.permutation(len(remaining))]
            after = copy.deepcopy(rng.bit_generator.state)
        self._state = {
            "policy": copy.deepcopy(spec), "candidate_ids": list(ids),
            "initial_ids": list(initial), "remaining_order": remaining,
            "numpy_version": np.__version__, "rng_before": before, "rng_after": after,
            "coordinate_sha256": store.fingerprint(self._coordinates.tolist()),
            "optimizer": copy.deepcopy(optimizer), "direction": direction,
            "seed_block_id": seed_block_id,
        }

    def state(self) -> dict:
        return copy.deepcopy(self._state)

    def _history(self, history: list[dict]) -> list[str]:
        seen = []
        for row in history:
            if set(row) != {"setting_id", "seed_block_id", "scores", "mean", "receipt"}:
                raise ValueError("Unknown disclosed observation fields")
            sid, scores = row["setting_id"], row["scores"]
            if sid not in self._ids or sid in seen or row["seed_block_id"] != self._block:
                raise ValueError("Duplicate/unknown observed setting or seed key")
            if (
                not isinstance(scores, list) or not scores
                or any(type(x) not in (int, float) or not np.isfinite(x) or x < 0 for x in scores)
                or type(row["mean"]) not in (int, float)
                or row["mean"] != float(np.mean(scores))
            ):
                raise ValueError("Nonempty finite score vector and matching mean required")
            store.checked_reference(row["receipt"])
            seen.append(sid)
        if seen[:len(self._initial)] != list(self._initial[:len(seen)]):
            raise ValueError("Common initial IDs/order differ")
        return seen

    def validate_proposal(self, history: list[dict], proposal: dict) -> None:
        seen = self._history(history)
        if (
            set(proposal) - {"setting_id", "strategy", "policy_state_sha256", "posterior"}
            or not {"setting_id", "strategy", "policy_state_sha256"} <= set(proposal)
            or proposal["setting_id"] not in self._ids
            or proposal["setting_id"] in seen
            or proposal["policy_state_sha256"] != store.fingerprint(self._state)
        ):
            raise ValueError("Duplicate/unknown proposal or changed policy state")
        if len(seen) < len(self._initial) and proposal["setting_id"] != self._initial[len(seen)]:
            raise ValueError("Proposal differs from common initial order")

    def ask(self, history: list[dict]) -> dict:
        seen = self._history(history)
        remaining = [sid for sid in self._ids if sid not in seen]
        if not remaining:
            raise ValueError("No undisclosed settings remain")
        kind, extra = self._spec["kind"], {}
        if len(seen) < len(self._initial):
            sid, strategy = self._initial[len(seen)], "initial"
        elif kind == "random_without_replacement":
            sid = next(s for s in self._state["remaining_order"] if s not in seen)
            strategy = kind
        elif kind in {"declared", "full_enumeration"}:
            sid, strategy = remaining[0], "declared"
        elif kind == "maximin":
            used = [self._ids.index(s) for s in seen]
            distances = [float(np.min(np.sum(
                (self._coordinates[self._ids.index(s)] - self._coordinates[used]) ** 2, axis=1
            ))) for s in remaining]
            if not np.isfinite(distances).all():
                raise ValueError("Nonfinite maximin distance")
            sid, strategy = remaining[int(np.argmax(distances))], "maximin"
        else:
            from ...bayesian_search import propose

            # Stable setting ID canonicalization is NEW-entrypoint-only. The
            # legacy propose numerical body, centering and remaining ties remain.
            observations = [
                {"candidate": self._ids.index(row["setting_id"]), "mean": row["mean"]}
                for row in sorted(history, key=lambda r: r["setting_id"])
            ]
            opt = {**self._optimizer,
                   "initial_indices": [self._ids.index(s) for s in self._initial]}
            result = propose(self._coordinates, observations, opt, self._direction)
            sid, strategy = self._ids[result["candidate"]], result["strategy"]
            extra["posterior"] = [
                {"setting_id": self._ids[row["candidate"]],
                 **{k: v for k, v in row.items() if k != "candidate"}}
                for row in result["posterior"]
            ]
        result = {"setting_id": sid, "strategy": strategy,
                  "policy_state_sha256": store.fingerprint(self._state), **extra}
        self.validate_proposal(history, result)
        return result

    def tell(self, history: list[dict], proposal: dict, scores: list[float],
             receipt: dict) -> list[dict]:
        # Seed-vector identity/coverage is verified against all cells/reports by
        # search_execution, not authenticated by this numerical policy API.
        self.validate_proposal(history, proposal)
        if (not isinstance(scores, list) or not scores
                or any(type(x) not in (int, float) or not np.isfinite(x) or x < 0 for x in scores)):
            raise ValueError("A disclosure requires a nonempty finite score vector")
        row = {"setting_id": proposal["setting_id"], "seed_block_id": self._block,
               "scores": copy.deepcopy(scores), "mean": float(np.mean(scores)),
               "receipt": store.checked_reference(receipt)}
        result = [*copy.deepcopy(history), row]
        self._history(result)
        return result
