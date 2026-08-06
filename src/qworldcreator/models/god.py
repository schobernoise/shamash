from dataclasses import dataclass, field
from enum import Enum

from src.qworldcreator.core import settings
from uuid import uuid4


@dataclass
class God:
    """The God Class contains all objects in space and time."""

    world: dict = field(default_factory=dict)

    def creates(self, entity) -> str:
        if not entity._id:
            _id = str(uuid4())
            entity._id = _id
        else:
            _id = entity._id
        self.world[_id] = entity
        return _id

    def summons(self, _id: str) -> object | None:
        return self.world.get(_id)

    def summons_all_of_type(self, cls: type) -> list:
        """Query all entities of a given type."""
        return [e for e in self.world.values() if isinstance(e, cls)]


god = God()
