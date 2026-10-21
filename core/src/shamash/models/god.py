import contextlib
import contextvars
from dataclasses import dataclass, field
from uuid import uuid4

import shamash as sh

_scoped_world: contextvars.ContextVar[dict | None] = contextvars.ContextVar(
    "shamash_world", default=None
)


@dataclass
class God:
    _process_world: dict = field(default_factory=dict)

    @property
    def world(self) -> dict:
        scoped = _scoped_world.get()
        return self._process_world if scoped is None else scoped

    @contextlib.contextmanager
    def scope(self, world: dict | None = None):
        token = _scoped_world.set({} if world is None else world)
        try:
            yield self.world
        finally:
            _scoped_world.reset(token)

    def reset(self) -> None:
        self.world.clear()

    def creates(self, entity) -> str:
        if not entity._id:
            _id = str(uuid4())
            entity._id = _id
        else:
            _id = entity._id
        self.world[_id] = entity
        return _id

    def summons(self, _id: str) -> object | None:
        entity = self.world.get(_id)
        if entity:
            return entity
        raise sh.core.exceptions.EntityDoesNotExistError(
            message="No entity with id '{}' in this world.".format(_id),
            details={"entity_id": _id},
        )

    def summons_all_of_type(self, cls: type) -> list:
        return [e for e in self.world.values() if isinstance(e, cls)]

    def summons_companion(self, parent_id: str, cls: type):
        for entity in self.summons_all_of_type(cls):
            if getattr(entity, "parent_moon_or_planet", None) == parent_id:
                return entity
        return None


god = God()
