---
tags:
title: shamash-core
cover:
draft: true
updated: 2026-12-11T20:00:00
---

## Architecture

## Facts

### What it is
- The engine and the `shamash` CLI: computes a world (stars, planets, moons, orbits, atmospheres) from a world file and builds map projects from it.
- Lives in `core/` of the monorepo; distribution `shamash-core`, import name and command both `shamash`.
- Speculative but grounded in real physics; Artifexian's *The WorldSmith 8.00* spreadsheet is the design reference being ported.
- Version 2026.12.0; licence MIT; `requires-python >=3.12`, verified on Python 3.14.
- Runtime dependencies are exactly what `src/` imports: `pyyaml`, `ruamel.yaml>=0.18`, `rich`, `naturedynamics>=1.10`, `shamash-orogen>=0.9.0`; `dev` extra: `black`, `pyproj` (test-only).

### Install and run
- User install: `pip install shamash-core`, then `shamash -p`.
- `make venv`: `uv venv --seed --python 3.14 venv` and `requirements.txt`.
- Then editable siblings: `uv pip install --python venv/bin/python -e ../../naturedynamics` and `-e ../orogen`.
- `make install`: `venv/bin/python -m pip install -e ".[dev]"`.
- `make run`: `venv/bin/python -m shamash -p`, the seed world computed and printed.
- `make test`: `venv/bin/python -m unittest discover -s tests -t .`.
- `make test-packaging`: builds a wheel and runs it with no source tree, diffing the shipped doc pages against the checkout.
- `make docs`: `scripts/copy_docs.sh`, the property pages into the package.
- `make dist`: empties `dist/`, copies the docs, `uv build`.
- `make publish-test` / `make publish`: `uv publish` to TestPyPI / PyPI with `$PYPI_TEST_TOKEN` / `$PYPI_TOKEN` from `~/.local_bashrc`, passed through `UV_PUBLISH_TOKEN`.
- `make format`: black over `src` and `tests`.
- CLI forms: `shamash [-w WORLD] [-p | -e PATH] [-f yaml|json|csv] [-l]`; `shamash new PATH`; `create`, `set`, `delete`, `solve`, `crs`; `shamash map ACTION [DIR]` (`init`, `refresh`, `georeference`, `qgis`, `blender`, `plates`, `tectonics`, `next-snapshot`, `terrain`, `climate`, `erosion`, `hydrology`, `deserts`, `networks`, `set`, `build`, ...).
- Without `-w` the CLI reads the packaged seed world `src/shamash/data/default.yml` (Sol, Earth, the Moon).
- Logging goes to stderr, so `shamash -p > world.yml` writes a file that loads back with `-w`.

