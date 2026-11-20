import contextlib
import io
import os
import tempfile
import unittest
from pathlib import Path

import numpy
import orogen.grid

import shamash as sh
from tests.worlds import computed, quiet_logging

DATA = Path(__file__).parent / "data"
psd = sh.services.psd
photoshop = sh.services.photoshop


def solid(height, width, rgba):
    pixels = numpy.zeros((height, width, 4), numpy.uint8)
    pixels[...] = rgba
    return pixels


class Format(unittest.TestCase):
    def setUp(self):
        quiet_logging(self)
        self.tmp = Path(self.enterContext(tempfile.TemporaryDirectory()))

    def test_packbits_unpacks_apples_example(self):
        packed = bytes.fromhex("FEAA0280002AFDAA0380002A22F7AA")
        expected = bytes.fromhex("AAAAAA80002AAAAAAAAA80002A22AAAAAAAAAAAAAAAAAAAA")
        self.assertEqual(psd.unpacked(packed, len(expected), "tn1023"), expected)

    def test_a_psd_written_by_imagemagick_is_read(self):
        document = psd.read(DATA / "magick_layers.psd")
        self.assertEqual((document.width, document.height), (8, 4))
        self.assertEqual(
            [layer.name for layer in document.layers], ["red left", "blue half"]
        )
        red, blue = (layer.pixels() for layer in document.layers)
        self.assertEqual(red[3, 3].tolist(), [255, 0, 0, 255])
        self.assertEqual(red[0, 4].tolist()[3], 0)
        self.assertEqual(blue[2, 7].tolist(), [0, 0, 255, 128])
        self.assertEqual(blue[0, 7].tolist()[3], 0)

    def test_layers_come_back_as_written_and_untouched_ones_byte_for_byte(self):
        document = psd.read(DATA / "magick_layers.psd")
        theirs = (document.layers[0].record, list(document.layers[0].data))
        mine = psd.Layer("höhe grün", visible=False, opacity=128)
        mine.put(solid(2, 3, (10, 200, 30, 255)), top=1, left=2)
        document.layers.append(mine)
        psd.write(self.tmp / "m.psd", document)
        again = psd.read(self.tmp / "m.psd")
        self.assertEqual((again.layers[0].record, again.layers[0].data), theirs)
        back = again.layers[2]
        self.assertEqual(
            (back.name, back.visible, back.opacity), ("höhe grün", False, 128)
        )
        self.assertEqual((back.top, back.left, back.size), (1, 2, (2, 3)))
        self.assertEqual(back.pixels()[1, 2].tolist(), [10, 200, 30, 255])
        self.assertFalse(
            psd.write(self.tmp / "m.psd", again), "unchanged bytes are not written"
        )

    def test_layers_composite_over_each_other_with_their_opacity(self):
        under, over = psd.Layer("under"), psd.Layer("over", opacity=128)
        under.put(solid(2, 2, (0, 0, 255, 255)))
        over.put(solid(1, 2, (255, 0, 0, 255)))
        result = psd.composite([under, over], 2, 2)
        self.assertEqual(result[1, 0].tolist(), [0, 0, 255, 255])
        self.assertEqual(result[0, 0].tolist(), [128, 0, 127, 255])


class Painting(unittest.TestCase):
    WIDTH = 360

    def setUp(self):
        quiet_logging(self)
        self.enterContext(contextlib.redirect_stdout(io.StringIO()))
        self.project = Path(self.enterContext(tempfile.TemporaryDirectory())) / "m"
        self.scope = self.enterContext(computed())
        sh.services.CartographyService().init_project(
            "earth", self.project, width=self.WIDTH
        )
        sh.services.cartography.set_body_painter(self.project, "earth", "photoshop")
        self.entry = sh.services.cartography.read_manifest(self.project)["bodies"][
            "earth"
        ]
        self.dem(100)

    def dem(self, grey):
        path = sh.services.terrain.current_dem(
            self.project, "earth", self.entry
        ).with_name("dem_8bit.png")
        path.parent.mkdir(parents=True, exist_ok=True)
        rows = numpy.full((90, 180), grey, numpy.uint8)
        orogen.grid.write_png(path, rows, 180, 8, 0)
        return path

    def psd(self):
        return psd.read(photoshop.psd_path(self.project, "earth"))

    def test_the_template_holds_the_dem_and_a_layer_to_paint_per_channel(self):
        photoshop.template(self.project, "earth", self.entry)
        document = self.psd()
        self.assertEqual(
            [layer.name for layer in document.layers],
            [
                "height dem (shamash)",
                "height",
                "water",
                "night",
                "clouds",
                "map",
                "guide grid (shamash)",
            ],
        )
        self.assertEqual(
            document.layer("height dem (shamash)").pixels()[0, 0].tolist(),
            [100, 100, 100, 255],
        )
        self.assertTrue(document.layer("map").visible)
        self.assertFalse(document.layer("height").visible)

    def test_a_refresh_replaces_its_own_layers_and_keeps_yours(self):
        photoshop.template(self.project, "earth", self.entry)
        document = self.psd()
        mine = psd.Layer("height mountains", visible=False)
        mine.put(solid(10, 10, (200, 200, 200, 255)), 20, 20)
        document.layers.insert(2, mine)
        psd.write(photoshop.psd_path(self.project, "earth"), document)
        kept = self.psd().layer("height mountains")
        later = os.stat(photoshop.psd_path(self.project, "earth")).st_mtime + 10
        os.utime(self.dem(120), (later, later))
        photoshop.template(self.project, "earth", self.entry)
        refreshed = self.psd()
        again = refreshed.layer("height mountains")
        self.assertEqual((again.record, again.data), (kept.record, kept.data))
        self.assertEqual(refreshed.layer("height dem (shamash)").pixels()[0, 0, 0], 120)
        self.assertEqual(refreshed.layers.index(again), 2)

    def test_the_export_writes_the_png_inkscape_would(self):
        photoshop.template(self.project, "earth", self.entry)
        document = self.psd()
        paint = document.layer("map")
        paint.put(solid(5, 5, (255, 0, 0, 255)), 10, 10)
        bump = psd.Layer("height bump", visible=False, opacity=255)
        bump.put(solid(5, 5, (240, 240, 240, 255)), 50, 50)
        document.layers.insert(2, bump)
        psd.write(photoshop.psd_path(self.project, "earth"), document)
        photoshop.export(self.project, "earth", self.entry)
        colour = orogen.grid.read_rgba(self.project / "earth" / "map.png")
        self.assertEqual(colour[12, 12].tolist(), [255, 0, 0, 255])
        self.assertEqual(colour[0, 0, 3], 0, "the grid guide is not exported")
        height = orogen.grid.read_png_rows(
            self.project / "earth" / "height.png", 16, 0
        ).view(">u2")
        self.assertEqual(height[52, 52], 240 * 257, "a hidden height layer is exported")
        self.assertEqual(height[0, 0], 100 * 257)
        self.assertEqual(height.shape, (self.WIDTH // 2, self.WIDTH))

    def test_a_painter_is_inkscape_or_photoshop(self):
        with self.assertRaisesRegex(
            sh.core.exceptions.MapProjectError, "painter is inkscape or photoshop"
        ):
            sh.services.cartography.set_body_painter(self.project, "earth", "gimp")


if __name__ == "__main__":
    unittest.main()
