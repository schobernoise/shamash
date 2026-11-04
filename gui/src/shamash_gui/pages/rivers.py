from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

import shamash as sh

from shamash_gui import pipeline
from shamash_gui.jobs import in_project
from shamash_gui.forms import SettingsForm
from shamash_gui.widgets import BodyChooser, ConfirmButton, NextStep, button_row, scrolled


class RiversPage(QWidget):
    def __init__(self, main):
        super().__init__()
        self.main = main
        self.strip = NextStep(main)
        self.body = BodyChooser()
        self.body.currentTextChanged.connect(lambda _: self.show_project(main.project))
        self.erosion_label = QLabel(wordWrap=True)
        self.erosion_settings = SettingsForm("erosion")
        self.erosion_button = ConfirmButton("erode", self.erode, lambda: [main.inkscape_warning()])
        self.water_label = QLabel(wordWrap=True)
        self.water_settings = SettingsForm("hydrology")
        self.water_button = ConfirmButton("build rivers and lakes", self.build_water, lambda: [main.inkscape_warning()])
        self.deserts_label = QLabel(wordWrap=True)
        self.deserts_settings = SettingsForm("deserts")
        self.deserts_button = ConfirmButton("find sand seas", self.find_deserts, lambda: [main.inkscape_warning()])
        self.strip.run_by("erosion", self.erosion_button)
        self.strip.run_by("hydrology", self.water_button)
        self.strip.run_by("deserts", self.deserts_button)
        content = QWidget()
        scroll = scrolled(content)
        outer = QVBoxLayout(self)
        outer.addWidget(QLabel("Erosion, Rivers & Deserts", objectName="heading"))
        outer.addWidget(self.strip)
        outer.addWidget(scroll, 1)
        layout = QVBoxLayout(content)
        layout.addWidget(self.body)
        layout.addWidget(QLabel("Erosion", objectName="heading"))
        for widget in (self.erosion_label, self.erosion_settings, button_row(self.erosion_settings.save_button, self.erosion_button), self.erosion_button.warning):
            layout.addWidget(widget)
        layout.addSpacing(16)
        layout.addWidget(QLabel("Rivers and lakes", objectName="heading"))
        for widget in (self.water_label, self.water_settings, button_row(self.water_settings.save_button, self.water_button), self.water_button.warning):
            layout.addWidget(widget)
        layout.addSpacing(16)
        layout.addWidget(QLabel("Deserts", objectName="heading"))
        for widget in (self.deserts_label, self.deserts_settings, button_row(self.deserts_settings.save_button, self.deserts_button), self.deserts_button.warning):
            layout.addWidget(widget)
        layout.addStretch()

    def show_project(self, project) -> None:
        self.body.show_bodies(project.bodies)
        body_id = self.body.currentText()
        if not body_id:
            return
        states = pipeline.body_states(project, body_id)
        self.strip.show_states(states)
        states = states or {}
        self.erosion_label.setText(erosion_status(states.get("erosion")))
        self.erosion_settings.show_settings(project, body_id)
        self.erosion_button.setEnabled(not self.main.busy)
        self.water_label.setText(water_status(states.get("hydrology")))
        self.water_settings.show_settings(project, body_id)
        self.water_button.setEnabled(not self.main.busy)
        self.deserts_label.setText(deserts_status(states.get("deserts")))
        self.deserts_settings.show_settings(project, body_id)
        self.deserts_button.setEnabled(not self.main.busy)

    def erode(self) -> None:
        if self.erosion_settings.commit() is None:
            return
        directory = self.main.project.directory
        self.main.run_job("erode", in_project(directory, sh.services.ErosionService().build))

    def build_water(self) -> None:
        if self.water_settings.commit() is None:
            return
        directory = self.main.project.directory
        self.main.run_job("build rivers and lakes", in_project(directory, sh.services.HydrologyService().build))

    def find_deserts(self) -> None:
        if self.deserts_settings.commit() is None:
            return
        directory = self.main.project.directory
        self.main.run_job("find sand seas", in_project(directory, sh.services.DesertService().build))


def water_status(state) -> str:
    waiting = pipeline.waiting(state, "no rivers yet")
    if waiting:
        return waiting
    found = pipeline.summary(state.built)
    if found is None:
        return "no rivers yet"
    return "{} river stretches up to order {}, the largest {:.0f} m³/s; {} lakes, {} terminal, {} salt flats".format(
        found["rivers"], found["highest_order"], found["largest_discharge"],
        found["lakes"], found["terminal_lakes"], found["salt_flats"],
    ) + pipeline.stale_note(state)


def erosion_status(state) -> str:
    waiting = pipeline.waiting(state, "not eroded yet")
    if waiting:
        return waiting
    found = pipeline.summary(state.built)
    if found is None:
        return "not eroded yet"
    return "{:.0f} km³ eroded, {:.0f} km³ deposited, deepest valley {:.0f} m, {:.0f}% of the land under ice ({:.0f} s)".format(
        found["eroded_km3"], found["deposited_km3"], found["deepest_incision_m"],
        100 * found["glaciated_share"], found["seconds"],
    ) + pipeline.stale_note(state)


def deserts_status(state) -> str:
    waiting = pipeline.waiting(state, "no sand seas yet")
    if waiting:
        return waiting
    found = pipeline.summary(state.built)
    if found is None:
        return "no sand seas yet"
    types = ", ".join("{} {}".format(count, kind) for kind, count in found["dune_types"].items() if count)
    return "{} sand seas on {:.0f}% of the arid land ({}); drawn on the locked layer 'shamash: deserts'".format(
        found["ergs"], 100 * found["erg_share_of_arid"], types or "no dunes"
    ) + pipeline.stale_note(state)
