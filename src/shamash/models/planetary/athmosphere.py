from dataclasses import dataclass, field

import shamash as sh
from naturedynamics import constants as nd_constants
from naturedynamics.astrophysics import atmospheric, photometry, stellar
from naturedynamics.thermodynamics import laws

#: Air mass for the sky colour: 1.0 is straight up. The zenith is the
#: least arbitrary place to stand and look, and it is where the classic
#: Rayleigh-blue answer is computed; nearer the horizon the path lengthens,
#: the short wavelengths saturate out and the sky pales towards white.
SKY_AIR_MASS = 1.0


@dataclass(kw_only=True, repr=False)
class Atmosphere(sh.models.Metaphysical):
    """A gas envelope around a planet or moon.

    `atm_composition` maps a species key to its **percentage** of the whole
    (`{"o_2": 20.95, ...}`) — percentages, not fractions, which is what
    data/default.yml carries and what `nitrogen` subtracts from 100. Keys
    must exist in `naturedynamics.constants.MOLAR_MASSES` for the molar-mass
    chain to work; `atm_molar_mass` names any that don't.

    Everything downstream of `temperature` is a (perihelion, aphelion) pair,
    inherited from the parent's orbital flux range — element 0 is the hotter
    end of the year.
    """

    # No default: an empty parent id loaded silently and then failed as a
    # summons("") far downstream, the same shape as the bug that removed
    # Orbit.parent_celestial_object's default.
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
            "naturedynamics.constants.MOLAR_MASSES.",
        }
    )
    # No default: atmospheric_density needs a real pressure, and a
    # placeholder would load silently and then be quietly wrong.
    atmospheric_pressure: float = field(
        metadata={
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
        """N2 percentage: whatever the rest of the composition leaves over.

        Atmospheric N2 is conventionally the balance after every explicitly
        measured species rather than a measured value itself, so it is
        derived here instead of being an input. Undeclared units: a
        percentage has no unit enum, so it exports plain.
        """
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
        """`atm_composition` plus the derived N2 share, keyed `n_2`.

        The complete species breakdown, summing to 100 — what
        `atm_molar_mass` weights over. Kept separate from `atm_composition`
        so the raw input stays exactly as the world file declared it.
        """
        return {**self.atm_composition, "n_2": self.nitrogen}

    def rayleigh_optical_depths(self, wavelengths: list[float]) -> list[float]:
        """Rayleigh optical depth through this column, per wavelength (nm).

        A method rather than a property for the usual two reasons: it takes
        an argument, and it returns one float per wavelength — 401 of them
        across the CIE band — which `iter_computed_properties` would
        otherwise write into every dump and every `__repr__`.

        Shared with `Biosphere.surface_irradiance`, which needs the same
        column to attenuate the direct beam. This is the atmosphere's own
        optics, so it lives here rather than being built twice.
        """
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
        """Mean molar mass (kg/mol), mole-fraction-weighted over the species.

        Earth's composition gives 0.02893, against a real dry-air 0.02896.
        """
        unknown = sorted(set(self.full_composition) - set(nd_constants.MOLAR_MASSES))
        if unknown:
            raise sh.core.exceptions.UnknownSpeciesError(unknown)
        return sum(
            percent / 100.0 * nd_constants.MOLAR_MASSES[species]
            for species, percent in self.full_composition.items()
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
        """Specific gas constant (J/(kg*K)) from atm_molar_mass (kg/mol)."""
        return laws.specific_gas_constant(self.atm_molar_mass)

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.TemperatureUnit.K,
        export_unit=sh.utils.units.TemperatureUnit.K,
        description="Just the parent body's surface_temperature, "
        "resolved here -- composition doesn't affect it. Raises on a "
        "Moon parent, which has no surface_temperature to resolve.",
    )
    def temperature(self) -> tuple[float, float]:
        """Temperature (K) at (perihelion, aphelion), from the parent body.

        Equilibrium temperature depends on the parent's received flux, its
        albedo and its greenhouse effect — not on what this atmosphere is
        made of — so the physics lives on `Planet.surface_temperature` and
        this only resolves it. A `Moon` parent has no `surface_temperature`
        today (it carries no `greenhouse_effect` field), so an atmosphere
        attached to a moon raises AttributeError here.
        """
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
        """Density (kg/m^3) at the surface, at (perihelion, aphelion).

        Ideal gas law at `atmospheric_pressure`: a surface value only, with
        no altitude profile behind it.
        """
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
        """Isothermal scale height (m) at (perihelion, aphelion)."""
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
        """Speed of sound (m/s) at the surface, at (perihelion, aphelion).

        Uses `constants.ADIABATIC_INDEX_DIATOMIC` (1.4) as a stand-in: a
        composition-weighted adiabatic index isn't modeled, which holds
        while compositions stay diatomic-dominated but would be wrong for,
        say, a CO2 atmosphere.
        """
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
        """Colour of the daytime sky from the ground, as ((r,g,b), "#hex").

        Single-scattered starlight. The direct beam loses a fraction
        `1 - exp(-tau)` at each wavelength and that light arrives from
        overhead instead, so the *scattering fraction* plays exactly the
        role a reflectance plays for a surface — which is why this goes
        through `photometry.reflectance_to_srgb` rather than a second
        colour path. Earth lands on a believable sky blue.

        Von Kries adapted to the local star, matching `Biosphere.plant_color`
        and for the same reason: an observer standing on the ground adapts
        to their own sunlight, so the hue reported is the sky's own rather
        than the starlight's cast. A redder star does not simply make the
        sky red — Rayleigh still tilts it bluewards *relative to* that
        star — which is the whole question worth asking.

        **The scattering spectrum is normalised to its own peak, so this is
        a hue and a saturation, not a brightness.** Earth's zenith sky
        scatters only about 12% of the beam at 550 nm, and carrying that
        absolute fraction through gives a correct but nearly black `#4B587D`
        — the sky really is far dimmer than the sun, and a viewer looking up
        adapts to it. Normalised, Earth reads `#788CC4`. This matches what
        the repo's other two colours already report: `plant_color` comes
        from a reflectance that peaks near 1 in the green, and `star_color`
        is divided through by its own white point. The absolute radiance
        ratio is a real quantity, and it is simply not this one.

        Undeclared units: a colour is dimensionless and exports plain, the
        same as `star_color` and `plant_color`.

        Deliberately coarse, in the same way the rest of the atmosphere
        model is. It is Rayleigh only — no ozone Chappuis band, which is
        what deepens a real twilight sky, no aerosol Mie scattering, no
        multiple scattering, and no water vapour. And it is one number for
        the whole sky: there is no altitude profile here and no
        angular dependence, so there is no sunset.
        """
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
            # No column worth speaking of: nothing is scattered, so there is
            # no sky. Black is the honest answer, and it is what an airless
            # body's daytime "sky" actually looks like.
            return (0, 0, 0), "#000000"
        return photometry.reflectance_to_srgb(
            wavelengths, [value / peak for value in scattered], illuminant
        )
