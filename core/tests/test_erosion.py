import contextlib
import io
import json
import logging
import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

import numpy
import orogen.erosion
import orogen.grid

import shamash as sh
from tests.test_hydrology import GRID, PLANET, write_climate
from tests.test_areas import EAST, draw_areas
from tests.worlds import polygon_wkb, quiet_logging, write_gpkg

WET = {"mean": 10.0, "swing": 10.0, "rain": 1500.0}
FROZEN = {"mean": -20.0, "swing": 10.0, "rain": 1500.0}
SETTINGS = {
    "duration": 2.0,
    "erodibility": 1.0,
    "deposition": 1.0,
    "glacial": 2.0,
    "steps": 4,
}


def ridge_and_bowl() -> numpy.ndarray:
    lon, lat = GRID.centres()
    land = (abs(lon) < 40) & (abs(lat) < 20)
    ridge = 3000 * numpy.exp(-(((lat - 8) / 4) ** 2))
    bowl = 250 * numpy.clip(1 - numpy.hypot(lon + 20, lat + 10) / 6, 0, 1)
    return numpy.where(land, 300 + ridge - bowl, -1000.0)


WEST_HALF = [[[-40.0, -20.0], [0.0, -20.0], [0.0, 20.0], [-40.0, 20.0], [-40.0, -20.0]]]


def eroded(climate: dict, aoi=None, **changes) -> tuple:
    heights = ridge_and_bowl()
    with (
        tempfile.TemporaryDirectory() as tmp,
        contextlib.redirect_stdout(io.StringIO()),
    ):
        write_climate(Path(tmp), climate)
        after, balance = orogen.erosion.erode(
            heights, Path(tmp), PLANET, GRID, {**SETTINGS, **changes}, aoi
        )
    return heights, after, balance


