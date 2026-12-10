from __future__ import annotations

import contextlib
import copy
import logging
import sqlite3
import struct
from pathlib import Path

import yaml

import shamash as sh

SEED = yaml.safe_load(
    sh.services.BaseService.default_world_path().read_text(encoding="utf-8")
)


def seed_world(**edits) -> dict:
    known = {entry["type"] for entry in SEED["world"]["entities"]}
    unknown = sorted(set(edits) - known)
    if unknown:
        raise AssertionError(
            "seed world has no {} to edit; it has {}".format(
                ", ".join(unknown), ", ".join(sorted(known))
            )
        )
    data = copy.deepcopy(SEED)
    for entry in data["world"]["entities"]:
        entry.update(edits.get(entry["type"], {}))
    return data


def seed_entry(entity_type: str) -> dict:
    for entry in SEED["world"]["entities"]:
        if entry["type"] == entity_type:
            return copy.deepcopy(entry)
    raise AssertionError("seed world has no {}".format(entity_type))


@contextlib.contextmanager
def computed(data=None, diagnostics: bool = False):
    with sh.god.scope():
        loader = sh.services.Worldloader(diagnostics=diagnostics)
        loader.load_data(seed_world() if data is None else data)
        yield loader


def scripted(**answers):
    def ask(questions: list) -> dict:
        missing = [q["name"] for q in questions if q["name"] not in answers]
        if missing:
            raise AssertionError(
                "unexpected question(s): {}. Asked: {}".format(
                    ", ".join(missing), "; ".join(q["question"] for q in questions)
                )
            )
        return {q["name"]: answers[q["name"]] for q in questions}

    return ask


def clean_process_world(test) -> None:
    test.assertEqual(sh.god.world, {}, "a previous test leaked into the process world")
    test.addCleanup(sh.god.reset)


def edit_body(project: Path, body_id: str, change) -> None:
    path = sh.services.cartography.manifest_path(project, body_id)
    body = yaml.safe_load(path.read_text())
    change(body)
    path.write_text(yaml.safe_dump(body))


def quiet_logging(test) -> None:
    logging.disable(logging.CRITICAL)
    test.addCleanup(logging.disable, logging.NOTSET)


def polygon_wkb(rings: list) -> bytes:
    return struct.pack("<BII", 1, 3, len(rings)) + b"".join(
        struct.pack("<I", len(ring))
        + struct.pack("<%dd" % (2 * len(ring)), *sum(ring, []))
        for ring in rings
    )


def point_wkb(lon: float, lat: float) -> bytes:
    return struct.pack("<BIdd", 1, 1, lon, lat)


def write_gpkg(path: Path, layer: str, rows: list, columns: tuple = ()) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path)
    connection.execute(
        "CREATE TABLE gpkg_spatial_ref_sys (srs_name TEXT, srs_id INTEGER, definition TEXT)"
    )
    connection.execute(
        "INSERT INTO gpkg_spatial_ref_sys VALUES ('WGS 84 geodetic', 4326, ?)",
        (sh.services.tectonics.gpkg.WGS84_WKT,),
    )
    connection.execute(
        "CREATE TABLE gpkg_geometry_columns (table_name TEXT, column_name TEXT, srs_id INTEGER)"
    )
    connection.execute(
        "INSERT INTO gpkg_geometry_columns VALUES (?, 'geom', 4326)", (layer,)
    )
    connection.execute(
        'CREATE TABLE "{}" (fid INTEGER PRIMARY KEY, geom BLOB{})'.format(
            layer, "".join(", {}".format(column) for column in columns)
        )
    )
    for wkb, values in rows:
        connection.execute(
            'INSERT INTO "{}" (geom{}) VALUES (?{})'.format(
                layer,
                "".join(", {}".format(column) for column in columns),
                ", ?" * len(columns),
            ),
            (
                b"GP\x00\x01" + struct.pack("<i", 4326) + wkb,
                *(values.get(c) for c in columns),
            ),
        )
    connection.commit()
    connection.close()
