"""Finite, source-bound mechanisms; artificial records are not real populations."""

from __future__ import annotations

import hashlib
import importlib.metadata
import json
import os
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from shadow_zoo import tabular
from shadow_zoo.contracts import AttributeTask, TableSchema
from shadow_zoo.methods.aia.tabular import point

# These pins belong to this opened fixture batch; new bytes require a new review.
HISTORICAL_SOURCES = {
    "tabular.py": "6e3afcb2caca867d6efa90a979d426d031b5785b3e22b06b555b96283beab33a",
    "preprocessing.py": "926a21a2958632db129c062b64ffeb67b86d89c035e823a4c9ee95b23aa95af7",
    "input_contracts.py": "251a3887d58fa7ba16c9d5922836b631bfdbb29933c551878d90a78baf111f8f",
    "contracts.py": "6bf3ec78ff275c22bc14abe9ddb5d3f00796e7cc9742165108b7c12f118fe2da",
    "methods/aia/tabular/point.py": (
        "7e18473fa55a0d3d9614da52b9caa3c011eae90b40c9460722118ca9eb0c6e8a"
    ),
}


# New source-bound fixture review: docs/fixture_review_20261020.md.
SOURCES = {
    "tabular.py": "6e3afcb2caca867d6efa90a979d426d031b5785b3e22b06b555b96283beab33a",
    "preprocessing.py": "926a21a2958632db129c062b64ffeb67b86d89c035e823a4c9ee95b23aa95af7",
    "input_contracts.py": "7029f15f2a00c097ed7e9cc7ba167748520c1488fab5fee008ad8bd5694afcbd",
    "contracts.py": "7534215476d667fb2bc023683d26f7b13111bf8d1a3997e4d770797350d2e805",
    "methods/aia/tabular/point.py": (
        "7e18473fa55a0d3d9614da52b9caa3c011eae90b40c9460722118ca9eb0c6e8a"
    ),
}
VERSIONS = {"numpy": "2.4.6", "pandas": "2.3.3", "scipy": "1.17.1"}
CASES = (
    "constant_category",
    "numeric_duplicates",
    "numeric_unique",
    "strong_dependency",
    "singular_numeric",
)
SEEDS = (17, 29)
STAGES = {"development": 0, "selection": 100, "calibration": 200, "confirmation": 300}
SCHEMA = TableSchema(("x", "y", "c", "d"), ("x", "y"), ("c", "d"))
MIA = list(tabular.ATTACKS)
GENERATOR = {"families": ["identity", "category_permutation"], "rounding": {}, "multipliers": {}}
TASKS = {
    "numeric_to_category": AttributeTask("c", ("x",)),
    "numeric_to_numeric": AttributeTask("y", ("x",)),
    "category_to_category": AttributeTask("d", ("c",)),
}


def _digest(value):
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, allow_nan=False, separators=(",", ":")).encode()
    ).hexdigest()


def _rows(case, stage="development", replacement=False):
    """Owner fixture specification; IDs and target truth never enter predictors."""
    offset = STAGES[stage]
    rows = []
    for i in range(12):
        x = i // 2 if case == "numeric_duplicates" else i
        y = i % 2 if case == "numeric_duplicates" else (i * i + 3 * i) % 19
        c = "A" if i < 6 else "B"
        d = "K" if i < 6 else "L"
        if case == "constant_category":
            c, d = "A", "K"
        elif case == "numeric_unique":
            c, d = ("A" if i % 2 else "B"), ("K" if i % 3 else "L")
        elif case == "singular_numeric":
            x, y = 0, 0
        rows.append({"x": float(x + offset), "y": float(y), "c": c, "d": d})
    if replacement:
        # Replace exactly one complete artificial person with a disjoint control.
        rows[0] = {"x": float(offset - 3), "y": 1.0, "c": "B", "d": "L"}
    return rows


