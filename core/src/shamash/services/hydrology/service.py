from __future__ import annotations

import json
import shutil
from pathlib import Path

import orogen.grid
import orogen.hydrology

import shamash as sh

IMAGE_ID = "shamash-hydrology"


def hydrology_directory(directory: Path, body_id: str) -> Path:
    return sh.services.snapshots.folder(directory, body_id, "hydrology")


def output(directory: Path, body_id: str) -> Path:
    return hydrology_directory(directory, body_id) / "hydrology.json"


class HydrologyService:

    def build(self, directory: Path, areas=None) -> list:
        manifest = sh.services.cartography.read_manifest(directory)
        built = []
        for body_id, entry in manifest["bodies"].items():
            dem = sh.services.terrain.current_dem(directory, body_id, entry)
            climate = sh.services.climate.climate_directory(directory, body_id)
            if not sh.services.climate.climate_missing(directory, body_id, entry):
                area = sh.services.areas.chosen_area(entry, "hydrology", body_id, areas)
                self._build_body(directory, body_id, entry, dem, climate, area)
                built.append(body_id)
        if not built:
            sh.logger.warning(
                "%s: no body has both a DEM and a climate; run `shamash map terrain` "
                "and `shamash map climate` first",
                directory,
            )
        return built

    def _build_body(self, directory, body_id, entry, dem, climate, area=0) -> None:
        settings = sh.services.cartography.placement(
            entry, "hydrology", sh.services.cartography.HYDROLOGY
        )
        elevation = json.loads(dem.with_name("dem.json").read_text())["elevation"]
        planet = json.loads((climate / "planet.json").read_text())
        heights = orogen.grid.read_png16(dem, *elevation)
        out = hydrology_directory(directory, body_id)
        polygons = sh.services.areas.area_polygons(directory, body_id, area)
        sh.logger.info(
            "%s: routing water over %s, keeping what it finds %s",
            body_id,
            dem,
            sh.services.areas.described(directory, body_id, area),
        )
        if polygons and not (out / "rivers.geojson").is_file():
            sh.logger.warning(
                "%s: no earlier rivers and lakes, so there are none outside the area",
                body_id,
            )
        summary = orogen.hydrology.build(
            heights,
            climate,
            planet,
            sh.services.terrain.dem_grid(dem, heights),
            out,
            entry["width"],
            float(settings["river_discharge"]),
            sh.services.CartographyService().crs(body_id, "geographic"),
            polygons,
            sh.utils.reporter(),
        )
        sh.services.cartography.draw(out)
        sh.logger.info(
            "%s: %d river stretches up to Strahler order %d, the largest %.0f m3/s "
            "at its mouth; %d lakes, %d terminal lakes, %d salt flats",
            body_id,
            summary["rivers"],
            summary["highest_order"],
            summary["largest_discharge"],
            summary["lakes"],
            summary["terminal_lakes"],
            summary["salt_flats"],
        )
        if not sh.services.previews.previewed("hydrology"):
            self._link(directory, body_id, entry["width"])

    def _link(self, directory, body_id, width) -> None:
        path = sh.services.cartography.template_path(directory, body_id)
        document = sh.services.svg.read(path)
        channel = sh.services.svg.channel(document, "water")
        if channel is None:
            raise sh.core.exceptions.MapProjectError(
                str(path), "has no water channel; run `shamash map refresh` first"
            )
        sh.services.svg.put_image(
            channel,
            IMAGE_ID,
            sh.services.snapshots.href(
                directory,
                body_id,
                hydrology_directory(directory, body_id) / "water.png",
            ),
            width,
        )
        shutil.copy2(path, path.with_name("map.svg.bak"))
        sh.services.svg.write(document, path)
        sh.logger.info("Linked rivers and lakes into the water channel of %s", path)
