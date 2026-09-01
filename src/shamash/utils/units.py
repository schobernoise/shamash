"""The unit vocabulary, re-exported from the naturedynamics package.

Pure re-export — no logic lives here. It exists to give the app a single
import point for units, so a move or rename on the physics side is one
edit here rather than one per model. Import units from here:

    from shamash.utils.units import LengthUnit, MassUnit

`naturedynamics` is an ordinary installed dependency (its source lives at
~/Dev/projects/naturedynamics). Add a unit or change a conversion there,
not in this file.
"""

from naturedynamics.utils.units import (
    AccelerationUnit,
    AngleUnit,
    AMBIGUOUS_SYMBOLS,
    CONVERTERS,
    DensityUnit,
    EnergyUnit,
    IdentityUnit,
    LengthUnit,
    MagneticFieldUnit,
    MassUnit,
    PowerUnit,
    PressureUnit,
    SI_BASE,
    TemperatureUnit,
    TimeUnit,
    VelocityUnit,
    convert,
    from_si,
    si_unit_for,
    to_si,
    unit_from_symbol,
)

__all__ = [
    "AccelerationUnit",
    "AngleUnit",
    "DensityUnit",
    "EnergyUnit",
    "IdentityUnit",
    "LengthUnit",
    "MagneticFieldUnit",
    "MassUnit",
    "PowerUnit",
    "PressureUnit",
    "TemperatureUnit",
    "TimeUnit",
    "VelocityUnit",
    "AMBIGUOUS_SYMBOLS",
    "CONVERTERS",
    "SI_BASE",
    "convert",
    "from_si",
    "si_unit_for",
    "to_si",
    "unit_from_symbol",
]
