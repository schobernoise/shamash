import dataclasses
from pathlib import Path

from PySide6.QtCore import QTimer, Signal
from PySide6.QtWidgets import QCheckBox, QHBoxLayout, QLabel, QLineEdit, QPushButton, QVBoxLayout, QWidget

import shamash as sh

from shamash_gui import edits, info
from shamash_gui.edits import EDIT_ERRORS
from shamash_gui.forms import control, displayed, displayed_span, labelled, typed_number
from shamash_gui.jobs import in_project
from shamash_gui.pages.mapping import initialize
from shamash_gui.project import WORLD_FILE
from shamash_gui.widgets import MoonStrip, SkyStrip, SystemStrip, back_button, scrolled

SEEDS = {
    "Star": "sol",
    "Planet": "earth",
    "Atmosphere": "earth_atmosphere",
    "Tectonics": "earth_tectonics",
    "Biosphere": "earth_biosphere",
    "Magnetosphere": "earth_magnetosphere",
    "Moon": "earth_moon_1",
}
NEEDED = {"Planet": ("axial_tilt", "core_mass_fraction", "core_density", "core_liquid_fraction")}
BLANK = ("name", "description")
NEXT_MOON = 1.6
ANSWERS = {"strategy": "add", "orbit": "*new*"}


def seeded(make):
    with sh.god.scope():
        sh.services.Worldloader().load(sh.services.BaseService.default_world_path())
        return make()


def input_fields(entity) -> list:
    parents = {field.name for field in sh.utils.parent_fields(type(entity))}
    return [
        field
        for field in dataclasses.fields(entity)
        if field.name != "_id" and field.name not in parents and not isinstance(getattr(entity, field.name), (list, tuple))
    ]


class Section(QWidget):
    changed = Signal()

    def __init__(self, type_name: str, entity_id: str | None, parent=None, optional: bool | None = None, removable: bool = False):
        super().__init__()
        self.type_name, self.parent = type_name, parent
        seed = sh.god.summons(SEEDS[type_name])
        cls = type(seed)
        needed = (sh.utils.required_fields(cls) | set(NEEDED.get(type_name, ()))) - {f.name for f in sh.utils.parent_fields(cls)}
        self.id_edit = QLineEdit(entity_id or "", placeholderText="id (default: the next free one)")
        self.id_required = entity_id is not None
        self.include = QCheckBox("include", checked=True, enabled=bool(optional))
        info.attach(self.include, info.of_gui("include {}".format(type_name), (
            "Adds this optional companion to the world when it is created; unticked, no {} is written.".format(type_name),
        )))
        self.status = QLabel(wordWrap=True, objectName="caveat")
        self.more = QWidget(visible=False)
        self.more_button = QPushButton("more", checkable=True, toggled=self.more.setVisible)
        self.remove_button = QPushButton("remove", visible=removable)
        self.rows, self.orbit_rows, self.distance = {}, {}, None
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(QLabel(type_name, objectName="heading"))
        if optional is not None:
            layout.addWidget(self.include)
        layout.addWidget(QLabel("id"))
        layout.addWidget(self.id_edit)
        more = QVBoxLayout(self.more)
        more.setContentsMargins(0, 0, 0, 0)
        if getattr(seed, "parent_orbit", None):
            orbit = sh.god.summons(seed.parent_orbit)
            self.distance = self.add_row(layout, orbit, dataclasses.fields(orbit), "semi_major_axis", "orbit distance")
            for field in input_fields(orbit):
                if field.name not in ("semi_major_axis", *BLANK):
                    self.orbit_rows[field.name] = self.add_row(more, orbit, (field,), field.name, "orbit " + field.name)
        for field in input_fields(seed):
            self.rows[field.name] = self.add_row(layout if field.name in needed else more, seed, (field,), field.name)
        if self.rows.keys() - needed or self.orbit_rows:
            layout.addWidget(self.more_button)
            layout.addWidget(self.more)
        layout.addWidget(self.status)
        layout.addWidget(self.remove_button)
        self.id_edit.textEdited.connect(lambda _: self.changed.emit())
        self.include.toggled.connect(lambda _: self.changed.emit())

    def add_row(self, layout, entity, fields, name: str, label: str | None = None) -> tuple:
        field = next(f for f in fields if f.name == name)
        text, unit = displayed(entity, field)
        edit = QLineEdit("" if name in BLANK else text, placeholderText="unset")
        edit.textEdited.connect(lambda _: self.changed.emit())
        span = displayed_span(field, entity, unit)
        slider = control(edit, field, span, unit)
        info.attach(edit, info.of_field(type(entity), None, field, unit, span))
        if slider:
            info.attach(slider, edit.property(info.PROPERTY))
            layout.addWidget(QLabel(labelled(label or name, unit)))
            layout.addWidget(slider)
            return edit, unit
        row = QHBoxLayout()
        row.addWidget(QLabel(labelled(label or name, unit)))
        row.addWidget(edit, 1)
        layout.addLayout(row)
        return edit, unit

    @property
    def included(self) -> bool:
        return self.include.isChecked()

    @property
    def entity_id(self) -> str:
        return self.id_edit.text().strip()

    @property
    def parent_id(self) -> str | None:
        return self.parent.entity_id if self.parent else None

    def values(self) -> dict:
        return {name: typed(edit, unit) for name, (edit, unit) in self.rows.items() if edit.text().strip()}

    def orbit_values(self) -> dict:
        return {name: typed(edit, unit) for name, (edit, unit) in self.orbit_rows.items() if edit.text().strip()}

    def answer(self, questions: list) -> dict:
        answers = {}
        for question in questions:
            if question["name"] == "semi_major_axis" and self.distance and self.distance[0].text().strip():
                answers["semi_major_axis"] = typed(*self.distance)
            elif question["name"] in ANSWERS:
                answers[question["name"]] = ANSWERS[question["name"]]
            else:
                sh.services.refuse_to_ask([question])
        return answers


