import contextlib
import io
import os
import shutil
import tempfile
import unittest

import yaml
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
            {"projects": [{"name": "earth", "bodies": ["earth", "earth_moon_1"]}]},
        )

    def test_a_project_lists_its_bodies_with_radius_and_editable_layers(self):
        project = self.client.get("/v1/projects/earth").json()
        bodies = {body["id"]: body for body in project["bodies"]}
        self.assertEqual(set(bodies), {"earth", "earth_moon_1"})
        self.assertEqual(project["planet"], "earth")
        self.assertEqual(bodies["earth_moon_1"]["grid"], {"major": 30, "minor": 10})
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

    def test_states_follow_core_in_build_order(self):
        states = self.client.get("/v1/projects/earth/bodies/earth/states").json()["states"]
        self.assertEqual([s["step"] for s in states], list(sh.services.pipeline.STEPS))
        by_step = {s["step"]: s for s in states}
        self.assertEqual(by_step["tectonics"]["state"], "blocked")
        self.assertIn("no plates drawn", by_step["tectonics"]["reason"])
        self.assertEqual(by_step["erosion"]["state"], "blocked")
        self.assertEqual(
            self.client.get("/v1/projects/earth/bodies/nobody/states").status_code, 404
        )

    def test_settings_read_with_defaults_and_set_like_map_set(self):
        settings = "/v1/projects/earth/bodies/earth/settings"
        terrain = self.client.get(settings).json()["terrain"]
        self.assertEqual(terrain, sh.services.cartography.PLACEMENTS["terrain"])
        changed = self.client.patch(settings + "/terrain", json={"values": {"seed": 7}})
        self.assertEqual(changed.json()["terrain"]["seed"], 7)
        self.assertIn("seed: 7\n", (self.root / "earth" / "earth" / "map.yml").read_text())
        for section, values in (("terrain", {"seed": -1, "resolution": 0}), ("weather", {"x": 1})):
            with self.subTest(section=section):
                refused = self.client.patch(settings + "/" + section, json={"values": values})
                self.assertEqual(
                    (refused.status_code, refused.json()["error"]["code"]),
                    (422, "SETTING_REJECTED"),
                )
                self.assertNotIn(str(self.root), refused.json()["error"]["message"])

    def test_the_painter_is_written_to_map_yml_and_described(self):
        url = "/v1/projects/earth/bodies/earth/painter"
        self.assertEqual(self.client.put(url, json={"painter": "photoshop"}).json(), {"painter": "photoshop"})
        self.assertIn("painter: photoshop", (self.root / "earth" / "earth" / "map.yml").read_text())
        described = self.client.get("/v1/projects/earth").json()["bodies"]
        self.assertEqual([body["painter"] for body in described if body["id"] == "earth"], ["photoshop"])
        refused = self.client.put(url, json={"painter": "gimp"})
        self.assertEqual((refused.status_code, refused.json()["error"]["code"]), (422, "SETTING_REJECTED"))
        self.assertNotIn(str(self.root), refused.json()["error"]["message"])

    def test_wells_are_written_to_map_yml_and_refused_when_wrong(self):
        wells = "/v1/projects/earth/bodies/earth/wells"
        self.assertEqual(self.client.get(wells).json(), {"wells": []})
        given = [{"lon": -60.0, "lat": 20.0, "kind": "up"}]
        self.assertEqual(self.client.put(wells, json={"wells": given}).json(), {"wells": given})
        self.assertIn("kind: up", (self.root / "earth" / "earth" / "map.yml").read_text())
        refused = self.client.put(wells, json={"wells": [{"lon": 0, "lat": 0, "kind": "sideways"}]})
        self.assertEqual(
            (refused.status_code, refused.json()["error"]["code"]), (422, "SETTING_REJECTED")
        )
        self.assertEqual(self.client.put(wells, json={"wells": [{"lon": 0, "lat": 95, "kind": "up"}]}).status_code, 422)

    def test_frames_list_the_reconstruction_and_serve_its_files(self):
        frames = "/v1/projects/earth/bodies/earth/tectonics/frames"
        self.assertEqual(
            self.client.get(frames).json(),
            {
                "snapshot": "temp",
                "times": [],
                "preview": False,
                "snapshots": [{"snapshot": "temp", "duration": None, "offset": 0.0, "times": []}],
                "start": 4_600_000_000,
            },
        )
        self.reconstruct(4_610_000_000, 10)
        self.assertEqual(self.client.get(frames).json()["times"], [0, 10])
        served = self.client.get(frames + "/10/plates")
        self.assertEqual((served.status_code, served.json()["type"]), (200, "FeatureCollection"))
        for missing in ("/20/plates", "/10/continents", "/10/secrets"):
            with self.subTest(url=missing):
                self.assertEqual(self.client.get(frames + missing).status_code, 404)

    def reconstruct(self, years, duration):
        snapshot = self.root / "earth" / "earth" / "tectonics" / "earth-{}".format(years)
        for folder in ("reconstructed", "gplates", "next"):
            (snapshot / folder).mkdir(parents=True, exist_ok=True)
        for t in (0, duration):
            (snapshot / "reconstructed" / "plates_{}Ma.geojson".format(t)).write_text(
                '{"type": "FeatureCollection", "features": [], "years": %d}' % years
            )
        (snapshot / "next" / "plates.geojson").write_text("{}")
        (snapshot / "gplates" / "tectonics.json").write_text('{"duration": %d}' % duration)

    def test_an_earlier_snapshot_is_served_by_name_and_the_latest_can_be_removed(self):
        frames = "/v1/projects/earth/bodies/earth/tectonics/frames"
        snapshots = "/v1/projects/earth/bodies/earth/snapshots"
        self.reconstruct(4_800_000_000, 200)
        self.reconstruct(4_850_000_000, 50)
        built = self.root / "earth" / "earth" / "terrain" / "earth-4850000000"
        built.mkdir(parents=True)
        (built / "dem.png").write_bytes(b"png")
        listed = self.client.get(frames).json()["snapshots"]
        self.assertEqual(
            [(p["snapshot"], p["offset"]) for p in listed],
            [("earth-4800000000", 50.0), ("earth-4850000000", 0.0)],
        )
        self.assertEqual(
            self.client.get(frames + "/200/plates?snapshot=earth-4800000000").json()["years"], 4_800_000_000
        )
        self.assertEqual(self.client.get(frames + "/50/plates").json()["years"], 4_850_000_000)
        for missing in (
            "/200/plates",
            "/200/plates?snapshot=earth-4900000000",
            "/200/plates?snapshot=..%2Fearth-4800000000",
        ):
            with self.subTest(url=missing):
                self.assertEqual(self.client.get(frames + missing).status_code, 404)
        summary = self.client.get(snapshots).json()
        self.assertEqual(summary["latest"], "earth-4850000000")
        self.assertEqual(
            [(s["snapshot"], s["steps"]) for s in summary["snapshots"]],
            [("earth-4800000000", []), ("earth-4850000000", ["terrain"])],
        )
        self.assertEqual(
            summary["snapshots"][0]["folder"], str(Path("earth") / "tectonics" / "earth-4800000000")
        )
        refused = self.client.delete(snapshots + "/earth-4800000000")
        self.assertEqual((refused.status_code, refused.json()["error"]["code"]), (422, "SNAPSHOT_REJECTED"))
        removed = self.client.delete(snapshots + "/earth-4850000000")
        self.assertEqual(removed.status_code, 200, removed.text)
        self.assertEqual([p["snapshot"] for p in removed.json()["snapshots"]], ["earth-4800000000"])
        self.assertFalse((self.root / "earth" / "earth" / "tectonics" / "earth-4850000000.removed").exists())
        self.assertFalse(built.exists())
        self.assertIn("value: 4.8\n", (self.root / "earth" / "world.yml").read_text())
        first = self.client.delete(snapshots + "/earth-4800000000")
        self.assertEqual((first.status_code, first.json()["error"]["code"]), (422, "SNAPSHOT_REJECTED"))
        self.assertIn("first snapshot cannot be removed", first.json()["error"]["message"])
        self.assertNotIn(str(self.root), first.json()["error"]["message"])

    def test_a_project_outside_the_root_is_never_opened(self):
        (self.root.parent / "earth").mkdir()
        shutil.copy(self.root / "earth" / "earth" / "map.yml", self.root.parent / "earth")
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


