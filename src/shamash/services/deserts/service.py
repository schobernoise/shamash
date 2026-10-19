from __future__ import annotations

import json
from pathlib import Path

import orogen.deserts
import orogen.grid

import shamash as sh


def deserts_directory(directory: Path, body_id: str) -> Path:
    return directory / body_id / "deserts"


class DesertService:

    def build(self, directory: Path) -> list:
        manifest = sh.services.cartography.read_manifest(directory)
        built = []
        for body_id, entry in manifest["bodies"].items():
            dem = sh.services.terrain.current_dem(directory, body_id, entry)
            climate = sh.services.climate.climate_directory(directory, body_id)
            if dem.is_file() and (climate / "koppen.asc").is_file():
                self._build_body(directory, body_id, dem, climate)
                built.append(body_id)
        if not built:
            sh.logger.warning(
                "%s: no body has both a DEM and a climate; run `shamash map terrain` "
                "and `shamash map climate` first",
                directory,
            )
            return built
        sh.services.CartographyService().refresh(directory)
        return built

    def _build_body(self, directory, body_id, dem, climate) -> None:
        elevation = json.loads(dem.with_name("dem.json").read_text())["elevation"]
        planet = json.loads((climate / "planet.json").read_text())
        heights = orogen.grid.read_png16(dem, *elevation)
        sh.logger.info("%s: finding sand seas on %s", body_id, dem)
        summary = orogen.deserts.build(
            heights,
            climate,
            planet,
            orogen.grid.Grid(180 / heights.shape[0]),
            deserts_directory(directory, body_id),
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
