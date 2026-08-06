from dataclasses import dataclass

from qworldcreator.core.config import settings


@dataclass(kw_only=True, repr=False)
class Orbit:
    parent_celestial_object: str = field(default_factory=str)

    @property
    def semi_major_axis(self) -> float:
        pass

    @property
    def semi_minor_axis(self) -> float:
        pass

    @property
    def periapsis(self) -> float:
        pass

    @property
    def apoapsis(self) -> float:
        pass

    @property
    def v_periapsis(self) -> float:
        pass

    @property
    def v_apoapsis(self) -> float:
        pass

    @property
    def eccentricity(self) -> float:
        pass

    @property
    def inclination_deg(self) -> float:
        pass

    @property
    def current_speed(self) -> float:
        pass

    # right ascension of the ascending node
    @property
    def raan(self) -> float:
        pass

    @property
    def true_anomaly(self) -> float:
        pass


# TODO This generator function calculates Moon Orbits around a planet
def planet_orbit_generator(
    orbit_slots: int = settings.Config.DEFAULT_MOON_ORBIT_SLOTS,
    laplace_resonance: float = settings.Config.DEFAULT_LAPLACE_RESONANCE_RATIO,
    first_moon_orbit_radius: float = settings.Config.DEFAULT_FIRST_MOON_ORBIT_RADIUS,
) -> list[Orbit]:
    pass


def star_orbit_generator() -> list[Orbit]:
    pass
