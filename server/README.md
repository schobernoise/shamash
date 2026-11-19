# shamash-server

The [shamash-core](../core) worldbuilding engine over HTTP: post a world, get it back with every property computed. The image also serves the UI, which is [`../desktop`](../desktop): the same Angular build the Electron app wraps. The UI never runs any physics itself: it posts the world you're editing and renders back whatever comes out of a compute.

The UI was `web/` here (React) until 2026-11-19, and before 2026-10-20 the separate shamash-web repo; desktop/ replaced it.

Worlds can be stored on PostgreSQL with their full revision history (see *Stored worlds*). Without a database the server runs stateless, and everything except `/v1/worlds` works the same.

## Running it

```bash
export SHAMASH_DB_PASSWORD=...   # compose refuses to start without it
docker compose up --build
curl localhost:8000/healthz
curl -H 'Accept: application/yaml' localhost:8000/v1/world/default
```

then open `http://localhost:8000` for the UI. `http://localhost:8000/v1/api-docs` is the interactive OpenAPI schema; `/docs/` is the property documentation.

Configuration is environment only:

| Variable | Default | |
| --- | --- | --- |
| `SHAMASH_API_HOST` | `127.0.0.1` (`0.0.0.0` in the image) | bind address |
| `SHAMASH_API_PORT` | `8000` | port |
| `SHAMASH_WEB_ROOT` | unset (`/srv/web` in the image) | the built UI to serve; unset serves the API alone |
| `SHAMASH_CONFIG_PATH` | `config.yml` | where `PUT /v1/settings` persists |
| `SHAMASH_DATABASE_URL` | unset (set by compose) | PostgreSQL for stored worlds, e.g. `postgresql://shamash@127.0.0.1:5432/shamash`; unset turns storage off |

## Routes

| | |
| --- | --- |
| `POST /v1/world:compute` | world in, computed world out — the CLI's `-w` over HTTP |
| `GET /v1/world/default` | the packaged seed world (our solar system), computed |
| `POST /v1/world:create-orbit` | world in, one orbit added, world out |
| `POST /v1/world:crs` | world in, a WKT2 coordinate reference system for one body's surface out |
| `GET /v1/schema/entities` | every field and computed property per entity type, with units and descriptions |
| `GET /v1/schema/config` | the same for the simulation settings |
| `GET`/`PUT /v1/settings` | read and persist the simulation settings |
| `GET /v1/docs/properties/<Type>/<name>.md` | the long-form doc page for a property |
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

### Stored worlds

A save stores the world exactly as sent, as long as it computes; an unreadable world is a 422 and nothing is written. Revisions are append-only, so every save is a new revision and nothing is overwritten. Opening a world computes it fresh, and the body is byte-identical to `world:compute` on the same document; the `Shamash-Revision` header says which revision it was. There are no accounts: one deployment belongs to one owner, and access control is left to the network.

```bash
curl -H 'Content-Type: application/yaml' --data-binary @world.yml localhost:8000/v1/worlds
curl -H 'Content-Type: application/yaml' --data-binary @world.yml localhost:8000/v1/worlds/1/revisions
curl -H 'Accept: application/yaml' localhost:8000/v1/worlds/1/revisions/1 > first.yml
```

For development, `make db` runs PostgreSQL 18 in Docker on `127.0.0.1:5432` (trust auth, loopback only), and `SHAMASH_DATABASE_URL=postgresql://shamash@127.0.0.1:5432/shamash` points the server at it. Migrations run at startup, and a database that can't be reached stops the boot.

## The UI

`SHAMASH_WEB_ROOT` names a built frontend; the image builds `../desktop` into `/srv/web`. Served from here there is no project folder, so desktop's Σ, lenses, Matrix and Settings work on the seed world or an imported .yml, and φ (the maps) says it needs a project. `/docs/` is the property documentation: a docsify shell from desktop, its pages from the engine the server runs. See `../desktop/README.md` and `../desktop/CLAUDE.md`.

## Development

```bash
make venv
make install       # shamash-core editable from ../core, then this package
make run           # the API on :8000, with --reload
make test
make web-install   # desktop's npm packages
make web-dev       # desktop's UI on ng serve (:4200), proxying the API to :8000
make gen           # regenerate desktop's schema types against a running server
```

`make run` and `make web-dev` in two shells.

The engine is pinned to one exact `shamash-core` version: the API's schema is the engine's, so changing it is a deliberate commit here.