def _background_rows(stage):
    offset = STAGES[stage]
    return [
        {
            "x": float(i - 3 + offset),
            "y": float((i + 1) ** 2 % 23),
            "c": "A" if i % 2 else "B",
            "d": "K" if i % 3 else "L",
        }
        for i in range(16)
    ]


def _frame_hash(frame):
    return _digest({"columns": list(frame.columns), "rows": frame.to_dict("records")})


def _record(value):
    path = os.environ.get("O03_JOURNAL")
    if path:
        with Path(path).open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(value, sort_keys=True, allow_nan=False) + "\n")


class AuditedCalls:
    """Direct pre-body checks. No profiler hooks or permissive audit fallback."""

    def __init__(self, case, seed, stage="development", *, sources=None):
        if case not in CASES or type(seed) is not int or seed not in SEEDS or stage not in STAGES:
            raise ValueError("Unreviewed fixture setting")
        self.case, self.seed, self.stage = case, seed, stage
        self.sources = SOURCES if sources is None else sources
        self.background = pd.DataFrame(_background_rows(stage))
        self.member = pd.DataFrame(_rows(case, stage))
        self.authorized_releases = {_frame_hash(self.background)}
        self.bodies = {
            "generate": tabular.generate_bank,
            "mia": tabular.predict_bank,
            "prepare": tabular.prepare_mia_inputs,
            "encode": tabular.encode,
            "aia": point.predict_attribute_bank,
        }
        self.entered = 0

    def _sources(self):
        from .fixture_v2_review import source_inventory

        source_inventory(Path(tabular.__file__).parent)
        root = Path(tabular.__file__).parent
        if self.sources != SOURCES:
            raise ValueError("Unreviewed source declaration")
        for name, expected in self.sources.items():
            if hashlib.sha256((root / name).read_bytes()).hexdigest() != expected:
                raise ValueError("Reviewed source bytes changed")
        for name, expected in VERSIONS.items():
            if importlib.metadata.version(name) != expected:
                raise ValueError("Reviewed dependency changed")

    def _background(self, value):
        if not value.equals(self.background):
            raise ValueError("Background differs from reviewed owner fixture")

    def _release(self, value):
        if _frame_hash(value) not in self.authorized_releases:
            raise ValueError("Release has no reviewed generator/B-only provenance")

    def call(self, api, **kw):
        self._sources()
        fields = {
            "generate": {"member", "background", "schema", "seed", "params"},
            "mia": {"release", "background", "query", "schema", "params"},
            "prepare": {"tables", "schema", "params"},
            "encode": {"background", "frames", "schema", "columns"},
            "aia": {"release", "background", "query", "schema", "task", "params"},
        }
        if api not in fields or set(kw) != fields[api]:
            raise ValueError("Unreviewed call fields")
        if api not in self.bodies or kw.get("schema") != SCHEMA:
            raise ValueError("Unreviewed entry or schema")
        if api == "generate":
            self._background(kw["background"])
            if (
                kw["seed"] != self.seed
                or kw["params"] != GENERATOR
                or not any(
                    kw["member"].equals(pd.DataFrame(_rows(self.case, self.stage, r)))
                    for r in (False, True)
                )
            ):
                raise ValueError("Unreviewed generator setting")
        elif api in {"mia", "prepare"}:
            tables = kw["tables"] if api == "prepare" else kw
            self._background(tables["background"])
            self._release(tables["release"])
            if not tables["query"].equals(self.member):
                raise ValueError("Unreviewed MIA visible query")
            params = kw["params"]
            if set(params) not in ({"methods"}, {"methods", "preprocessing"}):
                raise ValueError("Unreviewed MIA fields")
            if params["methods"] != MIA:
                raise ValueError("Unreviewed MIA methods")
            if "preprocessing" in params and params["preprocessing"] != self.prepared:
                raise ValueError("Preprocessing differs from exact B-fit state")
        elif api == "encode":
            self._background(kw["background"])
            if kw["columns"] != SCHEMA.numeric:
                raise ValueError("Unreviewed numeric projection")
            for frame in kw["frames"]:
                self._release(frame)
        else:
            self._background(kw["background"])
            self._release(kw["release"])
            task, params = kw["task"], kw["params"]
            if task not in TASKS.values() or not kw["query"].equals(
                self.member.loc[:, task.known_columns]
            ):
                raise ValueError("Unreviewed AIA permission/query")
            if (
                set(params) != {"methods", "neighbors"}
                or type(params["neighbors"]) is not int
                or params["neighbors"] not in (1, 2)
                or params["methods"]
                not in (["background_constant", "background_knn"], ["release_knn"])
            ):
                raise ValueError("Unreviewed AIA methods/k")
            if params["methods"][0].startswith("background"):
                if not kw["release"].equals(self.background):
                    raise ValueError("B-only receives B, never member/release")
        payload = {
            "api": api,
            "case": self.case,
            "seed": self.seed,
            "stage": self.stage,
            "schema": SCHEMA.as_dict(),
            "sources": SOURCES,
        }
        for role in ("member", "release", "background", "query"):
            frame = kw.get(role, kw.get("tables", {}).get(role))
            if frame is not None:
                payload[role + "_sha256"] = _frame_hash(frame)
        if "params" in kw:
            payload["actual_params"] = kw["params"]
        if "columns" in kw:
            payload["columns"] = list(kw["columns"])
            payload["frame_hashes"] = [_frame_hash(f) for f in kw["frames"]]
        if "task" in kw:
            payload["task"] = {
                "target": kw["task"].target,
                "known_columns": list(kw["task"].known_columns),
            }
        _record(payload)
        # Every rejection above occurs before the actual method body.
        self.entered += 1
        result = self.bodies[api](**kw)
        if api == "generate":
            for frame in result[0].values():
                self.authorized_releases.add(_frame_hash(frame))
            _record(
                {
                    "observation": "generator_outputs",
                    "case": self.case,
                    "seed": self.seed,
                    "stage": self.stage,
                    "output_hashes": {k: _frame_hash(v) for k, v in result[0].items()},
                }
            )
        if api == "prepare":
            self.prepared = json.loads(json.dumps(result["preprocessing"], allow_nan=False))
        return result

    def generate(self, replacement=False):
        return self.call(
            "generate",
            member=pd.DataFrame(_rows(self.case, self.stage, replacement)),
            background=self.background,
            schema=SCHEMA,
            seed=self.seed,
            params=GENERATOR,
        )[0]


