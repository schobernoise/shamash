import math
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import yaml
from fastapi.testclient import TestClient

import shamash as sh
import shamash.services.cartography.samples as samples
import shamash_server as srv
from tests.worlds import computed, quiet_logging, seed_world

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

    def test_an_unexpected_error_says_nothing_about_itself(self):
        client = TestClient(srv.create_app(), raise_server_exceptions=False)
        with mock.patch.object(
            sh.services.Worldloader, "to_dict", side_effect=RuntimeError("secret path")
        ):
            body = client.get("/v1/world/default").json()
        self.assertNotIn("secret path", str(body))
        self.assertEqual(body["error"]["code"], "INTERNAL_ERROR")


class WebApp(unittest.TestCase):
    def setUp(self):
        quiet_logging(self)
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        (root / "docs").mkdir()
        (root / "index.html").write_text("<html></html>")
        (root / "main-abc.js").write_text("")
        self.enterContext(mock.patch.object(srv.settings, "web_root", str(root)))
        self.client = TestClient(srv.create_app())

    def test_the_page_is_revalidated_and_its_bundles_are_not(self):
        for path in ("/", "/sigma/earth/foundation", "/index.html"):
            self.assertEqual(self.client.get(path).headers.get("cache-control"), "no-cache", path)
        self.assertIsNone(self.client.get("/main-abc.js").headers.get("cache-control"))


class Schema(unittest.TestCase):
    def setUp(self):
        quiet_logging(self)
        self.client = TestClient(srv.create_app())

    def test_healthz_does_no_work(self):
        response = self.client.get("/healthz")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "ok")
        self.assertLessEqual({"core", "orogen", "naturedynamics"}, set(response.json()))

    def test_attribution_is_cores_sample_credits(self):
        response = self.client.get("/v1/about/attribution")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.text, samples.ATTRIBUTION.read_text(encoding="utf-8"))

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


class CreateAndDelete(unittest.TestCase):
    MARS = [
        "mass=0.107:MEarth",
        "density=3934",
        "albedo_bond=0.25",
        "greenhouse_effect=0.9",
        "height_observer=1.8",
        "rotation_period=24.6:h",
        "subsolar_longitude=0",
    ]

    def setUp(self):
        quiet_logging(self)
        self.client = TestClient(srv.create_app())

    def post(self, route, **params):
        return self.client.post(
            route,
            content=SEED_YAML,
            headers={"Content-Type": "application/yaml"},
            params=params,
        )

    def entities(self, response):
        self.assertEqual(response.status_code, 200, response.text)
        return {e["id"]: e for e in response.json()["world"]["entities"]}

    def test_the_local_group_puts_sol_in_the_milky_way(self):
        world = self.entities(self.post("/v1/world:local-group"))
        galaxies = [e for e in world.values() if e["type"] == "Galaxy"]
        self.assertEqual(len(galaxies), 7)
        self.assertEqual(world["sol"]["parent_galaxy"], "milky_way")
        self.assertEqual(world["m31"]["distance_from_home"]["unit"], "kpc")
        self.assertIn("x", world["m31"]["_spans"])
        self.assertEqual(world["sol"]["galactic_year"]["unit"], "Myr")

    def test_a_star_created_on_a_galaxy_is_a_second_solar_system(self):
        grouped = self.post("/v1/world:local-group").json()
        response = self.client.post(
            "/v1/world:create",
            json={"world": grouped["world"]},
            params={
                "type": "Star",
                "parent": "milky_way",
                "id": "b",
                "set": ["mass=0.8:MSol", "current_age=3:Gyr"],
            },
        )
        world = self.entities(response)
        self.assertEqual(world["b"]["parent_galaxy"], "milky_way")
        self.assertEqual(world["milky_way"]["solar_systems"], ["sol", "b"])
        self.assertNotIn("galactic_year", world["b"])

    def test_a_planet_is_created_as_the_cli_would(self):
        created = self.entities(
            self.post(
                "/v1/world:create",
                type="Planet",
                parent="sol",
                id="mars",
                set=self.MARS,
                answer=["semi_major_axis=1.52:ASol", "strategy=add"],
            )
        )
        mars = created["mars"]
        orbit = created[mars["parent_orbit"]]
        self.assertEqual(orbit["semi_major_axis"], {"value": 1.52, "unit": "ASol"})
        self.assertIn("surface_temperature", mars)
        self.assertEqual(orbit["_spans"]["semi_major_axis"]["high"], 7500.0)

    def test_each_unanswered_question_is_a_422_naming_it(self):
        for answers, question in (
            ([], "semi_major_axis"),
            (["semi_major_axis=1.52:ASol"], "strategy"),
        ):
            with self.subTest(question=question):
                response = self.post(
                    "/v1/world:create",
                    type="Planet",
                    parent="sol",
                    set=self.MARS,
                    answer=answers,
                )
                self.assertEqual(response.status_code, 422)
                error = response.json()["error"]
                self.assertEqual(error["code"], "ADDITIONAL_INPUT_REQUIRED")
                self.assertEqual(error["details"]["questions"][0]["name"], question)

    def test_a_pair_without_an_equals_sign_is_422(self):
        response = self.post(
            "/v1/world:create", type="Planet", parent="sol", set=["bad"]
        )
        self.assertEqual(response.status_code, 422)

    def test_deleting_what_has_dependents_needs_cascade(self):
        refused = self.post("/v1/world:delete", id="earth")
        self.assertEqual(refused.status_code, 422)
        self.assertEqual(refused.json()["error"]["code"], "ENTITY_HAS_DEPENDENTS")
        self.assertEqual(
            sorted(
                self.entities(self.post("/v1/world:delete", id="earth", cascade=True))
            ),
            ["sol", "solar_stable_habitable_orbit"],
        )
        self.assertNotIn(
            "earth_moon_1",
            self.entities(self.post("/v1/world:delete", id="earth_moon_1")),
        )


