"""Pure observed-tree sampling for the Zoo-original M09 hierarchy specification.

H is a hierarchical-bootstrap estimator adaptation; this is not the author's
pipeline reproduction. C/FH/FP, matched-roster coupling, keyed streams and exact
finite expansion follow ``group_uncertainty_protocol.md`` and M09-W02 interfaces.
IDs describe supplied trees; this module cannot authenticate independence.
"""

from __future__ import annotations

import copy
import hashlib
import json
import math
from dataclasses import dataclass
from fractions import Fraction

import numpy as np

LEVELS = ("facility", "household", "person", "record")
SCHEMES = ("C", "H", "FH", "FP")
SEED_DERIVATION_SPEC = "sha256-canonical-json-pcg64-parent-copy-v1"


class ResourceLimitError(RuntimeError):
    """Sampling traversal or complete index expansion exceeds its declared budget."""


def _canonical(value: object) -> bytes:
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
    ).encode("utf-8")


def transcript_digest(value: object) -> str:
    """SHA256 of canonical UTF8 JSON; implementation bytes are a caller concern."""
    return hashlib.sha256(_canonical(value)).hexdigest()


def _strings(values: object, name: str, *, unique: bool = False) -> list[str]:
    if type(values) is not list or not values:
        raise ValueError(f"{name} must be a nonempty list")
    if any(type(x) is not str or not x.strip() for x in values):
        raise ValueError(f"{name} requires native nonblank strings")
    if unique and len(set(values)) != len(values):
        raise ValueError(f"{name} must be distinct")
    return values


def tree_rows(levels: dict[str, list[str]]) -> list[dict]:
    """Validate an aligned single-parent hierarchy, retaining original row order."""
    if type(levels) is not dict or set(levels) != set(LEVELS):
        raise ValueError("levels must have exactly facility, household, person, record")
    columns = [_strings(levels[k], k, unique=k == "record") for k in LEVELS]
    if len({len(column) for column in columns}) != 1:
        raise ValueError("Hierarchy columns must be aligned")
    rows = [dict(zip(LEVELS, values, strict=True)) for values in zip(*columns, strict=True)]
    _parents(rows)
    return rows


def _parents(rows: list[dict]) -> None:
    parents: dict[tuple[str, str], tuple[str, ...]] = {}
    for row in rows:
        for i, level in enumerate(LEVELS[1:], 1):
            key = (level, row[level])
            ancestor = tuple(row[k] for k in LEVELS[:i])
            if key in parents and parents[key] != ancestor:
                raise ValueError(f"Conflicting parent for {level} ID {row[level]!r}")
            parents[key] = ancestor


def _rows(rows: object) -> list[dict]:
    if type(rows) is not list or not rows:
        raise ValueError("A nonempty row list is required")
    if any(type(row) is not dict or set(row) != set(LEVELS) for row in rows):
        raise ValueError("Every tree row must contain exactly the four hierarchy levels")
    return tree_rows({level: [row[level] for row in rows] for level in LEVELS})


def _pair_rows(evaluation_rows: list[dict], calibration_rows: list[dict] | None):
    left = _rows(evaluation_rows)
    right = None if calibration_rows is None else _rows(calibration_rows)
    if right is not None:
        _parents(left + right)
    return left, right


def categorical_coupling(
    left: list[str], right: list[str]
) -> list[tuple[str, str, Fraction]]:
    """Exact common-ID mass followed by product residual, with uniform marginals."""
    left = sorted(_strings(left, "left roster", unique=True))
    right = sorted(_strings(right, "right roster", unique=True))
    p, q = Fraction(1, len(left)), Fraction(1, len(right))
    common = set(left) & set(right)
    c = min(p, q)
    alpha = len(common) * c
    result = [(x, x, c) for x in sorted(common)]
    if alpha < 1:
        for x in left:
            residual_left = p - (c if x in common else 0)
            for y in right:
                residual_right = q - (c if y in common else 0)
                mass = residual_left * residual_right / (1 - alpha)
                if mass:
                    result.append((x, y, mass))
    return result


