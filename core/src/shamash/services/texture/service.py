from __future__ import annotations

import json
from pathlib import Path

import orogen.grid
import orogen.texture

import shamash as sh


def texture_directory(directory: Path, body_id: str) -> Path:
    return sh.services.variants.folder(directory, body_id, "texture")


def output(directory: Path, body_id: str) -> Path:
    return texture_directory(directory, body_id) / "texture.png"


def missing(directory: Path, body_id: str, entry: dict) -> str | None:
    return sh.services.climate.climate_missing(directory, body_id, entry)


class TextureService:

    def build(self, directory: Path) -> list:
        manifest = sh.services.cartography.read_manifest(directory)
        built = [
            body_id
            for body_id, entry in manifest["bodies"].items()
            if missing(directory, body_id, entry) is None
        ]
        if not built:
            sh.logger.warning(
                "%s: no body has both a DEM and a climate; run `shamash map terrain` "
                "and `shamash map climate` first",
                directory,
            )
            return built
        for body_id in built:
            self._build_body(directory, body_id, manifest["bodies"][body_id])
        sh.services.variants.record(directory, built, "texture")
        sh.services.CartographyService().refresh(directory)
        return built

    def _build_body(self, directory: Path, body_id: str, entry: dict) -> None:
        dem = sh.services.terrain.current_dem(directory, body_id, entry)
        elevation = json.loads(dem.with_name("dem.json").read_text())["elevation"]
        climate = sh.services.climate.climate_directory(directory, body_id)
        water = (
            sh.services.hydrology.hydrology_directory(directory, body_id) / "water.png"
        )
        settings = sh.services.cartography.placement(
            entry, "texture", sh.services.cartography.TEXTURE
        )
        sh.logger.info("%s: painting the texture from %s and %s", body_id, dem, climate)
        summary = orogen.texture.build(
            orogen.grid.read_png16(dem, *elevation),
            elevation,
            climate,
            water if water.is_file() else None,
            entry["width"],
            json.loads((climate / "planet.json").read_text()),
            settings,
            texture_directory(directory, body_id),
        )
        sh.logger.info(
            "%s: texture %d px wide in %.0f s",
            body_id,
            summary["width"],
            summary["seconds"],
        )
