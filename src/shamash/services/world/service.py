import dataclasses
import re

import yaml

import shamash as sh


def _dimension_name(unit) -> str:
    """A readable dimension label for a unit member, e.g. 'magnetic field'.

    Only used to phrase an error, so the enum's own class name is the whole
    source of truth — there is no dimension table to fall out of sync with,
    which is the same reason units are declared at their field.
    """
    name = type(unit).__name__.removesuffix("Unit")
    return re.sub(r"(?<!^)(?=[A-Z])", " ", name).lower()


class Worldloader:
    """Loads/exports a world definition YAML file (see data/default.yml)."""

    def __init__(self) -> None:
        self.world_name = "Universe"
        self.world_description = ""

    def load(self, path) -> dict:
        """Parse the YAML world file at path and spawn its entities into god.

        path: filesystem path (str or Path) to a world YAML file —
            `world.entities` is a list of dicts, each with a `type`
            (Star/Planet/Orbit/Moon) and an `id`, plus that type's own
            fields as either plain values or `{value, unit}` pairs
            (converted to SI via the unit's family). A world file only
            has to carry the fields the model marks `required`;
            everything else is either optional or computed on demand.
            Keys that aren't fields of that class are ignored — see
            _build_entity.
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
            sh.god.creates(entity)
        return sh.god.world

    def _build_entity(self, entry: dict):
        """Construct a single model instance from one `entities` list item.

        entry: a dict with a `type` key naming the model class and an
        `id` key that becomes the entity's `_id`.

        The input schema is defined by the model class, not by any
        example world file: keys matching one of the class's dataclass
        fields are used, everything else is ignored (a full export dump
        carries every computed property too, and re-loading it must
        work). Fields marked `required` in their metadata must be
        present — they're the ones an entity cannot be derived without.
        """
        entry = dict(entry)
        entity_type = entry.pop("type")
        cls = sh.models.ENTITY_TYPES[entity_type]
        entity_id = entry.pop("id")
        valid_fields = {f.name: f for f in dataclasses.fields(cls)}
        kwargs = {"_id": entity_id}
        for key, value in entry.items():
            if key not in valid_fields:
                sh.logger.debug(
                    "Ignoring %s.%s: not a loadable field", entity_type, key
                )
                continue
            kwargs[key] = self._resolve_value(
                value, valid_fields[key], (entity_type, entity_id, key)
            )
        missing = sh.utils.missing_required_fields(cls, set(kwargs))
        if missing:
            raise sh.core.exceptions.MissingRequiredFieldError(
                entity_type, entity_id, missing
            )
        return cls(**kwargs)

    def _resolve_value(self, value, field=None, context=("", "", "")):
        """Convert a `{value, unit}` dict to an SI float; pass anything else through.

        field: the dataclass field being filled, whose `si_unit` metadata says
            which dimension the value must be in. None skips the check, which
            is what a dimensionless or undeclared field gets.
        context: (entity_type, entity_id, field_name), only for phrasing errors.

        Both checks exist because the unit came from a hand-written world
        file. An unknown symbol used to escape as a bare ValueError naming
        neither the entity nor the field; and a *real* unit of the wrong
        dimension was never questioned at all, so `mass: {value: 1, unit: km}`
        loaded as 1000.0 kg and every derived value was quietly wrong. The
        enums make the second check a one-liner: one Enum class per
        dimension, so mismatched dimensions are mismatched types.
        """
        if not (isinstance(value, dict) and "value" in value and "unit" in value):
            return value
        symbol = value["unit"]
        try:
            unit = sh.utils.units.unit_from_symbol(symbol)
        except (KeyError, ValueError) as exc:
            raise sh.core.exceptions.InvalidUnitError(*context, symbol) from exc
        units = sh.utils.field_units(field) if field is not None else None
        si_unit = units[0] if units else None
        if si_unit is not None and type(unit) is not type(si_unit):
            raise sh.core.exceptions.InvalidUnitError(
                *context, symbol, expected=_dimension_name(si_unit)
            )
        return sh.utils.units.to_si(value["value"], unit)

    def dumps(self, world: dict | None = None) -> str:
        """Render world (default: god.world) as YAML, in default.yml's shape.

        The single source of the serialized form — `export` writes this to
        a file and the CLI's -p/--print writes it to stdout, so the two can
        never drift apart.

        world: dict of id -> entity (defaults to the current god.world).
        Every entity becomes one `entities` list item with ALL its
        available data: every dataclass field (regardless of default
        value) plus every currently-computable `@property` — a property
        that raises (e.g. a documented NotImplementedError stub) is just
        omitted, since it has no value to export. This is a full
        snapshot for inspection; loading it back only picks up the
        fields each dataclass accepts (see load()), so re-loading an
        exported dump works fine even though it carries more than that.
        """
        world = sh.god.world if world is None else world
        data = {
            "world": {
                "name": self.world_name,
                "description": self.world_description,
                "entities": [self._dump_entity(entity) for entity in world.values()],
            }
        }
        return yaml.safe_dump(data, sort_keys=False, allow_unicode=True)

    def export(self, path, world: dict | None = None) -> None:
        """Write the YAML from dumps() to path."""
        sh.logger.info("Starting export")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(self.dumps(world))
        sh.logger.info("Wrote YAML file to %s", path)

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
                entity, getattr(entity, f.name), sh.utils.field_units(f)
            )
        for name, value, error in entity.iter_computed_properties():
            if error is not None:
                continue
            entry[name] = self._dump_value(
                entity, value, sh.utils.property_units(type(entity), name)
            )
        return entry

    def _dump_value(self, entity, value, units):
        """Wrap a unit-bearing value as {value, unit}; pass others through.

        A None *value* exports as a bare null rather than a {value, unit}
        pair: the optional fields (a planet's core, a star's wind) are
        legitimately absent, and converting None crashed the whole export
        with a TypeError from inside the conversion table — so a world that
        simply declined to model a core could not be dumped at all.

        units: the (si_unit, export_unit) pair declared on the field or
        property, or None for values that carry no unit. An export_unit
        may be a callable of the entity, for units that depend on what
        the entity relates to rather than on its class (see
        orbit.orbital_distance_unit). Tuples become lists first (YAML
        can't represent a Python tuple), and a list value gets converted
        element-wise (e.g. main_star_tidal_forces' (min, max) pair).
        """
        value = sh.utils.helpers._to_plain(value)
        if value is None or units is None:
            return value
        si_unit, export_unit = units
        export_unit = sh.utils.resolve_export_unit(export_unit, entity) or si_unit
        if isinstance(value, list):
            converted = [
                sh.utils.units.convert(item, si_unit, export_unit) for item in value
            ]
        else:
            converted = sh.utils.units.convert(value, si_unit, export_unit)
        return {"value": converted, "unit": export_unit.value}
