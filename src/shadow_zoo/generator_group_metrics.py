"""Opt-in, evaluator-side descriptive generator group report (project-original)."""

from __future__ import annotations

import hashlib
import json
import math
from dataclasses import dataclass
from fractions import Fraction

VERSION = "generator-group-report-v1"


def _json(value: object) -> str:
    try:
        return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)
    except (TypeError, ValueError) as error:
        raise ValueError("finite JSON values required") from error


def _hash(value: object) -> str:
    return hashlib.sha256(_json(value).encode()).hexdigest()


def _name(value: object) -> None:
    if not isinstance(value, str) or not value.strip():
        raise ValueError("nonblank name required")


def _sha(value: object) -> None:
    if not isinstance(value, str) or len(value) != 64 or set(value) - set("0123456789abcdef"):
        raise ValueError("lowercase SHA-256 required")


def _scalar(value: object) -> None:
    if type(value) not in (str, int, float, bool) or (
        type(value) is float and not math.isfinite(value)
    ):
        raise ValueError("non-null finite JSON scalar required")


@dataclass(frozen=True)
class GroupPredicate:
    """Immutable versioned declarative equality/intersection; no executable predicate."""

    encoded: str

    @classmethod
    def create(cls, definition: dict) -> GroupPredicate:
        fields = {"id", "version", "origin", "authority_sha256", "expression"}
        if not isinstance(definition, dict) or set(definition) != fields:
            raise ValueError("group definition fields differ")
        _name(definition["id"])
        _name(definition["version"])
        _sha(definition["authority_sha256"])
        if definition["origin"] not in {
            "public_taxonomy", "development_B", "evaluator_hidden_target"
        }:
            raise ValueError("unknown group origin")

        def check(expression: dict, nested: bool = False) -> None:
            if not isinstance(expression, dict):
                raise ValueError("declarative expression required")
            if set(expression) == {"column", "equals"}:
                _name(expression["column"])
                _scalar(expression["equals"])
            elif set(expression) == {"all_of"} and not nested:
                children = expression["all_of"]
                if not isinstance(children, list) or not children:
                    raise ValueError("nonempty intersection required")
                for child in children:
                    check(child, True)
                if len({_json(child) for child in children}) != len(children):
                    raise ValueError("repeated intersection clause")
            else:
                raise ValueError("unknown predicate")

        check(definition["expression"])
        return cls(_json(definition))

    def as_dict(self) -> dict:
        return json.loads(self.encoded)

    @property
    def sha256(self) -> str:
        return _hash(self.as_dict())


def predicate_mask(
    predicate: GroupPredicate, rows: list[dict], columns: tuple[str, ...], *, audience: str
) -> list[bool]:
    """Hidden-target predicates may be evaluated only in the evaluator context."""
    if not isinstance(columns, tuple) or not columns or len(set(columns)) != len(columns):
        raise ValueError("nonempty unique columns tuple required")
    for column in columns:
        _name(column)
    if audience not in {"attack", "evaluator"}:
        raise ValueError("explicit audience required")
    # Revalidate even direct dataclass construction; encoded bytes are not an approval.
    definition = GroupPredicate.create(predicate.as_dict()).as_dict()
    if audience == "attack" and definition["origin"] == "evaluator_hidden_target":
        raise ValueError("hidden target group cannot be passed to attack")
    expression = definition["expression"]
    clauses = expression.get("all_of", [expression])
    if any(clause["column"] not in columns for clause in clauses):
        raise ValueError("unknown predicate column")
    _rows(rows, columns)
    return [all(_json(row[c["column"]]) == _json(c["equals"]) for c in clauses) for row in rows]


def _rows(rows: list[dict], columns: tuple[str, ...]) -> None:
    if not isinstance(rows, list):
        raise ValueError("rows must be a list")
    for row in rows:
        if not isinstance(row, dict) or set(row) != set(columns):
            raise ValueError("row schema differs")
        for value in row.values():
            _scalar(value)


