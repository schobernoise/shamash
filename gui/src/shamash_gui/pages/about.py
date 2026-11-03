import platform
from importlib import metadata
from pathlib import Path

import PySide6
from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QLabel, QPushButton, QTextBrowser, QVBoxLayout, QWidget

import shamash as sh

from shamash_gui import update
from shamash_gui.widgets import back_button

HERE = Path(__file__).resolve().parent.parent
GUIDE = HERE / "guide.md"
FONT_LICENCE = HERE / "fonts" / "LICENSE-3270.txt"
ICON_CREDITS = HERE / "icons" / "CREDITS.md"
LOGO = HERE / "logo" / "logo-yellow.svg"
LOGO_SIZE = 96
SAMPLE_ATTRIBUTION = Path(sh.__file__).resolve().parent / "data" / "ATTRIBUTION.md"
DISTRIBUTIONS = ("shamash-gui", "shamash-core", "shamash-orogen", "naturedynamics")
REPOSITORIES = (
    ("shamash", "https://codeberg.org/schobernoise/shamash"),
    ("naturedynamics", "https://codeberg.org/schobernoise/naturedynamics"),
)


def version(distribution: str) -> str:
    try:
        return metadata.version(distribution)
    except metadata.PackageNotFoundError:
        return "not installed"


def about_text() -> str:
    versions = "\n".join(
        "- {}: {}".format(name, version(name)) for name in DISTRIBUTIONS
    )
    links = "\n".join("- [{}]({})".format(name, url) for name, url in REPOSITORIES)
    return "\n\n".join(
        [
            "## Versions\n\n{}\n- PySide6 (Qt): {}\n- Python: {}".format(
                versions, PySide6.__version__, platform.python_version()
            ),
            GUIDE.read_text(encoding="utf-8"),
            "## Credits\n\nThe interface font is IBM 3270 (Nerd Font build), under the "
            "licence it ships with:\n\n```\n{}\n```".format(
                FONT_LICENCE.read_text(encoding="utf-8").strip()
            ),
            ICON_CREDITS.read_text(encoding="utf-8"),
            SAMPLE_ATTRIBUTION.read_text(encoding="utf-8"),
            "## Code\n\n{}".format(links),
        ]
    )


class AboutPage(QWidget):
    def __init__(self, main):
        super().__init__()
        self.main = main
        self.available = None
        self.check_button = QPushButton("check for updates", clicked=self.check)
        self.install_button = QPushButton(visible=False, clicked=self.install)
        self.guide_button = QPushButton("← guide", visible=False, clicked=self.show_guide)
        self.text = QTextBrowser(openExternalLinks=True, objectName="about")
        self.text.setMarkdown(about_text())
        layout = QVBoxLayout(self)
        layout.addWidget(back_button(main))
        layout.addWidget(QLabel("About", objectName="heading"))
        logo = QLabel(alignment=Qt.AlignmentFlag.AlignCenter)
        logo.setPixmap(QIcon(str(LOGO)).pixmap(LOGO_SIZE, LOGO_SIZE))
        layout.addWidget(logo)
        layout.addWidget(self.check_button)
        layout.addWidget(self.install_button)
        layout.addWidget(self.guide_button)
        layout.addWidget(self.text, 1)

    def show_docs(self, page: Path) -> None:
        self.text.setMarkdown(page.read_text(encoding="utf-8"))
        self.guide_button.show()

    def show_guide(self) -> None:
        self.text.setMarkdown(about_text())
        self.guide_button.hide()

    def check(self) -> None:
        self.main.run_job("check for updates", self.find_release, then=self.offer, rebuild=False)

    def find_release(self) -> None:
        self.available = update.check()

    def offer(self) -> None:
        self.install_button.setText("update to {}".format(self.available))
        self.install_button.setVisible(self.available is not None)

    def install(self) -> None:
        self.main.run_job("update shamash", self.replace_executables, then=self.installed, rebuild=False)

    def replace_executables(self) -> None:
        self.available = update.install("shamash-gui")

    def installed(self) -> None:
        self.install_button.setVisible(False)
        if self.available is not None:
            sh.logger.info("restart shamash-gui to use %s", self.available)

    def show_project(self, project) -> None:
        for button in (self.check_button, self.install_button):
            button.setEnabled(not self.main.busy)
