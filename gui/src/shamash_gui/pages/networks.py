import json

from PySide6.QtWidgets import QLabel, QPushButton, QVBoxLayout, QWidget

import shamash as sh

from shamash_gui import launchers
from shamash_gui.jobs import in_project
from shamash_gui.widgets import BodyChooser, SettingsForm, back_button, scrolled


class NetworksPage(QWidget):
    def __init__(self, main):
        super().__init__()
        self.main = main
        self.body = BodyChooser()
        self.body.currentTextChanged.connect(lambda _: self.show_project(main.project))
        self.fixed_label = QLabel(wordWrap=True)
        self.cities_label = QLabel(wordWrap=True)
        self.settings = SettingsForm("networks")
        self.objects_label = QLabel(wordWrap=True)
        self.recipes_button = QPushButton("edit object recipes (map.yml)", clicked=self.edit_recipes)
        self.build_button = QPushButton("place cities and roads", clicked=self.build)
        content = QWidget()
        outer = QVBoxLayout(self)
        outer.addWidget(back_button(main))
        outer.addWidget(QLabel("Draw Networks", objectName="heading"))
        outer.addWidget(scrolled(content), 1)
        layout = QVBoxLayout(content)
        for widget in (
            self.body,
            self.cities_label,
            self.fixed_label,
            self.settings,
            self.objects_label,
            self.recipes_button,
            self.build_button,
        ):
            layout.addWidget(widget)
        layout.addStretch()

    def show_project(self, project) -> None:
        self.body.show_bodies(project.bodies)
        body_id = self.body.currentText()
        if not body_id:
            return
        self.cities_label.setText(cities_status(project.directory, body_id))
        self.fixed_label.setText(fixed_status(project.directory, body_id))
        self.settings.show_settings(project, body_id)
        self.objects_label.setText(objects_status(project, body_id))
        self.build_button.setEnabled(not self.main.busy)

    def edit_recipes(self) -> None:
        launchers.open_with_system(self.main.project.directory / sh.services.cartography.MANIFEST)

    def build(self) -> None:
        if not self.main.confirm_svg_rewrite() or self.settings.commit() is None:
            return
        directory = self.main.project.directory
        self.main.run_job("place cities and roads", in_project(directory, sh.services.NetworkService().build))


def cities_status(directory, body_id: str) -> str:
    summary = sh.services.networks.networks_directory(directory, body_id) / "settlements.json"
    if not summary.is_file():
        return "no cities yet: build the topography and simulate the climate first"
    found = json.loads(summary.read_text())
    cities = "{} cities, the largest of {:,} people, {:,} in all; {} ports{}".format(
        found["cities"], found["largest"], found["population"], found["ports"],
        "; {} found no room".format(found["unplaced"]) if found["unplaced"] else "",
    )
    routes = summary.with_name("networks.json")
    if not routes.is_file():
        return cities
    roads = json.loads(routes.read_text())
    return cities + ". {highway} highways, {road} roads, {track} tracks, {lane} sea lanes".format(
        **roads["roads"]
    ) + ("; {} cities unconnected".format(roads["unconnected"]) if roads["unconnected"] else "")


def fixed_status(directory, body_id: str) -> str:
    cities = sh.services.networks.fixed_cities(directory, body_id)
    if not cities:
        return "every city is generated; add cities in QGIS's networks group to fix them"
    return "{} city(s) fixed in QGIS: {}".format(
        len(cities), ", ".join(city["name"] or "unnamed" for city in cities)
    )


def objects_status(project, body_id: str) -> str:
    recipes = (project.manifest["bodies"].get(body_id, {}).get("objects") if project.is_project else None) or {}
    if not recipes:
        return "no objects: add recipes under bodies.{}.objects in map.yml, e.g. mines: {{count: 30, spacing: 150, weights: {{steep: 1, high: 1, city: 0.3}}}}".format(body_id)
    summary = sh.services.networks.networks_directory(project.directory, body_id) / "settlements.json"
    placed = json.loads(summary.read_text()).get("objects", {}) if summary.is_file() else {}
    return "objects: " + ", ".join(
        "{} {}{}".format(recipe["count"], kind, " ({} placed)".format(placed[kind]) if kind in placed else "")
        for kind, recipe in recipes.items()
    )
