import dataclasses

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QFormLayout, QHBoxLayout, QLabel, QLayout, QLineEdit, QWidget

import shamash as sh

from shamash_gui.edits import shown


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
