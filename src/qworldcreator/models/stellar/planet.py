from dataclasses import dataclass, field
from qworldcreator.models.stellar.moon import Moon


@dataclass
class Planet:
    moons: list[Moon] = field(init=False)
