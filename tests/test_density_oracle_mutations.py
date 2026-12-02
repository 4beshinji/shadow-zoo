"""Isolated negative controls for finite density equations, not method certification.

All formula edits live in temporary package copies. Expected values reuse the
committed scalar oracle; raw disagreement and ordering are separate observations.
Test-only source reviews describe intentional defects, never paper fidelity.
"""

from __future__ import annotations

import ast
import hashlib
import importlib.util
import json
import math
import os
import shutil
import subprocess
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

import pytest

MUTATIONS = ("bandwidth_power", "missing_log_n", "local_mean", "query_fit")
BANK = "tabular.py"
GAUSSIAN = "methods/mia/density_ratio/gaussian.py"
LOCAL = "methods/mia/local_influence/kde.py"
CONFIGURED = "methods/configured.py"
# Exact snippets/counts fail closed if the reviewed implementation changes.
_PATCHES = {
    "bandwidth_power": (
        ("tabular.py", "(2 * bandwidth**2)", "(2 * bandwidth)", 2),
        ("methods/mia/density_ratio/gaussian.py", "(2 * bandwidth**2)", "(2 * bandwidth)", 1),
        ("methods/mia/local_influence/kde.py", "(2 * bandwidth**2)", "(2 * bandwidth)", 1),
    ),
    "missing_log_n": (
        ("tabular.py", "            - np.log(len(reference))\n", "", 1),
        ("methods/mia/density_ratio/gaussian.py", "            - np.log(len(reference))\n", "", 1),
    ),
    "local_mean": (
        ("tabular.py", "cumulative[:, k - 1]", "(cumulative[:, k - 1] / k)", 1),
        (
            "methods/mia/local_influence/kde.py",
            "cumulative[:, k - 1]",
            "(cumulative[:, k - 1] / k)",
            1,
        ),
    ),
    "query_fit": (
        (
            "tabular.py",
            'name: fitted(tables["background"], schema, features, supplied.get(name))',
            'name: fitted(tables["query"], schema, features, supplied.get(name))',
            1,
        ),
        (
            "tabular.py",
            "fitted(background, schema, schema.columns, prepared",
            "fitted(query, schema, schema.columns, prepared",
            1,
        ),
        (
            "tabular.py",
            "fitted(background, schema, schema.numeric, prepared",
            "fitted(query, schema, schema.numeric, prepared",
            1,
        ),
        (
            "methods/configured.py",
            'tables["background"], schema, features, supplied.get(r["id"])',
            'tables["query"], schema, features, supplied.get(r["id"])',
            1,
        ),
        (
            "methods/configured.py",
            'fitted(background, schema, tuple(p["columns"]), prepared',
            'fitted(query, schema, tuple(p["columns"]), prepared',
            1,
        ),
    ),
}
_HISTORICAL_BASE_PINS = {
    "methods/configured.py": "f4b58b6ccb3fda70ab5220d70a460a05c5b6e8999682ba306984472154becae8",
    GAUSSIAN: "2dd4b1d5223aa895722a600c24486da081fdb52a6c6cbcf259326c309228e5d2",
    LOCAL: "8d3d69a86148aa8e35118769baed28684632882468991a28193e085547c488cc",
    "tabular.py": "6e3afcb2caca867d6efa90a979d426d031b5785b3e22b06b555b96283beab33a",
}  # populated statically before review, never inferred during execution


