import json
from pathlib import Path

import numpy
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import (
    QButtonGroup,
    QGridLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

import shamash as sh

from shamash_gui import edits, info, pipeline
from shamash_gui.edits import EDIT_ERRORS
from shamash_gui.forms import SettingsForm, displayed, displayed_span, field_named
from shamash_gui.jobs import in_project
from shamash_gui.widgets import BodyChooser, NextStep, button_row, scrolled, word

PREVIEW_WIDTH = 370
CAVEAT = "Pins the sea-level mean; the climate run's land mean comes out lower by the lapse rate."


def koppen_preview(climate: Path) -> tuple:
    lines = (climate / "koppen.asc").read_text().splitlines()
    header = {key.lower(): float(value) for key, value in (line.split() for line in lines[:6])}
    codes = numpy.loadtxt(lines[6:]).astype(int)
    classes = json.loads((climate / "koppen.json").read_text())
    colours = numpy.zeros((max(c["code"] for c in classes) + 1, 3), dtype=numpy.uint8)
    for koppen_class in classes:
        colours[koppen_class["code"]] = koppen_class["rgb"]
    rgb = numpy.ascontiguousarray(colours[numpy.where(codes == header["nodata_value"], 0, codes)])
    height, width = codes.shape
    image = QImage(rgb.data, width, height, 3 * width, QImage.Format.Format_RGB888).copy()
    present = set(numpy.unique(codes).tolist())
    return image, [c for c in classes if c["code"] in present]


def celsius(kelvin: float) -> str:
    return "{:.2f}".format(kelvin - 273.15)


class ClimatePage(QWidget):
    def __init__(self, main):
        super().__init__()
        self.main = main
        self.strip = NextStep(main)
        self.rows = {}
        self.body = BodyChooser()
        self.body.currentTextChanged.connect(lambda _: self.show_project(main.project))
        self.settings = SettingsForm("climate")
        self.notice = QLabel(wordWrap=True)
        self.target = QLineEdit(textEdited=lambda _: self.debounce.start())
        self.result = QLabel(wordWrap=True)
        self.debounce = QTimer(singleShot=True, interval=300, timeout=self.update_preview)
        self.free = QButtonGroup(exclusive=True)
        self.free.buttonToggled.connect(lambda *_: self.mark_free())
        lock = QGridLayout()
        lock.addWidget(QLabel("global mean °C (locked)", wordWrap=True), 0, 0)
        lock.addWidget(self.target, 0, 1)
        for row, name in enumerate(sh.services.SolveService.FREE, start=1):
            radio = word(name, checked=row == 1)
            edit = QLineEdit(textEdited=lambda _: self.debounce.start())
            unit = QLabel()
            self.free.addButton(radio)
            lock.addWidget(radio, row, 0)
            lock.addWidget(edit, row, 1)
            lock.addWidget(unit, row, 2)
            self.rows[name] = {"radio": radio, "edit": edit, "unit": unit}
        self.save_button = QPushButton("save locked climate", clicked=self.save)
        self.climate_button = QPushButton("simulate climate", clicked=self.simulate_climate)
        self.strip.run_by("climate", self.climate_button)
        self.preview = QLabel(alignment=Qt.AlignmentFlag.AlignCenter, objectName="preview")
        self.legend = QGridLayout()
        content = QWidget()
        scroll = scrolled(content)
        outer = QVBoxLayout(self)
        outer.addWidget(QLabel("Simulate Climate Zones", objectName="heading"))
        outer.addWidget(self.strip)
        outer.addWidget(scroll, 1)
        layout = QVBoxLayout(content)
        for widget in (self.body, self.notice):
            layout.addWidget(widget)
        layout.addLayout(lock)
        for widget in (self.result, QLabel(CAVEAT, wordWrap=True, objectName="caveat"), self.save_button):
            layout.addWidget(widget)
        for widget in (self.settings, button_row(self.settings.save_button, self.climate_button), self.preview):
            layout.addWidget(widget)
        layout.addLayout(self.legend)
        layout.addStretch()

    @property
    def world(self):
        return self.main.project.world

    def show_project(self, project) -> None:
        self.body.show_bodies(project.bodies)
        body_id = self.body.currentText()
        if not body_id:
            return
        self.settings.show_settings(project, body_id)
        states = pipeline.body_states(project, body_id)
        self.strip.show_states(states)
        state = (states or {}).get("climate")
        self.show_koppen(
            sh.services.climate.climate_directory(project.directory, body_id),
            pipeline.waiting(state, "no climate yet: simulate it"),
        )
        editable = project.editable
        self.notice.setText(edits.notice(project))
        self.save_button.setEnabled(editable and not self.main.busy)
        self.climate_button.setEnabled(not self.main.busy)
        if editable:
            self.show_lock(body_id)

    def show_lock(self, body_id: str) -> None:
        with sh.god.scope():
            sh.services.Worldloader().load(self.world)
            solver = sh.services.SolveService()
            planet = sh.god.summons(body_id)
            if not sh.utils.provides(type(planet), "greenhouse_effect"):
                self.result.setText("{} has no greenhouse effect to lock a climate with".format(body_id))
                return
            self.target.setText(celsius(solver.mean_temperature(planet)))
            for name, row in self.rows.items():
                entity = solver.free_entity(body_id, name)
                text, unit = displayed(entity, field_named(entity, name))
                row.update(entity_id=entity._id, original=text, unit_symbol=unit)
                field = field_named(entity, name)
                carried = info.of_field(type(entity), entity._id, field, unit, displayed_span(field, entity, unit))
                for widget in (row["radio"], row["edit"], row["unit"]):
                    info.attach(widget, carried)
                row["edit"].setText(text)
                row["unit"].setText(unit or "")
            self.result.setText("perihelion {} °C, aphelion {} °C".format(*map(celsius, planet.surface_temperature)))
        self.mark_free()

    def free_name(self) -> str:
        return next(name for name, row in self.rows.items() if row["radio"].isChecked())

    def mark_free(self) -> None:
        for name, row in self.rows.items():
            row["edit"].setReadOnly(row["radio"].isChecked())

    def typed(self) -> dict:
        changes = {}
        for name, row in self.rows.items():
            text = row["edit"].text().strip()
            if row["radio"].isChecked() or text == row.get("original"):
                continue
            value = "{}:{}".format(text, row["unit_symbol"]) if row.get("unit_symbol") else text
            changes.setdefault(row["entity_id"], {})[name] = value
        return changes

    def locked_change(self):
        body_id, free = self.body.currentText(), self.free_name()
        target = float(self.target.text()) + 273.15
        apply_typed = edits.apply_typed(self.typed())

        def change(service) -> None:
            apply_typed(service)
            sh.services.SolveService().solve(body_id, target, free)

        return change

    def update_preview(self) -> None:
        body_id, free = self.body.currentText(), self.free_name()

        def read():
            solver = sh.services.SolveService()
            entity = solver.free_entity(body_id, free)
            text, _ = displayed(entity, field_named(entity, free))
            return text, sh.god.summons(body_id).surface_temperature

        try:
            text, (perihelion, aphelion) = edits.preview(self.world, self.locked_change(), read)
        except EDIT_ERRORS as error:
            self.result.setText("✗ {}".format(error))
            return
        self.rows[free]["edit"].setText(text)
        self.result.setText("{} → {}: perihelion {} °C, aphelion {} °C".format(free, text, celsius(perihelion), celsius(aphelion)))

    def save(self) -> None:
        try:
            edits.save(self.world, self.locked_change())
        except EDIT_ERRORS as error:
            sh.logger.error("%s", error)
            return
        self.show_lock(self.body.currentText())

    def show_koppen(self, climate: Path, waiting: str | None) -> None:
        while self.legend.count():
            self.legend.takeAt(0).widget().setParent(None)
        if waiting:
            self.preview.setPixmap(QPixmap())
            self.preview.setText(waiting)
            return
        image, present = koppen_preview(climate)
        self.preview.setPixmap(QPixmap.fromImage(image).scaledToWidth(PREVIEW_WIDTH))
        for index, koppen_class in enumerate(present):
            swatch = QLabel('<span style="color: rgb({}, {}, {})">■</span> {}'.format(*koppen_class["rgb"], koppen_class["name"]))
            self.legend.addWidget(swatch, index // 6, index % 6)

    def simulate_climate(self) -> None:
        if self.settings.commit() is None:
            return
        directory = self.main.project.directory
        self.main.run_job("simulate climate", in_project(directory, sh.services.ClimateService().build))