class _Tree:
    def __init__(self, rows: list[dict]):
        self.rows = rows
        self.facilities = sorted({row["facility"] for row in rows})
        self.children: dict[tuple[str, str], list[str]] = {}
        self.person_household: dict[str, str] = {}
        self.record_index: dict[str, int] = {}
        children: dict[tuple[str, str], set[str]] = {}
        for index, row in enumerate(rows):
            for parent, child in zip(LEVELS[:-1], LEVELS[1:], strict=True):
                children.setdefault((child, row[parent]), set()).add(row[child])
            children.setdefault(("facility_person", row["facility"]), set()).add(row["person"])
            self.person_household[row["person"]] = row["household"]
            self.record_index[row["record"]] = index
        self.children = {key: sorted(value) for key, value in children.items()}

    def roster(self, level: str, parent: str | None, scheme: str) -> list[str]:
        if level == "facility":
            return self.facilities
        key = "facility_person" if scheme == "FP" and level == "person" else level
        return self.children[(key, parent)]

    def retain(self, level: str, origin: str, path: list, facility_path: list) -> list[dict]:
        # Retained children bind native IDs across roles, even when roster
        # positions differ. Sampled ancestor positions still distinguish copies.
        if level == "person":
            result = []
            for record in self.children[("record", origin)]:
                index = self.record_index[record]
                result.append({
                    "source_index": index,
                    "copy_path": path + ["record", record],
                    "facility_copy": list(facility_path),
                    "person_copy": list(path),
                    "origin": dict(self.rows[index]),
                })
            return result
        child_level = "household" if level == "facility" else "person"
        result = []
        for child in self.children[(child_level, origin)]:
            result.extend(self.retain(
                child_level, child, path + [child_level, child], facility_path
            ))
        return result


def _finalize(value: dict, draw: int) -> dict:
    result = copy.deepcopy(value)
    result["draw"] = draw
    for role in ("evaluation", "calibration"):
        for item in result[role]:
            for field in ("copy_path", "facility_copy", "person_copy"):
                item[field].insert(0, draw)
    for event in result["events"]:
        if "parent_copy_path" in event:
            event["parent_copy_path"].insert(0, draw)
    return result


def identity_transcript(
    evaluation_rows: list[dict], calibration_rows: list[dict] | None = None
) -> dict:
    """Original rows, each exactly once, without a random-number operation."""
    left, right = _pair_rows(evaluation_rows, calibration_rows)
    result = {"evaluation": [], "calibration": [], "events": []}
    for role, rows in (("evaluation", left), ("calibration", right)):
        for index, row in enumerate(rows or []):
            facility = ["identity", "facility", row["facility"]]
            person = facility + ["household", row["household"], "person", row["person"]]
            result[role].append({
                "source_index": index,
                "copy_path": person + ["record", row["record"]],
                "facility_copy": facility,
                "person_copy": person,
                "origin": dict(row),
            })
    return _finalize(result, -1)


@dataclass
class _Outcome:
    evaluation: list[dict]
    calibration: list[dict]
    events: list[dict]
    mass: Fraction = Fraction(1)


class _Budget:
    def __init__(self, limit: int):
        self.limit = limit
        self.work = 0

    def tick(self, amount: int = 1) -> None:
        self.work += amount
        if self.work > self.limit:
            raise ResourceLimitError("Hierarchy traversal exceeds max_index_cells budget")

    def cells(self, count: int) -> None:
        if count > self.limit:
            raise ResourceLimitError("Complete transcript indices exceed max_index_cells budget")


def _stream(seed: int, draw: int, path: list, level: str, domain: str):
    payload = {
        "master_seed": seed, "draw": draw, "parent_copy_path": path,
        "level": level, "role_domain": domain,
    }
    integer = int.from_bytes(hashlib.sha256(_canonical(payload)).digest(), "big")
    return np.random.Generator(np.random.PCG64(integer))


