import contextlib
import contextvars
from dataclasses import dataclass, field
from uuid import uuid4

import shamash as sh

#: The world of the innermost active `God.scope()`, or None outside one.
#:
#: The default is deliberately `None` rather than `{}`. `None` means "no
#: scope is active", which is what lets the CLI keep using the single
#: process-wide world with no call-site changes at all; an empty-dict
#: default would silently hand every thread its own blank world and break
#: the CLI the moment anything ran off the main thread.
_scoped_world: contextvars.ContextVar[dict | None] = contextvars.ContextVar(
    "shamash_world", default=None
)


@dataclass
class God:
    """The God Class contains all objects in space and time.

    One process-wide world by default, and one world per `scope()` inside
    it. Roughly fifty model properties reach `sh.god` from inside a
    `@property` body, where no registry argument can be threaded through --
    so isolating a world means swapping what `god.world` *resolves to*,
    not passing a different registry around. A ContextVar does that and
    follows into threads and tasks, which is what a request handler needs:
    without it two concurrent requests share one dict and merge each
    other's entities (their `_id`s collide or, worse, don't).

    `world` is a property rather than a field, so `God(world=...)` no
    longer constructs. Nothing did.
    """

    _process_world: dict = field(default_factory=dict)

    @property
    def world(self) -> dict:
        """The active world: the innermost scope's, else the process's."""
        scoped = _scoped_world.get()
        return self._process_world if scoped is None else scoped

    @contextlib.contextmanager
    def scope(self, world: dict | None = None):
        """Run a block against an isolated world, restoring the previous one.

        world: an existing world to enter, or None for a fresh empty one.

        Both the load and the dump of a request belong inside the same
        scope. Dumping reaches back into the registry -- an `Orbit`'s
        export unit depends on what its `parent_celestial_object` resolves
        to -- so a dump outside the scope that loaded it resolves against
        the wrong world, or against nothing.
        """
        token = _scoped_world.set({} if world is None else world)
        try:
            yield self.world
        finally:
            _scoped_world.reset(token)

    def reset(self) -> None:
        """Empty the active world in place, leaving the scope itself alone.

        In place, so `god.world` keeps its identity -- `BaseService.run`
        hands that dict to its caller. Inside a `scope()` this empties the
        scoped world, not the process one.
        """
        self.world.clear()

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
        """Look up a registered entity by its _id string, or Raise.

        Names the id it could not find. It used to raise the bare default
        message, which said only that *something* was missing — readable
        enough beside a traceback, useless as an HTTP 422 where the
        traceback is exactly what the caller does not get.
        """
        entity = self.world.get(_id)
        if entity:
            return entity
        raise sh.core.exceptions.EntityDoesNotExistError(
            message="No entity with id '{}' in this world.".format(_id),
            details={"entity_id": _id},
        )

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
