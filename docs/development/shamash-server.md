---
tags:
title: shamash-server
cover:
draft: false
updated: 2027-01-02T14:00:00
ai-written: true
---

## Architecture

The routes [shamash-server](https://codeberg.org/schobernoise/shamash/src/branch/main/server) answers, its error shape and its stored worlds. The live schema is at `/v1/api-docs` on a running server.

| | |
| --- | --- |
| `POST /v1/world:compute` | world in, computed world out — the CLI's `-w` over HTTP |
| `GET /v1/world/default` | the packaged seed world (our solar system), computed |
| `POST /v1/world:create-orbit` | world in, one orbit added, world out |
| `POST /v1/world:crs` | world in, a WKT2 coordinate reference system for one body's surface out |
| `POST /v1/world:lens` | world in, one object lens's tables out (`entity_id`, `lens`: `seasons`, `climate`, `plant-colour`, `life`, `tides` or `calendar`). `tides` and `calendar` also take `moon` (default: the one that raises the largest tide) and `moment` (seconds after the epoch), `calendar` also `year` (1 to 9999), `kind` (`solar`; `lunar` and `lunisolar` only if the moon's month is between a day and a year) and `year_start` (solar: `winter_solstice`, `spring_equinox`, `summer_solstice`, `autumn_equinox`; the others: `nm_winter_solstice`, `nm_spring_equinox`). One of these for a lens that doesn't take it is 422 `INVALID_LENS`, a kind or year start that isn't possible `INVALID_CHOICE`, an unknown moon or a planet with a day as long as its year `MISSING_MODEL_DATA` |
| `POST /v1/world:solve` | world in, out the value of `free` (`albedo_bond`, `semi_major_axis` or `mass`) that brings the planet `entity_id` nearest to `mean` (°C, the Climate lens's mean), and the mean it gives. If the planet always shows its star the same face, the mean holds only while it stays so: the client has to change `rotation_period` by the same factor as the year, which the answer does not name |
| `GET /v1/schema/entities` | every field and computed property per entity type, with units and descriptions |
| `GET /v1/schema/config` | the same for the simulation settings |
| `GET /v1/schema/map-ramps` | the unit and the colour stops of every map painted from values |
| `GET`/`PUT /v1/settings` | read and persist the simulation settings |
| `GET /v1/docs/properties/<page>.md` | the long-form doc page for a property, `<page>` being its `docs` in the schema |
| `POST /v1/worlds` | store a new world as revision 1 |
| `GET /v1/worlds` | every stored world, most recently saved first |
| `GET /v1/worlds/{id}` | a stored world's latest revision, computed |
| `DELETE /v1/worlds/{id}` | delete a world and all its revisions |
| `GET /v1/worlds/{id}/revisions` | a world's revisions, oldest first |
| `POST /v1/worlds/{id}/revisions` | save the next revision |
| `GET /v1/worlds/{id}/revisions/{n}` | one revision, computed |
| `GET /healthz` | liveness, with this server's and the engine's version, and whether storage is on |

JSON by default in both directions; send or accept `application/yaml` to work with world files directly. A YAML response is byte-identical to `shamash -p`, and a JSON one to `shamash -f json -p`. `?diagnostics=true` adds an `_unavailable` map per entity naming every property that could not be computed and why.

`world:crs` takes `entity_id`, `projection` (`geographic`, `equirectangular`, `north-polar`, `south-polar`, `sinusoidal`, `mollweide`, `transverse-mercator`) and `central_meridian` as query parameters. It answers with `{entity_id, projection, central_meridian, wkt}`, or with the bare WKT for `Accept: text/plain` — the same bytes `shamash crs` prints:

```bash
curl -H 'Accept: text/plain' -H 'Content-Type: application/yaml' \
     --data-binary @world.yml \
     'localhost:8000/v1/world:crs?entity_id=earth&projection=mollweide' > earth.wkt
```

Every error comes back in one shape — `{"error": {"message", "code", "category", "status", "details"}}` — with 422 for anything wrong with the submitted world and 500 for anything wrong with us. Stored worlds add 404 (`WORLD_NOT_FOUND`), 409 (`REVISION_CONFLICT`) and 503 (`STORAGE_DISABLED`, `STORAGE_UNAVAILABLE`).

## Stored worlds

A save stores the world exactly as sent, as long as it computes; an unreadable world is a 422 and nothing is written. Revisions are append-only, so every save is a new revision and nothing is overwritten. Opening a world computes it fresh, and the body is byte-identical to `world:compute` on the same document; the `Shamash-Revision` header says which revision it was. There are no accounts: one deployment belongs to one owner, and access control is left to the network.

```bash
curl -H 'Content-Type: application/yaml' --data-binary @world.yml localhost:8000/v1/worlds
curl -H 'Content-Type: application/yaml' --data-binary @world.yml localhost:8000/v1/worlds/1/revisions
curl -H 'Accept: application/yaml' localhost:8000/v1/worlds/1/revisions/1 > first.yml
```

For development, `make db` runs PostgreSQL 18 in Docker on `127.0.0.1:5432` (trust auth, loopback only), and `SHAMASH_DATABASE_URL=postgresql://shamash@127.0.0.1:5432/shamash` points the server at it. Migrations run at startup, and a database that can't be reached stops the boot.
