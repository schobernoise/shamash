import math
from dataclasses import dataclass, field

import shamash as sh
from naturedynamics.applications import environmental
from naturedynamics.astrophysics import (
    atmospheric,
    magnetism,
    planetary,
    tidal,
)
from naturedynamics.electromagnetism import magnetostatics

LOCKED_BELOW = 0.01


@dataclass(kw_only=True, repr=False)
class Planet(sh.models.Object, sh.models.Habitable):
    mass: float = field(
        metadata={
            # Mercury, https://nssdc.gsfc.nasa.gov/planetary/factsheet/; 13 Jupiter masses (unverified)
            "plausible": sh.utils.span(0.055, 4100, sh.utils.units.MassUnit.MEARTH, "log"),
            "si_unit": sh.utils.units.MassUnit.KG,
            "export_unit": sh.utils.units.MassUnit.MEARTH,
            "required": True,
            "description": "The planet's mass, in Earth masses (Earth = 1 "
            "M⊕). Terrestrial planets: roughly 0.1-10 M⊕.",
        }
    )
    density: float = field(
        metadata={
            # Kepler-51d, https://en.wikipedia.org/wiki/Kepler-51; Kepler-107c, https://arxiv.org/abs/1902.01316
            "plausible": sh.utils.span(40, 12600, sh.utils.units.DensityUnit.KG_M3, "log"),
            "si_unit": sh.utils.units.DensityUnit.KG_M3,
            "export_unit": sh.utils.units.DensityUnit.KG_M3,
            "required": True,
            "description": "Average density, in kg/m³. Earth = 5514 kg/m³, "
            "Jupiter 1326. An input here (unlike the original spreadsheet, "
            "which computes it from mass and a separately-input radius) -- "
            "radius is derived from mass and density instead.",
        }
    )
    albedo_bond: float = field(
        metadata={
            # TrES-2b, https://arxiv.org/abs/1108.2297; Venus, https://nssdc.gsfc.nasa.gov/planetary/factsheet/venusfact.html
            "plausible": sh.utils.span(0.01, 0.77),
            "required": True,
            "minimum": 0.0,
            "maximum": 1.0,
            "description": "Bond albedo: fraction of incoming starlight "
            "reflected, 0 (absorbs everything) to 1 (reflects everything). "
            "Earth = 0.306.",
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
            # Jupiter and Venus, https://nssdc.gsfc.nasa.gov/planetary/factsheet/
            "plausible": sh.utils.span(9.9, 5832, sh.utils.units.TimeUnit.H, "log"),
            "si_unit": sh.utils.units.TimeUnit.S,
            "export_unit": sh.utils.units.TimeUnit.H,
            "required": True,
            "description": "Length of the planet's day, one full rotation. "
            "Habitable Earth-like planets: roughly 6-48 hours.",
        }
    )
    subsolar_longitude: float = field(
        metadata={
            "domain": sh.utils.span(0, 360, sh.utils.units.AngleUnit.DEG),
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
            "domain": sh.utils.span(0, 180, sh.utils.units.AngleUnit.DEG),
            "si_unit": sh.utils.units.AngleUnit.RAD,
            "export_unit": sh.utils.units.AngleUnit.DEG,
            "description": "Obliquity: the angle between the rotation axis "
            "and the orbit's pole, 0-180°. Earth ≈ 23.44°; above 90° the "
            "planet spins backwards (Venus ≈ 177°). Sets the tropics and "
            "polar circles, and how strong the seasons are.",
        },
    )

    core_mass_fraction: float | None = field(
        default=None,
        metadata={
            # Mercury's 65-70 %, https://arxiv.org/pdf/1806.02024
            "plausible": sh.utils.span(0, 70),
            "description": "Percent of the planet's total mass held in its "
            "iron core. Earth ≈ 32.5%; close to that is what gives a "
            "habitable world a protective magnetic field."
        },
    )
    core_density: float | None = field(
        default=None,
        metadata={
            # Mercury's core 6980 (Hauck 2013), https://arxiv.org/pdf/1806.02024; 13000 a guess for compressed cores
            "plausible": sh.utils.span(6500, 13000, sh.utils.units.DensityUnit.KG_M3),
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
            "domain": sh.utils.span(0, 100),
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
        # Mercury, https://nssdc.gsfc.nasa.gov/planetary/factsheet/; HAT-P-67 b, 2.14 RJup, https://arxiv.org/abs/2504.13997
        plausible=sh.utils.span(0.383, 24, sh.utils.units.LengthUnit.REARTH, "log"),
        description="Radius, from mass and density (sphere volume). "
        "Computed, not an input -- the opposite direction from the "
        "original spreadsheet, see Planet.density.",
    )
    def radius(self) -> float:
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
        return planetary.planetary_surface_gravity(
            self.mass, self.radius + self.height_observer
        )

    def horizon_distance(self) -> float:
        return planetary.distance_to_horizon(self.height_observer, self.radius)

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.VelocityUnit.M_S,
        export_unit=sh.utils.units.VelocityUnit.M_S,
        # Mercury, https://nssdc.gsfc.nasa.gov/planetary/factsheet/; 13 Jupiter masses at Jupiter's radius, 59.5 x sqrt(13)
        plausible=sh.utils.span(4.3, 214, sh.utils.units.VelocityUnit.KM_S, "log"),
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
        # Mercury, https://nssdc.gsfc.nasa.gov/planetary/factsheet/; 13 Jupiter masses at Jupiter's radius, 24.79 x 13
        plausible=sh.utils.span(3.7, 322, scale="log"),
        description="Surface gravity at sea level (radius alone, no "
        "observer height). Earth = 1g = 9.8 m/s². Habitable Earth-like "
        "planets: roughly 0.4-1.6 g.",
    )
    def surface_gravity(self) -> float:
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
        return math.pi / 2 - self.tropic_latitude

    def signed_rotation(self) -> float:
        return self.rotation_period * math.copysign(1, math.cos(self.axial_tilt or 0.0))

    @property
    @sh.utils.PropertyMeta(
        si_unit=None,
        export_unit=None,
        description="How often the star goes round the sky in a year: the "
        "year in days from noon to noon. 0 for a planet that always shows "
        "the star the same face; at 1 or less a day lasts as long as the "
        "year or longer. A planet that spins backwards has one day more "
        "than rotations, not one less. Earth: 365.25.",
    )
    def days_per_year(self) -> float:
        year = sh.god.summons(self.parent_orbit).orbital_period
        return abs(year / self.signed_rotation() - 1)

    def always_faces_star(self) -> bool:
        return self.days_per_year < LOCKED_BELOW

    def habitability_star(self):
        return sh.god.summons(self.parent_star)

    def habitability_stellar_orbit(self):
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
        star = sh.god.summons(self.parent_star)
        return star.apparent_brightness(self._id)

    @property
    @sh.utils.PropertyMeta(
        si_unit=None,
        export_unit=None,
        # Venus, (226.6 K / 737 K)^4: https://nssdc.gsfc.nasa.gov/planetary/factsheet/venusfact.html
        plausible=sh.utils.span(0.0089, 1.0, scale="log"),
        description="Effective emissivity for the greenhouse effect -- lower "
        "is warmer. 1.0 = no atmosphere, a bare blackbody. From the "
        "atmosphere's infrared_optical_depth. Earth = 0.615.",
        sources=(
            sh.utils.sources.PUJOL_NORTH_2003,
            sh.utils.sources.STAGNANT_LID_2023,
        ),
    )
    def greenhouse_effect(self) -> float:
        atmosphere = self.habitability_atmosphere()
        if atmosphere is None:
            return 1.0
        return atmospheric.grey_emissivity(atmosphere.infrared_optical_depth)

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.TemperatureUnit.K,
        export_unit=sh.utils.units.TemperatureUnit.K,
        # Neptune (unverified); KELT-9b's dayside (Gaudi 2017),
        # https://news.osu.edu/a-planet-hotter-than-most-stars/
        plausible=sh.utils.span(72, 4600, scale="log"),
        band=(*sh.utils.span(0, 100, sh.utils.units.TemperatureUnit.C)[:2], "liquid water at 1 atm"),
        description="Equilibrium surface temperature at (perihelion, "
        "aphelion), from stellar flux, albedo_bond, and greenhouse_effect. "
        "Earth models to 289 K against a real ~288 K.",
    )
    def surface_temperature(self) -> tuple[float, float]:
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
        star = sh.god.summons(self.parent_star)
        return star.apparent_magnitude(self._id)

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.AccelerationUnit.M_S2,
        export_unit=sh.utils.units.AccelerationUnit.M_S2,
        description="Tidal acceleration from the star alone, at (min, "
        "max) -- min at aphelion, max at perihelion. The Sun on Earth: "
        "about 5.1e-7 m/s².",
    )
    def main_star_tidal_forces(self) -> tuple[float, float]:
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
        si_unit=sh.utils.units.AccelerationUnit.M_S2,
        export_unit=sh.utils.units.AccelerationUnit.M_S2,
        description="Peak tidal acceleration from the star plus every "
        "moon, all pulling along one line at their closest. Earth: "
        "1.83e-6 m/s².",
    )
    def max_total_tidal_forces(self) -> float:
        max_force = self.main_star_tidal_forces[1]
        for moon_id in self.moons:
            max_force += sh.god.summons(moon_id).tidal_force_on_planet[1]
        return max_force

    def _require_interior(self) -> None:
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
        return magnetostatics.magnetic_field_dipole_axial(
            self.magnetic_moment, self.radius
        )
