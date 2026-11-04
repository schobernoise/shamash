from PySide6.QtCore import QTimer
from PySide6.QtWidgets import (
    QComboBox,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

import shamash as sh

from shamash_gui import edits, info
from shamash_gui.forms import EntityForm
from shamash_gui.edits import EDIT_ERRORS
from shamash_gui.widgets import TILE_COLUMNS, ConfirmButton, CycleStrip, Gauge, MoonStrip, SkyStrip, StripStack, SystemStrip, Tile, refill, scrolled

class ObjectsPage(QWidget):
    def __init__(self, main):
        super().__init__()
        self.main = main
        self.listing = []
        self.type_filter = QComboBox()
        self.entity = QComboBox()
        self.notice = QLabel(wordWrap=True)
        self.form = EntityForm()
        self.debounce = QTimer(singleShot=True, interval=300, timeout=self.update_preview)
        self.form.edited.connect(self.debounce.start)
        self.computed = QVBoxLayout()
        self.system_strip, self.moon_strip, self.sky_strip, self.cycle_strip = SystemStrip(), MoonStrip(), SkyStrip(), CycleStrip()
        self.views = {"system": self.system_strip, "moons": self.moon_strip, "sky": self.sky_strip, "cycles": self.cycle_strip}
        self.strip = StripStack()
        self.strip.clicked.connect(self.flip)
        self.flipped, self.strips = False, None
        for view in self.views.values():
            self.strip.addWidget(view)
        self.water_note = QLabel(wordWrap=True, objectName="caveat", visible=False)
        self.save_button = QPushButton("save", clicked=self.save)
        self.delete_button = ConfirmButton("delete", self.delete, self.delete_consequence)
        self.add_button = QPushButton("add child…", clicked=self.add_child)
        self.new_button = QPushButton("add object…", clicked=self.add_object)
        self.type_filter.currentTextChanged.connect(lambda _: self.show_entities())
        self.entity.currentTextChanged.connect(lambda _: self.show_selected())
        content = QWidget()
        column = QVBoxLayout(content)
        column.addWidget(self.form)
        column.addWidget(QLabel("computed", objectName="heading"))
        column.addLayout(self.computed)
        column.addStretch()
        scroll = scrolled(content)
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Object Manager", objectName="heading"))
        for widget in (self.notice, self.type_filter, self.entity, self.strip, self.water_note):
            layout.addWidget(widget)
        layout.addWidget(scroll, 1)
        for row in ((self.new_button, self.add_button), (self.save_button, self.delete_button)):
            buttons = QHBoxLayout()
            for widget in row:
                buttons.addWidget(widget)
            layout.addLayout(buttons)
        layout.addWidget(self.delete_button.warning)

    @property
    def world(self):
        return self.main.project.world

    def show_project(self, project) -> None:
        editable = project.editable
        self.notice.setText(edits.notice(project))
        self.show_listing(edits.entities(project.world) if editable else [])
        if editable and not self.listing:
            self.notice.setText("The world is empty: add a star first.")
        for widget in (self.save_button, self.delete_button, self.add_button):
            widget.setEnabled(editable and bool(self.listing) and not self.main.busy)
        self.new_button.setEnabled(editable and not self.main.busy)

    def show_listing(self, listing: list) -> None:
        if listing == self.listing:
            return
        self.listing = listing
        refill(self.type_filter, sorted({type_name for _, type_name in listing}))
        self.show_entities()

    def show_entities(self) -> None:
        refill(self.entity, [i for i, t in self.listing if t == self.type_filter.currentText()])
        self.show_selected()

    def select(self, entity_id: str) -> None:
        self.listing = edits.entities(self.world)
        refill(self.type_filter, sorted({t for _, t in self.listing}))
        self.type_filter.setCurrentText(dict(self.listing)[entity_id])
        self.show_entities()
        self.entity.setCurrentText(entity_id)

    def show_selected(self) -> None:
        entity_id = self.entity.currentText()
        if not entity_id or self.world is None:
            self.show_strips(None)
            return
        with sh.god.scope():
            sh.services.Worldloader().load(self.world)
            entity = sh.god.summons(entity_id)
            self.form.show_entity(entity)
            self.show_computed(edits.computed_values(entity))
            self.show_strips(edits.strips(entity_id))

    def clear_computed(self) -> None:
        while self.computed.count():
            self.computed.takeAt(0).widget().setParent(None)

    def show_computed(self, rows: list) -> None:
        self.clear_computed()
        tiles = QWidget()
        grid = QGridLayout(tiles)
        grid.setContentsMargins(0, 0, 0, 0)
        gauged = [row for row in rows if row[3] is not None]
        for index, (name, text, brief, gauge, carried) in enumerate(gauged):
            values, low, high, scale, plausible, band = gauge
            bar = Gauge(low, high, scale, plausible, band, bare=True)
            bar.set_values(values)
            tile = Tile(name, brief, bar)
            info.attach(tile, carried)
            grid.addWidget(tile, index // TILE_COLUMNS, index % TILE_COLUMNS)
        if gauged:
            self.computed.addWidget(tiles)
        for name, text, brief, gauge, carried in rows:
            if gauge is None:
                label = QLabel("{}  {}".format(name, text), wordWrap=True)
                info.attach(label, carried)
                self.computed.addWidget(label)

    def update_preview(self) -> None:
        entity_id = self.form.entity_id
        try:
            rows, strips = edits.preview(
                self.world,
                edits.apply_typed({entity_id: self.form.typed()}),
                lambda: (edits.computed_values(sh.god.summons(entity_id)), edits.strips(entity_id)),
            )
        except EDIT_ERRORS as error:
            self.clear_computed()
            self.computed.addWidget(QLabel("✗ {}".format(error), wordWrap=True))
            return
        self.show_computed(rows)
        self.show_strips(strips)

    def flip(self) -> None:
        self.flipped = not self.flipped
        self.show_strips(self.strips)

    def show_strips(self, strips: dict | None) -> None:
        self.strips = strips
        system, selected = (strips["system"], strips["selected"]) if strips else (None, None)
        self.system_strip.show_system(system, selected)
        self.moon_strip.show_moons(strips["moons"] if strips else None, selected)
        self.sky_strip.show_sky(strips["sky"] if strips else None)
        self.cycle_strip.show_cycles(strips["cycles"] if strips else None)
        view = strips["view"] if strips else "system"
        self.strip.setCurrentWidget(self.views["cycles" if self.flipped and strips and strips["cycles"] else view])
        notes = system["notes"] if system else []
        self.water_note.setText("\n".join(notes))
        self.water_note.setVisible(bool(notes))

    def save(self) -> None:
        typed = self.form.typed()
        if not typed:
            sh.logger.info("nothing changed")
            return
        try:
            edits.save(self.world, edits.apply_typed({self.form.entity_id: typed}))
        except EDIT_ERRORS as error:
            sh.logger.error("%s", error)
            return
        self.show_selected()
        self.main.world_edited()

    def dependents(self) -> list:
        entity_id = self.form.entity_id
        return edits.preview(
            self.world, lambda service: None, lambda: sh.services.EditService().dependents(entity_id)
        )

    def doomed(self) -> list:
        entity_id = self.form.entity_id
        return edits.preview(self.world, lambda service: None, lambda: everything_under(entity_id))

    def mapped(self, doomed: list) -> list:
        return [body_id for body_id in doomed if body_id in self.main.project.bodies]

    def map_body(self, doomed: list) -> str | None:
        project = self.main.project
        return project.manifest["body"] if project.is_project and project.manifest["body"] in doomed else None

    def delete_consequence(self) -> list:
        entity_id, dependents, doomed = self.form.entity_id, self.dependents(), self.doomed()
        if self.map_body(doomed):
            return []
        lines = [
            "Deletes {} and everything hanging off it: {}.".format(entity_id, ", ".join(dependents))
            if dependents
            else "Deletes {} from the world file.".format(entity_id)
        ]
        mapped = self.mapped(doomed)
        if mapped:
            lines.append("Unmaps {}; {} on disk.".format(", ".join(mapped), "its folder stays" if len(mapped) == 1 else "their folders stay"))
        return lines

    def delete(self) -> None:
        entity_id, dependents, doomed = self.form.entity_id, self.dependents(), self.doomed()
        map_body = self.map_body(doomed)
        if map_body:
            sh.logger.error("%s is the body this folder maps: it cannot be deleted here", map_body)
            return
        try:
            edits.save(self.world, lambda service: service.delete(entity_id, cascade=bool(dependents)))
            if self.mapped(doomed):
                sh.services.cartography.unmap_bodies(self.main.project.directory, self.mapped(doomed))
        except EDIT_ERRORS as error:
            sh.logger.error("%s", error)
            return
        sh.logger.info("Deleted %s", ", ".join(dependents + [entity_id]))
        self.listing = []
        self.show_project(self.main.project)
        self.main.world_edited()

    def add_child(self) -> None:
        entity_id = self.form.entity_id
        if not self.main.pages["add"].preset(entity_id):
            sh.logger.error("nothing can hang off %s", entity_id)
            return
        self.main.show_page("add")

    def add_object(self) -> None:
        self.main.show_page("add")


def everything_under(entity_id: str) -> list:
    dependents = sh.services.EditService().dependents(entity_id)
    return [entity_id] + [below for dependent in dependents for below in everything_under(dependent)]
