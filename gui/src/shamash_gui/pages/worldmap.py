import os

from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

import shamash as sh

from shamash_gui import launchers, pipeline
from shamash_gui.jobs import in_project, run_streamed
from shamash_gui.widgets import ConfirmButton, StepStrip, back_button

STEPS = (
    "Runs the project's build.sh: tectonics, terrain, climate, erosion, rivers, "
    "sand seas, cities and roads, the Inkscape export, georeferencing, and "
    "rebuilds the QGIS projects and scene.blend from scratch."
)
NO_PLATES = (
    "No body has plates yet, so tectonics, terrain, climate, erosion, rivers, sand seas "
    "and cities will be skipped and only the export, QGIS and Blender will run. Generate "
    "a plate layout on Simulate Tectonics first."
)
FROM_SCRATCH = "Rebuilds the QGIS projects and scene.blend from scratch: keep your own work in separate files."


def has_plates(project) -> bool:
    return any(
        sh.services.tectonics.missing(project.directory, body_id, entry) is None
        for body_id, entry in project.manifest["bodies"].items()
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
        self.strip = StepStrip(main)
        self.everything_button = ConfirmButton("build everything", self.build_everything, self.build_consequences)
        layout = QVBoxLayout(self)
        layout.addWidget(back_button(main))
        layout.addWidget(QLabel("Generate World Map", objectName="heading"))
        layout.addWidget(self.strip)
        layout.addWidget(QLabel(STEPS, wordWrap=True))
        layout.addWidget(self.everything_button)
        layout.addWidget(self.everything_button.warning)
        layout.addStretch()

    def show_project(self, project) -> None:
        self.strip.setVisible(project.is_project)
        if project.is_project:
            self.strip.show_states(pipeline.body_states(project, project.manifest["body"]))
        self.everything_button.setEnabled(project.is_project and not self.main.busy)

    def build_consequences(self) -> list:
        return [FROM_SCRATCH if has_plates(self.main.project) else NO_PLATES, self.main.inkscape_warning()]

    def build_everything(self) -> None:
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