class MainSequence(unittest.TestCase):
    def test_the_main_sequence_runs_through_sol(self):
        quiet_logging(self)
        data = TestClient(srv.create_app()).get("/v1/schema/main-sequence").json()
        samples = data["samples"]
        self.assertEqual(len(samples), 200)
        self.assertAlmostEqual(samples[0]["mass"], 0.075)
        self.assertAlmostEqual(samples[-1]["mass"], 150.0)
        nearest = min(samples, key=lambda s: abs(s["mass"] - 1))
        self.assertAlmostEqual(nearest["temperature"], 5771, delta=50)
        self.assertTrue(nearest["supports_life"])
        self.assertEqual(data["references"][0]["name"], "Sun")


class Lens(unittest.TestCase):
    def setUp(self):
        quiet_logging(self)
        self.client = TestClient(srv.create_app())

    def lens(self, entity_id: str, lens: str):
        return self.client.post(
            "/v1/world:lens",
            params={"entity_id": entity_id, "lens": lens},
            json=seed_world(),
        )

    def test_seasons_and_plant_colour_come_as_arrays(self):
        seasons = self.lens("earth", "seasons").json()
        self.assertEqual(len(seasons["insolation"]), seasons["steps"])
        self.assertEqual(len(seasons["insolation"][0]), len(seasons["latitudes"]))
        self.assertTrue(
            all(math.isfinite(v) for row in seasons["insolation"] for v in row)
        )
        biosphere = next(
            e["id"]
            for e in seed_world()["world"]["entities"]
            if e["type"] == "Biosphere"
        )
        colour = self.lens(biosphere, "plant-colour").json()
        self.assertEqual(len(colour["wavelengths_nm"]), len(colour["leaf_reflectance"]))

    def test_an_unknown_lens_or_the_wrong_entity_is_422(self):
        for entity_id, lens in (
            ("earth", "weather"),
            ("sol", "seasons"),
            ("earth", "plant-colour"),
        ):
            with self.subTest(entity_id=entity_id, lens=lens):
                refused = self.lens(entity_id, lens)
                self.assertEqual(
                    (refused.status_code, refused.json()["error"]["code"]),
                    (422, "INVALID_LENS"),
                )
        self.assertEqual(self.lens("nobody", "seasons").status_code, 422)
