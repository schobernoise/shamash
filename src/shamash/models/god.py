from dataclasses import dataclass, field
from uuid import uuid4

import shamash as sh


@dataclass
class God:
    """The God Class contains all objects in space and time."""

    world: dict = field(default_factory=dict)

    def creates(self, entity) -> str:
        """Register entity in the world dict, assigning a uuid4 _id if unset.

        entity: any object with an `_id: str` attribute (e.g. a
        Metaphysical subclass instance).
        Returns the entity's _id (existing or newly assigned).
        """
        if not entity._id:
            _id = str(uuid4())
            entity._id = _id
        else:
            _id = entity._id
        self.world[_id] = entity
        return _id

    def summons(self, _id: str) -> object | None:
        """Look up a registered entity by its _id string, or Raise."""
        entity = self.world.get(_id)
        if entity:
            return entity
        else:
            raise sh.core.exceptions.EntityDoesNotExistError()

    def summons_all_of_type(self, cls: type) -> list:
        """Return every registered entity that is an instance of cls."""
        return [e for e in self.world.values() if isinstance(e, cls)]

    def summons_companion(self, parent_id: str, cls: type):
        """The cls instance wrapping parent_id, or None if it has none.

        The planetary module's convention: entities that wrap a body
        (Atmosphere, Biosphere, Magnetosphere) point at it through
        `parent_moon_or_planet` rather than the body pointing out at them,
        so finding one means matching on that field. Returns None rather
        than raising, because a body legitimately may have no atmosphere.
        """
        for entity in self.summons_all_of_type(cls):
            if getattr(entity, "parent_moon_or_planet", None) == parent_id:
                return entity
        return None


god = God()
