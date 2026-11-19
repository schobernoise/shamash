from PySide6.QtWidgets import QLabel, QPushButton, QVBoxLayout, QWidget

import shamash as sh

from shamash_gui import launchers, pipeline
from shamash_gui.jobs import in_project
from shamash_gui.forms import SettingsForm
from shamash_gui.widgets import BodyChooser, ConfirmButton, NextStep, button_row, scrolled


class NetworksPage(QWidget):
    def __init__(self, main):
        super().__init__()
        self.main = main
        self.strip = NextStep(main)
        self.body = BodyChooser()
        self.body.currentTextChanged.connect(lambda _: self.show_project(main.project))
        self.fixed_label = QLabel(wordWrap=True)
        self.cities_label = QLabel(wordWrap=True)
        self.settings = SettingsForm("networks")
        self.objects_label = QLabel(wordWrap=True)
        self.recipes_button = QPushButton("edit object recipes (map.yml)", clicked=self.edit_recipes)
        self.build_button = ConfirmButton("place cities and roads", self.build, lambda: [main.inkscape_warning()])
        self.strip.run_by("networks", self.build_button)
        content = QWidget()
        outer = QVBoxLayout(self)
        outer.addWidget(QLabel("Draw Networks", objectName="heading"))
        outer.addWidget(self.strip)
        outer.addWidget(scrolled(content), 1)
        layout = QVBoxLayout(content)
        for widget in (
            self.body,
            self.cities_label,
            self.fixed_label,
            self.settings,
            self.objects_label,
            self.recipes_button,
            button_row(self.settings.save_button, self.build_button),
            self.build_button.warning,
        ):
            layout.addWidget(widget)
        layout.addStretch()

    def show_project(self, project) -> None:
        self.body.show_bodies(project.bodies)
        body_id = self.body.currentText()
        if not body_id:
            return
        states = pipeline.body_states(project, body_id)
        self.strip.show_states(states)
        self.cities_label.setText(cities_status((states or {}).get("networks")))
        self.fixed_label.setText(fixed_status(project.directory, body_id))
        self.settings.show_settings(project, body_id)
        self.objects_label.setText(objects_status(project, body_id))
        self.build_button.setEnabled(not self.main.busy)

    def edit_recipes(self) -> None:
        launchers.open_with_system(sh.services.cartography.manifest_path(self.main.project.directory, self.body.currentText()))

    def build(self) -> None:
        if self.settings.commit() is None:
            return
        directory = self.main.project.directory
        self.main.run_job("place cities and roads", in_project(directory, sh.services.NetworkService().build))


def cities_status(state) -> str:
    waiting = pipeline.waiting(state, "no cities yet")
    if waiting:
        return waiting
    found = pipeline.summary(state.built)
    if found is None:
        return "no cities yet"
    cities = "{} cities, the largest of {:,} people, {:,} in all; {} ports{}".format(
        found["cities"], found["largest"], found["population"], found["ports"],
        "; {} found no room".format(found["unplaced"]) if found["unplaced"] else "",
    )
    roads = pipeline.summary(state.built.with_name("networks.json"))
    if roads is None:
        return cities + pipeline.stale_note(state)
    return cities + ". {highway} highways, {road} roads, {track} tracks, {lane} sea lanes".format(
        **roads["roads"]
    ) + ("; {} cities unconnected".format(roads["unconnected"]) if roads["unconnected"] else "") + pipeline.stale_note(state)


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
        return "no objects: add recipes under objects in {}/map.yml, e.g. mines: {{count: 30, spacing: 150, weights: {{steep: 1, high: 1, city: 0.3}}}}".format(body_id)
    summary = sh.services.networks.networks_directory(project.directory, body_id) / "settlements.json"
    placed = (pipeline.summary(summary) or {}).get("objects", {})
    return "objects: " + ", ".join(
        "{} {}{}".format(recipe["count"], kind, " ({} placed)".format(placed[kind]) if kind in placed else "")
        for kind, recipe in recipes.items()
    )
