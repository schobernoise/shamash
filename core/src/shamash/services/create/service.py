from __future__ import annotations

import dataclasses
import typing

import shamash as sh


def legal_parent_types(field) -> list:
    needs = sh.utils.field_parent_needs(field)
    return [
        name
        for name, cls in sorted(sh.models.ENTITY_TYPES.items())
        if all(sh.utils.provides(cls, need) for need in needs)
    ]


def check_parent(child_type: str, field, parent) -> None:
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
    return all(
        sh.utils.provides(type(parent), need)
        for need in sh.utils.field_parent_needs(field)
    )


class CreateService:
    def __init__(self, ask=None) -> None:
        self.ask = ask or sh.services.refuse_to_ask

    def create(self, entity_type: str, parent_id=None, values=None, entity_id=None):
        cls = self._entity_class(entity_type)
        type_name = cls.__name__
        values = dict(values or {})
        parent = self._parent(cls, parent_id)
        if parent is None:
            return self._create_rootless(cls, type_name, entity_id, values)

        if cls is sh.models.Orbit:
            return self._create_orbit(parent, values, entity_id)

        self._reject_unknown_fields(cls, type_name, values)
        if entity_id:
            self._reject_duplicate(entity_id, None)

        self._resolve_parents(cls, parent, values)
        replaced = self._resolve_companion_conflict(cls, parent_id)
        entity_id = entity_id or replaced or self._free_id(type_name)
        self._reject_duplicate(entity_id, replaced)

        kwargs = self._gather(cls, type_name, entity_id, values)
        entity = cls(_id=entity_id, **kwargs)
        check_placement(entity)
        sh.god.creates(entity)
        self._link_backrefs(cls, entity, values)
        sh.logger.info("Created %s '%s' on '%s'", type_name, entity_id, parent_id)
        return entity

    @staticmethod
    def _parent(cls, parent_id):
        fields = sh.utils.parent_fields(cls)
        required = [f.name for f in fields if f.name in sh.utils.required_fields(cls)]
        if not fields or not (parent_id or required):
            return None
        if not parent_id:
            raise sh.core.exceptions.MissingRequiredFieldError(
                cls.__name__, "", required
            )
        return sh.god.summons(parent_id)

    def _create_rootless(self, cls, type_name: str, entity_id, values: dict):
        entity_id = entity_id or self._free_id(type_name)
        self._reject_duplicate(entity_id, None)
        entity = cls(_id=entity_id, **self._gather(cls, type_name, entity_id, values))
        sh.god.creates(entity)
        sh.logger.info("Created %s '%s'", type_name, entity_id)
        return entity

    @staticmethod
    def _entity_class(entity_type: str):
        types = sh.models.ENTITY_TYPES
        for name, cls in types.items():
            if name.lower() == str(entity_type).lower():
                return cls
        raise sh.core.exceptions.UnknownEntityTypeError(
            entity_type, sorted(types), where="create"
        )

    def _resolve_parents(self, cls, parent, values: dict) -> None:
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
        occupied = {
            getattr(entity, "parent_orbit", None) for entity in sh.god.world.values()
        }
        return [
            orbit
            for orbit in sh.god.summons_all_of_type(sh.models.Orbit)
            if orbit.parent_celestial_object == parent_id and orbit._id not in occupied
        ]

    def _create_orbit(self, parent, values: dict, entity_id):
        for field in sh.utils.parent_fields(sh.models.Orbit):
            check_parent("Orbit", field, parent)
        entity_id = entity_id or self._free_id("Orbit")
        if "semi_major_axis" in values:
            axis = coerce(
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
        if entity_id != replaced and entity_id in sh.god.world:
            raise sh.core.exceptions.EntityAlreadyExistsError(
                entity_id, type(sh.god.world[entity_id]).__name__, None
            )

    @staticmethod
    def _free_id(type_name: str) -> str:
        base = type_name.lower()
        number = 1
        while "{}_{}".format(base, number) in sh.god.world:
            number += 1
        return "{}_{}".format(base, number)

    @staticmethod
    def _field(cls, name):
        return next(f for f in dataclasses.fields(cls) if f.name == name)

    def _gather(self, cls, type_name: str, entity_id: str, values: dict) -> dict:
        fields = {f.name: f for f in dataclasses.fields(cls) if f.name != "_id"}
        kwargs = {}
        for name in sorted(set(sh.utils.required_fields(cls)) | set(values)):
            field = fields[name]
            if name in values:
                kwargs[name] = coerce(field, values[name], (type_name, entity_id, name))
            else:
                kwargs[name] = self._ask_field(cls, type_name, entity_id, name)
        return kwargs

    @staticmethod
    def _reject_unknown_fields(cls, type_name: str, values: dict) -> None:
        fields = sorted(f.name for f in dataclasses.fields(cls) if f.name != "_id")
        unknown = sorted(set(values) - set(fields))
        if unknown:
            raise sh.core.exceptions.UnknownFieldError(type_name, unknown, fields)

    def _ask_field(self, cls, type_name: str, entity_id: str, name: str):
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
        return coerce(field, answer, (type_name, entity_id, name))

    def _link_backrefs(self, cls, entity, values: dict) -> None:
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


def check_placement(entity) -> None:
    if isinstance(entity, sh.models.AsteroidBelt):
        sh.god.summons(entity.parent_star).asteroid_belt
        taken = [
            belt._id
            for belt in sh.god.summons_all_of_type(sh.models.AsteroidBelt)
            if belt.parent_star == entity.parent_star and belt._id != entity._id
        ]
        if taken:
            raise sh.core.exceptions.EntityAlreadyExistsError(
                taken[0], "AsteroidBelt", entity.parent_star
            )
    if isinstance(entity, sh.models.Asteroid) and not entity.in_belt:
        inner, outer = sh.god.summons(entity.parent_asteroid_belt).edges()
        raise sh.core.exceptions.ValueOutOfRangeError(
            "Asteroid",
            entity._id,
            "semi_major_axis",
            entity.semi_major_axis,
            (inner, None, outer),
        )


def coerce(field, answer, context):
    loader = sh.services.Worldloader()
    if not isinstance(answer, str):
        return loader.resolve_value(answer, field, context)
    if field.type is dict:
        return dict(_species(part, context) for part in answer.split(",") if part)
    if field.type is int:
        if not answer.strip().lstrip("-").isdigit():
            raise sh.core.exceptions.InvalidValueError(*context, answer)
        return loader.resolve_value(int(answer), field, context)
    if not _is_numeric(field):
        return loader.resolve_value(answer, field, context)
    number, sep, symbol = answer.partition(":")
    try:
        number = float(number)
    except ValueError:
        raise sh.core.exceptions.InvalidValueError(*context, answer) from None
    if not sep:
        return loader.resolve_value(number, field, context)
    return loader.resolve_value({"value": number, "unit": symbol}, field, context)


def _is_numeric(field) -> bool:
    return field.type is float or float in typing.get_args(field.type)


def _species(part: str, context) -> tuple:
    key, sep, value = part.partition("=")
    if not sep:
        raise sh.core.exceptions.InvalidValueError(*context, part)
    try:
        return key.strip(), float(value)
    except ValueError:
        raise sh.core.exceptions.InvalidValueError(*context, part) from None
