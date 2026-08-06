from dataclasses import dataclass

from qworldcreator.core.config import settings
from qworldcreator.naturedynamics.naturedynamics.astrophysics.tidal import (
    stellar,
    planetary,
)


@dataclass(kw_only=True, repr=False)
class Orbit:
    semi_major_axis: float
    eccentricity: float
    inclination: float
    longitude_of_periapsis: float

    parent_celestial_object: str = field(default_factory=str)

    @property
    def longitude_of_apoapsis(self) -> float:
        pass

    @property
    def v_periapsis(self) -> float:
        pass

    @property
    def v_apoapsis(self) -> float:
        pass

    @property
    def current_speed(self) -> float:
        pass

    # TODO: Convert from seconds to EarthHours, to conform with Rotation Period of Planet
    @property
    def orbital_period(self) -> float:
        return planetary.kepler_third_law(
            self.semi_major_axis, self.parent_celestial_object.mass
        )

    # right ascension of the ascending node
    @property
    def raan(self) -> float:
        pass

    @property
    def true_anomaly(self) -> float:
        pass

    @property
    def perihelion_distance(self) -> float:
        return stellar.perihelion_distance(self.semi_major_axis, self.eccentricity)

    @property
    def aphelion_distance(self) -> float:
        return stellar.aphelion_distance(self.semi_major_axis, self.eccentricity)