# Fixed before execution after the 2026-10-20 fixture source review.
_BASE_PINS = {
    "methods/configured.py": "2baa29e1301c106447d3b7b1caae0dc9d3c05ad5aac488313e3b97d47e30a5bd",
    "methods/mia/density_ratio/gaussian.py": (
        "5ad5e69374d0d54029370a261dde27b7b7061091dbc142e4ce2b3e84b340a15f"
    ),
    "methods/mia/local_influence/kde.py": (
        "35fc64bc3b3ee2e62a910676d186be8e9ef1c93805e17d1f76f40a4b3dbd8694"
    ),
    "tabular.py": "6e3afcb2caca867d6efa90a979d426d031b5785b3e22b06b555b96283beab33a",
}
_HISTORICAL_MUTANT_PINS = {
    "bandwidth_power": {
        "methods/configured.py": "f4b58b6ccb3fda70ab5220d70a460a05c5b6e8999682ba306984472154becae8",
        GAUSSIAN: "bad4e8cc281a30dd00ea2ed4edff6d968b1429d3cb95a2335e79fcfbfc4bf628",
        LOCAL: "1aa55d6a119882ee072f2a9b7992046f56a38d2986b58a5c49d62733b6fcf481",
        "tabular.py": "8a9679eb26875332d925d8262f1df21c3f420a458a0eb85cf64ddb4240aa977e",
    },
    "missing_log_n": {
        "methods/configured.py": "f4b58b6ccb3fda70ab5220d70a460a05c5b6e8999682ba306984472154becae8",
        GAUSSIAN: "1454dea69e180a1b55029ee0c3df6b4e225baee6a44167b9821d51a5558196c8",
        LOCAL: "8d3d69a86148aa8e35118769baed28684632882468991a28193e085547c488cc",
        "tabular.py": "d087ddb8556adfffccbc1c3eb661f0c4215016c21919aac2c607d123c8c86c37",
    },
    "local_mean": {
        "methods/configured.py": "f4b58b6ccb3fda70ab5220d70a460a05c5b6e8999682ba306984472154becae8",
        GAUSSIAN: "2dd4b1d5223aa895722a600c24486da081fdb52a6c6cbcf259326c309228e5d2",
        LOCAL: "783c59fe967cff95c3ff3c07cd6c61ddea02de7d0cf5d188d1ba26f6a711b52b",
        "tabular.py": "140d431ed8f5e14fbc189ee4a6a3d6d4566d689b764f96798528269f4cee6ac3",
    },
    "query_fit": {
        "methods/configured.py": "060c11533e5065894bb7798354532ade15014ab19e01e6d444d96c9f2250af9f",
        GAUSSIAN: "2dd4b1d5223aa895722a600c24486da081fdb52a6c6cbcf259326c309228e5d2",
        LOCAL: "8d3d69a86148aa8e35118769baed28684632882468991a28193e085547c488cc",
        "tabular.py": "126765094293643399fa3c1efddaac90b13746c602e221fce8c89188b22b70c4",
    },
}


# Fixed before execution after the 2026-10-20 fixture source review.
_MUTANT_PINS = {
    "bandwidth_power": {
        "methods/configured.py": "2baa29e1301c106447d3b7b1caae0dc9d3c05ad5aac488313e3b97d47e30a5bd",
        "methods/mia/density_ratio/gaussian.py": (
            "9d323bb275334c7a768cfaffe978eed88b68a39b23701ed0580cad745c86997c"
        ),
        "methods/mia/local_influence/kde.py": (
            "b41807e1d33b0f18af8cd46ed4b6d80bdcc6bed6ed8af30f06edcc92ffb0fb3b"
        ),
        "tabular.py": "8a9679eb26875332d925d8262f1df21c3f420a458a0eb85cf64ddb4240aa977e",
    },
    "missing_log_n": {
        "methods/configured.py": "2baa29e1301c106447d3b7b1caae0dc9d3c05ad5aac488313e3b97d47e30a5bd",
        "methods/mia/density_ratio/gaussian.py": (
            "3cd168fadd632a48cb697e5be394578c6d58a549497d3bb5d044a09efebba0fd"
        ),
        "methods/mia/local_influence/kde.py": (
            "35fc64bc3b3ee2e62a910676d186be8e9ef1c93805e17d1f76f40a4b3dbd8694"
        ),
        "tabular.py": "d087ddb8556adfffccbc1c3eb661f0c4215016c21919aac2c607d123c8c86c37",
    },
    "local_mean": {
        "methods/configured.py": "2baa29e1301c106447d3b7b1caae0dc9d3c05ad5aac488313e3b97d47e30a5bd",
        "methods/mia/density_ratio/gaussian.py": (
            "5ad5e69374d0d54029370a261dde27b7b7061091dbc142e4ce2b3e84b340a15f"
        ),
        "methods/mia/local_influence/kde.py": (
            "548cef9a0a13461b7cbb561844a55dca3e5e358f0a691ca3b1740780882a87a8"
        ),
        "tabular.py": "140d431ed8f5e14fbc189ee4a6a3d6d4566d689b764f96798528269f4cee6ac3",
    },
    "query_fit": {
        "methods/configured.py": "680d08396ab22ada10013fbbac704db07131a6adaea721b5818acb7b48c81cbc",
        "methods/mia/density_ratio/gaussian.py": (
            "5ad5e69374d0d54029370a261dde27b7b7061091dbc142e4ce2b3e84b340a15f"
        ),
        "methods/mia/local_influence/kde.py": (
            "35fc64bc3b3ee2e62a910676d186be8e9ef1c93805e17d1f76f40a4b3dbd8694"
        ),
        "tabular.py": "126765094293643399fa3c1efddaac90b13746c602e221fce8c89188b22b70c4",
    },
}
_ORACLE_PIN = "2921789f50efc3cd785483b9f1cd81669f207871a31a4284d36992ca568230c8"
TOL = {"rel_tol": 1e-12, "abs_tol": 1e-12}


