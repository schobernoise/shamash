import logging
import os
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


def program_environment() -> dict:
    env = launchers.host_environment()
    for variable, program in (("QGIS_PYTHON", launchers.qgis_python()), ("BLENDER", launchers.find("blender"))):
        if program:
            env[variable] = program
    inkscape = launchers.find("inkscape")
    if inkscape:
        env["PATH"] = os.pathsep.join((os.path.dirname(inkscape), env.get("PATH", "")))
    return env


def build(directory: Path, names=None):
    def run(path: Path) -> None:
        sh.services.BuildService(run=run_streamed, env=program_environment()).build(path, names)

    return in_project(directory, run)
