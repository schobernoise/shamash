from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

import shamash as sh

LAYERS = ("refresh", "export", "georeference", "qgis-inputs", "qgis", "blender-inputs", "blender")
OF_OTHER_PROGRAMS = ("export", "georeference", "qgis-inputs", "qgis", "blender-inputs", "blender")
PROGRAMS = {"INKSCAPE": "inkscape", "QGIS_PYTHON": "python3", "BLENDER": "blender"}


def host_environment() -> dict:
    env = dict(os.environ)
    if not getattr(sys, "frozen", False):
        return env
    original = env.pop("LD_LIBRARY_PATH_ORIG", None)
    env.pop("LD_LIBRARY_PATH", None)
    if original is not None:
        env["LD_LIBRARY_PATH"] = original
    return env


def run_logged(command: list, cwd: Path, env: dict) -> None:
    process = subprocess.Popen(
        command, cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True
    )
    for line in process.stdout:
        sh.logger.info("%s", line.rstrip())
    if process.wait() != 0:
        raise subprocess.CalledProcessError(process.returncode, command)


def exported(directory: Path, body_id: str) -> list:
    return [directory / body_id / "map.png"] + [
        directory / body_id / "{}.png".format(name) for name in sh.services.svg.CHANNELS
    ]


def needs_export(directory: Path, body_id: str) -> bool:
    drawn = sh.services.cartography.painting_path(directory, body_id).stat().st_mtime
    return any(not png.is_file() or png.stat().st_mtime < drawn for png in exported(directory, body_id))


def newest(directory: Path, manifest: dict, own: list) -> float:
    read = [
        path
        for body_id in manifest["bodies"]
        for path in (directory / body_id).rglob("*")
        if path.is_file()
        and not path.name.endswith(".aux.xml")
        and not path.name.startswith(sh.services.cartography.MANIFEST)
        and not path.is_relative_to(sh.services.cartography.qgis_folder(directory, body_id))
    ]
    return max(path.stat().st_mtime for path in read + own)


def current(outputs: list, directory: Path, manifest: dict, own: list) -> bool:
    return all(path.is_file() for path in outputs) and min(
        path.stat().st_mtime for path in outputs
    ) > newest(directory, manifest, own)


def export_commands(directory: Path, manifest: dict, inkscape: str) -> list:
    commands = []
    for body_id, body in manifest["bodies"].items():
        if sh.services.photoshop.painter(body) == "photoshop" or not needs_export(directory, body_id):
            continue
        grey = sh.services.cartography.snapped_elevation(body_id, body["elevation"])[1]
        svg = sh.services.cartography.template_path(directory, body_id).relative_to(directory).as_posix()
        hide = ",".join(sh.services.svg.generated_layers(sh.services.svg.read(directory / svg)))
        commands.append([
            inkscape,
            svg,
            "--actions=select-by-id:{};object-set-attribute:style,display:none;select-clear;"
            "export-area-page;export-filename:{}/map.png;export-do".format(hide, body_id),
        ])
        for name in sh.services.svg.CHANNELS:
            extra = (
                "export-png-color-mode:Gray_16;export-background:#{0:02X}{0:02X}{0:02X};"
                "export-background-opacity:1;".format(grey)
                if name == "height"
                else ""
            )
            commands.append([
                inkscape,
                svg,
                "--actions=select-by-id:channel-{n};object-set-attribute:style,display:inline;"
                "select-clear;export-id:channel-{n};export-id-only;export-area-page;{extra}"
                "export-filename:{body}/{n}.png;export-do".format(n=name, extra=extra, body=body_id),
            ])
    return commands


