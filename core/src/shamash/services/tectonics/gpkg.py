from __future__ import annotations

import re
import sqlite3
import struct
from contextlib import contextmanager
from pathlib import Path

import orogen.tiling

import shamash as sh

ENVELOPE_BYTES = {0: 0, 1: 32, 2: 48, 3: 48, 4: 64}

GPKG_APPLICATION_ID = 0x47504B47
GPKG_VERSION = 10400
BODY_SRS_ID = 100000
WGS84_WKT = (
    'GEOGCS["WGS 84",DATUM["WGS_1984",SPHEROID["WGS 84",6378137,298.257223563,'
    'AUTHORITY["EPSG","7030"]],AUTHORITY["EPSG","6326"]],PRIMEM["Greenwich",0,'
    'AUTHORITY["EPSG","8901"]],UNIT["degree",0.0174532925199433,'
    'AUTHORITY["EPSG","9122"]],AXIS["Latitude",NORTH],AXIS["Longitude",EAST],'
    'AUTHORITY["EPSG","4326"]]'
)
REQUIRED_SRS = (
    (
        "Undefined Cartesian SRS",
        -1,
        "NONE",
        -1,
        "undefined",
        "undefined Cartesian coordinate reference system",
    ),
    (
        "Undefined geographic SRS",
        0,
        "NONE",
        0,
        "undefined",
        "undefined geographic coordinate reference system",
    ),
    (
        "WGS 84 geodetic",
        4326,
        "EPSG",
        4326,
        WGS84_WKT,
        "longitude/latitude coordinates in decimal degrees on the WGS 84 spheroid",
    ),
)
SCHEMA = (
    "CREATE TABLE gpkg_spatial_ref_sys (srs_name TEXT NOT NULL, srs_id INTEGER NOT NULL "
    "PRIMARY KEY, organization TEXT NOT NULL, organization_coordsys_id INTEGER NOT NULL, "
    "definition TEXT NOT NULL, description TEXT)",
    "CREATE TABLE gpkg_contents (table_name TEXT NOT NULL PRIMARY KEY, data_type TEXT "
    "NOT NULL, identifier TEXT UNIQUE, description TEXT DEFAULT '', last_change DATETIME "
    "NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')), min_x DOUBLE, min_y DOUBLE, "
    "max_x DOUBLE, max_y DOUBLE, srs_id INTEGER, CONSTRAINT fk_gc_r_srs_id FOREIGN KEY "
    "(srs_id) REFERENCES gpkg_spatial_ref_sys(srs_id))",
    "CREATE TABLE gpkg_geometry_columns (table_name TEXT NOT NULL, column_name TEXT NOT "
    "NULL, geometry_type_name TEXT NOT NULL, srs_id INTEGER NOT NULL, z TINYINT NOT NULL, "
    "m TINYINT NOT NULL, CONSTRAINT pk_geom_cols PRIMARY KEY (table_name, column_name), "
    "CONSTRAINT uk_gc_table_name UNIQUE (table_name), CONSTRAINT fk_gc_tn FOREIGN KEY "
    "(table_name) REFERENCES gpkg_contents(table_name), CONSTRAINT fk_gc_srs FOREIGN KEY "
    "(srs_id) REFERENCES gpkg_spatial_ref_sys (srs_id))",
)

RTREE_FUNCTIONS = ("ST_IsEmpty", "ST_MinX", "ST_MaxX", "ST_MinY", "ST_MaxY")

WKB_TYPES = {
    1: "Point",
    2: "LineString",
    3: "Polygon",
    4: "MultiPoint",
    5: "MultiLineString",
    6: "MultiPolygon",
}
WKB_CODES = {kind: code for code, kind in WKB_TYPES.items()}

POLYGONS = ("Polygon", "MultiPolygon")
POINTS = ("Point", "MultiPoint")
LINES = ("LineString", "MultiLineString")
KIND_NAMES = {POLYGONS: "polygons", POINTS: "points", LINES: "lines"}
LAYER_KINDS = {
    "plates": POLYGONS,
    "continents": POLYGONS,
    "areas": POLYGONS,
    "aoi": POLYGONS,
    "cities": POINTS,
    "motion": LINES,
}
GEOGRAPHIC_WKT = ("GEOGCS[", "GEOGCRS[", "GEOGRAPHICCRS[")
PROJECTED_WKT = ("PROJCS[", "PROJCRS[", "PROJECTEDCRS[")
DRAWINGS_CRS = "drawings must be in longitude/latitude: the body's CRS or EPSG:4326"


