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
        terrain = self.project / "earth" / "terrain"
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
