import logging
import sys

import shamash as sh

logger = logging.getLogger(__name__)


class _DefaultAppFields(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        if not hasattr(record, "status_code"):
            record.status_code = "-"
        if not hasattr(record, "error_code"):
            record.error_code = "-"
        if not hasattr(record, "traceback"):
            record.traceback = "-"
        return True


def configure_logging() -> None:
    handlers: list[logging.Handler] = [logging.StreamHandler(sys.stderr)]
    if sh.settings.log_to_file:
        handlers.append(logging.FileHandler(sh.settings.log_file))

    formatter = logging.Formatter(
        "%(asctime)s - %(status_code)s - %(error_code)s - %(levelname)s - %(message)s - %(traceback)s"
    )
    for handler in handlers:
        handler.setFormatter(formatter)
        handler.addFilter(_DefaultAppFields())

    logging.basicConfig(level=logging.WARNING, handlers=handlers, force=True)
    logging.getLogger("shamash").setLevel(
        getattr(logging, sh.settings.log_level.upper(), logging.INFO)
    )
