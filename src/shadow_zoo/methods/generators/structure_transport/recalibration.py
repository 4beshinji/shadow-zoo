"""Post-generation calibration hypotheses using permitted generation cohorts.

Calibration targets the caller's member cohort, not leaderboard values or attack
labels. A fitted source Cox predictor and outcome tuples are proxy invariants;
none of these operations guarantees preservation of official utility or rarity.
Outcome-tuple multisets determine unconditional empirical event/censor curves,
but do not preserve curves conditioned on changed covariates or rare membership."""

from __future__ import annotations

from itertools import product

import numpy as np
import pandas as pd

import shadow_zoo.methods.generators.noise_rounding.processing as bank
from shadow_zoo.methods.common.tabular import validate_visible
from shadow_zoo.methods.generators.rare_survival.processing import tail_stratum
from shadow_zoo.methods.generators.structure_transport.cox_nullspace import (
    COX_COLUMNS,
    FEATURES,
    _frame,
)

MECHANISMS = (
    "recalibrated_marginal",
    "recalibrated_covariance",
    "recalibrated_pipeline",
)


STEPS = ("marginal", "covariance", "cox_risk", "outcome_rank")


_HIDDEN = {
    "query",
    "queries",
    "target_query",
    "membership",
    "target_membership",
    "truth",
    "attack_truth",
    "rare_truth",
}


def recipes(seeds: tuple[int, ...] = (26100731, 26100732)) -> list[dict]:
    """Declare initial batch inputs; validation accepts further legal settings."""
    orders = (
        ["marginal", "covariance"],
        ["covariance", "marginal"],
        ["marginal", "covariance", "cox_risk", "outcome_rank"],
        ["covariance", "cox_risk", "marginal", "outcome_rank"],
        ["outcome_rank", "cox_risk", "covariance", "marginal"],
        ["covariance", "marginal", "outcome_rank", "cox_risk"],
    )
    result = []
    for kind, scale, quantile, seed in product(
        ("gaussian_noise", "smoothed_bootstrap"),
        (0.03, 0.15),
        (None, 0.95),
        seeds,
    ):
        base = {"mechanism": kind, "scale": scale}
        if kind == "gaussian_noise":
            base["scope"] = "clinical"
        common = {"base": base, "tail_quantile": quantile, "seed": seed}
        for mechanism in MECHANISMS[:2]:
            result.append({"mechanism": mechanism, **common, "base": base.copy()})
        for steps in orders:
            result.append(
                {"mechanism": MECHANISMS[2], **common, "base": base.copy(), "steps": steps.copy()}
            )
    return result


def _reject_hidden(value: object) -> None:
    if isinstance(value, dict):
        for key, child in value.items():
            if not isinstance(key, str) or key in _HIDDEN or key.endswith("_truth"):
                raise ValueError("Generation input contains a forbidden label/query field")
            _reject_hidden(child)
    elif isinstance(value, (list, tuple)):
        for child in value:
            _reject_hidden(child)


def validate_recipe(recipe: dict) -> None:
    """Check exact recipe fields and independently validate the base operation."""
    if not isinstance(recipe, dict):
        raise ValueError("Recipe must be a dictionary")
    _reject_hidden(recipe)
    kind = recipe.get("mechanism")
    expected = {"mechanism", "seed", "base", "tail_quantile"}
    if kind == "recalibrated_pipeline":
        expected.add("steps")
    if kind not in MECHANISMS or set(recipe) != expected:
        raise ValueError("Unknown recalibration recipe fields")
    if type(recipe["seed"]) is not int or not 0 <= recipe["seed"] < 2**32:
        raise ValueError("Invalid recalibration seed")
    quantile = recipe["tail_quantile"]
    if quantile is not None and (
        type(quantile) not in (int, float) or not np.isfinite(quantile) or not 0 < quantile < 1
    ):
        raise ValueError("Invalid tail quantile")
    base = recipe["base"]
    if not isinstance(base, dict) or "seed" in base:
        raise ValueError("Base operation requires a derived seed")
    if base.get("mechanism") not in bank.MECHANISMS:
        raise ValueError("Base operation must be a first-wave generation operation")
    bank.validate_recipe({**base, "seed": recipe["seed"]})
    if kind == "recalibrated_pipeline":
        steps = recipe["steps"]
        if not isinstance(steps, list) or not steps or any(step not in STEPS for step in steps):
            raise ValueError("Invalid recalibration steps")