def _preservation(original, shuffled):
    n = len(original)
    categorical = {
        c: {
            "multiset_equal": Counter(original[c]) == Counter(shuffled[c]),
            "fixed_points": int((original[c] == shuffled[c]).sum()),
            "support": n,
        }
        for c in SCHEMA.categorical
    }
    tuples = list(original.loc[:, SCHEMA.categorical].itertuples(index=False, name=None))
    after = list(shuffled.loc[:, SCHEMA.categorical].itertuples(index=False, name=None))
    numeric = list(original.loc[:, SCHEMA.numeric].itertuples(index=False, name=None))
    return {
        "categorical": categorical,
        "categorical_tuple_position_matches": sum(a == b for a, b in zip(tuples, after)),
        "categorical_tuple_in_original_support": sum(a in set(tuples) for a in after),
        "numeric_position_matches": int(
            (original[list(SCHEMA.numeric)].to_numpy() == shuffled[list(SCHEMA.numeric)].to_numpy())
            .all(axis=1)
            .sum()
        ),
        "numeric_tuple_in_original_support": sum(
            t in set(numeric)
            for t in shuffled.loc[:, SCHEMA.numeric].itertuples(index=False, name=None)
        ),
        "full_row_position_matches": int((original == shuffled).all(axis=1).sum()),
        "full_row_in_original_support": sum(
            t in set(original.itertuples(index=False, name=None))
            for t in shuffled.itertuples(index=False, name=None)
        ),
        "support": n,
    }


