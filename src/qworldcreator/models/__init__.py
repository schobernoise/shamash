from qworldcreator.models.stellar.moon import Moon
from qworldcreator.models.stellar.orbit import Orbit
from qworldcreator.models.stellar.planet import Planet
from qworldcreator.models.stellar.star import Star

ENTITY_TYPES = {"Star": Star, "Planet": Planet, "Orbit": Orbit, "Moon": Moon}
__all__ = ["god", "ENTITY_TYPES"]