class Erosion(unittest.TestCase):
    def test_no_duration_changes_nothing(self):
        heights, after, balance = eroded(WET, duration=0.0)
        self.assertTrue((after == heights).all())
        self.assertEqual(balance["eroded_km3"], 0.0)

    def test_young_volcanoes_stand_uneroded_on_the_eroded_ground(self):
        lon, lat = GRID.centres()
        cone = 1500 * numpy.clip(1 - numpy.hypot(lon - 20, lat - 8) / 5, 0, 1)
        heights = ridge_and_bowl()
        with (
            tempfile.TemporaryDirectory() as tmp,
            contextlib.redirect_stdout(io.StringIO()),
        ):
            write_climate(Path(tmp), WET)
            built = {}
            for name, young in (("bare", None), ("young", cone)):
                orogen.erosion.build(
                    heights - cone if young is None else heights,
                    Path(tmp),
                    PLANET,
                    GRID,
                    Path(tmp) / name,
                    SETTINGS,
                    (-11200.0, 9200.0),
                    None,
                    young,
                )
                built[name] = orogen.grid.read_png16(
                    Path(tmp) / name / "dem.png", -11200.0, 9200.0
                )
        lifted = built["young"] - built["bare"]
        self.assertLess(numpy.abs(lifted - cone).max(), 1.0)
        self.assertGreater(cone.max(), 1000)

    def test_the_sea_never_changes_and_land_stays_land(self):
        heights, after, _ = eroded(WET, erodibility=1000.0)
        self.assertTrue((after[heights <= 0] == heights[heights <= 0]).all())
        self.assertGreaterEqual(after[heights > 0].min(), orogen.erosion.LOWEST_LAND)

    def test_the_mass_balance_closes(self):
        _, _, balance = eroded(WET)
        residual = (
            balance["eroded_km3"]
            - balance["deposited_km3"]
            - balance["exported_km3"]
            - balance["lake_overflow_km3"]
        )
        self.assertGreater(balance["eroded_km3"], 0)
        self.assertLess(abs(residual), 0.01 * balance["eroded_km3"])

    def test_without_deposition_or_diffusion_nothing_rises_outside_lakes(self):
        with mock.patch.object(orogen.erosion, "HILLSLOPE_DIFFUSIVITY", 0.0):
            heights, after, _ = eroded(WET, deposition=0.0)
        risen = after > heights + 1e-6
        lon, lat = GRID.centres()
        in_bowl = numpy.hypot(lon + 20, lat + 10) < 6
        self.assertFalse((risen & ~in_bowl).any())

    def test_a_closed_basin_fills_with_sediment(self):
        heights, after, _ = eroded(WET)
        centre = GRID.width * (GRID.height // 2 + 10) + GRID.width // 2 - 20
        self.assertGreater(after.ravel()[centre], heights.ravel()[centre])

    def test_an_aoi_leaves_everything_outside_it_untouched(self):
        heights, after, balance = eroded(WET, aoi=[WEST_HALF])
        lon, lat = GRID.centres()
        inside = (lon > -40) & (lon < 0) & (abs(lat) < 20)
        self.assertTrue((after[~inside] == heights[~inside]).all())
        self.assertTrue((after[inside] != heights[inside]).any())
        self.assertNotIn("exported_km3", balance)
        self.assertGreater(balance["aoi_share_of_land"], 0.3)

    def test_the_aoi_tapers_from_nothing_at_its_edge_to_everything_inside(self):
        weight = GRID.area_weight([WEST_HALF], PLANET["radius"])
        row = GRID.height // 2
        self.assertEqual((weight.min(), weight.max()), (0.0, 1.0))
        self.assertTrue(0 < weight[row, 140] < 1)
        self.assertEqual(weight[row, 139], 0.0)
        self.assertEqual(weight[row, 160], 1.0)

    def test_glaciers_carve_a_frozen_range_harder(self):
        _, _, glacial = eroded(FROZEN, glacial=2.0)
        _, _, fluvial = eroded(FROZEN, glacial=0.0)
        self.assertGreater(glacial["glaciated_share"], 0.5)
        self.assertGreater(glacial["eroded_km3"], fluvial["eroded_km3"])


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
            self.terrain = sh.services.terrain.terrain_directory(
                self.directory, "earth"
            )
            self.terrain.mkdir(parents=True)
            GRID.write_png16(
                self.terrain / "dem.png", ridge_and_bowl(), -11200.0, 9200.0
            )
        (self.terrain / "dem.json").write_text(
            json.dumps({"elevation": [-11200.0, 9200.0]})
        )
        write_climate(
            sh.services.climate.climate_directory(self.directory, "earth"), WET
        )

    def build(self) -> list:
        with sh.god.scope(), contextlib.redirect_stdout(io.StringIO()):
            sh.services.Worldloader().load(sh.services.BaseService.default_world_path())
            with mock.patch.object(
                sh.services.ClimateService, "build", return_value=["earth"]
            ):
                return sh.services.ErosionService().build(self.directory)

    def entry(self) -> dict:
        return sh.services.cartography.read_manifest(self.directory)["bodies"]["earth"]

    def test_erosion_is_off_at_a_duration_of_zero(self):
        sh.services.cartography.set_body_settings(
            self.directory, "earth", "erosion", {"duration": 0}
        )
        self.assertEqual(self.build(), [])
        self.assertEqual(
            sh.services.terrain.current_dem(self.directory, "earth", self.entry()),
            self.terrain / "dem.png",
        )

    def test_an_eroded_dem_takes_over_until_the_terrain_is_rebuilt(self):
        sh.services.cartography.set_body_settings(
            self.directory, "earth", "erosion", {"duration": 1.0, "steps": 2}
        )
        self.assertEqual(self.build(), ["earth"])
        out = sh.services.erosion.erosion_directory(self.directory, "earth")
        self.assertEqual(
            sh.services.terrain.current_dem(self.directory, "earth", self.entry()),
            out / "dem.png",
        )
        height = sh.services.svg.channel(
            sh.services.svg.read(self.directory / "earth" / "inkscape" / "map.svg"),
            "height",
        )
        self.assertIn(
            "../erosion/earth-4600000000/dem_8bit.png",
            next(iter(height[0].attrib.values()), "")
            + "".join(height[0].attrib.values()),
        )
        (self.terrain / "relief.png").write_bytes(b"")
        names = {
            layer.name: layer
            for layer in sh.services.cartography.map_layers(
                self.directory, "earth", self.entry()
            )
        }
        self.assertEqual(names["dem"].step, "erosion")
        self.assertEqual(names["terrain-dem"].path, self.terrain / "relief.png")
        later = time.time() + 5
        os.utime(self.terrain / "dem.png", (later, later))
        self.assertEqual(
            sh.services.terrain.current_dem(self.directory, "earth", self.entry()),
            self.terrain / "dem.png",
        )

    def test_the_area_chosen_by_fid_limits_the_erosion(self):
        sh.services.cartography.set_body_settings(
            self.directory, "earth", "erosion", {"duration": 1.0, "steps": 2, "area": 2}
        )
        draw_areas(self.directory, "earth", EAST, WEST_HALF)
        self.assertEqual(self.build(), ["earth"])
        out = sh.services.erosion.erosion_directory(self.directory, "earth")
        summary = json.loads((out / "erosion.json").read_text())
        self.assertGreater(summary["aoi_share_of_land"], 0.3)
        after = orogen.grid.read_png16(out / "dem.png", -11200.0, 9200.0)
        before = orogen.grid.read_png16(self.terrain / "dem.png", -11200.0, 9200.0)
        lon, _ = GRID.centres()
        self.assertTrue((after[lon > 0] == before[lon > 0]).all())

    def test_polygons_left_in_the_old_aoi_gpkg_no_longer_limit_it_and_say_so(self):
        sh.services.cartography.set_body_settings(
            self.directory, "earth", "erosion", {"duration": 1.0, "steps": 2}
        )
        write_gpkg(
            sh.services.erosion.aoi_path(self.directory, "earth"),
            "aoi",
            [(polygon_wkb(WEST_HALF), {})],
        )
        logging.disable(logging.NOTSET)
        with self.assertLogs(sh.logger, "WARNING") as logs:
            self.build()
        self.assertIn("no longer limit erosion", "".join(logs.output))
        out = sh.services.erosion.erosion_directory(self.directory, "earth")
        self.assertNotIn(
            "aoi_share_of_land", json.loads((out / "erosion.json").read_text())
        )

    def test_a_dem_that_is_not_2_to_1_is_refused_with_its_size(self):
        sh.services.cartography.set_body_settings(
            self.directory, "earth", "erosion", {"duration": 1.0, "steps": 2}
        )
        GRID.write_png16(
            self.terrain / "dem.png", ridge_and_bowl()[:, :-1], -11200.0, 9200.0
        )
        height, width = ridge_and_bowl().shape
        with self.assertRaisesRegex(
            sh.core.exceptions.MapProjectError,
            "{} x {} px, not 2:1".format(width - 1, height),
        ):
            self.build()

    def test_bad_erosion_settings_are_refused(self):
        for values in (
            {"duration": -1.0},
            {"steps": 0},
            {"steps": 2.5},
            {"erodibility": 0.0},
        ):
            with (
                self.subTest(values=values),
                self.assertRaises(sh.core.exceptions.MapProjectError),
            ):
                sh.services.cartography.set_body_settings(
                    self.directory, "earth", "erosion", values
                )
