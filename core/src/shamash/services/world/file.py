from __future__ import annotations

import dataclasses
import math
import os
import time
from pathlib import Path

import yaml
from ruamel.yaml.util import load_yaml_guess_indent

import shamash as sh

SIGNIFICANT_DIGITS = 12
REPLACE_ATTEMPTS = 10
REPLACE_PAUSE = 0.1


class WorldFile:
    def __init__(self, path: Path) -> None:
        self.path = Path(path)
        self.text = self.path.read_text(encoding="utf-8")
        if self.text.lstrip().startswith("{"):
            raise sh.core.exceptions.FileError(
                str(self.path), "edits are written to YAML world files only"
            )
        self.lines = self.text.splitlines()
        document, _, offset = load_yaml_guess_indent(self.text)
        self.world = document["world"]
        self.entities = self.world["entities"]
        self.offset = offset or 0
        self.indent = _mapping_indent(self.lines)
        self.loader = sh.services.Worldloader()

    def sync(self, world: dict) -> int:
        in_file = {entry["id"]: index for index, entry in enumerate(self.entities)}
        if not any(entity_id in world for entity_id in in_file):
            return self._whole_list(list(world.values()))
        edits = []
        for entity_id, index in in_file.items():
            if entity_id not in world:
                edits.append((*self._entity_span(index), []))
        new = [
            entity for entity_id, entity in world.items() if entity_id not in in_file
        ]
        if new:
            surviving = [
                index for entity_id, index in in_file.items() if entity_id in world
            ]
            edits.append(self._new_entities(new, max(surviving, default=-1)))
        for entity_id, entity in world.items():
            if entity_id in in_file:
                edits += self._field_edits(in_file[entity_id], entity)
        for start, end, lines in sorted(edits, key=lambda e: e[0], reverse=True):
            self.lines[start:end] = lines
        self.text = "\n".join(self.lines) + "\n"
        return len(edits)

    def check(self) -> None:
        with sh.god.scope():
            sh.services.Worldloader().loads(self.text)

    def save(self, path: Path | None = None) -> None:
        self.check()
        target = Path(path or self.path)
        temporary = target.with_name(target.name + ".tmp")
        temporary.write_text(self.text, encoding="utf-8")
        for attempt in range(REPLACE_ATTEMPTS):
            try:
                os.replace(temporary, target)
                break
            except PermissionError:
                if attempt == REPLACE_ATTEMPTS - 1:
                    temporary.unlink(missing_ok=True)
                    raise
                time.sleep(REPLACE_PAUSE)
        sh.logger.info("Wrote %s", target)

    def _field_edits(self, index: int, entity) -> list:
        entry = self.entities[index]
        cls = type(entity)
        edits, missing = [], []
        for field in dataclasses.fields(cls):
            if field.name == "_id":
                continue
            value = getattr(entity, field.name)
            if field.name not in entry:
                if not _is_default(field, value):
                    missing.append(self._field_lines(entity, field, value, None))
                continue
            context = (cls.__name__, entity._id, field.name)
            if _same(
                self.loader.resolve_value(entry[field.name], field, context), value
            ):
                continue
            line, column = entry.lc.key(field.name)
            kept_unit = _unit_of(entry[field.name])
            first, *rest = self._field_lines(entity, field, value, kept_unit)
            new = [self.lines[line][:column] + first] + _shifted(rest, column)
            edits.append((line, self._value_end(line, column), new))
        if missing:
            _, end = self._entity_span(index, trailing=False)
            column = self.entities.lc.item(index)[1]
            edits.append(
                (end, end, [l for lines in missing for l in _shifted(lines, column)])
            )
        return edits

    def _new_entities(self, entities: list, after: int) -> tuple:
        column = self.entities.lc.item(after)[1]
        _, end = self._entity_span(after, trailing=False)
        separated = (
            len(self.entities) > 1
            and not self.lines[self.entities.lc.item(1)[0] - 1].strip()
        )
        lines = []
        for entity in entities:
            lines += ([""] if separated else []) + self._entity_lines(entity, column)
        return (end, end, lines)

    def _whole_list(self, entities: list) -> int:
        line, column = self.world.lc.key("entities")
        end = self._block_end(line, column)
        while end > line + 1 and not _content(self.lines[end - 1]):
            end -= 1
        pad = " " * column
        if not entities:
            self.lines[line:end] = [pad + "entities: []"]
        else:
            self.lines[line:end] = [pad + "entities:"] + [
                text
                for number, entity in enumerate(entities)
                for text in ([""] if number else [])
                + self._entity_lines(entity, column + 4)
            ]
        self.text = "\n".join(self.lines) + "\n"
        return 1

    def _entity_lines(self, entity, column: int) -> list:
        block = [
            "type: {}".format(type(entity).__name__),
            "id: {}".format(_scalar(entity._id)),
        ]
        for field in dataclasses.fields(entity):
            value = getattr(entity, field.name)
            if field.name != "_id" and not _is_default(field, value):
                block += self._field_lines(entity, field, value, None)
        shifted = _shifted(block, column)
        shifted[0] = " " * (column - 2) + "- " + shifted[0][column:]
        return shifted

    def _field_lines(self, entity, field, value, kept_unit) -> list:
        units = sh.utils.field_units(field)
        if (
            units is not None
            and value is not None
            and not isinstance(value, (list, dict))
        ):
            si_unit, export_unit = units
            unit = (
                sh.utils.units.unit_from_symbol(kept_unit)
                if kept_unit
                else sh.utils.resolve_export_unit(export_unit, entity) or si_unit
            )
            number = sh.utils.units.convert(value, si_unit, unit)
            pad = " " * self.indent
            return [
                "{}:".format(field.name),
                "{}value: {}".format(pad, _scalar(number)),
                "{}unit: {}".format(pad, _scalar(unit.value)),
            ]
        plain = sh.utils.helpers._to_plain(value)
        if isinstance(plain, list) and plain:
            dash = " " * self.offset
            return ["{}:".format(field.name)] + [
                "{}- {}".format(dash, _scalar(v)) for v in plain
            ]
        if isinstance(plain, dict) and plain:
            pad = " " * self.indent
            return ["{}:".format(field.name)] + [
                "{}{}: {}".format(pad, k, _scalar(v)) for k, v in plain.items()
            ]
        return ["{}: {}".format(field.name, _scalar(plain))]

    def _entity_span(self, index: int, trailing: bool = True) -> tuple:
        line, column = self.entities.lc.item(index)
        end = self._block_end(line, column - 2)
        if not trailing:
            while end > line + 1 and not _content(self.lines[end - 1]):
                end -= 1
        return line, end

    def _value_end(self, line: int, column: int) -> int:
        end = self._block_end(line, column)
        while end > line + 1 and not _content(self.lines[end - 1]):
            end -= 1
        return end

    def _block_end(self, line: int, column: int) -> int:
        for number in range(line + 1, len(self.lines)):
            text = self.lines[number]
            if _content(text) and len(text) - len(text.lstrip(" ")) <= column:
                return number
        return len(self.lines)


