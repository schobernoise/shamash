import logging
import re
import subprocess
from pathlib import Path

from PySide6.QtCore import QThread

import shamash as sh

from shamash_gui import launchers


class Job(QThread):
    def __init__(self, description: str, action):
        super().__init__()
        self.description = description
        self.action = action
        self.ok = False

    def run(self):
        try:
            self.action()
        except Exception:
            sh.logger.exception("%s failed", self.description)
            return
        self.ok = True


def in_project(directory: Path, action):
    def run():
        world = sh.services.cartography.project_world(directory)
        with sh.god.scope():
            sh.services.Worldloader().load(world or sh.services.BaseService.default_world_path())
            action(directory)

    return run


CLI_RECORD = re.compile(
    r"^\d{4}-\d\d-\d\d [\d:,]+ - (?:.*? - )*?(DEBUG|INFO|WARNING|ERROR|CRITICAL) - (.*) - (?:(?! - ).)*$"
)


def relog(line: str) -> None:
    record = CLI_RECORD.match(line)
    if record:
        sh.logger.log(getattr(logging, record[1]), "%s", record[2])
    else:
        sh.logger.info("%s", line)


def run_streamed(command: list, cwd: Path, env: dict) -> None:
    process = subprocess.Popen(
        command,
        cwd=cwd,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        creationflags=launchers.NO_WINDOW,
    )
    for line in process.stdout:
        relog(line.rstrip())
    if process.wait() != 0:
        raise subprocess.CalledProcessError(process.returncode, command)


def rebuild(directory: Path):
    def run():
        in_project(directory, sh.services.CartographyService().refresh)()
        in_project(directory, sh.services.CartographyService().write_qgis)()
        manifest = sh.services.cartography.read_manifest(directory)
        if not any((directory / body / "map.png").is_file() for body in manifest["bodies"]):
            sh.logger.info("QGIS projects wait for the first export: Generate World Map")
            return
        python = launchers.qgis_python()
        if python is None:
            sh.logger.warning("QGIS's Python not found; set QGIS_PYTHON to rebuild the QGIS projects")
            return
        environment = {**launchers.host_environment(), "QT_QPA_PLATFORM": "offscreen"}
        run_streamed([python, "qgis/build_project.py", "--overwrite"], directory, environment)

    return run
