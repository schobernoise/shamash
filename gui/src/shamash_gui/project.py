import dataclasses
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QFileSystemWatcher, QObject, QTimer, Signal

import shamash as sh

WORLD_FILE = sh.services.cartography.WORLD_FILE
STALE_REASONS = {
    "world changed": "the layers were not drawn from this world.yml yet: they are redrawn by themselves",
    "drawings not exported": "an SVG is newer than its PNGs: the export runs by itself",
}


@dataclass(frozen=True)
class Project:
    directory: Path
    manifest: dict | None = None
    world: Path | None = None
    error: str | None = None
    world_error: str | None = None
    planet: str | None = None

    @property
    def editable(self) -> bool:
        return self.world is not None and self.world_error is None

    @property
    def is_project(self) -> bool:
        return self.manifest is not None

    @property
    def state(self) -> str:
        return "mapped" if self.manifest else "world" if self.world else "empty"

    @property
    def bodies(self) -> list:
        return list(self.manifest["bodies"]) if self.manifest else []

    def svg(self, body_id: str) -> Path:
        return sh.services.cartography.template_path(self.directory, body_id)

    def qgz(self, body_id: str) -> Path:
        return sh.services.cartography.qgis_folder(self.directory, body_id) / "{}.qgz".format(body_id)

    @property
    def blend(self) -> Path:
        return self.directory / "blender" / "scene.blend"

    @property
    def drawn_worlds(self) -> set:
        return {(entry.get("refreshed") or {}).get("world") for entry in self.manifest["bodies"].values()} if self.manifest else set()

    @property
    def watched(self) -> list:
        svgs = [self.svg(body_id) for body_id in self.bodies]
        areas = [sh.services.areas.areas_path(self.directory, body_id) for body_id in self.bodies]
        cities = [sh.services.networks.fixed_cities_path(self.directory, body_id) for body_id in self.bodies]
        manifests = [sh.services.cartography.manifest_path(self.directory, body_id) for body_id in self.bodies]
        return [*manifests, *svgs, *areas, *cities] + ([self.world] if self.world else [])

    @property
    def stale(self) -> list:
        reasons = []
        if self.is_project and self.world and self.world.is_file():
            if self.drawn_worlds != {sh.services.cartography.world_digest(self.world)}:
                reasons.append("world changed")
        if any(newer(self.svg(b), self.directory / b / "map.png") for b in self.bodies):
            reasons.append("drawings not exported")
        return reasons

    @property
    def mismatches(self) -> list:
        return [m for b in self.bodies for m in sh.services.variants.mismatches(self.directory, b)] if self.manifest else []


def newer(source: Path, derived: Path) -> bool:
    return source.is_file() and (not derived.is_file() or source.stat().st_mtime > derived.stat().st_mtime)


def load(directory: Path) -> Project:
    return checked(unchecked(directory))


def checked(project: Project) -> Project:
    if project.world is None:
        return project
    try:
        with sh.god.scope():
            sh.services.Worldloader().load(project.world)
            planet = shown_planet(project.manifest) if project.manifest else None
    except (sh.core.exceptions.AppError, ValueError, OSError) as error:
        return dataclasses.replace(project, world_error=str(error))
    return dataclasses.replace(project, planet=planet)


def shown_planet(manifest: dict) -> str:
    try:
        return sh.services.cartography.mapped_planet(manifest)
    except sh.core.exceptions.MapProjectError:
        return next(iter(manifest["bodies"]))


def unchecked(directory: Path) -> Project:
    single_file = (directory / sh.services.cartography.MANIFEST).is_file()
    if not single_file and not sh.services.cartography.mapped_bodies(directory):
        world = directory / WORLD_FILE
        if world.is_file():
            return Project(directory, world=world, error="no map yet")
        return Project(directory, error="no world yet")
    try:
        manifest = sh.services.cartography.read_manifest(directory)
        world = sh.services.cartography.project_world(directory)
    except sh.core.exceptions.MapProjectError as error:
        return Project(directory, error=str(error))
    return Project(directory, manifest, world)


class ProjectWatcher(QObject):
    changed = Signal()

    def __init__(self):
        super().__init__()
        self.watcher = QFileSystemWatcher()
        self.debounce = QTimer(singleShot=True, interval=200, timeout=self.changed.emit)
        self.watcher.fileChanged.connect(self.debounce.start)
        self.watcher.directoryChanged.connect(self.debounce.start)

    def watch(self, project: Project) -> None:
        current = self.watcher.files() + self.watcher.directories()
        if current:
            self.watcher.removePaths(current)
        files = [p for p in project.watched if p.is_file()]
        directories = {project.directory} | {p.parent for p in files}
        self.watcher.addPaths([str(p) for p in files] + [str(d) for d in directories])
