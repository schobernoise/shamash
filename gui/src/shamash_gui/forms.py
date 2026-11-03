import dataclasses

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QFormLayout, QHBoxLayout, QLabel, QLayout, QLineEdit, QWidget

import shamash as sh

from shamash_gui.edits import shown
from shamash_gui.widgets import Gauge

VALUE_WIDTH = 80


def field_named(entity, name: str):
    return next(field for field in dataclasses.fields(entity) if field.name == name)


def displayed(entity, field) -> tuple:
    units = sh.utils.field_units(field)
    if getattr(entity, field.name) is None:
        if units is None:
            return "", None
        si_unit, export_unit = units
        return "", (sh.utils.resolve_export_unit(export_unit, entity) or si_unit).value
    dumped = sh.services.Worldloader()._dump_value(
        entity, getattr(entity, field.name), sh.utils.field_units(field)
    )
    if isinstance(dumped, dict) and "unit" in dumped and "value" in dumped:
        return shown(dumped["value"]), dumped["unit"]
    return shown(dumped), None


def displayed_span(field, entity, symbol: str | None) -> tuple | None:
    found = sh.utils.field_span(field, entity)
    if found is None:
        return None
    low, high, scale, plausible = found
    if symbol:
        unit = sh.utils.units.unit_from_symbol(symbol)
        low, high = sh.utils.units.from_si(low, unit), sh.utils.units.from_si(high, unit)
    return low, high, scale, plausible


def typed_number(text: str) -> float | None:
    try:
        return float(text.strip())
    except ValueError:
        return None


def gauged(edit, span: tuple | None) -> Gauge | None:
    if span is None:
        return None
    gauge = Gauge(*span, edit=edit)
    gauge.set_value(typed_number(edit.text()))
    edit.textChanged.connect(lambda text: gauge.set_value(typed_number(text)))
    return gauge


def slider_row(edit, span: tuple | None) -> QWidget | None:
    gauge = gauged(edit, span)
    if gauge is None:
        return None
    row = QWidget()
    layout = QHBoxLayout(row)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.addWidget(gauge, 1)
    edit.setFixedWidth(VALUE_WIDTH)
    layout.addWidget(edit)
    return row


def labelled(name: str, unit: str | None) -> str:
    return "{} ({})".format(name, unit) if unit else name


class EntityForm(QWidget):
    edited = Signal()

    def __init__(self):
        super().__init__()
        self.layout_ = QFormLayout(self)
        self.layout_.setSizeConstraint(QLayout.SizeConstraint.SetMinimumSize)
        self.entity_id = None
        self.rows = {}

    def show_entity(self, entity, only: tuple = ()) -> None:
        while self.layout_.rowCount():
            self.layout_.removeRow(0)
        self.entity_id, self.rows = entity._id, {}
        parents = {f.name for f in sh.utils.parent_fields(type(entity))}
        for field in dataclasses.fields(entity):
            value = getattr(entity, field.name)
            if field.name == "_id" or isinstance(value, (list, tuple)) or (only and field.name not in only):
                continue
            if field.name in parents:
                self.layout_.addRow(field.name, QLabel(str(value)))
                continue
            text, unit = displayed(entity, field)
            edit = QLineEdit(text, placeholderText="unset", toolTip=sh.utils.field_description(field) or "")
            edit.textEdited.connect(lambda _: self.edited.emit())
            slider = slider_row(edit, displayed_span(field, entity, unit))
            if slider:
                self.layout_.addRow(QLabel(labelled(field.name, unit)))
                self.layout_.addRow(slider)
            else:
                row = QHBoxLayout()
                row.addWidget(edit, 1)
                if unit:
                    row.addWidget(QLabel(unit))
                self.layout_.addRow(field.name, row)
            self.rows[field.name] = (edit, unit, text)

    def typed(self) -> dict:
        values = {}
        for name, (edit, unit, original) in self.rows.items():
            text = edit.text().strip()
            if text != original:
                values[name] = "{}:{}".format(text, unit) if unit and text else text
        return values
