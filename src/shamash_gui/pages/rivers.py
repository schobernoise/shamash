import json

from PySide6.QtWidgets import QLabel, QPushButton, QVBoxLayout, QWidget

import shamash as sh

from shamash_gui.jobs import in_project
from shamash_gui.widgets import BodyChooser, SettingsForm, back_button, scrolled


class RiversPage(QWidget):
    def __init__(self, main):
        super().__init__()
        self.main = main
        self.body = BodyChooser()
        self.body.currentTextChanged.connect(lambda _: self.show_project(main.project))
        self.erosion_label = QLabel(wordWrap=True)
        self.aoi_label = QLabel(wordWrap=True)
        self.erosion_settings = SettingsForm("erosion")
        self.erosion_button = QPushButton("erode", clicked=self.erode)
        self.water_label = QLabel(wordWrap=True)
        self.water_settings = SettingsForm("hydrology")
        self.water_button = QPushButton("build rivers and lakes", clicked=self.build_water)
        self.deserts_label = QLabel(wordWrap=True)
        self.deserts_button = QPushButton("find sand seas", clicked=self.find_deserts)
        content = QWidget()
        scroll = scrolled(content)
        outer = QVBoxLayout(self)
        outer.addWidget(back_button(main))
        outer.addWidget(QLabel("Erosion, Rivers & Deserts", objectName="heading"))
        outer.addWidget(scroll, 1)
        layout = QVBoxLayout(content)
        layout.addWidget(self.body)
        layout.addWidget(QLabel("Erosion", objectName="heading"))
        for widget in (self.erosion_label, self.aoi_label, self.erosion_settings, self.erosion_button):
            layout.addWidget(widget)
        layout.addSpacing(16)
        layout.addWidget(QLabel("Rivers and lakes", objectName="heading"))
        for widget in (self.water_label, self.water_settings, self.water_button):
            layout.addWidget(widget)
        layout.addSpacing(16)
        layout.addWidget(QLabel("Deserts", objectName="heading"))
        for widget in (self.deserts_label, self.deserts_button):
            layout.addWidget(widget)
        layout.addStretch()

    def show_project(self, project) -> None:
        self.body.show_bodies(project.bodies)
        body_id = self.body.currentText()
        if not body_id:
            return
        self.erosion_label.setText(erosion_status(project, body_id))
        self.aoi_label.setText(aoi_status(project.directory, body_id))
        self.erosion_settings.show_settings(project, body_id)
        self.erosion_button.setEnabled(not self.main.busy)
        self.water_label.setText(water_status(project.directory, body_id))
        self.water_settings.show_settings(project, body_id)
        self.water_button.setEnabled(not self.main.busy)
        self.deserts_label.setText(deserts_status(project.directory, body_id))
        self.deserts_button.setEnabled(not self.main.busy)

    def erode(self) -> None:
        if not self.main.confirm_svg_rewrite():
            return
        directory = self.main.project.directory
        self.main.run_job("erode", in_project(directory, sh.services.ErosionService().build))

    def build_water(self) -> None:
        if not self.main.confirm_svg_rewrite():
            return
        directory = self.main.project.directory
        self.main.run_job("build rivers and lakes", in_project(directory, sh.services.HydrologyService().build))

    def find_deserts(self) -> None:
        if not self.main.confirm_svg_rewrite():
            return
        directory = self.main.project.directory
        self.main.run_job("find sand seas", in_project(directory, sh.services.DesertService().build))


def water_status(directory, body_id: str) -> str:
    summary = sh.services.hydrology.hydrology_directory(directory, body_id) / "hydrology.json"
    if not summary.is_file():
        return "no rivers yet: build the topography and simulate the climate first"
    found = json.loads(summary.read_text())
    return "{} river stretches up to order {}, the largest {:.0f} m³/s; {} lakes, {} terminal, {} salt flats".format(
        found["rivers"], found["highest_order"], found["largest_discharge"],
        found["lakes"], found["terminal_lakes"], found["salt_flats"],
    )


def erosion_status(project, body_id: str) -> str:
    entry = project.manifest["bodies"].get(body_id, {}) if project.is_project else {}
    settings = sh.services.cartography.placement(entry, "erosion", sh.services.cartography.EROSION)
    summary = sh.services.erosion.erosion_directory(project.directory, body_id) / "erosion.json"
    if settings["duration"] <= 0:
        return "erosion is off: set a duration in Myr and save"
    if not summary.is_file():
        return "not eroded yet"
    found = json.loads(summary.read_text())
    return "{:.0f} km³ eroded, {:.0f} km³ deposited, deepest valley {:.0f} m, {:.0f}% of the land under ice ({:.0f} s)".format(
        found["eroded_km3"], found["deposited_km3"], found["deepest_incision_m"],
        100 * found["glaciated_share"], found["seconds"],
    )


def aoi_status(directory, body_id: str) -> str:
    polygons = sh.services.erosion.aoi_polygons(directory, body_id)
    if not polygons:
        return "erodes everywhere; draw polygons in QGIS's erosion group to limit it"
    return "erodes inside {} polygon(s) drawn in QGIS, tapered at their edges".format(len(polygons))


def deserts_status(directory, body_id: str) -> str:
    summary = sh.services.deserts.deserts_directory(directory, body_id) / "deserts.json"
    if not summary.is_file():
        return "no sand seas yet: build the topography and simulate the climate first"
    found = json.loads(summary.read_text())
    types = ", ".join("{} {}".format(count, kind) for kind, count in found["dune_types"].items() if count)
    return "{} sand seas on {:.0f}% of the arid land ({}); drawn on the locked layer 'shamash: deserts'".format(
        found["ergs"], 100 * found["erg_share_of_arid"], types or "no dunes"
    )
