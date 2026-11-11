import contextlib
import io
import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from fastapi.testclient import TestClient

import shamash as sh
import shamash_server as srv
from tests.worlds import quiet_logging

AREAS = "/v1/projects/earth/bodies/earth/vector/areas"
SQUARE = {
    "type": "Feature",
    "geometry": {
        "type": "MultiPolygon",
        "coordinates": [[[[10.0, 10.0], [20.0, 10.0], [20.0, 20.0], [10.0, 10.0]]]],
    },
    "properties": {"name": "square"},
}


def make_project(root: Path) -> None:
    world = root / "earth.yml"
    shutil.copy(sh.services.BaseService.default_world_path(), world)
    with sh.god.scope(), contextlib.redirect_stdout(io.StringIO()):
        sh.services.Worldloader().load(world)
        sh.services.CartographyService().init_project(
            "earth", root / "earth", world_path=world, width=720, moon_width=360
        )


class Projects(unittest.TestCase):
    def setUp(self):
        quiet_logging(self)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "root"
        self.root.mkdir()
        make_project(self.root)
        (self.root / "not-a-project").mkdir()
        patch = mock.patch.object(srv.settings, "project_root", str(self.root))
        patch.start()
        self.addCleanup(patch.stop)
        self.client = TestClient(srv.create_app())

    def etag(self, url: str = AREAS) -> str:
        return self.client.get(url).headers["etag"]

    def add(self, etag: str, feature: dict = SQUARE):
        return self.client.post(
            AREAS + "/features", json=feature, headers={"If-Match": etag}
        )

    def test_only_folders_with_a_map_yml_are_projects(self):
        self.assertEqual(
            self.client.get("/v1/projects").json(),
            {"projects": [{"name": "earth", "body": "earth"}]},
        )

    def test_a_project_lists_its_bodies_with_radius_and_editable_layers(self):
        project = self.client.get("/v1/projects/earth").json()
        bodies = {body["id"]: body for body in project["bodies"]}
        self.assertEqual(set(bodies), {"earth", "earth_moon_1"})
        self.assertAlmostEqual(bodies["earth"]["radius_m"], 6.37e6, delta=2e4)
        areas = next(l for l in bodies["earth"]["layers"] if l["name"] == "areas")
        self.assertEqual(
            (areas["editable"], areas["geometry"], areas["file"], areas["etag"]),
            (True, "MULTIPOLYGON", "earth/areas.gpkg", '"none"'),
        )

    def test_a_feature_round_trips_and_the_first_write_creates_the_file(self):
        self.assertEqual(self.client.get(AREAS).json()["features"], [])
        written = self.add('"none"')
        self.assertEqual(written.status_code, 201)
        self.assertEqual(written.headers["etag"], written.json()["etag"])
        (feature,) = self.client.get(AREAS).json()["features"]
        self.assertEqual(
            feature,
            {
                "type": "Feature",
                "id": written.json()["fid"],
                "geometry": SQUARE["geometry"],
                "properties": {"name": "square"},
            },
        )

    def test_update_and_delete_go_by_fid(self):
        first = self.add('"none"').json()
        second = self.add(first["etag"]).json()
        renamed = {**SQUARE, "properties": {"name": "renamed"}}
        updated = self.client.put(
            "{}/features/{}".format(AREAS, second["fid"]),
            json=renamed,
            headers={"If-Match": second["etag"]},
        )
        self.assertEqual(updated.status_code, 200)
        deleted = self.client.delete(
            "{}/features/{}".format(AREAS, first["fid"]),
            headers={"If-Match": updated.json()["etag"]},
        )
        self.assertEqual(deleted.status_code, 200)
        self.assertEqual(
            [
                (f["id"], f["properties"]["name"])
                for f in self.client.get(AREAS).json()["features"]
            ],
            [(second["fid"], "renamed")],
        )

    def test_a_write_without_if_match_is_428_and_with_a_stale_one_412(self):
        no_header = self.client.post(AREAS + "/features", json=SQUARE)
        self.assertEqual(
            (no_header.status_code, no_header.json()["error"]["code"]),
            (428, "PRECONDITION_REQUIRED"),
        )
        stale = self.add('"none"').json()["etag"]
        self.add(stale)
        refused = self.add(stale)
        self.assertEqual(
            (refused.status_code, refused.json()["error"]["code"]),
            (412, "LAYER_CHANGED"),
        )
        self.assertEqual(refused.json()["error"]["details"]["etag"], self.etag())
        self.assertEqual(len(self.client.get(AREAS).json()["features"]), 2)

    def test_a_file_changed_behind_our_back_is_412(self):
        etag = self.add('"none"').json()["etag"]
        path = self.root / "earth" / "earth" / "areas.gpkg"
        stamp = path.stat().st_mtime_ns + 1_000_000
        os.utime(path, ns=(stamp, stamp))
        self.assertEqual(self.add(etag).status_code, 412)

    def test_a_rejected_feature_is_422_and_names_no_server_path(self):
        etag = '"none"'
        for feature in (
            {
                "geometry": {"type": "Point", "coordinates": [1.0, 2.0]},
                "properties": {},
            },
            {**SQUARE, "properties": {"population": 3}},
            [1, 2],
        ):
            with self.subTest(feature=feature):
                response = self.add(etag, feature)
                self.assertEqual(response.status_code, 422)
                self.assertEqual(response.json()["error"]["code"], "FEATURE_REJECTED")
                self.assertNotIn(str(self.root), response.json()["error"]["message"])
                etag = self.etag()

    def test_only_editable_layers_inside_the_root_can_be_reached(self):
        for url in (
            "/v1/projects/not-a-project",
            "/v1/projects/earth/bodies/mars/vector/areas",
            "/v1/projects/earth/bodies/earth/vector/nothing",
            "/v1/projects/earth/bodies/earth/raster/areas",
        ):
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 404)
        (self.root / "earth" / "earth" / "networks").mkdir(exist_ok=True)
        (self.root / "earth" / "earth" / "networks" / "roads.geojson").write_text("{}")
        written = self.client.post(
            "/v1/projects/earth/bodies/earth/vector/roads/features",
            json=SQUARE,
            headers={"If-Match": '"none"'},
        )
        self.assertEqual(written.status_code, 404)

    def test_a_project_outside_the_root_is_never_opened(self):
        shutil.copy(self.root / "earth" / "map.yml", self.root.parent / "map.yml")
        response = self.client.get("/v1/projects/%2E%2E")
        self.assertEqual(
            (response.status_code, response.json()["error"]["code"]),
            (404, "PROJECT_NOT_FOUND"),
        )

    def test_without_a_root_every_project_route_is_503(self):
        with mock.patch.object(srv.settings, "project_root", None):
            response = self.client.get("/v1/projects")
        self.assertEqual(
            (response.status_code, response.json()["error"]["code"]),
            (503, "PROJECTS_DISABLED"),
        )


if __name__ == "__main__":
    unittest.main()
