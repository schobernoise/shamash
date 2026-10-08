import math
from dataclasses import dataclass, field

import shamash as sh
from naturedynamics.applications import environmental
from naturedynamics.astrophysics import (
    magnetism,
    planetary,
    tidal,
)
from naturedynamics.electromagnetism import magnetostatics


@dataclass(kw_only=True, repr=False)
class Planet(sh.models.Object, sh.models.Habitable):
    mass: float = field(
        metadata={
            "si_unit": sh.utils.units.MassUnit.KG,
            "export_unit": sh.utils.units.MassUnit.MEARTH,
            "required": True,
            "description": "The planet's mass, in Earth masses (Earth = 1 "
            "M⊕). Terrestrial planets: roughly 0.1-10 M⊕.",
        }
    )
    density: float = field(
        metadata={
            "si_unit": sh.utils.units.DensityUnit.KG_M3,
            "export_unit": sh.utils.units.DensityUnit.KG_M3,
            "required": True,
            "description": "Average density. An input here (unlike the "
            "original spreadsheet, which computes it from mass and a "
            "separately-input radius) -- radius is derived from mass and "
            "density instead.",
        }
    )
    albedo_bond: float = field(
        metadata={
            "required": True,
            "description": "Bond albedo: fraction of incoming starlight "
            "reflected, 0 (absorbs everything) to 1 (reflects everything). "
            "Earth = 0.306.",
        }
    )
    greenhouse_effect: float = field(
        metadata={
            "required": True,
            "description": "Effective emissivity for the greenhouse effect "
            "-- lower is warmer. 1.0 = bare blackbody, no greenhouse "
            "warming. Earth = 0.615.",
        }
    )
    height_observer: float = field(
        metadata={
            "si_unit": sh.utils.units.LengthUnit.M,
            "export_unit": sh.utils.units.LengthUnit.M,
            "required": True,
            "description": "Eye height of the observer used for "
            "horizon_distance -- how far away the horizon appears from "
            "standing height. A human at sea level: ~1.7-1.8 m.",
        }
    )
    rotation_period: float = field(
        metadata={
            "si_unit": sh.utils.units.TimeUnit.S,
            "export_unit": sh.utils.units.TimeUnit.H,
            "required": True,
            "description": "Length of the planet's day, one full rotation. "
            "Habitable Earth-like planets: roughly 6-48 hours.",
        }
    )
    subsolar_longitude: float = field(
        metadata={
            "si_unit": sh.utils.units.AngleUnit.RAD,
            "export_unit": sh.utils.units.AngleUnit.DEG,
            "required": True,
            "description": "Longitude of the subsolar point (where the "
            "star sits directly overhead) at the vernal equinox, 0-360°. "
            "Free choice within that range -- it fixes where the "
            "planet's orbit sits in 3D space, together with "
            "longitude_of_periapsis, without needing to mean anything "
            "else on its own.",
        }
    )
    axial_tilt: float | None = field(
        default=None,
        metadata={
            "si_unit": sh.utils.units.AngleUnit.RAD,
            "export_unit": sh.utils.units.AngleUnit.DEG,
            "description": "Obliquity: the angle between the rotation axis "
            "and the orbit's pole, 0-180°. Earth ≈ 23.44°; above 90° the "
            "planet spins backwards (Venus ≈ 177°). Sets the tropics and "
            "polar circles, and how strong the seasons are.",
        },
    )

    # Interior data, for the dynamo. Optional on purpose, unlike
    # Atmosphere.atmospheric_pressure: a planet without a modelled core is
    # still a perfectly good planet, and every other property here works
    # without these. Only the magnetic chain needs them, and it says so by
    # name (MissingInteriorDataError) rather than failing on None.
    core_mass_fraction: float | None = field(
        default=None,
        metadata={
            "description": "Percent of the planet's total mass held in its "
            "iron core. Earth ≈ 32.5%; close to that is what gives a "
            "habitable world a protective magnetic field."
        },
    )
    core_density: float | None = field(
        default=None,
        metadata={
            "si_unit": sh.utils.units.DensityUnit.KG_M3,
            "export_unit": sh.utils.units.DensityUnit.KG_M3,
            "description": "Density of the core material. Earth ≈ "
            "10,900 kg/m³ (iron-nickel). Together with core_mass, gives "
            "core_radius; mantle_density is then derived as a "
            "consistency check, not a separate input.",
        },
    )
    core_liquid_fraction: float | None = field(
        default=None,
        metadata={
            "description": "Percent of the core that is liquid and "
            "convecting. This is what separates a live dynamo from a dead "
            "one -- drop it to zero and the magnetic field goes with it."
        },
    )

    parent_star: str = field(
        metadata={
            "required": True,
            "parent_needs": ("luminosity",),
            "backref": "planets",
            "description": "Id of the Star this planet orbits.",
        }
    )
    parent_orbit: str = field(
        metadata={
            "required": True,
            "parent_needs": ("semi_major_axis",),
            "description": "Id of this planet's own Orbit around "
            "parent_star -- what main_star_apparent_brightness, "
            "surface_temperature and every tidal-force property are "
            "built on.",
        }
    )
    moons: list[str] = field(
        default_factory=list,
        metadata={
            "description": "Ids of this planet's Moons. Actually "
            "consulted -- max_total_tidal_forces sums each moon's own "
            "tidal contribution, unlike Star.planets/orbits, which are "
            "informational only.",
        },
    )
    orbits: list[str] = field(
        default_factory=list,
        metadata={
            "description": "Ids of the Orbits around this planet (for "
            "moons). Informational only -- an Orbit points at its parent "
            "via parent_celestial_object, which is what's actually used.",
        },
    )

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.LengthUnit.M,
        export_unit=sh.utils.units.LengthUnit.REARTH,
        description="Radius, from mass and density (sphere volume). "
        "Computed, not an input -- the opposite direction from the "
        "original spreadsheet, see Planet.density.",
    )
    def radius(self) -> float:
        """Radius (m) from mass (kg) and density (kg/m^3), sphere volume."""
        return planetary.sphere_radius_from_mass_density(self.mass, self.density)

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.AccelerationUnit.M_S2,
        export_unit=sh.utils.units.AccelerationUnit.M_S2,
        description="Surface gravity at height_observer above the "
        "ground, rather than at the surface itself -- see "
        "surface_gravity for that.",
    )
    def gravity(self) -> float:
        """Gravitational acceleration (m/s^2) at height_observer (m) above the surface."""
        return planetary.planetary_surface_gravity(
            self.mass, self.radius + self.height_observer
        )

    def horizon_distance(self) -> float:
        return planetary.distance_to_horizon(self.height_observer, self.radius)

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.VelocityUnit.M_S,
        export_unit=sh.utils.units.VelocityUnit.M_S,
        description="Speed needed to escape the planet's gravity from the "
        "surface. Earth = 1 V⊕ = 11.2 km/s. Higher makes spaceflight "
        "harder and costlier.",
    )
    def escape_velocity(self) -> float:
        return planetary.escape_velocity(self.mass, self.radius)

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.AccelerationUnit.M_S2,
        export_unit=sh.utils.units.AccelerationUnit.M_S2,
        description="Surface gravity at sea level (radius alone, no "
        "observer height). Earth = 1g = 9.8 m/s². Habitable Earth-like "
        "planets: roughly 0.4-1.6 g.",
    )
    def surface_gravity(self) -> float:
        """Gravitational acceleration (m/s^2) at the surface (radius, m)."""
        return planetary.planetary_surface_gravity(self.mass, self.radius)

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.AngleUnit.RAD,
        export_unit=sh.utils.units.AngleUnit.DEG,
        description="Latitude of the tropics, north and south: the furthest "
        "from the equator the star is ever directly overhead. Equals "
        "axial_tilt, folded to 0-90° for a planet that spins backwards. "
        "Earth ≈ 23.44°.",
    )
    def tropic_latitude(self) -> float:
        """Tropic latitude (rad). A tilt t past 90° is a pole flipped, so the
        tropics sit at 180° - t (Venus's 177.4° gives 2.6°)."""
        if self.axial_tilt is None:
            raise sh.core.exceptions.MissingModelDataError(
                self._id, ["axial_tilt"], kind="rotation data"
            )
        return min(self.axial_tilt, math.pi - self.axial_tilt)

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.AngleUnit.RAD,
        export_unit=sh.utils.units.AngleUnit.DEG,
        description="Latitude of the polar circles, north and south: "
        "poleward of it the star stays up for a whole day at midsummer and "
        "down at midwinter. 90° - tropic_latitude. Earth ≈ 66.56°.",
    )
    def polar_circle_latitude(self) -> float:
        """Polar circle latitude (rad), the complement of the tropics."""
        return math.pi / 2 - self.tropic_latitude

    def habitability_star(self):
        """Habitable hook: a planet orbits its star directly."""
        return sh.god.summons(self.parent_star)

    def habitability_stellar_orbit(self):
        """Habitable hook: a planet's own orbit is the one around the star."""
        return sh.god.summons(self.parent_orbit)

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.AngleUnit.RAD,
        export_unit=sh.utils.units.AngleUnit.DEG,
        description="How big the parent star appears in the sky, at "
        "(perihelion, aphelion) -- the zero-arg wrapper around "
        "Star.apparent_size for this planet's own orbit.",
    )
    def main_star_apparent_size(self) -> tuple[float, float]:
        """Angular diameter (radians) of the parent star, as seen from here."""
        star = sh.god.summons(self.parent_star)
        return star.apparent_size(self._id)

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.IdentityUnit.FLUX,
        export_unit=sh.utils.units.IdentityUnit.FLUX,
        description="Stellar flux received here, at (perihelion, "
        "aphelion) -- what surface_temperature is built on.",
    )
    def main_star_apparent_brightness(self) -> tuple[float, float]:
        """Flux (W/m^2) received here from the parent star."""
        star = sh.god.summons(self.parent_star)
        return star.apparent_brightness(self._id)

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.TemperatureUnit.K,
        export_unit=sh.utils.units.TemperatureUnit.K,
        description="Equilibrium surface temperature at (perihelion, "
        "aphelion), from stellar flux, albedo_bond, and greenhouse_effect. "
        "Earth models to 289 K against a real ~288 K.",
    )
    def surface_temperature(self) -> tuple[float, float]:
        """Equilibrium surface temperature (K) at (perihelion, aphelion).

        `greenhouse_effect` is used as the atmosphere's *effective
        emissivity*, which is the parameter the underlying formula takes.
        1.0 is a bare blackbody with no greenhouse warming, and **lower
        values are warmer**, since less of the absorbed flux escapes to
        space. Earth is about 0.615: 256 K bare, 289 K as modeled.

        Follows main_star_apparent_brightness's (perihelion, aphelion)
        ordering, so element 0 is the hotter end of the year.
        """
        perihelion, aphelion = self.main_star_apparent_brightness
        return (
            environmental.greenhouse_effect_temperature(
                perihelion, self.albedo_bond, self.greenhouse_effect
            ),
            environmental.greenhouse_effect_temperature(
                aphelion, self.albedo_bond, self.greenhouse_effect
            ),
        )

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.IdentityUnit.MAG,
        export_unit=sh.utils.units.IdentityUnit.MAG,
        description="How bright the parent star currently appears from "
        "here, at (perihelion, aphelion). More negative = brighter. "
        "Sol from Earth ≈ -26.83.",
    )
    def main_star_apparent_magnitude(self) -> tuple[float, float]:
        """Apparent magnitude of the parent star, as seen from here."""
        star = sh.god.summons(self.parent_star)
        return star.apparent_magnitude(self._id)

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.IdentityUnit.TIDAL_GRADIENT,
        export_unit=sh.utils.units.IdentityUnit.TIDAL_GRADIENT,
        description="Tidal acceleration gradient from the star alone, at "
        "(min, max) -- min at aphelion, max at perihelion.",
    )
    def main_star_tidal_forces(self) -> tuple[float, float]:
        """Min/max tidal acceleration gradient (m/s^2/m) from the parent star.

        Uses tidal.tidal_force(primary_mass, secondary_mass, distance,
        radius) at aphelion (min) and perihelion (max) distance (m), with
        this planet's own radius (m) as the body receiving tides.
        """
        _star = sh.god.summons(self.parent_star)
        _orbit = sh.god.summons(self.parent_orbit)
        min_tidal_force = tidal.tidal_force(
            _star.mass, self.mass, _orbit.aphelion_distance, self.radius
        )
        max_tidal_force = tidal.tidal_force(
            _star.mass, self.mass, _orbit.perihelion_distance, self.radius
        )
        return (min_tidal_force, max_tidal_force)

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.IdentityUnit.TIDAL_GRADIENT,
        export_unit=sh.utils.units.IdentityUnit.TIDAL_GRADIENT,
        description="Peak tidal acceleration gradient from the star plus "
        "every moon combined -- moons: <1 = milder than Earth's tides, "
        "~1 = about the same, >1 = more extreme.",
    )
    def max_total_tidal_forces(self) -> float:
        """Max tidal acceleration gradient (m/s^2/m) from the star plus all moons."""
        max_force = self.main_star_tidal_forces[1]
        for moon_id in self.moons:
            max_force += sh.god.summons(moon_id).main_planet_tidal_forces[1]
        return max_force

    def _require_interior(self) -> None:
        """Raise unless every core field this planet's dynamo needs is set."""
        missing = [
            name
            for name in ("core_mass_fraction", "core_density", "core_liquid_fraction")
            if getattr(self, name) is None
        ]
        if missing:
            raise sh.core.exceptions.MissingModelDataError(
                self._id, missing, kind="core data"
            )

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.MassUnit.KG,
        export_unit=sh.utils.units.MassUnit.MEARTH,
        description="Mass of the metallic core: mass × core_mass_fraction "
        "/ 100. Unavailable (MissingModelDataError) if no core is "
        "modelled.",
    )
    def core_mass(self) -> float:
        """Mass (kg) of the metallic core, from its percentage of the whole."""
        self._require_interior()
        return self.mass * self.core_mass_fraction / 100.0

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.LengthUnit.M,
        export_unit=sh.utils.units.LengthUnit.KM,
        description="Core-mantle boundary radius, from core_mass and "
        "core_density. Earth: 3490 km against a real 3485 km.",
    )
    def core_radius(self) -> float:
        """Core-mantle boundary radius (m) from core mass and core density.

        Earth's 32.5% at 10900 kg/m^3 gives 3490 km, against a real 3485.
        """
        self._require_interior()
        return planetary.sphere_radius_from_mass_density(
            self.core_mass, self.core_density
        )

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.DensityUnit.KG_M3,
        export_unit=sh.utils.units.DensityUnit.KG_M3,
        description="Density of everything outside the core, derived "
        "rather than input -- an implausible core shows up here as an "
        "absurd mantle. Earth: ~4454 kg/m³ against a real ~4500.",
    )
    def mantle_density(self) -> float:
        """Mean density (kg/m^3) of everything outside the core.

        Derived rather than an input, so it doubles as a consistency check:
        an implausible core shows up here as an absurd mantle. Earth lands
        at ~4454 against a real ~4500.
        """
        self._require_interior()
        planet_volume = 4.0 / 3.0 * math.pi * self.radius**3
        core_volume = 4.0 / 3.0 * math.pi * self.core_radius**3
        shell_volume = planet_volume - core_volume
        if shell_volume <= 0:
            raise ValueError(
                f"{self._id}: core radius {self.core_radius:.3e} m exceeds the "
                f"planet radius {self.radius:.3e} m"
            )
        return (self.mass - self.core_mass) / shell_volume

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.IdentityUnit.MAGNETIC_MOMENT,
        export_unit=sh.utils.units.IdentityUnit.MAGNETIC_MOMENT,
        description="Dipole moment of the planetary dynamo -- what drives "
        "the whole magnetosphere. Zero if core_liquid_fraction is zero. "
        "Earth: 7.48e22 A·m² against a real 7.75e22.",
    )
    def magnetic_moment(self) -> float:
        """Dipole moment (A*m^2) of the planetary dynamo.

        Busse-type scaling on core density, rotation rate and core radius,
        calibrated against Earth. `core_liquid_fraction` gates it, which is
        what distinguishes a live dynamo from Venus's dead one.
        """
        self._require_interior()
        angular_velocity = 2.0 * math.pi / self.rotation_period
        return magnetism.dynamo_magnetic_moment(
            self.core_density,
            angular_velocity,
            self.core_radius,
            self.core_liquid_fraction / 100.0,
        )

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.MagneticFieldUnit.T,
        export_unit=sh.utils.units.MagneticFieldUnit.MICROTESLA,
        description="Magnetic field strength at the surface, magnetic "
        "equator. Earth: 28.9 µT against a real ~31 µT.",
    )
    def surface_magnetic_field_equatorial(self) -> float:
        """Surface field (T) at the magnetic equator. Earth: ~29 uT."""
        return magnetostatics.magnetic_field_dipole_equatorial(
            self.magnetic_moment, self.radius
        )

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.MagneticFieldUnit.T,
        export_unit=sh.utils.units.MagneticFieldUnit.MICROTESLA,
        description="Magnetic field strength at the surface, over the "
        "magnetic pole -- twice the equatorial value for a dipole field.",
    )
    def surface_magnetic_field_polar(self) -> float:
        """Surface field (T) over the magnetic pole, twice the equatorial."""
        return magnetostatics.magnetic_field_dipole_axial(
            self.magnetic_moment, self.radius
        )