class OpenProject(unittest.TestCase):
    def setUp(self):
        quiet_logging(self)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        make_project(self.root)
        (self.root / "sibling").mkdir()
        make_project(self.root / "sibling")
        self.open(self.root / "earth")
        self.client = TestClient(srv.create_app())

    def open(self, directory: Path) -> None:
        patch = mock.patch.object(srv.settings, "project", str(directory))
        patch.start()
        self.addCleanup(patch.stop)

    def test_the_open_project_describes_itself_and_is_the_only_one_listed(self):
        self.assertEqual(
            self.client.get("/v1/project").json(),
            {
                "name": "earth",
                "path": str((self.root / "earth").resolve()),
                "has_world": True,
                "has_map": True,
            },
        )
        self.assertEqual(
            self.client.get("/v1/projects").json(),
            {"projects": [{"name": "earth", "bodies": ["earth", "earth_moon_1"]}]},
        )
        self.assertEqual(self.client.get("/v1/projects/sibling").status_code, 404)

    def test_the_fingerprint_moves_with_a_layer_map_yml_or_world_yml_and_only_then(self):
        project = self.root / "earth"
        path = project / "earth" / "map.png"
        path.write_bytes(b"painted")
        before = srv.projects.fingerprint()
        self.assertEqual(srv.projects.fingerprint(), before)
        layer = "map"
        for touched in (path, sh.services.cartography.manifest_path(project, "earth"), project / "world.yml"):
            stamp = touched.stat()
            os.utime(touched, ns=(stamp.st_atime_ns, stamp.st_mtime_ns + 10**9))
        after = srv.projects.fingerprint()
        self.assertNotEqual(after["bodies"]["earth"]["layers"][layer], before["bodies"]["earth"]["layers"][layer])
        self.assertNotEqual(after["bodies"]["earth"]["map"], before["bodies"]["earth"]["map"])
        self.assertNotEqual(after["world"], before["world"])
        self.assertEqual(after["bodies"]["earth_moon_1"], before["bodies"]["earth_moon_1"])

    def test_the_time_is_empty_until_saved_and_round_trips_through_time_yml(self):
        self.assertEqual(self.client.get("/v1/project/time").json(), {"stars": {}})
        sent = {
            "stars": {
                "sol": {
                    "epoch": {"years": 4000000000, "seconds": 0.0},
                    "moment": {"years": 4600000000, "seconds": 86400.5},
                }
            }
        }
        self.assertEqual(self.client.put("/v1/project/time", json=sent).json(), sent)
        self.assertEqual(self.client.get("/v1/project/time").json(), sent)
        self.assertIn("years: 4600000000", (self.root / "earth" / "time.yml").read_text())

    def test_a_moment_with_a_year_of_seconds_or_more_is_refused(self):
        sent = {"stars": {"sol": {"moment": {"years": 1, "seconds": 31557600}}}}
        self.assertEqual(self.client.put("/v1/project/time", json=sent).status_code, 422)
        self.assertFalse((self.root / "earth" / "time.yml").exists())

    def test_the_world_round_trips_through_world_yml(self):
        opened = self.client.get("/v1/project/world")
        self.assertEqual(opened.status_code, 200)
        world = opened.json()
        world["world"]["name"] = "renamed"
        saved = self.client.put(
            "/v1/project/world", json=world, headers={"If-Match": opened.headers["etag"]}
        )
        self.assertEqual(saved.status_code, 200)
        self.assertEqual(saved.headers["etag"], self.client.get("/v1/project/world").headers["etag"])
        written = (self.root / "earth" / "world.yml").read_text(encoding="utf-8")
        with sh.god.scope():
            loader = sh.services.Worldloader()
            loader.loads(written)
            self.assertEqual(written, loader.dumps())
        self.assertIn("name: renamed", written)

    def test_a_save_needs_the_etag_and_refuses_an_outside_edit(self):
        opened = self.client.get("/v1/project/world")
        world, etag = opened.json(), opened.headers["etag"]
        self.assertEqual(self.client.put("/v1/project/world", json=world).status_code, 428)
        path = self.root / "earth" / "world.yml"
        path.write_text(path.read_text(encoding="utf-8") + "\n", encoding="utf-8")
        refused = self.client.put("/v1/project/world", json=world, headers={"If-Match": etag})
        self.assertEqual(refused.status_code, 412)
        self.assertEqual(refused.json()["error"]["code"], "WORLD_CHANGED")
        self.assertEqual(refused.json()["error"]["details"]["etag"], self.client.get("/v1/project/world").headers["etag"])

    def test_an_unreadable_world_writes_nothing(self):
        opened = self.client.get("/v1/project/world")
        before = (self.root / "earth" / "world.yml").read_bytes()
        world = opened.json()
        world["world"]["entities"][0]["type"] = "Nebula"
        refused = self.client.put(
            "/v1/project/world", json=world, headers={"If-Match": opened.headers["etag"]}
        )
        self.assertEqual(refused.status_code, 422)
        self.assertEqual((self.root / "earth" / "world.yml").read_bytes(), before)

    def test_create_writes_the_seed_world_and_its_maps_into_an_empty_folder_only(self):
        self.open(self.root / "new")
        self.assertEqual(self.client.get("/v1/project").json()["has_world"], False)
        self.assertEqual(self.client.get("/v1/project/world").json()["error"]["code"], "PROJECT_HAS_NO_WORLD")
        self.assertEqual(self.client.post("/v1/project:create", json={"width": 720}).status_code, 201)
        self.assertEqual(
            (self.root / "new" / "world.yml").read_bytes(),
            sh.services.BaseService.default_world_path().read_bytes(),
        )
        self.assertEqual(sh.services.cartography.mapped_bodies(self.root / "new"), ["earth", "earth_moon_1"])
        self.assertEqual(sh.services.cartography.read_manifest(self.root / "new")["bodies"]["earth"]["width"], 720)
        refused = self.client.post("/v1/project:create")
        self.assertEqual((refused.status_code, refused.json()["error"]["code"]), (409, "PROJECT_NOT_EMPTY"))

    def test_create_with_names_renames_the_seed_and_maps_the_new_ids(self):
        self.open(self.root / "Mesosania")
        names = {"galaxy": "Weltenrad", "star": "Šamaš", "planet": "Ea Prime", "moon": "Luna"}
        created = self.client.post("/v1/project:create", json={"width": 720, "names": names})
        self.assertEqual(created.status_code, 201)
        world = yaml.safe_load((self.root / "Mesosania" / "world.yml").read_text(encoding="utf-8"))["world"]
        entities = {entity["id"]: entity for entity in world["entities"]}
        self.assertEqual(world["name"], "Mesosania")
        self.assertEqual(
            sorted(entities),
            sorted(["weltenrad", "samas", "ea_prime", "luna", "samas_stable_habitable_orbit", "ea_prime_stable_orbit_1",
                    "ea_prime_atmosphere", "ea_prime_biosphere", "ea_prime_magnetosphere", "ea_prime_tectonics"]),
        )
        self.assertEqual([entities[i]["name"] for i in ("weltenrad", "samas", "ea_prime", "luna")], list(names.values()))
        self.assertEqual((entities["samas"]["parent_galaxy"], entities["ea_prime"]["parent_star"], entities["luna"]["parent_planet"]), ("weltenrad", "samas", "ea_prime"))
        self.assertEqual(entities["ea_prime_atmosphere"]["parent_moon_or_planet"], "ea_prime")
        self.assertEqual(sh.services.cartography.mapped_bodies(self.root / "Mesosania"), ["ea_prime", "luna"])
        self.assertTrue((self.root / "Mesosania" / "ATTRIBUTION.md").is_file())

    def test_create_refuses_names_without_letters_or_with_one_id(self):
        self.open(self.root / "clash")
        for names, words in (
            ({"galaxy": "Milky Way", "star": "Sol", "planet": "Moon", "moon": "moon"}, "same id: moon"),
            ({"galaxy": "Milky Way", "star": " ", "planet": "Earth", "moon": "Moon"}, "the star needs a name"),
        ):
            refused = self.client.post("/v1/project:create", json={"width": 720, "names": names})
            self.assertEqual((refused.status_code, refused.json()["error"]["code"]), (422, "NAMES_REJECTED"))
            self.assertIn(words, refused.json()["error"]["message"])
        self.assertFalse((self.root / "clash").exists())

    def test_create_without_a_width_writes_only_the_world(self):
        self.open(self.root / "plain")
        self.assertEqual(self.client.post("/v1/project:create").status_code, 201)
        self.assertEqual(sorted(p.name for p in (self.root / "plain").iterdir()), ["world.yml"])

    def test_maps_start_on_a_project_that_has_only_its_world(self):
        self.open(self.root / "bare")
        (self.root / "bare").mkdir()
        sh.services.BaseService.new_world(self.root / "bare" / "world.yml")
        started = self.client.post("/v1/project/maps", json={"width": 720})
        self.assertEqual((started.status_code, started.json()["bodies"]), (200, ["earth", "earth_moon_1"]))

    def test_without_an_open_project_the_routes_are_503(self):
        with mock.patch.object(srv.settings, "project", None):
            for response in (
                self.client.get("/v1/project"),
                self.client.get("/v1/project/world"),
                self.client.post("/v1/project:create"),
            ):
                self.assertEqual((response.status_code, response.json()["error"]["code"]), (503, "PROJECT_NOT_OPEN"))
