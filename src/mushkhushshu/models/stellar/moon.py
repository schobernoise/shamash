import math
from dataclasses import dataclass, field

import mushkhushshu as mk
from mushkhushshu.naturedynamics.naturedynamics import constants as nd_constants
from mushkhushshu.naturedynamics.naturedynamics.astrophysics import (
    photometry,
    planetary,
    tidal,
)


@dataclass(kw_only=True, repr=False)
class Moon(mk.models.Object):
    mass: float = field(
        metadata={
            "si_unit": mk.utils.units.MassUnit.KG,
            "export_unit": mk.utils.units.MassUnit.MMOON,
            "required": True,
        }
    )
    density: float = field(
        metadata={
            "si_unit": mk.utils.units.DensityUnit.KG_M3,
            "export_unit": mk.utils.units.DensityUnit.KG_M3,
            "required": True,
        }
    )
    albedo_bond: float = field(metadata={"required": True})
    albedo_gemoetric: float = field(metadata={"required": True})

    parent_orbit: str = field(metadata={"required": True})
    parent_planet: str = field(metadata={"required": True})

    @property
    @mk.utils.PropertyMeta(
        si_unit=mk.utils.units.LengthUnit.M, export_unit=mk.utils.units.LengthUnit.RMOON
    )
    def radius(self) -> float:
        """Radius (m) from mass (kg) and density (kg/m^3), sphere volume."""
        return planetary.sphere_radius_from_mass_density(self.mass, self.density)

    @property
    @mk.utils.PropertyMeta(
        si_unit=mk.utils.units.LengthUnit.M, export_unit=mk.utils.units.LengthUnit.M
    )
    def outer_moon_zone(self) -> float:
        """Farthest stable distance (m) from the parent planet: half the Hill
        radius of the *planet* with respect to its star — the region where the
        planet's gravity dominates the star's tidal pull. Uses the planet's
        perihelion (worst case, sphere at its smallest) and the 0.5 prograde
        stability factor. The same threshold `stable` checks against.
        """
        planet = mk.god.summons(self.parent_planet)
        star = mk.god.summons(planet.parent_star)
        planet_orbit = mk.god.summons(planet.parent_orbit)
        hill_sphere = planetary.hill_sphere_radius(
            star.mass, planet.mass, planet_orbit.perihelion_distance
        )
        return 0.5 * hill_sphere

    @property
    @mk.utils.PropertyMeta(
        si_unit=mk.utils.units.LengthUnit.M, export_unit=mk.utils.units.LengthUnit.M
    )
    def inner_moon_zone(self) -> float:
        """Roche limit (m): closest stable distance from the parent planet.

        From the parent planet's mass (kg) and radius (m), and this
        moon's density (kg/m^3), via naturedynamics.astrophysics.planetary
        .roche_limit.
        """
        planet = mk.god.summons(self.parent_planet)
        return planetary.roche_limit(planet.mass, planet.radius, self.density)

    @property
    def stable(self) -> bool:
        """Whether the orbit's aphelion distance (m) stays inside outer_moon_zone."""
        orbit = mk.god.summons(self.parent_orbit)
        return orbit.aphelion_distance < self.outer_moon_zone

    @property
    @mk.utils.PropertyMeta(
        si_unit=mk.utils.units.VelocityUnit.M_S,
        export_unit=mk.utils.units.VelocityUnit.M_S,
    )
    def escape_velocity(self) -> float:
        """Escape velocity (m/s) from mass (kg) and radius (m)."""
        return planetary.escape_velocity(self.mass, self.radius)

    @property
    @mk.utils.PropertyMeta(
        si_unit=mk.utils.units.IdentityUnit.TIDAL_GRADIENT,
        export_unit=mk.utils.units.IdentityUnit.TIDAL_GRADIENT,
    )
    def tidal_force(self) -> float:
        """Tidal acceleration gradient (m/s^2/m) from the parent planet.

        Evaluated at the orbit's semi_major_axis (m) as a representative
        distance — orbital distance actually varies between perihelion
        and aphelion, but there's no current-time/epoch model to pick an
        exact point (same limitation as Orbit.true_anomaly).
        """
        planet = mk.god.summons(self.parent_planet)
        orbit = mk.god.summons(self.parent_orbit)
        return tidal.tidal_force(
            planet.mass, self.mass, orbit.semi_major_axis, self.radius
        )

    @property
    @mk.utils.PropertyMeta(
        si_unit=mk.utils.units.PowerUnit.W, export_unit=mk.utils.units.PowerUnit.W
    )
    def _reflected_luminosity(self) -> float:
        """Luminosity-equivalent (W) of starlight this moon reflects.

        Approximated as albedo_bond times the stellar flux incident at
        the parent planet's orbital distance (m) from its star, times
        this moon's cross-sectional area (pi * radius^2, m^2).
        """
        planet = mk.god.summons(self.parent_planet)
        star = mk.god.summons(planet.parent_star)
        planet_orbit = mk.god.summons(planet.parent_orbit)
        incident_flux = photometry.inverse_square_flux(
            star.luminosity, planet_orbit.semi_major_axis
        )
        cross_section = math.pi * self.radius**2
        return photometry.reflected_luminosity(
            self.albedo_bond, incident_flux, cross_section
        )

    @property
    @mk.utils.PropertyMeta(
        si_unit=mk.utils.units.IdentityUnit.FLUX,
        export_unit=mk.utils.units.IdentityUnit.FLUX,
    )
    def brightness(self) -> float:
        """Apparent brightness (W/m^2) of reflected light, seen from parent_planet."""
        distance = math.dist(self.position, mk.god.summons(self.parent_planet).position)
        return photometry.inverse_square_flux(self._reflected_luminosity, distance)

    @property
    @mk.utils.PropertyMeta(
        si_unit=mk.utils.units.IdentityUnit.MAG,
        export_unit=mk.utils.units.IdentityUnit.MAG,
    )
    def absolute_magnitude(self) -> float:
        """Magnitude-scale brightness of reflected light vs solar luminosity.

        Reuses the same solar-calibrated magnitude scale as Star.magnitude
        (naturedynamics.constants.SOLAR_ABSOLUTE_MAGNITUDE/SOLAR_LUMINOSITY),
        treating _reflected_luminosity as this moon's effective luminosity
        — an approximation, not the IAU H-G system used for real
        solar-system bodies.
        """
        return photometry.absolute_magnitude(
            self._reflected_luminosity,
            nd_constants.SOLAR_LUMINOSITY,
            nd_constants.SOLAR_ABSOLUTE_MAGNITUDE,
        )

    # TODO Unify this with the planet-star tidal forces
    @property
    @mk.utils.PropertyMeta(
        si_unit=mk.utils.units.IdentityUnit.TIDAL_GRADIENT,
        export_unit=mk.utils.units.IdentityUnit.TIDAL_GRADIENT,
    )
    def main_planet_tidal_forces(self) -> tuple[float, float]:
        """Min/max tidal acceleration gradient (m/s^2/m) from the parent planet.

        Uses tidal.tidal_force(primary_mass, secondary_mass, distance,
        radius) at aphelion (min) and perihelion (max) distance (m), with
        this moon's own radius (m) as the body receiving tides.
        """
        _planet = mk.god.summons(self.parent_planet)
        _orbit = mk.god.summons(self.parent_orbit)
        min_tidal_force = tidal.tidal_force(
            _planet.mass, self.mass, _orbit.aphelion_distance, self.radius
        )
        max_tidal_force = tidal.tidal_force(
            _planet.mass, self.mass, _orbit.perihelion_distance, self.radius
        )
        return (min_tidal_force, max_tidal_force)

    @property
    @mk.utils.PropertyMeta(
        si_unit=mk.utils.units.LengthUnit.M, export_unit=mk.utils.units.LengthUnit.M
    )
    def main_planet_tidal_range(self) -> tuple[float, float]:
        """Min/max tidal range (m) raised on this moon by the parent planet.

        Uses tidal.tidal_range(inducing_mass, receiving_mass,
        receiving_radius, distance) at aphelion (min) and perihelion
        (max) distance (m), with this moon's own radius (m).
        """
        _planet = mk.god.summons(self.parent_planet)
        _orbit = mk.god.summons(self.parent_orbit)
        min_tidal_range = tidal.tidal_range(
            _planet.mass, self.mass, self.radius, _orbit.aphelion_distance
        )
        max_tidal_range = tidal.tidal_range(
            _planet.mass, self.mass, self.radius, _orbit.perihelion_distance
        )
        return (min_tidal_range, max_tidal_range)

    @property
    @mk.utils.PropertyMeta(
        si_unit=mk.utils.units.TimeUnit.S, export_unit=mk.utils.units.TimeUnit.S
    )
    def main_planet_tidal_period(self) -> float:
        """Tidal period (s) from the parent planet's rotation_period (s)
        and this moon's orbital_period (s)."""
        _planet = mk.god.summons(self.parent_planet)
        _orbit = mk.god.summons(self.parent_orbit)
        return tidal.tidal_period(_planet.rotation_period, _orbit.orbital_period)

    # @property
    # def main_planet_tidal_water_levels(self) -> float:
    #     return(tidal.tidal_water_level(0,self.tidal_range

    # Relative properties, default is from Home planet

    def eclipses_possible(
        self, observer: str | None = None
    ) -> mk.utils.enums.EclipsesPossible:
        """Whether angular sizes make eclipses geometrically possible.

        observer: id of the observing body (defaults to parent_planet).
        Compares this moon's and the parent star's apparent_size(observer)
        (radians) — necessary but not sufficient: real eclipses also need
        orbital-plane alignment, which isn't modeled (no current-time/
        epoch concept exists yet, same limitation as Orbit.true_anomaly).
        """
        observer = observer or self.parent_planet
        star = mk.god.summons(mk.god.summons(self.parent_planet).parent_star)
        ratio = self.apparent_size(observer) / star.apparent_size(observer)
        if 0.9 <= ratio <= 1.1:
            return mk.utils.enums.EclipsesPossible.YES
        if 0.5 <= ratio <= 2.0:
            return mk.utils.enums.EclipsesPossible.PARTLY
        return mk.utils.enums.EclipsesPossible.NO

    def apparent_size(self, observer: str | None = None) -> float:
        """Angular diameter (radians) as seen from observer (defaults to parent_planet)."""
        observer = observer or self.parent_planet
        distance = math.dist(self.position, mk.god.summons(observer).position)
        return photometry.angular_diameter(self.radius, distance)

    def apparent_magnitude(self, observer: str | None = None) -> float:
        """Apparent magnitude as seen from observer (defaults to parent_planet)."""
        observer = observer or self.parent_planet
        distance_pc = (
            math.dist(self.position, mk.god.summons(observer).position)
            / nd_constants.PARSEC
        )
        return photometry.apparent_magnitude(self.absolute_magnitude, distance_pc)
