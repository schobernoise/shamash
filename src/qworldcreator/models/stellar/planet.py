from dataclasses import dataclass, field
from qworldcreator.models.planetary.athmosphere import Atmosphere
from qworldcreator.models.stellar.moon import Moon
from qworldcreator.naturedynamics.naturedynamics.astrophysics import planetary

# Defaults for this planet's Laplace-resonance moon-orbit-slot generation.
_DEFAULT_MOON_ORBIT_SLOTS = 4
_DEFAULT_LAPLACE_RESONANCE_RATIO = 2.0
_DEFAULT_FIRST_MOON_ORBIT_RADII = 5.0


@dataclass
class Planet:
    moons: list[Moon] = field(default_factory=list)
    atm_composition = field(default_factory=Atmosphere)

    @property
    def escape_velocity(self) -> float:
        pass

    @property
    def surface_gravity(self) -> float:
        pass

    @property
    def atm_molar_mass(self) -> float:
        pass

    @property
    def specific_gas_constant(self) -> float:
        pass

    @property
    def surface_density(self) -> float:
        pass

    @property
    def probe_temperature(self) -> float:
        pass

    @property
    def probe_pressure(self) -> float:
        pass

    @property
    def probe_density(self) -> float:
        pass

    @property
    def sound_speed(self) -> float:
        pass
