import logging
import re
import sys

import shamash as sh

logger = logging.getLogger(__name__)

FORMAT = "%(asctime)s - %(status_code)s - %(error_code)s - %(levelname)s - %(message)s - %(traceback)s"
RECORD = re.compile(
    r"^\d{4}-\d\d-\d\d [\d:,]+ - (?:.*? - )*?(DEBUG|INFO|WARNING|ERROR|CRITICAL) - (.*) - (?:(?! - ).)*$"
)


class _DefaultAppFields(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        if not hasattr(record, "status_code"):
            record.status_code = "-"
        if not hasattr(record, "error_code"):
            record.error_code = "-"
        if not hasattr(record, "traceback"):
            record.traceback = "-"
        return True


def reporter(what: str = ""):
    def report(done: int, total: int, label: str | None = None) -> None:
        logger.info("(%d/%d) %s", done, total, label or what)

    return report


def parse_record(line: str) -> tuple[str, str] | None:
    record = RECORD.match(line)
    return (record[1], record[2]) if record else None


def configure_logging() -> None:
    handlers: list[logging.Handler] = [logging.StreamHandler(sys.stderr)]
    if sh.settings.log_to_file:
        handlers.append(logging.FileHandler(sh.settings.log_file))

    formatter = logging.Formatter(FORMAT)
    for handler in handlers:
        handler.setFormatter(formatter)
        handler.addFilter(_DefaultAppFields())

    logging.basicConfig(level=logging.WARNING, handlers=handlers, force=True)
    logging.getLogger("shamash").setLevel(
        getattr(logging, sh.settings.log_level.upper(), logging.INFO)
    )
