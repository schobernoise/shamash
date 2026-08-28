from dataclasses import dataclass, field

import shamash as sh
from shamash.naturedynamics.naturedynamics import constants as nd_constants
from shamash.naturedynamics.naturedynamics.thermodynamics import laws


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

    parent_moon_or_planet: str = field(default_factory=str)
    atm_composition: dict = field(metadata={"required": True})
    # No default: atmospheric_density needs a real pressure, and a
    # placeholder would load silently and then be quietly wrong.
    atmospheric_pressure: float = field(
        metadata={
            "si_unit": sh.utils.units.PressureUnit.PA,
            "export_unit": sh.utils.units.PressureUnit.ATM,
            "required": True,
        }
    )

    @property
    def nitrogen(self) -> float:
        """N2 percentage: whatever the rest of the composition leaves over.

        Atmospheric N2 is conventionally the balance after every explicitly
        measured species rather than a measured value itself, so it is
        derived here instead of being an input. Undeclared units: a
        percentage has no unit enum, so it exports plain.
        """
        return 100.0 - sum(self.atm_composition.values())

    @property
    def full_composition(self) -> dict:
        """`atm_composition` plus the derived N2 share, keyed `n_2`.

        The complete species breakdown, summing to 100 — what
        `atm_molar_mass` weights over. Kept separate from `atm_composition`
        so the raw input stays exactly as the world file declared it.
        """
        return {**self.atm_composition, "n_2": self.nitrogen}

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.IdentityUnit.MOLAR_MASS,
        export_unit=sh.utils.units.IdentityUnit.MOLAR_MASS,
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
    )
    def specific_gas_constant(self) -> float:
        """Specific gas constant (J/(kg*K)) from atm_molar_mass (kg/mol)."""
        return laws.specific_gas_constant(self.atm_molar_mass)

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.TemperatureUnit.K,
        export_unit=sh.utils.units.TemperatureUnit.K,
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
        si_unit=sh.utils.units.VelocityUnit.M_S,
        export_unit=sh.utils.units.VelocityUnit.M_S,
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
