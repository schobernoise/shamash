import shutil
from pathlib import Path

from PySide6.QtWidgets import QFileDialog, QLabel, QLineEdit, QPushButton, QRadioButton, QVBoxLayout, QWidget

import shamash as sh

from shamash_gui.project import WORLD_FILE
from shamash_gui.widgets import back_button, breakable


class InitPage(QWidget):
    def __init__(self, main):
        super().__init__()
        self.main = main
        self.source = None
        self.empty = QRadioButton("empty: build it up in the Object Manager", checked=True)
        self.sample = QRadioButton("sample Earth: Sol, Earth and the Moon")
        self.existing = QRadioButton("existing world file…", clicked=self.choose_existing)
        self.source_label = QLabel(wordWrap=True)
        self.subfolder = QLineEdit(placeholderText="subfolder name")
        self.target_label = QLabel(wordWrap=True)
        self.create_button = QPushButton("create world", clicked=self.create)
        self.subfolder.textChanged.connect(lambda _: self.show_target())
        for button in (self.empty, self.sample):
            button.clicked.connect(lambda: self.use_source(None))
        layout = QVBoxLayout(self)
        layout.addWidget(back_button(main))
        layout.addWidget(QLabel("New world", objectName="heading"))
        for widget in (self.empty, self.sample, self.existing, self.source_label):
            layout.addWidget(widget)
        layout.addWidget(
            QLabel("The world is written as {} in the project folder.".format(WORLD_FILE), wordWrap=True)
        )
        for widget in (self.subfolder, self.target_label, self.create_button):
            layout.addWidget(widget)
        layout.addStretch()

    def show_project(self, project) -> None:
        self.show_target()

    def choose_existing(self) -> None:
        chosen, _ = QFileDialog.getOpenFileName(
            self, "world file", str(self.main.project.directory), "World files (*.yml *.yaml)"
        )
        if chosen:
            self.use_source(Path(chosen))
        else:
            self.empty.setChecked(True)
            self.use_source(None)

    def use_source(self, source: Path | None) -> None:
        self.source = source
        self.source_label.setText("copied from {}".format(source) if source else "")
        self.show_target()

    def occupied(self) -> bool:
        return any(self.main.project.directory.iterdir())

    def target(self) -> Path:
        directory = self.main.project.directory
        return directory / self.subfolder.text().strip() if self.occupied() else directory

    def show_target(self) -> None:
        occupied = self.occupied()
        self.subfolder.setVisible(occupied)
        target = self.target()
        ready = not occupied or (bool(self.subfolder.text().strip()) and not target.exists())
        self.target_label.setText(
            "World goes to {}".format(breakable(target / WORLD_FILE)) if ready else "This folder is not empty: name a new subfolder"
        )
        self.create_button.setEnabled(ready and not self.main.busy)

    def create(self) -> None:
        target = self.target()
        target.mkdir(parents=True, exist_ok=True)
        world = target / WORLD_FILE
        if self.existing.isChecked() and self.source:
            shutil.copyfile(self.source, world)
            sh.logger.info("Wrote %s, a copy of %s", world, self.source)
        else:
            sh.services.BaseService.new_world(world, empty=self.empty.isChecked())
        self.main.open_directory(target)
        self.main.show_page("objects")
