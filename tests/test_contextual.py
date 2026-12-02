"""Visible table roles and explicit training provenance for native models."""

from dataclasses import replace

import numpy as np
import pandas as pd
import pytest

from shadow_zoo.contextual import GenerationContext, ModelState, TrainingProvenance, VisibleEpisode
from shadow_zoo.contracts import AttributeTask, TableSchema

SCHEMA = TableSchema(("x", "y"), ("x", "y"), ())


def test_hidden_target_cannot_reenter_visible_episode():
    full = pd.DataFrame({"x": [1.0, 2.0], "y": [3.0, 4.0]})
    visible = VisibleEpisode(
        SCHEMA, full, full, full[["x"]], ("a", "b"), AttributeTask("y", ("x",))
    )
    visible.validate()
    for bad in (replace(visible, query=full), replace(visible, query_ids=("a", "a"))):
        with pytest.raises(ValueError):
            bad.validate()


def test_owner_generation_context_and_model_identity():
    full = pd.DataFrame({"x": [1.0, 2.0], "y": [3.0, 4.0]})
    context = GenerationContext(
        SCHEMA, full, full, 1, {}, owner_labels={"rare": np.array([True, False])}
    )
    context.validate()
    with pytest.raises(ValueError):
        replace(context, owner_labels={"rare": np.ones(3)}).validate()
    provenance = TrainingProvenance({"B": "a" * 64}, ("p",), ("l",), "fit", "original fit contract")
    model = ModelState("original", object(), provenance, SCHEMA)
    model.validate("original", SCHEMA)
    with pytest.raises(ValueError):
        model.validate("different", SCHEMA)
    with pytest.raises(ValueError):
        replace(provenance, role="evaluation").validate()
