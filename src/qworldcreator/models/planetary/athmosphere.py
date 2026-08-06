from dataclasses import dataclass, field

from qworldcreator.models.existence import Metaphysical
from qworldcreator.naturedynamics.naturedynamics import constants as nd_constants
from qworldcreator.naturedynamics.naturedynamics.thermodynamics import laws


@dataclass(kw_only=True, repr=False)
class Atmosphere(Metaphysical):
    parent_moon_planet: str = field(default_factory=str)
    composition: dict = field(default_factory=dict)

    @property
    def atm_molar_mass(self) -> float:
        """Not implemented: needs a species -> molar mass (kg/mol) lookup
        table for whatever keys `composition` uses, which doesn't exist
        anywhere in this repo or in naturedynamics yet."""
        raise NotImplementedError(
            "atm_molar_mass requires a species-to-molar-mass data table that doesn't exist yet"
        )

    @property
    def specific_gas_constant(self) -> float:
        """Specific gas constant (J/(kg*K)) from atm_molar_mass (kg/mol)."""
        return laws.specific_gas_constant(self.atm_molar_mass)

    @property
    def surface_density(self) -> float:
        """Not implemented: needs surface pressure/temperature inputs and
        the ideal gas law, but no surface pressure/temperature are
        modeled on this class yet."""
        raise NotImplementedError(
            "surface_density requires surface pressure/temperature inputs that don't exist yet"
        )

    @property
    def probe_temperature(self) -> float:
        """Not implemented: needs an altitude parameter plus an
        atmospheric profile model (lapse rate / scale height), neither
        of which exists on this model yet."""
        raise NotImplementedError(
            "probe_temperature requires an altitude parameter and profile model that don't exist yet"
        )

    @property
    def probe_pressure(self) -> float:
        """Not implemented: same missing altitude/profile model as probe_temperature."""
        raise NotImplementedError(
            "probe_pressure requires an altitude parameter and profile model that don't exist yet"
        )

    @property
    def probe_density(self) -> float:
        """Not implemented: same missing altitude/profile model as probe_temperature."""
        raise NotImplementedError(
            "probe_density requires an altitude parameter and profile model that don't exist yet"
        )

    @property
    def sound_speed(self) -> float:
        """Speed of sound (m/s) at probe_temperature (K).

        Uses naturedynamics.constants.ADIABATIC_INDEX_DIATOMIC since a
        composition-specific adiabatic index isn't modeled yet.
        """
        return laws.sound_speed_ideal_gas(
            nd_constants.ADIABATIC_INDEX_DIATOMIC,
            self.specific_gas_constant,
            self.probe_temperature,
        )
