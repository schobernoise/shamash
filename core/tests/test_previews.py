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
            / "phase-1"
            / "reconstructed"
        )
        tectonics.mkdir(parents=True)
        real = sh.services.variants.folder(self.project, "earth", "terrain")
        real.mkdir(parents=True)
        (real / "dem_8bit.png").write_bytes(b"built")
        shown = self.layers()
        self.assertFalse(shown["dem"].preview)
        self.assertEqual(shown["dem"].path, real / "dem_8bit.png")

    def test_only_tectonics_terrain_and_climate_preview(self):
        with computed(), self.assertRaisesRegex(ValueError, "no preview for hydrology"):
            previews.preview(self.project, "earth", "hydrology")
