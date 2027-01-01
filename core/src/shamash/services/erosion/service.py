from __future__ import annotations

import json
import shutil
from pathlib import Path

import orogen.dem
import orogen.erosion
import orogen.grid

import shamash as sh

AOI_LAYER = "aoi"


def erosion_directory(directory: Path, body_id: str) -> Path:
    return sh.services.snapshots.folder(directory, body_id, "erosion")


def missing(directory: Path, body_id: str, entry: dict) -> str | None:
    if not sh.services.terrain.output(directory, body_id).is_file() or not sh.services.climate.output(
        directory, body_id
    ).is_file():
        return "erosion needs a DEM and a climate; run `shamash map terrain` and `shamash map climate` first"
    return None


def output(directory: Path, body_id: str) -> Path:
    return erosion_directory(directory, body_id) / "erosion.json"


def aoi_path(directory: Path, body_id: str) -> Path:
    return directory / body_id / "erosion" / "aoi.gpkg"


def aoi_polygons(directory: Path, body_id: str) -> list:
    path = aoi_path(directory, body_id)
    if not path.is_file():
        return []
    return [
        polygon
        for feature in sh.services.tectonics.gpkg.read_layer(path, AOI_LAYER)
        for polygon in sh.services.tectonics.gpkg.polygons(feature["geometry"])
    ]


class ErosionService:

    def build(self, directory: Path, areas=None) -> list:
        manifest = sh.services.cartography.read_manifest(directory)
        eroded = []
        for body_id, entry in manifest["bodies"].items():
            settings = sh.services.cartography.placement(
                entry, "erosion", sh.services.cartography.EROSION
            )
            if settings["duration"] <= 0:
                continue
            reason = missing(directory, body_id, entry)
            if reason:
                sh.logger.warning("%s: %s", body_id, reason)
                continue
            dem = sh.services.terrain.output(directory, body_id)
            climate = sh.services.climate.climate_directory(directory, body_id)
            area = sh.services.areas.chosen_area(entry, "erosion", body_id, areas)
            self._build_body(
                directory,
                body_id,
                entry,
                sh.services.areas.without_area(settings),
                dem,
                climate,
                area,
            )
            eroded.append(body_id)
        if not eroded:
            sh.logger.info(
                "%s: no body erodes (erosion.duration is 0 in every <id>/map.yml)",
                directory,
            )
            return eroded
        sh.logger.info("Rebuilding the climate on the eroded terrain")
        sh.services.ClimateService().build(directory)
        return eroded

    def _build_body(
        self, directory, body_id, entry, settings, dem, climate, area=0
    ) -> None:
        body = sh.god.summons(body_id)
        elevation = json.loads(dem.with_name("dem.json").read_text())["elevation"]
        planet = json.loads((climate / "planet.json").read_text())
        heights = orogen.grid.read_png16(dem, *elevation)
        out = erosion_directory(directory, body_id)
        old = aoi_polygons(directory, body_id)
        if old:
            sh.logger.warning(
                "%s: %s holds %d polygon(s), which no longer limit erosion; draw "
                "the area in %s and choose its fid as erosion.area",
                body_id,
                aoi_path(directory, body_id),
                len(old),
                sh.services.areas.areas_path(directory, body_id),
            )
        aoi = sh.services.areas.area_polygons(directory, body_id, area)
        sh.logger.info(
            "%s: eroding %s for %g Myr in %d steps, %s",
            body_id,
            dem,
            settings["duration"],
            settings["steps"],
            sh.services.areas.described(directory, body_id, area),
        )
        summary = orogen.erosion.build(
            heights,
            climate,
            planet,
            sh.services.terrain.dem_grid(dem, heights),
            out,
            {key: float(value) for key, value in settings.items()},
            tuple(elevation),
            aoi or None,
            orogen.dem.volcano_heights(dem),
            sh.utils.reporter("steps"),
        )
        crs = sh.services.CartographyService().crs(body_id, "equirectangular")
        sh.services.cartography.georeference(
            out / "dem.png", body.radius, crs, elevation
        )
        sh.services.cartography.georeference(
            out / "change.png", body.radius, crs, summary["change_range"]
        )
        sh.services.cartography.draw(out)
        sh.logger.info(
            "%s: %.0f km3 eroded, %.0f km3 deposited, %s; deepest valley %.0f m, "
            "%.0f%% of the land under ice, %.0f s",
            body_id,
            summary["eroded_km3"],
            summary["deposited_km3"],
            (
                "{:.0f}% of the land in the area".format(
                    100 * summary["aoi_share_of_land"]
                )
                if aoi
                else "{:.0f} km3 to the sea, {:.0f} km3 past full lakes".format(
                    summary["exported_km3"], summary["lake_overflow_km3"]
                )
            ),
            summary["deepest_incision_m"],
            100 * summary["glaciated_share"],
            summary["seconds"],
        )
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
            channel, sh.services.terrain.IMAGE_ID, sh.services.snapshots.href(
                directory, body_id, erosion_directory(directory, body_id) / "dem_8bit.png"
            ), width
        )
        shutil.copy2(path, path.with_name("map.svg.bak"))
        sh.services.svg.write(document, path)
        sh.logger.info("Linked the eroded terrain into the height channel of %s", path)
