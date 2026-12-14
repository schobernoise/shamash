from __future__ import annotations

import dataclasses
from functools import cached_property
from typing import Any, Dict

import shamash as sh

OFFERED_UNITS = {
    "mass": ("kg", "MMoon", "MEarth", "MJupiter", "MSol"),
    "length": ("m", "km", "RMoon", "REarth", "RSol", "ASol", "ly", "pc", "kpc", "Mpc"),
    "density": ("kg/m³", "g/cm³"),
    "angle": ("deg", "rad"),
    "pressure": ("Pa", "kPa", "MPa", "GPa", "bar", "atm"),
    "time": ("s", "min", "h", "day", "year", "kyr", "Myr", "Gyr"),
    "velocity": ("m/s", "km/h", "km/s", "mm/yr"),
}


def offered_units(units) -> list | None:
    if units is None:
        return None
    si_unit = units[0]
    return list(OFFERED_UNITS.get(sh.utils.dimension_name(si_unit), (si_unit.value,)))


def _unit_names(units) -> Dict[str, Any]:
    if units is None:
        return {"dimension": None, "si_unit": None, "export_unit": None}
    si_unit, export_unit = units
    entry: Dict[str, Any] = {
        "dimension": sh.utils.dimension_name(si_unit),
        "si_unit": si_unit.value,
    }
    if callable(export_unit):
        entry["export_unit"] = None
        entry["export_unit_is_context_dependent"] = True
    else:
        entry["export_unit"] = (export_unit or si_unit).value
    return entry


def _in_export_unit(value, units, entity=None):
    if units is None:
        return value
    si_unit, export_unit = units
    export_unit = sh.utils.decorators.resolve_export_unit(export_unit, entity)
    return sh.utils.units.convert(value, si_unit, export_unit or si_unit)


def _span_entry(declared, units, entity=None) -> Dict[str, Any] | None:
    if declared is None or (units and callable(units[1]) and entity is None):
        return None
    low, high, scale, plausible = declared
    return {
        "low": _in_export_unit(low, units, entity),
        "high": _in_export_unit(high, units, entity),
        "scale": scale,
        "plausible": plausible,
    }


def _is_contextual(field) -> bool:
    return any(
        callable(field.metadata.get(key))
        for key in (sh.utils.decorators.PLAUSIBLE_KEY, sh.utils.decorators.DOMAIN_KEY)
    ) or callable(field.metadata.get(sh.utils.decorators.EXPORT_UNIT_KEY))


def field_form(field) -> Dict[str, Any]:
    units = sh.utils.field_units(field)
    choices = sh.utils.decorators.field_choices(field)
    presets = sh.utils.decorators.field_presets(field)
    return {
        "span": (
            None
            if _is_contextual(field)
            else _span_entry(sh.utils.decorators.field_span(field), units)
        ),
        "choices": None if choices is None else [list(c) for c in choices],
        "presets": None if presets is None else list(presets),
        "parents": (
            sh.services.legal_parent_types(field)
            if sh.utils.field_parent_needs(field)
            else None
        ),
    }


def entity_spans(entity) -> Dict[str, Any]:
    spans = {}
    for f in dataclasses.fields(entity):
        declared = sh.utils.decorators.field_span(f, entity)
        if declared is not None:
            spans[f.name] = _span_entry(declared, sh.utils.field_units(f), entity)
    return spans


