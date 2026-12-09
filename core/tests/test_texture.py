import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

import numpy
import orogen.grid
import orogen.koppen

import shamash as sh
from tests.worlds import computed, quiet_logging

WIDTH = 360
LOW, HIGH = -11200.0, 9200.0
DESERT, RAINFOREST = 4, 1
PLANET = {"radius": 6.371e6, "gravity": 9.81, "heat_capacity": 1004.0, "ocean": True}


def landscape() -> numpy.ndarray:
    heights = numpy.full((180, 360), 200.0)
    heights[:, :90] = -4000.0
    heights[:, 90:120] = -200.0
    heights[80:100, 300:320] = 4000.0
    return heights


def rain() -> numpy.ndarray:
    millimetres = numpy.full((180, 360), 800.0)
    millimetres[:, 120:240] = 40.0
    millimetres[:, 240:] = 3000.0
    return millimetres


def write_climate(
    folder: Path, warmest: float = 28.0, ice=None, millimetres=None
) -> None:
    grid = orogen.grid.Grid(1.0)
    lapse = 0.65 * PLANET["gravity"] / PLANET["heat_capacity"]
    height = lapse * numpy.maximum(landscape(), 0)
    for name, celsius in (("mean", warmest - 3), ("warmest", warmest), ("coldest", warmest - 6)):
        grid.write(folder / "temperature_{}_c.asc".format(name), celsius - height)
    grid.write(
        folder / "precipitation_mm.asc", rain() if millimetres is None else millimetres
    )
    if ice is not None:
        grid.write(folder / "sea_ice_months.asc", ice)


def climate_codes() -> numpy.ndarray:
    codes = numpy.full((180, 360), -9999.0)
    codes[:, 120:240] = DESERT
    codes[:, 240:] = RAINFOREST
    return codes


