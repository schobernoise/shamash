import shutil
from pathlib import Path

from PySide6.QtWidgets import QFileDialog, QHBoxLayout, QLabel, QLineEdit, QPushButton, QVBoxLayout, QWidget

import shamash as sh

from shamash_gui import info
from shamash_gui.project import WORLD_FILE
from shamash_gui.widgets import back_button, breakable, word


class InitPage(QWidget):
    def __init__(self, main):
        super().__init__()
        self.main = main
        self.guided = word("New World Wizard: a star, a planet, its moons", checked=True)
        self.empty = word("empty: build it up in the Object Manager")
        self.sample = word("sample Earth: Sol, Earth and the Moon")
        self.existing = word("existing world file, copied in")
        self.source_field = QLineEdit(placeholderText="path of a .yml world file")
        self.browse_button = QPushButton("browse", clicked=self.browse)
        self.subfolder = QLineEdit(placeholderText="subfolder name")
        self.target_label = QLabel(wordWrap=True)
        self.create_button = QPushButton("create world", clicked=self.create)
        self.subfolder.textChanged.connect(lambda _: self.show_target())
        self.source_field.textChanged.connect(lambda _: self.show_target())
        for button in (self.guided, self.empty, self.sample, self.existing):
            button.toggled.connect(lambda _: self.show_target())
        for widget, title, lines in (
            (self.guided, "New World Wizard", ("One page for a star, a planet with its atmosphere and tectonics, and any moons, each field starting from Sol, Earth and the Moon.", "Nothing is written until create world; then the planet is mapped and its plates generated.")),
            (self.empty, "empty world", ("Writes a world.yml with no objects; add a star first in the Object Manager.",)),
            (self.sample, "sample Earth", ("Writes an editable copy of the seed world: Sol, Earth and the Moon.",)),
            (self.existing, "existing world file", ("Copies the world file you name into the folder as world.yml; the original is left as it is.",)),
            (self.browse_button, "browse", ("Picks the world file to copy.",)),
            (self.subfolder, "subfolder", ("The folder is not empty, so the world goes into a new subfolder of this name.",)),
            (self.create_button, "create world / start", ("Writes the world into the folder shown above it; with the wizard chosen, opens the wizard instead.",)),
        ):
            info.attach(widget, info.of_gui(title, lines))
        source = QHBoxLayout()
        source.addWidget(self.source_field, 1)
        source.addWidget(self.browse_button)
        layout = QVBoxLayout(self)
        layout.addWidget(back_button(main))
        layout.addWidget(QLabel("New world", objectName="heading"))
        for widget in (self.guided, self.empty, self.sample, self.existing):
            layout.addWidget(widget)
        layout.addLayout(source)
        layout.addWidget(
            QLabel("The world is written as {} in the project folder.".format(WORLD_FILE), wordWrap=True)
        )
        for widget in (self.subfolder, self.target_label, self.create_button):
            layout.addWidget(widget)
        layout.addStretch()

    def show_project(self, project) -> None:
        self.show_target()

    def browse(self) -> None:
        chosen, _ = QFileDialog.getOpenFileName(
            self, "world file", str(self.main.project.directory), "World files (*.yml *.yaml)"
        )
        if chosen:
            self.source_field.setText(chosen)

    def source(self) -> Path | None:
        text = self.source_field.text().strip()
        return Path(text).expanduser() if self.existing.isChecked() and text else None

    def occupied(self) -> bool:
        return any(self.main.project.directory.iterdir())

    def target(self) -> Path:
        directory = self.main.project.directory
        return directory / self.subfolder.text().strip() if self.occupied() else directory

    def show_target(self) -> None:
        for widget in (self.source_field, self.browse_button):
            widget.setVisible(self.existing.isChecked())
        occupied = self.occupied()
        self.subfolder.setVisible(occupied)
        target = self.target()
        source = self.source()
        if self.existing.isChecked() and (source is None or not source.is_file()):
            ready, message = False, "Name the world file to copy"
        elif occupied and (not self.subfolder.text().strip() or target.exists()):
            ready, message = False, "This folder is not empty: name a new subfolder"
        else:
            ready, message = True, "World goes to {}".format(breakable(target / WORLD_FILE))
        self.target_label.setText(message)
        self.create_button.setText("start" if self.guided.isChecked() else "create world")
        self.create_button.setEnabled(ready and not self.main.busy)

    def create(self) -> None:
        target = self.target()
        if self.guided.isChecked():
            self.main.pages["wizard"].start(target)
            self.main.show_page("wizard")
            return
        target.mkdir(parents=True, exist_ok=True)
        world = target / WORLD_FILE
        source = self.source()
        if source:
            shutil.copyfile(source, world)
            sh.logger.info("Wrote %s, a copy of %s", world, source)
        else:
            sh.services.BaseService.new_world(world, empty=self.empty.isChecked())
        self.main.open_directory(target)
        self.main.show_page("objects")
