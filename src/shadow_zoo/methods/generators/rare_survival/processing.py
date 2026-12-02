"""Second-wave processing hypotheses with explicit utility-preservation targets.

Tail strata are estimated from permitted background values, not hidden rare truth.
Cox projection preserves a fitted linear predictor before schema clipping; neither
that algebra nor the mechanism names assert preservation of official utility."""

from __future__ import annotations

from itertools import product

import numpy as np
import pandas as pd

import shadow_zoo.methods.generators.noise_rounding.processing as bank
from shadow_zoo.methods.generators.rare_survival.risk_time import _risk
from shadow_zoo.methods.generators.structure_transport.cox_nullspace import FEATURES, _frame

MECHANISMS = (
    "tail_guarded_noise",
    "stratified_rank_swap",
    "risk_time_swap",
    "cox_nullspace_noise",
    "composition",
)


def recipes(seeds: tuple[int, ...] = (26100611, 26100612)) -> list[dict]:
    """Declare this execution batch independently of the first-wave catalog."""
    settings = []
    for scale, quantile in product((0.001, 0.003, 0.01, 0.03, 0.1), (0.95, 0.99)):
        settings.append(dict(mechanism="tail_guarded_noise", scale=scale, tail_quantile=quantile))
    for window, quantile in product((2, 4, 16, 64), (0.95, 0.99)):
        settings.append(
            dict(mechanism="stratified_rank_swap", window=window, tail_quantile=quantile)
        )
    for bins, fraction in product((4, 8, 16), (0.1, 0.5, 1.0)):
        settings.append(dict(mechanism="risk_time_swap", bins=bins, fraction=fraction))
    for scale, fraction in product((0.001, 0.003, 0.01, 0.03, 0.1), (0.25, 1.0)):
        settings.append(dict(mechanism="cox_nullspace_noise", scale=scale, fraction=fraction))
    for kind, strength in product(("laplace_noise", "rank_jitter"), (0.003, 0.03, 0.1)):
        parent = dict(mechanism=kind, scope="clinical", scale=strength)
        for width in (0.001, 0.01, 0.05):
            settings.append(
                dict(
                    mechanism="composition",
                    steps=[parent, dict(mechanism="quantization", scope="clinical", width=width)],
                )
            )
        for fraction in (0.03, 0.25):
            settings.append(
                dict(
                    mechanism="composition",
                    steps=[parent, dict(mechanism="outcome_swap", fraction=fraction)],
                )
            )
    for scale, fraction in product((0.003, 0.03), (0.1, 0.5)):
        settings.append(
            dict(
                mechanism="composition",
                steps=[
                    dict(mechanism="cox_nullspace_noise", scale=scale, fraction=1.0),
                    dict(mechanism="risk_time_swap", bins=8, fraction=fraction),
                ],
            )
        )
    return [{**setting, "seed": seed} for setting in settings for seed in seeds]


def validate_recipe(recipe: dict) -> None:
    """Validate complete step definitions; composition steps have derived seeds."""
    fields = {
        "tail_guarded_noise": {"scale", "tail_quantile"},
        "stratified_rank_swap": {"window", "tail_quantile"},
        "risk_time_swap": {"bins", "fraction"},
        "cox_nullspace_noise": {"scale", "fraction"},
        "composition": {"steps"},
    }
    kind = recipe.get("mechanism")
    if kind not in fields or set(recipe) != {"mechanism", "seed", *fields[kind]}:
        raise ValueError("Unknown wave2 recipe fields")
    if type(recipe["seed"]) is not int or not 0 <= recipe["seed"] < 2**32:
        raise ValueError("Invalid wave2 seed")
    for name in ("scale", "fraction", "tail_quantile"):
        if name in recipe:
            value = recipe[name]
            if (
                type(value) not in (int, float)
                or not np.isfinite(value)
                or value <= 0
                or (name != "scale" and value > 1)
            ):
                raise ValueError(f"Invalid wave2 {name}")
    if recipe.get("tail_quantile", 0.99) >= 1:
        raise ValueError("Tail quantile must be below one")
    for name in ("window", "bins"):
        if name in recipe and (type(recipe[name]) is not int or recipe[name] < 2):
            raise ValueError(f"Invalid wave2 {name}")
    if kind == "composition":
        steps = recipe["steps"]
        if not isinstance(steps, list) or len(steps) < 2:
            raise ValueError("Composition requires at least two steps")
        for step in steps:
            if (
                not isinstance(step, dict)
                or "seed" in step
                or step.get("mechanism") == "composition"
            ):
                raise ValueError("Nested composition or explicit step seed")
            bank.validate_recipe({**step, "seed": recipe["seed"]})


