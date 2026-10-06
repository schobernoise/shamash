"""Notation: the three ways a serialized world is written out.

The CLI's counterpart to shamash-server's `payload.py`. `Worldloader.to_dict` produces
the mapping and stays the single source of the serialized form; this module
only decides what that mapping *looks like* as text, and knows nothing about
what a world means.

Both the CLI and shamash-server render through here, so a YAML response and
`shamash -p` are byte-identical because they are the same function, not
because two call sites agree today.

YAML and JSON are the hierarchical renderings and round-trip: PyYAML parses
JSON, so `shamash -f json -e w.json` reloads with `-w`. CSV is the flat one
and is **one-way** — a view for a spreadsheet or a plotting script, not a
world file.
"""

from __future__ import annotations

import csv
import dataclasses
import io
import json
import math

import yaml

import shamash as sh

FORMATS = ("yaml", "json", "csv")

#: Column parity with shamash-web's matrix tab (MatrixTable.tsx buildRows).
COLUMNS = ("entity", "type", "property", "source", "value", "unit", "dimension")

#: Carried by the row itself, or expanded into rows of its own.
_HIDDEN = frozenset({"type", "id", "_unavailable"})


def render(data: dict, fmt: str = "yaml") -> str:
    """Render a serialized world mapping in one of FORMATS."""
    if fmt not in FORMATS:
        raise ValueError(f"unknown format {fmt!r}, expected one of {FORMATS}")
    return {"yaml": _yaml, "json": _json, "csv": _csv}[fmt](data)


def _yaml(data: dict) -> str:
    return yaml.safe_dump(data, sort_keys=False, allow_unicode=True)


def _json(data: dict) -> str:
    """`allow_nan=False` is an assertion, not a setting.

    `_json_safe` has just removed every non-finite, so if one survives, a
    hard failure beats a body no JSON parser will accept.
    """
    return json.dumps(_json_safe(data), ensure_ascii=False, allow_nan=False)


def _json_safe(value):
    """Replace non-finite floats with None, recursively.

    `json.dumps` writes bare `NaN` and `Infinity`, which are not JSON and
    which `JSON.parse` rejects outright — so a single unbounded property
    would hand a client a body it cannot read at all. YAML has `.nan` and
    `.inf` and round-trips them fine, which is exactly why the CLI never
    noticed. This is therefore the JSON path only, and never the loader:
    `null` is the honest rendering of "no value here" on the way out, but
    it would be a silent data change on the way in.
    """
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if isinstance(value, dict):
        return {key: _json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(item) for item in value]
    return value


def _csv(data: dict) -> str:
    """One row per scalar — the world with its hierarchy taken out.

    Only a world mapping can be rendered this way; an error body or any
    other dict is a caller bug rather than something to guess at.
    """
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
    """Flatten `to_dict`'s entities into COLUMNS-shaped rows."""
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
    """Explode a compound value into (suffixed name, scalar) pairs.

    A list indexes (`main_star_apparent_size[0]`) and a mapping keys
    (`atm_composition.o_2`), recursively, so `star_color`'s ((r,g,b), hex)
    lands as four rows. An empty list or mapping still yields one row with
    an empty value rather than disappearing from the output.
    """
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
    """(source, dimension) for a key, read off the model class.

    Neither is in `to_dict` — the serialized form carries values, not the
    metadata behind them. Reading both off the class is the same pattern
    `sh.utils.describe_entities` uses, so there is no table here to
    drift out of sync with the declarations.
    """
    if cls is None:
        return "", ""
    if key in fields:
        return "input", _dimension(sh.utils.field_units(fields[key]))
    return "computed", _dimension(sh.utils.property_units(cls, key))


def _dimension(units) -> str:
    """The dimension label of a (si_unit, export_unit) pair, or '' if none."""
    return "" if units is None else sh.utils.dimension_name(units[0])
