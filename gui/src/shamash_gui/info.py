import html
from dataclasses import dataclass, replace
from functools import cache
from pathlib import Path

from PySide6.QtCore import QEvent, QObject, Qt
from PySide6.QtWidgets import QLabel, QWidget

import shamash as sh

from shamash_gui import pipeline

DOCS = Path(sh.__file__).resolve().parent / "docs" / "properties"
PROPERTY = "info"


@dataclass(frozen=True)
class Info:
    title: str
    lines: tuple
    origin: str
    docs: Path | None = None


def figure(value: float) -> str:
    return "{:.0f}".format(value) if 1e4 <= abs(value) < 1e7 else "{:.4g}".format(value)


def ranged(span: tuple | None) -> str | None:
    if span is None:
        return None
    low, high, scale, plausible = span
    return "{} {} to {}{}".format(
        "plausible" if plausible else "domain", figure(low), figure(high), ", log" if scale == "log" else ""
    )


def bounded(field) -> str | None:
    minimum, exclusive_minimum, maximum = sh.utils.field_bounds(field)
    limits = [
        "below {:g}".format(minimum) if minimum is not None else None,
        "at or below {:g}".format(exclusive_minimum) if exclusive_minimum is not None else None,
        "above {:g}".format(maximum) if maximum is not None else None,
    ]
    limits = [limit for limit in limits if limit]
    return "refused {}".format(", ".join(limits)) if limits else None


def documented(type_name: str, name: str) -> Path | None:
    page = DOCS / type_name / "{}.md".format(name)
    return page if page.is_file() else None


def headed(owner: str, name: str, unit: str | None, span: tuple | None) -> str:
    title = "{}.{}{}".format(owner, name, " ({})".format(unit) if unit else "")
    return " · ".join(text for text in (title, ranged(span)) if text)


def of_field(cls, entity_id: str | None, field, unit: str | None, span: tuple | None) -> Info:
    type_name = cls.__name__
    docs = documented(type_name, field.name)
    return Info(
        headed(type_name, field.name, unit, span),
        (sh.utils.field_description(field) or "no description in core", bounded(field)),
        "world.yml · {}{}".format(entity_id or "new {}".format(type_name), " · F1: docs" if docs else ""),
        docs,
    )


def of_computed(cls, entity_id: str, name: str, unit: str | None, span: tuple | None, band: tuple | None) -> Info:
    docs = documented(cls.__name__, name)
    return Info(
        headed(cls.__name__, name, unit, span),
        (
            sh.utils.property_description(cls, name) or "no description in core",
            "band: {} ({:.4g} to {:.4g})".format(band[2], band[0], band[1]) if band else None,
        ),
        "computed by core · {}{}".format(entity_id, " · F1: docs" if docs else ""),
        docs,
    )


def of_setting(section: str, key: str, body_id: str | None) -> Info:
    field = sh.services.cartography.setting_field(section, key)
    unit = sh.utils.field_stored_unit(field)
    choices = sh.utils.field_choices(field)
    return Info(
        headed(section, key, unit, sh.utils.field_span(field)),
        (
            sh.utils.field_description(field),
            " / ".join("{} {}".format(value, label) for value, label in choices) if choices else None,
        ),
        "map.yml · bodies.{}.{}.{} · no docs page".format(body_id or "<body>", section, key),
    )


@cache
def step_labels() -> dict:
    return {name: label for name, label, _ in sh.services.BuildService().steps()}


def of_step(state: pipeline.State, page_title: str) -> Info:
    name = state.step.name
    return Info(
        "step {} ({})".format(name, state.state),
        (step_labels().get(name), state.reason, "output: {}".format(state.built.name) if state.built else None),
        "opens {}".format(page_title),
    )


def of_gui(title: str, lines: tuple) -> Info:
    return Info(title, lines, "shamash-gui")


def noted(widget, info: Info) -> Info:
    top = widget
    while isinstance(QObject.parent(top), QWidget) and QObject.parent(top).property(PROPERTY) is info:
        top = QObject.parent(top)
    gauge = top if top.objectName() == "gauge" else top.findChild(QWidget, "gauge")
    note = gauge.property("note") if gauge is not None else None
    return replace(info, lines=info.lines + (note,)) if note else info


def attach(widget: QObject, info: Info | None) -> None:
    widget.setProperty(PROPERTY, info)


def carried(widget) -> Info | None:
    while isinstance(widget, QObject):
        info = widget.property(PROPERTY)
        if isinstance(info, Info):
            return info
        widget = QObject.parent(widget)
    return None


def rendered(info: Info) -> str:
    lines = [html.escape(line) for line in info.lines if line]
    return '<b>{}</b><br>{}<br><span style="color:#8a7414">{}</span>'.format(
        html.escape(info.title), "<br>".join(lines), html.escape(info.origin)
    )


class InfoPane(QLabel):
    def __init__(self):
        super().__init__(
            objectName="info",
            wordWrap=True,
            textFormat=Qt.TextFormat.RichText,
            alignment=Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft,
        )

    def show_info(self, info: Info) -> None:
        self.setText(rendered(info))


class InfoView(QObject):
    def __init__(self, show, busy, open_docs):
        super().__init__()
        self.show, self.busy, self.open_docs = show, busy, open_docs
        self.hovered, self.focused = None, None

    def eventFilter(self, watched, event) -> bool:
        kind = event.type()
        if kind == QEvent.Type.ToolTip and carried(watched):
            return True
        if kind == QEvent.Type.KeyPress and event.key() == Qt.Key.Key_F1 and self.shown and self.shown.docs:
            self.open_docs(self.shown.docs)
            return True
        if not isinstance(watched, QWidget):
            return False
        if kind == QEvent.Type.Enter and carried(watched):
            self.hovered = noted(watched, carried(watched))
        elif kind == QEvent.Type.Leave and watched.isWindow():
            self.hovered = None
        elif kind == QEvent.Type.FocusIn:
            self.focused = carried(watched) and noted(watched, carried(watched))
        elif kind == QEvent.Type.FocusOut:
            self.focused = None
        else:
            return False
        self.refresh()
        return False

    def dismiss(self) -> None:
        self.hovered, self.focused = None, None
        self.refresh()

    @property
    def shown(self) -> Info | None:
        return None if self.busy() else self.hovered or self.focused

    def refresh(self) -> None:
        self.show(self.shown)
