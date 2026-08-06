from dataclasses import dataclass, field
from qworldcreator.models.planetary.athmosphere import Atmosphere
from qworldcreator.models.stellar.moon import Moon
from qworldcreator.naturedynamics.naturedynamics.astrophysics import planetary


@dataclass(kw_only=True)
class Planet:
    parent_star: str = field(default_factory=str)
    moons: list[str] = field(default_factory=list)
    atmosphere: str = field(default_factory=str)

    @property
    def escape_velocity(self) -> float:
        pass

    @property
    def surface_gravity(self) -> float:
        pass
