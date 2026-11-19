import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

import numpy
import orogen.grid
import shapely
import shapely.geometry
from orogen import depressions, drainage, hydrology, lakes

import shamash as sh
from tests.test_areas import WEST, draw_areas
from tests.worlds import quiet_logging

GRID = orogen.grid.Grid(1.0)
PLANET = {"ocean": True, "gravity": 9.81, "heat_capacity": 1004.0, "radius": 6.371e6}
WET = {"mean": 10.0, "swing": 10.0, "rain": 2000.0}
DRY = {"mean": 25.0, "swing": 10.0, "rain": 100.0}


def continent_with_a_bowl() -> numpy.ndarray:
    lon, lat = GRID.centres()
    heights = numpy.full(lon.shape, -1000.0)
    land = (abs(lon) < 40) & (abs(lat) < 20)
    bowl = 300 - 250 * numpy.clip(1 - numpy.hypot(lon, lat) / 10, 0, 1)
    return numpy.where(land, bowl, heights)


def write_climate(folder: Path, climate: dict) -> None:
    coarse = orogen.grid.Grid(5.0)
    shape = (coarse.height, coarse.width)
    folder.mkdir(parents=True, exist_ok=True)
    with contextlib.redirect_stdout(io.StringIO()):
        for name, value in (
            ("temperature_mean_c", climate["mean"]),
            ("temperature_warmest_c", climate["mean"] + climate["swing"]),
            ("temperature_coldest_c", climate["mean"] - climate["swing"]),
            ("precipitation_mm", climate["rain"]),
            ("koppen", numpy.nan),
        ):
            coarse.write(folder / "{}.asc".format(name), numpy.full(shape, value))
    (folder / "planet.json").write_text(json.dumps(PLANET))