@dataclass(frozen=True)
class Case:
    name: str
    mutation: str
    operation: str
    reference: tuple[tuple[float, ...], ...]
    release: tuple[tuple[float, ...], ...]
    queries: tuple[tuple[float, ...], ...]
    bandwidth: float
    neighbors: int
    changed: bool
    control: str = "active"
    rank_equal_required: bool = False


def _cases() -> tuple[Case, ...]:
    reference = ((-2.0,), (0.5,), (3.0,))
    release = ((2.0,), (-1.0,), (0.0,))
    queries = ((0.25,), (1.0,), (0.25,))
    rows = []
    for h in (0.5, 2.0, 1.0):
        for operation in ("gaussian", "local"):
            rows.append(
                Case(
                    f"{operation}-bandwidth-{h}",
                    "bandwidth_power",
                    operation,
                    reference,
                    release,
                    queries,
                    h,
                    2,
                    h != 1.0,
                    "active" if h != 1 else "h1_no_effect",
                )
            )
    for n in (3, 1):
        for operation in ("gaussian", "local"):
            rows.append(
                Case(
                    f"{operation}-logn-{n}",
                    "missing_log_n",
                    operation,
                    ((0.0,),) * n,
                    release,
                    queries,
                    0.5,
                    2,
                    n > 1,
                    "active" if n > 1 else "n1_no_effect",
                    operation == "gaussian",
                )
            )
    for k in (1, 2, 3):
        rows.append(
            Case(
                f"local-mean-{k}",
                "local_mean",
                "local",
                reference,
                release,
                queries,
                0.5,
                k,
                k > 1,
                "active" if k > 1 else "k1_no_effect",
                True,
            )
        )
    background = ((-2.0,), (0.0,), (2.0,))
    samples = tuple((x,) for x in (-3.0, -2.0, -1.0, -0.5, 0.0, 0.5, 1.0, 2.0, 3.0, 4.0))
    query = ((-0.5,), (1.5,), (1.5,))
    for mutation in MUTATIONS:
        for operation in ("pipeline_density", "pipeline_local"):
            changed = not (mutation == "local_mean" and operation == "pipeline_density")
            rows.append(
                Case(
                    f"{operation}-{mutation}",
                    mutation,
                    operation,
                    background,
                    samples,
                    query,
                    0.75,
                    10,
                    changed,
                    "active" if changed else "unaffected_method",
                    mutation in {"local_mean", "missing_log_n"}
                    and operation == "pipeline_density"
                    or mutation == "local_mean",
                )
            )
    rows.append(
        Case(
            "equal-count-logratio-cancellation",
            "missing_log_n",
            "pipeline_density",
            background,
            ((-1.0,), (0.5,), (3.0,)),
            query,
            0.75,
            1,
            False,
            "equal_count_cancellation",
            True,
        )
    )
    for operation in ("pipeline_density", "pipeline_local"):
        rows.append(
            Case(
                f"{operation}-same-scale-query-fit",
                "query_fit",
                operation,
                background,
                samples,
                ((1.0,), (3.0,), (5.0,)),
                0.75,
                10,
                False,
                "equal_scale_translation_only",
                True,
            )
        )
    return tuple(rows)


CASES = _cases()


