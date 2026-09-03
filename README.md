# Shamash

> This aims to be a physically accurate worldbuilder. A lot of these calculations are rather educated guesses than well-founded scientific principals, but they all have their foundation in recent scientific discoveries and laws of nature.

Based on the great [Artifexian](https://www.artifexian.com/)'s Work "The Worldsmith" I wanted to continue his journey. Intruiged by building on the very idea of quantifying reality - but at the same time horrified by looking at a spreadsheet - the only logical next step was to build a python application. :)

**AI Disclaimer:** Yeah, I know, this sucks. Until version 2026.0.3 I wrote everything myself, except some exporting functionality. The architecture, the Design Patterns, I came up with that myself. But with time as the only thing that does not accumulate over time (weird, right?) I simply couldn't stand another project wasting away over the years, and me not having the energy to finish it. Claude assists me - partly heavily now - in writing the planetary modules.

## Getting started

To simpliy the onboarding process a Makefile is provided. This step makes local development easier. (Or I rewrite it in rust haha.)

`make venv`
`make install`
`make run`

Without any paramaters, shamash reads `src/shamash/data/default.yml` per default which represents our very solar system. `make run` is configured to use the `-p` flag, which pretty-prints out all calculations.

Installing gives you two console scripts:

- `shamash -p` — the CLI.
- `shamash-api --reload` — the HTTP API, also `make api`. With it running,
  `http://127.0.0.1:8000/docs` is the interactive schema and
  `GET /v1/world/default` returns the same world `make run` prints.

Neither needs the source tree: both run from an installed wheel.

### Docker

`docker compose up --build` builds and runs both the API and the frontend
(nginx, proxying `/v1`, `/healthz` and `/openapi.json` to the API container
the same way `vite.config.ts` does in dev — the browser only ever talks to
one origin, `http://localhost:8080`, so CORS never comes up). The API image
needs an SSH agent holding access to the private `naturedynamics` repo —
the same credential `make install` already needs locally — since
`pyproject.toml` pulls it via `git+ssh`. Make sure `ssh-add -l` lists a key
for `dev.fs.or.at` before building; Compose forwards the running agent
automatically via `build.ssh: [default]`.

## Releases

### 2026.1.0 (Not Released)

- [x] Put the whole thing in a Docker container for convenience and deployment
  - `docker-compose.yml` + `docker/api.Dockerfile` (BuildKit SSH-forwarded
    `pip install .`, since `naturedynamics` is a private git+ssh
    dependency) + `docker/frontend.Dockerfile` (nginx, proxying `/v1`,
    `/healthz`, `/openapi.json` to the API container). See the "Docker"
    section above.
- [x] Web frontend — **React**, in `frontend/`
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
    trap. `api/schemas.py` types `Entity` as `type` + `id` + `extra="allow"`
    on purpose, so OpenAPI describes the envelope, `Quantity` and the error
    body — and zero entity fields. The per-type schema lives only at
    `GET /v1/schema/entities`. `frontend/scripts/generate.ts` generates from
    both; the second half is what lets one generic component render all 54
    fields and 70 computed properties.
  - Stack: Vite, React 19, TanStack Query (`keepPreviousData`, so a recompute
    never blanks the screen), TanStack Table for the matrix tab, TanStack
    Router for the tabs, zustand for the draft, CodeMirror 6 for the YAML tab.
  - `make ui-install`, then `make api` and `make ui` in two shells. `make
    ui-gen` regenerates the typed client against a running API.
  - Nine tabs, including a **Live View**: the system animated on one scale,
    with the habitable zone drawn on that same scale and hover tooltips on
    every body. Bodies are coloured from the model — a star by `star_color`,
    a planet by its atmosphere's `sky_color`, a moon grey, an airless planet
    a darker grey.
  - A command row for `load world` / `save world` / `load default`. Loading
    posts the file as `application/yaml`, so the loader's opinions stay in
    one place and a JSON world file works through the same path.
- [x] Atmospheric `sky_color` — the colour of the sky from the ground
  - Single-scattered starlight through the Rayleigh column, von Kries adapted
    to the local star. Earth reads `#788CC4`; a 90 atm column washes out to
    near-white, which is what a saturated column should do.

### 2026.0.4 (Not Released)

- [x] Stateless HTTP API (FastAPI), so a web frontend can do what `-w` does
  - [x] Phase 0: make the package survive outside its source checkout
    - [x] Resolve version/name/description without reading `pyproject.toml` at import
    - [x] Ship `data/default.yml` as declared package data
    - [x] Stop the exporter crashing on optional fields a world leaves out
    - [x] Validate a world file's units against the dimension the field declares
    - [x] Log normal conditions at DEBUG instead of ERROR
  - [x] Request-scoped `god` registry (`contextvars`)
  - [x] `Worldloader.loads`/`load_data`/`to_dict` seams, JSON and YAML in/out
  - [x] `AppError` -> HTTP status, inherited down the MRO
  - [x] `api/` package: app, routers, schemas, JSON/YAML content negotiation
  - [x] `POST /v1/world:compute`, `GET /v1/world/default`, `GET /v1/schema/entities`
  - [x] Console entry points (`shamash`, `shamash-api`), `make api`
  - [x] Fix the review findings: caller mistakes returning 500, blind 500 logs, CORS-less error bodies

- [ ] Bring back a test suite
  - `tests/` was deleted along with the Makefile `test` target. Nothing
    exercises the package automatically today; every check so far has been a
    one-off script. The seed world is the natural regression fixture — the
    anchors in `CLAUDE.md` (Sol 1.000 RSol / 5770.8 K / G2.9, Earth
    habitability 1.000, `#B3F49A`, magnetopause 9.5 R⊕) already read like
    assertions. `make format` picks a `tests/` directory up on its own.
- [ ] Introduce cli verbs capability
  - [ ] Use "-w" flag to act as selector on which file should be modified.
  - [ ] `shamash create`
    - [ ] `orbits <star/planet_id> <resonanz_ratio>`
      - if no orbits yet: create without further questions
      - if one orbit:
        - warning! Use this as first orbit or wipe and recreate as first orbit with same id?
      - if multiple orbits:
        - warning! Multiple Orbits exist already. Should orbits be added or existing regenerated, reusing ids?

### v2026.0.3

- [x] Refactor and Introduce Atmospheric model
  - Maybe even in naturedynamics, taking atmospheric models from omniastro
- [x] Introduce Plant Color and Biosphere Module
  - Based on Star and Atmosphere
- [x] Geomagnetic Dynamics/ Solarmagnetic Dynamics
- [x] Make Habitability not true or false but a probability scale, taking into account:
  - Class of the Star and Brightness
  - Calculation Method relative habitability to how far the planet is away

### v2026.0.2

Settled on name for project: shamash.

- [x] Rename Project
- [x] Refactor export/import handling
  - do not use pprint, but format in cli as well
  - use flag for cli dump
- [x] Unify Units handling, refactor bad claude code
  - Every function should have their units as metadata with them - decorators?
  - Distances in space are AU/Parsecs/Lightyears
- [x] Fix main_star_apparent_size=<error: division by zero>
- [x] Improve logging
  - [x] Add a flag to write to a log file
- [x] Star Class Calculation
- [x] Add Star Classes as Enums, maybe directly into naturedynamics
- [x] Fix Hillsphere Calculation and Inner/Outer Moon Zone Error
- [x] Also push naturedynamics when pushing worldcreator
  - As of 2026-09-01 naturedynamics is no longer a submodule; it lives at
    `~/Dev/projects/naturedynamics` and is installed into the venv.
  - Release Versioning and Cycle ?
- [x] Add Horizon Distance
- [x] Add proper error handling
- [x] Add a flag to init a new world yaml file
  - `shamash init new_world`
- [x] Add Flag to point to yaml world file
- [x] Make color calculation refined and add Hexcolor support

### v2026.0.1

Finally, first working version finished, shamash.

### Backlog

- [ ] Add Habitable Zone Shift Factor for planets, to shift habitable zone bonds,
  - regarding how many greenhouse gases exist
  - Axial Tilt
  - Orbital Period
- [ ] Make Apparent Brightness, etc a function that can be calculated at any given point of the orbit.
- [ ] Add LSol as Unit for Luminosity
- [ ] Change ASol to AU
- [ ] Decide what log level a _caller's_ mistake deserves
  - `AppError` logs at ERROR on construction. Over HTTP every 422 is the
    client's bad world, not a server incident, so a busy API fills the error
    log with things no operator can act on — but the same exception from the
    CLI, against a world file you just edited, is worth an ERROR. One class,
    two contexts; Phase 0 already established `log_level=` as the mechanism.
- [x] Containerise — done under 2026.1.0 above, once unblocked on
  2026-09-01 by the package no longer reading `pyproject.toml` at import,
  shipping its seed world as package data, and running (CLI and API both)
  from a wheel with no source tree.
- [ ] `make venv` pins `--python 3.13` while the venv in use is 3.14.6
  - Both satisfy `requires-python >=3.12`, so nothing is broken; it just means
    `make venv` builds a different interpreter than everything is tested on.
