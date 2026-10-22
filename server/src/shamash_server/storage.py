from __future__ import annotations

import json
from contextlib import contextmanager
from datetime import datetime
from typing import Any, Dict, Generator, List, Tuple

import psycopg
from psycopg.rows import dict_row

import shamash as sh
import shamash_server as srv

MIGRATIONS = [
    """
    create table worlds (
        id bigint generated always as identity primary key,
        created_at timestamptz not null default now()
    );
    create table revisions (
        world_id bigint not null references worlds (id) on delete cascade,
        number integer not null,
        name text,
        document json not null,
        saved_at timestamptz not null default now(),
        primary key (world_id, number)
    );
    """,
]

MIGRATION_LOCK_KEY = 7301978


@contextmanager
def session() -> Generator[psycopg.Connection, None, None]:
    if not srv.settings.database_url:
        raise srv.errors.StorageDisabledError()
    try:
        with psycopg.connect(
            srv.settings.database_url, row_factory=dict_row
        ) as connection:
            yield connection
    except psycopg.OperationalError as error:
        sh.logger.error("World database unreachable: %s", error)
        raise srv.errors.StorageUnavailableError() from error


def migrate() -> List[int]:
    with session() as connection:
        connection.execute("select pg_advisory_xact_lock(%s)", (MIGRATION_LOCK_KEY,))
        connection.execute(
            "create table if not exists schema_migrations ("
            "version integer primary key, "
            "applied_at timestamptz not null default now())"
        )
        applied = {
            row["version"]
            for row in connection.execute("select version from schema_migrations")
        }
        pending = [v for v in range(1, len(MIGRATIONS) + 1) if v not in applied]
        for version in pending:
            connection.execute(MIGRATIONS[version - 1])
            connection.execute(
                "insert into schema_migrations (version) values (%s)", (version,)
            )
        return pending


def create_world(document: Dict[str, Any]) -> Dict[str, Any]:
    text = _json_text(document)
    with session() as connection:
        world = connection.execute("insert into worlds default values returning id")
        return _insert_revision(connection, world.fetchone()["id"], 1, document, text)


def append_revision(world_id: int, document: Dict[str, Any]) -> Dict[str, Any]:
    text = _json_text(document)
    with session() as connection:
        latest = connection.execute(
            "select max(number) as number from revisions where world_id = %s",
            (world_id,),
        ).fetchone()["number"]
        if latest is None:
            raise srv.errors.WorldNotFoundError(world_id)
        return _insert_revision(connection, world_id, latest + 1, document, text)


def list_worlds() -> List[Dict[str, Any]]:
    with session() as connection:
        rows = connection.execute(
            "select w.id, latest.name, latest.number as revision, "
            "w.created_at, latest.saved_at as updated_at "
            "from worlds w cross join lateral ("
            "select name, number, saved_at from revisions "
            "where world_id = w.id order by number desc limit 1) latest "
            "order by latest.saved_at desc, w.id desc"
        ).fetchall()
    return [_plain(row) for row in rows]


def list_revisions(world_id: int) -> List[Dict[str, Any]]:
    with session() as connection:
        rows = connection.execute(
            "select number, name, saved_at from revisions "
            "where world_id = %s order by number",
            (world_id,),
        ).fetchall()
    if not rows:
        raise srv.errors.WorldNotFoundError(world_id)
    return [_plain(row) for row in rows]


def read_revision(
    world_id: int, number: int | None = None
) -> Tuple[int, Dict[str, Any]]:
    query = "select number, document from revisions where world_id = %s"
    params: List[int] = [world_id]
    if number is not None:
        query += " and number = %s"
        params.append(number)
    with session() as connection:
        row = connection.execute(
            query + " order by number desc limit 1", params
        ).fetchone()
    if row is None:
        raise srv.errors.WorldNotFoundError(world_id, number)
    return row["number"], row["document"]


def delete_world(world_id: int) -> None:
    with session() as connection:
        deleted = connection.execute("delete from worlds where id = %s", (world_id,))
        if deleted.rowcount == 0:
            raise srv.errors.WorldNotFoundError(world_id)


def _insert_revision(
    connection: psycopg.Connection,
    world_id: int,
    number: int,
    document: Dict[str, Any],
    text: str,
) -> Dict[str, Any]:
    try:
        row = connection.execute(
            "insert into revisions (world_id, number, name, document) "
            "values (%s, %s, %s, %s::json) "
            "returning world_id as id, number as revision, name, saved_at",
            (world_id, number, _name_of(document), text),
        ).fetchone()
    except psycopg.errors.UniqueViolation as error:
        raise srv.errors.RevisionConflictError(world_id, number) from error
    return _plain(row)


def _json_text(document: Dict[str, Any]) -> str:
    try:
        return json.dumps(document, ensure_ascii=False, allow_nan=False)
    except (TypeError, ValueError) as error:
        raise sh.core.exceptions.MalformedWorldError(
            "not storable as JSON ({})".format(error), where="payload"
        ) from error


def _name_of(document: Dict[str, Any]) -> str | None:
    name = document.get("world", {}).get("name")
    return None if name is None else str(name)


def _plain(row: Dict[str, Any]) -> Dict[str, Any]:
    return {
        key: value.isoformat() if isinstance(value, datetime) else value
        for key, value in row.items()
    }
