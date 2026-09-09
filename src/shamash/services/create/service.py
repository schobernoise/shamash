"""Creating one entity and hanging it off a parent.

The verb behind `shamash create`. Three things make it more than a
constructor call: deciding whether the requested parent can host this
child at all, reconciling what already exists there, and collecting the
fields the type requires. Only the first is new logic -- the rest reuses
`CelestialService`'s collision strategies, `god.summons_companion` and the
`required` metadata the loader and the API schema already read.

Nothing here prompts. Questions go out through `self.ask`, which the CLI
fills with a terminal prompter and everything else leaves as
`refuse_to_ask`; see `services/interaction/service.py`.
"""

from __future__ import annotations

import dataclasses
import typing

import shamash as sh


def legal_parent_types(field) -> list:
    """Names of the entity types that can fill this parent field.

    Derived, never stored: a type qualifies by providing everything the
    field's `parent_needs` asks for. That is what keeps the rule and the
    refusal message honest as the models grow -- give Moon a
    surface_temperature and it appears in this list for Atmosphere without
    a line changing here.
    """
    needs = sh.utils.field_parent_needs(field)
    return [
        name
        for name, cls in sorted(sh.models.ENTITY_TYPES.items())
        if all(sh.utils.provides(cls, need) for need in needs)
    ]


def check_parent(child_type: str, field, parent) -> None:
    """Raise unless `parent` provides everything `field` needs of it.

    The extension point for relationship rules: a new relationship is a
    new field carrying `parent_needs`, and it is checked here with no edit.
    """
    missing = [
        need
        for need in sh.utils.field_parent_needs(field)
        if not sh.utils.provides(type(parent), need)
    ]
    if missing:
        raise sh.core.exceptions.InvalidParentError(
            child_type,
            field.name,
            parent._id,
            type(parent).__name__,
            missing,
            legal_parent_types(field),
        )


def fits(field, parent) -> bool:
    """Can this parent fill this field? The same test, without the raise."""
    return all(
        sh.utils.provides(type(parent), need)
        for need in sh.utils.field_parent_needs(field)
    )


