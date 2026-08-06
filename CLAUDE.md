# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project overview

QWorldCreator is a toolbox for building a physically-modelled world (stars, planets, moons, atmospheres) for worldbuilding purposes. `ressources/The WorldSmith 8.00 - Constructed World I 2025.xlsx` is the design reference this codebase is progressively porting into Python. The project is early-stage and under active restructuring — expect stub methods (`pass` bodies), inconsistent import paths between files, and half-ported modules. Don't assume a `pass`-bodied property or a broken import elsewhere is something you introduced; check git history/blame before "fixing" things that may be intentionally unfinished.

## Setup and commands

```bash
git submodule update --init --recursive   # required: naturedynamics is a submodule, src won't import without it
make venv                                  # creates ./venv with uv (python 3.13), installs requirements.txt
make install                               # pip install -e ".[dev]" — NOTE: no "dev" extra is defined in
                                            # pyproject.toml's [project.optional-dependencies], so this
                                            # currently fails; use `venv/bin/python -m pip install -e .` instead
make run                                   # venv/bin/python -m src.qworldcreator
make format                                # venv/bin/black src tests
make test                                  # venv/bin/python -m unittest discover -s tests
./scripts/module_rename.sh OLD NEW         # renames the src package dir and updates pyproject.toml/Makefile refs
```

Run a single test module directly, e.g. `venv/bin/python -m unittest tests.test_smoke`.

Known issue: `tests/test_smoke.py` imports `my_package`, but the installed distribution/package is `qworldcreator` (and the pyproject `[project.scripts]` entry point is still named `my-package = "qworldcreator.cli:main"`) — these are leftovers from a template rename that wasn't fully propagated. Don't assume the smoke test passing/failing reflects your changes without checking this first.

No linter/type-checker is wired into `make`; `pyrightconfig.json` points pyright at `./venv` for `src` and `notebooks` if you need to type-check manually.

## Architecture

**Package layout**: src-layout (`src/qworldcreator/`), Python >= 3.12, built with setuptools.

**Entry flow**: `python -m qworldcreator` → `__main__.py` → `cli.main()` → configures logging from `core.config.settings`, then delegates to `services.base_service.BaseService.run()`. `BaseService` is the single top-level service that is meant to load all world data and hand back one `World` object (see `models/world.py` docstring/TODOs) — currently it just constructs a demo `Star` and prints it.

**Domain model hierarchy** (`models/`):
- `models/existence.py` defines the base dataclasses everything else builds on: `Metaphysical` (name/description), `Physical` (mass/radius/hill_radius), `Object` = `Metaphysical` + `Physical` (any physical world entity), and `Concept` (abstract worldbuilding entities like technology/beliefs/economics, typed via `utils.enums.ConceptType`). All dataclasses are `kw_only=True, repr=False` and mix in `utils.autorepr.AutoReprMixin`, which generates a `__repr__` that reflects both dataclass fields and `@property`/`cached_property` values across the MRO — new model classes should follow this pattern rather than hand-writing `__repr__`.
- `models/stellar/`: `star.py`, `planet.py`, `moon.py`, `orbit.py`, `solarsystem.py` — celestial bodies. `Star` subclasses `Object`; derived properties (temperature, luminosity, max age, habitable zone) are computed by calling out to the `naturedynamics` physics library rather than being implemented inline.
- `models/planetary/athmosphere.py`: `Atmosphere` — currently stub properties only.
- `models/world.py`: intended top-level container — a `World` holds dicts of every entity type (solar systems, etc.) keyed by unique id, with parent/children id links so any object is reachable from any other. Not wired up yet, and its imports are currently stale (references module paths that don't match the actual package layout).

**Physics backend — `naturedynamics` submodule**: `src/qworldcreator/naturedynamics` is a separate git repository (`.gitmodules`) vendored as a submodule; note the doubled path — the submodule's own package is also named `naturedynamics`, so importable modules live at `qworldcreator.naturedynamics.naturedynamics.<domain>` (e.g. `qworldcreator.naturedynamics.naturedynamics.astrophysics.stellar`). It's a general physics formula library organized by domain (mechanics, quantum, relativity, thermodynamics, plasma, nuclear, electromagnetism, statistical_mechanics, etc.) plus shared `constants.py` (SI values derived from `astropy`). Model classes in `models/` call into this library for actual physics; keep formula logic there rather than in the model dataclasses.

**`core/`**: `config.py` defines a `Settings` dataclass (module-level singleton `settings`) that loads `app_name`/`app_description`/version from `pyproject.toml` at runtime (`load_pyproject`, cached), plus a nested `Settings.Config` holding simulation defaults (e.g. `DEFAULT_MOON_ORBIT_SLOTS`, `DEFAULT_LAPLACE_RESONANCE_RATIO`). `exceptions.py` defines a broad `AppError` exception hierarchy (config/DB/validation/auth/resource/business-logic/file/rate-limit errors) plus an `ExceptionRegistry` and response-mapping helpers — this is general-purpose scaffolding and not yet consumed elsewhere in the app; prefer raising the most specific existing subclass rather than adding a new hierarchy.

**`gui/`**: empty stub (`main.py`, `__init__.py` both empty) — no GUI implemented yet.

**`notebooks/`**: `marimo` notebooks (`orbital_mechanics.py`, `worldsmith.py`, `atm.py`) used to prototype physics/visualization logic (orbital mechanics, color-temperature-to-RGB, atmosphere modelling) before porting it into `src/`. They depend on `omniastro` (an external pip package providing `Body`/`Orbit`/`AtmosphereComposition`, distinct from the vendored `naturedynamics` submodule) and `plotly`/`scipy`. Run with `venv/bin/marimo edit notebooks/<file>.py` (the Makefile has a commented-out `notebook` target as a hint). `utils/helpers.py` has an incomplete copy-paste of the `kelvin_to_rgb` prototype from `worldsmith.py` with a stray marimo cell-return left in — treat it as not-yet-ported rather than a bug to silently work around unless asked to finish the port.
