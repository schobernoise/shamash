from __future__ import annotations

import argparse
from typing import Sequence

from qworldcreator.utils.logger import configure_logging, logger

from .core.config import settings
from .core.exceptions import AppError
from .services.base_service import BaseService


def parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    """Parse CLI args.

    -e/--export PATH: after loading the world, also write it back out as
    YAML (same shape as data/default.yml) to PATH, via
    BaseService.run(export_path=...) -> QWorldloader.export.
    """
    parser = argparse.ArgumentParser(prog=settings.app_name)
    parser.add_argument(
        "-e",
        "--export",
        metavar="PATH",
        default=None,
        help="Export the loaded world as YAML to PATH",
    )
    parser.add_argument(
        "-w",
        "--worldfile",
        metavar="PATH",
        default=None,
        help="Input Path of a World YAML File.",
    )
    parser.add_argument(
        "-i",
        "--init",
        metavar="PATH",
        default=None,
        help="Input Path of a new World YAML file to initialize.",
    )
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    configure_logging()

    try:
        logger.info("Starting %s v%s", settings.app_name, settings.get_version())

        BaseService().run(export_path=args.export, input_path=args.worldfile)

        logger.info("EXIT SUCCESSFUL")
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
