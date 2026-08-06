from dataclasses import dataclass
from qworldcreator.models.god import god
from qworldcreator.utils.enums import EclipsesPossible
from qworldcreator.naturedynamics.naturedynamics.astrophysics import tidal


@dataclass
class Moon:

    albedo_bond: float
    albedo_gemoetric: float

    parent_orbit: str
    parent_planet: str

    @property
    def tidal_force(self) -> float:
        pass

    @property
    def stable(self) -> bool:
        return self.orbit.apoapsis < 0.5 * self.hill_radius

    @property
    def escape_velocity(self) -> float:
        pass

    @property
    def inner_moon_zone(self) -> float:
        pass

    @property
    def outer_moon_zone(self) -> float:
        pass

    @property
    def abolute_magnitude(self) -> float:
        pass

    @property
    def brightness(self) -> float:
        pass

    # TODO Unify this with the planet-star tidal forces
    @property
    def main_planet_tidal_forces(self) -> tuple[float]:
        _planet = god.summons(self.parent_planet)
        _orbit = god.summons(self.parent_orbit)
        min_tidal_force = tidal.tidal_force(
            _planet.mass, self.mass, _orbit.aphelion_distance, _orbit.self.radius
        )
        max_tidal_force = tidal.tidal_force(
            _planet.mass, self.mass, _orbit.perihelion_distance, _orbit.self.radius
        )
        return (min_tidal_force, max_tidal_force)

    @property
    def main_planet_tidal_range(self) -> tuple[float]:
        _planet = god.summons(self.parent_planet)
        _orbit = god.summons(self.parent_orbit)
        min_tidal_range = tidal.tidal_range(
            _planet.mass, self.mass, _orbit.self.radius, _orbit.aphelion_distance
        )
        max_tidal_range = tidal.tidal_range(
            _planet.mass, self.mass, _orbit.self.radius, _orbit.perihelion_distance
        )
        return (min_tidal_range, max_tidal_range)

    @property
    def main_planet_tidal_period(self) -> float:
        _orbit = god.summons(self.parent_orbit)
        return tidal.tidal_period(_planet.rotation_period, _orbit.orbital_period)

    # @property
    # def main_planet_tidal_water_levels(self) -> float:
    #     return(tidal.tidal_water_level(0,self.tidal_range

    # Relative properties, default is from Home planet

    def eclipses_possible(
        self, observer=god.summons(self.parent_planet)
    ) -> EclipsesPossible:
        pass

    def apparent_size(self, observer=god.summons(self.parent_planet)) -> float:
        pass

    def apparent_magnitude(self, observer=god.summons(self.parent_planet)) -> float:
        pass
