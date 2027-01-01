import dataclasses
import re
from functools import cached_property

from naturedynamics.utils.units import to_si

SI_UNIT_KEY = "si_unit"
EXPORT_UNIT_KEY = "export_unit"
REQUIRED_KEY = "required"
DESCRIPTION_KEY = "description"
PARENT_NEEDS_KEY = "parent_needs"
BACKREF_KEY = "backref"
MINIMUM_KEY = "minimum"
EXCLUSIVE_MINIMUM_KEY = "exclusive_minimum"
MAXIMUM_KEY = "maximum"
PLAUSIBLE_KEY = "plausible"
DOMAIN_KEY = "domain"
BAND_KEY = "band"
STORED_UNIT_KEY = "stored_unit"
CHOICES_KEY = "choices"
PRESETS_KEY = "presets"
KEYS_KEY = "keys"
SOURCES_KEY = "sources"
DOCS_KEY = "docs"
LOWERCASE_KEYS_KEY = "lowercase_keys"
LINEAR, LOG = "linear", "log"


def PropertyMeta(si_unit, export_unit, description=None, plausible=None, domain=None, band=None, sources=None, docs=None):
    def decorator(func):
        setattr(func, SI_UNIT_KEY, si_unit)
        setattr(func, EXPORT_UNIT_KEY, export_unit)
        for key, value in ((DESCRIPTION_KEY, description), (PLAUSIBLE_KEY, plausible), (DOMAIN_KEY, domain), (BAND_KEY, band), (SOURCES_KEY, sources), (DOCS_KEY, docs)):
            if value is not None:
                setattr(func, key, value)
        return func

    return decorator


def _underlying_function(descriptor):
    if isinstance(descriptor, property):
        return descriptor.fget
    if isinstance(descriptor, cached_property):
        return descriptor.func
    return None


def property_units(cls, name):
    descriptor = getattr(cls, name, None)
    func = _underlying_function(descriptor)
    if func is None:
        return None
    si_unit = getattr(func, SI_UNIT_KEY, None)
    if si_unit is None:
        return None
    return si_unit, getattr(func, EXPORT_UNIT_KEY, None)


def field_units(field):
    si_unit = field.metadata.get(SI_UNIT_KEY)
    if si_unit is None:
        return None
    return si_unit, field.metadata.get(EXPORT_UNIT_KEY)


def property_description(cls, name):
    descriptor = getattr(cls, name, None)
    func = _underlying_function(descriptor)
    if func is None:
        return None
    return getattr(func, DESCRIPTION_KEY, None)


def field_description(field):
    return field.metadata.get(DESCRIPTION_KEY)


def property_docs(cls, name):
    return getattr(_underlying_function(getattr(cls, name, None)), DOCS_KEY, None)


def field_docs(field):
    return field.metadata.get(DOCS_KEY)


def field_stored_unit(field) -> str | None:
    return field.metadata.get(STORED_UNIT_KEY)


def field_choices(field) -> tuple | None:
    return field.metadata.get(CHOICES_KEY)


def field_presets(field) -> tuple | None:
    return field.metadata.get(PRESETS_KEY)


def field_keys(field) -> tuple | None:
    return field.metadata.get(KEYS_KEY)


def field_bounds(field) -> tuple:
    return (
        field.metadata.get(MINIMUM_KEY),
        field.metadata.get(EXCLUSIVE_MINIMUM_KEY),
        field.metadata.get(MAXIMUM_KEY),
    )


def span(low: float, high: float, unit=None, scale: str = LINEAR) -> tuple:
    if unit is not None:
        low, high = to_si(low, unit), to_si(high, unit)
    return (low, high, scale)


def _span(declared_for, entity) -> tuple | None:
    for key in (PLAUSIBLE_KEY, DOMAIN_KEY):
        declared = declared_for(key)
        if declared is not None:
            low, high, scale = declared(entity) if callable(declared) else declared
            return low, high, scale, key == PLAUSIBLE_KEY
    return None


def field_span(field, entity=None) -> tuple | None:
    return _span(field.metadata.get, entity)


def property_span(cls, name, entity=None) -> tuple | None:
    func = _underlying_function(getattr(cls, name, None))
    return None if func is None else _span(lambda key: getattr(func, key, None), entity)


def property_band(cls, name) -> tuple | None:
    func = _underlying_function(getattr(cls, name, None))
    return None if func is None else getattr(func, BAND_KEY, None)


def property_sources(cls, name) -> tuple:
    func = _underlying_function(getattr(cls, name, None))
    return () if func is None else getattr(func, SOURCES_KEY, ())


def dimension_name(unit) -> str:
    name = type(unit).__name__.removesuffix("Unit")
    return re.sub(r"(?<!^)(?=[A-Z])", " ", name).lower()


def resolve_export_unit(export_unit, entity):
    if callable(export_unit):
        return export_unit(entity)
    return export_unit


def required_fields(cls) -> set:
    return {
        f.name for f in dataclasses.fields(cls) if f.metadata.get(REQUIRED_KEY, False)
    }


def parent_fields(cls) -> list:
    return [f for f in dataclasses.fields(cls) if f.metadata.get(PARENT_NEEDS_KEY)]


def field_parent_needs(field) -> tuple:
    return tuple(field.metadata.get(PARENT_NEEDS_KEY, ()))


def field_backref(field):
    return field.metadata.get(BACKREF_KEY)


def provides(cls, name: str) -> bool:
    return hasattr(cls, name) or name in {f.name for f in dataclasses.fields(cls)}


def missing_required_fields(cls, provided: set) -> list:
    return sorted(required_fields(cls) - set(provided))
