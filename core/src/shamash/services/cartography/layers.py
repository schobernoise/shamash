from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import shamash as sh

PAINTED = (
    ("map", "map.png"),
    ("height", "height.png"),
    ("water", "water.png"),
    ("night", "night.png"),
    ("clouds", "clouds.png"),
)
GENERATED = (
    ("suitability", "networks", "suitability.png", "raster"),
    ("rivers", "hydrology", "rivers.geojson", "vector"),
    ("lakes", "hydrology", "lakes.geojson", "vector"),
    ("ergs", "deserts", "ergs.geojson", "vector"),
    ("crests", "deserts", "crests.geojson", "vector"),
    ("roads", "networks", "roads.geojson", "vector"),
    ("cities", "networks", "cities.geojson", "vector"),
    ("texture", "texture", "texture.png", "raster"),
    ("koppen", "climate", "koppen.png", "raster"),
    ("temperature", "climate", "temperature_mean_c.png", "raster"),
    ("warmest-month", "climate", "temperature_warmest_c.png", "raster"),
    ("coldest-month", "climate", "temperature_coldest_c.png", "raster"),
    ("precipitation", "climate", "precipitation_mm.png", "raster"),
    ("sea-ice", "climate", "sea_ice_months.png", "raster"),
    ("runoff", "hydrology", "runoff_mm.png", "raster"),
    ("currents", "climate", "currents.geojson", "vector"),
    ("winds-summer", "climate", "winds_northern_summer.geojson", "vector"),
    ("winds-winter", "climate", "winds_northern_winter.geojson", "vector"),
)
CRUST = (
    ("seafloor-age", "ocean_age_myr.png"),
    ("crust-thickness", "thickness_km.png"),
)
NAMED = (("name", "TEXT"),)
PLATE_COLUMNS = (
    ("plate_id", "INTEGER"),
    ("name", "TEXT"),
    ("direction", "REAL"),
    ("speed", "REAL"),
    ("spin", "REAL"),
)
PLATE_LAYERS = (
    ("plates", "MULTIPOLYGON", PLATE_COLUMNS),
    ("continents", "MULTIPOLYGON", NAMED),
)


@dataclass(frozen=True)
class Layer:
    name: str
    path: Path
    kind: str
    table: str | None = None
    geometry: str | None = None
    columns: tuple = ()
    file_layers: tuple = ()
    step: str | None = None
    preview: bool = False

    @property
    def editable(self) -> bool:
        return self.table is not None


def map_layers(directory: Path, body_id: str, entry: dict) -> list:
    tectonics = sh.services.tectonics.working_folder(directory, body_id)
    dem = sh.services.terrain.current_dem(directory, body_id, entry)
    body = directory / body_id
    drawn = [
        _drawn(
            "areas",
            sh.services.areas.areas_path(directory, body_id),
            "areas",
            "MULTIPOLYGON",
            NAMED,
            None,
        ),
        _drawn(
            "continents",
            sh.services.terrain.continents_path(directory, body_id),
            "continents",
            "MULTIPOLYGON",
            NAMED,
            "terrain",
        ),
        Layer(
            "plates",
            tectonics / "plates.gpkg",
            "vector",
            *PLATE_LAYERS[0],
            PLATE_LAYERS,
            "tectonics",
        ),
        Layer(
            "plate-continents",
            tectonics / "plates.gpkg",
            "vector",
            *PLATE_LAYERS[1],
            PLATE_LAYERS,
            "tectonics",
        ),
        _drawn(
            "fixed-cities",
            sh.services.networks.fixed_cities_path(directory, body_id),
            "cities",
            "POINT",
            (("name", "TEXT"), ("population", "REAL")),
            "networks",
        ),
    ]
    found = [Layer(name, body / path, "raster") for name, path in PAINTED]
    found.append(
        Layer("dem", dem.with_name("relief.png"), "raster", step=dem.parent.parent.name)
    )
    raw = sh.services.terrain.terrain_directory(directory, body_id) / "relief.png"
    if dem.parent != raw.parent:
        found.append(Layer("terrain-dem", raw, "raster", step="terrain"))
        found.append(
            Layer(
                "erosion-change",
                dem.with_name("change_map.png"),
                "raster",
                step="erosion",
            )
        )
    found += [
        Layer(
            name,
            sh.services.snapshots.folder(directory, body_id, step) / file,
            kind,
            step=step,
        )
        for name, step, file, kind in GENERATED
    ]
    found.append(
        Layer(
            "flow",
            sh.services.tectonics.tectonics_directory(directory, body_id)
            / "convection"
            / "flow.geojson",
            "vector",
            step="tectonics",
        )
    )
    crust, previewed = sh.services.tectonics.crust_folder(directory, body_id)
    shown = [_or_preview(directory, body_id, layer) for layer in found] + [
        Layer(name, crust / file, "raster", step="tectonics", preview=previewed)
        for name, file in CRUST
    ]
    return [layer for layer in shown if layer.path.is_file()] + drawn


def _or_preview(directory: Path, body_id: str, layer: Layer) -> Layer:
    if layer.step not in sh.services.previews.STEPS:
        return layer
    moment = sh.services.previews.moment_of(body_id)
    built = (
        layer.step != "tectonics"
        and getattr(sh.services, layer.step).output(directory, body_id).is_file()
    )
    if (not moment and (built or layer.path.is_file())) or (
        moment and layer.step == "tectonics"
    ):
        return layer
    base = (
        sh.services.tectonics.tectonics_directory(directory, body_id)
        if layer.step == "tectonics"
        else sh.services.snapshots.folder(directory, body_id, layer.step)
    )
    previewed = sh.services.previews.folder(directory, body_id, layer.step)
    return Layer(
        layer.name,
        previewed / layer.path.relative_to(base),
        layer.kind,
        step=layer.step,
        preview=True,
    )


def read_features(layer: Layer) -> list:
    if layer.path.is_file():
        return sh.services.tectonics.gpkg.read_layer(layer.path, layer.table)
    seed = layer.path.parent / "seed"
    if layer.file_layers is PLATE_LAYERS and (seed / "plates.geojson").is_file():
        return sh.services.tectonics.seed_layer(seed, layer.table)
    return []


def create_file(layer: Layer, crs_wkt: str) -> None:
    sh.services.tectonics.gpkg.create(layer.path, layer.file_layers, crs_wkt)
    seed = layer.path.parent / "seed"
    if layer.file_layers is not PLATE_LAYERS or not (seed / "plates.geojson").is_file():
        return
    try:
        for table, _, columns in PLATE_LAYERS:
            names = {name for name, _ in columns}
            for feature in sh.services.tectonics.seed_layer(seed, table):
                sh.services.tectonics.gpkg.insert(
                    layer.path,
                    table,
                    _as_multi(feature["geometry"]),
                    {k: v for k, v in feature["properties"].items() if k in names},
                )
    except Exception:
        layer.path.unlink()
        raise


def _drawn(
    name: str, path: Path, table: str, geometry: str, columns: tuple, step: str | None
) -> Layer:
    return Layer(
        name,
        path,
        "vector",
        table,
        geometry,
        columns,
        ((table, geometry, columns),),
        step,
    )


def _as_multi(geometry: dict) -> dict:
    if geometry["type"] == "Polygon":
        return {"type": "MultiPolygon", "coordinates": [geometry["coordinates"]]}
    return geometry