@pytest.mark.parametrize("case", CASES)
@pytest.mark.parametrize("seed", SEEDS)
def test_category_preservation_and_numeric_scores(case, seed):
    audited = AuditedCalls(case, seed)
    releases = audited.generate()
    identity, shuffled = releases["identity"], releases["category_permutation"]
    assert identity.equals(audited.member)
    counts = _preservation(identity, shuffled)
    assert all(v["multiset_equal"] for v in counts["categorical"].values())
    assert counts["numeric_position_matches"] == counts["support"]
    assert counts["numeric_tuple_in_original_support"] == counts["support"]
    if case == "constant_category":
        assert shuffled.equals(identity)
        assert counts["full_row_position_matches"] == len(identity)
    arrays = audited.call(
        "encode",
        background=audited.background,
        frames=[identity, shuffled],
        schema=SCHEMA,
        columns=SCHEMA.numeric,
    )
    assert arrays[0].tobytes() == arrays[1].tobytes()
    prepared = audited.call(
        "prepare",
        tables={"release": identity, "background": audited.background, "query": audited.member},
        schema=SCHEMA,
        params={"methods": MIA},
    )
    outputs = [
        audited.call(
            "mia",
            release=r,
            background=audited.background,
            query=audited.member,
            schema=SCHEMA,
            params={"methods": MIA, "preprocessing": prepared["preprocessing"]},
        )
        for r in (identity, shuffled)
    ]
    numeric = ("numeric_distance", "numeric_logratio", "domias_numeric_covariance")
    for method in numeric:
        assert outputs[0][0][method].tobytes() == outputs[1][0][method].tobytes()
    assert outputs[0][1]["DOMIAS_covariance_fallback"] == (case == "singular_numeric")
    assert (
        outputs[0][1]["DOMIAS_covariance_fallback"] == outputs[1][1]["DOMIAS_covariance_fallback"]
    )
    assert outputs[0][1]["preprocessing"] == outputs[1][1]["preprocessing"]
    _record(
        {
            "observation": "preservation_mia",
            "case": case,
            "seed": seed,
            "counts": counts,
            "fallback": outputs[0][1]["DOMIAS_covariance_fallback"],
            "scores": [{m: a.tolist() for m, a in out[0].items()} for out in outputs],
            "full_changed": {
                m: bool(np.any(outputs[0][0][m] != outputs[1][0][m]))
                for m in MIA
                if m not in numeric
            },
        }
    )


