# shamash-web

The browser UI for [shamash](https://codeberg.org/schobernoise/shamash-core), a physically modelled worldbuilder. It talks to a [shamash-server](https://codeberg.org/schobernoise/shamash-server) and never runs any physics itself: it posts the world you're editing and renders back whatever comes out of a compute. Every edit debounces into one request and the whole screen re-renders from the response, so what you see is always something the `shamash` CLI could also have printed.

## Running it

Next to a shamash-server started with its own `docker compose up` on the same host:

```bash
SHAMASH_SERVER_URL=http://server:8000 docker compose up --build
```

then open `http://localhost:8080`. The browser only ever talks to that one origin; nginx forwards `/v1`, `/healthz` and `/openapi.json` to the server, so CORS never comes up.

| Variable | Default | |
| --- | --- | --- |
| `SHAMASH_SERVER_URL` | *(required)* | scheme, host and port of the server, no trailing slash |
| `NGINX_RESOLVER` | `127.0.0.11` | DNS used to resolve that host; Docker's own by default |

A server on another machine: point `SHAMASH_SERVER_URL` at it, set `NGINX_RESOLVER` to a real DNS server, and drop the `networks` block from `docker-compose.yml`.

## Development

```bash
make install
make dev     # :5173, proxying to SHAMASH_API_URL (default http://127.0.0.1:8000)
make gen     # regenerate the typed client against a running server
```

## The tabs

The tab bar along the top is the whole app.

### Overview

The first thing you see after loading a world: every entity in it — star, planet, moon, atmosphere, biosphere, magnetosphere — laid out as a grid of read-only cards, plus the orbit diagrams for whatever orbits exist. It's the "give me the whole system at a glance" view, and the command row above it (`LOAD WORLD` / `SAVE WORLD` / `LOAD DEFAULT` / `EXPORT PDF`) is present on every tab.

![Overview tab](ressources/images/overview.png)

### Live View

The system animated on one scale: orbit distances and the habitable zone (the green ring) are to scale, so "is this planet in the zone" is something you can just look at. Body sizes, moon orbits and time are deliberately *not* to scale — the caption says so — but the period ratios between orbits are real. Hovering a body pops up its live computed values.

![Live View tab](ressources/images/liveview.png)

### Star / Planet / Moon

One editable form per entity type, generated from the API's own schema (`GET /v1/schema/entities`) rather than hand-written — so a new dataclass field or computed property shows up here with no frontend change. Each field shows its unit, and a checkbox in the status bar toggles inline docs and diagnostics for fields that failed to compute.

### Envelopes

The three entities that wrap a body rather than being one: `Atmosphere`, `Biosphere` and `Magnetosphere`. Grouped together because none of them has mass or an orbit of its own — they all just point at a planet or moon by id.

![Envelopes tab](ressources/images/envelopes.png)

### Orbits

Every `Orbit` in the world as its own editable card, independent of which body it belongs to — useful once a system has more orbits than the Overview grid comfortably shows.

### Matrix

Every field and computed property, for every entity, as one flat, filterable, sortable table — entity, type, whether it's an input or computed, value, unit, dimension. It's the "just show me all 140 numbers" view, and doubles as a way to spot which properties are unavailable (`hide unavailable` toggle) without hunting through per-type tabs.

![Matrix tab](ressources/images/matrix.png)

### YAML

The world as raw YAML in a CodeMirror editor — the same text `shamash -p` prints and `shamash -e` writes. Edit it directly and it recomputes like any other tab.

### Settings

Reads and writes `Settings.Config` (the orbit-generation defaults such as moon-orbit slot count and Laplace resonance ratio) through `GET`/`PUT /v1/settings`. Unlike every world tab, saving here persists to disk and changes process-wide behaviour rather than just the in-memory draft.

## Property documentation

Every field and computed property that carries a `description` gets a hover popover on its label (toggle it via the `descriptions` checkbox in the status bar), and its "docs →" link opens a dedicated page in a vendored, offline-capable docsify site under `public/docs/` — one page per property, served by shamash-server from the engine it runs, organized by entity type in the sidebar, with LaTeX-rendered formulas and links back to the source relation. Coverage is complete: all 128 documented fields and computed properties across the 7 entity types have a page, and nothing is orphaned.

![Property documentation](ressources/images/docs.png)
