import dataclasses
from types import SimpleNamespace

from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

import shamash as sh

from shamash_gui import edits
from shamash_gui.edits import EDIT_ERRORS
from shamash_gui.widgets import back_button, refill

NO_PARENT = "(none)"
MAPPING_FORMAT = "Type it as name=number pairs, separated by commas."
MAPPING_EXAMPLE = "o_2=20.95, co_2=0.04"


def parent_choices(type_name: str, listing: list) -> list:
    cls = sh.models.ENTITY_TYPES[type_name]
    legal = {
        legal_type
        for field in sh.utils.parent_fields(cls)
        if "Orbit" not in sh.services.legal_parent_types(field)
        for legal_type in sh.services.legal_parent_types(field)
    }
    return [entity_id for entity_id, t in listing if t in legal] if legal else [NO_PARENT]


def child_type(parent_id: str, listing: list) -> str | None:
    fits = [name for name in sh.models.ENTITY_TYPES if parent_id in parent_choices(name, listing)]
    return next((name for name in fits if name != "Orbit"), fits[0] if fits else None)


def asked_field(type_name: str, name: str):
    for cls in (sh.models.ENTITY_TYPES[type_name], sh.models.Orbit):
        for field in dataclasses.fields(cls):
            if field.name == name:
                return cls, field
    return None, None


def export_symbol(cls, field, parent):
    units = sh.utils.field_units(field)
    if units is None:
        return None
    si_unit, export_unit = units
    if callable(export_unit):
        stand_in = SimpleNamespace(**{f.name: parent for f in sh.utils.parent_fields(cls)})
        export_unit = export_unit(stand_in)
    return (export_unit or si_unit).value


def in_export_units(ask, type_name: str, parent):
    def ask_converted(questions: list) -> dict:
        symbols, shown = {}, []
        for question in questions:
            cls, field = (None, None) if question.get("options") else asked_field(type_name, question["name"])
            if field is None:
                shown.append(question)
                continue
            symbol = export_symbol(cls, field, parent)
            symbols[question["name"]] = symbol
            label = "{} {}".format(cls.__name__, field.name) + (" ({})".format(symbol) if symbol else "")
            hint = sh.utils.field_description(field)
            typed = {"hint": hint}
            if field.type is dict:
                typed = {"hint": "{} {}".format(MAPPING_FORMAT, hint), "placeholder": MAPPING_EXAMPLE}
            shown.append(dict(question, question=label, **typed))
        answers = ask(shown)
        return {
            name: "{}:{}".format(text, symbols[name]) if symbols.get(name) and text.strip() and ":" not in text else text
            for name, text in answers.items()
        }

    return ask_converted


def dialog_ask(owner: QWidget):
    def ask(questions: list) -> dict:
        dialog = QDialog(owner, windowTitle="shamash needs to know")
        form = QFormLayout(dialog)
        inputs = {}
        for question in questions:
            if question.get("options"):
                widget = QComboBox()
                for value, label in question["options"].items():
                    widget.addItem(label, value)
            else:
                widget = QLineEdit(
                    "" if question.get("default") is None else str(question["default"]),
                    placeholderText=question.get("placeholder", ""),
                )
            form.addRow(QLabel(question["question"], wordWrap=True))
            if question.get("hint"):
                form.addRow(QLabel(question["hint"], wordWrap=True, objectName="caveat"))
            form.addRow(widget)
            inputs[question["name"]] = widget
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        form.addRow(buttons)
        width = owner.window().width()
        dialog.setFixedSize(width, form.totalHeightForWidth(width))
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return sh.services.refuse_to_ask(questions)
        return {
            name: widget.currentData() if isinstance(widget, QComboBox) else widget.text()
            for name, widget in inputs.items()
        }

    return ask


class AddPage(QWidget):
    def __init__(self, main):
        super().__init__()
        self.main = main
        self.listing = []
        self.ask = dialog_ask(self)
        self.notice = QLabel(wordWrap=True)
        self.entity_type = QComboBox()
        self.entity_type.addItems(list(sh.models.ENTITY_TYPES))
        self.entity_type.currentTextChanged.connect(lambda _: self.show_parents())
        self.parent = QComboBox()
        self.entity_id = QLineEdit(placeholderText="id (default: the next free <type>_<n>)")
        self.create_button = QPushButton("create", clicked=self.create)
        layout = QVBoxLayout(self)
        layout.addWidget(back_button(main, "objects"))
        layout.addWidget(QLabel("Object Manager: add object", objectName="heading"))
        layout.addWidget(self.notice)
        for label, widget in (("type", self.entity_type), ("on", self.parent), ("id", self.entity_id)):
            layout.addWidget(QLabel(label))
            layout.addWidget(widget)
        layout.addWidget(QLabel("Required fields and choices are asked next.", wordWrap=True))
        layout.addWidget(self.create_button)
        layout.addStretch()

    def show_project(self, project) -> None:
        editable = project.editable
        self.notice.setText(edits.notice(project))
        self.create_button.setEnabled(editable and not self.main.busy)
        self.listing = edits.entities(project.world) if editable else []
        self.show_parents()

    def show_parents(self) -> None:
        refill(self.parent, parent_choices(self.entity_type.currentText(), self.listing))

    def preset(self, parent: str) -> bool:
        entity_type = child_type(parent, self.listing)
        if entity_type is None:
            return False
        self.entity_type.setCurrentText(entity_type)
        self.show_parents()
        self.parent.setCurrentText(parent)
        return True

    def create(self) -> None:
        parent = self.parent.currentText()
        parent = None if parent in ("", NO_PARENT) else parent
        entity_type = self.entity_type.currentText()
        ask = in_export_units(self.ask, entity_type, parent)
        created = []

        def change(service) -> None:
            created.append(
                sh.services.CreateService(ask=ask).create(
                    entity_type,
                    parent,
                    values={},
                    entity_id=self.entity_id.text().strip() or None,
                )
            )

        try:
            edits.save(self.main.project.world, change)
        except EDIT_ERRORS as error:
            sh.logger.error("%s", error)
            return
        self.entity_id.clear()
        self.main.pages["objects"].select(created[0]._id)
        self.main.show_page("objects")
        self.main.world_edited()
