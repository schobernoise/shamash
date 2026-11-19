import contextlib
import io
import tempfile
import unittest
from pathlib import Path

import shamash as sh
from shamash import cli
from tests.worlds import polygon_wkb, quiet_logging, write_gpkg

WEST = [[[-40.0, -20.0], [0.0, -20.0], [0.0, 20.0], [-40.0, 20.0], [-40.0, -20.0]]]
EAST = [[[0.0, -20.0], [40.0, -20.0], [40.0, 20.0], [0.0, 20.0], [0.0, -20.0]]]


def init_project(directory: Path) -> None:
    with sh.god.scope(), contextlib.redirect_stdout(io.StringIO()):
        sh.services.Worldloader().load(sh.services.BaseService.default_world_path())
        sh.services.CartographyService().init_project(
            "earth", directory, width=720, moon_width=360
        )


def draw_areas(directory: Path, body_id: str, *rings) -> None:
    write_gpkg(
        sh.services.areas.areas_path(directory, body_id),
        sh.services.areas.AREA_LAYER,
        [(polygon_wkb(r), {"name": "area {}".format(n)}) for n, r in enumerate(rings)],
        ("name",),
    )


class Areas(unittest.TestCase):
    def setUp(self):
        quiet_logging(self)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory = Path(tmp.name) / "earth"
        init_project(self.directory)

    def test_a_fid_picks_its_own_feature_and_0_is_everywhere(self):
        draw_areas(self.directory, "earth", WEST, EAST)
        polygons = sh.services.areas.area_polygons(self.directory, "earth", 2)
        self.assertEqual(polygons, [EAST])
        self.assertIsNone(sh.services.areas.area_polygons(self.directory, "earth", 0))

    def test_a_fid_that_is_not_drawn_is_refused_naming_the_drawn_ones(self):
        draw_areas(self.directory, "earth", WEST, EAST)
        with self.assertRaisesRegex(
            sh.core.exceptions.MapProjectError, "no area fid 3 .fids: 1, 2"
        ):
            sh.services.areas.area_polygons(self.directory, "earth", 3)

    def test_without_an_areas_file_every_fid_but_0_is_refused(self):
        with self.assertRaisesRegex(sh.core.exceptions.MapProjectError, "none drawn"):
            sh.services.areas.area_polygons(self.directory, "earth", 1)

    def test_every_section_with_an_area_takes_it_from_map_yml(self):
        for section in ("terrain", "erosion", "hydrology", "deserts", "networks"):
            with self.subTest(section=section):
                sh.services.cartography.set_body_settings(
                    self.directory, "earth", section, {"area": 2}
                )
                entry = sh.services.cartography.read_manifest(self.directory)["bodies"][
                    "earth"
                ]
                self.assertEqual(
                    sh.services.areas.chosen_area(entry, section, "earth"), 2
                )
                self.assertEqual(
                    sh.services.areas.chosen_area(
                        entry, section, "earth", {"earth": 5}
                    ),
                    5,
                )

    def test_an_area_that_is_not_a_whole_fid_is_refused(self):
        for value in (-1, 1.5):
            with (
                self.subTest(value=value),
                self.assertRaisesRegex(sh.core.exceptions.MapProjectError, "area"),
            ):
                sh.services.cartography.set_body_settings(
                    self.directory, "earth", "hydrology", {"area": value}
                )

    def test_the_area_never_reaches_the_algorithms_settings(self):
        self.assertEqual(
            sh.services.areas.without_area({"area": 3, "seed": 1}), {"seed": 1}
        )


class Flag(unittest.TestCase):
    def setUp(self):
        quiet_logging(self)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory = Path(tmp.name) / "earth"
        init_project(self.directory)

    def overrides(self, *values) -> dict:
        argv = ["map", "hydrology", str(self.directory)]
        for value in values:
            argv += ["--area", value]
        with sh.god.scope():
            sh.services.Worldloader().load(sh.services.cartography.project_world(self.directory))
            return cli.area_overrides(cli.parse_args(argv))

    def test_a_bare_fid_is_for_the_projects_own_body(self):
        self.assertEqual(self.overrides("3"), {"earth": 3})

    def test_a_body_can_be_named(self):
        self.assertEqual(
            self.overrides("2", "earth_moon_1=0"), {"earth": 2, "earth_moon_1": 0}
        )

    def test_no_flag_leaves_map_yml_in_charge(self):
        self.assertEqual(self.overrides(), {})

    def test_a_body_the_project_does_not_map_is_refused(self):
        with self.assertRaisesRegex(ValueError, "mars"):
            self.overrides("mars=1")

    def test_a_fid_that_is_not_a_whole_number_is_refused(self):
        for value in ("east", "-1", "earth=1.5"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.overrides(value)

    def test_every_per_body_algorithm_takes_the_flag(self):
        for action in ("terrain", "erosion", "hydrology", "deserts", "networks"):
            with self.subTest(action=action):
                args = cli.parse_args(
                    ["map", action, str(self.directory), "--area", "4"]
                )
                self.assertEqual(args.area, ["4"])
