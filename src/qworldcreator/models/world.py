from dataclasses import dataclass
from enum import Enum

from from qworldcreator.models.solarsystem import SolarSystem
from src.qworldcreator.core import Settings


# TODO This world class should be able to create new objects
# and store them in their representing dicts with a unique id
# e.g. solarsystems[id] = SolarSystem(params)

# every class should then hold one parent id
# and lists of children IDs, like moons, atmosphere, etc
# This way everything is linked together and can be accessed by everything

@dataclass
class World:
    """The World Class contains all objects in space and time.
    """
    solarsystems: dict[SolarSystem]
       
    # TODO assign types to parameters
    # Factory Function for entities
    def create(self, parent, entity, properties):
        pass
