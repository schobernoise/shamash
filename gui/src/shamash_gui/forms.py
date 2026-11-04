import dataclasses
import random

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QFormLayout, QHBoxLayout, QLabel, QLayout, QLineEdit, QPushButton, QWidget

import shamash as sh
from shamash.cli import number

from shamash_gui import info
from shamash_gui.edits import shown
from shamash_gui.widgets import Dial, Gauge, Toggle, drawn_areas, show_areas

VALUE_WIDTH = 80
ANGLE_UNITS = ("deg", "°")
SEED_RANGE = 1_000_000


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


def gauged(edit, span: tuple | None, whole: bool = False) -> Gauge | None:
    if span is None:
        return None
    gauge = Gauge(*span, edit=edit, whole=whole)
    gauge.set_value(typed_number(edit.text()))
    edit.textChanged.connect(lambda text: gauge.set_value(typed_number(text)))
    return gauge


def slider_row(edit, span: tuple | None, whole: bool = False) -> QWidget | None:
    gauge = gauged(edit, span, whole)
    if gauge is None:
        return None
    row = QWidget()
    layout = QHBoxLayout(row)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.addWidget(gauge, 1)
    edit.setFixedWidth(VALUE_WIDTH)
    layout.addWidget(edit)
    return row


def typed_into(edit, text: str) -> None:
    edit.setText(text)
    edit.textEdited.emit(text)


def row_of(*widgets) -> QWidget:
    row = QWidget()
    layout = QHBoxLayout(row)
    layout.setContentsMargins(0, 0, 0, 0)
    for widget in widgets:
        layout.addWidget(widget) if widget is not None else layout.addStretch()
    return row


def choice_row(edit, choices: tuple) -> QWidget:
    toggle = Toggle()
    for value, label in choices:
        toggle.addItem(label, value)
    toggle.setCurrentIndex(toggle.findData(edit.text()))
    toggle.changed.connect(lambda: typed_into(edit, str(toggle.currentData())))
    edit.hide()
    return row_of(toggle, edit)


def dial_row(edit, span: tuple) -> QWidget:
    dial = Dial(span[0], span[1], edit)
    dial.set_value(typed_number(edit.text()))
    edit.textChanged.connect(lambda text: dial.set_value(typed_number(text)))
    edit.setFixedWidth(VALUE_WIDTH)
    return row_of(dial, None, edit)


def seed_row(edit) -> QWidget:
    def stepped(change: int) -> None:
        typed_into(edit, str(int(typed_number(edit.text()) or 0) + change))

    return row_of(
        edit,
        QPushButton("-", objectName="nudge", clicked=lambda: stepped(-1)),
        QPushButton("+", objectName="nudge", clicked=lambda: stepped(1)),
        QPushButton("new", clicked=lambda: typed_into(edit, str(random.randrange(SEED_RANGE)))),
    )


def control(edit, field, span: tuple | None, unit: str | None, whole: bool = False) -> QWidget | None:
    choices = sh.utils.field_choices(field) if field is not None else None
    if choices:
        return choice_row(edit, choices)
    if field is not None and field.name == "seed":
        return seed_row(edit)
    if span is not None and unit in ANGLE_UNITS and not span[3]:
        return dial_row(edit, span)
    return slider_row(edit, span, whole)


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
            edit = QLineEdit(text, placeholderText="unset")
            edit.textEdited.connect(lambda _: self.edited.emit())
            span = displayed_span(field, entity, unit)
            slider = control(edit, field, span, unit)
            info.attach(edit, info.of_field(type(entity), entity._id, field, unit, span))
            if slider:
                info.attach(slider, edit.property(info.PROPERTY))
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


class SettingsForm(QWidget):
    def __init__(self, section: str):
        super().__init__()
        self.section = section
        self.defaults = sh.services.cartography.PLACEMENTS[section]
        self.fields = {key: sh.services.cartography.setting_field(section, key) for key in self.defaults}
        self.choices = {}
        for key, field in self.fields.items():
            options = sh.utils.field_choices(field)
            if options:
                self.choices[key] = Toggle()
                for value, label in options:
                    self.choices[key].addItem(label, value)
        self.edits = {key: QLineEdit() for key in self.defaults if key != "area" and key not in self.choices}
        self.area = Toggle() if "area" in self.defaults else None
        self.areas = None
        self.carriers = {}
        self.save_button = QPushButton("save {} settings".format(section), clicked=self.save)
        self.directory, self.body_id, self.current = None, None, None
        layout = QFormLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSizeConstraint(QLayout.SizeConstraint.SetMinimumSize)
        for key, edit in self.edits.items():
            field = self.fields[key]
            unit = sh.utils.field_stored_unit(field)
            row = control(edit, field, sh.utils.field_span(field), unit, whole=isinstance(self.defaults[key], int))
            label = QLabel(labelled(key, unit))
            if row is None:
                layout.addRow(label, edit)
                self.carriers[key] = [label, edit]
                continue
            layout.addRow(label)
            layout.addRow(row)
            self.carriers[key] = [label, edit, row]
        for key, combo in self.choices.items():
            label = QLabel(key)
            layout.addRow(label, combo)
            self.carriers[key] = [label, combo]
        if self.area is not None:
            label = QLabel("area")
            layout.addRow(label, self.area)
            self.carriers["area"] = [label, self.area]
        layout.addRow(self.save_button)
        self.describe(None)

    def describe(self, body_id: str | None) -> None:
        for key, widgets in self.carriers.items():
            carried = info.of_setting(self.section, key, body_id)
            for widget in widgets:
                info.attach(widget, carried)

    def show_settings(self, project, body_id: str) -> None:
        entry = project.manifest["bodies"].get(body_id, {}) if project.is_project else {}
        values = sh.services.cartography.placement(entry, self.section, self.defaults)
        areas = drawn_areas(project.directory, body_id) if self.area is not None else None
        if (project.directory, body_id, values, areas) == (self.directory, self.body_id, self.current, self.areas):
            return
        if body_id != self.body_id:
            self.describe(body_id)
        self.directory, self.body_id, self.current, self.areas = project.directory, body_id, values, areas
        for key, edit in self.edits.items():
            edit.setText(shown(values[key]))
        for key, combo in self.choices.items():
            combo.setCurrentIndex(combo.findData(int(values[key])))
        if self.area is not None:
            show_areas(self.area, areas, int(values["area"]))

    def save(self) -> None:
        if self.commit() == {}:
            sh.logger.info("%s settings unchanged", self.section)

    def commit(self) -> dict | None:
        try:
            typed = {key: number(edit.text()) for key, edit in self.edits.items()}
            typed.update({key: combo.currentData() for key, combo in self.choices.items()})
            if self.area is not None:
                typed["area"] = self.area.currentData()
            changed = {key: value for key, value in typed.items() if value != self.current[key]}
            if changed:
                sh.services.cartography.set_body_settings(self.directory, self.body_id, self.section, changed)
            return changed
        except (ValueError, sh.core.exceptions.MapProjectError) as error:
            sh.logger.error("%s", error)
            return None
