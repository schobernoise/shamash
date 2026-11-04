import logging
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
ICONS = Path(__file__).parent / "icons"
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


def stylesheet() -> str:
    return STYLE.read_text(encoding="utf-8").replace("@ICONS@", ICONS.as_posix())


def use_bundled_font(app: QApplication) -> None:
    font_id = QFontDatabase.addApplicationFont(str(FONT))
    if font_id < 0:
        raise RuntimeError("bundled font missing: {}".format(FONT))
    app.setFont(QFont(QFontDatabase.applicationFontFamilies(font_id)[0], FONT_SIZE))


def log_uncaught(kind, error, trace) -> None:
    traceback.print_exception(kind, error, trace)
    sh.logger.error("uncaught %s", kind.__name__, exc_info=(kind, error, trace))


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("shamash")
    app.setWindowIcon(QIcon(str(ICON)))
    use_bundled_font(app)
    app.setStyleSheet(stylesheet())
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
