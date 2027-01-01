from __future__ import annotations

import shutil
from pathlib import Path

from naturedynamics.astrophysics import planetary
import orogen.dem
import orogen.grid

import shamash as sh

IMAGE_ID = "shamash-terrain"
CONTINENT_LAYER = "continents"
RECONSTRUCTED = 0
KEPT_ON_OVERWRITE = ("dem.png", "dem_8bit.png", "relief.png", "dem.json")


def terrain_directory(directory: Path, body_id: str) -> Path:
    return sh.services.snapshots.folder(directory, body_id, "terrain")


def continents_path(directory: Path, body_id: str) -> Path:
    return directory / body_id / "continents.gpkg"


def holds_continents(directory: Path, body_id: str) -> bool:
    path = continents_path(directory, body_id)
    return path.is_file() and any(
        feature["geometry"]
        for feature in sh.services.tectonics.gpkg.read_layer(path, CONTINENT_LAYER)
    )


def drawn_continents(directory: Path, body_id: str) -> list:
    path = continents_path(directory, body_id)
    polygons = (
        [
            polygon
            for feature in sh.services.tectonics.gpkg.read_layer(path, CONTINENT_LAYER)
            for polygon in sh.services.tectonics.gpkg.polygons(feature["geometry"])
        ]
        if path.is_file()
        else []
    )
    if not polygons:
        raise sh.core.exceptions.MapProjectError(
            str(path),
            "holds no continents; draw them in QGIS's continents layer (`shamash "
            "map qgis` creates it) or set terrain.continents to 0",
        )
    return polygons


def uses_drawing(entry: dict) -> bool:
    settings = sh.services.cartography.placement(
        entry, "terrain", sh.services.cartography.TERRAIN
    )
    return settings["continents"] != RECONSTRUCTED


def newer_land(directory: Path, body_id: str, entry: dict, built: Path) -> str | None:
    modified = sh.services.pipeline.modified
    land = continents_path(directory, body_id)
    if not uses_drawing(entry) or (modified(land) or 0) <= modified(built):
        return None
    return "{} is newer".format(land.relative_to(directory).as_posix())


def changed_land(directory: Path, body_id: str, entry: dict) -> str | None:
    return newer_land(directory, body_id, entry, output(directory, body_id))


def current_dem(directory: Path, body_id: str, entry: dict) -> Path:
    terrain = terrain_directory(directory, body_id) / "dem.png"
    eroded = sh.services.erosion.erosion_directory(directory, body_id) / "dem.png"
    erosion = sh.services.cartography.placement(
        entry, "erosion", sh.services.cartography.EROSION
    )
    if (
        not sh.services.previews.previewed("terrain")
        and not sh.services.previews.moment_of(body_id)
        and erosion["duration"] > 0
        and eroded.is_file()
        and (not terrain.is_file() or eroded.stat().st_mtime > terrain.stat().st_mtime)
    ):
        return eroded
    return terrain


def imported_from(directory: Path, body_id: str) -> str | None:
    return orogen.dem.imported_from(terrain_directory(directory, body_id))


def missing(directory: Path, body_id: str, entry: dict) -> str | None:
    if sh.services.tectonics.reconstruction(directory, body_id) is None:
        return "no reconstructed snapshot: run `shamash map tectonics` first"
    return None


def output(directory: Path, body_id: str) -> Path:
    return terrain_directory(directory, body_id) / "dem.png"


def grown(done: int, total: int, label: str = "Myr of ranges grown") -> None:
    sh.logger.info("(%d/%d) %s", done, total, label)


def dem_grid(dem: Path, heights) -> orogen.grid.Grid:
    height, width = heights.shape
    if width != 2 * height:
        raise sh.core.exceptions.MapProjectError(
            str(dem),
            "is {} x {} px, not 2:1; set a terrain.resolution that divides 180 "
            "degrees and rebuild it with `shamash map terrain`".format(width, height),
        )
    return orogen.grid.Grid(180 / height)