def read_layer(path: Path, layer: str) -> list:
    features = read_unrepaired(path, layer)
    _require_valid(path, layer, [f for f in features if f["geometry"] is not None])
    return features


def read_unrepaired(path: Path, layer: str) -> list:
    if not path.is_file():
        raise sh.core.exceptions.MapProjectError(str(path), "missing")
    connection = sqlite3.connect("file:{}?mode=ro".format(path.as_posix()), uri=True)
    try:
        row = connection.execute(
            "SELECT g.column_name, s.srs_name, s.definition "
            "FROM gpkg_geometry_columns g LEFT JOIN gpkg_spatial_ref_sys s "
            "ON s.srs_id = g.srs_id WHERE g.table_name = ?",
            (layer,),
        ).fetchone()
        if row is None:
            held = connection.execute(
                "SELECT table_name FROM gpkg_geometry_columns ORDER BY table_name"
            ).fetchall()
            raise sh.core.exceptions.MapProjectError(
                str(path),
                "no layer {!r}; it holds {}".format(
                    layer, ", ".join(repr(name) for (name,) in held) or "no layers"
                ),
            )
        geometry_column, srs_name, definition = row
        _require_lon_lat(path, layer, srs_name, definition)
        info = connection.execute(f'PRAGMA table_info("{layer}")').fetchall()
        columns = [c[1] for c in info]
        key = next((c[1] for c in info if c[5]), columns[0])
        features = []
        for values in connection.execute(f'SELECT * FROM "{layer}" ORDER BY "{key}"'):
            record = dict(zip(columns, values))
            blob = record.pop(geometry_column)
            features.append(
                {
                    "fid": record.pop(key),
                    "geometry": None if blob is None else geometry(blob),
                    "properties": record,
                }
            )
    except sqlite3.DatabaseError as error:
        raise sh.core.exceptions.MapProjectError(
            str(path), "not a GeoPackage ({})".format(error)
        ) from error
    finally:
        connection.close()
    require_drawable(path, layer, [f for f in features if f["geometry"] is not None])
    return features


def require_drawable(path: Path, layer: str, drawn: list) -> None:
    if layer in LAYER_KINDS:
        _require_kind(path, layer, drawn)
    _require_range(path, layer, drawn)


def layers(path: Path) -> list:
    if not path.is_file():
        raise sh.core.exceptions.MapProjectError(str(path), "missing")
    connection = sqlite3.connect("file:{}?mode=ro".format(path.as_posix()), uri=True)
    try:
        found = []
        for name, kind, column in connection.execute(
            "SELECT table_name, geometry_type_name, column_name "
            "FROM gpkg_geometry_columns ORDER BY table_name"
        ):
            info = connection.execute(f'PRAGMA table_info("{name}")').fetchall()
            (count,) = connection.execute(f'SELECT COUNT(*) FROM "{name}"').fetchone()
            fields = [c[1] for c in info if not c[5] and c[1] != column]
            found.append({"name": name, "kind": kind, "fields": fields, "count": count})
        return found
    except sqlite3.DatabaseError as error:
        raise sh.core.exceptions.MapProjectError(
            str(path), "not a GeoPackage ({})".format(error)
        ) from error
    finally:
        connection.close()


def _require_lon_lat(path: Path, layer: str, srs_name, definition) -> None:
    wkt = (definition or "").lstrip().upper()
    if wkt.startswith(GEOGRAPHIC_WKT):
        return
    problem = (
        "is in a projected CRS"
        if wkt.startswith(PROJECTED_WKT)
        else "has no longitude/latitude CRS"
    )
    raise sh.core.exceptions.MapProjectError(
        str(path),
        "layer {!r} {} ({}); {}".format(layer, problem, srs_name, DRAWINGS_CRS),
    )


def _require_kind(path: Path, layer: str, drawn: list) -> None:
    allowed = LAYER_KINDS[layer]
    wrong = {}
    for feature in drawn:
        kind = feature["geometry"]["type"]
        if kind not in allowed:
            wrong.setdefault(kind, []).append(feature["fid"])
    if wrong:
        raise sh.core.exceptions.MapProjectError(
            str(path),
            "layer {!r} must hold {}; {}".format(
                layer,
                KIND_NAMES[allowed],
                ", ".join(
                    "fids {} are {}".format(", ".join(map(str, fids)), kind)
                    for kind, fids in wrong.items()
                ),
            ),
        )