class Texture(unittest.TestCase):
    def setUp(self):
        quiet_logging(self)
        self.enterContext(contextlib.redirect_stdout(io.StringIO()))
        self.project = Path(self.enterContext(tempfile.TemporaryDirectory())) / "m"
        self.enterContext(computed())
        sh.services.CartographyService().init_project(
            "earth", self.project, width=WIDTH
        )
        entry = self.entry()
        dem = sh.services.terrain.current_dem(self.project, "earth", entry)
        dem.parent.mkdir(parents=True)
        orogen.grid.Grid(1.0).write_png16(dem, landscape(), LOW, HIGH)
        dem.with_name("dem.json").write_text(json.dumps({"elevation": [LOW, HIGH]}))
        climate = sh.services.climate.climate_directory(self.project, "earth")
        climate.mkdir(parents=True)
        orogen.grid.Grid(1.0).write(climate / "koppen.asc", climate_codes())
        (climate / "koppen.json").write_text(
            json.dumps(
                [
                    {"code": c, "name": n, "rgb": list(rgb)}
                    for c, n, rgb in orogen.koppen.CLASSES
                ]
            )
        )
        (climate / "planet.json").write_text(json.dumps(PLANET))
        write_climate(climate)
        self.climate = climate

    def entry(self):
        return sh.services.cartography.read_manifest(self.project)["bodies"]["earth"]

    def settings(self, **values):
        sh.services.cartography.set_body_settings(
            self.project, "earth", "texture", values
        )

    def paint(self) -> numpy.ndarray:
        sh.services.TextureService().build(self.project)
        return orogen.grid.read_rgba(
            sh.services.texture.output(self.project, "earth")
        ).astype(int)

    def hydrology(self, rivers):
        folder = sh.services.hydrology.hydrology_directory(self.project, "earth")
        folder.mkdir(parents=True)
        water = numpy.zeros((WIDTH // 2, WIDTH, 4), numpy.uint8)
        orogen.grid.write_rgba(folder / "water.png", water)
        (folder / "lakes.geojson").write_text(
            json.dumps({"type": "FeatureCollection", "features": []})
        )
        features = [
            {
                "type": "Feature",
                "properties": {"discharge": discharge, "order": 1},
                "geometry": {"type": "LineString", "coordinates": [[lon, -60], [lon, 60]]},
            }
            for lon, discharge in rivers
        ]
        (folder / "rivers.geojson").write_text(
            json.dumps({"type": "FeatureCollection", "features": features})
        )

    def test_deserts_are_sand_forests_green_and_peaks_bare(self):
        image = self.paint()
        sand, forest, peak = image[50, 180], image[50, 280], image[90, 310]
        self.assertGreater(sand[0], sand[1] + 10)
        self.assertGreater(forest[1], forest[0] + 10)
        self.assertGreater(peak[0], forest[0] + 40)

    def test_the_sea_is_blue_and_darker_where_deeper(self):
        image = self.paint()
        deep, shallow = image[50, 40], image[50, 105]
        for pixel in (deep, shallow):
            self.assertGreater(pixel[2], pixel[0])
        self.assertLess(deep[:3].sum(), shallow[:3].sum() - 60)

    def test_a_seed_repeats_and_another_differs(self):
        path = sh.services.texture.output(self.project, "earth")
        self.paint()
        first = path.read_bytes()
        self.paint()
        self.assertEqual(path.read_bytes(), first)
        self.settings(seed=1)
        self.paint()
        self.assertNotEqual(path.read_bytes(), first)

    def test_without_shading_both_sides_of_a_mountain_look_alike(self):
        self.settings(noise=0)
        shaded = self.paint()
        self.assertNotEqual(shaded[90, 299].tolist(), shaded[90, 320].tolist())
        self.settings(noise=0, shading=0)
        flat = self.paint()
        self.assertEqual(flat[90, 299].tolist(), flat[90, 320].tolist())

    def test_the_ground_changes_without_an_edge_between_climates(self):
        millimetres = rain()
        millimetres[:, 120:240] = numpy.linspace(40, 3000, 120)
        write_climate(self.climate, millimetres=millimetres)
        self.settings(noise=0)
        image = self.paint()
        row = image[30, 125:235, :3]
        steps = numpy.abs(numpy.diff(row, axis=0)).sum(axis=1)
        self.assertLess(steps.max(), 25)
        self.assertGreater(abs(row[-1] - row[0]).sum(), 100)

    def test_sea_frozen_half_the_year_is_ice_and_open_sea_is_not(self):
        ice = numpy.full((180, 360), numpy.nan)
        ice[:, :120] = 0.0
        ice[:40, :120] = 12.0
        write_climate(self.climate, ice=ice)
        self.settings(noise=0)
        image = self.paint()
        frozen, open_sea = image[10, 40], image[100, 40]
        self.assertGreater(frozen[:3].min(), 200)
        self.assertLess(open_sea[0], 100)

    def test_snow_lies_where_the_warmest_month_is_below_freezing(self):
        self.settings(noise=0)
        warm = self.paint()[50, 280]
        write_climate(self.climate, warmest=-5.0)
        cold = self.paint()[50, 280]
        self.assertGreater(cold[:3].min(), 220)
        self.assertLess(warm[0], 150)

    def test_only_the_larger_rivers_are_drawn(self):
        self.hydrology([(-30.0, 50.0), (-10.0, 5000.0)])
        self.settings(noise=0)
        image = self.paint()
        small, large, beside = image[140, 150], image[140, 170], image[140, 160]
        self.assertGreater(large[2], large[0] + 60)
        self.assertEqual(small.tolist(), beside.tolist())

    def test_the_texture_lies_under_the_painting_and_is_exported(self):
        image = self.paint()
        template = sh.services.cartography.template_path(self.project, "earth")
        document = sh.services.svg.read(template)
        layers = [
            g.get("id")
            for g in document.getroot()
            if g.get("id", "").startswith(("shamash", "surface"))
        ]
        self.assertLess(layers.index("shamash-texture"), layers.index("surface"))
        self.assertNotIn("shamash-texture", sh.services.svg.generated_layers(document))
        self.assertIn('href="../texture/earth-4600000000/texture.png"', template.read_text())
        sh.services.cartography.set_body_painter(self.project, "earth", "photoshop")
        sh.services.CartographyService().refresh(self.project)
        psd = sh.services.psd.read(
            sh.services.photoshop.psd_path(self.project, "earth")
        )
        names = [layer.name for layer in psd.layers]
        self.assertEqual(names.index("map texture (shamash)") + 1, names.index("map"))
        sh.services.photoshop.export(self.project, "earth", self.entry())
        exported = orogen.grid.read_rgba(self.project / "earth" / "map.png").astype(int)
        self.assertEqual(exported[50, 280].tolist(), image[50, 280].tolist())


if __name__ == "__main__":
    unittest.main()