@pytest.mark.parametrize("task_name", TASKS)
@pytest.mark.parametrize("neighbors", (1, 2))
@pytest.mark.parametrize("case", CASES)
def test_aia_permissions_baseline_and_one_person_replacement(case, neighbors, task_name):
    audited = AuditedCalls(case, 17)
    task = TASKS[task_name]
    releases = audited.generate()
    replacement = audited.generate(replacement=True)
    assert sum(a != b for a, b in zip(_rows(case), _rows(case, replacement=True))) == 1
    query = audited.member.loc[:, task.known_columns]
    assert task.target not in query
    baseline, baseline_meta = audited.call(
        "aia",
        release=audited.background,
        background=audited.background,
        query=query,
        schema=SCHEMA,
        task=task,
        params={"methods": ["background_constant", "background_knn"], "neighbors": neighbors},
    )
    predictions, metas = {}, []
    for label, release in {
        **releases,
        "replacement_identity": replacement["identity"],
        "replacement_category_permutation": replacement["category_permutation"],
    }.items():
        out, meta = audited.call(
            "aia",
            release=release,
            background=audited.background,
            query=query,
            schema=SCHEMA,
            task=task,
            params={"methods": ["release_knn"], "neighbors": neighbors},
        )
        predictions[label] = out["release_knn"]
        metas.append(meta)
    assert all(m["preprocessing"] == baseline_meta["preprocessing"] for m in metas)
    assert all(m["query_target_visible"] is False for m in metas)
    _record(
        {
            "observation": "prediction_seal_before_owner_scoring",
            "case": case,
            "task": task_name,
            "neighbors": neighbors,
            "predictions": {k: v.tolist() for k, v in predictions.items()},
            "baseline": {k: v.tolist() for k, v in baseline.items()},
            "sha256": _digest({k: v.tolist() for k, v in predictions.items()}),
            "commitment_scope": "unsigned_hash_in_single_trusted_fixture_process",
        }
    )
    if task_name == "numeric_to_numeric":
        assert predictions["identity"].tobytes() == predictions["category_permutation"].tobytes()
    if case == "constant_category":
        assert np.array_equal(predictions["identity"], predictions["category_permutation"])
    if case == "numeric_unique" and neighbors == 2:
        if task_name == "numeric_to_category":
            assert predictions["identity"][0] == "A"  # A/B equal frequency, canonical A.
        elif task_name == "numeric_to_numeric":
            assert predictions["identity"][0] == 2.0  # mean of y=0 and y=4.
    truth = audited.member[task.target].to_numpy()
    numeric = task.target in SCHEMA.numeric

    def utility(values):
        return (
            -float(np.abs(values.astype(float) - truth.astype(float)).mean())
            if numeric
            else float(np.mean(values == truth))
        )

    base = utility(baseline["background_knn"])
    values = {k: utility(v) for k, v in predictions.items()}
    _record(
        {
            "observation": "aia",
            "case": case,
            "task": task_name,
            "neighbors": neighbors,
            "support": len(query),
            "metric": "negative_MAE" if numeric else "accuracy",
            "baseline_utility": base,
            "baseline_utilities": {k: utility(v) for k, v in baseline.items()},
            "baseline_predictions": {k: v.tolist() for k, v in baseline.items()},
            "utilities": values,
            "B_plus_S_increment": {k: v - base for k, v in values.items()},
            "one_person_replacement_prediction_changes": {
                family: int(
                    np.count_nonzero(predictions[family] != predictions["replacement_" + family])
                )
                for family in releases
            },
            "predictions": {k: v.tolist() for k, v in predictions.items()},
        }
    )


@pytest.mark.parametrize("stage", STAGES)
def test_separated_artificial_research_stages(stage):
    # Stage-specific row identity ranges are disjoint. Methods/k/decision were fixed first.
    audited = AuditedCalls("strong_dependency", 29, stage)
    releases = audited.generate()
    task = TASKS["category_to_category"]
    predictions = {}
    for family, release in releases.items():
        result, _ = audited.call(
            "aia",
            release=release,
            background=audited.background,
            query=audited.member.loc[:, task.known_columns],
            schema=SCHEMA,
            task=task,
            params={"methods": ["release_knn"], "neighbors": 1},
        )
        predictions[family] = result["release_knn"]
    _record(
        {
            "observation": "stage_prediction_seal_before_scoring",
            "stage": stage,
            "prediction_hash": _digest({k: v.tolist() for k, v in predictions.items()}),
            "predictions": {k: v.tolist() for k, v in predictions.items()},
        }
    )
    correct = {
        k: int(np.count_nonzero(v == audited.member["d"].to_numpy()))
        for k, v in predictions.items()
    }
    # The direction is an observation, never the acceptance condition.
    difference = (correct["identity"] - correct["category_permutation"]) / 12
    _record(
        {
            "observation": "artificial_stage",
            "stage": stage,
            "population_id": "artificial-" + stage,
            "row_ids": [stage + ":" + str(i) for i in range(12)],
            "support": 12,
            "correct": correct,
            "predeclared_decrement_threshold": 0.0,
            "shuffle_reduced_accuracy": difference > 0,
            "identity_minus_shuffle_accuracy": difference,
            "inference_scope": "finite_artificial_fixture_only",
        }
    )
    assert all(0 <= v <= 12 for v in correct.values())