def _randbelow(rng: np.random.Generator, stop: int) -> int:
    """Exact integer categorical sampling, including denominators beyond uint64."""
    bits = (stop - 1).bit_length()
    if bits == 0:
        return 0
    while True:
        candidate = 0
        for _ in range((bits + 63) // 64):
            candidate = (candidate << 64) | int(rng.bit_generator.random_raw())
        candidate &= (1 << bits) - 1
        if candidate < stop:
            return candidate


class _Sampler:
    def __init__(self, left, right, scheme, mode, seed, draw, budget):
        self.left, self.right = left, right
        self.scheme, self.mode, self.seed, self.draw = scheme, mode, seed, draw
        self.budget = budget

    def combine(self, left: list[_Outcome], right: list[_Outcome]) -> list[_Outcome]:
        result = []
        cells = 0
        for a in left:
            for b in right:
                self.budget.tick()
                mass = a.mass * b.mass
                if self.mode == "exhaustive" and mass.denominator > self.budget.limit:
                    raise ResourceLimitError(
                        "Exact probability expansion exceeds allocation budget"
                    )
                item = _Outcome(
                    a.evaluation + b.evaluation, a.calibration + b.calibration,
                    a.events + b.events, mass,
                )
                cells += len(item.evaluation) + len(item.calibration)
                self.budget.cells(cells)
                result.append(item)
        return result

    def select(self, law: list[tuple], rng) -> list[tuple]:
        if self.mode == "exhaustive":
            return law
        denominator = math.lcm(*(item[-1].denominator for item in law))
        choice = _randbelow(rng, denominator)
        for item in law:
            choice -= item[-1].numerator * (denominator // item[-1].denominator)
            if choice < 0:
                return [item]
        raise AssertionError("Categorical probability mass must equal one")

    def retained(self, level, x, y, path, facility_path):
        left = [] if x is None else self.left.retain(level, x, path, facility_path)
        right = [] if y is None else self.right.retain(level, y, path, facility_path)
        self.budget.tick(len(left) + len(right))
        return [_Outcome(left, right, [])]

    def selected(self, level, x, y, path, facility_path):
        if level == "facility":
            facility_path = path
            if self.scheme == "C":
                return self.retained(level, x, y, path, facility_path)
            child_level = "person" if self.scheme == "FP" else "household"
            return self.children(child_level, x, y, path, facility_path)
        if level == "household" and self.scheme == "H":
            return self.children("person", x, y, path, facility_path)
        return self.retained(level, x, y, path, facility_path)

    def child_path(self, parent_path, domain, level, position, origin, tree):
        if self.scheme == "FP" and level == "person":
            return parent_path + [domain, "household", tree.person_household[origin],
                                  "person", position]
        return parent_path + [domain, level, position]

    def children(self, level, x, y, parent_path, facility_path):
        left = [] if x is None else self.left.roster(level, x, self.scheme)
        right = [] if y is None else self.right.roster(level, y, self.scheme)
        paired = min(len(left), len(right))
        if paired:
            common_count = len(set(left) & set(right))
            residual_left = len(left) - common_count if len(left) >= len(right) else len(left)
            residual_right = len(right) - common_count if len(right) >= len(left) else len(right)
            if len(left) == len(right):
                residual_left = len(left) - common_count
                residual_right = len(right) - common_count
            self.budget.cells(common_count + residual_left * residual_right)
        joint = categorical_coupling(left, right) if paired else []
        result = [_Outcome([], [], [])]
        streams = {}
        for position in range(max(len(left), len(right))):
            if position < paired:
                domain = "shared"
                law = joint
            elif position < len(left):
                domain = "evaluation"
                law = [(origin, None, Fraction(1, len(left))) for origin in left]
            else:
                domain = "calibration"
                law = [(None, origin, Fraction(1, len(right))) for origin in right]
            if self.mode == "random" and domain not in streams:
                streams[domain] = _stream(self.seed, self.draw, parent_path, level, domain)
            alternatives = []
            for a, b, mass in self.select(law, streams.get(domain)):
                self.budget.tick()
                common = a is not None and a == b
                event = {
                    "level": level, "parent_copy_path": list(parent_path),
                    "role_domain": domain, "position": position,
                    "evaluation_origin": a, "calibration_origin": b,
                    "branch": (
                        "common" if common else ("residual" if domain == "shared" else "extra")
                    ),
                    "probability": str(mass),
                }
                if common:
                    path = self.child_path(parent_path, "shared", level, position, a, self.left)
                    outcomes = self.selected(level, a, b, path, facility_path)
                else:
                    outcomes = [_Outcome([], [], [])]
                    for role, origin, tree in (("evaluation", a, self.left),
                                               ("calibration", b, self.right)):
                        if origin is not None:
                            path = self.child_path(parent_path, role, level, position, origin, tree)
                            child = self.selected(
                                level, origin if role == "evaluation" else None,
                                origin if role == "calibration" else None, path, facility_path,
                            )
                            outcomes = self.combine(outcomes, child)
                for outcome in outcomes:
                    alternatives.append(_Outcome(
                        outcome.evaluation, outcome.calibration,
                        [event] + outcome.events,
                        mass * outcome.mass if self.mode == "exhaustive" else Fraction(1),
                    ))
            result = self.combine(result, alternatives)
        return result

    def run(self):
        # A non-None sentinel denotes an active role at the root.
        if self.scheme in ("C", "H"):
            return self.children("facility", "", "" if self.right else None, [], [])
        result = [_Outcome([], [], [])]
        for position, facility in enumerate(self.left.facilities):
            path = ["shared" if self.right else "evaluation", "facility", position]
            children = self.selected(
                "facility", facility, facility if self.right else None, path, path
            )
            result = self.combine(result, children)
        return result


def make_transcripts(
    evaluation_rows: list[dict], *, scheme: str, draws: int, seed: int,
    mode: str = "random", calibration_rows: list[dict] | None = None,
    max_index_cells: int = 2_000_000,
) -> dict:
    """One reusable sample for all arms/releases, or a complete equal-weight law.

    Exhaustive trajectories have rational mass. Their least common denominator
    defines the exact expanded count, which must equal the caller's planned B.
    Traversal work, intermediate/produced indices and probability expansion all
    have explicit guards; no incomplete result is returned.
    """
    if type(scheme) is not str or scheme not in SCHEMES:
        raise ValueError("scheme must be C, H, FH, or FP")
    if type(mode) is not str or mode not in ("random", "exhaustive"):
        raise ValueError("mode must be random or exhaustive")
    for name, value, lower in (("draws", draws, 1), ("seed", seed, 0),
                               ("max_index_cells", max_index_cells, 1)):
        if type(value) is not int or value < lower:
            raise ValueError(f"{name} must be a native integer >= {lower}")
    left_rows, right_rows = _pair_rows(evaluation_rows, calibration_rows)
    budget = _Budget(max_index_cells)
    budget.cells(len(left_rows) + len(right_rows or []))
    left, right = _Tree(left_rows), None if right_rows is None else _Tree(right_rows)
    if right is not None and left.facilities != right.facilities:
        raise ValueError("Evaluation/calibration facility rosters must match")
    transcripts = []
    produced_cells = 0
    if mode == "random":
        # Every complete draw contains at least one record per active role.
        budget.cells(draws * (1 if right is None else 2))
        for draw in range(draws):
            outcome, = _Sampler(left, right, scheme, mode, seed, draw, budget).run()
            produced_cells += len(outcome.evaluation) + len(outcome.calibration)
            budget.cells(produced_cells)
            transcripts.append(_finalize({
                "evaluation": outcome.evaluation, "calibration": outcome.calibration,
                "events": outcome.events,
            }, draw))
    else:
        outcomes = _Sampler(left, right, scheme, mode, seed, 0, budget).run()
        if sum((outcome.mass for outcome in outcomes), Fraction()) != 1:
            raise AssertionError("Exhaustive trajectory masses must sum to one")
        denominator = 1
        for outcome in outcomes:
            denominator = math.lcm(denominator, outcome.mass.denominator)
            budget.cells(denominator)
        if draws != denominator:
            raise ValueError(
                f"Planned draws {draws} must equal exhaustive expanded count {denominator}"
            )
        for outcome in outcomes:
            multiplicity = outcome.mass.numerator * (denominator // outcome.mass.denominator)
            produced_cells += multiplicity * (len(outcome.evaluation) + len(outcome.calibration))
            budget.cells(produced_cells)
            value = {
                "evaluation": outcome.evaluation, "calibration": outcome.calibration,
                "events": outcome.events + [{
                    "trajectory_probability": str(outcome.mass),
                    "expansion_multiplicity": multiplicity,
                    "expanded_unit_probability": str(Fraction(1, denominator)),
                }],
            }
            for _ in range(multiplicity):
                budget.tick()
                transcripts.append(_finalize(value, len(transcripts)))
    return {
        "schema_version": "shadow-zoo-hierarchical-transcripts-v1",
        "scheme": scheme, "mode": mode, "planned_draws": draws,
        "draw_count": len(transcripts), "seed": seed,
        "seed_derivation_spec": SEED_DERIVATION_SPEC,
        "rng_bit_generator": "PCG64", "numpy_version": np.__version__,
        "transcripts": transcripts, "transcript_sha256": transcript_digest(transcripts),
    }


def support_profile(evaluation_rows: list[dict], scheme: str) -> dict:
    """Observed original labels only; counts do not authenticate independence."""
    rows = _rows(evaluation_rows)
    if type(scheme) is not str or scheme not in SCHEMES:
        raise ValueError("scheme must be C, H, FH, or FP")
    tree = _Tree(rows)
    if scheme in ("C", "H"):
        return {
            "observed_cluster_labels": len(tree.facilities), "independent_unit": "facility",
            "stratum_support": {}, "insufficient_strata": [],
        }
    level = "household" if scheme == "FH" else "person"
    support = {facility: len(tree.roster(level, facility, scheme)) for facility in tree.facilities}
    return {
        "observed_cluster_labels": sum(support.values()),
        "independent_unit": f"{level}_conditional_on_facility",
        "stratum_support": support,
        "insufficient_strata": [facility for facility, count in support.items() if count < 2],
    }
