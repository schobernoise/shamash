import logging
import sys

from qworldcreator.core.config import settings

logger = logging.getLogger(__name__)


def configure_logging() -> None:
    """Configure the root logger's handlers and level from core.config.settings.

    Always streams to stdout; also adds a FileHandler if
    settings.log_file is set. Level comes from settings.log_level,
    falling back to INFO for an unrecognized name.
    """
    handlers: list[logging.Handler] = [logging.StreamHandler(sys.stdout)]
    if settings.log_file:
        handlers.append(logging.FileHandler(settings.log_file))

    logging.basicConfig(
        level=getattr(logging, settings.log_level.upper(), logging.INFO),
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        handlers=handlers,
    )