def tail_stratum(frame: pd.DataFrame, background: pd.DataFrame, quantile: float) -> np.ndarray:
    """Background Mahalanobis tail proxy; this is not official rare membership."""
    columns = list(bank.NUMERIC)
    reference = background[columns].to_numpy(float)
    center = reference.mean(0)
    inverse = np.linalg.pinv(np.cov(reference, rowvar=False))

    def squared(values: np.ndarray) -> np.ndarray:
        delta = values - center
        return np.einsum("ij,jk,ik->i", delta, inverse, delta)

    threshold = np.quantile(squared(reference), quantile)
    return squared(frame[columns].to_numpy(float)) >= threshold


def transform(
    source: pd.DataFrame, background: pd.DataFrame, config: dict, recipe: dict
) -> tuple[pd.DataFrame, dict]:
    """Transform only generation inputs; final schema validation is in the bank."""
    validate_recipe(recipe)
    rng = np.random.default_rng(recipe["seed"])
    result = source.copy()
    kind = recipe["mechanism"]
    audit = {"tail_definition": "background_Mahalanobis_quantile_proxy"}
    clinical = list(bank.CLINICAL)
    if kind == "composition":
        audits = []
        for index, step in enumerate(recipe["steps"]):
            seed = int(np.random.SeedSequence([recipe["seed"], index]).generate_state(1)[0])
            result, child = bank.generate(result, background, config, {**step, "seed": seed})
            audits.append(child)
        return result, {"steps": audits}
    if kind == "tail_guarded_noise":
        tail = tail_stratum(source, background, recipe["tail_quantile"])
        scale = background[clinical].std(ddof=0).to_numpy()
        result.loc[~tail, clinical] += rng.normal(size=((~tail).sum(), len(clinical))) * (
            scale * recipe["scale"]
        )
        for column, bounds in config["schema"]["ranges"].items():
            result[column] = result[column].clip(*bounds)
        crossed = tail_stratum(result, background, recipe["tail_quantile"]) != tail
        result.loc[crossed, clinical] = source.loc[crossed, clinical]
        audit.update(protected_tail_rows=int(tail.sum()), restored_crossing_rows=int(crossed.sum()))
    elif kind == "stratified_rank_swap":
        groups = source[["sex", "smoking", "onset", "death"]].copy()
        groups["tail"] = tail_stratum(source, background, recipe["tail_quantile"])
        for positions in groups.groupby(list(groups), sort=True).indices.values():
            for column in clinical:
                order = positions[np.argsort(source.iloc[positions][column], kind="stable")]
                for start in range(0, len(order), recipe["window"]):
                    rows = order[start : start + recipe["window"]]
                    result.loc[rows, column] = rng.permutation(source.loc[rows, column])
    elif kind == "risk_time_swap":
        risk = _risk(source)
        groups = source[["onset", "death"]].copy()
        groups["risk_bin"] = np.searchsorted(
            np.quantile(risk, np.linspace(0, 1, recipe["bins"] + 1)[1:-1]), risk
        )
        for positions in groups.groupby(list(groups), sort=True).indices.values():
            chosen = rng.choice(
                positions, round(len(positions) * recipe["fraction"]), replace=False
            )
            result.loc[chosen, "time"] = rng.permutation(source.loc[chosen, "time"])
        audit["risk_model"] = "source_Cox_penalizer_0.01"
    elif kind == "cox_nullspace_noise":
        from lifelines import CoxPHFitter

        frame = _frame(source)
        fit = frame.assign(time=source.time.to_numpy(), onset=source.onset.to_numpy())
        model = CoxPHFitter(penalizer=0.01).fit(fit, duration_col="time", event_col="onset")
        features = list(FEATURES)
        values = frame[features].to_numpy(float)
        scale = np.maximum(values.std(0), 1e-8)
        beta = model.params_.loc[features].to_numpy(float)
        gradient = beta * scale
        norm = gradient @ gradient
        if not np.isfinite(norm) or norm <= 1e-12:
            raise ValueError("Degenerate source Cox gradient")
        chosen = rng.choice(len(source), round(len(source) * recipe["fraction"]), replace=False)
        noise = rng.normal(size=(len(chosen), len(features))) * recipe["scale"]
        noise -= ((noise @ gradient) / norm)[:, None] * gradient
        values[chosen] += noise * scale
        audit["max_linear_risk_drift_before_clip"] = float(
            np.max(np.abs((values - frame[features].to_numpy()) @ beta))
        )
        for index, feature in enumerate(features):
            column = feature.removeprefix("log_")
            result[column] = (
                np.exp(values[:, index]) if feature.startswith("log_") else (values[:, index])
            )
        audit["risk_model"] = "source_Cox_penalizer_0.01"
    return result, audit
