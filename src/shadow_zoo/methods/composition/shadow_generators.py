"""Portable SC defense bank for Golden structural generators.

Registration is independent of the Golden development winner. A caller supplies
the target population's own member data, background, rare labels, and parent C;
no saved Golden C or evaluation query is used to generate a new SC release."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import pandas as pd

from shadow_zoo.methods.common.tabular import COLUMNS, validate_visible
from shadow_zoo.methods.generators.copula.lifecycle import _inputs
from shadow_zoo.methods.generators.exchange_mixture.conditional import (
    method_specs as exchange_method_specs,
)
from shadow_zoo.methods.generators.exchange_mixture.conditional import (
    transform as exchange_transform,
)
from shadow_zoo.methods.generators.exchange_mixture.legacy import generate as generate_legacy
from shadow_zoo.methods.generators.exchange_mixture.legacy import (
    method_specs as legacy_method_specs,
)
from shadow_zoo.methods.generators.exchange_mixture.mixup import (
    method_specs as mixup_method_specs,
)
from shadow_zoo.methods.generators.exchange_mixture.mixup import transform as mixup_transform
from shadow_zoo.methods.generators.rare_survival.covariance import recipes as rare_recipes
from shadow_zoo.methods.generators.rare_survival.covariance import transform as rare_transform
from shadow_zoo.methods.generators.rare_survival.risk_time import (
    method_specs as risk_time_method_specs,
)
from shadow_zoo.methods.generators.rare_survival.risk_time import (
    transform as risk_time_transform,
)
from shadow_zoo.methods.generators.structure_transport.cox_nullspace import (
    method_specs as nullspace_method_specs,
)
from shadow_zoo.methods.generators.structure_transport.cox_nullspace import (
    transform as nullspace_transform,
)
from shadow_zoo.methods.generators.structure_transport.divergent import (
    recipes as structural_recipes,
)
from shadow_zoo.methods.generators.structure_transport.prefecture import (
    method_specs as prefecture_method_specs,
)
from shadow_zoo.methods.generators.structure_transport.prefecture import (
    transform as prefecture_transform,
)
from shadow_zoo.methods.generators.structure_transport.seeded import seeded_transform


def method_specs() -> dict[str, dict[str, Any]]:
    """Return all registered configurations; seeds are an independent run axis."""
    result = {}
    for recipe in structural_recipes():
        kind = {
            "graph": "graph_subsample",
            "optimal_transport": "optimal_transport",
            "covariance_transport": "covariance_bootstrap",
        }[recipe["kind"]]
        name = f"golden_{recipe['candidate_id']}"
        result[name] = {
            key: value for key, value in recipe.items() if key not in {"candidate_id", "seed"}
        }
        result[name]["kind"] = kind
    for recipe in rare_recipes():
        name = f"golden_rare_cov_a{int(recipe['strength'] * 100):02d}"
        result[name] = {"kind": "rare_covariance_bootstrap", "strength": recipe["strength"]}
    result.update(exchange_method_specs())
    result.update(mixup_method_specs())
    result.update(risk_time_method_specs())
    result.update(nullspace_method_specs())
    result.update(prefecture_method_specs())
    result.update(legacy_method_specs())
    return result


def generate(
    parent: pd.DataFrame,
    inputs: Mapping[str, Any],
    method_id: str,
    seed: int,
) -> tuple[pd.DataFrame, dict]:
    """Regenerate a registered mechanism on a new SC population's own data."""
    member, background, rare_mask, config, schema = _inputs(inputs)
    validate_visible(parent, COLUMNS)
    if len(parent) != len(member):
        raise ValueError("SC parent and member row counts differ")
    if not isinstance(seed, int) or not 0 <= seed < 2**32:
        raise ValueError("SC generation seed must be uint32")
    specs = method_specs()
    if method_id not in specs:
        raise ValueError(f"Unregistered SC defense method: {method_id}")
    recipe = {**specs[method_id], "seed": seed}
    own_inputs = {
        "member": member,
        "background": background,
        "rare_mask": rare_mask,
        "config": config,
        "schema": schema,
    }
    if method_id in legacy_method_specs():
        release, audit = generate_legacy(parent, own_inputs, method_id, seed)
    elif recipe["kind"] == "rare_covariance_bootstrap":
        release, audit = rare_transform(parent, own_inputs, recipe)
    elif recipe["kind"] == "conditional_exchange":
        release, audit = exchange_transform(parent, own_inputs, recipe)
    elif recipe["kind"] == "nonrare_mixup":
        release, audit = mixup_transform(parent, own_inputs, recipe)
    elif recipe["kind"] == "risk_time_exchange":
        release, audit = risk_time_transform(parent, own_inputs, recipe)
    elif recipe["kind"] == "cox_nullspace_repulsion":
        release, audit = nullspace_transform(parent, own_inputs, recipe)
    elif recipe["kind"] == "prefecture_assignment":
        release, audit = prefecture_transform(parent, own_inputs, recipe)
    else:
        release, audit = seeded_transform(parent, own_inputs, recipe)
    validate_visible(release, COLUMNS)
    return release, {
        "method_id": method_id,
        "recipe": recipe,
        "generation_audit": audit,
        "population_source": "caller_own_member_background_and_parent",
    }
