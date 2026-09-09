import dataclasses
import json
from pathlib import Path

import yaml

import shamash as sh


class Worldloader:
    """Loads/exports a world definition YAML file (see data/default.yml)."""

    def __init__(self, diagnostics: bool = False) -> None:
        """diagnostics: report the properties that could not be computed.

        A property that raises is omitted from the dump — which is right
        for a file (a NotImplementedError stub is not data), but over HTTP
        it means a parseable-but-wrong world comes back 200 with fields
        quietly absent, and nothing says which or why. With this on, each
        entity also carries `_unavailable`, mapping the property name to
        the error it raised.

        Off by default, so `dumps()` stays byte-identical and the
        `-p`/`-e` invariant holds; the API turns it on per request.
        """
        self.world_name = "Universe"
        self.world_description = ""
        self.diagnostics = diagnostics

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

        The filesystem is the only thing this adds over `loads`: reading a
        world from a request body, a test or a notebook goes through
        `loads`/`load_data` and never touches a path.
        """
        try:
            text = Path(path).read_text(encoding="utf-8")
        except FileNotFoundError as exc:
            raise sh.core.exceptions.WorldFileNotFoundError(str(path)) from exc
        except IsADirectoryError as exc:
            # Not "not found" — the path exists and is simply the wrong kind
            # of thing, which is a different mistake to make.
            raise sh.core.exceptions.FileError(str(path), "Not a file") from exc
        except PermissionError as exc:
            raise sh.core.exceptions.FilePermissionError(str(path), "read") from exc
        except UnicodeDecodeError as exc:
            # Not an OSError -- the file was read fine and simply isn't text
            # in the encoding every world file is written in.
            raise sh.core.exceptions.FileError(
                str(path), "Not valid UTF-8 ({})".format(exc.reason)
            ) from exc
        except OSError as exc:
            # ENOTDIR, ELOOP, ENAMETOOLONG, an I/O error mid-read. Rare, but
            # the three named above are not the whole of what a path can do,
            # and an unclassified one reaches an HTTP caller as a bare 500.
            raise sh.core.exceptions.FileError(
                str(path), exc.strerror or exc.__class__.__name__
            ) from exc
        return self.loads(text)

    def loads(self, text: str) -> dict:
        """Parse a world *string* — YAML, or JSON when it looks like JSON.

        The text counterpart of `load`, and the seam an HTTP handler uses:
        a request body is text that never became a file.

        JSON is not merely handed to the YAML parser, even though it nearly
        is YAML: PyYAML follows YAML 1.1, where an exponent needs a dot as
        well as a sign, so `json.dumps` writing `5e-05` comes back as the
        *string* `'5e-05'` and dies much later as a type error about a field
        nobody edited. `shamash -f json -e` produces exactly that, so a world
        this app wrote could not be read back. A root-level `{` means JSON
        here; no hand-written world file starts with one.
        """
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
        """Spawn a world from an already-parsed mapping. The real entry point.

        data: `{"world": {"name": ..., "description": ..., "entities": [...]}}`.
            JSON and YAML both arrive here as the same dict, which is what
            keeps them two renderings of one thing rather than two codecs.

        Every structural failure below used to be a bare `KeyError` or
        `TypeError` from somewhere inside the loop, naming nothing the
        caller could act on. They are the caller's payload being wrong, so
        they raise `MalformedWorldError` with the position in the payload.

        Returns the populated god.world dict — the *active* world, so
        calling this inside `god.scope()` populates that scope alone.
        """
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
        """Construct a single model instance from one `entities` list item.

        entry: a dict with a `type` key naming the model class and an
        `id` key that becomes the entity's `_id`.
        where: the entry's position in the payload, for error messages —
        an entry missing its `id` can be named no other way.

        The input schema is defined by the model class, not by any
        example world file: keys matching one of the class's dataclass
        fields are used, everything else is ignored (a full export dump
        carries every computed property too, and re-loading it must
        work). Fields marked `required` in their metadata must be
        present — they're the ones an entity cannot be derived without.
        """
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
        """Convert a `{value, unit}` dict to an SI float; pass anything else through.

        Public because it is the one account of how an input value becomes a
        stored one: `CreateService` puts `--set mass=1.0:MSol` through it so
        a value typed at the CLI is checked exactly as the same value written
        in a world file, down to the error class.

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
        units = sh.utils.field_units(field) if field is not None else None
        si_unit = units[0] if units else None

        if not (isinstance(value, dict) and "value" in value and "unit" in value):
            self._check_number(value, si_unit, context)
            return value

        symbol = value["unit"]
        try:
            unit = sh.utils.units.unit_from_symbol(symbol)
        except (KeyError, TypeError, ValueError) as exc:
            # TypeError included because the symbol arrives from a JSON or
            # YAML body and need not be hashable at all: `unit: [kg]` raised
            # "unhashable type" out of the symbol index and escaped as a 500,
            # while the sibling `unit: 5` was correctly a 422.
            raise sh.core.exceptions.InvalidUnitError(*context, symbol) from exc
        if si_unit is not None and type(unit) is not type(si_unit):
            raise sh.core.exceptions.InvalidUnitError(
                *context, symbol, expected=sh.utils.dimension_name(si_unit)
            )
        self._check_number(value["value"], si_unit, context)
        return sh.utils.units.to_si(value["value"], unit)

    @staticmethod
    def _check_number(value, si_unit, context) -> None:
        """Reject a non-number in a field that declares a unit.

        Only dimensional fields are checked, because they are the ones whose
        value is arithmetic: a declared `si_unit` is the loader's own record
        that this field holds a quantity. Dimensionless fields carry names,
        ids, booleans and colours, and have no business being numbers.

        None passes: the optional fields (a planet's core, a star's wind)
        are legitimately absent, and `_dump_value` already exports them as
        a bare null. bool is rejected despite being an int subclass --
        `mass: true` is a mistake in any world.

        Both arrival shapes reach here, the bare value and the `value` of a
        `{value, unit}` pair, because the trap this exists for -- YAML 1.1
        reading `1.26e9` as a string -- has already been hit in the bare
        form, in this project's own seed world.
        """
        if si_unit is None or value is None:
            return
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise sh.core.exceptions.InvalidValueError(*context, value)

    def to_dict(self, world: dict | None = None) -> dict:
        """The serialized world as a plain dict, in default.yml's shape.

        The single source of the serialized form, and the mirror of
        `load_data`: `dumps` renders this as YAML and an HTTP handler
        renders the same dict as JSON, so the two can never describe
        different worlds. `_to_plain` has already normalised Enums and
        tuples for YAML's safe dumper, which is exactly what JSON needs
        too — no second serializer is required.

        world: dict of id -> entity (defaults to the current god.world).
        Every entity becomes one `entities` list item with ALL its
        available data: every dataclass field (regardless of default
        value) plus every currently-computable `@property` — a property
        that raises (e.g. a documented NotImplementedError stub) is just
        omitted, since it has no value to export. This is a full
        snapshot for inspection; loading it back only picks up the
        fields each dataclass accepts (see load()), so re-loading an
        exported dump works fine even though it carries more than that.

        Call it in the same `god.scope()` that loaded the world: an
        entity's export unit may resolve through `god.summons()` (see
        `orbit.orbital_distance_unit`), and that lookup is outside
        `_dump_entity`'s per-property guard.
        """
        world = sh.god.world if world is None else world
        return {
            "world": {
                "name": self.world_name,
                "description": self.world_description,
                "entities": [self._dump_entity(entity) for entity in world.values()],
            }
        }

    def dumps(self, world: dict | None = None, fmt: str = "yaml") -> str:
        """Render `to_dict` as text — `export` writes it to a file, -p to stdout.

        The notation itself lives in `sh.services.formats`, which the HTTP
        layer renders through as well, so `shamash -p` and a response of the
        matching type are byte-identical by construction rather than by two
        call sites agreeing today and drifting tomorrow.
        """
        return sh.services.formats.render(self.to_dict(world), fmt)

    def export(self, path, world: dict | None = None, fmt: str = "yaml") -> None:
        """Write the text from dumps() to path."""
        sh.logger.info("Starting export")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(self.dumps(world, fmt))
        sh.logger.info("Wrote %s file to %s", fmt, path)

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
