import time

from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

import shamash as sh

from shamash_gui import pipeline
from shamash_gui.jobs import in_project
from shamash_gui.forms import SettingsForm
from shamash_gui.widgets import BodyChooser, ConfirmButton, StepStrip, back_button, scrolled


class TopographyPage(QWidget):
    def __init__(self, main):
        super().__init__()
        self.main = main
        self.strip = StepStrip(main)
        self.body = BodyChooser()
        self.body.currentTextChanged.connect(lambda _: self.show_project(main.project))
        self.dem_label = QLabel(wordWrap=True)
        self.settings = SettingsForm("terrain")
        self.settings.choices["fresh"].changed.connect(self.show_clip)
        self.settings.area.currentIndexChanged.connect(lambda _: self.show_clip())
        self.build_button = ConfirmButton("build topography", self.build, lambda: [main.inkscape_warning()])
        self.strip.run_by("terrain", self.build_button)
        content = QWidget()
        outer = QVBoxLayout(self)
        outer.addWidget(back_button(main))
        outer.addWidget(QLabel("Shape Topography", objectName="heading"))
        outer.addWidget(self.strip)
        outer.addWidget(scrolled(content), 1)
        layout = QVBoxLayout(content)
        for widget in (self.body, self.dem_label, self.settings, self.build_button, self.build_button.warning):
            layout.addWidget(widget)
        layout.addStretch()

    def show_project(self, project) -> None:
        self.body.show_bodies(project.bodies)
        body_id = self.body.currentText()
        if not body_id:
            return
        states = pipeline.body_states(project, body_id)
        self.strip.show_states(states)
        state = (states or {}).get("terrain")
        waiting = pipeline.waiting(state, "no DEM yet")
        if waiting:
            self.dem_label.setText(waiting)
        elif pipeline.modified(state.built) is None:
            self.dem_label.setText("no DEM yet")
        else:
            built = time.strftime("%Y-%m-%d %H:%M", time.localtime(pipeline.modified(state.built)))
            self.dem_label.setText("DEM built {}{}".format(built, pipeline.stale_note(state)))
        self.settings.show_settings(project, body_id)
        self.show_clip()
        self.build_button.setEnabled(not self.main.busy)

    def show_clip(self) -> None:
        fresh, area = self.settings.choices["fresh"].currentData(), self.settings.area.currentData()
        self.settings.choices["clip"].setEnabled(fresh == 1 and bool(area))

    def build(self) -> None:
        if self.settings.commit() is None:
            return
        directory = self.main.project.directory
        self.main.run_job("build topography", in_project(directory, sh.services.TerrainService().build))
