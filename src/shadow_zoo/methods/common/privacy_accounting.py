"""Elementary epsilon/delta arithmetic, conditional on caller-established scopes.

Each partition contains sequential private-access costs. The caller must prove
that distinct partitions are fixed disjoint protected populations with valid
conditional joint DP guarantees before using the maximum across partitions.
This pure calculation does not authenticate those premises or convert RDP.
"""

from __future__ import annotations

import math
from fractions import Fraction
from typing import Sequence


def _upward(value: Fraction) -> float:
    rounded = float(value)
    if not math.isfinite(rounded):
        raise OverflowError
    if Fraction.from_float(rounded) < value:
        rounded = math.nextafter(rounded, math.inf)
    if not math.isfinite(rounded):
        raise OverflowError
    return rounded


def compose_epsilon_delta(
    partitions: Sequence[Sequence[tuple[int | float, int | float]]],
) -> dict:
    """Return upward binary64 bounds for max-of-sums of represented costs.

    Empty inputs and invalid costs raise ValueError; input bools are not numbers.
    Delta is capped at one; a returned bound of one is labelled vacuous. An unrepresentable
    epsilon returns unsupported with no numeric bound. Inputs are exact native
    integer values or exact values represented by finite binary64 floats; no
    claim is made about a real parameter rounded before entering this function.
    """
    if not partitions or any(not partition for partition in partitions):
        raise ValueError("At least one nonempty partition is required")
    sums = []
    for partition in partitions:
        epsilon, delta = Fraction(0), Fraction(0)
        for e, d in partition:
            if any(
                type(n) not in (int, float) or (type(n) is float and not math.isfinite(n)) or n < 0
                for n in (e, d)
            ):
                raise ValueError("Costs must be nonnegative finite native numbers")
            if d >= 1:
                raise ValueError("Individual delta must be less than one")
            epsilon += Fraction(e)
            delta += Fraction(d)
        sums.append((epsilon, delta))
    epsilon, delta = max(e for e, _ in sums), max(d for _, d in sums)
    try:
        epsilon_bound = _upward(epsilon)
        delta_bound = _upward(min(delta, Fraction(1)))
        return {
            "status": "vacuous" if delta_bound >= 1 else "conditional_bound",
            "epsilon": epsilon_bound,
            "delta": delta_bound,
            "reasons": [],
        }
    except OverflowError:
        return {
            "status": "unsupported",
            "epsilon": None,
            "delta": None,
            "reasons": ["binary64_composition_overflow"],
        }
