from __future__ import annotations

import numpy
from naturedynamics import constants as nd_constants

import shamash as sh

# °C: https://doi.org/10.1017/S1473550413000438, animals https://arxiv.org/abs/1604.08864
# atm: oxygen https://doi.org/10.1073/pnas.1400547111 (animals) and
# https://www.cdc.gov/niosh/docs/2005-100/ (humans), carbon dioxide https://arxiv.org/abs/1902.04720
LIMITS = {
    "single_cells": {"temperature": (-20.0, 122.0)},
    "complex_cells": {"temperature": (-20.0, 60.0)},
    "animals": {
        "temperature": (0.0, 47.0),
        "oxygen": (0.008, None),
        "carbon_dioxide": (None, 0.03),
    },
    "humans": {
        "temperature": (-11.0, 26.0),
        "oxygen": (0.16, 0.5),
        "carbon_dioxide": (None, 0.005),
    },
}
NEEDS_THE_YEARLY_MEAN = ("humans",)


def partial_pressure(atmosphere, gas: str) -> float:
    if atmosphere is None:
        return 0.0
    share = atmosphere.full_composition.get(gas, 0.0) / 100
    return share * atmosphere.atmospheric_pressure / nd_constants.ATMOSPHERIC_PRESSURE


def against(value: float, low: float | None, high: float | None) -> str | None:
    if low is None and high is None:
        return None
    if low is not None and value < low:
        return "too little"
    if high is not None and value > high:
        return "too much"
    return "within limits"


def temperature_share(kind: str, climate: dict, low: float, high: float) -> float:
    annual = numpy.array(climate["annual"])
    coolest_allowed = annual if kind in NEEDS_THE_YEARLY_MEAN else climate["warmest"]
    return float(((numpy.array(coolest_allowed) >= low) & (annual <= high)).mean())


def life(biosphere_id: str) -> dict:
    body_id = sh.god.summons(biosphere_id).parent_moon_or_planet
    body = sh.god.summons(body_id)
    if not isinstance(body, sh.models.Planet):
        raise sh.core.exceptions.MissingModelDataError(
            body_id, ["a climate, which only planets have"], kind="a life table"
        )
    climate = sh.services.lenses.climate(body_id)
    atmosphere = sh.god.summons_companion(body_id, sh.models.Atmosphere)
    values = {
        "oxygen": partial_pressure(atmosphere, "o_2"),
        "carbon_dioxide": partial_pressure(atmosphere, "co_2"),
    }
    rows = []
    for kind, limits in LIMITS.items():
        gases = {
            gas: {"low": low, "high": high, "verdict": against(values[gas], low, high)}
            for gas in values
            for low, high in [limits.get(gas, (None, None))]
        }
        low, high = limits["temperature"]
        rows.append(
            {
                "kind": kind,
                "water": "within limits" if climate["ocean"] else "too little",
                "temperature": {
                    "low": low,
                    "high": high,
                    "share": temperature_share(kind, climate, low, high),
                },
                **gases,
            }
        )
    return {
        "water": climate["ocean"],
        "converged": climate["converged"],
        "temperature": climate["global_mean"],
        **values,
        "rows": rows,
    }
