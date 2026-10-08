import math
from dataclasses import dataclass, field

import shamash as sh
from naturedynamics import constants as nd_constants
from naturedynamics.astrophysics import (
    photometry,
    planetary,
    tidal,
)


@dataclass(kw_only=True, repr=False)
class Moon(sh.models.Object, sh.models.Habitable):
    mass: float = field(
        metadata={
            "si_unit": sh.utils.units.MassUnit.KG,
            "export_unit": sh.utils.units.MassUnit.MMOON,
            "required": True,
            "description": "The moon's mass, in Moon masses (Moon = 1 M☾). "
            "Should be less massive than its planet.",
        }
    )
    density: float = field(
        metadata={
            "si_unit": sh.utils.units.DensityUnit.KG_M3,
            "export_unit": sh.utils.units.DensityUnit.KG_M3,
            "required": True,
            "description": "Average density. Rocky moons: typically "
            "greater than 3 g/cm³. Our Moon = 3.34 g/cm³.",
        }
    )
    albedo_bond: float = field(
        metadata={
            "required": True,
            "description": "Bond albedo: fraction of incoming light "
            "reflected, 0 to 1. Feeds brightness/absolute_magnitude "
            "(reflected light) -- unlike a Planet, a Moon has no "
            "surface_temperature to feed instead. Our Moon = 0.136.",
        }
    )
    albedo_gemoetric: float = field(
        metadata={
            "required": True,
            "description": "Geometric albedo: reflectivity at zero phase "
            "angle (full illumination), as commonly tabulated for solar "
            "system bodies -- distinct from albedo_bond, which is the "
            "reflectivity across all angles. Our Moon ≈ 0.113. Not "
            "currently read by any calculation on this model.",
        }
    )
    height_observer: float | None = field(
        default=None,
        metadata={
            "si_unit": sh.utils.units.LengthUnit.M,
            "export_unit": sh.utils.units.LengthUnit.M,
            "description": "Eye height of an observer standing on this moon, "
            "for the view from its surface in a Blender scene. Optional: "
            "without one the observer stands as tall as on the parent planet.",
        },
    )

    parent_orbit: str = field(
        metadata={
            "required": True,
            "parent_needs": ("semi_major_axis",),
            "description": "Id of this moon's Orbit around parent_planet.",
        }
    )
    parent_planet: str = field(
        metadata={
            "required": True,
            # radius and parent_star are what main_planet_tidal_forces and
            # habitability_star read off the host; a Star has the first but
            # not the second, which is what makes it an illegal parent.
            "parent_needs": ("parent_star", "radius"),
            "backref": "moons",
            "description": "Id of the Planet this moon orbits.",
        }
    )

    def habitability_star(self):
        """Habitable hook: a moon reaches its star through its planet."""
        return sh.god.summons(sh.god.summons(self.parent_planet).parent_star)

    def habitability_stellar_orbit(self):
        """Habitable hook: a moon shares its planet's orbit around the star.

        `self.parent_orbit` is the orbit around the *planet*, which is not
        what the habitable-zone factor wants.
        """
        planet = sh.god.summons(self.parent_planet)
        return sh.god.summons(planet.parent_orbit)

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.LengthUnit.M,
        export_unit=sh.utils.units.LengthUnit.RMOON,
        description="Radius, from mass and density (sphere volume). Major "
        "moons (worth modelling for tides) typically exceed 0.173 R☾ -- "
        "our Moon defines that scale at 1 R☾.",
    )
    def radius(self) -> float:
        """Radius (m) from mass (kg) and density (kg/m^3), sphere volume."""
        return planetary.sphere_radius_from_mass_density(self.mass, self.density)

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.LengthUnit.M,
        export_unit=sh.utils.units.LengthUnit.M,
        description="Outer edge of where this moon can stay bound to its "
        "planet: half the planet's Hill radius with respect to its star, "
        "evaluated at the planet's perihelion. Past this, the star's "
        "gravity wins. What stable checks the orbit's aphelion against.",
    )
    def outer_moon_zone(self) -> float:
        """Farthest stable distance (m) from the parent planet: half the Hill
        radius of the *planet* with respect to its star — the region where the
        planet's gravity dominates the star's tidal pull. Uses the planet's
        perihelion (worst case, sphere at its smallest) and the 0.5 prograde
        stability factor. The same threshold `stable` checks against.
        """
        planet = sh.god.summons(self.parent_planet)
        star = sh.god.summons(planet.parent_star)
        planet_orbit = sh.god.summons(planet.parent_orbit)
        hill_sphere = planetary.hill_sphere_radius(
            star.mass, planet.mass, planet_orbit.perihelion_distance
        )
        return 0.5 * hill_sphere

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.LengthUnit.M,
        export_unit=sh.utils.units.LengthUnit.M,
        description="Inner edge of where this moon can stay intact: the "
        "planet's Roche limit for this moon's density. Any closer and "
        "the planet's tides tear it apart.",
    )
    def inner_moon_zone(self) -> float:
        """Roche limit (m): closest stable distance from the parent planet.

        From the parent planet's mass (kg) and radius (m), and this
        moon's density (kg/m^3), via naturedynamics.astrophysics.planetary
        .roche_limit.
        """
        planet = sh.god.summons(self.parent_planet)
        return planetary.roche_limit(planet.mass, planet.radius, self.density)

    @property
    @sh.utils.PropertyMeta(
        si_unit=None,
        export_unit=None,
        description="Whether the orbit's aphelion stays inside "
        "outer_moon_zone -- the pass/fail the orbital_stability "
        "habitability factor is built on.",
    )
    def stable(self) -> bool:
        """Whether the orbit's aphelion distance (m) stays inside outer_moon_zone."""
        orbit = sh.god.summons(self.parent_orbit)
        return orbit.aphelion_distance < self.outer_moon_zone

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.VelocityUnit.M_S,
        export_unit=sh.utils.units.VelocityUnit.M_S,
        description="Speed needed to escape the moon's gravity from the "
        "surface. Our Moon ≈ 2.38 km/s, against Earth's 11.2 km/s.",
    )
    def escape_velocity(self) -> float:
        """Escape velocity (m/s) from mass (kg) and radius (m)."""
        return planetary.escape_velocity(self.mass, self.radius)

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.IdentityUnit.TIDAL_GRADIENT,
        export_unit=sh.utils.units.IdentityUnit.TIDAL_GRADIENT,
        description="Tidal acceleration gradient this moon experiences "
        "from the parent planet, evaluated at semi_major_axis as a "
        "representative distance (there's no epoch model to pick an "
        "exact orbital point).",
    )
    def tidal_force(self) -> float:
        """Tidal acceleration gradient (m/s^2/m) from the parent planet.

        Evaluated at the orbit's semi_major_axis (m) as a representative
        distance — orbital distance actually varies between perihelion
        and aphelion, but there's no current-time/epoch model to pick an
        exact point (same limitation as Orbit.true_anomaly).
        """
        planet = sh.god.summons(self.parent_planet)
        orbit = sh.god.summons(self.parent_orbit)
        return tidal.tidal_force(
            planet.mass, self.mass, orbit.semi_major_axis, self.radius
        )

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.PowerUnit.W, export_unit=sh.utils.units.PowerUnit.W
    )
    def _reflected_luminosity(self) -> float:
        """Luminosity-equivalent (W) of starlight this moon reflects.

        Approximated as albedo_bond times the stellar flux incident at
        the parent planet's orbital distance (m) from its star, times
        this moon's cross-sectional area (pi * radius^2, m^2).
        """
        planet = sh.god.summons(self.parent_planet)
        star = sh.god.summons(planet.parent_star)
        planet_orbit = sh.god.summons(planet.parent_orbit)
        incident_flux = photometry.inverse_square_flux(
            star.luminosity, planet_orbit.semi_major_axis
        )
        cross_section = math.pi * self.radius**2
        return photometry.reflected_luminosity(
            self.albedo_bond, incident_flux, cross_section
        )

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.IdentityUnit.FLUX,
        export_unit=sh.utils.units.IdentityUnit.FLUX,
        description="Apparent brightness of reflected starlight, seen "
        "from parent_planet. Relies on position, which nothing populates "
        "today (see position) -- both bodies default to the same empty "
        "point, so this raises ZeroDivisionError in practice rather than "
        "computing a real value.",
    )
    def brightness(self) -> float:
        """Apparent brightness (W/m^2) of reflected light, seen from parent_planet."""
        distance = math.dist(self.position, sh.god.summons(self.parent_planet).position)
        return photometry.inverse_square_flux(self._reflected_luminosity, distance)

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.IdentityUnit.MAG,
        export_unit=sh.utils.units.IdentityUnit.MAG,
        description="Magnitude-scale brightness of reflected light, on "
        "the same solar-calibrated scale as Star.magnitude -- an "
        "approximation, not the IAU H-G system real solar-system bodies "
        "use.",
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
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.IdentityUnit.TIDAL_GRADIENT,
        export_unit=sh.utils.units.IdentityUnit.TIDAL_GRADIENT,
        description="Tidal acceleration gradient raised on this moon by "
        "the parent planet, at (min, max) -- min at aphelion, max at "
        "perihelion. Its max is what Planet.max_total_tidal_forces sums "
        "across every moon.",
    )
    def main_planet_tidal_forces(self) -> tuple[float, float]:
        """Min/max tidal acceleration gradient (m/s^2/m) from the parent planet.

        Uses tidal.tidal_force(primary_mass, secondary_mass, distance,
        radius) at aphelion (min) and perihelion (max) distance (m), with
        this moon's own radius (m) as the body receiving tides.
        """
        _planet = sh.god.summons(self.parent_planet)
        _orbit = sh.god.summons(self.parent_orbit)
        min_tidal_force = tidal.tidal_force(
            _planet.mass, self.mass, _orbit.aphelion_distance, self.radius
        )
        max_tidal_force = tidal.tidal_force(
            _planet.mass, self.mass, _orbit.perihelion_distance, self.radius
        )
        return (min_tidal_force, max_tidal_force)

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.LengthUnit.M,
        export_unit=sh.utils.units.LengthUnit.M,
        description="The tidal bulge the parent planet raises on this "
        "moon's own surface, at (min, max) distance -- distinct from "
        "tidal_force, which is the gradient of that pull rather than the "
        "resulting bulge height.",
    )
    def main_planet_tidal_range(self) -> tuple[float, float]:
        """Min/max tidal range (m) raised on this moon by the parent planet.

        Uses tidal.tidal_range(inducing_mass, receiving_mass,
        receiving_radius, distance) at aphelion (min) and perihelion
        (max) distance (m), with this moon's own radius (m).
        """
        _planet = sh.god.summons(self.parent_planet)
        _orbit = sh.god.summons(self.parent_orbit)
        min_tidal_range = tidal.tidal_range(
            _planet.mass, self.mass, self.radius, _orbit.aphelion_distance
        )
        max_tidal_range = tidal.tidal_range(
            _planet.mass, self.mass, self.radius, _orbit.perihelion_distance
        )
        return (min_tidal_range, max_tidal_range)

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.TimeUnit.S,
        export_unit=sh.utils.units.TimeUnit.S,
        description="Tidal period, from the parent planet's own "
        "rotation_period and this moon's orbital_period -- how often the "
        "planet's tidal bulge sweeps past a fixed point on the planet as "
        "it spins relative to the moon.",
    )
    def main_planet_tidal_period(self) -> float:
        """Tidal period (s) from the parent planet's rotation_period (s)
        and this moon's orbital_period (s)."""
        _planet = sh.god.summons(self.parent_planet)
        _orbit = sh.god.summons(self.parent_orbit)
        return tidal.tidal_period(_planet.rotation_period, _orbit.orbital_period)

    # @property
    # def main_planet_tidal_water_levels(self) -> float:
    #     return(tidal.tidal_water_level(0,self.tidal_range

    # Relative properties, default is from Home planet

    def eclipses_possible(
        self, observer: str | None = None
    ) -> sh.utils.enums.EclipsesPossible:
        """Whether angular sizes make eclipses geometrically possible.

        observer: id of the observing body (defaults to parent_planet).
        Compares this moon's and the parent star's apparent_size(observer)
        (radians) — necessary but not sufficient: real eclipses also need
        orbital-plane alignment, which isn't modeled (no current-time/
        epoch concept exists yet, same limitation as Orbit.true_anomaly).
        """
        observer = observer or self.parent_planet
        star = sh.god.summons(sh.god.summons(self.parent_planet).parent_star)
        ratio = self.apparent_size(observer) / star.apparent_size(observer)
        if 0.9 <= ratio <= 1.1:
            return sh.utils.enums.EclipsesPossible.YES
        if 0.5 <= ratio <= 2.0:
            return sh.utils.enums.EclipsesPossible.PARTLY
        return sh.utils.enums.EclipsesPossible.NO

    def apparent_size(self, observer: str | None = None) -> float:
        """Angular diameter (radians) as seen from observer (defaults to parent_planet)."""
        observer = observer or self.parent_planet
        distance = math.dist(self.position, sh.god.summons(observer).position)
        return photometry.angular_diameter(self.radius, distance)

    def apparent_magnitude(self, observer: str | None = None) -> float:
        """Apparent magnitude as seen from observer (defaults to parent_planet)."""
        observer = observer or self.parent_planet
        distance_pc = (
            math.dist(self.position, sh.god.summons(observer).position)
            / nd_constants.PARSEC
        )
        return photometry.apparent_magnitude(self.absolute_magnitude, distance_pc)
