from dataclasses import dataclass
import omniastro
from qworldcreator.models.base import Metadata
from qworldcreator.models.moon import Moon


@dataclass
class Planet:
    metadata: Metadata
    moons: list[Moon]
