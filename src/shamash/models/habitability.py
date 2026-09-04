"""Habitability as a probability, shared by Planet and Moon.

This is an **educated guess, not a calculation**. The tolerance curves below
encode what a habitable world is assumed to look like; nothing here is derived
from first principles, which is exactly why the scoring helpers live in this
module rather than in `naturedynamics` -- that library holds physics, and
dropping arbitrary worldbuilding curves into it would misrepresent both.

The design exists because `Planet` and `Moon` are structurally asymmetric. A
Moon has no `parent_star` (only `parent_planet`), no `surface_temperature` and
no `greenhouse_effect`; it does have `stable`, which a Planet does not. A mixin
therefore cannot simply read the same attributes on both. Instead:

- Each host implements two **hooks**, `habitability_star` and
  `habitability_stellar_orbit`. A Planet answers directly; a Moon reaches
  through its planet.
- Each scoring **factor** is one registered function that returns a score in
  0-1, or `None` when it cannot apply to that host. `None` drops the factor
  from the aggregate, which is what lets `surface_temperature` be planet-only
  and `orbital_stability` moon-only without a single branch on type.

Adding a factor is one decorated function. Adding a host class is two hooks.

**The floor/veto contract is the important part.** Graded factors clamp at
FACTOR_FLOOR and never reach zero; only a factor that returns a literal 0.0 --
`atmosphere_present` and `orbital_stability` -- vetoes the whole world. Both
halves of that were learned the hard way: linear falloffs made every
perturbation hit exactly 0, so Mars and a slightly-cool Earth scored the same,
and switching to Gaussian decay merely moved the problem, since exp() underflows
to 0.0 for a body as far out as Titan. Without the floor the model is binary.

Weights exist so that adding a minor factor later does not dilute the major
ones. They are **not** tuned: on every solar-system case tested they shift the
result by less than 0.01.
"""

import math

import shamash as sh

#: Graded factors clamp here. Only an explicit veto returns a literal 0.0.
FACTOR_FLOOR = 0.01

#: (name, function, weight), in registration order.
HABITABILITY_FACTORS = []


def habitability_factor(name, weight=1.0):
    """Register a scoring function under a name and weight.

    The function takes the body and returns a score in 0-1, or None when the
    factor does not apply to that kind of body.
    """

    def decorator(func):
        HABITABILITY_FACTORS.append((name, func, weight))
        return func

    return decorator


def band(value, low, high, scale):
    """1.0 anywhere inside [low, high], Gaussian decay outside, floored.

    A plateau rather than a peak: a planet at 0.98 AU is not less habitable
    than one at exactly 1.00, so the tolerable range scores full marks.
    """
    if low <= value <= high:
        return 1.0
    distance = (low - value) if value < low else (value - high)
    return max(FACTOR_FLOOR, math.exp(-((distance / scale) ** 2)))


def ramp(value, zero_at, one_at, floor=FACTOR_FLOOR):
    """Linear 0-1 between zero_at and one_at, clamped at both ends."""
    if one_at == zero_at:
        return 1.0
    fraction = (value - zero_at) / (one_at - zero_at)
    return max(floor, min(1.0, fraction))


# --- Factors ---------------------------------------------------------------
# Each returns a score in 0-1, or None when it cannot apply to this body.


@habitability_factor("habitable_zone", weight=3.0)
def _habitable_zone(body):
    """Where the orbit sits relative to the star's conservative zone.

    A moon is scored on its *planet's* orbit -- it shares the planet's
    distance from the star.
    """
    inner, outer = body.habitability_star().habitable_zone
    return band(
        body.habitability_stellar_orbit().semi_major_axis,
        inner,
        outer,
        0.3 * (outer - inner),
    )


@habitability_factor("stellar_mass")
def _stellar_mass(body):
    """Stars far off one solar mass are too short-lived or too dim."""
    from naturedynamics import constants as nd_constants

    solar_masses = body.habitability_star().mass / nd_constants.SOLAR_MASS
    return band(solar_masses, 0.5, 1.4, 0.3)


@habitability_factor("stellar_age")
def _stellar_age(body):
    """Time for life to arise. Ramps in over the first few billion years."""
    from naturedynamics import constants as nd_constants

    age_gyr = (
        body.habitability_star().current_age / nd_constants.EARTH_ORBITAL_PERIOD / 1e9
    )
    return ramp(age_gyr, 0.5, 3.5)


@habitability_factor("atmosphere_present", weight=3.0)
def _atmosphere_present(body):
    """VETO. No atmosphere means no surface habitability, full stop."""
    return 1.0 if body.habitability_atmosphere() is not None else 0.0


@habitability_factor("atmospheric_oxygen", weight=2.0)
def _atmospheric_oxygen(body):
    """Too little suffocates; too much is a fire hazard. Earth is 20.95%."""
    atmosphere = body.habitability_atmosphere()
    if atmosphere is None:
        return None
    return band(atmosphere.full_composition.get("o_2", 0.0), 15.0, 25.0, 8.0)


@habitability_factor("atmospheric_carbon_dioxide", weight=2.0)
def _atmospheric_carbon_dioxide(body):
    """Toxic well below a percent. Earth is 0.04%, Venus and Mars ~95%."""
    atmosphere = body.habitability_atmosphere()
    if atmosphere is None:
        return None
    return band(atmosphere.full_composition.get("co_2", 0.0), 0.0, 0.5, 1.5)


@habitability_factor("atmospheric_pressure", weight=2.0)
def _atmospheric_pressure(body):
    """Survivable surface pressure, in atmospheres."""
    from naturedynamics import constants as nd_constants

    atmosphere = body.habitability_atmosphere()
    if atmosphere is None:
        return None
    atmospheres = atmosphere.atmospheric_pressure / nd_constants.ATMOSPHERIC_PRESSURE
    return band(atmospheres, 0.5, 2.0, 0.6)


