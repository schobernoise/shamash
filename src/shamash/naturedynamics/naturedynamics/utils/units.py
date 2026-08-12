"""Typed unit vocabulary for the conversion functions in `conversions.py`.

Each physical dimension gets its own Enum, whose members mirror the keys of
the matching table in `conversions.py`. Splitting by family (rather than one
flat UNITS enum) is deliberate:

* Several symbols are reused across dimensions -- 'g' is both gram and
  standard gravity, 'C' both Coulomb and Celsius, likewise 'F', 'T', 'c'
  and 'gal'. A single Enum cannot hold them, because members sharing a
  value silently become aliases of each other.
* It makes `convert` dimensionally safe for free: converting a MassUnit to
  a LengthUnit is a type error rather than a nonsense number, since the two
  members belong to different Enum classes.

Usage:

    >>> convert(1.0, MassUnit.MSOL, MassUnit.KG)
    1.98847e+30
    >>> from_si(1.495978707e11, LengthUnit.ASOL)
    1.0
"""

from enum import Enum

from . import conversions as _conversions


class LengthUnit(Enum):
    M = "m"
    KM = "km"
    CM = "cm"
    MM = "mm"
    INCH = "in"
    FT = "ft"
    YD = "yd"
    MI = "mi"
    NM = "nm"
    MICROMETER = "μm"
    PM = "pm"
    LY = "ly"
    AU = "au"
    PC = "pc"
    BOHR = "bohr"
    PLANCK = "planck"
    ANGSTROM = "Å"

    # Astronomy-scale
    ASOL = "ASol"  # astronomical unit, worldbuilding-style spelling of 'au'
    RSOL = "RSol"  # solar radius
    REARTH = "REarth"
    RMOON = "RMoon"


class MassUnit(Enum):
    KG = "kg"
    G = "g"  # gram; standard gravity is AccelerationUnit.G_FORCE
    MG = "mg"
    LB = "lb"
    OZ = "oz"
    TON = "ton"
    SLUG = "slug"
    U = "u"
    MEV_C2 = "MeV/c²"
    ELECTRON_MASS = "electron_mass"
    PROTON_MASS = "proton_mass"

    # Astronomy-scale
    MSOL = "MSol"
    MEARTH = "MEarth"
    MMOON = "MMoon"
    MJUPITER = "MJupiter"


class TimeUnit(Enum):
    S = "s"
    MS = "ms"
    MICROSECOND = "μs"
    NS = "ns"
    MIN = "min"
    H = "h"
    DAY = "day"
    WEEK = "week"
    YEAR = "year"

    # Astronomy-scale
    KYR = "kyr"
    MYR = "Myr"
    GYR = "Gyr"


class AngleUnit(Enum):
    RAD = "rad"
    DEG = "deg"
    GRAD = "grad"
    REV = "rev"
    MRAD = "mrad"
    ARCSEC = "arcsec"
    ARCMIN = "arcmin"


class DensityUnit(Enum):
    KG_M3 = "kg/m³"
    G_CM3 = "g/cm³"
    G_ML = "g/mL"
    LB_FT3 = "lb/ft³"
    LB_IN3 = "lb/in³"
    KG_L = "kg/L"


class VelocityUnit(Enum):
    M_S = "m/s"
    KM_H = "km/h"
    MPH = "mph"
    FT_S = "ft/s"
    KNOT = "knot"
    C = "c"  # speed of light


class AccelerationUnit(Enum):
    M_S2 = "m/s²"
    KM_H2 = "km/h²"
    FT_S2 = "ft/s²"
    G_FORCE = "g"  # standard gravity; the gram is MassUnit.G
    GAL = "gal"  # galileo; the US gallon is a volume unit


class PowerUnit(Enum):
    W = "W"
    KW = "kW"
    MW = "MW"
    HP = "hp"
    BTU_H = "BTU/h"
    CAL_S = "cal/s"
    ERG_S = "erg/s"


class PressureUnit(Enum):
    PA = "Pa"
    KPA = "kPa"
    MPA = "MPa"
    GPA = "GPa"
    BAR = "bar"
    ATM = "atm"
    PSI = "psi"
    MMHG = "mmHg"
    TORR = "torr"
    INHG = "inHg"


class EnergyUnit(Enum):
    J = "J"
    KJ = "kJ"
    MJ = "MJ"
    CAL = "cal"
    KCAL = "kcal"
    BTU = "BTU"
    EV = "eV"
    KEV = "keV"
    MEV = "MeV"
    KWH = "kWh"
    ERG = "erg"
    FT_LB = "ft_lb"
    HARTREE = "Hartree"
    RYDBERG = "Rydberg"