def _symmetric_power(matrix: np.ndarray, exponent: float) -> tuple[np.ndarray, int]:
    values, vectors = np.linalg.eigh((matrix + matrix.T) / 2)
    tolerance = max(float(np.max(values)), 1.0) * 1e-12
    positive = values > tolerance
    powers = np.zeros_like(values)
    powers[positive] = values[positive] ** exponent
    return (vectors * powers) @ vectors.T, int(positive.sum())


def _covariance(values: np.ndarray) -> np.ndarray:
    centered = values - values.mean(axis=0)
    return centered.T @ centered / len(values)


def _metrics(frame: pd.DataFrame, source: pd.DataFrame, beta: pd.Series | None) -> dict:
    columns = list(bank.CLINICAL)
    values, reference = frame[columns].to_numpy(float), source[columns].to_numpy(float)
    covariance = _covariance(reference)
    outcomes = list(bank.OUTCOMES)
    result = {
        "clinical_mean_max_abs_error": float(np.max(np.abs(values.mean(0) - reference.mean(0)))),
        "clinical_covariance_relative_frobenius_error": float(
            np.linalg.norm(_covariance(values) - covariance)
            / max(float(np.linalg.norm(covariance)), 1e-12)
        ),
        "clinical_marginal_max_abs_error": float(
            np.max(np.abs(np.sort(values, axis=0) - np.sort(reference, axis=0)))
        ),
        "outcome_tuple_multiset_preserved": sorted(map(tuple, frame[outcomes].to_numpy()))
        == sorted(map(tuple, source[outcomes].to_numpy())),
    }
    if beta is not None:
        result["source_cox_linear_predictor_max_abs_error"] = float(
            np.max(
                np.abs(
                    (_frame(frame) - _frame(source)).to_numpy()
                    @ beta.loc[list(COX_COLUMNS)].to_numpy()
                )
            )
        )
    return result


def _fit_cox(source: pd.DataFrame) -> pd.Series:
    from lifelines import CoxPHFitter

    fit = _frame(source).assign(time=source.time.to_numpy(), onset=source.onset.to_numpy())
    return CoxPHFitter(penalizer=0.01).fit(fit, duration_col="time", event_col="onset").params_


