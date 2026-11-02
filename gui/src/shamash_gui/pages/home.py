from pathlib import Path

from PySide6.QtCore import QSize
from PySide6.QtWidgets import QFileDialog, QFrame, QHBoxLayout, QLabel, QLineEdit, QPushButton, QVBoxLayout, QWidget

import shamash as sh

from shamash_gui import launchers
from shamash_gui.project import STALE_REASONS
from shamash_gui.widgets import BodyChooser, ConfirmButton, scrolled, set_state, tinted_icon

WORLD_PAGES = {"objects", "about"}
ICONS = Path(__file__).resolve().parent.parent / "icons"
MENU_ICON_SIZE = 36


class AppCard(QFrame):
    def __init__(self, title: str, with_bodies: bool, on_open):
        super().__init__(objectName="app-card")
        self.open_button = QPushButton("open\n{}".format(title), clicked=on_open)
        self.body = BodyChooser(visible=with_bodies)
        self.status = QLabel(objectName="app-status")
        layout = QVBoxLayout(self)
        for widget in (self.open_button, self.body, self.status):
            layout.addWidget(widget)

    def show_file(self, path: Path | None, rebuilt: bool = False) -> None:
        exists = path is not None and path.is_file()
        self.status.setText("↻ reopen" if rebuilt else "● built" if exists else "○ not built")
        self.status.setToolTip("rebuilt since you opened it: reopen to see the change" if rebuilt else "")
        set_state(self.status, "bad" if rebuilt else "ok" if exists else "missing")


class HomePage(QWidget):
    def __init__(self, main):
        super().__init__()
        self.main = main
        self.path_field = QLineEdit(placeholderText="a folder: type or paste its path, Enter opens it")
        self.path_field.returnPressed.connect(self.open_typed)
        self.choose_button = QPushButton("browse", clicked=self.choose_folder)
        self.indicator = QLabel(wordWrap=True, objectName="indicator")
        self.stale_label = QLabel(wordWrap=True, objectName="stale")
        self.qgis = AppCard("QGIS", True, self.open_qgis)
        self.inkscape = AppCard("Inkscape", True, self.open_inkscape)
        self.blender = AppCard("Blender", False, self.open_blender)
        for card in (self.qgis, self.inkscape):
            card.body.currentTextChanged.connect(lambda _: self.show_files())
        self.init_button = QPushButton("new world", clicked=lambda: main.show_page("init"))
        self.map_button = QPushButton("map a body", clicked=lambda: main.show_page("mapping"))
        self.edit_button = QPushButton("edit world file", clicked=self.edit_world)
        self.refresh_button = ConfirmButton(
            "refresh",
            lambda: main.rebuild(),
            lambda: [main.inkscape_warning()],
            toolTip="redraw shamash's layers and scripts, rebuild the QGIS projects",
        )
        self.menu_buttons = {
            name: QPushButton(
                title.replace("&", "&&"),
                objectName="menu",
                icon=tinted_icon(ICONS / "{}.svg".format(name), MENU_ICON_SIZE),
                iconSize=QSize(MENU_ICON_SIZE, MENU_ICON_SIZE),
                clicked=lambda _=False, name=name: main.show_page(name),
            )
            for title, name in main.menu
        }
        cards = QHBoxLayout()
        for card in (self.qgis, self.inkscape, self.blender):
            cards.addWidget(card)
        content = QWidget()
        scroll = scrolled(content)
        QVBoxLayout(self).addWidget(scroll)
        layout = QVBoxLayout(content)
        folder = QHBoxLayout()
        folder.addWidget(self.path_field, 1)
        folder.addWidget(self.choose_button)
        layout.addLayout(folder)
        for widget in (self.indicator, self.stale_label):
            layout.addWidget(widget)
        layout.addLayout(cards)
        for widget in (self.init_button, self.map_button, self.edit_button, self.refresh_button, self.refresh_button.warning):
            layout.addWidget(widget)
        layout.addSpacing(16)
        for button in self.menu_buttons.values():
            layout.addWidget(button)
        layout.addStretch()

    def show_project(self, project) -> None:
        if not self.path_field.hasFocus():
            self.path_field.setText(str(project.directory))
        self.indicator.setText(
            {
                "mapped": "● mapped: {}".format(", ".join(project.bodies)),
                "world": "◐ world, no map yet: map a body once it has a planet",
                "empty": "○ no world here yet",
            }[project.state]
        )
        set_state(self.indicator, {"mapped": "ok", "world": "ok", "empty": "missing"}[project.state])
        self.stale_label.setText("   ".join("◐ {}".format(reason) for reason in project.stale))
        self.stale_label.setToolTip(
            "\n".join("{}: {}".format(reason, STALE_REASONS[reason]) for reason in project.stale)
        )
        self.stale_label.setVisible(bool(project.stale))
        for card in (self.qgis, self.inkscape):
            card.body.show_bodies(project.bodies)
        self.show_files()
        idle = not self.main.busy
        mapped = project.is_project and idle
        for widget in (self.qgis, self.inkscape, self.blender, self.refresh_button):
            widget.setEnabled(mapped)
        for name, button in self.menu_buttons.items():
            button.setEnabled(idle and (project.is_project or name in WORLD_PAGES and project.world is not None or name == "about"))
        self.edit_button.setEnabled(idle and project.world is not None)
        self.edit_button.setToolTip("" if project.world else "this project uses the built-in seed world")
        self.init_button.setVisible(project.state == "empty")
        self.map_button.setVisible(project.state == "world")
        for widget in (self.init_button, self.map_button, self.choose_button, self.path_field):
            widget.setEnabled(idle)

    def show_files(self) -> None:
        project = self.main.project
        qgis_body, inkscape_body = self.qgis.body.currentText(), self.inkscape.body.currentText()
        self.qgis.show_file(project.qgz(qgis_body) if qgis_body else None, "qgis" in self.main.rebuilt)
        self.inkscape.show_file(project.svg(inkscape_body) if inkscape_body else None)
        self.blender.show_file(project.blend if project.is_project else None, "blender" in self.main.rebuilt)

    def open_typed(self) -> None:
        folder = Path(self.path_field.text().strip()).expanduser()
        if not folder.is_dir():
            sh.logger.error("%s is not a folder", folder)
            return
        self.main.open_directory(folder)

    def choose_folder(self) -> None:
        chosen = QFileDialog.getExistingDirectory(self, "map project", str(self.main.project.directory))
        if chosen:
            self.main.open_directory(Path(chosen))

    def open_qgis(self) -> None:
        path = self.main.project.qgz(self.qgis.body.currentText())
        if not path.is_file():
            sh.logger.warning("no qgis/%s yet: Generate World Map > build everything", path.name)
            return
        self.launch("qgis", path)

    def open_inkscape(self) -> None:
        path = self.main.project.svg(self.inkscape.body.currentText())
        if not path.is_file():
            sh.logger.warning("no %s yet: refresh", path)
            return
        process = self.launch("inkscape", path)
        if process:
            self.main.inkscapes[path] = process

    def open_blender(self) -> None:
        path = self.main.project.blend
        if not path.is_file():
            sh.logger.warning("no blender/scene.blend yet: Generate World Map > build everything")
            return
        self.launch("blender", path)

    def launch(self, program: str, path: Path):
        try:
            process = launchers.launch(program, path)
        except FileNotFoundError as error:
            sh.logger.error("%s", error)
            return None
        self.main.programs[program] = process
        self.main.rebuilt.discard(program)
        self.show_files()
        return process

    def edit_world(self) -> None:
        launchers.open_with_system(self.main.project.world)
