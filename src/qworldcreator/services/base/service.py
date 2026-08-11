import dataclasses
from enum import Enum
from pathlib import Path
from pprint import pprint
import shutil

import yaml
from qworldcreator.utils.logger import logger

from qworldcreator.models.god import god
from qworldcreator.models.stellar.moon import Moon
from qworldcreator.models.stellar.orbit import Orbit
from qworldcreator.models.stellar.planet import Planet
from qworldcreator.models.stellar.star import Star
from qworldcreator.naturedynamics.naturedynamics.utils.units import (
    convert,
    to_si,
    unit_from_symbol,
)
from qworldcreator.utils.decorators import (
    field_units,
    property_units,
    resolve_export_unit,
)

ENTITY_TYPES = {"Star": Star, "Planet": Planet, "Orbit": Orbit, "Moon": Moon}


def _to_plain(value):
    """Reduce a value to something yaml.safe_dump can represent.

    Enum members become their value and tuples become lists, recursively —
    PyYAML's safe dumper refuses both. Covers nested shapes like
    Star.star_color's ((r, g, b), "#RRGGBB") and Star.star_class's
    (STARCLASS.G, 2.9).
    """
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, (tuple, list)):
        return [_to_plain(item) for item in value]
    return value


class QWorldloader:
    """Loads/exports a world definition YAML file (see data/default.yml)."""

    def __init__(self) -> None:
        self.world_name = "Universe"
        self.world_description = ""

    def load(self, path) -> dict:
        """Parse the YAML world file at path and spawn its entities into god.

        path: filesystem path (str or Path) to a world YAML file, shaped
            like data/default.yml — `world.entities` is a list of dicts,
            each with a `type` (Star/Planet/Orbit/Moon) and an `id`, plus
            that type's own fields as either plain values or `{value,
            unit}` pairs (converted to SI via the unit's family). Keys
            that aren't one of default.yml's defined input fields for
            that type (e.g. a computed property from a full
            QWorldloader.export dump) are ignored — see _build_entity.
        Returns the populated god.world dict.
        """
        with open(path, encoding="utf-8") as handle:
            data = yaml.safe_load(handle)
        self.world_name = data["world"].get("name", self.world_name)
        self.world_description = data["world"].get(
            "description", self.world_description
        )
        for entry in data["world"]["entities"]:
            entity = self._build_entity(entry)
            god.creates(entity)
        return god.world

    def _build_entity(self, entry: dict):
        """Construct a single model instance from one `entities` list item.

        entry: a dict with a `type` key naming the model class and an
        `id` key that becomes the entity's `_id`. Only keys matching one
        of that class's real dataclass fields (default.yml's defined
        input schema) are used; anything else — e.g. a computed
        property present in a full QWorldloader.export dump — is
        ignored rather than passed to the constructor.
        """
        entry = dict(entry)
        entity_type = entry.pop("type")
        cls = ENTITY_TYPES[entity_type]
        valid_fields = {f.name for f in dataclasses.fields(cls)}
        kwargs = {"_id": entry.pop("id")}
        for key, value in entry.items():
            if key not in valid_fields:
                logger.debug("Ignoring %s.%s: not a loadable field", entity_type, key)
                continue
            kwargs[key] = self._resolve_value(value)
        return cls(**kwargs)

    def _resolve_value(self, value):
        """Convert a `{value, unit}` dict to an SI float; pass anything else through."""
        if isinstance(value, dict) and "value" in value and "unit" in value:
            return to_si(value["value"], unit_from_symbol(value["unit"]))
        return value

    def export(self, path, world: dict | None = None) -> None:
        """Write world (default: god.world) to path in default.yml's shape.

        path: filesystem path (str or Path) to write the YAML to.
        world: dict of id -> entity (defaults to the current god.world).
        Every entity becomes one `entities` list item with ALL its
        available data: every dataclass field (regardless of default
        value) plus every currently-computable `@property` — a property
        that raises (e.g. a documented NotImplementedError stub) is just
        omitted, since it has no value to export. This is a full
        snapshot for inspection; loading it back only picks up the
        fields default.yml itself defines (see load()), so re-loading an
        exported file works fine even though it carries more than that.
        """
        logger.info("Starting export")
        world = god.world if world is None else world
        data = {
            "world": {
                "name": self.world_name,
                "description": self.world_description,
                "entities": [self._dump_entity(entity) for entity in world.values()],
            }
        }
        with open(path, "w", encoding="utf-8") as handle:
            yaml.safe_dump(data, handle, sort_keys=False, allow_unicode=True)
        logger.info("Wrote YAML file to %s", path)

    def _dump_entity(self, entity) -> dict:
        """Serialize one model instance into a full `entities` list item.

        entity: a registered god entity (Star/Planet/Orbit/Moon). Emits
        `type` (class name), `id` (from `_id`), every dataclass field
        (regardless of default), and every property that computes
        without raising (see AutoReprMixin.iter_computed_properties).

        Units come from the declaration site: field metadata for fields,
        the @PropertyMeta decorator for properties. Anything undeclared
        is a dimensionless or non-physical value and exports plain.
        """
        entry = {"type": type(entity).__name__, "id": entity._id}
        for f in dataclasses.fields(entity):
            if f.name == "_id":
                continue
            entry[f.name] = self._dump_value(
                entity, getattr(entity, f.name), field_units(f)
            )
        for name, value, error in entity.iter_computed_properties():
            if error is not None:
                continue
            entry[name] = self._dump_value(
                entity, value, property_units(type(entity), name)
            )
        return entry

    def _dump_value(self, entity, value, units):
        """Wrap a unit-bearing value as {value, unit}; pass others through.

        units: the (si_unit, export_unit) pair declared on the field or
        property, or None for values that carry no unit. An export_unit
        may be a callable of the entity, for units that depend on what
        the entity relates to rather than on its class (see
        orbit.orbital_distance_unit). Tuples become lists first (YAML
        can't represent a Python tuple), and a list value gets converted
        element-wise (e.g. main_star_tidal_forces' (min, max) pair).
        """
        value = _to_plain(value)
        if units is None:
            return value
        si_unit, export_unit = units
        export_unit = resolve_export_unit(export_unit, entity) or si_unit
        if isinstance(value, list):
            converted = [convert(item, si_unit, export_unit) for item in value]
        else:
            converted = convert(value, si_unit, export_unit)
        return {"value": converted, "unit": export_unit.value}


class BaseService:
    def run(self, export_path=None, input_path=None, initialize_path=None) -> dict:
        """Load data/default.yml into the god registry and return it."""
        if not input_path:
            # parents[2] is the package root (this file lives in
            # services/base/), where data/ sits.
            input_path = Path(__file__).resolve().parents[2] / "data" / "default.yml"
        loader = QWorldloader()
        world = loader.load(input_path)
        # TODO: Make intialize exclusive, so only base.yaml is taken
        if initialize_path:
            shutil.copy(input_path, initialize_path)
            return world
        if export_path is not None:
            loader.export(export_path)
        pprint(world, sort_dicts=False, width=60)
        return world
