from __future__ import annotations

import dataclasses

import shamash as sh


def backref_names() -> set:
    return {
        sh.utils.field_backref(field)
        for cls in sh.models.ENTITY_TYPES.values()
        for field in sh.utils.parent_fields(cls)
        if sh.utils.field_backref(field)
    }


class EditService:
    def set_fields(self, entity_id: str, values: dict) -> None:
        entity = sh.god.summons(entity_id)
        cls = type(entity)
        locked = (
            {f.name for f in sh.utils.parent_fields(cls)} | backref_names() | {"_id"}
        )
        settable = [f.name for f in dataclasses.fields(cls) if f.name not in locked]
        unknown = sorted(set(values) - set(settable))
        if unknown:
            raise sh.core.exceptions.UnknownFieldError(cls.__name__, unknown, settable)
        fields = {f.name: f for f in dataclasses.fields(cls)}
        resolved = {}
        for name, answer in values.items():
            field = fields[name]
            context = (cls.__name__, entity_id, name)
            if answer == "" and field.default is None:
                resolved[name] = None
            else:
                resolved[name] = sh.services.coerce(field, answer, context)
        sh.services.check_placement(dataclasses.replace(entity, **resolved))
        for name, value in resolved.items():
            setattr(entity, name, value)

    def rename(self, entity_id: str, new_id: str) -> None:
        entity = sh.god.summons(entity_id)
        if new_id in sh.god.world:
            raise sh.core.exceptions.EntityAlreadyExistsError(
                new_id, type(sh.god.world[new_id]).__name__, None
            )
        backrefs = backref_names()
        for other in sh.god.world.values():
            for field in sh.utils.parent_fields(type(other)):
                if getattr(other, field.name) == entity_id:
                    setattr(other, field.name, new_id)
            for name in backrefs:
                siblings = getattr(other, name, None)
                if isinstance(siblings, list) and entity_id in siblings:
                    siblings[siblings.index(entity_id)] = new_id
        entity._id = new_id
        renamed = [
            (new_id if key == entity_id else key, value)
            for key, value in sh.god.world.items()
        ]
        sh.god.world.clear()
        sh.god.world.update(renamed)

    def dependents(self, entity_id: str) -> list:
        return [
            entity._id
            for entity in sh.god.world.values()
            for field in sh.utils.parent_fields(type(entity))
            if getattr(entity, field.name) == entity_id
        ]

    def delete(self, entity_id: str, cascade: bool = False) -> list:
        entity = sh.god.summons(entity_id)
        dependents = self.dependents(entity_id)
        if dependents and not cascade:
            raise sh.core.exceptions.EntityHasDependentsError(entity_id, dependents)
        deleted = [
            d for dependent in dependents for d in self.delete(dependent, cascade=True)
        ]
        for field in sh.utils.parent_fields(type(entity)):
            backref, parent_id = sh.utils.field_backref(field), getattr(
                entity, field.name
            )
            siblings = (
                getattr(sh.god.world.get(parent_id), backref, None) if backref else None
            )
            if isinstance(siblings, list) and entity_id in siblings:
                siblings.remove(entity_id)
        sh.god.world.pop(entity_id)
        return deleted + [entity_id]