def _content(text: str) -> bool:
    stripped = text.strip()
    return bool(stripped) and not stripped.startswith("#")


def _mapping_indent(lines: list) -> int:
    for text in lines[1:]:
        stripped = text.lstrip(" ")
        if _content(text) and not stripped.startswith("-"):
            return len(text) - len(stripped)
    return 2


def _shifted(lines: list, column: int) -> list:
    return [" " * column + text for text in lines]


def _unit_of(raw):
    if isinstance(raw, dict) and "unit" in raw:
        return raw["unit"]
    return None


def _is_default(field, value) -> bool:
    if field.default is not dataclasses.MISSING:
        return _same(field.default, value)
    if field.default_factory is not dataclasses.MISSING:
        return _same(field.default_factory(), value)
    return False


def _same(a, b) -> bool:
    if isinstance(a, float) and isinstance(b, (int, float)) and not isinstance(b, bool):
        return math.isclose(a, b, rel_tol=1e-9, abs_tol=0.0)
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        return len(a) == len(b) and all(_same(x, y) for x, y in zip(a, b))
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(_same(a[k], b[k]) for k in a)
    return a == b


def _scalar(value) -> str:
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        text = repr(float("{:.{}g}".format(value, SIGNIFICANT_DIGITS)))
        mantissa, e, exponent = text.partition("e")
        if e and "." not in mantissa:
            text = "{}.0e{}".format(mantissa, exponent)
        return text
    dumped = yaml.safe_dump(value, width=float("inf"), allow_unicode=True)
    return dumped.removesuffix("\n...\n").rstrip("\n")