def _table(table: dict, columns: tuple[str, ...], *, donor: bool = False) -> tuple:
    fields = {"rows", "source_ids"}
    if donor and isinstance(table, dict) and "donor_source_ids" in table:
        fields.add("donor_source_ids")
    if not isinstance(table, dict) or set(table) != fields:
        raise ValueError("source table fields differ")
    rows, ids = table["rows"], table["source_ids"]
    _rows(rows, columns)
    if not isinstance(ids, list) or len(ids) != len(rows):
        raise ValueError("source ID alignment differs")
    identity = {}
    for row, identifier in zip(rows, ids, strict=True):
        _name(identifier)
        encoded = _json(row)
        if identifier in identity and identity[identifier] != encoded:
            raise ValueError("same source ID has differing values")
        identity[identifier] = encoded
    if "donor_source_ids" in table:
        donors = table["donor_source_ids"]
        if not isinstance(donors, list) or len(donors) != len(rows):
            raise ValueError("donor source ID alignment differs")
        for identifier in donors:
            _name(identifier)
    return rows, ids


def _bits(values: list, count: int, *, labels: bool = False) -> None:
    if not isinstance(values, list) or len(values) != count or any(
        (type(v) is not int or v not in {0, 1}) if labels else type(v) is not bool
        for v in values
    ):
        raise ValueError("aligned binary labels/boolean outcomes required")


@dataclass(frozen=True)
class FixedGroupQueries:
    """Immutable pre-generation query/mask binding, independently of S."""

    encoded: str

    @classmethod
    def prepare(
        cls, *, query: dict, labels: list[int], predicates: list[GroupPredicate],
        columns: tuple[str, ...], audience: str = "evaluator"
    ) -> FixedGroupQueries:
        if not isinstance(predicates, list) or not predicates:
            raise ValueError("nonempty predicates required")
        rows, _ = _table(query, columns)
        _bits(labels, len(rows), labels=True)
        if len({p.as_dict()["id"] for p in predicates}) != len(predicates):
            raise ValueError("duplicate group ID")
        definitions = [GroupPredicate.create(p.as_dict()).as_dict() for p in predicates]
        masks = {
            p.as_dict()["id"]: predicate_mask(p, rows, columns, audience=audience)
            for p in predicates
        }
        return cls(_json({"version": VERSION, "columns": list(columns), "query": query,
                          "labels": labels, "definitions": definitions, "masks": masks}))

    @property
    def sha256(self) -> str:
        return _hash(json.loads(self.encoded))


def _rate(successes: int, support: int, minimum: int) -> dict:
    if not support:
        return {"support": 0, "successes": 0, "rate": None, "interval": None,
                "sufficiency": "zero_support"}
    p, z = successes / support, 1.959963984540054
    denominator = 1 + z * z / support
    center = (p + z * z / (2 * support)) / denominator
    half = z * math.sqrt(p * (1 - p) / support + z * z / (4 * support**2)) / denominator
    return {"support": support, "successes": successes, "rate": p,
            "interval": [max(0.0, center - half), min(1.0, center + half)],
            "sufficiency": "sufficient" if support >= minimum else "small_support"}


def _proportion(mask: list[bool], minimum: int) -> dict:
    return _rate(sum(mask), len(mask), minimum)


def _difference(left: float | None, right: float | None) -> float | None:
    return left - right if left is not None and right is not None else None


def _reference_metrics(
    generated: list[dict], reference: list[dict], domains: dict, minimum: int
) -> dict:
    # Equal weighting across declared columns; numeric differences clipped to [0,1].
    def distance(left: dict, right: dict) -> float:
        values = []
        for column, domain in domains.items():
            a, b = left[column], right[column]
            if domain["kind"] == "number" and type(a) in {int, float} and type(b) in {
                int, float
            }:
                low, high = domain["bounds"]
                difference = abs(Fraction(a) - Fraction(b))
                span = Fraction(high) - Fraction(low)
                values.append(1.0 if difference >= span else float(difference / span))
            else:
                values.append(float(_json(a) != _json(b)))
        return sum(values) / len(values)

    if not generated or not reference:
        return {"generated_support": len(generated), "reference_support": len(reference),
                "exact_matches": 0 if generated and reference else None,
                "exact_match_rate": None, "exact_match_interval": None,
                "sufficiency": "zero_generated_or_reference_support",
                "mean_nearest_distance": None}
    targets = {_json(row) for row in reference}
    exact = sum(_json(row) in targets for row in generated)
    return {"generated_support": len(generated), "reference_support": len(reference),
            "exact_matches": exact, "exact_match_rate": exact / len(generated),
            "exact_match_interval": _rate(exact, len(generated), minimum)["interval"],
            "sufficiency": "sufficient" if min(len(generated), len(reference)) >= minimum
            else "small_support",
            "mean_nearest_distance": sum(
                min(distance(row, other) for other in reference) for row in generated
            ) / len(generated)}


