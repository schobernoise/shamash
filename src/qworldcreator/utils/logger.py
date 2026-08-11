import logging
import sys

from qworldcreator.core.config import settings

logger = logging.getLogger(__name__)


class _DefaultAppFields(logging.Filter):
    """Ensures status_code/error_code/traceback exist on every record,
    so the format string doesn't KeyError on plain log calls without extra=."""

    def filter(self, record: logging.LogRecord) -> bool:
        if not hasattr(record, "status_code"):
            record.status_code = "-"
        if not hasattr(record, "error_code"):
            record.error_code = "-"
        if not hasattr(record, "traceback"):
            record.traceback = "-"
        return True


def configure_logging() -> None:
    """Configure the root logger's handlers and level from core.config.settings.

    Logs go to stderr so stdout carries only the program's actual output —
    the CLI's -p/--print writes the world as YAML there, and mixing log
    lines in would make `qworldcreator -p > world.yml` produce a file that
    doesn't parse.
    """
    handlers: list[logging.Handler] = [logging.StreamHandler(sys.stderr)]
    if settings.log_to_file:
        handlers.append(logging.FileHandler(settings.log_file))

    formatter = logging.Formatter(
        "%(asctime)s - %(status_code)s - %(error_code)s - %(levelname)s - %(message)s - %(traceback)s"
    )
    for handler in handlers:
        handler.setFormatter(formatter)
        handler.addFilter(_DefaultAppFields())

    logging.basicConfig(
        level=getattr(logging, settings.log_level.upper(), logging.INFO),
        handlers=handlers,
        force=True,
    )
