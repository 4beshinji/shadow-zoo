"""Population and family crossed OOF control learner for the A1 benchmark."""

from __future__ import annotations

from shadow_zoo.methods.aia.answer_objective.actions import ACTIONS

ACTIONS_VALID = ACTIONS[ACTIONS <= 10.5]