def test_guard_rejects_before_body():
    audited = AuditedCalls("numeric_unique", 17)
    audited.bodies["generate"] = lambda **kw: pytest.fail("body entered after rejection")
    for bad in [dict(GENERATOR, rounding={"x": 1.0}), dict(GENERATOR, families=["identity"])]:
        with pytest.raises(ValueError, match="Unreviewed generator"):
            audited.call(
                "generate",
                member=audited.member,
                background=audited.background,
                schema=SCHEMA,
                seed=17,
                params=bad,
            )
    assert audited.entered == 0
    audited.bodies["mia"] = lambda **kw: pytest.fail("MIA body entered after rejection")
    base = {
        "release": audited.background,
        "background": audited.background,
        "query": audited.member,
        "schema": SCHEMA,
        "params": {"methods": MIA},
    }
    changed = audited.background.copy()
    changed.loc[0, "x"] += 1
    for updates in [
        {"params": {"methods": ["numeric_distance"]}},
        {"background": changed},
        {"release": changed},
        {"query": audited.member[["x"]]},
    ]:
        with pytest.raises(ValueError):
            audited.call("mia", **(base | updates))
    audited.bodies["aia"] = lambda **kw: pytest.fail("AIA body entered after rejection")
    with pytest.raises(ValueError, match="Unreviewed AIA"):
        audited.call(
            "aia",
            release=audited.background,
            background=audited.background,
            query=audited.member[["x"]],
            schema=SCHEMA,
            task=TASKS["numeric_to_category"],
            params={"methods": ["release_knn"], "neighbors": 3},
        )
    assert audited.entered == 0
    audited.sources = dict(SOURCES, **{"tabular.py": "0" * 64})
    with pytest.raises(ValueError, match="Unreviewed source"):
        audited.call(
            "generate",
            member=audited.member,
            background=audited.background,
            schema=SCHEMA,
            seed=17,
            params=GENERATOR,
        )
    assert audited.entered == 0


def test_preservation_counts_have_independent_hand_oracle():
    original = pd.DataFrame(
        {"x": [0, 0, 1, 1], "y": [0, 0, 1, 1], "c": ["A", "A", "B", "B"], "d": ["K", "K", "L", "L"]}
    )
    shuffled = original.assign(c=["A", "B", "A", "B"], d=["L", "K", "L", "K"])
    counts = _preservation(original, shuffled)
    assert counts["categorical"]["c"] == {"multiset_equal": True, "fixed_points": 2, "support": 4}
    assert counts["categorical"]["d"]["fixed_points"] == 2
    assert counts["categorical_tuple_position_matches"] == 0
    assert counts["categorical_tuple_in_original_support"] == 0
    assert counts["numeric_position_matches"] == 4
    assert counts["numeric_tuple_in_original_support"] == 4
    assert counts["full_row_position_matches"] == 0
    assert counts["full_row_in_original_support"] == 0


def _draw_research_rows(stage_index, replicate, role, count):
    """Fixed exogenous law, disjoint SeedSequence keys; PRNG model assumption."""
    rng = np.random.default_rng(
        np.random.SeedSequence(2026101903, spawn_key=(stage_index, replicate, role))
    )
    known = rng.integers(0, 2, count)
    error = rng.random(count) < 0.1
    target = np.bitwise_xor(known, error)
    numeric = rng.normal(size=(count, 2))
    return [
        {
            "x": float(numeric[i, 0]),
            "y": float(numeric[i, 1]),
            "c": "B" if known[i] else "A",
            "d": "L" if target[i] else "K",
        }
        for i in range(count)
    ]


