import hashlib
import json
import tempfile
import unittest
from pathlib import Path

import shamash as sh
from tests.worlds import computed, quiet_logging

previews = sh.services.previews


def hashes(project: Path) -> dict:
    return {
        path.relative_to(project)
        .as_posix(): hashlib.sha256(path.read_bytes())
        .hexdigest()
        for path in sorted(project.rglob("*"))
        if path.is_file() and previews.FOLDER not in path.parts
    }


class Previews(unittest.TestCase):
    def setUp(self):
        quiet_logging(self)
        self.project = Path(self.enterContext(tempfile.TemporaryDirectory())) / "m"
        with computed():
            sh.services.CartographyService().init_project("earth", self.project)

    def layers(self) -> dict:
        entry = sh.services.cartography.read_manifest(self.project)["bodies"]["earth"]
        with computed():
            return {
                layer.name: layer
                for layer in sh.services.cartography.map_layers(
                    self.project, "earth", entry
                )
            }

    def test_a_terrain_preview_previews_the_missing_tectonics_and_touches_nothing_else(
        self,
    ):
        before = hashes(self.project)
        with computed():
            ran = previews.preview(self.project, "earth", "terrain")
        self.assertEqual(ran, ["tectonics", "terrain"])
        self.assertEqual(hashes(self.project), before)
        dem = previews.folder(self.project, "earth", "terrain") / "dem.json"
        self.assertEqual(
            json.loads(dem.read_text())["resolution"],
            previews.PREVIEW_RESOLUTION["terrain"],
        )
        frames = sh.services.tectonics.frames(self.project, "earth")
        self.assertTrue(frames["preview"])
        self.assertIn(0, frames["times"])
        shown = self.layers()
        self.assertEqual(hashes(self.project), before)
        self.assertTrue(shown["dem"].preview)
        self.assertEqual(shown["dem"].path, dem.with_name("dem_8bit.png"))
        self.assertTrue(shown["flow"].preview)

    def test_an_existing_upstream_preview_is_reused_and_a_built_step_wins(self):
        tectonics = (
            previews.folder(self.project, "earth", "tectonics")
            / "temp"
            / "reconstructed"
        )
        tectonics.mkdir(parents=True)
        with computed():
            real = sh.services.snapshots.folder(self.project, "earth", "terrain")
        real.mkdir(parents=True)
        (real / "dem_8bit.png").write_bytes(b"built")
        shown = self.layers()
        self.assertFalse(shown["dem"].preview)
        self.assertEqual(shown["dem"].path, real / "dem_8bit.png")

    def test_erosion_does_not_preview(self):
        with computed(), self.assertRaisesRegex(ValueError, "no preview for erosion"):
            previews.preview(self.project, "earth", "erosion")

    def test_a_step_previews_only_what_it_reads(self):
        self.assertEqual(
            previews.chain("networks"),
            ["tectonics", "terrain", "climate", "hydrology", "networks"],
        )
        self.assertEqual(
            previews.chain("deserts"), ["tectonics", "terrain", "climate", "deserts"]
        )

    def test_a_texture_preview_runs_its_chain_at_the_preview_width_and_touches_nothing_else(
        self,
    ):
        before = hashes(self.project)
        with computed():
            ran = previews.preview(self.project, "earth", "texture")
        self.assertEqual(
            ran, ["tectonics", "terrain", "climate", "hydrology", "texture"]
        )
        self.assertEqual(hashes(self.project), before)
        texture = previews.folder(self.project, "earth", "texture") / "texture.png"
        water = previews.folder(self.project, "earth", "hydrology") / "water.png"
        for path in (texture, water):
            self.assertEqual(
                sh.services.cartography.png_size(path),
                (previews.PREVIEW_WIDTH, previews.PREVIEW_WIDTH // 2),
            )
        shown = self.layers()
        self.assertTrue(shown["texture"].preview)
        self.assertEqual(shown["texture"].path, texture)
        with computed():
            climate = sh.services.climate.output(self.project, "earth")
        climate_preview = (
            previews.folder(self.project, "earth", "climate") / climate.name
        )
        made = climate_preview.stat().st_mtime_ns
        with computed():
            self.assertEqual(
                previews.preview(self.project, "earth", "deserts"), ["deserts"]
            )
        self.assertEqual(climate_preview.stat().st_mtime_ns, made)
        self.assertEqual(hashes(self.project), before)
