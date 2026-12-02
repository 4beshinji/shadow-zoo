"""Default follow-up horizon, hit window and answer step of the clinical profile.

Learned AIA heads are fitted for one output per entry of ACTIONS. Change these
values only together with refitted heads."""

from __future__ import annotations

import numpy as np

HORIZON = 10.0
WINDOW = 0.5
STEP = 0.5
ACTIONS = np.arange(0, HORIZON + 2 * WINDOW + 0.01, STEP)
TIME_ATOMS = (0.0, WINDOW, HORIZON - WINDOW, HORIZON)
