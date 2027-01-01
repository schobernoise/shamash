from dataclasses import dataclass, field

import shamash as sh
from naturedynamics import constants as nd_constants
from naturedynamics.astrophysics import atmospheric, photometry, stellar
from naturedynamics.thermodynamics import laws

SKY_AIR_MASS = 1.0
WATER_VAPOUR_CALIBRATION = 3.8973


@dataclass(kw_only=True, repr=False)
class Atmosphere(sh.models.Metaphysical):
    parent_moon_or_planet: str = field(
        metadata={
            "required": True,
            "parent_needs": ("surface_temperature",),
            "description": "Id of the body this atmosphere wraps. Every "
            "property here is built on the host's surface_temperature, "
            "which is what parent_needs names -- so a Planet qualifies "
            "and a Moon does not, until a Moon can compute one.",
        }
    )
    atm_composition: dict = field(
        metadata={
            "required": True,
            "description": "Species percentages (not fractions), e.g. "
            "{o_2: 20.95, co_2: 0.04, ar: 0.93, water_vapor: 0.4}. N2 is "
            "not listed here -- it's whatever percentage the rest leaves "
            "over (see nitrogen). Keys must be known to "
            "naturedynamics.constants.MOLAR_MASSES, in any case.",
            "lowercase_keys": True,
            "keys": tuple(gas for gas in nd_constants.MOLAR_MASSES if gas != "n_2"),
        }
    )
    atmospheric_pressure: float = field(
        metadata={
            # Pluto and Venus, https://nssdc.gsfc.nasa.gov/planetary/factsheet/
            "plausible": sh.utils.span(1e-5, 92, sh.utils.units.PressureUnit.BAR, "log"),
            "si_unit": sh.utils.units.PressureUnit.PA,
            "export_unit": sh.utils.units.PressureUnit.ATM,
            "required": True,
            "description": "Surface atmospheric pressure. Earth = 1 atm. "
            "For a habitable Earth-like world this trades off against "
            "atm_composition's oxygen share -- more O2 needs less total "
            "pressure to keep its partial pressure survivable.",
        }
    )

    @property
    @sh.utils.PropertyMeta(
        si_unit=None,
        export_unit=None,
        description="N2 percentage of the atmosphere: whatever "
        "atm_composition's other species leave over from 100. Derived, "
        "not an input -- nitrogen is conventionally the balance rather "
        "than a directly measured share.",
    )
    def nitrogen(self) -> float:
        return 100.0 - sum(self.atm_composition.values())

    @property
    @sh.utils.PropertyMeta(
        si_unit=None,
        export_unit=None,
        description="atm_composition plus the derived N2 share (keyed "
        "n_2), summing to 100 -- the complete breakdown atm_molar_mass "
        "mole-fraction-weights over.",
    )
    def full_composition(self) -> dict:
        return {**self.atm_composition, "n_2": self.nitrogen}

    def rayleigh_optical_depths(self, wavelengths: list[float]) -> list[float]:
        body = sh.god.summons(self.parent_moon_or_planet)
        composition = self.full_composition
        refractivity = atmospheric.mixture_refractivity(
            composition, nd_constants.REFRACTIVITY_STP
        )
        king_factor = atmospheric.mixture_refractivity(
            composition, nd_constants.KING_FACTOR
        )
        column = atmospheric.column_number_density(
            self.atmospheric_pressure, body.surface_gravity, self.atm_molar_mass
        )
        return [
            atmospheric.rayleigh_optical_depth(
                wavelength, refractivity, king_factor, column
            )
            for wavelength in wavelengths
        ]

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.IdentityUnit.MOLAR_MASS,
        export_unit=sh.utils.units.IdentityUnit.MOLAR_MASS,
        description="Mean molar mass, mole-fraction-weighted over "
        "full_composition. Earth: 0.02893 kg/mol against a real dry-air "
        "0.02896.",
    )
    def atm_molar_mass(self) -> float:
        unknown = sorted(set(self.full_composition) - set(nd_constants.MOLAR_MASSES))
        if unknown:
            raise sh.core.exceptions.UnknownSpeciesError(unknown)
        return sum(
            percent / 100.0 * nd_constants.MOLAR_MASSES[species]
            for species, percent in self.full_composition.items()
        )

    @property
    @sh.utils.PropertyMeta(
        si_unit=None,
        export_unit=None,
        description="Grey infrared optical depth of the column. Water vapour "
        "is linear in its partial pressure (Pujol & North 2003), scaled by one "
        "factor that also stands for clouds and keeps the seed Earth at its "
        "temperature. CO2 levels off with its column and is broadened by "
        "pressure, fitted so it carries about 20% of Earth's greenhouse "
        "effect (Schmidt et al. 2010), a doubling warms Earth 3 K and Venus "
        "reaches 737 K. Methane grows with the square root of its column "
        "(Myhre et al. 1998, Etminan et al. 2016). Earth: 1.252.",
        sources=(
            sh.utils.sources.PUJOL_NORTH_2003,
            sh.utils.sources.STAGNANT_LID_2023,
            sh.utils.sources.MYHRE_1998,
            sh.utils.sources.SCHMIDT_2010,
            sh.utils.sources.ETMINAN_2016,
        ),
    )
    def infrared_optical_depth(self) -> float:
        water = WATER_VAPOUR_CALIBRATION * atmospheric.grey_optical_depth(
            nd_constants.GREY_MASS_ABSORPTION["water_vapor"],
            self._partial_pressure("water_vapor"),
            nd_constants.MOLAR_MASSES["water_vapor"],
            self.atm_molar_mass,
            self._gravity(),
        )
        return (
            water
            + atmospheric.co2_optical_depth(
                self._column("co_2"), self.atmospheric_pressure
            )
            + atmospheric.ch4_optical_depth(self._column("ch_4"))
        )

    def _partial_pressure(self, species: str) -> float:
        return (
            self.atm_composition.get(species, 0.0) / 100.0 * self.atmospheric_pressure
        )

    def _gravity(self) -> float:
        return sh.god.summons(self.parent_moon_or_planet).surface_gravity

    def _column(self, species: str) -> float:
        return atmospheric.absorber_column(
            self._partial_pressure(species),
            nd_constants.MOLAR_MASSES[species],
            self.atm_molar_mass,
            self._gravity(),
        )

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.IdentityUnit.SPECIFIC_GAS_CONSTANT,
        export_unit=sh.utils.units.IdentityUnit.SPECIFIC_GAS_CONSTANT,
        description="Specific gas constant (R/M), from atm_molar_mass -- "
        "what atmospheric_density and sound_speed both build on via the "
        "ideal gas law.",
    )
    def specific_gas_constant(self) -> float:
        return laws.specific_gas_constant(self.atm_molar_mass)

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.TemperatureUnit.K,
        export_unit=sh.utils.units.TemperatureUnit.K,
        description="Just the parent body's surface_temperature, "
        "resolved here. This atmosphere's pressure and its water vapour "
        "and CO2 warm it through the planet's greenhouse_effect. Raises on "
        "a Moon parent, which has no surface_temperature to resolve.",
    )
    def temperature(self) -> tuple[float, float]:
        return sh.god.summons(self.parent_moon_or_planet).surface_temperature

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.DensityUnit.KG_M3,
        export_unit=sh.utils.units.DensityUnit.KG_M3,
        description="Surface air density at (perihelion, aphelion), via "
        "the ideal gas law. Earth ≈ 1.2 kg/m³. A surface value only -- no "
        "altitude profile.",
    )
    def atmospheric_density(self) -> tuple[float, float]:
        perihelion, aphelion = self.temperature
        gas_constant = self.specific_gas_constant
        return (
            laws.gas_density_ideal(self.atmospheric_pressure, gas_constant, perihelion),
            laws.gas_density_ideal(self.atmospheric_pressure, gas_constant, aphelion),
        )

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.LengthUnit.M,
        export_unit=sh.utils.units.LengthUnit.KM,
        description="Height over which pressure falls by a factor of e, at "
        "(perihelion, aphelion) surface temperature: RT/(Mg). Earth ≈ 8.5 "
        "km. Most of the air, and the visible glow at the limb, lies within "
        "a few of them.",
    )
    def scale_height(self) -> tuple[float, float]:
        gravity = sh.god.summons(self.parent_moon_or_planet).surface_gravity
        perihelion, aphelion = self.temperature
        return (
            atmospheric.scale_height(perihelion, self.atm_molar_mass, gravity),
            atmospheric.scale_height(aphelion, self.atm_molar_mass, gravity),
        )

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.VelocityUnit.M_S,
        export_unit=sh.utils.units.VelocityUnit.M_S,
        description="Speed of sound at the surface, at (perihelion, "
        "aphelion). Uses a fixed diatomic adiabatic index -- would be "
        "wrong for a CO2-dominated atmosphere.",
    )
    def sound_speed(self) -> tuple[float, float]:
        perihelion, aphelion = self.temperature
        gamma = nd_constants.ADIABATIC_INDEX_DIATOMIC
        gas_constant = self.specific_gas_constant
        return (
            laws.sound_speed_ideal_gas(gamma, gas_constant, perihelion),
            laws.sound_speed_ideal_gas(gamma, gas_constant, aphelion),
        )

    @property
    @sh.utils.PropertyMeta(
        si_unit=None,
        export_unit=None,
        description="Colour of the daytime sky from the ground: "
        "single-scattered starlight (Rayleigh only -- no ozone, aerosols, "
        "or sunset), von Kries adapted to the local star. Earth: "
        "#788CC4. A denser column washes it toward white; a redder star "
        "still tilts it bluewards relative to itself.",
    )
    def sky_color(self) -> tuple[tuple[int, int, int], str]:
        body = sh.god.summons(self.parent_moon_or_planet)
        star = sh.god.summons(body.parent_star)
        perihelion, aphelion = body.main_star_apparent_brightness
        mean_flux = (perihelion + aphelion) / 2.0

        wavelengths = photometry.visible_wavelengths()
        illuminant = stellar.blackbody_spectrum(
            wavelengths, star.temperature, mean_flux
        )
        scattered = [
            atmospheric.single_scatter_fraction(depth, SKY_AIR_MASS)
            for depth in self.rayleigh_optical_depths(wavelengths)
        ]
        peak = max(scattered)
        if peak <= 0.0:
            return (0, 0, 0), "#000000"
        return photometry.reflectance_to_srgb(
            wavelengths, [value / peak for value in scattered], illuminant
        )