class TemperatureUnit(Enum):
    K = "K"
    C = "C"  # Celsius; the Coulomb is a charge unit
    F = "F"  # Fahrenheit; the Farad is a capacitance unit
    R = "R"


class IdentityUnit(Enum):
    """Units that label a quantity without any alternate form to convert to.

    A magnitude is a logarithmic ratio, not a measurement in a unit system,
    and nothing here needs irradiance or tidal gradients in anything but
    their SI spelling. Converting these is a no-op; the member exists so a
    value can still be labelled on export.
    """

    MAG = "mag"
    FLUX = "W/m²"
    TIDAL_GRADIENT = "m/s²/m"


def _identity_conversion(value, from_unit, to_unit):
    """Signature-compatible no-op for units with no conversion family."""
    return value


#: Family -> the `conversions.py` function that converts within it. Every
#: conversion function shares the (value, from_unit, to_unit) signature, so
#: dispatch is uniform.
CONVERTERS = {
    LengthUnit: _conversions.length_conversion,
    MassUnit: _conversions.mass_conversion,
    TimeUnit: _conversions.time_conversion,
    AngleUnit: _conversions.angle_conversion,
    DensityUnit: _conversions.density_conversion,
    VelocityUnit: _conversions.velocity_conversion,
    AccelerationUnit: _conversions.acceleration_conversion,
    PowerUnit: _conversions.power_conversion,
    PressureUnit: _conversions.pressure_conversion,
    EnergyUnit: _conversions.energy_conversion,
    TemperatureUnit: _conversions.temperature_conversion,
    IdentityUnit: _identity_conversion,
}

#: Family -> its SI base member, the unit values are stored in internally.
SI_BASE = {
    LengthUnit: LengthUnit.M,
    MassUnit: MassUnit.KG,
    TimeUnit: TimeUnit.S,
    AngleUnit: AngleUnit.RAD,
    DensityUnit: DensityUnit.KG_M3,
    VelocityUnit: VelocityUnit.M_S,
    AccelerationUnit: AccelerationUnit.M_S2,
    PowerUnit: PowerUnit.W,
    PressureUnit: PressureUnit.PA,
    EnergyUnit: EnergyUnit.J,
    TemperatureUnit: TemperatureUnit.K,
}

#: Symbols claimed by more than one family, and which family wins when a
#: unit is looked up by its bare string (as when reading a YAML world file).
#: Every collision must be listed here -- see the consistency check below.
AMBIGUOUS_SYMBOLS = {
    "g": MassUnit.G,  # gram, not standard gravity
    "gal": AccelerationUnit.GAL,  # galileo, not the US gallon
}


def _build_symbol_index():
    """Map every unit symbol to its member, resolving known collisions.

    Raises at import time if two families claim a symbol that
    AMBIGUOUS_SYMBOLS doesn't explicitly resolve, so adding a unit can't
    quietly make lookups depend on declaration order.
    """
    index = {}
    collisions = set()
    for family in CONVERTERS:
        for member in family:
            if member.value in index and index[member.value] is not member:
                collisions.add(member.value)
            index[member.value] = member
    unresolved = collisions - set(AMBIGUOUS_SYMBOLS)
    if unresolved:
        raise RuntimeError(
            "Unit symbols claimed by multiple families with no entry in "
            "AMBIGUOUS_SYMBOLS: {}".format(sorted(unresolved))
        )
    index.update({symbol: member for symbol, member in AMBIGUOUS_SYMBOLS.items()})
    return index


_SYMBOL_INDEX = _build_symbol_index()


def unit_from_symbol(symbol):
    """Look a unit up by its string symbol, e.g. "MSol" -> MassUnit.MSOL.

    Used when reading units from a text format (YAML world files); prefer
    referring to the Enum members directly in code.
    """
    try:
        return _SYMBOL_INDEX[symbol]
    except KeyError:
        raise ValueError("Unknown unit symbol: {!r}".format(symbol))


def convert(value, from_unit, to_unit):
    """Convert value between two units of the same family.

    Raises ValueError if the units belong to different dimensions.
    """
    family = type(from_unit)
    if type(to_unit) is not family:
        raise ValueError(
            "Cannot convert {} to {}: different dimensions ({} vs {})".format(
                from_unit, to_unit, family.__name__, type(to_unit).__name__
            )
        )
    return CONVERTERS[family](value, from_unit.value, to_unit.value)


def si_unit_for(unit):
    """The SI base member of unit's family (unit itself for IdentityUnit)."""
    return SI_BASE.get(type(unit), unit)


def to_si(value, unit):
    """Convert a value expressed in unit into its family's SI base unit."""
    return convert(value, unit, si_unit_for(unit))


def from_si(value, unit):
    """Convert an SI value into unit -- the inverse of to_si."""
    return convert(value, si_unit_for(unit), unit)