class BuildService:
    def __init__(self, run=run_logged, env: dict | None = None):
        self.run = run
        self.env = host_environment() if env is None else dict(env)

    def steps(self, incremental: bool = False) -> list:
        cartography = sh.services.CartographyService()
        return [
            ("tectonics", "reconstruct tectonics", sh.services.TectonicsService().prepare),
            ("refresh", "redraw shamash's layers", cartography.refresh),
            ("terrain", "build terrain", sh.services.TerrainService().build),
            ("climate", "simulate climate", sh.services.ClimateService().build),
            ("erosion", "erode", sh.services.ErosionService().build),
            ("hydrology", "route rivers and lakes", sh.services.HydrologyService().build),
            ("deserts", "find sand seas", sh.services.DesertService().build),
            ("networks", "place cities and roads", sh.services.NetworkService().build),
            ("texture", "paint texture", sh.services.TextureService().build),
            ("export", "export PNGs from Inkscape or Photoshop", self.export),
            ("georeference", "georeference PNGs", cartography.georeference_exports),
            ("qgis-inputs", "write QGIS inputs", cartography.write_qgis),
            ("qgis", "build QGIS projects", lambda d: self.qgis(d, incremental)),
            ("blender-inputs", "write Blender inputs", sh.services.SceneService().write_blender),
            ("blender", "build Blender scene", lambda d: self.blender(d, incremental)),
        ]

    def build(self, directory: Path, names=None) -> None:
        steps = self.steps(incremental=names is not None)
        unknown = sorted(set(names or ()) - {name for name, _, _ in steps})
        if unknown:
            raise ValueError("no build step {}; the steps are {}".format(", ".join(unknown), ", ".join(n for n, _, _ in steps)))
        chosen = [step for step in steps if step[0] in names] if names is not None else [
            step for step in steps if step[0] not in OF_OTHER_PROGRAMS
        ]
        for number, (name, label, action) in enumerate(chosen, 1):
            sh.logger.info("[%d/%d] %s", number, len(chosen), label)
            action(directory)

    def program(self, variable: str) -> str:
        found = shutil.which(self.env.get(variable) or PROGRAMS[variable], path=self.env.get("PATH"))
        if found is None:
            raise FileNotFoundError(
                "{} not found: install it, put it on PATH or set {}".format(PROGRAMS[variable], variable)
            )
        return found

    def export(self, directory: Path) -> None:
        manifest = sh.services.cartography.read_manifest(directory)
        photoshop = [b for b, body in manifest["bodies"].items() if sh.services.photoshop.painter(body) == "photoshop"]
        for body_id in photoshop:
            if not sh.services.photoshop.psd_path(directory, body_id).is_file():
                sh.logger.warning("%s paints in Photoshop but has no map.psd yet: run the refresh step", body_id)
        painted = [
            body_id
            for body_id in photoshop
            if sh.services.photoshop.psd_path(directory, body_id).is_file() and needs_export(directory, body_id)
        ]
        for body_id in painted:
            for path in sh.services.photoshop.export(directory, body_id, manifest["bodies"][body_id]):
                sh.logger.info("Exported %s", path.relative_to(directory).as_posix())
        inkscape = any(sh.services.photoshop.painter(b) == "inkscape" for b in manifest["bodies"].values())
        commands = export_commands(directory, manifest, self.program("INKSCAPE")) if inkscape else []
        if not commands and not painted:
            sh.logger.info("every map is exported already")
        for command in commands:
            self.run(command, directory, self.env)

    def qgis(self, directory: Path, incremental: bool = False) -> None:
        manifest = sh.services.cartography.read_manifest(directory)
        for body_id in manifest["bodies"]:
            self.qgis_body(directory, manifest, body_id, incremental)

    def qgis_body(self, directory: Path, manifest: dict, body_id: str, incremental: bool) -> None:
        if not (directory / body_id / "map.png").is_file():
            sh.logger.info("the QGIS project of %s waits for its first export", body_id)
            return
        folder = sh.services.cartography.qgis_folder(directory, body_id)
        own = [folder / "project.json", folder / "build_project.py"]
        if incremental and current([folder / "{}.qgz".format(body_id)], directory, manifest, own):
            sh.logger.info("the QGIS project of %s is newer than everything it reads", body_id)
            return
        script = (folder / "build_project.py").relative_to(directory).as_posix()
        command = [self.program("QGIS_PYTHON"), script, "--overwrite"]
        self.run(command, directory, {**self.env, "QT_QPA_PLATFORM": "offscreen"})

    def blender(self, directory: Path, incremental: bool = False) -> None:
        manifest = sh.services.cartography.read_manifest(directory)
        own = [directory / "blender" / "scene.json", directory / "blender" / "build_scene.py"]
        if incremental and current([directory / "blender" / "scene.blend"], directory, manifest, own):
            sh.logger.info("the Blender scene is newer than everything it reads")
            return
        command = [self.program("BLENDER"), "-b", "--python-exit-code", "1", "-P", "blender/build_scene.py", "--", "--overwrite"]
        self.run(command, directory, self.env)
