from dataclasses import dataclass, field
from uuid import uuid4

from qworldcreator.core.exceptions.spacetimeerror import EntityDoesNotExistError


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
            raise EntityDoesNotExistError()

    def summons_all_of_type(self, cls: type) -> list:
        """Return every registered entity that is an instance of cls."""
        return [e for e in self.world.values() if isinstance(e, cls)]


god = God()
