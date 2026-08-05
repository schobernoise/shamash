from dataclasses import dataclass, field
from qworldcreator.models.planetary.athmosphere import Atmosphere
from qworldcreator.models.stellar.moon import Moon
from qworldcreator.naturedynamics.naturedynamics.astrophysics import planetary


@dataclass(kw_only=True)
class Planet:
    moons: list[Moon] = field(default_factory=list)
    atm_composition = field(default_factory=Atmosphere)

    @property
    def escape_velocity(self) -> float:
        pass

    @property
    def surface_gravity(self) -> float:
        pass
