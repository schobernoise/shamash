import contextlib
import io
import json
import logging
import math
import tempfile
import unittest
from pathlib import Path

import numpy
import orogen.climate
import orogen.grid
import orogen.ocean
import yaml
from naturedynamics.astrophysics import insolation

import shamash as sh
from tests.worlds import computed, quiet_logging, seed_world

SOLAR_CONSTANT = 1361.0


class Insolation(unittest.TestCase):
    def test_the_equator_at_equinox_gets_the_flux_over_pi(self):
        self.assertAlmostEqual(
            insolation.daily_mean_insolation(SOLAR_CONSTANT, 0.0, 0.0),
            SOLAR_CONSTANT / math.pi,
        )

    def test_a_pole_in_summer_gets_the_flux_at_the_suns_height_all_day(self):
        tilt = math.radians(23.44)
        declination = insolation.solar_declination(tilt, math.pi / 2)
        self.assertAlmostEqual(declination, tilt)
        self.assertAlmostEqual(
            insolation.daily_mean_insolation(SOLAR_CONSTANT, math.pi / 2, declination),
            SOLAR_CONSTANT * math.sin(tilt),
        )
        self.assertEqual(
            insolation.daily_mean_insolation(SOLAR_CONSTANT, -math.pi / 2, declination),
            0.0,
            "polar night",
        )

    def test_the_vernal_equinox_is_where_the_planet_is_opposite_its_periapsis_turn(
        self,
    ):
        periapsis = math.radians(102.9)
        self.assertAlmostEqual(
            insolation.solar_longitude(math.pi - periapsis, periapsis), 0.0
        )


class Parameters(unittest.TestCase):
    def setUp(self):
        quiet_logging(self)
        with computed():
            self.planet = sh.services.climate.planet_parameters("earth", True)
            self.own = sh.god.summons("earth").surface_temperature

    def test_the_table_starts_at_the_vernal_equinox_and_covers_every_latitude(self):
        table = numpy.array(self.planet["insolation"])
        self.assertEqual(
            table.shape,
            (sh.services.climate.STEPS, len(sh.services.climate.LATITUDES)),
        )
        self.assertAlmostEqual(self.planet["solar_longitude"][0], 0.0, places=6)
        self.assertLess(table[0, 0], 1.0, "the south pole at equinox")
        self.assertGreater(table.max(), 500, "a pole at its solstice")

    def test_the_obliquity_is_written_in_degrees(self):
        self.assertAlmostEqual(self.planet["obliquity_deg"], 23.44, places=2)

    def test_a_featureless_ocean_world_keeps_the_bodys_own_temperature(self):
        grid = orogen.grid.Grid(5.0)
        with (
            tempfile.TemporaryDirectory() as tmp,
            contextlib.redirect_stdout(io.StringIO()),
        ):
            summary = orogen.climate.build(
                numpy.full((36, 72), -1000.0), self.planet, grid, Path(tmp)
            )
        self.assertTrue(summary["converged"])
        self.assertAlmostEqual(
            summary["global_mean_temperature_c"] + 273.15, sum(self.own) / 2, delta=0.5
        )
        self.assertLessEqual(
            summary["open_albedo"],
            self.planet["albedo"],
            "ice is brighter, so open sea is darker than the Bond albedo",
        )


class HighObliquity(unittest.TestCase):
    def test_poles_warmer_than_the_tropics_give_cells_reaching_the_poles(self):
        quiet_logging(self)
        tilted = seed_world(Planet={"axial_tilt": {"value": 60.4, "unit": "deg"}})
        with computed(tilted):
            planet = sh.services.climate.planet_parameters("earth", True)
        printed = io.StringIO()
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(printed):
            summary = orogen.climate.build(
                numpy.full((36, 72), -1000.0), planet, orogen.grid.Grid(5.0), Path(tmp)
            )
        self.assertEqual(summary["hadley_width"], 90.0)
        self.assertEqual(summary["cells_per_hemisphere"], 1)
        self.assertEqual(printed.getvalue().count("as warm as the tropics"), 1)
        self.assertLessEqual(summary["annual_gradient"], 0)


