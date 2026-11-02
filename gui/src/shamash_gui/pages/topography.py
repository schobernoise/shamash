import time

from PySide6.QtWidgets import QLabel, QPushButton, QVBoxLayout, QWidget

import shamash as sh

from shamash_gui import pipeline
from shamash_gui.jobs import in_project
from shamash_gui.widgets import BodyChooser, SettingsForm, back_button, scrolled


class TopographyPage(QWidget):
    def __init__(self, main):
        super().__init__()
        self.main = main
        self.body = BodyChooser()
        self.body.currentTextChanged.connect(lambda _: self.show_project(main.project))
        self.dem_label = QLabel(wordWrap=True)
        self.settings = SettingsForm("terrain")
        self.build_button = QPushButton("build topography", clicked=self.build)
        content = QWidget()
        outer = QVBoxLayout(self)
        outer.addWidget(back_button(main))
        outer.addWidget(QLabel("Shape Topography", objectName="heading"))
        outer.addWidget(scrolled(content), 1)
        layout = QVBoxLayout(content)
        for widget in (self.body, self.dem_label, self.settings, self.build_button):
            layout.addWidget(widget)
        layout.addStretch()

    def show_project(self, project) -> None:
        self.body.show_bodies(project.bodies)
        body_id = self.body.currentText()
        if not body_id:
            return
        state = (pipeline.body_states(project, body_id) or {}).get("terrain")
        waiting = pipeline.waiting(state, "no DEM yet")
        if waiting:
            self.dem_label.setText(waiting)
        else:
            built = time.strftime("%Y-%m-%d %H:%M", time.localtime(state.built.stat().st_mtime))
            self.dem_label.setText("DEM built {}{}".format(built, pipeline.stale_note(state)))
        self.settings.show_settings(project, body_id)
        self.build_button.setEnabled(not self.main.busy)

    def build(self) -> None:
        if not self.main.confirm_svg_rewrite() or self.settings.commit() is None:
            return
        directory = self.main.project.directory
        self.main.run_job("build topography", in_project(directory, sh.services.TerrainService().build))
