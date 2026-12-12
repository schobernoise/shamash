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

The routes, the error shape and stored worlds are in [docs/server/api.md](../docs/server/api.md); a running server also shows its schema at `/v1/api-docs`.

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

## Licence

Copyright (C) 2026 Fabian Schober. Free software under the [GNU Affero General Public License, version 3 or later](LICENSE).
