from __future__ import annotations

import argparse
from typing import Sequence

import shamash as sh


def parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    """Parse CLI args."""
    parser = argparse.ArgumentParser(prog=sh.settings.app_name)
    parser.add_argument(
        "-e",
        "--export",
        metavar="PATH",
        default=None,
        help="Export the loaded world to PATH in the selected format.",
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
        "-f",
        "--format",
        choices=sh.services.formats.FORMATS,
        default="yaml",
        help="Output notation for -e and -p. csv is a flat row per scalar "
        "and does not reload with -w; yaml and json do.",
    )
    parser.add_argument(
        "-p",
        "--print",
        dest="print_world",
        action="store_true",
        help="Print the loaded world to stdout, identical to -e output.",
    )
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    sh.settings.log_to_file = args.log
    sh.utils.configure_logging()

    try:
        sh.logger.info(
            "Starting %s v%s", sh.settings.app_name, sh.settings.get_version()
        )

        sh.services.BaseService().run(
            export_path=args.export,
            input_path=args.worldfile,
            initialize_path=args.init,
            print_world=args.print_world,
            fmt=args.format,
        )

        sh.logger.info("EXIT SUCCESSFUL")
        return 0
    except Exception:
        # Without this the CLI exits 1 with no output at all — no stdout, no
        # log line, no traceback — and every failure inside run() looks
        # identical. Goes to stderr, so `shamash -p > world.yml` stays clean.
        sh.logger.exception("EXIT FAILED")
        return 1
