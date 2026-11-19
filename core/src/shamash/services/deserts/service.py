from __future__ import annotations

import json
from pathlib import Path

import orogen.deserts
import orogen.grid

import shamash as sh


def deserts_directory(directory: Path, body_id: str) -> Path:
    return sh.services.variants.folder(directory, body_id, "deserts")


def output(directory: Path, body_id: str) -> Path:
    return deserts_directory(directory, body_id) / "deserts.json"


class DesertService:

    def build(self, directory: Path, areas=None) -> list:
        manifest = sh.services.cartography.read_manifest(directory)
        built = []
        for body_id, entry in manifest["bodies"].items():
            dem = sh.services.terrain.current_dem(directory, body_id, entry)
            climate = sh.services.climate.climate_directory(directory, body_id)
            if not sh.services.climate.climate_missing(directory, body_id, entry):
                area = sh.services.areas.chosen_area(entry, "deserts", body_id, areas)
                self._build_body(directory, body_id, dem, climate, area)
                built.append(body_id)
        if not built:
            sh.logger.warning(
                "%s: no body has both a DEM and a climate; run `shamash map terrain` "
                "and `shamash map climate` first",
                directory,
            )
            return built
        sh.services.variants.record(directory, built, "deserts")
        sh.services.CartographyService().refresh(directory)
        return built

    def _build_body(self, directory, body_id, dem, climate, area=0) -> None:
        elevation = json.loads(dem.with_name("dem.json").read_text())["elevation"]
        planet = json.loads((climate / "planet.json").read_text())
        heights = orogen.grid.read_png16(dem, *elevation)
        out = deserts_directory(directory, body_id)
        polygons = sh.services.areas.area_polygons(directory, body_id, area)
        sh.logger.info(
            "%s: finding sand seas on %s, keeping them %s",
            body_id,
            dem,
            sh.services.areas.described(directory, body_id, area),
        )
        if polygons and not (out / "ergs.geojson").is_file():
            sh.logger.warning(
                "%s: no earlier sand seas, so there are none outside the area",
                body_id,
            )
        summary = orogen.deserts.build(
            heights,
            climate,
            planet,
            sh.services.terrain.dem_grid(dem, heights),
            out,
            polygons,
        )
        types = summary["dune_types"]
        sh.logger.info(
            "%s: %d sand seas on %.0f%% of the arid land (%d transverse, %d linear, "
            "%d star dunes), %.0f s",
            body_id,
            summary["ergs"],
            100 * summary["erg_share_of_arid"],
            types["transverse"],
            types["linear"],
            types["star"],
            summary["seconds"],
        )
