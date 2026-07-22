from dataclasses import dataclass
from enum import Enum

from from qworldcreator.models.solarsystem import SolarSystem
from src.qworldcreator.core import Settings



@dataclass
class World:
    """The World Class is the equivalent of a Project that might be loaded in a program. It holds everything together:

    - The State of the program, including all objects in the world
    - links to ressources, like lore and graphics
    - application preferences, configuration
    """
    metadata: Metadata
    solar_systems: list[SolarSystem]
    settings: Settings
       

@dataclass
class Metadata:
    supports_life: Life_Support



