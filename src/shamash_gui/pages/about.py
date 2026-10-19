import platform
from importlib import metadata
from pathlib import Path

import PySide6
from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QLabel, QTextBrowser, QVBoxLayout, QWidget

import shamash as sh

from shamash_gui.widgets import back_button

HERE = Path(__file__).resolve().parent.parent
GUIDE = HERE / "guide.md"
FONT_LICENCE = HERE / "fonts" / "LICENSE-3270.txt"
ICON_CREDITS = HERE / "icons" / "CREDITS.md"
LOGO = HERE / "logo" / "logo-yellow.svg"
LOGO_SIZE = 96
SAMPLE_ATTRIBUTION = Path(sh.__file__).resolve().parent / "data" / "sample" / "ATTRIBUTION.md"
DISTRIBUTIONS = ("shamash-gui", "shamash-core", "shamash-orogen", "naturedynamics")
REPOSITORIES = (
    ("shamash-core", "https://codeberg.org/schobernoise/shamash-core"),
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
        self.text = QTextBrowser(openExternalLinks=True, objectName="about")
        self.text.setMarkdown(about_text())
        layout = QVBoxLayout(self)
        layout.addWidget(back_button(main))
        layout.addWidget(QLabel("About", objectName="heading"))
        logo = QLabel(alignment=Qt.AlignmentFlag.AlignCenter)
        logo.setPixmap(QIcon(str(LOGO)).pixmap(LOGO_SIZE, LOGO_SIZE))
        layout.addWidget(logo)
        layout.addWidget(self.text, 1)

    def show_project(self, project) -> None:
        pass