def _finite_number(value: object) -> bool:
    try:
        return type(value) in {int, float} and math.isfinite(value)
    except OverflowError:
        return False


def _domains(domains: dict) -> tuple[str, ...]:
    if not isinstance(domains, dict) or not domains:
        raise ValueError("nonempty domains required")
    for column, domain in domains.items():
        _name(column)
        if not isinstance(domain, dict):
            raise ValueError("domain object required")
        if domain.get("kind") == "number" and set(domain) == {"kind", "bounds"}:
            bounds = domain["bounds"]
            if not isinstance(bounds, list) or len(bounds) != 2 or any(
                not _finite_number(v) for v in bounds
            ) or bounds[0] >= bounds[1] or not _finite_number(bounds[1] - bounds[0]):
                raise ValueError("finite increasing numeric bounds required")
        elif domain.get("kind") == "category" and set(domain) == {"kind", "values"}:
            values = domain["values"]
            if not isinstance(values, list) or not values:
                raise ValueError("nonempty categories required")
            for value in values:
                _scalar(value)
            if len({_json(v) for v in values}) != len(values):
                raise ValueError("duplicate category")
        else:
            raise ValueError("unknown domain")
    return tuple(domains)


def _legal(row: dict, domains: dict) -> bool:
    for column, domain in domains.items():
        value = row[column]
        if domain["kind"] == "number":
            low, high = domain["bounds"]
            if type(value) not in {int, float} or not low <= value <= high:
                return False
        elif _json(value) not in {_json(v) for v in domain["values"]}:
            return False
    return True


def _distribution(left: list[dict], right: list[dict], columns: tuple[str, ...]) -> dict:
    result = {}
    for column in columns:
        if not left or not right:
            result[column] = None
            continue
        a, b = {}, {}
        for row in left:
            key = _json(row[column])
            a[key] = a.get(key, 0) + 1
        for row in right:
            key = _json(row[column])
            b[key] = b.get(key, 0) + 1
        result[column] = sum(
            abs(a.get(k, 0) / len(left) - b.get(k, 0) / len(right)) for k in a.keys() | b.keys()
        ) / 2
    return result


