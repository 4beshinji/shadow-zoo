"""Opt-in generator-study seed roles; legacy RNG paths do not import this module.

This is a Zoo-original scheduling utility, specified by O05-W01. Owner-side
identifiers and material contracts stay in a private lock. A seed alone does
not establish that paired computations consumed the same random material.
"""

from __future__ import annotations

import hashlib
import json
import os
import stat
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path

VERSION = "zoo-study-seeds-v1"
SETTING_VERSION = "zoo-study-setting-v1"
STAGES = ("draw", "fit", "preprocess", "sample", "attack", "bootstrap")
MAX_ROOT = 2**64 - 1
MAX_SEED = 2**32 - 1
Identifier = int | str


def _json(value: object) -> str:
    return json.dumps(value, ensure_ascii=True, separators=(",", ":"), sort_keys=True)


def _identifier(value: Identifier) -> list[str]:
    if type(value) is int:
        return ["int", str(value)]
    if type(value) is str and value:
        return ["str", value]
    raise ValueError("Identifiers must be nonempty strings or integers, excluding bool")


def _unsigned(value: int, name: str, maximum: int = MAX_ROOT) -> None:
    if type(value) is not int or not 0 <= value <= maximum:
        raise ValueError(f"{name} must be an integer in [0, {maximum}], excluding bool")


def _text(value: str, name: str) -> None:
    if type(value) is not str or not value:
        raise ValueError(f"{name} must be a nonempty string")


def _sha256(value: str | None) -> None:
    if value is not None and (
        type(value) is not str
        or len(value) != 64
        or any(c not in "0123456789abcdef" for c in value)
    ):
        raise ValueError("material_sha256 must be a lowercase SHA-256 hex digest or None")


@dataclass(frozen=True)
class SeedKey:
    """Full typed role: no stage silently discards either replica coordinate.

    For a fit reused across samples, request a single fit task with an explicitly
    fixed sample_replica (usually zero). Setting keys must bind all relevant
    schema/order and random-material semantics; ``bind_setting`` provides this.
    """

    root: int
    population: Identifier
    draw: Identifier
    setting: Identifier
    fit_replica: int
    sample_replica: int
    stage: str

    def __post_init__(self) -> None:
        _unsigned(self.root, "root")
        for value in (self.population, self.draw, self.setting):
            _identifier(value)
        _unsigned(self.fit_replica, "fit_replica")
        _unsigned(self.sample_replica, "sample_replica")
        if type(self.stage) is not str or self.stage not in STAGES:
            raise ValueError(f"Unknown seed stage; expected one of {STAGES}")

    def canonical_tuple(self) -> list:
        """Versioned, typed JSON array in the specified seven-coordinate order."""
        return [VERSION, *[_identifier(getattr(self, field)) for field in (
            "root", "population", "draw", "setting", "fit_replica", "sample_replica", "stage"
        )]]


def derive_seed(key: SeedKey) -> int:
    """First four SHA-256 bytes, big endian, as an unsigned 32-bit RNG seed.

    Distinct namespaces can collide in this finite integer range. SeedLock
    checks every registered fixture/run; there is no global uniqueness claim.
    """
    if not isinstance(key, SeedKey):
        raise ValueError("derive_seed requires SeedKey")
    digest = hashlib.sha256(_json(key.canonical_tuple()).encode("ascii")).digest()
    return int.from_bytes(digest[:4], "big")


def bind_setting(
    setting: Identifier, *, columns: Sequence[str], material_contract: str
) -> str:
    """Bind ordered columns and explicit algorithm/dtype/shape/consumption spec.

    The contract is an owner-declared revision or content hash, not inferred
    from a seed or a dataset. Include preprocessing and backend differences
    when they affect the intended random-material interpretation.
    """
    _identifier(setting)
    _text(material_contract, "material_contract")
    if not isinstance(columns, Sequence) or isinstance(columns, (str, bytes)):
        raise ValueError("columns must be an ordered iterable of unique column names")
    columns = tuple(columns)
    if not columns or any(type(c) is not str or not c for c in columns):
        raise ValueError("columns must contain nonempty strings")
    if len(set(columns)) != len(columns):
        raise ValueError("columns must be unique")
    value = [SETTING_VERSION, _identifier(setting), list(columns), material_contract]
    return f"{SETTING_VERSION}:{hashlib.sha256(_json(value).encode('ascii')).hexdigest()}"


@dataclass(frozen=True)
class SeedTask:
    """Private task metadata; paired tasks explicitly share one key and contract.

    material_sha256, when supplied, hashes actual material bytes under the
    declared dtype/shape/order contract. Absent hashes leave material equality
    unverified. The private pair ID never contributes to a seed.
    """

    task_id: str
    key: SeedKey
    material_contract: str
    pair_id: str | None = None
    material_sha256: str | None = None

    def __post_init__(self) -> None:
        _text(self.task_id, "task_id")
        if not isinstance(self.key, SeedKey):
            raise ValueError("SeedTask requires SeedKey")
        _text(self.material_contract, "material_contract")
        if self.pair_id is not None:
            _text(self.pair_id, "pair_id")
        _sha256(self.material_sha256)


