"""Terrain for a map project: a global DEM of each body's present, from its
plate-tectonic history.

The DEM comes from shamash-orogen (`orogen.dem`), a separate package on
numpy and shapely, as the reconstruction does. Its input is the latest
tectonics phase that has been reconstructed; its output, <id>/terrain/dem.png, is a 16-bit
height map over the body's elevation range in map.yml, so it is
georeferenced exactly as an exported height channel is. Its 8-bit twin,
dem_8bit.png, rounded away from sea level, is what gets linked into the
bottom of that channel in the body's map.svg to paint over: Inkscape
renders at 8 bits and rounded the 16-bit one with a bias of +21 m, which
would have turned shallow sea into land. QGIS shows it
in a terrain group (`map qgis`).
"""

from __future__ import annotations

import shutil
from pathlib import Path

from naturedynamics.astrophysics import planetary
import orogen.dem
import orogen.grid

import shamash as sh

#: The id of the DEM's image in the height channel of a map.svg.
IMAGE_ID = "shamash-terrain"


def terrain_directory(directory: Path, body_id: str) -> Path:
    return directory / body_id / "terrain"


class TerrainService:
    """Global DEMs of a map project's bodies."""

    def build(self, directory: Path) -> list:
        """Build the DEM of every body with a reconstructed tectonics phase,
        and return their ids. With nothing reconstructed it warns and builds
        nothing: setup.sh runs this on every project."""
        manifest = sh.services.cartography.read_manifest(directory)
        sources = {
            body_id: sh.services.tectonics.reconstruction(directory, body_id)
            for body_id in manifest["bodies"]
        }
        sources = {body_id: phase for body_id, phase in sources.items() if phase}
        if not sources:
            sh.logger.warning(
                "%s: no body has a reconstructed tectonics phase; run `shamash map "
                "tectonics` first",
                directory,
            )
            return []
        for body_id, phase in sources.items():
            self._build_body(directory, body_id, manifest["bodies"][body_id], phase)
        return list(sources)

    def _build_body(self, directory, body_id, entry, phase) -> None:
        cartography = sh.services.CartographyService()
        body = sh.god.summons(body_id)
        settings = sh.services.cartography.placement(
            entry, "terrain", sh.services.cartography.TERRAIN
        )
        elevation = sh.services.cartography.snapped_elevation(
            body_id, entry["elevation"]
        )[0]
        out = terrain_directory(directory, body_id)
        sh.logger.info("%s: building the terrain of %s", body_id, phase)
        heights = orogen.dem.build(
            phase,
            out,
            orogen.grid.Grid(float(settings["resolution"])),
            planetary.planetary_surface_gravity(body.mass, body.radius),
            (float(elevation[0]), float(elevation[1])),
            int(settings["seed"]),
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
        self._link(directory, body_id, entry["width"])

    def _link(self, directory, body_id, width) -> None:
        """The DEM as the bottom of the height channel of the body's map.svg,
        below anything painted there; map.svg.bak keeps the previous file."""
        path = directory / body_id / "map.svg"
        document = sh.services.svg.read(path)
        channel = sh.services.svg.channel(document, "height")
        if channel is None:
            raise sh.core.exceptions.MapProjectError(
                str(path), "has no height channel; run `shamash map refresh` first"
            )
        sh.services.svg.put_image(channel, IMAGE_ID, "terrain/dem_8bit.png", width)
        shutil.copy2(path, path.with_name("map.svg.bak"))
        sh.services.svg.write(document, path)
        sh.logger.info("Linked the terrain into the height channel of %s", path)
