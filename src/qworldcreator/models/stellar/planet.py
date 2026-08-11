from dataclasses import dataclass, field

from qworldcreator.models.existence import Object
from qworldcreator.models.god import god
from qworldcreator.naturedynamics.naturedynamics.astrophysics import planetary, tidal


@dataclass(kw_only=True, repr=False)
class Planet(Object):
    density: float
    albedo_bond: float
    greenhouse_effect: float
    height_observer: float
    rotation_period: float
    subsolar_longitude: float

    parent_star: str
    parent_orbit: str
    moons: list[str] = field(default_factory=list)
    orbits: list[str] = field(default_factory=list)

    def __post_init__(self):
        self.main_star_apparent_size = self.calc_main_star_apparent_size()
        self.main_star_apparent_magnitude = self.calc_main_star_apparent_magnitude()
        self.main_star_apparent_brightness = self.main_star_apparent_brightness()
        self.main_star_tidal_forces = self.calc_main_star_tidal_forces()
        self.max_total_tidal_forces = self.calc_max_total_tidal_forces()

    @property
    def radius(self) -> float:
        """Radius (m) from mass (kg) and density (kg/m^3), sphere volume."""
        return planetary.sphere_radius_from_mass_density(self.mass, self.density)

    @property
    def gravity(self) -> float:
        """Gravitational acceleration (m/s^2) at height_observer (m) above the surface."""
        return planetary.planetary_surface_gravity(
            self.mass, self.radius + self.height_observer
        )

    def horizon_distance(self) -> float:
        return planetary.distance_to_horizon(self.height_observer, self.radius)

    @property
    def escape_velocity(self) -> float:
        return planetary.escape_velocity(self.mass, self.radius)

    @property
    def surface_gravity(self) -> float:
        """Gravitational acceleration (m/s^2) at the surface (radius, m)."""
        return planetary.planetary_surface_gravity(self.mass, self.radius)

    # TODO should also take atmospheric composition into account, once
    # Atmosphere is wired up with real composition data
    @property
    def habitable(self) -> bool:
        """Whether this planet's orbit falls within its star's habitable zone."""
        star = god.summons(self.parent_star)
        orbit = god.summons(self.parent_orbit)
        inner, outer = star.habitable_zone
        return inner <= orbit.semi_major_axis <= outer

    def calc_main_star_apparent_size(self) -> tuple[float, float:wa]:
        """Angular diameter (radians) of the parent star, as seen from here."""
        star = god.summons(self.parent_star)
        return star.apparent_size(self._id)

    def calc_main_star_apparent_brightness(self) -> tuple[float, float]:
        """Flux (W/m^2) received here from the parent star."""
        star = god.summons(self.parent_star)
        return star.apparent_brightness(self._id)

    def calc_main_star_apparent_magnitude(self) -> tuple[float, float]:
        """Apparent magnitude of the parent star, as seen from here."""
        star = god.summons(self.parent_star)
        return star.apparent_magnitude(self._id)

    def calc_main_star_tidal_forces(self) -> tuple[float, float]:
        """Min/max tidal acceleration gradient (m/s^2/m) from the parent star.

        Uses tidal.tidal_force(primary_mass, secondary_mass, distance,
        radius) at aphelion (min) and perihelion (max) distance (m), with
        this planet's own radius (m) as the body receiving tides.
        """
        _star = god.summons(self.parent_star)
        _orbit = god.summons(self.parent_orbit)
        min_tidal_force = tidal.tidal_force(
            _star.mass, self.mass, _orbit.aphelion_distance, self.radius
        )
        max_tidal_force = tidal.tidal_force(
            _star.mass, self.mass, _orbit.perihelion_distance, self.radius
        )
        return (min_tidal_force, max_tidal_force)

    def calc_max_total_tidal_forces(self) -> float:
        """Max tidal acceleration gradient (m/s^2/m) from the star plus all moons."""
        max_force = self.main_star_tidal_forces[1]
        for moon_id in self.moons:
            max_force += god.summons(moon_id).main_planet_tidal_forces[1]
        return max_force
