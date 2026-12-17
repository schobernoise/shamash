from __future__ import annotations

import json
from pathlib import Path

import orogen.grid
import orogen.texture

import shamash as sh


def texture_directory(directory: Path, body_id: str) -> Path:
    return sh.services.snapshots.folder(directory, body_id, "texture")


def output(directory: Path, body_id: str) -> Path:
    return texture_directory(directory, body_id) / "texture.png"


def imported_from(directory: Path, body_id: str) -> str | None:
    return orogen.texture.imported_from(texture_directory(directory, body_id))


def plant_color(body_id: str) -> str | None:
    biosphere = sh.god.summons_companion(body_id, sh.models.Biosphere)
    if biosphere is None:
        sh.logger.info(
            "%s has no Biosphere, so its vegetation is painted neutral", body_id
        )
        return None
    return biosphere.plant_color[1]


def missing(directory: Path, body_id: str, entry: dict) -> str | None:
    return sh.services.climate.climate_missing(directory, body_id, entry)


class TextureService:

    def build(self, directory: Path, overwrite: bool = False) -> list:
        manifest = sh.services.cartography.read_manifest(directory)
        built = [
            body_id
            for body_id, entry in manifest["bodies"].items()
            if missing(directory, body_id, entry) is None
            and (overwrite or not self._keeps_import(directory, body_id))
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
        sh.services.CartographyService().refresh(directory)
        return built

    def _keeps_import(self, directory: Path, body_id: str) -> bool:
        source = imported_from(directory, body_id)
        if source:
            sh.logger.info(
                "%s keeps its texture imported from %s; `shamash map texture "
                "--overwrite` paints over it and keeps it as texture.png.bak",
                body_id,
                source,
            )
        return source is not None

    def _build_body(self, directory: Path, body_id: str, entry: dict) -> None:
        out = texture_directory(directory, body_id)
        if imported_from(directory, body_id):
            for kept in (out / "texture.png", out / "texture.json"):
                kept.replace(kept.with_name(kept.name + ".bak"))
        dem = sh.services.terrain.current_dem(directory, body_id, entry)
        elevation = json.loads(dem.with_name("dem.json").read_text())["elevation"]
        climate = sh.services.climate.climate_directory(directory, body_id)
        water = (
            sh.services.hydrology.hydrology_directory(directory, body_id) / "water.png"
        )
        settings = sh.services.cartography.placement(
            entry, "texture", sh.services.cartography.TEXTURE
        )
        planet = json.loads((climate / "planet.json").read_text())
        if settings["vegetation"]:
            planet["plant_color"] = plant_color(body_id)
        sh.logger.info("%s: painting the texture from %s and %s", body_id, dem, climate)
        summary = orogen.texture.build(
            orogen.grid.read_png16(dem, *elevation),
            elevation,
            climate,
            water if water.is_file() else None,
            entry["width"],
            planet,
            settings,
            texture_directory(directory, body_id),
            sh.utils.reporter("rows"),
        )
        sh.logger.info(
            "%s: texture %d px wide in %.0f s",
            body_id,
            summary["width"],
            summary["seconds"],
        )