def _require_range(path: Path, layer: str, drawn: list) -> None:
    outside = [
        f["fid"]
        for f in drawn
        if any(
            abs(x) > 180 or abs(y) > 90
            for x, y in _flattened(f["geometry"]["coordinates"])
        )
    ]
    if outside:
        raise sh.core.exceptions.MapProjectError(
            str(path),
            "layer {!r} has coordinates outside longitude ±180 / latitude ±90 "
            "(fids {})".format(layer, ", ".join(map(str, outside))),
        )


def _require_valid(path: Path, layer: str, drawn: list) -> None:
    invalid = [
        (f["fid"], reason)
        for f in drawn
        if f["geometry"]["type"] in POLYGONS
        and (reason := orogen.tiling.invalid_reason(f["geometry"])) is not None
    ]
    if invalid:
        raise sh.core.exceptions.MapProjectError(
            str(path),
            "layer {!r} has invalid polygons: {}".format(
                layer,
                ", ".join("fid {} ({})".format(fid, reason) for fid, reason in invalid),
            ),
        )


def has_layer(path: Path, layer: str) -> bool:
    connection = sqlite3.connect("file:{}?mode=ro".format(path.as_posix()), uri=True)
    try:
        return (
            connection.execute(
                "SELECT 1 FROM gpkg_geometry_columns WHERE table_name = ?", (layer,)
            ).fetchone()
            is not None
        )
    except sqlite3.DatabaseError as error:
        raise sh.core.exceptions.MapProjectError(
            str(path), "not a GeoPackage ({})".format(error)
        ) from error
    finally:
        connection.close()


def write_values(path: Path, layer: str, values: dict) -> None:
    connection = sqlite3.connect(path)
    for function in RTREE_FUNCTIONS:
        connection.create_function(function, 1, _geometry_untouched)
    try:
        with connection:
            info = connection.execute(f'PRAGMA table_info("{layer}")').fetchall()
            if not info:
                raise sh.core.exceptions.MapProjectError(
                    str(path), "no layer {!r}".format(layer)
                )
            key = next((c[1] for c in info if c[5]), info[0][1])
            present = {c[1] for c in info}
            for column in sorted({c for row in values.values() for c in row}):
                if column not in present:
                    connection.execute(
                        f'ALTER TABLE "{layer}" ADD COLUMN "{column}" REAL'
                    )
            for fid, row in values.items():
                for column, value in row.items():
                    connection.execute(
                        f'UPDATE "{layer}" SET "{column}" = ? WHERE "{key}" = ?',
                        (value, fid),
                    )
    except sqlite3.DatabaseError as error:
        raise sh.core.exceptions.MapProjectError(
            str(path), "cannot write {} ({})".format(layer, error)
        ) from error
    finally:
        connection.close()
    sh.logger.info(
        "Wrote %s to %s in %s",
        ", ".join(sorted({c for r in values.values() for c in r})),
        layer,
        path,
    )


def create(path: Path, layers: tuple, crs_wkt: str) -> None:
    if path.exists():
        raise sh.core.exceptions.MapProjectError(str(path), "exists already")
    path.parent.mkdir(parents=True, exist_ok=True)
    srs_name = re.match(r'\w+\["([^"]+)"', crs_wkt).group(1)
    connection = sqlite3.connect(path)
    try:
        connection.execute(f"PRAGMA application_id = {GPKG_APPLICATION_ID}")
        connection.execute(f"PRAGMA user_version = {GPKG_VERSION}")
        with connection:
            for statement in SCHEMA:
                connection.execute(statement)
            connection.executemany(
                "INSERT INTO gpkg_spatial_ref_sys VALUES (?, ?, ?, ?, ?, ?)",
                REQUIRED_SRS
                + ((srs_name, BODY_SRS_ID, "NONE", BODY_SRS_ID, crs_wkt, ""),),
            )
            for layer, geometry_type, columns in layers:
                connection.execute(
                    f'CREATE TABLE "{layer}" ("fid" INTEGER PRIMARY KEY AUTOINCREMENT '
                    f'NOT NULL, "geom" {geometry_type}'
                    + "".join(f', "{name}" {kind}' for name, kind in columns)
                    + ")"
                )
                connection.execute(
                    "INSERT INTO gpkg_contents (table_name, data_type, identifier, srs_id) "
                    "VALUES (?, 'features', ?, ?)",
                    (layer, layer, BODY_SRS_ID),
                )
                connection.execute(
                    "INSERT INTO gpkg_geometry_columns VALUES (?, 'geom', ?, ?, 0, 0)",
                    (layer, geometry_type, BODY_SRS_ID),
                )
    except sqlite3.DatabaseError as error:
        connection.close()
        path.unlink()
        raise sh.core.exceptions.MapProjectError(
            str(path), "cannot create ({})".format(error)
        ) from error
    connection.close()
    sh.logger.info("Created %s with %s", path, ", ".join(layer[0] for layer in layers))


