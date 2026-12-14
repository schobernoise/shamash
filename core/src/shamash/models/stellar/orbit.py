import math
from dataclasses import dataclass, field

import shamash as sh
from naturedynamics.astrophysics import planetary, stellar


def orbital_distance_unit(orbit) -> sh.utils.units.LengthUnit:
    parent = sh.god.summons(orbit.parent_celestial_object)
    return (
        sh.utils.units.LengthUnit.ASOL
        if isinstance(parent, sh.models.Star)
        else sh.utils.units.LengthUnit.KM
    )


def orbit_span(orbit) -> tuple:
    if orbital_distance_unit(orbit) is sh.utils.units.LengthUnit.ASOL:
        # KOI-1843.03, https://science.nasa.gov/exoplanet-catalog/koi-1843-03/;
        # COCONUTS-2b, https://exoplanetarchive.ipac.caltech.edu/overview/COCONUTS-2
        return sh.utils.span(0.0048, 7500, sh.utils.units.LengthUnit.ASOL, "log")
    # Phobos and Neso (unverified)
    return sh.utils.span(9400, 5.0e7, sh.utils.units.LengthUnit.KM, "log")


@dataclass(kw_only=True, repr=False)
class Orbit(sh.models.Metaphysical):
    semi_major_axis: float = field(
        metadata={
            "plausible": orbit_span,
            "si_unit": sh.utils.units.LengthUnit.M,
            "export_unit": orbital_distance_unit,
            "required": True,
            "description": "Average orbital distance from the parent body "
            "-- around a star this reads in ASol, around a planet in km.",
        }
    )
    eccentricity: float = field(
        metadata={
            # HD 20782 b, https://arxiv.org/abs/1511.08679
            "plausible": sh.utils.span(0, 0.97),
            "required": True,
            "description": "How elliptical the orbit is: 0 = perfect "
            "circle, close to 1 = highly elongated. Earth = 0.0167.",
        }
    )
    inclination: float = field(
        metadata={
            "domain": sh.utils.span(0, 180, sh.utils.units.AngleUnit.DEG),
            "si_unit": sh.utils.units.AngleUnit.RAD,
            "export_unit": sh.utils.units.AngleUnit.DEG,
            "required": True,
            "description": "How tilted this orbit is relative to the "
            "primary habitable world's orbital plane, 0-180°. The "
            "primary world itself: 0°. Lower is better for a stable "
            "system; major moons especially should stay very low.",
        }
    )
    longitude_of_periapsis: float = field(
        metadata={
            "domain": sh.utils.span(0, 360, sh.utils.units.AngleUnit.DEG),
            "si_unit": sh.utils.units.AngleUnit.RAD,
            "export_unit": sh.utils.units.AngleUnit.DEG,
            "required": True,
            "description": "Where in the orbit periapsis (closest "
            "approach) falls, 0-360°. Mostly free choice -- it fixes the "
            "orbit's orientation in 3D space (together with "
            "subsolar_longitude) without needing to mean anything else "
            "on its own. Earth ≈ 283°.",
        }
    )
    raan: float | None = field(
        default=None,
        metadata={
            "domain": sh.utils.span(0, 360, sh.utils.units.AngleUnit.DEG),
            "si_unit": sh.utils.units.AngleUnit.RAD,
            "export_unit": sh.utils.units.AngleUnit.DEG,
            "description": "Longitude of the ascending node, 0-360°: where "
            "a tilted orbit rises through the primary world's orbital "
            "plane, measured from the vernal equinox direction. Only "
            "matters once inclination is above 0°; a Blender scene treats "
            "an unset one as 0°.",
        },
    )

    parent_celestial_object: str = field(
        metadata={
            "required": True,
            "parent_needs": ("mass",),
            "backref": "orbits",
            "description": "Id of the Star or Planet this orbit "
            "circles. Decides both the export unit (ASol around a Star, "
            "km around a Planet) and, on create, which collision rules "
            "apply.",
        }
    )

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.AngleUnit.RAD,
        export_unit=sh.utils.units.AngleUnit.DEG,
        description="Where apoapsis (farthest point) falls: "
        "longitude_of_periapsis + 180°, wrapped to stay in 0-360°.",
    )
    def longitude_of_apoapsis(self) -> float:
        return (self.longitude_of_periapsis + math.pi) % (2 * math.pi)

    def _speed_at(self, orbital_radius: float) -> float:
        central_mass = sh.god.summons(self.parent_celestial_object).mass
        return planetary.vis_viva_equation(
            central_mass, orbital_radius, self.semi_major_axis
        )

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.VelocityUnit.M_S,
        export_unit=sh.utils.units.VelocityUnit.M_S,
        description="Orbital speed at periapsis (closest approach) -- "
        "the fastest point of the orbit, via the vis-viva equation.",
        docs="Orbit/orbit-speed",
    )
    def v_periapsis(self) -> float:
        return self._speed_at(self.perihelion_distance)

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.VelocityUnit.M_S,
        export_unit=sh.utils.units.VelocityUnit.M_S,
        description="Orbital speed at apoapsis (farthest point) -- the "
        "slowest point of the orbit.",
        docs="Orbit/orbit-speed",
    )
    def v_apoapsis(self) -> float:
        return self._speed_at(self.aphelion_distance)

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.TimeUnit.S,
        export_unit=sh.utils.units.TimeUnit.S,
        description="One full orbit's duration -- one local year, via "
        "Kepler's third law from semi_major_axis and the parent body's "
        "mass.",
    )
    def orbital_period(self) -> float:
        central_mass = sh.god.summons(self.parent_celestial_object).mass
        return planetary.kepler_third_law(self.semi_major_axis, central_mass)

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.AngleUnit.RAD,
        export_unit=sh.utils.units.AngleUnit.DEG,
        description="Where the body currently sits along its orbit. Not "
        "implemented -- this needs solving Kepler's equation for a "
        "specific moment in time, and this app tracks no current-time/"
        "epoch concept. Always raises NotImplementedError; shown as "
        "unavailable with ?diagnostics=true, silently omitted otherwise.",
    )
    def true_anomaly(self) -> float:
        raise NotImplementedError(
            "true_anomaly requires a current-time/epoch model that doesn't exist yet"
        )

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.LengthUnit.M,
        export_unit=orbital_distance_unit,
        description="Closest distance to the parent body -- element 0 of "
        "every (perihelion, aphelion) pair computed elsewhere "
        "(surface_temperature, apparent_size, tidal forces).",
    )
    def perihelion_distance(self) -> float:
        return stellar.perihelion_distance(self.semi_major_axis, self.eccentricity)

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.LengthUnit.M,
        export_unit=orbital_distance_unit,
        description="Farthest distance from the parent body -- element 1 "
        "of every (perihelion, aphelion) pair.",
    )
    def aphelion_distance(self) -> float:
        return stellar.aphelion_distance(self.semi_major_axis, self.eccentricity)
