import json
import shutil
import sqlite3
import tempfile
import unittest
from pathlib import Path

import shamash as sh
from tests.test_areas import init_project
from tests.worlds import computed, quiet_logging

gpkg = sh.services.tectonics.gpkg
cartography = sh.services.cartography
QGIS_PLATES = Path(__file__).parent / "data" / "plates.gpkg"
SPHERE = (
    'GEOGCRS["Test - Sphere / Ocentric",DATUM["Test - Sphere",ELLIPSOID["Test - Sphere",'
    '1000000,0,LENGTHUNIT["metre",1]]],PRIMEM["Reference Meridian",0,ANGLEUNIT["degree",'
    '0.0174532925199433]],CS[ellipsoidal,2],AXIS["latitude",north,ORDER[1],ANGLEUNIT['
    '"degree",0.0174532925199433]],AXIS["longitude",east,ORDER[2],ANGLEUNIT["degree",'
    "0.0174532925199433]]]"
)
SQUARE = [[[10.0, 10.0], [20.0, 10.0], [20.0, 20.0], [10.0, 20.0], [10.0, 10.0]]]
BESIDE = [[[30.0, 10.0], [40.0, 10.0], [40.0, 20.0], [30.0, 20.0], [30.0, 10.0]]]
HOLED = SQUARE + [
    [[12.0, 12.0], [12.0, 14.0], [14.0, 14.0], [14.0, 12.0], [12.0, 12.0]]
]
GEOMETRIES = {
    "POINT": {"type": "Point", "coordinates": [12.5, -33.25]},
    "LINESTRING": {"type": "LineString", "coordinates": [[170.0, 0.0], [-170.0, 5.0]]},
    "POLYGON": {"type": "Polygon", "coordinates": HOLED},
    "MULTIPOINT": {"type": "MultiPoint", "coordinates": [[1.0, 2.0], [3.0, 4.0]]},
    "MULTILINESTRING": {
        "type": "MultiLineString",
        "coordinates": [[[0.0, 0.0], [1.0, 1.0]], [[2.0, 2.0], [3.0, 3.0]]],
    },
    "MULTIPOLYGON": {"type": "MultiPolygon", "coordinates": [BESIDE, HOLED]},
}


class Writing(unittest.TestCase):
    def setUp(self):
        quiet_logging(self)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory = Path(tmp.name)

    def created(self, geometry_type: str) -> Path:
        path = self.directory / "{}.gpkg".format(geometry_type.lower())
        gpkg.create(path, (("layer", geometry_type, (("name", "TEXT"),)),), SPHERE)
        return path

    def test_every_geometry_type_reads_back_as_written(self):
        for geometry_type, geometry in GEOMETRIES.items():
            with self.subTest(geometry_type):
                path = self.created(geometry_type)
                fid = gpkg.insert(path, "layer", geometry, {"name": "x"})
                self.assertEqual(
                    gpkg.read_layer(path, "layer"),
                    [{"fid": fid, "geometry": geometry, "properties": {"name": "x"}}],
                )

    def test_a_created_file_is_a_geopackage_in_the_bodys_crs(self):
        path = self.created("POINT")
        connection = sqlite3.connect(path)
        self.addCleanup(connection.close)
        self.assertEqual(
            connection.execute("PRAGMA application_id").fetchone()[0], 0x47504B47
        )
        self.assertEqual(
            connection.execute(
                "SELECT srs_name, definition FROM gpkg_spatial_ref_sys "
                "JOIN gpkg_geometry_columns USING (srs_id) WHERE table_name = 'layer'"
            ).fetchone(),
            ("Test - Sphere / Ocentric", SPHERE),
        )

    def test_update_and_delete_touch_only_their_fid(self):
        path = self.created("MULTIPOLYGON")
        square = GEOMETRIES["MULTIPOLYGON"]
        first, second, third = (
            gpkg.insert(path, "layer", square, {"name": str(n)}) for n in range(3)
        )
        moved = {"type": "MultiPolygon", "coordinates": [SQUARE]}
        gpkg.update(path, "layer", second, moved, {"name": "moved"})
        gpkg.delete(path, "layer", first)
        self.assertEqual(
            [
                (f["fid"], f["properties"]["name"], f["geometry"])
                for f in gpkg.read_layer(path, "layer")
            ],
            [(second, "moved", moved), (third, "2", square)],
        )

    def test_a_fid_that_is_not_there_is_refused(self):
        path = self.created("POINT")
        for write in (
            lambda: gpkg.update(path, "layer", 7, GEOMETRIES["POINT"], {}),
            lambda: gpkg.delete(path, "layer", 7),
        ):
            with self.assertRaisesRegex(sh.core.exceptions.MapProjectError, "no fid 7"):
                write()

    def test_a_geometry_of_another_type_or_an_unknown_column_is_refused(self):
        path = self.created("MULTIPOLYGON")
        with self.assertRaisesRegex(sh.core.exceptions.MapProjectError, "not Polygon"):
            gpkg.insert(path, "layer", GEOMETRIES["POLYGON"], {})
        for column in ("fid", "geom", "population"):
            with (
                self.subTest(column),
                self.assertRaisesRegex(
                    sh.core.exceptions.MapProjectError, repr(column)
                ),
            ):
                gpkg.insert(path, "layer", GEOMETRIES["MULTIPOLYGON"], {column: 1})
        self.assertEqual(gpkg.read_layer(path, "layer"), [])

    def test_an_existing_file_is_never_recreated(self):
        path = self.created("POINT")
        gpkg.insert(path, "layer", GEOMETRIES["POINT"], {})
        with self.assertRaisesRegex(sh.core.exceptions.MapProjectError, "exists"):
            self.created("POINT")
        self.assertEqual(len(gpkg.read_layer(path, "layer")), 1)


