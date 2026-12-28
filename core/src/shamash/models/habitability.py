import math

import shamash as sh

FACTOR_FLOOR = 0.01
ZONE_TOLERANCE = 0.12

HABITABILITY_FACTORS = []


def habitability_factor(name, weight=1.0):
    def decorator(func):
        HABITABILITY_FACTORS.append((name, func, weight))
        return func

    return decorator


def band(value, low, high, scale):
    if low <= value <= high:
        return 1.0
    distance = (low - value) if value < low else (value - high)
    return max(FACTOR_FLOOR, math.exp(-((distance / scale) ** 2)))


def ramp(value, zero_at, one_at, floor=FACTOR_FLOOR):
    if one_at == zero_at:
        return 1.0
    fraction = (value - zero_at) / (one_at - zero_at)
    return max(floor, min(1.0, fraction))


def mean_flux_distance(orbit):
    if orbit.eccentricity >= 1:
        return math.inf
    return orbit.semi_major_axis * (1 - orbit.eccentricity**2) ** 0.25


@habitability_factor("solid_surface", weight=0.0)
def _solid_surface(body):
    return 0.0 if body.mass >= sh.models.GAS_GIANT_MASS else 1.0


@habitability_factor("habitable_zone", weight=3.0)
def _habitable_zone(body):
    inner, outer = body.habitability_star().habitable_zone
    distance = mean_flux_distance(body.habitability_stellar_orbit())
    return band(math.log(distance), math.log(inner), math.log(outer), ZONE_TOLERANCE)


@habitability_factor("stellar_mass")
def _stellar_mass(body):
    from naturedynamics import constants as nd_constants

    solar_masses = body.habitability_star().mass / nd_constants.SOLAR_MASS
    return band(solar_masses, 0.5, 1.4, 0.3)


@habitability_factor("stellar_age")
def _stellar_age(body):
    from naturedynamics import constants as nd_constants

    age_gyr = (
        body.habitability_star().current_age / nd_constants.EARTH_ORBITAL_PERIOD / 1e9
    )
    return ramp(age_gyr, 0.5, 3.5)


@habitability_factor("atmosphere_present", weight=3.0)
def _atmosphere_present(body):
    return 1.0 if body.habitability_atmosphere() is not None else 0.0


@habitability_factor("atmospheric_oxygen", weight=2.0)
def _atmospheric_oxygen(body):
    from naturedynamics import constants as nd_constants

    atmosphere = body.habitability_atmosphere()
    if atmosphere is None:
        return None
    atmospheres = atmosphere.atmospheric_pressure / nd_constants.ATMOSPHERIC_PRESSURE
    partial = atmosphere.full_composition.get("o_2", 0.0) * atmospheres
    return band(partial, 15.0, 25.0, 8.0)


@habitability_factor("atmospheric_carbon_dioxide", weight=2.0)
def _atmospheric_carbon_dioxide(body):
    atmosphere = body.habitability_atmosphere()
    if atmosphere is None:
        return None
    return band(atmosphere.full_composition.get("co_2", 0.0), 0.0, 0.5, 1.5)


@habitability_factor("atmospheric_pressure", weight=2.0)
def _atmospheric_pressure(body):
    from naturedynamics import constants as nd_constants

    atmosphere = body.habitability_atmosphere()
    if atmosphere is None:
        return None
    atmospheres = atmosphere.atmospheric_pressure / nd_constants.ATMOSPHERIC_PRESSURE
    return band(atmospheres, 0.5, 2.0, 0.6)


@habitability_factor("surface_temperature", weight=3.0)
def _surface_temperature(body):
    if not hasattr(type(body), "surface_temperature"):
        return None
    orbit = body.habitability_stellar_orbit()
    perihelion, _ = body.surface_temperature
    mean = perihelion * (orbit.perihelion_distance / mean_flux_distance(orbit)) ** 0.5
    return band(mean, 273.0, 323.0, 25.0)


@habitability_factor("atmosphere_retention", weight=2.0)
def _atmosphere_retention(body):
    return ramp(body.escape_velocity, 3000.0, 7000.0)


@habitability_factor("magnetic_shielding")
def _magnetic_shielding(body):
    magnetosphere = body.habitability_magnetosphere()
    if magnetosphere is None:
        return None
    return ramp(magnetosphere.magnetopause_standoff / body.radius, 1.0, 3.0, floor=0.25)


@habitability_factor("orbital_stability", weight=3.0)
def _orbital_stability(body):
    if not hasattr(type(body), "stable"):
        return None
    return 1.0 if body.stable else 0.0


class Habitable:
    def habitability_star(self):
        raise NotImplementedError(
            f"{type(self).__name__} must provide habitability_star"
        )

    def habitability_stellar_orbit(self):
        raise NotImplementedError(
            f"{type(self).__name__} must provide habitability_stellar_orbit"
        )

    def habitability_atmosphere(self):
        return sh.god.summons_companion(self._id, sh.models.Atmosphere)

    def habitability_magnetosphere(self):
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
        domain=sh.utils.span(0, 1),
        description="Probability (0-1) this body could host life -- a "
        "weighted geometric mean of habitability_factors. A zero from any "
        "veto factor (solid_surface, atmosphere_present, orbital_stability) "
        "takes the whole score to zero; otherwise mediocre factors give a "
        "mediocre score rather than decaying toward nothing. Earth = 1.000, "
        "Mars = 0.270, the Moon = 0.000 (vetoed by atmosphere_present).",
    )
    def habitability(self) -> float:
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
        description="Whether the star's habitable_zone holds this body's "
        "orbit around it at (periapsis, apoapsis). An eccentric orbit can "
        "leave the zone at one end. A moon is judged by its planet's orbit.",
    )
    def habitable_zone_orbit(self) -> tuple[bool, bool]:
        inner, outer = self.habitability_star().habitable_zone
        orbit = self.habitability_stellar_orbit()
        return (
            inner <= orbit.perihelion_distance <= outer,
            inner <= orbit.aphelion_distance <= outer,
        )

    @property
    @sh.utils.PropertyMeta(
        si_unit=None,
        export_unit=None,
        description="The name of the single worst-scoring habitability "
        "factor -- what to fix first. Blank when every factor scores "
        "full marks.",
    )
    def habitability_limiting_factor(self) -> str:
        scores = self.habitability_factors
        if not scores:
            return ""
        worst = min(scores, key=lambda name: scores[name])
        return worst if scores[worst] < 1.0 else ""
