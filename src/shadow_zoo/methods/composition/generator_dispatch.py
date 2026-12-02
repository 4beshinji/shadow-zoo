"""Run the third-wave generation bank, population utility survey and replay corpus.

Local own-cohort utility is explicitly a transfer proxy for another team's Util.
Population references are recomputed for the bound second-wave population roster.
All runtime data remain private; final target attack truth is never an input."""

from __future__ import annotations

import shadow_zoo.methods.generators.forest.arf as arf
import shadow_zoo.methods.generators.graphical.synthesis as synthesis
import shadow_zoo.methods.generators.noise_rounding.processing as bank
import shadow_zoo.methods.generators.structure_transport.recalibration as recalibration


def recipes() -> list[dict]:
    """Initial third-wave batch; caller-supplied catalogs may add all legal mechanisms."""
    return [*recalibration.recipes(), *synthesis.recipes()]


def _module(recipe: dict):
    if not isinstance(recipe, dict):
        raise ValueError("Recipe must be a dictionary")
    for module in (recalibration, synthesis, arf):
        if recipe.get("mechanism") in module.MECHANISMS:
            return module
    return bank


def validate_recipe(recipe: dict) -> None:
    """Dispatch each recipe without modifying a frozen earlier-wave module."""
    _module(recipe).validate_recipe(recipe)


def generate_recipe(member, background, config: dict, recipe: dict) -> tuple:
    """Workers independently dispatch permitted value-only generation inputs."""
    module = _module(recipe)
    return (module.generate if module is bank else module.transform)(
        member, background, config, recipe
    )
