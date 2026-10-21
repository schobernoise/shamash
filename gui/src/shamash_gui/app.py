import logging
import os
import sys
import traceback
from pathlib import Path

from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QFont, QFontDatabase, QIcon
from PySide6.QtWidgets import QApplication

import shamash as sh

from shamash_gui.window import Window

FONT = Path(__file__).parent / "fonts" / "3270NerdFontMono-Regular.ttf"
STYLE = Path(__file__).parent / "style.qss"
ICON = Path(__file__).parent / "logo" / "icon.png"
FONT_SIZE = 10


class LogRelay(QObject, logging.Handler):
    line = Signal(str, str)

    def __init__(self):
        QObject.__init__(self)
        logging.Handler.__init__(self, logging.INFO)

    def emit(self, record):
        message = record.getMessage()
        if record.exc_info:
            message = "{}: {}".format(message, record.exc_info[1])
        self.line.emit(record.levelname, message)


def use_bundled_font(app: QApplication) -> None:
    font_id = QFontDatabase.addApplicationFont(str(FONT))
    if font_id < 0:
        raise RuntimeError("bundled font missing: {}".format(FONT))
    app.setFont(QFont(QFontDatabase.applicationFontFamilies(font_id)[0], FONT_SIZE))


def point_build_scripts_at_cli() -> None:
    if not getattr(sys, "frozen", False):
        return
    cli = Path(sys.executable).with_name("shamash.exe" if sys.platform == "win32" else "shamash")
    if not cli.is_file():
        raise RuntimeError("{} is missing: shamash-gui writes it into each project's build.sh".format(cli))
    os.environ["SHAMASH_EXECUTABLE"] = str(cli)


def log_uncaught(kind, error, trace) -> None:
    traceback.print_exception(kind, error, trace)
    sh.logger.error("uncaught %s", kind.__name__, exc_info=(kind, error, trace))


def main() -> int:
    point_build_scripts_at_cli()
    app = QApplication(sys.argv)
    app.setApplicationName("shamash")
    app.setWindowIcon(QIcon(str(ICON)))
    use_bundled_font(app)
    app.setStyleSheet(STYLE.read_text(encoding="utf-8"))
    sh.utils.configure_logging()
    relay = LogRelay()
    sh.logger.addHandler(relay)
    window = Window(Path(sys.argv[1]) if len(sys.argv) > 1 else Path.cwd())
    relay.line.connect(window.log)
    sys.excepthook = log_uncaught
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
