from __future__ import annotations

import json
import shutil
from pathlib import Path

import orogen.grid
import orogen.lights
import orogen.networks
import orogen.settlements

import shamash as sh

FIXED_LAYER = "cities"
NIGHT_IMAGE_ID = "shamash-networks-night"


def networks_directory(directory: Path, body_id: str) -> Path:
    return sh.services.snapshots.folder(directory, body_id, "networks")


def output(directory: Path, body_id: str) -> Path:
    return networks_directory(directory, body_id) / "settlements.json"


def fixed_cities_path(directory: Path, body_id: str) -> Path:
    return directory / body_id / "networks" / "cities.gpkg"


def removed_cities(directory: Path, body_id: str, entry: dict) -> str | None:
    drawing = fixed_cities_path(directory, body_id)
    summary = json.loads(output(directory, body_id).read_text(encoding="utf-8"))
    if drawing.is_file() or not summary["fixed"]:
        return None
    return "{} is missing".format(drawing.relative_to(directory).as_posix())


def fixed_cities(directory: Path, body_id: str) -> list:
    path = fixed_cities_path(directory, body_id)
    if not path.is_file():
        return []
    cities = []
    for feature in sh.services.tectonics.gpkg.read_layer(path, FIXED_LAYER):
        geometry = feature["geometry"]
        if geometry is None or geometry["type"] not in ("Point", "MultiPoint"):
            raise sh.core.exceptions.MapProjectError(
                str(path), "city fid {} has no point".format(feature["fid"])
            )
        points = (
            [geometry["coordinates"]]
            if geometry["type"] == "Point"
            else geometry["coordinates"]
        )
        cities += [
            {
                "lon": lon,
                "lat": lat,
                "name": feature["properties"].get("name"),
                "population": feature["properties"].get("population"),
            }
            for lon, lat in points
        ]
    return cities


class NetworkService:

    def build(self, directory: Path, areas=None) -> list:
        manifest = sh.services.cartography.read_manifest(directory)
        built = []
        for body_id, entry in manifest["bodies"].items():
            dem = sh.services.terrain.current_dem(directory, body_id, entry)
            climate = sh.services.climate.climate_directory(directory, body_id)
            if not sh.services.climate.climate_missing(directory, body_id, entry):
                area = sh.services.areas.chosen_area(entry, "networks", body_id, areas)
                self._build_body(directory, body_id, entry, dem, climate, area)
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

    def _build_body(self, directory, body_id, entry, dem, climate, area=0) -> None:
        settings = sh.services.areas.without_area(
            sh.services.cartography.placement(
                entry, "networks", sh.services.cartography.NETWORKS
            )
        )
        polygons = sh.services.areas.area_polygons(directory, body_id, area)
        water = sh.services.hydrology.hydrology_directory(directory, body_id)
        rivers, lakes = water / "rivers.geojson", water / "lakes.geojson"
        if not rivers.is_file():
            sh.logger.warning(
                "%s: no rivers and lakes yet, so they attract no cities; run "
                "`shamash map hydrology` first",
                body_id,
            )
        given = {
            "settings": settings,
            "fixed": fixed_cities(directory, body_id),
            "rivers": str(rivers) if rivers.is_file() else None,
            "lakes": str(lakes) if lakes.is_file() else None,
            "objects": dict(entry.get("objects") or {}),
        }
        if polygons:
            given["area"] = polygons
        out = networks_directory(directory, body_id)
        if polygons and not (out / "cities.geojson").is_file():
            sh.logger.warning(
                "%s: no earlier cities, so there are none outside the area", body_id
            )
        out.mkdir(parents=True, exist_ok=True)
        (out / "input.json").write_text(json.dumps(given, indent=2) + "\n")
        elevation = json.loads(dem.with_name("dem.json").read_text())["elevation"]
        planet = json.loads((climate / "planet.json").read_text())
        heights = orogen.grid.read_png16(dem, *elevation)
        sh.logger.info(
            "%s: placing cities on %s %s",
            body_id,
            dem,
            sh.services.areas.described(directory, body_id, area),
        )
        summary = orogen.settlements.build(
            heights,
            climate,
            planet,
            out,
            settings,
            given["fixed"],
            rivers if rivers.is_file() else None,
            lakes if lakes.is_file() else None,
            given["objects"],
            polygons,
            sh.utils.reporter(),
        )
        sh.services.cartography.georeference(
            out / "suitability.png",
            sh.god.summons(body_id).radius,
            sh.services.CartographyService().crs(body_id, "equirectangular"),
        )
        sh.logger.info(
            "%s: %d cities (%d fixed, %d ports), the largest of %d people, %d in all; "
            "%d found no room; %.0f s",
            body_id,
            summary["cities"],
            summary["fixed"],
            summary["ports"],
            summary["largest"],
            summary["population"],
            summary["unplaced"],
            summary["seconds"],
        )
        sh.logger.info("%s: routing roads and sea lanes between them", body_id)
        routes = orogen.networks.build(
            heights, climate, planet, out, given, sh.utils.reporter()
        )
        sh.logger.info(
            "%s: %d highways, %d roads, %d tracks, %d sea lanes (%d along rivers); "
            "%d cities unconnected; %.0f s",
            body_id,
            *(routes["roads"][name] for name in ("highway", "road", "track", "lane")),
            routes["river_routes"],
            routes["unconnected"],
            sum(routes["seconds"].values()),
        )
        for kind, count in summary["objects"].items():
            sh.logger.info(
                "%s: %d %s placed of %d asked",
                body_id,
                count,
                kind,
                given["objects"][kind]["count"],
            )
        orogen.lights.build(out, entry["width"], sh.god.summons(body_id).radius)
        if not sh.services.previews.previewed("networks"):
            self._link_lights(directory, body_id, entry["width"])

    def _link_lights(self, directory, body_id, width) -> None:
        path = sh.services.cartography.template_path(directory, body_id)
        document = sh.services.svg.read(path)
        channel = sh.services.svg.channel(document, "night")
        if channel is None:
            raise sh.core.exceptions.MapProjectError(
                str(path), "has no night channel; run `shamash map refresh` first"
            )
        sh.services.svg.put_image(
            channel,
            NIGHT_IMAGE_ID,
            sh.services.snapshots.href(
                directory, body_id, networks_directory(directory, body_id) / "night.png"
            ),
            width,
        )
        shutil.copy2(path, path.with_name("map.svg.bak"))
        sh.services.svg.write(document, path)
        sh.logger.info("Linked city lights into the night channel of %s", path)