class SeedLock:
    """Validated owner-side batch, independent of task order or worker count."""

    def __init__(self, tasks: Iterable[SeedTask]) -> None:
        tasks = tuple(tasks)
        if not tasks or any(not isinstance(t, SeedTask) for t in tasks):
            raise ValueError("SeedLock requires nonempty SeedTask entries")
        if len({t.task_id for t in tasks}) != len(tasks):
            raise ValueError("Duplicate task ID")
        self._tasks = tuple(sorted(tasks, key=lambda t: t.task_id))
        self._seeds: dict[str, int] = {}
        namespaces: dict[int, str] = {}
        contracts: dict[str, str] = {}
        pairs: dict[str, list[SeedTask]] = {}
        for task in self._tasks:
            namespace = _json(task.key.canonical_tuple())
            seed = derive_seed(task.key)
            _unsigned(seed, "derived seed", MAX_SEED)
            if seed in namespaces and namespaces[seed] != namespace:
                raise ValueError("Seed collision between distinct namespaces; redesign batch keys")
            if namespace in contracts and contracts[namespace] != task.material_contract:
                raise ValueError("A shared seed role has different material contracts")
            namespaces[seed] = namespace
            contracts[namespace] = task.material_contract
            self._seeds[task.task_id] = seed
            if task.pair_id is not None:
                pairs.setdefault(task.pair_id, []).append(task)
        for pair in pairs.values():
            if len(pair) != 2:
                raise ValueError("Each replacement pair must contain exactly two tasks")
            left, right = pair
            if left.key != right.key or left.material_contract != right.material_contract:
                raise ValueError("Replacement pair must share seed role and material contract")
            if left.material_sha256 != right.material_sha256:
                raise ValueError("Replacement pair material hashes differ or only one is recorded")

    def seed(self, task_id: str) -> int:
        """Owner lookup; only the returned integer should enter method calls."""
        return self._seeds[task_id]

    def callable_kwargs(self, task_id: str) -> dict[str, int]:
        """Project to the sole method-visible field, without owner IDs or locks."""
        return {"seed": self.seed(task_id)}

    def as_private_dict(self) -> dict:
        """Canonical lock payload; this contains private IDs and is not an export."""
        return {"schema_version": VERSION, "visibility": "private", "tasks": [
            {"task_id": t.task_id, "tuple": t.key.canonical_tuple(),
             "seed": self.seed(t.task_id), "material_contract": t.material_contract,
             "pair_id": t.pair_id, "material_sha256": t.material_sha256}
            for t in self._tasks
        ]}

    def write_private(self, path: str | Path) -> None:
        """Create a mode-0600 lock exclusively; never overwrite an existing run."""
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w", encoding="ascii") as handle:
            handle.write(_json(self.as_private_dict()) + "\n")

    @classmethod
    def read_private(cls, path: str | Path) -> SeedLock:
        """Strict reload: check permissions, version, tuple, seed and pair bindings.

        This validates internal consistency. Authenticity still requires the
        runner's independent trusted hash anchor, just as other private locks.
        """
        path = Path(path)
        if stat.S_IMODE(path.stat().st_mode) & 0o077:
            raise ValueError("Seed lock permissions must exclude group and other access")

        def unique_object(pairs: list[tuple[str, object]]) -> dict:
            if len({key for key, _ in pairs}) != len(pairs):
                raise ValueError("Duplicate JSON object field")
            return dict(pairs)

        value = json.loads(path.read_text(encoding="ascii"), object_pairs_hook=unique_object)
        try:
            tasks = []
            for entry in value["tasks"]:
                raw = entry["tuple"]
                if len(raw) != 8 or raw[0] != VERSION:
                    raise ValueError("Seed tuple version or size differs")
                decoded = []
                for tag, item in raw[1:]:
                    if type(item) is not str:
                        raise ValueError("Typed tuple values must be strings")
                    if tag == "int":
                        decoded.append(int(item))
                    elif tag == "str":
                        decoded.append(item)
                    else:
                        raise ValueError("Unknown tuple type tag")
                tasks.append(SeedTask(
                    entry["task_id"], SeedKey(*decoded), entry["material_contract"],
                    entry["pair_id"], entry["material_sha256"],
                ))
            result = cls(tasks)
            if _json(result.as_private_dict()) != _json(value):
                raise ValueError("Private seed lock fields, order, types or derived seeds differ")
            return result
        except (KeyError, TypeError, OverflowError) as error:
            raise ValueError("Malformed private seed lock") from error
