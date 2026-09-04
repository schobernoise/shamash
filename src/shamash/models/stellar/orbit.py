import math
from dataclasses import dataclass, field

import shamash as sh
from naturedynamics.astrophysics import planetary, stellar


def orbital_distance_unit(orbit) -> sh.utils.units.LengthUnit:
    """Pick the export unit for an orbital distance from what it orbits.

    A planet's orbit around a star reads naturally in AU, a moon's orbit
    around a planet in kilometres — the same convention data/default.yml
    uses for its two orbits. Star is resolved through sh at call time,
    not at module level, because star.py reaches back here through
    CelestialService.
    """
    parent = sh.god.summons(orbit.parent_celestial_object)
    return (
        sh.utils.units.LengthUnit.ASOL
        if isinstance(parent, sh.models.Star)
        else sh.utils.units.LengthUnit.KM
    )


@dataclass(kw_only=True, repr=False)
class Orbit(sh.models.Metaphysical):
    semi_major_axis: float = field(
        metadata={
            "si_unit": sh.utils.units.LengthUnit.M,
            "export_unit": orbital_distance_unit,
            "required": True,
            "description": "Average orbital distance from the parent body "
            "-- around a star this reads in ASol, around a planet in km.",
        }
    )
    eccentricity: float = field(
        metadata={
            "required": True,
            "description": "How elliptical the orbit is: 0 = perfect "
            "circle, close to 1 = highly elongated. Earth = 0.0167.",
        }
    )
    inclination: float = field(
        metadata={
            "si_unit": sh.utils.units.AngleUnit.RAD,
            "export_unit": sh.utils.units.AngleUnit.DEG,
            "required": True,
        }
    )
    longitude_of_periapsis: float = field(
        metadata={
            "si_unit": sh.utils.units.AngleUnit.RAD,
            "export_unit": sh.utils.units.AngleUnit.DEG,
            "required": True,
        }
    )

    # No default: an empty parent id loaded silently and then failed as a
    # missing-entity summons in orbital_period/v_periapsis.
    parent_celestial_object: str = field(metadata={"required": True})

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.AngleUnit.RAD, export_unit=sh.utils.units.AngleUnit.DEG
    )
    def longitude_of_apoapsis(self) -> float:
        """Longitude of apoapsis (radians): longitude_of_periapsis + pi, wrapped to 2*pi."""
        return (self.longitude_of_periapsis + math.pi) % (2 * math.pi)

    def _speed_at(self, orbital_radius: float) -> float:
        """Orbital speed (m/s) at a given orbital_radius (m) via vis-viva.

        orbital_radius: distance (m) from the parent body at the point
        of interest (e.g. perihelion_distance or aphelion_distance).
        """
        central_mass = sh.god.summons(self.parent_celestial_object).mass
        return planetary.vis_viva_equation(
            central_mass, orbital_radius, self.semi_major_axis
        )

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.VelocityUnit.M_S,
        export_unit=sh.utils.units.VelocityUnit.M_S,
    )
    def v_periapsis(self) -> float:
        """Orbital speed (m/s) at periapsis."""
        return self._speed_at(self.perihelion_distance)

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.VelocityUnit.M_S,
        export_unit=sh.utils.units.VelocityUnit.M_S,
    )
    def v_apoapsis(self) -> float:
        """Orbital speed (m/s) at apoapsis."""
        return self._speed_at(self.aphelion_distance)

    # @property
    # @sh.utils.PropertyMeta(si_unit=sh.utils.units.VelocityUnit.M_S, export_unit=sh.utils.units.VelocityUnit.M_S)
    # def current_speed(self) -> float:
    #     """Not implemented: needs the current true_anomaly, which needs a
    #     current-time/epoch concept this app doesn't track yet."""
    #     raise NotImplementedError(
    #         "current_speed requires true_anomaly, which requires a "
    #         "current-time/epoch model that doesn't exist yet"
    #     )

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.TimeUnit.S, export_unit=sh.utils.units.TimeUnit.S
    )
    def orbital_period(self) -> float:
        """Orbital period (s) from semi_major_axis (m) and the parent
        body's mass (kg, looked up via god.summons)."""
        central_mass = sh.god.summons(self.parent_celestial_object).mass
        return planetary.kepler_third_law(self.semi_major_axis, central_mass)

    # @property
    # @sh.utils.PropertyMeta(si_unit=sh.utils.units.AngleUnit.RAD, export_unit=sh.utils.units.AngleUnit.DEG)
    # def raan(self) -> float:
    #     """Not implemented: right ascension of the ascending node isn't
    #     derivable from the other orbital elements stored on this model —
    #     it's an independent input this dataclass doesn't have a field for."""
    #     raise NotImplementedError("raan is not tracked as a field on Orbit")

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.AngleUnit.RAD, export_unit=sh.utils.units.AngleUnit.DEG
    )
    def true_anomaly(self) -> float:
        """Not implemented: requires solving Kepler's equation for a given
        current time, and there's no current-time/epoch concept tracked
        anywhere in this app yet."""
        raise NotImplementedError(
            "true_anomaly requires a current-time/epoch model that doesn't exist yet"
        )

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.LengthUnit.M, export_unit=orbital_distance_unit
    )
    def perihelion_distance(self) -> float:
        """Closest distance to the parent body (m), from semi_major_axis (m) and eccentricity."""
        return stellar.perihelion_distance(self.semi_major_axis, self.eccentricity)

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.LengthUnit.M, export_unit=orbital_distance_unit
    )
    def aphelion_distance(self) -> float:
        """Farthest distance from the parent body (m), from semi_major_axis (m) and eccentricity."""
        return stellar.aphelion_distance(self.semi_major_axis, self.eccentricity)