class QgisFiles(unittest.TestCase):
    def setUp(self):
        quiet_logging(self)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "plates.gpkg"
        shutil.copy(QGIS_PLATES, self.path)

    def rtree(self, fid: int) -> tuple:
        connection = sqlite3.connect(self.path)
        try:
            return connection.execute(
                "SELECT minx, maxx, miny, maxy FROM rtree_plates_geom WHERE id = ?",
                (fid,),
            ).fetchone()
        finally:
            connection.close()

    def test_the_spatial_index_follows_every_write(self):
        square = {"type": "MultiPolygon", "coordinates": [SQUARE]}
        fid = gpkg.insert(self.path, "plates", square, {"plate_id": 900})
        self.assertEqual(self.rtree(fid), (10.0, 20.0, 10.0, 20.0))
        wider = {
            "type": "MultiPolygon",
            "coordinates": [[[[-5.0, -6.0], [30.0, -6.0], [30.0, 25.0], [-5.0, -6.0]]]],
        }
        gpkg.update(self.path, "plates", fid, wider, {})
        self.assertEqual(self.rtree(fid), (-5.0, 30.0, -6.0, 25.0))
        gpkg.delete(self.path, "plates", fid)
        self.assertIsNone(self.rtree(fid))

    def test_attribute_writes_still_refuse_to_touch_geometry(self):
        connection = sqlite3.connect(self.path)
        connection.create_function("ST_IsEmpty", 1, gpkg._geometry_untouched)
        self.addCleanup(connection.close)
        with self.assertRaises(sqlite3.OperationalError):
            connection.execute("UPDATE plates SET geom = geom")
        fid = gpkg.read_layer(self.path, "plates")[0]["fid"]
        gpkg.write_values(self.path, "plates", {fid: {"speed": 12.0}})
        self.assertEqual(
            gpkg.read_layer(self.path, "plates")[0]["properties"]["speed"], 12.0
        )


class Registry(unittest.TestCase):
    def setUp(self):
        quiet_logging(self)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory = Path(tmp.name) / "earth"
        init_project(self.directory)
        self.entry = cartography.read_manifest(self.directory)["bodies"]["earth"]

    def layers(self) -> dict:
        with computed():
            return {
                layer.name: layer
                for layer in cartography.map_layers(self.directory, "earth", self.entry)
            }

    def test_the_four_drawings_are_editable_even_before_they_exist(self):
        layers = self.layers()
        editable = {name for name, layer in layers.items() if layer.editable}
        self.assertEqual(
            editable,
            {"areas", "continents", "plates", "plate-continents", "fixed-cities"},
        )
        self.assertEqual(
            layers["areas"].path, sh.services.areas.areas_path(self.directory, "earth")
        )
        self.assertEqual(layers["fixed-cities"].table, "cities")

    def test_generated_layers_are_listed_once_they_exist(self):
        self.assertNotIn("map", self.layers())
        (self.directory / "earth" / "map.png").write_bytes(b"")
        layer = self.layers()["map"]
        self.assertEqual((layer.kind, layer.editable), ("raster", False))

    def test_plates_are_drawn_in_temp_once_it_exists(self):
        for folder in ("earth-4800000000", "temp"):
            (self.directory / "earth" / "tectonics" / folder).mkdir(parents=True)
        layers = self.layers()
        self.assertEqual(layers["plates"].path.parent.name, "temp")
        self.assertEqual(layers["plates"].path, layers["plate-continents"].path)

    def test_a_generated_seed_becomes_the_editable_plates(self):
        seed = self.directory / "earth" / "tectonics" / "temp" / "seed"
        seed.mkdir(parents=True)
        plate = {
            "type": "Feature",
            "geometry": {"type": "Polygon", "coordinates": SQUARE},
            "properties": {
                "PLATEID1": 101,
                "NAME": "Square",
                "speed": 20.0,
                "direction": 90.0,
                "spin": 0.0,
            },
        }
        for name, features in (("plates", [plate]), ("continents", [])):
            (seed / (name + ".geojson")).write_text(
                json.dumps({"type": "FeatureCollection", "features": features}),
                encoding="utf-8",
            )
        layer = self.layers()["plates"]
        self.assertEqual(
            cartography.read_features(layer)[0]["properties"]["plate_id"], 101
        )
        cartography.create_file(layer, SPHERE)
        (written,) = gpkg.read_layer(layer.path, "plates")
        self.assertEqual(
            written["geometry"], {"type": "MultiPolygon", "coordinates": [SQUARE]}
        )
        self.assertEqual(
            written["properties"],
            {
                "plate_id": 101,
                "name": "Square",
                "direction": 90.0,
                "speed": 20.0,
                "spin": 0.0,
            },
        )
        self.assertEqual(gpkg.read_layer(layer.path, "continents"), [])


if __name__ == "__main__":
    unittest.main()