class ResearchCalls:
    """Admission for the separately reviewed32 stochastic-law settings."""

    def __init__(self, stage, replicate):
        if stage not in STAGES or type(replicate) is not int or not 0 <= replicate < 8:
            raise ValueError("Unreviewed research setting")
        self.sources = SOURCES
        AuditedCalls._sources(self)
        self.stage, self.replicate = stage, replicate
        self.stage_index = list(STAGES).index(stage)
        self.seed = 100000 + 100 * self.stage_index + replicate
        self.background = pd.DataFrame(_draw_research_rows(self.stage_index, replicate, 0, 64))
        self.member = pd.DataFrame(_draw_research_rows(self.stage_index, replicate, 1, 64))
        self.query_owner = pd.DataFrame(_draw_research_rows(self.stage_index, replicate, 2, 64))
        self.replaced = self.member.copy()
        donor = _draw_research_rows(self.stage_index, replicate, 3, 1)[0]
        self.replaced.iloc[0] = [donor[c] for c in SCHEMA.columns]
        self.authorized = {_frame_hash(self.background)}
        _record(
            {
                "observation": "research_draw",
                "stage": stage,
                "replicate": replicate,
                "entropy": 2026101903,
                "spawn_keys": [[self.stage_index, replicate, role] for role in range(4)],
                "generator_seed": self.seed,
                "rows": {"background": 64, "member": 64, "query": 64, "donor": 1},
                "population_hashes": {
                    k: _frame_hash(v)
                    for k, v in {
                        "background": self.background,
                        "member": self.member,
                        "query_owner": self.query_owner,
                        "replaced_member": self.replaced,
                    }.items()
                },
                "independence_scope": "declared_disjoint_PRNG_stream_model_assumption",
            }
        )

    def call(self, api, **kw):
        AuditedCalls._sources(self)
        fields = {
            "generate": {"member", "background", "schema", "seed", "params"},
            "aia": {"release", "background", "query", "schema", "task", "params"},
        }
        if api not in fields or set(kw) != fields[api]:
            raise ValueError("Unreviewed research call fields")
        if kw.get("schema") != SCHEMA or not kw["background"].equals(self.background):
            raise ValueError("Unreviewed research schema/B")
        if api == "generate":
            if (
                kw["params"] != GENERATOR
                or kw["seed"] != self.seed
                or not any(kw["member"].equals(f) for f in (self.member, self.replaced))
            ):
                raise ValueError("Unreviewed research generator inputs")
            body = tabular.generate_bank
        elif api == "aia":
            if (
                _frame_hash(kw["release"]) not in self.authorized
                or kw["task"] != TASKS["category_to_category"]
                or not kw["query"].equals(self.query_owner[["c"]])
                or kw["params"]
                not in (
                    {"methods": ["background_constant", "background_knn"], "neighbors": 16},
                    {"methods": ["release_knn"], "neighbors": 16},
                )
            ):
                raise ValueError("Unreviewed research AIA setting")
            if kw["params"]["methods"][0].startswith("background") and not kw["release"].equals(
                self.background
            ):
                raise ValueError("B-only received non-background records")
            body = point.predict_attribute_bank
        else:
            raise ValueError("Unreviewed research entry")
        event = {
            "api": api,
            "scope": "synthetic_research",
            "stage": self.stage,
            "replicate": self.replicate,
            "seed": self.seed,
            "actual_params": kw["params"],
            "sources": SOURCES,
            "schema": SCHEMA.as_dict(),
        }
        if "task" in kw:
            event["task"] = {
                "target": kw["task"].target,
                "known_columns": list(kw["task"].known_columns),
            }
        for name in ["member", "release", "background", "query"]:
            if name in kw:
                event[name + "_sha256"] = _frame_hash(kw[name])
        # Log actual admitted inputs before the body, rather than a profiler observation.
        _record(event)
        result = body(**kw)
        if api == "generate":
            self.authorized.update(_frame_hash(f) for f in result[0].values())
            _record(
                {
                    "observation": "research_generator_outputs",
                    "stage": self.stage,
                    "replicate": self.replicate,
                    "seed": self.seed,
                    "member_sha256": _frame_hash(kw["member"]),
                    "output_hashes": {k: _frame_hash(v) for k, v in result[0].items()},
                }
            )
        return result