def routed(climate: dict) -> dict:
    heights = continent_with_a_bowl()
    land = heights > 0
    filled, label, spill = depressions.flood(heights, land, GRID)
    receiver = drainage.receivers(filled, land, GRID)
    found = drainage.levels(receiver)
    with tempfile.TemporaryDirectory() as tmp:
        write_climate(Path(tmp), climate)
        water = hydrology.water_balance(heights, Path(tmp), PLANET, GRID)
    balanced = lakes.balance(
        heights.ravel(),
        filled.ravel(),
        label.ravel(),
        spill,
        receiver,
        found,
        water["land_runoff"],
        water["open_water"],
        water["evaporating"],
    )
    centre = GRID.width * (GRID.height // 2) + GRID.width // 2
    return {
        "heights": heights,
        "filled": filled,
        "receiver": receiver,
        "found": found,
        "centre": centre,
        **balanced,
    }


class WaterBalance(unittest.TestCase):
    def test_a_wet_basin_fills_and_spills(self):
        result = routed(WET)
        self.assertEqual(result["kind"][result["centre"]], lakes.LAKE)
        self.assertFalse(result["terminal"].any())

    def test_a_dry_basin_keeps_its_water(self):
        result = routed(DRY)
        self.assertIn(
            result["kind"][result["centre"]], (lakes.TERMINAL, lakes.SALT_FLAT)
        )
        self.assertTrue(result["terminal"].any())

    def test_every_land_cell_drains_downhill_to_a_root(self):
        result = routed(WET)
        land = (result["heights"] > 0).ravel()
        filled = result["filled"].ravel()
        self.assertTrue((filled[result["receiver"]] < filled)[land].all())
        listed = numpy.concatenate(result["found"])
        self.assertEqual(
            numpy.sort(listed).tolist(), list(range(GRID.width * GRID.height))
        )

    def test_accumulation_carries_all_the_land_to_the_sea(self):
        result = routed(WET)
        land = (result["heights"] > 0).ravel()
        area = numpy.broadcast_to(GRID.cell_areas(1.0), result["heights"].shape).ravel()
        total = drainage.accumulate(area * land, result["receiver"], result["found"])
        self.assertAlmostEqual(total[~land].sum(), (area * land).sum())


class Service(unittest.TestCase):
    def setUp(self):
        quiet_logging(self)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory = Path(tmp.name) / "earth"
        with sh.god.scope(), contextlib.redirect_stdout(io.StringIO()):
            sh.services.Worldloader().load(sh.services.BaseService.default_world_path())
            sh.services.CartographyService().init_project(
                "earth", self.directory, width=720, moon_width=360
            )
            terrain = sh.services.terrain.terrain_directory(self.directory, "earth")
            terrain.mkdir(parents=True)
            GRID.write_png16(
                terrain / "dem.png", continent_with_a_bowl(), -11200.0, 9200.0
            )
        (terrain / "dem.json").write_text(json.dumps({"elevation": [-11200.0, 9200.0]}))
        write_climate(
            sh.services.climate.climate_directory(self.directory, "earth"), WET
        )

    def build(self) -> list:
        with sh.god.scope(), contextlib.redirect_stdout(io.StringIO()):
            sh.services.Worldloader().load(sh.services.BaseService.default_world_path())
            return sh.services.HydrologyService().build(self.directory)

    def test_hydrology_writes_its_layers_and_links_the_water(self):
        self.assertEqual(self.build(), ["earth"])
        out = sh.services.hydrology.hydrology_directory(self.directory, "earth")
        for name in (
            "rivers.geojson",
            "lakes.geojson",
            "runoff_mm.asc",
            "water.png",
            "hydrology.json",
        ):
            self.assertTrue((out / name).is_file(), name)
        summary = json.loads((out / "hydrology.json").read_text())
        self.assertGreater(summary["rivers"], 0)
        self.assertEqual(
            sh.services.cartography.png_size(out / "water.png"), (720, 360)
        )
        document = sh.services.svg.read(
            self.directory / "earth" / "inkscape" / "map.svg"
        )
        water = sh.services.svg.channel(document, "water")
        self.assertEqual(water[0].get("id"), sh.services.hydrology.IMAGE_ID)

    def layers(self) -> dict:
        out = sh.services.hydrology.hydrology_directory(self.directory, "earth")
        return {
            "rivers": json.loads((out / "rivers.geojson").read_text())["features"],
            "lakes": json.loads((out / "lakes.geojson").read_text())["features"],
            "water": orogen.grid.read_rgba(out / "water.png"),
            "runoff": orogen.grid.read_asc(out / "runoff_mm.asc")[0],
        }

    def test_an_area_keeps_the_earlier_rivers_and_lakes_outside_it(self):
        self.build()
        before = self.layers()
        draw_areas(self.directory, "earth", WEST)
        sh.services.cartography.set_body_settings(
            self.directory, "earth", "hydrology", {"river_discharge": 2000.0, "area": 1}
        )
        self.build()
        after = self.layers()
        shape = shapely.Polygon(WEST[0])

        def outside(features):
            return [
                f
                for f in features
                if not shapely.geometry.shape(f["geometry"]).intersects(shape)
            ]

        def length_inside(features):
            return sum(
                shapely.geometry.shape(f["geometry"]).intersection(shape).length
                for f in features
            )

        for name in ("rivers", "lakes"):
            self.assertEqual(outside(after[name]), outside(before[name]), name)
        sh.services.cartography.set_body_settings(
            self.directory, "earth", "hydrology", {"area": 0}
        )
        self.build()
        everywhere = self.layers()
        self.assertLess(length_inside(after["rivers"]), length_inside(before["rivers"]))
        self.assertAlmostEqual(
            length_inside(after["rivers"]), length_inside(everywhere["rivers"])
        )
        width = after["water"].shape[1]
        east = numpy.arange(width) >= width // 2
        self.assertTrue((after["water"][:, east] == before["water"][:, east]).all())
        self.assertFalse((after["water"][:, ~east] == before["water"][:, ~east]).all())
        coarse_east = (
            numpy.arange(after["runoff"].shape[1]) >= after["runoff"].shape[1] // 2
        )
        self.assertTrue(
            numpy.array_equal(
                after["runoff"][:, coarse_east],
                before["runoff"][:, coarse_east],
                equal_nan=True,
            )
        )

    def test_a_lake_cut_by_the_area_keeps_the_area_of_its_outside_part(self):
        self.build()
        lakes_before = self.layers()["lakes"]
        bowl = max(lakes_before, key=lambda f: f["properties"]["area_km2"])
        draw_areas(self.directory, "earth", WEST)
        sh.services.cartography.set_body_settings(
            self.directory, "earth", "hydrology", {"area": 1}
        )
        write_climate(
            sh.services.climate.climate_directory(self.directory, "earth"), DRY
        )
        self.build()
        shape = shapely.Polygon(WEST[0])
        kept = [
            f
            for f in self.layers()["lakes"]
            if f["properties"]["kind"] == bowl["properties"]["kind"]
            and not shapely.geometry.shape(f["geometry"]).intersects(
                shape.buffer(-1e-9)
            )
        ]
        self.assertEqual(len(kept), 1)
        self.assertAlmostEqual(
            kept[0]["properties"]["area_km2"] / bowl["properties"]["area_km2"],
            0.5,
            delta=0.1,
        )

    def test_the_runoff_outside_the_area_stays_from_the_earlier_climate(self):
        self.build()
        before = self.layers()["runoff"]
        draw_areas(self.directory, "earth", WEST)
        sh.services.cartography.set_body_settings(
            self.directory, "earth", "hydrology", {"area": 1}
        )
        write_climate(
            sh.services.climate.climate_directory(self.directory, "earth"), DRY
        )
        self.build()
        after = self.layers()["runoff"]
        inside = orogen.grid.Grid(5.0).rasterise(shapely.Polygon(WEST[0]))
        self.assertTrue(
            numpy.array_equal(after[~inside], before[~inside], equal_nan=True)
        )
        self.assertFalse(numpy.array_equal(after[inside], before[inside]))

    def test_a_river_threshold_must_be_positive(self):
        sh.services.cartography.set_body_settings(
            self.directory, "earth", "hydrology", {"river_discharge": 5.0}
        )
        with self.assertRaises(sh.core.exceptions.MapProjectError):
            sh.services.cartography.set_body_settings(
                self.directory, "earth", "hydrology", {"river_discharge": 0}
            )
