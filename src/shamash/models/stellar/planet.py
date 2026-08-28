import math
from dataclasses import dataclass, field

import shamash as sh
from shamash.naturedynamics.naturedynamics.applications import environmental
from shamash.naturedynamics.naturedynamics.astrophysics import (
    magnetism,
    planetary,
    tidal,
)
from shamash.naturedynamics.naturedynamics.electromagnetism import magnetostatics


@dataclass(kw_only=True, repr=False)
class Planet(sh.models.Object):
    mass: float = field(
        metadata={
            "si_unit": sh.utils.units.MassUnit.KG,
            "export_unit": sh.utils.units.MassUnit.MEARTH,
            "required": True,
        }
    )
    density: float = field(
        metadata={
            "si_unit": sh.utils.units.DensityUnit.KG_M3,
            "export_unit": sh.utils.units.DensityUnit.KG_M3,
            "required": True,
        }
    )
    albedo_bond: float = field(metadata={"required": True})
    greenhouse_effect: float = field(metadata={"required": True})
    height_observer: float = field(
        metadata={
            "si_unit": sh.utils.units.LengthUnit.M,
            "export_unit": sh.utils.units.LengthUnit.M,
            "required": True,
        }
    )
    rotation_period: float = field(
        metadata={
            "si_unit": sh.utils.units.TimeUnit.S,
            "export_unit": sh.utils.units.TimeUnit.H,
            "required": True,
        }
    )
    subsolar_longitude: float = field(
        metadata={
            "si_unit": sh.utils.units.AngleUnit.RAD,
            "export_unit": sh.utils.units.AngleUnit.DEG,
            "required": True,
        }
    )

    # Interior data, for the dynamo. Optional on purpose, unlike
    # Atmosphere.atmospheric_pressure: a planet without a modelled core is
    # still a perfectly good planet, and every other property here works
    # without these. Only the magnetic chain needs them, and it says so by
    # name (MissingInteriorDataError) rather than failing on None.
    core_mass_fraction: float | None = field(
        default=None, metadata={"description": "percent of total mass"}
    )
    core_density: float | None = field(
        default=None,
        metadata={
            "si_unit": sh.utils.units.DensityUnit.KG_M3,
            "export_unit": sh.utils.units.DensityUnit.KG_M3,
        },
    )
    core_liquid_fraction: float | None = field(
        default=None, metadata={"description": "percent of core volume that convects"}
    )

    parent_star: str = field(metadata={"required": True})
    parent_orbit: str = field(metadata={"required": True})
    moons: list[str] = field(default_factory=list)
    orbits: list[str] = field(default_factory=list)

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.LengthUnit.M,
        export_unit=sh.utils.units.LengthUnit.REARTH,
    )
    def radius(self) -> float:
        """Radius (m) from mass (kg) and density (kg/m^3), sphere volume."""
        return planetary.sphere_radius_from_mass_density(self.mass, self.density)

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.AccelerationUnit.M_S2,
        export_unit=sh.utils.units.AccelerationUnit.M_S2,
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
    )
    def escape_velocity(self) -> float:
        return planetary.escape_velocity(self.mass, self.radius)

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.AccelerationUnit.M_S2,
        export_unit=sh.utils.units.AccelerationUnit.M_S2,
    )
    def surface_gravity(self) -> float:
        """Gravitational acceleration (m/s^2) at the surface (radius, m)."""
        return planetary.planetary_surface_gravity(self.mass, self.radius)

    # TODO should also take atmospheric composition into account, once
    # Atmosphere is wired up with real composition data
    @property
    def habitable(self) -> bool:
        """Whether this planet's orbit falls within its star's habitable zone."""
        star = sh.god.summons(self.parent_star)
        orbit = sh.god.summons(self.parent_orbit)
        inner, outer = star.habitable_zone
        return inner <= orbit.semi_major_axis <= outer

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.AngleUnit.RAD, export_unit=sh.utils.units.AngleUnit.DEG
    )
    def main_star_apparent_size(self) -> tuple[float, float]:
        """Angular diameter (radians) of the parent star, as seen from here."""
        star = sh.god.summons(self.parent_star)
        return star.apparent_size(self._id)

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.IdentityUnit.FLUX,
        export_unit=sh.utils.units.IdentityUnit.FLUX,
    )
    def main_star_apparent_brightness(self) -> tuple[float, float]:
        """Flux (W/m^2) received here from the parent star."""
        star = sh.god.summons(self.parent_star)
        return star.apparent_brightness(self._id)

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.TemperatureUnit.K,
        export_unit=sh.utils.units.TemperatureUnit.K,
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
    )
    def main_star_apparent_magnitude(self) -> tuple[float, float]:
        """Apparent magnitude of the parent star, as seen from here."""
        star = sh.god.summons(self.parent_star)
        return star.apparent_magnitude(self._id)

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.IdentityUnit.TIDAL_GRADIENT,
        export_unit=sh.utils.units.IdentityUnit.TIDAL_GRADIENT,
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
    )
    def core_mass(self) -> float:
        """Mass (kg) of the metallic core, from its percentage of the whole."""
        self._require_interior()
        return self.mass * self.core_mass_fraction / 100.0

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.LengthUnit.M,
        export_unit=sh.utils.units.LengthUnit.KM,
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
    )
    def surface_magnetic_field_polar(self) -> float:
        """Surface field (T) over the magnetic pole, twice the equatorial."""
        return magnetostatics.magnetic_field_dipole_axial(
            self.magnetic_moment, self.radius
        )