def transform(
    member: pd.DataFrame, background: pd.DataFrame, config: dict, recipe: dict
) -> tuple[pd.DataFrame, dict]:
    """Generate, calibrate against source invariants, then audit schema effects.

    Tail groups use the original member's background Mahalanobis proxy. Groups
    remain fixed through the pipeline; the final audit reports reassignment.
    A covariance operation can retain residual error when its input lacks rank.
    """
    validate_visible(member, bank.COLUMNS)
    validate_visible(background, bank.COLUMNS)
    validate_recipe(recipe)
    _reject_hidden(config)
    if len(member) < 2 or len(background) < 2:
        raise ValueError("Recalibration needs at least two member/background rows")
    source, reference = bank.canonical_rows(member), bank.canonical_rows(background)
    seed = int(np.random.SeedSequence([recipe["seed"], 0]).generate_state(1)[0])
    result, base_audit = bank.generate(source, reference, config, {**recipe["base"], "seed": seed})
    steps = recipe.get(
        "steps", ["marginal" if recipe["mechanism"] == "recalibrated_marginal" else "covariance"]
    )
    beta = _fit_cox(source) if {"cox_risk", "outcome_rank"}.intersection(steps) else None
    quantile = recipe["tail_quantile"]
    tail = (
        np.zeros(len(source), dtype=bool)
        if quantile is None
        else tail_stratum(source, reference, quantile)
    )
    groups = [np.flatnonzero(tail == value) for value in (False, True) if np.any(tail == value)]
    clinical = list(bank.CLINICAL)
    audit = {
        "recipe": recipe,
        "recipe_id": bank.recipe_id(recipe),
        "generation_truth_used": False,
        "official_utility_preservation_claimed": False,
        "tail_definition": "source_background_Mahalanobis_quantile_proxy",
        "tail_rows": int(tail.sum()),
        "base_audit": base_audit,
        "steps": [],
        "base_metrics": _metrics(result, source, beta),
        "schema_policy": "base_schema_processing_then_final_ranges_clip_and_age_rounding",
    }
    for step in steps:
        detail = {"step": step}
        if step == "marginal":
            for rows in groups:
                for column in clinical:
                    order = rows[np.argsort(result.iloc[rows][column], kind="stable")]
                    result.loc[order, column] = np.sort(source.iloc[rows][column].to_numpy())
        elif step == "covariance":
            ranks = []
            for rows in groups:
                values = result.iloc[rows][clinical].to_numpy(float)
                target = source.iloc[rows][clinical].to_numpy(float)
                inverse, rank = _symmetric_power(_covariance(values), -0.5)
                root, target_rank = _symmetric_power(_covariance(target), 0.5)
                result.loc[rows, clinical] = (
                    values - values.mean(0)
                ) @ inverse @ root + target.mean(0)
                ranks.append({"rows": len(rows), "input_rank": rank, "target_rank": target_rank})
            detail["group_ranks"] = ranks
        elif step == "cox_risk":
            values = _frame(result).loc[:, FEATURES].to_numpy(float)
            drift = (_frame(result) - _frame(source)).to_numpy() @ beta.loc[list(COX_COLUMNS)]
            scale = np.maximum(_frame(source).loc[:, FEATURES].std(ddof=0).to_numpy(), 1e-8)
            coefficient = beta.loc[list(FEATURES)].to_numpy()
            gradient = coefficient * scale
            norm = float(gradient @ gradient)
            if norm <= 1e-12 or not np.isfinite(norm):
                raise ValueError("Degenerate source Cox gradient")
            values -= (np.asarray(drift) / norm)[:, None] * gradient * scale
            for index, feature in enumerate(FEATURES):
                column = feature.removeprefix("log_")
                result[column] = (
                    np.exp(values[:, index]) if feature.startswith("log_") else values[:, index]
                )
            detail["risk_model"] = "source_Cox_penalizer_0.01"
        elif step == "outcome_rank":
            original_risk = _frame(source).to_numpy() @ beta.loc[list(COX_COLUMNS)].to_numpy()
            current_risk = _frame(result).to_numpy() @ beta.loc[list(COX_COLUMNS)].to_numpy()
            for rows in groups:
                donors = rows[np.argsort(original_risk[rows], kind="stable")]
                recipients = rows[np.argsort(current_risk[rows], kind="stable")]
                result.loc[recipients, list(bank.OUTCOMES)] = source.iloc[donors][
                    list(bank.OUTCOMES)
                ].to_numpy()
            detail["preserved_quantity"] = "source_outcome_tuple_multiset_within_source_tail_group"
        detail["metrics"] = _metrics(result, source, beta)
        detail["group_metrics"] = [
            _metrics(result.iloc[rows], source.iloc[rows], beta) for rows in groups
        ]
        audit["steps"].append(detail)
    before = result.copy(deep=True)
    audit["before_schema_metrics"] = _metrics(before, source, beta)
    for column, limits in config["schema"]["ranges"].items():
        result[column] = result[column].clip(*limits)
    result["age"] = result.age.round().clip(*config["population"]["age_range"]).astype(int)
    validate_visible(result, bank.COLUMNS)
    if not result.onset.add(result.death).le(1).all():
        raise ValueError("Generated contradictory outcome flags")
    audit["schema_changed_cells"] = int((result != before).to_numpy().sum())
    audit["after_schema_metrics"] = _metrics(result, source, beta)
    if quantile is not None:
        audit["tail_proxy_changed_rows"] = int(
            np.sum(tail_stratum(result, reference, quantile) != tail)
        )
    return result.loc[:, bank.COLUMNS], audit