def insert(path: Path, layer: str, geometry: dict, properties: dict) -> int:
    with _writing(path, layer) as (connection, table):
        names = [table["geometry_column"], *_checked_columns(path, table, properties)]
        cursor = connection.execute(
            'INSERT INTO "{}" ({}) VALUES ({})'.format(
                layer, ", ".join(f'"{n}"' for n in names), ", ".join("?" * len(names))
            ),
            (_blob(path, table, geometry), *properties.values()),
        )
        return cursor.lastrowid


def update(path: Path, layer: str, fid: int, geometry: dict, properties: dict) -> None:
    with _writing(path, layer) as (connection, table):
        names = [table["geometry_column"], *_checked_columns(path, table, properties)]
        cursor = connection.execute(
            'UPDATE "{}" SET {} WHERE "{}" = ?'.format(
                layer, ", ".join(f'"{n}" = ?' for n in names), table["key"]
            ),
            (_blob(path, table, geometry), *properties.values(), fid),
        )
        _require_row(path, layer, fid, cursor)


def delete(path: Path, layer: str, fid: int) -> None:
    with _writing(path, layer) as (connection, table):
        cursor = connection.execute(
            'DELETE FROM "{}" WHERE "{}" = ?'.format(layer, table["key"]), (fid,)
        )
        _require_row(path, layer, fid, cursor)


@contextmanager
def _writing(path: Path, layer: str):
    if not path.is_file():
        raise sh.core.exceptions.MapProjectError(str(path), "missing")
    connection = sqlite3.connect(path, timeout=10)
    connection.create_function("ST_IsEmpty", 1, _is_empty, deterministic=True)
    for index, name in enumerate(("ST_MinX", "ST_MaxX", "ST_MinY", "ST_MaxY")):
        connection.create_function(
            name, 1, lambda blob, i=index: _envelope(blob)[i], deterministic=True
        )
    try:
        with connection:
            yield connection, _table(connection, path, layer)
            connection.execute(
                "UPDATE gpkg_contents SET last_change = "
                "strftime('%Y-%m-%dT%H:%M:%fZ','now') WHERE table_name = ?",
                (layer,),
            )
    except sqlite3.DatabaseError as error:
        raise sh.core.exceptions.MapProjectError(
            str(path), "cannot write {} ({})".format(layer, error)
        ) from error
    finally:
        connection.close()


def _table(connection, path: Path, layer: str) -> dict:
    row = connection.execute(
        "SELECT column_name, geometry_type_name, srs_id FROM gpkg_geometry_columns "
        "WHERE table_name = ?",
        (layer,),
    ).fetchone()
    if row is None:
        raise sh.core.exceptions.MapProjectError(
            str(path), "no layer {!r}".format(layer)
        )
    info = connection.execute(f'PRAGMA table_info("{layer}")').fetchall()
    return {
        "geometry_column": row[0],
        "geometry_type": row[1].upper(),
        "srs_id": row[2],
        "key": next((c[1] for c in info if c[5]), info[0][1]),
        "columns": {c[1] for c in info} - {row[0]},
    }


def _checked_columns(path: Path, table: dict, properties: dict) -> list:
    unknown = sorted(
        set(properties) - table["columns"] | set(properties) & {table["key"]}
    )
    if unknown:
        raise sh.core.exceptions.MapProjectError(
            str(path), "no writable column {}".format(", ".join(map(repr, unknown)))
        )
    return list(properties)


def _require_row(path: Path, layer: str, fid: int, cursor) -> None:
    if cursor.rowcount == 0:
        raise sh.core.exceptions.MapProjectError(
            str(path), "{} has no fid {}".format(layer, fid)
        )


def _blob(path: Path, table: dict, geometry: dict) -> bytes:
    kind = geometry["type"]
    if kind.upper() != table["geometry_type"]:
        raise sh.core.exceptions.MapProjectError(
            str(path), "the layer holds {}, not {}".format(table["geometry_type"], kind)
        )
    xs, ys = zip(*_flattened(geometry["coordinates"]))
    return (
        b"GP\x00\x03"
        + struct.pack("<i4d", table["srs_id"], min(xs), max(xs), min(ys), max(ys))
        + _encoded(kind, geometry["coordinates"])
    )


