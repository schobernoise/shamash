import math
from dataclasses import dataclass, field

from qworldcreator.models.existence import Metaphysical
from qworldcreator.models.god import god
from qworldcreator.naturedynamics.naturedynamics.astrophysics import planetary, stellar


@dataclass(kw_only=True, repr=False)
class Orbit(Metaphysical):
    semi_major_axis: float
    eccentricity: float
    inclination: float
    longitude_of_periapsis: float

    parent_celestial_object: str = field(default_factory=str)

    @property
    def longitude_of_apoapsis(self) -> float:
        """Longitude of apoapsis (radians): longitude_of_periapsis + pi, wrapped to 2*pi."""
        return (self.longitude_of_periapsis + math.pi) % (2 * math.pi)

    def _speed_at(self, orbital_radius: float) -> float:
        """Orbital speed (m/s) at a given orbital_radius (m) via vis-viva.

        orbital_radius: distance (m) from the parent body at the point
        of interest (e.g. perihelion_distance or aphelion_distance).
        """
        central_mass = god.summons(self.parent_celestial_object).mass
        return planetary.vis_viva_equation(
            central_mass, orbital_radius, self.semi_major_axis
        )

    @property
    def v_periapsis(self) -> float:
        """Orbital speed (m/s) at periapsis."""
        return self._speed_at(self.perihelion_distance)

    @property
    def v_apoapsis(self) -> float:
        """Orbital speed (m/s) at apoapsis."""
        return self._speed_at(self.aphelion_distance)

    @property
    def current_speed(self) -> float:
        """Not implemented: needs the current true_anomaly, which needs a
        current-time/epoch concept this app doesn't track yet."""
        raise NotImplementedError(
            "current_speed requires true_anomaly, which requires a "
            "current-time/epoch model that doesn't exist yet"
        )

    @property
    def orbital_period(self) -> float:
        """Orbital period (s) from semi_major_axis (m) and the parent
        body's mass (kg, looked up via god.summons)."""
        central_mass = god.summons(self.parent_celestial_object).mass
        return planetary.kepler_third_law(self.semi_major_axis, central_mass)

    @property
    def raan(self) -> float:
        """Not implemented: right ascension of the ascending node isn't
        derivable from the other orbital elements stored on this model —
        it's an independent input this dataclass doesn't have a field for."""
        raise NotImplementedError("raan is not tracked as a field on Orbit")

    @property
    def true_anomaly(self) -> float:
        """Not implemented: requires solving Kepler's equation for a given
        current time, and there's no current-time/epoch concept tracked
        anywhere in this app yet."""
        raise NotImplementedError(
            "true_anomaly requires a current-time/epoch model that doesn't exist yet"
        )

    @property
    def perihelion_distance(self) -> float:
        """Closest distance to the parent body (m), from semi_major_axis (m) and eccentricity."""
        return stellar.perihelion_distance(self.semi_major_axis, self.eccentricity)

    @property
    def aphelion_distance(self) -> float:
        """Farthest distance from the parent body (m), from semi_major_axis (m) and eccentricity."""
        return stellar.aphelion_distance(self.semi_major_axis, self.eccentricity)
