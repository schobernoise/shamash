from PySide6.QtWidgets import QComboBox, QLabel, QPushButton, QVBoxLayout, QWidget

import shamash as sh

from shamash_gui.widgets import back_button, refill


def mappable(world) -> list:
    with sh.god.scope():
        sh.services.Worldloader().load(world)
        found = [
            e
            for e in sh.god.world.values()
            if sh.utils.provides(type(e), "radius") and not sh.utils.provides(type(e), "planets")
        ]
        return [e._id for e in sorted(found, key=lambda e: not sh.utils.provides(type(e), "moons"))]


def initialize(body_id: str, project):
    def run():
        with sh.god.scope():
            sh.services.Worldloader().load(project.world)
            sh.services.CartographyService().init_project(body_id, project.directory, world_path=project.world)

    return run


class MappingPage(QWidget):
    def __init__(self, main):
        super().__init__()
        self.main = main
        self.body = QComboBox()
        self.notice = QLabel(wordWrap=True)
        self.create_button = QPushButton("map this body", clicked=self.create)
        layout = QVBoxLayout(self)
        layout.addWidget(back_button(main))
        layout.addWidget(QLabel("Map a body", objectName="heading"))
        layout.addWidget(
            QLabel(
                "Starts the map project in this folder: one map.yml and Inkscape template "
                "per body (its moons come along), and the build scripts.",
                wordWrap=True,
            )
        )
        for widget in (self.body, self.notice, self.create_button):
            layout.addWidget(widget)
        layout.addStretch()

    def show_project(self, project) -> None:
        bodies = mappable(project.world) if project.state == "world" and project.editable else []
        refill(self.body, bodies)
        self.notice.setText(
            "" if bodies else "Nothing to map yet: add a planet or moon in the Object Manager."
        )
        self.create_button.setEnabled(bool(bodies) and not self.main.busy)

    def create(self) -> None:
        project = self.main.project
        self.main.run_job(
            "map {}".format(self.body.currentText()),
            initialize(self.body.currentText(), project),
            then=self.mapped,
            rebuild=False,
        )

    def mapped(self) -> None:
        self.main.show_page("home")
        self.main.rebuild()
