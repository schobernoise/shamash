from PySide6.QtWidgets import QLabel, QPushButton, QVBoxLayout, QWidget

import shamash as sh

from shamash_gui import pipeline
from shamash_gui.jobs import in_project
from shamash_gui.forms import SettingsForm
from shamash_gui.widgets import BodyChooser, ConfirmButton, NextStep, button_row, scrolled


def phase_state(project, body_id: str) -> dict:
    latest = sh.services.tectonics.phases(project.directory, body_id)[-1]
    entry = project.manifest["bodies"][body_id]
    return {
        "phase": latest.name,
        "drawn": (latest / "plates.gpkg").is_file()
        and sh.services.tectonics.missing(project.directory, body_id, entry) is None,
        "seeded": (latest / "seed").is_dir(),
        "reconstructed": (latest / "reconstructed" / "plates_0Ma.geojson").is_file(),
        "next ready": (latest / "next" / "plates.geojson").is_file(),
    }


class TectonicsPage(QWidget):
    def __init__(self, main):
        super().__init__()
        self.main = main
        self.state = {}
        self.strip = NextStep(main)
        self.body = BodyChooser()
        self.body.currentTextChanged.connect(lambda _: self.show_project(main.project))
        self.phase_label = QLabel(wordWrap=True, objectName="phase")
        self.settings = SettingsForm("tectonics")
        self.generate_button = ConfirmButton("generate plate layout", self.generate, self.generate_consequence)
        self.reconstruct_button = QPushButton("reconstruct latest phase", clicked=self.reconstruct)
        self.next_button = QPushButton("start next phase", clicked=self.next_phase)
        self.strip.run_by("tectonics", self.generate_button, self.reconstruct_button, self.next_button)
        content = QWidget()
        outer = QVBoxLayout(self)
        outer.addWidget(QLabel("Simulate Tectonics", objectName="heading"))
        outer.addWidget(self.strip)
        outer.addWidget(scrolled(content), 1)
        layout = QVBoxLayout(content)
        for widget in (self.body, self.phase_label, self.settings):
            layout.addWidget(widget)
        layout.addWidget(button_row(self.settings.save_button, self.generate_button))
        layout.addWidget(self.generate_button.warning)
        layout.addWidget(button_row(self.reconstruct_button, self.next_button))
        layout.addStretch()

    def show_project(self, project) -> None:
        self.body.show_bodies(project.bodies)
        body_id = self.body.currentText()
        if not body_id:
            return
        self.strip.show_states(pipeline.body_states(project, body_id))
        try:
            self.state = phase_state(project, body_id)
        except sh.core.exceptions.MapProjectError as error:
            self.state = {}
            self.phase_label.setText(str(error))
        else:
            flags = "  ".join("{} {}".format(k, "✓" if v else "·") for k, v in self.state.items() if k != "phase")
            self.phase_label.setText("{}\n{}".format(self.state["phase"], flags))
        self.settings.show_settings(project, body_id)
        idle = not self.main.busy
        self.generate_button.setEnabled(idle)
        self.reconstruct_button.setEnabled(idle)
        self.next_button.setEnabled(idle and self.state.get("reconstructed", False) and self.state.get("next ready", False))

    def replacing(self) -> bool:
        return bool(self.state.get("drawn") or self.state.get("seeded"))

    def generate_consequence(self) -> list:
        if not self.replacing():
            return []
        return ["Replaces phase 1 of every body with Tectonics; a drawn plates.gpkg is kept as plates.gpkg.bak."]

    def generate(self) -> None:
        replacing = self.replacing()
        if self.settings.commit() is None:
            return
        service = sh.services.TectonicsService()
        directory = self.main.project.directory
        self.main.run_job("generate plates", in_project(directory, lambda d: service.generate(d, replacing)))

    def reconstruct(self) -> None:
        if self.settings.commit() is None:
            return
        directory = self.main.project.directory
        self.main.run_job("reconstruct", in_project(directory, sh.services.TectonicsService().prepare))

    def next_phase(self) -> None:
        directory = self.main.project.directory
        self.main.run_job("next phase", in_project(directory, sh.services.TectonicsService().next_phase))
