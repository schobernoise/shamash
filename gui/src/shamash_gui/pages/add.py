import dataclasses
from types import SimpleNamespace

from PySide6.QtWidgets import (
    QComboBox,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

import shamash as sh

from shamash_gui import edits, info
from shamash_gui.edits import EDIT_ERRORS
from shamash_gui.forms import control, displayed_span
from shamash_gui.widgets import Toggle, back_button, refill, scrolled

NO_PARENT = "(none)"
MAPPING_FORMAT = "Type it as name=number pairs, separated by commas."
MAPPING_EXAMPLE = "o_2=20.95, co_2=0.04"
ASKED_MARGIN = 120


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


def stand_in(cls, parent) -> SimpleNamespace:
    return SimpleNamespace(**{f.name: parent for f in sh.utils.parent_fields(cls)})


def export_symbol(cls, field, parent):
    units = sh.utils.field_units(field)
    if units is None:
        return None
    si_unit, export_unit = units
    if callable(export_unit):
        export_unit = export_unit(stand_in(cls, parent))
    return (export_unit or si_unit).value


def shown_question(question: dict, type_name: str, parent) -> tuple:
    cls, field = (None, None) if question.get("options") else asked_field(type_name, question["name"])
    if field is None:
        return question, None
    symbol = export_symbol(cls, field, parent)
    label = "{} {}".format(cls.__name__, field.name) + (" ({})".format(symbol) if symbol else "")
    hint = sh.utils.field_description(field)
    span = displayed_span(field, stand_in(cls, parent), symbol)
    typed = {"hint": hint, "span": span}
    if field.type is dict:
        typed = {"hint": "{} {}".format(MAPPING_FORMAT, hint), "placeholder": MAPPING_EXAMPLE}
    typed.update(info=info.of_field(cls, None, field, symbol, span), field=field, unit=symbol)
    return dict(question, question=label, **typed), symbol


def required_questions(type_name: str, parent) -> list:
    cls = sh.models.ENTITY_TYPES[type_name]
    parents = {field.name for field in sh.utils.parent_fields(cls)}
    return [
        shown_question({"name": name, "question": name}, type_name, parent)[0]
        for name in sorted(sh.utils.required_fields(cls) - parents)
    ]


def in_export_units(ask, type_name: str, parent):
    def ask_converted(questions: list) -> dict:
        converted = [shown_question(question, type_name, parent) for question in questions]
        symbols = {question["name"]: symbol for question, symbol in converted}
        answers = ask([question for question, _ in converted])
        return {
            name: "{}:{}".format(text, symbols[name]) if symbols.get(name) and text.strip() and ":" not in text else text
            for name, text in answers.items()
        }

    return ask_converted


def question_input(question: dict) -> QWidget:
    if question.get("options"):
        widget = Toggle()
        for value, label in question["options"].items():
            widget.addItem(label, value)
        widget.setCurrentIndex(0)
        return widget
    return QLineEdit(
        "" if question.get("default") is None else str(question["default"]),
        placeholderText=question.get("placeholder", ""),
    )


def answer_of(widget: QWidget) -> str:
    return widget.currentData() if isinstance(widget, Toggle) else widget.text()


class AddPage(QWidget):
    def __init__(self, main):
        super().__init__()
        self.main = main
        self.listing = []
        self.inputs = {}
        self.questions = QVBoxLayout()
        self.notice = QLabel(wordWrap=True)
        self.entity_type = QComboBox()
        self.entity_type.addItems(list(sh.models.ENTITY_TYPES))
        self.entity_type.currentTextChanged.connect(lambda _: self.show_parents())
        self.parent = QComboBox()
        self.parent.currentTextChanged.connect(lambda _: self.show_required())
        self.entity_id = QLineEdit(placeholderText="id (default: the next free <type>_<n>)")
        self.create_button = QPushButton("create", clicked=self.create)
        content = QWidget()
        outer = QVBoxLayout(self)
        outer.addWidget(back_button(main, "objects"))
        outer.addWidget(QLabel("Object Manager: add object", objectName="heading"))
        self.scroll = scrolled(content)
        self.asked = None
        self.scroll.verticalScrollBar().rangeChanged.connect(lambda *_: self.follow_asked())
        outer.addWidget(self.scroll, 1)
        layout = QVBoxLayout(content)
        layout.addWidget(self.notice)
        for label, widget in (("type", self.entity_type), ("on", self.parent), ("id", self.entity_id)):
            layout.addWidget(QLabel(label))
            layout.addWidget(widget)
        layout.addWidget(QLabel("Fill in the fields below and press create. A question about the orbit may follow.", wordWrap=True))
        layout.addLayout(self.questions)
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
        self.show_required()

    def chosen_parent(self) -> str | None:
        parent = self.parent.currentText()
        return None if parent in ("", NO_PARENT) else parent

    def show_required(self) -> None:
        self.clear_questions()
        project = self.main.project
        if not project.editable:
            return
        type_name, parent = self.entity_type.currentText(), self.chosen_parent()
        self.show_questions(
            edits.preview(project.world, lambda service: None, lambda: required_questions(type_name, parent))
        )

    def clear_questions(self) -> None:
        self.asked = None
        while self.questions.count():
            self.questions.takeAt(0).widget().setParent(None)
        self.inputs = {}

    def show_questions(self, questions: list) -> list:
        added = [question["name"] for question in questions if question["name"] not in self.inputs]
        for question in questions:
            if question["name"] in self.inputs:
                continue
            self.questions.addWidget(QLabel(question["question"], wordWrap=True))
            if question.get("hint"):
                self.questions.addWidget(QLabel(question["hint"], wordWrap=True, objectName="caveat"))
            self.inputs[question["name"]] = question_input(question)
            edit = self.inputs[question["name"]]
            row = (control(edit, question.get("field"), question.get("span"), question.get("unit")) if isinstance(edit, QLineEdit) else None) or edit
            for widget in {row, self.inputs[question["name"]]}:
                info.attach(widget, question.get("info"))
            self.questions.addWidget(row)
        return added

    def follow_asked(self) -> None:
        if self.asked in self.inputs:
            self.scroll.ensureWidgetVisible(self.inputs[self.asked], 0, ASKED_MARGIN)
            self.inputs[self.asked].setFocus()

    def answer(self, questions: list) -> dict:
        pending = [question for question in questions if question["name"] not in self.inputs]
        if pending:
            sh.services.refuse_to_ask(pending)
        return {question["name"]: answer_of(self.inputs[question["name"]]) for question in questions}

    def preset(self, parent: str) -> bool:
        entity_type = child_type(parent, self.listing)
        if entity_type is None:
            return False
        self.entity_type.setCurrentText(entity_type)
        self.show_parents()
        self.parent.setCurrentText(parent)
        return True

    def create(self) -> None:
        self.asked = None
        parent = self.chosen_parent()
        entity_type = self.entity_type.currentText()
        ask = in_export_units(self.answer, entity_type, parent)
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
        except sh.core.exceptions.AdditionalInputRequiredError as asked:
            added = self.show_questions(asked.details["questions"])
            if added:
                self.asked = added[0]
                self.follow_asked()
            return
        except EDIT_ERRORS as error:
            sh.logger.error("%s", error)
            return
        self.entity_id.clear()
        self.show_required()
        self.main.pages["objects"].select(created[0]._id)
        self.main.show_page("objects")
        self.main.world_edited()