class NearlyUniform(unittest.TestCase):
    def test_a_planet_almost_equally_warm_everywhere_gets_one_cell_per_hemisphere(self):
        earth = {"radius": 6.371e6, "rotation_rate": 7.2921e-5, "molar_mass": 0.029}
        for resolution in (1.0, 0.25):
            with self.subTest(resolution=resolution):
                grid = orogen.grid.Grid(resolution)
                lat = grid.centres()[1]
                months = numpy.broadcast_to(
                    400.0 + 0.05 * numpy.cos(numpy.radians(lat)), (12,) + lat.shape
                )
                winds, circulation = orogen.climate.circulate(months, earth, grid, 1.0)
                self.assertTrue(circulation["uniform"])
                self.assertEqual(circulation["hadley"], 90.0)
                self.assertEqual(circulation["edges"], [90.0])
                self.assertAlmostEqual(circulation["contrast"], 0.05, delta=0.01)
                self.assertTrue(numpy.isfinite(winds).all())
                self.assertLess(numpy.abs(circulation["itcz"]).max(), 90)

    def test_an_earth_like_gradient_is_not_touched(self):
        earth = {"radius": 6.371e6, "rotation_rate": 7.2921e-5, "molar_mass": 0.029}
        grid = orogen.grid.Grid(1.0)
        lat = grid.centres()[1]
        months = numpy.broadcast_to(
            250.0 + 50.0 * numpy.cos(numpy.radians(lat)), (12,) + lat.shape
        )
        circulation = orogen.climate.circulate(months, earth, grid, 1.0)[1]
        self.assertFalse(circulation["uniform"])
        self.assertLess(circulation["hadley"], 90.0)