@habitability_factor("surface_temperature", weight=3.0)
def _surface_temperature(body):
    """Liquid water at the surface. Planet-only: a Moon has no temperature.

    Averages the (perihelion, aphelion) pair -- a world is judged on its
    year, not on its best day.
    """
    if not hasattr(type(body), "surface_temperature"):
        return None
    perihelion, aphelion = body.surface_temperature
    return band((perihelion + aphelion) / 2.0, 273.0, 323.0, 25.0)


@habitability_factor("atmosphere_retention", weight=2.0)
def _atmosphere_retention(body):
    """Whether the body's gravity can hold an atmosphere at all.

    Earth escapes at 11.2 km/s and keeps one; the Moon at 2.4 km/s does not.
    The factor that correctly rules out small bodies even in a good orbit.
    """
    return ramp(body.escape_velocity, 3000.0, 7000.0)


@habitability_factor("magnetic_shielding")
def _magnetic_shielding(body):
    """Whether a magnetosphere holds the stellar wind off the atmosphere.

    Floored at 0.25 rather than 0, so it cannot veto: Mars is unshielded,
    which is bad for keeping an atmosphere, not disqualifying by definition.
    """
    magnetosphere = body.habitability_magnetosphere()
    if magnetosphere is None:
        return None
    return ramp(magnetosphere.magnetopause_standoff / body.radius, 1.0, 3.0, floor=0.25)


@habitability_factor("orbital_stability", weight=3.0)
def _orbital_stability(body):
    """VETO. Moon-only: an orbit outside the stable zone will not persist."""
    if not hasattr(type(body), "stable"):
        return None
    return 1.0 if body.stable else 0.0


# --- The mixin -------------------------------------------------------------


class Habitable:
    """Adds a habitability probability to a body that can host life.

    Hosts must implement `habitability_star` and `habitability_stellar_orbit`.
    Everything else is shared.
    """

    def habitability_star(self):
        """The star this body ultimately orbits.

        A method, not a property: it returns an *entity*, and
        `iter_computed_properties` exports every zero-arg property, so as a
        property the exporter would try to serialise a whole Star.
        """
        raise NotImplementedError(
            f"{type(self).__name__} must provide habitability_star"
        )

    def habitability_stellar_orbit(self):
        """The orbit *around the star* -- a moon's is its planet's, not its own.

        A method for the same reason as habitability_star.
        """
        raise NotImplementedError(
            f"{type(self).__name__} must provide habitability_stellar_orbit"
        )

    def habitability_atmosphere(self):
        """This body's Atmosphere, or None. A method: returns an entity."""
        return sh.god.summons_companion(self._id, sh.models.Atmosphere)

    def habitability_magnetosphere(self):
        """This body's Magnetosphere, or None. A method: returns an entity."""
        return sh.god.summons_companion(self._id, sh.models.Magnetosphere)

    @property
    @sh.utils.PropertyMeta(
        si_unit=None,
        export_unit=None,
        description="Every applicable habitability factor's individual "
        "score (0-1), by name -- what habitability's geometric mean is "
        "built from. A factor that doesn't apply to this kind of body "
        "(e.g. surface_temperature on a Moon) is left out, not scored "
        "zero.",
    )
    def habitability_factors(self) -> dict:
        """Every applicable factor's score, by name.

        Factors that do not apply to this kind of body return None and are
        left out entirely, rather than scored as zero.
        """
        scores = {}
        for name, func, _weight in HABITABILITY_FACTORS:
            score = func(self)
            if score is not None:
                scores[name] = score
        return scores

    @property
    @sh.utils.PropertyMeta(
        si_unit=None,
        export_unit=None,
        description="Probability (0-1) this body could host life -- a "
        "weighted geometric mean of habitability_factors. A zero from any "
        "veto factor (atmosphere_present, orbital_stability) takes the "
        "whole score to zero; otherwise mediocre factors give a mediocre "
        "score rather than decaying toward nothing. Earth = 1.000, Mars = "
        "0.171, the Moon = 0.000 (vetoed by atmosphere_present).",
    )
    def habitability(self) -> float:
        """Probability (0-1) that this body could host life.

        Weighted geometric mean of the applicable factors: a zero from a veto
        factor takes the whole world to zero, while ten mediocre factors give
        a mediocre score rather than decaying toward nothing the way a raw
        product would.
        """
        scores = self.habitability_factors
        if not scores:
            return 0.0
        if any(score <= 0.0 for score in scores.values()):
            return 0.0
        weights = {name: weight for name, _func, weight in HABITABILITY_FACTORS}
        total_weight = sum(weights[name] for name in scores)
        weighted_logs = sum(
            weights[name] * math.log(score) for name, score in scores.items()
        )
        return math.exp(weighted_logs / total_weight)

    @property
    @sh.utils.PropertyMeta(
        si_unit=None,
        export_unit=None,
        description="The name of the single worst-scoring habitability "
        "factor -- what to fix first. Blank when every factor scores "
        "full marks.",
    )
    def habitability_limiting_factor(self) -> str:
        """Name of the worst-scoring factor -- what to fix first.

        The number alone is not actionable; "0.12, limited by surface
        temperature" is.
        """
        scores = self.habitability_factors
        if not scores:
            return ""
        worst = min(scores, key=lambda name: scores[name])
        # Nothing is limiting a world that scores full marks everywhere;
        # naming an arbitrary factor there would read as a complaint.
        return worst if scores[worst] < 1.0 else ""