def typed(edit, unit: str | None) -> str:
    text = edit.text().strip()
    return "{}:{}".format(text, unit) if unit else text


def build(sections: list) -> tuple:
    for section in sections:
        if not section.included:
            continue
        if section.id_required and not section.entity_id:
            return section, "needs an id"
        try:
            created = sh.services.CreateService(ask=section.answer).create(
                section.type_name, section.parent_id, values=section.values(), entity_id=section.entity_id or None
            )
            if section.orbit_values():
                sh.services.EditService().set_fields(created.parent_orbit, section.orbit_values())
        except sh.core.exceptions.AdditionalInputRequiredError as asked:
            return section, "needs {}".format(", ".join(question["name"] for question in asked.details["questions"]))
        except EDIT_ERRORS as error:
            return section, str(error)
    return None, None


class WizardPage(QWidget):
    def __init__(self, main):
        super().__init__()
        self.main = main
        self.target = None
        self.ready = False
        self.debounce = QTimer(singleShot=True, interval=300, timeout=self.check)
        self.system_strip = SystemStrip()
        self.moon_strip = MoonStrip()
        self.sky_strip = SkyStrip()
        self.water_note = QLabel(wordWrap=True, objectName="caveat", visible=False)
        self.target_label = QLabel(wordWrap=True)
        self.sections_layout = QVBoxLayout()
        self.moons_layout = QVBoxLayout()
        self.add_moon_button = QPushButton("add moon", clicked=self.add_moon)
        self.create_button = QPushButton("create world", clicked=self.create)
        self.star = self.planet = None
        self.companions, self.moons = [], []
        content = QWidget()
        outer = QVBoxLayout(self)
        outer.addWidget(back_button(main, "init"))
        outer.addWidget(QLabel("New World Wizard", objectName="heading"))
        outer.addWidget(self.system_strip)
        outer.addWidget(self.water_note)
        outer.addWidget(scrolled(content), 1)
        layout = QVBoxLayout(content)
        layout.addWidget(self.target_label)
        layout.addLayout(self.sections_layout)
        layout.addWidget(self.moon_strip)
        layout.addLayout(self.moons_layout)
        layout.addWidget(self.add_moon_button)
        layout.addWidget(self.sky_strip)
        layout.addWidget(self.create_button)
        layout.addStretch()

    def show_project(self, project) -> None:
        self.create_button.setEnabled(self.ready and not self.main.busy)

    def start(self, target: Path) -> None:
        self.target = target
        self.target_label.setText("Writes {} once you press create world.".format(target / WORLD_FILE))
        for section in self.sections():
            section.setParent(None)
        self.moons = []

        def make():
            self.star = Section("Star", "star")
            self.planet = Section("Planet", "planet", self.star)
            self.companions = [
                Section("Atmosphere", None, self.planet, optional=False),
                Section("Tectonics", None, self.planet, optional=False),
                Section("Biosphere", None, self.planet, optional=True),
                Section("Magnetosphere", None, self.planet, optional=True),
            ]

        seeded(make)
        for section in [self.star, self.planet, *self.companions]:
            self.sections_layout.addWidget(section)
            section.changed.connect(self.debounce.start)
        self.check()

    def sections(self) -> list:
        return [s for s in [self.star, self.planet, *self.companions] if s] + self.moons

    def add_moon(self) -> None:
        taken = {moon.entity_id for moon in self.moons}
        entity_id = next("moon_{}".format(n) for n in range(1, len(taken) + 2) if "moon_{}".format(n) not in taken)
        moon = seeded(lambda: Section("Moon", entity_id, self.planet, removable=True))
        last = typed_number(self.moons[-1].distance[0].text()) if self.moons else None
        if last:
            moon.distance[0].setText("{:.6g}".format(last * NEXT_MOON))
        moon.changed.connect(self.debounce.start)
        moon.remove_button.clicked.connect(lambda: self.remove_moon(moon))
        self.moons.append(moon)
        self.moons_layout.addWidget(moon)
        self.check()

    def remove_moon(self, moon: Section) -> None:
        self.moons.remove(moon)
        moon.setParent(None)
        self.check()

    def check(self) -> None:
        sections = [section for section in self.sections() if section.included]
        sh.logger.disabled = True
        try:
            with sh.god.scope():
                failed, reason = build(sections)
                needs = None if failed else sh.services.tectonics.generation_needs(self.planet.entity_id)
                strips = edits.strips(self.planet.entity_id)
        finally:
            sh.logger.disabled = False
        stopped = sections.index(failed) if failed else len(sections)
        for index, section in enumerate(sections):
            section.status.setText(
                "✓" if index < stopped else "✗ {}".format(reason) if index == stopped else "waits for {}".format(failed.type_name)
            )
        if needs:
            self.planet.status.setText("✗ plates need {}".format(needs))
        for section in self.sections():
            if not section.included:
                section.status.setText("left out")
        system = strips["system"]
        self.system_strip.show_system(system, self.planet.entity_id)
        self.moon_strip.show_moons(strips["moons"], None)
        self.moon_strip.setVisible(bool(self.moons))
        self.sky_strip.show_sky(strips["sky"])
        notes = system["notes"] if system else []
        self.water_note.setText("\n".join(notes))
        self.water_note.setVisible(bool(notes))
        self.ready = failed is None and needs is None
        self.create_button.setEnabled(self.ready and not self.main.busy)

    def create(self) -> None:
        self.check()
        if not self.ready:
            return
        self.target.mkdir(parents=True, exist_ok=True)
        world = self.target / WORLD_FILE
        sh.services.BaseService.new_world(world, empty=True)

        def change(service) -> None:
            failed, reason = build([section for section in self.sections() if section.included])
            if failed:
                raise ValueError("{}: {}".format(failed.type_name, reason))

        try:
            edits.save(world, change)
        except EDIT_ERRORS as error:
            sh.logger.error("%s; %s holds an empty world", error, world)
            return
        planet = self.planet.entity_id
        self.main.open_directory(self.target)
        self.main.show_page("worldmap")
        self.main.run_job("map {}".format(planet), initialize(planet, self.main.project), then=self.generate_plates, rebuild=False)

    def generate_plates(self) -> None:
        directory = self.main.project.directory
        self.main.run_job("generate plates", in_project(directory, lambda d: sh.services.TectonicsService().generate(d)))