class Currents(unittest.TestCase):

    def test_the_gyre_returns_north_along_the_basins_western_side(self):
        grid = orogen.grid.Grid(2.0)
        lon, lat = grid.centres()
        land = (numpy.abs(lat) < 70) & (
            ((lon > -100) & (lon < -80)) | ((lon > -10) & (lon < 10))
        )
        trades_and_westerlies = -6 * numpy.cos(numpy.radians(3 * lat))
        wind = numpy.stack([trades_and_westerlies, numpy.zeros_like(lat)])
        earth = {
            "radius": 6.371e6,
            "rotation_rate": 7.2921e-5,
            "pressure": 101325.0,
            "molar_mass": 0.029,
        }
        flow, psi = orogen.ocean.currents(wind, ~land, grid, earth)
        row = numpy.argmin(numpy.abs(lat[:, 0] - 25))
        basin = (lon[row] > -80) & (lon[row] < -10)
        north = flow[1][row][basin]
        self.assertEqual(north.argmax(), 0, "strongest right at the western coast")
        self.assertLess(north[len(north) // 3 :].mean(), 0, "the interior drifts south")
        self.assertGreater(numpy.abs(psi).max() / 1e6, 5, "Sv: a gyre, not noise")


class Maps(unittest.TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        header = "ncols 4\nnrows 2\nxllcorner -180\nyllcorner -90\ncellsize 90\nNODATA_value -9999\n"
        (self.folder / "koppen.asc").write_text(header + "1 2 1 -9999\n2 2 1 1\n")
        (self.folder / "koppen.json").write_text(
            json.dumps(
                [
                    {"code": 1, "name": "Af", "rgb": [0, 0, 255]},
                    {"code": 2, "name": "Am", "rgb": [0, 120, 255]},
                ]
            )
        )
        (self.folder / "temperature_mean_c.asc").write_text(
            header + "-40 0 30 99\n15 -9999 -10 -60\n"
        )

    def rgba(self, name: str):
        return orogen.grid.read_rgba(self.folder / name)

    def test_classes_take_their_colours_and_nodata_stays_clear(self):
        sh.services.climate.write_maps(self.folder)
        koppen = self.rgba("koppen.png")
        self.assertEqual(koppen.shape, (2, 4, 4))
        self.assertEqual(koppen[0, 0].tolist(), [0, 0, 255, 255])
        self.assertEqual(koppen[0, 1].tolist(), [0, 120, 255, 255])
        self.assertEqual(koppen[0, 3, 3], 0)

    def test_temperature_is_painted_from_its_stops_and_clamped_outside(self):
        sh.services.climate.write_maps(self.folder)
        painted = self.rgba("temperature_mean_c.png")
        for (row, col), hex_ in (
            ((0, 0), "#2c1a6b"),
            ((0, 1), "#e8f4ff"),
            ((0, 2), "#c0272d"),
            ((0, 3), "#c0272d"),
            ((1, 3), "#2c1a6b"),
        ):
            with self.subTest(cell=(row, col)):
                self.assertEqual(
                    painted[row, col, :3].tolist(),
                    [int(hex_[i : i + 2], 16) for i in (1, 3, 5)],
                )
        self.assertEqual(painted[1, 1, 3], 0)
        self.assertFalse((self.folder / "precipitation_mm.png").exists())

    def test_a_map_newer_than_its_grid_is_not_drawn_again(self):
        self.assertEqual(len(sh.services.climate.write_maps(self.folder)), 2)
        self.assertEqual(sh.services.climate.write_maps(self.folder), [])


class Build(unittest.TestCase):

    def setUp(self):
        quiet_logging(self)
        self.project = Path(self.enterContext(tempfile.TemporaryDirectory())) / "m"
        with computed():
            sh.services.CartographyService().init_project(
                "earth",
                self.project,
                world_path=sh.services.BaseService.default_world_path(),
            )
        path = sh.services.cartography.manifest_path(self.project, "earth")
        body = yaml.safe_load(path.read_text())
        body["climate"] = {"resolution": 5}
        path.write_text(yaml.safe_dump(body))

    def build(self):
        with computed(), contextlib.redirect_stdout(io.StringIO()):
            return sh.services.ClimateService().build(self.project)

    def test_nothing_without_a_dem_is_a_warning(self):
        logging.disable(logging.NOTSET)
        with self.assertLogs(sh.logger, "WARNING") as logs:
            self.assertEqual(self.build(), [])
        self.assertIn("no body has both a DEM and an atmosphere", logs.output[0])

    def test_a_body_with_a_dem_and_air_gets_every_map(self):
        terrain = self.project / "earth" / "terrain" / "earth-4600000000"
        terrain.mkdir(parents=True)
        lon, _ = orogen.grid.Grid(1.0).centres()
        heights = numpy.where(numpy.abs(lon) < 40, 500.0, -3000.0)
        with contextlib.redirect_stdout(io.StringIO()):
            orogen.grid.Grid(1.0).write_png16(
                terrain / "dem.png", heights, -11200, 9200
            )
        (terrain / "dem.json").write_text(
            json.dumps({"resolution": 1.0, "elevation": [-11200, 9200]})
        )
        self.assertEqual(self.build(), ["earth"])
        out = sh.services.climate.climate_directory(self.project, "earth")
        for name in (
            "planet.json",
            "climate.json",
            "koppen.json",
            "koppen.asc",
            "temperature_mean_c.asc",
            "precipitation_mm.asc",
            "winds_northern_summer.geojson",
            "currents.geojson",
        ):
            self.assertTrue((out / name).is_file(), name)
        koppen = numpy.loadtxt(out / "koppen.asc", skiprows=6)
        self.assertEqual(koppen.shape, (36, 72))
        self.assertTrue(
            ((koppen > 0) == (numpy.abs(lon[::5, ::5] + 2) < 40)).mean() > 0.9,
            "classes on the land only",
        )

    def test_a_resolution_outside_0_to_5_degrees_is_refused(self):
        path = sh.services.cartography.manifest_path(self.project, "earth")
        body = yaml.safe_load(path.read_text())
        body["climate"] = {"resolution": 10}
        path.write_text(yaml.safe_dump(body))
        with self.assertRaisesRegex(
            sh.core.exceptions.MapProjectError, "climate.resolution"
        ):
            sh.services.cartography.read_manifest(self.project)