class TerrainService:

    def build(self, directory: Path, areas=None, overwrite: bool = False) -> list:
        manifest = sh.services.cartography.read_manifest(directory)
        sources = {
            body_id: sh.services.tectonics.reconstruction(directory, body_id)
            for body_id, entry in manifest["bodies"].items()
            if not missing(directory, body_id, entry)
        }
        if not sources:
            sh.logger.warning(
                "%s: no body has a reconstructed snapshot; run `shamash map "
                "tectonics` first",
                directory,
            )
            return []
        built = [
            body_id
            for body_id in sources
            if overwrite or not self._keeps_import(directory, body_id)
        ]
        for body_id in built:
            entry = manifest["bodies"][body_id]
            area = sh.services.areas.chosen_area(entry, "terrain", body_id, areas)
            self._build_body(directory, body_id, entry, sources[body_id], area)
        return built

    def _keeps_import(self, directory: Path, body_id: str) -> bool:
        source = imported_from(directory, body_id)
        if source:
            sh.logger.info(
                "%s keeps its DEM imported from %s; `shamash map terrain "
                "--overwrite` builds over it and keeps it as dem.png.bak",
                body_id,
                source,
            )
        return source is not None

    def _build_body(self, directory, body_id, entry, tectonics, area=0) -> None:
        cartography = sh.services.CartographyService()
        body = sh.god.summons(body_id)
        settings = sh.services.cartography.placement(
            entry, "terrain", sh.services.cartography.TERRAIN
        )
        elevation = sh.services.cartography.snapped_elevation(
            body_id, entry["elevation"]
        )[0]
        out = terrain_directory(directory, body_id)
        if imported_from(directory, body_id):
            for name in KEPT_ON_OVERWRITE:
                if (out / name).is_file():
                    shutil.copy2(out / name, out / (name + ".bak"))
        fresh = bool(settings["fresh"])
        if fresh and not settings["clip"]:
            area = 0
        polygons = sh.services.areas.area_polygons(directory, body_id, area)
        continents = (
            None
            if settings["continents"] == RECONSTRUCTED
            else drawn_continents(directory, body_id)
        )
        sh.logger.info(
            "%s: building the terrain of %s %s%s, on %s",
            body_id,
            tectonics,
            sh.services.areas.described(directory, body_id, area),
            "" if polygons is None else " as a new DEM, at sea level outside" if fresh else " on the existing DEM",
            (
                "its continents at 0 Ma"
                if continents is None
                else "the continents drawn in {}".format(
                    continents_path(directory, body_id)
                )
            ),
        )
        heights = orogen.dem.build(
            tectonics,
            out,
            orogen.grid.Grid(float(settings["resolution"])),
            planetary.planetary_surface_gravity(body.mass, body.radius),
            (float(elevation[0]), float(elevation[1])),
            int(settings["seed"]),
            area=polygons,
            continents=continents,
            fresh=fresh,
            progress=grown,
        )
        sh.logger.info(
            "%s: elevation %.0f..%.0f m, land %.1f%% of cells",
            body_id,
            heights.min(),
            heights.max(),
            100 * (heights > 0).mean(),
        )
        sh.services.cartography.georeference(
            out / "dem.png",
            body.radius,
            cartography.crs(body_id, "equirectangular"),
            elevation,
        )
        if not sh.services.previews.previewed("terrain"):
            self._link(directory, body_id, entry["width"])

    def _link(self, directory, body_id, width) -> None:
        path = sh.services.cartography.template_path(directory, body_id)
        document = sh.services.svg.read(path)
        channel = sh.services.svg.channel(document, "height")
        if channel is None:
            raise sh.core.exceptions.MapProjectError(
                str(path), "has no height channel; run `shamash map refresh` first"
            )
        sh.services.svg.put_image(
            channel,
            IMAGE_ID,
            sh.services.snapshots.href(directory, body_id, output(directory, body_id).with_name("dem_8bit.png")),
            width,
        )
        shutil.copy2(path, path.with_name("map.svg.bak"))
        sh.services.svg.write(document, path)
        sh.logger.info("Linked the terrain into the height channel of %s", path)
