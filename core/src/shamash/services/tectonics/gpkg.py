from __future__ import annotations

import sqlite3
import struct
from pathlib import Path

import shamash as sh

ENVELOPE_BYTES = {0: 0, 1: 32, 2: 48, 3: 48, 4: 64}

RTREE_FUNCTIONS = ("ST_IsEmpty", "ST_MinX", "ST_MaxX", "ST_MinY", "ST_MaxY")

WKB_TYPES = {
    1: "Point",
    2: "LineString",
    3: "Polygon",
    4: "MultiPoint",
    5: "MultiLineString",
    6: "MultiPolygon",
}


def read_layer(path: Path, layer: str) -> list:
    if not path.is_file():
        raise sh.core.exceptions.MapProjectError(str(path), "missing")
    connection = sqlite3.connect("file:{}?mode=ro".format(path.as_posix()), uri=True)
    try:
        row = connection.execute(
            "SELECT column_name FROM gpkg_geometry_columns WHERE table_name = ?",
            (layer,),
        ).fetchone()
        if row is None:
            raise sh.core.exceptions.MapProjectError(
                str(path), "no layer {!r}".format(layer)
            )
        geometry_column = row[0]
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
        return features
    except sqlite3.DatabaseError as error:
        raise sh.core.exceptions.MapProjectError(
            str(path), "not a GeoPackage ({})".format(error)
        ) from error
    finally:
        connection.close()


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
