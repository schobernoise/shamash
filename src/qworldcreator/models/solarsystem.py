from dataclasses import dataclass
import omniastro
from qworldcreator.models.base import Metadata
from qworldcreator.models.star import Star


@dataclass
class SolarSystem:
    metadata: Metadata
    stars: list[Star]
