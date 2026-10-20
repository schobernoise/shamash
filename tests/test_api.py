import unittest
from unittest import mock

import yaml
from fastapi.testclient import TestClient

import shamash as sh
import shamash_server as srv
from tests.worlds import computed, quiet_logging

SEED_YAML = sh.services.BaseService.default_world_path().read_bytes()


def cli_output(fmt: str) -> str:
    with computed() as loader:
        return loader.dumps(fmt=fmt)


class ByteIdentityWithTheCli(unittest.TestCase):
    def setUp(self):
        quiet_logging(self)
        self.client = TestClient(srv.create_app())

    def test_default_world_matches_the_cli(self):
        for fmt, accept in (("yaml", "application/yaml"), ("json", "application/json")):
            with self.subTest(format=fmt):
                response = self.client.get(
                    "/v1/world/default", headers={"Accept": accept}
                )
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.text, cli_output(fmt))

    def test_compute_returns_what_the_cli_prints(self):
        response = self.client.post(
            "/v1/world:compute",
            content=SEED_YAML,
            headers={"Content-Type": "application/yaml", "Accept": "application/yaml"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.text, cli_output("yaml"))

    def test_a_json_response_recomputes_to_itself(self):
        first = self.client.get("/v1/world/default").text
        again = self.client.post(
            "/v1/world:compute",
            content=first.encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        self.assertEqual(again.text, first)

    def test_an_unmatchable_accept_falls_back_to_json(self):
        response = self.client.get(
            "/v1/world/default", headers={"Accept": "text/plain"}
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.text, cli_output("json"))


class StatusMapping(unittest.TestCase):
    def setUp(self):
        quiet_logging(self)
        self.client = TestClient(srv.create_app())

    def post(self, body, content_type="application/yaml"):
        return self.client.post(
            "/v1/world:compute",
            content=body.encode("utf-8") if isinstance(body, str) else body,
            headers={"Content-Type": content_type},
        )

    def test_an_undecodable_content_type_is_415(self):
        response = self.post("whatever", content_type="text/plain")
        self.assertEqual(response.status_code, 415)
        self.assertEqual(response.json()["error"]["code"], "UNSUPPORTED_MEDIA_TYPE")

    def test_complaints_about_the_submitted_world_are_422(self):
        cases = {
            "MALFORMED_WORLD": "world: {}\n",
            "UNKNOWN_ENTITY_TYPE": "world:\n  entities:\n  - {type: Dragon, id: d}\n",
            "MISSING_REQUIRED_FIELD": "world:\n  entities:\n  - {type: Star, id: s}\n",
            "INVALID_UNIT": (
                "world:\n  entities:\n  - {type: Star, id: s, current_age: 1, "
                "mass: {value: 1, unit: km}}\n"
            ),
        }
        for code, body in cases.items():
            with self.subTest(code=code):
                response = self.post(body)
                self.assertEqual(response.status_code, 422)
                self.assertEqual(response.json()["error"]["code"], code)

    def test_a_dangling_orbit_parent_is_422_not_500(self):
        body = (
            "world:\n  entities:\n  - {type: Orbit, id: o, semi_major_axis: 1.0, "
            "eccentricity: 0.0, inclination: 0.0, longitude_of_periapsis: 0.0, "
            "parent_celestial_object: nope}\n"
        )
        response = self.post(body)
        self.assertEqual(response.status_code, 422)
        self.assertEqual(response.json()["error"]["code"], "ENTITY_DOES_NOT_EXIST")

    def test_the_error_body_reports_category_and_status_separately(self):
        error = self.post("world: {}\n").json()["error"]
        self.assertEqual(error["status"], 422)
        self.assertEqual(error["category"] // 1000, 2)
        self.assertNotIn("status_code", error)


class OrbitCollision(unittest.TestCase):
    def setUp(self):
        quiet_logging(self)
        self.client = TestClient(srv.create_app())

    def create_orbit(self, **params):
        return self.client.post(
            "/v1/world:create-orbit",
            content=SEED_YAML,
            headers={"Content-Type": "application/yaml"},
            params={
                "parent_id": "sol",
                "orbit_id": "new_orbit",
                "semi_major_axis": 2e11,
                **params,
            },
        )

    def test_omitting_a_strategy_probes_for_a_collision(self):
        response = self.create_orbit()
        self.assertEqual(response.status_code, 422)
        error = response.json()["error"]
        self.assertEqual(error["code"], "ORBIT_COLLISION")
        self.assertEqual(
            error["details"]["existing_orbit_ids"], ["solar_stable_habitable_orbit"]
        )

    def test_the_menu_depends_on_how_many_orbits_exist(self):
        options = self.create_orbit().json()["error"]["details"]["questions"][0][
            "options"
        ]
        self.assertEqual(sorted(options), ["add", "reuse_first"])

    def test_a_strategy_creates_the_orbit(self):
        response = self.create_orbit(strategy="add")
        self.assertEqual(response.status_code, 200)
        self.assertIn("new_orbit", response.text)


class Failures(unittest.TestCase):
    def setUp(self):
        quiet_logging(self)

    def test_a_500_still_carries_its_cors_header(self):
        client = TestClient(srv.create_app(), raise_server_exceptions=False)
        with mock.patch.object(
            sh.services.Worldloader, "to_dict", side_effect=RuntimeError("boom")
        ):
            response = client.get(
                "/v1/world/default", headers={"Origin": "http://localhost:5173"}
            )
        self.assertEqual(response.status_code, 500)
        self.assertEqual(
            response.headers.get("access-control-allow-origin"),
            "http://localhost:5173",
        )

    def test_an_unexpected_error_says_nothing_about_itself(self):
        client = TestClient(srv.create_app(), raise_server_exceptions=False)
        with mock.patch.object(
            sh.services.Worldloader, "to_dict", side_effect=RuntimeError("secret path")
        ):
            body = client.get("/v1/world/default").json()
        self.assertNotIn("secret path", str(body))
        self.assertEqual(body["error"]["code"], "INTERNAL_ERROR")


class Schema(unittest.TestCase):
    def setUp(self):
        quiet_logging(self)
        self.client = TestClient(srv.create_app())

    def test_healthz_does_no_work(self):
        response = self.client.get("/healthz")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "ok")

    def test_the_schema_describes_every_entity_type(self):
        entities = self.client.get("/v1/schema/entities").json()["entities"]
        self.assertEqual(sorted(entities), sorted(sh.models.ENTITY_TYPES))

    def test_every_described_property_is_served(self):
        entities = self.client.get("/v1/schema/entities").json()["entities"]
        unserved = [
            path
            for type_name, schema in entities.items()
            for entry in schema["fields"] + schema["computed"]
            if entry.get("description")
            for path in [
                "/v1/docs/properties/{}/{}.md".format(type_name, entry["name"])
            ]
            if self.client.get(path).status_code != 200
        ]
        self.assertEqual(unserved, [])

    def test_a_missing_doc_page_is_a_404_in_the_error_shape(self):
        response = self.client.get("/v1/docs/properties/Star/no_such_thing.md")
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json()["error"]["status"], 404)


def core_crs(entity_id: str, projection: str = "geographic") -> str:
    with computed():
        return sh.services.CartographyService().crs(entity_id, projection)


class Crs(unittest.TestCase):
    def setUp(self):
        quiet_logging(self)
        self.client = TestClient(srv.create_app())

    def post(self, accept="application/json", **params):
        return self.client.post(
            "/v1/world:crs",
            params=params,
            content=SEED_YAML,
            headers={"Content-Type": "application/yaml", "Accept": accept},
        )

    def test_the_envelope_carries_what_core_generates(self):
        response = self.post(entity_id="earth_moon_1", projection="mollweide")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json(),
            {
                "entity_id": "earth_moon_1",
                "projection": "mollweide",
                "central_meridian": 0.0,
                "wkt": core_crs("earth_moon_1", "mollweide"),
            },
        )

    def test_text_plain_is_the_bare_wkt_the_cli_prints(self):
        response = self.post(accept="text/plain", entity_id="earth")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.headers["content-type"].startswith("text/plain"))
        self.assertEqual(response.text, core_crs("earth") + "\n")

    def test_yaml_is_offered_like_everywhere_else(self):
        response = self.post(accept="application/yaml", entity_id="earth")
        self.assertEqual(yaml.safe_load(response.text)["wkt"], core_crs("earth"))

    def test_caller_mistakes_are_422_with_their_code(self):
        cases = {
            "a body with no radius": ({"entity_id": "earth_atmosphere"}, "NO_SURFACE"),
            "a polar projection with a central meridian": (
                {
                    "entity_id": "earth",
                    "projection": "north-polar",
                    "central_meridian": 45,
                },
                "INVALID_PROJECTION",
            ),
            "an unknown projection": (
                {"entity_id": "earth", "projection": "winkel-tripel"},
                "INVALID_PROJECTION",
            ),
            "an id not in the world": (
                {"entity_id": "vulcan"},
                "ENTITY_DOES_NOT_EXIST",
            ),
        }
        for case, (params, code) in cases.items():
            with self.subTest(case=case):
                response = self.post(**params)
                self.assertEqual(response.status_code, 422)
                self.assertEqual(response.json()["error"]["code"], code)

    def test_an_error_stays_structured_when_text_was_asked_for(self):
        response = self.post(accept="text/plain", entity_id="earth_atmosphere")
        self.assertEqual(response.status_code, 422)
        self.assertEqual(response.json()["error"]["code"], "NO_SURFACE")

    def test_openapi_lists_the_projections_core_offers(self):
        spec = self.client.get("/openapi.json").json()
        parameters = spec["paths"]["/v1/world:crs"]["post"]["parameters"]
        projection = next(p for p in parameters if p["name"] == "projection")
        self.assertEqual(
            projection["schema"]["enum"], list(sh.services.cartography.PROJECTIONS)
        )
