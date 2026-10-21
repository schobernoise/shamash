import os

from PySide6.QtWidgets import QLabel, QPushButton, QVBoxLayout, QWidget

import shamash as sh

from shamash_gui import launchers
from shamash_gui.jobs import in_project, run_streamed
from shamash_gui.widgets import back_button

STEPS = (
    "Runs the project's build.sh: tectonics, terrain, climate, erosion, rivers, "
    "sand seas, cities and roads, the Inkscape export, georeferencing, and "
    "rebuilds the QGIS projects and scene.blend from scratch."
)


def setup_environment() -> dict:
    env = launchers.host_environment()
    for variable, program in (("QGIS_PYTHON", launchers.qgis_python()), ("BLENDER", launchers.find("blender"))):
        if program:
            env[variable] = program
    inkscape = launchers.find("inkscape")
    if inkscape:
        env["PATH"] = os.pathsep.join((os.path.dirname(inkscape), env.get("PATH", "")))
    return env


class WorldMapPage(QWidget):
    def __init__(self, main):
        super().__init__()
        self.main = main
        self.everything_button = QPushButton("build everything", clicked=self.build_everything)
        layout = QVBoxLayout(self)
        layout.addWidget(back_button(main))
        layout.addWidget(QLabel("Generate World Map", objectName="heading"))
        layout.addWidget(QLabel(STEPS, wordWrap=True))
        layout.addWidget(self.everything_button)
        layout.addStretch()

    def show_project(self, project) -> None:
        self.everything_button.setEnabled(project.is_project and not self.main.busy)

    def build_everything(self) -> None:
        if not self.main.confirm("Build everything?", STEPS + " Keep your own work in separate files. Go on?"):
            return
        if not self.main.confirm_svg_rewrite():
            return
        bash = launchers.find("bash")
        if bash is None:
            sh.logger.error("bash not found: build.sh needs bash (Git Bash on Windows)")
            return
        directory = self.main.project.directory
        refresh = in_project(directory, sh.services.CartographyService().refresh)

        def run():
            refresh()
            run_streamed([bash, sh.services.cartography.BUILD_SCRIPT], directory, setup_environment())

        self.main.run_job("build everything", run, rebuild=False)
