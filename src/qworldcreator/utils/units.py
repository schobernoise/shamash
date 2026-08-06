"""World-data unit conversion, backed entirely by naturedynamics.

Deliberately astropy-free: astropy is a notebooks-only dependency (see
pyproject.toml's `notebooks` extra), not something the main app needs.
"""

from qworldcreator.naturedynamics.naturedynamics import constants as nd_constants
from qworldcreator.naturedynamics.naturedynamics.utils import (
    conversions as nd_conversions,
)

_LENGTH_UNITS = set(nd_conversions.LENGTH_CONVERSIONS)
_TIME_UNITS = set(nd_conversions.TIME_CONVERSIONS)
_ANGLE_UNITS = set(nd_conversions.ANGLE_CONVERSIONS)
_MASS_UNITS = set(nd_conversions.MASS_CONVERSIONS)
# nd_conversions.density_conversion keeps its unit table as a local dict
# inside the function rather than a module-level constant (unlike the
# families above), so its keys are hardcoded here instead of introspected.
_DENSITY_UNITS = {"kg/m³", "g/cm³", "g/mL", "lb/ft³", "lb/in³", "kg/L"}

_ASTRO_SCALE_FACTORS = {
    "MSol": nd_constants.SOLAR_MASS,
    "MEarth": nd_constants.EARTH_MASS,
    "MMoon": nd_constants.MOON_MASS,
    "ASol": nd_constants.ASTRONOMICAL_UNIT,
    "RSol": nd_constants.SOLAR_RADIUS,
    "REarth": nd_constants.EARTH_RADIUS,
    "RMoon": nd_constants.MOON_RADIUS,
    "Gyr": 1e9 * nd_constants.EARTH_ORBITAL_PERIOD,
}

# Units with no conversion factor at all — either genuinely dimensionless
# (a magnitude is a log-scale ratio; "mag" is a conventional label, not a
# real unit) or compound SI units this app has no alternate display form
# for (nothing converts W to erg/s here, so labeling luminosity "W" is a
# no-op, not a real conversion family like length/time/mass/density).
_IDENTITY_UNITS = {
    "mag",
    "K",
    "W",
    "m/s",
    "m/s²",
    "W/m²",
    "m/s²/m",
}


def world_unit_to_si(value: float, unit: str) -> float:
    """Convert a world-data `{value, unit}` pair (e.g. from default.yml) to SI.

    value: magnitude expressed in `unit`.
    unit: a generic physics unit handled by naturedynamics' utils.conversions
        (length -> m, time -> s, angle -> rad, mass -> kg, density ->
        kg/m³, e.g. "km"/"h"/"deg"/"kg"/"g/cm³"), one of the
        astronomy-scale unit names MSol/MEarth/MMoon/ASol/RSol/REarth/
        RMoon/Gyr, each converted by multiplying by the matching
        naturedynamics constant (solar/earth/moon mass, AU, solar/earth/
        moon radius, billion years), or an identity unit like "mag"/"K"/
        "W"/"m/s"/"m/s²"/"W/m²"/"m/s²/m" (no conversion factor exists —
        the value passes through unchanged, just labeled).
    Returns: value expressed in the matching SI base unit (kg, m, s, rad,
        kg/m³).
    Raises ValueError if unit is not recognized.
    """
    if unit in _LENGTH_UNITS:
        return nd_conversions.length_conversion(value, unit, "m")
    if unit in _TIME_UNITS:
        return nd_conversions.time_conversion(value, unit, "s")
    if unit in _ANGLE_UNITS:
        return nd_conversions.angle_conversion(value, unit, "rad")
    if unit in _MASS_UNITS:
        return nd_conversions.mass_conversion(value, unit, "kg")
    if unit in _DENSITY_UNITS:
        return nd_conversions.density_conversion(value, unit, "kg/m³")
    if unit in _ASTRO_SCALE_FACTORS:
        return value * _ASTRO_SCALE_FACTORS[unit]
    if unit in _IDENTITY_UNITS:
        return value
    raise ValueError(f"Unknown world unit: {unit!r}")


def si_to_world_unit(value: float, unit: str) -> float:
    """Convert an SI value to a world-data unit — the inverse of world_unit_to_si.

    value: magnitude expressed in the matching SI base unit (kg, m, s, rad).
    unit: target world-data unit (see world_unit_to_si for the full list).
    Returns: value expressed in `unit`.
    Raises ValueError if unit is not recognized.
    """
    if unit in _LENGTH_UNITS:
        return nd_conversions.length_conversion(value, "m", unit)
    if unit in _TIME_UNITS:
        return nd_conversions.time_conversion(value, "s", unit)
    if unit in _ANGLE_UNITS:
        return nd_conversions.angle_conversion(value, "rad", unit)
    if unit in _MASS_UNITS:
        return nd_conversions.mass_conversion(value, "kg", unit)
    if unit in _DENSITY_UNITS:
        return nd_conversions.density_conversion(value, "kg/m³", unit)
    if unit in _ASTRO_SCALE_FACTORS:
        return value / _ASTRO_SCALE_FACTORS[unit]
    if unit in _IDENTITY_UNITS:
        return value
    raise ValueError(f"Unknown world unit: {unit!r}")