def _digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _oracle():
    path = Path(__file__).with_name("oracles") / "density_scalar.py"
    assert _digest(path) == _ORACLE_PIN
    spec = importlib.util.spec_from_file_location("g07_committed_scalar_oracle", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _expected(case: Case) -> list[float]:
    oracle = _oracle()
    r, c, q = case.reference, case.release, case.queries
    if case.operation.startswith("pipeline"):
        mean = math.fsum(row[0] for row in r) / len(r)
        scale = math.sqrt(math.fsum((row[0] - mean) ** 2 for row in r) / len(r)) or 1.0
        r, c, q = (tuple(((row[0] - mean) / scale,) for row in table) for table in (r, c, q))
    if case.operation == "gaussian":
        return [oracle.isotropic_log_density(row, r, case.bandwidth) for row in q]
    if case.operation == "pipeline_density":
        return [
            oracle.isotropic_log_density(row, c, case.bandwidth)
            - oracle.isotropic_log_density(row, r, case.bandwidth)
            for row in q
        ]
    h = (len(r) * 3 / 4) ** (-1 / 5) if case.operation == "pipeline_local" else case.bandwidth
    return oracle.add_one_log_ratios(r, c, q, (case.neighbors,), h)[case.neighbors]


def _ranks(values: list[float]) -> tuple[int, ...]:
    # Pairwise order/ties, not production rankdata or a query-normalized score.
    return tuple(
        0 if math.isclose(a, b, **TOL) else 1 if a > b else -1
        for i, a in enumerate(values)
        for b in values[i + 1 :]
    )


NEGATIVE_REVIEW_SPEC = b"""
Zoo-original G07 finite negative-control specification, revision 20261020-v2.
Use only the exact Case arrays, operations, bandwidths and neighbor counts from
_cases. The baseline and four _PATCHES transformations have separately fixed source
hashes. Compare raw values and ties/order to the committed standard-library scalar
oracle. Defects are intentional; this admission is not paper fidelity or production
approval. B/query role corruption is a negative control, never a valid preprocessing
policy. Stale source declarations must be rejected before an output is returned.
"""


def _negative_review(configured, request: dict, schema, package: Path, mutation: str) -> dict:
    from shadow_zoo.audit_contracts import SEMANTIC_ITEMS
    from shadow_zoo.method_audit import contract_hash

    contract = configured.setting_contract(request, schema, "mia")
    locations = [
        {"path": "tabular.py", "symbol": "predict_bank"},
        {"path": "methods/configured.py", "symbol": "predict_mia_bank"},
    ]
    findings = {
        "game": "Finite scalar density diagnostic; no privacy or tournament claim.",
        "inputs": "Exactly the declared Case arrays and one-column visible tables.",
        "schema_role": "Ordered numeric x schema; release, background and queries stay distinct.",
        "preprocessing": "B-only fit except the explicitly defective query_fit negative control.",
        "fit_sample_predict": "Only the existing explicit _PATCHES transform this temporary copy.",
        "scale": "Raw native values; intentional errors are compared with the scalar oracle.",
        "ties": "Raw equality and pairwise ordering are separate fixed assertions.",
        "fallback": "No alternate estimator or permissive source check is supplied.",
        "dependencies": "Original full source closure, fixed mutation pins and locked libraries.",
        "differences": "Deliberately defective negative fixture or baseline: " + mutation,
    }
    review = {
        "review_id": "negative_fixture",
        "parent_review_id": None,
        "reviewer": "2026-10-20 finite negative fixture source comparison",
        "reviewed_on": "2026-10-20",
        "claim_scope": "project_original",
        "scope_reason": None,
        "verdict": "first_party_original",
        "comparison_status": "verified",
        "primary_references": [
            {
                "reference_id": "negative-spec",
                "kind": "original_spec",
                "locator": "tests/test_density_oracle_mutations.py:NEGATIVE_REVIEW_SPEC",
                "sha256": hashlib.sha256(NEGATIVE_REVIEW_SPEC).hexdigest(),
                "acquisition_status": "acquired",
                "artifact_integrity": {
                    "status": "verified",
                    "evidence_ref": "literal:negative-spec",
                    "reason": "Literal original negative-control specification.",
                },
                "spec_id": "G07-negative-fixture",
                "revision": "20261020-v2",
                "sections": ["explicit_defects"],
                "symbols": ["_PATCHES", "Case", "_cases"],
            }
        ],
        "implementation_symbols": locations,
        "semantics": {
            name: {
                "status": "verified",
                "finding": findings[name],
                "reason": None,
                "reference_locators": [
                    {"reference_id": "negative-spec", "location": "explicit_defects"}
                ],
                "implementation_locators": locations,
            }
            for name in SEMANTIC_ITEMS
        },
        "runtime_sources": [
            {"path": p.relative_to(package).as_posix(), "sha256": _digest(p)}
            for p in sorted(package.rglob("*.py"))
        ],
        "dynamic": {
            "required": False,
            "status": "not_required",
            "reason": "Finite fixture admission; raw/oracle comparisons run separately.",
            "evidence_refs": [],
        },
    }
    return {
        "schema_version": "method-connection-audit-v2",
        "methods": {
            configured.review_key(contract): {
                "contract_sha256": contract_hash(contract),
                "reviews": ["negative_fixture"],
            }
        },
        "reviews": {"negative_fixture": review},
    }


def _actual_rows(payload: dict) -> dict:
    import numpy as np
    import pandas as pd

    from shadow_zoo import tabular
    from shadow_zoo.contracts import TableSchema
    from shadow_zoo.methods import configured
    from shadow_zoo.methods.mia.density_ratio.gaussian import gaussian_log_density
    from shadow_zoo.methods.mia.local_influence.kde import local_influence

    result = {}
    schema = TableSchema(("x",), ("x",), ())
    for item in payload["cases"]:
        case = Case(
            **{
                **item,
                "reference": tuple(map(tuple, item["reference"])),
                "release": tuple(map(tuple, item["release"])),
                "queries": tuple(map(tuple, item["queries"])),
            }
        )
        r, c, q = [np.array(x) for x in (case.reference, case.release, case.queries)]
        if case.operation == "gaussian":
            bank = tabular.gaussian_log_density(q, r, case.bandwidth)
            method = gaussian_log_density(q, r, case.bandwidth)
            circular = configured.gaussian_log_density is tabular.gaussian_log_density
        elif case.operation == "local":
            bank = tabular.local_influence(r, c, q, (case.neighbors,), case.bandwidth)[
                case.neighbors
            ]
            method = local_influence(r, c, q, (case.neighbors,), case.bandwidth)[case.neighbors]
            circular = configured.local_influence is tabular.local_influence
        else:
            density = case.operation == "pipeline_density"
            label = "full_density" if density else "gen_lra_onehot_k10"
            operation = "gaussian_logratio" if density else "local_influence"
            parameters = {"columns": ["x"], "bandwidth": 0.75 if density else "normal_reference"}
            if not density:
                parameters["neighbors"] = case.neighbors
            request = {"id": label, "method": "tabular.mia." + operation, "parameters": parameters}
            frames = [pd.DataFrame(a, columns=["x"]) for a in (c, r, q)]
            document = _negative_review(
                configured, request, schema, Path(tabular.__file__).parent, payload["mutation"]
            )
            bank = tabular.predict_bank(*frames, schema, {"methods": [label]})[0][label]
            method, detail = configured.predict_mia_bank(
                *frames, schema, {"methods": [request], "static_audit": document}
            )
            method = method[label]
            circular = (
                configured.gaussian_log_density is tabular.gaussian_log_density
                if density
                else configured.local_influence is tabular.local_influence
            )
            assert detail["static_audit"]["verified_source_files"] == payload["source_count"]
            # Keep the source guard active: a deliberately stale review must fail.
            document["reviews"]["negative_fixture"]["runtime_sources"][0]["sha256"] = "0" * 64
            with pytest.raises(ValueError, match="Audited implementation source changed"):
                configured.predict_mia_bank(
                    *frames, schema, {"methods": [request], "static_audit": document}
                )
        result[case.name] = {
            "bank": bank.tolist(),
            "method": method.tolist(),
            "circular_shared_helper": circular,
        }
    return result


def _child(payload: dict) -> None:
    import importlib.abc

    class BlockCup(importlib.abc.MetaPathFinder):
        def find_spec(self, fullname, *args):
            if fullname == "pwscup" or fullname.startswith("pwscup."):
                raise AssertionError("Cup imports forbidden")

    sys.meta_path.insert(0, BlockCup())
    values = _actual_rows(payload)
    origins = {
        name: str(Path(module.__file__).resolve())
        for name, module in sys.modules.items()
        if (name == "shadow_zoo" or name.startswith("shadow_zoo."))
        and getattr(module, "__file__", None)
    }
    assert all(Path(path).is_relative_to(Path(payload["root"])) for path in origins.values())
    assert not any(name == "pwscup" or name.startswith("pwscup.") for name in sys.modules)
    print(json.dumps({"rows": values, "origins": origins}, allow_nan=False))


@pytest.fixture(scope="module")
def mutation_matrix(tmp_path_factory):
    import shadow_zoo

    original = Path(shadow_zoo.__file__).parent
    before = {p.relative_to(original).as_posix(): _digest(p) for p in original.rglob("*.py")}
    assert all(before[name] == sha for name, sha in _BASE_PINS.items())
    assert (
        hashlib.sha256(
            json.dumps(before, sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest()
        == "beef8d066de112bdab3d23b7ada0c0e1d980a7a27be57ead40883dceca4f64d5"
    )
    data = {}
    for mutation in ("baseline", *MUTATIONS):
        root = tmp_path_factory.mktemp("g07_" + mutation) / "shadow_zoo"
        shutil.copytree(original, root, ignore=shutil.ignore_patterns("__pycache__"))
        for name, old, new, count in _PATCHES.get(mutation, ()):
            path = root / name
            text = path.read_text()
            assert text.count(old) == count, (mutation, name, old)
            path.write_text(text.replace(old, new))
        for name, sha in _MUTANT_PINS.get(mutation, _BASE_PINS).items():
            assert _digest(root / name) == sha
        selected = (
            CASES
            if mutation == "baseline"
            else tuple(case for case in CASES if case.mutation == mutation)
        )
        payload = {
            "mutation": mutation,
            "root": str(root),
            "source_count": len(before),
            "cases": [asdict(case) for case in selected],
        }
        paths = [str(root.parent)] + [p for p in sys.path if "site-packages" in p]
        script = (
            "import json,runpy,sys;sys.path[:0]=json.loads(sys.argv[1]);"
            "scope=runpy.run_path(sys.argv[2]);scope['_child'](json.loads(sys.argv[3]))"
        )
        env = {k: v for k, v in os.environ.items() if k not in {"PYTHONPATH", "PYTHONHOME"}}
        completed = subprocess.run(
            [
                sys.executable,
                "-I",
                "-S",
                "-B",
                "-c",
                script,
                json.dumps(paths),
                str(Path(__file__).resolve()),
                json.dumps(payload),
            ],
            cwd=root.parent,
            env=env,
            text=True,
            capture_output=True,
            check=False,
            timeout=120,
        )
        assert completed.returncode == 0, completed.stdout + completed.stderr
        data[mutation] = json.loads(completed.stdout)
        assert {p.relative_to(root).as_posix(): _digest(p) for p in root.rglob("*.py")} == {
            **before,
            **_MUTANT_PINS.get(mutation, {}),
        }
    yield data
    assert before == {
        p.relative_to(original).as_posix(): _digest(p) for p in original.rglob("*.py")
    }
    assert _digest(Path(__file__).with_name("oracles") / "density_scalar.py") == _ORACLE_PIN


@pytest.mark.parametrize("case", CASES, ids=lambda case: case.name)
def test_raw_rank_and_circular_comparisons(case, mutation_matrix, record_property):
    expected = _expected(case)
    baseline = mutation_matrix["baseline"]["rows"][case.name]
    mutant = mutation_matrix[case.mutation]["rows"][case.name]
    for side in ("bank", "method"):
        assert all(math.isclose(a, b, **TOL) for a, b in zip(baseline[side], expected, strict=True))
        changed = any(
            not math.isclose(a, b, **TOL) for a, b in zip(mutant[side], expected, strict=True)
        )
        assert changed is case.changed, (case, side, mutant[side], expected)
        if case.rank_equal_required:
            assert _ranks(mutant[side]) == _ranks(expected)
    assert all(
        math.isclose(a, b, **TOL) for a, b in zip(mutant["bank"], mutant["method"], strict=True)
    )
    assert mutant["circular_shared_helper"]
    record_property(
        "mutation_observation",
        json.dumps(
            {
                "case": case.name,
                "mutation": case.mutation,
                "control": case.control,
                "raw_oracle_rejects": case.changed,
                "raw_max_abs_error": max(
                    abs(a - b) for a, b in zip(mutant["bank"], expected, strict=True)
                ),
                "rank_equal": _ranks(mutant["bank"]) == _ranks(expected),
                "legacy_equals_configured_or_parallel_body": True,
                "mutation_detection_evidence": case.changed and case.control == "active",
                "baseline": baseline["bank"],
                "mutant": mutant["bank"],
                "oracle": expected,
                "scope": "finite negative fixture; no production/paper fidelity certification",
            }
        ),
    )


@pytest.mark.parametrize("mutation", MUTATIONS)
def test_each_mutation_has_active_oracle_rejection_and_non_detection_controls(
    mutation, mutation_matrix
):
    rows = [case for case in CASES if case.mutation == mutation]
    assert any(case.changed and case.control == "active" for case in rows)
    assert any(not case.changed and case.control != "active" for case in rows)
    assert mutation_matrix[mutation]["rows"]


def test_oracle_is_the_committed_standard_library_implementation():
    path = Path(__file__).with_name("oracles") / "density_scalar.py"
    assert _digest(path) == _ORACLE_PIN
    imports = {
        node.module if isinstance(node, ast.ImportFrom) else item.name
        for node in ast.walk(ast.parse(path.read_text()))
        if isinstance(node, (ast.Import, ast.ImportFrom))
        for item in node.names
    }
    assert imports == {"__future__", "math", "decimal"}
