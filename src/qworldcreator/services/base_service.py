import dataclasses
from pathlib import Path
from pprint import pprint

import yaml
from qworldcreator.utils.logger import logger

from qworldcreator.models.god import god
from qworldcreator.models.stellar.moon import Moon
from qworldcreator.models.stellar.orbit import Orbit
from qworldcreator.models.stellar.planet import Planet
from qworldcreator.models.stellar.star import Star
from qworldcreator.utils.units import si_to_world_unit, world_unit_to_si

ENTITY_TYPES = {"Star": Star, "Planet": Planet, "Orbit": Orbit, "Moon": Moon}

# Preferred export unit per (entity type, field/property name) — matches
# data/default.yml's own convention of astronomy-scale units rather than
# raw SI. Anything not listed here (and not in COMMON_EXPORT_UNITS below)
# is exported as a plain, unit-less value — genuinely dimensionless
# quantities like albedo_bond, greenhouse_effect, eccentricity, and id
# references.
EXPORT_UNITS = {
    "Star": {"mass": "MSol", "radius": "RSol", "current_age": "Gyr"},
    "Planet": {
        "mass": "MEarth",
        "density": "kg/m³",
        "height_observer": "m",
        "rotation_period": "h",
        "subsolar_longitude": "deg",
    },
    "Moon": {"mass": "MMoon", "density": "kg/m³"},
    "Orbit": {"inclination": "deg", "longitude_of_periapsis": "deg"},
}

# Export units for fields shared across entity types (inherited from
# Physical/Object) rather than declared per-class above. `position` is
# deliberately not here — it's a 3-vector, not a scalar, and always
# empty today, so wrapping it isn't worth the added complexity yet.
COMMON_EXPORT_UNITS = {"hill_radius": "m"}

# Export units for computed @property values. Each one is only listed
# here once verified to actually be stored/returned in the labeled unit
# (or something si_to_world_unit can convert from) — see CLAUDE.md for
# why that check matters (Star.max_age used to silently return years
# while claiming seconds). `radius`/`perihelion_distance`/
# `aphelion_distance` aren't here — they're handled per-entity in
# _unit_for instead, since their natural display unit depends on which
# entity/orbit they belong to (REarth vs RMoon; ASol vs km).
COMPUTED_UNITS = {
    "max_age": "Gyr",
    "density": "kg/m³",
    "magnitude": "mag",
    "absolute_magnitude": "mag",
    "habitable_zone": "ASol",
    "temperature": "K",
    "luminosity": "W",
    "_reflected_luminosity": "W",
    "gravity": "m/s²",
    "surface_gravity": "m/s²",
    "escape_velocity": "m/s",
    "v_periapsis": "m/s",
    "v_apoapsis": "m/s",
    "orbital_period": "s",
    "main_planet_tidal_period": "s",
    "inner_moon_zone": "m",
    "outer_moon_zone": "m",
    "main_planet_tidal_range": "m",
    "tidal_force": "m/s²/m",
    "main_star_tidal_forces": "m/s²/m",
    "main_planet_tidal_forces": "m/s²/m",
    "max_total_tidal_forces": "m/s²/m",
    "brightness": "W/m²",
    "main_star_apparent_brightness": "W/m²",
    "main_star_apparent_size": "deg",
    "longitude_of_apoapsis": "deg",
}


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
            unit}` pairs (converted to SI via world_unit_to_si). Keys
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
            return world_unit_to_si(value["value"], value["unit"])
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
        """
        entry = {"type": type(entity).__name__, "id": entity._id}
        for f in dataclasses.fields(entity):
            if f.name == "_id":
                continue
            entry[f.name] = self._dump_value(entity, f.name, getattr(entity, f.name))
        for name, value, error in entity.iter_computed_properties():
            if error is not None:
                continue
            entry[name] = self._dump_value(entity, name, value)
        return entry

    def _unit_for(self, entity, name: str) -> str | None:
        """Pick the export unit for a field/property, or None for a plain value.

        Matches data/default.yml's own convention (EXPORT_UNITS, falling
        back to COMMON_EXPORT_UNITS for fields shared across entity
        types, then COMPUTED_UNITS for computed @property values), with
        three entity-dependent special cases whose natural display unit
        isn't a fixed per-name mapping:
        - Orbit.semi_major_axis/perihelion_distance/aphelion_distance:
          ASol for a star-centered orbit, km otherwise (e.g. a moon's
          orbit around a planet) — exactly how default.yml itself
          already picks units for the two orbits it defines.
        - Planet.radius/Moon.radius (a computed property, unlike Star's
          raw `radius` field, already covered by EXPORT_UNITS): REarth
          or RMoon respectively, mirroring Star's RSol.
        """
        if isinstance(entity, Orbit) and name in (
            "semi_major_axis",
            "perihelion_distance",
            "aphelion_distance",
        ):
            parent = god.summons(entity.parent_celestial_object)
            return "ASol" if isinstance(parent, Star) else "km"
        if name == "radius":
            if isinstance(entity, Planet):
                return "REarth"
            if isinstance(entity, Moon):
                return "RMoon"
        type_units = EXPORT_UNITS.get(type(entity).__name__, {})
        if name in type_units:
            return type_units[name]
        if name in COMMON_EXPORT_UNITS:
            return COMMON_EXPORT_UNITS[name]
        return COMPUTED_UNITS.get(name)

    def _dump_value(self, entity, name: str, value):
        """Wrap a unit-bearing field/property as {value, unit}; pass others through.

        entity/name: passed to _unit_for to pick the export unit, if any.
        Tuples become lists first (YAML can't represent a Python tuple);
        a list value gets the unit conversion applied element-wise
        (e.g. main_star_tidal_forces' (min, max) pair).
        """
        if isinstance(value, tuple):
            value = list(value)
        unit = self._unit_for(entity, name)
        if unit is None:
            return value
        if isinstance(value, list):
            return {"value": [si_to_world_unit(v, unit) for v in value], "unit": unit}
        return {"value": si_to_world_unit(value, unit), "unit": unit}


class BaseService:
    def run(self, export_path=None) -> dict:
        """Load data/default.yml into the god registry and return it.

        export_path: optional filesystem path (str or Path) — if given,
            the loaded world is also written there via QWorldloader.export
            (e.g. from the CLI's -e/--export flag).
        The default.yml path is resolved relative to this package's own
        location (not the current working directory), so `make run`
        behaves the same regardless of where it's invoked from.
        """
        data_path = Path(__file__).resolve().parent.parent / "data" / "default.yml"
        loader = QWorldloader()
        world = loader.load(data_path)
        if export_path is not None:
            loader.export(export_path)
        pprint(world, sort_dicts=False, width=60)
        return world
