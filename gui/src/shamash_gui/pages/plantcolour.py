from PySide6.QtCore import QTimer
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QComboBox, QLabel, QPushButton, QVBoxLayout, QWidget

import shamash as sh

from shamash_gui import edits, info
from shamash_gui.forms import EntityForm
from shamash_gui.edits import EDIT_ERRORS
from shamash_gui.widgets import refill, scrolled

FEEDS = {
    "star": ("mass", "current_age"),
    "orbit": ("semi_major_axis", "eccentricity"),
    "atmosphere": ("atmospheric_pressure", "atm_composition"),
    "biosphere": ("photosynthesis_type",),
}


def related(biosphere) -> dict:
    body = sh.god.summons(biosphere.parent_moon_or_planet)
    return {
        "star": sh.god.summons(body.parent_star),
        "orbit": sh.god.summons(body.parent_orbit),
        "atmosphere": sh.god.summons_companion(body._id, sh.models.Atmosphere),
        "biosphere": biosphere,
    }


class PlantColourPage(QWidget):
    def __init__(self, main):
        super().__init__()
        self.main = main
        self.biosphere = QComboBox()
        self.biosphere.currentTextChanged.connect(lambda _: self.show_selected())
        self.notice = QLabel(wordWrap=True)
        self.swatch = QLabel(objectName="swatch", minimumHeight=110)
        self.hex_label = QLabel(objectName="hex")
        self.copy_button = QPushButton("copy hex", clicked=self.copy_hex)
        self.debounce = QTimer(singleShot=True, interval=300, timeout=self.update_preview)
        self.forms = {role: EntityForm() for role in FEEDS}
        holder = QWidget()
        holder_layout = QVBoxLayout(holder)
        for role, form in self.forms.items():
            form.edited.connect(self.debounce.start)
            holder_layout.addWidget(QLabel(role))
            holder_layout.addWidget(form)
        scroll = scrolled(holder)
        self.save_button = QPushButton("save", clicked=self.save)
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Plant Colour", objectName="heading"))
        for widget in (self.notice, self.biosphere, self.swatch, self.hex_label, self.copy_button):
            layout.addWidget(widget)
        layout.addWidget(scroll, 1)
        layout.addWidget(self.save_button)

    @property
    def world(self):
        return self.main.project.world

    def show_project(self, project) -> None:
        editable = project.editable
        self.notice.setText(edits.notice(project))
        self.save_button.setEnabled(editable and not self.main.busy)
        if not editable:
            return
        biospheres = [i for i, t in edits.entities(project.world) if t == "Biosphere"]
        if biospheres != [self.biosphere.itemText(i) for i in range(self.biosphere.count())]:
            refill(self.biosphere, biospheres)
            self.show_selected()

    def show_selected(self) -> None:
        biosphere_id = self.biosphere.currentText()
        if not biosphere_id:
            return
        carried = info.of_computed(sh.models.Biosphere, biosphere_id, "plant_color", None, None, None)
        for widget in (self.swatch, self.hex_label):
            info.attach(widget, carried)
        with sh.god.scope():
            sh.services.Worldloader().load(self.world)
            biosphere = sh.god.summons(biosphere_id)
            for role, entity in related(biosphere).items():
                self.forms[role].setVisible(entity is not None)
                if entity is not None:
                    self.forms[role].show_entity(entity, only=FEEDS[role])
            self.show_colour(biosphere.plant_color)

    def changes(self) -> dict:
        return {form.entity_id: form.typed() for form in self.forms.values() if form.isVisibleTo(self)}

    def update_preview(self) -> None:
        biosphere_id = self.biosphere.currentText()
        try:
            colour = edits.preview(
                self.world, edits.apply_typed(self.changes()), lambda: sh.god.summons(biosphere_id).plant_color
            )
        except EDIT_ERRORS as error:
            self.hex_label.setText("✗ {}".format(error))
            return
        self.show_colour(colour)

    def show_colour(self, colour) -> None:
        _, hex_code = colour
        self.swatch.setStyleSheet("background: {};".format(hex_code))
        self.hex_label.setText(hex_code)

    def copy_hex(self) -> None:
        QGuiApplication.clipboard().setText(self.hex_label.text())
        sh.logger.info("copied %s", self.hex_label.text())

    def save(self) -> None:
        changes = self.changes()
        if not any(changes.values()):
            sh.logger.info("nothing changed")
            return
        try:
            edits.save(self.world, edits.apply_typed(changes))
        except EDIT_ERRORS as error:
            sh.logger.error("%s", error)
            return
        self.show_selected()