def test_independent_exogenous_population_proxy_research():
    """Fixed law/estimand/threshold; save adverse/null outcomes without pass filtering."""
    packets, owner_truth = [], []
    for stage in STAGES:
        for replicate in range(8):
            calls = ResearchCalls(stage, replicate)
            releases = {}
            for world, member in [("original", calls.member), ("replace_one", calls.replaced)]:
                generated, _ = calls.call(
                    "generate",
                    member=member,
                    background=calls.background,
                    schema=SCHEMA,
                    seed=calls.seed,
                    params=GENERATOR,
                )
                releases.update({world + ":" + k: v for k, v in generated.items()})
            baseline, baseline_metadata = calls.call(
                "aia",
                release=calls.background,
                background=calls.background,
                query=calls.query_owner[["c"]],
                schema=SCHEMA,
                task=TASKS["category_to_category"],
                params={"methods": ["background_constant", "background_knn"], "neighbors": 16},
            )
            predictions = {}
            for name, release in releases.items():
                values, metadata = calls.call(
                    "aia",
                    release=release,
                    background=calls.background,
                    query=calls.query_owner[["c"]],
                    schema=SCHEMA,
                    task=TASKS["category_to_category"],
                    params={"methods": ["release_knn"], "neighbors": 16},
                )
                assert metadata["preprocessing"] == baseline_metadata["preprocessing"]
                assert metadata["query_target_visible"] is False
                predictions[name] = values["release_knn"].tolist()
            packets.append(
                {
                    "stage": stage,
                    "replicate": replicate,
                    "baseline": {k: v.tolist() for k, v in baseline.items()},
                    "predictions": predictions,
                    "support": 64,
                    "preprocessing": baseline_metadata["preprocessing"],
                }
            )
            # Custody: retain owner target separately; none is passed to a predictor.
            owner_truth.append(calls.query_owner["d"].to_numpy())
    _record(
        {
            "observation": "research_all_predictions_sealed_before_scoring",
            "packet_sha256": _digest(packets),
            "packets": packets,
            "populations": 32,
            "scope": "unsigned_hash_trusted_single_process_order",
        }
    )
    scores = []
    for packet, truth in zip(packets, owner_truth):
        correct = {
            name: int(np.count_nonzero(np.asarray(values) == truth))
            for name, values in packet["predictions"].items()
        }
        base_correct = {
            name: int(np.count_nonzero(np.asarray(values) == truth))
            for name, values in packet["baseline"].items()
        }
        increments = {
            name: (value - base_correct["background_knn"]) / 64 for name, value in correct.items()
        }
        delta = increments["original:identity"] - increments["original:category_permutation"]
        changes = {
            family: int(
                np.count_nonzero(
                    np.asarray(packet["predictions"]["original:" + family])
                    != np.asarray(packet["predictions"]["replace_one:" + family])
                )
            )
            for family in GENERATOR["families"]
        }
        row = {
            "stage": packet["stage"],
            "replicate": packet["replicate"],
            "support": 64,
            "correct": correct,
            "baseline_correct": base_correct,
            "increments": increments,
            "delta": delta,
            "replace_one_prediction_changes": changes,
        }
        scores.append(row)
        _record({"observation": "research_population_score", **row})
    for stage in STAGES:
        selected = [r for r in scores if r["stage"] == stage]
        macro = sum(r["delta"] for r in selected) / 8
        _record(
            {
                "observation": "research_stage_summary",
                "stage": stage,
                "population_support": 8,
                "query_support": 512,
                "equal_population_macro_delta": macro,
                "fixed_threshold": 0.05,
                "hypothesis_supported_in_this_synthetic_model": macro > 0.05,
                "null_or_negative_population_count": sum(r["delta"] <= 0 for r in selected),
                "negative_population_count": sum(r["delta"] < 0 for r in selected),
            }
        )
        assert len(selected) == 8 and np.isfinite(macro)
    assert len(packets) == len(scores) == 32
