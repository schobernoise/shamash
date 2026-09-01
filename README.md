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

## Releases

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
- [ ] Web frontend — React or Angular, still undecided
  - The API is OpenAPI-first precisely so this stays a late decision: a typed
    client generates from `/openapi.json` with `openapi-typescript` (React) or
    `ng-openapi-gen` (Angular) whenever the call is made.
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
- [ ] Decide what log level a *caller's* mistake deserves
  - `AppError` logs at ERROR on construction. Over HTTP every 422 is the
    client's bad world, not a server incident, so a busy API fills the error
    log with things no operator can act on — but the same exception from the
    CLI, against a world file you just edited, is worth an ERROR. One class,
    two contexts; Phase 0 already established `log_level=` as the mechanism.
- [ ] Containerise
  - Unblocked as of 2026-09-01: the package no longer reads `pyproject.toml`
    at import, ships its seed world as package data, and has been verified
    running (CLI and API both) from a wheel with no source tree.
- [ ] `make venv` pins `--python 3.13` while the venv in use is 3.14.6
  - Both satisfy `requires-python >=3.12`, so nothing is broken; it just means
    `make venv` builds a different interpreter than everything is tested on.

## Notes

```python
class Planet(Enum):
     MERCURY = (3.303e+23, 2.4397e6)
     VENUS   = (4.869e+24, 6.0518e6)
     EARTH   = (5.976e+24, 6.37814e6)
     MARS    = (6.421e+23, 3.3972e6)
     JUPITER = (1.9e+27,   7.1492e7)
     SATURN  = (5.688e+26, 6.0268e7)
     URANUS  = (8.686e+25, 2.5559e7)
     NEPTUNE = (1.024e+26, 2.4746e7)
     def __init__(self, mass, radius):
         self.mass = mass       # in kilograms
         self.radius = radius   # in meters
     @property
     def surface_gravity(self):
         # universal gravitational constant  (m3 kg-1 s-2)
         G = 6.67300E-11
         return G * self.mass / (self.radius * self.radius)

>>> Planet.EARTH.value
(5.976e+24, 6378140.0)
>>> Planet.EARTH.surface_gravity
9.802652743337129
```
