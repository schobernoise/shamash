# shamash-server

The [shamash-core](../core) worldbuilding engine over HTTP, and the browser UI for it (`web/`): post a world, get it back with every property computed. The UI never runs any physics itself: it posts the world you're editing and renders back whatever comes out of a compute. Every edit debounces into one request and the whole screen re-renders from the response, so what you see is always something the `shamash` CLI could also have printed.

The UI was the separate shamash-web repo until 2026-10-20; the two always deploy together, so they are one repository and one image now.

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

### The tabs

The tab bar along the top is the whole app.

#### Overview

The first thing you see after loading a world: every entity in it — star, planet, moon, atmosphere, biosphere, magnetosphere — laid out as a grid of read-only cards, plus the orbit diagrams for whatever orbits exist. It's the "give me the whole system at a glance" view, and the command row above it (`LOAD WORLD` / `SAVE WORLD` / `LOAD DEFAULT` / `EXPORT PDF`) is present on every tab.

![Overview tab](web/ressources/images/overview.png)

#### Live View

The system animated on one scale: orbit distances and the habitable zone (the shaded ring) are to scale, so "is this planet in the zone" is something you can just look at. Body sizes, moon orbits and time are deliberately *not* to scale — the caption says so — but the period ratios between orbits are real. Hovering a body pops up its live computed values.

![Live View tab](web/ressources/images/liveview.png)

#### Star / Planet / Moon

One editable form per entity type, generated from the API's own schema (`GET /v1/schema/entities`) rather than hand-written — so a new dataclass field or computed property shows up here with no frontend change. Each field shows its unit, and a checkbox in the status bar toggles inline docs and diagnostics for fields that failed to compute.

#### Envelopes

The three entities that wrap a body rather than being one: `Atmosphere`, `Biosphere` and `Magnetosphere`. Grouped together because none of them has mass or an orbit of its own — they all just point at a planet or moon by id.

![Envelopes tab](web/ressources/images/envelopes.png)

#### Orbits

Every `Orbit` in the world as its own editable card, independent of which body it belongs to — useful once a system has more orbits than the Overview grid comfortably shows.

#### Matrix

Every field and computed property, for every entity, as one flat, filterable, sortable table — entity, type, whether it's an input or computed, value, unit, dimension. It's the "just show me all 140 numbers" view, and doubles as a way to spot which properties are unavailable (`hide unavailable` toggle) without hunting through per-type tabs.

![Matrix tab](web/ressources/images/matrix.png)

#### YAML

The world as raw YAML in a CodeMirror editor — the same text `shamash -p` prints and `shamash -e` writes. Edit it directly and it recomputes like any other tab.

#### Settings

Reads and writes `Settings.Config` (the orbit-generation defaults such as moon-orbit slot count and Laplace resonance ratio) through `GET`/`PUT /v1/settings`. Unlike every world tab, saving here persists to disk and changes process-wide behaviour rather than just the in-memory draft.

### Property documentation

Every field and computed property that carries a `description` gets a hover popover on its label (toggle it via the `descriptions` checkbox in the status bar), and its "docs →" link opens a dedicated page in a vendored, offline-capable docsify site under `web/public/docs/` — one page per property, served by the server from the engine it runs, organized by entity type in the sidebar, with LaTeX-rendered formulas and links back to the source relation. Coverage is complete: all 128 documented fields and computed properties across the 7 entity types have a page, and nothing is orphaned.

![Property documentation](web/ressources/images/docs.png)

### Design notes

Why the frontend is shaped the way it is, from its first release (2026.1.0, when it was still `frontend/` in the shamash repo).

- Settled by a measurement rather than a preference. A full seed-world
  compute is **~18 ms** for 7.7 KB of JSON, so every edit can debounce into
  one `POST /v1/world:compute` and replace the whole snapshot. The client
  needs no physics and no derived-value graph of its own — the reactive
  graph already exists on the server, as `god.summons()` plus lazy
  `@property`.
- That is what decides it. Angular's strongest cards here are signals and
  Reactive Forms, and neither has anything to do: there is nothing to derive
  on the client, and the form is a flat set of numeric inputs generated from
  `/v1/schema/entities`. What the UI actually is — an unstyled dense numeric
  matrix and hand-drawn animated orbit diagrams — is where React's headless
  ecosystem (TanStack Table/Virtual, d3 interop) has no Angular equivalent
  that is both free and design-language-neutral.
- **`/openapi.json` alone is not enough**, and assuming otherwise is the
  trap. `schemas.py` types `Entity` as `type` + `id` + `extra="allow"`
  on purpose, so OpenAPI describes the envelope, `Quantity` and the error
  body — and zero entity fields. The per-type schema lives only at
  `GET /v1/schema/entities`. `scripts/generate.ts` generates from
  both; the second half is what lets one generic component render all 54
  fields and 70 computed properties.
- Stack: Vite, React 19, TanStack Query (`keepPreviousData`, so a recompute
  never blanks the screen), TanStack Table for the matrix tab, TanStack
  Router for the tabs, zustand for the draft, CodeMirror 6 for the YAML tab.
- `make web-install`, then `make run` and `make web-dev` in two shells.
  `make gen` regenerates the typed client against a running server.
- Nine tabs, including a **Live View**: the system animated on one scale,
  with the habitable zone drawn on that same scale and hover tooltips on
  every body. Bodies are coloured from the model — a star by `star_color`,
  a planet by its atmosphere's `sky_color`, a moon grey, an airless planet
  a darker grey.
- A command row for `load world` / `save world` / `load default`. Loading
  posts the file as `application/yaml`, so the loader's opinions stay in
  one place and a JSON world file works through the same path.

## Development

```bash
make venv
make install       # shamash-core editable from ../core, then this package
make run           # the API on :8000, with --reload
make test
make web-install   # the UI's npm packages
make web-dev       # the UI on :5173, proxying the API to SHAMASH_API_URL (default http://127.0.0.1:8000)
make gen           # regenerate the UI's typed client against a running server
```

`make run` and `make web-dev` in two shells.

The engine is pinned to one exact `shamash-core` version: the API's schema is the engine's, so changing it is a deliberate commit here.
