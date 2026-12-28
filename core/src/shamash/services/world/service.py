import dataclasses
import json
from pathlib import Path

import yaml

import shamash as sh


class Worldloader:
    def __init__(self, diagnostics: bool = False) -> None:
        self.world_name = "Universe"
        self.world_description = ""
        self.diagnostics = diagnostics

    def load(self, path) -> dict:
        try:
            text = Path(path).read_text(encoding="utf-8")
        except FileNotFoundError as exc:
            raise sh.core.exceptions.WorldFileNotFoundError(str(path)) from exc
        except IsADirectoryError as exc:
            raise sh.core.exceptions.FileError(str(path), "Not a file") from exc
        except PermissionError as exc:
            raise sh.core.exceptions.FilePermissionError(str(path), "read") from exc
        except UnicodeDecodeError as exc:
            raise sh.core.exceptions.FileError(
                str(path), "Not valid UTF-8 ({})".format(exc.reason)
            ) from exc
        except OSError as exc:
            raise sh.core.exceptions.FileError(
                str(path), exc.strerror or exc.__class__.__name__
            ) from exc
        return self.loads(text)

    def loads(self, text: str) -> dict:
        if text.lstrip().startswith("{"):
            try:
                return self.load_data(json.loads(text))
            except json.JSONDecodeError as exc:
                raise sh.core.exceptions.MalformedWorldError(
                    "not parseable as JSON ({}: line {} column {})".format(
                        exc.msg, exc.lineno, exc.colno
                    ),
                    where="payload",
                ) from exc
        try:
            data = yaml.safe_load(text)
        except yaml.YAMLError as exc:
            raise sh.core.exceptions.MalformedWorldError(
                "not parseable as YAML ({})".format(exc.__class__.__name__),
                where="payload",
            ) from exc
        return self.load_data(data)

    def load_data(self, data: dict) -> dict:
        if not isinstance(data, dict) or not isinstance(data.get("world"), dict):
            raise sh.core.exceptions.MalformedWorldError(
                "expected a mapping with a 'world' key", where="payload"
            )
        world = data["world"]
        entities = world.get("entities")
        if not isinstance(entities, list):
            raise sh.core.exceptions.MalformedWorldError(
                "expected a list of entities", where="world.entities"
            )
        self.world_name = world.get("name", self.world_name)
        self.world_description = world.get("description", self.world_description)
        for index, entry in enumerate(entities):
            entity = self._build_entity(entry, "world.entities[{}]".format(index))
            sh.god.creates(entity)
        return sh.god.world

    def _build_entity(self, entry: dict, where: str = "world.entities"):
        if not isinstance(entry, dict):
            raise sh.core.exceptions.MalformedWorldError(
                "expected a mapping, got {}".format(type(entry).__name__), where=where
            )
        entry = dict(entry)
        if "type" not in entry:
            raise sh.core.exceptions.MalformedWorldError("has no 'type'", where=where)
        entity_type = entry.pop("type")
        entity_types = sh.models.ENTITY_TYPES
        if entity_type not in entity_types:
            raise sh.core.exceptions.UnknownEntityTypeError(
                entity_type, list(entity_types), where=where
            )
        cls = entity_types[entity_type]
        if "id" not in entry:
            raise sh.core.exceptions.MalformedWorldError(
                "{} has no 'id'".format(entity_type), where=where
            )
        entity_id = entry.pop("id")
        valid_fields = {f.name: f for f in dataclasses.fields(cls)}
        kwargs = {"_id": entity_id}
        for key, value in entry.items():
            if key not in valid_fields:
                sh.logger.debug(
                    "Ignoring %s.%s: not a loadable field", entity_type, key
                )
                continue
            kwargs[key] = self.resolve_value(
                value, valid_fields[key], (entity_type, entity_id, key)
            )
        missing = sh.utils.missing_required_fields(cls, set(kwargs))
        if missing:
            raise sh.core.exceptions.MissingRequiredFieldError(
                entity_type, entity_id, missing
            )
        return cls(**kwargs)

    def resolve_value(self, value, field=None, context=("", "", "")):
        units = sh.utils.field_units(field) if field is not None else None
        si_unit = units[0] if units else None

        if not (isinstance(value, dict) and "value" in value and "unit" in value):
            self._check_choice(value, field, context)
            self._check_number(value, si_unit, context)
            self._check_bounds(value, field, context)
            return self._lowercase_keys(
                self._whole(value, field, context), field, context
            )

        symbol = value["unit"]
        try:
            unit = sh.utils.units.unit_from_symbol(symbol)
        except (KeyError, TypeError, ValueError) as exc:
            raise sh.core.exceptions.InvalidUnitError(*context, symbol) from exc
        if si_unit is not None and type(unit) is not type(si_unit):
            raise sh.core.exceptions.InvalidUnitError(
                *context, symbol, expected=sh.utils.dimension_name(si_unit)
            )
        self._check_number(value["value"], si_unit, context)
        resolved = sh.utils.units.to_si(value["value"], unit)
        self._check_bounds(resolved, field, context)
        return resolved

    @staticmethod
    def _lowercase_keys(value, field, context):
        if field is None or not field.metadata.get(sh.utils.decorators.LOWERCASE_KEYS_KEY):
            return value
        for key in value:
            if not isinstance(key, str):
                raise sh.core.exceptions.MalformedWorldError(
                    (
                        "{} is not a gas: put the gas's name in quotes"
                        if key is None or isinstance(key, bool)
                        else "{} is not a gas: YAML reads a name of digits as a number, "
                        "so 0_2 with a zero becomes 2; oxygen is o_2, with the letter o"
                    ).format(key),
                    where="{1}.{2}".format(*context),
                )
        return {key.lower(): share for key, share in value.items()}

    @staticmethod
    def _whole(value, field, context):
        if field is None or field.type is not int or isinstance(value, int):
            return value
        if isinstance(value, float) and value.is_integer():
            return int(value)
        raise sh.core.exceptions.InvalidValueError(*context, value)

    @staticmethod
    def _check_choice(value, field, context) -> None:
        choices = None if field is None else sh.utils.field_choices(field)
        if choices is not None and value not in [key for key, _ in choices]:
            raise sh.core.exceptions.InvalidChoiceError(
                *context, value, [key for key, _ in choices]
            )

    @staticmethod
    def _check_number(value, si_unit, context) -> None:
        if si_unit is None or value is None:
            return
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise sh.core.exceptions.InvalidValueError(*context, value)

    @staticmethod
    def _check_bounds(value, field, context) -> None:
        if field is None or value is None:
            return
        bounds = sh.utils.field_bounds(field)
        if bounds == (None, None, None):
            return
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise sh.core.exceptions.InvalidValueError(*context, value)
        minimum, exclusive_minimum, maximum = bounds
        if (
            (minimum is not None and value < minimum)
            or (exclusive_minimum is not None and value <= exclusive_minimum)
            or (maximum is not None and value > maximum)
        ):
            raise sh.core.exceptions.ValueOutOfRangeError(*context, value, bounds)

    def to_dict(self, world: dict | None = None) -> dict:
        world = sh.god.world if world is None else world
        return {
            "world": {
                "name": self.world_name,
                "description": self.world_description,
                "entities": [self._dump_entity(entity) for entity in world.values()],
            }
        }

    def dumps(self, world: dict | None = None, fmt: str = "yaml") -> str:
        return sh.services.formats.render(self.to_dict(world), fmt)

    def export(self, path, world: dict | None = None, fmt: str = "yaml") -> None:
        sh.logger.info("Starting export")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(self.dumps(world, fmt))
        sh.logger.info("Wrote %s file to %s", fmt, path)

    def _dump_entity(self, entity) -> dict:
        entry = {"type": type(entity).__name__, "id": entity._id}
        for f in dataclasses.fields(entity):
            if f.name == "_id":
                continue
            entry[f.name] = self._dump_value(
                entity, getattr(entity, f.name), sh.utils.field_units(f)
            )
        unavailable = {}
        for name, value, error in entity.iter_computed_properties():
            if error is not None:
                if self.diagnostics:
                    unavailable[name] = "{}: {}".format(type(error).__name__, error)
                continue
            entry[name] = self._dump_value(
                entity, value, sh.utils.property_units(type(entity), name)
            )
        if unavailable:
            entry["_unavailable"] = unavailable
        return entry

    def _dump_value(self, entity, value, units):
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
