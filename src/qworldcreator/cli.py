from __future__ import annotations

import logging
import sys
from typing import Sequence

from .core.config import settings
from .core.exceptions import AppError
from .services.base_service import BaseService

logger = logging.getLogger(__name__)


def configure_logging() -> None:
    handlers: list[logging.Handler] = [logging.StreamHandler(sys.stdout)]
    if settings.log_file:
        handlers.append(logging.FileHandler(settings.log_file))

    logging.basicConfig(
        level=getattr(logging, settings.log_level.upper(), logging.INFO),
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        handlers=handlers,
    )


def main(argv: Sequence[str] | None = None) -> int:
    _ = argv
    configure_logging()

    try:
        logger.info("Starting %s v%s", settings.app_name, settings.get_version())

        result = BaseService().run()

        logger.info("Application completed successfully: %s", result)
        return 0
    except AppError as exc:
        logger.error("Application error: %s", exc)
        return 1
    except KeyboardInterrupt:
        logger.info("Application interrupted by user")
        return 130
    except Exception:
        logger.exception("Unexpected error")
        return 1
