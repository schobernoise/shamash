import time

from PySide6.QtWidgets import QLabel, QPushButton, QVBoxLayout, QWidget

import shamash as sh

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
        dem = sh.services.terrain.terrain_directory(project.directory, body_id) / "dem.png"
        built = time.strftime("%Y-%m-%d %H:%M", time.localtime(dem.stat().st_mtime)) if dem.is_file() else None
        self.dem_label.setText("DEM built {}".format(built) if built else "no DEM yet: reconstruct a phase first")
        self.settings.show_settings(project, body_id)
        self.build_button.setEnabled(not self.main.busy)

    def build(self) -> None:
        if not self.main.confirm_svg_rewrite() or self.settings.commit() is None:
            return
        directory = self.main.project.directory
        self.main.run_job("build topography", in_project(directory, sh.services.TerrainService().build))
