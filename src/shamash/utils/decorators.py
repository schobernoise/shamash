"""Decorators for annotating model members with their units.

A physical value on a model is stored in SI but usually wants exporting in
something friendlier -- a stellar mass reads better as 1.0 MSol than as
1.98847e+30 kg. `PropertyMeta` records both units on the property itself,
so the unit lives next to the thing it describes instead of in a lookup
table somewhere else.

Dataclass *fields* carry the same two keys through the stdlib field
metadata mapping::

    mass: float = field(
        metadata={"si_unit": MassUnit.KG, "export_unit": MassUnit.MSOL}
    )

Both forms accept a callable as `export_unit`, taking the entity and
returning a unit member, for the cases where the natural unit depends on
what the entity is related to rather than on its class (an orbit around a
star reads in ASol, the same orbit around a planet in km).

A field that points at another entity carries two more keys, declared the
same way and for the same reason no table holds them::

    parent_planet: str = field(
        metadata={"parent_needs": ("parent_star", "radius"), "backref": "moons"}
    )

`parent_needs` names what the child actually reads off its parent, so a
legal parent is defined by capability rather than by type. No entity type
is named anywhere, which is what lets the rule and the error message it
produces follow the models: the moment a Moon can compute a
surface_temperature it becomes a legal host for an Atmosphere, with no
edit here. `backref` names the list on the parent that should gain the new
id -- Planet.moons is read by max_total_tidal_forces, so leaving it out
understates a planet's tidal total.

Field metadata also carries `required`, marking the fields a world file
must supply. That is the code-side definition of the input schema —
everything else on an entity is either optional or computed. It exists
separately from "has no dataclass default" because the two disagree:
Orbit.parent_celestial_object used to default to "", which loaded without
complaint and then failed downstream as a missing-entity lookup.
"""

import dataclasses
import re
from functools import cached_property

SI_UNIT_KEY = "si_unit"
EXPORT_UNIT_KEY = "export_unit"
REQUIRED_KEY = "required"
DESCRIPTION_KEY = "description"
PARENT_NEEDS_KEY = "parent_needs"
BACKREF_KEY = "backref"


def PropertyMeta(si_unit, export_unit, description=None):
    """Attach SI/export units, and optionally a short description, to the
    function behind a property.

    Apply it *under* @property, so it annotates the raw function before
    property() wraps it::

        @property
        @PropertyMeta(si_unit=LengthUnit.M, export_unit=LengthUnit.REARTH)
        def radius(self) -> float:
            ...

    The metadata is set at decoration time (not on first call), so it can
    be read by introspection without evaluating the property. `description`
    is independent of the unit pair -- a dimensionless computed property
    (a bool, a classification) can carry one without either unit -- so it
    is read separately, by `property_description`, rather than folded into
    the (si_unit, export_unit) tuple `property_units` returns.
    """

    def decorator(func):
        setattr(func, SI_UNIT_KEY, si_unit)
        setattr(func, EXPORT_UNIT_KEY, export_unit)
        if description is not None:
            setattr(func, DESCRIPTION_KEY, description)
        return func

    return decorator


def _underlying_function(descriptor):
    """The function behind a property/cached_property, or None."""
    if isinstance(descriptor, property):
        return descriptor.fget
    if isinstance(descriptor, cached_property):
        return descriptor.func
    return None


def property_units(cls, name):
    """Return (si_unit, export_unit) for a property, or None if unannotated.

    Walks the MRO so an inherited property keeps its units.
    """
    descriptor = getattr(cls, name, None)
    func = _underlying_function(descriptor)
    if func is None:
        return None
    si_unit = getattr(func, SI_UNIT_KEY, None)
    if si_unit is None:
        return None
    return si_unit, getattr(func, EXPORT_UNIT_KEY, None)


def field_units(field):
    """Return (si_unit, export_unit) for a dataclass field, or None."""
    si_unit = field.metadata.get(SI_UNIT_KEY)
    if si_unit is None:
        return None
    return si_unit, field.metadata.get(EXPORT_UNIT_KEY)


def property_description(cls, name):
    """The short description on a property, or None if undeclared.

    Independent of `property_units`: most properties have no description
    yet (only a representative subset does), and some that will get one
    have no units to begin with.
    """
    descriptor = getattr(cls, name, None)
    func = _underlying_function(descriptor)
    if func is None:
        return None
    return getattr(func, DESCRIPTION_KEY, None)


def field_description(field):
    """The short description on a dataclass field, or None if undeclared."""
    return field.metadata.get(DESCRIPTION_KEY)


def dimension_name(unit) -> str:
    """A readable dimension label for a unit member, e.g. 'magnetic field'.

    The enum's own class name is the whole source of truth, so there is no
    dimension table to fall out of sync with — the same reason units are
    declared at their field rather than in a lookup. Used to phrase a
    wrong-dimension error at load, and to label a field in the schema the
    API derives from the models.
    """
    name = type(unit).__name__.removesuffix("Unit")
    return re.sub(r"(?<!^)(?=[A-Z])", " ", name).lower()


def resolve_export_unit(export_unit, entity):
    """Resolve an export unit that may be a callable of the entity."""
    if callable(export_unit):
        return export_unit(entity)
    return export_unit


def required_fields(cls) -> set:
    """Names of the fields a world file must supply for cls.

    The code-side input schema — nothing infers this from data/default.yml,
    which is just one example world and may omit or include anything.
    """
    return {
        f.name for f in dataclasses.fields(cls) if f.metadata.get(REQUIRED_KEY, False)
    }


def parent_fields(cls) -> list:
    """The fields of cls that point at a parent entity, in declaration order."""
    return [f for f in dataclasses.fields(cls) if f.metadata.get(PARENT_NEEDS_KEY)]


def field_parent_needs(field) -> tuple:
    """What a parent must provide to fill this field, or () if it isn't one."""
    return tuple(field.metadata.get(PARENT_NEEDS_KEY, ()))


def field_backref(field):
    """The parent list a new child's id belongs in, or None."""
    return field.metadata.get(BACKREF_KEY)


def provides(cls, name: str) -> bool:
    """Does cls carry `name` at all -- as a dataclass field or a property?

    Deliberately asks the *class*, never an instance: getattr on a class
    hands back the property descriptor itself rather than calling it, so a
    property that would raise still counts as provided. Asking an instance
    would evaluate it, and hasattr swallowing that exception would report a
    real capability as missing. Fields without a default are not class
    attributes at all, hence the second half.
    """
    return hasattr(cls, name) or name in {f.name for f in dataclasses.fields(cls)}


def missing_required_fields(cls, provided: set) -> list:
    """Required field names of cls absent from provided, sorted."""
    return sorted(required_fields(cls) - set(provided))
