from __future__ import annotations

import argparse
from typing import Sequence

import mushkhushshu as mk


def parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    """Parse CLI args.

    -e/--export PATH: after loading the world, also write it back out as
    YAML (same shape as data/default.yml) to PATH, via
    BaseService.run(export_path=...) -> Worldloader.export.

    -l/--log: additionally log to settings.log_file (off by default,
    stdout-only otherwise) via utils.logger.configure_logging.

    -p/--print: write the loaded world to stdout as YAML. Rendered by
    Worldloader.dumps(), the same call -e writes to a file, so the two
    forms are byte-identical.
    """
    parser = argparse.ArgumentParser(prog=mk.settings.app_name)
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
    parser.add_argument(
        "-l",
        "--log",
        action="store_true",
        help="Also log to the logfile specified in settings (core.config.settings.log_file).",
    )
    parser.add_argument(
        "-p",
        "--print",
        dest="print_world",
        action="store_true",
        help="Print the loaded world to stdout as YAML, identical to -e output.",
    )
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    mk.settings.log_to_file = args.log
    mk.utils.configure_logging()

    try:
        mk.logger.info(
            "Starting %s v%s", mk.settings.app_name, mk.settings.get_version()
        )

        mk.services.BaseService().run(
            export_path=args.export,
            input_path=args.worldfile,
            initialize_path=args.init,
            print_world=args.print_world,
        )

        mk.logger.info("EXIT SUCCESSFUL")
        return 0
    except Exception:
        return 1
