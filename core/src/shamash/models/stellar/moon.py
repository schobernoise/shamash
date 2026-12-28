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
            # Pan, https://en.wikipedia.org/wiki/Pan_(moon); Ganymede (unverified)
            "plausible": sh.utils.span(4.3e15, 1.48e23, scale="log"),
            "si_unit": sh.utils.units.MassUnit.KG,
            "export_unit": sh.utils.units.MassUnit.MMOON,
            "required": True,
            "description": "The moon's mass, in Moon masses (Moon = 1 M☾). "
            "Should be less massive than its planet.",
        }
    )
    density: float = field(
        metadata={
            # Pan, https://en.wikipedia.org/wiki/Pan_(moon); Io (unverified)
            "plausible": sh.utils.span(400, 3530, sh.utils.units.DensityUnit.KG_M3),
            "si_unit": sh.utils.units.DensityUnit.KG_M3,
            "export_unit": sh.utils.units.DensityUnit.KG_M3,
            "required": True,
            "description": "Average density, in kg/m³. Rocky moons: "
            "typically above 3000 kg/m³. Our Moon = 3344 kg/m³.",
        }
    )
    albedo_bond: float = field(
        metadata={
            # Phobos (unverified); Enceladus, https://en.wikipedia.org/wiki/Bond_albedo
            "plausible": sh.utils.span(0.02, 0.81),
            "required": True,
            "minimum": 0.0,
            "maximum": 1.0,
            "description": "Bond albedo: fraction of incoming light "
            "reflected, 0 to 1. Feeds brightness/absolute_magnitude "
            "(reflected light) -- unlike a Planet, a Moon has no "
            "surface_temperature to feed instead. Our Moon = 0.136.",
        }
    )
    albedo_gemoetric: float = field(
        metadata={
            # Phobos (unverified); Enceladus (Verbiscer 2007), https://en.wikipedia.org/wiki/Bond_albedo
            "plausible": sh.utils.span(0.07, 1.375),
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
            "parent_needs": ("parent_star", "radius"),
            "backref": "moons",
            "description": "Id of the Planet this moon orbits.",
        }
    )

    def habitability_star(self):
        return sh.god.summons(sh.god.summons(self.parent_planet).parent_star)

    def habitability_stellar_orbit(self):
        planet = sh.god.summons(self.parent_planet)
        return sh.god.summons(planet.parent_orbit)

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.LengthUnit.M,
        export_unit=sh.utils.units.LengthUnit.RMOON,
        # Pan and Ganymede (unverified)
        plausible=sh.utils.span(14, 2634, sh.utils.units.LengthUnit.KM, "log"),
        description="Radius, from mass and density (sphere volume). Major "
        "moons (worth modelling for tides) typically exceed 0.173 R☾ -- "
        "our Moon defines that scale at 1 R☾.",
    )
    def radius(self) -> float:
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
        "the planet's tides pull a loose or molten moon apart; a small "
        "solid one, like Phobos, can hold together there.",
    )
    def inner_moon_zone(self) -> float:
        planet = sh.god.summons(self.parent_planet)
        return planetary.roche_limit(planet.mass, planet.radius, self.density)

    @property
    @sh.utils.PropertyMeta(
        si_unit=None,
        export_unit=None,
        description="Whether the moon clears the planet's surface at its "
        "closest and stays inside outer_moon_zone at its farthest -- the "
        "pass/fail the orbital_stability habitability factor is built on.",
    )
    def stable(self) -> bool:
        orbit = sh.god.summons(self.parent_orbit)
        planet = sh.god.summons(self.parent_planet)
        return (
            planet.radius + self.radius < orbit.perihelion_distance
            and orbit.aphelion_distance < self.outer_moon_zone
        )

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.VelocityUnit.M_S,
        export_unit=sh.utils.units.VelocityUnit.M_S,
        # Pan and Ganymede, from the mass and radius ends of the moon's spans
        plausible=sh.utils.span(6, 2740, scale="log"),
        description="Speed needed to escape the moon's gravity from the "
        "surface. Our Moon ≈ 2.38 km/s, against Earth's 11.2 km/s.",
    )
    def escape_velocity(self) -> float:
        return planetary.escape_velocity(self.mass, self.radius)

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.AccelerationUnit.M_S2,
        export_unit=sh.utils.units.AccelerationUnit.M_S2,
        description="Tidal acceleration this moon experiences "
        "from the parent planet, evaluated at semi_major_axis as a "
        "representative distance (there's no epoch model to pick an "
        "exact orbital point).",
    )
    def tidal_force(self) -> float:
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
        return photometry.absolute_magnitude(
            self._reflected_luminosity,
            nd_constants.SOLAR_LUMINOSITY,
            nd_constants.SOLAR_ABSOLUTE_MAGNITUDE,
        )

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.AccelerationUnit.M_S2,
        export_unit=sh.utils.units.AccelerationUnit.M_S2,
        description="Tidal acceleration the parent planet raises on this "
        "moon, at (min, max) -- min at aphelion, max at perihelion. The "
        "other way round is tidal_force_on_planet.",
    )
    def main_planet_tidal_forces(self) -> tuple[float, float]:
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
        "moon's own surface, from low to high water, at (min, max) -- min "
        "at aphelion, max at perihelion. The tide the moon raises on the "
        "planet is tidal_range_on_planet.",
        sources=(sh.utils.sources.WORLDBUILDING_PASTA_2024,),
    )
    def main_planet_tidal_range(self) -> tuple[float, float]:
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
        si_unit=sh.utils.units.LengthUnit.M,
        export_unit=sh.utils.units.LengthUnit.M,
        description="The tide this moon raises on its planet, from low to "
        "high water in an ocean without coasts, at (min, max) -- min at "
        "aphelion, max at perihelion. Our Moon: 0.46 to 0.63 m.",
        sources=(sh.utils.sources.WORLDBUILDING_PASTA_2024,),
    )
    def tidal_range_on_planet(self) -> tuple[float, float]:
        planet = sh.god.summons(self.parent_planet)
        orbit = sh.god.summons(self.parent_orbit)
        return tuple(
            tidal.tidal_range(self.mass, planet.mass, planet.radius, distance)
            for distance in (orbit.aphelion_distance, orbit.perihelion_distance)
        )

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.AccelerationUnit.M_S2,
        export_unit=sh.utils.units.AccelerationUnit.M_S2,
        description="Tidal acceleration this moon raises on its planet, at "
        "(min, max) -- min at aphelion, max at perihelion. Its max is what "
        "Planet.max_total_tidal_forces sums across every moon. Our Moon: "
        "9.4e-7 to 1.3e-6 m/s².",
    )
    def tidal_force_on_planet(self) -> tuple[float, float]:
        planet = sh.god.summons(self.parent_planet)
        orbit = sh.god.summons(self.parent_orbit)
        return tuple(
            tidal.tidal_force(self.mass, planet.mass, distance, planet.radius)
            for distance in (orbit.aphelion_distance, orbit.perihelion_distance)
        )

    def signed_month(self) -> float:
        orbit = sh.god.summons(self.parent_orbit)
        return math.copysign(orbit.orbital_period, math.cos(orbit.inclination))

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.TimeUnit.S,
        export_unit=sh.utils.units.TimeUnit.S,
        description="Time from one high tide to the next on the planet: "
        "half the time it takes to turn once under this moon, from the "
        "planet's rotation_period and the moon's orbital_period. A planet "
        "that spins backwards or a moon that orbits backwards count as "
        "such. Earth: 12.42 h.",
    )
    def main_planet_tidal_period(self) -> float:
        planet = sh.god.summons(self.parent_planet)
        return abs(tidal.tidal_period(planet.signed_rotation(), self.signed_month()))

    @property
    @sh.utils.PropertyMeta(
        si_unit=None,
        export_unit=None,
        description="How many months (new moon to new moon, the synodic "
        "month) fit in the planet's year; a moon that orbits backwards has "
        "more of them. Earth's Moon: 12.31 here, 12.37 "
        "in reality (Orbit.orbital_period leaves out the moon's own mass).",
    )
    def months_per_year(self) -> float:
        year = self.habitability_stellar_orbit().orbital_period
        return year / planetary.synodic_period(self.signed_month(), year)

    def eclipses_possible(
        self, observer: str | None = None
    ) -> sh.utils.enums.EclipsesPossible:
        observer = observer or self.parent_planet
        star = sh.god.summons(sh.god.summons(self.parent_planet).parent_star)
        ratios = [self.apparent_size(observer) / size for size in star.apparent_size(observer)]
        if any(0.9 <= ratio <= 1.1 for ratio in ratios):
            return sh.utils.enums.EclipsesPossible.YES
        if any(0.5 <= ratio <= 2.0 for ratio in ratios):
            return sh.utils.enums.EclipsesPossible.PARTLY
        return sh.utils.enums.EclipsesPossible.NO

    def apparent_size(self, observer: str | None = None) -> float:
        observer = observer or self.parent_planet
        if observer == self.parent_planet:
            distance = sh.god.summons(self.parent_orbit).semi_major_axis
        else:
            distance = math.dist(self.position, sh.god.summons(observer).position)
        return photometry.angular_diameter(self.radius, distance)

    def apparent_magnitude(self, observer: str | None = None) -> float:
        observer = observer or self.parent_planet
        distance_pc = (
            math.dist(self.position, sh.god.summons(observer).position)
            / nd_constants.PARSEC
        )
        return photometry.apparent_magnitude(self.absolute_magnitude, distance_pc)
