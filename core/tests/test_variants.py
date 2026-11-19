import logging
import tempfile
import unittest
from pathlib import Path

import shamash as sh
from tests.worlds import computed, edit_body, quiet_logging

variants = sh.services.variants


class Variants(unittest.TestCase):
    def setUp(self):
        quiet_logging(self)
        self.project = Path(self.enterContext(tempfile.TemporaryDirectory())) / "m"
        with computed():
            sh.services.CartographyService().init_project("earth", self.project)

    def built(self, step: str, *names: str) -> Path:
        out = variants.folder(self.project, "earth", step)
        out.mkdir(parents=True, exist_ok=True)
        for name in names:
            (out / name).write_bytes(step.encode())
        return out

    def height_link(self) -> str:
        template = sh.services.cartography.template_path(self.project, "earth")
        channel = sh.services.svg.channel(sh.services.svg.read(template), "height")
        return channel[0].get("{%s}href" % sh.services.svg.XLINK)

    def test_a_step_without_a_choice_is_its_v1(self):
        self.assertEqual(
            variants.folder(self.project, "earth", "terrain"),
            self.project / "earth" / "terrain" / "v1",
        )
        self.assertEqual(variants.numbers(self.project, "earth", "terrain"), [])

    def test_a_missing_variant_is_refused_naming_the_ones_there_are(self):
        self.built("terrain", "dem.png")
        with self.assertRaisesRegex(
            sh.core.exceptions.MapProjectError, "has no v3; its variants are v1"
        ):
            variants.choose(self.project, "earth", "terrain", 3)

    def test_a_new_variant_copies_the_chosen_one_and_takes_over_the_links(self):
        self.built("terrain", "dem.png", "dem_8bit.png")
        variants.record(self.project, ["earth"], "terrain")
        self.assertEqual(variants.branch(self.project, "earth", "terrain"), 2)
        copy = self.project / "earth" / "terrain" / "v2"
        self.assertEqual(
            sorted(p.name for p in copy.iterdir()), ["dem.png", "dem_8bit.png"]
        )
        self.assertEqual(variants.chosen(self.project, "earth", "terrain"), 2)
        self.assertEqual(self.height_link(), "../terrain/v2/dem_8bit.png")

    def test_choosing_keeps_the_maps_comments_and_relinks(self):
        self.built("terrain", "dem.png", "dem_8bit.png")
        variants.branch(self.project, "earth", "terrain")
        path = sh.services.cartography.manifest_path(self.project, "earth")
        path.write_text("# mine\n" + path.read_text())
        variants.choose(self.project, "earth", "terrain", 1)
        self.assertTrue(path.read_text().startswith("# mine\n"))
        self.assertIn("terrain: 1", path.read_text())
        self.assertEqual(self.height_link(), "../terrain/v1/dem_8bit.png")

    def test_a_variant_made_from_one_no_longer_chosen_is_reported(self):
        self.built("terrain", "dem.png", "dem_8bit.png")
        self.built("climate", "planet.json")
        variants.record(self.project, ["earth"], "climate")
        self.assertEqual(
            variants.made_from(self.project, "earth", "climate"), {"terrain": 1}
        )
        self.assertEqual(variants.mismatches(self.project, "earth"), [])
        variants.branch(self.project, "earth", "terrain")
        self.assertEqual(
            variants.mismatches(self.project, "earth"),
            ["climate v1 of earth was made from terrain v1; terrain v2 is chosen"],
        )
        variants.choose(self.project, "earth", "terrain", 1)
        self.assertEqual(variants.mismatches(self.project, "earth"), [])

    def test_old_outputs_move_into_v1_with_their_links_and_drawings_stay(self):
        body = self.project / "earth"
        for path in (
            "terrain/dem.png",
            "terrain/dem_8bit.png",
            "networks/night.png",
            "networks/cities.gpkg",
        ):
            (body / path).parent.mkdir(exist_ok=True)
            (body / path).write_bytes(b"old")
        template = sh.services.cartography.template_path(self.project, "earth")
        document = sh.services.svg.read(template)
        for channel, image_id, href in (
            ("height", sh.services.terrain.IMAGE_ID, "../terrain/dem_8bit.png"),
            ("night", sh.services.networks.NIGHT_IMAGE_ID, "../networks/night.png"),
        ):
            sh.services.svg.put_image(
                sh.services.svg.channel(document, channel), image_id, href, 720
            )
        sh.services.svg.write(document, template)
        logging.disable(logging.NOTSET)
        with self.assertLogs(sh.logger, "WARNING") as logged:
            sh.services.cartography.read_manifest(self.project)
        self.assertIn("terrain, networks into v1/", logged.output[0])
        self.assertTrue((body / "terrain" / "v1" / "dem.png").is_file())
        self.assertTrue((body / "networks" / "v1" / "night.png").is_file())
        self.assertTrue((body / "networks" / "cities.gpkg").is_file())
        self.assertEqual(self.height_link(), "../terrain/v1/dem_8bit.png")
        drawn = template.read_bytes()
        sh.services.cartography.read_manifest(self.project)
        self.assertEqual(template.read_bytes(), drawn)
        self.assertEqual(variants.numbers(self.project, "earth", "networks"), [1])

    def test_variants_must_name_a_step_and_a_number_from_1(self):
        for given in ({"terrain": 0}, {"plates": 1}, {"terrain": True}, [1]):
            with self.subTest(variants=given):
                edit_body(
                    self.project, "earth", lambda body: body.update(variants=given)
                )
                with self.assertRaisesRegex(
                    sh.core.exceptions.MapProjectError, "variants maps"
                ):
                    sh.services.cartography.read_manifest(self.project)

    def test_the_map_shows_the_generated_files_of_the_chosen_variant(self):
        def layers() -> dict:
            body = sh.services.cartography.read_manifest(self.project)["bodies"][
                "earth"
            ]
            return {
                l.name: l
                for l in sh.services.cartography.map_layers(self.project, "earth", body)
            }

        self.built("hydrology", "rivers.geojson")
        variants.branch(self.project, "earth", "hydrology")
        rivers = layers()["rivers"]
        self.assertEqual((rivers.path.parent.name, rivers.step), ("v2", "hydrology"))
        variants.choose(self.project, "earth", "hydrology", 1)
        self.assertEqual(layers()["rivers"].path.parent.name, "v1")
        self.assertNotIn("lakes", layers())


if __name__ == "__main__":
    unittest.main()
