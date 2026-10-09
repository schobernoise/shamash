from __future__ import annotations

import csv
import dataclasses
import io
import json
import math

import yaml

import shamash as sh

FORMATS = ("yaml", "json", "csv")

COLUMNS = ("entity", "type", "property", "source", "value", "unit", "dimension")

_HIDDEN = frozenset({"type", "id", "_unavailable"})


def render(data: dict, fmt: str = "yaml") -> str:
    if fmt not in FORMATS:
        raise ValueError(f"unknown format {fmt!r}, expected one of {FORMATS}")
    return {"yaml": _yaml, "json": _json, "csv": _csv}[fmt](data)


def _yaml(data: dict) -> str:
    return yaml.safe_dump(data, sort_keys=False, allow_unicode=True)


def _json(data: dict) -> str:
    return json.dumps(_json_safe(data), ensure_ascii=False, allow_nan=False)


def _json_safe(value):
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if isinstance(value, dict):
        return {key: _json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(item) for item in value]
    return value


def _csv(data: dict) -> str:
    try:
        entities = data["world"]["entities"]
    except (KeyError, TypeError):
        raise ValueError(
            "CSV needs a world mapping, got keys {}".format(sorted(data))
        ) from None
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(COLUMNS)
    writer.writerows(_rows(entities))
    return out.getvalue()


def _rows(entities):
    for entry in entities:
        cls = sh.models.ENTITY_TYPES.get(entry["type"])
        fields = {f.name: f for f in dataclasses.fields(cls)} if cls else {}
        for key, value in entry.items():
            if key in _HIDDEN:
                continue
            source, dimension = _annotate(cls, fields, key)
            unit = ""
            if isinstance(value, dict) and "unit" in value:
                unit, value = value["unit"], value["value"]
            for name, scalar in _scalars(key, value):
                yield entry["id"], entry["type"], name, source, scalar, unit, dimension
        for key, reason in entry.get("_unavailable", {}).items():
            _, dimension = _annotate(cls, fields, key)
            yield entry["id"], entry["type"], key, "unavailable", reason, "", dimension


def _scalars(name, value):
    if isinstance(value, dict):
        items = [(f"{name}.{key}", item) for key, item in value.items()]
    elif isinstance(value, list):
        items = [(f"{name}[{index}]", item) for index, item in enumerate(value)]
    else:
        yield name, value
        return
    if not items:
        yield name, ""
    for item_name, item in items:
        yield from _scalars(item_name, item)


def _annotate(cls, fields, key):
    if cls is None:
        return "", ""
    if key in fields:
        return "input", _dimension(sh.utils.field_units(fields[key]))
    return "computed", _dimension(sh.utils.property_units(cls, key))


def _dimension(units) -> str:
    return "" if units is None else sh.utils.dimension_name(units[0])