def _encoded(kind: str, coordinates: list) -> bytes:
    head = struct.pack("<BI", 1, WKB_CODES[kind])
    if kind == "Point":
        return head + struct.pack("<2d", *coordinates[:2])
    if kind == "LineString":
        return head + _point_run(coordinates)
    if kind == "Polygon":
        return (
            head
            + struct.pack("<I", len(coordinates))
            + b"".join(map(_point_run, coordinates))
        )
    part = kind[len("Multi") :]
    return (
        head
        + struct.pack("<I", len(coordinates))
        + b"".join(_encoded(part, c) for c in coordinates)
    )


def _point_run(points: list) -> bytes:
    return struct.pack("<I", len(points)) + b"".join(
        struct.pack("<2d", *p[:2]) for p in points
    )


def _flattened(coordinates: list):
    if isinstance(coordinates[0], (int, float)):
        yield coordinates[0], coordinates[1]
        return
    for part in coordinates:
        yield from _flattened(part)


def _is_empty(blob) -> bool:
    return blob is None or bool(blob[3] & 0b10000)


def _envelope(blob: bytes) -> tuple:
    if (blob[3] >> 1) & 0b111:
        order = "<" if blob[3] & 1 else ">"
        return struct.unpack_from(order + "4d", blob, 8)
    xs, ys = zip(*_flattened(geometry(blob)["coordinates"]))
    return min(xs), max(xs), min(ys), max(ys)


def _geometry_untouched(blob):
    raise ValueError("only attribute columns are written, never a geometry or a fid")


def geometry(blob: bytes) -> dict | None:
    if blob[:2] != b"GP":
        raise ValueError("not a GeoPackage geometry blob")
    flags = blob[3]
    if flags & 0b10000:
        return None
    if flags & 0b100000:
        raise ValueError("extended GeoPackage geometries are not supported")
    envelope = (flags >> 1) & 0b111
    if envelope not in ENVELOPE_BYTES:
        raise ValueError("invalid envelope indicator {}".format(envelope))
    value, _ = _wkb(blob, 8 + ENVELOPE_BYTES[envelope])
    return value


def _wkb(data: bytes, offset: int) -> tuple:
    order = "<" if data[offset] == 1 else ">"
    (code,) = struct.unpack_from(order + "I", data, offset + 1)
    offset += 5
    dimensions = 2
    if code & 0x80000000 or code & 0x40000000:
        dimensions += bool(code & 0x80000000) + bool(code & 0x40000000)
        code &= 0xFFFF
    else:
        dimensions += {0: 0, 1: 1, 2: 1, 3: 2}[code // 1000]
        code %= 1000
    if code not in WKB_TYPES:
        raise ValueError("unsupported WKB geometry type {}".format(code))
    kind = WKB_TYPES[code]

    def points(offset):
        (count,) = struct.unpack_from(order + "I", data, offset)
        offset += 4
        size = 8 * dimensions
        values = [
            struct.unpack_from(order + "2d", data, offset + i * size)
            for i in range(count)
        ]
        return [list(v) for v in values], offset + count * size

    if kind == "Point":
        x, y = struct.unpack_from(order + "2d", data, offset)
        return {"type": kind, "coordinates": [x, y]}, offset + 8 * dimensions
    if kind == "LineString":
        coordinates, offset = points(offset)
        return {"type": kind, "coordinates": coordinates}, offset
    if kind == "Polygon":
        (rings,) = struct.unpack_from(order + "I", data, offset)
        offset += 4
        coordinates = []
        for _ in range(rings):
            ring, offset = points(offset)
            coordinates.append(ring)
        return {"type": kind, "coordinates": coordinates}, offset
    (count,) = struct.unpack_from(order + "I", data, offset)
    offset += 4
    parts = []
    for _ in range(count):
        part, offset = _wkb(data, offset)
        parts.append(part["coordinates"])
    return {"type": kind, "coordinates": parts}, offset


def polygons(geometry: dict | None) -> list:
    if geometry is None:
        return []
    if geometry["type"] == "Polygon":
        return [geometry["coordinates"]]
    if geometry["type"] == "MultiPolygon":
        return geometry["coordinates"]
    raise ValueError("expected polygons, got a {}".format(geometry["type"]))


def contains(polygon: list, x: float, y: float) -> bool:
    inside = False
    for ring in polygon:
        for (x1, y1), (x2, y2) in zip(ring, ring[1:] + ring[:1]):
            if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
                inside = not inside
    return inside