def describe_entities() -> Dict[str, Any]:
    entities: Dict[str, Any] = {}
    for type_name, cls in sorted(sh.models.ENTITY_TYPES.items()):
        required = sh.utils.required_fields(cls)
        fields = []
        for f in dataclasses.fields(cls):
            if f.name == "_id":
                continue
            fields.append(
                {
                    "name": f.name,
                    "required": f.name in required,
                    "description": sh.utils.field_description(f),
                    "docs": sh.utils.docs.field_page(type_name, f),
                    **_unit_names(sh.utils.field_units(f)),
                    "units": offered_units(sh.utils.field_units(f)),
                    **field_form(f),
                }
            )

        computed, seen = [], set()
        for klass in cls.__mro__:
            for name, attr in vars(klass).items():
                if name in seen or name.startswith("_"):
                    continue
                if isinstance(attr, (property, cached_property)):
                    seen.add(name)
                    units = sh.utils.property_units(cls, name)
                    band = sh.utils.decorators.property_band(cls, name)
                    computed.append(
                        {
                            "name": name,
                            "description": sh.utils.property_description(cls, name),
                            "docs": sh.utils.docs.property_page(cls, type_name, name),
                            "sources": list(
                                sh.utils.decorators.property_sources(cls, name)
                            ),
                            **_unit_names(units),
                            "span": _span_entry(
                                sh.utils.decorators.property_span(cls, name), units
                            ),
                            "band": (
                                None
                                if band is None
                                else {
                                    "low": _in_export_unit(band[0], units),
                                    "high": _in_export_unit(band[1], units),
                                    "label": band[2],
                                }
                            ),
                        }
                    )

        entities[type_name] = {
            "fields": fields,
            "computed": sorted(computed, key=lambda entry: entry["name"]),
            "references": _references(cls, type_name),
        }
    return {"entities": entities}


def _references(cls, type_name: str) -> list:
    units = {
        f.name: sh.utils.field_units(f)
        for f in dataclasses.fields(cls)
        if f.name in ("mass", "density")
    }
    return [
        {
            "name": name,
            "mass": _in_export_unit(mass, units["mass"]),
            "density": _in_export_unit(density, units["density"]),
        }
        for name, mass, density in sh.utils.reference_bodies(type_name)
    ]


def describe_config() -> Dict[str, Any]:
    fields = []
    for f in dataclasses.fields(sh.settings.Config):
        fields.append(
            {
                "name": f.name,
                "type": "int" if f.type is int else "float",
                "default": f.default,
                "description": sh.utils.field_description(f),
                "docs": sh.utils.docs.setting_page(f.name),
            }
        )
    return {"fields": fields}


MAIN_SEQUENCE_SAMPLES = 200


def main_sequence() -> Dict[str, Any]:
    from naturedynamics import constants

    star_type = sh.models.Star
    mass_field = next(f for f in dataclasses.fields(star_type) if f.name == "mass")
    low, high, _, _ = sh.utils.field_span(mass_field)
    with sh.god.scope():
        sh.services.Worldloader().load(sh.services.BaseService.default_world_path())
        age = sh.god.summons_all_of_type(star_type)[0].current_age
    samples = []
    for k in range(MAIN_SEQUENCE_SAMPLES):
        star = star_type(
            _id="main-sequence",
            mass=low * (high / low) ** (k / (MAIN_SEQUENCE_SAMPLES - 1)),
            current_age=age,
        )
        try:
            letter, subclass = star.star_class
            spectral = "{}{}".format(getattr(letter, "value", letter), subclass)
        except ValueError:
            spectral = None
        samples.append(
            {
                "mass": star.mass / constants.SOLAR_MASS,
                "temperature": star.temperature,
                "luminosity": star.luminosity / constants.SOLAR_LUMINOSITY,
                "star_class": spectral,
                "color": star.star_color[1],
                "supports_life": star.star_supports_earthlike_life,
            }
        )
    temperature = sh.utils.decorators.property_span(star_type, "temperature")
    luminosity = sh.utils.decorators.property_span(star_type, "luminosity")
    return {
        "units": {"mass": "MSol", "temperature": "K", "luminosity": "LSol"},
        "axes": {
            "temperature": _span_entry(temperature, None),
            "luminosity": _span_entry(
                (
                    luminosity[0] / constants.SOLAR_LUMINOSITY,
                    luminosity[1] / constants.SOLAR_LUMINOSITY,
                    *luminosity[2:],
                ),
                None,
            ),
        },
        "age": age / constants.EARTH_ORBITAL_PERIOD / 1e9,
        "samples": samples,
        "references": [
            dict(
                zip(
                    ("name", "mass", "temperature", "luminosity", "main_sequence"), star
                )
            )
            for star in sh.utils.references.STARS
        ],
    }