### Architecture
- src-layout: `src/shamash/`, setuptools.
- Entry flow: `python -m shamash` → `__main__.py` → `cli.main()` → `parse_args()` → `configure_logging()` → `BaseService.run(...)`.
- `cli.py`: flags plus an optional verb, dispatched through a `VERBS` map; `map` has its own actions, dispatched through `MAP_ACTIONS`.
- `models/`: `existence.py` (`Metaphysical`, `Physical`, `Object`, `Concept`), `god.py` (the registry), `habitability.py`, `stellar/` (`star.py`, `planet.py`, `moon.py`, `orbit.py`, `galaxy.py`, `asteroid_belt.py`, `comet.py`), `planetary/` (`athmosphere.py`, `biosphere.py`, `magnetosphere.py`, `tectonics.py`); `cultural/` holds no source on main (round I's `Culture` is on the `cultures` branch).
- The `god` registry: a module-level singleton holding every entity in one flat dict keyed by `_id`; entities store each other's ids and resolve them with `god.summons(id)`.
- `god.world` is scoped by a `contextvars.ContextVar`: inside `god.scope()` it is that scope's world, so concurrent computes (one per server request) stay apart.
- Cross-entity values are lazy `@property`s, never computed in `__init__`, because an entity is registered only after its constructor returns.
- Model properties fetch inputs and call into naturedynamics; physics formulas live only there.
- Units are declared at the field (`field(metadata={"si_unit": ..., "export_unit": ...})`) or property (`@PropertyMeta(...)`); there is no central unit table.
- `services/world/`: `Worldloader` (`load`/`loads`/`load_data` in, `export`/`dumps`/`to_dict` out), `formats.py` (yaml, json, csv; csv is one-way), `file.py` (`WorldFile`).
- `services/` also holds: `base`, `create`, `edit`, `solve`, `interaction`, `celestial`, `cartography` (CRS, map projects, `svg.py`), `scene` (Blender), `tectonics`, `snapshots`, `terrain`, `climate`, `erosion`, `hydrology`, `deserts`, `networks`, `texture`, `areas`, `biosphere`, `lenses`, `neighbourhood`, `previews`, `pipeline`, `build`, `export`, `imports`, `presets`.
- The geology and climate services run shamash-orogen's modules in-process; see [[development/shamash-orogen|shamash-orogen]].
- `core/`: `config.py` (settings) and `exceptions/` (the `AppError` hierarchy: `apperror.py`, `calculationerror.py`, `spacetimeerror.py`).
- `utils/`: `decorators.py` (`PropertyMeta`), `schema.py` (`describe_entities()`, the per-type schema), `units.py` (re-export shim of naturedynamics' units), `docs.py` (`properties_directory()`, layer pages), `sources.py`, `references.py`, `logger.py`, `helpers.py` (`print_highlighted`), `autorepr.py`.
- `apps/blender/build_scene.py` and `apps/qgis/build_project.py`: scripts run inside Blender and QGIS (they build `scene.blend` and `<id>.qgz`), shipped as package data.
- `data/`: `default.yml` (seed world), `local_group.yml`, `presets/`, `ATTRIBUTION.md`.
- A world file is a list `world.entities`, each with `type` and `id`; only fields marked `"required": True` must be present; a dump is a superset (every field plus every computable property).
- Library use: `with sh.god.scope(): loader = sh.services.Worldloader(); loader.load(sh.services.BaseService.default_world_path())`.

### Conventions
- Every first-party module imports the package once as `import shamash as sh` and reaches through it (`sh.god`, `sh.models.Star`, `sh.services.Worldloader`).
- Exceptions to that: naturedynamics imported per leaf module (`from naturedynamics.astrophysics import stellar`), `utils/units.py`, and `shamash.__version__` in `core/config.py`.
- Re-exporting `__init__` files are lazy PEP 562 `__getattr__` maps; `god` and `logger` are bound eagerly; no model touches `sh.services` at module level.
- No comments and no docstrings in the code; reasoning lives in `core/CLAUDE.md` and git history. Kept: tool pragmas and source citations at the point of use.
- Errors are typed subclasses of `AppError` (e.g. `MalformedWorldError`, `UnknownEntityTypeError`, `InvalidValueError`, `EntityDoesNotExistError`); unfinished parts raise `NotImplementedError` with a message saying what is missing.
- A service never prompts: it calls `self.ask(questions)`; without a terminal, a missing answer fails with `AdditionalInputRequiredError`.
- Tests: stdlib `unittest`, run against the real seed world with no mocks; `tests/worlds.py` holds the fixtures; tests that reach `cli.main` call `clean_process_world`.
- Every described property must have a doc page; `make test` (`test_docs.py`) fails both ways.
- No linter in `make`; `pyrightconfig.json` for manual type checks; black with line length 88.
- `version` in `pyproject.toml` is the single source; `__version__.py` reads it.

### Releases
- Distribution `shamash-core` on PyPI (TestPyPI first); wheel files are `shamash_core-*`.
- Tag prefix `core-v` (latest `core-v2026.12.0`); `v2026.x` before the monorepo.
- A release is an annotated tag on `main`, pushed to `origin` and `codeberg`; the version is bumped in the commit the tag points at.
- `core/README.md` keeps release notes per version (2026.12.0 needs naturedynamics 1.8 and shamash-orogen 0.8.0 per its notes; `pyproject.toml` now requires 1.10 and 0.9.0).
- The property pages ship inside the wheel, copied from `docs/development/definitions/properties/` by `scripts/copy_docs.sh`.

### Where the facts come from
- `core/CLAUDE.md`, *Project overview*, *Setup and commands*, *Comments*, *Architecture* (*Verbs*, *Entry flow*, *The god registry*, *Loading/exporting a world*, *Import conventions*), *Details by module*; `core/README.md`, *Getting started*, *As a library*, *Releases*; `core/Makefile`; `core/pyproject.toml`; `core/scripts/copy_docs.sh`; `core/src/shamash/utils/docs.py`; the layout of `core/src/shamash/`; `git tag -l 'core-v*'`.