class CreateService:
    """Makes one entity. `ask` decides who answers when a choice is needed."""

    def __init__(self, ask=None) -> None:
        self.ask = ask or sh.services.refuse_to_ask

    def create(self, entity_type: str, parent_id=None, values=None, entity_id=None):
        """Create one entity of `entity_type` hanging off `parent_id`.

        parent_id: the entity to hang it off, or None for a type that has
            no parent field (a Star).
        values: field name -> value, already SI or a `{value, unit}` pair;
            anything required and absent is asked for.
        entity_id: id for the new entity, or None for the next free slug.
        Returns the registered entity.
        """
        cls = self._entity_class(entity_type)
        type_name = cls.__name__
        values = dict(values or {})
        parent = self._parent(cls, parent_id)
        if parent is None:
            return self._create_rootless(cls, type_name, entity_id, values)

        if cls is sh.models.Orbit:
            return self._create_orbit(parent, values, entity_id)

        # Both of these are complaints about what the caller typed, so they
        # come before any question: answering three prompts and then being
        # told the id was taken, or a field name misspelled, wastes exactly
        # the input that was hardest to give.
        self._reject_unknown_fields(cls, type_name, values)
        if entity_id:
            self._reject_duplicate(entity_id, None)

        self._resolve_parents(cls, parent, values)
        replaced = self._resolve_companion_conflict(cls, parent_id)
        entity_id = entity_id or replaced or self._free_id(type_name)
        self._reject_duplicate(entity_id, replaced)

        kwargs = self._gather(cls, type_name, entity_id, values)
        entity = cls(_id=entity_id, **kwargs)
        sh.god.creates(entity)
        self._link_backrefs(cls, entity, values)
        sh.logger.info("Created %s '%s' on '%s'", type_name, entity_id, parent_id)
        return entity

    @staticmethod
    def _parent(cls, parent_id):
        """The named parent, or None for a type that has no parent at all.

        A Star is the root of a world and points at nothing, so asking for
        one is the mistake, not omitting one.
        """
        fields = sh.utils.parent_fields(cls)
        if not fields:
            return None
        if not parent_id:
            raise sh.core.exceptions.MissingRequiredFieldError(
                cls.__name__, "", [f.name for f in fields]
            )
        return sh.god.summons(parent_id)

    def _create_rootless(self, cls, type_name: str, entity_id, values: dict):
        """A type with no parent field -- today, only Star."""
        entity_id = entity_id or self._free_id(type_name)
        self._reject_duplicate(entity_id, None)
        entity = cls(_id=entity_id, **self._gather(cls, type_name, entity_id, values))
        sh.god.creates(entity)
        sh.logger.info("Created %s '%s'", type_name, entity_id)
        return entity

    @staticmethod
    def _entity_class(entity_type: str):
        """The model class for a type name, case-insensitively."""
        types = sh.models.ENTITY_TYPES
        for name, cls in types.items():
            if name.lower() == str(entity_type).lower():
                return cls
        raise sh.core.exceptions.UnknownEntityTypeError(
            entity_type, sorted(types), where="create"
        )

    def _resolve_parents(self, cls, parent, values: dict) -> None:
        """Fill every parent-pointing field, refusing before creating anything.

        The caller names one parent, but a Planet or a Moon points at two
        things: its host and its own orbit around that host. The named
        parent fills whichever field it qualifies for; a field left over
        that an Orbit could fill starts the orbit cascade.

        Two passes, and the order is load-bearing. Filling fields in
        declaration order runs the cascade for `parent_orbit` *before*
        discovering that a Star cannot be a `parent_planet` -- so
        `create Moon sol` made an orbit around the star and only then
        refused, leaving that orbit behind in a world the caller was told
        nothing had been added to. Deciding legality first makes a refusal
        cost nothing.
        """
        fields = sh.utils.parent_fields(cls)
        for field in fields:
            if values.get(field.name):
                check_parent(cls.__name__, field, sh.god.summons(values[field.name]))
            elif fits(field, parent):
                values[field.name] = parent._id
            elif "Orbit" not in legal_parent_types(field):
                check_parent(cls.__name__, field, parent)

        for field in fields:
            if not values.get(field.name):
                values[field.name] = self._orbit_for(parent)

    def _orbit_for(self, parent) -> str:
        """An orbit around `parent` for the body being created.

        Offers the orbits nothing is sitting in before making another one:
        a free slot is almost always what was meant, and silently adding a
        second orbit at the same radius is how a world fills up with orbits
        no body ever occupies.
        """
        free = self._unoccupied_orbits(parent._id)
        if not free:
            return self._create_orbit(parent, {}, None)._id
        options = {
            orbit._id: "{} ({:.3g} m)".format(orbit._id, orbit.semi_major_axis)
            for orbit in free
        }
        options["*new*"] = "create a new orbit"
        answer = self.ask(
            [
                {
                    "name": "orbit",
                    "question": "'{}' has {} unoccupied orbit(s).".format(
                        parent._id, len(free)
                    ),
                    "options": options,
                }
            ]
        )["orbit"]
        if answer == "*new*":
            return self._create_orbit(parent, {}, None)._id
        return answer

    @staticmethod
    def _unoccupied_orbits(parent_id: str) -> list:
        """Orbits around parent_id that no body's parent_orbit points at."""
        occupied = {
            getattr(entity, "parent_orbit", None) for entity in sh.god.world.values()
        }
        return [
            orbit
            for orbit in sh.god.summons_all_of_type(sh.models.Orbit)
            if orbit.parent_celestial_object == parent_id and orbit._id not in occupied
        ]

    def _create_orbit(self, parent, values: dict, entity_id):
        """One orbit around `parent`, asking for a strategy if it collides.

        `CelestialService.create_single_orbit` owns what the strategies do
        and when one is needed; this only supplies the answer it asks for.
        The menu comes from the error's own `questions`, so the two clients
        do not each hardcode which strategies apply to how many orbits.
        """
        for field in sh.utils.parent_fields(sh.models.Orbit):
            check_parent("Orbit", field, parent)
        entity_id = entity_id or self._free_id("Orbit")
        if "semi_major_axis" in values:
            axis = self._coerce(
                self._field(sh.models.Orbit, "semi_major_axis"),
                values["semi_major_axis"],
                ("Orbit", entity_id, "semi_major_axis"),
            )
        else:
            axis = self._ask_field(
                sh.models.Orbit, "Orbit", entity_id, "semi_major_axis"
            )
        celestial = sh.services.CelestialService()
        strategy = None
        while True:
            try:
                orbit = celestial.create_single_orbit(
                    parent._id, entity_id, axis, strategy=strategy
                )
                break
            except sh.core.exceptions.OrbitCollisionError as collision:
                strategy = self.ask(collision.details["questions"])["strategy"]
        self._append_backref(parent, "orbits", orbit._id)
        sh.logger.info("Created Orbit '%s' on '%s'", orbit._id, parent._id)
        return orbit

    def _resolve_companion_conflict(self, cls, parent_id: str):
        """Id of the companion being replaced, or None.

        A body has at most one Atmosphere/Biosphere/Magnetosphere --
        `god.summons_companion` returns the first match, so a second one is
        a world that quietly disagrees with itself rather than a richer one.
        """
        if not any(
            f.name == "parent_moon_or_planet" for f in sh.utils.parent_fields(cls)
        ):
            return None
        existing = sh.god.summons_companion(parent_id, cls)
        if existing is None:
            return None
        answer = self.ask(
            [
                {
                    "name": "conflict",
                    "question": "'{}' already has {} {} ('{}').".format(
                        parent_id,
                        "an" if cls.__name__[:1] in "AEIOU" else "a",
                        cls.__name__,
                        existing._id,
                    ),
                    "options": {
                        "replace": "replace it with the new one",
                        "abort": "leave it alone and stop",
                    },
                }
            ]
        )["conflict"]
        if answer == "abort":
            raise sh.core.exceptions.EntityAlreadyExistsError(
                existing._id, cls.__name__, parent_id
            )
        return existing._id

    @staticmethod
    def _reject_duplicate(entity_id: str, replaced) -> None:
        """Refuse an id already in use, unless it is the one being replaced.

        `god.creates` overwrites without a word, so an id typo would delete
        an entity rather than report a collision.
        """
        if entity_id != replaced and entity_id in sh.god.world:
            raise sh.core.exceptions.EntityAlreadyExistsError(
                entity_id, type(sh.god.world[entity_id]).__name__, None
            )

    @staticmethod
    def _free_id(type_name: str) -> str:
        """The lowest free `planet_2`-style id for a type."""
        base = type_name.lower()
        number = 1
        while "{}_{}".format(base, number) in sh.god.world:
            number += 1
        return "{}_{}".format(base, number)

    @staticmethod
    def _field(cls, name):
        return next(f for f in dataclasses.fields(cls) if f.name == name)

    def _gather(self, cls, type_name: str, entity_id: str, values: dict) -> dict:
        """Every required field, plus every optional one that was given.

        Only *required* fields are asked for -- a planet's core and a
        star's wind are optional by design and a create that interrogated
        you about all of them would be unusable. They are still settable:
        anything in `values` naming a real field is kept, which is what
        makes `--set core_density=10900` mean something. A name that is not
        a field at all is refused rather than dropped, so `--set masss=5`
        Unknown names are rejected by `_reject_unknown_fields`, which runs
        before any question rather than here.
        """
        fields = {f.name: f for f in dataclasses.fields(cls) if f.name != "_id"}
        kwargs = {}
        for name in sorted(set(sh.utils.required_fields(cls)) | set(values)):
            field = fields[name]
            if name in values:
                kwargs[name] = self._coerce(
                    field, values[name], (type_name, entity_id, name)
                )
            else:
                kwargs[name] = self._ask_field(cls, type_name, entity_id, name)
        return kwargs

    @staticmethod
    def _reject_unknown_fields(cls, type_name: str, values: dict) -> None:
        """A value offered for a field the type does not have is a typo.

        The loader ignores unrecognised keys deliberately -- that is what
        lets a full export, computed properties and all, re-load. A value
        typed at a CLI is the opposite case: dropping it silently would
        create the entity with a default nobody chose.
        """
        fields = sorted(f.name for f in dataclasses.fields(cls) if f.name != "_id")
        unknown = sorted(set(values) - set(fields))
        if unknown:
            raise sh.core.exceptions.UnknownFieldError(type_name, unknown, fields)

    def _ask_field(self, cls, type_name: str, entity_id: str, name: str):
        """Ask for one field, labelled with its unit, and coerce the answer."""
        field = self._field(cls, name)
        units = sh.utils.field_units(field)
        label = name if units is None else "{} ({})".format(name, units[0].value)
        answer = self.ask(
            [
                {
                    "name": name,
                    "question": "{} {}".format(type_name, label),
                }
            ]
        )[name]
        return self._coerce(field, answer, (type_name, entity_id, name))

    @staticmethod
    def _coerce(field, answer, context):
        """One value -- typed at a prompt, passed to --set, or already parsed
        -- into what the dataclass field holds.

        The single coercion path, so `--set` and a prompt cannot disagree.
        Everything ends at the loader's own `resolve_value`, which means a
        `value:unit` pair typed here is checked for a real symbol and the
        right dimension exactly as the same pair written in a world file,
        and fails with the same error class rather than a second opinion.
        """
        loader = sh.services.Worldloader()
        if not isinstance(answer, str):
            return loader.resolve_value(answer, field, context)
        if field.type is dict:
            return dict(_species(part, context) for part in answer.split(",") if part)
        if not _is_numeric(field):
            return answer
        number, sep, symbol = answer.partition(":")
        try:
            number = float(number)
        except ValueError:
            raise sh.core.exceptions.InvalidValueError(*context, answer) from None
        if not sep:
            return loader.resolve_value(number, field, context)
        return loader.resolve_value({"value": number, "unit": symbol}, field, context)

    def _link_backrefs(self, cls, entity, values: dict) -> None:
        """Append the new id to each parent list its fields name.

        `Planet.moons` is the one that matters -- `max_total_tidal_forces`
        sums over it, so a moon missing from it is a planet reporting a
        tidal force that is quietly too low.
        """
        for field in sh.utils.parent_fields(cls):
            backref = sh.utils.field_backref(field)
            if backref and values.get(field.name):
                self._append_backref(
                    sh.god.summons(values[field.name]), backref, entity._id
                )

    @staticmethod
    def _append_backref(parent, name: str, entity_id: str) -> None:
        target = getattr(parent, name, None)
        if isinstance(target, list) and entity_id not in target:
            target.append(entity_id)


def _is_numeric(field) -> bool:
    """Does this field hold a number?

    `float` is not the whole test: every optional field is declared
    `float | None` (a planet's core, a star's wind), and treating those as
    text let `--set core_density=10900` reach the conversion table as a
    string and die there as a bare TypeError about multiplying a sequence.
    """
    return field.type is float or float in typing.get_args(field.type)


def _species(part: str, context) -> tuple:
    """One `o_2=20.95` pair of a composition typed at the CLI."""
    key, sep, value = part.partition("=")
    if not sep:
        raise sh.core.exceptions.InvalidValueError(*context, part)
    try:
        return key.strip(), float(value)
    except ValueError:
        raise sh.core.exceptions.InvalidValueError(*context, part) from None