def generator_group_report(
    *, domains: dict, training: dict, background: dict, control: dict, generated: list[dict],
    fixed_queries: FixedGroupQueries, mia_positive: list[bool], aia_correct: list[bool],
    utility_correct: list[bool], min_support: int = 20, replacement: dict | None = None,
) -> dict:
    """Evaluate four distinct denominator families; caller retains this private report.

    Outcomes are sealed evaluator inputs, not fitted models. Utility is row accuracy
    on the source-disjoint control table. No privacy guarantee is inferred.
    """
    columns = _domains(domains)
    if type(min_support) is not int or min_support < 1:
        raise ValueError("positive integer minimum support required")
    tables = {"D": training, "B": background, "control": control}
    source_sets = {}
    for name, table in tables.items():
        rows, ids = _table(table, columns, donor=name == "control")
        if not all(_legal(row, domains) for row in rows):
            raise ValueError("source rows must satisfy declared domains")
        source_sets[name] = set(ids)
    if any(source_sets[a] & source_sets[b] for a, b in (("D", "B"), ("D", "control"),
                                                       ("B", "control"))):
        raise ValueError("D/B/control source identities overlap")
    _rows(generated, columns)
    fixed = json.loads(fixed_queries.encoded)
    if not isinstance(fixed, dict) or set(fixed) != {
        "version", "columns", "query", "labels", "definitions", "masks"
    } or fixed["version"] != VERSION or fixed["columns"] != list(columns):
        raise ValueError("fixed query contract differs")
    predicates = [GroupPredicate.create(d) for d in fixed["definitions"]]
    reconstructed = FixedGroupQueries.prepare(
        query=fixed["query"], labels=fixed["labels"], predicates=predicates, columns=columns
    )
    if reconstructed.encoded != fixed_queries.encoded:
        raise ValueError("fixed query mask binding differs")
    qrows, qids = _table(fixed["query"], columns)
    training_map = dict(zip(training["source_ids"], training["rows"], strict=True))
    control_map = dict(zip(control["source_ids"], control["rows"], strict=True))
    for row, identifier, label in zip(qrows, qids, fixed["labels"], strict=True):
        expected = (training_map if label else control_map).get(identifier)
        if expected is None or _json(row) != _json(expected):
            raise ValueError("query row/label does not bind D or independent control")
    _bits(mia_positive, len(qrows))
    _bits(aia_correct, len(qrows))
    _bits(utility_correct, len(control["rows"]))
    groups = {}
    for predicate in predicates:
        definition = predicate.as_dict()
        name = definition["id"]
        masks = {
            key: predicate_mask(predicate, table["rows"], columns, audience="evaluator")
            for key, table in tables.items()
        }
        smask = predicate_mask(predicate, generated, columns, audience="evaluator")
        selected = {
            key: [row for row, keep in zip(table["rows"], masks[key], strict=True) if keep]
            for key, table in tables.items()
        }
        srows = [row for row, keep in zip(generated, smask, strict=True) if keep]
        counts = {}
        for key, table in tables.items():
            ids = {i for i, keep in zip(table["source_ids"], masks[key], strict=True) if keep}
            counts[key] = {"rows": len(selected[key]), "source_unique_count": len(ids),
                           "proportion": _proportion(masks[key], min_support)}
        donors = control.get("donor_source_ids")
        counts["control"]["private_donor_source_unique_count"] = len({
            i for i, keep in zip(donors, masks["control"], strict=True) if keep
        }) if donors is not None else None
        counts["S"] = {"generated_rows": len(srows),
                       "unique_value_rows": len({_json(row) for row in srows}),
                       "proportion": _proportion(smask, min_support),
                       "present": bool(srows), "source_unique_count": None}
        train_match = _reference_metrics(srows, selected["D"], domains, min_support)
        control_match = _reference_metrics(srows, selected["control"], domains, min_support)
        query_metrics = {}
        for label, label_name in ((1, "member"), (0, "nonmember")):
            indices = [i for i, keep in enumerate(fixed["masks"][name])
                       if keep and fixed["labels"][i] == label]
            query_metrics[label_name] = {
                "mia_positive": _rate(sum(mia_positive[i] for i in indices), len(indices),
                                      min_support),
                "aia_correct": _rate(sum(aia_correct[i] for i in indices), len(indices),
                                     min_support),
            }
        control_indices = [i for i, keep in enumerate(masks["control"]) if keep]
        groups[name] = {
            "predicate": definition, "predicate_sha256": predicate.sha256, "counts": counts,
            "pS_minus_pcontrol": _difference(counts["S"]["proportion"]["rate"],
                                             counts["control"]["proportion"]["rate"]),
            "legality": _rate(sum(_legal(row, domains) for row in srows), len(srows),
                              min_support),
            "marginal_empirical_value_TV_to_control": _distribution(
                srows, selected["control"], columns
            ),
            "train_reference": train_match, "control_reference": control_match,
            "train_minus_control_exact_rate": _difference(
                train_match["exact_match_rate"], control_match["exact_match_rate"]
            ),
            "train_minus_control_nearest_distance": _difference(
                train_match["mean_nearest_distance"], control_match["mean_nearest_distance"]
            ),
            "fixed_query": query_metrics,
            "independent_control_utility_accuracy": _rate(
                sum(utility_correct[i] for i in control_indices), len(control_indices), min_support
            ),
        }
    result = {"schema_version": VERSION, "domains_sha256": _hash(domains),
              "fixed_query_sha256": fixed_queries.sha256,
              "inputs_sha256": _hash({**tables, "S": generated}),
              "outcomes_sha256": _hash([mia_positive, aia_correct, utility_correct]),
              "min_support": min_support, "groups": groups, "replacement": None,
              "formal_privacy_guarantee": None,
              "interval_contract": "Wilson95_row_reference_not_cluster_inference",
              "units": {"counts": "declared_source_ids_or_value_rows_as_named",
                        "rates": "rows", "utility": "independent_control_rows",
                        "nearest_distance": "mean_equal_column_clipped_Gower"}}
    if replacement is not None:
        required = {"training", "generated", "mia_positive", "aia_correct", "utility_correct",
                    "pair_id", "fixed_context_sha256"}
        if not isinstance(replacement, dict) or set(replacement) != required:
            raise ValueError("replacement pair fields differ")
        _name(replacement["pair_id"])
        _sha(replacement["fixed_context_sha256"])
        replacement_rows, replacement_ids = _table(replacement["training"], columns)
        other = dict(zip(replacement_ids, replacement_rows, strict=True))
        if len(training_map) != len(training["rows"]) or len(other) != len(replacement_rows):
            raise ValueError("replacement requires unique training source rows")
        if (
            len(training_map.keys() - other.keys()) != 1
            or len(other.keys() - training_map.keys()) != 1
        ):
            raise ValueError("exactly one source replacement required")
        if any(_json(training_map[k]) != _json(other[k]) for k in training_map.keys() & other):
            raise ValueError("unchanged replacement sources differ")
        if len(generated) != len(replacement["generated"]):
            raise ValueError("replacement must preserve generated row budget")
        # Query membership is the original fixed game, including the removed source.
        # Reference metrics vary with replacement D; scoring Q never does.
        removed = next(iter(training_map.keys() - other.keys()))
        added = next(iter(other.keys() - training_map.keys()))
        replacement_query_training = {"rows": training["rows"],
                                      "source_ids": training["source_ids"]}
        paired = generator_group_report(
            domains=domains, training=replacement_query_training, background=background,
            control=control, generated=replacement["generated"], fixed_queries=fixed_queries,
            mia_positive=replacement["mia_positive"], aia_correct=replacement["aia_correct"],
            utility_correct=replacement["utility_correct"], min_support=min_support,
        )
        if not all(_legal(row, domains) for row in replacement_rows) or set(other) & (
            source_sets["B"] | source_sets["control"]
        ):
            raise ValueError("replacement training violates source contract")
        deltas = {}
        for predicate in predicates:
            name = predicate.as_dict()["id"]
            old, new = groups[name], paired["groups"][name]
            deltas[name] = {
                "pS": _difference(new["counts"]["S"]["proportion"]["rate"],
                                   old["counts"]["S"]["proportion"]["rate"]),
                "control_utility_accuracy": _difference(
                    new["independent_control_utility_accuracy"]["rate"],
                    old["independent_control_utility_accuracy"]["rate"]),
                "member_aia_correct_rate": _difference(
                    new["fixed_query"]["member"]["aia_correct"]["rate"],
                    old["fixed_query"]["member"]["aia_correct"]["rate"]),
                "exact_match_to_original_D_rate": _difference(
                    new["train_reference"]["exact_match_rate"],
                    old["train_reference"]["exact_match_rate"]),
                "nearest_distance_to_original_D": _difference(
                    new["train_reference"]["mean_nearest_distance"],
                    old["train_reference"]["mean_nearest_distance"]),
            }
        result["replacement"] = {
            "pair_id": replacement["pair_id"],
            "fixed_context_sha256": replacement["fixed_context_sha256"],
            "pair_sha256": _hash(replacement), "removed_source_sha256": _hash(removed),
            "added_source_sha256": _hash(added), "deltas_replacement_minus_original": deltas,
            "paired_report": paired,
            "interpretation": "declared_context_paired_release_contrast_not_causal_or_DP_proof",
        }
    return result
