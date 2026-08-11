"""Re-exports for the domain model, so consumers import from one place.

    from qworldcreator.models import god, Star, ENTITY_TYPES

rather than reaching into each module. `ENTITY_TYPES` maps the `type` tag
used in world YAML files to the class that loads it — extend it here when
a new entity type becomes loadable.
"""

from qworldcreator.models.existence import Concept, Metaphysical, Object, Physical
from qworldcreator.models.stellar.moon import Moon
from qworldcreator.models.stellar.orbit import Orbit
from qworldcreator.models.stellar.planet import Planet
from qworldcreator.models.stellar.star import Star

# Must come after the entity imports above. Importing any module that does
# `from qworldcreator.models.god import god` binds the *module*
# qworldcreator.models.god as an attribute of this package — so without
# this line, `from qworldcreator.models import god` silently hands back the
# module instead of the singleton, and god.creates() fails with
# AttributeError rather than ImportError. This rebinds the name to the
# instance; keep it last.
from qworldcreator.models.god import god

ENTITY_TYPES = {"Star": Star, "Planet": Planet, "Orbit": Orbit, "Moon": Moon}

__all__ = [
    "god",
    "ENTITY_TYPES",
    "Star",
    "Planet",
    "Moon",
    "Orbit",
    "Metaphysical",
    "Physical",
    "Object",
    "Concept",
]
