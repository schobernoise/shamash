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


def landscape() -> numpy.ndarray:
    heights = numpy.full((180, 360), 200.0)
    heights[:, :90] = -4000.0
    heights[:, 90:120] = -200.0
    heights[80:100, 300:320] = 4000.0
    return heights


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
        (climate / "planet.json").write_text(json.dumps({"radius": 6.371e6}))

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

    def test_deserts_are_sand_forests_green_and_peaks_rock(self):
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
